"""Build the project-local KiCad library (libs/) for parts that are not in C:/Rupidex/KiCad/kicad-libs.

Creates
  libs/lcd-adapter-1.kicad_sym   symbols with the Rupidex (RPX_*) property set
  libs/lcd-adapter-1.pretty/     footprints (from KiCad's datasheet-based library, 3D path -> project)
  libs/3dmodels/                 STEP models
  libs/datasheets/               datasheets (downloaded / copied)
  sym-lib-table, fp-lib-table    project library tables (nickname "lcd-adapter-1")

Usage: python tools/make_lib.py <project dir> [<download dir with datasheet PDFs>]
"""
import os, re, shutil, sys
from sexp import flat, q, uq, dump

PRJ = sys.argv[1]
DL = sys.argv[2] if len(sys.argv) > 2 else None
NICK = "lcd-adapter-1"
KICAD = "C:/Program Files/KiCad/10.0/share/kicad"
RPX = "C:/Rupidex/KiCad/kicad-libs"
LIBS = os.path.join(PRJ, "libs")
DS = "${KIPRJMOD}/libs/datasheets/"
for d in ("", "lcd-adapter-1.pretty", "3dmodels", "datasheets"):
    os.makedirs(os.path.join(LIBS, d), exist_ok=True)

# Property set used by every symbol in kicad-libs (RPX_*), in the same order.
RPX_FIELDS = ["Description", "Mount Type", "Layer", "Rating", "Package", "Tolerance", "Manufacturer",
              "ManufacturerPartNumber", "Supplier 1", "Supplier Part Number 1", "Component Category"]

