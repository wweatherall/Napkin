"""T48 scenario test: one session, one busy fixture model, many operations against it.

  freecadcmd worker/test_scenario.py  (TESTDIR can override the fresh scratch folder)

The fixture (tests/scenario_fixture.json: a carcass with a mirror group, pin-hole array, through-hole, linked
shelf, paint) is built once. Each step syncs fixture + its ops, checks its own answer by name, then syncs back to
the fixture (FreeCAD undo, A23) and checks the model is exactly the fixture again, so one failing step can't spoil
the next. A cumulative story at the end chains several steps and must equal a fresh build and survive a reopen.
Exceptions are caught per step (freecadcmd reruns a script that raises)."""
from collections import deque
from contextlib import contextmanager
from difflib import SequenceMatcher
import json
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import traceback
from typing import NamedTuple

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import FreeCAD as App
from common import exact_box
from export import PALETTE
from materials import SPECIES
from op_contracts import result_checks
from plane_fit import _frame_to_world, _underlying_plane_fit, snapshot, source_frame
from session import Session, canon

MATERIALS = SPECIES.keys() | PALETTE.keys()

class BoardFacts(NamedTuple):
    shape: object
    volume: float
    material: str | None
    grain_length: float


def shown_in_freecad(obj, dfn):
    """What FreeCAD's window would show of this board (T28, T29): the board itself, and its current solid alone
    among its steps (FreeCAD's undo doesn't take back Visibility, so the worker sets it after each sync)."""
    steps = [o.Name for o in getattr(dfn, "Group", []) if o.isDerivedFrom("Part::Feature") and o.Visibility]
    tip = getattr(dfn, "Tip", None)
    return (bool(obj.Visibility), steps == ([tip.Name] if tip is not None else steps))

def snap(sess, *, facts=None, result_op=None):
    """Every board: volume, world box, material, grain (in its own frame); and every group's members."""
    m = sess.model
    out = {}
    kind = result_op["type"] if result_op is not None else None
    translating = kind in ("move", "rotate") and not (result_op.get("copy") or result_op.get("cut"))
    result = {"shapes": {}, "links": set(), "pulled_from": {}, "fit_anchors": {}, "fit_axis": None, "framed": set(),
              "rows": {}, "mirrors": {}}
    for bid, obj in m.bodies().items():
        sh = m.world_shape(obj)
        # FreeCAD's own box is loose round a curved face, and by how much depends on how the shape was made: a reopened
        # model's could differ with the same solid (night run, 2026-12-26).
        bb = exact_box(sh) if any(type(f.Surface).__name__ == "BSplineSurface" for f in sh.Faces) else sh.BoundBox
        dfn = m.definition(obj)
        g = m.grain_local(dfn)
        volume = 0.0 if sh.isNull() else sh.Volume
        material = getattr(dfn, "SSMaterial", None)
        if facts is not None:
            facts[bid] = BoardFacts(sh, volume, material, g.Length)
        if result_op is not None:
            result["shapes"][bid] = sh
            if translating:
                rows = m.arrays_of(obj)
                if rows:
                    result["rows"][bid] = {row.SSSource for row in rows} | {
                        member.BodyId for row in rows for member in m.row_members(row)}
                if m.is_mirror(obj):
                    result["mirrors"][bid] = (getattr(m.mirror_source(obj), "BodyId", ""), App.Vector(obj.Normal))
                tip = _underlying_plane_fit(getattr(dfn, "Tip", None))
                corners = getattr(tip, "SSFitCorners", ())
                if len(corners) == 8 and getattr(tip, "SSTargetId", ""):
                    _, frame = m.edit_frame(obj)
                    result["fit_anchors"][bid] = _frame_to_world(frame, corners[0], App.Vector())[0]
            if kind == "make_unique" and m.is_instance(obj):
                result["links"].add(bid)
                result["pulled_from"][bid] = getattr(obj, "SSPulledFrom", "")
            if kind in ("fit", "new_board") and bid == result_op["body"]:
                tip = _underlying_plane_fit(getattr(dfn, "Tip", None))
                stock = source_frame(obj, tip)
                if stock is not None:
                    result["fit_axis"] = stock[2][result_op.get("axis", 2)]
        # vol is rounded to 0.01 mm^3, box and grain to 0.001: compare expected values at the same rounding (H447).
        out[bid] = {"vol": round(volume, 2),
                    "box": tuple(round(v, 3) for v in (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)),
                    "mat": material or "", "grain": tuple(round(abs(v), 3) for v in (g.x, g.y, g.z)),
                    "hidden": bool(getattr(obj, "SSHidden", False)), "shown": shown_in_freecad(obj, dfn)}
    if translating:     # H699: a board trimmed by a cutter read in its own frame: its cut stays with the cutter
        from plane_fit import _trim_output
        live = m.bodies()
        for link in m.doc.findObjects(Type="App::Link"):
            if getattr(link, "SSTrimCutter", False):
                for cut in link.InList:
                    out_board = _trim_output(cut, live, link.LinkedObject)
                    if out_board is not None:
                        result["framed"].add(out_board.BodyId)
        from trim import trim_links, trimmed_ids
        for link in trim_links(m.doc):                      # H784: so does a cut made as a step, or on top of a copy
            result["framed"].update(trimmed_ids(link))
        if result_op.get("detach"):     # and one leaving a row that was trimmed whole: its own trim is made where it lands
            for cut in m.doc.findObjects(Type="Part::Cut"):
                scope = getattr(cut, "SSOutsideScope", None)
                if scope is not None:
                    result["framed"].update(b for b, o in live.items() if m.outside_scope(o) == scope)
    groups = {k: sorted(o.BodyId for o in m.assembly_leaf_members(g)) for k, g in m.assemblies().items()}
    state = {"boards": out, "groups": groups}
    if result_op is not None:
        state.update(result)
    return state

