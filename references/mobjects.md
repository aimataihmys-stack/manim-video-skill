# Mobjects Reference (Manim CE v0.20.1–v0.22)

Everything visible on screen is a `Mobject`. Vector shapes, curves, `Text`, `MarkupText`, `Tex`, and `MathTex` are all subclasses of `VMobject`. Raster images (`ImageMobject`) and invisible helpers (`ValueTracker`) are plain `Mobject`s.

---

## Text and Math

```python
title = Text("직선의 기울기", font=KFONT, font_size=44, color=BLUE, weight=BOLD)
eq = MathTex(r"E = mc^2", font_size=40)

# Multi-part equation for selective coloring
eq = MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")
eq[0].set_color(RED)
eq[4].set_color(BLUE)

# Mixed ASCII prose + math (for Korean inside Tex, configure XeLaTeX + kotex first)
t = Tex(r"The area is $\pi r^2$", font_size=36)

# Pango inline markup (supports bold, foreground, letter_spacing in 1/1024 pt)
m = MarkupText('<span foreground="#58C4DD"><b>핵심</b></span> 개념', font=KFONT, font_size=30)
```

### Per-Substring Styling on `Text` (`t2c`, `t2f`, `t2s`, `t2w`)
```python
text = Text(
    "Gradient descent minimizes the loss function",
    font=MONO,
    t2c={"Gradient descent": BLUE, "loss function": RED},
    t2w={"minimizes": BOLD},
)
```
*(Note: `t2c` works on `Text`, NOT on `MathTex`. For `MathTex`, use `tex_to_color_map`.)*

---

## Basic Shapes, Polygons, Arcs, Sectors, and Cutouts

```python
circle = Circle(radius=1, color=BLUE, fill_opacity=0.5)
square = Square(side_length=2, color=RED)
rect = Rectangle(width=4, height=2, color=GREEN)
rrect = RoundedRectangle(corner_radius=0.25, width=4, height=2)
dot = Dot(point=ORIGIN, radius=0.08, color=YELLOW)
line = Line(LEFT * 2, RIGHT * 2, color=WHITE)
arrow = Arrow(LEFT, RIGHT, color=ORANGE)

poly = Polygon(LEFT, UP * 2, RIGHT, color=GREEN, fill_opacity=0.3)
hexagon = RegularPolygon(n=6, color=TEAL, fill_opacity=0.4)
tri = Triangle(color=YELLOW, fill_opacity=0.5)
arc = Arc(radius=2, start_angle=0, angle=PI / 2, color=BLUE)
arc_between = ArcBetweenPoints(LEFT * 2, RIGHT * 2, angle=TAU / 4, color=RED)

# Sector (CE v0.19+: use radius=, NOT outer_radius=)
sector = Sector(radius=2, start_angle=0, angle=PI / 3, fill_opacity=0.7, color=BLUE)

# Annulus & AnnularSector
ring = Annulus(inner_radius=1, outer_radius=2, fill_opacity=0.5, color=GREEN)
partial_ring = AnnularSector(
    inner_radius=1, outer_radius=2, angle=PI / 2, start_angle=0, fill_opacity=0.7, color=TEAL
)

# Cutout (punch hole in a shape)
cutout = Cutout(Square(side_length=4), Circle(radius=0.8), fill_opacity=1, color=BLUE)
```

---

## Boolean Operations (2D CSG)

```python
c = Circle(radius=1.5, color=BLUE, fill_opacity=0.5).shift(LEFT * 0.5)
s = Square(side_length=2, color=RED, fill_opacity=0.5).shift(RIGHT * 0.5)

union = Union(c, s, color=GREEN, fill_opacity=0.5)
intersect = Intersection(c, s, color=YELLOW, fill_opacity=0.5)
diff = Difference(c, s, color=PURPLE, fill_opacity=0.5)
exclude = Exclusion(c, s, color=ORANGE, fill_opacity=0.5)
```

---

## Positioning and Styling

```python
mob.move_to(ORIGIN)
mob.move_to(UP * 2 + RIGHT)
label.next_to(circle, DOWN, buff=0.3)
title.to_edge(UP, buff=0.45)
mob.to_corner(UL, buff=0.5)

# Clamp oversized text safely to frame width
if label.width > config.frame_width - 1.2:
    label.scale_to_fit_width(config.frame_width - 1.2)

mob.set_color(BLUE)
mob.set_fill(RED, opacity=0.5)
mob.set_stroke(WHITE, width=2)
mob.set_opacity(0.4)
mob.set_z_index(15)
```

---

## `VGroup` vs `Group` (Accurate Manim CE Rule)

- **`VGroup`** holds any **`VMobject`** — including shapes (`Circle`, `Line`, `Polygon`), `MathTex`, `Tex`, **`Text`**, and **`MarkupText`**. Because `VGroup` is itself a `VMobject`, animations like `Create`, `Write`, `Transform`, and `set_stroke` work on it directly.
- Manim CE v0.19+ also accepts generator expressions directly: `dots = VGroup(Dot() for _ in range(5)).arrange(RIGHT)`.
- **`Group`** holds **mixed or non-`VMobject`** collections — specifically when including **`ImageMobject`**, `ValueTracker`, or another `Group`.
- **Always use `Group(*self.mobjects)` for full-scene `FadeOut`**, because `self.mobjects` may contain raster images or trackers:

