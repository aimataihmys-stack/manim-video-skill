# Equations and LaTeX Reference (Manim CE v0.20.1–v0.22, verified on v0.22.1)

## Basic LaTeX

```python
eq = MathTex(r"E = mc^2")
aligned = MathTex(r"f(x) &= x^2 + 2x + 1 \\ &= (x + 1)^2")
```

**Always use raw strings (`r""`)** for every LaTeX string (`"\frac"` becomes form-feed + `rac`; `"\nabla"` becomes a newline + `abla` and renders the wrong glyphs without any error).

---

## How `MathTex` Splits into Parts (Read This Before Coloring or Morphing)

`eq[i]`, `len(eq)`, `index_labels(eq)` and `TransformMatchingTex` only see **top-level parts**. Each part carries `part.tex_string`, and that exact string is the key `TransformMatchingTex` matches on.

Rules measured on Manim CE v0.22.1 (identical on v0.20.1 and v0.21.0):

1. **Parts come from two things only:** separate positional arguments, and `{{...}}` groups.
2. **`{{` opens a group only at the start of the string or directly after whitespace.** After any other character it is left as ordinary braces — no error, no split.
3. **Text between groups is a part of its own, spaces included** (`" + "`, not `"+"`). A lone space between two groups becomes an empty `" "` part.
4. **`substrings_to_isolate` and `tex_to_color_map` add no parts.** They only tag glyphs so they can be colored.
5. **`set_color_by_tex(tex, color)` is an exact match** against a whole part's `tex_string` or an isolated substring. A near miss colors nothing and raises nothing.
6. **Splitting does not change the layout — except under a math accent.** The whole expression is compiled once; glyph positions are identical to the unsplit formula (fractions, roots, exponents, `\overline` included). The exception: when the base of `\bar`, `\hat`, `\vec`, `\tilde` or `\dot` becomes a part of its own or an isolated substring, TeX no longer sees a single character under the accent and drops its slant correction, so the accent can shift sideways (measured at `font_size=48`: the bar of `\bar{\psi}` by 0.055 units, the hat of `\hat{f}` by 0.07, the arrow of `\vec{a}` not at all). Keep an accented symbol whole: `r"\bar{\psi}"` as one part or one key.
7. **Repeated keys are all matched, in order of appearance.** When the same `tex_string` occurs several times in a formula, `TransformMatchingTex` matches every occurrence — none of them takes the mismatch path, with or without `transform_mismatches=True`. Which occurrence goes where is decided by position, not by meaning (table below).

| You write | Top-level parts (`[p.tex_string for p in eq]`) |
|---|---|
| `MathTex("a^2", "+", "b^2", "=", "c^2")` | `a^2`, `+`, `b^2`, `=`, `c^2` |
| `MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")` | `a^2`, `␣+␣`, `b^2`, `␣=␣`, `c^2` |
| `MathTex(r"{{E}} = {{m}} {{c^2}}")` | `E`, `␣=␣`, `m`, `␣`, `c^2` |
| `MathTex(r"{{E}} = {{m}}{{c^2}}")` — unsplit: no space before the last `{{` | `E`, `␣=␣`, `m`, `{{c^2}}` (unsplit) |
| `MathTex(r"({{C}} + {{B}})")` — `C` unsplit: `{{` right after `(` | `({{C}} +␣`, `B`, `)` (C stays unsplit) |
| `MathTex(r"\frac{{{b}}}{{{a}}}")` — unsplit | one part |
| `MathTex(r"\frac{ {{b}} }{ {{a}} }")` | `\frac{␣`, `b`, `␣}{␣`, `a`, `␣}` |
| `MathTex(r"a^2+b^2=c^2", substrings_to_isolate=["a", "b", "c"])` | one part (colorable, not indexable) |

(`␣` marks a space that is part of the `tex_string`.)

How repeated keys travel (rule 7), measured on v0.22.1 by tracking each part through the animation (`tests/test_kit.py` pins the same on v0.20.1 and v0.21.0):

