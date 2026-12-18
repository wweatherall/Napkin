#!/usr/bin/env python3
"""The handoff's entries, one file each (T77): docs/handoff/H037-short-slug.md holds one entry, headed
"### H037 — Subject" with the usual Author | Date | Status line. BOARD.md holds the how-to and the
entry template; the lists of open and archived entries are printed here when asked for, never committed
(T218: committed, they conflicted in most conflicting merges).

  python3 tools/handoff.py list             print the open entries and the last 10 archived (also with no command)
  python3 tools/handoff.py split            move any entry written straight into docs/agent-handoff.md (a "### H..."
                                            section before "## Entry template") into its own file; an entry that has
                                            a file and was answered inline (on a branch made before T77) updates its
                                            file, if only responses were added
  python3 tools/handoff.py check [H037 ...]  validate Touches (all open and queued entries by default): a glob, a bare
                                            name or a path that doesn't exist (not marked "(new)") is an error, exit 1;
                                            so is a `Finishes: H0NN` line (the earlier job whose leftovers it picks
                                            up, H634) naming no job, itself or a later one;
                                            for each brief not yet committed (or each named), also what
                                            BUILD_THE_TOUCHES finds missing ("add or say why not") and the open jobs
                                            it overlaps, the notes the commit would print after (H462); and the
                                            tests covering its code files and, if it renames or moves one, the files
                                            using it (brief_touches.suggest_touches, H466: notes, never written in)
  python3 tools/handoff.py fill --staged     add to each brief this commit adds what BUILD_THE_TOUCHES finds its
                                            Touches missing, with reasons (the pre-commit hook runs it on main)
  python3 tools/handoff.py close-follow-ups --staged  close anchors named in staged briefs
  python3 tools/handoff.py overlaps          list files two open jobs both touch (P11; queued jobs don't count); exit 1 if any
  python3 tools/handoff.py archive H037 [--commit | --push]
                                            move the entry to the bottom of docs/handoff-archive.md, word for word;
                                            --commit stages and commits that and the entry's removal, with hooks;
                                            --push also pushes main

A new entry on a branch is docs/handoff/H-new-N-slug.md with "### H-new-N — Subject" (N = 1, 2 ...); the
number is given at merge (tools/number_ids.py)."""
import os
import re
import subprocess
import sys
from fnmatch import fnmatchcase

import follow_ups

FOLDER = "docs/handoff"
HANDOFF = "docs/agent-handoff.md"
ARCHIVE = "docs/handoff-archive.md"
ID = re.compile(r"^H(?:(\d+)|-new-(\d+))")
OLD_LIST = re.compile(r"(?ms)^<!-- open list: .*?^<!-- end of open list -->\n\n?")   # committed before T218


def order(name):
    m = ID.match(name)
    if not m:
        return (2, 0, name)
    return (0, int(m.group(1)), name) if m.group(1) else (1, int(m.group(2)), name)


def entries(root):
    """[(file name, heading after "### ", {field: value} from the Author line)] in ID order."""
    folder = os.path.join(root, FOLDER)
    out = []
    if not os.path.isdir(folder):
        return out
    for name in sorted((n for n in os.listdir(folder) if n.endswith(".md")), key=order):
        lines = open(os.path.join(folder, name), encoding="utf-8").read().split("\n")
        head = next((l[4:].strip() for l in lines if l.startswith("### ")), name)
        fields = {}
        meta = next((l for l in lines if l.startswith("Author:")), "")
        for part in meta.split(" | "):
            if ":" in part:
                k, v = part.split(":", 1)
                fields[k.strip()] = v.strip()
        out.append((name, head, fields))
    return out


def list_text(root):
    lines = []
    for name, head, f in entries(root):
        extra = f"status: {f.get('Status', '?')}"
        if f.get("For"):
            extra += f"; for: {f['For']}"
        lines.append(f"- [{head}](handoff/{name}) — {extra}")
    return "\n".join(lines) if lines else "(none open)"


def _archive_entries(root):
    """Return [(id, heading, outcome)] in archive order from docs/handoff-archive.md."""
    arch_path = os.path.join(root, ARCHIVE)
    if not os.path.isfile(arch_path):
        return []
    out = []
    hid = head = None
    outcome = "see the archive"
    for line in open(arch_path, encoding="utf-8").read().splitlines():
        if line.startswith("### ") and re.match(r"^H\d+\b", line[4:].strip()):
            if hid is not None:
                out.append((hid, head, outcome))
            head = line[4:].strip()
            hid = head.split()[0]
            outcome = "see the archive"
        elif hid is not None and line.startswith("Resolution:"):
            outcome = line[len("Resolution:"):].strip()
    if hid is not None:
        out.append((hid, head, outcome))
    return out


