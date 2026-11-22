#!/usr/bin/env python3
"""B6 «Шатёр»: hardware block-out and mounting interfaces.

Single source of truth for every hardware dimension, its placement and the
coordinates of its mounting holes. frame_v0.py imports everything from here.

World, mm: X right (seen from the front), Y depth (front = 0, grows backwards),
Z up. Hardware zero Z = 0; the desk plane is Z = -15.

Board space (v, u, n): v from the rear-I/O edge along the 244 side, u from the
bottom edge along the 305 side (towards the CPU), n out of the component face.
The board is tilted 45 deg about X:
    bp(v, u, n) = (-122 + v, 60 + (u - n) C, 30 + (u + n) C),  C = cos 45
"""

from __future__ import annotations

import math

import cadquery as cq
from cadquery import Compound, Solid, Vector, Wire

C = math.cos(math.radians(45.0))
TILT_DEG = 45.0
ORIGIN = (-122.0, 60.0, 30.0)          # board-space origin in world coordinates
DESK_Z = -15.0

N_DIR = (0.0, -C, C)                   # board normal (n), world
U_DIR = (0.0, C, C)                    # along the 305 side, world


# ---------------------------------------------------------------------------
# Transforms and box helpers
# ---------------------------------------------------------------------------
def bp(v: float, u: float, n: float) -> tuple[float, float, float]:
    return (ORIGIN[0] + v, ORIGIN[1] + (u - n) * C, ORIGIN[2] + (u + n) * C)


def bp_yz(u: float, n: float) -> tuple[float, float]:
    """(Y, Z) of a board-space point; independent of v."""
    return (ORIGIN[1] + (u - n) * C, ORIGIN[2] + (u + n) * C)


def x_to_v(x: float) -> float:
    return x - ORIGIN[0]


def bs_of(x: float, y: float, z: float) -> tuple[float, float, float]:
    """(v, u, n) of a world point: the inverse of bp."""
    a, b = (y - ORIGIN[1]) / C, (z - ORIGIN[2]) / C        # u - n and u + n
    return (x - ORIGIN[0], (a + b) / 2, (b - a) / 2)


def to_board(shape) -> Solid:
    """A world shape expressed in board space (v, u, n), as (x, y, z): the inverse of bs_box's placement."""
    moved = shape.translate(Vector(-ORIGIN[0], -ORIGIN[1], -ORIGIN[2]))
    return moved.rotate(Vector(0, 0, 0), Vector(1, 0, 0), -TILT_DEG)


def bs_box(v0, v1, u0, u1, n0, n1) -> Solid:
    """Axis-aligned in (v, u, n), rotated +45 deg about X, moved by ORIGIN."""
    b = Solid.makeBox(v1 - v0, u1 - u0, n1 - n0, Vector(v0, u0, n0))
    b = b.rotate(Vector(0, 0, 0), Vector(1, 0, 0), TILT_DEG)
    return b.translate(Vector(*ORIGIN))


def wbox(x0, x1, y0, y1, z0, z1) -> Solid:
    return Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, Vector(x0, y0, z0))


def bs_place(shape):
    """A shape built in board-space axes (v, u, n) as (x, y, z), moved to where it stands: the placement bs_box applies."""
    return shape.rotate(Vector(0, 0, 0), Vector(1, 0, 0), TILT_DEG).translate(Vector(*ORIGIN))


def rad420_fan_opening(k: int, u0: float, u1: float) -> Solid:
    """The open air path of the 420's fan number k (0, 1, 2 from -X): a circle of opening_d cut to opening_flats across the flats on both
    axes (FAN_P14), about the fan's centre, as a prism along u from u0 to u1. A probe for what may not stand in the way, not hardware."""
    d, flats = FAN_P14["opening_d"], FAN_P14["opening_flats"]
    v, n = x_to_v(RAD420_FAN_X[k]), RAD420_MID_N
    disc = Solid.makeCylinder(d / 2, u1 - u0, Vector(v, u0, n), Vector(0, 1, 0))
    square = Solid.makeBox(flats, u1 - u0, flats, Vector(v - flats / 2, u0, n - flats / 2))
    return bs_place(disc.intersect(square))


def bs_cyl(radius, v, u, n0, n1) -> Solid:
    """Cylinder with its axis along n, centred at (v, u), from n0 to n1, placed like bs_box."""
    c = Solid.makeCylinder(radius, n1 - n0, Vector(v, u, n0), Vector(0, 0, 1))
    c = c.rotate(Vector(0, 0, 0), Vector(1, 0, 0), TILT_DEG)
    return c.translate(Vector(*ORIGIN))


def hose_chain(points, radius, transition: str = "round") -> Solid:
    """A circle of `radius` swept along the polyline `points` (world), round at the joints: the union of a
    cylinder per segment and a sphere per interior joint, built as one sweep because fusing fifty
    cylinders and spheres took 5 s per hose. Both ends are flat, square to the first and last segment, so
    the chain touches the collar it leaves and the box of the port it enters instead of burying a
    hemisphere in them."""
    pts = [Vector(*p) for p in points]
    path = Wire.makePolygon(pts)
    start = Wire.makeCircle(radius, pts[0], (pts[1] - pts[0]).normalized())
    out = cq.Workplane().add(start).toPending().sweep(cq.Workplane().add(path), transition=transition).val()
    assert out.isValid() and len(out.Solids()) == 1, "hose sweep failed"
    return out


# ---------------------------------------------------------------------------
# Hardware dimensions (boxes)
# ---------------------------------------------------------------------------
BOARD_BS = (0, 244, 0, 305, -2, 0)
# PCIe slot centrelines along u (slot 1..7, pitch 20.32). Measured on the scan of the real board
# (refs/board_scan_overlay.png): PCI_E1 is ATX slot 6. The card's PCB sits on the centreline and
# its cooler lies towards smaller u: 51 thick, 2.5 mm allowed on the back side.
SLOT_U = [22.48, 42.80, 63.12, 83.44, 103.76, 124.08, 144.40]
GPU_SLOT_U = SLOT_U[5]
GPU_BS = (-2, 278, 75.6, 126.6, 0, 150)

# CPU socket centre (v, u) measured on the same scan, +-3 mm.
CPU_SOCKET_VU = (134.0, 217.0)
# Reference keep-outs read off the scan, +-5 mm (see KEEP_OUT below): memory slots with modules,
# 24-pin connector with plug, EPS 8-pin with plug.
DIMMS_BS = (183, 221, 146, 290, 0, 45)           # read off the scan: slots span u 146..291; u1 290 because the EPS box starts there
ATX24_BS = (226, 244, 190, 246, 0, 40)
EPS_BS = (178, 230, 290, 305, 0, 40)
# CPU block (ARCTIC LF3 Pro 420 2D drawing, refs/arctic_block_side_measured.png): a round body and a
# lug with the two fittings on the side that faces the graphics card (towards smaller u). The hose
# leaves each collar square to the board. Collars are treated as fixed.
CPU_BODY_R, CPU_BODY_TOP_N = 45.5, 76.0
CPU_BASE_N = 7.5                                   # cold plate above the board (CPU package height, approx.)
CPU_COLLAR_RISE = 67.2                             # collar top above the cold plate
CPU_COLLAR_TOP_N = round(CPU_BASE_N + CPU_COLLAR_RISE, 3)         # 74.7, also the lug top
CPU_COLLAR_U = round(CPU_SOCKET_VU[1] - 54.6, 3)   # collar axis, 54.6 mm from the socket centre towards smaller u
CPU_LUG_HALF_V = 22.0
CPU_LUG_U = (round(CPU_SOCKET_VU[1] - 62.97, 3), CPU_SOCKET_VU[1] - 40.0)
CPU_COLLAR_HALF_SPACING = 11.9                     # the two collars are 23.8 apart about the socket centre in v

