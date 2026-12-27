#!/usr/bin/env python3
"""Multi-engine free open-source AI voiceover, voice design, and cloning CLI.

Supported engines (all free, open-source, Apache-2.0 / MIT):
  - pocket  : Kyutai Pocket TTS (100M, MIT, ~6x real-time on CPU, WAV cloning, 7 langs)
  - qwen3   : Alibaba Qwen3-TTS (0.6B/1.7B, Apache-2.0, VoiceDesign / CustomVoice / 3s Clone, 10 langs)
  - voxcpm  : OpenBMB VoxCPM2 (2B, Apache-2.0, 48 kHz studio audio, 30 langs, Design & Clone)
  - kokoro  : Kokoro-82M ONNX (82M, Apache-2.0, ultra-fast CPU + voice blending)

Usage:
  python3 skills/voice-studio/generate.py --list-engines
  python3 skills/voice-studio/generate.py --doctor
  python3 skills/voice-studio/generate.py script.json --engine pocket --voice marius --out audio/vo.wav
  python3 skills/voice-studio/generate.py --text "Hello world!" --engine qwen3 --mode design \\
      --instruct "Warm, punchy science documentary narrator" --out audio/vo.wav
"""
from __future__ import annotations

import argparse
import array
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
KIT = REPO / "kit"

ENGINES: dict[str, dict[str, Any]] = {
    "pocket": {
        "name": "Kyutai Pocket TTS",
        "license": "MIT / CC-BY-4.0",
        "hardware": "CPU (~6x real-time) or GPU",
        "languages": ["english", "french", "german", "spanish", "italian", "portuguese", "dutch"],
        "modes": ["preset", "clone"],
        "default_voice": "alba",
        "install": "pip install pocket-tts scipy",
        "module": "pocket_tts",
    },
    "qwen3": {
        "name": "Alibaba Qwen3-TTS",
        "license": "Apache-2.0",
        "hardware": "GPU recommended (4-8 GB VRAM)",
        "languages": [
            "English", "Chinese", "Japanese", "Korean", "German",
            "French", "Russian", "Portuguese", "Spanish", "Italian",
        ],
        "modes": ["custom", "design", "clone"],
        "default_voice": "Ryan",
        "install": "pip install -U qwen-tts soundfile",
        "module": "qwen_tts",
    },
    "voxcpm": {
        "name": "OpenBMB VoxCPM2",
        "license": "Apache-2.0",
        "hardware": "GPU recommended (>=8 GB VRAM, 48 kHz native)",
        "languages": ["30 languages (auto-detected from text)"],
        "modes": ["tts", "design", "clone"],
        "default_voice": "",
        "install": "pip install -U voxcpm soundfile",
        "module": "voxcpm",
    },
    "kokoro": {
        "name": "Kokoro-82M ONNX",
        "license": "Apache-2.0",
        "hardware": "CPU (~10x real-time)",
        "languages": ["en-us", "en-gb", "es", "fr-fr", "it", "pt-br", "ja", "zh"],
        "modes": ["preset", "blend"],
        "default_voice": "am_michael",
        "install": "bash kit/setup.sh --voice",
        "module": "kokoro_onnx",
    },
}

POCKET_VOICES = {
    "alba": "hf://kyutai/tts-voices/alba-mackenna/casual.wav",
    "anna": "hf://kyutai/tts-voices/vctk/p228_023_enhanced.wav",
    "azelma": "hf://kyutai/tts-voices/vctk/p303_023_enhanced.wav",
    "charles": "hf://kyutai/tts-voices/vctk/p254_023_enhanced.wav",
    "cosette": "hf://kyutai/tts-voices/expresso/ex04-ex02_confused_001_channel1_499s.wav",
    "eponine": "hf://kyutai/tts-voices/vctk/p262_023_enhanced.wav",
    "estelle": "hf://kyutai/tts-voices/unmute-prod-website/developpeuse-3.wav",
    "eve": "hf://kyutai/tts-voices/vctk/p361_023_enhanced.wav",
    "fantine": "hf://kyutai/tts-voices/vctk/p244_023_enhanced.wav",
    "george": "hf://kyutai/tts-voices/vctk/p315_023_enhanced.wav",
    "jane": "hf://kyutai/tts-voices/vctk/p339_023_enhanced.wav",
    "javert": "hf://kyutai/tts-voices/voice-donations/Butter.wav",
    "jean": "hf://kyutai/tts-voices/ears/p010/freeform_speech_01_enhanced.wav",
    "marius": "hf://kyutai/tts-voices/voice-donations/Selfie.wav",
    "mary": "hf://kyutai/tts-voices/vctk/p333_023_enhanced.wav",
    "michael": "hf://kyutai/tts-voices/vctk/p360_023_enhanced.wav",
    "paul": "hf://kyutai/tts-voices/vctk/p259_023_enhanced.wav",
    "vera": "hf://kyutai/tts-voices/vctk/p229_023_enhanced.wav",
}


