"""Render a top/bottom preview PNG of the board from kicad-cli SVG exports."""
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

pcb, outdir = sys.argv[1], sys.argv[2]
PX_PER_MM = 16
tmp = tempfile.mkdtemp()


def layer(name, drill=2, mirror=False):
    svg = os.path.join(tmp, name.replace(".", "_") + ".svg")
    cmd = ["kicad-cli", "pcb", "export", "svg", "--layers", f"{name},Edge.Cuts",
           "--exclude-drawing-sheet", "--page-size-mode", "2", "--black-and-white",
           "--drill-shape-opt", str(drill), "-o", svg, pcb]
    if mirror:
        cmd.insert(4, "--mirror")
    subprocess.run(cmd, check=True, capture_output=True)
    png = svg[:-4] + ".png"
    subprocess.run(["rsvg-convert", 
                    "-d", str(PX_PER_MM * 25.4), "-p", str(PX_PER_MM * 25.4),
                    "-b", "white", "-o", png, svg], check=True)
    a = np.asarray(Image.open(png).convert("L"))
    return a < 128


def board_mask(edge):
    # fill the inside of the outline: flood from the corners marks the outside
    from PIL import ImageDraw
    im = Image.fromarray(np.where(edge, 0, 255).astype(np.uint8))
    for xy in [(0, 0), (im.width - 1, 0), (0, im.height - 1), (im.width - 1, im.height - 1)]:
        ImageDraw.floodfill(im, xy, 128)
    return np.asarray(im) != 128


def side(prefix, mirror):
    edge = layer("Edge.Cuts", mirror=mirror)
    inside = board_mask(edge)
    cu = layer(f"{prefix}.Cu", mirror=mirror) & ~edge
    mask = layer(f"{prefix}.Mask", mirror=mirror) & ~edge
    silk = layer(f"{prefix}.SilkS", mirror=mirror) & ~edge
    holes_src = layer(f"{prefix}.Mask", drill=0, mirror=mirror) & ~edge
    holes = holes_src & ~mask  # pads drawn with drill shape vs without
    img = np.zeros(inside.shape + (3,), np.uint8)
    img[:] = (236, 236, 232)
    soldermask = np.array([28, 28, 30])
    cu_under = np.array([52, 52, 56])
    metal = np.array([214, 214, 220])
    img[inside] = soldermask
    img[inside & cu] = cu_under
    img[inside & mask] = metal
    img[inside & silk & ~mask] = (245, 245, 240)
    img[holes] = (236, 236, 232)
    img[edge] = (120, 120, 120)
    return Image.fromarray(img)


top = side("F", False)
bot = side("B", True)
pad = 30
W = top.width + bot.width + pad * 3
Hh = max(top.height, bot.height) + pad * 2
canvas = Image.new("RGB", (W, Hh), (236, 236, 232))
canvas.paste(top, (pad, pad))
canvas.paste(bot, (pad * 2 + top.width, pad))
os.makedirs(outdir, exist_ok=True)
canvas.save(os.path.join(outdir, "carrier-render.png"))
top.save(os.path.join(outdir, "carrier-top.png"))
bot.save(os.path.join(outdir, "carrier-bottom.png"))
print("ok", canvas.size)
