"""Revision 20, stage B, a sketch (docs/plans/layer-split.md): one segment of the organic layer's piece `main` as a mesh to print.

The layer's field has a 1.5 mm grid: a 3.4 mm bore is two voxels across on it. A segment is printed from a finer grid:
  1. the field of `main` round the segment, interpolated (linearly) on a grid of step H;
  2. outside the joints' zones a point is the segment's when the nearest solid voxel of `main` is (organic_split.cut's labels); in a zone the whole knot is taken;
  3. in each of the segment's joints the knot is cut exactly as joint_trial.py cuts it: the half-lap with SHOULDER at the tongue's tip, and no gap on the faces the screw closes;
     the clearance bore and the head's recess in the half with the head, the insert's blind pilot in the other;
  4. at each of the segment's pads the bore, the pilot's mouth and the driver channel are cut again exactly (organic_frame.finish_piece's cylinders), and nothing is left under the
     pad's face plane round the screw;
  5. the surface is meshed with the layer's mesher, the largest body kept, the triangles turned outward, and the mesh turned to its position on the bed.

Run from the repository root:
  .venv/bin/python docs/plans/sketches/segment_export_sketch.py SEGMENT [--up x|-x|y|-y|z|-z|n|-n] [--h 0.5] [--out out/print] [--field out/organic/field.npz]
"""
import argparse
import math
import os
import sys

import numpy as np
from scipy import ndimage

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "cad_b6"))
import cadquery  # noqa: F401  (before vtk)
import vtk
from vtk.util import numpy_support
import hardware as hw
import frame_v0
import organic_frame as of
import organic_split as osp

sc = of.sc
SHOULDER = 0.5                               # between a tongue's tip and the other half's shoulder (joint_trial.py)
PAD_MARGIN = 6                               # coarse voxels kept round the segment
SEAT_R = of.PAD_R + 4.0                      # nothing of the segment under a pad's face plane within this of the screw's axis
UPS = {"x": (1, 0, 0), "-x": (-1, 0, 0), "y": (0, 1, 0), "-y": (0, -1, 0), "z": (0, 0, 1), "-z": (0, 0, -1), "n": tuple(hw.N_DIR), "-n": tuple(-c for c in hw.N_DIR)}


def frame_of(P, e, s, pts):
    """(a, c, t) of the points in a joint's frame: along the bone, along the screw, along the third."""
    R = pts - P
    return R @ e, R @ s, R @ np.cross(e, s)


