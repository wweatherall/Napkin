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
    ANSI_RE,
    CLAUDE_COLOR,
    GEMINI_RAINBOW,
    ICONS,
    IntegratorState,
    SPRITES,
    UNKNOWN,
    WorkshopDisplay,
    cells,
    demo_snapshot,
    load_snapshot,
    make_snapshot,
    render,
    sprite,
    use_colour,
    watcher_sprite,
)
import integrator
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

    def test_every_drawn_line_clears_what_was_after_it(self):
        out = io.StringIO()
        d = WorkshopDisplay(out, width=lambda: 78, height=lambda: 80)
        d.draw_for(demo_snapshot(), 0)
        body = out.getvalue().split('\x1b[H', 1)[1].removesuffix('\x1b[J')
        self.assertTrue(all(line.endswith('\x1b[K') for line in body.split('\n')))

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

    def test_colour_layout_matches_colourless(self):
        snap = demo_snapshot()
        for width in (30, 78, 120):
            for compact in (False, True):
                with self.subTest(width=width, compact=compact):
                    plain = render(snap, width=width, now=10_000, frame=2, compact=compact, color=False)
                    coloured = render(snap, width=width, now=10_000, frame=2, compact=compact, color=True)
                    self.assertIn('\x1b[38;5;', coloured)
                    self.assertNotIn('\x1b', plain)
                    self.assertEqual(ANSI_RE.sub('', coloured), plain)
                    self.assertTrue(all(cells(line) <= width for line in coloured.splitlines()))

    def test_agent_colours_and_gemini_rainbow_motion(self):
        claude_art = '\n'.join(sprite('claude', frame=0, active=True, color=True))
        codex_art = '\n'.join(sprite('codex', frame=0, active=True, color=True))
        gem_active_0 = sprite('gemini', frame=0, active=True, color=True)
        gem_active_2 = sprite('gemini', frame=2, active=True, color=True)
        gem_wait_0 = sprite('gemini', frame=0, active=False, color=True)
        gem_wait_2 = sprite('gemini', frame=2, active=False, color=True)

        self.assertIn(f'\x1b[38;5;{CLAUDE_COLOR}m', claude_art)
        self.assertNotEqual(claude_art, codex_art)
        self.assertIn('\x1b[38;5;255m', codex_art)
        self.assertNotEqual(gem_active_0, gem_active_2)
        self.assertEqual(gem_wait_0, gem_wait_2)
        # Leading Gemini colour is blue, and all four rainbow colours appear.
        wait_codes = [int(m) for m in __import__('re').findall(r'\x1b\[38;5;(\d+)m', ''.join(gem_wait_0))]
        self.assertEqual(wait_codes[0], GEMINI_RAINBOW[0])
        self.assertTrue(set(GEMINI_RAINBOW).issubset(set(wait_codes)))
        name_codes = [int(m) for m in __import__('re').findall(r'\x1b\[38;5;(\d+)m', hopper_workshop._paint('GEMINI', 'gemini', color=True))]
        self.assertEqual(name_codes[:4], list(GEMINI_RAINBOW))

    def test_colour_gating_no_color_term_dumb_and_non_tty(self):
        class FakeStream(io.StringIO):
            def __init__(self, tty):
                super().__init__()
                self._tty = tty
            def isatty(self):
                return self._tty

        with mock.patch.dict(os.environ, {'TERM': 'xterm-256color'}, clear=False):
            os.environ.pop('NO_COLOR', None)
            self.assertTrue(use_colour(FakeStream(True)))
            self.assertFalse(use_colour(FakeStream(False)))

        with mock.patch.dict(os.environ, {'TERM': 'xterm-256color', 'NO_COLOR': '1'}):
            self.assertFalse(use_colour(FakeStream(True)))
            d = WorkshopDisplay(FakeStream(True), width=lambda: 78, height=lambda: 40)
            self.assertFalse(d.color)

        with mock.patch.dict(os.environ, {'TERM': 'dumb'}):
            os.environ.pop('NO_COLOR', None)
            self.assertFalse(use_colour(FakeStream(True)))
            d = WorkshopDisplay(FakeStream(True), width=lambda: 78, height=lambda: 40)
            self.assertFalse(d.color)

        snap = demo_snapshot()
        with mock.patch('sys.stdout', FakeStream(False)):
            self.assertNotIn('\x1b', render(snap, width=78, frame=2))

    def test_job_title_escape_stripped_even_with_colour(self):
        st = {'jobs': {'H1': {'state': 'in progress', 'agent': 'claude',
                              'taken': 9_900, 'title': 'Fix \x1b[2J clear'}}}
        jobs = [{'id': 'H1', 'item': 'Fix \x1b[2J clear', 'kind': 'in progress'}]
        snap = make_snapshot(st, jobs, ['H1'])
        pic = render(snap, width=78, now=10_000, frame=1, color=True)
        self.assertNotIn('\x1b[2J', pic)
        self.assertIn('Fix [2J clear', ANSI_RE.sub('', pic))

    def test_integrator_desk_animation_states(self):
        now = 10_000
        fresh = make_snapshot({}, [], [], integrator=IntegratorState('napkin-73', seen=now - 60, merging=False))
        merging = make_snapshot({}, [], [], integrator=IntegratorState('napkin-73', seen=now - 900, merging=True))
        stale = make_snapshot({}, [], [], integrator=IntegratorState('napkin-73', seen=now - 600, merging=False))
        nobody = make_snapshot({}, [], [], integrator=None)

        self.assertNotEqual(render(fresh, now=now, frame=0), render(fresh, now=now, frame=2))
        self.assertNotEqual(render(merging, now=now, frame=0), render(merging, now=now, frame=2))
        self.assertEqual(render(stale, now=now, frame=0), render(stale, now=now, frame=2))
        self.assertIn('napkin-73', render(stale, now=now, frame=0))
        self.assertNotIn('INTEGRATOR /', render(nobody, now=now, frame=0))
        # Compact mode fits integrator on one line.
        compact_lines = [l for l in render(fresh, width=78, now=now, compact=True).splitlines() if 'INTEGRATOR /' in l]
        self.assertEqual(len(compact_lines), 1)

    def test_watcher_drawn_only_when_running_and_blinks(self):
        with_watcher = make_snapshot({}, [], [], watcher='claude-watch-1')
        no_watcher = make_snapshot({}, [], [], watcher=None)
        pic_open = render(with_watcher, width=78, frame=0)
        pic_blink = render(with_watcher, width=78, frame=15)
        self.assertIn('HOPPER WATCHER', pic_open)
        self.assertIn('claude-watch-1', pic_open)
        self.assertIn('(o o)', pic_open)
        self.assertIn('(- -)', pic_blink)
        self.assertNotIn('HOPPER WATCHER', render(no_watcher, width=78, frame=0))
        self.assertEqual(len(watcher_sprite(frame=0, color=True)), 3)
        compact_lines = [l for l in render(with_watcher, width=78, compact=True).splitlines() if 'WATCHER /' in l]
        self.assertEqual(len(compact_lines), 1)

    def test_demo_has_integrator_and_watcher_and_broken_records_safe(self):
        demo = demo_snapshot()
        pic = render(demo, width=78)
        self.assertIn('INTEGRATOR /', pic)
        self.assertIn('HOPPER WATCHER', pic)

        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['git', 'init', '-q', tmp], check=True)
            with open(os.path.join(tmp, 'BOARD.md'), 'w', encoding='utf-8') as f:
                f.write('# Board\n\nOrder:\n- Pace: one at a time\n\n## Ready\n\n')
            with open(job.state_path(tmp), 'w', encoding='utf-8') as f:
                json.dump({'jobs': {}, 'launched': {}, 'events': []}, f)
            with open(integrator.lock_path(tmp), 'w', encoding='utf-8') as f:
                f.write('{broken json')
            with open(job.watcher_path(tmp), 'w', encoding='utf-8') as f:
                f.write('{broken json')
            snap = load_snapshot(tmp)
            self.assertIsNone(snap.integrator)
            self.assertIsNone(snap.watcher)
            rendered = render(snap, width=78)
            self.assertIn("INTEGRATOR'S DESK", rendered)
            self.assertNotIn('HOPPER WATCHER', rendered)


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
