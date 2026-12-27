#!/usr/bin/env python3
"""retention-polish post-production engine: applies Risers, Impacts, and smooth Keyframes to any MP4.

Usage:
    python3 polish.py input.mp4 [--out polished.mp4]
    python3 polish.py input.mp4 --preset viral --out viral.mp4
    python3 polish.py input.mp4 --spec cues.json --out polished.mp4
    python3 polish.py input.mp4 --no-keyframes --out sfx_only.mp4
    python3 polish.py input.mp4 --sfx-only stem.wav
    python3 polish.py input.mp4 --dry-run
"""
from __future__ import annotations

import argparse
import json
import math
import random
import struct
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
from typing import Any

SAMPLE_RATE = 48000

PRESETS: dict[str, dict[str, float]] = {
    "subtle": {
        "max_scale": 1.09,
        "mid_scale": 1.05,
        "riser_gain": 0.30,
        "impact_gain": 0.45,
        "pan_amount": 0.12,
    },
    "punchy": {
        "max_scale": 1.22,
        "mid_scale": 1.12,
        "riser_gain": 0.44,
        "impact_gain": 0.72,
        "pan_amount": 0.22,
    },
    "viral": {
        "max_scale": 1.35,
        "mid_scale": 1.18,
        "riser_gain": 0.56,
        "impact_gain": 0.88,
        "pan_amount": 0.30,
    },
}


