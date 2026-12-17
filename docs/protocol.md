# Window ↔ worker protocol

The wire protocol's version is **78** (78: Napkin Assembly's project files, `project` on the `open` reply and on the `saved` event; 77: tape links, `tape` on `property_edit` (a length in Properties set from a tape measurement between two points, live), a tape-linked cell's `link` with `kind: "tape"`, `summary.tape_links` and `tape` ties; 76: T345, `factor` on `to_face` (÷2 goes halfway to the face and stays linked), `to_face` on `new_board`, and a linked Length's `link` in Properties; 75: H600, `to_face.body` on `push_pull`, pulls as well as cuts tied to another board's face, and `pad_face` ties; 73: H530, native plans and restorable FreeCAD saves; 72: H522, chamfer to a point; 71: H521, the `export_progress` event; 70: H519, Properties reports boards sharing a shape in `summary.affected` and may supply selection `targets` for a position edit; 66: H506, face support for separate boards; 62: H449, the three Euler angles and their draft pose in Properties; 61: H446, the `board_apply_step` op and `ops` on each of `summary.steps`; 60: H441, the board's `Placement.Turn` field (its Rotation, with its Position) in Properties; 59: H431, the history tree the worker records: `removed` in `oplog`, `tree` on `open` and `reload` replies, and journal format `napkin-journal/0.2`; 58: H414, the `hole` op and `holes` in `hello`; 57: H408, the `set_board_tip` op, `summary.steps` / `summary.step` in Properties and `ghost` on board entries; 56: H393, `fillets` on board entries; 55: H375, `apex` and `cut` on `loft`; 54: H374, the `sweep` op; 53: H373, the `loft` op; 52: H376, `reach` on `push_pull`; 51: H371, `count` and `divide` on `rotate`; 50: H370, the `rotate` op; 49: H361, `profiles` in `hello`; 48: H363, the `curve` op; 47: H360, the `profile_cut` and `profile_add` ops; 46: H356, the `chamfer` op; 45: H343, `ties` and `broken_ties` on board entries; 44: H311, the `solid` op; 43: H308, the `outside` flag on `new_board` and `push_pull`; 42: H310, the `fillet` op; 41: H302, journal-only guide ops; 40: H298, `op_contracts` in `hello`; 39: H297, native assembly kinds and nested mirror planes; 38: H293, the `ungroup` op; 37: H292, the `array_number` op and the panel's Number edit; 36: H288, `new_board`’s `share_piece`; 35: H282, the message spec in hello; 34: H286, `new_board`'s `group`; 33: H281, the `save_check` event; 32: H285, the panel's `summary.values`, `summary.shared` and the `Constraints.Radius` / `Placement.Spin` fields): the worker reports it in `hello` (`protocol`), defined once, in `worker/serve.py` `PROTOCOL_VERSION`. **Rule: bump it there when a message or a shared-file field changes** (added, removed, renamed or its meaning changed), and update this document; the window's side is `MIN_PROTOCOL` in `viewport/worker_process.gd`, the oldest worker protocol it speaks, raised only on a break an older worker can't serve (not on additions). There is no negotiation: a window shares a worker only when the worker's protocol is at least `MIN_PROTOCOL` and its script hash matches. Existing embedded format identifiers are `oplog/0.1` and `napkin-journal/0.2` (0.1 still read); binary meshes use Godot's Variant array encoding. Version history, job tags and the old producer/consumer findings: [protocol-archive.md](protocol-archive.md).

## Transport, identity and lifetime

Each TCP stream carries UTF-8 JSON objects, one per LF-terminated line, on `127.0.0.1`. A packet may contain partial or multiple lines; both ends buffer until LF. The worker ignores blank lines. The client emits replies only for parsed JSON dictionaries; the worker catches malformed requests and replies with an error. There is no authentication, request-size limit or per-request cancellation. Mesh buffers travel through shared local files. The sync and reload replies carry board metadata. Paths must be accessible to both processes.

Sources: [worker/serve.py](../worker/serve.py):`serve`, nested `handle`/`send`; [viewport/worker_client.gd](../viewport/worker_client.gd):`send`, `_process`, `read_replies`.

The window probes port 7878 using `hello`. A worker reporting a protocol older than `MIN_PROTOCOL` (or none) is treated like one with a different identity: the window starts its own and prints a `NAPKIN ... speaks protocol` line. Identity is the MD5 of the concatenated contents of the worker's immediate `.py` files, sorted by filename, excluding `test_*` (not recursive). A matching worker is shared; an occupied port with a different identity leads to a private worker. Tests use `SERVE_PORT=0` and an atomic `SERVE_PORT_FILE` containing the chosen decimal port and LF. `SERVE_PORT` selects serve mode in `serve.main`; absent it, `OPLOG` and `OUTDIR` select one-off replay, with drawing and immediate save, without TCP.

Sources: [worker/replay.py](../worker/replay.py):entry point; [worker/serve.py](../worker/serve.py):`worker_files`, `worker_identity`, `main`, `serve`; [viewport/worker_process.gd](../viewport/worker_process.gd):`worker_identity`, `probe_worker`, `hello`, `worker_of`, `pick_worker`, `_start_worker`, `_await_port_file`.

One worker holds many sessions but evaluates requests serially on one thread. One connection owns at most one model at a time. Ownership keys are `os.path.abspath` paths, without symlink resolution or OS-wide file locking. Claiming a different available model saves and releases the old one; claiming an occupied model leaves the current ownership alone. Released sessions remain cached. Disconnection saves/releases owned models. Autosave waits for **all** clients to be quiet for `IDLE_SAVE_S` seconds after the last handled request, but a model's unsaved work waits at most `SERVE_MAX_UNSAVED_S` (H513) however busy the other windows are. `SERVE_IDLE_EXIT` seconds after the last connection leaves saves pending work and exits the worker (0 disables; macOS app supplies 10 s for the shared worker windows start).

Sources: [worker/serve.py](../worker/serve.py):`serve`, nested `claim`, `let_go`, `release`, `session_for`, `save_pending`.

## Types, units and correlation

Notation: `number` is a JSON number; `integer` is an integral number; `Vec3` is `[number, number, number]`; `?` means optional. IDs and paths are strings. Unless explicitly stated otherwise, points, offsets, sizes and bounding boxes use **millimetres in right-handed world Z-up coordinates**. Normals and grain directions are dimensionless. Durations ending `_ms` and per-op `ms` are milliseconds. Revisions are integers scoped to one saved model; they are different from request `seq`.

The window converts `(x,y,z)` mm to `(x,z,-y)/1000` metres for Godot. The mesh file stays in model coordinates; GLB has already been converted to Y-up metres. Sources: [viewport/tool_geometry.gd](../viewport/tool_geometry.gd):`m2g`, `g2m`; [viewport/board_view.gd](../viewport/board_view.gd):`_build_board`; [worker/export.py](../worker/export.py):`mesh_of`, `board_mesh_file`.

