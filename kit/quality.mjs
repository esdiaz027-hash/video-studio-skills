#!/usr/bin/env node
/**
 * Video probe & SSIM/PSNR quality comparison helper.
 * Usage: node kit/quality.mjs <reference.mp4> <candidate.mp4>
 */
import { execFileSync, spawnSync } from "node:child_process";

export function probeVideo(filePath) {
  const out = execFileSync("ffprobe", [
    "-v", "error",
    "-show_entries", "format=duration,size,bit_rate:stream=codec_name,width,height,r_frame_rate,pix_fmt,nb_frames",
    "-of", "json",
    filePath,
  ], { encoding: "utf8" });
  const data = JSON.parse(out);
  const v = (data.streams || []).find((s) => s.width && s.height) || {};
  return {
    codec: v.codec_name,
    width: v.width,
    height: v.height,
    fps: v.r_frame_rate,
    pixFmt: v.pix_fmt,
    nbFrames: v.nb_frames ? Number(v.nb_frames) : null,
    duration: Number(data.format?.duration || 0),
    sizeBytes: Number(data.format?.size || 0),
    bitRate: Number(data.format?.bit_rate || 0),
  };
}

export function measureSSIMandPSNR(refPath, testPath) {
  const proc = spawnSync("ffmpeg", [
    "-hide_banner",
    "-i", testPath,
    "-i", refPath,
    "-lavfi", "[0:v]setpts=PTS-STARTPTS,format=yuv420p[a];[1:v]setpts=PTS-STARTPTS,format=yuv420p[b];[a][b]ssim;[0:v]setpts=PTS-STARTPTS,format=yuv420p[c];[1:v]setpts=PTS-STARTPTS,format=yuv420p[d];[c][d]psnr",
    "-f", "null", "-",
  ], { encoding: "utf8", maxBuffer: 10 * 1024 * 1024 });
  const stderr = proc.stderr || "";
  const ssimMatch = stderr.match(/All:([0-9.]+)\s*\(([0-9.inf]+)\)/);
  const psnrMatch = stderr.match(/average:([0-9.inf]+)/);
  return {
    ssim: ssimMatch ? Number(ssimMatch[1]) : null,
    ssimDb: ssimMatch ? ssimMatch[2] : null,
    psnrAvgDb: psnrMatch ? Number(psnrMatch[1]) : null,
    ref: probeVideo(refPath),
    test: probeVideo(testPath),
  };
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [refPath, testPath] = process.argv.slice(2);
  if (!refPath || !testPath) {
    console.error("Usage: node kit/quality.mjs <reference.mp4> <candidate.mp4>");
    process.exit(2);
  }
  console.log(JSON.stringify(measureSSIMandPSNR(refPath, testPath), null, 2));
}
