"""Tests of the test framework (tools/model/testrun.py, compare.py, tools/test).

Run: python3 -m unittest discover -s tools/tests -p 'test_framework.py'

The first test class runs every module test through the same code as 'tools/test --selftest' (no program bytes:
the simulated perfect run must pass, and each mutation must fail with a message that names the problem).
"""
import importlib.machinery
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from contextlib import redirect_stdout

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import layout  # noqa: E402
from model import compare, testrun, tests  # noqa: E402
from model.testrun import Breaks, RawImage, TestError, TestImage  # noqa: E402

G = layout.GLOBAL_ADDR


def load_tool(name, path):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


TEST_TOOL = load_tool("crystal_test_tool", os.path.join(TOOLS, "test"))
BUILD_TOOL = load_tool("crystal_build_tool2", os.path.join(TOOLS, "build"))


def put(path, data, mode="w"):
    with open(path, mode) as f:
        f.write(data)


def get(path, mode="r"):
    with open(path, mode) as f:
        return f.read()


def synthetic_image():
    """An image that uses most features without needing any module bytes: globals, tables, a preflight dump,
    sound, a screenshot, a wait."""
    t = TestImage("synthetic", "a synthetic image", parts=("M31",))
    t.case("globals")
    t.set(G["SIDE_Y"], 0x00018000)
    t.set(G["DELTA_X"], 0x00010000)
    t.dump(G["DELTA_X"], 20, label="globals")
    t.case("tables made by the model")
    t.call("M06")
    t.dump(layout.TABLES["SIN"], 1100, label="preflight:M06")
    t.case("sound")
    t.call("M31.BEEP", 1356, 2)
    t.sync()
    t.call("M31.TICK")
    t.call("M31.TICK")
    t.call("M31.BEEP", 0, 5)
    t.sync(wait_ms=120)
    t.expect_gap(1, 2, 120, 80)
    t.case("screen")
    t.fill(layout.TABLES["BACKBUF"], 9, 64000)
    t.blit()
    t.sync(screenshot=True)
    t.end()
    return t


class SelftestOfEveryModuleTest(unittest.TestCase):
    def test_every_module_test_passes_its_selftest(self):
        ids = tests.module_ids()
        self.assertTrue({"M00", "M02", "T01"} <= set(ids))
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = TEST_TOOL.selftest(ids, out=print)
        self.assertEqual(rc, 0, buf.getvalue())

    def test_synthetic_image_selftest_catches_everything(self):
        t = synthetic_image()
        d = tempfile.mkdtemp()
        try:
            ok, lines = compare.selftest_image(t, d, None, "synthetic")
        finally:
            shutil.rmtree(d, ignore_errors=True)
        text = "\n".join(lines)
        self.assertTrue(ok, text)
        self.assertIn("a missing speaker event", text)
        self.assertIn("a changed preflight DUMP byte", text)
        self.assertIn("a wrong time between syncs", text)


class EncodeTests(unittest.TestCase):
    def test_command_layout(self):
        t = TestImage("e", "encode")
        t.call(0xA700, 5, 6)
        t.dump(0x5900, 24)
        t.copy(0x5920, 0x5900, 7)
        t.set(0x5904, 0xFFFFFFFF)
        t.setb(0x5905, 0x1AB)
        t.fill(0x5906, 0x7F, 10)
        t.blit()
        t.sync()
        t.idpal()
        t.end()
        b = t.encode()
        self.assertEqual(len(b), 10 * 16)
        cmds = [struct.unpack_from("<4I", b, 16 * i) for i in range(10)]
        self.assertEqual(cmds[0], (1, 0xA700, 5, 6))
        self.assertEqual(cmds[1], (2, 0x5900, 24, 0))
        self.assertEqual(cmds[2], (3, 0x5920, 0x5900, 7))          # COPY: a = destination, b = source, c = count
        self.assertEqual(cmds[3], (4, 0x5904, 0xFFFFFFFF, 0))
        self.assertEqual(cmds[4], (5, 0x5905, 0x1AB, 0))
        self.assertEqual(cmds[5], (6, 0x5906, 0x7F, 10))           # FILL: a = address, b = byte, c = count
        self.assertEqual(cmds[6], (7, 0, 0, 0))
        self.assertEqual(cmds[7], (8, 1, 0, 0))                    # SYNC: a = number
        self.assertEqual(cmds[8], (9, 0, 0, 0))
        self.assertEqual(cmds[9], (0, 0, 0, 0))

    def test_end_is_added_and_bad_op_ends_the_list(self):
        t = TestImage("e", "x")
        t.set(0x5900, 1)
        self.assertEqual(struct.unpack_from("<4I", t.encode(), 16), (0, 0, 0, 0))
        t = TestImage("e", "x")
        t.bad_op(0x2A)
        self.assertEqual(len(t.encode()), 16)
        self.assertEqual(struct.unpack("<4I", t.encode()), (0x2A, 0, 0, 0))
        with self.assertRaises(TestError):
            t.bad_op(5)

    def test_limit_of_320_commands_including_end(self):
        t = TestImage("e", "x")
        for _ in range(319):
            t.set(0x5900, 1)
        self.assertEqual(len(t.encode()), 320 * 16)               # 319 + the automatic END
        t.end()
        self.assertEqual(len(t.encode()), 320 * 16)
        with self.assertRaises(TestError):
            t.set(0x5900, 1)

    def test_call_names_and_unknown_entry(self):
        t = TestImage("e", "x")
        t.call("M19")
        t.call("M10.DRAW_NUM", 5)
        t.call("TEXT.DRAW_NUM", 5)
        self.assertEqual(t.commands[0].a, layout.MODULE_BY_ID["M19"]["slot"])
        self.assertEqual(t.commands[1].a, 0x8A08)
        self.assertEqual(t.commands[2].a, 0x8A08)
        with self.assertRaises(TestError) as cm:
            t.call("M99")
        self.assertIn("no entry named", str(cm.exception))

    def test_fixture_area(self):
        t = TestImage("e", "x")
        a = t.put(b"\x01\x02\x03")
        b = t.put(b"\x04", at=0xA740)
        self.assertEqual((a, b), (0xA700, 0xA740))
        self.assertEqual(t.put(b"\x05"), 0xA750)                  # next free, 16-aligned
        fx = t.fixture_bytes()
        self.assertEqual(fx[0:3], b"\x01\x02\x03")
        self.assertEqual(fx[0x40], 4)
        with self.assertRaises(TestError):
            t.put(b"x" * 10, at=0xA73C)                           # overlaps
        with self.assertRaises(TestError):
            t.put(b"x" * 10, at=0xAFFC)                           # past the area

    def test_placeholder_image_has_cc_in_slots_and_data_in_place(self):
        t = TestImage("e", "x", parts=("D01",), substitute={"D01": "01 02 03 04\n"})
        t.put(b"\xAA", at=0xA700)
        t.dump(0xA300, 4)
        img = t.placeholder_image()
        self.assertEqual(len(img), layout.IMAGE_SIZE)
        self.assertEqual(img[0x8200 - 0x7C00], 0xCC)               # SYS slot: CC, never program bytes
        self.assertEqual(img[0xA300 - 0x7C00:0xA304 - 0x7C00], b"\x01\x02\x03\x04")
        self.assertEqual(img[0xA700 - 0x7C00], 0xAA)
        self.assertEqual(img[0xB000 - 0x7C00:0xB000 - 0x7C00 + 16], t.encode()[:16])
        self.assertEqual(t.simulate().segments[1].dump.data, b"\x01\x02\x03\x04")

    def test_expect_bytes_tells_the_model_without_changing_the_image(self):
        t = TestImage("e", "x")
        t.expect_bytes(0xA300, b"\x07\x08")
        t.dump(0xA300, 2)
        self.assertEqual(t.simulate().segments[1].dump.data, b"\x07\x08")
        self.assertEqual(t.placeholder_image()[0xA300 - 0x7C00], 0xCC)

    def test_build_args_name_every_part(self):
        t = TestImage("e", "x", parts=("M06",), substitute={"D01": "00\n"})
        t.put(b"\x01")
        t.at_hex(0x9FFC, "tests/fixtures/marker_9ffc.hex")
        d = tempfile.mkdtemp()
        try:
            args = t.build_args(d, os.path.join(d, "i.img"), "src", "M06")
            s = " ".join(args)
            for part in ("--use M00", "--use T01", "--use M02", "--use M06", "--use D01=", "--at 0x9FFC=", "--fixture", "--descriptor"):
                self.assertIn(part, s)
            self.assertTrue(os.path.exists(os.path.join(d, "descriptor.bin")))
            self.assertTrue(os.path.exists(os.path.join(d, "fixture.bin")))
        finally:
            shutil.rmtree(d, ignore_errors=True)


