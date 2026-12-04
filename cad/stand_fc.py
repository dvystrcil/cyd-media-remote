# Desk stand for the Freenove FNK0104B 2.8" ESP32-S3 display (CYD Media Remote).
#
# Run (FreeCAD 1.x; APP = your FreeCAD AppImage or binary):
#   xvfb-run -a $APP $PWD/cad/stand_fc.py   (GUI, no window: the assembly's colours)
#   $APP freecadcmd $PWD/cad/stand_fc.py    (headless: everything but colours)
# Needs the vt350 helpers (https://github.com/dvystrcil/vt350; VT350_REPO, default ~/Code/vt350). The assembly also needs
# LCDwiki's board model, unzipped from https://www.lcdwiki.com/res/ES3C28P/ES3C28P_3D.zip to $STAND_OUT/vendor/ES3C28P_3D.step.
# Writes stand.FCStd, stand.step, stand.stl to ~/Documents/cyd-media-remote (STAND_OUT) and prints a check report; exits non-zero if a check fails.
#
# Board (LCDwiki ES3C28P outline drawing, Datasheet/ES3C28P_ES2N28P_Specification_V1.0.pdf p13):
#   PCB 86 x 50 mm, 1.6 mm thick; 4 x M3 holes (dia 3.2) on 78 x 42 mm, 4 mm in from each edge;
#   back-side parts up to 4.7 mm tall; BOOT/RESET buttons and the SD slot are on the back.
#
# Hardware: 4 x M3 x 12 button-head screws, heads on the board's front, 4 x M3 hex nuts in pockets
# on the back of the plate (stack-up measured on the solid, below).
#
# Printed standing on its base as modelled (+Z up), no supports. The owner's printed-part style, with the vt350 helpers
# (~/Code/vt350): the "cast" treatment (cad/passes/lite86_dock_cast.py cast(): R3 outside rounds, R2 inside blends,
# 0.5 first-layer taper, 1.0 top chamfers, mating faces flat), teardrop points on the screw bores (teardrop.py), the
# nut pockets corner-up so their roofs are two short slopes, not a flat bridge.
import math
import os
import sys
import traceback

import FreeCAD as App
import Part
import Mesh

VT350 = os.environ.get("VT350_REPO", os.path.expanduser("~/Code/vt350"))
sys.path.insert(0, os.path.join(VT350, "platform/freecad"))
sys.path.insert(0, os.path.join(VT350, "cad/passes"))
os.environ["LITE86_AS_LIB"] = "1"

V = App.Vector
OUT = os.environ.get("STAND_OUT", os.path.expanduser("~/Documents/cyd-media-remote"))   # outputs, not in git
os.makedirs(OUT, exist_ok=True)
UP = V(0, 0, 1)

# ---- parameters (mm, degrees) -----------------------------------------------------------
TILT = 15.0            # plate leans back this far from vertical
PCB_W, PCB_H, PCB_T = 86.0, 50.0, 1.6
HOLE_DX, HOLE_DY = 78.0, 42.0
MARGIN = 5.0           # plate beyond the PCB on each side (room for the side gussets)
PCB_CORNER_R = 3.5     # the board's own corner radius (outline drawing: R3.50*4)
PLATE_CORNER_R = PCB_CORNER_R + MARGIN   # owner 2026-12-03: top corners match the CYD's, concentric with them
PLATE_T = 4.0
STANDOFF_H = 6.0       # clears 4.7 mm of back-side parts
STANDOFF_D = 7.0
SCREW_D = 3.4          # M3 clearance
NUT_AF, NUT_T = 5.5, 2.4
NUT_CLEAR = 0.2        # pocket = nut + this across the flats
NUT_DEPTH = 2.6
SCREW_L = 12.0         # M3 x 12 button head
BTN_HEAD_D = 5.7       # ISO 7380 M3 head
BOTTOM_LIFT = 3.0      # plate below the PCB's bottom edge
BASE_T = 4.0
BASE_FRONT = 10.0      # base in front of the plate's foot
BASE_BACK = 50.0       # base behind the plate's foot
GUSSET_T = 3.5
GUSSET_UP = 38.0       # how far up the plate's back the gussets reach
WINDOW_BAR = 6.0       # frame bar width left around the windows behind the board, and between them
ROOF_DEG = 50.0        # roofs over openings (windows, nut pockets) slope this steep in the plate's frame; leaning the
                       # plate back 15 deg leaves their undersides ~38 deg from vertical in print (limit 45)
