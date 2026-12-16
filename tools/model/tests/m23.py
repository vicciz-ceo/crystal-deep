"""CAMERA (M23): ANGLE is masked back into 0-1023 and stored, DIR comes from SIN, PLANE is 0.66 x the right-hand
perpendicular of DIR (DESIGN.md section 9).

Images: 'wrap' (the required wrap cases, quadrant edges, values with high bits, the globals CAMERA must not touch) and
'sweep0' ... 'sweep9', which together run every angle 0-1023 once (the title screen turns the camera one step at a
time, MOVE turns it 8 steps at a time). SIN is made by MATH and dumped first (preflight).
"""
import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
SIN = layout.TABLES["SIN"]
SIN_SIZE = layout.TABLES["SIN_SIZE"]
GARBAGE = 0xA5A5A5A5
PER_IMAGE = 103


def _begin(t):
    t.case("MATH makes SIN; it must be right before CAMERA is judged (preflight)")
    t.call("M06", note="MATH")
    t.dump(SIN, SIN_SIZE, label="preflight:M06")
    t.case("the outputs start as garbage, so a module that forgets one of them shows")
    for name in ("DIR_X", "DIR_Y", "PLANE_X", "PLANE_Y"):
        t.set_global(name, GARBAGE)


def _angle(t, value, note):
    t.set_global("ANGLE", value)
    t.call("M23", note=note)
    t.dump_globals("ANGLE", "PLANE_Y", label="CAMERA outputs for " + note)


def _wrap_image():
    t = TestImage("wrap", "CAMERA with ANGLE outside 0-1023 (negative, 1024 and more, high bits), the quadrant "
                  "edges, and the globals it must not touch", parts=("M06",))
    _begin(t)
    t.case("required: ANGLE = -8, 1024 and 1031 give the DIR of 1016, 0 and 7")
    _angle(t, 0xFFFFFFF8, "ANGLE = -8 (DIR of 1016)")
    _angle(t, 1024, "ANGLE = 1024 (DIR of 0)")
    _angle(t, 1031, "ANGLE = 1031 (DIR of 7)")
    t.case("negative angles and exact multiples of the circle (the mask must act on the whole dword)")
    for v, why in ((0xFFFFFFFF, "-1"), (0xFFFFFC00, "-1024"), (0xFFFFFC01, "-1023"), (0xFFFFFB00, "-1280"),
                   (0xFFFFFFC0, "-64"), (0xFFFF0000, "-65536"), (0xFFFF0003, "-65533"), (0x80000000, "-2^31"),
                   (0x80000001, "-2^31+1")):
        _angle(t, v, "ANGLE = %s (0x%08X)" % (why, v))
    t.case("angles of 1024 and more, 16-bit and 32-bit overflow of the mask")
    for v in (2047, 2048, 2049, 4095, 0x0000FFFF, 0x00010000, 0x00010005, 0x00012345, 0x7FFFFFFF, 0x12345678,
              0x00FF0100, 0x40000100):
        _angle(t, v, "ANGLE = 0x%08X" % v)
    t.case("the quadrant edges and their neighbours: where (ANGLE + 256) wraps and where DIR changes sign")
    for v in (0, 1, 255, 256, 257, 511, 512, 513, 767, 768, 769, 1022, 1023):
        _angle(t, v, "ANGLE = %d" % v)
    t.case("angles 8 apart around the wrap, as MOVE produces them")
    for v in (8, 16, 1008, 1016, 1020, 1000, 4, 1019):
        _angle(t, v, "ANGLE = %d" % v)
    t.case("CAMERA must not touch any other global, the key tables or the SIN table")
    t.dump_globals("FRAME", "POS_Y", label="globals before ANGLE are unchanged")
    t.dump_globals("COL", "BOOT_DRIVE", label="globals after PLANE_Y are unchanged")
    t.dump(layout.GLOBAL_ADDR["KEYS"], 256, label="KEYS and KEYS_HIT are unchanged")
    t.dump(SIN, SIN_SIZE, label="SIN is unchanged")
    return t


def _sweep_image(k, first, last):
    t = TestImage("sweep%d" % k, "CAMERA for every angle %d-%d (DIR and PLANE compared exactly with the model)" % (
        first, last), parts=("M06",))
    _begin(t)
    t.case("angles %d-%d" % (first, last))
    for a in range(first, last + 1):
        _angle(t, a, "ANGLE = %d" % a)
    return t


def images():
    out = [_wrap_image()]
    first, k = 0, 0
    while first < 1024:
        last = min(1023, first + PER_IMAGE - 1)
        out.append(_sweep_image(k, first, last))
        first, k = last + 1, k + 1
    return out
