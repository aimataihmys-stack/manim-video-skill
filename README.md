# Manim Video Skill (`manim-video-skill` v2.0)

**Manim Community Edition (v0.20–v0.22+)** 기반의 3Blue1Brown 스타일 수학·알고리즘·논문·개념 설명 영상 제작 에이전트 스킬입니다.  
Claude Code, Codex, Antigravity, Hermes 등 스킬 표준(`SKILL.md`)을 지원하는 AI 코딩 에이전트 어디서나 독립적으로 사용할 수 있습니다.

> Standalone, cross-agent Manim CE v0.20–v0.22+ video production skill with empirically verified APIs, Korean/CJK typography & `XeLaTeX + kotex` recipes, reusable math-education helpers, and automated `ffmpeg` contact-sheet visual QA.

---

## 왜 v2.0으로 새로 만들었는가 (로컬 리서치 및 실증 검증 배경)

이 저장소는 기존 오픈소스 Hermes Agent의 `manim-video` 스킬(MIT 라이선스, `SHL0MS, Hermes Agent`)과 실제 중등 수학 개념 영상 제작(`slope_constant`, `slope_ratio_v2`)에서 얻은 로컬 개선본을 전수 감사한 뒤, 로컬 **Manim CE v0.22.1** 환경에서 직접 실행·검증하여 전면 고도화한 독립 v2.0 배포본입니다.

### 실증 검증으로 바로잡은 주요 결함 (11건+)
1. **ManimGL 문법 혼입 제거**: `MathTex(..., t2c=...)`, `TransformMatchingTex(..., matched_keys=...)` → Manim CE 정식 `tex_to_color_map`, `{{...}}` 이중 중괄호 분리, `transform_mismatches`로 수정
2. **단일 문자열 `MathTex` 채색·변환 오류 수정**: 분리 없는 `MathTex`에 `set_color_by_tex` / `TransformMatchingTex` 호출 시 전체 수식이 칠해지거나 매칭 실패하던 예제 전수 수정
3. **v0.19–v0.22 실행 크래시 스니펫 수정**:
   - `DecimalNumber(..., font="Menlo")` (`TypeError`) 및 `counter.animate.set_value(1000)`(카운팅 대신 글자 변형) → `ChangeDecimalToValue`
   - `Sector(outer_radius=2)` → `Sector(radius=2)`
   - `Code("example.py", font_size=20)` → `Code(code_file=..., paragraph_config={"font_size": 20})`
   - `always_redraw(Brace, square, UP)` → `always_redraw(lambda: Brace(square, UP))`
   - `not_quite_there(0.7)` → `not_quite_there(smooth, 0.7)` / `not_quite_there(proportion=0.7)`
   - `turn_animation_into_updater(Rotating(gear, rate=PI/4))` → `Rotating(gear, angle=TAU, run_time=8)` + `cycle=True`
   - `Graph(..., layout="tree", root=...)` → `layout_config={"root_vertex": ...}`
   - `manim.cfg`의 존재하지 않는 `[renderer]`/`[tex]` 섹션 → `[CLI]` 단일 섹션
4. **`VGroup` vs `Group` 오진 정정**: `Text`는 `VMobject`이므로 `VGroup`에서 정상 동작하며, 실제 예외는 `ImageMobject` 등 비-벡터 객체임과 `Group`에 `Create`/`Write`를 걸 때 발생하는 `pointwise_become_partial` 오류 원인을 정확히 기술
5. **한글/CJK 파괴 규칙 전면 개편**:
   - 영문 전용 `Menlo` 고정 규칙 폐기 → `manimpango.list_fonts()` 기반 자동 폰트 탐색(`Pretendard` → `Apple SD Gothic Neo` → `Noto Sans CJK KR` → `NanumGothic` → `Malgun Gothic`)
   - 한글 `Write()` 자모 분리 방지(`FadeIn` 권장)
   - `pdflatex`에서 한글 크래시를 일으키는 숨은 `Tex` 객체(`Brace.get_text`, `BulletedList`, `BarChart(bar_names=...)`, `Axes.get_x_axis_label(str)`) 대응법과 `XeLaTeX + kotex` 템플릿 추가
