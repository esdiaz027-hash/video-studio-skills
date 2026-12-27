#!/usr/bin/env python3
"""End-to-end 7-stage verification suite for all 26 video-studio-skills.

Checks:
1. Skill metadata (SKILL.md YAML frontmatter, name match, description) for all 26 skills
2. Python, JS/MJS & Bash syntax across all scripts, engines, and kit renderers
3. Live Playwright snapshots for all 14 build.py skills + anim.py cache-hit verification
4. Parallel CPU full MP4 rendering (2D GSAP + 3D Three.js), retention-polish polish.py,
   and cpu-render (./render) cold parallel + cached instant-hit verification
5. Open-source audio/voice AI suite (voice-studio, dialogue-studio, sfx-foley synth,
   music-score synth + beats.json, audio-master mix + -14 LUFS QA)
6. Live Playwright stills for stick-figure and zach-d-films engines + captions.py
7. Structural checks for zach-3d-films, cartoon-3d-short, upgrade, cpu-render, and video-studio
"""
from __future__ import annotations

import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SKILLS_DIR = REPO / "skills"
KIT_DIR = REPO / "kit"

EXPECTED_SKILLS = [
    "anthropic",
    "audio-master",
    "breakdown",
    "cartoon-3d-short",
    "cpu-render",
    "dan-koe",
    "dialogue-studio",
    "graph",
    "kurzgesagt",
    "low-poly",
    "map-route",
    "minecraft",
    "minimalistic-graphics",
    "music-score",
    "ps2",
    "retention-polish",
    "roblox",
    "sfx-foley",
    "sims",
    "stick-figure",
    "upgrade",
    "video-studio",
    "voice-studio",
    "vox",
    "zach-3d-films",
    "zach-d-films",
]

# Build-driven skills + sample spec overrides & snapshot timestamps
BUILD_SKILLS: dict[str, tuple[dict, str]] = {
    "anthropic": ({}, "0.3,2.6,3.5"),
    "breakdown": ({}, "1.0,3.8"),
    "dan-koe": ({}, "2.6"),
    "graph": ({"label": "Subscribers", "values": [0, 8, 22, 49, 100], "suffix": "K"}, "1.5,3.5"),
    "kurzgesagt": ({}, "2.7"),
    "low-poly": ({}, "3.0"),
    "map-route": ({"destination": "Central Station", "minutes": 18, "distance": 6.4}, "1.0,3.6"),
    "minecraft": ({}, "2.9"),
    "minimalistic-graphics": ({}, "2.2,3.5"),
    "ps2": ({}, "1.7,3.4"),
    "retention-polish": ({}, "1.0,2.1,3.7,5.8,8.1"),
    "roblox": ({}, "2.6"),
    "sims": ({}, "2.6"),
    "vox": ({}, "2.6"),
}


def fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    sys.exit(1)


def check_non_blank_image(png_path: Path) -> tuple[int, int, int]:
    if not png_path.is_file() or png_path.stat().st_size < 1000:
        fail(f"Rendered image missing or too small: {png_path}")
    im = Image.open(png_path).convert("RGB")
    extrema = im.getextrema()
    spread = max(hi - lo for lo, hi in extrema)
    if spread < 10:
        fail(f"Rendered image appears blank/uniform (spread={spread}): {png_path}")
    return im.width, im.height, spread


def run_cmd(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr, file=sys.stderr)
        fail(f"Command failed ({proc.returncode}): {' '.join(cmd)}")
    return proc


