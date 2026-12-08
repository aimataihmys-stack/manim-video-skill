"""Korean-inside-LaTeX smoke scene (XeLaTeX + kotex), verified on Manim CE v0.22.1.

Exercises:
- use_korean_tex(): toolchain check + a template whose Hangul font follows the Pango font
- Tex with Hangul and inline math; ko_mathtex() wraps bare Hangul in \\text{...} and verifies it rendered
  (a plain MathTex would drop it without any error)
- check_layout(): nothing off-frame, nothing overlapping, no silently empty formula
- TEX_PANGO_SIZE_RATIO: Hangul from Tex next to Hangul from Pango Text at the same visual size
- split_mathtex parts + TransformMatchingTex where the Korean term and the fraction bar stay in place
- A hidden-Tex helper that needs the Korean template: Brace.get_text("한글")

The scene asserts its own Hangul glyph counts, so a silently empty formula fails the render.

Run:
    bash scripts/run_manim.sh -ql examples/smoke_korean_tex.py KoreanTexSmokeScene
"""

from __future__ import annotations

import sys
from pathlib import Path

from manim import (
    BOLD,
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Brace,
    FadeIn,
    GrowFromCenter,
    MathTex,
    Scene,
    Tex,
    TransformMatchingTex,
    VGroup,
)

# scripts/run_manim.sh already puts <skill>/lib on PYTHONPATH; this keeps the example
# runnable with a plain `manim` command from any working directory as well.
KIT_DIR = Path(__file__).resolve().parent.parent / "lib"
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))

from manim_kit import (  # noqa: E402
    DEEP_NAVY,
    caption_card,
    check_layout,
    ko_mathtex,
    korean_text,
    pick_korean_font,
    safe_fadeout,
    split_mathtex,
    tex_font_size,
    tex_match_report,
    use_korean_tex,
)


def glyphs(mobject) -> int:
    return len(mobject.family_members_with_points())


class KoreanTexSmokeScene(Scene):
    def construct(self):
        pal = DEEP_NAVY
        kfont = pick_korean_font()
        self.camera.background_color = pal.bg

        # Raises KoreanTexUnavailable (with install steps) if xelatex or kotex.sty is missing.
        use_korean_tex()

        title = korean_text("LaTeX 안의 한글 (XeLaTeX + kotex)", size=38, color=pal.text, weight=BOLD, font=kfont)
        title.to_edge(UP, buff=0.40)

        # 1. Same word from both pipelines, size-matched with the measured ratio.
        pango_word = korean_text("기울기", size=34, color=pal.primary, font=kfont)
        tex_word = Tex("기울기", font_size=tex_font_size(34), color=pal.accent)
        assert glyphs(tex_word) == 3, f"expected 3 Hangul glyphs from Tex, got {glyphs(tex_word)}"
        size_ratio = tex_word.height / pango_word.height
        assert abs(size_ratio - 1.0) < 0.05, f"Tex/Pango Hangul height ratio {size_ratio:.3f} is off"
        pango_tag = korean_text("Pango Text", size=20, color=pal.muted, font=kfont)
        tex_tag = korean_text("kotex Tex", size=20, color=pal.muted, font=kfont)
        pair = VGroup(
            VGroup(pango_word, pango_tag).arrange(DOWN, buff=0.16),
            VGroup(tex_word, tex_tag).arrange(DOWN, buff=0.16),
        ).arrange(RIGHT, buff=1.4)
        pair.next_to(title, DOWN, buff=0.45)

        # 2. Hangul in text mode with inline math; Hangul inside math must sit in \text{...}.
        definition = Tex(r"기울기 $m = \dfrac{\Delta y}{\Delta x}$", font_size=44, color=pal.text)
        assert glyphs(definition) >= 3 + 6, f"definition lost glyphs: {glyphs(definition)}"

        step1 = split_mathtex(r"\text{기울기}", "=", r"\frac{", r"\text{세로}", "}{", r"\text{가로}", "}", font_size=46)
        step2 = split_mathtex(r"\text{기울기}", "=", r"\frac{", "1", "}{", "2", "}", font_size=46)
        hangul_counts = (glyphs(step1[0]), glyphs(step1[3]), glyphs(step1[5]))
        assert hangul_counts == (3, 2, 2), f"Hangul parts lost glyphs: {hangul_counts}"
        report = tex_match_report(step1, step2)
        assert report.matched == (r"\text{기울기}", "=", r"\frac{", "}{", "}"), report
        step1.set_color_by_tex(r"\text{세로}", pal.rise_color)
        step1.set_color_by_tex(r"\text{가로}", pal.run_color)
        step2.set_color_by_tex("1", pal.rise_color)
        step2.set_color_by_tex("2", pal.run_color)

        # Bare Hangul inside math: MathTex would compile this and silently draw no Hangul at all.
        piecewise = ko_mathtex(
            r"f(x) = \begin{cases} x^2 & (x \ge 0일 때) \\ -x^2 & (x < 0일 때) \end{cases}",
            font_size=38,
            color=pal.muted,
        )
        lost = MathTex(r"f(x) = \begin{cases} x^2 & (x \ge 0일 때) \\ -x^2 & (x < 0일 때) \end{cases}", font_size=38)
        assert glyphs(piecewise) - glyphs(lost) == 4, (glyphs(piecewise), glyphs(lost))
        assert [issue.kind for issue in check_layout([lost])] == ["hangul_dropped"]

        definition.next_to(pair, DOWN, buff=0.55)
        step1.next_to(definition, DOWN, buff=0.55).shift(LEFT * 2.6)
        step2.move_to(step1)
        piecewise.next_to(definition, DOWN, buff=0.55).shift(RIGHT * 2.9)

        cap = caption_card("수식 안의 한글은 \\text{...} 안에 써야 사라지지 않습니다.", palette=pal, font=kfont)
        check_layout(
            [title, pair, definition, step1, step2, piecewise, cap],
            no_overlap=[title, pair, definition, step1, piecewise, cap],
            raise_on_issue=True,
        )

        self.add_subcaption("XeLaTeX과 kotex으로 수식 안에 한글을 넣는 예시입니다.", duration=3.0)
        self.play(FadeIn(title, shift=DOWN * 0.14), run_time=0.7)
        self.play(FadeIn(pair, shift=UP * 0.1), run_time=0.8)
        self.wait(0.8)
        self.play(FadeIn(definition), FadeIn(cap), run_time=0.9)
        self.wait(0.8)
        self.play(FadeIn(step1), FadeIn(piecewise), run_time=0.9)
        self.wait(0.8)
        self.play(TransformMatchingTex(step1, step2, transform_mismatches=True), run_time=1.3)

        # 3. Brace.get_text builds a Tex internally: it only accepts Hangul with the Korean template.
        brace = Brace(step2, DOWN, color=pal.accent)
        brace_label = brace.get_text("일정한 비율")
        brace_label.set_color(pal.accent)
        assert glyphs(brace_label) == 5, f"brace label lost glyphs: {glyphs(brace_label)}"
        check_layout([brace, brace_label], no_overlap=[brace_label, cap, piecewise], raise_on_issue=True)
        self.play(GrowFromCenter(brace), FadeIn(brace_label), run_time=0.8)
        self.wait(1.4)

        safe_fadeout(self, run_time=0.6)
        self.wait(0.2)
        print(
            "KOREAN_TEX_SCENE_OK "
            f"font={kfont} hangul_glyphs={hangul_counts} tex_pango_height_ratio={size_ratio:.3f}"
        )
