#!/usr/bin/env python3
"""Live unit tests (need Manim + LaTeX): lib/manim_kit.py, the MathTex splitting rules the
docs state, Korean LaTeX, and scripts/tex_doctor.py against logs produced right here.

Run:
    bash scripts/run_manim.sh --python-exec tests/test_kit.py

MathTexRuleTests pins the behavior of the Manim release under test (written for CE 0.22.1;
identical on 0.20.1 / 0.21.0). If a future release changes the rules these tests fail on
purpose: update references/equations.md together with them.
"""

from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TESTS_DIR.parent
for extra in (REPO_ROOT / "lib", REPO_ROOT / "scripts", TESTS_DIR):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import numpy as np  # noqa: E402
from manim import (  # noqa: E402
    BLUE,
    DOWN,
    GREEN,
    LEFT,
    RED,
    RIGHT,
    UP,
    WHITE,
    YELLOW,
    Axes,
    BarChart,
    Brace,
    BulletedList,
    ChangeDecimalToValue,
    Circle,
    Code,
    DecimalNumber,
    Graph,
    Group,
    ManimColor,
    MathTex,
    Rotating,
    Scene,
    Sector,
    Square,
    Tex,
    TexTemplate,
    TexTemplateLibrary,
    Text,
    Title,
    TransformMatchingTex,
    VGroup,
    VMobject,
    always_redraw,
    config,
    index_labels,
    not_quite_there,
    smooth,
)

import manim  # noqa: E402
import manim_kit as kit  # noqa: E402
import doc_snippets  # noqa: E402
import tex_doctor  # noqa: E402

WORKDIR = Path(tempfile.mkdtemp(prefix="manim_skill_kit_tests_"))
config.media_dir = str(WORKDIR / "media")
config.verbosity = "CRITICAL"
config.dry_run = True
config.progress_bar = "none"

KOREAN_TEX_OK, KOREAN_TEX_DETAIL = kit.korean_tex_status()
needs_korean_tex = unittest.skipUnless(KOREAN_TEX_OK, f"xelatex + kotex not installed ({KOREAN_TEX_DETAIL})")


def glyphs(mobject) -> int:
    return len(mobject.family_members_with_points())


def hexcolor(mobject) -> str:
    """Color actually drawn: the first glyph/shape with points (a Text parent itself reports
    black on Manim CE <= 0.21, although its glyphs carry the requested color)."""
    members = mobject.family_members_with_points()
    target = members[0] if members else mobject
    return ManimColor(target.get_color()).to_hex().upper()


def parts(mobject) -> list:
    return [p.tex_string for p in mobject.submobjects]


def first_glyph_colors(mobject) -> list:
    return [hexcolor(p[0]) if len(p) else None for p in mobject]


def glyph_centers(mobject) -> np.ndarray:
    pts = np.array([g.get_center() for g in mobject.family_members_with_points()])
    return pts[np.lexsort((pts[:, 1], pts[:, 0]))]


def same_outline(a, b) -> bool:
    """True when the first glyphs of two mobjects have the same outline (same font and character)."""
    def signature(mobject):
        glyph = mobject.family_members_with_points()[0]
        return (glyph.points - glyph.get_center()) / max(glyph.width, glyph.height)

    sa, sb = signature(a), signature(b)
    return sa.shape == sb.shape and bool(np.allclose(sa, sb, atol=2e-3))


def inside_triangle(p, a, b, c, tol: float = 1e-9) -> bool:
    def cross(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])

    d1, d2, d3 = cross(a, b, p), cross(b, c, p), cross(c, a, p)
    has_neg = (d1 < -tol) or (d2 < -tol) or (d3 < -tol)
    has_pos = (d1 > tol) or (d2 > tol) or (d3 > tol)
    return not (has_neg and has_pos)


def verify_cells(row: str) -> list:
    return [cell.strip() for cell in row.strip().strip("|").split("|")]


def dry_scene(cls=Scene):
    scene = cls()
    scene.renderer.skip_animations = True
    scene.renderer._original_skipping_status = True
    return scene


# ---------------------------------------------------------------------------
# Fonts
# ---------------------------------------------------------------------------


class FontCacheTests(unittest.TestCase):
    def setUp(self):
        Text("가", font=kit.pick_korean_font())  # let Manim fill its own (separate) font-list cache first
        self.real = kit.manimpango.list_fonts
        self.calls = 0

        def counting():
            self.calls += 1
            return self.real()

        kit.manimpango.list_fonts = counting
        kit.refresh_font_cache()

    def tearDown(self):
        kit.manimpango.list_fonts = self.real
        kit.refresh_font_cache()

    def test_font_list_is_read_once_however_many_texts_are_built(self):
        for word in ("가", "나", "다", "라"):
            kit.korean_text(word)
        kit.pick_mono_font()
        kit.pick_korean_font()
        kit.caption_card("자막")
        self.assertEqual(self.calls, 1)

    def test_refresh_font_cache_rereads(self):
        kit.pick_korean_font()
        kit.refresh_font_cache()
        kit.pick_korean_font()
        self.assertEqual(self.calls, 2)

    def test_pick_font_order_and_fallback(self):
        installed = sorted(kit.installed_fonts())
        self.assertTrue(installed, "Pango reports no fonts")
        self.assertEqual(kit.pick_font(["No Such Font XYZ", installed[0], installed[-1]]), installed[0])
        self.assertEqual(kit.pick_font(["No Such Font XYZ"], fallback="fb"), "fb")
        self.assertIsInstance(kit.installed_fonts(), frozenset)
        self.assertIs(kit._installed_fonts, kit.installed_fonts)


# ---------------------------------------------------------------------------
# Palettes
# ---------------------------------------------------------------------------