WINDOW_CUT_DEG = 55.0  # windows are cut through the plate this far below horizontal (in print), not along the plate's
                       # normal (15 deg): the gable's ridge follows the cut, and at 15 deg Orca supported it
CHIN_DEG = 60.0        # a standoff chin's underside, from horizontal (Orca's support threshold is 45: keep clear of it)

PLATE_W = PCB_W + 2 * MARGIN
PLATE_H = PCB_H + BOTTOM_LIFT + MARGIN
t = math.radians(TILT)

failures = []
report = []
REPORT = os.path.join(OUT, "stand-report.txt")
open(REPORT, "w").close()


def say(msg):
    """FreeCADCmd doesn't pass print() to stdout reliably: keep the report and write it to OUT/stand-report.txt."""
    print(msg)
    report.append(msg)
    with open(REPORT, "a") as f:   # line by line: FreeCADCmd runs no exit handlers and may hide stdout
        f.write(msg + "\n")


def check(ok, msg):
    say(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def lean(shape):
    """Upright plate frame -> model frame: lean back TILT about the front-bottom edge, onto the base."""
    s = shape.copy()
    s.rotate(V(0, 0, 0), V(1, 0, 0), -TILT)
    s.translate(V(0, 0, BASE_T))
    return s


def lean_v(v):
    """A direction in the plate frame -> model frame."""
    return App.Rotation(V(1, 0, 0), -TILT).multVec(v)


# ---- the plate, built upright: X across, Z up, front face at Y=0, back face at Y=PLATE_T ----
x0 = MARGIN + (PCB_W - HOLE_DX) / 2
z0 = BOTTOM_LIFT + (PCB_H - HOLE_DY) / 2
holes = [(x0, z0), (x0 + HOLE_DX, z0), (x0, z0 + HOLE_DY), (x0 + HOLE_DX, z0 + HOLE_DY)]


def hex_prism(hx, hz, af, y_from, depth, roof=False):
    """Hex with flats on the sides (+Z up in the plate frame), from y_from toward -Y. roof: its two upper sides
    (30 deg, too flat to print) replaced by a ROOF_DEG point; the side flats still stop the nut turning."""
    r = af / math.sqrt(3)
    pts = [V(hx + r * math.cos(math.radians(a)), y_from, hz + r * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    if roof:
        pts[1] = V(hx, y_from, hz + r / 2 + r * math.cos(math.radians(30)) * math.tan(math.radians(ROOF_DEG)))
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, -depth, 0))


plate = Part.makeBox(PLATE_W, PLATE_T, PLATE_H)
# the outline's top corners, rounded while the plate is still a plain prism (LESSONS: outline corners first)
top_corners = [e for e in plate.Edges if e.BoundBox.ZMin > PLATE_H - 1e-6 and e.BoundBox.YLength > PLATE_T - 1e-6
               and (e.BoundBox.XMax < 1e-6 or e.BoundBox.XMin > PLATE_W - 1e-6)]
assert len(top_corners) == 2, top_corners
plate = plate.makeFillet(PLATE_CORNER_R, top_corners)
# two windows behind the board (BOOT/RESET and the SD card stay reachable), a bar between them, each with a pointed
# top: one flat-topped 60 mm window was a 60 mm bridge in print
win_x0 = x0 + STANDOFF_D / 2 + WINDOW_BAR
win_x1 = x0 + HOLE_DX - STANDOFF_D / 2 - WINDOW_BAR
win_w = (win_x1 - win_x0 - WINDOW_BAR) / 2


def gable_window(xa, xb, zb, zt):
    """Pentagon window, its outline as drawn on the plate's FRONT face, cut back through the plate along a direction
    WINDOW_CUT_DEG below horizontal in print (WINDOW_CUT_DEG - TILT below the plate's own back direction)."""
    h = (xb - xa) / 2 * math.tan(math.radians(ROOF_DEG))
    a = math.radians(WINDOW_CUT_DEG - TILT)
    y0 = -2.0
    dz0 = -y0 * math.tan(a)              # start 2 mm in front, raised so the outline lands on the front face as drawn
    pts = [V(xa, y0, zb + dz0), V(xb, y0, zb + dz0), V(xb, y0, zt - h + dz0), V((xa + xb) / 2, y0, zt + dz0),
           V(xa, y0, zt - h + dz0)]
    length = (PLATE_T + 4) / math.cos(a)
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, math.cos(a), -math.sin(a)) * length)


