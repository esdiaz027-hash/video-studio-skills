---
name: retention-polish
description: Applies the 3-pass viral retention editing pipeline (1. Risers, 2. Impacts, 3. Keyframes) to any animation or video using synthesized 48kHz stereo audio risers/impacts and smooth eased FFmpeg keyframe camera motion, plus a GSAP + SVG motion-graphics renderer for retention analytics cards, stereo waveforms, green checkmark step headers, and keyframe Transform HUDs. Use when the user runs /retention-polish or asks to add risers, impacts, keyframes, viral retention editing, or creator retention motion graphics.
---
# /retention-polish

```
┌──────────────────────────────────┐
│  [ Stop k*lling your views ]     │  hook pill banner
│  ┌────────────────────────────┐  │
│  │ 👁 479  ──►  👁 1,127,928  │  │  retention curve flip + dip circle
│  │  ╲ (○)      ────────────── │  │
│  └────────────────────────────┘  │
│  ┌────────────────────────────┐  │
│  │  ▁▂▃▄▆█  |  █▇▅▃▂▁  ◆───◆ │  │  Risers / Impacts / Keyframes HUD
│  └────────────────────────────┘  │
│       [✓] 1. Risers              │  animated green checkmark badges
│       [✓] 2. Impacts             │  + 1–3 word dynamic captions
│       [✓] 3. Keyframes           │
└──────────────────────────────────┘
```

A dual-mode skill inspired by short-form retention editing workflows:
1. **Post-Production Video Polish (`polish.py`)** — Takes **any** rendered MP4 (from any other skill in `video-studio-skills` or your own footage) and applies real synthesized stereo **Risers**, **Impacts**, and smooth eased **Keyframe** zoom/pan camera motion in one command.
2. **Retention Motion-Graphics Reel (`build.py`)** — Renders a 1080×1920 GSAP + SVG creator motion-graphics showcase featuring the retention analytics card flip (`479` pink drop-off → `1,127,928` flat green line), glowing green Riser stereo waveform, purple/blue `L`/`R` Impact waveform, animated green checkmark headers, and CapCut-inspired Keyframe Transform HUD.

---

## First use

```bash
SKILL_DIR="<base directory of this skill>"
KIT=$(python3 -c 'import os,sys;print(os.path.realpath(os.path.join(sys.argv[1],"..","..","kit")))' "$SKILL_DIR")
[ -s "$KIT/vendor/gsap.min.js" ] || bash "$KIT/setup.sh"
```

- `polish.py` requires only Python 3.9+ and `ffmpeg` / `ffprobe` (zero Python package installs).
- `build.py` uses the shared `kit/` renderer (Node + Playwright + GSAP + FFmpeg).

---

## Mode A — Polish Any Video with Risers, Impacts & Keyframes (`polish.py`)

### The 3 Passes

1. **`01 / 03 — Risers`**: Synthesizes 48 kHz stereo tension sweeps (bandpass-swept noise + rising harmonic shimmer + sub-rumble crescendo with a crisp 30 ms pre-hit breath cut) leading into key cuts and reveals so viewers anticipate what comes next.
2. **`02 / 03 — Impacts`**: Synthesizes 48 kHz stereo cinematic impacts (pitch-dropping sub-bass boom `115 Hz → 36 Hz` + crisp transient crack + wide stereo air tail) timed to hero reveals and mid-video retention checkpoints so the pacing never goes flat.
3. **`03 / 03 — Keyframes`**: Applies smooth cubic-eased (`smoothstep`) scale and X/Y pan keyframes (`Scale 100% → 115%–135%`, subtle pan drifts, smooth settle) via sub-pixel FFmpeg `zoompan`, keeping shots visually alive without black borders or jitter.

### CLI Usage