def face(body, normal, point):
    return {"body": body, "normal": list(normal), "point": list(point)}

def on_rect(rid, body, normal, point, size):
    return {"id": rid, "type": "rect", "plane": {"on": face(body, normal, point)}, "size": size}

def diff(a, b):
    """Boards whose snapshot differs: {id: (before, after)}."""
    ids = set(a["boards"]) | set(b["boards"])
    return {i: (a["boards"].get(i), b["boards"].get(i)) for i in ids if a["boards"].get(i) != b["boards"].get(i)}

def ok(st, n):
    """The last n ops were accepted."""
    tail = st[-n:]
    return ("accepted", all(e["status"] == "ok" for e in tail), [(e["id"], e["status"], e.get("message")) for e in tail])

def only(before, after, ids):
    """Every board not in ids is untouched."""
    others = {k: v for k, v in diff(before, after).items() if k not in ids}
    return ("nothing else changed", not others, others)


def follows(boards, source, copies, by, label):
    """H707: each copy's box is the source's box moved by `by` (x, y, z), both corners. Returns one check."""
    src = boards.get(source, {}).get("box")
    shift = tuple(by) * 2
    misses = [c for c in copies if src is None or boards.get(c, {}).get("box") != tuple(s + d for s, d in zip(src, shift))]
    return (label, src is not None and not misses, {"source": src, "misses": {c: boards.get(c, {}).get("box") for c in misses}})


def object_field(obj, name):
    value = obj.get(name)
    return value if isinstance(value, dict) else {}


