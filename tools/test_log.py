#!/usr/bin/env python3
"""Checks tools/log.py (T92): add, note and show, on copies of the real decision log in a temporary git
repository (on main, and on a branch). Prints PASS/FAIL per check and one summary line:
LOG TESTS: N passed, M failed."""
import atexit
from contextlib import redirect_stdout
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import log
import number_ids
import sort_decision_log as s

REPO = os.path.dirname(HERE)
NEW = "-" + "new-"   # written in two halves so number_ids.py never numbers this file's examples
TODAY = "2031-01-02"
RESULTS = []
VERBOSE = "-v" in sys.argv[1:] or "--verbose" in sys.argv[1:]


def check(name, ok):
    RESULTS.append(bool(ok))
    if not ok or VERBOSE:
        print(("PASS " if ok else "FAIL ") + name)


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)


_TEMPLATE_REPO = None


def _template_repo():
    global _TEMPLATE_REPO
    if _TEMPLATE_REPO is None:
        root = tempfile.mkdtemp(prefix="logtest-tmpl-")
        atexit.register(shutil.rmtree, root, True)
        os.makedirs(os.path.join(root, "docs"))
        os.makedirs(os.path.join(root, "03_Past_Decisions"))
        for rel in (s.LIVE, s.ARCHIVE):
            shutil.copy(os.path.join(REPO, rel), os.path.join(root, rel))
        for folder in (s.RULINGS_DIR, s.WORK_DIR, s.QUESTIONS_DIR):
            shutil.copytree(os.path.join(REPO, folder), os.path.join(root, folder))
        cdir = s.comitatus_rulings_dir(REPO)
        if cdir:
            for fn in os.listdir(cdir):
                if fn.endswith(".md"):
                    shutil.copy(os.path.join(cdir, fn), os.path.join(root, s.RULINGS_DIR, fn))
        git(root, "init", "-q", "-b", "main")
        git(root, "add", ".")
        git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "log")
        _TEMPLATE_REPO = root
    return _TEMPLATE_REPO


def repo(branch="main"):
    root = tempfile.mkdtemp(prefix="logtest-")
    shutil.rmtree(root)
    shutil.copytree(_template_repo(), root)
    if branch != "main":
        git(root, "checkout", "-qb", branch)
    return root


def text(root, rel=s.LIVE):
    return open(os.path.join(root, rel), encoding="utf-8").read()


def report_merge_main(root, failed):
    if not failed:
        return
    cdir = s.comitatus_rulings_dir(root)
    if not cdir:
        return
    indexed = {s.row_id(line) for rel in (s.LIVE, s.ARCHIVE) for line in text(root, rel).splitlines()}
    missing = sorted(ident for ident, ruling in s.read_entries(cdir).items()
                     if ruling["meta"].get("Subject") == "Process" and ident not in indexed)
    if missing:
        print(f"merge main: comitatus has rulings this branch's index lacks ({', '.join(missing)})")


def fails(fn, *args, has=""):
    try:
        fn(*args)
    except log.LogError as e:
        return has in str(e)
    return False


def tidy_ok(root):
    return s.check_files(
        text(root), text(root, s.ARCHIVE),
        rulings_dir=os.path.join(root, s.RULINGS_DIR),
        work_dir=os.path.join(root, s.WORK_DIR),
        questions_dir=os.path.join(root, s.QUESTIONS_DIR),
    ) == []


def next_number(root, kind):
    hi, width = number_ids.taken(root).get(kind, (0, 2))
    return f"{kind}{hi + 1:0{width}d}"


