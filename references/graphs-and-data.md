# Graphs, Plots, and Data Visualization (Manim CE v0.20.1–v0.22)

## Axes and NumberPlane

```python
axes = Axes(
    x_range=[-3, 3, 1],
    y_range=[-2, 4, 1],
    x_length=8.0,
    y_length=4.8,
    axis_config={"include_numbers": True, "font_size": 24, "stroke_opacity": 0.75},
)
# Prefer styling axis_config stroke_opacity instead of axes.set_opacity(0.15),
# which would also make tick numbers barely visible!

# ASCII MathTex label vs Korean Text label
x_lab_math = axes.get_x_axis_label(r"x")
x_lab_ko = axes.get_x_axis_label(Text("시간 (초)", font=KFONT, font_size=22))
```

For coordinate geometry with faint background grids, use `NumberPlane`:
```python
plane = NumberPlane(
    x_range=[-1, 7, 1],
    y_range=[-1, 5, 1],
    x_length=8.4,
    y_length=4.8,
    axis_config={"include_tip": True, "stroke_color": "#D5DFEF", "stroke_width": 2.2, "stroke_opacity": 0.78},
    background_line_style={"stroke_color": "#2A354A", "stroke_width": 1.0, "stroke_opacity": 0.22},
)
```

---

## Function Plotting, Areas, Riemann Sums, and Discontinuities

```python
graph = axes.plot(lambda x: 0.5 * x**2, x_range=[-2.5, 2.5], color=BLUE, stroke_width=5)
graph_label = axes.get_graph_label(graph, label=r"y = \tfrac{1}{2}x^2", x_val=2.0)
area = axes.get_area(graph, x_range=[0, 2], color=BLUE, opacity=0.30)
riemann = axes.get_riemann_rectangles(graph, x_range=[0, 2], dx=0.4, fill_opacity=0.45)

# Discontinuous function (e.g. 1/x)
reciprocal = axes.plot(lambda x: 1 / x, x_range=[-3, 3], discontinuities=[0], dt=0.05, color=YELLOW)

# Animated trace + moving dot
self.play(Create(graph), run_time=2.0)
dot = Dot(axes.c2p(-2.5, 3.125), color=YELLOW)
self.play(MoveAlongPath(dot, graph), run_time=2.5, rate_func=smooth)
```

---

## Bar Charts (ASCII & Korean-Safe)

```python
# ASCII bar_names (uses Tex internally)
chart = BarChart(
    values=[4, 6, 2, 8, 5],
    bar_names=["A", "B", "C", "D", "E"],
    y_range=[0, 10, 2],
    bar_colors=[RED, GREEN, BLUE, YELLOW, PURPLE],
)
self.play(Create(chart), run_time=1.8)
self.play(chart.animate.change_bar_values([6, 3, 7, 4, 9]), run_time=1.5)
```

> **Korean `BarChart` warning:** Passing Hangul to `bar_names=["가로", "세로"]` crashes default `pdflatex`. Either set `config.tex_template = korean_tex_template()` (`xelatex` + `kotex`), **or** omit `bar_names` and place Pango `Text` labels directly under `chart.bars`:
```python
chart = BarChart(values=[4, 7, 5], y_range=[0, 10, 2], bar_colors=[BLUE, GREEN, YELLOW])
ko_labels = VGroup(*[
    Text(name, font=KFONT, font_size=20).next_to(bar, DOWN, buff=0.18)
    for bar, name in zip(chart.bars, ["이전", "개선", "목표"])
])
```

---

## Number Lines & Animated Counters

```python
nl = NumberLine(x_range=[0, 10, 1], length=10, include_numbers=True)
tracker = ValueTracker(3.0)
pointer = Arrow(nl.n2p(3) + UP * 0.6, nl.n2p(3), color=RED, buff=0)
pointer.add_updater(lambda m: m.put_start_and_end_on(
    nl.n2p(tracker.get_value()) + UP * 0.6, nl.n2p(tracker.get_value())
))
self.add(nl, pointer)
self.play(tracker.animate.set_value(8.0), run_time=2.0)

# Animated counter — ALWAYS use ChangeDecimalToValue (NOT counter.animate.set_value!)
# Do NOT pass font= to default DecimalNumber (it uses MathTex, so font= raises TypeError).
counter = DecimalNumber(0, font_size=64, num_decimal_places=0, color=YELLOW)
self.add(counter)
self.play(ChangeDecimalToValue(counter, 1000), run_time=2.5, rate_func=rush_from)
```

---

## Algorithm Visualization Pattern

```python
values = [5, 2, 8, 1, 9, 3]
bars = VGroup(*[
    Rectangle(width=0.65, height=v * 0.4, color=BLUE, fill_opacity=0.75)
    for v in values
]).arrange(RIGHT, buff=0.2, aligned_edge=DOWN).move_to(ORIGIN)
self.play(LaggedStart(*[GrowFromEdge(b, DOWN) for b in bars], lag_ratio=0.1))
```

---

## Graph / DiGraph (Graph Theory)

```python
g = Graph(
    vertices=[1, 2, 3, 4, 5],
    edges=[(1, 2), (2, 3), (3, 4), (4, 5), (5, 1), (1, 3)],
    layout="spring",  # "circular", "kamada_kawai", "planar", "spectral", "tree"
    labels=True,
    vertex_config={"fill_color": BLUE},
    edge_config={"stroke_color": GRAY},
)
self.play(Create(g))

# Rooted tree layout — use layout_config={"root_vertex": ...} (or root_vertex=...)
tree = Graph(
    vertices=[1, 2, 3, 4, 5],
    edges=[(1, 2), (1, 3), (2, 4), (2, 5)],
    layout="tree",
    root_vertex=1,
    labels=True,
)

# Directed graph with dynamic edits
dg = DiGraph(
    vertices=["A", "B", "C"],
    edges=[("A", "B"), ("B", "C"), ("C", "A")],
    layout="circular",
    labels=True,
    edge_config={("A", "B"): {"stroke_color": RED}},
)
self.play(g.animate.add_vertices(6, positions={6: RIGHT * 2}))
self.play(g.animate.add_edges((1, 6)))
```

---

## Vector Fields (`ArrowVectorField`, `StreamLines`)

```python
field = ArrowVectorField(
    lambda pos: np.array([-pos[1], pos[0], 0]),
    x_range=[-3, 3],
    y_range=[-3, 3],
    colors=[BLUE, GREEN, YELLOW, RED],
)
self.play(Create(field))

stream = StreamLines(
    lambda pos: np.array([-pos[1], pos[0], 0]),
    stroke_width=2,
    max_anchors_per_line=30,
)
self.add(stream)
stream.start_animation(warm_up=True, flow_speed=1.5)
self.wait(3.0)
self.play(stream.end_animation())  # returns an animation; calling it without play() does nothing
```

---

## `ComplexPlane` & `PolarPlane`

```python
cplane = ComplexPlane().add_coordinates()
dot = Dot(cplane.n2p(2 + 1j), color=YELLOW)
label = MathTex(r"2 + i", font_size=28).next_to(dot, UR, buff=0.12)

# ALWAYS call prepare_for_nonlinear_transform() before applying a nonlinear complex map!
cplane.prepare_for_nonlinear_transform()
self.play(cplane.animate.apply_complex_function(lambda z: z**2), run_time=3.0)

polar = PolarPlane(radius_max=3).add_coordinates()
```
