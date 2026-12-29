# Keyboard-edge mount for the CYD Media Remote: the board on the stand's plate (cyd_plate.py), held behind the right-hand
# end of the keyboard (behind PrtScn / ScrLk / Pause, the board centred on ScrLk, USB-C on the left), screen leaning back
# 15 deg like the desk stand. Two printed parts, bolted together:
#   leg   - a foot on the desk (4 rubber pads), a leg up behind the keyboard's back edge, a top jaw that hooks over the
#           edge, a shelf on top for the plate, and two snap-in cable channels on top of the foot, behind the plate.
#   plate - the stand's plate on a 4 mm flange, bolted to the shelf with 2 x M3 x 12 (heads under the shelf, nuts in
#           pockets in the flange's top).
#
# Run (FreeCAD 1.x; APP = the FreeCAD AppImage):
#   ~/.claude/scripts/heavy-run.sh xvfb-run -a $APP $PWD/cad/kbmount_fc.py     (GUI, no window: the assembly's colours)
#   ~/.claude/scripts/heavy-run.sh $APP freecadcmd $PWD/cad/kbmount_fc.py      (headless: everything but colours)
# Writes kbmount-leg.stl, kbmount-plate.stl (each in its print orientation), kbmount-{leg,plate}.step/.FCStd (the
# finished solid, for editing by hand: as printed, plus "-inplace" in the model frame), kbmount-assembly.FCStd and
# kbmount-report.txt to ~/Documents/cyd-media-remote (STAND_OUT); exits non-zero if a check fails.
# The assembly is the build guide for fc-viewer / fc-gallery (fc-viewer#24): its tree is the sub-assemblies, every part
# to buy or print has a BOM string (the viewer's parts list; also kbmount-parts.txt), the fasteners are the Fasteners
# workbench's ISO 7380-1 / ISO 4032 parts, and ExplodeDirection vectors make the explode slider take it apart in order
# (annotate_build, check_explode). Needs Print Preflight 0.8.0 or newer (PRINT_PREFLIGHT,
# default ~/Code/fc-print-preflight), and vt350's cast pass and print profile (VT350_REPO, default ~/Code/vt350);
# the assembly uses LCDwiki's board STEP at
# $STAND_OUT/vendor/ES3C28P_3D.step.
#
# The leg is built as an editable history (kbmount-leg.FCStd: the Params sheet, 10 sketches, pads and pockets) and the
# print points, teardrops and chamfers are baked onto its result. Edit that file by hand (a cell, a sketch), then
#   KBMOUNT_LEG_FROM=~/Documents/cyd-media-remote/kbmount-leg.FCStd <one of the run lines above>
# checks, bakes and slices the edited leg; the script's numbers follow the file's sheet. The plate is still built from
# cyd_plate.py as a plain solid.
#
# Design agreed with the owner 2026-12-04 (after round 2 of the fit gauge, kbclip_gauge_fc.py, was still loose):
#   - the foot stands on the desk and carries the mount; the jaw only locates it on the edge (no friction grip, no
#     bottom jaw);
#   - the foot reaches back (the plate leans back, its weight is behind the leg);
#   - the plate bolts to the leg (2 parts: the leg can be reprinted alone);
#   - the cables (keyboard USB and the remote's USB-C, 3.34-3.5 mm, owner) run left-right along the keyboard's back
#     edge, in two channels on top of the foot near its back, mouths up (2026-12-05, after the test print: the leg's
#     inside face, under the keyboard, could not take them);
#   - 4 rubber pads under the foot, 7.7 mm dia x 1.7 mm (owner), in 8.5 mm recesses (owner's figure).
# Keyboard (Microsoft Natural Ergonomic 4000 v1), owner's measurements 2026-12-04: top of the back edge 32.42 mm above the
# desk, 15.63 thick there (so the underside is 16.79 up, with a gap under it); the Calculator button starts ~15 mm in
# from the back edge, so the jaw reaches 12.
#
# Model frame: X across the keyboard (+X to the right, seen from the user), Y away from the user (the keyboard's back
# edge at Y = 0, the keyboard at Y < 0), Z up, the desk at Z = 0. X = 0 is the plate's centre.
# Print: the leg lies on its side (its X = -LEG_W/2 face on the bed: the profile is in the layers, so the jaw and the
# channels flex along them, and the channels print as upright round holes); the plate stands on its flange, like the
# stand.
import math
import os
import sys
import traceback

import FreeCAD as App
import Part
import Mesh

HERE = os.path.dirname(os.path.abspath(__file__))
VT350 = os.environ.get("VT350_REPO", os.path.expanduser("~/Code/vt350"))
sys.path.insert(0, HERE)
sys.path.insert(0, os.environ.get("PRINT_PREFLIGHT", os.path.expanduser("~/Code/fc-print-preflight")))
sys.path.insert(0, os.path.join(VT350, "cad/passes"))
os.environ["LITE86_AS_LIB"] = "1"

import cyd_plate as CP  # noqa: E402

V = App.Vector
UP = V(0, 0, 1)
OUT = os.environ.get("STAND_OUT", os.path.expanduser("~/Documents/cyd-media-remote"))
os.makedirs(OUT, exist_ok=True)

# ---- parameters (mm) ----------------------------------------------------------------------
KB_TOP = 32.42          # desk to the keyboard's top at the back edge (owner)
KB_T = 15.63            # keyboard thickness at the back edge (owner, callipers)
KB_UNDER = KB_TOP - KB_T   # 16.79: desk to the keyboard's underside
PAD_D, PAD_H = 7.7, 1.7    # rubber pads (owner)
PAD_RECESS_D = 8.5         # owner: "just a bit larger"
PAD_RECESS = 1.0           # recess depth: the pad stands PAD_H - PAD_RECESS proud of the foot
PAD_INSET = 1.5            # recess edge in from the foot's edge
FOOT_Z = PAD_H - PAD_RECESS   # 0.7: the foot's underside above the desk
FOOT_T = 3.0
FOOT_BACK = 45.0        # foot's back end, behind the keyboard's back edge
LEG_W = 50.0            # the leg part's width across the keyboard (X), centred under the plate
LEG_T = 5.0             # the leg's wall, behind the keyboard's back edge
JAW_CLEAR = 0.3         # jaw underside above the keyboard top: the desk sets the height, the jaw only locates
LEG_CLEAR = 0.3         # the leg's inside face behind the keyboard's back edge, as on the gauges (whose R0.8 inside
                        # corner seated on the real edge; the stand-in keyboard below is a square-cornered block)
JAW_T = 2.2
JAW_REACH = 12.0        # forward over the keyboard (Calculator button at ~15)
SHELF_Z = KB_TOP + JAW_CLEAR + JAW_T   # 34.92: the shelf's top, where the plate's flange sits
HEAD_H = 8.0            # the shelf block behind the edge: the joint screws pass up through it
HEAD_BACK = 16.0        # the shelf block's back face
CABLE_D = 3.5           # 3.34-3.5 (owner, callipers)
# Cable channels (owner 2026-12-05, after the test print: the cables could not route along the leg's inside face):
# on top of the foot near its back end, side by side front to back, running left-right, mouths up, the back one's ring
# flush with the foot's back. Bore and mouth +0.1 on round 1 (3.7 / 2.9 pinched: "I am forcing the cables into them").
CH_BORE = 3.8           # channel bore, clear of the cable
CH_MOUTH = 3.0          # mouth: the cable (3.34 min) still snaps past it
CH_WALL = 1.4
CH_R = CH_BORE / 2 + CH_WALL
CH_Z = FOOT_Z + FOOT_T + CH_BORE / 2                # bores sit on the foot's top
CH_Y2 = FOOT_BACK - CH_R                            # back channel: its ring flush with the foot's back
CH_Y1 = CH_Y2 - (CH_BORE + CH_WALL)                 # front channel: one wall between the bores
FOOT_FRONT = -5.7       # the foot runs this far forward under the keyboard (the front pads sit there)
# the joint
FLANGE_T = 4.0
FLANGE_FRONT = 7.0      # flange in front of the plate's foot: carries the standoff chins
FLANGE_BACK = HEAD_BACK # flange behind the plate's foot, flush with the shelf block's back
GUSSET_T = 3.5
GUSSET_UP = 0.0         # no gussets: on a 16 mm flange they come out short and steep, and the cast could not round
                        # their edge chain (2026-12-04); the plate is blended into the flange front and back instead
