#!/usr/bin/env python3
"""Merge one agent branch into main (P20): the integrator's steps, in one command.

  python3 tools/integrate.py <branch> --as <name> [--status T33=Done ...] [--subject I-new-N=Snapping ...]
                             [--push [--yes]] [--no-gate] [--job H0NN] [--reviewed]
  python3 tools/integrate.py --continue [--regate] --as <name> [--push [--yes]]
                             after a merge stopped for brief changes (P44), a gate failure, or a refused commit

Run in the main checkout, on main, clean, holding the integrator lock (tools/integrator.py). In order:
 1. git merge --no-ff --no-commit <branch>
 2. conflicts it knows how to settle: docs/agent-handoff.md (main's kept when the branch only changed the lists it
    carried before T218), the decision log's two files (main's text, plus every row
    and Details section the branch added or changed since it left main; a branch written before P23's layout is
    always settled this way, each new decision placed under its subject: from its Area when that names one
    subject, else from --subject, and when neither does it stops before merging and asks); any other conflict
    stops here: main's merge is aborted and main is merged into the branch in its worktree, markers left there (H334)
 3. tools/number_ids.py (placeholders get numbers, so an H-new-N entry is H0NN from here on: H060); a
    PROTOCOL_VERSION bump is renumbered on top of main's if main bumped it too since the branch left (A35)
 4. the handoff entries the branch answered (each known by the ID its ### heading gives): Status resolved, a
    Resolution line, moved to the archive; --status sets a Work list item's status (Done moves it to
    03_Past_Decisions/decision-archive.md); then number_ids.py again and the decision-log checks
 5. tools/gate.sh (TEST_BEFORE_MERGING.sh: by day the tests covering what changed, tests/known_failures.txt); a
    failed feature test is rerun once, alone ("passed on rerun: <test>"), and every verdict and failing check goes
    to .git/napkin-gate-verdicts.jsonl. A failing gate stops here, uncommitted: then --continue --regate. Files
    the branch changed outside its job's Touches are flagged (P11)
 6. commit ("Merge <branch>: <its subject>"), then --push pushes main
 7. the job queue (P24, tools/job.py): the job is marked merged, its worktree removed and its branch deleted;
    --job H0NN names the job a scratch branch delivers (main merged into the job's branch first, then that
    scratch branch integrated), so that job, its worktree and its own branch go too. Job metrics are recorded
    in their own commit after the merge; a recording problem is printed and the merge stands.
 8. the Work list result (T91): each answered entry's newest "Result: <commit>; <tests>; <what changed>" line
    (docs/agent-handoff.md's rules) is appended to its item's row as "Result (<commit>, merged <merge>): ...", in
    its own commit; the item is the --status T<n> (or the one the entry's heading names). The commit is shown and,
    with --push, it stops before the push until --yes is given. No Result line: left for the integrator, as before.
    Statuses move themselves: "On the board (<IDs>)" while jobs exist, "Open" when linked jobs finish (the Result
    says "step merged (H0NN)"), "Done" only with a "Completes: T<n>" line or --status T<n>=Done
9. follow-ups (P26, T97): each answered entry's "Follow-up: <what>" lines are appended to docs/follow-ups.md as
   "- <H0NN> (<date>): <what>" in the merge commit (one already there isn't added twice); its "For the integrator:
   <what>" and "Behaviour choices: <what>" (P103) lines are printed after the merge, under "for you now:"
10. brief changes (P44): an answered entry's "Changed from the brief: <what>" lines record departures from the
   brief. With any, it stops before step 6, the merge staged, and prints them under "for you now:" marked
   "changed:": review each, then `integrate.py --continue --as <name> [--push [--yes]]` does steps 6-9 (they are
   recorded in the merge commit message; `--yes` doesn't skip the stop). `--reviewed` says the integrator read them
   before running the merge (P105): they are printed and recorded the same, and the merge doesn't stop. A refused merge commit is left the same
   way: fix it, then --continue. (No architecture map since P90.)
BOARD.md's job table is generated (tools/job.py board): a conflict in it is settled by rebuilding it. In a BOARD.md
conflict — or a clean BOARD.md merge where the branch changed BOARD.md (H091) — main's Order line, "## Jobs"
section (the table) and "## Notes" (the integrator's) are kept; any other section the branch alone changed is the
branch's; both changing one stops the merge (H073).
docs/dependency-map.md is generated too (tools/dependency_map.py): a conflict in it is settled by rebuilding it from
the merged code (H418); probes/README.md's table settles itself in git (merge=union in .gitattributes).
What it leaves to the integrator: reviewing the branch first, and a Result line a response didn't give."""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dependency_map
import follow_ups as follow_up_file
import handoff
import integrator
import job
import job_metrics
import number_ids
import sort_decision_log
import tunables

LOG = sort_decision_log.LIVE
ARCHIVE = sort_decision_log.ARCHIVE
# an old-layout row's Area -> its subject, where the Area names exactly one ("Interaction" doesn't: ask)
AREA_SUBJECT = {"Architecture": "Architecture", "Process": "Process", "Wave": "Feedback", "Materials": "Materials",
                "Drawings": "Output", "Saving": "Files, saving and undo", "Undo": "Files, saving and undo",
                "Measurements": "Measurements", "Drawing": "Drawing tools", "Product": "Product"}


def git(*args, check=False, root=None):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip() or r.stdout.strip()}")
    return r


def has_markers(path):
    """A file still holding git conflict markers."""
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError):
        return False
    return bool(re.search(r"^(<<<<<<< |>>>>>>> )", text, re.M))


VERSION_FILES = {"worker/serve.py": r"^PROTOCOL_VERSION = (\d+)$"}
PROTOCOL_DOC = "docs/protocol.md"


def protocol_version(text, pattern):
    m = re.search(pattern, text or "", re.M)
    return int(m.group(1)) if m else None


def renumber_protocol(root, base, branch):
    """A35: if the branch bumped the protocol version and main bumped it too since the branch left, the branch's
    bump goes on top of main's (main 3 + a branch's 2 -> 3 becomes 4), in the constant and the protocol doc.
    Returns (old, new) when it renumbered, else None."""
    rel, pat = "worker/serve.py", VERSION_FILES["worker/serve.py"]
    b = protocol_version(git("show", f"{base}:{rel}", root=root).stdout, pat)
    t = protocol_version(git("show", f"{branch}:{rel}", root=root).stdout, pat)
    m = protocol_version(git("show", f"HEAD:{rel}", root=root).stdout, pat)
    if None in (b, t, m) or t == b or m == b:
        return None
    new = m + (t - b)
    for f, p in VERSION_FILES.items():
        path = os.path.join(root, f)
        if os.path.isfile(path):
            text = open(path, encoding="utf-8").read()
            text = re.sub(p, lambda x: x.group(0).replace(x.group(1), str(new)), text, flags=re.M)
            open(path, "w", encoding="utf-8").write(text)
    doc = os.path.join(root, PROTOCOL_DOC)
    if os.path.isfile(doc):
        text = open(doc, encoding="utf-8").read()
        text = re.sub(r"version is \*\*%d\*\*" % t, f"version is **{new}**", text)
        text = re.sub(r"currently %d\b" % t, f"currently {new}", text)
        open(doc, "w", encoding="utf-8").write(text)
    return (t, new)


IGNORED = ("probes/",   # each job's own probe folder, committed on its branch (probes/README.md): never a clash
           "docs/handoff/", "docs/dependency-map.md",   # generated, rebuilt at merge (H418)
           "docs/agent-handoff.md", "docs/handoff-archive.md", "docs/worker-feedback.md", LOG, ARCHIVE,
           sort_decision_log.RULINGS_DIR + "/", sort_decision_log.WORK_DIR + "/", sort_decision_log.QUESTIONS_DIR + "/")


def outside_touches(root, branch, base, changed=None):
    """Files the branch changed that its job's Touches list doesn't name (P11). The job is the docs/handoff/ entry
    the branch changed; coordination files (the handoff, the log) never count. changed: the files to check, when
    the caller knows better than base..branch (a stacked job's own commits, job.py review)."""
    if changed is None:
        changed = git("diff", "--name-only", base, branch, root=root).stdout.split()
    jobs = [f for f in changed if f.startswith(handoff.FOLDER + "/")]
    listed = set()
    for rel in jobs:
        text = git("show", f"{branch}:{rel}", root=root).stdout
        listed |= handoff.touches(text)
    if not jobs:
        return None
    return [f for f in changed if not f.startswith(IGNORED) and not f.endswith(".uid")
            and not any(handoff._covers(t, f) or t == f for t in listed)]


def rows(text):
    """{ID: (section heading, row)} for every ID-keyed table row."""
    out, section = {}, None
    for line in text.split("\n"):
        if line.startswith("## "):
            section = line
        elif line.startswith("| ") and section:
            key = line.split("|")[1].strip()
            if sort_decision_log.ID.match(key):
                out[key] = (section, line)
    return out


def carry_rows(ours, base, theirs):
    """main's log plus the rows the branch added or changed since base (P09: only its own rows)."""
    b, t = rows(base), rows(theirs)
    lines = ours.split("\n")
    have = {l.split("|")[1].strip(): i for i, l in enumerate(lines) if l.startswith("| ") and sort_decision_log.ID.match(l.split("|")[1].strip())}
    for key, (section, row) in t.items():
        if b.get(key, (None, None))[1] == row:
            continue
        if key in have:
            lines[have[key]] = row
            continue
        if section not in lines:
            continue
        s = lines.index(section)
        end = next((k for k in range(s + 1, len(lines)) if lines[k].startswith("## ")), len(lines))
        last = max((k for k in range(s, end) if lines[k].startswith("|")), default=s)
        lines.insert(last + 1, row)
        have = {l.split("|")[1].strip(): i for i, l in enumerate(lines) if l.startswith("| ") and sort_decision_log.ID.match(l.split("|")[1].strip())}
    text = "\n".join(lines)
    bd, td = details(base), details(theirs)
    for key, body in td.items():
        if bd.get(key) == body:
            continue
        od = details(text)
        if key in od:
            text = text.replace(od[key], body, 1)
        elif "\n## Details" in text:
            text = text.rstrip("\n") + "\n\n" + body + "\n"
    return sort_decision_log.sort_text(text)


def details(text):
    """{ID: its whole "### ID" section} under "## Details"."""
    if "\n## Details" not in text:
        return {}
    part = text.split("\n## Details", 1)[1]
    part = part.split("\n## ", 1)[0]
    out = {}
    for m in re.finditer(r"(?ms)^### (\S+)\n.*?(?=^### |\Z)", part):
        out[m.group(1)] = m.group(0).rstrip("\n")
    return out


def old_layout(text):
    """A log written before P23: no Subjects index."""
    return "## Subjects" not in text.split("\n")


def all_rows(live, archive):
    """{ID: (file 0 live / 1 archive, section, group, row)} across both files (skips 3-column index rows)."""
    out = {}
    for n, text in enumerate((live, archive)):
        lines = text.split("\n")
        for h, hc, rs, sec, g in sort_decision_log.tables(lines):
            if sec in (sort_decision_log.RULING_SECTIONS | sort_decision_log.QT_SECTIONS) and len(hc) < 4:
                continue
            for r in rs:
                k = sort_decision_log.row_id(lines[r])
                if k:
                    out[k] = (n, sec, g, lines[r])
    return out


