"""Export > Render (H509, D03, A07): Blender makes a picture of model.glb. Runs inside Blender, started by the
window (viewport/render_export.gd), never by the worker:

  Blender --background --factory-startup --python-exit-code 1 --python tools/render.py -- <job.json>

job.json: {"glb", "png", "log", "camera": {"position", "right", "up", "back" (each [x, y, z], Godot's Y-up metres),
"fov" (vertical, degrees)}, "size": [width, height], "samples"?}. The PNG appears whole or not at all; a failure's last line in
the log says why. The wood is laid out as viewport/wood.gdshader does it: from world position along each board's
grain (`grain_zup` / `across_zup`, the glb's extras), end grain where the grain runs into a face.
"""
import ctypes
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

SAMPLES = 64
END_GRAIN_COS = 0.7             # wood.gdshader: a face this square to the grain shows end grain
GROUND_COLOR = (0.62, 0.60, 0.57)
SKY_COLOR = (0.93, 0.95, 1.0)           # the light
BACKDROP_COLOR = (0.77, 0.75, 0.71)     # what the camera sees past the ground: the lit ground's colour, so no hard horizon


def _flush_output(*_args):
    """Flush Python and C stdio so Cycles' Sample X/Y lines reach the log during a render (H521)."""
    sys.stdout.flush()
    sys.stderr.flush()
    try:
        ctypes.CDLL(None).fflush(None)
    except Exception:
        pass


def to_blender(v):
    """Godot's and glTF's Y-up metres to Blender's Z-up."""
    return Vector((v[0], -v[2], v[1]))


def use_gpu():
    """Cycles on the Mac's GPU when it has one; the same picture on the CPU otherwise."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
    except TypeError:
        return False
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    for d in prefs.devices:
        d.use = d.type == "METAL"
    return bool(gpus)


# ---------- wood ----------
def picture_material(name, image_path, extension):
    """A wood surface from one picture, laid out by the mesh's UVs."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surface = nodes["Principled BSDF"]
    surface.inputs["Roughness"].default_value = 0.55
    surface.inputs["Specular IOR Level"].default_value = 0.35
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(image_path, check_existing=True)
    tex.extension = extension
    links.new(tex.outputs["Color"], surface.inputs["Base Color"])
    return mat


def wood_look(mat):
    """{side, end, side_size, end_size, end_aspect, grain_v} for a glb material with a wood's pictures, else None."""
    side, end = mat.get("texture"), mat.get("end_texture")
    if not side or not end or not os.path.exists(side) or not os.path.exists(end):
        return None
    end_mat = picture_material(mat.name + " end", end, "MIRROR")     # mirrored at each repeat, so the seams meet
    width, height = bpy.data.images.load(end, check_existing=True).size
    return {"side": picture_material(mat.name + " side", side, "REPEAT"), "end": end_mat,
            "side_size": mat["texture_size_mm"] / 1000.0, "end_size": mat["end_size_mm"] / 1000.0,
            "end_aspect": height / max(width, 1), "grain_v": mat.get("texture_grain_along") == "v"}


def lay_wood(obj, look, number):
    """Give a board's faces their side or end picture and their place on it (wood.gdshader's fragment)."""
    grain = Vector(obj["grain_zup"]).normalized()
    across = Vector(obj["across_zup"])
    across = (across - grain * across.dot(grain)).normalized()
    thick = grain.cross(across)
    shift = Vector(((number * 0.6180) % 1.0, (number * 0.4142) % 1.0))    # per board, so copies don't look stamped
    mesh = obj.data
    mesh.materials.clear()
    mesh.materials.append(look["side"])
    mesh.materials.append(look["end"])
    uv = (mesh.uv_layers.active or mesh.uv_layers.new()).data
    turn = obj.matrix_world.to_3x3()
    for poly in mesh.polygons:
        n = (turn @ poly.normal).normalized()
        ends = abs(n.dot(grain)) > END_GRAIN_COS
        poly.material_index = 1 if ends else 0
        side = None if ends else n.cross(grain).normalized()
        for i in poly.loop_indices:
            p = obj.matrix_world @ mesh.vertices[mesh.loops[i].vertex_index].co
            if ends:
                at = Vector((p.dot(across), p.dot(thick))) / look["end_size"] + shift
                at.y /= look["end_aspect"]
            else:
                at = Vector((p.dot(grain), p.dot(side))) / look["side_size"] + shift
                if look["grain_v"]:
                    at = at.yx
            uv[i].uv = (at.x, 1.0 - at.y)          # Blender's v runs up, Godot's down


# ---------- the scene ----------
def load_boards(glb):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.import_scene.gltf(filepath=glb)
    boards = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not boards:
        raise RuntimeError("no boards to render")
    looks = {}
    for number, obj in enumerate(sorted(boards, key=lambda o: o.name)):
        mat = obj.data.materials[0] if obj.data.materials else None
        if mat is None:
            continue
        if mat.name not in looks:
            looks[mat.name] = wood_look(mat)
        if looks[mat.name]:
            lay_wood(obj, looks[mat.name], number)
    return boards


