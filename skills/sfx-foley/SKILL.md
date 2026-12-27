---
name: sfx-foley
description: Free, open-source AI sound effects (Text-to-SFX) and video-to-audio synchronized foley skill powered by MMAudio (MIT, CVPR 2025 frame-synced video-to-audio), TangoFlux (ICLR 2026 fast 44.1kHz stereo text-to-SFX), and a built-in zero-GPU procedural foley synthesizer. Assembles sample-accurate 48kHz stereo SFX stems from a cue sheet or directly from any silent rendered animation MP4. Use when the user runs /sfx-foley or asks for AI sound effects, foley, impacts, whooshes, ambience, or video-to-audio sound design.
---
# /sfx-foley — Open-Source AI Sound Effects & Video-to-Audio Foley

Generates synchronized foley and spot sound effects using **MMAudio (MIT)**, **TangoFlux (Apache-2.0)**, or the built-in **zero-dependency CPU procedural foley synthesizer** (`synth`).

## Engines

| Engine | Model | License | Mode | Hardware |
|---|---|---|---|---|
| **`mmaudio`** | MMAudio (`large_44k_v2`) | **MIT** | Frame-synced Video-to-Audio | GPU (~6 GB VRAM) |
| **`tangoflux`** | TangoFlux | Apache-2.0 | Text-to-SFX (44.1 kHz stereo) | GPU (~8 GB VRAM) |
| **`synth`** | Procedural Foley Engine | **MIT** (Python stdlib) | Cue-sheet spot SFX (48 kHz stereo) | **CPU-only (instant, zero installs)** |

Built-in `synth` presets: `whoosh`, `whip`, `impact`, `thud`, `pop`, `spark`, `ding`, `chime`, `click`, `riser`, `rumble`, `sizzle`, `footstep`, `vinyl`, `room_tone`.

## Quick CLI

```bash
python3 skills/sfx-foley/foley.py list-engines
python3 skills/sfx-foley/foley.py doctor

# CPU instant procedural SFX stem from cues.json
python3 skills/sfx-foley/foley.py spot cues.json --engine synth --duration 12.0 --out audio/sfx_stem.wav

# GPU neural spot SFX (TangoFlux) or frame-synced video-to-audio (MMAudio)
python3 skills/sfx-foley/foley.py spot cues.json --engine tangoflux --out audio/sfx_stem.wav
python3 skills/sfx-foley/foley.py video silent.mp4 --prompt "armor clanking, sparks" --negative-prompt "speech, voice, music" --out audio/foley.wav
```
