#!/usr/bin/env node
/**
 * Shared Playwright + Parallel CPU CDP Renderer for kit/anim.py.
 * Serves a generated HTML template + kit assets (fonts, GSAP, Three.js) over localhost,
 * seeks GSAP timelines or Three.js/WebGL hf-seek listeners frame-by-frame, and outputs
 * either PNG snapshots (--snap) or an H.264 MP4 encoded across parallel CPU workers
 * (using --disable-gpu 2D fast path on CPU-only boxes, SwiftShader for WebGL/Three.js,
 * and lossless FFmpeg stream-copy chunk concatenation).
 */
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn, execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import { detectHardware } from './detect.mjs';

const KIT = path.dirname(fileURLToPath(import.meta.url));
const cfgPath = process.argv[2];
if (!cfgPath) {
  console.error('Usage: node kit/render.mjs <config.json>');
  process.exit(2);
}

const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
const {
  htmlPath,
  extraRoots = [],
  width = 1080,
  height = 1920,
  fps = 30,
  duration = 4.0,
  three = false,
  workers: workersCfg = 'auto',
  format = 'png',
  draft = false,
  snaps = null,
  snapDir = null,
  outVideo = null,
} = cfg;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.woff2': 'font/woff2',
  '.woff': 'font/woff',
  '.ttf': 'font/ttf',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
};

function safeResolve(baseDir, relPath) {
  const full = path.resolve(baseDir, '.' + path.posix.normalize('/' + relPath));
  if (full.includes('\0')) return null;
  if (full !== baseDir && !full.startsWith(baseDir + path.sep)) return null;
  return full;
}

function resolveRequest(urlPath) {
  const clean = decodeURIComponent(urlPath.split('?')[0]);
  if (clean === '/' || clean === '/index.html') return htmlPath;
  if (clean.startsWith('/vendor/three/addons/')) {
    return safeResolve(path.join(KIT, 'node_modules/three/examples/jsm'), clean.slice('/vendor/three/addons/'.length));
  }
  if (clean.startsWith('/vendor/three/')) {
    return safeResolve(path.join(KIT, 'node_modules/three/build'), clean.slice('/vendor/three/'.length));
  }
  if (clean.startsWith('/vendor/')) {
    const p = safeResolve(path.join(KIT, 'vendor'), clean.slice('/vendor/'.length));
    if (p && fs.existsSync(p)) return p;
    if (clean === '/vendor/gsap.min.js') {
      return path.join(KIT, 'node_modules/gsap/dist/gsap.min.js');
    }
  }
  if (clean.startsWith('/fonts/')) {
    const p = safeResolve(path.join(KIT, 'fonts'), clean.slice('/fonts/'.length));
    if (p && fs.existsSync(p)) return p;
  }
  for (const root of extraRoots) {
    const p = safeResolve(root, clean);
    if (p && fs.existsSync(p) && fs.statSync(p).isFile()) return p;
  }
  return null;
}

const server = http.createServer((req, res) => {
  try {
    const cleanUrl = decodeURIComponent((req.url || '/').split('?')[0]);
    if (cleanUrl === '/favicon.ico') {
      res.writeHead(204);
      res.end();
      return;
    }
    const filePath = resolveRequest(req.url || '/');
    if (!filePath || !fs.existsSync(filePath)) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream', 'Cache-Control': 'public, max-age=3600' });
    fs.createReadStream(filePath).pipe(res);
  } catch (err) {
    res.writeHead(500);
    res.end(String(err));
  }
});

await new Promise((resolve, reject) => {
  server.once('listening', resolve);
  server.once('error', reject);
  server.listen(0, '127.0.0.1');
});

const { port } = server.address();
const pageUrl = `http://127.0.0.1:${port}/index.html`;
const hw = detectHardware(chromium);

