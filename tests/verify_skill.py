#!/usr/bin/env python3
"""Self-verification suite for manim-video-skill.

Stages
------
static (always; Python 3.9+, no manim):
  1. SKILL.md frontmatter, and one version across SKILL.md / lib/manim_kit.py / CHANGELOG.md
  2. Backticked repo paths in SKILL.md, README.md and references/*.md exist
  3. SKILL.md lists every references/*.md file, and nothing that is missing
  4. Banned broken-API patterns: code blocks are checked with comments stripped (no line
     is ever skipped); prose of SKILL.md and references/ is checked inside `inline code`, where
     a hit is allowed only in text that explicitly marks it as an anti-pattern
  5. Every ```python block parses, every ```bash block passes `bash -n`, snippet markers are valid
  6. LaTeX string lint: non-raw literals, and `{{` that will not open a group (CE >= 0.20.1)
  7. Python / shell syntax of the repo files, plus the unit tests in tests/test_static.py

live (--snippets; needs Manim through scripts/run_manim.sh, fails if it is unavailable):
  8. tests/test_kit.py — kit unit tests, MathTex splitting-rule regressions, Korean TeX, tex_doctor
  9. tests/doc_snippets.py — every ```python block in the docs executed against Manim

render (--render; implies --snippets):
 10. examples/smoke_korean_math.py render + ffmpeg contact-sheet QA
 11. examples/smoke_korean_tex.py render (Korean inside LaTeX; reported as SKIP without xelatex+kotex)
 12. examples/smoke_narration_sync.py render with a synthetic narration track (audio stream + .srt cues)

Usage:
    python3 tests/verify_skill.py              # static checks only (seconds; never starts Manim)
    python3 tests/verify_skill.py --static     # same as no argument
    python3 tests/verify_skill.py --snippets   # static + kit unit tests + every doc example executed
    python3 tests/verify_skill.py --render     # everything above + render smoke tests
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path
from typing import List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))

import doc_snippets  # noqa: E402  (pure-Python layer; does not import manim at module level)

# Patterns that must never appear as runnable/recommended code.
BANNED_PATTERNS: List[Tuple[str, "re.Pattern[str]"]] = [
    ("Hermes write_file tool directive", re.compile(r"`write_file`\s+`(concat|audio_concat)\.txt`")),
    ("Hermes branding string", re.compile(r'["\']HERMES["\']')),
    ("Broken DecimalNumber font= kwarg", re.compile(r"\bDecimalNumber\([^)]*font\s*=")),
    ("Broken Sector(outer_radius=)", re.compile(r"\bSector\([^)]*outer_radius\s*=")),
    ("Broken not_quite_there(0.7) positional float", re.compile(r"\bnot_quite_there\(\s*0\.\d+\s*\)")),
    ("Broken always_redraw multi-arg call", re.compile(r"\balways_redraw\(\s*Brace\s*,")),
    ("ManimGL matched_keys in TransformMatchingTex", re.compile(r"\bTransformMatchingTex\([^)]*matched_keys\s*=")),
    ("ManimGL t2c= on MathTex", re.compile(r"\bMathTex\([^)]*\bt2c\s*=")),
    ("get_parts_by_tex() (removed in Manim CE v0.20)", re.compile(r"\.get_parts_by_tex\(")),
    ("Invalid [renderer] section in manim.cfg", re.compile(r"^\[renderer\]$", re.MULTILINE)),
    ("Invalid [tex] section in manim.cfg", re.compile(r"^\[tex\]$", re.MULTILINE)),
    ("Broken Rotating(..., rate=)", re.compile(r"\bRotating\([^)]*rate\s*=")),
    ("Broken Rotating(..., radians=)", re.compile(r"\bRotating\([^)]*radians\s*=")),
    ("Collision-prone `lib.manim_kit` import (use `manim_kit`)", re.compile(r"\b(from|import)\s+lib\.manim_kit\b")),
]

# Prose may show a banned pattern inside `inline code` only where the text says, in so many
# words, that the code is wrong: an explicit marker in the same sentence line / table cell,
# or a table column whose header names it as the error or cause. Markers are matched as
# whole words or phrases on the original text (never as substrings like "NOTE" or "cannot").
ANTI_PATTERN_MARKERS = re.compile(
    r"\b(WRONG|BAD|NEVER|Never|never|NOT|Do not|do not|does not exist|do not exist|no longer|instead of|"
    r"removed|Old|Pre-v0\.\d+|ManimGL|ManimGL-only|Trap|unsplit|invalid)\b"
)
ANTI_PATTERN_COLUMNS = re.compile(r"(?i)\b(error|cause|wrong|symptom|log line)\b")

INLINE_CODE = re.compile(r"`([^`\n]+)`")
REPO_PATH = re.compile(r"`((?:references|scripts|lib|examples|tests)/[A-Za-z0-9_./-]+)`")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def md_files(root: Path) -> List[Path]:
    """Documents whose code blocks are checked (same list the doc-example runner executes)."""
    return [p for p in doc_snippets.doc_files(root) if p.is_file()]


def has_checked_prose(path: Path) -> bool:
    """Prose rules rely on English anti-pattern markers, so they cover the agent-facing
    documents (SKILL.md, references/). README.md is Korean, human-facing prose: its code
    blocks are checked like any other, its sentences are not."""
    return path.name != "README.md"


def strip_python_comments(code: str) -> str:
    """Python source with ``#`` comments removed (strings are left intact)."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        # Unparseable: fall back to the raw text so nothing is hidden from the checks.
        return code
    lines = code.splitlines(keepends=True)
    for tok in reversed([t for t in tokens if t.type == tokenize.COMMENT]):
        row, col = tok.start
        line = lines[row - 1]
        newline = "\n" if line.endswith("\n") else ""
        lines[row - 1] = line[:col].rstrip() + newline
    return "".join(lines)


