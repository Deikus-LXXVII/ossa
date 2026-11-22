# Splitting the organic layer's piece `main` into printable pieces

Started 20 Nov 2026, after revision 19, with the owner's go-ahead ("yes, you can start"). Nothing here is built. The sketch is `docs/plans/sketches/split_sketch.py`; it reads the saved field and changes nothing in `cad_b6/`.

## Why

`main` is one body, 515 x 408 x 381 mm (X -257..257, Y -23..385, Z -15..366). The printer's bed is 300 mm and the project's rule for a part is 290 (`frame_v0.MAX_PART`). The rear panel is already a piece of its own. Until `main` is split, the layer cannot be printed, and the skeleton parts that carry its pads (`rib_A`, `rib_B`, `neck`) cannot be called final.

## What earlier plans already say

- `cables-and-organic.md`: "The split into printable pieces of 290 mm or less, with joints, and the print orientation." And: "The front centre (brow, card bone, lip bone) spans 380 mm with no skeleton behind it. It passes the push test through the films, but it is the place to watch when the layer is split."
- `b6-frame-v0.md`: "ABS and PLA shrink differently, so the organic layer is fixed to the skeleton at a few points with slack, not along long seams." (The layer is PETG now; the point stands.)
- `rear-panel.md`: a piece fits the bed when, standing as built and turned about the vertical, its extents are at most 290 along both horizontal directions and along Z; for `main` the extents are reported and not failed. Two halves of a bar that end free in the middle "would need a screwed joint between them" (a 30 N push on a free end of a 131 mm bar of radius 6.5 is 18 MPa by hand).

## What `main` is made of (revision 19)