def probe_video(video_path: Path) -> dict[str, Any]:
    """Return width, height, fps, duration, and has_audio via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(f"ffprobe failed on {video_path}:\n{proc.stderr}")
    data = json.loads(proc.stdout)
    vstream = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not vstream:
        sys.exit(f"No video stream found in {video_path}")
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))

    rate_str = vstream.get("avg_frame_rate") or vstream.get("r_frame_rate") or "30/1"
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(rate_str)
    if fps <= 0 or fps > 240:
        fps = 30.0

    dur_raw = vstream.get("duration") or data.get("format", {}).get("duration")
    duration = float(dur_raw) if dur_raw is not None else 4.0

    return {
        "width": int(vstream["width"]),
        "height": int(vstream["height"]),
        "fps": fps,
        "duration": duration,
        "has_audio": has_audio,
    }


def build_auto_cues(duration: float, preset_name: str) -> dict[str, Any]:
    """Generate a musically paced Risers + Impacts + Keyframes cue plan for any duration."""
    p = PRESETS[preset_name]
    risers: list[dict[str, float]] = []
    impacts: list[dict[str, float]] = []
    keyframes: list[dict[str, Any]] = []

    if duration <= 6.5:
        # Compact reel cadence (typical 3.5s - 6.5s build.py animations)
        beat1 = round(max(0.9, duration * 0.38), 3)
        beat2 = round(max(beat1 + 1.0, duration * 0.76), 3)
        if beat2 < duration - 0.25:
            risers.append({"start": round(max(0.05, beat1 - 1.15), 3), "end": beat1, "gain": p["riser_gain"] * 0.85})
            impacts.append({"time": beat1, "duration": 0.85, "gain": p["impact_gain"] * 0.85})
            risers.append({"start": round(max(beat1 + 0.15, beat2 - 1.25), 3), "end": beat2, "gain": p["riser_gain"]})
            impacts.append({"time": beat2, "duration": 1.05, "gain": p["impact_gain"]})
            keyframes = [
                {"t": 0.0, "scale": 1.0, "x": 0.0, "y": 0.0, "ease": "in_out"},
                {"t": beat1, "scale": round(p["mid_scale"], 3), "x": -p["pan_amount"], "y": -p["pan_amount"] * 0.6, "ease": "in_out"},
                {"t": beat2, "scale": round(p["max_scale"], 3), "x": p["pan_amount"] * 0.8, "y": -p["pan_amount"] * 0.4, "ease": "in_out"},
                {"t": round(duration, 3), "scale": round(1.0 + (p["mid_scale"] - 1.0) * 0.45, 3), "x": 0.0, "y": 0.0, "ease": "out"},
            ]
        else:
            risers.append({"start": round(max(0.05, beat1 - 1.0), 3), "end": beat1, "gain": p["riser_gain"]})
            impacts.append({"time": beat1, "duration": 0.9, "gain": p["impact_gain"]})
            keyframes = [
                {"t": 0.0, "scale": 1.0, "x": 0.0, "y": 0.0, "ease": "in_out"},
                {"t": beat1, "scale": round(p["max_scale"], 3), "x": 0.0, "y": -p["pan_amount"] * 0.5, "ease": "in_out"},
                {"t": round(duration, 3), "scale": 1.02, "x": 0.0, "y": 0.0, "ease": "out"},
            ]
    else:
        # Longer reel cadence: hook impact + attention resets every ~3.5-5.0 s
        impacts.append({"time": 0.12, "duration": 0.75, "gain": p["impact_gain"] * 0.75})
        step = 3.8 if duration <= 18.0 else 4.8
        t = step * 0.68
        idx = 0
        keyframes.append({"t": 0.0, "scale": 1.0, "x": 0.0, "y": 0.0, "ease": "in_out"})
        while t < duration - 0.8:
            riser_len = min(1.5, max(0.85, t * 0.45))
            risers.append({
                "start": round(max(0.05, t - riser_len), 3),
                "end": round(t, 3),
                "gain": round(p["riser_gain"] * (1.0 if idx % 2 else 0.88), 3),
            })
            impacts.append({
                "time": round(t, 3),
                "duration": 1.0,
                "gain": round(p["impact_gain"] * (1.0 if idx % 2 else 0.88), 3),
            })
            scale = p["max_scale"] if idx % 2 == 1 else p["mid_scale"]
            sign = 1.0 if idx % 2 == 0 else -1.0
            keyframes.append({
                "t": round(t, 3),
                "scale": round(scale, 3),
                "x": round(sign * p["pan_amount"], 3),
                "y": round(-abs(p["pan_amount"]) * 0.45, 3),
                "ease": "in_out",
            })
            t += step
            idx += 1
        keyframes.append({
            "t": round(duration, 3),
            "scale": round(1.0 + (p["mid_scale"] - 1.0) * 0.35, 3),
            "x": 0.0,
            "y": 0.0,
            "ease": "out",
        })

    return {
        "preset": preset_name,
        "seed": 42,
        "orig_gain": 1.0,
        "sfx_gain": 0.92,
        "risers": risers,
        "impacts": impacts,
        "keyframes": keyframes,
    }


def _add_riser(
    buf_l: list[float],
    buf_r: list[float],
    sr: int,
    start_t: float,
    end_t: float,
    gain: float,
    rng: random.Random,
) -> None:
    """Synthesize a smooth stereo tension riser (filtered noise sweep + rising shimmer + sub swell)."""
    n_total = len(buf_l)
    # Crisp 28 ms breath cut right before the impact lands so the hit punches cleanly
    cut_end = max(start_t + 0.15, end_t - 0.028)
    i0 = max(0, int(start_t * sr))
    i1 = min(n_total, int(cut_end * sr))
    span = i1 - i0
    if span <= 8:
        return

    lp_l = lp_r = 0.0
    hp_l = hp_r = 0.0
    prev_l = prev_r = 0.0
    ph1 = ph2 = ph_sub = 0.0
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sr

    for k in range(span):
        u = k / (span - 1)
        # Exponential crescendo with soft attack and crisp release
        env = (u ** 2.15)
        if k < int(0.025 * sr):
            env *= k / max(1, int(0.025 * sr))
        rem = span - 1 - k
        if rem < int(0.012 * sr):
            env *= rem / max(1, int(0.012 * sr))

        # Sweeping resonant-style bandpass noise (220 Hz -> 6800 Hz)
        fc = 220.0 * ((6800.0 / 220.0) ** u)
        alpha = min(0.95, (two_pi * fc * inv_sr) / (1.0 + two_pi * fc * inv_sr))
        wl = rng.uniform(-1.0, 1.0)
        wr = rng.uniform(-1.0, 1.0)
        lp_l += alpha * (wl - lp_l)
        lp_r += alpha * (wr - lp_r)
        # Gentle highpass to keep sub clean until peak
        hp_a = 0.985 - 0.03 * u
        hp_l = hp_a * (hp_l + lp_l - prev_l)
        hp_r = hp_a * (hp_r + lp_r - prev_r)
        prev_l, prev_r = lp_l, lp_r

        # Detuned rising harmonic shimmer + sub swell
        f_harm = 135.0 * ((5.2) ** (u ** 1.25))
        f_sub = 44.0 + 52.0 * (u ** 1.6)
        ph1 += two_pi * f_harm * inv_sr
        ph2 += two_pi * (f_harm * 1.007) * inv_sr
        ph_sub += two_pi * f_sub * inv_sr

        shimmer_l = 0.24 * math.sin(ph1) + 0.14 * math.sin(2.0 * ph2)
        shimmer_r = 0.24 * math.sin(ph2) + 0.14 * math.sin(2.0 * ph1)
        sub = 0.26 * math.sin(ph_sub) * (u ** 1.3)

        sl = (0.78 * hp_l + shimmer_l + sub) * env * gain
        sr_val = (0.78 * hp_r + shimmer_r + sub) * env * gain
        idx = i0 + k
        buf_l[idx] += sl
        buf_r[idx] += sr_val


def _add_impact(
    buf_l: list[float],
    buf_r: list[float],
    sr: int,
    hit_t: float,
    duration: float,
    gain: float,
    rng: random.Random,
) -> None:
    """Synthesize a punchy stereo cinematic impact (sub-drop + transient crack + wide stereo bloom)."""
    n_total = len(buf_l)
    i0 = max(0, int(hit_t * sr))
    i1 = min(n_total, int((hit_t + max(0.35, duration)) * sr))
    span = i1 - i0
    if span <= 8:
        return

    ph_sub = 0.0
    ph_punch = 0.0
    lp_l = lp_r = 0.0
    two_pi = 2.0 * math.pi
    inv_sr = 1.0 / sr

    for k in range(span):
        t = k * inv_sr
        # Ultra-fast attack (2 ms) to avoid DC pop while keeping razor transient
        atk = min(1.0, t / 0.002)

        # 1. Pitch-dropping sub-bass boom: 118 Hz -> 35 Hz
        f_sub = 35.0 + 83.0 * math.exp(-t * 14.0)
        ph_sub += two_pi * f_sub * inv_sr
        sub_env = math.exp(-t * 4.6)
        sub = 0.88 * math.sin(ph_sub) * sub_env

        # 2. Snappy mid-punch click (0 - 45 ms)
        f_punch = 90.0 + 340.0 * math.exp(-t * 55.0)
        ph_punch += two_pi * f_punch * inv_sr
        punch_env = math.exp(-t * 42.0)
        punch = 0.55 * math.sin(ph_punch) * punch_env

        # 3. Crisp transient crack + wide stereo air tail
        fc = 520.0 + 6200.0 * math.exp(-t * 18.0)
        alpha = min(0.95, (two_pi * fc * inv_sr) / (1.0 + two_pi * fc * inv_sr))
        wl = rng.uniform(-1.0, 1.0)
        wr = rng.uniform(-1.0, 1.0)
        lp_l += alpha * (wl - lp_l)
        lp_r += alpha * (wr - lp_r)
        tail_env = 0.65 * math.exp(-t * 28.0) + 0.35 * math.exp(-t * 3.6)

        # Warm soft-saturation on impact body
        sl = math.tanh((sub + punch + 0.62 * lp_l * tail_env) * 1.25) * atk * gain
        sr_val = math.tanh((sub + punch + 0.62 * lp_r * tail_env) * 1.25) * atk * gain
        idx = i0 + k
        buf_l[idx] += sl
        buf_r[idx] += sr_val


def synthesize_sfx_wav(cues: dict[str, Any], duration: float, wav_path: Path) -> None:
    """Render all risers and impacts into a 48 kHz 16-bit stereo WAV file."""
    n_samples = max(1, int(math.ceil(duration * SAMPLE_RATE)))
    buf_l = [0.0] * n_samples
    buf_r = [0.0] * n_samples
    rng = random.Random(int(cues.get("seed", 42)))

    for r in cues.get("risers", []):
        _add_riser(
            buf_l,
            buf_r,
            SAMPLE_RATE,
            float(r["start"]),
            float(r["end"]),
            float(r.get("gain", 0.45)),
            rng,
        )

    for imp in cues.get("impacts", []):
        _add_impact(
            buf_l,
            buf_r,
            SAMPLE_RATE,
            float(imp["time"]),
            float(imp.get("duration", 1.0)),
            float(imp.get("gain", 0.72)),
            rng,
        )

    sfx_gain = float(cues.get("sfx_gain", 0.92))
    pcm = bytearray(n_samples * 4)
    pack = struct.pack_into
    for i in range(n_samples):
        # Master soft limiter so stacked cues never hard-clip
        lv = max(-1.0, min(1.0, math.tanh(buf_l[i] * sfx_gain) * 0.94))
        rv = max(-1.0, min(1.0, math.tanh(buf_r[i] * sfx_gain) * 0.94))
        pack("<hh", pcm, i * 4, int(lv * 32767), int(rv * 32767))

    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm)


def _piecewise_expr(keyframes: list[dict[str, Any]], key: str, fps: float) -> str:
    """Build an FFmpeg nested if(...) expression interpolating `key` smoothly over output frame `on`."""
    kfs = sorted(keyframes, key=lambda k: float(k["t"]))
    if not kfs:
        return "1" if key == "scale" else "0"
    if len(kfs) == 1:
        return f"{float(kfs[0].get(key, 1.0 if key == 'scale' else 0.0)):.5f}"

    default_v = 1.0 if key == "scale" else 0.0
    expr = f"{float(kfs[-1].get(key, default_v)):.5f}"
    # Build from last segment backwards so nested if(lt(t, t1), seg, rest) works cleanly
    for i in range(len(kfs) - 2, -1, -1):
        k0, k1 = kfs[i], kfs[i + 1]
        t0 = float(k0["t"])
        t1 = float(k1["t"])
        v0 = float(k0.get(key, default_v))
        v1 = float(k1.get(key, default_v))
        ease = str(k1.get("ease", "in_out")).lower()
        dt = max(1e-4, t1 - t0)
        # u = clamp((on/fps - t0) / dt, 0, 1)
        u = f"clip((on/{fps:.4f}-{t0:.4f})/{dt:.4f},0,1)"
        if ease == "linear":
            e = u
        elif ease == "in":
            e = f"pow({u},2)"
        elif ease == "out":
            e = f"(1-pow(1-{u},2))"
        else:
            # Cubic smoothstep: 3u^2 - 2u^3
            e = f"(pow({u},2)*(3-2*{u}))"
        seg = f"({v0:.5f}+({v1 - v0:.5f})*{e})"
        expr = f"if(lt(on/{fps:.4f},{t1:.4f}),{seg},{expr})"
    return expr


def build_keyframe_filter(keyframes: list[dict[str, Any]], width: int, height: int, fps: float) -> str:
    """Return an FFmpeg zoompan video filter implementing smooth sub-pixel keyframes."""
    z_expr = _piecewise_expr(keyframes, "scale", fps)
    x_norm = _piecewise_expr(keyframes, "x", fps)
    y_norm = _piecewise_expr(keyframes, "y", fps)
    # Clamp normalized pan into [-1, 1] and map across available zoom margin so no black borders ever appear
    x_expr = f"(iw-iw/zoom)*(0.5+0.5*clip({x_norm},-1,1))"
    y_expr = f"(ih-ih/zoom)*(0.5+0.5*clip({y_norm},-1,1))"
    return (
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}'"
        f":d=1:s={width}x{height}:fps={fps:.4f},format=yuv420p"
    )


def apply_polish(
    input_video: Path,
    output_video: Path,
    cues: dict[str, Any],
    enable_keyframes: bool = True,
) -> None:
    """Run full 3-pass retention polish (Risers + Impacts + Keyframes) and emit H.264 + AAC MP4."""
    info = probe_video(input_video)
    duration = info["duration"]
    width = info["width"]
    height = info["height"]
    fps = info["fps"]
    has_audio = info["has_audio"]

    with tempfile.TemporaryDirectory(prefix="retention_polish_") as tmp:
        sfx_wav = Path(tmp) / "sfx_stem.wav"
        synthesize_sfx_wav(cues, duration, sfx_wav)

        cmd: list[str] = ["ffmpeg", "-y", "-v", "error", "-i", str(input_video), "-i", str(sfx_wav)]
        filter_parts: list[str] = []

        kfs = cues.get("keyframes", [])
        use_kf = enable_keyframes and len(kfs) >= 2
        if use_kf:
            vf = build_keyframe_filter(kfs, width, height, fps)
            filter_parts.append(f"[0:v]{vf}[vout]")
            v_map = "[vout]"
        else:
            v_map = "0:v:0"

        orig_gain = float(cues.get("orig_gain", 1.0))
        if has_audio:
            filter_parts.append(
                f"[0:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,volume={orig_gain:.3f}[a0];"
                f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo[a1];"
                f"[a0][a1]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[aout]"
            )
            a_map = "[aout]"
        else:
            a_map = "1:a:0"

        if filter_parts:
            cmd.extend(["-filter_complex", ";".join(filter_parts)])

        cmd.extend(["-map", v_map, "-map", a_map])
        if use_kf:
            cmd.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p"])
        else:
            cmd.extend(["-c:v", "copy"])

        cmd.extend([
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", str(SAMPLE_RATE),
            "-ac", "2",
            "-shortest",
            "-movflags", "+faststart",
            str(output_video),
        ])

        output_video.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            sys.exit(f"ffmpeg polish failed:\n{proc.stderr}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Apply viral retention polish (1. Risers, 2. Impacts, 3. Keyframes) to any MP4 video."
    )
    parser.add_argument("input", help="Input MP4/MOV video file")
    parser.add_argument("--out", "-o", default=None, help="Output polished MP4 path")
    parser.add_argument(
        "--preset",
        choices=sorted(PRESETS.keys()),
        default="punchy",
        help="Auto-cue intensity preset (default: punchy)",
    )
    parser.add_argument("--spec", default=None, help="Optional JSON cue sheet overriding auto cues")
    parser.add_argument("--no-keyframes", action="store_true", help="Skip video zoom/pan keyframes (apply SFX only)")
    parser.add_argument("--sfx-only", default=None, help="Write only the synthesized 48kHz stereo WAV stem to this path")
    parser.add_argument("--dry-run", action="store_true", help="Print the resolved cue plan JSON and exit")
    args = parser.parse_args(argv)

    in_path = Path(args.input).resolve()
    if not in_path.is_file():
        sys.exit(f"Input video not found: {in_path}")

    info = probe_video(in_path)
    cues = build_auto_cues(info["duration"], args.preset)
    if args.spec:
        spec_path = Path(args.spec).resolve()
        if not spec_path.is_file():
            sys.exit(f"Spec file not found: {spec_path}")
        user_cues = json.loads(spec_path.read_text(encoding="utf-8"))
        if not isinstance(user_cues, dict):
            sys.exit("Spec file must contain a JSON object")
        cues.update(user_cues)

    if args.dry_run:
        print(json.dumps({"video": info, "cues": cues}, indent=2))
        return

    if args.sfx_only:
        wav_out = Path(args.sfx_only).resolve()
        synthesize_sfx_wav(cues, info["duration"], wav_out)
        print(
            f"wrote SFX stem -> {wav_out} "
            f"({len(cues['risers'])} risers, {len(cues['impacts'])} impacts, {info['duration']:.2f}s)"
        )
        return

    out_path = Path(args.out).resolve() if args.out else in_path.with_name(f"{in_path.stem}_polished.mp4")
    apply_polish(in_path, out_path, cues, enable_keyframes=not args.no_keyframes)
    mode = "risers + impacts + keyframes" if not args.no_keyframes else "risers + impacts (video copied)"
    print(
        f"polished -> {out_path} ({mode}; "
        f"{len(cues['risers'])} risers, {len(cues['impacts'])} impacts, {len(cues['keyframes'])} keyframes)"
    )


if __name__ == "__main__":
    main()