def settle_log(ours, base, theirs, subjects=None, rulings_dir=None, work_dir=None, questions_dir=None):
    """Main's two log files plus the rows and Details the branch added or changed since base.
    ours, base, theirs: (live, archive) texts (archive "" when that side has none). Returns
    ((live, archive), asks): asks lists (ID, Area, decision) for new old-layout decisions with no clear subject,
    and then nothing should be written."""
    subjects = subjects or {}
    live, arch = ours
    old = old_layout(theirs[0])
    b, t, o = all_rows(*base), all_rows(*theirs), all_rows(*ours)
    S = sort_decision_log
    plan, asks = [], []
    for key, (n, sec, g, row) in t.items():
        if b.get(key, (None,) * 4)[3] == row:
            continue
        c = S.cells(row)
        mine = o.get(key)
        if not old:
            plan.append((key, n, sec, g, row))
        elif sec == "## Decisions":
            if mine and mine[1] == "## Decisions" and mine[0] == 0:
                subject, principles = mine[2], S.cells(mine[3])[5]
            else:
                subject, principles = subjects.get(key) or AREA_SUBJECT.get(c[5] if len(c) > 5 else ""), S.NONE
                if not subject:
                    asks.append((key, c[5] if len(c) > 5 else "", c[1]))
                    continue
            c[5] = principles
            plan.append((key, 0, sec, subject, S.make_row(c)))
        elif sec == "## Superseded decisions":
            if mine and mine[0] == 0 and mine[2]:
                row = S.archived_row(S.make_row(c[:5] + [S.cells(mine[3])[5]] + c[6:]), mine[2])
            plan.append((key, 1, sec, None, row))
        else:
            plan.append((key, 0, sec, None, row))
    if asks:
        return None, asks
    texts = [live, arch]
    for key, n, sec, g, row in plan:
        for k in (0, 1):
            texts[k], _ = S.remove_row(texts[k], key)
        try:
            texts[n] = S.insert_row(texts[n], row, sec, g)
        except ValueError:
            asks.append((key, g or sec, S.cells(row)[1]))
    if asks:
        return None, asks
    bd = {**S.details_sections(base[0]), **S.details_sections(base[1])}
    td = {**S.details_sections(theirs[0]), **S.details_sections(theirs[1])}
    for key, body in td.items():
        if bd.get(key) == body:
            continue
        for k in (0, 1):
            texts[k], _ = S.take_details(texts[k], key)
        texts[0] = S.add_details(texts[0], body)
    return S.tidy(*texts, rulings_dir=rulings_dir, work_dir=work_dir, questions_dir=questions_dir), []


def subject_names(live):
    """The Subjects index's names, in order."""
    lines = live.split("\n")
    return [sort_decision_log.cells(lines[r])[0] for h, hc, rs, sec, g in sort_decision_log.tables(lines)
            if sec == "## Subjects" for r in rs]


def set_status(root, tid, status):
    """The integrator's verdict for a Work list item; a Done item then moves to the archive's index (P23)."""
    p, a = os.path.join(root, LOG), os.path.join(root, ARCHIVE)
    wdir = os.path.join(root, sort_decision_log.WORK_DIR)
    entry = sort_decision_log.read_entry(wdir, tid) if sort_decision_log.is_work_id(tid) else None
    if entry is not None:
        was_live = entry["meta"].get("Status") != "Done"
        content = sort_decision_log.format_work(
            tid, entry["body"], status,
            covers=entry["meta"].get("Covers", ""),
            jobs=entry["meta"].get("Jobs", ""),
            result=entry["result"],
            details=entry["details"],
        )
        sort_decision_log.write_entry(wdir, tid, content)
        live = open(p, encoding="utf-8").read()
        arch = open(a, encoding="utf-8").read() if os.path.isfile(a) else None
        if arch is not None:
            rdir = os.path.join(root, sort_decision_log.RULINGS_DIR)
            qdir = os.path.join(root, sort_decision_log.QUESTIONS_DIR)
            has_r = os.path.isdir(rdir) or sort_decision_log.comitatus_rulings_dir(root)
            live2, arch2 = sort_decision_log.tidy(
                live, arch,
                rulings_dir=sort_decision_log.ruling_dirs(root) if has_r else None,
                work_dir=wdir,
                questions_dir=qdir if os.path.isdir(qdir) else None,
            )
            open(p, "w", encoding="utf-8").write(live2)
            open(a, "w", encoding="utf-8").write(arch2)
        moved = was_live and status == "Done" and arch is not None
        return f"{tid}: {status}" + (f" (moved to {ARCHIVE})" if moved else "")
    live = open(p, encoding="utf-8").read()
    arch = open(a, encoding="utf-8").read() if os.path.isfile(a) else None
    texts, found = [live, arch], None
    for n, text in enumerate(texts):
        if text is None:
            continue
        lines = text.split("\n")
        i = sort_decision_log.find_row(lines, tid)
        if i is not None:
            c = sort_decision_log.cells(lines[i]); c[2] = status
            lines[i] = sort_decision_log.make_row(c); texts[n] = "\n".join(lines); found = n
    if found is None:
        return f"{tid}: not in the decision log"
    if arch is None:
        open(p, "w", encoding="utf-8").write(texts[0])
        return f"{tid}: {status}"
    rdir = os.path.join(root, sort_decision_log.RULINGS_DIR)
    has_r = os.path.isdir(rdir) or sort_decision_log.comitatus_rulings_dir(root)
    live2, arch2 = sort_decision_log.tidy(texts[0], texts[1], rulings_dir=sort_decision_log.ruling_dirs(root) if has_r else None)
    open(p, "w", encoding="utf-8").write(live2)
    open(a, "w", encoding="utf-8").write(arch2)
    moved = found == 0 and sort_decision_log.find_row(arch2.split("\n"), tid) is not None
    return f"{tid}: {status}" + (f" (moved to {ARCHIVE})" if moved else "")


BOARD_OURS = ("Jobs", "Notes")       # the integrator's sections of BOARD.md (with its Order line): main's always
BOARD_PART_NAMES = {"Jobs": "the job table", "Notes": "the Notes"}


def board_sections(text):
    """BOARD.md as [(heading, body)]: "" for the text before the first "## " heading (its Order line taken out,
    the integrator's), then each section with its heading line. Returns (sections, Order line)."""
    parts, order = [["", []]], None
    for line in text.split("\n"):
        if line.startswith("## "):
            parts.append([line[3:].strip(), []])
        if line.startswith("Order:") and len(parts) == 1:
            order = line
            parts[0][1].append("\0order")
        else:
            parts[-1][1].append(line)
    return [(h, "\n".join(b)) for h, b in parts], order


def settle_board(ours, base, theirs):
    """A BOARD.md conflict settled (H073): main's Order line, Jobs and Notes; a section only the branch changed is
    the branch's (added or removed too); one both changed is reported. Returns (text, [section names both changed])."""
    (o, order), (b, _), (t, _) = board_sections(ours), board_sections(base), board_sections(theirs)
    od, bd, td = dict(o), dict(b), dict(t)
    out, clashes = [], []
    for h, mine in o:
        if h in BOARD_OURS or td.get(h) == bd.get(h) or td.get(h) == mine:
            pick = mine
        elif mine == bd.get(h):
            pick = td.get(h)                # None: the branch removed it
        else:
            clashes.append(h or "the top (before the first heading)"); pick = mine
        if pick is not None:
            out.append((h, pick))
    for i, (h, theirs_body) in enumerate(t):    # a section the branch added goes after the one it follows there
        if h not in od and h not in bd:
            after = next((j for j in range(i - 1, -1, -1) if t[j][0] in [x for x, _ in out]), None)
            at = [x for x, _ in out].index(t[after][0]) + 1 if after is not None else len(out)
            out.insert(at, (h, theirs_body))
    text = "\n".join(body for _, body in out)
    return text.replace("\0order", order or ""), clashes


def keep_board_ours(ours, merged):
    """Put main's Order line and BOARD_OURS sections back into a cleanly merged BOARD.md (H091).
    Returns (text, [part names that differed])."""
    (o_secs, o_order), (m_secs, m_order) = board_sections(ours), board_sections(merged)
    od, md = dict(o_secs), dict(m_secs)
    changed = (["the Order line"] if m_order != o_order else []) + [
        BOARD_PART_NAMES[h] for h in BOARD_OURS if md.get(h) != od.get(h)
    ]
    if not changed:
        return merged, []
    out = []
    for h, body in m_secs:
        if h in BOARD_OURS:
            if h in od:
                out.append((h, od[h]))
        else:
            out.append((h, body))
    for i, (h, body) in enumerate(o_secs):
        if h in BOARD_OURS and h not in md:
            after = next((j for j in range(i - 1, -1, -1) if o_secs[j][0] in [x for x, _ in out]), None)
            at = [x for x, _ in out].index(o_secs[after][0]) + 1 if after is not None else len(out)
            out.insert(at, (h, body))
    if o_order is not None and m_order is None and out and out[0][0] == "":
        out[0] = ("", out[0][1].rstrip("\n") + "\n\n\0order\n")
    text = "\n".join(body for _, body in out)
    if o_order is None:
        text = text.replace("\0order\n", "").replace("\0order", "")
    else:
        text = text.replace("\0order", o_order)
    return text, changed


