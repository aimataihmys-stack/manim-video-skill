"""Placeholder objects for the fragment-style examples in the skill docs.

Reference snippets are written the way they are pasted into a ``construct()`` body, so
they use names they do not define (``self``, ``axes``, ``circle``, ``KFONT`` ...).
``tests/doc_snippets.py`` injects a value from this registry for every such name a block
references, then executes the block for real. A name that is missing here fails the block,
so a new placeholder in the docs must be added to ``FIXTURES`` deliberately.

Each factory receives the per-block ``Context`` so placeholders that belong together
(``graph`` is plotted on ``axes``) stay consistent within one block.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Axes,
    Circle,
    Dot,
    Line,
    MathTex,
    NumberPlane,
    Polygon,
    Rectangle,
    RegularPolygon,
    RoundedRectangle,
    Square,
    Text,
    Triangle,
    ValueTracker,
    VGroup,
)

import manim_kit as kit


class Context:
    """Lazily builds and caches the placeholders one block asks for."""

    def __init__(self, make_scene: Callable[[], Any]):
        self._make_scene = make_scene
        self._cache: Dict[str, Any] = {}

    def get(self, name: str) -> Any:
        if name not in self._cache:
            if name == "self":
                scene = self._make_scene()
                scene.setup()
                self._cache[name] = scene
            else:
                self._cache[name] = FIXTURES[name](self)
        return self._cache[name]


def _text(s: str, size: int = 28) -> Text:
    return Text(s, font=kit.pick_korean_font(), font_size=size)


def _caption(s: str) -> VGroup:
    return kit.caption_card(s)


FIXTURES: Dict[str, Callable[[Context], Any]] = {
    # The scene a fragment is pasted into (dry: animations run, no frames are encoded).
    "self": lambda ctx: None,  # built by Context.get
    # Fonts and style constants a real project defines once at the top of the file.
    "KFONT": lambda ctx: kit.pick_korean_font(),
    "MONO": lambda ctx: kit.pick_mono_font(),
    "BG": lambda ctx: "#10131F",
    "PRIMARY": lambda ctx: "#58C4DD",
    "SECONDARY": lambda ctx: "#83C167",
    "ACCENT": lambda ctx: "#FFD166",
    "HIGHLIGHT": lambda ctx: "#FF6B6B",
    "DIM": lambda ctx: "#64748B",
    "TEXT": lambda ctx: "#F3F6FA",
    # Generic shapes.
    "circle": lambda ctx: Circle(),
    "square": lambda ctx: Square(),
    "rect": lambda ctx: Rectangle(width=3, height=1.5),
    "triangle": lambda ctx: Triangle(),
    "dot": lambda ctx: Dot(),
    "arrow": lambda ctx: Arrow(LEFT, RIGHT),
    "gear": lambda ctx: RegularPolygon(n=8),
    "mob": lambda ctx: Square(),
    "mobject": lambda ctx: Square(),
    "curve": lambda ctx: Arc(radius=2, angle=np.pi),
    "edge": lambda ctx: Line(LEFT, RIGHT),
    "node_a": lambda ctx: Dot(LEFT * 2),
    "node_b": lambda ctx: Dot(RIGHT * 2),
    "moving_target": lambda ctx: Dot(RIGHT),
    "source": lambda ctx: Square().shift(LEFT * 3),
    "target": lambda ctx: Circle().shift(RIGHT * 3 + DOWN),
    "a": lambda ctx: Square().shift(LEFT * 2),
    "b": lambda ctx: Circle(),
    "c": lambda ctx: Triangle().shift(RIGHT * 2),
    "unit_tri_1": lambda ctx: Polygon(ORIGIN, RIGHT * 2, RIGHT * 2 + UP),
    "unit_tri_2": lambda ctx: Polygon(RIGHT * 2 + UP, RIGHT * 4 + UP, RIGHT * 4 + UP * 2),
    # Points.
    "point": lambda ctx: np.array([1.0, 1.0, 0.0]),
    "point_a": lambda ctx: np.array([-2.0, 0.0, 0.0]),
    "point_b": lambda ctx: np.array([2.0, 0.0, 0.0]),
    # Groups.
    "group": lambda ctx: VGroup(Circle(), Square()),
    "group1": lambda ctx: VGroup(Circle(), Square()).arrange(RIGHT),
    "group2": lambda ctx: VGroup(Triangle(), Square()).arrange(RIGHT),
    "items": lambda ctx: VGroup(*[_text(f"항목 {i}") for i in (1, 2, 3)]).arrange(DOWN),
    "new_stage": lambda ctx: VGroup(Circle(), _text("다음 단계")),
    "old_shapes": lambda ctx: VGroup(Square(), Circle()),
    "old_labels": lambda ctx: VGroup(kit.label_box("가로 2"), kit.label_box("세로 1")),
    # Text and captions.
    "label": lambda ctx: _text("라벨", 24),
    "title": lambda ctx: _text("제목", 44),
    "subtitle": lambda ctx: _text("부제목", 30),
    "word1": lambda ctx: Text("slope", font=kit.pick_mono_font()),
    "word2": lambda ctx: Text("poles", font=kit.pick_mono_font()),
    "important_text": lambda ctx: _text("중요한 내용"),
    "key_word": lambda ctx: _text("기울기"),
    "badge": lambda ctx: VGroup(RoundedRectangle(width=2, height=0.8, corner_radius=0.2), _text("핵심", 24)),
    "caption": lambda ctx: _text("화면 폭보다 길 수도 있는 아주 긴 한국어 자막 문장을 안전하게 줄여서 보여 주는 예시입니다. " * 2),
    "cap1": lambda ctx: _caption("첫 번째 자막입니다."),
    "cap2": lambda ctx: _caption("두 번째 자막입니다."),
    "old_cap": lambda ctx: _caption("이전 자막입니다."),
    "new_cap": lambda ctx: _caption("새 자막입니다."),
    # Math.
    "eq": lambda ctx: MathTex(r"a^2", r"+", r"b^2", r"=", r"c^2"),
    "equation": lambda ctx: MathTex(r"a^2 + b^2 = c^2"),
    "wrong_eq": lambda ctx: MathTex(r"1 + 1 = 3"),
    # Coordinate systems (``graph`` is plotted on the same ``axes`` the block sees).
    "axes": lambda ctx: Axes(x_range=[-1, 7, 1], y_range=[-4, 5, 1], x_length=8.0, y_length=5.0),
    "graph": lambda ctx: ctx.get("axes").plot(lambda x: 0.4 * x**2, x_range=[0, 3.5]),
    "number_plane": lambda ctx: NumberPlane(),
    "x_tracker": lambda ctx: ValueTracker(1.0),
}


def write_asset_files(workdir: Path) -> None:
    """Tiny stand-ins for the external files some examples load by name."""
    from PIL import Image

    for name, color in (("sketch.png", (88, 196, 221)), ("diagram.png", (131, 193, 103)), ("photo.png", (255, 209, 102))):
        Image.new("RGB", (64, 48), color).save(workdir / name)
    (workdir / "logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="40" fill="#58C4DD"/></svg>',
        encoding="utf-8",
    )
    (workdir / "example.py").write_text("def slope(dx, dy):\n    return dy / dx\n", encoding="utf-8")
    (workdir / "audio").mkdir(exist_ok=True)
    (workdir / "audio" / "beat1.srt").write_text(
        "1\n00:00:00,100 --> 00:00:02,900\n직선 위 어느 두 점을 잡아도 기울기는 같습니다.\n", encoding="utf-8"
    )