class PaletteTests(unittest.TestCase):
    def tearDown(self):
        kit.set_default_palette(kit.DEEP_NAVY)

    def test_builtin_caption_text_matches_pre_2_1_output(self):
        # v2.0 used palette.text, except a hard-coded "#F8FAFC" for BRIGHT_WHITEBOARD.
        expected = {
            kit.DEEP_NAVY: "#F4F7FB",
            kit.CLASSIC_3B1B: "#FFFFFF",
            kit.BRIGHT_WHITEBOARD: "#F8FAFC",
            kit.OKABE_ITO: "#F8FAFC",
        }
        for palette, color in expected.items():
            self.assertEqual(palette.caption_fg, color)
            card = kit.caption_card("자막", palette=palette)
            self.assertEqual(hexcolor(card[1]), color)
            self.assertEqual(hexcolor(card[0]), palette.caption_bg.upper())

    def test_palette_without_caption_text_picks_the_contrasting_color(self):
        fields = dict(
            bg="#FFFFFF", grid="#CCCCCC", axis="#333333", panel="#FFFFFF", panel_border="#999999",
            text="#111111", muted="#555555", primary="#1D4ED8", secondary="#0F766E", accent="#D97706",
            run_color="#C2410C", rise_color="#0F766E", highlight="#BE123C", purple="#6D28D9",
        )
        light_with_dark_bar = kit.Palette(caption_bg="#000000", **fields)
        self.assertEqual(light_with_dark_bar.caption_fg, "#FFFFFF")
        light_with_light_bar = kit.Palette(caption_bg="#EEEEEE", **fields)
        self.assertEqual(light_with_light_bar.caption_fg, "#111111")
        explicit = kit.Palette(caption_bg="#000000", caption_text="#ABCDEF", **fields)
        self.assertEqual(explicit.caption_fg, "#ABCDEF")

    def test_palette_still_accepts_the_15_positional_fields_of_v2_0(self):
        p = kit.Palette("#000000", "#111111", "#222222", "#333333", "#444444", "#FFFFFF", "#666666", "#777777",
                        "#888888", "#999999", "#AAAAAA", "#BBBBBB", "#CCCCCC", "#DDDDDD", "#101010")
        self.assertIsNone(p.caption_text)
        self.assertEqual(p.caption_fg, "#FFFFFF")

    def test_helpers_default_to_deep_navy(self):
        self.assertIs(kit.get_default_palette(), kit.DEEP_NAVY)
        self.assertEqual(hexcolor(kit.korean_text("가")), kit.DEEP_NAVY.text)
        box = kit.label_box("가")
        self.assertEqual(hexcolor(box[1]), kit.DEEP_NAVY.text)
        self.assertEqual(ManimColor(box[0].get_fill_color()).to_hex().upper(), kit.DEEP_NAVY.bg)

    def test_set_default_palette_reaches_every_helper(self):
        pal = kit.BRIGHT_WHITEBOARD
        previous = kit.set_default_palette(pal)
        self.assertIs(previous, kit.DEEP_NAVY)
        plane = kit.make_math_plane()
        self.assertEqual(hexcolor(kit.korean_text("가")), pal.text)
        box = kit.label_box("가")
        self.assertEqual(hexcolor(box[1]), pal.text)
        self.assertEqual(ManimColor(box[0].get_fill_color()).to_hex().upper(), pal.bg)
        point = kit.point_with_label(plane, (1, 1), "P")
        self.assertEqual(hexcolor(point[0]), pal.text)
        self.assertEqual(hexcolor(point[1]), pal.text)
        self.assertEqual(hexcolor(kit.right_angle_marker(plane, (1, 0))), pal.accent)
        card = kit.info_card("제목", ["첫 줄", "둘째 줄"])
        self.assertEqual(ManimColor(card[0].get_stroke_color()).to_hex().upper(), pal.primary)
        self.assertEqual(ManimColor(card[0].get_fill_color()).to_hex().upper(), pal.panel)
        self.assertEqual(hexcolor(card[1][0]), pal.primary)
        self.assertEqual(hexcolor(card[1][1][0]), pal.text)
        self.assertEqual(hexcolor(card[1][1][1]), pal.muted)
        caption = kit.caption_card("자막")
        self.assertEqual(hexcolor(caption[1]), pal.caption_text)
        bullets = kit.korean_bullet_list(["하나"])
        self.assertEqual(hexcolor(bullets[0][0]), pal.accent)
        self.assertEqual(hexcolor(bullets[0][1]), pal.text)
        shapes, labels = kit.slope_triangle(plane, (0, 0), 2, 1, name="1배", h_label="가로", v_label="세로")
        self.assertEqual(hexcolor(shapes[3]), pal.primary)
        self.assertEqual(hexcolor(shapes[1]), pal.run_color)
        self.assertEqual(hexcolor(shapes[2]), pal.rise_color)
        self.assertEqual(ManimColor(labels[0][0].get_fill_color()).to_hex().upper(), pal.bg)
        self.assertEqual(ManimColor(plane.x_axis.get_stroke_color()).to_hex().upper(), pal.axis)

    def test_explicit_palette_and_color_arguments_win_over_the_default(self):
        kit.set_default_palette(kit.BRIGHT_WHITEBOARD)
        self.assertEqual(hexcolor(kit.korean_text("가", palette=kit.OKABE_ITO)), kit.OKABE_ITO.text)
        self.assertEqual(hexcolor(kit.korean_text("가", color="#123456")), "#123456")
        box = kit.label_box("가", color="#ABCDEF", fill="#010203")
        self.assertEqual(hexcolor(box[1]), "#ABCDEF")
        self.assertEqual(ManimColor(box[0].get_fill_color()).to_hex().upper(), "#010203")
        plane = kit.make_math_plane(palette=kit.DEEP_NAVY)
        self.assertEqual(hexcolor(kit.right_angle_marker(plane, (1, 0), color="#00FF00")), "#00FF00")
        self.assertEqual(hexcolor(kit.right_angle_marker(plane, (1, 0), palette=kit.CLASSIC_3B1B)), kit.CLASSIC_3B1B.accent)

    def test_set_default_palette_rejects_non_palettes(self):
        with self.assertRaises(TypeError):
            kit.set_default_palette("#FFFFFF")

    def test_palette_table_in_visual_design_doc_matches_the_kit(self):
        text = (REPO_ROOT / "references" / "visual-design.md").read_text(encoding="utf-8")
        rows = {
            "Deep Navy Classroom": kit.DEEP_NAVY,
            "Classic 3B1B": kit.CLASSIC_3B1B,
            "Bright Whiteboard": kit.BRIGHT_WHITEBOARD,
            "Okabe-Ito Colorblind-Safe": kit.OKABE_ITO,
        }
        for name, pal in rows.items():
            row = next(line for line in text.splitlines() if line.startswith(f"| **{name}**"))
            # Columns: Background | Primary | Secondary | Accent | Text / Muted (the last column is prose).
            colors = re.findall(r"#[0-9A-Fa-f]{6}", "|".join(verify_cells(row)[1:6]))
            self.assertEqual(colors, [pal.bg, pal.primary, pal.secondary, pal.accent, pal.text, pal.muted], name)


# ---------------------------------------------------------------------------
# Coordinate-geometry helpers
# ---------------------------------------------------------------------------


