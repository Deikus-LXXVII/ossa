"""Revision 20, stage A (docs/plans/layer-split.md): the cut of `main` into segments and the joints' checks, tried on the second sketch's field before they were specified.

The cut: in a joint's zone a voxel's segment follows from which side of the lap it is on; outside the zones each face-connected body takes the name of the one segment whose zone
voxels it touches. Compared with split_layer_sketch.py's own cut (nearest member). Then, per joint: the screw's column, the knot's two halves, what the head's recess takes, and the
nearest hose or cable to the driver's way.

Run from the repository root:  SK_LIP_OFF=0,7 .venv/bin/python docs/plans/sketches/split_cut_proto.py out/split/a.npz
"""
import math
import os
import sys

import numpy as np
from scipy import ndimage

ROOT = os.getcwd()
sys.path.insert(0, os.path.join(ROOT, "cad_b6"))
sys.path.insert(0, os.path.join(ROOT, "docs", "plans", "sketches"))
import hardware as hw
import frame_v0
import organic_frame as of
import split_layer_sketch as sk

KNOT_R, LAP = sk.KNOT_R, sk.LAP
ZONE_R, ZONE_END = KNOT_R + 3.0, 3.0
CLAMP = hw.ORGANIC_PAD_H
WALL = of.PAD_HOLE_WALL
COL_HEAD_R = frame_v0.M3_CB_D / 2 + WALL
COL_INS_R = hw.M3_PILOT_D / 2 + WALL

f = np.load(sys.argv[1])
xs, ys, zs = f["xs"], f["ys"], f["zs"]
d = f["d_main"]
vox = float(xs[1] - xs[0])
solid = d < 0
sk.patch()
_m, lines = of.bone_members()
js = sk.joints(lines)
names = list(sk.ORDER)

idx = np.argwhere(solid)
xyz = np.stack([xs[idx[:, 0]], ys[idx[:, 1]], zs[idx[:, 2]]], axis=1).astype(float)
lab_pts = np.full(len(xyz), -1, dtype=np.int16)      # -1: not in a zone
zone_of = np.full(len(xyz), -1, dtype=np.int16)
for ji, (name, j) in enumerate(js.items()):
    R = xyz - j["P"]
    a, c = R @ j["e"], R @ j["s"]
    rad = np.sqrt(np.maximum((R ** 2).sum(axis=1) - a ** 2, 0.0))
    zone = (rad <= ZONE_R) & (np.abs(a) <= LAP / 2 + ZONE_END)
    assert not (zone & (zone_of >= 0)).any(), f"{name}: its zone overlaps another joint's"
    head = j["head"]
    other = j["b_side"] if head == j["a_side"] else j["a_side"]
    lap = zone & (np.abs(a) <= LAP / 2)
    lab_pts[lap & (c > 0)] = names.index(head)
    lab_pts[lap & (c <= 0)] = names.index(other)
    lab_pts[zone & (a < -LAP / 2)] = names.index(j["a_side"])
    lab_pts[zone & (a > LAP / 2)] = names.index(j["b_side"])
    zone_of[zone] = ji
lab = np.full(solid.shape, -2, dtype=np.int16)        # -2 empty, -1 solid outside every zone
lab[solid] = lab_pts
comp, n = ndimage.label(lab == -1)
print(f"solid {int(solid.sum())} voxels; in zones {int((lab_pts >= 0).sum())}; components outside the zones: {n}")
touch = [set() for _ in range(n + 1)]
for ax in range(3):
    a_, b_ = [slice(None)] * 3, [slice(None)] * 3
    a_[ax], b_[ax] = slice(0, -1), slice(1, None)
    a_, b_ = tuple(a_), tuple(b_)
    for u, v in ((a_, b_), (b_, a_)):
        m = (comp[u] > 0) & (lab[v] >= 0)
        for cc, ll in set(zip(comp[u][m].tolist(), lab[v][m].tolist())):
            touch[cc].add(ll)
