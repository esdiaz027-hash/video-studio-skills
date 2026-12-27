#!/usr/bin/env node
/**
 * Unified Free Open-Source Parallel CPU Animation Renderer with Content-Addressable Caching.
 * Integrates & upgrades grokbot-render-pipeline directly inside video-studio-skills/kit/.
 *
 * Key speed + quality + low-token features:
 *  - Auto hardware detection (CPU cores, RAM cap, GPU vs --disable-gpu 2D fast path vs SwiftShader WebGL)
 *  - Multi-worker parallel headless Chrome rendering + instant FFmpeg stream-copy concat (-f concat -c copy)
 *  - Content-addressable output & chunk cache (.render-cache/) so unchanged renders / audio-only remuxes finish in milliseconds
 *  - Frame-key deduplication (window.getFrameKey) skipping identical hold frames with zero quality loss
 *  - Supports CDP (JPEG q94 or lossless PNG -> libx264 CRF 17-18) and Mediabunny WebCodecs
 *  - Supports --draft (540x960 @ 15fps) for fast iteration before full-res 1080x1920 parallel final render
 *  - Compact single-JSON output to minimize AI agent context token usage
 */
import http from "node:http";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import crypto from "node:crypto";
import { spawn, execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";
import { detectHardware } from "./detect.mjs";

const KIT_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(KIT_DIR, "..");
const require = createRequire(import.meta.url);
const { chromium } = require(path.join(KIT_DIR, "node_modules", "playwright"));

const EXTRA_ASSET_ROOTS = [
  KIT_DIR,
  ...(process.env.RENDER_ASSET_ROOTS || "")
    .split(path.delimiter)
    .map((s) => s.trim())
    .filter(Boolean),
];

const THREE_ROOTS = [
  path.join(KIT_DIR, "node_modules/three"),
  ...EXTRA_ASSET_ROOTS.map((r) => path.join(r, "node_modules/three")),
  ...EXTRA_ASSET_ROOTS.map((r) => path.join(r, "three")),
];

function safeResolve(baseDir, relPath) {
  if (!baseDir || !fs.existsSync(baseDir)) return null;
  const norm = path.posix.normalize("/" + relPath);
  const full = path.resolve(baseDir, "." + norm);
  if (full.includes("\0")) return null;
  if (full !== baseDir && !full.startsWith(baseDir + path.sep)) return null;
  return fs.existsSync(full) && fs.statSync(full).isFile() ? full : null;
}

function resolveThree(sub, rel) {
  for (const root of THREE_ROOTS) {
    const hit = safeResolve(path.join(root, sub), rel);
    if (hit) return hit;
  }
  return null;
}

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".ttf": "font/ttf",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".mp3": "audio/mpeg",
  ".wav": "audio/wav",
  ".wasm": "application/wasm",
};

