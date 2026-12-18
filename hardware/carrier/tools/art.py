"""Silkscreen and copper artwork: flames, logs, labels."""
import math

import pcbnew
from pcbnew import FromMM

from design import PARTS, J1_NAMES, J3_NAMES, pin_xy, devkit_x, J1_Y, J2_Y, J3_Y

FS, BS = pcbnew.F_SilkS, pcbnew.B_SilkS


def bez(p0, p1, p2, p3, n=14):
    out = []
    for i in range(1, n + 1):
        t = i / n
        a = (1 - t) ** 3; b = 3 * (1 - t) ** 2 * t; c = 3 * (1 - t) * t * t; d = t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


# A flame in unit space: x right, y up, base at (0, 0), tip near y = 1.
OUTER = [
    ((0.00, 0.00), (0.30, 0.00), (0.46, 0.16), (0.42, 0.38)),
    ((0.42, 0.38), (0.39, 0.52), (0.30, 0.56), (0.33, 0.72)),   # right flick
    ((0.33, 0.72), (0.22, 0.66), (0.16, 0.74), (0.10, 0.86)),
    ((0.10, 0.86), (0.07, 0.93), (0.07, 0.97), (0.09, 1.04)),   # main tip
    ((0.09, 1.04), (-0.08, 0.95), (-0.20, 0.82), (-0.16, 0.64)),
    ((-0.16, 0.64), (-0.24, 0.70), (-0.32, 0.68), (-0.36, 0.60)),  # left flick
    ((-0.36, 0.60), (-0.46, 0.42), (-0.44, 0.12), (-0.22, 0.03)),
    ((-0.22, 0.03), (-0.15, 0.00), (-0.07, 0.00), (0.00, 0.00)),
]
INNER = [
    ((0.00, 0.06), (0.17, 0.06), (0.25, 0.18), (0.21, 0.32)),
    ((0.21, 0.32), (0.17, 0.45), (0.08, 0.52), (0.04, 0.66)),
    ((0.04, 0.66), (-0.06, 0.55), (-0.14, 0.48), (-0.18, 0.34)),
    ((-0.18, 0.34), (-0.23, 0.18), (-0.15, 0.06), (0.00, 0.06)),
]


def path(segs, cx, base, s, mirror=False):
    pts = [segs[0][0]]
    for seg in segs:
        pts += bez(*seg)
    k = -1 if mirror else 1
    return [(cx + k * x * s, base - y * s) for x, y in pts]


def shrink(pts, cx, cy, d):
    """Pull points toward (cx, cy) by d mm (good enough for convex-ish blobs)."""
    out = []
    for x, y in pts:
        vx, vy = x - cx, y - cy
        L = math.hypot(vx, vy) or 1
        out.append((x - vx / L * d, y - vy / L * d))
    return out


def centroid(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def poly(board, P, layer, pts, holes=(), width=0.0, filled=True):
    ps = pcbnew.SHAPE_POLY_SET()
    ps.NewOutline()
    for x, y in pts:
        ps.Append(P(x, y))
    for h in holes:
        hi = ps.NewHole()
        for x, y in h:
            ps.Append(P(x, y), 0, hi)
    if holes:
        ps.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_POLY)
    s.SetPolyShape(ps)
    s.SetFilled(filled)
    s.SetLayer(layer)
    s.SetWidth(FromMM(width))
    board.Add(s)


def line(board, P, layer, a, b, w=0.15):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b))
    s.SetLayer(layer); s.SetWidth(FromMM(w))
    board.Add(s)


def circle(board, P, layer, c, r, w=0.15, filled=False):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_CIRCLE)
    s.SetCenter(P(*c)); s.SetEnd(P(c[0] + r, c[1]))
    s.SetLayer(layer); s.SetWidth(FromMM(w)); s.SetFilled(filled)
    board.Add(s)


def text(board, P, layer, s, xy, size=1.0, bold=False, angle=0, justify="center",
         thick=None):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(P(*xy))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(FromMM(size), FromMM(size)))
    t.SetTextThickness(FromMM(thick if thick else size * (0.2 if bold else 0.15)))
    t.SetBold(bold)
    t.SetTextAngleDegrees(angle)
    if layer == BS:
        t.SetMirrored(True)
    h = {"center": pcbnew.GR_TEXT_H_ALIGN_CENTER, "left": pcbnew.GR_TEXT_H_ALIGN_LEFT,
         "right": pcbnew.GR_TEXT_H_ALIGN_RIGHT}[justify]
    t.SetHorizJustify(h)
    board.Add(t)