class PlanTests(unittest.TestCase):
    def test_plan_lists_sync_steps(self):
        t = TestImage("p", "x")
        t.sync(screenshot=True)
        t.sync(keys=[testrun.tap("W"), testrun.make("Left")], wait_ms=250)
        t.sync(screenshot="after-key")
        p = t.plan()
        self.assertEqual(p["syncs"]["1"], [{"screenshot": "s1"}])
        self.assertEqual(p["syncs"]["2"], [{"keys": ["11", "91", "E0", "4B"]}, {"wait_ms": 250}])
        self.assertEqual(p["syncs"]["3"], [{"screenshot": "after-key"}])
        self.assertEqual(p["stop"]["text"], "HALT\n")
        self.assertFalse(p["expect_crash"])
        self.assertGreaterEqual(p["timeout_ms"], 30000 + 250)
        json.dumps(p)

    def test_keys_reach_the_models_keyboard(self):
        t = TestImage("p", "x")
        t.sync(keys=[testrun.tap("W")])
        t.call("M04")
        t.dump(G["KEYS"] + 0x11, 1)
        t.dump(G["KEYS_HIT"] + 0x11, 1)
        e = t.simulate()
        dumps = [s.dump.data for s in e.segments if s.kind == "dump"]
        self.assertEqual(dumps, [b"\x00", b"\x01"])               # make then break: not held, but hit

    def test_global_helpers(self):
        t = TestImage("p", "x")
        t.set_global("SIDE_Y", 5)
        t.set_global("BOOT_DRIVE", 0x1FF)
        t.dump_globals("DELTA_X", "STEP_X")
        c = t.commands
        self.assertEqual((c[0].op, c[0].a, c[0].b), (4, G["SIDE_Y"], 5))
        self.assertEqual((c[1].op, c[1].a), (5, G["BOOT_DRIVE"]))
        self.assertEqual((c[2].a, c[2].b), (G["DELTA_X"], G["STEP_X"] + 4 - G["DELTA_X"]))
        with self.assertRaises(TestError):
            t.dump_globals("STEP_X", "DELTA_X")
        with self.assertRaises(TestError):
            t.set_global("KEYS", 1)

    def test_duplicate_screenshot_names_are_refused(self):
        t = TestImage("p", "x")
        t.sync(screenshot="a")
        with self.assertRaises(TestError):
            t.sync(screenshot="a")
        with self.assertRaises(TestError):
            t.sync(screenshot="bad name")

    def test_plan_is_accepted_by_tools_run(self):
        # only the field names are checked here (tools/run rejects unknown fields)
        t = TestImage("p", "x")
        t.sync(screenshot=True)
        run = get(os.path.join(TOOLS, "run"))
        for key in t.plan():
            self.assertIn("'%s'" % key, run)
        self.assertIn("'idle_ms'", run)