function detectNeedsWebGL(filePath) {
  try {
    const html = fs.readFileSync(filePath, 'utf8');
    return /WebGLRenderer|getContext\(\s*['"](?:webgl|webgl2|experimental-webgl)|PIXI\.Application|pixi\.min\.mjs|pixi\.js|new THREE\./i.test(html);
  } catch {
    return false;
  }
}

const needsWebGL = Boolean(three) || detectNeedsWebGL(htmlPath);

function findBrowserLaunchOptions() {
  const args = [
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-dev-shm-usage',
    '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    '--font-render-hinting=none',
    '--hide-scrollbars',
    '--mute-audio',
  ];
  const forceSwift = process.env.GL === 'swiftshader';
  if (hw.gpuAvailable && !forceSwift) {
    args.push('--enable-gpu', '--ignore-gpu-blocklist');
  } else if (needsWebGL) {
    // WebGL/Three.js/shader scenes require SwiftShader when no hardware GPU exists
    args.push('--ignore-gpu-blocklist', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  } else {
    // Pure 2D DOM/SVG/GSAP: --disable-gpu is ~5x faster per frame on CPU
    args.push('--disable-gpu', '--disable-software-rasterizer');
  }

  const opts = { headless: true, args };
  const custom = process.env.ANIM_BROWSER;
  const envBin = process.env.RENDER_BROWSER || process.env.CHROME_PATH;
  if (custom && custom !== 'bundled') {
    opts.channel = custom;
  } else if (envBin && fs.existsSync(envBin)) {
    opts.executablePath = envBin;
  } else if (!fs.existsSync(chromium.executablePath()) && hw.browserPath) {
    opts.executablePath = hw.browserPath;
  }
  return opts;
}

async function openReadyPage(browser) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const pageErrors = [];

  await page.addInitScript(() => {
    window.__kitSeekReady = false;
    window.__hfThreeTime = 0;
    const origAdd = window.addEventListener.bind(window);
    window.addEventListener = function (type, listener, options) {
      if (type === 'hf-seek') window.__kitSeekReady = true;
      return origAdd(type, listener, options);
    };
  });

  page.on('pageerror', (err) => {
    pageErrors.push(err.message);
    console.error('[pageerror]', err.message);
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      pageErrors.push(msg.text());
      console.error('[console.error]', msg.text());
    }
  });

  await page.goto(pageUrl, { waitUntil: 'networkidle', timeout: 60000 });
  await page.waitForFunction(
    () => {
      const hasGsap = Boolean(window.__timelines && window.__timelines.main);
      const hasSeek = Boolean(window.__kitSeekReady);
      if (!hasGsap && !hasSeek) return false;
      if ('__built' in window && !window.__built) return false;
      return true;
    },
    null,
    { timeout: 120000 }
  );
  await page.evaluate(async () => {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    if (window.__hf && window.__hf.buildReady) await Promise.all(Object.values(window.__hf.buildReady));
  });
  if (pageErrors.length > 0) {
    throw new Error(`Template threw errors during load: ${pageErrors.join(' | ')}`);
  }
  return { context, page };
}

async function seekTo(page, t) {
  await page.evaluate(async (time) => {
    window.__hfThreeTime = time;
    if (window.__timelines && window.__timelines.main) {
      window.__timelines.main.pause(time, false);
    }
    window.dispatchEvent(new CustomEvent('hf-seek', { detail: { time } }));
    await new Promise((r) => requestAnimationFrame(() => r()));
  }, t);
}

async function renderVideoChunk({ launchOpts, frameStart, frameEnd, chunkPath, ffThreads }) {
  const browser = await chromium.launch(launchOpts);
  try {
    const { context, page } = await openReadyPage(browser);
    const cdp = await context.newCDPSession(page);
    const useJpeg = format === 'jpeg';
    const crf = draft ? '22' : '17';
    const preset = draft ? 'ultrafast' : 'veryfast';

    const ffArgs = [
      '-y', '-v', 'error',
      '-f', 'image2pipe',
      '-framerate', String(fps),
      '-vcodec', useJpeg ? 'mjpeg' : 'png',
      '-i', '-',
      '-c:v', 'libx264',
      '-preset', preset,
      '-crf', crf,
      '-threads', String(ffThreads),
      '-g', String(fps * 2),
      ...(useJpeg
        ? ['-vf', 'scale=in_range=full:out_range=tv,format=yuv420p', '-color_range', 'tv', '-pix_fmt', 'yuv420p']
        : ['-pix_fmt', 'yuv420p']),
      '-movflags', '+faststart',
      chunkPath,
    ];

    const ff = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'ignore', 'pipe'] });
    let errLog = '';
    ff.stderr.on('data', (d) => (errLog += d.toString()));
    const ffDone = new Promise((resolve, reject) => {
      ff.on('error', reject);
      ff.on('close', (code) => (code === 0 ? resolve() : reject(new Error(`ffmpeg exited ${code}: ${errLog}`))));
    });

    let lastKey = null;
    let lastBuf = null;
    let deduped = 0;

    for (let f = frameStart; f < frameEnd; f++) {
      const t = f / fps;
      const key = await page.evaluate(
        ({ t, f }) => (typeof window.getFrameKey === 'function' ? String(window.getFrameKey(t, f)) : null),
        { t, f }
      );
      let buf;
      if (key !== null && key === lastKey && lastBuf) {
        buf = lastBuf;
        deduped++;
      } else {
        await seekTo(page, t);
        const { data } = await cdp.send(
          'Page.captureScreenshot',
          useJpeg ? { format: 'jpeg', quality: 94, fromSurface: true } : { format: 'png', fromSurface: true }
        );
        buf = Buffer.from(data, 'base64');
        lastKey = key;
        lastBuf = buf;
      }
      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once('drain', r));
      }
    }
    ff.stdin.end();
    await ffDone;
    return { frames: frameEnd - frameStart, deduped };
  } finally {
    await browser.close();
  }
}