```bash
# Auto-polish any rendered MP4 with smart retention cadence (default: punchy preset)
python3 "$SKILL_DIR/polish.py" input.mp4 --out polished.mp4

# Choose intensity preset: subtle | punchy | viral
python3 "$SKILL_DIR/polish.py" input.mp4 --preset viral --out viral_edit.mp4

# Apply custom cues (exact timestamps for risers, impacts, and keyframes)
python3 "$SKILL_DIR/polish.py" input.mp4 --spec cues.json --out polished.mp4

# Audio SFX only (skip video keyframe zoom/pan)
python3 "$SKILL_DIR/polish.py" input.mp4 --no-keyframes --out with_sfx.mp4

# Export just the synthesized 48kHz stereo risers+impacts WAV stem
python3 "$SKILL_DIR/polish.py" input.mp4 --sfx-only sfx_stem.wav

# Inspect the auto-generated cue plan without rendering
python3 "$SKILL_DIR/polish.py" input.mp4 --dry-run
```

### Custom Cue Sheet (`cues.json`)

```json
{
  "preset": "punchy",
  "seed": 42,
  "orig_gain": 1.0,
  "sfx_gain": 0.9,
  "risers": [
    {"start": 0.4, "end": 1.6, "gain": 0.42},
    {"start": 2.0, "end": 3.2, "gain": 0.50}
  ],
  "impacts": [
    {"time": 1.6, "duration": 0.95, "gain": 0.72},
    {"time": 3.2, "duration": 1.10, "gain": 0.85}
  ],
  "keyframes": [
    {"t": 0.0, "scale": 1.00, "x": 0.0,  "y": 0.0,   "ease": "in_out"},
    {"t": 1.6, "scale": 1.16, "x": -0.2, "y": -0.15, "ease": "in_out"},
    {"t": 3.2, "scale": 1.28, "x": 0.15, "y": -0.1,  "ease": "in_out"},
    {"t": 4.0, "scale": 1.04, "x": 0.0,  "y": 0.0,   "ease": "out"}
  ]
}
```

- **`x`**, **`y`**: Normalized pan coordinates in `[-1.0, 1.0]` within the safe cropped margin at the active `scale` (never exposes black edges).
- **`ease`**: `"linear"`, `"in"`, `"out"`, or `"in_out"` (smoothstep cubic easing).
- If the input MP4 is silent (such as default `build.py` outputs), `polish.py` attaches the synthesized stereo AAC track directly; if it already has voiceover or music, `polish.py` mixes them cleanly with soft limiting.

---

## Mode B — Creator Retention Motion Graphics (`build.py`)

Render the signature 1080×1920 vertical motion-graphics reel (analytics retention card flip + glowing waveforms + green checkmark badges + Keyframes Transform HUD + dynamic captions):

```bash
# Quick preview snapshots + contact sheet using built-in defaults
python3 "$SKILL_DIR/build.py" --default --snap 1.0,2.1,3.7,5.8,8.0

# Render a full 1080x1920 MP4 (then optionally polish it with real risers + impacts!)
python3 "$SKILL_DIR/build.py" --default --out retention_demo.mp4
python3 "$SKILL_DIR/polish.py" retention_demo.mp4 --out retention_demo_final.mp4
```

### Motion Graphics Spec (`spec.json`)

```json
{
  "hook": "Stop k*lling your views",
  "low_views": 479,
  "high_views": 1127928,
  "video_length": "0:54",
  "steps": ["1. Risers", "2. Impacts", "3. Keyframes"],
  "viral_cards": ["704K", "20.7M", "33.1M"],
  "keyframe_scale": 135,
  "keyframe_x": -215,
  "keyframe_y": -461,
  "clip_name": "Linked_Comp_02.mov",
  "studio_glow": true,
  "hold": 0.0
}
```

---

## Chaining with Other Skills

Chain `retention-polish` after any style in `/video-studio`:
1. Render the base animation (e.g., `/graph`, `/vox`, `/minecraft`, `/zach-d-films`, `/breakdown`).
2. Run `polish.py` on the resulting MP4 to layer smooth keyframe punch-ins, tension risers before reveals, and impacts on payoff beats.
3. Verify the final MP4 plays smoothly with balanced audio and no visual edge clipping.