def _without_old_lists(text):
    """docs/agent-handoff.md without the generated lists it carried before T218."""
    text = handoff.OLD_LIST.sub("", text)
    text = re.sub(r"(?ms)^## Archived\n.*?(?=^## |\Z)", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def settle_handoff(root, branch, base):
    """A docs/agent-handoff.md conflict from a branch that only changed the lists main no longer carries (T218):
    main's file is kept. False if the branch changed the hand-written text too."""
    show = lambda ref: _without_old_lists(git("show", f"{ref}:{handoff.HANDOFF}", root=root).stdout)
    if show(branch) != show(base):
        return False
    git("checkout", "HEAD", "--", handoff.HANDOFF, root=root, check=True)
    return True


def answered_by(root, branch, base):
    """docs/handoff/ files the branch changed whose Status is now answered."""
    changed = git("diff", "--name-only", base, branch, "--", handoff.FOLDER, root=root).stdout.split()
    out = []
    for rel in changed:
        p = os.path.join(root, rel)
        if os.path.isfile(p) and re.search(r"\| Status: answered\b", open(p, encoding="utf-8").read()):
            out.append(rel)
    return out


def resolve(root, rel):
    p = os.path.join(root, rel)
    text = open(p, encoding="utf-8").read()
    text = re.sub(r"\| Status: answered\b[^|\n]*", "| Status: resolved ", text, count=1)
    text = text.rstrip("\n") + f"\n\nResolution: merged into main by the integrator, {time.strftime('%Y-%m-%d')}.\n"
    open(p, "w", encoding="utf-8").write(text)
    hid = entry_id(text, rel)
    handoff.archive(root, hid)
    return hid


def entry_id(text, rel):
    """An entry's ID from its ### heading ("### H037 — ..."), else from its file name (before the first dash)."""
    head = re.search(r"(?m)^### ([A-Z]+\d+[a-z]*|[A-Z]+-new-\d+[a-z]*)\b", text or "")
    return head.group(1) if head else os.path.basename(rel).split("-")[0]


def numbered(text, numbers):
    """text with each placeholder that number_ids.apply() numbered ({"H-new-N": "H069"}) given its number."""
    return number_ids.PLACEHOLDER.sub(
        lambda m: numbers.get(f"{m.group(1)}-new-{m.group(2)}", m.group(1) + "-new-" + m.group(2)) + m.group(3), text)


def job_branch(root, jid):
    """The branch the job queue gave job jid, or None."""
    return (job.read_state(job.state_path(root))["jobs"].get(jid) or {}).get("branch")


RESULT = re.compile(r"(?m)^[-*]?\s*Result:\s*([0-9a-f]{7,40})\s*;\s*(.+?)\s*$")
PLAIN_RESULT = re.compile(r"(?m)^[-*]?\s*Result:\s*(\S.*?)\s*$")


def result_line(text, commit=None):
    """The newest "Result: <commit>; <tests>; <what changed>" line in a handoff entry: (commit, rest) or None.
    Workers mostly write "Result: <text>" with no commit: that counts too, with commit (the branch tip) given
    by the caller, so their Result reaches the Work list instead of being left for the integrator."""
    found = RESULT.findall(text or "")
    if found:
        return (found[-1][0][:7], found[-1][1])
    plain = PLAIN_RESULT.findall(text or "")
    return (commit[:7], plain[-1]) if plain and commit else None


def branch_tip(root, branch):
    """branch's commit, short, or None (it may be gone already)."""
    out = git("rev-parse", "--short=7", branch, root=root) if branch else None
    return out.stdout.strip() if out is not None and out.returncode == 0 and out.stdout.strip() else None


RESPONSE_FIELD = re.compile(
    r"^[ \t]*[-*]?[ \t]*(Follow-up|For the integrator|Changed from the brief|Behaviour choices|From FreeCAD|Origin|Result):[ \t]*(.*)"
)
RESPONSE_HEADING = re.compile(r"(?m)^(?:#{1,6}[ \t]+Response\b|\*\*Response\b|Response (?:—|from\b)|Response[ \t]*(?:\([^)\n]*\))?[ \t]*:[ \t]*$)")
RESOLUTION_HEADING = re.compile(r"(?m)^(?:(?:#{1,6}[ \t]+)?Resolution\b[ \t]*:?)")
FOLLOW_UPS = follow_up_file.FILE
FOLLOW_UPS_HEADER = follow_up_file.HEADER
FOLLOW_UP_ROW = follow_up_file.ROW


def response_values(text, field):
    """Join each field's continuation lines up to a blank line or the next field."""
    values = []
    parts = []
    active = False
    for line in (text or "").splitlines():
        match = RESPONSE_FIELD.match(line)
        if match or not line.strip():
            if parts:
                values.append(" ".join(parts))
                parts = []
            active = bool(match and match[1] == field)
            if active and match[2].strip():
                parts.append(match[2].strip())
        elif active:
            parts.append(line.strip())
    if parts:
        values.append(" ".join(parts))
    return values


def follow_ups(text):
    """A response's "Follow-up: <what>" lines (a leading "- " allowed)."""
    return response_values(_response_body(text, fallback_all=True), "Follow-up")


def for_integrator(text):
    """A response's "For the integrator: <what>" lines."""
    return response_values(_response_body(text, fallback_all=True), "For the integrator")


def _strip_fenced_blocks(text):
    """Remove Markdown fenced code blocks (``` or ~~~) so quoted examples aren't read as response lines."""
    out, fence = [], None
    for line in (text or "").splitlines():
        m = re.match(r"^[ \t]*(`{3,}|~{3,})(.*)$", line)
        if fence is None:
            if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
                fence = (m.group(1)[0], len(m.group(1)))
                continue
            out.append(line)
        else:
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1] and not m.group(2).strip():
                fence = None
    return "\n".join(out)


def _response_body(text, fallback_all=False):
    """The response portion of a handoff entry (from its Response heading onward), without fenced code blocks.
    With fallback_all, an entry with no Response heading falls back to the full cleaned text."""
    cleaned = _strip_fenced_blocks(text)
    m = RESPONSE_HEADING.search(cleaned)
    if not m:   # a bare "Response (who, branch): text...", "Response: text..." or "Response (who)" line starting a
        # paragraph (or after a --- rule), as review prints it: take the last one (H633; H634 found H620 and H632 missed the same way). A
        # "Response: ..." line inside the brief's own Request paragraph is an example, not the response.
        m = ([None] + list(re.finditer(r"(?:(?<=\n\n)|(?<=\n---\n)|\A)Response\b", cleaned)))[-1]
    if m:
        return cleaned[m.start():]
    return cleaned if fallback_all else ""


def changed_from_brief(text):
    """A response's "Changed from the brief: <what>" lines (P44), scoped to the response and outside code blocks."""
    return response_values(_response_body(text), "Changed from the brief")


PARTIAL_MARK = re.compile(r"(?m)\bPARTIAL\b|\b(?:[Ii]s|[Aa]re|[Ww]as|[Ww]ere|half|part|rest) not started\b"
                          r"|(?:^|(?<=[.:;] ))[ \t]*[-*]?[ \t]*\**Not done\b[^\n:.]{0,80}:")


def partial_marks(text):
    """The phrases where a response says the job is only partly done (H634): "PARTIAL", "the viewport half is not
    started", "Not done: ..." (capitals as written: "partial" in prose is usually about something else)."""
    body = _response_body(text)
    marks = []
    for m in PARTIAL_MARK.finditer(body):
        said = " ".join((m[0] + body[m.end():].split("\n", 1)[0]).split()).strip("-* ")
        marks.append(said if len(said) <= 100 else said[:99] + "…")
    return marks


def behaviour_choices(text):
    """A response's "Behaviour choices: <what>" lines (P103), scoped to the response and outside code blocks."""
    return response_values(_response_body(text), "Behaviour choices")


def origin_lines(text):
    """Origin: lines from Resolution (which wins if present) or Response, outside fenced code blocks."""
    cleaned = _strip_fenced_blocks(text)
    m = RESOLUTION_HEADING.search(cleaned)
    if m:
        res_origins = response_values(cleaned[m.end():], "Origin")
        if res_origins:
            return res_origins
    return response_values(_response_body(text), "Origin")


def parse_origin(value):
    """Parse an Origin response line's value into {'job': 'H0NN', 'PR<n>' or None, 'cause': str}. A pull request
    named with no H job ("T345 (PR #10, 1f3570fa) design") counts against that PR's row (H636)."""
    head = re.split(r"\s+(?:—|--|-)\s+|\s*—\s*", (value or "").strip(), maxsplit=1)[0]
    m_job = re.search(r"\b(H\d+[a-z]*)\b", head, re.I) or re.search(r"\b(PR)\s*#\s*(\d+)\b", head, re.I)
    m_cause = (re.search(r"\b(coder|brief|design|older|unknown)\b", head, re.I)
               or re.search(r"\bcause:?\s*(coder|brief|design|older)\b", value or "", re.I))   # "H394 — ... Cause: coder." (H573)
    return {
        "job": "".join(g for g in m_job.groups() if g).upper() if m_job else None,
        "cause": m_cause.group(1).lower() if m_cause else "unknown",
    }


def origins(text):
    """Parsed {job, cause} dicts from Origin: lines (Resolution wins over Response)."""
    return [parse_origin(v) for v in origin_lines(text)]


def review_base(root, branch):
    """(base, merged_in): the commit branch's work is measured from. Not merged yet: its merge-base with main.
    Already merged (no commits ahead, H461): the merge-base with the first parent of the main commit that took it in,
    so a merged branch still shows what it brought."""
    if git("rev-list", "--count", f"main..{branch}", root=root).stdout.strip() != "0":
        return git("merge-base", "main", branch, root=root).stdout.strip(), None
    took = git("rev-list", "--first-parent", "--ancestry-path", f"{branch}..main", root=root).stdout.split()
    if not took:
        return git("merge-base", "main", branch, root=root).stdout.strip(), None
    merge = took[-1]
    return git("merge-base", f"{merge}^1", branch, root=root).stdout.strip(), merge


def review_brief(root, branch, base, name=None):
    """(rel, text): the job's brief as the branch has it: docs/handoff/<name> (the queue's record), else the one
    docs/handoff/ file the branch changed."""
    rels = [f"{handoff.FOLDER}/{name}"] if name else []
    rels += [f for f in git("diff", "--name-only", base, branch, "--", handoff.FOLDER, root=root).stdout.split()
             if f not in rels]
    for rel in rels:
        out = git("show", f"{branch}:{rel}", root=root)
        if out.returncode == 0:
            return rel, out.stdout
    return None, ""


def review(root, jid, out=print):
    """H461: everything the integrator reads before merging job jid, in one print: branch, commits, diffstat, the
    whole Response section, then its Changed from the brief / Behaviour choices / Follow-up / For the integrator
    lines and any files outside Touches, each on its own line. False if the job's branch can't be found."""
    rec = job.read_state(job.state_path(root))["jobs"].get(jid) or {}
    branch = rec.get("branch")
    if not branch:
        found = git("branch", "--list", "--format=%(refname:short)", f"*/{jid.lower()}-*", root=root).stdout.split()
        branch = found[0] if len(found) == 1 else None
    if not branch or git("rev-parse", "-q", "--verify", branch, root=root).returncode:
        out(f"== {jid}: no branch found" + (f" ({rec.get('branch')} is gone)" if rec.get("branch") else ""))
        return False
    base, merged_in = review_base(root, branch)
    stacked = rec.get("base")                    # a job started on another job's branch: leave that one's work out
    if not stacked or git("rev-parse", "-q", "--verify", stacked, root=root).returncode:
        stacked = None
    not_ = [base] + ([stacked] if stacked else [])
    commits = git("log", "--format=%h %s", branch, "--not", *not_, root=root).stdout.splitlines()
    files = None                                 # stacked: the files its own commits changed, not the base job's
    if stacked:
        files = sorted(set(git("log", "--no-merges", "--format=", "--name-only", branch, "--not", *not_,
                               root=root).stdout.split()))
    head = f"== {jid} ({rec.get('state', 'not in the queue')}"
    head += f", {rec['agent']}" if rec.get("agent") else ""
    out(head + f"): {branch}")
    if merged_in:
        out(f"already merged in {merged_in[:8]}; showing what it brought")
    if stacked:
        out(f"started on {stacked}: showing only its own commits")
    out(f"commits{' ahead of ' + (stacked or 'main') if not merged_in else ''}: {len(commits)}")
    for c in commits:
        out(f"  {c}")
    if files is not None:
        out(f"diffstat of its own commits' files (lines may include {stacked}'s):")
    out(git("diff", "--stat=120", base, branch, "--", *(files or []), root=root).stdout.rstrip()
        if files != [] else "(no files)")
    rel, text = review_brief(root, branch, base, rec.get("handoff"))
    if not rel:
        out("brief: none found on the branch")
    else:
        out(f"brief: {rel}")
        m = RESPONSE_HEADING.search(text)
        if not m:   # some workers write a bare "Response: ..." line after the brief: take the last one
            m = ([None] + list(re.finditer(r"(?m)^Response\b", text)))[-1]
        out("-- response --")
        out(text[m.start():].rstrip() if m else "(no Response section)")
        out("-- to read --")
    orig_vals = origin_lines(text) if rel else []
    marks = [("changed", changed_from_brief(text)), ("behaviour", behaviour_choices(text)),
             ("follow-up", follow_ups(text) if rel else []), ("for the integrator", for_integrator(text) if rel else []),
             ("origin", orig_vals), ("partial", partial_marks(text) if rel else [])]
    for label, values in marks:
        for v in values:
            out(f"{label}: {v}")
    if rel and marks[-1][1]:
        out("partial: the rest goes in a new brief with `Finishes: " + jid + "`, so its cost is charged here (H634)")
    finishes = handoff.finishes(text) if rel else None
    if finishes:
        out(f"finishes: {finishes} (its cost is added to that job's in the review)")
    missing_origin = bool(rel and job.is_bug_or_fix(text) and not orig_vals)
    if missing_origin:
        out("origin: missing (no Origin line for Kind: bug/fix)")
    extra = outside_touches(root, branch, base, changed=files)
    if extra:
        out("OUTSIDE ITS TOUCHES LIST: " + ", ".join(extra))
    if not any(v for _, v in marks) and not extra and not missing_origin:
        out("nothing flagged: no brief changes, behaviour choices, follow-ups or files outside Touches")
    return True


