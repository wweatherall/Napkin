extends SceneTree
## H935: ⌘S naming/moving a model all-or-nothing, collision rejection (outer, inner, top-level, hidden, outputs),
## durable save confirmation (pending/failed sync & flush, same-path saves), print file menu item, and play-only guard.
## Covers: ModelFiles.is_untitled, ModelFiles.move_model_files, ModelFiles.save_or_name, ModelFiles.rename_model_to,
## Document.begin_save, Commands save/show_print (and play-only removal).

const ModelFiles := preload("res://model_files.gd")
const Document := preload("res://document.gd")
const Status := preload("res://status.gd")
const Commands := preload("res://commands.gd")
const Menus := preload("res://menus.gd")

var passed := 0
var failed := 0


class FakeClient extends RefCounted:
	var connected := true
	var sent: Array = []

	func send(msg: Dictionary) -> void:
		sent.append(msg.duplicate(true))

	func last() -> Dictionary:
		return sent.back() if not sent.is_empty() else {}

	func of_cmd(cmd: String) -> Array:
		return sent.filter(func(m): return m.get("cmd") == cmd)

	func clear() -> void:
		sent.clear()


func check(label: String, ok: bool, detail: Variant = null) -> void:
	if ok:
		passed += 1
	else:
		failed += 1
		printerr("FAIL: %s (%s)" % [label, str(detail)])


func _write(path: String, text: String) -> void:
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var f := FileAccess.open(path, FileAccess.WRITE)
	assert(f != null, "could not write " + path)
	f.store_string(text)
	f.close()


func _make_save_env(model_path: String, is_assembly := false) -> Dictionary:
	var doc := Document.new()
	var client := FakeClient.new()
	doc.client = client
	doc.model_path = model_path
	doc.out_dir = model_path.get_base_dir().path_join("out")
	var st := Status.new()
	st.create_label()
	var files := ModelFiles.new(null, doc, st, null)
	files.assembly = is_assembly
	return {"doc": doc, "client": client, "status": st, "files": files}


func _sync_ok_reply(doc: Document, ids: Array, seq_num: int, rev: int) -> Dictionary:
	var ops_out := []
	for id in ids:
		ops_out.append({"id": id, "type": "rect", "status": "ok"})
	return {"ok": true, "cmd": "sync", "seq": seq_num, "outdir": doc.out_dir,
		"result": {"ops": ops_out, "boards": [], "how": "delta", "rev": rev}}


