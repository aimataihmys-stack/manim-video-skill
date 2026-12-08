# Production Quality Checklist (Manim CE v0.20.1–v0.22)

Standards and concrete gates to guarantee crisp, readable, clutter-free videos.

---

## 1. Pre-Code Checklist

- [ ] `plan.md` written: core misconception, aha moment, audience, scene list, and narration/caption beats
- [ ] Semantic color palette defined once at top of file (or imported from `lib/manim_kit.py`)
- [ ] Language-appropriate font resolved via `manimpango.list_fonts()` (`KFONT` for Korean/bilingual prose, `MONO` for ASCII code/labels — never force `"Menlo"` on Hangul)
- [ ] Aspect ratio & logical frame budget chosen (`16:9` default or `9:16` Shorts with explicit `frame_width=9, frame_height=16`)
- [ ] LaTeX strategy chosen for Korean (`VGroup(Text, MathTex)` hybrid or `XeLaTeX + kotex` template)

---

## 2. Text, Layering & Anti-Clutter Rules

### Overlap & Ghost-Layer Prevention
```python
# RULE 1: Fade out old labels/caption cards before drawing new ones at the same zone
self.play(FadeTransform(cap1, cap2), run_time=0.6)  # cross-fade; ReplacementTransform smears different sentences

# RULE 2: NEVER leave dimmed label boxes behind as "ghost" text layers!
# Keep only unlabeled geometry shapes at low opacity if visual reference is needed.
self.play(FadeOut(old_labels), old_shapes.animate.set_opacity(0.18))

# RULE 3: Clamp long text so it never clips outside frame edges
if caption.width > config.frame_width - 1.4:
    caption.scale_to_fit_width(config.frame_width - 1.4)

# RULE 4: Respect edge padding (buff >= 0.4 for general titles/labels; >= 0.26 for full-width caption bars)
title.to_edge(UP, buff=0.4)
```

### Layout Check in Code (`check_layout`)

Catch the mechanical failures before rendering: call `check_layout` on the mobjects of a stage once they are positioned. It reports anything that crosses the frame or sits closer than `margin` to an edge, bounding boxes that overlap among the mobjects you name in `no_overlap`, and text that compiled but drew nothing (Hangul dropped in math mode, missing-glyph boxes).

```python
from manim_kit import caption_card, check_layout, info_card, korean_text

title = korean_text("직선의 기울기", size=40).to_edge(UP, buff=0.4)
card = info_card("기본 움직임", ["가로거리 2", "세로거리 1"]).to_edge(RIGHT, buff=0.36)
caption = caption_card("가로로 2만큼 가면, 세로로 1만큼 올라갑니다.")

issues = check_layout([title, card, caption], no_overlap=[title, card, caption])
assert issues == [], issues  # or: check_layout(..., raise_on_issue=True)
```

Choose the targets yourself — titles, cards, labels, captions. A `NumberPlane` or a background that is meant to reach the frame edge is not a target (`check_layout(self, ignore=[plane])` checks every other top-level mobject). The check sees bounding boxes only; overlapping strokes inside a group, ghost layers and bad contrast still need the contact sheet.

The contract in full:

| Argument | Default | Meaning |
|----------|---------|---------|
| `targets` | — | Mobjects checked against the frame and for empty text: a list, one mobject, or a `Scene` (all top-level mobjects) |
| `margin` | `margin=0.25` | Required clearance from each frame edge in Manim units; crossing the edge is `off_frame`, being closer than this is `margin` |
| `no_overlap` | `None` | Mobjects whose bounding boxes must not intersect one another; each entry counts as **one box** |
| `overlap_tolerance` | `0.02` | Overlaps smaller than this in either direction are ignored (touching boxes pass) |
| `check_text` | `True` | Also look inside the targets for text that drew nothing, lost Hangul, missing-glyph boxes |
| `ignore` | `()` | Mobjects to leave out when `targets` is a `Scene` |
| `raise_on_issue` | `False` | Raise `LayoutError` listing the issues instead of returning them |

It returns a list of `LayoutIssue`. Each has `kind` (`"off_frame"`, `"margin"`, `"overlap"`, `"empty_text"`, `"hangul_dropped"`, `"tofu"`), `message` (readable text naming the mobjects) and `mobjects` (the mobjects involved); `str(issue)` is `"[kind] message"`.