def prose_lines(path: Path) -> List[Tuple[int, str]]:
    """(line number, text) for every line outside fenced code blocks."""
    out: List[Tuple[int, str]] = []
    fence: Optional[str] = None
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        m = doc_snippets.FENCE_OPEN.match(line)
        if fence is None:
            if m:
                fence = m.group(2)
                continue
            out.append((idx, line))
        elif re.match(r"^\s*" + re.escape(fence) + r"`*\s*$", line):
            fence = None
    return out


def split_table_row(line: str) -> List[str]:
    body = line.strip().replace("\\|", "\x00")
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|"):
        body = body[:-1]
    return [cell.replace("\x00", "\\|").strip() for cell in body.split("|")]


def prose_units(path: Path) -> List[Tuple[int, str]]:
    """Prose split into units an anti-pattern marker can vouch for.

    A unit is a whole line, except in Markdown tables: there each cell is its own unit,
    and cells under a header such as "Error Message" / "Cause" are dropped (that column
    exists to show the broken code).
    """
    units: List[Tuple[int, str]] = []
    header: Optional[List[str]] = None
    for lineno, line in prose_lines(path):
        if not line.lstrip().startswith("|"):
            header = None
            units.append((lineno, line))
            continue
        cells = split_table_row(line)
        if header is None:
            header = cells
            units.extend((lineno, cell) for cell in cells)
            continue
        for idx, cell in enumerate(cells):
            column = header[idx] if idx < len(header) else ""
            if not ANTI_PATTERN_COLUMNS.search(column):
                units.append((lineno, cell))
    return units


def frontmatter(skill_md: Path) -> Optional[str]:
    m = re.match(r"^---\n(.*?)\n---\n", skill_md.read_text(encoding="utf-8"), re.DOTALL)
    return m.group(1) if m else None


# ---------------------------------------------------------------------------
# Static checks
# ---------------------------------------------------------------------------


