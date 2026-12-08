# Troubleshooting Reference (Manim CE v0.20.1–v0.22)

## 1. Korean / CJK & LaTeX Errors

### First Step for Any LaTeX Failure: `scripts/tex_doctor.py`

Manim stops with `latex error converting to dvi. See log output above or the log file: <path>`. When the render was started with `scripts/run_manim.sh`, the diagnosis is appended to stderr automatically (`── tex_doctor: this run left a LaTeX log behind ──`; `MANIM_TEX_DOCTOR=0` turns it off). To run it by hand, pass the log, or a folder — the newest log in any `Tex/` folder below it is picked:

```bash
python3 scripts/tex_doctor.py media/Tex/<hash>.log
python3 scripts/tex_doctor.py media
```

It prints the real `!` error lines with the cause and the fix. The cases it recognizes (each reproduced on Manim CE v0.22.1):

| Log line | Usual cause in a Manim scene | Fix |
|----------|------------------------------|-----|
| `Unicode character 가 (U+AC00) not set up for use with LaTeX` | Hangul reached `pdflatex`, often through a hidden `Tex` (`Brace.get_text`, `BulletedList`, `BarChart(bar_names=...)`, `Title`, `\text{...}`) | Pango `Text(..., font=KFONT)`, or `use_korean_tex()` |
| `Unicode character ^^H (U+0008)` / `Missing $ inserted` with control characters in the `.tex`; under XeLaTeX `Text line contains an invalid character` | The string was not raw: `"\theta"`, `"\beta"`, `"\frac"` turned into tab / backspace / form feed | `MathTex(r"...")` |
| `Undefined control sequence` right before a `\special{dvisvgm:raw <g ...` | A `substrings_to_isolate` / `tex_to_color_map` key cut a control word (`"a"` inside `\frac`, `"g"` inside `\right`) | Drop the short key; split with separate arguments or `{{...}}` |
| `Undefined control sequence` (otherwise) | Typo, or a command that needs a package (`\mathscr` → `mathrsfs`) | Fix the name, or add the package to the `TexTemplate` preamble |
| `File 'xxx.sty' not found` | TeX package not installed | `tlmgr install xxx`, or remove it from the template |
| `Missing $ inserted` | Math syntax (`_`, `^`, `\frac`) inside `Tex(...)`, which is text mode | `$...$` inside `Tex`, or `MathTex`; `\_` for a literal underscore |
| `Misplaced alignment tab character &` | `&` in `Tex(...)` text | `\&`, or an alignment environment / `MathTex` |
| `Extra alignment tab has been changed to \cr` | More `&` than the environment has columns (`cases` has 2) | Remove the extra `&` or use `array` with a column spec |
| `Misplaced \noalign` / `Misplaced \omit` | A part boundary (`{{`, a separate argument, an isolated substring) right before `\hline` / `\multicolumn` | Keep `\\ \hline` in one piece |
| `Paragraph ended before \align* was complete` | Empty line inside a multi-line LaTeX string | Remove the blank line |
| `Missing } inserted` in `MathTex` | A literal `$` inside `MathTex` (already math mode), or unbalanced braces | Remove `$`; balance braces |
| `Double superscript` / `Double subscript` | `x^2^3` | `x^{2^3}` or `{x^2}^3` |
| `Package fontspec Error: The font "X" cannot be found` | `\setmainhangulfont{X}` with a family XeTeX cannot see | `korean_tex_template()` (guards with `\IfFontExistsTF`), or fix the name |
| `Package microtype Error: Disabling ligatures ...` | `TexTemplateLibrary.default` reused with `xelatex` | Build from a plain `TexTemplate`: `korean_tex_template()` |
| No `!` error, but Manim says it cannot convert `.dvi` to SVG | An unescaped `%` commented out the rest of the line (also right after a line break: `\\%`) | `\%` |
| No error at all, but text or a formula is missing on screen | Hangul in math mode under kotex (dropped), or a font without the glyphs (boxes) | `check_layout([...])` reports `empty_text` / `hangul_dropped` / `tofu`; build Korean formulas with `ko_mathtex(...)` |

