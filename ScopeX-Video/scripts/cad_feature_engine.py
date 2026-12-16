"""
Professional 6-Step Parametric CAD Feature Engine for FreeCAD:
Given any real BREP part and its extracted feature metadata (principal axis,
real planar OuterWire, InnerWires, and cylindrical hole coordinates), builds:
  1. 2D Base Sketch (real outer contour + CAD centerlines)
  2. Primary Pad / Extrude (growing solid blank from real outer contour)
  3. Secondary Boss / Step Extrude (growing hub collar or stepped mounting flange)
  4. Pocket / Slot Cut (glowing amber cutter tool plunging in + boolean pocketed solid)
  5. Multi-Hole Bore & Drill Cut (glowing crimson drill array at real hole coords + boolean drilled solid)
  6. Final Real CAD Part reveal
"""
import os
import math
import FreeCAD
import Part


def axis_vector(ax):
    if ax == "X":
        return FreeCAD.Vector(1, 0, 0)
    if ax == "Y":
        return FreeCAD.Vector(0, 1, 0)
    return FreeCAD.Vector(0, 0, 1)


def axis_bounds(bb, ax):
    if ax == "X":
        return bb["xmin"], bb["xmax"], max(1.0, bb["xlen"])
    if ax == "Y":
        return bb["ymin"], bb["ymax"], max(1.0, bb["ylen"])
    return bb["zmin"], bb["zmax"], max(1.0, bb["zlen"])


def make_datum_frame(bb, ax):
    """Creates a clean 3D datum axis triad + bounding reference frame for Step 1."""
    cx, cy, cz = bb["cx"], bb["cy"], bb["cz"]
    x0, x1 = bb["xmin"], bb["xmax"]
    y0, y1 = bb["ymin"], bb["ymax"]
    z0, z1 = bb["zmin"], bb["zmax"]
    pts = [
        (FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x1, y0, z0)),
        (FreeCAD.Vector(x1, y0, z0), FreeCAD.Vector(x1, y1, z0)),
        (FreeCAD.Vector(x1, y1, z0), FreeCAD.Vector(x0, y1, z0)),
        (FreeCAD.Vector(x0, y1, z0), FreeCAD.Vector(x0, y0, z0)),
        (FreeCAD.Vector(x0, y0, z1), FreeCAD.Vector(x1, y0, z1)),
        (FreeCAD.Vector(x1, y0, z1), FreeCAD.Vector(x1, y1, z1)),
        (FreeCAD.Vector(x1, y1, z1), FreeCAD.Vector(x0, y1, z1)),
        (FreeCAD.Vector(x0, y1, z1), FreeCAD.Vector(x0, y0, z1)),
        (FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x0, y0, z1)),
        (FreeCAD.Vector(x1, y0, z0), FreeCAD.Vector(x1, y0, z1)),
        (FreeCAD.Vector(x1, y1, z0), FreeCAD.Vector(x1, y1, z1)),
        (FreeCAD.Vector(x0, y1, z0), FreeCAD.Vector(x0, y1, z1)),
    ]
    lines = [Part.makeLine(a, b) for a, b in pts]
    pad_x = max(4.0, bb["xlen"] * 0.25)
    pad_y = max(4.0, bb["ylen"] * 0.25)
    pad_z = max(4.0, bb["zlen"] * 0.25)
    lines.append(Part.makeLine(FreeCAD.Vector(x0 - pad_x, cy, cz), FreeCAD.Vector(x1 + pad_x, cy, cz)))
    lines.append(Part.makeLine(FreeCAD.Vector(cx, y0 - pad_y, cz), FreeCAD.Vector(cx, y1 + pad_y, cz)))
    lines.append(Part.makeLine(FreeCAD.Vector(cx, cy, z0 - pad_z), FreeCAD.Vector(cx, cy, z1 + pad_z)))
    return Part.makeCompound(lines)


