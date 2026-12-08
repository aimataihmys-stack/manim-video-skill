# Rendering, Configuration, Stitching, and Audio Reference

## 1. Prerequisites & Environment Launcher

Run the bundled setup check:

```bash
bash scripts/setup.sh
```

> Note: Since Manim CE v0.19+, Manim renders video frames via **PyAV** internally; `ffmpeg` is still essential for scene stitching, audio/BGM muxing, GIF export, and contact-sheet visual QA (`scripts/qa_frames.py`).

### Portable Launcher (`scripts/run_manim.sh`)

Use the launcher instead of calling `manim` directly; it works whether or not Manim is installed globally:

```bash
bash scripts/run_manim.sh -ql script.py SceneName
bash scripts/run_manim.sh -qh script.py SceneName
bash scripts/run_manim.sh --python-exec check.py     # plain Python in the same Manim environment
bash scripts/run_manim.sh --which                    # show the runner that will be used
```

How the runner is chosen (the CLI mode and `--python-exec` always agree):

1. `MANIM_RUNNER=uvx` or `MANIM_VERSION` set → `uvx`.
2. A local Python that can `import manim` (the interpreter behind the `manim` command, then `python3`, then `python`) → `python -m manim`.
3. Otherwise → `uvx --python <3.12+> --from manim`.

| Variable | Effect |
|----------|--------|
| `MANIM_VERSION=0.22.1` | Pin the Manim CE version for the `uvx` runner (default: unpinned — whatever release `uvx` resolves, normally the newest it has cached or can download). Use it to reproduce a render or to test against another release. |
| `MANIM_UVX=/path/to/uvx` | Use this `uvx` binary (default search: `PATH`, `~/.local/bin`, `/Users/$USER/.local/bin`, `/home/$USER/.local/bin`, Homebrew). |
| `MANIM_PYTHON=3.12` | Interpreter path or version for `uvx --python` (default: `python3.12`, then `3.13`, `3.11`, else a uv-managed `3.12`). |
| `MANIM_RUNNER=local\|uvx` | Force one runner. |
| `MANIM_KIT_PATH=0` | Do not add `<skill>/lib` to `PYTHONPATH` (by default `from manim_kit import ...` works in launched scripts). |

Do not let `uvx` default to macOS system Python 3.9 (Manim CE v0.20+ requires Python 3.10+; `ModuleNotFoundError: importlib_metadata`). Calling `uvx` yourself: `uvx --python 3.12 --from manim manim -ql script.py SceneName`.

---

## 2. CLI Reference & Quality Presets

```bash
manim -ql script.py Scene1 Scene2          # draft (480p 15fps)
manim -qm script.py Scene1                 # medium (720p 30fps — verify Korean text sharpness)
manim -qh script.py Scene1                 # production (1080p 60fps)
manim -qk script.py Scene1                 # 4K (2160p 60fps)
manim -qm --format=png -s script.py Scene1 # single last-frame still
manim -ql -n 3,8 script.py Scene1          # render only animations #3 through #8 (fast debug!)
manim -ql --disable_caching script.py Scene1
```

| Flag | Resolution | FPS | Recommended Use |
|------|-----------|-----|-----------------|
| `-ql` | 854×480 | 15 | Draft layout & timing iteration |
| `-qm` | 1280×720 | 30 | Typography/Korean inspection & lightweight classroom sharing |
| `-qh` | 1920×1080 | 60 | Final production delivery |
| `-qk` | 3840×2160 | 60 | High-DPI projection / 4K export |

---

## 3. `manim.cfg` Project Configuration (Correct CE Section!)

In Manim CE v0.20.1–v0.22, the render/CLI options (`quality`, `background_color`, `media_dir`, `preview`, `tex_template`) live under **`[CLI]`**. `[renderer]` and `[tex]` sections do not exist (keys placed there are silently ignored!). The only other sections in v0.22.1's `default.cfg` are `[CLI_CTX]`, `[logger]`, `[video_encoder]` (with `[video_encoder.options]`), `[media]`, and `[jupyter]`.

```ini
[CLI]
quality = low_quality
preview = False
media_dir = ./media
background_color = #10131F
```

---

## 4. Sections (Incremental Rendering Inside One Scene)

Use `self.next_section()` to keep continuous visual state across beats while still allowing per-section video splits:

```python
class LongLesson(Scene):
    def construct(self):
        self.next_section("01_Hook")
        # ...
        self.next_section("02_UnitMove")
        # ...
        self.next_section("03_Summary")
        # ...
```

Render per-section clips:
```bash
manim -ql --save_sections script.py LongLesson
```

---

## 5. Aspect Ratios (16:9, 9:16 Vertical Shorts, 1:1 Square)

