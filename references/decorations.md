# Decorations and Visual Polish (Manim CE v0.20.1–v0.22)

Decorations highlight, annotate, and frame content. Follow a strict **Appear → Hold → Disappear** lifecycle so finished annotations never turn into visual clutter.

---

## 1. `SurroundingRectangle` & `BackgroundRectangle`

```python
# Highlight a specific term in a split MathTex equation
eq = MathTex(r"E", r"=", r"m", r"c^2", font_size=52)
box = SurroundingRectangle(eq[2:], color=YELLOW, buff=0.12, corner_radius=0.1, stroke_width=2.5)
note = Text("질량-에너지", font=KFONT, font_size=22, color=YELLOW).next_to(box, DOWN, buff=0.2)

self.play(Create(box), FadeIn(note))
self.wait(1.5)
self.play(FadeOut(box), FadeOut(note))

# Semi-transparent box behind text over dense graphics
bg = BackgroundRectangle(eq, fill_opacity=0.72, buff=0.18, color=BLACK)

# Even cleaner over curves: dark text backstroke (3Blue1Brown style)
note.set_stroke(BLACK, width=5, background=True)
```

> Never leave dimmed `BackgroundRectangle` / `label_box` objects on screen between stages — fade them out completely (`FadeOut`) so their opaque fills do not obscure later elements.

---

## 2. `Brace` and `BraceBetweenPoints` (Korean-Safe!)

```python
brace = Brace(eq[2:], DOWN, color=YELLOW)

# ASCII/LaTeX only (uses Tex internally — CRASHES on Korean under default pdflatex!):
# label = brace.get_text("mass-energy")

# Korean-safe & works on every setup (zero LaTeX dependency):
label = Text("이 두 항의 곱", font=KFONT, font_size=22, color=YELLOW)
brace.put_at_tip(label)
self.play(GrowFromCenter(brace), FadeIn(label))

# Between arbitrary points
span = BraceBetweenPoints(point_a, point_b, direction=UP, color=BLUE)
```

---

## 3. Arrows, Curved Arrows, and `LabeledArrow`

```python
PRIMARY = "#58C4DD"

arrow = Arrow(
    start=label.get_bottom(),
    end=target.get_top(),
    color=YELLOW,
    stroke_width=2.5,
    buff=0.12,
    max_tip_length_to_length_ratio=0.16,
)

curved = CurvedArrow(
    start_point=source.get_right(),
    end_point=target.get_left(),
    angle=PI / 4,
    color=PRIMARY,
)

# Minimum readable size is font_size=18 (avoid 16 or smaller)
labeled = LabeledArrow(
    Text("기울기", font=KFONT, font_size=20, color=WHITE),
    start=LEFT * 2,
    end=RIGHT * 2,
    color=RED,
)
```

---

## 4. `DashedLine`, `Angle`, and `RightAngle`

```python
# Asymptotes / construction lines
asymptote = DashedLine(axes.c2p(2, -3), axes.c2p(2, 3), color=YELLOW, dash_length=0.15)
dashed_circle = DashedVMobject(Circle(radius=2, color=BLUE), num_dashes=30)

# Angle arc
l1 = Line(ORIGIN, RIGHT * 2)
l2 = Line(ORIGIN, UP * 2 + RIGHT)
ang = Angle(l1, l2, radius=0.5, color=YELLOW)
theta = MathTex(r"\theta", font_size=28, color=YELLOW).move_to(
    Angle(l1, l2, radius=0.82).point_from_proportion(0.5)
)

# Standard RightAngle (good for simple 1:1 Euclidean lines)
ra = RightAngle(l1, Line(ORIGIN, UP * 2), length=0.28, color=YELLOW)
```

> **Coordinate-plane slope triangles:** When axes have unequal `x_length`/`y_length` or when segment direction flips the `RightAngle` quadrant outside the triangle, use `right_angle_marker(plane, corner_xy, ...)` from `lib/manim_kit.py` (see `references/math-education.md`).

---

## 5. `Cross` and `Underline`

```python
cross = Cross(wrong_eq, color=RED, stroke_width=4)
self.play(Create(cross))

underline = Underline(important_text, color=YELLOW, stroke_width=3.5)
self.play(Create(underline))
```

---

## 6. Color Highlighting (Isolate or Split `MathTex` First)

`set_color_by_tex` matches a whole part or an isolated substring **exactly**; on an unsplit formula it colors nothing. Splitting rules: `references/equations.md`.

```python
# Method 1: Text with t2c
msg = Text("기울기는 일정한 변화율이다", font=KFONT, font_size=32, t2c={"기울기": YELLOW, "변화율": BLUE})

# Method 2: isolate substrings for color only (exact keys; this adds no indexable parts)
eq = MathTex(
    r"\nabla L = -\frac{\partial L}{\partial w}",
    substrings_to_isolate=[r"\nabla", r"\partial"],
)
eq.set_color_by_tex(r"\nabla", BLUE)
eq.set_color_by_tex(r"\partial", RED)  # colors both occurrences

# Method 3: Multi-argument MathTex indexing (use this when a term must move or be boxed)
eq2 = MathTex(r"a", r"+", r"b", r"=", r"c")
eq2[0].set_color(RED)
eq2[2].set_color(BLUE)
eq2[4].set_color(GREEN)
```

---

## 7. Annotation Lifecycle

1. **Appear** (`Create` / `GrowFromCenter` / `FadeIn`)
2. **Hold** (`self.wait(1.2–2.0)`) so viewers read the callout
3. **Disappear** (`FadeOut`) before introducing the next beat