# Hoses: the routes are in hoses.py; the keep-outs are chains of cylinders along them with the hose
# radius plus an allowance. Hose radii: ARCTIC OD 12.4, the GPU's OD 11.2 measured on the 5090 sister card.
CPU_HOSE_R, GPU_HOSE_R = 6.2, 6.0
HOSE_ALLOW = 1.8
CPU_HOSE_KEEP_R = CPU_HOSE_R + HOSE_ALLOW           # 8.0
GPU_HOSE_KEEP_R = GPU_HOSE_R + HOSE_ALLOW           # 7.8

RAD360_INNER_N = 122.0                             # the 360's inner face, raised from 90 (owner accepted 122)
RAD360_BS = (-75, 319, 184, 305, RAD360_INNER_N, RAD360_INNER_N + 55)   # core n 122..152 (inner), fans n 152..177 (outer)
RAD360_CORE_N = (RAD360_INNER_N, RAD360_INNER_N + 30)
RAD360_FAN_N = (RAD360_INNER_N + 30, RAD360_INNER_N + 55)
# 420 at 90 deg to the board behind its top edge (board space), ported core face towards the board (u = 310),
# fans on the outer face (u = 378) blowing down-slope along the board. 68 mm stack (ARCTIC drawing: 38 core + 27 fan
# + 3 mm between them, where the antlers' plate is clamped, revision 11), 458 long in v. The core is 138 mm wide in n (RAD420_BS, RAD420_CORE_N): its
# underside is the plane n = -15, a 45 deg face rising to the back. The fans are 140 mm wide (FAN_P14, ARCTIC drawing), 1 mm more than the core on each
# long side: n -16..124 (RAD420_FAN_N), and 420 long (RAD420_FAN_V), the end tanks of the core stand 19 mm past them. RAD420_ENV_BS is the box round the whole stack; the hardware "rad420" is two solids under one name,
# the core and the fans (build_hardware), and the 3 mm between them are empty.
RAD420_BS = (-107, 351, 310, 378, -15, 123)            # the core's width in n; u runs over the whole stack
RAD420_CORE_N = (RAD420_BS[4], RAD420_BS[5])
RAD420_CORE_U = (310, 348)
RAD420_PLATE_U = (348, 351)                            # the gap between core and fans: the bracket plate goes here
RAD420_FAN_U = (351, 378)
RAD420_MID_N = (RAD420_CORE_N[0] + RAD420_CORE_N[1]) / 2       # 54
# The fans (ARCTIC P14 Pro, the ones that come on the LF3 Pro 420) from ARCTIC's drawing "P14 Pro Fan Mounting Pattern", rev. 2025-05-14, which the owner
# opened: holes 125.00 apart on both axes (not the 124.5 of the side fans, which are another product), hole diameter 4.30, frame 140.00 square, the
# opening a circle of 140.00 cut to 136.00 across the flats on both axes, about the fan's centre. ARCTIC does not dimension the radiator's own holes;
# they are taken from the fan. The 3 fans stand edge to edge along the radiator's length (pitch = frame), centred on the middle of its width in n.
FAN_P14 = dict(source="ARCTIC P14 Pro Fan Mounting Pattern, rev. 2025-05-14", pitch=125.00, hole_d=4.30, frame=140.00, opening_d=140.00, opening_flats=136.00)
RAD420_FAN_X = tuple(k * FAN_P14["frame"] for k in (-1.0, 0.0, 1.0))         # world X of the three fans' centres: -140, 0, 140
RAD420_FAN_N = (RAD420_MID_N - FAN_P14["frame"] / 2, RAD420_MID_N + FAN_P14["frame"] / 2)      # the fans' width in n: -16..124, the core's 138 plus 1 mm each side
RAD420_FAN_V = (x_to_v(RAD420_FAN_X[0] - FAN_P14["frame"] / 2), x_to_v(RAD420_FAN_X[-1] + FAN_P14["frame"] / 2))     # the fans' length: three frames edge to edge, X -210..210 (the radiator is 458 long, the end tanks stand 19 mm past the fans)
RAD420_ENV_BS = (*RAD420_BS[:4], *RAD420_FAN_N)         # the whole stack, fans' width: what the 420 occupies, for keep-outs
# Ports (ARCTIC drawing page 2, refs/arctic_radiator_ports_*.png): two collars stand on the FACE of one end
# tank, square to it, 8.4 mm in from the radiator's end, 23.8 mm apart about the middle of the 138 mm width,
# collar diameter 20, top 20 mm above the core face. They are not axial. The MSI 360's ports are like ARCTIC's.
RAD420_PORT_INSET, RAD420_PORT_HALF_SPACING = 8.4, 11.9
RAD360_PORT_INSET = RAD420_PORT_INSET
RAD420_PORT_D, RAD420_PORT_RISE = 20.0, 20.0
PSU_W = (-75, 75, 165, 375, 0, 86)              # Seasonic PRIME TX-1600 Noctua Edition (120 mm fan), fan face up, IEC Y = 375, modular Y = 165

# Revision 7: the two 140 x 140 x 25 fans stand on the flanks, one under each end of the 360, blowing OUT. Revision 13: both moved outwards to X +-235..+-260,
# beyond the CPU hoses (which run down the left flank at X -228..-213 in the fan's footprint; a fan whose inner face is at X -235.5 or further out is 6 mm clear of
# them), so that the cables of the board's rear connectors and of the card's video outputs have room behind the left fan (docs/plans/external-cables.md). The place in
# u and n is unchanged. Edges along the board's u and n, thickness along X. Hole axes along X, four corners on the 124.5 mm pattern about the box centre in (u, n).
FAN_SIDE_X = {"fan_side_right": (235.0, 260.0), "fan_side_left": (-260.0, -235.0)}
FAN_SIDE_INNER_X = {"fan_side_right": 235.0, "fan_side_left": -235.0}     # the face towards the board
FAN_SIDE_IN = {"fan_side_right": -1, "fan_side_left": 1}                  # direction of X towards the board
FAN_SIDE_U, FAN_SIDE_N = (120.0, 260.0), (-42.0, 98.0)
FAN_PITCH = 124.5
FAN_APERTURE_D = 134.0                                                     # open diameter that no bracket may enter
FAN_CENTRE_UN = ((FAN_SIDE_U[0] + FAN_SIDE_U[1]) / 2, (FAN_SIDE_N[0] + FAN_SIDE_N[1]) / 2)
# corner holes (u, n): A low u / low n, B high u / low n, C low u / high n, D high u / high n (n up = away from the board)
FAN_SIDE_HOLES_UN = {
    "A": (FAN_CENTRE_UN[0] - FAN_PITCH / 2, FAN_CENTRE_UN[1] - FAN_PITCH / 2),
    "B": (FAN_CENTRE_UN[0] + FAN_PITCH / 2, FAN_CENTRE_UN[1] - FAN_PITCH / 2),
    "C": (FAN_CENTRE_UN[0] - FAN_PITCH / 2, FAN_CENTRE_UN[1] + FAN_PITCH / 2),
    "D": (FAN_CENTRE_UN[0] + FAN_PITCH / 2, FAN_CENTRE_UN[1] + FAN_PITCH / 2),
}
FAN_SIDE_NAMES = tuple(FAN_SIDE_X)