def flame(board, P, cx, base, s, mirror=False, copper_core=True, layer=FS):
    outer = path(OUTER, cx, base, s, mirror)
    inner = path(INNER, cx, base, s, mirror)
    if copper_core and layer == FS:
        hole = inner
        core = shrink(inner, *centroid(inner), 0.25)
        poly(board, P, layer, outer, holes=[hole])
        poly(board, P, pcbnew.F_Cu, core)        # bare HASL/ENIG shine
        poly(board, P, pcbnew.F_Mask, core)
    else:
        poly(board, P, layer, outer, holes=[inner])


def log(board, P, layer, c, length, thick, ang):
    a = math.radians(ang)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    hl, ht = length / 2, thick / 2
    pts = [(c[0] + sx * hl * ux + sy * ht * vx, c[1] + sx * hl * uy + sy * ht * vy)
           for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    for i in range(3):
        line(board, P, layer, pts[i], pts[(i + 1) % 4], 0.2)
    # bark lines and end grain
    for f in (-0.25, 0.1, 0.35):
        p0 = (c[0] + f * length * ux - 0.15 * thick * vx, c[1] + f * length * uy - 0.15 * thick * vy)
        p1 = (p0[0] + 0.12 * length * ux, p0[1] + 0.12 * length * uy)
        line(board, P, layer, p0, p1, 0.15)
    end = (c[0] + hl * ux, c[1] + hl * uy)
    circle(board, P, layer, end, ht * 0.95, 0.15)
    circle(board, P, layer, end, ht * 0.45, 0.15)


def pin_label(n, names):
    nm = names[n]
    if nm.isdigit():
        return "IO" + nm
    return nm


ROLE = {4: "DHT", 11: "SCL", 12: "SDA", 15: "GDO0", 16: "CSN", 17: "MOSI",
        18: "SCK", 19: "MISO"}


def draw(board, P):
    # ---- front: title, fire and logs in the free lower-right corner
    text(board, P, FS, "ESP32 PROFLAME", (80.5, 28.2), size=2.0, bold=True)
    text(board, P, FS, "fireplace carrier  ~  rev A  ~  2026", (80.5, 31.0), size=0.9)
    flame(board, P, 80.5, 43.4, 11.0)
    flame(board, P, 74.6, 43.6, 6.8, mirror=True)
    flame(board, P, 86.6, 43.6, 6.4)
    log(board, P, FS, (77.6, 45.0), 12.5, 2.2, 8)
    log(board, P, FS, (83.6, 45.2), 12.5, 2.2, 172)
    # embers
    for x, y in [(70.6, 46.6), (72.0, 47.8), (89.8, 47.4), (91.2, 46.4)]:
        circle(board, P, FS, (x, y), 0.35, 0.15, filled=True)

    # ---- devkit: outline hints, labels on every pin (visible with it unplugged)
    for n in range(1, 23):
        x, _ = pin_xy("J1", n)
        lbl = pin_label(n, {i + 1: v for i, v in enumerate(J1_NAMES)})
        if n in ROLE:
            lbl = ROLE[n] if n in (4,) else f"{ROLE[n]}"
        text(board, P, FS, lbl, (x, J1_Y + 1.6), size=0.8, angle=-90, justify="left")
        x3, _ = pin_xy("J3", n)
        lbl3 = pin_label(n, {i + 1: v for i, v in enumerate(J3_NAMES)})
        text(board, P, FS, lbl3, (x3, J3_Y - 1.6), size=0.8, angle=-90, justify="right")
    text(board, P, FS, "ESP32-S3 DevKitC  (N16R8)", (34.0, 20.6), size=1.3, bold=True)
    text(board, P, FS, "fit J2 (1.0 in rows) OR J3 (0.9 in rows)", (34.0, 23.4), size=0.9)
    text(board, P, FS, "USB", (3.0, 22.0), size=1.0, bold=True, angle=90)
    line(board, P, FS, (3.0, 25.0), (3.0, 28.6), 0.2)
    line(board, P, FS, (3.0, 28.6), (2.2, 27.6), 0.2)
    line(board, P, FS, (3.0, 28.6), (3.8, 27.6), 0.2)
    text(board, P, FS, "J1", (devkit_x(1) + 2.6, J1_Y), size=0.9, bold=True)
    text(board, P, FS, "J2", (devkit_x(1) + 2.6, J2_Y), size=0.9, bold=True)
    text(board, P, FS, "J3", (devkit_x(1) + 2.6, J3_Y), size=0.9, bold=True)
    # antenna keepout hatch outline
    ax0, ax1 = devkit_x(1) + 2.0, devkit_x(1) + 8.8
    for i in range(3):
        y = J1_Y + 4 + i * 3.6
        line(board, P, FS, (ax0 + 1.6, y), (ax1 - 0.4, y + 2.2), 0.12)
    text(board, P, FS, "ANT", ((ax0 + ax1) / 2, J1_Y + 2.4), size=0.8)

    # ---- radio
    x0, y0 = pin_xy("J4", 1)
    top, bot = y0 + 3.81 - 7.5, y0 + 3.81 + 7.5
    for a, b in [((74.4, top), (99.4, top)), ((74.4, bot), (99.4, bot)),
                 ((74.4, top), (74.4, bot))]:
        line(board, P, FS, a, b, 0.15)
    for n in range(1, 9):
        x, y = pin_xy("J4", n)
        nm = PARTS["J4"]["names"][n]
        if n % 2:
            continue
        text(board, P, FS, nm, (x + 1.5, y), size=0.8, justify="left")
    text(board, P, FS, "E07-M1101D", (91.0, 13.0), size=1.0, bold=True)
    text(board, P, FS, "CC1101  3V3 ONLY", (91.0, 15.3), size=0.8)
    text(board, P, FS, "ANT  >>", (94.0, 20.8), size=1.0, bold=True)
    text(board, P, FS, "C1", (pin_xy("C1", 2)[0], 8.0), size=0.8)
    text(board, P, FS, "C2", (pin_xy("C2", 2)[0], 8.0), size=0.8)

    # ---- lower headers
    for ref, title, side in [("J5", "SENSOR I2C", 1), ("J6", "DHT", 1), ("J7", "EXPANSION", 1)]:
        p = PARTS[ref]
        xs = [pin_xy(ref, n)[0] for n in p["names"]]
        y = p["pin1"][1]
        for n, nm in p["names"].items():
            x, _ = pin_xy(ref, n)
            text(board, P, FS, nm, (x, y - 1.6), size=0.8, angle=90, justify="left")
        tx = (min(xs) + max(xs)) / 2
        ty = y + 2.0 if ref != "J7" else y + 2.25
        text(board, P, FS, f"{ref} {title}", (tx, ty), size=0.8)

    # ---- back: a hearth, the warnings, and the credits
    cx, base = 34.0, 29.0
    # mantel and firebox
    line(board, P, BS, (20.0, 13.6), (48.0, 13.6), 0.3)
    line(board, P, BS, (19.0, 15.2), (49.0, 15.2), 0.3)
    line(board, P, BS, (19.0, 13.6), (19.0, 15.2), 0.3)
    line(board, P, BS, (49.0, 13.6), (49.0, 15.2), 0.3)
    line(board, P, BS, (22.0, 15.2), (22.0, 30.4), 0.3)
    line(board, P, BS, (46.0, 15.2), (46.0, 30.4), 0.3)
    line(board, P, BS, (18.5, 30.4), (49.5, 30.4), 0.3)
    flame(board, P, cx, base, 11.5, layer=BS)
    flame(board, P, cx - 6.0, base + 0.2, 7.0, mirror=True, layer=BS)
    flame(board, P, cx + 6.0, base + 0.2, 6.6, layer=BS)
    for x in (24.2, 43.8):
        circle(board, P, BS, (x, 17.4), 0.6, 0.2)

    text(board, P, BS, "Keep it cozy.", (81.0, 28.4), size=2.0, bold=True)
    text(board, P, BS, "esp32-proflame carrier rev A", (81.0, 31.4), size=0.9)
    text(board, P, BS, "MIT licence  -  any Proflame 2 fireplace", (81.0, 33.2), size=0.8)
    text(board, P, BS, "Controls a gas appliance:", (81.0, 38.0), size=0.9, bold=True)
    text(board, P, BS, "always test OFF first.", (81.0, 39.8), size=0.9, bold=True)
    text(board, P, BS, "Radio is 3.3 V only.  Fit J2 or J3, not both.", (81.0, 42.6), size=0.8)
    text(board, P, BS, "Antenna on before power.", (81.0, 44.4), size=0.8)
