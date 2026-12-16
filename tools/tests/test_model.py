"""Tests of tools/model (run: python3 -m unittest discover -s tools/tests)."""
import math
import os
import random
import struct
import subprocess
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import layout  # noqa: E402
import verify_design as vd  # noqa: E402
from model import level as lv  # noqa: E402
from model import modules, rom  # noqa: E402
from model.machine import Machine, ModelError, boot_machine, s32v, u32  # noqa: E402
from model.modules import call  # noqa: E402

A = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF = T["BACKBUF"]
SC = layout.SCANCODES
TEX_MODULES = ["M11", "M12", "M13", "M14", "M15", "M16", "M17"]


def tables_machine(level=None):
    """A boot machine with every table the real program makes at start (MATH, SHADE, textures), and, if a
    level is given, LEVEL_INIT and CAMERA run on it."""
    m = boot_machine()
    for name in ["M06", "M07"] + TEX_MODULES:
        call(m, name)
    if level is not None:
        m.write(T["LEVEL"], lv.level_bytes(level))
        call(m, "M26")
        call(m, "M23")
    return m


def sample_level():
    hdr, cells = vd.make_sample_level()      # the level of verify_design.py's own checks
    return lv.Level(hdr["START_X"], hdr["START_Y"], hdr["START_ANGLE"], hdr["TOTAL"], cells), hdr, cells


def back_rows(m, y0=0, y1=200):
    return bytes(m.mem[BACKBUF + y0 * 320:BACKBUF + y1 * 320])


def expected_text(back, x, y, scale, color, s):
    """Independent rendering of a string from the font bytes; returns the x after the last character."""
    font = rom.font8x8()
    for ch in s:
        for r in range(8):
            row = font[ord(ch) * 8 + r]
            for k in range(8):
                if row & (0x80 >> k):
                    for dy in range(scale):
                        for dx in range(scale):
                            px, py = x + k * scale + dx, y + r * scale + dy
                            if 0 <= px < 320 and 0 <= py < 200:
                                back[py * 320 + px] = color
        x += 8 * scale
    return x


def set_draw(m, x, y, scale, color):
    m.setg("DRAW_X", x)
    m.setg("DRAW_Y", y)
    m.setg("DRAW_SCALE", scale)
    m.setg("DRAW_COLOR", color)


# --------------------------------------------------------------------------------------------------
class RomTests(unittest.TestCase):
    def test_vga_bios_matches_file(self):
        with open(rom.VGABIOS_BIN, "rb") as f:
            self.assertEqual(rom.vga_bios(), f.read())
        self.assertEqual(len(rom.vga_bios()), 35840)

    def test_font(self):
        f = rom.font8x8()
        self.assertEqual(len(f), 1024)
        self.assertEqual(f[:8], bytes(8))
        self.assertEqual(f[65 * 8:66 * 8].hex(), "3078cccc" "fccccc00")      # 'A'

    def test_default_palette(self):
        pal = rom.default_palette()
        self.assertEqual(len(pal), 256)
        self.assertEqual(pal[0], [0, 0, 0])
        self.assertEqual(pal[1], [0, 0, 42])
        self.assertEqual(pal[4], [42, 0, 0])
        self.assertEqual(pal[7], [42, 42, 42])
        self.assertEqual(pal[15], [63, 63, 63])
        greys = pal[16:32]
        self.assertTrue(all(r == g == b for r, g, b in greys))
        self.assertEqual([r for r, _, _ in greys], sorted(r for r, _, _ in greys))
        self.assertEqual(greys[0], [0, 0, 0])
        self.assertEqual(greys[15], [63, 63, 63])
        self.assertTrue(all(0 <= v <= 63 for e in pal for v in e))
        # it is the only 768-byte table in the ROM that starts with the 16 EGA colours and the grey ramp
        offset = rom.default_palette_offset()
        self.assertEqual(offset, 0x5F20)
        self.assertEqual(bytes(v for e in pal for v in e), rom.vga_bios()[offset:offset + 768])
        pal[4][0] = 0
        self.assertEqual(rom.default_palette()[4], [42, 0, 0])      # callers get copies

    def test_canvas_rgb(self):
        self.assertEqual(rom.canvas_rgb(0), 0)
        self.assertEqual(rom.canvas_rgb(63), 255)
        self.assertEqual(rom.canvas_rgb(1), 7)
        self.assertEqual(rom.canvas_rgb(2), 8)
        self.assertEqual(rom.canvas_rgb(42), 168)


class MachineTests(unittest.TestCase):
    def test_memory(self):
        m = Machine()
        self.assertEqual(len(m.mem), 0x100000)
        m.w32(0x1000, -1)
        self.assertEqual(m.r32(0x1000), 0xFFFFFFFF)
        self.assertEqual(m.s32(0x1000), -1)
        self.assertEqual(m.r16(0x1000), 0xFFFF)
        m.w8(0x1000, 0x1FF)
        self.assertEqual(m.r8(0x1000), 0xFF)
        m.w16(0x2000, 0x12345)
        self.assertEqual(m.read(0x2000, 2), b"\x45\x23")
        m.write(0x3000, b"\x01\x02\x03\x04")
        self.assertEqual(m.r32(0x3000), 0x04030201)
        with self.assertRaises(ModelError):
            m.r32(0xFFFFE)
        with self.assertRaises(ModelError):
            m.r8(-1)

    def test_globals(self):
        m = Machine()
        m.setg("POS_X", -5)
        self.assertEqual(m.g("POS_X"), 0xFFFFFFFB)
        self.assertEqual(m.gs("POS_X"), -5)
        m.setg("BOOT_DRIVE", 0x80)
        self.assertEqual(m.r8(0x109C), 0x80)
        self.assertEqual(m.g("BOOT_DRIVE"), 0x80)
        self.assertEqual(m.gs("BOOT_DRIVE"), -128)
        with self.assertRaises(ModelError):
            m.g("NOPE")
        with self.assertRaises(ModelError):
            m.g("KEYS")
        m.set_key(0x11)
        self.assertEqual((m.key_down(0x11), m.key_hit(0x11)), (1, 0))

    def test_boot_machine(self):
        image = bytes([0x55] * 18432)
        m = boot_machine(image)
        self.assertEqual(m.read(0x7C00, 18432), image)
        self.assertEqual(m.read(0xC0000, 35840), rom.vga_bios())
        self.assertEqual(m.g("FONT_PTR"), 0xC8280)
        self.assertEqual(m.read(m.g("FONT_PTR"), 1024), rom.font8x8())
        self.assertEqual(m.g("BOOT_DRIVE"), 0)
        self.assertEqual(m.dac, rom.default_palette())
        self.assertEqual(m.read(0x1004, 0x98), bytes(0x98))
        self.assertEqual(m.read(0x20000, 64000), bytes(64000))
        self.assertEqual((m.serial, m.sound, m.unknown, m.halted, len(m.keys)), ([], [], [], False, 0))
        e = boot_machine()
        self.assertEqual(e.read(0x7C00, 16), bytes(16))
        e.w8(0x2000, 1)
        c = e.copy()
        c.w8(0x2000, 2)
        self.assertEqual(e.r8(0x2000), 1)

    def test_helpers(self):
        self.assertEqual(u32(-1), 0xFFFFFFFF)
        self.assertEqual(s32v(0x80000000), -(1 << 31))
        self.assertEqual(s32v(0x7FFFFFFF), (1 << 31) - 1)
        self.assertEqual(s32v(1 << 32), 0)