def add_follow_ups(root, items, date=None):
    """Append each (hid, what) to docs/follow-ups.md, made with its header if missing; a line already there (same
    entry and text, any date) isn't added twice. Returns the lines added."""
    p = os.path.join(root, FOLLOW_UPS)
    text = open(p, encoding="utf-8").read() if os.path.isfile(p) else FOLLOW_UPS_HEADER + "(none)\n"
    have = {(m[1], follow_up_file.ANCHOR.sub("", m[2]))
            for m in map(FOLLOW_UP_ROW.match, follow_up_file.open_rows(text))}
    date = date or time.strftime("%Y-%m-%d")
    added = []
    for hid, what in items:
        what = " ".join(what.split())
        if (hid, what) not in have:
            have.add((hid, what))
            added.append(f"- {hid} ({date}): {what} ^{follow_up_file.anchor(hid, what)}")
    if not added:
        return []
    text = re.sub(r"(?m)^\(none\)\n?", "", text).rstrip("\n") + "\n"
    if not follow_up_file.open_rows(text) and not text.endswith("\n\n"):
        text += "\n"
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text + "\n".join(added) + "\n")
    return added


def header_items(text, field):
    """T<n> IDs named on a header line (`Item:` / `Completes:`) or in the Author metadata line."""
    out = []
    for line in (text or "").splitlines():
        if RESPONSE_HEADING.match(line):
            break
        if line.startswith("Author:") and " | " in line:
            for part in line.split(" | "):
                if part.strip().startswith(f"{field}:"):
                    out.extend(re.findall(r"\bT\d+\b", part))
        elif re.match(rf"^{re.escape(field)}:\s*", line):
            out.extend(re.findall(r"\bT\d+\b", line))
    return out


def entry_item(text, statuses):
    """The Work list item an entry's result belongs to: the --status item its heading or Item:/Completes: line
    names, the only --status item, or the T<n> its heading or Item:/Completes: line names."""
    head = re.search(r"(?m)^### .*$", text or "")
    named = re.findall(r"\bT\d+\b", head.group(0)) if head else []
    for tid in header_items(text, "Item") + header_items(text, "Completes"):
        if tid not in named:
            named.append(tid)
    hit = [t for t in statuses if t in named]
    if hit:
        return hit[0]
    if len(statuses) == 1:
        return statuses[0]
    return named[0] if named else None


RESULT_SUMMARY_LIMIT = 160


def clean_result_text(rest):
    rest = rest.replace("|", "/").rstrip()
    return rest if rest.endswith(".") else rest + "."


def format_result_summary(tid, hid, commit, rest, merge, limit=RESULT_SUMMARY_LIMIT):
    text = clean_result_text(rest)
    if len(text) > limit:
        text = text[:limit - 1] + "…"
    return f"{tid} ({hid}): Result ({commit}, merged {merge}): {text}"


def record_result(root, tid, commit, rest, merge, step=None):
    """Append "Result (<commit>, merged <merge>[, step merged (<hid>)]): <rest>" to tid's Work list file (or table row).
    Returns (the file changed or None, what happened)."""
    rest = clean_result_text(rest)
    tag = f"merged {merge}, {step}" if step else f"merged {merge}"
    wdir = os.path.join(root, sort_decision_log.WORK_DIR)
    entry = sort_decision_log.read_entry(wdir, tid) if sort_decision_log.is_work_id(tid) else None
    if entry is not None:
        if f"Result ({commit}" in entry["result"]:
            return None, f"{tid}: result {commit} is already in its row"
        add = f"Result ({commit}, {tag}): {rest}"
        new_result = f"{entry['result']} {add}" if entry["result"] else add
        content = sort_decision_log.format_work(
            tid, entry["body"], entry["meta"].get("Status", "Open"),
            covers=entry["meta"].get("Covers", ""),
            jobs=entry["meta"].get("Jobs", ""),
            result=new_result,
            details=entry["details"],
        )
        sort_decision_log.write_entry(wdir, tid, content)
        return f"{sort_decision_log.WORK_DIR}/{tid}.md", f"{tid}: added {add[:100]}{'...' if len(add) > 100 else ''}"
    for rel in (LOG, ARCHIVE):
        p = os.path.join(root, rel)
        if not os.path.isfile(p):
            continue
        lines = open(p, encoding="utf-8").read().split("\n")
        i = sort_decision_log.find_row(lines, tid)
        if i is None:
            continue
        c = sort_decision_log.cells(lines[i])
        if f"Result ({commit}" in c[-1]:
            return None, f"{tid}: result {commit} is already in its row"
        add = f"Result ({commit}, {tag}): {rest}"
        c[-1] = f"{c[-1]} {add}" if c[-1] else add
        lines[i] = sort_decision_log.make_row(c)
        open(p, "w", encoding="utf-8").write("\n".join(lines))
        return rel, f"{tid}: added {add[:100]}{'...' if len(add) > 100 else ''}"
    return None, f"{tid}: not in the decision log"


@dataclass
class Integration:
    """Transient run context; payload keeps the existing on-disk continuation format."""
    argv: list
    root: str
    name: str
    branch: str = ""
    jid: str | None = None
    delivers: str | None = None
    base: str = ""
    subject: str = ""
    settled: tuple | None = None
    conflicts: list = field(default_factory=list)
    bumped: tuple | None = None
    extra: list = field(default_factory=list)
    statuses: list = field(default_factory=list)
    seen_unnumbered: set = field(default_factory=set)
    answered: list = field(default_factory=list)
    payload: dict = field(default_factory=dict)
    drafted: bool = False
    exit_code: int | None = None
    last_said: str = ""

    def say(self, text):
        self.last_said = text
        print("integrate: " + text, flush=True)

    def stop(self, code):
        self.exit_code = code
        return self


def run_steps(s, steps):
    for step in steps:
        s = step(s)
        if s.exit_code is not None:
            return s.exit_code
    return 0


# Execution order and constraints (also checked by test_integrate.py):
# - Preflight the log's subject questions before merging, so a question leaves main untouched.
# - Settle and check all conflicts before staging: git add clears the unmerged mark even with markers left.
# - Discover answered entries, then number before reading/archiving them: their paths and cited IDs can change.
# - Capture Result/Follow-up/Changed lines before archiving; apply statuses and rebuild lists afterwards.
# - Keep the existing gate BEFORE the brief-change pause: its saved tree is what --continue checks. The pause
#   precedes the commit; continuation refuses any change since instead of repeating the gate.
# - Commit before deleting jobs/worktrees; record results with that merge's ID, then show them before any push.
def main(argv):
    if argv and argv[0] == "--batch":
        return batch_main(argv[1:])
    if argv and argv[0] == "--continue":
        return resume(argv[1:])
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if not argv or argv[0].startswith("-") or "--as" not in argv:
        print(__doc__)
        return 2
    branch, name = argv[0], argv[argv.index("--as") + 1]
    jid = argv[argv.index("--job") + 1] if "--job" in argv and argv.index("--job") + 1 < len(argv) else None
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    s = Integration(argv, root, name, branch, jid)
    return record_stop(s, run_steps(s, MERGE_STEPS + FINISH_STEPS))


DRAWINGS = "04_Napkin_Drawings"


def commit_drawings(root, say=print):
    """William's drawings saved on main (new or changed .FCStd under 04_Napkin_Drawings) are committed as they are,
    so they never stop a merge (William, 2026-12-06). Anything else uncommitted still does."""
    out = git("status", "--porcelain", "-z", "--untracked-files=all", "--", DRAWINGS, root=root).stdout
    names = [e[3:] for e in out.split("\0") if len(e) > 3 and "D" not in e[:2] and e.endswith(".FCStd")]
    if not names:
        return []
    git("add", "--", *names, root=root)
    label = ", ".join(os.path.splitext(os.path.basename(n))[0] for n in names)
    message = f"William's drawing{'s' if len(names) > 1 else ''}: {label} (saved {time.strftime('%m-%d')})"
    if git("-c", "core.hooksPath=.githooks", "commit", "-q", "-m", message, "--", *names, root=root).returncode:
        say(f"couldn't commit William's drawings ({label}): commit them by hand")
        return []
    say(f"committed {message}")
    return names


def commit_godot_uids(root, say=print):
    """Godot writes a .uid beside each script it loads; a test run on main leaves one untracked for each script a job
    merged without its .uid. Those whose script is tracked are committed as they are, like the 162 already kept."""
    out = git("ls-files", "--others", "--exclude-standard", "-z", "--", "viewport", root=root).stdout
    names = [n for n in out.split("\0") if n.endswith(".uid")
             and not git("ls-files", "--error-unmatch", "--", n[:-4], root=root).returncode]
    if not names:
        return []
    git("add", "--", *names, root=root)
    message = f"Godot's .uid files for {len(names)} tracked script{'s' if len(names) > 1 else ''}"
    if git("-c", "core.hooksPath=.githooks", "commit", "-q", "-m", message, "--", *names, root=root).returncode:
        say("couldn't commit Godot's .uid files: commit them by hand")
        return []
    say(f"committed {message}")
    return names


def check_start(s):
    root, name, branch, jid, say = s.root, s.name, s.branch, s.jid, s.say
    if not integrator.touch(integrator.lock_path(root), name, out=say):
        return s.stop(1)
    if git("branch", "--show-current", root=root).stdout.strip() != "main":
        say("run this in the checkout that has main"); return s.stop(1)
    commit_drawings(root, say)
    commit_godot_uids(root, say)
    if git("status", "--porcelain", "--untracked-files=no", root=root).stdout.strip():
        say("main has uncommitted changes: commit or put them away first"); return s.stop(1)
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", root=root).returncode != 0 and os.path.isfile(state_file(root)):
        os.remove(state_file(root))
    delivers = None
    if jid:
        delivers = job_branch(root, jid)
        if not delivers:
            say(f"--job {jid}: no such job in the queue (nothing merged)"); return s.stop(1)
        if delivers != branch and git("merge-base", "--is-ancestor", delivers, branch, root=root).returncode:
            say(f"--job {jid}: its branch {delivers} isn't all in {branch} (nothing merged)"); return s.stop(1)
    s.delivers = delivers
    return s


