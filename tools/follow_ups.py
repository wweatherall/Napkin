"""Identify open follow-ups and close the ones a later job or Work list item takes on."""
import hashlib
import re
from pathlib import Path

from staged_text import read_index, stage_text

FILE = "docs/follow-ups.md"
HEADER = """# Follow-ups

Leftovers from merged jobs (P26): a worker writes each one as its own `Follow-up: <what>` line in its handoff
response, and the merge copies it here. Cite its `follow-ups#^anchor` in a job's References or pass the anchor
to `QUEUE_A_JOB.py --follow-up` to close it in that commit. The integrator can also remove a line when directly
doing the work. `python3 tools/startup.py` lists the open ones.

## Open

"""
ROW = re.compile(r"^- (\S+) \(([^)]*)\): (.+?)\s*$")
ANCHOR = re.compile(r" \^([\w-]+)$")
REFERENCE = re.compile(r"(?<![\w-])follow-ups(?:\.md)?#\^([\w-]+)")
FIELD = re.compile(r"^[A-Z][\w /-]*:")
PLACEHOLDER = "(none)"


def open_rows(text):
    return [line.rstrip() for line in text.splitlines() if ROW.match(line)]


def anchor(hid, what):
    # The same follow-up keeps its anchor if a brief is retried or an earlier row is closed.
    digest = hashlib.sha256(what.encode("utf-8")).hexdigest()[:10]
    return f"{hid}-{digest}"


def references(brief):
    """Read only the References field, including its wrapped lines."""
    for index, line in enumerate(lines := brief.splitlines()):
        if line.startswith("References:"):
            selected = [line]
            for continuation in lines[index + 1:]:
                if not continuation.strip() or FIELD.match(continuation) or continuation.startswith("#"):
                    break
                selected.append(continuation)
            return set(REFERENCE.findall(" ".join(selected)))
    return set()


def close(text, anchors):
    removed = set()
    kept = []
    for line in text.splitlines(keepends=True):
        match = ANCHOR.search(line.rstrip())
        if ROW.match(line) and match and match[1] in anchors:
            removed.add(match[1])
        else:
            kept.append(line)
    if not removed:
        return text, removed
    updated = "".join(kept)
    if not open_rows(updated):
        updated = updated.rstrip() + f"\n\n{PLACEHOLDER}\n"
    return updated, removed


def close_staged(root, anchors):
    if not anchors:
        return set()
    before = read_index(root, FILE)
    after, removed = close(before, anchors)
    if removed:
        stage_text(root, FILE, before, after)
        path = Path(root) / FILE
        if path.is_file():
            working = path.read_text()
            updated, _ = close(working, removed)
            if updated != working:
                path.write_text(updated)
    return removed
