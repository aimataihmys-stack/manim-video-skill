"""Reusable Korean & math-education helper kit for Manim CE v0.20.1–v0.22 (verified on v0.22.1).

Importing the kit
-----------------
The kit is one self-contained file. Pick ONE of these and use the same import everywhere:

1. Launch through ``scripts/run_manim.sh`` — it puts ``<skill>/lib`` on ``PYTHONPATH``::

       from manim_kit import korean_text, caption_card, use_korean_tex

2. Copy the file next to your scene script (self-contained project)::

       cp "$SKILL_DIR/lib/manim_kit.py" ./manim_kit.py

3. Add the folder yourself when running plain ``manim``::

       import sys; sys.path.insert(0, "/path/to/manim-video/lib")

The pre-2.1 spelling ``lib.manim_kit`` (skill root on ``sys.path``) still imports for older
scripts, but ``lib`` is a common package name and may collide with a project's own ``lib``.

Provides
--------
- Palettes (dark, classic, light, colorblind-safe) and a process-wide default palette
- Cached Korean / monospace Pango font detection
- XeLaTeX + kotex template whose Hangul font follows the Pango font (``use_korean_tex``),
  and ``ko_mathtex`` which keeps Hangul inside formulas from silently vanishing
- MathTex helpers that respect the v0.20.1+ splitting rules (``split_mathtex``,
  ``color_mathtex``, ``tex_match_report``, ``lint_double_braces``)
- ``check_layout``: off-frame / margin / overlap / empty-text checks to call inside a scene
  (``unpack_groups`` turns a group of labels into the labels themselves)
- ``read_srt`` / ``add_narration``: put a narration clip and its subtitles on the timeline
- Classroom UI mobjects (``caption_card``, ``info_card``, ``label_box``, ``korean_bullet_list``)
- Coordinate-geometry helpers (``make_math_plane``, ``clip_x_for_card``,
  ``right_angle_marker``, ``slope_triangle``, ``point_with_label``)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable, Mapping, Sequence

import numpy as np
from manim import (
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    RIGHT,
    UP,
    Dot,
    FadeOut,
    Group,
    Line,
    ManimColor,
    MarkupText,
    MathTex,
    Mobject,
    NumberPlane,
    Polygon,
    RoundedRectangle,
    Scene,
    SingleStringMathTex,
    Tex,
    TexTemplate,
    Text,
    VGroup,
    VMobject,
    config,
    logger,
)

try:
    import manimpango
except Exception:  # pragma: no cover
    manimpango = None

try:  # Manim CE >= 0.20
    from manim.mobject.text.tex_mobject import MathTexPart
except Exception:  # pragma: no cover
    MathTexPart = None

__version__ = "2.1.0"

__all__ = [
    "Palette",
    "DEEP_NAVY",
    "CLASSIC_3B1B",
    "BRIGHT_WHITEBOARD",
    "OKABE_ITO",
    "get_default_palette",
    "set_default_palette",
    "KOREAN_FONT_CANDIDATES",
    "MONO_FONT_CANDIDATES",
    "installed_fonts",
    "refresh_font_cache",
    "pick_font",
    "pick_korean_font",
    "pick_mono_font",
    "MIN_MANIM_VERSION",
    "VERIFIED_MANIM_VERSION",
    "manim_version_status",
    "KoreanTexUnavailable",
    "HangulDroppedError",
    "TEX_PANGO_SIZE_RATIO",
    "tex_font_size",
    "korean_tex_status",
    "has_xelatex_kotex",
    "korean_tex_template",
    "use_korean_tex",
    "count_hangul",
    "wrap_hangul_in_text",
    "ko_mathtex",
    "MathTexSplitError",
    "TexMatchReport",
    "lint_double_braces",
    "isolation_cuts",
    "mathtex_parts",
    "assert_mathtex_parts",
    "split_mathtex",
    "color_mathtex",
    "tex_match_report",
    "clamp_to_width",
    "korean_text",
    "caption_card",
    "label_box",
    "info_card",
    "korean_bullet_list",
    "make_math_plane",
    "clip_x_for_card",
    "right_angle_marker",
    "point_with_label",
    "slope_triangle",
    "safe_fadeout",
    "LayoutIssue",
    "LayoutError",
    "check_layout",
    "unpack_groups",
    "SrtCue",
    "read_srt",
    "add_narration",
]


# ---------------------------------------------------------------------------
# Manim version policy
# ---------------------------------------------------------------------------

MIN_MANIM_VERSION = "0.20.1"  # MathTex splitting rules this kit and the docs assume start here
VERIFIED_MANIM_VERSION = "0.22.1"  # every doc example and test was executed against this release


def manim_version_status(version: str | None = None) -> tuple[str, str]:
    """Classify a Manim CE version against what this skill was verified on.

    Returns ``(status, message)`` with status one of ``"ok"`` (0.20.1 up to the verified
    minor series), ``"too_old"``, ``"prerelease"``, ``"newer"`` (a stable release after
    the verified series), or ``"unknown"``. ``version=None`` reads the installed Manim.
    """
    if version is None:
        import manim

        version = manim.__version__
    match = re.match(r"^(\d+)\.(\d+)(?:\.(\d+))?(.*)$", version.strip())
    if not match:
        return "unknown", f"Cannot read Manim version {version!r}."
    numbers = (int(match.group(1)), int(match.group(2)), int(match.group(3) or 0))
    suffix = match.group(4)
    minimum = tuple(int(x) for x in MIN_MANIM_VERSION.split("."))
    verified = tuple(int(x) for x in VERIFIED_MANIM_VERSION.split("."))
    if re.search(r"(a|b|rc|dev)\d*", suffix):
        return "prerelease", (
            f"Manim {version} is a pre-release; this skill is verified on {VERIFIED_MANIM_VERSION}. "
            f"Pin a stable release with MANIM_VERSION={VERIFIED_MANIM_VERSION}."
        )
    if numbers < minimum:
        return "too_old", (
            f"Manim {version} is older than {MIN_MANIM_VERSION}: MathTex splitting, set_color_by_tex and "
            "substrings_to_isolate behave differently there (see references/equations.md, Version Notes). "
            f"Use MANIM_VERSION={VERIFIED_MANIM_VERSION}."
        )
    if numbers[:2] > verified[:2]:
        return "newer", (
            f"Manim {version} is newer than the verified {VERIFIED_MANIM_VERSION}; run "
            "`python3 tests/verify_skill.py --snippets` before trusting the documented behavior."
        )
    return "ok", f"Manim {version} is within the supported range ({MIN_MANIM_VERSION} to {VERIFIED_MANIM_VERSION})."


# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------


def _luminance(color: str) -> float:
    """Relative luminance (0 = black, 1 = white) of any Manim-parsable color."""
    r, g, b = (float(c) for c in ManimColor(color).to_rgb())

    def lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(a: str, b: str) -> float:
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


@dataclass(frozen=True)
class Palette:
    """Semantic color roles shared by every helper in this kit.

    ``caption_text`` is the text color on top of ``caption_bg``. Leave it ``None`` in a
    custom palette to pick whichever of ``text`` / ``bg`` contrasts more with ``caption_bg``.
    """

    bg: str
    grid: str
    axis: str
    panel: str
    panel_border: str
    text: str
    muted: str
    primary: str
    secondary: str
    accent: str
    run_color: str
    rise_color: str
    highlight: str
    purple: str
    caption_bg: str
    caption_text: str | None = None

    @property
    def caption_fg(self) -> str:
        """Readable text color for the caption bar."""
        if self.caption_text:
            return self.caption_text
        return max((self.text, self.bg), key=lambda c: _contrast(c, self.caption_bg))


DEEP_NAVY = Palette(
    bg="#0F1422",
    grid="#2A354A",
    axis="#D5DFEF",
    panel="#182033",
    panel_border="#4CC9F0",
    text="#F4F7FB",
    muted="#AAB7C8",
    primary="#4CC9F0",
    secondary="#80ED99",
    accent="#FFD166",
    run_color="#F9A03F",
    rise_color="#80ED99",
    highlight="#FF6B9A",
    purple="#B388FF",
    caption_bg="#000000",
    caption_text="#F4F7FB",
)

CLASSIC_3B1B = Palette(
    bg="#1C1C1C",
    grid="#374151",
    axis="#E5E7EB",
    panel="#262626",
    panel_border="#58C4DD",
    text="#FFFFFF",
    muted="#9CA3AF",
    primary="#58C4DD",
    secondary="#83C167",
    accent="#FFFF00",
    run_color="#F59E0B",
    rise_color="#83C167",
    highlight="#FC6255",
    purple="#C084FC",
    caption_bg="#000000",
    caption_text="#FFFFFF",
)

BRIGHT_WHITEBOARD = Palette(
    bg="#F8FAFC",
    grid="#CBD5E1",
    axis="#334155",
    panel="#FFFFFF",
    panel_border="#94A3B8",
    text="#0F172A",
    muted="#475569",
    primary="#1D4ED8",
    secondary="#0F766E",
    accent="#D97706",
    run_color="#C2410C",
    rise_color="#0F766E",
    highlight="#BE123C",
    purple="#6D28D9",
    caption_bg="#0F172A",
    caption_text="#F8FAFC",
)

OKABE_ITO = Palette(
    bg="#12161F",
    grid="#2A3345",
    axis="#E2E8F0",
    panel="#1B2230",
    panel_border="#56B4E9",
    text="#F8FAFC",
    muted="#94A3B8",
    primary="#56B4E9",
    secondary="#009E73",
    accent="#F0E442",
    run_color="#E69F00",
    rise_color="#009E73",
    highlight="#D55E00",
    purple="#CC79A7",
    caption_bg="#000000",
    caption_text="#F8FAFC",
)

_default_palette: Palette = DEEP_NAVY


def get_default_palette() -> Palette:
    """Palette used by helpers when no ``palette=`` (or explicit color) is passed."""
    return _default_palette


def set_default_palette(palette: Palette) -> Palette:
    """Set the palette every helper falls back to; returns the previous one.

    Call once at the top of a scene file (e.g. ``set_default_palette(BRIGHT_WHITEBOARD)``)
    instead of threading ``palette=`` through every helper call.
    """
    global _default_palette
    if not isinstance(palette, Palette):
        raise TypeError(f"set_default_palette() expects a Palette, got {type(palette).__name__}")
    previous = _default_palette
    _default_palette = palette
    return previous


def _pal(palette: Palette | None) -> Palette:
    return _default_palette if palette is None else palette


# ---------------------------------------------------------------------------
# Fonts (Pango)
# ---------------------------------------------------------------------------

KOREAN_FONT_CANDIDATES: tuple[str, ...] = (
    "Pretendard",
    "Apple SD Gothic Neo",
    "Noto Sans CJK KR",
    "Noto Sans KR",
    "NanumGothic",
    "Malgun Gothic",
    "AppleGothic",
)

MONO_FONT_CANDIDATES: tuple[str, ...] = (
    "JetBrains Mono",
    "D2Coding",
    "SF Mono",
    "Menlo",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Courier New",
)


@lru_cache(maxsize=1)
def installed_fonts() -> frozenset[str]:
    """Font families Pango can see. Read once per process; see ``refresh_font_cache()``."""
    if manimpango is None:
        return frozenset()
    try:
        return frozenset(manimpango.list_fonts())
    except Exception:
        return frozenset()


# Backward-compatible private alias (pre-2.1 name).
_installed_fonts = installed_fonts


def refresh_font_cache() -> None:
    """Forget the cached font list (call after installing or registering a font mid-process)."""
    installed_fonts.cache_clear()


def pick_font(candidates: Sequence[str], fallback: str = "") -> str:
    installed = installed_fonts()
    for name in candidates:
        if name in installed:
            return name
    return fallback


def pick_korean_font(fallback: str = "Apple SD Gothic Neo") -> str:
    return pick_font(KOREAN_FONT_CANDIDATES, fallback=fallback)


def pick_mono_font(fallback: str = "Menlo") -> str:
    return pick_font(MONO_FONT_CANDIDATES, fallback=fallback)


# ---------------------------------------------------------------------------
# Korean LaTeX (XeLaTeX + kotex)
# ---------------------------------------------------------------------------

# Measured on Manim CE 0.22.1 (macOS, Pretendard / Apple SD Gothic Neo / AppleGothic):
# Pango ``Text(s, font=F, font_size=N)`` is this many times larger than kotex
# ``Tex(s, font_size=N)`` set in the same font F. Multiply the Tex font_size by it
# when Hangul from both pipelines must look the same size on screen.
TEX_PANGO_SIZE_RATIO = 1.338



def tex_font_size(pango_font_size: float) -> float:
    """``font_size`` for a kotex ``Tex`` whose Hangul should look as large as Pango ``Text(font_size=...)``."""
    return float(pango_font_size) * TEX_PANGO_SIZE_RATIO


_TEX_FONT_NAME_FORBIDDEN = set("{}\\%#$&^_~")


class KoreanTexUnavailable(RuntimeError):
    """Raised when XeLaTeX + kotex is required but not installed."""


@lru_cache(maxsize=1)
def korean_tex_status() -> tuple[bool, str]:
    """Return ``(available, detail)`` for the XeLaTeX + kotex toolchain.

    ``detail`` is the kotex.sty path when available, otherwise what is missing
    (xelatex, kpsewhich, kotex.sty, or the XeTeX backend xetexko.sty).
    Cached per process; call ``korean_tex_status.cache_clear()`` after installing TeX packages.
    """
    if shutil.which("xelatex") is None:
        return False, "xelatex is not on PATH"
    kpsewhich = shutil.which("kpsewhich")
    if kpsewhich is None:
        return False, "kpsewhich is not on PATH, so kotex.sty cannot be located"
    # kotex.sty (TeX Live package cjk-ko) only dispatches to an engine backend; under XeLaTeX
    # that backend is xetexko.sty (package xetexko), which can be missing on a minimal install.
    found: list[str] = []
    for sty, package in (("kotex.sty", "cjk-ko"), ("xetexko.sty", "xetexko")):
        try:
            proc = subprocess.run([kpsewhich, sty], capture_output=True, text=True, timeout=30)
        except (OSError, subprocess.SubprocessError) as exc:
            return False, f"kpsewhich failed: {exc}"
        path = proc.stdout.strip()
        if proc.returncode != 0 or not path:
            return False, f"{sty} is not installed in this TeX distribution (TeX Live package: {package})"
        found.append(path)
    return True, found[0]


def has_xelatex_kotex() -> bool:
    return korean_tex_status()[0]


def _checked_tex_font_name(name: object) -> str:
    font = str(name).strip()
    bad = sorted(set(font) & _TEX_FONT_NAME_FORBIDDEN)
    if bad:
        raise ValueError(f"Font name {font!r} contains characters TeX cannot take in a font name: {bad}")
    return font


def korean_tex_template(
    font: str | bool | None = None,
    *,
    sans: str | bool = True,
    preamble: Sequence[str] = (),
) -> TexTemplate:
    r"""Return a ``TexTemplate`` for Korean via XeLaTeX + kotex.

    font
        Hangul font for normal text (``\setmainhangulfont``). ``None`` (default): the same
        family ``pick_korean_font()`` gives Pango ``Text``, but only if Pango reports it as
        installed. A string: that family. ``False``: kotex's own default (UnBatang, serif).
    sans
        Hangul font for ``\textsf`` (``\setsanshangulfont``). ``True`` (default): the same
        family as ``font``. A string: that family. ``False``: kotex's default (UnDotum).
    preamble
        Extra preamble lines appended after the kotex setup.

    Every font line is wrapped in ``\IfFontExistsTF`` — a family XeTeX cannot find falls
    back to the kotex default instead of failing the compile with a fontspec error.
    The template starts from a plain ``TexTemplate``; do not graft xelatex onto
    ``TexTemplateLibrary.default`` (its pdfTeX-only ``\DisableLigatures`` line fails).

    This only builds the template. Use ``use_korean_tex()`` to check the toolchain and
    install it into ``config.tex_template`` in one step.
    """
    tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
    tpl.add_to_preamble(r"\usepackage{kotex}")

    if font is None or font is True:
        main_font = pick_font(KOREAN_FONT_CANDIDATES, fallback="")
    elif font is False:
        main_font = ""
    else:
        main_font = _checked_tex_font_name(font)

    if sans is True:
        sans_font = main_font
    elif sans is False or sans is None:
        sans_font = ""
    else:
        sans_font = _checked_tex_font_name(sans)

    if main_font:
        tpl.add_to_preamble(r"\IfFontExistsTF{%(f)s}{\setmainhangulfont{%(f)s}}{}" % {"f": main_font})
    if sans_font:
        tpl.add_to_preamble(r"\IfFontExistsTF{%(f)s}{\setsanshangulfont{%(f)s}}{}" % {"f": sans_font})
    for line in preamble:
        tpl.add_to_preamble(line)
    return tpl


def use_korean_tex(font: str | bool | None = None, *, sans: str | bool = True, required: bool = True) -> bool:
    """Switch ``config.tex_template`` to XeLaTeX + kotex if the toolchain exists.

    Returns ``True`` when Korean LaTeX is now active. When xelatex or kotex is missing:
    ``required=True`` raises ``KoreanTexUnavailable`` with install steps and the Pango
    alternative; ``required=False`` logs a warning, leaves the template untouched, and
    returns ``False`` so the scene can branch to ``Text``::

        if use_korean_tex(required=False):
            label = Tex(r"기울기 $m$")
        else:
            label = VGroup(korean_text("기울기"), MathTex("m")).arrange(RIGHT, buff=0.2)
    """
    available, detail = korean_tex_status()
    if not available:
        message = (
            f"Korean LaTeX is unavailable: {detail}. "
            "Install XeLaTeX + kotex (TeX Live: `tlmgr install collection-langkorean xetexko`), "
            "or keep Korean out of LaTeX: use Pango `Text` / `korean_text(...)` for prose and "
            "combine it with `MathTex` in a `VGroup` (brace.put_at_tip(Text(...)), "
            "korean_bullet_list(...), axes.get_x_axis_label(Text(...)))."
        )
        if required:
            raise KoreanTexUnavailable(message)
        logger.warning(message)
        return False
    config.tex_template = korean_tex_template(font, sans=sans)
    return True


# ---------------------------------------------------------------------------
# Hangul inside formulas
# ---------------------------------------------------------------------------

_HANGUL_CLASS = "\u1100-\u11FF\u3130-\u318F\uA960-\uA97F\uAC00-\uD7A3\uD7B0-\uD7FF"
_HANGUL_CHAR = re.compile(f"[{_HANGUL_CLASS}]")
_HANGUL_RUN = re.compile(f"[{_HANGUL_CLASS}]+(?:[ \\t]+[{_HANGUL_CLASS}]+)*")
# Commands whose braced argument is typeset in text mode (where kotex can set Hangul).
_TEXT_MODE_COMMANDS = frozenset(
    {"text", "textrm", "textbf", "textit", "textsf", "texttt", "textnormal", "textup", "textsl", "textsc",
     "mbox", "hbox", "intertext", "shortintertext", "tag"}
)


class HangulDroppedError(ValueError):
    """Hangul in a formula compiled without error but produced no glyphs."""


def count_hangul(text: str) -> int:
    """Number of Hangul characters (syllables and jamo) in ``text``."""
    return len(_HANGUL_CHAR.findall(text))


def _scan_math_tex(tex: str):
    """Yield ``(kind, start, end)`` for a math-mode TeX string, kind in
    ``"text_group"`` (a whole ``\\text{...}``-like command) or ``"math_hangul"`` (a Hangul run in math mode)."""
    i, n = 0, len(tex)
    while i < n:
        ch = tex[i]
        if ch == "\\":
            m = re.match(r"\\([A-Za-z]+)\*?[ \t]*", tex[i:])
            if not m:  # escaped symbol such as \{ \} \\ \$
                i += 2
                continue
            j = i + m.end()
            if m.group(1) in _TEXT_MODE_COMMANDS and j < n and tex[j] == "{":
                depth, k = 0, j
                while k < n:
                    if tex[k] == "\\":
                        k += 2
                        continue
                    if tex[k] == "{":
                        depth += 1
                    elif tex[k] == "}":
                        depth -= 1
                        if depth == 0:
                            break
                    k += 1
                yield "text_group", i, min(k + 1, n)
                i = min(k + 1, n)
                continue
            i += len(m.group(0)) if m.group(0) else 1
            continue
        m = _HANGUL_RUN.match(tex, i)
        if m:
            yield "math_hangul", m.start(), m.end()
            i = m.end()
            continue
        i += 1


def wrap_hangul_in_text(math_tex: str) -> str:
    r"""Wrap every run of Hangul that sits in math mode in ``\text{...}``.

    kotex typesets Hangul only in text mode: ``MathTex(r"기울기 = m")`` compiles and renders no
    Hangul at all. This turns it into ``\text{기울기} = m``. Hangul already inside ``\text{...}``,
    ``\textbf{...}``, ``\mbox{...}`` and the like is left untouched. For MathTex strings only —
    ``Tex(...)`` is text mode already.
    """
    out: list[str] = []
    last = 0
    for kind, start, end in _scan_math_tex(math_tex):
        if kind == "math_hangul":
            out.append(math_tex[last:start])
            out.append(r"\text{" + math_tex[start:end] + "}")
            last = end
    out.append(math_tex[last:])
    return "".join(out)


def _hangul_text_groups(math_tex: str) -> list[str]:
    return [math_tex[a:b] for kind, a, b in _scan_math_tex(math_tex) if kind == "text_group" and count_hangul(math_tex[a:b])]


def ko_mathtex(*tex_strings: str, check: bool = True, **kwargs) -> MathTex:
    r"""``MathTex`` for formulas that contain Korean: Hangul is wrapped in ``\text{...}`` and
    then verified to have actually produced glyphs.

    Needs a Korean template — call ``use_korean_tex()`` first or pass ``tex_template=``.
    With the default pdflatex template this raises ``KoreanTexUnavailable`` right away
    instead of the long LaTeX Unicode error. With ``check=True`` (default) each Hangul text
    group is tagged (as an isolated substring, which adds no parts) and
    ``HangulDroppedError`` is raised if a group rendered fewer glyphs than it has Hangul
    characters — the silent failure of a template without kotex or of a missing font.

    The parts carry the wrapped strings: the argument ``"세로"`` becomes the part
    ``r"\text{세로}"``, and that is the key for ``color_mathtex``, ``set_color_by_tex`` and
    ``TransformMatchingTex`` (``wrap_hangul_in_text("세로")`` gives it).
    """
    wrapped = [wrap_hangul_in_text(s) if isinstance(s, str) else s for s in tex_strings]
    groups = _unique(g for s in wrapped if isinstance(s, str) for g in _hangul_text_groups(s))
    if groups:
        template = kwargs.get("tex_template") or config.tex_template
        if getattr(template, "tex_compiler", "latex") in ("latex", "pdflatex"):
            raise KoreanTexUnavailable(
                "This formula contains Hangul but the active TeX template uses pdflatex, which cannot "
                "typeset it. Call use_korean_tex() first (or pass tex_template=korean_tex_template()), "
                "or keep the Korean part in a Pango Text next to the MathTex."
            )
    _refuse_isolation_cuts([s for s in wrapped if isinstance(s, str)], kwargs)
    if check and groups:
        isolate = list(kwargs.pop("substrings_to_isolate", None) or [])
        kwargs["substrings_to_isolate"] = isolate + [g for g in groups if g not in isolate]
    mobject = MathTex(*wrapped, **kwargs)
    if check and groups:
        dropped = _dropped_hangul_groups(mobject, groups)
        if dropped:
            details = ", ".join(f"{tex!r} -> {paths} glyph(s)" for tex, paths in dropped)
            raise HangulDroppedError(
                f"Hangul compiled without error but did not render: {details}. The template has no working "
                "Hangul font (xelatex without kotex, or a font kotex cannot use). Use use_korean_tex()."
            )
    return mobject


def _math_mode_hangul(mobject: Mobject) -> int:
    """Hangul characters a Tex-like mobject carries in math mode outside ``\\text{...}``.

    kotex does not typeset those: they compile and draw nothing. For ``MathTex`` the whole
    source is math; for ``Tex`` (text mode) only the ``$...$`` / ``\\(...\\)`` stretches are.
    """
    source = str(getattr(mobject, "tex_string", "") or "")
    if isinstance(mobject, Tex):
        segments = re.findall(r"(?<!\\)\$(.+?)(?<!\\)\$", source, flags=re.DOTALL)
        segments += re.findall(r"\\\((.+?)\\\)", source, flags=re.DOTALL)
    else:
        segments = [source]
    return sum(
        count_hangul(segment[start:end])
        for segment in segments
        for kind, start, end in _scan_math_tex(segment)
        if kind == "math_hangul"
    )


def _dropped_hangul_groups(mobject: MathTex, groups: Sequence[str]) -> list[tuple[str, int]]:
    matched = getattr(mobject, "matched_strings_and_ids", None)
    lookup = getattr(mobject, "id_to_vgroup_dict", None)
    if matched is None or lookup is None:
        return []  # Manim < 0.20: nothing to inspect
    dropped: list[tuple[str, int]] = []
    for tex, match_id in matched:
        if tex not in groups or match_id not in lookup:
            continue
        paths = len(lookup[match_id].family_members_with_points())
        if paths < count_hangul(tex):
            dropped.append((tex, paths))
    return dropped


# ---------------------------------------------------------------------------
# MathTex helpers (Manim CE >= 0.20.1 splitting rules)
# ---------------------------------------------------------------------------


class MathTexSplitError(ValueError):
    """A MathTex was not split or matched the way the caller intended."""


def lint_double_braces(tex: str) -> list[str]:
    r"""Report ``{{`` that will NOT open a Manim group, plus groups left unclosed.

    Manim CE >= 0.20.1 opens a ``{{ ... }}`` group only when ``{{`` is at the very start of
    the string or directly after whitespace. ``\frac{{{b}}}{a}``, ``({{C}}`` and
    ``{{m}}{{c^2}}`` therefore stay unsplit without any error. Returns one message per
    problem; an empty list means every ``{{`` opens a group.
    """
    problems: list[str] = []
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
                problems.append(
                    f"'{{{{' at index {i} follows {tex[i - 1]!r}, so it does not open a group "
                    "(put a space before it, or pass the pieces as separate MathTex arguments)"
                )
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
    if inside:
        problems.append("a '{{' group is never closed with '}}'")
    return problems


def _control_sequences(tex: str) -> list[tuple[int, int, str]]:
    r"""(start, end, text) of every command: control words (``\frac``) and control symbols (``\,``, ``\\``)."""
    spans: list[tuple[int, int, str]] = []
    i, n = 0, len(tex)
    while i < n:
        if tex[i] != "\\":
            i += 1
            continue
        m = re.match(r"\\[A-Za-z@]+", tex[i:])
        end = i + m.end() if m else min(i + 2, n)
        spans.append((i, end, tex[i:end]))
        i = end
    return spans


def isolation_cuts(tex: str, keys: Iterable[str]) -> list[tuple[str, str]]:
    r"""``(key, command)`` pairs for isolation keys that would cut a command in ``tex``.

    ``substrings_to_isolate`` and ``tex_to_color_map`` keys are plain substrings: Manim wraps
    every occurrence, including the ``a`` inside ``\frac``, the ``t`` inside ``\text`` or the
    comma of ``\,``, and the formula then fails to compile. A key that is the start of a longer
    command is worse: ``\in`` splits ``\infty`` into ``\in`` + ``fty``, which compiles and draws
    a different formula. This walks the string the way Manim does (earliest match first, the
    longer key on a tie) and reports the matches whose edge falls inside a command.

    An empty list means no command is cut. It does not vouch for keys that separate a command
    from its arguments (``\frac{a}`` as a key), which fail to compile as well.
    """
    keys = [key for key in keys if key]
    words = _control_sequences(tex)
    found: list[tuple[str, str]] = []
    position = 0
    while keys and position < len(tex):
        best: tuple[int, str] | None = None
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


def _refuse_isolation_cuts(parts: Sequence[str], kwargs: Mapping[str, object]) -> None:
    keys = list(kwargs.get("substrings_to_isolate") or []) + list((kwargs.get("tex_to_color_map") or {}).keys())
    keys = [key for key in keys if isinstance(key, str)]
    for part in parts:
        if not isinstance(part, str):
            continue
        cuts = isolation_cuts(part, keys)
        if cuts:
            key, word = cuts[0]
            raise MathTexSplitError(
                f"The isolation key {key!r} would cut the command {word} in {part!r}: substrings_to_isolate / "
                "tex_to_color_map keys are plain substrings and also match inside command names, which breaks "
                "the LaTeX compile or silently draws a different formula. Drop the key; when the terms are "
                "already separate parts, color them after building with color_mathtex(eq, {...}) (exact parts "
                "only) instead of tex_to_color_map."
            )


def _tex_parts(mobject: Mobject) -> list[Mobject]:
    """Top-level TeX parts, with the same rules ``TransformMatchingTex`` applies.

    Group / VGroup wrappers are looked through; everything else must be a MathTex / Tex whose
    submobjects are ``MathTexPart``s. A ``Text``, a ``SingleStringMathTex`` (glyphs, no parts) or a
    slice of parts makes ``TransformMatchingTex`` fail with a bare ``AssertionError`` (an
    ``AttributeError`` on Manim 0.20.1); here it is a
    ``MathTexSplitError`` that says why.
    """
    if isinstance(mobject, (Group, VGroup)):
        return [part for sub in mobject.submobjects for part in _tex_parts(sub)]
    kind = type(mobject).__name__
    if not hasattr(mobject, "tex_string"):
        raise MathTexSplitError(
            f"{kind} is not a MathTex / Tex mobject, so it has no TeX parts "
            "(TransformMatchingTex fails on it too; use TransformMatchingShapes or keep it out of the group)."
        )
    parts = list(mobject.submobjects)
    if MathTexPart is not None and any(not isinstance(part, MathTexPart) for part in parts):
        raise MathTexSplitError(
            f"{kind}({getattr(mobject, 'tex_string', '')!r}) has glyphs but no TeX parts "
            "(a SingleStringMathTex, or a single part taken out of a MathTex). TransformMatchingTex needs whole "
            "MathTex / Tex mobjects and fails on this input too."
        )
    return parts


def mathtex_parts(mobject: Mobject) -> list[str]:
    """``tex_string`` of every top-level part — exactly the keys ``TransformMatchingTex`` matches on."""
    return [getattr(part, "tex_string", "") for part in _tex_parts(mobject)]


def assert_mathtex_parts(mobject: Mobject, expected: Sequence[str]) -> Mobject:
    """Raise ``MathTexSplitError`` unless the top-level parts equal ``expected``; returns the mobject."""
    got = mathtex_parts(mobject)
    want = list(expected)
    if got != want:
        raise MathTexSplitError(
            f"MathTex parts differ from what was intended.\n  expected: {want}\n  actual:   {got}\n"
            "Hint: '{{' only opens a group at the start of the string or after a space, text between "
            "groups keeps its spaces (' + '), and substrings_to_isolate / tex_to_color_map never add parts."
        )
    return mobject


def _tex_keys(mobject: MathTex) -> list[str]:
    """Strings that ``set_color_by_tex`` / ``tex_to_color_map`` can match exactly."""
    matched = getattr(mobject, "matched_strings_and_ids", None)
    if matched is not None:
        return [tex for tex, _ in matched]
    return mathtex_parts(mobject)


def split_mathtex(*parts: str, **kwargs) -> MathTex:
    r"""Build a ``MathTex`` in which every positional argument is exactly one part.

    ``split_mathtex("a^2", "+", "b^2", "=", "c^2")`` is ``MathTex(...)`` plus verification:
    it raises ``MathTexSplitError`` instead of silently producing a different split when an
    argument is empty, contains ``{{`` (which Manim may or may not split further), or when
    a ``tex_to_color_map`` / ``substrings_to_isolate`` entry matches nothing, or when such an
    entry would cut a command name in one of the pieces (``"a"`` inside ``\frac{`` — refused
    before LaTeX runs; color separate parts with ``color_mathtex`` afterwards instead).
    Pieces may cut through braces — ``split_mathtex(r"\frac{", "2", "}{", "4", "}")`` is fine.
    """
    for index, part in enumerate(parts):
        if not isinstance(part, str):
            raise MathTexSplitError(f"argument {index} is {type(part).__name__}, expected str")
        if part == "":
            raise MathTexSplitError(f"argument {index} is empty; Manim drops empty parts and shifts every index")
        if "{{" in part:
            raise MathTexSplitError(
                f"argument {index} ({part!r}) contains '{{{{'. In split_mathtex each argument is already "
                "one part: pass the inner pieces as separate arguments, or write '{ {' for literal nested braces."
            )
    _refuse_isolation_cuts(parts, kwargs)
    mobject = MathTex(*parts, **kwargs)
    assert_mathtex_parts(mobject, parts)

    keys = _tex_keys(mobject)
    wanted = list(kwargs.get("substrings_to_isolate") or []) + list((kwargs.get("tex_to_color_map") or {}).keys())
    missing = [tex for tex in wanted if tex not in keys]
    if missing:
        raise MathTexSplitError(f"{missing} matched no part or isolated substring; available: {_unique(keys)}")
    return mobject


def color_mathtex(mobject: MathTex, colors: Mapping[str, object], *, missing_ok: bool = False) -> MathTex:
    """``set_color_by_tex`` for each entry, but raise if an entry matches nothing.

    Manim CE >= 0.20 matches by exact string only (a whole part or an isolated substring),
    so a near-miss such as ``"c"`` against the part ``"c^2"`` colors nothing and reports nothing.
    This is the way to color a formula built from separate parts (``split_mathtex``): it touches
    whole parts only, so short keys such as ``"a"`` are safe next to ``\\frac{``.

    ``missing_ok=True`` skips entries that match nothing — for one shared color map applied
    to every line of a derivation, where a term is absent from some lines.
    """
    keys = _tex_keys(mobject)
    missing = [tex for tex in colors if tex not in keys]
    if missing and not missing_ok:
        raise MathTexSplitError(
            f"{missing} matched no part or isolated substring (exact match only); available: {_unique(keys)}"
        )
    for tex, color in colors.items():
        if tex in keys:
            mobject.set_color_by_tex(tex, color)
    return mobject


@dataclass(frozen=True)
class TexMatchReport:
    """What ``TransformMatchingTex(source, target, key_map=...)`` will do, part by part."""

    matched: tuple[str, ...]
    key_mapped: tuple[tuple[str, str], ...]
    unused_key_map: tuple[tuple[str, str], ...]
    source_only: tuple[str, ...]
    target_only: tuple[str, ...]
    # (key, occurrences in source, occurrences in target) for matched keys that occur more than
    # once on either side. Manim pairs them in order of appearance; see ``__str__``.
    repeated: tuple[tuple[str, int, int], ...] = ()

    @property
    def ok(self) -> bool:
        """True when something visible really matches and every ``key_map`` entry is used.

        Repeated keys do not make a report "not ok": they are matched, just not necessarily
        the occurrence you had in mind."""
        visible = [key for key in self.matched if key.strip()]
        return bool(visible or self.key_mapped) and not self.unused_key_map

    def __str__(self) -> str:
        text = (
            f"matched (move in place): {list(self.matched)}\n"
            f"key_map hits:            {list(self.key_mapped)}\n"
            f"key_map misses:          {list(self.unused_key_map)}\n"
            f"only in source (fade/morph out): {list(self.source_only)}\n"
            f"only in target (fade/morph in):  {list(self.target_only)}"
        )
        if self.repeated:
            counts = ", ".join(f"{key!r}: {n_src} -> {n_dst}" for key, n_src, n_dst in self.repeated)
            text += (
                f"\nrepeated keys (source -> target occurrences): {counts}\n"
                "  paired in order of appearance; with unequal counts the extra occurrences fade in from / "
                "fade out into a neighbour. To steer one occurrence, give it its own key, e.g. \"{a}\"."
            )
        return text


def _unique(items: Iterable[str]) -> list[str]:
    seen: dict[str, None] = {}
    for item in items:
        seen.setdefault(item, None)
    return list(seen)


def tex_match_report(source: Mobject, target: Mobject, key_map: Mapping[str, str] | None = None) -> TexMatchReport:
    """Predict which parts ``TransformMatchingTex`` matches, without building the animation.

    Print it while drafting; ``report.ok`` is False when nothing visible matches (the
    "transform" is really a cross-fade) or a ``key_map`` entry names a part that does not exist.
    ``report.repeated`` lists matched keys that occur more than once in either formula:
    Manim matches all of them, pairing occurrences in order of appearance.
    """
    src_all, dst_all = mathtex_parts(source), mathtex_parts(target)
    src = _unique(src_all)
    dst = _unique(dst_all)
    matched = [key for key in src if key in dst]
    repeated = [
        (key, src_all.count(key), dst_all.count(key))
        for key in matched
        if key.strip() and (src_all.count(key) > 1 or dst_all.count(key) > 1)
    ]
    src_left, dst_left = list(src), list(dst)
    hits: list[tuple[str, str]] = []
    misses: list[tuple[str, str]] = []
    for key1, key2 in (key_map or {}).items():
        if key1 in src_left and key2 in dst_left:
            hits.append((key1, key2))
            src_left.remove(key1)
            dst_left.remove(key2)
        else:
            misses.append((key1, key2))
    return TexMatchReport(
        matched=tuple(matched),
        key_mapped=tuple(hits),
        unused_key_map=tuple(misses),
        source_only=tuple(key for key in src_left if key not in dst_left),
        target_only=tuple(key for key in dst_left if key not in src_left),
        repeated=tuple(repeated),
    )


# ---------------------------------------------------------------------------
# Text and classroom UI mobjects
# ---------------------------------------------------------------------------


def clamp_to_width(mob: Mobject, max_width: float) -> Mobject:
    if mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    return mob


def korean_text(
    s: str,
    size: int = 28,
    color: str | None = None,
    weight: str = NORMAL,
    line_spacing: float = 0.84,
    font: str | None = None,
    palette: Palette | None = None,
) -> Text:
    """Pango ``Text`` in the detected Korean font; ``color`` defaults to the palette's text color."""
    return Text(
        s,
        font=font or pick_korean_font(),
        font_size=size,
        color=_pal(palette).text if color is None else color,
        weight=weight,
        line_spacing=line_spacing,
    )


def caption_card(
    s: str,
    palette: Palette | None = None,
    size: int = 27,
    font: str | None = None,
    buff_down: float = 0.26,
) -> VGroup:
    """Bottom translucent subtitle card clamped safely inside the frame."""
    pal = _pal(palette)
    t = korean_text(s, size=size, color=pal.caption_fg, weight=BOLD, line_spacing=0.82, font=font)
    max_w = config.frame_width - 2.0
    clamp_to_width(t, max_w)
    box = RoundedRectangle(
        corner_radius=0.18,
        width=t.width + 0.68,
        height=t.height + 0.34,
        stroke_width=0,
        fill_color=pal.caption_bg,
        fill_opacity=0.72,
    )
    t.move_to(box.get_center())
    g = VGroup(box, t)
    g.to_edge(DOWN, buff=buff_down)
    g.set_z_index(50)
    return g


def label_box(
    s: str,
    color: str | None = None,
    size: int = 22,
    fill: str | None = None,
    opacity: float = 0.86,
    font: str | None = None,
    palette: Palette | None = None,
) -> VGroup:
    """Compact high-contrast badge for on-graph annotations (always FadeOut when stage ends).

    ``color`` defaults to the palette's text color and ``fill`` to its background color.
    """
    pal = _pal(palette)
    t = korean_text(s, size=size, color=pal.text if color is None else color, weight=BOLD, font=font)
    box = RoundedRectangle(
        corner_radius=0.09,
        width=t.width + 0.22,
        height=t.height + 0.14,
        stroke_width=0,
        fill_color=pal.bg if fill is None else fill,
        fill_opacity=opacity,
    )
    t.move_to(box.get_center())
    g = VGroup(box, t)
    g.set_z_index(30)
    return g


def info_card(
    title: str,
    lines: Sequence[str],
    accent: str | None = None,
    palette: Palette | None = None,
    width: float = 3.9,
    size: int = 23,
    font: str | None = None,
) -> VGroup:
    """Right-side or grid summary card with consistent z-index and padding."""
    pal = _pal(palette)
    accent_color = pal.primary if accent is None else accent
    title_m = korean_text(title, size=25, color=accent_color, weight=BOLD, font=font)
    body_mobs = [
        korean_text(
            line,
            size=size,
            color=pal.text if i == 0 else pal.muted,
            weight=BOLD if i == 0 else NORMAL,
            font=font,
        )
        for i, line in enumerate(lines)
    ]
    body = VGroup(*body_mobs).arrange(DOWN, aligned_edge=LEFT, buff=0.13)
    content = VGroup(title_m, body).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
    clamp_to_width(content, width - 0.45)

    bg = RoundedRectangle(
        width=width,
        height=max(1.4, content.height + 0.48),
        corner_radius=0.20,
        stroke_color=accent_color,
        stroke_opacity=0.70,
        stroke_width=2.0,
        fill_color=pal.panel,
        fill_opacity=0.94,
    )
    content.move_to(bg.get_center())
    g = VGroup(bg, content)
    g.set_z_index(40)
    return g


def korean_bullet_list(
    items: Iterable[str],
    palette: Palette | None = None,
    size: int = 25,
    bullet_color: str | None = None,
    buff: float = 0.24,
    font: str | None = None,
) -> VGroup:
    """Korean-safe bullet list that does not invoke pdflatex BulletedList."""
    pal = _pal(palette)
    b_color = bullet_color or pal.accent
    rows = []
    for item in items:
        dot = Dot(radius=0.065, color=b_color)
        txt = korean_text(item, size=size, color=pal.text, font=font)
        rows.append(VGroup(dot, txt).arrange(RIGHT, buff=0.20))
    return VGroup(*rows).arrange(DOWN, aligned_edge=LEFT, buff=buff)


# ---------------------------------------------------------------------------
# Coordinate-geometry helpers
# ---------------------------------------------------------------------------


def make_math_plane(
    x_range: Sequence[float] = (-0.5, 7.0, 1),
    y_range: Sequence[float] = (-0.5, 4.2, 1),
    x_length: float = 8.2,
    y_length: float = 4.7,
    palette: Palette | None = None,
    shift_vec: np.ndarray | None = None,
) -> NumberPlane:
    """Create a clean coordinate plane shifted left to clear a right-side info card."""
    pal = _pal(palette)
    plane = NumberPlane(
        x_range=list(x_range),
        y_range=list(y_range),
        x_length=x_length,
        y_length=y_length,
        axis_config={
            "include_tip": True,
            "stroke_color": pal.axis,
            "stroke_width": 2.2,
            "stroke_opacity": 0.78,
        },
        background_line_style={
            "stroke_color": pal.grid,
            "stroke_width": 1.0,
            "stroke_opacity": 0.24,
        },
    )
    plane.shift(LEFT * 1.45 + UP * 0.08 if shift_vec is None else shift_vec)
    plane.set_z_index(0)
    return plane


def clip_x_for_card(plane: NumberPlane, card: Mobject, margin: float = 0.28) -> float:
    """Return the maximum plane x-coordinate that stays strictly left of a right-side card."""
    scene_x_limit = float(card.get_left()[0]) - margin
    coords = plane.p2c(np.array([scene_x_limit, plane.get_origin()[1], 0.0]))
    return float(coords[0])


def _normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v if n == 0.0 else v / n


def right_angle_marker(
    plane: NumberPlane,
    corner_xy: tuple[float, float],
    run_sign: int = 1,
    rise_sign: int = 1,
    size: float = 0.20,
    color: str | None = None,
    stroke_width: float = 5.5,
    palette: Palette | None = None,
) -> VMobject:
    """Draw a coordinate-accurate right-angle square strictly inside a slope triangle.

    ``run_sign`` is the sign of dx (the horizontal leg arrives at the corner from the
    left when positive); ``rise_sign`` is the sign of dy (the vertical leg leaves the
    corner upward when positive). ``color`` defaults to the palette's accent color.
    """
    c = plane.c2p(*corner_xy)
    ux = _normalize(plane.c2p(1, 0) - plane.c2p(0, 0))
    uy = _normalize(plane.c2p(0, 1) - plane.c2p(0, 0))
    v_h = -ux * size * (1 if run_sign >= 0 else -1)
    v_v = uy * size * (1 if rise_sign >= 0 else -1)
    marker = VMobject(color=_pal(palette).accent if color is None else color, stroke_width=stroke_width)
    marker.set_points_as_corners([c + v_h, c + v_h + v_v, c + v_v])
    marker.set_z_index(20)
    return marker


def point_with_label(
    plane: NumberPlane,
    xy: tuple[float, float],
    label: str,
    color: str | None = None,
    direction: np.ndarray = UP,
    size: int = 22,
    font: str | None = None,
    palette: Palette | None = None,
) -> VGroup:
    """Dot at plane coordinates ``xy`` with a Korean-safe label; ``color`` defaults to palette text."""
    resolved = _pal(palette).text if color is None else color
    dot = Dot(plane.c2p(*xy), radius=0.068, color=resolved)
    txt = korean_text(label, size=size, color=resolved, weight=BOLD, font=font)
    txt.next_to(dot, direction, buff=0.09)
    g = VGroup(dot, txt)
    g.set_z_index(25)
    return g


def slope_triangle(
    plane: NumberPlane,
    start_xy: tuple[float, float],
    dx: float,
    dy: float,
    color: str | None = None,
    palette: Palette | None = None,
    name: str | None = None,
    h_label: str | None = None,
    v_label: str | None = None,
    fill_opacity: float = 0.14,
    angle_size: float = 0.20,
    inward_v_threshold_x: float = 4.8,
    label_shift: np.ndarray | None = None,
    font: str | None = None,
) -> tuple[VGroup, VGroup]:
    """Build a slope triangle returning (shapes_group, labels_group) separately.

    Separating shapes from labels makes ghost-free stage transitions trivial:
    `self.play(FadeOut(labels), shapes.animate.set_opacity(0.25))`.

    Works for any sign of ``dx`` / ``dy``. Labels are placed outside the triangle: the
    horizontal label on the far side from the rise, the vertical label on the far side
    from the run, and the name beyond the end point (``label_shift`` overrides the last).
    For a rightward triangle whose vertical leg sits at ``x >= inward_v_threshold_x`` the
    vertical label flips inward so it cannot collide with a right-side card.
    """
    pal = _pal(palette)
    tri_color = pal.primary if color is None else color
    sx, sy = start_xy
    ex, ey = sx + dx, sy + dy
    corner = (ex, sy)

    p_start = plane.c2p(sx, sy)
    p_corner = plane.c2p(*corner)
    p_end = plane.c2p(ex, ey)

    fill = Polygon(p_start, p_corner, p_end, stroke_width=0, fill_color=tri_color, fill_opacity=fill_opacity)
    h_seg = Line(p_start, p_corner, color=pal.run_color, stroke_width=6.5, stroke_opacity=0.95)
    v_seg = Line(p_corner, p_end, color=pal.rise_color, stroke_width=6.5, stroke_opacity=0.95)
    hyp = Line(p_start, p_end, color=tri_color, stroke_width=4.5, stroke_opacity=0.90)
    ra = right_angle_marker(
        plane,
        corner,
        run_sign=1 if dx >= 0 else -1,
        rise_sign=1 if dy >= 0 else -1,
        size=angle_size,
        color=pal.accent,
    )
    shapes = VGroup(fill, h_seg, v_seg, hyp, ra)
    shapes.set_z_index(14)

    labels = VGroup()
    if name:
        if label_shift is None:
            label_shift = (UP if dy >= 0 else DOWN) + (LEFT if dx >= 0 else RIGHT)
        n_box = label_box(name, color=tri_color, size=22, fill=pal.bg, font=font, palette=pal)
        n_box.next_to(p_end, label_shift, buff=0.14)
        labels.add(n_box)
    if h_label:
        h_box = label_box(h_label, color=pal.run_color, size=21, fill=pal.bg, font=font, palette=pal)
        h_box.next_to(h_seg, DOWN if dy >= 0 else UP, buff=0.11)
        labels.add(h_box)
    if v_label:
        v_box = label_box(v_label, color=pal.rise_color, size=21, fill=pal.bg, font=font, palette=pal)
        if dx >= 0:
            v_dir = LEFT if ex >= inward_v_threshold_x else RIGHT
        else:
            v_dir = LEFT
        v_box.next_to(v_seg, v_dir, buff=0.11)
        labels.add(v_box)
    labels.set_z_index(30)

    return shapes, labels


def safe_fadeout(scene: Scene, run_time: float = 0.6) -> None:
    """Cleanly fade out every mobject on screen regardless of VMobject/ImageMobject mix."""
    if scene.mobjects:
        scene.play(FadeOut(Group(*scene.mobjects)), run_time=run_time)


# ---------------------------------------------------------------------------
# Layout QA (call inside a scene; complements the contact sheet, does not replace it)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class LayoutIssue:
    """One finding of ``check_layout``.

    kind: ``"off_frame"`` (part of it is outside the frame), ``"margin"`` (inside, but closer to
    an edge than the margin), ``"overlap"`` (two mobjects that must stay apart intersect),
    ``"empty_text"`` (a Text / Tex with visible source drew nothing), ``"hangul_dropped"`` (a Tex
    drew fewer glyphs than it has Hangul characters, or carries Hangul in math mode outside
    ``\\text{...}``), ``"tofu"`` (Pango drew missing-glyph boxes).
    """

    kind: str
    message: str
    mobjects: tuple = ()

    def __str__(self) -> str:
        return f"[{self.kind}] {self.message}"


class LayoutError(AssertionError):
    """Raised by ``check_layout(..., raise_on_issue=True)``."""


def _own_label(mobject: Mobject) -> str | None:
    number = getattr(mobject, "number", None)  # DecimalNumber / Integer: show the value, not the first digit
    if isinstance(number, (int, float)) and not isinstance(number, bool):
        return f"{number:g}"
    label = getattr(mobject, "tex_string", None) or getattr(mobject, "original_text", None) or getattr(mobject, "text", None)
    if isinstance(label, str) and label.strip():
        label = " ".join(label.split())
        return label[:28] + "…" if len(label) > 28 else label
    return None


def _first_label(mobject: Mobject) -> str | None:
    for candidate in mobject.get_family():
        label = _own_label(candidate)
        if label is not None:
            return label
    return None


def _is_container(mobject: Mobject) -> bool:
    """A plain group: no text / formula / number of its own and no shape of its own."""
    return _own_label(mobject) is None and len(mobject.points) == 0 and bool(mobject.submobjects)


def _members(mobject: Mobject) -> list[Mobject]:
    """Direct submobjects that draw something, for a mobject that is only a container."""
    if not _is_container(mobject):
        return []
    return [sub for sub in mobject.submobjects if sub.family_members_with_points()]


def _describe(mobject: Mobject) -> str:
    kind = type(mobject).__name__
    members = _members(mobject)
    labels = [label for label in (_first_label(member) for member in members) if label is not None]
    if len(members) >= 2 and len(labels) == len(members):
        shown = ", ".join(repr(label) for label in labels[:3]) + (", …" if len(labels) > 3 else "")
        return f"{kind} of {len(members)} ({shown})"
    label = _first_label(mobject)
    return f"{kind}({label!r})" if label is not None else kind


def unpack_groups(*mobjects: Mobject, levels: int = 1) -> list[Mobject]:
    """Replace each group by its members, ``levels`` layers deep.

    ``check_layout`` judges every entry of ``no_overlap`` by its whole bounding box, so a group
    of labels (``plane.coordinate_labels``, ``axes.x_axis.numbers``, a row of badges) must be
    passed as its members or the gaps between the labels count as occupied:
    ``unpack_groups(plane.coordinate_labels, levels=2)`` gives every tick number
    (one group per axis, then the numbers).

    Only plain groups are opened. A ``Text``, a formula, a number or a shape is one label and
    stays whole however large ``levels`` is, and so does anything without submobjects.
    A card or badge *is* a plain group (box + text): do not unpack that far — its box and its
    text overlap on purpose.
    """
    if levels < 1:
        raise ValueError("levels must be at least 1")
    current = list(mobjects)
    for _ in range(levels):
        current = [
            member
            for mobject in current
            for member in (mobject.submobjects if _is_container(mobject) else [mobject])
        ]
    return current


def _bounds(mobject: Mobject) -> tuple[float, float, float, float]:
    return (
        float(mobject.get_left()[0]),
        float(mobject.get_right()[0]),
        float(mobject.get_bottom()[1]),
        float(mobject.get_top()[1]),
    )


def _boxes_overlap(first: Mobject, second: Mobject, tolerance: float) -> bool:
    l1, r1, b1, t1 = _bounds(first)
    l2, r2, b2, t2 = _bounds(second)
    return (min(r1, r2) - max(l1, l2)) > tolerance and (min(t1, t2) - max(b1, b2)) > tolerance


def _missing_glyph_boxes(text: Mobject) -> int:
    """Count Pango "hex boxes": a rectangle outline with the four code-point digits drawn inside it.

    Pango draws that for a character no available font covers (typical on a machine without
    any Korean font). Ordinary glyphs are laid out side by side, never nested, so four
    consecutive glyphs inside the previous glyph's bounding box identify a missing glyph.
    """
    glyphs = text.family_members_with_points()
    boxes = 0
    i = 0
    while i + 4 < len(glyphs):
        left, right, bottom, top = _bounds(glyphs[i])
        inner = glyphs[i + 1 : i + 5]
        if all(
            left <= g.get_left()[0] and g.get_right()[0] <= right and bottom <= g.get_bottom()[1] and g.get_top()[1] <= top
            for g in inner
        ):
            boxes += 1
            i += 5
        else:
            i += 1
    return boxes


def _text_issues(mobject: Mobject) -> list[LayoutIssue]:
    issues: list[LayoutIssue] = []
    seen: set[int] = set()
    for member in mobject.get_family():
        if id(member) in seen:
            continue
        if isinstance(member, SingleStringMathTex):  # MathTex, Tex, BulletedList, Title ...
            seen.update(id(m) for m in member.get_family())
            source = str(getattr(member, "tex_string", "") or "")
            paths = len(member.family_members_with_points())
            if source.strip() and paths == 0:
                issues.append(LayoutIssue(
                    "empty_text",
                    f"{_describe(member)} compiled but drew nothing. Hangul in math mode is dropped silently: "
                    "wrap it in \\text{...} (ko_mathtex does) or pass a Text object.",
                    (member,),
                ))
            elif count_hangul(source) > paths:
                issues.append(LayoutIssue(
                    "hangul_dropped",
                    f"{_describe(member)} has {count_hangul(source)} Hangul characters but only {paths} glyphs: "
                    "Hangul was dropped (math mode, or a template without a Hangul font).",
                    (member,),
                ))
            elif _math_mode_hangul(member):
                # Enough other glyphs to hide the loss in a count, so go by the source: kotex
                # typesets Hangul in text mode only.
                issues.append(LayoutIssue(
                    "hangul_dropped",
                    f"{_describe(member)} has {_math_mode_hangul(member)} Hangul character(s) in math mode outside "
                    "\\text{...}; kotex does not draw them. Use ko_mathtex(...) or wrap them in \\text{...}.",
                    (member,),
                ))
        elif isinstance(member, (Text, MarkupText)):  # Pango text
            seen.update(id(m) for m in member.get_family())
            source = str(getattr(member, "text", "") or "")
            visible = len("".join(source.split()))
            paths = len(member.family_members_with_points())
            if visible and paths == 0:
                issues.append(LayoutIssue("empty_text", f"{_describe(member)} drew nothing.", (member,)))
            else:
                boxes = _missing_glyph_boxes(member)
                if boxes:
                    issues.append(LayoutIssue(
                        "tofu",
                        f"{_describe(member)} shows {boxes} missing-glyph box(es): the font has no glyph for those "
                        "characters and no fallback font was found. Use pick_korean_font() / install a Korean font.",
                        (member,),
                    ))
    return issues


def check_layout(
    targets: Scene | Mobject | Iterable[Mobject],
    *,
    margin: float = 0.25,
    no_overlap: Iterable[Mobject] | None = None,
    overlap_tolerance: float = 0.02,
    check_text: bool = True,
    ignore: Iterable[Mobject] = (),
    raise_on_issue: bool = False,
) -> list[LayoutIssue]:
    """Static layout checks on mobjects as they are placed right now.

    targets
        The mobjects to check against the frame and for empty text: a list (recommended —
        pick the titles, cards, labels and captions you care about), one mobject, or a
        ``Scene`` meaning all of its top-level mobjects except ``ignore``. Planes and
        backgrounds that are meant to cross the frame should not be targets.
    margin
        Required clearance from every frame edge, in Manim units. Crossing the edge itself
        is reported as ``off_frame``, being closer than ``margin`` as ``margin``.
    no_overlap
        Mobjects whose bounding boxes must not intersect each other (labels, cards, the
        caption). Overlaps smaller than ``overlap_tolerance`` in either direction are ignored.
        Every entry is one box: a card or badge is rightly one entry, but a group of separate
        labels must be passed as its members — ``*unpack_groups(plane.coordinate_labels, levels=2)``.
    check_text
        Also look inside the targets for Text / Tex that drew nothing, Tex that lost its
        Hangul, and Pango missing-glyph boxes.

    The frame is ``scene.camera.frame`` when a ``MovingCameraScene`` is passed, otherwise the
    configured frame centered at the origin. Returns a list of ``LayoutIssue`` (empty = clean),
    each with ``kind``, ``message`` and ``mobjects``; ``raise_on_issue=True`` raises
    ``LayoutError`` listing them instead.

    This sees bounding boxes only. It does not replace looking at the contact sheet from
    ``scripts/qa_frames.py``.
    """
    center_x, center_y = 0.0, 0.0
    width, height = float(config.frame_width), float(config.frame_height)
    ignored = {id(m) for m in ignore}
    if isinstance(targets, Scene):
        frame = getattr(getattr(targets, "camera", None), "frame", None)
        if isinstance(frame, Mobject):
            center_x, center_y = float(frame.get_center()[0]), float(frame.get_center()[1])
            width, height = float(frame.width), float(frame.height)
        mobjects = list(targets.mobjects)
    elif isinstance(targets, Mobject):
        mobjects = [targets]
    else:
        mobjects = list(targets)
    mobjects = [m for m in mobjects if id(m) not in ignored]

    frame_left, frame_right = center_x - width / 2, center_x + width / 2
    frame_bottom, frame_top = center_y - height / 2, center_y + height / 2
    eps = 1e-6
    issues: list[LayoutIssue] = []

    for mobject in mobjects:
        if check_text:
            issues.extend(_text_issues(mobject))
        if not mobject.family_members_with_points():
            continue  # nothing drawn: no bounding box to judge
        left, right, bottom, top = _bounds(mobject)
        outside = []
        tight = []
        for name, gap in (
            ("left", left - frame_left),
            ("right", frame_right - right),
            ("bottom", bottom - frame_bottom),
            ("top", frame_top - top),
        ):
            if gap < -eps:
                outside.append(f"{name} by {-gap:.2f}")
            elif gap < margin - eps:
                tight.append(f"{name} {gap:.2f}")
        if outside:
            issues.append(LayoutIssue("off_frame", f"{_describe(mobject)} extends past the frame: {', '.join(outside)}.", (mobject,)))
        elif tight:
            issues.append(LayoutIssue(
                "margin", f"{_describe(mobject)} is closer to the frame edge than {margin:g}: {', '.join(tight)}.", (mobject,)
            ))

    apart = [m for m in (no_overlap or ()) if m.family_members_with_points()]
    for i, first in enumerate(apart):
        l1, r1, b1, t1 = _bounds(first)
        for second in apart[i + 1 :]:
            l2, r2, b2, t2 = _bounds(second)
            overlap_w = min(r1, r2) - max(l1, l2)
            overlap_h = min(t1, t2) - max(b1, b2)
            if overlap_w > overlap_tolerance and overlap_h > overlap_tolerance:
                message = f"{_describe(first)} and {_describe(second)} overlap by {overlap_w:.2f} x {overlap_h:.2f}."
                for group, other in ((first, second), (second, first)):
                    members = _members(group)
                    if len(members) >= 2 and not any(_boxes_overlap(member, other, overlap_tolerance) for member in members):
                        message += (
                            f" Only the bounding box of the {_describe(group)} overlaps; none of its members does. "
                            "A group is judged as one box: pass its members instead, e.g. *unpack_groups(group)."
                        )
                issues.append(LayoutIssue("overlap", message, (first, second)))

    if raise_on_issue and issues:
        raise LayoutError("Layout check failed:\n  " + "\n  ".join(str(issue) for issue in issues))
    return issues


# ---------------------------------------------------------------------------
# Narration: an audio clip plus its subtitles on the scene timeline
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SrtCue:
    """One subtitle cue: start / end in seconds from the start of the clip."""

    start: float
    end: float
    text: str


_SRT_TIMING = re.compile(
    r"(\d+):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d+):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def read_srt(source: str | os.PathLike) -> list[SrtCue]:
    """Parse SubRip subtitles: a path to a ``.srt`` file, or the SRT text itself.

    This is the format ``edge-tts --write-subtitles`` and ``edge_tts.SubMaker.get_srt()`` produce.
    """
    if isinstance(source, os.PathLike) or (isinstance(source, str) and "\n" not in source and source.lower().endswith(".srt")):
        with open(source, encoding="utf-8-sig") as handle:
            text = handle.read()
    else:
        text = str(source)
    cues: list[SrtCue] = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = [line for line in block.split("\n") if line.strip()]
        for index, line in enumerate(lines):
            m = _SRT_TIMING.search(line)
            if not m:
                continue
            h1, m1, s1, ms1, h2, m2, s2, ms2 = m.groups()
            start = int(h1) * 3600 + int(m1) * 60 + int(s1) + int(ms1.ljust(3, "0")) / 1000
            end = int(h2) * 3600 + int(m2) * 60 + int(s2) + int(ms2.ljust(3, "0")) / 1000
            content = "\n".join(lines[index + 1 :]).strip()
            if content and end > start:
                cues.append(SrtCue(start, end, content))
            break
    return cues


def add_narration(
    scene: Scene,
    audio: str | os.PathLike | None = None,
    srt: str | os.PathLike | Sequence[SrtCue] | None = None,
    *,
    delay: float = 0.0,
    gain: float | None = None,
) -> float:
    """Start a narration clip at the scene's current time.

    Adds ``audio`` with ``scene.add_sound`` and one ``scene.add_subcaption`` per cue of ``srt``
    (a ``.srt`` path, SRT text, or cues from ``read_srt``), all shifted by ``delay`` seconds.
    Returns the narration length in seconds — the end of the last cue, ``0.0`` without cues —
    so the beat can be paced: make ``run_time`` + ``self.wait(...)`` at least that long.

    Call it before the ``self.play`` it narrates. Manim adds no sound while animations are
    skipped (``-n``, ``-s``); the subcaptions are recorded either way.
    """
    cues = list(srt) if isinstance(srt, (list, tuple)) else (read_srt(srt) if srt is not None else [])
    if audio is not None:
        scene.add_sound(os.fspath(audio), time_offset=delay, gain=gain)
    for cue in cues:
        scene.add_subcaption(cue.text, duration=cue.end - cue.start, offset=delay + cue.start)
    return max((cue.end for cue in cues), default=0.0)
