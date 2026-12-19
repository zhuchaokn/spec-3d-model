"""A single closed shell with ribs sampled continuously around its perimeter."""
from math import ceil, hypot, isclose

from u_shield_geometry import chamfer_rect, mesh_object, ring_faces, to_scene_units


def perimeter_samples(polygon, step, split_x):
    vectors = [(bx-ax, by-ay) for (ax, ay), (bx, by) in zip(polygon, polygon[1:]+polygon[:1])]
    normals = [(dy/hypot(dx,dy), -dx/hypot(dx,dy)) for dx, dy in vectors]
    samples, distance = [], 0
    for edge, ((x, y), (dx, dy), (nx, ny)) in enumerate(zip(polygon, vectors, normals)):
        px, py = normals[edge-1]
        dot = 1+nx*px+ny*py
        length = hypot(dx, dy)
        count = ceil(length/step)
        fractions = [i/count for i in range(count)]
        if dy == 0 and min(x, x+dx) < split_x < max(x, x+dx):
            split = (split_x-x)/dx
            fractions = sorted([t for t in fractions if not isclose(t, split, abs_tol=1e-10)] + [split])
        for t in fractions:
            ox, oy = (nx, ny) if t else ((nx+px)/dot, (ny+py)/dot)
            samples.append((x+t*dx, y+t*dy, ox, oy, distance+t*length))
        distance += length
    return samples, distance


def fan(vertices, faces, boundary, center):
    hub = len(vertices)
    vertices.append(center)
    faces.extend((hub, a, b) for a, b in zip(boundary, boundary[1:]+boundary[:1]))


def run(ctx):
    p = ctx.params
    outline = chamfer_rect(p["width"], p["depth"], p["chamfer"])
    split_x = p["right_fill_inner"]
    samples, perimeter = perimeter_samples(outline, p["rib_width"]/5, split_x)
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
    pocket_floor = p["height"]-p["right_pocket_depth"]
    inner = [(x-nx*p["wall"], y-ny*p["wall"]) for x, y, nx, ny, _ in samples]
    rings.append([(a, b, rim_height(x, y))
                  for (a, b), (x, y, *_) in zip(inner, samples, strict=True)])
    rings.append([(x, y, pocket_floor) for x, y in inner])
    n = len(samples)
    vertices = [vertex for ring in rings for vertex in ring]
    faces = ring_faces(n, len(rings))
    first, last = [i for i, (x, _) in enumerate(inner) if isclose(x, split_x, abs_tol=1e-8)]
    step_base = (len(rings)-1)*n
    # The right part terminates at a shelf. The other part continues down to the bottom.
    right = [step_base+i for i in range(first, last+1)]
    fan(vertices, faces, right, ((split_x+p["width"]/2-p["wall"])/2, 0, pocket_floor))
    left = list(range(last, n)) + list(range(first+1))
    floor_start = len(vertices)
    vertices.extend((*inner[i], p["floor"]) for i in left)
    m = len(left)
    for j, i in enumerate(left):
        k = (j+1)%m
        faces.append((step_base+i, step_base+left[k], floor_start+k, floor_start+j))
    fan(vertices, faces, list(range(floor_start, floor_start+m)), (0, 0, p["floor"]))
    fan(vertices, faces, list(range(n)), (0, 0, 0))
    obj = mesh_object(ctx.name, vertices, faces)
    to_scene_units(obj, ctx.center)
