"""Projected albedo artwork for Trailer Park.

The rectangles follow existing faces. All image work stays in the map build,
using Blender's NumPy and the same WebP writer as the shared surface textures.
"""

from maps import _trailerpark_finishes as finishes

SIZE = (2048, 2048)
GUTTER = 8
ASPHALT = "asphalt_floor_diff_1k.jpg"
GRAVEL = "gravel_concrete_04_diff_1k.jpg"
WOOD = "raw_plank_wall_diff_1k.jpg"
CONCRETE = "concrete_wall_004_diff_1k.jpg"
METAL = "green_metal_rust_diff_1k.jpg"
SLOTS = {
    "yard": (0, 0, 1024, 1024),
    "west": (1024, 0, 1024, 320),
    "roof": (1024, 320, 1024, 320),
    "fence": (1024, 640, 1024, 256),
    "jamb": (1024, 896, 128, 128),
    "crate": (1152, 896, 256, 128),
    **{("route_" + name): size for name, size in finishes.SLOTS.items()},
}

FONT = {
    "A": (14,17,17,31,17,17,17), "B": (30,17,17,30,17,17,30), "C": (14,17,16,16,16,17,14),
    "D": (30,17,17,17,17,17,30), "E": (31,16,16,30,16,16,31), "F": (31,16,16,30,16,16,16),
    "H": (17,17,17,31,17,17,17), "K": (17,18,20,24,20,18,17),
    "I": (14,4,4,4,4,4,14), "L": (16,16,16,16,16,16,31),
    "M": (17,27,21,21,17,17,17), "N": (17,25,21,19,17,17,17),
    "O": (14,17,17,17,17,17,14), "P": (30,17,17,30,16,16,16),
    "R": (30,17,17,30,20,18,17), "S": (15,16,16,14,1,1,30),
    "T": (31,4,4,4,4,4,4), "U": (17,17,17,17,17,17,14), "V": (17,17,17,17,17,10,4),
    "W": (17,17,17,21,21,27,17),
    " ": (0,0,0,0,0,0,0),
}


def atlas_uv(slot, u, v):
    x, y, w, h = SLOTS[slot]
    return ((x + GUTTER + 0.5 + u * (w - 2 * GUTTER - 1)) / SIZE[0],
            (y + GUTTER + 0.5 + v * (h - 2 * GUTTER - 1)) / SIZE[1])


def attach(m):
    boxes = {b["name"]: b for b in m.boxes}
    specs = []

    def add(slot, items, normal, bounds, flip=False):
        axes = [i for i in range(3) if i != normal[0]]
        lo, hi = bounds

        def uv(point):
            u, v = [(point[i] - a) / (b - a) for i, a, b in zip(axes, lo, hi)]
            if flip:
                u = 1 - u
            return atlas_uv(slot, u, v)

        specs.append(dict(slot=slot, items=set(items), normal=normal, bounds=bounds,
                          uv=uv if slot else None, flip=flip))

    ground = [n for n in boxes if n.startswith("ground_") and boxes[n]["mx"][2] == 0.0]
    add("yard", ground, (2, 1), ((-13.0, -15.035), (5.475, 6.175)))
    # Keep the high-resolution tiling concrete inside rooms and the drain bed.
    for bounds in (((5.6, -14.42), (22.26, 5.88)), ((-10.72, -27.09), (-1.26, -19.25)),
                   ((-1.26, -27.09), (11.96, -23.1))):
        add(None, ground, (2, 1), bounds)
    add("route_land", ground, (2, 1), ((-34.0, -34.0), (34.0, 34.0)))
    add("west", ["a_west_wall_n", "a_west_wall_mid"], (0, -1),
        ((boxes["a_west_wall_mid"]["mn"][1], 0), (boxes["a_west_wall_n"]["mx"][1], 3.5)), flip=True)
    for slot, item, normal in (("roof", "n4_roof", (2, 1)),
                               ("fence", "yard_n_wall_y410", (1, -1)),
                               ("jamb", "a_west_wall_mid", (1, 1)),
                               ("jamb", "a_west_wall_n", (1, -1)),
                               ("crate", "n10_jump_box_to_roof6", (1, -1))):
        b = boxes[item]
        tangents = [i for i in range(3) if i != normal[0]]
        add(slot, [item], normal, tuple(tuple(b[key][i] for i in tangents) for key in ("mn", "mx")))
    def route_uv(slot, u, v):
        return atlas_uv("route_" + slot, u, v)

    return dict(file="tex_trailerpark.webp", sources=(ASPHALT, GRAVEL, WOOD, CONCRETE, METAL), regions=specs,
                face_uv=lambda name, face: finishes.face_uv(name, face, route_uv),
                pixels=lambda source: atlas_pixels(specs, source))


