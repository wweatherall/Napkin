# H550-correction-causes

Re-reads the corrections H542 counted (every pair it put in (a), (b) or (c), plus a random 40 of its (d)) and records the real cause of each; findings are in [docs/proposals/T359-correction-causes.md](../../docs/proposals/T359-correction-causes.md).

## Files

- `pairs_selected.json`: the 150 pairs read (110 of H542's (a)/(b)/(c) and 40 of its (d), seed 550), numbered `id` 1 to 150.
- `dossier.py`: writes the reading file for those pairs: the source job's brief and response, the later job's brief, and the later commit's diff on the touched files. (The file is 400 KB: regenerate it, it isn't kept.)
- `verdicts_01.tsv` ... `verdicts_10.tsv`: one line per pair, `id <TAB> cause <TAB> severity <TAB> one line of evidence`, written by hand after reading each dossier entry.
- `build_tables.py`: joins the readings to the pairs and H542's job table; writes `pairs.csv` (every reading, for H549) and `results.md` (the tables and the spot-check lists).
- `pairs.csv`, `results.md`: the output.

Causes: `coder`, `brief`, `william`, `inherited`, `nearby`, `feature`, `unclear` (definitions in the proposal). Counted: coder, brief, william.

## How to rerun

From the repository root (or any linked worktree):

```bash
python3 probes/H542-job-quality/extract_jobs.py          # ~50 s, regenerates raw_jobs.json, correction_pairs.json
python3 probes/H542-job-quality/classify_corrections.py  # classified_pairs.json, jobs_enriched.json
python3 probes/H550-correction-causes/dossier.py probes/H550-correction-causes/pairs_selected.json /tmp/dossier.txt   # to read the pairs again
python3 probes/H550-correction-causes/build_tables.py    # pairs.csv, results.md
```

The readings are mine (Claude, Sonnet 5.5), so they don't regenerate: `build_tables.py` only joins them. Git history moves, so rerunning H542 later gives other pairs; `pairs_selected.json` keeps the 150 read here.
