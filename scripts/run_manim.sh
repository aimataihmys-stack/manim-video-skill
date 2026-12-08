#!/usr/bin/env bash
# Portable Manim CE launcher for the manim-video skill.
#
# Usage:
#   bash scripts/run_manim.sh -ql script.py SceneName        # run the manim CLI
#   bash scripts/run_manim.sh --python-exec script.py        # run Python that can `import manim`
#   bash scripts/run_manim.sh --python-exec -c "import manim; print(manim.__version__)"
#   bash scripts/run_manim.sh --which                        # print the resolved runner, run nothing
#
# Runner resolution — identical for the CLI mode and --python-exec, so both always
# use the same Manim installation:
#   1. MANIM_RUNNER=uvx or MANIM_VERSION set  -> uvx (isolated environment)
#   2. a local Python that can `import manim` -> "$python" -m manim ... / "$python" ...
#      (interpreter behind the `manim` console script, then python3, then python)
#   3. otherwise                              -> uvx --python <3.12+> --from manim
#
# Environment variables (all optional):
#   MANIM_UVX       Path to the uvx binary (default: PATH, ~/.local/bin,
#                   /Users/$USER/.local/bin, /home/$USER/.local/bin, Homebrew prefixes).
#   MANIM_VERSION   Pin the Manim CE version used by the uvx runner, e.g. 0.22.1.
#                   Default: unpinned (uvx resolves the latest release it has cached
#                   or can download). Setting it always selects the uvx runner.
#   MANIM_PYTHON    Python interpreter (path or version like 3.12) passed to
#                   `uvx --python`. Default: python3.12, 3.13, 3.11, else "3.12".
#   MANIM_RUNNER    auto (default) | local | uvx.
#   MANIM_KIT_PATH  Set to 0 to stop adding <skill>/lib to PYTHONPATH. By default
#                   scenes launched through this script can `from manim_kit import ...`.

set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"

# TeX Live, Homebrew, and user-local tools are often missing from non-interactive PATHs.
export PATH="/Library/TeX/texbin:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"

if [ "${MANIM_KIT_PATH:-1}" != "0" ]; then
  export PYTHONPATH="$SKILL_DIR/lib${PYTHONPATH:+:$PYTHONPATH}"
fi

find_uvx() {
  # The /Users and /home entries cover machines whose $HOME was relocated away
  # from the conventional per-user directory where uv installed itself.
  local cand user
  if [ -n "${MANIM_UVX:-}" ]; then
    # An explicit override is authoritative: never fall back silently to another uvx.
    if [ -x "$MANIM_UVX" ]; then
      printf '%s\n' "$MANIM_UVX"
      return 0
    fi
    echo "Error: MANIM_UVX='$MANIM_UVX' is not an executable file." >&2
    return 1
  fi
  user="${USER:-$(id -un 2>/dev/null || true)}"
  for cand in \
    "$(command -v uvx 2>/dev/null || true)" \
    "$HOME/.local/bin/uvx" \
    "${user:+/Users/$user/.local/bin/uvx}" \
    "${user:+/home/$user/.local/bin/uvx}" \
    "/opt/homebrew/bin/uvx" \
    "/usr/local/bin/uvx"; do
    if [ -n "$cand" ] && [ -x "$cand" ]; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}

find_uvx_python() {
  local cand
  for cand in \
    "${MANIM_PYTHON:-}" \
    "$(command -v python3.12 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3.12" \
    "/usr/local/bin/python3.12" \
    "$(command -v python3.13 2>/dev/null || true)" \
    "/opt/homebrew/bin/python3.13" \
    "$(command -v python3.11 2>/dev/null || true)"; do
    if [ -n "$cand" ] && { [ -x "$cand" ] || [[ "$cand" =~ ^[0-9]+(\.[0-9]+)*$ ]]; }; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  # Let uv download a managed interpreter rather than fall back to an old system Python.
  printf '3.12\n'
}

