"""Build the JLCPCB order package into Project_Outputs/.

Usage (from the project folder):  python tools/make_fab.py .

Runs the jobset (schematic PDF + BOM), then exports with kicad-cli:
  Gerber_and_NC_Drill/<name>_Gerber.zip    Gerbers + Excellon drill (upload to JLCPCB)
  Pick_and_Place/<name>-all-pos.csv        KiCad placement file (top side)
  Pick_and_Place/<name>_CPL_JLCPCB.csv     JLCPCB CPL (Designator, Mid X, Mid Y, Layer, Rotation)
  BOM/<name>_BOM_JLCPCB.csv                JLCPCB BOM (Comment, Designator, Footprint, LCSC Part #)

Gerber and drill settings follow JLCPCB's KiCad export guide: Protel extensions,
silkscreen clipped by solder mask, no X2 attributes, Excellon in mm with decimal
format, PTH and NPTH in separate files, oval holes in alternate drill mode.

The board must be saved with current zone fills (kicad-cli plots the stored fills).
"""
import csv
import os
import shutil
import subprocess
import sys
import zipfile

KICAD_BIN = r"C:\Program Files\KiCad\10.0\bin"
CLI = os.path.join(KICAD_BIN, "kicad-cli.exe")
PROJECT = "lcd-adapter-1"
NAME = PROJECT + "-A1"
# No bottom silkscreen or bottom paste: all parts are on top. F.Paste stays,
# because JLCPCB cuts its assembly stencil from it.
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.SilkS,F.Mask,B.Mask,Edge.Cuts"

# JLCPCB's part models are not always oriented like KiCad's footprints. If the
# JLCPCB assembly preview shows a part turned, add its correction here (degrees,
# counter-clockwise, added to the KiCad rotation) and re-run.
ROT_OFFSET = {}


def run(*args):
    print(">", " ".join(args[1:]))
    subprocess.run(args, check=True)


def main(root):
    os.chdir(root)
    env_libs = os.environ.setdefault("RUPIDEX_LIBS", r"C:\Rupidex\KiCad\kicad-libs")
    print("RUPIDEX_LIBS =", env_libs)
    out = "Project_Outputs"
    pcb = PROJECT + ".kicad_pcb"

    # Schematic PDF and BOM
    run(CLI, "jobset", "run", "--file", PROJECT + ".kicad_jobset", PROJECT + ".kicad_pro")

    # Gerbers and drill files, zipped
    gdir = os.path.join(out, "Gerber_and_NC_Drill")
    tmp = os.path.join(gdir, "_files")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    run(CLI, "pcb", "export", "gerbers", "-o", tmp + os.sep, "--layers", LAYERS,
        "--subtract-soldermask", "--no-x2", pcb)
    run(CLI, "pcb", "export", "drill", "-o", tmp + os.sep, "--format", "excellon",
        "--drill-origin", "absolute", "--excellon-units", "mm",
        "--excellon-zeros-format", "decimal", "--excellon-oval-format", "alternate",
        "--excellon-separate-th", pcb)
    zpath = os.path.join(gdir, NAME + "_Gerber.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(tmp)):
            z.write(os.path.join(tmp, f), f)
    print("wrote", zpath, sorted(os.listdir(tmp)))
    shutil.rmtree(tmp)

    # Placement: KiCad file, then the JLCPCB CPL
    pdir = os.path.join(out, "Pick_and_Place")
    os.makedirs(pdir, exist_ok=True)
    pos = os.path.join(pdir, NAME + "-all-pos.csv")
    run(CLI, "pcb", "export", "pos", "-o", pos, "--format", "csv", "--units", "mm",
        "--side", "both", "--exclude-dnp", pcb)
    cpl = os.path.join(pdir, NAME + "_CPL_JLCPCB.csv")
    with open(pos, newline="") as fi, open(cpl, "w", newline="") as fo:
        w = csv.writer(fo)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in csv.DictReader(fi):
            rot = (float(r["Rot"]) + ROT_OFFSET.get(r["Ref"], 0)) % 360
            w.writerow([r["Ref"], "%.4fmm" % float(r["PosX"]), "%.4fmm" % float(r["PosY"]),
                        "Top" if r["Side"] == "top" else "Bottom", "%g" % rot])
    print("wrote", cpl)

    # JLCPCB BOM from the jobset BOM (already excludes parts marked not in BOM)
    bom = os.path.join(out, "BOM", NAME + "_BOM.csv")
    jbom = os.path.join(out, "BOM", NAME + "_BOM_JLCPCB.csv")
    with open(bom, newline="", encoding="utf-8") as fi, open(jbom, "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for r in csv.DictReader(fi):
            if r["DNP"].strip():
                continue
            lcsc = r["Supplier Part Number 1"].strip()
            if not lcsc.startswith("C"):
                sys.exit("no LCSC number for " + r["Reference"])
            w.writerow([r["Value"], r["Reference"], r["Footprint"].split(":")[-1], lcsc])
    print("wrote", jbom)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
