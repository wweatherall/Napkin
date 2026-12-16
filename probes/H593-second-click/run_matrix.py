#!/usr/bin/env python3
"""Rerunnable matrix runner for H593: isolated, combined, and delayed-frame repeats of rect and circle."""
import os
import subprocess
import sys
import time

ROOT = os.getcwd()
QUICK = os.path.join(ROOT, "tools/quicktest.sh")


def run_cmd(cmd, env=None):
    t0 = time.monotonic()
    p = subprocess.run(cmd, capture_output=True, text=True, env=env)
    dt = time.monotonic() - t0
    out = p.stdout + "\n" + p.stderr
    fails = [l.strip() for l in out.splitlines() if "QUICK FAIL" in l or "SCRIPT ERROR" in l]
    return p.returncode, dt, fails


def run_series(label, cmd, n, env=None):
    print(f"=== {label} (n={n}) ===", flush=True)
    failures = 0
    first_fail = None
    for i in range(1, n + 1):
        rc, dt, fails = run_cmd(cmd, env=env)
        ok = (rc == 0 and not fails)
        if not ok:
            failures += 1
            if i == 1:
                first_fail = fails or [f"rc={rc}"]
        print(f"  run {i:2d}/{n}: {'PASS' if ok else f'FAIL(rc={rc})'} in {dt:.1f}s"
              + (f" -> {fails}" if fails else ""), flush=True)
    print(f"SUMMARY {label}: passed={n - failures}/{n} failed={failures}/{n} first_run_failed={first_fail is not None}",
          flush=True)
    return failures, first_fail


def run_combined_lanes56(label, n, env=None):
    print(f"=== {label} (n={n}) ===", flush=True)
    failures = 0
    first_fail = None
    for i in range(1, n + 1):
        t0 = time.monotonic()
        p5 = subprocess.Popen(["bash", QUICK, "--viewport-only", "--lane", "5"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        p6 = subprocess.Popen(["bash", QUICK, "--viewport-only", "--lane", "6"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
        o5, _ = p5.communicate()
        o6, _ = p6.communicate()
        dt = time.monotonic() - t0
        fails = [l.strip() for l in (o5 + "\n" + o6).splitlines()
                 if "QUICK FAIL" in l or "SCRIPT ERROR" in l]
        ok = (p5.returncode == 0 and p6.returncode == 0 and not fails)
        if not ok:
            failures += 1
            if i == 1:
                first_fail = fails or [f"rc5={p5.returncode} rc6={p6.returncode}"]
        print(f"  run {i:2d}/{n}: {'PASS' if ok else 'FAIL'} in {dt:.1f}s"
              + (f" -> {fails}" if fails else ""), flush=True)
    print(f"SUMMARY {label}: passed={n - failures}/{n} failed={failures}/{n} first_run_failed={first_fail is not None}",
          flush=True)
    return failures, first_fail


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
    if mode == "normal":
        run_series("isolated rect (normal)", ["bash", QUICK, "--viewport-only", "--section", "rect"], n)
        run_series("isolated circle (normal)", ["bash", QUICK, "--viewport-only", "--section", "circle"], n)
    elif mode == "combined":
        run_combined_lanes56("combined lane 5 + lane 6 (normal)", n)
    elif mode == "delayed":
        delay_ms = sys.argv[3] if len(sys.argv) > 3 else "350"
        delay_every = sys.argv[4] if len(sys.argv) > 4 else "10"
        env = os.environ.copy()
        env["TEST_FRAME_DELAY_MS"] = delay_ms
        env["TEST_FRAME_DELAY_EVERY"] = delay_every
        run_series(f"isolated rect (delay={delay_ms}ms every={delay_every})",
                   ["bash", QUICK, "--viewport-only", "--section", "rect"], n, env=env)
        run_series(f"isolated circle (delay={delay_ms}ms every={delay_every})",
                   ["bash", QUICK, "--viewport-only", "--section", "circle"], n, env=env)
    else:
        print(f"unknown mode: {mode}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
