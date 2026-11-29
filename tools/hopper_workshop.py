#!/usr/bin/env python3
"""Responsive ASCII view of Napkin's Hopper. No queue writes or AI calls."""
from dataclasses import dataclass
import argparse
import os
import re
import shutil
import sys
import time
import unicodedata

FRAME_SECONDS = 0.25

# Each sprite occupies a fixed 9 x 5 cell. The identity never changes.
# Only a recorded in-progress job uses the animated frames.
SPRITES = {
    'claude': (
        ('  \\ | /', '   \\|/', '  --o--', '   /|\\', '  / | \\'),
        ('   .|.', '  --|--', '  ( o )', '  --|--', '   `|\''),
        ('  / | \\', '   /|\\', '  --o--', '   \\|/', '  \\ | /'),
        ('   \\ /', '  .   .', '  --o--', '  `   \'', '   / \\'),
    ),
    'gemini': (
        ('   /\\', '  /  \\', ' <>  <>', '  \\  /', '   \\/'),
        ('    ^', '   /\\', '  <><>', '   \\/', '    v'),
        ('   /\\', '  /  \\', ' <>  <>', '  \\  /', '   \\/'),
        ('   /\\', ' /    \\', '<>    <>', ' \\    /', '   \\/'),
    ),
    'codex': (
        ('   __', ' /_  \\_', '/  /\\_ \\', '\\_/  / /', '  \\_/_/'),
        ('   __', ' /_  \\_', '/  /o_ \\', '\\_/  / /', '  \\_/_/'),
        ('   __', ' /o  \\_', '/  /\\_ \\', '\\_/  / /', '  \\_/_/'),
        ('   __', ' /_  \\_', '/  /\\_ \\', '\\_/  o /', '  \\_/_/'),
    ),
}
ICONS = {'claude': '*', 'gemini': '<>', 'codex': '@'}
UNKNOWN = ('', '  .---.', '  | ? |', '  `---\'', '')
WATCHER_FRAMES = (
    ('  .---.', ' |(o o)|', '  `---\''),
    ('  .---.', ' |(- -)|', '  `---\''),
)

ANSI_RE = re.compile(r'\x1b\[[0-9;]*m')
RESET = '\x1b[0m'
CLAUDE_COLOR = 208
CODEX_GREYS = (246, 250, 255, 250)
GEMINI_RAINBOW = (39, 196, 220, 40)  # blue, red, yellow, green
INTEGRATOR_ACTIVE_SECONDS = 300


def use_colour(stream=None):
    stream = sys.stdout if stream is None else stream
    if os.environ.get('NO_COLOR') or os.environ.get('TERM') == 'dumb':
        return False
    return bool(stream is not None and hasattr(stream, 'isatty') and stream.isatty())


