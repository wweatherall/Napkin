import json, os, sys, time
sys.path.insert(0, "tools")
import job
S = os.path.abspath("scratch/h460-state.json")
json.dump({"jobs": {"H900": {"state": "in progress", "agent": "codex", "session": "codex-x", "branch": "codex/h900-x",
                             "taken": time.time(), "beat": time.time()}}, "launched": {"H902": {"agent": "claude", "at": time.time()}}},
          open(S, "w"))
J = lambda i, t: {"id": i, "kind": "ready", "for": "small", "brand": None, "item": i, "name": f"{i}.md", "slug": "x",
                  "touches": {t: None}, "waits": "", "builds_on": ()}
jobs = [J("H900", "a.py"), J("H901", "b.py"), J("H902", "c.py"), J("H903", "b.py")]
order = ["H900", "H901", "H902", "H903"]
job.state_path = lambda cwd=None: S
job.main_root = lambda cwd=None: os.getcwd()
job.main_view = lambda root: (jobs, order)
job.branch_claims = lambda root: {}
job._authorized_controller = lambda root, session, action, out=print, finder=None: session == "opus-int" or (out("refused: not the lock holder"), False)[1]
pr = lambda *a: print("   ", *a)
print("take H901 by hand:"); assert job.take_by_hand(".", "h901", "opus-int", out=pr)
st = json.load(open(S))
print("hopper candidate:")
for agent in job.AGENTS:
    j, why = job.takeable(".", st, agent, jobs, order, {})
    pr(agent, "->", j and j["id"], why)
    assert not j or j["id"] not in ("H901",)
c, a, m = job._next_hopper_candidate(".", st, jobs, order, {}, "all at once")
pr("hopper picks", c and c["id"], a); assert c is None or c["id"] != "H901"
print("table row:"); pr([r for r in job.table(".", st, jobs, order, time.time()).splitlines() if "H901" in r][0])
print("take a coder's job:"); assert not job.take_by_hand(".", "H900", "opus-int", out=pr)
print("take a launched job:"); assert not job.take_by_hand(".", "H902", "opus-int", out=pr)
print("not the lock holder:"); assert not job.take_by_hand(".", "H903", "someone", out=pr)
print("status:"); job.status(".", out=pr)
print("archive H901's brief, then a hopper pass:")
jobs.pop(1); order.remove("H901")
with job.locked(S) as st2:
    job.hopper_wake_conditions(".", st2, jobs, order, time.time(), claims={}, mutate=True)
pr(json.load(open(S))["jobs"]["H901"]["state"])
assert json.load(open(S))["jobs"]["H901"]["state"] == "merged"
print("job.py merged ends one too:")
jobs.insert(1, J("H901", "b.py")); 
with job.locked(S) as st3: del st3["jobs"]["H901"]
assert job.take_by_hand(".", "H901", "opus-int", out=pr)
job.merged_job(".", "H901", out=pr); assert json.load(open(S))["jobs"]["H901"]["state"] == "merged"
print("ALL OK")