def recent_text(root):
    """The last 10 archived entries, newest first, each with its Resolution line."""
    recent = [f"- {head}. Resolved: {outcome}" for _, head, outcome in reversed(_archive_entries(root)[-10:])]
    return "\n".join(recent) if recent else "(none yet)"


def listing(root):
    return f"Open:\n{list_text(root)}\n\nLast archived ({ARCHIVE} has them whole):\n{recent_text(root)}"


def slug(subject):
    words = re.findall(r"[a-z0-9]+", subject.lower())
    return "-".join(words[:6]) or "entry"


def split(root):
    """Move inline "### H..." entries (but not the template) into docs/handoff/, and drop an open list written back
    by an older tool (a merge of the branch that stopped committing it). Returns the files written."""
    path = os.path.join(root, HANDOFF)
    if not os.path.isfile(path):
        return []
    before = open(path, encoding="utf-8").read()
    lines = OLD_LIST.sub("", before).split("\n")
    stop = next((i for i, l in enumerate(lines) if l in ("## Archived", "## Entry template")), len(lines))
    keep, written, k = [], [], 0
    while k < len(lines):
        line = lines[k]
        if k < stop and line.startswith("### ") and ID.match(line[4:]):
            j = next((m for m in range(k + 1, len(lines)) if lines[m].startswith("## ") or lines[m].startswith("### ")),
                     len(lines))
            head = line[4:].strip()
            hid = head.split()[0]
            subject = head.split("—", 1)[1] if "—" in head else head[len(hid):]
            name = f"{hid}-{slug(subject)}.md"
            os.makedirs(os.path.join(root, FOLDER), exist_ok=True)
            body = "\n".join(lines[k:j]).strip("\n") + "\n"
            have = [n for n in os.listdir(os.path.join(root, FOLDER)) if n.split("-")[0] == hid and ID.match(hid)
                    and not hid.startswith("H-")]
            if have:
                # a branch made before T77 answered the entry inline: the file plus new responses replaces the file
                name = have[0]
                old = open(os.path.join(root, FOLDER, name), encoding="utf-8").read()
                if not body.startswith(old.rstrip("\n")):
                    raise SystemExit(f"{hid} is in {HANDOFF} and {FOLDER}/{name} differs from it: merge them by hand")
            open(os.path.join(root, FOLDER, name), "w", encoding="utf-8").write(body)
            written.append(name)
            k = j
            continue
        keep.append(line)
        k += 1
    text = "\n".join(keep)
    if written:
        text = re.sub(r"\n{3,}", "\n\n", text)
    if text != before:
        open(path, "w", encoding="utf-8").write(text)
    return written


def _git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)


def _archive_entry_file(root, hid):
    match = [n for n, _, _ in entries(root) if n.split("-")[0] == hid]
    if len(match) != 1:
        raise SystemExit(f"no single {FOLDER}/{hid}-*.md (found {match})")
    return match[0]