def fan_side_bs(name):
    """Board-space box (v0, v1, u0, u1, n0, n1) of a side fan."""
    x0, x1 = FAN_SIDE_X[name]
    return (x_to_v(x0), x_to_v(x1), FAN_SIDE_U[0], FAN_SIDE_U[1], FAN_SIDE_N[0], FAN_SIDE_N[1])

# ---------------------------------------------------------------------------
# Revision 9: the front I/O module of the owner's Fractal North XL. Revision 18 (docs/plans/front-and-outline.md): the light line and the front sill are gone; the module sits in
# its carrier (frame_v0.py, front_io_carrier), which stands on beam_front and is screwed to it from below, under the organic layer's hood.
# EVERYTHING IN THIS BLOCK IS A PLACEHOLDER until the owner has measured the module: the box, the screw positions.
# ---------------------------------------------------------------------------
# PLACEHOLDER until the module is measured: the module with its housing, world x0, x1, y0, y1, z0, z1 (165 x 42 x 36). The ports face forwards
# and upwards, parallel to the board, so a plug goes in along the board's normal.
FRONT_IO_W = (-70.0, 95.0, 0.0, 42.0, 10.0, 46.0)
# Ports in a row along X, as read off refs/north_io_front_measured.png (7.3 px/mm on the USB-A shells; the panel measures 208 mm, which is the
# North's width). Centre to centre, +-1 mm. The module has no reset button.
FRONT_IO_ROW = ("power button", "headphone jack", "microphone jack", "USB-A", "USB-A", "USB-C")
FRONT_IO_PITCH = (22.1, 15.1, 18.2, 22.2, 20.4)         # between consecutive entries of FRONT_IO_ROW
FRONT_IO_OFFSETS = tuple(round(sum(FRONT_IO_PITCH[:k]), 2) for k in range(len(FRONT_IO_ROW)))     # from the power button's centre
FRONT_IO_BUTTON_D = 18.0                                # cap, about
FRONT_IO_ROW_EXTENT = 112.0                             # from the button's outer edge to the USB-C's outer edge, about
FRONT_IO_LED_SLIT_BEYOND = 43.0                         # the power-LED slit runs this far beyond the USB-C, about
# PLACEHOLDER: the module's mounting. Two screws along X into the carrier's end blocks: (x, y, z) on the module's end face and
# the direction out of the module into the holder. Thread, positions, and whether the module has ears at all are not known.
FRONT_IO_SCREWS = (((-70.0, 21.0, 28.0), (-1.0, 0.0, 0.0)), ((95.0, 21.0, 28.0), (1.0, 0.0, 0.0)))
FRONT_IO_SCREW_KIND = "M3"                              # key of INSERTS
# PLACEHOLDER: where the USB 3 and USB-C leads leave the module's rear face, (X, Z). Until revision 18 they were read from the front sill's cable window (its left edge X 40 plus 20 and
# 30, Z in its middle); the sill is gone and the points keep those values. cables.py starts the two routes here; frame_v0.py's check 20 holds them on the module's rear face.
FRONT_IO_LEAD_XZ = {"usb3": (60.0, 30.0), "usbc": (70.0, 30.0)}

FRONT_HARDWARE = ("front_io",)                         # in front of the front plane it must not reach either (check 8)

PSU_REAR_Y = 375.0

# ---------------------------------------------------------------------------
# Drive bays (docs/plans/cables-and-organic.md, "Drive bays: research result" and "Drive bays, pass 1"): one sled on each side of the PSU, the drives
# stand on their far end with the connector end up. Right bay: its outer face looks to +X; the left bay is the right one mirrored in X.
# ---------------------------------------------------------------------------
# The two form factors, from the standards named beside each. Sizes in mm. `rows` are the bottom holes' distances from the connector end, `col_inset` the
# columns' distance from each side edge, `col_pitch` the distance between the two columns. `enter` is how far a bottom screw may enter the drive (SFF-8301:
# 2.39..3.56; SFF-8201: 2.50 at most, no lower limit given, 1.0 is this project's ASSUMPTION). `screw_len` is the screw under its head (the plan's 6-32 x 6.35
# and M3 x 5); head_d and head_h are an ASSUMPTION (pan head).
# The side holes are facts of the standards too, but the sled holds a drive by its bottom holes only and nothing reads them, so they are written down here and not
# as numbers: SFF-8301 has them 28.50 and 130.10 from the connector end, 6.35 above the bottom face; SFF-8201 at the same stations as its bottom holes, 3.00 above it.
# (As numbers, 28.50 would be a hardware value that test_checks.py's literal scanner then looks for in frame_v0.py, where the beams' n0 = -28.5 is a different number.)
DRIVE_FORMS = {
    "hdd35": dict(standard="SFF-8301 Rev 1.9", width=101.60, length=147.00, height=26.10, thread="6-32", col_inset=3.18, col_pitch=95.25,
                  rows=(41.28, 85.73, 117.48), enter=(2.39, 3.56), screw_len=6.35, head_d=6.7, head_h=2.5),
    "ssd25": dict(standard="SFF-8201 Rev 3.4", width=69.85, length=100.45, height=7.00, thread="M3", col_inset=4.07, col_pitch=61.72,
                  rows=(14.00, 90.60), enter=(1.0, 2.50), screw_len=5.0, head_d=5.7, head_h=2.5),
}
# The SATA connector on the connector end (same for both forms): where it starts along the width from one side edge, its length, its height above the bottom face.
DRIVE_SATA = dict(standard="SFF-8323 and SFF-8223", from_edge=13.43, length=42.73, above_bottom=3.5)
DRIVE_PLUG_ZONE = 25.0                     # ASSUMPTION: plug depth and cable bend beyond the connector end (no source found), a keep-out above each drive
DRIVE_ON = {"outer": "hdd35", "inner": "ssd25"}      # which form is on which face of the sled; the inner drive is 7 mm thick (the thickest 2.5 inch form is 15)
# The sled's interface numbers: the drives' places follow from them, so they live here. From the PSU's side (X 75) outwards: air, the inner drive, a boss, the plate,
# a boss, the outer drive.
DRIVE_PSU_AIR = 4.0
DRIVE_PLATE_T = 5.0
DRIVE_BOSS_H = 1.0                         # the boss round each screw hole, so that the drive's board does not lie on the plate
DRIVE_Z0 = 3.0                             # the outer drive's lower end above skid_rear's top face (Z 0)
DRIVE_Y_EDGE = 256.0                       # the outer (3.5 inch) drive's side edge on the connector side; the connector side looks to the front
DRIVE_CENTRED = True                       # the inner drive is centred on the outer one in Y, so that its holes keep clear of the outer drive's counterbores
# What a bay (sled, drives, plug zones) may occupy: the volume the sweep of cad_b6/drive_access.py proved free and reachable.
DRIVE_ENVELOPE = ((78.5, 120.0), (248.0, 375.0), (0.0, 178.0))      # |X|, Y, Z