class RegistryTests(unittest.TestCase):
    def test_every_modelled_entry(self):
        missing = []
        for mod in layout.MODULES:
            if mod["id"] in ("M00", "T01", "D01", "M01"):
                continue
            for e in mod["entries"]:
                addr = mod["slot"] + e["offset"]
                if addr not in modules.ENTRIES:
                    missing.append((mod["id"], e["name"]))
                self.assertEqual(modules.ENTRY_BY_NAME["%s.%s" % (mod["id"], e["name"])], addr)
                self.assertEqual(modules.ENTRY_BY_NAME["%s.%s" % (mod["name"], e["name"])], addr)
            if len(mod["entries"]) == 1:
                self.assertEqual(modules.ENTRY_BY_NAME[mod["id"]], mod["slot"])
                self.assertEqual(modules.ENTRY_BY_NAME[mod["name"]], mod["slot"])
        self.assertEqual(missing, [])
        self.assertEqual(len(modules.ENTRIES), 37)
        self.assertEqual(modules.ENTRY_BY_NAME["M19"], 0x9300)
        self.assertEqual(modules.ENTRY_BY_NAME["M10.DRAW_NUM"], 0x8A08)
        self.assertEqual(modules.ENTRY_BY_NAME["M02.HEX32"], 0x8208)
        self.assertNotIn("M01", modules.ENTRY_BY_NAME)       # MAIN is not modelled
        self.assertNotIn("M00", modules.ENTRY_BY_NAME)

    def test_regs_for(self):
        r = modules.regs_for(5, 7)
        self.assertEqual(r, {"eax": 5, "ebx": 7, "ecx": 7, "edx": 0, "esi": 5, "edi": 0})

    def test_call_by_address(self):
        m = boot_machine()
        call(m, 0x8208, 0xABC)
        self.assertEqual(m.text(), "00000ABC")


# --------------------------------------------------------------------------------------------------
class SysTests(unittest.TestCase):
    def test_putc_hex32(self):
        m = boot_machine()
        call(m, "M02.PUTC", 0x141)        # only AL counts
        call(m, "M02.HEX32", 0xDEADBEEF)
        call(m, "M02.HEX32", 0)
        self.assertEqual(m.text(), "ADEADBEEF00000000")
        with self.assertRaises(ModelError):
            call(m, "M02.PUTC", 0xFF)
        with self.assertRaises(ModelError):
            call(m, "M02.PUTC", 0x1FF)

    def test_dump(self):
        m = boot_machine()
        m.write(0x5900, bytes(range(40)))
        call(m, "M02.DUMP", 0x5900, 0)
        self.assertEqual(m.text(), "")
        call(m, "M02.DUMP", 0x5900, 3)
        self.assertEqual(m.text(), "00 01 02 \n")
        m.serial.clear()
        call(m, "M02.DUMP", 0x5900, 16)
        self.assertEqual(m.text(), "00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F \n")
        m.serial.clear()
        call(m, "M02.DUMP", 0x5900, 17)
        self.assertEqual(m.text(), "00 01 02 03 04 05 06 07 08 09 0A 0B 0C 0D 0E 0F \n10 \n")
        m.serial.clear()
        call(m, "M02.DUMP", 0x5900, 32)
        self.assertEqual(m.text().count("\n"), 2)
        self.assertTrue(m.text().endswith("1E 1F \n"))

    def test_halt(self):
        m = boot_machine()
        call(m, "M02.HALT")
        self.assertEqual(m.text(), "\nHALT\n")
        self.assertTrue(m.halted)


class PresentInputTests(unittest.TestCase):
    def test_copy(self):
        m = boot_machine()
        pat = bytes(i % 251 for i in range(64000))
        m.write(BACKBUF, pat)
        m.w8(0xA0000 + 64000, 0x77)
        call(m, "M03.COPY")
        self.assertEqual(m.read(0xA0000, 64000), pat)
        self.assertEqual(m.r8(0xA0000 + 64000), 0x77)

    def test_pace_unknown(self):
        m = boot_machine()
        call(m, "M03.PACE_INIT")
        call(m, "M03.WAIT_TICK")
        self.assertEqual(m.unknown, [(0x103C, 4, "PIT count when PACE_INIT / WAIT_TICK last read it (real time)")])

    def test_input(self):
        m = boot_machine()
        m.keys.extend([0x11, 0x11, 0x91])                    # make, make (auto-repeat), break
        call(m, "M04")
        self.assertEqual((m.key_down(0x11), m.key_hit(0x11)), (0, 1))
        self.assertEqual(len(m.keys), 0)
        m.keys.extend([0x1E])
        call(m, "M04")
        m.w8(A["KEYS_HIT"] + 0x1E, 0)                        # whoever reacts clears it
        m.keys.extend([0x1E, 0x1E])                          # auto-repeat while held: no new hit
        call(m, "M04")
        self.assertEqual((m.key_down(0x1E), m.key_hit(0x1E)), (1, 0))

    def test_input_make_make_break_one_call(self):
        m = boot_machine()
        m.keys.extend([0x1E, 0x1E])
        call(m, "M04")
        self.assertEqual((m.key_down(0x1E), m.key_hit(0x1E)), (1, 1))
        m.w8(A["KEYS_HIT"] + 0x1E, 0)
        m.keys.extend([0x1E, 0x9E, 0x1E])                    # release then press again: a new hit
        call(m, "M04")
        self.assertEqual((m.key_down(0x1E), m.key_hit(0x1E)), (1, 1))

    def test_input_e0_ignored_and_arrows(self):
        m = boot_machine()
        m.keys.extend([0xE0, 0x48, 0xE0, 0xC8, 0xE0, 0x4B])
        call(m, "M04")
        self.assertEqual((m.key_down(0x48), m.key_hit(0x48)), (0, 1))     # up: pressed, released
        self.assertEqual(m.key_down(0x4B), 1)
        self.assertEqual(m.key_down(0x60), 0)                              # 0xE0 did not release key 0x60

    def test_input_at_most_64(self):
        m = boot_machine()
        m.keys.extend([0x02 + (i % 10) for i in range(100)])
        call(m, "M04")
        self.assertEqual(len(m.keys), 36)
        m2 = boot_machine()
        m2.keys.extend([0xE0] * 70 + [0x11])                 # E0 bytes count as reads
        call(m2, "M04")
        self.assertEqual(len(m2.keys), 7)
        self.assertEqual(m2.key_down(0x11), 0)


