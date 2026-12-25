extends SceneTree
## Are two folders of pictures the same, pixel for pixel, above the status bar (its round-trip time changes)?
## Godot --headless --script $PWD/probes/H824-wave-pictures/same.gd -- <before dir> <after dir>
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	for f in DirAccess.get_files_at(a[1]):
		if f.get_extension() != "png": continue
		var l := Image.load_from_file(a[0].path_join(f)); var r := Image.load_from_file(a[1].path_join(f))
		var h := l.get_height() - 28     # the status bar
		l.crop(l.get_width(), h); r.crop(r.get_width(), h)
		print("BOX %s: %s" % [f, "same above the status bar" if l.get_data() == r.get_data() else "DIFFERS"])
	quit()