for xa in (win_x0, win_x1 - win_w):
    plate = plate.cut(gable_window(xa, xa + win_w, WINDOW_BAR, PLATE_H - WINDOW_BAR))
for hx, hz in holes:
    plate = plate.fuse(Part.makeCylinder(STANDOFF_D / 2, STANDOFF_H, V(hx, 0, hz), V(0, -1, 0)))
plate = plate.removeSplitter()

# ---- base and gussets (model frame) ----------------------------------------------------------
base = Part.makeBox(PLATE_W, BASE_FRONT + BASE_BACK, BASE_T, V(0, -BASE_FRONT, 0))
base = base.makeFillet(4.0, [e for e in base.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1e-6])


def back_point(s):
    """Point on the plate's back face, s mm up its bottom edge (model frame, YZ)."""
    return (PLATE_T * math.cos(t) + s * math.sin(t), BASE_T - PLATE_T * math.sin(t) + s * math.cos(t))


ya, za = back_point(0)
yc, zc = back_point(GUSSET_UP)
tri = [V(0, ya - 0.5, BASE_T - 0.01), V(0, BASE_BACK - 6, BASE_T - 0.01), V(0, yc - 0.5, zc)]
gface = Part.Face(Part.makePolygon(tri + [tri[0]]))
g1 = gface.extrude(V(GUSSET_T, 0, 0))
g2 = g1.copy()
g2.translate(V(PLATE_W - GUSSET_T, 0, 0))

# chins: each standoff juts STANDOFF_H out of the leaning plate, so its underside hung in the air; a chin under it, as
# wide as the standoff, with a 45 deg underside from the standoff's front-bottom point back to the plate
chins = []
for hx, hz in holes:
    r = STANDOFF_D / 2
    body = Part.makeCylinder(r, STANDOFF_H + PLATE_T / 2, V(hx, PLATE_T / 2, hz), V(0, -1, 0)).fuse(
        Part.makeBox(2 * r, STANDOFF_H + PLATE_T / 2, 25, V(hx - r, -STANDOFF_H, hz - 25)))
    body = lean(body)
    P = lean(Part.Vertex(V(hx, -STANDOFF_H, hz - r))).Point
    below = Part.makeBox(300, 300, 300, V(-150, -150, -300))
    below.rotate(V(0, 0, 0), V(1, 0, 0), -CHIN_DEG)  # top face's normal -> (0, sin, cos): sloping down toward the back
    below.translate(P)
    chins.append(body.cut(below).common(Part.makeBox(PLATE_W, 200, 200, V(0, -100, 0))))

raw = base.fuse([lean(plate), g1, g2] + chins).removeSplitter()
check(raw.isValid() and len(raw.Solids) == 1, f"raw body one valid solid ({len(raw.Solids)} solids)")
raw_vol = raw.Volume

