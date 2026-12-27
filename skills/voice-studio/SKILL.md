---
name: voice-studio
description: Free, open-source multi-engine AI voiceover, voice design, and zero-shot voice cloning skill (Pocket TTS for fast CPU cloning, Qwen3-TTS for voice design & expressive instructions, VoxCPM2 for 48kHz multilingual cloning, and Kokoro-82M for lightweight ONNX voices with voice blending). Outputs script-timed WAVs, word timestamps, SRT captions, and frame-accurate lip-sync curves for any animation skill. Use when the user runs /voice-studio or asks for AI voiceover, narration, voice cloning, custom character voices, or better free open-source TTS.
---
# /voice-studio — Open-Source AI Voiceover, Voice Design & Cloning

Generates studio-grade voiceovers locally using **100% free, commercially permissive (Apache-2.0 / MIT) open-source TTS models**—no paid API keys required.

Produces drop-in audio assets compatible with every animation skill in this repo (`stick-figure`, `zach-d-films`, `cartoon-3d-short`, `vox`, `kurzgesagt`, `anthropic`, and all `build.py` skills):
- `audio/vo.wav` — silence-trimmed, beat-paced voiceover track
- `audio/line_XX.wav` & `audio/lines.json` — per-sentence stems and exact timestamps
- `audio/vo.words.json` & `audio/vo.srt` — word-level timings and subtitles (via `kit/words.py` Parakeet or `faster-whisper`)
- `audio/lipsync.json` — frame-accurate mouth-open curve (`0.0..1.0` at 30/60 fps)

## Engines

| Engine | Model & Upstream | License | Hardware | Key Superpower |
|---|---|---|---|---|
| **`pocket`** | Kyutai Pocket TTS (100M) | MIT / CC-BY-4.0 | **CPU-only** (~6× RT) | Instant WAV voice cloning on CPU (7 languages) |
| **`qwen3`** | Alibaba Qwen3-TTS (0.6B/1.7B) | **Apache-2.0** | GPU (4–8 GB VRAM) | Voice Design from text prompt + emotion `--instruct` + 3s clone |
| **`voxcpm`** | OpenBMB VoxCPM2 (2B) | **Apache-2.0** | GPU (≥8 GB VRAM) | Native 48 kHz output, 30 languages, Design & Clone |
| **`kokoro`** | Kokoro-82M ONNX | **Apache-2.0** | **CPU-only** (~10× RT) | Smallest footprint (~300 MB), voice blending (`af_heart:0.6+am_michael:0.4`) |

## Quick CLI

```bash
python3 skills/voice-studio/generate.py --list-engines
python3 skills/voice-studio/generate.py --doctor

# CPU fast voiceover / cloning
python3 skills/voice-studio/generate.py script.json --engine pocket --voice marius --align --srt --lipsync --out audio/vo.wav
python3 skills/voice-studio/generate.py script.json --engine kokoro --voice "am_michael:0.65+af_heart:0.35" --out audio/vo.wav

# GPU Voice Design or 3-second Clone
python3 skills/voice-studio/generate.py script.json --engine qwen3 --mode design --instruct "Warm energetic narrator" --consistent --out audio/vo.wav
python3 skills/voice-studio/generate.py script.json --engine voxcpm --mode clone --ref-audio ref.wav --out audio/vo.wav
```

Only clone voices you recorded yourself, voices with explicit permission, or openly licensed samples.
