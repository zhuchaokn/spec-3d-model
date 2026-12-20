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


def deflected_vertices(obj, p, deflection):
    """Use a tapered displacement along the arm for the clearance envelope."""
    free_end = p["spring_left"]+p["spring_gap"]
    root = p["spring_left"]+p["spring_length"]-p["spring_gap"]/2
    inner = p["lid_width"]/2-p["spring_width"]
    span = root-p["catch_x"]
    vertices = []
    for vertex in obj.data.vertices:
        v = vertex.co/MM
        if free_end-.001 <= v.x < root:
            ratio = (root-v.x)/span
            if v.y >= inner+p["spring_out_at_head"]*ratio-.001:
                weight = ratio**2*(3-ratio)/2 if ratio <= 1 else 1+1.5*(ratio-1)
                v.y -= deflection*weight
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
    # Probe the guide where the previous design had a recess.
    catch_world = p["catch_x"]+p["closed_x"]
    half_span = p["span"]/2
    for delta in (-1.5, -.75, 0, .75, 1.5):
        point, _, _, _ = fixed.ray_cast((catch_world+delta, half_span-.5, p["lid_z"]+1),
                                        (0, 1, 0), 1)
        if point is None or abs(point.y-half_span) > .002:
            raise ValueError("Guide wall has a recess or inconsistent width")

    # Test centered and near each end of the lateral play, with a small
    # numerical clearance at the nominal bearing surfaces.
    play = (p["span"]-p["lid_width"])/2
    side = play-.01
    steps = ceil(p["travel"]/.5)
    for y in (-side, 0, side):
        flexed = deflected_vertices(flat, p, p["catch_flex"]+y+.02)
        spring_fixed = surface(flat, vertices=flexed)
        free_end = p["spring_left"]+p["spring_gap"]
        root = p["spring_left"]+p["spring_length"]-p["spring_gap"]/2
        # The lowered edge of the relief is continuous over the working arm.
        for x in (free_end+.02, p["catch_x"], (p["catch_x"]+root)/2):
            point, _, _, _ = spring_fixed.ray_cast((x, 0, .5), (0, 1, 0))
            if point is None:
                raise ValueError("Missing lid at spring relief")
            _, _, _, gap = spring_fixed.ray_cast(point+Vector((0,.002,0)), (0, 1, 0))
            if gap is None or gap < .05:
                raise ValueError(f"Spring pinches the relief at x={x:.2f} mm, gap={gap}")
        for i in range(steps+1):
            offset = p["travel"]*i/steps
            moving = surface(flat, (p["closed_x"]-.02-offset, y, p["lid_z"]+.04), flexed)
            if fixed.overlap(moving):
                raise ValueError(f"Lid intersects at {offset:.2f} mm from closed, y={y:.2f}")
    print(f"FIT smooth guide and {3*(steps+1)} poses with the spring compressed")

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
