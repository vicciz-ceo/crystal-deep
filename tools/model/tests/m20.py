"""RAY_DDA (M20): the grid walk, HIT_CELL, PERP_DIST, LINE_H and TEX_X for one ray (DESIGN.md section 9).

RAY_DDA never runs after RAY_SETUP here: every case SETs all its inputs itself. A case is one 40-byte record in
the fixture area (RAY_DIR_X, RAY_DIR_Y, DELTA_X, DELTA_Y, SIDE_X, SIDE_Y, STEP_X, STEP_Y, MAP_X, MAP_Y: one COPY
to 0x1044) plus POS_X / POS_Y. The records of the real rays are what the model's RAY_SETUP gives for the pose
and column named in the case's note; synthetic records are written out in the note. The map is a fixture
(576 bytes) COPYed to MAP at the start of the image. After each call POS_X .. TEX_X (96 bytes) is dumped:
the outputs SIDE_X, SIDE_Y, MAP_X, MAP_Y, HIT_SIDE, HIT_CELL, PERP_DIST, LINE_H, TEX_X are compared with the model
and the inputs (POS, ANGLE, DIR, PLANE, COL, RAY_DIR, DELTA, STEP) must be unchanged. HIT_SIDE .. TEX_X start as
garbage in every case.

Images:
  rooms   a closed map: a one-cell closet with four different walls (axis rays, the four diagonal ties where SIDE_X =
          SIDE_Y, POS fractions 0x0000 and 0xFFFF, the 0x400 PERP_DIST clamp) and rays across the rooms that end at
          every cell value 1-6 on both faces
  open    a map with an open border: rays leave the map to the west, north, east and south and through the corners
          (MAP_X or MAP_Y = -1 or 24, so HIT_CELL = 1), plus rays that hit inner walls
  synth   hand-written records: PERP_DIST 0x3FF/0x400/0x401, LINE_H clamped at 1, SIDE values above 0x80000000
          (unsigned compares), SIDE_X = SIDE_Y ties, the 64-step limit (SIDE counts exactly 64 steps)

Signed or unsigned PERP_DIST in the product PERP_DIST * RAY_DIR (PERP_DIST >= 2^31, which no real 24 x 24 map reaches) cannot be
observed: the two products differ by RAY_DIR * 2^32, so W differs only above bit 15 after the shift, and TEX_X uses bits 10-15
of W (the model uses the signed value, as the spec says). No case is needed or possible.
  face_a, face_b   TEX_X across a flat wall for all four faces (east, west, south, north), 18 columns each
  rand0, rand1, rand2   random rays through three small mazes made by tools/model (all cell values, both faces)
"""
import random
import struct

import layout
from model import modules
from model.level import test_level
from model.machine import boot_machine
from model.testrun import TestError, TestImage

G = layout.GLOBAL_ADDR
MAP = layout.TABLES["MAP"]
FIELDS = ("RAY_DIR_X", "RAY_DIR_Y", "DELTA_X", "DELTA_Y", "SIDE_X", "SIDE_Y", "STEP_X", "STEP_Y", "MAP_X", "MAP_Y")
REC = G["RAY_DIR_X"]
OUT_FIRST, OUT_LAST = "HIT_SIDE", "TEX_X"
OUT_BYTES = G[OUT_LAST] + 4 - G[OUT_FIRST]
GARBAGE_BYTE = 0xA5
MAX_RECORDS = 43

_BASE = []


def _machine():
    if not _BASE:
        m = boot_machine()
        modules.call(m, "M06")
        _BASE.append(m)
    return _BASE[0].copy()


def fx(i, frac=0):
    return (i << 16) | frac


def ray(mapb, pos_x, pos_y, angle, col):
    """The inputs RAY_SETUP (the model's) gives for this pose and column: dict of the ten record fields plus POS."""
    m = _machine()
    m.write(MAP, mapb)
    m.setg("POS_X", pos_x)
    m.setg("POS_Y", pos_y)
    m.setg("ANGLE", angle)
    modules.call(m, "M23")
    m.setg("COL", col)
    modules.call(m, "M19")
    st = {f: m.g(f) for f in FIELDS}
    st["POS_X"], st["POS_Y"] = pos_x, pos_y
    st["why"] = "pose (0x%08X, 0x%08X) angle %d COL %d" % (pos_x, pos_y, angle, col)
    return st


def synth(base, why, **changes):
    st = dict(base)
    st.update({k: v & 0xFFFFFFFF for k, v in changes.items()})
    st["why"] = why
    return st