def rect(x, y, x0, y0, x1, y1):
    return (x >= x0) & (x <= x1) & (y >= y0) & (y <= y1)


def mix(a, b, weight):
    return a * (1 - weight[..., None]) + b * weight[..., None]


def paint(rgb, mask, colour):
    rgb[mask] = colour


def letter(rgb, x, y, text, centre, height, colour):
    size = height / 7
    span = (len(text) * 6 - 1) * size
    left, bottom = centre[0] - span * 0.5, centre[1] - height * 0.5
    for i, char in enumerate(text):
        for row, bits in enumerate(reversed(FONT[char])):
            for col in range(5):
                if bits & (16 >> col):
                    x0, y0 = left + (i * 6 + col) * size, bottom + row * size
                    paint(rgb, rect(x, y, x0, y0, x0 + size, y0 + size), colour)


def repeat(image, x, y, period):
    import numpy as np
    h, w = image.shape[:2]
    return image[(np.floor(y / period * h).astype(int) % h), (np.floor(x / period * w).astype(int) % w)]


def yard(x, y, grain, asphalt_image, gravel_image):
    import numpy as np
    surrounding = finishes.land(x, y, grain, asphalt_image, gravel_image, mix, repeat)
    asphalt = repeat(asphalt_image, x, y, 3.0) * 0.66 + (0.13, 0.128, 0.121)
    gravel = repeat(gravel_image, x + 0.82, y, 2.2) * 0.73 + (0.18, 0.147, 0.10)
    centre = -3.55 + 0.7 * np.sin(y * 0.23) + 0.065 * (y + 14)
    ragged = (0.1 * np.sin(16 * y) + 0.14 * np.sin(4.7 * y + 3 * x) + grain * 2.5)
    shoulder = abs(x - centre) - (2.4 + 0.15 * np.cos(y * 0.67)) + ragged
    weight = np.clip(0.53 - shoulder * 2.15, 0, 1)
    ground = mix(gravel, asphalt, weight)
    # Old repairs and sealed cracks follow the lane, with worn edges.
    for cx, cy, sx, sy in ((-4.1, -10.2, 1.45, 1.05), (-2.3, -5.4, 1.02, 1.52), (-2.25, 1.05, 1.7, 0.63)):
        edge = abs((x - cx) / sx) ** 3 + abs((y - cy) / sy) ** 3 + ragged * 0.28
        ground = mix(ground, asphalt * 0.78, np.clip((1 - edge) * 14, 0, 1) * weight)
    crack = abs(x - centre + 0.8 - 0.48 * np.sin(y * 0.85) - 0.11 * np.cos(y * 4.8))
    ground = mix(ground, asphalt * 0.55, np.clip(1 - crack / 0.045, 0, 1) * (np.cos(y * 0.54) > 0.15))
    for edge in (-1.88, 1.88):
        stripe = (abs(x - centre - edge) < 0.047) & ((y + 12.7) % 3.1 < 1.42) & (grain > -0.028)
        ground = mix(ground, np.array((0.62, 0.55, 0.29)), stripe * (0.55 + 4 * grain))
    # Feather the approved yard back into the surrounding gravel.
    border = np.minimum(np.minimum(x + 13, 5.475 - x), np.minimum(y + 15.035, 6.175 - y))
    edge = np.clip(border / (1.45 + 0.40 * np.sin(x * 1.8 + y)), 0, 1)
    return mix(surrounding, ground + grain[..., None] * 0.36, edge * edge * (3 - 2 * edge))


