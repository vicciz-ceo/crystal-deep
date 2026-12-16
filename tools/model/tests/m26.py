"""LEVEL_INIT (M26): copy the 576 map bytes from LEVEL + 16 to MAP; POS_X, POS_Y, ANGLE and CRYSTALS_TOTAL from the
LEVEL header; CRYSTALS = 0, GATE_OPEN = 0, SHOW_MAP = 1. Nothing else changes (STATE in particular).

D01 is not needed: each image puts a level made by tools/model (model.level) in D01's slot (substitute), never the game
level. Before the call the outputs hold junk, MAP is filled with 0x77 (with 16 guard bytes each side), and every other
global from FRAME to RECT_H holds 0x5A5A5A5A (STATE holds 2); afterwards MAP with its guards and all those globals are
dumped and compared with the model. Each image then runs LEVEL_INIT a second time after a game was "played" (crystals
mined, gate open, map hidden, player moved, cells cleared): everything is reset again.
Image 'seed11' / 'seed12': random small mazes (different start, angle, wall textures). Image 'pattern': a map in which
every cell differs from its neighbours (values 0-6 in a diagonal pattern: a copy that repeats a row or skips a cell
shows), start in the north-east corner room, angle 1023 and CRYSTALS_TOTAL = 3 (the header is copied, not assumed).
"""
import layout
from model import level as lv
from model.testrun import TestImage, hex_text

G = layout.GLOBAL_ADDR
T = layout.TABLES
MAP, MAP_SIZE = T["MAP"], T["MAP_SIZE"]
LO, HI = G["FRAME"], G["BOOT_DRIVE"]
GUARD = 16


def _pattern_level():
    cells = [(x * 5 + y * 3 + (x * y) % 4) % 7 for y in range(24) for x in range(24)]
    return lv.Level((22 << 16) + 0x8000, (1 << 16) + 0x8000, 1023, 3, cells)


def _image(name, about, level):
    t = TestImage(name, about, parts=("M26",), substitute={"D01": hex_text(lv.level_bytes(level))})
    t.case("before: junk in the outputs, MAP spoiled with 0x77, the other globals 0x5A")
    t.fill(LO, 0x5A, HI - LO, note="FRAME .. RECT_H")
    t.fill(MAP - GUARD, 0x77, GUARD + MAP_SIZE + GUARD, note="MAP and 16 guard bytes each side")
    t.set_global("STATE", 2)
    t.set_global("CRYSTALS", 99)
    t.set_global("CRYSTALS_TOTAL", 0x1234)
    t.set_global("GATE_OPEN", 1)
    t.set_global("SHOW_MAP", 0)
    t.set_global("POS_X", 0x00777777)
    t.set_global("POS_Y", 0x00888888)
    t.set_global("ANGLE", 0x555)
    t.case("LEVEL_INIT on a fresh start")
    t.call("M26", note="LEVEL_INIT")
    t.dump(MAP - GUARD, GUARD + MAP_SIZE + GUARD, label="MAP (576 bytes) and its guards after LEVEL_INIT")
    t.dump(LO, HI - LO, label="FRAME .. RECT_H after LEVEL_INIT (STATE still 2)")
    t.case("LEVEL_INIT again after a game was played: crystals mined, gate open, map hidden, player moved")
    t.fill(MAP, 0x00, 100, note="cells cleared (mined)")
    t.fill(MAP + 300, 0x06, 8, note="cells changed")
    t.set_global("CRYSTALS", 7)
    t.set_global("CRYSTALS_TOTAL", 7)
    t.set_global("GATE_OPEN", 1)
    t.set_global("SHOW_MAP", 0)
    t.set_global("STATE", 1)
    t.set_global("POS_X", 0x00123456)
    t.set_global("POS_Y", 0x00654321)
    t.set_global("ANGLE", 77)
    t.set_global("SOUND_LEFT", 5)
    t.call("M26", note="LEVEL_INIT (second call)")
    t.dump(MAP - GUARD, GUARD + MAP_SIZE + GUARD, label="MAP and its guards after the second LEVEL_INIT")
    t.dump(LO, HI - LO, label="FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept)")
    return t


def images():
    return [_image("seed11", "LEVEL_INIT with the model's test level, seed 11", lv.test_level(11)),
            _image("seed12", "LEVEL_INIT with the model's test level, seed 12", lv.test_level(12)),
            _image("pattern", "LEVEL_INIT with a pattern map, start in the north-east, angle 1023, total 3",
                   _pattern_level())]
