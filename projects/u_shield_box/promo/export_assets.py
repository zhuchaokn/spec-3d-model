"""Export public web assets from the checked print model and registry with Blender."""
import json
import base64
import gzip
from struct import Struct, pack
import sys
from pathlib import Path

import bpy

PROJECT = Path(__file__).resolve().parents[1]
SITE = PROJECT / "output" / "promo"
ASSETS = SITE / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT.parents[1] / "lib"))
import engine

registry = json.loads((PROJECT / "model.json").read_text())
params = engine.resolve_constants(registry["constants"])
keys = ("NET_W", "PATH_TOP", "TRACK_BOTTOM", "RIGHT_FLOOR", "RADIUS",
        "CLOSED_STOP_CLEARANCE", "TONGUE_L", "TONGUE_W", "WEB_T", "SLAT_T",
        "SLAT_L", "WEB_L", "SLAT_BEVEL")
(ASSETS / "motion.json").write_text(json.dumps({k: params[k] for k in keys}))

obj = bpy.data.objects["Box body"]
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
obj.location = (0, 0, 0)
bpy.context.view_layer.objects.active = obj
# Simplify only the in-memory export copy. The printed grooves and all motion
# parameters still come from the original model.
faces_before = len(obj.data.polygons)
preview_mesh = obj.modifiers.new("Web display mesh", "DECIMATE")
preview_mesh.ratio = 0.21
bpy.ops.object.modifier_apply(modifier=preview_mesh.name)
print(f"Web mesh: {faces_before:,} → {len(obj.data.polygons):,} polygons")

# The browser reads an indexed mesh with 0.002 mm position precision. Split
# normals preserve the distinction between flat walls and shaped surfaces.
mesh = obj.data
mesh.calc_loop_triangles()
normal_buffer = mesh.corner_normals
vertex_layout = Struct("<3h3b")
vertices = {}
vertex_data = bytearray()
triangles = []
for triangle in mesh.loop_triangles:
    for corner in triangle.loops:
        position = mesh.vertices[mesh.loops[corner].vertex_index].co
        normal = normal_buffer[corner].vector
        item = vertex_layout.pack(
            *(round(v * 500_000) for v in position),
            *(round(max(-1, min(1, v)) * 127) for v in normal),
        )
        if item not in vertices:
            vertices[item] = len(vertices)
            vertex_data.extend(item)
        triangles.append(vertices[item])

index_layout = "H" if len(vertices) <= 65_536 else "I"
header = pack("<II", len(vertices), len(triangles))
indices = pack(f"<{len(triangles)}{index_layout}", *triangles)
packed = gzip.compress(header + vertex_data + indices, compresslevel=9, mtime=0)
(ASSETS / "model.txt").write_bytes(base64.b64encode(packed))

print_file = PROJECT / "output" / "u_shield_box_P2S.3mf"
(ASSETS / "print-project.txt").write_bytes(base64.b64encode(print_file.read_bytes()))