function parseArgs(argv) {
  const opts = {
    target: null,
    out: null,
    aspect: "9:16",
    width: null,
    height: null,
    fps: 30,
    duration: null,
    start: 0,
    workers: "auto",
    mode: "auto", // auto | mediabunny | cdp
    format: "jpeg", // jpeg (fast, SSIM ~0.98) | png (lossless)
    crf: 18,
    preset: "veryfast",
    bitrate: 8_000_000,
    jpegQuality: 94,
    audio: null,
    dedupe: true,
    cache: true,
    cacheDir: path.join(REPO_ROOT, ".render-cache"),
    clearCache: false,
    draft: false,
    chunkIndex: null,
    chunkCount: null,
    concatDir: null,
    keepTemp: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--out" || a === "-o") opts.out = argv[++i];
    else if (a === "--aspect") opts.aspect = argv[++i];
    else if (a === "--width") opts.width = Number(argv[++i]);
    else if (a === "--height") opts.height = Number(argv[++i]);
    else if (a === "--fps") opts.fps = Number(argv[++i]);
    else if (a === "--duration" || a === "-d") opts.duration = Number(argv[++i]);
    else if (a === "--start") opts.start = Number(argv[++i]);
    else if (a === "--workers" || a === "-w") opts.workers = argv[++i] === "auto" ? "auto" : Number(argv[++i]);
    else if (a === "--mode") opts.mode = argv[++i];
    else if (a === "--format") opts.format = argv[++i];
    else if (a === "--crf") opts.crf = Number(argv[++i]);
    else if (a === "--preset") opts.preset = argv[++i];
    else if (a === "--bitrate") opts.bitrate = Number(argv[++i]);
    else if (a === "--jpeg-quality") opts.jpegQuality = Number(argv[++i]);
    else if (a === "--audio") opts.audio = argv[++i];
    else if (a === "--no-dedupe") opts.dedupe = false;
    else if (a === "--no-cache") opts.cache = false;
    else if (a === "--cache-dir") opts.cacheDir = path.resolve(argv[++i]);
    else if (a === "--clear-cache") opts.clearCache = true;
    else if (a === "--draft") opts.draft = true;
    else if (a === "--chunk-index") opts.chunkIndex = Number(argv[++i]);
    else if (a === "--chunk-count") opts.chunkCount = Number(argv[++i]);
    else if (a === "--concat-dir") opts.concatDir = argv[++i];
    else if (a === "--keep-temp") opts.keepTemp = true;
    else if (!a.startsWith("-") && !opts.target) opts.target = a;
  }
  if (opts.draft) {
    if (!opts.width) opts.width = opts.aspect.replace("x", ":") === "16:9" ? 960 : 540;
    if (!opts.height) opts.height = opts.aspect.replace("x", ":") === "16:9" ? 540 : 960;
    opts.fps = Math.min(opts.fps, 15);
    opts.preset = "ultrafast";
    opts.crf = Math.max(opts.crf, 22);
  }
  return opts;
}

function sha256File(filePath) {
  const h = crypto.createHash("sha256");
  h.update(fs.readFileSync(filePath));
  return h.digest("hex");
}

function computeSceneHash(projectDir, htmlFile, params) {
  const h = crypto.createHash("sha256");
  h.update("v2-parallel-cache\n");
  h.update(JSON.stringify(params));
  h.update("\nHTML:\n");
  h.update(fs.readFileSync(htmlFile));

  // Hash local sibling scene assets (JS/MJS/CSS/JSON/SVG) so edits invalidate cache automatically
  const exts = new Set([".js", ".mjs", ".css", ".json", ".svg", ".glsl", ".wgsl"]);
  let counted = 0;
  function walk(dir, depth) {
    if (depth > 2 || counted >= 80) return;
    let entries;
    try { entries = fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name)); }
    catch { return; }
    for (const ent of entries) {
      if (counted >= 80) break;
      if (ent.name.startsWith(".") || ent.name === "node_modules" || ent.name === "stills" || ent.name === "out") continue;
      const full = path.join(dir, ent.name);
      if (ent.isDirectory()) {
        walk(full, depth + 1);
      } else if (ent.isFile() && full !== htmlFile && exts.has(path.extname(ent.name).toLowerCase())) {
        try {
          const st = fs.statSync(full);
          if (st.size <= 2 * 1024 * 1024) {
            h.update("\nFILE:" + path.relative(projectDir, full) + "\n");
            h.update(fs.readFileSync(full));
            counted++;
          }
        } catch {}
      }
    }
  }
  walk(projectDir, 0);
  return h.digest("hex").slice(0, 24);
}