Changing `--resolution` alone does **not** adjust Manim's logical frame width/height. Set both in code (or `manim.cfg`):

```python
# 9:16 Vertical (YouTube Shorts / Reels)
config.pixel_width = 1080
config.pixel_height = 1920
config.frame_width = 9.0
config.frame_height = 16.0

# 1:1 Square
config.pixel_width = 1080
config.pixel_height = 1080
config.frame_width = 8.0
config.frame_height = 8.0
```

---

## 6. Visual QA Contact Sheets (Mandatory Before `-qh`)

Use the bundled QA tool to extract evenly spaced or exact-timestamp frames and build a single inspectable contact sheet:

```bash
python3 scripts/qa_frames.py media/videos/script/480p15/SceneName.mp4 --out qa_out --interval 3
# Or inspect exact timestamps (e.g. ending sequence):
python3 scripts/qa_frames.py final.mp4 --out qa_ending --timestamps 101,104,107,110,118
```

Inspect `qa_out/contact_sheet.jpg` to verify zero label overlap, no card-vs-line collisions, crisp Hangul rendering, and balanced margins.

---

## 7. Stitching, Audio Muxing, BGM, and GIF Export (`ffmpeg`)

### Stitch Multiple Scenes
Create `concat.txt` (all clips must share identical resolution, FPS, and codec):
```bash
cat > concat.txt << 'EOF'
file 'media/videos/script/1080p60/Scene1_Intro.mp4'
file 'media/videos/script/1080p60/Scene2_Core.mp4'
EOF

ffmpeg -y -f concat -safe 0 -i concat.txt -c copy final.mp4
```

### Mux Narration onto a Silent Manim Render
```bash
# Optional: concat per-scene narration clips first
cat > audio_concat.txt << 'EOF'
file 'audio/scene1.mp3'
file 'audio/scene2.mp3'
EOF
ffmpeg -y -f concat -safe 0 -i audio_concat.txt -c copy full_narration.mp3

# Mux audio onto silent video
ffmpeg -y -i final.mp4 -i full_narration.mp3 -c:v copy -c:a aac -b:a 192k -shortest final_narrated.mp4
```

### Add Background Music (Handles Both Silent & Narrated Videos!)
```bash
# Case A: final.mp4 has NO audio track yet (default Manim render)
ffmpeg -y -i final.mp4 -i music.mp3 \
  -filter_complex "[1:a]volume=0.15[bg]" \
  -map 0:v -map "[bg]" -c:v copy -c:a aac -b:a 192k -shortest final_with_music.mp4

# Case B: final_narrated.mp4 ALREADY has a narration audio track
ffmpeg -y -i final_narrated.mp4 -i music.mp3 \
  -filter_complex "[1:a]volume=0.15[bg];[0:a][bg]amix=inputs=2:duration=first[mix]" \
  -map 0:v -map "[mix]" -c:v copy -c:a aac -b:a 192k -shortest final_mixed.mp4
```

### High-Quality Palette GIF Export
```bash
ffmpeg -y -i scene.mp4 \
  -vf "fps=15,scale=720:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse" \
  output.gif
```

---

## 8. Narration Workflow Options

1. **Recommended (Zero Plugin Friction, Great Korean Neural Voices): `edge-tts` + `self.add_sound()`**
   Generate per-beat MP3s with `uvx edge-tts --voice ko-KR-SunHiNeural ...`, measure duration with `ffprobe`, and call `self.add_sound("audio/beat1.mp3")` inside the scene (see `references/korean-and-typography.md`).
2. **Optional Plugin: `manim-voiceover`**
   Works well for English/ElevenLabs/Azure pipelines (verify compatibility with your installed Manim CE version before adopting):
   <!-- snippet: skip="needs the optional manim-voiceover plugin, which this skill does not install; not executed against Manim CE 0.22.1" -->
   ```python
   from manim import *
   from manim_voiceover import VoiceoverScene
   from manim_voiceover.services.gtts import GTTSService

   class NarratedScene(VoiceoverScene):
       def construct(self):
           self.set_speech_service(GTTSService(lang="ko"))
           circle = Circle(color=BLUE)
           with self.voiceover(text="원을 하나 그려 보겠습니다.") as tracker:
               self.play(Create(circle), run_time=tracker.duration)
           with self.voiceover(text="이제 정사각형으로 바꿔 봅니다.") as tracker:
               self.play(ReplacementTransform(circle, Square(color=GREEN)), run_time=tracker.duration)
   ```
   *(If using `<bookmark mark="x"/>`, compute `tracker.time_until_bookmark("x")` **before** calling `self.wait_until_bookmark("x")`, not after!)*
