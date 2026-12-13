#!/usr/bin/env python3
"""Build a reading dossier per pair: source brief, later brief, later diff on the touched files.
Usage: dossier.py pairs_selected.json out.txt"""
import json, re, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
texts = [(ROOT/"docs/handoff-archive.md").read_text(errors="replace")]
for p in sorted((ROOT/"docs/handoff").glob("*.md")):
    texts.append(p.read_text(errors="replace"))
blocks = {}
for t in texts:
    ms = list(re.finditer(r"^### (H\d+)\s*[—–-]\s*(.+)$", t, re.M))
    for i, m in enumerate(ms):
        blocks[m.group(1)] = t[m.start(): ms[i+1].start() if i+1 < len(ms) else len(t)]
def brief(jid, n):
    b = blocks.get(jid, "(no handoff block)")
    b = re.sub(r"\n{2,}", "\n", b)
    return b[:n]
def resp(jid, n):
    b = blocks.get(jid, "")
    m = re.search(r"^Response\s*[—:-]", b, re.M)
    return re.sub(r"\n{2,}", "\n", b[m.start():])[:n] if m else ""
def diff(sha, files, n):
    out = subprocess.run(["git", "diff", "-U1", sha+"^1", sha, "--", *files], cwd=ROOT, capture_output=True, text=True).stdout
    lines = [l for l in out.splitlines() if not l.startswith(("index ", "diff --git", "--- ", "+++ "))]
    return "\n".join(lines)[:n]
pairs = json.load(open(sys.argv[1]))
with open(sys.argv[2], "w") as f:
    for k, p in enumerate(pairs):
        f.write(f"\n\n######## PAIR {p['id']}  {p['source_job']} -> {p['later_job']}  cat={p['category']}  {p['lines_changed']}L  {p['days_later']}d  {p['later_subject']}\nH542 evidence: {p['evidence']}\n")
        f.write(f"--- SOURCE {p['source_job']} brief:\n{brief(p['source_job'], 650)}\n--- SOURCE response:\n{resp(p['source_job'], 300)}\n")
        f.write(f"--- LATER {p['later_job']} brief:\n{brief(p['later_job'], 900)}\n--- LATER diff ({', '.join(p['files'][:4])}):\n{diff(p['later_sha'], p['files'][:4], 900)}\n")
