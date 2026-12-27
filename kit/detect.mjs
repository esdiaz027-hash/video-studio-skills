#!/usr/bin/env node
/**
 * Hardware detector for adaptive parallel CPU/GPU animation rendering.
 * Reports CPU count, available RAM, GPU/DRI availability, FFmpeg encoders,
 * safe memory-capped worker count, and Chrome/Chromium executable path.
 */
import os from "node:os";
import fs from "node:fs";
import { execFileSync } from "node:child_process";

export function getAvailableMemMB() {
  try {
    if (process.platform === "linux" && fs.existsSync("/proc/meminfo")) {
      const text = fs.readFileSync("/proc/meminfo", "utf8");
      const m = text.match(/^MemAvailable:\s+(\d+)\s+kB/m);
      if (m) return Math.floor(Number(m[1]) / 1024);
    }
  } catch {}
  return Math.floor(os.freemem() / (1024 * 1024));
}

export function detectBrowserExecutable(playwrightChromium = null) {
  const envBin = process.env.RENDER_BROWSER || process.env.CHROME_PATH;
  if (envBin && fs.existsSync(envBin)) return envBin;
  if (playwrightChromium) {
    try {
      const p = playwrightChromium.executablePath();
      if (p && fs.existsSync(p)) return p;
    } catch {}
  }
  const candidates = [
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ];
  for (const p of candidates) {
    if (fs.existsSync(p)) return p;
  }
  return null;
}

export function detectHardware(playwrightChromium = null) {
  const cpus = Math.max(1, os.cpus()?.length || 1);
  const totalMemMB = Math.floor(os.totalmem() / (1024 * 1024));
  const availMemMB = getAvailableMemMB();

  let hasNvidia = false;
  let nvidiaName = null;
  try {
    const out = execFileSync("nvidia-smi", ["--query-gpu=name", "--format=csv,noheader"], {
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 2000,
    }).toString().trim();
    if (out) {
      hasNvidia = true;
      nvidiaName = out.split("\n")[0];
    }
  } catch {}

  const hasDri = fs.existsSync("/dev/dri/renderD128") || fs.existsSync("/dev/dri/card0");
  let ffmpegEncoders = [];
  try {
    const encOut = execFileSync("ffmpeg", ["-hide_banner", "-encoders"], {
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 3000,
    }).toString();
    for (const enc of ["h264_nvenc", "h264_vaapi", "h264_videotoolbox", "libx264"]) {
      if (encOut.includes(enc)) ffmpegEncoders.push(enc);
    }
  } catch {}

  const gpuAvailable = hasNvidia || hasDri;
  const recommendedH264 =
    hasNvidia && ffmpegEncoders.includes("h264_nvenc") ? "h264_nvenc" :
    hasDri && ffmpegEncoders.includes("h264_vaapi") ? "h264_vaapi" :
    "libx264";

  // Cap Chromium workers by available RAM (~600 MB per 1080x1920 worker + 900 MB headroom)
  const maxByRam = Math.max(1, Math.floor(Math.max(650, availMemMB - 900) / 600));
  const recommendedWorkers = Math.max(1, Math.min(cpus, maxByRam, 8));

  return {
    platform: process.platform,
    arch: process.arch,
    cpus,
    cpuModel: os.cpus()?.[0]?.model?.trim() || "unknown",
    totalMemMB,
    availMemMB,
    gpuAvailable,
    nvidiaName,
    hasDri,
    ffmpegEncoders,
    recommendedH264,
    recommendedWorkers,
    browserPath: detectBrowserExecutable(playwrightChromium),
  };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  console.log(JSON.stringify(detectHardware(), null, 2));
}
