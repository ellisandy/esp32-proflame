"""Shared design data for the esp32-proflame carrier board (Rev A).

One place for parts, nets and pin-1 positions, used by both the PCB and
schematic generators so they always agree.
"""
import uuid

NS = uuid.UUID("5b1c2f0e-6c1a-4a57-9d1e-8f2a3b4c5d6e")


def uid(name):
    return str(uuid.uuid5(NS, name))


PITCH = 2.54
J1_Y = 10.0            # DevKitC "J1" row (3V3 ... 5V, GND)
J2_Y = J1_Y + 25.4     # DevKitC "J3" row, 1.0 in spacing (most N16R8 boards)
J3_Y = J1_Y + 22.86    # same row, 0.9 in spacing (Espressif footprint)
ROW_X0 = 8.0           # x of devkit pin 22 (USB end)


def devkit_x(n):
    """x of devkit header pin n (1 = antenna end, 22 = USB end)."""
    return ROW_X0 + (22 - n) * PITCH


# DevKitC-1 J1, top to bottom (Espressif user guide v1.1)
J1_NAMES = ["3V3", "3V3", "RST", "4", "5", "6", "7", "15", "16", "17", "18",
            "8", "3", "46", "9", "10", "11", "12", "13", "14", "5V", "G"]
J3_NAMES = ["G", "TX", "RX", "1", "2", "42", "41", "40", "39", "38", "37",
            "36", "35", "0", "45", "48", "47", "21", "20", "19", "G", "G"]

J1_NETS = {1: "+3V3", 2: "+3V3", 4: "DHT_DATA", 5: "IO5", 6: "IO6", 7: "IO7",
           11: "I2C_SCL", 12: "I2C_SDA", 15: "RF_GDO0", 16: "RF_CSN",
           17: "RF_MOSI", 18: "RF_SCK", 19: "RF_MISO", 21: "+5V", 22: "GND"}
J3_NETS = {1: "GND", 21: "GND", 22: "GND"}

SOCK = "Connector_PinSocket_2.54mm"
HDR = "Connector_PinHeader_2.54mm"

# ref: dict(lib, fp, value, symbol, pin1 (x, y), dir of pin1->pin2, nets, pin names)
PARTS = {
    "J1": dict(lib=SOCK, fp="PinSocket_1x22_P2.54mm_Vertical", value="DevKitC J1 (1x22 socket)",
               sym="Connector:Conn_01x22_Socket", pin1=(devkit_x(1), J1_Y), dir=(-1, 0),
               nets=J1_NETS, names={i + 1: n for i, n in enumerate(J1_NAMES)}),
    "J2": dict(lib=SOCK, fp="PinSocket_1x22_P2.54mm_Vertical", value="DevKitC J3, 1.0in rows (1x22 socket)",
               sym="Connector:Conn_01x22_Socket", pin1=(devkit_x(1), J2_Y), dir=(-1, 0),
               nets=J3_NETS, names={i + 1: n for i, n in enumerate(J3_NAMES)}),
    "J3": dict(lib=SOCK, fp="PinSocket_1x22_P2.54mm_Vertical", value="DevKitC J3, 0.9in rows (alt, fit one)",
               sym="Connector:Conn_01x22_Socket", pin1=(devkit_x(1), J3_Y), dir=(-1, 0),
               nets=J3_NETS, names={i + 1: n for i, n in enumerate(J3_NAMES)}),
    # Module plugs in face up: pads match the module's own top-view numbering.
    "J4": dict(lib=HDR, fp="PinHeader_2x04_P2.54mm_Vertical", value="E07-M1101D (2x4 socket)",
               sym="Connector_Generic:Conn_02x04_Odd_Even", pin1=(76.0, 13.0), dir=(1, 0),
               nets={1: "GND", 2: "+3V3", 3: "RF_GDO0", 4: "RF_CSN", 5: "RF_SCK",
                     6: "RF_MOSI", 7: "RF_MISO"},
               names={1: "GND", 2: "VCC", 3: "GDO0", 4: "CSN", 5: "SCK", 6: "MOSI",
                      7: "MISO", 8: "GDO2"}),
    "J5": dict(lib=SOCK, fp="PinSocket_1x04_P2.54mm_Vertical", value="I2C sensor (Qwiic order)",
               sym="Connector:Conn_01x04_Socket", pin1=(29.59, 42.5), dir=(1, 0),
               nets={1: "GND", 2: "+3V3", 3: "I2C_SDA", 4: "I2C_SCL"},
               names={1: "GND", 2: "3V3", 3: "SDA", 4: "SCL"}),
    "J6": dict(lib=SOCK, fp="PinSocket_1x03_P2.54mm_Vertical", value="DHT (bench)",
               sym="Connector:Conn_01x03_Socket", pin1=(54.99, 42.5), dir=(1, 0),
               nets={1: "+3V3", 2: "DHT_DATA", 3: "GND"},
               names={1: "3V3", 2: "DAT", 3: "GND"}),
    "J7": dict(lib=SOCK, fp="PinSocket_1x06_P2.54mm_Vertical", value="Expansion",
               sym="Connector:Conn_01x06_Socket", pin1=(39.75, 46.5), dir=(1, 0),
               nets={1: "+5V", 2: "+3V3", 3: "GND", 4: "IO7", 5: "IO6", 6: "IO5"},
               names={1: "5V", 2: "3V3", 3: "GND", 4: "IO7", 5: "IO6", 6: "IO5"}),
    "C1": dict(lib="Capacitor_THT", fp="C_Disc_D3.0mm_W1.6mm_P2.50mm", value="100nF",
               sym="Device:C", pin1=(86.5, 4.0), dir=(0, 1),
               nets={1: "+3V3", 2: "GND"}, names={}),
    "C2": dict(lib="Capacitor_THT", fp="C_Disc_D3.0mm_W1.6mm_P2.50mm", value="10uF",
               sym="Device:C", pin1=(89.5, 4.0), dir=(0, 1),
               nets={1: "+3V3", 2: "GND"}, names={}),
    "R1": dict(lib="Resistor_THT", fp="R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
               value="10k (fit for bare DHT)", sym="Device:R", pin1=(56.0, 47.8), dir=(1, 0),
               nets={1: "+3V3", 2: "DHT_DATA"}, names={}),
}

HOLES = {"H1": (3.5, 3.5), "H2": (96.5, 3.5), "H3": (3.5, 46.5), "H4": (96.5, 46.5)}

BOARD_W, BOARD_H, CORNER_R = 100.0, 50.0, 3.0


def pin_xy(ref, n):
    """Board position of pin n of a part (2x04 handled odd/even)."""
    p = PARTS[ref]
    x1, y1 = p["pin1"]
    dx, dy = p["dir"]
    if p["fp"].startswith("PinHeader_2x04"):
        col, row = (n - 1) % 2, (n - 1) // 2
        return (x1 + col * PITCH, y1 + row * PITCH)
    k = n - 1
    step = 7.62 if ref == "R1" else (2.5 if ref.startswith("C") else PITCH)
    return (x1 + dx * k * step, y1 + dy * k * step)
