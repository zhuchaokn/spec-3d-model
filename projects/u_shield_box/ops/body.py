"""Cut the chamber, C tracks and paired assembly entry into a single textured blank."""
from math import asin, ceil, cos, hypot, radians, sin, tan

from u_shield_geometry import RailPath, boolean, chamfer_rect, mesh_object, prism, ring_faces, to_scene_units


def textured_blank(name, p):
    polygon = chamfer_rect(p["width"], p["depth"], p["chamfer"])
    edges = [(b[0]-a[0], b[1]-a[1]) for a, b in zip(polygon, polygon[1:]+polygon[:1])]
    lengths = [hypot(*edge) for edge in edges]
    normals = [(dy/m, -dx/m) for (dx, dy), m in zip(edges, lengths, strict=True)]
    perimeter, samples = 0, []
    for i, ((x, y), (dx, dy), (nx, ny), span) in enumerate(zip(polygon, edges, normals, lengths, strict=True)):
        px, py = normals[i-1]
        dot = 1+px*nx+py*ny
        sections = ceil(span/(p["rib_width"]/5))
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


def slot_profile(path, end, radius):
    samples = [path.point(s) for s in path.samples(0, end, .12)]
    lower = [(x-nx*radius, z-nz*radius) for x,z,nx,nz in samples]
    upper = [(x+nx*radius, z+nz*radius) for x,z,nx,nz in reversed(samples)]
    return lower+upper


def entry_profile(p):
    theta = radians(p["entry_angle"])
    bottom = (p["entry_x"], p["entry_z"])
    high = p["height"]+1.5
    top = (bottom[0]+(high-bottom[1])*tan(theta), high)
    nx, nz = cos(theta)*p["entry_width"]/2, -sin(theta)*p["entry_width"]/2
    return [(bottom[0]-nx,bottom[1]-nz), (bottom[0]+nx,bottom[1]+nz),
            (top[0]+nx,top[1]+nz), (top[0]-nx,top[1]-nz)]


def notch_profile(p):
    half = p["thumb_width"]/2
    curve = []
    for i in range(81):
        y = half*(i/40-1)
        t = 1-abs(y)/half
        z = p["height"]-p["thumb_drop"]*t*t*(3-2*t)
        curve.append((y,z))
    return curve+[(half,p["height"]+1), (-half,p["height"]+1)]


def run(ctx):
    p = ctx.params
    w,d = p["net_w"]/2, p["net_d"]/2
    high = p["height"]+2
    path = RailPath(p)
    body = textured_blank(ctx.name, p)
    cavity = prism("Net chamber", rectangle(-w,w,-d,d), p["floor"], high)
    boolean(body, cavity, "DIFFERENCE")
    end = path.straight_out+p["radius"]*asin(p["park"])+p["stop_clearance"]
    slot = prism("Continuous guide", slot_profile(path, end, p["slot"]/2),
                 -p["span"]/2, p["span"]/2, plane="xz")
    boolean(body, slot, "DIFFERENCE")
    # Remove the inner rim across the full mouth, including the ends of the
    # narrower finger notch. The C rails begin beyond this opening.
    mouth_clear = d+.025
    left_rim = prism("Left rim clearance",
                      rectangle(-w-p["radius"]-.1, -w+.1, -mouth_clear, mouth_clear),
                      p["height"]-p["thumb_drop"], high)
    boolean(body, left_rim, "DIFFERENCE")
    pocket_edge = w+p["radius"]+p["slot"]/2+.025
    pocket = prism("Open right pocket", rectangle(w-.1,pocket_edge,-mouth_clear,mouth_clear),
                   p["height"]-p["right_pocket_depth"], high)
    boolean(body, pocket, "DIFFERENCE")
    # Expose the right drop from above at both tongue edges. The lower ledges
    # beyond the mouth stop the tongue below its nominal closed position.
    drop = prism("Open right rail drop",
                 rectangle(w-.025,pocket_edge,-p["span"]/2-.025,p["span"]/2+.025),
                 p["right_guide_floor"], high)
    boolean(body, drop, "DIFFERENCE")
    # Cut through the entire upper lip. The lower end lies inside the running
    # slot, leaving the lower lip intact.
    entry = prism("Aligned entry slots", entry_profile(p), -p["depth"]/2-.5,
                  p["depth"]/2+.5, plane="xz")
    boolean(body, entry, "DIFFERENCE")

    profile = notch_profile(p)
    for sign in (-1,1):
        x0,x1 = sorted((sign*(w-.1),sign*(p["width"]/2+2)))
        notch = prism("Finger notch", profile, x0, x1, plane="yz")
        boolean(body, notch, "DIFFERENCE")
    to_scene_units(body, ctx.center)
