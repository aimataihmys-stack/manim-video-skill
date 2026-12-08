# Math Education & Classroom Explainer Patterns

Battle-tested patterns distilled from real Korean middle- and high-school math Manim productions (slope/rate-of-change, coordinate geometry, functions, and proof explainers).

---

## 1. Classroom Pedagogical Design Principles

1. **Concrete intuition before symbolic terminology.** For middle-school learners, anchor terms in intuitive visual actions (`가로거리`, `세로거리`, `같은 움직임`, `오르막 세기`) before locking in the formal definition (`기울기 = y의 증가량 / x의 증가량 = Δy / Δx`).
2. **Preserve unit structure when scaling.** When illustrating proportionality (e.g., `1배 → 2배 → 3배` slope triangles, equivalent ratios, area scaling, Riemann refinement), **keep the `1배` unit shapes visibly nested inside the larger `2배`/`3배` figure** so students literally see `"1배 3개가 모여 3배"`. Drop repetitive inner labels if crowded, keep the geometric units at medium opacity (`0.45–0.55`), and fade them out as a single group before transitioning.
3. **One active focal layer at a time.** Never leave dimmed old text/label boxes behind a new step — ghost label boxes retain opaque backdrops and high `z_index`, destroying legibility. Fade out old text completely (`FadeOut(old_labels)`); only retain unlabeled strokes/shapes at low opacity (`0.15–0.22`) when visual memory helps.
4. **Prevent graph-vs-card collisions by construction.**
   - Place the coordinate plane on the left (`plane.shift(LEFT * 1.2 + UP * 0.12)`) and the explanation/formula card on the right (`card.to_edge(RIGHT, buff=0.35).shift(UP * 0.95)`).
   - Clip main lines/curves so their right endpoint stays strictly left of `card.get_left()[0] - 0.25`.
   - Flip right-side edge labels inward (`LEFT` instead of `RIGHT`) whenever a plotted point is near the right margin of the plane.
5. **Respect `z_index` discipline across every scene:**

| Layer | `z_index` | Contents |
|-------|-----------|----------|
| Background grid & axes | `0` | `NumberPlane`, `Axes` |
| Primary curves / lines | `4` | Main function graph, straight line |
| Geometry fills & triangles | `10–15` | Slope triangles, shaded areas, unit tiles |
| Precision geometric markers | `20` | Custom right-angle squares, tick marks |
| Points & vertices | `25` | `Dot` + clean vertex labels |
| On-graph label boxes | `30` | Active measurement badges (`가로 4`, `세로 2`) |
| Side explanation / formula card | `40` | `info_card(...)` |
| Bottom subtitle / caption bar | `50` | `caption_card(...)` |

---

## 2. Exact Coordinate-Geometry Right-Angle Markers

Manim's `RightAngle(line1, line2)` can draw outside the intended triangle quadrant depending on line direction or asymmetric `x_length`/`y_length`. Use coordinate-space unit vectors from `plane.c2p(...)` (bundled in `lib/manim_kit.py`):

```python
import numpy as np
from manim import VMobject, YELLOW

def right_angle_marker(plane, corner_xy, run_sign=1, rise_sign=1, size=0.20, color=YELLOW):
    """Draw a crisp right-angle square strictly inside a slope triangle.

    run_sign=+1 means the horizontal leg arrives from the left (dx > 0);
    rise_sign=+1 means the vertical leg goes upward from the corner (dy > 0).
    """
    c = plane.c2p(*corner_xy)
    ux = plane.c2p(1, 0) - plane.c2p(0, 0)
    ux = ux / np.linalg.norm(ux)
    uy = plane.c2p(0, 1) - plane.c2p(0, 0)
    uy = uy / np.linalg.norm(uy)

    # Step back along the incoming horizontal leg and forward along the vertical leg
    v_h = -ux * size * run_sign
    v_v = uy * size * rise_sign
    marker = VMobject(color=color, stroke_width=5.5)
    marker.set_points_as_corners([c + v_h, c + v_h + v_v, c + v_v])
    marker.set_z_index(20)
    return marker
```

This stays pixel-accurate regardless of `plane.shift(...)`, `plane.scale(...)`, or non-1:1 aspect ratio.

In practice, take the marker together with the whole triangle from the kit. `slope_triangle` returns shapes and labels separately (so labels can leave while the geometry stays), works for negative `dx` / `dy`, and keeps every label outside the triangle:

```python
from manim_kit import clip_x_for_card, info_card, make_math_plane, slope_triangle

plane = make_math_plane()
card = info_card("기본 움직임 (1배)", ["가로거리 2", "세로거리 1"]).to_edge(RIGHT, buff=0.36)
line = plane.plot(lambda x: 0.5 * x, x_range=[0, clip_x_for_card(plane, card)])  # stops before the card
shapes, labels = slope_triangle(plane, (0, 0), 2, 1, name="1배", h_label="가로 2", v_label="세로 1")

self.play(Create(line), Create(shapes), FadeIn(labels), FadeIn(card))
self.wait(1.2)
self.play(FadeOut(labels), shapes.animate.set_opacity(0.25))  # text leaves, unit geometry stays dimmed
```

