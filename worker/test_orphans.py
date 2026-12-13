# runner: python3 (it starts freecadcmd itself)
"""A FreeCAD that Napkin starts leaves when its parent is killed, without a crash report (H527).

Starts a throwaway parent that runs tools/freecad_probe.py on a probe which waits; kills the parent hard; the
FreeCAD (marked by its probe's file name) must be gone within 15 s.   python3 worker/test_orphans.py"""
import os
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(os.path.dirname(HERE), "tools")
tmp = tempfile.mkdtemp(prefix="napkin-orphan-")
mark = f"orphan_probe_{os.getpid()}"
probe = os.path.join(tmp, mark + ".py")
with open(probe, "w") as f:
    f.write("import time\ntime.sleep(300)\n")
parent = subprocess.Popen([sys.executable, os.path.join(TOOLS, "freecad_probe.py"), probe], start_new_session=True)


# the probe wrapper is in a temp dir of its own: find the FreeCAD whose parent is our parent
def children():
    out = subprocess.run(["pgrep", "-P", str(parent.pid)], capture_output=True, text=True).stdout.split()
    return out


t0 = time.time()
while not children() and time.time() - t0 < 30:
    time.sleep(0.3)
kids = children()
fails = []
if not kids:
    fails.append("the probe never started a FreeCAD")
else:
    time.sleep(3)                      # let the wrapper's watchdog start
    os.kill(parent.pid, signal.SIGKILL)
    parent.wait()
    t0 = time.time()
    while time.time() - t0 < 15:
        if all(subprocess.run(["ps", "-p", k], capture_output=True).returncode for k in kids):
            break
        time.sleep(0.5)
    else:
        fails.append("FreeCAD still running 15 s after its parent was killed")
        for k in kids:
            os.kill(int(k), signal.SIGKILL)
for f in fails:
    print("FAIL:", f)
print(f"ORPHAN TESTS: {0 if fails else 1} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
