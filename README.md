# Video Studio Skills

An all-in-one collection of **26 code-driven animation, explainer video, open-source audio/voice AI, viral retention-editing, 3D cinematic upgrade, and fast parallel CPU cached rendering skills** for AI coding agents (Google Antigravity, Claude Code, and compatible skill runners), backed by a unified Three.js + GSAP + PixiJS + Mediabunny + Playwright + FFmpeg rendering runtime (`kit/`).

Every animation, sound effect, underscore, and retention edit is generated deterministically in code—**100% free and open source**, with no paid video or audio APIs required.

---

## Highlights

- **26 Unified Skills in One Repo:** 17 visual animation styles, 5 open-source audio/voice/music/mastering skills, viral retention editing (`retention-polish`), 10-pass 3D visual upgrade (`upgrade`), and parallel CPU rendering + caching (`cpu-render`), all orchestrated by `video-studio`.
- **4×–8× Faster CPU Rendering at Identical Quality:** Multi-core headless Chrome CDP workers (`--workers auto`), automatic `--disable-gpu` 2D fast path (~5.4× faster per frame on CPU than SwiftShader), frame-key deduplication (`window.getFrameKey`), and zero-re-encode FFmpeg stream-copy concatenation (`-f concat -c copy`).
- **Content-Addressable Render & Chunk Caching (`.render-cache/`):** Unchanged video renders finish in milliseconds (`cache hit`), and audio-only remuxes reuse cached video chunks without relaunching Chrome.
- **Lower Agent Token Usage:** Concise `SKILL.md` routing tables, single-sheet PNG visual QA (`sheet.png`), `--draft` fast previews, and compact JSON render summaries keep agent context lean.
- **Free Cloud Offload:** Includes a 4-runner GitHub Actions **Parallel Animation Render (Free CPU Matrix)** workflow (`.github/workflows/render-video.yml`).

---

## Quick Start

### Prerequisites
- **Node.js** 20+ (`node`, `npm`)
- **Python** 3.10+ (`python3`)
- **FFmpeg** (`ffmpeg` and `ffprobe` on `PATH`)

### Install All 26 Skills

```bash
git clone https://github.com/esdiaz027-hash/video-studio-skills.git
cd video-studio-skills

# Install for Antigravity (~/.gemini/skills) and set up the shared rendering kit:
bash install.sh

# Or install for Claude Code (~/.claude/skills):
bash install.sh --target ~/.claude/skills

# Optional: also install local Kokoro TTS + Parakeet word-alignment voice models (~1 GB):
bash install.sh --voice
```

> **Windows (PowerShell):** Run `powershell -ExecutionPolicy Bypass -File .\kit\setup.ps1` (add `-Voice` for local TTS/ASR models), then symlink or copy `skills/*` alongside `kit/`.

---

## Skill Catalog (26 Skills)

### Master Orchestrator
| Skill | Description |
|---|---|
| [`video-studio`](skills/video-studio/SKILL.md) | Unified low-token entry point routing all 25 sub-skills (visual styles, open-source audio AI, retention polish, 3D upgrade, and parallel CPU cached rendering). |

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

### Open-Source Audio, Voice, Music & Mastering Suite
| Skill | Engine | Description |
|---|---|---|
| [`voice-studio`](skills/voice-studio/SKILL.md) | Pocket TTS / Qwen3 / VoxCPM2 / Kokoro | Free open-source AI voiceover, voice design, zero-shot voice cloning, word timestamps, SRT captions, and frame-accurate `lipsync.json`. |
| [`dialogue-studio`](skills/dialogue-studio/SKILL.md) | Dia2 / Multi-Cast | Multi-speaker character banter with laughs/sighs/gasps, stereo panning, conversational overlap, and per-character lip-sync curves. |
| [`sfx-foley`](skills/sfx-foley/SKILL.md) | MMAudio / TangoFlux / Synth | Frame-synced video-to-audio foley, neural text-to-SFX, and built-in zero-GPU procedural 48 kHz stereo foley synthesizer. |
| [`music-score`](skills/music-score/SKILL.md) | ACE-Step 1.5 / Synth | Royalty-free AI background music and style-matched CPU underscore composer with automatic `beats.json` beat grid export. |
| [`audio-master`](skills/audio-master/SKILL.md) | FFmpeg + Python / Demucs | Broadcast voice polish, sidechain auto-ducking, voice denoising (DeepFilterNet3 / FFmpeg), dual-pass EBU R128 `-14 LUFS` mastering, MP4 muxing, and QA. |