---

## 3. Classroom Lesson Narrative Arc (6-Stage Template, ~90–150s)

| Stage | Goal | Visual Strategy |
|-------|------|-----------------|
| **1. 질문·동기 (Hook)** | Challenge a misconception ("큰 삼각형이면 기울기도 커질까?") | Clean graph + moving dot along path; zero clutter |
| **2. 기본 단위 (Unit Move)** | Establish the `1배` concrete building block | One highlighted triangle/unit + right-side summary card |
| **3. 반복·확장 (Repeat & Scale)** | Show `2배`/`3배` via `TransformFromCopy` AND nested unit triangles | Keep shape-only `1배` units inside the `2배`/`3배` highlight |
| **4. 불변성 검증 (Invariance / Shift & Fraction)** | Move starting point + test `1/2배` half-step | Clear previous labels completely; prove rule holds everywhere |
| **5. 통합 정리 (Synthesis)** | Overlay clean unlabeled `1/2배`, `1배`, `2배`, `3배` + formal formula | Morph informal term → ratio → formal term (`오르막세기 → 수직거리/수평거리 → 기울기`) |
| **6. 3줄 기억 카드 (Recap)** | Classroom takeaway students can copy or pause on | Clean 3-column `info_card` grid + `Circumscribe` finale + `6–10s` hold |

---

## 4. Subject-Specific Manim Recipes

### Dynamic Calculus (Secant → Tangent & Riemann Sums)
```python
axes = Axes(x_range=[0, 4, 1], y_range=[0, 8, 2], x_length=7.5, y_length=4.8)
curve = axes.plot(lambda x: 0.5 * x**2, x_range=[0, 3.8], color=BLUE)

# Riemann rectangles refining from n=4 to n=32
rects_4 = axes.get_riemann_rectangles(curve, x_range=[0.5, 3.5], dx=0.75, fill_opacity=0.45)
rects_16 = axes.get_riemann_rectangles(curve, x_range=[0.5, 3.5], dx=0.1875, fill_opacity=0.45)
self.play(Create(rects_4), run_time=1.2)
self.wait(1.0)
self.play(Transform(rects_4, rects_16), run_time=1.8)
```

### Discontinuous / Piecewise Functions (Limits)
```python
left_branch = axes.plot(lambda x: x + 1, x_range=[-2, 1], color=BLUE)
right_branch = axes.plot(lambda x: x + 2, x_range=[1, 3.5], color=BLUE)
open_hole = Circle(radius=0.08, color=BLUE, fill_color=BG, fill_opacity=1, stroke_width=3).move_to(axes.c2p(1, 2))
closed_dot = Dot(axes.c2p(1, 3), radius=0.08, color=YELLOW)
```

### Equal-Length & Parallel Geometry Marks
```python
def tick_mark(p1, p2, count=1, length=0.18, spacing=0.10, color=YELLOW):
    mid = (p1 + p2) / 2
    d = p2 - p1
    u = d / np.linalg.norm(d)
    n = np.array([-u[1], u[0], 0.0])
    offsets = [(i - (count - 1) / 2) * spacing for i in range(count)]
    return VGroup(*[
        Line(mid + u * off - n * length / 2, mid + u * off + n * length / 2, color=color, stroke_width=3.5)
        for off in offsets
    ])
```

---

## 5. Bright Classroom Theme & Vertical Shorts (9:16)

### Bright Whiteboard Palette (Projector / Print-Adjacent)
When a teacher projects onto a bright classroom screen or embeds clips in a light worksheet:
- Background: `#F8FAFC`
- Primary Ink: `#0F172A`
- Muted Grid: `#CBD5E1` (`stroke_opacity=0.55`)
- Accent Blue / Orange / Teal: `#1D4ED8`, `#D97706`, `#0F766E`
- Card Surface: `#FFFFFF` with `#CBD5E1` border

### Vertical 9:16 Shorts / Reels Setup
Always update **both** pixel resolution and Manim's logical frame coordinates:
```python
config.pixel_width = 1080
config.pixel_height = 1920
config.frame_width = 9.0
config.frame_height = 16.0
```
Vertical safe zones (`x ∈ [-4.0, 4.0]`, `y ∈ [-6.8, 6.8]`):
- Top title: `y ∈ [5.2, 6.8]`
- Main visual / graph: `y ∈ [-2.2, 4.8]`
- Info card: `y ∈ [-4.8, -2.5]`
- Bottom caption (above Shorts UI chrome): `y ∈ [-6.6, -5.1]`
