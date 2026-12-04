# Diagnostic: where does stand.stl intersect itself? Meshes the saved stand at a few settings and prints the
# self-intersection locations (the faces nearest them). Writes ~/Documents/cyd-media-remote/meshdiag.txt.
import os
import FreeCAD as App
import Part
import Mesh
import MeshPart

OUT = os.path.expanduser("~/Documents/cyd-media-remote")
lines = []
doc = App.openDocument(os.path.join(OUT, "stand.FCStd"))
sh = doc.getObject("Stand").Shape
for lin, ang in ((0.02, 0.1), (0.05, 0.2), (0.01, 0.05)):
    m = MeshPart.meshFromShape(Shape=sh, LinearDeflection=lin, AngularDeflection=ang)
    si = m.getSelfIntersections() if m.hasSelfIntersections() else []
    lines.append(f"lin {lin} ang {ang}: facets {m.CountFacets}, self-intersections {len(si)}")
    pts = []
    for item in si[:400]:
        # entries: (facet a, facet b, point1, point2)
        p = item[2] if len(item) > 2 else None
        if p is not None:
            pts.append(App.Vector(p))
    seen = []
    for p in pts:
        if all((p - q).Length > 1.0 for q in seen):
            seen.append(p)
    for p in seen[:12]:
        near = sorted(((sh.Faces[i].distToShape(Part.Vertex(p))[0], i) for i in range(len(sh.Faces))))[:3]
        desc = ", ".join(f"F{i} {type(sh.Faces[i].Surface).__name__} {sh.Faces[i].Area:.2f}mm2 d={d:.3f}" for d, i in near)
        lines.append(f"  at ({p.x:.2f}, {p.y:.2f}, {p.z:.2f}): {desc}")
with open(os.path.join(OUT, "meshdiag.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
