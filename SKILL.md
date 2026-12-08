---
name: manim-video
description: "Manim Community Edition (v0.20–v0.22+) animation production skill for 3Blue1Brown-style math, Korean math-education, algorithm, equation-derivation, architecture, and paper explainer videos — with verified CE APIs, Korean/CJK typography & XeLaTeX+kotex support, reusable math helpers, and ffmpeg contact-sheet visual QA."
version: 2.0.0
license: MIT
author: "aimataihmys-stack (v2.0 standalone edition; derived from SHL0MS & Hermes Agent MIT skill)"
platforms: [macos, linux, windows]
---

# Manim Video Production Pipeline (v2.0)

## When to Use

Use this skill when creating or refining programmatic animations with **Manim Community Edition (CE v0.20–v0.22+)**:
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
3. **Opacity layering directs attention.** Primary active content at `1.0`, supporting context shapes at `0.25–0.40`, structural grids/axes at `0.15–0.22`.
4. **Breathing room is mandatory.** Never jump straight from one animation to the next. Follow every reveal with `self.wait()` (`1.0–3.0s` depending on reading load).
5. **Cohesive visual language.** Share one palette, typography scale, and semantic color map across all scenes. Once a color means a concept (e.g., horizontal run = orange, vertical rise = green), keep that meaning throughout.
6. **Visual QA is non-negotiable.** Never ship from code inspection alone — extract timestamped stills and a labeled contact sheet via `scripts/qa_frames.py`, inspect every stage for text overlap, clipping, and ghost layers, and fix before final `-qh` rendering.

---

## Prerequisites & Runtime Invocation

Run the environment checker first:

```bash
bash scripts/setup.sh
```

Required stack:
- **Python 3.10+** (recommend **Python 3.12** for Manim CE v0.20–v0.22+)
- **Manim Community Edition v0.20+** (verified on **v0.22.1**)
- **LaTeX**: `pdflatex` (ASCII math) or `xelatex` + `kotex` (Korean inside `Tex`/`MathTex`/`BarChart`/`BulletedList`)
- **ffmpeg**: scene stitching, audio muxing, GIF export, and contact-sheet visual QA (`scripts/qa_frames.py`)

### Running Manim When Not Globally Installed (`uvx` Fallback)

Use `scripts/run_manim.sh` (automatically picks global `manim` or falls back to `uvx --python 3.12 --from manim manim`):

```bash
bash scripts/run_manim.sh -ql script.py SceneName
bash scripts/run_manim.sh -qh script.py SceneName
```

Or invoke `uvx` directly:

```bash
uvx --python 3.12 --from manim manim -ql script.py SceneName
```

> **macOS warning:** Do not let `uvx` default to system Python 3.9 — Manim CE v0.20+ requires Python 3.10+ (Python 3.9 fails with `ModuleNotFoundError: importlib_metadata`).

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

1. **PLAN** — Write `plan.md` with target audience, misconception, aha moment, palette, scene breakdown, and narration/caption beats.
2. **CODE** — Write `script.py` using shared constants or `lib/manim_kit.py` helpers. Keep scenes independently renderable (or use `self.next_section()` for single-scene continuity).
3. **DRAFT RENDER** — Iterate fast at `-ql` (`480p15`); inspect dense typography stills at `-qm` (`720p30`).
4. **VISUAL QA (Mandatory)** — Generate timestamped frames + a contact sheet:
   ```bash
   python3 scripts/qa_frames.py media/videos/script/480p15/SceneName.mp4 --out qa_out --interval 3
   ```
   Inspect `qa_out/contact_sheet.jpg` for: overlapping labels, card-vs-graph collisions, edge clipping, broken Hangul/tofu, and ghost text layers.
5. **PRODUCTION RENDER** — Re-render approved scenes at `-qh` (`1080p60`).
6. **STITCH & AUDIO (optional)** — Concatenate scenes and mux voiceover/BGM with `ffmpeg` (see `references/rendering.md` and `references/korean-and-typography.md`).

### Standard Project Structure

```
project-name/
├── plan.md               # Narrative arc, palette, beat-by-beat plan
├── manim.cfg             # Optional project defaults (all settings under [CLI])
├── script.py             # Scene classes (optionally importing manim_kit.py)
├── concat.txt            # ffmpeg scene list (multi-scene projects)
├── qa_out/               # Extracted QA frames + contact_sheet.jpg
├── final.mp4             # Stitched final video
└── media/                # Auto-generated by Manim
```

