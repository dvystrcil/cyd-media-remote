# The CYD's mounting plate, shared by the desk stand (stand_fc.py) and the keyboard mount (kbmount_fc.py): a 4 mm plate
# with four standoffs for the board, two gable windows behind it, and the chins under the standoffs. Built upright in the
# plate frame (X across, Z up, front face at Y=0, back face at Y=PLATE_T); each part leans it back TILT with its own
# lean(), which also lifts it onto whatever it stands on. Imported by FreeCAD scripts: needs FreeCAD's Part.
#
# Board (LCDwiki ES3C28P outline drawing, Datasheet/ES3C28P_ES2N28P_Specification_V1.0.pdf p13):
#   PCB 86 x 50 mm, 1.6 mm thick; 4 x M3 holes (dia 3.2) on 78 x 42 mm, 4 mm in from each edge;
#   back-side parts up to 4.7 mm tall; BOOT/RESET buttons and the SD slot are on the back.
# Hardware: 4 x M3 x 12 button-head screws, heads on the board's front, 4 x M3 hex nuts in pockets on the plate's back.
import math

import FreeCAD as App
import Part

V = App.Vector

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
WINDOW_BAR = 6.0       # frame bar width left around the windows behind the board, and between them
ROOF_DEG = 50.0        # roofs over openings (windows, nut pockets) slope this steep in the plate's frame; leaning the
                       # plate back 15 deg leaves their undersides ~38 deg from vertical in print (limit 45)
WINDOW_CUT_DEG = 55.0  # windows are cut through the plate this far below horizontal (in print), not along the plate's
                       # normal (15 deg): the gable's ridge follows the cut, and at 15 deg Orca supported it
CHIN_DEG = 60.0        # a standoff chin's underside, from horizontal (Orca's support threshold is 45: keep clear of it)
APEX_CAP = 5.0         # top of each window cut back to its point after the cast (the cast's blend makes it an arch)

PLATE_W = PCB_W + 2 * MARGIN
PLATE_H = PCB_H + BOTTOM_LIFT + MARGIN

x0 = MARGIN + (PCB_W - HOLE_DX) / 2
z0 = BOTTOM_LIFT + (PCB_H - HOLE_DY) / 2
holes = [(x0, z0), (x0 + HOLE_DX, z0), (x0, z0 + HOLE_DY), (x0 + HOLE_DX, z0 + HOLE_DY)]

win_x0 = x0 + STANDOFF_D / 2 + WINDOW_BAR
win_x1 = x0 + HOLE_DX - STANDOFF_D / 2 - WINDOW_BAR
win_w = (win_x1 - win_x0 - WINDOW_BAR) / 2
window_xs = (win_x0, win_x1 - win_w)


def hex_prism(hx, hz, af, y_from, depth, roof=False):
    """Hex with flats on the sides (+Z up in the plate frame), from y_from toward -Y. roof: its two upper sides
    (30 deg, too flat to print) replaced by a ROOF_DEG point; the side flats still stop the nut turning."""
    r = af / math.sqrt(3)
    pts = [V(hx + r * math.cos(math.radians(a)), y_from, hz + r * math.sin(math.radians(a))) for a in range(30, 390, 60)]
    if roof:
        pts[1] = V(hx, y_from, hz + r / 2 + r * math.cos(math.radians(30)) * math.tan(math.radians(ROOF_DEG)))
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, -depth, 0))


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


def plate():
    """The upright plate: outline with rounded top corners, two gable windows, four standoffs."""
    p = Part.makeBox(PLATE_W, PLATE_T, PLATE_H)
    # the outline's top corners, rounded while the plate is still a plain prism (LESSONS: outline corners first)
    top_corners = [e for e in p.Edges if e.BoundBox.ZMin > PLATE_H - 1e-6 and e.BoundBox.YLength > PLATE_T - 1e-6
                   and (e.BoundBox.XMax < 1e-6 or e.BoundBox.XMin > PLATE_W - 1e-6)]
    assert len(top_corners) == 2, top_corners
    p = p.makeFillet(PLATE_CORNER_R, top_corners)
    # two windows behind the board (BOOT/RESET and the SD card stay reachable), a bar between them, each with a pointed
    # top: one flat-topped 60 mm window was a 60 mm bridge in print
    for xa in window_xs:
        p = p.cut(gable_window(xa, xa + win_w, WINDOW_BAR, PLATE_H - WINDOW_BAR))
    for hx, hz in holes:
        p = p.fuse(Part.makeCylinder(STANDOFF_D / 2, STANDOFF_H, V(hx, 0, hz), V(0, -1, 0)))
    return p.removeSplitter()


