---
name: manim-video
description: "Manim Community Edition (v0.20.1–v0.22, verified on v0.22.1) animation production skill for 3Blue1Brown-style math, Korean math-education, algorithm, equation-derivation, architecture, and paper explainer videos — with executed doc examples, MathTex splitting rules for v0.20.1+, Korean/CJK typography & XeLaTeX+kotex support, reusable math helpers, LaTeX error diagnosis, and ffmpeg contact-sheet visual QA."
version: 2.1.0
license: MIT
author: "aimataihmys-stack (standalone edition; derived from SHL0MS & Hermes Agent MIT skill)"
platforms: [macos, linux]
---

# Manim Video Production Pipeline (v2.1)

## When to Use

Use this skill when creating or refining programmatic animations with **Manim Community Edition** (CE v0.20.1–v0.22; every example here is executed against v0.22.1, the recommended release):
- Mathematical concept explainers (especially K-12 / Korean middle & high school math, geometry, functions, calculus, linear algebra)
- Step-by-step equation derivations and visual proofs
- Algorithm and data-structure walkthroughs
- Research paper and technical architecture explainers
- Animated charts, counters, and 3D spatial visualizations

> Do **not** use Manim when the user specifically asks for an interactive web/Desmos manipulative, a static print diagram (use TikZ/LaTeX or SVG), or an HTML/CSS web-rendered motion deck.

---

## Creative Standard

This is educational cinema. Every frame teaches; every animation reveals structure.

1. **Articulate the narrative arc before coding.** Identify the core misconception, the "aha moment", and the visual journey from intuition to formalism. Write `plan.md` first.
2. **Geometry before algebra.** Show the visual pattern first, then earn the equation.
3. **Opacity layering directs attention.** Primary content at `1.0`, supporting shapes at `0.25–0.40`, grids/axes at `0.15–0.22`.
4. **Breathing room is mandatory.** Follow every reveal with `self.wait()` (`1.0–3.0s` depending on reading load).
5. **Cohesive visual language.** One palette, one typography scale, one semantic color map across all scenes.
6. **Visual QA is non-negotiable.** Never ship from code inspection alone — extract a contact sheet with `scripts/qa_frames.py`, inspect it, and fix before the final `-qh` render.

---

## Setup and Running

`SKILL_DIR` below is the folder that contains this `SKILL.md` (for example `~/.claude/skills/manim-video`). Run commands from the user's project folder.

```bash
bash "$SKILL_DIR/scripts/setup.sh"                                   # check Python, Manim, LaTeX, ffmpeg, fonts
bash "$SKILL_DIR/scripts/run_manim.sh" -ql script.py SceneName       # draft render
bash "$SKILL_DIR/scripts/run_manim.sh" -qh script.py SceneName       # final render
bash "$SKILL_DIR/scripts/run_manim.sh" --python-exec check.py        # plain Python with manim importable
```

`run_manim.sh` uses a local Python that can `import manim` if there is one, otherwise `uvx --python 3.12 --from manim` (never the macOS system Python 3.9 — Manim needs 3.10+). When a render fails on LaTeX it appends the `tex_doctor` diagnosis to stderr. Overrides: `MANIM_VERSION=0.22.1` pins the uvx version, `MANIM_UVX=/path/to/uvx`, `MANIM_PYTHON=3.12`, `MANIM_RUNNER=local|uvx`, `MANIM_WITH=typst` (extra packages); `--which` prints what will be used. Details: `references/rendering.md`.

Required: Python 3.10+ for Manim (3.12 recommended), Manim CE v0.20.1+ (v0.22.1 is the verified release; `setup.sh` warns about older and pre-release versions), LaTeX (`pdflatex`; `xelatex` + `kotex` only for Korean inside LaTeX), `ffmpeg`. Platforms: macOS and Linux. On Windows use WSL2 (not verified); the scripts are POSIX shell and do not support Git Bash.

### Using the Helper Kit (`lib/manim_kit.py`) in a Project

The kit is one file; the module name is `manim_kit`. Pick one way and keep it:

| Situation | Do this | Import |
|-----------|---------|--------|
| Rendering through `run_manim.sh` (default) | Nothing — the launcher adds `$SKILL_DIR/lib` to `PYTHONPATH` | `from manim_kit import korean_text, caption_card` |
| Project must be self-contained (shared, archived, another machine) | `cp "$SKILL_DIR/lib/manim_kit.py" .` | same |
| Running plain `manim` | `PYTHONPATH="$SKILL_DIR/lib" manim -ql script.py SceneName` | same |