class SimulationTests(unittest.TestCase):
    def test_expected_text_of_a_small_image(self):
        t = TestImage("s", "x")
        t.set(0x5900, 0x04030201)
        t.dump(0x5900, 20)
        t.call("M02.HEX32", 0xABCD)
        t.call("M02.PUTC", 10)
        e = t.simulate()
        self.assertEqual(e.text(), "T\nD 00005900:\n01 02 03 04 00 00 00 00 00 00 00 00 00 00 00 00 \n"
                                   "00 00 00 00 \n0000ABCD\nEND\n\nHALT\n")

    def test_unknown_bytes_are_masked(self):
        t = TestImage("s", "x")
        t.call("M03.PACE_INIT")
        t.dump(G["PACE_LAST"] - 4, 12, ignore=("FRAME",))
        e = [s for s in t.simulate().segments if s.kind == "dump"][0].dump
        self.assertEqual(list(e.mask), [1] * 4 + [0] * 4 + [1] * 4)
        t = TestImage("s", "x")
        t.dump(0x1000, 8, ignore=("FRAME",))
        self.assertEqual(list([s for s in t.simulate().segments if s.kind == "dump"][0].dump.mask), [1] * 4 + [0] * 4)

    def test_routine_that_breaks_the_rules_gives_a_pattern_line(self):
        t = TestImage("s", "x")
        t.model_routine(0xA740, lambda m, regs: Breaks(esp=-4, df=True, x87=1), "BAD")
        t.call(0xA740)
        segs = t.simulate().segments
        pat = [s for s in segs if s.kind == "pattern"][0]
        self.assertEqual(pat.sample, "C! 0009EFFC 00000446 00003FFF\n")
        self.assertTrue(pat.regex.match(pat.sample))

    def test_hud_modules_may_leave_any_pen_behind(self):
        img = tests.images("M28")[0]
        exp = img.simulate()
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        run = compare.perfect_run(exp, img.plan(), d)
        seg = [g for g in exp.segments if g.kind == "dump" and g.dump.label.startswith("globals after")][0]
        head = "D %08X:\n" % seg.dump.addr
        at = run["serial_text"].index(head) + len(head)
        n = layout.GLOBAL_ADDR["DRAW_X"] - seg.dump.addr
        self.assertEqual(seg.dump.mask[n:n + 16], bytes(16))             # DRAW_X .. DRAW_SCALE are not compared
        self.assertEqual(seg.dump.mask[layout.GLOBAL_ADDR["RECT_W"] - seg.dump.addr], 1)   # RECT_W is
        text = run["serial_text"]
        line_at = at + (n // 16) * 49 + (n % 16) * 3
        run = dict(run)
        run["serial_text"] = text[:line_at] + "EE" + text[line_at + 2:]
        rep = compare.compare(exp, run, d, None, None, "x")
        self.assertTrue(rep.passed, rep.text())

    def test_a_count_of_zero_is_refused_for_copy_and_fill(self):
        t = TestImage("s", "x")
        with self.assertRaises(TestError):
            t.copy(0x5900, 0x5A00, 0)
        with self.assertRaises(TestError):
            t.fill(0x5900, 1, 0)
        t.dump(0x5900, 0)                      # SYS.DUMP defines ECX = 0

    def test_sync_screenshot_and_idpal(self):
        t = TestImage("s", "x")
        t.fill(layout.TABLES["BACKBUF"], 4, 64000)
        t.blit()
        t.sync(screenshot=True)
        t.idpal()
        t.sync(screenshot=True)
        e = t.simulate()
        s1, s2 = e.shots
        self.assertFalse(s1.idpal)
        self.assertEqual(tuple(s1.palette[4]), (168, 0, 0))        # BIOS default palette colour 4
        self.assertTrue(s2.idpal)
        self.assertEqual(tuple(s2.palette[70]), (24, 7, 0))   # index 70 = (70 & 63, 70 >> 6, 0) = DAC (6, 1, 0)
        self.assertEqual(s2.indices, bytes([4]) * 64000)

    def test_sound_events_per_interval_are_normalized(self):
        t = TestImage("s", "x")
        t.call("M31.BEEP", 1356, 1)
        t.sync()
        t.call("M31.TICK")
        t.call("M31.BEEP", 0, 3)
        e = t.simulate()
        self.assertEqual(e.speaker, [[("on", 1356)], [("off",), ("on", 65535)]])

    def test_model_error_is_a_test_error(self):
        t = TestImage("s", "x")
        t.dump(0xFFFFF, 1)
        t.call("M08.DRAW_CHAR", 200)                               # glyph codes are 0-127
        with self.assertRaises(TestError):
            t.simulate()


class ReportNamingTests(unittest.TestCase):
    def test_globals_tables_cells_and_addresses_are_named(self):
        g = layout.GLOBAL_ADDR["SIDE_Y"]
        exp = bytes([0x00, 0x80, 0x01, 0x00])
        got = bytes(4)
        lines, n = compare.describe_dump_diffs(g, exp, got, b"\x01" * 4)
        self.assertEqual(lines, ["SIDE_Y expected 00018000 got 00000000"])
        self.assertEqual(n, 2)
        sin = layout.TABLES["SIN"] + 4 * 256
        lines, _ = compare.describe_dump_diffs(sin, b"\x00\x00\x01\x00", b"\xFF\xFF\x00\x00", b"\x01" * 4)
        self.assertEqual(lines, ["SIN[256] expected 00010000 got 0000FFFF"])
        camx = layout.TABLES["CAMX"] + 4 * 7
        lines, _ = compare.describe_dump_diffs(camx, b"\x01\x00\x00\x00", b"\x02\x00\x00\x00", b"\x01" * 4)
        self.assertEqual(lines, ["CAMX[7] expected 00000001 got 00000002"])
        lines, _ = compare.describe_dump_diffs(layout.TABLES["MAP"] + 5 * 24 + 3, b"\x05", b"\x00", b"\x01")
        self.assertEqual(lines, ["MAP cell (x=3, y=5) expected 05 got 00"])
        lines, _ = compare.describe_dump_diffs(layout.TABLES["BACKBUF"] + 7 * 320 + 100, b"\x04", b"\x05", b"\x01")
        self.assertEqual(lines, ["BACKBUF pixel (x=100, y=7) expected 04 got 05"])
        lines, _ = compare.describe_dump_diffs(layout.TEXTURES[3] + 5 * 64 + 9, b"\x04", b"\x05", b"\x01")
        self.assertEqual(lines, ["texture 3 texel (u=9, v=5) expected 04 got 05"])
        lines, _ = compare.describe_dump_diffs(layout.TABLES["SHADE"] + 3 * 256 + 17, b"\x04", b"\x05", b"\x01")
        self.assertEqual(lines, ["SHADE[level 3, colour 17] expected 04 got 05"])
        lines, _ = compare.describe_dump_diffs(0x5904, b"\x78\x56\x34\x12", bytes(4), b"\x01" * 4)
        self.assertEqual(lines, ["address 0x5904 expected 78 56 34 12 got 00 00 00 00"])
        lines, _ = compare.describe_dump_diffs(layout.GLOBAL_ADDR["KEYS"] + 0x1E, b"\x01", b"\x00", b"\x01")
        self.assertEqual(lines, ["KEYS[0x1E] expected 01 got 00"])

    def test_masked_bytes_are_not_compared(self):
        lines, n = compare.describe_dump_diffs(0x5900, b"\x01\x02", b"\x09\x02", b"\x00\x01")
        self.assertEqual((lines, n), ([], 0))

    def test_dump_report_limits_lines_and_counts(self):
        t = TestImage("r", "x")
        t.dump(layout.TABLES["SIN"], 400)
        exp, plan, d, run = self._perfect(t)
        res = self._mutate_text(run, lambda text: re.sub(r"(?m)^(\d\d \d\d \d\d \d\d )", "FF FF FF FF ", text))
        rep = compare.compare(exp, res, d, None, None, "x")
        self.assertIn("dump", rep.kinds())
        f = [f for f in rep.findings if f.kind == "dump"][0]
        self.assertLessEqual(len(f.lines), compare.MAX_LINES + 3)
        self.assertTrue(any("more differences" in ln for ln in f.lines), f.lines)
        self.assertTrue(any(ln.startswith("SIN[") and " expected " in ln for ln in f.lines))

    def test_globals_that_match_are_listed_as_ok(self):
        t = TestImage("r", "x")
        t.set(G["SIDE_Y"], 0x18000)
        t.dump(G["DELTA_X"], 20)
        exp, plan, d, run = self._perfect(t)
        text = run["serial_text"]
        # SIDE_Y is at dump offset 12: change its second byte
        at = text.index("D 0000104C:\n") + len("D 0000104C:\n") + 12 * 3
        res = self._mutate_text(run, lambda s: s[:at + 3] + "00" + s[at + 5:])
        rep = compare.compare(exp, res, d, None, None, "x")
        out = rep.text()
        self.assertIn("SIDE_Y expected 00018000 got 00010000", out)
        self.assertIn("ok: DELTA_X, DELTA_Y, SIDE_X, STEP_X", out)

    def test_preflight_blames_the_dependency(self):
        t = TestImage("r", "x")
        t.call("M06")
        t.dump(layout.TABLES["SIN"], 16, label="preflight:M06")
        exp, plan, d, run = self._perfect(t)
        res = self._mutate_text(run, lambda s: s.replace("00 00 00 00 ", "01 00 00 00 ", 1))
        out = compare.compare(exp, res, d, None, None, "x").text()
        self.assertIn("dependency M06 produced wrong data; retest M06", out)
        self.assertIn("not a fault of the module under test", out)

    def test_gap_difference_against_a_reference_interval(self):
        t = TestImage("s", "x")
        a = t.sync(wait_ms=30)
        b = t.sync(wait_ms=30)
        c = t.sync(wait_ms=30)
        d = t.sync(wait_ms=30)
        t.expect_gap_diff(a, b, c, d, 40)
        exp, plan, dd, run = self._perfect(t)
        self.assertTrue(compare.compare(exp, run, dd, None, None, "x").passed)
        slow = dict(run)
        slow["syncs"] = [dict(x) for x in run["syncs"]]
        for x in slow["syncs"]:
            if x["number"] == d:
                x["t"] += 100
        out = compare.compare(exp, slow, dd, None, None, "x").text()
        self.assertIn("reference interval", out)
        self.assertIn("waits when it should return at once", out)
        with self.assertRaises(TestError):
            u = TestImage("u", "x")
            u.sync()
            u.expect_gap_diff(1, 2, 3, 4, 10)
            u.simulate()

    def test_cbang_checks_the_esp_against_the_runs_other_lines(self):
        t = TestImage("s", "x")
        t.model_routine(0xA750, lambda m, regs: Breaks(esp=-4), "A")
        t.model_routine(0xA760, lambda m, regs: Breaks(df=True), "B")
        t.call(0xA750)
        t.call(0xA760)
        exp, plan, d, run = self._perfect(t)
        self.assertEqual(run["serial_text"].count("C! "), 2)
        ok = compare.compare(exp, run, d, None, None, "x")
        self.assertTrue(ok.passed, ok.text())
        bad = self._mutate_text(run, lambda s: s.replace("C! 0009F000", "C! 0009EFFC"))
        out = compare.compare(exp, bad, d, None, None, "x").text()
        self.assertIn("check failed: ESP is equal to TESTRUN's own ESP", out)

    def test_hang_names_last_output_and_commands(self):
        t = TestImage("r", "x")
        t.dump(0x5900, 4)
        t.call("M31.TICK", note="the suspect")
        t.set(0x5900, 1)
        t.dump(0x5900, 4)
        exp, plan, d, run = self._perfect(t)
        cut = run["serial_text"].index("D 00005900:\n", 20)
        run = dict(run)
        run["serial_text"] = run["serial_text"][:cut]
        run["serial_bytes_times"] = run["serial_bytes_times"][:cut]
        run["status"], run["reason"] = "hang", "no serial output for 5000 ms"
        run["hang"] = {"kind": "idle", "limit_ms": 5000}
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("HANG", out)
        self.assertIn("No serial byte arrived for 5000 ms", out)
        self.assertIn("last output received", out)
        self.assertIn("command 2: CALL M31 SOUND.TICK", out)
        self.assertIn("most likely: the only CALL", out)

    def test_cbang_names_the_call(self):
        t = TestImage("r", "x")
        t.call("M31.TICK")
        t.dump(0x5900, 4)
        exp, plan, d, run = self._perfect(t)
        res = self._mutate_text(run, lambda s: s.replace("D 00005900", "C! 0009EFF8 00000446 00003FFF\nD 00005900"))
        out = compare.compare(exp, res, d, None, None, "x").text()
        self.assertIn("C! LINE", out)
        self.assertIn("8 bytes lower than BOOT's 0009F000", out)
        self.assertIn("direction flag: SET", out)
        self.assertIn("1 value(s) left on the x87", out)
        self.assertIn("command 1: CALL M31 SOUND.TICK", out)

    def test_pixel_report_has_rows_and_pictures(self):
        t = TestImage("r", "x")
        t.fill(layout.TABLES["BACKBUF"], 4, 64000)
        t.blit()
        t.sync(screenshot=True)
        exp, plan, d, run = self._perfect(t)
        p = os.path.join(d, "s1.rgb")
        b = bytearray(get(p, "rb"))
        for o in [3 * (20 * 320 + x) for x in range(10, 15)] + [3 * (21 * 320 + 100)]:
            b[o:o + 3] = bytes((0, 168, 0))                         # the colour of palette index 2
        put(p, b, "wb")
        rep = compare.compare(exp, run, d, None, None, "x")
        out = rep.text()
        self.assertIn("6 of 64000 pixels differ; bounding box x 10-100, y 20-21", out)
        self.assertIn("row 20, x 10-14: expected index 4 (168,0,0) got index 2", out)
        self.assertIn("row 21, x 100: expected index 4", out)
        self.assertTrue(os.path.getsize(os.path.join(d, "s1.expected.png")) > 100)
        self.assertTrue(os.path.getsize(os.path.join(d, "s1.diff.png")) > 100)

    def test_idpal_pixels_are_reported_as_indices(self):
        t = TestImage("r", "x")
        t.fill(layout.TABLES["BACKBUF"], 70, 64000)
        t.idpal()
        t.blit()
        t.sync(screenshot=True)
        exp, plan, d, run = self._perfect(t)
        p = os.path.join(d, "s1.rgb")
        b = bytearray(get(p, "rb"))
        o = 3 * (5 * 320 + 6)
        b[o], b[o + 1] = 39, 0                                      # index 9 as the canvas shows it
        put(p, b, "wb")
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("row 5, x 6: expected index 70 got index 9", out)

    def test_breadcrumb_messages(self):
        t = TestImage("r", "x")
        exp, plan, d, run = self._perfect(t)
        for text, words in (("", "nothing was received"), ("BD", "'D' did not follow" if False else "BOOT got as far as 'D'"),
                            ("BDE", "disk read failed"), ("BDFVT", "BOOT got as far as 'V'")):
            run2 = dict(run)
            run2["serial_text"] = text
            run2["status"] = "hang"
            out = compare.compare(exp, run2, d, None, None, "x").text()
            self.assertIn("BOOT breadcrumbs", out)
            self.assertIn(words, out)

    def test_gap_report(self):
        t = TestImage("r", "x")
        t.sync()
        t.sync()
        t.expect_gap(1, 2, 1000, 50)
        exp, plan, d, run = self._perfect(t)
        run["syncs"][1]["t"] = run["syncs"][0]["t"] + 1200
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("TIMING: sync 1 to sync 2 took 1200 ms, expected 1000 ms", out)

    def test_speaker_normalization(self):
        ev = [{"t": 51.0, "event": "enable", "args": None}, {"t": 51.2, "event": "update", "args": [0, 2048]},
              {"t": 53.0, "event": "disable", "args": None},
              {"t": 600.0, "event": "update", "args": [3, 0]}, {"t": 600.0, "event": "update", "args": [3, 1356]},
              {"t": 600.1, "event": "enable", "args": None}, {"t": 900.0, "event": "disable", "args": None}]
        got = compare.normalize_speaker(ev, 480.0)
        self.assertEqual([e for _t, e in got], [("on", 1356), ("off",)])

    def test_speaker_difference_is_reported_per_interval(self):
        t = TestImage("r", "x")
        t.call("M31.BEEP", 1356, 6)
        t.sync()
        t.call("M31.BEEP", 2712, 6)
        exp, plan, d, run = self._perfect(t)
        run["speaker"] = [e for e in run["speaker"] if not (e["event"] == "update" and e["args"][1] == 2712)
                          and not (e["event"] == "enable" and e["t"] > run["syncs"][0]["t"])]
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("SPEAKER EVENTS differ after sync 1", out)
        self.assertIn("expected: on (reload 2712", out)
        self.assertIn("got:      no events", out)

    # -- helpers --------------------------------------------------------------------------------

    def _perfect(self, t):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        exp = t.simulate()
        plan = t.plan()
        run = compare.perfect_run(exp, plan, d)
        return exp, plan, d, run

    def _mutate_text(self, run, fn):
        r = dict(run)
        r["serial_text"] = fn(run["serial_text"])
        n = len(r["serial_text"])
        r["serial_bytes_times"] = (run["serial_bytes_times"] + [run["serial_bytes_times"][-1]] * n)[:n]
        return r


class CrashLocationTests(unittest.TestCase):
    TEXT = "BD 8B\n\n45 FC 89\n50 zz 04\n   C3\n"

    def test_line_of_offset_counts_like_the_ruler(self):
        # tokens: BD 8B | (blank) | 45 FC 89 | 50 (zz is not counted) 04 | C3
        self.assertEqual(compare.line_of_offset(self.TEXT, 0)[:3], (1, "BD 8B", 0))
        self.assertEqual(compare.line_of_offset(self.TEXT, 1)[:3], (1, "BD 8B", 1))
        self.assertEqual(compare.line_of_offset(self.TEXT, 2)[:3], (3, "45 FC 89", 0))
        self.assertEqual(compare.line_of_offset(self.TEXT, 4)[:3], (3, "45 FC 89", 2))
        self.assertEqual(compare.line_of_offset(self.TEXT, 5)[0], 4)
        self.assertEqual(compare.line_of_offset(self.TEXT, 6)[0], 4)
        self.assertEqual(compare.line_of_offset(self.TEXT, 7)[0], 5)
        self.assertIsNone(compare.line_of_offset(self.TEXT, 8))

    def test_same_lines_as_tools_build_ruler(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "M04.hex")
        text = "BD 00 84 00 00\nFF D5\n\n8B 05 20 10 00 00\nC3\n"
        put(p, text)
        buf = io.StringIO()
        with redirect_stdout(buf):
            BUILD_TOOL.main(["ruler", p])
        for ln in buf.getvalue().splitlines():
            m = re.match(r"\s*(\d+)\s+0x([0-9A-F]{4})\s+\+\s*(\d+)\s+(.*)$", ln)
            if m and m.group(4).strip():
                line_no, off = int(m.group(1)), int(m.group(3))
                self.assertEqual(compare.line_of_offset(text, off)[0], line_no, ln)
        self.assertEqual(compare.line_of_offset(text, 5)[:2], (2, "FF D5"))

    def _parts(self):
        return [{"label": "M21 COLUMN_DRAW", "id": "M21", "start": 0x9600, "slot_end": 0x9800, "used": None, "path": "src/M21.hex"},
                {"label": "M23 CAMERA", "id": "M23", "start": 0x9900, "slot_end": 0x9A00, "used": None, "path": "src/M23.hex"}]

    def test_crash_inside_the_code_names_the_line(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        put(os.path.join(d, "M21.hex"), "BD 00 96 00 00\nFF D5\n8B 05 20 10 00 00\nC3\n")
        # offset 8 is the 'B' of 8B 05 ... line 3 starts at offset 7: bytes 8B(7) 05(8): EIP at offset 8 = 0x9608
        lines = compare.locate_crash(0x9608, self._parts(), {"M21": 14}, d)
        text = "\n".join(lines)
        self.assertIn("M21 COLUMN_DRAW", text)
        self.assertIn("offset 8 from the slot start", text)
        self.assertIn("src/M21.hex line 3 holds that byte", text)
        self.assertIn("8B 05 20 10 00 00", text)

    def test_crash_in_padding_is_a_stray_jump(self):
        lines = compare.locate_crash(0x9651, self._parts(), {"M21": 14}, None)       # CC at 0x9650, offset 80
        text = "\n".join(lines)
        self.assertIn("offset 80", text)
        self.assertIn("past its last byte", text)
        self.assertIn("A jump went astray", text)

    def test_crash_just_after_the_last_byte_means_a_missing_ret(self):
        lines = compare.locate_crash(0x960F, self._parts(), {"M21": 14}, None)       # CC at 0x960E = offset 14 = size
        text = "\n".join(lines)
        self.assertIn("ran off the end of the module", text)

    def test_crash_outside_every_part(self):
        text = "\n".join(compare.locate_crash(0x9A81, self._parts(), {"M21": 14}, None))
        self.assertIn("not inside any part", text)

    def test_the_two_x_line_layouts(self):
        self.assertEqual(compare.parse_crash(["00007FF1", "00000008", "00000002", "00000000"]),
                         {"eip": 0x7FF1, "eflags": 2, "code": None, "extra": 0})
        self.assertEqual(compare.parse_crash(["00000000", "00009607", "00000008", "00010046"]),
                         {"eip": 0x9607, "eflags": 0x10046, "code": 0, "extra": None})
        self.assertIsNone(compare.parse_crash(["1", "2", "3", "4"]))

    def test_crash_report_in_a_run(self):
        t = TestImage("r", "x", parts=("M31",))
        t.dump(0x5900, 4)
        t.call("M31.TICK")
        t.dump(0x5900, 4)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        exp = t.simulate()
        run = compare.perfect_run(exp, t.plan(), d)
        text = run["serial_text"]
        cut = text.index("D 00005900", text.index("D 00005900") + 5)
        run["serial_text"] = text[:cut] + "X 00000000 0000A207 00000008 00010046\n"
        run["serial_bytes_times"] = (run["serial_bytes_times"] + [1.0] * 100)[:len(run["serial_text"])]
        run["status"] = "crash"
        out = compare.compare(exp, run, d, {"M31": 14}, None, "x").text()
        self.assertIn("CRASH (BOOT's handler reported it)", out)
        self.assertIn("error code: 00000000", out)
        self.assertIn("M31 SOUND", out)
        self.assertIn("offset 7 from the slot start", out)
        self.assertIn("command 2: CALL M31 SOUND.TICK", out)


class ToolTests(unittest.TestCase):
    """tools/test with temporary src/ and build/ folders and a faked tools/run."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.src = os.path.join(self.tmp, "src")
        self.build = os.path.join(self.tmp, "build")
        os.makedirs(self.src)

    def args(self, **kw):
        a = type("A", (), {})()
        a.src, a.build, a.describe, a.image, a.verbose = self.src, self.build, False, None, False
        a.__dict__.update(kw)
        return a

    def run_tool(self, mid, **kw):
        lines = []
        rc = TEST_TOOL.test_module(self.args(**kw), mid, out=lines.append)
        return rc, "\n".join(lines)

    def write_boot(self):
        put(os.path.join(self.src, "M00.hex"), "00 " * 510 + "55 AA\n")

    def record(self, mid, good=True):
        os.makedirs(os.path.join(self.build, "passed"), exist_ok=True)
        h = TEST_TOOL.sha256_file(os.path.join(self.src, mid + ".hex"))
        put(os.path.join(self.build, "passed", mid), (h if good else "0" * 64) + "\n")

    def test_missing_module_file_is_said_plainly(self):
        rc, out = self.run_tool("M00")
        self.assertEqual(rc, 2)
        self.assertIn("the module file", out)
        self.assertIn("is missing", out)

    def test_unknown_module_and_missing_test(self):
        self.assertIn("not a module id", self.run_tool("M99")[1])
        rc, out = self.run_tool("M01")                       # MAIN has its test now: only its file is missing
        self.assertEqual(rc, 2)
        self.assertIn("the module file", out)
        self.assertIn("is missing", out)
        with mock.patch.object(TEST_TOOL.tests, "load", return_value=None):
            rc, out = self.run_tool("M01")
        self.assertEqual(rc, 2)
        self.assertIn("there is no test for M01 MAIN yet", out)

    def test_dependency_without_pass_record_is_refused(self):
        put(os.path.join(self.src, "M02.hex"), "CC\n")
        rc, out = self.run_tool("M02")
        self.assertEqual(rc, 2)
        self.assertIn("M02 needs M00 to pass first: src/M00.hex does not exist yet", out)
        self.write_boot()
        rc, out = self.run_tool("M02")
        self.assertIn("M02 needs M00 to pass first: run tools/test M00", out)
        self.record("M00", good=False)
        rc, out = self.run_tool("M02")
        self.assertIn("src/M00.hex changed since it passed", out)

    def test_describe_needs_no_module_file(self):
        rc, out = self.run_tool("T01", describe=True)
        self.assertEqual(rc, 0)
        self.assertIn("Test plan for T01 TESTRUN", out)
        self.assertIn("must have passed their own tests first: M00, M02", out)
        self.assertIn("image 'ops'", out)
        self.assertIn("image 'badop'", out)

    def test_a_passing_run_writes_the_pass_record_and_a_failing_one_removes_it(self):
        self.write_boot()
        self.record("M00")
        put(os.path.join(self.src, "M02.hex"), "CC\n")
        img = tests.images("M02")[0]
        mode = {"corrupt": False}
        real = TEST_TOOL.run_tool

        def fake(argv, **kw):
            if argv[0] == TEST_TOOL.RUN:
                out = argv[argv.index("--out") + 1]
                exp = img.simulate()
                run = compare.perfect_run(exp, img.plan(), out)
                if mode["corrupt"]:
                    run["serial_text"] = run["serial_text"].replace("0123ABCD ok", "0123ABCD !b")
                with open(os.path.join(out, "result.json"), "w") as f:
                    json.dump(run, f)
                return subprocess.CompletedProcess(argv, 0, "faked", "")
            return real(argv, **kw)

        TEST_TOOL.run_tool = fake
        try:
            rc, out = self.run_tool("M02")
            self.assertEqual(rc, 0, out)
            self.assertIn("M02 PASSED", out)
            rec = get(os.path.join(self.build, "passed", "M02")).strip()
            self.assertEqual(rec, TEST_TOOL.sha256_file(os.path.join(self.src, "M02.hex")))
            self.assertTrue(os.path.exists(os.path.join(self.build, "test", "M02", "sys", "report.txt")))
            mode["corrupt"] = True
            rc, out = self.run_tool("M02")
            self.assertEqual(rc, 1, out)
            self.assertIn("M02 FAILED", out)
            self.assertIn("The fixture says this call changed: EBX", out)
            self.assertFalse(os.path.exists(os.path.join(self.build, "passed", "M02")))
        finally:
            TEST_TOOL.run_tool = real

    def test_a_preflight_failure_deletes_the_dependencys_pass_record(self):
        self.write_boot()
        put(os.path.join(self.src, "T01.hex"), "CC\n")
        put(os.path.join(self.src, "M02.hex"), "CC\n")
        put(os.path.join(self.src, "M08.hex"), "CC\n")
        put(os.path.join(self.src, "M10.hex"), "CC\n")
        for dep in ("M00", "T01", "M02", "M08"):
            self.record(dep)
        img = tests.images("M10")[0]
        real = TEST_TOOL.run_tool

        def fake(argv, **kw):
            if argv[0] == TEST_TOOL.RUN:
                out = argv[argv.index("--out") + 1]
                exp = img.simulate()
                run = compare.perfect_run(exp, img.plan(), out)
                seg = next(g for g in exp.segments if g.kind == "dump" and g.dump.label.startswith("preflight:"))
                head = "D %08X:\n" % seg.dump.addr
                at = run["serial_text"].index(head) + len(head)
                run["serial_text"] = run["serial_text"][:at] + "FF" + run["serial_text"][at + 2:]
                with open(os.path.join(out, "result.json"), "w") as f:
                    json.dump(run, f)
                return subprocess.CompletedProcess(argv, 0, "faked", "")
            return real(argv, **kw)

        TEST_TOOL.run_tool = fake
        try:
            rc, out = self.run_tool("M10", image=img.name)
        finally:
            TEST_TOOL.run_tool = real
        self.assertEqual(rc, 1, out)
        self.assertIn("PREFLIGHT FAILED: dependency M00 produced wrong data", out)
        self.assertIn("M00's pass record build/passed/M00 is deleted", out)
        self.assertFalse(os.path.exists(os.path.join(self.build, "passed", "M00")))
        self.assertTrue(os.path.exists(os.path.join(self.build, "passed", "M02")))

    def test_command_line(self):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "test"), "T01", "--describe"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Test plan for T01", r.stdout)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, "test"), "M00", "--src", self.src, "--build", self.build],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is missing", r.stdout)
        self.assertTrue(os.access(os.path.join(TOOLS, "test"), os.X_OK))


class BootstrapDefinitionTests(unittest.TestCase):
    def test_boot_test_expects_the_fixture_outputs(self):
        img = tests.images("M00")[0]
        e = img.simulate()
        self.assertEqual("".join(s.render() for s in e.segments[:3]),
                         "M000C8280 00 0009F000\nK 44332211 88776655 CCBBAA99\nS 00000001\n")
        x = e.segments[3]
        self.assertTrue(x.regex.match("X 00007FF1 00000008 00000002 00000000\n"))
        self.assertTrue(x.regex.match("X 00007FF1 00000008 00000046 0009F000\n"))
        self.assertIsNone(x.regex.match("X 00007FF2 00000008 00000002 00000000\n"))
        self.assertEqual(e.segments[4].kind, "prefix")
        plan = img.plan()
        self.assertTrue(plan["expect_crash"])
        self.assertEqual(plan["stop"], {"text": "BDFVP", "occurrence": 2, "extra_ms": 300})
        self.assertEqual(plan["syncs"], {"1": [{"screenshot": "one"}]})
        shot = e.shots[0]
        self.assertEqual(shot.indices, bytes([4]) * 64000)
        self.assertEqual(tuple(shot.palette[4]), (168, 0, 0))

    def test_boot_test_reports_a_wrong_crash_address_as_a_mismatch(self):
        img = tests.images("M00")[0]
        exp = img.simulate()
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        run = compare.perfect_run(exp, img.plan(), d)
        run["serial_text"] = run["serial_text"].replace("X 00007FF1 00000008", "X 00007FF3 00000008")
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("WRONG OUTPUT", out)
        self.assertIn("expected a line shaped like: X 00007FF1 00000008", out)
        self.assertIn("X 00007FF3", out)
        self.assertNotIn("CRASH (BOOT", out)
        # the right address but a wrong M line is a mismatch that names the field
        run = compare.perfect_run(exp, img.plan(), d)
        run["serial_text"] = run["serial_text"].replace("M000C8280 00 0009F000", "M000C8440 00 0009F000")
        out = compare.compare(exp, run, d, None, None, "x").text()
        self.assertIn("FONT_PTR (dword at 0x1000): expected 000C8280 got 000C8440", out)
        self.assertIn("BOOT_DRIVE (byte at 0x109C): ok", out)

    def test_sys_test_expects_the_fixture_outputs(self):
        e = tests.images("M02")[0].simulate()
        self.assertEqual(e.text(), "A ok\n0123ABCD ok\nFEDC5678 ok\n"
                                   "00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n11 22 33 44 \n ok\n"
                                   "00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n ok\n ok\n\nHALT\n")

    def test_testrun_tests_use_every_op(self):
        ops = set()
        for img in tests.images("T01"):
            ops |= {c.op for c in img.final_commands()}
        self.assertTrue(set(range(10)) <= ops)
        self.assertTrue(any(op >= 10 for op in ops))
        for img in tests.images("T01"):
            self.assertLessEqual(len(img.final_commands()), 320)

    def test_testrun_fixture_models(self):
        img = tests.images("T01")[0]
        text = img.simulate().text()
        # REC saw EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0
        self.assertIn("D 00005900:\n78 56 34 12 F0 DE BC 9A F0 DE BC 9A 00 00 00 00 \n78 56 34 12 00 00 00 00 \n", text)
        self.assertNotIn("C!", "".join(s.text for s in img.simulate().segments if s.kind != "pattern"))
        pats = [s for s in img.simulate().segments if s.kind == "pattern"]
        self.assertEqual(len(pats), 7)

    def _ops_run(self):
        img = tests.images("T01")[0]
        exp = img.simulate()
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        return exp, d, compare.perfect_run(exp, img.plan(), d)

    def _cbang_lines(self, text):
        return re.findall(r"C! [0-9A-F]{8} [0-9A-F]{8} [0-9A-F]{8}\n", text)

    def _check(self, exp, d, run, fn, expect_pass=False):
        r = dict(run)
        r["serial_text"] = fn(run["serial_text"])
        n = len(r["serial_text"])
        r["serial_bytes_times"] = (run["serial_bytes_times"] + [run["serial_bytes_times"][-1]] * n)[:n]
        rep = compare.compare(exp, r, d, None, None, "T01 / ops")
        self.assertEqual(rep.passed, expect_pass, rep.text())
        return rep.text()

    def test_testrun_that_checks_only_one_rule_fails_t01(self):
        exp, d, run = self._ops_run()
        lines = self._cbang_lines(run["serial_text"])
        # BAD_ESP, BAD_DF, BAD_X87, BAD_ESP_UP, BAD, BAD, BAD_ESP
        self.assertEqual([int(l.split()[2], 16) & 0x400 != 0 for l in lines], [False, True, False, False, True, True, False])
        self.assertEqual([l.split()[3] for l in lines], ["0000FFFF", "0000FFFF", "00003FFF", "0000FFFF", "00003FFF", "00003FFF", "0000FFFF"])
        self.assertEqual([int(l.split()[1], 16) - 0x9F000 for l in lines], [-4, 0, 0, 4, -4, -4, -4])

        def only(keep):
            def fn(text):
                out, pos = text, 0
                for i, l in enumerate(lines):
                    at = out.index(l, pos)
                    if i in keep:
                        pos = at + len(l)
                    else:
                        out = out[:at] + out[at + len(l):]
                        pos = at
                return out
            return fn
        # a TESTRUN that tests only ESP, only the direction flag, only the x87 tag word: the C! line of the
        # other single faults is missing
        for name, keep in (("ESP", {0, 3, 4, 5, 6}), ("DF", {1, 4, 5}), ("x87", {2, 4, 5})):
            out = self._check(exp, d, run, only(keep))
            self.assertIn("C!", out, name)
        self._check(exp, d, run, only(set(range(7))), expect_pass=True)

    def test_testrun_that_does_not_restore_esp_or_the_flags_fails_t01(self):
        exp, d, run = self._ops_run()
        lines = self._cbang_lines(run["serial_text"])

        def edit(i, new):
            def fn(text):
                pos = 0
                for k, l in enumerate(lines):
                    at = text.index(l, pos)
                    if k == i:
                        return text[:at] + new + text[at + len(l):]
                    pos = at + len(l)
            return fn
        # the second BAD reports ESP 4 lower: TESTRUN did not restore its stack after the first one
        second_bad = lines[5].split()
        out = self._check(exp, d, run, edit(5, "C! 0009EFF8 %s %s\n" % (second_bad[2], second_bad[3])))
        self.assertIn("ESP is 4 below TESTRUN's own ESP", out)
        # DF left set (BAD_ESP after BAD) or the x87 value left (tag word)
        self._check(exp, d, run, edit(6, "C! 0009EFFC 00000446 0000FFFF\n"))
        self._check(exp, d, run, edit(6, "C! 0009EFFC 00000046 00003FFF\n"))
        # ESP reported as the saved value instead of the actual one
        self._check(exp, d, run, edit(0, "C! 0009F000 00000046 0000FFFF\n"))
        # a tolerant stack depth is fine: every ESP 0x100 lower is still a pass
        shifted = lambda text: re.sub(r"C! 0009([0-9A-F]{4})", lambda m: "C! 0009%04X" % (int(m.group(1), 16) - 0x100), text)
        self._check(exp, d, run, shifted, expect_pass=True)


if __name__ == "__main__":
    unittest.main()
