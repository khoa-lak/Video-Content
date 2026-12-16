"""
Extract all 9 modules of ScopeX-Grantry.FCStd into world-space BREP files
plus real CAD feature geometry (principal extrusion axis, real planar OuterWire,
inner pocket wires, and cylindrical hole/bore coordinates) for multi-step
Extrude + Boss + Pocket + Drill symbolic CAD modeling.
"""
import os
import json
import math
import FreeCAD
import Part

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FCSTD_PATH = os.path.join(PROJECT_DIR, "ScopeX-Grantry.FCStd")
OUT_DIR = r"C:\Users\KhoaAnh\.gemini\antigravity\brain\210b2b7e-8887-4035-b905-f892c6f253a9\scratch\all_parts_cache"
os.makedirs(OUT_DIR, exist_ok=True)

ALL_MODULES = [
    "SXG_Frame",
    "SXG_YLinear",
    "SXG_XLinear",
    "SXG_TableSample",
    "SXG_ZLinear",
    "SXG_LED",
    "SXG_Lens",
    "SXG_Elec",
    "SXG_Shell",
]


def collect_solids_world(obj, parent_pl=FreeCAD.Placement()):
    shapes = []
    t = obj.TypeId
    if t in ("App::Origin", "App::Line", "App::Plane", "App::Point"):
        return shapes
    if t == "App::Part":
        world_pl = parent_pl.multiply(obj.Placement)
        for ch in obj.Group:
            shapes.extend(collect_solids_world(ch, world_pl))
    elif hasattr(obj, "Shape") and not obj.Shape.isNull():
        sh = obj.Shape.copy()
        if not parent_pl.isIdentity():
            sh.transformShape(parent_pl.toMatrix(), True)
        shapes.append((obj.Name, obj.Label, sh))
    return shapes


def choose_principal_axis(bb):
    dims = [("X", bb.XLength), ("Y", bb.YLength), ("Z", bb.ZLength)]
    dims_sorted = sorted(dims, key=lambda x: x[1])
    smallest_axis, smallest_val = dims_sorted[0]
    mid_axis, mid_val = dims_sorted[1]
    largest_axis, largest_val = dims_sorted[2]

    # Long bar / shaft / rail / column -> extrude along longest axis
    if largest_val > 2.4 * mid_val and mid_val > 0:
        return largest_axis
    # Plate / sheet / gear / blade / shell panel -> extrude along thinnest axis
    if mid_val > 1.6 * smallest_val:
        return smallest_axis
    return "Z"


def axis_vec(ax):
    if ax == "X":
        return FreeCAD.Vector(1, 0, 0)
    if ax == "Y":
        return FreeCAD.Vector(0, 1, 0)
    return FreeCAD.Vector(0, 0, 1)


def extract_feature_data(sh, bb, part_id):
    ax = choose_principal_axis(bb)
    avec = axis_vec(ax)

    # 1. Extract circular holes/bores aligned with any major axis (prioritizing principal axis)
    holes = []
    if len(sh.Edges) <= 2500:
        for e in sh.Edges:
            try:
                c = e.Curve
                if isinstance(c, Part.Circle):
                    r = float(c.Radius)
                    if 0.7 <= r <= 65.0:
                        cent = c.Center
                        cax = c.Axis
                        align = abs(cax.dot(avec))
                        # Deduplicate concentric circles close together
                        dup = False
                        for h in holes:
                            dist_2d = math.hypot(
                                (cent.x - h["cx"]) if ax != "X" else (cent.y - h["cy"]),
                                (cent.y - h["cy"]) if ax == "Z" else (cent.z - h["cz"]),
                            )
                            if abs(r - h["r"]) < 0.35 and dist_2d < 1.0 and abs(align - h["align"]) < 0.2:
                                dup = True
                                break
                        if not dup:
                            holes.append({
                                "cx": round(cent.x, 3),
                                "cy": round(cent.y, 3),
                                "cz": round(cent.z, 3),
                                "ax": round(cax.x, 3),
                                "ay": round(cax.y, 3),
                                "az": round(cax.z, 3),
                                "r": round(r, 3),
                                "align": round(align, 3),
                            })
            except Exception:
                pass

    # Prefer holes aligned with principal axis, largest/most distinct up to 14
    aligned_holes = [h for h in holes if h["align"] > 0.88]
    use_holes = aligned_holes if len(aligned_holes) >= 1 else holes
    use_holes.sort(key=lambda h: h["r"], reverse=True)
    use_holes = use_holes[:14]

    # 2. Try extracting real largest planar OuterWire & InnerWires perpendicular to principal axis
    outer_wire_path = None
    inner_wires_path = None
    if len(sh.Faces) <= 900:
        best_face = None
        best_area = 0.0
        for f in sh.Faces:
            try:
                if isinstance(f.Surface, Part.Plane):
                    n = f.Surface.Axis
                    if abs(n.dot(avec)) > 0.92:
                        ow = f.OuterWire
                        area = Part.Face(ow).Area
                        if area > best_area:
                            best_area = area
                            best_face = f
            except Exception:
                pass

        if best_face is not None and best_area > 12.0:
            try:
                ow = best_face.OuterWire
                ow_file = os.path.join(OUT_DIR, f"{part_id}_outer.brep")
                ow.exportBrep(ow_file)
                outer_wire_path = ow_file

                inners = [w for w in best_face.Wires if not w.isSame(ow)]
                if inners:
                    iw_comp = Part.makeCompound(inners[:16])
                    iw_file = os.path.join(OUT_DIR, f"{part_id}_inner.brep")
                    iw_comp.exportBrep(iw_file)
                    inner_wires_path = iw_file
            except Exception:
                pass

    return {
        "principal_axis": ax,
        "holes": use_holes,
        "outer_wire": outer_wire_path,
        "inner_wires": inner_wires_path,
    }


