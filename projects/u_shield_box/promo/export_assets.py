"""Export public web assets from the checked print model and registry with Blender."""
import json
import base64
import gzip
import sys
from tempfile import TemporaryDirectory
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
# LightPage serves text assets. Decoding restores the original GLB and 3MF bytes.
with TemporaryDirectory() as tmp:
    model = Path(tmp) / "box.glb"
    bpy.ops.export_scene.gltf(filepath=str(model), export_format="GLB",
                              use_selection=True, export_yup=False, export_normals=True,
                              export_materials="NONE", export_texcoords=False)
    packed = gzip.compress(model.read_bytes(), compresslevel=6, mtime=0)
    (ASSETS / "model.txt").write_bytes(base64.b64encode(packed))

print_file = PROJECT / "output" / "u_shield_box_P2S.3mf"
(ASSETS / "print-project.txt").write_bytes(base64.b64encode(print_file.read_bytes()))
