"""GLYPH (M08): DRAW_CHAR(EAX = 0-127) from the BIOS 8x8 font (FONT_PTR) into BACKBUF.

Pixels: BACKBUF is filled with a sentinel colour first, the glyphs are drawn, then IDPAL, BLIT and a screenshot give
the exact palette index of every pixel (a stray pixel, a wrong clip, a glyph drawn mirrored or off by one row shows).
Globals: DRAW_X advances by 8 * DRAW_SCALE after every call (also when the glyph is clipped away); DRAW_Y,
DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W, RECT_H and FONT_PTR must not change: they hold sentinels and are dumped.

Image 'ascii': all 128 characters at scale 1 (four rows of 32, chained through DRAW_X, one colour per row).
Image 'scales': scales 1-4 with letters that have descenders; background left alone (a banded background shows through).
Image 'clip1': scale 1 at and beyond every edge and corner, and far away (signed compares).
Image 'clip2': scales 2-4 at and beyond the edges (partial S x S blocks).
"""
import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF, SIZE = T["BACKBUF"], T["BACKBUF_SIZE"]
SENT = 1                 # background colour of the screen
INK = 0xC8


def _setup(t):
    t.fill(BACKBUF, SENT, SIZE, note="sentinel background")
    t.set_global("TXT_PTR", 0xDEADBEEF)
    t.set_global("RECT_W", 0x11111111)
    t.set_global("RECT_H", 0x22222222)
    t.set_global("DRAW_SCALE", 1)
    t.set_global("DRAW_COLOR", INK)
    t.set_global("DRAW_X", 0)
    t.set_global("DRAW_Y", 0)


def _globals(t, why):
    t.dump(G["DRAW_X"], G["BOOT_DRIVE"] - G["DRAW_X"], label="DRAW_X .. RECT_H after " + why)


def _draw(t, x, y, s, color, ch, why):
    t.set_global("DRAW_X", x)
    t.set_global("DRAW_Y", y)
    t.set_global("DRAW_SCALE", s)
    t.set_global("DRAW_COLOR", color)
    t.call("M08", ch, note=why)
    _globals(t, why)


def _show(t, name, note=""):
    t.idpal()
    t.blit()
    t.sync(screenshot=name, note=note)
    t.dump(G["FONT_PTR"], 4, label="FONT_PTR unchanged")


def ascii_image():
    t = TestImage("ascii", "GLYPH draws all 128 characters at scale 1, chained through DRAW_X", parts=("M08",))
    _setup(t)
    colors = [INK, 0x2A, 0xFF, 0x80]
    for r in range(4):
        t.case("characters %d-%d at scale 1, colour %d, drawn one after the other without touching DRAW_X" % (
            32 * r, 32 * r + 31, colors[r]))
        t.set_global("DRAW_X", 32)
        t.set_global("DRAW_Y", 8 + 16 * r)
        t.set_global("DRAW_COLOR", colors[r])
        for ch in range(32 * r, 32 * r + 32):
            t.call("M08", ch, note="character %d" % ch)
        _globals(t, "row %d (DRAW_X = 32 + 256 = 288)" % r)
    _show(t, "ascii", "128 characters in 4 rows")
    return t


def scales_image():
    t = TestImage("scales", "GLYPH at scales 1-4, background pixels left alone, DRAW_X advancing by 8 * scale",
                  parts=("M08",))
    _setup(t)
    t.case("a banded background: the glyph's clear pixels must show it")
    t.fill(BACKBUF + 320 * 20, 0x30, 320 * 14)
    t.fill(BACKBUF + 320 * 70, 0x31, 320 * 40)
    t.fill(BACKBUF + 320 * 150, 0x32, 320 * 6)
    plan = [(1, 10, 2, "Jumpy q,;g", INK), (2, 10, 22, "Quick fox", 0x1F), (3, 10, 56, "Maze@#", 0xF0),
            (4, 10, 96, "Gjpq", 0x0F), (1, 10, 150, "Scale one again: 0123456789", 0xFF),
            (2, 10, 170, "{|}~\x7f\x01\x02", 0x7B)]
    for s, x, y, text, color in plan:
        t.case("scale %d: %r" % (s, text))
        t.set_global("DRAW_X", x)
        t.set_global("DRAW_Y", y)
        t.set_global("DRAW_SCALE", s)
        t.set_global("DRAW_COLOR", color)
        for ch in text.encode("latin-1"):
            t.call("M08", ch, note="character %d" % ch)
        _globals(t, "scale %d %r (DRAW_X = %d)" % (s, text, x + 8 * s * len(text)))
    _show(t, "scales", "four scales over a banded background")
    return t


