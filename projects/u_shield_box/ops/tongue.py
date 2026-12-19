"""Flat TPU part and two assembled states sampled by arc length."""
from math import acos, asin, ceil

from u_shield_geometry import RailPath, mesh_object, ring_faces, to_scene_units


def run(ctx):
    p = ctx.params
    path = RailPath(p)
    length, mode = p["length"], p["mode"]
    if mode == "flat":
        base = -length/2
    else:
        end = (path.vertical+p["radius"]*acos(p["park"]) if mode == "open"
               else path.straight_out+p["radius"]*asin(p["park"]))
        base = end-length
        if base < 0:
            raise ValueError(f"{mode} tongue runs below the storage stop by {-base:.3f} mm")

    shoulder = length-p["lead"]
    blend_start = shoulder-p["blend"]
    if mode == "flat":
        samples = [0, blend_start, shoulder, length]
    else:
        samples = [s-base for s in path.samples(base, base+length, .22, (base+blend_start, base+shoulder))]

    rings = []
    for s in samples:
        blend = min(1, max(0, (s-blend_start)/p["blend"]))
        thickness = p["thick"]+(p["lead_thick"]-p["thick"])*blend
        if mode == "flat":
            x, z, nx, nz = base+s, thickness/2, 0, 1
        else:
            x, z, nx, nz = path.point(base+s)
        rings.append([(x+nx*n*thickness/2, y*p["width"]/2, z+nz*n*thickness/2)
                      for n,y in [(-1,-1), (-1,1), (1,1), (1,-1)]])
    vertices = [v for ring in rings for v in ring]
    faces = ring_faces(4, len(rings))
    n = len(vertices)
    faces.extend([(3,2,1,0), (n-4,n-3,n-2,n-1)])
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