function startPipelineServer({ projectDir, htmlFile, uploadDir }) {
  const routes = {
    "/__pipeline/mediabunny.min.mjs": path.join(KIT_DIR, "node_modules/mediabunny/dist/bundles/mediabunny.min.mjs"),
    "/__pipeline/pixi.min.mjs": path.join(KIT_DIR, "node_modules/pixi.js/dist/pixi.min.mjs"),
  };

  const server = http.createServer((req, res) => {
    const urlObj = new URL(req.url || "/", "http://127.0.0.1");
    const pathname = decodeURIComponent(urlObj.pathname);

    if (pathname === "/favicon.ico") {
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === "POST" && pathname === "/__pipeline/upload-chunk") {
      const id = urlObj.searchParams.get("id") || "chunk";
      const safeId = id.replace(/[^a-zA-Z0-9._-]/g, "_");
      const outPath = path.join(uploadDir, safeId);
      const ws = fs.createWriteStream(outPath);
      req.pipe(ws);
      ws.on("finish", () => {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ ok: true, path: outPath }));
      });
      ws.on("error", (err) => {
        res.writeHead(500);
        res.end(String(err));
      });
      return;
    }

    if (routes[pathname] && fs.existsSync(routes[pathname])) {
      res.writeHead(200, { "Content-Type": "text/javascript; charset=utf-8", "Cache-Control": "public, max-age=3600" });
      fs.createReadStream(routes[pathname]).pipe(res);
      return;
    }

    let filePath = null;
    if (pathname === "/" || pathname === "/index.html" || pathname === "/external/" + path.basename(htmlFile)) {
      filePath = htmlFile;
    } else if (pathname.startsWith("/external/")) {
      filePath = safeResolve(projectDir, pathname.slice("/external/".length));
    } else {
      const rel = pathname.slice(1);
      filePath = safeResolve(projectDir, rel);
      if (!filePath && pathname.startsWith("/fonts/")) filePath = safeResolve(path.join(KIT_DIR, "fonts"), pathname.slice("/fonts/".length));
      if (!filePath && pathname.startsWith("/three/addons/")) filePath = resolveThree("examples/jsm", pathname.slice("/three/addons/".length));
      if (!filePath && pathname.startsWith("/three/examples/jsm/")) filePath = resolveThree("examples/jsm", pathname.slice("/three/examples/jsm/".length));
      if (!filePath && pathname.startsWith("/three/build/")) filePath = resolveThree("build", pathname.slice("/three/build/".length));
      if (!filePath && pathname.startsWith("/three/")) filePath = resolveThree("build", pathname.slice("/three/".length));
      if (!filePath && pathname.startsWith("/vendor/three/addons/")) filePath = resolveThree("examples/jsm", pathname.slice("/vendor/three/addons/".length));
      if (!filePath && pathname.startsWith("/vendor/three/")) filePath = resolveThree("build", pathname.slice("/vendor/three/".length));
      if (!filePath && pathname === "/vendor/gsap.min.js") {
        filePath = safeResolve(path.join(KIT_DIR, "vendor"), "gsap.min.js")
          || safeResolve(path.join(KIT_DIR, "node_modules/gsap/dist"), "gsap.min.js");
      }
      if (!filePath) {
        for (const root of EXTRA_ASSET_ROOTS) {
          filePath = safeResolve(root, rel);
          if (filePath) break;
        }
      }
    }

    if (!filePath) {
      res.writeHead(404);
      res.end("Not found: " + pathname);
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream", "Cache-Control": "public, max-age=3600" });
    fs.createReadStream(filePath).pipe(res);
  });

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      resolve({
        baseUrl: `http://127.0.0.1:${server.address().port}`,
        close: () => new Promise((r) => server.close(r)),
      });
    });
  });
}