const launchOpts = findBrowserLaunchOptions();
try {
  if (snaps && snaps.length > 0) {
    fs.mkdirSync(snapDir, { recursive: true });
    const browser = await chromium.launch(launchOpts);
    try {
      const { page } = await openReadyPage(browser);
      for (const t of snaps) {
        const t0 = Date.now();
        await seekTo(page, t);
        const outPng = path.join(snapDir, `snap_${t.toFixed(2).replace('.', '_')}.png`);
        await page.screenshot({ path: outPng, clip: { x: 0, y: 0, width, height }, type: 'png', timeout: 120000 });
        console.log(`snap t=${t.toFixed(2)}s -> ${outPng} (${Date.now() - t0} ms)`);
      }
    } finally {
      await browser.close();
    }
  } else if (outVideo) {
    fs.mkdirSync(path.dirname(path.resolve(outVideo)), { recursive: true });
    const totalFrames = Math.max(1, Math.round(duration * fps));
    // Cap SwiftShader WebGL workers gently to avoid RAM contention, while letting 2D scenes scale wide
    const maxWorkers = needsWebGL ? Math.min(4, hw.recommendedWorkers) : hw.recommendedWorkers;
    const requested = workersCfg === 'auto' ? maxWorkers : Math.max(1, Number(workersCfg) || 1);
    const workers = totalFrames < 16 ? 1 : Math.max(1, Math.min(requested, totalFrames));

    const tStart = Date.now();
    if (workers === 1) {
      const st = await renderVideoChunk({
        launchOpts,
        frameStart: 0,
        frameEnd: totalFrames,
        chunkPath: outVideo,
        ffThreads: Math.max(1, hw.cpus),
      });
      const elapsed = Date.now() - tStart;
      console.log(
        `wrote ${outVideo} (${totalFrames}f @ ${fps}fps, 1w, ${format}, ${(elapsed / 1000).toFixed(2)}s, ${(elapsed / totalFrames).toFixed(0)} ms/f${st.deduped ? `, ${st.deduped} skipped` : ''})`
      );
    } else {
      const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'kit-chunks-'));
      try {
        const chunks = [];
        const base = Math.floor(totalFrames / workers);
        const rem = totalFrames % workers;
        let cur = 0;
        for (let i = 0; i < workers; i++) {
          const count = base + (i < rem ? 1 : 0);
          if (count <= 0) continue;
          chunks.push({
            chunkPath: path.join(tmpDir, `chunk_${String(i).padStart(3, '0')}.mp4`),
            frameStart: cur,
            frameEnd: cur + count,
          });
          cur += count;
        }
        const ffThreads = Math.max(1, Math.floor(hw.cpus / workers));
        const stats = await Promise.all(
          chunks.map((c) => renderVideoChunk({ launchOpts, ...c, ffThreads }))
        );
        const listPath = path.join(tmpDir, 'concat.txt');
        fs.writeFileSync(
          listPath,
          chunks.map((c) => `file '${c.chunkPath.replace(/'/g, "'\\''")}'`).join('\n') + '\n'
        );
        execFileSync('ffmpeg', [
          '-y', '-v', 'error',
          '-f', 'concat', '-safe', '0',
          '-i', listPath,
          '-c', 'copy',
          '-movflags', '+faststart',
          outVideo,
        ]);
        const elapsed = Date.now() - tStart;
        const deduped = stats.reduce((s, x) => s + x.deduped, 0);
        console.log(
          `wrote ${outVideo} (${totalFrames}f @ ${fps}fps, ${workers}w parallel CPU, ${format}, ${(elapsed / 1000).toFixed(2)}s, ${(elapsed / totalFrames).toFixed(0)} ms/f${deduped ? `, ${deduped} skipped` : ''})`
        );
      } finally {
        fs.rmSync(tmpDir, { recursive: true, force: true });
      }
    }
  }
} finally {
  server.close();
}
