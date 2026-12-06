"""Generate lcd-adapter-1.kicad_pcb from the schematic netlist (footprints, nets, placement, outline, planes).

Run with KiCad's Python:  "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools/gen_pcb.py .
The netlist is exported from lcd-adapter-1.kicad_sch with kicad-cli, so run tools/gen.py first.
Footprints carry the schematic symbol path, so KiCad's "Update PCB from Schematic" keeps working.
Placement only: tracks are not generated. Re-running overwrites the .kicad_pcb (and any manual routing).
"""
import os, re, subprocess, sys
import pcbnew

PRJ = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
NAME = "lcd-adapter-1"
KICAD = r"C:\Program Files\KiCad\10.0"
CLI = os.path.join(KICAD, "bin", "kicad-cli.exe")
ENV = {"RUPIDEX_LIBS": os.environ.get("RUPIDEX_LIBS", r"C:\Rupidex\KiCad\kicad-libs"), "KIPRJMOD": PRJ,
       "KICAD10_FOOTPRINT_DIR": os.path.join(KICAD, r"share\kicad\footprints")}

# ---------------------------------------------------------------- board + placement (mm, board top-left = 0,0)
OX, OY = 100.0, 80.0          # board origin on the page
W, H = 32.0, 32.0             # board size
# ref: (x, y, rotation deg)
# Orientation follows the display back (photo 2026-12-06): LCD (J2) and touch (J3) FPC tails come in from the left,
# the NANO cable (J1) from the right. Components face away from the display.
# J2 front flush with the left edge; J3 front 4.5 mm further right (touch FPC end is 4.5 mm longer than the LCD FPC end);
# touch FPC centre 14.27 mm below the LCD FPC centre, NANO cable centre 0.70 mm above it.
# DSI: J2 pins 11-18 (left, y 12.65-16.15) -> horizontal band (y 12.2-16.6) -> vertical band at x 19.8-22.65 -> J1 pins 7-14.
# Above the DSI band: LCD supply/reset decoupling at J2 pins 6/7/9, LED sense + output cap at J2 pins 2/4,
# LDO (U1) in the top-left corner, backlight boost (U2, L1, D1). Below: I2C expander/DAC, touch support, BL enable.
YL = 12.4                      # LCD FPC (J2) centre
PLACE = {
    # --- connectors
    "J2": (3.8, YL, 270),            # TFT FPC (TE 2-1734839-0, top contact), front flush with left edge, pin 1 at top
    "J3": (7.15, YL + 14.27, 270),   # touch FPC (Megastar CTSX8P, top contact), front 4.5 mm in from the left edge
    "J1": (W - 6.55, YL - 0.70, 90), # NANO DSI FPC (TE 1-84953-5), actuator flush with right edge, pin 1 at bottom
    # --- top row: LDO (U1) in the corner, then its caps, boost input cap, boost IC, inductor
    "U1": (2.9, 2.2, 0), "C3": (5.55, 2.0, 90), "C2": (6.6, 2.0, 90),
    "C8": (7.95, 2.4, 90), "U2": (10.85, 2.4, 180), "L1": (16.35, 3.4, 180),
    # boost compensation / feedback under U2, LED sense (J2 pin 2) + LEDA output cap (pin 4), diode under L1
    "C9": (9.7, 5.0, 0), "R7": (11.8, 4.95, 0), "R8": (11.8, 6.0, 0),
    "R3": (8.0, 6.6, 0), "C10": (8.3, 8.45, 180), "D1": (12.6, 7.7, 0),
    # VCI / IOVCC decoupling + reset R/C right of J2 pins 6/7/9, VCI bulk cap
    "C5": (6.85, 10.6, 90), "C7": (7.9, 10.6, 90), "C6": (8.95, 10.6, 90), "C1": (10.0, 10.6, 90), "R2": (11.05, 10.6, 90),
    "C4": (15.75, 10.5, 90),
    # --- below the DSI band: I2C expander + DAC (I2C from J1 pins 4/5), touch support next to J3, BL enable
    "U3": (13.9, 20.7, 270), "C14": (17.7, 24.4, 90),
    "U4": (19.9, 19.0, 0), "C15": (19.9, 21.4, 0),
    "C11": (12.0, 25.2, 0), "R6": (12.0, 26.3, 0), "R5": (12.0, 27.35, 0), "C13": (12.0, 28.4, 0), "C12": (12.7, 30.3, 0),
    "Q1": (15.0, 26.45, 0), "R1": (15.0, 28.85, 0), "R4": (17.6, 28.85, 0), "TP1": (19.6, 26.3, 0),
}

# ---------------------------------------------------------------- libraries
def lib_table(path):
    out = {}
    if os.path.exists(path):
        for n, u in re.findall(r'\(lib \(name "([^"]+)"\)\s*\(type "[^"]+"\)\s*\(uri "([^"]+)"\)', open(path, encoding="utf8").read()):
            out[n] = re.sub(r"\$\{(\w+)\}", lambda m: ENV.get(m.group(1), m.group(0)), u)
    return out

LIBS = {}
LIBS.update(lib_table(os.path.join(KICAD, r"share\kicad\template\fp-lib-table")))
LIBS.update(lib_table(os.path.join(os.environ["APPDATA"], r"kicad\10.0\fp-lib-table")))
LIBS.update(lib_table(os.path.join(PRJ, "fp-lib-table")))

# ---------------------------------------------------------------- netlist
net_path = os.path.join(os.environ.get("TEMP", PRJ), NAME + "_pcbgen.net")
subprocess.run([CLI, "sch", "export", "netlist", "-o", net_path, os.path.join(PRJ, NAME + ".kicad_sch")],
               check=True, capture_output=True)