```python
# GOOD: Text IS a VMobject — VGroup works cleanly!
card = VGroup(RoundedRectangle(width=4, height=1.5), Text("핵심 개념", font=KFONT, font_size=28))

# GOOD: ImageMobject is NOT a VMobject — must use Group
photo_card = Group(ImageMobject("sketch.png").scale_to_fit_height(3), Text("참고 그림", font=KFONT))

# GOOD: Clean scene exit for any mix of mobjects
self.play(FadeOut(Group(*self.mobjects)), run_time=0.6)
```

> **Caution:** Do not run vector-only animations (`Create`, `Write`) on a `Group`; use `FadeIn` / `FadeOut` / `.animate.shift(...)` on `Group`, or use `VGroup` when all children are `VMobject`s.

---

## Specialized Mobjects (Verified CE v0.19–v0.22+ APIs)

### `Code` (Rewritten in CE v0.19+)
```python
# From inline string (use code_string=, NOT code=; font_size goes in paragraph_config)
code = Code(
    code_string="def slope(dx, dy):\n    return dy / dx",
    language="python",
    formatter_style="monokai",
    add_line_numbers=True,
    background="window",
    paragraph_config={"font_size": 22},
)

# From file
code_from_file = Code(
    code_file="example.py",
    language="python",
    tab_width=4,
    paragraph_config={"font_size": 20},
)
```

### `Table` (Korean-Friendly via Pango `Paragraph`)
```python
table = Table(
    [["2", "1"], ["4", "2"], ["6", "3"]],
    row_labels=[Text("1배", font=KFONT), Text("2배", font=KFONT), Text("3배", font=KFONT)],
    col_labels=[Text("가로", font=KFONT), Text("세로", font=KFONT)],
    element_to_mobject_config={"font": KFONT, "font_size": 24},
)
```

### `Matrix` Mobjects
```python
m_int = IntegerMatrix([[1, 2], [3, 4]], left_bracket="[", right_bracket="]")
m_dec = DecimalMatrix([[1.5, 2.7], [3.1, 4.9]], element_to_mobject_config={"num_decimal_places": 2})
m_mob = MobjectMatrix([[MathTex(r"\pi"), MathTex(r"e")], [MathTex(r"\phi"), MathTex(r"\tau")]])
```

### `Variable` (Auto-Updating Labeled Value)
```python
var = Variable(0, Text("x", font=MONO, font_size=28), num_decimal_places=2)
self.add(var)
self.play(var.tracker.animate.set_value(5), run_time=2)
```

### `BulletedList` (ASCII vs Korean)
```python
# ASCII / LaTeX (BulletedList subclasses Tex)
bullets = BulletedList("First point", "Second point", "Third point", font_size=28)

# Korean-safe without requiring kotex (also in lib/manim_kit.py)
items = VGroup(*[
    VGroup(Dot(radius=0.06, color=YELLOW), Text(line, font=KFONT, font_size=26)).arrange(RIGHT, buff=0.2)
    for line in ["첫째, 같은 움직임을 반복한다", "둘째, 크기만 달라진다", "셋째, 비율은 일정하다"]
]).arrange(DOWN, aligned_edge=LEFT, buff=0.28)
```

### `SVGMobject` & `ImageMobject`
```python
logo = SVGMobject("logo.svg").set_color(WHITE).scale_to_fit_height(1.2).to_corner(UR)

img = ImageMobject("diagram.png").scale_to_fit_height(3.5).to_edge(LEFT, buff=0.5)
self.play(FadeIn(img))
# Raster images support .animate for transform/opacity (shift, scale, move_to, set_opacity)
self.play(img.animate.scale(0.8).set_opacity(0.6))
```

---

## Custom Composite Mobjects

```python
class NetworkNode(VGroup):
    def __init__(self, label_text: str, color=BLUE, font=KFONT, **kwargs):
        super().__init__(**kwargs)
        self.circle = Circle(radius=0.45, color=color, fill_opacity=0.25)
        self.label = Text(label_text, font=font, font_size=22).move_to(self.circle)
        self.add(self.circle, self.label)
```

---

## Complex & Nonlinear Transforms

Always call `prepare_for_nonlinear_transform()` before applying nonlinear maps so lines subdivide smoothly instead of kinking:

```python
import numpy as np

grid = ComplexPlane()
grid.prepare_for_nonlinear_transform()
self.play(grid.animate.apply_complex_function(lambda z: z**2), run_time=4)

# R3 -> R3 nonlinear warp
plane = NumberPlane()
plane.prepare_for_nonlinear_transform()
self.play(
    plane.animate.apply_function(
        lambda p: np.array([p[0] + 0.5 * np.sin(p[1]), p[1] + 0.5 * np.sin(p[0]), p[2]])
    ),
    run_time=4,
)
```

---

## Key Constants

- Directions: `UP`, `DOWN`, `LEFT`, `RIGHT`, `ORIGIN`, `UL`, `UR`, `DL`, `DR`
- Standard 16:9 frame: `config.frame_width ≈ 14.222`, `config.frame_height = 8.0`
- For annotations (`SurroundingRectangle`, `BackgroundRectangle`, `Brace`, `DashedLine`, `Angle`, `RightAngle`, `LabeledArrow`, backstroke), see `references/decorations.md`.
