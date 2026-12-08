#!/usr/bin/env python3
"""Self-verification suite for manim-video-skill (v2.0).

Checks:
1. SKILL.md frontmatter fields (name, description, version, license)
2. All relative file links referenced in SKILL.md and README.md exist
3. Zero Hermes-specific leftovers and zero banned broken Manim CE/GL patterns
4. Python syntax/AST validity of all .py files and bash -n check of all .sh files
5. Optional (--render): runs Manim CE smoke render + ffmpeg contact-sheet QA + API checks

Usage:
    python3 tests/verify_skill.py
    python3 tests/verify_skill.py --render
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Patterns that must NEVER appear as recommended/runnable code in docs
BANNED_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Hermes write_file tool directive", re.compile(r"`write_file`\s+`(concat|audio_concat)\.txt`")),
    ("Hermes branding string", re.compile(r'["\']HERMES["\']')),
    ("Broken DecimalNumber font= kwarg", re.compile(r"\bDecimalNumber\([^)]*font\s*=")),
    ("Broken Sector(outer_radius=)", re.compile(r"\bSector\([^)]*outer_radius\s*=")),
    ("Broken not_quite_there(0.7) positional float", re.compile(r"\bnot_quite_there\(\s*0\.\d+\s*\)")),
    ("Broken always_redraw multi-arg call", re.compile(r"\balways_redraw\(\s*Brace\s*,")),
    ("ManimGL matched_keys in TransformMatchingTex", re.compile(r"\bTransformMatchingTex\([^)]*matched_keys\s*=")),
    ("Invalid [renderer] section in manim.cfg", re.compile(r"^\[renderer\]$", re.MULTILINE)),
    ("Invalid [tex] section in manim.cfg", re.compile(r"^\[tex\]$", re.MULTILINE)),
    ("Broken Rotating(..., rate=)", re.compile(r"\bRotating\([^)]*rate\s*=")),
    ("Broken Rotating(..., radians=)", re.compile(r"\bRotating\([^)]*radians\s*=")),
]


def check_frontmatter(skill_md: Path, errors: list[str]) -> None:
    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not m:
        errors.append("SKILL.md is missing valid YAML frontmatter.")
        return
    fm = m.group(1)
    for key in ("name:", "description:", "version:", "license:"):
        if key not in fm:
            errors.append(f"SKILL.md frontmatter missing required key: {key}")


def check_referenced_paths(doc_path: Path, errors: list[str]) -> None:
    text = doc_path.read_text(encoding="utf-8")
    # Match backticked relative repo paths like `references/foo.md`, `scripts/setup.sh`, `lib/manim_kit.py`
    pattern = re.compile(r"`((?:references|scripts|lib|examples|tests)/[A-Za-z0-9_.-]+)`")
    for rel in sorted(set(pattern.findall(text))):
        if not (REPO_ROOT / rel).exists():
            errors.append(f"{doc_path.name} references missing path: {rel}")


def check_banned_patterns(errors: list[str]) -> None:
    md_files = [REPO_ROOT / "SKILL.md", *sorted((REPO_ROOT / "references").glob("*.md"))]
    for path in md_files:
        text = path.read_text(encoding="utf-8")
        # Strip explicit anti-pattern warning lines ("WRONG:", "BAD:", "NEVER", "Do NOT", error tables)
        filtered_lines = []
        for line in text.splitlines():
            upper = line.upper()
            if any(marker in upper for marker in ("WRONG", "BAD", "NEVER", "DO NOT", "NOT ", "ERROR", "FAIL", "TYPEERROR", "OLD ")):
                continue
            filtered_lines.append(line)
        filtered = "\n".join(filtered_lines)
        for label, rx in BANNED_PATTERNS:
            if rx.search(filtered):
                errors.append(f"{path.relative_to(REPO_ROOT)}: matched banned pattern [{label}]")


def check_code_syntax(errors: list[str]) -> None:
    for py_file in sorted(REPO_ROOT.rglob("*.py")):
        if "media" in py_file.parts or ".venv" in py_file.parts:
            continue
        try:
            ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        except SyntaxError as exc:
            errors.append(f"Python syntax error in {py_file.relative_to(REPO_ROOT)}: {exc}")

    for sh_file in sorted((REPO_ROOT / "scripts").glob("*.sh")):
        proc = subprocess.run(["bash", "-n", str(sh_file)], capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append(f"Shell syntax error in {sh_file.relative_to(REPO_ROOT)}: {proc.stderr.strip()}")


def run_render_smoke(errors: list[str]) -> None:
    run_manim = REPO_ROOT / "scripts" / "run_manim.sh"
    smoke_py = REPO_ROOT / "examples" / "smoke_korean_math.py"
    qa_py = REPO_ROOT / "scripts" / "qa_frames.py"

    with tempfile.TemporaryDirectory(prefix="manim_skill_smoke_") as tmp:
        tmp_path = Path(tmp)
        media_dir = tmp_path / "media"
        qa_dir = tmp_path / "qa_out"

        # 1. Verify manim_kit + core CE v0.20–v0.22+ API assertions inside Manim's Python
        api_check = f"""
