"""D01 LEVEL (data at 0xA300): the game maze, 592 bytes = START_X, START_Y, START_ANGLE, CRYSTALS_TOTAL (four dwords)
and 576 map bytes row by row (DESIGN.md section 9, LEVEL).

Before anything runs, precheck() reads src/D01.hex as plain bytes (counting only, no x86 is involved: the file is
data) and checks it three ways: (1) the model accepts tests/level/game.txt (tools/model/level.py check_level: every
map byte 0-6, the outer ring holds only 1-4 or the gate, exactly 7 crystals and 1 gate, the start is the centre of
an empty cell, every crystal and the gate are reachable); (2) the file has exactly 592 bytes; (3) every byte equals
model.level.level_bytes of tests/level/game.txt, and the problems are named in words (header field, map cell x y).
Then image 'level' boots a test image with D01 in its slot and dumps 0xA300-0xA54F (header, then each of the 24 map
rows) and the 16 bytes after it, which the build tool pads with CC; the dumps are compared with the same bytes.
"""
import os
import struct

import layout
from model import level as lv
from model.testrun import TestImage, parse_hex_text

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
GAME = os.path.join(ROOT, "tests", "level", "game.txt")
ADDR = layout.TABLES["LEVEL"]
SIZE = 16 + lv.CELLS


def game_level():
    with open(GAME, "r", encoding="utf-8") as f:
        return lv.parse_level(f.read())


def _fx(v):
    return "%d.%s" % (v >> 16, ("%05d" % ((v & 0xFFFF) * 100000 // 65536)).rstrip("0") or "0")


def precheck(path):
    """Problems (a list of sentences) with the game level and with src/D01.hex; empty when everything is right."""
    problems = []
    try:
        level = game_level()
    except (OSError, lv.LevelParseError) as e:
        return ["tests/level/game.txt cannot be read: %s" % e]
    for p in lv.check_level(level):
        problems.append("tests/level/game.txt breaks the level rules: %s" % p)
    want = lv.level_bytes(level)
    try:
        with open(path, "r", encoding="ascii") as f:
            got = parse_hex_text(f.read(), path)
    except Exception as e:  # a lint problem or a missing file: tools/test lints first, this is only a safety net
        return problems + ["%s cannot be read: %s" % (os.path.basename(path), e)]
    name = os.path.basename(path)
    if len(got) != SIZE:
        problems.append("%s has %d bytes, the level has %d (16 header bytes + 576 map bytes)" % (name, len(got), SIZE))
    head_names = ("START_X", "START_Y", "START_ANGLE", "CRYSTALS_TOTAL")
    for i, hn in enumerate(head_names):
        w = struct.unpack_from("<I", want, 4 * i)[0]
        if len(got) >= 4 * i + 4:
            g = struct.unpack_from("<I", got, 4 * i)[0]
            if g != w:
                if hn.startswith("START_") and hn[-1] in "XY":
                    problems.append("%s: %s (offset %d) is 0x%08X (%s cells), the level says 0x%08X (%s cells)" % (
                        name, hn, 4 * i, g, _fx(g), w, _fx(w)))
                else:
                    problems.append("%s: %s (offset %d) is %d, the level says %d" % (name, hn, 4 * i, g, w))
        else:
            problems.append("%s ends before %s (offset %d)" % (name, hn, 4 * i))
    bad = 0
    for k in range(lv.CELLS):
        o = 16 + k
        if o >= len(got):
            problems.append("%s ends at offset %d: the map cell (%d, %d) and all after it are missing" % (
                name, len(got), k % 24, k // 24))
            break
        if got[o] != want[o]:
            bad += 1
            if bad <= 8:
                problems.append("%s: map cell (x %d, y %d), offset %d, is %d, the level says %d" % (
                    name, k % 24, k // 24, o, got[o], want[o]))
    if bad > 8:
        problems.append("... and %d more map cells differ" % (bad - 8))
    return problems


def images():
    level = game_level()
    data = lv.level_bytes(level)
    t = TestImage("level", "D01 in its slot: 0xA300-0xA54F equals the bytes of tests/level/game.txt (header and 24 map "
                  "rows), and the build tool's CC padding follows", parts=("D01",))
    t.expect_bytes(ADDR, data)
    t.case("the header: START_X, START_Y, START_ANGLE, CRYSTALS_TOTAL")
    t.dump(ADDR, 16, label="LEVEL header (start 5.5, 21.5; angle 0; 7 crystals)")
    t.case("the map, row by row (cell value 0 empty, 1-4 walls, 5 crystal, 6 gate)")
    for y in range(24):
        t.dump(ADDR + 16 + 24 * y, 24, label="map row %d" % y)
    t.case("the padding after the level")
    t.dump(ADDR + SIZE, 16, label="the 16 bytes after the level are CC")
    return [t]