def box_of(boards):
    corners = [o.matrix_world @ Vector(c) for o in boards for c in o.bound_box]
    lo = Vector([min(c[i] for c in corners) for i in range(3)])
    hi = Vector([max(c[i] for c in corners) for i in range(3)])
    return lo, hi


def add_camera(cam, reach):
    data = bpy.data.cameras.new("Viewport")
    data.sensor_fit = "VERTICAL"                   # Godot's fov is the height's
    data.angle = math.radians(cam["fov"])
    data.clip_start = 0.005
    data.clip_end = reach
    obj = bpy.data.objects.new("Viewport", data)
    right, up, back = (to_blender(cam[k]) for k in ("right", "up", "back"))
    obj.matrix_world = Matrix.Translation(to_blender(cam["position"])) @ Matrix((right, up, back)).transposed().to_4x4()
    bpy.context.collection.objects.link(obj)
    bpy.context.scene.camera = obj
    return obj


def add_ground(lo, hi, size):
    mesh = bpy.data.meshes.new("Ground")
    x, y = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    z = lo.z - 0.0002                              # a hair under the boards, so their undersides don't flicker in it
    mesh.from_pydata([(x - size, y - size, z), (x + size, y - size, z), (x + size, y + size, z), (x - size, y + size, z)],
                     [], [(0, 1, 2, 3)])
    mat = bpy.data.materials.new("Ground")
    mat.use_nodes = True
    surface = mat.node_tree.nodes["Principled BSDF"]
    surface.inputs["Base Color"].default_value = (*GROUND_COLOR, 1)
    surface.inputs["Roughness"].default_value = 0.9
    mesh.materials.append(mat)
    bpy.context.collection.objects.link(bpy.data.objects.new("Ground", mesh))


def add_light(camera):
    """A pale sky all round, and one wide sun over the camera's left shoulder, so the faces you see are lit."""
    world = bpy.data.worlds.new("Sky")
    world.use_nodes = True
    sky = world.node_tree.nodes["Background"]
    sky.inputs["Color"].default_value = (*SKY_COLOR, 1)
    sky.inputs["Strength"].default_value = 0.65
    nodes, links = world.node_tree.nodes, world.node_tree.links
    backdrop, mix, rays = (nodes.new(k) for k in ("ShaderNodeBackground", "ShaderNodeMixShader", "ShaderNodeLightPath"))
    backdrop.inputs["Color"].default_value = (*BACKDROP_COLOR, 1)
    links.new(rays.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(sky.outputs[0], mix.inputs[1])
    links.new(backdrop.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])
    bpy.context.scene.world = world
    sun = bpy.data.lights.new("Sun", "SUN")
    sun.energy = 2.6
    sun.angle = math.radians(18)                   # wide: the shadow's edge is soft
    sun.color = (1.0, 0.96, 0.9)
    obj = bpy.data.objects.new("Sun", sun)
    turn = camera.matrix_world.to_3x3()
    back = turn.col[2]
    flat = Vector((back.x, back.y, 0))
    flat = flat.normalized() if flat.length > 1e-3 else -turn.col[1]
    toward = flat * 0.8 - turn.col[0] * 0.7 + Vector((0, 0, 1.25))
    obj.rotation_euler = toward.to_track_quat("Z", "Y").to_euler()
    bpy.context.collection.objects.link(obj)


def render(job):
    boards = load_boards(job["glb"])
    lo, hi = box_of(boards)
    size = max((hi - lo).length, 0.1)
    eye = to_blender(job["camera"]["position"])
    reach = max(200.0 * size, 20.0 * (eye - (lo + hi) / 2).length)
    camera = add_camera(job["camera"], reach)
    if eye.z > lo.z:                               # seen from underneath, a ground would hide the model
        add_ground(lo, hi, reach / 2)
    add_light(camera)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU" if use_gpu() else "CPU"
    scene.cycles.samples = int(job.get("samples", SAMPLES))
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "Standard"    # the wood's own colours, as the window shows them
    scene.render.resolution_x, scene.render.resolution_y = (int(n) for n in job["size"])
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    part = job["png"][:-len(".png")] + ".part.png"
    scene.render.filepath = part
    bpy.app.handlers.render_stats.append(_flush_output)
    try:
        bpy.ops.render.render(write_still=True)
    finally:
        if _flush_output in bpy.app.handlers.render_stats:
            bpy.app.handlers.render_stats.remove(_flush_output)
        _flush_output()
    os.replace(part, job["png"])


def main():
    with open(sys.argv[sys.argv.index("--") + 1], encoding="utf-8") as f:
        job = json.load(f)
    log = os.open(job["log"], os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)      # a pipe nobody reads would fill and stop Blender
    os.dup2(log, 1)
    os.dup2(log, 2)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(line_buffering=True)
    try:
        render(job)
    except Exception as exc:
        sys.stdout.flush()
        os.write(2, f"RENDER FAILED: {exc}\n".replace("\n", " ").strip().encode() + b"\n")
        raise SystemExit(1)


main()
