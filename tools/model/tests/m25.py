"""MINE (M25): TOUCH(EAX = cell index) mines a crystal, opens the gate, or lets the player through it (DESIGN.md
section 9). TOUCH calls SOUND.BEEP, so SOUND (M31) is in the image; the map is a fixture COPYed to MAP.

After every TOUCH: FRAME .. SOUND_LEFT (STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT) and the three map
bytes around the cell are dumped, and a SYNC closes the interval, so the speaker events (BEEP(1356, 6) for a mined
crystal, BEEP(2712, 30) for the gate opening, BEEP(1140, 20) for the escape, nothing otherwise) are checked per case.
Each case in 'values' has its own cell and sets STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP and SOUND_LEFT with
one COPY (SOUND_LEFT starts at 0x33 so a clear shows).

Images:
  values    every cell value 0-6 with the gate open and sealed, a crystal with CRYSTALS + 1 below, at and above
            CRYSTALS_TOTAL (the gate opens only when equal), totals 0, 1, 7, 100, the gate with STATE 0, 1, 2
  index     crystals and gates at indices 0, 1, 22-25, row ends, the centre, 573-575 (the index is added to MAP as a byte)
  sequence  the game's order: touch walls, the sealed gate, seven crystals in turn (the seventh opens the gate), the
            gate, a mined cell again, the gate again
"""
import struct

import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
MAP = layout.TABLES["MAP"]
STATE_BLOCK = G["STATE"]            # STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT: 24 bytes


def base_map():
    return bytearray(1 + ((x * 3 + y * 5) % 4) for y in range(24) for x in range(24))


def touch(t, index, note):
    t.call("M25", index, note=note)
    t.dump_globals("FRAME", "SOUND_LEFT", label="after %s" % note)
    t.dump(MAP + index - 1, 3, label="map cells around index %d after %s" % (index, note))
    t.sync(note="speaker events of: " + note)


def _tail(t):
    t.case("MINE must not change any other map cell or global")
    t.dump(MAP, 576, label="the whole map")
    t.dump_globals("FRAME", "BOOT_DRIVE", label="all globals")


def values_image():
    cases = []     # (cell value, state, crystals, total, gate_open, why)
    for v in range(5):
        for go in (0, 1):
            cases.append((v, 1, 3, 7, go, "cell value %d with GATE_OPEN = %d: nothing happens" % (v, go)))
    for cr, tot, go, why in ((0, 7, 0, "the first crystal of 7"), (5, 7, 0, "crystal 6 of 7: no gate yet"),
                             (6, 7, 0, "the last crystal of 7: the gate opens (second beep)"),
                             (7, 7, 1, "an eighth crystal after the seventh: CRYSTALS 8 is not equal to 7, GATE_OPEN stays 1"),
                             (7, 7, 0, "CRYSTALS already 7 with the gate closed: 8 is not equal to 7, no gate"),
                             (8, 7, 0, "CRYSTALS above the total"), (0, 1, 0, "a one-crystal level: the first opens the gate"),
                             (99, 100, 0, "crystal 100 of 100 (two-digit counts)"),
                             (0, 0, 0, "CRYSTALS_TOTAL 0: 1 is not equal to 0"),
                             (6, 7, 1, "the gate already open, the last crystal: GATE_OPEN stays 1, both beeps"),
                             (0xFFFE, 0xFFFF, 0, "crystal 65535 of 65535"),
                             (2, 7, 0, "crystal 3 of 7"), (3, 7, 0, "crystal 4 of 7"), (4, 7, 0, "crystal 5 of 7")):
        cases.append((5, 1, cr, tot, go, "crystal with CRYSTALS = %d, total %d, GATE_OPEN = %d: %s" % (cr, tot, go, why)))
    for st in (1, 0, 2):
        cases.append((6, st, 7, 7, 1, "the open gate with STATE = %d: STATE becomes 2, BEEP(1140, 20)" % st))
    cases.append((6, 1, 7, 7, 0, "the sealed gate with all crystals mined but GATE_OPEN = 0: nothing"))
    cases.append((6, 1, 0, 7, 0, "the sealed gate: nothing"))
    cases.append((6, 1, 3, 7, 1, "the open gate with CRYSTALS 3: the gate decides, not the count"))
    cases.append((6, 0, 7, 7, 0, "the sealed gate with STATE 0: nothing"))
    mapb = base_map()
    for i, c in enumerate(cases):
        mapb[100 + 3 * i] = c[0]
    t = TestImage("values", "MINE.TOUCH for every cell value: crystals at the edges of the equal test, the gate open "
                  "and sealed, with the speaker events of each case", parts=("M31",))
    m_at = t.put(bytes(mapb))
    rec_at = t.put(b"".join(struct.pack("<6I", st, cr, tot, go, 1, 0x33) for (_v, st, cr, tot, go, _w) in cases))
    t.case("the map goes to MAP")
    t.copy(MAP, m_at, 576)
    for i, (v, st, cr, tot, go, why) in enumerate(cases):
        t.case(why)
        t.copy(STATE_BLOCK, rec_at + 24 * i, 24)
        touch(t, 100 + 3 * i, "TOUCH(index %d), %s" % (100 + 3 * i, why))
    _tail(t)
    return t