def verify_metadata() -> None:
    print("==> [1/7] Verifying SKILL.md metadata for all 26 skills...")
    found = sorted(p.name for p in SKILLS_DIR.iterdir() if p.is_dir())
    if found != sorted(EXPECTED_SKILLS):
        fail(f"Skill list mismatch. Expected {sorted(EXPECTED_SKILLS)}, got {found}")

    for name in EXPECTED_SKILLS:
        skill_md = SKILLS_DIR / name / "SKILL.md"
        if not skill_md.is_file():
            fail(f"Missing SKILL.md in {name}")
        txt = skill_md.read_text(encoding="utf-8")
        m = re.match(r"^---\n(.*?)\n---\n", txt, re.S)
        if not m:
            fail(f"Missing YAML frontmatter in {skill_md}")
        fm = m.group(1)
        nm = re.search(r"^name:\s*(.+)$", fm, re.M)
        dm = re.search(r"^description:\s*(.+)$", fm, re.M)
        if not nm or nm.group(1).strip() != name:
            fail(f"Frontmatter name mismatch in {skill_md}")
        if not dm or len(dm.group(1).strip()) < 20:
            fail(f"Missing/short description in {skill_md}")

    vs_text = (SKILLS_DIR / "video-studio" / "SKILL.md").read_text(encoding="utf-8")
    for name in EXPECTED_SKILLS:
        if name != "video-studio" and name not in vs_text:
            fail(f"video-studio/SKILL.md does not reference sub-skill '{name}'")
    print(f"    OK: All {len(EXPECTED_SKILLS)} skills have valid SKILL.md frontmatter.")


def verify_syntax() -> None:
    print("==> [2/7] Checking Python, JavaScript, and Shell syntax across repo...")
    py_files = list(KIT_DIR.glob("*.py")) + list(SKILLS_DIR.rglob("*.py"))
    for pf in py_files:
        py_compile.compile(str(pf), doraise=True)

    js_files = list(KIT_DIR.glob("*.mjs")) + [
        p for p in SKILLS_DIR.rglob("*")
        if p.suffix in {".js", ".mjs"} and "node_modules" not in p.parts
    ]
    for jf in js_files:
        run_cmd(["node", "--check", str(jf)], cwd=REPO)

    sh_files = [
        KIT_DIR / "setup.sh",
        REPO / "install.sh",
        REPO / "render",
        SKILLS_DIR / "stick-figure/engine/make.sh",
    ]
    for sh in sh_files:
        run_cmd(["bash", "-n", str(sh)], cwd=REPO)
    print(f"    OK: {len(py_files)} Python, {len(js_files)} JS/MJS, and {len(sh_files)} shell scripts passed syntax checks.")


def verify_build_skills(out_root: Path) -> None:
    print("==> [3/7] Rendering live Playwright snapshots for all 14 build.py skills + verifying anim.py cache...")
    for skill, (spec_data, snap_times) in BUILD_SKILLS.items():
        work = out_root / skill
        work.mkdir(parents=True, exist_ok=True)
        spec_file = work / "spec.json"
        spec_file.write_text(json.dumps(spec_data, indent=2), encoding="utf-8")
        snap_dir = work / "snaps"
        run_cmd(
            [
                sys.executable,
                str(SKILLS_DIR / skill / "build.py"),
                str(spec_file),
                "--snap",
                snap_times,
                "--no-cache",
                "--out",
                str(snap_dir),
            ],
            cwd=work,
        )
        pngs = sorted(snap_dir.glob("snap_*.png"))
        expected_n = len(snap_times.split(","))
        if len(pngs) != expected_n:
            fail(f"{skill}: expected {expected_n} PNGs, got {len(pngs)}")
        dims = [check_non_blank_image(p) for p in pngs]
        print(f"    OK: {skill:22s} rendered {len(pngs)} snap(s) ({dims[0][0]}x{dims[0][1]}, spread={dims[0][2]})")

    # Verify anim.py content-addressed snapshot cache hit
    cwork = out_root / "anim_cache_test"
    cwork.mkdir(parents=True, exist_ok=True)
    cspec = cwork / "spec.json"
    cspec.write_text(json.dumps({"depth": 6}), encoding="utf-8")
    run_cmd([sys.executable, str(SKILLS_DIR / "dan-koe/build.py"), str(cspec), "--snap", "2.0", "--out", str(cwork / "run1")], cwd=cwork)
    hit = run_cmd([sys.executable, str(SKILLS_DIR / "dan-koe/build.py"), str(cspec), "--snap", "2.0", "--out", str(cwork / "run2")], cwd=cwork)
    if "cache hit" not in hit.stdout:
        fail(f"anim.py snapshot cache hit expected, got: {hit.stdout}")
    print("    OK: kit/anim.py content-addressed cache hit verified.")