`requests.gd` (the document's `requests`, T384) owns monotonic `seq` and coalesces desired-state syncs: one request in flight, newest state sent after its answer if dirty. A successful sync answer is applied only when its `seq` equals the current sequence and no newer state is waiting. Failures of the request in flight are reported before that freshness check. One name per meaning: `seq` = the model's state, `request_id` = which request of mine this is, `id` = an op. `inspect_properties` echoes both `seq` and `request_id`; `length` echoes `request_id` (no `seq`). These two are the window's asks: `requests.ask` numbers each command's asks by `request_id`, and `requests.answer` takes only the latest ask's reply, while the model and `seq` are those it asked about (and, for `inspect_properties`, no sync is in flight or waiting); a dropped link or a model switch ends them. Every other reply (open, hello, flush, bye, quit, errors) echoes the request's `seq`, `null` when the request had none; events (`saved`, `focus`) carry none. Only the reply whose `seq` is the request in flight clears `in_flight`, so an answer from before a reconnect can't stop the next sync being sent. Each command's latest request is in `requests.awaiting` (`current(cmd, resp)` matches a reply to it): open, reload and keep_mine advance `seq`, flush keeps the latest sync's. `document.gd:is_current_open` accepts an open reply (success, refusal or error) only with that `seq` and, when it names one, the current model. `worker_client.gd:dispatch_reply` routes by `cmd`. Only `sync` replies reach `on_sync_reply`.

On reconnect the TCP client retries every 0.5 s and drains queued lines; the document reopens if never opened, otherwise resends its full desired op list. This is state reconciliation, not exactly-once delivery. Sources: [viewport/requests.gd](../viewport/requests.gd):`send`, `current`, `ask`, `answer`; [viewport/document.gd](../viewport/document.gd):`sync`, `_send`, `on_sync_reply`, `on_link_up`; [viewport/worker_client.gd](../viewport/worker_client.gd):`_process`; [viewport/main.gd](../viewport/main.gd):`_on_link_up`; [viewport/properties_controller.gd](../viewport/properties_controller.gd):`on_reply`; [viewport/measure_box.gd](../viewport/measure_box.gd):`on_length`.

## Commands and events

The table comes from `worker/protocol_spec.py`. Worker and viewport check top-level fields before dispatch.
The viewport learns the spec from `hello` and immediately checks the pipelined startup requests against it.
A mismatch fails a test. In the app it goes to `user://mismatches.jsonl` with action kind `message` and the
end that reported it, and dispatch continues. The viewport supplies the worker with the path through
`SERVE_MISMATCH_LOG`. `SERVE_MESSAGE_TEST=1` enables strict checking in worker tests.

Examples are illustrative JSON lines. Timing values, paths, IDs and hashes vary. Fields shown as optional below may be absent; explicit JSON `null` is not generally interchangeable with omission. Every command is dispatched by [worker/serve.py](../worker/serve.py):`serve.handle` (a nested function), except the length evaluator's reply, built by `length_input.handle`.

<!-- protocol map: built by tools/protocol_map.py; don't edit by hand -->

| Message | Request fields | Reply / event fields |
|---|---|---|
| `hello` | `cmd: text`, `seq?: number or null` | `cmd: text`, `ok: bool`, `seq: number or null`, `app: text`, `protocol: number`, `worker: text`, `pid: number`, `facts: object`, `messages: object`, `op_contracts: object`, `profiles: object`, `holes: object` |
| `open` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `fresh?: bool` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `rev: number`, `ops: list`, `undo_floor: number`, `external: bool`, `reserved_ids: list`, `tree: object`, `units?: text`, `session_id?: text`, `project?: object` |
| `sync` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model?: text`, `outdir?: text`, `ops?: list`, `oplog?: object`, `drawing?: bool`, `name?: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `result: object`, `outdir: text`, `wall_ms: number` |
| `length` | `cmd: text`, `seq?: number or null`, `texts: list`, `request_id?: number or text or null`, `default_unit?: text` | `cmd: text`, `ok: bool`, `request_id: number or text or null`, `values: list` |
| `inspect_properties` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `body: text`, `request_id: number or text or null`, `group?: object` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `request_id: number or text or null`, `properties: object` |
| `reload` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir?: text`, `previous_boards?: list`, `branch?: bool` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `rev: number`, `ops: list`, `undo_floor: number`, `external: bool`, `reserved_ids: list`, `tree: object`, `units?: text`, `session_id?: text`, `project?: object`, `branched?: bool`, `plans_merged?: bool`, `outdir: text`, `level_paths: object`, `changed: list`, `removed: list`, `dropped: list`, `boards: list` |
| `keep_mine` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir?: text`, `session_id?: text`, `keep_token?: text`, `retry?: bool` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `aside: text or null`, `rev: number`, `session_id?: text` |
| `set_units` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `units: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `units: text`, `rev: number` |
| `export_3mf` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir: text`, `targets?: list` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `path: text`, `objects: number`, `boards: list` |
| `export_web` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `folder: text`, `page: text`, `objects: number` |
| `export_plans` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `macro: text`, `receipt: text` |
| `export_glb` | `cmd: text`, `seq?: number or null`, `delay_ms?: number`, `model: text`, `outdir: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `model: text`, `path: text`, `objects: number` |
| `flush` | `cmd: text`, `seq?: number or null`, `model?: text` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list` |
| `bye` | `cmd: text`, `seq?: number or null` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list` |
| `quit` | `cmd: text`, `seq?: number or null` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list`, `stopped: bool` |
| `focus` (event) | — | `cmd: text`, `ok: bool`, `model: text` |
| `outside_save` (event) | — | `cmd: text`, `ok: bool`, `model: text`, `rev: number or null`, `unsaved: bool`, `freecad?: bool` |
| `export_progress` (event) | — | `cmd: text`, `ok: bool`, `what: text`, `done: number`, `total: number` |
| `saved` (event) | — | `cmd: text`, `ok: bool`, `model: text`, `rev: number`, `project?: object` |
| `save_failed` (event) | — | `cmd: text`, `ok: bool`, `model: text`, `rev: number`, `error: text` |
| `save_check` (event) | — | `cmd: text`, `ok: bool`, `model: text`, `rev: number`, `differences: list`, `ms: number or null` |

| Failure | Reply fields |
|---|---|
| `length` | `cmd: text`, `ok: bool`, `request_id: number or text or null`, `error: text` |
| `inspect_properties` | `cmd: text or null`, `ok: bool`, `seq: number or null`, `error: text`, `request_id: number or text or null` |
| `keep_mine` | `cmd: text or null`, `ok: bool`, `seq: number or null`, `error: text`, `recoverable?: bool`, `uncertain?: bool` |
| `flush` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list`, `error: text` |
| `bye` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list`, `error: text` |
| `quit` | `cmd: text`, `ok: bool`, `seq: number or null`, `saved: list`, `failed: list`, `stopped: bool`, `error: text` |
| `open` with `already_open` | `cmd: text or null`, `ok: bool`, `seq: number or null`, `error: text`, `model: text` |
| Generic request errors | `cmd: text or null`, `ok: bool`, `seq: number or null`, `error: text` |

<!-- end protocol map -->

### `hello`

Request: `cmd: "hello"`, `seq?`. Success: `ok: true`, `cmd: "hello"`, `seq` (echo or null), `app: "napkin"`, `protocol: integer` (the protocol version), `worker: string` (32 lowercase hex MD5), `pid: integer`, `facts: object` (since protocol 28), `messages: object` (since protocol 35, abridged below), `op_contracts: object` (since protocol 40, abridged below; each op type's `creates` and `refers_to` paths from `worker/op_contracts.py`), `profiles: object` (since protocol 49: the edge-profile presets, name to segments, from `worker/profiles.py` `PRESETS`, defined once; the window draws its strip and draft from them and sends the segments in the op). Facts come from `worker/shared_facts.py` and contain the ordered `display_formats` list (entries have `id`, `label`, `unit`, `default`, and `precisions`), `length_units_mm` (unit to factor), `length_unit_symbols` (symbol to unit), `length_functions` and `length_constants` (lists of strings), `polygon_sides` (`min` and `max`), and `geometry_tolerance_mm` (number). The shared-port probe checks the protocol (at least `MIN_PROTOCOL`) and script hash. The window requests hello on its own connection before opening the model and keeps those facts in memory.

```json
{"cmd":"hello"}
{"ok":true,"cmd":"hello","seq":null,"app":"napkin","protocol":78,"worker":"0123456789abcdef0123456789abcdef","pid":1234,"facts":{"display_formats":[{"id":"mm","label":"Metric — mm","unit":"mm","default":"0.1","precisions":["1","0.1","0.01"]}],"length_units_mm":{"mm":1.0,"in":25.4},"length_unit_symbols":{"\"":"in"},"length_functions":["sqrt"],"length_constants":["pi"],"polygon_sides":{"min":3,"max":64},"geometry_tolerance_mm":0.001},"messages":{"requests":{"hello":{"cmd":"text","seq":"?number|null"}}},"op_contracts":{"rect":{"creates":["id"],"refers_to":["plane.on.body"]}},"profiles":{"cove":[{"arc":{"c":[0,0],"r":1,"a0":0,"a1":90}}]},"holes":{"screws":[{"name":"#8","clearance":4.4,"head":8.1}],"angles":[82,90],"counterbore_depth":6,"custom_diameter":6,"blind_depth":20,"default":"#8"}}
```

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_hello`, `worker_identity`; [viewport/worker_process.gd](../viewport/worker_process.gd):`probe_worker` (`hello`, `worker_of`); [viewport/main.gd](../viewport/main.gd):`_on_hello`; [viewport/units.gd](../viewport/units.gd):`set_facts`. Probing uses a separate short-lived connection.

### `open`

Request: `cmd: "open"`, `model: string`, `fresh?: boolean = false`, `seq?: integer` (the window always sends one). Success: `ok: true`, `cmd: "open"`, `model: string` (absolute), `seq` (echo or null), `rev: integer`, `ops: Op[]`, `undo_floor: integer`, `external: boolean`, `reserved_ids: string[]` (protocol 7: every ID the document has reserved, sorted; the window adds them to its own), `units?: string` (protocol 9: the model's display units as `<format>:<rounding>`, e.g. `in-frac:1/16`, from Meta `NapkinUnits`; omitted when the file has none or an unreadable value, and the window then uses the last units used, I62). `fresh` discards the cached/live document and starts empty; otherwise an existing cached session is reloaded if its disk signature changed. Opening does not export meshes or enqueue a save. A Napkin Assembly project's model (`P/.napkin/P.FCStd`, protocol 78) also gets `project?: {folder: string, changed_outside: string[]}`: the project folder and its files (relative paths) that differ from what Napkin last wrote; the next save sets those aside rather than overwrite them.

```json
{"cmd":"open","model":"/tmp/chair.FCStd","fresh":false,"seq":7}
{"ok":true,"cmd":"open","model":"/tmp/chair.FCStd","rev":3,"ops":[],"undo_floor":0,"external":false,"seq":7,"reserved_ids":[],"tree":{"path":[],"branches":[],"preferred":{},"order":{},"labels":{},"archived":[]}}
{"ok":false,"cmd":"open","error":"already_open","model":"/tmp/chair.FCStd","seq":7}
```

A refusal has exactly `ok: false`, `cmd: "open"`, `error: "already_open"`, `model: string`, `seq`. The owning connection receives a `focus` event. Other errors use the generic envelope below. On an outside edit, the worker adopts successful journal operations but prevents undo below `undo_floor`; without a valid journal it marks the file external. `undo_floor` counts operations, not FreeCAD transactions. Failed journal operations are omitted when reopening. `tree: object` (protocol 59, H431) is the model's saved history tree in the journal's form (below, "History tree"), with its `path` matching `ops` past `undo_floor`; a model saved before it, or a new one, has an empty tree (`path: []`, no `branches`): one path. The worker is the tree's only writer; the window takes it as is (`model_history_tree.reset`) and predicts by the same rules until the next open.

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_open`, `session_for`, `claim`; [worker/session.py](../worker/session.py):`Session._open_existing`; [viewport/document.gd](../viewport/document.gd):`send_open`, `is_current_open`, `accept_open` (adopts the journal and requests sync); [viewport/model_files.gd](../viewport/model_files.gd):`on_open_reply` (drops a reply `is_current_open` rejects, closes a duplicate launch or reverts a refused switch).

### `sync`

| Request field | Type and meaning |
|---|---|
| `cmd` | `"sync"` |
| `model?` | string; defaults to `<outdir>/model.FCStd` if omitted/empty; supplying neither usable model nor outdir fails |
| `oplog` | `{ops: Op[], units?: "mm", format?: string, reserved_ids?: string[], removed?: string[]}`; `format` is not validated/used by `run_sync`; `reserved_ids` (protocol 7) is the window's reservations, added to the session's registry before the ops are checked; `removed` (protocol 59, H431) is the history-tree node IDs (each an op ID) the window took out since its last sync for a reason other than leaving a path (a rejection, U06's merged History clicks, a tidy-up): the worker deletes those nodes. Otherwise the worker records the tree from the syncs themselves (`journal_file.record_sync`): what a sync takes back stays as a branch under the last step kept, a failed op goes, and an op whose ID is already a child of its parent is that node again (restoring a path; with a new payload, a typed correction replacing its op, U08) |
| `ops` | alternate top-level Op array when `oplog` is absent |
| `outdir?` | string; export folder, defaults to parent of resolved model path |
| `seq?` | echoed correlation value; window sends integer; omitted becomes `null` |
| `drawing?` | boolean, default false; true enables drawings on subsequent saves of this session |
| `name?` | string, default `"live"`; the only place a session's name comes from, becoming `result.oplog` |
| `delay_ms?` | number; test hook, blocking sleep before dispatch for open/inspect/sync/unknown commands |

A non-`mm` `oplog.units` is refused. The normal window supplies `oplog.format = "oplog/0.1"`, `units = "mm"`; there is no schema validator for its format string.

```json
{"cmd":"sync","model":"/tmp/chair.FCStd","outdir":"/tmp/chair-out","seq":4,"drawing":false,"oplog":{"format":"oplog/0.1","units":"mm","ops":[]}}
{"ok":true,"cmd":"sync","seq":4,"wall_ms":1.2,"outdir":"/tmp/chair-out","result":{"oplog":"live","total_ms":0.1,"export_ms":0.8,"how":"nothing","ops":[],"rev":3,"model":"/tmp/chair.FCStd","drawing_owners":{},"level_paths":{}}}
```

Success has `ok: true`, `cmd`, `seq`, `wall_ms: number`, `outdir: string`, `result: StatusResult`. `wall_ms` includes request handling/export but excludes deferred save. `outdir` is returned as supplied/defaulted, not forcibly made absolute.

| StatusResult field | Type and meaning |
|---|---|
| `oplog` | string, from the request's top-level `name` (default `"live"`) |
| `total_ms`, `export_ms` | number, sync/evaluation time and metadata/mesh export time |
| `how` | `"nothing"`, `"rebuilt"`, or `"undid N, applied M"` |
| `ops` | ordered OpStatus array, one per applied/requested operation |
| `rev` | integer, current saved rev + 1 if dirty (anticipated next save) |
| `model` | absolute model path |
| `drawing_owners` | object mapping native drawing IDs to the owning board ID or the empty string for a loose drawing |
| `level_paths` | board or drawing ID to its EditLevel array, from Model through the object |

OpStatus: `id: string`, `type: string`, `status: "ok" | "failed"`, `ms: number`; success normally includes `changed: string[]` (may be `null` if a handler returns no list); failure includes `message: string` and, when the error named specific ids, `about: string[]`. `changed` is a handler report, not an exhaustive geometry diff. Failed operations abort their transaction; later operations are still attempted. Thus request `ok: true` does **not** mean every operation succeeded. Example status: `{"id":"pp1","type":"push_pull","status":"failed","message":"unknown rect 'missing'","about":["missing"],"ms":0.2}`.

Sync keeps the common canonical op prefix, undoes the rest, then applies the new suffix. If required native undo is unavailable it rebuilds, from the newest autosave the worker still holds whose ops are a prefix of the target (up to three, capped at 16 MiB per model; cleared on an outside reload, keep_mine, a release or close, H255), else from the floor copy, else from empty; crossing an external undo floor is a request error. Export finishes before the reply (and `status.json` when `SERVE_STATUS_FILE=1`). A sync with `drawing` also writes `views.json` and, when the model is dirty, saves it before replying (`saved` comes first; the reply's rev is the saved rev), so `drawing.py` reads the journal the drawing shows. The window reconciles moved drawing drafts using the native `drawing_owners` map from the accepted sync, including the first sync after opening. Changed/drawing sessions then enter the pending-save map; `saved` is a separate event after persistence.

Producer/consumer: [worker/serve.py](../worker/serve.py):`run_sync`, `on_sync`; [worker/session.py](../worker/session.py):`canon`, `Session.sync`, `_apply`, `status`, `export`; [viewport/document.gd](../viewport/document.gd):`oplog`, `_send`, `on_sync_reply`; [viewport/board_view.gd](../viewport/board_view.gd):`apply_sync`, `show_answer`; [viewport/rejections.gd](../viewport/rejections.gd):`on_rejected`, `on_wave_finished`; [viewport/waves.gd](../viewport/waves.gd):`accept`, `reject`.

### `length`

Request: `cmd: "length"`, `request_id?: correlation value`, `texts: string[]`, `default_unit?: "mm" | "cm" | "m" | "in" | "ft" = "mm"`. Texts are numeric length expressions, each stripped length 1–512 characters. Scalars inherit the default unit; explicit units override it. Success: `cmd: "length"`, `request_id` (echo, default `null`), `ok: true`, `values: number[]` in mm. Any evaluation failure returns `ok: false`, `error: string`, no partial `values`. It accepts a request `seq` without echoing it. It does not claim a model, export or save.

```json
{"cmd":"length","request_id":7,"texts":["2in","1 + 2"],"default_unit":"mm"}
{"cmd":"length","request_id":7,"ok":true,"values":[50.8,3.0]}
{"cmd":"length","request_id":8,"ok":false,"error":"Unknown default unit"}
```

Producer/consumer: [worker/length_input.py](../worker/length_input.py):`handle`, `evaluate`; [worker/serve.py](../worker/serve.py):`on_length`; [viewport/measure_box.gd](../viewport/measure_box.gd):`apply`, `on_length` (rejects replies after tool/model/seq/gesture state changes).

### `inspect_properties`

Request: `cmd: "inspect_properties"`, `model: string`, `body: string` (board or drawing ID), `request_id: number | text | null` (required), `seq?: integer`. Claims the model, so inspecting a different available model releases this connection's previous model. Refuses an already-owned model with the generic error. Success: `ok: true`, `cmd`, `seq` (or `null`), `model: absolute string`, `request_id`, `properties: PropertiesSnapshot`.

```json
{"cmd":"inspect_properties","model":"/tmp/chair.FCStd","body":"b1","seq":4,"request_id":9}
{"ok":true,"cmd":"inspect_properties","model":"/tmp/chair.FCStd","seq":4,"request_id":9,"properties":{"body":"b1","boards":{},"summary":{"label":"Rectangular board","context":"Board","parametric":false,"dimensions":[],"history":["Rectangle","Pull"],"path":[{"kind":"model","id":"","label":"Model"},{"kind":"component","id":"b1","label":"Rectangular board"}],"rename":{"kind":"board","object_id":"b1"}},"objects":[],"references":[]}}
```

A whole compound adds `group: {kind, members, source}`. `kind` is `"assembly"`, `"row"` or `"component"`, `members` contains the member BodyIds, and `source` identifies the assembly, row source or component instance. The reply carries the title, kind and world-axis bounds in `summary`, with empty `boards`, `objects` and `references` because individual members are edited inside their context.

The illustrative empty arrays above stand for the native data. Snapshot fields:

- `body: string`; `boards: {BodyId: StockFrame}` for every supported rectangular board (StockFrame below).
- `summary.steps?: Step[]` and `summary.step?: integer` (protocol 57, T312, H408; a board or a selected mirror or component group sharing one definition): the board's 3D shape steps in order (its PartDesign features joined by `BaseFeature`, from the base Pad to the last; paint, moves and turns aren't steps), and the one it shows now (1-based: its Body's `Tip`). Step: `{feature: string` (native name), `label: string` ("Rectangle & Pull", "Circle cut", "Round edges", "Chamfer edges", "Edge profile", "Loft", "Sweep"...), `detail: string` (`{N}` stands for `detail_mm[N]` in display units: "depth {0}"), `detail_mm: number[]`, `active: boolean` (in the board's shape now), `tip: boolean`, `valid: boolean`, `error: string` (FreeCAD's reason when a later step no longer builds on an earlier change), `ops: Op[]` (protocol 61, H446: the ops that made the step, its drawings first, in op-list order; a step made by `board_apply_step` lists its fresh ops; empty for one the op list doesn't hold)`}`. Followers show their definition’s steps. For a native pattern, the current step is its input and the last feature before the pattern is the final step.
- `summary.label: string` is the given name or the construction description. `summary.history: string[]` lists the relevant journal steps in order. `summary.path: EditLevel[]` leads from Model to the inspected object. `summary.rename: {kind, object_id}` is the address to use with the `rename` op.
- EditLevel is `{kind: "model" | "row" | "assembly" | "component" | "group" | "drawing", id: string, label: string}`. The pair of kind and id identifies a level. The id is empty for Model.
- `summary.location?`: `{label: "Position" | "Offset", value: Vec3, gap?: Vec3, count?: integer, slot?: integer, nudge?: number}`. Lengths are in mm. Slots are one-based and count includes the original.
- `summary.values?: Section[]` (H285, T181): the values a person edits. A board gives its 2D shape and Pull (`main: true`; the panel leaves them out beside a rectangular board's sizes), each shape drawn on it with its cut or pull (`fold: true`, `summary` like `"{0} × {1}"` with `summary_mm`), then its Position; a whole row gives Array (Number = the boards in it, I87; Offset and Span per axis, T180) and the row's Position, then the member's sections; a linked component gives its member's sections. Section: `{key, title, note?, affected?: string[], main?, fold?, summary?, summary_mm?, fields: Value[], buttons?: {label, action: "detach" | "select_row" | "select_board", body}[]}`. Value: `{key, label, value: number, unit: "mm" | "deg" | "", calculated: boolean, source: string, source_mm: number[], edit: Edit | null}`; a calculated value says what it comes from (`source`, its `{N}` standing for `source_mm[N]` in display units: `"= 3 × {0}"`, `"from the row"`). Edit is `{object, property, template, expected}` for a `property_edit` whose `value` is `template` with `{}` replaced by the typed text (an Offset worked out from a Span types `"({}) * 3"` into the Span), or `{type: "move", body, axis, targets?}` for a copy's position, sent as an entered-row move for a station or a move of the listed targets for a mirror, or `{type: "array_number", body, row, number}` for a row of boards' Number (H292), sent as an `array_number` op with the typed number and a new board ID for each copy it adds (Number is read-only, `edit: null`, on a row of assemblies or one whose Count follows an expression). A pull's or cut's Length tied to another board's face (T334, T345) is a linked cell: `calculated: true`, `source` like `"= Board 2 top face ÷ 2"`, an `edit` on its `Length`, and `link: {board, label, face, factor, divisor, distance_mm, can_share}` (`distance_mm` the whole way to the face now); typing ÷N or /N (N ≥ 1) there keeps the link and sets its share, a plain length breaks it (the window plays the breaking-link animation). A length set from a tape measurement (protocol 77) is a linked cell too: `link: {kind: "tape", object, property, label, face: "tape", factor, divisor, distance_mm, can_share}` with `source` like `"= Board 1 to Board 2 tape ÷ 2"`; `summary.tape_links?: [{object, property, label, factor, divisor, distance_mm}]` lists every tape link on the board's own objects, so the window can show a board's size or position fields (drawn apart from `values`) as linked. `summary.affected?: string[]` lists boards to highlight for shared dimension and history edits. `summary.shared?: string` says when an edit changes every linked copy ("Changes here change all 4").
- `objects: ObjectDescription[]`: dependency traversal from selected body, excluding origin/axis/plane helper types. Each object: `name: string` (native key), `label: string`, `type: string` (FreeCAD TypeId), `fields: Field[]`.
- Field: `name: string` (display label), `path: string` (native property/subproperty), `value: string` (display value), `kind: "length" | "angle" | "number" | "text" | "bool" | "enum" | "link" | "read"`, `editable: boolean`, `expression: string` (empty if none), `choices?: string[]` (included for scalar properties; meaningful for enum). Placement translations are local mm; angles follow FreeCAD's degree display; vectors Origin/Step/Span are mm; other numeric/vector fields retain their native meaning. Links/shapes/read fields are display-only strings. Napkin adds two fields of its own (H285): a sketch's `Constraints.Radius` (length, written with `setDatum`) and a 2D shape's `Placement.Spin` (angle: its turn about its own normal from the level reference a new board uses, A47, turned about its centre).
- An individual board's Position section may include `rotation: {angles: [yaw, pitch, roll], quaternion: [x,y,z,w], centre: [x,y,z]}` (H449). The angles come from FreeCAD's `Placement.Rotation.toEuler()` in degrees, and the quaternion and fixed pivot in model-space mm let the viewport draft the same turn. Each angle edits the board's `Placement.Yaw`, `Placement.Pitch` or `Placement.Roll` via `property_edit`. These virtual angle fields turn the board's native Placement about its centre. At ±90° pitch FreeCAD displays yaw as 0° and the coupled angle as roll. Old `Placement.Turn` edits (H441) still replay with their original spin about the board normal.
- `references: {name: string, label: string}[]`: all document objects with a Shape, for expression references.

Example field: `{"name":"Length","path":"Length","value":"400.0 mm","kind":"length","editable":true,"expression":"","choices":[]}`. Errors retain `request_id` (default `null`) even when inspection fails.

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_inspect_properties`; [worker/object_properties.py](../worker/object_properties.py):`inspect`, `related`, `describe`, `field`; [viewport/properties_controller.gd](../viewport/properties_controller.gd):`request`, `on_reply`; [viewport/property_panel.gd](../viewport/property_panel.gd):`display`.

### `reload` and `keep_mine`

A native FreeCAD save sets `freecad` in the notice. The window requests `branch: true` after pending syncs land. The worker attaches the file bytes to the opened revision, keeps the active operations and returns `branched` and `plans_merged`. Drawing-only edits also update the active plan pages.

After an `outside_save` event (below), the window answers with one of these. `reload`: request `cmd: "reload"`, `model`, `outdir`, `seq`; reply: the `open` reply's fields with `cmd: "reload"`, plus `changed` / `removed` (BodyIds whose box, volume, area, wood or hiding differ; BodyIds gone), `dropped` (ops the file's revision didn't hold: they leave the op list and stay in the journal as `dropped`, T65) and `outdir` (bodies.json written there). `keep_mine`: request `cmd: "keep_mine"`, `model`, `outdir?`, `session_id?`, `keep_token?`, `retry?`, `seq`; reply `ok`, `cmd: "keep_mine"`, `model`, `aside` (null if the file disappeared or a prior `keep_mine` with the same `keep_token` already landed before a worker restart, otherwise FreeCAD's file copied to `<model>.freecad-<YYYYmmdd-HHMMSS>.FCStd`, `-2`... if taken), `rev` (ours, saved over it), `session_id?`, `seq`. When the original worker was lost and neither the live `session_id` nor this exact `keep_token` can be proven on disk, `keep_mine` refuses before writing with `ok: false`, `recoverable: false`, and `uncertain: true` on a retry (never claiming the file is unchanged when completion is uncertain). On a forced save of a held model (flush, close or disconnect), a model with a managed Plans page records a recognized FreeCAD save in the tree. Other held saves keep the sibling copy, with its path in the reply’s `aside` field. The reload reply also carries `level_paths` and the `units` in FreeCAD's file (units are absent if none); `keep_mine` keeps the window's.

```json
{"cmd":"reload","model":"/tmp/chair.FCStd","outdir":"/tmp/chair-out","seq":10}
{"ok":true,"cmd":"reload","model":"/tmp/chair.FCStd","rev":4,"ops":[],"undo_floor":0,"external":false,"seq":10,"reserved_ids":[],"tree":{"path":[],"branches":[],"preferred":{},"order":{},"labels":{},"archived":[]},"outdir":"/tmp/chair-out","changed":[],"removed":[],"dropped":[],"level_paths":{},"boards":[]}
{"cmd":"keep_mine","model":"/tmp/chair.FCStd","seq":11}
{"ok":true,"cmd":"keep_mine","model":"/tmp/chair.FCStd","aside":"/tmp/chair.freecad-20261127-075000.FCStd","rev":5,"seq":11}
```

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_reload`, `on_keep_mine`, `keep_both`, `save_pending`; [worker/session.py](../worker/session.py):`Session.reload_outside`, `Session.copy_outside_aside`; [viewport/worker_client.gd](../viewport/worker_client.gd):`dispatch_reply`; [viewport/document.gd](../viewport/document.gd):`on_outside_save`, `on_reload_reply`, `on_keep_mine_reply`.

### `export_plans`

The worker prepares the native Plans page and atomically saves the current model. The returned one-use macro opens that file in FreeCAD and writes a receipt after showing its page.

```json
{"cmd":"export_plans","model":"/tmp/chair.FCStd","outdir":"/tmp/chair-out"}
{"ok":true,"cmd":"export_plans","model":"/tmp/chair.FCStd","macro":"/tmp/chair-out/open-plans-123/Plans.FCMacro","receipt":"/tmp/chair-out/open-plans-123/result","seq":null}
```

Producer/consumer: [worker/serve.py](../worker/serve.py) and [viewport/menus.gd](../viewport/menus.gd).

### `export_3mf`

Request: `cmd: "export_3mf"`, `model`, `outdir` (the model's output folder), `targets?: string[]` (board IDs; none or empty means every board that isn't hidden), `seq?`. Reply: `ok`, `cmd: "export_3mf"`, `model`, `path` (`<outdir>/<model name>.3mf`), `objects` (how many boards were written), `boards: [{body, volume_mm3, mesh_mm3}]` (the board's solid, and the mesh it was written as), `seq`. The 3MF is in millimetres, one object per board in world position, no scale; FreeCAD's own mesher (`MeshPart.meshFromShape`, 0.01 mm / 0.1 rad) and Mesh exporter, in a throwaway document: the model, its history and its save state don't change (protocol 67, H507). Fails with `no boards to print` when nothing has a solid. The window then opens the file in the first slicer it finds (UltiMaker Cura, PrusaSlicer, OrcaSlicer, Bambu Studio, Creality Print), else the Mac's default app for .3mf, else Show in Finder.

```json
{"cmd":"export_3mf","model":"/tmp/chair.FCStd","outdir":"/tmp/chair-out","targets":["b1"]}
{"ok":true,"cmd":"export_3mf","model":"/tmp/chair.FCStd","path":"/tmp/chair-out/chair.3mf","objects":1,"boards":[{"body":"b1","volume_mm3":540000.0,"mesh_mm3":540000.0}],"seq":null}
```

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_export_3mf`; [worker/export.py](../worker/export.py):`write_3mf`; [viewport/worker_client.gd](../viewport/worker_client.gd):`dispatch_reply`; [viewport/menus.gd](../viewport/menus.gd):`print_3d`, `open_3mf`.

### `export_web`

Request: `cmd: "export_web"`, `model`, `outdir` (the model's output folder), `seq?`. Reply: `ok`, `cmd: "export_web"`, `model`, `folder` (`<outdir>/<model name>_web`), `page` (its `index.html`), `objects` (boards in the glb), `seq`. The folder holds `model.glb` (`write_glb`: visible boards, wood base colours, metres, Y up), `index.html` (Google's `<model-viewer>` script and the glb inline, so it opens from `file://` offline; orbit, zoom) and the viewer's licence. The model and its save state don't change (protocol 68, H508). Fails with `no boards to show`. The window opens `index.html` in the default browser.

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_export_web`; [worker/export.py](../worker/export.py):`write_web_model`; [viewport/menus.gd](../viewport/menus.gd):`web_model`.

### `export_glb`

Request: `cmd: "export_glb"`, `model`, `outdir` (the model's output folder), `seq?`. Reply: `ok`, `cmd: "export_glb"`, `model`, `path` (`<outdir>/model.glb`), `objects` (boards in it), `seq`. It writes the render's copy as the model is now; the one an autosave leaves there can be older, or missing for a model just opened. The glb holds the visible boards in metres, Y up, with each wood's pictures and real sizes in the materials' `extras` and `grain_zup` / `across_zup` in the nodes'. The model and its save state don't change (protocol 69, H509). Fails with `no boards to render`. The window then starts Blender on it, with the camera as it was when Render was picked.

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_export_glb`; [worker/export.py](../worker/export.py):`write_glb`; [viewport/render_export.gd](../viewport/render_export.gd):`start`; [tools/render.py](../tools/render.py) reads the glb inside Blender.

### `set_units`

Request: `cmd: "set_units"`, `model`, `units` (one of `ft-in:1/8`…`1/64`, `in-frac:1/8`…`1/64`, `in-dec:0.1`/`0.01`/`0.001`, `m:0.1`/`0.01`/`0.001`, `cm:1`/`0.1`/`0.01`, `mm:1`/`0.1`/`0.01`; worker/session.py `UNIT_SPECS`), `seq`. Reply: `ok`, `cmd: "set_units"`, `model`, `units`, `rev` (the revision the change will be saved as), `seq`. Not an op: undo doesn't change it. It schedules a save like an action (so the change is kept with nothing after it); an unknown value is an error. The window shows the new units at once and sends them again after an open or a reconnect if the reply never came.

```json
{"cmd":"set_units","model":"/tmp/chair.FCStd","units":"in-frac:1/16","seq":12}
{"ok":true,"cmd":"set_units","model":"/tmp/chair.FCStd","units":"in-frac:1/16","rev":5,"seq":12}
```

Producer/consumer: [worker/serve.py](../worker/serve.py):`on_set_units`; [worker/session.py](../worker/session.py):`Session.set_units`, `UNIT_SPECS`; [viewport/worker_client.gd](../viewport/worker_client.gd):`dispatch_reply`; [viewport/measure_box.gd](../viewport/measure_box.gd):`on_set_units_reply`.

### `flush`, `bye`, `quit`

| Command | Request fields | Success reply | Effects |
|---|---|---|---|
| `flush` | `cmd`, `seq?`, `model?` | `cmd: "flush"`, `seq` (or null), the save lists | Attempts all pending saves across all clients (only `model`'s, when given: closing a window); connection stays open |
| `bye` | `cmd`, `seq?` | `cmd: "bye"`, `seq` (or null), the save lists | Attempts this connection's pending saves, releases ownership, closes socket |
| `quit` | `cmd`, `seq?` | `cmd: "quit"`, `seq` (or null), `stopped: boolean`, the save lists | With another connected client: false, save and release this connection only; otherwise save all pending and exit serve loop (even when a save failed: the window asked first, I55) |

The save lists: `saved: [{model, rev}]` (the saves this request landed), `failed: [{model, rev, error}]` (the ones it couldn't; `rev` is the revision it tried). `ok` is true only when `failed` is empty; otherwise `error` names each model that couldn't be saved and why.

```json
{"cmd":"flush","seq":5}
{"ok":true,"cmd":"flush","seq":5,"saved":[{"model":"/tmp/chair.FCStd","rev":4}],"failed":[]}
{"cmd":"flush","seq":6,"model":"/tmp/chair.FCStd"}
{"ok":false,"cmd":"flush","seq":6,"saved":[],"failed":[{"model":"/tmp/chair.FCStd","rev":5,"error":"PermissionError: the folder tmp is read-only"}],"error":"couldn't save chair.FCStd: PermissionError: the folder tmp is read-only"}
{"cmd":"bye"}
{"ok":true,"cmd":"bye","seq":null,"saved":[],"failed":[]}
{"cmd":"quit"}
{"ok":true,"cmd":"quit","seq":null,"saved":[],"failed":[],"stopped":true}
```

Each row is an independent request/reply example, not one stream after bye. Save events may precede lifecycle acknowledgements. A save that fails stays pending: the timer's autosave doesn't keep retrying it, but the next sync of that model, flush, bye or quit does, and each failed attempt sends `save_failed`. `quit.stopped` depends on **connections**, including probes, not just owned documents.

Producer: [worker/serve.py](../worker/serve.py):`on_flush`, `on_bye`, `on_quit`, `save_pending`, `let_go`, `release`. Consumer: closing a window (`save_prompts.gd:request_close`, `document.gd:begin_close`) waits for the sync in flight, sends `flush` with its `model`, and closes on an ok answer with the latest revision saved; otherwise it asks Retry / Close without saving / Cancel (I55; no answer in `CLOSE_WAIT_S` asks too). Then [viewport/worker_process.gd](../viewport/worker_process.gd):`shutdown_worker` sends bye for a shared worker (waits up to 4 s) or quit for a private worker (then kills if still running); `document.gd:on_flush_reply` takes flush's answers; [worker/test_serve.py](../worker/test_serve.py) uses flush and checks lifecycle behaviour. `worker_client.gd:dispatch_reply` routes flush replies to `document.gd:on_flush_reply`. It ignores successful bye and quit replies and passes their errors to the status line.

### `saved`, `save_failed`, `save_check`, `outside_save`, `focus` and `export_progress` events

All six are unsolicited, worker → window only; there is no matching request or `seq`.

- `export_progress` (protocol 71, H521): `ok: true`, `cmd: "export_progress"`, `what: "3mf" | "web" | "glb"`, `done`, `total` (boards meshed so far, of all), sent to the window that asked while `export_3mf`, `export_web` or `export_glb` runs, before its reply. The window's status bar shows it as an amber bar.
- `saved`: `ok: true`, `cmd: "saved"`, `model: absolute string`, `rev: integer`, sent only to the owner after successful pending save (drives the viewport's quiet 'Saved' indicator, Q22). A model kept as a Napkin Assembly project (its file is `P/.napkin/P.FCStd`, protocol 78) also carries `project`: `{written: string[], removed: string[], set_aside: string[], ms: number}` (paths relative to the project folder `P`: the part files and the Assembly file the worker wrote from the model after that save, part files it removed, and files changed outside Napkin it moved to `P/.napkin/set aside/` before writing), or `{error: string}` when writing them failed; the model itself is saved either way ([worker/project_files.py](../worker/project_files.py):`write_project`).

```json
{"ok":true,"cmd":"saved","model":"/tmp/chair.FCStd","rev":4}
```

- `save_failed`: `ok: false`, `cmd: "save_failed"`, `model`, `rev` (the revision it tried; the session's own revision doesn't move, so the retry saves that one) and `error` (`ExceptionType: message`; a read-only folder says so), sent to the owner after each failed attempt; the window shows "Couldn't save: <message>" until a `saved`.

```json
{"ok":false,"cmd":"save_failed","model":"/tmp/chair.FCStd","rev":5,"error":"PermissionError: the folder tmp is read-only"}
```

- `save_check` (protocol 33, H281): `ok` (true when the file reopens the same), `cmd: "save_check"`, `model`, `rev` (the save checked), `differences` (strings: missing or extra objects, a volume or bounding box past `worker/save_check.py`'s tolerances, the file's sha256 not the one saved, or the file not reopening) and `ms` (the check's own time or null if unavailable). The worker checks each model's newest save in a separate background freecadcmd (`worker/save_check.py`, `taskpolicy -b`) once nothing has come from any window for `SERVE_SAVE_CHECK_IDLE_S`, nothing is waiting to be saved and the 1-minute load average is below `SERVE_SAVE_CHECK_LOAD` of the cores; any message from a window, or a newer save of that model, stops it until the next pause. Each save is checked once; a check of a model held for an outside save sends nothing. The window shows a difference in the save indicator ("Couldn't save: …" until the next `saved`) and appends it to `user://mismatches.jsonl` (kind `save`); a pass shows nothing.

```json
{"ok":false,"cmd":"save_check","model":"/tmp/chair.FCStd","rev":4,"differences":["Body001's volume 180000 mm³ reopened as 90000 mm³"],"ms":3869.3}
```

- `outside_save`: `ok: true`, `cmd: "outside_save"`, `model`, `rev` (the file's NapkinRev or null), `unsaved: boolean` (actions not yet on disk). Every `WATCH_S` seconds the worker stats each open model's file; a change that holds still for one look and isn't our own bytes is FreeCAD's save (each save also looks just before writing, A36, T64). The worker holds the model (no autosave writes over the file) until the window sends `reload` or `keep_mine`.

```json
{"ok":true,"cmd":"outside_save","model":"/tmp/chair.FCStd","rev":4,"unsaved":true}
```

- `focus`: `ok: true`, `cmd: "focus"`, `model: absolute string`, sent to the existing owner when another connection's **open** is refused. Sync/inspection ownership errors do not send focus. The owner foregrounds its window; the refusing reply goes to the second connection.

```json
{"ok":true,"cmd":"focus","model":"/tmp/chair.FCStd"}
```

Producer/consumer: [worker/serve.py](../worker/serve.py):`save_pending`, `Worker.hold`, `Worker.handle`; [viewport/worker_client.gd](../viewport/worker_client.gd):`dispatch_reply`; [viewport/model_files.gd](../viewport/model_files.gd):`on_open_reply`; [viewport/document.gd](../viewport/document.gd):`on_saved` (matches normalized model path; monotonically advances saved revision; clears `save_error`), `on_save_failed` (sets `save_error`, the message without the exception's name), `on_save_check` (a difference sets `save_error` and goes to the mismatch log), `on_outside_save`.

### Generic request errors

```json
{"cmd":"unrecognized","seq":6}
{"ok":false,"cmd":"unrecognized","error":"OpError: unknown cmd 'unrecognized'","seq":6}
```

Envelope: `ok: false`, `cmd: string | null`, `error: string` (`ExceptionType: message`), `seq: echoed value | null`. Invalid JSON can yield null cmd/seq. Inspection additionally echoes `request_id`. The special `already_open` refusal and evaluator errors have their own envelopes above. Unknown commands fail rather than being ignored. No standalone `saved`, `focus`, `property_edit`, undo or redo command exists; the latter edits are represented by changing the desired operation list.

Producer/consumer: [worker/serve.py](../worker/serve.py):`Worker.handle`, `error_reply`; [worker/length_input.py](../worker/length_input.py):`handle`; [viewport/worker_client.gd](../viewport/worker_client.gd):`dispatch_reply`; [viewport/document.gd](../viewport/document.gd):`on_sync_reply`.

## Operation payloads (`oplog/0.1`)

All Ops have `id: string` and `type: string`; IDs are journal identities and should be stable/unique within the sequence. New IDs are `<prefix><serial>_<32 lowercase hex>` (128 random bits), e.g. `b3_0123…cdef`; the worker refuses a sync whose new-style ID is created twice or changes owner (`ID collision`); an ID reserved with no owner yet (an undone action that never reached the worker) is claimed by the first op that creates it, and old serial IDs (`b3`, `pp7`) are accepted as they always were. Displays show the serial part only (`Board 3`, `pp7`). The worker canonicalizes numbers to 9 decimal places for prefix comparison (18 equals 18.0). Accepted model edits run in native transactions. Guide operations only change the journal. Ops with a contract (collected from the worker handlers by `worker/op_contracts.py`) are checked against it first (`<type>: missing <field>`, `<type>: unknown field <field>`, `<type>: <field> must be <kind>`, `<type>: <field> must be at least <min>`); ops without a contract run as before and ignore unknown fields. Source dispatch: [worker/model.py](../worker/model.py):`Model.HANDLERS`, `apply`.

FaceRef = `{body: string, normal: Vec3, point: Vec3}`: world face identified geometrically, never FreeCAD face number. Plane = `{normal: Vec3, origin: Vec3, xdir?: Vec3}` or `{on: FaceRef, xdir?: Vec3}`. Normal/direction inputs are normalized; plane xdir is projected into its plane. Without xdir, horizontal planes use world X, others use world Z cross normal; y = normal cross x. Source: [worker/model.py](../worker/model.py):`resolve_face`, `plane_from`.

| Type | Fields beyond id/type | Source |
|---|---|---|
| `rect` | `plane: Plane`, `size: [number,number]` positive mm, `corner?: [number,number] = [0,0]` plane-local mm, `x?: [number,number,number]` optional first-edge direction projected orthogonal to `n` (Rotated Rectangle, omitted for axis-aligned rects) | [push.py](../worker/push.py):`PushActions.op_rect` |
| `circle` | `plane: Plane`, `radius: number` finite, at least 0.001 mm; `center?: [number,number] = [0,0]` plane-local mm. Native fully constrained sketch circle; shares the profile namespace (`RectId`) with rectangles. Viewport allocates `r` IDs for both. | [circle.py](../worker/circle.py):`CircleActions.op_circle` |
| `polygon` | `plane: Plane`, `radius: number` finite circumradius, at least 0.001 mm; `sides: integer` 3 to 64; `x?: [number,number,number]` direction from the centre to the first corner (projected into the plane, sent unrounded; omitted: the plane's x); `center?: [number,number] = [0,0]` plane-local mm. Native constrained sketch (`SSRole = polygon-profile`); shares the profile namespace (`RectId`); the viewport allocates `r` IDs. | [polygon.py](../worker/polygon.py):`PolygonActions.op_polygon` |
| `line` | `plane: Plane` (the drawing's plane; the start point is its origin), `end: [x,y,z]` world mm; `outline?: [[x,y,z], ...]` ordered world-mm polygon with no repeated final vertex, on the segment that closes a loop (makes a line profile with this op's id as `RectId`); `snap_start?: boolean`, `snap_end?: boolean` keep a snap to existing geometry across the 0.1 mm gap between native-edge and face tessellations (unsnapped ends keep 0.001 mm). Points are projected onto the plane. Changes no solid. Viewport allocates `r` IDs. | [line.py](../worker/line.py):`LineActions.op_line` |
| `arc` | `plane: Plane` as `line` (the start point is its origin, or `on` a face), `mid: [x,y,z]` (a point on the arc halfway along) and `end: [x,y,z]` world mm, on the plane; `snap_start?: boolean`, `snap_end?: boolean` as `line`. One circular arc through the three points; refused if a point is non-finite or off the plane, two coincide, or they are collinear. Changes no solid; Push/Pull regions name it in `region.lines` like a line. Viewport allocates `r` IDs (protocol 10). | [arc.py](../worker/arc.py):`ArcActions.op_arc` |
| `curve` | `plane: Plane` as `line` (its origin, or `on` a face, is the first pole), `poles: [[x,y,z], ...]` world mm, on the plane, at least four, none repeating next to each other (the first and last may meet: a closed curve); `snap_start?: boolean`, `snap_end?: boolean` as `line`. One cubic B-spline (degree 3, clamped, uniform knots: FreeCAD Sketcher's B-spline by control points) through the first and last pole, pulled by the others, Block-constrained in a sketch in `Lines` with its poles exposed. Changes no solid; Push/Pull regions name it in `region.lines` like a line. Viewport allocates `r` IDs (protocol 48, H363). | [curve.py](../worker/curve.py):`CurveActions.op_curve` |
| `guide` | `point: Vec3` world mm; `direction?: Vec3` unit vector along a guide line. Omit it for a guide point. | [guide.py](../worker/guide.py):`GuideActions.op_guide` |
| `delete_guides` | No fields. Clears all earlier guides. | [guide.py](../worker/guide.py):`GuideActions.op_delete_guides` |
| `new_board` | `target: {rect: string}` (rectangle, circle, polygon or line profile ID) or `{face: FaceRef}` with `region` or `{region: {outline, holes, normal, lines}}`, `distance: number` nonzero signed mm along normal, `body: string` (BodyId to create); `assembly?: string` new board's assembly; `support?: string` source BodyId for a separate piece attached to the drawn face (A61); `group?: string` a new AssemblyId holding the board the shape was drawn on and the new board (A49: pulling a shape off a face; not with `assembly` or `fit`; refused when that board is already in an assembly). With either, a profile pulled off a board's face starts at its corner nearest the assembly's origin (A48; a circle or polygon keeps its centre); `share_piece?: boolean = false` (with `group` or `assembly`, places a separate piece on each linked instance in its own frame); `outside?: boolean = false` (A52: makes one separate piece in the picked row or component frame, without `group`, `assembly` or `share_piece`); `fit?: {target_body: string, face: {normal: Vec3, point: Vec3}, fit_mode?: integer = 0}` (fit the new board's extrusion axis to another board's face in the same gesture, I74, I75). `to_face?: {normal, point, body: string, factor?: number}` (since protocol 76, T345: a separate piece whose end goes `factor` of the way to the face of the board `body` names and stays tied there, like `push_pull.to_face`; not with `fit`, `outside`, `group` or `share_piece`). Viewport allocates `nb` IDs (and `b` IDs). | [model.py](../worker/model.py):`Model.op_new_board`; [push.py](../worker/push.py):`PushActions._new_board_op` |
| `resize_stock` | `target: {face: FaceRef}`, `distance: number` nonzero signed mm along normal. Resizes an ordinary unfitted rectangular stock face directly (`plane_fit.resize_face`, falling back to a boolean pad/cut if an expression drives that dimension). Viewport allocates `rs` IDs (protocol 23). | [model.py](../worker/model.py):`Model.op_resize_stock`; [push.py](../worker/push.py):`PushActions._resize_stock_op` |
| `push_pull` | `target: {rect: string}` (rectangle, circle, polygon or line profile ID on an existing board) or `{face: FaceRef}`, optionally with a `region` with `{outline, holes, normal, lines}` (a drawn cell: full-precision world-mm points, the saved line ids that bound it; must fit that source; the worker validates coplanarity, simple outlines, holes, normal, containment and the line references), `distance: number` nonzero signed mm along normal; `outside?: boolean = false` (A52/A57: stack one native cut or join on the picked row or component, with a PartDesign feature after a LinearPattern or a Part feature over a Draft row or standalone component); `through?: boolean = false` for negative cuts; `to_face?: {normal: Vec3, point: Vec3, body?: string, factor?: number}` (world mm, the face the end goes to and stays on: an earlier pocket's floor on the same board, tied by expression; or, since protocol 75 (H600, T334), the face of the board `body` names, for a pull (`distance > 0`) or a blind cut, tied there and only there: by a native Length expression where the target is plain stock, otherwise set by the worker after each edit; a named board the end doesn't lie on, or a face that isn't square to the pull, makes a plain measurement; a tie that would loop back is refused with `This tie would create a cycle`; without `body`, old journals keep the earlier search for one coplanar board; never with `through`, else `to_face is only for a pull or a blind cut`; its `factor` (since protocol 76, T345: the share of the way to that face, above 0 and at most 1, needs `body`; Properties shows the Length as a linked cell, where ÷3 changes the share and a plain number breaks the link; the window sends it when ÷N is typed while the end is on another board's face); since protocol 12 the window sends it on a pointer cut snapped to a face behind (`push_tool.gd` `_finish_push` → `commit_push`): the starting face's normal and the point straight behind the grab at the cut's depth; only on a rectangle, circle or region target on a board, never for a typed distance, I40); `reach?: string[]` (since protocol 52, I103: boards a negative cut may reach, filtered to those the finite sweep intersects; the window sends the selected boards when any are selected, else every board of the outermost group under the current context holding the drawn-on board, nested groups included; omitted on loose boards and old files, keeping legacy scope). Truthiness checks refuse obsolete `body?: string`, `edge_fit?: object` and `resize_stock?: boolean` modes. Use `new_board`, `fit` and `resize_stock`. Saved examples can include `note?: string`. | [push.py](../worker/push.py):`PushActions.op_push_pull` |
| `loft` | `sections: [{rect: string} or {face: FaceRef}]` (two or more, in order; or one when `apex` is given), `apex?: Vec3` (world-space apex point for a single-section loft to a point, T294), `cut?: boolean = false` (with `apex`, builds a PartDesign SubtractiveLoft dimple into the board the drawing is on), `ruled?: boolean = false`, `body?: string` (new BodyId when the first section is not on a board). Builds a native PartDesign AdditiveLoft (or SubtractiveLoft with `apex` + `cut`) in the section's Body when on a board, else a new Body; drawing sections and apexes stay live Sketcher sketches inside the Body (`MapMode = "Deactivated"`). Refuses duplicate, coplanar, or crossing sections, an apex on the drawing's plane, a cut that goes through the board or on a loose drawing, and faces of a LinearPattern/PolarPattern row host. Viewport allocates `lf` IDs (protocol 53; `apex`/`cut` protocol 55). | [loft.py](../worker/loft.py):`LoftActions.op_loft` |
| `sweep` | `profile: {rect: string}`, `path: string[]` (line, arc, and curve drawing IDs joining end to end within 0.001 mm), `body?: string` (new BodyId when the profile is not on a board's face). Builds a native PartDesign AdditivePipe with the path's live edges as the spine (via a SubShapeBinder, bridging snapping gaps up to 0.001 mm), in the profile's board when on a face, else a new Body. Refuses paths not starting on the profile's plane, gaps over 0.001 mm, tight bends, or invalid solids. Viewport allocates `sw` IDs (protocol 54). | [loft.py](../worker/loft.py):`LoftActions.op_sweep` |
| `move` | `targets?: string[]` (required for board or drawing moves), `vector: Vec3`; `copy?: boolean = false`, `count?: integer = 1` copies excluding original, `divide?: boolean = false` distributes copies across vector instead of repeating vector; `new_ids?: string[]` consumed target-by-target, then copy-by-copy (fallback `<target>_<i+1>` for i starting 1); `selection?: boolean`, `detach?: boolean`; `groups?: {old AssemblyId: new AssemblyId or string[]}` for whole-assembly copies; `cut?: {body, op}` selects a cutter instead of targets; saved examples can include `note?: string` | [move.py](../worker/move.py):`MoveActions.op_move`, `move_selection` |
| `move` with cut | additionally `cut: {body: string, op: string}` selects a rectangular cutter/row; same vector/copy/count/divide fields; targets may be empty; new_ids unused for cutter arrays | [move.py](../worker/move.py):`MoveActions.move_cut` (called by `op_move`) |
| `set_board_tip` | `body: string`, `step: integer` (1-based among the board's shape steps, `summary.steps`; past either end means the first or last), `prev_step?: integer` (the step a coalesced scrub began at; the window's, the worker ignores it). Sets the board's Body `Tip` (its shared definition's, for a linked copy: every copy follows) to that step's feature and recomputes; the later steps stay in the Body, and a file saved now reopens at this step (William, T312 Q2). While a board is back, a later step FreeCAD can't build doesn't refuse the action that broke it (`Model.past_tip`); going forward over it is refused: `Step 3 of Board 1, Round edges, no longer fits the earlier change (...)`. New features go in after `Tip`, before the later steps (FreeCAD's own insertion, Q1). Stations and mirrors step their shared definition. A native pattern keeps its downstream features and repeats the selected input. The window coalesces consecutive scrubs of one board into one op (`Document.scrub_board`, Q4). Viewport allocates `st` IDs (protocol 57, H408). | [model.py](../worker/model.py):`Model.op_set_board_tip` |
| `board_apply_step` | `body: string`, `at: integer` (the step the board shows when you apply: it goes there first, so the window can fold the clicks before it into this op when you leave the board, U06), `step: integer` (a later, grey step of `summary.steps`), `ops: Op[]` (that step's `ops`, as listed), `prev_step?: integer` (the step shown before this op; the window's, the worker ignores it). Applies just that step on the board as it is shown at `at` (T323 stage 2, right-click > Apply just this step): the original step leaves the Body (the chain stays the one a person would build, G14), then `ops` run again at `Tip` with fresh IDs `<this id>.<n>` (references among them renamed alike), their faces and edges found again by geometry, so the step lands as step `at + 1`, shown, and the steps between stay grey. The window allocates `ap` IDs. Refused with the reason, leaving nothing (one transaction): `Step 4 of Board 1, Rectangle cut, can't go on the board as it is now: <the op's own reason>` (its face or edge is gone), or `..., changes nothing on the board as it is now` (volume unchanged); also refused when `step` isn't later than `at`, or `ops` doesn't hold the ops the step records. One op, one undo step (protocol 61, H446). | [board_steps.py](../worker/board_steps.py):`BoardStepsActions.op_board_apply_step` |
| `rotate` | `targets: string[]` (boards, drawings, assemblies; as `move`), `centre: Vec3` world mm (a point on the axis), `axis: Vec3` (any length, not zero), `angle: number` degrees, counter-clockwise when the axis points at you (right-hand rule); `copy?: boolean = false` (one linked copy, `move`'s copy by zero, then the copy turns), `count?: int = 1` (with `copy`, polar copies), `divide?: boolean = false` (with `copy`, evenly within `angle`), `new_ids?: string[]` (with `copy`, in target-then-angle order), `groups?: {AssemblyId: AssemblyId or string[]}` (with `copy`, as `move`), `detach?: boolean = false` (inside an entered row: the station leaves first, I32; otherwise a row member turns its whole row, its LinearPattern/PolarPattern Body or Draft array). Single plain boards with `count > 1` become a PartDesign PolarPattern in their Body (falling back to a Draft `PolarArray` of Links if copies overlap); components and Links become a Draft `PolarArray` of Links. A live fit follows; refused with a reason: a mirror, an older holder row turned whole, a turn after which a fit can't reach its face, `copy` with drawings. Viewport allocates `rt` IDs. | [rotate.py](../worker/rotate.py):`RotateActions.op_rotate` |
| `mirror` | `targets: string[]`, `plane: {point: Vec3, normal: Vec3}`, `replace?: boolean = false`, `new_ids?: string[]` (fallback `<target>_m`), `group?: string` mirror assembly ID if originals ungrouped; replacement retains original BodyId | [mirror.py](../worker/mirror.py):`MirrorActions.op_mirror` |
| `make_component` | `body: string`, `name: string` | [move.py](../worker/move.py):`MoveActions.op_make_component` |
| `detach` | `targets: string[]`; detach clears array membership | [move.py](../worker/move.py):`MoveActions.op_detach` |
| `array_number` | `body: string` the row's first board, `row: string` the id of the `move` that made the row, `number: integer` boards in the row (at least 1); `new_ids?: string[]` for the copies added at the end (fallback `<body>_<i+1>`). Fewer deletes the last copies as `delete` would (made unique or not); a row made with /N keeps its Span and works its Offset out again, one made with Nx keeps its Offset and its Span follows (H292) | [move.py](../worker/move.py):`MoveActions.op_array_number` |
| `make_unique` | `targets: string[]`; deep-copies shared definition | [move.py](../worker/move.py):`MoveActions.op_make_unique` |
| `make_assembly` | `targets: string[]`, `new_id: string`, `name?: string = new_id`, `box?: boolean = false` (choose the member with the corner closest to the origin; otherwise use the first target) | [assembly.py](../worker/assembly.py):`AssemblyActions.op_make_assembly` |
| `ungroup` | `targets: string[]` boards that leave their assembly (H293, T238); a board in a row takes its whole row with it. Nothing moves in the world: positions stop following the assembly. An assembly left with one member or none is removed and that member leaves too; a pulled piece (`SSPulledFrom`) that leaves starts at its drawing's corner nearest the model's origin (A48). A board outside any assembly, or in a mirror group (`"a mirror group stays together: delete the mirror instead"`), aborts the whole action | [assembly.py](../worker/assembly.py):`AssemblyActions.op_ungroup` |
| `fillet` | `targets: EdgeRef[]` (at least one), `radius: number` mm, at least 0.001. EdgeRef = `{body: string, a: Vec3, b: Vec3}`: two world-mm points on one edge of that board (the window sends a feature segment's ends; a curved edge's piece names the whole edge). The tool expands a picked face or board to its edges before sending. Each edge is found again from its points every time the op is applied, in the board's current solid (A03, never FreeCAD's edge number); one PartDesign Fillet per Body (labelled `Fillet <r> mm`, `SSOp`), all in one transaction. A linked copy's edges round its definition (every copy follows), a mirror's its source. An edge no longer there (`an edge to round isn't on Board N any more`), an older App Part board, or a radius FreeCAD can't make (`can't round 4 edges of Board N at 30 mm: the face beside them is only 18 mm across`, or `...their roundings run into each other...`) aborts the whole action (H310, I94) | [fillet.py](../worker/fillet.py):`FilletActions.op_fillet` |
| `chamfer` | `targets: EdgeRef[]` (as `fillet`), `size?: number` mm, at least 0.001 (the distance on the reference face, required except for kind `point`), `kind?: string` (`equal` default, `distances`, `angle`, `point`), `size2?: number` (kind `distances`: the distance on the other face, mm; kind `angle`: degrees from the reference face, over 0 and under 90; required for both), `flip?: bool` (default false: `size` goes on the other face). The reference face of an edge is the one whose outward normal has the larger (z, y, x): the top face of a top edge, the left face of a vertical edge on the left, the right face on the right; the worker works it out from the geometry and sets FreeCAD's FlipDirection per edge (FreeCAD's own face order differs from edge to edge), so edges needing opposite flips make two PartDesign Chamfers in one transaction. One PartDesign Chamfer per Body (labelled `Chamfer 5 x 10 mm`, `SSOp`); edges are found as `fillet` finds them, linked copies and mirrors the same way. Kind `point` takes one straight convex edge between two planar faces with parallel borders: it uses the full width of the narrower face for both setbacks, with an editable triangular Sketch and Pocket if the native Chamfer stops short. An edge no longer there, an angle out of range, or distances FreeCAD cannot make abort the whole action. A refusal reports the largest smaller size FreeCAD verified when it finds one (H356, I98, H522) | [fillet.py](../worker/fillet.py):`FilletActions.op_chamfer` |
| `hole` | `face: FaceRef` (the board face drilled into), `center: Vec3` world mm on that face, `diameter: number` mm; `depth_type?: string` (`through` default: FreeCAD's ThroughAll, so it stays through when the board thickens; `blind`: flat bottom), `depth?: number` mm (blind: from the face), `cut_type?: string` (`plain` default, `countersink`: the cone running from `cut_diameter` at the face down to the hole at `cut_angle`; `counterbore`: a step `cut_diameter` wide and `cut_depth` deep), `cut_diameter?: number` mm, `cut_depth?: number` mm, `cut_angle?: number` (included degrees, 1 to 179), `preset?: string` (the strip's name, `#8`, or empty / `Custom`). One placed sketch with one `Part.Point` (`MapMode = Deactivated`) and one PartDesign Hole (`ThreadType = None`, `ModelThread = False`, `HoleCutCustomValues = True`) in the board's Body, labelled `Screw hole #8` / `Hole 6 mm` and `... sketch` (`SSOp`); drilled along minus the face's normal. A linked copy's hole goes into its definition, a mirror's into its source; trailing fillets and chamfers stay on top (H394), a row host's hole goes in before its LinearPattern. Refused: a centre off the face (`the hole's centre isn't on that face of Board N`), an unknown board, a cut no wider than the hole, a counterbore with no depth, a blind cut as deep as the hole, a hole that removes nothing. The presets come from `hello`'s `holes` (`worker/hole.py` `HOLE_PRESETS`: `screws` [{name, clearance, head}], `angles`, `counterbore_depth`, `custom_diameter`, `blind_depth`, `default`). Viewport allocates `hl` IDs (H414, T311) | [hole.py](../worker/hole.py):`HoleActions.op_hole` |
| `profile_cut` | `face: FaceRef` (the reference face: the flat face the router's base rides, `{body, normal, point}`, found by geometry), `targets?: EdgeRef[]` (edges of that face as `fillet`; none = the face's whole outline), `profile: {name, segments?}` (the open curve from (1, 0) on the reference face to (0, 1) on the side face in the unit square, x along the reference face, y into the board (cut) or out of it (add): `{"line": [[x, y], [x, y]]}` or `{"arc": {"c": [x, y], "r", "a0", "a1"}}` in degrees counter-clockwise, or `{"spline": {"poles": [[x, y], ...]}}` (a cubic B-spline by at least four control points, clamped, uniform knots, FreeCAD Sketcher's BSplineCurve); no `segments` = the preset `name`: cove, ogee, roman ogee, bead, roundover; the op's own segments are the copy that keeps a model self-contained), `size?: number` mm, at least 0.01 (scales the curve uniformly, circles stay exact) or `width?: number` and `depth?: number` (stretch it; both needed without `size`), `flip?: bool` (ride the other face beside the edges; they must all meet one other flat face). One PartDesign SubtractivePipe (cut) or AdditivePipe (add) per Body in the op's one transaction, sketch placed from geometry (MapMode Deactivated, Mode Binormal along the reference face's normal, Right corner), labelled `Cut cove 8 mm`, `SSOp`. An outside edge takes `profile_cut` with the cutter reaching past a side face that leans away (no lip); an inside (concave) edge takes `profile_cut` as a router bit with a bottom bearing (the profile cuts into the reference face up to the wall, the wall untouched) or `profile_add` (moulding; the preset's curve turned to face the room, so a cove stays a cove). Refused, leaving nothing behind: an edge not on the face, mixed outside and inside edges, `profile_add` on an outside edge, a depth that cuts through the board, a curve tighter than the profile is wide, a result that isn't one valid solid (the Shape is checked, not just the feature), all saying which edge (H360, I98) | [profiles.py](../worker/profiles.py):`ProfileActions.op_profile_cut` |
| `profile_add` | `face: FaceRef`, `targets?: EdgeRef[]`, `profile: object`, `size?: number`, `width?: number`, `depth?: number`, `flip?: bool`, all as `profile_cut`; fills an inside corner with moulding (AdditivePipe) instead of cutting; refused on an outside edge (H360, I98) | [profiles.py](../worker/profiles.py):`ProfileActions.op_profile_add` |
| `solid` | `kind: string` (union, subtract, intersect, trim), `targets: string[]` (at least two distinct board IDs in pick order), `inside?: bool` (default false). Union and Intersect keep the first board's ID, material and grain. Subtract uses the first board as the tool and consumes it. Trim retains it. The receiving boards keep their IDs in both cutting modes. A disjoint Union makes a component with the input boards. Empty intersections and invalid solids reject the entire action. A Body Boolean handles a single solid in one Body. Part Boolean features handle row or component scopes and Trim. Inside an entered repeating component, the edit applies to its definition. From outside, a cut on a row stacks over the row in its frame. One undo transaction (I95, A52, H311). | [solid_tools.py](../worker/solid_tools.py):`SolidActions.op_solid` |
| `set_material` | `targets: string[]`, `material: string` library key (empty clears); linked definitions share material | [paint.py](../worker/paint.py):`PaintActions.op_set_material` |
| `turn_grain` | `targets: string[]`; toggles definition's longest/middle axis, including linked siblings | [paint.py](../worker/paint.py):`PaintActions.op_turn_grain` |
| `hide` | `targets: string[]`, `hidden?: boolean = true` | [visibility.py](../worker/visibility.py):`VisibilityActions.op_hide` |
| `delete` | `targets: string[]`, deduplicated; invalid target aborts whole action; preserves definitions still needed by survivors | [deletion.py](../worker/deletion.py):`DeleteActions.op_delete` |
| `rename` | `kind: "board" or "drawing" or "component" or "assembly" or "row"`, `object_id: string` (the corresponding ID from inspection), `label: string`. Saves the given name on the native Label. Clearing the field restores the description. | [naming.py](../worker/naming.py):`NamingActions.op_rename` |
| `property_edit` | `body: string`, `object: string` native name, `property: string` native path, `value: any` (converted to text), `mode: "value"` or `"expression"`; `expected?: {value: string, expression: string}` guards stale forms; `default_unit?: mm, cm, m, in or ft` is the unit a bare number in a value-mode length is read in (absent: mm); `tape?: {a: TapeEnd, b: TapeEnd, along?: Vec3, along_body?: string, factor?: number}` (since protocol 77: a length cell takes a live tape measurement instead of `value`; `TapeEnd` is `{point: Vec3, body?: string}` in world mm, the board the point was picked on; `along` gives the parallel distance the tape shows from an edge or on an axis lock, else the straight distance; `along_body` names the board an edge or face normal was taken on, so the direction turns with it (an axis lock sends none and stays a world direction); `factor` the share, any number but 0. Each end is kept against its board's box: a corner, middle or side snaps to that share of the size, anything else keeps its mm from the near side, so it follows the board as it moves and resizes; an end with no board stays put. The worker stores the two ends in a new FreeCAD VarSet object named TapeLink and sets the cell's expression to `TapeLinkN.Distance * TapeLinkN.Share`, re-measuring after every edit. Refused: a link that measures the board it sets or one that follows it (`This tape link would loop back...`), a reading that would make a size zero or less, ÷0, and a cell that isn't a length. On a tape-linked cell ÷N or /N (any N but 0) changes the share; a plain value breaks the link, and so does another op that changes the value itself (a pull on the linked end, a move along a linked position; a move that takes the measured boards along keeps it); an expression that works out to an area or volume is refused for a length; deleting a board an end is on breaks it too (the cell keeps its last value, a broken `tape` tie tells the window to play the breaking-link animation)) | [object_properties.py](../worker/object_properties.py):`apply`; [model.py](../worker/model.py):`Model.op_property_edit` |
| `fit` | `body: string`, `target_body: string`, `axis: integer 0..2`, `face: {normal: Vec3, point: Vec3}` (world mm, resolved against the target's `planar_faces` by `apply`, I75; the worker keeps it by geometry), `fit_mode: integer 0..2`, `reverse?: boolean = false` (sent by the Properties panel and, since protocol 20, by Push/Pull when fitting a face to another board's edge) | [plane_fit.py](../worker/plane_fit.py):`apply`; [model.py](../worker/model.py):`Model.op_fit` |
| `unfit` | `body: string`, `axis: integer` matching existing fit, `value: string` positive length, `default_unit?: "mm"|"cm"|"m"|"in"|"ft"` for a bare number (absent: mm); restores plain stock and detaches fit | [plane_fit.py](../worker/plane_fit.py):`replace`, `_restore`; [model.py](../worker/model.py):`Model.op_unfit` |

Plane-fit faces: 0 Left, 1 Right, 2 Front, 3 Back, 4 Bottom, 5 Top in **target stock-local axes**. Modes: 0 Butt to plane, 1 Slice at plane, 2 Fully reach plane. Axis 0/1/2 denotes source stock length/width/extrusion axis, not necessarily world X/Y/Z. Selection moves resolve shared sources once; assembly rows are currently refused. Handler rejection is conveyed through OpStatus, not a separate command. Files saved with pre-split ops must be updated once with `tools/UPDATE_OLD_FILES.py` before opening.

Example minimal board op list:

```json
[{"id":"r1","type":"rect","plane":{"normal":[0,0,1],"origin":[0,0,0]},"size":[400,300]},
 {"id":"nb1","type":"new_board","target":{"rect":"r1"},"distance":18,"body":"b1"}]
```

Other representative payloads:

```json
[{"id":"mv1","type":"move","targets":["b1"],"vector":[0,0,100],"copy":true,"new_ids":["b2"]},
 {"id":"m1","type":"mirror","targets":["b1"],"plane":{"point":[600,0,0],"normal":[1,0,0]},"new_ids":["b3"]},
 {"id":"pr1","type":"property_edit","body":"b1","object":"Plane","property":"Length","value":"450mm","mode":"value"}]
```

`Model.HANDLERS` (the `op_*` methods) and each `op_*` implementation are the authoritative operation schema; there is no separate typed protocol definition.

### Notes on selection ops

`move` with `selection: true`, `targets: [BodyId, ...]`, `vector`, optional `copy`, `count`, `divide`, `new_ids` and `detach` is one native transaction. A move accepts stand-alone drawing op IDs alongside BodyIds for translation. A move resolves shared array/mirror sources once through the assembly motion algebra; inside an array, selected copies detach before motion. Copy uses source-major new IDs, one per source per offset. `mirror` uses several BodyIds and the existing plane/replace/new_ids schema. Drafts and confirmation waves contain each affected board. Retyping a multi-copy count/span retains its full target set. A copy that includes every member of an assembly carries `groups: {old AssemblyId: new AssemblyId}` for a single copy, or `groups: {old AssemblyId: [new AssemblyId, ...]}` for a row (T58, I52); group ids are ordered by offset while board ids remain source-major. Each copied assembly has its own group of linked boards. The worker still reads the single-string form in existing journals.

`delete` removes the selected boards and stand-alone drawings in one transaction. `targets` may contain BodyIds and drawing op IDs. Surviving array and component instances can be promoted to original (I46).

### Notes on fits, pocket-floor ties and hide

- `new_board.fit` carries `{target_body, face, fit_mode}` (`0` Butt / `1` Slice / `2` Fully reach; absent = Butt) when a new board is fitted to an edge in the same gesture. `push_pull.to_face` carries `{point, normal}` on a pointer cut whose snap is "face behind", and `{point, normal, body}` (the other board's face, outward normal) when a shape drawn on a board is pulled or cut by pointer to another board's corner, edge, midpoint or face (`_edge_inference`, H600); never on a typed distance, nor with `through`. Typing ÷N (or /N, N ≥ 1) at that moment sends the same `to_face` with `factor: 1/N` and `distance` 1/N of the way (T345); on a separate piece it goes as `new_board.to_face` instead of `fit`.
- `fit` records source and target `BodyId`s, local axis, semantic face and end condition; `unfit` restores the native extrusion with the entered dimension.
- `plane_fit.snapshot()` exports `fitted_end: {face, normal, point}` on fitted boards, and `rectangular: False` with `planar_faces` (point and normal per face; `fitted_end.face` is its index in that list) on non-rectangular/cut boards; `bodies.json` carries `stock_frame` and `hidden`.
- `hide` carries `targets` and `hidden` (one op per Hide/Unhide command).


## Shared files

### Publication and locations

`run_sync` puts the boards in the reply (`result.boards`, H257; a reload reply carries them as top-level `boards`, and a reload request may carry `previous_boards`, the last accepted list, for a replacement worker), and writes changed mesh files and the material library (once per output folder per worker) into outdir before success; it writes `status.json` only when `SERVE_STATUS_FILE=1`, and `views.json` when the sync has `drawing` (`Session.write_views`, TechDraw on a throwaway copy). Save writes `model.glb` into the pending save's outdir and the actual model into its requested path (one file per model; nothing is written beside it). If several syncs coalesce before saving, the latest pending outdir for that model wins. Paths are not a remote transfer mechanism.

JSON outputs use `atomic_json` (`<path>.tmp`, then `os.replace`; `materials.json` the same way in `write_library`). Mesh and GLB also use temp + rename. These individual publications are atomic, not a transaction across all files. `.FCStd` uses `<model>.saving.FCStd` then atomic `os.replace`. Sources: [worker/serve.py](../worker/serve.py):`run_sync`, `Worker.save_pending`; [worker/session.py](../worker/session.py):`atomic_json`, `Session.export`, `save`, `finalize_fcstd`; [worker/export.py](../worker/export.py):`board_mesh_file`, `write_glb`; [worker/materials.py](../worker/materials.py):`write_library`.

### Boards (`result.boards`; `bodies.json` only for tests and drawings)

Since protocol 27 (H257) this list travels in the sync and reload replies, and `viewport/document.gd` keeps the last accepted one; the file `bodies.json` is written only with `SERVE_BOARDS_FILE=1` (recorded-suite comparison, older worker-link tests), for drawing requests and the one-off replay (drawing.py reads it). A JSON array, one entry per live board, including hidden boards and excluding deleted/source/definition objects. Source: [worker/session.py](../worker/session.py):`Session.export`; consumers [viewport/board_view.gd](../viewport/board_view.gd):`show_answer`, `_prepare_boards`, `_build_board`, `apply_sync`, `apply_reload`; [viewport/cuts.gd](../viewport/cuts.gd):`load_cuts`; [viewport/selection.gd](../viewport/selection.gd):`set_boards`.

| Field | Type and meaning |
|---|---|
| `id` | string BodyId |
| `material` | string material key, empty if unassigned |
| `component` | string component name or null; mirrors append `" (mirrored)"` |
| `grain`, `across` | Vec3 world directions, dimensionless, rounded to 6 places |
| `support` | optional BodyId of the board whose face supports this piece (A61) |
| `world_bbox` | `[xmin,ymin,zmin,xmax,ymax,zmax]` world mm |
| `size` | three sorted ascending local extents, mm, rounded to 2 places; not axis-labelled |
| `volume_mm3` | number, world solid volume rounded to 1 place |
| `cuts` | `{op: string, kind: "cut", lo: Vec3, hi: Vec3}[]`, world mm cutter bounds clipped to board bounds where intersecting; one per cutter solid/array copy, rectangular drawn cuts only |
| `stock_frame` | StockFrame or null |
| `mesh` | basename string, resolved as `<outdir>/meshes/<mesh>` |
| `ghost` | basename string or `""` (protocol 57, T312): while the board shows an earlier shape step, its finished shape (the last later step FreeCAD built) in the mesh file format with an empty corners array, resolved like `mesh`; drawn as a faint ghost, never picked |
| `color` | `[r,g,b]` numbers, nominal 0..1 |
| `family` | string shared native definition name, empty unless at least two exported boards share it |
| `array` | string native array holder name or empty |
| `assembly` | string AssemblyId or empty |
| `row` | string row source BodyId or empty |
| `empty_slots` | Vec3[] of translations in mm from this source board to its vacant array slots, empty for other boards |
| `hidden` | boolean |
| `assembly_kind` | `""` for a loose board, `"component"` for a face-pull assembly, `"mirror"` for a mirror group, or `"assembly"` |
| `mirror_plane` | `[]` or `[point: Vec3, normal: Vec3]` world mm/dimensionless. In a nested component, look through in-place flips to the copy's plane. |
| `ties` | `{id, kind, board, point, normal, target_board, target_face: {point, normal}}[]`, live ties on this board (`kind` is `"fit"`, `"pad"`, `"pocket_floor"`, `"pocket_face"`, `"pad_face"` (a pull tied to another board's face, protocol 75) or `"tape"` (a Properties length set from a tape measurement, protocol 77: `board` the board whose value it sets, `point` the middle of the tape, `target_face.point` its far end, `target_board` the board that end is on); world mm/dimensionless, H343) |
| `broken_ties` | same tie objects as `ties`, for ties on this board broken by the latest sync (target cut away, deleted, or detached on purpose; empty on undo or when none broke, H343) |

StockFrame, from [worker/plane_fit.py](../worker/plane_fit.py):`snapshot`: `label: string`, `origin: Vec3` world mm, `axes: [Vec3,Vec3,Vec3]` unit world directions, `sizes: [number,number,number]` local length/width/extrusion mm; `plane: string`, `extrusion: string` native names; `fitted: boolean`, `fit_state?: "live" | "paused" | "detached"` (present when `fitted` is true, I76, I77), `reverse: boolean`, `linked_axis: integer` (-1 when absent, otherwise 0..2), `result: string` display summary, and (protocol 13, when `fitted` is true and `fitted_end()` resolves) `fitted_end: {face: integer (0..5 on rectangular stock; on a non-rectangular board, its index in `planar_faces`), normal: Vec3, point: Vec3}` giving the fitted end's real world outward normal and point. Only supported direct rectangular stock produces this snapshot; unsupported/link/mirror shapes can yield null.

Example entry (board from the minimal ops above):

```json
[{"id":"b1","material":"","component":null,"grain":[1,0,0],"across":[0,1,0],"world_bbox":[0,0,0,400,300,18],"size":[18,300,400],"volume_mm3":2160000,"cuts":[],"fillets":[],"stock_frame":{"label":"Board 1","origin":[0,0,0],"axes":[[1,0,0],[0,1,0],[0,0,1]],"sizes":[400,300,18],"plane":"Plane","extrusion":"Extrusion","fitted":false,"reverse":false,"linked_axis":-1,"result":""},"mesh":"b1-0123456789abcdef.bin","ghost":"","color":[0.82,0.8,0.76],"family":"","array":"","assembly":"","assembly_kind":"","row":"","hidden":false,"mirror_plane":[]}]
```

Labels/native object names and content-derived mesh keys are illustrative. `cuts` is not a full boolean feature history. Source: [worker/export.py](../worker/export.py):`cuts_of`, `component_of`, `material_of`, `material_color`.

### `meshes/<BodyId>-<key>.bin`

`key` is the first 16 SHA-1 hex characters of the file's own bytes, so a board whose geometry is unchanged keeps its name across a reopen, a rebuild or a worker restart (H266). `shape_key` (an in-process geometry/placement identity) only decides whether the worker tessellates again. Files contain **four consecutive arrays**, with no file header, version marker or alignment padding between them:

| Order | Array data |
|---|---|
| 1 | triangle positions: three Vec3 per triangle, clockwise viewed from outside |
| 2 | normals: one dimensionless outward Vec3 per triangle vertex |
| 3 | edge segments: two position Vec3 per segment (curves discretized with 0.1 mm deflection) |
| 4 | corners: FreeCAD topological vertex positions |

Each array: little-endian `uint32 tag = 36` (PackedVector3Array), `uint32 count`, then `count × 3` little-endian float32 components. Byte length `8 + count * 12`. Positions are world Z-up **mm**; normals are dimensionless. Triangles tessellate at 0.1 mm deflection. For example, an array containing `[1,2,3]` begins with hex `24 00 00 00 01 00 00 00 00 00 80 3f 00 00 00 40 00 00 40 40`.

The worker writes only absent file names and removes the previous file tracked for that board/outdir when the name changes. The viewport caches built nodes, so old states need not reread removed files. There is no comprehensive orphan-file cleanup or validation of a supplied mesh's tags/lengths in the consumer. Sources: [worker/export.py](../worker/export.py):`shape_key`, `_pv3`, `board_mesh_file`; [viewport/board_view.gd](../viewport/board_view.gd):`_build_board` (`decode_u32` count and `bytes_to_var`), `_remember_state`.

### `materials.json`

Array of library entries, in species insertion order. Fields: `key: string`, `name: string`, `uuid: string`, `color: [number,number,number]`, `texture: string` JPEG basename, `grain: "u" | "v"` texture grain axis, `size_mm: number` square texture extent, `end_texture: string` JPEG basename, `end_size_mm: number`. Consumer resolves textures in project/bundle `materials/textures`, not relative to outdir. Example entry: `{"key":"white-oak","name":"White Oak","uuid":"9b5e3aa9-aa43-5250-bdc5-2c87fffe21a0","color":[0.809,0.668,0.456],"texture":"Wood022.jpg","grain":"u","size_mm":600,"end_texture":"white-oak_end.jpg","end_size_mm":175}`.

Sources: [worker/materials.py](../worker/materials.py):`library`, `material_uuid`, `write_library`; [worker/session.py](../worker/session.py):`Session.export`; [viewport/appearance.gd](../viewport/appearance.gd):`load_library`, `wood_material`.

### `model.glb`

Binary glTF 2.0 for renders, written at save (not each sync), excluding hidden boards. GLB header: magic `glTF`, version 2, total byte length (little-endian u32). JSON chunk is padded with spaces to 4-byte alignment; nonempty scenes also have a BIN chunk with padded vertex/normal data. Empty model has a JSON-only valid empty scene.

JSON fields written by `write_glb`: `asset: {version: "2.0", generator: "Napkin worker 0.2"}` (generator absent for empty scene), `scene: 0`, `scenes: [{nodes: integer[]}]`, `nodes`, `meshes`, `materials`, `accessors`, `bufferViews`, `buffers`. Each node: `name: BodyId`, `mesh: integer`, `extras: {body_id: string, material: string, component: string|null, grain_zup: Vec3, across_zup: Vec3, state: "confirmed"}`. Grain extras remain **Z-up**, unlike converted vertex geometry.

Each mesh: `name: BodyId`, `primitives: [{attributes: {POSITION: accessor index, NORMAL: accessor index}, material: material index}]`; unindexed triangles, float32 VEC3 accessors (`componentType = 5126`, count = vertex count); POSITION includes min/max. BufferView has buffer 0, byteOffset, byteLength and target 34962; buffers has byteLength. Materials: `name` (key or `"unassigned"`), `pbrMetallicRoughness: {baseColorFactor: [r,g,b,1], metallicFactor: 0, roughnessFactor: 0.8}`; wood materials add `extras: {wood: string, texture: absolute JPEG path, texture_grain_along: string, texture_size_mm: number, end_texture: absolute JPEG path, end_size_mm: number}`. Textures are external metadata, not embedded glTF textures/UVs. Example node: `{"name":"b1","mesh":0,"extras":{"body_id":"b1","material":"","component":null,"grain_zup":[1,0,0],"across_zup":[0,1,0],"state":"confirmed"}}`.

Source: [worker/export.py](../worker/export.py):`mesh_of` (Y-up metres), `write_glb`; [worker/session.py](../worker/session.py):`Session.save`. The viewport consumes per-board mesh files, not this render export.

### Model `.FCStd` and embedded journal (one file per model, 2026-11-27)

The native FreeCAD model is authoritative; its archive includes `Document.xml`, native shape data, `GuiDocument.xml`, and (when an undo floor came from FreeCAD) `NapkinFloor.FCStd`. Saved format changed on 2026-11-27 (A42, now A44): everything the journal holds lives inside the `.FCStd` itself, with nothing written beside the model. `Session.save` increments document Meta `NapkinRev` (string integer), writes `NapkinUnits` (protocol 9, when the model has units; kept on the Session so a rebuild doesn't lose them), and `NapkinJournal` (compact JSON of the journal below: the one op list, with each op's result, A45; files saved before A45 may also hold `NapkinOps`, which opening ignores and the next save removes), saves a copy to `<model>.saving.FCStd`, optionally regenerates TechDraw there, injects `NapkinContentSha256` (a SHA-256 of the zip's contents excluding `GuiDocument.xml`, `NapkinFloor.FCStd`, and `NapkinContentSha256` itself), `GuiDocument.xml`, and `NapkinFloor.FCStd` if needed, then atomically renames `<model>.saving.FCStd` over the model.

`NapkinJournal` fields: `format: "napkin-journal/0.2"` (0.1, before the tree, is still read: its ops open as one path), `rev: integer`, `ops: Op[]`, `status: JournalStatus[]` in corresponding order. JournalStatus has `status: "ok" | "failed"`, `ms: number`, optional `changed: string[] | null`, optional `message: string`; id/type are in the matching op, not duplicated in status.

Optional fields (a journal without them opens as before):

- History and IDs: `reserved_ids` (sorted strings: every ID reserved, kept when ops are undone or dropped) and `id_owners` (`{id: owner}`, which op made each ID, stable across typed amendments).
- Undo floor and outside saves: `floor` (undo stops here: ops before it can't be taken back, A25; kept across saves and sessions), `dropped` (`[{op, after_rev, at}]`: actions an outside save didn't hold).
- Undo copy: `floor_copy` (`{sha256, ops}`: the sha256 of the `NapkinFloor.FCStd` entry inside the zip, a copy of the document as it stood at the undo floor, and the floor it was written at), written only when the floor came from a FreeCAD change. A journal without it reads as no copy: undoing past the floor then needs a rebuild that is refused (`can't undo past the FreeCAD edit: its copy is missing`) rather than one that would drop FreeCAD's change.

- History tree (0.2, H431, U01): `tree`, the paths you left beside the one op list, recorded by the worker alone. `ops` stays the current path,
  so a reader that wants the model's ops (journal_file.py, drawing.py) needs nothing new. Fields: `path` (node IDs of
  `ops[floor:]`, in order; usually each op's own ID), `branches` (`[{id, parent, op}]`, every
  node off the current path, parents before children; `parent` is a node ID, `""` the root at the undo floor),
  `preferred` (`{parent: child}`, redo's choice at each node), `order` (`{parent: [child, ...]}` at forks),
  `labels` (`{node: {board ID: label}}`: what the boards a step named were called when it was made), and `archived` (`[{rev, at, nodes, labels}]`: the whole tree as it stood
  before a FreeCAD edit, A36, one entry per edit, kept and shown but not restorable). Nothing is pruned (G09); size for 500 actions in [probes/H431-journal-size](../probes/H431-journal-size/).

```json
{"format":"napkin-journal/0.2","rev":4,"ops":[],"status":[],"floor":0,"dropped":[],"reserved_ids":[],"id_owners":{},
 "tree":{"path":[],"branches":[],"preferred":{},"order":{},"labels":{},"archived":[]}}
```

On reopen, `NapkinContentSha256` and `NapkinRev == rev` establish that the file is ours (FreeCAD's own save changes `Document.xml`, so `content_sha256` mismatches). Only successful ops are adopted. Missing/wrong-format journal or a mismatched rev/hash marks external; the surviving history becomes an undo floor. Any leftover `<model>.saving.FCStd` from an interrupted save is removed on open. A model with a pre-A42 `<stem>.napkin.json` (or `.floor.FCStd`, `.prev.FCStd`, `.napkin.prev.json`, `.napkin.saving.json`) or a `.shopsketch.json` beside it is refused before anything is read or removed, with the message to run `tools/UPDATE_OLD_FILES.py`, which folds the journal and floor copy into the `.FCStd` as a first save would and removes the side files (A44). Sources: [worker/journal_file.py](../worker/journal_file.py):`JOURNAL_FORMAT`, `read_journal`, the tree helpers; [worker/session.py](../worker/session.py):`content_sha256`, `finalize_fcstd`, `Session.save`, `_open_existing`, `_build_gui_document`.

### `status.json`, `views.json`, startup port file

`status.json` is written only when `SERVE_STATUS_FILE=1` (`tools/fulltest.sh`), never on ordinary edits in the app; it contains exactly the StatusResult inside the latest sync reply, without the outer ok/cmd/seq/wall_ms/outdir fields. Example: `{"oplog":"live","total_ms":0.1,"export_ms":0.8,"how":"nothing","ops":[],"rev":4,"model":"/tmp/chair.FCStd"}`. Source: [worker/serve.py](../worker/serve.py):`run_sync`.

`views.json` is an object `{Front: string, Top: string, Right: string, Iso: string}` containing TechDraw SVG markup, e.g. `{"Front":"<svg>...</svg>","Top":"<svg>...</svg>","Right":"<svg>...</svg>","Iso":"<svg>...</svg>"}`. It is refreshed only by a sync with `drawing`, before its reply; an old file can remain otherwise. Drawing and cut list builds these SVG views on a temporary copy. Export > Plans in FreeCAD keeps its editable page in the model (I106). Sources: [worker/export.py](../worker/export.py):`add_drawing_page`; [worker/session.py](../worker/session.py):`Session.write_views`.

The optional `SERVE_PORT_FILE` is plain decimal text with LF, e.g. `49152\n`, atomically replaced through `.tmp`. The test window reads/deletes it. Sources: [worker/serve.py](../worker/serve.py):`serve`; [viewport/worker_process.gd](../viewport/worker_process.gd):`_await_port_file`.
