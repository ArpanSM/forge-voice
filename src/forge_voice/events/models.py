"""Dashboard read models built from the #4 call result and #5 call trace."""

from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Literal

from pydantic import Field

from forge_voice.models import StrictModel
from forge_voice.policy.state import CallIntent, CallOutcome, TransferStatus
from forge_voice.runtime.models import CallResult, TranscriptTurn


class LatencyBreakdown(StrictModel):
    """One caller turn split into the stages that make up caller-perceived first audio."""

    stt_endpointing_ms: int = Field(ge=0)
    llm_ttft_ms: int = Field(ge=0)
    tool_ms: int = Field(ge=0)
    tts_ttfb_ms: int = Field(ge=0)

    @property
    def total_ms(self) -> int:
        return self.stt_endpointing_ms + self.llm_ttft_ms + self.tool_ms + self.tts_ttfb_ms


class DashboardToolEvent(StrictModel):
    """A flattened tool event; the dashboard never re-runs or re-derives tool logic."""

    name: str = Field(min_length=1)
    args: dict[str, object] = Field(default_factory=dict)
    ok: bool
    error_code: str | None = None
    latency_ms: int = Field(ge=0, default=0)
    at: datetime


class CallRecord(StrictModel):
    """Read-only call view shared by the dashboard, metrics export and alerts."""

    call_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    profile: Literal["local"] = "local"
    caller_phone: str | None = None
    intent: CallIntent | None = None
    outcome: CallOutcome
    transfer_status: TransferStatus | None = None
    booking_id: str | None = None
    ticket_id: str | None = None
    callback_id: str | None = None
    service_id: str | None = None
    started_at: datetime
    ended_at: datetime
    transcript: list[TranscriptTurn] = Field(default_factory=list)
    tool_events: list[DashboardToolEvent] = Field(default_factory=list)
    turn_latencies: list[LatencyBreakdown] = Field(default_factory=list)
    cost_usd: float = Field(ge=0, default=0.0)
    qa_flags: list[str] = Field(default_factory=list)
    recording_ref: str = "text_only"
    recording_opt_out: bool = False
    synthetic: bool = True
    expected_service_id: str | None = None
    expected_address_zip: str | None = None
    expected_slot_id: str | None = None
    booked_service_id: str | None = None
    booked_address_zip: str | None = None
    booked_slot_id: str | None = None
    slot_checked: bool = False
    slot_error: bool = False
    emergency_category: str | None = None
    emergency_safety_script: str | None = None
    emergency_triage_ok: bool | None = None

    @property
    def display_id(self) -> str:
        """A short, stable call reference for people, not the raw trace id."""
        digest = hashlib.sha256(self.call_id.encode("utf-8")).hexdigest()[:4].upper()
        return f"C-{digest}"

    @property
    def duration_seconds(self) -> int:
        return max(0, int((self.ended_at - self.started_at).total_seconds()))

    @property
    def committed_booking(self) -> bool:
        return self.outcome in {CallOutcome.booked, CallOutcome.rescheduled}

    @property
    def transferred(self) -> bool:
        return self.outcome is CallOutcome.transferred or (
            self.transfer_status is TransferStatus.connected
        )

    @property
    def resolved(self) -> bool:
        """A call resolved without a live transfer, per the #26 containment definition."""
        if self.transferred:
            return False
        if self.outcome in {
            CallOutcome.booked,
            CallOutcome.rescheduled,
            CallOutcome.cancelled,
            CallOutcome.info_only,
        }:
            return True
        if self.outcome is CallOutcome.emergency_ticket:
            return self.emergency_triage_ok is True
        return False

    @property
    def first_audio_p95_ms(self) -> int | None:
        if not self.turn_latencies:
            return None
        ordered = sorted(turn.total_ms for turn in self.turn_latencies)
        position = (len(ordered) - 1) * 95 / 100
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        value = ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)
        return round(value)

    @classmethod
    def from_call_result(
        cls,
        result: CallResult,
        *,
        profile: Literal["local"],
        started_at: datetime,
        ended_at: datetime,
        turn_latencies: list[LatencyBreakdown] | None = None,
        cost_usd: float = 0.0,
        caller_phone: str | None = None,
        recording_opt_out: bool = False,
        recording_ref: str = "text_only",
        expected_service_id: str | None = None,
        expected_address_zip: str | None = None,
        expected_slot_id: str | None = None,
        booked_service_id: str | None = None,
        booked_address_zip: str | None = None,
        booked_slot_id: str | None = None,
        emergency_safety_script: str | None = None,
    ) -> CallRecord:
        slot_checked = bool(
            result.outcome in {CallOutcome.booked, CallOutcome.rescheduled}
            and expected_service_id
            and expected_address_zip
            and booked_service_id
            and booked_address_zip
        )
        slot_error = slot_checked and (
            expected_service_id != booked_service_id
            or expected_address_zip != booked_address_zip
            or (
                expected_slot_id is not None
                and booked_slot_id is not None
                and expected_slot_id != booked_slot_id
            )
        )
        emergency_category = result.emergency_category
        safety_script = emergency_safety_script or _emergency_safety_text(result)
        safety_ok = bool(
            safety_script
            and any(token in safety_script.lower() for token in ("911", "emergency", "call"))
        )
        emergency_ok: bool | None = None
        if result.intent is CallIntent.emergency:
            handled = result.transfer_status in {
                TransferStatus.connected,
                TransferStatus.queued_callback,
            }
            emergency_ok = bool(emergency_category and safety_ok and result.ticket_id and handled)
        return cls(
            call_id=result.call_id,
            tenant_id=result.tenant_id,
            profile=profile,
            caller_phone=caller_phone,
            intent=result.intent,
            outcome=result.outcome,
            transfer_status=result.transfer_status,
            booking_id=result.booking_id,
            ticket_id=result.ticket_id,
            callback_id=result.callback_id,
            service_id=result.service_id,
            started_at=started_at,
            ended_at=ended_at,
            transcript=list(result.transcript),
            tool_events=[
                DashboardToolEvent(
                    name=event.name,
                    args=event.args,
                    ok=event.result.ok,
                    error_code=(
                        event.result.error.code.value if event.result.error is not None else None
                    ),
                    latency_ms=event.latency_ms,
                    at=event.at,
                )
                for event in result.tool_events
            ],
            turn_latencies=list(turn_latencies or []),
            cost_usd=cost_usd,
            qa_flags=list(result.qa_flags),
            recording_ref=recording_ref,
            recording_opt_out=recording_opt_out,
            expected_service_id=expected_service_id,
            expected_address_zip=expected_address_zip,
            expected_slot_id=expected_slot_id,
            booked_service_id=booked_service_id,
            booked_address_zip=booked_address_zip,
            booked_slot_id=booked_slot_id,
            slot_checked=slot_checked,
            slot_error=slot_error,
            emergency_category=emergency_category,
            emergency_safety_script=safety_script,
            emergency_triage_ok=emergency_ok,
        )


def _emergency_safety_text(result: CallResult) -> str | None:
    for turn in result.transcript:
        if turn.role != "assistant":
            continue
        lowered = turn.text.lower()
        if "911" in lowered or "emergency" in lowered:
            return turn.text
    return result.safety_script