def verify_full_videos(out_root: Path) -> None:
    print("==> [4/7] Verifying parallel CPU MP4 renders (2D + 3D), retention-polish, and cpu-render cache...")
    rendered: dict[str, Path] = {}
    for skill, spec_data in [
        ("dan-koe", {"depth": 6}),
        ("minecraft", {}),
    ]:
        work = out_root / f"video_{skill}"
        work.mkdir(parents=True, exist_ok=True)
        spec_file = work / "spec.json"
        spec_file.write_text(json.dumps(spec_data), encoding="utf-8")
        mp4 = work / f"{skill}.mp4"
        run_cmd(
            [
                sys.executable,
                str(SKILLS_DIR / skill / "build.py"),
                str(spec_file),
                "--fps",
                "10",
                "--workers",
                "auto",
                "--no-cache",
                "--out",
                str(mp4),
            ],
            cwd=work,
        )
        probe = run_cmd(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=codec_name,width,height,nb_frames",
                "-of",
                "json",
                str(mp4),
            ],
            cwd=work,
        )
        info = json.loads(probe.stdout)["streams"][0]
        if info["codec_name"] != "h264" or info["width"] != 1080 or info["height"] != 1920:
            fail(f"{skill} video stream unexpected: {info}")
        print(f"    OK: {skill}.mp4 parallel CPU verified ({info['codec_name']} {info['width']}x{info['height']}, {mp4.stat().st_size // 1024} KB)")
        rendered[skill] = mp4

    # Verify retention-polish/polish.py (Risers + Impacts + Keyframes)
    rp_work = out_root / "video_retention_polish"
    rp_work.mkdir(parents=True, exist_ok=True)
    polished_mp4 = rp_work / "dan_koe_polished.mp4"
    run_cmd(
        [
            sys.executable,
            str(SKILLS_DIR / "retention-polish" / "polish.py"),
            str(rendered["dan-koe"]),
            "--preset",
            "viral",
            "--out",
            str(polished_mp4),
        ],
        cwd=rp_work,
    )
    probe_rp = run_cmd(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(polished_mp4)],
        cwd=rp_work,
    )
    streams = json.loads(probe_rp.stdout)["streams"]
    v_s = next((s for s in streams if s["codec_type"] == "video"), None)
    a_s = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not v_s or v_s["codec_name"] != "h264" or v_s["width"] != 1080 or v_s["height"] != 1920:
        fail(f"retention-polish video stream unexpected: {v_s}")
    if not a_s or a_s["codec_name"] != "aac" or int(a_s["channels"]) != 2:
        fail(f"retention-polish audio stream unexpected: {a_s}")
    print(
        f"    OK: retention-polish polish.py verified "
        f"({v_s['codec_name']} {v_s['width']}x{v_s['height']} + {a_s['codec_name']} {a_s['channels']}ch, "
        f"{polished_mp4.stat().st_size // 1024} KB)"
    )

    # Verify cpu-render (./render) cold parallel render + instant cache hit
    cr_work = out_root / "cpu_render_test"
    cr_work.mkdir(parents=True, exist_ok=True)
    cache_dir = cr_work / "cache"
    tpl = SKILLS_DIR / "cpu-render/templates/hyperframes-starter/index.html"
    cold_mp4 = cr_work / "cold.mp4"
    cold_proc = run_cmd(
        [str(REPO / "render"), str(tpl), "--fps", "10", "--duration", "3", "--cache-dir", str(cache_dir), "--out", str(cold_mp4)],
        cwd=REPO,
    )
    cold_meta = json.loads(cold_proc.stdout)
    if not cold_meta.get("ok") or cold_meta.get("cached") is not False:
        fail(f"cpu-render cold render unexpected metadata: {cold_meta}")

    warm_mp4 = cr_work / "warm.mp4"
    warm_proc = run_cmd(
        [str(REPO / "render"), str(tpl), "--fps", "10", "--duration", "3", "--cache-dir", str(cache_dir), "--out", str(warm_mp4)],
        cwd=REPO,
    )
    warm_meta = json.loads(warm_proc.stdout)
    if not warm_meta.get("ok") or warm_meta.get("cached") is not True:
        fail(f"cpu-render cache hit expected, got: {warm_meta}")
    print(
        f"    OK: cpu-render parallel ({cold_meta['workers']}w, {cold_meta['totalMs']}ms cold -> "
        f"{warm_meta['totalMs']}ms cache hit, {cold_meta['dedupedFrames']} deduped frames)"
    )