sizes = ndimage.sum(lab == -1, comp, index=np.arange(1, n + 1))
out = lab.copy()
for cc in range(1, n + 1):
    t = touch[cc]
    print(f"  component {cc}: {sizes[cc - 1] * vox ** 3 / 1000:.2f} cm3 touches {sorted(names[k] for k in t)}")
    if len(t) == 1:
        out[comp == cc] = next(iter(t))
print("per segment after naming:")
for k, name in enumerate(names):
    c2, m2 = ndimage.label(out == k)
    sz = sorted(ndimage.sum(out == k, c2, index=np.arange(1, m2 + 1)) * vox ** 3 / 1000.0, reverse=True)
    print(f"  {name:9s} {sum(sz):7.1f} cm3, bodies {m2}" + (f", the rest {', '.join(f'{s * 1000:.0f} mm3' for s in sz[1:])}" if m2 > 1 else ""))

# against the sketch's own cut
_names, lab_sk, _js, _notes = sk.cut(f)
both = solid
diff = (out != lab_sk) & both
print(f"voxels labelled otherwise than the sketch's cut: {int(diff.sum())}")
if diff.any():
    pairs = {}
    for a_, b_ in zip(out[diff].tolist(), lab_sk[diff].tolist()):
        pairs[(a_, b_)] = pairs.get((a_, b_), 0) + 1
    for (a_, b_), k in sorted(pairs.items(), key=lambda t: -t[1])[:12]:
        print(f"   here {names[a_] if a_ >= 0 else a_} / sketch {names[b_]}: {k}")

# the screw's column, the knot's halves, the recess, the strands in the driver's way
strands = of.strands_of(f)
for name, j in js.items():
    R = xyz - j["P"]
    a, c = R @ j["e"], R @ j["s"]
    tt = R @ j["t"]
    r_screw = np.hypot(a, tt)
    # all grid points (not only solid) in the column
    sl = tuple(slice(int(np.searchsorted(g, p - 14)), int(np.searchsorted(g, p + 14))) for g, p in zip((xs, ys, zs), j["P"]))
    X, Y, Z = np.meshgrid(xs[sl[0]], ys[sl[1]], zs[sl[2]], indexing="ij")
    Rg = np.stack([X - j["P"][0], Y - j["P"][1], Z - j["P"][2]], axis=-1)
    ag, cg, tg = Rg @ j["e"], Rg @ j["s"], Rg @ j["t"]
    rg = np.hypot(ag, tg)
    sg = solid[sl]
    head_col = (rg <= COL_HEAD_R) & (cg >= 0) & (cg <= CLAMP)
    ins_col = (rg <= COL_INS_R) & (cg < 0) & (cg >= -(hw.M3_PILOT_DEPTH + vox))
    rec = (rg <= frame_v0.M3_CB_D / 2) & (cg > CLAMP) & (cg <= KNOT_R + 3.0)
    radk = np.sqrt(np.maximum((Rg ** 2).sum(axis=-1) - ag ** 2, 0.0))
    ideal = (np.abs(ag) <= LAP / 2) & (radk <= KNOT_R - vox)
    full = max(int((ideal & (cg > 0)).sum()), 1), max(int((ideal & (cg <= 0)).sum()), 1)
    up, dn = int((ideal & (cg > 0) & sg).sum()) / full[0], int((ideal & (cg <= 0) & sg).sum()) / full[1]
    best = (float("inf"), "")
    for sn, pts, r, gap in strands:
        pts = np.asarray(pts, dtype=float)
        Rs = pts - j["P"]
        cs = Rs @ j["s"]
        rs = np.sqrt(np.maximum((Rs ** 2).sum(axis=1) - cs ** 2, 0.0))
        m = (cs > KNOT_R) & (cs < KNOT_R + of.HEAD_REACH)
        if m.any():
            g_ = float(rs[m].min()) - r - of.HEAD_R
            if g_ < best[0]:
                best = (g_, sn)
    print(f"{name:8s} column: head side {int((head_col & sg).sum())}/{int(head_col.sum())}, insert side {int((ins_col & sg).sum())}/{int(ins_col.sum())}; halves by grid points {up:.2f} {dn:.2f}; "
          f"recess takes {int((rec & sg).sum())} voxels; nearest hose or cable to the driver's cylinder: {best[0]:.1f} mm ({best[1]})")
