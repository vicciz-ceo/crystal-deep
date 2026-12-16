"""RECT (M09): FILL_RECT, a RECT_W x RECT_H block of DRAW_COLOR at (DRAW_X, DRAW_Y) in BACKBUF, clipped to the screen.

Pixels: BACKBUF is filled with a sentinel colour, the rectangles are drawn, then IDPAL, BLIT and a screenshot give the
exact index of every pixel (a missing clip shows as a block that wraps to the other side or into the rows below).
Globals: DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W, RECT_H (and DRAW_SCALE, TXT_PTR, which hold sentinels) must be unchanged
after every call; they are dumped after each one.
Image 'inside': rectangles that are fully inside, a 1 x 1, a 1-pixel line each way, two overlapping ones (the later wins),
zero width and zero height, colours 0 and 255. Image 'clip': partial, edge, corner and far away rectangles (signed
compares). Image 'full': the whole screen in one rectangle, and a rectangle much larger than the screen.
"""
import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF, SIZE = T["BACKBUF"], T["BACKBUF_SIZE"]
SENT = 1


def _setup(t, bg=SENT):
    t.fill(BACKBUF, bg, SIZE, note="sentinel background")
    t.set_global("TXT_PTR", 0xDEADBEEF)
    t.set_global("DRAW_SCALE", 0x00000055)


def _rect(t, x, y, w, h, color, why=""):
    t.set_global("DRAW_X", x)
    t.set_global("DRAW_Y", y)
    t.set_global("DRAW_COLOR", color)
    t.set_global("RECT_W", w)
    t.set_global("RECT_H", h)
    t.call("M09", note=why or "rectangle %dx%d at (%d, %d)" % (w, h, x, y))
    t.dump(G["DRAW_X"], G["BOOT_DRIVE"] - G["DRAW_X"], label="DRAW_X .. RECT_H after " + (why or "the call"))


def _show(t, name, note=""):
    t.idpal()
    t.blit()
    t.sync(screenshot=name, note=note)


def inside_image():
    t = TestImage("inside", "FILL_RECT inside the screen: sizes, lines, overlap, zero sizes, colours", parts=("M09",))
    _setup(t)
    t.case("ordinary rectangles")
    _rect(t, 10, 10, 50, 30, 0xC8)
    _rect(t, 100, 20, 120, 1, 0x2A, "a one pixel tall line")
    _rect(t, 100, 30, 1, 80, 0x2B, "a one pixel wide line")
    _rect(t, 200, 50, 1, 1, 0xFF, "1 x 1 at (200, 50)")
    _rect(t, 250, 60, 33, 17, 0x80, "33 x 17 (odd sizes)")
    t.case("zero width, zero height, both: nothing is drawn")
    _rect(t, 20, 100, 0, 40, 0x44, "width 0")
    _rect(t, 30, 100, 40, 0, 0x45, "height 0")
    _rect(t, 40, 110, 0, 0, 0x46, "width 0 and height 0")
    t.case("overlapping rectangles: the later one wins; colours 0 and 255")
    _rect(t, 60, 130, 60, 40, 0x50)
    _rect(t, 90, 150, 60, 40, 0x51)
    _rect(t, 160, 130, 30, 30, 0x00, "colour 0")
    _rect(t, 175, 145, 30, 30, 0xFF, "colour 255 over colour 0")
    t.case("a rectangle drawn onto a rectangle's own area again, with a smaller size")
    _rect(t, 10, 10, 20, 10, 0x60, "20 x 10 inside the first rectangle")
    _show(t, "inside", "rectangles inside the screen")
    return t


def clip_image():
    t = TestImage("clip", "FILL_RECT across every edge and corner of the screen and far away", parts=("M09",))
    _setup(t)
    t.case("left edge")
    for i, (x, w) in enumerate(((-5, 20), (-1, 2), (-10, 11), (-10, 10), (-20, 5))):
        _rect(t, x, 20 + 15 * i, w, 10, 0xC8, "x = %d, width %d" % (x, w))
    _rect(t, -1000, 95, 1100, 10, 0x2A, "x = -1000, width 1100 (columns 0-99)")
    t.case("right edge")
    for i, (x, w) in enumerate(((310, 20), (319, 100), (320, 10), (319, 1), (318, 2))):
        _rect(t, x, 20 + 15 * i, w, 10, 0x80, "x = %d, width %d" % (x, w))
    _rect(t, 100000, 95, 50, 10, 0x55, "x = 100000 (far right)")
    t.case("top edge")
    for i, (y, h) in enumerate(((-5, 20), (-1, 2), (-10, 10), (-10, 11))):
        _rect(t, 100 + 30 * i, y, 20, h, 0xFF, "y = %d, height %d" % (y, h))
    _rect(t, 220, -1000, 20, 1100, 0x3C, "y = -1000, height 1100 (rows 0-99)")
    t.case("bottom edge")
    for i, (y, h) in enumerate(((190, 20), (199, 100), (200, 10), (199, 1))):
        _rect(t, 100 + 30 * i, y, 20, h, 0x2B, "y = %d, height %d" % (y, h))
    _rect(t, 220, 1000, 20, 10, 0x56, "y = 1000 (far below)")
    _rect(t, 250, 150, 20, 100000, 0x3D, "y = 150, height 100000 (rows 150-199)")
    t.case("corners")
    _rect(t, -5, -5, 10, 10, 0x61, "top-left")
    _rect(t, 315, -5, 10, 10, 0x62, "top-right")
    _rect(t, -5, 195, 10, 10, 0x63, "bottom-left")
    _rect(t, 315, 195, 10, 10, 0x64, "bottom-right")
    t.case("entirely off-screen on each side")
    _rect(t, -100, 100, 50, 50, 0x77, "left of the screen")
    _rect(t, 400, 100, 50, 50, 0x77, "right of the screen")
    _rect(t, 100, -100, 50, 50, 0x77, "above the screen")
    _rect(t, 100, 300, 50, 50, 0x77, "below the screen")
    _show(t, "clip", "rectangles across the edges")
    return t


def full_image():
    t = TestImage("full", "FILL_RECT over the whole screen and over much more than the screen", parts=("M09",))
    _setup(t)
    t.case("exactly the whole screen")
    _rect(t, 0, 0, 320, 200, 0x40, "the whole screen (0, 0, 320, 200)")
    _show(t, "whole", "every pixel is colour 0x40")
    t.case("a small rectangle, then a rectangle much larger than the screen")
    _rect(t, 100, 80, 40, 30, 0x41, "40 x 30 at (100, 80)")
    _rect(t, -100, -100, 600, 500, 0x42, "(-100, -100, 600, 500) covers the screen")
    _show(t, "huge", "every pixel is colour 0x42")
    t.case("one pixel short: (0, 0, 319, 199) then (1, 1, 318, 198)")
    _rect(t, 0, 0, 319, 199, 0x44, "(0, 0, 319, 199): the last column and last row keep 0x42")
    _rect(t, 1, 1, 318, 198, 0x43, "(1, 1, 318, 198): a one pixel frame of 0x44 stays at column 0 and row 0")
    _show(t, "frame", "0x43 inside; 0x44 in column 0 and row 0; 0x42 in column 319 and row 199")
    return t


def images():
    return [inside_image(), clip_image(), full_image()]