JOINT_X = 15.0          # 2 x M3, at X = +-15
JOINT_Y = 10.5          # behind the plate's back (3.9 at the flange) by more than a nut's corner (3.3)
JOINT_L = 12.0          # M3 x 12 button head, up from under the shelf block through it and the flange into a nut
ACCESS_D = 6.0          # holes in the foot under the joint screws: a straight hex key from below

PLATE_W = CP.PLATE_W
TILT = CP.TILT
t = math.radians(TILT)

failures = []
REPORT = os.path.join(OUT, "kbmount-report.txt")
open(REPORT, "w").close()


def say(msg):
    print(msg)
    with open(REPORT, "a") as f:
        f.write(msg + "\n")


def check(ok, msg):
    say(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def _feature(doc, name, shape, label):
    """A Part::Feature holding shape (replaced if it exists)."""
    o = doc.getObject(name) or doc.addObject("Part::Feature", name)
    o.Shape = shape
    o.Label = label
    return o


def rigid(sh, pl):
    s = sh.copy()
    s.transformShape(pl.toMatrix(), True, False)
    return s


def inside(sh, p):
    return sh.isInside(p, 1e-3, True)


# leg: model frame -> print frame (+X up; its X = -LEG_W/2 face on the bed)
LEG_PRINT = App.Placement(V(0, 0, LEG_W / 2), App.Rotation(V(1, 0, 0), V(0, 0, 1)))
# plate part: its own frame (flange on the bed, X 0..PLATE_W, the plate's front-bottom edge at Y = 0) -> model frame
PLATE_PLACE = App.Placement(V(-PLATE_W / 2, 0, SHELF_Z), App.Rotation())


def lean(shape):
    """Upright plate frame -> the plate part's frame: lean back TILT about the front-bottom edge, onto the flange."""
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(1, 0, 0), -TILT)
    s.translate(V(0, 0, FLANGE_T))
    return s


def lean_v(v):
    return App.Rotation(V(1, 0, 0), -TILT).multVec(v)


# ================= Fasteners workbench parts ===================================================================
FASTENERS_MOD = os.environ.get("FASTENERS_MOD", os.path.expanduser("~/.local/share/FreeCAD/v26-3/Mod/fasteners"))


def make_fastener(doc, kind, dia, length=None):
    """A Fasteners workbench part (FSScrewObject) in doc: unthreaded, its length from the table or Custom."""
    if FASTENERS_MOD not in sys.path:
        sys.path.insert(0, FASTENERS_MOD)
    import FastenersCmd
    o = doc.addObject("Part::FeaturePython", "Fastener")
    FastenersCmd.FSScrewObject(o, kind, None)
    o.Diameter = dia
    if length is not None:
        opts = o.getEnumerationsOfProperty("Length")
        if f"{length:g}" in opts:
            o.Length = f"{length:g}"
        else:
            o.Length = "Custom"
            o.LengthCustom = length
    if "Thread" in o.PropertiesList:
        o.Thread = False
    if App.GuiUp:
        FastenersCmd.FSViewProviderTree(o.ViewObject)
    doc.recompute()
    return o


def built_length(o):
    if "Length" not in o.PropertiesList:
        return None
    if o.Length == "Custom":
        return float(o.LengthCustom)
    return float(str(o.Length).replace("mm", "").strip())


def corner_phase(shape):
    """The angle (deg, mod 60) of a hex nut's corners about its own Z axis."""
    far = max(shape.Vertexes, key=lambda v: v.Point.x ** 2 + v.Point.y ** 2)
    return math.degrees(math.atan2(far.Point.y, far.Point.x)) % 60


def saved_document_xml(path):
    """The Document.xml of a saved .FCStd, as written (what fc-viewer and FreeCAD will read)."""
    import zipfile
    with zipfile.ZipFile(path) as z:
        return z.read("Document.xml").decode("utf-8")


# ================= the assembly as a build guide ============================================================
def _leaves(g):
    for m in g.Group:
        if m.TypeId == "App::DocumentObjectGroup":
            yield from _leaves(m)
        else:
            yield m


def _centre(o):
    if o.TypeId == "App::DocumentObjectGroup":
        b = App.BoundBox()
        for m in _leaves(o):
            b.add(_world(m).BoundBox)
        return b.Center
    return _world(o).BoundBox.Center


def _world(o):
    sh = o.Shape.copy()
    if o.TypeId == "Part::FeaturePython":          # Fasteners: the placement is on the object, not in its shape
        sh.Placement = o.Placement
    return sh


BOM = {"Leg (printed)": "Leg, printed: kbmount-leg.stl",
       "Plate (printed)": "Plate, printed: kbmount-plate.stl",
       "CYD (LCDwiki ES3C28P STEP)": "CYD: LCDwiki ES3C28P, 2.8 in ESP32-S3 display",
       "Pad": "Rubber pad, adhesive, 7.7 dia x 1.7",
       "screw": "M3x12 button head screw, ISO 7380-1",
       "nut": "M3 hex nut, ISO 4032"}


def _set(o, name, kind, group, doc, value):
    if name not in o.PropertiesList:
        o.addProperty(kind, name, group, doc)
    setattr(o, name, value)


def annotate_build(doc, top, stand_g, made):
    """The build guide fc-viewer reads (its web/lib/explode.js): a BOM string on every part someone has to buy or
    print, and an ExplodeDirection (document frame, mm at the full slider) where the radial explode would be wrong:
    the screws back out along their axes, the board comes off the plate, the plate lifts off the leg, the pads drop.
    A zero vector pins a node (its group, the desk) so only the moves that mean something happen."""
    def bom(o, text):
        _set(o, "BOM", "App::PropertyString", "Parts list", "the parts-list line this part counts under", text)

    def move(o, v):
        _set(o, "ExplodeDirection", "App::PropertyVector", "Explode",
             "fc-viewer: the exploded view moves this along the vector (mm at the full slider)", v)
    for label, text in BOM.items():
        for o in doc.Objects:
            role = getattr(o, "Role", "")
            if o.Label == label or (label == "Pad" and o.Label.startswith("Pad ")) or \
                    (label in ("screw", "nut") and f" {label} " in f" {role} "):
                bom(o, text)
    zero = V(0, 0, 0)
    for g in [top, stand_g] + [o for o in doc.Objects if o.TypeId == "App::DocumentObjectGroup"]:
        move(g, zero)                                   # groups stay put unless told otherwise below
    for o in stand_g.Group:
        move(o, {"Desk": V(0, 0, -25), "Keyboard back edge (stand-in)": V(0, -90, 0)}.get(
            o.Label, V(0, 0, 12) if o.Label.startswith("Cable") else zero))   # the keyboard steps forward, off the leg
    move(made["Leg (printed)"], zero)
    for o in doc.Objects:
        if o.Label.startswith("Pad "):
            move(o, V(0, 0, -10))                       # the pads come off the foot's underside
    plate_g = next(g for g in top.Group if g.Label.startswith("Plate assembly"))
    move(plate_g, V(0, 0, 45))                          # the plate lifts off the leg's shelf
    move(made["Plate (printed)"], zero)
    board_n = None
    for o in doc.Objects:
        role = getattr(o, "Role", "")
        if not role:
            continue
        ax = o.Placement.Rotation.multVec(V(0, 0, -1)) if " screw " in f" {role} " else None   # head -> tip
        if role.startswith("Board screw"):
            board_n = ax
            move(o, ax * -40)                           # out through the board, toward the screen side
        elif role.startswith("Joint screw"):
            move(o, V(0, 0, -25))                       # down out of the shelf, through the foot's access hole
    for o in doc.Objects:
        role = getattr(o, "Role", "")
        if role.startswith("Board nut"):
            move(o, board_n * 9)    # out of its pocket at the plate's back; the lower two clip the flange 11.5-13 out
        elif role.startswith("Joint nut"):
            move(o, V(0, 0, 60))                        # up out of the flange's pocket, above the lifted plate
    if "CYD (LCDwiki ES3C28P STEP)" in made:
        move(made["CYD (LCDwiki ES3C28P STEP)"], board_n * -20)   # the board off its standoffs
        CP.vendor_licence(made["CYD (LCDwiki ES3C28P STEP)"])     # LCDwiki's model, not ours


