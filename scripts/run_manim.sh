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
#   MANIM_PYTHON    Python for `uvx --python`: an executable path, a command on PATH
#                   (python3.12), or a version (3.12). Anything else is an error.
#                   Default: python3.12, 3.13, 3.11, else "3.12".
#   MANIM_RUNNER    auto (default) | local | uvx.
#   MANIM_KIT_PATH  Set to 0 to stop adding <skill>/lib to PYTHONPATH. By default
#                   scenes launched through this script can `from manim_kit import ...`.
#   MANIM_WITH      Extra packages for the uvx runner, space- or comma-separated
#                   (e.g. MANIM_WITH=typst adds `--with typst`). Ignored by the local runner.
#   MANIM_TEX_DOCTOR  Set to 0 to run the manim CLI with a plain `exec`. By default the CLI
#                   run is supervised by scripts/tex_doctor.py: when Manim exits non-zero
#                   and left a LaTeX log, the real error with cause and fix is appended to
#                   stderr. The exit status is always Manim's own. (--python-exec is never wrapped.)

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
  local cand resolved
  if [ -n "${MANIM_PYTHON:-}" ]; then
    # An explicit choice is authoritative: use it or fail, never fall back to another Python.
    if [[ "$MANIM_PYTHON" =~ ^[0-9]+(\.[0-9]+)*$ ]]; then
      printf '%s\n' "$MANIM_PYTHON"
      return 0
    fi
    if [ -x "$MANIM_PYTHON" ] && [ ! -d "$MANIM_PYTHON" ]; then
      printf '%s\n' "$MANIM_PYTHON"
      return 0
    fi
    case "$MANIM_PYTHON" in
      */*|*[[:space:]]*) ;;
      *)
        resolved="$(command -v "$MANIM_PYTHON" 2>/dev/null || true)"
        if [ -n "$resolved" ] && [ -x "$resolved" ]; then
          printf '%s\n' "$resolved"
          return 0
        fi
        ;;
    esac
    echo "Error: MANIM_PYTHON='$MANIM_PYTHON' is not an executable path, a command on PATH, or a version such as 3.12." >&2
    return 1
  fi
  for cand in \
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

script_interpreter() {
  # Print the interpreter a console script runs under, read from its first line(s):
  #   #!/path/python            #! /path/python -s         #!/path with space/python
  #   #!/usr/bin/env python3    #!/usr/bin/env -S /path/python -s
  #   #!/bin/sh + '''exec' "/path with space/python" "$0" "$@"   (pip/uv trampoline)
  local script="$1" rest line2 token
  rest="$(head -n 1 "$script" 2>/dev/null || true)"
  case "$rest" in '#!'*) ;; *) return 1 ;; esac
  rest="${rest#\#!}"
  rest="${rest#"${rest%%[![:space:]]*}"}"   # leading whitespace
  rest="${rest%"${rest##*[![:space:]]}"}"   # trailing whitespace / CR
  [ -n "$rest" ] || return 1
  if [ -x "$rest" ] && [ ! -d "$rest" ]; then
    case "$rest" in
      */sh|*/bash|*/dash|*/zsh) ;;          # a shell: look at the trampoline line below
      *) printf '%s\n' "$rest"; return 0 ;; # whole remainder is the interpreter (spaces allowed)
    esac
  fi
  case "$rest" in
    */sh|*/bash|*/dash|*/zsh|"/usr/bin/env sh"|"/usr/bin/env bash")
      line2="$(sed -n '2p' "$script" 2>/dev/null || true)"
      case "$line2" in
        "'''exec' \""*)
          token="${line2#"'''exec' \""}"
          token="${token%%\"*}"
          if [ -n "$token" ] && [ -x "$token" ]; then
            printf '%s\n' "$token"
            return 0
          fi
          ;;
      esac
      return 1
      ;;
  esac
  set -f
  # shellcheck disable=SC2086
  set -- $rest
  set +f
  if [ $# -gt 0 ] && [ "${1##*/}" = "env" ]; then
    shift
    while [ $# -gt 0 ]; do
      case "$1" in -*|*=*) shift ;; *) break ;; esac
    done
  fi
  [ $# -gt 0 ] || return 1
  printf '%s\n' "$1"
}

find_local_manim_python() {
  # Print a Python interpreter that can `import manim`, preferring the one that
  # owns the `manim` console script so the CLI and --python-exec stay consistent.
  local cands=() manim_bin real cand
  manim_bin="$(command -v manim 2>/dev/null || true)"
  if [ -n "$manim_bin" ]; then
    cand="$(script_interpreter "$manim_bin" || true)"
    [ -z "$cand" ] || cands+=("$cand")
    real="$(resolve_link "$manim_bin")"
    cands+=("$(dirname "$real")/python" "$(dirname "$real")/python3")
    for cand in "$(dirname "$real")"/python3.[0-9]*; do
      [ ! -x "$cand" ] || cands+=("$cand")
    done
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
  UVX_PY="$(find_uvx_python)" || exit 2
  RUNNER="uvx"
}

resolve_runner

uvx_with_args() {
  # Turn MANIM_WITH="a, b" into: --with a --with b
  local item
  UVX_WITH=()
  for item in ${MANIM_WITH//,/ }; do
    UVX_WITH+=(--with "$item")
  done
}
uvx_with_args

run_cli() {
  # Run the manim CLI ("$@" is the complete command). A host python3 supervises the run so a
  # failed LaTeX compile gets explained; without python3, or with MANIM_TEX_DOCTOR=0, exec directly.
  local host_py
  if [ "${MANIM_TEX_DOCTOR:-1}" != "0" ]; then
    host_py="$(command -v python3 2>/dev/null || true)"
    if [ -n "$host_py" ] && [ -f "$SKILL_DIR/scripts/tex_doctor.py" ]; then
      exec "$host_py" "$SKILL_DIR/scripts/tex_doctor.py" --wrap -- "$@"
    fi
  fi
  exec "$@"
}

case "${1:-}" in
  --which)
    echo "runner=$RUNNER"
    if [ "$RUNNER" = "local" ]; then
      echo "python=$LOCAL_PY"
    else
      echo "uvx=$UVX_BIN"
      echo "python=$UVX_PY"
      echo "manim_spec=$MANIM_SPEC"
      if [ "${#UVX_WITH[@]}" -gt 0 ]; then
        echo "with=${MANIM_WITH}"
      fi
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
    exec "$UVX_BIN" --python "$UVX_PY" --from "$MANIM_SPEC" ${UVX_WITH[@]+"${UVX_WITH[@]}"} python "$@"
    ;;
esac

if [ "$RUNNER" = "local" ]; then
  run_cli "$LOCAL_PY" -m manim "$@"
fi
run_cli "$UVX_BIN" --python "$UVX_PY" --from "$MANIM_SPEC" ${UVX_WITH[@]+"${UVX_WITH[@]}"} manim "$@"
