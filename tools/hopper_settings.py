#!/usr/bin/env python3
"""The hopper's settings (P78): read tools/hopper_settings.toml, checked value by value against the built-in defaults.

  python3 tools/hopper_settings.py      print the settings in use, and any problem with the file

A missing file, a TOML mistake or a bad value never stops the hopper: each problem is reported once and that value
falls back to its default below (the file's own values are William's to tune). HOPPER_SETTINGS names another file;
set it to "" to use only the defaults (the tests do, so William's edits can't change their answers)."""
import copy
import os
import sys

try:
    import tomllib
except ImportError:          # Python before 3.11: defaults only
    tomllib = None

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "hopper_settings.toml")
AGENTS = ("gemini", "codex", "claude")
SIZES = ("large", "medium", "small")          # a brief's For: line (P89), optionally with a brand (P95); job.py parse_for
OLD_ROUTES = {"either": "medium", "codex": "large"}   # the route names before P89, still read
FLOORS = ("quota_floor_5h", "quota_floor_weekly")
DEFAULTS = {
    "quota_floor_5h": {"gemini": 0.15, "codex": 0.15, "claude": 0.25},
    "quota_floor_weekly": {"gemini": 0.05, "codex": 0.15, "claude": 0.25},
    "quota": {"gemini_fresh_minutes": 30},
    "integrator": {"integrator_quiet_minutes": 20},
    "metrics": {"review_every": 10, "finding_margin": 0.20,
                "william_minutes_per_bug": 15, "william_dollars_per_hour": 50, "plan_dollars_per_month": 200},
    "routes": {"bug": [("codex", "gpt-6.3-astra:high"), ("gemini", "gemini-4-neon-high"), ("claude", "opus:high")],
               "large": [("codex", None), ("claude", "opus")],
               "medium": [("gemini", None), ("codex", None), ("claude", "sonnet")],
               "small": [("gemini", None), ("claude", "sonnet")]},
    "random_routing": {
        "share": 0.10,
        "pool": [("claude", "haiku"), ("claude", "sonnet"), ("claude", "opus"),
                 ("gemini", "gemini-4-hydrogen-medium"), ("gemini", "gemini-4-neon-medium"),
                 ("codex", "gpt-6.1-terra"), ("codex", "gpt-6-luna"), ("codex", "gpt-6.2-sol")],
    },
    "models": {"gemini": "gemini-4-hydrogen-medium", "codex": "gpt-6.2-sol", "claude": "sonnet", "integrator": "opus",
               "watcher": "gpt-6-luna", "watcher_effort": "low"},
}
EFFORTS = ("low", "medium", "high", "xhigh", "max")
_reported = set()


def _route(items):
    """["gemini", "claude:opus:high"] -> [("gemini", None), ("claude", "opus:high")]; ValueError on anything else.
    A third part is the thinking level, read by tools/launch.py (Claude and Codex; a Gemini model names its own)."""
    if not isinstance(items, list) or not items:
        raise ValueError("should be a list like [\"gemini\", \"claude:sonnet\"]")
    out = []
    for item in items:
        if not isinstance(item, str):
            raise ValueError(f"{item!r} should be in double quotes")
        agent, _, model = item.partition(":")
        if agent not in AGENTS:
            raise ValueError(f"{agent!r} isn't an agent (use {', '.join(AGENTS)})")
        effort = model.partition(":")[2]
        if effort and effort not in EFFORTS:
            raise ValueError(f"{effort!r} isn't a thinking level (use {', '.join(EFFORTS)})")
        out.append((agent, model or None))
    return out



