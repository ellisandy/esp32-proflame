"""Write proflame-carrier.kicad_sch: every connector with net labels per pin.

Footprint paths in the PCB point at these symbol UUIDs, so KiCad's
"Update PCB from schematic" keeps the hand-placed layout.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from design import PARTS, HOLES, uid

OUT = sys.argv[1]
LIBDIR = "/usr/share/kicad/symbols"


def extract(libfile, name):
    txt = open(f"{LIBDIR}/{libfile}.kicad_sym").read()
    i = txt.index(f'(symbol "{name}"')
    depth = 0
    for j in range(i, len(txt)):
        if txt[j] == "(":
            depth += 1
        elif txt[j] == ")":
            depth -= 1
            if depth == 0:
                return txt[i:j + 1]
    raise ValueError(name)


def pins(symtxt):
    out = {}
    for m in re.finditer(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) (\d+)\).*?\(number "(\w+)"',
                         symtxt, re.S):
        out[m.group(4)] = (float(m.group(1)), float(m.group(2)), int(m.group(3)))
    return out


lib_cache = {}


def libsym(lib_id):
    if lib_id not in lib_cache:
        lib, name = lib_id.split(":")
        body = extract(lib, name)
        # rename top symbol to the full lib id; sub-units keep their short names
        body = body.replace(f'(symbol "{name}"', f'(symbol "{lib_id}"', 1)
        lib_cache[lib_id] = body
    return lib_cache[lib_id]


# schematic placement (mm, on a 2.54 grid) of each symbol
SPOTS = {
    "J1": (50.8, 88.9), "J2": (127.0, 88.9), "J3": (190.5, 88.9),
    "J4": (279.4, 63.5), "J5": (279.4, 101.6), "J6": (279.4, 127.0),
    "J7": (279.4, 157.48), "C1": (330.2, 63.5), "C2": (350.52, 63.5),
    "R1": (330.2, 127.0),
}

items = []
symbols = []


def label(name, x, y, ang):
    just = "left" if ang == 0 else "right"
    items.append(f'  (label "{name}" (at {x:.2f} {y:.2f} {ang}) (fields_autoplaced)\n'
                 f'    (effects (font (size 1.27 1.27)) (justify {just} bottom))\n'
                 f'    (uuid {uid("lbl:" + name + f"{x:.2f},{y:.2f}")}))')


def wire(a, b):
    items.append(f'  (wire (pts (xy {a[0]:.2f} {a[1]:.2f}) (xy {b[0]:.2f} {b[1]:.2f}))\n'
                 f'    (stroke (width 0) (type default))\n'
                 f'    (uuid {uid(f"w:{a}{b}")}))')


def noconn(x, y):
    items.append(f'  (no_connect (at {x:.2f} {y:.2f}) (uuid {uid(f"nc:{x},{y}")}))')


ROOT = uid("root-sheet")


def place(ref, lib_id, value, footprint, pos, nets, extra_props=""):
    body = libsym(lib_id)
    pp = pins(body)
    sx, sy = pos
    su = uid("sym:" + ref)
    pin_lines = []
    for num, (px, py, ang) in sorted(pp.items(), key=lambda kv: int(kv[0])):
        ax, ay = sx + px, sy - py
        n = int(num)
        if n in nets:
            # pin pointing right (0) sits on the left: run a stub left, label it
            d = -1 if ang == 0 else 1
            end = (ax + d * 5.08, ay)
            wire((ax, ay), end)
            label(nets[n], end[0], end[1], 180 if d < 0 else 0)
        else:
            noconn(ax, ay)
        pin_lines.append(f'    (pin "{num}" (uuid {uid(f"pin:{ref}:{num}")}))')
    symbols.append(f'''  (symbol (lib_id "{lib_id}") (at {sx:.2f} {sy:.2f} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid {su})
    (property "Reference" "{ref}" (at {sx:.2f} {sy - 30 if lib_id.endswith("x22_Socket") else sy - 8:.2f} 0)
      (effects (font (size 1.27 1.27))))
    (property "Value" "{value}" (at {sx:.2f} {sy + (31 if lib_id.endswith("x22_Socket") else 10):.2f} 0)
      (effects (font (size 1.27 1.27))))
    (property "Footprint" "{footprint}" (at {sx:.2f} {sy:.2f} 0)
      (effects (font (size 1.27 1.27)) hide))
    (property "Datasheet" "~" (at {sx:.2f} {sy:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)){extra_props}
{chr(10).join(pin_lines)}
    (instances
      (project "proflame-carrier"
        (path "/{ROOT}" (reference "{ref}") (unit 1)))))''')


for ref, p in PARTS.items():
    place(ref, p["sym"], p["value"], f'{p["lib"]}:{p["fp"]}', SPOTS[ref], p["nets"])

for i, (ref, _) in enumerate(HOLES.items()):
    place(ref, "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3",
          (330.2 + i * 12.7, 165.1), {})


def note(s, x, y, size=1.27):
    s = s.replace('"', "'")
    items.append(f'  (text "{s}" (at {x:.2f} {y:.2f} 0)\n'
                 f'    (effects (font (size {size} {size})) (justify left bottom))\n'
                 f'    (uuid {uid("txt:" + s)}))')


note("ESP32-S3 DevKitC-1 (N16R8): J1 = devkit J1 (3V3 ... 5V, G), pin 1 at the antenna end", 25.4, 38.1, 1.8)
note("J2 / J3 = devkit J3 row. Fit ONE: J2 for 1.0 in row spacing (most N16R8 boards), J3 for 0.9 in.", 25.4, 43.18)
note("Only the GND pins of the J3 row are used.", 25.4, 46.99)
note("EBYTE E07-M1101D (CC1101), 2x4 socket. 3.3 V ONLY. GDO2 not connected.", 254.0, 45.72)
note("Sensor: any I2C breakout (SHT40, BMP180 ...), Qwiic pin order GND 3V3 SDA SCL.", 254.0, 90.17)
note("DHT11/22 for the bench. Fit R1 only for a bare sensor without its own pull-up.", 254.0, 116.84)
note("Expansion: 5V, 3V3, GND, GPIO7, GPIO6, GPIO5.", 254.0, 146.05)
note("C1/C2: decoupling at the radio's supply.", 320.04, 50.8)
note("Wiring matches firmware/boards/esp32s3-cc1101.yaml: SCK 12, MOSI 11, MISO 13, CSN 10, GDO0 9; "
     "I2C SDA 8, SCL 18; DHT 4.", 25.4, 190.5, 1.5)

lib_block = "\n".join("    " + b.replace("\n", "\n  ") for b in lib_cache.values())

doc = f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid {ROOT})
  (paper "A3")
  (title_block
    (title "esp32-proflame carrier")
    (date "2026-12-18")
    (rev "A")
    (company "esp32-proflame (MIT)")
    (comment 1 "Socketed carrier: ESP32-S3 DevKitC + EBYTE E07-M1101D + I2C sensor")
  )
  (lib_symbols
{lib_block}
  )
{chr(10).join(items)}
{chr(10).join(symbols)}
  (sheet_instances
    (path "/" (page "1")))
)
'''
open(OUT, "w").write(doc)
print("wrote", OUT, len(symbols), "symbols")
