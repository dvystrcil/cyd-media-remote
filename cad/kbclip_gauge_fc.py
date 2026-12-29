# Fit gauge for the keyboard-edge clip of the CYD Media Remote keyboard mount: three 6 mm slices of the clip's
# profile, each with a different grip, to push onto the keyboard before the full mount is printed.
#
# Run (FreeCAD 1.x):  ~/.claude/scripts/heavy-run.sh $APP freecadcmd $PWD/cad/kbclip_gauge_fc.py
# Writes kbclip-gauge.stl and kbclip-gauge-report.txt to ~/Documents/cyd-media-remote (STAND_OUT); exits non-zero if a
# check fails. Uses Print Preflight 0.8.0 or newer (PRINT_PREFLIGHT, default ~/Code/fc-print-preflight).
#
# Keyboard (Microsoft Natural Ergonomic 4000 v1), the back edge behind PrtScn/ScrLk, owner's measurements 2026-12-04:
#   15.63 mm thick (callipers), measured 12 mm in from the back edge; the back edge has a gap under it (card test);
#   the Calculator button starts ~15 mm in from the back edge (top-down photo with a steel rule), so the top jaw stops at 12.
#   The top and bottom fillets on the edge were NOT measured: the clip's inside corners are near-square (R0.8), which
#   clears any fillet; the jaws grip only the flat faces, with a round bump near each tip.
#
# Leg (added 2026-12-04, owner): the back wall carries on down to a foot 0.5 mm short of the desk (desk to keyboard TOP
# 32.42, owner, so its underside is 32.42 - 15.63 = 16.79 up), with two snap-in cable channels side by side under the
# bottom jaw, mouths down, for the keyboard's USB cable and the remote's (3.34-3.5 mm, owner).
#
# Gauges, left to right in print: 1, 2, 3 notches on the back = gap between the bumps 15.0, 14.8, 14.6 mm
# (0.63 / 0.83 / 1.03 mm squeeze on 15.63). Round 1 (15.1 / 15.3 / 15.5) was loose on all three, "but not by much". Printed flat, the profile on the bed: the C flexes along its layers.
import math
import os
import sys
import traceback

import FreeCAD as App
import Part
import Mesh

sys.path.insert(0, os.environ.get("PRINT_PREFLIGHT", os.path.expanduser("~/Code/fc-print-preflight")))

V = App.Vector
UP = V(0, 0, 1)
OUT = os.environ.get("STAND_OUT", os.path.expanduser("~/Documents/cyd-media-remote"))
os.makedirs(OUT, exist_ok=True)

# ---- parameters (mm). Gauge frame: X into the keyboard from its back edge, Y up (in use), Z = slice thickness ----
KB_T = 15.63        # keyboard thickness at the grip
CLEAR = 0.3         # each jaw face clear of the keyboard, away from the bumps
WALL = 4.0          # back wall behind the keyboard's back edge, carried down as the leg
JAW_T = 2.2         # jaw thickness (the bottom jaw goes under the keyboard: keep it thin)
TOP_REACH = 12.0    # top jaw, from the back edge (Calculator button at ~15)
BOT_REACH = 11.0    # past the second cable ring (to 10.4), so the ring meets the jaw's flat, not its rounded tip
BUMP_X = 8.0        # both bumps here, opposite each other
BUMP_R = 1.5
INNER_R = 0.8       # inside corners at the back
OUTER_R = 2.0       # outside corners of the back wall
DESK_TO_TOP = 32.42 # desk to the keyboard's TOP at the back edge (owner, 2026-12-04; round 1 took it as the underside)
DESK_GAP = DESK_TO_TOP - KB_T   # desk to the keyboard's underside: 16.79
FOOT_CLEAR = 0.5    # the foot stops this short of the desk: it bears only when the screen is pressed, never lifts the keyboard
FOOT_T = 3.0
FOOT_BACK = 10.0    # foot reaches back from the leg: the lever against a tap pushing the screen back
CABLE_D = 3.5       # keyboard USB and the remote's USB-C cable: 3.34-3.5 (owner, callipers)
CH_BORE = 3.7       # channel bore, clear of the cable
CH_MOUTH = 2.9      # mouth: the cable (3.34 min) snaps past it
CH_WALL = 1.4
CH_X = CH_BORE / 2 + 0.2           # bore 0.2 off the leg's inside face; the ring merges into the leg
CH_R = CH_BORE / 2 + CH_WALL
CH_Y = -CLEAR - JAW_T - CH_R + 0.4  # channel centres: the rings hang 0.4 into the bottom jaw's underside
CH_XS = [CH_X, CH_X + CH_BORE + CH_WALL]   # side by side, one wall between the bores; running left-right along the keyboard
SLICE = 6.0
GAPS = [15.0, 14.8, 14.6]
PITCH = 32.0        # gauges side by side along X in print