import sys
sys.path.insert(0, {str(REPO_ROOT)!r})
import manim
from manim import tempconfig, Text, VMobject, VGroup, Circle, Sector, Code, Rotating, Square, always_redraw, Brace, UP, not_quite_there, smooth, ChangeDecimalToValue, DecimalNumber
from lib.manim_kit import DEEP_NAVY, pick_korean_font, pick_mono_font, caption_card, info_card, korean_bullet_list, make_math_plane, clip_x_for_card, right_angle_marker, slope_triangle
with tempconfig({{"media_dir": {str(media_dir)!r}}}):
    assert issubclass(Text, VMobject), "Text must be VMobject"
    assert len(VGroup(Circle(), Text("테스트"))) == 2
    Sector(radius=2)
    Code(code_string="x = 1", language="python", paragraph_config={{"font_size": 20}})
    Rotating(Square(), angle=3.14, run_time=2)
    always_redraw(lambda: Brace(Square(), UP))
    assert 0.0 <= not_quite_there(smooth, 0.7)(0.5) <= 1.0
    ChangeDecimalToValue(DecimalNumber(0), 10)
    kfont = pick_korean_font()
    assert kfont, "Korean font should resolve"
    card = info_card("제목", ["줄1", "줄2"], font=kfont)
    plane = make_math_plane()
    assert clip_x_for_card(plane, card) < 10
    shapes, labels = slope_triangle(plane, (0, 0), 2, 1, name="1배", h_label="가로 2", v_label="세로 1", font=kfont)
    assert len(shapes) == 5 and len(labels) == 3
print("API_CHECK_OK manim=" + manim.__version__ + " kfont=" + kfont)
"""
        proc_api = subprocess.run(
            ["bash", str(run_manim), "--python-exec", "-c", api_check],
            capture_output=True,
            text=True,
        )
        if proc_api.returncode != 0:
            errors.append(f"Manim API check failed:\n{proc_api.stdout}\n{proc_api.stderr}")
            return
        print("  [PASS]", proc_api.stdout.strip().splitlines()[-1])

        # 2. Render smoke scene at -ql
        proc_render = subprocess.run(
            [
                "bash", str(run_manim),
                "-ql",
                "--media_dir", str(media_dir),
                str(smoke_py),
                "KoreanSlopeSmokeScene",
            ],
            capture_output=True,
            text=True,
        )
        if proc_render.returncode != 0:
            errors.append(f"Smoke render failed:\n{proc_render.stdout[-1200:]}\n{proc_render.stderr[-1200:]}")
            return

        mp4s = list(media_dir.rglob("KoreanSlopeSmokeScene.mp4"))
        if not mp4s or mp4s[0].stat().st_size < 10_000:
            errors.append(f"Expected non-empty rendered MP4 under {media_dir}, found: {mp4s}")
            return
        mp4 = mp4s[0]
        print(f"  [PASS] Rendered {mp4.name} ({mp4.stat().st_size // 1024} KB)")

        # 3. Run ffmpeg QA contact sheet script
        proc_qa = subprocess.run(
            [sys.executable, str(qa_py), str(mp4), "--out", str(qa_dir), "--interval", "2.0", "--cols", "4"],
            capture_output=True,
            text=True,
        )
        if proc_qa.returncode != 0:
            errors.append(f"qa_frames.py failed:\n{proc_qa.stdout}\n{proc_qa.stderr}")
            return

        sheet = qa_dir / "contact_sheet.jpg"
        summary_file = qa_dir / "qa_summary.json"
        if not sheet.is_file() or sheet.stat().st_size < 5_000:
            errors.append("Contact sheet image missing or unexpectedly small.")
            return
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
        if summary.get("frame_count", 0) < 3 or summary.get("duration_sec", 0) < 5.0:
            errors.append(f"Unexpected QA summary metrics: {summary}")
            return
        print(f"  [PASS] {proc_qa.stdout.strip()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify manim-video-skill integrity and optional live Manim render.")
    parser.add_argument("--render", action="store_true", help="Also execute live Manim CE API + smoke render + QA check")
    args = parser.parse_args()

    errors: list[str] = []
    print("Running static checks on manim-video-skill...")
    check_frontmatter(REPO_ROOT / "SKILL.md", errors)
    check_referenced_paths(REPO_ROOT / "SKILL.md", errors)
    check_referenced_paths(REPO_ROOT / "README.md", errors)
    check_banned_patterns(errors)
    check_code_syntax(errors)

    ref_count = len(list((REPO_ROOT / "references").glob("*.md")))
    if ref_count < 16:
        errors.append(f"Expected 16 reference files, found {ref_count}.")

    if not errors:
        print(f"  [PASS] Static checks passed (references={ref_count}, zero broken patterns, valid Python & shell).")

    if args.render and not errors:
        print("Running live Manim CE smoke render + ffmpeg QA...")
        run_render_smoke(errors)

    if errors:
        print("\nVERIFICATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("\nALL CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
