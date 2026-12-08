# Changelog

## 2.1.0 — 2026-12-09

검증 환경: Manim CE 0.22.1 (Python 3.12, `uvx`), TeX Live 2026 (`pdflatex`, `xelatex`, `kotex`, `dvisvgm`), macOS, Pango 글꼴 Pretendard.
수식 분할 규칙은 Manim CE 0.19.2 / 0.20.0 / 0.20.1 / 0.21.0 / 0.22.1에서 `tests/probe_mathtex_versions.py`로 따로 실측했습니다.

### 고친 결함

- **수식 예제의 조용한 오작동.** Manim CE 0.20.1부터 `{{`는 문자열 맨 앞이나 공백 바로 뒤에서만 조각을 엽니다. v2.0 문서의 다음 예제는 오류 없이 의도와 다르게 동작했습니다.
  - `references/equations.md`: `{{E}} = {{m}}{{c^2}}`의 `c^2`가 나뉘지 않아 `set_color_by_tex("c^2", GREEN)`이 아무 일도 하지 않음. `({{C}} + {{B}})`의 `C`가 조각이 되지 않아 `TransformMatchingTex`가 맞추지 못함. `\frac{{{b}}}{{{a}}}`는 전혀 나뉘지 않음. `key_map={"+": "-"}`는 실제 조각 `" + "`·`" - "`와 달라 무시됨.
  - `references/animations.md`: 같은 `key_map` 문제.
  - `references/animation-design-thinking.md`: `{{m}}{{x}}`.
  - `examples/smoke_korean_math.py`: `m = \frac{{{2}}}{{{4}}}`가 한 조각이라 수식 전체가 통째로 바뀜.
- **없어진 API 사용.** `references/paper-explainer.md`의 `eq.get_parts_by_tex(sym)`는 0.20.0에서 삭제되어 `TypeError`가 났습니다. `set_color_by_tex` + `set_opacity_by_tex`로 바꿨습니다.
- **틀린 설명.** "`substrings_to_isolate`로 나누면 `TransformMatchingTex`가 된다"(색칠만 되고 조각은 늘지 않음), "`set_color_by_tex`가 수식 전체를 칠한다"(0.20부터 완전 일치만 보며, 맞지 않으면 아무것도 칠하지 않음)를 바로잡았습니다.
- `references/graphs-and-data.md`: `stream.end_animation()`은 애니메이션을 돌려주므로 `self.play(...)`로 감싸야 합니다.
- `references/visual-design.md`: Okabe-Ito 팔레트 표의 Secondary 값이 키트(`#009E73`)와 달랐습니다.
- `slope_triangle`: `dx < 0`일 때 세로 라벨이, `dx > 0`·`dy < 0`일 때 이름 라벨이 삼각형 안쪽에 놓이던 문제를 고쳤습니다(직각 표시는 v2.0에서도 네 방향 모두 올바랐고, 이제 시험으로 고정).
- `SKILL.md`의 `platforms`에서 `windows`를 뺐습니다. 실행 스크립트는 POSIX 셸 전용입니다. Windows에서는 WSL2를 쓰라고 안내하며(검증하지 않음), Git Bash는 지원하지 않습니다.

### 추가