Do not write `from lib.manim_kit import ...` in new scripts: it only resolves when the skill root is on `sys.path`, and `lib` is a common package name that collides with a project's own `lib/`. (It keeps working for existing scripts.)

---

## Modes

| Mode | Input | Primary References |
|------|-------|--------------------|
| **Korean Math / K-12 Concept Explainer** | Curriculum concept / misconception | `references/math-education.md`, `references/korean-and-typography.md` |
| **General Concept Explainer** | Topic / intuition | `references/scene-planning.md`, `references/animation-design-thinking.md` |
| **Equation Derivation** | Math expressions / proof | `references/equations.md` |
| **Algorithm & Data Story** | Algorithm / metrics | `references/graphs-and-data.md` |
| **Architecture Diagram** | System / pipeline | `references/mobjects.md`, `references/decorations.md` |
| **Research Paper Explainer** | Paper / abstract | `references/paper-explainer.md` |
| **3D / Camera / Linear Algebra** | 3D surface, zoom, matrix | `references/camera-and-3d.md` |

---

## Pipeline

```
PLAN (plan.md) -> CODE (script.py) -> DRAFT RENDER (-ql) -> VISUAL QA (qa_frames.py) -> FIX -> FINAL RENDER (-qh) -> STITCH / AUDIO
```

1. **PLAN** — `plan.md`: audience, misconception, aha moment, palette, scene breakdown, narration/caption beats (template and project layout: `references/scene-planning.md`).
2. **CODE** — `script.py` with shared constants or `manim_kit` helpers. Keep scenes independently renderable (or use `self.next_section()`).
3. **DRAFT RENDER** — iterate at `-ql`; check dense typography at `-qm`.
4. **VISUAL QA (mandatory)** — `python3 "$SKILL_DIR/scripts/qa_frames.py" media/videos/script/480p15/SceneName.mp4 --out qa_out --interval 3`, then inspect `qa_out/contact_sheet.jpg` for overlapping labels, card-vs-graph collisions, edge clipping, broken Hangul, and ghost text layers. In code, `check_layout([...])` catches the mechanical part (off-frame, overlaps, text that drew nothing) before rendering.
5. **PRODUCTION RENDER** — re-render approved scenes at `-qh`.
6. **STITCH & AUDIO (optional)** — narration clip + subtitles per beat with `add_narration(self, audio=..., srt=...)`, `ffmpeg` concat / BGM (`references/rendering.md`).

---

## Core Rules (What Goes Wrong Most Often)

### Layout and Korean Text
1. **Korean fonts.** Never force `"Menlo"` on Hangul (no Hangul glyphs → tofu). Resolve fonts at runtime with `pick_korean_font()` / `pick_mono_font()`; minimum `font_size=18`, prefer `22–28` for Korean captions. → `references/korean-and-typography.md`
2. **No `Write()` on Korean `Text`, no `ReplacementTransform` between different Korean sentences.** `Write()` exposes split jamo strokes; `ReplacementTransform` smears the strokes mid-way. Bring text in with `FadeIn(..., shift=...)` or `GrowFromCenter`, swap captions and cards with `FadeTransform`; keep `Write()` for `MathTex` and short Latin labels.
3. **No ghost text layers.** Do not dim old labels with `set_opacity(0.1)` and leave them: `self.play(FadeOut(old_labels), old_shapes.animate.set_opacity(0.20))` — remove text, dim geometry only.
4. **Graph vs side card.** Shift the plane left, clip curves before the card (`clip_x_for_card`), flip right-edge labels inward, and keep `z_index` layers explicit (plane `0`, curve `4`, fills `10–15`, markers `20`, dots `25`, label boxes `30`, cards `40`, caption `50`). → `references/math-education.md`
5. **Right-angle markers on coordinate planes.** `RightAngle` can land in the wrong quadrant; use `right_angle_marker()` / `slope_triangle()` from the kit.
6. **Preserve unit structure.** For `2배`/`3배` slope triangles keep the `1배` unit shapes visible inside the larger one and state the count (`1배 3개가 모여 3배`).
7. **Edges and width.** `.to_edge(..., buff >= 0.4)` (`0.26–0.35` only for full-width caption bars), clamp long text with `scale_to_fit_width(config.frame_width - 1.2)`, never animate a mobject that was not added. Verify a stage with `check_layout([title, card, caption], no_overlap=[card, caption], raise_on_issue=True)` (default `margin=0.25`; every `no_overlap` entry is one box, so pass tick numbers as `*unpack_groups(plane.coordinate_labels, levels=2)`). → `references/production-quality.md`

