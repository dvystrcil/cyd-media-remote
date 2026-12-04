# GUI pass, run once (no window):  heavy-run.sh xvfb-run -a $APP $PWD/cad/cyd_colours_fc.py
# Reads the colours of LCDwiki's ES3C28P STEP (vendor/ES3C28P_3D.step) and writes each solid's colour to
# vendor/ES3C28P_colours.json, so the headless stand_fc.py can colour the CYD without a GUI.
# Only ImportGui keeps a STEP's colours (Import.insert / Part.read drop them; vt350 LESSONS.md, lite-75): it gives each
# imported object a per-face ShapeAppearance, in the order of Shape.Faces. A solid takes its most common face colour
# (its first face is often a different trim colour). Solids are keyed by centre of mass and volume, which Part.read
# reproduces, so the order of the solids doesn't matter.
import json
import os
import traceback
from collections import Counter

import FreeCAD as App

OUT = os.path.expanduser("~/Documents/cyd-media-remote")
STEP = os.path.join(OUT, "vendor/ES3C28P_3D.step")
DST = os.path.join(OUT, "vendor/ES3C28P_colours.json")
LOG = os.path.join(OUT, "cyd-colours-log.txt")
log = []


def say(m):
    log.append(m)
    with open(LOG, "w") as f:
        f.write("\n".join(log) + "\n")


try:
    say(f"GuiUp={App.GuiUp}")
    import ImportGui
    doc = App.newDocument("cyd_colours")
    ImportGui.insert(STEP, doc.Name)
    App.Gui.updateGui()
    key = lambda m: tuple(round(c, 3) for c in m.DiffuseColor[:3])
    # The import is a tree: containers repeat their children's solids. Each object gives either one appearance per
    # face or one for the whole object. A solid seen in several objects takes the most specific one (fewest solids).
    best = {}          # (vol, com) -> (nsolids of the object, row)
    nfaces = 0
    for o in doc.Objects:
        if not hasattr(o, "Shape") or o.Shape.isNull() or not o.Shape.Solids:
            continue
        try:
            looks = list(o.ViewObject.ShapeAppearance)
        except Exception as e:
            continue
        S = o.Shape
        if len(looks) not in (1, len(S.Faces)):
            say(f"  {o.Label}: {len(looks)} appearances for {len(S.Faces)} faces: skipped")
            continue
        g = o.getGlobalPlacement()
        hs = {}
        for k, f in enumerate(S.Faces):
            hs.setdefault(f.hashCode(), []).append(k)
        for x in S.Solids:
            if len(looks) == 1:
                top = key(looks[0])
            else:
                ks = [next((k for k in hs.get(f.hashCode(), []) if S.Faces[k].isSame(f)), None) for f in x.Faces]
                ks = [k for k in ks if k is not None]
                if not ks:
                    continue
                top = Counter(key(looks[k]) for k in ks).most_common(1)[0][0]
            # o.Shape is already placed in the document (a container's shape includes its children's placement);
            # getGlobalPlacement adds the parents' placements, which the import leaves at identity: log if not
            com = x.CenterOfMass
            k_ = (round(x.Volume, 1), round(com.x, 2), round(com.y, 2), round(com.z, 2))
            row = {"com": [round(com.x, 3), round(com.y, 3), round(com.z, 3)], "vol": round(x.Volume, 2),
                   "rgb": list(top), "label": o.Label}
            if k_ not in best or len(S.Solids) < best[k_][0]:
                best[k_] = (len(S.Solids), row)
        nfaces += len(S.Faces)
        if not g.isIdentity():
            say(f"  note: {o.Label} has a non-identity global placement {g}")
    rows = [r for _, r in best.values()]
    by_label = Counter((r["label"].rstrip("0123456789"), tuple(r["rgb"])) for r in rows)
    say("label/colour counts: " + "; ".join(f"{l} {c}: {n}" for (l, c), n in by_label.most_common(40)))
    with open(DST, "w") as f:
        json.dump({"_doc": "per-solid colours of vendor/ES3C28P_3D.step, from cad/cyd_colours_fc.py (ImportGui)",
                   "solids": rows}, f)
    say(f"wrote {len(rows)} solids ({nfaces} faces); colours: {Counter(tuple(r['rgb']) for r in rows).most_common()}")
    say("RESULT OK")
except Exception:
    say(traceback.format_exc())
    say("RESULT FAIL")
finally:
    os._exit(0)   # a GUI run: quit without waiting for the event loop
