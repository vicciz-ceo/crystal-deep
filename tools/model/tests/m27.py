"""MINIMAP (M27): nothing when SHOW_MAP = 0; otherwise the map as 3x3 blocks at (244 + 3x, 4 + 3y) and the player's 2x2
dot with a direction pixel (DESIGN.md section 9).

MINIMAP may call RECT, so RECT (M09) is in every image. Every frame: POS, DIR, SHOW_MAP and GATE_OPEN are SET, BACKBUF is
filled with a sentinel colour (0x40, none of the minimap's colours), MINIMAP is called, then IDPAL / BLIT / SYNC
with a screenshot of exact palette indices, so every block and every pixel of the dot is compared with the model. The
globals are dumped after each frame (MINIMAP may leave its last rectangle in DRAW_X .. RECT_H; those are not compared).
The map is a fixture COPYed to MAP and holds every cell value 0-6, unlike the game levels, in an irregular pattern, so a
swapped x and y shows.

Images:
  frames_a   SHOW_MAP = 0 (nothing is drawn, whatever GATE_OPEN says); the map with the gate sealed and open; the player at
             eight angles; POS at 1.0, at 23.99998 and at fractions where 3 x POS crosses a pixel
  frames_b   a second map; DIR values at the rounding thresholds (0x2AAA / 0x2AAB, 0x8000, 0xD555 / 0xD556, both signs)
             and the real DIR of 16 more angles
"""
import random

import layout
from model import modules
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF = T["BACKBUF"]
SENT = 0x40
SINT = modules.sin_table()


def fx(i, frac=0):
    return (i << 16) | frac


def dirs(angle):
    a = angle & 1023
    return SINT[(a + 256) & 1023], SINT[a]


def make_map(seed):
    rng = random.Random(seed)
    cells = [rng.choice((0, 0, 0, 0, 1, 1, 2, 3, 4, 5, 6)) for _ in range(576)]
    cells[0], cells[23], cells[552], cells[575] = 1, 2, 3, 4         # the four corners (first and last cell)
    cells[24 * 3 + 7], cells[24 * 7 + 3] = 5, 6                      # (7, 3) and (3, 7) differ: a swapped index shows
    return bytes(cells)


class Frames:
    def __init__(self, t, map_at):
        self.t = t
        self.cur = {}
        self.n = 0
        t.case("IDPAL; the map goes to MAP")
        t.idpal()
        t.copy(T["MAP"], map_at, 576)

    def put(self, name, value):
        value &= 0xFFFFFFFF
        if self.cur.get(name) != value:
            self.t.set_global(name, value)
            self.cur[name] = value

    def frame(self, px, py, dx, dy, show, gate, note):
        t = self.t
        self.n += 1
        t.case("frame %d: %s" % (self.n, note))
        for n, v in (("POS_X", px), ("POS_Y", py), ("DIR_X", dx), ("DIR_Y", dy), ("SHOW_MAP", show), ("GATE_OPEN", gate)):
            self.put(n, v)
        t.fill(BACKBUF, SENT, 64000)
        t.call("M27", note=note)
        t.blit()
        t.sync(screenshot="m%02d" % self.n)
        t.dump_globals("FRAME", "BOOT_DRIVE", label="globals after frame %d (%s)" % (self.n, note))


def frames_a():
    t = TestImage("frames_a", "MINIMAP: SHOW_MAP = 0 draws nothing; the map with the gate sealed and open; the player at 8 "
                  "angles; POS at 1.0, 23.99998 and where 3 x POS crosses a pixel", parts=("M09",))
    f = Frames(t, t.put(make_map(41)))
    d0 = dirs(0)
    f.frame(fx(5, 0x8000), fx(6, 0x8000), d0[0], d0[1], 0, 1, "SHOW_MAP = 0 (GATE_OPEN = 1): nothing is drawn")
    f.frame(fx(5, 0x8000), fx(6, 0x8000), d0[0], d0[1], 0, 0, "SHOW_MAP = 0 (GATE_OPEN = 0): nothing is drawn")
    f.frame(fx(5, 0x8000), fx(6, 0x8000), d0[0], d0[1], 1, 0, "the map, gate sealed (colour 176), player facing east")
    f.frame(fx(5, 0x8000), fx(6, 0x8000), d0[0], d0[1], 1, 1, "the same with the gate open (colour 191)")
    for a in (128, 256, 384, 512, 640, 768, 896):
        d = dirs(a)
        f.frame(fx(12, 0x5E20), fx(9, 0xC3A1), d[0], d[1], 1, a % 256 == 0, "angle %d at (12.37, 9.76)" % a)
    for px, py, a in ((fx(1, 0), fx(1, 0), 0), (fx(23, 0xFFFF), fx(23, 0xFFFF), 512),
                      (fx(1, 0), fx(23, 0xFFFF), 256), (fx(23, 0xFFFF), fx(1, 0), 768),
                      (fx(10, 0x5555), fx(10, 0x5556), 100), (fx(10, 0x5556), fx(10, 0x5555), 300),
                      (fx(10, 0xAAAA), fx(10, 0xAAAB), 600), (fx(10, 0xAAAB), fx(10, 0xAAAA), 900),
                      (fx(15, 0), fx(15, 0), 37), (fx(15, 0xFFFF), fx(8, 0x0001), 211)):
        d = dirs(a)
        f.frame(px, py, d[0], d[1], 1, 0, "POS = (0x%08X, 0x%08X) angle %d" % (px, py, a))
    return t


def frames_b():
    t = TestImage("frames_b", "MINIMAP on a second map: DIR at the rounding thresholds (both signs, 3 x DIR + 0x8000 >> 16) "
                  "and 16 more real angles", parts=("M09",))
    f = Frames(t, t.put(make_map(97)))
    px, py = fx(11, 0x4000), fx(12, 0xC000)
    for dx, dy in ((0x2AAA, -0x2AAA), (0x2AAB, -0x2AAB), (0x7FFF, -0x7FFF), (0x8000, -0x8000), (0xD555, -0xD555),
                   (0xD556, -0xD556), (0x10000, 0), (0, -0x10000), (-0x10000, 0), (0, 0x10000),
                   (0x2AAA, 0x2AAB), (-0x2AAB, -0x2AAA), (0x8001, 0x7FFF), (-0x8001, -0x7FFF)):
        f.frame(px, py, dx, dy, 1, 1, "DIR = (0x%08X, 0x%08X)" % (dx & 0xFFFFFFFF, dy & 0xFFFFFFFF))
    for k in range(16):
        a = (k * 64 + 21 + 11 * k) % 1024
        d = dirs(a)
        f.frame(fx(2 + k, (k * 0x1357) & 0xFFFF), fx(3 + (k * 5) % 19, (k * 0x2468 + 0x0F0F) & 0xFFFF), d[0], d[1], 1, k % 2,
                "angle %d" % a)
    return t


def images():
    return [frames_a(), frames_b()]