class GeometryTests(unittest.TestCase):
    def planes(self):
        square = kit.make_math_plane(x_range=(-6, 6, 1), y_range=(-4, 4, 1), x_length=12, y_length=8, shift_vec=np.zeros(3))
        stretched = kit.make_math_plane(x_range=(-6, 6, 1), y_range=(-4, 4, 1), x_length=9.0, y_length=3.2)
        moved = kit.make_math_plane(x_range=(-6, 6, 1), y_range=(-4, 4, 1), x_length=7.0, y_length=5.0)
        moved.scale(0.8).shift(RIGHT * 1.3 + DOWN * 0.7)
        return {"square": square, "stretched": stretched, "moved_scaled": moved}

    def test_right_angle_marker_sits_inside_the_triangle_for_every_sign(self):
        for plane_name, plane in self.planes().items():
            for dx, dy in ((2, 1), (-2, 1), (2, -1), (-2, -1), (3, 2), (-1, -3)):
                with self.subTest(plane=plane_name, dx=dx, dy=dy):
                    start, corner, end = (1, 1), (1 + dx, 1), (1 + dx, 1 + dy)
                    size = 0.2
                    marker = kit.right_angle_marker(plane, corner, run_sign=dx, rise_sign=dy, size=size)
                    a, b, c = (plane.c2p(*p) for p in (start, corner, end))
                    on_run, elbow, on_rise = marker.get_start(), marker.get_anchors()[1], marker.get_end()
                    # The elbow lies strictly inside the triangle; the two ends lie on the legs.
                    self.assertTrue(inside_triangle(elbow, a, b, c))
                    np.testing.assert_allclose(np.linalg.norm(on_run - b), size, atol=1e-6)
                    np.testing.assert_allclose(np.linalg.norm(on_rise - b), size, atol=1e-6)
                    run_dir = (a - b) / np.linalg.norm(a - b)
                    rise_dir = (c - b) / np.linalg.norm(c - b)
                    np.testing.assert_allclose((on_run - b) / size, run_dir, atol=1e-6)
                    np.testing.assert_allclose((on_rise - b) / size, rise_dir, atol=1e-6)
                    np.testing.assert_allclose(elbow, b + size * (run_dir + rise_dir), atol=1e-6)
                    self.assertEqual(marker.z_index, 20)

    def test_right_angle_marker_zero_sign_counts_as_positive(self):
        plane = self.planes()["square"]
        np.testing.assert_allclose(
            kit.right_angle_marker(plane, (2, 0), run_sign=0, rise_sign=0).get_anchors()[1],
            kit.right_angle_marker(plane, (2, 0), run_sign=1, rise_sign=1).get_anchors()[1],
        )

    def test_clip_x_for_card_stops_the_curve_before_the_card(self):
        for plane_name, plane in self.planes().items():
            for margin in (0.0, 0.28, 0.5):
                with self.subTest(plane=plane_name, margin=margin):
                    card = kit.info_card("제목", ["한 줄"]).to_edge(RIGHT, buff=0.36)
                    x_max = kit.clip_x_for_card(plane, card, margin=margin)
                    np.testing.assert_allclose(plane.c2p(x_max, 0)[0], card.get_left()[0] - margin, atol=1e-6)
                    line = plane.plot(lambda x: 0.5 * x, x_range=[0, x_max])
                    self.assertLessEqual(line.get_right()[0], card.get_left()[0] - margin + 1e-6)

    def test_slope_triangle_geometry_for_every_sign(self):
        plane = self.planes()["stretched"]
        for dx, dy in ((2, 1), (-2, 1), (2, -1), (-2, -1)):
            with self.subTest(dx=dx, dy=dy):
                start = (0.5, 0.5)
                shapes, labels = kit.slope_triangle(plane, start, dx, dy, name="1배", h_label="가로 2", v_label="세로 1")
                self.assertEqual((len(shapes), len(labels)), (5, 3))
                fill, h_seg, v_seg, hyp, marker = shapes
                a = plane.c2p(*start)
                b = plane.c2p(start[0] + dx, start[1])
                c = plane.c2p(start[0] + dx, start[1] + dy)
                np.testing.assert_allclose(h_seg.get_start(), a, atol=1e-6)
                np.testing.assert_allclose(h_seg.get_end(), b, atol=1e-6)
                np.testing.assert_allclose(v_seg.get_start(), b, atol=1e-6)
                np.testing.assert_allclose(v_seg.get_end(), c, atol=1e-6)
                np.testing.assert_allclose(hyp.get_start(), a, atol=1e-6)
                np.testing.assert_allclose(hyp.get_end(), c, atol=1e-6)
                self.assertTrue(inside_triangle(marker.get_anchors()[1], a, b, c))
                # Every label is placed outside the triangle, on the correct side.
                name_box, h_box, v_box = labels
                for box in labels:
                    self.assertFalse(inside_triangle(box.get_center(), a, b, c), f"label inside triangle for dx={dx}, dy={dy}")
                if dy >= 0:
                    self.assertLess(h_box.get_top()[1], b[1])
                else:
                    self.assertGreater(h_box.get_bottom()[1], b[1])
                if dx >= 0:
                    self.assertGreater(v_box.get_left()[0], b[0])
                else:
                    self.assertLess(v_box.get_right()[0], b[0])
                self.assertEqual(shapes.z_index, 14)
                self.assertEqual(labels.z_index, 30)

    def test_slope_triangle_flips_the_vertical_label_inward_near_a_right_side_card(self):
        plane = self.planes()["stretched"]
        _, near = kit.slope_triangle(plane, (3, 0), 2, 1, v_label="세로", inward_v_threshold_x=4.8)
        _, far = kit.slope_triangle(plane, (0, 0), 2, 1, v_label="세로", inward_v_threshold_x=4.8)
        corner_near, corner_far = plane.c2p(5, 0), plane.c2p(2, 0)
        self.assertLess(near[0].get_right()[0], corner_near[0])  # ex = 5 >= 4.8 -> label on the left (inside)
        self.assertGreater(far[0].get_left()[0], corner_far[0])  # ex = 2 -> label on the right (outside)

    def test_slope_triangle_explicit_label_shift_is_honored(self):
        plane = self.planes()["square"]
        _, default = kit.slope_triangle(plane, (0, 0), 2, 1, name="1배")
        _, legacy = kit.slope_triangle(plane, (0, 0), 2, 1, name="1배", label_shift=UP + LEFT)
        _, custom = kit.slope_triangle(plane, (0, 0), 2, 1, name="1배", label_shift=DOWN + RIGHT)
        np.testing.assert_allclose(default[0].get_center(), legacy[0].get_center(), atol=1e-9)  # v2.0 default for dx, dy > 0
        end = plane.c2p(2, 1)
        self.assertGreater(custom[0].get_center()[0], end[0])
        self.assertLess(custom[0].get_center()[1], end[1])

    def test_make_math_plane_is_shifted_left_at_z_zero(self):
        plane = kit.make_math_plane()
        self.assertEqual(plane.z_index, 0)
        self.assertLess(plane.get_center()[0], 0)

    def test_safe_fadeout_clears_the_scene(self):
        scene = dry_scene()
        scene.add(Square(), kit.korean_text("가"))
        kit.safe_fadeout(scene)
        self.assertEqual(scene.mobjects, [])
        kit.safe_fadeout(scene)  # empty scene: no error


# ---------------------------------------------------------------------------
# MathTex rules stated in SKILL.md / references/equations.md (L1-L3 regressions)
# ---------------------------------------------------------------------------


