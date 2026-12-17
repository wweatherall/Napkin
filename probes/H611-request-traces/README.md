# H611 request traces: what document.gd sends and accepts, main against the branch (findings: H611's Result)

`trace.gd` drives `viewport/document.gd` with a stand-in link through the cases that can go wrong. It prints each
request sent (cmd, seq, model, op IDs, flags) and the accepted state after every step: seq, in flight, busy, ops,
confirmed IDs, last answer, revisions, closing, the outside save. The cases are rapid edits, made-up, stale and
duplicate replies, a failed sync, undo and redo while pending, model switches and late opens, reconnects (sync,
reload, keep_mine), outside saves (wait, land, reload, newer save, failed reload, keep mine, unrecoverable), close
waiting for disk with a failed save and a retry, a drawing asked for while a sync is out, and a switch while a reload is out.
It uses only what main and the branch both offer, so the two printouts compare line by line.

Rerun: `probes/H611-request-traces/compare.sh [base]` (default `main`): it extracts the base's `viewport/` with
`git archive` and diffs the two outputs. `main-8b6fba7b.txt` is main's output when H611 was done.

H611 result: every case is the same except `switch_during_reload`. On main, a reload still out when you switch
models kept the sync's place for the new model, so its edits never went (in_flight stayed true until a reconnect).
On the branch, `requests.forget()` drops the old reload and the new model's sync goes.
