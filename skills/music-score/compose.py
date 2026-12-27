#!/usr/bin/env python3
"""Open-source AI background music & animation underscore composer.

Supports:
  - acestep-api : ACE-Step 1.5 local HTTP API (MIT, http://localhost:8001)
  - acestep     : ACE-Step Python library (ACEStepPipeline)
  - synth       : Built-in zero-GPU procedural underscore composer (pure Python stdlib)

Always exports a 48 kHz stereo WAV and a beat/downbeat grid (beats.json).
"""
from __future__ import annotations

import argparse
import array
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import wave
from pathlib import Path
from typing import Any

SR = 48000

STYLE_PRESETS: dict[str, dict[str, Any]] = {
    "vox": {
        "bpm": 108,
        "key": "Dmin",
        "mode": "pluck",
        "prompt": "investigative documentary underscore, plucked marimba, muted upright bass, subtle brush groove, instrumental only, clean mix",
    },
    "kurzgesagt": {
        "bpm": 118,
        "key": "Cmaj",
        "mode": "arp",
        "prompt": "sparkling science explainer electronic music, warm analog synth arpeggios, uplifting cosmic pads, soft pulse, instrumental only",
    },
    "anthropic": {
        "bpm": 76,
        "key": "Fmaj",
        "mode": "ambient",
        "prompt": "quiet cinematic film launch score, warm tape Rhodes piano, slow evolving ambient string swells, contemplative, no drums, instrumental",
    },
    "stick-figure": {
        "bpm": 124,
        "key": "Gmaj",
        "mode": "pluck",
        "prompt": "playful quirky YouTube explainer underscore, pizzicato strings, bouncy marimba, light woodblock percussion, instrumental only",
    },
    "zach-d-films": {
        "bpm": 114,
        "key": "Amin",
        "mode": "tension",
        "prompt": "tense intriguing documentary background music, rhythmic muted synth bass pulse, subtle ticking curiosity, instrumental only",
    },
    "cartoon-3d-short": {
        "bpm": 116,
        "key": "Bmaj",
        "mode": "pluck",
        "prompt": "whimsical historical storybook march underscore, light woodwinds, tuba bounce, crisp brushed snare, instrumental only",
    },
    "dan-koe": {
        "bpm": 84,
        "key": "Amin",
        "mode": "ambient",
        "prompt": "minimal dark ambient felt piano, deep warm sub drone, introspective sparse atmosphere, no drums, instrumental",
    },
    "minimalistic-graphics": {
        "bpm": 92,
        "key": "Cmaj",
        "mode": "ambient",
        "prompt": "minimalist calm electronic underscore, soft glassy bell harmonics, clean modern texture, instrumental only",
    },
    "graph": {
        "bpm": 110,
        "key": "Emaj",
        "mode": "arp",
        "prompt": "sleek modern tech growth motion graphics bed, crisp muted synth plucks, subtle forward momentum, instrumental only",
    },
    "breakdown": {
        "bpm": 104,
        "key": "Dmin",
        "mode": "tension",
        "prompt": "precision hardware teardown studio underscore, sleek industrial electronic pulse, glassy bells, deep sub, instrumental only",
    },
    "map-route": {
        "bpm": 116,
        "key": "Fmaj",
        "mode": "pluck",
        "prompt": "breezy urban commute lo-fi electric piano, soft bassline, crisp minimal groove, instrumental only",
    },
    "minecraft": {
        "bpm": 86,
        "key": "Cmaj",
        "mode": "ambient",
        "prompt": "calm nostalgic solo acoustic piano with warm soft analog pad, peaceful cozy voxel game soundtrack, instrumental",
    },
    "roblox": {
        "bpm": 128,
        "key": "Gmaj",
        "mode": "arp",
        "prompt": "upbeat bright colorful 3D game soundtrack, bouncy synth lead, energetic playful bassline, instrumental only",
    },
    "low-poly": {
        "bpm": 88,
        "key": "Amin",
        "mode": "ambient",
        "prompt": "nostalgic PS1 retro winter ambient synth chords, warm tape flutter, gentle melancholic pads, instrumental",
    },
    "ps2": {
        "bpm": 132,
        "key": "Emin",
        "mode": "tension",
        "prompt": "early 2000s PS2 night city action breakbeat, gritty bassline, wet neon analog synth stabs, instrumental only",
    },
    "sims": {
        "bpm": 122,
        "key": "Cmaj",
        "mode": "pluck",
        "prompt": "cheerful 2004 life-sim build mode soundtrack, jaunty acoustic piano, bright marimba, friendly bass, instrumental only",
    },
}

