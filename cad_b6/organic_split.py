#!/usr/bin/env python3
"""The organic layer's piece `main` cut into the segments it is printed as, and what is asked of them (revision 20, stage A, docs/plans/layer-split.md).

Run:  .venv/bin/python cad_b6/organic_split.py [FIELD.npz]
Reads out/organic/field.npz (organic_frame.py writes it) and nothing else; writes cad_b6/report_organic_split.txt; exit status 1 when a check fails. A few seconds.

The cut (cut). A joint's zone is every solid voxel of `main` within ZONE_R of the knot's axis and within JOINT_LAP / 2 + ZONE_MORE of its centre along the bone; two zones may not share
a voxel. In a zone a voxel belongs, over the lap, to the segment with the head when it lies on the screw's side of the parting plane (the plane through the knot's axis across the
screw) and to the other segment otherwise; beyond the lap's ends, to the segment of that side of the bone. Outside the zones the solid falls into face-connected bodies, and each takes
the name of the one segment whose zone voxels it touches; a body that touches two segments, or none, is a failure. No table says which bone or film belongs to which segment.

The checks, each a function of the saved arrays alone (a dict like field.npz; segment_checks and bed_checks make the cut from them), so that cad_b6/test_organic.py can damage a
copy; split_checks runs them all on one cut. A check that has nothing to judge (no joint, no segment, no grid point in a cylinder) fails:
  ORGANIC_SEGMENTS  the cut as above; a segment is one face-connected body, but for loose bits that lie in a zone and are together under LOOSE_MAX_MM3 (they belong to no segment and
                    are reported); the segments found are the field's and organic_frame.SEGMENTS'; each holds the pads it is meant to (pad_segment) and no other; a segment with no
                    pad has at least MIN_JOINTS_NO_PAD joints; it fits the bed (frame_v0.MAX_PART) in at least one of POSITIONS, turned about the vertical by a whole degree.
  ORGANIC_JOINTS    every joint names segments the field has, its head in the one that goes on later; its knot is whole over the lap (but for the head's recess) and the screw's
                    column too (the head's side round the recess and the bore, the insert's side round the pilot); no voxel of any piece, no hose and no cable in the driver's way (the skeleton and the hardware there are organic_frame.joint_driver_checks').
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hardware as hw  # noqa: E402
import organic_frame as of  # noqa: E402
import frame_v0  # noqa: E402

FIELD = os.path.join(os.path.dirname(HERE), "out", "organic", "field.npz")
REPORT = os.path.join(HERE, "report_organic_split.txt")

ZONE_MORE = 3.0                                         # a joint's zone reaches this beyond the knot's radius and beyond the lap's ends
ZONE_R = of.KNOT_R + ZONE_MORE                          # 13
LOOSE_MAX_MM3 = 20.0                                    # loose bits of a segment in the zones together under this belong to no segment; more is a failure
MIN_JOINTS_NO_PAD = 3                                   # a segment with no pad is held by its joints alone
COL_HEAD_R = frame_v0.M3_CB_D / 2 + of.PAD_HOLE_WALL    # 6.0: the screw's column on the head's side, round the recess
COL_INS_R = hw.M3_PILOT_D / 2 + of.PAD_HOLE_WALL        # 4.35: and on the insert's side, round the pilot
WAY_FROM, WAY_TO = of.JOINT_RECESS_END, of.KNOT_R + of.HEAD_REACH       # the driver's way along the screw's axis, from the recess's end
STRAND_WAY_FROM = of.KNOT_R                             # a hose or a cable is kept out of it from the knot's surface on (the layer's own material round the recess is the knot's)
# The positions on the bed: the direction that is up. "on its back" is the board's normal up
POSITIONS = {"standing": (0.0, 0.0, 1.0), "on its side": (1.0, 0.0, 0.0), "on its back": tuple(hw.N_DIR), "on its rear": (0.0, 1.0, 0.0)}
POSITION_RU = {"standing": "стоя, как на корпусе (Z вверх)", "on its side": "на боку (X вверх)", "on its back": "на спине (нормаль платы вверх)", "on its rear": "Y вверх"}
BED_ANGLES = np.arange(180)                             # whole degrees about the vertical (a turn by 180 gives the same extents)
NONE = -1                                               # the segment number of a voxel that belongs to no segment


def grid(z):
    xs, ys, zs = (np.asarray(z[k], dtype=float) for k in ("xs", "ys", "zs"))
    return xs, ys, zs, float(xs[1] - xs[0])


def joints_of(z):
    """[dict(name, P, e, s, t, a, b, head)] of the saved joints."""
    rows = np.asarray(z.get("joints", np.zeros((0, 9))), dtype=float).reshape(-1, 9)
    names = [str(n) for n in np.atleast_1d(z.get("joint_names", np.array([], dtype=str)))]
    a_, b_, h_ = ([str(x) for x in np.atleast_1d(z.get(k, np.array([], dtype=str)))] for k in ("joint_a", "joint_b", "joint_head"))
    out = []
    for i, r in enumerate(rows):
        e, s = r[3:6], r[6:9]
        out.append(dict(name=names[i] if i < len(names) else f"#{i}", P=r[:3], e=e, s=s, t=np.cross(e, s),
                        a=a_[i] if i < len(a_) else "", b=b_[i] if i < len(b_) else "", head=h_[i] if i < len(h_) else ""))
    return out


def world(idx, xs, ys, zs):
    return np.stack([xs[idx[:, 0]], ys[idx[:, 1]], zs[idx[:, 2]]], axis=1)


def where_ru(p):
    return f"X {p[0]:.1f}, Y {p[1]:.1f}, Z {p[2]:.1f}"


# ---------------------------------------------------------------------------
# The cut
# ---------------------------------------------------------------------------
def cut(z):
    """The saved field of `main` cut into segments. Returns dict(names: the field's segments, seg: per grid point the segment's number or NONE, zone: per grid point the number of
    the joint whose zone it is in or -1, joints: joints_of, bodies: [(cm3, the segments it touches, centre)] of the bodies outside the zones, loose: [(segment, mm3, centre)],
    lines, failures)."""
    xs, ys, zs, vox = grid(z)
    names = [str(n) for n in np.atleast_1d(z.get("segments", np.array([], dtype=str)))]
    js = joints_of(z)
    out = dict(names=names, joints=js, bodies=[], loose=[], lines=[], failures=[])
    fails = out["failures"]
    solid = np.asarray(z["d_main"]) < 0
    seg = np.full(solid.shape, NONE, dtype=np.int16)
    zone = np.full(solid.shape, -1, dtype=np.int16)
    out.update(seg=seg, zone=zone)
    if not names:
        fails.append("ORGANIC_SEGMENTS the field names no segment: nothing is cut")
        return out
    if not js:
        fails.append("ORGANIC_JOINTS no joint saved with the field: nothing is cut")
        return out
    if not solid.any():
        fails.append("ORGANIC_SEGMENTS main has no solid voxel: nothing is cut")
        return out
    idx = np.argwhere(solid)
    xyz = world(idx, xs, ys, zs)
    lab_pts = np.full(len(xyz), -1, dtype=np.int16)          # -1: outside every zone; -3: in the zone of a joint that names a segment the field does not have
    zone_pts = np.full(len(xyz), -1, dtype=np.int16)
    reach = math.hypot(ZONE_R, of.JOINT_LAP / 2 + ZONE_MORE)
    for ji, j in enumerate(js):
        near = np.flatnonzero(np.all(np.abs(xyz - j["P"]) <= reach, axis=1))
        R = xyz[near] - j["P"]
        a, c = R @ j["e"], R @ j["s"]
        rad = np.sqrt(np.maximum((R ** 2).sum(axis=1) - a ** 2, 0.0))
        inz = (rad <= ZONE_R) & (np.abs(a) <= of.JOINT_LAP / 2 + ZONE_MORE)
        k = near[inz]
        shared = zone_pts[k] >= 0
        if shared.any():
            other = sorted({js[int(w)]["name"] for w in zone_pts[k][shared]})
            fails.append(f"ORGANIC_JOINTS {j['name']}: its zone shares {int(shared.sum())} voxels with the zone of {', '.join(other)}")
        zone_pts[k] = ji
        bad = [x for x in (j["a"], j["b"], j["head"]) if x not in names]
        if bad:
            fails += [f"ORGANIC_JOINTS {j['name']} names the segment {x!r}, which the field's segments do not include" for x in dict.fromkeys(bad)]
            lab_pts[k] = -3
            continue
        if j["head"] not in (j["a"], j["b"]) or j["a"] == j["b"]:
            fails.append(f"ORGANIC_JOINTS {j['name']}: it joins {j['a']} and {j['b']} with the head in {j['head']}: a joint is between two segments, the head in one of them")
            lab_pts[k] = -3
            continue
        head, other = names.index(j["head"]), names.index(j["b"] if j["head"] == j["a"] else j["a"])
        a, c = a[inz], c[inz]
        lap = np.abs(a) <= of.JOINT_LAP / 2
        lab_pts[k[lap & (c > 0)]] = head
        lab_pts[k[lap & (c <= 0)]] = other
        lab_pts[k[a < -of.JOINT_LAP / 2]] = names.index(j["a"])
        lab_pts[k[a > of.JOINT_LAP / 2]] = names.index(j["b"])
    lab = np.full(solid.shape, -2, dtype=np.int16)          # -2 empty
    lab[solid] = lab_pts
    zone[solid] = zone_pts
    comp, n = ndimage.label(lab == -1)
    touch = [set() for _ in range(n + 1)]
    for ax in range(3):
        a_, b_ = [slice(None)] * 3, [slice(None)] * 3
        a_[ax], b_[ax] = slice(0, -1), slice(1, None)
        a_, b_ = tuple(a_), tuple(b_)
        for u, v in ((a_, b_), (b_, a_)):
            m = (comp[u] > 0) & (lab[v] >= 0)
            for cc, ll in set(zip(comp[u][m].tolist(), lab[v][m].tolist())):
                touch[cc].add(ll)
    sizes = np.bincount(comp.ravel(), minlength=n + 1)[1:]
    boxes = ndimage.find_objects(comp)
    name_of = np.full(n + 1, -1, dtype=np.int16)
    for cc in range(1, n + 1):
        sl = boxes[cc - 1]
        centre = (xs[(sl[0].start + sl[0].stop - 1) // 2], ys[(sl[1].start + sl[1].stop - 1) // 2], zs[(sl[2].start + sl[2].stop - 1) // 2])
        t = sorted(touch[cc])
        cm3 = float(sizes[cc - 1]) * vox ** 3 / 1000.0
        out["bodies"].append((cm3, [names[k] for k in t], centre))
        if len(t) == 1:
            name_of[cc] = t[0]
        elif not t:
            fails.append(f"ORGANIC_SEGMENTS a body of {cm3:.2f} cm3 round {where_ru(centre)} touches no joint's zone: it belongs to no segment")
        else:
            fails += [f"ORGANIC_SEGMENTS {names[p]} and {names[q]} are joined outside a joint: a body of {cm3:.2f} cm3 round {where_ru(centre)} touches the zones of both"
                      for i_, p in enumerate(t) for q in t[i_ + 1:]]
    lab = np.where(comp > 0, name_of[comp], lab)
    seg[...] = np.where(lab >= 0, lab, NONE)
    # a segment is one face-connected body; loose bits of it that lie in a zone and are together under LOOSE_MAX_MM3 belong to no segment (the lap is cut here by which side of
    # the parting plane a voxel's centre lies: a bit of a knot can come loose from its segment by a voxel)
    objs = ndimage.find_objects(seg.astype(np.int32) + 1)
    for k, name in enumerate(names):
        sl = objs[k] if k < len(objs) else None
        if sl is None:
            continue
        mk = seg[sl] == k
        cl, nb = ndimage.label(mk)
        if nb < 2:
            continue
        cnt = np.bincount(cl.ravel())[1:]
        big = int(np.argmax(cnt)) + 1
        zn = zone[sl] >= 0
        bits = [c_ for c_ in range(1, nb + 1) if c_ != big]
        mm3 = sum(float(cnt[c_ - 1]) for c_ in bits) * vox ** 3
        outside = [c_ for c_ in bits if not zn[cl == c_].all()]
        where = []
        for c_ in bits:
            p = np.argwhere(cl == c_).mean(axis=0) + np.array([s_.start for s_ in sl])
            where.append((c_, cnt[c_ - 1] * vox ** 3, (np.interp(p[0], np.arange(len(xs)), xs), np.interp(p[1], np.arange(len(ys)), ys), np.interp(p[2], np.arange(len(zs)), zs))))
        if outside or mm3 >= LOOSE_MAX_MM3:
            fails.append(f"ORGANIC_SEGMENTS {name} is not one body: {len(bits)} loose bits besides the largest, {mm3:.1f} mm3 together ({len(outside)} of them outside the joints' zones; "
                         f"loose bits are allowed only in a zone and under {LOOSE_MAX_MM3:g} mm3 together): " + "; ".join(f"{v:.1f} mm3 round {where_ru(p)}" for _c, v, p in where[:6]))
        else:
            blk = seg[sl]
            for c_, v, p in where:
                blk[cl == c_] = NONE
                out["loose"].append((name, float(v), p))
    return out


# ---------------------------------------------------------------------------
# The checks of the segments and of the joints
# ---------------------------------------------------------------------------
def segment_checks(z):
    """The cut of z and segment_checks_of on it. Returns (lines, the cut's failures and the checks')."""
    res = cut(z)
    o, fl = segment_checks_of(z, res)
    return o, res["failures"] + fl


def segment_checks_of(z, res):
    """The segments found are the field's and organic_frame.SEGMENTS'; each holds the pads it is meant to and no other; one with no pad has at least MIN_JOINTS_NO_PAD joints; in every
    joint the head is in the segment that goes on later. Returns (lines, failures)."""
    xs, ys, zs, vox = grid(z)
    names, seg, js = res["names"], res["seg"], res["joints"]
    out, fails = [], []
    if not names:
        return out, ["ORGANIC_SEGMENTS the field names no segment: nothing is checked"]
    if names != list(of.SEGMENTS):
        fails.append(f"ORGANIC_SEGMENTS the field's segments {names} are not organic_frame.SEGMENTS {list(of.SEGMENTS)} (in the order they go on the skeleton)")
    counts = np.bincount(seg[seg >= 0].ravel(), minlength=len(names)) if (seg >= 0).any() else np.zeros(len(names), dtype=int)
    for k, name in enumerate(names):
        if counts[k] == 0:
            fails.append(f"ORGANIC_SEGMENTS {name}: no voxel of main is cut to it")
    pnames = [str(n) for n in z["names"]]
    pads = np.asarray(z["pads"], dtype=float).reshape(-1, 6)
    ppiece = [str(p) for p in z["pad_piece"]]
    pseg = [str(p) for p in np.atleast_1d(z.get("pad_segment", np.array([], dtype=str)))]
    held = {n: [] for n in names}
    mains = [i for i in range(len(pnames)) if i < len(ppiece) and ppiece[i] == "main"]
    if not mains:
        fails.append("ORGANIC_SEGMENTS no pad of main saved with the field: which segment holds which pad is not checked")
    for i in range(len(pnames)):
        meant = pseg[i] if i < len(pseg) else None
        if i not in mains:
            if meant:
                fails.append(f"ORGANIC_SEGMENTS the pad {pnames[i]} of the piece {ppiece[i] if i < len(ppiece) else '?'} names the segment {meant} of main")
            continue
        q, n = pads[i][:3], pads[i][3:]
        pt = q + n * (of.PAD_H * 0.5) + of.across(n) * (of.PAD_R * 0.6)              # the pad's join point, as organic_frame.body_checks takes it
        ix = tuple(int(round((c - g[0]) / vox)) for c, g in zip(pt, (xs, ys, zs)))
        at = int(seg[ix]) if all(0 <= a < m for a, m in zip(ix, seg.shape)) else NONE
        got = names[at] if at >= 0 else None
        if got is not None:
            held[got].append(pnames[i])
        if not meant or meant not in names:
            fails.append(f"ORGANIC_SEGMENTS the pad {pnames[i]} of main names " + (f"the segment {meant!r}, which the field's segments do not include" if meant else "no segment"))
        elif got != meant:
            fails.append(f"ORGANIC_SEGMENTS the pad {pnames[i]} is meant for {meant}, and its join point ({where_ru(pt)}) is " + (f"in {got}" if got else "in no segment"))
    for name in names:
        nj = sum(1 for j in js if name in (j["a"], j["b"]))
        if not held[name] and nj < MIN_JOINTS_NO_PAD:
            fails.append(f"ORGANIC_SEGMENTS {name} holds no pad and has {nj} joints: a segment with no pad needs at least {MIN_JOINTS_NO_PAD}")
    for j in js:
        if j["head"] in names and j["a"] in names and j["b"] in names and j["head"] in (j["a"], j["b"]) and j["a"] != j["b"]:
            other = j["b"] if j["head"] == j["a"] else j["a"]
            if names.index(j["head"]) < names.index(other):
                fails.append(f"ORGANIC_JOINTS {j['name']}: the head is in {j['head']}, which goes on before {other}; the head goes in the segment that goes on later")
    out.append(f"Сегменты куска main (ревизия 20, этап A), в порядке, в каком они ставятся на каркас; масса сплошного PETG {of.LAYER_RHO:g} г/см³:")
    for k, name in enumerate(names):
        mine = [j["name"] for j in js if name in (j["a"], j["b"])]
        heads = [j["name"] for j in js if j["head"] == name]
        cm3 = float(counts[k]) * vox ** 3 / 1000.0
        out.append(f"  {name:9} {cm3:6.1f} см³ {cm3 * of.LAYER_RHO:5.0f} г; площадки {len(held[name])}" + (f" ({', '.join(held[name])})" if held[name] else "")
                   + f"; стыков {len(mine)} ({', '.join(mine)}), головка винта в нём у {len(heads)}")
    return out, fails


def joint_masks(z, j):
    """(block, knot, recess, head column, insert column, a, c) on the grid points round a joint: the knot over the lap within KNOT_R less one voxel of its axis but for the head's
    recess, the recess as organic_frame.finish_piece cuts it, the screw's column on the head's side (within COL_HEAD_R of the screw's axis from the parting plane to ORGANIC_PAD_H) and
    on the insert's side (within COL_INS_R down to M3_PILOT_DEPTH and one voxel more); a and c along the bone and along the screw."""
    xs, ys, zs, vox = grid(z)
    r = math.hypot(of.KNOT_R, of.JOINT_LAP / 2) + 2 * vox
    sl = tuple(slice(int(np.searchsorted(g, p - r)), int(np.searchsorted(g, p + r, side="right"))) for g, p in zip((xs, ys, zs), j["P"]))
    X, Y, Z = np.meshgrid(xs[sl[0]], ys[sl[1]], zs[sl[2]], indexing="ij")
    R = np.stack([X - j["P"][0], Y - j["P"][1], Z - j["P"][2]], axis=-1)
    a, c, t = R @ j["e"], R @ j["s"], R @ j["t"]
    r_knot, r_screw = np.hypot(c, t), np.hypot(a, t)
    recess = (r_screw <= of.JOINT_RECESS_R) & (c >= hw.ORGANIC_PAD_H) & (c <= of.JOINT_RECESS_END)
    knot = (np.abs(a) <= of.JOINT_LAP / 2) & (r_knot <= of.KNOT_R - vox) & ~recess
    head_col = (r_screw <= COL_HEAD_R) & (c >= 0.0) & (c <= hw.ORGANIC_PAD_H)
    ins_col = (r_screw <= COL_INS_R) & (c < 0.0) & (c >= -(hw.M3_PILOT_DEPTH + vox))
    return sl, knot, recess, head_col, ins_col, a, c


def joint_checks(z):
    """Per joint: the knot is whole over the lap (but for the recess), the screw's column is whole on both sides, and nothing is in the driver's way: no solid voxel of any piece in the
    cylinder of radius HEAD_R about the screw's axis from WAY_FROM to WAY_TO, and every hose's and cable's surface (its centre line densified at STRAND_MARK_STEP, its radius) stays
    out of that cylinder taken from STRAND_WAY_FROM, its ends included. A way that runs off the grid is judged on the part inside it (no layer stands outside the grid; the skeleton
    and the hardware are judged on the whole length by organic_frame.joint_driver_checks). Reads the joints and the fields, not the cut. Returns (lines, failures)."""
    xs, ys, zs, vox = grid(z)
    js = joints_of(z)
    out, fails = [], []
    if not js:
        return out, ["ORGANIC_JOINTS no joint saved with the field: nothing is checked"]
    solid = np.asarray(z["d_main"]) < 0
    pieces = of.piece_fields(z)
    strands = of.strands_of(z) if "strand_off" in z else []
    if not strands:
        fails.append("ORGANIC_JOINTS no hose or cable saved with the field: the drivers' ways are not checked against them")
    lines_ = [(name, of.densify(p, of.STRAND_MARK_STEP), r) for name, p, r, _g in strands]
    out.append(f"Стыки (ревизия 20, этап A): узел R {of.KNOT_R:g} на нахлёсте {of.JOINT_LAP:g} мм цел (все точки сетки ближе {of.KNOT_R - vox:g} мм к его оси, кроме гнезда головки); столбик винта цел: "
               f"со стороны головки R {COL_HEAD_R:g} от плоскости разъёма до {hw.ORGANIC_PAD_H:g} мм, со стороны вставки R {COL_INS_R:g} на {hw.M3_PILOT_DEPTH:g} мм и воксель; "
               f"гнездо головки R {of.JOINT_RECESS_R:g} от {hw.ORGANIC_PAD_H:g} до {of.JOINT_RECESS_END:g} мм; путь отвёртки R {of.HEAD_R:g} от {WAY_FROM:g} до {WAY_TO:g} мм по оси винта (для шлангов и кабелей от {STRAND_WAY_FROM:g} мм; путь, выходящий за сетку, судится на её части: "
               f"слоя вне сетки нет, каркас и железо на всей длине судит organic_frame.py):")
    for j in js:
        sl, knot, recess, head_col, ins_col, a, c = joint_masks(z, j)
        sg = solid[sl]
        for what, m, msg in (("knot", knot, "the knot is not whole"), ("head", head_col, "the screw's column is not whole on the head's side"),
                             ("insert", ins_col, "the screw's column is not whole on the insert's side")):
            if not m.any():
                fails.append(f"ORGANIC_JOINTS {j['name']}: the {what} side has no grid point: nothing is checked there" if what != "knot" else f"ORGANIC_JOINTS {j['name']}: the knot has no grid point: nothing is checked")
                continue
            miss = m & ~sg
            if miss.any():
                w = np.argwhere(miss)[0]
                p = (xs[sl[0]][w[0]], ys[sl[1]][w[1]], zs[sl[2]][w[2]])
                fails.append(f"ORGANIC_JOINTS {j['name']}: {msg}: {int(miss.sum())} of its {int(m.sum())} grid points are empty (one at {where_ru(p)})")
        halves = [float((knot & sg & side).sum()) / max(int((knot & side).sum()), 1) for side in (c > 0, c <= 0)]
        wsl, way = of.cylinder_mask(xs, ys, zs, j["P"], j["s"], of.HEAD_R, WAY_FROM, WAY_TO)
        if not way.any():
            fails.append(f"ORGANIC_JOINTS {j['name']}: the driver's way has no grid point: nothing is checked there")
            hits = {}
        else:
            hits = {p: int((d[wsl][way] < 0).sum()) for p, d in pieces.items()}
            fails += [f"ORGANIC_JOINTS {j['name']}: {p} has {k} voxels in the driver's way (radius {of.HEAD_R:g} about the screw's axis, {WAY_FROM:g} to {WAY_TO:g} mm out)"
                      for p, k in hits.items() if k]
        best = (math.inf, None)
        for name, pts, r in lines_:
            R = pts - j["P"]
            cs = R @ j["s"]
            rs = np.sqrt(np.maximum((R ** 2).sum(axis=1) - cs ** 2, 0.0))
            # the distance from each point of the centre line to the driver's cylinder (capped: beyond an end it is measured to the end's disc), less the strand's radius
            gap = float(np.hypot(np.maximum(np.maximum(STRAND_WAY_FROM - cs, cs - WAY_TO), 0.0), np.maximum(rs - of.HEAD_R, 0.0)).min()) - r
            if gap < best[0]:
                best = (gap, name)
            if gap < 0:
                fails.append(f"ORGANIC_JOINTS {j['name']}: the {name} passes through the driver's way (its surface reaches {-gap:.1f} mm into the cylinder of radius {of.HEAD_R:g} about the "
                             f"screw's axis, {STRAND_WAY_FROM:g} to {WAY_TO:g} mm out)")
        out.append(f"  {j['name']:8} {j['a']:9}|{j['b']:9} головка в {j['head']:9} у {where_ru(j['P'])}: узел {int((knot & sg).sum())}/{int(knot.sum())} (половины {halves[0]:.2f} и {halves[1]:.2f}), "
                   f"столбик {int((head_col & sg).sum())}/{int(head_col.sum())} и {int((ins_col & sg).sum())}/{int(ins_col.sum())}, в гнезде {int((recess & sg).sum())} из {int(recess.sum())}; "
                   f"путь: точек {int(way.sum())}, вокселей слоя {sum(hits.values())}; ближе всех шланг или кабель "
                   + (f"{best[1]} в {best[0]:.1f} мм от цилиндра" if best[1] else "не записан ни один"))
    return out, fails


def positions(xyz, vox):
    """{position: (sides on the bed, height, turn)}: the segment with each of POSITIONS' directions up, turned about it by whole degrees, at the turn with the smallest larger side (the
    first such). A side is the span of the voxels' centres plus the cube's own width along it (vox times the sum of the direction's absolute components)."""
    from scipy.spatial import ConvexHull, QhullError
    out = {}
    rad = np.radians(BED_ANGLES.astype(float))
    co, si = np.cos(rad), np.sin(rad)
    for what, up in POSITIONS.items():
        up = np.asarray(up, dtype=float)
        up = up / np.linalg.norm(up)
        a = np.cross(up, (1.0, 0.0, 0.0) if abs(up[0]) < 0.9 else (0.0, 1.0, 0.0))
        a /= np.linalg.norm(a)
        b = np.cross(up, a)
        h = float(np.ptp(xyz @ up)) + vox * float(np.abs(up).sum())
        pa, pb = xyz @ a, xyz @ b
        if len(pa) > 3:                                   # a span is reached on the convex hull: only its corners are turned
            try:
                v = ConvexHull(np.column_stack([pa, pb])).vertices
                pa, pb = pa[v], pb[v]
            except QhullError:
                pass
        u = pa[None, :] * co[:, None] + pb[None, :] * si[:, None]
        w = -pa[None, :] * si[:, None] + pb[None, :] * co[:, None]
        da = np.abs(a[None, :] * co[:, None] + b[None, :] * si[:, None]).sum(axis=1)
        db = np.abs(-a[None, :] * si[:, None] + b[None, :] * co[:, None]).sum(axis=1)
        su = u.max(axis=1) - u.min(axis=1) + vox * da
        sv = w.max(axis=1) - w.min(axis=1) + vox * db
        best = None
        for k in range(len(BED_ANGLES)):
            sides = (float(su[k]), float(sv[k]))
            if best is None or max(sides) < max(best[0]) - 1e-6:
                best = (sides, h, int(BED_ANGLES[k]))
        out[what] = best
    return out


def bed_checks(z, limit=None):
    """The cut of z and bed_checks_of on it. Returns (lines, the cut's failures and the bed's, {segment: positions})."""
    res = cut(z)
    o, fl, fit = bed_checks_of(z, res, limit)
    return o, res["failures"] + fl, fit


def bed_checks_of(z, res, limit=None):
    """A segment must fit the bed (`limit`, frame_v0.MAX_PART by default) in at least one of POSITIONS: both sides and the height at most the limit. Every position's figures are
    reported. Returns (lines, failures, {segment: positions})."""
    lim = frame_v0.MAX_PART if limit is None else limit
    xs, ys, zs, vox = grid(z)
    names, seg = res["names"], res["seg"]
    out, fails, fit = [], [], {}
    if not names:
        return out, ["ORGANIC_SEGMENTS the field names no segment: nothing is put on the bed"], fit
    out.append(f"Сегменты на столе {lim:g} мм (сторона: размах центров вокселей плюс ширина кубика вдоль неё; поворот вокруг вертикали лучший из целых градусов):")
    for k, name in enumerate(names):
        idx = np.argwhere(seg == k)
        if not len(idx):
            fails.append(f"ORGANIC_SEGMENTS {name} has no voxel: it is not put on the bed")
            continue
        ps = positions(world(idx, xs, ys, zs), vox)
        fit[name] = ps
        ok = {w: max(v[0]) <= lim and v[1] <= lim for w, v in ps.items()}
        out.append(f"  {name:9} " + "; ".join(f"{POSITION_RU[w]}: {v[0][0]:.1f} x {v[0][1]:.1f} на столе, высота {v[1]:.1f}, поворот {v[2]}°" + ("" if ok[w] else " — НЕ помещается")
                                              for w, v in ps.items()))
        if not any(ok.values()):
            fails.append(f"ORGANIC_SEGMENTS {name} fits the bed ({lim:g} mm) in none of the four positions: "
                         + "; ".join(f"{w} {v[0][0]:.1f} x {v[0][1]:.1f}, {v[1]:.1f} tall" for w, v in ps.items()))
    return out, fails, fit


def split_checks(z, limit=None):
    """The cut and every check of it on the saved arrays. Returns (lines, failures, the cut)."""
    res = cut(z)
    xs, ys, zs, vox = grid(z)
    lines, fails = [], list(res["failures"])
    lines.append(f"Разрез куска main по {len(res['joints'])} стыкам: зона стыка — воксели main не дальше {ZONE_R:g} мм от оси узла и {of.JOINT_LAP / 2 + ZONE_MORE:g} мм от его центра вдоль кости; "
                 f"вне зон тела по граням, у каждого имя того сегмента, чьих вокселей зоны оно касается. Тел вне зон {len(res['bodies'])}:")
    for cm3, touched, centre in res["bodies"]:
        lines.append(f"  {cm3:7.2f} см³ у {where_ru(centre)}: касается " + (", ".join(touched) if touched else "ни одной зоны"))
    lines.append(f"Отставшие кусочки в зонах (меньше {LOOSE_MAX_MM3:g} мм³ на сегмент вместе, ни к какому сегменту не относятся): "
                 + ("; ".join(f"{n} {v:.1f} мм³ у {where_ru(p)}" for n, v, p in res["loose"]) if res["loose"] else "нет"))
    for o, fl in (segment_checks_of(z, res), joint_checks(z)):
        lines += [""] + o
        fails += fl
    o, fl, _fit = bed_checks_of(z, res, limit)
    lines += [""] + o
    fails += fl
    return lines, fails, res


def run(z, path, report=REPORT):
    """Cut the saved arrays z (read from `path`), run every check, write the report to `report`. Returns (the report's text, the exit status: 1 when a check fails)."""
    lines, fails, res = split_checks(z)
    vox = grid(z)[3]
    total = float((np.asarray(z["d_main"]) < 0).sum()) * vox ** 3 / 1000.0
    head = [f"СЕГМЕНТЫ ОРГАНИЧЕСКОГО СЛОЯ (ревизия 20, этап A, docs/plans/layer-split.md): кусок main {total:.1f} см³ разрезан на {len(res['names'])} сегментов по {len(res['joints'])} стыкам "
            f"(нахлёст {of.JOINT_LAP:g} мм, узел R {of.KNOT_R:g}, сетка {vox:g} мм; поле {os.path.relpath(path, os.path.dirname(HERE))}).",
            f"Отверстия стыка (проходное {hw.M3_CLEAR_D:g}, пилот вставки {hw.M3_PILOT_D:g}) и экспорт сегментов для печати — этап B; здесь вырезано только гнездо головки."]
    text = "\n".join(head + [""] + lines + [""] + (["ПРОВЕРКИ НЕ ПРОЙДЕНЫ:"] + ["  - " + f for f in fails] if fails else ["Все проверки пройдены."]))
    with open(report, "w", encoding="utf-8") as fh:
        fh.write(text + "\n")
    return text, 1 if fails else 0


def main():
    path = next((a for a in sys.argv[1:] if not a.startswith("--")), FIELD)
    if not os.path.exists(path):
        sys.exit(f"{path} is missing: run cad_b6/organic_frame.py first")
    zf = np.load(path)
    text, status = run({k: zf[k] for k in zf.files}, path)
    print(text)
    sys.exit(status)


if __name__ == "__main__":
    main()
