# Video Studio Skills

An all-in-one collection of **24 code-driven animation, explainer video, free open-source audio/voice AI, and 3D cinematic upgrade skills** for AI coding agents (Google Antigravity, Claude Code, and compatible skill runners), backed by a shared Three.js + GSAP + Playwright + FFmpeg rendering runtime (`kit/`).

Every animation is generated deterministically in code, and every voiceover, dialogue, sound effect, and music underscore runs on **100% free, commercially permissive (Apache-2.0 / MIT) local open-source audio AI models**—no paid APIs required.

---

## Quick Start

### Prerequisites
- **Node.js** 18+ (`node`, `npm`)
- **Python** 3.9+ (`python3`)
- **FFmpeg** (`ffmpeg` and `ffprobe` on `PATH`)

### Install All 24 Skills

```bash
git clone https://github.com/esdiaz027-hash/video-studio-skills.git
cd video-studio-skills

# Install for Antigravity (~/.gemini/skills) and set up the shared rendering kit:
bash install.sh

# Or install for Claude Code (~/.claude/skills):
bash install.sh --target ~/.claude/skills

# Optional audio/voice AI setup profiles:
bash install.sh --voice      # Kokoro-82M TTS + Parakeet word alignment (~1 GB, CPU)
bash install.sh --voice-pro  # + Kyutai Pocket TTS (fast CPU voice cloning, MIT)
bash install.sh --audio-gpu  # + Qwen3-TTS, VoxCPM2 (48 kHz), DeepFilterNet3 (GPU)
```

> **Windows (PowerShell):** Run `powershell -ExecutionPolicy Bypass -File .\kit\setup.ps1` (add `-Voice`, `-VoicePro`, or `-AudioGpu` for local TTS/audio AI), then symlink or copy `skills/*` alongside `kit/`.

---

## Skill Catalog (24 Skills)

### Master Orchestrator
| Skill | Description |
|---|---|
| [`video-studio`](skills/video-studio/SKILL.md) | Unified entry point combining all 23 sub-skills (18 visual styles/upgrades + 5 open-source audio/voice AI skills). Supports single styles, full audiovisual pipelines, style + upgrade chaining, and multi-style mashups. |

### Free Open-Source Audio, Voice & Sound Design AI (5 Skills)
| Skill | Open-Source Models & License | Hardware | Description |
|---|---|---|---|
| [`voice-studio`](skills/voice-studio/SKILL.md) | **Pocket TTS** (MIT), **Qwen3-TTS** (Apache-2.0), **VoxCPM2** (Apache-2.0), **Kokoro-82M** (Apache-2.0) | CPU or GPU | Multi-engine AI narration, natural-language **Voice Design**, zero-shot **Voice Cloning**, voice blending, word alignment, SRT captions, and frame-accurate `lipsync.json` mouth curves. |
| [`dialogue-studio`](skills/dialogue-studio/SKILL.md) | **Dia2** (Apache-2.0) + Multi-Cast Qwen3 / Pocket / Kokoro | GPU or CPU | Multi-speaker character dialogue (`[S1]`/`[S2]`) with non-verbal acting (`(laughs)`, `(sighs)`, `(gasps)`), conversational overlap, stereo panning, and per-character `lipsync_<speaker>.json`. |
| [`sfx-foley`](skills/sfx-foley/SKILL.md) | **MMAudio** (MIT), **TangoFlux** (Apache-2.0), Built-in Procedural Foley Synth | GPU or CPU | Frame-synchronized **Video-to-Audio** foley directly from silent `.mp4` animations, neural **Text-to-SFX** cue sheets, and zero-GPU procedural spot SFX (`whoosh`, `impact`, `spark`, `pop`, etc.). |
| [`music-score`](skills/music-score/SKILL.md) | **ACE-Step 1.5** (MIT) + Built-in Procedural Underscore Composer | GPU (<4 GB) or CPU | Commercial-grade local AI music & instant CPU underscores with curated style presets for all 18 visual skills + `beats.json` beat-grid export for beat-locked cuts. |
| [`audio-master`](skills/audio-master/SKILL.md) | **FFmpeg EBU R128** + optional **DeepFilterNet3** (MIT/Apache-2.0) & **Demucs** (MIT) | **CPU (zero installs)** | Voice polish & denoising, intelligent sidechain auto-ducking of music under voice, stem separation, lip-sync & onset beat detection, `-14 LUFS` mastering, MP4 muxing, and automated `audio_qa.json`. |