Sixteen bones: `lip` (X -190..190 at Y 64, Z 276), `card` (X -170..170 at Y -10, Z 196), `front_low` (X -160..160 at Y 22, Z 60, with the hood over the I/O module), the posts `front_R` (foot to the bone over the card and on to the lip's corner, 309 mm) and `front_L` (foot to the bone over the card, 193 mm), the rings `ring_R`, `ring_L` (222 mm squares round the side fans at X ±248), the side bones, the rear sweeps, the base rails (316 mm each, Y 40..356 at Z -4), and three ties of the left ring. Eight films hang between them. Twelve pads hold it, all on the flanks: two at each front foot, three at each rear (`base_mid`, `rear_foot`, `rear_post`), one at each neck. Nothing holds the front between the posts.

## What the sizes force

Measured by the sketch on the saved field (`runs/21_split_v3.txt`, `runs/22_split_v1.txt`):

- The front (lip, bone over the card, `front_low`, their films) is 380 mm wide with its posts: it is either cut in the middle or separated from its posts.
- A ring with its side bone fits only turned (273 to 284 mm). A ring with its post does not fit at all (313 to 315 mm, turned or not).
- A base rail is 316 mm: it is cut once. With the rear sweep the rear part fits easily (212 mm) and already has three pads.
- A post with the front part of the base rail is an L of 306 by 216 mm and does not fit; the post alone fits turned (226 mm).

So seven pieces is the least (front, two posts, two rings, two rears), and the front parts of the base rails make nine.

## Two layouts sketched

| | v1: the front cut in the middle | v3: the front whole |
|---|---|---|
| Pieces | 8: two front halves (each with its post), two rings, two rear pieces, and the base rails' front parts go with the front halves | 9: the front panel, two posts, two rings, two rail fronts, two rear pieces |
| The front's seam | one, at the connector's window (X 8): through the lip, the bone over the card, `front_low` and the hood over the I/O module | two, near the corners (X ±130): through the same three bones; the hood and the face stay whole |
| Bones cut by seams | 5 (3 in the middle, 2 base rails) | 8 (3 each side of the front, 2 base rails) |
| Largest piece | a front half: 291 x 286 x 206 turned, over 290 as sketched (it carries the rail's front part) | the front panel: 306 mm wide as sketched (286 with the seams at X ±130 on the surface, to be set), 273 turned |
| Pads a piece already has | front halves 2, rings 1, rears 3 | front panel 0, posts 1, rail fronts 2, rings 1, rears 3 |

Picture of v3: `pictures/split_v3_front_left.png`, `split_v3_front_right.png`, `split_v3_left.png` (blue the front panel, orange the posts, green the rings, magenta the rail fronts, red the rear pieces). The cuts in the picture are where the nearest bone changes owner; they are not designed joints.

## The decisions that are the owner's

1. **Where the front's seam goes:** one seam in the middle of the face (v1) or two near the corners (v3). The main session recommends v3: the face and the hood stay whole.
2. **How the pieces hold together.**
   - *Joined:* a screwed joint at every cut bone, so that the assembled layer is the body it is today, on today's twelve pads. The skeleton does not change. Costs: a joint design that prints (a half-lap with one M3 screw into an insert, in a thickened knot of the bone), about fourteen joints in v3, a check that a driver reaches each joint's screw, and the strength run reads the joints as rigid.
   - *Separate:* each piece on its own pads with a 3 mm gap to its neighbours, as the rear panel is. Costs: new pads and inserts in the skeleton (the rings have one pad each, the posts one, the front panel none), and the front still needs joints, because nothing stands behind it: a half of the lip that ends free is a 190 mm bar, about 34 MPa under the 30 N push by hand.
   - The main session recommends joined pieces, with the rear pieces left separate where three pads already hold them.

**Decided by the owner, 20 Nov 2026:** seams near the corners (the face and the hood whole), and the pieces screwed to each other. The skeleton and its twelve pads stay as they are.

## The joint: a first probe (20 Nov 2026)

`docs/plans/sketches/joint_probe.py` builds a half-lap by itself: a knot of radius 10 over a lap of 24 mm, parted by a plane through the bar's axis with 0.3 mm between the faces, a 3.4 mm clearance bore in one half and a blind 4.5 mm insert pilot in the other, on the layer's grid and through the layer's mesher (`shell_concepts.mesh`, which also smooths). What comes out (`runs/23_joint_probe.txt`):

| | Grid 1.5 mm (the layer's), two placements | Grid 0.75 mm |
|---|---|---|
| A lap face, asked at ±0.15 mm | mean within 0.06 mm of it, points from 0.01 to 0.27 mm off the parting plane | mean within 0.01 mm, points within 0.04 mm |
| The 3.4 mm bore | mean 3.0 to 3.1 mm, least 2.5 mm: an M3 screw does not pass | mean 3.37 mm, least 3.26 mm |
| The 4.5 mm pilot | mean 4.33 to 4.38 mm, from 3.7 to 4.9 mm | mean 4.46 mm, from 4.27 to 4.62 mm |

So the flat faces of a lap are good enough on the layer's grid, and its holes are not: they come out small and uneven, which `cables-and-organic.md` already says of the pads' bores ("the real holes belong in the printable pieces"). A piece that is meshed for printing at 0.75 mm gets holes an insert and a screw can use; a piece of at most 290 mm is 58 million points at that step, which fits in memory. That export step is needed whichever way the pieces hold together, for the pads' own bores.

## The joint: what others do, and a picture (20 Nov 2026)

Grok looked up joints between printed parts (printer makers' design guides, Stratasys on sectioned FDM tools, CNC Kitchen's insert tests, a PETG data sheet). Its answer, with the sources' limits:

- **A stepped half-lap pulled shut by a screw into an insert** is the joint to use. Stratasys prefers a lap for sectioned parts; a spigot, a dovetail or a butt joint needs a sliding fit of about 0.2 mm, which is less than this surface's error, so it would bind in one place and rattle in another, and a butt joint with a screw on the bar's axis does not resist bending until its faces touch.
- The faces the screw closes need no slip gap. Shoulders that must not meet first get about 0.5 mm (inferred, not tested). One screw is enough if the step has shoulders both ways; two stop it turning by themselves.
- Layers along the bar, the insert's hole vertical when printed. Bambu's PETG bends at 75 MPa in the layer plane and 56 MPa across the layers (one maker's sheet).
- The owner's insert is the short Voron kind: the maker's hole is 4.4 mm, the least wall about 1.3 mm (a reseller's copy of the maker's table). An M3 insert in PETG pulled out at about 119 kg in one maker's test, a longer insert than this one; the moment here asks about 20 to 30 kg of the screw (inferred). No source measured this insert in PETG, nor a half-lap in bending.

Picture: `pictures/split_joint_together.png` and `split_joint_apart.png`, one joint drawn on the lip at X 128 on a 0.75 mm grid: a knot of radius 10 over 36 mm (the bone there is about 5.5), a lap of 24 mm, an M3 from the front and above with its head sunk in the knot, the insert in the lower half. The loose shards beside it are film strands the picture's crude cut went through; the films are not laid for a seam yet.

## The second sketch: the layer built with its joints (20 Nov 2026)

`docs/plans/sketches/split_layer_sketch.py` loads `organic_frame`, replaces its `bone_members` and `film_list`, and builds the layer as it would be: a knot on every bone a seam crosses, no film across a seam. Nothing in `cad_b6/` is edited. Runs: `runs/24_split_layer.txt` (the build), `runs/25_split_pieces.txt` (the cut), `runs/26_split_strength.txt` (the strength run), `runs/27_split_drivers.txt` (the drivers' ways). Pictures: the pieces in colours, `pictures/split_pieces_front_left.png`, `split_pieces_front_right.png`, `split_pieces_left.png` (blue the front panel, green the corner pieces, orange the left foot and the right post, magenta the right rail's front, red the rear pieces); the look, `pictures/render_split_a_hero.png`, `render_split_a_front_left.png`, `render_split_a_front_right.png`.

**Eight pieces, not nine, and not the nine of v3.** The right ring's film lands on the front post, and a film may not hang between two pieces. So the top of each front post goes with its ring (a corner piece), and the post is cut at Z 150, below the film:

| Piece | What it is | Pads | Joints |
|---|---|---|---|
| `front` | the lip, the bone over the card and `front_low` between the front seams, their films, the hood | 0 | 6 |
| `corner_R`, `corner_L` | the ring, the side bone, the post above Z 150, the outer ends of the lip and of the bone over the card, the films and ties on them | 1 each (`neck_top`) | 4 and 5 |
| `foot_L` | the left post below Z 150, the outer end of `front_low`, the front of the base rail, the ring's tie to the rail | 2 | 4 |
| `post_R` | the right post below Z 150 with the outer end of `front_low` | 1 (`front_post_R`) | 2 |
| `rail_R` | the front of the right base rail | 1 (`front_foot_R`) | 1 |
| `rear_R`, `rear_L` | the rear sweep, the rest of the base rail, the film between them | 3 each | 2 each |

On the right the post's foot and the base rail do not join (known since revision 18: `front-and-outline.md`, "The front posts' feet hang"; measured again on today's field), so they are two pieces there. On the left they are one body.

**Thirteen joints.** Each is a knot of radius 10 over a lap of 20 mm (24 in the first picture), tapering to the bone over 8 mm each side, 36 mm in all:

| Joint | Where | The screw is driven from | Head in |
|---|---|---|---|
| `lip_L`, `lip_R` | the lip at X ±127 | the front and above (the board's normal) | `front` |
| `card_L`, `card_R` | the bone over the card at X ±127 | the same | `front` |
| `low_L`, `low_R` | `front_low` at X -127 and X 140 | the same | `front` |
| `post_L`, `post_R` | the front posts at Z 150 | the front | the corner piece |
| `rail_L`, `rail_R` | the base rails at Y 165 | the side | the rail's front |
| `sweep_L`, `sweep_R` | the rear sweeps, 24 mm from the ring | the side | the corner piece |
| `tie3_L` | the left ring's tie to the rail, 24 mm from the ring | the side | the corner piece |

All six joints of the front panel part across the same direction, so the panel goes on last, straight along the board's normal. The order on the skeleton: rear pieces, the rail's front and the feet, the corner pieces, the front panel; the piece that goes on later carries the head.

**What had to move for the joints.**

- The lip lies 3 mm under the radiator's edge (the layer keeps `GAP_HW` from it), so a knot round the lip's axis would lose its upper side. The lip's knots stand 7 mm lower along the board's u; built, the layer has 1.03 and 0.90 of their two halves (left), 1.09 and 0.95 (right).
- On the right the hood's roof ended at X 143 and the post stands at X 155: no room for a lap between them. The roof's centre line ends at X 104 instead of 117 (its cap 26 beyond; the cheek at X 117 is still under it), and the lap is X 130 to 150.
- The two films between the bone over the card and the lip are each an inner film (the front panel's) and an outer film of two strands (the corner piece's). The front film is hung between X -103 and 103 (it was ±150) with 9 strands and 8 cross-threads (13 and 12): between X 103 and the posts the front is open, because a strand there would run from `front_low`'s end (a foot piece) to the bone over the card (a corner piece).
- The right ring's film lands on the post above Z 172 and round its knee on to the leg up to the lip (it landed between Z 152 and 195).

**What the build shows.** `organic_frame`'s own checks pass. `main` is 1977.0 cm3 (2015.5 today: fewer strands, thirteen knots), 56 strands and 27 cross-threads made (63 and 36 today), 2 taken out as torn (one strand, and the cross-thread on it), none left torn. Cut at the joints, the pieces touch nowhere but in the laps, each is one body, and each has the pads it is meant to have. No voxel of the layer stands in a driver's way to any of the thirteen screws (a cylinder of the head's radius, 45 mm out from the knot), and neither does any skeleton part or piece of hardware (their exact solids cut with the same cylinders: all thirteen free). The hoses and the cables are not in that check. One voxel of `corner_L` in a lap is loose from the piece: the lap is cut here on the 1.5 mm grid by which side of the parting plane a voxel's centre is, and the export of a piece cuts it exactly.

**Fit on the bed (290 mm).** Every piece fits in more than one position:

| Piece | cm3 | Standing as on the case | Lying (the lowest position that fits) |
|---|---|---|---|
| `front` | 494.0 | 255 x 255 on the bed, 273 tall | on its back: 232 x 287, 179 tall; face down or up along Y: 273 x 286, 94 tall |
| `corner_R` | 325.0 | over (300 tall) | on its side: 284 x 284, 141 tall; on its back: 232 x 232, 248 tall |
| `corner_L` | 267.3 | over (321 tall) | on its side: 250 x 285, 141 tall; on its back: 232 x 231, 248 tall |
| `foot_L` | 89.8 | 174 x 176, 177 tall | on its side: 185 x 185, 122 tall |
| `post_R` | 48.9 | 47 x 48, 177 tall | 137 x 137, 46 tall |
| `rail_R` | 22.5 | 103 x 104, 36 tall | on its side: 110 x 109, 21 tall |
| `rear_R` | 352.0 | 172 x 171, 252 tall | on its side: 252 x 251, 87 tall |
| `rear_L` | 377.6 | 173 x 173, 252 tall | on its side: 252 x 231, 87 tall |

"On its back" is the board's normal up; a side is the span of the solid's voxel centres plus the cube's own width along it, at the best whole degree of turn. The tight ones are the front panel lying (287, 286) and the corner pieces on their sides (284, 285); each has a roomier position. Which position each piece is printed in is not decided: it sets where supports go and which way each lap's faces and each insert's hole lie.

**Strength of the joined layer** (`organic_strength.py`'s run of `main` on the sketch's field, the knots solid): largest stress 5.2 MPa (6.1 today), largest displacement 2.34 mm (2.62 today), own weight 0.25 MPa; the push on every strand and cross-thread, 81 of 81, at most 4.6 MPa and 0.98 mm (5.8 MPa and 0.67 mm today). It passes against the 10 MPa allowable. 760 s.

That run reads a joint as a solid knot. It does not prove the joints: a half of a lap at its root is a half disc of radius 10, whose section modulus across the parting plane is 0.19 R^3 = 191 mm3, about that of a round bone of radius 6.2 (the lip is 5.5 to 7, the rings 6.5), less the screw's hole. So by hand a joint is about as strong in bending as the bone it sits on, if the screw holds the halves shut. Whether it does (the insert in PETG, the clamp across the layers) no source measured, and the strength run cannot say: **one joint is to be printed and tried by hand before the pieces are printed.**

**Not in this sketch.** The holes (the bore, the head's recess, the insert's pilot: they belong in the 0.75 mm export of a piece); the gap at a lap's shoulders; a piece's strength while it is handled alone; the print position of each piece; where in the code a joint and a printable piece live.

## The trial joint (20 Nov 2026)

`docs/plans/sketches/joint_trial.py` makes one joint by itself to print and try by hand: the size the second sketch builds on the layer (bone radius 6, knot radius 10, lap 20, taper 8), each half with a 35 mm stub to hold it by, 69 mm long and about 9 cm3. It is meshed at 0.4 mm, with the layer's mesher. The head's half has a 3.4 mm bore and a 7.8 mm recess (the skeleton's counterbore for a head on its washer) that leaves 5 mm of plastic under the washer (what the layer's pads clamp, so the screw is the pads' M3 x 10 and goes 4.5 mm into the insert); the insert's half has the skeleton's pilot (4.5 mm, 6.7 deep, 3.3 mm of plastic under it). The faces the screw closes have no gap; a tongue's tip stands 0.5 mm off the other half's shoulder.

Measured on the meshes (`runs/28_joint_trial.txt`): the lap faces within 0.005 mm of the parting plane, the bore 3.40 mm (3.36 to 3.44), the recess 7.80 (7.73 to 7.85), the pilot 4.49 (4.44 to 4.53), its floor 6.70 deep, the tongues' tips at 9.50; each half one closed body, its triangles facing outward.

Three files in `out/trial/joint/` (not in the repository), the same two halves lying three ways, because a piece of the layer has up to six joints that point different ways and cannot lie well for all of them; picture `pictures/joint_trial.png` (blue, orange, grey):

- `joint_up.stl`: the lap's faces up, the screw upright. The best case.
- `joint_wall.stl`: the lap's faces upright, printed as walls, the screw lying.
- `joint_down.stl`: the lap's faces down, on supports. The worst case.

What the trial is to answer: whether the halves seat without filing in each position, whether the insert goes in straight and holds when the screw is tightened, whether the knot splits along its layers, and how the closed joint takes a bend by hand against a bare bone of the same size.

**The screws and inserts are in stock.** Thirteen joints take thirteen M3 x 10, washers and inserts more: M3 x 10 from 16 to 29 (the owner has 105, the model may use 84), washers 93 to 106 (380, 304), inserts 104 to 117 (220, 176); figures of today from `cad_b6/report_frame_v0.txt`.

## The owner's answers, 22 Nov 2026

- **The look of the joined layer suits him**, from the three renders: the front film narrower with open corners, thirteen knots, the hood's roof 13 mm shorter on the right.
- **The trial joints are printed and looked at: no problem with any of the three positions** (the lap's faces up, upright, and down on supports). So the joint is no longer the open question of this plan; what was not measured stays not measured (no load was put on a joint but by hand).
- **His one remark: a support that lands in a hole is hard to get out of it.** He prints the layer with tree supports (`docs/printer-and-materials.md`). This belongs to the print position of each segment and to its export (stage B below): a hole of a joint or of a pad is at most 7.8 mm wide and prints without support in any position, so no support is to stand in one.

## Revision 20, stage A: the layer with its joints, cut into segments (specification, 22 Nov 2026)

The main session checked each number below against the code or against the sketch's field (`out/split/a.npz`) before this went to the implementer; what was measured is said where it stands.

### Names

- A **piece** stays what it is (`organic_frame.PIECES`): a body built by itself on its own pads, 3 mm from the others. `main` stays one piece on its twelve pads, and the strength run, the clearances, the film members and the manifest read it as now.
- A **segment** is a printable part of `main`: what is left of it between the joints. Eight of them, named as in the second sketch.
- A **joint** is a half-lap on a bone, closed by one M3 x 10 with a washer into an insert: a knot round the bone, parted by the plane through the knot's axis across the screw.

### `hardware.py` and `frame_v0.py`: the screws of the joints

- `hw.ORGANIC_JOINTS`: the thirteen names, a tuple: `lip_L`, `card_L`, `low_L`, `post_L`, `rail_L`, `sweep_L`, `lip_R`, `card_R`, `low_R`, `post_R`, `rail_R`, `sweep_R`, `tie3_L`. Where each stands is the layer's (it follows the bones), so it is in `organic_frame.py`.
- A joint clamps `hw.ORGANIC_PAD_H` (5 mm) under the washer, as a pad does, so its screw is the pads' (M3 x 10, 4.5 mm into the insert, by `screw_fit`). No hole is cut in any skeleton part: `parts_manifest.py` must name no part.
- The fastener list gains one row for the joints, and check 15's bill counts them: M3 x 10 from 16 to 29 (84 allowed), washers 93 to 106 (304), inserts 104 to 117 (176), screws in all 102 to 115 (today's figures read from `cad_b6/report_frame_v0.txt`). Check 15 derives its bill from the pilots in the solids, and a joint has none there, so the joints enter the bill by their count; the report's line for M3 x 10 says how many are pads and how many joints. Check 5's count of the layer's pilots stays 16.
- `test_checks.py`, one case more: with `hw.ORGANIC_JOINTS` patched to 70 names the stock check fails for M3 x 10 (16 + 70 is over 84), and with today's table it passes with 29.

### `organic_frame.py`: the layer as the second sketch builds it

Ported from `docs/plans/sketches/split_layer_sketch.py`, which is the reference for every function named here (it was run with `SK_LIP_OFF=0,7`; nothing else was set).

- Constants: the joint (`JOINT_LAP` 20, `JOINT_TAPER` 8, `JOINT_BLEND` 6, `JOINT_BONE_R` 6; the knot's radius is `KNOT_R`, 10); the seams (`FRONT_SEAM_X` 127; `LOW_SEAM_X` -127 and 140; `POST_SEAM_Z` 150; `RAIL_SEAM_Y` 165; `REAR_SEAM_ARC` 24; `TIE3_SEAM_ARC` 24; `LIP_KNOT_OFF` 7, the lip's knots stand this far from the lip's axis along the joint's third direction, which there is minus the board's u); the roof's right end (`ROOF_X1` 104; the cheeks stay at `HOOD_X`); the films' ends by the front seams (`FILM_IN_X` = the seam - lap / 2 - taper - 6 = 103, `FILM_OUT_X` = the seam + lap / 2 + taper + 4 = 149).
- `SEGMENTS`: the segments in the order they go on the skeleton, each with the pads it is meant to hold: `rear_R` (`base_mid_R`, `rear_foot_R`, `rear_post_R`), `rear_L` (the same three of the left), `rail_R` (`front_foot_R`), `post_R` (`front_post_R`), `foot_L` (`front_foot_L`, `front_post_L`), `corner_R` (`neck_top_R`), `corner_L` (`neck_top_L`), `front` (none).
- `JOINTS`: one row per name of `hw.ORGANIC_JOINTS` (the two sets of names are asserted equal): the bone, where on it (a world coordinate, or millimetres along it from its start), the screw's direction towards the driver, the knot's offset, the segment on the bone's start side, the segment on its end side, the segment with the head. The rows are the sketch's `joint_table()`.
- `joint_frames(lines)` (the sketch's `joints`): per joint the knot's centre P, the bone's direction e there, the screw's direction s made square to e, the third t = e x s.
- `bone_members()`: the roof's centre line ends at `ROOF_X1`; one knot member per joint (the sketch's `knot_member`) is appended after the bones, in the table's order.
- `film_list()`: the sketch's, film for film (the same seeds, counts, radii and sags): the two films between the bone over the card and the lip each in an inner part and an outer part of two strands; the front film between X -103 and 103, 9 strands and 8 cross-threads (`FRONT_FILM`); the right ring's film landing on the post above the post's seam.
- `finish_piece`: for `main`, with the pads' bores, the head's recess of each joint: a cylinder of radius `frame_v0.M3_CB_D / 2` (3.9) about the screw's axis from `hw.ORGANIC_PAD_H` above the parting plane out to `KNOT_R + 3` (measured on the sketch's field: 62 to 82 voxels each). The clearance bore (3.4) and the insert's pilot (4.5) are two or three voxels wide on this grid and are not cut here: they belong to a segment's export (stage B), and the check of the screw's column below keeps their walls.
- `saved_arrays`: `joints` (n x 9: P, e, s), `joint_names`, `joint_a`, `joint_b`, `joint_head`, `segments` (the names in `SEGMENTS`' order), `pad_segment` (per pad: its segment, an empty string for a pad of another piece).
- `check()`: the skeleton and the hardware in a driver's way to each joint's screw, on the exact solids (the sketch's `drivers_main`): a cylinder of radius `HEAD_R` from the knot's surface, `HEAD_REACH` long, may share no volume with any part or any piece of hardware. A hit is a failure `ORGANIC_JOINTS <joint>: <what> stands in the driver's way`. On the sketch all thirteen are free. (As specified this left out the keep-out zones of `hw.KEEP_OUT`, the room of the plugs, the ports and the hoses, as the sketch did; after the review they are judged too, and none is hit.)
- `BED_NOT_SPLIT["main"]` now says that `main` is printed as the segments `organic_split.py` cuts it into and is judged there.
- **What proves the port:** `d_main` of the new field equals the sketch's `out/split/a.npz` at every voxel outside the thirteen recesses, inside them the new field has no solid voxel, and `d_rear_panel` is equal everywhere; the film record of `main` is 56 strands and 27 cross-threads made, 2 taken out, none torn. Volume of `main`: 1977.0 cm3 less the recesses.

### `organic_split.py` (new): the cut and what is asked of it

It imports `organic_frame`, reads `out/organic/field.npz` and nothing else (no CadQuery), writes `cad_b6/report_organic_split.txt`, and exits 1 when a check fails. Every check is a function of the saved arrays, so `test_organic.py` can damage a copy. It runs in a few seconds.

- **The cut** (`cut(z)`). A joint's zone is every solid voxel of `main` within `KNOT_R + 3` of the knot's axis and within lap / 2 + 3 of its centre along the bone; two zones may not share a voxel. In a zone a voxel belongs, over the lap, to the segment with the head when it lies on the screw's side of the parting plane and to the other segment otherwise; beyond the lap's ends, to the segment of that side of the bone. Outside the zones the solid falls into face-connected bodies, and each takes the name of the one segment whose zone voxels it touches. A body that touches two segments is a failure (`ORGANIC_SEGMENTS <a> and <b> are joined outside a joint`: a film or a bone crosses a seam), and so is one that touches none. No table says which bone or film belongs to which segment: the cut finds it. Run on the sketch's field: eight bodies outside the zones, each touching one name, and every voxel gets the segment the sketch's own cut (nearest member, with its repairs) gave it, 0 voxels otherwise.
- **Loose bits.** A segment must be one face-connected body. Bits of it that are loose from its largest body, lie in a zone and are together under 20 mm3 belong to no segment (on the sketch: one voxel, 3 mm3, of `corner_L`); they are reported, and more than that is a failure.
- **Segments** (`ORGANIC_SEGMENTS`): the names found are `SEGMENTS`'; each holds the pads it is meant to and no other (the pad's join point of `body_checks` lies in its body); a segment with no pad has at least three joints (`front` has six); in every joint the segment with the head goes on after its neighbour. The report gives each segment's volume, mass, pads and joints.
- **Joints** (`ORGANIC_JOINTS`). The knot is whole: every grid point within `KNOT_R` less one voxel of the knot's axis over the lap is solid, but for the recess. The screw's column is whole: on the head's side every grid point within `M3_CB_D / 2 + PAD_HOLE_WALL` (6.0) of the screw's axis from the parting plane to `hw.ORGANIC_PAD_H` is solid; on the insert's side every one within `hw.M3_PILOT_D / 2 + PAD_HOLE_WALL` (4.35) down to `hw.M3_PILOT_DEPTH` and one voxel more. Measured on the sketch's field: all thirteen knots and columns whole (the columns hold 133 to 200 and 115 to 154 grid points).
- **The driver's way** (`ORGANIC_JOINTS`). No solid voxel of any piece in the cylinder of radius `HEAD_R` about the screw's axis from the recess's end (`KNOT_R + 3`) to `KNOT_R + HEAD_REACH`; a cylinder with no grid point in it is a failure. No hose and no cable there either: the surface of each (its centre line from the field's strand arrays, read at steps of at most `STRAND_MARK_STEP`, and its radius) stays out of that cylinder, taken from the knot's surface (`KNOT_R`) and with its ends. (As specified the rule read only the points of a centre line that lie along the stretch, so a hose that reached into the cylinder's end passed; changed after the review.) On the sketch: no voxel at any of the thirteen, and the nearest strand is 58.6 mm outside a cylinder (a card hose, at `rail_R`).
- **The bed** (`ORGANIC_SEGMENTS`). A segment must fit `frame_v0.MAX_PART` in at least one of four positions (standing as on the case, on its side, on its back with the board's normal up, on its rear), turned about the vertical by some whole degree: both sides on the bed and the height, each the span of the voxels' centres plus the cube's own width along it, as `bed_fit` counts it. Every position's figures are reported. No segment is exempt. The sketch's table above is what to expect (its figures were taken on a sample of the voxels; the check takes them all).

### `test_organic.py`

Each new check gets a case on a damaged copy of the arrays, and each expected failure names its check: a bridge of solid voxels between two segments outside a zone; a bone of a segment cut through; a pad's row given to another segment; a joint whose head is in the segment that goes on first; a knot with a notch in the lap; a column with a hole beside the screw; a block of the layer in a driver's way; a hose's line laid through a driver's way; two segments merged into one that fits no position; loose bits over 20 mm3; a joint that names a segment `SEGMENTS` does not have. The undamaged field passes all of them. The case that today expects `main` to be reported and not judged against the bed is replaced by the segments' bed cases (the same strictness: a limit that fails when it is passed). The pinned counts (52 quick, 74 full) rise by the cases added; the report says the counts before and after.

### What stage A does not do (stage B, next)

- The export of each segment for printing: a finer mesh, the lap cut exactly with 0.5 mm at the shoulders, the clearance bore, the pilot, the pads' bores.
- The print position of each segment and its supports, with the owner's remark: positions in which as few holes as possible face a support, and a way to keep supports out of the holes that still do.
- The segments in `organic_manifest.py` (which printed segment changed).
- The strength of a segment handled alone; the order of mounting tried on the model.

### After the implementer

The main session reruns the chain of the `verify` skill, the comparison with the sketch's field, and the full `organic_strength.py` (on the sketch: 5.2 MPa, 2.34 mm, 81 probes; its load cases become 1 + 320 + 2 x 81 = 483 for `main` and 349 for `rear_panel`, 832 against the 868 recorded, which the budget reads as probes lost: the budget is rewritten in a commit of its own, with the layer's volume). Then one review of the change, the commit, the budgets, the documents and the previews.

## Stage A as built (22 Nov 2026)

The implementer (Claude Opus) ported the sketch; the main session read the whole change, reran every script, and fixed what the review found.

**The port is exact.** The new field's `d_main` equals the sketch's at every voxel outside the thirteen recesses (0 differ), the recesses hold no solid voxel (the sketch had 955 there), and `d_rear_panel` is equal value for value. `main` is 1973.8 cm3 (2507 g of PETG solid; 2015.5 before), the layer 2279.3 cm3 with the rear panel. Film record of `main`: 56 strands and 27 cross-threads made, 2 taken out (one strand cut and the cross-thread on it), none torn, 2 builds.

**The segments** (`cad_b6/report_organic_split.txt`): eight bodies outside the zones, each touching one name; one loose voxel of `corner_L` (3.4 mm3) in a lap.

| Segment | cm3 | g | Pads | Joints | Fits the bed |
|---|---|---|---|---|---|
| `rear_R` | 352.0 | 447 | 3 | 2 | standing 172 x 171, 252 tall; on its side 252 x 231, 87 tall |
| `rear_L` | 377.6 | 480 | 3 | 2 | the same |
| `rail_R` | 22.3 | 28 | 1 | 1 | every position |
| `post_R` | 48.9 | 62 | 1 | 2 | every position |
| `foot_L` | 89.6 | 114 | 2 | 4 | every position |
| `corner_R` | 324.5 | 412 | 1 | 4 | on its side and on its back; not standing |
| `corner_L` | 266.5 | 338 | 1 | 5 | on its side and on its back; not standing |
| `front` | 492.5 | 625 | 0 | 6 | standing 256 x 255, 273 tall; on its back 232 x 287, 179 tall; Y up 273 x 287, 95 tall |

The sketch's table gave `rear_R` on its side as 252 x 251: that figure came from the sample of voxels the sketch took; on all of them it is 252 x 231.

**The joints.** All thirteen knots and screw columns are whole (every grid point solid). No voxel of the layer in a driver's way; the nearest hose or cable is 35.3 mm from a cylinder (a CPU hose; with the rule of before the review, which read only the strands alongside a way, the nearest was 58.6 mm, a card hose at `rail_R`); no skeleton part, hardware or keep-out zone in one on the exact solids. Four ways (`card_L`, `card_R`, `post_L`, `post_R`) run off the grid's front edge and are judged on the part inside it: no layer stands outside the grid, and the exact check takes the whole length.

**The screws.** M3 x 10: 29 (16 pads, 13 joints) of the 84 allowed; washers 106 of 304; inserts 117 of 176; 115 screws in all. No skeleton part changed (`parts_manifest.py`: no differences).

**Strength** (`organic_strength.py`, full run, 847 s): `main` 5.2 MPa and 2.35 mm at worst under the 30 N pushes, 0.25 MPa under its own weight; its 81 probes all pushed, at most 4.6 MPa and 0.99 mm; `rear_panel` as before (6.4 MPa, 0.96 mm). It passes. The joints are solid knots in that run. Load cases 832 (868 recorded): the budget is rewritten in its own commit.

**The review** (a Claude Opus subagent: Grok is paused until 24 Nov 2026) found no defect in the cut, the joints' frames, the masks, the bed positions or the films, and ran the checks on damaged copies of its own. What it found, and what was done:

- Paths of the new checks with no test case (the exact check of the drivers' ways among them): fifteen cases added. `test_organic.py`: 104 cases, 82 with `--quick` (74 and 52 before; 31 added, one replaced). `test_checks.py`: 330 (328; the joints in the bill, and their screw's fit).
- The hose rule and the keep-out zones, as noted in the specification above: both made stricter; both pass.
- The screw's column on the head's side lies wholly inside the knot's mask today, so it judges nothing the knot check does not. It is kept for stage B, where the bore and the pilot are cut: the knot's mask must then leave them out.
- `assembly_access.py` needed a bill entry for the joints' fastener row (it fails a row it has no rule for); its count comes from the same table as the row's, so it cannot fail. Left so, said in the code.
- `organic_manifest.json` is rewritten in the revision's commit.

**Not checked in stage A:** that each segment can be brought to its place past the skeleton and the hardware (the reviewer's small calculation found a direction for each segment past its laps and pads, the skeleton left out; `front` has exactly one, along the board's normal); the strength of a segment handled alone; a joint under a measured load.

## Stage B, first sketch: one segment exported for printing (22 Nov 2026)

`docs/plans/sketches/segment_export_sketch.py` makes a segment's mesh from a finer grid than the layer's (run kept as `runs/30_segment_export_rail_R.txt`, picture `pictures/segment_rail_R.png`):

1. the field of `main` round the segment is interpolated on a grid of 0.5 mm;
2. outside the joints' zones a point is the segment's when the nearest solid voxel of `main` is; in a zone the whole knot is taken;
3. each joint is cut exactly as the trial joint was: the half-lap with 0.5 mm at the tongue's tip and no gap on the faces the screw closes, the bore and the recess in the half with the head, the blind pilot in the other;
4. each pad's bore and driver channel are cut again exactly, and nothing is left under the pad's face plane round the screw;
5. the layer's mesher, the largest body, the triangles outward, the mesh turned to its position on the bed.

Tried on the smallest segment, `rail_R`, with X up (both its screws upright, both holes opening upward, so no support stands in a hole): one closed body, 22.21 cm3 (22.3 on the layer's grid), 28 g; 37 x 140 mm on the bed, 21 tall. Measured on the mesh: the joint's bore 3.39 mm (asked 3.4; 3.27 to 3.46), the recess 7.80 (7.8), its floor 4.99 above the parting plane (5), the lap face within 0.012 mm of the plane; the pad's bore 3.49 (3.5), the driver channel 7.19 (7.2), the pad's seat within 0.2 mm of its plane. The file is `out/print/rail_R.stl` (not in the repository).

What the sketch shows about printing it: the segment lies on the bed on 12 mm2 only. The pad's seat is not the lowest point of the piece: the rail passes below the pad's face plane beside the rib. 1940 mm2 faces down, which is most of the underside, so it prints on supports whichever way it lies, and the lap's face is among what faces down (the trial joint's third position, which printed without a problem).

**Still to do in stage B:** the same for the seven larger segments (the corner pieces are about 250 x 300 x 320 mm, 190 million points at 0.5 mm: the grid's step or the way it is filled has to be chosen for them); the print position of each, by which holes face a support; small pits on the pad's knot in the picture, not yet looked at; the export, its checks and its tests in `cad_b6/organic_split.py`; the segments in `organic_manifest.py`.
