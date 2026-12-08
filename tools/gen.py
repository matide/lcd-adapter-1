"""Generate KiCad schematic for the KD035WVFID121A-C043A -> Waveshare ESP32-P4-NANO (DSI J1) adapter.

Layout is in grid units (1 u = 2.54 mm). Each functional block is drawn inside a dashed frame
with its title just outside the top-left corner. Parts inside a block are wired together;
net labels are only used for signals that travel between blocks.

Usage: python tools/gen.py <project dir>
"""
import uuid, os, sys
from sexp import flat, pins, q, dump, prop

OUT = sys.argv[1]
PROJ = "lcd-adapter-1"
ROOT = str(uuid.uuid5(uuid.NAMESPACE_URL, "rupidex/lcd-adapter-1/root"))
_n = [0]
G = 2.54


def U():
    _n[0] += 1
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "rupidex/lcd-adapter-1/v2/%d" % _n[0]))


def f(v):
    s = ("%.4f" % v).rstrip('0').rstrip('.')
    return "0" if s in ("-0", "") else s


def mm(u):
    return round(u * G, 4)


def key(x, y):
    return (round(x, 3), round(y, 3))


POWER = {"GND": "power:GND", "+3V3": "power:+3V3", "+1V8": "power:+1V8"}
lib_syms = {}
items = []
wires = []          # [(x1,y1,x2,y2)] in mm
pinpts = []         # every symbol pin end point (mm)
lblpts = []         # label anchor points (mm)
cnt = {"pwr": 0}


def need(libid):
    if libid not in lib_syms:
        l, n = libid.split(':')
        s = flat(l, n)
        s[1] = q(libid)
        lib_syms[libid] = s
    return lib_syms[libid]


def eff(size=1.27, justify=None, hide=False, bold=False):
    e = "(effects (font (size %s %s)%s)%s)" % (f(size), f(size), " (bold yes)" if bold else "",
                                               (" (justify %s)" % justify) if justify else "")
    return e + (" (hide yes)" if hide else "")


def prop_s(name, val, x, y, ang=0, justify=None, hide=False):
    return '(property %s %s (at %s %s %s)%s %s)' % (
        q(name), q(val), f(x), f(y), f(ang), " (hide yes)" if hide else "", eff(justify=justify))