@dataclass
class ScriptCue:
    index: int
    text: str
    voice: str = ""
    instruct: str = ""
    language: str = ""
    speed: float | None = None
    pause: float | None = None


def _has_module(mod_name: str) -> bool:
    return importlib.util.find_spec(mod_name) is not None


def _kokoro_models_ready() -> bool:
    return (KIT / "models" / "kokoro-v1.0.onnx").is_file() and (KIT / "models" / "voices-v1.0.bin").is_file()


def _parakeet_ready() -> bool:
    return any((KIT / "models").glob("sherpa-onnx-nemo-parakeet*"))


def load_script(script_path: Path | None, text: str | None) -> list[ScriptCue]:
    if text is not None:
        raw_lines = [line.strip() for line in text.splitlines() if line.strip()]
        return [ScriptCue(index=i, text=t) for i, t in enumerate(raw_lines)]

    if script_path is None:
        raise ValueError("Provide a script.json / script.txt path or --text.")
    if not script_path.is_file():
        raise FileNotFoundError(f"Script file not found: {script_path}")

    raw_text = script_path.read_text(encoding="utf-8").strip()
    if script_path.suffix.lower() == ".json":
        data = json.loads(raw_text)
        if isinstance(data, str):
            data = [data]
        if not isinstance(data, list):
            raise ValueError("script.json must be a JSON array of strings or cue objects.")
        cues: list[ScriptCue] = []
        for i, item in enumerate(data):
            if isinstance(item, str):
                if item.strip():
                    cues.append(ScriptCue(index=len(cues), text=item.strip()))
            elif isinstance(item, dict):
                line_text = str(item.get("text", "")).strip()
                if not line_text:
                    continue
                cues.append(
                    ScriptCue(
                        index=len(cues),
                        text=line_text,
                        voice=str(item.get("voice") or item.get("speaker") or ""),
                        instruct=str(item.get("instruct") or item.get("emotion") or ""),
                        language=str(item.get("language") or ""),
                        speed=float(item["speed"]) if item.get("speed") is not None else None,
                        pause=float(item["pause"]) if item.get("pause") is not None else None,
                    )
                )
            else:
                raise ValueError(f"Unsupported cue entry at index {i}: {type(item).__name__}")
        return cues

    raw_lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    return [ScriptCue(index=i, text=t) for i, t in enumerate(raw_lines)]


def detect_best_engine(requested: str, mode: str, ref_audio: str | None, instruct: str | None) -> str:
    if requested != "auto":
        if requested not in ENGINES:
            raise ValueError(f"Unknown engine '{requested}'. Choose from: auto, {', '.join(ENGINES)}")
        return requested

    has_cuda = False
    if _has_module("torch"):
        try:
            import torch  # type: ignore

            has_cuda = bool(torch.cuda.is_available())
        except Exception:
            has_cuda = False

    # Prefer GPU-class design/cloning engines when CUDA is available and requested
    if has_cuda:
        if (mode == "design" or instruct) and _has_module("qwen_tts"):
            return "qwen3"
        if _has_module("voxcpm"):
            return "voxcpm"
        if _has_module("qwen_tts"):
            return "qwen3"

    # CPU-first: Pocket TTS supports instant WAV cloning on CPU; Kokoro is ultra-fast fallback
    if ref_audio and _has_module("pocket_tts"):
        return "pocket"
    if _has_module("pocket_tts"):
        return "pocket"
    if _has_module("kokoro_onnx") and _kokoro_models_ready():
        return "kokoro"
    if _has_module("qwen_tts"):
        return "qwen3"
    if _has_module("voxcpm"):
        return "voxcpm"
    return "pocket"


