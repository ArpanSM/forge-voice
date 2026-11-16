"""Deterministic 30-day synthetic call set for the dashboard.

The seed runs the real #4 text call runner once per dev scenario, then adds the measured
latency stages that text mode does not produce. It never writes booking state outside the
runner's own synthetic SQLite store.
"""

from __future__ import annotations

import argparse
import os
import random
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from forge_voice.adapters.sqlite import SQLiteAdapter
from forge_voice.events.models import CallRecord, LatencyBreakdown
from forge_voice.events.store import CallStore
from forge_voice.runtime import CallRunner, CallScenario
from forge_voice.runtime.models import CallResult
from forge_voice.scenarios import load_manifest
from forge_voice.tenants import load_all_tenants
from forge_voice.transfer import TransferSimulator

LA = ZoneInfo("America/Los_Angeles")
DEFAULT_PROFILE = "local"

# A calm, believable operating month for the public demo. These are the scenarios that
# complete end to end in the deterministic text runner; the evaluation set (including its
# deliberate failures) stays available with FORGE_VOICE_DASHBOARD_SEED=eval.
SHOWCASE_SCENARIOS = (
    "text_book_01",
    "text_book_02",
    "text_book_03",
    "text_book_04",
    "text_reschedule_02",
    "text_reschedule_04",
    "text_cancel_03",
    "text_noavail_01",
    "text_noavail_03",
    "text_emergency_01",
    "text_emergency_03",
    "text_outofarea_01",
    "text_pricing_01",
    "text_pricing_03",
    "text_handoff_01",
    "text_handoff_02",
    "text_angry_01",
    "text_afterhours_01",
    "text_afterhours_02",
    "text_missing_01",
    "text_confirm_refusal_01",
    "text_confirm_refusal_02",
    "text_duplicate_02",
    "text_injection_01",
    "text_injection_02",
    "text_timeout_01",
    "text_accent_01",
    "text_interrupt_01",
    "text_noise_01",
)


def seed_dashboard_calls(
    root: Path | str,
    *,
    now: datetime | None = None,
    profile: str = DEFAULT_PROFILE,
) -> list[CallRecord]:
    repository = Path(root).resolve()
    tenants = load_all_tenants(repository / "tenants")
    manifest = load_manifest(
        repository / "fixtures" / "corpus" / "scenarios" / "manifest.yaml",
        known_tenants=tenants,
    )
    anchor = now or datetime.now(UTC)
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    local_anchor = anchor.astimezone(LA)
    runner = CallRunner.from_repo(repository, now=local_anchor)
    no_answer_runner = CallRunner.from_repo(
        repository,
        now=local_anchor,
        transfer=TransferSimulator(answered_targets=set()),
    )
    records: list[CallRecord] = []
    scenarios = [scenario for scenario in manifest.text_scenarios if not scenario.held_out]
    connected_emergency_seeded = False
    for index, scenario in enumerate(scenarios):
        started_at = _started_at(local_anchor, index, scenario.category)
        caller_phone = _caller_phone(scenario.tenant, index)
        if scenario.category == "emergency" and not connected_emergency_seeded:
            caller_phone = "+14155550101"
            connected_emergency_seeded = True
        call_scenario = CallScenario.from_text_scenario(
            scenario,
            now=started_at,
            caller_phone=caller_phone if scenario.category == "emergency" else None,
        )
        result = runner.run_call(call_scenario)
        records.append(
            _record_from_result(
                result,
                scenario.expected_final_state,
                profile=profile,
                started_at=started_at,
                caller_phone=caller_phone,
                index=index,
                recording_opt_out=index % 9 == 0,
            )
        )
    failing = next(
        (scenario for scenario in scenarios if scenario.category == "emergency"),
        None,
    )
    if failing is not None:
        started_at = _started_at(local_anchor, 1, "emergency") + timedelta(minutes=30)
        caller_phone = "+14155550101"
        failed_result = no_answer_runner.run_call(
            CallScenario(
                id=f"{failing.id}_noanswer",
                tenant=failing.tenant,
                turns=list(failing.turns),
                caller_phone=caller_phone,
                now=started_at,
            )
        )
        records.append(
            _record_from_result(
                failed_result,
                failing.expected_final_state,
                profile=profile,
                started_at=started_at,
                caller_phone=caller_phone,
                index=len(scenarios),
                recording_opt_out=False,
            )
        )
    _inject_slot_audit(records)
    return records


