"""Shared build driver for HTML/GSAP/Three.js animation skills.

Called by each skill's build.py:
    anim.build(HERE / 'template.html', DEFAULTS, duration=lambda s: 4.4, three=True, check=check)

CLI usage:
    python3 build.py <spec.json> [--snap 1.0,2.5] [--fps 30] [--out output.mp4]
    python3 build.py --default   [--snap 1.0,2.5] [--fps 30] [--out output.mp4]
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

KIT_DIR = Path(__file__).resolve().parent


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


def build(
    template_path: Path,
    defaults: dict[str, Any],
    duration: float | Callable[[dict[str, Any]], float] = 4.0,
    three: bool = False,
    check: Callable[[dict[str, Any]], None] | None = None,
    argv: list[str] | None = None,
) -> Path:
    parser = argparse.ArgumentParser(
        description="Render a skill animation spec into an MP4 video or PNG snapshots."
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
    fps = args.fps or default_fps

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

    extra_roots = [str(tpl.parent)]
    if spec_path is not None and str(spec_path.parent) not in extra_roots:
        extra_roots.append(str(spec_path.parent))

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

    return result_path
