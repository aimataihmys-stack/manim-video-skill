#!/usr/bin/env python3
"""Probe how the installed Manim CE splits and colors MathTex.

This is the script behind the "Version Notes" table in references/equations.md. It only
reports — it never fails — so it can be run against any Manim release:

    bash scripts/run_manim.sh --python-exec tests/probe_mathtex_versions.py
    MANIM_VERSION=0.20.0 bash scripts/run_manim.sh --python-exec tests/probe_mathtex_versions.py
    MANIM_VERSION=0.19.2 bash scripts/run_manim.sh --python-exec tests/probe_mathtex_versions.py

The regression tests that pin the current rules are in tests/test_kit.py (MathTexRuleTests).
"""

from __future__ import annotations

import atexit
import shutil
import tempfile

import manim
from manim import RED, YELLOW, MathTex, Mobject, config

MEDIA_DIR = tempfile.mkdtemp(prefix="manim_skill_probe_")
atexit.register(shutil.rmtree, MEDIA_DIR, ignore_errors=True)
config.media_dir = MEDIA_DIR
config.verbosity = "CRITICAL"


def parts(mobject):
    return [getattr(p, "tex_string", None) for p in mobject.submobjects]


def first_glyph_colors(mobject):
    return [p[0].get_color().to_hex() if len(p) else None for p in mobject]


def colored_by(key):
    eq = MathTex(r"a^2", r"+", r"b^2")
    eq.set_color_by_tex(key, RED)
    return first_glyph_colors(eq)


PROBES = {
    "{{..}} after a space": lambda: parts(MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")),
    "{{m}}{{c^2}} (adjacent groups)": lambda: parts(MathTex(r"{{E}} = {{m}}{{c^2}}")),
    "({{C}} (after a parenthesis)": lambda: parts(MathTex(r"{{A}}^2 = ({{C}} + {{B}})")),
    r"\frac{{{b}}}{{{a}}}": lambda: parts(MathTex(r"\frac{{{b}}}{{{a}}}")),
    r"\frac{ {{b}} }{ {{a}} }": lambda: parts(MathTex(r"\frac{ {{b}} }{ {{a}} }")),
    "separate arguments": lambda: parts(MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")),
    "substrings_to_isolate -> top-level parts": lambda: parts(
        MathTex(r"a^2+b^2=c^2", substrings_to_isolate=["a", "b", "c"])
    ),
    "tex_to_color_map -> top-level parts": lambda: parts(MathTex(r"x^2 + 2x", tex_to_color_map={"x": YELLOW})),
    "set_color_by_tex('a') on part 'a^2' (substring)": lambda: colored_by("a"),
    "set_color_by_tex('a^2') on part 'a^2' (exact)": lambda: colored_by("a^2"),
    "MathTex.get_parts_by_tex exists": lambda: hasattr(MathTex, "get_parts_by_tex"),
    "MathTex.get_part_by_tex exists": lambda: hasattr(MathTex, "get_part_by_tex"),
    "Mobject.always exists": lambda: hasattr(Mobject, "always"),
}


def main() -> None:
    print(f"manim {manim.__version__}")
    for label, probe in PROBES.items():
        try:
            value = probe()
        except Exception as exc:  # noqa: BLE001 - a probe reports whatever happens
            first_line = (str(exc).splitlines() or [""])[0]
            value = f"EXCEPTION {type(exc).__name__}: {first_line[:70]}"
        print(f"  {label}: {value}")


if __name__ == "__main__":
    main()