def _preflight_commit(root, entry_name, push=False):
    """Verify git state and .git writability before mutating files so a sandbox retry leaves the tree clean."""
    branch = _git(root, "branch", "--show-current").stdout.strip()
    if push and branch != "main":
        raise SystemExit(f"refused --push: on {branch or '(detached)'!r}, not 'main' (use --commit instead)")
    staged = [l for l in _git(root, "diff", "--cached", "--name-only").stdout.splitlines() if l.strip()]
    if staged:
        raise SystemExit(f"refused --commit: staged changes already present ({', '.join(staged)})")
    targets = [ARCHIVE, f"{FOLDER}/{entry_name}"]
    if branch == "main" and os.path.exists(os.path.join(root, "BOARD.md")):
        targets.append("BOARD.md")
    dirty = [l for l in _git(root, "status", "--porcelain", "--", *targets).stdout.splitlines() if l.strip()]
    if dirty:
        names = [l[3:] for l in dirty]
        raise SystemExit(f"refused --commit: target files have uncommitted changes ({', '.join(names)})")
    git_dir = _git(root, "rev-parse", "--git-dir").stdout.strip()
    if not git_dir:
        raise SystemExit("cannot commit: not inside a git repository")
    git_dir = git_dir if os.path.isabs(git_dir) else os.path.join(root, git_dir)
    probe = os.path.join(git_dir, f".handoff-write-probe-{os.getpid()}")
    try:
        fd = os.open(probe, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        os.unlink(probe)
    except OSError as exc:
        raise SystemExit(f"cannot commit: .git is not writable ({exc}; re-run outside sandbox)")


def archive(root, hid):
    """Move entry hid (e.g. "H037") to the archive's bottom."""
    entry_name = _archive_entry_file(root, hid)
    path = os.path.join(root, FOLDER, entry_name)
    body = open(path, encoding="utf-8").read().strip("\n")
    head = next(l[4:].strip() for l in body.split("\n") if l.startswith("### "))
    arch = os.path.join(root, ARCHIVE)
    text = open(arch, encoding="utf-8").read().rstrip("\n")
    open(arch, "w", encoding="utf-8").write(text + "\n\n" + body + "\n")
    os.remove(path)
    return head


def archive_and_commit(root, hid, commit=False, push=False):
    """Archive hid and, when requested, stage+commit with tracked hooks and push main in one step."""
    entry_name = _archive_entry_file(root, hid)
    if commit or push:
        _preflight_commit(root, entry_name, push=push)
    head = archive(root, hid)
    if not (commit or push):
        return head, None, False
    add = _git(root, "add", "--", ARCHIVE, f"{FOLDER}/{entry_name}")
    if add.returncode != 0:
        raise SystemExit(f"archived {head}, but git add failed: {(add.stderr or add.stdout).strip()}")
    commit_cmd = (["-c", "core.hooksPath=.githooks"] if os.path.isdir(os.path.join(root, ".githooks")) else [])
    commit_cmd += ["commit", "-m", f"Archive {head}"]
    done = _git(root, *commit_cmd)
    if done.returncode != 0:
        raise SystemExit(f"archived {head}, but git commit failed: {(done.stderr or done.stdout).strip()}")
    sha = _git(root, "rev-parse", "--short", "HEAD").stdout.strip()
    if push:
        pushed = _git(root, "push", "-q", "origin", "main")
        if pushed.returncode != 0:
            raise SystemExit(f"archived and committed {sha}, but git push failed: {(pushed.stderr or pushed.stdout).strip()}")
    return head, sha, push


PATH = re.compile(r"(?<![\w/.-])((?:[\w.-]+/)+(?:[\w.*-]+)?|[\w-]+\.(?:md|py|gd|sh|json|cfg|gdshader))(?![\w/])")
TOP = {"CLAUDE.md", "AGENTS.md", "GEMINI.md", "BOARD.md", "README.txt", "FREECAD_FEATURE_MAP.md", "shared_facts.json"}
SKIP = re.compile(r"^(not |read-only|if |nothing |no |(?:also )?in the [\w-]+ repo\b)", re.I)  # another repo's paths aren't ours
NOT_ASIDE = re.compile(r"\((?:not|don't|do not|never)\b[^()]*\)", re.I)


FINISHES = re.compile(r"(?m)^Finishes:[ \t]*(.*)$")


def finishes(body):
    """The earlier job whose leftovers this brief picks up, from its `Finishes: H0NN` line (H634), or None. The
    review adds this job's cost to that one's and charges it to the model that left the work."""
    match = FINISHES.search(body)
    found = match and re.match(r"H\d+\b", match[1].strip())
    return found[0] if found else None


def finishes_problems(body, hid, known):
    """Yield problems with a brief's Finishes line: not a job ID, itself, a later job, or no such job."""
    match = FINISHES.search(body)
    if not match:
        return
    jid = finishes(body)
    if not jid:
        yield f"not a job ID: {match[1].strip() or '(empty)'}"
    elif jid == hid:
        yield f"names the job itself: {jid}"
    elif hid[1:].isdigit() and int(jid[1:]) > int(hid[1:]):
        yield f"names a later job: {jid}"
    elif jid not in known:
        yield f"no such job (not in {FOLDER}/ or {ARCHIVE}): {jid}"


def known_jobs(root):
    """Every job ID with an open brief or an archived entry."""
    found = {hid for hid, _, _ in _archive_entries(root)}
    return found | {m[0] for name, _, _ in entries(root) if (m := ID.match(name))}


def touches(body):
    """The paths a job says it will change in its Touches paragraph."""
    return set(touches_named(body))


def _listed_names(text, start):
    """Read backticked identifiers inside the parenthetical directly after a path."""
    opening = re.compile(r"`?\s*\(").match(text, start)
    if not opening:
        return None
    depth = 1
    names = set()
    for token in re.compile(r"`([^`]+)`|[()]").finditer(text, opening.end()):
        name = token.group(1)
        if name is not None:
            if re.fullmatch(r"[A-Za-z_]\w*(?:\(\))?", name):
                names.add(name.removesuffix("()"))
        elif token.group() == "(":
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return names or None
    return None


def _one_line(text):
    """A Touches paragraph as one line; a path wrapped after its slash (`worker/` then `x.py`) is joined back whole."""
    return re.sub(r"(?<=/)[^\S\n]*\n[^\S\n]*", "", text).replace("\n", " ")


def touches_named(body):
    """Map each Touches path to its named functions or constants, or None for the whole path."""
    lines = body.split("\n")
    k = next((i for i, l in enumerate(lines) if l.startswith("Touches:")), None)
    if k is None:
        return {}
    para = []
    for l in lines[k:]:
        if not l.strip():
            break
        para.append(l)
    text = _one_line("\n".join(para))[len("Touches:"):]
    text = NOT_ASIDE.sub("", text)      # "(don't add it to tools/x.sh: ...)" names a file the job stays off
    out = {}
    # Keep each sentence's offset so an annotation can extend across a sentence boundary.
    offset = 0
    for sentence in re.split(r"(?<=[.;])(?=\s+[A-Z(])", text):
        if not SKIP.match(sentence.strip()):
            for match in PATH.finditer(sentence):
                path = match.group(1).rstrip(".,;:")
                if "/" not in path and path not in TOP:
                    continue
                name = path.rsplit("/", 1)[-1]
                names = _listed_names(text, offset + match.end()) if "." in name and "*" not in name else None
                if path not in out or names is None:
                    out[path] = names
                elif out[path] is not None:
                    out[path].update(names)
        offset += len(sentence)
    return out


# The linter also sees tokens the overlap parser cannot use, such as bare file names and globs.
TOUCHES_PARAGRAPH = re.compile(r"^Touches:([^\n]*(?:\n(?![^\S\n]*$)[^\n]+)*)", re.M)
TOUCHES_WORD = re.compile(
    r"(?<![\w/.*-])((?:[\w.*-]+/)+[\w.*-]*|[\w.-]+\.(?:gd|py|sh|md|json|tscn|cfg)\b"
    r"|README\.txt\b|[\w.*-]*\*[\w.*-]*)(?![\w/*-]|\.[\w.*-])"
)
NEW_BEFORE = re.compile(r"\ba new\s+`?$", re.I)
NEW_AFTER = re.compile(r"^`?\s*\(new\b", re.I)      # (new), (new, generated), (new: the moved file)


def touches_problems(body, exists):
    """Yield (problem, word) pairs from the brief's Touches paragraph."""
    paragraph = TOUCHES_PARAGRAPH.search(body)
    if not paragraph:
        return
    text = NOT_ASIDE.sub("", _one_line(paragraph[1]))
    for sentence in re.split(r"(?<=[.;])(?=\s+[A-Z(])", text):
        if SKIP.match(sentence.strip()):
            continue
        for match in TOUCHES_WORD.finditer(sentence):
            word = match[1].rstrip(".")
            if "*" in word:
                yield "glob", word
            elif "/" not in word and word not in TOP:
                yield "bare file name", word
            elif not (
                NEW_BEFORE.search(sentence[:match.start()])
                or NEW_AFTER.match(sentence[match.end():])
                or exists(word)
            ):
                yield "path does not exist", word


def staged_briefs(root):
    """Yield staged handoff text and a predicate for paths in the proposed commit."""
    def git(*args):
        return subprocess.check_output(("git", *args), cwd=root).decode("utf-8")

    changed = git("diff", "--cached", "--no-renames", "--diff-filter=AM", "--name-only", "-z", "--", FOLDER)
    paths = set(git("ls-files", "-z").split("\0"))
    for path in tuple(paths):
        folder = os.path.dirname(path)
        while folder and folder not in paths:
            paths.add(folder)
            folder = os.path.dirname(folder)

    def exists(word):
        return word.rstrip("/") in paths

    for path in changed.split("\0"):
        if os.path.dirname(path) == FOLDER and path.endswith(".md"):
            yield os.path.basename(path), git("show", f":{path}"), exists


def check_touches(root, ids=(), staged=False):
    """Return diagnostics for selected briefs, or for open and queued briefs with no IDs."""
    if staged:
        briefs = staged_briefs(root)
    else:
        def exists(path):
            return os.path.exists(os.path.join(root, path))

        briefs = ((name, open(os.path.join(root, FOLDER, name), encoding="utf-8").read(), exists)
                  for name, _, _ in entries(root))
    problems = []
    known = None
    for name, body, exists in briefs:
        match = ID.match(name)
        if not match:
            continue
        hid = match[0]
        if ids:
            if hid not in ids:
                continue
        else:
            meta = next((line for line in body.splitlines() if line.startswith("Author:")), "")
            if not re.search(r"(?:^| \| )Status: (?:open|queued)(?=\s|$)", meta):
                continue
        problems.extend(f"{hid}: Touches: {problem}: {word}" for problem, word in touches_problems(body, exists))
        if FINISHES.search(body):
            known = known if known is not None else known_jobs(root)
            problems.extend(f"{hid}: Finishes: {problem}" for problem in finishes_problems(body, hid, known))
    return problems


def uncommitted_briefs(root):
    """File names of the open or queued briefs in docs/handoff/ that differ from HEAD (new, staged or edited)."""
    out = _git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames", "--", FOLDER).stdout
    names = []
    for item in out.split("\0"):
        path = item[3:]
        if item[:2] == " D" or item[:2] == "D " or os.path.dirname(path) != FOLDER or not path.endswith(".md"):
            continue
        name = os.path.basename(path)
        with open(os.path.join(root, path), encoding="utf-8") as f:
            meta = next((l for l in f.read().splitlines() if l.startswith("Author:")), "")
        if ID.match(name) and re.search(r"(?:^| \| )Status: (?:open|queued)(?=\s|$)", meta):
            names.append(name)
    return sorted(names, key=order)


def notes_before_commit(root, names):
    """Lines for these briefs (file names) that would otherwise come only after the commit (H462): what
    missing_touches finds (the hook's fill_staged writes it in) and the open jobs each overlaps (P45)."""
    lines = []
    folder = os.path.join(root, FOLDER)
    for name in names:
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()
        missing = missing_touches(root, name, text)
        if missing:
            lines.append(f"{name}: Touches: add or say why not (\"(not <path>: why)\"): "
                         + ", ".join(f"{p} ({why})" for p, why in missing))
        suggested, many = suggested_touches(root, text, {p for p, _ in missing})
        if suggested:
            lines.append(f"{name}: Touches: tests and callers to consider, add or say why not: "
                         + ", ".join(f"{p} ({why})" for p, why in suggested))
        for line in many:
            lines.append(f"{name}: Touches: renames or moves {line}")
    ids = {ID.match(n)[0] for n in names}
    for path, jobs in overlaps(root):
        if ids & set(jobs):
            lines.append(f"{path}: overlaps: {', '.join(jobs)} (run one after the other, or say | Builds on:)")
    return lines


TOUCHES_LINE = re.compile(r"(?ms)^Touches:(.*?)(?=\n\s*\n|\Z)")
FILLED = "Added when it went on the board: "


def missing_touches(root, name, text):
    """[(path, reason)] that BUILD_THE_TOUCHES finds and the brief's Touches leaves out: callers and pinned files
    (a new op's or tool's pins, PROTOCOL_VERSION), not tests that only cover a listed file; and a probe or spike
    brief's probes/<ID>-<what>/ folder (H409). Shared by job.py's "Touches may be missing" and fill_staged."""
    from pathlib import Path
    import brief_touches
    m = TOUCHES_LINE.search(text)
    if not m:
        return []
    listed = m.group(1)
    paths = sorted({p for p in re.findall(r"[\w./-]+\.(?:py|gd|sh|md|json)", listed)
                    if os.path.isfile(os.path.join(root, p))})
    # "new op" / "new tool" in prose, not quoted as a name (`new op`, --new-op): H412's own brief only names them.
    flags = dict(new_op=bool(re.search(r"(?<![-`])\bnew op\b(?!`)", text)),
                 protocol="PROTOCOL_VERSION" in listed or "docs/protocol.md" in listed,
                 new_tool=bool(re.search(r"(?<![-`])\bnew tool\b(?!`)", text)))
    found = brief_touches.build_touches(Path(root), paths, **flags)["entries"]
    out = [(p, next(r for r in e["reasons"] if not r.startswith("test covering")))
           for p, e in sorted(found.items())
           if p not in listed and not all(r.startswith("test covering") for r in e["reasons"])]
    jid = name.split("-")[0]
    if re.search(r"(?m)^Kind: (?:spike|probe)\b", text) or f"probes/{jid}-" in listed:
        if not re.search(rf"probes/{re.escape(jid)}-[\w.-]+/", listed):
            named = re.search(rf"probes/{re.escape(jid)}-([\w-]+)", listed)
            what = named.group(1) if named else re.sub(r"-(?:spike|probe)$", "", name[len(jid) + 1:-3]) or "probe"
            out.append((f"probes/{jid}-{what}/", "new: its probe folder, probes/README.md"))
    return out


def suggested_touches(root, text, skip=()):
    """([(path, reason)], [line]) from brief_touches.suggest_touches (H466): the tests covering the brief's code files
    and, if it renames or moves one, the files that use it; a notes-only suggestion, never written in (fill_staged
    writes missing_touches alone), since an extra Touches path holds other jobs back. A path the Touches paragraph
    already names, a "(not <path>: why)" aside included, isn't suggested; nor is one in skip. Fail-open: ([], [])."""
    from pathlib import Path
    import brief_touches
    m = TOUCHES_LINE.search(text)
    if not m:
        return [], []
    listed = m.group(1)
    paths = sorted(set(re.findall(r"[\w./-]+\.(?:py|gd|sh|md|json)", listed)))
    try:
        found = brief_touches.suggest_touches(Path(root), paths, text)
    except Exception:
        return [], []
    many = found.pop("many", [])
    return [(p, why) for p, why in found.items() if p not in listed and p not in skip], many


def add_to_touches(text, missing):
    """The brief with one closing sentence in its Touches paragraph naming each missing path, `(new)` after one the
    reason calls new. The reasons stay out of the line (fill_staged prints them): their words aren't Touches entries,
    and a slash in one (undo/redo) failed the commit's own Touches check (H417)."""
    m = TOUCHES_LINE.search(text)
    if not m or not missing:
        return text
    head = m.group(0).rstrip()
    end = m.start() + len(head)
    stop = "" if head.endswith((".", ";")) else "."
    added = FILLED + ", ".join(p + (" (new)" if re.match(r"new\b", why) else "") for p, why in missing) + "."
    return text[:end] + stop + " " + added + text[end:]


def fill_staged(root, out=print):
    """For each brief a commit adds (a new file, Status open or queued), write in what missing_touches finds and
    stage it again (H412). Only a new file, so a later hand edit stands. A brief with unstaged edits is left alone
    (staging it would commit them). Fail-open: a problem prints one line and the commit goes on."""
    try:
        added = _git(root, "diff", "--cached", "-M", "--diff-filter=A", "--name-only", "-z", "--", FOLDER).stdout
        for path in added.split("\0"):
            if os.path.dirname(path) != FOLDER or not path.endswith(".md"):
                continue
            name = os.path.basename(path)
            staged = _git(root, "show", f":{path}").stdout
            meta = next((l for l in staged.splitlines() if l.startswith("Author:")), "")
            if not ID.match(name) or not re.search(r"(?:^| \| )Status: (?:open|queued)(?=\s|$)", meta):
                continue
            full = os.path.join(root, path)
            with open(full, encoding="utf-8") as f:
                if f.read() != staged:
                    out(f"{name}: Touches not filled in: it has unstaged edits")
                    continue
            missing = missing_touches(root, name, staged)
            if not missing:
                continue
            with open(full, "w", encoding="utf-8") as f:
                f.write(add_to_touches(staged, missing))
            _git(root, "add", "--", path)
            out(f"{name}: Touches + " + ", ".join(f"{p} ({why})" for p, why in missing))
    except Exception as err:
        out(f"Touches not filled in ({type(err).__name__}: {err}); the commit goes on")


def _covers(a, b):
    """Does path a include path b (equal, a folder of it, or a glob over it)?"""
    if a == b:
        return True
    folder, _, name = a.rpartition("/")
    if "*" in name:
        other_folder, _, other_name = b.rpartition("/")
        return folder == other_folder and fnmatchcase(other_name, name)
    if "." not in name:                       # a folder: worker/scenario, docs/handoff/
        return b.startswith(a.rstrip("/") + "/")
    return False


def shared_touches(a, b):
    """Describe the overlaps between two touches_named maps."""
    out = set()
    for pa, names_a in a.items():
        for pb, names_b in b.items():
            if not (_covers(pa, pb) or _covers(pb, pa)):
                continue
            path = pa if len(pa) >= len(pb) else pb
            if names_a is None or names_b is None:
                out.add(path)
            else:
                out.update(f"{path} ({name})" for name in names_a & names_b)
    return out


def overlaps_in(texts, statuses=("open", "answered")):
    """[(file, [job IDs])] for paths or names two or more open jobs both say they touch (P45). texts: {file name: entry text}.
    Queued jobs don't count: they wait for the job they'd overlap."""
    jobs = {}
    for name, text in texts.items():
        head = next((l[4:].strip() for l in text.split("\n") if l.startswith("### ")), name)
        meta = next((l for l in text.split("\n") if l.startswith("Author:")), "")
        status = next((p.split(":", 1)[1].strip() for p in meta.split(" | ") if p.strip().startswith("Status:")), "")
        if status.split(" ")[0] in statuses:
            jobs[head.split()[0]] = touches_named(text)
    out = {}
    ids = sorted(jobs)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            for shared in shared_touches(jobs[a], jobs[b]):
                out.setdefault(shared, set()).update([a, b])
    return sorted((k, sorted(v)) for k, v in out.items())


def overlaps(root):
    folder = os.path.join(root, FOLDER)
    return overlaps_in({n: open(os.path.join(folder, n), encoding="utf-8").read() for n, _, _ in entries(root)})


def main():
    root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    args = sys.argv[1:]
    if "-h" in args or "--help" in args:
        print(__doc__)
        return
    if not args:
        print(listing(root))
        print("commands: list, split, check, overlaps, archive (--help for the full text)")
        return
    if args[:1] == ["list"]:
        print(listing(root))
    elif args[:1] == ["check"]:
        staged = args[1:] == ["--staged"]
        problems = check_touches(root, () if staged else args[1:], staged=staged)
        for problem in problems:
            print(f"error: {problem}")
        if not staged:      # the hook's check stays the path check; it runs fill, which prints the rest
            wanted = set(args[1:])
            names = ([n for n, _, _ in entries(root) if (m := ID.match(n)) and m[0] in wanted] if wanted
                     else uncommitted_briefs(root))
            for line in notes_before_commit(root, names):
                print(line)
            if not problems:
                print(f"checked {len(names)} brief{'' if len(names) == 1 else 's'} not yet committed"
                      if not wanted else "checked")
        sys.exit(bool(problems))
    elif args[:1] == ["fill"] and args[1:] == ["--staged"]:
        fill_staged(root)
    elif args == ["close-follow-ups", "--staged"]:
        anchors = set().union(*(follow_ups.references(body) for _, body, _ in staged_briefs(root)))
        for anchor in sorted(follow_ups.close_staged(root, anchors)):
            print(f"closed follow-up {anchor}")
    elif args[:1] == ["overlaps"]:
        found = overlaps(root)
        for path, ids in found:
            print(f"{path}: {', '.join(ids)}")
        if not found:
            print("no two open jobs touch the same file")
        sys.exit(1 if found else 0)
    elif args[:1] == ["split"]:
        for name in split(root):
            print(f"moved {name[:-3].split('-')[0]} to {FOLDER}/{name}")
    elif args[:1] == ["archive"] and len(args) >= 2:
        hid, flags = args[1], args[2:]
        if hid.startswith("-") or any(f not in ("--commit", "--push") for f in flags):
            print(__doc__)
            sys.exit(2)
        push = "--push" in flags
        commit = push or "--commit" in flags
        head, sha, pushed = archive_and_commit(root, hid, commit=commit, push=push)
        print(f"archived {head}")
        if sha:
            print(f"committed {sha} Archive {head}")
        if pushed:
            print("pushed main")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