resolve_link() {
  # Follow symlinks without relying on GNU realpath.
  local path="$1" target dir
  while [ -L "$path" ]; do
    target="$(readlink "$path")"
    case "$target" in
      /*) path="$target" ;;
      *) dir="$(cd "$(dirname "$path")" && pwd -P)"; path="$dir/$target" ;;
    esac
  done
  printf '%s\n' "$path"
}

find_local_manim_python() {
  # Print a Python interpreter that can `import manim`, preferring the one that
  # owns the `manim` console script so the CLI and --python-exec stay consistent.
  local cands=() manim_bin shebang real cand
  manim_bin="$(command -v manim 2>/dev/null || true)"
  if [ -n "$manim_bin" ]; then
    shebang="$(head -n 1 "$manim_bin" 2>/dev/null || true)"
    case "$shebang" in
      '#!/usr/bin/env python'*) cands+=("${shebang#\#!/usr/bin/env }") ;;
      '#!'*python*)
        cand="${shebang#\#!}"
        case "$cand" in *' '*) ;; *) cands+=("$cand") ;; esac
        ;;
    esac
    real="$(resolve_link "$manim_bin")"
    cands+=("$(dirname "$real")/python" "$(dirname "$real")/python3")
  fi
  cands+=("python3" "python")
  for cand in "${cands[@]}"; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" -c "import manim" >/dev/null 2>&1; then
      printf '%s\n' "$cand"
      return 0
    fi
  done
  return 1
}

RUNNER=""
LOCAL_PY=""
UVX_BIN=""
UVX_PY=""
MANIM_SPEC="manim${MANIM_VERSION:+==$MANIM_VERSION}"

resolve_runner() {
  local want="${MANIM_RUNNER:-auto}"
  case "$want" in
    auto|local|uvx) ;;
    *) echo "Error: MANIM_RUNNER must be auto, local, or uvx (got '$want')." >&2; exit 2 ;;
  esac
  if [ -n "${MANIM_VERSION:-}" ] && [ "$want" = "local" ]; then
    echo "Error: MANIM_VERSION pins the uvx runner; it cannot be combined with MANIM_RUNNER=local." >&2
    exit 2
  fi
  if [ "$want" != "uvx" ] && [ -z "${MANIM_VERSION:-}" ]; then
    LOCAL_PY="$(find_local_manim_python || true)"
    if [ -n "$LOCAL_PY" ]; then
      RUNNER="local"
      return 0
    fi
    if [ "$want" = "local" ]; then
      echo "Error: MANIM_RUNNER=local, but no Python on PATH can 'import manim'." >&2
      echo "Install Manim (pip install manim) or unset MANIM_RUNNER to use uvx." >&2
      exit 1
    fi
  fi
  UVX_BIN="$(find_uvx || true)"
  if [ -z "$UVX_BIN" ]; then
    if [ -z "${MANIM_UVX:-}" ]; then
      echo "Error: no local Python can 'import manim' and 'uvx' could not be found." >&2
      echo "Install Manim (pip install manim) or uv (https://docs.astral.sh/uv/), or set MANIM_UVX=/path/to/uvx." >&2
    fi
    exit 1
  fi
  UVX_PY="$(find_uvx_python)"
  RUNNER="uvx"
}

resolve_runner

case "${1:-}" in
  --which)
    echo "runner=$RUNNER"
    if [ "$RUNNER" = "local" ]; then
      echo "python=$LOCAL_PY"
    else
      echo "uvx=$UVX_BIN"
      echo "python=$UVX_PY"
      echo "manim_spec=$MANIM_SPEC"
    fi
    if [ "${MANIM_KIT_PATH:-1}" != "0" ]; then
      echo "kit_path=$SKILL_DIR/lib"
    fi
    exit 0
    ;;
  --python-exec)
    shift
    if [ "$RUNNER" = "local" ]; then
      exec "$LOCAL_PY" "$@"
    fi
    exec "$UVX_BIN" --python "$UVX_PY" --from "$MANIM_SPEC" python "$@"
    ;;
esac

if [ "$RUNNER" = "local" ]; then
  exec "$LOCAL_PY" -m manim "$@"
fi
exec "$UVX_BIN" --python "$UVX_PY" --from "$MANIM_SPEC" manim "$@"