def build(z, name, h):
    """(xs, ys, zs, d) of the segment on a grid of step h, and notes."""
    xs, ys, zs, vox = osp.grid(z)
    res = osp.cut(z)
    assert not res["failures"], res["failures"]
    names, seg = res["names"], res["seg"]
    k = names.index(name)
    idx = np.argwhere(seg == k)
    lo = np.maximum(idx.min(axis=0) - PAD_MARGIN, 0)
    hi = np.minimum(idx.max(axis=0) + PAD_MARGIN + 1, seg.shape)
    sl = tuple(slice(int(a), int(b)) for a, b in zip(lo, hi))
    d = np.asarray(z["d_main"][sl], dtype=np.float32)
    solid = d < 0
    _dist, near = ndimage.distance_transform_edt(~solid, return_indices=True)
    mine = seg[sl][near[0], near[1], near[2]] == k                  # the nearest solid voxel of `main` is the segment's
    gx, gy, gz = xs[sl[0]], ys[sl[1]], zs[sl[2]]
    fx, fy, fz = (np.arange(g[0], g[-1] + 1e-9, h) for g in (gx, gy, gz))
    ix, iy, iz = ((f - g[0]) / vox for f, g in ((fx, gx), (fy, gy), (fz, gz)))
    out = np.empty((len(fx), len(fy), len(fz)), dtype=np.float32)
    notes = []
    joints = [j for j in res["joints"] if name in (j["a"], j["b"])]
    pads = [(str(n), np.asarray(p[:3], dtype=float), np.asarray(p[3:], dtype=float)) for n, p, s_ in zip(z["names"], z["pads"], z["pad_segment"]) if str(s_) == name]
    Y, Z = np.meshgrid(fy, fz, indexing="ij")
    CY, CZ = np.meshgrid(iy, iz, indexing="ij")
    for i in range(len(fx)):                                        # slab by slab along X, to keep the memory small
        coords = np.stack([np.full(CY.shape, ix[i]), CY, CZ])
        dd = ndimage.map_coordinates(d, coords, order=1, mode="nearest")
        keep = ndimage.map_coordinates(mine.astype(np.uint8), coords, order=0, mode="nearest") > 0
        pts = np.stack([np.full(Y.shape, fx[i]), Y, Z], axis=-1)
        cuts = []
        for j in joints:
            a, c, t = frame_of(j["P"], j["e"], j["s"], pts)
            zone = (np.hypot(c, t) <= osp.ZONE_R) & (np.abs(a) <= of.JOINT_LAP / 2 + osp.ZONE_MORE)
            keep |= zone
            head = j["head"] == name
            sign = 1.0 if (j["head"] == j["a"]) == head else -1.0    # x runs from this segment's side of the bone into the lap
            x, zc = sign * a, (c if head else -c)
            region = np.minimum(x + of.JOINT_LAP / 2, np.maximum(x - (of.JOINT_LAP / 2 - SHOULDER), -zc))
            r = np.hypot(a, t)
            if head:
                hole = np.maximum(hw.M3_CLEAR_D / 2 - r, np.minimum(of.JOINT_RECESS_R - r, c - hw.ORGANIC_PAD_H))
            else:
                hole = np.minimum(hw.M3_PILOT_D / 2 - r, hw.M3_PILOT_DEPTH + c)
            cuts.append((zone, np.maximum(region, hole)))
        dd = np.where(keep, dd, np.maximum(dd, 1.0))
        for zone, cut_ in cuts:
            dd = np.where(zone, np.maximum(dd, cut_), dd)
        for _n, q, n in pads:
            R = pts - q
            hh = R @ n
            r = np.sqrt(np.maximum((R ** 2).sum(axis=-1) - hh ** 2, 0.0))
            for rad, h0, h1 in ((of.SCREW_R, -1.0, of.PAD_H + 0.5), (of.PILOT_CUT_R, -hw.M3_PILOT_DEPTH, 0.0), (of.HEAD_R, of.PAD_H, of.PAD_H + of.HEAD_REACH)):
                dd = np.maximum(dd, np.minimum(rad - r, np.minimum(hh - h0, h1 - hh)))
            dd = np.where(r <= SEAT_R, np.maximum(dd, -hh), dd)     # flat on the skeleton's face
        out[i] = dd
    notes.append(f"{name}: {len(joints)} joints ({', '.join(j['name'] + (' head' if j['head'] == name else ' insert') for j in joints)}), {len(pads)} pads ({', '.join(p[0] for p in pads)}); "
                 f"grid {len(fx)} x {len(fy)} x {len(fz)} at {h:g} mm; on the layer's grid the segment is {len(idx) * vox ** 3 / 1000:.1f} cm3")
    return fx, fy, fz, out, joints, pads, notes


def mesh_of(fx, fy, fz, d, h):
    old, sc.VOX = sc.VOX, h
    try:
        raw = sc.mesh(fx, fy, fz, d)
    finally:
        sc.VOX = old
    clean = vtk.vtkCleanPolyData()                                   # the mesher's normals split points along sharp edges
    clean.SetInputData(raw)
    conn = vtk.vtkPolyDataConnectivityFilter()
    conn.SetInputConnection(clean.GetOutputPort())
    conn.SetExtractionModeToAllRegions()
    conn.Update()
    bodies = conn.GetNumberOfExtractedRegions()
    conn.SetExtractionModeToLargestRegion()
    rev = vtk.vtkReverseSense()                                      # shell_concepts.mesh winds its triangles facing inward
    rev.SetInputConnection(conn.GetOutputPort())
    rev.ReverseCellsOn()
    rev.ReverseNormalsOn()
    clean2 = vtk.vtkCleanPolyData()
    clean2.SetInputConnection(rev.GetOutputPort())
    clean2.Update()
    return clean2.GetOutput(), bodies


