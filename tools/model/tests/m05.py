"""PALETTE (M05): all 256 DAC entries. The only module test that compares real colours.

Every one of the 256 palette indices is on the screen (a 256-byte row 0..255 is copied from the fixture area over
and over through BACKBUF, so the stripes shift by 64 indices on each 320-pixel row), BLIT shows it, and the
screenshot is compared through the model's DAC (6-bit value v shows as (v << 2) | (v & 1) * 3). Image 'cold' calls
PALETTE straight after boot (the DAC still holds the BIOS palette of mode 13h, so every programmed entry has to
change); image 'bars' draws the 8 hues x 32 shades as large flat blocks, so that a wrong entry shows as a coloured
block in the report; image 'twice' calls PALETTE a second time after BACKBUF changed, to show it is repeatable.
The IDPAL palette cannot be used to prepare the DAC for PALETTE's own screenshot: the model keeps IDPAL in effect
for every later screenshot of the image (see notes_for_design).
"""
import layout
from model.testrun import TestImage

T = layout.TABLES
BACKBUF = T["BACKBUF"]
SIZE = T["BACKBUF_SIZE"]
FIX = layout.FIXTURE
SENT = 0xA5


def _row():
    return bytes(range(256))


def _stripes(t):
    """BACKBUF = 0, 1, ..., 255, 0, 1, ... for all 64,000 bytes (250 repeats), by doubling copies."""
    t.copy(BACKBUF, FIX, 256)
    n = 256
    while n * 2 <= SIZE:
        t.copy(BACKBUF + n, BACKBUF, n)
        n *= 2
    t.copy(BACKBUF + n, BACKBUF, SIZE - n)


def cold_image():
    t = TestImage("cold", "PALETTE right after boot: all 256 colours, compared through the model's DAC (real colours)",
                  parts=("M05",))
    t.put(_row(), FIX)
    t.case("diagonal stripes that contain every palette index many times")
    t.fill(BACKBUF, SENT, SIZE)
    _stripes(t)
    t.case("PALETTE, then show BACKBUF with BLIT")
    t.call("M05", note="PALETTE")
    t.blit()
    t.sync(screenshot="stripes", note="real colours: hue = index >> 5, shade = index & 31")
    return t


def bars_image():
    t = TestImage("bars", "PALETTE: each hue as a row of 32 flat shades (8 hues x 32 shades, 8 x 25 pixel blocks)",
                  parts=("M05",))
    # fixture: for each hue one 256 byte row, 32 shades of 8 pixels each
    rows = b"".join(bytes(hue * 32 + shade for shade in range(32) for _ in range(8)) for hue in range(8))
    t.put(rows, FIX)
    t.case("blocks: colour c = hue * 32 + shade is an 8 x 25 pixel block at column (c & 31) * 8, row (c >> 5) * 25")
    t.fill(BACKBUF, 0, SIZE)
    for hue in range(8):
        base = BACKBUF + (hue * 25) * 320
        t.copy(base, FIX + hue * 256, 256, note="hue %d: one pixel row" % hue)
        t.copy(base + 320, base, 256)
        t.copy(base + 640, base, 640 - 64)
        t.copy(base + 1280, base, 1280 - 64)
        t.copy(base + 2560, base, 2560 - 64)
        t.copy(base + 5120, base, 2880 - 64)
    t.call("M05", note="PALETTE")
    t.blit()
    t.sync(screenshot="bars", note="8 hue rows of 32 shades each")
    return t


def twice_image():
    t = TestImage("twice", "PALETTE called twice: the second call leaves the same colours (the DAC index restarts at 0)",
                  parts=("M05",))
    t.put(_row(), FIX)
    t.fill(BACKBUF, SENT, SIZE)
    _stripes(t)
    t.case("first PALETTE")
    t.call("M05", note="PALETTE, first call")
    t.blit()
    t.sync(screenshot="first", note="after the first call")
    t.case("second PALETTE after the picture changed (a band of colour 255 and 0)")
    t.fill(BACKBUF + 320 * 90, 255, 320 * 10)
    t.fill(BACKBUF + 320 * 100, 0, 320 * 10)
    t.call("M05", note="PALETTE, second call")
    t.blit()
    t.sync(screenshot="second", note="the same colours; the changed band shows colours 255 and 0")
    return t


def images():
    return [cold_image(), bars_image(), twice_image()]
