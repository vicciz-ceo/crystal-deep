"""TEXT (M10): DRAW_STR draws the 0-terminated string at TXT_PTR with GLYPH, DRAW_NUM draws EAX in decimal (unsigned),
both leave DRAW_X just after the last character (DESIGN.md section 9).

Images: 'str' (DRAW_STR: every character 1-127, scales 1-4, clipping at all four edges, empty string, suffix of a
string, chained calls), 'num' (DRAW_NUM: every digit count 1-10, powers of ten and their neighbours, the unsigned
extremes, scales 1-4), 'chain' (the HUD pattern: string, number, string, number, drawn from DRAW_X as it was left).
Pixels: BACKBUF is filled with a sentinel colour, the text is drawn, then IDPAL, BLIT and a screenshot with exact
palette indices. GLYPH and FONT_PTR (BOOT) are inputs; FONT_PTR is dumped first (preflight).
"""
import struct

import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
BACKBUF = layout.TABLES["BACKBUF"]
SENTINEL = 0x55
GARBAGE = 0x9ABCDEF0
DRAW_BLOCK = G["DRAW_X"]            # DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR: 20 contiguous bytes


def _rec(x, y, color, scale, ptr=0):
    return struct.pack("<5I", x & 0xFFFFFFFF, y & 0xFFFFFFFF, color, scale, ptr)


class _Draw:
    """Helper around one image: DRAW_* records in the fixture area copied into the globals with one COPY."""

    def __init__(self, t):
        self.t = t

    def at(self, x, y, color, scale, ptr=0):
        a = self.t.put(_rec(x, y, color, scale, ptr), None)
        self.t.copy(DRAW_BLOCK, a, 20)

    def check(self, label):
        self.t.dump(DRAW_BLOCK, 20, label=label)


def _begin(t, sentinel_note="sentinel colour everywhere, so a stray pixel shows"):
    t.case("BOOT left FONT_PTR (GLYPH and TEXT read it): preflight")
    t.dump_globals("FONT_PTR", label="preflight:M00")
    t.case("IDPAL, then " + sentinel_note)
    t.idpal()
    t.fill(BACKBUF, SENTINEL, 64000)


def _finish_shot(t, name):
    t.blit()
    t.sync(screenshot=name)


def _string(t, text):
    return t.put(bytes(text) + b"\x00")