def explode_offsets(top, f=1.0):
    """fc-viewer's explode (web/lib/explode.js): each node moves along its ExplodeDirection x f, or else by (its
    centre - its parent's) x 1.6 f, on top of its parent's move. Returns {leaf: world offset} (orientation: identity)."""
    out = {}

    def walk(n, parent_c, acc):
        c = _centre(n)
        d = getattr(n, "ExplodeDirection", None)
        acc = acc + (d * f if d is not None else (c - parent_c) * (1.6 * f))
        if n.TypeId == "App::DocumentObjectGroup":
            for m in n.Group:
                walk(m, c, acc)
        else:
            out[n] = acc
    c0 = _centre(top)
    walk(top, c0, V(0, 0, 0))
    return out


def check_explode(doc, top):
    off = explode_offsets(top)
    leg = next(o for o in off if o.Label == "Leg (printed)")
    plate = next(o for o in off if o.Label == "Plate (printed)")
    for o in off:
        role = getattr(o, "Role", "")
        if " screw " not in f" {role} ":
            continue
        ax = o.Placement.Rotation.multVec(V(0, 0, -1))                # head -> tip
        rel = off[o] - off[leg if role.startswith("Joint") else plate]  # against the part it screws into
        back = -rel.dot(ax)
        side = (rel + ax * back).Length
        check(back > 12 and side < 0.01, f"explode: {role} backs out {back:.1f} along its own axis ({side:.2f} sideways)")
    check((off[plate] - off[leg]).z > 30, f"explode: the plate lifts {(off[plate] - off[leg]).z:.1f} off the leg")
    exploded = {o: _world(o).translated(off[o]) for o in off if getattr(o, "BOM", "")}
    ps = list(exploded)
    clash = [(a.Label2 or a.Label, b.Label2 or b.Label) for i, a in enumerate(ps) for b in ps[i + 1:]
             if exploded[a].BoundBox.intersect(exploded[b].BoundBox) and exploded[a].common(exploded[b]).Volume > 0.01]
    check(not clash, f"explode: at the full slider no two parts overlap ({clash})")


def parts_list(top):
    """The parts list fc-viewer shows: every BOM entry under top, counted."""
    from collections import Counter
    n = Counter(o.BOM for o in _leaves(top) if getattr(o, "BOM", ""))
    return [f"{v} x {k}" for k, v in sorted(n.items())]


# ================= the leg ====================================================================
def zcyl(r, x, y, z0, z1):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), UP)


FOOT_TOP = FOOT_Z + FOOT_T
HEAD_Z = SHELF_Z - HEAD_H
JAW_Z = SHELF_Z - JAW_T
PADS = [(sx * (LEG_W / 2 - PAD_INSET - PAD_RECESS_D / 2), y) for sx in (-1, 1)
        for y in (FOOT_FRONT + PAD_INSET + PAD_RECESS_D / 2, FOOT_BACK - PAD_INSET - PAD_RECESS_D / 2)]
JOINTS = [(-JOINT_X, JOINT_Y), (JOINT_X, JOINT_Y)]


def derive():
    """Recompute everything derived from the leg's parameters (after reading an edited file's sheet)."""
    g = globals()
    g["KB_UNDER"] = KB_TOP - KB_T
    g["FOOT_Z"] = PAD_H - PAD_RECESS
    g["SHELF_Z"] = KB_TOP + JAW_CLEAR + JAW_T
    g["CH_R"] = CH_BORE / 2 + CH_WALL
    g["CH_Z"] = FOOT_Z + FOOT_T + CH_BORE / 2
    g["CH_Y2"] = FOOT_BACK - CH_R
    g["CH_Y1"] = CH_Y2 - (CH_BORE + CH_WALL)
    g["FLANGE_BACK"] = HEAD_BACK
    g["LEG_PRINT"] = App.Placement(V(0, 0, LEG_W / 2), App.Rotation(V(1, 0, 0), V(0, 0, 1)))
    g["PLATE_PLACE"] = App.Placement(V(-PLATE_W / 2, 0, SHELF_Z), App.Rotation())
    g["FOOT_TOP"] = FOOT_Z + FOOT_T
    g["HEAD_Z"] = SHELF_Z - HEAD_H
    g["JAW_Z"] = SHELF_Z - JAW_T
    g["PADS"] = [(sx * (LEG_W / 2 - PAD_INSET - PAD_RECESS_D / 2), y) for sx in (-1, 1)
                 for y in (FOOT_FRONT + PAD_INSET + PAD_RECESS_D / 2, FOOT_BACK - PAD_INSET - PAD_RECESS_D / 2)]
    g["JOINTS"] = [(-JOINT_X, JOINT_Y), (JOINT_X, JOINT_Y)]


# The leg as an editable history (paramdoc.py): the sheet "Params" holds the numbers below, each outline and hole is a
# fully constrained sketch whose dimensions are expressions on it, and PartDesign pads and pockets build the body. Open
# kbmount-leg.FCStd and change a cell or a sketch, and the body rebuilds; KBMOUNT_LEG_FROM=<that file> makes this script
# check, bake and slice the edited body instead of building a new one. Print preparation (the points on the flat holes,
# the teardrops, the print chamfers) is not in the history: it is baked onto the body's result below.
LEG_PARAMS = {
    "KB_TOP": (KB_TOP, "desk to the keyboard's top at its back edge (owner)"),
    "PAD_H": (PAD_H, "rubber pad height (owner)"),
    "PAD_RECESS_D": (PAD_RECESS_D, "pad recess diameter (owner: just over the 7.7 pad)"),
    "PAD_RECESS": (PAD_RECESS, "pad recess depth"),
    "PAD_INSET": (PAD_INSET, "pad recess edge in from the foot's edge"),
    "FOOT_T": (FOOT_T, "foot thickness"),
    "FOOT_BACK": (FOOT_BACK, "foot's back end, behind the keyboard's back edge"),
    "FOOT_FRONT": (FOOT_FRONT, "foot's front end, under the keyboard (negative: forward)"),
    "LEG_W": (LEG_W, "width across the keyboard"),
    "LEG_T": (LEG_T, "leg wall behind the keyboard's back edge"),
    "JAW_CLEAR": (JAW_CLEAR, "jaw underside above the keyboard's top"),
    "JAW_T": (JAW_T, "jaw thickness"),
    "JAW_REACH": (JAW_REACH, "jaw reach over the keyboard (Calculator key at ~15)"),
    "HEAD_H": (HEAD_H, "shelf block height (the joint screws pass up through it)"),
    "HEAD_BACK": (HEAD_BACK, "shelf block's back face"),
    "CH_BORE": (CH_BORE, "cable channel bore (cables 3.34-3.5; 3.7 pinched)"),
    "CH_MOUTH": (CH_MOUTH, "cable channel mouth, up (the cable snaps past it; 2.9 was too tight)"),
    "CH_WALL": (CH_WALL, "cable channel wall"),
    "JOINT_X": (JOINT_X, "joint screws at +-this across"),
    "JOINT_Y": (JOINT_Y, "joint screws this far behind the keyboard's back edge"),
    "SCREW_D": (CP.SCREW_D, "M3 clearance"),
    "ACCESS_D": (ACCESS_D, "hex-key holes in the foot under the joint screws"),
}


