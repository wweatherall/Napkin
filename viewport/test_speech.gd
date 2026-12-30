extends SceneTree
## Headless tests for viewport/speech.gd and tools/WRITE_DOWN_SPEECH.py (H923):
## WAV peak/silence detection, elapsed/level formatting, offline script --check / --json contract,
## and timeout killing a hung transcription script while keeping the recording.

const Speech := preload("res://speech.gd")

var passed := 0
var failed := 0


func _ok(label: String, cond: bool, detail = null) -> void:
	if cond:
		passed += 1
	else:
		failed += 1
		print("FAIL: %s (%s)" % [label, str(detail)])


func _init() -> void:
	var tmp := OS.get_environment("TMPDIR")
	if tmp.is_empty(): tmp = "/tmp"
	var work := tmp.path_join("napkin-test-speech-%d" % OS.get_process_id())
	DirAccess.make_dir_recursive_absolute(work)

	_ok("format_elapsed formats seconds and minutes",
		Speech.format_elapsed(0) == "0:00" and Speech.format_elapsed(14200) == "0:14" and Speech.format_elapsed(65000) == "1:05")
	_ok("level_meter_text draws 8 bars",
		Speech.level_meter_text(0.0) == "........" and Speech.level_meter_text(1.0) == "||||||||" and Speech.level_meter_text(0.75) == "||||||..")

	var ff := Speech.find_ffmpeg()
	_ok("ffmpeg is available on this computer", not ff.is_empty(), ff)
	if not ff.is_empty():
		var silent_wav := work.path_join("silent.wav")
		var tone_wav := work.path_join("tone.wav")
		var out := []
		var r1 := OS.execute(ff, PackedStringArray(["-y", "-hide_banner", "-loglevel", "error",
			"-f", "lavfi", "-i", "anullsrc=channel_layout=mono:sample_rate=48000", "-t", "0.2",
			"-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", silent_wav]), out, true)
		var r2 := OS.execute(ff, PackedStringArray(["-y", "-hide_banner", "-loglevel", "error",
			"-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-t", "0.2",
			"-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", tone_wav]), out, true)
		_ok("silent WAV detected as silent", r1 == 0 and Speech.is_wav_silent(silent_wav), Speech.analyze_wav_peak(silent_wav))
		_ok("tone WAV detected as non-silent", r2 == 0 and not Speech.is_wav_silent(tone_wav), Speech.analyze_wav_peak(tone_wav))

		# Test transcribe_file captures stdout on success, stderr on failure, and delayed output.
		var ok_py := work.path_join("ok.py")
		var ok_f := FileAccess.open(ok_py, FileAccess.WRITE)
		ok_f.store_string("print('Push/Pull the tenon')\n")
		ok_f.close()
		var ok_res := _run_transcribe_once(ok_py, tone_wav, 3000)
		_ok("transcribe_file captures stdout from stand-in script",
			bool(ok_res["ok"]) and str(ok_res["text"]) == "Push/Pull the tenon", ok_res)

		var fail_py := work.path_join("fail.py")
		var fail_f := FileAccess.open(fail_py, FileAccess.WRITE)
		fail_f.store_string("import sys\nprint('Model missing', file=sys.stderr)\nsys.exit(1)\n")
		fail_f.close()
		var fail_res := _run_transcribe_once(fail_py, tone_wav, 3000)
		_ok("transcribe_file captures stderr on failure",
			not bool(fail_res["ok"]) and str(fail_res["error"]).contains("Model missing"), fail_res)

		var slow_py := work.path_join("slow.py")
		var slow_f := FileAccess.open(slow_py, FileAccess.WRITE)
		slow_f.store_string("import time\ntime.sleep(0.3)\nprint('delayed words')\n")
		slow_f.close()
		var slow_res := _run_transcribe_once(slow_py, tone_wav, 3000)
		_ok("transcribe_file waits for delayed stdout",
			bool(slow_res["ok"]) and str(slow_res["text"]) == "delayed words", slow_res)

		# Test timeout kills hung script and keeps the WAV file.
		var hang_py := work.path_join("hang.py")
		var hf := FileAccess.open(hang_py, FileAccess.WRITE)
		hf.store_string("import time\ntime.sleep(10)\n")
		hf.close()

		var sp := Speech.new()
		sp.script_path = hang_py
		sp.timeout_ms = 250
		var result := {"called": false, "ok": true, "error": "", "wav": ""}
		sp.transcribed.connect(func(ok, _txt, _segs, err, wav):
			result["called"] = true
			result["ok"] = ok
			result["error"] = err
			result["wav"] = wav
		)
		_ok("transcribe_file starts background job", sp.transcribe_file(tone_wav))
		var deadline := Time.get_ticks_msec() + 3000
		while not bool(result["called"]) and Time.get_ticks_msec() < deadline:
			sp.poll()
			OS.delay_msec(20)
		sp.shutdown()
		_ok("timeout fails cleanly and keeps recording",
			bool(result["called"]) and not bool(result["ok"]) and FileAccess.file_exists(tone_wav), result)

		# Test WRITE_DOWN_SPEECH.py --check reports setup hint with empty venv.
		var script := Speech.default_script_path()
		var check_out := []
		var empty_venv := work.path_join("empty-venv")
		var crc := OS.execute("python3", PackedStringArray([script, "--check", "--venv", empty_venv]), check_out, true)
		var check_text := str(check_out[0]).strip_edges() if not check_out.is_empty() else ""
		_ok("WRITE_DOWN_SPEECH.py --check exits 2 with one-line setup hint",
			crc == 2 and check_text.contains("--set-up"), [crc, check_text])

		# Test WRITE_DOWN_SPEECH.py --json contract with a fake faster_whisper package.
		var fake_pkg := work.path_join("fake_fw")
		DirAccess.make_dir_recursive_absolute(fake_pkg.path_join("faster_whisper"))
		var init_f := FileAccess.open(fake_pkg.path_join("faster_whisper/__init__.py"), FileAccess.WRITE)
		init_f.store_string("""class _Seg:
    def __init__(self, start, end, text):
        self.start = start
        self.end = end
        self.text = text

class _Info:
    language = "en"
    duration = 1.5

class WhisperModel:
    def __init__(self, model_name, device="auto", compute_type="int8", local_files_only=False):
        assert local_files_only is True, "must run offline"
        assert "large-v3-turbo" in model_name
    def transcribe(self, path, initial_prompt="", vad_filter=True, language=None):
        for word in ("Push/Pull", "Tape", "tenon", "FreeCAD", "kittens"):
            assert word in initial_prompt, f"missing prompt word: {word}"
        return [_Seg(0.0, 0.7, "Try Push/Pull"), _Seg(0.7, 1.5, "on the tenon")], _Info()
""")
		init_f.close()
		var driver_py := work.path_join("run_json.py")
		var df := FileAccess.open(driver_py, FileAccess.WRITE)
		df.store_string("import runpy, sys\nsys.path.insert(0, sys.argv[1])\nscript, wav = sys.argv[2], sys.argv[3]\nsys.argv = [script, wav, '--json']\nrunpy.run_path(script, run_name='__main__')\n")
		df.close()
		var json_out := []
		var jrc := OS.execute("python3", PackedStringArray([driver_py, fake_pkg, script, tone_wav]), json_out, true)
		var parsed = JSON.parse_string(str(json_out[0])) if jrc == 0 and not json_out.is_empty() else null
		_ok("WRITE_DOWN_SPEECH.py --json returns text and phrase timestamps offline",
			jrc == 0 and parsed is Dictionary
			and str(parsed.get("text", "")) == "Try Push/Pull on the tenon"
			and (parsed.get("segments", []) as Array).size() == 2
			and is_equal_approx(float(parsed["segments"][1]["start"]), 0.7)
			and is_equal_approx(float(parsed["segments"][1]["end"]), 1.5),
			[jrc, json_out])

		# The environment --set-up makes, by the same python3 that Napkin runs: its python is a link to that one.
		var venv := work.path_join("venv")
		OS.execute("python3", PackedStringArray(["-m", "venv", "--without-pip", venv]))
		var find_out := []
		OS.execute(venv.path_join("bin/python"), PackedStringArray(["-c", "import sysconfig; print(sysconfig.get_path('purelib'))"]), find_out)
		var site := str(find_out[0]).strip_edges() if not find_out.is_empty() else ""
		DirAccess.make_dir_recursive_absolute(site.path_join("faster_whisper"))
		DirAccess.copy_absolute(fake_pkg.path_join("faster_whisper/__init__.py"), site.path_join("faster_whisper/__init__.py"))
		var ready_rc := OS.execute("python3", PackedStringArray([script, "--check", "--venv", venv]))
		var venv_out := []
		var vrc := OS.execute("python3", PackedStringArray([script, tone_wav, "--venv", venv]), venv_out, true)
		_ok("WRITE_DOWN_SPEECH.py runs in the environment --check calls ready",
			ready_rc == 0 and vrc == 0 and str(venv_out[0]).strip_edges() == "Try Push/Pull on the tenon", [ready_rc, vrc, venv_out])

	# Clean up temp folder.
	_remove_dir(work)
	print("SPEECH TESTS: %d passed, %d failed" % [passed, failed])
	quit(0 if failed == 0 else 1)


func _run_transcribe_once(py_script: String, wav_path: String, timeout: int) -> Dictionary:
	var sp := Speech.new()
	sp.script_path = py_script
	sp.timeout_ms = timeout
	var result := {"called": false, "ok": false, "text": "", "error": "", "wav": ""}
	sp.transcribed.connect(func(ok, txt, _segs, err, wav):
		result["called"] = true
		result["ok"] = ok
		result["text"] = txt
		result["error"] = err
		result["wav"] = wav
	)
	sp.transcribe_file(wav_path)
	var deadline := Time.get_ticks_msec() + timeout + 1000
	while not bool(result["called"]) and Time.get_ticks_msec() < deadline:
		sp.poll()
		OS.delay_msec(20)
	sp.shutdown()
	return result


static func _remove_dir(path: String) -> void:
	if not DirAccess.dir_exists_absolute(path): return
	var d := DirAccess.open(path)
	if d != null:
		d.list_dir_begin()
		var e := d.get_next()
		while not e.is_empty():
			if e != "." and e != "..":
				var full := path.path_join(e)
				if d.current_is_dir(): _remove_dir(full)
				else: DirAccess.remove_absolute(full)
			e = d.get_next()
		d.list_dir_end()
	DirAccess.remove_absolute(path)