def show_checks():
    root = repo()
    out = log.show(root, "Snapping")
    check("show subject: that subject's ### group only", out.startswith("### Snapping\n") and "| I19 |" in out
          and "### Measurements" not in out and "## Principles" not in out)
    check("show subject: a unique start of the name, any case", log.show(root, "push") == log.show(root, "Push/Pull"))
    check("show subject: an ambiguous start names the candidates", fails(log.show, root, "m", has="could be"))
    check("show subject: an unknown subject lists the subjects", fails(log.show, root, "Nope", has="Snapping"))
    t = log.show(root, None, True)
    check("show --top: header, Subjects, Principles, stops before ## Decisions",
          t.startswith("# ") and "## Subjects" in t and "| G01 |" in t and "## Decisions" not in t)
    both = log.show(root, "Snapping", True)
    check("show subject --top: the top, then the group", both.startswith(t) and both.endswith(out))
    live = log.show(root, "I19")
    check("show <ID> prints the file and its principles' status lines",
          live.startswith("# I19 — ") and "Status: " in live and "Principles it names:" in live
          and "# G06 — " in live and "\nStatus: Active | Date: " in live)
    det = log.show(root, "I35")
    check("show ID with details: its ## Details section follows", "\n## Details\n" in det)
    arch_id = next(s.row_id(l) for l in text(root, s.ARCHIVE).split("\n")
                   if s.row_id(l) and s.where(text(root, s.ARCHIVE), s.row_id(l))[0] == "## Superseded decisions")
    arch = log.show(root, arch_id)
    check("show ID in the archive", arch.startswith(f"# {arch_id} — ") and "Status: Superseded" in arch)
    work = log.show(root, "T9")
    check("show a Work list ID", work.startswith("# T9 — ") and "Status: Open" in work)
    g01 = log.show(root, "G01")
    check("show G01 lists the rulings that name it (Explains)",
          "\nExplains: " in g01 and "A02" in g01.split("\nExplains: ")[-1])
    check("show an unknown ID fails", fails(log.show, root, "I999", has="no row I999"))
    check("show without anything fails", fails(log.show, root, None, False))
    shutil.rmtree(root)


def add_checks(on_main):
    where = "main" if on_main else "a branch"
    root = repo("main" if on_main else "claude/x")
    want = {k: (next_number(root, k) if on_main else f"{k}{NEW}1") for k in "IGQTA"}
    row = log.add(root, "I", "Boards snap to the grid.", {"subject": "snap", "principles": "G03, G05",
                                                          "why": "Because.", "where": "inference.gd"}, today=TODAY)
    rfile = os.path.join(root, s.RULINGS_DIR, f"{want['I']}.md")
    check(f"add a decision on {where}: {want['I']}", row == f"| {want['I']} | Boards snap to the grid. | Active |"
          and os.path.isfile(rfile))
    if not on_main:
        check("add writes a ruling file with a placeholder on a branch",
              os.path.isfile(rfile) and f"# {want['I']} — Boards snap to the grid." in open(rfile).read())
    check(f"add a decision on {where}: under its subject's group",
          s.where(text(root), want["I"]) == ("## Decisions", "Snapping"))
    check(f"add a decision on {where}: the Subjects index lists it",
          re.search(rf"^\| Snapping \|.*\b{re.escape(want['I'])}\b", text(root), re.M) is not None)
    if not on_main:
        two = log.add(root, "I", "A second one.", {"area": "Output", "principles": "—"}, today=TODAY)
        check("add on a branch: the next placeholder counts the ones already there", two.startswith(f"| I{NEW}2 |"))
    log.add(root, "A", "An architecture rule.", {"subject": "Architecture", "principles": "G12",
                                                "rel": "Refines A02"}, today=TODAY)
    check(f"add another decision kind on {where}", s.where(text(root), want["A"]) == ("## Decisions", "Architecture")
          and "Refines A02" in log.show(root, want["A"]))
    g = log.add(root, "G", "Tools say what they will do.", {}, today=TODAY)
    check(f"add a principle on {where}", s.where(text(root), want["G"]) == ("## Principles", None)
          and g.startswith(f"| {want['G']} | Tools say what they will do. | Active |"))
    if on_main:
        log.set_ruling(root, want["I"], {"status": "Superseded", "rel": f"Replaced by {want['A']}"})
        check("set --status supersedes without editing by hand",
              s.where(text(root, s.ARCHIVE), want["I"]) == ("## Superseded decisions", None)
              and s.where(text(root), want["I"]) is None
              and "Status: Superseded" in open(rfile).read()
              and f"Replaced by {want['A']}" in open(rfile).read())
    q = log.add(root, "Q", "Should arrays wrap?", {"why": "Asked in H0."}, today=TODAY)
    qfile = os.path.join(root, s.QUESTIONS_DIR, f"{want['Q']}.md")
    check(f"add a question on {where}", s.where(text(root), want["Q"]) == ("## Open questions", None)
          and q == f"| {want['Q']} | Should arrays wrap? | Open |"
          and os.path.isfile(qfile) and "Notes: Asked in H0." in open(qfile).read())
    t = log.add(root, "T", "Build the thing.", {"rel": "Q4", "result": "Start here."}, today=TODAY)
    tfile = os.path.join(root, s.WORK_DIR, f"{want['T']}.md")
    check(f"add a Work list item on {where}", s.where(text(root), want["T"]) == ("## Work list", None)
          and t == f"| {want['T']} | Build the thing. | Open |"
          and os.path.isfile(tfile) and "Result / next step: Start here." in open(tfile).read())
    if not on_main:
        check("add T writes a placeholder file on a branch",
              os.path.isfile(tfile) and f"# {want['T']} — Build the thing." in open(tfile).read())
    check(f"after adding on {where} the log passes sort_decision_log.py --check", tidy_ok(root))
    if on_main:
        lines = text(root).split("\n")
        ids = [s.row_id(l) for l in lines if s.row_id(l) and s.row_id(l).startswith("T")]
        check("add on main: the new row sorts into ID order", ids == sorted(ids, key=lambda x: s.key(f"| {x} |")))
    shutil.rmtree(root)


