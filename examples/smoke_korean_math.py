"""End-to-end Korean Math smoke-test scene (verified on Manim CE v0.22.1).

Exercises:
- Runtime Korean font auto-detection (pick_korean_font)
- Korean FadeIn reveals (zero Write() jamo splitting) and FadeTransform caption / card swaps
- Coordinate plane clipped strictly before the right-side info card (clip_x_for_card)
- Preserving 1x unit triangles visibly inside a 2x/3x scaled triangle
- Ghost-free stage transitions (FadeOut labels separately from shapes)
- Exact coordinate-geometry right-angle markers
- Split MathTex (separate arguments) + TransformMatchingTex with verified part matching + ChangeDecimalToValue counter
- check_layout(): titles, cards, labels and captions stay inside the frame and off each other
- Clean Group(*self.mobjects) scene exit

Run:
    bash scripts/run_manim.sh -ql examples/smoke_korean_math.py KoreanSlopeSmokeScene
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
    ChangeDecimalToValue,
    Circumscribe,
    Create,
    DecimalNumber,
    FadeIn,
    FadeOut,
    FadeTransform,
    MathTex,
    Scene,
    TransformFromCopy,
    TransformMatchingTex,
    VGroup,
    Write,
    rush_from,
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
    clip_x_for_card,
    info_card,
    korean_text,
    make_math_plane,
    pick_korean_font,
    safe_fadeout,
    slope_triangle,
    split_mathtex,
    tex_match_report,
)


class KoreanSlopeSmokeScene(Scene):
    def construct(self):
        pal = DEEP_NAVY
        kfont = pick_korean_font()
        self.camera.background_color = pal.bg

        # 1. Header & initial card (used to compute exact curve right-edge clearance)
        title = korean_text("직선 위 두 점, 왜 기울기가 같을까?", size=40, color=pal.text, weight=BOLD, font=kfont)
        title.to_edge(UP, buff=0.30)

        card1 = info_card(
            "기본 움직임 (1배)",
            ["가로거리 2", "세로거리 1", "비율 = 1/2"],
            accent=pal.primary,
            palette=pal,
            width=3.85,
            font=kfont,
        )
        card1.to_edge(RIGHT, buff=0.36).shift(UP * 0.95)

        plane = make_math_plane(x_range=(-0.4, 6.8, 1), y_range=(-0.4, 3.8, 1), x_length=7.9, y_length=4.5, palette=pal)
        x_lab = MathTex("x", font_size=28, color=pal.axis).next_to(plane.x_axis.get_end(), RIGHT, buff=0.08)
        y_lab = MathTex("y", font_size=28, color=pal.axis).next_to(plane.y_axis.get_end(), UP, buff=0.08)

        # Clip plotted line cleanly before right-side card so it NEVER pierces the card border
        safe_max_x = min(6.35, clip_x_for_card(plane, card1, margin=0.30))
        main_line = plane.plot(lambda x: 0.5 * x, x_range=[-0.2, safe_max_x], color=pal.primary, stroke_width=6.5)
        main_line.set_z_index(4)

        cap = caption_card("기본 한 번: 가로로 2만큼 가면, 세로로 1만큼 올라갑니다.", palette=pal, font=kfont)

        self.add_subcaption("직선 위 두 점의 기울기가 왜 같은지 기본 움직임부터 살펴봅니다.", duration=4.0)
        self.play(FadeIn(title, shift=DOWN * 0.14), FadeIn(plane), FadeIn(x_lab), FadeIn(y_lab), run_time=0.9)
        self.play(Create(main_line), FadeIn(cap), run_time=1.0)

        # 2. 1x unit triangle (shapes and labels separated to prevent ghost-label clutter)
        u1_shapes, u1_labels = slope_triangle(
            plane, (0, 0), 2, 1, color=pal.primary, palette=pal,
            name="1배", h_label="가로 2", v_label="세로 1",
            fill_opacity=0.16, angle_size=0.19, label_shift=UP + LEFT, font=kfont,
        )
        self.play(Create(u1_shapes), FadeIn(u1_labels), FadeIn(card1, shift=LEFT * 0.12), run_time=1.2)
        # Layout QA on what is on screen now: inside the frame, and the card / caption / labels apart.
        check_layout([title, card1, cap, u1_labels], no_overlap=[title, card1, cap, *u1_labels], raise_on_issue=True)
        self.wait(1.2)

        # 3. Repeat 1x units and overlay 2x big triangle while preserving unit structure!
        cap2 = caption_card("2배로 크게 잡아도 1배 삼각형 2개가 모인 것이라 비율은 그대로입니다.", palette=pal, font=kfont)
        card2 = info_card(
            "2배로 크게 잡아도",
            ["가로 4 / 세로 2", "1배 2개가 모여 2배", "비율 = 2/4 = 1/2"],
            accent=pal.secondary,
            palette=pal,
            width=3.85,
            font=kfont,
        )
        card2.to_edge(RIGHT, buff=0.36).shift(UP * 0.95)

        u2_shapes, _ = slope_triangle(
            plane, (2, 1), 2, 1, color=pal.primary, palette=pal,
            fill_opacity=0.11, angle_size=0.17, font=kfont,
        )
        big2_shapes, big2_labels = slope_triangle(
            plane, (0, 0), 4, 2, color=pal.secondary, palette=pal,
            name="2배 (1배×2)", h_label="가로 4", v_label="세로 2",
            fill_opacity=0.11, angle_size=0.22, label_shift=UP + LEFT, font=kfont,
        )

        # Fade out old 1x text labels completely; dim shape-only units inside 2x triangle
        self.play(
            FadeOut(u1_labels),
            u1_shapes.animate.set_opacity(0.45),
            TransformFromCopy(u1_shapes, u2_shapes),
            # A different Korean sentence replaces the old one: cross-fade it. ReplacementTransform
            # would interpolate unrelated glyph outlines and smear the strokes mid-way.
            FadeTransform(cap, cap2),
            FadeTransform(card1, card2),
            run_time=1.2,
        )
        cap = cap2
        card = card2
        self.play(u2_shapes.animate.set_opacity(0.45), Create(big2_shapes), FadeIn(big2_labels), run_time=1.1)
        self.wait(1.3)

        # 4. Equation morph + verified ChangeDecimalToValue counter.
        # Separate arguments are the parts TransformMatchingTex matches on: "m" and "=" stay
        # in place and the fraction morphs as one piece. (Writing \frac{{{2}}}{{{4}}} would
        # NOT split on Manim CE >= 0.20.1 and the whole formula would just cross-fade.)
        eq1 = split_mathtex(r"m", r"=", r"\frac{2}{4}", font_size=44, color=pal.secondary)
        eq2 = split_mathtex(r"m", r"=", r"\frac{1}{2}", font_size=44, color=pal.accent)
        report = tex_match_report(eq1, eq2)
        assert report.matched == ("m", "="), report
        assert report.source_only == (r"\frac{2}{4}",) and report.target_only == (r"\frac{1}{2}",), report
        eq1.next_to(card, DOWN, buff=0.45)
        eq2.move_to(eq1)

        pct_prefix = korean_text("일정 비율 확인: ", size=22, color=pal.muted, font=kfont)
        pct_num = DecimalNumber(0, font_size=28, num_decimal_places=0, color=pal.accent)
        pct_unit = korean_text("%", size=22, color=pal.accent, weight=BOLD, font=kfont)
        pct_row = VGroup(pct_prefix, pct_num, pct_unit).arrange(RIGHT, buff=0.08)
        pct_row.next_to(eq1, DOWN, buff=0.26).shift(LEFT * 0.25)
        # Keep "%" unit smoothly attached as digits expand from 0 -> 100 (Manim CE v0.20+ .always)
        pct_unit.always.next_to(pct_num, RIGHT, buff=0.06)

        cap3 = caption_card("따라서 직선 위 어느 두 점을 잡아도 기울기 m = 1/2로 항상 일정합니다.", palette=pal, font=kfont)
        check_layout([card, eq1, pct_row, cap3, big2_labels], no_overlap=[card, eq1, pct_row, cap3, *big2_labels], raise_on_issue=True)
        self.play(FadeTransform(cap, cap3), Write(eq1), FadeIn(pct_row), run_time=0.9)
        cap = cap3
        self.play(
            TransformMatchingTex(eq1, eq2, transform_mismatches=True),
            ChangeDecimalToValue(pct_num, 100),
            run_time=1.3,
            rate_func=rush_from,
        )
        self.play(Circumscribe(eq2, color=pal.accent, fade_out=True), run_time=1.0)
        self.wait(1.2)

        # 5. Clean exit
        safe_fadeout(self, run_time=0.6)
        self.wait(0.2)
