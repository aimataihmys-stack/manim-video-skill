# Korean / CJK Typography, LaTeX, and Narration Reference

Manim Community Edition renders `Text` / `MarkupText` via **Pango** and `Tex` / `MathTex` via **LaTeX** (`pdflatex` by default). Korean and CJK math videos fail silently or crash unless both pipelines are configured properly.

---

## 1. Bilingual Font Policy (Never Force `"Menlo"` on Hangul)

English-centric Manim guides often mandate `"Menlo"` for all text to avoid Pango kerning defects on Latin proportional fonts. **Do not apply that rule to Korean text**:
- `"Menlo"` and `"DejaVu Sans Mono"` contain **no Hangul glyphs**, triggering unpredictable OS fallback or tofu (`□□□`).
- Hangul syllables are naturally full-width square (`전각`), so Korean sans-serif fonts render evenly in Pango without Latin kerning overlap.

### Runtime Font Auto-Detection

Detect installed Pango fonts at startup instead of hardcoding a macOS-only name. `lib/manim_kit.py` ships this as `pick_korean_font()` / `pick_mono_font()` (the font list is read once per process and cached); the standalone equivalent is:

```python
import manimpango

KOREAN_FONT_CANDIDATES = (
    "Pretendard",
    "Apple SD Gothic Neo",
    "Noto Sans CJK KR",
    "Noto Sans KR",
    "NanumGothic",
    "Malgun Gothic",
    "AppleGothic",
)

MONO_FONT_CANDIDATES = (
    "JetBrains Mono",
    "D2Coding",
    "SF Mono",
    "Menlo",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Courier New",
)

def pick_font(candidates, fallback=""):
    installed = set(manimpango.list_fonts())
    for name in candidates:
        if name in installed:
            return name
    return fallback

KFONT = pick_font(KOREAN_FONT_CANDIDATES)
MONO = pick_font(MONO_FONT_CANDIDATES)
```

| Role | Recommended Stack | Notes |
|------|-------------------|-------|
| Korean titles, cards, captions | `Pretendard` → `Apple SD Gothic Neo` → `Noto Sans CJK KR` → `NanumGothic` → `Malgun Gothic` | Clean weight contrast (`NORMAL` / `BOLD`) |
| Korean code / mixed ASCII labels | `D2Coding` → `KFONT` | Aligns Hangul (2-cell) and ASCII (1-cell) |
| English-only code / technical labels | `JetBrains Mono` → `Menlo` → `DejaVu Sans Mono` | Zero Latin kerning drift |
| Mathematical symbols & formulas | `MathTex(r"...")` | Rendered by LaTeX, not Pango |

---

## 2. Animating Korean / CJK `Text` Cleanly

Avoid `Write()` on Korean headlines and body copy. `Write()` traces individual SVG vector subpaths sequentially, which briefly exposes disconnected Hangul jamo (`ㅇ`, `ㅏ`, `ㄱ`) mid-animation.

```python
# GOOD: clean Korean reveals
title = Text("직선의 기울기는 왜 일정할까?", font=KFONT, font_size=44, weight=BOLD)
self.play(FadeIn(title, shift=DOWN * 0.15), run_time=1.2)

# GOOD: replacing a caption or card by a different sentence — cross-fade it
self.play(FadeTransform(old_cap, new_cap), run_time=0.7)

# GOOD: emphasis without jamo splitting
self.play(GrowFromCenter(badge), run_time=0.8)
self.play(Indicate(key_word, color=YELLOW, scale_factor=1.08), run_time=1.0)
```

Reserve `Write()` for `MathTex` formulas and short Latin symbols.

**Swap sentences with `FadeTransform`, not `ReplacementTransform`.** `ReplacementTransform` (and `Transform`) interpolates the outlines of the old glyphs into the new ones. Between two different Korean sentences those outlines have nothing in common, and the middle of the animation is an unreadable smear of strokes (seen at 720p in the middle frame of a 1.2 s caption swap; with `FadeTransform`, `FadeTransform(..., stretch=False)` or `FadeOut` + `FadeIn` the same frame shows the two sentences cross-fading, every glyph intact). Keep `ReplacementTransform` for targets with the same structure: the same text moved or restyled, one short symbol turning into another, geometry.

---

## 3. Korean in LaTeX (`XeLaTeX` + `kotex`) vs Hybrid `VGroup`

Default Manim CE compiles `Tex` and `MathTex` with `pdflatex`, which immediately crashes on Hangul:
`LaTeX Error: Unicode character 가 (U+AC00) not set up for use with LaTeX.`