def xform(px, py, rot, mirror):
    """Library pin offset (y up) -> sheet offset (y down)."""
    dx, dy = px, -py
    if mirror:
        dx = -dx
    for _ in range(int(rot) // 90):
        dx, dy = dy, -dx
    return dx, dy


def symbol(libid, ref, value, xu, yu, fp="", rot=0, mirror=False, dnp=False, in_bom=True,
           refpos=None, valpos=None, extra=None):
    """Place a symbol at grid position (xu, yu). refpos/valpos = (xu, yu, justify) or None (hidden).
    Returns {pin number: (x_mm, y_mm)}."""
    s = need(libid)
    x, y = mm(xu), mm(yu)
    desc = prop(s, "Description") or ""
    ds = prop(s, "Datasheet") or ""
    fp = fp or prop(s, "Footprint") or ""
    isPower = libid.startswith("power:")
    out = ['(symbol (lib_id %s) (at %s %s %s)%s (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) (uuid %s)'
           % (q(libid), f(x), f(y), f(rot), " (mirror y)" if mirror else "",
              "no" if (isPower or not in_bom) else "yes", "yes" if dnp else "no", q(U()))]

    def fld(name, val, pos, hide=False):
        if pos is None:
            return prop_s(name, val, x, y, hide=True)
        j = pos[2] if len(pos) > 2 else None
        ang = 90 if int(rot) % 180 == 90 else 0  # keep visible text horizontal on rotated symbols
        return prop_s(name, val, mm(pos[0]), mm(pos[1]), ang=ang, justify=None if j in (None, "center") else j, hide=hide)

    out.append(fld("Reference", ref, refpos, hide=isPower or refpos is None))
    out.append(fld("Value", value, valpos, hide=valpos is None))
    out.append(prop_s("Footprint", fp, x, y, hide=True))
    out.append(prop_s("Datasheet", ds, x, y, hide=True))
    extra = dict(extra or {})
    out.append(prop_s("Description", extra.pop("Description", desc), x, y, hide=True))
    # all other library fields (Rupidex set: Mount Type, Rating, Manufacturer, ...), overridable by extra
    for e in s:
        if isinstance(e, list) and e[0] == 'property':
            k = e[1][1:-1]
            if k in ("Reference", "Value", "Footprint", "Datasheet", "Description") or k.startswith("ki_"):
                continue
            out.append(prop_s(k, extra.pop(k, prop(s, k) or ""), x, y, hide=True))
    for k, v in extra.items():
        out.append(prop_s(k, v, x, y, hide=True))
    res = {}
    for p in pins(s):
        out.append('(pin %s (uuid %s))' % (q(p['num']), q(U())))
        dx, dy = xform(p['x'], p['y'], rot, mirror)
        res[p['num']] = (round(x + dx, 4), round(y + dy, 4))
        pinpts.append(res[p['num']])
    out.append('(instances (project %s (path %s (reference %s) (unit 1))))' % (q(PROJ), q("/" + ROOT), q(ref)))
    out.append(')')
    items.append('\n'.join(out))
    return res


# ---------------------------------------------------------------- drawing primitives (grid units)
def W(*pts):
    """Polyline wire through grid points."""
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        wires.append((mm(x1), mm(y1), mm(x2), mm(y2)))


def Wm(*pts):
    """Polyline wire through mm points (e.g. pin coordinates)."""
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        wires.append((x1, y1, x2, y2))


def u(p):
    return (round(p[0] / G, 3), round(p[1] / G, 3))


def pwr(net, xu, yu, d=None):
    """Power symbol whose connection point is at (xu, yu); d = direction the symbol points."""
    cnt["pwr"] += 1
    ref = "#PWR%03d" % cnt["pwr"]
    if d is None:
        d = (0, 1) if net == "GND" else (0, -1)
    if net == "GND":
        rot = {(0, 1): 0, (-1, 0): 270, (1, 0): 90, (0, -1): 180}[d]
    else:
        rot = {(0, -1): 0, (-1, 0): 90, (1, 0): 270, (0, 1): 180}[d]
    if d == (0, 1):
        vp = (xu, yu + 1.6, "center") if net == "GND" else (xu, yu + 1.6, "center")
    elif d == (0, -1):
        vp = (xu, yu - 1.4, "center")
    elif d == (-1, 0):
        vp = (xu - 1.9, yu, "right")
    else:
        vp = (xu + 2.6, yu + 0.1, "left")
    symbol(POWER[net], ref, net, xu, yu, rot=rot, refpos=None, valpos=vp)


def flag(xu, yu):
    cnt["pwr"] += 1
    symbol("power:PWR_FLAG", "#FLG%02d" % cnt["pwr"], "PWR_FLAG", xu, yu, in_bom=False,
           refpos=None, valpos=(xu, yu - 1.6, "center"))


def label(net, xu, yu, d):
    lblpts.append((mm(xu), mm(yu)))
    ang, just = {(-1, 0): (180, "right bottom"), (1, 0): (0, "left bottom"),
                 (0, -1): (90, "left bottom"), (0, 1): (270, "right bottom")}[d]
    items.append('(label %s (at %s %s %s) %s (uuid %s))' % (q(net), f(mm(xu)), f(mm(yu)), f(ang), eff(justify=just), q(U())))


def nc(p):
    items.append('(no_connect (at %s %s) (uuid %s))' % (f(p[0]), f(p[1]), q(U())))


def text(t, xu, yu, size=1.27, bold=False, justify="left top"):
    items.append('(text %s (exclude_from_sim no) (at %s %s 0) %s (uuid %s))'
                 % (q(t), f(mm(xu)), f(mm(yu)), eff(size=size, bold=bold, justify=justify), q(U())))


def block(x1, y1, x2, y2, title):
    items.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.254) (type dash) (color 0 0 132 1)) '
                 '(fill (type none)) (uuid %s))' % (f(mm(x1)), f(mm(y1)), f(mm(x2)), f(mm(y2)), q(U())))
    text(title, x1, y1 - 0.35, size=1.8, bold=True, justify="left bottom")