### Story & Explainer Shorts
| Skill | Engine | Description |
|---|---|---|
| [`cartoon-3d-short`](skills/cartoon-3d-short/SKILL.md) | Three.js + Remotion | 55–70 s vertical 2D bean-head cartoon characters in a painted, inked 3D town with depth of field, gliding cameras, synthesized SFX, and march score. |
| [`zach-d-films`](skills/zach-d-films/SKILL.md) | Three.js + Playwright | 9:16 3D cartoon "what if" / "could X stop Y" explainers with slow-mo impacts, red force ripples, whip cuts, and word-timed captions. |
| [`zach-3d-films`](skills/zach-3d-films/SKILL.md) | Alias → `zach-d-films` | Alias for `zach-d-films` pointing to the same engine and workflow. |
| [`stick-figure`](skills/stick-figure/SKILL.md) | Canvas 2D + Playwright | 30–45 s bright cartoon stick-figure "what if" explainers with thick ink outlines, whip transitions, synthesized music/SFX, and word-synced captions. |
| [`vox`](skills/vox/SKILL.md) | Three.js + Natural Earth | Stop-motion paper-collage explainer on a folded world map (Natural Earth 50m coastlines + hillshade relief), halftone cutouts, red yarn route, and highlighted serif headline. |
| [`kurzgesagt`](skills/kurzgesagt/SKILL.md) | SVG + GSAP | Flat-vector space & science explainer with twinkling stars, crescent-lit planets to scale, rounded pill labels, and captions. |
| [`anthropic`](skills/anthropic/SKILL.md) | WebGL Shaders | Quiet, film-like "locked horizon" launch film: 8 procedural photographic worlds hard-cutting around one curved horizon with a walking traveller. |

### Data, Tech & Minimal Motion Graphics
| Skill | Engine | Description |
|---|---|---|
| [`breakdown`](skills/breakdown/SKILL.md) | Three.js | 3D exploded-view device teardown on a dark studio backdrop with animated layer separation, leader lines, and numbered callouts. |
| [`map-route`](skills/map-route/SKILL.md) | Three.js | Clean white 3D city map with parks and river, self-drawing route line, bouncing red pin, ETA countdown, and destination card. |
| [`graph`](skills/graph/SKILL.md) | SVG + GSAP | Minimal self-drawing line chart with a large animated counter landing on a final stat (light or dark mode). |
| [`dan-koe`](skills/dan-koe/SKILL.md) | SVG + GSAP | Minimal black-and-white branching hairline tree growing from a single dot with lit tips, pulse ring, sparks, and quiet lowercase text. |
| [`minimalistic-graphics`](skills/minimalistic-graphics/SKILL.md) | SVG + GSAP | Minimal black-and-white rising steps with a hopping white dot, top orbit, and calm lowercase typography. |

### Retro & Game-World 3D Shorts
| Skill | Engine | Description |
|---|---|---|
| [`minecraft`](skills/minecraft/SKILL.md) | Three.js | Voxel blocky cottage building itself block-by-block on a grassy hill with procedural 16×16 textures, dust puffs, warm windows, and pixel-font title. |
| [`roblox`](skills/roblox/SKILL.md) | Three.js | Blocky rounded-plastic game characters in a bright classroom ("The floor is lava") with drawn faces and bold one-word captions. |
| [`low-poly`](skills/low-poly/SKILL.md) | Three.js | PS1/N64-era chunky low-res 3D with vertex wobble, dithering, snow, and yellow outlined captions at a train platform. |
| [`ps2`](skills/ps2/SKILL.md) | Three.js | Early-2000s open-world night police chase with wet neon streets, fog, interlace lines, radar/wanted stars HUD, and gold `MISSION PASSED` title. |
| [`sims`](skills/sims/SKILL.md) | Three.js | 2004 life-sim cutaway house seen from above with striped wallpaper, floating crystal, glossy blue need bars, and pop-up game messages. |

### Visual Post-Processing & Upgrade
| Skill | Engine | Description |
|---|---|---|
| [`upgrade`](skills/upgrade/SKILL.md) | Three.js / Blender / R3F | 10-pass cinematic visual upgrade pipeline (Noise Displacement, Procedural Modeling, Instanced Foliage, PBR Materials, Shadow Mapping, Water Shader, Volumetric Light, Sky Lighting, Particle Systems, Bloom + Color Grading). |

---

## Direct CLI Usage

