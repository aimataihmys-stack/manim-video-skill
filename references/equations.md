# Equations and LaTeX Reference (Manim CE v0.20–v0.22+)

## Basic LaTeX

```python
eq = MathTex(r"E = mc^2")
aligned = MathTex(r"f(x) &= x^2 + 2x + 1 \\ &= (x + 1)^2")
```

**Always use raw strings (`r""`)** for every LaTeX string (`"\frac"` becomes form-feed + `rac`).

---

## Splitting `MathTex` (Required for Coloring & Morphing)

A single unsplit string like `MathTex(r"E = mc^2")` produces **1 submobject**. Calling `set_color_by_tex("E", BLUE)` or `TransformMatchingTex` on an unsplit string will color the entire equation or fail to match sub-terms!

Manim CE v0.20+ supports **three reliable splitting methods**:

### 1. Double-Brace Isolation `{{...}}` (Cleanest for `TransformMatchingTex`)
```python
step1 = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")
step2 = MathTex(r"{{a^2}} = {{c^2}} - {{b^2}}")

self.play(Write(step1), run_time=1.5)
self.wait(1.2)
self.play(
    TransformMatchingTex(
        step1,
        step2,
        key_map={"+": "-"},
        path_arc=PI / 3,
    ),
    run_time=1.6,
)
```

### 2. Multiple Positional Arguments (Explicit Indexing)
```python
eq = MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")
eq[0].set_color(RED)
eq[4].set_color(GREEN)

# Build incrementally
parts = MathTex(r"f(x)", r"=", r"\sum_{n=0}^{\infty}", r"\frac{f^{(n)}(a)}{n!}", r"(x-a)^n")
self.play(Write(parts[0:2]))
self.wait(0.5)
self.play(Write(parts[2]))
self.wait(0.5)
self.play(Write(parts[3:]))
```

### 3. `substrings_to_isolate` + `tex_to_color_map`
```python
lagrangian = MathTex(
    r"\mathcal{L} = \bar{\psi}(i \gamma^\mu D_\mu - m)\psi - \tfrac{1}{4}F_{\mu\nu}F^{\mu\nu}",
    substrings_to_isolate=[r"\psi", r"D_\mu", r"\gamma^\mu", r"F_{\mu\nu}"],
    tex_to_color_map={r"\psi": BLUE, r"F_{\mu\nu}": YELLOW},
)
```

> **Trap to avoid:** Do not isolate single Latin letters that appear inside LaTeX control words (e.g., isolating `"g"` slices `\right` into `\ri` + `g` + `ht` and breaks compilation). Prefer `{{...}}` double braces or multi-arg splitting.

> **ManimGL warning (Do NOT use in Manim CE):** `t2c=...` on `MathTex` and `matched_keys=...` on `TransformMatchingTex` are ManimGL-only and raise `TypeError` in Manim CE. Use `tex_to_color_map=...` on `MathTex` and `{{...}}` + `key_map=...` + `transform_mismatches=True` (or `fade_transform_mismatches=True`) on `TransformMatchingTex`.

---

## Debugging Submobject Indices with `index_labels`

When coloring or boxing individual parts of a complex formula, overlay indices in a quick `-ql -s` still check:

```python
from manim import index_labels

eq = MathTex(r"{{a}}^2 + {{b}}^2 = {{c}}^2", font_size=60)
self.add(eq, index_labels(eq))
```

Remove `index_labels(eq)` before final render.

---

## Selective Color with `set_color_by_tex`

Always isolate terms first:

```python
eq = MathTex(r"{{E}} = {{m}}{{c^2}}", font_size=56)
eq.set_color_by_tex("E", BLUE)
eq.set_color_by_tex("m", RED)
eq.set_color_by_tex("c^2", GREEN)
```

---

## Multi-Step Derivation Pattern

```python
kw = dict(font_size=56, tex_to_color_map={"A": BLUE, "B": TEAL, "C": GREEN})
lines = [
    MathTex(r"{{A}}^2 + {{B}}^2 = {{C}}^2", **kw),
    MathTex(r"{{A}}^2 = {{C}}^2 - {{B}}^2", **kw),
    MathTex(r"{{A}}^2 = ({{C}} + {{B}})({{C}} - {{B}})", **kw),
    MathTex(r"{{A}} = \sqrt{({{C}} + {{B}})({{C}} - {{B}})}", **kw),
]

self.play(Write(lines[0]), run_time=1.5)
self.wait(1.2)
for prev, nxt in zip(lines, lines[1:]):
    self.play(
        TransformMatchingTex(
            prev,
            nxt,
            transform_mismatches=True,
            key_map={"+": "-"},
            path_arc=PI / 4,
        ),
        run_time=1.5,
    )
    self.wait(1.4)
```

Or keep history visible above by dimming and morphing a copy:

```python
s1 = MathTex(r"{{a}}x^2 + {{b}}x + {{c}} = 0")
s2 = MathTex(r"x^2 + \frac{{{b}}}{{{a}}}x + \frac{{{c}}}{{{a}}} = 0").next_to(s1, DOWN, buff=0.7)
self.play(Write(s1))
self.wait(1.2)
self.play(s1.animate.set_opacity(0.4), TransformMatchingTex(s1.copy(), s2))
```

---

## Highlighting & Annotations

```python
highlight = SurroundingRectangle(eq[2], color=YELLOW, buff=0.1)
self.play(Create(highlight))
self.play(Indicate(eq[4], color=YELLOW))

# English LaTeX brace label
brace = Brace(eq, DOWN, color=YELLOW)
en_label = brace.get_text("Pythagorean Theorem")

# Korean-safe brace label (never pass Hangul to brace.get_text under pdflatex)
ko_label = Text("피타고라스 정리", font=KFONT, font_size=24, color=YELLOW)
brace.put_at_tip(ko_label)
self.play(GrowFromCenter(brace), FadeIn(ko_label))
```

---

## Matrices, Piecewise Cases, and `tex_environment`

`amsmath` and `amssymb` are loaded by default:

```python
# Matrices
MathTex(r"\begin{bmatrix} 1 & 0 \\ 0 & 1 \end{bmatrix}")
MathTex(r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}")
MathTex(r"\begin{vmatrix} a & b \\ c & d \end{vmatrix}")

# Piecewise function
MathTex(r"""
    f(x) = \begin{cases}
        x^2  & \text{if } x \ge 0 \\
        -x^2 & \text{if } x < 0
    \end{cases}
""")

# Multi-line aligned (MathTex wraps in align* by default; override with tex_environment)
MathTex(r"""
    \nabla \cdot \mathbf{E} &= \frac{\rho}{\epsilon_0} \\
    \nabla \cdot \mathbf{B} &= 0
""")
MathTex(r"a = b \\ c = d", tex_environment="gather*")
```

For element-wise matrix animations, use `IntegerMatrix`, `DecimalMatrix`, or `MobjectMatrix` (see `references/mobjects.md`).

---

## Korean Inside LaTeX (`XeLaTeX` + `kotex`)

To render Korean inside `Tex`, `MathTex(\text{...})`, `Brace.get_text`, or `BarChart(bar_names=...)`:

```python
tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
tpl.add_to_preamble(r"\usepackage{kotex}")
config.tex_template = tpl

eq = Tex(r"기울기 $m = \frac{\Delta y}{\Delta x}$", font_size=40)
```

If `kotex` is not installed on the target machine, keep Korean prose in `Text(..., font=KFONT)` and combine with `MathTex(r"...")` inside a `VGroup` (see `references/korean-and-typography.md`).
