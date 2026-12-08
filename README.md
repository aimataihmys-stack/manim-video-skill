# Manim Video Skill (`manim-video-skill` v2.1)

**Manim Community Edition (v0.20.1–v0.22, v0.22.1에서 검증)** 기반의 3Blue1Brown 스타일 수학·알고리즘·논문·개념 설명 영상 제작 에이전트 스킬입니다.  
Claude Code, Codex, Antigravity, Hermes 등 스킬 표준(`SKILL.md`)을 지원하는 AI 코딩 에이전트 어디서나 독립적으로 사용할 수 있습니다.

> Standalone, cross-agent Manim CE video production skill: every documented example is executed against Manim CE v0.22.1, with MathTex splitting rules for v0.20.1+, Korean/CJK typography & `XeLaTeX + kotex` recipes, reusable math-education helpers, LaTeX error diagnosis, in-scene layout checks, and automated `ffmpeg` contact-sheet visual QA.

**지원 환경:** macOS와 Linux(실제 실행은 macOS에서만 했습니다). 실행 스크립트가 POSIX 셸이라 Windows 네이티브는 지원하지 않습니다. Windows에서는 WSL2 안에서 쓰세요(검증하지 않았습니다). Git Bash는 지원하지 않습니다.

---

## v2.1에서 달라진 것

v2.0 문서의 수식 예제 일부가 Manim CE 0.20 이후의 `MathTex`에서 **오류 없이 조용히 틀리게 동작**했습니다. v2.1은 이를 고치고, 같은 종류의 문제가 다시 들어오지 못하게 문서 예제를 실제로 실행해 검사합니다. 자세한 내역은 `CHANGELOG.md`에 있습니다.