def verify_audio_suite(out_root: Path) -> None:
    print("==> [5/7] Verifying open-source audio/voice AI suite (voice, dialogue, sfx, music, audio-master)...")
    awork = out_root / "audio_suite"
    awork.mkdir(parents=True, exist_ok=True)

    # voice-studio & dialogue-studio metadata/dry-run checks
    vs_out = run_cmd([sys.executable, str(SKILLS_DIR / "voice-studio/generate.py"), "--list-engines"], cwd=awork)
    if "pocket" not in json.loads(vs_out.stdout):
        fail("voice-studio --list-engines missing pocket")

    ds_out = run_cmd([sys.executable, str(SKILLS_DIR / "dialogue-studio/dialogue.py"), "--list-engines"], cwd=awork)
    if "dia2" not in json.loads(ds_out.stdout):
        fail("dialogue-studio --list-engines missing dia2")

    # sfx-foley CPU synth
    cues_path = awork / "cues.json"
    cues_path.write_text(json.dumps([
        {"time": 0.1, "preset": "riser", "duration": 0.8, "gain": 0.6},
        {"time": 0.9, "preset": "impact", "duration": 0.7, "gain": 0.9},
    ]), encoding="utf-8")
    sfx_wav = awork / "sfx.wav"
    run_cmd([sys.executable, str(SKILLS_DIR / "sfx-foley/foley.py"), "spot", str(cues_path), "--engine", "synth", "--duration", "2.0", "--out", str(sfx_wav)], cwd=awork)

    # music-score CPU synth + beats.json
    music_wav = awork / "music.wav"
    run_cmd([sys.executable, str(SKILLS_DIR / "music-score/compose.py"), "generate", "--style", "vox", "--engine", "synth", "--duration", "2.0", "--out", str(music_wav)], cwd=awork)
    if not (awork / "beats.json").is_file():
        fail("music-score did not emit beats.json")

    # audio-master mix (-14 LUFS) + qa
    mix_wav = awork / "mix.wav"
    run_cmd([sys.executable, str(SKILLS_DIR / "audio-master/master.py"), "mix", "--music", str(music_wav), "--sfx", str(sfx_wav), "--out", str(mix_wav)], cwd=awork)
    qa_proc = run_cmd([sys.executable, str(SKILLS_DIR / "audio-master/master.py"), "qa", str(mix_wav)], cwd=awork)
    qa_info = json.loads(qa_proc.stdout)
    if not qa_info.get("audio_streams") or qa_info.get("integrated_lufs") is None:
        fail(f"audio-master qa failed: {qa_info}")
    print(f"    OK: audio suite verified (voice/dialogue/sfx/music/master -> {qa_info['integrated_lufs']} LUFS, {qa_info['duration_sec']}s)")


def verify_story_engines(out_root: Path) -> None:
    print("==> [6/7] Verifying stick-figure and zach-d-films live Playwright engines...")
    env = os.environ.copy()
    env["NODE_PATH"] = str(KIT_DIR / "node_modules")
    env["GL"] = "swiftshader"

    sf_work = out_root / "stick_figure_test"
    shutil.copytree(SKILLS_DIR / "stick-figure/engine/template", sf_work)
    run_cmd(["node", str(SKILLS_DIR / "stick-figure/engine/tools/render.js"), "stills", "1.5,5.0"], cwd=sf_work, env=env)
    sf_stills = sorted((sf_work / "stills").glob("*.jpg"))
    if len(sf_stills) != 2:
        fail(f"stick-figure expected 2 stills, got {len(sf_stills)}")
    w, h, sp = check_non_blank_image(sf_stills[0])
    print(f"    OK: stick-figure rendered {len(sf_stills)} stills ({w}x{h}, spread={sp})")

    zd_work = out_root / "zach_d_films_test"
    shutil.copytree(SKILLS_DIR / "zach-d-films/engine", zd_work)
    os.symlink(KIT_DIR / "node_modules", zd_work / "node_modules")
    run_cmd(["node", str(zd_work / "render.mjs"), "stills", "1.5,6.8", str(zd_work / "stills")], cwd=zd_work, env=env)
    zd_stills = sorted((zd_work / "stills").glob("*.png"))
    if len(zd_stills) != 2:
        fail(f"zach-d-films expected 2 stills, got {len(zd_stills)}")
    w, h, sp = check_non_blank_image(zd_stills[0])
    print(f"    OK: zach-d-films rendered {len(zd_stills)} stills ({w}x{h}, spread={sp})")

    sample_words = zd_work / "sample.words.json"
    sample_words.write_text(
        json.dumps([{"w": "Could", "s": 0.0, "e": 0.3}, {"w": "armor", "s": 0.3, "e": 0.7}, {"w": "stop", "s": 0.7, "e": 1.0}, {"w": "it?", "s": 1.0, "e": 1.3}]),
        encoding="utf-8",
    )
    cap = run_cmd([sys.executable, str(zd_work / "captions.py"), str(sample_words)], cwd=zd_work)
    if "export const CAPTIONS" not in cap.stdout or "export const DURATION" not in cap.stdout:
        fail(f"zach-d-films captions.py unexpected output: {cap.stdout}")
    print("    OK: zach-d-films captions.py generated valid CAPTIONS & DURATION.")


