# Updaters and Value Trackers (Manim CE v0.20.1–v0.22)

Updaters declare continuous frame-by-frame relationships once instead of manually repositioning dependent mobjects before every `self.play()`.

---

## 1. `ValueTracker` (Three-Step Pattern)

```python
BG = "#10131F"
PRIMARY = "#58C4DD"
YELLOW = "#FFD166"

# Step 1: Create invisible float slider
x_tracker = ValueTracker(1.0)
func = lambda x: 0.4 * x**2

# Step 2: Wire dependent mobjects
dot = always_redraw(lambda: Dot(axes.c2p(x_tracker.get_value(), func(x_tracker.get_value())), color=YELLOW))
v_line = always_redraw(lambda: axes.get_vertical_line(
    axes.c2p(x_tracker.get_value(), func(x_tracker.get_value())), color=PRIMARY
))
val_label = DecimalNumber(1.0, font_size=26, num_decimal_places=2)
val_label.add_updater(lambda m: m.set_value(x_tracker.get_value()).next_to(dot, UP, buff=0.18))

self.add(dot, v_line, val_label)

# Step 3: Animate the tracker — all dependents update smoothly
self.play(x_tracker.animate.set_value(3.5), run_time=3.0)
```

For complex parameters, Manim CE also provides `ComplexValueTracker(1 + 0j)`.

---

## 2. Four Updater Mechanisms (Ranked by Cost & Clarity)

### A. `mobject.always` Builder (New in Manim CE v0.20+, Cheapest & Cleanest)
Directly binds standard mobject methods (`next_to`, `move_to`, `align_to`) as updaters:
```python
label.always.next_to(dot, UP, buff=0.2)
# Equivalent to: label.add_updater(lambda m: m.next_to(dot, UP, buff=0.2))
```

### B. Lambda Updater (`add_updater(lambda m: ...)`)
Preferred when mutating existing mobject properties (position, color, line endpoints, `DecimalNumber.set_value`) without rebuilding geometry:
```python
edge.add_updater(lambda m: m.put_start_and_end_on(node_a.get_center(), node_b.get_center()))
```

### C. Time-Based Updater (`dt`)
Receives `dt` (elapsed seconds since previous frame):
```python
# Continuous rotation
gear.add_updater(lambda m, dt: m.rotate(0.6 * dt))

# Vertical oscillation at fixed axes x-coordinate (convert scene->axes via p2c if reading current x!)
x0 = 2.0
dot.add_updater(lambda m, dt: m.move_to(axes.c2p(x0, np.sin(2 * self.time))))
```
> **Coordinate bug to avoid:** Never feed scene-space `m.get_center()[0]` directly into `axes.c2p(...)` — use a stored axes-space `x0` or `axes.p2c(m.get_center())[0]`.

### D. `always_redraw(lambda: ...)`
Rebuilds the mobject from scratch every frame — necessary only when topology/shape itself changes (braces, shaded integrals, dynamically plotted curves):
```python
# IMPORTANT: always_redraw accepts ONE zero-arg callable!
# WRONG: always_redraw(Brace, square, UP) -> TypeError!
# RIGHT:
brace = always_redraw(lambda: Brace(square, UP, color=YELLOW))
area = always_redraw(lambda: axes.get_area(graph, x_range=[0, x_tracker.get_value()], color=PRIMARY, opacity=0.3))
```
> Avoid putting heavy Korean Pango `Text(...)` inside `always_redraw` at 60fps; update a `DecimalNumber` via `add_updater` or split static Korean `Text` + dynamic `DecimalNumber`.

---

## 3. Live Numbers (`DecimalNumber`, `ChangeDecimalToValue`, `Variable`)

```python
# One-shot animated counter (NEVER use counter.animate.set_value(1000)!)
counter = DecimalNumber(0, font_size=56, num_decimal_places=0, color=YELLOW)
self.add(counter)
self.play(ChangeDecimalToValue(counter, 1000), run_time=2.5, rate_func=rush_from)

# Tracker-driven counter (e.g. tied to a graph parameter)
t = ValueTracker(0)
num = DecimalNumber(0, font_size=36, num_decimal_places=1, color=PRIMARY)
num.add_updater(lambda m: m.set_value(t.get_value()))
self.add(num)
self.play(t.animate.set_value(10), run_time=3.0)

# Labeled variable display
var = Variable(0, Text("x", font=MONO, font_size=28), num_decimal_places=2)
self.add(var)
self.play(var.tracker.animate.set_value(PI), run_time=2.0)
```

---

## 4. Suspending & Removing Updaters

```python
# Temporarily pause an updater before running a conflicting animation
mob.suspend_updating()
self.play(mob.animate.shift(RIGHT * 2))
mob.resume_updating()

# Remove all updaters permanently
mob.clear_updaters()

# Remove one specific updater
def follow_dot(m):
    m.next_to(dot, UP, buff=0.2)
label.add_updater(follow_dot)
label.remove_updater(follow_dot)
```

---

## 5. Animation-Based Updaters

```python
# One-shot animations driven by frame callbacks
self.play(UpdateFromFunc(label, lambda m: m.next_to(moving_target, UP)), run_time=2.5)
self.play(UpdateFromAlphaFunc(circle, lambda m, a: m.set_fill(opacity=a)), run_time=1.5)

# Convert a finite animation into a looping updater
# NOTE: Rotating takes angle= and run_time= (NOT rate=); pass cycle=True to loop!
turn_animation_into_updater(Rotating(gear, angle=TAU, run_time=8.0, rate_func=linear), cycle=True)
self.add(gear)
self.wait(5.0)
gear.clear_updaters()
```

---

## 6. High-Value Math Patterns

### Pattern 1: Tangent Line Sliding Along a Curve
```python
tracker = ValueTracker(0.2)
graph = axes.plot(np.sin, x_range=[0, 2 * PI], color=PRIMARY)
dot = always_redraw(lambda: Dot(axes.c2p(tracker.get_value(), np.sin(tracker.get_value())), color=YELLOW))
tangent = always_redraw(lambda: axes.get_secant_slope_group(
    x=tracker.get_value(), graph=graph, dx=0.01, secant_line_color=RED, secant_line_length=3.2
))
self.add(graph, dot, tangent)
self.play(tracker.animate.set_value(2 * PI - 0.2), run_time=5.0, rate_func=linear)
```

### Pattern 2: Live Area Accumulation
```python
# Start tracker slightly above 0 (e.g. 0.05) so x_range=[0, val] is never degenerate
tracker = ValueTracker(0.05)
f = lambda x: 0.25 * x**2
graph = axes.plot(f, x_range=[0, 4], color=PRIMARY)
area = always_redraw(lambda: axes.get_area(graph, x_range=[0, tracker.get_value()], color=PRIMARY, opacity=0.35))
self.add(graph, area)
self.play(tracker.animate.set_value(3.5), run_time=4.0)
```

### Pattern 3: Dynamic Parameter Sweep (`y = a sin(x)`)
```python
a = ValueTracker(1.0)
curve = always_redraw(lambda: axes.plot(lambda x: a.get_value() * np.sin(x), x_range=[0, 2 * PI], color=PRIMARY))
prefix = Text("a = ", font=MONO, font_size=26)
val = DecimalNumber(1.0, font_size=28, num_decimal_places=1, color=YELLOW)
val.add_updater(lambda m: m.set_value(a.get_value()))
hud = VGroup(prefix, val).arrange(RIGHT, buff=0.1).to_corner(UR, buff=0.5)
self.add(curve, hud)
self.play(a.animate.set_value(2.5), run_time=2.5)
self.play(a.animate.set_value(0.5), run_time=2.0)
```
