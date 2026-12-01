"""Trailer Park route finishes, all drawn on the greybox's existing faces."""

from math import dist

# Cells are in Blender's bottom-up pixel order. The first half of the atlas holds the approved sample.
FINISHES = (
    "fence", "block", "brick", "cap",
    "teal", "red", "interior", "roof",
    "house", "office", "shingle", "metal",
    "bus", "bus_end", "van", "van_end",
    "trailer_a", "trailer_b", "trailer_end", "trailer_top",
    "apv", "apv_top", "stairs", "lip",
    "bank", "drain", "catwalk", "trailers",
    "low_north", "low_south", "jump", "cover",
)
SLOTS = {name: (1024 + (i % 4) * 256, 1024 + (i // 4) * 128, 256, 128)
         for i, name in enumerate(FINISHES)}
SLOTS["land"] = (0, 1024, 1024, 1024)


def face_slot(name, face):
    axis, sign = face["axis"], face["sign"]
    top = axis == 2
    if name.startswith(("wall_outer_", "yard_", "n_wall_", "ne_wall_", "house_s_wall_", "se_wall_")):
        if name.endswith("_cap") or top:
            return "cap"
        return "fence"
    if name.startswith("n3_bank_"):
        return "lip" if top else "bank"
    if name.startswith(("n3_lip_", "n3_stair_")):
        return "lip" if name.startswith("n3_lip_") else "stairs"

    if name.startswith("n17_roof"):
        return "shingle" if sign == 1 and top else "interior"
    if name == "n17_door_se_top" and (axis, sign) == (1, -1):
        return "office"
    if name.startswith("n17_"):
        return "house" if not top else "cap"

    if name == "n8_crouch_lintel" and (axis, sign) == (1, 1):
        return "low_north"
    if name == "n9_crouch_lintel" and (axis, sign) == (1, -1):
        return "low_south"
    if name.startswith(("a_north_wall", "a_east_wall")):
        exterior = (axis, sign) in ((1, 1), (0, 1))
        return "teal" if exterior else "interior"
    if name.startswith(("a_south_wall", "n9_", "a_west_wall_s", "a_south_small_room")):
        exterior = (axis, sign) in ((1, -1), (0, -1), (0, 1))
        return "red" if exterior else "interior"
    if name == "a_east_room":
        return "metal" if top and sign == 1 else "interior"
    if name.startswith(("a_west_wall", "n4_mid", "n5_mid", "n8_", "n16_window")):
        return "interior"
    if name.startswith(("n4_roof", "n5_roof", "n6_roof")):
        return "roof" if sign == 1 and top else "interior"
    if name == "n6_block":
        return "roof" if top else "red"
    if name == "n24_east_corridor_box" and (axis, sign) == (1, -1):
        return "catwalk"
    if name.startswith("n13_") and "jump" not in name:
        return "metal"

    if name.startswith("n11_apv"):
        return "apv_top" if top else "apv"
    if name == "n12_school_bus":
        return "bus_end" if axis == 0 else "bus" if axis == 1 else "roof"
    if name == "n26_van":
        return "van_end" if axis == 1 else "van" if axis == 0 else "roof"
    if name.startswith("n19_trailer"):
        if top:
            return "trailer_top"
        pts = face["pts"]
        width = max(dist(pts[0][:2], p[:2]) for p in pts[1:])
        if width < 1.5:
            return "trailer_end"
        return "trailer_a" if name.endswith("east") else "trailer_b"

    if name == "n20_long_wall" and (axis, sign) == (1, -1):
        return "trailers"
    if name.startswith("n24_centre_l") and (axis, sign) == (0, -1):
        return "drain" if min(p[1] for p in face["pts"]) < 15 < max(p[1] for p in face["pts"]) else "bank"
    if name.startswith(("n24_", "ne_a_", "n22_", "bus_side_wall_")):
        return "cap" if top else "brick" if name.startswith(("n22_", "n24_west", "n24_nw")) else "block"
    if face["key"] == "crate" and not name.startswith(("n14_", "n15_")) and not top:
        if "jump" in name:
            return "jump"
        if name.startswith("n18_") or abs(face["top"] - 1.2) < 0.001:
            return "cover"
    return None


def face_uv(name, face, atlas_uv):
    slot = face_slot(name, face)
    if not slot:
        return None
    pts = face["pts"]
    axis, sign = face["axis"], face["sign"]
    if axis == 2:
        # Horizontal/roof faces follow the existing box's axes, even on turned objects.
        origin, end = pts[0], pts[1]
        du = [end[i] - origin[i] for i in range(3)]
        dv = [pts[3][i] - origin[i] for i in range(3)]
        w2, h2 = sum(d*d for d in du), sum(d*d for d in dv)

        def xy(p):
            return (sum((p[i] - origin[i]) * du[i] for i in range(3)) / w2,
                    sum((p[i] - origin[i]) * dv[i] for i in range(3)) / h2)
    else:
        right = face.get("uvdir") or ((0, sign) if axis == 0 else (-sign, 0))
        along = [p[0] * right[0] + p[1] * right[1] for p in pts]
        left, width = min(along), max(along) - min(along)
        low = min(p[2] for p in pts)
        height = max(p[2] for p in pts) - low

        def xy(p):
            return (p[0] * right[0] + p[1] * right[1] - left) / width, (p[2] - low) / height

    return lambda p: atlas_uv(slot, *xy(p))


def land(x, y, grain, asphalt, gravel, mix, repeat):
    import numpy as np
    tarmac = repeat(asphalt, x, y, 3.0) * 0.61 + (0.13, 0.119, 0.10)
    aggregate = repeat(gravel, x + 1.2, y, 2.3) * 0.69 + (0.19, 0.168, 0.128)
    dirt = np.array((0.38, 0.355, 0.27)) + (grain * 0.80 + 0.034 * np.sin(x * 0.43 + y * 0.31))[..., None]
    field = np.sin(x * .81 + np.sin(y * .65)) + 0.78 * np.cos(y * 1.23 - 0.7 * np.cos(x * 1.21))
    grass = np.clip((field - 0.1 + grain * 14) * 0.42, 0, 0.54)
    dirt = mix(dirt, np.array((0.36, 0.40, 0.24)) + grain[..., None] * 1.5, grass)
    w_road = abs(x + 25 - 0.8 * np.sin(y * 0.17)) - (2.55 + 0.50 * np.sin(y * 0.11))
    e_road = abs(x - 24.9) - 2.2
    n_road = abs(y - 28.4 + 1.1 * np.sin(x * 0.19)) - 2.45
    s_road = abs(y + 28.5 + 0.8 * np.cos(x * .17)) - 3.25
    roads = np.minimum.reduce([w_road, e_road, n_road, s_road])
    roads += 0.24 * np.sin(4.8 * x + 7.8 * y) + grain * 6
    base = mix(dirt, aggregate, np.clip(1.0 - (roads - 0.35) * 0.35 + grain * 6, 0.22, 1))
    base = mix(base, tarmac, np.clip(0.35 - roads, 0, 1))
    # Dust gathers at the shoulder; tires darken the two paths through the loose aggregate.
    track = np.minimum.reduce([
        abs(abs(x + 25 - 0.8 * np.sin(y * 0.17)) - 0.82),
        abs(abs(x - 24.9) - 0.81),
        abs(abs(y - 28.4 + 1.1 * np.sin(x * 0.19)) - 0.87),
        abs(abs(y + 28.5 + 0.8 * np.cos(x * 0.17)) - 0.82),
    ])
    wear = np.exp(-((track / 0.28) ** 2)) * (0.52 + 0.28 * np.sin(x * 0.72 + y * 0.47))
    base *= (1 - 0.22 * wear)[..., None]
    shoulder_dust = np.exp(-(((roads - 0.55) / 0.62) ** 2)) * (0.12 + grain * 2)
    base = mix(base, np.array((0.47, 0.415, 0.32)), shoulder_dust)
    for cx, cy, sx, sy in ((2.5, 12.0, 1.0, 1.3), (16.0, -20.0, 1.5, 0.8), (8.0, -18.0, 0.8, 0.6)):
        stain = np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2) * (3.5 + grain * 25))
        base *= (1 - 0.42 * stain)[..., None]
    repairs = np.sin(x * 0.61 + 1.6 * np.sin(y * .22)) * np.cos(y * .69) - 0.81
    base = mix(base, tarmac * .70, np.clip(repairs * 13, 0, .68) * (roads < -.13))
    road_edge = np.abs(e_road + .44) < .06
    tail = (y % 4.2 < 2.9) & (y < 8) & (y > -26)
    return mix(base, np.array((.58,.50,.30)), (road_edge & tail) * (.47 + grain * 5))


