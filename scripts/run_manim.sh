#!/usr/bin/env bash
# Portable Manim CE launcher:
# 1. Uses `manim` on PATH if installed.
# 2. Otherwise falls back to `uvx --python <python3.12+> --from manim manim`.
#
# Usage:
#   bash scripts/run_manim.sh -ql script.py SceneName
#   bash scripts/run_manim.sh --python-exec -c "import manim; print(manim.__version__)"

set -euo pipefail

# Ensure TeX and Homebrew are on PATH in non-interactive shells
export PATH="/Library/TeX/texbin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

find_uvx() {
  for cand in \
    "$(command -v uvx 2>/dev/null || true)" \
    "$HOME/.local/bin/uvx" \
    "/Users/${USER:-}/.local/bin/uvx" \
    "/opt/homebrew/bin/uvx" \
    "/usr/local/bin/uvx"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
      echo "$cand"
      return 0
    fi
  done
  return 1
}

find_python312_plus() {
  for cand in \
    "${MANIM_PYTHON:-}" \
    "$(command -v python3.12 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3.12" \
    "/usr/local/bin/python3.12" \
    "$(command -v python3.13 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3.13" \
    "$(command -v python3.11 2>/dev/null || true)"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
      echo "$cand"
      return 0
    fi
  done
  echo "3.12"
}

if [ "${1:-}" = "--python-exec" ]; then
  shift
  if command -v manim &>/dev/null && python3 -c "import manim" 2>/dev/null; then
    exec python3 "$@"
  fi
  uvx_bin="$(find_uvx || true)"
  if [ -z "$uvx_bin" ]; then
    echo "Error: neither Python with manim nor uvx found." >&2
    exit 1
  fi
  py_spec="$(find_python312_plus)"
  exec "$uvx_bin" --python "$py_spec" --from manim python "$@"
fi

if command -v manim &>/dev/null; then
  exec manim "$@"
fi

uvx_bin="$(find_uvx || true)"
if [ -z "$uvx_bin" ]; then
  echo "Error: 'manim' is not on PATH and 'uvx' could not be found." >&2
  echo "Install Manim (pip install manim) or uv (https://docs.astral.sh/uv/)." >&2
  exit 1
fi

py_spec="$(find_python312_plus)"
exec "$uvx_bin" --python "$py_spec" --from manim manim "$@"
