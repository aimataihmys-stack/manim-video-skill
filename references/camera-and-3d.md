# Camera and 3D Reference (Manim CE v0.20.1–v0.22)

## 1. `MovingCameraScene` (2D Pan & Zoom)

```python
class ZoomExample(MovingCameraScene):
    def construct(self):
        self.camera.background_color = "#10131F"
        circle = Circle(radius=2, color=BLUE)
        self.play(Create(circle))

        self.camera.frame.save_state()
        self.play(self.camera.frame.animate.set(width=4.5).move_to(circle.get_top()), run_time=1.8)
        self.wait(1.5)
        self.play(Restore(self.camera.frame), run_time=1.8)
```

---

## 2. `ThreeDScene` (Surfaces, Spatial Geometry, HUD Labels)

```python
class ThreeDExample(ThreeDScene):
    def construct(self):
        self.camera.background_color = "#10131F"
        self.set_camera_orientation(phi=65 * DEGREES, theta=-45 * DEGREES)

        axes = ThreeDAxes(x_range=[-3, 3, 1], y_range=[-3, 3, 1], z_range=[-2, 2, 1])
        surface = Surface(
            lambda u, v: axes.c2p(u, v, np.sin(u) * np.cos(v)),
            u_range=[-PI, PI],
            v_range=[-PI, PI],
            resolution=(24, 24),
        )
        surface.set_color_by_gradient(BLUE, GREEN, YELLOW)

        # 2D HUD title pinned to screen corners (NOTE: add_fixed_in_frame_mobjects adds immediately!)
        title = Text("3차원 곡면 z = sin(x) cos(y)", font=KFONT, font_size=32, color=WHITE).to_corner(UL, buff=0.45)
        self.add_fixed_in_frame_mobjects(title)

        self.play(Create(axes), Create(surface), run_time=2.2)
        self.begin_ambient_camera_rotation(rate=0.2)
        self.wait(4.0)
        self.stop_ambient_camera_rotation()
```

### Fixed-in-Frame vs Fixed-Orientation Labels in 3D
- `self.add_fixed_in_frame_mobjects(hud)` — pins 2D HUD overlays (titles, caption bars, formula cards) flat on the screen. Because it automatically adds the mobject to the scene, call it right when you want it to appear (or set opacity `0` first and animate `hud.animate.set_opacity(1)`).
- `self.add_fixed_orientation_mobjects(lbl)` — keeps a label at a **3D world coordinate** while facing the camera like a billboard (ideal for 3D vertex/axis labels like $A$, $B$, $P$).

### 3D Mobjects & Parametric Curves
```python
sphere = Sphere(radius=1).set_color(BLUE).set_opacity(0.7)
cube = Cube(side_length=2, fill_color=GREEN, fill_opacity=0.45)
vec3d = Arrow3D(start=ORIGIN, end=np.array([2, 1, 1]), color=RED)

helix = ParametricFunction(
    lambda t: np.array([np.cos(t), np.sin(t), t / (2 * PI)]),
    t_range=[0, 4 * PI],
    color=YELLOW,
)
```

> **Performance tip:** On CPU Cairo rendering, keep `Surface(..., resolution=(20, 20))` during `-ql` drafts and increase to `(32, 32)` for `-qh`.

---

## 3. `ZoomedScene` (Magnified Inset)

```python
class ZoomInsetExample(ZoomedScene):
    def __init__(self, **kwargs):
        super().__init__(
            zoom_factor=0.35,
            zoomed_display_height=2.8,
            zoomed_display_width=2.8,
            zoomed_camera_frame_starting_position=ORIGIN,
            **kwargs,
        )

    def construct(self):
        self.camera.background_color = "#10131F"
        dot = Dot(RIGHT * 1.5 + UP * 0.5, color=YELLOW)
        ring = Circle(radius=0.35, color=BLUE).move_to(dot)
        self.play(Create(ring), FadeIn(dot))

        # Move zoom box to target and pop out the magnified inset
        self.zoomed_camera.frame.move_to(dot)
        self.activate_zooming(animate=True)
        self.play(self.get_zoomed_display_pop_out_animation(), run_time=1.2)
        self.wait(1.5)

        # Reverse pop-out cleanly
        self.play(self.get_zoomed_display_pop_out_animation(), rate_func=lambda t: smooth(1 - t), run_time=1.0)
```

---

## 4. `LinearTransformationScene` (Linear Algebra & Determinant Area)

```python
class LinearTransformExample(LinearTransformationScene):
    def __init__(self, **kwargs):
        super().__init__(
            show_coordinates=True,
            show_basis_vectors=True,
            **kwargs,
        )

    def construct(self):
        matrix = [[2, 1], [1, 1]]

        # Add unit square to visualize determinant = area scale factor
        self.add_unit_square()
        self.add_vector([1, 2], color=YELLOW)

        # Grid, basis vectors, unit square, and vector all deform together
        self.apply_matrix(matrix)
        self.wait(2.0)
```

Use `self.add_transformable_mobject(mob)` to attach custom polygons or dots so they transform with the matrix.

---

## When to Use 3D vs 2D
- **Use 3D for**: surfaces, solids of revolution (`회전체`), cross-sections (`단면`), spatial geometry (`삼수선`, `정사영`), 3D vectors/planes.
- **Avoid 3D for**: flat equations, text-heavy concepts, bar charts, or 2D coordinate geometry (2D is cleaner, faster, and far easier to read).
