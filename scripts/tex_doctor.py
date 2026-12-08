#!/usr/bin/env python3
"""Explain a failed Manim LaTeX compile from its ``.log`` (and the ``.tex`` next to it).

Manim stops with ``latex error converting to dvi. See ... the log file: <path>`` and
leaves the log in ``<media_dir>/Tex/``. This tool pulls out the real ``!`` error lines and
maps them to the causes that actually come up in Manim scenes (Korean under pdflatex,
non-raw strings, isolation cutting a control word, a split before ``\\hline``, ...).

Usage:
    python3 scripts/tex_doctor.py                     # newest log under ./media/Tex
    python3 scripts/tex_doctor.py media/Tex/ab12.log  # a specific log
    python3 scripts/tex_doctor.py path/to/media_dir   # newest log under that folder
    python3 scripts/tex_doctor.py --json [path]
    python3 scripts/tex_doctor.py --wrap -- manim -ql scene.py Scene   # run, then explain a LaTeX failure

Exit code: 0 when a log was analysed, 2 when no log could be found.
With --wrap the exit status is always the wrapped command's own (scripts/run_manim.sh uses this mode).
Needs only the Python standard library (3.9+); it does not import manim.
"""

from __future__ import annotations

import argparse
import configparser
import json
import os
import re
import signal
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

IGNORED_LOG_NAMES = {"missfont.log"}

# Characters that only get into TeX source when a Python string was not raw:
# "\a" "\b" "\f" "\v" "\t" "\r" become these control characters.
ESCAPE_CONTROL_CHARS = {
    "\x07": r"\a (e.g. \alpha, \approx)",
    "\x08": r"\b (e.g. \beta, \bar, \begin)",
    "\x0c": r"\f (e.g. \frac, \forall)",
    "\x0b": r"\v (e.g. \vec, \varphi)",
    "\t": r"\t (e.g. \theta, \times, \text, \tfrac)",
    "\r": r"\r (e.g. \rho, \right, \rangle)",
}


@dataclass
class Finding:
    rule: str
    message: str
    cause: str
    fix: str
    context: List[str] = field(default_factory=list)
    line: Optional[int] = None


@dataclass
class Diagnosis:
    log_path: Optional[str]
    engine: str
    findings: List[Finding]
    notes: List[str]

    @property
    def rules(self) -> List[str]:
        return [f.rule for f in self.findings]


# ---------------------------------------------------------------------------
# Log parsing
# ---------------------------------------------------------------------------


@dataclass
class RawError:
    message: str
    context: List[str]
    line: Optional[int]


def detect_engine(log_text: str) -> str:
    head = log_text[:400]
    if "XeTeX" in head:
        return "xelatex"
    if "LuaTeX" in head or "LuaHBTeX" in head:
        return "lualatex"
    if "pdfTeX" in head:
        return "pdflatex"
    return "unknown"


def parse_errors(log_text: str) -> List[RawError]:
    """Split a TeX log into ``!`` error blocks (message, context lines, source line number)."""
    lines = log_text.splitlines()
    errors: List[RawError] = []
    i = 0
    while i < len(lines):
        if not lines[i].startswith("!"):
            i += 1
            continue
        message_lines = [lines[i][1:].strip()]
        j = i + 1
        # LaTeX / package errors continue on indented or "(package)" lines until a blank line.
        while j < len(lines) and lines[j].strip() and (lines[j].startswith(" ") or lines[j].startswith("(")):
            message_lines.append(re.sub(r"^\([A-Za-z0-9_-]+\)\s*", "", lines[j]).strip())
            j += 1
        context: List[str] = []
        line_no: Optional[int] = None
        k = j
        while k < len(lines) and k < i + 30:
            if lines[k].startswith("!"):
                break
            context.append(lines[k])
            m = re.match(r"^l\.(\d+)\b", lines[k])
            if m:
                line_no = int(m.group(1))
                if k + 1 < len(lines) and not lines[k + 1].startswith("!"):
                    context.append(lines[k + 1])
                    k += 1
                k += 1
                break
            k += 1
        errors.append(RawError(" ".join(message_lines), context, line_no))
        i = max(k, i + 1)
    return errors