def volume(poly):
    m = vtk.vtkMassProperties()
    m.SetInputData(poly)
    return m.GetVolume() / 1000.0


def open_edges(poly):
    e = vtk.vtkFeatureEdges()
    e.SetInputData(poly)
    e.BoundaryEdgesOn()
    e.NonManifoldEdgesOn()
    e.FeatureEdgesOff()
    e.ManifoldEdgesOff()
    e.Update()
    return e.GetOutput().GetNumberOfCells()


def measure(poly, joints, pads, name):
    """Lines: per joint and pad, the holes as meshed."""
    v = numpy_support.vtk_to_numpy(poly.GetPoints().GetData()).astype(float)
    out = []

    def dia(r):
        return f"{2 * r.mean():.2f} ({2 * r.min():.2f}..{2 * r.max():.2f}, {len(r)} points)" if len(r) else "no point"
    for j in joints:
        a, c, t = frame_of(j["P"], j["e"], j["s"], v)
        r = np.hypot(a, t)
        head = j["head"] == name
        zc = c if head else -c
        face = zc[(r > 5.0) & (r < 8.0) & (np.abs(zc) < 0.6) & (np.abs(a) < of.JOINT_LAP / 2 - 2)]
        if head:
            bore = r[(c > 1.0) & (c < hw.ORGANIC_PAD_H - 1.0) & (r < hw.M3_CLEAR_D / 2 + 0.6)]
            rec = r[(c > hw.ORGANIC_PAD_H + 1.0) & (c < of.KNOT_R - 2.0) & (r < of.JOINT_RECESS_R + 0.6) & (r > hw.M3_CLEAR_D / 2 + 0.5)]
            floor = c[(r > hw.M3_CLEAR_D / 2 + 0.4) & (r < of.JOINT_RECESS_R - 0.5) & (np.abs(c - hw.ORGANIC_PAD_H) < 0.8)]
            holes = (f"bore asked {hw.M3_CLEAR_D:g}: {dia(bore)}; recess asked {2 * of.JOINT_RECESS_R:g}: {dia(rec)}; its floor {floor.mean():.2f} above the parting plane "
                     f"(asked {hw.ORGANIC_PAD_H:g})" if len(floor) else "no floor point")
        else:
            pil = r[(zc > 1.0) & (zc < hw.M3_PILOT_DEPTH - 1.0) & (r < hw.M3_PILOT_D / 2 + 0.6)]
            floor = zc[(r < hw.M3_PILOT_D / 2 - 0.8) & (np.abs(zc - hw.M3_PILOT_DEPTH) < 1.0)]
            holes = f"pilot asked {hw.M3_PILOT_D:g}: {dia(pil)}; its floor " + (f"{floor.mean():.2f} deep (asked {hw.M3_PILOT_DEPTH:g})" if len(floor) else "has no point")
        out.append(f"  joint {j['name']} ({'head' if head else 'insert'}): lap face " + (f"at {face.mean():+.3f} ({face.min():+.3f}..{face.max():+.3f}, {len(face)} points)" if len(face) else "has no point")
                   + f"; {holes}")
    for n_, q, n in pads:
        R = v - q
        hh = R @ n
        r = np.sqrt(np.maximum((R ** 2).sum(axis=1) - hh ** 2, 0.0))
        bore = r[(hh > 1.0) & (hh < of.PAD_H - 1.0) & (r < of.SCREW_R + 0.6)]
        chan = r[(hh > of.PAD_H + 2.0) & (hh < of.PAD_H + 8.0) & (r < of.HEAD_R + 0.6) & (r > of.SCREW_R + 0.5)]
        seat = hh[(r > of.SCREW_R + 0.5) & (r < of.PAD_R - 1.0) & (np.abs(hh) < 0.6)]
        out.append(f"  pad {n_}: bore asked {2 * of.SCREW_R:g}: {dia(bore)}; driver channel asked {2 * of.HEAD_R:g}: {dia(chan)}; seat "
                   + (f"at {seat.mean():+.3f} ({seat.min():+.3f}..{seat.max():+.3f}, {len(seat)} points)" if len(seat) else "has no point"))
    return out