def trim_silence_np(samples: Any, sr: int, threshold: float = 0.01) -> Any:
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    idx = np.where(np.abs(arr) > threshold)[0]
    if len(idx) == 0:
        return arr
    lo = max(0, int(idx[0]) - int(0.02 * sr))
    hi = min(len(arr), int(idx[-1]) + int(0.05 * sr))
    return arr[lo:hi]


def resample_np(samples: Any, src_sr: int, dst_sr: int) -> Any:
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    if src_sr == dst_sr or len(arr) == 0:
        return arr
    dst_len = max(1, int(round(len(arr) * dst_sr / src_sr)))
    x_old = np.linspace(0.0, 1.0, len(arr), endpoint=False)
    x_new = np.linspace(0.0, 1.0, dst_len, endpoint=False)
    return np.interp(x_new, x_old, arr).astype(np.float32)


def write_wav_pcm16(path: Path, samples: Any, sr: int) -> None:
    import numpy as np

    arr = np.asarray(samples, dtype=np.float32)
    if arr.ndim > 1:
        arr = arr.mean(axis=1)
    arr = np.clip(arr, -1.0, 1.0)
    pcm = (arr * 32767.0).astype("<i2")
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def extract_lipsync_curve(wav_path: Path, fps: int = 30) -> dict[str, Any]:
    """Pure-stdlib RMS mouth-open envelope extractor (0.0..1.0 per video frame)."""
    with wave.open(str(wav_path), "rb") as wf:
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sw != 2:
        raise ValueError(f"extract_lipsync_curve expects 16-bit PCM WAV (got {sw * 8}-bit)")

    samples = array.array("h")
    samples.frombytes(raw)
    if nch > 1:
        mono = [
            sum(samples[i + c] for c in range(nch)) / (nch * 32768.0)
            for i in range(0, len(samples), nch)
        ]
    else:
        mono = [s / 32768.0 for s in samples]

    dur = len(mono) / float(sr) if sr else 0.0
    total_frames = max(1, int(math.ceil(dur * fps)))
    hop = max(1, int(round(sr / fps)))
    rms_vals: list[float] = []
    for f in range(total_frames):
        s0 = f * hop
        s1 = min(len(mono), s0 + hop)
        if s1 <= s0:
            rms_vals.append(0.0)
            continue
        seg = mono[s0:s1]
        rms = math.sqrt(sum(v * v for v in seg) / len(seg))
        rms_vals.append(rms)

    peak = max(rms_vals) if rms_vals else 1.0
    scale = peak if peak > 1e-4 else 1.0
    frames = []
    smooth = 0.0
    for f, r in enumerate(rms_vals):
        norm = min(1.0, max(0.0, (r / scale - 0.04) / 0.86))
        # Fast attack, gentle release so animated mouths feel natural
        alpha = 0.65 if norm > smooth else 0.35
        smooth = smooth + alpha * (norm - smooth)
        frames.append({
            "f": f,
            "t": round(f / fps, 4),
            "mouth": round(smooth, 3),
            "rms": round(r, 4),
        })

    return {
        "source": str(wav_path.name),
        "fps": fps,
        "sample_rate": sr,
        "duration": round(dur, 3),
        "frames": frames,
    }


def write_srt_from_words(words_json: Path, srt_path: Path, max_words: int = 4) -> None:
    words = json.loads(words_json.read_text(encoding="utf-8"))

    def fmt_ts(sec: float) -> str:
        ms = int(round(max(0.0, sec) * 1000))
        h, rem = divmod(ms, 3600_000)
        m, rem = divmod(rem, 60_000)
        s, rem = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{rem:03d}"

    blocks: list[str] = []
    idx = 1
    for i in range(0, len(words), max_words):
        chunk = words[i : i + max_words]
        if not chunk:
            continue
        start = float(chunk[0]["s"])
        end = max(start + 0.15, float(chunk[-1]["e"]))
        txt = " ".join(str(w["w"]) for w in chunk)
        blocks.append(f"{idx}\n{fmt_ts(start)} --> {fmt_ts(end)}\n{txt}\n")
        idx += 1
    srt_path.write_text("\n".join(blocks), encoding="utf-8")