6. **실전 수학 영상 QA 자동화 추가**:
   - 고스트 라벨 박스 금지, 좌표기하 직각 표시 헬퍼, 단위 삼각형(1배→2배/3배) 구조 보존 패턴
   - `scripts/qa_frames.py`: `ffmpeg` 타임스탬프 프레임 추출 및 라벨링된 연락시트(`contact_sheet.jpg`) 자동 생성
   - `scripts/run_manim.sh`: 전역 `manim` 미설치 환경에서 `uvx --python 3.12 --from manim manim` 자동 폴백

---

## 저장소 구성

```text
manim-video-skill/
├── SKILL.md                          # 범용 에이전트 스킬 정본 (v2.0.0)
├── README.md                         # 개요, 설치 및 검증 가이드
├── LICENSE                           # MIT License (원작자 표기 포함)
├── scripts/
│   ├── setup.sh                      # Python/Manim/uvx/LaTeX/kotex/ffmpeg/한글폰트 환경 점검
│   ├── run_manim.sh                  # PATH manim → uvx --python 3.12 자동 실행 래퍼
│   └── qa_frames.py                  # ffmpeg 프레임 추출 + 연락시트(contact_sheet.jpg) 생성기
├── lib/
│   └── manim_kit.py                  # 한국어·수학 교육용 재사용 Manim 컴포넌트 키트
├── examples/
│   └── smoke_korean_math.py          # Manim CE v0.22.1 실증 검증용 한국어 수학 데모 씬
├── tests/
│   └── verify_skill.py               # 정적 무결성 + 선택적(--render) 실렌더 검증 스크립트
└── references/                       # 전수 감사·수정된 14종 + 신규 2종 = 총 16종 레퍼런스
    ├── korean-and-typography.md      # [NEW] 한글/CJK 폰트, XeLaTeX+kotex, 숨은 Tex 함정, edge-tts
    ├── math-education.md             # [NEW] 중·고등 수학 개념 영상 패턴, 단위 구조, 직각 표시, 9:16
    ├── animations.md
    ├── animation-design-thinking.md
    ├── camera-and-3d.md
    ├── decorations.md
    ├── equations.md
    ├── graphs-and-data.md
    ├── mobjects.md
    ├── paper-explainer.md
    ├── production-quality.md
    ├── rendering.md
    ├── scene-planning.md
    ├── troubleshooting.md
    ├── updaters-and-trackers.md
    └── visual-design.md
```

---

## 설치 방법 (에이전트별)

원하는 에이전트의 스킬 폴더에 이 저장소를 클론하거나 복사하면 바로 인식됩니다.

```bash
# Claude Code
git clone https://github.com/aimataihmys-stack/manim-video-skill.git ~/.claude/skills/manim-video

# Codex / 범용 .agents 표준
git clone https://github.com/aimataihmys-stack/manim-video-skill.git ~/.agents/skills/manim-video

# Hermes Agent
git clone https://github.com/aimataihmys-stack/manim-video-skill.git ~/.hermes/skills/creative/manim-video
```

---

## 빠른 시작 및 검증

```bash
# 1. 환경 점검 (Python, Manim/uvx, LaTeX/kotex, ffmpeg, 한글 폰트)
bash scripts/setup.sh

# 2. 스킬 패키지 정적 검증 (프론트매터, 링크, 파손 API 패턴 0건, Python AST)
python3 tests/verify_skill.py

# 3. 실증 스모크 렌더 + ffmpeg 연락시트 QA 검증 (Manim CE 실행)
python3 tests/verify_skill.py --render

# 4. 직접 예제 렌더 및 연락시트 생성
bash scripts/run_manim.sh -ql examples/smoke_korean_math.py KoreanSlopeSmokeScene
python3 scripts/qa_frames.py media/videos/smoke_korean_math/480p15/KoreanSlopeSmokeScene.mp4 --out qa_out --interval 2
```

---

## 라이선스 및 출처

- **License**: [MIT](LICENSE)
- **Upstream Attribution**: Original `manim-video` skill concept and baseline structure derived from [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) (MIT License, Copyright (c) 2025 Nous Research; authored by SHL0MS and Hermes Agent contributors).
- **v2.0 Enhancements**: Manim CE v0.20–v0.22+ empirical API audit & fixes, Korean/CJK typography and `XeLaTeX + kotex` pipeline, math-education helpers (`lib/manim_kit.py`), `ffmpeg` contact-sheet visual QA (`scripts/qa_frames.py`), and automated self-verification (`tests/verify_skill.py`).
