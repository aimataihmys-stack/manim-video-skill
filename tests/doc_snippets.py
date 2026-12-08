#!/usr/bin/env python3
"""Extract, lint, and really execute the ```python blocks in SKILL.md, README.md and references/*.md.

Two layers live in this file:

* Pure-Python layer (no manim; Python 3.9+): block extraction, ``<!-- snippet: ... -->``
  markers, and static LaTeX-string lint. ``tests/verify_skill.py`` imports this.
* Execution layer (needs manim): every block is executed against Manim in a dry scene —
  mobjects are built, LaTeX is compiled, animations are begun/finished — but no frame is
  encoded. Run it with the launcher::

      bash scripts/run_manim.sh --python-exec tests/doc_snippets.py --run

A block runs by default. Names a fragment uses without defining (``self``, ``axes``,
``circle``, ``KFONT`` ...) come from the explicit registry in ``tests/snippet_fixtures.py``;
a name that is in neither place fails the block. To change how one block is handled, put
a marker on the line directly above its opening fence::

    <!-- snippet: skip="why this block cannot run here" -->
    <!-- snippet: scene=MovingCameraScene -->      (class of the implicit ``self``)
    <!-- snippet: korean-tex -->                   (activate XeLaTeX + kotex for the block)
    <!-- snippet: requires=typst -->               (optional package; skipped and counted if missing)

While blocks run, strict hooks turn the silent MathTex failures of Manim CE >= 0.20 into
errors: a ``{{`` that does not open a group, ``set_color_by_tex`` / ``tex_to_color_map`` /
``substrings_to_isolate`` keys that match nothing, and ``TransformMatchingTex`` calls in
which nothing visible matches or a ``key_map`` entry is unused.
"""

from __future__ import annotations

import argparse
import ast
import atexit
import contextlib
import importlib.util
import io
import json
import re
import shutil
import sys
import textwrap
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent

FENCE_OPEN = re.compile(r"^(\s*)(`{3,})\s*([A-Za-z0-9_+-]*)\s*$")
MARKER = re.compile(r"^\s*<!--\s*snippet:\s*(.*?)\s*-->\s*$")
DIRECTIVE = re.compile(r'([A-Za-z][\w-]*)(?:=("[^"]*"|[^\s;]+))?')

KNOWN_DIRECTIVES = {"skip", "scene", "korean-tex", "requires"}
SCENE_CLASSES = {"Scene", "MovingCameraScene", "ThreeDScene", "ZoomedScene", "LinearTransformationScene"}

# Callables whose positional string arguments are LaTeX source.
TEX_CALLS = {"MathTex", "Tex", "SingleStringMathTex", "Title", "BulletedList", "split_mathtex", "ko_mathtex"}
# Methods whose first argument is a LaTeX key.
TEX_KEY_METHODS = {"set_color_by_tex", "set_opacity_by_tex", "get_part_by_tex"}


@dataclass
class Block:
    path: Path
    line: int  # 1-based line number of the first code line
    lang: str
    code: str
    directives: Dict[str, Optional[str]] = field(default_factory=dict)
    marker_errors: List[str] = field(default_factory=list)

    @property
    def ref(self) -> str:
        try:
            rel = self.path.relative_to(REPO_ROOT)
        except ValueError:
            rel = self.path
        return f"{rel}:{self.line}"

    @property
    def skip_reason(self) -> Optional[str]:
        return self.directives.get("skip")


def doc_files(root: Path = REPO_ROOT) -> List[Path]:
    """Documents whose code blocks are checked and executed."""
    return [root / "SKILL.md", root / "README.md", *sorted((root / "references").glob("*.md"))]