def stub(p, net, d, length=2):
    """Wire from pin p (mm) in direction d for `length` units, ending in a label or power symbol."""
    a = u(p)
    b = (a[0] + d[0] * length, a[1] + d[1] * length)
    W(a, b)
    if net in POWER:
        pwr(net, b[0], b[1], d)
    else:
        label(net, b[0], b[1], d)


# ---------------------------------------------------------------- parts helpers
# Passives come from the Rupidex libraries (C:/Rupidex/KiCad/kicad-libs). Some RPX passives point at a
# footprint library that does not exist (RPX_SRPX_EIA), so those get a valid KiCad footprint here.
PASSIVE = {  # size code: (library symbol, footprint override or "" = keep library footprint)
    "R0402": ("RPX_Resistor:R_0402", ""),
    "R0603": ("RPX_Resistor:R_0603", "Resistor_SMD:R_0603_1608Metric"),
    "C0402": ("RPX_Capacitor:C_0402", "Capacitor_SMD:C_0402_1005Metric"),
    "C0603": ("RPX_Capacitor:C_0603", ""),
    "C0805": ("RPX_Capacitor:C_0805", ""),
}
R0402, R0603, C0402, C0603, C0805 = "R0402", "R0603", "C0402", "C0603", "C0805"
RATING = {  # (size, value): (Rating, Tolerance)
    ("C0402", "100nF"): ("16V X7R", "10%"), ("C0402", "220nF"): ("16V X7R", "10%"),
    ("C0402", "1uF"): ("10V X5R", "10%"), ("C0603", "4.7uF"): ("10V X5R", "10%"),
    ("C0805", "1uF"): ("50V X7R", "10%"),
    ("R0402", None): ("1/16W", "1%"), ("R0603", None): ("1/10W", "1%"),
}


LCSC = {  # (size, value): LCSC / JLCPCB part number (JLCPCB parts library, checked 2026-12-05)
    ("C0402", "100nF"): "C1525", ("C0402", "1uF"): "C52923", ("C0603", "4.7uF"): "C19666",
    ("C0402", "220nF"): "C16772", ("C0805", "1uF"): "C28323",
    ("R0402", "10k"): "C25744", ("R0402", "4.7k"): "C25900", ("R0603", "11R"): "C25184",
    ("R0402", "100k"): "C25741", ("R0603", "10R"): "C22859",
}


def passive_extra(size, val, extra=None):
    r, t = RATING.get((size, val)) or RATING[(size, None)]
    e = {"Rating": r, "Tolerance": t}
    if (size, val) in LCSC:
        e.update({"Supplier 1": "LCSC", "Supplier Part Number 1": LCSC[(size, val)]})
    e.update(extra or {})
    return e


def RV(ref, val, xu, ytop, fp=R0402, dnp=False, extra=None):
    """Vertical resistor with pin 1 at (xu, ytop) and pin 2 at (xu, ytop + 3)."""
    lib, fpo = PASSIVE[fp]
    return symbol(lib, ref, val, xu, ytop + 1.5, fp=fpo, dnp=dnp, extra=passive_extra(fp, val, extra),
                  refpos=(xu + 0.9, ytop + 1.1, "left"), valpos=(xu + 0.9, ytop + 2.1, "left"))


def CV(ref, val, xu, ytop, fp=C0402):
    lib, fpo = PASSIVE[fp]
    return symbol(lib, ref, val, xu, ytop + 1.5, fp=fpo, extra=passive_extra(fp, val),
                  refpos=(xu + 1.0, ytop + 1.1, "left"), valpos=(xu + 1.0, ytop + 2.1, "left"))


def cap_to_gnd(ref, val, xu, yrail, fp=C0402):
    """Capacitor hanging from a rail at row yrail, bottom to GND."""
    p = CV(ref, val, xu, yrail, fp)
    pwr("GND", xu, yrail + 3)
    return p


L = "lcd-adapter-1:"  # project-local library (libs/), see tools/make_lib.py

