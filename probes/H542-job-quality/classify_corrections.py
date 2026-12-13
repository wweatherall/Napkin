#!/usr/bin/env python3
"""Classify all 14-day modification pairs and future refactors into (a)/(b)/(c)/(d) with one-line evidence.

Reads:
  probes/H542-job-quality/raw_jobs.json
  probes/H542-job-quality/correction_pairs.json
  docs/handoff-archive.md, docs/handoff/*.md
  03_Past_Decisions/rulings/*.md
  ~/Documents/Napkin/Feedback/ (via tools/READ_WILLIAMS_FEEDBACK.py --no-mark)

Writes:
  probes/H542-job-quality/classified_pairs.json
  probes/H542-job-quality/jobs_enriched.json
"""

from __future__ import annotations

import json
import pathlib
import re
import subprocess
from collections import Counter, defaultdict

PROBE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PROBE_DIR.parent.parent

from extract_jobs import parse_handoffs  # noqa: E402


def load_williams_feedback_index() -> dict[str, str]:
    """Read William's feedback bundles without marking them read."""
    try:
        out = subprocess.check_output(
            ["python3", "tools/READ_WILLIAMS_FEEDBACK.py", "--no-mark"],
            cwd=REPO_ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        return {}
    idx: dict[str, str] = {}
    for line in out.splitlines():
        m = re.match(r"^(\d{4}-\d{2}-\d{2}\s+\d{6})\s+(.*)$", line.strip())
        if m:
            idx[m.group(1)] = m.group(2).strip()
    return idx


# Specific signals for (c): William changing/specifying design, defaults, feel, or visuals
WILLIAM_DESIGN_RE = re.compile(
    r"\b("
    r"messed\s+up\s+the\s+default|change\s+the\s+default|switch(?:ed)?\s+the\s+default|default\s+should\s+be|"
    r"feel(?:s)?\s+(?:more|better|like|too)|dashes\s+(?:twice|measured|longer|shorter|fade|sliding)|"
    r"soften|quieter|fainter|brighter|prettier|refined\s+feeling|live\s+up\s+to|"
    r"would\s+be\s+nice|there\s+should\s+be\s+a\s+way|needs?\s+specification|design\s+change|"
    r"william(?:'s)?\s+(?:chose|picked|decided|preferred|specified|wants|asked\s+for|switched|tweaked|feel)|"
    r"snap\s+to\s+the\s+middle|editable\s+properties|clickable\s+history|ghost|genie"
    r")\b",
    re.I,
)

# Hard bug/crash/correctness symptoms (not a design preference)
HARD_BUG_RE = re.compile(
    r"\b("
    r"crash(?:es|ed|ing)?|vanish(?:es|ed)?|disappear(?:s|ed)?|loses?\s+a\s+board|lost\s+a\s+board|"
    r"traceback|exception|typeerror|keyerror|attributeerror|undefined|null\s+instance|segfault|"
    r"regression|broke\b|broken|wrong\s+(?:face|normal|sign|direction|axis|value|size|box|order)|"
    r"off-?by-?one|clobber|corrupt|doesn't\s+(?:work|pan|cut|apply|save|snap|close|update)|"
    r"won't\s+(?:cut|open|save|close|move|place)|can't\s+(?:place|move|edit|open|delete)|"
    r"didn't\s+(?:pan|apply|update|work|close|save)|fails?\b|failed\b|failing\b|reject(?:s|ed|ion)?|"
    r"mismatch|stale|left\s+behind|leak|hang|hung"
    r")\b",
    re.I,
)

# Explicit brief-omission / integrator-gap signals for (b)
EXPLICIT_BRIEF_GAP_RE = re.compile(
    r"\b("
    r"brief\s+(?:didn't|did\s+not|missed|omitted|forgot|never|was\s+wrong|left\s+out)|"
    r"not\s+in\s+(?:its\s+)?brief|outside\s+(?:its\s+)?touches|forgot\s+to\s+mention|"
    r"wasn't\s+specified\s+in\s+the\s+brief|brief\s+said\s+nothing"
    r")\b",
    re.I,
)

# Cross-cutting / spec-scope omission signals when source brief didn't mention them
SPEC_SCOPE_TOPICS = [
    ("old-file", ("old-file", "old file", "legacy", "older model", "adopted", "reopen")),
    ("sloped/tilted", ("sloped", "tilted", "unrounded", "non-axis")),
    ("every-kind", ("every kind of", "all kinds of", "every row", "every board", "polar", "mirror", "assembly")),
    ("conflict/worktree", ("merge conflict", "worktree", "second integrator", "stale lock")),
    ("units/imperial", ("any units", "imperial", "fractional", "grid step")),
]

HUB_FILES = {
    "viewport/main.gd",
    "worker/model.py",
    "worker/session.py",
    "viewport/keys.gd",
    "viewport/document.gd",
    "viewport/presenter.gd",
    "tools/job.py",
    "tools/integrate.py",
}


def topic_overlap(title_a: str, title_b: str) -> bool:
    stop = {
        "with", "from", "that", "this", "when", "into", "after", "only", "make", "work",
        "still", "more", "some", "board", "boards", "file", "files", "tool", "tools",
        "step", "steps", "line", "lines", "window", "worker", "viewport", "model",
    }
    wa = {w for w in re.findall(r"[a-z]{4,}", title_a.lower()) if w not in stop}
    wb = {w for w in re.findall(r"[a-z]{4,}", title_b.lower()) if w not in stop}
    return bool(wa & wb)


def classify_pair(
    pair: dict,
    src: dict,
    later: dict | None,
    src_h: dict,
    later_h: dict | None,
    fb_index: dict[str, str],
) -> tuple[str, str, bool]:
    """Return (category, one_line_evidence, is_refactor_reshape)."""
    later_id = pair["later_job"]
    lines = pair["lines_changed"]
    files = pair["files"]
    subj = pair.get("later_subject", "")
    src_id = pair["source_job"]
    src_brief_low = (src_h.get("brief_text") or "").lower()
    src_title = src_h.get("title") or ""
    src_rulings = set(src_h.get("brief_refs_rulings") or [])

    # Case 1: small-fixes commit
    if later_id.startswith("small-fixes:"):
        if WILLIAM_DESIGN_RE.search(subj) and not HARD_BUG_RE.search(subj):
            return ("c", f"{later_id} ({lines}L): William feel/visual tweak — {subj[:90]}", False)
        if EXPLICIT_BRIEF_GAP_RE.search(subj):
            return ("b", f"{later_id} ({lines}L): brief gap — {subj[:90]}", False)
        return ("a", f"{later_id} ({lines}L): small-fixes bug fix on {files[0]} — {subj[:90]}", False)

    # Case 2: direct commit on main
    if later_id.startswith("direct:"):
        s_low = subj.lower()
        # Policy/process/William design tweaks (e.g., P78, P79, P90, hopper_settings)
        if re.search(r"\b[ADGIMPQUW]\d+\b", subj) and ("william" in s_low or "replaces " in s_low or "scrap " in s_low):
            return ("c", f"{later_id} ({lines}L): William policy/design change — {subj[:90]}", False)
        if WILLIAM_DESIGN_RE.search(subj) and not HARD_BUG_RE.search(subj):
            return ("c", f"{later_id} ({lines}L): William design/tuning commit — {subj[:90]}", False)
        if HARD_BUG_RE.search(subj) or re.search(r"\bfix(?:es|ed)?\b", s_low):
            return ("a", f"{later_id} ({lines}L): direct fix on {files[0]} — {subj[:90]}", False)
        return ("d", f"{later_id} ({lines}L): routine direct commit — {subj[:90]}", False)

    # Case 3: later merged job H###
    lkind = later["kind"] if later else "unknown"
    ltitle = (later_h.get("title") if later_h else "") or subj
    lrefs = (later_h.get("references") if later_h else "") or ""
    lbrief = (later_h.get("brief_text") if later_h else "") or ""
    ltext = f"{ltitle}\n{lrefs}\n{lbrief[:1200]}"
    ltext_low = ltext.lower()
    explicitly_names_src = src_id in (later_h.get("brief_refs_jobs", []) if later_h else []) or (src_id in ltitle)

    # Check William feedback bundle citations & ruling replacements
    fb_cites = re.findall(r"2026-\d{2}-\d{2}\s+\d{6}", ltext)
    fb_texts = [fb_index.get(c, "") for c in fb_cites if c in fb_index]
    fb_blob = " ".join(fb_texts)
    has_william_ref = bool(fb_cites) or bool(re.search(r"\bWilliam,\s*2026-", lrefs))
    replaces_src_ruling = any(
        re.search(rf"\breplaces?\s+{re.escape(r)}\b", ltext, re.I) for r in src_rulings
    )

    # Helper: did later brief fix a cross-cutting scope topic that src's brief never mentioned?
    missed_spec_topic = ""
    for label, kws in SPEC_SCOPE_TOPICS:
        if any(k in ltitle.lower() or k in lrefs.lower() for k in kws):
            if not any(k in src_brief_low for k in kws):
                missed_spec_topic = label
                break

    # Subcase 3A: Later job is a BUG fix
    if lkind == "bug":
        # Incidental 1-2 line touch in a shared hub file during an unrelated bug fix -> (d)
        if lines <= 2 and not explicitly_names_src and all(f in HUB_FILES for f in files) and not topic_overlap(src_title, ltitle):
            return ("d", f"{later_id} ({lines}L): incidental touch in hub {files[0]} during unrelated bug '{ltitle[:55]}'", False)

        # (c) William design/feel change written up as a bug
        if (replaces_src_ruling or (has_william_ref and WILLIAM_DESIGN_RE.search(ltext + " " + fb_blob))) and not HARD_BUG_RE.search(ltitle):
            return ("c", f"{later_id} ({lines}L): William design/behaviour specification — {ltitle[:85]}", False)

        # (b) Explicit brief gap or missed cross-cutting spec topic not in source brief
        if EXPLICIT_BRIEF_GAP_RE.search(ltext):
            return ("b", f"{later_id} ({lines}L): explicit brief omission — {ltitle[:85]}", False)
        if missed_spec_topic and not re.search(r"\b(regression|crash|traceback|undefined|typeerror|typo)\b", ltext_low):
            return ("b", f"{later_id} ({lines}L): brief omitted '{missed_spec_topic}' case — {ltitle[:80]}", False)
        if not explicitly_names_src and src.get("touches_recall") is not None and src["touches_recall"] < 0.5 and src.get("parts_crossed", 0) >= 2:
            return ("b", f"{later_id} ({lines}L): brief missed scope (recall={src['touches_recall']:.2f}) — {ltitle[:80]}", False)

        # (a) Coder bug/error against its brief
        tag = f"names {src_id}" if explicitly_names_src else f"fixes {files[0]}"
        return ("a", f"{later_id} ({lines}L): bug fix ({tag}) — {ltitle[:85]}", False)

    # Subcase 3B: Later job is a REFACTOR
    if lkind == "refactor":
        src_added = max(src.get("app_lines_added", 0), 1)
        is_reshape = lines >= 5 or (lines / src_added) >= 0.15

        if replaces_src_ruling or (has_william_ref and WILLIAM_DESIGN_RE.search(ltext + " " + fb_blob)):
            return ("c", f"{later_id} ({lines}L): refactor for William's design/ruling — {ltitle[:80]}", is_reshape)
        if explicitly_names_src and re.search(r"\b(hack|workaround|broken|wrong|duplicat|regression|bug)\b", ltext_low):
            return ("a", f"{later_id} ({lines}L): refactor fixing {src_id}'s implementation — {ltitle[:80]}", is_reshape)
        if explicitly_names_src and EXPLICIT_BRIEF_GAP_RE.search(ltext):
            return ("b", f"{later_id} ({lines}L): refactor fixing brief gap in {src_id} — {ltitle[:80]}", is_reshape)
        return ("d", f"{later_id} ({lines}L): planned/structural refactor — {ltitle[:80]}", is_reshape)

    # Subcase 3C: Later job is FEATURE / TOOLING / PERFORMANCE / etc.
    if replaces_src_ruling:
        return ("c", f"{later_id} ({lines}L): supersedes ruling from {src_id} — {ltitle[:80]}", False)
    if has_william_ref and WILLIAM_DESIGN_RE.search(ltext + " " + fb_blob) and (explicitly_names_src or topic_overlap(src_title, ltitle)):
        return ("c", f"{later_id} ({lines}L): William design/feel update — {ltitle[:80]}", False)
    if explicitly_names_src and (HARD_BUG_RE.search(ltitle) or re.search(r"\bfix(?:es|ed)?\b", ltitle.lower())):
        if EXPLICIT_BRIEF_GAP_RE.search(ltext) or missed_spec_topic:
            return ("b", f"{later_id} ({lines}L): follow-up fixing brief gap in {src_id} — {ltitle[:80]}", False)
        return ("a", f"{later_id} ({lines}L): follow-up fixing bug in {src_id} — {ltitle[:80]}", False)
    if explicitly_names_src and src.get("partial_work") and re.search(r"\b(follow-?up|left\s+out|remaining|finish|part\s*2)\b", ltext_low):
        return ("b", f"{later_id} ({lines}L): follow-up completing partial scope from {src_id} — {ltitle[:80]}", False)

    # Default: normal follow-on work (d)
    return ("d", f"{later_id} ({lines}L, {lkind}): normal follow-on work — {ltitle[:80]}", False)


def main() -> None:
    jobs = json.loads((PROBE_DIR / "raw_jobs.json").read_text())
    pairs = json.loads((PROBE_DIR / "correction_pairs.json").read_text())
    by_id = {j["job"]: j for j in jobs}
    handoffs = parse_handoffs()
    fb_index = load_williams_feedback_index()

    classified_pairs: list[dict] = []
    by_src: dict[str, list[dict]] = defaultdict(list)

    for p in pairs:
        src = by_id[p["source_job"]]
        later = by_id.get(p["later_job"])
        src_h = handoffs.get(p["source_job"], {})
        later_h = handoffs.get(p["later_job"]) if later else None
        cat, ev, is_reshape = classify_pair(p, src, later, src_h, later_h, fb_index)
        rec = dict(p)
        rec["category"] = cat
        rec["evidence"] = ev
        rec["is_refactor_reshape"] = is_reshape
        rec["later_kind"] = later["kind"] if later else ("small-fixes" if p["later_job"].startswith("small-fixes") else "direct")
        classified_pairs.append(rec)
        by_src[p["source_job"]].append(rec)

    for j in jobs:
        jid = j["job"]
        ps = by_src.get(jid, [])
        cat_counts = Counter(p["category"] for p in ps)
        cat_lines = Counter()
        for p in ps:
            cat_lines[p["category"]] += p["lines_changed"]

        corrections = [p for p in ps if p["category"] in ("a", "b", "c")]
        refactors = [p for p in ps if p["is_refactor_reshape"]]

        j["corr_a_jobs"] = [p["later_job"] for p in ps if p["category"] == "a"]
        j["corr_b_jobs"] = [p["later_job"] for p in ps if p["category"] == "b"]
        j["corr_c_jobs"] = [p["later_job"] for p in ps if p["category"] == "c"]
        j["corr_d_jobs"] = [p["later_job"] for p in ps if p["category"] == "d"]

        j["corr_a_count"] = cat_counts["a"]
        j["corr_b_count"] = cat_counts["b"]
        j["corr_c_count"] = cat_counts["c"]
        j["corr_d_count"] = cat_counts["d"]
        j["corr_abc_count"] = cat_counts["a"] + cat_counts["b"] + cat_counts["c"]
        j["has_corr_a"] = cat_counts["a"] > 0
        j["has_corr_b"] = cat_counts["b"] > 0
        j["has_corr_c"] = cat_counts["c"] > 0
        j["has_corr_abc"] = j["corr_abc_count"] > 0

        j["corr_a_lines"] = cat_lines["a"]
        j["corr_b_lines"] = cat_lines["b"]
        j["corr_c_lines"] = cat_lines["c"]
        j["corr_d_lines"] = cat_lines["d"]
        j["corr_abc_lines"] = cat_lines["a"] + cat_lines["b"] + cat_lines["c"]

        j["corr_evidence"] = " | ".join(f"[{p['category']}] {p['evidence']}" for p in corrections[:5])
        j["future_refactors_count"] = len(refactors)
        j["future_refactors"] = " | ".join(f"[{p['category']}] {p['later_job']}({p['lines_changed']}L)" for p in refactors[:5])

    (PROBE_DIR / "classified_pairs.json").write_text(json.dumps(classified_pairs, indent=2))
    (PROBE_DIR / "jobs_enriched.json").write_text(json.dumps(jobs, indent=2))

    cats = Counter(p["category"] for p in classified_pairs)
    print(f"Classified {len(classified_pairs)} pairs: {dict(cats)}")
    print(f"Jobs with any (a) coder error: {sum(1 for j in jobs if j['has_corr_a'])} / {len(jobs)}")
    print(f"Jobs with any (b) brief gap:   {sum(1 for j in jobs if j['has_corr_b'])} / {len(jobs)}")
    print(f"Jobs with any (c) William:     {sum(1 for j in jobs if j['has_corr_c'])} / {len(jobs)}")
    print(f"Jobs with any (a/b/c):         {sum(1 for j in jobs if j['has_corr_abc'])} / {len(jobs)}")
    print(f"Jobs with future refactors:    {sum(1 for j in jobs if j['future_refactors_count'] > 0)} / {len(jobs)}")


if __name__ == "__main__":
    main()
