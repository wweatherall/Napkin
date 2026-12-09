# William's markup of the coder's round, as GPT read it (2026-12-08)

William fed `coder-round-full-markup-2026-12-08.pdf` (his handwritten markup of `coder-round-full.md`) to GPT, which
found annotations on 18 of 113 pages and grouped them. Pasted by William, 2026-12-08, unedited below. GPT expanded
shorthand into instructions: check wording against H391's page-by-page transcript before acting on it (G11).

---

Comitatus and Napkin — Worker Workflow Review

Objective: review the following requested changes and questions against the current repositories. These originate
from William's annotated review of the Gemini coder transcript for H215. The general direction is to reduce token
overhead, automate administrative work, simplify documentation and increase coder autonomy. Determine which changes
have already been implemented before creating new jobs.

## 1. Hopper responsibilities

- HOP-01 — Job acquisition (pp. 1–3, 11): the hopper should select and assign jobs. Coders should no longer need to
  check the board or claim their own jobs. Remove redundant instructions concerning job acquisition from coder
  documentation.
- HOP-02 — Session identity (pp. 1–2): retain descriptive session names; have the hopper generate and supply them;
  remove the need for coders to manage session identification.
- HOP-03 — Git and sandbox administration (p. 2): the hopper should manage the administrative operations currently
  requiring special sandbox handling; minimize the instructions coders need concerning these operations.
- HOP-04 — Handoffs and notifications (pp. 2–3): transfer responsibility for notifying the integrator and William to
  the hopper; remove obsolete manual notification instructions.
- HOP-05 — Startup initialization (p. 2): REMEMBER_WHO_YOU_ARE.py should fire when the coder receives a job; coders
  should not have to invoke it themselves.
- HOP-06 — Personal time (p. 11): the hopper should automatically administer the personal-time allowance (P71).

## 2. Documentation and startup context

- DOC-01 — Separate shared and agent-specific documentation (pp. 1–2): move general project documentation out of
  CLAUDE.md; only Claude-specific information should remain in CLAUDE.md; apply the equivalent principle to AGENTS.md
  and GEMINI.md; remove unnecessary cross-references and duplicated instructions.
- DOC-02 — Simplify question instructions (pp. 2–3): retain the mechanism for asking the integrator about scope; make
  its instructions shorter; remove the old instructions for waiting on William for behaviour decisions.
- DOC-03 — Recent commits (p. 5): include timestamps; reverse chronological order.
- DOC-04 — Startup information placement (p. 5): consider relocating the board and related status information within
  or outside the startup brief.
- DOC-05 — Log ordering and length (p. 6): reverse chronological order; consider five entries instead of ten.
- DOC-06 — Relevant habits and tools (pp. 9–11): determine which habits and tools are actually relevant to coders;
  avoid loading administrative tool descriptions the coder does not need; retain access without describing every tool
  at startup.
- DOC-07 — Role description (p. 3): use the role name "coder"; remove the description that defines the coder
  primarily as receiving work from the integrator; include journal jobs from the hopper in the coder's
  responsibilities; preserve coding solutions, writing tests and improving habits.

## 3. Coder autonomy and scope

- AUT-01 — Behavioural decisions (p. 3): remove the blanket requirement that all behavioural choices must be referred
  to William; remove the requirement to individually record every answer concerning names, keys, defaults and
  wording; reconcile existing policies that enforce these requirements.
- AUT-02 — Small fixes (p. 1): remove the blanket prohibition on small fixes by Gemini coders; retain or investigate
  the usefulness of reporting unrelated discoveries as follow-ups.
- AUT-03 — Mechanical changes outside scope (p. 3): preserve P73; mechanical consequences of the requested work need
  no additional permission; other scope expansions still go to the integrator.
- AUT-04 — Worktree isolation (p. 2): retain: coders work in their assigned worktrees; coders do not merge into or push
  main; the integrator retains responsibility for integration.

## 4. Principles requiring revision

- PRI-01 — Principle hierarchy (P70) (p. 4): higher-ranked principles prevail when principles conflict; project
  principles answer to Comitatus principles; make this apparent in both principle lists.
