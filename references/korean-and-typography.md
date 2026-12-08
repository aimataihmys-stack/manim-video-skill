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

# GOOD: replacing captions or cards
self.play(ReplacementTransform(old_cap, new_cap), run_time=0.7)

# GOOD: emphasis without jamo splitting
self.play(GrowFromCenter(badge), run_time=0.8)
self.play(Indicate(key_word, color=YELLOW, scale_factor=1.08), run_time=1.0)
```

Reserve `Write()` for `MathTex` formulas and short Latin symbols.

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

- **Font match.** With `\usepackage{kotex}` alone, Hangul is set in kotex's default serif (UnBatang), which looks out of place next to Pango sans `Text`. The template adds `\setmainhangulfont` / `\setsanshangulfont` for the same family `pick_korean_font()` returns, wrapped in `\IfFontExistsTF{...}` so a family XeTeX cannot find falls back to the kotex default instead of failing. Pass `font="Noto Serif KR"` to choose a family, `font=False` for the kotex default.
- **Missing toolchain.** `use_korean_tex()` raises `KoreanTexUnavailable` naming what is missing (`xelatex`, or `kotex.sty`) and how to install it. `use_korean_tex(required=False)` returns `False` instead, so one script can fall back to Option A:

<!-- snippet: korean-tex -->
```python
from manim_kit import korean_text, use_korean_tex

if use_korean_tex(required=False):
    label = Tex(r"기울기 $m$", font_size=36)
else:
    label = VGroup(korean_text("기울기", size=28), MathTex("m", font_size=36)).arrange(RIGHT, buff=0.2)
```

- **Size match.** At the same `font_size` and the same family, Pango `Text` is about `1.34×` larger than kotex `Tex` (measured ratio `1.338`, exported as `TEX_PANGO_SIZE_RATIO`). For Hangul that must look the same size in both pipelines, use `Tex(..., font_size=28 * TEX_PANGO_SIZE_RATIO)` next to `Text(..., font_size=28)`.
- **Math mode drops bare Hangul.** kotex typesets Hangul only in text mode. `MathTex(r"기울기 = m")` and `Tex(r"$기울기$")` compile without error and render **no Hangul glyphs at all**. Inside math, always write `\text{기울기}`.

Without the kit, the same template is three lines:

<!-- snippet: korean-tex -->
```python
tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
tpl.add_to_preamble(r"\usepackage{kotex}")
tpl.add_to_preamble(r"\IfFontExistsTF{Pretendard}{\setmainhangulfont{Pretendard}\setsanshangulfont{Pretendard}}{}")
config.tex_template = tpl
```

Check availability with `kpsewhich kotex.sty` and `command -v xelatex` (run automatically by `scripts/setup.sh`). In TeX Live, `kotex.sty` ships in `cjk-ko`, the XeTeX backend in `xetexko`, and the default Hangul fonts in `unfonts-core`: `tlmgr install collection-langkorean xetexko`.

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

When any of these fails to compile, run `python3 scripts/tex_doctor.py <log>` (see `references/troubleshooting.md`).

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

## 6. Korean Narration TTS Pipeline (`edge-tts` + `ffmpeg`)

Because `manim-voiceover` can hit dependency friction with Manim CE v0.20+ / PyAV, generating scene narration with `edge-tts` (free neural Korean voices) and measuring exact durations with `ffprobe` is reliable and reproducible:

```bash
# Install edge-tts in an isolated tool environment
uvx edge-tts --voice ko-KR-SunHiNeural --text "직선 위 어느 두 점을 잡아도 기울기는 같습니다." --write-media audio/beat1.mp3
# Alternative male voice: ko-KR-InJoonNeural

# Inspect exact duration in seconds
ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 audio/beat1.mp3
```

Then either:
1. Trigger audio directly inside Manim scenes with `self.add_sound("audio/beat1.mp3")` and match `run_time + self.wait()` to the measured `ffprobe` duration (+ `0.4s` breathing pad), **or**
2. Concatenate per-beat audio files with `ffmpeg` and mux onto `final.mp4` (see `references/rendering.md`).
