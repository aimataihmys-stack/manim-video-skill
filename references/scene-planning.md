# Scene Planning Reference

Write `plan.md` before coding a single line of Manim.

---

## 1. Narrative Arc Structures

### Discovery Arc (Concept Explainers)
1. **Hook** — Pose a surprising question or counterintuitive visual
2. **Intuition** — Build geometric / concrete understanding (`1배` base unit)
3. **Formalize** — Introduce notation or the equation only after it feels earned
4. **Aha Reveal** — Show why the rule holds universally
5. **Recap** — Clean 3-point summary card with long hold

### Misconception-Correction Arc (Classroom Math)
1. **Common Misconception** — Surface what students assume ("큰 삼각형이면 기울기도 크지 않을까?")
2. **Visual Test** — Construct both cases side-by-side or nested (`1배` inside `2배`/`3배`)
3. **Invariance Proof** — Shift starting point & test fractional step (`1/2배`)
4. **Definition Lock-In** — Bridge intuitive wording (`오르막 세기`) → formal term (`기울기`)

### Proof / Derivation Arc
1. **Claim & Visual Picture** — State what we want to prove geometrically
2. **Setup / Auxiliary Construction** — Draw key lines, angles, or coordinates
3. **Algebraic Mirror** — Animate `TransformMatchingTex` synchronized with visual highlights
4. **Q.E.D. Insight** — Show the geometric meaning of the final equation

### Problem-Solution / Comparison / Build-Up Arcs
- **Problem-Solution**: Broken naive approach → failure animation → key insight → working solution → improvement metric.
- **Comparison**: Shared setup → Method A → Method B → side-by-side contrast → verdict.
- **Build-Up (Systems)**: Component A → Component B → animated data flow (`ShowPassingFlash` / moving dot) → scale up → full architecture zoom-out.

---

## 2. Single-Scene (`next_section`) vs Multi-Scene Continuity

In Manim, separate `Scene` classes always start on a **blank canvas**.
- **Use ONE `Scene` class split by `self.next_section("01_Hook")`** when you want smooth **Carry-Forward** or **Transform Bridge** continuity (e.g., keeping the same coordinate plane and line across 6 teaching stages). Render with `--save_sections` if you want per-section clips.
- **Use MULTIPLE `Scene` classes + `ffmpeg` concat** when each section has a clean break (`FadeOut(Group(*self.mobjects))`) or very different camera types (`Scene` vs `MovingCameraScene` vs `ThreeDScene`).

---

## 3. Shared File-Top Constants

```python
from lib.manim_kit import DEEP_NAVY, pick_korean_font, pick_mono_font

PAL = DEEP_NAVY
KFONT = pick_korean_font()
MONO = pick_mono_font()

TITLE_SIZE = 44
HEADING_SIZE = 32
BODY_SIZE = 28
LABEL_SIZE = 22
FAST, NORMAL, SLOW = 0.7, 1.4, 2.2
```

---

## 4. Duration & Reading-Pace Estimation

| Content | Typical Duration | Notes |
|---------|------------------|-------|
| Opening hook / question | 6–10s | Clean motion, minimal text |
| Basic concept (`1배`) | 12–18s | Give `2.0s` pause after main reveal |
| Scaling / repetition beat | 15–22s | Preserve unit structure |
| Equation derivation step | 12–20s | `1.5s` morph + `1.5–2.0s` hold per step |
| "Aha moment" climax | 15–25s | Extra `2.5–3.0s` pause |
| Closing recap card | 12–20s | Hold final frame `4–10s` for classroom pause |

*Subcaptions:* Emit one `self.add_subcaption(...)` per narration sentence/beat rather than per tiny animation call to prevent flickering `.srt` subtitles.

---

## 5. `plan.md` Template

```markdown
# [영상 제목 / Video Title]

## 개요 (Overview)
- **주제 / 성취기준**: [핵심 개념]
- **대상 학습자**: [예: 중2 학생 / 학부생 / 일반 청중]
- **핵심 오개념 (Misconception)**: [학생이 흔히 틀리는 생각]
- **Aha Moment**: [시각적으로 깨닫게 할 단 하나의 핵심 통찰]
- **목표 길이 & 해상도**: [예: 120초, 16:9 1080p60 (초안 480p15)]
- **내러티브 아크**: [Discovery / Misconception-Correction / Proof / Comparison / Build-Up]

## 시각 언어 (Visual System)
- **팔레트**: Deep Navy (`#0F1422`) / Bright Whiteboard (`#F8FAFC`)
- **색상 의미 고정**:
  - 주 대상(직선/곡선): `#4CC9F0`
  - 가로 변화(run): `#F9A03F`
  - 세로 변화(rise): `#80ED99`
  - 강조/직각/핵심어: `#FFD166`
- **폰트**: 한글 `pick_korean_font()`, 수식 `MathTex`

## 장면 / 섹션 구성
### Section 1: [이름] (~15s)
- **목적**: [한 문장]
- **레이아웃**: [GRAPH_LEFT_CARD_RIGHT / FULL_CENTER / THREE_CARD_RECAP]
- **화면 요소**: [주요 Mobject, 위치, z_index]
- **애니메이션 시퀀스**:
  1. [동작] (~Ns) + wait(Ns)
- **자막 / 내레이션 비트**:
  - "[자연스러운 어절 단위 1~2줄 자막]"
- **QA 체크포인트**: [예: 오른쪽 카드와 직선 겹침 여부, 라벨 정리 여부]
```
