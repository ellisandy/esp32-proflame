"""Build proflame-carrier.kicad_pcb with KiCad's pcbnew API (KiCad 7+)."""
import math
import os
import sys

import pcbnew
from pcbnew import VECTOR2I, FromMM

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import (PARTS, HOLES, BOARD_W, BOARD_H, CORNER_R, pin_xy, uid,
                    J1_Y, J2_Y, J3_Y, devkit_x)
import art

OUT = sys.argv[1]
FPLIB = "/usr/share/kicad/footprints"


def P(x, y):
    return VECTOR2I(FromMM(x), FromMM(y))


board = pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth = FromMM(0.2)
ds.m_MinClearance = FromMM(0.2)
ds.m_CopperEdgeClearance = FromMM(0.3)
ds.m_ViasMinSize = FromMM(0.6)
ds.m_MinThroughDrill = FromMM(0.3)
ds.m_SilkClearance = FromMM(0.0)
nc = ds.m_NetSettings.m_DefaultNetClass
nc.SetClearance(FromMM(0.2))
nc.SetTrackWidth(FromMM(0.25))
nc.SetViaDiameter(FromMM(0.8))
nc.SetViaDrill(FromMM(0.4))

nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(board, name)
        board.Add(n)
        nets[name] = n
    return nets[name]


# ---------------------------------------------------------------- outline
def edge_line(a, b):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
    board.Add(s)


def edge_arc(c, start, end):
    s = pcbnew.PCB_SHAPE(board)
    s.SetShape(pcbnew.SHAPE_T_ARC)
    mid_ang = math.atan2((start[1] + end[1]) / 2 - c[1], (start[0] + end[0]) / 2 - c[0])
    mid = (c[0] + CORNER_R * math.cos(mid_ang), c[1] + CORNER_R * math.sin(mid_ang))
    s.SetArcGeometry(P(*start), P(*mid), P(*end))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(FromMM(0.1))
    board.Add(s)


W, H, R = BOARD_W, BOARD_H, CORNER_R
edge_line((R, 0), (W - R, 0)); edge_line((W, R), (W, H - R))
edge_line((W - R, H), (R, H)); edge_line((0, H - R), (0, R))
edge_arc((W - R, R), (W - R, 0), (W, R))
edge_arc((W - R, H - R), (W, H - R), (W - R, H))
edge_arc((R, H - R), (R, H), (0, H - R))
edge_arc((R, R), (0, R), (R, 0))

# -------------------------------------------------------------- footprints
for ref, p in PARTS.items():
    fp = pcbnew.FootprintLoad(f"{FPLIB}/{p['lib']}.pretty", p["fp"])
    fp.SetReference(ref)
    fp.SetValue(p["value"])
    fp.SetFPID(pcbnew.LIB_ID(p["lib"], p["fp"]))
    fp.SetPath(pcbnew.KIID_PATH("/" + uid("sym:" + ref)))
    board.Add(fp)
    # choose the rotation that puts pin 1 and pin 2 where design.py says
    want1 = pin_xy(ref, 1)
    want2 = pin_xy(ref, 2)
    for ang in (0, 90, 180, 270):
        fp.SetOrientationDegrees(ang)
        fp.SetPosition(P(0, 0))
        p1 = fp.FindPadByNumber("1").GetPosition()
        fp.SetPosition(VECTOR2I(P(*want1).x - p1.x, P(*want1).y - p1.y))
        q2 = fp.FindPadByNumber("2").GetPosition()
        if abs(q2.x - P(*want2).x) < 1000 and abs(q2.y - P(*want2).y) < 1000:
            break
    else:
        raise SystemExit(f"no rotation fits {ref}")
    for pad in fp.Pads():
        n = int(pad.GetNumber())
        got = pad.GetPosition()
        exp = P(*pin_xy(ref, n))
        assert abs(got.x - exp.x) < 1000 and abs(got.y - exp.y) < 1000, (ref, n)
        if n in p["nets"]:
            pad.SetNet(net(p["nets"][n]))
    # references: small, on the fab layer; silkscreen carries its own labels
    if ref == "J3":  # alternative row: shares J2's space, so no silk or courtyard
        for item in list(fp.GraphicalItems()):
            if item.GetLayer() in (pcbnew.F_SilkS, pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                fp.Remove(item)
    fp.Reference().SetLayer(pcbnew.F_Fab)
    fp.Value().SetLayer(pcbnew.F_Fab)
    fp.Value().SetVisible(False)

for ref, (x, y) in HOLES.items():
    fp = pcbnew.FootprintLoad(f"{FPLIB}/MountingHole.pretty", "MountingHole_3.2mm_M3")
    fp.SetReference(ref); fp.SetValue("M3")
    fp.SetFPID(pcbnew.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    fp.SetPath(pcbnew.KIID_PATH("/" + uid("sym:" + ref)))
    fp.SetPosition(P(x, y))
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)

# ------------------------------------------------------------------ tracks
F, B = pcbnew.F_Cu, pcbnew.B_Cu


def track(netname, layer, pts, width=0.25):
    for a, b in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(*a)); t.SetEnd(P(*b))
        t.SetWidth(FromMM(width)); t.SetLayer(layer); t.SetNet(net(netname))
        board.Add(t)


def via(netname, xy):
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(P(*xy))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(F, B)
    v.SetWidth(FromMM(0.8)); v.SetDrill(FromMM(0.4))
    v.SetNet(net(netname))
    board.Add(v)


def j1(n):
    return pin_xy("J1", n)


def j4(n):
    return pin_xy("J4", n)