def leg_body(doc):
    """The leg's sheet, sketches and features in doc (model frame); -> the Body."""
    from print_preflight.chain import paramdoc as pd
    P = pd.params(doc, LEG_PARAMS)
    foot_z = P.PAD_H - P.PAD_RECESS
    foot_top = foot_z + P.FOOT_T
    shelf = P.KB_TOP + P.JAW_CLEAR + P.JAW_T
    head_z = shelf - P.HEAD_H
    jaw_z = shelf - P.JAW_T
    ch_r = P.CH_BORE / 2 + P.CH_WALL
    ch_z = foot_top + P.CH_BORE / 2
    ch_y2 = P.FOOT_BACK - ch_r
    ch_y1 = ch_y2 - (P.CH_BORE + P.CH_WALL)
    foot_front = P.FOOT_FRONT
    yz = pd.frame(V(0, 0, 0), V(0, 1, 0), V(0, 0, 1))     # sketch x = Y (back), y = Z (up); padded both ways in X
    body = doc.addObject("PartDesign::Body", "Leg")
    # the foot's back end: 1.45 rounds, not 1.5, leave it a 0.1 straight (paramdoc refuses an edge that is all rounds)
    profile = pd.outline(body, "Profile", yz, [
        ((foot_front, foot_z), 1.0), ((P.FOOT_BACK, foot_z), 1.45), ((P.FOOT_BACK, foot_top), 1.45),
        ((P.LEG_T, foot_top), 3.0), ((P.LEG_T, head_z), 2.0), ((P.HEAD_BACK, head_z), 1.5), ((P.HEAD_BACK, shelf), 1.0),
        ((-P.JAW_REACH, shelf), JAW_T / 2 - 0.05), ((-P.JAW_REACH, jaw_z), JAW_T / 2 - 0.05), ((0.0, jaw_z), 0.8),
        ((0.0, foot_top), 2.0), ((foot_front, foot_top), 1.0)])
    pd.pad(body, profile, P.LEG_W, symmetric=True, name="Leg_profile")
    # cable channels on the foot's top near its back: two rings (each its own sketch: they overlap), their bores, and
    # a mouth from each bore straight up
    for k, y in ((1, ch_y1), (2, ch_y2)):
        pd.pad(body, pd.circles(body, f"Ring{k}", yz, [(y, ch_z)], ch_r), P.LEG_W, symmetric=True, name=f"Ring{k}")
    pd.pocket(body, pd.circles(body, "Bores", yz, [(ch_y1, ch_z), (ch_y2, ch_z)], P.CH_BORE / 2), name="Channel_bores")
    for k, y in ((1, ch_y1), (2, ch_y2)):
        mouth = pd.outline(body, f"Mouth{k}", yz, [
            ((y - P.CH_MOUTH / 2, ch_z), None), ((y + P.CH_MOUTH / 2, ch_z), None),
            ((y + P.CH_MOUTH / 2, ch_z + ch_r + 1), None), ((y - P.CH_MOUTH / 2, ch_z + ch_r + 1), None)])
        pd.pocket(body, mouth, name=f"Channel_mouth{k}")
    # from the desk plane up: pad recesses, the hex-key holes, the joint screws' bores
    xy = pd.frame(V(0, 0, 0), V(1, 0, 0), V(0, 1, 0))
    px = P.LEG_W / 2 - P.PAD_INSET - P.PAD_RECESS_D / 2
    py = [foot_front + P.PAD_INSET + P.PAD_RECESS_D / 2, P.FOOT_BACK - P.PAD_INSET - P.PAD_RECESS_D / 2]
    pads = pd.circles(body, "Pad_recesses", xy, [(sx * px, y) for sx in (-1, 1) for y in py], P.PAD_RECESS_D / 2)
    pd.pocket(body, pads, depth=P.PAD_H, reversed=True, name="Pad_recesses")
    joints = [(-P.JOINT_X, P.JOINT_Y), (P.JOINT_X, P.JOINT_Y)]
    pd.pocket(body, pd.circles(body, "Key_holes", xy, joints, P.ACCESS_D / 2), depth=foot_top + 1, reversed=True,
              name="Key_holes")
    pd.pocket(body, pd.circles(body, "Joint_bores", xy, joints, P.SCREW_D / 2), depth=shelf + 1, reversed=True,
              name="Joint_bores")
    doc.recompute()
    return body


def check_history(body):
    """The leg's history as built or as edited: every sketch solved and fully constrained, every feature valid."""
    sk = [o for o in body.Group if o.isDerivedFrom("Sketcher::SketchObject")]
    bad = [o.Label for o in sk if not o.FullyConstrained or list(o.ConflictingConstraints) or list(o.RedundantConstraints)]
    check(not bad, f"leg history: every sketch fully constrained, no conflicts ({bad or len(sk)})")
    broken = [o.Label for o in body.Group if "Invalid" in o.State or "Error" in o.State]
    check(not broken, f"leg history: every feature recomputes ({broken or len(body.Group)} objects)")


def leg_print_points(shape):
    """Bake the print's points onto the leg (model frame): the pad recesses, key holes and joint bores lie flat in print
    (+X up), and the profile's shallow teardrop (apex 0.2) left their ceilings flatter than 45 deg, which Orca supported
    (slice 2026-12-04). A steep point instead: flanks ROOF_DEG from horizontal in print, tangent to the circle."""
    def pointed(r, x, y, z0, z1):
        apex = r / math.sin(math.radians(90 - CP.ROOF_DEG)) - r
        return td.point(V(x, y, z0), UP, V(1, 0, 0), r, z1 - z0, apex)
    c = shape
    for x, y in PADS:
        c = c.cut(pointed(PAD_RECESS_D / 2, x, y, -0.01, FOOT_Z + PAD_RECESS))
    for x, y in JOINTS:
        c = c.cut(pointed(CP.SCREW_D / 2, x, y, -0.01, SHELF_Z + 1))
        c = c.cut(pointed(ACCESS_D / 2, x, y, -0.01, FOOT_TOP + 1))
    return c.removeSplitter()


# ================= the plate part (the stand's, on a flange) ===================================
def back_point(s):
    """Point on the plate's back face, s mm up its bottom edge (plate part frame, YZ)."""
    return (CP.PLATE_T * math.cos(t) + s * math.sin(t), FLANGE_T - CP.PLATE_T * math.sin(t) + s * math.cos(t))


def joint_nut_pockets():
    """Hex pockets in the flange's top for the joint nuts (plate part frame), flats across Y."""
    out = []
    r = (CP.NUT_AF + CP.NUT_CLEAR) / math.sqrt(3)
    for x, y in JOINTS:
        px = x + PLATE_W / 2
        pts = [V(px + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)), FLANGE_T - CP.NUT_DEPTH)
               for a in range(0, 360, 60)]
        out.append(Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, CP.NUT_DEPTH + 1)))
    return out


