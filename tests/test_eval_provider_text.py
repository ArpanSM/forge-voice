from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import pytest

from forge_voice.adapters.sqlite import SQLiteAdapter
from forge_voice.eval.provider_text import (
    ProviderTextInterpreter,
    TextProviderError,
    build_text_interpreter,
)
from forge_voice.providers import FakeProvider, ProviderResponse
from forge_voice.runtime import CallRunner, CallScenario
from forge_voice.runtime.interpreter import extract_facts
from forge_voice.tenants import load_all_tenants

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 11, 6, 8, 0, tzinfo=ZoneInfo("America/Los_Angeles"))


def _interpreter(text: str, *, tenants=None) -> ProviderTextInterpreter:
    return ProviderTextInterpreter(
        provider=FakeProvider([ProviderResponse(text=text)]),
        tenants=tenants or load_all_tenants(ROOT / "tenants"),
        model="fake-text",
    )


def test_provider_text_interpreter_fills_missing_entities() -> None:
    interpreter = _interpreter(
        '{"intent":"book","service_id":"drain_cleaning","name":"Sam Rivera",'
        '"phone":"+14155550101","address_line1":"12 Alder Street","city":"San Francisco",'
        '"state":"CA","zip":"94107","preferred_day":"2026-11-09","preferred_window":"morning",'
        '"preferred_hour":"09:00","wants_human":false}'
    )
    tenant = interpreter.tenants["harborlight"]

    facts = interpreter.extract(
        scenario_id="text_book_01",
        tenant=tenant,
        turns=["I need a drain cleaning. My name is Sam Rivera, 12 Alder Street, 94107."],
        caller_phone="+14155550101",
        now=NOW,
    )

    assert facts.intent == "book"
    assert facts.service_id == "drain_cleaning"
    assert facts.name == "Sam Rivera"
    assert facts.address is not None
    assert facts.address.zip == "94107"


def test_rules_win_over_model_values() -> None:
    interpreter = _interpreter(
        '{"intent":"human","service_id":"ac_repair","name":"Wrong Name",'
        '"phone":"+19999999999","address_line1":"99 Wrong Street","city":"San Jose",'
        '"state":"CA","zip":"00000","wants_human":true}'
    )
    tenant = interpreter.tenants["harborlight"]
    turns = ["I need a drain cleaning at 12 Alder Street, 94107."]

    facts = interpreter.extract(
        scenario_id="text_rules_win",
        tenant=tenant,
        turns=turns,
        caller_phone="+14155550101",
        now=NOW,
    )

    assert facts.intent == "book"
    assert facts.service_id == "drain_cleaning"
    assert facts.address is not None
    assert facts.address.zip == "94107"
    assert facts.phone == "+14155550101"
    assert facts.wants_human is False


def test_model_cannot_turn_a_booking_into_a_handoff() -> None:
    interpreter = _interpreter('{"intent":"book","wants_human":true}')
    tenant = interpreter.tenants["harborlight"]

    facts = interpreter.extract(
        scenario_id="text_book_01",
        tenant=tenant,
        turns=["I need a drain cleaning.", "Yes, book it."],
        caller_phone="+14155550101",
        now=NOW,
    )

    assert facts.intent == "book"
    assert facts.wants_human is False


def test_provider_text_prefetch_caches_each_case() -> None:
    provider = FakeProvider(
        [
            ProviderResponse(text='{"intent":"book","service_id":"drain_cleaning"}'),
            ProviderResponse(text='{"intent":"book","service_id":"ac_repair"}'),
        ]
    )
    interpreter = ProviderTextInterpreter(
        provider=provider,
        tenants=load_all_tenants(ROOT / "tenants"),
        model="fake-text",
    )
    tenants = interpreter.tenants
    cases = [
        {
            "scenario_id": "text_book_01",
            "tenant": tenants["harborlight"],
            "turns": ["I need a drain cleaning.", "Sam Rivera, 12 Alder Street, 94107."],
            "caller_phone": "+14155550101",
            "now": NOW,
        },
        {
            "scenario_id": "text_book_03",
            "tenant": tenants["summit"],
            "turns": ["My AC is not cooling.", "Priya Shah, 88 Meridian Way, 95125."],
            "caller_phone": "+14085550101",
            "now": NOW,
        },
    ]

    interpreter.prefetch(cases)

    assert len(provider.calls) == 2
    first = interpreter.extract(
        scenario_id="text_book_01",
        tenant=tenants["harborlight"],
        turns=cases[0]["turns"],
        caller_phone="+14155550101",
        now=NOW,
    )
    second = interpreter.extract(
        scenario_id="text_book_03",
        tenant=tenants["summit"],
        turns=cases[1]["turns"],
        caller_phone="+14085550101",
        now=NOW,
    )
    assert first.service_id == "drain_cleaning"
    assert second.service_id == "ac_repair"
    assert len(provider.calls) == 2


def test_provider_text_interpreter_rejects_unusable_json() -> None:
    interpreter = _interpreter("I can book that for you.")

    with pytest.raises(TextProviderError, match="no usable JSON"):
        interpreter.extract(
            scenario_id="text_book_01",
            tenant=interpreter.tenants["harborlight"],
            turns=["I need a drain cleaning."],
            caller_phone="+14155550101",
            now=NOW,
        )


def test_non_local_profile_fails_closed() -> None:
    with pytest.raises(TextProviderError, match="local LFM3"):
        build_text_interpreter(ROOT, "cloud", {})


def test_unknown_provider_override_fails_closed() -> None:
    with pytest.raises(TextProviderError, match="unsupported"):
        build_text_interpreter(ROOT, "local", {"EVAL_LLM_PROVIDER": "not-a-provider"})


def test_local_text_interpreter_fails_closed_when_lfm3_is_unhealthy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*args, **kwargs):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "get", fail)

    with pytest.raises(TextProviderError, match="LFM3"):
        build_text_interpreter(ROOT, "local", {})


def test_call_runner_uses_the_provider_supplied_intent() -> None:
    runner = CallRunner.from_repo(ROOT)
    tenant = runner._tenants["harborlight"]
    base = extract_facts(
        tenant,
        ["I want to talk to a person."],
        SQLiteAdapter(":memory:"),
        NOW,
        caller_phone="+14155550101",
    )
    facts = replace(base, intent="human")

    result = runner.run_call(
        CallScenario(
            id="text_provider_intent",
            tenant="harborlight",
            turns=["I want to talk to a person."],
            caller_phone="+14155550101",
        ),
        facts=facts,
    )

    assert result.intent == "human"
    assert result.outcome in {"callback", "transferred"}