- PRI-02 — Rejected actions (G10) (p. 4): add that a rejected action visually shows itself being undone; keep that it
  says why and leaves nothing behind.
- PRI-03 — Colour language (G07) (p. 4): express more generally as "Colours have a visual language"; reconsider
  whether the enumeration of colours belongs in the principle itself.
- PRI-04 — Testing and decisions (G11) (p. 4): rework "Nothing rests on memory: every decision is logged, every
  behaviour has a named test, and every prediction of FreeCAD's answer is checked against FreeCAD." No replacement
  wording specified.
- PRI-05 — Division of work (G12) (p. 5): reconsider "work splits by files". Annotation: "Jobs should work on the same
  part of the file." Clarify the intended granularity before changing overlap detection. (GPT: ambiguous; preserved.)
- PRI-06 — Geometric references (G08) (p. 5): rewrite "Refer to geometry, never to FreeCAD's internal numbers" more
  clearly, keeping its intent.

## 5. Testing organization

- TEST-01 — Separate tests from implementation (p. 36): tests in a separate folder; examine the implications for
  discovery, execution and documentation.
- TEST-02 — Shared test files (p. 13): shared tests should not unnecessarily constrain the division of work; coders can
  create new tests; a change to an existing shared test can be proposed by the coder and managed by the integrator.
- TEST-03 — Keep coder-facing testing tools (p. 11), marked positively: TEST_YOUR_CODE_FAST.sh,
  TEST_YOUR_CODE_THOROUGHLY.sh, TEST_WITHOUT_THE_APP.sh, RUN_ONE_TEST.sh.

## 6. Agent identity and personal development

- PER-01 — Automatic identity (p. 10): WRITE_IN_YOUR_LOG.py and WRITE_IN_YOUR_JOURNAL.py should know which agent is
  calling; no explicit agent names in routine commands.
- PER-02 — Personality and task preferences (p. 7): the integrator extracts personality from agents' journals and
  what tasks each enjoys most; explore using it in job allocation.
- PER-03 — Forward-looking journals (p. 11): also encourage writing about what they're looking forward to.

## 7. Questions requiring investigation

- Q01 — Follow-ups (p. 1): do coders actually have and use the follow-up mechanism in their instructions?
- Q02 — Startup metadata (p. 12): why is the coder given the current time and model-selection changes? Needed?
- Q03 — Duplicate timestamps (p. 12): why do command results contain duplicate creation and completion timestamps?
- Q04 — Repeated Gemini system messages (pp. 46, 51, 58): why does Gemini repeatedly get the same ~91-word efficiency
  reminder? What generates it, how often, is it configurable, does it cost context or quota, can it be reduced?
  Distinguish overhead Comitatus controls from overhead Gemini's app imposes.
- Q05 — Handoff documents (p. 77): do we still need them in their current form, or could the information live in the
  job brief or job record? Does the arrangement cause rereading, duplication or admin work?
- Q06 — Gemini server restart (p. 81): about four minutes passed before a server restart stopped background tasks and
  subagents. What happened, was it isolated, what happens to ongoing work, does the hopper recover reliably?
- Q07 — Coder-relevant habits (p. 9): which habits need presenting to coders; which are automatic, integrator-only or
  irrelevant?
- Q08 — Automatically loaded documentation (p. 1): does Gemini actually load GEMINI.md and AGENTS.md automatically?

## 8. Requested response from the integrator

For each item: current status; conflicting policies, principles or docs; files and tools affected; the simplest
satisfactory change; related changes grouped into coherent jobs; answers to the questions from repository and
transcript evidence; decisions that still need William. Prefer eliminating unnecessary processes over automating
them, and automating necessary processes over repeatedly instructing coders to perform them.

Overarching direction:

| Current approach | Desired direction |
|---|---|
| Coders administer their work | Hopper administers work |
| Comprehensive startup briefs | Role-relevant context |
| Rules enforced through instructions | Rules enforced structurally |
| Integrator assigns work primarily by capability | Integrator also considers agent preferences |