def joint_nut_bodies():
    out = []
    r = CP.NUT_AF / math.sqrt(3)
    for x, y in JOINTS:
        px = x + PLATE_W / 2
        pts = [V(px + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a)), FLANGE_T - CP.NUT_DEPTH)
               for a in range(0, 360, 60)]
        nut = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, CP.NUT_T))
        out.append(nut.cut(Part.makeCylinder(1.5, 10, V(px, y, -1), UP)))
    return out


try:
    from print_preflight.chain import floating, meshcheck, printchamfer as pc, teardrop as td  # noqa: F811 (td: also used by leg_raw)
    import MeshPart
    import lite86_dock_cast as LC

    prof = td.profile(os.path.join(VT350, "cad/data/print-profile.json"))
    chp = pc.profile(os.path.join(VT350, "cad/data/print-profile.json"))

    # ---------------- leg ----------------
    LEG_FROM = os.environ.get("KBMOUNT_LEG_FROM")
    if LEG_FROM:
        ldoc = App.openDocument(LEG_FROM)
        ldoc.recompute()
        body = ldoc.getObject("Leg")
        sheet = ldoc.getObject("Params")
        changed = []
        for k in LEG_PARAMS:
            v = float(sheet.get(k))
            if k == "SCREW_D":
                continue                       # the plate's bores use cyd_plate's; a different leg bore is the leg's own
            if abs(v - globals()[k]) > 1e-9:
                changed.append(f"{k} {globals()[k]:g} -> {v:g}")
                globals()[k] = v
        derive()
        say(f"leg: the history in {LEG_FROM} (edited by hand), recomputed; sheet changes: {changed or 'none'}")
    else:
        ldoc = App.newDocument("kbmount_leg")
        body = leg_body(ldoc)
    check_history(body)
    leg_hist = body.Shape.copy()
    leg_m = leg_print_points(leg_hist)
    check(leg_m.isValid() and len(leg_m.Solids) == 1, f"leg: one valid solid ({leg_m.Volume:.0f} mm3)")

    leg_p = rigid(leg_m, LEG_PRINT)
    bb = leg_p.optimalBoundingBox()
    check(abs(bb.ZMin) < 1e-3 and abs(bb.ZMax - LEG_W) < 1e-3, f"leg: print frame, on its side (z {bb.ZMin:.3f}..{bb.ZMax:.3f})")
    leg_p, rep = td.teardrop(leg_p, UP, **prof)
    pointed = [b for b in rep if b["action"] == "teardrop"]
    say("leg teardrops: " + ", ".join(f"{b['kind']}/{b['action']} r{b['r']:.2f}" for b in rep))
    leg_p, info = pc.chamfer(leg_p, UP, chp["bottom"], chp["top"], chp["step"])
    check(leg_p.isValid() and len(leg_p.Solids) == 1 and leg_p.BoundBox.ZMin > -1e-6,
          f"leg: print chamfers ({info['bottom']} bottom, {info['top']} top, failed {info.get('failed')})")
    left = td.missing(leg_p, UP, **prof)
    check(not left, f"leg: every bore that bridges has its point ({len(left)} without)")
    leg = rigid(leg_p, LEG_PRINT.inverse())          # back to the model frame, for the checks and the assembly

    # the jaw and the shelf, measured on the solid (mid-width)
    def zline(y, x=0.0):
        sec = leg.section(Part.makeLine(V(x, y, -5), V(x, y, 60)))
        return sorted(v.Point.z for v in sec.Vertexes)
    zs = zline(-6.0)
    check(any(abs(z - (KB_TOP + JAW_CLEAR)) < 1e-3 for z in zs) and any(abs(z - SHELF_Z) < 1e-3 for z in zs),
          f"leg: jaw underside {KB_TOP + JAW_CLEAR:.2f} (keyboard top {KB_TOP} + {JAW_CLEAR}), shelf top {SHELF_Z:.2f} above the desk ({[round(z, 2) for z in zs]})")
    zs = zline(30.0, x=0.0)
    check(any(abs(z - FOOT_Z) < 1e-3 for z in zs), f"leg: foot's underside {FOOT_Z:.2f} above the desk, on the pads ({zs})")
    for x, y in PADS:
        zs = zline(y, x)
        check(zs and abs(zs[0] - (FOOT_Z + PAD_RECESS)) < 1e-3,
              f"leg: pad recess at ({x:.1f}, {y:.1f}) {PAD_RECESS} deep: pad {PAD_H} stands {PAD_H - PAD_RECESS:.1f} proud")
    # channels: bore and mouth, measured on the solid
    for y in (CH_Y1, CH_Y2):
        sec = leg.section(Part.makeLine(V(0, y - 5, CH_Z), V(0, y + 5, CH_Z)))
        bore = sorted(v.Point.y for v in sec.Vertexes if abs(v.Point.y - y) < CH_BORE / 2 + 0.01)
        zm = CH_Z + CH_BORE / 2 + CH_WALL / 2
        sec = leg.section(Part.makeLine(V(0, y - 5, zm), V(0, y + 5, zm)))
        mouth = sorted(v.Point.y for v in sec.Vertexes if abs(v.Point.y - y) < CH_BORE / 2)
        bw = bore[-1] - bore[0] if len(bore) >= 2 else None
        mw = mouth[-1] - mouth[0] if len(mouth) == 2 else None
        check(bw and abs(bw - CH_BORE) < 0.01 and mw and abs(mw - CH_MOUTH) < 0.01 and mw < 3.34 - 0.2,
              f"leg: channel at y {y:.2f}: bore {bw:.2f} (cable <= {CABLE_D}), mouth {mw:.2f} up (cable >= 3.34 snaps past)")
        top = leg.section(Part.makeLine(V(0, y, CH_Z), V(0, y, CH_Z + 20)))
        check(not [v for v in top.Vertexes if v.Point.z > CH_Z + CH_BORE / 2 + CH_WALL + 0.01],
              f"leg: channel at y {y:.2f} open from above (nothing over its mouth)")
    check(abs(CH_Y2 + CH_R - FOOT_BACK) < 1e-6, f"leg: back channel's ring flush with the foot's back ({CH_Y2 + CH_R:.2f})")

    # ---------------- plate part ----------------
    flange = Part.makeBox(PLATE_W, FLANGE_FRONT + FLANGE_BACK, FLANGE_T, V(0, -FLANGE_FRONT, 0))
    flange = flange.makeFillet(3.0, [e for e in flange.Edges if e.BoundBox.ZLength > FLANGE_T - 1e-6])
    ya, za = back_point(0)
    yc, zc = back_point(GUSSET_UP)
    tri = [V(0, ya - 0.5, FLANGE_T - 0.01), V(0, FLANGE_BACK - 1.5, FLANGE_T - 0.01), V(0, yc - 0.5, zc)]
    g1 = Part.Face(Part.makePolygon(tri + [tri[0]])).extrude(V(GUSSET_T, 0, 0))
    g2 = g1.copy()
    g2.translate(V(PLATE_W - GUSSET_T, 0, 0))
    raw = flange.fuse([lean(CP.plate())] + ([g1, g2] if GUSSET_UP else []) + CP.chins(lean)).removeSplitter()
    check(raw.isValid() and len(raw.Solids) == 1, f"plate: raw body one valid solid ({len(raw.Solids)} solids)")
    pcb = lean(CP.pcb())
    nuts = [lean(n) for n in CP.nut_pockets()]
    jnuts = joint_nut_pockets()
    shelf = rigid(Part.makeBox(LEG_W, HEAD_BACK + JAW_REACH, 5, V(-LEG_W / 2, -JAW_REACH, SHELF_Z - 5)), PLATE_PLACE.inverse())
    log = []
    try:
        cast, cinfo = LC.cast(raw, UP, [pcb, shelf] + nuts + jnuts, log=log)
    except Exception:
        say(traceback.format_exc())
        cast, cinfo = None, {"failed": ["exception"]}
    for line in log:
        say("cast: " + line)
    if cast is None or not LC.good(cast):
        check(False, "plate: cast treatment gave a good solid")
        cast = raw
    else:
        check(not cinfo.get("failed"), f"plate: cast, no failed edges ({cinfo.get('failed')})")
        check(abs(cast.Volume - raw.Volume) / raw.Volume < 0.05, f"plate: cast volume {cast.Volume:.0f} within 5% of raw {raw.Volume:.0f}")
    for cap in CP.apex_caps():
        cast = cast.cut(lean(cap))
    plate = cast
    for (hx, hz), pocket in zip(CP.holes, nuts):
        centre = lean(Part.Vertex(V(hx, CP.PLATE_T + 1, hz))).Point
        axis = lean_v(V(0, -1, 0))
        L = CP.STANDOFF_H + CP.PLATE_T + 2
        bore = Part.makeCylinder(CP.SCREW_D / 2, L, centre, axis).fuse(td.point(centre, axis, UP, CP.SCREW_D / 2, L, prof["apex"]))
        plate = plate.cut(bore).cut(pocket)
    for (x, y), pocket in zip(JOINTS, jnuts):
        plate = plate.cut(Part.makeCylinder(CP.SCREW_D / 2, FLANGE_T + 2, V(x + PLATE_W / 2, y, -1), UP)).cut(pocket)
    plate = plate.removeSplitter() if plate.copy(True).removeSplitter().isValid() else plate
    check(plate.isValid() and len(plate.Solids) == 1, f"plate: finished, one valid solid ({len(plate.Solids)} solids, {plate.Volume:.0f} mm3)")
    check(plate.getTolerance(1) < 0.05, f"plate: tolerance {plate.getTolerance(1):.4f} mm < 0.05")
    left = td.missing(plate, UP, **prof)
    check(not left, f"plate: every bore that bridges has its point ({len(left)} without)")
    for i, nb in enumerate(lean(n) for n in CP.nut_bodies()):
        check(plate.common(nb).Volume < 1e-3, f"plate: board nut {i + 1} fits its pocket")
    for i, nb in enumerate(joint_nut_bodies()):
        check(plate.common(nb).Volume < 1e-3, f"plate: joint nut {i + 1} fits its pocket in the flange")
    check(plate.distToShape(pcb)[0] < 1e-3, "plate: board sits on the standoffs")
    for x, y in JOINTS:
        # the nut can go in: nothing above the pocket for 10 mm (the plate leans back over the flange)
        probe = Part.makeCylinder((CP.NUT_AF + CP.NUT_CLEAR) / 2, 10, V(x + PLATE_W / 2, y, FLANGE_T + 0.01), UP)
        check(plate.common(probe).Volume < 1e-3, f"plate: joint nut at x={x:+.0f} reachable from above (10 mm clear over its pocket)")

    # ---------------- the joint, measured on the solids ----------------
    plate_m = rigid(plate, PLATE_PLACE)
    under_head = HEAD_H + FLANGE_T - CP.NUT_DEPTH      # head seat (the shelf block's underside) -> nut seat
    past = JOINT_L - under_head
    say(f"joint: shelf block {HEAD_H} + flange {FLANGE_T} - pocket {CP.NUT_DEPTH} = {under_head:.1f} under the head; "
        f"M3x{JOINT_L:.0f} runs {past:.1f} past the nut seat ({CP.NUT_T} nut), its end {past - CP.NUT_DEPTH:+.1f} from the flange's top")
    check(past >= CP.NUT_T, f"joint: screw passes fully through the nut ({past:.1f} >= {CP.NUT_T})")
    check(past - CP.NUT_DEPTH <= 0.5, "joint: screw end at most 0.5 above the flange's top")
    for x, y in JOINTS:
        seat = V(x - 2.3, y, HEAD_Z)   # the -X side: the bore's point runs to +2.64 in X (print up), inside the 2.85 head
        check(inside(leg, seat + V(0, 0, 0.1)) and not inside(leg, seat - V(0, 0, 0.1)),
              f"joint at x={x:+.0f}: head seat under the shelf block at z {HEAD_Z:.2f}")
        key = Part.makeCylinder(1.3, HEAD_Z - 0.2 + 5, V(x, y, -5), UP)       # a 2.5 hex key, from under the desk line
        check(leg.common(key).Volume < 1e-3 and plate_m.common(key).Volume < 1e-3,
              f"joint at x={x:+.0f}: a straight hex key reaches the head through the foot")
    ov = leg.common(plate_m).Volume
    check(ov < 0.01, f"plate part sits on the leg, no overlap ({ov:.3f} mm3)")
    check(leg.distToShape(plate_m)[0] < 1e-3, "plate part touches the leg (flange on the shelf)")

    # ---------------- in place: keyboard, desk, pads, cables, board ----------------
    kb = Part.makeBox(200, 120, KB_T, V(-100, -120 - LEG_CLEAR, KB_UNDER))   # the keyboard near its back edge, a block
    desk = Part.makeBox(200, 200, 5, V(-100, -100, -5))
    pads = [zcyl(PAD_D / 2, x, y, 0, PAD_H) for x, y in PADS]
    cables = [Part.makeCylinder(3.4 / 2, 120, V(-60, y, CH_Z), V(1, 0, 0)) for y in (CH_Y1, CH_Y2)]
    for name, other in (("keyboard", kb), ("desk", desk)):
        cm_ = leg.common(other)
        where = f", at {[round(v, 2) for v in (cm_.BoundBox.XMin, cm_.BoundBox.XMax, cm_.BoundBox.YMin, cm_.BoundBox.YMax, cm_.BoundBox.ZMin, cm_.BoundBox.ZMax)]}" if cm_.Volume > 1e-3 else ""
        check(cm_.Volume < 1e-3, f"leg clear of the {name} ({cm_.Volume:.3f} mm3{where})")
        check(plate_m.common(other).Volume < 1e-3, f"plate part clear of the {name}")
    d = plate_m.distToShape(kb)[0]
    say(f"plate's flange over the keyboard top: {d:.2f} mm clear (it reaches {FLANGE_FRONT} in, the jaw {JAW_REACH})")
    for i, p in enumerate(pads):
        check(leg.common(p).Volume < 1e-3 and abs(p.BoundBox.ZMax - (FOOT_Z + PAD_RECESS)) < 1e-6,
              f"pad {i + 1} fits its recess, foot {FOOT_Z:.1f} off the desk")
    for i, c in enumerate(cables):
        check(leg.common(c).Volume < 1e-3, f"cable {i + 1} (3.4) lies in its channel")
    pcb_m = rigid(pcb, PLATE_PLACE)
    say(f"board: bottom-front edge {pcb_m.BoundBox.ZMin:.1f} above the desk ({pcb_m.BoundBox.ZMin - KB_TOP:.1f} over the keyboard's "
        f"back edge), front {-pcb_m.BoundBox.YMin:.1f} in over the keyboard; top {pcb_m.BoundBox.ZMax:.1f}")
    check(pcb_m.distToShape(kb)[0] > 5.0, f"board {pcb_m.distToShape(kb)[0]:.1f} mm clear of the keyboard block")
    # balance: the printed parts' centre of mass vs the pads (the board's own weight is not modelled)
    cm = (leg.Solids[0].CenterOfMass * leg.Volume + plate_m.Solids[0].CenterOfMass * plate_m.Volume) / (leg.Volume + plate_m.Volume)
    ys = sorted({y for _, y in PADS})
    say(f"balance: printed parts' centre of mass at y {cm.y:.1f}, z {cm.z:.1f}; pads from y {ys[0]:.1f} to {ys[-1]:.1f}")
    check(ys[0] < cm.y < ys[-1], "balance: the centre of mass sits between the front and back pads")

    # ---------------- STLs, mesh and print checks ----------------
    for name, shp in (("kbmount-leg", leg_p), ("kbmount-plate", plate)):
        bb = shp.optimalBoundingBox()
        check(bb.ZMin > -1e-3, f"{name}: nothing below the bed (zmin {bb.ZMin:.3f})")
        stl = os.path.join(OUT, name + ".stl")
        MeshPart.meshFromShape(Shape=shp, LinearDeflection=0.05, AngularDeflection=0.2).write(stl)
        # the finished solid as STEP and FCStd, as printed and in place. The leg's FCStd is its history (Params, the
        # sketches, the features) with the baked print-ready solids beside it; the plate's is still a plain solid
        inplace = leg if name == "kbmount-leg" else plate_m
        for suffix, solid in (("", shp), ("-inplace", inplace)):
            if name == "kbmount-leg":
                step = os.path.join(OUT, name + suffix + ".step")
                Part.export([_feature(ldoc, "Baked_" + ("as_printed" if not suffix else "in_place"), solid,
                                      "Leg, print-ready " + ("(as printed: on its side, X = -LEG_W/2 face on the bed)" if not suffix
                                                             else "(in place, with its print points; baked by kbmount_fc.py)"))], step)
                back = Part.read(step)
                check(back.isValid() and abs(back.Volume - solid.Volume) < 0.01 * solid.Volume,
                      f"{name}{suffix}.step reads back valid, volume {back.Volume:.0f} ({solid.Volume:.0f})")
                continue
            pdoc = App.newDocument(name.replace("-", "_") + suffix.replace("-", "_"))
            po = pdoc.addObject("Part::Feature", name.replace("-", "_"))
            po.Label = name + (" (in place: X across the keyboard, Y back, Z up, desk at 0)" if suffix else " (as printed)")
            po.Shape = solid
            pdoc.recompute()
            CP.licence(pdoc)
            pdoc.saveAs(os.path.join(OUT, name + suffix + ".FCStd"))
            Part.export([po], os.path.join(OUT, name + suffix + ".step"))
            back = Part.read(os.path.join(OUT, name + suffix + ".step"))
            check(back.isValid() and abs(back.Volume - solid.Volume) < 0.01 * solid.Volume,
                  f"{name}{suffix}.step reads back valid, volume {back.Volume:.0f} ({solid.Volume:.0f})")
            App.closeDocument(pdoc.Name)
        if name == "kbmount-leg":
            ldoc.getObject("Baked_as_printed").Visibility = False
            ldoc.recompute()
            if LEG_FROM:
                say(f"leg: {LEG_FROM} left as it is (its baked solids not refreshed)")
            else:
                CP.licence(ldoc)
                ldoc.saveAs(os.path.join(OUT, "kbmount-leg.FCStd"))
                say("leg: kbmount-leg.FCStd holds the history (Params sheet, sketches, features) + the baked solids")
        m = Mesh.Mesh(stl)
        check(m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(),
              f"{name}: STL closed, manifold, not self-intersecting ({meshcheck.report_text(meshcheck.mesh_report(m))})")
        if m.hasSelfIntersections():
            for f in meshcheck.folded_faces(shp):
                say(f"  folded face: {f}")
        fl = floating.floating_starts(*floating.stl_triangles(stl), tol=0.01)
        check(not fl, f"{name}: no region starts in mid-air ({fl})")
        hang = floating.hanging_edges(shp, shp.BoundBox.ZMin)
        if name == "kbmount-leg":
            # a flat bore's teardrop point is shallow (apex 0.2 over the circle, print-profile.json): over these 1.7-4.25
            # radii its ridge and flank edges have air under them and the check flags them; they are the points the
            # profile asks for, and the slicer's bridge list below is the real test. Drop edges on a pointed bore.
            def on_point(h):
                p = V(h[0], h[1], h[2])
                for b in pointed:
                    a = V(*b["axis"]); a.normalize()
                    c = V(*b["centre"])
                    d = (p - c) - a * (p - c).dot(a)
                    if d.Length <= b["r"] + prof["apex"] + 0.15 and d.z > 0:
                        return True
                return False
            n0 = len(hang)
            hang = [h for h in hang if not on_point(h)]
            say(f"{name}: {n0 - len(hang)} hung edges are teardrop points on flat bores, not counted")
        check(not hang, f"{name}: no edge hung between two supports ({hang})")
        say(f"{name}: {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm as printed, {shp.Volume / 1000:.1f} cm3")

    # ---------------- assembly ----------------
    parts = [("Leg (printed)", leg, (0.95, 0.55, 0.10)), ("Plate (printed)", plate_m, (0.95, 0.55, 0.10)),
             ("Keyboard back edge (stand-in)", kb, (0.12, 0.12, 0.13)), ("Desk", desk, (0.45, 0.25, 0.15))]
    parts += [(f"Pad {i + 1}", p, (0.2, 0.2, 0.2)) for i, p in enumerate(pads)]
    parts += [(f"Cable {i + 1}", c, (0.05, 0.05, 0.05)) for i, c in enumerate(cables)]
    # Fasteners: the Fasteners workbench's own parts (owner: "the same from the freecad library"), as in vt350's
    # cad/passes/rebuild_fasteners.py. A screw's origin is the underside of its head, shank down -Z; a nut sits on
    # z=0 going +Z. Each nut is turned about its axis so its corners match its printed pocket.
    lean_pl = App.Placement(V(0, 0, FLANGE_T), App.Rotation(V(1, 0, 0), -TILT))
    fs = []          # (label, type, diameter, length or None, global placement of the fastener's own frame, corner phase)
    for i, (x, y) in enumerate(JOINTS):    # from below, through the foot's access holes: shank up
        fs.append((f"Joint screw M3x{JOINT_L:g} BHCS {i + 1}", "ISO7380-1", "M3", JOINT_L,
                   App.Placement(V(x, y, HEAD_Z), App.Rotation(V(1, 0, 0), 180)), None))
        fs.append((f"Joint nut M3 {i + 1}", "ISO4032", "M3", None,
                   PLATE_PLACE.multiply(App.Placement(V(x + PLATE_W / 2, y, FLANGE_T - CP.NUT_DEPTH), App.Rotation())), 0.0))
    front = -CP.STANDOFF_H - CP.PCB_T                   # the PCB's front face (upright plate frame): the heads' seat
    for i, (hx, hz) in enumerate(CP.holes):            # the board's 4 screws through the PCB into the plate's nuts
        fs.append((f"Board screw M3x{CP.SCREW_L:g} BHCS {i + 1}", "ISO7380-1", "M3", CP.SCREW_L,
                   PLATE_PLACE.multiply(lean_pl).multiply(App.Placement(V(hx, front, hz), App.Rotation(V(1, 0, 0), 90))), None))
        fs.append((f"Board nut M3 {i + 1}", "ISO4032", "M3", None,
                   PLATE_PLACE.multiply(lean_pl).multiply(
                       App.Placement(V(hx, CP.PLATE_T - CP.NUT_DEPTH, hz), App.Rotation(V(1, 0, 0), -90))), 30.0))
    fdoc = App.newDocument("kbmount_fasteners")
    fs_objs = []
    for label, kind, dia, length, gpl, phase in fs:
        o = make_fastener(fdoc, kind, dia, length)
        o.Label2 = label                               # Fasteners rewrites Label on every recompute ("M3x12-Screw")
        o.addProperty("App::PropertyString", "Role", "Mount", "what this fastener holds")
        o.Role = label
        rot = App.Rotation()
        if phase is not None:                          # turn the nut's corners onto the pocket's
            rot = App.Rotation(UP, phase - corner_phase(o.Shape))
        o.Placement = gpl.multiply(App.Placement(V(0, 0, 0), rot))
        fs_objs.append(o)
    fdoc.recompute()
    for o, (label, kind, dia, length, _, _) in zip(fs_objs, fs):
        built = built_length(o)
        check(length is None or (built is not None and abs(built - length) < 0.01),
              f"{label}: Fasteners {kind} {dia}" + (f", length {built:g} (wanted {length:g})" if length else ""))
        sh = o.Shape.copy()
        sh.Placement = o.Placement
        ov = plate_m.common(sh).Volume + leg.common(sh).Volume
        check(ov < 0.01, f"{label} clear of the printed parts ({ov:.3f} mm3)")
    check(len(fs_objs) == 12, f"assembly: {len(fs_objs)} Fasteners parts (4 board screws + 4 nuts, 2 joint screws + 2 nuts)")
    CYD_STEP = os.path.join(OUT, "vendor/ES3C28P_3D.step")
    if os.path.exists(CYD_STEP):
        cyd = Part.read(CYD_STEP)
        m = App.Matrix(0, 1, 0, CP.MARGIN - 6.0,
                       0, 0, -1, -(CP.STANDOFF_H + CP.PCB_T),
                       -1, 0, 0, -2.75 + CP.BOTTOM_LIFT,
                       0, 0, 0, 1)       # the STEP's frame -> the upright plate frame (as stand_fc.py)
        to_part = App.Placement(V(0, 0, FLANGE_T), App.Rotation(V(1, 0, 0), -TILT)).toMatrix()
        cyd = cyd.transformed(PLATE_PLACE.toMatrix().multiply(to_part.multiply(m)))
        near = [s for s in cyd.Solids if s.BoundBox.intersect(plate_m.BoundBox) or s.BoundBox.intersect(kb.BoundBox)]
        clash = sum(plate_m.common(s).Volume + kb.common(s).Volume + leg.common(s).Volume for s in near)
        check(clash < 0.01, f"CYD (STEP) clear of the plate, leg and keyboard ({clash:.3f} mm3)")
        say(f"CYD: lowest point {cyd.BoundBox.ZMin:.1f} above the desk ({cyd.BoundBox.ZMin - KB_TOP:+.1f} vs the keyboard's back edge)")
        parts.append(("CYD (LCDwiki ES3C28P STEP)", cyd, (0.10, 0.10, 0.11)))   # its own terms: annotate_build
    else:
        say(f"assembly: no {CYD_STEP}, board left out")
    # The assembly's tree is the build guide in fc-viewer / fc-gallery (owner: someone making it from the gallery
    # needs the parts list and to see how it goes together with the explode slider). The viewer explodes by tree
    # level: each node moves from its parent's centre by (its centre - the parent's) x 1.6 x the slider. So each
    # screw and its nut are one group (they then part along their axis), each fastened sub-assembly is a group, and
    # the stand-ins (desk, keyboard, cables: not parts) are kept apart.
    adoc = App.newDocument("kbmount_assembly")
    made = {}
    for name, shp, rgb in parts:
        o = adoc.addObject("Part::Feature", "Part")
        o.Label = name
        o.Shape = shp
        o.addProperty("App::PropertyString", "WantColour", "Look")
        o.WantColour = "%.3f %.3f %.3f" % rgb
        made[name] = o
    for o in fs_objs:                                  # the Fasteners parts themselves, editable in the workbench
        c = adoc.copyObject(o)
        c.Label2 = o.Role
        c.addProperty("App::PropertyString", "WantColour", "Look")
        c.WantColour = "0.75 0.76 0.78" if "nut" in o.Role else "0.12 0.12 0.13"
        made[o.Role] = c
    adoc.recompute()

    def group(label, members, parent=None):
        g = adoc.addObject("App::DocumentObjectGroup", "Group")
        g.Label = label
        for m in members:
            g.addObject(m)
        if parent is not None:
            parent.addObject(g)
        return g
    top = group("CYD keyboard mount", [])
    group("Leg assembly: printed leg + 4 rubber pads (7.7 x 1.7, in the foot's recesses)",
          [made["Leg (printed)"]] + [made[f"Pad {i + 1}"] for i in range(len(pads))], top)
    plate_g = group("Plate assembly: printed plate + CYD (LCDwiki ES3C28P) on 4 x M3x12 BHCS + 4 x M3 nut",
                    [made["Plate (printed)"]] + ([made["CYD (LCDwiki ES3C28P STEP)"]] if "CYD (LCDwiki ES3C28P STEP)" in made else []), top)
    for i in range(len(CP.holes)):
        group(f"Board fastening {i + 1}: M3x12 BHCS through the board, M3 nut in the plate",
              [made[f"Board screw M3x{CP.SCREW_L:g} BHCS {i + 1}"], made[f"Board nut M3 {i + 1}"]], plate_g)
    joint_g = group("Leg-to-plate joint: 2 x M3x12 BHCS from under the shelf, 2 x M3 nut in the flange", [], top)
    for i in range(len(JOINTS)):
        group(f"Joint fastening {i + 1}: M3x12 BHCS up through the shelf, M3 nut in the plate's flange",
              [made[f"Joint screw M3x{JOINT_L:g} BHCS {i + 1}"], made[f"Joint nut M3 {i + 1}"]], joint_g)
    group("Stand-ins, not parts: desk, keyboard's back edge, the 2 USB cables",
          [made["Desk"], made["Keyboard back edge (stand-in)"]] + [made[f"Cable {i + 1}"] for i in range(len(cables))])
    stand_g = adoc.Objects[-1]
    annotate_build(adoc, top, stand_g, made)
    adoc.recompute()
    check_explode(adoc, top)
    bom = parts_list(top)
    for line in bom:
        say("parts list: " + line)
    with open(os.path.join(OUT, "kbmount-parts.txt"), "w") as f:
        f.write("\n".join(bom) + "\n")
    if App.GuiUp:
        App.Gui.updateGui()
        for o in adoc.Objects:
            if not hasattr(o, "WantColour"):
                continue
            mat = App.Material()
            r, g, b = (float(v) for v in o.WantColour.split())
            mat.DiffuseColor = (r, g, b, 0.0)
            o.ViewObject.ShapeAppearance = [mat]
            if o.Label.startswith("Desk") or o.Label.startswith("Keyboard"):
                o.ViewObject.Transparency = 60
    CP.licence(adoc)
    adoc.saveAs(os.path.join(OUT, "kbmount-assembly.FCStd"))
    for f in ("kbmount-assembly.FCStd", "kbmount-leg.FCStd", "kbmount-plate.FCStd"):
        xml = saved_document_xml(os.path.join(OUT, f))
        own = f'name="License" type="App::PropertyString"' in xml and f'<String value="{CP.LICENSE}"/>' in xml
        check(own, f"{f}: saved with License {CP.LICENSE} ({CP.LICENSE_URL})")
    xml = saved_document_xml(os.path.join(OUT, "kbmount-assembly.FCStd"))
    check(CP.CYD_STEP_LICENSE[0] in xml, "kbmount-assembly.FCStd: LCDwiki's board model carries its own terms")
    say("assembly: kbmount-assembly.FCStd")
except Exception:
    say(traceback.format_exc())
    failures.append("exception")

line = f"RESULT {'FAIL' if failures else 'OK'} {len(failures)}"
say(line)
os.write(1, (line + "\n").encode())
os._exit(1 if failures else 0)
