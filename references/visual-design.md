# Visual Design Principles

## 12 Core Principles

1. **Geometry Before Algebra** — Show the visual shape or motion first; earn the formula second.
2. **Opacity Layering** — Primary active content `1.0`, context shapes `0.25–0.40`, structural grids `0.15–0.22`.
3. **One New Idea Per Beat** — Introduce one concept at a time; avoid piling simultaneous reveals.
4. **Spatial Consistency** — Keep the graph, explanation card, and caption bar in stable regions.
5. **Color = Meaning** — Assign colors to concepts, not arbitrary shapes. Keep meanings invariant across scenes.
6. **Progressive Disclosure** — Start with the `1배` base case before generalizing.
7. **Transform, Don't Overwrite** — Use `ReplacementTransform` / `FadeTransform` / `TransformMatchingTex`; fade out inactive labels completely (zero ghost text layers).
8. **Breathing Room** — Follow every key reveal with `self.wait(1.5–3.0)`.
9. **Visual Weight Balance** — Balance left visual weight against right explanation cards or centered symmetry.
10. **Consistent Motion Vocabulary** — Reuse a small coherent set of entrances (`FadeIn` for Korean prose, `Create` for geometry, `Write` for `MathTex`).
11. **High Contrast** — Match background to viewing environment (deep navy/charcoal for video; bright whiteboard for classroom projection/print alignment).
12. **Intentional Empty Space** — Leave at least 15% breathing margin around content.

---

## Layout Templates

### 16:9 Landscape (`frame_width ≈ 14.222`, `frame_height = 8.0`)
- **`FULL_CENTER`**: Centered main diagram/equation, title top (`y ≈ 3.2`), caption card bottom (`y ≈ -3.2`).
- **`GRAPH_LEFT_CARD_RIGHT`** *(Best for math/STEM explainers)*: Coordinate plane shifted left (`x ≈ -1.2`), explanation/formula `info_card` on the right (`x ≈ 4.3`), caption card bottom. Clip plotted curves before `card.get_left()[0] - 0.25`.
- **`LEFT_RIGHT`**: Symmetric comparison at `x = -3.3` and `x = +3.3`.
- **`TOP_BOTTOM`**: Concept visual at `y = +1.3`, derivation/comparison at `y = -1.3`.
- **`THREE_CARD_RECAP`**: Three equal-width `info_card`s arranged horizontally with a bold closing takeaway below.

### 9:16 Vertical Shorts (`frame_width = 9.0`, `frame_height = 16.0`)
- Top title (`y ∈ [5.2, 6.8]`), main square graph/diagram (`y ∈ [-2.2, 4.8]`), compact summary card (`y ∈ [-4.8, -2.5]`), bottom caption (`y ∈ [-6.6, -5.1]`).

---

## Curated Color Palettes (Also in `lib/manim_kit.py`)

| Palette | Background | Primary | Secondary | Accent | Text / Muted | Best For |
|---------|-----------|---------|-----------|--------|--------------|----------|
| **Deep Navy Classroom** *(default)* | `#0F1422` | `#4CC9F0` | `#80ED99` | `#FFD166` | `#F4F7FB` / `#AAB7C8` | Korean math & STEM lessons |
| **Classic 3B1B** | `#1C1C1C` | `#58C4DD` | `#83C167` | `#FFFF00` | `#FFFFFF` / `#9CA3AF` | General math, CS, proofs |
| **Bright Whiteboard** | `#F8FAFC` | `#1D4ED8` | `#0F766E` | `#D97706` | `#0F172A` / `#475569` | Bright classroom projector |
| **Okabe-Ito Colorblind-Safe** | `#12161F` | `#56B4E9` | `#009E73` | `#F0E442` | `#F8FAFC` / `#94A3B8` | Colorblind-accessible charts (run `#E69F00` vs rise `#009E73` instead of red vs green) |

The kit's helpers (`korean_text`, `caption_card`, `label_box`, `info_card`, `slope_triangle`, ...) take their colors from one palette. Switch all of them at once instead of passing `palette=` to every call:

```python
from manim_kit import BRIGHT_WHITEBOARD, caption_card, info_card, korean_text, set_default_palette

set_default_palette(BRIGHT_WHITEBOARD)  # every kit helper now defaults to this palette
self.camera.background_color = BRIGHT_WHITEBOARD.bg

title = korean_text("밝은 칠판 테마", size=40)  # palette text color
card = info_card("핵심", ["가로 2", "세로 1"])  # palette panel / primary / text / muted
cap = caption_card("자막 글자색은 팔레트의 caption_text 를 따릅니다.")  # caption_bg + caption_text
```

A custom `Palette(...)` may leave `caption_text` unset; the caption then uses whichever of `text` / `bg` contrasts more with `caption_bg`.

---

## Bilingual Typography Policy

Do **not** force `"Menlo"` on Korean/CJK text (Menlo lacks Hangul glyphs). Use runtime font detection (`pick_korean_font()` / `pick_mono_font()` in `lib/manim_kit.py`):

| Use Case | Primary Font Stack | Why |
|----------|--------------------|-----|
| **Korean / Bilingual prose, titles, cards** | `Pretendard` → `Apple SD Gothic Neo` → `Noto Sans CJK KR` → `NanumGothic` → `Malgun Gothic` | Hangul is square (`전각`), rendering cleanly in Pango without Latin proportional kerning bugs |
| **Korean + Code mixed** | `D2Coding` → Korean sans fallback | Clean 2:1 Hangul-to-ASCII alignment |
| **English-only labels & code** | `JetBrains Mono` → `SF Mono` → `Menlo` → `DejaVu Sans Mono` | Avoids Pango proportional kerning artifacts on Latin text |
| **Mathematical notation** | `MathTex(r"...")` | Rendered via LaTeX |

### Typography Scale & Spacing
- Title: `42–48` (`BOLD`)
- Section heading: `32–36` (`BOLD`)
- Body / caption card: `26–30` (`line_spacing=0.82`)
- On-graph label: `22–24`
- Floor: `font_size >= 18` everywhere

### Fine-Grained Pango Control (`MarkupText`)
`Text()` does not accept `letter_spacing`. Use `MarkupText` (Pango units = `1/1024` pt):
```python
banner = MarkupText('<span letter_spacing="4000">CONCEPT</span>', font_size=24, font=MONO)
styled = MarkupText('중요한 <span foreground="#FFD166"><b>핵심 비율</b></span> 확인', font_size=28, font=KFONT)
```

---

## Visual Hierarchy Check (Every Key Frame)

1. What is the **one** focal element? (brightest, `opacity=1.0`, largest)
2. Is background context clearly secondary (`0.25–0.40`) and grid structural (`0.15–0.22`)?
3. Are all expired labels completely removed (`FadeOut`, zero ghost boxes)?
4. Is every text block readable at mobile/classroom viewing distance (`>= 18`, zero overlap)?
5. Does at least `15%` of the frame remain clean breathing space?
