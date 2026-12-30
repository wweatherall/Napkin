extends RefCounted
## Local microphone recording (via ffmpeg) and offline transcription (via tools/WRITE_DOWN_SPEECH.py) (H923).
##
## Uses ffmpeg rather than Godot's AudioStreamMicrophone because project.godot sets audio/driver/driver="Dummy"
## (and test runs pass --audio-driver Dummy). ffmpeg writes 16 kHz mono 16-bit PCM WAV directly, reports live
## audio level from the growing file, and stops cleanly on "q\n" over stdin without touching Godot's audio driver.
## Shared by feedback.gd and the tutorial debug mode (H924).
## Entry points: start_recording, stop_recording, transcribe_file, poll, cancel, shutdown, is_set_up, setup_hint.

const Computer := preload("res://computer.gd")

enum State { IDLE, RECORDING, TRANSCRIBING }

const SAMPLE_RATE := 16000
const CHANNELS := 1
const SILENCE_PEAK := 0.005       # ~-46 dBFS; below this across the whole file is treated as silence
const DEFAULT_TIMEOUT_MS := 120000
const MAX_RECORDING_S := 3600      # ffmpeg stops by itself: if Napkin crashes, nothing else lets go of the microphone
const STOP_WAIT_MS := 2000
const WAV_HEADER_BYTES := 44
const SETUP_HINT := "Speech setup needed: run python3 tools/WRITE_DOWN_SPEECH.py --set-up"
const SILENCE_MSG := "Heard only silence — check your microphone permission or input."

signal started(audio_path: String)
signal level_changed(level: float, elapsed_ms: int)
signal stopped(audio_path: String, is_silent: bool)
signal transcribed(ok: bool, text: String, segments: Array, error: String, audio_path: String)

var script_path := ""             # empty -> default_script_path()
var python_path := "python3"
var ffmpeg_path := ""             # empty -> find_ffmpeg()
var timeout_ms := DEFAULT_TIMEOUT_MS
var record_input_args: Array = [] # tests may override (e.g. lavfi)
var want_json := false            # true for phrase timestamps (H924)
var extra_args: Array = []
var silence_peak := SILENCE_PEAK

var state: int = State.IDLE
var audio_path := ""
var elapsed_ms := 0
var level := 0.0
var peak := 0.0
var last_error := ""
var last_text := ""
var last_segments: Array = []

var _rec_pipe: Dictionary = {}
var _rec_pid := -1
var _record_start_ms := 0
var _read_offset := WAV_HEADER_BYTES

var _transcribe_thread: Thread
var _transcribe_mutex := Mutex.new()
var _transcribe_done := false
var _transcribe_cancelled := false
var _transcribe_start_ms := 0
var _transcribe_limit_ms := 0     # timeout_ms, or twice the recording's own length when that's longer
var _transcribe_pid := -1
var _transcribe_result: Dictionary = {}
var _transcribe_wav := ""
var _check_cache_ok = null


func is_recording() -> bool:
	return state == State.RECORDING


func is_transcribing() -> bool:
	return state == State.TRANSCRIBING


func is_busy() -> bool:
	return state != State.IDLE


func setup_hint() -> String:
	return SETUP_HINT


func resolved_script_path() -> String:
	if not script_path.is_empty(): return script_path
	return default_script_path()


func resolved_ffmpeg_path() -> String:
	if not ffmpeg_path.is_empty(): return ffmpeg_path
	return find_ffmpeg()


func is_set_up(force_refresh := false) -> bool:
	var sp := resolved_script_path()
	if sp.is_empty() or not FileAccess.file_exists(sp):
		return false
	# A custom stand-in script injected by tests or callers is treated as ready.
	if not script_path.is_empty():
		return true
	if _check_cache_ok and not force_refresh:      # only a yes is kept: after --set-up the next Record works
		return true
	var out := []
	var rc := OS.execute(python_path, PackedStringArray([sp, "--check"]), out, false)
	_check_cache_ok = (rc == 0)
	return bool(_check_cache_ok)