def record(st):
    return struct.pack("<10I", *(st[f] & 0xFFFFFFFF for f in FIELDS))


def grid():
    return [[0] * 24 for _ in range(24)]


def to_bytes(g):
    return bytes(v for row in g for v in row)


def ring(g, top=1, bottom=2, left=3, right=4):
    for i in range(24):
        g[0][i], g[23][i], g[i][0], g[i][23] = top, bottom, left, right


def map_rooms():
    g = grid()
    ring(g)
    for y in range(5, 10):
        g[y][12] = 3                       # a wooden wall, x = 12, y = 5-9
    for x in range(15, 18):
        g[14][x] = 4                       # moss
    g[3][6], g[17][9], g[20][19] = 5, 5, 5      # crystals
    g[10][18], g[6][2] = 6, 6              # gates
    g[8][3], g[3][8], g[18][14], g[12][20] = 1, 2, 3, 2
    for x in range(3, 8):
        g[21][x] = 1
    # the closet: (5, 16) open, four different neighbours
    g[15][5], g[17][5], g[16][6], g[16][4] = 3, 5, 2, 4
    return to_bytes(g)


def map_open():
    g = grid()                              # no ring: the border cells are open
    g[2][7], g[7][2] = 2, 3                 # asymmetric, to show a swapped x / y index
    g[12][12], g[12][13] = 1, 5
    g[18][4], g[4][18] = 6, 4
    for y in range(8, 14):
        g[y][20] = 3
    for x in range(8, 11):
        g[20][x] = 2
    g[0][10], g[10][0], g[23][14], g[14][23] = 1, 2, 3, 4      # four border walls
    return to_bytes(g)


def map_ring():
    g = grid()
    ring(g, 1, 2, 3, 4)                     # north 1, south 2, west 3, east 4
    return to_bytes(g)


class Emit:
    """Writes one image: map and record table into the fixture area, one case = COPY, FILL, CALL, DUMP."""

    def __init__(self, t, mapb, cases):
        if len(cases) > MAX_RECORDS:
            raise TestError("image %s: %d records do not fit the fixture area (at most %d)" % (t.name, len(cases), MAX_RECORDS))
        self.t = t
        self.map_at = t.put(mapb)
        self.table = t.put(b"".join(record(c) for c in cases))
        self.cases = cases
        self.cur = {}

    def run(self):
        t = self.t
        t.case("the map is copied to MAP")
        t.copy(MAP, self.map_at, 576)
        for i, st in enumerate(self.cases):
            t.case(st["why"])
            for n in ("POS_X", "POS_Y"):
                if self.cur.get(n) != st[n]:
                    t.set_global(n, st[n])
                    self.cur[n] = st[n]
            t.copy(REC, self.table + 40 * i, 40)
            t.fill(G[OUT_FIRST], GARBAGE_BYTE, OUT_BYTES)
            t.call("M20", note=st["why"])
            t.dump_globals("POS_X", OUT_LAST, label="RAY_DDA: " + st["why"])
        t.case("RAY_DDA must not change the map or any other global")
        t.dump(MAP, 576, label="the map is unchanged")
        t.dump_globals("FRAME", "PLANE_Y", label="globals before POS_X are unchanged")
        t.dump_globals("DRAW_X", "BOOT_DRIVE", label="globals after TEX_X are unchanged")
        return t


