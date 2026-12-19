"""Check the first prototype and save print pieces plus two assembled states."""
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from u_shield_geometry import MM
import s3d


def inspect(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bad = sum(not edge.is_manifold for edge in bm.edges)
    loose = set(bm.verts)
    islands = 0
    while loose:
        stack = [loose.pop()]
        islands += 1
        while stack:
            for edge in stack.pop().link_edges:
                for vertex in edge.verts:
                    if vertex in loose:
                        loose.remove(vertex)
                        stack.append(vertex)
    volume = bm.calc_volume(signed=True)
    bm.free()
    dims = tuple(round(v/MM, 3) for v in obj.dimensions)
    print(f"CHECK {obj.name}: {dims} mm, {bad} non-manifold edges, {islands} component")
    if bad or islands != 1 or volume <= 0:
        raise ValueError(f"Invalid solid: {obj.name}")


def surface(obj):
    return BVHTree.FromPolygons([v.co/MM for v in obj.data.vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


def export_mm(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    status = bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True, global_scale=1/MM)
    if "FINISHED" not in status:
        raise RuntimeError(f"STL export failed: {path}")


def put_in(obj, collection):
    for previous in list(obj.users_collection):
        previous.objects.unlink(obj)
    collection.objects.link(obj)


def collection(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


def view_settings(spacing):
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.region_3d.view_rotation = Vector((.25, -1, .85)).to_track_quat("Z", "Y")
            space.region_3d.view_perspective = "ORTHO"
            space.region_3d.view_location = (0, 0, .025)
            space.region_3d.view_distance = spacing*2.45
            space.clip_start = .0005
            space.overlay.show_overlays = False
            space.shading.color_type = "OBJECT"
            space.shading.show_cavity = True
            space.shading.cavity_type = "BOTH"


def run(ctx):
    p = ctx.params
    objs = {name: target["object"] for name, target in ctx.targets.items()}
    bpy.context.view_layer.update()
    for obj in objs.values():
        inspect(obj)
    pieces = [objs[name] for name in p["parts"]]
    displays = [objs[p["opened"]], objs[p["closed"]]]
    for part in pieces:
        fixed = surface(part)
        for lid in displays:
            overlap = fixed.overlap(surface(lid))
            count = len(overlap)
            print(f"FIT {part.name} / {lid.name}: {count} intersecting faces")
            if count:
                for a, b in overlap[:4]:
                    print([tuple(round(c/MM, 4) for c in part.data.vertices[i].co)
                           for i in part.data.polygons[a].vertices][:8],
                          [tuple(round(c/MM, 4) for c in lid.data.vertices[i].co)
                           for i in lid.data.polygons[b].vertices])
                raise ValueError(f"Nominal lid intersects {part.name}")

    folder = Path(ctx.proj_dir, p["out_dir"])
    folder.mkdir(exist_ok=True)
    flat = objs[p["flat"]]
    for part, file in zip([*pieces, flat], ("shell", "rear_guide", "front_guide", "tongue_tpu"), strict=True):
        export_mm(part, folder/f"{file}.stl")
    bpy.ops.object.select_all(action="DESELECT")

    storage = collection("Printable part · flat TPU tongue")
    put_in(flat, storage)
    storage.hide_viewport = True
    storage.hide_render = True

    palette = [(0.34,0.49,0.41,1), (0.62,0.69,0.61,1), (0.62,0.69,0.61,1)]
    spacing = p["spacing"]*MM
    for state, lid, factor in zip(("01 · Open", "02 · Closed"), displays, (-.5, .5), strict=True):
        group = collection(state)
        offset = factor*spacing
        for part, color in zip(pieces, palette, strict=True):
            obj = part if factor < 0 else part.copy()
            obj.color = color
            obj.location.x = offset
            put_in(obj, group)
        lid.color = (0.20,0.31,0.25,1)
        lid.location.x = offset
        put_in(lid, group)

    view_settings(spacing)
    bpy.context.preferences.filepaths.save_version = 0
    s3d.save_blend(str(folder/"u_shield_box.blend"))
