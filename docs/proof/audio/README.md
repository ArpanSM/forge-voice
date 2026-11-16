# Demo call audio

Two short synthetic calls generated with the local LFM3-Audio-2B voice model. They follow
the same booking and emergency paths as the live app. They are **not** recordings of a
human call, and the caller and agent voices are both synthetic.

| File | What it shows | Length |
|---|---|---|
| [booking-call.wav](booking-call.wav) | A caller books a drain cleaning; listen for the read-back and the explicit yes. | about 80 seconds |
| [emergency-call.wav](emergency-call.wav) | A caller reports no cooling with a newborn in the house; listen for the 911-first script and the honest handoff. | about 55 seconds |

The dialogue is in [booking-call.json](booking-call.json) and
[emergency-call.json](emergency-call.json).

## Reproduce

```bash
lfm3 audio
python scripts/make_demo_audio.py
```

The script writes WAV files at 24 kHz mono. It uses the local TTS endpoint and a fixed seed
per turn. The demo audio is checked into the repo so a reviewer does not need the GPU model
to hear the product.