def west(u, z, grain):
    import numpy as np
    # Below the pale fascia, 18 cm lap siding ends at 2.19 m.
    lap = (z + 0.005 * np.sin(u * 4)) % 0.18
    teal = np.zeros((*u.shape, 3)) + (0.29, 0.48, 0.45)
    seam = -0.115 * (lap < 0.016) + 0.045 * ((lap > 0.017) & (lap < 0.036))
    fade = 0.042 * np.sin(u * 1.5 + z * 0.85) + 0.021 * np.sin(u * 6.5 + 2 * z)
    siding = teal + (seam + fade + grain)[..., None]
    streak = np.maximum(0, np.sin(u * 60) * np.cos(u * 18)) ** 3
    oxidation = np.clip(0.19 * streak + np.maximum(0, 0.3 - z) * 1.3, 0, 0.44)
    siding = mix(siding, np.array((0.47, 0.34, 0.24)), oxidation)
    rib = 0.052 * np.cos(u * 2 * np.pi / 0.12)
    upper = np.array((0.60, 0.65, 0.63)) + (rib + grain + fade * 0.45)[..., None]
    rgb = mix(siding, upper, (z >= 2.19).astype(float))
    paint(rgb, (z >= 2.11) & (z < 2.19), (0.245, 0.31, 0.29))
    paint(rgb, z < 0.28, (0.32, 0.32, 0.28))
    paint(rgb, z > 3.36, (0.30, 0.35, 0.35))

    # Flush board beside entrance 25. No false doors or windows in the collision wall.
    panel = rect(u, z, -5.69, 1.22, -4.04, 2.04)
    paint(rgb, panel, (0.27, 0.17, 0.115))
    paint(rgb, rect(u, z, -5.66, 1.25, -4.07, 2.01), (0.57, 0.23, 0.15))
    letter(rgb, u, z, "A", (-5.33, 1.64), 0.49, (0.95, 0.83, 0.63))
    letter(rgb, u, z, "PUMP", (-4.69, 1.75), 0.13, (0.89, 0.79, 0.60))
    letter(rgb, u, z, "HOUSE", (-4.69, 1.51), 0.13, (0.89, 0.79, 0.60))

    # A small utility cover and conduit on the longer span.
    paint(rgb, rect(u, z, 0.08, 0.58, 0.42, 1.09), (0.25, 0.29, 0.27))
    paint(rgb, rect(u, z, 0.11, 0.61, 0.39, 1.06), (0.54, 0.56, 0.50))
    paint(rgb, rect(u, z, 0.228, 0.28, 0.264, 0.58), (0.35, 0.42, 0.39))
    return rgb + grain[..., None] * 0.55


def roof(x, y, grain):
    import numpy as np
    seam = np.maximum(0, np.cos(x * 2 * np.pi / 0.32)) ** 16
    panel = np.floor(x / 0.96)
    stain = np.zeros_like(x)
    for cx, cy, width, length in ((7.9, 1.4, 0.38, 1.4), (11.7, 5.2, 0.48, 0.65),
                                  (15.5, -0.35, 0.24, 1.9), (18.1, 3, 0.55, 0.45), (20.8, 1.8, 0.26, 0.95)):
        stain += np.exp(-((x - cx) / width) ** 2 - ((y - cy) / length) ** 2)
    stain = np.clip(stain * (0.42 + grain * 2.5), 0, 0.46)
    zinc = np.array((0.52, 0.55, 0.53)) + (0.065 * seam + 0.036 * np.sin(panel * 3.7) + grain)[..., None]
    return mix(zinc, np.array((0.46, 0.29, 0.19)), stain)


def fence(x, z, grain):
    import numpy as np
    board_phase = x % 0.19
    woodgrain = 0.024 * np.cos(x * 210 + np.sin(z * 7.5)) + grain
    board = 0.041 * np.sin(np.floor(x / 0.19) * 2.8)
    rgb = np.array((0.51, 0.41, 0.31)) + (woodgrain + board - 0.12 * (board_phase < 0.012))[..., None]
    # A daylight-coloured windscreen above a 2.08 m timber fence keeps the visual horizon low.
    rib = 0.035 * np.sin(x * 2 * np.pi / 0.138)
    rgb = mix(rgb, np.array((0.64, 0.67, 0.64)) + (rib + grain)[..., None], (z > 2.08).astype(float))
    paint(rgb, (x % 2.13 < 0.052) & (z < 2.08), (0.38, 0.31, 0.24))
    paint(rgb, (z > 2.04) & (z < 2.11), (0.30, 0.31, 0.27))
    paint(rgb, rect(x, z, -1.9, 1.45, 0.15, 1.90), (0.23, 0.28, 0.24))
    letter(rgb, x, z, "SERVICE LN", (-0.88, 1.67), 0.22, (0.82, 0.79, 0.61))
    return rgb + grain[..., None] * 0.75