def tex_body(tex_source: str) -> str:
    """The part of a Manim-generated .tex between \\begin{document} and \\end{document}."""
    m = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", tex_source, re.DOTALL)
    return m.group(1) if m else tex_source


def source_notes(tex_source: Optional[str]) -> Tuple[List[str], bool]:
    """Problems visible in the generated .tex itself. Returns (notes, has_escape_control_chars)."""
    if not tex_source:
        return [], False
    body = tex_body(tex_source)
    notes: List[str] = []
    found = [desc for ch, desc in ESCAPE_CONTROL_CHARS.items() if ch in body]
    if found:
        notes.append(
            "The TeX source contains control characters produced by Python escapes: "
            + "; ".join(found)
            + ". The string was not raw — write MathTex(r\"...\") / Tex(r\"...\")."
        )
    # A '%' is escaped only by an odd number of backslashes: in "\\\\%" the two backslashes are a
    # line break and the '%' after them still starts a comment.
    if re.search(r"(?<!\\)(?:\\\\)*%", body):
        notes.append(
            "An unescaped '%' starts a TeX comment and swallows the rest of the line, including Manim's "
            "closing group marker — write '\\%'. (This also shows up as \"does not support converting "
            ".dvi files to SVG\" with no '!' error in the log.)"
        )
    return notes, bool(found)


# ---------------------------------------------------------------------------
# Rules
# ---------------------------------------------------------------------------

HANGUL_OR_CJK = (
    (0x1100, 0x11FF),
    (0x3040, 0x30FF),
    (0x3130, 0x318F),
    (0x4E00, 0x9FFF),
    (0xAC00, 0xD7A3),
)

Rule = Callable[[RawError, str, bool], Optional[Tuple[str, str, str]]]


def _is_cjk(codepoint: int) -> bool:
    return any(lo <= codepoint <= hi for lo, hi in HANGUL_OR_CJK)


