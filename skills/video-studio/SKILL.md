---
name: video-studio
description: All-in-one video creation, animation, open-source audio/voice AI, viral retention editing, 3D visual upgrade, and fast parallel CPU cached rendering studio combining all 25 sub-skills (cartoon-3d-short, zach-d-films, zach-3d-films, stick-figure, vox, kurzgesagt, anthropic, breakdown, map-route, graph, dan-koe, minimalistic-graphics, minecraft, roblox, low-poly, ps2, sims, voice-studio, dialogue-studio, sfx-foley, music-score, audio-master, retention-polish, upgrade, and cpu-render). Use when the user runs /video-studio or asks to create, edit, voice, score, polish, render fast on CPU, combine, or upgrade any animated short, reel, explainer, motion graphic, or 3D video.
---
# Video Studio — Unified Video, Audio & Fast CPU Rendering Studio

Unifies all **25 video, animation, open-source audio AI, retention-editing, 3D upgrade, and parallel CPU cached rendering skills** into one low-token workflow.

## Low-Token Fast-CPU Workflow

1. **Route once:** Pick the visual style (+ optional audio, `retention-polish`, `upgrade`, `cpu-render`) from the catalog below and load only the needed sub-skill(s) via `lookup_skill` / `lookup_skills`.
2. **Preview cheaply:** Render `--snap t1,t2,t3` and inspect **one** `sheet.png` contact sheet (~80% fewer vision tokens than separate PNGs), or use `--draft` for quick motion checks.
3. **Render fast on CPU with caching:** Both `build.py` (`kit/anim.py`) and `./render` (`kit/parallel_render.mjs`) default to `--workers auto` (multi-core CPU + `--disable-gpu` 2D fast path) and `.render-cache/` content-addressed caching so unchanged video chunks/audio remuxes finish in milliseconds at identical `CRF 17–18` H.264 quality.

---

## Complete Skill Catalog (25 Sub-Skills)

### 1. Story & Explainer Shorts
| Skill | Engine | Best For |
|---|---|---|
| `cartoon-3d-short` | Three.js + Remotion | 55–70s 2D bean-head characters in an inked 3D town with SFX & march score |
| `zach-d-films` / `zach-3d-films` | Three.js + Playwright | 9:16 3D cartoon "what if" explainers, slow-mo impacts, red force ripples, word captions |
| `stick-figure` | Canvas 2D + Playwright | 30–45s bright stick-figure explainers with thick ink outlines, whip cuts, cartoon SFX |
| `vox` | Three.js + Natural Earth | Paper-collage stop-motion map explainers with halftone cutouts, red yarn, highlighter serif |
| `kurzgesagt` | SVG + GSAP | Flat-vector space & science explainers with twinkling stars, crescent planets, pill labels |
| `anthropic` | WebGL Shaders | Quiet "locked horizon" launch films: 8 procedural worlds cutting around one curved horizon |

### 2. Data, Tech & Minimal Motion Graphics
| Skill | Engine | Best For |
|---|---|---|
| `breakdown` | Three.js | 3D exploded-view device teardowns on a dark backdrop with leader lines & callouts |
| `map-route` | Three.js | Clean white 3D city map with self-drawing route, bouncing red pin, ETA & destination card |
| `graph` | SVG + GSAP | Minimal self-drawing line chart with a large animated counter (light or dark mode) |
| `dan-koe` | SVG + GSAP | Minimal B&W branching hairline tree from one dot, lit tips, pulse ring, quiet lowercase text |
| `minimalistic-graphics` | SVG + GSAP | Minimal B&W rising steps with hopping white dot, top orbit, calm lowercase text |

### 3. Retro & Game-World 3D Shorts
| Skill | Engine | Best For |
|---|---|---|
| `minecraft` | Three.js | Voxel blocky cottage building block-by-block with 16×16 textures & pixel-font title |
| `roblox` | Three.js | Blocky rounded-plastic characters in a bright room ("The floor is lava") with bold captions |
| `low-poly` | Three.js | PS1/N64 low-res 3D with vertex wobble, dithering, snow, and yellow outlined captions |
| `ps2` | Three.js | Early-2000s night police chase with wet neon streets, fog, radar HUD, `MISSION PASSED` |
| `sims` | Three.js | 2004 life-sim cutaway house, floating crystal, glossy blue need bars, pop-up messages |

### 4. Open-Source Audio, Voice, Music & Mastering (100% Free)
| Skill | Engine | Best For |
|---|---|---|
| `voice-studio` | Pocket TTS / Qwen3 / VoxCPM2 / Kokoro | AI voiceover, voice design, voice cloning, SRT & `lipsync.json` |
| `dialogue-studio` | Dia2 / Multi-Cast | Multi-speaker character banter with laughs/gasps, stereo panning & per-speaker lip-sync |
| `sfx-foley` | MMAudio / TangoFlux / Synth | Frame-synced video-to-audio foley & cue-sheet 48 kHz stereo spot SFX |
| `music-score` | ACE-Step 1.5 / Synth | Style-matched royalty-free underscores & `beats.json` beat grid |
| `audio-master` | FFmpeg + Python / Demucs | Sidechain auto-ducking, voice denoising, -14 LUFS mastering, MP4 mux & QA |

### 5. Post-Production, Retention, Upgrade & Fast CPU Rendering
| Skill | Engine | Best For |
|---|---|---|
| `retention-polish` | Python + FFmpeg + GSAP | 3-pass viral polish (1. Risers, 2. Impacts, 3. Keyframes) on any MP4 + retention overlay motion graphics |
| `upgrade` | Three.js / Blender / R3F | 10-pass cinematic 3D visual upgrade pipeline (Noise → PBR → Shadows → Water → Volumetric → Bloom) |
| `cpu-render` | Parallel Chrome CDP + FFmpeg | 4×–8× faster multi-core CPU rendering, chunk/output caching, SSIM/PSNR check & GitHub Actions CPU Matrix |

## Chaining Patterns
- **Single style:** `/video-studio <style> <topic>`
- **Full sound + polish:** `/video-studio <style> <topic>` → `voice-studio` + `music-score` + `sfx-foley` → `audio-master` → `retention-polish`
- **Cinematic 3D + fast CPU:** `/video-studio <3d-style> <topic> + upgrade + cpu-render`