def prepare_log(s):
    root, branch, argv, say = s.root, s.branch, s.argv, s.say
    base = git("merge-base", "main", branch, check=True, root=root).stdout.strip()
    subject = git("log", "-1", "--format=%s", branch, root=root).stdout.strip()
    subjects = dict(argv[i + 1].split("=", 1) for i, a in enumerate(argv) if a == "--subject" and i + 1 < len(argv))
    show = lambda ref, rel: git("show", f"{ref}:{rel}", root=root).stdout
    log_changed = bool(git("diff", "--name-only", base, branch, "--", LOG, ARCHIVE, root=root).stdout.strip())
    # Main unchanged since the branch's base: git's own merge takes the branch's log, nothing to settle (and a branch
    # that changes the log's layout, like H152, then merges without main's older tools reading the new layout).
    main_changed = bool(git("diff", "--name-only", base, "HEAD", "--", LOG, ARCHIVE, root=root).stdout.strip())
    settled = None
    if log_changed and main_changed and not old_layout(show("HEAD", LOG)):
        settled, asks = settle_log((show("HEAD", LOG), show("HEAD", ARCHIVE)), (show(base, LOG), show(base, ARCHIVE)),
                                   (show(branch, LOG), show(branch, ARCHIVE)), subjects)
        if asks:
            for key, area, text in asks:
                say(f"which subject is {key} ({area}): {text[:90]}")
            say("run again with --subject <ID>=<subject> for each (nothing merged yet); subjects: "
                + ", ".join(subject_names(show("HEAD", LOG))))
            return s.stop(1)

    s.base, s.subject, s.settled = base, subject, settled
    return s


def settle_status_only_briefs(root, base, branch, conflicts):
    """A brief in docs/handoff/ that conflicts only because main changed its Author/Status line since the branch
    left (queued -> open on unblocking, while the job had already been taken) takes the branch's copy, which carries
    the job's own status and response. Returns the files written."""
    done = []
    for f in conflicts:
        if not (f.startswith("docs/handoff/") and f.endswith(".md")):
            continue
        ours, old = (git("show", f"{ref}:{f}", root=root) for ref in ("HEAD", base))
        theirs = git("show", f"{branch}:{f}", root=root)
        if ours.returncode or old.returncode or theirs.returncode:
            continue
        a, b = ours.stdout.splitlines(), old.stdout.splitlines()
        if len(a) != len(b) or any(x != y and not (x.startswith("Author:") and y.startswith("Author:"))
                                   for x, y in zip(a, b)):
            continue
        open(os.path.join(root, f), "w", encoding="utf-8").write(theirs.stdout)
        done.append(f)
    return done


def merge_branch(s):
    root, branch = s.root, s.branch
    git("merge", "--no-ff", "--no-commit", branch, root=root)
    conflicts = git("diff", "--name-only", "--diff-filter=U", root=root).stdout.split()
    s.conflicts = conflicts
    return s


def branch_worktree(root, branch):
    """The path of the worktree that has `branch` checked out, or None."""
    path = None
    for line in git("worktree", "list", "--porcelain", root=root).stdout.splitlines():
        if line.startswith("worktree "):
            path = line[9:]
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def move_conflict_to_branch(s, left):
    """A conflict nobody here can settle (H334): main is never left mid-merge. Abort the merge on main, merge main into
    the branch in its worktree and leave the conflict markers there for the integrator to settle and commit."""
    root, branch, say = s.root, s.branch, s.say
    git("merge", "--abort", root=root)
    git("reset", "--hard", "HEAD", root=root)    # main was clean at the start; drop what settling steps rewrote
    wt = branch_worktree(root, branch)
    again = f"commit the settled files, then run MERGE_JOB.py {branch} --as {shlex.quote(s.name)} again"
    if not wt:
        say(f"conflicts to settle by hand: {', '.join(left)}. Main is clean (merge aborted); {branch} has no worktree: "
            f"check it out, git merge main there, settle, and {again}")
        return False
    if git("status", "--porcelain", "--untracked-files=no", root=wt).stdout.strip():
        say(f"conflicts to settle by hand: {', '.join(left)}. Main is clean (merge aborted); {wt} has uncommitted changes, "
            f"so main was not merged into it: commit them, git merge main there, settle, and {again}")
        return False
    git("merge", "--no-edit", "main", root=wt)
    there = git("diff", "--name-only", "--diff-filter=U", root=wt).stdout.split()
    say(f"conflicts to settle by hand: {', '.join(left)}. Main is clean (merge aborted). main is merged into {branch} in "
        f"{wt}, with conflict markers in: {', '.join(there) or '(none left: commit the merge there)'}; settle them and {again}")
    return False


def settle_follow_ups(root, base, branch):
    """Resolve a follow-up list conflict when the branch only removed anchored rows."""
    def at(revision):
        return git("show", f"{revision}:{FOLLOW_UPS}", root=root).stdout

    old, theirs = at(base), at(branch)
    anchors = {
        match[1] for line in follow_up_file.open_rows(theirs) if (match := follow_up_file.ANCHOR.search(line))
    }
    removed = {match[1] for line in follow_up_file.open_rows(old)
               if (match := follow_up_file.ANCHOR.search(line)) and match[1] not in anchors}
    if not removed or follow_up_file.close(old, removed)[0] != theirs:
        return False
    Path(root, FOLLOW_UPS).write_text(follow_up_file.close(at("HEAD"), removed)[0])
    return True


def settle_conflicts(s):
    root, branch, base, settled, conflicts, say = s.root, s.branch, s.base, s.settled, s.conflicts, s.say
    show = lambda ref, rel: git("show", f"{ref}:{rel}", root=root).stdout
    if handoff.HANDOFF in conflicts:
        if not settle_handoff(root, branch, base):
            move_conflict_to_branch(s, [handoff.HANDOFF]); return s.stop(1)
        say(f"{handoff.HANDOFF}: kept main's (the branch had only changed the old generated lists)")
    if os.path.isfile(os.path.join(root, handoff.HANDOFF)):
        handoff.split(root)
    if settled and (LOG in conflicts or ARCHIVE in conflicts or old_layout(show(branch, LOG))):
        open(os.path.join(root, LOG), "w", encoding="utf-8").write(settled[0])
        open(os.path.join(root, ARCHIVE), "w", encoding="utf-8").write(settled[1])
        say("settled the decision log (main's two files, plus the branch's own rows and Details sections"
            + (", placed by subject from its pre-P23 layout)" if old_layout(show(branch, LOG)) else ")"))
    elif LOG in conflicts:
        ours = git("show", f"HEAD:{LOG}", root=root).stdout
        merged = carry_rows(ours, git("show", f"{base}:{LOG}", root=root).stdout, git("show", f"{branch}:{LOG}", root=root).stdout)
        open(os.path.join(root, LOG), "w", encoding="utf-8").write(merged)
        say("settled 03_Past_Decisions/decision-log.md (main's, plus the branch's own rows and Details sections)")
    number_ids.tidy_log(root)
    if job.BOARD in conflicts:
        text, clashes = settle_board(git("show", f"HEAD:{job.BOARD}", root=root).stdout,
                                     git("show", f"{base}:{job.BOARD}", root=root).stdout,
                                     git("show", f"{branch}:{job.BOARD}", root=root).stdout)
        if clashes:
            move_conflict_to_branch(s, [job.BOARD]); return s.stop(1)
        open(os.path.join(root, job.BOARD), "w", encoding="utf-8").write(text)
        say("settled BOARD.md (main's Order line, job table and Notes, the branch's other sections; the table is rebuilt below)")
    elif git("diff", "--quiet", base, branch, "--", job.BOARD, root=root).returncode != 0:
        bpath = os.path.join(root, job.BOARD)
        ours_r = git("show", f"HEAD:{job.BOARD}", root=root)
        if ours_r.returncode == 0 and os.path.isfile(bpath):
            merged = open(bpath, encoding="utf-8").read()
            text, changed = keep_board_ours(ours_r.stdout, merged)
            if text != merged:
                open(bpath, "w", encoding="utf-8").write(text)
                say(f"kept main's Order line, job table and Notes in BOARD.md (the branch had changed {', '.join(changed)})")
    briefs = settle_status_only_briefs(root, base, branch, conflicts)
    for f in briefs:
        say(f"{f}: took the branch's (main had only changed its Status line, e.g. on unblocking it)")
    settled_paths = {sort_decision_log.RULINGS_DIR + "/" + ident + ".md"
                     for ident in sort_decision_log.move_process_rulings(root, out=say)} | set(briefs)
    if FOLLOW_UPS in conflicts and settle_follow_ups(root, base, branch):
        settled_paths.add(FOLLOW_UPS)
        say(f"settled {FOLLOW_UPS} by closing the branch's follow-ups on main")
    # Before staging anything: staging clears git's "unmerged" mark even with conflict markers still in a file.
    left = [f for f in conflicts if f not in (handoff.HANDOFF, LOG, ARCHIVE, job.BOARD, dependency_map.OUTPUT)
            and f not in settled_paths]
    if left:
        move_conflict_to_branch(s, left); return s.stop(1)
    if dependency_map.OUTPUT in conflicts:      # generated: the generator's answer, from the merged code (H418)
        open(os.path.join(root, dependency_map.OUTPUT), "w", encoding="utf-8").write(dependency_map.render_map(Path(root)))
        say(f"settled {dependency_map.OUTPUT} (rebuilt by tools/dependency_map.py from the merged code)")
    marked = [f for f in conflicts if has_markers(os.path.join(root, f))]
    if marked:
        move_conflict_to_branch(s, marked); return s.stop(1)
    git("add", "-A", root=root)

    return s


def check_touches(s):
    root, base, branch, say = s.root, s.base, s.branch, s.say
    bumped = renumber_protocol(root, base, branch)
    if bumped:
        say(f"protocol version: the branch's {bumped[0]} is {bumped[1]} on main (main moved on since it left; A35)")
    extra = outside_touches(root, branch, base)
    if extra:
        say("OUTSIDE ITS TOUCHES LIST: " + ", ".join(extra) + " (check the job's response says why)")
    s.bumped, s.extra = bumped, extra
    return s


def _number_out(s):
    """Forward number_ids output, printing any 'not numbered:' summary at most once per run/batch (H222)."""
    def _emit(line):
        if line == "no placeholders":
            return
        if line.startswith("not numbered: "):
            if "not_numbered" in s.seen_unnumbered:
                return
            s.seen_unnumbered.add("not_numbered")
        s.say(line)
    return _emit