def named_boards(before_ops, after_ops):
    """Read board IDs from added, removed or amended ops, including their profile references."""
    before_keys = [canon(op) for op in before_ops]
    after_keys = [canon(op) for op in after_ops]
    ids = set()
    for tag, i, j, k, end in SequenceMatcher(None, before_keys, after_keys, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for changed, ops in ((before_ops[i:j], before_ops), (after_ops[k:end], after_ops)):
            by_id = {op.get("id"): op for op in ops}
            for op in changed:
                for field in ("targets", "new_ids"):
                    values = op.get(field)
                    if isinstance(values, (list, tuple)):
                        ids.update(value for value in values if isinstance(value, str))
                        ids.update(value["body"] for value in values
                                   if isinstance(value, dict) and isinstance(value.get("body"), str))
                for sec in op.get("sections", ()) if isinstance(op.get("sections"), (list, tuple)) else ():
                    if isinstance(sec, dict):
                        sface = object_field(sec, "face")
                        if isinstance(sface.get("body"), str) and sface["body"]:
                            ids.add(sface["body"])
                target = object_field(op, "target")
                rect = target.get("rect")
                profile = by_id.get(rect, {}) if isinstance(rect, str) else {}
                for ref in (op, object_field(op, "cut"), object_field(target, "face"), object_field(op, "face"),
                            object_field(object_field(op, "plane"), "on"),
                            object_field(object_field(profile, "plane"), "on")):
                    body = ref.get("body")
                    if isinstance(body, str) and body:
                        ids.add(body)
                oid = op.get("id")
                for sweep_op in ops:
                    if sweep_op.get("type") != "sweep":
                        continue
                    sw_prof = object_field(sweep_op, "profile")
                    sw_rect = sw_prof.get("rect")
                    sw_path = sweep_op.get("path", ()) if isinstance(sweep_op.get("path"), (list, tuple)) else ()
                    if sweep_op is op or (isinstance(oid, str) and (oid == sw_rect or oid in sw_path)):
                        if isinstance(sweep_op.get("body"), str) and sweep_op["body"]:
                            ids.add(sweep_op["body"])
                        sw_r = by_id.get(sw_rect, {}) if isinstance(sw_rect, str) else {}
                        sw_on = object_field(object_field(sw_r, "plane"), "on").get("body")
                        if isinstance(sw_on, str) and sw_on:
                            ids.add(sw_on)
    return ids


class SolidValidity:
    def __init__(self, deep):
        self.deep = deep
        self.checked = {}
        self.breps = set()

    def check(self, bid, shape):
        try:
            # World shapes of App::Part boards and links may wrap the solid in compounds.
            while not shape.isNull() and shape.ShapeType == "Compound":
                children = shape.childShapes()
                if len(children) != 1:
                    return False, f"compound has {len(children)} children"
                shape = children[0]
            if shape.isNull() or shape.ShapeType != "Solid":
                return False, "expected one solid"
            # Use the topology handle first, then compare exact BREP for rebuilt copies.
            checked = self.checked.setdefault(bid, deque(maxlen=8))
            if any(shape.isPartner(previous) for previous in checked):
                return True, ""
            placement = shape.Placement
            try:
                shape.Placement = App.Placement()
                brep = shape.exportBrepToString()
            finally:
                shape.Placement = placement
            if brep not in self.breps:
                valid = shape.isValid()
                if self.deep or not valid:
                    shape.check()
                if not valid:
                    return False, "FreeCAD reported an invalid solid"
                self.breps.add(brep)
            checked.append(shape)
            return True, ""
        except Exception as error:
            return False, str(error)


def invariants(sess, ops, status, before, after, facts, allowed, validity):
    # A transaction left open records the next undo's changes as a new step, so a take-back undoes one too few (H419).
    active, pending = App.getActiveTransaction(), sess.doc.HasPendingTransaction
    yield "no FreeCAD transaction left open", active is None and not pending, (active, pending)
    expected = [(op.get("id"), op.get("type")) for op in ops]
    actual = [(entry.get("id"), entry.get("type")) for entry in status]
    yield "one status per op in order", actual == expected, (expected, actual)
    refused = [entry for entry in status if entry.get("status") != "ok" and not (
        entry.get("status") == "failed" and isinstance(entry.get("message"), str) and entry["message"].strip())]
    yield "every op accepted or refused with a reason", not refused, refused
    native_ids = list(sess.model.bodies().keys())
    yield "board IDs are present and unique", len(native_ids) == len(facts) and len(set(native_ids)) == len(native_ids), native_ids
    yield only(before, after, allowed)
    invalid_members = {group: sorted(set(members) - after["boards"].keys())
                       for group, members in after["groups"].items() if set(members) - after["boards"].keys()}
    yield "groups contain existing boards", not invalid_members, invalid_members
    for bid, (shape, volume, material, grain_length) in facts.items():
        valid, detail = validity.check(bid, shape)
        yield f"{bid}: valid solid", valid, detail
        yield f"{bid}: finite positive volume", math.isfinite(volume) and volume > 0, volume
        yield f"{bid}: material", material in MATERIALS, material
        yield f"{bid}: unit grain", math.isclose(grain_length, 1, abs_tol=1e-9), grain_length
    # export's stock_frame and row come from a cache and an index (H265): each must equal a fresh computation.
    cached = sess.frames_and_rows()
    for bid, obj in sess.model.bodies().items():
        holders = sess.model.arrays_of(obj)
        fresh = (snapshot(obj), holders[0].SSSource if holders else "")
        yield f"{bid}: cached stock frame and row equal fresh ones", cached.get(bid) == fresh, (cached.get(bid), fresh)


SHAPE_WORDS = {"type", "mode", "kind", "property", "cut_type", "depth_type", "preset"}   # words that choose behaviour


def op_shape(value):
    """What an op list does with its numbers and names taken out: op types, which fields each op has, true/false
    flags and the words that choose behaviour. Two lists with the same shape differ only in values (a length, a
    point, a reference)."""
    if isinstance(value, dict):
        return {k: v if k in SHAPE_WORDS else op_shape(v) for k, v in value.items() if k != "id"}
    if isinstance(value, list):
        return [op_shape(v) for v in value]
    if isinstance(value, bool) or value is None:
        return value
    return type(value).__name__ if not isinstance(value, str) else "str"


def reopened_snapshot(sess, directory):
    """Save through Session while preserving the live session's path, journal and undo state."""
    with tempfile.TemporaryDirectory(prefix="invariants-", dir=directory) as folder:
        path = os.path.join(folder, "model.FCStd")
        sess.save_to(path)
        opened = Session(path)
        try:
            return snap(opened), [e["key"] for e in opened.applied]
        finally:
            opened.close()


def snapshot_difference(expected, actual):
    detail = {"boards": diff(expected, actual)}
    if expected["groups"] != actual["groups"]:
        detail["groups"] = (expected["groups"], actual["groups"])
    return detail


class Scenario:
    """One fixture, live session, assertion totals and explicitly shared story actions."""

    def __init__(self, count_fixture=True, deep=False):
        self.T0 = time.perf_counter()
        self.TESTDIR = os.environ.get("TESTDIR")
        if self.TESTDIR is None:
            scratch = Path(HERE).parent / "scratch"
            scratch.mkdir(exist_ok=True)
            self.TESTDIR = tempfile.mkdtemp(prefix="napkin-scenario-", dir=scratch)
            (Path(self.TESTDIR) / ".metadata_never_index").touch()
        os.makedirs(self.TESTDIR, exist_ok=True)
        self.FIX = json.load(open(os.path.join(HERE, "..", "tests", "scenario_fixture.json")))["ops"]
        self.R = [0, 0]
        # Each lane validates its fixture. Report its passing checks once across the lanes.
        self.count_passes = count_fixture

        # ---------- the fixture ----------
        self.S = Session(os.path.join(self.TESTDIR, "scenario.FCStd"), fresh=True)
        self.S.sync(self.FIX)
        bad = [(e["id"], e.get("message")) for e in self.S.status() if e["status"] != "ok"]
        self.check("fixture: every op accepted", not bad, bad)
        self.S0 = snap(self.S)
        self.B0 = self.S0["boards"]
        self.check("fixture: five boards", set(self.B0) == {"left", "right", "bottom", "shelf", "shelf2"}, sorted(self.B0))
        self.PIN = 6 * 6 * 12
        self.check("fixture: left side has five pin holes", abs(self.B0["left"]["vol"] - (18 * 400 * 720 - 5 * self.PIN)) < 0.1, self.B0["left"])
        self.check("fixture: right side mirrors the left (same volume, x 582..600)",
              self.B0["right"]["vol"] == self.B0["left"]["vol"] and self.B0["right"]["box"][0] == 582 and self.B0["right"]["box"][3] == 600, self.B0["right"])
        self.check("fixture: bottom has its through-hole", abs(self.B0["bottom"]["vol"] - (564 * 400 - 1600) * 18) < 0.1, self.B0["bottom"])
        self.check("fixture: linked shelf copy 180 mm above", self.B0["shelf2"]["box"][2] == self.B0["shelf"]["box"][2] + 180, self.B0["shelf2"])
        self.check("fixture: bottom is white oak", self.B0["bottom"]["mat"] == "white-oak", self.B0["bottom"]["mat"])
        self.check("fixture: sides form a mirror group", self.S0["groups"].get("sides") == ["left", "right"], self.S0["groups"])
        self.T_FIX = time.perf_counter() - self.T0
        self.count_passes = True

        self.STEP_MS = []
        self.actions = {}
        self.deep = deep
        self.validity = SolidValidity(deep)
        self.invariant_ms = [0.0, 0.0]
        self.fresh_builds = {}
        self.reloads = {}
        self.deep_kinds = set()
        self.unchecked = False
        self.affected = set()
        self.step_name = None

    def check(self, name, cond, detail=""):
        if cond and not self.count_passes:
            return
        self.R[0 if cond else 1] += 1
        print(("PASS " if cond else "\nFAIL ") + name + ("" if cond else f"  {detail}"), flush=True)

    def fix_with(self, op_id, **changes):
        """The fixture with one of its own ops retyped (an amend, like typing a new count right after)."""
        return [dict(o, **changes) if o["id"] == op_id else o for o in self.FIX]

    @contextmanager
    def model(self, name):
        """Check the invariants after every Session.sync a model makes, in any session, then summarise them."""
        self.model_name = name
        self.model_steps = 0
        self.model_checks = [0, 0]
        self.model_failed = [False, False]
        self.fresh_builds = {}   # op list -> (snapshot, outcomes) of its fresh build, within this model
        self.reloads = {}        # op list -> (live snapshot, accepted keys) of a save/reload that matched
        self.deep_kinds = set()  # op_shape of every op list deep-checked in this model
        sync = Session.sync
        apply = Session._apply
        assertions = []

        def checked_apply(sess, op):
            checks = () if self.unchecked else tuple(result_checks(op.get("type")))
            # Ordinary new boards have no plane fit to check.
            if not checks or (op["type"] == "new_board" and not op.get("fit")):
                return apply(sess, op)
            before = snap(sess, result_op=op)
            apply(sess, op)
            if sess.applied[-1]["status"] == "ok":
                after = snap(sess, result_op=op)
                for name, check in checks:
                    try:
                        passed, detail = check(op, before, after)
                    except Exception:
                        passed, detail = False, traceback.format_exc(limit=3)
                    assertions.append((f'{op["type"]}: {name}', passed, (op.get("id"), detail)))

        def checked(sess, ops, *args, **kwargs):
            if self.unchecked:  # a restore, or the checker's own fresh build
                return sync(sess, ops, *args, **kwargs)
            t = time.perf_counter()
            before_ops = [entry["op"] for entry in sess.applied]
            before = snap(sess)
            self.invariant_ms[0] += (time.perf_counter() - t) * 1000
            try:
                result = sync(sess, ops, *args, **kwargs)
                with self.not_checking():
                    self.check_step(sess, before_ops, ops, before, assertions, kwargs.get("groups"))
                return result
            finally:
                assertions.clear()

        Session.sync = checked
        Session._apply = checked_apply
        try:
            yield
        finally:
            Session.sync = sync
            Session._apply = apply
        for level, prefix in enumerate(("invariants", "invariants deep")):
            if (level and not self.deep) or not self.model_steps or self.model_failed[level]:
                continue
            message = ("reload and fresh build equal live at every new kind of step" if level
                       else f"{self.model_steps} steps kept every invariant")
            self.check(f"{prefix}: {name}: {message} ({self.model_checks[level]} checks)", True)

    @contextmanager
    def not_checking(self):
        previous, self.unchecked = self.unchecked, True
        try:
            yield
        finally:
            self.unchecked = previous

    @contextmanager
    def affects(self, *ids):
        """Boards the syncs in this block mean to change beyond the ones their ops name."""
        previous, self.affected = self.affected, self.affected | set(ids)
        try:
            yield
        finally:
            self.affected = previous

    def record_invariant(self, step_name, assertion, level=0):
        name, passes, detail = assertion
        self.model_checks[level] += 1
        if not passes:
            self.model_failed[level] = True
            prefix = "invariants deep" if level else "invariants"
            print(flush=True)  # Keep FreeCAD's carriage-return progress off the failure line.
            self.check(f"{prefix}: {self.model_name}: {step_name}: {name}", False, detail)

    def check_step(self, sess, before_ops, ops, before, result_assertions, groups=None):
        self.model_steps += 1
        t = time.perf_counter()
        last = ops[-1].get("id") if ops else "no ops"
        step = self.step_name or f"sync {self.model_steps} (to {last})"
        status = sess.status()
        facts = {}
        after = snap(sess, facts=facts)
        allowed = named_boards(before_ops, ops) | self.affected
        for assertion in invariants(sess, ops, status, before, after, facts, allowed, self.validity):
            self.record_invariant(step, assertion)
        for assertion in result_assertions:
            self.record_invariant(step, assertion)
        self.invariant_ms[0] += (time.perf_counter() - t) * 1000
        if self.deep:
            t = time.perf_counter()
            self.check_deep(sess, step, ops, status, after, groups)
            self.invariant_ms[1] += (time.perf_counter() - t) * 1000

    def check_deep(self, sess, name, ops, status, live, groups=None):
        accepted = [e["key"] for e in sess.applied if e["status"] == "ok"]
        # A model often syncs back to a list it has already checked (undo, redo, back to the fixture): 509 of 1369
        # deep checks, 2026-12-17. A fresh build depends only on the op list and its cuts' groups (H873), so it is reused; a save/reload of
        # the same op list with the same live state and accepted ops would write the same file, so it is reused
        # too. The live side is still compared every time.
        cuts = {o["id"] for o in ops if o.get("type") == "solid"}
        groups = {k: v for k, v in {**sess.tree.get("groups", {}), **(groups or {})}.items() if k in cuts}
        key = json.dumps([ops, sess.units, groups], sort_keys=True, default=str)       # a refusal gives its sizes in the model's units
        # A step that only changes numbers in the same kinds of ops a model has already deep-checked (another fit
        # value, another move length) gets the step invariants but not a second save, reopen and fresh build:
        # 161 of 860 distinct deep checks, 2026-12-17 (docs/probes/2026-12-17-test-gate-probe.md).
        kind = json.dumps(op_shape(ops), sort_keys=True)
        if key not in self.fresh_builds and kind in self.deep_kinds:
            return
        self.deep_kinds.add(kind)
        try:
            if self.reloads.get(key) != (live, accepted):
                reopened, reopened_ops = reopened_snapshot(sess, self.TESTDIR)
                detail = snapshot_difference(live, reopened) if live != reopened else (accepted, reopened_ops)
                passed = reopened == live and accepted == reopened_ops
                self.record_invariant(name, ("save/reload equals live", passed, detail), 1)
                if passed:
                    self.reloads[key] = (live, accepted)
            else:
                self.record_invariant(name, ("save/reload equals live", True, "same state as an earlier reload"), 1)
        except Exception:
            self.record_invariant(name, ("save/reload equals live", False, traceback.format_exc(limit=3)), 1)
        try:
            if key not in self.fresh_builds:
                fresh = Session(None)
                fresh.units = sess.units
                try:
                    fresh.sync(ops, groups=groups)
                    self.fresh_builds[key] = (snap(fresh), [(e["id"], e["status"], e.get("message")) for e in fresh.status()])
                finally:
                    fresh.close()
            rebuilt, fresh_outcomes = self.fresh_builds[key]
            live_outcomes = [(e["id"], e["status"], e.get("message")) for e in status]
            detail = snapshot_difference(live, rebuilt) if live != rebuilt else (live_outcomes, fresh_outcomes)
            self.record_invariant(name, ("fresh build equals live", rebuilt == live and fresh_outcomes == live_outcomes, detail), 1)
        except Exception:
            self.record_invariant(name, ("fresh build equals live", False, traceback.format_exc(limit=3)), 1)
        finally:
            App.setActiveDocument(sess.doc.Name)

    def step(self, name, ops, expect, *, affects=()):
        """Run fixture-relative ops, hand (statuses, before, after) to `expect`, which returns [(check, cond, detail)];
        then go back to the fixture and check nothing is left over."""
        t = time.perf_counter()
        self.step_name = name
        try:
            with self.affects(*affects):
                self.S.sync(ops)
            st = self.S.status()
            for sub, cond, detail in expect(st, self.S0, snap(self.S)):
                self.check(f"{name}: {sub}", cond, detail)
        except Exception:
            self.check(f"{name}: ran without an error", False, traceback.format_exc(limit=3))
        try:
            with self.not_checking():
                how, _ = self.S.sync(self.FIX)
            after = snap(self.S)
            self.check(f"{name}: back to the fixture by undo", after == self.S0 and how != "rebuilt", (how, diff(self.S0, after)))
        except Exception:
            self.check(f"{name}: back to the fixture", False, traceback.format_exc(limit=3))
        self.step_name = None
        self.STEP_MS.append((name, round((time.perf_counter() - t) * 1000)))