def check_frontmatter_and_version(root: Path, errors: List[str]) -> Optional[str]:
    fm = frontmatter(root / "SKILL.md")
    if fm is None:
        errors.append("SKILL.md is missing valid YAML frontmatter.")
        return None
    for key in ("name:", "description:", "version:", "license:"):
        if not re.search(rf"^{re.escape(key)}", fm, re.MULTILINE):
            errors.append(f"SKILL.md frontmatter missing required key: {key}")
    m = re.search(r"^version:\s*([^\s#]+)", fm, re.MULTILINE)
    if not m:
        return None
    version = m.group(1).strip("\"'")
    if not SEMVER.match(version):
        errors.append(f"SKILL.md version {version!r} is not MAJOR.MINOR.PATCH")

    kit = root / "lib" / "manim_kit.py"
    if kit.is_file():
        km = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', kit.read_text(encoding="utf-8"), re.MULTILINE)
        if not km:
            errors.append("lib/manim_kit.py has no __version__")
        elif km.group(1) != version:
            errors.append(f"Version mismatch: SKILL.md {version} vs lib/manim_kit.py {km.group(1)}")
    changelog = root / "CHANGELOG.md"
    if not changelog.is_file():
        errors.append("CHANGELOG.md is missing")
    else:
        cm = re.search(r"^##\s*\[?v?(\d+\.\d+\.\d+)\]?", changelog.read_text(encoding="utf-8"), re.MULTILINE)
        if not cm:
            errors.append("CHANGELOG.md has no '## <version>' entry")
        elif cm.group(1) != version:
            errors.append(f"Version mismatch: SKILL.md {version} vs newest CHANGELOG.md entry {cm.group(1)}")
    return version


def check_referenced_paths(root: Path, errors: List[str]) -> None:
    for doc in [root / "SKILL.md", root / "README.md", *sorted((root / "references").glob("*.md"))]:
        if not doc.is_file():
            errors.append(f"Missing document: {doc.name}")
            continue
        text = doc.read_text(encoding="utf-8")
        for rel in sorted(set(REPO_PATH.findall(text))):
            if "<" in rel or "*" in rel:
                continue
            if not (root / rel.rstrip("/")).exists():
                errors.append(f"{doc.relative_to(root)} references missing path: {rel}")


def check_reference_index(root: Path, errors: List[str]) -> int:
    """SKILL.md must list exactly the reference files that exist (no fixed count)."""
    existing = {f"references/{p.name}" for p in (root / "references").glob("*.md")}
    listed = set(re.findall(r"`(references/[A-Za-z0-9_.-]+\.md)`", (root / "SKILL.md").read_text(encoding="utf-8")))
    for rel in sorted(existing - listed):
        errors.append(f"SKILL.md does not list {rel} in its Reference Library")
    for rel in sorted(listed - existing):
        errors.append(f"SKILL.md lists {rel}, which does not exist")
    if not existing:
        errors.append("references/ contains no Markdown files")
    return len(existing)


def check_banned_patterns(root: Path, errors: List[str]) -> None:
    for path in md_files(root):
        rel = path.relative_to(root)
        # 1. Fenced code: never skip a line. Python comments are removed first, so an
        #    anti-pattern may only be *described* in a comment, never written as code.
        for block in doc_snippets.extract_blocks(path):
            text = strip_python_comments(block.code) if block.lang == "python" else block.code
            for label, rx in BANNED_PATTERNS:
                if rx.search(text):
                    errors.append(f"{rel}:{block.line}: code block matches banned pattern [{label}]")
        # 2. Prose: inline code only, and only excusable by an explicit anti-pattern marker
        #    (or by sitting in the error/cause column of a table).
        for lineno, text in prose_units(path) if has_checked_prose(path) else []:
            spans = INLINE_CODE.findall(text)
            if not spans or ANTI_PATTERN_MARKERS.search(text):
                continue
            for label, rx in BANNED_PATTERNS:
                if any(rx.search(span) for span in spans) or ("`" in rx.pattern and rx.search(text)):
                    errors.append(
                        f"{rel}:{lineno}: inline code matches banned pattern [{label}] in text that does "
                        "not mark it as an anti-pattern"
                    )
    # 3. The shipped Python (kit, scripts, examples) must not use them either. tests/ is
    #    exempt: the tests and probes necessarily contain the broken forms as data.
    for py_file in repo_python_files(root):
        if is_test_file(root, py_file):
            continue
        text = strip_python_comments(py_file.read_text(encoding="utf-8"))
        for label, rx in BANNED_PATTERNS:
            if rx.search(text):
                errors.append(f"{py_file.relative_to(root)}: matches banned pattern [{label}]")


