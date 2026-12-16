"""COLUMN_DRAW (M21): one textured, shaded wall slice in BACKBUF column COL (DESIGN.md section 9).

SHADE and the seven textures are made by their modules and dumped first (preflight: a wrong table blames the
module that made it). Every case is one record of five dwords (HIT_SIDE, HIT_CELL, PERP_DIST, LINE_H, TEX_X) COPYed
to 0x106C, plus SET COL (and GATE_OPEN when it changes), then COLUMN_DRAW. Cases use columns 3 apart, so a stray
write to a neighbouring column shows. BACKBUF holds a sentinel colour (0xFE, never a texture colour) and so do 640
guard bytes before and after it; the screenshot (IDPAL: exact palette indices) shows every pixel, the guards are
dumped at the end together with all globals (COLUMN_DRAW must not change any of them).

Images:
  tex      all seven textures (cell 1-5, the sealed gate, the open gate, and cells 1, 2, 5 with the gate open) on
           both faces, at four TEX_X and five heights
  levels   fog and glow: the level min(20, PERP_DIST >> 15), halved for textures 5 and 7, plus 3 on the south/north
           faces: every level 0-23 on its own, exact multiples of 0x8000, one below and one below the next step
  heights  LINE_H from 1 to 0x10000: 1, 2, 3 (odd and even), around 64, 128, 200 (the 0 / 200 clip), 400, 12800
  misc     columns 0, 1, 318, 319; PERP_DIST from 0x400 to 0xFFFFFFFF (unsigned); the sealed and the open gate far away
           (the screenshot is compared exactly with the model; building the image also asserts on the model that a sealed
           gate wall at full fog is visible: not mostly black and different from the BACKGROUND pixels: DESIGN.md section 10)
  texx     TEX_X 0-63 on a wooden wall (every column) and 0-62 step 2 on a moss wall
"""
import struct

import layout
from model import modules
from model.testrun import TestError, TestImage

G = layout.GLOBAL_ADDR
BACKBUF = layout.TABLES["BACKBUF"]
SHADE = layout.TABLES["SHADE"]
TEX = layout.TABLES["TEX"]
SENT = 0xFE
GUARD = 640
REC = G["HIT_SIDE"]                      # HIT_SIDE, HIT_CELL, PERP_DIST, LINE_H, TEX_X: 20 contiguous bytes
TEX_MODULE = {n: "M%d" % (10 + n) for n in range(1, 8)}


def texture_of(hit_cell, gate_open):
    return 7 if (hit_cell == 6 and gate_open) else hit_cell


class Case:
    def __init__(self, col, hit_cell, hit_side, perp, line_h, tex_x, gate_open=0, why=""):
        self.col, self.hit_cell, self.hit_side, self.perp = col, hit_cell, hit_side, perp & 0xFFFFFFFF
        self.line_h, self.tex_x, self.gate_open = line_h, tex_x, gate_open
        self.why = why or "texture %d, side %d, PERP_DIST 0x%X, LINE_H %d, TEX_X %d" % (
            texture_of(hit_cell, gate_open), hit_side, self.perp, line_h, tex_x)

    def note(self):
        return "COL %d: HIT_CELL %d%s, HIT_SIDE %d, PERP_DIST 0x%X, LINE_H %d, TEX_X %d" % (
            self.col, self.hit_cell, " (GATE_OPEN)" if self.gate_open else "", self.hit_side, self.perp, self.line_h,
            self.tex_x)


def build(name, about, cases, title):
    if len(cases) > 95:
        raise TestError("image %s: %d cases (at most 95 fit the 320 commands)" % (name, len(cases)))
    need = sorted({texture_of(c.hit_cell, c.gate_open) for c in cases})
    t = TestImage(name, about, parts=("M07",) + tuple(TEX_MODULE[n] for n in need))
    t.case("SHADE and the textures used here are made by their modules and must be right first (preflight)")
    t.call("M07", note="SHADE")
    t.dump(SHADE, layout.TABLES["SHADE_SIZE"], label="preflight:M07")
    for n in need:
        t.call(TEX_MODULE[n], note="texture %d" % n)
        t.dump(TEX + n * 0x1000, 0x1000, label="preflight:%s" % TEX_MODULE[n])
    t.case("IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0x%02X" % SENT)
    t.idpal()
    t.fill(BACKBUF - GUARD, SENT, GUARD + 64000 + GUARD)
    table = t.put(b"".join(struct.pack("<5I", c.hit_side, c.hit_cell, c.perp, c.line_h, c.tex_x) for c in cases))
    gate = None
    t.case(title)
    for i, c in enumerate(cases):
        if gate != c.gate_open:
            t.set_global("GATE_OPEN", c.gate_open)
            gate = c.gate_open
        t.set_global("COL", c.col)
        t.copy(REC, table + 20 * i, 20)
        t.call("M21", note=c.note())
    t.case("the picture, the guards and every global")
    t.blit()
    t.sync(screenshot=True)
    t.dump(BACKBUF - GUARD, GUARD, label="guard bytes before BACKBUF are untouched")
    t.dump(BACKBUF + 64000, GUARD, label="guard bytes after BACKBUF are untouched")
    t.dump_globals("FRAME", "BOOT_DRIVE", label="COLUMN_DRAW changes no global")
    return t


