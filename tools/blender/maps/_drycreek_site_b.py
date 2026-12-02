"""Electric utility art for Dry Creek B. Dimensions are local to the existing cover box."""

from mapshapes import Frame


def transformer(m, mn, mx):
    """A pad-mounted transformer with a dead-front cabinet and a separate finned tank."""
    f = Frame(m, "b_transformer_m", mn, mx, along="x")
    l, w, h = f.L, f.W, f.H
    green = (0.38, 0.45, 0.36)
    door_green = (0.47, 0.52, 0.41)
    dark = (0.19, 0.22, 0.18)
    steel = (0.43, 0.43, 0.38)
    lid = (0.48, 0.52, 0.44)
    front = 0.035
    cabinet = 1.15

    def paint(u0, u1, v0, v1, z0, z1, colour, lm=0.52):
        f.box("dc_paint", u0, u1, v0, v1, z0, z1, colour, lm)

    # A concrete pad inside the cover footprint and a recessed steel sill.
    f.box("dc_concrete", 0, l, 0, w, 0, 0.14, (0.74, 0.72, 0.66), 0.64)
    paint(0.035, l - 0.055, 0.055, w - 0.055, 0.14, 0.25, dark)
    paint(cabinet - 0.045, l - 0.22, 0.33, w - 0.33, 0.24, h - 0.11, green, 0.9)
    paint(cabinet - 0.03, l - 0.18, 0.27, w - 0.27, h - 0.12, h, lid)
    paint(0.07, cabinet, 0.055, w - 0.055, 0.25, h - 0.26, green, 0.9)
    paint(0.018, cabinet + 0.025, 0.024, w - 0.024, h - 0.29, h - 0.18, lid, 0.7)
    paint(0.055, cabinet + 0.005, 0.063, w - 0.063, h - 0.18, h - 0.13, green)

    # Recessed center seam, two uneven service doors, barrel hinges and a protected latch.
    seam = w * 0.45
    paint(0.051, 0.071, seam - 0.018, seam + 0.018, 0.25, h - 0.28, dark)
    for v0, v1 in ((0.09, seam - 0.018), (seam + 0.018, w - 0.09)):
        paint(front, 0.075, v0, v1, 0.28, h - 0.30, door_green, 0.86)
        paint(0.029, front, v0 + 0.026, v1 - 0.026, 0.31, 0.372, green)
    for v in (0.094, w - 0.094):
        for z in (0.48, h - 0.49):
            f.cyl("dc_paint", 0.034, v, z, 0.026, 0.13, "z", 6, steel, 0.3)
    paint(0.017, front, seam + 0.075, seam + 0.265, 0.94, 1.15, dark)
    paint(0.006, 0.018, seam + 0.108, seam + 0.225, 1.013, 1.058, steel)

    # Welded, ribbed radiator banks on both long sides, framed into the tank with steel collectors.
    for a, b in ((0.012, 0.345), (w - 0.345, w - 0.012)):
        for z in (0.36, h - 0.38):
            paint(1.28, l - 0.16, a + 0.018, b - 0.018, z, z + 0.092, green)
        for j in range(12):
            u = 1.34 + j * 0.235
            paint(u, u + 0.038, a, b, 0.41, h - 0.32, green if j % 3 else (0.33, 0.40, 0.32), 0.36)

    # Low-profile lifting lugs and the drain fitting stay within the original cover height.
    for v in (0.64, w - 0.64):
        paint(1.68, 1.87, v - 0.028, v + 0.028, h - 0.19, h - 0.02, steel)
    f.cyl("dc_paint", l - 0.42, w * 0.5, 0.47, 0.062, 0.22, "u", 8, (0.44, 0.35, 0.18), 0.34)

    # Original asset lettering on the cabinet face.
    x, y, z = f.world(front, seam + 0.56, 1.31)
    m.wall_rect((x, y, z), 0, -1, 0.48, 0.38, (0.76, 0.56, 0.12), layer=0)
    m.wall_text("HV", (x, y, z + 0.015), 0, -1, 0.20, (0.10, 0.09, 0.06), stroke=0.14)
    x, y, z = f.world(front, seam * 0.5, 1.38)
    m.wall_rect((x, y, z), 0, -1, 0.63, 0.27, (0.29, 0.32, 0.27), layer=0)
    m.wall_text("B-04", (x, y, z), 0, -1, 0.16, (0.74, 0.73, 0.62), stroke=0.14)