def parse_marker(text: str) -> Tuple[Dict[str, Optional[str]], List[str]]:
    directives: Dict[str, Optional[str]] = {}
    errors: List[str] = []
    for m in DIRECTIVE.finditer(text):
        name, value = m.group(1), m.group(2)
        if value is not None and value.startswith('"'):
            value = value[1:-1]
        if name not in KNOWN_DIRECTIVES:
            errors.append(f"unknown snippet directive '{name}'")
            continue
        directives[name] = value
    if not directives and not errors:
        errors.append("empty snippet marker")
    if "skip" in directives and not (directives["skip"] or "").strip():
        errors.append('skip needs a reason: <!-- snippet: skip="..." -->')
    if "requires" in directives and not re.match(r"^[A-Za-z_][\w.]*$", directives["requires"] or ""):
        errors.append("requires needs an importable module name: <!-- snippet: requires=typst -->")
    if "scene" in directives and directives["scene"] not in SCENE_CLASSES:
        errors.append(f"scene must be one of {sorted(SCENE_CLASSES)}, got {directives['scene']!r}")
    return directives, errors


def extract_blocks(path: Path) -> List[Block]:
    """All fenced code blocks of a Markdown file, with the marker (if any) above each."""
    lines = path.read_text(encoding="utf-8").splitlines()
    blocks: List[Block] = []
    i = 0
    while i < len(lines):
        m = FENCE_OPEN.match(lines[i])
        if not m:
            i += 1
            continue
        fence, lang = m.group(2), m.group(3).lower()
        directives: Dict[str, Optional[str]] = {}
        marker_errors: List[str] = []
        if i > 0:
            mm = MARKER.match(lines[i - 1])
            if mm:
                directives, marker_errors = parse_marker(mm.group(1))
        j = i + 1
        closing = re.compile(r"^\s*" + re.escape(fence) + r"`*\s*$")
        while j < len(lines) and not closing.match(lines[j]):
            j += 1
        code = textwrap.dedent("\n".join(lines[i + 1 : j]))
        blocks.append(Block(path, i + 2, lang, code, directives, marker_errors))
        i = j + 1
    return blocks


def python_blocks(root: Path = REPO_ROOT) -> List[Block]:
    return [b for p in doc_files(root) for b in extract_blocks(p) if b.lang == "python"]