def read(path=None):
    """(settings, [problems]): the file's values where valid, the defaults everywhere else."""
    path = os.environ.get("HOPPER_SETTINGS", PATH) if path is None else path
    s = copy.deepcopy(DEFAULTS)
    if not path:
        return s, []
    if tomllib is None:
        return s, ["this Python has no tomllib: using the built-in settings"]
    try:
        with open(path, "rb") as f:
            raw = tomllib.load(f)
    except FileNotFoundError:
        return s, [f"{os.path.basename(path)} is missing: using the built-in settings"]
    except tomllib.TOMLDecodeError as e:
        return s, [f"{os.path.basename(path)} isn't valid TOML ({e}): using the built-in settings"]
    problems = []
    for section in FLOORS:
        for name, value in raw.get(section, {}).items():
            if name not in AGENTS:
                problems.append(f"[{section}] {name}: not an agent (use {', '.join(AGENTS)})")
            elif isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
                problems.append(f"[{section}] {name} = {value!r}: should be a bare number from 0 to 1, like 0.10")
            else:
                s[section][name] = float(value)
    minutes = raw.get("quota", {}).get("gemini_fresh_minutes", s["quota"]["gemini_fresh_minutes"])
    if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or minutes <= 0:
        problems.append(f"[quota] gemini_fresh_minutes = {minutes!r}: should be a bare number of minutes, like 30")
    else:
        s["quota"]["gemini_fresh_minutes"] = minutes
    integrator = raw.get("integrator", {})
    if not isinstance(integrator, dict):
        problems.append("[integrator]: should be a table")
        integrator = {}
    quiet = integrator.get("integrator_quiet_minutes", s["integrator"]["integrator_quiet_minutes"])
    if type(quiet) not in (int, float) or not 0 < quiet < float("inf"):
        problems.append(f"[integrator] integrator_quiet_minutes = {quiet!r}: should be a positive number of minutes, like 20")
    else:
        s["integrator"]["integrator_quiet_minutes"] = quiet
    metrics = raw.get("metrics", {})
    if not isinstance(metrics, dict):
        problems.append("[metrics]: should be a table")
        metrics = {}
    every = metrics.get("review_every", s["metrics"]["review_every"])
    if type(every) is not int or every < 1:
        problems.append(f"[metrics] review_every = {every!r}: should be a positive whole number, like 10")
    else:
        s["metrics"]["review_every"] = every
    margin = metrics.get("finding_margin", s["metrics"]["finding_margin"])
    if type(margin) not in (int, float) or not 0 < margin <= 1:
        problems.append(f"[metrics] finding_margin = {margin!r}: should be a fraction above 0 and at most 1, like 0.20")
    else:
        s["metrics"]["finding_margin"] = margin
    for key, allow_zero, label in (
        ("william_minutes_per_bug", True, "a non-negative number of minutes, like 15"),
        ("william_dollars_per_hour", True, "a non-negative dollar amount, like 50"),
        ("plan_dollars_per_month", False, "a positive dollar amount, like 200"),
    ):
        val = metrics.get(key, s["metrics"][key])
        lo = 0 <= val if allow_zero else 0 < val
        if type(val) not in (int, float) or not (lo and val < float("inf")):
            problems.append(f"[metrics] {key} = {val!r}: should be {label}")
        else:
            s["metrics"][key] = val
    for name, items in raw.get("routes", {}).items():
        if name in OLD_ROUTES:
            problems.append(f"[routes] {name}: now called {OLD_ROUTES[name]} (P89); read as that")
            name = OLD_ROUTES[name]
        elif name not in SIZES and name != "bug":
            problems.append(f"[routes] {name}: not a size (use {', '.join(SIZES)}; a brand goes on the brief's For: line, P95)")
            continue
        try:
            s["routes"][name] = _route(items)
        except ValueError as e:
            problems.append(f"[routes] {name}: {e}")
    rr = raw.get("random_routing", {})
    if not isinstance(rr, dict):
        problems.append("[random_routing]: should be a table")
        rr = {}
    share = rr.get("share", s["random_routing"]["share"])
    if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 <= share <= 1:
        problems.append(f"[random_routing] share = {share!r}: should be a bare number from 0 to 1, like 0.10")
    else:
        s["random_routing"]["share"] = float(share)
    if "pool" in rr:
        try:
            s["random_routing"]["pool"] = _route(rr["pool"])
        except ValueError as e:
            problems.append(f"[random_routing] pool: {e}")
    for key in rr:
        if key not in ("share", "pool"):
            problems.append(f"[random_routing] {key}: not a setting (use share, pool)")
    for name, model in raw.get("models", {}).items():
        if name not in DEFAULTS["models"]:
            problems.append(f"[models] {name}: not an agent")
        elif name == "watcher_effort" and model not in EFFORTS:
            problems.append(f"[models] {name} = {model!r}: should be one of {', '.join(EFFORTS)}, in double quotes")
        elif not isinstance(model, str) or not model:
            problems.append(f"[models] {name} = {model!r}: should be a model name in double quotes")
        else:
            s["models"][name] = model
    for section in raw:
        if section not in DEFAULTS:
            problems.append(f"[{section}]: not a section the hopper reads ({', '.join(DEFAULTS)})")
    return s, problems


def load(out=None):
    """The settings in use; each new problem is printed once (to out, default stderr) so the hopper's window shows it."""
    s, problems = read()
    for p in problems:
        if p not in _reported:
            _reported.add(p)
            print(f"hopper settings: {p}", file=out or sys.stderr, flush=True)
    return s


def main():
    s, problems = read()
    for p in problems:
        print("problem: " + p)
    print("quota floors (5-hour / weekly): " + ", ".join(
        f"{a} {s['quota_floor_5h'][a]:.0%} / {s['quota_floor_weekly'][a]:.0%}" for a in AGENTS))
    print(f"a Gemini reading counts for {s['quota']['gemini_fresh_minutes']} min")
    print(f"a hopper-started integrator leaves the lock to a holder active in the last "
          f"{s['integrator']['integrator_quiet_minutes']} min")
    print(f"job metrics review every {s['metrics']['review_every']} merges, "
          f"scorecard findings at {s['metrics']['finding_margin']:.0%} relative worsening, "
          f"William {s['metrics']['william_minutes_per_bug']} min/bug @ ${s['metrics']['william_dollars_per_hour']}/hr, "
          f"plan ${s['metrics']['plan_dollars_per_month']}/mo")
    for name, route in s["routes"].items():
        label = "Kind: bug/fix/investigation" if name == "bug" else f"For: {name}"
        print(f"{label}: " + " then ".join(a + (f" ({m})" if m else f" ({s['models'][a]})") for a, m in route))
    rr = s["random_routing"]
    print(f"random routing: {rr['share']:.0%} across " +
          ", ".join(a + (f":{m}" if m else f":{s['models'][a]}") for a, m in rr["pool"]))
    print("models: " + ", ".join(f"{a} {m}" for a, m in s["models"].items()))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
