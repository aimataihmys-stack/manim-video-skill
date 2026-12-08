"""Reusable Korean & Math-Education helper kit for Manim CE v0.20–v0.22+.

Provides:
- Curated dark, light, and colorblind-safe palettes
- Runtime Korean & monospace font auto-detection via manimpango
- Optional XeLaTeX + kotex TexTemplate helper
- Battle-tested classroom UI mobjects (caption_card, info_card, label_box, korean_bullet_list)
- Coordinate-geometry helpers (make_math_plane, clip_x_for_card, right_angle_marker, slope_triangle)
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
from manim import (
    BLACK,
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    RIGHT,
    UP,
    Dot,
    FadeOut,
    Group,
    Line,
    Mobject,
    NumberPlane,
    Polygon,
    RoundedRectangle,
    Scene,
    TexTemplate,
    Text,
    VGroup,
    VMobject,
    config,
)

try:
    import manimpango
except Exception:  # pragma: no cover
    manimpango = None


@dataclass(frozen=True)
class Palette:
    bg: str
    grid: str
    axis: str
    panel: str
    panel_border: str
    text: str
    muted: str
    primary: str
    secondary: str
    accent: str
    run_color: str
    rise_color: str
    highlight: str
    purple: str
    caption_bg: str


DEEP_NAVY = Palette(
    bg="#0F1422",
    grid="#2A354A",
    axis="#D5DFEF",
    panel="#182033",
    panel_border="#4CC9F0",
    text="#F4F7FB",
    muted="#AAB7C8",
    primary="#4CC9F0",
    secondary="#80ED99",
    accent="#FFD166",
    run_color="#F9A03F",
    rise_color="#80ED99",
    highlight="#FF6B9A",
    purple="#B388FF",
    caption_bg="#000000",
)

CLASSIC_3B1B = Palette(
    bg="#1C1C1C",
    grid="#374151",
    axis="#E5E7EB",
    panel="#262626",
    panel_border="#58C4DD",
    text="#FFFFFF",
    muted="#9CA3AF",
    primary="#58C4DD",
    secondary="#83C167",
    accent="#FFFF00",
    run_color="#F59E0B",
    rise_color="#83C167",
    highlight="#FC6255",
    purple="#C084FC",
    caption_bg="#000000",
)

BRIGHT_WHITEBOARD = Palette(
    bg="#F8FAFC",
    grid="#CBD5E1",
    axis="#334155",
    panel="#FFFFFF",
    panel_border="#94A3B8",
    text="#0F172A",
    muted="#475569",
    primary="#1D4ED8",
    secondary="#0F766E",
    accent="#D97706",
    run_color="#C2410C",
    rise_color="#0F766E",
    highlight="#BE123C",
    purple="#6D28D9",
    caption_bg="#0F172A",
)

OKABE_ITO = Palette(
    bg="#12161F",
    grid="#2A3345",
    axis="#E2E8F0",
    panel="#1B2230",
    panel_border="#56B4E9",
    text="#F8FAFC",
    muted="#94A3B8",
    primary="#56B4E9",
    secondary="#009E73",
    accent="#F0E442",
    run_color="#E69F00",
    rise_color="#009E73",
    highlight="#D55E00",
    purple="#CC79A7",
    caption_bg="#000000",
)

KOREAN_FONT_CANDIDATES: tuple[str, ...] = (
    "Pretendard",
    "Apple SD Gothic Neo",
    "Noto Sans CJK KR",
    "Noto Sans KR",
    "NanumGothic",
    "Malgun Gothic",
    "AppleGothic",
)

MONO_FONT_CANDIDATES: tuple[str, ...] = (
    "JetBrains Mono",
    "D2Coding",
    "SF Mono",
    "Menlo",
    "DejaVu Sans Mono",
    "Liberation Mono",
    "Courier New",
)


def _installed_fonts() -> set[str]:
    if manimpango is None:
        return set()
    try:
        return set(manimpango.list_fonts())
    except Exception:
        return set()


def pick_font(candidates: Sequence[str], fallback: str = "") -> str:
    installed = _installed_fonts()
    for name in candidates:
        if name in installed:
            return name
    return fallback


def pick_korean_font(fallback: str = "Apple SD Gothic Neo") -> str:
    return pick_font(KOREAN_FONT_CANDIDATES, fallback=fallback)


def pick_mono_font(fallback: str = "Menlo") -> str:
    return pick_font(MONO_FONT_CANDIDATES, fallback=fallback)


def has_xelatex_kotex() -> bool:
    if shutil.which("xelatex") is None or shutil.which("kpsewhich") is None:
        return False
    proc = subprocess.run(["kpsewhich", "kotex.sty"], capture_output=True, text=True)
    return proc.returncode == 0


def korean_tex_template() -> TexTemplate:
    """Return a Manim CE TexTemplate configured for Korean via XeLaTeX + kotex."""
    tpl = TexTemplate(tex_compiler="xelatex", output_format=".xdv")
    tpl.add_to_preamble(r"\usepackage{kotex}")
    return tpl


def clamp_to_width(mob: Mobject, max_width: float) -> Mobject:
    if mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    return mob


def korean_text(
    s: str,
    size: int = 28,
    color: str = DEEP_NAVY.text,
    weight: str = NORMAL,
    line_spacing: float = 0.84,
    font: str | None = None,
) -> Text:
    return Text(
        s,
        font=font or pick_korean_font(),
        font_size=size,
        color=color,
        weight=weight,
        line_spacing=line_spacing,
    )


def caption_card(
    s: str,
    palette: Palette = DEEP_NAVY,
    size: int = 27,
    font: str | None = None,
    buff_down: float = 0.26,
) -> VGroup:
    """Bottom translucent subtitle card clamped safely inside the frame."""
    text_color = "#F8FAFC" if palette is BRIGHT_WHITEBOARD else palette.text
    t = korean_text(s, size=size, color=text_color, weight=BOLD, line_spacing=0.82, font=font)
    max_w = config.frame_width - 2.0
    clamp_to_width(t, max_w)
    box = RoundedRectangle(
        corner_radius=0.18,
        width=t.width + 0.68,
        height=t.height + 0.34,
        stroke_width=0,
        fill_color=palette.caption_bg,
        fill_opacity=0.72,
    )
    t.move_to(box.get_center())
    g = VGroup(box, t)
    g.to_edge(DOWN, buff=buff_down)
    g.set_z_index(50)
    return g


def label_box(
    s: str,
    color: str = DEEP_NAVY.text,
    size: int = 22,
    fill: str = DEEP_NAVY.bg,
    opacity: float = 0.86,
    font: str | None = None,
) -> VGroup:
    """Compact high-contrast badge for on-graph annotations (always FadeOut when stage ends)."""
    t = korean_text(s, size=size, color=color, weight=BOLD, font=font)
    box = RoundedRectangle(
        corner_radius=0.09,
        width=t.width + 0.22,
        height=t.height + 0.14,
        stroke_width=0,
        fill_color=fill,
        fill_opacity=opacity,
    )
    t.move_to(box.get_center())
    g = VGroup(box, t)
    g.set_z_index(30)
    return g


def info_card(
    title: str,
    lines: Sequence[str],
    accent: str = DEEP_NAVY.primary,
    palette: Palette = DEEP_NAVY,
    width: float = 3.9,
    size: int = 23,
    font: str | None = None,
) -> VGroup:
    """Right-side or grid summary card with consistent z-index and padding."""
    title_m = korean_text(title, size=25, color=accent, weight=BOLD, font=font)
    body_mobs = [
        korean_text(
            line,
            size=size,
            color=palette.text if i == 0 else palette.muted,
            weight=BOLD if i == 0 else NORMAL,
            font=font,
        )
        for i, line in enumerate(lines)
    ]
    body = VGroup(*body_mobs).arrange(DOWN, aligned_edge=LEFT, buff=0.13)
    content = VGroup(title_m, body).arrange(DOWN, aligned_edge=LEFT, buff=0.18)
    clamp_to_width(content, width - 0.45)

    bg = RoundedRectangle(
        width=width,
        height=max(1.4, content.height + 0.48),
        corner_radius=0.20,
        stroke_color=accent,
        stroke_opacity=0.70,
        stroke_width=2.0,
        fill_color=palette.panel,
        fill_opacity=0.94,
    )
    content.move_to(bg.get_center())
    g = VGroup(bg, content)
    g.set_z_index(40)
    return g


def korean_bullet_list(
    items: Iterable[str],
    palette: Palette = DEEP_NAVY,
    size: int = 25,
    bullet_color: str | None = None,
    buff: float = 0.24,
    font: str | None = None,
) -> VGroup:
    """Korean-safe bullet list that does not invoke pdflatex BulletedList."""
    b_color = bullet_color or palette.accent
    rows = []
    for item in items:
        dot = Dot(radius=0.065, color=b_color)
        txt = korean_text(item, size=size, color=palette.text, font=font)
        rows.append(VGroup(dot, txt).arrange(RIGHT, buff=0.20))
    return VGroup(*rows).arrange(DOWN, aligned_edge=LEFT, buff=buff)


def make_math_plane(
    x_range: Sequence[float] = (-0.5, 7.0, 1),
    y_range: Sequence[float] = (-0.5, 4.2, 1),
    x_length: float = 8.2,
    y_length: float = 4.7,
    palette: Palette = DEEP_NAVY,
    shift_vec: np.ndarray | None = None,
) -> NumberPlane:
    """Create a clean coordinate plane shifted left to clear a right-side info card."""
    plane = NumberPlane(
        x_range=list(x_range),
        y_range=list(y_range),
        x_length=x_length,
        y_length=y_length,
        axis_config={
            "include_tip": True,
            "stroke_color": palette.axis,
            "stroke_width": 2.2,
            "stroke_opacity": 0.78,
        },
        background_line_style={
            "stroke_color": palette.grid,
            "stroke_width": 1.0,
            "stroke_opacity": 0.24,
        },
    )
    plane.shift(LEFT * 1.45 + UP * 0.08 if shift_vec is None else shift_vec)
    plane.set_z_index(0)
    return plane


def clip_x_for_card(plane: NumberPlane, card: Mobject, margin: float = 0.28) -> float:
    """Return the maximum plane x-coordinate that stays strictly left of a right-side card."""
    scene_x_limit = float(card.get_left()[0]) - margin
    coords = plane.p2c(np.array([scene_x_limit, plane.get_origin()[1], 0.0]))
    return float(coords[0])


def _normalize(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v if n == 0.0 else v / n


def right_angle_marker(
    plane: NumberPlane,
    corner_xy: tuple[float, float],
    run_sign: int = 1,
    rise_sign: int = 1,
    size: float = 0.20,
    color: str = DEEP_NAVY.accent,
    stroke_width: float = 5.5,
) -> VMobject:
    """Draw a coordinate-accurate right-angle square strictly inside a slope triangle."""
    c = plane.c2p(*corner_xy)
    ux = _normalize(plane.c2p(1, 0) - plane.c2p(0, 0))
    uy = _normalize(plane.c2p(0, 1) - plane.c2p(0, 0))
    v_h = -ux * size * (1 if run_sign >= 0 else -1)
    v_v = uy * size * (1 if rise_sign >= 0 else -1)
    marker = VMobject(color=color, stroke_width=stroke_width)
    marker.set_points_as_corners([c + v_h, c + v_h + v_v, c + v_v])
    marker.set_z_index(20)
    return marker


def point_with_label(
    plane: NumberPlane,
    xy: tuple[float, float],
    label: str,
    color: str = DEEP_NAVY.text,
    direction: np.ndarray = UP,
    size: int = 22,
    font: str | None = None,
) -> VGroup:
    dot = Dot(plane.c2p(*xy), radius=0.068, color=color)
    txt = korean_text(label, size=size, color=color, weight=BOLD, font=font)
    txt.next_to(dot, direction, buff=0.09)
    g = VGroup(dot, txt)
    g.set_z_index(25)
    return g


def slope_triangle(
    plane: NumberPlane,
    start_xy: tuple[float, float],
    dx: float,
    dy: float,
    color: str = DEEP_NAVY.primary,
    palette: Palette = DEEP_NAVY,
    name: str | None = None,
    h_label: str | None = None,
    v_label: str | None = None,
    fill_opacity: float = 0.14,
    angle_size: float = 0.20,
    inward_v_threshold_x: float = 4.8,
    label_shift: np.ndarray = UP + LEFT,
    font: str | None = None,
) -> tuple[VGroup, VGroup]:
    """Build a slope triangle returning (shapes_group, labels_group) separately.

    Separating shapes from labels makes ghost-free stage transitions trivial:
    `self.play(FadeOut(labels), shapes.animate.set_opacity(0.25))`.
    """
    sx, sy = start_xy
    ex, ey = sx + dx, sy + dy
    corner = (ex, sy)

    p_start = plane.c2p(sx, sy)
    p_corner = plane.c2p(*corner)
    p_end = plane.c2p(ex, ey)

    fill = Polygon(p_start, p_corner, p_end, stroke_width=0, fill_color=color, fill_opacity=fill_opacity)
    h_seg = Line(p_start, p_corner, color=palette.run_color, stroke_width=6.5, stroke_opacity=0.95)
    v_seg = Line(p_corner, p_end, color=palette.rise_color, stroke_width=6.5, stroke_opacity=0.95)
    hyp = Line(p_start, p_end, color=color, stroke_width=4.5, stroke_opacity=0.90)
    ra = right_angle_marker(
        plane,
        corner,
        run_sign=1 if dx >= 0 else -1,
        rise_sign=1 if dy >= 0 else -1,
        size=angle_size,
        color=palette.accent,
    )
    shapes = VGroup(fill, h_seg, v_seg, hyp, ra)
    shapes.set_z_index(14)

    labels = VGroup()
    if name:
        n_box = label_box(name, color=color, size=22, fill=palette.bg, font=font)
        n_box.next_to(p_end, label_shift, buff=0.14)
        labels.add(n_box)
    if h_label:
        h_box = label_box(h_label, color=palette.run_color, size=21, fill=palette.bg, font=font)
        h_box.next_to(h_seg, DOWN if dy >= 0 else UP, buff=0.11)
        labels.add(h_box)
    if v_label:
        v_box = label_box(v_label, color=palette.rise_color, size=21, fill=palette.bg, font=font)
        v_dir = LEFT if ex >= inward_v_threshold_x else RIGHT
        v_box.next_to(v_seg, v_dir, buff=0.11)
        labels.add(v_box)
    labels.set_z_index(30)

    return shapes, labels


def safe_fadeout(scene: Scene, run_time: float = 0.6) -> None:
    """Cleanly fade out every mobject on screen regardless of VMobject/ImageMobject mix."""
    if scene.mobjects:
        scene.play(FadeOut(Group(*scene.mobjects)), run_time=run_time)
