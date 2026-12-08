#!/usr/bin/env bash
# Environment check for the manim-video skill.
# Reports what scripts/run_manim.sh will actually use, so the two never disagree.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
RUN_MANIM="$SCRIPT_DIR/run_manim.sh"

# Same PATH additions as run_manim.sh (TeX Live / Homebrew are often missing in non-interactive shells).
export PATH="/Library/TeX/texbin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

classify_manim_version() {
  # Same policy as manim_kit.manim_version_status (tests/test_kit.py keeps the two in step):
  # supported 0.20.1 .. 0.22.x, verified on 0.22.1.
  local v="$1" major minor patch suffix
  if [[ "$v" =~ ^([0-9]+)\.([0-9]+)(\.([0-9]+))?(.*)$ ]]; then
    major="${BASH_REMATCH[1]}"; minor="${BASH_REMATCH[2]}"; patch="${BASH_REMATCH[4]:-0}"; suffix="${BASH_REMATCH[5]}"
  else
    echo "unknown"; return 0
  fi
  if [[ "$suffix" =~ (a|b|rc|dev)[0-9]* ]]; then echo "prerelease"; return 0; fi
  if [ "$major" -eq 0 ] && { [ "$minor" -lt 20 ] || { [ "$minor" -eq 20 ] && [ "$patch" -lt 1 ]; }; }; then
    echo "too_old"; return 0
  fi
  if [ "$major" -gt 0 ] || [ "$minor" -gt 22 ]; then echo "newer"; return 0; fi
  echo "ok"
}

if [ "${1:-}" = "--classify-version" ]; then  # internal: used by the tests
  classify_manim_version "${2:-}"
  exit 0
fi

G="\033[0;32m"
Y="\033[0;33m"
R="\033[0;31m"
N="\033[0m"

ok()   { echo -e "  ${G}[OK]${N}   $1"; }
warn() { echo -e "  ${Y}[WARN]${N} $1"; }
fail() { echo -e "  ${R}[FAIL]${N} $1"; }

echo ""
echo "Manim Video Skill (v2.1) — Environment Setup Check"
echo ""

errors=0

# 1. Host Python (used by scripts/qa_frames.py, scripts/tex_doctor.py, tests/verify_skill.py)
if command -v python3 &>/dev/null; then
  py_ver="$(python3 --version 2>&1 | awk '{print $2}')"
  ok "Host python3 $py_ver ($(command -v python3)) — helper scripts need 3.9+; Manim itself needs 3.10+"
else
  fail "python3 not found (needed for the helper scripts; Manim needs Python 3.10+, 3.12 recommended)"
  errors=$((errors + 1))
fi

# 2. Manim CE through the launcher (local install, or uvx fallback)
manim_ready=0
if which_out="$(bash "$RUN_MANIM" --which 2>&1)"; then
  runner="$(echo "$which_out" | awk -F= '/^runner=/{print $2}')"
  runner_py="$(echo "$which_out" | awk -F= '/^python=/{print $2}')"
  runner_uvx="$(echo "$which_out" | awk -F= '/^uvx=/{print $2}')"
  runner_spec="$(echo "$which_out" | awk -F= '/^manim_spec=/{print substr($0, index($0, "=") + 1)}')"
  if [ "$runner" = "uvx" ]; then
    echo "  ...checking Manim via uvx (first run may download packages)"
  fi
  if mver="$(bash "$RUN_MANIM" --python-exec -c 'import sys, manim; print(manim.__version__ + " (Python " + ".".join(map(str, sys.version_info[:3])) + ")")' 2>/dev/null | tail -n 1)" && [ -n "$mver" ]; then
    if [ "$runner" = "uvx" ]; then
      ok "Manim CE $mver via uvx ($runner_uvx, --python $runner_py, --from $runner_spec)"
    else
      ok "Manim CE $mver via local interpreter ($runner_py)"
    fi
    manim_ready=1
    case "$(classify_manim_version "${mver%% *}")" in
      too_old)
        warn "Manim ${mver%% *} is older than 0.20.1: MathTex splitting, set_color_by_tex and substrings_to_isolate behave differently (references/equations.md, Version Notes). Use MANIM_VERSION=0.22.1."
        ;;
      prerelease)
        warn "Manim ${mver%% *} is a pre-release; this skill is verified on 0.22.1. Pin a stable release: MANIM_VERSION=0.22.1."
        ;;
      newer)
        warn "Manim ${mver%% *} is newer than the verified 0.22.1; run: python3 tests/verify_skill.py --snippets"
        ;;
      unknown)
        warn "Could not read the Manim version from '$mver'."
        ;;
    esac
  else
    fail "Launcher resolved runner '$runner' but 'import manim' failed (offline uvx cache miss, or a broken install). Run: bash scripts/run_manim.sh --python-exec -c 'import manim'"
    errors=$((errors + 1))
  fi
