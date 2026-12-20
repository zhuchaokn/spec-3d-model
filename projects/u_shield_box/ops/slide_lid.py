"""Create a flat, flush-fitting lid with shallow transverse thumb ribs."""
from math import asin, cos, pi, sin, sqrt

from u_shield_geometry import boolean, mesh_object, prism, ring_faces, to_scene_units


def spring_relief(p, half, root, taper):
    """Cut the tilted arm free while leaving its rounded attachment intact."""
    start = p["spring_left"]
    slit = p["spring_gap"]
    edge = half-p["spring_width"]
    lower_taper = p["spring_gap_at_head"]-slit-p["spring_out_at_head"]
    span = root-p["catch_x"]
    center = edge-slit/2
    outside = half+p["catch_rise"]+taper(start)+.4
    return (
        [(start,edge-slit-lower_taper*(root-start)/span-p["spring_tip_relief"]),
         (p["catch_x"],edge-slit-lower_taper)] +
        [(root+slit/2*cos(i*pi/12-pi/2),center+slit/2*sin(i*pi/12-pi/2))
         for i in range(13)] +
        [(start+slit,edge+taper(start+slit)),(start+slit,outside),(start,outside)]
    )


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
    ridge_inner, edge_z = p["edge_inner"], p["edge_thick"]
    count = int(p["grip_count"])
    first = -(count-1)*pitch/2
    rib_half = p["grip_width"]/2
    # Each rib reaches both side edges. The bottom is flat for printing.
    positions = {xmin+radius*(1-sin(i*asin(1)/12)) for i in range(13)}
    positions.add(xmax)
    catch, catch_half = p["catch_x"], p["catch_half"]
    spring_start = p["spring_left"]+p["spring_gap"]
    root = p["spring_left"]+p["spring_length"]-p["spring_gap"]/2

    def taper(x):
        return p["spring_out_at_head"]*max(0,root-x)/(root-catch)

    # The free end sits outside the original edge. The cut removes the jump there.
    positions.update((p["spring_left"], spring_start, root))
    positions.update(catch+catch_half*i/8 for i in range(-8,9))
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
        head_position = abs(x-catch)/catch_half
        head = p["catch_rise"]*(1+cos(pi*min(1,head_position)))/2
        outer = edge+head
        if x >= spring_start:
            outer += taper(x)
        section = [(-edge,0), (outer,0), (outer,edge_z),
                   (ridge_inner,edge_z),(ridge_inner,flat_z+z),
                   (-ridge_inner,flat_z+z),(-ridge_inner,edge_z),(-edge,edge_z)]
        vertices.extend((x,y,height) for y,height in section)
    n = len(section)
    faces = ring_faces(n, len(positions))
    faces.extend([tuple(reversed(range(n))), tuple(range(len(vertices)-n,len(vertices)))])
    obj = mesh_object(ctx.name, vertices, faces)
    relief = prism("Spring release", spring_relief(p, half, root, taper), -.1, edge_z+.1)
    boolean(obj, relief, "DIFFERENCE")
    to_scene_units(obj, ctx.center)
