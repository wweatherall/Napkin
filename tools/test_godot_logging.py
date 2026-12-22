"""Check that Godot's test launches leave the app log alone and keep reporting script errors."""
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest

from load_slack import Deadline, run_with_timeout

ROOT = Path(__file__).resolve().parents[1]
PROBE = '''extends SceneTree

func _initialize() -> void:
    print("PROBE TESTS: 1 passed, 0 failed")
    quit()
'''


class GodotLoggingTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(os.environ.get("TESTDIR") or ROOT / "scratch").resolve()
        scratch.mkdir(parents=True, exist_ok=True)
        folder = tempfile.TemporaryDirectory(prefix="godot logging ", dir=scratch)
        self.addCleanup(folder.cleanup)
        self.tree = Path(folder.name)
        self.viewport = self.tree / "viewport"
        self.viewport.mkdir()
        tools = self.tree / "tools"
        tools.mkdir()
        for name in ("parsecheck.sh", "featuretest.sh", "gate.sh"):
            shutil.copy2(ROOT / "tools" / name, tools / name)

        self.profile_log = (self.tree / "Library/Application Support/Godot/app_userdata/"
                            "Napkin H228 fixture/logs/godot.log")
        self.profile_log.parent.mkdir(parents=True)
        self.profile_log.write_text("app log sentinel\n")
        self.env = dict(os.environ, HOME=str(self.tree), CFFIXED_USER_HOME=str(self.tree),
                        TMPDIR=str(self.tree))
        (self.viewport / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="Napkin H228 fixture"\n'
        )
        self.script = self.viewport / "test_probe.gd"
        self.script.write_text(PROBE)

    def run_tool(self, command, *args):
        return run_with_timeout(
            [f"tools/{command}.sh", *args], cwd=self.tree, env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20,
        )

    def assert_logging_isolated(self):
        self.assertFalse((self.viewport / "override.cfg").exists())
        self.assertEqual(self.profile_log.read_text(), "app log sentinel\n")
        self.assertEqual(list(self.profile_log.parent.iterdir()), [self.profile_log])

    def test_parallel_parse_leaves_app_log_alone_on_success(self):
        (self.viewport / "other.gd").write_text("extends Node\n")
        run = self.run_tool("parsecheck", "--per-script")
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assert_logging_isolated()

    def check_broken_script(self, *args):
        self.script.write_text("extends SceneTree\nfunc broken(:\n")
        run = self.run_tool("parsecheck", *args)
        self.assertEqual(run.returncode, 1, run.stdout)
        self.assertIn("PARSE viewport/test_probe.gd:", run.stdout)
        self.assertRegex(run.stdout, r"SCRIPT ERROR|Parse Error")
        self.assert_logging_isolated()

    def test_parallel_parse_reports_a_broken_script_without_leaving_an_override(self):
        self.check_broken_script("--per-script")

    def test_batched_parse_reports_a_broken_script_without_leaving_an_override(self):
        self.check_broken_script("--batched")

    def test_feature_runner_keeps_stdout_and_stderr_while_isolating_the_log(self):
        self.script.write_text(PROBE.replace('    quit()', '    printerr("PROBE STDERR")\n    quit()'))
        out = self.tree / "feature output"
        run = self.run_tool("featuretest", out.name)
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertIn("PROBE TESTS: 1 passed, 0 failed", run.stdout)
        self.assertIn("PROBE STDERR", (out / "viewport-probe.log").read_text())
        self.assertTrue((out / "viewport-probe" / "engine.log").is_file())
        self.assert_logging_isolated()

    def test_interrupted_batched_parse_leaves_no_override(self):
        # A top-level initializer runs when the batched parser loads the script.
        # Use a marker to stop the group while Godot is still running.
        self.script.write_text('''extends SceneTree

static var started := mark_started()

static func mark_started() -> bool:
    var marker := FileAccess.open("res://started", FileAccess.WRITE)
    marker.close()
    OS.delay_msec(60000)
    return true
''')
        marker = self.viewport / "started"
        with subprocess.Popen(
            ["tools/parsecheck.sh", "--batched"], cwd=self.tree, env=self.env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
        ) as run:
            try:
                deadline = Deadline(15)
                while not marker.exists() and run.poll() is None and deadline.remaining():
                    time.sleep(0.02)
                self.assertTrue(marker.exists(), "Godot did not reach the blocking initializer")
                self.assertIsNone(run.poll())
            finally:
                if run.poll() is None:
                    os.killpg(run.pid, signal.SIGTERM)
                Deadline(5).retry(run.wait)
        self.assert_logging_isolated()


if __name__ == "__main__":
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(GodotLoggingTests)
    )
    failed = len(result.failures) + len(result.errors)
    print(f"GODOT LOGGING TESTS: {result.testsRun - failed} passed, {failed} failed")
    raise SystemExit(bool(failed))
