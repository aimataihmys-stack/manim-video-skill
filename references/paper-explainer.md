# Paper Explainer Workflow (Manim CE v0.20.1–v0.22)

How to turn a research paper into a focused animated explainer (not a narrated slide dump).

---

## 1. Audience & Scope Calibration

| Audience | Pacing | Mathematical Depth |
|----------|--------|--------------------|
| General / K-12 STEM | Slow, visual metaphors | Intuition first; minimal symbols |
| Undergrad / Engineers | Medium, structured beats | Core equations + concrete small examples |
| Researchers / Grad | Crisp, direct | Exact notation + key derivation step |

### 5-Minute Template
| Section | Share | Purpose |
|---------|-------|---------|
| **Hook** | 0:00–0:30 | Surprising metric or crisp problem question |
| **Problem** | 0:30–1:30 | Why prior methods fail (animate the bottleneck) |
| **Key Insight** | 1:30–3:00 | Core visual idea — give this the most screen time |
| **Method** | 3:00–4:00 | Simplified progressive pipeline diagram |
| **Evidence** | 4:00–4:30 | Clean before/after comparison chart or curve |
| **Implications** | 4:30–5:00 | What this unlocks next |

*Skip*: exhaustive related-work lists, hyperparameter grids, minor ablations, and multi-page routine proofs.

---

## 2. Three Pre-Code Gates

1. **Gate 1 — Narration Script**: Write spoken beats first with `[VISUAL: ...]` cues.
2. **Gate 2 — Scene List**: One class per clean break (or `self.next_section()` for shared canvas).
3. **Gate 3 — Shared `style.py`**: Lock palette, semantic color meanings, and auto-detected fonts once:

```python
# style.py
from manim_kit import pick_korean_font, pick_mono_font

BG = "#0D1117"
PRIMARY = "#58C4DD"    # our model / main concept
SECONDARY = "#83C167"  # data / improved result
ACCENT = "#FFD166"     # key insight / highlight
HIGHLIGHT = "#FF6B6B"  # baseline / bottleneck
DIM = "#64748B"        # connectors / secondary lines
TEXT = "#F3F6FA"
KFONT = pick_korean_font()
MONO = pick_mono_font()
```

---

## 3. First-Principles Equation Reveal (Verified CE Syntax)

Isolate the symbols first (`substrings_to_isolate` is enough for color/opacity — it tags every occurrence but adds no indexable parts), then address them by their exact key. Format text operators with `\operatorname{}`:

```python
eq = MathTex(
    r"\operatorname{Attention}(Q, K, V) = \operatorname{softmax}\!\left(\frac{Q K^T}{\sqrt{d_k}}\right) V",
    substrings_to_isolate=["Q", "K", "V"],
    font_size=44,
)
eq.set_opacity(0.20)
self.play(FadeIn(eq), run_time=1.0)

for sym, color, caption_text in [
    ("Q", PRIMARY, "Query: 무엇을 찾고 있는가?"),
    ("K", SECONDARY, "Key: 각 토큰이 무엇을 담고 있는가?"),
    ("V", ACCENT, "Value: 실제로 전달할 정보"),
]:
    note = Text(caption_text, font=KFONT, font_size=26, color=color).next_to(eq, DOWN, buff=0.65)
    # Both occurrences of the symbol light up (get_parts_by_tex() no longer exists in CE v0.20+)
    self.play(
        eq.animate.set_color_by_tex(sym, color).set_opacity_by_tex(sym, 1.0),
        FadeIn(note, shift=UP * 0.1),
        run_time=0.9,
    )
    self.wait(1.6)
    self.play(FadeOut(note), run_time=0.45)

self.play(eq.animate.set_opacity(1.0), run_time=0.8)
```

---

## 4. Progressive Architecture Diagram & Data Flow