- **문서 예제 실행 검사** (`tests/doc_snippets.py`, `tests/snippet_fixtures.py`). `SKILL.md`, `README.md`, `references/*.md`의 모든 `python` 블록을 Manim에서 실행합니다. 영상은 인코딩하지 않지만 객체 생성, LaTeX 컴파일, 애니메이션 시작·종료는 실제로 수행합니다. 실행 중에는 안 나뉜 `{{`, 일치하지 않는 `set_color_by_tex`/`set_color_by_tex_to_color_map`/`tex_to_color_map`/`substrings_to_isolate` 키, 맞는 조각이 없거나 `key_map`이 빗나간 `TransformMatchingTex`를 오류로 처리합니다. 실행할 수 없는 블록은 블록 바로 위 `<!-- snippet: skip="이유" -->`로만 제외할 수 있고 매번 출력에 표시됩니다. 선택 패키지가 필요한 블록은 `<!-- snippet: requires=모듈 -->`로 표시하며, 패키지가 없으면 "환경 건너뜀"으로 집계됩니다.
- **단위 시험.** `tests/test_static.py`(Manim 불필요: 검증기 자체, 블록 추출, LaTeX 문자열 검사, `tex_doctor`, 실행기, `qa_frames.py`)와 `tests/test_kit.py`(Manim 필요: 글꼴 캐시, 팔레트, `right_angle_marker`·`clip_x_for_card`·`slope_triangle`의 모든 부호 조합, 문서에 적은 수식 분할 규칙, 한글 TeX, 실제 오류 로그 진단, 레이아웃 검사, 나레이션, 문서 실행기 자체).
- **`scripts/tex_doctor.py`.** Manim이 남긴 LaTeX `.log`(와 옆의 `.tex`)에서 `!` 오류 줄을 뽑아 원인과 고치는 법을 출력합니다. 규칙마다 실제로 재현한 로그로 시험합니다(`tests/fixtures/tex_logs/`). `--wrap -- <명령>`은 명령을 실행하고, 실패하면 그 실행이 남긴 LaTeX 로그를 진단해 stderr에 붙입니다.
- **실행기의 LaTeX 실패 진단.** `scripts/run_manim.sh`로 돌린 렌더가 0이 아닌 코드로 끝나고 LaTeX 로그를 남기면 `tex_doctor` 요약이 stderr에 붙습니다. 종료 코드는 Manim 것 그대로이고, Ctrl-C와 `SIGTERM`은 Manim에 전달됩니다. `MANIM_TEX_DOCTOR=0`으로 끕니다.
- **키트 수식 도우미.** `split_mathtex`(인자 하나가 조각 하나임을 보장), `color_mathtex`(맞는 조각이 없으면 예외), `tex_match_report`(`TransformMatchingTex`가 무엇을 맞출지 미리 보기), `mathtex_parts`, `assert_mathtex_parts`, `lint_double_braces`.
- **키트 한글 TeX.** `use_korean_tex(font=None, sans=True, required=True)`, `korean_tex_status()`(`xelatex`, `kotex.sty`, `xetexko.sty` 확인), `KoreanTexUnavailable`, `ko_mathtex(...)`(수식 모드의 한글을 `\text{...}`로 감싸고 글리프가 실제로 나왔는지 확인, 아니면 `HangulDroppedError`), `wrap_hangul_in_text`, `count_hangul`, `TEX_PANGO_SIZE_RATIO`와 `tex_font_size()`(같은 글꼴·같은 `font_size`에서 Pango `Text`가 kotex `Tex`보다 1.338배 큼. 이 Mac에서 잰 값).
- **키트 레이아웃 검사.** `check_layout(targets, margin=0.25, no_overlap=..., raise_on_issue=False)`: 화면 밖·가장자리 여백 침범, 지정한 객체끼리의 경계 상자 겹침, 아무것도 그려지지 않은 `Text`/`Tex`, 수식 모드에서 사라진 한글, Pango의 글리프 없음 상자를 `LayoutIssue` 목록으로 돌려줍니다.
- **키트 나레이션.** `read_srt()`, `add_narration(scene, audio=..., srt=...)`(음성과 SRT 자막을 현재 장면 시각에 놓고 나레이션 길이를 돌려줌).
- **키트 팔레트.** `set_default_palette()` / `get_default_palette()`, `Palette.caption_text`(선택 필드)와 `Palette.caption_fg`.
- **키트 글꼴.** `installed_fonts()`(프로세스당 한 번만 읽음), `refresh_font_cache()`.
- **버전 정책.** `manim_version_status()`와 `scripts/setup.sh`의 경고: 0.20.1보다 오래된 버전, 시험판, 검증한 0.22 계열보다 새로운 버전.
- `examples/smoke_korean_tex.py`(LaTeX 안의 한글, 한글 글리프 수를 스스로 단언), `examples/smoke_narration_sync.py`(나레이션 클립 + 자막).
- `tests/probe_mathtex_versions.py`: 설치된 Manim의 `MathTex` 분할·색칠 동작을 출력하는 탐침.
- `references/equations.md`: 분할 규칙 6개, "쓴 것 → 실제 조각" 표, 버전별 차이 표, 선택 사항인 Typst(`MathTypst`) 안내.
- `references/rendering.md`: 실행기 옵션, `--format`·`manim cache clear`·`[video_encoder]`(0.22.1), `edge-tts`로 MP3와 SRT를 만들어 `add_narration`으로 맞추는 절차, `manim-voiceover`의 현재 제약.
- `references/troubleshooting.md`: `tex_doctor` 오류 표, 조용한 수식 함정 목록, Manim 0.20.1/0.21.0 + Pillow 13에서 `ImageMobject`가 실패하는 문제.
- `references/production-quality.md`: `check_layout` 사용법.

### 변경