### `MathTex` (Rules Changed in CE v0.20 — Old Tutorials Are Wrong)
8. **Raw strings always:** `MathTex(r"\frac{1}{2}")`.
9. **Parts come only from separate arguments or `{{...}}` groups**, and `{{` opens a group only at the start of the string or right after a space. `{{m}}{{c^2}}`, `({{C}}`, `\frac{{{b}}}{{{a}}}` stay unsplit **without any error**. Safest: `MathTex("a^2", "+", "b^2", "=", "c^2")`.
10. **`TransformMatchingTex` matches parts by exact `tex_string`.** Text between `{{}}` groups keeps its spaces (`" + "`), so `key_map={"+": "-"}` needs `+` and `-` to be parts of their own (separate arguments). A key that occurs several times is matched every time, paired in order of appearance; write one occurrence as `"{a}"` to steer it. CE uses `key_map=` / `transform_mismatches=True` (not ManimGL `matched_keys=`).
11. **`substrings_to_isolate` / `tex_to_color_map` are for color only** — they add no parts, so they do not help `TransformMatchingTex`, `eq[i]`, or `index_labels(eq)`. `set_color_by_tex` is an exact match and silently does nothing on a near miss. Their keys are plain substrings: `"a"` also matches inside `\frac`, even when `a` is already a separate part — color separate parts with `color_mathtex(eq, {...})`. (`t2c=` on `MathTex` is ManimGL-only; `get_parts_by_tex` was removed.)
12. **Verify the split while drafting:** `print([p.tex_string for p in eq])`, or the kit's `split_mathtex`, `color_mathtex`, `tex_match_report`, which raise instead of failing silently. Full rules, table, and version notes → `references/equations.md`.
13. **A LaTeX compile failed?** `run_manim.sh` appends the diagnosis (real error, cause, fix) to stderr; by hand: `python3 "$SKILL_DIR/scripts/tex_doctor.py" media`. → `references/troubleshooting.md`

### Korean Inside LaTeX
14. **`pdflatex` crashes on Hangul**, including hidden `Tex` mobjects: `Brace.get_text()`, `BulletedList`, `BarChart(bar_names=...)`, `Title`, `Axes.get_x_axis_label("한글")`, `\text{한글}`. Either build Pango `Text` (`brace.put_at_tip(Text(...))`, `korean_bullet_list(...)`), or call `use_korean_tex()` (XeLaTeX + kotex, Hangul font matched to the Pango font, clear error if the toolchain is missing).
15. **Even with kotex, bare Hangul in math mode vanishes without an error** (`MathTex(r"기울기 = m")`, `axes.get_x_axis_label("시간")`). Build Korean formulas with `ko_mathtex(...)` (wraps Hangul in `\text{...}` and raises if it did not render), or pass a `Text` object; `check_layout` reports formulas that lost their Hangul.

### Verified CE v0.19–v0.22 Signatures (No ManimGL Leakage)
16. `Sector(radius=2, ...)` · `Code(code_string=..., language="python", paragraph_config={"font_size": 20})` · `always_redraw(lambda: Brace(square, UP))` · `not_quite_there(smooth, 0.7)` · `turn_animation_into_updater(Rotating(gear, angle=TAU, run_time=8), cycle=True)` · `Graph(..., layout="tree", layout_config={"root_vertex": 1})` · `manim.cfg` keys under `[CLI]`.
17. **Counters:** no `font=` on `DecimalNumber`; animate with `ChangeDecimalToValue(counter, 1000)` or a `ValueTracker`, never `counter.animate.set_value(...)`.
18. **`VGroup` vs `Group`:** `Text` is a `VMobject`, so `VGroup(rect, Text("라벨"))` is fine. Use `Group` for `ImageMobject` mixes and for cleanup: `FadeOut(Group(*self.mobjects))`.

The error-message → fix table for these is in `references/troubleshooting.md`.

---

## Bundled Tools & Helpers

