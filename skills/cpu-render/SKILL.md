---
name: cpu-render
description: Hardware-adaptive parallel CPU video rendering & content-addressed caching skill (multi-core headless Chrome CDP + FFmpeg stream-copy concat, --disable-gpu 2D fast path, frame-key deduplication, chunk/output caching, SSIM/PSNR quality verification, and 4-runner GitHub Actions CPU Matrix). Renders animations 4x-8x faster on CPU at identical H.264 quality while cutting agent token usage via cached chunks, compact JSON output, and single-sheet visual QA. Use when the user runs /cpu-render or asks to speed up CPU rendering, enable render caching, reduce tokens during video creation, benchmark quality, or offload renders to GitHub Actions.
---
# /cpu-render — Fast Parallel CPU Rendering, Caching & Low-Token Workflow

Renders any browser-based animation (`build.py` skills, HTML/CSS/SVG/GSAP, Canvas 2D, PixiJS v8, Three.js) **4×–8× faster on CPU** at identical H.264 broadcast quality, with **content-addressed caching** so unchanged videos or audio-only remuxes finish in milliseconds and **compact agent workflows** that drastically cut token usage.

---

## Why It's Faster on CPU (Same Quality, Less Tokens)

1. **Auto-Parallel CPU Workers (`--workers auto`):** Detects CPU cores and available RAM (`kit/detect.mjs`), splits frames across up to 8 parallel Chromium workers, and stitches chunks with zero re-encoding (`ffmpeg -f concat -c copy`).
2. **2D CPU Fast Path (`--disable-gpu`):** Automatically uses `--disable-gpu` for 2D DOM/SVG/GSAP/Canvas scenes (**~5.4× faster per frame** on CPU than SwiftShader) and SwiftShader only for WebGL/Three.js/PixiJS.
3. **Content-Addressable Output & Chunk Caching (`.render-cache/`, ON by default):**
   - Full-output cache hit copies the exact `.mp4` in **~5 ms** with 0 browsers launched.
   - Chunk-level cache reuses already-rendered video chunks when you swap `--audio` or resume an interrupted render.
   - Pass `--no-cache` to force a clean render or `--clear-cache` to wipe `.render-cache/`.
4. **Identical-Frame Skipping (`window.getFrameKey(t, f)`):** Any scene exposing `window.getFrameKey` automatically reuses the previous screenshot across static holds with zero visual difference.
5. **Low-Token Agent Protocol:**
   - Emits a single compact JSON summary (`ok`, `cached`, `workers`, `msPerFrame`, `sizeBytes`, `out`) instead of noisy per-frame stdout logs.
   - Always preview via `--snap t1,t2,t3` and inspect **one** `sheet.png` contact sheet instead of 5 separate full-res PNGs (~80% fewer vision tokens).
   - Use `--draft` (`540×960 @ 15fps`) when iterating layout/timing, then run full-res parallel render (`1080×1920 @ 30fps, CRF 17–18`) once approved.

---

## Quick CLI

```bash
# 1. Inspect detected CPU cores, RAM worker cap, and FFmpeg encoders
node kit/detect.mjs

# 2. Fast parallel CPU render with automatic caching (default: CDP JPEG q94 + libx264 CRF 18)
./render path/to/index.html --aspect 9:16 --fps 30 --out output.mp4

# 3. Pixel-exact lossless frame capture (PNG -> libx264 CRF 17)
./render path/to/index.html --format png --crf 17 --out archival.mp4

# 4. Fast draft iteration (half-res 15fps) -> then full quality with audio mux
./render path/to/index.html --draft --out draft.mp4
./render path/to/index.html --fps 30 --audio audio/mix.wav --out final.mp4

# 5. Built-in build.py skills automatically use parallel CPU + caching via kit/anim.py:
python3 skills/graph/build.py --default --workers auto --out graph.mp4
python3 skills/dan-koe/build.py --default --draft --out preview.mp4

# 6. Verify visual parity (SSIM & PSNR) against a single-threaded reference
node kit/quality.mjs reference.mp4 candidate.mp4
```

## Free GitHub Actions 4-Runner CPU Matrix

For long 3D episodes, trigger **Actions → Parallel Animation Render (Free CPU Matrix)** (`.github/workflows/render-video.yml`) to split rendering across 4 parallel `ubuntu-latest` CPU runners and download the stitched `final-video` artifact.

## Starter Templates
- `skills/cpu-render/templates/hyperframes-starter/index.html` — HTML/CSS/DOM template with `window.getFrameKey` hold skipping
- `skills/cpu-render/templates/pixi-starter/index.html` — PixiJS v8 deterministic canvas template with `window.getFrameKey`