def weathering(grain):
    """Interpolate independent seeded grain samples at two scales for uneven fading."""
    import numpy as np
    h, w = grain.shape

    def field(rows, cols, start):
        lattice = grain[start:start + rows, :cols]
        rx = np.linspace(0, cols - 1, w)
        rz = np.linspace(0, rows - 1, h)
        horizontal = np.array([np.interp(rx, np.arange(cols), row) for row in lattice])
        return np.array([np.interp(rz, np.arange(rows), col) for col in horizontal.T]).T

    return field(6, 11, 0) * 1.3 + field(19, 33, 6) * .64 + grain * .50


def appearance(slot, x, z, grain, paint, rect, mix, letter):
    import numpy as np
    shape = x.shape
    colours = {
        "fence": (.53,.43,.33), "block": (.53,.47,.40), "brick": (.56,.42,.34), "cap": (.47,.46,.41),
        "teal": (.32,.48,.43), "red": (.48,.35,.29), "interior": (.56,.55,.49), "roof": (.49,.53,.51),
        "house": (.63,.50,.36), "office": (.40,.24,.16), "shingle": (.42,.35,.29), "metal": (.39,.47,.47),
        "bus": (.73,.51,.19), "bus_end": (.72,.52,.21), "van": (.65,.64,.54), "van_end": (.65,.64,.54),
        "trailer_a": (.61,.70,.63), "trailer_b": (.68,.61,.45), "trailer_end": (.62,.65,.55), "trailer_top": (.54,.57,.52),
        "apv": (.42,.46,.35), "apv_top": (.43,.47,.37), "stairs": (.40,.42,.39), "lip": (.62,.55,.42),
        "bank": (.52,.48,.40), "drain": (.34,.48,.52), "catwalk": (.46,.48,.38), "trailers": (.50,.43,.34),
        "low_north": (.31,.45,.43), "low_south": (.55,.40,.29), "jump": (.45,.34,.23), "cover": (.47,.42,.36),
    }
    weather = weathering(grain)
    rgb = np.zeros((*shape, 3)) + colours[slot] + weather[..., None]

    def box(x0, z0, x1, z1, colour):
        paint(rgb, rect(x, z, x0, z0, x1, z1), colour)

    def sign(title, centre, height, background=(.20,.25,.22), text=(.88,.86,.71)):
        u, v = centre
        w = height * (len(title)*6-1)/7
        box(u-w/2-.025, v-height*.81, u+w/2+.025, v+height*.81, (.24,.23,.20))
        box(u-w/2-.021, v-height*.71, u+w/2+.021, v+height*.71, background)
        letter(rgb, x, z, title, centre, height, text)

    def glass(x0, y0, x1, y1):
        box(x0, y0, x1, y1, (.20,.21,.19))
        inset = .009
        panes = rect(x, z, x0+inset, y0+.026, x1-inset, y1-.026)
        reflect = 0.10 * np.maximum(0, 1 - abs(z - 0.66 - x*0.35) * 2)
        rgb[panes] = (np.array((.23,.30,.31)) + reflect[...,None])[panes]

    if slot in ("fence", "trailers"):
        boards = 0.036 * np.sin(np.floor(x*52)*4.4) - 0.085 * ((x*52)%1 < .10)
        rgb += boards[..., None]
        upper = 0.53 if slot == "fence" else 0.59
        corr = (.024 * np.sin(x*390) + weather*.52)[...,None] + (.59,.61,.55)
        rgb = mix(rgb, corr, (z > upper).astype(float))
        box(0, upper-.013, 1, upper+.003, (.37,.36,.30))
        box(0, 0, 1, .07, (.34,.32,.25))
        if slot == "trailers":
            sign("TRAILERS", (.51,.44), .105)
    elif slot in ("teal", "red", "house", "interior"):
        lap = ((z + 0.002*np.sin(x*53)) * (19 if slot != "house" else 14))%1
        rgb += (-.075 * (lap < .075) + .033 * ((lap > .08)&(lap < .19)))[...,None]
        if slot in ("teal", "red"):
            rgb = mix(rgb, np.array((.55,.55,.49)) + (.037*np.sin(x*290)+weather)[...,None], (z > .625).astype(float))
            box(0,.605,1,.626,(.33,.35,.30))
        box(0,0,1,.075,(.35,.33,.29))
    elif slot in ("block", "brick", "bank", "drain"):
        courses = 10 if slot == "brick" else 5
        seam = ((z*courses)%1 < .041) | (((x*19+np.floor(z*courses)*.5)%1 < .021) & (slot == "brick"))
        rgb += (weather*.38 - seam*.072)[...,None]
        if slot in ("bank", "drain"):
            rgb = mix(rgb, np.array((.39,.33,.235)), np.clip((.39-z)*1.5 + .12 * np.sin(x*121), 0, .42))
        if slot == "block":
            rgb += (.027*np.cos(x*445))[...,None]
            box(0,.57,1,.582,(.37,.35,.30))
            rgb[z>.582] += (.09,.10,.10)
        if slot == "drain":
            box(0,.26,1,.55,(.33,.49,.53))
            sign("B  DRAIN", (.5,.58), .124, (.17,.33,.42))
    elif slot in ("bus", "bus_end", "van", "van_end", "trailer_a", "trailer_b", "trailer_end", "apv"):
        if slot in ("bus", "van", "trailer_a", "trailer_b", "apv"):
            for cx in (.19,.80):
                tyre = ((x-cx)/(.056 if slot != "apv" else .11))**2 + ((z-.12)/.28)**2
                paint(rgb, tyre < 1, (.23,.22,.19))
                paint(rgb, tyre < .40, (.35,.35,.31))
                paint(rgb, tyre < .095, (.21,.23,.21))
        if slot == "bus":
            box(0,.47,1,.51,(.26,.25,.19))
            for i in range(7):
                glass(.09+i*.12,.65,.19+i*.12,.88)
            sign("SCHOOL BUS", (.52,.40), .074, (.67,.52,.26), (.24,.24,.18))
        elif slot == "bus_end":
            glass(.10,.56,.90,.83)
            box(.08,.24,.24,.34,(.83,.77,.52))
            box(.76,.24,.92,.34,(.83,.77,.52))
            box(.24,.15,.76,.31,(.28,.28,.23))
        elif slot in ("van", "van_end"):
            glass(.70 if slot == "van" else .13,.59,.94,.85)
            box(.11,.42,.94,.47,(.46,.26,.18))
            if slot == "van_end":
                box(.12,.19,.26,.31,(.57,.30,.26))
                box(.74,.19,.88,.31,(.57,.30,.26))
        elif slot.startswith("trailer"):
            rgb += (.026*np.cos(z*196))[...,None]
            box(0,.31,1,.41,(.38,.45,.38) if slot == "trailer_a" else (.50,.34,.22))
            glass(.19,.58,.43,.81)
            glass(.67,.58,.87,.81)
        else:
            box(.08,.44,.91,.49,(.32,.32,.24))
            box(.12,.57,.23,.74,(.34,.36,.28))
            box(.77,.57,.88,.74,(.34,.36,.28))
    elif slot in ("roof", "shingle", "trailer_top", "metal", "stairs", "apv_top"):
        rows = 34 if slot == "metal" else 9 if slot == "shingle" else 4
        panel = ((x*23)%1 < .075) | ((z*rows)%1 < .038)
        rib = .008 * np.cos(x*136) if slot == "metal" else .017 * np.cos(x*136)
        rgb += (panel * -.079 + rib)[...,None]
        if slot == "metal":
            stamped = np.cos(x*180+z*430)*np.cos(x*190-z*424)
            rgb += (.026*stamped)[...,None]
        if slot == "apv_top":
            box(.17,.27,.40,.71,(.33,.36,.27))
            box(.65,.36,.79,.66,(.35,.39,.31))
    elif slot in ("low_north", "low_south", "jump"):
        bottom = .02 if slot != "jump" else .84
        band = (z > bottom)&(z < bottom+.13)
        paint(rgb, band, (.66,.55,.28))
        paint(rgb, band & ((x*13+z*4)%1 < .31), (.29,.27,.22))
        if slot.startswith("low_"):
            sign("LOW CLEARANCE", (.5,.48), .073, (.36,.31,.16))
    elif slot == "cover":
        rgb += (.028*np.cos(z*150))[...,None]
        box(0,.07,1,.20,(.36,.35,.30))
        box(0,.70,1,.78,(.39,.38,.34))
    elif slot == "office":
        sign("OFFICE", (.5,.54), .17)
    elif slot == "catwalk":
        box(0,.59,1,1,(.54,.57,.52))
        sign("CATWALK", (.5,.44), .112, (.36,.30,.16))
    return rgb + grain[..., None]*.30