def rooms_image():
    mapb = map_rooms()
    cases = []
    cx, cy = fx(5, 0x8000), fx(16, 0x8000)
    for a, nm in ((0, "east"), (256, "south"), (512, "west"), (768, "north")):
        cases.append(ray(mapb, cx, cy, a, 160))
        cases[-1]["why"] += " (closet, %s wall at 0.5)" % nm
    for a, nm in ((128, "SE"), (384, "SW"), (640, "NW"), (896, "NE")):
        cases.append(ray(mapb, cx, cy, a, 160))
        cases[-1]["why"] += " (closet, diagonal %s: SIDE_X = SIDE_Y, the tie goes to Y)" % nm
    for px, py, a in ((fx(5, 0xFFFF), fx(16, 0x8000), 0), (fx(5, 0x0000), fx(16, 0x8000), 512),
                      (fx(5, 0x8000), fx(16, 0xFFFF), 256), (fx(5, 0x8000), fx(16, 0), 768),
                      (fx(5, 0xFFFF), fx(16, 0xFFFF), 128), (fx(5, 0), fx(16, 0), 640)):
        cases.append(ray(mapb, px, py, a, 160))
        cases[-1]["why"] += " (closet, against a wall: PERP_DIST clamp)"
    cases.append(ray(mapb, cx, cy, 0, 0))
    cases.append(ray(mapb, cx, cy, 0, 319))
    cases.append(ray(mapb, cx, cy, 300, 17))
    # rays through the rooms: axis-parallel with the player on a grid line (the SIDE clamp example)
    for px, py, a, col in ((fx(2, 0), fx(12, 0), 0, 160), (fx(20, 0xFFFF), fx(8, 0xFFFF), 512, 160),
                           (fx(9, 0), fx(2, 0), 256, 160), (fx(14, 0xFFFF), fx(21, 0xFFFF), 768, 160)):
        cases.append(ray(mapb, px, py, a, col))
        cases[-1]["why"] += " (axis-parallel, on a grid line: the 0x7FFFFFFF clamp)"
    rng = random.Random(2001)
    open_cells = [(x, y) for y in range(1, 23) for x in range(1, 23) if mapb[y * 24 + x] == 0 and not
                  (4 <= x <= 6 and 15 <= y <= 17)]
    while len(cases) < MAX_RECORDS:
        x, y = rng.choice(open_cells)
        px, py = fx(x, rng.randrange(0x10000)), fx(y, rng.randrange(0x10000))
        cases.append(ray(mapb, px, py, rng.randrange(1024), rng.randrange(320)))
    t = TestImage("rooms", "RAY_DDA in a closed map: a closet with four different walls (axis rays, diagonal ties, "
                  "clamps) and 29 random rays across the rooms", parts=())
    return Emit(t, mapb, cases).run()


def open_image():
    mapb = map_open()
    cases = []
    # leave the map in each direction from near the border
    for px, py, a, nm in ((fx(1, 0x8000), fx(8, 0x8000), 512, "west"), (fx(8, 0x8000), fx(1, 0x8000), 768, "north"),
                          (fx(22, 0x8000), fx(8, 0x8000), 0, "east"), (fx(8, 0x8000), fx(22, 0x8000), 256, "south"),
                          (fx(1, 0), fx(1, 0), 640, "north-west corner"), (fx(22, 0xFFFF), fx(1, 0), 896, "north-east"),
                          (fx(22, 0xFFFF), fx(22, 0xFFFF), 128, "south-east corner"), (fx(1, 0), fx(22, 0xFFFF), 384, "south-west")):
        for col in (160, 0, 319):
            if col != 160 and nm not in ("north", "east"):
                continue
            cases.append(synth(ray(mapb, px, py, a, col), ""))
            cases[-1]["why"] = "leaves the map to the %s: pose (0x%08X, 0x%08X) angle %d COL %d" % (nm, px, py, a, col)
    # in the interior the player is at the very border of the map: x = 0.xx and y = 23.xx
    for px, py, a, col in ((fx(0, 0x8000), fx(5, 0x8000), 512, 160), (fx(5, 0x8000), fx(0, 0x8000), 768, 160),
                           (fx(23, 0x8000), fx(5, 0x8000), 0, 160), (fx(5, 0x8000), fx(23, 0x8000), 256, 160),
                           (fx(0, 0), fx(0, 0), 600, 40), (fx(23, 0xFFFF), fx(23, 0xFFFF), 100, 280)):
        cases.append(ray(mapb, px, py, a, col))
        cases[-1]["why"] += " (player in a border cell)"
    rng = random.Random(77)
    while len(cases) < MAX_RECORDS:
        px, py = fx(rng.randrange(1, 23), rng.randrange(0x10000)), fx(rng.randrange(1, 23), rng.randrange(0x10000))
        a = rng.randrange(1024)
        col = rng.choice((0, 319, 160, rng.randrange(320), rng.randrange(320)))
        cases.append(ray(mapb, px, py, a, col))
    t = TestImage("open", "RAY_DDA in a map with an open border: rays that leave the map (MAP_X or MAP_Y = -1 or 24, "
                  "HIT_CELL = 1) in every direction and through the corners, and rays that hit inner walls", parts=())
    return Emit(t, mapb, cases).run()