def error_checks():
    root = repo()
    before = text(root)
    bad = [
        ("a decision without --subject", ("I", "x", {"principles": "G01"}), "--subject"),
        ("a decision without --principles", ("I", "x", {"subject": "Output"}), "--principles"),
        ("a principle that doesn't exist", ("I", "x", {"subject": "Output", "principles": "G99"}), "G99"),
        ("a status the table doesn't allow", ("T", "x", {"status": "Active"}), "isn't one of"),
        ("a '|' in the text", ("T", "a | b", {}), "'|'"),
        ("kind H (handoff entries aren't log rows)", ("H", "x", {}), "kind"),
        ("an option the kind doesn't take", ("T", "x", {"where": "here"}), "--where"),
    ]
    for name, args, has in bad:
        check(f"add refuses {name}", fails(log.add, root, *args, has=has))
    check("a refused add leaves the log as it was", text(root) == before)
    check("an unknown option is refused", fails(log.parse, ["--colour", "red"], has="unknown option"))
    shutil.rmtree(root)


def note_checks():
    root = repo()
    res = log.note(root, "T9", "Note one.")
    t9_path = os.path.join(root, s.WORK_DIR, "T9.md")
    check("note appends to a Work list file's Result line",
          res == "Result / next step: Note one."
          and "Result / next step: Note one." in open(t9_path, encoding="utf-8").read())
    res = log.note(root, "T9", "Note two.")
    check("note: a second note follows the first",
          res == "Result / next step: Note one. Note two."
          and "Result / next step: Note one. Note two." in open(t9_path, encoding="utf-8").read())
    full = next(ident for ident, e in s.read_entries(os.path.join(root, s.WORK_DIR)).items()
                if e["meta"].get("Status") == "Open" and e["result"])
    old = s.read_entry(os.path.join(root, s.WORK_DIR), full)["result"]
    check("note: kept after the existing result", log.note(root, full, "More.") == f"Result / next step: {old} More.")
    check("note: a decision isn't a Work list row", fails(log.note, root, "I19", "x", has="under Decisions"))
    check("note: an unknown ID", fails(log.note, root, "T999", "x", has="isn't in the Work list"))
    check("after notes the log passes sort_decision_log.py --check", tidy_ok(root))
    shutil.rmtree(root)


