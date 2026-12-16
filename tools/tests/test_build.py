import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import layout  # noqa: E402

BUILD = os.path.join(TOOLS, "build")
_loader = importlib.machinery.SourceFileLoader("crystal_build", BUILD)
_spec = importlib.util.spec_from_loader("crystal_build", _loader)
build = importlib.util.module_from_spec(_spec)
_loader.exec_module(build)


def run(*argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = build.main(list(argv))
    return rc, buf.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.d = self._t.name
        self.src = os.path.join(self.d, "src")
        os.mkdir(self.src)

    def tearDown(self):
        self._t.cleanup()

    def w(self, name, text, sub=True):
        p = os.path.join(self.src if sub else self.d, name)
        with open(p, "w" if isinstance(text, str) else "wb") as f:
            f.write(text)
        return p


class LayoutTests(unittest.TestCase):
    def test_sizes(self):
        self.assertEqual(sum(m["max_size"] for m in layout.GAME_MODULES), 11008)
        self.assertEqual(layout.MODULE_BY_ID["M01"]["slot"], 0x7E00)
        self.assertEqual(layout.MODULE_BY_ID["D01"]["slot"], 0xA300)

    def test_json(self):
        out = subprocess.run([sys.executable, os.path.join(TOOLS, "layout.py"), "--json"],
                             capture_output=True, text=True, check=True).stdout
        import json
        j = json.loads(out)
        self.assertEqual(j["IMAGE_SIZE"], 18432)
        self.assertEqual(j["TABLES"]["TEX_ADDR"]["3"], 0x33000)


class LintTests(Base):
    def test_good(self):
        p = self.w("M04.hex", "B8 01 00\r\n\tC3  90\n")
        rc, out = run("lint", p)
        self.assertEqual(rc, 0)
        self.assertIn("M04: 5 bytes used, slot 256, 251 free", out)

    def test_letter_o(self):
        p = self.w("M04.hex", "90 90\nB8 01 0O\n")
        rc, out = run("lint", p)
        self.assertEqual(rc, 1)
        self.assertIn("%s:2:8: 'O' is not a hex digit" % p, out)
        self.assertIn("digit 0", out)

    def test_wrong_lengths_all_reported(self):
        p = self.w("M04.hex", "B8001 5 90\nZZ\n")
        rc, out = run("lint", p)
        self.assertEqual(rc, 1)
        self.assertIn("%s:1:1: token 'B8001' has 5 hex digits" % p, out)
        self.assertIn("%s:1:7: token '5' has 1 hex digit" % p, out)
        self.assertIn("%s:2:1: 'Z' is not a hex digit" % p, out)
        self.assertIn("%s:2:2: 'Z' is not a hex digit" % p, out)

    def test_too_big(self):
        p = self.w("M04.hex", " ".join(["90"] * 256) + "\n" + "90 90 90 90\n")
        rc, out = run("lint", p)
        self.assertEqual(rc, 1)
        self.assertIn("%s:2:1: M04 has 260 bytes but its slot holds 256 (4 too many)" % p, out)

    def test_exactly_full_ok(self):
        p = self.w("M04.hex", " ".join(["90"] * 256))
        self.assertEqual(run("lint", p)[0], 0)

    def test_empty(self):
        for text in ("", "  \n\n"):
            p = self.w("M04.hex", text)
            rc, out = run("lint", p)
            self.assertEqual(rc, 1)
            self.assertIn("no bytes", out)

    def test_boot_rules(self):
        good = " ".join(["00"] * 510) + " 55 AA\n"
        self.assertEqual(run("lint", self.w("M00.hex", good))[0], 0)
        rc, out = run("lint", self.w("M00.hex", " ".join(["00"] * 400) + " 55 AA\n"))
        self.assertEqual(rc, 1)
        self.assertIn("exactly 512", out)
        rc, out = run("lint", self.w("M00.hex", " ".join(["00"] * 512) + "\n"))
        self.assertIn("55 AA", out)
        rc, out = run("lint", self.w("M00.hex", " ".join(["00"] * 513) + "\n"))
        self.assertIn("513 bytes but its slot holds 512", out)

    def test_no_args_lints_src(self):
        self.w("M04.hex", "90")
        self.w("M05.hex", "9")
        rc, out = run("lint", "--src", self.src)
        self.assertEqual(rc, 1)
        self.assertIn("M04: 1 bytes used", out)
        self.assertIn("M05.hex:1:1", out)


class RulerTests(Base):
    def test_rows(self):
        p = self.w("M04.hex", "90 90\n\n  B8 01 00\n C3")
        rc, out = run("ruler", p)
        self.assertEqual(rc, 0)
        self.assertIn("base 0x8400  6 of 256 bytes used, 250 free", out)
        rows = [l for l in out.splitlines() if l[:5].strip().isdigit()]
        self.assertEqual(len(rows), 4)
        self.assertIn("0x8400", rows[0]); self.assertIn("+0", rows[0])
        self.assertIn("0x8402", rows[1]); self.assertIn("+2", rows[1])
        self.assertIn("0x8402", rows[2]); self.assertTrue(rows[2].endswith("  B8 01 00"))
        self.assertIn("0x8405", rows[3]); self.assertIn("+5", rows[3])
        self.assertIn("end   0x8406", out.splitlines()[-1])
        self.assertIn("+6", out.splitlines()[-1])

    def test_base_option(self):
        p = self.w("frag.hex", "90 90\nC3\n", sub=False)
        rc, out = run("ruler", p, "--base", "0x10")
        self.assertEqual(rc, 0)
        self.assertIn("0x0010", out); self.assertIn("0x0012", out)
        self.assertIn("end   0x0013", out)

    def test_needs_base_outside_slots(self):
        p = self.w("frag.hex", "90\n", sub=False)
        self.assertEqual(run("ruler", p)[0], 2)

    def test_errors_marked(self):
        p = self.w("M04.hex", "90 9\n90\n")
        rc, out = run("ruler", p)
        self.assertEqual(rc, 1)
        self.assertIn("M04.hex:1:4:", out)
        self.assertIn("bad token '9'", out)
        self.assertIn("end   0x8402", out)


class ImageTests(Base):
    def img(self, *argv):
        out = os.path.join(self.d, "out.img")
        rc, text = run("image", "-o", out, "--src", self.src, *argv)
        data = None
        if os.path.exists(out):
            with open(out, "rb") as f:
                data = f.read()
        return rc, text, data

    def test_use_and_fill(self):
        self.w("M02.hex", "01 02 03")
        rc, text, d = self.img("--use", "M02")
        self.assertEqual(rc, 0, text)
        self.assertEqual(len(d), 18432)
        o = 0x8200 - 0x7C00
        self.assertEqual(d[o:o + 3], bytes([1, 2, 3]))
        self.assertEqual(d[o + 3], 0xCC)
        self.assertEqual(d.count(0xCC), 18432 - 3)
        self.assertIn("0x8200-0x8202", text)

    def test_use_path_and_at(self):
        p = self.w("alt.hex", "AA BB", sub=False)
        q = self.w("pr.hex", "11 22 33", sub=False)
        rc, text, d = self.img("--use", "M03=" + p, "--at", "0xA000=" + q)
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[0x8300 - 0x7C00:][:2], b"\xAA\xBB")
        self.assertEqual(d[0xA000 - 0x7C00:][:3], b"\x11\x22\x33")

    def test_use_path_limit(self):
        p = self.w("big.hex", " ".join(["90"] * 257), sub=False)
        rc, text, d = self.img("--use", "M03=" + p)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("slot holds 256", text)

    def test_at_limits(self):
        p = self.w("pr.hex", "11 22 33", sub=False)
        rc, text, _ = self.img("--at", "0xC3FE=" + p)
        self.assertEqual(rc, 1)
        self.assertIn("slot holds 2", text)
        rc, text, _ = self.img("--at", "0xD000=" + p)
        self.assertEqual(rc, 1)
        self.assertIn("outside the image", text)
        rc, text, d = self.img("--at", "0xC3FD=" + p)
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[-3:], b"\x11\x22\x33")

    def test_fixture_descriptor(self):
        f = self.w("f.bin", bytes(range(10)) * 230 + bytes(4), sub=False)  # 2304
        c = self.w("c.bin", b"\x07" * 5120, sub=False)
        rc, text, d = self.img("--fixture", f, "--descriptor", c)
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[0xA700 - 0x7C00], 0)
        self.assertEqual(d[0xA701 - 0x7C00], 1)
        self.assertEqual(d[0xAFFF - 0x7C00], 0)
        self.assertEqual(d[0xB000 - 0x7C00:][:5120], b"\x07" * 5120)
        self.assertEqual(d[0xAFFF - 0x7C00 + 1 - 0x0], 0x07)
        big = self.w("big.bin", b"\x00" * 2305, sub=False)
        rc, text, d = self.img("--fixture", big)
        self.assertEqual(rc, 1)
        self.assertIn("1 too many", text)
        big = self.w("big2.bin", b"\x00" * 5121, sub=False)
        self.assertEqual(self.img("--descriptor", big)[0], 1)

    def test_overlap_refused(self):
        a = self.w("a.hex", "01 02 03 04", sub=False)
        b = self.w("b.hex", "05 06", sub=False)
        rc, text, d = self.img("--at", "0x9000=" + a, "--at", "0x9002=" + b)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("a.hex", text); self.assertIn("b.hex", text)
        self.assertIn("overlap at 0x9002-0x9003", text)

    def test_t01_and_m01_overlap(self):
        self.w("T01.hex", "01"); self.w("M01.hex", "02")
        rc, text, _ = self.img("--use", "T01", "--use", "M01")
        self.assertEqual(rc, 1)
        self.assertIn("overlap", text)

    def test_fixture_overlaps_module_at_area(self):
        a = self.w("a.hex", "01 02", sub=False)
        f = self.w("f.bin", b"\x00" * 4, sub=False)
        rc, text, _ = self.img("--at", "0xA701=" + a, "--fixture", f)
        self.assertEqual(rc, 1)
        self.assertIn("fixture", text)

    def test_boot_rules(self):
        short = self.w("s.hex", "01 02", sub=False)
        rc, text, _ = self.img("--at", "0x7C00=" + short)
        self.assertEqual(rc, 1)
        self.assertIn("512 bytes ending in 55 AA", text)
        self.w("M00.hex", " ".join(["00"] * 510) + " 55 AA")
        rc, text, d = self.img("--use", "M00")
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[510:512], b"\x55\xAA")
        nosig = self.w("n.hex", " ".join(["00"] * 512), sub=False)
        rc, text, _ = self.img("--at", "0x7C00=" + nosig)
        self.assertEqual(rc, 1)

    def test_lint_errors_refused(self):
        self.w("M02.hex", "0O")
        rc, text, d = self.img("--use", "M02")
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("not a hex digit", text)

    def test_unknown_and_missing(self):
        self.assertEqual(self.img("--use", "M99")[0], 1)
        self.assertEqual(self.img("--use", "M02")[0], 1)
        self.assertEqual(self.img()[0], 1)

    def test_game_requires_all_files(self):
        self.w("M02.hex", "01")
        rc, text, d = self.img("--game")
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("M03.hex is missing", text)

    def test_game_full(self):
        for m in layout.GAME_MODULES:
            if m["id"] == "M00":
                self.w("M00.hex", " ".join(["00"] * 510) + " 55 AA")
            else:
                self.w(m["id"] + ".hex", "%02X" % int(m["id"][1:] or 0))
        rc, text, d = self.img("--game")
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[0x7E00 - 0x7C00], 1)       # M01 at 0x7E00
        self.assertEqual(d[0x8200 - 0x7C00], 2)
        self.assertEqual(d[0xA300 - 0x7C00], 1)       # D01
        self.assertEqual(d[0xA700 - 0x7C00:], b"\xCC" * (18432 - 0x2B00))
        self.assertNotIn("T01", text)

    # -- --patch ----------------------------------------------------------------------------------

    def test_patch_inside_a_part(self):
        self.w("M03.hex", " ".join("%02X" % i for i in range(32)))
        stub = self.w("stub.hex", "AA BB CC", sub=False)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8310=" + stub)
        self.assertEqual(rc, 0, text)
        o = 0x8300 - 0x7C00
        self.assertEqual(d[o:o + 0x10], bytes(range(16)))
        self.assertEqual(d[o + 0x10:o + 0x13], b"\xAA\xBB\xCC")
        self.assertEqual(d[o + 0x13:o + 0x20], bytes(range(0x13, 0x20)))
        self.assertIn("patch 0x8310-0x8312", text)
        self.assertIn("3 bytes", text)
        self.assertIn("over M03 PRESENT", text)
        self.assertIn("stub.hex", text)

    def test_patch_one_byte_says_byte(self):
        self.w("M03.hex", "01 02 03")
        one = self.w("one.hex", "FF", sub=False)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8301=" + one)
        self.assertEqual(rc, 0, text)
        self.assertIn("1 byte ", text)
        self.assertEqual(d[0x8300 - 0x7C00:][:3], b"\x01\xFF\x03")

    def test_patch_in_the_filler_refused(self):
        self.w("M03.hex", "01 02 03 04")
        stub = self.w("stub.hex", "AA BB", sub=False)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8310=" + stub)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("CC filler", text)
        rc, text, d = self.img("--use", "M03", "--patch", "0x9000=" + stub)
        self.assertEqual(rc, 1)
        self.assertIn("CC filler", text)

    def test_patch_sticking_out_of_a_part_refused(self):
        self.w("M03.hex", "01 02 03 04")
        stub = self.w("stub.hex", "AA BB CC", sub=False)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8302=" + stub)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("sticks out of M03 PRESENT", text)
        self.assertIn("0x8300-0x8303", text)

    def test_patch_across_two_parts_refused(self):
        self.w("M03.hex", " ".join(["01"] * 256))
        self.w("M04.hex", " ".join(["02"] * 256))
        stub = self.w("stub.hex", "AA BB", sub=False)
        rc, text, d = self.img("--use", "M03", "--use", "M04", "--patch", "0x83FF=" + stub)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("must lie entirely inside one placed part", text)

    def test_patches_must_not_overlap_but_may_touch(self):
        self.w("M03.hex", " ".join(["01"] * 64))
        a = self.w("a.hex", "AA BB", sub=False)
        b = self.w("b.hex", "CC DD", sub=False)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8310=" + a, "--patch", "0x8311=" + b)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("overlap at 0x8311-0x8311", text)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8310=" + a, "--patch", "0x8312=" + b)
        self.assertEqual(rc, 0, text)
        self.assertEqual(d[0x8310 - 0x7C00:][:4], b"\xAA\xBB\xCC\xDD")

    def test_patch_does_not_excuse_other_overlaps(self):
        a = self.w("a.hex", "01 02 03 04", sub=False)
        b = self.w("b.hex", "05 06", sub=False)
        stub = self.w("stub.hex", "AA", sub=False)
        rc, text, d = self.img("--at", "0x9000=" + a, "--at", "0x9002=" + b, "--patch", "0x9000=" + stub)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("overlap at 0x9002-0x9003", text)

    def test_patch_cannot_break_boot(self):
        self.w("M00.hex", " ".join(["00"] * 510) + " 55 AA")
        stub = self.w("stub.hex", "01 02", sub=False)
        rc, text, d = self.img("--use", "M00", "--patch", "0x7DFE=" + stub)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("55 AA", text)

    def test_patch_bad_spec_missing_file_and_lint(self):
        self.w("M03.hex", "01 02 03 04")
        stub = self.w("stub.hex", "AA", sub=False)
        bad = self.w("bad.hex", "0O", sub=False)
        self.assertEqual(self.img("--use", "M03", "--patch", "nonsense")[0], 1)
        self.assertEqual(self.img("--use", "M03", "--patch", "0x8300=" + os.path.join(self.d, "nope.hex"))[0], 1)
        rc, text, d = self.img("--use", "M03", "--patch", "0x8300=" + bad)
        self.assertEqual(rc, 1)
        self.assertIsNone(d)
        self.assertIn("not a hex digit", text)
        self.assertEqual(self.img("--use", "M03", "--patch", "0x8300=" + stub)[0], 0)


class CliTests(unittest.TestCase):
    def test_help_and_exit_status(self):
        r = subprocess.run([sys.executable, BUILD, "--help"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("examples:", r.stdout)
        r = subprocess.run([sys.executable, BUILD, "image", "--help"], capture_output=True, text=True)
        self.assertIn("example:", r.stdout)
        self.assertTrue(os.access(BUILD, os.X_OK))


if __name__ == "__main__":
    unittest.main()