def check_doc_blocks(root: Path, errors: List[str]) -> Tuple[int, List[doc_snippets.Block]]:
    """Syntax of every fenced python/bash block, marker validity, LaTeX string lint."""
    skipped: List[doc_snippets.Block] = []
    python_count = 0
    for path in md_files(root):
        rel = path.relative_to(root)
        for problem in doc_snippets.stray_markers(path):
            errors.append(problem)
        for block in doc_snippets.extract_blocks(path):
            for problem in block.marker_errors:
                errors.append(f"{rel}:{block.line}: {problem}")
            if block.lang == "python":
                python_count += 1
                if block.skip_reason:
                    skipped.append(block)
                try:
                    ast.parse(block.code)
                except SyntaxError as exc:
                    errors.append(f"{rel}:{block.line}: python block does not parse: {exc.msg} (block line {exc.lineno})")
                    continue
                errors.extend(doc_snippets.lint_tex_strings(block.code, str(rel), block.line))
            elif block.lang in ("bash", "sh", "shell"):
                proc = subprocess.run(["bash", "-n"], input=block.code, capture_output=True, text=True)
                if proc.returncode != 0:
                    errors.append(f"{rel}:{block.line}: bash block fails `bash -n`: {proc.stderr.strip()}")
            elif block.directives:
                errors.append(f"{rel}:{block.line}: snippet marker on a non-python block")
        # Inline `MathTex(...)` / `Tex(...)` in prose gets the same LaTeX lint, unless the
        # line marks the code as an anti-pattern.
        for lineno, text in prose_units(path) if has_checked_prose(path) else []:
            if ANTI_PATTERN_MARKERS.search(text):
                continue
            for span in INLINE_CODE.findall(text):
                if any(name + "(" in span for name in doc_snippets.TEX_CALLS):
                    errors.extend(doc_snippets.lint_tex_strings(span, str(rel), lineno))
    return python_count, skipped


def repo_python_files(root: Path) -> List[Path]:
    skip_dirs = {"media", ".venv", "venv", "__pycache__", ".git", "qa_out"}
    return [p for p in sorted(root.rglob("*.py")) if not (set(p.relative_to(root).parts) & skip_dirs)]


def is_test_file(root: Path, py_file: Path) -> bool:
    return py_file.relative_to(root).parts[0] == "tests"


def check_code_syntax(root: Path, errors: List[str]) -> None:
    for py_file in repo_python_files(root):
        rel = py_file.relative_to(root)
        source = py_file.read_text(encoding="utf-8")
        try:
            ast.parse(source, filename=str(py_file))
        except SyntaxError as exc:
            errors.append(f"Python syntax error in {rel}: {exc}")
            continue
        if not is_test_file(root, py_file):
            errors.extend(doc_snippets.lint_tex_strings(source, str(rel), 1))
    for sh_file in sorted((root / "scripts").glob("*.sh")):
        proc = subprocess.run(["bash", "-n", str(sh_file)], capture_output=True, text=True)
        if proc.returncode != 0:
            errors.append(f"Shell syntax error in {sh_file.relative_to(root)}: {proc.stderr.strip()}")