---

## Typography & Language Policy

Do **not** blindly enforce `"Menlo"` on Korean/CJK text. Menlo and DejaVu Sans Mono lack Hangul glyphs and trigger fallback/tofu issues. Meanwhile, Hangul syllables are full-width square (`전각`), so Korean sans-serif fonts render cleanly in Pango without Latin proportional kerning artifacts.

| Text Role | Korean / Bilingual | English-only / Code |
|-----------|-------------------|---------------------|
| **Titles, captions, UI cards** | `Pretendard` → `Apple SD Gothic Neo` → `Noto Sans CJK KR` → `NanumGothic` → `Malgun Gothic` | `Menlo` / `JetBrains Mono` / `DejaVu Sans Mono` (or bold sans for 1–3 word titles `>= 48`) |
| **Code & technical labels** | `D2Coding` → Korean sans fallback | `JetBrains Mono` → `SF Mono` → `Menlo` → `DejaVu Sans Mono` |
| **Formulas** | `MathTex(r"...")` (keep prose in `Text()`, or enable `korean_tex_template()` with `xelatex` + `kotex`) | `MathTex(r"...")` |

Use `lib/manim_kit.py`'s `pick_korean_font()` and `pick_mono_font()` (backed by `manimpango.list_fonts()`) so scripts adapt across macOS, Linux, and Windows automatically. Minimum readable size: `font_size=18` (prefer `22–28` for Korean classroom captions/labels).

---

## Battle-Tested Critical Rules (Manim CE v0.20–v0.22+)

### 1. Korean / CJK Text Animations
Never use stroke-by-stroke `Write()` on Korean `Text` headlines or sentences — it can momentarily reveal split Hangul jamo strokes. Use `FadeIn(..., shift=...)`, `GrowFromCenter`, or `ReplacementTransform` for Korean text; reserve `Write()` for `MathTex` formulas or short Latin labels.

```python
title = Text("직선의 기울기는 왜 일정할까?", font=KFONT, font_size=44, weight=BOLD)
self.play(FadeIn(title, shift=DOWN * 0.15), run_time=1.2)
```

### 2. Avoid Ghost Text-Layer Clutter
Never dim old text/label boxes with `set_opacity(0.1)` and leave them behind a new stage. Label boxes retain background fills and high `z_index`, causing illegible overlapping text in later beats.

```python
# GOOD: remove old text/label boxes completely; dim geometry-only shapes if context is needed
self.play(FadeOut(old_labels), old_shapes.animate.set_opacity(0.20))

# BAD: dimming a group that still contains Text / label_box objects
self.play(old_labeled_group.animate.set_opacity(0.12))
```

### 3. Keep Graph Lines & Labels Clear of Side Info Cards
When pairing a coordinate plane (left) with an explanatory card (right):
- Shift the plane left (`plane.shift(LEFT * 1.2)`) and clip plotted lines/curves cleanly before the card's left edge.
- Flip right-side vertical labels inward (`LEFT` instead of `RIGHT`) when an element approaches the info card.
- Keep `z_index` layers explicit: plane `0`, main curve `4`, triangles/fills `10–15`, right-angle markers `20`, point dots `25`, label boxes `30`, info cards `40`, bottom caption card `50`.

### 4. Exact Right-Angle Markers on Coordinate Geometry
Manim's `RightAngle` can flip into the wrong quadrant depending on segment orientation or non-square axis scaling. Draw corner markers explicitly with unit vectors derived from `plane.c2p(...)` (available as `right_angle_marker()` in `lib/manim_kit.py`):

```python
def right_angle_marker(plane, corner_xy, run_sign=1, rise_sign=1, size=0.20, color=YELLOW):
    c = plane.c2p(*corner_xy)
    ux = plane.c2p(1, 0) - plane.c2p(0, 0); ux = ux / np.linalg.norm(ux)
    uy = plane.c2p(0, 1) - plane.c2p(0, 0); uy = uy / np.linalg.norm(uy)
    dx = -ux * size * run_sign
    dy = uy * size * rise_sign
    m = VMobject(color=color, stroke_width=5.5)
    m.set_points_as_corners([c + dx, c + dx + dy, c + dy])
    m.set_z_index(20)
    return m
```

