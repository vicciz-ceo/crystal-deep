"""RAY_SETUP (M19): ray direction, DELTA, STEP, SIDE and the start cell for column COL (DESIGN.md section 9).

CAMX is made by MATH and dumped first (preflight). The test sets POS, DIR and PLANE itself (DIR and PLANE are the
CAMERA formulas evaluated here, so RAY_SETUP never waits for CAMERA) and dumps POS_X .. MAP_Y after every call:
the outputs RAY_DIR_X .. MAP_Y are compared with the model, and the inputs (POS, ANGLE, DIR, PLANE, COL) must come
back unchanged. The output block is overwritten with garbage first where a stale value could hide a missing write.

Images:
  thresh   the 16 / 15 threshold of the axis-parallel sentinel (0x7FFFFFFF) on both axes and both signs, big and
           small RAY_DIR values
  borders  POS at cell borders, the first and last cell, the first and last columns
  axis0    angles 0 and 256 (axis-parallel rays) at COL 0, 160, 319 with POS fractions 0x0000, 0xFFFF, mixed, 0x8000
  axis1    the same for angles 512 and 768
  poses_a, poses_b   16 oblique poses (all four quadrants, irregular POS) at 9 columns each, including 0, 1, 159-161,
           318, 319
  col0 ... col3      all 320 columns: column c uses pose c mod 4 (four quadrants), 80 columns per image
"""
import layout
from model import modules
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
CAMX = layout.TABLES["CAMX"]
CAMX_SIZE = layout.TABLES["CAMX_SIZE"]
SINT = modules.sin_table()
GARBAGE_BYTE = 0xA5
OUT_FIRST, OUT_LAST = "RAY_DIR_X", "MAP_Y"


def dir_plane(angle):
    """DIR and PLANE exactly as CAMERA computes them (DESIGN.md section 9)."""
    a = angle & 1023
    dx, dy = SINT[(a + 256) & 1023], SINT[a]
    return dx, dy, ((-dy) * 21627) >> 15, (dx * 21627) >> 15


class Ray:
    """Sets only the inputs that changed since the last case (RAY_SETUP does not write them)."""

    def __init__(self, t):
        self.t = t
        self.cur = {}

    def put(self, name, value):
        value &= 0xFFFFFFFF
        if self.cur.get(name) != value:
            self.t.set_global(name, value)
            self.cur[name] = value

    def pose(self, pos_x, pos_y, dir_x, dir_y, plane_x, plane_y):
        for n, v in (("POS_X", pos_x), ("POS_Y", pos_y), ("DIR_X", dir_x), ("DIR_Y", dir_y),
                     ("PLANE_X", plane_x), ("PLANE_Y", plane_y)):
            self.put(n, v)

    def angle_pose(self, pos_x, pos_y, angle):
        dx, dy, px, py = dir_plane(angle)
        self.pose(pos_x, pos_y, dx, dy, px, py)

    def case(self, col, note, garbage=True):
        self.put("COL", col)
        if garbage:
            self.t.fill(G[OUT_FIRST], GARBAGE_BYTE, G[OUT_LAST] + 4 - G[OUT_FIRST])
        self.t.call("M19", note=note)
        self.t.dump_globals("POS_X", OUT_LAST, label="RAY_SETUP: " + note)


def _begin(t):
    t.case("MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)")
    t.call("M06", note="MATH")
    t.dump(CAMX, CAMX_SIZE, label="preflight:M06")
    t.case("RAY_SETUP cases")


def fx(i, frac):
    return (i << 16) | frac


def thresh_image():
    t = TestImage("thresh", "RAY_SETUP at the thresholds: |RAY_DIR| 15 and 16 (sentinel 0x7FFFFFFF), both signs, both "
                  "axes, and DELTA for round, awkward, large and small directions", parts=("M06",))
    _begin(t)
    r = Ray(t)
    t.case("|RAY_DIR_X| just below and just at 16 (COL 160, so RAY_DIR = DIR): sentinel below, real DELTA at 16")
    for v in (0, 1, 15, 16, 17, 31, -1, -15, -16, -17):
        r.pose(fx(5, 0x4000), fx(7, 0xC000), v, 0x10000, 0, 0)
        r.case(160, "RAY_DIR_X = %d, RAY_DIR_Y = 1.0" % v)
    t.case("the same on the Y axis")
    for v in (0, 15, 16, 17, -15, -16):
        r.pose(fx(5, 0x4000), fx(7, 0xC000), 0x10000, v, 0, 0)
        r.case(160, "RAY_DIR_X = 1.0, RAY_DIR_Y = %d" % v)
    t.case("the sentinel with POS fractions 0 and 0xFFFF (SIDE would be tiny without the override)")
    for fxp, fyp in ((0, 0), (0xFFFF, 0xFFFF), (0, 0xFFFF), (0xFFFF, 0)):
        r.pose(fx(9, fxp), fx(11, fyp), 8, -0x10000, 0, 0)
        r.case(160, "RAY_DIR_X = 8 (sentinel), POS fractions 0x%04X / 0x%04X" % (fxp, fyp))
        r.pose(fx(9, fxp), fx(11, fyp), -0x10000, -8, 0, 0)
        r.case(160, "RAY_DIR_Y = -8 (sentinel), POS fractions 0x%04X / 0x%04X" % (fxp, fyp))
    t.case("DELTA = floor(2^32 / |RAY_DIR|) for round and awkward values, both signs")
    for v in (0x10000, -0x10000, 0x20000, -0x20000, 0x8000, 0x18000, -0x1B000, 0xFFFF, 0x10001, 0x3333, -0x3333,
              0x1B58, 0x100, 0x7FF, 3 << 16, 0x7FFFFFFF - 5, -0x7FFFFF00):
        r.pose(fx(3, 0x1234), fx(4, 0xEDCB), v, -v if abs(v) < 0x40000000 else 0x10000, 0, 0)
        r.case(160, "RAY_DIR_X = 0x%08X, RAY_DIR_Y = 0x%08X" % (v & 0xFFFFFFFF, (-v if abs(v) < 0x40000000 else 0x10000) & 0xFFFFFFFF))
    return t


