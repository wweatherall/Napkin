#!/usr/bin/env python3
"""A Codex job's steps, context growth and cost split (H482, promoted by H499). Usage: probes/H482-codex-onboarding/codex_tokens.py JOB [JOB...]
Reads ~/.codex/sessions/*/*/*/rollout-*.jsonl and the repo's .git/napkin-usage.jsonl. Read-only."""
import glob, json, os, re, subprocess, sys, collections

def _usage_path():
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True).stdout.strip()
    return os.path.join(common or ".git", "napkin-usage.jsonl")

USAGE = os.environ.get("NAPKIN_USAGE") or _usage_path()

def usage_rows():
    return [json.loads(l) for l in open(USAGE)]

def rollout_for(session):
    for f in glob.glob(os.path.expanduser("~/.codex/sessions/*/*/*/rollout-*%s.jsonl" % session)):
        return f

def est(text):  # tokens ~ chars/3.6 for code and logs
    return int(len(text) / 3.6)

def out_text(p):
    o = p.get("output")
    if isinstance(o, list):
        return "".join(x.get("text", "") for x in o if isinstance(x, dict))
    return str(o)

def kind_of(src):
    """One label per call. Edits write through python write_text / apply_patch / cat > repo file / sed -i."""
    if re.search(r"apply_patch|write_text\(|sed -i|perl -pi|cat > (?!/tmp)|git (apply|commit|add)", src): return "edit"
    if re.search(r"TEST_|job\.py run|quicktest|featuretest|RUN_ONE_TEST|fulltest|godot|pytest|freecadcmd|tools/gate", src): return "test"
    guide = re.search(r"GET_A_JOB|REMEMBER_WHO|BOARD\.md|AGENTS\.md|CLAUDE\.md|README|job\.py|SUBMIT_JOB|WRITE_IN_|handoff|docs/(testing|protocol)\.md", src)
    code = re.search(r"\.(gd|py|sh|json|tscn)\b", src)
    if guide and not re.search(r"\.(gd|py)\b", re.sub(r"tools/\w+\.py|job\.py|WRITE_IN_\w+\.py|REMEMBER\w+\.py|GET_A_JOB\.py|SUBMIT_JOB\.py", "", src)): return "guides"
    if guide and code: return "mixed"
    if re.search(r"\b(rg|sed|cat|grep|ls|find|head|tail|wc|git (diff|log|show|status))\b", src): return "read"
    return "other"

def analyse(f):
    steps, calls, out_by_call, order = [], {}, {}, []
    for l in open(f):
        r = json.loads(l); p = r["payload"]
        if r["type"] == "token_usage_record":
            u = p["usage"]
            steps.append(dict(inp=u["input_tokens"], cached=u["cached_input_tokens"], out=u["output_tokens"], n_calls=len(order)))
        elif r["type"] == "response_item":
            t = p.get("type")
            if t in ("custom_tool_call", "function_call"):
                src = p.get("input") or p.get("arguments") or ""
                calls[p["call_id"]] = (kind_of(src), src); order.append(p["call_id"])
            elif t in ("custom_tool_call_output", "function_call_output"):
                txt = out_text(p)
                out_by_call[p["call_id"]] = est(txt)  # what the model saw: Codex truncates long output, so not original_token_count
    return steps, calls, out_by_call, order

def report(job):
    sess = [r["session"] for r in usage_rows() if r["job"] == job and r["event"] == "take" and r.get("session")]
    f = rollout_for(sess[-1]) if sess else None
    if not f:
        print(f"{job}: no Codex rollout found (no 'take' with a session in {USAGE}, or no file under ~/.codex/sessions)")
        return None
    steps, calls, outs, order = analyse(f)
    first_edit = next((i for i, c in enumerate(order) if calls[c][0] == "edit"), None)
    # step index whose usage record came before the first edit call was issued
    fe_step = next((i for i, s in enumerate(steps) if first_edit is not None and s["n_calls"] > first_edit), len(steps) - 1)
    tot = sum(s["inp"] for s in steps); pre = sum(s["inp"] for s in steps[:fe_step + 1])
    by = collections.Counter()
    for c in order: by[calls[c][0]] += outs.get(c, 0)
    big = sorted(((outs.get(c, 0), calls[c][0], calls[c][1][:110].replace("\n", " ")) for c in order), reverse=True)[:5]
    # cost split: a token of output added after step s is re-sent at every later step
    N = len(steps); base = steps[0]["inp"]; cost = collections.Counter()
    for c in order:
        j = order.index(c)
        s_idx = next((i for i, st in enumerate(steps) if st["n_calls"] > j), N - 1)  # first step that saw this call issued
        cost[calls[c][0]] += outs.get(c, 0) * (N - 1 - s_idx)
    tot_cost = sum(s["inp"] for s in steps)
    cost["start-up (system+tools+AGENTS+brief)"] = base * N
    cost["model's own text/reasoning/calls"] = tot_cost - sum(cost.values())
    print(f"{job}: {len(steps)} steps, context {steps[0]['inp']} -> {steps[-1]['inp']} (max {max(s['inp'] for s in steps)}),"
          f" input sum {tot/1e6:.2f}M, uncached {sum(s['inp']-s['cached'] for s in steps)/1e6:.2f}M,"
          f" first edit at step {fe_step+1}, share of input before it {100*pre/tot:.0f}%")
    print("   cost share by what was added:", {k: f"{100*v/tot_cost:.0f}%" for k, v in cost.most_common()})
    print("   output tokens added to context by kind:", dict(by))
    for b in big: print("   big:", b)
    return steps

if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    for j in sys.argv[1:]: report(j)