# SPI + GDO0: up into a channel above J1 (F.Cu), down to the radio on B.Cu
spi = [  # (net, J1 pin, channel y, drop x, E07 pin)
    ("RF_MISO", 19, 3.4, 72.0, 7),
    ("RF_SCK", 18, 4.4, 73.0, 5),
    ("RF_MOSI", 17, 5.4, 82.0, 6),
    ("RF_CSN", 16, 6.4, 81.0, 4),
    ("RF_GDO0", 15, 7.4, 74.0, 3),
]
for name, jp, cy, dx, ep in spi:
    sx, sy = j1(jp)
    ex, ey = j4(ep)
    track(name, F, [(sx, sy), (sx, cy), (dx, cy)])
    via(name, (dx, cy))
    track(name, B, [(dx, cy), (dx, ey), (ex, ey)])

# 3V3 to the radio and its capacitors, over the top of the channel
x1, y1 = j1(1)
track("+3V3", B, [(x1, y1), (x1, 1.8)])
via("+3V3", (x1, 1.8))
track("+3V3", F, [(x1, 1.8), (84.0, 1.8), (84.0, 10.4), (j4(2)[0], 10.4), j4(2)])
c1, c2 = pin_xy("C1", 1), pin_xy("C2", 1)
track("+3V3", F, [(84.0, c1[1]), c1, c2])

# 3V3 to the lower headers: B.Cu down between the J3 pads, then an F.Cu bus
x2, y2 = j1(2)
track("+3V3", F, [(x1, y1), (x2, y2)])
bx = x2 + 1.27
track("+3V3", B, [(x2, y2), (bx, y2 + 1.27), (bx, 40.0)])
via("+3V3", (bx, 40.0))
j5_3v3, j7_3v3, j6_3v3 = pin_xy("J5", 2), pin_xy("J7", 2), pin_xy("J6", 1)
track("+3V3", F, [(bx, 40.0), (j5_3v3[0], 40.0), j5_3v3])
track("+3V3", F, [(j7_3v3[0], 40.0), j7_3v3])
track("+3V3", F, [(j6_3v3[0], 40.0), j6_3v3])
r1a, r1b = pin_xy("R1", 1), pin_xy("R1", 2)
track("+3V3", F, [j6_3v3, r1a])


def drop(name, jp, dest, mid_y=None):
    """B.Cu from a J1 pin, jog half a pitch, straight down between J3 pads."""
    sx, sy = j1(jp)
    vx = sx + 1.27
    pts = [(sx, sy), (vx, sy + 1.27)]
    if mid_y is None:
        pts += [(vx, dest[1])]
        if abs(vx - dest[0]) > 0.01:
            pts += [dest]
    else:
        pts += [(vx, mid_y), dest]
    track(name, B, pts)


drop("I2C_SDA", 12, pin_xy("J5", 3))
drop("I2C_SCL", 11, pin_xy("J5", 4))
drop("IO7", 7, pin_xy("J7", 4))
drop("IO6", 6, pin_xy("J7", 5))
drop("IO5", 5, pin_xy("J7", 6))
# DHT data: down, then over to the middle pin of J6
dd = pin_xy("J6", 2)
sx, sy = j1(4)
track("DHT_DATA", B, [(sx, sy), (sx + 1.27, sy + 1.27), (sx + 1.27, 38.5),
                      (dd[0], 38.5 + (dd[0] - sx - 1.27)), dd])
track("DHT_DATA", F, [r1b, (r1b[0], 44.6), (dd[0], 44.6), dd])
# 5 V to the expansion header along the bottom edge
sx, sy = j1(21)
e5 = pin_xy("J7", 1)
track("+5V", B, [(sx, sy), (sx + 1.27, sy + 1.27), (sx + 1.27, 48.8)])
via("+5V", (sx + 1.27, 48.8))
track("+5V", F, [(sx + 1.27, 48.8), (e5[0], 48.8), e5])

# a few GND stitching vias to tie the two pours together
for xy in [(14.0, 1.6), (40.0, 1.4), (92.0, 12.0), (92.0, 26.0),
           (93.5, 42.0), (92.0, 36.0), (6.0, 25.0), (66.5, 48.3), (28.0, 46.5),
           (89.0, 18.0), (86.0, 27.0), (3.0, 12.0), (14.0, 17.0), (57.6, 22.0)]:
    via("GND", xy)

# ---------------------------------------------------------------- zones
def rect_zone(layer, netname, x0, y0, x1, y1, rule=False, layers=None):
    z = pcbnew.ZONE(board)
    if rule:
        z.SetIsRuleArea(True)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowCopperPour(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET(); ls.AddLayer(F); ls.AddLayer(B)
        z.SetLayerSet(ls)
        z.SetZoneName("antenna keepout")
    else:
        z.SetLayer(layer)
        z.SetNet(net(netname))
        z.SetLocalClearance(FromMM(0.3))
        z.SetMinThickness(FromMM(0.25))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(FromMM(0.4))
        z.SetThermalReliefSpokeWidth(FromMM(0.4))
    o = z.Outline()
    o.NewOutline()
    for x, y in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        o.Append(FromMM(x), FromMM(y))
    board.Add(z)
    return z


rect_zone(F, "GND", 0.2, 0.2, W - 0.2, H - 0.2)
rect_zone(B, "GND", 0.2, 0.2, W - 0.2, H - 0.2)
# no copper under the ESP32 module's PCB antenna (past devkit pin 1)
rect_zone(None, None, devkit_x(1) + 1.8, J1_Y - 1.5, devkit_x(1) + 9.0, J2_Y + 1.5, rule=True)

# ------------------------------------------------------------- artwork
art.draw(board, P)

pcbnew.SaveBoard(OUT, board)
board = pcbnew.LoadBoard(OUT)
board.BuildConnectivity()
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
pcbnew.SaveBoard(OUT, board)
print("saved", OUT)