def _paint(text, agent, *, frame=0, active=False, row=0, color=False):
    if not color or not text or not text.strip():
        return text
    who = str(agent).lower()
    if who == 'claude':
        lead = len(text) - len(text.lstrip(' '))
        trail = len(text) - len(text.rstrip(' '))
        core = text[lead:len(text) - trail if trail else None]
        return text[:lead] + f'\x1b[38;5;{CLAUDE_COLOR}m{core}{RESET}' + (text[len(text) - trail:] if trail else '')
    if who == 'codex':
        out = []
        for col, ch in enumerate(text):
            if ch == ' ':
                out.append(ch)
            else:
                code = 255 if ch == 'o' else CODEX_GREYS[(col + row) % len(CODEX_GREYS)]
                out.append(f'\x1b[38;5;{code}m{ch}{RESET}')
        return ''.join(out)
    if who == 'gemini':
        step = (frame // 2) if active else 0
        out = []
        idx = 0
        for col, ch in enumerate(text):
            if ch == ' ':
                out.append(ch)
            else:
                code = GEMINI_RAINBOW[(idx + row - step) % len(GEMINI_RAINBOW)]
                out.append(f'\x1b[38;5;{code}m{ch}{RESET}')
                idx += 1
        return ''.join(out)
    return text


def sprite(agent, frame=0, active=False, color=False):
    frames = SPRITES.get(str(agent).lower(), (UNKNOWN,))
    rows = tuple(s.ljust(9) for s in frames[(frame // 2 if active else 0) % len(frames)])
    if not color:
        return rows
    return tuple(_paint(s, agent, frame=frame, active=active, row=i, color=True) for i, s in enumerate(rows))


def watcher_sprite(frame=0, color=False):
    blinking = (frame % 16) in (14, 15)
    rows = tuple(s.ljust(9) for s in WATCHER_FRAMES[1 if blinking else 0])
    if not color:
        return rows
    return tuple(_paint(s, 'claude', color=True) for s in rows)


def _clean(value):
    # Prevent job titles/questions from injecting terminal escape sequences.
    return ' '.join(''.join(c if not unicodedata.category(c).startswith('C') else ' '
                            for c in str(value or '')).split())


def cells(s):
    s = ANSI_RE.sub('', s)
    return sum(0 if unicodedata.combining(c) else
               2 if unicodedata.east_asian_width(c) in ('W', 'F') else 1 for c in s)


def _ansi_tokens(s):
    pos = 0
    for m in ANSI_RE.finditer(s):
        if m.start() > pos:
            for ch in s[pos:m.start()]:
                yield ch, False
        yield m.group(0), True
        pos = m.end()
    if pos < len(s):
        for ch in s[pos:]:
            yield ch, False


def fit(value, width, *, ellipsis=True):
    """Clip and pad to terminal columns (not Python character count)."""
    width = max(0, width)
    s = str(value)
    if cells(s) > width:
        marker = '...' if ellipsis and width >= 4 else ''
        limit = width - len(marker)
        out = ''
        used = 0
        has_ansi = False
        for tok, is_ansi in _ansi_tokens(s):
            if is_ansi:
                out += tok
                has_ansi = True
                continue
            n = cells(tok)
            if used + n > limit:
                break
            out += tok
            used += n
        if has_ansi and not out.endswith(RESET):
            out += RESET
        s = out + marker
    return s + ' ' * (width - cells(s))


def center(s, width):
    s = fit(s, min(width, cells(s))).rstrip()
    left = max(0, (width - cells(s)) // 2)
    return ' ' * left + fit(s, width - left)


def wrap(value, width):
    """Word wrap, with hard breaks for exceptionally long tokens."""
    value = _clean(value)
    if width <= 0:
        return ['']
    lines = []
    while cells(value) > width:
        piece = fit(value, width, ellipsis=False).rstrip()
        if not piece:  # A wide glyph cannot fit a one-column display.
            piece = value[0]
        cut = len(piece)
        if cut < len(value) and value[cut] != ' ' and ' ' in piece:
            cut = piece.rfind(' ')
        lines.append(fit(value[:cut].rstrip(), width).rstrip())
        value = value[cut:].lstrip()
    return lines + [value]


def duration(seconds):
    mins = max(0, int(seconds)) // 60
    return f'{mins // 60}h{mins % 60:02}m' if mins >= 60 else f'{mins}m'


def panel(title, body, width):
    inside = width - 4
    label = ' ' + title + ' '
    label = fit(label, min(width - 2, cells(label))).strip()
    label = f' {label} ' if cells(label) + 2 <= width - 2 else label
    gap = width - 2 - cells(label)
    return ['+' + '-' * (gap // 2) + label + '-' * (gap - gap // 2) + '+',
            *['| ' + fit(row, inside) + ' |' for row in body or ['(empty)']],
            '+' + '-' * (width - 2) + '+']


def side_by_side(left, right, lw, rw, gap=2):
    height = max(len(left), len(right))
    def pad(rows, width):
        return rows[:-1] + ['| ' + ' ' * (width - 4) + ' |'] * (height - len(rows)) + rows[-1:]
    return [a + ' ' * gap + b for a, b in zip(pad(left, lw), pad(right, rw))]


@dataclass(frozen=True)
class IntegratorState:
    holder: str
    seen: float = None
    merging: bool = False


@dataclass(frozen=True)
class Snapshot:
    queued: tuple
    launching: tuple
    working: tuple
    waiting: tuple
    done: tuple
    last_merged: str
    integrator: object = None
    watcher: object = None


def _normalize_integrator(integrator):
    if integrator is None:
        return None
    if isinstance(integrator, IntegratorState):
        return integrator if integrator.holder else None
    if isinstance(integrator, dict):
        holder = _clean(integrator.get('holder'))
        if not holder:
            return None
        return IntegratorState(holder=holder, seen=integrator.get('seen'), merging=bool(integrator.get('merging')))
    return None


def _normalize_watcher(watcher):
    if not watcher:
        return None
    if isinstance(watcher, dict):
        session = _clean(watcher.get('session'))
        return session or None
    return _clean(watcher) or None


def make_snapshot(st, resolved_jobs, order, *, integrator=None, watcher=None):
    """Build a display-only view from already dependency-resolved queue data."""
    states = st.get('jobs', {})
    ranks = {jid: i for i, jid in enumerate(order)}
    titles = {j['id']: j.get('item', '') for j in resolved_jobs}
    def sort_key(jid):
        return ranks.get(jid, len(ranks)), jid
    def item(jid, entry):
        return (jid, {**entry, 'title': titles.get(jid) or entry.get('branch', '')})
    held = ('in progress', 'waiting', 'done', 'merged')
    launches = [(jid, dict(j)) for jid, j in st.get('launched', {}).items()
                if states.get(jid, {}).get('state') not in held]
    launch_ids = {jid for jid, _ in launches}
    queued = []
    for j in sorted(resolved_jobs, key=lambda j: sort_key(j['id'])):
        jid = j['id']
        state = states.get(jid, {}).get('state')
        if state in held or jid in launch_ids:
            continue
        tag = 'returned' if state == 'returned' else (
            'wait ' + str(j['waits']) if j.get('kind') == 'queued' and j.get('waits') else '')
        queued.append((jid, j.get('item', ''), tag))
    def group(state):
        return tuple(sorted((item(jid, j) for jid, j in states.items() if j.get('state') == state),
                            key=lambda pair: (pair[1].get('since' if state == 'waiting' else 'taken')
                                              or pair[1].get('taken') or 0, pair[0])))
    # Same base-before-stacked ordering as hopper_picture._batch_order_done.
    done = {jid: j for jid, j in states.items() if j.get('state') == 'done'}
    by_branch = {j['branch']: jid for jid, j in done.items() if j.get('branch')}
    pending = set(done)
    ordered_done = []
    while pending:
        ready = [jid for jid in pending if by_branch.get(done[jid].get('base')) not in pending]
        jid = min(ready or pending, key=sort_key)
        ordered_done.append(item(jid, done[jid]))
        pending.remove(jid)
    merged = [(j.get('merged') or 0, jid) for jid, j in states.items() if j.get('state') == 'merged']
    last = max(merged)[1] if merged else next((e['job'] for e in reversed(st.get('events', []))
                                               if e.get('kind') == 'merged' and e.get('job')), '')
    return Snapshot(tuple(queued), tuple(launches), group('in progress'), group('waiting'),
                    tuple(ordered_done), last, _normalize_integrator(integrator), _normalize_watcher(watcher))


def _load_integrator(root):
    try:
        import integrator
        lock_file = integrator.lock_path(root)
        lock = integrator.read(lock_file)
    except Exception:
        return None
    if not isinstance(lock, dict):
        return None
    holder = _clean(lock.get('holder'))
    if not holder:
        return None
    seen_ts = None
    seen = lock.get('seen')
    if isinstance(seen, str) and seen.strip():
        try:
            seen_ts = time.mktime(time.strptime(seen.strip(), '%Y-%m-%d %H:%M'))
        except ValueError:
            seen_ts = None
    try:
        merging = os.path.exists(os.path.join(os.path.dirname(lock_file), 'MERGE_HEAD'))
    except OSError:
        merging = False
    return IntegratorState(holder=holder, seen=seen_ts, merging=merging)


def _load_watcher(root, job_mod):
    try:
        rec = job_mod.live_watcher(root)
    except Exception:
        return None
    if not isinstance(rec, dict):
        return None
    return _clean(rec.get('session')) or None


def load_snapshot(root):
    import job  # lazy: the dispatcher itself imports this renderer
    jobs, order = job.main_view(root)
    st = job.read_state(job.state_path(root))
    resolved = job.resolve_dependencies(jobs, st)
    # Match the original queue's fallback ordering for jobs not on BOARD.md.
    sorted_jobs = job.ordered(resolved, order)
    complete_order = list(dict.fromkeys([*order, *(j['id'] for j in sorted_jobs)]))
    return make_snapshot(st, sorted_jobs, complete_order,
                         integrator=_load_integrator(root), watcher=_load_watcher(root, job))


def _paint_first(line, token, agent, *, frame=0, active=False, color=False):
    if not color or not token or token not in line:
        return line
    idx = line.index(token)
    return line[:idx] + _paint(token, agent, frame=frame, active=active, color=True) + line[idx + len(token):]


def _worker_rows(jid, entry, width, frame, now, waiting, compact=False, color=False):
    agent = _clean(entry.get('agent') or '?').lower()
    who = agent.upper()
    since = (entry.get('since') if waiting else entry.get('taken')) or entry.get('taken') or entry.get('beat') or now
    elapsed = duration(now - since)
    status = ('Waiting ' if waiting else 'In progress ') + elapsed
    session = _clean(entry.get('session'))
    # UUIDs are transport identifiers, not useful labels.
    if len(session) == 36 and session.count('-') == 4:
        session = ''
    name = f'{jid}  {who}' + (f' / {session}' if session and session != agent else '')
    detail = entry.get('question') or '(no question)' if waiting else entry.get('title') or '(untitled)'
    target = 'To integrator' if entry.get('question_kind') == 'scope' else 'To William'
    active = not waiting
    if compact:
        icon = ICONS.get(agent, '?')
        motion = '?' if waiting else ('.', ':', '*', ':')[(frame // 2) % 4]
        rows = wrap(f'{icon}{motion} {jid} {who} {elapsed} | {detail}' +
                    (f' [{target}]' if waiting else ''), width)
        if color and rows:
            if icon in ICONS.values() and rows[0].startswith(icon):
                rows[0] = _paint(icon, agent, frame=frame, active=active, color=True) + rows[0][len(icon):]
            marker = f'{jid} {who}'
            if marker in rows[0]:
                rows[0] = rows[0].replace(marker, f'{jid} ' + _paint(who, agent, frame=frame, active=active, color=True), 1)
        return rows
    if width < 31:
        icon = ICONS.get(agent, '?')
        head = wrap(f'{icon} {name}', width)
        if color and head:
            if icon in ICONS.values() and head[0].startswith(icon):
                head[0] = _paint(icon, agent, frame=frame, active=active, color=True) + head[0][len(icon):]
            head = [_paint_first(l, who, agent, frame=frame, active=active, color=True) if f'{jid}  {who}' in l else l
                    for l in head]
        return [*head, *wrap(detail, width),
                *wrap(status, width), *([*wrap(target, width)] if waiting else [])]
    art = sprite(agent, frame, active=active, color=color)
    tw = width - 11
    name_lines = wrap(name, tw)
    if color:
        name_lines = [_paint_first(l, who, agent, frame=frame, active=active, color=True) if f'{jid}  {who}' in l else l
                      for l in name_lines]
    info = [*name_lines, *wrap(detail, tw), *wrap(status, tw)]
    if waiting:
        info += wrap('? ' + target, tw)
    n = max(len(art), len(info))
    return [(art[i] if i < len(art) else ' ' * 9) + '  ' +
            (info[i] if i < len(info) else '') for i in range(n)]


def _station(items, width, frame, now, waiting=False, compact=False, color=False):
    result = []
    for jid, j in items:
        if result and not compact:
            result.append(' ' + '-' * max(0, width - 2))
        result += _worker_rows(jid, j, width, frame, now, waiting, compact, color=color)
    return result


def _integrator_rows(integrator, width, frame, now, compact=False, color=False):
    if not integrator:
        return []
    active = integrator.merging or (integrator.seen is not None and (now - integrator.seen) <= INTEGRATOR_ACTIVE_SECONDS)
    holder = _clean(integrator.holder)
    status = 'Merging' if integrator.merging else ('Active' if active else 'Idle')
    if compact or width < 31:
        icon = ICONS['claude']
        motion = ('.', ':', '*', ':')[(frame // 2) % 4] if active else ' '
        line = fit(f'{icon}{motion} INTEGRATOR / {holder} ({status})', width).rstrip()
        if color:
            if line.startswith(icon):
                line = _paint(icon, 'claude', color=True) + line[len(icon):]
            line = _paint_first(line, 'INTEGRATOR', 'claude', color=True)
        return [line]
    art = sprite('claude', frame, active=active, color=color)
    tw = width - 11
    name_lines = wrap(f'INTEGRATOR / {holder}', tw)
    if color:
        name_lines = [_paint_first(l, 'INTEGRATOR', 'claude', color=True) for l in name_lines]
    info = [*name_lines, *wrap(status, tw)]
    n = max(len(art), len(info))
    return [(art[i] if i < len(art) else ' ' * 9) + '  ' +
            (info[i] if i < len(info) else '') for i in range(n)]


def _watcher_rows(watcher, width, frame, compact=False, color=False):
    if not watcher:
        return []
    session = _clean(watcher)
    if compact or width < 31:
        eye = '-' if (frame % 16) in (14, 15) else 'o'
        icon = f'({eye}{eye})'
        line = fit(f'{icon} WATCHER / {session}', width).rstrip()
        if color:
            if line.startswith(icon):
                line = _paint(icon, 'claude', color=True) + line[len(icon):]
            line = _paint_first(line, 'WATCHER', 'claude', color=True)
        return [line]
    art = watcher_sprite(frame, color=color)
    tw = width - 11
    name_lines = wrap(f'WATCHER / {session}', tw)
    if color:
        name_lines = [_paint_first(l, 'WATCHER', 'claude', color=True) for l in name_lines]
    info = [*name_lines, *wrap('Waiting to be asked', tw)]
    n = max(len(art), len(info))
    return [(art[i] if i < len(art) else ' ' * 9) + '  ' +
            (info[i] if i < len(info) else '') for i in range(n)]


def render(snapshot, *, width=78, now=None, frame=0, logs=(), compact=False, color=None):
    """Render a fixed snapshot; deterministic when width, now and frame are supplied."""
    width = max(1, int(width))
    now = time.time() if now is None else now
    color = use_colour() if color is None else bool(color)
    s = snapshot
    if width < 12:
        return '\n'.join(fit(x, width).rstrip() for x in ('HOPPER', f'Q:{len(s.queued)} W:{len(s.working)}',
                                                         f'?:{len(s.waiting)} D:{len(s.done)}'))
    inner = width - 4
    lines = [fit('NAPKIN / HOPPER', width),
             fit(f'{len(s.queued)} queued | {len(s.launching)} launching | {len(s.working)} working | {len(s.waiting)} waiting | {len(s.done)} done', width), '']
    q = []
    for jid, title, tag in s.queued:
        suffix = f' [{_clean(tag)}]' if tag else ''
        # Wrap rather than hiding dependency information at narrow widths.
        q.extend(wrap(f'{jid}  {_clean(title)}{suffix}', inner))
    funnel = panel(f'HOPPER [{len(s.queued)}]', q, width)
    funnel[-1] = '\\' + '_' * (width - 2) + '/'
    lines += funnel
    lines.append(center('\\    /', width))
    if s.launching:
        for jid, entry in s.launching:
            marker = ('v', '.', 'v', '|')[frame % 4]
            agent_name = _clean(entry.get('agent') or '')
            lines.append(center('|' + _clean(jid) + '|', width))
            label = marker + ' ' + (_paint(agent_name, agent_name.lower(), frame=frame, active=True, color=color)
                                    if agent_name else '')
            lines.append(center(label, width))
    else:
        lines.append(center('|    |', width))
    # At 100 columns, both stations have room for an avatar and useful text.
    if width >= 100:
        lw = (width - 2) // 2
        rw = width - 2 - lw
        left = panel(f'WORKBENCH [{len(s.working)}]', _station(s.working, lw - 4, frame, now, compact=compact, color=color), lw)
        right = panel(f'QUESTIONS [{len(s.waiting)}]', _station(s.waiting, rw - 4, frame, now, True, compact, color=color), rw)
        lines += side_by_side(left, right, lw, rw)
    else:
        lines += panel(f'WORKBENCH [{len(s.working)}]', _station(s.working, inner, frame, now, compact=compact, color=color), width)
        lines += panel(f'QUESTIONS [{len(s.waiting)}]', _station(s.waiting, inner, frame, now, True, compact, color=color), width)
    lines.append(center('v', width))
    desk = _integrator_rows(s.integrator, inner, frame, now, compact=compact, color=color)
    if desk and not compact:
        desk.append(' ' + '-' * max(0, inner - 2))
    for jid, j in s.done:
        agent = _clean(j.get('agent') or '?')
        desk.extend(wrap(f'[=] {jid} {j.get("title", "")} ({agent})', inner))
    desk.append('[OK] ' + s.last_merged + ' merged' if s.last_merged else 'Last merged: (none)')
    lines += panel(f'INTEGRATOR\'S DESK [{len(s.done)}]', desk, width)
    if s.watcher:
        if compact or width < 31:
            lines.extend(fit(row, width) for row in _watcher_rows(s.watcher, width, frame, compact=True, color=color))
        else:
            lines += panel('HOPPER WATCHER', _watcher_rows(s.watcher, inner, frame, compact=False, color=color), width)
    if logs:
        lines += [''] + [fit(_clean(line), width) for line in logs[-6:]]
    return '\n'.join(lines)


def terminal_height():
    return max(1, shutil.get_terminal_size(fallback=(79, 24)).lines - 1)


def terminal_width():
    # Reserve the last column so terminals with auto-wrap don't jump a line.
    return max(1, shutil.get_terminal_size(fallback=(79, 24)).columns - 1)


class WorkshopDisplay:
    """Animation is independent of the dispatcher's operational polling cycle."""
    def __init__(self, stream=None, *, width=terminal_width, height=terminal_height, monotonic=time.monotonic, sleep=time.sleep, color=None):
        self.stream = sys.stdout if stream is None else stream
        self.width, self.height, self.monotonic, self.sleep = width, height, monotonic, sleep
        self.start = monotonic()
        self.last = None
        self.animate = not os.environ.get('HOPPER_NO_ANIMATION')
        self.color = use_colour(self.stream) if color is None else bool(color)

    def draw_for(self, snapshot, seconds, *, now=None, logs=()):
        """Draw cached data until the existing poll interval expires; never reload it."""
        start = self.monotonic()
        deadline = start + max(0, seconds)
        wall = time.time() if now is None else now
        while True:
            t = self.monotonic()
            frame = int((t - self.start) / FRAME_SECONDS) if self.animate else 0
            width, height = self.width(), self.height()
            kwargs = dict(width=width, now=wall + t - start, frame=frame, logs=logs, color=self.color)
            picture = render(snapshot, **kwargs)
            if len(picture.splitlines()) > height:
                picture = render(snapshot, compact=True, **kwargs)
            rows = picture.splitlines()
            if len(rows) > height:
                # Preserve queue counts at the top and never scroll the live viewport.
                hidden = len(rows) - max(0, height - 1)
                rows = rows[:max(0, height - 1)] + [fit(f'[{hidden} more lines; enlarge window]', width)]
                picture = '\n'.join(rows)
            if picture != self.last:
                # Clear the rest of every line: the picture leaves the last column free, so old text stays there.
                self.stream.write('\033[H' + picture.replace('\n', '\033[K\n') + '\033[K\033[J')
                self.stream.flush()
                self.last = picture
            remaining = deadline - self.monotonic()
            if remaining <= 0:
                return
            self.sleep(min(FRAME_SECONDS, remaining))


def watch(root):
    import job
    display = WorkshopDisplay()
    while True:
        display.draw_for(load_snapshot(root), job.WATCH_POLL)


def demo_snapshot():
    now = time.time()
    names = [('H210', 'Choose coordinate system'), ('H211', 'Repair face selection'),
             ('H212', 'Optimize geometry'), ('H213', 'Improve snapping'),
             ('H214', 'Repair extrusion'), ('H215', 'Add constraints'),
             ('H208', 'Update tests'), ('H209', 'Fix edge detection'), ('H216', 'Improve sketch snapping')]
    jobs = [{'id': jid, 'item': title, 'kind': 'queued' if jid == 'H215' else 'ready',
             'waits': 'H214' if jid == 'H215' else ''} for jid, title in names]
    state = {'jobs': {
        'H210': {'state': 'waiting', 'agent': 'codex', 'since': now - 180,
                 'question_kind': 'scope', 'question': 'Which coordinate system?'},
        'H211': {'state': 'in progress', 'agent': 'claude', 'taken': now - 240},
        'H212': {'state': 'in progress', 'agent': 'gemini', 'taken': now - 120},
        'H216': {'state': 'in progress', 'agent': 'codex', 'taken': now - 60},
        'H208': {'state': 'done', 'agent': 'gemini'}, 'H209': {'state': 'done', 'agent': 'codex'},
        'H207': {'state': 'merged', 'merged': now - 500}},
        'launched': {'H213': {'agent': 'claude'}}}
    return make_snapshot(state, jobs, [jid for jid, _ in names],
                         integrator=IntegratorState(holder='claude-integrator', seen=now - 30, merging=False),
                         watcher='claude-watcher')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='use illustrative jobs, not the real queue')
    parser.add_argument('--watch', action='store_true', help='refresh and animate on a terminal')
    parser.add_argument('--width', type=int, help='override the terminal width')
    args = parser.parse_args()
    if args.width is not None and args.width < 1:
        parser.error('--width must be positive')
    if args.demo:
        snapshot = demo_snapshot()
        read = lambda: snapshot
    else:
        import job
        root = job.main_root(os.getcwd())
        read = lambda: load_snapshot(root)
    width = (lambda: args.width) if args.width is not None else terminal_width
    if args.watch and sys.stdout.isatty() and os.environ.get('TERM') != 'dumb':
        display = WorkshopDisplay(width=width)
        try:
            while True:
                display.draw_for(read(), 20 if args.demo else job.WATCH_POLL)
        except KeyboardInterrupt:
            return
    else:
        print(render(read(), width=width()))


if __name__ == '__main__':
    main()
