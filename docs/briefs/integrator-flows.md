# How the integrator works: the flows

Drawn from `docs/integrator.md` and from what the integrator actually did on 2026-12-08 (integrator-maple). Mark up
as on the coder's round: cross out, add, write notes in the margins. A box you'd like gone is the most useful mark.

## 1. Start-up

```mermaid
flowchart TD
  A["William asks the hopper watcher for an integrator,<br/>or the hopper starts one at a pause"] --> B["launch.py opens a Terminal running Claude<br/>(first message: the P74 prompt + the start-up brief)"]
  B --> C["REMEMBER_WHO_YOU_ARE.py --role integrator<br/>already run: ~4,000 words pasted in"]
  C --> D["Claude Code loads by itself:<br/>its system prompt, CLAUDE.md (1,600 words),<br/>MEMORY.md and the memory index"]
  D --> E["Take the lock<br/>HOLD_THE_INTEGRATOR_LOCK.py name --william / --hopper"]
  E --> F["INTEGRATOR_TICK.py: what needs me now"]
  F --> G{"Anything?"}
  G -- "questions, done jobs, stalls" --> H["Section 2: the loop"]
  G -- nothing --> I["WAIT_FOR_THE_HOPPER.py in the background"]
  I --> H
  C -. "read on demand" .-> J["docs/integrator.md (4,700 words)<br/>only the part I need"]
```

## 2. The loop (all evening)

```mermaid
flowchart TD
  W["WAIT_FOR_THE_HOPPER.py (background)<br/>ends at the next pause"] --> T["INTEGRATOR_TICK.py"]
  T --> Q{"What paused it?"}
  Q -- "a coder's scope question" --> S["Section 3: questions"]
  Q -- "a question for William" --> S
  Q -- "a job is done" --> M["Section 4: review and merge"]
  Q -- "a job went stale" --> R["Section 5: stalled job"]
  Q -- "William says something" --> U["Section 6: William's requests"]
  S --> L["WRITE_IN_YOUR_LOG.py one line"]
  M --> L
  R --> L
  U --> L
  L --> W
  Q -- "same pause again, nothing new" --> X["Don't re-arm (it would loop);<br/>wait for William"]
```

## 3. Questions

```mermaid
flowchart TD
  A["Coder runs job.py wait --scope '...'<br/>or job.py wait '...' for William"] --> B{"Who is it for?"}
  B -- "integrator (scope)" --> C["Check the code it names<br/>and whether another open job holds the file"]
  C --> D["ANSWER_A_WORKERS_QUESTION.py H0NN 'yes/no + why'"]
  B -- William --> E["Sent at once to the hopper watcher's window"]
  E --> F{"William answers?"}
  F -- yes --> G["Relayed with --from william"]
  F -- "no, and the hopper stays paused" --> H["Check the decision log for a ruling"]
  H --> I["Best answer --from integrator, marked as my call"]
  I --> J["SHOW_THE_DIGEST.py add: for William to overrule"]
  D --> K{"Did it reach the coder?"}
  K -- "no beat for 30 min" --> L["Section 5"]
```

## 4. Review and merge

```mermaid
flowchart TD
  A["Job done: branch + brief with a Response"] --> B["git log / diff --stat main...branch"]
  B --> C["Read the code diff (not tests first)<br/>and the Response: Result, Changed from the brief"]
  C --> D{"Look right?"}
  D -- "needs a look" --> E["Screenshot, bundle, or the file it changed"]
  E --> D
  D -- no --> F["RETURN_JOB.py H0NN 'notes'"]
  D -- yes --> G["MERGE_JOB.py branch --push --yes"]
  G --> H["Commits William's drawings if changed;<br/>numbers T-new / H-new IDs; archives the brief"]
  H --> I["The gate: parse, dense tests + tests covering<br/>the change, quick viewport lanes (~2 min)"]
  I --> J{"Pass?"}
  J -- no --> K["Fix, then MERGE_JOB.py --continue --regate"]
  J -- yes --> L{"Changed from the brief / For the integrator lines?"}
  L -- yes --> M["Stops, staged: I read each,<br/>then MERGE_JOB.py --continue"]
  L -- no --> N["Commit, push, Work list item Done if 'Completes:'"]
  M --> N
  N --> O["Notes or digest lines for what William should hear"]
```

## 5. A stalled job

```mermaid
flowchart TD
  A["Tick: stale, no beat since hh:mm"] --> B["Look at the worktree:<br/>files changed when? tests running?"]
  B --> C{"Waiting at a prompt?"}
  C -- "still working" --> D["Leave it"]
  C -- yes --> E["TELL_A_RUNNING_WORKER.py: types into its tab"]
  E --> F{"Tab found?"}
  F -- yes --> D
  F -- "no (2026-12-08: window recorded<br/>on the wrong terminal)" --> G["RELAUNCH_A_STALLED_JOB.py:<br/>closes its window, resumes the session"]
  G --> H{"Old process gone?"}
  H -- "no" --> I["Stop it by hand, so two copies<br/>don't share a worktree"]
  H -- yes --> J["Digest line (the relaunch adds it)"]
  I --> J
```

## 6. William's requests: from words to jobs

```mermaid
flowchart TD
  A["William asks for something, or leaves feedback bundles"] --> B{"What kind?"}
  B -- "a decision" --> C["RECORD_A_DECISION.py or ADD_A_NOTE_TO_A_DECISION.py<br/>commit + push"]
  B -- "a fix or feature" --> D["Read just enough code to write an exact brief:<br/>Today, Reading path, Request, Touches, Checks"]
  B -- "feedback bundles" --> E["Praise to the coder's log;<br/>urgent ones get their own job;<br/>the rest go in one digest job"]
  E --> D
  D --> F["PICK_UP_A_TO_DO.py T0NN if it's a Work list item"]
  F --> G["docs/handoff/H-new-N-slug.md"]
  G --> H["NUMBER_A_NEW_ID.py, REBUILD_THE_JOB_BOARD.py<br/>(it prints Touches it thinks are missing)"]
  H --> I["CHECK_JOBS_DONT_OVERLAP.py"]
  I --> J["Commit + push: the hopper launches a coder<br/>by size and quota (hopper_settings.toml)"]
  J --> K["Section 2"]
```

## 7. Ending a session

```mermaid
flowchart TD
  A["Queue empty, or William says stop"] --> B["Log line: 'Open for the next integrator: ...'"]
  B --> C["Digest for William (SHOW_THE_DIGEST.py)"]
  C --> D["Journal line (personal, optional)"]
  D --> E["Leave the lock: the next integrator<br/>takes it over with --hopper / --william"]
```

## What each step reads

| Step | What I read | About how much |
|---|---|---|
| Start | the hopper's P74 prompt + start-up brief | 4,100 words |
| Start | Claude Code's own system prompt and tool descriptions (not ours to edit) | large, fixed |
| Start | CLAUDE.md (Napkin), MEMORY.md | 1,700 words |
| On demand | docs/integrator.md, the part I need | up to 4,700 words |
| Each tick | INTEGRATOR_TICK.py | 50-150 words |
| Each review | the diff and the Response | 1,000-5,000 words |
| Each brief | the code it names, the to-do, a bundle | 1,000-3,000 words |
| Working in a folder | worker/CLAUDE.md, viewport/CLAUDE.md, viewport/tools/CLAUDE.md, loaded by themselves | 3,550 / 3,000 / 2,800 words |