| Occurrences of one key, source → target | What `TransformMatchingTex` does |
|---|---|
| 2 → 2 | 1st moves to the 1st, 2nd to the 2nd — in order of appearance, crossing other terms if it has to |
| 1 → 3 | the one part moves to the 1st; two invisible copies of it fade in while flying to the 2nd and 3rd |
| 3 → 1 | the 1st moves to the one target; the 2nd and 3rd fly there as well and fade out on the way |
| 2 → 3 | the 1st moves to the 1st and, as a fading-in copy, to the 2nd; the 2nd moves to the 3rd |

To send one particular occurrence to a particular place, give it a key of its own on both sides: `"{a}"` renders exactly like `"a"` but only matches `"{a}"`. `tex_match_report(src, dst)` lists the repeated keys with their counts.

### 1. Separate Arguments (Most Predictable — Parts Equal the Arguments)

```python
eq = MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")
eq[0].set_color(RED)
eq[4].set_color(GREEN)

# Pieces may cut through braces: the numerator and denominator become their own parts
frac = MathTex(r"m = \frac{", r"2", r"}{", r"4", r"}")

# Build incrementally
parts = MathTex(r"f(x)", r"=", r"\sum_{n=0}^{\infty}", r"\frac{f^{(n)}(a)}{n!}", r"(x-a)^n")
self.play(Write(parts[0:2]))
self.wait(0.5)
self.play(Write(parts[2]))
self.wait(0.5)
self.play(Write(parts[3:]))
```

### 2. Double Braces `{{...}}` (Compact — Mind the Space Before `{{`)

```python
step1 = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")
step2 = MathTex(r"{{a^2}} = {{c^2}} - {{b^2}}")

self.play(Write(step1), run_time=1.5)
self.wait(1.2)
self.play(
    TransformMatchingTex(
        step1,
        step2,
        key_map={" + ": " - "},  # keys are the parts' exact tex_string, spaces included
        path_arc=PI / 3,
    ),
    run_time=1.6,
)
```

Write `{{a^2}}` without inner spaces (`{{ a^2 }}` makes the key `" a^2 "`), and put a space — or the start of the string — in front of every `{{`.

### 3. `substrings_to_isolate` + `tex_to_color_map` (Color Only)

```python
lagrangian = MathTex(
    r"\mathcal{L} = \bar{\psi}(i \gamma^\mu D_\mu - m)\psi - \tfrac{1}{4}F_{\mu\nu}F^{\mu\nu}",
    substrings_to_isolate=[r"D_\mu", r"\gamma^\mu"],
    # "\bar{\psi}" is a key of its own so that the bar keeps its place (rule 6)
    tex_to_color_map={r"\bar{\psi}": BLUE, r"\psi": BLUE, r"F_{\mu\nu}": YELLOW},
)
lagrangian.set_color_by_tex(r"D_\mu", RED)  # exact isolated substring
```

`len(lagrangian) == 1`: every occurrence is colored, but `lagrangian[1]`, `index_labels(lagrangian)` and `TransformMatchingTex` cannot address the isolated pieces. Use method 1 or 2 when a term must move or be indexed.

> **Trap: the keys are plain substrings, so they also match inside command names.** Two outcomes, both measured on v0.22.1:
>
> - *LaTeX error.* `substrings_to_isolate=["a"]` on `\frac{a}{b}` cuts `\frac` into `\fr` + `a` + `c` (`Undefined control sequence`); `"g"` does the same to `\right`, `"t"` to `\text`.
> - *A different formula, no error.* A key that is the beginning of a longer command splits that command: `tex_to_color_map={r"\in": RED}` turns `\infty` into `\in` + `fty` (rendered "∈fty"), `r"\le"` breaks `\left(`, `r"\sin"` breaks `\sinh`, `r"\cdot"` breaks `\cdots`.
>
> **Separate parts do not protect you:** `split_mathtex("x", "=", r"\frac{", "b", "}{", "a", "}", tex_to_color_map={"a": RED})` looks safe because `a` is its own part, yet the key is applied to every part and cuts the `\frac{` piece. `split_mathtex` and `ko_mathtex` refuse such a key before LaTeX runs (`isolation_cuts(tex, keys)` is the check; `tests/verify_skill.py` applies it to the examples in the docs). When the terms are already parts, color them with `color_mathtex(eq, {"a": RED})`, which only touches whole parts. With plain `MathTex`, keep keys long enough to be unique.

