"""HUD_PLAY (M28): 'CRYSTALS n/m' in colour 255 at scale 1 from (4, 190), and 'THE GATE IS OPEN' in colour 191 at (4, 180)
while GATE_OPEN = 1 (DESIGN.md section 9). It draws with TEXT (M10) and GLYPH (M08) and reads FONT_PTR (BOOT, dumped first).

Every case: DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR and RECT_W / RECT_H are set to values that are wrong for the HUD, so
the module has to set its own; BACKBUF gets a sentinel colour (or, in the last cases, a pattern of colours 64-127), the
module runs, then IDPAL / BLIT / SYNC with a screenshot of exact palette indices (the pixels of every glyph), and all globals
are dumped (RECT_W and RECT_H must be unchanged; TXT_PTR and the final pen DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE are not compared:
DESIGN.md pins the pixels, not the draw order or the pen the HUD leaves behind).

Images:
  counts   CRYSTALS / TOTAL from 0/7 to 7/7, one, two and three digit numbers, the largest dword, GATE_OPEN 0 and 1
  pattern  the same HUD over a pattern background (the text must leave other pixels alone), two cases
"""
import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
BACKBUF = layout.TABLES["BACKBUF"]
SENT = 0x55


def _setup_wrong_pen(t, i):
    t.set_global("DRAW_X", 100 + 7 * i)
    t.set_global("DRAW_Y", 60 + 3 * i)
    t.set_global("DRAW_COLOR", 77 + i)
    t.set_global("DRAW_SCALE", 2 + i % 3)
    t.set_global("TXT_PTR", 0x12345 + i)
    t.set_global("RECT_W", 11 + i)
    t.set_global("RECT_H", 5 + i)


def _head(t):
    t.case("BOOT left FONT_PTR (TEXT and GLYPH read it): preflight")
    t.dump_globals("FONT_PTR", label="preflight:M00")
    t.idpal()


def _case(t, n, crystals, total, gate, why, background=None):
    t.case("case %d: %s" % (n, why))
    if background is None:
        t.fill(BACKBUF, SENT, 64000)
    else:
        background(t)
    t.set_global("CRYSTALS", crystals)
    t.set_global("CRYSTALS_TOTAL", total)
    t.set_global("GATE_OPEN", gate)
    _setup_wrong_pen(t, n)
    t.call("M28", note=why)
    t.blit()
    t.sync(screenshot="h%02d" % n)
    t.dump_globals("FRAME", "BOOT_DRIVE", label="globals after: " + why)


def counts_image():
    t = TestImage("counts", "HUD_PLAY for several CRYSTALS / CRYSTALS_TOTAL values with the gate sealed and open, from "
                  "wrong pen settings", parts=("M08", "M10"))
    _head(t)
    cases = ((0, 7, 0, "0/7, the gate sealed"), (1, 7, 0, "1/7"), (3, 7, 0, "3/7"), (6, 7, 0, "6/7"),
             (7, 7, 1, "7/7 with the gate open: both lines, colour 191 above"), (7, 7, 0, "7/7 but GATE_OPEN = 0: one line"),
             (5, 7, 1, "5/7 with GATE_OPEN = 1: the gate line follows GATE_OPEN, not the count"),
             (0, 0, 0, "0/0"), (10, 12, 0, "10/12: two-digit numbers"), (99, 100, 1, "99/100, gate open"),
             (123, 4000, 0, "123/4000"), (0xFFFFFFFF, 1, 1, "4294967295/1: ten digits, gate open"),
             (2147483648, 2147483648, 0, "2147483648/2147483648: unsigned"))
    for i, (c, tot, g, why) in enumerate(cases, 1):
        _case(t, i, c, tot, g, why)
    return t


def _pattern(t):
    row = t.put(bytes(64 + ((x * 7 + (x >> 3) * 5) & 63) for x in range(320)))
    t.copy(BACKBUF, row, 320)
    n = 1
    while n < 128:
        t.copy(BACKBUF + 320 * n, BACKBUF, 320 * n)
        n *= 2
    t.copy(BACKBUF + 320 * 128, BACKBUF, 320 * 72)


def pattern_image():
    t = TestImage("pattern", "HUD_PLAY drawn over a pattern background: only the glyph pixels change", parts=("M08", "M10"))
    _head(t)
    _case(t, 1, 4, 7, 0, "4/7 over a pattern", background=_pattern)
    _case(t, 2, 7, 7, 1, "7/7 with the gate open over a pattern", background=_pattern)
    return t


def images():
    return [counts_image(), pattern_image()]