def run_pocket(cues: list[ScriptCue], args: argparse.Namespace) -> tuple[list[Any], int]:
    from pocket_tts import TTSModel  # type: ignore

    lang = args.language or "english"
    model = TTSModel.load_model(language=lang)
    sr = int(model.sample_rate)
    state_cache: dict[str, Any] = {}

    def resolve_prompt(voice_key: str) -> str:
        if args.ref_audio:
            return str(args.ref_audio)
        v = voice_key or args.voice or "alba"
        if Path(v).is_file() or v.startswith(("hf://", "http://", "https://")):
            return v
        return POCKET_VOICES.get(v.lower(), v)

    clips = []
    for cue in cues:
        prompt_ref = resolve_prompt(cue.voice)
        if prompt_ref not in state_cache:
            state_cache[prompt_ref] = model.get_state_for_audio_prompt(prompt_ref)
        audio = model.generate_audio(state_cache[prompt_ref], cue.text)
        arr = audio.numpy() if hasattr(audio, "numpy") else audio
        clips.append(trim_silence_np(arr, sr))
    return clips, sr


def run_qwen3(cues: list[ScriptCue], args: argparse.Namespace) -> tuple[list[Any], int]:
    import torch  # type: ignore
    from qwen_tts import Qwen3TTSModel  # type: ignore

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    dtype = torch.bfloat16 if device.startswith("cuda") else torch.float32
    mode = args.mode
    if mode == "auto":
        if args.ref_audio:
            mode = "clone"
        elif args.instruct and not args.voice:
            mode = "design"
        else:
            mode = "custom"

    size = args.model_size or "1.7B"
    if mode == "design":
        model_id = args.model or "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
    elif mode == "clone":
        model_id = args.model or f"Qwen/Qwen3-TTS-12Hz-{size}-Base"
    else:
        model_id = args.model or f"Qwen/Qwen3-TTS-12Hz-{size}-CustomVoice"

    model = Qwen3TTSModel.from_pretrained(model_id, device_map=device, dtype=dtype)
    sr = 24000
    clips = []

    if mode == "clone":
        if not args.ref_audio:
            raise ValueError("qwen3 --mode clone requires --ref-audio <wav>")
        prompt_items = model.create_voice_clone_prompt(
            ref_audio=str(args.ref_audio),
            ref_text=args.ref_text or "",
            x_vector_only_mode=not bool(args.ref_text),
        )
        for cue in cues:
            wavs, sr = model.generate_voice_clone(
                text=cue.text,
                language=cue.language or args.language or "English",
                voice_clone_prompt=prompt_items,
            )
            clips.append(trim_silence_np(wavs[0], sr))
        return clips, int(sr)

    if mode == "design":
        base_instruct = args.instruct or "Warm, clear documentary narrator, natural pacing"
        if args.consistent and len(cues) > 1:
            # Voice Design then Clone for consistent timbre across all lines
            wavs, sr = model.generate_voice_design(
                text=cues[0].text,
                language=cues[0].language or args.language or "English",
                instruct=cues[0].instruct or base_instruct,
            )
            first_clip = trim_silence_np(wavs[0], sr)
            clips.append(first_clip)
            del model
            clone_model = Qwen3TTSModel.from_pretrained(
                f"Qwen/Qwen3-TTS-12Hz-{size}-Base", device_map=device, dtype=dtype
            )
            prompt_items = clone_model.create_voice_clone_prompt(
                ref_audio=(first_clip, int(sr)),
                ref_text=cues[0].text,
                x_vector_only_mode=False,
            )
            for cue in cues[1:]:
                wavs, sr = clone_model.generate_voice_clone(
                    text=cue.text,
                    language=cue.language or args.language or "English",
                    voice_clone_prompt=prompt_items,
                )
                clips.append(trim_silence_np(wavs[0], sr))
            return clips, int(sr)

        for cue in cues:
            wavs, sr = model.generate_voice_design(
                text=cue.text,
                language=cue.language or args.language or "English",
                instruct=cue.instruct or base_instruct,
            )
            clips.append(trim_silence_np(wavs[0], sr))
        return clips, int(sr)

    # CustomVoice mode
    for cue in cues:
        wavs, sr = model.generate_custom_voice(
            text=cue.text,
            language=cue.language or args.language or "English",
            speaker=cue.voice or args.voice or "Ryan",
            instruct=cue.instruct or args.instruct or "",
        )
        clips.append(trim_silence_np(wavs[0], sr))
    return clips, int(sr)