# ======================================================================== BLOCK 1: J1 (NANO DSI)
block(7, 10, 44, 48, "1  FROM ESP32-P4-NANO DSI CONNECTOR")
J1 = symbol(L + "AFA07-S15ECA-00", "J1", "AFA07-S15ECA-00", 20, 22,
            refpos=(19.5, 12.6, "center"), valpos=(19.5, 13.6, "center"))
# Pin order is the mirror of the NANO's own J1 numbering (NANO pin n -> adapter pin 16-n):
# the cable lands reversed on this top-contact connector.
j1sig = {"4": "I2C_SDA", "5": "I2C_SCL", "7": "DSI_D0_P", "8": "DSI_D0_N", "10": "DSI_CLK_P",
         "11": "DSI_CLK_N", "13": "DSI_D1_P", "14": "DSI_D1_N"}
for pn, net in j1sig.items():
    stub(J1[pn], net, (-1, 0), 5)
for pn in ("3", "6", "9", "12", "15"):
    stub(J1[pn], "GND", (-1, 0), 1)
# +3V3 supply in (pins 1/2) with power flag
W((18, 15), (16, 15), (16, 16), (18, 16))
W((16, 15), (16, 13), (14, 13), (10, 13))
pwr("+3V3", 10, 13)
flag(14, 13)
# shield / mounting pads
W((20, 31), (20, 32), (23, 32))
pwr("GND", 20, 32)
flag(23, 32)
text("Adapter J1 pinout (mirror of NANO J1):\n"
     " 1, 2 ESP_3V3     3 GND\n"
     " 4 SDA (GPIO7)   5 SCL (GPIO8)\n"
     " 6 GND      7 DSI_D0_P   8 DSI_D0_N\n"
     " 9 GND     10 DSI_CLK_P 11 DSI_CLK_N\n"
     "12 GND     13 DSI_D1_P  14 DSI_D1_N\n"
     "15 GND\n\n"
     "NANO has 2.2k pull-ups on SCL/SDA.\n"
     "+3V3 and GND enter the adapter here.", 23.5, 14.5)

# ======================================================================== BLOCK 2: LCD & TOUCH (J2 TFT, J3 CTP)
block(50, 10, 160, 48, "2  LCD & TOUCH INTERFACE")
# ---- J2 (LCD TFT) + VCI / IOVCC decoupling
J2 = symbol(L + "AFC07-S20ECA-00", "J2", "AFC07-S20ECA-00", 90, 26,
            refpos=(89.5, 14.6, "center"), valpos=(89.5, 15.6, "center"))
for pn in ("1", "3", "5", "8"):
    nc(J2[pn])
j2sig = {"2": "LEDK", "4": "LEDA", "11": "DSI_D1_P", "12": "DSI_D1_N",
         "14": "DSI_CLK_P", "15": "DSI_CLK_N", "17": "DSI_D0_P", "18": "DSI_D0_N"}
for pn, net in j2sig.items():
    stub(J2[pn], net, (-1, 0), 4)
for pn in ("10", "13", "16", "19"):
    stub(J2[pn], "GND", (-1, 0), 1)
W((88, 36), (87, 36), (87, 35))  # pin 20 joins pin 19 GND
W((90, 38), (90, 39))
pwr("GND", 90, 39)
# VCI (pin 6) = +3V3 with C4/C5
W((88, 22), (62, 22), (62, 14), (70, 14))
pwr("+3V3", 62, 14)
cap_to_gnd("C4", "4.7uF", 66, 14, C0603)
cap_to_gnd("C5", "100nF", 70, 14)
# IOVCC (pin 7) = +1V8 with C6/C7
W((88, 23), (60, 23), (60, 40), (68, 40))
W((60, 40), (57, 40))
pwr("+1V8", 57, 40)
cap_to_gnd("C6", "1uF", 64, 40)
cap_to_gnd("C7", "100nF", 68, 40)
# RESET (pin 9) = LCD_RESET: pull-up R2 to IOVCC, R2/C1 power-on reset (NANO GPIO via TP3, open-drain)
stub(J2["9"], "LCD_RESET", (-1, 0), 4)
W((84, 25), (64, 25))
symbol("RPX_Resistor:R_0402", "R2", "10k", 62.5, 25, rot=90, extra=passive_extra(R0402, "10k"),
       refpos=(62.5, 26.8, "center"), valpos=(62.5, 27.8, "center"))
