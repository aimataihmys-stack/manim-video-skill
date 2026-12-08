"""Narration sync smoke scene: one audio clip + its SRT subtitles on the Manim timeline.

Exercises:
- add_narration(): scene.add_sound(...) for the clip and one scene.add_subcaption(...) per SRT cue
- pacing a beat from the narration length it returns (animation + wait >= narration)

The audio and subtitles normally come from a TTS tool (see references/rendering.md, section 8):

    edge-tts --voice ko-KR-SunHiNeural --text "..." --write-media beat1.mp3 --write-subtitles beat1.srt

Point the scene at them with environment variables, or run it as is (built-in subtitles, no audio):

    NARRATION_AUDIO=beat1.mp3 NARRATION_SRT=beat1.srt \
        bash scripts/run_manim.sh -ql examples/smoke_narration_sync.py NarrationSyncSmokeScene

`python3 tests/verify_skill.py --render` runs it with a synthetic ffmpeg tone and checks that the
rendered MP4 has an audio stream and that the .srt next to it carries the cues at the right times.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from manim import BOLD, DOWN, UP, Create, FadeIn, Scene

# scripts/run_manim.sh already puts <skill>/lib on PYTHONPATH; this keeps the example
# runnable with a plain `manim` command from any working directory as well.
KIT_DIR = Path(__file__).resolve().parent.parent / "lib"
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))

from manim_kit import (  # noqa: E402
    DEEP_NAVY,
    add_narration,
    caption_card,
    check_layout,
    korean_text,
    make_math_plane,
    pick_korean_font,
    read_srt,
    safe_fadeout,
)

BUILT_IN_SRT = """\
1
00:00:00,200 --> 00:00:01,700
직선 위의 두 점을 잡습니다.

2
00:00:01,900 --> 00:00:03,400
기울기는 어디서나 같습니다.
"""


class NarrationSyncSmokeScene(Scene):
    def construct(self):
        pal = DEEP_NAVY
        kfont = pick_korean_font()
        self.camera.background_color = pal.bg

        audio = os.environ.get("NARRATION_AUDIO") or None
        cues = read_srt(os.environ.get("NARRATION_SRT") or BUILT_IN_SRT)
        assert cues, "the narration has no subtitle cues"

        title = korean_text("나레이션과 자막 맞추기", size=40, color=pal.text, weight=BOLD, font=kfont).to_edge(UP, buff=0.4)
        plane = make_math_plane(x_range=(-0.4, 6.8, 1), y_range=(-0.4, 3.8, 1), x_length=7.9, y_length=4.5, palette=pal)
        plane.move_to(DOWN * 0.35)
        line = plane.plot(lambda x: 0.5 * x, x_range=[0, 6.3], color=pal.primary, stroke_width=6)
        caption = caption_card(cues[0].text, palette=pal, font=kfont)
        check_layout([title, caption], no_overlap=[title, caption], raise_on_issue=True)

        self.play(FadeIn(title, shift=DOWN * 0.14), FadeIn(plane), run_time=0.8)

        # The narration starts here: audio and subtitles are anchored to the current scene time.
        beat_start = self.time
        narration_length = add_narration(self, audio=audio, srt=cues)
        self.play(Create(line), FadeIn(caption), run_time=1.2)
        # Hold until the narration has finished, plus a short breathing pad.
        self.wait(max(0.0, narration_length - (self.time - beat_start)) + 0.4)

        safe_fadeout(self, run_time=0.5)
        print(f"NARRATION_SCENE_OK cues={len(cues)} narration={narration_length:.2f}s audio={'yes' if audio else 'no'}")