def tex_image():
    cases = []
    combos = ((1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (6, 0), (6, 1))
    heights = (200, 160, 96, 64, 130)
    i = 0
    for hc, go in combos:
        for side in (0, 1):
            for tx in (0, 21, 42, 63):
                cases.append(Case(2 + 3 * i, hc, side, (3 + 2 * (i % 9)) * 0x8000 + 0x1234 * (i % 5),
                                  heights[i % 5], tx, go))
                i += 1
    for hc in (1, 2, 5):
        for side in (0, 1):
            cases.append(Case(2 + 3 * i, hc, side, 0x30000 + 0x4000 * i, 120, 30 + i, 1,
                              "GATE_OPEN = 1 does not change cell %d: texture %d" % (hc, hc)))
            i += 1
    return build("tex", "COLUMN_DRAW for every texture on both faces (cell 6 with the gate sealed and open), four "
                 "TEX_X and five heights each", cases, "one column per case, 3 apart")


def levels_image():
    cases = []
    i = 0

    def add(hc, side, perp, go=0):
        nonlocal i
        cases.append(Case(1 + 3 * i, hc, side, perp, 100, (i * 7) % 64, go))
        i += 1
    for L in range(0, 23):
        add(2, 0, L << 15)
    for L in range(1, 24):
        add(3, 1, (L << 15) - 1)
    for L in range(0, 23):
        add(5, 0, (L << 15) + 0x7FFF)
    for L in range(0, 23):
        add(6, 1, L << 15, go=1)
    return build("levels", "COLUMN_DRAW fog: level = min(20, PERP_DIST >> 15), halved for the crystal and the open gate, "
                 "+3 on the second face, every step of 0x8000 and the values just below it", cases,
                 "wood side 0 (exact steps), wood side 1 (one below each step), crystal side 0 (top of each step), open "
                 "gate side 1 (exact steps)")


HEIGHTS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 24, 31, 32, 33, 48, 63, 64, 65, 66, 100, 127, 128,
           129, 150, 198, 199, 200, 201, 202, 203, 204, 250, 300, 399, 400, 401, 402, 500, 640, 800, 1000, 1024, 2000,
           3000, 4096, 6400, 8000, 12800, 0x4000, 0x8000, 0xFFFF, 0x10000)


def heights_image():
    cases = []
    for i, h in enumerate(HEIGHTS):
        cases.append(Case(2 + 5 * i, 1 + i % 5, i % 2, 0x10000 * (1 + i % 7) + 0x555 * i, h, (i * 5 + 3) % 64))
    return build("heights", "COLUMN_DRAW for LINE_H from 1 to 0x10000: odd and even, below and above 200 (the slice "
                 "is cut at the top and the bottom), the largest real value 12800", cases,
                 "one column per case, 5 apart, LINE_H in order")


def gate_pixels(c):
    """(row, palette index) of every pixel the model draws for case c, for the cases that draw the sealed gate."""
    level = min(20, c.perp >> 15) + (3 if c.hit_side else 0)
    top = 100 - (c.line_h >> 1)
    y0, y1 = max(0, top), min(200, top + c.line_h)
    step, texpos = 0x400000 // c.line_h, (max(0, top) - top) * (0x400000 // c.line_h)
    shade = modules.shade_table()
    out = []
    for y in range(y0, y1):
        out.append((y, shade[level * 256 + modules.texel(6, c.tex_x, (texpos >> 16) & 63)]))
        texpos += step
    return out


