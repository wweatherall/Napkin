"""Load slack, fixed observation windows, and bounded extensions."""
from subprocess import TimeoutExpired
import unittest
from unittest.mock import Mock, patch

from load_slack import Deadline, factor_for_load


class LoadSlackTests(unittest.TestCase):
    def test_starting_factor(self):
        for load, expected in [(0, 1), (8, 1), (12, 1.5), (16, 2), (40, 4)]:
            with self.subTest(load=load):
                self.assertEqual(factor_for_load(load, 8), expected)

    def test_spike_extends_to_new_total_limit_once(self):
        with (patch("load_slack.run_load", return_value=(8, 1)),
              patch("load_slack.sample", return_value=(16, 2)) as sample,
              patch("load_slack.time.monotonic", side_effect=[0, 9, 10, 10, 20])):
            deadline = Deadline(10)
            self.assertEqual(deadline.remaining(), 1)
            sample.assert_not_called()
            self.assertEqual(deadline.remaining(), 10)
            self.assertEqual(deadline.remaining(), 0)
            sample.assert_called_once()

    def test_blocking_wait_resumes_after_the_deadline_grows(self):
        wait = Mock(side_effect=[TimeoutExpired("test", 10), "done"])
        with (patch("load_slack.run_load", return_value=(8, 1)),
              patch("load_slack.sample", return_value=(16, 2)),
              patch("load_slack.time.monotonic", side_effect=[0, 0, 10, 10])):
            self.assertEqual(Deadline(10).retry(wait), "done")
        self.assertEqual([args[0] for args, _ in wait.call_args_list], [10, 10])

    def test_idle_and_fixed_limits(self):
        for fixed, run, current in [(False, (0, 1), (0, 1)), (True, (16, 2), (32, 4))]:
            with (self.subTest(fixed=fixed),
                  patch("load_slack.run_load", return_value=run),
                  patch("load_slack.sample", return_value=current),
                  patch("load_slack.time.monotonic", side_effect=[0, 10])):
                self.assertEqual(Deadline(10, fixed=fixed).remaining(), 0)


if __name__ == "__main__":
    outcome = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(LoadSlackTests))
    failed = len(outcome.failures) + len(outcome.errors)
    print(f"LOAD SLACK TESTS: {outcome.testsRun - failed} passed, {failed} failed")
    raise SystemExit(not outcome.wasSuccessful())