doc = FreeCAD.openDocument(FCSTD_PATH)
root_part = doc.getObject("ScopeX_Grantry")
root_pl = root_part.Placement if root_part else FreeCAD.Placement()

all_manifest = []

for mod_idx, mod_name in enumerate(ALL_MODULES):
    mod = doc.getObject(mod_name)
    if not mod:
        print("WARNING: missing module", mod_name)
        continue
    mod_pl = root_pl.multiply(mod.Placement)
    mod_count = 0
    for idx, ch in enumerate(mod.Group):
        if ch.TypeId in ("App::Origin", "App::Line", "App::Plane", "App::Point"):
            continue
        sub_shapes = collect_solids_world(ch, mod_pl)
        if not sub_shapes:
            continue

        # Always wrap in makeCompound so top-level Placement is guaranteed Identity (0,0,0) in world space!
        comp_shape = Part.makeCompound([s[2] for s in sub_shapes])
        bb = comp_shape.BoundBox
        if not bb.isValid():
            continue

        part_id = f"M{mod_idx:02d}_{mod_name}_{idx:02d}"
        brep_path = os.path.join(OUT_DIR, f"{part_id}.brep")
        comp_shape.exportBrep(brep_path)

        # Extract CAD features for single/manageable custom parts (skip 300-pin Raspberry Pi compound)
        if len(sub_shapes) <= 6:
            feat = extract_feature_data(comp_shape, bb, part_id)
        else:
            feat = {
                "principal_axis": choose_principal_axis(bb),
                "holes": [],
                "outer_wire": None,
                "inner_wires": None,
            }

        all_manifest.append({
            "id": part_id,
            "module_index": mod_idx,
            "module": mod_name,
            "module_label": mod.Label,
            "orig_name": ch.Name,
            "label": ch.Label,
            "brep": brep_path,
            "sub_count": len(sub_shapes),
            "bbox": {
                "xmin": round(bb.XMin, 3), "xmax": round(bb.XMax, 3),
                "ymin": round(bb.YMin, 3), "ymax": round(bb.YMax, 3),
                "zmin": round(bb.ZMin, 3), "zmax": round(bb.ZMax, 3),
                "xlen": round(bb.XLength, 3), "ylen": round(bb.YLength, 3), "zlen": round(bb.ZLength, 3),
                "cx": round(bb.Center.x, 3), "cy": round(bb.Center.y, 3), "cz": round(bb.Center.z, 3),
                "diag": round(bb.DiagonalLength, 3),
            },
            "features": feat,
        })
        mod_count += 1
    print(f"Module [{mod_idx}] {mod_name} ({mod.Label}): exported {mod_count} logical parts", flush=True)

manifest_path = os.path.join(OUT_DIR, "all_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(all_manifest, f, indent=2, ensure_ascii=False)

print(f"ALL DONE: {len(all_manifest)} total logical parts saved to {manifest_path}", flush=True)