def placed(poly, up):
    """The mesh turned so that `up` is the bed's vertical, set down on the bed, centred."""
    up = np.asarray(up, dtype=float)
    up /= np.linalg.norm(up)
    a = np.cross(up, (1.0, 0.0, 0.0) if abs(up[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    b = np.cross(up, a)
    m = vtk.vtkMatrix4x4()
    for r_, vec in enumerate((a, b, up)):
        for c_ in range(3):
            m.SetElement(r_, c_, float(vec[c_]))
    t = vtk.vtkTransform()
    t.SetMatrix(m)
    f = vtk.vtkTransformPolyDataFilter()
    f.SetInputData(poly)
    f.SetTransform(t)
    f.Update()
    bb = f.GetOutput().GetBounds()
    t2 = vtk.vtkTransform()
    t2.Translate(-(bb[0] + bb[1]) / 2, -(bb[2] + bb[3]) / 2, -bb[4])
    g = vtk.vtkTransformPolyDataFilter()
    g.SetInputData(f.GetOutput())
    g.SetTransform(t2)
    g.Update()
    return g.GetOutput(), (a, b, up)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("segment")
    ap.add_argument("--up", default="z")
    ap.add_argument("--h", type=float, default=0.5)
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "print"))
    ap.add_argument("--field", default=os.path.join(ROOT, "out", "organic", "field.npz"))
    args = ap.parse_args()
    zf = np.load(args.field)
    z = {k: zf[k] for k in zf.files}
    fx, fy, fz, d, joints, pads, notes = build(z, args.segment, args.h)
    print("\n".join(notes))
    poly, bodies = mesh_of(fx, fy, fz, d, args.h)
    print(f"mesh: {poly.GetNumberOfCells()} triangles, bodies before the largest was kept {bodies}, open or doubled edges {open_edges(poly)}, volume {volume(poly):.2f} cm3 "
          f"({volume(poly) * of.LAYER_RHO:.0f} g of PETG solid)")
    print("\n".join(measure(poly, joints, pads, args.segment)))
    on_bed, (a, b, up) = placed(poly, UPS[args.up])
    bb = on_bed.GetBounds()
    v = numpy_support.vtk_to_numpy(on_bed.GetPoints().GetData())
    tri = numpy_support.vtk_to_numpy(on_bed.GetPolys().GetConnectivityArray()).reshape(-1, 3)
    p0, p1, p2 = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    nrm = np.cross(p1 - p0, p2 - p0)
    area = np.linalg.norm(nrm, axis=1) / 2
    nz = nrm[:, 2] / (2 * area + 1e-12)
    low = p0[:, 2] + p1[:, 2] + p2[:, 2] < 3 * 0.3
    print(f"on the bed with {args.up} up: {bb[1] - bb[0]:.1f} x {bb[3] - bb[2]:.1f} mm, {bb[5] - bb[4]:.1f} tall; lying on the bed (within 0.3 mm) {area[low & (nz < -0.9)].sum():.0f} mm2; "
          f"facing down steeper than 45 degrees off the bed {area[(nz < -0.707) & ~low].sum():.0f} mm2 (what a support would stand under)")
    for j in joints:
        ang = math.degrees(math.acos(abs(float(np.dot(j["s"], up)))))
        opens = float(np.dot(j["s"], up)) * (1 if j["head"] == args.segment else -1)
        print(f"  joint {j['name']}: the screw's axis {ang:.0f} degrees off the vertical; its hole opens {'up' if opens > 0.5 else 'down' if opens < -0.5 else 'sideways'}")
    for n_, q, n in pads:
        ang = math.degrees(math.acos(abs(float(np.dot(n, up)))))
        print(f"  pad {n_}: the screw's axis {ang:.0f} degrees off the vertical; the driver channel opens {'up' if float(np.dot(n, up)) > 0.5 else 'down' if float(np.dot(n, up)) < -0.5 else 'sideways'}")
    os.makedirs(args.out, exist_ok=True)
    path = os.path.join(args.out, f"{args.segment}.stl")
    w = vtk.vtkSTLWriter()
    w.SetFileName(path)
    w.SetFileTypeToBinary()
    w.SetInputData(on_bed)
    w.Write()
    print(f"saved {path} ({os.path.getsize(path) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