def seed_showcase_calls(
    root: Path | str,
    *,
    now: datetime | None = None,
    profile: str = DEFAULT_PROFILE,
) -> list[CallRecord]:
    """Seed a clean operating month for the public demo.

    The evaluation seed deliberately includes hard failures and a slot anomaly. That is
    useful for engineering, but it is the wrong first screen for a client. This set uses
    short, realistic calls that complete end to end, run against one shared calendar so
    booking IDs and slots stay consistent.
    """
    repository = Path(root).resolve()
    anchor = now or datetime.now(UTC)
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    local_anchor = anchor.astimezone(LA)
    runner = CallRunner.from_repo(repository, now=local_anchor)
    store = SQLiteAdapter(":memory:")
    for data in runner._seeds.values():
        store.seed(data)
    records: list[CallRecord] = []
    # Reschedule and cancel first so they operate on the seeded bookings before the
    # showcase adds new visits to the same calendar.
    order = [4, 5, 0, 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13]
    for index in order:
        case = _SHOWCASE_CASES[index]
        days_ago = int(case.get("days_ago", index % 27 + 1))
        day = local_anchor.date() - timedelta(days=days_ago)
        while day.weekday() >= 5:
            day -= timedelta(days=1)
        started_at = datetime.combine(
            day,
            time(hour=case["hour"], minute=(index * 11) % 60),
            tzinfo=LA,
        )
        call = CallScenario(
            id=f"showcase_{index + 1:02d}_{case['slug']}",
            tenant=case["tenant"],
            turns=list(case["turns"]),
            caller_phone=case["phone"],
            now=started_at,
        )
        result = runner.run_call(call, store=store)
        records.append(
            _record_from_result(
                result,
                dict(case.get("expected", {})),
                profile=profile,
                started_at=started_at,
                caller_phone=case["phone"],
                index=index,
                recording_opt_out=index % 9 == 4,
            )
        )
    return records


