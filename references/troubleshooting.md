# Troubleshooting Reference (Manim CE v0.20–v0.22+)

## 1. Korean / CJK & LaTeX Errors

### `LaTeX Error: Unicode character 가 (U+AC00) not set up for use with LaTeX`
**Cause:** Default `pdflatex` cannot compile Hangul. Often triggered silently by hidden-`Tex` mobjects: `Brace.get_text("한글")`, `BulletedList("한글")`, `BarChart(bar_names=["한글"])`, `Axes.get_x_axis_label("한글")`, or `MathTex(r"\text{한글}")`.
**Fixes:**
1. Prefer Pango `Text(..., font=KFONT)` for Korean prose (`brace.put_at_tip(Text(...))`, `korean_bullet_list(...)`, `axes.get_x_axis_label(Text(...))`), **or**
2. Enable `XeLaTeX + kotex`:
   ```python
   tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
   tpl.add_to_preamble(r"\usepackage{kotex}")
   config.tex_template = tpl
   ```
   Verify installation via `command -v xelatex && kpsewhich kotex.sty`.

### Korean Tofu (`□□□`) or Broken Font Fallback
**Cause:** Font name not installed (e.g., hardcoding `"Menlo"` or Linux font on macOS).
**Fix:** Inspect installed Pango fonts directly:
```bash
python3 -c "import manimpango; print([f for f in manimpango.list_fonts() if any(k in f for k in ('Gothic','Pretendard','Noto','Nanum','Malgun','D2','Menlo'))])"
```
Use `pick_korean_font()` from `lib/manim_kit.py`.

### Raw String & Brace LaTeX Errors
```python
# WRONG: "\frac" turns \f into form-feed
# RIGHT:
MathTex(r"\frac{1}{2}")
```
Missing LaTeX package:
```python
tpl = TexTemplate()
tpl.add_to_preamble(r"\usepackage{mathrsfs}")
MathTex(r"\mathscr{L}", tex_template=tpl)
```
Lightweight macOS TeX option (instead of multi-GB full MacTeX): `brew install --cask basictex` + `sudo tlmgr install standalone preview doublestroke relsize fundus-calligra wasysym physics dvisvgm rsfs wasy cm-super cjk-ko kotex-utf`.

---

## 2. `VGroup` vs `Group` & `NotImplementedError` (Accurate Diagnosis)

### `TypeError: Only values of type VMobject can be added as submobjects of VGroup`
**True cause:** A non-`VMobject` such as **`ImageMobject`**, `ValueTracker`, `Point`, or another `Group` was passed into `VGroup`.  
*(Note: `Text` and `MarkupText` **ARE** `VMobject`s in Manim CE — `VGroup(rect, Text("라벨"))` works completely fine!)*
```python
# GOOD: Text + shapes in VGroup
card = VGroup(RoundedRectangle(width=4, height=1.5), Text("라벨", font=KFONT))

# GOOD: ImageMobject + Text requires Group
mixed = Group(ImageMobject("photo.png"), Text("참고", font=KFONT))

# GOOD: Scene-wide cleanup always uses Group
self.play(FadeOut(Group(*self.mobjects)))
```

### `NotImplementedError: Please override in a child class.`
**True cause:** Calling a vector-path animation (`Create`, `Write`, `ShowCreation`) on a `Group` (because `Mobject.pointwise_become_partial` is only implemented on `VMobject`/`VGroup`).
**Fix:** Use `VGroup` if all children are `VMobject`s, or animate a `Group` with `FadeIn` / `FadeOut` / `GrowFromCenter` / `.animate.shift(...)`.

---

## 3. Common Manim CE v0.20–v0.22+ API Crashes

| Error Message | Cause | Verified CE Fix |
|---------------|-------|-----------------|
| `TypeError: Mobject.__init__() got unexpected keyword argument 'font'` | `DecimalNumber(0, font="Menlo")` | Remove `font=` (default uses `MathTex`), or use `Text` |
| `TypeError: Mobject.__init__() got unexpected keyword argument 't2c'` | ManimGL `MathTex(..., t2c=...)` | Use `MathTex(..., tex_to_color_map={...})` with `{{...}}` |
| `TypeError: Animation.__init__() got unexpected keyword argument 'matched_keys'` | ManimGL `TransformMatchingTex(..., matched_keys=...)` | Use `{{...}}` isolation + `key_map=` + `transform_mismatches=True` |
| `TypeError: AnnularSector.__init__() got multiple values for keyword argument 'outer_radius'` | Old `Sector(outer_radius=2)` | Use `Sector(radius=2)` |
| `TypeError: Code.__init__() got unexpected keyword argument 'code'` or `'font_size'` | Pre-v0.19 `Code()` args | Use `Code(code_string=..., paragraph_config={"font_size": 20})` |
| `TypeError: always_redraw() takes 1 positional argument` | `always_redraw(Brace, sq, UP)` | Wrap in lambda: `always_redraw(lambda: Brace(sq, UP))` |
| `TypeError: 'float' object is not callable` | `not_quite_there(0.7)` | `not_quite_there(smooth, 0.7)` or `not_quite_there(proportion=0.7)` |
| `TypeError: Animation.__init__() got unexpected keyword argument 'rate'` or `'radians'` | `Rotating(gear, rate=...)` | `Rotating(gear, angle=TAU, run_time=8)` (+ `cycle=True` if updater) |
| `TypeError: Mobject.__init__() got unexpected keyword argument 'letter_spacing'` | `Text(..., letter_spacing=...)` | `MarkupText('<span letter_spacing="4000">TITLE</span>', font=MONO)` |
| `ModuleNotFoundError: importlib_metadata` (macOS `uvx`) | `uvx` defaulted to Python 3.9 | Run `uvx --python 3.12 --from manim manim ...` (or `scripts/run_manim.sh`) |

---

## 4. Silent Logic Pitfalls

- **`DecimalNumber` doesn't count**: `counter.animate.set_value(1000)` morphs `"0"` straight into `"1000"`. Use `ChangeDecimalToValue(counter, 1000)` or a `ValueTracker` updater.
- **`set_color_by_tex` paints entire equation**: You forgot to split `MathTex` via `{{...}}`, multiple args, or `substrings_to_isolate=[...]`.
- **`substrings_to_isolate` breaks LaTeX**: Never isolate a short substring that collides with LaTeX command names (e.g., `"g"` inside `\right`). Use `{{...}}` double braces instead.
- **`manim.cfg` settings ignored**: Move keys from invalid `[renderer]`/`[tex]` sections into `[CLI]`.
- **Updater fights animation**: Wrap manual animation in `mob.suspend_updating()` / `mob.resume_updating()`.
- **Duplicate animation error**: Chain in one call: `self.play(c.animate.shift(RIGHT).set_color(RED))`.
- **Animating non-added mobject**: Call `self.add(mob)` or `Create`/`FadeIn` before `.animate`.

---

## 5. Fast Debugging Workflow

1. **Inspect a single still**: `bash scripts/run_manim.sh -ql -s script.py SceneName`
2. **Render only a failing beat**: `bash scripts/run_manim.sh -ql -n 5,9 script.py SceneName`
3. **Inspect equation part indices**: temporarily add `self.add(index_labels(eq))`
4. **Check overlaps across the full video**: `python3 scripts/qa_frames.py <clip.mp4> --out qa_out --interval 2`
5. **Clear stale cache**: pass `--disable_caching` or delete `media/`