W((61, 25), (60, 25))
cap_to_gnd("C1", "100nF", 68, 25)
text("VCI   (pin 6) = 3.3 V\nIOVCC (pin 7) = 1.8 V (U1)\nRESET (pin 9) active low,\n  IOVCC level\n"
     "LEDA/LEDK (4/2): 7 LEDs\n  in series, ~21 V @ 20 mA\nPins 1, 3, 5, 8: NC\n\n"
     "Place C1, C4-C7 close to\nJ2 pins 6/7/9.", 93.5, 17)

# ---- J3 (touch panel, FT5436)
J3 = symbol(L + "AFC07-S08ECA-00", "J3", "AFC07-S08ECA-00", 150, 24,
            refpos=(149.5, 18.6, "center"), valpos=(149.5, 19.6, "center"))
stub(J3["1"], "GND", (-1, 0), 1)
stub(J3["8"], "GND", (-1, 0), 1)
stub(J3["4"], "I2C_SCL", (-1, 0), 4)
stub(J3["5"], "I2C_SDA", (-1, 0), 4)
W((150, 30), (150, 31))
pwr("GND", 150, 31)
# IOVCC (2) + VDD (3) = +3V3 with C11/C12
W((148, 22), (146, 22), (146, 23), (148, 23))
W((146, 22), (130, 22))
pwr("+3V3", 130, 22)
cap_to_gnd("C12", "4.7uF", 132, 22, C0603)
cap_to_gnd("C11", "100nF", 136, 22)
# TOUCH_INT (6): pull-up R6, NANO GPIO via TP2 (block 3)
W((148, 26), (138, 26), (138, 36), (126, 36))
RV("R6", "10k", 130, 33)
pwr("+3V3", 130, 33)
label("TOUCH_INT", 126, 36, (-1, 0))
# TOUCH_RST (7): pull-up R5 + C13 (power-on reset), NANO GPIO via TP4 (block 3)
W((148, 27), (141, 27), (141, 42), (124, 42))
label("TOUCH_RST", 124, 42, (-1, 0))
RV("R5", "10k", 133, 39)
pwr("+3V3", 133, 39)
cap_to_gnd("C13", "100nF", 137, 42)
text("FT5436 I2C address 0x38.\nIOVCC = VDD = 3.3 V.\nTOUCH_INT, TOUCH_RST:\nNANO GPIOs via TP2/TP4\n(block 3).", 143, 37.5)

# ======================================================================== BLOCK 3: test points to NANO GPIOs
block(7, 54, 60, 97, "3  FROM ESP32-P4-NANO P1 CONNECTOR")
for tp, net, y in (("TP3", "LCD_RESET", 62), ("TP4", "TOUCH_RST", 66), ("TP1", "BL_CTRL", 70), ("TP2", "TOUCH_INT", 74)):
    label(net, 14, y, (-1, 0))
    W((14, y), (30, y))
    symbol("RPX_Connector:TestPoint", tp, net, 30, y, in_bom=False, fp="RPX_TestPoint:TestPoint_Pad_D2.0mm",
           refpos=(30.6, y - 2.6, "left"), valpos=(30.6, y - 1.6, "left"))
text("Fly-wire each test point to the ESP32-P4-NANO P1 header (2x13, 2.54 mm).\n"
     "Suggested GPIOs (used only on P1). GND comes through J1.\n"
     "  TP3 LCD_RESET  GPIO20 (P1-13)  OPEN-DRAIN output, active low. R2 pulls up\n"
     "                 to the 1.8 V IOVCC: never drive it high (push-pull 3.3 V).\n"
     "  TP4 TOUCH_RST  GPIO21 (P1-15)  output, active low, R5 pull-up 3.3 V\n"
     "  TP1 BL_CTRL    GPIO22 (P1-16)  output, PWM (LEDC) 20-30 kHz, active high,\n"
     "                 R4 pull-down keeps the backlight off at boot (block 5)\n"
     "  TP2 TOUCH_INT  GPIO5  (P1-11)  input, active low (R6 pull-up), falling-edge\n"
     "                 interrupt; LP GPIO, so touch can wake the P4 from deep sleep\n"
     "Avoid GPIO37/38 (UART0 to the USB bridge), GPIO24-27 (USB PHYs), GPIO36 (strap).\n"
     "I2C bus (J1): ES8311 0x18 (on NANO), FT5436 0x38.", 9, 78)

