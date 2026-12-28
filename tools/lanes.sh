# Sourced by the test scripts: in_lane [--started FILE] -- <command...> runs a heavy test process in one of the
# machine's TEST_LANES test lanes (tools/lanes.py, William 2026-12-06), waiting for a clear one. FILE is touched
# once the lane is held: time limits count from then, so waiting for a lane never fails a test.
NAPKIN_LANES_PY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)/lanes.py"
in_lane() {
  if [ -f "$NAPKIN_LANES_PY" ] && { [ "${TEST_LANES:-6}" != 0 ] || [ -n "${NAPKIN_DAY_LIMIT:-}" ]; }; then
    python3 "$NAPKIN_LANES_PY" run "$@"
    return
  fi
  if [ "$1" = --started ]; then touch "$2"; shift 2; fi
  [ "$1" = -- ] && shift
  "$@"
}
