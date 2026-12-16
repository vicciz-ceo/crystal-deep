"""BACKGROUND (M18): the ceiling and the floor in BACKBUF.

Rows y = 0-99 are colour 196 + ((99 - y) >> 3) (hue 6, darker towards the horizon), rows y = 100-199 are colour
3 + ((y - 100) >> 3) (hue 0, lighter towards the bottom); every pixel of a row has its row's colour.
BACKBUF is filled with a sentinel first; IDPAL, BLIT and a screenshot give the exact index of all 64,000 pixels
(so every row, every pixel, the step every 8 rows and the seam at y = 99/100 are checked). 64 bytes before and
after BACKBUF are dumped to show that nothing is written outside. Image 'twice' calls BACKGROUND again after the
whole frame was painted with another colour, and once more after a column of wall-like pixels was drawn:
BACKGROUND has to repaint everything (RENDER_FRAME relies on it).
"""
import layout
from model.testrun import TestImage

T = layout.TABLES
BACKBUF, SIZE = T["BACKBUF"], T["BACKBUF_SIZE"]
GUARD = 64


def _spoil(t, byte):
    t.fill(BACKBUF - GUARD, byte, GUARD + SIZE + GUARD, note="BACKBUF and 64 guard bytes each side")


def _guards(t, why):
    t.dump(BACKBUF - GUARD, GUARD, label=why + ": the 64 bytes before BACKBUF are untouched")
    t.dump(BACKBUF + SIZE, GUARD, label=why + ": the 64 bytes after BACKBUF are untouched")


def images():
    a = TestImage("once", "BACKGROUND paints ceiling and floor rows exactly (exact palette indices on the screenshot)",
                  parts=("M18",))
    a.case("BACKBUF spoiled with 0xA5, then BACKGROUND")
    _spoil(a, 0xA5)
    a.call("M18", note="BACKGROUND")
    a.idpal()
    a.blit()
    a.sync(screenshot="background", note="ceiling colours 196-208, floor colours 3-15")
    _guards(a, "after BACKGROUND")

    b = TestImage("twice", "BACKGROUND repaints a frame that already holds other pixels", parts=("M18",))
    b.case("BACKBUF all 0xFF, then BACKGROUND")
    _spoil(b, 0xFF)
    b.call("M18", note="BACKGROUND over 0xFF")
    b.idpal()
    b.blit()
    b.sync(screenshot="over_ff", note="no 0xFF pixel survives")
    b.case("a few 'wall' columns and a patch drawn over the background, then BACKGROUND again")
    b.fill(BACKBUF + 320 * 20 + 100, 0x2A, 40)
    b.fill(BACKBUF + 320 * 99, 0x3C, 640, note="the seam rows 99 and 100")
    b.fill(BACKBUF + 320 * 199 + 300, 0x3D, 20, note="end of the last row")
    b.fill(BACKBUF, 0x3E, 4, note="start of the first row")
    b.call("M18", note="BACKGROUND again")
    b.blit()
    b.sync(screenshot="repainted", note="the same picture as before: the old pixels are gone")
    _guards(b, "after the second BACKGROUND")
    return [a, b]