> **ManimGL warning (do not use in Manim CE):** `t2c=...` on `MathTex` and `matched_keys=...` on `TransformMatchingTex` are ManimGL-only and raise `TypeError`. Use `tex_to_color_map=...` and `key_map=...` + `transform_mismatches=True` (or `fade_transform_mismatches=True`).

### Checking the Split Instead of Trusting It

An unsplit formula still renders, so verify while drafting (helpers from `lib/manim_kit.py`):

```python
from manim_kit import color_mathtex, mathtex_parts, split_mathtex, tex_match_report

src = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")
dst = MathTex(r"{{a^2}} = {{c^2}} - {{b^2}}")
print(mathtex_parts(src))            # ['a^2', ' + ', 'b^2', ' = ', 'c^2']
print(tex_match_report(src, dst))    # which parts match, fade in, or fade out

# split_mathtex = MathTex(*parts) that raises if the parts are not exactly the arguments
eq = split_mathtex(r"E", r"=", r"m", r"c^2")
# color_mathtex = set_color_by_tex that raises when a key matches nothing
color_mathtex(eq, {"E": BLUE, "m": RED, "c^2": GREEN})
```

`tex_match_report` also prints `repeated keys (source -> target occurrences)` when a key occurs more than once (rule 7).

---

## Debugging Part Indices with `index_labels`

Overlay indices in a quick `-ql -s` still check:

```python
from manim import index_labels

eq = MathTex(r"{{a}} ^2 + {{b}} ^2 = {{c}} ^2", font_size=60)
self.add(eq, index_labels(eq))        # one label per top-level part
# For a formula that is a single part, label its glyphs instead: index_labels(eq[0])
```

Remove `index_labels(eq)` before the final render.

---

## Selective Color with `set_color_by_tex`

Isolate the terms first, then pass each part's exact `tex_string`:

```python
eq = MathTex(r"{{E}} = {{m}} {{c^2}}", font_size=56)
eq.set_color_by_tex("E", BLUE)
eq.set_color_by_tex("m", RED)
eq.set_color_by_tex("c^2", GREEN)
```

---

## Multi-Step Derivation Pattern

Give every term that must travel between lines its own part, with the same `tex_string` on each line. **Split first, then color the parts with `color_mathtex`** — not with `tex_to_color_map`, whose keys are plain substrings (`a` and `c` would also match inside `\frac`):

```python
from manim_kit import color_mathtex, split_mathtex

COLORS = {"a": BLUE, "b": TEAL, "c": GREEN}


def line(*parts):
    # one shared color map for every line; missing_ok skips terms a line does not have
    return color_mathtex(split_mathtex(*parts, font_size=52), COLORS, missing_ok=True)


lines = [
    line("a", "x", "^2", "+", "b", "x", "+", "c", "=", "0"),
    line("x", "^2", "+", r"\frac{", "b", "}{", "a", "}", "x", "+", r"\frac{", "c", "}{", "a", "}", "=", "0"),
    line("x", "^2", "+", r"\frac{", "b", "}{", "a", "}", "x", "=", "-", r"\frac{", "c", "}{", "a", "}"),
]

self.play(Write(lines[0]), run_time=1.5)
self.wait(1.2)
for prev, nxt in zip(lines, lines[1:]):
    self.play(TransformMatchingTex(prev, nxt, transform_mismatches=True, path_arc=PI / 4), run_time=1.5)
    self.wait(1.4)
```

In these lines `x`, `+`, `a`, `\frac{`, `}{` and `}` occur more than once, so rule 7 applies: occurrences are paired in order. From the first line to the second, the single `a` serves both denominators (it moves to the first, a copy fades in at the second); from the second to the third, the two fractions keep their order (first to first, second to second). If a step needs a particular occurrence to go somewhere else, write that occurrence as `"{a}"` on both lines.