func default_input_args() -> Array:
	if not record_input_args.is_empty():
		return record_input_args.duplicate()
	if Computer.is_mac():
		return ["-f", "avfoundation", "-i", ":default"]
	return ["-f", "pulse", "-i", "default"]


func start_recording(out_wav: String) -> bool:
	if state != State.IDLE:
		return false
	var ff := resolved_ffmpeg_path()
	if ff.is_empty():
		last_error = "ffmpeg is not installed — cannot record audio."
		return false
	var parent := out_wav.get_base_dir()
	if not parent.is_empty():
		DirAccess.make_dir_recursive_absolute(parent)
	var args := PackedStringArray(["-y", "-hide_banner", "-loglevel", "error"])
	for a in default_input_args():
		args.append(str(a))
	args.append_array(PackedStringArray([
		"-ac", str(CHANNELS),
		"-ar", str(SAMPLE_RATE),
		"-c:a", "pcm_s16le",
		"-flush_packets", "1",
		"-t", str(MAX_RECORDING_S),
		out_wav,
	]))
	var pipe := OS.execute_with_pipe(ff, args, false)
	if pipe.is_empty() or int(pipe.get("pid", -1)) <= 0:
		last_error = "Could not start ffmpeg to record audio."
		return false
	_rec_pipe = pipe
	_rec_pid = int(pipe["pid"])
	audio_path = out_wav
	elapsed_ms = 0
	level = 0.0
	peak = 0.0
	last_error = ""
	_record_start_ms = Time.get_ticks_msec()
	_read_offset = WAV_HEADER_BYTES
	state = State.RECORDING
	started.emit(audio_path)
	return true


func poll() -> void:
	if state == State.RECORDING:
		elapsed_ms = Time.get_ticks_msec() - _record_start_ms
		_sample_growing_wav()
		if _rec_pid > 0 and not OS.is_process_running(_rec_pid):
			var err_text := _drain_pipe_stderr(_rec_pipe)
			_clear_rec_pipe()
			state = State.IDLE
			level = 0.0
			if err_text.is_empty():
				err_text = "Recording stopped unexpectedly — check your microphone permission."
			last_error = err_text
			stopped.emit(audio_path, true)
			transcribed.emit(false, "", [], last_error, audio_path)
			return
		level_changed.emit(level, elapsed_ms)
	elif state == State.TRANSCRIBING:
		var done := false
		var res := {}
		_transcribe_mutex.lock()
		done = _transcribe_done
		if done:
			res = _transcribe_result.duplicate(true)
		_transcribe_mutex.unlock()
		if done:
			_finish_transcribe_thread()
			_emit_transcribe_result(res)
			return
		if Time.get_ticks_msec() - _transcribe_start_ms > _transcribe_limit_ms:
			_abort_transcribe_process()
			var wav := _transcribe_wav
			_finish_transcribe_thread()
			state = State.IDLE
			last_error = "Timed out writing down speech; the recording was kept."
			transcribed.emit(false, "", [], last_error, wav)


func stop_recording(transcribe := true) -> String:
	if state != State.RECORDING:
		return ""
	elapsed_ms = Time.get_ticks_msec() - _record_start_ms
	_stop_ffmpeg_process()
	_sample_growing_wav()
	var wav := audio_path
	var wav_peak := analyze_wav_peak(wav, silence_peak)      # stops at the first sound: a long recording took seconds
	var is_silent := wav_peak < silence_peak
	if wav_peak >= 0.0:
		peak = maxf(peak, wav_peak)
	level = 0.0
	state = State.IDLE
	stopped.emit(wav, is_silent)
	if is_silent:
		last_error = SILENCE_MSG
		if transcribe:
			transcribed.emit(false, "", [], last_error, wav)
		return wav
	if transcribe:
		transcribe_file(wav)
	return wav


