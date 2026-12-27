---
name: audio-master
description: Free, open-source broadcast audio mixing, intelligent sidechain auto-ducking, voice denoising (DeepFilterNet3 / FFmpeg), dual-pass EBU R128 loudness mastering (-14 LUFS), stem separation (Demucs), frame-accurate lip-sync curve extraction, beat detection, and MP4 video muxing with automated audio QA. Works out of the box on CPU with FFmpeg and Python. Use when the user runs /audio-master or asks to mix voiceover + music + SFX, duck music under voice, denoise vocals, master audio for YouTube/Reels/Shorts, extract lip-sync or beats, or mux audio onto an animation.
---
# /audio-master — Broadcast Mixing, Auto-Ducking, Denoising & Video Muxing

Turns voiceover (`vo.wav`), music (`music.wav`), and SFX (`sfx_stem.wav`) stems into a broadcast-ready **-14 LUFS / -1.5 dBTP** soundtrack and muxes it cleanly onto any rendered MP4 with automated loudness QA (`audio_qa.json`). Works 100% locally on CPU with `ffmpeg` + Python stdlib.

## Quick CLI

```bash
# Mix VO + auto-ducked music + SFX into -14 LUFS master AND mux onto silent.mp4
python3 skills/audio-master/master.py mix \
  --vo audio/vo.wav --music audio/music.wav --sfx audio/sfx_stem.wav \
  --video silent.mp4 --lufs -14 --music-db -11 --sfx-db -6 \
  --out audio/mix.wav --out-video final.mp4

# Optional AI voice denoising (DeepFilterNet3 if installed, else FFmpeg afftdn)
python3 skills/audio-master/master.py mix --vo raw.wav --music audio/music.wav --denoise auto --out audio/mix.wav

# Extract 30 fps mouth-open curve / detect music beats / run loudness QA
python3 skills/audio-master/master.py lipsync audio/vo.wav --fps 30 --out audio/lipsync.json
python3 skills/audio-master/master.py beats audio/music.wav --out audio/beats.json
python3 skills/audio-master/master.py qa final.mp4
python3 skills/audio-master/master.py doctor
```