| Path | Purpose |
|------|---------|
| `scripts/setup.sh` | Environment check: Manim through the launcher, LaTeX (`pdflatex`/`xelatex`/`kotex`/`dvisvgm`), `ffmpeg`, Korean/mono Pango fonts |
| `scripts/run_manim.sh` | Launcher: local Manim or `uvx` fallback, `MANIM_VERSION` pin, puts the kit on `PYTHONPATH`, explains LaTeX failures |
| `scripts/qa_frames.py` | Timestamped frames + labeled `contact_sheet.jpg`, resolution/duration/fps via `ffprobe` |
| `scripts/tex_doctor.py` | Explains a failed LaTeX compile from Manim's `.log`: real error lines, cause, fix |
| `lib/manim_kit.py` | Palettes + `set_default_palette`, cached font detection, `use_korean_tex` / `korean_tex_template` / `ko_mathtex` / `tex_font_size`, MathTex helpers (`split_mathtex`, `color_mathtex`, `tex_match_report`), `check_layout` / `unpack_groups`, `add_narration` / `read_srt`, `caption_card`, `info_card`, `label_box`, `korean_bullet_list`, `make_math_plane`, `right_angle_marker`, `slope_triangle`, `safe_fadeout` |
| `examples/smoke_korean_math.py` | Korean slope lesson scene: typography, unit triangles, formula morph, counter, layout checks |
| `examples/smoke_korean_tex.py` | Korean-inside-LaTeX scene (XeLaTeX + kotex): `ko_mathtex`, split formula morph |
| `examples/smoke_narration_sync.py` | Narration clip + SRT subtitles placed with `add_narration` |
| `tests/verify_skill.py` | Self-test: static checks (default), `--snippets` runs the kit tests and every doc example against Manim, `--render` also renders the examples |

---

## Reference Library

| File | Contents |
|------|----------|
| `references/korean-and-typography.md` | Korean/CJK fonts, `Write()` jamo rule, `XeLaTeX`+`kotex` (font and size matching), hidden-`Tex` traps, reading speed, `edge-tts` narration |
| `references/math-education.md` | K-12 math video patterns: unit-structure preservation, right-angle markers, ghost-label ban, `z_index` table, classroom arcs, light/9:16 templates |
| `references/equations.md` | `MathTex` splitting rules (v0.20.1+), `TransformMatchingTex`, coloring, `index_labels()`, matrices/cases, Korean LaTeX (`ko_mathtex`), optional Typst, version notes |
| `references/animations.md` | Creation, removal, transforms, rate functions, `mobject.always`, `always_redraw`, `TracedPath`, `ShowPassingFlash` |
| `references/mobjects.md` | Text/MathTex, shapes, `Sector`, `Code` (v0.19+), `VGroup` vs `Group`, `Table`, matrices, CSG booleans, nonlinear transforms |
| `references/graphs-and-data.md` | `Axes`, `NumberPlane`, `BarChart`, `ChangeDecimalToValue`, `Graph`/`DiGraph`, vector fields, `ComplexPlane`, calculus plots |
| `references/camera-and-3d.md` | `MovingCameraScene`, `ThreeDScene`, fixed-in-frame vs fixed-orientation labels, `ZoomedScene`, `LinearTransformationScene` |
| `references/decorations.md` | `SurroundingRectangle`, `BackgroundRectangle`, backstroke, `Brace`, arrows, `DashedLine`, `Angle`/`RightAngle`, annotation lifecycle |
| `references/updaters-and-trackers.md` | `ValueTracker`, `mobject.always` (v0.20+), `add_updater`, `dt` updaters, `always_redraw`, `turn_animation_into_updater(..., cycle=True)` |
| `references/visual-design.md` | 12 principles, layout templates (16:9 & 9:16), dark/light/colorblind-safe palettes, bilingual typography, visual hierarchy |
| `references/scene-planning.md` | Narrative arcs, single-vs-multi-scene continuity, project layout, `plan.md` template, creative divergence prompts |
| `references/animation-design-thinking.md` | Animate vs static, beat decomposition, pacing & Korean syllable timing, dim-and-reveal, pipeline granularity |
| `references/paper-explainer.md` | 5-minute paper explainer workflow, 3 pre-code gates, first-principles equations, ML/Physics/Systems patterns |
| `references/rendering.md` | Launcher options, CLI presets, `manim.cfg` (`[CLI]`, `[video_encoder]`), sections, aspect ratios, ffmpeg stitching/audio/GIF, narration + subtitles (`edge-tts`, `add_narration`) |
| `references/production-quality.md` | Pre-code / pre-render / post-render checklists, `check_layout`, spatial coordinate budgets, 6-element cap |
| `references/troubleshooting.md` | `tex_doctor` error table, Korean/LaTeX errors, `VGroup`/`Group`, CE API crashes, silent `MathTex` pitfalls, debugging workflow |

---

## Verifying the Skill Itself

```bash
python3 "$SKILL_DIR/tests/verify_skill.py"             # static checks only (seconds, never starts Manim)
python3 "$SKILL_DIR/tests/verify_skill.py" --snippets  # + kit unit tests and every doc example executed against Manim
python3 "$SKILL_DIR/tests/verify_skill.py" --render    # + renders the example scenes and builds a contact sheet
```