def chins(lean):
    """Each standoff juts STANDOFF_H out of the leaning plate, so its underside hung in the air: a chin under it, as
    wide as the standoff, with a CHIN_DEG underside from the standoff's front-bottom point back to the plate. lean: the
    part's plate frame -> model frame (model +Z up = print up)."""
    out = []
    for hx, hz in holes:
        r = STANDOFF_D / 2
        body = Part.makeCylinder(r, STANDOFF_H + PLATE_T / 2, V(hx, PLATE_T / 2, hz), V(0, -1, 0)).fuse(
            Part.makeBox(2 * r, STANDOFF_H + PLATE_T / 2, 25, V(hx - r, -STANDOFF_H, hz - 25)))
        body = lean(body)
        P = lean(Part.Vertex(V(hx, -STANDOFF_H, hz - r))).Point
        below = Part.makeBox(300, 300, 300, V(-150, -150, -300))
        below.rotate(V(0, 0, 0), V(1, 0, 0), -CHIN_DEG)  # top face's normal -> (0, sin, cos): sloping down toward the back
        below.translate(P)
        out.append(body.cut(below).common(Part.makeBox(PLATE_W, 200, 200, V(0, -100, 0))))
    return out


def apex_caps():
    """The top APEX_CAP of each window (upright plate frame): cut after the cast, so the cast's inside blend, which
    rounds each apex into an arch whose top prints as a bridge, goes back to a point; the other corner blends stay."""
    out = []
    for xa in window_xs:
        w = gable_window(xa, xa + win_w, WINDOW_BAR, PLATE_H - WINDOW_BAR)
        # the cut slopes down through the plate (the apex sits 3.4 mm lower on the back face): take 5 mm more to cover it
        out.append(w.common(Part.makeBox(PLATE_W, 20, APEX_CAP + 6, V(0, -10, PLATE_H - WINDOW_BAR - APEX_CAP - 5))))
    return out


def pcb():
    """The board as a plain box, upright plate frame."""
    return Part.makeBox(PCB_W, PCB_T, PCB_H, V(MARGIN, -STANDOFF_H - PCB_T, BOTTOM_LIFT))


def nut_pockets():
    return [hex_prism(hx, hz, NUT_AF + NUT_CLEAR, PLATE_T, NUT_DEPTH, roof=True) for hx, hz in holes]


def nut_bodies():
    return [hex_prism(hx, hz, NUT_AF, PLATE_T - NUT_DEPTH + NUT_T, NUT_T) for hx, hz in holes]


# ---- licence -----------------------------------------------------------------------------------------------------
# The models (cad/, and every file these scripts write) are CC BY-NC 4.0, the owner's Printables licence (2026-12-05);
# REUSE.toml says the same for the repo. FreeCAD keeps a document's licence in its own License / LicenseURL properties
# ("All rights reserved" by default): set them on every document a script saves, so the file says its terms wherever
# it goes, and fc-viewer / fc-gallery show them. A vendor's model inside keeps its own terms on its own object.
LICENSE = "CC-BY-NC-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
AUTHOR = "dvystrcil"
CYD_STEP_LICENSE = ("LCDwiki ES3C28P 3D model (lcdwiki.com): redistribution terms not stated",
                    "https://www.lcdwiki.com/res/ES3C28P/ES3C28P_3D.zip")


def licence(doc):
    """Our licence on a document, before it is saved."""
    doc.License = LICENSE
    doc.LicenseURL = LICENSE_URL
    doc.CreatedBy = AUTHOR


def vendor_licence(obj, terms=CYD_STEP_LICENSE):
    """A third-party model's own terms on its object (fc-viewer lists it under 'Under their own terms')."""
    for name, value in (("License", terms[0]), ("LicenseURL", terms[1])):
        if name not in obj.PropertiesList:
            obj.addProperty("App::PropertyString", name, "Licence", "this part's own licence, not the model's")
        setattr(obj, name, value)
