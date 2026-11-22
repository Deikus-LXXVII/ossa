#!/usr/bin/env python3
"""Prove that the organic layer's checks of revision 14b fail when the layer is wrong.

Loads the layer's saved field (out/organic/field.npz, written by organic_frame.py), damages a copy for each case and runs the check that should
catch it: organic_frame.field_checks (nothing beyond |X| 260, both rings whole, no material in io_zone, gpu_out_zone or the prism in front of the
card's outputs), organic_frame.bitten with ring_cut_failures (a ring cut by a carve), and zone_access (with the layer: a 40 mm bundle leaves each
zone; the hand that reaches the plug face of io_zone is not made smaller; an empty start or goal of the hand fails). The undamaged field must pass.

    .venv/bin/python cad_b6/test_organic.py            about two minutes (zone_access builds the skeleton and voxelises it)
    .venv/bin/python cad_b6/test_organic.py --quick    the field checks only, a few seconds

Revision 17: the checks of the layer's pieces (organic_frame.piece_checks: the arrays' layout, each piece one body holding its pads, the pieces GAP_PIECE apart, a piece
other than `main` fits the bed standing and turned about the vertical, nothing of the layer in front of psu_bulkhead's screw heads), each on a damaged copy of the saved
arrays; organic_manifest.py (a moved voxel of `main` is named, a piece in --expect may differ, no manifest is exit 2, an empty piece is not fingerprinted); and in the
full run organic_strength.load_failures (the own weight judged with the pushes).

Revision 19 (docs/plans/front-and-outline.md, parts B, E, F): material in front of the layer's own front limit (hw.LAYER_FRONT_Y) fails field_checks; organic_frame.member_checks
finds a strand cut through and a cross-thread whose strand is gone, and the undamaged layer's films have none torn; organic_frame.build_whole builds a film across an empty box
without the members that cross it and with none torn; organic_frame.bone_cut_failures fails a bone taken out of the field and a bone bitten for 40 mm in one run, and passes today's.

Revision 20, stage A (docs/plans/layer-split.md): organic_split.py's cut of `main` into segments and its checks (split_cases): a bridge between two segments outside a zone, a bone of a
segment cut through, a pad given to another segment, a joint's head in the segment that goes on first, a notch in a knot, a hole in a screw's column, the layer or a hose in a driver's
way, two segments merged into one that fits no position on the bed, loose bits over and under 20 mm3, a joint naming a segment the field does not have, no joint at all, and the
bed's limit; the undamaged field passes all of them. They replace the case that reported `main` against the bed without judging it.

One line per case: PASS/FAIL, name, the failure that was expected, what was reported. Exit status 1 if any case fails, or if the number of cases is not EXPECTED_CASES.
"""
from __future__ import annotations

import math
import os
import sys
import warnings

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import hardware as hw  # noqa: E402
import organic_frame as of  # noqa: E402

FIELD = os.path.join(os.path.dirname(HERE), "out", "organic", "field.npz")
# The number of cases a run records, pinned so that a reviewer sees it change in the diff that adds or removes cases (quick: the field and piece cases only).
EXPECTED_CASES = {"quick": 82, "full": 104}       # revision 18: 32 and 51 before; the plug's room, the four new checks of the saved arrays, the cross-threads' rule, and in the full run the probes' solver cases.
                                                 # Revision 19: 43 and 65 before; nine added (the layer's front limit; five of whole strands and cross-threads; three of bones that vanish)
                                                 # Revision 20, stage A: 52 and 74 before; thirty-one added (organic_split's cut and checks, its exit status, and after the review the paths that had no case and organic_frame.joint_driver_checks), one replaced by them (main reported, not judged, against the bed)
RESULTS: list[tuple[bool, str]] = []


def first_match(failures, *needles):
    for line in failures:
        if all(n in line for n in needles):
            return line
    return None


def case(name, expected, failures, *needles):
    """Record PASS when a failure containing every needle was reported."""
    got = first_match(failures, *needles)
    RESULTS.append((got is not None, name))
    print(f"{'PASS' if got else 'FAIL'}  {name}\n      expected: {expected}\n      reported: "
          f"{got if got else 'NOTHING MATCHING (' + str(len(failures)) + ' other failures: ' + '; '.join(failures[:3]) + ')'}")


def check(name, ok, expected, reported):
    RESULTS.append((bool(ok), name))
    print(f"{'PASS' if ok else 'FAIL'}  {name}\n      expected: {expected}\n      reported: {reported}")


def grid_index(f, p):
    return tuple(int(round((c - g[0]) / (g[1] - g[0]))) for c, g in zip(p, (f["xs"], f["ys"], f["zs"])))


def ball_mask(f, centre, r):
    """(slices, mask) of the grid points within r of centre."""
    lo, hi = grid_index(f, np.array(centre) - r), grid_index(f, np.array(centre) + r)
    sl = tuple(slice(max(a, 0), b + 1) for a, b in zip(lo, hi))
    X, Y, Z = np.meshgrid(f["xs"][sl[0]], f["ys"][sl[1]], f["zs"][sl[2]], indexing="ij")
    return sl, (X - centre[0]) ** 2 + (Y - centre[1]) ** 2 + (Z - centre[2]) ** 2 <= r * r


def damaged(f, how):
    """A copy of the field dict with its d changed by how(d)."""
    g = dict(f)
    g["d"] = f["d"].copy()
    how(g)
    return g


def damaged_piece(f, piece, how):
    """A copy of the field dict with the field of `piece` (d_<piece>) changed by how(d)."""
    g = dict(f)
    g["d_" + piece] = f["d_" + piece].copy()
    how(g["d_" + piece])
    return g


def field_fails(g):
    return of.field_checks(g["d"], g["xs"], g["ys"], g["zs"])[1]


def put_material(g, box_bs):
    """Material (d = -1) at the grid points of a 6 mm cube at the centre of a board-space box."""
    c = [(box_bs[0] + box_bs[1]) / 2, (box_bs[2] + box_bs[3]) / 2, (box_bs[4] + box_bs[5]) / 2]
    sl, m = ball_mask(g, hw.bp(*c), 3.0)
    g["d"][sl][m] = -1.0