# ---- neighbours: what touches the stand, kept flat by the cast ----------------------------------
pcb = lean(Part.makeBox(PCB_W, PCB_T, PCB_H, V(MARGIN, -STANDOFF_H - PCB_T, BOTTOM_LIFT)))
nuts = [lean(hex_prism(hx, hz, NUT_AF + NUT_CLEAR, PLATE_T, NUT_DEPTH, roof=True)) for hx, hz in holes]
nut_bodies = [lean(hex_prism(hx, hz, NUT_AF, PLATE_T - NUT_DEPTH + NUT_T, NUT_T)) for hx, hz in holes]

# ---- cast treatment on the outer body, before the holes (bores and pockets stay sharp) -----------
import lite86_dock_cast as LC  # noqa: E402
import printchamfer as pc  # noqa: E402
import teardrop as td  # noqa: E402

log = []
try:
    cast, info = LC.cast(raw, UP, [pcb] + nuts, log=log)
except Exception:
    traceback.print_exc()
    cast, info = None, {"failed": ["exception"]}
for line in log:
    say("cast: " + line)
if cast is None or not LC.good(cast):
    check(False, "cast treatment gave a good solid")
    cast = raw
else:
    check(not info.get("failed"), f"cast: no failed edges ({info.get('failed')})")
    check(abs(cast.Volume - raw_vol) / raw_vol < 0.05, f"cast volume {cast.Volume:.0f} within 5% of raw {raw_vol:.0f}")

# ---- the windows' points: the cast's inside blend rounds each apex into an arch, whose top prints as a bridge; cut
# the apex back to its point (only the top APEX_CAP of each window, so the other corner blends stay)
APEX_CAP = 5.0
for xa in (win_x0, win_x1 - win_w):
    w = gable_window(xa, xa + win_w, WINDOW_BAR, PLATE_H - WINDOW_BAR)
    # the cut slopes down through the plate (the apex sits 3.4 mm lower on the back face): take 5 mm more to cover it
    cap = w.common(Part.makeBox(PLATE_W, 20, APEX_CAP + 6, V(0, -10, PLATE_H - WINDOW_BAR - APEX_CAP - 5)))
    cast = cast.cut(lean(cap))

# ---- holes: teardrop bores and corner-up nut pockets -------------------------------------------
prof = td.profile(os.path.join(VT350, "cad/data/print-profile.json"))
stand = cast
for (hx, hz), pocket in zip(holes, nuts):
    centre = lean(Part.Vertex(V(hx, PLATE_T + 1, hz))).Point
    axis = lean_v(V(0, -1, 0))
    L = STANDOFF_H + PLATE_T + 2
    bore = Part.makeCylinder(SCREW_D / 2, L, centre, axis).fuse(td.point(centre, axis, UP, SCREW_D / 2, L, prof["apex"]))
    stand = stand.cut(bore).cut(pocket)
stand = stand.removeSplitter() if stand.copy(True).removeSplitter().isValid() else stand
check(stand.isValid() and len(stand.Solids) == 1, f"finished stand one valid solid ({len(stand.Solids)} solids)")
check(stand.getTolerance(1) < 0.05, f"tolerance {stand.getTolerance(1):.4f} mm < 0.05")
left = td.missing(stand, UP, **prof)
check(not left, f"every bore that bridges has its point ({len(left)} without)")

