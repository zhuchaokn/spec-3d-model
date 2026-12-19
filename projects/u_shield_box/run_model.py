"""Run the project registry in Blender 4.5, in the GUI or in background mode."""
import importlib
import os
import sys

import bpy

if "__file__" in globals():
    PROJ = os.path.dirname(os.path.abspath(__file__))
else:
    PROJ = os.path.join(os.environ["SPEC3D_ROOT"], "projects", "u_shield_box")
LIB = os.path.join(os.path.dirname(os.path.dirname(PROJ)), "lib")
OPS = os.path.join(PROJ, "ops")

for folder in (LIB, OPS):
    if folder not in sys.path:
        sys.path.insert(0, folder)

import engine
import u_shield_geometry
import s3d

for module in (engine, u_shield_geometry, s3d):
    importlib.reload(module)

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

s3d.set_cm_units()
bpy.context.scene.unit_settings.length_unit = "MILLIMETERS"
engine.run_model(os.path.join(PROJ, "model.json"), lib_dir=LIB)
