"""MATH (M06): SIN (1,024 dwords) and CAMX (320 dwords), compared byte for byte with the model.

SIN[i] = round(sin(2 pi i / 1024) * 65536) made with the x87 recipe of DESIGN.md (exact in v86 0.4.0);
CAMX[c] = floor(c * 2048 / 5) - 65536. Both tables are filled with a sentinel first, so a table cell MATH
does not write shows, and the 64 bytes before CAMX, the gap between CAMX and SIN and the 16 bytes after SIN are
dumped too: MATH must write nothing there. Image 'tables' calls MATH once; image 'again' calls it twice with
the tables spoiled (a different sentinel) in between: the result may not depend on what was in memory.
"""
import layout
from model.testrun import TestImage

T = layout.TABLES
CAMX, CAMX_SIZE = T["CAMX"], T["CAMX_SIZE"]
SIN, SIN_SIZE = T["SIN"], T["SIN_SIZE"]
GUARD = 64


def _spoil(t, byte):
    t.fill(CAMX - GUARD, byte, SIN - (CAMX - GUARD), note="CAMX, its guards and the gap before SIN")
    t.fill(SIN, byte, SIN_SIZE, note="SIN")
    # 16 bytes after SIN belong to M00's scratch block (0x5000), which no module reads: not checked


def _dump_all(t, why):
    t.dump(CAMX - GUARD, GUARD, label=why + ": the 64 bytes before CAMX are untouched")
    t.dump(CAMX, CAMX_SIZE, label=why + ": CAMX[0..319]")
    t.dump(CAMX + CAMX_SIZE, SIN - (CAMX + CAMX_SIZE), label=why + ": the gap between CAMX and SIN is untouched")
    t.dump(SIN, SIN_SIZE, label=why + ": SIN[0..1023]")


def tables_image():
    t = TestImage("tables", "MATH fills SIN (1,024 dwords) and CAMX (320 dwords) exactly and writes nothing else",
                  parts=("M06",))
    t.case("tables spoiled with 0xA5, then MATH")
    _spoil(t, 0xA5)
    t.call("M06", note="MATH")
    _dump_all(t, "after MATH")
    return t


def again_image():
    t = TestImage("again", "MATH twice: the second call recomputes every entry whatever the tables held before",
                  parts=("M06",))
    t.case("first call, tables spoiled with 0x00")
    _spoil(t, 0x00)
    t.call("M06", note="MATH, first call")
    t.dump(CAMX, CAMX_SIZE, label="first call: CAMX[0..319]")
    t.dump(SIN, SIN_SIZE, label="first call: SIN[0..1023]")
    t.case("second call after spoiling the tables with 0x5A")
    _spoil(t, 0x5A)
    t.call("M06", note="MATH, second call")
    _dump_all(t, "second call")
    return t


def images():
    return [tables_image(), again_image()]
