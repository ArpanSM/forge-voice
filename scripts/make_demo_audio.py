# ruff: noqa: E501
#!/usr/bin/env python3
"""Build the two short demo call recordings from local LFM3-Audio-2B TTS.

The caller and agent voices are synthetic. The dialogue follows the same booking and
emergency path as the live app; it is a listenable demo, not a recording of a human call.

    lfm3 audio
    python scripts/make_demo_audio.py
"""

from __future__ import annotations

import io
import json
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from forge_voice.audio.lfm3 import Lfm3TtsClient  # noqa: E402
from forge_voice.runtime.audio_io import parse_pcm16_wav  # noqa: E402

SAMPLE_RATE = 24000
OUT = ROOT / "docs" / "proof" / "audio"

CALLS = {
    "booking-call": {
        "title": "A booking call at Harborlight Home Services",
        "turns": [
            (
                "agent",
                "Thanks for calling Harborlight Home Services. This is Ava, the virtual assistant. This call is recorded for quality. How can I help?",
            ),
            ("caller", "Hi, I need a drain cleaning."),
            (
                "agent",
                "I can help with that. Can I get your name, service address, ZIP and callback number?",
            ),
            (
                "caller",
                "My name is Sam Rivera. My address is 12 Alder Street, San Francisco. The ZIP is nine, four, one, zero, seven.",
            ),
            ("agent", "And the best phone number to reach you?"),
            ("caller", "Four one five, five five five, zero one zero one."),
            ("agent", "Thanks. What day works for you?"),
            ("caller", "Tuesday morning would be great."),
            ("agent", "I have Tuesday at nine thirty in the morning with Alex. Does that work?"),
            ("caller", "Yes, that works."),
            (
                "agent",
                "Just to confirm: a drain cleaning on Tuesday at nine thirty AM with Alex at 12 Alder Street, San Francisco, 94107, for Sam Rivera at four one five, five five five, zero one zero one. Should I book that?",
            ),
            ("caller", "Yes, book it."),
            (
                "agent",
                "Booked. Tuesday at nine thirty AM is confirmed and a text confirmation is queued. Is there anything else?",
            ),
            ("caller", "No, that's all. Thank you."),
            ("agent", "Thanks for calling Harborlight. Have a good day."),
        ],
    },
    "emergency-call": {
        "title": "An emergency call at Summit Heating & Air",
        "turns": [
            (
                "agent",
                "Thanks for calling Summit Heating and Air. This is Maya, the virtual assistant. This call is recorded for quality. How can I help?",
            ),
            (
                "caller",
                "Our AC is out and it is ninety-eight degrees upstairs. We have a newborn baby.",
            ),
            (
                "agent",
                "This may be an emergency. Please call 911 if anyone is in immediate danger. I am opening an emergency ticket now. Can I get your name, service address, ZIP and callback number?",
            ),
            (
                "caller",
                "Priya Shah, 88 Meridian Way, San Jose, 95125. Four zero eight, five five five, zero one zero one.",
            ),
            (
                "agent",
                "I have your details. The on-call technician has the ticket and will call you back within thirty minutes. If anything gets worse, call 911.",
            ),
            ("caller", "Okay, thank you."),
            ("agent", "Stay on the line if you can. We will call you back shortly."),
        ],
    },
}


def _silence(ms: int) -> bytes:
    return b"\x00\x00" * round(SAMPLE_RATE * ms / 1000)


def build(name: str, data: dict[str, object], client: Lfm3TtsClient) -> bytes:
    chunks: list[bytes] = [_silence(400)]
    for index, (role, text) in enumerate(data["turns"]):
        voice = "female" if role == "agent" else "male"
        wav = client.synthesize(str(text), voice=voice, lang="en", seed=1000 + index)
        parsed = parse_pcm16_wav(wav)
        if parsed.sample_rate != SAMPLE_RATE or parsed.channels != 1:
            raise SystemExit(f"{name}: unexpected TTS format")
        chunks.append(parsed.frames)
        chunks.append(_silence(300 if role == "agent" else 450))
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(b"".join(chunks))
    return buffer.getvalue()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    client = Lfm3TtsClient()
    for name, data in CALLS.items():
        wav = build(name, data, client)
        path = OUT / f"{name}.wav"
        path.write_bytes(wav)
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)} ({len(wav) / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