def index_image():
    crystal_idx = [0, 1, 22, 23, 24, 25, 47, 48, 95, 96, 143, 144, 191, 192, 239, 240, 287, 288, 335, 336, 383, 384,
                   431, 432, 479, 480, 527, 528, 550, 551, 552, 573, 574, 575]
    gate_idx = [2, 21, 300, 301, 555, 570]
    mapb = base_map()
    for i in crystal_idx:
        mapb[i] = 5
    for i in gate_idx:
        mapb[i] = 6
    t = TestImage("index", "MINE.TOUCH at 40 different cell indices from 0 to 575: crystals mined (CRYSTALS counts "
                  "up to 34, total 100) and open-gate cells touched", parts=("M31",))
    m_at = t.put(bytes(mapb))
    t.case("the map goes to MAP; CRYSTALS_TOTAL 100, nothing mined yet")
    t.copy(MAP, m_at, 576)
    t.set_global("CRYSTALS", 0)
    t.set_global("CRYSTALS_TOTAL", 100)
    t.set_global("GATE_OPEN", 0)
    t.set_global("STATE", 1)
    t.set_global("SOUND_LEFT", 0)
    t.case("crystals at the first and last cells and at row ends")
    for i in crystal_idx:
        touch(t, i, "TOUCH(index %d), a crystal" % i)
    t.case("the sealed gate at indices 2, 21, 300, 301, 555, 570: nothing (GATE_OPEN = 0)")
    for i in gate_idx[:2]:
        touch(t, i, "TOUCH(index %d), a sealed gate" % i)
    t.case("the open gate at 6 indices: STATE becomes 2 each time (reset to 1 before the next)")
    t.set_global("GATE_OPEN", 1)
    for i in gate_idx:
        t.set_global("STATE", 1)
        touch(t, i, "TOUCH(index %d), an open gate" % i)
    _tail(t)
    return t


def sequence_image():
    mapb = base_map()
    walls, crystals, gate = (60, 61, 62), (130, 154, 178, 202, 226, 250, 274), 300
    for i in crystals:
        mapb[i] = 5
    mapb[gate] = 6
    mapb[59] = 0
    t = TestImage("sequence", "MINE.TOUCH in the order of the game: walls, the sealed gate, seven crystals (the "
                  "seventh opens the gate), the gate, a mined cell again", parts=("M31",))
    m_at = t.put(bytes(mapb))
    t.case("a new game: 7 crystals in the level, gate sealed, STATE 1")
    t.copy(MAP, m_at, 576)
    for name, v in (("CRYSTALS", 0), ("CRYSTALS_TOTAL", 7), ("GATE_OPEN", 0), ("STATE", 1), ("SOUND_LEFT", 0),
                    ("SHOW_MAP", 1)):
        t.set_global(name, v)
    t.case("touching walls, empty space and the sealed gate changes nothing")
    for i in (59, 60, 61, 62, gate):
        touch(t, i, "TOUCH(index %d), wall or sealed gate or empty" % i)
    t.case("the crystals one after the other")
    for n, i in enumerate(crystals, 1):
        touch(t, i, "TOUCH(index %d), crystal number %d" % (i, n))
    t.case("the gate opens at the seventh; now the gate ends the game")
    touch(t, gate, "TOUCH(index %d), the open gate" % gate)
    t.case("a mined cell again, the gate again after the escape")
    touch(t, crystals[0], "TOUCH(index %d), a cell mined earlier" % crystals[0])
    touch(t, gate, "TOUCH(index %d), the gate a second time" % gate)
    t.set_global("STATE", 0)
    touch(t, gate, "TOUCH(index %d), the gate with STATE set back to 0" % gate)
    _tail(t)
    return t


def images():
    return [values_image(), index_image(), sequence_image()]