def run_voxcpm(cues: list[ScriptCue], args: argparse.Namespace) -> tuple[list[Any], int]:
    from voxcpm import VoxCPM  # type: ignore

    model_id = args.model or "openbmb/VoxCPM2"
    model = VoxCPM.from_pretrained(model_id, load_denoiser=False)
    sr = int(model.tts_model.sample_rate)
    clips = []

    for cue in cues:
        style = cue.instruct or args.instruct or ""
        prompt_text_line = f"({style}){cue.text}" if style else cue.text
        kwargs: dict[str, Any] = {
            "text": prompt_text_line,
            "cfg_value": args.cfg,
            "inference_timesteps": args.steps,
        }
        if args.seed is not None:
            kwargs["seed"] = args.seed
        if args.ref_audio:
            kwargs["reference_wav_path"] = str(args.ref_audio)
            if args.ref_text:
                kwargs["prompt_wav_path"] = str(args.ref_audio)
                kwargs["prompt_text"] = args.ref_text
        wav = model.generate(**kwargs)
        clips.append(trim_silence_np(wav, sr))
    return clips, sr


def run_kokoro(cues: list[ScriptCue], args: argparse.Namespace) -> tuple[list[Any], int]:
    import espeakng_loader  # type: ignore
    from kokoro_onnx import EspeakConfig, Kokoro  # type: ignore

    data = espeakng_loader.get_data_path()
    if len(data) > 100:
        short = os.path.join(tempfile.gettempdir(), "kokoro-espeak-ng-data")
        if not os.path.exists(os.path.join(short, "phontab")):
            shutil.rmtree(short, ignore_errors=True)
            shutil.copytree(data, short)
        data = short
    espeak = EspeakConfig(lib_path=espeakng_loader.get_library_path(), data_path=data)

    model_path = KIT / "models" / "kokoro-v1.0.onnx"
    voices_path = KIT / "models" / "voices-v1.0.bin"
    if not model_path.is_file() or not voices_path.is_file():
        raise FileNotFoundError(
            f"Kokoro models missing in {KIT / 'models'}. Run: bash {KIT / 'setup.sh'} --voice"
        )
    kokoro = Kokoro(str(model_path), str(voices_path), espeak_config=espeak)

    def resolve_voice(spec: str) -> Any:
        if "+" not in spec:
            return spec
        # Blend syntax: "am_michael:0.65+af_heart:0.35"
        blended = None
        total_w = 0.0
        for part in spec.split("+"):
            if ":" in part:
                vname, w_s = part.split(":", 1)
                w = float(w_s)
            else:
                vname, w = part, 1.0
            style = kokoro.get_voice_style(vname.strip())
            blended = style * w if blended is None else blended + style * w
            total_w += w
        return blended / max(total_w, 1e-6)

    clips = []
    sr = 24000
    for cue in cues:
        v_spec = cue.voice or args.voice or "am_michael"
        voice_obj = resolve_voice(v_spec)
        spd = cue.speed if cue.speed is not None else args.speed
        lang = cue.language or args.language or "en-us"
        samples, sr = kokoro.create(cue.text, voice=voice_obj, speed=spd, lang=lang)
        clips.append(trim_silence_np(samples, int(sr)))
    return clips, int(sr)