def number_entries(s):
    root, branch, base, argv, say = s.root, s.branch, s.base, s.argv, s.say
    statuses = [argv[i + 1].split("=", 1) for i, a in enumerate(argv)
                if a == "--status" and i + 1 < len(argv) and "=" in argv[i + 1]]
    answered = answered_by(root, branch, base)
    # Number first (H060): an entry named H-new-N-slug.md is H0NN by the time its Result and follow-ups are recorded.
    numbers = number_ids.apply(root, out=_number_out(s))
    sort_decision_log.move_process_rulings(root, out=say)
    answered = [numbered(rel, numbers) for rel in answered]
    statuses = [[numbered(t, numbers), s] for t, s in statuses]
    s.answered, s.statuses = answered, statuses
    return s


def archive_entries(s):
    root, answered, statuses, say = s.root, s.answered, s.statuses, s.say
    status_tids = {t for t, _ in statuses}
    results, missing, later, now, changed, behaviour, completes = [], [], [], [], [], [], []
    metrics_jobs = []
    tip = branch_tip(root, getattr(s, "branch", None))
    anchors = set().union(*(follow_up_file.references(body) for _, body, _ in handoff.staged_briefs(root)))
    for rel in answered:
        text = open(os.path.join(root, rel), encoding="utf-8").read()
        hid, got, tid = entry_id(text, rel), result_line(text, tip), entry_item(text, [t for t, _ in statuses])
        anchors.update(follow_up_file.references(text))
        metrics_jobs.append(hid)
        for c_tid in header_items(text, "Completes"):
            if c_tid not in status_tids and c_tid not in completes:
                completes.append(c_tid)
        later += [(hid, w) for w in follow_ups(text)]
        now += [(hid, w) for w in for_integrator(text)]
        changed += [(hid, w) for w in changed_from_brief(text)]
        behaviour += [(hid, w) for w in behaviour_choices(text)]
        if got and tid:
            results.append((hid, tid) + got)
        else:
            missing.append(f"{hid} ({'no Result line in its response' if not got else 'no Work list item: give --status T<n>=...'})")
        say(f"resolved and archived {resolve(root, rel)}")
    path = Path(root, FOLLOW_UPS)
    if anchors and path.is_file():
        closed, removed = follow_up_file.close(path.read_text(), anchors)
        if removed:
            path.write_text(closed)
            say(f"follow-ups: {len(removed)} closed in {FOLLOW_UPS}")
    added = add_follow_ups(root, later)
    if added:
        say(f"follow-ups: {len(added)} added to {FOLLOW_UPS}")
    s.payload.update(results=results, missing=missing, now=now, changed=changed, behaviour=behaviour,
                     completes=completes, metrics_jobs=metrics_jobs)
    return s


def update_statuses(s):
    root, statuses, say = s.root, s.statuses, s.say
    for tid, status in statuses:        # --status T33=Done: the integrator's verdict for the item the branch did
        say(set_status(root, tid, status))
    number_ids.apply(root, out=_number_out(s))
    return s


def rebuild_and_check(s):
    root, say = s.root, s.say
    bpath = os.path.join(root, job.BOARD)
    if os.path.isfile(bpath) and job.START in open(bpath, encoding="utf-8").read():
        job.board(root, out=say)
    else:
        for line in sort_decision_log.board_statuses(root):
            say(line)
    number_ids.tidy_log(root)
    log_path = Path(root, LOG)
    if log_path.is_file():
        old = log_path.read_text()
        regenerated = tunables.refresh(root, old)
        if regenerated != old:
            log_path.write_text(regenerated)
    git("add", "-A", root=root)
    arch = os.path.join(root, ARCHIVE)
    rdir = os.path.join(root, sort_decision_log.RULINGS_DIR)
    wdir = os.path.join(root, sort_decision_log.WORK_DIR)
    qdir = os.path.join(root, sort_decision_log.QUESTIONS_DIR)
    has_r = os.path.isdir(rdir) or sort_decision_log.comitatus_rulings_dir(root)
    problems = sort_decision_log.check_files(
        open(os.path.join(root, LOG), encoding="utf-8").read(),
        open(arch, encoding="utf-8").read() if os.path.isfile(arch) else None,
        rulings_dir=sort_decision_log.ruling_dirs(root) if has_r else None,
        work_dir=wdir if os.path.isdir(wdir) else None,
        questions_dir=qdir if os.path.isdir(qdir) else None,
    )
    if problems:
        say("fix these, then commit by hand:\n  " + "\n  ".join(problems)); return s.stop(1)

    return s


def _build_merge_state(s):
    msg = f"Merge {s.branch}: {s.subject}\n\nMerged by tools/integrate.py ({s.name})."
    if s.bumped:
        msg += f" Protocol version {s.bumped[0]} renumbered to {s.bumped[1]}."
    if s.extra:
        msg += "\nOutside its Touches list: " + ", ".join(s.extra) + "."
    for hid, what in s.payload.get("changed", []):
        msg += f"\nChanged from the brief ({hid}): {what}"
    for hid, what in s.payload.get("behaviour", []):
        msg += f"\nBehaviour choices ({hid}): {what}"
    s.payload.update(branch=s.branch, job_branch=s.delivers if s.delivers != s.branch else None, msg=msg)


def run_gate(s):
    root, argv, say = s.root, s.argv, s.say
    _build_merge_state(s)
    if "--no-gate" not in argv:
        gate = os.path.join(root, "tools", "gate.sh") if os.path.exists(os.path.join(root, "tools", "gate.sh")) else os.path.join(HERE, "gate.sh")
        rc, output = job.stream_command([gate], root)
        verdict = (output.strip().split("\n") or [""])[-1]
        say(verdict)
        if rc != 0:
            s.payload["gate_failed"] = True
            save_state(root, s.payload)
            print(output[-2000:], flush=True)
            cont = ("python3 tools/MERGE_JOB.py --continue --regate --as " + s.name
                    + (" --push" if "--push" in argv else "") + (" --yes" if "--yes" in argv else ""))
            say("the merge is left uncommitted (fix it, then: " + cont + ")"); return s.stop(1)
    return s


def pause_for_brief(s):
    name, argv, say = s.name, s.argv, s.say
    now, changed, behaviour = s.payload["now"], s.payload.get("changed", []), s.payload.get("behaviour", [])
    if changed and "--reviewed" in argv:     # P105: read before the merge, so print them and go on
        say("changes from the brief (reviewed before the merge, P105):")   # record_results prints the rest once
        for hid, what in changed:
            print(f"  {hid}: changed: {what}")
        return s
    if changed:
        save_state(s.root, s.payload)         # P44: the staged merge waits for the brief-change review
        say("for you now:")
        for hid, what in now:
            print(f"  {hid}: {what}")
        for hid, what in changed:
            print(f"  {hid}: changed: {what}")
        for hid, what in behaviour:
            print(f"  {hid}: behaviour: {what}")
        cont = ("python3 tools/MERGE_JOB.py --continue --as " + name
                + (" --push" if "--push" in argv else "") + (" --yes" if "--yes" in argv else ""))
        ids = list(dict.fromkeys(hid for hid, _ in changed))
        ret_id = s.jid or (ids[0] if len(ids) == 1 else "<id>")
        say("the merge is staged, not committed (P44): check each change from the brief above; accept with "
            + cont + f', or put the job back with python3 tools/RETURN_JOB.py {ret_id} "<notes>"')
        return s.stop(0)
    return s


STATE = "napkin-integrate.json"     # a paused merge (P44), beside the job queue's state


def state_file(root):
    common = git("rev-parse", "--git-common-dir", root=root).stdout.strip()
    return os.path.join(root, common, STATE) if not os.path.isabs(common) else os.path.join(common, STATE)


def save_state(root, state):
    state.setdefault("tree", git("write-tree", root=root).stdout.strip())   # what the gate passed on
    with open(state_file(root), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=1)


def resume(argv):
    """integrate.py --continue [--regate] --as <name> [--push [--yes]]: commit a merge that stopped for brief
    changes (P44), a gate failure, or a refused commit, then finish the rest."""
    if "--as" not in argv:
        print(__doc__)
        return 2
    name = argv[argv.index("--as") + 1]
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    s = Integration(argv, root, name)
    return record_stop(s, run_steps(s, (load_continuation,) + FINISH_STEPS))


def record_stop(s, rc):
    """A merge that started and then stopped short goes in the integrator's Log, so the next integrator sees it
    (H615). A stop before the merge began (no lock, wrong checkout) isn't an action."""
    branch = s.branch or s.payload.get("branch", "")
    if rc and branch and (s.base or s.payload):
        job.record_journal(s.root, f"merge of {branch} stopped: {s.last_said[:120]}")
    return rc


def load_continuation(s):
    root, name, say = s.root, s.name, s.say
    if not integrator.touch(integrator.lock_path(root), name, out=say):
        return s.stop(1)
    path = state_file(root)
    if not os.path.isfile(path):
        say("nothing to continue: no paused merge"); return s.stop(1)
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", root=root).returncode:
        os.remove(path)
        say("no merge in progress: removed stale merge state (nothing to continue)"); return s.stop(1)
    state = json.load(open(path, encoding="utf-8"))
    regate = "--regate" in s.argv
    if state.get("gate_failed") and not regate:
        say("the gate failed on this merge: fix it and run with --continue --regate --as " + name)
        return s.stop(1)
    if regate:
        state["regates"] = state.get("regates", 0) + 1
        git("add", "-A", root=root)
        gate = os.path.join(root, "tools", "gate.sh") if os.path.exists(os.path.join(root, "tools", "gate.sh")) else os.path.join(HERE, "gate.sh")
        rc, output = job.stream_command([gate], root)
        say((output.strip().split("\n") or [""])[-1])
        if rc != 0:
            state["gate_failed"] = True
            save_state(root, state)
            print(output[-2000:], flush=True)
            say("the gate still fails: the merge is left uncommitted")
            return s.stop(1)
        state.pop("gate_failed", None)
        state["tree"] = git("write-tree", root=root).stdout.strip()
        save_state(root, state)
    else:
        moved = [p for p in git("diff", "--name-only", state.get("tree") or "HEAD", git("write-tree", root=root).stdout.strip(),
                                root=root).stdout.split()] if state.get("tree") else []
        if moved:
            say("refused: the merge changed since the gate passed (" + ", ".join(moved) + "): rerun "
                "with --continue --regate --as " + name + ", or undo those changes")
            return s.stop(1)
    s.payload = state
    return s


def commit_merge(s):
    root, state, name, say = s.root, s.payload, s.name, s.say
    msg = state["msg"]
    msg += "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    r = subprocess.run(["git", "-c", "core.hooksPath=.githooks", "commit", "-q", "-F", "-"], input=msg, cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        save_state(root, state)
        say("commit refused:\n" + (r.stdout + r.stderr).strip() + "\n(the merge is left staged: fix it, then "
            "python3 tools/integrate.py --continue --as " + name + ")"); return s.stop(1)
    if os.path.isfile(state_file(root)):
        os.remove(state_file(root))
    state["merge"] = git("rev-parse", "HEAD", root=root).stdout.strip()
    say("committed " + git("log", "--oneline", "-1", root=root).stdout.strip())
    return s


