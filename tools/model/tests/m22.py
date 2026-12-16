"""RENDER_FRAME (M22): BACKGROUND, then RAY_SETUP, RAY_DDA and COLUMN_DRAW for COL 0-319 (DESIGN.md section 9).

The image holds BACKGROUND, RAY_SETUP, RAY_DDA, COLUMN_DRAW, CAMERA and everything they read: MATH (SIN, CAMX), SHADE
and the seven textures. Each of those tables is dumped as a preflight, and CAMERA's DIR and PLANE are dumped after the
CAMERA call of every frame (preflight:M23), so a failure names the module that is wrong, not RENDER_FRAME.
Every frame: POS, ANGLE and GATE_OPEN are SET, CAMERA is called, BACKBUF is filled with a sentinel colour,
RENDER_FRAME is called, then IDPAL / BLIT / SYNC with a screenshot of exact palette indices (the whole frame is
compared pixel by pixel with the model's own RENDER_FRAME). After each frame STATE .. TEX_X is dumped: the inputs must be
unchanged and the ray globals must hold the state after column 319; COL is not compared.

Images:
  gallery   a closed map with a wall of all six cell kinds (stone, brick, wood, moss, crystal, gate) and different
            outer walls: views in all four directions and between, the gate sealed and open, the clamped distance
            right against a wall, a long view down a corridor (fog), corners
  maze_a, maze_b   two small mazes made by tools/model (rock in four textures, crystals, a gate): several poses each
"""
import layout
from model.level import test_level
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF = T["BACKBUF"]
SENT = 0xFE
GUARD = 640


def fx(i, frac=0):
    return (i << 16) | frac


def gallery_map():
    g = [[0] * 24 for _ in range(24)]
    for i in range(24):
        g[0][i], g[23][i], g[i][0], g[i][23] = 1, 3, 4, 2        # north stone, south wood, west moss, east brick
    for y, v in ((2, 1), (3, 1), (4, 1), (5, 2), (6, 2), (7, 2), (8, 3), (9, 3), (10, 3), (11, 4), (12, 4), (13, 4),
                 (14, 5), (15, 5), (16, 5), (17, 6), (18, 6), (19, 6), (20, 1), (21, 1)):
        g[y][12] = v                                           # the lineup wall at x = 12
    for y in range(8, 11):
        for x in range(17, 20):
            g[y][x] = 4                                        # a moss block
    g[15][17] = 5
    g[4][6] = 5                                                # single crystals
    g[18][4], g[19][4] = 2, 2
    return bytes(v for row in g for v in row)


class Frames:
    def __init__(self, t):
        self.t = t
        self.cur = {}
        self.n = 0

    def put(self, name, value):
        value &= 0xFFFFFFFF
        if self.cur.get(name) != value:
            self.t.set_global(name, value)
            self.cur[name] = value

    def frame(self, px, py, angle, gate, note):
        t = self.t
        self.n += 1
        t.case("frame %d: %s" % (self.n, note))
        self.put("POS_X", px)
        self.put("POS_Y", py)
        self.put("ANGLE", angle)
        self.put("GATE_OPEN", gate)
        t.call("M23", note="CAMERA")
        t.dump_globals("ANGLE", "PLANE_Y", label="preflight:M23")
        t.fill(BACKBUF, SENT, 64000)
        t.call("M22", note=note)
        t.blit()
        t.sync(screenshot="f%02d" % self.n)
        t.dump_globals("STATE", "TEX_X", label="after frame %d (%s): globals" % (self.n, note))
        self.cur["ANGLE"] = angle & 1023              # CAMERA stores the masked angle


def _begin(t, mapbytes_list):
    t.case("MATH, SHADE and the textures are made by their modules and dumped first (preflight)")
    t.call("M06", note="MATH")
    t.dump(T["SIN"], T["SIN_SIZE"], label="preflight:M06")
    t.dump(T["CAMX"], T["CAMX_SIZE"], label="preflight:M06")
    t.call("M07", note="SHADE")
    t.dump(T["SHADE"], T["SHADE_SIZE"], label="preflight:M07")
    for n in range(1, 8):
        t.call("M%d" % (10 + n), note="texture %d" % n)
        t.dump(T["TEX"] + n * 0x1000, 0x1000, label="preflight:M%d" % (10 + n))
    t.case("IDPAL; guard bytes before and after BACKBUF; the map goes to MAP")
    t.idpal()
    t.fill(BACKBUF - GUARD, SENT, GUARD)
    t.fill(BACKBUF + 64000, SENT, GUARD)
    return [t.put(m) for m in mapbytes_list]


def _end(t):
    t.case("RENDER_FRAME must not write outside BACKBUF")
    t.dump(BACKBUF - GUARD, GUARD, label="guard bytes before BACKBUF are untouched")
    t.dump(BACKBUF + 64000, GUARD, label="guard bytes after BACKBUF are untouched")