failures = []
REPORT = os.path.join(OUT, "kbclip-gauge-report.txt")
open(REPORT, "w").close()


def say(msg):
    print(msg)
    with open(REPORT, "a") as f:
        f.write(msg + "\n")


def check(ok, msg):
    say(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        failures.append(msg)


def box(x0, x1, y0, y1):
    return Part.makeBox(x1 - x0, y1 - y0, SLICE, V(x0, y0, 0))


def fillet_at(c, pts, r):
    """Round the edges along Z that pass through the (x, y) points in pts."""
    es = [e for e in c.Edges if e.BoundBox.ZLength > SLICE - 1e-6 and e.BoundBox.XLength < 1e-6 and e.BoundBox.YLength < 1e-6
          and any(abs(e.BoundBox.XMin - x) < 1e-6 and abs(e.BoundBox.YMin - y) < 1e-6 for x, y in pts)]
    assert len(es) == len(pts), (r, len(es), pts)
    return c.makeFillet(r, es)


def gauge(gap, notches):
    yt = KB_T + CLEAR            # top jaw's inner face
    yb = -CLEAR                  # bottom jaw's inner face
    F = -DESK_GAP + FOOT_CLEAR   # foot's underside
    jr = JAW_T / 2 - 0.05
    corners = [  # outline, counter-clockwise, and the radius each corner gets
        ((-WALL, yt + JAW_T), OUTER_R), ((-WALL, F + FOOT_T), 2.0), ((-WALL - FOOT_BACK, F + FOOT_T), 1.5),
        ((-WALL - FOOT_BACK, F), 1.0), ((0, F), 1.0), ((0, yb - JAW_T), 1.0), ((BOT_REACH, yb - JAW_T), jr),
        ((BOT_REACH, yb), jr), ((0, yb), INNER_R), ((0, yt), INNER_R), ((TOP_REACH, yt), jr), ((TOP_REACH, yt + JAW_T), jr)]
    pts = [V(x, y, 0) for (x, y), r in corners]
    c = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, SLICE))
    for r in sorted({r for _, r in corners}):
        c = fillet_at(c, [xy for xy, rr in corners if rr == r], r)
    # bumps: each protrudes p from its jaw face, so the gap between them is `gap`
    p = (yt - yb - gap) / 2
    for yc in (yt + BUMP_R - p, yb - BUMP_R + p):
        c = c.fuse(Part.makeCylinder(BUMP_R, SLICE, V(BUMP_X, yc, 0), UP))
    # cable channels under the bottom jaw, beside the leg: rings, mouths facing down, narrower than the cable
    for xc in CH_XS:
        c = c.fuse(Part.makeCylinder(CH_R, SLICE, V(xc, CH_Y, 0), UP))
    # fill from the first ring's centre to the last ring's outer edge, up into the jaw: no notch between the rings, and
    # the last ring meets the jaw square (a ring meeting the jaw face at a shallow angle meshed self-intersecting, round 2)
    c = c.fuse(box(CH_XS[0], CH_XS[-1] + CH_R, CH_Y, -CLEAR - JAW_T + 0.1))
    for xc in CH_XS:
        c = c.cut(Part.makeCylinder(CH_BORE / 2, SLICE + 2, V(xc, CH_Y, -1), UP))
        c = c.cut(Part.makeBox(CH_MOUTH, CH_BORE, SLICE + 2, V(xc - CH_MOUTH / 2, CH_Y - CH_BORE, -1)))
    c = c.removeSplitter()
    # ID notches across the back face, near the top
    for i in range(notches):
        y = yt + JAW_T - OUTER_R - 1.5 - i * 2.2
        tri = Part.makePolygon([V(-WALL - 0.1, y - 0.6, -1), V(-WALL + 0.7, y, -1), V(-WALL - 0.1, y + 0.6, -1), V(-WALL - 0.1, y - 0.6, -1)])
        c = c.cut(Part.Face(tri).extrude(V(0, 0, SLICE + 2)))
    return c, p