def clean_up_job(s):
    root, state, say = s.root, s.payload, s.say
    branch = state["branch"]
    jids = []
    jid = job.merged(root, branch, out=say)
    if jid:
        jids.append(jid)
    if state.get("job_branch"):         # --job: the scratch branch delivered this job's branch (all of it is in main)
        jid2 = job.merged(root, state["job_branch"], out=say)
        if jid2 and jid2 not in jids:
            jids.append(jid2)
    state["metrics_jobs"] = list(dict.fromkeys([*state.get("metrics_jobs", []), *jids]))
    for merged_id in jids:
        job.record_usage(root, "merge", merged_id, quiet=False)
        job.record_journal(root, f"merged {merged_id} ({branch}) at {state.get('merge', '')[:7]}")
    return s


def record_metrics(s):
    ids = s.payload.get("metrics_jobs", [])
    job_metrics.record_committed(s.root, [(jid, s.payload["merge"], s.payload.get("regates", 0)) for jid in ids], out=s.say)
    return s


def _rewrite_handoff_status(text, new_status):
    return re.sub(
        r"(?m)^(Author:[^\n]*\|\s*Status:\s*)queued\s*\([^)]*\)([^\n]*)$",
        rf"\g<1>{new_status}\2",
        text,
        count=1,
    )


