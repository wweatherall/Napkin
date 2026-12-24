What today's test selection would have chosen for past batch merges, beside what each changed (H812). Findings: H812's Result.

    python3 probes/H812-merge-replay/replay.py [how many]

Run it from the code base's checkout; it only reads: the gate verdicts (`.git/napkin-gate-verdicts.jsonl`), main's reflog (the commit
main stood at before each batch landed) and git. It covers gates that ran without a selection; a line ends in MISSED when a feature
test that failed there isn't among the chosen ones. A batch that never landed has no base there: diff it by hand from its parent.