def run_static_unit_tests(errors: List[str]) -> Tuple[int, List[str]]:
    """Run tests/test_static.py in-process. Returns (tests run, ["test id: skip reason", ...])."""
    suite = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent), pattern="test_static.py")
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=1).run(suite)
    if not result.wasSuccessful():
        errors.append("tests/test_static.py failed:\n" + stream.getvalue())
    return result.testsRun, [f"{test.id()}: {reason}" for test, reason in result.skipped]


def run_static(root: Path, errors: List[str], with_unit_tests: bool = True) -> None:
    print("Running static checks on manim-video-skill...")
    version = check_frontmatter_and_version(root, errors)
    check_referenced_paths(root, errors)
    ref_count = check_reference_index(root, errors)
    check_banned_patterns(root, errors)
    python_count, skipped = check_doc_blocks(root, errors)
    check_code_syntax(root, errors)
    unit_tests, unit_skips = run_static_unit_tests(errors) if with_unit_tests else (0, [])
    for block in skipped:
        print(f"  [NOTE] excluded from execution by marker: {block.ref} — {block.skip_reason}")
    for skip in unit_skips:
        print(f"  [SKIP] {skip}")
    if not errors:
        print(
            f"  [PASS] Static checks passed (version={version}, references={ref_count}, "
            f"python blocks={python_count} parsed and linted, marker-excluded={len(skipped)}, "
            f"static unit tests={unit_tests}, skipped={len(unit_skips)})."
        )


# ---------------------------------------------------------------------------
# Live checks (need Manim through scripts/run_manim.sh)
# ---------------------------------------------------------------------------

RUN_MANIM = REPO_ROOT / "scripts" / "run_manim.sh"