def unblock_queued_jobs(s):
    """Flip queued handoff entries whose H0NN dependencies are all resolved to open (or trim resolved IDs),
    rebuild BOARD.md, and commit on main before push_main()."""
    root, name, say = s.root, s.name, s.say
    texts = job.handoff_texts(root)
    if not texts:
        return s
    jobs = job.jobs_from(texts)
    st = job.read_state(job.state_path(root))
    resolved = job.resolve_dependencies(jobs, st)
    changed_paths, unblocked, summary_ids = [], [], []
    for orig, new in zip(jobs, resolved):
        if orig["kind"] != "queued":
            continue
        if new["kind"] == "ready":
            new_status = "open"
            note = f"unblocked {orig['id']} (after {orig['waits']})"
            summary_ids.append(orig["id"])
        elif new["waits"] != orig["waits"]:
            new_status = f"queued (after {new['waits']})"
            note = f"updated {orig['id']} (now waits for {new['waits']})"
            summary_ids.append(orig["id"])
        else:
            continue
        rel = os.path.join(handoff.FOLDER, orig["name"])
        p = os.path.join(root, rel)
        updated = _rewrite_handoff_status(texts[orig["name"]], new_status)
        if updated != texts[orig["name"]]:
            open(p, "w", encoding="utf-8").write(updated)
            changed_paths.append(rel)
            unblocked.append(note)
    if not changed_paths:
        return s
    bpath = os.path.join(root, job.BOARD)
    if os.path.isfile(bpath) and job.START in open(bpath, encoding="utf-8").read():
        if job.board(root, out=say):
            changed_paths.append(job.BOARD)
    git("add", *changed_paths, root=root)
    msg = (f"Unblock {', '.join(summary_ids)}\n\n"
           f"Auto-unblocked by tools/integrate.py ({name}) after merging.\n\n"
           f"Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    r = subprocess.run(["git", "-c", "core.hooksPath=.githooks", "commit", "-q", "-F", "-"], input=msg, cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        say("the unblock commit was refused (left staged):\n" + (r.stdout + r.stderr).strip())
        return s.stop(1)
    for line in unblocked:
        say(line)
    return s


def record_results(s):
    root, state, name, say = s.root, s.payload, s.name, s.say
    drafted = draft_results(root, [tuple(x) for x in state["results"]], name, say,
                            completes=state.get("completes", []), merge_ref=state.get("merge", "HEAD"))
    behaviour = state.get("behaviour", [])
    if state["now"] or behaviour:
        say("for you now:")
        for hid, what in state["now"]:
            print(f"  {hid}: {what}")
        for hid, what in behaviour:
            print(f"  {hid}: behaviour: {what}")
    if state["missing"]:
        say("left for you: the Work list result of " + ", ".join(state["missing"]))
    s.drafted = drafted
    return s


def push_main(s):
    root, argv, drafted, say = s.root, s.argv, s.drafted, s.say
    if "--push" in argv:
        if drafted and "--yes" not in argv:
            say("look the result over (above); fix it with `git commit --amend` if needed, then push: "
                "git push origin main (or give --push --yes next time to push without stopping)")
            return s.stop(0)
        p = git("push", "-q", "origin", "main", root=root)
        say("pushed main" if p.returncode == 0 else "push failed: " + p.stderr.strip())
        if p.returncode:
            job.record_journal(root, "push failed: " + " ".join(p.stderr.split())[:120])
            return s.stop(1)
    return s


def draft_results(root, results, name, say, completes=(), merge_ref="HEAD"):
    """Step 8: append each Result line to its Work list row, mark Completes: items Done, and commit it on its own;
    show a short summary. True if made."""
    if not results and not completes:
        return False
    merge = git("rev-parse", "--short", merge_ref, root=root).stdout.strip()
    changed, items, summaries = set(), [], []
    active = sort_decision_log.active_item_jobs(root)
    for tid in completes:
        if tid in active:
            say(f"deferred completion of {tid} while {', '.join(active[tid])} remains on the board")
    completes = [tid for tid in completes if tid not in active]
    completes_set = set(completes)
    for hid, tid, commit, rest in results:
        step = f"step merged ({hid})" if tid not in completes_set else None
        rel, what = record_result(root, tid, commit, rest, merge, step=step)
        if step and tid not in active:
            # No job left for the item: without this note it stays Open with nothing coming (2026-12-07: eleven did).
            say(f"for you: {tid} has no job left on the board after {hid}: mark it Done "
                f"(python3 tools/log.py set {tid} --status Done) or write its next job")
        if rel:
            changed.add(rel); items.append(f"{tid} ({hid})")
            summaries.append(format_result_summary(tid, hid, commit, rest, merge))
        else:
            say(what)
    for tid in completes:
        msg = set_status(root, tid, "Done")
        say(msg)
        if "not in the decision log" not in msg:
            for rel in (f"{sort_decision_log.WORK_DIR}/{tid}.md", LOG, ARCHIVE):
                if os.path.isfile(os.path.join(root, rel)):
                    changed.add(rel)
            if not any(i == tid or i.startswith(f"{tid} ") for i in items):
                items.append(tid)
    if not changed:
        return False
    git("add", *sorted(changed), root=root)
    if git("diff", "--cached", "--quiet", root=root).returncode == 0:
        return False
    msg = (f"{', '.join(items)}: Work list result, merged {merge}\n\nDrafted by tools/integrate.py ({name}) from the "
           "handoff response's Result line.\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
    r = subprocess.run(["git", "-c", "core.hooksPath=.githooks", "commit", "-q", "-F", "-"], input=msg, cwd=root,
                       capture_output=True, text=True)
    if r.returncode != 0:
        say("the result commit was refused (left staged):\n" + (r.stdout + r.stderr).strip()); return True
    for line in summaries:
        print(line)
    say("committed " + git("log", "--oneline", "-1", root=root).stdout.strip())
    return True


MERGE_STEPS = (check_start, prepare_log, merge_branch, settle_conflicts, check_touches, number_entries,
               archive_entries, update_statuses, rebuild_and_check, run_gate, pause_for_brief)
FINISH_STEPS = (commit_merge, clean_up_job, record_metrics, unblock_queued_jobs, record_results, push_main)

BATCH_PREP_STEPS = (check_start, prepare_log, merge_branch, settle_conflicts, check_touches, number_entries,
                    archive_entries, update_statuses, rebuild_and_check)


def batch_plan(root, st, order):
    """Order done jobs for batch merge: base jobs before jobs stacked on them, then BOARD.md Order.
    Returns (planned [(jid, job_dict)], excluded [(jid, branch, base, reason)])."""
    done_jobs = {jid: j for jid, j in st.get("jobs", {}).items() if j.get("state") == "done" and j.get("branch")}
    included = dict(done_jobs)
    merged_branches = {j["branch"] for j in st.get("jobs", {}).values() if j.get("state") == "merged" and j.get("branch")}
    excluded = []
    while True:
        inc_branches = {j["branch"] for j in included.values()}
        dropped = []
        for jid, j in list(included.items()):
            base = j.get("base")
            if not base or base == "main" or base in inc_branches:
                continue
            if git("merge-base", "--is-ancestor", base, "HEAD", root=root).returncode == 0:
                continue
            if base in merged_branches:     # its job merged and the merge deleted the branch, so git can't check it
                continue
            dropped.append((jid, j["branch"], base, f"built on {base}, which isn't in the batch"))
        if not dropped:
            break
        for jid, branch, base, reason in dropped:
            included.pop(jid)
            excluded.append((jid, branch, base, reason))
    branch_to_jid = {j["branch"]: jid for jid, j in included.items()}
    parent_of = {}
    for jid, j in included.items():
        base = j.get("base")
        parent_of[jid] = branch_to_jid.get(base) if base and base in branch_to_jid else None
    order_pos = {jid: i for i, jid in enumerate(order)}
    planned, placed, remaining = [], set(), set(included)
    while remaining:
        ready = [jid for jid in remaining if parent_of[jid] is None or parent_of[jid] in placed]
        if not ready:
            ready = list(remaining)
        pick = min(ready, key=lambda jid: (order_pos.get(jid, len(order_pos)), jid))
        planned.append((pick, included[pick]))
        placed.add(pick)
        remaining.remove(pick)
    return planned, excluded


def failing_test_files(root, output):
    """{test file: [failing check names]} from the gate's "NEW FAILURE:" lines, found by matching each line against the
    check names in tests/test_inventory.json (H321). Lines naming no known check come back under None."""
    try:
        with open(os.path.join(root, "tests", "test_inventory.json"), encoding="utf-8") as f:
            checks = json.load(f)["checks"]
    except (OSError, ValueError, KeyError):
        checks = []
    found = {}
    for line in output.splitlines():
        if not line.startswith("NEW FAILURE:"):
            continue
        hits = [c for c in checks if c.get("name") and len(c["name"]) > 8 and c["name"] in line]
        for c in hits:
            found.setdefault(c["file"], []).append(c["name"])
        if not hits:
            found.setdefault(None, []).append(line[len("NEW FAILURE:"):].strip()[:120])
    return found


def triage_gate_failure(root, pre_batch, jobs, output, say, runner=None, limit=6):
    """H321: before main is reset, rerun each newly failing check's test file on main (the batch's start) and on each
    job's own branch, and say which job brings it in. Returns {test file: [jobs that bring it in]}."""
    files = failing_test_files(root, output)
    unknown = files.pop(None, [])
    for line in unknown:
        say(f"triage: no known test for \"{line}\": run it by hand")
    files = dict(list(files.items())[:limit])
    runner = runner or _run_test_in_worktree
    verdict = {}
    for rel in files:
        on_main = not runner(root, pre_batch, rel)
        brought = [] if on_main else [item.get("jid") or item["branch"]
                                      for item in jobs if not runner(root, item["branch"], rel)]
        verdict[rel] = brought
        if on_main:
            say(f"triage: {rel} already fails on main before the batch: not the batch's doing")
        elif brought:
            say(f"triage: {rel} fails on {', '.join(brought)} by itself: that job brings it in")
        else:
            say(f"triage: {rel} passes on main and on every branch alone: the jobs break it only together")
    return verdict


def _run_test_in_worktree(root, ref, rel):
    """True if test file `rel` passes with tools/RUN_ONE_TEST.sh in a throwaway worktree of `ref`."""
    wt = tempfile.mkdtemp(prefix="napkin-triage-")
    try:
        if git("worktree", "add", "--detach", wt, ref, root=root).returncode != 0:
            return True
        script = os.path.join(wt, "tools", "RUN_ONE_TEST.sh")
        if not os.path.isfile(script):
            return True
        return subprocess.run([script, rel], cwd=wt, capture_output=True, text=True).returncode == 0
    finally:
        git("worktree", "remove", "--force", wt, root=root)
        shutil.rmtree(wt, ignore_errors=True)


def _run_batch_gate(root, pre_batch, jobs, name, argv, say, skipped=()):
    if "--no-gate" in argv:
        return True
    gate = os.path.join(root, "tools", "gate.sh") if os.path.exists(os.path.join(root, "tools", "gate.sh")) else os.path.join(HERE, "gate.sh")
    os.environ["GATE_BASE"] = pre_batch     # the merges are committed: the gate's scope is everything since the batch began
    try:
        rc, output = job.stream_command([gate], root)
    finally:
        os.environ.pop("GATE_BASE", None)
    verdict = (output.strip().split("\n") or [""])[-1]
    say(verdict)
    if rc != 0:
        triage_gate_failure(root, pre_batch, jobs, output, say)
        git("reset", "--hard", pre_batch, root=root)
        if os.path.isfile(state_file(root)):
            os.remove(state_file(root))
        print(output[-2000:], flush=True)
        say(f"gate failed — reset main to {pre_batch[:7]} (nothing pushed). Merge one by one:")
        job.record_journal(root, f"batch gate failed for {', '.join(i['jid'] for i in jobs)}: "
                                 f"reset main to {pre_batch[:7]} (nothing pushed)")
        for item in jobs:
            print(f"  python3 tools/MERGE_JOB.py {item['branch']} --as {shlex.quote(name)}")
        _list_skipped(skipped, name, say)
        return False
    return True


def _list_skipped(skipped, name, say):
    """The jobs a batch left unmerged, each with why and its own merge command."""
    if not skipped:
        return
    say(f"{len(skipped)} left unmerged:")
    for item in skipped:
        print(f"  {item['jid']} ({item['branch']}): {item['why']}")
        print(f"    python3 tools/MERGE_JOB.py {item['branch']} --as {shlex.quote(name)}")


def _drop_job(root, head, untracked_before, branch=None):
    """Undo one job's half-made batch merge: back to head, minus the files the attempt created. Only files the job's
    branch holds are removed: anything else new (a brief the integrator is writing meanwhile) is someone's work."""
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", root=root).returncode == 0:
        git("merge", "--abort", root=root)
    git("reset", "--hard", head, root=root)
    theirs = set(git("ls-tree", "-r", "--name-only", branch, root=root).stdout.splitlines()) if branch else None
    for rel in _untracked(root) - untracked_before:
        if theirs is None or rel in theirs:
            os.remove(os.path.join(root, rel))


def _untracked(root):
    return set(git("ls-files", "--others", "--exclude-standard", "-z", root=root).stdout.split("\0")) - {""}


def _finish_batch(root, state, name, argv, say):
    state["merge"] = git("rev-parse", "HEAD", root=root).stdout.strip()
    batch = []
    for item in state["jobs"]:
        jid = job.merged(root, item["branch"], out=say)
        if jid:
            job.record_usage(root, "merge", jid, quiet=False)
            batch.append(jid)
    if batch:                                    # one outcome for the batch (H615)
        job.record_journal(root, f"merged {', '.join(batch)}{' as a batch' if len(batch) > 1 else ''} "
                                 f"at {state['merge'][:7]}")
    known = [item for item in state["jobs"] if "merge" in item]
    job_metrics.record_committed(root, [(item["jid"], item["merge"], 0) for item in known], out=say)
    s = Integration(argv, root, name, None)
    unblock_queued_jobs(s)
    if s.exit_code is not None:
        return s.exit_code
    s.payload = state
    record_results(s)
    if s.exit_code is not None:
        return s.exit_code
    push_main(s)
    if os.path.isfile(state_file(root)):
        os.remove(state_file(root))
    _list_skipped(state.get("skipped", []), name, say)
    return s.exit_code or 0


def batch_main(argv):
    """Merge every done job in stacking order with one review pause and one gate at the end (H185). A job that
    doesn't merge cleanly (a conflict, a question, a failed check), and any job built on it, is left out and listed
    with its MERGE_JOB.py command; the rest go on (T218). A failed batch gate resets main, after rerunning each newly
    failing test file on main and on every job's branch and printing "triage: <file> fails on <job> by itself" (or
    already fails on main, or only fails together) (H321)."""
    if "-h" in argv or "--help" in argv:
        print("integrate.py --batch [--push] [--yes] [--dry-run] [--continue [--regate]] [--as <name>] [--no-gate]\n\n"
              + (batch_main.__doc__ or ""))
        return 0
    say = lambda text: print("integrate: " + text, flush=True)
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    name = argv[argv.index("--as") + 1] if "--as" in argv and argv.index("--as") + 1 < len(argv) else None
    if not name:
        held = integrator.read(integrator.lock_path(root))
        name = held.get("holder") if held else None
    if "--dry-run" in argv:
        st = job.read_state(job.state_path(root))
        bpath = os.path.join(root, job.BOARD)
        order = job.board_order(open(bpath, encoding="utf-8").read()) if os.path.isfile(bpath) else []
        planned, excluded = batch_plan(root, st, order)
        for jid, branch, _base, reason in excluded:
            say(f"left out {jid} ({branch}): {reason}")
        if planned:
            say("would merge in order: " + ", ".join(f"{jid} ({j['branch']})" for jid, j in planned))
        else:
            say("nothing to merge")
        return 0
    if not name:
        say("no integrator lock held (give --as <name> or take the lock first)")
        return 1
    if not integrator.touch(integrator.lock_path(root), name, out=say):
        return 1
    if "--continue" in argv:
        path = state_file(root)
        if not os.path.isfile(path):
            say("nothing to continue: no paused batch merge")
            return 1
        state = json.load(open(path, encoding="utf-8"))
        if not state.get("batch"):
            say("paused merge is not a batch merge: use MERGE_JOB.py --continue")
            return 1
        pre_batch = state["pre_batch"]
        if not _run_batch_gate(root, pre_batch, state["jobs"], name, argv, say, state.get("skipped", [])):
            return 1
        return _finish_batch(root, state, name, argv, say)
    if git("branch", "--show-current", root=root).stdout.strip() != "main":
        say("run this in the checkout that has main")
        return 1
    commit_drawings(root, say)
    commit_godot_uids(root, say)
    if git("status", "--porcelain", "--untracked-files=no", root=root).stdout.strip():
        say("main has uncommitted changes: commit or put them away first")
        return 1
    st = job.read_state(job.state_path(root))
    bpath = os.path.join(root, job.BOARD)
    order = job.board_order(open(bpath, encoding="utf-8").read()) if os.path.isfile(bpath) else []
    planned, excluded = batch_plan(root, st, order)
    for jid, branch, _base, reason in excluded:
        say(f"left out {jid} ({branch}): {reason}")
    if not planned:
        say("nothing to merge")
        return 0
    pre_batch = git("rev-parse", "HEAD", root=root).stdout.strip()
    batch_jobs, skipped = [], []
    seen_unnumbered = set()
    all_now, all_changed, all_behaviour, all_results, all_missing, all_completes = [], [], [], [], [], []
    for jid, j in planned:
        branch = j["branch"]
        under = next((x["jid"] for x in skipped if x["branch"] == j.get("base")), None)
        if under:
            skipped.append({"jid": jid, "branch": branch, "why": f"built on {under}, which didn't merge"})
            continue
        say(f"merging {jid} ({branch})...")
        s = Integration(argv, root, name, branch, jid, seen_unnumbered=seen_unnumbered)
        if run_steps(s, BATCH_PREP_STEPS[:1]):       # the lock or the checkout, not this job: stop the batch
            git("reset", "--hard", pre_batch, root=root)
            say(f"batch stopped; main is at {pre_batch[:7]} (nothing pushed)")
            return s.exit_code
        head, untracked = git("rev-parse", "HEAD", check=True, root=root).stdout.strip(), _untracked(root)
        try:
            rc = run_steps(s, BATCH_PREP_STEPS[1:])
        except SystemExit as e:
            rc, s.last_said = 1, str(e)
        if rc != 0:
            _drop_job(root, head, untracked, branch)
            skipped.append({"jid": jid, "branch": branch, "why": " ".join(s.last_said.split())})
            say(f"left {jid} out of the batch; going on")
            continue
        _build_merge_state(s)
        msg = s.payload["msg"] + "\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
        r = subprocess.run(["git", "commit", "-q", "--no-verify", "-F", "-"], input=msg, cwd=root,
                           capture_output=True, text=True)
        if r.returncode != 0:
            git("reset", "--hard", pre_batch, root=root)
            say(f"commit failed for {jid}; reset main to {pre_batch[:7]}: {(r.stdout + r.stderr).strip()}")
            job.record_journal(root, f"batch stopped: commit failed for {jid}; reset main to {pre_batch[:7]} "
                                     f"(nothing pushed)")
            return 1
        batch_jobs.append({"jid": jid, "branch": branch,
                           "merge": git("rev-parse", "HEAD", check=True, root=root).stdout.strip()})
        all_now.extend(s.payload.get("now", []))
        all_changed.extend(s.payload.get("changed", []))
        all_behaviour.extend(s.payload.get("behaviour", []))
        all_results.extend(s.payload.get("results", []))
        all_missing.extend(s.payload.get("missing", []))
        for c in s.payload.get("completes", []):
            if c not in all_completes:
                all_completes.append(c)
    if not batch_jobs:
        _list_skipped(skipped, name, say)
        say("nothing merged")
        return 1
    batch_s = Integration(argv, root, name)
    batch_s.payload = {
        "skipped": skipped,
        "batch": True,
        "pre_batch": pre_batch,
        "jobs": batch_jobs,
        "now": all_now,
        "changed": all_changed,
        "behaviour": all_behaviour,
        "results": all_results,
        "missing": all_missing,
        "completes": all_completes,
    }
    if all_changed:
        with open(state_file(root), "w", encoding="utf-8") as f:
            json.dump(batch_s.payload, f, indent=1)
        say("for you now:")
        for hid, what in all_now:
            print(f"  {hid}: {what}")
        for hid, what in all_changed:
            print(f"  {hid}: changed: {what}")
        for hid, what in all_behaviour:
            print(f"  {hid}: behaviour: {what}")
        cont = ("python3 tools/MERGE_THE_BATCH.py --continue --as " + name
                + (" --push" if "--push" in argv else "") + (" --yes" if "--yes" in argv else "")
                + (" --no-gate" if "--no-gate" in argv else ""))
        _list_skipped(skipped, name, say)
        say("batch merged on main (not gated or pushed yet): review the changes from the brief above, then: " + cont)
        return 0
    if not _run_batch_gate(root, pre_batch, batch_jobs, name, argv, say, skipped):
        return 1
    return _finish_batch(root, batch_s.payload, name, argv, say)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