func transcribe_file(wav_path: String) -> bool:
	if state != State.IDLE:
		return false
	var sp := resolved_script_path()
	if sp.is_empty() or not FileAccess.file_exists(sp):
		last_error = SETUP_HINT
		transcribed.emit(false, "", [], last_error, wav_path)
		return false
	if not FileAccess.file_exists(wav_path):
		last_error = "Recording file not found."
		transcribed.emit(false, "", [], last_error, wav_path)
		return false
	audio_path = wav_path
	last_error = ""
	last_text = ""
	last_segments = []
	_transcribe_wav = wav_path
	_transcribe_done = false
	_transcribe_cancelled = false
	_transcribe_result = {}
	_transcribe_pid = -1
	_transcribe_start_ms = Time.get_ticks_msec()
	var wav := FileAccess.open(wav_path, FileAccess.READ)
	_transcribe_limit_ms = maxi(timeout_ms, 2 * int(wav.get_length() * 1000 / (SAMPLE_RATE * 2)) if wav != null else 0)
	state = State.TRANSCRIBING

	var args := PackedStringArray([sp, wav_path])
	if want_json:
		args.append("--json")
	for a in extra_args:
		args.append(str(a))
	var py := python_path
	_transcribe_thread = Thread.new()
	var err := _transcribe_thread.start(_run_transcribe_worker.bind(py, args, want_json, wav_path))
	if err != OK:
		_transcribe_thread = null
		state = State.IDLE
		last_error = "Could not start speech transcription thread."
		transcribed.emit(false, "", [], last_error, wav_path)
		return false
	return true


func cancel() -> void:
	if state == State.RECORDING:
		_stop_ffmpeg_process(true)
		level = 0.0
		state = State.IDLE
	elif state == State.TRANSCRIBING:
		_transcribe_mutex.lock()
		_transcribe_cancelled = true
		_transcribe_mutex.unlock()
		_abort_transcribe_process()
		_finish_transcribe_thread()
		state = State.IDLE


func shutdown() -> void:
	cancel()


func _stop_ffmpeg_process(force_fast := false) -> void:
	if _rec_pid <= 0:
		_clear_rec_pipe()
		return
	if _rec_pipe.has("stdio") and _rec_pipe["stdio"] != null:
		var stdio: FileAccess = _rec_pipe["stdio"]
		stdio.store_string("q\n")
		stdio.flush()
	var wait_ms := 400 if force_fast else STOP_WAIT_MS
	var deadline := Time.get_ticks_msec() + wait_ms
	while OS.is_process_running(_rec_pid) and Time.get_ticks_msec() < deadline:
		OS.delay_msec(20)
	if OS.is_process_running(_rec_pid):
		OS.kill(_rec_pid)
		var kill_deadline := Time.get_ticks_msec() + 500
		while OS.is_process_running(_rec_pid) and Time.get_ticks_msec() < kill_deadline:
			OS.delay_msec(10)
	_clear_rec_pipe()


func _clear_rec_pipe() -> void:
	_rec_pipe = {}
	_rec_pid = -1


func _sample_growing_wav() -> void:
	if audio_path.is_empty() or not FileAccess.file_exists(audio_path):
		return
	var f := FileAccess.open(audio_path, FileAccess.READ)
	if f == null:
		return
	var length := f.get_length()
	if length <= _read_offset + 1:
		return
	f.seek(_read_offset)
	var avail := int(length - _read_offset)
	var even_len := avail - (avail % 2)
	if even_len <= 0:
		return
	var buf := f.get_buffer(even_len)
	_read_offset += buf.size()
	var chunk_peak := _pcm16_peak(buf)
	level = clampf(chunk_peak * 2.5, 0.0, 1.0)
	if chunk_peak > peak:
		peak = chunk_peak