function detectNeedsWebGL(htmlFile) {
  try {
    const html = fs.readFileSync(htmlFile, "utf8");
    return /WebGLRenderer|getContext\(\s*["']webgl|PIXI\.Application|pixi\.min\.mjs|pixi\.js|new THREE\./i.test(html);
  } catch {
    return false;
  }
}

function getBrowserLaunchOptions(hw, needWebGL = false) {
  const args = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--autoplay-policy=no-user-gesture-required",
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--font-render-hinting=none",
    "--hide-scrollbars",
    "--mute-audio",
  ];
  if (hw.gpuAvailable) {
    args.push("--enable-gpu", "--ignore-gpu-blocklist");
  } else if (needWebGL) {
    args.push("--ignore-gpu-blocklist", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader");
  } else {
    // 2D/SVG/GSAP/Canvas fast path: ~5.4x faster per frame on CPU than SwiftShader
    args.push("--disable-gpu", "--disable-software-rasterizer");
  }
  const opts = { headless: true, args };
  const envBin = process.env.RENDER_BROWSER || process.env.CHROME_PATH;
  if (envBin && fs.existsSync(envBin)) {
    opts.executablePath = envBin;
  } else if (!fs.existsSync(chromium.executablePath()) && hw.browserPath) {
    opts.executablePath = hw.browserPath;
  }
  return opts;
}

async function initPage(page, url) {
  await page.addInitScript(() => {
    window.__pipelineHfSeek = false;
    window.__hfThreeTime = 0;
    const origAdd = window.addEventListener.bind(window);
    window.addEventListener = function (type, listener, options) {
      if (type === "hf-seek") window.__pipelineHfSeek = true;
      return origAdd(type, listener, options);
    };
  });
  await page.goto(url, { waitUntil: "networkidle", timeout: 60000 });
  await page.waitForFunction(() => {
    const ok =
      (window.READY === true && typeof window.seekTo === "function") ||
      (Boolean(window.ready) && typeof window.at === "function") ||
      typeof window.__renderFrame === "function" ||
      Boolean(window.__timelines && window.__timelines.main) ||
      Boolean(window.__pipelineHfSeek);
    if (!ok) return false;
    if ("__built" in window && !window.__built) return false;
    return true;
  }, null, { timeout: 120000 });
  await page.evaluate(async () => {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    if (window.__hf && window.__hf.buildReady) await Promise.all(Object.values(window.__hf.buildReady));
  });
}

async function probeScene(page, width, height) {
  return page.evaluate(async ({ width, height }) => {
    const rootDur = Number(document.getElementById("root")?.getAttribute("data-duration") || 0);
    const duration =
      Number(window.DUR) ||
      Number(window.EXPLAINER_META?.duration) ||
      rootDur ||
      (window.__timelines?.main ? window.__timelines.main.duration() : 0) ||
      (window.info?.n ? window.info.n / 30 : 0) ||
      10;

    const protocol =
      typeof window.seekTo === "function" ? "seekTo" :
      typeof window.__renderFrame === "function" ? "renderFrame" :
      typeof window.at === "function" ? "at" :
      (window.__timelines?.main || window.__pipelineHfSeek) ? "hf-seek" : "unknown";

    const canvases = [...document.querySelectorAll("canvas")].filter((c) => {
      const r = c.getBoundingClientRect();
      return r.width >= width * 0.98 && r.height >= height * 0.98 && getComputedStyle(c).display !== "none";
    });
    const visibleText = (document.body.innerText || "").trim();
    const hasSvg = document.querySelectorAll("svg").length > 0;
    const isPureCanvas = canvases.length === 1 && visibleText.length === 0 && !hasSvg;

    let webcodecsH264 = false;
    if (typeof VideoEncoder !== "undefined") {
      try {
        const s = await VideoEncoder.isConfigSupported({
          codec: "avc1.420028", width, height, bitrate: 8_000_000, framerate: 30,
        });
        webcodecsH264 = Boolean(s.supported);
      } catch {}
    }
    return { duration, protocol, isPureCanvas, webcodecsH264, hasFrameKey: typeof window.getFrameKey === "function" };
  }, { width, height });
}

function concatAndMux({ chunkPaths, outPath, audioPath }) {
  fs.mkdirSync(path.dirname(path.resolve(outPath)), { recursive: true });
  const listPath = path.join(path.dirname(chunkPaths[0]), "concat.txt");
  fs.writeFileSync(
    listPath,
    chunkPaths.map((p) => `file '${path.resolve(p).replace(/'/g, "'\\''")}'`).join("\n") + "\n"
  );

  const tmpVideo = audioPath ? `${outPath}.silent.mp4` : outPath;
  if (chunkPaths.length === 1) {
    fs.copyFileSync(chunkPaths[0], tmpVideo);
  } else {
    execFileSync("ffmpeg", [
      "-y", "-v", "error",
      "-f", "concat", "-safe", "0",
      "-i", listPath,
      "-c", "copy",
      "-movflags", "+faststart",
      tmpVideo,
    ]);
  }

  if (audioPath && fs.existsSync(audioPath)) {
    execFileSync("ffmpeg", [
      "-y", "-v", "error",
      "-i", tmpVideo,
      "-i", path.resolve(audioPath),
      "-c:v", "copy",
      "-c:a", "aac", "-b:a", "192k",
      "-shortest",
      "-movflags", "+faststart",
      outPath,
    ]);
    if (tmpVideo !== outPath && fs.existsSync(tmpVideo)) fs.unlinkSync(tmpVideo);
  }
}

async function renderChunkMediabunny({ browserOpts, pageUrl, width, height, fps, startTime, frameStart, frameEnd, chunkId, bitrate, dedupe }) {
  const browser = await chromium.launch(browserOpts);
  try {
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    await initPage(page, pageUrl);

    return await page.evaluate(async ({ fps, startTime, frameStart, frameEnd, chunkId, bitrate, dedupe }) => {
      const mb = await import("/__pipeline/mediabunny.min.mjs");
      const canvas = document.querySelector("canvas");
      const output = new mb.Output({
        format: new mb.Mp4OutputFormat({ fastStart: "in-memory" }),
        target: new mb.BufferTarget(),
      });
      const source = new mb.CanvasSource(canvas, { codec: "avc", bitrate, keyFrameInterval: 2 });
      output.addVideoTrack(source, { frameRate: fps });
      await output.start();

      const seekFrame = async (f) => {
        const t = startTime + f / fps;
        if (typeof window.seekTo === "function") window.seekTo(t);
        else if (typeof window.__renderFrame === "function") window.__renderFrame(t, f);
        else if (typeof window.at === "function") window.at(f);
        else {
          window.__hfThreeTime = t;
          if (window.__timelines?.main) window.__timelines.main.pause(t, false);
          window.dispatchEvent(new CustomEvent("hf-seek", { detail: { time: t } }));
          await new Promise((r) => requestAnimationFrame(r));
        }
      };

      const frameDur = 1 / fps;
      let rendered = 0, deduped = 0, lastKey = null;
      for (let f = frameStart; f < frameEnd; f++) {
        const localIdx = f - frameStart;
        const t = startTime + f / fps;
        const key = (dedupe && typeof window.getFrameKey === "function") ? String(window.getFrameKey(t, f)) : null;
        if (key !== null && key === lastKey) {
          deduped++;
        } else {
          await seekFrame(f);
          rendered++;
          lastKey = key;
        }
        await source.add(localIdx * frameDur, frameDur, { keyFrame: localIdx === 0 });
      }
      await output.finalize();
      const buf = output.target.buffer;
      const resp = await fetch(`/__pipeline/upload-chunk?id=${encodeURIComponent(chunkId)}`, { method: "POST", body: buf });
      if (!resp.ok) throw new Error("Chunk upload failed: " + resp.status);
      return { rendered, deduped, cached: false, bytes: buf.byteLength };
    }, { fps, startTime, frameStart, frameEnd, chunkId, bitrate, dedupe });
  } finally {
    await browser.close();
  }
}

async function renderChunkCDP({ browserOpts, pageUrl, width, height, fps, startTime, frameStart, frameEnd, chunkPath, format, crf, preset, jpegQuality, dedupe, hw, ffThreads }) {
  const browser = await chromium.launch(browserOpts);
  try {
    const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
    const page = await context.newPage();
    const cdp = await context.newCDPSession(page);
    await initPage(page, pageUrl);

    const usePng = format === "png";
    const encArgs = hw.recommendedH264 === "h264_nvenc"
      ? ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", String(crf)]
      : ["-c:v", "libx264", "-preset", preset, "-crf", String(crf), "-threads", String(ffThreads), "-g", String(fps * 2)];

    const ffArgs = [
      "-y", "-v", "error",
      "-f", "image2pipe",
      "-vcodec", usePng ? "png" : "mjpeg",
      "-framerate", String(fps),
      "-i", "-",
      ...encArgs,
      ...(usePng
        ? ["-pix_fmt", "yuv420p"]
        : ["-vf", "scale=in_range=full:out_range=tv,format=yuv420p", "-color_range", "tv", "-pix_fmt", "yuv420p"]),
      "-movflags", "+faststart",
      chunkPath,
    ];

    const ff = spawn("ffmpeg", ffArgs, { stdio: ["pipe", "ignore", "pipe"] });
    let errLog = "";
    ff.stderr.on("data", (d) => (errLog += d.toString()));
    const ffDone = new Promise((resolve, reject) => {
      ff.on("error", reject);
      ff.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`FFmpeg chunk exited ${code}: ${errLog}`))));
    });

    let rendered = 0, deduped = 0, lastKey = null, lastBuf = null;
    for (let f = frameStart; f < frameEnd; f++) {
      const t = startTime + f / fps;
      const key = dedupe
        ? await page.evaluate(({ t, f }) => (typeof window.getFrameKey === "function" ? String(window.getFrameKey(t, f)) : null), { t, f })
        : null;

      let buf;
      if (key !== null && key === lastKey && lastBuf) {
        buf = lastBuf;
        deduped++;
      } else {
        await page.evaluate(async ({ t, f }) => {
          if (typeof window.seekTo === "function") window.seekTo(t);
          else if (typeof window.__renderFrame === "function") window.__renderFrame(t, f);
          else if (typeof window.at === "function") window.at(f);
          else {
            window.__hfThreeTime = t;
            if (window.__timelines?.main) window.__timelines.main.pause(t, false);
            window.dispatchEvent(new CustomEvent("hf-seek", { detail: { time: t } }));
            await new Promise((r) => requestAnimationFrame(r));
          }
        }, { t, f });
        const shotParams = usePng
          ? { format: "png", fromSurface: true }
          : { format: "jpeg", quality: jpegQuality, fromSurface: true };
        const { data } = await cdp.send("Page.captureScreenshot", shotParams);
        buf = Buffer.from(data, "base64");
        rendered++;
        lastKey = key;
        lastBuf = buf;
      }

      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once("drain", r));
      }
    }
    ff.stdin.end();
    await ffDone;
    return { rendered, deduped, cached: false, bytes: fs.statSync(chunkPath).size };
  } finally {
    await browser.close();
  }
}

