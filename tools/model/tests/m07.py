"""SHADE (M07): the 32 x 256 shade table at 0x10000, SHADE[l * 256 + c] = (c & 0xE0) | max(0, (c & 31) - l).

The table is filled with a sentinel first; all 8,192 bytes are dumped and compared with the model (every level, every
colour: both branches of max(0, ...) and the hue bits), together with 64 guard bytes on each side that SHADE must
not write. A second call after spoiling the table with another sentinel shows that nothing depends on old contents.
"""
import layout
from model.testrun import TestImage

T = layout.TABLES
SHADE, SIZE = T["SHADE"], T["SHADE_SIZE"]
GUARD = 64


def _spoil(t, byte):
    t.fill(SHADE - GUARD, byte, GUARD + SIZE + GUARD, note="SHADE table and 64 guard bytes each side")


def _dump(t, why):
    t.dump(SHADE - GUARD, GUARD, label=why + ": the 64 bytes before the table are untouched")
    t.dump(SHADE, SIZE, label=why + ": SHADE[0..8191] (level * 256 + colour)")
    t.dump(SHADE + SIZE, GUARD, label=why + ": the 64 bytes after the table are untouched")


def images():
    t = TestImage("table", "SHADE writes the whole 8 KB table exactly and nothing around it; a second call "
                  "after spoiling the table gives the same result", parts=("M07",))
    t.case("table spoiled with 0xA5, then SHADE")
    _spoil(t, 0xA5)
    t.call("M07", note="SHADE")
    _dump(t, "first call")
    t.case("table spoiled with 0x00, then SHADE again")
    _spoil(t, 0x00)
    t.call("M07", note="SHADE, second call")
    _dump(t, "second call")
    return [t]