func _run_transcribe_worker(py: String, args: PackedStringArray, parse_json: bool, wav_path: String) -> void:
	var pipe := OS.execute_with_pipe(py, args, false)
	if pipe.is_empty() or int(pipe.get("pid", -1)) <= 0:
		_store_transcribe_result({
			"ok": false, "text": "", "segments": [],
			"error": "Could not run speech transcription script.", "audio_path": wav_path,
		})
		return
	var pid := int(pipe["pid"])
	_transcribe_mutex.lock()
	_transcribe_pid = pid
	var cancelled := _transcribe_cancelled
	_transcribe_mutex.unlock()
	if cancelled:
		OS.kill(pid)
	var out_bytes := PackedByteArray()
	var err_bytes := PackedByteArray()
	var stdio_fa: FileAccess = pipe["stdio"] if pipe.has("stdio") else null
	var stderr_fa: FileAccess = pipe["stderr"] if pipe.has("stderr") else null
	var rc := -1
	while true:
		_transcribe_mutex.lock()
		cancelled = _transcribe_cancelled
		_transcribe_mutex.unlock()
		if cancelled:
			if OS.is_process_running(pid):
				OS.kill(pid)
			break
		_drain_pipe_bytes(stdio_fa, out_bytes)
		_drain_pipe_bytes(stderr_fa, err_bytes)
		if not OS.is_process_running(pid):
			rc = OS.get_process_exit_code(pid)
			_drain_pipe_bytes(stdio_fa, out_bytes)
			_drain_pipe_bytes(stderr_fa, err_bytes)
			break
		OS.delay_msec(10)
	var stdout_text := out_bytes.get_string_from_utf8()
	var stderr_text := err_bytes.get_string_from_utf8()
	_transcribe_mutex.lock()
	cancelled = _transcribe_cancelled
	_transcribe_pid = -1
	_transcribe_mutex.unlock()
	if cancelled:
		_store_transcribe_result({
			"ok": false, "text": "", "segments": [], "error": "Cancelled.", "audio_path": wav_path,
		})
		return
	if rc != 0:
		var msg := stderr_text.strip_edges()
		if msg.is_empty(): msg = stdout_text.strip_edges()
		if msg.is_empty(): msg = "Speech script failed (exit %d); the recording was kept." % rc
		_store_transcribe_result({
			"ok": false, "text": "", "segments": [], "error": msg, "audio_path": wav_path,
		})
		return
	var clean_out := stdout_text.strip_edges()
	var text := clean_out
	var segments: Array = []
	if parse_json:
		var parsed = JSON.parse_string(clean_out)
		if parsed is Dictionary:
			text = str(parsed.get("text", "")).strip_edges()
			var raw_segs = parsed.get("segments", [])
			if raw_segs is Array:
				segments = raw_segs
		else:
			_store_transcribe_result({
				"ok": false, "text": "", "segments": [],
				"error": "Could not parse JSON output from speech script.", "audio_path": wav_path,
			})
			return
	_store_transcribe_result({
		"ok": true, "text": text, "segments": segments, "error": "", "audio_path": wav_path,
	})


func _store_transcribe_result(res: Dictionary) -> void:
	_transcribe_mutex.lock()
	_transcribe_result = res
	_transcribe_done = true
	_transcribe_mutex.unlock()


func _abort_transcribe_process() -> void:
	_transcribe_mutex.lock()
	_transcribe_cancelled = true
	var pid := _transcribe_pid
	_transcribe_mutex.unlock()
	if pid > 0 and OS.is_process_running(pid):
		OS.kill(pid)


func _finish_transcribe_thread() -> void:
	if _transcribe_thread != null:
		if _transcribe_thread.is_started():
			_transcribe_thread.wait_to_finish()
		_transcribe_thread = null
	_transcribe_mutex.lock()
	_transcribe_done = false
	_transcribe_result = {}
	_transcribe_pid = -1
	_transcribe_mutex.unlock()


func _emit_transcribe_result(res: Dictionary) -> void:
	state = State.IDLE
	var ok := bool(res.get("ok", false))
	var text := str(res.get("text", ""))
	var segments: Array = res.get("segments", [])
	var error := str(res.get("error", ""))
	var wav := str(res.get("audio_path", audio_path))
	last_text = text
	last_segments = segments
	last_error = error
	transcribed.emit(ok, text, segments, error, wav)


static func _drain_pipe_bytes(fa: FileAccess, into: PackedByteArray) -> void:
	if fa == null: return
	while true:
		var chunk := fa.get_buffer(4096)
		if chunk.is_empty(): break
		into.append_array(chunk)