def str_image():
    t = TestImage("str", "DRAW_STR: all characters 1-127, scales 1-4, clipping at the four edges, empty string, "
                  "suffix, chained calls; pixels and DRAW_X after each call", parts=("M08",))
    d = _Draw(t)
    _begin(t)

    t.case("every character code 1-127 (in rows of 40, scale 1, colour 255)")
    codes = list(range(1, 128))
    rows = [codes[i:i + 40] for i in range(0, 127, 40)]
    for r, row in enumerate(rows):
        p = _string(t, row)
        d.at(0, 8 * r, 255, 1, p)
        t.call("M10.DRAW_STR", GARBAGE, GARBAGE, note="characters %d-%d" % (row[0], row[-1]))
        d.check("DRAW_X after %d characters" % len(row))

    t.case("scales 1-4 with different colours; DRAW_X moves 8 x scale per character")
    p = _string(t, b"Scale 1: ABC xyz 0123")
    d.at(4, 40, 200, 1, p)
    t.call("M10.DRAW_STR", note="scale 1")
    d.check("scale 1 (21 characters)")
    p = _string(t, b"Scale 2: GLYPH")
    d.at(4, 52, 201, 2, p)
    t.call("M10.DRAW_STR", note="scale 2")
    d.check("scale 2 (14 characters)")
    p = _string(t, b"Scale 3: TEXT")
    d.at(4, 72, 202, 3, p)
    t.call("M10.DRAW_STR", note="scale 3")
    d.check("scale 3 (13 characters)")
    p = _string(t, b"Hi 4!")
    d.at(4, 100, 203, 4, p)
    t.call("M10.DRAW_STR", note="scale 4")
    d.check("scale 4 (5 characters)")

    t.case("empty string: nothing is drawn and DRAW_X stays; a one-character string; a string of one space")
    p0 = _string(t, b"")
    d.at(50, 140, 255, 2, p0)
    t.call("M10.DRAW_STR", note="empty string")
    d.check("empty string: DRAW_X unchanged at 50")
    p = _string(t, b"Q")
    d.at(60, 140, 255, 2, p)
    t.call("M10.DRAW_STR", note="one character")
    d.check("one character: DRAW_X = 60 + 16")
    p = _string(t, b" ")
    d.at(100, 140, 255, 3, p)
    t.call("M10.DRAW_STR", note="one space")
    d.check("a space draws nothing but still advances DRAW_X")

    t.case("TXT_PTR in the middle of a string draws the rest; a second call continues at DRAW_X")
    p = _string(t, b"HEADTAIL")
    d.at(150, 140, 191, 1, p + 4)
    t.call("M10.DRAW_STR", note="suffix TAIL")
    d.check("suffix: DRAW_X = 150 + 32")
    t.set_global("TXT_PTR", p)
    t.call("M10.DRAW_STR", note="the whole string HEADTAIL from where DRAW_X was left")
    d.check("chained: DRAW_X = 150 + 32 + 64")
    _finish_shot(t, "text")

    t.case("clipping: text partly outside the screen on every side and an advance beyond 320 (signed DRAW_X, DRAW_Y)")
    t.fill(BACKBUF, SENTINEL, 64000)
    p = _string(t, b"RIGHT EDGE CUT")
    d.at(292, 4, 255, 1, p)
    t.call("M10.DRAW_STR", note="runs off the right edge")
    d.check("DRAW_X = 292 + 112 (beyond the screen)")
    p = _string(t, b"LEFT EDGE")
    d.at(-20, 20, 255, 1, p)
    t.call("M10.DRAW_STR", note="starts left of the screen (DRAW_X = -20)")
    d.check("DRAW_X = -20 + 72")
    p = _string(t, b"TOP")
    d.at(10, -5, 255, 2, p)
    t.call("M10.DRAW_STR", note="cut at the top (DRAW_Y = -5)")
    d.check("DRAW_X = 10 + 48")
    p = _string(t, b"BOTTOM")
    d.at(10, 194, 255, 2, p)
    t.call("M10.DRAW_STR", note="cut at the bottom (DRAW_Y = 194)")
    d.check("DRAW_X = 10 + 96")
    p = _string(t, b"corner")
    d.at(-11, -3, 200, 3, p)
    t.call("M10.DRAW_STR", note="cut at the top-left corner, scale 3")
    d.check("DRAW_X = -11 + 144")
    p = _string(t, b"WAY OFF")
    d.at(0x00020000, 50, 255, 1, p)
    t.call("M10.DRAW_STR", note="starts far to the right of the screen")
    d.check("DRAW_X = 0x20000 + 56")
    p = _string(t, b"UP")
    d.at(100, -100, 255, 4, p)
    t.call("M10.DRAW_STR", note="starts far above the screen")
    d.check("DRAW_X = 100 + 64")
    p = _string(t, b"TWICE")
    d.at(6, 100, 128, 1, p)
    t.call("M10.DRAW_STR", note="the same string twice, second time at the new DRAW_X")
    t.set_global("TXT_PTR", p)      # TXT_PTR after DRAW_STR is not specified (DESIGN.md section 9)
    t.call("M10.DRAW_STR", note="second call")
    d.check("DRAW_X = 6 + 80")
    _finish_shot(t, "clip")

    t.case("TEXT must not change any other global or the strings")
    t.dump_globals("FRAME", "PLANE_Y", label="globals before DRAW_X are unchanged")
    t.dump_globals("COL", "TEX_X", label="globals before DRAW_X are unchanged (COL .. TEX_X)")
    t.dump_globals("RECT_W", "BOOT_DRIVE", label="globals after TXT_PTR are unchanged")
    t.dump(layout.FIXTURE, 400, label="fixture strings are unchanged")
    return t


NUMBERS = [0, 1, 2, 5, 9, 10, 11, 19, 20, 99, 100, 101, 109, 110, 999, 1000, 1001, 4096, 9999, 10000, 10001,
           12345, 32767, 32768, 65535, 65536, 65537, 99999, 100000, 100001, 654321, 999999, 1000000, 1000001,
           9999999, 10000000, 12345678, 99999999, 100000000, 123456789, 999999999, 1000000000, 1000000001,
           1234567890, 2147483647, 2147483648, 2147483649, 3000000000, 4000000000, 4294967290, 4294967295,
           0x80000000 + 5, 0x7FFFFFFF - 1, 0xFFFF0000, 0x01000000, 0x00FFFFFF, 7, 70, 700, 7000, 70000]