# ---- screw stack-up, measured on the solid --------------------------------------------------------
for i, (hx, hz) in enumerate(holes):
    axis = lean_v(V(0, -1, 0))           # toward the front
    probe_r = (SCREW_D / 2 + STANDOFF_D / 2 - 0.5) / 2   # between the bore and the seat's 0.5 edge break
    front_seat = lean(Part.Vertex(V(hx + probe_r, -STANDOFF_H, hz))).Point
    pocket_floor = lean(Part.Vertex(V(hx, PLATE_T - NUT_DEPTH, hz))).Point
    # probe: material just behind the standoff face and just in front of the pocket floor, none just past each
    inside = lambda p: stand.isInside(p, 1e-3, True)
    ok_face = inside(front_seat - axis * 0.1) and not inside(front_seat + axis * 0.1)
    ring = lean(Part.Vertex(V(hx + probe_r, PLATE_T - NUT_DEPTH, hz))).Point
    ok_floor = inside(ring + axis * 0.1) and not inside(ring - axis * 0.1)
    grip = STANDOFF_H + PLATE_T - NUT_DEPTH          # standoff face -> pocket floor
    under_head = PCB_T + grip                         # screw head underside -> nut seat
    thread_past = SCREW_L - under_head                # thread length from the nut seat on
    stick_out = SCREW_L - (PCB_T + STANDOFF_H + PLATE_T)
    if i == 0:
        say(f"stack-up: PCB {PCB_T} + standoff face->pocket floor {grip:.1f} = {under_head:.1f} mm to the nut seat; "
              f"M3x{SCREW_L:.0f} gives {thread_past:.1f} mm through a {NUT_T} mm nut, end {stick_out:+.1f} mm past the back face")
    check(ok_face and ok_floor, f"hole {i + 1}: standoff seat ({ok_face}) and pocket floor ({ok_floor}) where the stack-up says")
    check(thread_past >= NUT_T, f"hole {i + 1}: screw passes fully through the nut ({thread_past:.1f} >= {NUT_T})")
    check(stand.common(nut_bodies[i]).Volume < 1e-3, f"hole {i + 1}: the nut fits its pocket")
# head seat: the button head (5.7) on the PCB's pad (5.6); the stand doesn't meet the head at all
# tool access: hex key straight on from the front; nut from the back, clear of the gussets
gap = min(abs(hx - BTN_HEAD_D / 2) for hx, _ in holes)
nut_half = NUT_AF / 2 + NUT_CLEAR
for hx, hz in holes[:2]:
    clear = min(hx - nut_half - GUSSET_T, PLATE_W - GUSSET_T - (hx + nut_half))
    check(clear > 1.0, f"nut at x={hx:.0f}: {clear:.1f} mm clear of the gusset for fingers/pliers")
board_clear = stand.distToShape(pcb)[0]
check(board_clear < 1e-3, f"board sits on the standoffs (gap {board_clear:.3f})")

# ---- write -----------------------------------------------------------------------------
doc = App.newDocument("cyd_stand")
obj = doc.addObject("Part::Feature", "Stand")
obj.Shape = stand
doc.recompute()
doc.saveAs(os.path.join(OUT, "stand.FCStd"))
Part.export([obj], os.path.join(OUT, "stand.step"))
stl = os.path.join(OUT, "stand.stl")
import MeshPart  # noqa: E402
# 0.05 / 0.2: finer settings (0.02, 0.01) cross themselves where a chin's small inside blend meets the plate face (both
# faces exact there, no face folded: stand_meshdiag_fc.py, 2026-12-03); 0.05 mm is far below a 0.2 mm layer
MeshPart.meshFromShape(Shape=stand, LinearDeflection=0.05, AngularDeflection=0.2).write(stl)

# ---- mesh and print checks on the STL as written ---------------------------------------------
import meshcheck  # noqa: E402
import floating  # noqa: E402
m = Mesh.Mesh(stl)
check(m.isSolid() and not m.hasNonManifolds() and not m.hasSelfIntersections(),
      f"STL closed, manifold, not self-intersecting ({meshcheck.report_text(meshcheck.mesh_report(m))})")
if m.hasSelfIntersections():
    for f in meshcheck.folded_faces(stand):
        say(f"  folded face: {f}")
fl = floating.floating_starts(*floating.stl_triangles(stl), tol=0.01)
check(not fl, f"no region starts in mid-air ({fl})")
hang = floating.hanging_edges(stand, stand.BoundBox.ZMin)
check(not hang, f"no edge hung between two supports ({hang})")