def run_doctor() -> int:
    print("Voice Studio Environment Check")
    print("=" * 40)
    print(f"Python:   {sys.executable} ({sys.version.split()[0]})")
    print(f"FFmpeg:   {shutil.which('ffmpeg') or 'NOT FOUND'}")
    cuda = False
    if _has_module("torch"):
        try:
            import torch  # type: ignore

            cuda = bool(torch.cuda.is_available())
            print(f"PyTorch:  {torch.__version__} (CUDA={'yes' if cuda else 'no'})")
        except Exception:
            print("PyTorch:  installed (import error)")
    else:
        print("PyTorch:  not installed (not required for kokoro)")

    print("\nTTS Engines:")
    for key, info in ENGINES.items():
        ready = _has_module(info["module"])
        extra = ""
        if key == "kokoro":
            ready = ready and _kokoro_models_ready()
            if not _kokoro_models_ready():
                extra = " (models missing in kit/models)"
        status = "READY" if ready else f"missing -> {info['install']}"
        print(f"  - {key:8s} ({info['license']:13s}): {status}{extra}")

    print("\nWord Alignment:")
    parakeet = _has_module("sherpa_onnx") and _parakeet_ready()
    fw = _has_module("faster_whisper")
    print(f"  - parakeet (kit/words.py): {'READY' if parakeet else 'missing -> bash kit/setup.sh --voice'}")
    print(f"  - faster-whisper:          {'READY' if fw else 'optional -> pip install faster-whisper'}")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Free open-source multi-engine AI voiceover, voice design, and voice cloning."
    )
    p.add_argument("script", nargs="?", type=Path, help="Path to script.json or script.txt")
    p.add_argument("--text", type=str, default=None, help="Direct text (or multiline text) to speak")
    p.add_argument(
        "--engine",
        default="auto",
        choices=["auto", *ENGINES.keys()],
        help="TTS engine (default: auto)",
    )
    p.add_argument(
        "--mode",
        default="auto",
        choices=["auto", "preset", "custom", "design", "clone", "tts", "blend"],
        help="Synthesis mode (default: auto)",
    )
    p.add_argument("--voice", default="", help="Speaker name or Kokoro blend (e.g. am_michael:0.6+af_heart:0.4)")
    p.add_argument("--instruct", default="", help="Natural-language voice design or emotion/pacing direction")
    p.add_argument("--ref-audio", type=Path, default=None, help="Reference WAV/MP3 for zero-shot voice cloning")
    p.add_argument("--ref-text", default="", help="Transcript of --ref-audio (improves Qwen3/VoxCPM cloning)")
    p.add_argument("--language", default="", help="Language name/code (e.g. English, english, en-us)")
    p.add_argument("--model", default="", help="Explicit HuggingFace model ID or local path override")
    p.add_argument("--model-size", default="1.7B", choices=["0.6B", "1.7B"], help="Qwen3-TTS model size")
    p.add_argument("--consistent", action="store_true", help="Qwen3 VoiceDesign: design line 0, then clone for all lines")
    p.add_argument("--speed", type=float, default=1.10, help="Speech rate (Kokoro; default: 1.10)")
    p.add_argument("--gap", type=float, default=0.12, help="Base pause in seconds between lines (default: 0.12)")
    p.add_argument("--sample-rate", type=int, default=48000, help="Output WAV sample rate (default: 48000)")
    p.add_argument("--cfg", type=float, default=2.0, help="CFG scale (VoxCPM2; default: 2.0)")
    p.add_argument("--steps", type=int, default=10, help="Inference diffusion steps (VoxCPM2; default: 10)")
    p.add_argument("--seed", type=int, default=None, help="Optional RNG seed for reproducibility")
    p.add_argument("--out", type=Path, default=Path("audio/vo.wav"), help="Output WAV path (default: audio/vo.wav)")
    p.add_argument("--align", action="store_true", help="Run word-level alignment to emit <out>.words.json")
    p.add_argument("--srt", action="store_true", help="Write SRT captions alongside <out>.words.json")
    p.add_argument("--lipsync", action="store_true", help="Extract frame-accurate mouth-open curve (lipsync.json)")
    p.add_argument("--fps", type=int, default=30, help="FPS for lipsync curve (default: 30)")
    p.add_argument("--list-engines", action="store_true", help="Print supported engines as JSON and exit")
    p.add_argument("--doctor", action="store_true", help="Check installed engines/models and exit")
    p.add_argument("--dry-run", action="store_true", help="Parse script & print execution plan without loading models")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.list_engines:
        print(json.dumps(ENGINES, indent=2))
        return 0
    if args.doctor:
        return run_doctor()

    cues = load_script(args.script, args.text)
    if not cues:
        sys.exit("Script contains no speakable lines.")

    engine = detect_best_engine(args.engine, args.mode, str(args.ref_audio) if args.ref_audio else None, args.instruct)

    plan = {
        "engine": engine,
        "engine_info": ENGINES[engine]["name"],
        "license": ENGINES[engine]["license"],
        "mode": args.mode,
        "voice": args.voice or ENGINES[engine]["default_voice"],
        "instruct": args.instruct,
        "ref_audio": str(args.ref_audio) if args.ref_audio else None,
        "sample_rate": args.sample_rate,
        "lines": len(cues),
        "out": str(args.out),
        "align": args.align,
        "lipsync": args.lipsync,
        "cues": [
            {"i": c.index, "text": c.text, "voice": c.voice, "instruct": c.instruct, "pause": c.pause}
            for c in cues
        ],
    }

    if args.dry_run:
        print(json.dumps(plan, indent=2))
        return 0

    try:
        import numpy as np
    except ImportError as exc:
        sys.exit(f"numpy is required for synthesis ({exc}). Install with: pip install numpy")

    runners = {
        "pocket": run_pocket,
        "qwen3": run_qwen3,
        "voxcpm": run_voxcpm,
        "kokoro": run_kokoro,
    }
    try:
        clips, native_sr = runners[engine](cues, args)
    except ImportError as exc:
        sys.exit(
            f"Engine '{engine}' dependency missing ({exc}).\n"
            f"Install it with:  {ENGINES[engine]['install']}"
        )

    out_dir = args.out.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    target_sr = args.sample_rate
    merged: list[Any] = []
    meta: list[dict[str, Any]] = []
    t = 0.0

    for cue, clip in zip(cues, clips):
        resampled = resample_np(clip, native_sr, target_sr)
        line_wav = out_dir / f"line_{cue.index:02d}.wav"
        write_wav_pcm16(line_wav, resampled, target_sr)
        dur = len(resampled) / float(target_sr)
        meta.append({
            "i": cue.index,
            "text": cue.text,
            "voice": cue.voice or args.voice or ENGINES[engine]["default_voice"],
            "start": round(t, 3),
            "dur": round(dur, 3),
        })
        merged.append(resampled)
        if cue.pause is not None:
            gap = cue.pause
        else:
            extra = 0.12 if cue.index == 0 or cue.text.rstrip().endswith(("?", "!")) else 0.0
            gap = args.gap + extra
        if gap > 0:
            merged.append(np.zeros(int(round(gap * target_sr)), dtype=np.float32))
        t += dur + max(0.0, gap)

    full_vo = np.concatenate(merged) if merged else np.zeros(target_sr // 10, dtype=np.float32)
    write_wav_pcm16(args.out, full_vo, target_sr)
    lines_json = out_dir / "lines.json"
    lines_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[{engine}] wrote {args.out} ({len(full_vo) / target_sr:.2f}s, {target_sr} Hz, {len(cues)} lines)")

    if args.lipsync:
        ls = extract_lipsync_curve(args.out, fps=args.fps)
        ls_path = out_dir / "lipsync.json"
        ls_path.write_text(json.dumps(ls, indent=2), encoding="utf-8")
        print(f"[lipsync] wrote {ls_path} ({len(ls['frames'])} frames @ {args.fps} fps)")

    if args.align:
        words_py = KIT / "words.py"
        if args.script is not None and args.script.suffix.lower() == ".json":
            script_for_align = args.script
            tmp_script = None
        else:
            tmp_script = out_dir / "_script_align.json"
            tmp_script.write_text(json.dumps([c.text for c in cues], indent=2), encoding="utf-8")
            script_for_align = tmp_script
        try:
            subprocess.run(
                [sys.executable, str(words_py), str(args.out), str(script_for_align)],
                check=True,
            )
            words_out = args.out.with_suffix(".words.json")
            if args.srt and words_out.is_file():
                srt_out = args.out.with_suffix(".srt")
                write_srt_from_words(words_out, srt_out)
                print(f"[srt] wrote {srt_out}")
        finally:
            if tmp_script and tmp_script.exists():
                tmp_script.unlink()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
