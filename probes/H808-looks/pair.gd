extends SceneTree
## Side by side, before on the left: Godot --headless --script pair.gd -- <before dir> <after dir> <out dir> [names...]
func _init() -> void:
	var a := OS.get_cmdline_user_args()
	DirAccess.make_dir_recursive_absolute(a[2])
	for f in DirAccess.get_files_at(a[0]):
		if f.get_extension() != "png" or (a.size() > 3 and not f.get_basename() in a.slice(3)): continue
		var l := Image.load_from_file(a[0].path_join(f)); var r := Image.load_from_file(a[1].path_join(f))
		if l == null or r == null: continue
		var differ := 0; var most := 0.0
		for y in range(0, l.get_height(), 2):
			for x in range(0, l.get_width(), 2):
				var p := l.get_pixel(x, y); var q := r.get_pixel(x, y)
				var d := maxf(absf(p.r - q.r), maxf(absf(p.g - q.g), absf(p.b - q.b)))
				if d > 0.004: differ += 1
				most = maxf(most, d)
		print("PAIR %s: %.3f%% of pixels differ, most %.0f/255" % [f, 400.0 * differ / (l.get_width() * l.get_height()), most * 255.0])
		var h := 800; var w := l.get_width() * h / l.get_height()
		for i in [l, r]: i.convert(Image.FORMAT_RGB8); i.resize(w, h, Image.INTERPOLATE_LANCZOS)
		var out := Image.create(w * 2 + 8, h, false, Image.FORMAT_RGB8)
		out.blit_rect(l, Rect2i(0, 0, w, h), Vector2i.ZERO); out.blit_rect(r, Rect2i(0, 0, w, h), Vector2i(w + 8, 0))
		out.save_jpg(a[2].path_join(f.get_basename() + ".jpg"), 0.9)
	quit()
