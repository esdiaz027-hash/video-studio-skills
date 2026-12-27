---
name: music-score
description: Free, open-source AI background music and animation underscore composer powered by ACE-Step 1.5 (MIT, <4GB VRAM or CPU/Metal, 10s-10min tracks with BPM/key control) plus a built-in zero-GPU procedural underscore synthesizer with style presets matched to all animation styles and beat-grid export (beats.json). Use when the user runs /music-score or asks for AI background music, royalty-free underscore, soundtrack, or beat-synced music for animations.
---
# /music-score — Open-Source AI Background Music & Animation Underscores

Composes original, royalty-free background music and beat-locked underscores matched to every visual style in `video-studio-skills`, exporting a 48 kHz stereo WAV plus `beats.json` for beat-synced cuts.

## Engines

| Engine | Upstream | License | Hardware |
|---|---|---|---|
| **`acestep-api`** | ACE-Step 1.5 local REST API (`http://localhost:8001`) | **MIT** | GPU (<4 GB VRAM) / MPS / CPU |
| **`acestep`** | ACE-Step Python Pipeline | **Apache-2.0 / MIT** | GPU (≥8 GB VRAM) |
| **`synth`** | Built-in Procedural Underscore Composer | **MIT** (Python stdlib) | **CPU-only (instant, zero installs)** |

Built-in `--style` presets: `vox`, `kurzgesagt`, `anthropic`, `stick-figure`, `zach-d-films`, `cartoon-3d-short`, `dan-koe`, `minimalistic-graphics`, `graph`, `breakdown`, `map-route`, `minecraft`, `roblox`, `low-poly`, `ps2`, `sims`.

## Quick CLI

```bash
python3 skills/music-score/compose.py presets
python3 skills/music-score/compose.py doctor

# Instant CPU style-matched underscore + beats.json
python3 skills/music-score/compose.py generate --style vox --duration 30 --out audio/music.wav

# Local ACE-Step 1.5 AI music
python3 skills/music-score/compose.py generate --engine acestep-api --style kurzgesagt --duration 35 --out audio/music.wav
```

Always mix generated music under narration using `audio-master` (sidechain auto-ducking, -14 LUFS).