- **`SKILL.md`** 를 핵심 규칙 위주로 줄였습니다(248줄 → 173줄). 프로젝트 구조와 창의 발산 안내는 `references/scene-planning.md`로, 실행기 세부는 `references/rendering.md`로 옮겼습니다. 키트를 프로젝트에서 import 하는 방법을 추가했습니다.
- **`korean_tex_template()`** 가 기본으로 한글 글꼴을 Pango 쪽(`pick_korean_font()`)과 같은 글꼴로 지정합니다(`\IfFontExistsTF`로 감싸 XeTeX가 못 찾으면 kotex 기본 글꼴로 내려감). 예전처럼 kotex 기본 글꼴(UnBatang)을 쓰려면 `korean_tex_template(font=False)`.
- **`scripts/run_manim.sh`.** CLI 실행과 `--python-exec`가 같은 기준으로 실행 환경을 고릅니다(`import manim`이 되는 로컬 Python → 없으면 `uvx`). `MANIM_VERSION`, `MANIM_UVX`, `MANIM_RUNNER`, `MANIM_WITH`, `MANIM_KIT_PATH`, `MANIM_TEX_DOCTOR`, `--which` 추가. `<skill>/lib`을 `PYTHONPATH`에 넣어 `from manim_kit import ...`가 바로 됩니다. `MANIM_PYTHON`은 실행 파일 경로, PATH의 명령 이름, 버전 문자열 중 하나여야 하며 아니면 오류로 끝납니다. `manim` 명령의 셔뱅은 `#!` 뒤 공백, 공백이 든 경로, `env [-S] <명령> [옵션]`, pip의 `/bin/sh` 우회 형식까지 읽습니다.
- **`scripts/setup.sh`** 가 실행기를 통해 실제로 `import manim`을 확인하고 버전을 표시·경고합니다. `dvisvgm`과 `xetexko.sty` 점검 추가.
- **`tests/verify_skill.py`.** 인자 없이 실행하면 v2.0처럼 정적 검사만 합니다(수 초, Manim 불필요). `--snippets`는 키트 시험과 문서 예제 실행을 더하고, `--render`는 예제 장면 3개 렌더까지 합니다. 레퍼런스 파일 수 16 고정을 없애고 `SKILL.md` 목록과 실제 파일의 일치를 검사합니다. 금지 패턴 검사는 코드 블록에서 줄을 건너뛰지 않으며(주석만 제거), `SKILL.md`·`references/` 본문에서는 인라인 코드에 한해 "잘못된 예"라고 명시한 문장·표 칸만 허용합니다. LaTeX 문자열 검사는 키워드 인자(`tex_to_color_map`, `substrings_to_isolate`, `key_map`), f-string, `set_color_by_tex` 계열 호출도 봅니다.
- 지원 범위 표기를 "v0.20–v0.22+"에서 **v0.20.1–v0.22 (v0.22.1 검증)** 로 바꿨습니다. 0.20.0은 `{{`·`}}`를 지나치게 나누는 문제(issue #4601)가 있어 뺐습니다. 문서 예제를 다른 버전에서 돌린 결과: 0.20.1·0.21.0은 Pillow 13과 함께 쓸 때 이미지 관련 예제 2개(`ImageMobject`, `ZoomedScene`)만 실패하고, 0.20.0은 거기에 2개가 더 실패합니다.
- `mathtex_parts`, `assert_mathtex_parts`, `tex_match_report`는 `MathTex`/`Tex`가 아닌 객체(`Text`, `SingleStringMathTex`, 조각 하나만 떼어 낸 것)가 섞이면 `MathTexSplitError`를 냅니다. `TransformMatchingTex`가 같은 입력에서 실패하는 것(0.21·0.22는 `AssertionError`, 0.20.1은 일부 `AttributeError`)과 판정이 같습니다.
- `tex_doctor`: 폴더를 주면 그 아래 `Tex/` 폴더들(깊이 4까지, 숨김 폴더와 `node_modules` 제외)에서 가장 최근 로그를 고릅니다. `Tex(...)` 안의 isolate 절단, 줄바꿈 `\\` 바로 뒤의 `%` 주석, XeLaTeX의 `Text line contains an invalid character`를 알아봅니다.

### 하위 호환

- `from lib.manim_kit import ...`는 계속 동작합니다(새 코드에는 `from manim_kit import ...` 권장).
- 키트 공개 함수의 인자 순서는 그대로입니다. 색·팔레트 기본값이 `DEEP_NAVY`의 값에서 `None`("현재 기본 팔레트를 따름")으로 바뀌었고 기본 팔레트가 `DEEP_NAVY`이므로 결과는 같습니다. `korean_text`, `label_box`, `point_with_label`, `right_angle_marker`에 `palette=`가 끝에 추가됐습니다.
- **동작이 달라지는 곳:** (1) `korean_tex_template()`의 한글 글꼴(위 참고), (2) `slope_triangle`의 `dx < 0` / `dy < 0` 라벨 위치, (3) `_installed_fonts()`가 `set` 대신 `frozenset`을 돌려줌(비공개 이름), (4) `MANIM_UVX`·`MANIM_PYTHON`에 쓸 수 없는 값을 주면 다른 후보로 넘어가지 않고 오류, (5) 실행기가 `manim`을 직접 `exec`하지 않고 `python3 scripts/tex_doctor.py --wrap`을 거쳐 실행(`MANIM_TEX_DOCTOR=0`이면 예전처럼 `exec`), (6) `platforms`에서 `windows` 제외.

## 2.0.0

독립 배포본 첫 릴리스: Manim CE API 감사, 한글/CJK 타이포그래피, `lib/manim_kit.py`, `scripts/qa_frames.py`, `tests/verify_skill.py`.