### 1. Build-Driven Skills (13 Styles)
All 13 `build.py` skills (`anthropic`, `breakdown`, `dan-koe`, `graph`, `kurzgesagt`, `low-poly`, `map-route`, `minecraft`, `minimalistic-graphics`, `ps2`, `roblox`, `sims`, `vox`) share a consistent CLI via `kit/anim.py`:

```bash
# Quick PNG snapshot(s) + contact sheet using built-in defaults:
python3 skills/vox/build.py --default --snap 1.5,2.6,3.8

# Render a custom spec.json to 1080x1920 H.264 MP4:
python3 skills/graph/build.py my-growth-spec.json --out growth.mp4

# Render custom timestamps to a specific folder:
python3 skills/breakdown/build.py my-phone.json --snap 1.0,3.8 --out ./previews
```

### 2. Free Open-Source Audio & Voice AI Pipeline
```bash
# Check installed open-source audio/voice engines:
python3 skills/voice-studio/generate.py --doctor
python3 skills/sfx-foley/foley.py doctor
python3 skills/music-score/compose.py doctor

# Generate AI voiceover + word alignment + 30fps lip-sync curve (Pocket TTS / Qwen3-TTS / VoxCPM2 / Kokoro):
python3 skills/voice-studio/generate.py script.json --engine auto --align --lipsync --out audio/vo.wav

# Generate spot SFX stem (TangoFlux GPU or built-in instant CPU synth) or video-synced foley (MMAudio):
python3 skills/sfx-foley/foley.py spot cues.json --engine auto --out audio/sfx_stem.wav

# Compose a style-matched underscore + beat grid (ACE-Step 1.5 or built-in instant CPU composer):
python3 skills/music-score/compose.py generate --style vox --duration 30 --out audio/music.wav

# Broadcast mix (auto-ducked music, -14 LUFS master) + mux directly onto any rendered animation MP4:
python3 skills/audio-master/master.py mix \
  --vo audio/vo.wav --music audio/music.wav --sfx audio/sfx_stem.wav \
  --video silent.mp4 --out audio/mix.wav --out-video final.mp4
```

### 3. Stick-Figure Explainer Reels
```bash
cp -r skills/stick-figure/engine/template ./my-reel
# Preview stills without voice setup:
NODE_PATH="$PWD/kit/node_modules" node skills/stick-figure/engine/tools/render.js stills 1.5,4.2
# Full end-to-end build (supports kokoro, pocket, qwen3, voxcpm, elevenlabs, or a WAV/MP3 path):
bash skills/stick-figure/engine/make.sh ./my-reel pocket
```

### 4. Zack D. Films 3D Explainers
```bash
cp -r skills/zach-d-films/engine ./my-3d-short
ln -s "$PWD/kit/node_modules" ./my-3d-short/node_modules
cd my-3d-short
node render.mjs stills 1.5,6.8,14 stills
node render.mjs video silent.mp4 30
```

---

## Repository Structure

```text
video-studio-skills/
├── install.sh           # Installs all 24 skills + sets up kit/
├── kit/
│   ├── anim.py          # Shared build driver imported by all 13 build.py skills
│   ├── render.mjs       # Headless Playwright + FFmpeg frame renderer (GSAP + Three.js/WebGL)
│   ├── words.py         # Word-level audio-to-script aligner (Sherpa-ONNX Parakeet)
│   ├── setup.sh         # macOS/Linux dependency & font setup (+ --voice / --voice-pro / --audio-gpu)
│   ├── setup.ps1        # Windows PowerShell dependency & font setup (+ -Voice / -VoicePro / -AudioGpu)
│   └── package.json     # Three.js, GSAP, Playwright, and @fontsource web fonts
├── skills/              # All 24 self-contained skill folders (SKILL.md + engines/templates)
└── tests/
    └── verify_all.py    # Automated end-to-end verification across all 24 skills
```

---

## Verification

Run the end-to-end test suite to validate YAML frontmatter, Python/JS/Bash syntax, live Playwright rendering of all 13 `build.py` skills, full MP4 encoding (`h264`, `1080×1920`), `stick-figure` stills, `zach-d-films` stills + captions, structural checks for `cartoon-3d-short`, `zach-3d-films`, `upgrade`, and `video-studio`, and live audio synthesis + broadcast `-14 LUFS` mastering + lip-sync/beat extraction + MP4 audio muxing across all 5 audio/voice AI skills:

```bash
python3 tests/verify_all.py
```

---

## License

MIT — see [LICENSE](LICENSE). Reference frames inside `skills/cartoon-3d-short/references/frames/` are included for style study only.
