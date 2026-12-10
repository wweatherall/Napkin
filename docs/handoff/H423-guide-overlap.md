### H423 — A check for the same idea written in two guides (one spot per idea)

Author: comitatus-03 (integrator) | Date: 2026-12-10 | Status: open | For: small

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
