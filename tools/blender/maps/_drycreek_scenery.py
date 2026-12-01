"""Eroded ridges outside the compound and the command post's shade canopy."""

from math import cos, pi, sin


def ridge(m, name, facing, stations, distance, tint):
    # Three samples per contour segment keep the crest rounded while leaving room for rock cuts.
    samples = []
    for i, (a, b) in enumerate(zip(stations, stations[1:])):
        prev, next_ = stations[max(0, i - 1)], stations[min(len(stations) - 1, i + 2)]
        span = b[0] - a[0]
        start_slope = span * (b[1] - prev[1]) / (b[0] - prev[0])
        end_slope = span * (next_[1] - a[1]) / (next_[0] - a[0])
        for t in (0, 1 / 3, 2 / 3):
            eased = t * t * (3 - 2 * t)
            along = a[0] + span * t
            z = a[1] * (1 - eased) + b[1] * eased + t * (1 - t) * ((1 - t) * start_slope - t * end_slope)
            samples.append((along, z))
    samples.append(stations[-1])

    rows = [[], [], [], [], []]
    for along, peak in samples:
        fold = 3.8 * sin(along * 0.094) + 1.9 * cos(along * 0.22)
        cut = 0.86 + 0.14 * sin(along * 0.28 + 2.1 * cos(along * 0.07)) ** 2
        profile = ((distance + fold * 0.32, 0.4),
                   (distance + 8 + fold, peak * 0.35 * cut),
                   (distance + 15 + fold * 0.50, peak * (0.74 + 0.07 * cos(along * 0.11)) * cut),
                   (distance + 23 + fold * 0.62, peak + 0.43 * sin(along * 0.31)),
                   (distance + 35 + fold * 0.5, peak * 0.36))
        for row, (across, z) in zip(rows, profile):
            x, y = {"north": (along, across), "west": (-across, along), "east": (across, -along)}[facing]
            row.append((x, y, z))
    for j, (near, far) in enumerate(zip(rows, rows[1:])):
        for i, (a, b, c, d) in enumerate(zip(near, near[1:], far[1:], far)):
            variation = 0.955 + 0.045 * sin(samples[i][0] * 0.19 + j * 0.60)
            colour = tuple(c * variation for c in tint)
            m.visual_mesh(f"{name}_{j}_{i}", "dc_ground",
                          ((a, b, d), (b, c, d)), colour, lm=0.09)


def surroundings(m):
    ridge(m, "north_escarpment", "north",
          ((-98, 7), (-82, 11), (-69, 12), (-56, 8), (-43, 11), (-32, 16), (-24, 18),
           (-11, 19), (-3, 13), (9, 15), (21, 20), (29, 23), (41, 21), (53, 15),
           (62, 12), (76, 15), (91, 9), (103, 4)), 53, (0.61, 0.73, 0.80))
    ridge(m, "west_buttes", "west",
          ((-73, 5), (-57, 9), (-42, 15), (-34, 19), (-28, 20), (-22, 17), (-11, 15),
           (0, 18), (13, 11), (22, 8), (35, 14), (44, 17), (55, 14), (72, 7)),
          55, (0.58, 0.69, 0.75))
    ridge(m, "east_rise", "east",
          ((-83, 6), (-67, 10), (-51, 13), (-38, 16), (-27, 11), (-10, 12), (0, 14),
           (14, 8), (26, 13), (39, 17), (48, 16), (59, 11), (74, 7)),
          55, (0.62, 0.73, 0.80))


def post_canopy(m, x0, x1, wall_y):
    """A stretched shade panel high enough to keep the yard below clear."""
    depth = 1.84
    for k in range(6):
        a, b = (x0 + (x1 - x0) * j / 6 for j in (k, k + 1))
        a_z, b_z = (2.64 + 0.17 * (1 - sin(j * pi / 6)) for j in (k, k + 1))
        p = ((a, wall_y - depth, a_z), (b, wall_y - depth, b_z),
             (b, wall_y + 0.12, 3.11), (a, wall_y + 0.12, 3.11))
        faces = ((p[0], p[1], p[2]), (p[0], p[2], p[3]))
        # The eaves are visible from below. Give each side its own thin surface.
        under = tuple(tuple((x, y, z - 0.016) for x, y, z in reversed(face)) for face in faces)
        colour = (0.63 - 0.026 * (k % 2), 0.59 - 0.02 * (k % 2), 0.44)
        m.visual_mesh(f"post_canopy_{k}", "dc_fabric", faces + under, colour, lm=0.52)