def borders_image():
    t = TestImage("borders", "RAY_SETUP with POS at exact cell borders, in the first and last cells and beyond, and "
                  "COL 0, 1, 159-161, 318, 319", parts=("M06",))
    _begin(t)
    r = Ray(t)
    t.case("POS at the first and the last cell, at exact cell borders and one step either side (MAP = POS >> 16)")
    for px, py in ((fx(1, 0), fx(1, 0)), (fx(1, 0xFFFF), fx(1, 0xFFFF)), (fx(23, 0), fx(23, 0)),
                   (fx(23, 0xFFFF), fx(23, 0xFFFF)), (fx(12, 0), fx(12, 0xFFFF)), (fx(12, 0xFFFF), fx(12, 0)),
                   (fx(2, 1), fx(22, 0xFFFE)), (fx(0, 0x8000), fx(0, 0x8000)), (fx(24, 0), fx(24, 0x8000))):
        r.angle_pose(px, py, 133)
        r.case(37, "POS = (0x%08X, 0x%08X), angle 133, COL 37" % (px, py))
        r.angle_pose(px, py, 900)
        r.case(282, "POS = (0x%08X, 0x%08X), angle 900, COL 282" % (px, py))
    t.case("COL 0, 1, 159, 160, 161, 318, 319 with a PLANE of both signs and a unit-length DIR")
    r.angle_pose(fx(6, 0x8000), fx(6, 0x8000), 0)
    for col in (0, 1, 159, 160, 161, 318, 319):
        r.case(col, "facing east, COL %d" % col)
    return t


def axis_image(k, angles):
    t = TestImage("axis%d" % k, "RAY_SETUP for the axis-parallel angles %s at COL 0, 160, 319, with the player at cell "
                  "borders (fractions 0x0000, 0xFFFF), mixed and at the cell centre" % " and ".join(map(str, angles)),
                  parts=("M06",))
    _begin(t)
    r = Ray(t)
    combos = ((0, 0, 3, 8), (0xFFFF, 0xFFFF, 14, 20), (0, 0xFFFF, 1, 23), (0xFFFF, 0, 23, 1), (0x8000, 0x8000, 10, 9))
    for angle in angles:
        t.case("angle %d: DIR = (%s)" % (angle, ", ".join("0x%08X" % (v & 0xFFFFFFFF) for v in dir_plane(angle)[:2])))
        for col in (160, 0, 319):
            for fxp, fyp, ix, iy in combos:
                r.angle_pose(fx(ix, fxp), fx(iy, fyp), angle)
                r.case(col, "angle %d, COL %d, POS = (%d + 0x%04X, %d + 0x%04X)" % (angle, col, ix, fxp, iy, fyp))
    return t


def poses_image(k, poses):
    t = TestImage("poses_%s" % k, "RAY_SETUP at 8 oblique poses (angle and position with irregular fractions) in "
                  "all four quadrants, at 9 columns each", parts=("M06",))
    _begin(t)
    r = Ray(t)
    for angle, px, py in poses:
        t.case("angle %d at (0x%08X, 0x%08X)" % (angle, px, py))
        r.angle_pose(px, py, angle)
        for col in (0, 1, 63, 128, 159, 160, 161, 245, 318, 319):
            if col in (63, 245) and angle % 2:
                continue
            r.case(col, "angle %d, COL %d" % (angle, col), garbage=False)
    return t


def _poses(seed):
    out = []
    for i in range(8):
        n = i * 2 + seed
        angle = (n * 71 + 13 + seed * 5) % 1024
        px = fx(1 + (n * 5) % 23, (n * 0x2B3D + 0x0111) & 0xFFFF)
        py = fx(1 + (n * 7 + 3) % 23, (n * 0x5A71 + 0x7001) & 0xFFFF)
        out.append((angle, px, py))
    return out


def col_image(r_, angle, px, py):
    t = TestImage("col%d" % r_, "RAY_SETUP for the columns c = %d mod 4 (80 columns, 0-319 all covered by col0-col3), "
                  "angle %d, POS = (0x%08X, 0x%08X)" % (r_, angle, px, py), parts=("M06",))
    _begin(t)
    r = Ray(t)
    r.angle_pose(px, py, angle)
    t.case("columns %d, %d, ... %d" % (r_, r_ + 4, r_ + 316))
    for col in range(r_, 320, 4):
        r.case(col, "COL %d" % col, garbage=False)
    return t


def images():
    out = [thresh_image(), borders_image(), axis_image(0, (0, 256)), axis_image(1, (512, 768)),
           poses_image("a", _poses(0)), poses_image("b", _poses(1))]
    for r_, (angle, px, py) in enumerate(((53, fx(5, 0x9E37), fx(21, 0x1B8F)), (311, fx(17, 0x4C21), fx(8, 0xD3A0)),
                                          (589, fx(12, 0x7777), fx(13, 0x0A55)), (861, fx(2, 0xF00D), fx(3, 0x5EED)))):
        out.append(col_image(r_, angle, px, py))
    return out