def drive_layout() -> dict:
    """The right bay as numbers. plate_x is the sled's plate, z_top the height of every drive's connector end. For each face ("outer", "inner"):
    form, dir (the way X goes from the drive's bottom face into the drive), pb_x (X of the bottom face, where the boss tops stand), body (x0, x1, y0, y1, z0, z1),
    holes [(y, z)] the bottom holes in the plane x = pb_x, plug (x0, x1, y0, y1, z0, z1) the keep-out above the connector, and the form's own dict."""
    outer_f, inner_f = DRIVE_FORMS[DRIVE_ON["outer"]], DRIVE_FORMS[DRIVE_ON["inner"]]
    pb_in = PSU_W[1] + DRIVE_PSU_AIR + inner_f["height"]
    plate = (pb_in + DRIVE_BOSS_H, pb_in + DRIVE_BOSS_H + DRIVE_PLATE_T)
    pb_out = plate[1] + DRIVE_BOSS_H
    z_top = DRIVE_Z0 + outer_f["length"]
    faces = {}
    for face, form, pb, d in (("outer", DRIVE_ON["outer"], pb_out, 1.0), ("inner", DRIVE_ON["inner"], pb_in, -1.0)):
        F = DRIVE_FORMS[form]
        y_edge = DRIVE_Y_EDGE + ((outer_f["width"] - F["width"]) / 2 if DRIVE_CENTRED else 0.0)
        xs = sorted((pb, pb + d * F["height"]))
        body = (xs[0], xs[1], y_edge, y_edge + F["width"], z_top - F["length"], z_top)
        holes = [(y_edge + c, z_top - r) for c in (F["col_inset"], F["col_inset"] + F["col_pitch"]) for r in F["rows"]]
        plug = (xs[0], xs[1], y_edge + DRIVE_SATA["from_edge"], y_edge + DRIVE_SATA["from_edge"] + DRIVE_SATA["length"], z_top, z_top + DRIVE_PLUG_ZONE)
        faces[face] = dict(form=form, dir=d, pb_x=pb, body=body, holes=holes, plug=plug, spec=F)
    return dict(plate_x=plate, z_top=z_top, faces=faces)


def _drive_box(side, box) -> Solid:
    x0, x1, y0, y1, z0, z1 = box
    return wbox(*(sorted((side * x0, side * x1))), y0, y1, z0, z1)


# The bays that exist: side name -> sign of X. Only the left one: the PSU's ATX 24-pin, EPS 1 and EPS 2 cables run down the right side of the PSU and round its rear, through
# the volume a right bay needs (X 79..119, Y 252..375), so there is no right bay (docs/plans/cables-and-organic.md). Everything that builds, checks or draws a bay loops over this
# dict; adding "right": 1 back builds the right bay too (it then fails cables.py and drive_access.py until the cables leave that volume).
DRIVE_SIDES = {"left": -1}
DRIVES = tuple(f"drive_{s}" for s in DRIVE_SIDES)                  # the largest occupants of each bay: a 3.5 inch body on the outer face, a 7 mm 2.5 inch body on the inner
DRIVE_PLUGS = tuple(f"drive_plugs_{s}" for s in DRIVE_SIDES)       # the plug keep-outs above them

# Owner's rule (revision 5): nothing may stick out past the radiators' ends (|X| <= 229) or in front of the
# front fans (Y >= 0), because a passer-by could catch it. Frame parts and hose keep-outs are both held to it.
ENVELOPE_X = float(RAD420_BS[1] - RAD420_BS[0]) / 2          # 229
# Revision 13: the side fans stand beyond the radiators' ends, so for the fans, their brackets and their own leads the limit is the fans' outer face. Everything else
# (the skeleton, the hoses, the other cables) keeps ENVELOPE_X.
ENVELOPE_FAN_X = max(abs(x) for xs in FAN_SIDE_X.values() for x in xs)      # 260
FAN_SIDE_PARTS = ("fan_bracket_left", "fan_bracket_right", "hose_guide_cpu")      # the printed parts that may stand out to ENVELOPE_FAN_X (revision 14a: the CPU hose guide stands on the left fan's inner face, |X| 235)
FAN_SIDE_CABLES = ("fan_left", "fan_right")                                  # the cables that may (cables.py)
ENVELOPE_Y0 = 0.0                                            # the front plane (it was the front fans' face until revision 7)
# OWNER DECISION, 19 Nov 2026 (docs/plans/front-and-outline.md, revision 19 part B): the organic layer may stand in front of the front plane, so that the bone over the card can
# stand in front of the plane of the card's fans ("we take the first variant"). The layer alone: ENVELOPE_Y0 stays the limit of the skeleton, the hardware and the cables.
LAYER_FRONT_Y = -24.0                                        # the layer is solid only behind this plane (Y > LAYER_FRONT_Y)
# Revision 6: no frame part may rise above the 420's top edge. The 420 stands at 45 deg, so "above" is meant in board space:
# the top face of the radiator (its fans, 140 mm wide) is the plane n = RAD420_FAN_N[1] and a part reaching past it stands above the radiator seen from
# the side. (In world Z a 10 mm plate behind the fan face is always higher than the radiator's highest corner.)
ENVELOPE_N = float(RAD420_FAN_N[1])                         # 124: the fans stand 1 mm above the core's top face (revision 11, second pass)

# ---------------------------------------------------------------------------
# Mounting interfaces
# ---------------------------------------------------------------------------
# ATX 2.03/2.2 mounting holes (v, u), research report, not yet measured on the owner's board.
# Hole F sits at v = 33.02, not on the rear column (v = 10.16).
ATX_HOLE_D = 3.96
ATX_HOLES_NAMED = {
    "A": (10.16, 16.51), "C": (10.16, 140.97), "F": (33.02, 298.45),
    "G": (165.10, 16.51), "H": (165.10, 140.97), "J": (165.10, 298.45),
    "K": (237.49, 16.51), "L": (237.49, 140.97), "M": (237.49, 298.45),
}
ATX_HOLES = list(ATX_HOLES_NAMED.values())
ATX_ROWS_U = (16.51, 140.97, 298.45)
ATX_STANDOFF_H = 6.35
ATX_BOARD_N = -2.0                       # board underside
ATX_TRAY_N = ATX_BOARD_N - ATX_STANDOFF_H  # tray (beam) surface, -8.35

