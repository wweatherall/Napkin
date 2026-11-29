#!/usr/bin/env python3
"""Show the responsive Hopper workshop; use --plain for the original ASCII picture.

  python3 tools/SHOW_THE_HOPPER.py [--watch] [--plain] [--demo]

  --demo  use illustrative jobs without reading the queue
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "-h" in argv or "--help" in argv:
        print(__doc__.strip())
        return 0
    terminal = "--plain" not in argv and sys.stdout.isatty() and os.environ.get("TERM") != "dumb"
    if "--demo" in argv:
        import hopper_workshop
        snapshot = hopper_workshop.demo_snapshot()
        if terminal and "--watch" in argv:
            display = hopper_workshop.WorkshopDisplay()
            try:
                while True:
                    display.draw_for(snapshot, 20)
            except KeyboardInterrupt:
                pass
        else:
            print(hopper_workshop.render(snapshot, width=hopper_workshop.terminal_width(),
                                         color=None if terminal else False))
        return 0
    if terminal:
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
    import hopper_picture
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
