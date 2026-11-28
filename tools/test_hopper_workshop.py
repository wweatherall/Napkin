#!/usr/bin/env python3
"""Tests for tools/hopper_workshop.py and its integration in tools/job.py and tools/SHOW_THE_HOPPER.py (H213)."""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import hopper_workshop
from hopper_workshop import (
    ICONS,
    SPRITES,
    UNKNOWN,
    WorkshopDisplay,
    cells,
    demo_snapshot,
    make_snapshot,
    render,
    sprite,
)
import job


class WorkshopTests(unittest.TestCase):
    def test_sprite_animation_and_waiting(self):
        for agent in ('claude', 'gemini', 'codex'):
            self.assertEqual(len(sprite(agent)), 5)
            self.assertTrue(all(len(row) == 9 for row in sprite(agent)))
            self.assertGreater(len({sprite(agent, f, True) for f in range(8)}), 1)
            self.assertEqual(len({sprite(agent, f, False) for f in range(8)}), 1)
        self.assertEqual(len({sprite(a) for a in SPRITES}), 3)

    def test_unknown_agent_gets_plain_sprite(self):
        expected = tuple(s.ljust(9) for s in UNKNOWN)
        for unknown in ('unknown', 'bot', '', None):
            self.assertEqual(sprite(unknown, frame=0, active=False), expected)
            self.assertEqual(sprite(unknown, frame=3, active=True), expected)
            self.assertNotIn(str(unknown).lower(), ICONS)

    def test_widths(self):
        snap = demo_snapshot()
        for width in range(1, 241):
            with self.subTest(width=width):
                for compact in (False, True):
                    pic = render(snap, width=width, frame=3, compact=compact)
                    self.assertTrue(all(cells(line) <= width for line in pic.splitlines()))
        narrow = render(snap, width=78)
        wide = render(snap, width=120)
        self.assertFalse(any('WORKBENCH' in l and 'QUESTIONS' in l for l in narrow.splitlines()))
        self.assertTrue(any('WORKBENCH' in l and 'QUESTIONS' in l for l in wide.splitlines()))

    def test_queue_and_desk(self):
        st = {'jobs': {'H1': {'state': 'done', 'branch': 'base'},
                       'H2': {'state': 'done', 'base': 'base'},
                       'H3': {'state': 'returned'},
                       'H4': {'state': 'waiting', 'agent': 'codex'},
                       'H5': {'state': 'merged', 'merged': 42}},
              'launched': {'H6': {'agent': 'claude'}}}
        jobs = [{'id': f'H{i}', 'item': 'Title', 'kind': 'ready'} for i in range(1, 8)]
        snap = make_snapshot(st, jobs, ['H2', 'H1'])
        self.assertEqual([x[0] for x in snap.done], ['H1', 'H2'])
        self.assertEqual([x[0] for x in snap.queued], ['H3', 'H7'])
        self.assertEqual(snap.queued[0][2], 'returned')
        self.assertEqual(snap.launching[0][0], 'H6')
        self.assertEqual(snap.waiting[0][0], 'H4')
        self.assertEqual(snap.last_merged, 'H5')

    def test_odd_queue_states(self):
        st = {
            'jobs': {
                'H1': {'state': 'in progress', 'taken': 9_900},  # no agent
                'H2': {'state': 'waiting', 'since': 9_950, 'question': 'Need help'},  # no agent
                'H3': {'state': 'returned'},
                'H4': {'state': 'done', 'branch': 'gemini/h4-base'},  # no agent, base
                'H5': {'state': 'done', 'agent': 'codex', 'branch': 'codex/h5-top', 'base': 'gemini/h4-base'},
            },
            'launched': {'H6': {}},  # no agent
        }
        jobs = [
            {'id': 'H3', 'item': 'Returned job', 'kind': 'ready'},
            {'id': 'H4', 'item': 'Base job', 'kind': 'answered'},
            {'id': 'H5', 'item': 'Stacked job', 'kind': 'answered'},
        ]
        snap = make_snapshot(st, jobs, ['H5', 'H4', 'H3'])
        self.assertEqual([x[0] for x in snap.done], ['H4', 'H5'])
        for width in (12, 40, 78, 100, 120):
            for compact in (False, True):
                pic = render(snap, width=width, now=10_000, frame=2, compact=compact)
                self.assertTrue(all(cells(l) <= width for l in pic.splitlines()))
                if width >= 40:
                    self.assertIn('returned', pic)

    def test_long_unicode_and_escape(self):
        st = {'jobs': {'H1': {'state': 'waiting', 'agent': 'codex',
                              'question': '界' * 100 + '\x1b[2J' + 'long question'}}}
        s = make_snapshot(st, [], [])
        for width in (12, 20, 40, 78, 101):
            pic = render(s, width=width)
            self.assertNotIn('\x1b', pic)
            self.assertTrue(all(cells(l) <= width for l in pic.splitlines()))

    def test_cached_animation_and_timing(self):
        class Clock:
            t = 0
            def now(self): return self.t
            def sleep(self, seconds): self.t += seconds
        c = Clock()
        output = io.StringIO()
        display = WorkshopDisplay(output, width=lambda: 78, height=lambda: 80,
                                  monotonic=c.now, sleep=c.sleep)
        display.animate = True
        display.draw_for(demo_snapshot(), 20, now=10_000)
        self.assertEqual(c.t, 20)
        self.assertGreater(output.getvalue().count('\x1b[H'), 5)
        self.assertTrue(all(len(p.splitlines()) <= 80 for p in output.getvalue().split('\x1b[H')))

    def test_small_terminal(self):
        out = io.StringIO()
        d = WorkshopDisplay(out, width=lambda: 40, height=lambda: 12)
        d.draw_for(demo_snapshot(), 0)
        self.assertLessEqual(len(out.getvalue().splitlines()), 12)
        self.assertIn('more lines', out.getvalue())

    def test_empty_static(self):
        s = make_snapshot({}, [], [])
        self.assertEqual(render(s, now=1, frame=0), render(s, now=1, frame=25))

    def test_show_the_hopper_non_tty_and_plain(self):
        repo_root = os.path.dirname(HERE)
        for extra in ([], ['--plain']):
            proc = subprocess.run(
                [sys.executable, os.path.join(HERE, 'SHOW_THE_HOPPER.py'), *extra],
                cwd=repo_root,
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertNotIn('\x1b', proc.stdout)
            self.assertIn('HOPPER', proc.stdout)
            self.assertIn("INTEGRATOR'S DESK", proc.stdout)

    def test_hopper_tty_workshop_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            # A real repository: with an empty .git, git walks up from TMPDIR (inside the checkout) to the live queue.
            subprocess.run(['git', 'init', '-q', tmp], check=True)
            self.assertEqual(os.path.realpath(tmp), job.main_root(tmp))
            with open(os.path.join(tmp, 'BOARD.md'), 'w', encoding='utf-8') as f:
                f.write('# Board\n\nOrder:\n- Pace: one at a time\n\n## Ready\n\n')
            with open(job.state_path(tmp), 'w', encoding='utf-8') as f:
                json.dump({'jobs': {}, 'launched': {}, 'events': []}, f)

            class StopLoop(BaseException):
                pass

            sleep_calls = []

            def fake_sleep(secs):
                sleep_calls.append(secs)
                if len(sleep_calls) >= 2:
                    raise StopLoop()

            # Clean up unused mock block and run without patching builtins.print so `out is print` is genuinely True.
            stdout_buf = io.StringIO()
            stdout_buf.isatty = lambda: True
            sleep_calls.clear()
            with mock.patch('sys.stdout', stdout_buf), \
                 mock.patch.dict(os.environ, {'TERM': 'xterm-256color', 'HOPPER_NO_ANIMATION': '1'}), \
                 mock.patch.object(job, 'main_root', return_value=tmp), \
                 mock.patch.object(job, '_claim_hopper_pid', return_value=None), \
                 mock.patch.object(job, '_release_hopper_pid'), \
                 mock.patch.object(job, '_stop_requested', return_value=None), \
                 mock.patch.object(job, 'hopper_step', return_value=('idle', 0, '', None)), \
                 mock.patch.object(job, 'hopper_has_work', return_value=False), \
                 mock.patch.object(job.KeepAwake, 'start'), \
                 mock.patch.object(job.KeepAwake, 'follow'), \
                 mock.patch.object(job.KeepAwake, 'stop'):
                try:
                    job.hopper(tmp, forever=True, poll=0.5, sleep=fake_sleep, now=10_000,
                               launcher=lambda a: 0)   # a fake launcher: no real watcher window (P81)
                except StopLoop:
                    pass
            self.assertIn('NAPKIN / HOPPER', stdout_buf.getvalue())
            self.assertGreaterEqual(len(sleep_calls), 2)

            # 2. Drawing error falls back to plain picture for that poll with one log line, never stopping.
            fallback_buf = io.StringIO()
            fallback_buf.isatty = lambda: True
            sleep_calls.clear()
            steps = []

            def fake_step(*args, **kwargs):
                steps.append(len(steps))
                return ('idle', 0, '', None)

            with mock.patch('sys.stdout', fallback_buf), \
                 mock.patch.dict(os.environ, {'TERM': 'xterm-256color', 'HOPPER_NO_ANIMATION': '1'}), \
                 mock.patch.object(job, 'main_root', return_value=tmp), \
                 mock.patch.object(job, '_claim_hopper_pid', return_value=None), \
                 mock.patch.object(job, '_release_hopper_pid'), \
                 mock.patch.object(job, '_stop_requested', return_value=None), \
                 mock.patch.object(job, 'hopper_step', side_effect=fake_step), \
                 mock.patch.object(job, 'hopper_has_work', return_value=False), \
                 mock.patch.object(job.KeepAwake, 'start'), \
                 mock.patch.object(job.KeepAwake, 'follow'), \
                 mock.patch.object(job.KeepAwake, 'stop'), \
                 mock.patch.object(hopper_workshop, 'load_snapshot', side_effect=RuntimeError('bad queue')):
                try:
                    job.hopper(tmp, forever=True, poll=0.5, sleep=fake_sleep, now=10_000,
                               launcher=lambda a: 0)   # a fake launcher: no real watcher window (P81)
                except StopLoop:
                    pass
            out_text = fallback_buf.getvalue()
            self.assertEqual(len(steps), 2)
            self.assertIn('workshop draw error (RuntimeError: bad queue)', out_text)
            self.assertIn("INTEGRATOR'S DESK", out_text)


def main():
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(WorkshopTests)
    passed = 0
    failed = 0
    for test in suite:
        result = unittest.TestResult()
        test.run(result)
        name = test._testMethodName
        if result.wasSuccessful():
            passed += 1
            print(f"PASS: {name}")
        else:
            failed += 1
            err = result.failures or result.errors
            detail = err[0][1].splitlines()[-1] if err else ""
            print(f"FAIL: {name} ({detail})")
    print(f"HOPPER WORKSHOP TESTS: {passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