def tunable_checks():
    root = repo()
    row = log.add(root, "tunable", "PROBE_S", {"value": "0.5 s", "does": "How often it looks.",
                                               "where": "tools/x.py", "decision": "P24, P27"})
    lines = text(root).split("\n")
    tun = [t for t in s.tables(lines) if t[3] == "## Tunables"][0]
    check("tunable: the row has the Tunables columns, in order",
          row == "| PROBE_S | 0.5 s | How often it looks. | tools/x.py | P24, P27 |")
    check("tunable: it goes at the end of the Tunables table", lines[tun[2][-1]] == row)
    check("tunable: the log still checks out", tidy_ok(root))
    check("tunable: a name already in the table is refused",
          fails(log.add, root, "tunable", "PROBE_S", {"value": "1", "does": "x", "where": "y", "decision": "P24"},
                has="already"))
    check("tunable: a missing column is refused",
          fails(log.add, root, "tunable", "OTHER", {"value": "1", "does": "x", "where": "y"}, has="--decision"))
    check("tunable: a decision's option is refused",
          fails(log.add, root, "tunable", "OTHER", {"value": "1", "does": "x", "where": "y", "decision": "P24",
                                                     "why": "z"}, has="--why"))
    r = subprocess.run([sys.executable, os.path.join(HERE, "log.py"), "add", "tunable", "CLI_S", "--value", "2",
                        "--does", "From the command line.", "--where", "tools/y.py", "--decision", "P24"],
                       cwd=root, capture_output=True, text=True)
    check("tunable: from the command line", r.returncode == 0 and r.stdout.strip() ==
          "| CLI_S | 2 | From the command line. | tools/y.py | P24 |")
    shutil.rmtree(root)


def placeholder_checks():
    root = repo("claude/ph")
    next_process_id = log.next_id(root, "P", False)
    open(os.path.join(root, "CLAUDE.md"), "w").write(f"Rule {next_process_id} says so (written before its row exists).\n")
    live = text(root).replace("\n## Work list", f"\nSee T{NEW}4 in prose.\n\n## Work list", 1)
    open(os.path.join(root, s.LIVE), "w").write(live)
    git(root, "add", "."); git(root, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "mentions")
    row = log.add(root, "P", "A process rule.", {"subject": "Process", "principles": "—"}, today=TODAY)
    check("placeholder: one only mentioned in another file doesn't count",
          row.startswith(f"| {next_process_id} |"))
    row = log.add(root, "T", "An item.", {"covers": "T9"})
    check("placeholder: one only mentioned in the log's prose doesn't count either", row.startswith(f"| T{NEW}1 |"))
    row = log.add(root, "T", "Another.", {"covers": "T9"})
    check("placeholder: a row that defines one does count", row.startswith(f"| T{NEW}2 |"))
    live = text(root).replace("\n## Details\n", f"\n## Details\n\n### T{NEW}7\n\nLong text.\n", 1)
    open(os.path.join(root, s.LIVE), "w").write(live)
    check("placeholder: so does a ### Details heading", log.next_id(root, "T", False) == f"T{NEW}8")
    shutil.rmtree(root)


def cli_checks():
    root = repo("claude/cli")
    run = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, "log.py"), *a], cwd=root,
                                    capture_output=True, text=True)
    r = run("add", "T", "From the command line.", "--covers", "T9")
    check("command line: add prints the row it wrote", r.returncode == 0 and r.stdout.startswith(f"| T{NEW}1 |"))
    r = run("show", "Nope")
    check("command line: an unknown subject exits 1 with a message", r.returncode == 1 and "no subject" in r.stderr)
    r = run("show", "T9", "--top")
    check("command line: show ID --top", r.returncode == 0 and "## Subjects" in r.stdout and "# T9 — " in r.stdout)
    shutil.rmtree(root)


