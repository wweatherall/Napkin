"""One-time updater for pre-H199 saved files (.FCStd and .json).

Usage:
  python3 tools/UPDATE_OLD_FILES.py [paths...]
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "worker"))
from update_old_files import main  # noqa: E402

DEFAULT_PATHS = ("examples", "tests/reference", "04_Napkin_Drawings", "models")   # not tests/legacy_one_file: a fixture


def _running_under_test():
    return bool(
        os.environ.get("NAPKIN_TEST")
        or os.environ.get("NAPKIN_TEST_LANE")
        or os.environ.get("NAPKIN_TRACE_OUT")
        or os.environ.get("NAPKIN_SCENARIO_DEEP")
    )


if __name__ == "__main__":
    args = list(sys.argv[1:])
    if not any(not a.startswith("-") for a in args):
        if _running_under_test():
            print("UPDATE_OLD_FILES.py: refusing default paths while running under test", file=sys.stderr)
            raise SystemExit(2)
        args = [*args, *(os.path.join(ROOT, p) for p in DEFAULT_PATHS)]
    raise SystemExit(main(args))
