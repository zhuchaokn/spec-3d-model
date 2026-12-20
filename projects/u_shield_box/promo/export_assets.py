"""Export public web assets from the checked print model and registry with Blender."""
import base64
import gzip
import json
from pathlib import Path
from struct import Struct, pack
import sys

import bpy

PROJECT = Path(__file__).resolve().parents[1]
ASSETS = PROJECT / "output" / "promo" / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT.parents[1] / "lib"))
import engine


def write_mesh(name, mesh):
    """Write an indexed display mesh with 0.002 mm precision and split normals."""
    mesh.calc_loop_triangles()
    normals = mesh.corner_normals
    vertex_layout = Struct("<3h3b")
    vertices = {}
    vertex_data = bytearray()
    triangles = []
    for triangle in mesh.loop_triangles:
        for corner in triangle.loops:
            position = mesh.vertices[mesh.loops[corner].vertex_index].co
            normal = normals[corner].vector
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
    (ASSETS / name).write_bytes(base64.b64encode(packed))


registry = json.loads((PROJECT / "model.json").read_text())
params = engine.resolve_constants(registry["constants"])
keys = ("TOP", "CLOSED_X", "LID_TRAVEL", "OUTER_W", "LID_W", "CATCH_X",
        "CATCH_HALF_L", "CATCH_RISE", "POCKET_HALF_L", "SLOT_SPAN",
        "SPRING_LEFT", "SPRING_L", "SPRING_GAP", "SPRING_W")
(ASSETS / "motion.json").write_text(json.dumps({k: params[k] for k in keys}))

body = bpy.data.objects["Box body"]
bpy.context.view_layer.objects.active = body
# This in-memory copy is for the web only. The print models stay untouched.
preview_mesh = body.modifiers.new("Web display mesh", "DECIMATE")
preview_mesh.ratio = 0.21
bpy.ops.object.modifier_apply(modifier=preview_mesh.name)
write_mesh("model.txt", body.data)
write_mesh("lid.txt", bpy.data.objects["Slide lid"].data)

print_file = PROJECT / "output" / "u_shield_box_P2S.3mf"
(ASSETS / "print-project.txt").write_bytes(base64.b64encode(print_file.read_bytes()))