PARTS = ("M06", "M07", "M11", "M12", "M13", "M14", "M15", "M16", "M17", "M18", "M19", "M20", "M21", "M23")


def gallery_image():
    t = TestImage("gallery", "RENDER_FRAME in a closed test map: all six cell kinds, four directions and oblique "
                  "views, the gate sealed and open, right against a wall (clamped distance), a long corridor (fog)",
                  parts=PARTS)
    (map_at,) = _begin(t, [gallery_map()])
    t.copy(layout.TABLES["MAP"], map_at, 576)
    f = Frames(t)
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 0, 0, "facing the lineup wall from 5.5 cells, gate sealed")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 0, 1, "the same with the gate open (texture 7 on the gate cells)")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 256, 0, "facing south: the wooden outer wall")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 512, 0, "facing west: the moss outer wall")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 768, 0, "facing north: the stone outer wall, a crystal at (6, 4)")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 1016, 0, "angle -8 (1016): slightly left of the lineup wall")
    f.frame(fx(6, 0x8000), fx(10, 0x8000), 40, 0, "angle 40: slightly right of the lineup wall")
    f.frame(fx(3, 0x3000), fx(3, 0xB000), 128, 0, "from the north-west corner looking south-east (diagonal)")
    f.frame(fx(3, 0x3000), fx(3, 0xB000), 100, 0, "angle 100 from the same place")
    f.frame(fx(3, 0x3000), fx(3, 0xB000), 300, 0, "angle 300 from the same place")
    f.frame(fx(11, 0xE666), fx(6, 0x8000), 0, 0, "0.1 cell from the brick segment of the lineup wall")
    f.frame(fx(11, 0xFFFF), fx(6, 0x8000), 0, 0, "right against the wall: PERP_DIST is clamped to 0x400 in the middle columns")
    f.frame(fx(11, 0xFFFF), fx(15, 0x8000), 0, 1, "right against the crystal segment, gate open")
    f.frame(fx(11, 0xFFFF), fx(18, 0x8000), 0, 0, "right against the sealed gate segment")
    f.frame(fx(11, 0xFFFF), fx(18, 0x8000), 0, 1, "right against the open gate segment")
    f.frame(fx(1, 0x8000), fx(22, 0x8000), 0, 0, "along the corridor y = 22.5: far wall 21.5 cells away, fog level 20")
    f.frame(fx(1, 0x8000), fx(22, 0x8000), 1000, 0, "angle 1000 (north-east) from the south-west corner")
    f.frame(fx(22, 0x8000), fx(1, 0x8000), 640, 1, "from the north-east corner looking south-west, gate open")
    f.frame(fx(14, 0x2000), fx(9, 0x9000), 512, 0, "from the east of the lineup wall: its other side, a moss block behind")
    f.frame(fx(20, 0x8000), fx(15, 0x4000), 700, 1, "between the moss block and the crystal, gate open")
    _end(t)
    return t


def maze_image(name, seed, extra):
    lv = test_level(seed)
    mapbytes = bytes(lv.cells)
    t = TestImage(name, "RENDER_FRAME in a small maze made by tools/model (seed %d): the start pose, the four "
                  "directions from it, other poses, the gate open and sealed" % seed, parts=PARTS)
    (map_at,) = _begin(t, [mapbytes])
    t.copy(layout.TABLES["MAP"], map_at, 576)
    f = Frames(t)
    f.frame(lv.start_x, lv.start_y, lv.start_angle, 0, "the level's start pose")
    for k in (1, 2, 3):
        f.frame(lv.start_x, lv.start_y, lv.start_angle + 256 * k, 0, "turned by %d quarter turns" % k)
    f.frame(lv.start_x, lv.start_y, lv.start_angle + 3, 1, "start pose turned by 3, gate open")
    for px, py, a in extra:
        f.frame(px, py, a, 0, "pose (0x%08X, 0x%08X) angle %d" % (px, py, a))
    f.frame(lv.start_x + 0x3000, lv.start_y - 0x2800, lv.start_angle + 515, 1, "start moved a little, gate open")
    _end(t)
    return t


def images():
    return [gallery_image(),
            maze_image("maze_a", 2, ((fx(1, 0x0000), fx(1, 0x0000), 128), (fx(1, 0x8000), fx(3, 0x4000), 700),
                                     (fx(1, 0xE000), fx(1, 0xE000), 640))),
            maze_image("maze_b", 9, ((fx(1, 0x4000), fx(1, 0x4000), 100), (fx(3, 0x8000), fx(1, 0x8000), 5),
                                     (fx(1, 0x8000), fx(1, 0x8000), 1020)))]
