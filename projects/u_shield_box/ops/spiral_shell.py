"""A single closed shell with ribs sampled continuously around its perimeter."""
from math import ceil, hypot

from u_shield_geometry import chamfer_rect, mesh_object, ring_faces, to_scene_units


def perimeter_samples(polygon, step):
    vectors = [(bx-ax, by-ay) for (ax, ay), (bx, by) in zip(polygon, polygon[1:]+polygon[:1])]
    normals = [(dy/hypot(dx,dy), -dx/hypot(dx,dy)) for dx, dy in vectors]
    samples, distance = [], 0
    for edge, ((x, y), (dx, dy), (nx, ny)) in enumerate(zip(polygon, vectors, normals)):
        px, py = normals[edge-1]
        dot = 1+nx*px+ny*py
        length = hypot(dx, dy)
        count = ceil(length/step)
        for i in range(count):
            t = i/count
            ox, oy = (nx, ny) if i else ((nx+px)/dot, (ny+py)/dot)
            samples.append((x+t*dx, y+t*dy, ox, oy, distance+t*length))
        distance += length
    return samples, distance


def run(ctx):
    p = ctx.params
    outline = chamfer_rect(p["width"], p["depth"], p["chamfer"])
    samples, perimeter = perimeter_samples(outline, p["rib_width"]/5)
    pitch = perimeter/p["ribs"]
    lo, hi = p["rib_start"], p["rib_end"]
    intervals = ceil((hi-lo)/.32)
    levels = sorted({0, lo, lo+p["taper"], hi-p["taper"], hi, p["height"],
                     *(lo+(hi-lo)*i/intervals for i in range(1, intervals))})
    rings = []

    def rim_height(x, y):
        if abs(x) < p["width"]/2-1e-6:
            return p["height"]
        t = max(0, 1-abs(y)/(p["thumb_width"]/2))
        return p["height"]-p["thumb_drop"]*t*t*(3-2*t)

    for z in levels:
        taper = max(0, min(1, (z-lo)/p["taper"], (hi-z)/p["taper"]))
        shift = p["drift"]*(z-lo)/(hi-lo)
        ring = []
        for x, y, nx, ny, s in samples:
            phase = abs((s-shift+pitch/2)%pitch-pitch/2)/(p["rib_width"]/2)
            rib = p["rise"]*taper*max(0, 1-phase*phase)**2
            surface_z = rim_height(x, y) if z == p["height"] else z
            ring.append((x+nx*rib, y+ny*rib, surface_z))
        rings.append(ring)
    for z in (p["height"], p["floor"]):
        rings.append([(x-nx*p["wall"], y-ny*p["wall"],
                       rim_height(x, y) if z == p["height"] else z)
                      for x, y, nx, ny, _ in samples])
    n = len(samples)
    vertices = [vertex for ring in rings for vertex in ring]
    faces = ring_faces(n, len(rings))
    # Triangle fans retain every boundary segment even along straight wall runs.
    for ring_index, z in [(0, 0), (len(rings)-1, p["floor"])]:
        center = len(vertices)
        vertices.append((0, 0, z))
        base = ring_index*n
        faces.extend((center, base+i, base+(i+1)%n) for i in range(n))
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
