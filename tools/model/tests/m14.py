"""M14 TEX_MOSS (texture 4, moss): 64 x 64 texels at 0x34000, texel (u, v) at + v * 64 + u.

DESIGN.md section 9: mortar as stone; texel = mortar ? 9 : (((u * 3 + v * 5 + (u & v)) & 15) < 6 ? 112 + n : 18 + n)
(common noise n = (u * 7 + v * 13 + ((u * v) >> 3)) & 7).

The whole texture is dumped (4,096 bytes, every texel in every branch of the formula) together with 64 guard bytes on
each side, after the area was spoiled with a sentinel, so a texel the module does not write, a texel written to the
wrong place and a write outside the texture all show. A second call after a different sentinel shows that nothing
depends on the old contents. The model's texture comes from DESIGN.md, never from the module.
"""
import layout
from model.testrun import TestImage

BASE = layout.TABLES["TEX_ADDR"][4]
SIZE = 64 * 64
GUARD = 64


def _spoil(t, byte):
    t.fill(BASE - GUARD, byte, GUARD + SIZE + GUARD, note="texture 4 and 64 guard bytes each side")


def _dump(t, why):
    t.dump(BASE - GUARD, GUARD, label=why + ": the 64 bytes before the texture are untouched")
    t.dump(BASE, SIZE, label=why + ": texture 4, 64 rows of 64 texels")
    t.dump(BASE + SIZE, GUARD, label=why + ": the 64 bytes after the texture are untouched")


def images():
    t = TestImage("texture", "M14 fills texture 4 (moss) exactly and writes nothing around it",
                  parts=("M14",))
    t.case("area spoiled with 0xA5, then TEX_MOSS")
    _spoil(t, 0xA5)
    t.call("M14", note="TEX_MOSS")
    _dump(t, "first call")
    t.case("area spoiled with 0x00, then TEX_MOSS again")
    _spoil(t, 0x00)
    t.call("M14", note="TEX_MOSS, second call")
    _dump(t, "second call")
    return [t]
