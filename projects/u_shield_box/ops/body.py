"""Cut an open chamber and horizontal rails into a single textured blank."""
from math import ceil, hypot

from u_shield_geometry import boolean, mesh_object, prism, ring_faces, rounded_rect, to_scene_units


def textured_blank(name, p):
    step = p["rib_width"]/5
    polygon = rounded_rect(p["width"], p["depth"], p["corner_radius"], step)
    edges = [(b[0]-a[0], b[1]-a[1]) for a, b in zip(polygon, polygon[1:]+polygon[:1])]
    lengths = [hypot(*edge) for edge in edges]
    normals = [(dy/m, -dx/m) for (dx, dy), m in zip(edges, lengths, strict=True)]
    perimeter, samples = 0, []
    for i, ((x, y), (dx, dy), (nx, ny), span) in enumerate(zip(polygon, edges, normals, lengths, strict=True)):
        px, py = normals[i-1]
        dot = 1+px*nx+py*ny
        sections = ceil(span/step)
        for sample in range(sections):
            t = sample/sections
            ox, oy = (nx, ny) if sample else ((nx+px)/dot, (ny+py)/dot)
            samples.append((x+t*dx, y+t*dy, ox, oy, perimeter+t*span))
        perimeter += span

    pitch = perimeter/p["ribs"]
    lo, hi = p["rib_start"], p["rib_end"]
    slices = ceil((hi-lo)/.32)
    levels = sorted({0, lo, lo+p["taper"], hi-p["taper"], hi, p["height"],
                     *(lo+(hi-lo)*i/slices for i in range(1, slices))})
    vertices = []
    for z in levels:
        taper = max(0, min(1, (z-lo)/p["taper"], (hi-z)/p["taper"]))
        shift = p["drift"]*(z-lo)/(hi-lo)
        for x, y, nx, ny, s in samples:
            if taper:
                phase = abs((s-shift+pitch/2)%pitch-pitch/2)/(p["rib_width"]/2)
                offset = p["rise"]*taper*max(0, 1-phase*phase)**2
            else:
                offset = 0
            vertices.append((x+nx*offset, y+ny*offset, z))

    n = len(samples)
    faces = ring_faces(n, len(levels))
    for base,z in ((0,0), (len(vertices)-n,p["height"])):
        hub = len(vertices)
        vertices.append((0,0,z))
        faces.extend((hub, base+i, base+(i+1)%n) for i in range(n))
    return mesh_object(name, vertices, faces)


def rectangle(x0, x1, y0, y1):
    return [(x0,y0), (x1,y0), (x1,y1), (x0,y1)]


def run(ctx):
    p = ctx.params
    w, d = p["net_w"]/2, p["net_d"]/2
    left = -p["width"]/2
    stop = p["width"]/2-p["stop_wall"]
    slot_lower = p["net_top"]
    slot_upper = slot_lower+p["slot"]
    half_span = p["span"]/2
    beyond = left-1
    body = textured_blank(ctx.name, p)

    cavity = prism("Net chamber", rectangle(-w,w,-d,d), p["floor"], p["height"]+1)
    boolean(body, cavity, "DIFFERENCE")
    # The lower cut defines both retaining grooves and their common end stop.
    lower = prism("Sliding clearance", rectangle(beyond,stop,-half_span,half_span),
                  slot_lower, slot_upper)
    boolean(body, lower, "DIFFERENCE")
    # Connect the retaining rails with a roof across the entrance and stop.
    top = prism("Open rail center",
                rectangle(left+p["entry_bridge"],stop-p["return_lip"],-d,d),
                slot_upper-.1,p["height"]+1)
    boolean(body, top, "DIFFERENCE")

    bevel = p["entry_bevel"]
    entry_x = left+bevel
    entry = [(beyond,-half_span-bevel), (left,-half_span-bevel), (entry_x,-half_span),
             (entry_x,half_span), (left,half_span+bevel), (beyond,half_span+bevel)]
    opening = prism("Flared rail entrance", entry, slot_lower, slot_upper)
    boolean(body, opening, "DIFFERENCE")

    cx, half = p["catch_x"], p["pocket_half_l"]
    pocket = prism("Detent pocket", rectangle(cx-half,cx+half,half_span-.15,
                                                half_span+p["pocket_depth"]),
                   slot_lower, slot_upper)
    boolean(body, pocket, "DIFFERENCE")
    to_scene_units(body, ctx.center)
