"""The top-level JSON messages on the window-worker link (docs/protocol.md)."""
import fcntl
import json
import os
import time

REQUEST = {"cmd": "text", "seq": "?number|null"}
DELAYED = dict(REQUEST, delay_ms="?number")
EVENT = {"cmd": "text", "ok": "bool"}
REPLY = dict(EVENT, seq="number|null")
OPEN = dict(REPLY, model="text", rev="number", ops="list", undo_floor="number",
            external="bool", reserved_ids="list", tree="object", units="?text", hyphens="?text", session_id="?text",
            project="?object", in_freecad="?list")
SAVES = dict(REPLY, saved="list", failed="list")
ERROR = dict(REPLY, cmd="text|null", error="text")
REQUEST_ID = "number|text|null"

MESSAGES = {
    "requests": {
        "hello": REQUEST,
        "open": dict(DELAYED, model="text", fresh="?bool"),
        "sync": dict(DELAYED, model="?text", outdir="?text", ops="?list", oplog="?object",
                     drawing="?bool", name="?text"),
        "length": dict(REQUEST, texts="list", request_id="?" + REQUEST_ID, default_unit="?text", dashed_fractions="?bool",
                       spaced_dashes="?bool"),
        "inspect_properties": dict(DELAYED, model="text", body="text", request_id=REQUEST_ID, group="?object",
                                   edge_step="?object", outdir="?text"),
        "face_grid": dict(DELAYED, model="text", body="text", normal="list", point="list", request_id=REQUEST_ID),
        "drawing_at": dict(DELAYED, model="text", body="text", normal="?list", point="?list", object="?text",
                           request_id=REQUEST_ID),
        "without_step": dict(DELAYED, model="text", outdir="text", body="text", object="text", of="list", request_id=REQUEST_ID),
        "reload": dict(DELAYED, model="text", outdir="?text", previous_boards="?list", branch="?bool",
                       merge_branch="?text", oplog="?object"),
        "keep_mine": dict(DELAYED, model="text", outdir="?text", session_id="?text", keep_token="?text", retry="?bool"),
        "set_units": dict(DELAYED, model="text", units="text", hyphens="?text", request_id="?" + REQUEST_ID),
        "export_3mf": dict(DELAYED, model="text", outdir="text", targets="?list"),
        "export_web": dict(DELAYED, model="text", outdir="text"),
        "export_plans": dict(DELAYED, model="text", outdir="text"),
        "export_glb": dict(DELAYED, model="text", outdir="text"),
        "flush": dict(REQUEST, model="?text"),
        "bye": REQUEST,
        "quit": REQUEST,
    },
    "request_alternatives": {"sync": [["model", "outdir"], ["oplog", "ops"]]},
    "replies": {
        "hello": dict(REPLY, app="text", protocol="number", worker="text", pid="number",
                      facts="object", messages="object", op_contracts="object", profiles="object", holes="object"),
        "open": OPEN,
        "sync": dict(REPLY, result="object", outdir="text", wall_ms="number"),
        "length": dict(EVENT, request_id=REQUEST_ID, values="list"),
        "inspect_properties": dict(REPLY, model="text", request_id=REQUEST_ID, properties="object",
                                   edge_preview="?object"),
        "face_grid": dict(REPLY, model="text", request_id=REQUEST_ID, frame="object|null", reason="text",
                          draw_refused="text"),
        "drawing_at": dict(REPLY, model="text", request_id=REQUEST_ID, drawing="object|null", step="object|null",
                           reason="text"),
        "without_step": dict(REPLY, model="text", request_id=REQUEST_ID, refused="text", boards="list", gone="list"),
        "reload": dict(OPEN, branched="?bool", plans_merged="?bool", branch_id="?text",
                       merge_kind="?text", clashes="?list", clash_reason="?text",
                       tie_notes="?list", ties_moved="?bool", outdir="text", level_paths="object", changed="list", removed="list",
                       dropped="list", boards="list"),
        "keep_mine": dict(REPLY, model="text", aside="text|null", rev="number", session_id="?text"),
        "set_units": dict(REPLY, model="text", units="text", hyphens="text|null", rev="number", request_id=REQUEST_ID),
        "export_3mf": dict(REPLY, model="text", path="text", objects="number", boards="list"),
        "export_web": dict(REPLY, model="text", folder="text", page="text", objects="number"),
        "export_plans": dict(REPLY, model="text", macro="text", receipt="text"),
        "export_glb": dict(REPLY, model="text", path="text", objects="number"),
        "flush": SAVES,
        "bye": SAVES,
        "quit": dict(SAVES, stopped="bool"),
    },
    "events": {
        "focus": dict(EVENT, model="text"),
        "outside_save": dict(EVENT, model="text", rev="number|null", unsaved="bool", freecad="?bool", branch="?bool"),
        "export_progress": dict(EVENT, what="text", done="number", total="number", seq="number|null"),
        "saved": dict(EVENT, model="text", rev="number", project="?object"),
        "project_written": dict(EVENT, model="text", project="object"),
        "save_failed": dict(EVENT, model="text", rev="number", error="text"),
        "save_check": dict(EVENT, model="text", rev="number", differences="list", ms="number|null"),
    },
    "failures": {
        "length": dict(EVENT, request_id=REQUEST_ID, error="text"),
        "inspect_properties": dict(ERROR, request_id=REQUEST_ID),
        "face_grid": dict(ERROR, request_id=REQUEST_ID),
        "drawing_at": dict(ERROR, request_id=REQUEST_ID),
        "without_step": dict(ERROR, request_id=REQUEST_ID),
        "set_units": dict(ERROR, request_id=REQUEST_ID),
        "keep_mine": dict(ERROR, recoverable="?bool", uncertain="?bool"),
        "flush": dict(SAVES, error="text"),
        "bye": dict(SAVES, error="text"),
        "quit": dict(SAVES, stopped="bool", error="text"),
    },
    "failure_codes": {"open": {"already_open": dict(ERROR, model="text")}},
    "error": ERROR,
}