try:
    from print_preflight.chain import floating, meshcheck, printchamfer as pc
    import MeshPart

    parts = []
    for i, gap in enumerate(GAPS):
        g, p = gauge(gap, i + 1)
        check(g.isValid() and len(g.Solids) == 1, f"gauge {i + 1}: one valid solid ({g.Volume:.0f} mm3)")
        # measure the gap on the solid: a line across the bumps at mid-slice
        sec = g.section(Part.makeLine(V(BUMP_X, -20, SLICE / 2), V(BUMP_X, 40, SLICE / 2)))
        ys = sorted(v.Point.y for v in sec.Vertexes)
        inside = [y for y in ys if 0 < y < KB_T]
        got = (max(inside) - min(inside)) if len(inside) == 2 else None
        check(got is not None and abs(got - gap) < 0.01, f"gauge {i + 1}: gap between bumps {got} (want {gap}, squeeze {KB_T - gap:.2f})")
        for xc in CH_XS:
            sec = g.section(Part.makeLine(V(xc - 5, CH_Y, SLICE / 2), V(xc + 5, CH_Y, SLICE / 2)))
            bore = sorted(v.Point.x for v in sec.Vertexes if abs(v.Point.x - xc) < CH_BORE / 2 + 0.01)
            ym = CH_Y - CH_BORE / 2 - CH_WALL / 2
            sec = g.section(Part.makeLine(V(xc - 5, ym, SLICE / 2), V(xc + 5, ym, SLICE / 2)))
            mouth = sorted(v.Point.x for v in sec.Vertexes if abs(v.Point.x - xc) < CH_BORE / 2)
            bw = bore[-1] - bore[0] if len(bore) >= 2 else None
            mw = mouth[-1] - mouth[0] if len(mouth) == 2 else None
            check(bw and abs(bw - CH_BORE) < 0.01 and mw and abs(mw - CH_MOUTH) < 0.01 and mw < CABLE_D - 0.4,
                  f"gauge {i + 1}: channel at x={xc:.2f}, y={CH_Y:.2f}: bore {bw} (cable <= {CABLE_D}), mouth {mw}")
        foot = g.BoundBox.YMin
        check(abs(foot - (-DESK_GAP + FOOT_CLEAR)) < 0.01, f"gauge {i + 1}: foot {DESK_GAP + foot:.2f} mm above the desk (keyboard underside {DESK_GAP:.2f} up)")
        ring_low = CH_Y - CH_R
        foot_top = -DESK_GAP + FOOT_CLEAR + FOOT_T
        check(ring_low - foot_top > 3.0, f"gauge {i + 1}: {ring_low - foot_top:.1f} mm between the channels and the foot (room to push a cable up in)")
        g.translate(V(i * PITCH, 0, 0))
        parts.append(g)

    sh = Part.makeCompound(parts)
    out = []
    for s in sh.Solids:
        # the bumps keep square edges: a 0.5 chamfer where a bump's arc meets its jaw face is a sliver that meshed
        # self-intersecting (round 2, gauge 2 at x 9.2 y 16.1), and an uncut bump grips at its full height
        is_bump = lambda e: isinstance(e.Curve, Part.Circle) and abs(e.Curve.Radius - BUMP_R) < 1e-6
        ch, info = pc.chamfer(s, UP, 0.5, 1.0, 0.2, leave=is_bump)
        check(ch.isValid() and abs(ch.BoundBox.ZMin) < 1e-6, f"print chamfers ({info['bottom']} bottom, {info['top']} top, failed {info.get('failed')})")
        out.append(ch)
    sh = Part.makeCompound(out)
    check(sh.BoundBox.ZMin > -1e-6, f"nothing below the bed (zmin {sh.BoundBox.ZMin:.3f})")
    say(f"footprint {sh.BoundBox.XLength:.1f} x {sh.BoundBox.YLength:.1f} x {sh.BoundBox.ZLength:.1f} mm")

    stl = os.path.join(OUT, "kbclip-gauge.stl")
    MeshPart.meshFromShape(Shape=sh, LinearDeflection=0.05, AngularDeflection=0.2).write(stl)
    m = Mesh.Mesh(stl)
    check(not m.hasNonManifolds() and not m.hasSelfIntersections(), f"STL manifold, not self-intersecting ({meshcheck.report_text(meshcheck.mesh_report(m))})")
    if m.hasSelfIntersections():
        for f in meshcheck.folded_faces(sh):
            say(f"  folded face: {f}")
    fl = floating.floating_starts(*floating.stl_triangles(stl), tol=0.01)
    check(not fl, f"no region starts in mid-air ({fl})")
    hang = floating.hanging_edges(sh, 0.0)
    check(not hang, f"no edge hung between two supports ({hang})")
except Exception:
    say(traceback.format_exc())
    failures.append("exception")

say("FAIL" if failures else "OK")
os._exit(1 if failures else 0)
