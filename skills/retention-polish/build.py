#!/usr/bin/env python3
"""/retention-polish: spec.json -> creator retention motion-graphics reel (1080x1920, ~9.2 s).

    python3 build.py --default [--snap 1.0,2.1,3.7,5.8,8.0]
    python3 build.py <spec.json> [--out retention.mp4]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "kit"))
import anim  # noqa: E402

DEFAULTS = {
    "hook": "Stop k*lling your views",
    "low_views": 479,
    "high_views": 1127928,
    "video_length": "0:54",
    "steps": ["1. Risers", "2. Impacts", "3. Keyframes"],
    "viral_cards": ["704K", "20.7M", "33.1M"],
    "keyframe_scale": 135,
    "keyframe_x": -215,
    "keyframe_y": -461,
    "clip_name": "Linked_Comp_02.mov",
    "studio_glow": True,
    "hold": 0.0,
}


def check(spec):
    if not isinstance(spec.get("steps"), list) or len(spec["steps"]) < 3:
        sys.exit('spec: "steps" must be a list of 3 titles (e.g. ["1. Risers", "2. Impacts", "3. Keyframes"])')
    if not isinstance(spec.get("viral_cards"), list) or len(spec["viral_cards"]) < 3:
        sys.exit('spec: "viral_cards" must be a list of 3 view badges (e.g. ["704K", "20.7M", "33.1M"])')
    if float(spec.get("keyframe_scale", 135)) < 100:
        sys.exit('spec: "keyframe_scale" must be >= 100')


if __name__ == "__main__":
    anim.build(
        HERE / "template.html",
        DEFAULTS,
        duration=lambda s: 9.2 + max(0.0, float(s.get("hold", 0.0))),
        check=check,
    )