JSON_TYPES = {type(None): "null", bool: "bool", int: "number", float: "number",
              str: "text", list: "list", dict: "object"}


def problem(message, direction):
    """Return the first top-level field mismatch, or None. The viewport runs the same checks."""
    if not isinstance(message, dict):
        return f"{direction}: message expected object"
    cmd = message.get("cmd")
    if direction == "request":
        if not isinstance(cmd, str):
            return "request: cmd expected text"
        fields = MESSAGES["requests"].get(cmd)
    elif isinstance(cmd, str) and cmd in MESSAGES["events"]:
        fields = MESSAGES["events"][cmd]
    elif message.get("ok") is False:
        fields = MESSAGES["error"]
        if isinstance(cmd, str):
            fields = MESSAGES["failures"].get(cmd, fields)
            code = message.get("error")
            if isinstance(code, str):
                fields = MESSAGES["failure_codes"].get(cmd, {}).get(code, fields)
    else:
        fields = MESSAGES["replies"].get(cmd) if isinstance(cmd, str) else None
    if fields is None:
        return f"{direction} {cmd!r}: cmd expected a known {direction}"
    label = f"{direction} {cmd!r}"
    for field, rule in fields.items():
        expected = rule.lstrip("?")
        if field not in message:
            if rule == expected:
                return f"{label}: {field} expected {expected.replace('|', ' or ')} (missing)"
        else:
            actual = JSON_TYPES.get(type(message[field]), "non-JSON value")
            if actual != expected and actual not in expected.split("|"):
                return f"{label}: {field} expected {expected.replace('|', ' or ')} (got {actual})"
    for field in message:
        if field not in fields:
            return f"{label}: {field} expected no such field"
    if direction == "request":
        for options in MESSAGES["request_alternatives"].get(cmd, ()):
            if not any(field in message for field in options):
                names = " or ".join(options)
                return f"{label}: {names} expected at least one field (missing)"
    return None


class MessageCheck:
    def __init__(self):
        self.strict = os.environ.get("SERVE_MESSAGE_TEST") == "1"
        self.log_path = os.environ.get("SERVE_MISMATCH_LOG")

    def check(self, message, direction):
        issue = problem(message, direction)
        if issue is None:
            return
        print(f"WORKER message mismatch: {issue}", flush=True)
        if self.strict:
            raise SystemExit(1)
        if not self.log_path:
            return
        model = message.get("model") if isinstance(message, dict) else None
        row = {"time": time.time(), "model": model if isinstance(model, str) else "",
               "action": {"id": None, "kind": "message"}, "source": "worker", "differences": [issue]}
        try:
            # the same lock the window's appends take (viewport/mismatch_log.gd runs lockf on <log>.lock)
            with open(self.log_path + ".lock", "a") as lock, open(self.log_path, "a", encoding="utf-8") as log:
                fcntl.flock(lock, fcntl.LOCK_EX)
                log.write(json.dumps(row) + "\n")
        except OSError as exc:
            print(f"WORKER couldn't write message mismatch: {exc}", flush=True)