func _init() -> void:
	var tmp := ProjectSettings.globalize_path("user://test_h935_%d" % Time.get_ticks_usec())
	DirAccess.make_dir_recursive_absolute(tmp)

	# 1. is_untitled detection
	check("Untitled.FCStd is untitled", ModelFiles.is_untitled("/a/b/Untitled.FCStd", false))
	check("Untitled 5.FCStd is untitled", ModelFiles.is_untitled("/a/b/Untitled 5.FCStd", false))
	check("Bracket.FCStd is named", not ModelFiles.is_untitled("/a/b/Bracket.FCStd", false))
	check("Untitled project is untitled", ModelFiles.is_untitled("/a/Untitled 5/.napkin/Untitled 5.FCStd", true))
	check("Bracket project is named", not ModelFiles.is_untitled("/a/Bracket/.napkin/Bracket.FCStd", true))

	# 2. naming_a_model_moves_all_of_it_or_nothing (single file)
	var s_old := tmp.path_join("single/Untitled 2.FCStd")
	var s_hid := tmp.path_join("single/.Untitled 2/meta.txt")
	var s_out := tmp.path_join("out_old")
	var s_new := tmp.path_join("single/Widget.FCStd")
	var s_new_out := tmp.path_join("out_new")
	_write(s_old, "model-data")
	_write(s_hid, "hidden-data")
	_write(s_out.path_join("mesh.bin"), "out-data")

	# Rollback when outputs move fails
	var rb := ModelFiles.move_model_files(s_old, s_new, s_out, s_new_out, false, "outputs")
	check("single rollback on outputs failure leaves all originals intact",
		not rb.get("ok", true) and rb.get("error") == "move_failed"
		and FileAccess.file_exists(s_old) and FileAccess.file_exists(s_hid)
		and FileAccess.file_exists(s_out.path_join("mesh.bin"))
		and not FileAccess.file_exists(s_new)
		and not DirAccess.dir_exists_absolute(s_new_out), rb)

	# Already exists: never overwrite existing model file
	var s_taken := tmp.path_join("single/Taken.FCStd")
	_write(s_taken, "existing")
	var ex := ModelFiles.move_model_files(s_old, s_taken, s_out, s_new_out, false)
	check("refuses to overwrite existing model",
		not ex.get("ok", true) and ex.get("error") == "exists"
		and FileAccess.get_file_as_string(s_taken) == "existing"
		and FileAccess.file_exists(s_old), ex)

	# Hidden destination collision (single file): rejects BEFORE moving anything and preserves all contents
	var s_hid_taken := tmp.path_join("single/.HidCollision/keep.txt")
	var s_hid_target := tmp.path_join("single/HidCollision.FCStd")
	_write(s_hid_taken, "precious-hidden")
	var hex := ModelFiles.move_model_files(s_old, s_hid_target, s_out, s_new_out, false)
	check("single hidden destination collision rejected before moving anything and preserves all contents",
		not hex.get("ok", true) and hex.get("error") == "exists"
		and not FileAccess.file_exists(s_hid_target)
		and FileAccess.get_file_as_string(s_old) == "model-data"
		and FileAccess.get_file_as_string(s_hid) == "hidden-data"
		and FileAccess.get_file_as_string(s_hid_taken) == "precious-hidden"
		and FileAccess.get_file_as_string(s_out.path_join("mesh.bin")) == "out-data"
		and not DirAccess.dir_exists_absolute(s_new_out), hex)

	# Outputs destination collision: rejects BEFORE moving anything and preserves all contents
	var s_out_taken := tmp.path_join("out_taken")
	_write(s_out_taken.path_join("keep.bin"), "precious-out")
	var oex := ModelFiles.move_model_files(s_old, s_new, s_out, s_out_taken, false)
	check("outputs destination collision rejected before moving anything and preserves all contents",
		not oex.get("ok", true) and oex.get("error") == "exists"
		and not FileAccess.file_exists(s_new)
		and FileAccess.get_file_as_string(s_old) == "model-data"
		and FileAccess.get_file_as_string(s_hid) == "hidden-data"
		and FileAccess.get_file_as_string(s_out.path_join("mesh.bin")) == "out-data"
		and FileAccess.get_file_as_string(s_out_taken.path_join("keep.bin")) == "precious-out", oex)

	# Missing / unwritable parent folder
	var bad_dir := tmp.path_join("no_such_dir/Widget.FCStd")
	var ro := ModelFiles.move_model_files(s_old, bad_dir, s_out, s_new_out, false)
	check("refuses unwritable/missing destination folder",
		not ro.get("ok", true) and ro.get("error") == "readonly"
		and FileAccess.file_exists(s_old), ro)

	# Successful move (all together)
	var ok_s := ModelFiles.move_model_files(s_old, s_new, s_out, s_new_out, false)
	check("single model, hidden folder and outputs move together",
		ok_s.get("ok", false)
		and not FileAccess.file_exists(s_old)
		and FileAccess.get_file_as_string(s_new) == "model-data"
		and FileAccess.get_file_as_string(tmp.path_join("single/.Widget/meta.txt")) == "hidden-data"
		and FileAccess.get_file_as_string(s_new_out.path_join("mesh.bin")) == "out-data", ok_s)

	# 3. Assembly collisions: top-level and inner destination collisions rejected BEFORE moving anything
	var c_old := tmp.path_join("asm_top_col/Untitled/.napkin/Untitled.FCStd")
	var c_top := tmp.path_join("asm_top_col/Untitled/Untitled.FCStd")
	var c_named := tmp.path_join("asm_top_col/Untitled/Named.FCStd")
	var c_out := tmp.path_join("asm_top_col_out_old")
	var c_new := tmp.path_join("asm_top_col/Named/.napkin/Named.FCStd")
	var c_new_out := tmp.path_join("asm_top_col_out_new")
	_write(c_old, "inner-untitled")
	_write(c_top, "top-untitled")
	_write(c_named, "precious-named-top")
	_write(c_out.path_join("bodies.json"), "out-top")
	var top_col := ModelFiles.move_model_files(c_old, c_new, c_out, c_new_out, true)
	check("assembly top-level Named.FCStd collision rejected before moving anything and preserves all contents",
		not top_col.get("ok", true) and top_col.get("error") == "exists"
		and not DirAccess.dir_exists_absolute(tmp.path_join("asm_top_col/Named"))
		and not DirAccess.dir_exists_absolute(c_new_out)
		and FileAccess.get_file_as_string(c_old) == "inner-untitled"
		and FileAccess.get_file_as_string(c_top) == "top-untitled"
		and FileAccess.get_file_as_string(c_named) == "precious-named-top"
		and FileAccess.get_file_as_string(c_out.path_join("bodies.json")) == "out-top", top_col)

	var i_old := tmp.path_join("asm_inner_col/Untitled/.napkin/Untitled.FCStd")
	var i_named := tmp.path_join("asm_inner_col/Untitled/.napkin/Named.FCStd")
	var i_top := tmp.path_join("asm_inner_col/Untitled/Untitled.FCStd")
	var i_out := tmp.path_join("asm_inner_col_out_old")
	var i_new := tmp.path_join("asm_inner_col/Named/.napkin/Named.FCStd")
	var i_new_out := tmp.path_join("asm_inner_col_out_new")
	_write(i_old, "inner-untitled")
	_write(i_named, "precious-inner-named")
	_write(i_top, "top-untitled")
	_write(i_out.path_join("bodies.json"), "out-inner")
	var inner_col := ModelFiles.move_model_files(i_old, i_new, i_out, i_new_out, true)
	check("assembly inner .napkin/Named.FCStd collision rejected before moving anything and preserves all contents",
		not inner_col.get("ok", true) and inner_col.get("error") == "exists"
		and not DirAccess.dir_exists_absolute(tmp.path_join("asm_inner_col/Named"))
		and not DirAccess.dir_exists_absolute(i_new_out)
		and FileAccess.get_file_as_string(i_old) == "inner-untitled"
		and FileAccess.get_file_as_string(i_named) == "precious-inner-named"
		and FileAccess.get_file_as_string(i_top) == "top-untitled"
		and FileAccess.get_file_as_string(i_out.path_join("bodies.json")) == "out-inner", inner_col)

	# 4. Assembly move + rollback
	var a_old := tmp.path_join("asm/Untitled 5/.napkin/Untitled 5.FCStd")
	var a_top := tmp.path_join("asm/Untitled 5/Untitled 5.FCStd")
	var a_part := tmp.path_join("asm/Untitled 5/parts/b1.FCStd")
	var a_out := tmp.path_join("asm_out_old")
	var a_new := tmp.path_join("asm/Stand/.napkin/Stand.FCStd")
	var a_new_out := tmp.path_join("asm_out_new")
	_write(a_old, "asm-model")
	_write(a_top, "asm-top")
	_write(a_part, "part-1")
	_write(a_out.path_join("bodies.json"), "{}")

	var arb := ModelFiles.move_model_files(a_old, a_new, a_out, a_new_out, true, "outputs")
	check("assembly rollback on outputs failure leaves project intact",
		not arb.get("ok", true) and arb.get("error") == "move_failed"
		and FileAccess.file_exists(a_old) and FileAccess.file_exists(a_top)
		and FileAccess.file_exists(a_part) and FileAccess.file_exists(a_out.path_join("bodies.json"))
		and not DirAccess.dir_exists_absolute(tmp.path_join("asm/Stand")), arb)

	var aok := ModelFiles.move_model_files(a_old, a_new, a_out, a_new_out, true)
	check("assembly project, .napkin model, top file, parts and outputs move together",
		aok.get("ok", false)
		and not DirAccess.dir_exists_absolute(tmp.path_join("asm/Untitled 5"))
		and FileAccess.get_file_as_string(a_new) == "asm-model"
		and FileAccess.get_file_as_string(tmp.path_join("asm/Stand/Stand.FCStd")) == "asm-top"
		and FileAccess.get_file_as_string(tmp.path_join("asm/Stand/parts/b1.FCStd")) == "part-1"
		and FileAccess.get_file_as_string(a_new_out.path_join("bodies.json")) == "{}", aok)

	# 5. Durable save confirmation: save_or_name & same-path rename_model_to
	var named_path := tmp.path_join("dur/Named.FCStd")
	var env := _make_save_env(named_path)
	var doc: Document = env.doc
	var client: FakeClient = env.client
	var st: Status = env.status
	var files: ModelFiles = env.files
	var dialog_opened := [0]
	var open_dialog := func() -> void: dialog_opened[0] += 1

	# Not yet opened -> never says Saved
	files.save_or_name(open_dialog)
	check("save_or_name before open does not say Saved",
		dialog_opened[0] == 0 and st.label.text.begins_with("✗ couldn't save"), st.label.text)

	# Already durable -> confirms immediately with no extra worker request
	doc.on_opened({"ok": true, "rev": 2}, false)
	client.clear()
	files.save_or_name(open_dialog)
	check("save_or_name on clean durable named model confirms Saved and where",
		dialog_opened[0] == 0 and client.sent.is_empty()
		and st.label.text == "Saved — Named.FCStd in %s" % named_path.get_base_dir(), st.label.text)

	# Pending queued sync -> does NOT say Saved until sync + flush confirm durability
	var op1: Dictionary = doc.add_action("rect", {})
	check("add_action queued sync before save_or_name", doc.requests.queued and client.sent.is_empty())
	files.save_or_name(open_dialog)
	check("save_or_name flushes queued sync immediately and shows Saving (not Saved)",
		not doc.requests.queued and client.last().get("cmd") == "sync"
		and st.label.text == "Saving Named.FCStd…", [client.sent, st.label.text])
	var sync_seq1: int = client.last()["seq"]
	doc.on_sync_reply(_sync_ok_reply(doc, [op1.id], sync_seq1, 3))
	check("after sync succeeds, flush is sent and status is still not Saved until flush replies",
		client.last().get("cmd") == "flush" and not st.label.text.begins_with("Saved"), [client.last(), st.label.text])
	var fl_seq1: int = client.last()["seq"]
	doc.on_flush_reply({"ok": true, "cmd": "flush", "seq": fl_seq1,
		"saved": [{"model": doc.model_path, "rev": 3}], "failed": []})
	check("save_or_name confirms Saved only after flush confirms rev 3 is durable",
		st.label.text == "Saved — Named.FCStd in %s" % named_path.get_base_dir()
		and doc.saved_rev == 3 and not doc.saving, st.label.text)

	# Pending sync that FAILS -> reports error, sends no flush, NEVER says Saved, and retry re-syncs
	client.clear()
	var op2: Dictionary = doc.add_action("rect", {})
	files.save_or_name(open_dialog)
	var fail_sync_seq: int = client.last()["seq"]
	check("save_or_name with pending edit sends sync and waits",
		client.last().get("cmd") == "sync" and st.label.text == "Saving Named.FCStd…", st.label.text)
	doc.on_sync_reply({"ok": false, "cmd": "sync", "seq": fail_sync_seq, "error": "ValueError: invalid sketch"})
	check("failed sync blocks save confirmation, sends no flush, and never says Saved",
		client.of_cmd("flush").is_empty() and not doc.saving
		and st.label.text == "✗ couldn't save Named.FCStd: invalid sketch", [client.sent, st.label.text])
	# Pressing Cmd+S again after a failed sync retries sync rather than falsely saying Saved
	client.clear()
	files.save_or_name(open_dialog)
	check("retrying save_or_name after failed sync re-syncs instead of saying Saved",
		client.last().get("cmd") == "sync" and st.label.text == "Saving Named.FCStd…", [client.sent, st.label.text])
	var retry_sync_seq: int = client.last()["seq"]
	doc.on_sync_reply(_sync_ok_reply(doc, [op1.id, op2.id], retry_sync_seq, 4))
	var fl_fail_seq: int = client.last()["seq"]
	check("after retry sync succeeds, flush goes out", client.last().get("cmd") == "flush")
	# Flush FAILS -> reports error, NEVER says Saved
	doc.on_flush_reply({"ok": false, "cmd": "flush", "seq": fl_fail_seq, "saved": [],
		"failed": [{"model": doc.model_path, "rev": 4, "error": "PermissionError: folder is read-only"}],
		"error": "couldn't save"})
	check("failed flush blocks save confirmation and never says Saved",
		not doc.saving and st.label.text == "✗ couldn't save Named.FCStd: folder is read-only", st.label.text)

	# Same-path save via rename_model_to waits for durability and fails on sync/flush failure
	client.clear()
	files.rename_model_to(named_path)
	check("same-path rename_model_to retries flush when save_error is set (not immediate Saved)",
		client.last().get("cmd") == "flush" and st.label.text == "Saving Named.FCStd…", [client.sent, st.label.text])
	var same_fl_seq: int = client.last()["seq"]
	# Flush returning ok:true without advancing saved_rev to pending_rev must still NOT say Saved
	doc.on_flush_reply({"ok": true, "cmd": "flush", "seq": same_fl_seq, "saved": [], "failed": []})
	check("same-path save refuses to confirm when pending_rev > saved_rev after flush",
		st.label.text.begins_with("✗ couldn't save"), st.label.text)
	# Now same-path save with actual durable flush confirms Saved
	client.clear()
	files.rename_model_to(named_path)
	var same_ok_seq: int = client.last()["seq"]
	doc.on_flush_reply({"ok": true, "cmd": "flush", "seq": same_ok_seq,
		"saved": [{"model": doc.model_path, "rev": 4}], "failed": []})
	check("same-path rename_model_to confirms Saved once flush makes rev 4 durable",
		st.label.text == "Saved — Named.FCStd in %s" % named_path.get_base_dir()
		and doc.saved_rev == 4, st.label.text)

	# Same-path save with pending queued op + failing sync never says Saved
	client.clear()
	doc.add_action("rect", {})
	files.rename_model_to(named_path)
	var sp_fail_seq: int = client.last()["seq"]
	check("same-path rename_model_to with queued op sends sync and waits",
		client.last().get("cmd") == "sync" and st.label.text == "Saving Named.FCStd…", st.label.text)
	doc.on_sync_reply({"ok": false, "cmd": "sync", "seq": sp_fail_seq, "error": "RuntimeError: crashed"})
	check("same-path rename_model_to reports error and never says Saved when sync fails",
		client.of_cmd("flush").is_empty()
		and st.label.text == "✗ couldn't save Named.FCStd: crashed", [client.sent, st.label.text])

	# Disconnected worker never says Saved
	client.connected = false
	files.save_or_name(open_dialog)
	check("save_or_name while disconnected reports error instead of Saved",
		st.label.text.begins_with("✗ couldn't save"), st.label.text)

	# 6. Cmd+S command lookup and show_print menu state
	var cmd_s := InputEventKey.new()
	cmd_s.keycode = KEY_S
	cmd_s.meta_pressed = true
	cmd_s.pressed = true
	check("Cmd+S maps to save command", Commands.for_key(cmd_s, true) == "save", Commands.for_key(cmd_s, true))
	var plain_s := InputEventKey.new()
	plain_s.keycode = KEY_S
	plain_s.pressed = true
	check("plain S does not map to save command", Commands.for_key(plain_s, false) == "", Commands.for_key(plain_s, false))

	var menus = Menus.new(null, null, Callable())
	check("show_print is greyed before a print file is made", menus.block_reason(Commands.find("show_print")) != "")
	var print_file := tmp.path_join("wall_mou.3mf")
	_write(print_file, "3mf")
	menus.last_print_path = print_file
	check("show_print is enabled once last_print_path exists", menus.block_reason(Commands.find("show_print")) == "")

	# 7. Play-only (web page) removes save and show_print
	Commands.start_play_only()
	check("play_only removes save and show_print commands",
		Commands.find("save").is_empty() and Commands.find("show_print").is_empty()
		and Commands.for_key(cmd_s, true) == "")

	print("SAVE PRINT AND PANELS TESTS: %d passed, %d failed" % [passed, failed])
	quit(1 if failed > 0 else 0)
