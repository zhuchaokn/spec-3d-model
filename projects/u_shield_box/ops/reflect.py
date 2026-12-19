"""Reflect the finished rear insert through the front/rear centre plane."""
from mathutils import Matrix

import s3d
from u_shield_geometry import recalc


def run(ctx):
    source = next(iter(ctx.targets.values()))["object"]
    other = s3d.copy_object(source, ctx.name)
    other.data.transform(Matrix.Diagonal((1, -1, 1, 1)))
    other.location.y *= -1
    recalc(other)