### 5. Slope / Constant-Rate Explainers: Preserve Unit Structure
When demonstrating that slope or rate of change stays constant for `2배`/`3배` triangles, **do not replace the `1배` unit triangles with only one giant triangle**. Keep shape-only `1배` unit triangles visible inside the larger scaled triangle (dropping redundant unit labels to avoid clutter), state the count explicitly (`1배 3개가 모여 3배`), and fade them out cleanly as a group before the next stage.

### 6. Verified Manim CE v0.20–v0.22+ API Pitfalls (No ManimGL Leakage)
- **Raw strings for LaTeX**: always `MathTex(r"\frac{1}{2}")`.
- **Splitting `MathTex` before coloring or morphing**: `set_color_by_tex()` and `TransformMatchingTex()` fail on single unsplit strings. Split with `{{...}}` double braces, multiple args, or `substrings_to_isolate=[...]`. Never use ManimGL-only `MathTex(..., t2c=...)` or `TransformMatchingTex(..., matched_keys=...)` — CE uses `tex_to_color_map={...}`, `key_map={...}`, and `transform_mismatches=True`.
- **Hidden LaTeX (`Tex`) mobjects that crash on Hangul under `pdflatex`**: `Brace.get_text()`, `BulletedList`, `BarChart(bar_names=...)`, `Axes.get_x_axis_label("한글")`, `\text{한글}` inside `MathTex`. Either set `config.tex_template = korean_tex_template()` (`xelatex` + `kotex`) or construct Pango `Text(...)` directly (`brace.put_at_tip(Text(...))`, `korean_bullet_list(...)`).
- **`VGroup` vs `Group` (accurate rule)**: `Text` and `MarkupText` **are** `VMobject`s — `VGroup(rect, Text("라벨"))` works cleanly. Use `Group` when mixing non-`VMobject`s such as `ImageMobject` or `ValueTracker`, and always use `FadeOut(Group(*self.mobjects))` for scene cleanup.
- **Animated number counters**: Never pass `font=` to default `DecimalNumber` (uses `MathTex`, raises `TypeError`), and never use `counter.animate.set_value(1000)` (morphs `"0"` directly into `"1000"`). Use `ChangeDecimalToValue(counter, 1000)` or a `ValueTracker` updater.
- **Current CE v0.19–v0.22 signatures**:
  - `Sector(radius=2, ...)` (not `outer_radius=2`)
  - `Code(code_file=..., paragraph_config={"font_size": 20})` or `Code(code_string=..., language="python")` (not `code=` or top-level `font_size=`)
  - `always_redraw(lambda: Brace(square, UP))` (takes one zero-arg callable)
  - `not_quite_there(smooth, 0.7)` or `not_quite_there(proportion=0.7)` (not `not_quite_there(0.7)`)
  - `turn_animation_into_updater(Rotating(gear, angle=TAU, run_time=8), cycle=True)` (not `rate=`)
  - `Graph(..., layout="tree", layout_config={"root_vertex": 1})` (not `root=`)
  - `manim.cfg`: place `background_color`, `quality`, `media_dir`, `tex_template` under `[CLI]` (there is no `[renderer]` or `[tex]` section).
- **Edge buffer & width clamping**: keep `.to_edge(..., buff >= 0.4)` (or `0.26–0.35` only for dedicated full-width caption bars with explicit safe margins), clamp long text with `scale_to_fit_width(config.frame_width - 1.2)`, and never animate a mobject before adding it to the scene.

---

## Performance & Quality Presets

| Flag | Resolution | FPS | Purpose |
|------|-----------|-----|---------|
| `-ql` | 854×480 | 15 | Fast layout & timing iteration |
| `-qm` | 1280×720 | 30 | Typography / Korean label verification & web delivery |
| `-qh` | 1920×1080 | 60 | Final production render |
| `-qk` | 3840×2160 | 60 | 4K export |

Always iterate at `-ql`, verify frames with `scripts/qa_frames.py`, then render final `-qh`.

---

## Bundled Tools & Helpers

