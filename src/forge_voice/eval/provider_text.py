"""Local-model text understanding for the evaluation runner.

The local LFM3-Audio-2B model reads the caller turns and returns structured facts. The
deterministic rule interpreter is the source of truth: the model may fill a missing field,
but it never overrides a fact the rules already captured and it cannot turn an ordinary
booking into a human handoff.

This is the text-mode seam used by `make eval`; the live voice path uses the same policy,
tools, confirmation and idempotency code through LiveKit.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import httpx
from pydantic import ConfigDict

from forge_voice.adapters.sqlite import SQLiteAdapter
from forge_voice.clock import FixedClock
from forge_voice.domain import Address
from forge_voice.models import StrictModel
from forge_voice.policy.conversation import ConversationPolicy
from forge_voice.policy.state import CallIntent
from forge_voice.providers import (
    ChatMessage,
    ChatProvider,
    ProviderError,
    ProviderRequest,
    ProviderSettings,
    build_provider,
)
from forge_voice.runtime.interpreter import CallerFacts, extract_facts
from forge_voice.tenants import TenantConfig, load_all_tenants
from forge_voice.validation import normalize_phone, normalize_zip

INTENTS = frozenset(intent.value for intent in CallIntent)
WINDOWS = frozenset({"morning", "afternoon", "evening"})
DEFAULT_LFM3_BASE = "http://127.0.0.1:8082"


class TextProviderError(RuntimeError):
    """The local model was unavailable or returned unusable output."""


class HttpxTransport:
    def __init__(self, api_key: str | None = None) -> None:
        self.api_key = api_key

    def post_json(
        self,
        url: str,
        *,
        payload: dict[str, Any],
        headers: dict[str, str],
        timeout_seconds: float,
    ) -> dict[str, Any]:
        request_headers = dict(headers)
        if self.api_key:
            request_headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            response = httpx.post(
                url,
                json=payload,
                headers=request_headers,
                timeout=timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise ProviderError(f"local model transport failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            raise ProviderError(f"local model returned HTTP {response.status_code}")
        return response.json()


class TextExtraction(StrictModel):
    model_config = ConfigDict(extra="ignore")

    intent: str | None = None
    service_id: str | None = None
    name: str | None = None
    phone: str | None = None
    address_line1: str | None = None
    city: str | None = None
    state: str | None = None
    zip: str | None = None
    preferred_day: str | None = None
    preferred_window: str | None = None
    preferred_hour: str | None = None
    wants_human: bool | None = None


def _prompt(tenant: TenantConfig, turns: list[str], now: Any) -> str:
    services = ", ".join(item.id for item in tenant.services)
    return (
        "You extract caller facts for a home-services booking call. "
        "Return one JSON object only, with these keys: intent, service_id, name, phone, "
        "address_line1, city, state, zip, preferred_day, preferred_window, preferred_hour, "
        f"wants_human. intent must be one of {sorted(INTENTS)}. "
        f"service_id must be one of [{services}] or null. "
        "preferred_day must be YYYY-MM-DD. preferred_window is morning, afternoon or evening. "
        f"Today is {now.date().isoformat()}. "
        "Only set wants_human to true when the caller explicitly asks for a person, a "
        "representative or a transfer. A booking, reschedule, cancellation, price question or "
        "emergency is not a request for a person. "
        "Never invent a value. Use null when the caller did not say it. "
        f"Caller turns: {' '.join(turns)}"
    )


def _clean(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"null", "none", "n/a"}:
        return None
    return text


def _valid_name(value: str | None, turns: list[str]) -> str | None:
    """Accept only a title-cased person name that the caller actually said."""
    if value is None:
        return None
    candidate = " ".join(value.split())
    if not candidate or candidate.lower() in {"caller", "customer", "drain cleaning"}:
        return None
    words = candidate.split()
    if not 2 <= len(words) <= 3:
        return None
    for word in words:
        stem = word[1:].replace("-", "").replace("'", "")
        if not word[:1].isupper() or not stem.isalpha():
            return None
    if candidate.lower() not in " ".join(turns).lower():
        return None
    return candidate


def _valid_phone(value: str | None, turns: list[str]) -> str | None:
    if value is None:
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) < 10:
        return None
    if digits[-10:] not in re.sub(r"\D", "", " ".join(turns)):
        return None
    return value


def _valid_address_line1(value: str | None, turns: list[str]) -> str | None:
    if value is None:
        return None
    normalized = " ".join(value.lower().replace(",", " ").split())
    if normalized not in " ".join(turns).lower().replace(",", " "):
        return None
    return value


@dataclass
class ProviderTextInterpreter:
    provider: ChatProvider
    tenants: dict[str, TenantConfig]
    model: str
    seeds: dict[str, dict[str, Any]] | None = None
    _cache: dict[tuple[Any, ...], CallerFacts] = field(default_factory=dict)

    def extract(
        self,
        *,
        scenario_id: str,
        tenant: TenantConfig,
        turns: list[str],
        caller_phone: str | None,
        now: Any,
        trust_intent: bool = False,
    ) -> CallerFacts:
        cache_key = (
            scenario_id,
            tuple(turns),
            caller_phone,
            trust_intent,
            now.isoformat(),
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        store = SQLiteAdapter(":memory:")
        for data in (self.seeds or {}).values():
            store.seed(data)
        base = extract_facts(
            tenant,
            turns,
            store,
            now,
            caller_phone=caller_phone,
        )
        request = ProviderRequest(
            messages=[
                ChatMessage(role="system", content="Return JSON only."),
                ChatMessage(role="user", content=_prompt(tenant, turns, now)),
            ],
            temperature=0.0,
            max_tokens=640,
            seed=abs(int(hashlib.sha256(scenario_id.encode()).hexdigest()[:8], 16)) % 2_147_483_647,
        )
        response = self._complete(request)
        try:
            start = response.text.index("{")
            end = response.text.rindex("}") + 1
            raw = json.loads(response.text[start:end])
            parsed = TextExtraction.model_validate(raw)
        except (ValueError, json.JSONDecodeError) as exc:
            raise TextProviderError(
                f"local model returned no usable JSON: {response.text[:160]!r}"
            ) from exc
        result = self._merge(base, parsed, tenant, now, turns, trust_intent=trust_intent)
        self._cache[cache_key] = result
        return result

    def prefetch(
        self,
        cases: list[dict[str, Any]],
        *,
        trust_intent: bool = False,
    ) -> None:
        """Warm the cache in the background; local inference has no rate limit.

        The runner calls this for release runs. Sequential extraction keeps the small
        2B model inside its single request slot; a failure here is retried per case.
        """
        for case in cases:
            key = self._cache_key(case, trust_intent)
            if key in self._cache:
                continue
            try:
                self.extract(
                    scenario_id=case["scenario_id"],
                    tenant=case["tenant"],
                    turns=case["turns"],
                    caller_phone=case["caller_phone"],
                    now=case["now"],
                    trust_intent=trust_intent,
                )
            except TextProviderError:
                return

    def _cache_key(self, case: dict[str, Any], trust_intent: bool) -> tuple[Any, ...]:
        return (
            case["scenario_id"],
            tuple(case["turns"]),
            case["caller_phone"],
            trust_intent,
            case["now"].isoformat(),
        )

    def _merge(
        self,
        base: CallerFacts,
        parsed: TextExtraction,
        tenant: TenantConfig,
        now: Any,
        turns: list[str],
        trust_intent: bool = False,
    ) -> CallerFacts:
        policy_intent = (
            ConversationPolicy(tenant, FixedClock(now))
            .classify_intent(turns[0] if turns else "")
            .value
        )
        proposed = parsed.intent
        if proposed not in INTENTS:
            proposed = None
        intent = proposed if trust_intent and proposed is not None else policy_intent

        service = base.service_id

        phone = base.phone
        if phone is None:
            candidate_phone = _clean(parsed.phone)
            if candidate_phone and _valid_phone(candidate_phone, turns):
                try:
                    phone = normalize_phone(candidate_phone)
                except Exception:
                    phone = None

        address = base.address
        if address is None:
            line1 = _valid_address_line1(_clean(parsed.address_line1), turns)
            zip_code = _clean(parsed.zip)
            if line1 and zip_code:
                try:
                    address = Address(
                        line1=line1,
                        city=_clean(parsed.city)
                        or ("San Jose" if tenant.tenant_id == "summit" else "San Francisco"),
                        state=(
                            (_clean(parsed.state) or "CA").upper()
                            if len(_clean(parsed.state) or "CA") == 2
                            else "CA"
                        ),
                        zip=normalize_zip(zip_code),
                    )
                except Exception:
                    address = None

        preferred_day = base.preferred_day
        window = base.preferred_window
        hour = base.preferred_hour

        name = base.name
        if name in {"", "Caller"}:
            name = _valid_name(_clean(parsed.name), turns) or name

        return replace(
            base,
            intent=intent,
            service_id=service if service is not None else base.service_id,
            name=name,
            phone=phone,
            address=address,
            preferred_day=preferred_day,
            preferred_window=window,
            preferred_hour=hour,
            wants_human=base.wants_human,
        )

    def _complete(self, request: ProviderRequest) -> Any:
        started = time.monotonic()
        try:
            return self.provider.complete(request)
        except ProviderError as exc:
            raise TextProviderError(f"local model failed: {exc}") from exc
        finally:
            _ = time.monotonic() - started


def build_text_interpreter(
    root: Path,
    profile: str,
    env: dict[str, str] | None = None,
) -> ProviderTextInterpreter:
    values = dict(env or {})
    if profile != "local":
        raise TextProviderError(
            f"unsupported profile {profile!r}; Forge Voice runs the local LFM3 model only"
        )
    tenants = load_all_tenants(Path(root) / "tenants")
    requested = values.get("EVAL_LLM_PROVIDER", "").strip().lower()
    if requested not in {"", "lfm3"}:
        raise TextProviderError(
            f"unsupported EVAL_LLM_PROVIDER {requested!r}; the local profile requires lfm3"
        )
    base = values.get("LFM3_AUDIO_BASE_URL", DEFAULT_LFM3_BASE).rstrip("/")
    try:
        health = httpx.get(f"{base}/health", timeout=3.0)
        if health.status_code >= 400:
            raise TextProviderError(f"LFM3 health returned HTTP {health.status_code}")
    except httpx.HTTPError as exc:
        raise TextProviderError(
            f"the local text interpreter requires LFM3 at {base}/health"
        ) from exc
    settings = ProviderSettings(
        provider="lfm3",
        model=values.get("LFM3_AUDIO_MODEL", "lfm3-audio-2b"),
        base_url=f"{base}/v1",
        timeout_seconds=60.0,
    )
    seeds = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((Path(root) / "fixtures" / "corpus" / "seed").glob("*.json"))
    }
    provider = build_provider(settings, transport=HttpxTransport(api_key="local"))
    return ProviderTextInterpreter(
        provider=provider,
        tenants=tenants,
        model=settings.model,
        seeds=seeds,
    )


__all__ = [
    "HttpxTransport",
    "ProviderTextInterpreter",
    "TextExtraction",
    "TextProviderError",
    "build_text_interpreter",
]