# rad420 fan screws (6-32), the pattern of FAN_P14 about each fan's centre: world X of the six columns, and n = middle of the width +- pitch / 2.
# The screws go through the fan and the plate into the core (u axis); the plate between them is at u RAD420_PLATE_U.
RAD420_HOLES_X = tuple(sorted(cx + s * FAN_P14["pitch"] / 2 for cx in RAD420_FAN_X for s in (-1.0, 1.0)))      # -202.5 -77.5 -62.5 62.5 77.5 202.5
RAD420_HOLES_N = (RAD420_MID_N - FAN_P14["pitch"] / 2, RAD420_MID_N + FAN_P14["pitch"] / 2)
RAD420_SCREW_PATCH_D = 9.5      # ASSUMPTION, not measured: the footprint of a 6-32 screw's washer (a #6 flat washer is 3/8 in = 9.5 mm across) through which a fan screw clamps the fan and the plate
                                # to the core; strength.py ties the radiator to the plates over a patch of this diameter at each of the twelve screws

# rad360 inner-face threaded holes (n = RAD360_INNER_N): world X and u
RAD360_HOLES_X = (-172.5, -67.5, -52.5, 52.5, 67.5, 172.5)
RAD360_HOLES_U = (192.0, 297.0)

# PSU rear face 150 x 86, 6-32 holes from the lower-left corner seen from behind with the PSU upright.
# The Noctua Edition sits with its fan up and the AC inlet on the viewer's right, which is world -X, and
# the standard pattern applies in that view: world x = 75 - x_hole, z = y_hole.
PSU_FACE_W, PSU_FACE_H = 150.0, 86.0
PSU_PATTERN_FACE = [(6.0, 80.0), (144.0, 80.0), (6.0, 16.0), (120.0, 6.0)]
PSU_PATTERN = [(PSU_FACE_W / 2 - x, z) for (x, z) in PSU_PATTERN_FACE]          # 4 screws
PSU_HOLES = list(PSU_PATTERN)

# Airflow. 420: fans on its outer face (u 351..378) blow down-slope along the board through the core.
# 360: fans on its outer face (n 152..177) blow in from the front face, towards the board.
# Revision 7: the 360 and the 420 fans blow IN; the two 140 mm side fans (one under each end of the 360, on the flanks)
# blow OUT. Air comes in through both radiators, passes over the board and leaves sideways. There are no front fans.

# PLACEHOLDER: n of the surface the card bracket's tab screws onto
GPU_BRACKET_TAB_N = 108.0

# Screws, washers and inserts (revision 12: every screw between printed parts is an M3 socket head cap screw into an M3 heat-set insert).
# The owner's M3 heat-set inserts, owner's measurement (17 Nov 2026): 4.0 mm long, 4.96 mm outer diameter.
M3_INSERT_LEN, M3_INSERT_OD = 4.0, 4.96
# Pilot of an M3 insert: diameter, depth, minimum wall around it. This is the only place the pilot is written down (revision 15, docs/plans/fasteners-m3.md).
# Diameter 4.5: the owner printed the ladder C2_insert_ladder in PETG and reported on 18 Nov 2026 that the insert goes in best at 4.5 to 4.6 mm (docs/plans/fit-gauges.md);
#   4.5 is the low end of that range. The skeleton is ABS, where this is not yet proved: to be confirmed on the first small ABS part that carries an insert.
#   Until then it was 4.4, the row for a 5.0 x 4.0 mm M3 insert in CNC Kitchen's dimension sheet
#   (https://www.cnckitchen.com/s/CNCKitchen_Heat-Set-Insert-Dimensions-and-Design-Guidelines.pdf: hole 4.4, minimum wall 1.6), read by Grok, not re-opened by the main session.
# Depth 6.7: a choice, not the insert's size. The insert sits in the top M3_INSERT_LEN; the rest is room for the screw's tip, which keeps the screw-length window
#   (enter SCREW_ENGAGE_MIN at least, stop SCREW_BOTTOM_GAP short of the bottom) 2.7 mm wide. A pilot only as deep as the insert plus the gap would leave 0.5 mm.
# Wall 1.6: a design rule (the same sheet's minimum wall), not a measurement.
M3_PILOT_D, M3_PILOT_DEPTH, M3_MIN_WALL = 4.5, 6.7, 1.6
INSERTS = {"M3": (M3_PILOT_D, M3_PILOT_DEPTH, M3_MIN_WALL)}
# Revision 15a (docs/plans/fasteners-m3.md, "the rule, stated properly"): the wall M3_MIN_WALL is for the plastic that holds the insert, round the pilot from its mouth over
# the insert's length plus this allowance (an insert pressed a little under flush, and the melt it pushes ahead of it). Check 7 measures it as a plain distance.
M3_INSERT_ZONE_ALLOW = 0.3
# Deeper than that zone the bore is only room for the screw's tip and for melt: the plastic round it and under it (the floor) must be at least this thick.
# Three 0.4 mm perimeters (the nozzle is 0.4 mm, docs/printer-and-materials.md); the designed floors under the ribs' lap pilots are 1.3 mm. A design rule, not a measurement.
M3_TIP_WALL = 1.2
M3_CLEAR_D = 3.4                            # clearance hole of an M3 screw
UNC6_CLEAR_D = 4.0                          # clearance hole of the 6-32 screws that come with the PSU, the radiators and a 3.5 inch drive
FAN_SIDE_HOLE_D = 4.5                       # the side fans' own corner holes (the fit gauge G6 and the bracket's tab are drawn round them), not a screw's clearance
M3_HEAD_D, M3_HEAD_H = 5.5, 3.0             # socket head cap screw (ISO 4762)
M3_WASHER_D, M3_WASHER_T = 7.0, 0.5         # flat washer
SCREW_ENGAGE_MIN = 3.5                      # a screw goes at least this deep into its insert
SCREW_BOTTOM_GAP = 0.5                      # and stops at least this far short of the bottom of the hole
# The owner's stock, M3 socket head cap screws by length in mm: count (docs/printer-and-materials.md, "Fasteners on hand": the counts are the kits' labels, not what is left in the boxes).
M3_SCREW_STOCK = {4: 55, 5: 55, 6: 105, 8: 105, 10: 105, 12: 105, 14: 30, 16: 80, 18: 50, 20: 80, 25: 50, 30: 50, 35: 20, 40: 20}
M3_WASHER_STOCK = 380                       # flat washers (80 + 300)
M3_INSERT_STOCK = 220                       # 20 on hand at most + 200 ordered (owner's word, 16 Nov 2026)
STOCK_SHARE = 0.8                           # a model may use at most this share of the stock of any length and of the inserts, a fifth stays spare
ABS_STOCK_G = 2 * 1000.0                    # g of black ABS on hand: two spools of 1 kg (docs/printer-and-materials.md, "Stock and order of printing", owner 16 Nov 2026); check_budgets.py holds the skeleton to 90 % of it
ORGANIC_PAD_H = 5.0                         # the organic layer's pad under each screw head, thick along the screw
# Hardware screws that stay: 6-32 for the PSU, the radiators and a 3.5 inch drive, M3 for the board and a 2.5 inch drive. Their head and length under the head.
UNC6_HEAD_D, UNC6_HEAD_H = 6.7, 2.5         # ASSUMPTION: a pan head, the figure DRIVE_FORMS uses for the 3.5 inch drive's screw
PSU_SCREW_LEN = 6.0                         # ASSUMPTION ("about 6 mm"): the PSU's 6-32 screw under its head; the bulkhead's 6 mm wall is counterbored to match
RAD360_SCREW_LEN = 6.0                      # ASSUMPTION, not measured: the 360's 6-32 screw under its head; the owner has not measured the radiator's stock screw
RAD_FAN_SCREW_LEN = 30.0                    # ASSUMPTION: a fan screw of the 420 under its head, the owner's "about 30 mm" (docs/printer-and-materials.md); through the antler it needs ANTLER_T more
# The tools cad_b6/assembly_access.py drives the screws with (docs/plans/assembly-access.md). Every one is an ASSUMPTION until the owner names the tools on hand.
TOOL_PLAY = 0.5                             # ASSUMPTION: the corridor of a screw's head, and of the bit that follows it, is the head's diameter plus this (it passes the counterbores)
DRIVER_SHAFT_LEN = 75.0                     # ASSUMPTION: a straight driver's shaft, from the top of the head
DRIVER_HANDLE_D, DRIVER_HANDLE_LEN = 30.0, 100.0    # ASSUMPTION: its handle, beyond the shaft
LKEY_SHORT, LKEY_LONG, LKEY_T = 20.0, 65.0, 4.0     # ASSUMPTION: a 2.5 mm hex key: the short arm in the screw, the long arm a bar LKEY_LONG x LKEY_T x LKEY_T across the axis at the short arm's end
LKEY_SWING_DEG = 60.0                       # ASSUMPTION: the free sector the long arm needs to turn the screw (a hex socket takes the key every 60 degrees)
STUBBY_LEN, STUBBY_D, STUBBY_BLADE = 45.0, 30.0, 15.0      # ASSUMPTION: a short cross-head driver, STUBBY_LEN in all: a blade as thin as the head's corridor for STUBBY_BLADE (it enters a
                                            # counterbore), then a handle STUBBY_D across