def clip1_image():
    t = TestImage("clip1", "GLYPH at scale 1 across every edge and corner of the screen and far away", parts=("M08",))
    _setup(t)
    ch = ord("W")
    t.case("left edge: x = -1, -3, -4, -7, -8 (the last is fully off-screen)")
    for i, x in enumerate((-1, -3, -4, -7, -8)):
        _draw(t, x, 12 + 12 * i, 1, INK, ch, "x = %d" % x)
    t.case("right edge: x = 313, 316, 319, 320")
    for i, x in enumerate((313, 316, 319, 320)):
        _draw(t, x, 12 + 12 * i, 1, 0x2A, ch, "x = %d" % x)
    t.case("top edge: y = -1, -3, -7, -8")
    for i, y in enumerate((-1, -3, -7, -8)):
        _draw(t, 40 + 14 * i, y, 1, 0xFF, ch, "y = %d" % y)
    t.case("bottom edge: y = 193, 196, 199, 200")
    for i, y in enumerate((193, 196, 199, 200)):
        _draw(t, 40 + 14 * i, y, 1, 0x80, ch, "y = %d" % y)
    t.case("the four corners")
    _draw(t, -4, -4, 1, 0x3C, ch, "top-left (-4, -4)")
    _draw(t, 316, -4, 1, 0x3D, ch, "top-right (316, -4)")
    _draw(t, -4, 196, 1, 0x3E, ch, "bottom-left (-4, 196)")
    _draw(t, 316, 196, 1, 0x3F, ch, "bottom-right (316, 196)")
    t.case("far away: nothing may be drawn and nothing may wrap around (signed compares)")
    for x, y in ((-1000, 50), (1000, 50), (50, -1000), (50, 1000), (-20000, -20000), (20000, 20000),
                 (-320, 100), (-321, 100)):
        _draw(t, x, y, 1, 0x55, ch, "far away (%d, %d)" % (x, y))
    t.case("a glyph with the left edge pixel set, just inside: x = 0 and x = 312")
    _draw(t, 0, 90, 1, 0x66, ch, "x = 0")
    _draw(t, 312, 90, 1, 0x67, ch, "x = 312")
    _show(t, "clip1", "scale 1 at the edges")
    return t


def clip2_image():
    t = TestImage("clip2", "GLYPH at scales 2-4 across the edges: partial S x S blocks are clipped pixel-exactly",
                  parts=("M08",))
    _setup(t)
    ch = ord("W")
    t.case("scale 2")
    for i, (x, y) in enumerate(((-6, 20), (-15, 40), (312, 20), (305, 40), (60, -6), (60, 192), (100, 199), (100, -15))):
        _draw(t, x, y, 2, INK, ch, "scale 2 at (%d, %d)" % (x, y))
    t.case("scale 3")
    for i, (x, y) in enumerate(((-10, 70), (-11, 100), (-23, 130), (300, 70), (312, 100), (140, -10), (140, 190),
                                (200, 199))):
        _draw(t, x, y, 3, 0x2A, ch, "scale 3 at (%d, %d)" % (x, y))
    t.case("scale 4")
    for i, (x, y) in enumerate(((-30, 20), (-2, 60), (-31, 100), (290, 20), (310, 60), (220, -30), (180, 180),
                                (260, 199), (-9, -9), (300, 190))):
        _draw(t, x, y, 4, 0xFF, ch, "scale 4 at (%d, %d)" % (x, y))
    _show(t, "clip2", "scales 2-4 at the edges")
    return t


def images():
    return [ascii_image(), scales_image(), clip1_image(), clip2_image()]