# --------------------------------------------------------------------------------------------------
class TableTests(unittest.TestCase):
    def test_sin_exact(self):
        m = boot_machine()
        call(m, "M06")
        for i in range(1024):
            self.assertEqual(m.s32(T["SIN"] + 4 * i), round(math.sin(2 * math.pi * i / 1024) * 65536), i)
        self.assertEqual([m.s32(T["SIN"] + 4 * i) for i in (0, 256, 512, 768)], [0, 65536, 0, -65536])

    def test_camx(self):
        m = boot_machine()
        call(m, "M06")
        camx = [m.s32(T["CAMX"] + 4 * c) for c in range(320)]
        self.assertEqual(camx, [c * 2048 // 5 - 65536 for c in range(320)])
        self.assertEqual((camx[0], camx[160], camx[319]), (-65536, 0, 65126))
        self.assertEqual(m.r32(T["CAMX"] + 4 * 320), 0)       # nothing beyond the table

    def test_shade(self):
        m = boot_machine()
        call(m, "M07")
        sh = lambda l, c: m.r8(T["SHADE"] + l * 256 + c)       # noqa: E731
        self.assertEqual(sh(0, 0x77), 0x77)
        self.assertEqual(sh(5, 0xFF), 0xE0 | 26)
        self.assertEqual(sh(20, 0x23), 0x20)
        self.assertEqual(sh(31, 0xFF), 0xE0)
        self.assertEqual(sh(3, 0x62), 0x60 | max(0, 2 - 3))
        self.assertEqual(sh(1, 0x62), 0x61)
        self.assertEqual(m.read(T["SHADE"], 8192), bytes(vd.SHADE))

    def test_palette(self):
        m = boot_machine()
        call(m, "M05")
        self.assertEqual(tuple(m.dac[255]), (63, 52, 16))
        self.assertEqual(tuple(m.dac[191]), (44, 20, 60))
        self.assertEqual(tuple(m.dac[159]), (20, 60, 63))
        self.assertEqual(tuple(m.dac[16]), (26, 26, 28))
        self.assertEqual(tuple(m.dac[3]), (5, 5, 5))
        self.assertEqual([tuple(e) for e in m.dac], vd.palette())
        self.assertEqual(tuple(m.dac[0]), (0, 0, 0))
        self.assertTrue(all(0 <= v <= 63 for e in m.dac for v in e))

    def test_textures_match_design_model(self):
        m = boot_machine()
        for n, mod in enumerate(TEX_MODULES, 1):
            call(m, mod)
            self.assertEqual(list(m.read(0x30000 + n * 0x1000, 4096)), vd.texture(n), n)
        self.assertEqual(m.r8(0x30000), 0)                    # nothing at texture 0

    def test_texture_shade_ranges(self):
        m = boot_machine()
        want = {1: (9, 25), 2: (12, 23), 3: (6, 23), 4: (9, 25), 5: (14, 31), 6: (16, 27), 7: (24, 31)}
        for n, mod in enumerate(TEX_MODULES, 1):
            call(m, mod)
            lows = [b & 31 for b in m.read(0x30000 + n * 0x1000, 4096)]
            self.assertEqual((min(lows), max(lows)), want[n], n)

    def test_texture_samples(self):
        m = boot_machine()
        for mod in TEX_MODULES:
            call(m, mod)
        tx = lambda n, u, v: m.r8(0x30000 + n * 0x1000 + v * 64 + u)     # noqa: E731
        self.assertEqual(tx(1, 0, 5), 9)           # mortar: u + (v & 16) = 0 mod 32
        self.assertEqual(tx(1, 3, 16), 9)          # (v & 15) = 0
        self.assertEqual(tx(3, 16, 0), 70)         # wood gap
        self.assertEqual(tx(7, 32, 32), 184)       # centre of the open gate
        self.assertEqual(tx(6, 5, 0), 180 + (((5 * 7 + 0 + 0) & 7) & 3))

    def test_background(self):
        m = boot_machine()
        call(m, "M18")
        for y in range(200):
            row = back_rows(m, y, y + 1)
            want = 196 + ((99 - y) >> 3) if y < 100 else 3 + ((y - 100) >> 3)
            self.assertEqual(set(row), {want}, y)
        self.assertEqual((m.r8(BACKBUF), m.r8(BACKBUF + 99 * 320), m.r8(BACKBUF + 100 * 320),
                          m.r8(BACKBUF + 199 * 320)), (208, 196, 3, 15))
        self.assertEqual(m.r8(BACKBUF + 64000), 0)


# --------------------------------------------------------------------------------------------------
class DrawTests(unittest.TestCase):
    def test_glyph_a(self):
        m = boot_machine()
        set_draw(m, 10, 20, 1, 255)
        call(m, "M08", 65)
        self.assertEqual(m.g("DRAW_X"), 18)
        rows = [0x30, 0x78, 0xCC, 0xCC, 0xFC, 0xCC, 0xCC, 0x00]
        for r, bits in enumerate(rows):
            for k in range(8):
                want = 255 if bits & (0x80 >> k) else 0
                self.assertEqual(m.r8(BACKBUF + (20 + r) * 320 + 10 + k), want, (r, k))
        self.assertEqual(sum(1 for b in back_rows(m) if b), sum(bin(b).count("1") for b in rows))

    def test_glyph_scale_and_clip(self):
        m = boot_machine()
        want = bytearray(64000)
        set_draw(m, -5, 197, 3, 77)
        call(m, "M08", 65)
        expected_text(want, -5, 197, 3, 77, "A")
        self.assertEqual(back_rows(m), bytes(want))
        self.assertEqual(m.g("DRAW_X"), (-5 + 24) & 0xFFFFFFFF)
        m2 = boot_machine()
        set_draw(m2, 316, -3, 2, 9)
        call(m2, "M08", 65)
        want = bytearray(64000)
        expected_text(want, 316, -3, 2, 9, "A")
        self.assertEqual(back_rows(m2), bytes(want))
        self.assertEqual(m2.r8(BACKBUF + 320), 0)            # no wrap into the next row (x = 320 is clipped)

    def test_glyph_rejects_128(self):
        m = boot_machine()
        set_draw(m, 0, 0, 1, 1)
        with self.assertRaises(ModelError):
            call(m, "M08", 128)

    def test_glyph_needs_font_ptr(self):
        m = Machine()                           # no BOOT: FONT_PTR = 0 reads zeros (the BIOS data area)
        set_draw(m, 0, 0, 1, 255)
        call(m, "M08", 65)
        self.assertEqual(set(back_rows(m)), {0})

    def test_rect(self):
        m = boot_machine()
        set_draw(m, 10, 10, 1, 33)
        m.setg("RECT_W", 4)
        m.setg("RECT_H", 3)
        call(m, "M09")
        self.assertEqual(sum(1 for b in back_rows(m) if b == 33), 12)
        self.assertEqual(m.r8(BACKBUF + 10 * 320 + 10), 33)
        self.assertEqual(m.r8(BACKBUF + 12 * 320 + 13), 33)
        self.assertEqual(m.r8(BACKBUF + 13 * 320 + 13), 0)
        self.assertEqual([m.g(n) for n in ("DRAW_X", "DRAW_Y", "DRAW_COLOR", "RECT_W", "RECT_H")], [10, 10, 33, 4, 3])

    def test_rect_clip(self):
        m = boot_machine()
        set_draw(m, -2, 198, 1, 9)
        m.setg("RECT_W", 5)
        m.setg("RECT_H", 5)
        call(m, "M09")
        self.assertEqual(sum(1 for b in back_rows(m) if b == 9), 3 * 2)
        m2 = boot_machine()
        set_draw(m2, 0, 0, 1, 9)
        m2.setg("RECT_W", 400)
        m2.setg("RECT_H", 0xFFFFFFFF)                        # negative height draws nothing
        call(m2, "M09")
        self.assertEqual(set(back_rows(m2)), {0})
        m2.setg("RECT_H", 300)
        call(m2, "M09")
        self.assertEqual(set(back_rows(m2)), {9})

    def test_draw_str(self):
        m = boot_machine()
        m.write(0x5900, b"HELLO, WORLD\x00JUNK")
        m.setg("TXT_PTR", 0x5900)
        set_draw(m, 7, 9, 2, 200)
        call(m, "M10.DRAW_STR")
        want = bytearray(64000)
        x = expected_text(want, 7, 9, 2, 200, "HELLO, WORLD")
        self.assertEqual(back_rows(m), bytes(want))
        self.assertEqual(m.g("DRAW_X"), x)
        self.assertEqual(m.g("DRAW_X"), 7 + 16 * 12)
        self.assertEqual(m.g("TXT_PTR"), 0x5900)
        self.assertIn(0x1090, [a for a, _, _ in m.unknown])
        m.write(0x5A00, b"\x00")                             # empty string
        m.setg("TXT_PTR", 0x5A00)
        set_draw(m, 5, 5, 1, 1)
        call(m, "M10.DRAW_STR")
        self.assertEqual(m.g("DRAW_X"), 5)

    def test_draw_str_chains(self):
        m = boot_machine()
        m.write(0x5900, b"AB\x00CD\x00")
        set_draw(m, 0, 0, 1, 100)
        m.setg("TXT_PTR", 0x5900)
        call(m, "M10.DRAW_STR")
        m.setg("TXT_PTR", 0x5903)
        call(m, "M10.DRAW_STR")
        want = bytearray(64000)
        expected_text(want, 0, 0, 1, 100, "ABCD")
        self.assertEqual(back_rows(m), bytes(want))

    def test_draw_num(self):
        for value in (0, 7, 10, 4294967295, 1000000):
            m = boot_machine()
            set_draw(m, 3, 4, 1, 255)
            call(m, "M10.DRAW_NUM", value)
            want = bytearray(64000)
            x = expected_text(want, 3, 4, 1, 255, str(value))
            self.assertEqual(back_rows(m), bytes(want), value)
            self.assertEqual(m.g("DRAW_X"), x)
        m = boot_machine()
        set_draw(m, 0, 0, 1, 255)
        call(m, "M10.DRAW_NUM", 4294967295)
        self.assertEqual(m.g("DRAW_X"), 80)
        m = boot_machine()
        set_draw(m, 0, 0, 1, 255)
        call(m, "M10.DRAW_NUM", 0)
        self.assertEqual(m.g("DRAW_X"), 8)

    def check_hud(self, mod, g, items, extra=None):
        m = boot_machine()
        for k, v in g.items():
            m.setg(k, v)
        call(m, mod)
        want = bytearray(64000)
        for x, y, scale, color, s in items:
            expected_text(want, x, y, scale, color, s)
        self.assertEqual(back_rows(m), bytes(want))
        return m

    def test_huds(self):
        m = self.check_hud("M28", {"CRYSTALS": 3, "CRYSTALS_TOTAL": 7}, [(4, 190, 1, 255, "CRYSTALS 3/7")])
        self.assertEqual((m.g("DRAW_X"), m.g("DRAW_Y"), m.g("DRAW_SCALE"), m.g("DRAW_COLOR")), (4 + 8 * 12, 190, 1, 255))
        self.assertIn(0x1090, [a for a, _, _ in m.unknown])
        self.check_hud("M28", {"CRYSTALS": 7, "CRYSTALS_TOTAL": 7, "GATE_OPEN": 1},
                       [(4, 190, 1, 255, "CRYSTALS 7/7"), (4, 180, 1, 191, "THE GATE IS OPEN")])
        self.check_hud("M28", {"CRYSTALS": 0, "CRYSTALS_TOTAL": 7}, vd.hud_play(vd_counts(0, 7, 0)))
        self.check_hud("M29", {}, vd.hud_title())
        self.check_hud("M30", {}, vd.hud_escaped())
        self.assertEqual(vd.hud_title()[0], (16, 40, 3, 159, "CRYSTAL DEEP"))


def vd_counts(c, t, gate):
    g = vd.Globals()
    g.CRYSTALS, g.CRYSTALS_TOTAL, g.GATE_OPEN = c, t, gate
    return g


# --------------------------------------------------------------------------------------------------
def scene(cells_dict, pos, angle, total=7, crystals=0, gate_open=0, state=1):
    """A machine with the tables MOVE needs and a map of a ring of stone plus the given cells."""
    m = boot_machine()
    call(m, "M06")
    cells = [0] * 576
    for i in range(24):
        for (x, y) in ((i, 0), (i, 23), (0, i), (23, i)):
            cells[y * 24 + x] = 1
    for (x, y), v in cells_dict.items():
        cells[y * 24 + x] = v
    m.write(T["MAP"], bytes(cells))
    m.setg("POS_X", pos[0])
    m.setg("POS_Y", pos[1])
    m.setg("ANGLE", angle)
    m.setg("CRYSTALS_TOTAL", total)
    m.setg("CRYSTALS", crystals)
    m.setg("GATE_OPEN", gate_open)
    m.setg("STATE", state)
    call(m, "M23")
    return m


def hold(m, *codes):
    for c in codes:
        m.set_key(c, 1)


class CameraTests(unittest.TestCase):
    def cam(self, angle):
        m = boot_machine()
        call(m, "M06")
        m.setg("ANGLE", angle)
        call(m, "M23")
        return m

    def test_cardinal_angles(self):
        for ang, dxy, pxy in ((0, (65536, 0), (0, 43254)), (256, (0, 65536), (-43254, 0)),
                              (512, (-65536, 0), (0, -43254)), (768, (0, -65536), (43254, 0))):
            m = self.cam(ang)
            self.assertEqual((m.gs("DIR_X"), m.gs("DIR_Y")), dxy, ang)
            self.assertEqual((m.gs("PLANE_X"), m.gs("PLANE_Y")), pxy, ang)
            self.assertEqual(m.g("ANGLE"), ang)

    def test_wrapping(self):
        for ang, norm in ((-8, 1016), (1024, 0), (1031, 7), (5000, 5000 & 1023), (0xFFFFFFFF, 1023)):
            m = self.cam(ang)
            self.assertEqual(m.g("ANGLE"), norm, ang)
            s = round(math.sin(2 * math.pi * norm / 1024) * 65536)
            c = round(math.sin(2 * math.pi * ((norm + 256) & 1023) / 1024) * 65536)
            self.assertEqual((m.gs("DIR_X"), m.gs("DIR_Y")), (c, s), ang)
            self.assertEqual(m.gs("PLANE_X"), (-s * 21627) >> 15)
            self.assertEqual(m.gs("PLANE_Y"), (c * 21627) >> 15)
        m = self.cam(1024)
        self.assertEqual((m.gs("DIR_X"), m.gs("DIR_Y")), (65536, 0))
        m = self.cam(1031)
        self.assertEqual(m.gs("DIR_Y"), round(math.sin(2 * math.pi * 7 / 1024) * 65536))

    def test_reads_sin_from_memory(self):
        m = boot_machine()                       # no MATH: SIN is zeros, like the real program
        m.setg("ANGLE", 100)
        call(m, "M23")
        self.assertEqual((m.g("DIR_X"), m.g("DIR_Y"), m.g("PLANE_X"), m.g("PLANE_Y")), (0, 0, 0, 0))

    def test_all_angles_match_design_model(self):
        m = boot_machine()
        call(m, "M06")
        g = vd.Globals()
        for a in range(-20, 1100):
            m.setg("ANGLE", a)
            call(m, "M23")
            g.ANGLE = a
            vd.camera(g)
            got = (m.g("ANGLE"), m.gs("DIR_X"), m.gs("DIR_Y"), m.gs("PLANE_X"), m.gs("PLANE_Y"))
            self.assertEqual(got, (g.ANGLE, g.DIR_X, g.DIR_Y, g.PLANE_X, g.PLANE_Y), a)


class RayTests(unittest.TestCase):
    def test_clamp_example(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        m.setg("POS_X", 0x118000)
        m.setg("POS_Y", 0x5FFFF)
        m.setg("ANGLE", 0)
        call(m, "M23")
        m.setg("COL", 160)
        call(m, "M19")
        self.assertEqual(m.gs("RAY_DIR_Y"), 0)
        self.assertEqual(m.g("DELTA_Y"), 0x7FFFFFFF)
        self.assertEqual(m.g("SIDE_Y"), 0x7FFFFFFF)        # the sentinel also in SIDE (v0.3)
        self.assertEqual(m.g("SIDE_X"), (0x8000 * m.g("DELTA_X")) >> 16)
        call(m, "M20")
        self.assertEqual((m.g("MAP_X"), m.g("MAP_Y")), (18, 5))
        self.assertEqual(m.g("HIT_SIDE"), 0)
        self.assertEqual(m.g("HIT_CELL"), cells[5 * 24 + 18])
        self.assertNotEqual(m.g("HIT_CELL"), 0)

    def test_ray_setup_values(self):
        m = tables_machine()
        m.setg("POS_X", 5 * 65536 + 0x4000)
        m.setg("POS_Y", 7 * 65536 + 0xFFFF)
        m.setg("ANGLE", 0)
        call(m, "M23")
        m.setg("COL", 0)
        call(m, "M19")
        self.assertEqual(m.gs("RAY_DIR_X"), 65536)
        self.assertEqual(m.gs("RAY_DIR_Y"), (43254 * -65536) >> 16)          # -43254
        self.assertEqual(m.g("DELTA_X"), 0x10000)
        self.assertEqual(m.g("DELTA_Y"), (1 << 32) // 43254)
        self.assertEqual((m.gs("STEP_X"), m.gs("STEP_Y")), (1, -1))
        self.assertEqual(m.g("SIDE_X"), ((0x10000 - 0x4000) * 0x10000) >> 16)
        self.assertEqual(m.g("SIDE_Y"), (0xFFFF * m.g("DELTA_Y")) >> 16)
        self.assertEqual((m.g("MAP_X"), m.g("MAP_Y")), (5, 7))

    def test_ray_setup_without_camx(self):
        m = boot_machine()
        call(m, "M06")
        m.setg("ANGLE", 256)
        call(m, "M23")
        m.write(T["CAMX"], bytes(1280))                      # CAMX never made: cam = 0
        m.setg("POS_X", 0x20000)
        m.setg("POS_Y", 0x20000)
        m.setg("COL", 77)
        call(m, "M19")
        self.assertEqual((m.gs("RAY_DIR_X"), m.gs("RAY_DIR_Y")), (0, 65536))
        self.assertEqual((m.g("DELTA_X"), m.g("SIDE_X")), (0x7FFFFFFF, 0x7FFFFFFF))

    def test_dda_out_of_map_and_cap(self):
        m = boot_machine()
        m.setg("SIDE_X", 0x8000)
        m.setg("SIDE_Y", 0x7FFFFFFF)
        m.setg("DELTA_X", 0x10000)
        m.setg("DELTA_Y", 0x7FFFFFFF)
        m.setg("STEP_X", 0xFFFFFFFF)
        m.setg("STEP_Y", 1)
        m.setg("MAP_X", 3)
        m.setg("MAP_Y", 3)
        m.setg("POS_X", 3 * 65536 + 0x8000)
        m.setg("POS_Y", 3 * 65536 + 0x8000)
        m.setg("RAY_DIR_X", 0xFFFF0000)
        call(m, "M20")                                      # empty map: leaves through x = -1 after 4 steps
        self.assertEqual(m.gs("MAP_X"), -1)
        self.assertEqual(m.g("HIT_CELL"), 1)
        self.assertEqual(m.g("PERP_DIST"), 0x8000 + 3 * 0x10000)
        self.assertEqual(m.g("LINE_H"), 0x00C80000 // (0x8000 + 3 * 0x10000))
        # no step leaves the map within 64 steps: DELTA = 0 on both axes
        m2 = boot_machine()
        m2.setg("STEP_X", 1)
        m2.setg("STEP_Y", 1)
        call(m2, "M20")
        self.assertEqual(m2.g("HIT_CELL"), 1)
        self.assertEqual(m2.g("PERP_DIST"), 0x400)
        self.assertEqual(m2.g("LINE_H"), 0x00C80000 // 0x400)

    def test_column_draw_without_tables_draws_zeros(self):
        m = boot_machine()                                   # no SHADE and no textures
        m.write(BACKBUF, bytes([0x55]) * 64000)
        for k, v in dict(COL=10, HIT_CELL=2, HIT_SIDE=0, PERP_DIST=0x20000, LINE_H=100, TEX_X=5).items():
            m.setg(k, v)
        call(m, "M21")
        col = [m.r8(BACKBUF + y * 320 + 10) for y in range(200)]
        self.assertEqual(col[:50], [0x55] * 50)
        self.assertEqual(col[50:150], [0] * 100)
        self.assertEqual(col[150:], [0x55] * 50)
        self.assertEqual(m.r8(BACKBUF + 60 * 320 + 11), 0x55)

    def test_column_draw_values(self):
        m = tables_machine()
        for k, v in dict(COL=319, HIT_CELL=5, HIT_SIDE=1, PERP_DIST=0x60000, LINE_H=64, TEX_X=9).items():
            m.setg(k, v)
        call(m, "M21")
        level = min(20, 0x60000 >> 15) >> 1
        level += 3
        tex = vd.texture(5)
        for y in range(68, 132):
            v = (y - 68)                                     # step = 0x400000 / 64 = 0x10000: one row per pixel
            self.assertEqual(m.r8(BACKBUF + y * 320 + 319), vd.SHADE[level * 256 + tex[v * 64 + 9]], y)
        self.assertEqual((m.r8(BACKBUF + 67 * 320 + 319), m.r8(BACKBUF + 132 * 320 + 319)), (0, 0))

    def test_column_draw_gate_open_uses_texture_7(self):
        for gate_open, t in ((0, 6), (1, 7)):
            m = tables_machine()
            for k, v in dict(COL=0, HIT_CELL=6, HIT_SIDE=0, PERP_DIST=0x20000, LINE_H=64, TEX_X=0,
                             GATE_OPEN=gate_open).items():
                m.setg(k, v)
            call(m, "M21")
            level = min(20, 4)
            if t == 7:
                level >>= 1
            self.assertEqual(m.r8(BACKBUF + 68 * 320), vd.SHADE[level * 256 + vd.texture(t)[0]])

    def test_tex_x_rises_on_flat_wall(self):
        """A west-facing wall in an empty room: TEX_X over one face is non-decreasing (and the flip rule acts)."""
        cells = [0] * 576
        for i in range(24):
            for (x, y) in ((i, 0), (i, 23), (0, i), (23, i)):
                cells[y * 24 + x] = 1
        lvl = lv.Level(11 * 65536 + 0x8000, 11 * 65536 + 0x8000, 0, 7, cells)
        for ang, pos in ((0, (6 * 65536 + 0x3000, 11 * 65536 + 0x9000)),
                         (256, (11 * 65536 + 0x9000, 6 * 65536 + 0x3000)),
                         (512, (17 * 65536 + 0x2345, 11 * 65536 + 0x9000)),
                         (768, (11 * 65536 + 0x9000, 17 * 65536 + 0x6789))):
            m = tables_machine(lvl)
            m.setg("POS_X", pos[0])
            m.setg("POS_Y", pos[1])
            m.setg("ANGLE", ang)
            call(m, "M23")
            seq = []
            for col in range(320):
                m.setg("COL", col)
                call(m, "M19")
                call(m, "M20")
                seq.append(((m.g("MAP_X"), m.g("MAP_Y"), m.g("HIT_SIDE")), m.g("TEX_X")))
            face = seq[160][0]
            run = [t for f, t in seq if f == face]
            self.assertEqual(run, sorted(run), ang)
            self.assertLess(run[0], run[-1], ang)

    def test_render_frame_matches_design_model(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        g = vd.Globals()
        vd.level_init(g, hdr, cells)
        back = bytearray(64000)
        for ang in (0, 3, 500):
            m.setg("ANGLE", ang)
            call(m, "M23")
            m.setg("GATE_OPEN", ang % 2)
            call(m, "M22")
            g.ANGLE, g.GATE_OPEN = ang, ang % 2
            vd.camera(g)
            vd.render_frame(g, back)
            self.assertEqual(back_rows(m), bytes(back), ang)
            self.assertEqual(m.g("COL"), 319)
            self.assertIn((0x1040, 4), [(a, s) for a, s, _ in m.unknown])
        self.assertEqual(m.gs("RAY_DIR_X"), g.RAY_DIR_X)           # the last column's globals stay
        self.assertEqual(m.g("PERP_DIST"), g.PERP_DIST)


class CrossCheckTests(unittest.TestCase):
    """The restructured model against tools/verify_design.py's functions, on random states."""

    def test_rays_and_columns(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        g = vd.Globals()
        vd.level_init(g, hdr, cells)
        rng = random.Random(20261216)
        back = bytearray(64000)
        positions = vd.sample_positions(g, rng, 150)
        cols = [0, 1, 159, 160, 161, 318, 319]
        for n in range(3000):
            px, py = rng.choice(positions)
            ang = rng.choice((0, 256, 512, 768)) + rng.choice((0, 0, 1, -1)) if n % 5 == 0 else rng.randrange(1024)
            col = rng.choice(cols) if n % 3 == 0 else rng.randrange(320)
            gate = rng.randrange(2)
            m.setg("POS_X", px)
            m.setg("POS_Y", py)
            m.setg("ANGLE", ang)
            m.setg("GATE_OPEN", gate)
            m.setg("COL", col)
            call(m, "M23")
            g.POS_X, g.POS_Y, g.ANGLE, g.GATE_OPEN = px, py, ang, gate
            vd.camera(g)
            ctx = (n, px, py, ang, col)
            self.assertEqual((m.gs("DIR_X"), m.gs("DIR_Y"), m.gs("PLANE_X"), m.gs("PLANE_Y"), m.g("ANGLE")),
                             (g.DIR_X, g.DIR_Y, g.PLANE_X, g.PLANE_Y, g.ANGLE), ctx)
            call(m, "M19")
            vd.ray_setup(g, col)
            for name in ("RAY_DIR_X", "RAY_DIR_Y", "STEP_X", "STEP_Y", "MAP_X", "MAP_Y"):
                self.assertEqual(m.gs(name), getattr(g, name), (name, ctx))
            for name in ("DELTA_X", "DELTA_Y", "SIDE_X", "SIDE_Y"):
                self.assertEqual(m.g(name), getattr(g, name), (name, ctx))
            call(m, "M20")
            vd.ray_dda(g)
            for name in ("SIDE_X", "SIDE_Y", "HIT_SIDE", "HIT_CELL", "PERP_DIST", "LINE_H", "TEX_X"):
                self.assertEqual(m.g(name), getattr(g, name), (name, ctx))
            self.assertEqual((m.gs("MAP_X"), m.gs("MAP_Y")), (g.MAP_X, g.MAP_Y), ctx)
            call(m, "M21")
            vd.column_draw(g, back)
            for y in range(200):
                self.assertEqual(m.r8(BACKBUF + y * 320 + col), back[y * 320 + col], (y,) + ctx)

    def test_column_draw_free_inputs(self):
        m = tables_machine()
        g = vd.Globals()
        rng = random.Random(77)
        back = bytearray(64000)
        for n in range(1500):
            g.COL = rng.randrange(320)
            g.HIT_CELL = rng.randrange(1, 7)
            g.HIT_SIDE = rng.randrange(2)
            g.GATE_OPEN = rng.randrange(2)
            g.PERP_DIST = rng.choice((0x400, 0x8000, rng.randrange(0x400, 0x300000)))
            g.LINE_H = rng.choice((1, 2, 199, 200, 201, 12800, rng.randrange(1, 12801)))
            g.TEX_X = rng.randrange(64)
            for k in ("COL", "HIT_CELL", "HIT_SIDE", "GATE_OPEN", "PERP_DIST", "LINE_H", "TEX_X"):
                m.setg(k, getattr(g, k))
            call(m, "M21")
            vd.column_draw(g, back)
            for y in range(200):
                self.assertEqual(m.r8(BACKBUF + y * 320 + g.COL), back[y * 320 + g.COL], (n, y))

    def test_move_random_walk(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        g = vd.Globals()
        vd.level_init(g, hdr, cells)
        vd.camera(g)
        rng = random.Random(4242)
        names = ["UP", "DOWN", "LEFT", "RIGHT", "W", "S", "A", "D"]
        targets = [i for i, c in enumerate(cells) if c in (5, 6)]
        held = {}
        keys, hit = {}, {}
        sound_seen = 0
        mined = escapes = 0
        for f in range(25000):
            if f % 300 == 0:
                t = rng.choice(targets if g.GATE_OPEN == 0 else [i for i in targets if cells[i] == 6])
                tx, ty = t % 24, t // 24
                opts = [(tx + dx, ty + dy, a) for dx, dy, a in ((1, 0, 512), (-1, 0, 0), (0, 1, 768), (0, -1, 256))
                        if g.MAP[(ty + dy) * 24 + tx + dx] == 0]
                if opts:
                    nx, ny, a = rng.choice(opts)
                    g.POS_X = nx * 65536 + rng.choice((0x8000, 0x4000, 0xC000))
                    g.POS_Y = ny * 65536 + rng.choice((0x8000, 0x4000, 0xC000, 0x0000))
                    g.ANGLE = a + rng.randrange(-60, 61)
                    if not vd.box_clear(g, g.POS_X, g.POS_Y):
                        g.POS_X, g.POS_Y = nx * 65536 + 0x8000, ny * 65536 + 0x8000
                    m.setg("POS_X", g.POS_X)
                    m.setg("POS_Y", g.POS_Y)
                    m.setg("ANGLE", g.ANGLE)
            if f % 11 == 0:
                held = {SC_NAMES[k]: 1 if rng.random() < (0.55 if k in ("UP", "W") else 0.25) else 0 for k in names}
                held[SC["M"]] = 0
            keys.update(held)
            for code, v in keys.items():
                m.set_key(code, v)
            if f % 97 == 0:
                hit[SC["M"]] = 1
                m.w8(A["KEYS_HIT"] + SC["M"], 1)
            before = (g.CRYSTALS, g.STATE)
            beeps_before = len(g.beeps)
            vd.move(g, dict(keys), hit)
            call(m, "M24")
            ctx = f
            self.assertEqual((m.gs("POS_X"), m.gs("POS_Y"), m.g("ANGLE")), (g.POS_X, g.POS_Y, g.ANGLE & 1023), ctx)
            self.assertEqual((m.g("CRYSTALS"), m.g("GATE_OPEN"), m.g("STATE"), m.g("SHOW_MAP"), m.g("SOUND_LEFT")),
                             (g.CRYSTALS, g.GATE_OPEN, g.STATE, g.SHOW_MAP, g.SOUND_LEFT), ctx)
            self.assertEqual(m.key_hit(SC["M"]), hit.get(SC["M"], 0), ctx)
            self.assertEqual(m.sound[sound_seen:], [("on", d) for d, _ in g.beeps[beeps_before:]], ctx)
            sound_seen = len(m.sound)
            self.assertEqual(m.read(T["MAP"], 576), bytes(g.MAP), ctx)
            mined += g.CRYSTALS - before[0]
            escapes += g.STATE == 2 and before[1] != 2
            g.ANGLE &= 1023
            if g.STATE == 2 or f % 6000 == 5999 or g.CRYSTALS == 7 and f % 300 == 299:
                m.write(T["LEVEL"], lv.level_bytes(level))
                call(m, "M26")
                call(m, "M23")
                m.setg("STATE", 1)
                vd.level_init(g, hdr, cells)
                vd.camera(g)
                g.STATE = 1
                if rng.random() < 0.5:                       # gate-open variant: every crystal already mined
                    g.MAP = [0 if c == 5 else c for c in g.MAP]
                    g.CRYSTALS, g.GATE_OPEN = g.CRYSTALS_TOTAL, 1
                    m.write(T["MAP"], bytes(g.MAP))
                    m.setg("CRYSTALS", 7)
                    m.setg("GATE_OPEN", 1)
        self.assertGreater(mined, 20)
        self.assertGreater(escapes, 0)


SC_NAMES = {"UP": SC["Up"], "DOWN": SC["Down"], "LEFT": SC["Left"], "RIGHT": SC["Right"],
            "W": SC["W"], "S": SC["S"], "A": SC["A"], "D": SC["D"]}


class MoveTests(unittest.TestCase):
    R = 0x4000

    def test_sticky_blocked(self):
        m = scene({(6, 5): 5}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual(m.r8(T["MAP"] + 5 * 24 + 6), 0)            # mined by the first test
        self.assertEqual(m.g("CRYSTALS"), 1)
        self.assertEqual(m.sound, [("on", 1356)])                    # the second test read 0: one TOUCH only
        self.assertEqual(m.g("SOUND_LEFT"), 6)
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0xBF00)           # blocked stays set: no move
        call(m, "M24")
        self.assertGreater(m.g("POS_X"), 5 * 65536 + 0xBF00)
        self.assertEqual(len(m.sound), 1)

    def test_two_crystals_in_one_frame(self):
        m = scene({(6, 5): 5, (6, 6): 5}, (5 * 65536 + 0xBF00, 6 * 65536), 0)
        hold(m, SC["W"])
        call(m, "M24")
        self.assertEqual(m.g("CRYSTALS"), 2)
        self.assertEqual(m.sound, [("on", 1356), ("on", 1356)])
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0xBF00)
        self.assertEqual(m.g("GATE_OPEN"), 0)

    def test_seventh_crystal_opens_gate(self):
        m = scene({(6, 5): 5}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0, crystals=6)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual(m.g("GATE_OPEN"), 1)
        self.assertEqual(m.sound, [("on", 1356), ("on", 2712)])
        self.assertEqual(m.g("SOUND_LEFT"), 30)

    def test_open_gate_touched_twice(self):
        m = scene({(6, 5): 6}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0, gate_open=1, crystals=7)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual(m.g("STATE"), 2)
        self.assertEqual(m.sound, [("on", 1140), ("on", 1140)])
        self.assertEqual(m.g("SOUND_LEFT"), 20)
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0xBF00)           # the gate cell stays solid
        call(m, "M24")                                               # MOVE always runs; touches again
        self.assertEqual(len(m.sound), 4)

    def test_closed_gate_and_wall(self):
        m = scene({(6, 5): 6}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual((m.g("STATE"), m.sound, m.g("POS_X")), (1, [], 5 * 65536 + 0xBF00))
        m = scene({(6, 5): 3}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual((m.g("STATE"), m.sound, m.g("CRYSTALS")), (1, [], 0))

    def test_sliding(self):
        m = scene({}, (5 * 65536 + 0x8000, 1 * 65536 + 0x4000), 896)
        hold(m, SC["Up"])
        for _ in range(40):
            call(m, "M24")
        self.assertEqual(m.g("POS_Y"), 65536 + 0x4000)
        self.assertGreater(m.g("POS_X"), 5 * 65536 + 0x8000)

    def test_turning_and_both_keys(self):
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Left"], SC["A"])                                 # two keys, one action
        call(m, "M24")
        self.assertEqual(m.g("ANGLE"), 1016)
        self.assertEqual(m.gs("DIR_X"), vd.SIN[(1016 + 256) & 1023])
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 100)
        hold(m, SC["Left"], SC["D"])                                 # cancel
        call(m, "M24")
        self.assertEqual(m.g("ANGLE"), 100)
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 100)
        hold(m, SC["Right"], SC["D"])
        call(m, "M24")
        self.assertEqual(m.g("ANGLE"), 108)

    def test_both_directions_cancel_and_double_forward(self):
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Up"], SC["Down"])
        call(m, "M24")
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0x8000)
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
        hold(m, SC["Up"], SC["W"])
        call(m, "M24")
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0x8000 + 0xF00)

    def test_backward_floor(self):
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 1)
        hold(m, SC["S"])
        px = m.g("POS_X")
        call(m, "M24")
        self.assertEqual(m.gs("POS_X") - px, (m.gs("DIR_X") * -0x0F00) >> 16)

    def test_facing_north_has_no_x_step(self):
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 768)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual(m.g("POS_X"), 5 * 65536 + 0x8000)
        self.assertLess(m.g("POS_Y"), 5 * 65536 + 0x8000)

    def test_map_key(self):
        m = scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
        m.setg("SHOW_MAP", 1)
        m.set_key(SC["M"], 1, hit=1)
        call(m, "M24")
        self.assertEqual((m.g("SHOW_MAP"), m.key_hit(SC["M"]), m.key_down(SC["M"])), (0, 0, 1))
        call(m, "M24")                                               # KEYS_HIT cleared: no second toggle
        self.assertEqual(m.g("SHOW_MAP"), 0)
        m.w8(A["KEYS_HIT"] + SC["M"], 1)
        call(m, "M24")
        self.assertEqual(m.g("SHOW_MAP"), 1)

    def test_move_never_reads_unmade_tables(self):
        m = boot_machine()                                            # no MATH: SIN is zeros
        m.setg("POS_X", 5 * 65536)
        m.setg("POS_Y", 5 * 65536)
        hold(m, SC["Up"])
        call(m, "M24")
        self.assertEqual((m.g("POS_X"), m.g("POS_Y")), (5 * 65536, 5 * 65536))


class MineSoundTests(unittest.TestCase):
    def test_touch(self):
        m = scene({(4, 4): 5, (5, 4): 6, (6, 4): 2}, (2 * 65536, 2 * 65536), 0, total=2)
        call(m, "M25", 4 * 24 + 6)                                   # wall: nothing
        call(m, "M25", 4 * 24 + 5)                                   # closed gate: nothing
        self.assertEqual((m.sound, m.g("STATE"), m.g("CRYSTALS")), ([], 1, 0))
        call(m, "M25", 4 * 24 + 4)
        self.assertEqual((m.r8(T["MAP"] + 4 * 24 + 4), m.g("CRYSTALS"), m.sound), (0, 1, [("on", 1356)]))
        call(m, "M25", 4 * 24 + 4)                                   # already mined: nothing
        self.assertEqual(m.g("CRYSTALS"), 1)

    def test_last_crystal(self):
        m = scene({(4, 4): 5}, (2 * 65536, 2 * 65536), 0, total=1)
        call(m, "M25", 4 * 24 + 4)
        self.assertEqual((m.g("GATE_OPEN"), m.sound, m.g("SOUND_LEFT")), (1, [("on", 1356), ("on", 2712)], 30))

    def test_beep_tick(self):
        m = boot_machine()
        call(m, "M31.BEEP", 0x12345, 3)                              # the divisor is the low word
        self.assertEqual((m.sound, m.g("SOUND_LEFT")), ([("on", 0x2345)], 3))
        call(m, "M31.TICK")
        call(m, "M31.TICK")
        self.assertEqual((m.sound, m.g("SOUND_LEFT")), ([("on", 0x2345)], 1))
        call(m, "M31.TICK")
        self.assertEqual((m.sound, m.g("SOUND_LEFT")), ([("on", 0x2345), ("off",)], 0))
        call(m, "M31.TICK")                                          # nothing left: no second 'off'
        self.assertEqual((m.sound, m.g("SOUND_LEFT")), ([("on", 0x2345), ("off",)], 0))


class MinimapLevelInitTests(unittest.TestCase):
    def test_minimap_matches_design_model(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        g = vd.Globals()
        vd.level_init(g, hdr, cells)
        rng = random.Random(5)
        for n in range(40):
            g.POS_X = rng.randrange(0x14000, 23 * 65536 - 0x4000 + 1)
            g.POS_Y = rng.randrange(0x14000, 23 * 65536 - 0x4000 + 1)
            g.ANGLE = rng.randrange(1024)
            g.GATE_OPEN = n % 2
            m.write(BACKBUF, bytes(64000))
            for k in ("POS_X", "POS_Y", "ANGLE", "GATE_OPEN"):
                m.setg(k, getattr(g, k))
            call(m, "M23")
            vd.camera(g)
            call(m, "M27")
            back = bytearray(64000)
            vd.paint(back, vd.minimap_rects(g))
            self.assertEqual(back_rows(m), bytes(back), n)

    def test_minimap_off_and_unknown(self):
        level, hdr, cells = sample_level()
        m = tables_machine(level)
        m.setg("SHOW_MAP", 0)
        call(m, "M27")
        self.assertEqual(set(back_rows(m)), {0})
        self.assertEqual(m.unknown, [])
        m.setg("SHOW_MAP", 1)
        call(m, "M27")
        self.assertEqual(m.r8(BACKBUF + 4 * 320 + 244), 16)          # cell (0, 0) is a wall
        self.assertTrue({0x1080, 0x1084, 0x1088, 0x1094, 0x1098} <= {a for a, _, _ in m.unknown})

    def test_level_init(self):
        lvl = lv.test_level(11)
        m = boot_machine()
        m.write(T["LEVEL"], lv.level_bytes(lvl))
        m.setg("CRYSTALS", 5)
        m.setg("GATE_OPEN", 1)
        m.setg("SHOW_MAP", 0)
        call(m, "M26")
        self.assertEqual(list(m.read(T["MAP"], 576)), lvl.cells)
        self.assertEqual((m.g("POS_X"), m.g("POS_Y"), m.g("ANGLE"), m.g("CRYSTALS_TOTAL")),
                         (lvl.start_x, lvl.start_y, lvl.start_angle, 7))
        self.assertEqual((m.g("CRYSTALS"), m.g("GATE_OPEN"), m.g("SHOW_MAP")), (0, 0, 1))
        self.assertEqual(m.r8(T["MAP"] + 576), 0)


# --------------------------------------------------------------------------------------------------
class LevelTests(unittest.TestCase):
    def good(self, seed=1):
        return lv.test_level(seed)

    def mutated(self, f, seed=1):
        lvl = self.good(seed)
        f(lvl)
        return lvl

    def assertBad(self, lvl, fragment):
        problems = lv.check_level(lvl)
        self.assertTrue(any(fragment in p for p in problems), (fragment, problems))

    def test_test_levels_valid_and_distinct(self):
        seen = set()
        for seed in range(200):
            lvl = lv.test_level(seed)
            self.assertEqual(lv.check_level(lvl), [], seed)
            self.assertEqual(len(lv.level_bytes(lvl)), 592)
            seen.add(tuple(lvl.cells))
        self.assertGreater(len(seen), 150)
        self.assertEqual(lv.test_level(5), lv.test_level(5))

    def test_verify_design_sample_level_valid(self):
        level, hdr, cells = sample_level()
        self.assertEqual(lv.check_level(level), [])
        self.assertEqual(vd.level_rules(cells, hdr["START_X"], hdr["START_Y"], hdr["TOTAL"]), [])

    def test_agrees_with_design_rules_on_random_damage(self):
        rng = random.Random(3)
        level, hdr, cells = sample_level()
        for _ in range(400):
            c = list(cells)
            for _ in range(rng.randrange(1, 4)):
                c[rng.randrange(576)] = rng.randrange(0, 8)
            lvl = lv.Level(level.start_x, level.start_y, level.start_angle, 7, c)
            ours = lv.check_level(lvl) == []
            theirs = vd.level_rules(c, level.start_x, level.start_y, 7) == []
            self.assertEqual(ours, theirs, c)

    def test_bytes_layout(self):
        lvl = self.good(2)
        data = lv.level_bytes(lvl)
        self.assertEqual(struct.unpack("<IIII", data[:16]), (lvl.start_x, lvl.start_y, lvl.start_angle, 7))
        self.assertEqual(list(data[16:]), lvl.cells)
        self.assertEqual(data[16 + 5 * 24 + 7], lvl.cells[5 * 24 + 7])

    def test_text_roundtrip(self):
        for seed in range(20):
            lvl = self.good(seed)
            self.assertEqual(lv.parse_level(lvl.to_text()), lvl)
        text = ("# a comment\nSTART_X 12.5\nSTART_Y 20.5\nSTART_ANGLE 768\nCRYSTALS_TOTAL 7\n\n" +
                "\n".join(self.good().rows()) + "\n")
        lvl = lv.parse_level(text)
        self.assertEqual((lvl.start_x, lvl.start_y, lvl.start_angle, lvl.crystals_total),
                         (0xC8000, 0x148000, 768, 7))
        self.assertEqual(lv.parse_level(text.replace("12.5", "0xC8000")).start_x, 0xC8000)

    def test_parse_errors(self):
        rows = "\n".join(self.good().rows())
        head = "START_X 1.5\nSTART_Y 1.5\nSTART_ANGLE 0\nCRYSTALS_TOTAL 7\n"
        lv.parse_level(head + rows)
        for bad in (head + rows.rsplit("\n", 1)[0],                       # 23 rows
                    head + rows + "\n" + "1" * 24,                        # 25 rows
                    head.replace("START_Y 1.5\n", "") + rows,             # missing header
                    head + "START_X 2\n" + rows,                          # twice
                    head + rows.replace("1", "x", 1),                     # not a digit
                    head + rows.replace("\n", "1\n", 1),                  # 25 digits
                    head.replace("1.5", "1.3", 1) + rows,                 # not representable
                    head.replace("ANGLE 0", "ANGLE x") + rows,
                    rows + "\n" + head,                                   # header after rows
                    head + "COLOUR 3\n" + rows):
            with self.assertRaises(lv.LevelParseError):
                lv.parse_level(bad)

    def test_digits_7_to_9_parse_but_fail_check(self):
        rows = self.good().rows()
        rows[10] = rows[10][:5] + "9" + rows[10][6:]
        lvl = lv.parse_level("START_X 1.5\nSTART_Y 1.5\nSTART_ANGLE 0\nCRYSTALS_TOTAL 7\n" + "\n".join(rows))
        self.assertBad(lvl, "must be 0-6")

    def test_each_rule_is_checked(self):
        def setcell(x, y, v):
            def f(lvl):
                lvl.cells[y * 24 + x] = v
            return f
        # bytes 0-6
        self.assertBad(self.mutated(setcell(22, 22, 7)), "must be 0-6")
        # the outer ring holds only 1-4 or the gate
        for (x, y) in ((0, 0), (23, 5), (7, 0), (3, 23)):
            self.assertBad(self.mutated(setcell(x, y, 0)), "outer ring cell (%d, %d)" % (x, y))
            self.assertBad(self.mutated(setcell(x, y, 5)), "outer ring cell (%d, %d)" % (x, y))
        self.assertEqual(lv.check_level(self.mutated(setcell(0, 0, 4))), [])
        # exactly 7 crystals, exactly one gate
        lvl = self.good()
        crystals = [i for i, c in enumerate(lvl.cells) if c == 5]
        self.assertEqual(len(crystals), 7)
        lvl.cells[crystals[0]] = 1
        self.assertBad(lvl, "exactly 7 cells must hold 5 (crystal), found 6")
        lvl = self.good()
        lvl.cells[22 * 24 + 22] = 5
        self.assertBad(lvl, "found 8")
        lvl = self.good()
        gate = lvl.cells.index(6)
        lvl.cells[gate] = 1
        self.assertBad(lvl, "exactly 1 cell must hold 6 (gate), found 0")
        lvl = self.good()
        lvl.cells[23 * 24 + 23] = 6
        self.assertBad(lvl, "found 2")
        # CRYSTALS_TOTAL = 7
        self.assertBad(self.mutated(lambda l: setattr(l, "crystals_total", 6)), "CRYSTALS_TOTAL must be 7")
        # the start: centre of an empty cell, not on the ring
        self.assertBad(self.mutated(lambda l: setattr(l, "start_x", l.start_x + 1)), "not the centre")
        self.assertBad(self.mutated(lambda l: setattr(l, "start_y", l.start_y & ~0xFFFF)), "not the centre")
        self.assertBad(self.mutated(lambda l: (setattr(l, "start_x", 22 * 65536 + 0x8000),
                                               setattr(l, "start_y", 22 * 65536 + 0x8000))), "not empty")
        self.assertBad(self.mutated(lambda l: setattr(l, "start_x", 0x8000)), "outer ring")
        self.assertBad(self.mutated(lambda l: setattr(l, "start_x", 30 * 65536 + 0x8000)), "outside the map")
        # reachability of every crystal and of the gate
        lvl = self.good()
        lvl.cells[crystals[0]] = 1
        lvl.cells[20 * 24 + 20] = 5                      # a crystal inside solid rock
        self.assertBad(lvl, "crystal (20, 20) is not reachable")
        lvl = self.good()
        lvl.cells[gate] = 1
        lvl.cells[20 * 24 + 23] = 6                      # a gate in the east wall behind rock
        self.assertBad(lvl, "the gate (23, 20) is not next to a reachable cell")

    def test_crystals_count_as_open(self):
        """A row of seven crystals leading away from the start: each is reachable through the one before."""
        cells = [1] * 576
        cells[1 * 24 + 1] = 0
        for x in range(2, 9):
            cells[1 * 24 + x] = 5
        cells[1 * 24 + 0] = 6
        lvl = lv.Level(0x18000, 0x18000, 0, 7, cells)
        self.assertEqual(lv.check_level(lvl), [])
        self.assertEqual(len(lv.reachable(lvl)), 8)
        lvl.cells[1 * 24 + 2] = 2                         # a wall in front of the first crystal
        problems = lv.check_level(lvl)
        self.assertEqual(sum("not reachable" in p for p in problems), 6, problems)

    def test_cli(self):
        script = os.path.join(TOOLS, "model", "level.py")
        with tempfile.TemporaryDirectory() as d:
            good = os.path.join(d, "good.txt")
            with open(good, "w") as f:
                f.write(self.good(6).to_text())
            r = subprocess.run([sys.executable, script, "check", good], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(r.stdout.startswith("ok\n"), r.stdout)
            self.assertIn("crystals at", r.stdout)
            r = subprocess.run([sys.executable, script, "check", good, "--hex"], capture_output=True, text=True)
            lines = r.stdout.strip().split("\n")
            hexlines = [ln for ln in lines if len(ln.split()) == 16 and all(len(t) == 2 for t in ln.split())]
            self.assertEqual(len(hexlines), 37)
            self.assertTrue(all(len(ln.split()) == 16 for ln in hexlines))
            data = bytes(int(t, 16) for ln in hexlines for t in ln.split())
            self.assertEqual(data, lv.level_bytes(self.good(6)))
            bad = os.path.join(d, "bad.txt")
            lvl = self.good(6)
            lvl.cells[0] = 0
            with open(bad, "w") as f:
                f.write(lvl.to_text())
            r = subprocess.run([sys.executable, script, "check", bad], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("outer ring cell (0, 0)", r.stdout)
            self.assertNotIn("ok", r.stdout.split("\n")[0])
            nope = os.path.join(d, "nope.txt")
            r = subprocess.run([sys.executable, script, "check", nope], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