# name: (KiCad source symbol, properties)
PARTS = {
    # FPC connectors: JUSHUO top-contact (ECA) series, all slide lock, 0.3 mm FFC/FPC
    "AFA07-S15ECA-00": ("Connector_Generic_MountingPin:Conn_01x15_MountingPin", dict(
        Reference="J", Value="AFA07-S15ECA-00",
        Footprint=NICK + ":JUSHUO_AFA07-S15ECA-00_1x15-1MP_P1.0mm_Horizontal",
        Datasheet="https://www.lcsc.com/datasheet/C262742.pdf",
        Description="FFC/FPC connector, 15 pos, 1.0 mm pitch, right angle, SMT, ZIF slide lock, top contact, H2.5, tin",
        **{"Mount Type": "SMT", "Layer": "Top", "Rating": "see datasheet", "Package": "Pitch 1.0mm",
           "Manufacturer": "JUSHUO", "ManufacturerPartNumber": "AFA07-S15ECA-00",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C262742", "Component Category": "A"},
        ki_keywords="FFC FPC connector 15 pos 1.0mm ZIF top contact DSI", ki_fp_filters="JUSHUO*AFA07*")),
    "AFC07-S20ECA-00": ("Connector_Generic_MountingPin:Conn_01x20_MountingPin", dict(
        Reference="J", Value="AFC07-S20ECA-00",
        Footprint=NICK + ":JUSHUO_AFC07-S20ECA-00_1x20-1MP_P0.5mm_Horizontal",
        Datasheet="https://www.lcsc.com/datasheet/C262641.pdf",
        Description="FFC/FPC connector, 20 pos, 0.5 mm pitch, right angle, SMT, ZIF slide lock, top contact, H2.0, tin",
        **{"Mount Type": "SMT", "Layer": "Top", "Rating": "0.5A 50V", "Package": "Pitch 0.5mm",
           "Manufacturer": "JUSHUO", "ManufacturerPartNumber": "AFC07-S20ECA-00",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C262641", "Component Category": "A"},
        ki_keywords="FFC FPC connector 20 pos 0.5mm ZIF top contact", ki_fp_filters="JUSHUO*AFC07*")),
    "AFC07-S08ECA-00": ("Connector_Generic_MountingPin:Conn_01x08_MountingPin", dict(
        Reference="J", Value="AFC07-S08ECA-00",
        Footprint=NICK + ":JUSHUO_AFC07-S08ECA-00_1x08-1MP_P0.5mm_Horizontal",
        Datasheet="https://www.lcsc.com/datasheet/C262581.pdf",
        Description="FFC/FPC connector, 8 pos, 0.5 mm pitch, right angle, SMT, ZIF slide lock, top contact, H2.0, tin",
        **{"Mount Type": "SMT", "Layer": "Top", "Rating": "0.5A 50V", "Package": "Pitch 0.5mm",
           "Manufacturer": "JUSHUO", "ManufacturerPartNumber": "AFC07-S08ECA-00",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C262581", "Component Category": "A"},
        ki_keywords="FFC FPC connector 8 pos 0.5mm ZIF top contact", ki_fp_filters="JUSHUO*AFC07*")),
    "PCA9557PW": ("Interface_Expansion:PCA9557PW", dict(
        Reference="U", Value="PCA9557PW",
        Footprint="RPX_Package_TO_SOT_SMD:TSSOP-16_4.4x5mm_P0.65mm",
        Datasheet="https://www.nxp.com/docs/en/data-sheet/PCA9557.pdf",
        Description="8-bit I2C-bus and SMBus I/O port with reset, IO0 open-drain, 2.3-5.5V, TSSOP-16",
        **{"Mount Type": "SMD", "Layer": "Top", "Rating": "2.3-5.5V 400kHz", "Package": "TSSOP-16",
           "Manufacturer": "NXP Semiconductors", "ManufacturerPartNumber": "PCA9557PW,118",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C141380", "Component Category": "A"},
        ki_keywords="I2C IO expander GPIO port reset", ki_fp_filters="TSSOP*4.4x5mm*P0.65mm*")),
    "MCP4725A0T-E_CH": ("Analog_DAC:MCP4725xxx-xCH", dict(
        Reference="U", Value="MCP4725A0T-E/CH",
        Footprint="RPX_Package_TO_SOT_SMD:SOT-23-6",
        Datasheet="https://ww1.microchip.com/downloads/en/DeviceDoc/22039d.pdf",
        Description="12-bit DAC with EEPROM, I2C (address 0x60/0x61), rail-to-rail output, 2.7-5.5V, SOT-23-6",
        **{"Mount Type": "SMD", "Layer": "Top", "Rating": "2.7-5.5V 12-bit", "Package": "SOT-23-6",
           "Manufacturer": "Microchip Technology", "ManufacturerPartNumber": "MCP4725A0T-E/CH",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C144198", "Component Category": "A"},
        ki_keywords="DAC 12-bit I2C EEPROM", ki_fp_filters="SOT?23*")),
    "AP2112K-1.8": ("Regulator_Linear:AP2112K-1.8", dict(
        Reference="U", Value="AP2112K-1.8",
        Footprint="RPX_Package_TO_SOT_SMD:SOT-23-5",
        Datasheet=DS + "AP2112.pdf",
        Description="600mA low dropout linear regulator, with enable pin, 2.5V-6V input voltage range, 1.8V fixed",
        **{"Mount Type": "SMD", "Layer": "Top", "Rating": "600mA 6.5V", "Package": "SOT-23-5",
           "Manufacturer": "Diodes Incorporated", "ManufacturerPartNumber": "AP2112K-1.8TRG1",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C176944", "Component Category": "A"},
        ki_keywords="linear regulator ldo fixed positive", ki_fp_filters="SOT?23?5*")),
    "TPS61165DBVR": ("Driver_LED:TPS61165DBV", dict(
        Reference="U", Value="TPS61165DBVR",
        Footprint="RPX_Package_TO_SOT_SMD:SOT-23-6",
        Datasheet=DS + "tps61165.pdf",
        Description="White LED boost driver, 3-18V in, 38V OVP, 1.2A switch, CTRL enable/PWM/EasyScale, SOT-23-6",
        **{"Mount Type": "SMD", "Layer": "Top", "Rating": "18V in 38V out 1.2A", "Package": "SOT-23-6",
           "Manufacturer": "Texas Instruments", "ManufacturerPartNumber": "TPS61165DBVR",
           "Supplier 1": "LCSC", "Supplier Part Number 1": "C58756", "Component Category": "A"},
        ki_keywords="LED driver boost backlight", ki_fp_filters="SOT?23*")),
}

# footprint name: (KiCad .pretty, 3D model file or None)
FOOTPRINTS = {}


def jushuo_fpc(mpn, n, pitch, pad, mp, mp_out, gap, sig_y, body, height, model_rot, model_dy, lcsc):
    """JUSHUO top-contact FPC connector footprint from the datasheet "recommended P.C.B. pattern layout".
    KiCad FFC convention: contact pads at -y, FPC entry (slider) at +y, pin 1 at -x.
      pad     signal pad (w, l);  mp  mounting pad (w, h);  mp_out  MP centre beyond the outer pin centre
      gap     MP centre y - signal pad centre y (datasheet: pad top -> MP bottom minus half pad and half MP)
      sig_y   signal pad centre y, chosen so the MP pads sit where the EasyEDA 3D model's fitting nails are
      body    (half width, y back, y front) from the 3D model; height for the description
    3D model: libs/3dmodels/<name>.step, STEP from LCSC/EasyEDA (easyeda2kicad). The raw STEP is not centred on
    the footprint: model_dy is EasyEDA's own 3D-model translation for the part (KiCad offset y, sign for our
    orientation), checked against a 3D render (connector fronts land on the body front)."""
    name = "JUSHUO_%s_1x%02d-1MP_P%.1fmm_Horizontal" % (mpn, n, pitch)
    a = (n - 1) * pitch / 2
    my = sig_y + gap
    mx = a + mp_out
    bx, by0, by1 = body
    pad_top = sig_y - pad[1] / 2
    cx = max(bx, mx + mp[0] / 2) + 0.25
    cy0, cy1 = min(by0, pad_top) - 0.25, max(by1, my + mp[1] / 2) + 0.25
    r = lambda v: round(v * 20) / 20 if v > 0 else -round(-v * 20) / 20           # courtyard on 0.05 grid
    cx, cy0, cy1 = r(cx + 0.024), r(cy0 - 0.024), r(cy1 + 0.024)
    f = lambda v: ("%.3f" % v).rstrip("0").rstrip(".")
    L = ['(footprint "%s"' % name, '\t(version 20241229)', '\t(generator "lcd_adapter_make_lib")',
         '\t(layer "F.Cu")',
         '\t(descr "JUSHUO %s, FFC/FPC connector, %d pos, %smm pitch, H%s, slide lock, top contact, SMT right angle, '
         '%s")' % (mpn, n, f(pitch), f(height), "https://www.lcsc.com/datasheet/%s.pdf" % lcsc),
         '\t(tags "FFC FPC connector top contact JUSHUO %s")' % mpn,
         '\t(property "Reference" "REF**" (at 0 %s 0) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))' % f(cy0 - 0.8),
         '\t(property "Value" "%s" (at 0 %s 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))' % (mpn, f(cy1 + 0.8)),
         '\t(attr smd)']
    def line(x0, y0, x1, y1, layer, w):
        L.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (layer "%s"))'
                 % (f(x0), f(y0), f(x1), f(y1), w, layer))
    for (x0, y0, x1, y1) in ((-bx, by0, bx, by0), (bx, by0, bx, by1), (bx, by1, -bx, by1), (-bx, by1, -bx, by0)):
        line(x0, y0, x1, y1, "F.Fab", 0.1)
    line(-a - 0.5, by0, -a, by0 + 0.7, "F.Fab", 0.1); line(-a, by0 + 0.7, -a + 0.5, by0, "F.Fab", 0.1)   # pin 1
    sx0 = my + mp[1] / 2 + 0.3                                                   # silk sides: below MP, off the front
    if by1 - 0.6 > sx0:
        line(-bx - 0.11, sx0, -bx - 0.11, by1 - 0.6, "F.SilkS", 0.12)
        line(bx + 0.11, sx0, bx + 0.11, by1 - 0.6, "F.SilkS", 0.12)
    line(-a - pad[0] / 2 - 0.3, pad_top, -a - pad[0] / 2 - 0.3,                  # pin 1 mark, clear of the MP pad
         min(pad_top + pad[1], my - mp[1] / 2 - 0.25), "F.SilkS", 0.12)
    for (x0, y0, x1, y1) in ((-cx, cy0, cx, cy0), (cx, cy0, cx, cy1), (cx, cy1, -cx, cy1), (-cx, cy1, -cx, cy0)):
        line(x0, y0, x1, y1, "F.CrtYd", 0.05)
    L.append('\t(fp_text user "${REFERENCE}" (at 0 %s 0) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))'
             % f((by0 + by1) / 2 + 0.5))
    for i in range(n):
        L.append('\t(pad "%d" smd rect (at %s %s) (size %s %s) (layers "F.Cu" "F.Paste" "F.Mask"))'
                 % (i + 1, f(-a + i * pitch), f(sig_y), f(pad[0]), f(pad[1])))
    for sx in (-1, 1):
        L.append('\t(pad "MP" smd rect (at %s %s) (size %s %s) (layers "F.Cu" "F.Paste" "F.Mask"))'
                 % (f(sx * mx), f(my), f(mp[0]), f(mp[1])))
    L.append('\t(model "${KIPRJMOD}/libs/3dmodels/%s.step" (offset (xyz 0 %s 0)) (scale (xyz 1 1 1)) '
             '(rotate (xyz 0 0 %s)))' % (name, f(model_dy), f(model_rot)))
    L.append('\t(embedded_fonts no)')
    L.append(')')
    return name, "\n".join(L) + "\n"


# Datasheet land patterns (LCSC C262742 AFA07-S**E**, C262641/C262581 AFC07-S**ECA-00):
#   AFA07: pads 0.60 x 1.80 @1.0; MP 2.60 x 3.00, outer edge 3.65 beyond pin 1 (centre 2.35); pad top -> MP bottom 4.57
#   AFC07: pads 0.30 x 1.20 @0.5; MP 2.20 x 3.30, outer edge 2.70 beyond pin 1 (centre 1.60); pad top -> MP bottom 4.42
# Body (from the EasyEDA 3D models): AFA07-S15 22.0 x 6.75 x H2.5, AFC07 ((n-1)*0.5+6.1) x 5.2 x H2.0
CUSTOM_FOOTPRINTS = [
    jushuo_fpc("AFA07-S15ECA-00", 15, 1.0, (0.6, 1.8), (2.6, 3.0), 2.35, 4.57 - 0.9 - 1.5, 1.01 - 2.17,
               (11.0, -1.74, 5.01), 2.5, 0, -1.64, "C262742"),
    jushuo_fpc("AFC07-S20ECA-00", 20, 0.5, (0.3, 1.2), (2.2, 3.3), 1.60, 4.42 - 0.6 - 1.65, 1.14 - 2.17,
               (7.8, -1.30, 3.90), 2.0, 0, -1.30, "C262641"),
    jushuo_fpc("AFC07-S08ECA-00", 8, 0.5, (0.3, 1.2), (2.2, 3.3), 1.60, 4.42 - 0.6 - 1.65, 1.08 - 2.17,
               (4.8, -1.32, 3.88), 2.0, 180, -1.279, "C262581"),
]


def make_symbol(name, src, props):
    lib, sym = src.split(":")
    s = flat(lib, sym)
    old = uq(s[1])
    pos = {}
    body = []
    for e in s[2:]:
        if isinstance(e, list) and e[0] == "property":
            pos[uq(e[1])] = e
        elif isinstance(e, list) and e[0] == "symbol":
            e[1] = q(name + uq(e[1])[len(old):])
            body.append(e)
        else:
            body.append(e)
    head = [e for e in body if not (isinstance(e, list) and e[0] == "symbol")]
    units = [e for e in body if isinstance(e, list) and e[0] == "symbol"]
    out = ["symbol", q(name)] + [e for e in head if not (isinstance(e, list) and e[0] in ("embedded_fonts",))]
    for k in ["Reference", "Value", "Footprint", "Datasheet"] + RPX_FIELDS + ["ki_keywords", "ki_fp_filters"]:
        v = props.get(k, "")
        if k in pos:
            at = [a for a in pos[k] if isinstance(a, list) and a[0] == "at"][0]
        else:
            at = ["at", "0", "0", "0"]
        hide = k not in ("Reference", "Value")
        out.append(["property", q(k), q(v), at,
                    ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hide else [])])
    out += units
    out.append(["embedded_fonts", "no"])
    return out


syms = ["kicad_symbol_lib", ["version", "20250114"], ["generator", q("lcd_adapter_make_lib")],
        ["generator_version", q("10.0")]]
for name, (src, props) in PARTS.items():
    syms.append(make_symbol(name, src, props))
with open(os.path.join(LIBS, NICK + ".kicad_sym"), "w", encoding="utf8", newline="\n") as fh:
    fh.write(dump(syms) + "\n")

for fpn, (klib, shapes) in FOOTPRINTS.items():
    t = open(f"{KICAD}/footprints/{klib}.pretty/{fpn}.kicad_mod", encoding="utf8").read()
    step = fpn + ".step"
    if shapes and os.path.exists(f"{KICAD}/3dmodels/{shapes}/{step}"):
        shutil.copy(f"{KICAD}/3dmodels/{shapes}/{step}", os.path.join(LIBS, "3dmodels", step))
        t = re.sub(r'\(model "[^"]+"', '(model "${KIPRJMOD}/libs/3dmodels/%s"' % step, t)
    t = re.sub(r'\(footprint "[^"]+"', '(footprint "%s"' % fpn, t, count=1)
    open(os.path.join(LIBS, NICK + ".pretty", fpn + ".kicad_mod"), "w", encoding="utf8", newline="\n").write(t)
for fpn, t in CUSTOM_FOOTPRINTS:
    open(os.path.join(LIBS, NICK + ".pretty", fpn + ".kicad_mod"), "w", encoding="utf8", newline="\n").write(t)
# drop footprints / 3D models of parts no longer used
keep = set(FOOTPRINTS) | {n for n, _ in CUSTOM_FOOTPRINTS}
for sub, ext in ((NICK + ".pretty", ".kicad_mod"), ("3dmodels", ".step")):
    for fn in os.listdir(os.path.join(LIBS, sub)):
        if fn.endswith(ext) and fn[:-len(ext)] not in keep:
            os.remove(os.path.join(LIBS, sub, fn))

# JUSHUO FPC connector STEP models (libs/3dmodels/JUSHUO_*.step) come from LCSC/EasyEDA via easyeda2kicad and are
# kept in the project; this script does not fetch them.
for src in (f"{RPX}/datasheet/Connector/tsw-xxx-xx-xxx-x-xx-xxx-mkt.pdf",):
    shutil.copy(src, os.path.join(LIBS, "datasheets"))
if DL:
    for fn in os.listdir(DL):
        p = os.path.join(DL, fn)
        if fn.lower().endswith(".pdf") and open(p, "rb").read(5) == b"%PDF-":
            shutil.copy(p, os.path.join(LIBS, "datasheets", fn))

open(os.path.join(PRJ, "sym-lib-table"), "w", newline="\n").write(
    '(sym_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/libs/%s.kicad_sym") '
    '(options "") (descr "Project-local symbols (parts not in kicad-libs)"))\n)\n' % (NICK, NICK))
open(os.path.join(PRJ, "fp-lib-table"), "w", newline="\n").write(
    '(fp_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/libs/%s.pretty") '
    '(options "") (descr "Project-local footprints (parts not in kicad-libs)"))\n)\n' % (NICK, NICK))
print("local library written to", LIBS)
