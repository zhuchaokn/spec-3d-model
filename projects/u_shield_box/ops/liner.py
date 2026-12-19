"""Model a liner half with a continuous top / return slot cut through its guide edge."""
from math import asin, sqrt

from u_shield_geometry import RailPath, boolean, chamfer_rect, prism, to_scene_units


def band(path, lo, hi, low, high):
    points = [path.point(s) for s in path.samples(lo, hi, .18)]
    inside = [(x+nx*low, z+nz*low) for x, z, nx, nz in points]
    outside = [(x+nx*high(nz), z+nz*high(nz)) for x, z, nx, nz in reversed(points)]
    return inside + outside


def run(ctx):
    p = ctx.params
    w, d = p["net_w"]/2, p["net_d"]/2
    x = w+p["inner_wall"]
    face = d+p["liner_face"]
    path = RailPath(p)
    wall = [(-x,0), (-w,0), (-w,d), (w,d), (w,0), (x,0), (x,face), (-x,face)]
    overlap_top = path.top-p["slot"]/2-.15
    liner = prism(ctx.name, wall, p["floor"], overlap_top)
    outer_height = p["track_top"]-path.top
    def outer_edge(nz):
        return .96 + (outer_height-.96)*nz*nz

    blank = band(path, p["floor"]-p["track_bottom"]+.015, path.end+.8, -1.25, outer_edge)
    rail = prism("Rail stock", blank, d, p["depth"]/2-p["outer_wall"]-.025, plane="xz")
    boolean(liner, rail, "UNION")

    radius = p["slot"]/2
    closed_tip = path.straight_out + p["radius"]*asin(p["park"])
    slot_end = closed_tip + p["closed_stop_clearance"]
    slot = band(path, 0, slot_end, -radius, lambda nz: radius)
    # At the ends the full-width tongue dips across the inner sidewall.
    cutter = prism("Slot sweep", slot, -1, p["depth"]/2, plane="xz")
    boolean(liner, cutter, "DIFFERENCE")

    inset = p["outer_wall"]+p["fit"]
    fit_outline = chamfer_rect(p["width"]-2*inset, p["depth"]-2*inset, p["chamfer"]-(2-sqrt(2))*inset)
    fit = prism("Shell fit envelope", fit_outline, p["floor"]-.1, p["track_top"]+.18)
    boolean(liner, fit, "INTERSECT")
    to_scene_units(liner, ctx.center)