# MIDI note roots & chord progressions (major / minor)
KEY_ROOT_MIDI: dict[str, tuple[int, bool]] = {
    "Cmaj": (60, False), "Cmin": (60, True),
    "Dmaj": (62, False), "Dmin": (62, True),
    "Emaj": (64, False), "Emin": (64, True),
    "Fmaj": (65, False), "Fmin": (65, True),
    "Gmaj": (67, False), "Gmin": (67, True),
    "Amaj": (57, False), "Amin": (57, True),
    "Bmaj": (59, False), "Bmin": (59, True),
}


def _midi_to_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def _has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _api_alive(base_url: str) -> bool:
    for path in ("/health", "/docs", "/"):
        try:
            req = urllib.request.Request(base_url.rstrip("/") + path, method="GET")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            continue
    return False


def build_beat_grid(duration: float, bpm: float, beats_per_bar: int = 4) -> dict[str, Any]:
    beat_dur = 60.0 / max(40.0, bpm)
    beats: list[float] = []
    downbeats: list[float] = []
    idx = 0
    while True:
        t = idx * beat_dur
        if t > duration + 1e-6:
            break
        t_r = round(t, 4)
        beats.append(t_r)
        if idx % beats_per_bar == 0:
            downbeats.append(t_r)
        idx += 1
    return {
        "bpm": bpm,
        "beats_per_bar": beats_per_bar,
        "duration": round(duration, 3),
        "beats": beats,
        "downbeats": downbeats,
    }


