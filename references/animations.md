# Animations Reference (Manim CE v0.20.1–v0.22)

An animation is an object passed to `self.play()`, not an immediate mutation. Always specify `run_time` explicitly for meaningful beats.

---

## Creation & Removal Animations

```python
# Creation
self.play(Create(circle), run_time=1.2)           # traces outline
self.play(Write(equation), run_time=1.5)          # handwriting for MathTex / short Latin
self.play(FadeIn(title, shift=DOWN * 0.15))       # preferred for Korean / CJK Text!
self.play(GrowFromCenter(dot))                    # scale 0 -> 1
self.play(DrawBorderThenFill(square))             # outline, then fill
self.play(GrowFromPoint(circle, LEFT * 3))
self.play(GrowFromEdge(rect, DOWN))
self.play(SpinInFromNothing(square))
self.play(GrowArrow(arrow))

# Removal
self.play(FadeOut(mobject), run_time=0.6)
self.play(Uncreate(circle))
self.play(ShrinkToCenter(group))
```

> **Korean / CJK rule:** Bring Hangul text in with `FadeIn` or `GrowFromCenter` instead of `Write()` (split-jamo frames), and swap one sentence for another with `FadeTransform` — `ReplacementTransform` between different Korean sentences smears the strokes mid-way (`references/korean-and-typography.md`).

---

## Transform Animations

```python
# Transform modifies A in place; B is NOT added to the scene
self.play(Transform(circle, square))

# ReplacementTransform removes A and places B on screen (usually preferred)
self.play(ReplacementTransform(circle, square))

# FadeTransform cross-fades cleanly between dissimilar shapes and between different sentences
# (Korean captions, cards) — no blob warping, no smeared strokes
self.play(FadeTransform(circle, square))
self.play(FadeTransformPieces(group1, group2))

# TransformFromCopy keeps source on screen while animating a copy into target
self.play(TransformFromCopy(unit_tri_1, unit_tri_2))

# TransformMatchingTex — matches top-level parts by their exact tex_string, so split the
# MathTex into separate arguments (or {{...}} groups; see references/equations.md)
eq1 = MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2")
eq2 = MathTex(r"a^2", r"=", r"c^2", r"-", r"b^2")
self.play(TransformMatchingTex(eq1, eq2, key_map={"+": "-"}, path_arc=PI / 3))

# TransformMatchingShapes — match geometric shapes/text by submobject shape
self.play(TransformMatchingShapes(word1, word2))
```

---

## `.animate` Syntax & Movement

```python
# Chain multiple mutations in ONE .animate call (never pass same mobject twice in one play!)
self.play(circle.animate.shift(RIGHT * 2).scale(0.6).set_color(RED))

# Move along any VMobject path (Arc, Line, CubicBezier, FunctionGraph)
path = Arc(radius=2, angle=PI)
self.play(MoveAlongPath(dot, path), run_time=2.0)

# Rotate (true rotational path around about_point)
self.play(Rotate(square, angle=PI / 2, about_point=ORIGIN), run_time=1.5)

# Continuous rotation (use angle=, NOT radians= or rate=)
self.play(Rotating(gear, angle=TAU, run_time=4, rate_func=linear))

# Linear matrix transformation on a plane or shape
self.play(ApplyMatrix([[2, 1], [1, 1]], number_plane), run_time=2.0)
```

---

## Emphasis & Trace Effects

```python
self.play(Indicate(mobject, color=YELLOW, scale_factor=1.08))
self.play(Circumscribe(mobject, color=YELLOW, fade_out=True))
self.play(Flash(point, color=YELLOW))
self.play(Wiggle(mobject))

# Light flash traveling along a path (great for data flow / circuits)
self.play(ShowPassingFlash(curve.copy().set_color(YELLOW), time_width=0.35))

# Trail behind a moving point
dot = Dot(color=YELLOW)
trail = TracedPath(dot.get_center, stroke_color=YELLOW, stroke_width=3, dissipating_time=0.6)
self.add(dot, trail)
self.play(dot.animate.shift(RIGHT * 3 + UP * 2), run_time=2.0)
self.remove(trail)
```

---

## Composition & Progressive Reveals

```python
# Simultaneous
self.play(FadeIn(title), Create(axes), run_time=1.4)

# Staggered start
self.play(LaggedStart(*[FadeIn(item) for item in items], lag_ratio=0.2), run_time=2.0)
self.play(LaggedStartMap(FadeIn, items, shift=UP * 0.2, lag_ratio=0.15))

# Sequential inside one play()
self.play(Succession(FadeIn(title), Wait(0.5), FadeIn(subtitle)))

# Exact overlapping windows via squish_rate_func
self.play(
    FadeIn(a, rate_func=squish_rate_func(smooth, 0.0, 0.5)),
    FadeIn(b, rate_func=squish_rate_func(smooth, 0.25, 0.75)),
    FadeIn(c, rate_func=squish_rate_func(smooth, 0.5, 1.0)),
    run_time=2.0,
)

# Reveal group members progressively
array = VGroup(Square(side_length=0.7) for _ in range(6)).arrange(RIGHT, buff=0.15)
self.play(ShowIncreasingSubsets(array), run_time=2.0)
self.play(ShowSubmobjectsOneByOne(items), run_time=3.0)
```

---

## Rate Functions (Verified CE v0.22.1)

```python
from manim import (
    smooth, linear, rush_into, rush_from,
    there_and_back, there_and_back_with_pause,
    running_start, double_smooth, wiggle,
    lingering, exponential_decay, not_quite_there,
    squish_rate_func,
)

self.play(FadeIn(mob), rate_func=smooth)
self.play(mob.animate.shift(UP), rate_func=there_and_back_with_pause)

# IMPORTANT: not_quite_there takes (func=smooth, proportion=0.7)
# NEVER call not_quite_there(0.7) — passing float as 1st arg raises TypeError!
self.play(FadeIn(mob), rate_func=not_quite_there(smooth, 0.7))
self.play(FadeIn(mob), rate_func=not_quite_there(proportion=0.7))
```

---

## Reactive Updaters (`mobject.always`, `add_updater`, `always_redraw`)

```python
# Manim CE v0.20+ fluent updater builder (cheapest & cleanest for tracking position)
label.always.next_to(dot, UP, buff=0.2)

# Classic lambda updater
tracker = ValueTracker(0)
dot = Dot().add_updater(lambda m: m.move_to(axes.c2p(tracker.get_value(), 0)))

# Full rebuild per frame — ALWAYS pass a zero-argument callable (lambda)
# WRONG: always_redraw(Brace, square, UP) -> TypeError!
# RIGHT:
brace = always_redraw(lambda: Brace(square, UP))
self.add(brace)
self.play(square.animate.scale(1.8))
```

See `references/updaters-and-trackers.md` for full patterns.

---

## Subcaptions (`.srt` Generation) & Timing Idioms

```python
# Add subcaption per narrative sentence (not every tiny utility animation)
self.add_subcaption("직선 위 어느 두 점을 잡아도 기울기는 같습니다.", duration=4.5)
self.play(Create(triangle), run_time=1.8)
self.wait(2.7)

# Dim geometry-only context while focusing new element (fade out old text labels!)
self.play(FadeOut(old_labels), old_shapes.animate.set_opacity(0.25), FadeIn(new_stage))

# Clean scene exit
self.play(FadeOut(Group(*self.mobjects)), run_time=0.6)
self.wait(0.3)
```