### `LaTeX Error: Unicode character 가 (U+AC00) not set up for use with LaTeX`
**Cause:** Default `pdflatex` cannot compile Hangul. Often triggered silently by hidden-`Tex` mobjects: `Brace.get_text("한글")`, `BulletedList("한글")`, `BarChart(bar_names=["한글"])`, `Title("한글")`, `Axes.get_x_axis_label("한글")`, or `MathTex(r"\text{한글}")`.
**Fixes:**
1. Prefer Pango `Text(..., font=KFONT)` for Korean prose (`brace.put_at_tip(Text(...))`, `korean_bullet_list(...)`, `axes.get_x_axis_label(Text(...))`), **or**
2. Enable `XeLaTeX + kotex` before building the mobject:
   <!-- snippet: korean-tex -->
   ```python
   from manim_kit import use_korean_tex

   use_korean_tex()  # raises KoreanTexUnavailable with install steps if xelatex/kotex is missing
   ```
   Verify installation via `command -v xelatex && kpsewhich kotex.sty`.

### Hangul Is Missing but Nothing Failed (kotex Active)
**Cause:** Bare Hangul in math mode. `MathTex(r"기울기 = m")`, `Tex(r"$기울기$")`, and `axes.get_x_axis_label("시간")` (which builds a `MathTex`) compile under kotex and render no Hangul glyphs.
**Fix:** Wrap Hangul in `\text{...}` inside math (`ko_mathtex(...)` does it and verifies the result), or pass a `Text` / `Tex` object: `axes.get_x_axis_label(Text("시간", font=KFONT, font_size=24))`. `check_layout([label, eq])` reports these as `empty_text` / `hangul_dropped`.

### Korean Tofu (`□□□`) or Broken Font Fallback
**Cause:** Font name not installed (e.g., hardcoding `"Menlo"` or Linux font on macOS).
**Fix:** Inspect installed Pango fonts directly:
```bash
bash scripts/run_manim.sh --python-exec -c "import manimpango; print([f for f in manimpango.list_fonts() if any(k in f for k in ('Gothic','Pretendard','Noto','Nanum','Malgun','D2','Menlo'))])"
```
Use `pick_korean_font()` from `lib/manim_kit.py`.

### Raw String & Missing-Package LaTeX Errors
```python
# WRONG: "\frac" turns \f into form-feed; "\nabla" turns \n into a newline (wrong glyphs, no error)
# RIGHT:
MathTex(r"\frac{1}{2}")
```
Missing LaTeX package:
```python
tpl = TexTemplate()
tpl.add_to_preamble(r"\usepackage{mathrsfs}")
MathTex(r"\mathscr{L}", tex_template=tpl)
```
Lightweight macOS TeX option (instead of multi-GB full MacTeX): `brew install --cask basictex` + `sudo tlmgr install standalone preview doublestroke relsize fundus-calligra wasysym physics dvisvgm rsfs wasy cm-super collection-langkorean xetexko`.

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

## 3. Common Manim CE v0.20.1–v0.22 API Crashes

| Error Message | Cause | Verified CE Fix |
|---------------|-------|-----------------|
| `TypeError: Mobject.__init__() got unexpected keyword argument 'font'` | `DecimalNumber(0, font="Menlo")` | Remove `font=` (default uses `MathTex`), or use `Text` |
| `TypeError: Mobject.__init__() got unexpected keyword argument 't2c'` | ManimGL `MathTex(..., t2c=...)` | Use `MathTex(..., tex_to_color_map={...})` (exact keys) |
| `TypeError: Animation.__init__() got unexpected keyword argument 'matched_keys'` | ManimGL `TransformMatchingTex(..., matched_keys=...)` | Split into parts (separate arguments or `{{...}}`) + `key_map=` + `transform_mismatches=True` |
| `TypeError: Mobject.__getattr__.<locals>.getter() takes 1 positional argument but 2 were given` | `eq.get_parts_by_tex(...)` — removed in CE v0.20 | `eq.set_color_by_tex(...)` / `eq.set_opacity_by_tex(...)`, or index the parts (`eq[i]`) |
| `TypeError: AnnularSector.__init__() got multiple values for keyword argument 'outer_radius'` | Old `Sector(outer_radius=2)` | Use `Sector(radius=2)` |
| `TypeError: Code.__init__() got unexpected keyword argument 'code'` or `'font_size'` | Pre-v0.19 `Code()` args | Use `Code(code_string=..., paragraph_config={"font_size": 20})` |
| `TypeError: always_redraw() takes 1 positional argument` | `always_redraw(Brace, sq, UP)` | Wrap in lambda: `always_redraw(lambda: Brace(sq, UP))` |
| `TypeError: 'float' object is not callable` | `not_quite_there(0.7)` | `not_quite_there(smooth, 0.7)` or `not_quite_there(proportion=0.7)` |
| `TypeError: Animation.__init__() got unexpected keyword argument 'rate'` or `'radians'` | `Rotating(gear, rate=...)` | `Rotating(gear, angle=TAU, run_time=8)` (+ `cycle=True` if updater) |
| `TypeError: Mobject.__init__() got unexpected keyword argument 'letter_spacing'` | `Text(..., letter_spacing=...)` | `MarkupText('<span letter_spacing="4000">TITLE</span>', font=MONO)` |
| `ModuleNotFoundError: importlib_metadata` (macOS `uvx`) | `uvx` defaulted to Python 3.9 | Run `uvx --python 3.12 --from manim manim ...` (or `scripts/run_manim.sh`) |
| `ValueError: Invalid mode for data type` when an `ImageMobject` or `ZoomedScene` inset is drawn | Manim CE v0.20.1 / v0.21.0 together with Pillow 13 | Use Manim CE v0.22.1 (works with Pillow 13.0.0); check with `bash scripts/run_manim.sh --python-exec -c "import manim, PIL; print(manim.__version__, PIL.__version__)"` |