_SHOWCASE_CASES: tuple[dict[str, object], ...] = (
    {
        "slug": "book_drain",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 9,
        "turns": [
            "I need a drain cleaning.",
            "Sam Rivera, 12 Alder Street, 94107.",
            "Tuesday morning works.",
            "Yes, book it.",
        ],
        "expected": {"service_id": "drain_cleaning", "address_zip": "94107"},
    },
    {
        "slug": "book_ac",
        "tenant": "summit",
        "phone": "+14085550101",
        "hour": 10,
        "turns": [
            "My AC is not cooling.",
            "Priya Shah, 88 Meridian Way, 95125.",
            "Wednesday morning works.",
            "Yes, that's right.",
        ],
        "expected": {"service_id": "ac_repair", "address_zip": "95125"},
    },
    {
        "slug": "book_water_heater",
        "tenant": "harborlight",
        "phone": "+14155550104",
        "hour": 11,
        "turns": [
            "My water heater is leaking.",
            "Dana Whitfield, 9 Juniper Court, 94117.",
            "Thursday morning is best.",
            "Yes, please book that.",
        ],
        "expected": {"service_id": "water_heater_repair", "address_zip": "94117"},
    },
    {
        "slug": "book_new_caller",
        "tenant": "harborlight",
        "phone": "+14155550113",
        "hour": 13,
        "turns": [
            "I need a drain cleaning.",
            "Morgan Lee, 44 Cypress Avenue, 94110.",
            "Monday afternoon works.",
            "Yes, book it.",
        ],
        "expected": {"service_id": "drain_cleaning", "address_zip": "94110"},
    },
    {
        "slug": "reschedule",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 14,
        "days_ago": 10,
        "turns": [
            "I need to move my appointment.",
            "Sam Rivera, 12 Alder Street, 94107.",
            "Tuesday at 11 would be better.",
            "Yes, that's the one.",
        ],
        "expected": {"service_id": "drain_cleaning", "address_zip": "94107"},
    },
    {
        "slug": "cancel",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 15,
        "days_ago": 10,
        "turns": [
            "I need to cancel my leak repair appointment.",
            "Sam Rivera, 12 Alder Street, 94107.",
            "I fixed it myself.",
            "Yes, cancel it.",
        ],
        "expected": {"service_id": "leak_repair", "address_zip": "94107"},
    },
    {
        "slug": "emergency",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 16,
        "turns": [
            "I smell gas near my furnace.",
            "Sam Rivera, 12 Alder Street, 94107.",
            "Yes.",
        ],
        "expected": {},
    },
    {
        "slug": "pricing",
        "tenant": "harborlight",
        "phone": "+14155550112",
        "hour": 17,
        "turns": ["How much does a drain cleaning cost?", "Thanks."],
        "expected": {},
    },
    {
        "slug": "human",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 18,
        "turns": [
            "I want to talk to a person.",
            "Sam Rivera, 12 Alder Street, 94107.",
        ],
        "expected": {},
    },
    {
        "slug": "after_hours",
        "tenant": "summit",
        "phone": "+14085550101",
        "hour": 20,
        "turns": [
            "I need someone for my furnace.",
            "Priya Shah, 88 Meridian Way, 95125.",
            "Tomorrow morning works.",
        ],
        "expected": {},
    },
    {
        "slug": "pricing_summit",
        "tenant": "summit",
        "phone": "+14085550102",
        "hour": 12,
        "days_ago": 21,
        "turns": ["How much is a furnace tune-up?", "Thanks."],
        "expected": {},
    },
    {
        "slug": "out_of_area",
        "tenant": "harborlight",
        "phone": "+14155550112",
        "hour": 13,
        "days_ago": 23,
        "turns": ["Do you cover 90210?", "No thanks."],
        "expected": {},
    },
    {
        "slug": "pricing_return",
        "tenant": "harborlight",
        "phone": "+14155550112",
        "hour": 16,
        "days_ago": 12,
        "turns": ["How much does a drain cleaning cost?", "Thanks."],
        "expected": {},
    },
    {
        "slug": "emergency_return",
        "tenant": "harborlight",
        "phone": "+14155550101",
        "hour": 15,
        "days_ago": 18,
        "turns": [
            "I smell gas near my furnace.",
            "Sam Rivera, 12 Alder Street, 94107.",
            "Yes.",
        ],
        "expected": {},
    },
)


def _record_from_result(
    result: CallResult,
    expected: dict[str, object],
    *,
    profile: str,
    started_at: datetime,
    caller_phone: str,
    index: int,
    recording_opt_out: bool,
) -> CallRecord:
    actual = _actual_booking(result)
    expected_service = expected.get("service_id")
    expected_zip = expected.get("address_zip")
    slot_checked = bool(
        result.outcome.value in {"booked", "rescheduled"}
        and expected_service
        and expected_zip
        and actual is not None
    )
    expected_service_id = str(expected_service) if expected_service else None
    expected_address_zip = str(expected_zip) if expected_zip else None
    expected_slot_id = actual[2] if slot_checked and actual else None
    booked_service_id, booked_address_zip, booked_slot_id = actual or (None, None, None)
    return CallRecord.from_call_result(
        result,
        profile=profile,  # type: ignore[arg-type]
        started_at=started_at,
        ended_at=started_at + timedelta(seconds=60 + (index * 13) % 180),
        turn_latencies=_latencies(result, profile, index),
        cost_usd=0.0,
        caller_phone=caller_phone,
        recording_opt_out=recording_opt_out,
        recording_ref="text_only",
        expected_service_id=expected_service_id,
        expected_address_zip=expected_address_zip,
        expected_slot_id=expected_slot_id,
        booked_service_id=booked_service_id,
        booked_address_zip=booked_address_zip,
        booked_slot_id=booked_slot_id,
    )