def synth_image():
    mapb = map_rooms()
    east = ray(mapb, fx(2, 0x8000), fx(12, 0x8000), 0, 160)       # open row 12, wall at the east end
    south = ray(mapb, fx(2, 0x8000), fx(12, 0x8000), 256, 160)
    closet = ray(mapb, fx(5, 0x8000), fx(16, 0x8000), 0, 160)      # east wall (6, 16) is 2 away: SIDE_X = 0x8000
    cases = []
    for v in (0, 1, 0x3FF, 0x400, 0x401, 0x7FFF, 0x10000):
        cases.append(synth(closet, "closet, east wall adjacent, the first SIDE_X = 0x%X: PERP_DIST = max(0x%X, 0x400)" % (v, v),
                           SIDE_X=v))
    for v in (0xC7FFFF, 0xC80000, 0xC80001, 0xD00000, 0x7FFFFF00, 0x90000000, 0xFFFFFFF0):
        cases.append(synth(closet, "closet, east wall adjacent, the first SIDE_X = 0x%X: PERP_DIST, then LINE_H = max(1, 0xC80000 / PERP_DIST)" % v,
                           SIDE_X=v))
    cases.append(synth(closet, "SIDE_X = 0xC0000000 above SIDE_Y = 0x1000 (unsigned compare): the walk goes in Y first",
                       SIDE_X=0xC0000000, SIDE_Y=0x1000, DELTA_Y=0x10000))
    cases.append(synth(closet, "SIDE_X = 0x80000000 and SIDE_Y = 0x7FFFFFFF (unsigned: Y is smaller)",
                       SIDE_X=0x80000000, SIDE_Y=0x7FFFFFFF, DELTA_Y=0x10000))
    cases.append(synth(closet, "SIDE_X = SIDE_Y = 0x8000: equal SIDE goes to Y (HIT_SIDE = 1)",
                       SIDE_X=0x8000, SIDE_Y=0x8000, DELTA_X=0x10000, DELTA_Y=0x10000))
    cases.append(synth(closet, "SIDE_X = 0x7FFF, SIDE_Y = 0x8000: X is smaller by one",
                       SIDE_X=0x7FFF, SIDE_Y=0x8000, DELTA_X=0x10000, DELTA_Y=0x10000))
    cases.append(synth(closet, "SIDE_X = 0x8000, SIDE_Y = 0x7FFF: Y is smaller by one",
                       SIDE_X=0x8000, SIDE_Y=0x7FFF, DELTA_X=0x10000, DELTA_Y=0x10000))
    # 64 steps without a hit: STEP 0 keeps the walk on one cell, so SIDE counts the steps exactly
    open_cell = dict(east, MAP_X=8, MAP_Y=12)
    cases.append(synth(open_cell, "64-step limit, X only: STEP_X = 0, SIDE_X = 0, DELTA_X = 0x100: SIDE_X ends at 0x4000, HIT_CELL = 1",
                       STEP_X=0, STEP_Y=0, SIDE_X=0, DELTA_X=0x100, SIDE_Y=0x7FFFFFFF, DELTA_Y=0x7FFFFFFF))
    cases.append(synth(open_cell, "64-step limit, Y only: SIDE_Y = 0, DELTA_Y = 0x100: SIDE_Y ends at 0x4000, HIT_SIDE = 1",
                       STEP_X=0, STEP_Y=0, SIDE_Y=0, DELTA_Y=0x100, SIDE_X=0x7FFFFFFF, DELTA_X=0x7FFFFFFF))
    cases.append(synth(open_cell, "64-step limit, X and Y alternate (equal SIDE goes to Y): 32 steps each",
                       STEP_X=0, STEP_Y=0, SIDE_X=0, DELTA_X=0x100, SIDE_Y=0x100, DELTA_Y=0x100))
    cases.append(synth(open_cell, "64-step limit with DELTA 0x20000: SIDE_X ends at 0x800000, PERP_DIST 0x7E0000",
                       STEP_X=0, STEP_Y=0, SIDE_X=0, DELTA_X=0x20000, SIDE_Y=0x7FFFFFFF, DELTA_Y=0x7FFFFFFF))
    # a walk that ends exactly on the last cell of the map (23) and one that leaves it (24, then -1 for Y)
    row = ray(mapb, fx(2, 0x8000), fx(13, 0x8000), 0, 160)         # row 13 is open from x = 1 to x = 22
    cases.append(synth(row, "walk east along row 13 from cell 0: the first wall is the ring cell at x = 23", MAP_X=0,
                       SIDE_X=0x8000, DELTA_X=0x10000))
    cases.append(synth(row, "walk east along row 13 starting in cell 23: the first step leaves the map (MAP_X = 24)",
                       MAP_X=23, SIDE_X=0x8000, DELTA_X=0x10000))
    cases.append(synth(row, "walk north from row 0: MAP_Y = -1 (negative counts as outside)", MAP_X=9, MAP_Y=0,
                       STEP_Y=-1, STEP_X=1, SIDE_X=0x7FFFFFFF, SIDE_Y=0x8000, DELTA_Y=0x10000, DELTA_X=0x7FFFFFFF,
                       RAY_DIR_X=0, RAY_DIR_Y=-0x10000))
    cases.append(synth(row, "walk west from column 0: MAP_X = -1 (negative counts as outside)", MAP_X=0, MAP_Y=9,
                       STEP_X=-1, SIDE_X=0x8000, DELTA_X=0x10000, RAY_DIR_X=-0x10000, RAY_DIR_Y=0))
    # TEX_X details: sign flips and the corner cases of the wrap
    for px, py, a, col, nm in ((fx(12, 0x0), fx(12, 0x0), 0, 160, "TEX_X: W = POS_Y = exactly 12.0 (TEX_X 0)"),
                               (fx(12, 0xFFFF), fx(12, 0xFFFF), 0, 160, "TEX_X: W just below 13.0 (TEX_X 63)"),
                               (fx(12, 0x0), fx(12, 0x0), 256, 160, "TEX_X: facing south, W = POS_X = 12.0 (flipped)"),
                               (fx(12, 0x0400), fx(12, 0x03FF), 0, 160, "TEX_X: fraction 0x3FF (TEX_X 0, the last one before 1)"),
                               (fx(12, 0x0400), fx(12, 0x0400), 0, 160, "TEX_X: fraction 0x400 (TEX_X 1)"),
                               (fx(12, 0x0400), fx(12, 0xFBFF), 0, 160, "TEX_X: fraction 0xFBFF (TEX_X 62)"),
                               (fx(12, 0x0400), fx(12, 0xFC00), 0, 160, "TEX_X: fraction 0xFC00 (TEX_X 63)")):
        cases.append(synth(ray(mapb, px, py, a, col), nm))
    t = TestImage("synth", "RAY_DDA with hand-written inputs: PERP_DIST clamp at 0x3FF/0x400/0x401, LINE_H clamped to "
                  "1, SIDE above 0x80000000 (unsigned), equal SIDE (goes to Y), the 64-step limit counted through "
                  "SIDE, rays that leave the map to the east and north and west", parts=())
    return Emit(t, mapb, cases).run()