def rule_unicode(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    m = re.search(r"Unicode character (.+?) \(U\+([0-9A-Fa-f]+)\)", err.message)
    if not m:
        return None
    cp = int(m.group(2), 16)
    if cp < 0x20:
        return (
            "nonraw-string",
            f"A control character (U+{cp:04X}) reached LaTeX: a Python escape such as \\b, \\t or \\f "
            "was interpreted because the string is not raw.",
            'Use raw strings for every LaTeX string: MathTex(r"\\theta + \\beta").',
        )
    if _is_cjk(cp):
        return (
            "korean-under-pdflatex",
            f"Korean/CJK text (U+{cp:04X}) was sent to pdflatex, which cannot typeset it. Hidden LaTeX "
            'mobjects do this silently: Brace.get_text("..."), BulletedList, BarChart(bar_names=...), '
            'Axes.get_x_axis_label("..."), Title, and \\text{...} inside MathTex.',
            "Keep Korean in Pango Text (korean_text(...), brace.put_at_tip(Text(...)), "
            "korean_bullet_list(...), axes.get_x_axis_label(Text(...))), or call use_korean_tex() from "
            "manim_kit before building the mobject (XeLaTeX + kotex).",
        )
    return (
        "unicode-under-pdflatex",
        f"The character U+{cp:04X} is not available under pdflatex.",
        "Use the LaTeX command instead of the literal symbol (\\alpha, \\times, \\le, \\degree, ...), "
        "or switch the template to XeLaTeX.",
    )


def rule_missing_file(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    m = re.search(r"File [`'](.+?)' not found", err.message)
    if not m:
        return None
    name = m.group(1)
    stem = name.rsplit(".", 1)[0]
    if stem == "kotex":
        return (
            "missing-kotex",
            "kotex.sty is not installed, so the Korean template cannot compile.",
            "Install it (TeX Live: tlmgr install collection-langkorean xetexko), or keep Korean in Pango Text.",
        )
    return (
        "missing-package",
        f"The TeX file {name} is not installed.",
        f"Install the package that provides it (TeX Live: tlmgr install {stem} — the package name usually "
        "matches) or remove the \\usepackage line from the TexTemplate.",
    )


def rule_undefined_cs(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "Undefined control sequence" not in err.message:
        return None
    name = ""
    cut = False
    for idx, line in enumerate(err.context):
        # TeX breaks the context at the error position: the first half ends with the offending
        # control sequence. Inside align* that half is an "<argument> ..." line; in plain text
        # mode (Tex(...)) it is the "l.N ..." source line itself, so that line is inspected too.
        is_source_line = bool(re.match(r"^l\.\d+", line))
        if is_source_line and name:
            break
        text = re.sub(r"^l\.\d+ ?", "", line) if is_source_line else line
        m = re.search(r"(\\[A-Za-z@]+)\s*$", text)
        if m:
            name = m.group(1)
            nxt = err.context[idx + 1].lstrip() if idx + 1 < len(err.context) else ""
            cut = bool(re.match(r"\\special\s*\{dvisvgm:raw <g", nxt))
        if is_source_line:
            break
    if cut:
        return (
            "isolation-cut-command",
            f"A substring group starts in the middle of a control word (it was cut down to {name}). "
            "substrings_to_isolate / tex_to_color_map match plain text, so a short key such as \"a\" or "
            "\"g\" also matches inside \\frac or \\right.",
            "Remove the short key and split explicitly: separate MathTex arguments or {{...}} groups "
            "(the '{{' must follow a space), then color the part by index or exact tex_string.",
        )
    return (
        "undefined-command",
        f"LaTeX does not know {name or 'a command in this expression'}.",
        "Check the spelling; add the package to the TexTemplate preamble if the command needs one "
        "(\\mathscr -> mathrsfs, \\bm -> bm, \\cancel -> cancel); make sure the string is raw; and make "
        "sure no part boundary ('{{', a separate argument) falls inside a command name.",
    )


def rule_ampersand(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "Misplaced alignment tab character &" not in err.message:
        return None
    return (
        "misplaced-ampersand",
        "'&' was used outside an alignment environment (Tex sets plain text in a center environment).",
        "Write '\\&' for a literal ampersand, or use MathTex (align*) / an explicit array or tabular "
        "environment for aligned columns.",
    )


def rule_extra_tab(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "Extra alignment tab has been changed" not in err.message:
        return None
    return (
        "too-many-columns",
        "A row has more '&' separators than the environment has columns (cases takes 2 columns; "
        "matrix environments default to at most 10).",
        "Remove the extra '&', or use an environment with enough columns (array with an explicit column spec).",
    )


def rule_missing_dollar(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "Missing $ inserted" not in err.message:
        return None
    if has_escapes:
        return (
            "nonraw-string",
            "The TeX source contains control characters from Python escapes (for example \"\\f\" turned "
            "\\frac into a form feed plus 'rac'), so LaTeX sees broken input.",
            'Use raw strings for every LaTeX string: MathTex(r"\\frac{1}{2}").',
        )
    return (
        "math-in-text-mode",
        "Math-only syntax ('_', '^', \\frac, ...) appeared in text mode. Tex(...) is text mode; only "
        "MathTex(...) is math mode.",
        "Wrap the math in $...$ inside Tex, use MathTex for formulas, and write '\\_' for a literal underscore.",
    )


def rule_fontspec(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "fontspec Error" not in err.message:
        return None
    m = re.search(r'The font "(.+?)" cannot be found', err.message)
    font = m.group(1) if m else "the requested font"
    return (
        "font-not-found",
        f'XeTeX cannot find the font "{font}" (the name is wrong, or the font is not installed where XeTeX looks).',
        "Check the family name (fc-list : family), or use korean_tex_template() from manim_kit: it guards the "
        "font with \\IfFontExistsTF and falls back to kotex's default fonts; pass font=False to skip font selection.",
    )


def rule_double_script(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    m = re.search(r"Double (superscript|subscript)", err.message)
    if not m:
        return None
    return (
        "double-script",
        f"Two {m.group(1)}s were attached to the same base (x^2^3).",
        "Group explicitly: x^{2^3} or {x^2}^3. If the expression is split into parts, check that a part "
        "does not begin with '^' or '_' right after another script.",
    )


def rule_noalign(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if not re.search(r"Misplaced \\(noalign|omit)", err.message):
        return None
    return (
        "split-before-rule",
        "\\hline or \\multicolumn must come first in a table row, but a part boundary ('{{', a separate "
        "MathTex argument, or an isolated substring) inserted Manim's group marker in front of it.",
        "Keep the row break and the rule in the same piece (r\"a \\\\ \\hline b\"), and do not isolate "
        "\\hline / \\multicolumn.",
    )


def rule_env(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    m = re.search(r"\\begin\{(.+?)\} on input line \d+ ended by \\end\{(.+?)\}", err.message)
    if m:
        return (
            "unclosed-environment",
            f"\\begin{{{m.group(1)}}} was closed by \\end{{{m.group(2)}}}: an environment inside the "
            "expression is missing its \\end{...} (or the \\begin/\\end pair was split apart).",
            "Close every environment inside the same MathTex, and keep \\begin{...} ... \\end{...} balanced.",
        )
    m = re.search(r"Environment (\S+) undefined", err.message)
    if m:
        return (
            "undefined-environment",
            f"The environment '{m.group(1)}' does not exist in the current template.",
            "Check the name, or add the package that defines it to the TexTemplate preamble.",
        )
    return None


def rule_paragraph(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "Paragraph ended before" not in err.message and "Runaway argument" not in err.message:
        return None
    return (
        "blank-line-in-math",
        "A blank line (paragraph break) appeared inside a math environment or a command argument — "
        "typical for triple-quoted strings with an empty line, or an unbalanced '{'.",
        "Remove empty lines inside the LaTeX string (use '\\\\' for a new row) and check the braces.",
    )


def rule_braces(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if not re.search(r"Missing [{}] inserted|Extra \}, or forgotten|Too many \}'s|Extra \}", err.message):
        return None
    return (
        "brace-or-delimiter",
        "Braces or math delimiters do not balance at this point. Inside MathTex this is often a literal "
        "'$' (MathTex is already in math mode) or a brace group split across parts.",
        "Remove '$' from MathTex strings, and make each '{...}' open and close consistently (Manim pads "
        "unbalanced braces per part, which can move them to the wrong place).",
    )


def rule_hash(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "macro parameter character #" not in err.message:
        return None
    return (
        "unescaped-special-char",
        "'#' is a reserved TeX character.",
        "Escape reserved characters in text: \\#, \\%, \\&, \\_, \\$.",
    )


def rule_invalid_character(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    # XeTeX's wording for a control character in the input (pdfTeX says "Unicode character ^^H").
    if "invalid character" not in err.message or not has_escapes:
        return None
    return (
        "nonraw-string",
        "The TeX source contains a control character produced by a Python escape (\\b, \\f, \\a, \\v ...): "
        "the string is not raw, so e.g. \"\\beta\" became a backspace plus 'eta'.",
        'Use raw strings for every LaTeX string: MathTex(r"\\beta").',
    )


def rule_microtype(err: RawError, engine: str, has_escapes: bool) -> Optional[Tuple[str, str, str]]:
    if "microtype Error" not in err.message:
        return None
    return (
        "pdftex-only-preamble",
        "The preamble uses a pdfTeX-only microtype feature (\\DisableLigatures) under another engine — "
        "this happens when TexTemplateLibrary.default is reused with xelatex.",
        "Build the Korean template from a plain TexTemplate: korean_tex_template() / use_korean_tex() "
        "from manim_kit.",
    )


RULES: List[Rule] = [
    rule_unicode,
    rule_missing_file,
    rule_undefined_cs,
    rule_ampersand,
    rule_extra_tab,
    rule_missing_dollar,
    rule_fontspec,
    rule_double_script,
    rule_noalign,
    rule_env,
    rule_paragraph,
    rule_braces,
    rule_hash,
    rule_invalid_character,
    rule_microtype,
]

SECONDARY = ("Emergency stop", "Fatal error occurred", "==> Fatal error")


def diagnose(log_text: str, tex_source: Optional[str] = None, log_path: Optional[str] = None) -> Diagnosis:
    """Turn a TeX log (plus optional .tex source) into findings with cause and fix."""
    engine = detect_engine(log_text)
    notes, has_escapes = source_notes(tex_source)
    findings: List[Finding] = []
    seen = set()
    raw_errors = parse_errors(log_text)
    for err in raw_errors:
        if any(s in err.message for s in SECONDARY):
            continue
        matched: Optional[Tuple[str, str, str]] = None
        for rule in RULES:
            matched = rule(err, engine, has_escapes)
            if matched:
                break
        if matched is None:
            matched = (
                "unrecognized",
                "No specific rule matched this TeX error.",
                "Read the message and the context below; render the same expression alone with "
                "`manim -ql -s` to bisect it.",
            )
        key = (matched[0], err.message)
        if key in seen:
            continue
        seen.add(key)
        findings.append(Finding(matched[0], err.message, matched[1], matched[2], err.context[:6], err.line))
    if not findings:
        if raw_errors:
            notes.append("Only a fatal-stop message was found; the first real error may be earlier in the log.")
        else:
            notes.append(
                "LaTeX reported no '!' error in this log. If Manim still failed, the problem is after "
                "LaTeX: dvisvgm could not convert the output (see the notes above), or the log belongs "
                "to a different, successful compile."
            )
    return Diagnosis(log_path, engine, findings, notes)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


SKIPPED_SEARCH_DIRS = {"node_modules", "site-packages", "venv", "__pycache__"}
MAX_TEX_DIR_DEPTH = 4  # a Tex/ folder at most this many levels below the search root


def tex_log_candidates(root: Path) -> List[Path]:
    """Every *.log inside a ``Tex`` folder under ``root`` — only Manim's TeX cache folders, so
    unrelated logs are never picked up. Hidden folders, dependency folders, and anything nested
    deeper than ``MAX_TEX_DIR_DEPTH`` are not searched."""
    if root.name == "Tex":
        return [p for p in root.glob("*.log") if p.name not in IGNORED_LOG_NAMES]
    found: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        depth = len(Path(dirpath).relative_to(root).parts)
        if Path(dirpath).name == "Tex" and depth > 0:
            found.extend(Path(dirpath) / f for f in filenames if f.endswith(".log") and f not in IGNORED_LOG_NAMES)
            dirnames[:] = []
            continue
        if depth >= MAX_TEX_DIR_DEPTH:
            dirnames[:] = []
            continue
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIPPED_SEARCH_DIRS]
    return found


def find_latest_log(root: Path) -> Optional[Path]:
    """Newest Manim TeX log under ``root`` (a log file, a Tex dir, a media dir, or a project dir)."""
    if root.is_file():
        return root
    if not root.is_dir():
        return None
    candidates = tex_log_candidates(root)
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def diagnose_path(path: Path) -> Optional[Diagnosis]:
    log = find_latest_log(path)
    if log is None:
        return None
    log_text = log.read_text(encoding="utf-8", errors="replace")
    tex_file = log.with_suffix(".tex")
    tex_source = tex_file.read_text(encoding="utf-8", errors="replace") if tex_file.is_file() else None
    return diagnose(log_text, tex_source, str(log))


def format_report(d: Diagnosis) -> str:
    out: List[str] = []
    out.append(f"LaTeX log: {d.log_path or '(text)'}  [engine: {d.engine}]")
    if not d.findings:
        out.append("No LaTeX error block found.")
    for n, f in enumerate(d.findings, 1):
        where = f" (source line {f.line})" if f.line else ""
        out.append("")
        out.append(f"{n}. ! {f.message}{where}")
        for line in f.context[:4]:
            if line.strip():
                out.append(f"     | {line.rstrip()}")
        out.append(f"   rule : {f.rule}")
        out.append(f"   cause: {f.cause}")
        out.append(f"   fix  : {f.fix}")
    if d.notes:
        out.append("")
        for note in d.notes:
            out.append(f"note: {note}")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# --wrap: run a command (the manim CLI) and explain a LaTeX failure afterwards
# ---------------------------------------------------------------------------


def media_dir_for(command: List[str], cwd: Path) -> Path:
    """Where the wrapped manim run keeps its media: --media_dir, else ./manim.cfg [CLI], else ./media."""
    for idx, arg in enumerate(command):
        if arg == "--media_dir" and idx + 1 < len(command):
            return (cwd / command[idx + 1]).resolve()
        if arg.startswith("--media_dir="):
            return (cwd / arg.split("=", 1)[1]).resolve()
    cfg_file = cwd / "manim.cfg"
    if cfg_file.is_file():
        parser = configparser.ConfigParser(interpolation=None)
        try:
            parser.read(cfg_file, encoding="utf-8")
            value = parser.get("CLI", "media_dir", fallback="")
        except configparser.Error:
            value = ""
        if value.strip():
            return (cwd / value.strip()).resolve()
    return (cwd / "media").resolve()


def fresh_tex_logs(media_dir: Path, since: float) -> List[Path]:
    """LaTeX logs written during the run (Manim deletes the log of a successful compile)."""
    tex_dir = media_dir / "Tex"
    if not tex_dir.is_dir():
        return []
    logs = [p for p in tex_dir.glob("*.log") if p.name not in IGNORED_LOG_NAMES and p.stat().st_mtime >= since]
    return sorted(logs, key=lambda p: p.stat().st_mtime, reverse=True)


def _terminal_delivers_sigint() -> bool:
    """True when Ctrl-C reaches the child directly (it shares our foreground process group)."""
    try:
        return os.isatty(0) and os.tcgetpgrp(0) == os.getpgrp()
    except (AttributeError, OSError):
        return False


def run_and_diagnose(command: List[str]) -> int:
    """Run ``command`` with inherited stdio, forward termination signals to it, and after a
    non-zero exit print the diagnosis of any LaTeX log the run left behind (to stderr).

    Returns the command's exit status. If the command was killed by a signal, this process
    ends by the same signal so the caller sees exactly what it would have seen without us.
    """
    started = time.time() - 2.0  # filesystem timestamps can be coarse
    cwd = Path.cwd()
    try:
        proc = subprocess.Popen(command)
    except OSError as exc:
        print(f"tex_doctor --wrap: cannot run {command[0]!r}: {exc}", file=sys.stderr)
        return 127

    def forward(signum, _frame):
        if signum == signal.SIGINT and _terminal_delivers_sigint():
            return  # the terminal already sent Ctrl-C to the child; a second SIGINT would cut its cleanup short
        try:
            proc.send_signal(signum)
        except (ProcessLookupError, OSError):
            pass

    forwarded = [sig for sig in (signal.SIGINT, signal.SIGTERM, getattr(signal, "SIGHUP", None)) if sig is not None]
    previous = {sig: signal.signal(sig, forward) for sig in forwarded}
    try:
        returncode = proc.wait()
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)

    if returncode < 0:  # killed by a signal: die the same way
        try:
            signal.signal(-returncode, signal.SIG_DFL)
            os.kill(os.getpid(), -returncode)
        except (OSError, ValueError):
            pass
        return 128 - returncode
    if returncode == 0:
        return 0

    logs = fresh_tex_logs(media_dir_for(command, cwd), started)
    if logs:
        diagnosis = diagnose_path(logs[0])
        if diagnosis is not None:
            print("", file=sys.stderr)
            print("── tex_doctor: this run left a LaTeX log behind ──", file=sys.stderr)
            print(format_report(diagnosis), file=sys.stderr)
            if len(logs) > 1:
                print(f"({len(logs) - 1} more LaTeX log(s) from this run in {logs[0].parent})", file=sys.stderr)
            print("(set MANIM_TEX_DOCTOR=0 to turn this summary off)", file=sys.stderr)
    return returncode


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "--wrap":
        command = argv[1:]
        if command and command[0] == "--":
            command = command[1:]
        if not command:
            print("tex_doctor --wrap: no command given (usage: --wrap -- <command> [args...])", file=sys.stderr)
            return 2
        return run_and_diagnose(command)

    parser = argparse.ArgumentParser(description="Explain a failed Manim LaTeX compile from its log.")
    parser.add_argument("path", nargs="?", default=".", help="log file, media dir, or project dir (default: .)")
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    diagnosis = diagnose_path(Path(args.path))
    if diagnosis is None:
        print(
            f"No Manim TeX log found under {args.path!r}. Pass the path from Manim's error message "
            "(\"... the log file: <path>\") or your media directory.",
            file=sys.stderr,
        )
        return 2
    if args.json:
        print(json.dumps(asdict(diagnosis), ensure_ascii=False, indent=2))
    else:
        print(format_report(diagnosis))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