def synthesize_underscore(
    duration: float,
    bpm: float,
    key: str,
    mode: str = "pluck",
    sr: int = SR,
) -> tuple[list[float], list[float]]:
    """Pure-Python 48 kHz stereo musical underscore synthesizer."""
    root_midi, is_minor = KEY_ROOT_MIDI.get(key, (60, False))
    # Classic 4-bar chord progressions
    if is_minor:
        # i - VI - III - VII
        chords = [
            (0, 3, 7, 12),
            (-4, 0, 3, 7),
            (3, 7, 10, 15),
            (-2, 2, 5, 10),
        ]
    else:
        # I - V - vi - IV
        chords = [
            (0, 4, 7, 12),
            (7, 11, 14, 19),
            (9, 12, 16, 21),
            (5, 9, 12, 17),
        ]

    n = max(sr, int(round(duration * sr)))
    left = [0.0] * n
    right = [0.0] * n
    beat_dur = 60.0 / max(40.0, bpm)
    bar_dur = beat_dur * 4.0

    # Precompute note frequencies per bar
    bar_freqs = [
        [_midi_to_hz(root_midi + semi) for semi in ch]
        for ch in chords
    ]
    bass_freqs = [_midi_to_hz(root_midi + ch[0] - 12) for ch in chords]

    fade_in = min(int(0.6 * sr), n // 6)
    fade_out = min(int(1.2 * sr), n // 4)

    for i in range(n):
        t = i / float(sr)
        bar_f = t / bar_dur
        bar_idx = int(bar_f) % len(chords)
        bar_pos = bar_f - int(bar_f)
        beat_f = t / beat_dur
        beat_idx = int(beat_f)
        beat_pos = beat_f - beat_idx
        sub_f = beat_f * 2.0
        sub_idx = int(sub_f)
        sub_pos = sub_f - sub_idx

        freqs = bar_freqs[bar_idx]
        bass_hz = bass_freqs[bar_idx]

        # 1. Warm stereo pad bed (gentle detuned sine + soft 2nd harmonic)
        pad_env = 0.78 + 0.22 * math.sin(math.pi * bar_pos)
        pad_l = 0.0
        pad_r = 0.0
        for ci, hz in enumerate(freqs[:3]):
            w_l = 2.0 * math.pi * (hz * 0.9985) * t
            w_r = 2.0 * math.pi * (hz * 1.0015) * t
            pad_l += (math.sin(w_l) + 0.14 * math.sin(2.0 * w_l)) * (0.14 / (1.0 + 0.25 * ci))
            pad_r += (math.sin(w_r) + 0.14 * math.sin(2.0 * w_r)) * (0.14 / (1.0 + 0.25 * ci))
        pad_l *= pad_env
        pad_r *= pad_env

        # 2. Warm sub bass on beats 1 and 3 (or driving 8ths in tension mode)
        if mode == "tension":
            b_env = math.exp(-sub_pos * 5.2) * (1.0 if sub_idx % 2 == 0 else 0.55)
        elif mode == "ambient":
            b_env = 0.55 * math.sin(math.pi * bar_pos) ** 0.5
        else:
            b_env = math.exp(-beat_pos * 3.4) if (beat_idx % 2 == 0) else 0.22 * math.exp(-beat_pos * 4.5)
        bass = (math.sin(2.0 * math.pi * bass_hz * t) * 0.24 + math.sin(4.0 * math.pi * bass_hz * t) * 0.06) * b_env

        # 3. Mode-specific melodic articulation (pluck / arp / pulse)
        mel_l = 0.0
        mel_r = 0.0
        if mode == "pluck":
            note_hz = freqs[sub_idx % len(freqs)] * (2.0 if sub_idx % 4 == 3 else 1.0)
            p_env = min(1.0, sub_pos / 0.02) * math.exp(-sub_pos * 7.5)
            tone = (math.sin(2.0 * math.pi * note_hz * t) + 0.25 * math.sin(4.0 * math.pi * note_hz * t)) * p_env * 0.18
            pan_s = 0.35 if sub_idx % 2 == 0 else -0.35
            mel_l = tone * (1.0 - pan_s)
            mel_r = tone * (1.0 + pan_s)
        elif mode == "arp":
            arp_idx = int(beat_f * 4.0)
            arp_pos = (beat_f * 4.0) - arp_idx
            note_hz = freqs[arp_idx % len(freqs)] * 2.0
            a_env = min(1.0, arp_pos / 0.03) * math.exp(-arp_pos * 6.5)
            tone = (math.sin(2.0 * math.pi * note_hz * t) + 0.18 * math.sin(6.0 * math.pi * note_hz * t)) * a_env * 0.15
            pan_s = 0.45 * math.sin(arp_idx * 1.1)
            mel_l = tone * (1.0 - pan_s)
            mel_r = tone * (1.0 + pan_s)
        elif mode == "tension":
            # Soft muted clock pulse + subtle high harmonic
            tick_hz = freqs[(sub_idx // 2) % 3] * 2.0
            t_env = math.exp(-sub_pos * 14.0)
            pulse = math.sin(2.0 * math.pi * tick_hz * t) * t_env * 0.14
            mel_l = pulse * 0.85
            mel_r = pulse * 1.15
        else:  # ambient felt-piano chime on downbeats
            note_hz = freqs[bar_idx % len(freqs)] * 2.0
            a_env = min(1.0, bar_pos / 0.015) * math.exp(-bar_pos * 3.8)
            chime = math.sin(2.0 * math.pi * note_hz * t) * a_env * 0.14
            mel_l = chime * 1.1
            mel_r = chime * 0.9

        # 4. Soft kick thump on beats 1 & 3 for non-ambient modes
        kick = 0.0
        if mode != "ambient" and (beat_idx % 2 == 0) and beat_pos < 0.25:
            kt = beat_pos * beat_dur
            kf = 48.0 + 70.0 * math.exp(-kt * 32.0)
            kick = math.sin(2.0 * math.pi * kf * kt) * math.exp(-kt * 16.0) * 0.16

        # Master fade envelope
        env_m = 1.0
        if i < fade_in:
            env_m *= i / float(max(1, fade_in))
        if i >= n - fade_out:
            env_m *= (n - 1 - i) / float(max(1, fade_out))

        left[i] = math.tanh((pad_l + bass + mel_l + kick) * 1.15) * env_m * 0.72
        right[i] = math.tanh((pad_r + bass + mel_r + kick) * 1.15) * env_m * 0.72

    return left, right


def write_stereo_wav(path: Path, left: list[float], right: list[float], sr: int = SR) -> None:
    n = min(len(left), len(right))
    pcm = array.array("h", [0] * (2 * n))
    for i in range(n):
        pcm[2 * i] = max(-32767, min(32767, int(round(left[i] * 32767.0))))
        pcm[2 * i + 1] = max(-32767, min(32767, int(round(right[i] * 32767.0))))
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def run_acestep_api(prompt: str, duration: float, bpm: float, key: str, args: argparse.Namespace) -> None:
    """Call a running ACE-Step 1.5 local REST API (uv run acestep-api)."""
    url = args.api_url.rstrip("/") + "/release_task"
    payload = {
        "prompt": prompt,
        "lyrics": args.lyrics or "[Instrumental]",
        "audio_duration": float(duration),
        "bpm": int(round(bpm)),
        "key_scale": key,
        "audio_format": "wav",
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        sys.exit(
            f"Could not reach ACE-Step 1.5 API at {args.api_url} ({exc}).\n"
            "Start it with `uv run acestep-api` inside ACE-Step-1.5, or use `--engine synth` for instant CPU music."
        )

    audio_path = body.get("audio_path") or (body.get("data") or {}).get("audio_path")
    if audio_path and Path(audio_path).is_file():
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(audio_path, args.out)
        print(f"[acestep-api] copied generated track to {args.out}")
        return

    # Save response metadata if the server returned an async task_id
    task_json = args.out.with_suffix(".acestep_task.json")
    task_json.parent.mkdir(parents=True, exist_ok=True)
    task_json.write_text(json.dumps(body, indent=2), encoding="utf-8")
    print(f"[acestep-api] task submitted; response saved to {task_json}")


def run_acestep_python(prompt: str, duration: float, args: argparse.Namespace) -> None:
    from acestep.pipeline_ace_step import ACEStepPipeline  # type: ignore

    pipe = ACEStepPipeline(cpu_offload=True, overlapped_decode=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    pipe(
        audio_duration=float(duration),
        prompt=prompt,
        lyrics=args.lyrics or "[inst]",
        infer_step=args.steps,
        guidance_scale=15.0,
        save_path=str(args.out),
    )
    print(f"[acestep] wrote {args.out}")


def cmd_doctor(api_url: str) -> int:
    print("Music Score Environment Check")
    print("=" * 40)
    print(f"FFmpeg:              {shutil.which('ffmpeg') or 'NOT FOUND'}")
    print(f"acestep-api ({api_url}): {'ONLINE' if _api_alive(api_url) else 'offline (start with: uv run acestep-api)'}")
    print(f"acestep (Python):    {'READY' if _has_module('acestep') else 'optional -> https://github.com/ACE-Music/ACE-Step-1.5'}")
    print("synth (built-in):    READY (pure Python stdlib, 48 kHz stereo)")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Free open-source AI music & animation underscore composer.")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("presets", help="List built-in animation style music presets")
    pd = sub.add_parser("doctor", help="Check installed music engines")
    pd.add_argument("--api-url", default="http://localhost:8001")

    pg = sub.add_parser("generate", help="Generate background music track + beats.json")
    pg.add_argument("--style", default="vox", choices=sorted(STYLE_PRESETS.keys()), help="Visual skill style preset")
    pg.add_argument("--prompt", default="", help="Custom music prompt (overrides style prompt)")
    pg.add_argument("--lyrics", default="", help="Optional song lyrics (defaults to instrumental)")
    pg.add_argument("--duration", type=float, default=30.0, help="Duration in seconds (default: 30)")
    pg.add_argument("--bpm", type=float, default=0.0, help="Tempo override (default: from style preset)")
    pg.add_argument("--key", default="", help="Musical key override (e.g. Cmaj, Dmin, Amin)")
    pg.add_argument("--engine", default="auto", choices=["auto", "acestep-api", "acestep", "synth"])
    pg.add_argument("--api-url", default="http://localhost:8001", help="ACE-Step 1.5 local API URL")
    pg.add_argument("--steps", type=int, default=27, help="ACE-Step diffusion steps")
    pg.add_argument("--out", type=Path, default=Path("audio/music.wav"), help="Output 48 kHz stereo WAV")
    pg.add_argument("--dry-run", action="store_true")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.cmd == "presets":
        print(json.dumps(STYLE_PRESETS, indent=2))
        return 0
    if args.cmd == "doctor":
        return cmd_doctor(args.api_url)

    preset = STYLE_PRESETS[args.style]
    prompt = args.prompt or preset["prompt"]
    bpm = args.bpm if args.bpm > 0 else float(preset["bpm"])
    key = args.key or preset["key"]
    mode = preset["mode"]

    engine = args.engine
    if engine == "auto":
        if _api_alive(args.api_url):
            engine = "acestep-api"
        elif _has_module("acestep"):
            engine = "acestep"
        else:
            engine = "synth"

    beats = build_beat_grid(args.duration, bpm)
    if args.dry_run:
        print(json.dumps({
            "engine": engine,
            "style": args.style,
            "prompt": prompt,
            "bpm": bpm,
            "key": key,
            "duration": args.duration,
            "beats_count": len(beats["beats"]),
            "out": str(args.out),
        }, indent=2))
        return 0

    if engine == "acestep-api":
        run_acestep_api(prompt, args.duration, bpm, key, args)
    elif engine == "acestep":
        run_acestep_python(prompt, args.duration, args)
    else:
        left, right = synthesize_underscore(args.duration, bpm=bpm, key=key, mode=mode, sr=SR)
        write_stereo_wav(args.out, left, right, SR)
        print(f"[synth] wrote {args.out} ({args.duration:.2f}s stereo 48kHz, style={args.style}, {bpm:.0f} BPM {key})")

    beats_path = args.out.parent / "beats.json"
    beats_path.parent.mkdir(parents=True, exist_ok=True)
    beats_path.write_text(json.dumps(beats, indent=2), encoding="utf-8")
    print(f"[beats] wrote {beats_path} ({len(beats['beats'])} beats @ {bpm:.0f} BPM)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
