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
    grip_half = p["grip_length"]/2
    rise = p["grip_rise"]
    slope = p["grip_width"]/4
    pitch = p["grip_pitch"]
    # Each cross section outlines the plate. The top crosses the grip width
    # with sloped sides and the bottom remains flat on the print bed.
    positions = {xmin+radius*(1-sin(i*asin(1)/12)): 0 for i in range(13)}
    positions[xmax] = 0
    for i in range(int(p["grip_count"])):
        middle = (i-(p["grip_count"]-1)/2)*pitch
        edge = p["grip_width"]/2
        positions.update({middle-edge:0, middle-edge+slope:rise,
                          middle+edge-slope:rise, middle+edge:0})

    vertices = []
    for x, z in sorted(positions.items()):
        end_delta = max(0, xmin+radius-x)
        edge = half-radius+sqrt(max(0, radius*radius-end_delta*end_delta))
        section = [(-edge,0), (edge,0), (edge,flat_z),
                   (grip_half,flat_z), (grip_half-slope,flat_z+z),
                   (-grip_half+slope,flat_z+z), (-grip_half,flat_z),
                   (-edge,flat_z)]
        vertices.extend((x,y,height) for y,height in section)
    n = len(section)
    faces = ring_faces(n, len(positions))
    faces.extend([tuple(reversed(range(n))), tuple(range(len(vertices)-n,len(vertices)))])
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
