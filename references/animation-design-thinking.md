# Animation Design Thinking

Decide **what** to animate and **how** to pace it before writing any Manim code.

---

## 1. Should I Animate This?

Motion adds cognitive load. Bad animation is worse than a crisp static diagram.

- **Animate when**: a process unfolds over time (derivation, algorithm step, unit repetition), spatial geometry transforms (rotation, shear, zoom), parts assemble into a whole, or you compare before/after states.
- **Keep static (or minimal fade) when**: the viewer must study a dense table or reference chart carefully, or motion would distract from reading spatial labels.

**Rule of thumb:** If you explain it as *"first X, then Y, therefore Z"* → animate it. If you explain it by pointing across one fixed picture → show it calmly and spotlight one region at a time.

---

## 2. Three-Step Concept Decomposition

### Step 1: Write Narration / Caption Beats First
Every sentence defines order, duration, and what must appear on screen at that instant. If narration says *"세로가 2배 커진다"*, the vertical green segment must animate at that exact beat.

### Step 2: Map Sentences to Visual Beats
```text
"기본 한 번: 가로로 2만큼 가면, 세로로 1만큼 올라갑니다."
  -> [BEAT 1: horizontal orange run draws (1.0s), then vertical green rise draws (0.9s)]
"같은 움직임을 세 번 붙이면 어떨까요?"
  -> [BEAT 2: TransformFromCopy unit_1 -> unit_2 -> unit_3 with endpoint dots]
"크게 한 번에 잡아도, 1배 3개가 모인 것과 같습니다."
  -> [BEAT 3: keep unlabeled 1x units dimmed inside the glowing 3x highlight triangle]
```

### Step 3: Pick the Right Manim Tool per Beat

| Visual Need | Recommended Manim Approach |
|-------------|----------------------------|
| Korean headline / caption / card | `FadeIn(..., shift=...)`, `GrowFromCenter`; swap sentences with `FadeTransform` (avoid `Write`, and `ReplacementTransform` between different Korean sentences) |
| Geometric line / curve / polygon | `Create`, `GrowArrow`, `DrawBorderThenFill` |
| Formula entry & algebraic step | `Write(MathTex)`, `TransformMatchingTex` (terms split into separate arguments or `{{...}}` groups) |
| Dissimilar shape swap | `FadeTransform` (cleaner than morphing blobs with `Transform`) |
| Repeat/copy geometric unit | `TransformFromCopy` |
| Spotlight existing element | `Indicate`, `Circumscribe`, `Flash`, `ShowPassingFlash` |
| Continuous dependency | `mobject.always` (v0.20+), `add_updater`, `ValueTracker`, `always_redraw(lambda: ...)` |
| Stage cleanup | `FadeOut(old_labels)` completely; dim unlabeled shapes only (`0.18–0.30`) |

---

## 3. Pacing & Korean Reading-Speed Calibration

The #1 error in programmatic math videos is moving too fast.

### Minimum On-Screen Timing

| Content Type | Animation `run_time` | Minimum `self.wait()` After |
|--------------|---------------------|----------------------------|
| Korean caption (15–25자) | `0.6–0.9s` | `2.2–3.0s` |
| Korean caption (26–40자) | `0.8–1.0s` | `3.5–5.0s` |
| New equation reveal | `1.5–2.0s` | `2.0s` |
| Algebraic transform step | `1.4–1.6s` | `1.5–2.0s` |
| "Aha moment" visual proof | `2.0–2.5s` | `3.0–4.0s` |
| Classroom closing recap | `1.0–1.5s` | `5.0–10.0s` (pause-friendly) |
| Stage cleanup (`FadeOut`) | `0.5–0.8s` | `0.3s` |

*Korean narration speech rate:* roughly **4–5 syllables/second**. If you generate TTS audio (`edge-tts`), always match `run_time + self.wait()` to `ffprobe_duration + 0.4s` breathing pad.

### "See Slightly Before Hear" Principle
Start drawing the key shape `0.2–0.4s` before the narration names it so the viewer's eyes are already anchored on the target object.

---

## 4. Equation Decomposition ("Dim and Reveal")

Instead of writing a scary formula blind from left to right:
1. Isolate terms with `{{...}}` — each `{{` after a space (`MathTex(r"{{y}} = {{m}} {{x}} + {{b}}")`) — or pass them as separate arguments.
2. Reveal the full destination dimly at `opacity=0.20`.
3. Brighten each term to `1.0` in **conceptual order** (meaning first, symbol second), pairing it with a brief label or geometric highlight, then settle previous terms to `0.55` before brightening the completed formula.

---

## 5. Architecture & Pipeline Diagrams

- **Box granularity cap**: 4–6 labeled boxes beat 12 abbreviated boxes. Merge adjacent single-purpose boxes.
- **Progressive build**: Box 1 → explain → `GrowArrow` → Box 2 → explain → animate data flow with `ShowPassingFlash` or `MoveAlongPath(dot, arrow)`.
- **Zoom-and-return**: Show full overview → `MovingCameraScene` zoom into one subsystem → expand internals → `Restore(self.camera.frame)` back to overview.

---

## 6. Six Design Mistakes to Catch Early

1. Animating 3+ unrelated concepts simultaneously (split into crisp beats).
2. Leaving ghost text/label boxes at `opacity=0.1` instead of `FadeOut`.
3. Showing a formula before the geometric picture that makes it obvious.
4. Replacing unit shapes (`1배`) with only a giant scaled shape instead of showing how units compose the whole.
5. Monotonous timing (every play `1.5s`, every wait `1.0s`).
6. Ignoring target audience vocabulary (middle-school intuitive terms vs university notation).
