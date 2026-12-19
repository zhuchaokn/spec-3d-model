"""Project-local mesh construction. Profiles are in millimeters."""
import math

import bmesh
import bpy

MM = 0.001


def mesh_object(name, vertices, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.validate()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    recalc(obj)
    return obj


def recalc(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bm.calc_volume(signed=True) < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()


def ring_faces(size, count):
    return [
        (base+i, base+(i+1)%size, base+size+(i+1)%size, base+size+i)
        for base in range(0, size*(count-1), size)
        for i in range(size)
    ]


def prism(name, polygon, lo, hi, plane="xy"):
    if plane == "xy":
        vertices = [(a, b, t) for t in (lo, hi) for a, b in polygon]
    elif plane == "xz":
        vertices = [(a, t, b) for t in (lo, hi) for a, b in polygon]
    elif plane == "yz":
        vertices = [(t, a, b) for t in (lo, hi) for a, b in polygon]
    else:
        raise ValueError(f"Unsupported extrusion plane: {plane}")
    n = len(polygon)
    faces = ring_faces(n, 2) + [tuple(reversed(range(n))), tuple(range(n, 2*n))]
    return mesh_object(name, vertices, faces)


def rounded_rect(width, depth, radius, step):
    """CCW outline with tangent quarter circles sized by perimeter sampling."""
    a, b = width/2, depth/2
    corners = ((a-radius, -b+radius), (a-radius, b-radius),
               (-a+radius, b-radius), (-a+radius, -b+radius))
    quarter = math.pi/2
    sections = math.ceil(quarter*radius/step)
    outline = []
    for index, (x,y) in enumerate(corners):
        for i in range(sections+1):
            angle = quarter*(index-1+i/sections)
            outline.append((x+radius*math.cos(angle), y+radius*math.sin(angle)))
    return outline


def boolean(obj, tool, operation):
    bpy.context.view_layer.objects.active = obj
    modifier = obj.modifiers.new(operation, "BOOLEAN")
    modifier.operation = operation
    modifier.solver = "EXACT"
    modifier.object = tool
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(tool, do_unlink=True)


def to_scene_units(obj, center):
    for vertex in obj.data.vertices:
        vertex.co *= MM
    obj.location = tuple(v*.01 for v in center)
    obj.data.update()


class RailPath:
    """Left vertical storage, first quarter circle, top straight, second quarter circle."""

    def __init__(self, params):
        self.half = params["net_w"]/2
        self.radius = params["radius"]
        self.top = params["top"]
        self.bottom = params["track_bottom"]
        self.axis_z = self.top-self.radius
        self.vertical = self.axis_z-self.bottom
        self.arc = math.pi*self.radius/2
        self.straight_in = self.vertical+self.arc
        self.straight_out = self.straight_in+params["net_w"]
        self.end = self.straight_out+self.arc
        self.breaks = (self.vertical, self.straight_in, self.straight_out, self.end)

    def point(self, s):
        """Return X, Z and the upward/outward normal in the XZ section."""
        r, h = self.radius, self.half
        if s <= self.vertical:
            return -h-r, self.bottom+s, -1, 0
        if s <= self.straight_in:
            theta = (s-self.vertical)/r
            return -h-r*math.cos(theta), self.axis_z+r*math.sin(theta), -math.cos(theta), math.sin(theta)
        if s <= self.straight_out:
            return -h+s-self.straight_in, self.top, 0, 1
        if s <= self.end:
            theta = (s-self.straight_out)/r
            return h+r*math.sin(theta), self.axis_z+r*math.cos(theta), math.sin(theta), math.cos(theta)
        return h+r, self.axis_z-(s-self.end), 1, 0

    def samples(self, lo, hi, step, extra=()):
        stops = sorted({lo, hi, *(x for x in (*self.breaks, *extra) if lo < x < hi)})
        for a, b in zip(stops, stops[1:]):
            steps = math.ceil((b-a)/step)
            yield from (a+(b-a)*i/steps for i in range(steps))
        yield hi