else
  fail "Manim not runnable: $(echo "$which_out" | head -n 1) (install: pip install manim  OR  curl -LsSf https://astral.sh/uv/install.sh | sh)"
  errors=$((errors + 1))
fi

# 3. LaTeX (pdflatex, xelatex, kotex)
if command -v pdflatex &>/dev/null; then
  ok "LaTeX pdflatex ($(command -v pdflatex))"
else
  fail "pdflatex not found (macOS: brew install --cask basictex  OR  mactex-no-gui; Ubuntu: sudo apt install texlive-full)"
  errors=$((errors + 1))
fi

if command -v dvisvgm &>/dev/null; then
  ok "dvisvgm ($(command -v dvisvgm))"
else
  fail "dvisvgm not found (Manim converts LaTeX output to SVG with it; tlmgr install dvisvgm)"
  errors=$((errors + 1))
fi

if command -v xelatex &>/dev/null; then
  if command -v kpsewhich &>/dev/null && kpsewhich kotex.sty &>/dev/null && kpsewhich xetexko.sty &>/dev/null; then
    ok "Korean LaTeX ready: xelatex + kotex.sty + xetexko.sty (enable with use_korean_tex() from manim_kit)"
  elif command -v kpsewhich &>/dev/null && kpsewhich kotex.sty &>/dev/null; then
    warn "xelatex and kotex.sty found, but the XeTeX backend xetexko.sty is missing (tlmgr install xetexko). Pango Text + MathTex hybrid still works."
  else
    warn "xelatex found, but kotex.sty missing (tlmgr install collection-langkorean xetexko). Pango Text + MathTex hybrid still works."
  fi
else
  warn "xelatex not found — Korean inside Tex/MathTex unavailable; Pango Text + MathTex hybrid still works."
fi

# 4. ffmpeg & ffprobe
if command -v ffmpeg &>/dev/null && command -v ffprobe &>/dev/null; then
  ok "ffmpeg + ffprobe ($(command -v ffmpeg))"
else
  fail "ffmpeg/ffprobe not found (macOS: brew install ffmpeg; Ubuntu: sudo apt install ffmpeg)"
  errors=$((errors + 1))
fi

# 5. Korean & monospace Pango fonts, read from the kit's own candidate lists
if [ "$manim_ready" -eq 1 ]; then
  font_check_cmd='
import manim_kit as k
ko = [f for f in k.KOREAN_FONT_CANDIDATES if f in k.installed_fonts()]
mo = [f for f in k.MONO_FONT_CANDIDATES if f in k.installed_fonts()]
print("KO=" + (",".join(ko) if ko else "NONE"))
print("MONO=" + (",".join(mo) if mo else "NONE"))
'
  font_out="$(bash "$RUN_MANIM" --python-exec -c "$font_check_cmd" 2>/dev/null || true)"
  if [ -n "$font_out" ]; then
    ko_fonts="$(echo "$font_out" | awk -F= '/^KO=/{print $2}')"
    mo_fonts="$(echo "$font_out" | awk -F= '/^MONO=/{print $2}')"
    if [ "$ko_fonts" != "NONE" ] && [ -n "$ko_fonts" ]; then
      ok "Korean Pango fonts: $ko_fonts"
    else
      warn "No preferred Korean Pango font found (install Pretendard or Noto Sans KR)"
    fi
    if [ "$mo_fonts" != "NONE" ] && [ -n "$mo_fonts" ]; then
      ok "Monospace Pango fonts: $mo_fonts"
    else
      warn "No preferred monospace font found"
    fi
  else
    warn "Could not query Pango fonts through the kit (lib/manim_kit.py import failed)"
  fi
fi

echo ""
if [ "$errors" -eq 0 ]; then
  echo -e "${G}All required prerequisites satisfied.${N}"
else
  echo -e "${R}$errors required prerequisite(s) missing.${N}"
  exit 1
fi
echo ""