| Path | Purpose |
|------|---------|
| `scripts/setup.sh` | Checks Python, Manim CE (`PATH` or `uvx` Python 3.12), LaTeX (`pdflatex`/`xelatex`/`kotex`), `ffmpeg`, and installed Korean/mono Pango fonts |
| `scripts/run_manim.sh` | Portable Manim launcher with automatic `uvx --python 3.12 --from manim` fallback |
| `scripts/qa_frames.py` | Extracts timestamped frames, creates a labeled `contact_sheet.jpg`, and verifies resolution/duration/fps via `ffprobe` |
| `lib/manim_kit.py` | Reusable Korean & math-education Manim helpers: palettes, font auto-detection, `korean_tex_template()`, `caption_card`, `info_card`, `label_box`, `right_angle_marker`, `slope_triangle`, `korean_bullet_list`, `safe_fadeout` |
| `examples/smoke_korean_math.py` | End-to-end verified Korean math demo scene exercising typography, slope unit triangles, formula morphing, and animated counters |
| `tests/verify_skill.py` | Automated skill self-test (frontmatter, links, banned broken API patterns, syntax, optional `--render` Manim v0.22+ smoke check) |

---

## Reference Library

| File | Contents |
|------|----------|
| `references/korean-and-typography.md` | Korean/CJK fonts, `Write()` jamo rule, `XeLaTeX`+`kotex`, hidden `Tex` traps, Korean reading speed & `edge-tts` narration |
| `references/math-education.md` | Korean K-12 math video patterns: unit-structure preservation, coordinate right-angle markers, ghost-label ban, 5-stage classroom arcs, light/9:16 templates |
| `references/animations.md` | Creation, removal, transforms, `TransformMatchingTex`, rate functions, `mobject.always`, `always_redraw`, `TracedPath`, `ShowPassingFlash` |
| `references/mobjects.md` | Text/MathTex, shapes, `Sector`, `Code` (v0.19+), `VGroup` vs `Group`, `Table`, matrices, CSG booleans, nonlinear transforms |
| `references/equations.md` | Raw strings, `{{...}}` splitting, `tex_to_color_map`, `TransformMatchingTex`, `index_labels()`, matrices/cases, Korean LaTeX |
| `references/graphs-and-data.md` | `Axes`, `NumberPlane`, `BarChart`, `ChangeDecimalToValue`, `Graph`/`DiGraph`, vector fields, `ComplexPlane`, calculus plots |
| `references/camera-and-3d.md` | `MovingCameraScene`, `ThreeDScene`, `add_fixed_in_frame_mobjects` vs `add_fixed_orientation_mobjects`, `ZoomedScene`, `LinearTransformationScene` |
| `references/decorations.md` | `SurroundingRectangle`, `BackgroundRectangle`, `set_stroke(..., background=True)`, `Brace`, arrows, `DashedLine`, `Angle`/`RightAngle`, lifecycle |
| `references/updaters-and-trackers.md` | `ValueTracker`, `mobject.always` (v0.20+), `add_updater`, `dt` updaters, `always_redraw`, `turn_animation_into_updater(..., cycle=True)` |
| `references/visual-design.md` | 12 principles, layout templates (16:9 & 9:16), dark/light/colorblind-safe palettes, bilingual typography, visual hierarchy |
| `references/scene-planning.md` | Narrative arcs (Discovery, Misconception-Correction, Proof, Comparison, Build-Up), single-vs-multi-scene continuity, `plan.md` template |
| `references/animation-design-thinking.md` | Animate vs static decision, beat decomposition, pacing & Korean syllable timing, dim-and-reveal, pipeline granularity |
| `references/paper-explainer.md` | 5-minute research paper explainer workflow, 3 pre-code gates, first-principles equations, ML/Physics/Systems visual patterns |
| `references/rendering.md` | CLI presets, `manim.cfg` (`[CLI]`), `--save_sections`, `-n start,end`, ffmpeg stitching/audio/GIF, `edge-tts` & `manim-voiceover` |
| `references/production-quality.md` | Pre-code, pre-render, and ffmpeg contact-sheet post-render QA checklists, spatial coordinate budgets, 6-element cap |
| `references/troubleshooting.md` | LaTeX/Unicode/Korean errors, `VGroup`/`Group` & `pointwise_become_partial`, Pango tofu, updater conflicts, cache/debugging strategy |

---

## Creative Divergence (Only When Experimental/Unconventional Style Is Requested)

When the user explicitly asks for an experimental or fresh pedagogical angle, apply one of these before drafting `plan.md`:
- **SCAMPER**: Substitute the visual metaphor (e.g., number line → winding circle), Combine geometric + algebraic views side-by-side, Reverse the derivation from result to axiom, Modify a parameter drastically (10× zoom/rate), or Eliminate notation to explain purely through motion.
- **Assumption Reversal**: List standard textbook conventions (left-to-right, static figure, symbol-first) and invert one deliberately to reveal hidden structure.
