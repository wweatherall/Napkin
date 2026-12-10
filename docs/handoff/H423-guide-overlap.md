### H423 — A check for the same idea written in two guides (one spot per idea)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: answered | For: small

Kind: tools
Brief effort: files_read=1 questions=0 revisions=0 full=true

References: H420's fifth recommendation (from H411); C06 (documentation in one spot per idea), C05.

Today: the guides (`AGENTS.md`, `BOARD.md`, `docs/integrator.md`, `docs/testing.md`, `worker/CLAUDE.md`,
`viewport/CLAUDE.md`, `viewport/tools/CLAUDE.md`) are edited by many jobs; H411 found the same rule written in two of
them, slightly differently. Nothing looks for that.

Touches: tools/check_guide_overlap.py (new), tools/README.md

Request: `tools/check_guide_overlap.py` lists sentences (or near-identical ones: the same words after lowercasing and
dropping punctuation, or a high overlap ratio you choose and state) found in two or more of those guides, each with
both places. Print a report and exit 0 (advice, not a gate, until William says otherwise). Run it once on main and
put the first report's count in the response. One line in `tools/README.md`.

Checks: none (G15); run it on main and say what it found, and whether any finding is a false match.

Response — claude (sonnet-coder, claude-birch-1210-131529), 2026-12-10: branch claude/h423-guide-overlap, commit
bcfd86a1. `tools/check_guide_overlap.py` splits the seven guides into sentences (fenced code dropped, wrapped lines
joined; a heading, bullet, table row or blank line ends a paragraph), compares each as lowercased words with
punctuation dropped, skips ones under 6 words (`--min-words`), and reports a pair from different guides when the
words are the same or difflib's ratio over the word lists is at least 0.8 (`--ratio`; about four words in five, in
order). Each match prints `file:line file:line` and both sentences; always exits 0. One line in `tools/README.md`
(Decisions and IDs, beside `dependency_map.py`). 0.1 s on main.

First report on main (50d5b79c): **3** matches.
- same: `AGENTS.md:54` / `worker/CLAUDE.md:109` — the `sync(ops)` sentence (keep prefix, take back with undo, apply). Real duplicate.
- same: `AGENTS.md:55` / `viewport/CLAUDE.md:127` — the Units sentence (Z-up mm, Y-up m, `m2g`/`g2m`). Real duplicate
  (`worker/CLAUDE.md:105` says the short half, "Model space is Z-up mm", too: shows at `--ratio 0.5`).
- 0.96: `worker/CLAUDE.md:3` / `viewport/CLAUDE.md:3` — "The top-level AGENTS.md (CLAUDE.md) has the overview;
  docs/protocol.md the protocol ...". A pointer, not a rule written twice: a false match in spirit, though the two
  disagree on the file name (CLAUDE.md vs AGENTS.md), which may be worth one fix.
I left the guides alone (not in Touches). At `--ratio 0.5` there are 10, the extra 7 are paraphrases (renderer,
draft/wave, `worker/` summary, new-test-file rule); 0.8 keeps the default report to real copies.

Changed from the brief: none. Verified: the prefilter (length and shared-word bounds before difflib) finds the same 15
pairs as brute force at 0.5; my first version bounded with a word set, which undercounts repeated words and missed the
0.96 pair, so it counts words with repeats (Counter). Quick test passed (tools-only lane set, 0 failed).

Result: bcfd86a1; quick test passed; tools/check_guide_overlap.py reports 3 cross-guide sentences on main (2 real copies, 1 pointer), README line
