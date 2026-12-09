### H391 — Transcribe William's handwritten markup of the coder's round (T176)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium, gemini

Item: T176
Kind: transcription (docs)
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: William printed `docs/briefs/coder-round-full.md` (the H215 coder's whole round, everything a coder read)
and marked it up by hand: `docs/briefs/coder-round-full-markup-2026-12-08.pdf`, 113 pages, black pen: crossings-out,
ticks, arrows and notes in the margins (page 2: "we need to get this out of CLAUDE.md", "only stuff specific to
Claude", "hopper should manage this", "should fire when they get job", "session name is good, get it from hopper",
"still valid but make it shorter"). The markup convention is in `docs/briefs/README.md` (`~~cut~~`, `==add==`,
`{comment}`). For: gemini because it reads page images well and has the quota; any agent that reads images may take it.

Touches: docs/briefs/coder-round-full-markup.md (new), docs/briefs/README.md

Request:
1. Render each page to an image (PDFKit from `osascript -l JavaScript`: `PDFDocument`, `pageAtIndex(i).thumbnailOfSizeForBox`,
   then `NSBitmapImageRep` to PNG, into your `scratch/`; poppler isn't installed) and read every page. Pages with no
   marks: skip them in the output, but list their numbers in one line so it's clear they were read.
2. Write `docs/briefs/coder-round-full-markup.md`: for each marked page, under `## p<N> — <section heading on that
   page>`, each mark as the convention has it, quoting the text it marks: `~~<crossed-out text>~~`, `{<his note>}`
   with what it points at, a tick as `{✓ keep: <text>}`. Copy his words exactly, spelling included; where a word can't
   be read, write `[?]` rather than guess, because his words become decisions (G11).
3. End the file with `## Themes`: his marks grouped by what they ask for (e.g. "the hopper should do this, not the
   coder"; "move out of CLAUDE.md"; "shorter"), each with the page numbers. Don't propose wording or change any brief,
   guide or tool: what to do with them is decided with William next (T176).
4. Add the two files to the Files list in `docs/briefs/README.md`.

Checks: none (G15). Result line: pages read, pages with marks, marks transcribed, words you couldn't read.

Response (Gemini, 2026-12-08):
Rendered all 113 pages of `docs/briefs/coder-round-full-markup-2026-12-08.pdf` to PNGs in `scratch/pages/` via PDFKit (`osascript -l JavaScript`) and read every page.
- Wrote `docs/briefs/coder-round-full-markup.md` with every mark on all 18 marked pages (`p1`–`p7`, `p9`–`p13`, `p36`, `p46`, `p51`, `p59`, `p75`, `p81`), one line listing all 95 unmarked pages, and `## Themes` grouping William's marks.
- Added `coder-round-full-markup-2026-12-08.pdf` and `coder-round-full-markup.md` to the Files list in `docs/briefs/README.md`.
- Checks: none (G15, docs-only transcription).

Result: 113 pages read, 18 pages with marks, 58 marks transcribed, 0 words couldn't read.