# Rear I/O aperture plus 50 mm for plugs and cable bend. Keep-out volume, not a component.
IO_ZONE_BS = (-50, 0, 148.49, 307.24, -3.81, 40.64)
# Revision 13: the card's video outputs. The card's bracket stands at v GPU_BS[0], looks to -X (the left flank), and carries the outputs on a part of its face that is
# NOT KNOWN (the real card has not been measured at the bracket), so the whole face is kept open: the card's whole thickness in u, n from GPU_OUT_N[0] to GPU_OUT_N[1],
# and GPU_OUT_DEPTH out from the bracket for a DisplayPort plug and its bend. ASSUMPTION: which part of the bracket carries the outputs; the 80 mm is the plan's figure for a DisplayPort
# plug with its bend (docs/plans/external-cables.md). Keep-out volume, not a component: no printed part and no cable may stand in it.
GPU_OUT_DEPTH = 80.0
GPU_OUT_N = (10.0, 100.0)
GPU_OUT_ZONE_BS = (GPU_BS[0] - GPU_OUT_DEPTH, GPU_BS[0], GPU_BS[2], GPU_BS[3], GPU_OUT_N[0], GPU_OUT_N[1])
# The port collars on the core face of the 420 (left-hand end) and on the inner face of the 360 (right-hand end),
# with a small margin. The hose keep-outs stop at these boxes; they are not hoses.
RAD420_PORTS_BS = (-111, -86, 288, 310, 30, 78)
RAD360_PORTS_BS = (298, 323, 220, 269, 100, 122)
KEEP_OUT = ("io_zone", "gpu_out_zone", "dimms", "atx24", "eps", "rad420_ports", "rad360_ports", "cpu_hoses", "gpu_hoses") + DRIVE_PLUGS
HOSES = ("cpu_hoses", "gpu_hoses")

# ---------------------------------------------------------------------------
# Cables (research of 15 Nov 2026, docs/plans/cables-and-organic.md, "## Cables"). The routes are in cables.py.
# ---------------------------------------------------------------------------
# Board headers, (v, u) on the board. STANDING: positions scaled off the manual's drawing, about +-5 mm; ATX_PWR1 and the
# two EPS headers agree with the keep-outs measured on the board scan (ATX24_BS, EPS_BS). A header's top is HEADER_TOP_N above the board face.
HEADERS = {
    "ATX_PWR1": (239.0, 220.0), "CPU_PWR1": (190.0, 299.0), "CPU_PWR2": (205.0, 299.0), "JFP1": (235.0, 5.0),
    "JUSB3": (239.0, 160.0), "JUSBC1": (239.0, 110.0), "JAUD1": (20.0, 5.0), "CPU_FAN1": (225.0, 299.0),
    "PUMP_SYS1": (239.0, 290.0), "SYS_FAN1": (239.0, 270.0), "SYS_FAN2": (45.0, 299.0), "SYS_FAN3": (20.0, 135.0),
    "JARGB_V2_1": (55.0, 5.0),
}
HEADER_TOP_N = 12.0                       # ASSUMPTION: a header stands 12 mm proud of the board (plan)

# The PSU's modular face (Y = PSU_W[2]), every socket, world (X, Y, Z). STANDING: READ OFF A PHOTO (refs/psu_tx1600_modular_face.jpg, a straight-on photo
# from the Vortez review, local only), NOT MEASURED: +-3 mm in X, +-5 mm in Z. The photo is taken label side up, so fan down; the PSU stands fan up in the
# case and the photo is turned half a turn. Seen from the front of the case, fan up: the CPU/PCIe field on the left (-X), the two 12V-2x6 in the middle,
# the motherboard pair and the peripheral sockets on the right (+X). Scale in the photo: 9.73 px/mm across the 150 mm face, 6.9 px/mm over its 86 mm height.
# "mb" is the centre of two sockets side by side (a 10-pin and an 18-pin, X -5 to 56, Z 28); the 24-pin cable ends in both. The six peripheral sockets
# (X about 10 to 55, Z 49 and 67) are not used and not listed.
PSU_SOCKET_FIELD = {
    "mb": (26.0, PSU_W[2], 28.0),
    **{f"cpu_c{c}r{r}": (x, PSU_W[2], z) for c, x in enumerate((-19.0, -37.0, -55.0), 1) for r, z in enumerate((29.0, 49.0, 67.0), 1)},   # nine 8-pin, an EPS cable fits any
    "gpu_z49": (1.5, PSU_W[2], 49.0), "gpu_z67": (1.5, PSU_W[2], 67.0),                                                                      # the two 12V-2x6
}
# The sockets in use: cable -> key in PSU_SOCKET_FIELD. Chosen in cad_b6/cables.py for the shortest routes that pass every check (reason in report_cables.txt).
PSU_SOCKET_USE = {"mb": "mb", "eps1": "cpu_c1r2", "eps2": "cpu_c1r1", "gpu": "gpu_z67"}
PSU_SOCKETS = {k: PSU_SOCKET_FIELD[v] for k, v in PSU_SOCKET_USE.items()}