def stray_markers(path: Path) -> List[str]:
    """Snippet markers that are not directly above a fenced block (they would be ignored)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    problems = []
    for idx, line in enumerate(lines):
        if MARKER.match(line):
            nxt = lines[idx + 1] if idx + 1 < len(lines) else ""
            if not FENCE_OPEN.match(nxt):
                problems.append(f"{path.name}:{idx + 1}: snippet marker is not directly above a code fence")
    return problems


# ---------------------------------------------------------------------------
# Static LaTeX-string lint (pure Python)
# ---------------------------------------------------------------------------


def unopened_double_braces(tex: str) -> List[int]:
    """Indexes of ``{{`` that do NOT open a Manim group (CE >= 0.20.1 rule).

    Mirrors ``MathTex._split_double_braces``: ``{{`` opens a group only at the start of
    the string or right after whitespace. ``lib/manim_kit.lint_double_braces`` implements
    the same walk; ``tests/test_kit.py`` checks both against Manim itself.
    """
    found: List[int] = []
    i, n = 0, len(tex)
    inside = False
    depth = 0
    while i < n:
        ch = tex[i]
        if ch == "\\" and i + 1 < n and tex[i + 1] in "\\{}":
            i += 2
            continue
        if not inside:
            if tex.startswith("{{", i):
                if i == 0 or tex[i - 1].isspace():
                    inside = True
                    depth = 0
                    i += 2
                    continue
                found.append(i)
                while i < n and tex[i] == "{":
                    i += 1
                continue
            i += 1
        else:
            if ch == "{":
                depth += 1
                i += 1
            elif ch == "}" and depth == 0 and tex.startswith("}}", i):
                inside = False
                i += 2
            elif ch == "}":
                depth -= 1
                i += 1
            else:
                i += 1
    return found


def isolation_cuts(tex: str, keys: List[str]) -> List[Tuple[str, str]]:
    """(key, command) for isolation keys that would cut a command (``\\frac``, ``\\,``) in ``tex``.

    ``substrings_to_isolate`` / ``tex_to_color_map`` keys are plain substrings; Manim wraps every
    occurrence, the "a" inside ``\\frac`` included, and the formula then fails to compile or, for
    a key that starts a longer command (``\\in`` in ``\\infty``), silently draws something else.
    Same walk as ``lib/manim_kit.isolation_cuts`` (tests/test_kit.py checks both against real compiles).
    """
    keys = [key for key in keys if key]
    words: List[Tuple[int, int, str]] = []
    i = 0
    while i < len(tex):
        if tex[i] != "\\":
            i += 1
            continue
        m = re.match(r"\\[A-Za-z@]+", tex[i:])
        end = i + m.end() if m else min(i + 2, len(tex))
        words.append((i, end, tex[i:end]))
        i = end
    found: List[Tuple[str, str]] = []
    position = 0
    while keys and position < len(tex):
        best: Optional[Tuple[int, str]] = None
        for key in keys:
            index = tex.find(key, position)
            if index >= 0 and (best is None or index < best[0] or (index == best[0] and len(key) > len(best[1]))):
                best = (index, key)
        if best is None:
            break
        start, key = best
        end = start + len(key)
        for word_start, word_end, word in words:
            if word_start < start < word_end or word_start < end < word_end:
                if (key, word) not in found:
                    found.append((key, word))
                break
        position = end
    return found


def _call_name(node: ast.Call) -> str:
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return ""


def _dict_strings(node: ast.AST, values: bool = False) -> List[ast.AST]:
    if not isinstance(node, ast.Dict):
        return []
    items = [k for k in node.keys if k is not None]
    return items + list(node.values) if values else items


def _tex_literals(node: ast.Call) -> List[Tuple[ast.AST, bool]]:
    """(literal node, is it a whole formula) for every LaTeX string a call receives:
    positional formulas, isolation / color-map keys, by-tex method keys, key_map entries."""
    name = _call_name(node)
    found: List[Tuple[ast.AST, bool]] = []
    if name in TEX_CALLS:
        found.extend((arg, True) for arg in node.args)
        for kw in node.keywords:
            if kw.arg == "substrings_to_isolate" and isinstance(kw.value, (ast.List, ast.Tuple, ast.Set)):
                found.extend((elt, False) for elt in kw.value.elts)
            elif kw.arg == "tex_to_color_map":
                found.extend((key, False) for key in _dict_strings(kw.value))
    elif name in TEX_KEY_METHODS and node.args:
        found.append((node.args[0], False))
    elif name == "set_color_by_tex_to_color_map" and node.args:
        found.extend((key, False) for key in _dict_strings(node.args[0]))
    elif name == "TransformMatchingTex":
        for kw in node.keywords:
            if kw.arg == "key_map":
                found.extend((item, False) for item in _dict_strings(kw.value, values=True))
    return found


def lint_tex_strings(code: str, origin: str, first_line: int = 1) -> List[str]:
    """Static problems in LaTeX string literals passed to MathTex/Tex-like calls.

    * a non-raw literal containing a backslash (``"\\frac"`` -> form feed + ``rac``) — checked for
      positional formulas, f-strings, ``substrings_to_isolate`` items, ``tex_to_color_map`` keys,
      ``set_color_by_tex`` / ``set_opacity_by_tex`` keys, and ``key_map`` entries
    * a ``{{`` in a formula that will not open a group (silently unsplit on Manim CE >= 0.20.1)
    * an isolation / color-map key that would cut a command name in one of the formula strings
    """
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []  # reported separately as a syntax error
    problems: List[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if _call_name(node) in TEX_CALLS:
            literals = _tex_literals(node)
            formulas = [lit for lit, whole in literals if whole and isinstance(lit, ast.Constant) and isinstance(lit.value, str)]
            keys = [lit.value for lit, whole in literals if not whole and isinstance(lit, ast.Constant) and isinstance(lit.value, str)]
            for formula in formulas:
                for key, word in isolation_cuts(formula.value, keys):
                    problems.append(
                        f"{origin}:{first_line + formula.lineno - 1}: isolation key {key!r} cuts the command {word} in "
                        f"{formula.value[:48]!r} (keys are plain substrings; drop it, or color separate parts with color_mathtex)"
                    )
        for literal, is_formula in _tex_literals(node):
            is_plain = isinstance(literal, ast.Constant) and isinstance(literal.value, str)
            if not (is_plain or isinstance(literal, ast.JoinedStr)):
                continue
            where = f"{origin}:{first_line + literal.lineno - 1}"
            segment = ast.get_source_segment(code, literal) or ""
            prefix = re.match(r"^[A-Za-z]*", segment).group(0).lower()
            if "\\" in segment and "r" not in prefix:
                problems.append(f"{where}: LaTeX string {segment[:40]!r} is not a raw string (use r\"...\")")
            if is_plain and is_formula:  # in an f-string "{{" is a literal brace, not Manim's notation
                for idx in unopened_double_braces(literal.value):
                    problems.append(
                        f"{where}: '{{{{' at index {idx} of {literal.value[:48]!r} does not open a group "
                        "(needs a space before it; unsplit on Manim CE >= 0.20.1)"
                    )
    return problems


# ---------------------------------------------------------------------------
# Execution layer (requires manim)
# ---------------------------------------------------------------------------


class DocLintError(AssertionError):
    """A doc example ran without an exception but did not do what it claims."""


@dataclass
class Result:
    ref: str
    status: str  # PASS | FAIL | SKIP_MARKED | SKIP_ENV
    detail: str = ""


@contextlib.contextmanager
def strict_hooks():
    """While active, silent MathTex / TransformMatchingTex failures raise DocLintError."""
    from manim import MathTex, TransformMatchingTex

    import manim_kit as kit

    orig_init = MathTex.__init__
    orig_set_color = MathTex.set_color_by_tex
    orig_set_opacity = MathTex.set_opacity_by_tex
    orig_color_map = MathTex.set_color_by_tex_to_color_map
    orig_tmt_init = TransformMatchingTex.__init__

    def strict_init(self, *tex_strings, **kwargs):
        orig_init(self, *tex_strings, **kwargs)
        for s in tex_strings:
            if isinstance(s, str):
                problems = kit.lint_double_braces(s)
                if problems:
                    raise DocLintError(f"MathTex {s!r}: " + "; ".join(problems))
        keys = kit._tex_keys(self)
        wanted = list(kwargs.get("substrings_to_isolate") or []) + list((kwargs.get("tex_to_color_map") or {}).keys())
        missing = [k for k in wanted if k not in keys]
        if missing:
            raise DocLintError(f"MathTex {self.tex_string!r}: isolate/color keys {missing} match nothing")

    def strict_set_color(self, tex, color, **kwargs):
        if tex not in kit._tex_keys(self):
            raise DocLintError(
                f"set_color_by_tex({tex!r}) matches nothing in {self.tex_string!r} "
                f"(exact match only; available: {kit._unique(kit._tex_keys(self))})"
            )
        return orig_set_color(self, tex, color, **kwargs)

    def strict_set_opacity(self, tex, *args, **kwargs):
        if tex not in kit._tex_keys(self):
            raise DocLintError(
                f"set_opacity_by_tex({tex!r}) matches nothing in {self.tex_string!r} "
                f"(exact match only; available: {kit._unique(kit._tex_keys(self))})"
            )
        return orig_set_opacity(self, tex, *args, **kwargs)

    def strict_color_map(self, texs_to_color_map, **kwargs):
        # Manim's implementation walks matched_strings_and_ids itself, bypassing set_color_by_tex.
        missing = [tex for tex in texs_to_color_map if tex not in kit._tex_keys(self)]
        if missing:
            raise DocLintError(
                f"set_color_by_tex_to_color_map keys {missing} match nothing in {self.tex_string!r} "
                f"(exact match only; available: {kit._unique(kit._tex_keys(self))})"
            )
        return orig_color_map(self, texs_to_color_map, **kwargs)

    def strict_tmt_init(self, mobject, target_mobject, *args, **kwargs):
        report = kit.tex_match_report(mobject, target_mobject, kwargs.get("key_map"))
        if not report.ok:
            raise DocLintError("TransformMatchingTex would not match as written:\n" + str(report))
        orig_tmt_init(self, mobject, target_mobject, *args, **kwargs)

    MathTex.__init__ = strict_init
    MathTex.set_color_by_tex = strict_set_color
    MathTex.set_opacity_by_tex = strict_set_opacity
    MathTex.set_color_by_tex_to_color_map = strict_color_map
    TransformMatchingTex.__init__ = strict_tmt_init
    try:
        yield
    finally:
        MathTex.__init__ = orig_init
        MathTex.set_color_by_tex = orig_set_color
        MathTex.set_opacity_by_tex = orig_set_opacity
        MathTex.set_color_by_tex_to_color_map = orig_color_map
        TransformMatchingTex.__init__ = orig_tmt_init


def base_namespace() -> dict:
    """What a fragment may assume: ``from manim import *`` and ``numpy as np``."""
    import manim
    import numpy as np

    ns = {name: getattr(manim, name) for name in dir(manim) if not name.startswith("_")}
    ns["np"] = np
    ns["__name__"] = "doc_snippet"
    return ns


def _referenced_names(tree: ast.AST) -> set:
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def _make_dry_scene(cls):
    scene = cls()
    scene.renderer.skip_animations = True
    scene.renderer._original_skipping_status = True
    return scene


def _doc_location(exc: BaseException, block: Block) -> str:
    """' (at file.md:LINE)' for the innermost traceback frame that belongs to the doc block."""
    lines = [frame.lineno for frame in traceback.extract_tb(exc.__traceback__) if frame.filename == block.ref]
    if not lines:
        return ""
    return f"\n      at {block.ref.rsplit(':', 1)[0]}:{block.line + lines[-1] - 1}"


def run_block(block: Block, base_ns: dict, fixtures) -> Result:
    """Execute one block against Manim (call inside ``strict_hooks()``); never raises for a doc failure."""
    import manim
    from manim import Scene, config

    import manim_kit as kit

    if block.skip_reason:
        return Result(block.ref, "SKIP_MARKED", block.skip_reason)
    if block.marker_errors:
        return Result(block.ref, "FAIL", "; ".join(block.marker_errors))

    try:
        tree = ast.parse(block.code)
    except SyntaxError as exc:
        return Result(block.ref, "FAIL", f"SyntaxError: {exc}")

    want_korean_tex = "korean-tex" in block.directives
    if want_korean_tex and not kit.has_xelatex_kotex():
        return Result(block.ref, "SKIP_ENV", "xelatex + kotex not installed: " + kit.korean_tex_status()[1])
    required = block.directives.get("requires")
    if required and importlib.util.find_spec(required.split(".")[0]) is None:
        return Result(
            block.ref,
            "SKIP_ENV",
            f"optional package '{required}' is not installed in this Manim environment "
            f"(run the examples with MANIM_WITH={required.split('.')[0]} to execute this block)",
        )

    original_config = config.copy()
    original_template = config.tex_template
    original_palette = kit.get_default_palette()
    try:
        if want_korean_tex:
            kit.use_korean_tex()
        ns = dict(base_ns)
        scene_cls = getattr(manim, block.directives.get("scene") or "Scene")
        ctx = fixtures.Context(lambda: _make_dry_scene(scene_cls))
        for name in sorted(_referenced_names(tree)):
            if name in fixtures.FIXTURES:
                ns[name] = ctx.get(name)
        before = set(ns)
        with contextlib.redirect_stdout(io.StringIO()):  # examples may print(); keep the report clean
            exec(compile(tree, block.ref, "exec"), ns)
            # Scenes defined by the block are constructed for real (dry run, no frames encoded).
            for name in sorted(set(ns) - before):
                obj = ns[name]
                if isinstance(obj, type) and issubclass(obj, Scene):
                    _make_dry_scene(obj).render()
        return Result(block.ref, "PASS")
    except NameError as exc:
        return Result(
            block.ref,
            "FAIL",
            f"NameError: {exc} — define it in the block, add a placeholder to tests/snippet_fixtures.py, "
            f'or mark the block <!-- snippet: skip="reason" -->{_doc_location(exc, block)}',
        )
    except BaseException as exc:  # noqa: BLE001 - report every failure, including SystemExit from manim
        if isinstance(exc, KeyboardInterrupt):
            raise
        return Result(block.ref, "FAIL", f"{type(exc).__name__}: {exc}{_doc_location(exc, block)}")
    finally:
        config.update(original_config)
        config.tex_template = original_template
        kit.set_default_palette(original_palette)


def run_all(only: Optional[str] = None, verbose: bool = False) -> List[Result]:
    import os
    import tempfile

    sys.path.insert(0, str(REPO_ROOT / "lib"))
    sys.path.insert(0, str(REPO_ROOT / "tests"))
    from manim import config

    import snippet_fixtures as fixtures

    workdir = Path(tempfile.mkdtemp(prefix="manim_skill_snippets_"))
    start_dir = os.getcwd()

    def cleanup() -> None:
        os.chdir(start_dir)
        shutil.rmtree(workdir, ignore_errors=True)

    atexit.register(shutil.rmtree, workdir, ignore_errors=True)  # even if the run is cut short
    atexit.register(os.chdir, start_dir)
    config.media_dir = str(workdir / "media")
    config.verbosity = "ERROR"
    config.dry_run = True
    config.quality = "low_quality"
    config.progress_bar = "none"
    fixtures.write_asset_files(workdir)
    os.chdir(workdir)

    base_ns = base_namespace()
    results: List[Result] = []
    with strict_hooks():
        for block in python_blocks():
            if only and only not in block.ref:
                continue
            result = run_block(block, base_ns, fixtures)
            results.append(result)
            if verbose or result.status == "FAIL":
                print(f"  [{result.status}] {result.ref}" + (f"\n      {result.detail}" if result.detail else ""), flush=True)
    cleanup()
    return results


def summarize(results: List[Result]) -> Dict[str, object]:
    counts: Dict[str, int] = {"PASS": 0, "FAIL": 0, "SKIP_MARKED": 0, "SKIP_ENV": 0}
    for r in results:
        counts[r.status] += 1
    return {
        "total": len(results),
        "counts": counts,
        "failed": [{"ref": r.ref, "detail": r.detail} for r in results if r.status == "FAIL"],
        "skipped": [{"ref": r.ref, "status": r.status, "reason": r.detail} for r in results if r.status.startswith("SKIP")],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Lint or execute the Python blocks in the skill docs.")
    parser.add_argument("--run", action="store_true", help="execute every block against Manim (needs manim)")
    parser.add_argument("--list", action="store_true", help="list blocks and markers without running")
    parser.add_argument("--only", help="only blocks whose file:line reference contains this text")
    parser.add_argument("--json", help="write the summary as JSON to this file")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every block, not just failures")
    args = parser.parse_args(argv)

    if args.list or not args.run:
        for block in python_blocks():
            if args.only and args.only not in block.ref:
                continue
            marks = ", ".join(f"{k}={v}" if v else k for k, v in block.directives.items())
            print(f"{block.ref}  ({len(block.code.splitlines())} lines){'  [' + marks + ']' if marks else ''}")
        return 0

    import manim

    results = run_all(only=args.only, verbose=args.verbose)
    summary = summarize(results)
    summary["manim"] = manim.__version__
    if args.json:
        Path(args.json).write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = summary["counts"]
    for item in summary["skipped"]:
        print(f"  [{item['status']}] {item['ref']} — {item['reason']}")
    print(
        f"DOC_SNIPPETS manim={manim.__version__} total={summary['total']} pass={counts['PASS']} "
        f"fail={counts['FAIL']} skip_marked={counts['SKIP_MARKED']} skip_env={counts['SKIP_ENV']}"
    )
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