NL = open(net_path, encoding="utf8").read()
comps = {}
for blk in NL[NL.index("(components"):NL.index("(libparts")].split("\n\t\t(comp\n")[1:]:
    ref = re.search(r'\(ref "([^"]+)"\)', blk).group(1)
    comps[ref] = dict(
        value=re.search(r'\(value "([^"]*)"\)', blk).group(1),
        footprint=re.search(r'\(footprint "([^"]*)"\)', blk).group(1),
        uuid=re.search(r'\(tstamps "([^"]+)"\)', blk).group(1),
        fields=dict(re.findall(r'\(field\s*\(name "([^"]+)"\)(?: "([^"]*)")?\s*\)', blk)),
        dnp='(property\n\t\t\t\t(name "dnp")' in blk,
        exclude_bom='(name "exclude_from_bom")' in blk)
nets = {}
for blk in NL[NL.index("(nets"):].split("\n\t\t(net\n")[1:]:
    name = re.search(r'\(name "([^"]*)"\)', blk).group(1)
    for ref, pin in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        nets[(ref, pin)] = name

missing = sorted(set(comps) - set(PLACE))
assert not missing, "no placement for %s" % missing

# ---------------------------------------------------------------- design rules (JLCPCB 4-layer capabilities) -> .kicad_pro
# Only board.design_settings.rules is touched; everything else in the project file is kept as is.
import json
RULES = {"min_clearance": 0.1, "min_track_width": 0.1, "min_copper_edge_clearance": 0.3,
         "min_via_diameter": 0.3, "min_through_hole_diameter": 0.15, "min_via_annular_width": 0.075,
         "min_hole_to_hole": 0.2, "min_hole_clearance": 0.2, "min_silk_clearance": 0.0,
         "min_text_height": 0.8, "min_text_thickness": 0.15}
pro_path = os.path.join(PRJ, NAME + ".kicad_pro")
pro = json.load(open(pro_path, encoding="utf8"))
rules = pro.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
if any(rules.get(k) != v for k, v in RULES.items()):
    rules.update(RULES)
    open(pro_path, "w", encoding="utf8", newline="\n").write(json.dumps(pro, indent=2) + "\n")

# ---------------------------------------------------------------- board
board = pcbnew.BOARD()
board.SetCopperLayerCount(4)
ds = board.GetDesignSettings()
ds.SetBoardThickness(pcbnew.FromMM(1.6))
mm = pcbnew.FromMM
def P(x, y): return pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))

netinfo = {}
for name in sorted(set(nets.values())):
    ni = pcbnew.NETINFO_ITEM(board, name)
    board.Add(ni)
    netinfo[name] = ni

for ref in sorted(comps, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
    c = comps[ref]
    lib, fpname = c["footprint"].split(":")
    fp = pcbnew.FootprintLoad(LIBS[lib], fpname)
    assert fp, c["footprint"]
    fp.SetFPID(pcbnew.LIB_ID(lib, fpname))
    fp.SetReference(ref)
    fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH("/" + c["uuid"]))
    fp.SetSheetname("/")
    fp.SetSheetfile(NAME + ".kicad_sch")
    for k, v in c["fields"].items():
        if k in ("Footprint", "Reference", "Value"):
            continue
        fp.SetField(k, v.replace("\\\\", "\\").replace("\\\"", "\""))  # undo netlist string escaping
        f = fp.GetField(k)
        if f:
            f.SetVisible(False)
            f.SetLayer(pcbnew.F_Fab)
    if c["dnp"]:
        fp.SetDNP(True)
    # silkscreen stays clean on this dense board: reference designators live on F.Fab (assembly drawing)
    r = fp.Reference()
    r.SetLayer(pcbnew.F_Fab)
    r.SetTextSize(pcbnew.VECTOR2I(mm(0.5), mm(0.5)))
    r.SetTextThickness(mm(0.08))
    r.SetPosition(fp.GetPosition())
    fp.Value().SetVisible(False)
    board.Add(fp)
    x, y, rot = PLACE[ref]
    fp.SetPosition(P(x, y))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        n = nets.get((ref, pad.GetNumber()))
        if n in netinfo:
            pad.SetNet(netinfo[n])

# ---------------------------------------------------------------- outline (1 mm corner radius) + planes
R = 1.0
def seg(a, b):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05)); board.Add(s)
def arc(c, start, mid, end):
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
    s.SetArcGeometry(P(*start), P(*mid), P(*end)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.05)); board.Add(s)
k = R * (1 - 0.70710678)
seg((R, 0), (W - R, 0)); seg((W, R), (W, H - R)); seg((W - R, H), (R, H)); seg((0, H - R), (0, R))
arc(None, (W - R, 0), (W - k, k), (W, R)); arc(None, (W, H - R), (W - k, H - k), (W - R, H))
arc(None, (R, H), (k, H - k), (0, H - R)); arc(None, (0, R), (k, k), (R, 0))

def plane(layer, netname, prio=0):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(netinfo[netname])
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    ol = z.Outline()
    ol.NewOutline()
    for x, y in ((0.3, 0.3), (W - 0.3, 0.3), (W - 0.3, H - 0.3), (0.3, H - 0.3)):
        ol.Append(mm(OX + x), mm(OY + y))
    board.Add(z)
plane(pcbnew.In1_Cu, "GND")      # solid reference under the DSI pairs (F.Cu)
plane(pcbnew.In2_Cu, "+3V3")
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

out = os.path.join(PRJ, NAME + ".kicad_pcb")
pcbnew.SaveBoard(out, board, True)   # True: leave the .kicad_pro untouched
print("board written:", out, "%d footprints, %d nets, %.1f x %.1f mm" % (len(comps), len(netinfo), W, H))
