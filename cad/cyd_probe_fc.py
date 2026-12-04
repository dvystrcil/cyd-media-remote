# Probe LCDwiki's ES3C28P STEP: solids, sizes, and where the PCB and its 4 mounting holes are, so the assembly can
# place it. Writes ~/Documents/cyd-media-remote/cyd-probe.txt.
import os
import FreeCAD as App
import Part

OUT = os.path.expanduser("~/Documents/cyd-media-remote")
lines = []
sh = Part.read(os.path.join(OUT, "vendor/ES3C28P_3D.step"))
bb = sh.BoundBox
lines.append(f"compound: {len(sh.Solids)} solids, bbox X {bb.XMin:.2f}..{bb.XMax:.2f} Y {bb.YMin:.2f}..{bb.YMax:.2f} "
             f"Z {bb.ZMin:.2f}..{bb.ZMax:.2f}")
for i, s in enumerate(sorted(sh.Solids, key=lambda s: -s.Volume)[:15]):
    b = s.BoundBox
    lines.append(f"  solid vol {s.Volume:9.1f}  X {b.XMin:7.2f}..{b.XMax:7.2f}  Y {b.YMin:7.2f}..{b.YMax:7.2f}  "
                 f"Z {b.ZMin:7.2f}..{b.ZMax:7.2f}")
# mounting holes: cylindrical faces of radius ~1.6 in any solid
holes = []
for s in sh.Solids:
    for f in s.Faces:
        if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - 1.6) < 0.15:
            c = f.Surface.Center
            a = f.Surface.Axis
            key = (round(c.x, 1), round(c.y, 1))
            holes.append((round(c.x, 2), round(c.y, 2), round(c.z, 2), round(f.Surface.Radius, 2),
                          (round(a.x, 2), round(a.y, 2), round(a.z, 2))))
lines.append(f"radius-1.6 cylinders: {len(holes)}")
for h in sorted(set(holes))[:20]:
    lines.append(f"  {h}")
with open(os.path.join(OUT, "cyd-probe.txt"), "w") as f:
    f.write("\n".join(lines) + "\n")
