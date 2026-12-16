"""BOOT (M00): the bootstrap test with the BOOT fixture in MAIN's slot (tests/fixtures/README.md).

The fixture (hand-typed, with its own serial code) reports what BOOT left behind, fills the screen with colour 4,
syncs once, and then runs a CC byte so that BOOT's crash handler reports it and reboots.
"""
import re

from model import rom
from model.testrun import RawImage

FIXTURE = "tests/fixtures/boot_fixture.hex"
MARKERS = ((0x9FFC, "tests/fixtures/marker_9ffc.hex"),
           (0xA000, "tests/fixtures/marker_a000.hex"),
           (0xC3FC, "tests/fixtures/marker_c3fc.hex"))


def _explain_m(got_line):
    if not got_line.startswith("M"):
        return ""
    m = re.match(r"M([0-9A-F]{8}) ([0-9A-F]{2}) ([0-9A-F]{8})", got_line)
    if not m:
        return "The M line should read M<FONT_PTR> <BOOT_DRIVE> <ESP>: 8 hex digits, a space, 2 digits, a space, 8 digits."
    want = (("FONT_PTR (dword at 0x1000)", "000C8280", "BOOT combines the word at 0x1002 (x16) and the word at 0x1000; "
             "v86 0.4.0 returns C000:8280"),
            ("BOOT_DRIVE (byte at 0x109C)", "00", "the BIOS passes the boot drive in DL; BOOT stores it as a byte"),
            ("ESP at the fixture's start", "0009F000", "BOOT sets ESP = 0x9F000 before it jumps to MAIN's slot"))
    out = []
    for (name, exp, why), got in zip(want, m.groups()):
        out.append("%s: %s%s" % (name, "ok" if got == exp else "expected %s got %s (%s)" % (exp, got, why), ""))
    return "; ".join(out)


def _explain_k(got_line):
    if not got_line.startswith("K"):
        return ""
    m = re.match(r"K ([0-9A-F]{8}) ([0-9A-F]{8}) ([0-9A-F]{8})", got_line)
    if not m:
        return "The K line should read K <dword at 0x9FFC> <dword at 0xA000> <dword at 0xC3FC>."
    want = (("0x9FFC (last bytes of the first read, 17 sectors to 0x7E00-0x9FFF)", "44332211"),
            ("0xA000 (first bytes of the second read, head 1 sector 1)", "88776655"),
            ("0xC3FC (last bytes of the second read, 18 sectors to 0xA000-0xC3FF)", "CCBBAA99"))
    out = []
    for (name, exp), got in zip(want, m.groups()):
        if got == exp:
            out.append("%s: ok" % name)
        elif got == "CCCCCCCC":
            out.append("%s: expected %s got CCCCCCCC (image padding: that sector was not loaded)" % (name, exp))
        else:
            out.append("%s: expected %s got %s" % (name, exp, got))
    return "; ".join(out)


def images():
    t = RawImage("boot", "BOOT runs the boot fixture: reports FONT_PTR, drive and ESP, the disk-read markers, "
                 "fills the screen with colour 4, then a CC byte crashes and BOOT reboots",
                 parts=("M00",), base=())
    t.at_hex(0x7E00, FIXTURE)
    for addr, path in MARKERS:
        t.at_hex(addr, path)
    t.plan_sync(1, screenshot="one")
    t.expect_crash = True
    t.stop_text, t.stop_occurrence, t.stop_extra_ms = "BDFVP", 2, 300
    t.expect_text("M000C8280 00 0009F000\n", hint="the fixture's M line: FONT_PTR, BOOT_DRIVE, ESP", explain=_explain_m)
    t.expect_text("K 44332211 88776655 CCBBAA99\n", hint="the fixture's K line: the markers at the end of each disk read",
                  explain=_explain_k)
    t.expect_text("S 00000001\n", hint="the fixture's SYNC 1 (the runner takes a screenshot and answers G)")
    t.expect_line(r"X 00007FF1 00000008 ([0-9A-F]{8}) ([0-9A-F]{8})", "X 00007FF1 00000008 00000002 00000000",
                  checks=[("EFLAGS has bit 1 set (always) and interrupts off (bit 9 clear)",
                           lambda g: bool(int(g.group(1), 16) & 2) and not int(g.group(1), 16) & 0x200)],
                  hint="BOOT's crash handler after the fixture jumped to 0x7FF0, which holds CC (int3): the address "
                       "after the CC is 00007FF1, the selector 00000008", crash=True)
    t.expect_prefix("BDFVP", hint="BOOT reboots after the crash report and sends B D F V P again")
    t.expect_fill(1, 4, name="one")
    return [t]
