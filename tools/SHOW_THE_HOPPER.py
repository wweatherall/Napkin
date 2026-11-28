#!/usr/bin/env python3
"""Show the responsive Hopper workshop; use --plain for the original ASCII picture.

  python3 tools/SHOW_THE_HOPPER.py [--watch] [--plain]
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hopper_picture


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return 0
    if "--plain" not in argv and sys.stdout.isatty() and os.environ.get("TERM") != "dumb":
        import job
        import hopper_workshop
        root = job.main_root(os.getcwd())
        try:
            if "--watch" in argv:
                hopper_workshop.watch(root)
            else:
                print(hopper_workshop.render(hopper_workshop.load_snapshot(root),
                                             width=hopper_workshop.terminal_width()))
        except KeyboardInterrupt:
            pass
        return 0
    if "--watch" in argv:
        try:
            hopper_picture.watch(os.getcwd())
        except KeyboardInterrupt:
            return 0
        return 0
    print(hopper_picture.render_root(os.getcwd()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