def manim_version() -> Optional[str]:
    """Manim version reachable through the launcher, or None."""
    try:
        proc = subprocess.run(
            ["bash", str(RUN_MANIM), "--python-exec", "-c", "import manim; print('MANIM_VERSION=' + manim.__version__)"],
            capture_output=True,
            text=True,
            timeout=600,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(r"MANIM_VERSION=(\S+)", proc.stdout)
    return m.group(1) if proc.returncode == 0 and m else None


def run_kit_tests(errors: List[str]) -> None:
    proc = subprocess.run(
        ["bash", str(RUN_MANIM), "--python-exec", str(REPO_ROOT / "tests" / "test_kit.py")],
        capture_output=True,
        text=True,
        timeout=3600,
    )
    output = proc.stdout + proc.stderr
    m = re.search(r"Ran (\d+) tests? in ([\d.]+)s", output)
    skipped = re.search(r"skipped=(\d+)", output)
    if proc.returncode != 0 or not m:
        errors.append("tests/test_kit.py failed:\n" + output[-6000:])
        return
    for line in output.splitlines():
        if line.startswith("SKIP "):
            print(f"  [SKIP] {line[5:]}")
    print(f"  [PASS] Kit unit tests: {m.group(1)} tests in {m.group(2)}s" + (f" (skipped={skipped.group(1)})" if skipped else ""))


def run_doc_snippets(errors: List[str]) -> None:
    with tempfile.TemporaryDirectory(prefix="manim_skill_snip_") as tmp:
        summary_file = Path(tmp) / "summary.json"
        proc = subprocess.run(
            ["bash", str(RUN_MANIM), "--python-exec", str(REPO_ROOT / "tests" / "doc_snippets.py"), "--run", "--json", str(summary_file)],
            capture_output=True,
            text=True,
            timeout=3600,
        )
        if not summary_file.is_file():
            errors.append("Doc snippet runner did not finish:\n" + (proc.stdout + proc.stderr)[-6000:])
            return
        summary = json.loads(summary_file.read_text(encoding="utf-8"))
    counts = summary["counts"]
    for item in summary["skipped"]:
        print(f"  [SKIP] {item['ref']} ({item['status']}) — {item['reason']}")
    for item in summary["failed"]:
        errors.append(f"Doc example failed: {item['ref']}\n      {item['detail']}")
    executed = counts["PASS"] + counts["FAIL"]
    line = (
        f"Doc examples on Manim {summary.get('manim')}: {summary['total']} python blocks, "
        f"{executed} executed, {counts['PASS']} passed, {counts['FAIL']} failed, "
        f"{counts['SKIP_MARKED']} excluded by marker, {counts['SKIP_ENV']} skipped (environment)"
    )
    if proc.returncode != 0 and not counts["FAIL"]:
        errors.append("Doc snippet runner exited with an error:\n" + (proc.stdout + proc.stderr)[-3000:])
    print(("  [PASS] " if not counts["FAIL"] else "  [FAIL] ") + line)


# ---------------------------------------------------------------------------
# Render checks
# ---------------------------------------------------------------------------


def render_scene(script: Path, scene: str, media_dir: Path, env: Optional[dict] = None) -> Tuple[Optional[Path], str]:
    proc = subprocess.run(
        ["bash", str(RUN_MANIM), "-ql", "--media_dir", str(media_dir), str(script), scene],
        capture_output=True,
        text=True,
        timeout=3600,
        env={**os.environ, **env} if env else None,
    )
    output = proc.stdout[-2500:] + "\n" + proc.stderr[-2500:]
    if proc.returncode != 0:
        return None, output
    mp4s = list(media_dir.rglob(f"{scene}.mp4"))
    if not mp4s or mp4s[0].stat().st_size < 10_000:
        return None, f"Expected non-empty {scene}.mp4 under {media_dir}, found: {mp4s}\n{output}"
    return mp4s[0], output


def run_render_smoke(errors: List[str]) -> None:
    qa_py = REPO_ROOT / "scripts" / "qa_frames.py"
    with tempfile.TemporaryDirectory(prefix="manim_skill_smoke_") as tmp:
        tmp_path = Path(tmp)
        media_dir = tmp_path / "media"
        qa_dir = tmp_path / "qa_out"

        # 1. Korean slope lesson scene
        mp4, output = render_scene(REPO_ROOT / "examples" / "smoke_korean_math.py", "KoreanSlopeSmokeScene", media_dir)
        if mp4 is None:
            errors.append(f"Smoke render failed:\n{output}")
            return
        print(f"  [PASS] Rendered {mp4.name} ({mp4.stat().st_size // 1024} KB)")

        # 2. ffmpeg QA contact sheet on that render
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

        # 3. Korean-inside-LaTeX scene (XeLaTeX + kotex). The scene asserts its own Hangul glyph counts.
        probe = subprocess.run(
            ["bash", str(RUN_MANIM), "--python-exec", "-c",
             "import manim_kit as k; ok, detail = k.korean_tex_status(); print('KOREAN_TEX=' + ('1' if ok else '0') + ' ' + detail)"],
            capture_output=True,
            text=True,
            timeout=600,
        )
        status = re.search(r"KOREAN_TEX=(\d) (.*)", probe.stdout)
        if not status:
            errors.append(f"Could not query Korean TeX status:\n{probe.stdout}\n{probe.stderr}")
            return
        # 4. Narration scene: independent of LaTeX, so it runs whether or not Korean TeX exists.
        run_narration_smoke(errors, tmp_path, media_dir)
        if errors:
            return

        if status.group(1) != "1":
            print(f"  [SKIP] KoreanTexSmokeScene not rendered — {status.group(2)}")
            return
        mp4, output = render_scene(REPO_ROOT / "examples" / "smoke_korean_tex.py", "KoreanTexSmokeScene", media_dir)
        if mp4 is None:
            errors.append(f"Korean TeX smoke render failed:\n{output}")
            return
        m = re.search(r"KOREAN_TEX_SCENE_OK (.*)", output)
        if not m:
            errors.append(f"KoreanTexSmokeScene rendered but did not report its glyph assertions:\n{output}")
            return
        print(f"  [PASS] Rendered {mp4.name} ({mp4.stat().st_size // 1024} KB) — {m.group(1).strip()}")


def run_narration_smoke(errors: List[str], tmp_path: Path, media_dir: Path) -> None:
    """Render the narration scene with a synthetic tone + SRT (no TTS service is contacted) and
    check what Manim wrote: an audio stream in the MP4 and the cues, shifted to scene time, in the .srt."""
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import qa_frames

    tone = tmp_path / "narration_tone.wav"
    srt_in = tmp_path / "narration_in.srt"
    make_tone = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3.4", str(tone)],
        capture_output=True,
        text=True,
    )
    if make_tone.returncode != 0:
        errors.append(f"Could not create the synthetic narration tone with ffmpeg:\n{make_tone.stderr}")
        return
    srt_in.write_text(
        "1\n00:00:00,200 --> 00:00:01,700\n첫째 문장입니다.\n\n2\n00:00:01,900 --> 00:00:03,400\n둘째 문장입니다.\n",
        encoding="utf-8",
    )
    mp4, output = render_scene(
        REPO_ROOT / "examples" / "smoke_narration_sync.py",
        "NarrationSyncSmokeScene",
        media_dir,
        env={"NARRATION_AUDIO": str(tone), "NARRATION_SRT": str(srt_in)},
    )
    if mp4 is None:
        errors.append(f"Narration smoke render failed:\n{output}")
        return
    if "NARRATION_SCENE_OK cues=2" not in output:
        errors.append(f"NarrationSyncSmokeScene rendered but did not report its narration:\n{output}")
        return
    meta = qa_frames.probe_video(mp4)
    if not meta["has_audio"]:
        errors.append(f"{mp4.name} has no audio stream although add_sound() was called.")
        return
    srt_out = mp4.with_suffix(".srt")
    written = srt_out.read_text(encoding="utf-8") if srt_out.is_file() else ""
    # The narration starts after the 0.8 s opening play, so every cue is shifted by 0.8 s.
    expected = ["00:00:01,000 --> 00:00:02,500", "첫째 문장입니다.", "00:00:02,700 --> 00:00:04,200", "둘째 문장입니다."]
    missing = [item for item in expected if item not in written]
    if missing:
        errors.append(f"{srt_out.name} is missing {missing}; it contains:\n{written}")
        return
    if meta["duration_sec"] < 4.2:
        errors.append(f"{mp4.name} lasts {meta['duration_sec']} s, shorter than the narration it carries.")
        return
    print(f"  [PASS] Rendered {mp4.name} ({mp4.stat().st_size // 1024} KB) — audio stream present, 2 cues at scene time in {srt_out.name}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify manim-video-skill: static checks, executed doc examples, optional render.")
    parser.add_argument("--static", action="store_true", help="static checks only — the default; kept so the intent can be spelled out")
    parser.add_argument("--snippets", action="store_true", help="also run the kit unit tests and execute every doc example against Manim")
    parser.add_argument("--render", action="store_true", help="also render the example scenes and build a contact sheet (implies --snippets)")
    args = parser.parse_args()
    if args.static and (args.snippets or args.render):
        parser.error("--static cannot be combined with --snippets or --render")

    errors: List[str] = []
    run_static(REPO_ROOT, errors)

    live = args.snippets or args.render
    if live and not errors:
        version = manim_version()
        if version is None:
            errors.append("Manim is not importable through scripts/run_manim.sh; --snippets / --render cannot run.")
        else:
            print(f"Running live checks against Manim CE {version} (no video is rendered)...")
            run_kit_tests(errors)
            run_doc_snippets(errors)
            if args.render and not errors:
                print("Running render smoke tests + ffmpeg QA...")
                run_render_smoke(errors)

    if errors:
        print("\nVERIFICATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    if live:
        print("\nALL CHECKS PASSED.")
    else:
        print("\nSTATIC CHECKS PASSED. (Nothing was executed against Manim — add --snippets or --render for that.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
