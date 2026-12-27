#!/usr/bin/env node
/**
 * Shared Playwright renderer for kit/anim.py.
 * Serves a generated HTML template + kit assets (fonts, GSAP, Three.js) over localhost,
 * seeks GSAP timelines or Three.js/WebGL hf-seek listeners frame-by-frame, and outputs
 * either PNG snapshots (--snap) or an H.264 MP4 piped through ffmpeg.
 */
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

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
  if (clean === '/' || clean === '/index.html') {
    return htmlPath;
  }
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
    const filePath = resolveRequest(req.url || '/');
    if (!filePath || !fs.existsSync(filePath)) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    const ext = path.extname(filePath).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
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

function findBrowserLaunchOptions() {
  const args = [
    '--ignore-gpu-blocklist',
    '--no-sandbox',
    '--disable-dev-shm-usage',
    '--autoplay-policy=no-user-gesture-required',
  ];
  const useSwift = process.env.GL === 'swiftshader' || (!process.env.DISPLAY && process.platform === 'linux');
  if (useSwift || three) {
    args.push('--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader');
  } else {
    args.push('--enable-gpu');
  }

  const opts = { headless: true, args };
  const custom = process.env.ANIM_BROWSER;
  if (custom && custom !== 'bundled') {
    opts.channel = custom;
  } else if (!fs.existsSync(chromium.executablePath())) {
    // Fall back to system Chrome / Chromium if bundled Playwright Chromium is absent
    for (const candidate of ['/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser']) {
      if (fs.existsSync(candidate)) {
        opts.executablePath = candidate;
        break;
      }
    }
  }
  return opts;
}

let browser;
const pageErrors = [];
try {
  browser = await chromium.launch(findBrowserLaunchOptions());
  const context = await browser.newContext({
    viewport: { width, height },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();

  // Detect when a WebGL/Three.js template finishes registering its 'hf-seek' listener
  await page.addInitScript(() => {
    window.__kitSeekReady = false;
    window.__hfThreeTime = 0;
    const origAdd = window.addEventListener.bind(window);
    window.addEventListener = function (type, listener, options) {
      if (type === 'hf-seek') {
        window.__kitSeekReady = true;
      }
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

  await page.goto(`http://127.0.0.1:${port}/index.html`, { waitUntil: 'networkidle', timeout: 60000 });

  // Wait until template is completely initialized (GSAP timeline OR hf-seek listener + async builds)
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
    if (document.fonts && document.fonts.ready) {
      await document.fonts.ready;
    }
    if (window.__hf && window.__hf.buildReady) {
      await Promise.all(Object.values(window.__hf.buildReady));
    }
  });

  if (pageErrors.length > 0) {
    throw new Error(`Template threw errors during load: ${pageErrors.join(' | ')}`);
  }

  async function seekTo(t) {
    await page.evaluate(async (time) => {
      window.__hfThreeTime = time;
      if (window.__timelines && window.__timelines.main) {
        window.__timelines.main.pause(time, false);
      }
      window.dispatchEvent(new CustomEvent('hf-seek', { detail: { time } }));
      await new Promise((r) => requestAnimationFrame(() => r()));
    }, t);
  }

  if (snaps && snaps.length > 0) {
    fs.mkdirSync(snapDir, { recursive: true });
    for (const t of snaps) {
      const t0 = Date.now();
      await seekTo(t);
      const outPng = path.join(snapDir, `snap_${t.toFixed(2).replace('.', '_')}.png`);
      await page.screenshot({ path: outPng, clip: { x: 0, y: 0, width, height }, type: 'png', timeout: 120000 });
      console.log(`snap t=${t.toFixed(2)}s -> ${outPng} (${Date.now() - t0} ms)`);
    }
  } else if (outVideo) {
    fs.mkdirSync(path.dirname(path.resolve(outVideo)), { recursive: true });
    const totalFrames = Math.max(1, Math.round(duration * fps));
    const ff = spawn(
      'ffmpeg',
      [
        '-y',
        '-v', 'error',
        '-f', 'image2pipe',
        '-framerate', String(fps),
        '-c:v', 'png',
        '-i', '-',
        '-c:v', 'libx264',
        '-preset', 'medium',
        '-crf', '17',
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
        outVideo,
      ],
      { stdio: ['pipe', 'inherit', 'inherit'] }
    );
    let ffError = null;
    ff.on('error', (e) => { ffError = e; });

    const tStart = Date.now();
    for (let f = 0; f < totalFrames; f++) {
      if (ffError) throw ffError;
      const t = f / fps;
      await seekTo(t);
      const buf = await page.screenshot({ clip: { x: 0, y: 0, width, height }, type: 'png', timeout: 120000 });
      if (!ff.stdin.write(buf)) {
        await new Promise((r) => ff.stdin.once('drain', r));
      }
      if (f % fps === 0 || f === totalFrames - 1) {
        const msPerFrame = ((Date.now() - tStart) / (f + 1)).toFixed(0);
        console.log(`frame ${f + 1}/${totalFrames} (${msPerFrame} ms/frame)`);
      }
    }
    ff.stdin.end();
    const exitCode = await new Promise((r) => ff.on('close', r));
    if (exitCode !== 0) {
      throw new Error(`ffmpeg exited with code ${exitCode}`);
    }
    console.log(`wrote ${outVideo} (${totalFrames} frames @ ${fps} fps)`);
  }
} finally {
  if (browser) await browser.close();
  server.close();
}