```python
def make_box(label: str, color, width=2.3, height=0.9):
    box = RoundedRectangle(corner_radius=0.14, width=width, height=height,
                           color=color, fill_opacity=0.14, stroke_width=2.0)
    txt = Text(label, font=KFONT, font_size=22, color=color, weight=BOLD).move_to(box)
    return VGroup(box, txt)  # VGroup works because Text is a VMobject

encoder = make_box("Encoder", PRIMARY).shift(LEFT * 2.2)
decoder = make_box("Decoder", SECONDARY).next_to(encoder, RIGHT, buff=1.8)
arrow = Arrow(encoder.get_right(), decoder.get_left(), color=DIM, stroke_width=2.2, buff=0.12)

self.play(FadeIn(encoder))
self.wait(0.8)
self.play(GrowArrow(arrow), FadeIn(decoder))

# Data pulse traveling through pipeline
packet = Dot(color=ACCENT, radius=0.09).move_to(encoder.get_right())
self.play(FadeIn(packet), run_time=0.25)
self.play(MoveAlongPath(packet, arrow), run_time=0.9)
self.play(Flash(packet.get_center(), color=ACCENT), FadeOut(packet), run_time=0.4)
```

---

## 5. Results Comparison & Live Training Curves (Properly Positioned!)

```python
# Before / After comparison with explicit label positioning (never leave labels at ORIGIN!)
before_chart = BarChart(
    [45, 52, 38, 61], bar_names=["T1", "T2", "T3", "T4"],
    y_range=[0, 100, 20], bar_colors=[HIGHLIGHT] * 4,
).scale(0.62).shift(LEFT * 3.2 + DOWN * 0.2)

after_chart = BarChart(
    [78, 85, 72, 91], bar_names=["T1", "T2", "T3", "T4"],
    y_range=[0, 100, 20], bar_colors=[SECONDARY] * 4,
).scale(0.62).shift(RIGHT * 3.2 + DOWN * 0.2)

before_label = Text("Baseline", font=MONO, font_size=24, color=HIGHLIGHT).next_to(before_chart, UP, buff=0.28)
after_label = Text("Ours", font=MONO, font_size=24, color=SECONDARY).next_to(after_chart, UP, buff=0.28)
improvement = Text("+35% avg", font=MONO, font_size=28, color=ACCENT, weight=BOLD).to_edge(DOWN, buff=0.55)

self.play(Create(before_chart), FadeIn(before_label), run_time=1.4)
self.wait(1.0)
self.play(Create(after_chart), FadeIn(after_label), run_time=1.4)
self.play(FadeIn(improvement, shift=UP * 0.15), run_time=0.8)
```

### Live Training Curve (Non-Degenerate Start!)
```python
# Start at 0.05 (NOT 0.0) so axes.plot(..., x_range=[0, val]) is never zero-width on frame 0
tracker = ValueTracker(0.05)
curve = always_redraw(lambda: axes.plot(
    lambda x: 1 - 0.8 * np.exp(-x / 3),
    x_range=[0, tracker.get_value()],
    color=PRIMARY,
))
epoch_prefix = Text("Epoch ", font=MONO, font_size=22, color=TEXT)
epoch_num = DecimalNumber(0, font_size=24, num_decimal_places=0, color=ACCENT)
epoch_num.add_updater(lambda m: m.set_value(int(tracker.get_value())))
hud = VGroup(epoch_prefix, epoch_num).arrange(RIGHT, buff=0.1).to_corner(UR, buff=0.5)

self.add(curve, hud)
self.play(tracker.animate.set_value(10), run_time=4.0, rate_func=linear)
```

---

## 6. Domain Quick Patterns
- **ML / AI**: Progressive data flow, `ValueTracker` training curves, attention heatmaps as `VGroup` square grids, 2D embedding scatter transitions, 3D loss surfaces.
- **Math / Physics**: `LinearTransformationScene` (`add_unit_square()`), `ArrowVectorField` / `StreamLines`, phase portraits on `NumberPlane`.
- **Systems**: `ShowPassingFlash` along pipeline arrows, `ZoomedScene` component deep-dives, latency bar comparisons.