def verify_remaining_skills() -> None:
    print("==> [7/7] Verifying zach-3d-films, cartoon-3d-short, upgrade, cpu-render, and video-studio...")
    resolved = (SKILLS_DIR / "zach-3d-films" / ".." / "zach-d-films" / "SKILL.md").resolve()
    if not resolved.is_file():
        fail("zach-3d-films sibling link to zach-d-films/SKILL.md failed")

    c3d = SKILLS_DIR / "cartoon-3d-short"
    for rel in [
        "references/STYLE_BIBLE.md",
        "templates/bridge/Bridge.tsx",
        "templates/bridge/story.ts",
        "templates/audio/mix.py",
        "templates/scripts/bridge-stills.mjs",
    ]:
        if not (c3d / rel).is_file():
            fail(f"cartoon-3d-short missing {rel}")
    frames = list((c3d / "references/frames").glob("*.jpg"))
    if len(frames) < 30:
        fail(f"cartoon-3d-short expected reference frames, found {len(frames)}")

    up_txt = (SKILLS_DIR / "upgrade/SKILL.md").read_text(encoding="utf-8")
    for n in range(1, 11):
        if f"{n:02d} / 10" not in up_txt:
            fail(f"upgrade/SKILL.md missing pass {n:02d} / 10")

    hw_proc = run_cmd(["node", str(KIT_DIR / "detect.mjs")], cwd=REPO)
    hw_info = json.loads(hw_proc.stdout)
    if hw_info.get("cpus", 0) < 1 or hw_info.get("recommendedWorkers", 0) < 1:
        fail(f"kit/detect.mjs returned unexpected hardware info: {hw_info}")
    for rel in [
        "templates/hyperframes-starter/index.html",
        "templates/pixi-starter/index.html",
    ]:
        if not (SKILLS_DIR / "cpu-render" / rel).is_file():
            fail(f"cpu-render missing {rel}")

    print(
        f"    OK: zach-3d-films, cartoon-3d-short ({len(frames)} ref frames), upgrade (10 passes), "
        f"cpu-render ({hw_info['cpus']} CPUs -> {hw_info['recommendedWorkers']}w), and video-studio verified."
    )


def main() -> None:
    keep = "--keep" in sys.argv
    if keep:
        out_root = REPO / ".verify_out"
        shutil.rmtree(out_root, ignore_errors=True)
        out_root.mkdir(parents=True, exist_ok=True)
        try:
            verify_metadata()
            verify_syntax()
            verify_build_skills(out_root)
            verify_full_videos(out_root)
            verify_audio_suite(out_root)
            verify_story_engines(out_root)
            verify_remaining_skills()
        finally:
            print(f"Outputs kept in: {out_root}")
    else:
        with tempfile.TemporaryDirectory(prefix="video_studio_verify_") as tmp:
            out_root = Path(tmp)
            verify_metadata()
            verify_syntax()
            verify_build_skills(out_root)
            verify_full_videos(out_root)
            verify_audio_suite(out_root)
            verify_story_engines(out_root)
            verify_remaining_skills()
    print("\nALL 26 VIDEO STUDIO SKILLS PASSED VERIFICATION!")


if __name__ == "__main__":
    main()