Or keep history visible above by dimming and morphing a copy:

```python
s1 = MathTex(r"{{a}} x^2 + {{b}} x + {{c}} = 0")
s2 = MathTex(r"x^2 + \frac{ {{b}} }{ {{a}} } x + \frac{ {{c}} }{ {{a}} } = 0").next_to(s1, DOWN, buff=0.7)
self.play(Write(s1))
self.wait(1.2)
self.play(s1.animate.set_opacity(0.4), TransformMatchingTex(s1.copy(), s2))
```

Here `a`, `b`, `c` match and fly into the fractions; everything else cross-fades.

---

## Highlighting & Annotations

```python
eq = MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")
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

Do not leave an empty line inside a multi-line LaTeX string (`Paragraph ended before \align* was complete`), and do not start a new part right before `\hline` or `\multicolumn` (`Misplaced \noalign`).

For element-wise matrix animations, use `IntegerMatrix`, `DecimalMatrix`, or `MobjectMatrix` (see `references/mobjects.md`).

---

## Korean Inside LaTeX (`XeLaTeX` + `kotex`)

To render Korean inside `Tex`, `MathTex(r"\text{...}")`, `Brace.get_text`, or `BarChart(bar_names=...)`:

<!-- snippet: korean-tex -->
```python
from manim_kit import use_korean_tex

use_korean_tex()  # XeLaTeX + kotex; Hangul uses the same font pick_korean_font() gives Text

label = Tex(r"기울기 $m = \frac{\Delta y}{\Delta x}$", font_size=40)
cases = MathTex(r"f(x) = \begin{cases} x^2 & (x \ge 0\text{일 때}) \\ -x^2 & (x < 0\text{일 때}) \end{cases}")
```

- **In math mode, wrap Hangul in `\text{...}`.** Bare Hangul in `MathTex(r"기울기 = m")` or `Tex(r"$기울기$")` compiles without error and simply disappears (zero glyphs), even with kotex active.
- **`ko_mathtex(...)` does the wrapping and checks the result.** It is `MathTex` with every math-mode Hangul run put inside `\text{...}`, and it raises `HangulDroppedError` if a Hangul group still rendered no glyphs (a template without kotex, a font without Hangul):

<!-- snippet: korean-tex -->
```python
from manim_kit import ko_mathtex, use_korean_tex

use_korean_tex()
eq = ko_mathtex(r"기울기", "=", r"\frac{", "세로", "}{", "가로", "}")  # parts: \text{기울기}, =, \frac{, \text{세로}, ...
cases = ko_mathtex(r"f(x) = \begin{cases} x^2 & (x \ge 0일 때) \\ -x^2 & (x < 0일 때) \end{cases}")
```

- **Keys after `ko_mathtex` are the wrapped strings.** The argument `"세로"` becomes the part `\text{세로}`; use that string — `wrap_hangul_in_text("세로")` returns it — as the key for `color_mathtex`, `set_color_by_tex`, `key_map` and when comparing parts. Hangul that was already inside `\text{...}` is left as written.
- `use_korean_tex()` raises a clear error if `xelatex`, `kotex.sty` or `xetexko.sty` is missing; `use_korean_tex(required=False)` returns `False` instead so the scene can fall back to `VGroup(Text(...), MathTex(...))`.
- Details, font matching, and the hidden-`Tex` traps: `references/korean-and-typography.md`.

---

## When LaTeX Fails to Compile

Manim prints `latex error converting to dvi ... the log file: <path>`. Run the bundled diagnosis on that log (or on the media folder to pick the newest one):

```bash
python3 scripts/tex_doctor.py media/Tex/<hash>.log
python3 scripts/tex_doctor.py media            # newest log under media/Tex
```

It extracts the real `!` error lines and names the usual cause — Hangul under `pdflatex`, a non-raw string, an isolation key cutting a control word, a split before `\hline`, a missing package or font — with the fix. When a render started through `scripts/run_manim.sh` fails on LaTeX, the same summary is appended to stderr automatically. See `references/troubleshooting.md`.

---

## Optional: Typst Instead of LaTeX (`Typst`, `MathTypst`)

Manim CE ships Typst mobjects; they need the extra `typst` Python package and no TeX installation. Measured on Manim CE v0.22.1 with `typst` 0.15.2 (this skill's other examples and helpers stay LaTeX-based):

```bash
MANIM_WITH=typst bash scripts/run_manim.sh -ql script.py SceneName   # uvx --with typst
```

<!-- snippet: requires=typst -->
```python
eq = MathTypst("{{ a^2 + b^2 : lhs }} = {{ c^2 : rhs }}")  # Typst math syntax, labeled groups
eq.select("lhs").set_color(RED)
eq.select("rhs").set_color(BLUE)

