#!/usr/bin/env python3
"""Run a command in a new Terminal window, wait for it, then close the window (William can watch it run; it
doesn't pile up afterwards: 23 merge windows were left open by 2026-12-05).

    python3 tools/run_in_window.py <log file> -- <command ...>

The output goes to the window and to <log file>; this prints the log and exits with the command's status.
The window is closed only when the command has finished and nothing else runs in it.
"""
import os
import shlex
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import launch  # noqa: E402

MARK = "RUN_IN_WINDOW_EXIT="


def main(argv):
    if argv[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if len(argv) < 3 or argv[1] != "--":
        raise SystemExit(__doc__)
    log = os.path.abspath(argv[0])
    cmd = " ".join(shlex.quote(a) for a in argv[2:])
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if os.path.exists(log):
        os.remove(log)
    here = os.getcwd()
    shell = f"cd {shlex.quote(here)} && {{ {cmd}; echo {MARK}$?; }} 2>&1 | tee {shlex.quote(log)}"
    script = ('tell application "Terminal"\n'
              f'    set t to do script {applescript_string(shell)}\n'
              '    return (id of (first window whose selected tab is t) as string) & " " & (tty of t)\n'
              'end tell')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    wid, tty = (r.stdout.split() + [None, None])[:2]
    status = None
    while status is None:
        time.sleep(3)
        try:
            for line in open(log, encoding="utf-8", errors="replace"):
                if line.startswith(MARK):
                    status = int(line[len(MARK):].strip() or 1)
        except OSError:
            pass
    time.sleep(1)
    if wid and launch.window_tty(int(wid)) == tty and not launch.tty_pids(tty):
        launch.close_terminal(int(wid), out=lambda *_: None)
    sys.stdout.write(open(log, encoding="utf-8", errors="replace").read())
    return status


def applescript_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
