"""HUD_TITLE (M29): 'CRYSTAL DEEP' at (16, 40) scale 3 colour 159, 'PRESS ENTER' at (116, 120) scale 1 colour 255, 'ARROWS OR WASD, M = MAP' at (68, 140) scale 1 colour 16 (DESIGN.md section 9). It draws with TEXT (M10) and GLYPH (M08) and reads FONT_PTR (BOOT, dumped first).

Every case sets DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR and RECT_W / RECT_H to values that are wrong for the screen, so the
module has to set its own, fills BACKBUF with a sentinel colour (or a pattern of colours 64-127), calls the module, then IDPAL /
BLIT / SYNC with a screenshot of exact palette indices (every glyph pixel), and dumps all globals (RECT_W and RECT_H must be
unchanged; TXT_PTR and the final pen DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE are not compared: DESIGN.md pins the pixels, not the
draw order or the pen a HUD leaves behind). The globals the screen must not
change (STATE, CRYSTALS, GATE_OPEN, the keys) are in the dump too.

Images:
  screen   three calls with different wrong pens and sentinel colours, the second with other global values (the screen must not depend on them)
  pattern  the screen over a pattern background (only glyph pixels change), then again over the previous frame (idempotent)
"""
import layout
from model.testrun import TestImage

BACKBUF = layout.TABLES["BACKBUF"]
NAME_ = "M29"

PENS = (
    dict(DRAW_X=100, DRAW_Y=60, DRAW_COLOR=77, DRAW_SCALE=2, TXT_PTR=0x12345, RECT_W=11, RECT_H=5),
    dict(DRAW_X=0, DRAW_Y=0, DRAW_COLOR=0, DRAW_SCALE=0, TXT_PTR=0, RECT_W=0, RECT_H=0),
    dict(DRAW_X=0xFFFFFFF0, DRAW_Y=0x7FFFFFFF, DRAW_COLOR=255, DRAW_SCALE=4, TXT_PTR=0xFFFFFFFF, RECT_W=320, RECT_H=200),
)
SENTINELS = (0x55, 0x01, 0xFE)
GLOBALS_IN = (
    dict(),
    dict(CRYSTALS=7, CRYSTALS_TOTAL=7, GATE_OPEN=1, STATE=0, SHOW_MAP=1),
    dict(CRYSTALS=3, GATE_OPEN=0, STATE=0),
)


def _head(t):
    t.case("BOOT left FONT_PTR (TEXT and GLYPH read it): preflight")
    t.dump_globals("FONT_PTR", label="preflight:M00")
    t.idpal()


def _call(t, n, pen, others, why, sentinel=None, background=None):
    t.case("case %d: %s" % (n, why))
    if background is None:
        t.fill(BACKBUF, sentinel, 64000)
    else:
        background(t)
    for k, v in others.items():
        t.set_global(k, v)
    for k, v in pen.items():
        t.set_global(k, v)
    t.call(NAME_, note=why)
    t.blit()
    t.sync(screenshot="s%02d" % n)
    t.dump_globals("FRAME", "BOOT_DRIVE", label="globals after: " + why)


def screen_image():
    t = TestImage("screen", "HUD_TITLE drawn from three different wrong pens, sentinels and global values",
                  parts=("M08", "M10"))
    _head(t)
    for i in range(3):
        _call(t, i + 1, PENS[i], GLOBALS_IN[i], "wrong pen %d, sentinel colour %d" % (i + 1, SENTINELS[i]), sentinel=SENTINELS[i])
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
    t = TestImage("pattern", "HUD_TITLE over a pattern background, then drawn a second time over its own output",
                  parts=("M08", "M10"))
    _head(t)
    _call(t, 1, PENS[0], GLOBALS_IN[2], "over a pattern", background=_pattern)
    t.case("case 2: the same call again over the first result (nothing may change)")
    t.call(NAME_, note="second call, same frame")
    t.blit()
    t.sync(screenshot="s02")
    t.dump_globals("FRAME", "BOOT_DRIVE", label="globals after the second call")
    return t


def images():
    return [screen_image(), pattern_image()]
