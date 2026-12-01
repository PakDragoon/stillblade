"""Travel trailers and the mature trees beyond the mobile-home park."""

import math
from random import Random

from mapshapes import cut_corners, loft_faces


def travel_trailer(m, name, centre, length, width, yaw, cream, stripe):
    cx, cy = centre
    co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    hx, hy = length / 2, width / 2

    def world(x, y, z):
        return (cx + x * co - y * si, cy + x * si + y * co, z)

    def ring(z, inset, corner):
        return tuple(world(x, y, z) for x, y in cut_corners(hx - inset, hy - inset, corner))

    # A sealed lower skirt reads as cover. The upper body breaks away at the corners and roof.
    layers = ((0, 0.08, 0.11), (0.42, 0.04, 0.13), (0.50, 0.014, 0.13), (0.62, 0.014, 0.13),
              (1.54, 0.014, 0.15), (1.72, 0.085, 0.20), (1.80, 0.22, 0.20))
    rings = [ring(*row) for row in layers]
    for k, tint in enumerate(((0.42, 0.40, 0.35), cream, stripe, cream, cream, (0.65, 0.63, 0.53))):
        m.visual_mesh(f"{name}_shell_{k}", "wall_inner", loft_faces(rings[k:k + 2], (False, k == 5), planar_sides=True),
                      tint, lm=0.57)

    def panel(suffix, x, y, z, size, tint):
        px, py, pz = world(x, y, z)
        a, b, c = (d / 2 for d in size)
        m.visual(name + "_" + suffix, "wall_inner", (px - a, py - b, pz - c),
                 (px + a, py + b, pz + c), tint, yaw=yaw, lm=0.28)

    for side in (-1, 1):
        for j, x in enumerate((-0.42, 0.53)):
            y = side * (hy - 0.026)
            panel(f"seal_{side}_{j}", x, y, 1.17, (0.61, 0.025, 0.49), (0.16, 0.18, 0.17))
            panel(f"glass_{side}_{j}", x, y + side * 0.011, 1.17, (0.54, 0.014, 0.40), (0.30, 0.40, 0.43))
            panel(f"mullion_{side}_{j}", x, y + side * 0.015, 1.17, (0.029, 0.017, 0.44), (0.58, 0.59, 0.52))
        # Recessed wheel and metal hub. Keep the outside edge within the original trailer hull.
        for part, r, depth, base, tint in (
            ("tire", 0.24, 0.13, hy - 0.19, (0.10, 0.10, 0.094)),
            ("hub", 0.10, 0.018, hy - 0.060, (0.48, 0.49, 0.46)),
        ):
            circles = []
            for offset in (0, depth):
                circles.append(tuple(world(0.48 + r * math.cos(a), side * (base + offset),
                                           0.25 - side * r * math.sin(a))
                                     for a in (math.tau * i / 12 for i in range(12))))
            m.visual_mesh(f"{name}_{part}_{side}", "wall_inner", loft_faces(circles, planar_sides=True), tint, lm=0.32)
    panel("vent", -0.20, 0.13, 1.85, (0.46, 0.38, 0.11), (0.49, 0.50, 0.44))


def tree_line(m):
    rng = Random(816)
    for k, (x, y, height) in enumerate((
        (-42, -22, 9.4), (-39, -7, 10.5), (-45, 3, 11.5), (-40, 20, 9.0),
        (-27, 38, 12.2), (-10, 38, 13.5), (10, 38, 12.0), (29, 38, 11.9),
        (38, 23, 13.1), (38, 11, 11.9), (40, -18, 11.5), (33, -39, 9.8),
        (15, -43, 11.4), (-16, -42, 10.6),
    )):
        def rings(cx, cy, scale, sections, sides):
            offsets = [rng.uniform(0.82, 1.18) for _ in range(sides)]
            return [tuple((cx + shift + scale * r * offsets[i] * math.cos(a),
                           cy + scale * r * offsets[i] * math.sin(a), z)
                          for i, a in enumerate(math.tau * i / sides for i in range(sides)))
                    for z, r, shift in sections]

        trunk = rings(x, y, 1, ((0, 0.32, 0), (height * 0.58, 0.16, 0.38), (height * 0.8, 0.11, 0.65)), 7)
        m.visual_mesh(f"park_tree_{k}_trunk", "crate", loft_faces(trunk, planar_sides=True), (0.53, 0.48, 0.38), lm=0.11)
        for j in range(8):
            a = math.tau * j / 7
            radius = 0 if j == 7 else rng.uniform(1.25, 2.15)
            z = height * (0.82 if j == 7 else rng.uniform(0.70, 0.79))
            scale = 2.06 if j == 7 else rng.uniform(1.24, 1.68)
            crown = rings(x + 0.45 + radius * math.cos(a), y + radius * math.sin(a), scale,
                          ((z - 1.45, 0.38, 0), (z - 0.42, 0.99, 0.13), (z + 0.45, 0.88, 0.25),
                           (z + 1.30 + rng.uniform(-0.24, 0.36), 0.19, 0.30)), 8)
            tint = (rng.uniform(0.28, 0.41), rng.uniform(0.38, 0.51), rng.uniform(0.18, 0.27))
            m.visual_mesh(f"park_tree_{k}_crown_{j}", "wall_inner", loft_faces(crown, (True, True), planar_sides=True),
                          tint, lm=0.08)
