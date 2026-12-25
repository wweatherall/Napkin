extends SceneTree
## What a round board's outline costs the window when it's shown: finding its rim edges, and making the line mesh.
## /Applications/Godot.app/Contents/MacOS/Godot --headless --path viewport -s ../probes/H855-round-things/rim_cost.gd
const Outline := preload("res://outline.gd")

func _init() -> void:
	for segments in [64, 71, 122]:
		var tris := PackedVector3Array(); var norms := PackedVector3Array()
		var at := func(i: int, j: int) -> Vector3:
			var u: float = TAU * (i % segments) / segments; var v: float = PI * j / segments
			return Vector3(cos(u) * sin(v), cos(v), sin(u) * sin(v)) * 0.5
		for i in segments:
			for j in segments:
				for t in [[at.call(i, j), at.call(i + 1, j), at.call(i, j + 1)], [at.call(i + 1, j), at.call(i + 1, j + 1), at.call(i, j + 1)]]:
					var n: Vector3 = (t[2] - t[0]).cross(t[1] - t[0])
					if n.length_squared() < 1e-16: continue
					n = n.normalized() * signf(n.dot(t[0]))
					tris.append_array(t); norms.append_array([n, n, n])
		var best := INF
		var rims := {}
		for again in 7:                       # the best of seven: a busy Mac only ever adds time
			var t0 := Time.get_ticks_usec()
			rims = Outline.rims(tris, norms, PackedInt32Array([tris.size() / 3]), PackedVector3Array())
			best = minf(best, (Time.get_ticks_usec() - t0) / 1000.0)
		print("%d triangles: %d rim edges, found in %.1f ms" % [tris.size() / 3, Outline.count(rims), best])
	quit()