1. **수식 분할 규칙 정정** — `{{...}}`는 문자열 맨 앞이나 공백 바로 뒤에서만 조각을 엽니다. `{{m}}{{c^2}}`, `({{C}}`, `\frac{{{b}}}{{{a}}}`는 나뉘지 않고, `substrings_to_isolate`/`tex_to_color_map`은 색칠만 될 뿐 조각을 늘리지 않으며, `set_color_by_tex`는 완전 일치만 봅니다. 문서·예제를 모두 이 규칙에 맞게 고쳤고, 버전별 차이(0.19.2 / 0.20.0 / 0.20.1 / 0.21.0 / 0.22.1 실측)를 `references/equations.md`에 표로 적었습니다.
2. **문서 예제 실행 검사** — `SKILL.md`, `README.md`, `references/*.md`의 모든 ```` ```python ```` 블록을 Manim에서 실제로 실행합니다(영상 인코딩 없이 객체 생성·LaTeX 컴파일·애니메이션 시작/종료까지). 조용한 수식 오작동(안 나뉜 `{{`, 일치하지 않는 색칠 키, 맞는 조각이 없는 `TransformMatchingTex`)도 오류로 잡습니다.
3. **한글 LaTeX** — `use_korean_tex()`가 `xelatex`·`kotex`·`xetexko` 설치를 확인하고, 한글 글꼴을 Pango `Text`와 같은 글꼴로 맞춘 템플릿을 적용합니다. `ko_mathtex(...)`는 수식 안의 한글을 `\text{...}`로 감싸고, 그래도 글리프가 나오지 않으면 예외를 냅니다(수식 모드의 맨 한글은 오류 없이 사라집니다).
4. **LaTeX 오류 진단** — `scripts/tex_doctor.py`가 Manim이 남긴 `.log`에서 실제 오류 줄을 뽑고 원인과 고치는 법을 알려 줍니다. 실행기로 돌린 렌더가 LaTeX 때문에 실패하면 이 요약이 자동으로 stderr에 붙습니다.
5. **장면 안 레이아웃 검사** — `check_layout([...])`가 화면 밖·가장자리 여백 침범, 지정한 라벨·카드끼리의 겹침, 아무것도 그려지지 않은 글자(수식 모드에서 사라진 한글, 글꼴에 없는 글자 상자)를 렌더 전에 알려 줍니다.
6. **나레이션·자막** — `add_narration(self, audio=..., srt=...)`이 음성 클립과 SRT 자막을 장면 시간에 맞춰 넣습니다. `edge-tts`로 MP3와 SRT를 만드는 절차는 `references/rendering.md` 8절에 있습니다.
7. **도우미 키트 정리** — 글꼴 목록 캐시, 팔레트 일원화(`set_default_palette`, `caption_text`), 수식 도우미(`split_mathtex`, `color_mathtex`, `tex_match_report`), 음수 방향 기울기 삼각형 라벨 수정. 모듈 이름은 `manim_kit`이며 실행기가 경로를 잡아 줍니다.
8. **실행기** — `MANIM_VERSION`(버전 고정), `MANIM_UVX`, `MANIM_PYTHON`, `MANIM_RUNNER`, `MANIM_WITH`(추가 패키지), `--which`. CLI 실행과 `--python-exec`가 항상 같은 Manim을 씁니다. `setup.sh`는 0.20.1보다 오래된 버전과 시험판을 경고합니다.

---

## 저장소 구성

```text
manim-video-skill/
├── SKILL.md                          # 에이전트 스킬 정본 (핵심 규칙만; 세부는 references/)
├── README.md                         # 개요, 설치, 검증 방법
├── CHANGELOG.md                      # 버전별 변경 내역
├── LICENSE                           # MIT License (원작자 표기 포함)
├── scripts/
│   ├── setup.sh                      # Manim(실행기 경유)/LaTeX/kotex/dvisvgm/ffmpeg/한글 글꼴 점검, 버전 경고
│   ├── run_manim.sh                  # 로컬 Manim 또는 uvx 실행기, 버전 고정, 키트 경로, LaTeX 실패 진단
│   ├── qa_frames.py                  # ffmpeg 프레임 추출 + 연락시트(contact_sheet.jpg)
│   └── tex_doctor.py                 # LaTeX 컴파일 실패 로그 진단
├── lib/
│   └── manim_kit.py                  # 한국어·수학 교육용 도우미 키트 (모듈 이름: manim_kit)
├── examples/
│   ├── smoke_korean_math.py          # 한국어 기울기 수업 장면
│   ├── smoke_korean_tex.py           # LaTeX 안의 한글(XeLaTeX + kotex) 장면
│   └── smoke_narration_sync.py       # 나레이션 클립 + SRT 자막 맞추기 장면
├── tests/
│   ├── verify_skill.py               # 검증 진입점: 정적 검사(기본) → --snippets → --render
│   ├── doc_snippets.py               # 문서 코드 블록 추출·정적 검사·실행기
│   ├── snippet_fixtures.py           # 문서 조각이 쓰는 자리표시 이름(self, axes, circle ...) 등록부
│   ├── test_static.py                # Manim 없이 도는 단위 시험
│   ├── test_kit.py                   # Manim에서 도는 단위 시험(키트, 수식 분할 규칙, 한글 TeX, 진단, 레이아웃)
│   ├── probe_mathtex_versions.py     # Manim 버전별 MathTex 동작 탐침
│   └── fixtures/tex_logs/            # 실제 LaTeX 오류 로그 발췌
└── references/                       # 주제별 레퍼런스 16종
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

### 내 프로젝트에서 도우미 키트 쓰기

키트는 파일 하나(`lib/manim_kit.py`)이고 모듈 이름은 `manim_kit`입니다. 아래 중 하나를 고르세요(`SKILL_DIR`은 스킬을 설치한 폴더).

```bash
# 1) 실행기로 렌더 — 실행기가 $SKILL_DIR/lib 을 PYTHONPATH 에 넣어 줍니다
bash "$SKILL_DIR/scripts/run_manim.sh" -ql script.py SceneName

# 2) 프로젝트를 혼자서도 돌아가게 — 파일을 복사
cp "$SKILL_DIR/lib/manim_kit.py" .

# 3) manim 을 직접 실행할 때
PYTHONPATH="$SKILL_DIR/lib" manim -ql script.py SceneName
```

```python
from manim_kit import caption_card, check_layout, korean_text, use_korean_tex
```

`from lib.manim_kit import ...`는 예전 스크립트를 위해 계속 동작하지만, `lib`라는 이름이 프로젝트의 다른 패키지와 겹치기 쉬워 새 코드에는 권하지 않습니다.

---

## 빠른 시작 및 검증

```bash
# 1. 환경 점검 (Python, Manim/uvx와 버전, LaTeX/kotex, ffmpeg, 한글 글꼴)
bash scripts/setup.sh

# 2. 기본 검증: 정적 검사만 (Manim을 시작하지 않음, 수 초)
python3 tests/verify_skill.py

# 3. 실행 검증: 정적 검사 + 키트 단위 시험 + 문서 예제 전체 실행 (Manim 필요, 2분 안팎)
python3 tests/verify_skill.py --snippets

# 4. 렌더까지: 위 전부 + 예제 장면 3개 렌더 + ffmpeg 연락시트 QA
python3 tests/verify_skill.py --render

# 5. 예제를 직접 렌더하고 연락시트 만들기
bash scripts/run_manim.sh -ql examples/smoke_korean_math.py KoreanSlopeSmokeScene
python3 scripts/qa_frames.py media/videos/smoke_korean_math/480p15/KoreanSlopeSmokeScene.mp4 --out qa_out --interval 2
```

### 검증이 확인하는 것

| 단계 | 내용 |
|------|------|
| 정적 (인자 없음, `--static`) | 프론트매터와 버전 일치(`SKILL.md`·키트·`CHANGELOG.md`), 문서가 가리키는 경로, 레퍼런스 목록 일치, 금지된 고장 API 패턴(코드 블록은 주석만 빼고 전부 검사), 모든 `python`/`bash` 블록 문법, LaTeX 문자열 검사(raw 아님, 안 열리는 `{{`), `tests/test_static.py`(검증기, `tex_doctor`, 실행기, `qa_frames.py`) |
| 실행 (`--snippets`) | `tests/test_kit.py`(키트·수식 분할 규칙·한글 TeX·`tex_doctor`·레이아웃 검사·나레이션), 문서의 모든 `python` 블록 실행 |
| 렌더 (`--render`) | 예제 장면 렌더, 연락시트 생성, 나레이션 장면의 오디오·자막, 한글 TeX 장면의 글리프 수 단언 |

실행할 수 없는 문서 블록은 블록 바로 위에 `<!-- snippet: skip="이유" -->`를 적어 **명시적으로** 제외하며, 제외된 블록과 이유는 검증 출력에 매번 표시됩니다. 선택 패키지가 필요한 블록(`<!-- snippet: requires=typst -->`)과 한글 TeX 블록은 환경에 없으면 통과가 아니라 "환경 건너뜀"으로 집계됩니다. `--snippets`와 `--render`는 Manim을 실행할 수 없으면 실패합니다.

다른 Manim 버전으로 확인하려면 `MANIM_VERSION=0.21.0 python3 tests/verify_skill.py --snippets`처럼 실행합니다.

---

## 라이선스 및 출처

- **License**: [MIT](LICENSE)
- **Upstream Attribution**: Original `manim-video` skill concept and baseline structure derived from [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) (MIT License, Copyright (c) 2025 Nous Research; authored by SHL0MS and Hermes Agent contributors).
- **v2.0**: Manim CE API audit & fixes, Korean/CJK typography and `XeLaTeX + kotex` pipeline, math-education helpers (`lib/manim_kit.py`), `ffmpeg` contact-sheet visual QA (`scripts/qa_frames.py`), self-verification (`tests/verify_skill.py`).
- **v2.1**: MathTex rules corrected for Manim CE v0.20.1+, executed documentation examples, Korean LaTeX font matching and `ko_mathtex`, LaTeX log diagnosis (`scripts/tex_doctor.py`), in-scene layout checks, narration helpers, kit palette/font/math helpers.
- **v2.1.1**: fixes from an end-to-end trial (a video made from the docs alone) — Korean caption/card swaps use `FadeTransform`, isolation keys that would cut a command are refused before LaTeX runs, repeated-key pairing of `TransformMatchingTex` documented as measured, `unpack_groups` for `check_layout`.