def pick_checks():
    root = repo()
    res = log.pick(root, "T9", who="claude", today=TODAY)
    t9_text = open(os.path.join(root, s.WORK_DIR, "T9.md"), encoding="utf-8").read()
    check("pick moves an Open item to Picked up with who and when",
          f"Status: Picked up (claude, {TODAY})" in res
          and f"Status: Picked up (claude, {TODAY})" in t9_text)
    check("pick refuses an item that isn't Open",
          fails(log.pick, root, "T9", has="not Open"))
    # Reopen preserves Jobs: and show prints it
    t9_with_jobs = t9_text.replace(f"Status: Picked up (claude, {TODAY}) | Covers:", "Status: Done | Covers:")
    t9_with_jobs = t9_with_jobs.replace("\n\n", "\nJobs: H10 merged abc1234\n\n", 1)
    open(os.path.join(root, s.WORK_DIR, "T9.md"), "w", encoding="utf-8").write(t9_with_jobs)
    log.set_ruling(root, "T9", {"status": "Open"})
    shown = log.show(root, "T9")
    check("set --status Open keeps Jobs: and show prints it",
          "Status: Open" in shown and "Jobs: H10 merged abc1234" in shown)
    shutil.rmtree(root)


def comitatus_checks():
    base = os.path.realpath(tempfile.mkdtemp(prefix="log-comitatus-"))
    org = os.path.join(base, "org")
    proj = os.path.join(org, "08_Code_Bases", "Proj")
    os.makedirs(os.path.join(org, "03_Past_Decisions", "rulings"))
    os.makedirs(os.path.join(proj, "03_Past_Decisions", "rulings"))
    os.makedirs(os.path.join(proj, "03_Past_Decisions", "work"))
    os.makedirs(os.path.join(proj, "03_Past_Decisions", "questions"))
    for repo in (org, proj):
        for c in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.invalid"], ["config", "user.name", "t"],
                  ["commit", "-q", "--allow-empty", "-m", "base"]):
            subprocess.run(["git", "-C", repo, *c], capture_output=True)
    remote = org + ".remote.git"
    subprocess.run(["git", "init", "-q", "--bare", remote], capture_output=True)
    subprocess.run(["git", "-C", org, "remote", "add", "origin", remote], capture_output=True)
    subprocess.run(["git", "-C", org, "push", "-q", "-u", "origin", "main"], capture_output=True)

    open(os.path.join(org, "03_Past_Decisions", "rulings", "P16.md"), "w").write(
        "# P16 — Only the integrator merges.\n\nStatus: Active | Subject: Process | Principles: — | Date: 2026-11-22\n\n"
        "Only the integrator merges.\n")
    open(os.path.join(proj, "03_Past_Decisions", "rulings", "G01.md"), "w").write(
        "# G01 — Feel first.\n\nStatus: Active | Date: 2026-11-22\n\nFeel first.\n")
    live_txt = (
        "# Log\n\n## Subjects\n\n| Subject | Covers | Decisions |\n|---|---|---|\n"
        "| Process | How agents work. | P16 |\n\n"
        "## Principles\n\n| ID | Principle | Status | Explains | Date |\n|---|---|---|---|---|\n"
        "| G01 | Feel first. | Active | — | 2026-11-22 |\n\n"
        "## Decisions\n\n### Process\n\n| ID | Decision | Status |\n|---|---|---|\n"
        "| P16 | Only the integrator merges. | Active |\n\n"
        "## Open questions\n\n| ID | Question | Status | Notes |\n|---|---|---|---|\n\n"
        "## Work list\n\n| ID | Item | Status | Covers | Result / next step |\n|---|---|---|---|---|\n\n"
        "## Tunables\n\n| Setting | Value | What it does | File | Decision |\n|---|---|---|---|---|\n"
    )
    arch_txt = (
        "# Archive\n\n## Superseded decisions\n\n| ID | Decision | Status | Principles | Where | Date |\n|---|---|---|---|---|---|\n\n"
        "## Decided questions\n\n| ID | Question | Status | Notes |\n|---|---|---|---|\n\n"
        "## Done work\n\n| ID | Item | Status | Covers | Result / next step |\n|---|---|---|---|---|\n"
    )
    open(os.path.join(proj, s.LIVE), "w").write(live_txt)
    open(os.path.join(proj, s.ARCHIVE), "w").write(arch_txt)
    subprocess.run(["git", "-C", org, "add", "-A"], capture_output=True)
    subprocess.run(["git", "-C", org, "commit", "-qm", "seed org"], capture_output=True)
    subprocess.run(["git", "-C", org, "push", "-q"], capture_output=True)
    subprocess.run(["git", "-C", proj, "add", "-A"], capture_output=True)
    subprocess.run(["git", "-C", proj, "commit", "-qm", "seed proj"], capture_output=True)

    old_env = os.environ.get("NAPKIN_COMITATUS")
    os.environ.pop("NAPKIN_COMITATUS", None)
    try:
        check("show reads P16 from comitatus", "Only the integrator merges." in log.show(proj, "P16"))
        log.add(proj, "P", "New org rule.", {"subject": "Process", "principles": "G01"}, on_main=True, today="2026-11-27")
        check("add --subject Process on main writes to comitatus and commits+pushes it",
              os.path.isfile(os.path.join(org, "03_Past_Decisions", "rulings", "P17.md"))
              and not os.path.exists(os.path.join(proj, "03_Past_Decisions", "rulings", "P17.md"))
              and "P17:" in subprocess.run(["git", "-C", remote, "log", "--oneline", "-1", "main"],
                                          capture_output=True, text=True).stdout)
        subprocess.run(["git", "-C", proj, "checkout", "-qb", "gemini/test-branch"], capture_output=True)
        log.add(proj, "P", "Branch org rule.", {"subject": "Process", "principles": "G01"}, on_main=False, today="2026-11-27")
        check("add --subject Process on a branch writes placeholder in Napkin",
              os.path.isfile(os.path.join(proj, "03_Past_Decisions", "rulings", "P-new-1.md")))
        try:
            log.set_ruling(proj, "P16", {"status": "Superseded"})
            check("set on comitatus ruling is refused on a branch", False)
        except log.LogError as e:
            check("set on comitatus ruling is refused on a branch with exact message",
                  str(e) == "P16 lives in comitatus; the integrator changes it on main")

        out = io.StringIO()
        with redirect_stdout(out):
            report_merge_main(proj, failed=True)
        check("failed log checks with a complete index print no merge hint", out.getvalue() == "")

        open(os.path.join(proj, s.LIVE), "w").write(live_txt)
        archive = os.path.join(proj, s.ARCHIVE)
        with open(archive, "w", encoding="utf-8") as f:
            f.write(arch_txt.replace("## Decided questions", "| P17 | New org rule. | Superseded | G01 | — | 2026-11-27 |\n\n"
                                    "## Decided questions"))
        out = io.StringIO()
        with redirect_stdout(out):
            report_merge_main(proj, failed=True)
        check("a ruling in the archive index does not trigger the merge hint", out.getvalue() == "")

        with open(archive, "w", encoding="utf-8") as f:
            f.write(arch_txt)
        with redirect_stdout(out):
            report_merge_main(proj, failed=False)
        check("passing log checks with a missing ruling print no merge hint", out.getvalue() == "")

        with redirect_stdout(out):
            report_merge_main(proj, failed=True)
        check("failed log checks with a missing ruling print one merge hint for its ID",
              out.getvalue() == "merge main: comitatus has rulings this branch's index lacks (P17)\n")
    finally:
        if old_env is not None:
            os.environ["NAPKIN_COMITATUS"] = old_env
    shutil.rmtree(base)


def main():
    show_checks()
    add_checks(True)
    add_checks(False)
    error_checks()
    note_checks()
    pick_checks()
    tunable_checks()
    placeholder_checks()
    cli_checks()
    comitatus_checks()
    passed = sum(RESULTS)
    report_merge_main(REPO, failed=passed != len(RESULTS))
    print(f"LOG TESTS: {passed} passed, {len(RESULTS) - passed} failed")
    sys.exit(0 if passed == len(RESULTS) else 1)


if __name__ == "__main__":
    main()