# Cables: name -> (real length in mm or None, radius, minimum bend radius). STANDING: lengths of the PSU's own cables are Seasonic's spec
# sheet (ATX 24-pin 610, EPS 700, 12V-2x6 700); "None" = unknown (front I/O cables of the Fractal North XL, the ARCTIC PWM lead);
# 400 for the two side fans is the research's TYPICAL length ("400 or more"), not measured.
# Radii and minimum bends are ASSUMPTIONS (the cable's outer size was not found; the build is individually sleeved wires with combs).
# gpu12v: the socket on the card is known now (GPU_PWR_SOCKET below, read off MSI's render); its straight at the plug and the last section's bend are the owner's cable (GPU12V_STRAIGHT, GPU12V_PLUG_BEND).
CABLES = {
    "atx24": (610.0, 12.0, 30.0), "eps1": (700.0, 6.0, 20.0), "eps2": (700.0, 6.0, 20.0), "gpu12v": (700.0, 7.0, 35.0),
    "usb3": (None, 4.0, 15.0), "usbc": (None, 4.0, 15.0), "jfp1": (None, 2.0, 8.0), "jaud1": (None, 2.0, 8.0),
    "cpu_fan": (None, 2.0, 8.0), "fan_right": (400.0, 2.0, 8.0), "fan_left": (400.0, 2.0, 8.0),
}
# The owner's cable (his photo of 19 Nov 2026, docs/plans/front-and-outline.md, revision 19 part A: single sleeved wires in two rows, turned through 90 degrees right behind
# the plug): the straight at the 12V-2x6 plug and the least bend of the route's last section (centre line). 35 and 35 were the general advice for a 12V-2x6 lead (the plug
# seats evenly and does not heat); the rest of the route keeps CABLES["gpu12v"]'s bend 35.
GPU12V_STRAIGHT = 2.0                     # straight length at the 12V-2x6 plug, from the plug's back
GPU12V_PLUG_BEND = 12.0                   # least bend of the last section, from the socket to the far leg beside the card

# Second pass of the cables (docs/plans/cables-and-organic.md, "Second pass: spec for cad_b6/cables.py").
# The 12V-2x6 socket on the MSI RTX 5080 SUPRIM LIQUID, in board space. STANDING: read off MSI's render (refs/gpu_5080_suprim_liquid_power.png) with a
# projective fit, NOT MEASURED: +-12 mm along v, +-3 mm along u, +-8 mm in the recess. v is 132 mm from the bracket end of the lettering face,
# u is 7 mm below the backplate edge. The socket sits in a notch on the face that looks away from the board: the centre of its mouth is
# `recess` below that face (n = GPU_BS[5] - recess) and the plug enters along -n, so the cable leaves along +n.
GPU_PWR_SOCKET = dict(v=130.0, u=119.0, recess=13.0)
GPU_PWR_SOCKET_TOL = dict(v=12.0, u=3.0, recess=8.0)      # revision 18: the tolerances above as numbers (organic_frame.py opens the layer over the socket by them)
GPU12V_PLUG = 13.0                        # ASSUMPTION: how far the plug's back stands out of the socket's mouth; GPU12V_STRAIGHT counts from it
# Lying headers: the socket is on the board's edge and the plug enters along -v from outside it. STANDING: JUSBC1 is a lying socket at u 103..116,
# v 232..244 on the board scan (refs/board_scan_overlay.png, refs/usbc_under_card.png). The plug is centred thick / 2 above the board face.
HEADERS_LYING = ("JUSBC1",)
LYING_PLUG = dict(length=15.0, thick=8.0)  # ASSUMPTION (a USB-C plug body with its strain relief)
# ASSUMPTION: the card's lower edge beyond the slot is level with the slot's top, 11 mm above the board face (the model's card box reaches the
# board, n 0). Used by the USB-C route only, to pass under the card's body. The owner confirmed on 15 Nov 2026 that the front USB-C port works
# in the present PC with this board and this card, so a lying plug does fit under the card; the 11 mm itself is still not measured.
GPU_UNDERSIDE_N = 11.0
# OWNER DECISION, 15 Nov 2026: the 12V-2x6 cable may stand in front of the front plane (Y = ENVELOPE_Y0). The card's face looks forward and up
# and a straight plug with its 35 mm straight cannot arch lower. Accepted as measured, 10.4 mm; the limit leaves 0.6 mm for rebuilds. Since revision 19 (straight 2, bend 12)
# the route stands behind the front plane and no longer needs it; the permission stays.
GPU12V_FRONT_TOL = 11.0
# ASSUMPTION: where a bundle of sleeved wires passes the 20 mm gap at the board's edge it lies two wires thick, flat. Modelled as that many
# round strands side by side along u: strand radius, centre pitch, minimum bend. Strands: ATX 24-pin 6, 12V-2x6 4.
CABLE_SLAB = {"atx24": 6, "gpu12v": 4}
SLAB_STRAND_R = 4.0
SLAB_PITCH = 8.0
SLAB_BEND = 15.0