def _faces(k, faces):
    mapb = map_ring()
    cols = (0, 25, 50, 75, 100, 125, 150, 158, 159, 160, 161, 175, 200, 225, 250, 275, 300, 319)
    cases = []
    for nm, px, py, a in faces:
        for col in cols:
            cases.append(ray(mapb, px, py, a, col))
            cases[-1]["why"] += " (%s)" % nm
    t = TestImage("face_%s" % k, "RAY_DDA: TEX_X for 18 columns across a flat wall, for two faces (%s)" % ", ".join(
        f[0] for f in faces), parts=())
    return Emit(t, mapb, cases).run()


def images():
    return [rooms_image(), open_image(), synth_image(),
            _faces("a", (("east wall seen from the west, HIT_SIDE 0, RAY_DIR_X > 0", fx(21, 0x6000), fx(11, 0x4D00), 0),
                         ("west wall seen from the east, HIT_SIDE 0, RAY_DIR_X < 0 (TEX_X flipped)", fx(2, 0xB000), fx(12, 0x2000), 512))),
            _faces("b", (("south wall seen from the north, HIT_SIDE 1, RAY_DIR_Y > 0 (TEX_X flipped)", fx(11, 0x9A00), fx(21, 0xD000), 256),
                         ("north wall seen from the south, HIT_SIDE 1, RAY_DIR_Y < 0", fx(12, 0x3300), fx(2, 0x1800), 768))),
            _rand(0, 5), _rand(1, 11), _rand(2, 23)]


def _rand(k, seed):
    lv = test_level(seed)
    mapb = bytes(lv.cells)
    rng = random.Random(1000 + seed)
    cells = [(i % 24, i // 24) for i, v in enumerate(mapb) if v == 0]
    cases = []
    while len(cases) < MAX_RECORDS:
        x, y = rng.choice(cells)
        cases.append(ray(mapb, fx(x, rng.randrange(0x10000)), fx(y, rng.randrange(0x10000)), rng.randrange(1024),
                         rng.choice((0, 319, 160, rng.randrange(320), rng.randrange(320), rng.randrange(320)))))
    t = TestImage("rand%d" % k, "RAY_DDA: 43 random rays through the small maze made by the model from seed %d "
                  "(all cell values, both faces)" % seed, parts=())
    return Emit(t, mapb, cases).run()
