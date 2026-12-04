"""Measure packed app hello and exercise the source window's fallback against a real older worker."""
import json
import os
from pathlib import Path
import re
import shutil
import socket
import statistics
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "dist/Napkin.app/Contents/MacOS/Napkin"
GODOT = Path("/Applications/Godot.app/Contents/MacOS/Godot")
FREECAD = Path("/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")
OLD_REF = "1f0aaf1"
HELLO = re.compile(r"NAPKIN hello received \((\d+) ms after launch\)")
WORKER = re.compile(r"NAPKIN worker pid \d+ on port (\d+):")
PROTOCOL = int(re.search(r"^PROTOCOL_VERSION = (\d+)", (ROOT / "worker/serve.py").read_text(), re.M)[1])


def ask(port, cmd="hello"):
    with socket.create_connection(("127.0.0.1", port), timeout=3) as connection:
        connection.sendall(json.dumps({"cmd": cmd}).encode() + b"\n")
        with connection.makefile("rb") as source:
            return json.loads(source.readline())


def wait_for(process, check):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if result := check():
            return result
        if process.poll() is not None:
            break
        time.sleep(0.025)
    raise RuntimeError(f"startup check failed for process {process.pid} (status {process.poll()})")


def stop(process):
    if process.poll() is None:
        process.terminate()
    process.wait(timeout=5)


def measure_app(scratch):
    samples = []
    for run in range(1, 6):
        folder = scratch / f"app-{run}"
        folder.mkdir()
        log = folder / "viewport.log"
        with (folder / "console.log").open("w") as output:
            subprocess.run([
                APP, "--log-file", log, "--", "--quicktest", "--quick-lane=0",
                f"--model={folder / 'sample.FCStd'}", f"--out={folder}",
                f"--worker-log={folder / 'worker.log'}",
            ], stdout=output, stderr=output, check=True, timeout=35)
        samples.append(int(HELLO.search(log.read_text())[1]))
    subprocess.run(["codesign", "--verify", APP.parents[2]], check=True)
    print(f"Packed app, five launches with a fresh worker: {samples} ms, median {statistics.median(samples)} ms", flush=True)


def check_old_worker(scratch):
    old = scratch / "old"
    old.mkdir()
    archive = subprocess.check_output(["git", "archive", OLD_REF, "worker", "shared_facts.json"], cwd=ROOT)
    subprocess.run(["tar", "-xf", "-", "-C", old], input=archive, check=True)

    source = scratch / "source"
    viewport = source / "viewport"
    shutil.copytree(ROOT / "viewport", viewport, ignore=shutil.ignore_patterns(".godot"))
    (source / "worker").symlink_to(ROOT / "worker", target_is_directory=True)
    (source / "materials").symlink_to(ROOT / "materials", target_is_directory=True)
    # Godot sanitizes relative directory components in custom user directories.
    # Point a disposable profile name at the worktree so settings stay with the probe.
    (source / "profile").mkdir()
    profile = Path.home() / "Library/Application Support" / f"Napkin-{scratch.name}"
    (viewport / "override.cfg").write_text(
        '[application]\nconfig/use_custom_user_dir=true\n'
        f'config/custom_user_dir_name="{profile.name}"\n'
    )
    port_file = old / "port"
    profile.symlink_to(source / "profile", target_is_directory=True)
    try:
        with (old / "worker.log").open("w") as output:
            prior = subprocess.Popen([
                FREECAD, "-u", old / "user.cfg", "-s", old / "system.cfg", old / "worker/replay.py",
            ], env={**os.environ, "SERVE_PORT": "0", "SERVE_PORT_FILE": str(port_file), "SERVE_IDLE_EXIT": "60"},
                stdout=output, stderr=output)
            try:
                port = wait_for(prior, lambda: int(port_file.read_text()) if port_file.exists() else None)
                reply = ask(port)
                assert reply["protocol"] == 27 and "facts" not in reply, reply
                check_fallback(source, port)
            finally:
                stop(prior)
    finally:
        profile.unlink()


def check_fallback(source, old_port):
    log = source / "viewport.log"
    with (source / "console.log").open("w") as output:
        window = subprocess.Popen([
            GODOT, "--path", source / "viewport", "--log-file", log, "--",
            f"--shared-port={old_port}", f"--model={source / 'sample.FCStd'}",
            f"--out={source / 'out'}", f"--worker-log={source / 'worker.log'}",
        ], stdout=output, stderr=output)
        private_port = None
        try:
            def received_hello():
                if log.exists():
                    lines = log.read_text()
                    if HELLO.search(lines):
                        return lines
                return None

            lines = wait_for(window, received_hello)
            private_port = int(WORKER.search(lines)[1])
            assert re.search(rf"the worker on port {old_port} speaks protocol 27(?:\.0)?, this window {PROTOCOL}\b", lines), lines
            assert private_port != old_port
            reply = ask(private_port)
            assert reply["protocol"] == PROTOCOL and reply["facts"]["display_formats"], reply
            assert (source / "profile/settings.cfg").is_file()
            print(f"Protocol 27 fallback: window received facts from its private worker after {HELLO.search(lines)[1]} ms",
                  flush=True)
        finally:
            stop(window)
            if private_port is not None:
                try:
                    ask(private_port, "quit")
                except OSError:
                    pass


if __name__ == "__main__":
    (ROOT / "scratch").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="hello-startup-", dir=ROOT / "scratch"))
    print(f"Startup logs: {folder}", flush=True)
    measure_app(folder)
    check_old_worker(folder)