def assert_gate_visible():
    """DESIGN.md section 10 requires 'a sealed-gate wall at distance is still visible in a screenshot'. The screenshot of the
    'misc' image is compared exactly with the model, so the program cannot make the gate invisible unless the model already
    does: this check is made on the model, when the test is built. It takes a whole gate wall (all 64 TEX_X) at full fog
    (PERP_DIST 0xA0000 up to 0x220000, the real LINE_H of that distance) on both faces and requires that at least 25% of the
    pixels are not black (shade 0) and that at least 90% differ from what BACKGROUND puts in the same row by 8 or more in
    some colour channel (RGB on the canvas). A single column can be all black (TEX_X with (u & 7) >= 3 on the second face at
    full fog); the wall as a whole must not be. If this ever fails, the design needs a darker floor or a minimum shade."""
    pal = modules.palette_table()
    rgb = lambda c: [(v << 2) | ((v & 1) * 3) for v in pal[c]]
    for side in (0, 1):
        for perp in (0xA0000, 0xC0000, 0x120000, 0x1F0000, 0x220000):
            px = []
            for tx in range(64):
                px += gate_pixels(Case(0, 6, side, perp, max(1, 0xC80000 // perp), tx))
            lit = sum(1 for _y, p in px if p & 31)
            far = sum(1 for y, p in px if max(abs(a - b) for a, b in zip(rgb(p), rgb(modules.background_row(y)))) >= 8)
            if lit * 4 < len(px) or far * 10 < 9 * len(px):
                raise TestError("the sealed gate wall at PERP_DIST 0x%X, side %d is not visible against the background in the "
                                "model (%d of %d pixels not black, %d differ from the background): DESIGN.md section 10 "
                                "needs a design change (a darker floor or a minimum shade)" % (perp, side, lit, len(px), far))


def misc_image():
    cases = []
    i = 0

    def add(col, hc, side, perp, lh=150, tx=11, go=0, why=""):
        cases.append(Case(col, hc, side, perp, lh, tx, go, why))
    for col in (0, 1, 318, 319):
        add(col, 1, 0, 0x28000, 200, 30, why="column %d: only this column of BACKBUF changes" % col)
    for j, p in enumerate((0x400, 0x401, 0x7FFF, 0x8000, 0x9FFFF, 0xA0000, 0xA0001, 0x100000, 0x7FFFFFFF, 0x80000000,
                           0x90000000, 0xFFFFFFFF)):
        for side in (0, 1):
            add(4 + 6 * (2 * j + side), 1, side, p, 90 + 8 * j, 5 + 5 * j + side,
                why="PERP_DIST 0x%X is unsigned (level min(20, PERP_DIST >> 15))" % p)
    for j, p in enumerate((0x10000, 0x40000, 0x80000, 0xA0000, 0xC0000, 0x120000, 0x1F0000, 0x220000)):
        for side in (0, 1):
            add(2 + 4 * (2 * j + side) + 130, 6, side, p, 40 + 12 * j, 8 * j + side * 3,
                why="sealed gate far away (PERP_DIST 0x%X)" % p)
    for j, p in enumerate((0x10000, 0x40000, 0x80000, 0xA0000, 0xC0000, 0x120000, 0x1F0000, 0x220000)):
        for side in (0, 1):
            add(2 + 4 * (2 * j + side) + 197, 6, side, p, 40 + 12 * j, 8 * j + side * 3, go=1,
                why="open gate far away (PERP_DIST 0x%X)" % p)
    cases.sort(key=lambda c: c.col)
    assert_gate_visible()
    return build("misc", "COLUMN_DRAW at the screen's left and right columns, PERP_DIST up to 0xFFFFFFFF, the sealed "
                 "and the open gate at distance", cases, "columns 0, 1, 318, 319; PERP_DIST extremes; gates")


def texx_image():
    cases = [Case(1 + 3 * u, 3, 0, 0x28000, 120, u) for u in range(64)]
    cases += [Case(2 + 3 * k, 4, 1, 0x30000, 60, 2 * k) for k in range(30)]
    return build("texx", "COLUMN_DRAW with TEX_X 0-63 on wood (every column, taller slice) and 0-58 step 2 on moss "
                 "(smaller slice, the pixel column right of a wood column)", cases, "TEX_X in order")


def images():
    return [tex_image(), levels_image(), heights_image(), misc_image(), texx_image()]
