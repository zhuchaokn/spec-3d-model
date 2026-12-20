"""Verify the assembled positions and save the two pieces in their print orientations."""
from math import ceil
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


def surface(obj, offset=(0, 0, 0), vertices=None):
    shift = Vector(offset)
    if vertices is None:
        vertices = [v.co/MM for v in obj.data.vertices]
    return BVHTree.FromPolygons([v + shift for v in vertices],
                                [tuple(p.vertices) for p in obj.data.polygons])


def relaxed_clearance_vertices(obj, p):
    """Approximate spring deflection for clearance checking, not a force simulation."""
    free_end = p["spring_left"]+p["spring_gap"]
    root = p["spring_left"]+p["spring_length"]-p["spring_gap"]/2
    inner = p["lid_width"]/2-p["spring_width"]
    span = root-p["catch_x"]
    vertices = []
    for vertex in obj.data.vertices:
        v = vertex.co/MM
        if free_end-.001 <= v.x < root and v.y >= inner-.001:
            weight = min(1.35, (root-v.x)/span)
            v.y -= p["catch_flex"]*weight**2
        vertices.append(v)
    return vertices


def export_mm(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    status = bpy.ops.wm.stl_export(filepath=str(path), export_selected_objects=True, global_scale=1/MM)
    if "FINISHED" not in status:
        raise RuntimeError(f"STL export failed: {path}")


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
    body = objs[p["body"]]
    flat = objs[p["flat"]]
    fixed = surface(body)
    # Sample just clear of the intentionally touching bearing surface and stop.
    steps = ceil(p["travel"]/.5)
    flexed = relaxed_clearance_vertices(flat, p)
    for i in range(steps+1):
        offset = p["travel"]*i/steps
        moving = surface(flat, (p["closed_x"]-.04-offset, 0, p["lid_z"]+.04),
                         flexed if i else None)
        if fixed.overlap(moving):
            raise ValueError(f"Lid intersects body at {offset:.2f} mm from closed")
    print(f"FIT closed latch and {steps} poses with the detent deflected")

    folder = Path(ctx.proj_dir, p["out_dir"])
    folder.mkdir(exist_ok=True)
    export_mm(body, folder/"body.stl")
    export_mm(flat, folder/"lid_pla.stl")
    bpy.ops.object.select_all(action="DESELECT")

    body.color = (0.34,0.49,0.41,1)
    flat.color = (0.20,0.31,0.25,1)
    spacing = p["spacing"]*MM
    body.location.x = -spacing/2
    flat.location.x = spacing/2

    view_settings(spacing)
    bpy.context.preferences.filepaths.save_version = 0
    s3d.save_blend(str(folder/"u_shield_box.blend"))
