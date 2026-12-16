#!/usr/bin/env python3
"""Re-validates the bootstrap fixtures on the validation host: python3 tests/fixtures/host/validate.py [boot|sys|call]

The validation host stands in for the real BOOT, SYS and TESTRUN so that the fixtures could be checked before any of
them exists. This script only places bytes (tools/build image), runs the image (tools/run) and compares serial text
and pixel values with the strings in tests/fixtures/README.md. It reads no emulator state and it translates no bytes.
Run it again whenever a fixture changes; run the real tests (tools/test M00, M02, T01) as soon as the real modules
exist, because the host is not the real thing.

Files (all hand-typed hex, one instruction per line, lint-clean):
  boot_host.hex   a 512-byte boot sector that stands in for BOOT (M00): reads the 35 sectors, mode 13h, protected mode,
                  the catch-all IDT with the X handler, FONT_PTR = 0x000C8280, BOOT_DRIVE = 0, ESP = 0x9F000, sends BDFVP
  sys_standin.hex stand-in SYS (M02) at 0x8200: PUTC, HEX32, DUMP and HALT behave as DESIGN.md section 9 says; each
                  body ends with pushad/popad. Three 8-byte slack lines (90 x 8) in PUTC, HEX32 and DUMP are where the
                  broken variants put their register changes
  call_host.hex   at 0x7E00: calls the routines in a table (rec.hex, bad.hex, bad_esp.hex, bad_df.hex, bad_x87.hex,
                  bad_esp_up.hex) and prints, one line each: ESP before the call, ESP after, EFLAGS after, x87 tag word
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(FIX))
BUILD = os.path.join(ROOT, "tools", "build")
RUN = os.path.join(ROOT, "tools", "run")
WORK = os.environ.get("VALIDATE_WORK", "/tmp/crystal-validate")


def image(name, args):
    os.makedirs(WORK, exist_ok=True)
    img = os.path.join(WORK, name + ".img")
    subprocess.run([sys.executable, BUILD, "image", "-o", img] + args, check=True, capture_output=True)
    return img


def run(name, img, plan=None):
    out = os.path.join(WORK, name + "_out")
    argv = [RUN, img, "--out", out]
    if plan is not None:
        p = os.path.join(WORK, name + "_plan.json")
        with open(p, "w") as f:
            json.dump(plan, f)
        argv += ["--plan", p]
    subprocess.run(argv, capture_output=True)
    with open(os.path.join(out, "result.json")) as f:
        return json.load(f), out


def f(name):
    return os.path.join(FIX, name)


def h(name):
    return os.path.join(HERE, name)


BOOT_TEXT = ("BDFVPM000C8280 00 0009F000\nK 44332211 88776655 CCBBAA99\nS 00000001\n"
             "X 00007FF1 00000008 00000002 00000000\nBDFVP")
DUMP16 = "00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n"
# (entry, text before the verdict) of the six checked calls; the verdict is ' ok' or ' !<letters>', then a newline
SYS_CALLS = [("PUTC", "A"), ("HEX32", "0123ABCD"), ("HEX32", "FEDC5678"), ("DUMP", DUMP16 + "11 22 33 44 \n"),
             ("DUMP", DUMP16), ("DUMP", "")]


def sys_text(broken=None, tag="ok"):
    """The serial text after BDFVP for a correct SYS, or one whose entry `broken` violates the rules named by tag."""
    return "".join("%s %s\n" % (txt, tag if fn == broken else "ok") for fn, txt in SYS_CALLS) + "\nHALT\n"


SYS_TEXT = sys_text()
CALL_LINES = [  # (ESP after - ESP before, DF, x87 tag) for REC-less routines in the table order
    (-4, 0, "0000FFFF"), (0, 1, "0000FFFF"), (0, 0, "00003FFF"), (4, 0, "0000FFFF"), (-4, 1, "00003FFF"), (0, 0, "0000FFFF")]
NAMES = ["bad_esp", "bad_df", "bad_x87", "bad_esp_up", "bad", "rec"]


def check_boot():
    img = image("boot", ["--use", "M00=" + h("boot_host.hex"), "--at", "0x7E00=" + f("boot_fixture.hex"),
                         "--at", "0x9FFC=" + f("marker_9ffc.hex"), "--at", "0xA000=" + f("marker_a000.hex"),
                         "--at", "0xC3FC=" + f("marker_c3fc.hex")])
    r, out = run("boot", img, {"expect_crash": True, "syncs": {"1": [{"screenshot": "one"}]},
                               "stop": {"text": "BDFVP", "occurrence": 2, "extra_ms": 300}})
    ok = r["serial_text"].startswith(BOOT_TEXT)
    shot = os.path.join(out, "one.rgb")
    px = open(shot, "rb").read() if os.path.exists(shot) else b""
    ok_px = len(px) == 64000 * 3 and px == bytes((168, 0, 0)) * 64000
    print("boot fixture: serial text %s, screenshot %s" % ("ok" if ok else "WRONG: %r" % r["serial_text"],
                                                           "all (168, 0, 0)" if ok_px else "WRONG"))
    return ok and ok_px


def sys_image(tag, standin):
    return image("sys_" + tag, ["--use", "M00=" + h("boot_host.hex"), "--at", "0x7E00=" + f("sys_fixture.hex"),
                                "--at", "0x8200=" + standin])


def check_sys():
    img = sys_image("good", h("sys_standin.hex"))
    r, _ = run("sys_good", img)
    good = r["status"] == "ok" and r["serial_text"] == "BDFVP" + SYS_TEXT
    print("sys fixture on the stand-in SYS: %s" % ("exact text" if good else "WRONG: %r" % r["serial_text"]))
    base = open(h("sys_standin.hex")).read().split("\n")
    slack = [i for i, ln in enumerate(base) if ln == "90 90 90 90 90 90 90 90"]
    assert len(slack) == 3
    patches = [("a", "B8 01 00 00 00 90 90 90"), ("b", "BB 05 00 00 00 90 90 90"), ("c", "B9 05 00 00 00 90 90 90"),
               ("d", "BA 05 00 00 00 90 90 90"), ("s", "BE 05 00 00 00 90 90 90"), ("i", "BF 05 00 00 00 90 90 90"),
               ("p", "FF 34 24 90 90 90 90 90"), ("f", "FD 90 90 90 90 90 90 90"), ("bf", "BB 05 00 00 00 FD 90 90"),
               ("cp", "FF 34 24 B9 05 00 00 00")]
    wrong = []
    for w, fn in enumerate(("PUTC", "HEX32", "DUMP")):
        for letters, patch in patches:
            lines = list(base)
            lines[slack[w]] = patch
            p = os.path.join(WORK, "standin_%s_%s.hex" % (fn, letters))
            with open(p, "w") as fh:
                fh.write("\n".join(lines))
            r, _ = run("sys_%s_%s" % (fn, letters), sys_image("%s_%s" % (fn, letters), p))
            tag = "!" + "".join(ch for ch in "abcdsipf" if ch in letters)    # the fixture's letter order
            expect = sys_text(fn, tag)
            if r["serial_text"] != "BDFVP" + expect:
                wrong.append("%s_%s: %r" % (fn, letters, r["serial_text"]))
    print("sys fixture on 30 broken stand-ins: %s" % ("every variant named exactly" if not wrong else "WRONG: " + "; ".join(wrong)))
    return good and not wrong


def check_call():
    args = ["--use", "M00=" + h("boot_host.hex"), "--at", "0x7E00=" + h("call_host.hex"),
            "--at", "0xA700=" + f("rec.hex"), "--at", "0xA740=" + f("bad.hex"), "--at", "0xA750=" + f("bad_esp.hex"),
            "--at", "0xA760=" + f("bad_df.hex"), "--at", "0xA770=" + f("bad_x87.hex"), "--at", "0xA780=" + f("bad_esp_up.hex")]
    r, _ = run("call", image("call", args))
    lines = r["serial_text"][len("BDFVP"):].split("\n")
    bad = []
    if lines[-2:] != ["HALT", ""]:
        bad.append("no HALT line")
    for name, (dsp, df, tag), line in zip(NAMES, CALL_LINES, lines):
        try:
            before, after, flags, tw = line.split(" ")
            ok = (int(after, 16) - int(before, 16) == dsp and bool(int(flags, 16) & 0x400) == bool(df) and tw == tag
                  and int(flags, 16) & 2)
        except ValueError:
            ok = False
        if not ok:
            bad.append("%s: %r" % (name, line))
    print("call host: %s" % ("every routine breaks exactly its rules" if not bad else "WRONG: " + "; ".join(bad)))
    return not bad


def main():
    which = sys.argv[1:] or ["boot", "sys", "call"]
    fns = {"boot": check_boot, "sys": check_sys, "call": check_call}
    ok = all([fns[w]() for w in which])
    print("validation %s" % ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