**A group is one box.** A card or badge is rightly one entry. A group of separate labels is not: `plane.coordinate_labels` is one group per axis, so `*plane.coordinate_labels` passes two wide boxes and every label lying between two tick numbers is reported as overlapping (the message then says that only the group's bounding box overlaps). Pass the labels themselves with `unpack_groups(*groups, levels=1)`, which opens plain groups only — a `Text`, a formula, a number or a shape stays whole however large `levels` is (a card or badge is a plain group of box + text, so do not unpack that far):

```python
from manim_kit import check_layout, label_box, make_math_plane, unpack_groups

plane = make_math_plane()
plane.add_coordinates([1, 2, 4, 6], [1, 3])
tick_numbers = unpack_groups(plane.coordinate_labels, levels=2)  # per-axis group -> the numbers
root = label_box("x = 3", size=14).next_to(plane.c2p(3, 0), DOWN, buff=0.12)

check_layout([root], no_overlap=[root, *tick_numbers], raise_on_issue=True)
```

### Minimum Font Size & Density
- Floor: `font_size >= 18` everywhere; prefer `22–28` for Korean captions and card body lines.
- **Hard active-element cap: 5–6 simultaneous focal items.** When density rises, remove completed labels, dim background geometry, or split into another beat/scene.

---

## 3. Spatial Coordinate Budgets

### 16:9 Landscape (`frame_width ≈ 14.222`, `frame_height = 8.0`)
```text
Safe usable box:     x ∈ [-6.5, 6.5],  y ∈ [-3.55, 3.55]
Top title zone:      y ∈ [ 2.7, 3.55]
Bottom caption zone: y ∈ [-3.6, -2.75]
Left graph zone:     x ∈ [-6.4, 1.8],  y ∈ [-2.55, 2.55]
Right info card:     x ∈ [ 2.1, 6.6],  y ∈ [-0.6,  2.55]
```
Clip graph lines/curves strictly before `card.get_left()[0] - 0.25` so plotted lines never stab through a side card.

### 9:16 Vertical Shorts (`frame_width = 9.0`, `frame_height = 16.0`)
```text
Safe usable box:     x ∈ [-4.0, 4.0],  y ∈ [-6.8, 6.8]
Top title zone:      y ∈ [ 5.2, 6.8]
Main visual zone:    y ∈ [-2.2, 4.8]
Info card zone:      y ∈ [-4.8, -2.5]
Bottom caption zone: y ∈ [-6.6, -5.1]  (clear of Shorts/Reels UI buttons)
```

---

## 4. Animation, Tempo & Data Visualization Quality

- **Korean reveal rule**: Use `FadeIn(..., shift=...)` or `GrowFromCenter` to bring Hangul text in, and `FadeTransform` to swap one sentence or card for another (never `Write()` on Korean titles; `ReplacementTransform` only between text of the same structure).
- **Tempo curve**: Slow (hook/setup) → Medium (guided build) → Crisp/energetic (pattern confirmation) → Slow (takeaway + `3–6s` hold).
- **Clean scene transitions**: `self.play(FadeOut(Group(*self.mobjects)), run_time=0.6)` + `self.wait(0.3)`.
- **Color meaning invariance**: Once a color represents a concept (e.g., horizontal run = orange, vertical rise = green), keep it identical across every scene.
- **Animated counters (verified CE rule)**:
  ```python
  # GOOD: smoothly counts from 0 to 1000
  counter = DecimalNumber(0, font_size=52, num_decimal_places=0, color=YELLOW)
  self.add(counter)
  self.play(ChangeDecimalToValue(counter, 1000), run_time=2.5, rate_func=rush_from)

  # BAD: font= raises TypeError on default MathTex DecimalNumber, and .animate.set_value morphs instead of counting!
  ```

---

## 5. Pre-Render Gate (Before Running `-qh`)

- [ ] All scenes render cleanly at `-ql` with zero tracebacks or LaTeX errors
- [ ] `check_layout(...)` returns no issue for every stage's titles, cards, labels and caption
- [ ] Contact sheet generated with `python3 scripts/qa_frames.py <video.mp4> --out qa_out --interval 3`
- [ ] Every frame in `qa_out/contact_sheet.jpg` visually inspected:
  - [ ] Zero overlapping text or ghost label boxes
  - [ ] Zero graph lines piercing info cards or right-edge labels colliding with cards
  - [ ] Zero Hangul tofu (`□□□`), clipped edges, or split-jamo frames
  - [ ] Right-angle markers sit strictly inside their triangles
- [ ] Dense Korean typography spot-checked at `-qm` (`720p30`)
- [ ] `self.camera.background_color = BG` set in every scene (or under `[CLI]` in `manim.cfg`)
- [ ] Clean exit (`FadeOut(Group(*self.mobjects))`) and breathing room (`self.wait()`) after every key reveal
- [ ] All scenes stitched with matching resolution, FPS, and codec

---

## 6. Post-Render Final Review

- [ ] Watch stitched `final.mp4` at 1× speed — does any caption vanish before you finish reading it aloud?
- [ ] Are the first 5 seconds immediately clear and visually engaging?
- [ ] Is narration/BGM volume balanced and in sync (no clipped audio, no sudden silence)?
- [ ] Does the closing summary frame hold long enough for classroom pause/note-taking?