def num_image():
    t = TestImage("num", "DRAW_NUM: every digit count 1-10, powers of ten and their neighbours, unsigned extremes "
                  "(0x80000000 and 0xFFFFFFFF), scales 1-4; pixels and DRAW_X after each call", parts=("M08",))
    d = _Draw(t)
    _begin(t)
    t.case("numbers at scale 1 on a grid of 4 columns (80 pixels each; 10 digits fill one column)")
    for i, n in enumerate(NUMBERS):
        x, y = 80 * (i % 4), 12 * (i // 4)
        d.at(x, y, 255 if (i // 4) % 2 == 0 else 200, 1)
        t.call("M10.DRAW_NUM", n, GARBAGE if i % 3 == 0 else 0, note="number %d" % n)
        d.check("DRAW_X after %d (%d digits)" % (n, len(str(n))))
    _finish_shot(t, "grid")

    t.case("scales 2, 3 and 4, colours, and the digit count that crosses the screen edge")
    t.fill(BACKBUF, SENTINEL, 64000)
    for n, x, y, color, scale in ((0, 4, 4, 255, 4), (7, 60, 4, 191, 4), (1234567890, 4, 40, 255, 2),
                                  (4294967295, 4, 60, 159, 3), (65536, 4, 100, 200, 4),
                                  (2147483648, 200, 130, 16, 2), (305419896, -30, 160, 255, 2),
                                  (99, 280, 180, 255, 2), (10, 150, 4, 255, 1)):
        d.at(x, y, color, scale)
        t.call("M10.DRAW_NUM", n, note="number %d at scale %d" % (n, scale))
        d.check("DRAW_X after %d at scale %d" % (n, scale))
    _finish_shot(t, "scales")

    t.case("TEXT must not change any other global")
    t.dump_globals("FRAME", "PLANE_Y", label="globals before DRAW_X are unchanged")
    t.dump_globals("COL", "TEX_X", label="globals before DRAW_X are unchanged (COL .. TEX_X)")
    t.dump_globals("RECT_W", "BOOT_DRIVE", label="globals after TXT_PTR are unchanged")
    return t


def chain_image():
    t = TestImage("chain", "the HUD pattern: DRAW_STR, DRAW_NUM, DRAW_STR, DRAW_NUM in one line, each continuing "
                  "at the DRAW_X the last call left, and DRAW_NUM followed by DRAW_STR", parts=("M08",))
    d = _Draw(t)
    _begin(t)
    label = _string(t, b"CRYSTALS ")
    slash = _string(t, b"/")
    word = _string(t, b" of ")
    t.case("CRYSTALS n/m for several n and m, as HUD_PLAY draws it")
    for i, (n, m, x, y, scale, color) in enumerate(((0, 7, 4, 190, 1, 255), (3, 7, 4, 170, 1, 255),
                                                    (7, 7, 4, 150, 1, 191), (10, 12, 4, 130, 1, 255),
                                                    (123, 4000, 4, 110, 1, 200), (5, 0, 4, 90, 2, 159),
                                                    (4294967295, 1, 0, 60, 1, 255))):
        d.at(x, y, color, scale, label)
        t.call("M10.DRAW_STR", note="CRYSTALS at scale %d" % scale)
        t.call("M10.DRAW_NUM", n, note="the number %d" % n)
        t.set_global("TXT_PTR", slash)
        t.call("M10.DRAW_STR", note="slash")
        t.call("M10.DRAW_NUM", m, note="the number %d" % m)
        d.check("DRAW_X at the end of 'CRYSTALS %d/%d'" % (n, m))
    t.case("number, string, number: DRAW_NUM leaves DRAW_X where the next DRAW_STR needs it")
    d.at(100, 20, 255, 2, word)
    t.call("M10.DRAW_NUM", 42, note="42")
    t.set_global("TXT_PTR", word)   # DRAW_NUM may change TXT_PTR (not specified)
    t.call("M10.DRAW_STR", note="' of '")
    t.call("M10.DRAW_NUM", 1000, note="1000")
    d.check("DRAW_X after '42 of 1000' (scale 2 from 100)")
    _finish_shot(t, "hud")
    t.case("TEXT must not change any other global")
    t.dump_globals("FRAME", "PLANE_Y", label="globals before DRAW_X are unchanged")
    t.dump_globals("COL", "TEX_X", label="globals before DRAW_X are unchanged (COL .. TEX_X)")
    t.dump_globals("RECT_W", "BOOT_DRIVE", label="globals after TXT_PTR are unchanged")
    return t


def images():
    return [str_image(), num_image(), chain_image()]