### Option A: Hybrid `VGroup(Text(...), MathTex(...))` (Zero TeX-Package Risk)

Best default when you want maximum portability across machines without requiring `kotex`:

```python
row = VGroup(
    Text("기울기", font=KFONT, font_size=28, color=WHITE, weight=BOLD),
    MathTex(r"m = \frac{\Delta y}{\Delta x}", font_size=40, color=YELLOW),
).arrange(RIGHT, buff=0.25)
```

### Option B: Native Korean LaTeX via `XeLaTeX` + `kotex`

Verified on Manim CE v0.22.1 with TeX Live `kotex.sty`:

<!-- snippet: korean-tex -->
```python
from manim_kit import use_korean_tex

use_korean_tex()  # checks xelatex + kotex.sty, then sets config.tex_template for the whole scene

label = Tex(r"기울기 $m = \frac{\Delta y}{\Delta x}$", font_size=36)
piecewise = MathTex(
    r"f(x) = \begin{cases} x^2 & (x \ge 0\text{일 때}) \\ -x^2 & (x < 0\text{일 때}) \end{cases}"
)
```

What `use_korean_tex()` (and the underlying `korean_tex_template()`) take care of:

- **Font match.** With `\usepackage{kotex}` alone, Hangul is set in kotex's default serif (UnBatang), which looks out of place next to Pango sans `Text`. The template adds `\setmainhangulfont` and `\setsanshangulfont` for the same family `pick_korean_font()` returns — only a family Pango reports as installed — each wrapped in `\IfFontExistsTF{...}` so a family XeTeX cannot find falls back to the kotex default instead of failing with a fontspec error. Pass `font="Noto Serif KR"` to choose a family, `font=False` for the kotex default; `sans=False` (or `sans="Some Sans KR"`) treats `\textsf` separately.
- **Plain base template.** The template starts from an empty `TexTemplate`. Do not graft `xelatex` onto `TexTemplateLibrary.default`: its pdfTeX-only `\DisableLigatures` line fails under XeLaTeX (`Package microtype Error`).
- **Missing toolchain.** `use_korean_tex()` raises `KoreanTexUnavailable` naming what is missing (`xelatex`, `kotex.sty`, or the XeTeX backend `xetexko.sty`) and how to install it. `use_korean_tex(required=False)` returns `False` instead, so one script can fall back to Option A:

<!-- snippet: korean-tex -->
```python
from manim_kit import korean_text, use_korean_tex

if use_korean_tex(required=False):
    label = Tex(r"기울기 $m$", font_size=36)
else:
    label = VGroup(korean_text("기울기", size=28), MathTex("m", font_size=36)).arrange(RIGHT, buff=0.2)
```

- **Size match.** At the same `font_size` and the same family, Pango `Text` is about `1.34×` larger than kotex `Tex`. The ratio `1.338` (exported as `TEX_PANGO_SIZE_RATIO`) was **measured on one Mac** (Manim CE 0.22.1, TeX Live 2026; Pretendard, Apple SD Gothic Neo and AppleGothic gave 1.338–1.343) — treat it as a starting value on other systems. For Hangul that must look the same size in both pipelines, use `Tex(..., font_size=tex_font_size(28))` next to `Text(..., font_size=28)`:

<!-- snippet: korean-tex -->
```python
from manim_kit import korean_text, tex_font_size, use_korean_tex

use_korean_tex()
pango_word = korean_text("기울기", size=28)
tex_word = Tex("기울기", font_size=tex_font_size(28))  # 28 * TEX_PANGO_SIZE_RATIO: same height as the Pango word
row = VGroup(pango_word, tex_word).arrange(RIGHT, buff=0.6)
```
- **Math mode drops bare Hangul.** kotex typesets Hangul only in text mode. `MathTex(r"기울기 = m")` and `Tex(r"$기울기$")` compile without error and render **no Hangul glyphs at all**. Inside math, always write `\text{기울기}` — or build the formula with `ko_mathtex(...)`, which wraps every math-mode Hangul run in `\text{...}` and raises `HangulDroppedError` if it still did not render:

<!-- snippet: korean-tex -->
```python
from manim_kit import check_layout, ko_mathtex, use_korean_tex

use_korean_tex()
eq = ko_mathtex(r"기울기 = \frac{세로}{가로}")  # compiled as \text{기울기} = \frac{\text{세로}}{\text{가로}}

lost = MathTex(r"기울기 = m")  # compiles, draws only "= m"
print(check_layout([lost]))    # [hangul_dropped] ... — check_layout notices formulas that lost their Hangul
```