ko = Typst("기울기 $m = 1/2$")  # Hangul renders without kotex or XeLaTeX

src = MathTypst("a^2 + b^2 = c^2")
dst = MathTypst("c^2 = a^2 + b^2")
self.add(src)
self.play(TransformMatchingShapes(src, dst))  # TransformMatchingTex raises AssertionError on Typst mobjects
```

- **Different syntax.** Typst math, not LaTeX: `(Delta y) / (Delta x)` for a fraction, `"text"` for words inside math.
- **Different grouping.** `{{ content : label }}` + `eq.select("label")`. The `MathTex` rules above (parts, `tex_string`, `set_color_by_tex`, `TransformMatchingTex`) do not apply; morph with `TransformMatchingShapes`.
- **Without the package** every Typst mobject raises `ImportError: TypstMobject requires the 'typst' Python package`.
- **Speed (this Mac):** ten new formulas took 1.1 s with `MathTypst` and 3.7 s with `MathTex` (pdflatex, empty cache). Both cache their output afterwards.
- Not covered by this skill's kit: `ko_mathtex`, `split_mathtex`, `tex_match_report` and `scripts/tex_doctor.py` are LaTeX-only.

---

## Version Notes (Measured, Not Assumed)

`MathTex` was rewritten in v0.20.0 ([PR #4515](https://github.com/ManimCommunity/manim/pull/4515)). That release split at every `{{` and `}}`, including the ones that occur naturally in LaTeX ([issue #4601](https://github.com/ManimCommunity/manim/issues/4601)), and v0.20.1 replaced it with the current rule ([PR #4602](https://github.com/ManimCommunity/manim/pull/4602)). **Use v0.20.1 or newer; this skill is verified on v0.22.1.** Behavior measured with `tests/probe_mathtex_versions.py`:

| Behavior | v0.19.2 | v0.20.0 | v0.20.1 / v0.21.0 / v0.22.1 |
|---|---|---|---|
| `{{...}}` after a space or at string start | splits | splits | splits |
| `{{m}}{{c^2}}`, `({{C}}` (no space before `{{`) | splits | splits | **not split** |
| `\frac{{{b}}}{{{a}}}` | LaTeX error | LaTeX error | compiles as one part |
| Pieces that cut through braces: `\frac{ {{b}} }{ {{a}} }`, `MathTex(r"\frac{", "2", "}{", "4", "}")` | LaTeX error (each part compiled alone) | works | works |
| `substrings_to_isolate` / `tex_to_color_map` | add top-level parts | **no parts added** | no parts added |
| `set_color_by_tex("a", ...)` on part `a^2` | colors it (substring match) | **nothing** (exact match) | nothing (exact match) |
| `get_parts_by_tex()` | exists | **removed** | removed |

Everything in this file follows the v0.20.1+ column. The recommended forms (separate arguments, or `{{` after a space) split the same way on v0.20.0 through v0.22.1. `bash scripts/setup.sh` warns when the installed Manim is older than v0.20.1 or a pre-release; `MANIM_VERSION=0.22.1 bash scripts/run_manim.sh ...` pins the verified release.