def jamb(x, z, grain):
    import numpy as np
    rgb = np.zeros((*x.shape, 3)) + (0.44, 0.30, 0.20)
    paint(rgb, (x > 5.52) & (x < 5.61), (0.63, 0.39, 0.23))
    paint(rgb, (z > 0.20) & (z < 0.28), (0.20, 0.24, 0.23))
    return rgb + grain[..., None]


def crate(x, z, grain):
    import numpy as np
    timber = (0.055 * np.sin(z * 142 + 2 * np.cos(x * 10)) +
              0.031 * np.sin(z * 219 + np.sin(x * 5)))
    rgb = np.array((0.43, 0.33, 0.22)) + (timber + grain)[..., None]
    paint(rgb, (z > 0.84) & (z < 0.95), (0.68, 0.51, 0.21))
    paint(rgb, (z > 0.84) & (z < 0.95) & ((x + z) % 0.24 < 0.085), (0.25, 0.24, 0.21))
    return rgb


def atlas_pixels(specs, source):
    import numpy as np
    functions = {"west": west, "roof": roof, "fence": fence, "jamb": jamb, "crate": crate}
    atlas = np.full((SIZE[1], SIZE[0], 3), 0.45)
    rng = np.random.default_rng(4509)
    asphalt_image, gravel_image = source(ASPHALT), source(GRAVEL)
    finishes_by_material = {
        WOOD: ("fence", "house", "trailers", "cover", "jamb", "crate"),
        CONCRETE: ("block", "brick", "cap", "lip", "bank", "drain", "stairs"),
        METAL: ("west", "teal", "red", "roof", "metal", "catwalk", "trailer_a", "trailer_b", "trailer_end", "apv"),
    }
    patina = {}
    for material, slots in finishes_by_material.items():
        grey = source(material).mean(axis=2)
        variation = np.clip(grey / grey.mean() - 1, -0.68, 0.54)
        for name in slots:
            patina[name] = variation
    done = set()

    def insert(slot, coords, render):
        px, py, w, h = SLOTS[slot]
        x0, z0, x1, z1 = coords
        x, z = np.meshgrid(np.linspace(x0, x1, w - 2 * GUTTER), np.linspace(z0, z1, h - 2 * GUTTER))
        grain = np.clip(rng.normal(0, 0.018, x.shape), -0.050, 0.050)
        pixels = render(x, z, grain)
        name = slot.removeprefix("route_")
        if name in patina:
            # Retain the authored paint colours and lettering while giving worn faces real grain.
            detail = repeat(patina[name], x + z * 0.026, z, 0.64 if slot.startswith("route_") else 2.1)
            pixels *= (1 + 0.43 * detail)[..., None]
        atlas[py:py + h, px:px + w] = np.pad(pixels, ((GUTTER, GUTTER), (GUTTER, GUTTER), (0, 0)), mode="edge")

    for spec in specs:
        slot = spec["slot"]
        if not slot or slot in done:
            continue
        done.add(slot)
        (x0, z0), (x1, z1) = spec["bounds"]
        if spec["flip"]:
            x0, x1 = -x1, -x0
        if slot == "yard":
            render = lambda x, z, grain: yard(x, z, grain, asphalt_image, gravel_image)
        elif slot == "route_land":
            render = lambda x, z, grain: finishes.land(x, z, grain, asphalt_image, gravel_image, mix, repeat)
        else:
            render = functions[slot]
        insert(slot, (x0, z0, x1, z1), render)
    for name in finishes.FINISHES:
        insert("route_" + name, (0, 0, 1, 1),
               lambda x, z, grain: finishes.appearance(name, x, z, grain, paint, rect, mix, letter))
    return atlas
