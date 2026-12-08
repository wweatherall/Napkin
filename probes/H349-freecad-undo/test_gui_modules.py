"""Run FreeCAD GUI unit test modules one by one with a per-module timeout in an isolated user dir."""

import os
import re
import shutil
import subprocess
import sys
import time

MODULES = [
    "TestDocument",
    "MeshTestsGui",
    "TestDraftGui",
    "TestWorkbench",
    "TestMenu",
    "TestGuiDocument",
    "TestGuiRecompute",
    "TestPySideUic",
    "TestTreeSelection",
    "TestView3DFramebufferCapture",
    "TestGroupVisibilityRestoreGui",
    "TestGraphicsViewWrapping",
    "TestMDIView",
    "TestRubberbandSelection",
    "TestSelectionVisual",
    "TestCornerAxisCrossVisual",
    "TestCoinNodeSnapshots",
    "TestViewProviderLink",
    "TestFemGui",
    "TestSpreadsheetGui",
    "TestTechDrawGui",
    "TestAssemblyGui",
    "TestSketcherGui",
    "TestOpenSCADGui",
    "TestCAMGui",
    "TestArchGui",
    "TestPartDesignGui",
    "TestPartDesignPatternLabelsGui",
    "TestPartGui",
    "TestImportGui",
    "TestMaterialsGui",
]

SCRATCH = "/Users/Will/fc-scratch"
PIXI = f"{SCRATCH}/pixi/bin/pixi"
MANIFEST = f"{SCRATCH}/src/pixi.toml"
TIMEOUT = 120


def run_one(label: str, fc_bin: str, mod: str) -> tuple[str, str, float, str]:
    iso = f"{SCRATCH}/iso-mod-{label}"
    shutil.rmtree(iso, ignore_errors=True)
    os.makedirs(iso, exist_ok=True)
    log_path = f"{SCRATCH}/logs/{label}-gui-{mod}.log"
    env = os.environ.copy()
    env["PIXI_CACHE_DIR"] = f"{SCRATCH}/pixi-cache"
    env["HOME"] = iso
    env["FREECAD_USER_HOME"] = iso
    cmd = [PIXI, "run", "--manifest-path", MANIFEST, fc_bin, "-t", mod]
    t0 = time.time()
    try:
        p = subprocess.run(
            cmd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=TIMEOUT,
            text=True,
            errors="replace",
        )
        dt = time.time() - t0
        out = p.stdout
        with open(log_path, "w") as f:
            f.write(out)
        m_ran = re.findall(r"Ran (\d+) tests? in [\d.]+s", out)
        ran = m_ran[-1] if m_ran else "?"
        status = "OK" if p.returncode == 0 else f"FAIL(rc={p.returncode})"
        m_fail = re.findall(r"^(?:OK|FAILED).*", out, re.M)
        detail = m_fail[-1].strip() if m_fail else ""
        return (status, ran, dt, detail)
    except subprocess.TimeoutExpired as e:
        dt = time.time() - t0
        out = (
            (e.stdout or b"").decode("utf-8", "replace")
            if isinstance(e.stdout, bytes)
            else (e.stdout or "")
        )
        with open(log_path, "w") as f:
            f.write(out)
        subprocess.run(["pkill", "-9", "-f", fc_bin], stderr=subprocess.DEVNULL)
        return ("TIMEOUT", "?", dt, f"timed out after {TIMEOUT}s")


def main() -> None:
    label = sys.argv[1]
    fc_bin = sys.argv[2] if len(sys.argv) > 2 else f"{SCRATCH}/build-{label}/bin/FreeCAD"
    os.makedirs(f"{SCRATCH}/logs", exist_ok=True)
    lines = []
    for mod in MODULES:
        status, ran, dt, detail = run_one(label, fc_bin, mod)
        line = f"{mod:34s} {status:12s} ran={ran:4s} {dt:5.1f}s  {detail}"
        print(line, flush=True)
        lines.append(line)
    with open(f"{SCRATCH}/logs/{label}-gui-summary.txt", "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