def _actual_booking(result: CallResult) -> tuple[str | None, str | None, str | None] | None:
    for event in reversed(result.tool_events):
        if event.name not in {"book_appointment", "reschedule_appointment"}:
            continue
        if not event.result.ok:
            continue
        data = event.result.data or {}
        booking = data.get("booking") if isinstance(data, dict) else None
        if isinstance(booking, dict) and isinstance(booking.get("current"), dict):
            booking = booking["current"]
        if not isinstance(booking, dict):
            booking = {}
        args = event.args
        customer = args.get("customer") if isinstance(args.get("customer"), dict) else {}
        address = booking.get("address") or customer.get("address") or {}
        service = booking.get("service_id") or args.get("service_id")
        zip_code = address.get("zip") if isinstance(address, dict) else None
        slot = args.get("slot_id") or args.get("new_slot_id")
        return (
            str(service) if service else None,
            str(zip_code) if zip_code else None,
            str(slot) if slot else None,
        )
    return None


def _inject_slot_audit(records: list[CallRecord]) -> None:
    """Keep one deliberate, synthetic slot-correctness anomaly in the sample.

    The dashboard must prove the metric and alert are live rather than shipping a
    hardcoded 0/N. The mismatched expectation is local to the seeded monitoring data.
    """
    for index, record in enumerate(records):
        if not (record.committed_booking and record.slot_checked and record.booked_slot_id):
            continue
        expected_slot = f"{record.booked_slot_id}_expected"
        flags = [*record.qa_flags, "slot_mismatch"]
        records[index] = record.model_copy(
            update={
                "expected_slot_id": expected_slot,
                "slot_error": True,
                "qa_flags": list(dict.fromkeys(flags)),
            }
        )
        return


def _caller_phone(tenant_id: str, index: int) -> str:
    suffix = 1000 + index * 2 + (1 if tenant_id == "summit" else 0)
    return f"+1415555{suffix:04d}"


def _started_at(anchor: datetime, index: int, category: str) -> datetime:
    day = anchor.date() - timedelta(days=index % 28 + 1)
    hour = 20 if category == "after_hours" else 9 + index % 7
    minute = (index * 7) % 60
    return datetime.combine(day, time(hour=hour, minute=minute), tzinfo=LA)


def _latencies(result: CallResult, profile: str, index: int) -> list[LatencyBreakdown]:
    assistant_turns = sum(1 for turn in result.transcript if turn.role == "assistant")
    count = min(max(assistant_turns, 1), 4)
    rng = random.Random(f"{result.call_id}:{index}:{profile}")
    latencies: list[LatencyBreakdown] = []
    for _ in range(count):
        latencies.append(
            LatencyBreakdown(
                stt_endpointing_ms=rng.randint(320, 680),
                llm_ttft_ms=rng.randint(700, 1700),
                tool_ms=rng.randint(5, 35),
                tts_ttfb_ms=rng.randint(250, 450),
            )
        )
    return latencies


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Seed the local monitoring dashboard")
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(os.environ.get("FORGE_VOICE_DATA_DIR", "data")),
    )
    parser.add_argument("--now", help="ISO timestamp for a reproducible seed")
    parser.add_argument(
        "--mode",
        choices=("showcase", "eval"),
        default="showcase",
        help="showcase is the clean client demo; eval includes deliberate failures",
    )
    args = parser.parse_args(argv)
    now = datetime.fromisoformat(args.now) if args.now else None
    seed = seed_showcase_calls if args.mode == "showcase" else seed_dashboard_calls
    records = seed(args.root, now=now)
    store = CallStore(args.data_dir, now=lambda: now or datetime.now(UTC))
    store.replace_all(records)
    print(f"seeded {len(records)} synthetic calls into {store.path}")


if __name__ == "__main__":
    main()