static func _drain_pipe_stderr(pipe: Dictionary) -> String:
	if not pipe.has("stderr") or pipe["stderr"] == null:
		return ""
	var buf := PackedByteArray()
	_drain_pipe_bytes(pipe["stderr"] as FileAccess, buf)
	return buf.get_string_from_utf8().strip_edges()


static func _pcm16_peak(bytes: PackedByteArray) -> float:
	var n := bytes.size() / 2
	if n <= 0: return 0.0
	var max_abs := 0
	for i in n:
		var lo := int(bytes[i * 2])
		var hi := int(bytes[i * 2 + 1])
		var s := lo | (hi << 8)
		if s >= 32768:
			s -= 65536
		var a := absi(s)
		if a > max_abs:
			max_abs = a
	return float(max_abs) / 32768.0


static func analyze_wav_peak(path: String, enough := INF) -> float:
	"""Return the normalized peak amplitude [0..1] of a 16-bit PCM WAV file, or -1.0 if unreadable. Reads no further
	once the peak reaches `enough`."""
	if path.is_empty() or not FileAccess.file_exists(path):
		return -1.0
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return -1.0
	var total := f.get_length()
	if total < 12:
		return -1.0
	var riff := f.get_buffer(4).get_string_from_ascii()
	f.get_32() # chunk size
	var wave := f.get_buffer(4).get_string_from_ascii()
	if riff != "RIFF" or wave != "WAVE":
		return -1.0
	var pos := 12
	while pos + 8 <= total:
		f.seek(pos)
		var chunk_id := f.get_buffer(4).get_string_from_ascii()
		var chunk_size := f.get_32()
		pos += 8
		if chunk_id == "data":
			var remain := int(total - pos)
			var to_read := remain if chunk_size == 0 or chunk_size > remain else int(chunk_size)
			to_read -= (to_read % 2)
			if to_read <= 0:
				return 0.0
			var best := 0.0
			var left := to_read
			while left > 0:
				var take := mini(left, 65536)
				take -= (take % 2)
				if take <= 0: break
				var buf := f.get_buffer(take)
				if buf.is_empty(): break
				var p := _pcm16_peak(buf)
				if p > best: best = p
				if best >= enough: break
				left -= buf.size()
			return best
		pos += chunk_size + (chunk_size % 2)
	return -1.0


static func is_wav_silent(path: String, threshold := SILENCE_PEAK) -> bool:
	return analyze_wav_peak(path, threshold) < threshold


static func format_elapsed(ms: int) -> String:
	var total_s := maxi(0, ms / 1000)
	@warning_ignore("integer_division")
	var mins := total_s / 60
	var secs := total_s % 60
	return "%d:%02d" % [mins, secs]


static func level_meter_text(lvl: float, bars := 8) -> String:
	var filled := clampi(roundi(clampf(lvl, 0.0, 1.0) * float(bars)), 0, bars)
	return "|".repeat(filled) + ".".repeat(bars - filled)


static func find_ffmpeg() -> String:
	var env_path := OS.get_environment("NAPKIN_FFMPEG")
	if not env_path.is_empty() and FileAccess.file_exists(env_path):
		return env_path
	var dirs: Array = Array(OS.get_environment("PATH").split(":", false))
	for extra in ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"]:
		if extra not in dirs: dirs.append(extra)
	for d: String in dirs:
		var candidate := d.path_join("ffmpeg")
		if FileAccess.file_exists(candidate) and (FileAccess.get_unix_permissions(candidate) & 0x49) != 0:
			return candidate
	return ""


static func default_script_path() -> String:
	var exe_dir := OS.get_executable_path().get_base_dir()
	var bundled := exe_dir.path_join("../Resources/tools/WRITE_DOWN_SPEECH.py").simplify_path()
	if FileAccess.file_exists(bundled):
		return bundled
	var repo := ProjectSettings.globalize_path("res://").path_join("../tools/WRITE_DOWN_SPEECH.py").simplify_path()
	if FileAccess.file_exists(repo):
		return repo
	return ""
