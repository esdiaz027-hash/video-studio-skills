"""Shared build driver for HTML/GSAP/Three.js animation skills with CPU parallel rendering & caching.

Called by each skill's build.py:
    anim.build(HERE / 'template.html', DEFAULTS, duration=lambda s: 4.4, three=True, check=check)

CLI usage:
    python3 build.py <spec.json> [--snap 1.0,2.5] [--fps 30] [--workers auto] [--draft] [--no-cache] [--out output.mp4]
    python3 build.py --default   [--snap 1.0,2.5] [--fps 30] [--out output.mp4]
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

KIT_DIR = Path(__file__).resolve().parent
REPO_DIR = KIT_DIR.parent
DEFAULT_CACHE_DIR = REPO_DIR / ".render-cache" / "build"


def _parse_dimensions(html: str) -> tuple[int, int, int]:
    w = int(m.group(1)) if (m := re.search(r'data-width="(\d+)"', html)) else 1080
    h = int(m.group(1)) if (m := re.search(r'data-height="(\d+)"', html)) else 1920
    fps = int(m.group(1)) if (m := re.search(r'data-fps="(\d+)"', html)) else 30
    return w, h, fps


def _ensure_kit_ready(three: bool) -> None:
    gsap_ok = (KIT_DIR / "vendor" / "gsap.min.js").is_file() or (
        KIT_DIR / "node_modules" / "gsap" / "dist" / "gsap.min.js"
    ).is_file()
    three_ok = (KIT_DIR / "node_modules" / "three" / "build" / "three.module.js").is_file()
    pw_ok = (KIT_DIR / "node_modules" / "playwright").is_dir()
    if not (gsap_ok and pw_ok and (not three or three_ok)):
        sys.exit(
            f"Shared kit dependencies are missing in {KIT_DIR}.\n"
            f"Run:  bash {KIT_DIR / 'setup.sh'}"
        )


def _make_contact_sheet(snap_dir: Path) -> Path | None:
    pngs = sorted(snap_dir.glob("snap_*.png"))
    if len(pngs) < 2:
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    imgs = [Image.open(p) for p in pngs]
    tw = 360
    th = int(tw * imgs[0].height / imgs[0].width)
    cols = min(4, len(imgs))
    rows = (len(imgs) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (18, 18, 22))
    for i, im in enumerate(imgs):
        r, c = divmod(i, cols)
        sheet.paste(im.resize((tw, th), Image.Resampling.LANCZOS), (c * tw, r * th))
    out = snap_dir / "sheet.png"
    sheet.save(out)
    return out


def _compute_cache_key(
    rendered_html: str,
    width: int,
    height: int,
    fps: int,
    dur: float,
    three: bool,
    fmt: str,
    draft: bool,
    snaps: list[float] | None,
    tpl_parent: Path,
) -> str:
    h = hashlib.sha256()
    h.update("anim-cache-v2\n".encode("utf-8"))
    h.update(
        json.dumps(
            {
                "w": width,
                "h": height,
                "fps": fps,
                "dur": round(dur, 4),
                "three": three,
                "fmt": fmt,
                "draft": draft,
                "snaps": [round(s, 4) for s in snaps] if snaps else None,
            },
            sort_keys=True,
        ).encode("utf-8")
    )
    h.update(rendered_html.encode("utf-8"))
    # Include sibling local JS/JSON/CSS helpers if the skill has any (e.g. kit.js or data files)
    for ext in ("*.js", "*.mjs", "*.json", "*.css"):
        for p in sorted(tpl_parent.glob(ext)):
            if p.is_file() and p.stat().st_size <= 2 * 1024 * 1024:
                h.update(p.name.encode("utf-8"))
                h.update(p.read_bytes())
    return h.hexdigest()[:24]


def build(
    template_path: Path,
    defaults: dict[str, Any],
    duration: float | Callable[[dict[str, Any]], float] = 4.0,
    three: bool = False,
    check: Callable[[dict[str, Any]], None] | None = None,
    argv: list[str] | None = None,
) -> Path:
    parser = argparse.ArgumentParser(
        description="Render a skill animation spec into an MP4 video or PNG snapshots (with parallel CPU rendering & caching)."
    )
    parser.add_argument(
        "spec",
        nargs="?",
        help="Path to spec.json (or omit with --default to use the built-in scene defaults)",
    )
    parser.add_argument(
        "--default",
        action="store_true",
        help="Use the skill's built-in DEFAULTS instead of a spec.json file",
    )
    parser.add_argument(
        "--snap",
        type=str,
        default=None,
        help="Comma-separated timestamps in seconds to render PNG snapshots (e.g. 1.0,2.5,3.8)",
    )
    parser.add_argument(
        "--fps",
        type=int,
        default=None,
        help="Frames per second (default: from template or 30)",
    )
    parser.add_argument(
        "--workers",
        type=str,
        default="auto",
        help="Parallel CPU Chromium workers for MP4 rendering (default: auto)",
    )
    parser.add_argument(
        "--format",
        choices=["png", "jpeg"],
        default="png",
        help="Frame capture format for MP4 encoding: png (lossless, default) or jpeg (faster CDP q94)",
    )
    parser.add_argument(
        "--draft",
        action="store_true",
        help="Fast iteration mode: 15 fps + veryfast JPEG capture",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass the content-addressed .render-cache/ and force a fresh render",
    )
    parser.add_argument(
        "--out",
        type=str,
        default=None,
        help="Output .mp4 file path (or snapshot directory when --snap is used)",
    )
    args = parser.parse_args(argv)

    if not args.spec and not args.default:
        parser.error("provide a <spec.json> path or pass --default")

    spec = copy.deepcopy(defaults)
    spec_path: Path | None = None
    if args.spec:
        spec_path = Path(args.spec).resolve()
        if not spec_path.is_file():
            sys.exit(f"spec file not found: {spec_path}")
        user_spec = json.loads(spec_path.read_text(encoding="utf-8"))
        if not isinstance(user_spec, dict):
            sys.exit("spec.json must contain a JSON object")
        spec.update(user_spec)

    if check is not None:
        check(spec)

    tpl = Path(template_path).resolve()
    if spec.get("template"):
        custom = Path(spec["template"])
        if not custom.is_absolute() and spec_path is not None:
            custom = (spec_path.parent / custom).resolve()
        if not custom.is_file():
            sys.exit(f"custom template not found: {custom}")
        tpl = custom

    dur = float(duration(spec) if callable(duration) else duration)
    raw_html = tpl.read_text(encoding="utf-8")
    width, height, default_fps = _parse_dimensions(raw_html)
    fps = args.fps or (min(default_fps, 15) if args.draft else default_fps)
    capture_format = "jpeg" if args.draft else args.format

    rendered_html = raw_html.replace("__DURATION__", f"{dur:.4f}").replace(
        "__SPEC__", json.dumps(spec, ensure_ascii=False)
    )

    _ensure_kit_ready(three=three)

    snaps = None
    if args.snap:
        try:
            snaps = [float(x.strip()) for x in args.snap.split(",") if x.strip()]
        except ValueError:
            sys.exit(f"invalid --snap timestamps: {args.snap}")
        if not snaps:
            sys.exit("--snap requires at least one timestamp in seconds")

    if spec_path is not None:
        base_dir = spec_path.parent
        stem = spec_path.stem
    else:
        base_dir = Path.cwd()
        stem = Path(template_path).resolve().parent.name

    if snaps is not None:
        snap_dir = Path(args.out).resolve() if args.out else (base_dir / f"{stem}_snaps")
        out_video = None
        result_path = snap_dir
    else:
        snap_dir = None
        out_video = Path(args.out).resolve() if args.out else (base_dir / f"{stem}.mp4")
        result_path = out_video

    use_cache = (not args.no_cache) and (os.environ.get("ANIM_NO_CACHE") != "1")
    cache_key = _compute_cache_key(
        rendered_html, width, height, fps, dur, three, capture_format, args.draft, snaps, tpl.parent
    )

    if use_cache:
        if out_video is not None:
            cached_mp4 = DEFAULT_CACHE_DIR / f"{cache_key}.mp4"
            if cached_mp4.is_file() and cached_mp4.stat().st_size > 1024:
                out_video.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cached_mp4, out_video)
                print(f"cache hit ({cache_key[:8]}) -> {out_video}")
                return out_video
        elif snap_dir is not None:
            cached_snaps = DEFAULT_CACHE_DIR / f"{cache_key}_snaps"
            expected_pngs = [f"snap_{t:.2f}".replace(".", "_") + ".png" for t in snaps]
            if cached_snaps.is_dir() and all((cached_snaps / name).is_file() for name in expected_pngs):
                snap_dir.mkdir(parents=True, exist_ok=True)
                for p in cached_snaps.glob("*.png"):
                    shutil.copy2(p, snap_dir / p.name)
                print(f"cache hit ({cache_key[:8]}) -> {snap_dir} ({len(expected_pngs)} snap(s))")
                return snap_dir

    extra_roots = [str(tpl.parent)]
    if spec_path is not None and str(spec_path.parent) not in extra_roots:
        extra_roots.append(str(spec_path.parent))

    workers_val: str | int = "auto" if args.workers == "auto" else max(1, int(args.workers))

    with tempfile.TemporaryDirectory(prefix="anim_build_") as tmp:
        tmp_dir = Path(tmp)
        html_file = tmp_dir / "index.html"
        html_file.write_text(rendered_html, encoding="utf-8")

        cfg = {
            "htmlPath": str(html_file),
            "extraRoots": extra_roots,
            "width": width,
            "height": height,
            "fps": fps,
            "duration": dur,
            "three": three,
            "workers": workers_val,
            "format": capture_format,
            "draft": args.draft,
            "snaps": snaps,
            "snapDir": str(snap_dir) if snap_dir else None,
            "outVideo": str(out_video) if out_video else None,
        }
        cfg_file = tmp_dir / "config.json"
        cfg_file.write_text(json.dumps(cfg), encoding="utf-8")

        env = os.environ.copy()
        node_path = str(KIT_DIR / "node_modules")
        env["NODE_PATH"] = f"{node_path}{os.pathsep}{env['NODE_PATH']}" if env.get("NODE_PATH") else node_path

        cmd = ["node", str(KIT_DIR / "render.mjs"), str(cfg_file)]
        proc = subprocess.run(cmd, env=env)
        if proc.returncode != 0:
            sys.exit(proc.returncode)

    if snap_dir is not None:
        sheet = _make_contact_sheet(snap_dir)
        if sheet:
            print(f"contact sheet -> {sheet}")

    if use_cache:
        try:
            DEFAULT_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            if out_video is not None and out_video.is_file():
                shutil.copy2(out_video, DEFAULT_CACHE_DIR / f"{cache_key}.mp4")
            elif snap_dir is not None and snap_dir.is_dir():
                cached_snaps = DEFAULT_CACHE_DIR / f"{cache_key}_snaps"
                cached_snaps.mkdir(parents=True, exist_ok=True)
                for p in snap_dir.glob("*.png"):
                    shutil.copy2(p, cached_snaps / p.name)
        except OSError:
            pass

    return result_path