# ======================================================================== BLOCK 4: U1 (IOVCC 1.8 V)
block(63, 54, 104, 97, "4  LCD IOVCC SUPPLY 1.8 V")
U1 = symbol(L + "AP2112K-1.8", "U1", "AP2112K-1.8", 80, 66,
            refpos=(80, 61.8, "center"), valpos=(80, 62.8, "center"))
W((68, 65), (77, 65))
W((77, 66), (75, 66), (75, 65))
pwr("+3V3", 68, 65)
cap_to_gnd("C2", "1uF", 71, 65)
W((80, 69), (80, 70))
pwr("GND", 80, 70)
nc(U1["4"])
W((83, 65), (96, 65))
cap_to_gnd("C3", "1uF", 89, 65)
pwr("+1V8", 96, 65)
text("VCI = 3.3 V direct from +3V3.\n"
     "IOVCC = +1V8 from U1\n"
     "(LCD init code expects 1.8 V).", 65, 80)

# ======================================================================== BLOCK 5: U2 (backlight)
block(107, 54, 160, 97, "5  BACKLIGHT DRIVER")
o = 1  # x offset of block content
# BL_CTRL (NANO GPIO via TP1) -> CTRL, R4 pull-down = off while the GPIO is Hi-Z
label("BL_CTRL", 118 + o, 68, (-1, 0))
W((118 + o, 68), (133 + o, 68))
RV("R4", "100k", 124 + o, 68)
pwr("GND", 124 + o, 71)
# U2 boost converter
U2 = symbol(L + "TPS61165DBVR", "U2", "TPS61165DBVR", 136 + o, 69,
            refpos=(136 + o, 65.3, "center"), valpos=(136 + o, 76.6, "center"))
W((133 + o, 67), (131 + o, 67), (131 + o, 60), (142 + o, 60))
W((131 + o, 60), (128 + o, 60))
pwr("+3V3", 128 + o, 60)
cap_to_gnd("C8", "4.7uF", 134 + o, 60, C0603)
W((133 + o, 69), (130 + o, 69))
cap_to_gnd("C9", "220nF", 130 + o, 69)
W((136 + o, 73), (136 + o, 74))
pwr("GND", 136 + o, 74)
symbol("RPX_Inductor:NRS5020T100MMGJ", "L1", "10uH", 142 + o, 61.5, fp="RPX_Inductor:NRS5020T100MMGJ",
       extra={"Description": "Power inductor 10uH 20% 1.3A 5x5x2mm"}, refpos=(142.9 + o, 61.1, "left"), valpos=(142.9 + o, 61.9, "left"))
# SW node -> D1 -> LEDA
W((139 + o, 67), (142 + o, 67), (142 + o, 63))
W((142 + o, 67), (143 + o, 67))
symbol("RPX_Diode:PMEG40T30ER", "D1", "PMEG40T30ERX", 144.5 + o, 67, rot=180, refpos=(144.5 + o, 65.6, "center"), valpos=(144.5 + o, 68.6, "center"))
W((146 + o, 67), (153 + o, 67))
label("LEDA", 153 + o, 67, (1, 0))
cap_to_gnd("C10", "1uF", 149 + o, 67, C0805)
# FB: straight to LEDK / current sense R3 (TI SLVS790 typical application)
W((139 + o, 68), (140 + o, 68), (140 + o, 73), (153 + o, 73))
label("LEDK", 153 + o, 73, (1, 0))
RV("R3", "10R", 146 + o, 73, fp=R0603)
pwr("GND", 146 + o, 76)
text("BL_CTRL (TP1, NANO GPIO): low / Hi-Z = OFF (R4 pull-down), high = ON.\n"
     "PWM dimming (ESP32-P4 LEDC), 6.5-100 kHz, 20-30 kHz recommended:\n"
     "  V_FB = duty x 200 mV,  I_LED = V_FB / R3 (10 R) = duty x 20 mA\n"
     "  (LCD spec IF 15-20 mA, 7 LEDs, VF 21 V)\n"
     "CTRL low > 2.5 ms -> U2 shuts down. Don't hold CTRL low > 160 us in the\n"
     "  first 1 ms after enable, or U2 enters EasyScale mode (not used).\n"
     "TPS61165 OVP ~38 V protects against an open LCD FPC.\n"
     "Input ~170 mA from +3V3 at full brightness.", 109, 82)


