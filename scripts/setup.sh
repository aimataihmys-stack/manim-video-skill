#!/usr/bin/env bash
set -euo pipefail

G="\033[0;32m"
Y="\033[0;33m"
R="\033[0;31m"
N="\033[0m"

ok()   { echo -e "  ${G}[OK]${N}   $1"; }
warn() { echo -e "  ${Y}[WARN]${N} $1"; }
fail() { echo -e "  ${R}[FAIL]${N} $1"; }

echo ""
echo "Manim Video Skill (v2.0) — Environment Setup Check"
echo ""

errors=0

# 1. Python
if command -v python3 &>/dev/null; then
  py_ver="$(python3 --version 2>&1 | awk '{print $2}')"
  ok "Python $py_ver ($(command -v python3))"
else
  fail "python3 not found (Python 3.10+ required; 3.12 recommended)"
  errors=$((errors + 1))
fi

# 2. Manim CE (global or uvx fallback)
find_uvx() {
  for cand in "$(command -v uvx 2>/dev/null || true)" "$HOME/.local/bin/uvx" "/Users/${USER:-}/.local/bin/uvx" "/opt/homebrew/bin/uvx" "/usr/local/bin/uvx"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

find_py312() {
  for cand in "$(command -v python3.12 2>/dev/null || true)" "/opt/homebrew/bin/python3.12" "/usr/local/bin/python3.12" "$(command -v python3.13 2>/dev/null || true)" "/opt/homebrew/bin/python3.13"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

manim_ready=0
if command -v manim &>/dev/null; then
  mver="$(manim --version 2>&1 | tail -n 1)"
  ok "Manim on PATH: $mver"
  manim_ready=1
else
  uvx_bin="$(find_uvx || true)"
  py312_bin="$(find_py312 || true)"
  if [ -n "$uvx_bin" ] && [ -n "$py312_bin" ]; then
    ok "Manim available via uvx fallback ($uvx_bin + $py312_bin)"
    manim_ready=1
  elif [ -n "$uvx_bin" ]; then
    warn "uvx found ($uvx_bin), but Python 3.12+ not found explicitly — install Python 3.12 for Manim CE v0.20+"
    manim_ready=1
  else
    fail "Manim not installed and uvx not found (install: pip install manim  OR  curl -LsSf https://astral.sh/uv/install.sh | sh)"
    errors=$((errors + 1))
  fi
fi

# 3. LaTeX (pdflatex, xelatex, kotex)
if command -v pdflatex &>/dev/null; then
  ok "LaTeX pdflatex ($(command -v pdflatex))"
else
  fail "pdflatex not found (macOS: brew install --cask basictex  OR  mactex-no-gui; Ubuntu: sudo apt install texlive-full)"
  errors=$((errors + 1))
fi

if command -v xelatex &>/dev/null; then
  if command -v kpsewhich &>/dev/null && kpsewhich kotex.sty &>/dev/null; then
    ok "Korean LaTeX ready: xelatex + kotex.sty"
  else
    warn "xelatex found, but kotex.sty missing (install: tlmgr install cjk-ko kotex-utf). Pango Text + MathTex hybrid still works."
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

# 5. Korean & monospace Pango font check (best-effort if manimpango importable)
font_check_cmd='
import manimpango
fonts = set(manimpango.list_fonts())
ko = [f for f in ("Pretendard", "Apple SD Gothic Neo", "Noto Sans CJK KR", "Noto Sans KR", "NanumGothic", "Malgun Gothic", "AppleGothic") if f in fonts]
mo = [f for f in ("JetBrains Mono", "D2Coding", "SF Mono", "Menlo", "DejaVu Sans Mono", "Liberation Mono") if f in fonts]
print("KO=" + (",".join(ko) if ko else "NONE"))
print("MONO=" + (",".join(mo) if mo else "NONE"))
'
font_out=""
if python3 -c "import manimpango" 2>/dev/null; then
  font_out="$(python3 -c "$font_check_cmd" 2>/dev/null || true)"
elif [ "$manim_ready" -eq 1 ] && [ -n "${uvx_bin:-}" ] && [ -n "${py312_bin:-}" ]; then
  font_out="$("$uvx_bin" --python "$py312_bin" --from manim python -c "$font_check_cmd" 2>/dev/null || true)"
fi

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
fi

echo ""
if [ "$errors" -eq 0 ]; then
  echo -e "${G}All required prerequisites satisfied.${N}"
else
  echo -e "${R}$errors required prerequisite(s) missing.${N}"
  exit 1
fi
echo ""