def field_cases(f):
    _lines, fails = of.field_checks(f["d"], f["xs"], f["ys"], f["zs"])
    check("the undamaged layer passes its field checks", not fails, "no failure", fails or "none")
    rings = of.ring_lines()

    def beyond(g):                                       # a lump 5 mm beyond the right fan's outer face, beside the ring
        p = rings["ring_R"][len(rings["ring_R"]) // 4]
        sl, m = ball_mask(g, (hw.ENVELOPE_FAN_X + 5.0, p[1], p[2]), 3.0)
        g["d"][sl][m] = -1.0
    case("material beyond |X| 260", "слой выходит за |X| 260", field_fails(damaged(f, beyond)), "слой выходит за |X|")

    def cut(g):                                          # the left ring cut through: a gap 16 mm long
        p = rings["ring_L"][len(rings["ring_L"]) // 3]
        sl, m = ball_mask(g, p, 8.0 + of.RING_R)
        g["d"][sl][m] = 1.0
    case("the left ring cut through", "кольцо ring_L не цело", field_fails(damaged(f, cut)), "кольцо ring_L не цело")

    def notch(g):                                        # the right ring notched 3.5 mm deep from outside, as a carve of GAP_HW from a 2 mm rod 9.5 mm from its axis would
        line = rings["ring_R"]
        i = len(line) // 2
        p, t = line[i], line[i + 1] - line[i - 1]
        w = np.cross(t, [1.0, 0.0, 0.0])
        w /= np.linalg.norm(w)
        c = p + 9.5 * w
        sl, m = ball_mask(g, c, 12.0)
        X, Y, Z = np.meshgrid(g["xs"][sl[0]], g["ys"][sl[1]], g["zs"][sl[2]], indexing="ij")
        rod = np.sqrt((Y - c[1]) ** 2 + (Z - c[2]) ** 2) - 2.0          # a rod along X through c
        g["d"][sl] = np.maximum(g["d"][sl], of.GAP_HW - rod)
    case("the right ring notched 3.5 mm deep", "кольцо ring_R не цело", field_fails(damaged(f, notch)), "кольцо ring_R не цело")
    for name, box in of.EMPTY_BOXES.items():
        case(f"material in {name}", f"слой стоит в {name}", field_fails(damaged(f, lambda g, b=box: put_material(g, b))), f"слой стоит в {name}")

    def ahead(g):                                        # revision 19 (part B.3): a lump 3 mm in front of the layer's front limit, at X 0 by the bone `card`
        p = of.bp(of.CARD_BONE_U + 1, of.CARD_BONE_N + 1, 0.0)
        sl, m = ball_mask(g, (0.0, hw.LAYER_FRONT_Y - 3.0, p[2]), 2.0)
        g["d"][sl][m] = -1.0
    case(f"material in front of the layer's front limit Y {hw.LAYER_FRONT_Y:g}", f"слой стоит перед своей передней границей Y {hw.LAYER_FRONT_Y:g}",
         field_fails(damaged(f, ahead)), "слой стоит перед своей передней границей")

    # the left ring cut through by a carve: bitten finds the run of its centre line outside the layer and ring_cut_failures makes it a failure (the full build's path)
    from types import SimpleNamespace
    _members, lines = of.bone_members()
    hware = {k: v for k, v in hw.build_hardware().items() if k in hw.FAN_SIDE_NAMES}
    whole = SimpleNamespace(d=f["d"], xs=f["xs"], ys=f["ys"], zs=f["zs"], vox=float(f["xs"][1] - f["xs"][0]))
    rings = {k: lines[k] for k in ("ring_L", "ring_R")}
    got = of.ring_cut_failures(of.bitten(whole, rings, [], hware))
    check("the undamaged rings are not cut (bitten)", not got, "no failure", got or "none")
    g = damaged(f, cut)
    cut_F = SimpleNamespace(d=g["d"], xs=g["xs"], ys=g["ys"], zs=g["zs"], vox=whole.vox)
    case("the left ring cut by a carve (bitten)", "кольцо ring_L перерезано", of.ring_cut_failures(of.bitten(cut_F, rings, [], hware)), "кольцо ring_L перерезано")

    # revision 19 (part F): a named bone cannot vanish. Every bone of both pieces, the field as saved
    bones = {**lines, **of.panel_frame()[1]}
    got = of.bone_cut_failures(of.bitten(whole, bones, [], hware), bones)
    check(f"today's {len(bones)} bones pass part F (no run outside the layer over {of.BONE_BITTEN_MAX:g} mm, none more than half outside)", not got, "no failure", got or "none")

    def no_card(g):                                      # the bone `card` taken out of the field: nothing within its end radius and two voxels of its centre line
        for p in sc_spline(of.CARD, 3.0):
            sl, m = ball_mask(g, p, of.BONE_R["card"][0] + 2 * whole.vox)
            g["d"][sl][m] = 1.0
    g = damaged(f, no_card)
    gone_F = SimpleNamespace(d=g["d"], xs=g["xs"], ys=g["ys"], zs=g["zs"], vox=whole.vox)
    case("the bone `card` taken out of the field", "ORGANIC_BONES card: a run of ... mm ... outside the layer", of.bone_cut_failures(of.bitten(gone_F, {"card": lines["card"]}, [], hware), lines),
         "ORGANIC_BONES card", "outside the layer")
    lip0 = np.array(of.bp(of.LIP_U - 1, of.FACE_N + 1, 0.0))

    def bite(g):                                         # the lip, straight along X between its middle control points (X -60..60), cut for 40 mm: X -20..20, 12 mm round its centre line
        X, Y, Z = g["xs"][:, None, None], g["ys"][None, :, None], g["zs"][None, None, :]
        g["d"][...] = np.where((np.abs(X) <= 20.0) & (np.abs(Y - lip0[1]) <= 12.0) & (np.abs(Z - lip0[2]) <= 12.0), np.maximum(g["d"], 1.0), g["d"])
    g = damaged(f, bite)
    bite_F = SimpleNamespace(d=g["d"], xs=g["xs"], ys=g["ys"], zs=g["zs"], vox=whole.vox)
    case("the lip bitten for 40 mm in one run (X -20..20)", f"ORGANIC_BONES lip: a run of ... mm ... (at most {of.BONE_BITTEN_MAX:g})",
         of.bone_cut_failures(of.bitten(bite_F, {"lip": lines["lip"]}, [], hware), lines), "ORGANIC_BONES lip: a run of", f"at most {of.BONE_BITTEN_MAX:g}")

    # the bisections of the bundle and of the hand report the true largest value up to their limit, the limit included
    import zone_access as za
    bad = [(t, za.largest(lambda r, t=t: r <= t, 10, 60)) for t in range(0, 80) if za.largest(lambda r, t=t: r <= t, 10, 60) != (0 if t < 10 else min(t, 60))]
    check("largest(): the true largest radius from 10 up to the limit of 60, 0 below 10", not bad, "no mismatch for thresholds 0..79", bad or "none")


def sc_spline(ctrl, step):
    return of.sc.spline(ctrl, step=step)


def without_member(f, k):
    """A copy of the field dict with the k-th saved strand or cross-thread taken out of the member arrays."""
    off = f["member_off"]
    keep = [i for i in range(len(off) - 1) if i != k]
    g = dict(f)
    g["member_pts"] = np.concatenate([f["member_pts"][off[i]:off[i + 1]] for i in keep])
    g["member_off"] = np.cumsum([0] + [int(off[i + 1] - off[i]) for i in keep]).astype(np.int64)
    for key in ("member_piece", "member_kind", "member_id", "member_join"):
        g[key] = f[key][keep]
    return g


def revision19_cases(f):
    """Revision 19 (part E): no torn strand or cross-thread. member_checks on the saved arrays, and build_whole on a small film."""
    _l, fails = of.member_checks(f)
    rows = of.members_of(f)
    check("the undamaged layer's strands and cross-threads are all whole", not fails and len(rows.get("main", [])) > 0 and len(rows.get("rear_panel", [])) > 0,
          "no failure; members saved for main and rear_panel", f"{fails or 'none'}; " + ", ".join(f"{k} {len(v)}" for k, v in rows.items()))
    kinds, pieces, off = [str(k) for k in f["member_kind"]], [str(p) for p in f["member_piece"]], f["member_off"]
    k = next(i for i in range(len(kinds)) if kinds[i] == "strand" and pieces[i] == "main")
    sid = int(f["member_id"][k])
    line = f["member_pts"][off[k]:off[k + 1]]
    mid = line[len(line) // 2]

    def box(d):                                          # a box 16 mm each way round the strand's middle: the strand is cut through
        sl, m = ball_mask(f, mid, 8.0 * math.sqrt(3.0))
        X, Y, Z = np.meshgrid(f["xs"][sl[0]], f["ys"][sl[1]], f["zs"][sl[2]], indexing="ij")
        inside = (np.abs(X - mid[0]) <= 8.0) & (np.abs(Y - mid[1]) <= 8.0) & (np.abs(Z - mid[2]) <= 8.0)
        d[sl] = np.where(inside, np.maximum(d[sl], 1.0), d[sl])
    case(f"a strand of main (id {sid}) cut through by a 16 mm box at its middle (X {mid[0]:.1f}, Y {mid[1]:.1f}, Z {mid[2]:.1f})",
         f"ORGANIC_MEMBERS main: the strand {sid} is not whole: strand cut", of.member_checks(damaged_piece(f, "main", box))[1], f"the strand {sid} is not whole: strand cut")
    # the shortest cross-thread: within MEMBER_END of an end the layer within a voxel is enough, and a cross-thread under 8 mm long was all end (the review of revision 19)
    arc = {i: float(np.linalg.norm(np.diff(f["member_pts"][off[i]:off[i + 1]], axis=0), axis=1).sum()) for i in range(len(kinds)) if kinds[i] == "link" and pieces[i] == "main"}
    ks_ = min(arc, key=arc.get)
    short = f["member_pts"][off[ks_]:off[ks_ + 1]]
    smid, shid = short[len(short) // 2], int(f["member_id"][ks_])

    tang = (short[-1] - short[0]) / np.linalg.norm(short[-1] - short[0])

    def nick(d):                                         # a slice 3 mm thick across the cross-thread at its middle, 7 mm round its axis: it is cut through, and what stands either side
        sl, m = ball_mask(f, smid, 7.0)                  # of the cut is within a voxel of the centre line (a 5 mm box is found by the end rule too: nothing is left within a voxel)
        X, Y, Z = np.meshgrid(f["xs"][sl[0]], f["ys"][sl[1]], f["zs"][sl[2]], indexing="ij")
        along = (X - smid[0]) * tang[0] + (Y - smid[1]) * tang[1] + (Z - smid[2]) * tang[2]
        d[sl] = np.where(m & (np.abs(along) <= 1.5), np.maximum(d[sl], 1.0), d[sl])
    case(f"the shortest cross-thread of main (id {shid}, {arc[ks_]:.1f} mm) cut through by a 3 mm slice at its middle", f"ORGANIC_MEMBERS main: the cross-thread {shid} is not whole: cross-thread cut",
         of.member_checks(damaged_piece(f, "main", nick))[1], f"the cross-thread {shid} is not whole: cross-thread cut")
    j = next(i for i in range(len(kinds)) if kinds[i] == "link" and pieces[i] == "main")
    lid, strand = int(f["member_id"][j]), int(f["member_join"][j][0])
    ks = next(i for i in range(len(kinds)) if int(f["member_id"][i]) == strand and pieces[i] == "main")
    case(f"a cross-thread of main (id {lid}) whose strand {strand} is gone from the saved members", f"ORGANIC_MEMBERS main: the cross-thread {lid} is not whole: cross-thread on a strand that is cut or gone",
         of.member_checks(without_member(f, ks))[1], f"the cross-thread {lid} is not whole", "on a strand that is cut or gone")
    # build_whole on a small film: two straight bones 100 mm apart, 8 strands and 6 cross-threads between them, an empty box across the strands near bone A (Y 10..20, X 30..90): it cuts
    # strands and none of the cross-threads (they stand a quarter to three quarters along their strands), so a cross-thread goes only because its strand went
    vox = of.VOX
    a_ctrl = [(0.0, 0.0, 0.0), (60.0, 0.0, 0.0), (120.0, 0.0, 0.0)]
    b_ctrl = [(0.0, 100.0, 0.0), (60.0, 100.0, 0.0), (120.0, 100.0, 0.0)]
    film = of.film_members(a_ctrl, b_ctrl, 8, seed=5, r_a=6.0, r_b=6.0, sag=(0.0, 0.0, 1.0), sag_mm=4.0, links=6)
    empty = (30.0, 90.0, 10.0, 20.0, -20.0, 20.0)
    grid = [np.arange(lo, hi + vox / 2, vox, dtype=np.float32) for lo, hi in ((-20.0, 140.0), (-20.0, 120.0), (-25.0, 25.0))]

    def make(kept):
        F = of.Field.__new__(of.Field)
        F.vox, (F.xs, F.ys, F.zs) = vox, grid
        F.d = np.full((len(grid[0]), len(grid[1]), len(grid[2])), 1e9, dtype=np.float32)
        for fm in kept:
            for m in fm:
                F.add(m)
        F.carve_world_box(empty, 0.0)
        return F
    F, kept, rows, rec = of.build_whole(make, [film])
    raw = of.film_rows([film])

    def depth_in(line):                                  # how deep the centre line goes into the empty box (negative: it stays outside by that much)
        p = np.asarray(line, dtype=float)
        inside = np.minimum.reduce([p[:, 0] - empty[0], empty[1] - p[:, 0], p[:, 1] - empty[2], empty[3] - p[:, 1], p[:, 2] - empty[4], empty[5] - p[:, 2]])
        return float(inside.max())
    crossing = {r[0] for r in raw if depth_in(r[2]) > 2 * vox}
    near_box = {r[0] for r in raw if depth_in(r[2]) > -vox}
    others = {rid: why for rid, why in rec["gone"].items() if rid not in near_box}
    torn_now = of.torn_rows(F.d, F.xs, F.ys, F.zs, rows)
    check(f"a film across an empty box is built without the members that cross it and with none torn ({len(raw)} made, {len(crossing)} cross the box, {len(rec['gone'])} taken out, "
          f"{rec['builds']} builds)",
          crossing and crossing <= set(rec["gone"]) and others and all(w == "cross-thread on a strand that is cut or gone" for w in others.values()) and not torn_now
          and not any(depth_in(r[2]) > 0 for r in rows) and 0 < len(rows) < len(raw) and rec["builds"] <= of.MAX_BUILDS,
          "every member crossing the box taken out, and cross-threads on a strand that went (at least one); none torn in the built field; some kept",
          f"gone {sorted(rec['gone'].items())}; crossing {sorted(crossing)}; torn after {torn_now or 'none'}; kept {len(rows)} of {len(raw)}")


def piece_cases(f):
    """Revision 17: the checks of the pieces on damaged copies of the saved arrays."""
    pieces = [str(p) for p in f["pieces"]]
    lines, fails, _joined = of.piece_checks(f)
    check("the undamaged pieces pass: main and rear_panel, each one body holding its pads, apart, the panel on the bed, six screw heads free",
          not fails and pieces == ["main", "rear_panel"] and len(f["heads"]) == 6, "no failure; pieces main, rear_panel; 6 heads", f"{fails or 'none'}; pieces {pieces}; {len(f['heads'])} heads")
    xs, ys, zs = f["xs"], f["ys"], f["zs"]

    def split(d):                                        # a slot 6 mm wide through the panel at X 0, over its whole height and depth
        d[np.abs(xs) <= 3.0] = np.maximum(d[np.abs(xs) <= 3.0], 1.0)
    case("the rear panel cut in two at X 0", "ORGANIC_PIECES rear_panel is not one body", of.body_checks(damaged_piece(f, "rear_panel", split))[1], "ORGANIC_PIECES rear_panel is not one body")
    names = [str(n) for n in f["names"]]
    i = names.index("panel_hip_R")
    q, n = f["pads"][i][:3], f["pads"][i][3:]

    def unpad(d):                                        # the pad's disc and knot taken away: nothing of the panel within 12 mm of the disc's middle
        sl, m = ball_mask(f, q + n * of.PAD_H / 2, 12.0)
        d[sl] = np.where(m, np.maximum(d[sl], 1.0), d[sl])
    case("the panel's pad panel_hip_R with its disc and knot gone", "ORGANIC_PIECES panel_hip_R: the pad is not joined to the body of the piece rear_panel",
         of.body_checks(damaged_piece(f, "rear_panel", unpad))[1], "ORGANIC_PIECES panel_hip_R: the pad is not joined")
    idx = np.argwhere(f["d_main"] < 0)
    a = idx[np.argmax(idx[:, 1])]                        # main's rearmost voxel; the one behind it is outside main

    def touch(d):                                        # one voxel of the panel right behind it: voxel centres 1.5 mm apart, the solids touch
        d[a[0], a[1] + 1, a[2]] = -1.0
    case(f"a voxel of the panel touching main (behind its rearmost voxel at X {xs[a[0]]:.1f}, Y {ys[a[1]]:.1f}, Z {zs[a[2]]:.1f})",
         "ORGANIC_PIECES main and rear_panel are 0.00 mm apart ..., they must keep 3 less one voxel", of.gap_checks(damaged_piece(f, "rear_panel", touch))[1],
         "ORGANIC_PIECES main and rear_panel are 0.00 mm apart", "less one voxel")
    # the bed (revision 17, second step): the panel stands as built and is turned about the vertical; it fits when some whole degree fits
    lim, vox = of.frame_v0.MAX_PART, float(xs[1] - xs[0])
    fit0 = of.bed_fit(f["d_rear_panel"], xs, ys, zs)
    check("today's rear panel fits the bed standing and turned, at about 45 degrees (it is wider than the bed along X)",
          fit0["any_fits"] and fit0["fits"] and min(abs(fit0["angle"] - 45), abs(fit0["angle"] - 135)) <= 10 and of.piece_extents(f["d_rear_panel"], xs, ys, zs)[0][1]
          - of.piece_extents(f["d_rear_panel"], xs, ys, zs)[0][0] > lim and not any("rear_panel" in x for x in of.bed_checks(f)[1]),
          f"fits at 45 +- 10 (or 135 +- 10) degrees, X over {lim:g}, no failure",
          f"{fit0['angle']} degrees: {fit0['u']:.1f} x {fit0['v']:.1f}, {fit0['height']:.1f} tall; failures {of.bed_checks(f)[1] or 'none'}")
    pidx = np.argwhere(f["d_rear_panel"] < 0)
    b = pidx[np.argmax(pidx[:, 0])]                      # the panel's rightmost voxel

    def lump(k):                                         # a lump of k voxels on the panel's right end, along +X from its rightmost voxel
        def how(d):
            d[b[0]:b[0] + k + 1, b[1], b[2]] = -1.0
        return damaged_piece(f, "rear_panel", how)

    def fits_with(k):
        return of.bed_fit(lump(k)["d_rear_panel"], xs, ys, zs)["any_fits"]
    lo_k, hi_k = 0, 1                                    # the shortest lump that no whole degree fits (the extents only grow with k): bisection
    while fits_with(hi_k) and hi_k < len(xs) - b[0] - 1:
        lo_k, hi_k = hi_k, 2 * hi_k
    while hi_k - lo_k > 1:
        mid = (lo_k + hi_k) // 2
        lo_k, hi_k = (mid, hi_k) if fits_with(mid) else (lo_k, mid)
    fit_k = of.bed_fit(lump(hi_k)["d_rear_panel"], xs, ys, zs)
    got = of.bed_checks(lump(hi_k))[1]
    # the old case (first build: a lump 6 mm beyond the right end took the X extent from 289.5 to 295.5, 5.5 over the bed) rewritten to the same strictness: the shortest
    # lump on the end that no angle fits fails the check, one voxel shorter passes it, and it fails by less than two voxels
    check(f"a lump on the rear panel's right end: {hi_k * vox:.1f} mm, the shortest that no whole degree fits, fails the bed; {lo_k * vox:.1f} mm passes",
          fits_with(lo_k) and not fit_k["any_fits"] and max(fit_k["u"], fit_k["v"]) <= lim + 2 * vox
          and first_match(got, "ORGANIC_PIECES rear_panel does not fit the bed at any whole degree") is not None,
          f"fails at {hi_k} voxels by under {2 * vox:g} mm, passes at {lo_k}",
          f"{fit_k['angle']} degrees: {fit_k['u']:.2f} x {fit_k['v']:.2f}; {first_match(got, 'ORGANIC_PIECES rear_panel') or 'NOTHING'}")
    # a turned voxel is wider than a voxel: a straight row whose centres span 408 mm measures 290.00 at 45 degrees by "span plus one voxel" and 290.62 by its cubes
    row = np.full(f["d_rear_panel"].shape, 1.0, dtype=np.float32)
    n_row = int(round(408.0 / vox)) + 1
    row[10:10 + n_row, 100, 100] = -1.0
    fit_row = of.bed_fit(row, xs, ys, zs)
    check(f"a straight row of {n_row} voxels (centres {(n_row - 1) * vox:g} mm apart end to end) is over the bed at every angle once the voxels' own width when turned is counted",
          not fit_row["any_fits"] and abs(max(fit_row["u"], fit_row["v"]) - ((n_row - 1) * vox + 2 * vox) * math.sqrt(0.5)) < 0.01,
          f"fits no angle; at 45 degrees {((n_row - 1) * vox + 2 * vox) * math.sqrt(0.5):.2f} mm", f"{fit_row['angle']} degrees: {fit_row['u']:.2f} x {fit_row['v']:.2f}, fits {fit_row['any_fits']}")
    fy = int(pidx[:, 1].min())
    iy = int(np.searchsorted(ys, ys[fy] - 260.0))
    bz = pidx[np.argmin(pidx[:, 1])]

    def longer(d):                                       # the panel lengthened 260 mm forward (along -Y) from its frontmost voxel: 321 wide and about 305 deep fits no angle
        d[bz[0], iy:fy + 1, bz[2]] = -1.0
    g = damaged_piece(f, "rear_panel", longer)
    fit_y = of.bed_fit(g["d_rear_panel"], xs, ys, zs)
    case(f"the rear panel lengthened 260 mm along -Y (at best {fit_y['angle']} degrees: {fit_y['u']:.0f} x {fit_y['v']:.0f})",
         "ORGANIC_PIECES rear_panel does not fit the bed at any whole degree about the vertical", of.bed_checks(g)[1],
         "ORGANIC_PIECES rear_panel does not fit the bed at any whole degree")
    tz = pidx[np.argmax(pidx[:, 2])]
    top = int(np.searchsorted(zs, zs[int(pidx[:, 2].min())] + lim + 3 * vox))

    def taller(d):                                       # a strand up from the panel's topmost voxel until it is 290 + 3 voxels tall, standing as built
        d[tz[0], tz[1], tz[2]:top + 1] = -1.0
    g = damaged_piece(f, "rear_panel", taller)
    case(f"the rear panel made {of.bed_fit(g['d_rear_panel'], xs, ys, zs)['height']:.1f} mm tall (it is printed standing)",
         "ORGANIC_PIECES rear_panel does not fit the bed ... tall", of.bed_checks(g)[1] if top < len(zs) else ["the grid is too low for this case"],
         "ORGANIC_PIECES rear_panel does not fit the bed at any whole degree", "mm tall")
    # revision 20: main is printed as segments and judged against the bed in organic_split.py (split_cases: every segment in some position, a merged segment fits none, the limit bites)
    h0 = f["heads"][0]

    def in_head(d):                                      # a lump of the panel 20 mm behind the first screw head, on its axis
        sl, m = ball_mask(f, h0[:3] + h0[3:] * 10.0, 2.0)
        d[sl] = np.where(m, -1.0, d[sl])
    case(f"a lump of the panel 10 mm behind the screw head at X {h0[0]:.1f}, Z {h0[2]:.1f}", "ORGANIC_PIECES rear_panel has ... voxels in the way of the screw head",
         of.head_checks(damaged_piece(f, "rear_panel", in_head))[1], "ORGANIC_PIECES rear_panel has", "in the way of the screw head")
    case("no screw head found on the bulkhead is a failure, not a pass", "ORGANIC_PIECES no screw head found", of.head_checks(dict(f, heads=np.zeros((0, 6))))[1],
         "ORGANIC_PIECES no screw head found")
    off = np.array([[0.0, float(ys[-1]) + 100.0, 50.0, 0.0, 1.0, 0.0]])
    case("a screw head whose cylinder lies off the grid is a failure, not a pass", "ORGANIC_PIECES the cylinder behind the head ... has no grid point",
         of.head_checks(dict(f, heads=off))[1], "ORGANIC_PIECES the cylinder behind the head", "has no grid point")
    # the arrays' layout (revision 17, second step): each check of the pieces passes when it has nothing to judge, so piece_checks fails first
    case("a field with no piece is a failure, not a pass", "ORGANIC_PIECES the field has no piece", of.piece_checks(dict(f, pieces=np.array([], dtype=str)))[1],
         "ORGANIC_PIECES the field has no piece")
    sm = np.argwhere(f["d_main"] < 0)[0]

    def unmin(g):                                        # one voxel of main taken out of d only: d is no longer the minimum of the pieces' fields
        g["d"][tuple(sm)] = 1.0
    case(f"d with one voxel of main taken out (X {xs[sm[0]]:.1f}, Y {ys[sm[1]]:.1f}, Z {zs[sm[2]]:.1f}), the pieces' fields as they are",
         "ORGANIC_PIECES d is not the minimum of the pieces' fields: 1 voxels differ", of.piece_checks(damaged(f, unmin))[1],
         "ORGANIC_PIECES d is not the minimum of the pieces' fields: 1 voxels differ")
    case(f"the last pad ({names[-1]}) without its piece in pad_piece", f"ORGANIC_PIECES the pad {names[-1]} names no piece",
         of.piece_checks(dict(f, pad_piece=f["pad_piece"][:-1]))[1], f"ORGANIC_PIECES the pad {names[-1]} names no piece")
    case("a field that names the piece main and holds no d_main", "ORGANIC_PIECES the field names the piece main but has no field d_main",
         of.piece_checks({k: f[k] for k in f if k != "d_main"})[1], "ORGANIC_PIECES the field names the piece main but has no field d_main")


def split_cases(f):
    """Revision 20, stage A (docs/plans/layer-split.md): organic_split's cut of `main` into segments and its checks, each on a damaged copy of the saved arrays."""
    import organic_split as osp
    from scipy.spatial import cKDTree
    lim = of.frame_v0.MAX_PART
    _lines, fails, res = osp.split_checks(f)
    names, seg, zone = res["names"], res["seg"], res["zone"]
    js = {j["name"]: j for j in res["joints"]}
    _l, _fl, fits = osp.bed_checks(f)
    check(f"the undamaged layer passes organic_split: {len(names)} segments, {len(js)} joints, every knot, column and driver's way whole and free, every segment on the bed in some position",
          not fails and names == list(of.SEGMENTS) and sorted(js) == sorted(hw.ORGANIC_JOINTS) and set(fits) == set(names)
          and all(any(max(v[0]) <= lim and v[1] <= lim for v in ps.values()) for ps in fits.values()),
          "no failure; SEGMENTS' eight names; hw.ORGANIC_JOINTS' thirteen joints; each segment fits in some position", f"{fails or 'none'}; {names}; {sorted(js)}")
    xs, ys, zs = (np.asarray(f[k], dtype=float) for k in ("xs", "ys", "zs"))

    def outside(name):                                   # the voxels of a segment outside every zone, and their centres
        idx = np.argwhere((seg == names.index(name)) & (zone < 0))
        return idx, np.stack([xs[idx[:, 0]], ys[idx[:, 1]], zs[idx[:, 2]]], axis=1)
    ia, pa = outside("post_R")
    ib, pb = outside("rail_R")
    dd, kk = cKDTree(pb).query(pa)
    i = int(np.argmin(dd))
    A, B = ia[i], ib[kk[i]]

    def bridge(d):                                       # a bar 3 voxels thick from post_R's voxel nearest rail_R to rail_R's (the right post's foot and the rail do not join)
        for t in np.linspace(0.0, 1.0, 2 * int(np.abs(B - A).max()) + 1):
            c = np.round(A + (B - A) * t).astype(int)
            d[c[0] - 1:c[0] + 2, c[1] - 1:c[1] + 2, c[2] - 1:c[2] + 2] = -1.0
    case(f"a bridge of solid voxels outside the zones from post_R to rail_R ({dd[i]:.1f} mm, X {pa[i][0]:.1f}, Y {pa[i][1]:.1f}, Z {pa[i][2]:.1f})",
         "ORGANIC_SEGMENTS rail_R and post_R are joined outside a joint", osp.segment_checks(damaged_piece(f, "main", bridge))[1], "ORGANIC_SEGMENTS rail_R and post_R are joined outside a joint")
    post = of.front_sweep(1)
    p110 = np.array(of.at_z(post[0], post[3], 110.0))

    def sever(d):                                        # the right front post cut through at Z 110, between front_low (Z 60) and the post's joint (Z 150)
        sl, m = ball_mask(f, p110, 12.0)
        d[sl] = np.where(m, np.maximum(d[sl], 1.0), d[sl])
    case(f"the right front post cut through at Z 110 (X {p110[0]:.1f}, Y {p110[1]:.1f}): post_R falls in two bodies", "ORGANIC_SEGMENTS post_R is not one body",
         osp.segment_checks(damaged_piece(f, "main", sever))[1], "ORGANIC_SEGMENTS post_R is not one body")
    pnames = [str(n) for n in f["names"]]
    ps = [str(x) for x in f["pad_segment"]]
    ps[pnames.index("front_post_R")] = "rail_R"
    case("the pad front_post_R's row given to rail_R", "ORGANIC_SEGMENTS the pad front_post_R is meant for rail_R, and its join point ... is in post_R",
         osp.segment_checks(dict(f, pad_segment=np.array(ps)))[1], "ORGANIC_SEGMENTS the pad front_post_R is meant for rail_R", "is in post_R")
    jnames = [str(n) for n in f["joint_names"]]
    heads = [str(x) for x in f["joint_head"]]
    heads[jnames.index("post_R")] = "post_R"
    case("the joint post_R with its head in post_R, which goes on before corner_R", "ORGANIC_JOINTS post_R: the head is in post_R, which goes on before corner_R",
         osp.segment_checks(dict(f, joint_head=np.array(heads)))[1], "ORGANIC_JOINTS post_R: the head is in post_R, which goes on before corner_R")
    j = js["card_R"]
    at = j["P"] - j["t"] * (of.KNOT_R - 2.0)

    def notch(d):                                        # a ball of 3 mm 2 mm under the knot's surface, in the middle of the lap
        sl, m = ball_mask(f, at, 3.0)
        d[sl] = np.where(m, np.maximum(d[sl], 1.0), d[sl])
    case("a notch in the lap of card_R's knot (a 3 mm ball 2 mm under its surface)", "ORGANIC_JOINTS card_R: the knot is not whole", osp.joint_checks(damaged_piece(f, "main", notch))[1],
         "ORGANIC_JOINTS card_R: the knot is not whole")
    j = js["low_L"]
    sl, _knot, _rec, head_col, _ins, a_, _c = osp.joint_masks(f, j)
    w = np.argwhere(head_col)[int(np.argmax(np.abs(a_[head_col])))]
    gi = tuple(s_.start + int(v) for s_, v in zip(sl, w))

    def hole(d):                                         # the column's grid point farthest from the screw's axis along the bone, emptied
        d[gi] = 1.0
    case(f"a hole beside low_L's screw: the grid point of its column {float(np.abs(a_[head_col]).max()):.1f} mm from the axis emptied",
         "ORGANIC_JOINTS low_L: the screw's column is not whole on the head's side", osp.joint_checks(damaged_piece(f, "main", hole))[1],
         "ORGANIC_JOINTS low_L: the screw's column is not whole on the head's side")
    j = js["rail_R"]
    q = j["P"] + j["s"] * (of.KNOT_R + 20.0)
    case("a block of the layer in rail_R's driver's way (a 2 mm ball on the screw's axis, 20 mm out from the knot)", "ORGANIC_JOINTS rail_R: main has ... voxels in the driver's way",
         osp.joint_checks(solid_at(dict(f), q, 2.0))[1], "ORGANIC_JOINTS rail_R: main has", "in the driver's way")
    j = js["sweep_L"]
    q = j["P"] + j["s"] * (of.KNOT_R + 25.0)
    g = dict(f)
    g.update(of.strand_arrays(of.strands_of(f) + [("hose test", np.array([q - j["e"] * 30.0, q + j["e"] * 30.0]), 5.0, of.GAP_HW)]))
    case("a hose's line laid across sweep_L's driver's way, 25 mm out from the knot", "ORGANIC_JOINTS sweep_L: the hose test passes through the driver's way", osp.joint_checks(g)[1],
         "ORGANIC_JOINTS sweep_L: the hose test passes through the driver's way")

    def merged(arr):
        return np.array(["front" if str(x) == "corner_R" else str(x) for x in arr])
    g = dict(f, joint_a=merged(f["joint_a"]), joint_b=merged(f["joint_b"]), joint_head=merged(f["joint_head"]), pad_segment=merged(f["pad_segment"]),
             segments=np.array([s_ for s_ in names if s_ != "corner_R"]))
    case("corner_R merged into front (every row that names corner_R names front)", f"ORGANIC_SEGMENTS front fits the bed ({lim:g} mm) in none of the four positions",
         osp.bed_checks(g)[1], "ORGANIC_SEGMENTS front fits the bed", "in none of the four positions")
    j = js["tie3_L"]
    c0 = np.array(grid_index(f, j["P"] - j["s"] * 5.0 + j["t"] * 5.0))      # in the lap on the insert's side: the bit falls to foot_L

    def island(cells):                                   # a 7-voxel cube emptied in the knot and the given voxels of its middle left solid: a bit loose from its segment, in the zone
        def how(d):
            d[c0[0] - 3:c0[0] + 4, c0[1] - 3:c0[1] + 4, c0[2] - 3:c0[2] + 4] = 1.0
            for c in cells:
                d[tuple(c0 + np.array(c))] = -1.0
        return damaged_piece(f, "main", how)
    six = [(i_, j_, 0) for i_ in (-1, 0) for j_ in (-1, 0, 1)]
    five = [(-1, 0, 0), (0, 0, 0), (1, 0, 0), (0, -1, 0), (0, 1, 0)]
    vox3 = float(xs[1] - xs[0]) ** 3
    case(f"a loose bit of {len(six)} voxels ({len(six) * vox3:.2f} mm3, over {osp.LOOSE_MAX_MM3:g}) in tie3_L's zone", "ORGANIC_SEGMENTS foot_L is not one body: 1 loose bits ...",
         osp.segment_checks(island(six))[1], "ORGANIC_SEGMENTS foot_L is not one body", f"{len(six) * vox3:.1f} mm3 together")
    g5 = island(five)
    r5 = osp.cut(g5)
    got5 = [x for x in osp.segment_checks(g5)[1] if "not one body" in x]
    check(f"  the same with {len(five)} voxels ({len(five) * vox3:.2f} mm3, under {osp.LOOSE_MAX_MM3:g}): reported loose, it belongs to no segment, no failure",
          not got5 and any(n_ == "foot_L" and abs(v - len(five) * vox3) < 1e-6 for n_, v, _p in r5["loose"]), f"no 'not one body'; a loose bit of foot_L of {len(five) * vox3:.2f} mm3",
          f"{got5 or 'none'}; loose {[(n_, round(v, 2)) for n_, v, _p in r5['loose']]}")
    ja = [str(x) for x in f["joint_a"]]
    ja[jnames.index("lip_L")] = "nowhere"
    case("the joint lip_L names a segment SEGMENTS does not have", "ORGANIC_JOINTS lip_L names the segment 'nowhere', which the field's segments do not include",
         osp.segment_checks(dict(f, joint_a=np.array(ja)))[1], "ORGANIC_JOINTS lip_L names the segment 'nowhere'")
    none = dict(f, joints=np.zeros((0, 9)), joint_names=np.array([], dtype=str), joint_a=np.array([], dtype=str), joint_b=np.array([], dtype=str), joint_head=np.array([], dtype=str))
    case("a field saved with no joint is a failure, not a pass", "ORGANIC_JOINTS no joint saved with the field", osp.split_checks(none)[1], "ORGANIC_JOINTS no joint saved with the field")
    # the bed's limit (successor of the case that reported `main` against the bed without judging it): the segment whose best position is the largest fails just under that figure, alone
    best = {n_: min(max(max(v[0]), v[1]) for v in ps_.values()) for n_, ps_ in fits.items()}
    tight = max(best, key=best.get)
    under = osp.bed_checks(f, limit=best[tight] - 0.01)[1]
    at_lim = osp.bed_checks(f, limit=best[tight])[1]
    check(f"the bed's limit bites: at {best[tight] - 0.01:.2f} mm {tight} (its best position {best[tight]:.2f} mm, the largest of the segments') fails, alone; at {best[tight]:.2f} every segment fits",
          len(under) == 1 and first_match(under, f"ORGANIC_SEGMENTS {tight} fits the bed") is not None and not at_lim,
          f"one failure, {tight}'s; none at the limit", f"under: {under or 'none'}; at: {at_lim or 'none'}")
    # after the review (22 Nov 2026): the paths of the checks that had no case
    rows = np.asarray(f["joints"], dtype=float).copy()
    rows[jnames.index("card_L")][:3] = rows[jnames.index("lip_L")][:3]
    case("card_L's knot moved on to lip_L's: two zones share voxels", "ORGANIC_JOINTS card_L: its zone shares ... voxels with the zone of lip_L",
         osp.segment_checks(dict(f, joints=rows))[1], "ORGANIC_JOINTS card_L: its zone shares", "with the zone of lip_L")
    far = np.array([xs[6], ys[6], zs[-7]])
    case(f"a ball of the layer by itself in a corner of the grid (X {far[0]:.0f}, Y {far[1]:.0f}, Z {far[2]:.0f})", "ORGANIC_SEGMENTS a body of ... touches no joint's zone",
         osp.segment_checks(solid_at(dict(f), far, 4.0))[1], "ORGANIC_SEGMENTS a body of", "touches no joint's zone: it belongs to no segment")
    case("the field's segments saved in another order than organic_frame.SEGMENTS", "ORGANIC_SEGMENTS the field's segments ... are not organic_frame.SEGMENTS",
         osp.segment_checks(dict(f, segments=np.array(names[::-1])))[1], "ORGANIC_SEGMENTS the field's segments", "are not organic_frame.SEGMENTS")
    with patched(osp, "MIN_JOINTS_NO_PAD", 7):
        few = osp.segment_checks(f)[1]
    case("a segment with no pad needs joints enough: with 7 asked, front (no pad, 6 joints) fails", "ORGANIC_SEGMENTS front holds no pad and has 6 joints", few,
         "ORGANIC_SEGMENTS front holds no pad and has 6 joints")
    ps = [str(x) for x in f["pad_segment"]]
    ps[pnames.index("panel_hip_R")] = "front"
    case("a pad of the rear panel given a segment of main", "ORGANIC_SEGMENTS the pad panel_hip_R of the piece rear_panel names the segment front of main",
         osp.segment_checks(dict(f, pad_segment=np.array(ps)))[1], "ORGANIC_SEGMENTS the pad panel_hip_R of the piece rear_panel names the segment front of main")
    heads = [str(x) for x in f["joint_head"]]
    heads[jnames.index("lip_L")] = "rear_R"
    case("the joint lip_L with its head in rear_R, which it does not join", "ORGANIC_JOINTS lip_L: it joins corner_L and front with the head in rear_R",
         osp.segment_checks(dict(f, joint_head=np.array(heads)))[1], "ORGANIC_JOINTS lip_L: it joins corner_L and front with the head in rear_R")
    j = js["post_L"]
    sl, _knot, _rec, _head, ins_col, _a, c_ = osp.joint_masks(f, j)
    w = np.argwhere(ins_col)[int(np.argmin(c_[ins_col]))]
    gi = tuple(s_.start + int(v) for s_, v in zip(sl, w))

    def pit(d):                                          # the deepest grid point of the insert's column, emptied
        d[gi] = 1.0
    case(f"a pit under post_L's insert: the grid point of its column {-float(c_[ins_col].min()):.1f} mm below the parting plane emptied",
         "ORGANIC_JOINTS post_L: the screw's column is not whole on the insert's side", osp.joint_checks(damaged_piece(f, "main", pit))[1],
         "ORGANIC_JOINTS post_L: the screw's column is not whole on the insert's side")
    rows = np.asarray(f["joints"], dtype=float).copy()
    rows[jnames.index("tie3_L")][:3] += 5000.0
    case("the joint tie3_L saved 5 m off the grid: its driver's way has no grid point, which is a failure, not a pass", "ORGANIC_JOINTS tie3_L: the driver's way has no grid point",
         osp.joint_checks(dict(f, joints=rows))[1], "ORGANIC_JOINTS tie3_L: the driver's way has no grid point")
    case("a field saved with no hose and no cable", "ORGANIC_JOINTS no hose or cable saved with the field",
         osp.joint_checks({k_: v_ for k_, v_ in f.items() if not k_.startswith("strand_")})[1], "ORGANIC_JOINTS no hose or cable saved with the field")
    j = js["sweep_L"]

    def hose_beyond(mm):                                 # a hose of radius 5 laid across the screw's axis `mm` out from the knot's centre
        q_ = j["P"] + j["s"] * mm
        g_ = dict(f)
        g_.update(of.strand_arrays(of.strands_of(f) + [("hose test", np.array([q_ - j["e"] * 30.0, q_ + j["e"] * 30.0]), 5.0, of.GAP_HW)]))
        return [x for x in osp.joint_checks(g_)[1] if "hose test" in x]
    case(f"a hose of radius 5 across sweep_L's axis {osp.WAY_TO + 3:g} mm out: its centre line is beyond the way's end ({osp.WAY_TO:g}) and its surface reaches 2 mm into it",
         "ORGANIC_JOINTS sweep_L: the hose test passes through the driver's way (its surface reaches 2.0 mm into the cylinder", hose_beyond(osp.WAY_TO + 3.0),
         "ORGANIC_JOINTS sweep_L: the hose test passes through the driver's way", "reaches 2.0 mm into the cylinder")
    clear = hose_beyond(osp.WAY_TO + 6.0)
    check(f"  the same hose {osp.WAY_TO + 6:g} mm out stands 1 mm clear of the way's end: no failure", not clear, "no failure", f"{clear or 'none'}")
    # the skeleton and the hardware in a driver's way, on the exact solids (organic_frame.joint_driver_checks): a box on a screw's axis, the same box beside it, a keep-out zone, no joint
    import cadquery as cq
    frames = of.joint_frames(of.bone_members()[1])
    jr = frames["rail_R"]
    on_axis = np.asarray(jr["P"], dtype=float) + np.asarray(jr["s"], dtype=float) * (of.KNOT_R + 20.0)

    def box_at(p):
        return cq.Workplane("XY").box(4.0, 4.0, 4.0).translate(tuple(float(c) for c in p)).val()
    case("a 4 mm box of hardware on rail_R's screw axis, 20 mm out from the knot", "ORGANIC_JOINTS rail_R: the hardware probe_box stands in the driver's way",
         of.joint_driver_checks([], {"probe_box": box_at(on_axis)}, frames)[1], "ORGANIC_JOINTS rail_R: the hardware probe_box stands in the driver's way")
    keep = hw.KEEP_OUT[0]
    case(f"the same box under a keep-out zone's name ({keep}): the zones are judged too", f"ORGANIC_JOINTS rail_R: the hardware {keep} stands in the driver's way",
         of.joint_driver_checks([], {keep: box_at(on_axis)}, frames)[1], f"ORGANIC_JOINTS rail_R: the hardware {keep} stands in the driver's way")
    beside = of.joint_driver_checks([], {"probe_box": box_at(on_axis + np.asarray(jr["e"], dtype=float) * 12.0)}, frames)[1]
    check("  the box 12 mm beside the axis is in no driver's way", not beside, "no failure", f"{beside or 'none'}")
    case("no joint given to the exact check is a failure, not a pass", "ORGANIC_JOINTS no joint: no driver's way is checked", of.joint_driver_checks([], {}, {})[1],
         "ORGANIC_JOINTS no joint: no driver's way is checked")
    # the script's exit status (REVIEW row 18: a limit a script prints must stop it): organic_split.run gives main() the status it exits with, and writes the report
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        rep = os.path.join(tmp, "report.txt")
        early = [str(x) for x in f["joint_head"]]
        early[jnames.index("post_R")] = "post_R"
        text_bad, st_bad = osp.run(dict(f, joint_head=np.array(early)), "damaged", rep)
        saved = open(rep, encoding="utf-8").read()
        _text_ok, st_ok = osp.run(f, "undamaged", rep)
    check("organic_split's exit status: 1 and 'ПРОВЕРКИ НЕ ПРОЙДЕНЫ' in the report written for a damaged field (post_R's head in post_R), 0 for the undamaged one",
          st_bad == 1 and st_ok == 0 and "ПРОВЕРКИ НЕ ПРОЙДЕНЫ" in saved and "ORGANIC_JOINTS post_R: the head is in post_R" in saved and saved.strip() == text_bad.strip(),
          "status 1 with the failure in the report; status 0", f"damaged {st_bad}, undamaged {st_ok}; the failure in the report: {'ORGANIC_JOINTS post_R' in saved}")


def solid_at(g, centre, r, piece="main"):
    """Material (d = -1) in the field of `piece` and in the union d at the grid points within r of centre (the nearest grid point at least)."""
    g["d_" + piece] = g["d_" + piece].copy()
    g["d"] = g["d"].copy()
    sl, m = ball_mask(g, centre, r)
    if not m.any():
        idx = grid_index(g, centre)
        sl, m = tuple(slice(i, i + 1) for i in idx), np.ones((1, 1, 1), dtype=bool)
    for k in ("d_" + piece, "d"):
        blk = g[k][sl]
        blk[m] = -1.0
        g[k][sl] = blk
    return g


def revision18_cases(f):
    """Revision 18's checks of the saved arrays (organic_frame.layer_clearance_checks): the carrier comes out (C.6), no layer in a pad's pilot (C.8), no cable or hose in the layer (H.6),
    no layer in a screw's head (J.3); and the cross-threads' rule reads organic_strength's push and allowable (C.7)."""
    from scipy.spatial import cKDTree
    _l, fails = of.layer_clearance_checks(f)
    check("the undamaged layer passes revision 18's checks (the carrier's way, the pads' pilots, the cables and hoses, the screws' heads)", not fails, "no failure", fails or "none")
    b = f["carrier_box"]
    front = ((b[0] + b[1]) / 2, b[2] - 5.0, (b[4] + b[5]) / 2)          # a lump 5 mm in front of the module's face, in the carrier's way out
    case(f"a lump in front of the module's face (X {front[0]:.1f}, Y {front[1]:.1f}, Z {front[2]:.1f})", "ORGANIC_CARRIER main has ... voxels in the way the carrier slides out",
         of.carrier_checks(solid_at(dict(f), front, 2.0))[1], "ORGANIC_CARRIER main has", "in the way the carrier slides out")
    names = [str(n) for n in f["names"]]
    i = names.index(next(n for n, p in zip(names, f["pad_piece"]) if str(p) == "main"))
    q, n = f["pads"][i][:3], f["pads"][i][3:]
    mouth = q - 1.0 * n                                                   # 1 mm into the insert's pilot, on its axis
    case(f"a voxel in the mouth of {names[i]}'s pilot", f"ORGANIC_PILOT main has ... voxels in the insert pilot of the pad {names[i]}",
         of.pilot_checks(solid_at(dict(f), mouth, 0.1))[1], "ORGANIC_PILOT main has", f"pilot of the pad {names[i]}")
    no_pads = {**dict(f), "pads": np.zeros((0, 6)), "names": np.array([], dtype=str)}
    case("a field saved with no pad", "ORGANIC_PILOT no pad saved with the field: nothing is checked", of.pilot_checks(no_pads)[1], "ORGANIC_PILOT no pad saved", "nothing is checked")
    lines = of.strands_of(f)
    card = next(l for l in lines if l[0].startswith("cable gpu12v"))
    p = card[1][len(card[1]) // 2]
    case(f"a lump on the card's power cable's line (X {p[0]:.1f}, Y {p[1]:.1f}, Z {p[2]:.1f})", "ORGANIC_STRANDS cable gpu12v[...]: ... points of its centre line are nearer the layer",
         of.strand_checks(solid_at(dict(f), p, 3.0))[1], "ORGANIC_STRANDS cable gpu12v", "nearer the layer")
    hose = next(l for l in lines if l[0].startswith("hose"))
    k = 4 * (len(hose[1]) // 8) + 2                                       # half way between two of the points the layer was carved from until revision 18 (every fourth)
    t = hose[1][k + 1] - hose[1][k - 1]
    w = np.cross(t, (0.0, 0.0, 1.0)) if abs(t[2]) < 0.9 * np.linalg.norm(t) else np.cross(t, (1.0, 0.0, 0.0))
    w /= np.linalg.norm(w)
    at = hose[1][k] + w * (hose[2] + 1.0)                                 # 1 mm off the hose's surface, inside GAP_HW
    case(f"a voxel 1 mm off {hose[0]} between two of its every-fourth points (point {k})", f"ORGANIC_STRANDS {hose[0]}: ... nearer the layer than its radius and {of.GAP_HW:g} mm",
         of.strand_checks(solid_at(dict(f), at, 0.1))[1], f"ORGANIC_STRANDS {hose[0]}", "nearer the layer")
    # a wall whose nearest voxel centres stand at the clearance passes; the same wall one voxel closer fails. On a field holding the wall alone and one strand alone
    name, line, r, gap = next(l for l in lines if l[0] == "cable usb3[0]")
    samp = of.densify(line, 1.0)
    tree = cKDTree(samp)
    j = len(samp) // 2
    t = samp[j + 1] - samp[j - 1]
    ax = int(np.argmin(np.abs(t)))                                        # the grid axis most across the cable there
    sgn = 1
    c = list(grid_index(f, samp[j]))
    xs3 = (f["xs"], f["ys"], f["zs"])

    def wall(m):
        idx = []
        o = [a for a in range(3) if a != ax]
        for da in range(-3, 4):
            for db in range(-3, 4):
                ii = list(c)
                ii[ax] += sgn * m
                ii[o[0]] += da
                ii[o[1]] += db
                idx.append(tuple(ii))
        return np.array(idx)

    def centres(idx):
        return np.stack([np.asarray(xs3[a], dtype=float)[idx[:, a]] for a in range(3)], axis=1)

    m0 = next(m for m in range(1, 40) if tree.query(centres(wall(m)))[0].min() - r >= gap - 1e-9)
    near = tree.query(centres(wall(m0)))[0].min() - r

    def only_wall(m):
        g = dict(f)
        for piece in [str(x) for x in f["pieces"]]:
            g["d_" + piece] = np.ones_like(f["d_" + piece])
        idx = wall(m)
        g["d_main"][tuple(idx.T)] = -1.0
        g["d"] = np.minimum.reduce([g["d_" + str(x)] for x in f["pieces"]])
        g.update(of.strand_arrays([(name, line, r, gap)]))
        return g
    got = of.strand_checks(only_wall(m0))[1]
    check(f"a wall whose nearest voxel centres stand {near:.2f} mm off {name}'s surface (clearance {gap:g}) passes", not got, "no failure", got or "none")
    case(f"  the same wall one voxel closer ({tree.query(centres(wall(m0 - 1)))[0].min() - r:.2f} mm) fails", f"ORGANIC_STRANDS {name}: ... nearer the layer",
         of.strand_checks(only_wall(m0 - 1))[1], f"ORGANIC_STRANDS {name}", "nearer the layer")
    sc_ = f["screws"][0]
    head = sc_[:3] + sc_[3:6] * (sc_[7] / 2)                              # in the middle of the first screw's washer and head
    case(f"a lump on the head of the screw at X {sc_[0]:.1f}, Y {sc_[1]:.1f}, Z {sc_[2]:.1f}", "ORGANIC_HEADS main has ... voxels within 1 mm of the washer or head",
         of.head_distance_checks(solid_at(dict(f), head, 1.0))[1], "ORGANIC_HEADS main has", "of the washer or head of the screw")
    import organic_strength as ost
    check("the cross-threads' rule reads organic_strength's push and allowable (LINK_PUSH = PUSH_N, LINK_ALLOW = ALLOW)", of.LINK_PUSH == ost.PUSH_N and of.LINK_ALLOW == ost.ALLOW,
          f"{ost.PUSH_N:g} N and {ost.ALLOW:g} MPa", f"{of.LINK_PUSH:g} N and {of.LINK_ALLOW:g} MPa")


def manifest_cases(f):
    """Revision 17, second step: organic_manifest.py notices when a piece changes (REVIEW.md row 13 for the layer)."""
    import organic_manifest as om
    base = om.normalise(om.build_manifest(f))
    idx = np.argwhere(f["d_main"] < 0)
    s = None                                             # a voxel of main with an empty neighbour along +X, in the middle of the list: moved there, the count and the extents stay
    for k in range(len(idx) // 2, len(idx)):
        i, j, l_ = idx[k]
        if f["d_main"][i + 1, j, l_] >= 0:
            s = (int(i), int(j), int(l_))
            break

    def moved(d):
        d[s] = 1.0
        d[s[0] + 1, s[1], s[2]] = -1.0
    g = damaged_piece(f, "main", moved)
    new = om.normalise(om.build_manifest(g))
    code, lines = om.judge(base, new, ["rear_panel"])
    check(f"organic_manifest: one voxel of main moved by one cell (X {f['xs'][s[0]]:.1f}, Y {f['ys'][s[1]]:.1f}, Z {f['zs'][s[2]]:.1f}): same count and extents, the hash names it, exit 1",
          code == 1 and new["main"]["voxels"] == base["main"]["voxels"] and new["main"]["centres"] == base["main"]["centres"]
          and first_match(lines, "FAIL: outside the expected list: main") is not None and first_match(lines, "solid mask differs") is not None,
          "exit 1; 'solid mask differs'; 'FAIL: outside the expected list: main'", f"exit {code}; " + "; ".join(x.strip() for x in lines if x.strip()))
    # a pad moved and no voxel touched: the mask's hash cannot see it, the pads are compared on their own
    pads = np.array(f["pads"], dtype=float)
    pads[0, 2] += 0.1
    code, lines = om.judge(base, om.normalise(om.build_manifest(dict(f, pads=pads))), ["rear_panel"])
    pad0 = str(f["names"][0])
    check(f"organic_manifest: the pad {pad0} of main moved 0.1 mm along Z, every voxel as it was: the pad is named, exit 1",
          code == 1 and first_match(lines, f"pad {pad0}") is not None and first_match(lines, "FAIL: outside the expected list: main") is not None
          and first_match(lines, "solid mask differs") is None,
          f"exit 1; 'pad {pad0}'; 'FAIL: outside the expected list: main'; no 'solid mask differs'", f"exit {code}; " + "; ".join(x.strip() for x in lines if x.strip()))
    pidx = np.argwhere(f["d_rear_panel"] < 0)
    t = tuple(int(c) for c in pidx[np.argmax(pidx[:, 2])])

    def less(d):                                         # the panel's topmost voxel taken away
        d[t] = 1.0
    code, lines = om.judge(base, om.normalise(om.build_manifest(damaged_piece(f, "rear_panel", less))), ["rear_panel"])
    check("organic_manifest: the rear panel changed, and named in --expect: allowed, exit 0",
          code == 0 and first_match(lines, "rear_panel", "solid voxels") is not None and first_match(lines, "OK: every difference is in the expected list") is not None,
          "exit 0; rear_panel changed; OK", f"exit {code}; " + "; ".join(x.strip() for x in lines if x.strip()))
    with open(os.devnull, "w") as quiet:
        old_out, sys.stdout = sys.stdout, quiet
        try:
            code = om.main(["--against", os.path.join(HERE, "no_such_organic_manifest.json"), "--expect", "rear_panel"])
        finally:
            sys.stdout = old_out
    check("organic_manifest: no manifest to compare with is exit 2, as in parts_manifest.py", code == 2, "exit 2", f"exit {code}")
    try:
        om.build_manifest(damaged_piece(f, "rear_panel", lambda d: d.__setitem__(slice(None), 1.0)))
        why = None
    except om.Unusable as e:
        why = str(e)
    check("organic_manifest: a piece with no solid voxel cannot be fingerprinted (exit 2), it does not compare equal to another empty piece",
          why is not None and "rear_panel" in why and "no solid voxel" in why, "Unusable: the piece rear_panel: no solid voxel", why or "NOTHING")


def zone_cases(f):
    import drive_access
    import frame_v0
    import zone_access as za
    hardware = hw.build_hardware()
    parts, _ = frame_v0.build_frame(hardware=hardware)
    strands, _ = drive_access.cable_strands()
    _l, fails, _r = za.run(parts=parts, hardware=hardware, strands=strands, field=f)
    check("zone_access with the undamaged layer passes", not fails, "no failure", fails or "none")

    def wall(g):                                         # across the hull behind both zones, no larger than the hull: between the fans' inner faces, up to the skeleton's top
        X = g["xs"][:, None, None]
        Y = g["ys"][None, :, None]
        Z = g["zs"][None, None, :]
        g0 = za.Grid(parts)
        g["d"][...] = np.where((np.abs(X) <= g0.x_hull) & (Y >= 300.0) & (Y <= 310.0) & (Z <= g0.z_hull), -1.0, g["d"])
    _l, fails, _r = za.run(parts=parts, hardware=hardware, strands=strands, field=damaged(f, wall))
    case("a layer wall behind the zones stops the 40 mm bundle (io_zone)", "ZONE_ACCESS io_zone: with the organic layer the widest bundle ... under Ø40", fails,
         "ZONE_ACCESS io_zone: with the organic layer the widest bundle")
    case("a layer wall behind the zones stops the 40 mm bundle (gpu_out_zone)", "ZONE_ACCESS gpu_out_zone: with the organic layer the widest bundle ... under Ø40", fails,
         "ZONE_ACCESS gpu_out_zone: with the organic layer the widest bundle")

    # the hand, checked by itself (hand_check, without the route search)
    _l, h_fails, h0 = za.hand_check(parts, hardware, strands, f, route=False)
    check("the hand with the undamaged layer: start and goal non-empty, a ball gets in without the layer, and with the layer it is not under its budget",
          not h_fails and h0[False]["d"] > 0 and h0[True]["d"] >= za.HAND_BUDGET_D, "no failure",
          f"{h_fails or 'none'}; Ø{h0[False]['d']} without, Ø{h0[True]['d']} with, budget Ø{za.HAND_BUDGET_D}")
    # a budget is a floor: a layer that leaves the hand more room than the budget passes (the budget is then raised on purpose, in its own commit); a budget above what
    # the skeleton alone allows could never be met and is a mistake
    check("the hand's budget is not above what the layer gives today nor above what the skeleton alone allows",
          za.HAND_BUDGET_D <= h0[True]["d"] <= h0[False]["d"], f"budget Ø{za.HAND_BUDGET_D} <= with the layer <= without", f"Ø{h0[True]['d']} with the layer, Ø{h0[False]['d']} without")
    # the whole left flank closed by a slab just inside the fans' plane, from the front plane to the rear of the skeleton and from the desk to its top: the hand must not get in
    # round it through the grid's own margin behind, in front of or above the case (it did before the re-check of the second pass: 44 mm by the rear margin)
    hg = za.hand_grid(parts)
    flank_slab = (-(hw.ENVELOPE_FAN_X - 20.0), -(hw.ENVELOPE_FAN_X - 30.0), hw.ENVELOPE_Y0, hg.y_rear, hw.DESK_Z, hg.z_hull)
    _l, fz, hs = za.hand_check(parts, hardware, strands, f, extra_blocks=[flank_slab], route=False)
    case("a slab that closes the whole left flank stops the hand (no way round through the grid's margin)",
         "ZONE_ACCESS hand: without the organic layer no ball", fz, "ZONE_ACCESS hand: without the organic layer no ball")
    check("... and the hand is 0 with the layer and without it", hs[True]["d"] == 0 and hs[False]["d"] == 0, "Ø0 and Ø0", f"Ø{hs[True]['d']} with, Ø{hs[False]['d']} without")
    import organic_strength as ost
    ok_push = ("внутрь", (0.0, 0.0, 0.0), ost.MOVE_MAX - 0.1, ost.ALLOW - 0.1, (0.0, 0.0, 0.0))
    check("organic_strength: pushes inside both limits give no failure", not ost.push_failures([ok_push]), "no failure", ost.push_failures([ok_push]) or "none")
    case("organic_strength: a push that moves the layer too far fails the script", "ORGANIC_STRENGTH 1 of 2 pushes move the layer more than 5 mm",
         ost.push_failures([ok_push, ("внутрь", (1.0, 2.0, 3.0), ost.MOVE_MAX + 4.6, 1.0, (0.0, 0.0, 0.0))]), "ORGANIC_STRENGTH 1 of 2 pushes move the layer more than")
    case("organic_strength: a push over the allowable stress fails the script", "ORGANIC_STRENGTH 1 of 2 pushes are over the allowable",
         ost.push_failures([ok_push, ("вниз", (1.0, 2.0, 3.0), 0.1, ost.ALLOW + 1.0, (0.0, 0.0, 0.0))]), "ORGANIC_STRENGTH 1 of 2 pushes are over the allowable")
    # revision 17, second step: the own weight is judged with the pushes (load_failures: res[0] the weight, res[1:] the pushes); it was left out before
    ok_weight = ("вес", None, ost.MOVE_MAX - 0.1, ost.ALLOW - 0.1, (0.0, 0.0, 0.0))
    check("organic_strength: the own weight and the pushes inside both limits give no failure", not ost.load_failures([ok_weight, ok_push]), "no failure",
          ost.load_failures([ok_weight, ok_push]) or "none")
    case("organic_strength: the own weight over the allowable stress fails the script, the pushes inside", "ORGANIC_STRENGTH the layer's own weight gives ... over the allowable",
         ost.load_failures([("вес", None, 0.1, ost.ALLOW + 0.5, (4.0, 5.0, 6.0)), ok_push]), "ORGANIC_STRENGTH the layer's own weight gives", "over the allowable")
    case("organic_strength: the own weight moving the layer too far fails the script, the pushes inside", "ORGANIC_STRENGTH the layer's own weight moves it ... more than 5 mm",
         ost.load_failures([("вес", None, ost.MOVE_MAX + 0.5, 0.1, (4.0, 5.0, 6.0)), ok_push]), "ORGANIC_STRENGTH the layer's own weight moves it", "more than")
    b = za.ZONE_BS[za.HAND_ZONE]
    (u0, u1), n0 = hw.FAN_SIDE_U, hw.FAN_SIDE_N[0]
    plate = (hw.x_to_v(hw.FAN_SIDE_INNER_X["fan_side_left"]), b[0], u0, u1, n0, n0 + 6.0)

    def slot_plate(g):                                   # a plate 6 mm thick across the slot between the left fan's inner face and the plug face, at the fan's lower edge, inside its footprint in u
        g["d"][of.bs_box_mask(g["xs"], g["ys"], g["zs"], plate)] = -1.0
    _l, fz, h1 = za.hand_check(parts, hardware, strands, damaged(f, slot_plate), route=False)
    case(f"a plate across the slot under the left fan (v {plate[0]:g}..{plate[1]:g}, u {u0:g}..{u1:g}, n {n0:g}..{n0 + 6:g}) makes the hand smaller",
         "ZONE_ACCESS hand: the organic layer makes the widest hand smaller", fz, "ZONE_ACCESS hand: the organic layer makes the widest hand smaller")
    check("... and the number drops below the undamaged layer's", h1[True]["d"] < h0[True]["d"], f"under Ø{h0[True]['d']}", f"Ø{h1[True]['d']}")
    goal = (b[0] - za.HAND_NEAR, b[0], b[2], b[3], b[4], b[5])

    def goal_block(g):                                   # material only where the hand's centre has to arrive: in front of the plug face, within the zone's u and n
        g["d"][of.bs_box_mask(g["xs"], g["ys"], g["zs"], goal)] = -1.0
    _l, fz, _h = za.hand_check(parts, hardware, strands, damaged(f, goal_block), route=False)
    case("material that fills only the plug-face goal", "ZONE_ACCESS hand with the layer: the goal in front of the plug face of io_zone is empty", fz,
         "ZONE_ACCESS hand with the layer: the goal in front of the plug face", "is empty")
    with patched(za, "HAND_NEAR", -2.0):                 # a goal with no grid point: v at or below the face and at least 2 mm inside it
        _l, fz, _h = za.hand_check(parts, hardware, strands, f, route=False)
    case("an empty goal is a failure, not a pass", "ZONE_ACCESS hand: the goal in front of the plug face of io_zone is empty", fz, "ZONE_ACCESS hand: the goal in front of the plug face", "is empty")
    with patched(za, "HAND_ROOM", 0.0):                  # the hand's grid ends at the left fan's outer face, so no ball lies wholly beyond it
        _l, fz, _h = za.hand_check(parts, hardware, strands, f, route=False)
    case("an empty start is a failure, not a pass", "ZONE_ACCESS hand: the start beyond the left fan's outer face is empty", fz, "ZONE_ACCESS hand: the start beyond the left fan's outer face is empty")
    case("... and so is a hand that cannot get in without the layer", "ZONE_ACCESS hand: without the organic layer no ball", fz, "ZONE_ACCESS hand: without the organic layer no ball")


GAP_UNDER_TEST = 140.0     # probe_solver_cases: the thread's length between the blocks. The blocks clamp its ends, which the rule's loose bar does not, and the voxel model is stiff in
                           # bending: at 60 mm the thin thread gave 4.9 MPa (100 mm 9.6, 140 mm 14.5, 180 mm 19.4; at the rule's radius 2.3, 3.0, 3.8, 3.8)


def probe_solver_cases():
    """Revision 18 (part I.3): organic_strength pushes at a film member's probe and judges it, with the solver. A small field: two 30 mm blocks, each held by a pad on its outer end, and a
    thread across GAP_UNDER_TEST between them with its probe at the middle. The thread at LINK_R's mid radius (2.6) fails; at the radius of part C.7's rule for its length it passes."""
    import tempfile
    import organic_strength as ost
    import shell_concepts as sc
    vox, gap = of.VOX, GAP_UNDER_TEST
    xs = np.arange(-3.0, 2 * 30.0 + gap + 3.0 + vox / 2, vox, dtype=np.float32)
    ys = zs = np.arange(-3.0, 33.0 + vox / 2, vox, dtype=np.float32)
    G = np.meshgrid(xs, ys, zs, indexing="ij")
    x1 = 30.0 + gap
    blocks = np.minimum(sc.box_world(G, (0.0, 30.0, 0.0, 30.0, 0.0, 30.0)), sc.box_world(G, (x1, x1 + 30.0, 0.0, 30.0, 0.0, 30.0)))
    mid = (30.0 + gap / 2, 15.0, 15.0)

    def run(r_mid, with_probe=True, every=False):
        r_end = max(of.LINK_R[0], r_mid + of.LINK_END_MORE)
        thread = sc.tube(G, [(30.0, 15.0, 15.0), mid, (x1, 15.0, 15.0)], of.bone(r_end, r_mid, r_end))
        d = sc.smin(blocks.astype(np.float32), thread, 7.0).astype(np.float32)
        z = dict(d=d, d_test=d, xs=xs, ys=ys, zs=zs, pieces=np.array(["test"]), pads=np.array([[0.0, 15.0, 15.0, 1.0, 0.0, 0.0], [x1 + 30.0, 15.0, 15.0, -1.0, 0.0, 0.0]]),
                 names=np.array(["a", "b"]), pad_piece=np.array(["test", "test"]), probes=np.array([mid]), probe_kind=np.array(["link"]), probe_len=np.array([gap]),
                 probe_piece=np.array(["test" if with_probe else "another piece"]))
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "field.npz")
            np.savez(path, **z)
            with patched(ost, "FIELD", path):
                _lines, fails, _arr, head = ost.run_piece("test", 1, n_points=1)
        return (fails if every else [x for x in fails if "probe pushes" in x]), head

    thin, h_thin = run(of.LINK_R[1])
    case(f"organic_strength: a {gap:g} mm thread of radius {of.LINK_R[1]:g} pushed at its probe ({h_thin['probe_stress']:.1f} MPa, {h_thin['probe_move']:.2f} mm)",
         "test: ORGANIC_STRENGTH ... probe pushes are over the allowable", thin, "ORGANIC_STRENGTH", "probe pushes are over the allowable")
    r_rule = of.link_radii(gap)[1]
    ok, h_ok = run(r_rule)
    check(f"  the same thread at the rule's radius {r_rule:.2f} passes ({h_ok['probe_stress']:.1f} MPa, {h_ok['probe_move']:.2f} mm; pushed {h_ok['probes_pushed']} of {h_ok['probes']})",
          not ok and h_ok["probes_pushed"] == 1, "no probe failure, the probe pushed", ok or f"none; pushed {h_ok['probes_pushed']}")
    none, _h = run(r_rule, with_probe=False, every=True)
    case("  the same thread with no probe saved for its piece", "ORGANIC_STRENGTH no probe was pushed", none, "ORGANIC_STRENGTH no probe was pushed", "not checked")


class patched:
    """Set a module attribute for the length of a with-block."""
    def __init__(self, mod, name, value):
        self.mod, self.name, self.value = mod, name, value

    def __enter__(self):
        self.old = getattr(self.mod, self.name)
        setattr(self.mod, self.name, self.value)

    def __exit__(self, *exc):
        setattr(self.mod, self.name, self.old)


def main():
    path = next((a for a in sys.argv[1:] if not a.startswith("--")), FIELD)
    if not os.path.exists(path):
        sys.exit(f"{path} is missing: run cad_b6/organic_frame.py first")
    z = np.load(path)
    f = {k: z[k] for k in z.files}
    field_cases(f)
    piece_cases(f)
    revision18_cases(f)
    revision19_cases(f)
    split_cases(f)
    manifest_cases(f)
    mode = "quick" if "--quick" in sys.argv else "full"
    if mode == "full":
        zone_cases(f)
        probe_solver_cases()
    bad = [n for ok, n in RESULTS if not ok]
    print(f"\n{len(RESULTS) - len(bad)} of {len(RESULTS)} cases pass" + ("" if not bad else ": FAILING " + "; ".join(bad)))
    if len(RESULTS) != EXPECTED_CASES[mode]:
        print(f"TEST_ORGANIC the {mode} run recorded {len(RESULTS)} cases, EXPECTED_CASES pins {EXPECTED_CASES[mode]}")
    sys.exit(1 if bad or len(RESULTS) != EXPECTED_CASES[mode] else 0)


if __name__ == "__main__":
    main()
