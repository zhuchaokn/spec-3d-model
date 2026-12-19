"""Create a flat, flush-fitting lid with shallow transverse thumb ribs."""
from math import asin, sin, sqrt

from u_shield_geometry import mesh_object, ring_faces, to_scene_units


def run(ctx):
    p = ctx.params
    xmin = -p["length"]/2
    xmax = -xmin
    half = p["width"]/2
    radius = p["left_radius"]
    flat_z = p["thick"]
    rise = p["grip_rise"]
    slope = p["grip_bevel"]
    pitch = p["grip_pitch"]
    count = int(p["grip_count"])
    first = -(count-1)*pitch/2
    rib_half = p["grip_width"]/2
    # Each rib reaches both side edges. The bottom is flat for printing.
    positions = {xmin+radius*(1-sin(i*asin(1)/12)) for i in range(13)}
    positions.add(xmax)
    for i in range(count):
        middle = first+i*pitch
        positions.update((middle-rib_half, middle-rib_half+slope,
                          middle+rib_half-slope, middle+rib_half))

    vertices = []
    for x in sorted(positions):
        nearest = min(count-1,max(0,round((x-first)/pitch)))
        offset = abs(x-(first+nearest*pitch))
        z = rise*min(1,max(0,(rib_half-offset)/slope))
        end_delta = max(0, xmin+radius-x)
        edge = half-radius+sqrt(max(0, radius*radius-end_delta*end_delta))
        section = [(-edge,0), (edge,0), (edge,flat_z+z), (-edge,flat_z+z)]
        vertices.extend((x,y,height) for y,height in section)
    n = len(section)
    faces = ring_faces(n, len(positions))
    faces.extend([tuple(reversed(range(n))), tuple(range(len(vertices)-n,len(vertices)))])
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
