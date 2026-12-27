---
name: dialogue-studio
description: Free, open-source multi-speaker AI character dialogue and emotional voice acting skill powered by Dia2 (Apache-2.0 streaming 2-speaker dialogue with laughs, sighs, gasps) plus multi-cast fallback engines (Qwen3-TTS, Pocket TTS CPU, VoxCPM2, Kokoro) with stereo panning, conversational overlap, and per-character lip-sync curves. Use when the user runs /dialogue-studio or asks for a two-character conversation, animated skit, multi-voice scene, or expressive emotional voice acting.
---
# /dialogue-studio — Open-Source Multi-Speaker Character Dialogue

Generates multi-character conversations with overlapping reactions, non-verbal acting (`(laughs)`, `(sighs)`, `(gasps)`), left/right stereo placement, and per-character lip-sync curves (`lipsync_<speaker>.json`).

## Engines

| Engine | Model | License | Speakers | Best For |
|---|---|---|---|---|
| **`dia2`** | Nari Labs Dia2 (`1B` / `2B`) | **Apache-2.0** | 2 (`[S1]`, `[S2]`) | Natural back-and-forth banter, interruptions, laughs/gasps (GPU) |
| **`qwen3`** | Qwen3-TTS Multi-Cast | **Apache-2.0** | Unlimited | 3+ characters, 10 languages, per-line emotion instructions (GPU) |
| **`pocket`** | Kyutai Pocket TTS Multi-Cast | MIT | Unlimited | CPU-only multi-character conversations with WAV cloning |
| **`kokoro`** | Kokoro-82M ONNX Multi-Cast | **Apache-2.0** | Unlimited | Fast CPU-only multi-character scenes |

## Quick CLI

```bash
python3 skills/dialogue-studio/dialogue.py --list-engines
python3 skills/dialogue-studio/dialogue.py --doctor
python3 skills/dialogue-studio/dialogue.py dialogue.json --dry-run

# Dia2 native 2-speaker dialogue
python3 skills/dialogue-studio/dialogue.py dialogue.txt --engine dia2 --out audio/dialogue.wav

# Multi-cast stereo dialogue on CPU with per-character lip-sync curves
python3 skills/dialogue-studio/dialogue.py dialogue.json --engine pocket --lipsync --fps 30 --out audio/dialogue.wav
```

Outputs `audio/dialogue.wav`, `audio/dialogue_turns.json`, isolated per-turn WAVs, and `audio/lipsync_<speaker>.json`.