### Post-Production, Retention, 3D Upgrade & Fast CPU Rendering
| Skill | Engine | Description |
|---|---|---|
| [`retention-polish`](skills/retention-polish/SKILL.md) | Python + FFmpeg + GSAP | 3-pass viral retention editing (`1. Risers`, `2. Impacts`, `3. Keyframes`): adds synthesized 48 kHz stereo risers & impacts + smooth eased keyframe zoom/pan to any MP4, plus a creator retention motion-graphics renderer. |
| [`upgrade`](skills/upgrade/SKILL.md) | Three.js / Blender / R3F | 10-pass cinematic visual upgrade pipeline (Noise Displacement, Procedural Modeling, Instanced Foliage, PBR Materials, Shadow Mapping, Water Shader, Volumetric Light, Sky Lighting, Particle Systems, Bloom + Color Grading). |
| [`cpu-render`](skills/cpu-render/SKILL.md) | Parallel Chrome CDP + FFmpeg | Hardware-adaptive parallel CPU video renderer with output/chunk caching (`.render-cache/`), frame-key deduplication, `--draft` previews, SSIM/PSNR quality check, and 4-runner GitHub Actions CPU Matrix. |

---

## Direct CLI Usage

### 1. Fast Parallel CPU Rendering & Caching (`./render`)
```bash
# Inspect detected CPU cores, RAM worker cap, and FFmpeg encoders:
node kit/detect.mjs

# Parallel multi-core CPU render with automatic output & chunk caching:
./render skills/cpu-render/templates/hyperframes-starter/index.html --aspect 9:16 --fps 30 --out output.mp4

# Fast draft iteration -> full-quality cached audio mux:
./render my-scene/index.html --draft --out draft.mp4
./render my-scene/index.html --fps 30 --format png --crf 17 --audio audio/mix.wav --out final.mp4

# Compare visual parity (SSIM & PSNR) against a reference video:
node kit/quality.mjs reference.mp4 candidate.mp4
```

### 2. Build-Driven Skills (14 Styles — Parallel CPU + Caching Built In)
All 14 `build.py` skills (`anthropic`, `breakdown`, `dan-koe`, `graph`, `kurzgesagt`, `low-poly`, `map-route`, `minecraft`, `minimalistic-graphics`, `ps2`, `retention-polish`, `roblox`, `sims`, `vox`) share `kit/anim.py`:

```bash
# Quick PNG snapshot(s) + single contact sheet (saves ~80% vision tokens):
python3 skills/vox/build.py --default --snap 1.5,2.6,3.8

# Parallel CPU render with automatic caching (repeat runs hit .render-cache/ instantly):
python3 skills/graph/build.py my-growth-spec.json --workers auto --out growth.mp4

# Fast 15fps draft preview while iterating:
python3 skills/dan-koe/build.py --default --draft --out preview.mp4
```

### 3. Retention Polish (Risers, Impacts & Keyframes on Any MP4)
```bash
python3 skills/retention-polish/polish.py input.mp4 --out polished.mp4
python3 skills/retention-polish/polish.py input.mp4 --preset viral --out viral.mp4
```

### 4. Open-Source Audio Suite (CPU Out of the Box)
```bash
python3 skills/music-score/compose.py generate --style vox --duration 15 --out audio/music.wav
python3 skills/sfx-foley/foley.py spot cues.json --engine synth --out audio/sfx.wav
python3 skills/audio-master/master.py mix --music audio/music.wav --sfx audio/sfx.wav --video silent.mp4 --out audio/mix.wav --out-video final.mp4
```

---

## Repository Structure

```text
video-studio-skills/
├── install.sh                       # Installs all 26 skills + sets up kit/
├── render                           # Root CLI wrapper for parallel cached CPU rendering
├── .github/workflows/
│   ├── ci.yml                       # Automated verification across all 26 skills
│   └── render-video.yml             # Free 4-runner GitHub Actions Parallel CPU Matrix
├── kit/
│   ├── anim.py                      # Shared build driver with .render-cache/ & --workers auto
│   ├── render.mjs                   # Parallel CPU Playwright + CDP + FFmpeg frame renderer
│   ├── parallel_render.mjs          # Standalone parallel chunked & cached renderer (CDP + Mediabunny)
│   ├── detect.mjs                   # CPU/RAM/GPU/encoder hardware detector
│   ├── quality.mjs                  # FFmpeg SSIM + PSNR + ffprobe quality verifier
│   ├── words.py                     # Word-level audio-to-script aligner (Sherpa-ONNX Parakeet)
│   ├── setup.sh / setup.ps1         # Cross-platform dependency & font setup (+ --voice)
│   └── package.json                 # Three.js, GSAP, PixiJS, Mediabunny, Playwright, fonts
├── skills/                          # All 26 self-contained skill folders
└── tests/
    └── verify_all.py                # Automated 7-stage verification across all 26 skills
```

---

## Verification

Run the 7-stage end-to-end test suite across all 26 skills (YAML metadata, Python/JS/Bash syntax, live Playwright snapshots for all 14 `build.py` skills + cache hit check, parallel CPU MP4 rendering + `retention-polish` + `cpu-render` cold & cached runs, CPU audio suite `sfx-foley` + `music-score` + `audio-master`, `stick-figure`, `zach-d-films`, and structural validation):

```bash
python3 tests/verify_all.py
```

---

## License

MIT — see [LICENSE](LICENSE). Reference frames inside `skills/cartoon-3d-short/references/frames/` are included for style study only.