async function main() {
  const opts = parseArgs(process.argv.slice(2));
  const t0 = Date.now();

  if (opts.clearCache) {
    fs.rmSync(opts.cacheDir, { recursive: true, force: true });
    console.log(JSON.stringify({ ok: true, clearedCache: opts.cacheDir }));
    if (!opts.target && !opts.concatDir) return;
  }

  // Concat-only mode (for GitHub Actions final assembly job)
  if (opts.concatDir) {
    if (!opts.out) throw new Error("--out is required with --concat-dir");
    const files = fs.readdirSync(opts.concatDir)
      .filter((f) => f.endsWith(".mp4"))
      .sort()
      .map((f) => path.join(opts.concatDir, f));
    if (files.length === 0) throw new Error("No .mp4 chunks found in " + opts.concatDir);
    concatAndMux({ chunkPaths: files, outPath: opts.out, audioPath: opts.audio });
    console.log(JSON.stringify({ ok: true, mode: "concat", chunks: files.length, out: path.resolve(opts.out), elapsedMs: Date.now() - t0 }));
    return;
  }

  if (!opts.target || !opts.out) {
    console.error("Usage: ./render <index.html|dir> --out <out.mp4> [--aspect 9:16|16:9] [--fps 30] [--workers auto|N] [--format jpeg|png] [--draft] [--no-cache] [--audio mix.wav]");
    process.exit(2);
  }

  let htmlFile = path.resolve(opts.target);
  if (fs.existsSync(htmlFile) && fs.statSync(htmlFile).isDirectory()) {
    htmlFile = path.join(htmlFile, "index.html");
  }
  if (!fs.existsSync(htmlFile)) throw new Error("Target HTML not found: " + htmlFile);
  const projectDir = path.dirname(htmlFile);

  const normAspect = opts.aspect.replace("x", ":") === "16:9" ? "16:9" : "9:16";
  const width = opts.width || (normAspect === "9:16" ? 1080 : 1920);
  const height = opts.height || (normAspect === "9:16" ? 1920 : 1080);

  const audioHash = opts.audio && fs.existsSync(opts.audio) ? sha256File(path.resolve(opts.audio)).slice(0, 16) : "none";
  const sceneHash = computeSceneHash(projectDir, htmlFile, {
    width, height, fps: opts.fps, duration: opts.duration, start: opts.start,
    mode: opts.mode, format: opts.format, crf: opts.crf, preset: opts.preset,
    jpegQuality: opts.jpegQuality, bitrate: opts.bitrate, dedupe: opts.dedupe,
    chunkIndex: opts.chunkIndex, chunkCount: opts.chunkCount,
  });
  const finalCacheKey = `${sceneHash}_${audioHash}`;
  const outCacheDir = path.join(opts.cacheDir, "outputs");
  const chunkCacheDir = path.join(opts.cacheDir, "chunks");
  const cachedFinalPath = path.join(outCacheDir, `${finalCacheKey}.mp4`);

  // Instant full-video cache hit (skips launching Chromium and FFmpeg completely!)
  if (opts.cache && fs.existsSync(cachedFinalPath)) {
    fs.mkdirSync(path.dirname(path.resolve(opts.out)), { recursive: true });
    fs.copyFileSync(cachedFinalPath, opts.out);
    console.log(JSON.stringify({
      ok: true,
      cached: true,
      cacheKey: finalCacheKey,
      out: path.resolve(opts.out),
      width,
      height,
      fps: opts.fps,
      totalMs: Date.now() - t0,
      sizeBytes: fs.statSync(opts.out).size,
    }));
    return;
  }

  const hw = detectHardware(chromium);
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "video-studio-render-"));
  const server = await startPipelineServer({ projectDir, htmlFile, uploadDir: tmpDir });
  const pageUrl = `${server.baseUrl}/external/${path.basename(htmlFile)}?aspect=${encodeURIComponent(normAspect)}&capture=1`;

  try {
    const needWebGL = detectNeedsWebGL(htmlFile);
    const browserOpts = getBrowserLaunchOptions(hw, needWebGL);
    const probeBrowser = await chromium.launch(browserOpts);
    let sceneInfo;
    try {
      const ctx = await probeBrowser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
      const page = await ctx.newPage();
      await initPage(page, pageUrl);
      sceneInfo = await probeScene(page, width, height);
    } finally {
      await probeBrowser.close();
    }

    const totalDur = opts.duration !== null ? opts.duration : Math.max(0.1, sceneInfo.duration - opts.start);
    const totalFrames = Math.max(1, Math.round(totalDur * opts.fps));

    let globalStartFrame = 0;
    let globalEndFrame = totalFrames;
    if (opts.chunkIndex !== null && opts.chunkCount !== null) {
      const perNode = Math.ceil(totalFrames / opts.chunkCount);
      globalStartFrame = Math.min(totalFrames, opts.chunkIndex * perNode);
      globalEndFrame = Math.min(totalFrames, globalStartFrame + perNode);
    }
    const myFrames = Math.max(0, globalEndFrame - globalStartFrame);

    const selectedMode =
      opts.mode !== "auto" ? opts.mode :
      (hw.gpuAvailable && sceneInfo.isPureCanvas && sceneInfo.webcodecsH264) ? "mediabunny" :
      "cdp";

    const workers = Math.max(1, Math.min(
      opts.workers === "auto" ? hw.recommendedWorkers : opts.workers,
      myFrames
    ));

    if (opts.cache) {
      fs.mkdirSync(outCacheDir, { recursive: true });
      fs.mkdirSync(chunkCacheDir, { recursive: true });
    }

    const chunks = [];
    const baseChunk = Math.floor(myFrames / workers);
    const rem = myFrames % workers;
    let cur = globalStartFrame;
    for (let i = 0; i < workers; i++) {
      const count = baseChunk + (i < rem ? 1 : 0);
      if (count <= 0) continue;
      const chunkId = `chunk_${String(i).padStart(3, "0")}.mp4`;
      const chunkKey = `${sceneHash}_${selectedMode}_${cur}_${cur + count}`;
      chunks.push({
        idx: i,
        chunkId,
        chunkPath: path.join(tmpDir, chunkId),
        cachePath: path.join(chunkCacheDir, `${chunkKey}.mp4`),
        frameStart: cur,
        frameEnd: cur + count,
      });
      cur += count;
    }

    const tRender0 = Date.now();
    const workerStats = await Promise.all(chunks.map(async (c) => {
      // Chunk-level cache hit (e.g., audio changed or previous render resumed)
      if (opts.cache && fs.existsSync(c.cachePath)) {
        fs.copyFileSync(c.cachePath, c.chunkPath);
        return { rendered: 0, deduped: c.frameEnd - c.frameStart, cached: true, bytes: fs.statSync(c.chunkPath).size };
      }
      const st = selectedMode === "mediabunny"
        ? await renderChunkMediabunny({
            browserOpts, pageUrl, width, height, fps: opts.fps,
            startTime: opts.start, frameStart: c.frameStart, frameEnd: c.frameEnd,
            chunkId: c.chunkId, bitrate: opts.bitrate, dedupe: opts.dedupe,
          })
        : await renderChunkCDP({
            browserOpts, pageUrl, width, height, fps: opts.fps,
            startTime: opts.start, frameStart: c.frameStart, frameEnd: c.frameEnd,
            chunkPath: c.chunkPath, format: opts.format, crf: opts.crf, preset: opts.preset,
            jpegQuality: opts.jpegQuality, dedupe: opts.dedupe, hw,
            ffThreads: Math.max(1, Math.floor(hw.cpus / workers)),
          });
      if (opts.cache && fs.existsSync(c.chunkPath)) {
        try { fs.copyFileSync(c.chunkPath, c.cachePath); } catch {}
      }
      return st;
    }));
    const renderMs = Date.now() - tRender0;

    const tConcat0 = Date.now();
    concatAndMux({ chunkPaths: chunks.map((c) => c.chunkPath), outPath: opts.out, audioPath: opts.audio });
    const concatMs = Date.now() - tConcat0;

    if (opts.cache && fs.existsSync(opts.out)) {
      try { fs.copyFileSync(opts.out, cachedFinalPath); } catch {}
    }

    const totalMs = Date.now() - t0;
    const totalRendered = workerStats.reduce((s, w) => s + w.rendered, 0);
    const totalDeduped = workerStats.reduce((s, w) => s + w.deduped, 0);
    const cachedChunks = workerStats.filter((w) => w.cached).length;

    console.log(JSON.stringify({
      ok: true,
      cached: false,
      cachedChunks,
      totalChunks: chunks.length,
      cacheKey: finalCacheKey,
      out: path.resolve(opts.out),
      mode: selectedMode,
      format: opts.format,
      protocol: sceneInfo.protocol,
      workers,
      width,
      height,
      fps: opts.fps,
      frames: myFrames,
      renderedFrames: totalRendered,
      dedupedFrames: totalDeduped,
      renderMs,
      concatMs,
      totalMs,
      msPerFrame: Number((totalMs / Math.max(1, myFrames)).toFixed(1)),
      effectiveFps: Number((myFrames / (totalMs / 1000)).toFixed(2)),
      sizeBytes: fs.statSync(opts.out).size,
      encoder: selectedMode === "mediabunny" ? "webcodecs-avc" : hw.recommendedH264,
    }));
  } finally {
    await server.close();
    if (!opts.keepTemp) fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
