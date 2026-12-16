"""M13 TEX_WOOD (texture 3, wood): 64 x 64 texels at 0x33000, texel (u, v) at + v * 64 + u.

DESIGN.md section 9: gap if (u & 15) = 0; texel = gap ? 70 : 80 + (((u & 15) * 5 + (u >> 4) * 3 + (v >> 3)) & 7)
(common noise n = (u * 7 + v * 13 + ((u * v) >> 3)) & 7).

The whole texture is dumped (4,096 bytes, every texel in every branch of the formula) together with 64 guard bytes on
each side, after the area was spoiled with a sentinel, so a texel the module does not write, a texel written to the
wrong place and a write outside the texture all show. A second call after a different sentinel shows that nothing
depends on the old contents. The model's texture comes from DESIGN.md, never from the module.
"""
import layout
from model.testrun import TestImage

BASE = layout.TABLES["TEX_ADDR"][3]
SIZE = 64 * 64
GUARD = 64


def _spoil(t, byte):
    t.fill(BASE - GUARD, byte, GUARD + SIZE + GUARD, note="texture 3 and 64 guard bytes each side")


def _dump(t, why):
    t.dump(BASE - GUARD, GUARD, label=why + ": the 64 bytes before the texture are untouched")
    t.dump(BASE, SIZE, label=why + ": texture 3, 64 rows of 64 texels")
    t.dump(BASE + SIZE, GUARD, label=why + ": the 64 bytes after the texture are untouched")


def images():
    t = TestImage("texture", "M13 fills texture 3 (wood) exactly and writes nothing around it",
                  parts=("M13",))
    t.case("area spoiled with 0xA5, then TEX_WOOD")
    _spoil(t, 0xA5)
    t.call("M13", note="TEX_WOOD")
    _dump(t, "first call")
    t.case("area spoiled with 0x00, then TEX_WOOD again")
    _spoil(t, 0x00)
    t.call("M13", note="TEX_WOOD, second call")
    _dump(t, "second call")
    return [t]