# ---- assembly: the CYD (LCDwiki's ES3C28P STEP), 4 x M3x12 button heads, 4 x M3 nuts ---------------------------------
# vendor/ES3C28P_3D.step: https://www.lcdwiki.com/res/ES3C28P/ES3C28P_3D.zip (the 2.8" ESP32-S3 display page's "3D"
# link; Freenove ships this board's ES3C28P spec with the FNK0104B). Its frame: PCB X -52.75..-2.75 (50), Y 6..92 (86),
# Z -1.6..0, screen toward +Z, USB-C at the Y 6 end, mounting holes at X -48.75/-6.75, Y 10/88.
# Placed with the USB-C on the LEFT seen from the front (owner 2026-12-03: how the board sits on the desk).
CYD_STEP = os.path.join(OUT, "vendor/ES3C28P_3D.step")
if os.path.exists(CYD_STEP):
    cyd_raw = Part.read(CYD_STEP)
    cyd = cyd_raw
    # STEP -> plate frame: X_p = MARGIN + Y_s - 6 (USB-C, at Y_s 6, on the left), Y_p = -(STANDOFF_H + PCB_T) - Z_s,
    # Z_p = -X_s - 2.75 + BOTTOM_LIFT (a proper rotation: determinant +1)
    m = App.Matrix(0, 1, 0, MARGIN - 6.0,
                   0, 0, -1, -(STANDOFF_H + PCB_T),
                   -1, 0, 0, -2.75 + BOTTOM_LIFT,
                   0, 0, 0, 1)
    to_model = App.Placement(V(0, 0, BASE_T), App.Rotation(V(1, 0, 0), -TILT)).toMatrix()
    cyd = cyd.transformed(to_model.multiply(m))   # rigid: transformed, never transformGeometry (LESSONS)
    # the STEP's holes land on ours
    cyl = [f.Surface for sol in cyd.Solids for f in sol.Faces
           if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.6) < 0.05]
    want = [lean(Part.Vertex(V(hx, -STANDOFF_H - PCB_T / 2, hz))).Point for hx, hz in holes]
    off = max(min(Part.Line(c.Center, c.Center + c.Axis).toShape().distToShape(Part.Vertex(w))[0] for c in cyl)
              for w in want)
    check(off < 0.05, f"CYD STEP's 4 mounting holes on the stand's hole axes (worst {off:.3f} mm off)")

    # screws: ISO 7380 M3 (head 5.7 dia, 1.65 high, domed), shank 3.0 x SCREW_L; nuts: ISO 4032 M3, 5.5 AF x 2.4
    screws, nutsolids = [], []
    for hx, hz in holes:
        front = -STANDOFF_H - PCB_T                       # the PCB's front face (plate frame), the head's seat
        head = Part.makeCylinder(BTN_HEAD_D / 2, 1.65, V(hx, front, hz), V(0, -1, 0))
        try:
            head = head.makeFillet(1.2, [e for e in head.Edges if isinstance(e.Curve, Part.Circle)
                                         and abs(e.Vertexes[0].Point.y - (front - 1.65)) < 1e-6])
        except Part.OCCError:
            pass
        shank = Part.makeCylinder(1.5, SCREW_L, V(hx, front, hz), V(0, 1, 0))
        screws.append(lean(head.fuse(shank).removeSplitter()))
        nut = hex_prism(hx, hz, NUT_AF, PLATE_T - NUT_DEPTH + NUT_T, NUT_T).cut(
            Part.makeCylinder(1.5, 10, V(hx, -5, hz), V(0, 1, 0)))
        nutsolids.append(lean(nut))

    # interference: CYD vs stand (each CYD solid near the stand), screws and nuts vs stand and CYD
    near = [s_ for s_ in cyd.Solids if s_.BoundBox.intersect(stand.BoundBox)]
    clash = sum(stand.common(s_).Volume for s_ in near)
    check(clash < 0.01, f"CYD clear of the stand ({clash:.3f} mm3 overlap, {len(near)} of {len(cyd.Solids)} solids checked)")
    # back-side parts vs the plate: the plate's front face is STANDOFF_H behind the PCB everywhere but the standoffs
    # and chins (and those are covered by the overlap check above); a distToShape per part took > 10 min
    deepest = -min(s_.BoundBox.ZMin for s_ in cyd_raw.Solids) - PCB_T     # below the PCB's back face, STEP frame
    say(f"CYD back-side parts: deepest {deepest:.2f} mm below the PCB, plate face {STANDOFF_H:.1f} mm behind it")
    check(STANDOFF_H - deepest > 0.5, f"CYD's back-side parts clear the plate by > 0.5 mm ({STANDOFF_H - deepest:.2f})")
    for i, (sc, nu) in enumerate(zip(screws, nutsolids)):
        check(stand.common(sc).Volume < 0.01, f"screw {i + 1} clear of the stand bore ({stand.common(sc).Volume:.3f} mm3)")
        check(stand.common(nu).Volume < 0.01, f"nut {i + 1} clear of its pocket ({stand.common(nu).Volume:.3f} mm3)")

    # colours: the CYD's from vendor/ES3C28P_colours.json (cad/cyd_colours_fc.py, a GUI pass: only ImportGui reads a
    # STEP's colours), one object per colour because fc-viewer and the renders take one colour per object
    import json  # noqa: E402
    from collections import defaultdict  # noqa: E402
    COLOURS = os.path.join(OUT, "vendor/ES3C28P_colours.json")
    # The STEP colours few of its 1,370 solids: most come through as FreeCAD's default slate (no colour in the file),
    # the silkscreen logos as cyan, and the PCB as default although the real FNK0104B board is black. So: the STEP's
    # colour where it has a real one, else a colour by role (the part's STEP label, or for the screen its place).
    STEP_DEFAULT, CYAN = (0.447, 0.475, 0.502), (0.0, 1.0, 1.0)
    BLACK, CHIP, CREAM, WHITE, TAN, SILVER, GLASS, GREY = ((0.05, 0.05, 0.06), (0.10, 0.10, 0.11), (0.92, 0.89, 0.80),
        (0.95, 0.95, 0.95), (0.72, 0.60, 0.42), (0.78, 0.79, 0.81), (0.03, 0.04, 0.06), (0.55, 0.56, 0.58))
    ROLES = [("Board", BLACK), ("Open CASCADE", BLACK), ("LOGO", WHITE), ("MOLEX", CREAM), ("FPC", CREAM),
             ("SOP", CHIP), ("QFN", CHIP), ("User_Library-tsot", CHIP), ("User_Library-SOD", CHIP),
             ("User_Library-ws2812", WHITE), ("User_Library-CR1005", CHIP), ("C_", TAN), ("Pin", SILVER),
             ("Extruded", BLACK)]

    def cyd_colour(row, raw_s):
        rgb = tuple(row["rgb"]) if row else None
        if rgb and rgb not in (STEP_DEFAULT, CYAN):
            return rgb
        label = row["label"] if row else ""
        for prefix, colour in ROLES:
            if label.startswith(prefix):
                return colour
        b = raw_s.BoundBox
        if b.ZMin > -0.01 and b.XLength > 40:            # the screen stack on the PCB's front (STEP frame: +Z)
            return GLASS
        if b.ZMin > -0.01:
            return BLACK
        return GREY
    groups = defaultdict(list)
    if os.path.exists(COLOURS):
        rows = json.load(open(COLOURS))["solids"]
        index = {}
        for r in rows:
            index.setdefault((round(r["vol"], 1),), []).append(r)
        unmatched = 0
        for raw_s, placed in zip(cyd_raw.Solids, cyd.Solids):
            c = raw_s.CenterOfMass
            cands = [r for r in index.get((round(raw_s.Volume, 1),), [])
                     if (V(*r["com"]) - c).Length < 0.01]
            unmatched += not cands
            groups[cyd_colour(cands[0] if cands else None, raw_s)].append(placed)
        # a few solids differ from the GUI import's by more than the match tolerance: they take their role colour
        check(unmatched <= 0.01 * len(cyd.Solids),
              f"CYD solids matched to their STEP colour row ({unmatched} of {len(cyd.Solids)} by role only)")
    else:
        say(f"no {COLOURS}: run cad/cyd_colours_fc.py (GUI) first; the CYD stays one grey object")
        groups[(0.6, 0.6, 0.6)] = list(cyd.Solids)

    STAND_RGB = (0.32, 0.36, 0.42)     # slate, standing in for the filament
    SCREW_RGB = (0.12, 0.12, 0.13)     # black-oxide button heads
    NUT_RGB = (0.75, 0.76, 0.78)       # zinc nuts

    def look(rgb):
        mat = App.Material()
        mat.DiffuseColor = (rgb[0], rgb[1], rgb[2], 0.0)
        return [mat]

    adoc = App.newDocument("cyd_stand_assembly")
    parts = [("Stand", stand, STAND_RGB)]
    for rgb, sols in sorted(groups.items(), key=lambda kv: -sum(x.Volume for x in kv[1])):
        hexc = "#%02x%02x%02x" % tuple(int(round(v * 255)) for v in rgb)
        parts.append((f"CYD {hexc} ({len(sols)} solids)", Part.makeCompound(sols), rgb))
    parts += [(f"Screw M3x12 button head {i + 1}", sc, SCREW_RGB) for i, sc in enumerate(screws)]
    parts += [(f"Nut M3 {i + 1}", nu, NUT_RGB) for i, nu in enumerate(nutsolids)]
    cyd_group = adoc.addObject("App::Part", "CYD")   # fc-viewer nests App::Parts
    cyd_group.Label = "CYD (LCDwiki ES3C28P STEP)"
    coloured = 0
    for name, shp, rgb in parts:
        o = adoc.addObject("Part::Feature", "Part")
        o.Label = name
        o.Shape = shp
        if name.startswith("CYD "):
            cyd_group.addObject(o)
        o.addProperty("App::PropertyString", "WantColour", "CYD")   # for the check below, and a later GUI pass
        o.WantColour = "%.3f %.3f %.3f" % tuple(rgb)
    adoc.recompute()
    # ShapeAppearance lives on the view object here (GuiDocument.xml, where fc-viewer reads it): only a GUI run can
    # set it. Set it after the recompute and a redraw, or the first redraw resets it (vt350 LESSONS.md, lite-75).
    if App.GuiUp:
        App.Gui.updateGui()
        for o in adoc.Objects:
            if hasattr(o, "WantColour"):
                rgb = tuple(float(v) for v in o.WantColour.split())
                try:
                    o.ViewObject.ShapeAppearance = look(rgb)
                    coloured += 1
                except Exception as e:
                    say(f"  colour not set on {o.Label}: {e}")
        check(coloured == len(parts), f"colours set on {coloured} of {len(parts)} objects ({len(groups)} CYD colours)")
    else:
        say("assembly colours: headless run, none set (run with xvfb-run -a $APP for colours)")
    adoc.saveAs(os.path.join(OUT, "stand-assembly.FCStd"))
    say("assembly: stand-assembly.FCStd")
else:
    say(f"assembly skipped: no {CYD_STEP}")

bb = stand.optimalBoundingBox()
say(f"stand {bb.XLength:.1f} x {bb.YLength:.1f} x {bb.ZLength:.1f} mm, {stand.Volume / 1000:.1f} cm3")
say(f"RESULT {'FAIL' if failures else 'OK'} {len(failures)}")
if App.GuiUp:
    os._exit(1 if failures else 0)    # a GUI run: quit without waiting for the event loop
sys.exit(1 if failures else 0)