# ---------------------------------------------------------------------------
# Fixings of the organic outer layer: each pad is one M3 screw into a heat-set insert in an ABS part (docs/plans/cables-and-organic.md, "Skeleton pass 1";
# docs/plans/rear-panel.md, revision 17). name -> (part name, centre of the pad = the mouth of the insert pilot on the part's face, world (X, Y, Z),
# the face's outward normal as a unit vector, the piece of the layer the pad holds). The pilot is cut by frame_v0.py along minus the normal into the part;
# organic_frame.py puts its pads here and checks that each screw axis lies on a pilot. The twelve rows of the piece `main` are organic_frame.py's pads of the first
# build, six a side on the outer faces (normal along X). Revision 18 (docs/plans/front-and-outline.md, part C.5): the sill's two pads (sill_end_R/L) went with the sill; front_post_R/L
# hold the front posts on rib_A's foot between beam_front's two screws (Y 10 and 30, Z 0); three pads moved off a screw's washer (organic_frame.pad_fits keeps a pad's rim
# PAD_WASHER_GAP from it): neck_top_L to the mirror image of neck_top_R (it stood 1.23 mm on the washer of a visor arm's screw; before revision 14a the left neck's CPU hose guide
# had a pilot at that place), rear_foot_R/L 2 mm forward and 1 mm down (they stood 0.10 mm on the washer of a PSU bulkhead's screw).
ORGANIC_PADS = {
    "front_foot_R": ("rib_A_right", (158.0, 60.0, 12.0), (1.0, 0.0, 0.0), "main"),
    "front_post_R": ("rib_A_right", (158.0, 20.0, -8.0), (1.0, 0.0, 0.0), "main"),
    "base_mid_R": ("rib_B_right", (158.0, 250.0, -6.0), (1.0, 0.0, 0.0), "main"),
    "rear_foot_R": ("rib_B_right", (158.0, 370.0, -7.0), (1.0, 0.0, 0.0), "main"),
    "rear_post_R": ("rib_B_right", (158.0, 374.0, 50.0), (1.0, 0.0, 0.0), "main"),
    "neck_top_R": ("neck_right", (192.0, 216.0, 289.0), (1.0, 0.0, 0.0), "main"),
    "front_foot_L": ("rib_A_left", (-158.0, 60.0, 12.0), (-1.0, 0.0, 0.0), "main"),
    "front_post_L": ("rib_A_left", (-158.0, 20.0, -8.0), (-1.0, 0.0, 0.0), "main"),
    "base_mid_L": ("rib_B_left", (-158.0, 250.0, -6.0), (-1.0, 0.0, 0.0), "main"),
    "rear_foot_L": ("rib_B_left", (-158.0, 370.0, -7.0), (-1.0, 0.0, 0.0), "main"),
    "rear_post_L": ("rib_B_left", (-158.0, 374.0, 50.0), (-1.0, 0.0, 0.0), "main"),
    "neck_top_L": ("neck_left", (-192.0, 216.0, 289.0), (-1.0, 0.0, 0.0), "main"),
    # Revision 17 (docs/plans/rear-panel.md, second step): the rear panel's four pads, held at four corners. Two on psu_bulkhead's end blocks, rear face (Y 381,
    # frame_v0.BULK_Y1), X 132 the middle of the block ((frame_v0.BULK_BLOCK_X + frame_v0.X_IN) / 2), Z 64; two on rib_B's posts, rear face (Y 348, frame_v0.POST_REAR_Y),
    # X 150 the middle of the rib's thickness ((frame_v0.X_IN + frame_v0.X_OUT) / 2), Z 234: the plan's Z 236 put the pad's disc 0.45 mm from the antler (organic_frame.pad_clear
    # asks 1 mm), so the pads moved 2 mm down the post's rear face, the least whole millimetre that passes (1.19 mm; Z 235 gives 0.79). The check that a pad sits on its
    # part's face on a pilot of that part holds them to the part.
    "panel_hip_R": ("psu_bulkhead", (132.0, 381.0, 64.0), (0.0, 1.0, 0.0), "rear_panel"),
    "panel_hip_L": ("psu_bulkhead", (-132.0, 381.0, 64.0), (0.0, 1.0, 0.0), "rear_panel"),
    "panel_top_R": ("rib_B_right", (150.0, 348.0, 234.0), (0.0, 1.0, 0.0), "rear_panel"),
    "panel_top_L": ("rib_B_left", (-150.0, 348.0, 234.0), (0.0, 1.0, 0.0), "rear_panel"),
}
# Revision 20, stage A (docs/plans/layer-split.md): the joints between the segments of the organic layer's piece `main`. Each is a half-lap on a bone closed by one M3 with a washer
# into an insert; it clamps ORGANIC_PAD_H under the washer, as a pad does, so its screw is the pads' (frame_v0.screw_fit). No hole of a joint is in a skeleton part. Where each
# stands follows the bones, so it is organic_frame.JOINTS; this is the list of names, which the bill of fasteners counts (check 15).
ORGANIC_JOINTS = ("lip_L", "card_L", "low_L", "post_L", "rail_L", "sweep_L", "lip_R", "card_R", "low_R", "post_R", "rail_R", "sweep_R", "tie3_L")


def cpu_block_solid() -> Solid:
    """Round body plus the lug that carries the two collars, fused. Board space, n out of the board."""
    sv, su = CPU_SOCKET_VU
    body = bs_cyl(CPU_BODY_R, sv, su, 0, CPU_BODY_TOP_N)
    lug = bs_box(sv - CPU_LUG_HALF_V, sv + CPU_LUG_HALF_V, CPU_LUG_U[0], CPU_LUG_U[1], 0, CPU_COLLAR_TOP_N)
    return body.fuse(lug).clean()


def hose_solid(name: str, start: Solid) -> Solid:
    """Keep-out of one pair: both hoses of hoses.routes() as swept chains, fused, with the component they
    leave (`start`, the CPU block or the card) cut away, so the chain begins on its surface."""
    import hoses                       # hoses.py imports this module for its constants
    r = CPU_HOSE_KEEP_R if name == "cpu_hoses" else GPU_HOSE_KEEP_R
    a, b = hoses.keepout_chains()[name]
    return hose_chain(a, r).fuse(hose_chain(b, r)).cut(start).clean()


# ---------------------------------------------------------------------------
def build_hardware() -> dict[str, Solid]:
    hw: dict[str, Solid] = {}
    hw["board"] = bs_box(*BOARD_BS)
    hw["gpu"] = bs_box(*GPU_BS)
    hw["cpu_block"] = cpu_block_solid()
    hw["rad360"] = bs_box(*RAD360_BS)
    # revision 11: the core and the fans, two solids under one name; the 3 mm between them (RAD420_PLATE_U) are the antlers' plate
    hw["rad420"] = Compound.makeCompound([bs_box(*RAD420_BS[:2], *RAD420_CORE_U, *RAD420_CORE_N),
                                          bs_box(*RAD420_FAN_V, *RAD420_FAN_U, *RAD420_FAN_N)])
    hw["psu"] = wbox(*PSU_W)
    for name in FAN_SIDE_NAMES:
        hw[name] = bs_box(*fan_side_bs(name))
    hw["front_io"] = wbox(*FRONT_IO_W)
    hw["io_zone"] = bs_box(*IO_ZONE_BS)
    hw["gpu_out_zone"] = bs_box(*GPU_OUT_ZONE_BS)
    hw["dimms"] = bs_box(*DIMMS_BS)
    hw["atx24"] = bs_box(*ATX24_BS)
    hw["eps"] = bs_box(*EPS_BS)
    hw["rad420_ports"] = bs_box(*RAD420_PORTS_BS)
    hw["rad360_ports"] = bs_box(*RAD360_PORTS_BS)
    hw["cpu_hoses"] = hose_solid("cpu_hoses", hw["cpu_block"])
    hw["gpu_hoses"] = hose_solid("gpu_hoses", hw["gpu"])
    lay = drive_layout()
    for name, plug_name, side in zip(DRIVES, DRIVE_PLUGS, DRIVE_SIDES.values()):
        hw[name] = Compound.makeCompound([_drive_box(side, f["body"]) for f in lay["faces"].values()])
        hw[plug_name] = Compound.makeCompound([_drive_box(side, f["plug"]) for f in lay["faces"].values()])
    return hw


HW_COLORS = {
    "board": "#4f7fbf", "gpu": "#5aa13c", "cpu_block": "#b84040",
    "rad420": "#e08a2e", "rad360": "#a6cc5c", "psu": "#a99bd0",
    "fan_side_right": "#6fb3b8", "fan_side_left": "#6fb3b8", "io_zone": "#c0507a", "gpu_out_zone": "#d98aa8",
    "dimms": "#d6c14a", "atx24": "#3fa7a0", "eps": "#8a5fc9",
    "rad420_ports": "#c25a00", "rad360_ports": "#7a8f00", "cpu_hoses": "#1a1a1c", "gpu_hoses": "#6b3d1f",
    "front_io": "#d4a017",
}
HW_COLORS.update({k: "#6c7a89" for k in DRIVES})
HW_COLORS.update({k: "#c9a0dc" for k in DRIVE_PLUGS})
