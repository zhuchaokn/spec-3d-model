"""Build the continuous bidirectional TPU tambour in print and assembled positions."""
from bisect import bisect_right
from math import floor

from u_shield_geometry import RailPath, mesh_object, ring_faces, to_scene_units


def thickness_breaks(p):
    length, slat, web = p["length"], p["slat"], p["web"]
    count = floor((length+web)/(slat+web))
    tip = (length-(count*(slat+web)-web))/2
    thin, thick, bevel = p["thin"], p["thick"], p["bevel"]
    points = [(0,thin)]
    for i in range(count):
        start = tip+i*(slat+web)
        end = start+slat
        points.extend([(start,thin), (start+bevel,thick), (end-bevel,thick), (end,thin)])
    points.append((length,thin))
    return points


def run(ctx):
    p = ctx.params
    path = RailPath(p)
    length, mode = p["length"], p["mode"]
    breaks = thickness_breaks(p)
    distances, thicknesses = zip(*breaks, strict=True)
    if mode == "flat":
        base, samples = -length/2, distances
    else:
        end = (path.straight_in if mode == "open" else
               path.end+path.axis_z-p["right_floor"]-p["stop_clearance"])
        base = end-length
        if base < 0:
            raise ValueError(f"{mode} tongue runs below storage by {-base:.3f} mm")
        samples = [max(0,min(length,s-base))
                   for s in path.samples(base, end, .18, (base+d for d in distances))]

    half = p["thick"]/2
    rings = []
    for s in samples:
        index = min(len(distances)-2, bisect_right(distances,s)-1)
        low, high = distances[index:index+2]
        t = (s-low)/(high-low)
        thickness = thicknesses[index]+t*(thicknesses[index+1]-thicknesses[index])
        if mode == "flat":
            x,z,nx,nz = base+s,half,0,1
        else:
            x,z,nx,nz = path.point(base+s)
        rings.append([(x+nx*q, y*p["width"]/2, z+nz*q)
                      for q,y in [(-half,-1), (-half,1), (thickness-half,1), (thickness-half,-1)]])
    vertices = [v for ring in rings for v in ring]
    faces = ring_faces(4, len(rings))
    n = len(vertices)
    faces.extend([(3,2,1,0), (n-4,n-3,n-2,n-1)])
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