def make_crosshairs(bb, ax):
    cx, cy, cz = bb["cx"], bb["cy"], bb["cz"]
    xl, yl, zl = bb["xlen"] * 0.62, bb["ylen"] * 0.62, bb["zlen"] * 0.62
    amin, _, _ = axis_bounds(bb, ax)
    lines = []
    if ax == "Z":
        lines.append(Part.makeLine(FreeCAD.Vector(cx - xl, cy, amin), FreeCAD.Vector(cx + xl, cy, amin)))
        lines.append(Part.makeLine(FreeCAD.Vector(cx, cy - yl, amin), FreeCAD.Vector(cx, cy + yl, amin)))
    elif ax == "Y":
        lines.append(Part.makeLine(FreeCAD.Vector(cx - xl, amin, cz), FreeCAD.Vector(cx + xl, amin, cz)))
        lines.append(Part.makeLine(FreeCAD.Vector(cx, amin, cz - zl), FreeCAD.Vector(cx, amin, cz + zl)))
    else:
        lines.append(Part.makeLine(FreeCAD.Vector(amin, cy - yl, cz), FreeCAD.Vector(amin, cy + yl, cz)))
        lines.append(Part.makeLine(FreeCAD.Vector(amin, cy, cz - zl), FreeCAD.Vector(amin, cy, cz + zl)))
    return lines


def make_fallback_wire(bb, ax):
    x0, x1 = bb["xmin"], bb["xmax"]
    y0, y1 = bb["ymin"], bb["ymax"]
    z0, z1 = bb["zmin"], bb["zmax"]
    if ax == "Z":
        pts = [
            FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x1, y0, z0),
            FreeCAD.Vector(x1, y1, z0), FreeCAD.Vector(x0, y1, z0),
            FreeCAD.Vector(x0, y0, z0),
        ]
    elif ax == "Y":
        pts = [
            FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x1, y0, z0),
            FreeCAD.Vector(x1, y0, z1), FreeCAD.Vector(x0, y0, z1),
            FreeCAD.Vector(x0, y0, z0),
        ]
    else:
        pts = [
            FreeCAD.Vector(x0, y0, z0), FreeCAD.Vector(x0, y1, z0),
            FreeCAD.Vector(x0, y1, z1), FreeCAD.Vector(x0, y0, z1),
            FreeCAD.Vector(x0, y0, z0),
        ]
    return Part.makePolygon(pts)


def shift_shape_to_axis_min(sh, bb, ax):
    sbb = sh.BoundBox
    amin, _, _ = axis_bounds(bb, ax)
    out = sh.copy()
    if ax == "X":
        out.translate(FreeCAD.Vector(amin - sbb.XMin, 0, 0))
    elif ax == "Y":
        out.translate(FreeCAD.Vector(0, amin - sbb.YMin, 0))
    else:
        out.translate(FreeCAD.Vector(0, 0, amin - sbb.ZMin))
    return out


def safe_cut(solid_a, cutter_b):
    if cutter_b is None or cutter_b.isNull():
        return solid_a
    try:
        res = solid_a.cut(cutter_b)
        if not res.isNull() and res.BoundBox.isValid() and len(res.Faces) > 0:
            return res
    except Exception:
        pass
    return solid_a


def safe_fuse_compound(shapes):
    valid = [s for s in shapes if s is not None and not s.isNull()]
    if not valid:
        return None
    if len(valid) == 1:
        return valid[0]
    return Part.makeCompound(valid)