---

## 4. Silent Logic Pitfalls

- **`DecimalNumber` doesn't count**: `counter.animate.set_value(1000)` morphs `"0"` straight into `"1000"`. Use `ChangeDecimalToValue(counter, 1000)` or a `ValueTracker` updater.
- **`{{...}}` did not split**: `{{` opens a group only at the start of the string or right after a space. `{{m}}{{c^2}}`, `({{C}}`, and `\frac{{{b}}}{{{a}}}` stay unsplit with no error. Add the space (`{{m}} {{c^2}}`, `\frac{ {{b}} }{ {{a}} }`) or pass separate arguments; check with `print([p.tex_string for p in eq])`.
- **`set_color_by_tex` colors nothing**: it needs an exact match with a whole part's `tex_string` or an isolated substring. `"c"` does not match the part `c^2`, and `"E"` does not match the part `" E "` produced by `{{ E }}`. `color_mathtex(eq, {...})` from `lib/manim_kit.py` raises instead of staying silent.
- **`TransformMatchingTex` only cross-fades**: no part has the same `tex_string` on both sides, or the `key_map` keys do not exist (`{"+": "-"}` against the parts `" + "` / `" - "`). `substrings_to_isolate` does not help — it adds no parts. Print `tex_match_report(src, dst, key_map)` from `lib/manim_kit.py`.
- **`eq[i]` / `index_labels(eq)` see one part**: the formula is a single string (or only uses `substrings_to_isolate`). Split it, or label glyphs with `index_labels(eq[0])`.
- **`substrings_to_isolate` breaks LaTeX**: Never isolate a short substring that collides with LaTeX command names (e.g., `"g"` inside `\right`, `"a"` inside `\frac`). Split with separate arguments or `{{...}}` instead.
- **Hangul vanished under kotex**: bare Hangul in math mode is dropped without error — wrap it in `\text{...}` or use `ko_mathtex(...)` (see section 1).
- **`tex_match_report` / `mathtex_parts` raise `MathTexSplitError`**: the group contains something `TransformMatchingTex` cannot match either — a `Text`, a `SingleStringMathTex`, or a single part sliced out of a `MathTex` (Manim itself fails there with a bare `AssertionError`; v0.20.1 raises `AttributeError` for the last two). Pass whole `MathTex` / `Tex` mobjects, or use `TransformMatchingShapes`.
- **`manim.cfg` settings ignored**: Move keys from invalid `[renderer]`/`[tex]` sections into `[CLI]`.
- **Updater fights animation**: Wrap manual animation in `mob.suspend_updating()` / `mob.resume_updating()`.
- **Duplicate animation error**: Chain in one call: `self.play(c.animate.shift(RIGHT).set_color(RED))`.
- **Animating non-added mobject**: Call `self.add(mob)` or `Create`/`FadeIn` before `.animate`.

---

## 5. Fast Debugging Workflow

1. **Inspect a single still**: `bash scripts/run_manim.sh -ql -s script.py SceneName`
2. **Render only a failing beat**: `bash scripts/run_manim.sh -ql -n 5,9 script.py SceneName`
3. **Inspect equation part indices**: temporarily add `self.add(index_labels(eq))`, or `print(mathtex_parts(eq))` / `print(tex_match_report(a, b))` from `lib/manim_kit.py`
4. **Check overlaps across the full video**: `python3 scripts/qa_frames.py <clip.mp4> --out qa_out --interval 2`
5. **Clear stale cache**: pass `--disable_caching` or delete `media/`
6. **Explain a LaTeX compile failure**: printed automatically by `scripts/run_manim.sh`; by hand `python3 scripts/tex_doctor.py media`
7. **Check the layout in code**: `check_layout([title, card, caption], no_overlap=[card, caption], raise_on_issue=True)` before the `self.play(...)` of a stage