# ---------------------------------------------------------------- connectivity post-processing
def on_seg(p, s):
    x, y = p
    x1, y1, x2, y2 = s
    if (abs(x - x1) < 1e-3 and abs(y - y1) < 1e-3) or (abs(x - x2) < 1e-3 and abs(y - y2) < 1e-3):
        return False
    if abs(x1 - x2) < 1e-3:
        return abs(x - x1) < 1e-3 and min(y1, y2) < y < max(y1, y2)
    if abs(y1 - y2) < 1e-3:
        return abs(y - y1) < 1e-3 and min(x1, x2) < x < max(x1, x2)
    return False


ws = [w for w in wires if key(w[0], w[1]) != key(w[2], w[3])]
points = set(key(w[0], w[1]) for w in ws) | set(key(w[2], w[3]) for w in ws) | set(key(*p) for p in pinpts) | set(key(*p) for p in lblpts)
changed = True
while changed:  # split wires at T-taps so every connection is an end point
    changed = False
    for i, s in enumerate(ws):
        for p in points:
            if on_seg(p, s):
                ws[i:i + 1] = [(s[0], s[1], p[0], p[1]), (p[0], p[1], s[2], s[3])]
                changed = True
                break
        if changed:
            break
deg = {}
for w in ws:
    for k in (key(w[0], w[1]), key(w[2], w[3])):
        deg[k] = deg.get(k, 0) + 1
for p in pinpts:
    k = key(*p)
    if k in deg:
        deg[k] += 1
for w in ws:
    items.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid %s))'
                 % (f(w[0]), f(w[1]), f(w[2]), f(w[3]), q(U())))
for k, d in sorted(deg.items()):
    if d >= 3:
        items.append('(junction (at %s %s) (diameter 0) (color 0 0 0 0) (uuid %s))' % (f(k[0]), f(k[1]), q(U())))

# ---------------------------------------------------------------- write file
title = ("(title_block (title %s) (date \"2026-12-05\") (rev \"A\") (company \"Rupidex\"))"
         % q("LCD Adapter KD035WVFID121A / ESP32-P4-NANO"))

doc = ['(kicad_sch (version 20250610) (generator "eeschema") (generator_version "10.0")',
       '(uuid %s)' % q(ROOT), '(paper "A3")', title, '(lib_symbols']
for s in lib_syms.values():
    doc.append(dump(s, 1))
doc.append(')')
doc.extend(items)
doc.append('(sheet_instances (path "/" (page "1")))')
doc.append('(embedded_fonts no)')
doc.append(')')
SCH = os.path.join(OUT, PROJ + ".kicad_sch")
open(SCH, "w", encoding="utf8", newline="\n").write('\n'.join(doc) + '\n')
print("symbols:", len(lib_syms), "items:", len(items), "wires:", len(ws))

# Re-save through KiCad so the file is in KiCad 10's native format. Opening the raw generated
# (older-version) file in the eeschema GUI and saving it has dropped every junction three times,
# disconnecting all T-connections; a file already in native format avoids that conversion.
import subprocess
CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
if os.path.exists(CLI):
    subprocess.run([CLI, "sch", "upgrade", "--force", SCH], check=True, capture_output=True)
    print("re-saved in KiCad native format, junctions:", open(SCH, encoding="utf8").read().count("(junction"))
else:
    print("WARNING: kicad-cli not found; run 'kicad-cli sch upgrade --force' on the schematic")