def build_part_cad_stages(part_meta):
    """
    Precomputes all parametric 3D shapes & generator lambdas for the 6-step
    professional CAD construction sequence of a single part.
    """
    bb = part_meta["bbox"]
    feat = part_meta["features"]
    ax = feat["principal_axis"]
    avec = axis_vector(ax)
    amin, amax, alen = axis_bounds(bb, ax)

    # 1. Base 2D Outer Wire + Base Face
    base_wire = None
    base_face = None
    ow_path = feat.get("outer_wire")
    if ow_path and os.path.exists(ow_path):
        try:
            w = Part.Shape()
            w.importBrep(ow_path)
            w = shift_shape_to_axis_min(w, bb, ax)
            wires = w.Wires
            if wires:
                base_wire = wires[0]
                f_try = Part.Face(base_wire)
                if not f_try.isNull() and f_try.Area > 2.0:
                    # Validate extrude works cleanly
                    test_ex = f_try.extrude(avec * max(1.0, alen * 0.5))
                    if not test_ex.isNull() and len(test_ex.Solids) > 0:
                        base_face = f_try
        except Exception:
            base_wire = None
            base_face = None

    if base_wire is None:
        base_wire = make_fallback_wire(bb, ax)
    if base_face is None:
        base_face = Part.Face(make_fallback_wire(bb, ax))

    sketch_1_shape = Part.makeCompound([base_wire] + make_crosshairs(bb, ax))

    # 2. Primary Pad / Extrude function
    # Leave room for step/boss if blocky, or extrude 82% -> 100%
    def extrude_primary_fn(p):
        p_clamped = max(0.05, min(1.0, p))
        try:
            return base_face.extrude(avec * max(0.6, alen * p_clamped))
        except Exception:
            return Part.makeBox(
                max(1.0, bb["xlen"] * (p_clamped if ax == "X" else 1.0)),
                max(1.0, bb["ylen"] * (p_clamped if ax == "Y" else 1.0)),
                max(1.0, bb["zlen"] * (p_clamped if ax == "Z" else 1.0)),
                FreeCAD.Vector(bb["xmin"], bb["ymin"], bb["zmin"]),
            )

    blank_full = extrude_primary_fn(1.0)

    # 3. Secondary Boss / Step Extrude (Hub collar around main bore OR stepped top pad/rib)
    span_2d = min(
        bb["ylen"] if ax == "X" else bb["xlen"],
        bb["zlen"] if ax != "Z" else bb["ylen"],
    )
    # Filter out large outer perimeter arcs; keep only true internal bores & bolt holes
    raw_holes = feat.get("holes", [])
    holes = [h for h in raw_holes if h["r"] <= 14.5 and (h["r"] * 2.0) < (span_2d * 0.48)]
    boss_height = max(2.0, min(14.0, alen * 0.25))

    if holes and holes[0]["r"] >= 2.8:
        h0 = holes[0]
        r_in = h0["r"]
        r_boss = min(max(r_in * 1.48, r_in + 3.0), max(r_in + 1.5, span_2d * 0.42))
        if ax == "Z":
            b_pt = FreeCAD.Vector(h0["cx"], h0["cy"], amax - boss_height * 0.65)
            sk2_wire = Part.makeCircle(r_boss, FreeCAD.Vector(h0["cx"], h0["cy"], amax), avec)
        elif ax == "Y":
            b_pt = FreeCAD.Vector(h0["cx"], amax - boss_height * 0.65, h0["cz"])
            sk2_wire = Part.makeCircle(r_boss, FreeCAD.Vector(h0["cx"], amax, h0["cz"]), avec)
        else:
            b_pt = FreeCAD.Vector(amax - boss_height * 0.65, h0["cy"], h0["cz"])
            sk2_wire = Part.makeCircle(r_boss, FreeCAD.Vector(amax, h0["cy"], h0["cz"]), avec)

        def extrude_boss_fn(p):
            cur_h = max(0.5, boss_height * 0.85 * max(0.08, p))
            return Part.makeCylinder(r_boss, cur_h, b_pt, avec)
    else:
        # Stepped flange / stiffening rib pad on top face
        sx = max(2.0, bb["xlen"] * (0.25 if ax == "X" else 0.56))
        sy = max(2.0, bb["ylen"] * (0.25 if ax == "Y" else 0.56))
        sz = max(2.0, bb["zlen"] * (0.25 if ax == "Z" else 0.56))
        bx = bb["cx"] - sx * 0.5
        by = bb["cy"] - sy * 0.5
        bz = bb["cz"] - sz * 0.5
        if ax == "Z":
            bz = amax - boss_height * 0.5
            sk2_wire = Part.makePolygon([
                FreeCAD.Vector(bx, by, amax), FreeCAD.Vector(bx + sx, by, amax),
                FreeCAD.Vector(bx + sx, by + sy, amax), FreeCAD.Vector(bx, by + sy, amax),
                FreeCAD.Vector(bx, by, amax),
            ])
        elif ax == "Y":
            by = amax - boss_height * 0.5
            sk2_wire = Part.makePolygon([
                FreeCAD.Vector(bx, amax, bz), FreeCAD.Vector(bx + sx, amax, bz),
                FreeCAD.Vector(bx + sx, amax, bz + sz), FreeCAD.Vector(bx, amax, bz + sz),
                FreeCAD.Vector(bx, amax, bz),
            ])
        else:
            bx = amax - boss_height * 0.5
            sk2_wire = Part.makePolygon([
                FreeCAD.Vector(amax, by, bz), FreeCAD.Vector(amax, by + sy, bz),
                FreeCAD.Vector(amax, by + sy, bz + sz), FreeCAD.Vector(amax, by, bz + sz),
                FreeCAD.Vector(amax, by, bz),
            ])

        def extrude_boss_fn(p):
            p_c = max(0.08, p)
            lx = boss_height * 0.75 * p_c if ax == "X" else sx
            ly = boss_height * 0.75 * p_c if ax == "Y" else sy
            lz = boss_height * 0.75 * p_c if ax == "Z" else sz
            return Part.makeBox(max(0.5, lx), max(0.5, ly), max(0.5, lz), FreeCAD.Vector(bx, by, bz))

    boss_full = extrude_boss_fn(1.0)
    blank_with_boss = safe_fuse_compound([blank_full, boss_full])

    # 4. Pocket / Cavity Cutter (from real InnerWires if large cavity exists, else geometric pocket/slot)
    pocket_solids = []
    pocket_wires = []
    iw_path = feat.get("inner_wires")
    if iw_path and os.path.exists(iw_path):
        try:
            iw_sh = Part.Shape()
            iw_sh.importBrep(iw_path)
            iw_sh = shift_shape_to_axis_min(iw_sh, bb, ax)
            # Pick non-tiny inner wires (e.g. windows, slots, large bores)
            cand_wires = sorted(iw_sh.Wires, key=lambda w: w.BoundBox.DiagonalLength, reverse=True)
            for w in cand_wires[:4]:
                if w.BoundBox.DiagonalLength >= max(6.0, bb["diag"] * 0.10):
                    f_in = Part.Face(w)
                    if not f_in.isNull() and f_in.Area > 4.0:
                        f_in.translate(avec * (-1.5))
                        p_sol = f_in.extrude(avec * (alen + boss_height + 4.0))
                        if not p_sol.isNull():
                            pocket_solids.append(p_sol)
                            w_top = w.copy()
                            w_top.translate(avec * alen)
                            pocket_wires.append(w_top)
        except Exception:
            pass

    if not pocket_solids:
        # Build realistic machined pocket / T-slot / lightening recess
        if alen > 2.4 * min(bb["xlen"], bb["ylen"], bb["zlen"]):
            # Long profile/rail/column -> side groove / T-slot cutters along length
            if ax == "Y":
                gw = max(2.0, bb["xlen"] * 0.30)
                gd = max(1.8, bb["zlen"] * 0.28)
                pocket_solids.append(Part.makeBox(gw, alen + 4, gd, FreeCAD.Vector(bb["cx"] - gw * 0.5, amin - 2, bb["zmax"] - gd + 0.5)))
                pocket_solids.append(Part.makeBox(gd, alen + 4, gw, FreeCAD.Vector(bb["xmin"] - 0.5, amin - 2, bb["cz"] - gw * 0.5)))
            elif ax == "X":
                gw = max(2.0, bb["ylen"] * 0.30)
                gd = max(1.8, bb["zlen"] * 0.28)
                pocket_solids.append(Part.makeBox(alen + 4, gw, gd, FreeCAD.Vector(amin - 2, bb["cy"] - gw * 0.5, bb["zmax"] - gd + 0.5)))
            else:
                gw = max(2.0, bb["xlen"] * 0.30)
                gd = max(1.8, bb["ylen"] * 0.28)
                pocket_solids.append(Part.makeBox(gw, gd, alen + 4, FreeCAD.Vector(bb["cx"] - gw * 0.5, bb["ymax"] - gd + 0.5, amin - 2)))
        else:
            # Machined recess pocket (55% depth cavity)
            px = max(3.0, bb["xlen"] * (0.62 if ax == "X" else 0.46))
            py = max(3.0, bb["ylen"] * (0.62 if ax == "Y" else 0.46))
            pz = max(3.0, bb["zlen"] * (0.62 if ax == "Z" else 0.46))
            ox = (bb["xmax"] - px + 2.0) if ax == "X" else (bb["cx"] - px * 0.5)
            oy = (bb["ymax"] - py + 2.0) if ax == "Y" else (bb["cy"] - py * 0.5)
            oz = (bb["zmax"] - pz + 2.0) if ax == "Z" else (bb["cz"] - pz * 0.5)
            pocket_solids.append(Part.makeBox(px, py, pz, FreeCAD.Vector(ox, oy, oz)))

    pocket_cutter = safe_fuse_compound(pocket_solids)
    pocket_sketch = safe_fuse_compound(pocket_wires) if pocket_wires else sk2_wire
    solid_after_pocket = safe_fuse_compound([
        safe_cut(blank_full, pocket_cutter),
        safe_cut(boss_full, pocket_cutter),
    ])

    # 5. Multi-Hole Drill / Bore Cutters at real extracted hole coordinates!
    drill_solids = []
    for h in holes[:12]:
        r = max(0.8, h["r"])
        h_ax = FreeCAD.Vector(h["ax"], h["ay"], h["az"])
        if h_ax.Length < 0.1:
            h_ax = avec
        else:
            h_ax.normalize()
        # Proportional CNC cutter length matching actual axis thickness
        dim_along = (
            abs(h_ax.x) * bb["xlen"]
            + abs(h_ax.y) * bb["ylen"]
            + abs(h_ax.z) * bb["zlen"]
        )
        span = max(14.0, dim_along + boss_height + 10.0)
        if abs(h_ax.dot(avec)) > 0.85:
            # Align drill bottom just below amin so it cuts cleanly through top + bottom
            pt_center = FreeCAD.Vector(h["cx"], h["cy"], h["cz"])
            if ax == "Z":
                c_pt = FreeCAD.Vector(pt_center.x, pt_center.y, amin - 3.0)
            elif ax == "Y":
                c_pt = FreeCAD.Vector(pt_center.x, amin - 3.0, pt_center.z)
            else:
                c_pt = FreeCAD.Vector(amin - 3.0, pt_center.y, pt_center.z)
            drill_dir = avec
        else:
            c_pt = FreeCAD.Vector(h["cx"], h["cy"], h["cz"]) - h_ax * (span * 0.5)
            drill_dir = h_ax
        try:
            drill_solids.append(Part.makeCylinder(r, span, c_pt, drill_dir))
        except Exception:
            pass

    if not drill_solids:
        # Fallback: 4 corner mounting drill holes perpendicular to principal face
        r_d = max(1.2, min(bb["xlen"], bb["ylen"], bb["zlen"]) * 0.08)
        if ax == "Z":
            dx, dy = bb["xlen"] * 0.34, bb["ylen"] * 0.34
            for sx_i in (-1, 1):
                for sy_i in (-1, 1):
                    drill_solids.append(Part.makeCylinder(
                        r_d, alen + 8.0,
                        FreeCAD.Vector(bb["cx"] + sx_i * dx, bb["cy"] + sy_i * dy, amin - 4.0),
                        avec
                    ))
        elif ax == "Y":
            dx, dz = bb["xlen"] * 0.34, bb["zlen"] * 0.34
            for sx_i in (-1, 1):
                for sz_i in (-1, 1):
                    drill_solids.append(Part.makeCylinder(
                        r_d, alen + 8.0,
                        FreeCAD.Vector(bb["cx"] + sx_i * dx, amin - 4.0, bb["cz"] + sz_i * dz),
                        avec
                    ))
        else:
            dy, dz = bb["ylen"] * 0.34, bb["zlen"] * 0.34
            for sy_i in (-1, 1):
                for sz_i in (-1, 1):
                    drill_solids.append(Part.makeCylinder(
                        r_d, alen + 8.0,
                        FreeCAD.Vector(amin - 4.0, bb["cy"] + sy_i * dy, bb["cz"] + sz_i * dz),
                        avec
                    ))

    drill_cutter = safe_fuse_compound(drill_solids)
    solid_after_drills = safe_fuse_compound([
        safe_cut(safe_cut(blank_full, pocket_cutter), drill_cutter),
        safe_cut(safe_cut(boss_full, pocket_cutter), drill_cutter),
    ])

    plunge_dist = max(25.0, min(90.0, alen * 0.85 + 22.0))
    plunge_vec = avec * plunge_dist

    datum_frame = make_datum_frame(bb, ax)

    # Rib / Chamfer highlight wires along top perimeter for extra CAD step
    rib_wires = []
    try:
        top_w = base_wire.copy()
        top_w.translate(avec * alen)
        rib_wires.append(top_w)
    except Exception:
        pass
    rib_wires.append(sk2_wire)
    rib_sketch = safe_fuse_compound(rib_wires)

    return {
        "axis": ax,
        "datum_frame": datum_frame,
        "sketch_1": sketch_1_shape,
        "sketch_2": pocket_sketch,
        "rib_sketch": rib_sketch,
        "extrude_primary_fn": extrude_primary_fn,
        "blank_full": blank_full,
        "extrude_boss_fn": extrude_boss_fn,
        "blank_with_boss": blank_with_boss,
        "pocket_cutter": pocket_cutter,
        "solid_after_pocket": solid_after_pocket,
        "drill_cutter": drill_cutter,
        "solid_after_drills": solid_after_drills,
        "plunge_vec": plunge_vec,
        "hole_count": len(drill_solids),
    }