class MathTexRuleTests(unittest.TestCase):
    def test_parts_table_from_equations_md(self):
        self.assertEqual(parts(MathTex("a^2", "+", "b^2", "=", "c^2")), ["a^2", "+", "b^2", "=", "c^2"])
        self.assertEqual(parts(MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")), ["a^2", " + ", "b^2", " = ", "c^2"])
        self.assertEqual(parts(MathTex(r"{{E}} = {{m}} {{c^2}}")), ["E", " = ", "m", " ", "c^2"])
        self.assertEqual(parts(MathTex(r"{{E}} = {{m}}{{c^2}}")), ["E", " = ", "m", "{{c^2}}"])
        self.assertEqual(parts(MathTex(r"({{C}} + {{B}})")), ["({{C}} + ", "B", ")"])
        self.assertEqual(parts(MathTex(r"\frac{{{b}}}{{{a}}}")), [r"\frac{{{b}}}{{{a}}}"])
        self.assertEqual(parts(MathTex(r"\frac{ {{b}} }{ {{a}} }")), [r"\frac{ ", "b", " }{ ", "a", " }"])
        self.assertEqual(parts(MathTex(r"a^2+b^2=c^2", substrings_to_isolate=["a", "b", "c"])), ["a^2+b^2=c^2"])

    def test_parts_table_in_equations_md_is_what_manim_produces(self):
        """Evaluate the 'You write -> Top-level parts' table straight from the document."""
        lines = (REPO_ROOT / "references" / "equations.md").read_text(encoding="utf-8").splitlines()
        start = next(i for i, line in enumerate(lines) if line.startswith("| You write | Top-level parts"))
        rows = []
        for line in lines[start + 2:]:
            if not line.startswith("|"):
                break
            rows.append(verify_cells(line))
        self.assertGreaterEqual(len(rows), 8)
        for written, expected in rows:
            with self.subTest(row=written):
                expression = re.findall(r"`([^`]+)`", written)[0]
                eq = eval(expression, {"MathTex": MathTex})  # noqa: S307 - our own documentation
                if expected.startswith("one part"):
                    self.assertEqual(len(eq), 1)
                else:
                    listed = [span.replace("␣", " ") for span in re.findall(r"`([^`]+)`", expected)]
                    self.assertEqual(parts(eq), listed)

    def test_double_brace_opens_only_at_start_or_after_whitespace(self):
        self.assertEqual(len(MathTex(r"{{a}} + {{b}}")), 3)
        self.assertEqual(len(MathTex(r"x{{a}}")), 1)
        self.assertEqual(parts(MathTex("x\n{{a}}")), ["x\n", "a"])
        self.assertEqual(parts(MathTex(r"{{ a^2 }} + {{b}}")), [" a^2 ", " + ", "b"])  # inner spaces stay in the key

    def test_pieces_may_cut_through_braces(self):
        eq = MathTex(r"m = \frac{", "2", "}{", "4", "}")
        self.assertEqual(parts(eq), [r"m = \frac{", "2", "}{", "4", "}"])
        self.assertEqual([glyphs(p) for p in eq], [2, 1, 1, 1, 0])  # the fraction bar belongs to "}{"

    def test_isolation_colors_but_adds_no_parts(self):
        eq = MathTex(r"a^2+b^2=c^2", substrings_to_isolate=["a", "b", "c"])
        self.assertEqual(len(eq), 1)
        self.assertEqual(len(index_labels(eq)), 1)
        self.assertEqual(len(index_labels(eq[0])), 8)
        eq.set_color_by_tex("a", RED)
        colors = [hexcolor(g) for g in eq.family_members_with_points()]
        self.assertEqual(colors.count(ManimColor(RED).to_hex().upper()), 1)

        mapped = MathTex(r"x^2 + 2x", tex_to_color_map={"x": YELLOW})
        self.assertEqual(len(mapped), 1)
        colors = [hexcolor(g) for g in mapped.family_members_with_points()]
        self.assertEqual(colors.count(ManimColor(YELLOW).to_hex().upper()), 2)  # both x's

    def test_set_color_by_tex_is_exact_match_only(self):
        white = ManimColor(WHITE).to_hex().upper()
        green = ManimColor(GREEN).to_hex().upper()
        eq = MathTex(r"{{E}} = {{m}} {{c^2}}")
        eq.set_color_by_tex("c", GREEN)  # near miss: nothing happens, nothing is raised
        self.assertEqual(set(c for c in first_glyph_colors(eq) if c), {white})
        eq.set_color_by_tex("c^2", GREEN)
        self.assertEqual(first_glyph_colors(eq), [white, white, white, None, green])

        unsplit = MathTex(r"E = mc^2")
        unsplit.set_color_by_tex("E", BLUE)  # v0.19 colored the whole formula here; v0.20+ colors nothing
        self.assertEqual({hexcolor(g) for g in unsplit.family_members_with_points()}, {white})

        spaced = MathTex(r"{{ E }} = {{m}}")
        spaced.set_color_by_tex("E", BLUE)
        self.assertEqual(first_glyph_colors(spaced)[0], white)
        spaced.set_color_by_tex(" E ", BLUE)
        self.assertEqual(first_glyph_colors(spaced)[0], ManimColor(BLUE).to_hex().upper())

    def test_unsplit_adjacent_group_makes_set_color_by_tex_a_silent_no_op(self):
        # The exact failure shipped in v2.0's equations.md.
        eq = MathTex(r"{{E}} = {{m}}{{c^2}}")
        eq.set_color_by_tex("c^2", GREEN)
        self.assertNotIn(ManimColor(GREEN).to_hex().upper(), {hexcolor(g) for g in eq.family_members_with_points()})

    def test_splitting_does_not_change_the_layout(self):
        pairs = [
            (MathTex(r"A^2 + B^2 = C^2"), MathTex("A", "^2", "+", "B", "^2", "=", "C", "^2")),
            (MathTex(r"E = mc^2"), MathTex(r"{{E}} = {{m}} {{c^2}}")),
            (MathTex(r"m = \frac{2}{4}"), MathTex(r"m = \frac{ {{2}} }{ {{4}} }")),
            (MathTex(r"A = \sqrt{(C + B)(C - B)}"),
             MathTex("A", "=", r"\sqrt{", "(", "C", "+", "B", ")", "(", "C", "-", "B", ")", "}")),
        ]
        for whole, split in pairs:
            with self.subTest(tex=whole.tex_string):
                self.assertEqual(glyphs(whole), glyphs(split))
                np.testing.assert_allclose(glyph_centers(whole), glyph_centers(split), atol=1e-6)

    def test_transform_matching_tex_keys_are_exact_tex_strings(self):
        src = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")
        dst = MathTex(r"{{a^2}} = {{c^2}} - {{b^2}}")
        miss = kit.tex_match_report(src, dst, key_map={"+": "-"})
        self.assertEqual(miss.unused_key_map, (("+", "-"),))
        self.assertFalse(miss.ok)
        hit = kit.tex_match_report(src, dst, key_map={" + ": " - "})
        self.assertEqual(hit.key_mapped, ((" + ", " - "),))
        self.assertTrue(hit.ok)
        self.assertEqual(hit.matched, ("a^2", "b^2", " = ", "c^2"))

        a = MathTex("a^2", "+", "b^2", "=", "c^2")
        b = MathTex("a^2", "=", "c^2", "-", "b^2")
        self.assertTrue(kit.tex_match_report(a, b, key_map={"+": "-"}).ok)
        scene = dry_scene()
        scene.add(a)
        scene.play(TransformMatchingTex(a, b, key_map={"+": "-"}))

    def test_isolation_alone_gives_transform_matching_tex_nothing_to_match(self):
        src = MathTex(r"a^2 + b^2 = c^2", substrings_to_isolate=["a", "b", "c"])
        dst = MathTex(r"a^2 = c^2 - b^2", substrings_to_isolate=["a", "b", "c"])
        report = kit.tex_match_report(src, dst)
        self.assertEqual(report.matched, ())
        self.assertFalse(report.ok)

    def test_multi_step_derivation_from_equations_md_keeps_every_term_matched(self):
        kw = dict(tex_to_color_map={"A": BLUE, "B": RED, "C": GREEN})
        lines = [
            MathTex("A", "^2", "+", "B", "^2", "=", "C", "^2", **kw),
            MathTex("A", "^2", "=", "C", "^2", "-", "B", "^2", **kw),
            MathTex("A", "^2", "=", "(", "C", "+", "B", ")", "(", "C", "-", "B", ")", **kw),
            MathTex("A", "=", r"\sqrt{", "(", "C", "+", "B", ")", "(", "C", "-", "B", ")", "}", **kw),
        ]
        for prev, nxt in zip(lines, lines[1:]):
            report = kit.tex_match_report(prev, nxt)
            for term in ("A", "B", "C", "="):
                self.assertIn(term, report.matched)
        for line in lines:
            by_part = dict(zip(parts(line), first_glyph_colors(line)))
            self.assertEqual(by_part["A"], ManimColor(BLUE).to_hex().upper())
            self.assertEqual(by_part["B"], ManimColor(RED).to_hex().upper())
            self.assertEqual(by_part["C"], ManimColor(GREEN).to_hex().upper())

    def test_removed_and_remaining_part_apis(self):
        self.assertFalse(hasattr(MathTex, "get_parts_by_tex"))
        self.assertTrue(hasattr(MathTex, "get_part_by_tex"))
        eq = MathTex(r"Q + Q", substrings_to_isolate=["Q"])
        with self.assertRaises(TypeError):
            eq.get_parts_by_tex("Q")
        eq.set_opacity(0.2)
        eq.set_color_by_tex("Q", RED).set_opacity_by_tex("Q", 1.0)  # reaches both occurrences
        opaque = [g for g in eq.family_members_with_points() if g.get_fill_opacity() > 0.9]
        self.assertEqual(len(opaque), 2)

    def test_isolating_a_short_key_cuts_control_words(self):
        with self.assertRaises(ValueError):
            MathTex(r"\frac{a}{b}", substrings_to_isolate=["a"])

    def test_static_and_kit_lints_agree_with_manim(self):
        cases = [
            r"{{a}} + {{b}}", r"{{E}} = {{m}}{{c^2}}", r"\frac{{{b}}}{{{a}}}", r"({{C}} + {{B}})",
            r"{{ a^{b^{c}} }} + {{d}}", r"a^{{2}}", r"\frac{ {{b}} }{ {{a}} }", r"x {{y}}{{z}}", "x\n{{a}}",
            r"\{{a}} x", r"plain a^2 + b^2", r"{{A}} ^2 = ( {{C}} + {{B}} )",
        ]
        for tex in cases:
            with self.subTest(tex=tex):
                manim_parts = [s for s in MathTex._split_double_braces(tex) if s]
                # Escaped braces (\{, \}, \\) are not group syntax; ignore them when looking for a leftover "{{".
                left_unsplit = any("{{" in re.sub(r"\\[\\{}]", "", s) for s in manim_parts)
                self.assertEqual(bool(kit.lint_double_braces(tex)), left_unsplit)
                self.assertEqual(bool(doc_snippets.unopened_double_braces(tex)), left_unsplit)


# ---------------------------------------------------------------------------
# Kit MathTex helpers
# ---------------------------------------------------------------------------


class MathHelperTests(unittest.TestCase):
    def test_split_mathtex_returns_exactly_the_arguments(self):
        eq = kit.split_mathtex("a^2", "+", "b^2", "=", "c^2", font_size=40)
        self.assertIsInstance(eq, MathTex)
        self.assertEqual(kit.mathtex_parts(eq), ["a^2", "+", "b^2", "=", "c^2"])
        frac = kit.split_mathtex(r"m = \frac{", "2", "}{", "4", "}")
        self.assertEqual(len(frac), 5)

    def test_split_mathtex_rejects_what_manim_would_silently_change(self):
        for bad in (("a", ""), (r"{{a}} + b",), (r"\frac{{{b}}}{a}",), ("a", 2)):
            with self.subTest(args=bad):
                with self.assertRaises(kit.MathTexSplitError):
                    kit.split_mathtex(*bad)
        with self.assertRaises(kit.MathTexSplitError):
            kit.split_mathtex("a^2", "+", "b^2", tex_to_color_map={"z": RED})
        colored = kit.split_mathtex("a^2", "+", "b^2", tex_to_color_map={"a^2": RED})
        self.assertEqual(first_glyph_colors(colored)[0], ManimColor(RED).to_hex().upper())

    def test_color_mathtex_raises_instead_of_silently_doing_nothing(self):
        eq = kit.split_mathtex("E", "=", "m", "c^2")
        with self.assertRaises(kit.MathTexSplitError) as ctx:
            kit.color_mathtex(eq, {"c": GREEN})
        self.assertIn("exact match only", str(ctx.exception))
        self.assertEqual(set(first_glyph_colors(eq)), {ManimColor(WHITE).to_hex().upper()})  # nothing was half-applied
        kit.color_mathtex(eq, {"E": BLUE, "c^2": GREEN})
        self.assertEqual(first_glyph_colors(eq)[0], ManimColor(BLUE).to_hex().upper())
        self.assertEqual(first_glyph_colors(eq)[3], ManimColor(GREEN).to_hex().upper())
        isolated = MathTex(r"a^2+b^2", substrings_to_isolate=["a"])
        kit.color_mathtex(isolated, {"a": RED})  # isolated substrings are valid keys too

    def test_assert_mathtex_parts(self):
        eq = MathTex(r"{{E}} = {{m}}{{c^2}}")
        with self.assertRaises(kit.MathTexSplitError) as ctx:
            kit.assert_mathtex_parts(eq, ["E", " = ", "m", "c^2"])
        self.assertIn("{{c^2}}", str(ctx.exception))
        ok = MathTex(r"{{E}} = {{m}} {{c^2}}")
        self.assertIs(kit.assert_mathtex_parts(ok, ["E", " = ", "m", " ", "c^2"]), ok)

    def test_lint_double_braces_messages(self):
        self.assertEqual(kit.lint_double_braces(r"{{a}} + {{b}}"), [])
        self.assertEqual(len(kit.lint_double_braces(r"\frac{{{b}}}{{{a}}}")), 2)
        self.assertIn("follows '('", kit.lint_double_braces(r"({{C}}")[0])
        self.assertIn("never closed", kit.lint_double_braces(r"{{a} + b")[0])

    def test_tex_match_report_looks_through_groups_and_prints(self):
        a = MathTex("x", "+", "y")
        b = MathTex("y", "+", "z")
        report = kit.tex_match_report(Group(a, MathTex("z")), b)
        self.assertEqual(set(report.matched), {"+", "y", "z"})
        self.assertEqual(report.source_only, ("x",))
        self.assertIn("matched (move in place)", str(report))
        only_space = kit.tex_match_report(MathTex(r"{{a}} {{b}}"), MathTex(r"{{c}} {{d}}"))
        self.assertEqual(only_space.matched, (" ",))
        self.assertFalse(only_space.ok)  # a shared blank part is not a real match


# ---------------------------------------------------------------------------
# Korean LaTeX
# ---------------------------------------------------------------------------


class KoreanTexTemplateTests(unittest.TestCase):
    def test_template_structure(self):
        tpl = kit.korean_tex_template()
        self.assertEqual((tpl.tex_compiler, tpl.output_format), ("xelatex", ".xdv"))
        self.assertIn(r"\usepackage{kotex}", tpl.preamble)
        picked = kit.pick_font(kit.KOREAN_FONT_CANDIDATES, fallback="")
        if picked:
            self.assertIn(r"\IfFontExistsTF{%s}{\setmainhangulfont{%s}\setsanshangulfont{%s}}{}" % (picked, picked, picked), tpl.preamble)
        plain = kit.korean_tex_template(font=False)
        self.assertNotIn("hangulfont", plain.preamble)
        named = kit.korean_tex_template(font="Some Family", preamble=[r"\usepackage{mathrsfs}"])
        self.assertIn(r"\setmainhangulfont{Some Family}", named.preamble)
        self.assertTrue(named.preamble.rstrip().endswith(r"\usepackage{mathrsfs}"))
        with self.assertRaises(ValueError):
            kit.korean_tex_template(font="Bad}Name")

    def test_use_korean_tex_reports_a_missing_toolchain(self):
        original_which = shutil.which
        original_template = config.tex_template
        try:
            shutil.which = lambda name, *a, **k: None if name == "xelatex" else original_which(name, *a, **k)
            kit.korean_tex_status.cache_clear()
            self.assertFalse(kit.has_xelatex_kotex())
            with self.assertRaises(kit.KoreanTexUnavailable) as ctx:
                kit.use_korean_tex()
            message = str(ctx.exception)
            self.assertIn("xelatex is not on PATH", message)
            self.assertIn("tlmgr install", message)
            self.assertIn("Text", message)
            self.assertFalse(kit.use_korean_tex(required=False))
            self.assertIs(config.tex_template, original_template)

            shutil.which = lambda name, *a, **k: "/bin/sh" if name == "xelatex" else None
            kit.korean_tex_status.cache_clear()
            self.assertIn("kpsewhich", kit.korean_tex_status()[1])
        finally:
            shutil.which = original_which
            kit.korean_tex_status.cache_clear()
            config.tex_template = original_template


@needs_korean_tex
class KoreanTexRenderTests(unittest.TestCase):
    WORD = "기울기 변화율"

    def setUp(self):
        self.original_template = config.tex_template

    def tearDown(self):
        config.tex_template = self.original_template

    def test_use_korean_tex_installs_the_template_and_hangul_renders(self):
        self.assertTrue(kit.use_korean_tex())
        self.assertEqual(config.tex_template.tex_compiler, "xelatex")
        self.assertEqual(glyphs(Tex("기울기")), 3)
        self.assertEqual(glyphs(Tex(r"기울기 $m = \frac{\Delta y}{\Delta x}$")), 3 + 7)
        cases = MathTex(r"f(x) = \begin{cases} x^2 & (x \ge 0\text{일 때}) \\ -x^2 & (x < 0\text{일 때}) \end{cases}")
        self.assertEqual(glyphs(cases) - glyphs(MathTex(r"f(x) = \begin{cases} x^2 & (x \ge 0) \\ -x^2 & (x < 0) \end{cases}")), 4)

    def test_hangul_font_follows_the_pango_font_and_falls_back_safely(self):
        picked = kit.pick_font(kit.KOREAN_FONT_CANDIDATES, fallback="")
        if not picked:
            self.skipTest("no candidate Korean font installed for Pango")
        default = Tex(self.WORD, tex_template=kit.korean_tex_template(font=False))
        matched = Tex(self.WORD, tex_template=kit.korean_tex_template())
        missing = Tex(self.WORD, tex_template=kit.korean_tex_template(font="No Such Font XYZ 123"))
        self.assertEqual(glyphs(default), 6)
        self.assertEqual(glyphs(matched), 6)
        # A different font was really selected: the first syllable's outline differs from kotex's default ...
        self.assertFalse(same_outline(matched, default))
        # ... and an unknown family silently falls back to the kotex default instead of failing.
        self.assertTrue(same_outline(missing, default))
        self.assertAlmostEqual(missing.width, default.width, places=6)

    def test_unguarded_missing_font_fails_which_is_why_the_guard_exists(self):
        tpl = kit.korean_tex_template(font=False, preamble=[r"\setmainhangulfont{No Such Font XYZ 123}"])
        with self.assertRaises(ValueError):
            Tex("가", tex_template=tpl)

    def test_tex_pango_size_ratio_constant_is_what_manim_produces(self):
        picked = kit.pick_font(kit.KOREAN_FONT_CANDIDATES, fallback="")
        if not picked:
            self.skipTest("no candidate Korean font installed for Pango")
        pango = Text(self.WORD, font=picked, font_size=36)
        tex = Tex(self.WORD, font_size=36, tex_template=kit.korean_tex_template())
        self.assertAlmostEqual(pango.height / tex.height, kit.TEX_PANGO_SIZE_RATIO, delta=0.03)
        scaled = Tex(self.WORD, font_size=36 * kit.TEX_PANGO_SIZE_RATIO, tex_template=kit.korean_tex_template())
        self.assertAlmostEqual(scaled.height / pango.height, 1.0, delta=0.03)
        self.assertAlmostEqual(scaled.width / pango.width, 1.0, delta=0.03)

    def test_bare_hangul_in_math_mode_is_dropped_without_error(self):
        kit.use_korean_tex()
        self.assertEqual(glyphs(MathTex(r"기울기 = m")), glyphs(MathTex(r"= m")))
        self.assertEqual(glyphs(Tex(r"$기울기 = m$")), glyphs(MathTex(r"= m")))
        self.assertEqual(glyphs(MathTex(r"\text{기울기} = m")), glyphs(MathTex(r"= m")) + 3)

    def test_hidden_tex_table_with_korean_template(self):
        kit.use_korean_tex()
        axes = Axes()
        self.assertEqual(glyphs(Brace(Square(), DOWN).get_text("한글")), 2)
        self.assertEqual(glyphs(BulletedList("항목 일", "항목 이")), 2 * (3 + 1))
        self.assertGreater(glyphs(BarChart(values=[1, 2], bar_names=["가로", "세로"])), 4)
        self.assertEqual(glyphs(Title("제목")), 2 + 1)
        self.assertEqual(glyphs(MathTex(r"\text{기울기}")), 3)
        self.assertEqual(glyphs(axes.get_x_axis_label("시간")), 0)  # math mode: silently empty
        self.assertEqual(glyphs(axes.get_x_axis_label(Tex("시간"))), 2)
        self.assertEqual(glyphs(axes.get_x_axis_label(kit.korean_text("시간"))), 2)


class HiddenTexUnderPdflatexTests(unittest.TestCase):
    def test_hangul_crashes_every_hidden_tex_mobject_under_default_pdflatex(self):
        self.assertEqual(config.tex_template.tex_compiler, "latex")
        axes = Axes()
        builders = {
            "Brace.get_text": lambda: Brace(Square(), DOWN).get_text("한글"),
            "BulletedList": lambda: BulletedList("항목 일", "항목 이"),
            "BarChart(bar_names)": lambda: BarChart(values=[1, 2], bar_names=["가로", "세로"]),
            "Title": lambda: Title("제목"),
            r"MathTex(\text)": lambda: MathTex(r"\text{기울기}"),
            "MathTex(bare)": lambda: MathTex(r"기울기 = m"),
            "Axes.get_x_axis_label(str)": lambda: axes.get_x_axis_label("시간"),
        }
        for name, build in builders.items():
            with self.subTest(mobject=name):
                with self.assertRaises(ValueError):
                    build()

    def test_pango_alternatives_work_without_any_tex_package(self):
        brace = Brace(Square(), DOWN)
        label = kit.korean_text("한글", size=22)
        brace.put_at_tip(label)
        self.assertEqual(glyphs(label), 2)
        self.assertEqual(len(kit.korean_bullet_list(["하나", "둘", "셋"])), 3)
        self.assertEqual(glyphs(Axes().get_x_axis_label(kit.korean_text("시간", size=24))), 2)


# ---------------------------------------------------------------------------
# tex_doctor on logs produced by this very environment
# ---------------------------------------------------------------------------


class TexDoctorLiveTests(unittest.TestCase):
    def diagnose_failure(self, build, exception=ValueError):
        media = Path(tempfile.mkdtemp(prefix="doctor_", dir=WORKDIR))
        original = config.media_dir
        config.media_dir = str(media)
        try:
            with self.assertRaises(exception) as ctx:
                build()
        finally:
            config.media_dir = original
        diagnosis = tex_doctor.diagnose_path(media)
        self.assertIsNotNone(diagnosis, "no TeX log was left behind")
        return diagnosis, str(ctx.exception)

    def test_manim_error_message_names_the_log_the_doctor_reads(self):
        diagnosis, message = self.diagnose_failure(lambda: MathTex(r"\fraq{1}{2}"))
        self.assertIn("log file:", message)
        self.assertIn(Path(diagnosis.log_path).name, message)

    def test_rules_against_real_failures(self):
        missing_pkg = TexTemplate()
        missing_pkg.add_to_preamble(r"\usepackage{nosuchpackagexyz}")
        cases = {
            "korean-under-pdflatex": lambda: MathTex(r"\text{기울기}"),
            "unicode-under-pdflatex": lambda: MathTex("α + β"),
            "nonraw-string": lambda: MathTex("\theta + \beta"),
            "isolation-cut-command": lambda: MathTex(r"\frac{a}{b}", substrings_to_isolate=["a"]),
            "undefined-command": lambda: MathTex(r"\mathscr{L}"),
            "missing-package": lambda: MathTex("x", tex_template=missing_pkg),
            "math-in-text-mode": lambda: Tex(r"file_name"),
            "misplaced-ampersand": lambda: Tex(r"a & b"),
            "too-many-columns": lambda: MathTex(r"\begin{cases} a & b & c \end{cases}"),
            "split-before-rule": lambda: MathTex(r"\begin{array}{c} a \\", r"\hline b \end{array}"),
            "blank-line-in-math": lambda: MathTex("a = b\n\n c = d"),
            "brace-or-delimiter": lambda: MathTex(r"$x^2$"),
            "double-script": lambda: MathTex(r"x^2^3"),
            "unclosed-environment": lambda: MathTex(r"\begin{cases} x \\ y"),
            "undefined-environment": lambda: MathTex(r"\begin{foo} x \end{foo}"),
            "unescaped-special-char": lambda: Tex(r"item #1"),
        }
        for rule, build in cases.items():
            with self.subTest(rule=rule):
                diagnosis, _ = self.diagnose_failure(build)
                self.assertIn(rule, diagnosis.rules, tex_doctor.format_report(diagnosis))

    def test_second_isolation_cut_and_form_feed_variants(self):
        diagnosis, _ = self.diagnose_failure(lambda: MathTex(r"\left( g \right)", substrings_to_isolate=["g"]))
        self.assertIn("isolation-cut-command", diagnosis.rules)
        self.assertIn(r"\ri", diagnosis.findings[0].cause)
        diagnosis, _ = self.diagnose_failure(lambda: MathTex("\frac{1}{2}"))
        self.assertIn("nonraw-string", diagnosis.rules)

    def test_unescaped_percent_is_found_in_the_source_when_latex_reports_no_error(self):
        diagnosis, message = self.diagnose_failure(lambda: MathTex(r"50% of x"))
        self.assertIn("does not support converting", message)  # Manim's misleading message
        self.assertEqual(diagnosis.findings, [])
        self.assertTrue(any("unescaped '%'" in note for note in diagnosis.notes))

    @needs_korean_tex
    def test_xelatex_rules(self):
        bad_font = kit.korean_tex_template(font=False, preamble=[r"\setmainhangulfont{No Such Font XYZ 123}"])
        diagnosis, _ = self.diagnose_failure(lambda: Tex("가", tex_template=bad_font))
        self.assertIn("font-not-found", diagnosis.rules)
        self.assertEqual(diagnosis.engine, "xelatex")

        from_default = TexTemplateLibrary.default.copy()
        from_default.tex_compiler = "xelatex"
        from_default.output_format = ".xdv"
        from_default.add_to_preamble(r"\usepackage{kotex}")
        diagnosis, _ = self.diagnose_failure(lambda: Tex("가", tex_template=from_default))
        self.assertIn("pdftex-only-preamble", diagnosis.rules)

    def test_non_raw_newline_escape_is_silent(self):
        # Documented in equations.md / troubleshooting.md: "\nabla" compiles and draws the wrong glyphs.
        self.assertEqual(glyphs(MathTex("\nabla f")), 5)  # a, b, l, a, f
        self.assertEqual(glyphs(MathTex(r"\nabla f")), 2)


# ---------------------------------------------------------------------------
# The doc-example runner itself (so a green doc run actually means something)
# ---------------------------------------------------------------------------


class DocSnippetRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import snippet_fixtures

        cls.fixtures = snippet_fixtures
        cls.base_ns = doc_snippets.base_namespace()
        snippet_fixtures.write_asset_files(WORKDIR)

    def run_code(self, code, **directives):
        block = doc_snippets.Block(REPO_ROOT / "references" / "synthetic.md", 10, "python", code, dict(directives))
        with doc_snippets.strict_hooks():
            return doc_snippets.run_block(block, self.base_ns, self.fixtures)

    def test_fragment_with_placeholders_really_runs(self):
        result = self.run_code(
            "self.play(Create(circle), run_time=1.2)\n"
            "self.play(ReplacementTransform(circle, square))\n"
            "tracker = ValueTracker(0)\n"
            "self.play(tracker.animate.set_value(3))\n"
            "assert tracker.get_value() == 3 and square in self.mobjects and circle not in self.mobjects\n"
        )
        self.assertEqual((result.status, result.detail), ("PASS", ""))

    def test_exception_in_a_fragment_is_a_failure_with_the_doc_line(self):
        result = self.run_code("x = 1\ny = Sector(outer_radius=2)\n")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("TypeError", result.detail)
        self.assertIn("references/synthetic.md:11", result.detail)

    def test_unknown_placeholder_is_a_failure_not_a_skip(self):
        result = self.run_code("self.add(mystery_object)\n")
        self.assertEqual(result.status, "FAIL")
        self.assertIn("NameError", result.detail)
        self.assertIn("snippet_fixtures.py", result.detail)

    def test_silent_mathtex_failures_fail_the_block(self):
        cases = {
            "unsplit braces": 'eq = MathTex(r"{{E}} = {{m}}{{c^2}}")\n',
            "frac braces": 'eq = MathTex(r"x^2 + \\frac{{{b}}}{{{a}}}x")\n',
            "near-miss color": 'eq = MathTex(r"{{E}} = {{m}} {{c^2}}")\neq.set_color_by_tex("c", GREEN)\n',
            "near-miss opacity": 'eq = MathTex("a", "+", "b")\neq.set_opacity_by_tex("ab", 0.5)\n',
            "color map key": 'eq = MathTex("a^2 + b^2", tex_to_color_map={"z": RED})\n',
            "key_map miss": (
                'a = MathTex(r"{{a^2}} + {{b^2}} = {{c^2}}")\nb = MathTex(r"{{a^2}} = {{c^2}} - {{b^2}}")\n'
                'self.play(TransformMatchingTex(a, b, key_map={"+": "-"}))\n'
            ),
            "nothing matches": 'self.play(TransformMatchingTex(MathTex("a + b"), MathTex("b + a")))\n',
        }
        for name, code in cases.items():
            with self.subTest(case=name):
                result = self.run_code(code)
                self.assertEqual(result.status, "FAIL", name)
                self.assertIn("DocLintError", result.detail)

    def test_the_corrected_forms_pass(self):
        result = self.run_code(
            'eq = MathTex(r"{{E}} = {{m}} {{c^2}}")\neq.set_color_by_tex("c^2", GREEN)\n'
            'a = MathTex("a^2", "+", "b^2", "=", "c^2")\nb = MathTex("a^2", "=", "c^2", "-", "b^2")\n'
            'self.play(TransformMatchingTex(a, b, key_map={"+": "-"}))\n'
        )
        self.assertEqual((result.status, result.detail), ("PASS", ""))

    def test_scene_classes_defined_by_a_block_are_constructed(self):
        ok = self.run_code(
            "class Demo(MovingCameraScene):\n    def construct(self):\n"
            "        self.camera.frame.save_state()\n        self.play(self.camera.frame.animate.set(width=4))\n"
        )
        self.assertEqual((ok.status, ok.detail), ("PASS", ""))
        broken = self.run_code("class Demo(Scene):\n    def construct(self):\n        self.play(Create(undefined_thing))\n")
        self.assertEqual(broken.status, "FAIL")
        self.assertIn("references/synthetic.md:12", broken.detail)

    def test_scene_directive_selects_the_class_of_self(self):
        plain = self.run_code("self.set_camera_orientation(phi=1.0)\n")
        self.assertEqual(plain.status, "FAIL")
        three_d = self.run_code("self.set_camera_orientation(phi=1.0)\n", scene="ThreeDScene")
        self.assertEqual((three_d.status, three_d.detail), ("PASS", ""))

    def test_skip_marker_and_marker_errors(self):
        skipped = self.run_code("import not_installed_plugin\n", skip="external plugin")
        self.assertEqual((skipped.status, skipped.detail), ("SKIP_MARKED", "external plugin"))
        block = doc_snippets.Block(REPO_ROOT / "references" / "synthetic.md", 1, "python", "x = 1", {}, ["unknown snippet directive 'x'"])
        with doc_snippets.strict_hooks():
            self.assertEqual(doc_snippets.run_block(block, self.base_ns, self.fixtures).status, "FAIL")

    def test_blocks_cannot_leak_config_palette_or_hooks(self):
        width, template, palette = config.frame_width, config.tex_template, kit.get_default_palette()
        result = self.run_code(
            "from manim_kit import BRIGHT_WHITEBOARD, set_default_palette\n"
            "config.frame_width = 9.0\nconfig.pixel_width = 1080\n"
            'config.tex_template = TexTemplate(tex_compiler="xelatex", output_format=".xdv")\n'
            "set_default_palette(BRIGHT_WHITEBOARD)\n"
        )
        self.assertEqual(result.status, "PASS")
        self.assertEqual(config.frame_width, width)
        self.assertIs(config.tex_template, template)
        self.assertIs(kit.get_default_palette(), palette)
        MathTex(r"{{E}} = {{m}}{{c^2}}")  # outside strict_hooks() Manim is untouched: no DocLintError

    @needs_korean_tex
    def test_korean_tex_directive_activates_the_template_for_one_block(self):
        without = self.run_code('label = Tex(r"기울기 $m$")\n')
        self.assertEqual(without.status, "FAIL")
        directives = {"korean-tex": None}
        block = doc_snippets.Block(REPO_ROOT / "references" / "synthetic.md", 1, "python",
                                   'label = Tex(r"기울기 $m$")\nassert len(label.family_members_with_points()) == 4\n', directives)
        with doc_snippets.strict_hooks():
            result = doc_snippets.run_block(block, self.base_ns, self.fixtures)
        self.assertEqual((result.status, result.detail), ("PASS", ""))
        self.assertEqual(config.tex_template.tex_compiler, "latex")

    def test_korean_tex_block_is_reported_as_environment_skip_when_the_toolchain_is_missing(self):
        original = kit.korean_tex_status
        kit.korean_tex_status = lambda: (False, "xelatex is not on PATH")
        try:
            block = doc_snippets.Block(REPO_ROOT / "references" / "synthetic.md", 1, "python", 'Tex("가")', {"korean-tex": None})
            with doc_snippets.strict_hooks():
                result = doc_snippets.run_block(block, self.base_ns, self.fixtures)
        finally:
            kit.korean_tex_status = original
        self.assertEqual(result.status, "SKIP_ENV")  # counted and printed as skipped, never as passed
        self.assertIn("xelatex is not on PATH", result.detail)

    def test_every_documented_placeholder_can_be_built(self):
        ctx = self.fixtures.Context(lambda: dry_scene())
        for name in self.fixtures.FIXTURES:
            with self.subTest(placeholder=name):
                self.assertIsNotNone(ctx.get(name))


# ---------------------------------------------------------------------------
# Manim CE API facts the docs rely on
# ---------------------------------------------------------------------------


class ManimApiTests(unittest.TestCase):
    def test_signatures_listed_in_skill_md(self):
        self.assertTrue(issubclass(Text, VMobject))
        self.assertEqual(len(VGroup(Circle(), Text("테스트", font=kit.pick_korean_font()))), 2)
        Sector(radius=2)
        Code(code_string="x = 1", language="python", paragraph_config={"font_size": 20})
        Rotating(Square(), angle=3.14, run_time=2)
        always_redraw(lambda: Brace(Square(), UP))
        self.assertTrue(0.0 <= not_quite_there(smooth, 0.7)(0.5) <= 1.0)
        self.assertTrue(0.0 <= not_quite_there(proportion=0.7)(0.5) <= 1.0)
        ChangeDecimalToValue(DecimalNumber(0), 10)
        Graph(vertices=[1, 2, 3], edges=[(1, 2), (1, 3)], layout="tree", layout_config={"root_vertex": 1})

    def test_broken_forms_listed_in_troubleshooting_md_really_fail(self):
        with self.assertRaises(TypeError):
            DecimalNumber(0, font="Menlo")
        with self.assertRaises(TypeError):
            Sector(outer_radius=2)
        with self.assertRaises(TypeError):
            always_redraw(Brace, Square(), UP)
        with self.assertRaises(TypeError):
            not_quite_there(0.7)(0.5)
        with self.assertRaises(TypeError):
            MathTex("x", t2c={"x": RED})
        with self.assertRaises(TypeError):
            TransformMatchingTex(MathTex("x"), MathTex("x"), matched_keys=["x"])

    def test_kit_is_importable_under_both_names(self):
        import importlib

        sys.path.insert(0, str(REPO_ROOT))
        try:
            legacy = importlib.import_module("lib.manim_kit")
        finally:
            sys.path.remove(str(REPO_ROOT))
        self.assertEqual(Path(legacy.__file__).resolve(), Path(kit.__file__).resolve())
        for name in ("caption_card", "info_card", "slope_triangle", "korean_tex_template", "pick_korean_font"):
            self.assertTrue(callable(getattr(legacy, name)))
        self.assertEqual(sorted(n for n in kit.__all__ if not hasattr(kit, n)), [])

    def test_kit_version_matches_skill_md(self):
        skill = (REPO_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn(f"version: {kit.__version__}", skill)


class SkipReportingResult(unittest.TextTestResult):
    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.stream.writeln(f"SKIP {test.id()}: {reason}")


if __name__ == "__main__":
    print(f"manim {manim.__version__}; korean tex: {KOREAN_TEX_OK} ({KOREAN_TEX_DETAIL}); font: {kit.pick_korean_font()}")
    os.chdir(WORKDIR)
    runner = unittest.TextTestRunner(verbosity=1, resultclass=SkipReportingResult)
    unittest.main(testRunner=runner)