Without the kit, the same template is three lines:

<!-- snippet: korean-tex -->
```python
tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
tpl.add_to_preamble(r"\usepackage{kotex}")
tpl.add_to_preamble(r"\IfFontExistsTF{Pretendard}{\setmainhangulfont{Pretendard}\setsanshangulfont{Pretendard}}{}")
config.tex_template = tpl
```

Check availability with `command -v xelatex`, `kpsewhich kotex.sty` and `kpsewhich xetexko.sty` (run automatically by `scripts/setup.sh`). In TeX Live, `kotex.sty` ships in `cjk-ko`, the XeTeX backend in `xetexko`, and the default Hangul fonts in `unfonts-core`: `tlmgr install collection-langkorean xetexko`.

---

## 4. Hidden-`Tex` Mobjects and Hangul

Several Manim mobjects look like plain-text helpers but invoke `Tex`/`MathTex` internally. The middle columns were measured on Manim CE v0.22.1:

| Mobject / Method | Renderer | Default `pdflatex` | With `use_korean_tex()` | Korean-Safe Without kotex |
|------------------|----------|--------------------|-------------------------|---------------------------|
| `brace.get_text("한글")` | `Tex` | Crashes | Works | `brace.put_at_tip(Text("한글", font=KFONT, font_size=22))` |
| `BulletedList("항목 1", ...)` | `Tex` | Crashes | Works | `korean_bullet_list(...)` (`VGroup` of `Dot` + `Text`) |
| `BarChart(..., bar_names=["가로", "세로"])` | `Tex` | Crashes | Works | Omit `bar_names` and place `Text` under `chart.bars` |
| `Title("제목")` | `Tex` | Crashes | Works | `Text(...)` + `Underline` or a plain `Text` title |
| `MathTex(r"\text{기울기}")` | `MathTex` | Crashes | Works | `VGroup(Text(...), MathTex(...))` |
| `axes.get_x_axis_label("시간")` | `MathTex` (math mode) | Crashes | **Renders nothing — no error** | `axes.get_x_axis_label(Text("시간", font=KFONT, font_size=24))` |
| `MathTex(r"기울기 = m")` | `MathTex` (math mode) | Crashes | **Hangul silently dropped** | `MathTex(r"\text{기울기} = m")` under kotex, or `Text` + `MathTex` |
| `Table([["가로", "2"], ...])` | Pango `Paragraph` | Works, but needs a Korean font | Works | Pass `element_to_mobject_config={"font": KFONT}` |

When any of these fails to compile, the launcher prints the `scripts/tex_doctor.py` diagnosis (see `references/troubleshooting.md`). The two rows that fail silently are caught by `check_layout([...])` (`empty_text` / `hangul_dropped`).

---

## 5. Korean Caption Cards, Line Breaks, and Reading Pace

- **Bottom caption safe zone**: Center a rounded dark translucent bar near the bottom (`buff=0.26–0.35`, `z_index=50`), clamping text width to `<= 12.2` Manim units (16:9 frame is `14.222` wide).
- **Natural `어절` breaks**: Break long Korean sentences at natural phrase boundaries (`\n` after `,` or `은/는/이/가`) rather than letting width clamping shrink text below readable classroom size (`font_size < 22`).
- **Reading-pace calibration**: Korean students read on-screen math captions at roughly **4–5 syllables/second (12–16 characters/second)** while simultaneously tracking geometry.
  - 15–25자 자막: minimum `3.0–4.0s` visible (animation + `self.wait()`)
  - 26–40자 자막: minimum `4.5–6.0s` visible
  - Key concept recap / "aha" card: `self.wait(3.0–6.0)` (or up to `8–12s` on closing summary frames)
- **Line spacing**: Set `line_spacing=0.80` to `0.90` on multi-line Korean `Text` for tight, clean card typography.

---

## 6. Korean Narration and Subtitles

The full procedure — `edge-tts` clip + `.srt` per beat, `add_narration(self, audio=..., srt=...)` in the scene, and the current limits of `manim-voiceover` — is in `references/rendering.md`, section 8. Korean specifics:

- Voices: `ko-KR-SunHiNeural` (female), `ko-KR-InJoonNeural` (male).
- Write the narration text as natural spoken sentences; one sentence per subtitle cue reads best (the `edge-tts` default boundary).
- Pace every beat from the narration length `add_narration` returns: animation `run_time` + `self.wait(...)` must cover it, plus a `0.4s` breathing pad (section 5 has the reading-speed numbers for captions without audio).
