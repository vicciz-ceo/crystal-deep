"""Compare a tools/run result with the expected results of a test image, and report in words a beginner can act on.

    from model import compare
    report = compare.compare(expected, result, run_dir, sizes={"M21": 311}, src_dir="src", label="M21 / basic")
    print(report.text()); report.passed

`expected` is testrun.Expected, `result` the parsed result.json (or a dict shaped like it), `run_dir` the folder
that holds the screenshots' .rgb files (expected and diff PNGs are written there too), `sizes` the byte count of
each module file (to tell code from CC padding in a crash address) and `src_dir` the folder with src/<ID>.hex
(to name the line that holds a crash address).

The file also holds the selftest support: perfect_run() makes the result.json a correct program would give, and
MUTATIONS break it in the ways a real program can fail, so that every report can be checked without program bytes.
"""
import copy
import math
import os
import re
import struct
import sys
import zlib

_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import layout  # noqa: E402

from model import testrun  # noqa: E402
from model.testrun import BOOT_CRUMBS, OP_CALL  # noqa: E402

CRASH_RE = re.compile(r"X((?: [0-9A-F]{8}){4})\n")
CBANG_RE = re.compile(r"C! ([0-9A-F]{8}) ([0-9A-F]{8}) ([0-9A-F]{8})\n")
DUMPLINE_RE = re.compile(r"(?:[0-9A-F]{2} )+\n")
MAX_LINES = 20

CRUMB_MEANING = {
    "B": "BOOT has not even started (nothing reached the serial port)",
    "D": "after 'B' BOOT reads the rest of the disk with int 13h (two reads, 3 tries each)",
    "F": "after 'D' BOOT asks the BIOS for the 8x8 font address (int 10h AX=1130h BH=03h)",
    "V": "after 'F' BOOT sets video mode 13h (int 10h AX=0013h)",
    "P": "after 'V' BOOT enters 32-bit protected mode, builds the IDT and sends 'P' just before jumping to MAIN/TESTRUN",
}


# ---------------------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------------------

def esc(s, limit=70):
    out = []
    for ch in s[:limit]:
        n = ord(ch)
        if ch == "\n":
            out.append("\\n")
        elif ch == "\\":
            out.append("\\\\")
        elif 32 <= n < 127:
            out.append(ch)
        else:
            out.append("\\x%02X" % n)
    return "".join(out) + (" ... (%d more characters)" % (len(s) - limit) if len(s) > limit else "")


def write_png(path, rgb, w=320, h=200):
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * w * 3:(y + 1) * w * 3] for y in range(h))
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def line_of_offset(text, offset):
    """Which line of a program file holds the byte at 'offset' (counting bytes like tools/build ruler: tokens of
    exactly two hex digits). Returns (line_number, line_text, index_in_line, offset_of_line_start) or None when
    the offset is past the last byte."""
    count = 0
    for ln, line in enumerate(text.replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        toks = [t for t in line.split() if len(t) == 2 and all(c in "0123456789abcdefABCDEF" for c in t)]
        if offset < count + len(toks):
            return ln, line.rstrip(), offset - count, count
        count += len(toks)
    return None


def find_region(parts, addr):
    for p in parts:
        if p["start"] <= addr < p["slot_end"]:
            return p
    return None


def _used(part, sizes):
    if part.get("used") is not None:
        return part["used"]
    return (sizes or {}).get(part.get("id"))


def locate_crash(eip, parts, sizes=None, src_dir=None):
    """Name the module, offset and source line for a crash at EIP. Returns a list of report lines.

    BOOT's handler reports the address after an int3 (CC); a fault reports the address of the instruction. So
    when the byte before EIP is CC padding (or past the end of a module's bytes) the CPU ran into padding."""
    lines = []

    def where(addr, why):
        r = find_region(parts, addr)
        if r is None:
            return False, [], None
        off = addr - r["start"]
        used = _used(r, sizes)
        out = ["%s: address 0x%04X is in %s (slot 0x%04X-0x%04X), offset %d from the slot start" % (
            why, addr, r["label"], r["start"], r["slot_end"] - 1, off)]
        pad = used is not None and off >= used
        if pad:
            out.append("%s has only %d byte(s), so offset %d is past its last byte, in the CC padding." % (
                r["id"] or r["label"], used, off))
            if off == used:
                out.append("The CPU ran off the end of the module: a ret or jump is missing at the end of the code,"
                           " or a conditional jump fell through to the end.")
            else:
                out.append("A jump went astray (a wrong rel8 or a wrong absolute address).")
        elif r.get("path"):
            txt = None
            fname = "src/%s.hex" % r["id"] if r.get("id") else r["path"]
            cands = [os.path.join(src_dir, "%s.hex" % r["id"])] if (src_dir and r.get("id")) else []
            if not r.get("id"):
                cands = [r["path"], os.path.join(testrun.ROOT, r["path"])]
            for c in cands:
                try:
                    with open(c, "r") as f:
                        txt = f.read()
                    break
                except OSError:
                    pass
            if txt is not None:
                hit = line_of_offset(txt, off)
                if hit:
                    ln, ltxt, idx, start = hit
                    out.append("%s line %d holds that byte (byte %d of the line; the line starts at offset %d, "
                               "address 0x%04X): %s" % (fname, ln, idx + 1, start, r["start"] + start, ltxt))
                else:
                    out.append("%s has no byte at offset %d (it is past the end of the file)." % (fname, off))
            else:
                out.append("(%s is not readable here, so the line is not named; use "
                           "'tools/build ruler %s' to find offset %d)" % (fname, fname, off))
        return pad, out, r

    before = eip - 1
    rb = find_region(parts, before)
    if rb is None:
        lines.append("EIP 0x%04X: the byte before it (0x%04X) is not inside any part of this image (it is filler CC): "
                     "the CPU jumped into empty space." % (eip, before))
        near = [p for p in parts if p["slot_end"] <= before]
        if near:
            n = max(near, key=lambda p: p["slot_end"])
            lines.append("The nearest part below is %s (ends at 0x%04X)." % (n["label"], n["slot_end"] - 1))
        return lines
    pad, out, _r = where(before, "the byte at EIP-1 (int3 reports the address after its CC)")
    if pad:
        lines.append("EIP 0x%04X means the CPU executed a CC at 0x%04X." % (eip, before))
        lines.extend(out)
        return lines
    ra = find_region(parts, eip)
    used = _used(rb, sizes)
    if used is None:
        lines.append("EIP 0x%04X. If the byte at 0x%04X is a CC the crash is that int3; otherwise the instruction at "
                     "0x%04X faulted." % (eip, before, eip))
        lines.extend(out)
        if ra is not None:
            lines.extend(where(eip, "the instruction at EIP")[1])
        return lines
    lines.append("EIP 0x%04X: the CPU faulted on the instruction that starts at 0x%04X (not a CC: an invalid "
                 "instruction or a bad memory access)." % (eip, eip))
    if ra is not None:
        lines.extend(where(eip, "the instruction at EIP")[1])
    else:
        lines.append("0x%04X is not inside any part of this image." % eip)
    return lines


def parse_crash(dwords):
    """BOOT's X line: 'X <EIP> 00000008 <EFLAGS> <dword>' or, with an error code, 'X <code> <EIP> 00000008 <EFLAGS>'.
    Returns dict(eip, eflags, code, layout) or None."""
    d = [int(x, 16) for x in dwords]
    if d[1] == 8:
        return {"eip": d[0], "eflags": d[2], "code": None, "extra": d[3]}
    if d[2] == 8:
        return {"eip": d[1], "eflags": d[3], "code": d[0], "extra": None}
    return None


def decode_cbang(esp, eflags, tag):
    out = []
    if (esp & 3) or not (0x9E000 <= esp <= 0x9F100):
        out.append("ESP after the call: %08X (not a plausible stack address; the stack starts at 0009F000)" % esp)
    else:
        delta = STACK - esp
        if delta:
            out.append("ESP after the call: %08X, %d bytes %s than BOOT's 0009F000: the pushes and pops of the called "
                       "code do not balance (it %s)" % (
                           esp, abs(delta), "lower" if delta > 0 else "higher",
                           "pushed more than it popped, or popped less than it pushed" if delta > 0 else "popped more than it pushed"))
        else:
            out.append("ESP after the call: %08X (equal to BOOT's 0009F000)" % esp)
    if eflags & 0x400:
        out.append("direction flag: SET (EFLAGS bit 10): the code ran std (or restored flags with it set) and never ran cld")
    n = sum(1 for i in range(8) if ((tag >> (2 * i)) & 3) != 3)
    if (tag & 0xFFFF) != 0xFFFF:
        out.append("x87 stack: tag word %08X means %d value(s) left on the x87 register stack: a load (fld, fild, "
                   "fldpi ...) without the matching store-and-pop (fstp, fistp ...)" % (tag, n))
    return out


STACK = layout.TABLES["STACK_TOP"]


# ---------------------------------------------------------------------------------------------------
# naming bytes
# ---------------------------------------------------------------------------------------------------

_GLOBALS = [(n, a, s) for (n, a, s, _t) in layout.GLOBALS]
T = layout.TABLES


def classify(addr):
    """(unit key, kind, name, unit start, unit size) for the byte at addr, named from tools/layout.py."""
    for name, a, s in _GLOBALS:
        if a <= addr < a + s:
            if name in ("KEYS", "KEYS_HIT"):
                return ("g", addr), "byte", "%s[0x%02X]" % (name, addr - a), addr, 1
            return ("g", a), "dword" if s == 4 else "byte", name, a, s
    if T["SIN"] <= addr < T["SIN"] + T["SIN_SIZE"]:
        i = (addr - T["SIN"]) // 4
        return ("s", i), "dword", "SIN[%d]" % i, T["SIN"] + 4 * i, 4
    if T["CAMX"] <= addr < T["CAMX"] + T["CAMX_SIZE"]:
        i = (addr - T["CAMX"]) // 4
        return ("c", i), "dword", "CAMX[%d]" % i, T["CAMX"] + 4 * i, 4
    if T["SHADE"] <= addr < T["SHADE"] + T["SHADE_SIZE"]:
        o = addr - T["SHADE"]
        return ("sh", o), "byte", "SHADE[level %d, colour %d]" % (o // 256, o % 256), addr, 1
    if T["MAP"] <= addr < T["MAP"] + T["MAP_SIZE"]:
        o = addr - T["MAP"]
        return ("m", o), "byte", "MAP cell (x=%d, y=%d)" % (o % 24, o // 24), addr, 1
    for base, size, nm in ((T["BACKBUF"], T["BACKBUF_SIZE"], "BACKBUF"), (T["VGA"], T["VGA_SIZE"], "screen")):
        if base <= addr < base + size:
            o = addr - base
            return ("b" + nm, o), "byte", "%s pixel (x=%d, y=%d)" % (nm, o % 320, o // 320), addr, 1
    for n, base in layout.TEXTURES.items():
        if base <= addr < base + 0x1000:
            o = addr - base
            return ("t", addr), "byte", "texture %d texel (u=%d, v=%d)" % (n, o % 64, o // 64), addr, 1
    if layout.TABLES["SCRATCH"] <= addr < layout.TABLES["SCRATCH"] + layout.TABLES["SCRATCH_SIZE"]:
        o = addr - layout.TABLES["SCRATCH"]
        return ("o", addr), "byte", "0x%04X (scratch of M%02d, +%d)" % (addr, o // 64, o % 64), addr, 1
    return ("o", addr), "byte", "address 0x%X" % addr, addr, 1


def describe_dump_diffs(addr, exp, got, mask):
    """Lines naming every difference of a dump (at most MAX_LINES lines, then a count)."""
    bad = [i for i in range(len(exp)) if mask[i] and exp[i] != got[i]]
    units = []
    seen = set()
    for i in bad:
        key, kind, name, ustart, usize = classify(addr + i)
        if key in seen:
            continue
        seen.add(key)
        units.append((key, kind, name, ustart, usize))
    lines = []
    other = []
    for key, kind, name, ustart, usize in units:
        lo, hi = ustart - addr, ustart - addr + usize
        if kind == "dword" and lo >= 0 and hi <= len(exp):
            e = struct.unpack_from("<I", exp, lo)[0]
            g = struct.unpack_from("<I", got, lo)[0]
            lines.append("%s expected %08X got %08X" % (name, e, g))
        elif key[0] == "o":
            other.append(ustart - addr)
        elif kind == "dword":
            # the dump covers only part of the dword: show the differing bytes
            for j in range(usize):
                o = ustart - addr + j
                if 0 <= o < len(exp) and mask[o] and exp[o] != got[o]:
                    lines.append("%s byte %d (0x%X) expected %02X got %02X" % (name, j, addr + o, exp[o], got[o]))
        else:
            o = ustart - addr
            lines.append("%s expected %02X got %02X" % (name, exp[o], got[o]))
    # plain addresses: merge neighbours into short runs
    runs = []
    for o in sorted(other):
        if runs and o == runs[-1][1] and o - runs[-1][0] < 8:
            runs[-1][1] = o + 1
        else:
            runs.append([o, o + 1])
    for lo, hi in runs:
        lines.append("address 0x%X expected %s got %s" % (
            addr + lo, " ".join("%02X" % b for b in exp[lo:hi]), " ".join("%02X" % b for b in got[lo:hi])))
    return lines, len(bad)


def globals_ok_in(addr, count, bad_names, exp, got, mask):
    """Names of the globals fully inside the dump whose bytes all match (the 'DELTA_X ok' part of a report)."""
    out = []
    for name, a, s in _GLOBALS:
        if name in ("KEYS", "KEYS_HIT"):
            continue
        if addr <= a and a + s <= addr + count and name not in bad_names:
            if all(mask[a - addr + j] for j in range(s)):
                out.append(name)
    return out


# ---------------------------------------------------------------------------------------------------
# the report
# ---------------------------------------------------------------------------------------------------

class Finding:
    def __init__(self, kind, title, lines=(), dep=None):
        self.kind, self.title, self.lines = kind, title, list(lines)
        self.dep = dep                      # preflight findings: the id of the module that produced the wrong data

    def text(self, n):
        out = ["%d. %s" % (n, self.title)]
        out += ["   " + ln for ln in self.lines]
        return "\n".join(out)


class Report:
    def __init__(self, label=""):
        self.label = label
        self.findings = []
        self.checked = []
        self.notes = []
        self.artifacts = []

    @property
    def passed(self):
        return not self.findings

    def add(self, kind, title, lines=(), dep=None):
        self.findings.append(Finding(kind, title, lines, dep))

    def blamed(self):
        """Ids of the dependencies that preflight dumps found wrong, in order."""
        out = []
        for f in self.findings:
            if f.kind == "preflight" and f.dep and f.dep not in out:
                out.append(f.dep)
        return out

    def kinds(self):
        return {f.kind for f in self.findings}

    def text(self):
        out = []
        head = "%s: %s" % (self.label or "image", "PASS" if self.passed else "FAIL")
        out.append(head)
        if self.checked:
            out.append("  checked: " + "; ".join(self.checked))
        for n, f in enumerate(self.findings, 1):
            out.append(f.text(n))
        for note in self.notes:
            out.append("note: " + note)
        return "\n".join(out)


# ---------------------------------------------------------------------------------------------------
# the comparison
# ---------------------------------------------------------------------------------------------------

def _hang_lines(result, text, pos, expected_next):
    h = result.get("hang") or {}
    lines = []
    if h.get("kind") == "idle":
        lines.append("No serial byte arrived for %s ms, so the run was stopped." % h.get("limit_ms", "?"))
    elif h.get("kind") == "total":
        lines.append("The run took longer than %s ms in all and was stopped." % h.get("limit_ms", "?"))
    elif result.get("reason"):
        lines.append(str(result["reason"]))
    return lines


def _running(exp, last_cmd, next_cmd, report_lines):
    ids = exp.window(last_cmd, next_cmd)
    if not ids:
        return
    calls = [i for i in ids if exp.commands[i].op == OP_CALL]
    report_lines.append("The program was running one of these commands (nothing is printed between them):")
    for i in ids:
        tag = ""
        if len(calls) == 1 and i == calls[0]:
            tag = "   <- most likely: the only CALL"
        report_lines.append("   " + exp.command_text(i) + tag)
    if len(ids) > 12:
        del report_lines[-(len(ids) - 12):]
        report_lines.append("   ... (%d more commands)" % (len(ids) - 12))


def _check_breadcrumbs(exp, result, text, report, sizes=None, src_dir=None):
    if not exp.boot:
        return 0
    if text.startswith(BOOT_CRUMBS):
        report.checked.append("BOOT's breadcrumbs BDFVP")
        return len(BOOT_CRUMBS)
    k = 0
    while k < min(len(text), len(BOOT_CRUMBS)) and text[k] == BOOT_CRUMBS[k]:
        k += 1
    lines = []
    got = text[:12]
    if not text:
        lines.append("BOOT sent nothing at all. Either the BIOS did not run the boot sector (bytes 510-511 of BOOT must "
                     "be 55 AA), or BOOT stopped before its first serial byte, or the serial port code is wrong.")
        title = "BOOT breadcrumbs: nothing was received (expected B D F V P)"
    else:
        title = "BOOT breadcrumbs: received %r, expected %s" % (esc(got), BOOT_CRUMBS)
        if k < len(BOOT_CRUMBS):
            want = BOOT_CRUMBS[k]
            if k and text[k:k + 1] == "E":
                lines.append("After '%s' came 'E': the disk read failed three times (int 13h returned an error)." % BOOT_CRUMBS[k - 1])
            elif k == 0:
                lines.append("The first byte should be 'B' (BOOT started and the serial port works).")
            else:
                lines.append("BOOT got as far as '%s' but '%s' did not follow." % (BOOT_CRUMBS[k - 1], want))
            lines.append("What each letter means: " + CRUMB_MEANING[want])
            if want == "P":
                lines.append("A wrong GDTR byte order stops the machine here: the GDTR is limit 17 00, then the GDT's address "
                             "as 4 little-endian bytes.")
    cm = CRASH_RE.search(text)
    if cm and parse_crash(cm.group(1).split()):
        lines.append("A crash report arrived: %s" % esc(cm.group(0).strip()))
        lines.extend(locate_crash(parse_crash(cm.group(1).split())["eip"], exp.parts, sizes, src_dir))
    st = result.get("status")
    if st in ("crash", "hang"):
        lines.append("The run ended as %s: %s" % (st.upper(), result.get("reason")))
    report.add("breadcrumbs", title, lines)
    return None


def _mismatch(exp, seg, expected_text, text, pos, last_cmd, result, report, sizes, src_dir):
    """The stream stopped following the expectation at pos. Describe what is there instead. Returns after
    adding findings."""
    rest = text[pos:]
    want_line = expected_text.split("\n", 1)[0] + ("\n" if "\n" in expected_text else "")
    lines = []
    hint = seg.hint
    crash_m = CRASH_RE.search(rest)
    stopped = rest == "" or expected_text.startswith(rest)
    status = result.get("status")
    label = exp.command_text(seg.cmd) if seg.cmd is not None else (hint or "the fixture")
    lines_next = "next expected output: %s  (from %s)" % (esc(want_line), label)
    wanted_crash = seg.kind == "pattern" and getattr(seg, "crash", False)
    if crash_m and not wanted_crash and (rest[:crash_m.start()] == "" or expected_text.startswith(rest[:crash_m.start()])):
        cr = parse_crash(crash_m.group(1).split())
        extra = rest[:crash_m.start()]
        title = "CRASH (BOOT's handler reported it)"
        lines.append("line received: %s" % esc(rest[crash_m.start():].split("\n", 1)[0]))
        if extra:
            lines.append("The program had printed %s of the expected line before it crashed." % esc(extra))
        if cr is None:
            lines.append("The X line has no 00000008 (the code segment) in position 2 or 3, so its layout is not recognised.")
        else:
            if cr["code"] is not None:
                lines.append("This vector pushed an error code: %08X (vectors 8, 10-14, 17 do; 13 = general protection "
                             "fault, 14 = page fault)." % cr["code"])
            else:
                lines.append("No error code: a breakpoint (int3 = CC) or an invalid instruction (6) or a divide error (0).")
            lines.extend(locate_crash(cr["eip"], exp.parts, sizes, src_dir))
        lines.append(lines_next)
        _running(exp, last_cmd, seg.cmd, lines)
        report.add("crash", title, lines)
        return
    if stopped:
        tail = text[:pos].rstrip("\n").split("\n")[-2:] if pos else []
        lines.append("last output received: %s" % (" / ".join(esc(t, 80) for t in tail) if tail else "(none)"))
        if rest:
            lines.append("the unfinished line: %s" % esc(rest))
        lines.append(lines_next)
        if status == "hang":
            lines = _hang_lines(result, text, pos, expected_text) + lines
            _running(exp, last_cmd, seg.cmd, lines)
            report.add("hang", "HANG: the output stops here and nothing more arrives", lines)
        elif status == "crash":
            r = result.get("crash") or {}
            lines.insert(0, "The emulator stopped: %s" % (r.get("message") or result.get("reason")))
            lines.insert(1, "v86 stops without a message when the CPU has a triple fault (an exception while no valid IDT "
                         "exists, or inside BOOT's crash handler).")
            _running(exp, last_cmd, seg.cmd, lines)
            report.add("crash", "CRASH: the emulator stopped", lines)
        else:
            lines.insert(0, "The run ended (%s) before this output arrived." % (result.get("reason") or status))
            _running(exp, last_cmd, seg.cmd, lines)
            report.add("truncated", "MISSING OUTPUT: the program stopped printing here", lines)
        return
    if seg.kind == "pattern":
        got_line = rest.split("\n", 1)[0] + ("\n" if "\n" in rest else "")
        lines.append("expected a line shaped like: %s" % esc(seg.sample))
        lines.append("got:                         %s" % esc(got_line))
        if seg.checks:
            lines.append("(the line must also pass: %s)" % "; ".join(n for n, _f in seg.checks))
    else:
        k = 0
        while k < min(len(rest), len(expected_text)) and rest[k] == expected_text[k]:
            k += 1
        ls = expected_text.rfind("\n", 0, k) + 1       # start of the line that holds the first difference
        want_line = expected_text[ls:expected_text.find("\n", ls) + 1 or len(expected_text)]
        gend = rest.find("\n", ls)
        got_line = rest[ls:gend + 1 if gend >= 0 else len(rest)]
        lines.append("expected: %s" % esc(want_line))
        lines.append("got:      %s" % esc(got_line))
        if ls:
            lines.append("(the first %d characters of this output matched; the difference is in line %d of it, "
                         "at character %d)" % (ls, expected_text.count("\n", 0, ls) + 1, k - ls + 1))
        else:
            lines.append("they first differ at character %d of the line" % (k - ls + 1))
    if seg.cmd is not None:
        lines.append("this output comes from %s" % label)
    if hint:
        lines.append(hint)
    if seg.explain:
        e = seg.explain(got_line)
        if e:
            lines.append(e)
    if crash_m and wanted_crash:
        cr = parse_crash(crash_m.group(1).split())
        if cr:
            lines.extend(locate_crash(cr["eip"], exp.parts, sizes, src_dir))
    elif crash_m:
        lines.append("A crash report follows later in the output: %s" % esc(crash_m.group(0).strip()))
    if status in ("hang", "crash"):
        lines.append("The run then ended as %s: %s" % (status.upper(), result.get("reason")))
    report.add("mismatch", "WRONG OUTPUT: the serial text differs from the expected text", lines)
    if crash_m and not wanted_crash:
        cr = parse_crash(crash_m.group(1).split())
        cl = ["line received: %s" % esc(crash_m.group(0))]
        if cr:
            cl.extend(locate_crash(cr["eip"], exp.parts, sizes, src_dir))
        report.add("crash", "CRASH (BOOT's handler reported it, after the wrong output)", cl)


def _compare_dump(exp, seg, got_bytes, report):
    d = seg.dump
    bad_lines, nbad = describe_dump_diffs(d.addr, d.data, got_bytes, d.mask)
    if not nbad:
        return True
    names = [ln.split(" expected ")[0] for ln in bad_lines]
    ok = globals_ok_in(d.addr, d.count, set(names), d.data, got_bytes, d.mask)
    label = d.label
    lines = []
    if label.startswith("preflight:"):
        dep = label.split(":", 1)[1]
        title = "PREFLIGHT FAILED: dependency %s produced wrong data; retest %s" % (dep, dep)
        lines.append("Run 'tools/test %s' again. This is not a fault of the module under test." % dep)
    else:
        title = "DUMP DIFFERS%s" % ((" (%s)" % label) if label else "")
    lines.append("%d of %d bytes at 0x%X differ (%s)" % (nbad, d.count, d.addr, exp.command_text(seg.cmd)))
    for ln in bad_lines[:MAX_LINES]:
        lines.append(ln)
    if len(bad_lines) > MAX_LINES:
        lines.append("... and %d more differences (%d differing bytes in all)" % (len(bad_lines) - MAX_LINES, nbad))
    if ok:
        lines.append("ok: " + ", ".join(ok[:14]) + (" ..." if len(ok) > 14 else ""))
    report.add("preflight" if label.startswith("preflight:") else "dump", title, lines,
               dep=label.split(":", 1)[1] if label.startswith("preflight:") else None)
    return False


def _walk(exp, result, text, pos, report, sizes, src_dir):
    """Match the expected segments against the received text. Returns True when every segment matched."""
    last_cmd = None
    matched = 0
    dumps_ok = dumps = 0
    for seg in exp.segments:
        while True:
            kind = seg.kind
            ok = False
            newpos = pos
            expected_text = seg.render()
            if kind in ("text", "prefix"):
                ok = text.startswith(seg.text, pos)
                newpos = pos + len(seg.text)
            elif kind == "pattern":
                m = seg.regex.match(text, pos)
                ok = m is not None
                if ok:
                    newpos = m.end()
                    bad = [n for n, fn in seg.checks if not fn(m)]
                    if bad:
                        lines = ["line received: %s" % esc(m.group(0))]
                        for n in bad:
                            lines.append("check failed: %s" % n)
                        if m.group(0).startswith("C!"):
                            lines.extend(decode_cbang(int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16)))
                        lines.append("from %s" % exp.command_text(seg.cmd) if seg.cmd is not None else seg.hint)
                        report.add("pattern", "LINE HAS THE RIGHT SHAPE BUT A CHECK FAILED", lines)
            elif kind == "dump":
                header = seg.text.split("\n", 1)[0] + "\n"
                if not text.startswith(header, pos):
                    ok = False
                    expected_text = header
                else:
                    q = pos + len(header)
                    nlines = (seg.dump.count + 15) // 16
                    got_lines = []
                    while len(got_lines) < nlines:
                        m = DUMPLINE_RE.match(text, q)
                        if not m:
                            break
                        got_lines.append(m.group(0))
                        q = m.end()
                    exp_lines = seg.text[len(header):].splitlines(True)
                    if len(got_lines) < nlines or [len(x) for x in got_lines] != [len(x) for x in exp_lines]:
                        # the dump text itself is wrong (too short, or not in SYS.DUMP's format): find the first bad line
                        k = 0
                        while k < len(got_lines) and k < len(exp_lines) and len(got_lines[k]) == len(exp_lines[k]):
                            k += 1
                        pos2 = pos + len(header) + len("".join(got_lines[:k]))
                        rest_exp = "".join(exp_lines[k:])
                        _mismatch(exp, Seg_like(seg, rest_exp), rest_exp, text, pos2, last_cmd, result, report, sizes, src_dir)
                        return False
                    body = b"".join(bytes(int(h, 16) for h in ln.split()) for ln in got_lines)
                    ok = True
                    newpos = q
                    dumps += 1
                    if _compare_dump(exp, seg, body[:seg.dump.count], report):
                        dumps_ok += 1
            if ok:
                pos = newpos
                matched += 1
                last_cmd = seg.cmd
                if kind == "prefix":
                    pos = len(text)
                break
            m = CBANG_RE.match(text, pos)
            if m:
                esp, efl, tag = (int(m.group(i), 16) for i in (1, 2, 3))
                lines = ["line received: %s" % esc(m.group(0))] + decode_cbang(esp, efl, tag)
                ids = exp.window(last_cmd, seg.cmd)
                calls = [i for i in ids if exp.commands[i].op == OP_CALL]
                if calls:
                    lines.append("It follows one of these CALLs (TESTRUN prints it right after the call returns):")
                    for i in calls[:6]:
                        lines.append("   " + exp.command_text(i))
                lines.append("TESTRUN has restored ESP, cleared the direction flag and run fninit, so the run goes on.")
                report.add("cbang", "C! LINE: a CALL broke the register rules (ESP, direction flag or x87 stack)", lines)
                pos = m.end()
                continue
            _mismatch(exp, seg, expected_text, text, pos, last_cmd, result, report, sizes, src_dir)
            return False
    leftover = text[pos:]
    if leftover:
        m = CRASH_RE.search(leftover)
        if m:
            cr = parse_crash(m.group(1).split())
            lines = ["line received: %s" % esc(m.group(0))]
            if cr:
                lines.extend(locate_crash(cr["eip"], exp.parts, sizes, src_dir))
            report.add("crash", "CRASH after all the expected output (BOOT's handler reported it)", lines)
        else:
            report.add("extra", "EXTRA OUTPUT after the last expected line",
                       ["received: %s" % esc(leftover, 100), "The expected text ended with: %s" % esc(
                           exp.text()[-40:])])
        return False
    report.checked.append("%d output piece(s)%s" % (matched, (", %d DUMP(s) byte for byte" % dumps_ok) if dumps_ok else ""))
    return dumps_ok == dumps


class Seg_like:
    """A stand-in for the rest of a dump segment when only its remaining lines are expected."""

    def __init__(self, seg, text):
        self.cmd, self.hint, self.explain, self.text, self.kind = seg.cmd, seg.hint, None, text, "text"

    def render(self):
        return self.text


def _read_rgb(run_dir, entry):
    try:
        with open(os.path.join(run_dir, entry["rgb"]), "rb") as f:
            b = f.read()
    except OSError:
        return None
    return b if len(b) == 192000 else None


def _got_text(shot, rgb, p, rev):
    r, g, b = rgb[3 * p], rgb[3 * p + 1], rgb[3 * p + 2]
    if shot.idpal:
        i = (r >> 2) + 64 * (g >> 2)
        if i < 256 and tuple(shot.palette[i]) == (r, g, b):
            return "index %d" % i
        return "colour (%d,%d,%d), not an IDPAL colour" % (r, g, b)
    idx = rev.get((r, g, b))
    if idx:
        return "index %d" % idx[0] + (" (or %s)" % ", ".join(map(str, idx[1:3])) if len(idx) > 1 else "")
    return "colour (%d,%d,%d), not in the palette" % (r, g, b)


def _compare_shot(shot, entry, run_dir, report):
    got = _read_rgb(run_dir, entry) if entry else None
    if got is None:
        report.add("pixels", "SCREENSHOT '%s' (sync %d) is missing or unreadable" % (shot.name, shot.sync),
                   ["The runner's file %s should hold 192,000 bytes (320 x 200 x 3)." % (entry or {}).get("rgb")])
        return False
    exp_rgb = shot.rgb()
    if exp_rgb == got:
        return True
    rev = {}
    for i, c in enumerate(shot.palette):
        rev.setdefault(tuple(c), []).append(i)
    diff = [p for p in range(64000) if exp_rgb[3 * p:3 * p + 3] != got[3 * p:3 * p + 3]]
    xs = [p % 320 for p in diff]
    ys = [p // 320 for p in diff]
    lines = ["%d of 64000 pixels differ; bounding box x %d-%d, y %d-%d" % (len(diff), min(xs), max(xs), min(ys), max(ys))]
    spans = []
    for p in diff:
        x, y = p % 320, p // 320
        e = shot.indices[p]
        key = (y, e, got[3 * p:3 * p + 3])
        if spans and spans[-1][0] == key and spans[-1][2] == x - 1:
            spans[-1][2] = x
        else:
            spans.append([key, x, x, p])
    shown = 0
    for key, x0, x1, p in spans[:MAX_LINES - 2]:
        y, e, _g = key
        el = "expected index %d" % e
        if not shot.idpal:
            el += " (%d,%d,%d)" % tuple(shot.palette[e])
        lines.append("row %d, x %d%s: %s got %s" % (y, x0, ("-%d" % x1) if x1 != x0 else "", el, _got_text(shot, got, p, rev)))
        shown += 1
    if len(spans) > shown:
        rows = len({s[0][0] for s in spans})
        lines.append("... and %d more spans in %d rows in all" % (len(spans) - shown, rows))
    exp_png = os.path.join(run_dir, "%s.expected.png" % shot.name)
    diff_png = os.path.join(run_dir, "%s.diff.png" % shot.name)
    dm = bytearray()
    dset = set(diff)
    for p in range(64000):
        if p in dset:
            dm += b"\xff\x00\xff"
        else:
            dm += bytes(c >> 2 for c in got[3 * p:3 * p + 3])
    try:
        write_png(exp_png, exp_rgb)
        write_png(diff_png, bytes(dm))
        lines.append("pictures: %s (expected), %s (differences in magenta)" % (exp_png, diff_png))
        report.artifacts += [exp_png, diff_png]
    except OSError as e:
        lines.append("(could not write the PNG files: %s)" % e.strerror)
    report.add("pixels", "SCREENSHOT '%s' (sync %d) DIFFERS from the expected picture" % (shot.name, shot.sync), lines)
    return False


def normalize_speaker(events, from_t):
    """The program's speaker events from from_t on as ('on', reload) / ('off',) with their times: an enable becomes
    ('on', reload of the last update before it), a disable becomes ('off',). from_t is the time of BOOT's last
    breadcrumb byte; the runner's clock has 0.1 ms steps, and MAIN switches the speaker off within microseconds of
    that byte, so an event with the same time stamp is the program's (BOOT itself never touches the speaker)."""
    out = []
    last = None
    for e in events:
        ev = e["event"]
        if ev == "update":
            last = (e.get("args") or [0, 0])[1]
        elif e["t"] >= from_t:
            if ev == "enable":
                out.append((e["t"], ("on", testrun.normalize_reload(last if last is not None else 0))))
            elif ev == "disable":
                out.append((e["t"], ("off",)))
    return out


def _fmt_events(evs):
    if not evs:
        return "no events"
    out = []
    for e in evs:
        if e[0] == "on":
            out.append("on (reload %d, about %.0f Hz)" % (e[1], 1193182.0 / e[1]))
        else:
            out.append("off")
    return ", ".join(out)


def _interval_name(k, syncs):
    if k == 0:
        return "before sync %d" % syncs[0] if syncs else "in the whole run"
    if k >= len(syncs):
        return "after sync %d (to the end)" % syncs[-1]
    return "between sync %d and sync %d" % (syncs[k - 1], syncs[k])


def _compare_speaker(exp, result, text, report, finished_all):
    times = result.get("serial_bytes_times") or []
    tp = times[4] if len(times) > 4 and text.startswith(BOOT_CRUMBS) else 0
    got = normalize_speaker(result.get("speaker") or [], tp)
    run_syncs = list(result.get("syncs") or [])
    syncs = exp.sync_numbers
    bounds = [s["t"] for s in run_syncs]
    per = [[] for _ in range(len(bounds) + 1)]
    for t, ev in got:
        k = sum(1 for b in bounds if b < t)
        per[k].append(ev)
    bad = 0
    n_ok = 0
    for k, want in enumerate(exp.speaker):
        complete = finished_all or k < len(bounds)
        if not complete:
            continue
        have = per[k] if k < len(per) else []
        if have != want:
            bad += 1
            lines = ["expected: %s" % _fmt_events(want), "got:      %s" % _fmt_events(have)]
            if want and not have:
                lines.append("no sound was started: BEEP must write the PIT (port 0x43, 0x42 twice) and set bits 0-1 of port 0x61")
            report.add("speaker", "SPEAKER EVENTS differ %s" % _interval_name(k, syncs), lines)
        else:
            n_ok += 1
    if not bad:
        report.checked.append("speaker events in %d interval(s)" % n_ok)


def _compare_gap_diffs(exp, result, report, by):
    for a1, b1, a2, b2, tol in getattr(exp, "gap_diffs", []):
        if all(n in by for n in (a1, b1, a2, b2)):
            ref = by[b1]["t"] - by[a1]["t"]
            gap = by[b2]["t"] - by[a2]["t"]
            if abs(gap - ref) > tol:
                report.add("gap", "TIMING: sync %d to sync %d took %.0f ms, but the reference interval (the same syncs "
                           "without the code under test, sync %d to %d) took %.0f ms (plus or minus %d allowed)" % (a2, b2, gap, a1, b1, ref, tol),
                           ["The time is measured from the arrival of the first S line to the arrival of the second.",
                            "Too long: the code between the syncs waits when it should return at once." if gap > ref else
                            "Too short: the code between the syncs is quicker than the reference."])
            else:
                report.checked.append("sync %d to %d took %.0f ms, the reference %.0f ms" % (a2, b2, gap, ref))
        else:
            report.notes.append("timing of sync %d to %d against %d to %d not checked: a sync was not reached" % (a2, b2, a1, b1))


def _compare_gaps(exp, result, report):
    by = {}
    for s in result.get("syncs") or []:
        by.setdefault(s["number"], s)
    _compare_gap_diffs(exp, result, report, by)
    for a, b, ms, tol in exp.gaps:
        if a in by and b in by:
            gap = by[b]["t"] - by[a]["t"]
            if abs(gap - ms) > tol:
                report.add("gap", "TIMING: sync %d to sync %d took %.0f ms, expected %d ms (plus or minus %d)" % (a, b, gap, ms, tol),
                           ["The time is measured from the arrival of the first S line to the arrival of the second.",
                            "Too long: the code between the two syncs waits more than it should." if gap > ms else
                            "Too short: the code between the two syncs does not wait long enough (for WAIT_TICK: it returned early)."])
            else:
                report.checked.append("sync %d to %d took %.0f ms" % (a, b, gap))
        else:
            report.notes.append("timing of sync %d to %d not checked: sync %d was not reached" % (a, b, b if a in by else a))


def compare(exp, result, run_dir, sizes=None, src_dir=None, label=""):
    """Compare a run with the expected results; returns a Report."""
    report = Report(label or exp.name)
    status = result.get("status")
    if status == "error":
        report.add("runner", "THE RUNNER FAILED (not the program)", [str(result.get("error") or result.get("reason"))])
        return report
    text = result.get("serial_text", "")
    pos = _check_breadcrumbs(exp, result, text, report, sizes, src_dir)
    if pos is None:
        return report
    ok_all = _walk(exp, result, text, pos, report, sizes, src_dir)
    structural = any(f.kind in ("crash", "hang", "truncated", "mismatch", "extra") for f in report.findings)
    if not structural and status in ("hang", "crash"):
        report.add(status if status == "hang" else "crash", "THE RUN ENDED AS %s although all expected output arrived" % status.upper(),
                   [str(result.get("reason"))] + _hang_lines(result, text, len(text), ""))
        structural = True
    reached = {s["number"] for s in result.get("syncs") or []}
    shots_by_sync = {}
    for s in result.get("screenshots") or []:
        shots_by_sync.setdefault(s["sync"], s)
    nshots = 0
    for shot in exp.shots:
        if shot.sync not in reached:
            if not structural:
                report.add("pixels", "SCREENSHOT '%s': the program never reached sync %d" % (shot.name, shot.sync))
            else:
                report.notes.append("screenshot '%s' not compared: sync %d was not reached" % (shot.name, shot.sync))
            continue
        if _compare_shot(shot, shots_by_sync.get(shot.sync), run_dir, report):
            nshots += 1
    if nshots:
        report.checked.append("%d screenshot(s), every pixel" % nshots)
    if exp.speaker is not None:
        _compare_speaker(exp, result, text, report, finished_all=not structural)
    _compare_gaps(exp, result, report)
    return report


# ---------------------------------------------------------------------------------------------------
# selftest support: the run a correct program gives, and ways to break it
# ---------------------------------------------------------------------------------------------------

def perfect_run(exp, plan, run_dir):
    """The result.json a correct program would give for this Expected (with plausible times), with the
    screenshots' .rgb files written into run_dir."""
    os.makedirs(run_dir, exist_ok=True)
    pieces = []
    if exp.boot:
        pieces.append(("boot", BOOT_CRUMBS))
    for s in exp.segments:
        pieces.append((s, s.render()))
    text = "".join(p[1] for p in pieces)
    offs = []
    o = 0
    for seg, t in pieces:
        offs.append((seg, o, o + len(t)))
        o += len(t)
    times = []
    t = 480.0
    for _ in text:
        t += 0.2
        times.append(t)
    steps = {}
    for n, st in (plan.get("syncs") or {}).items():
        d = 0
        for step in st:
            if "wait_ms" in step:
                d += step["wait_ms"]
            if "screenshot" in step:
                d += 100
        steps[int(n)] = d
    lines_iter = [m for m in re.finditer(r"(?m)^S ([0-9A-F]{8})\n", text)]
    # make room for every sync's steps, then for the expected gaps
    for m in lines_iter:
        n = int(m.group(1), 16)
        i = m.end() - 1
        need = steps.get(n, 0) + 3.0
        if i + 1 < len(times):
            delta = times[i] + need - times[i + 1]
            if delta > 0:
                for j in range(i + 1, len(times)):
                    times[j] += delta
    first_end = {}
    for m in lines_iter:
        first_end.setdefault(int(m.group(1), 16), m.end() - 1)
    for a, b, ms, _tol in exp.gaps:
        if a in first_end and b in first_end:
            delta = ms - (times[first_end[b]] - times[first_end[a]])
            if delta > 0:
                for j in range(first_end[a] + 1, len(times)):
                    times[j] += delta
    syncs = []
    for m in lines_iter:
        n = int(m.group(1), 16)
        ts = times[m.end() - 1]
        syncs.append({"number": n, "t": ts, "answered_t": ts + steps.get(n, 0) + 2.0, "steps": []})
    shots = []
    for sh in exp.shots:
        with open(os.path.join(run_dir, sh.name + ".rgb"), "wb") as f:
            f.write(sh.rgb())
        t0 = next((s["t"] for s in syncs if s["number"] == sh.sync), 0)
        shots.append({"name": sh.name, "t": t0 + 100, "sync": sh.sync, "width": 320, "height": 200,
                      "png": sh.name + ".png", "rgb": sh.name + ".rgb"})
    t_end = (times[-1] if times else 480.0) + 100
    speaker = [{"t": 51.0, "event": "enable", "args": None}, {"t": 51.1, "event": "update", "args": [0, 0]},
               {"t": 51.2, "event": "update", "args": [0, 0]}, {"t": 51.2, "event": "update", "args": [0, 2048]},
               {"t": 53.0, "event": "disable", "args": None}]
    if exp.speaker:
        tp = times[4] if exp.boot and len(times) > 4 else 480.0
        edges = [tp] + [s["answered_t"] for s in syncs]
        ends = [s["t"] for s in syncs] + [t_end - 50]
        prev_reload = 2048
        for k, evs in enumerate(exp.speaker):
            lo = edges[min(k, len(edges) - 1)]
            hi = ends[min(k, len(ends) - 1)]
            for j, ev in enumerate(evs):
                tt = lo + (hi - lo) * (j + 1) / (len(evs) + 1)
                if ev[0] == "on":
                    r = ev[1]
                    for args in ([3, prev_reload], [3, (prev_reload & 0xFF00) | (r & 0xFF)], [3, r]):
                        speaker.append({"t": tt, "event": "update", "args": args})
                    speaker.append({"t": tt, "event": "enable", "args": None})
                    prev_reload = r
                else:
                    speaker.append({"t": tt, "event": "disable", "args": None})
    all_lines = []
    start = 0
    for i, ch in enumerate(text):
        if ch == "\n":
            all_lines.append({"t": times[i], "t_first": times[start], "text": text[start:i]})
            start = i + 1
    return {"status": "ok", "exit_code": 0, "reason": "simulated perfect run", "error": None,
            "serial_text": text, "serial_bytes": len(text), "serial_bytes_times": times, "lines": all_lines,
            "partial_line": ({"t_first": times[start], "text": text[start:]} if start < len(text) else None),
            "syncs": syncs, "on_text": [], "screenshots": shots, "speaker": speaker, "lifecycle": [],
            "crash": None, "crashes": [], "page_errors": [], "stop": None, "hang": None, "console": [],
            "elapsed_ms": t_end, "plan": plan,
            "_seg_ranges": [(i - (1 if exp.boot else 0), a, b) for i, (s, a, b) in enumerate(offs) if s != "boot"]}


def _clone(result, run_dir, work_dir):
    r = copy.deepcopy(result)
    os.makedirs(work_dir, exist_ok=True)
    for s in r["screenshots"]:
        src = os.path.join(run_dir, s["rgb"])
        with open(src, "rb") as f, open(os.path.join(work_dir, s["rgb"]), "wb") as g:
            g.write(f.read())
    return r


def _cut(r, n):
    """Keep only the first n characters of the serial text (and what depended on them)."""
    r["serial_text"] = r["serial_text"][:n]
    r["serial_bytes_times"] = r["serial_bytes_times"][:n]
    r["serial_bytes"] = n
    tmax = r["serial_bytes_times"][-1] if n else 0
    r["syncs"] = [s for s in r["syncs"] if s["t"] <= tmax]
    keep = {s["number"] for s in r["syncs"]}
    r["screenshots"] = [s for s in r["screenshots"] if s["sync"] in keep]
    r["speaker"] = [e for e in r["speaker"] if e["t"] <= tmax + 1]
    r["lines"] = []
    r["partial_line"] = None


def _splice(r, a, b, new):
    """Replace characters a..b of the serial text by new."""
    t = r["serial_text"]
    d = len(new) - (b - a)
    r["serial_text"] = t[:a] + new + t[b:]
    times = r["serial_bytes_times"]
    pad = [times[a] if a < len(times) else times[-1]] * len(new)
    r["serial_bytes_times"] = times[:a] + pad + times[b:]
    r["serial_bytes"] = len(r["serial_text"])
    return d


class Mutation:
    def __init__(self, name, fn, kinds, words):
        self.name, self.fn, self.kinds, self.words = name, fn, kinds, words


def _seg_range(r, exp, pred):
    for i, a, b in r["_seg_ranges"]:
        if pred(exp.segments[i], i):
            return i, a, b
    return None


def _crash_line(exp):
    mods = [p for p in exp.parts if p.get("id")]
    p = mods[-1] if mods else (exp.parts[0] if exp.parts else {"start": 0x7C00})
    return "X %08X 00000008 00000046 00000000\n" % (p["start"] + 4), p


def m_dump_byte(exp, r, label_pref):
    def pred(s, i):
        return s.kind == "dump" and any(s.dump.mask) and s.dump.label.startswith("preflight:") == label_pref
    hit = _seg_range(r, exp, pred)
    if not hit:
        return None
    i, a, b = hit
    d = exp.segments[i].dump
    k = next(j for j in range(d.count) if d.mask[j])
    header = len(exp.segments[i].text.split("\n", 1)[0]) + 1
    p = a + header + (k // 16) * 48 + (k % 16) * 3
    _splice(r, p, p + 2, "%02X" % (d.data[k] ^ 0x5A))
    return r


def m_dump(exp, r, **_):
    return m_dump_byte(exp, r, False)


def m_preflight(exp, r, **_):
    return m_dump_byte(exp, r, True)


def m_missing_line(exp, r, **_):
    hit = _seg_range(r, exp, lambda s, i: s.kind in ("text", "pattern") and s.render().endswith("\n")
                     and not s.render().startswith(("T\n", "END", "\nHALT", "OP?")) and s.cmd != -1
                     and not (s.kind == "pattern" and s.crash))
    if not hit:
        return None
    i, a, b = hit
    _splice(r, a, b, "")
    return r


def m_x_line(exp, r, **_):
    if len(r["_seg_ranges"]) < 2:
        return None
    i, a, b = r["_seg_ranges"][1] if not exp.boot else r["_seg_ranges"][0]
    line, _p = _crash_line(exp)
    _cut(r, a)
    r["serial_text"] += line
    r["serial_bytes_times"] += [r["serial_bytes_times"][-1] + 0.2] * len(line)
    r["serial_bytes"] = len(r["serial_text"])
    parts = line.split()
    r["crash"] = {"kind": "handler", "t": r["serial_bytes_times"][-1], "line": line.strip(), "dwords": parts[1:5]}
    r["crashes"] = [r["crash"]]
    if not exp.expect_crash:
        r["status"] = "crash"
        r["reason"] = "crash report from BOOT's handler"
    return r


def m_hang(exp, r, **_):
    if len(r["_seg_ranges"]) < 3:
        return None
    i, a, b = r["_seg_ranges"][len(r["_seg_ranges"]) // 2]
    seg = exp.segments[i]
    half = a + max(0, len(seg.render()) // 2) if seg.kind == "text" and len(seg.render()) > 3 else a
    _cut(r, half)
    r["status"], r["reason"] = "hang", "no serial output for 5000 ms (the program is stuck or waiting)"
    t = r["serial_text"]
    last = t.rsplit("\n", 1)
    r["hang"] = {"kind": "idle", "limit_ms": 5000, "last_line": last[0].split("\n")[-1] if "\n" in t else None,
                 "last_line_t": None, "partial_line": last[1] if len(last) > 1 else t}
    return r


def m_cbang(exp, r, **_):
    have_c = {s.cmd for s in exp.segments if s.kind == "pattern" and s.sample.startswith("C!")}
    for ci, c in enumerate(exp.commands):
        if c.op == OP_CALL and ci not in have_c:
            nxt = _seg_range(r, exp, lambda s, i, ci=ci: s.cmd is not None and s.cmd > ci)
            if nxt:
                _i, a, _b = nxt
                _splice(r, a, a, "C! 0009EFFC 00000446 00003FFF\n")
                return r
    return None


def m_pattern(exp, r, **_):
    hit = _seg_range(r, exp, lambda s, i: s.kind == "pattern" and s.sample.startswith("C!"))
    if not hit:
        return None
    i, a, b = hit
    new = exp.segments[i].sample.split(" ")
    new[2] = "%08X" % (int(new[2], 16) ^ 0x400)      # the direction flag the wrong way round
    _splice(r, a, b, " ".join(new))
    return r


def m_pixel(exp, r, run_dir=None, **_):
    if not exp.shots:
        return None
    sh = exp.shots[0]
    name = next((s["rgb"] for s in r["screenshots"] if s["sync"] == sh.sync), None)
    if not name:
        return None
    p = os.path.join(run_dir, name)
    with open(p, "rb") as f:
        b = bytearray(f.read())
    o = 3 * (2 * 320 + 3)
    for j in range(3):
        b[o + j] ^= 0x55
    with open(p, "wb") as f:
        f.write(b)
    return r


def m_speaker(exp, r, **_):
    if not exp.speaker or not any(exp.speaker):
        return None
    if not any(e["event"] == "enable" for e in r["speaker"][5:]):
        return None
    for j in range(len(r["speaker"]) - 1, 4, -1):
        if r["speaker"][j]["event"] == "enable":
            del r["speaker"][j]
            return r
    return None


def m_extra(exp, r, **_):
    if any(s.kind == "prefix" for s in exp.segments):
        return None
    _splice(r, len(r["serial_text"]), len(r["serial_text"]), "JUNK\n")
    return r


def m_gap_diff(exp, r, **_):
    if not getattr(exp, "gap_diffs", None):
        return None
    a1, b1, a2, b2, tol = exp.gap_diffs[0]
    for s in r["syncs"]:
        if s["number"] >= b2:                       # a late arrival: the interval a2..b2 is longer than the reference
            s["t"] += tol + 100
    return r


def m_gap(exp, r, **_):
    if not exp.gaps:
        return None
    a, b, ms, tol = exp.gaps[0]
    for s in r["syncs"]:
        if s["number"] == b:
            s["t"] += tol + 300
            return r
    return None


MUTATIONS = [
    Mutation("a changed DUMP byte", m_dump, {"dump"}, ["expected", "got"]),
    Mutation("a changed preflight DUMP byte", m_preflight, {"preflight"}, ["dependency", "retest"]),
    Mutation("a missing output line", m_missing_line, {"mismatch", "hang", "truncated"}, ["expected"]),
    Mutation("an X (crash) line", m_x_line, {"crash"}, ["crash", "offset"]),
    Mutation("a hang", m_hang, {"hang"}, ["no serial byte", "last output"]),
    Mutation("a C! line", m_cbang, {"cbang"}, ["C!", "direction flag", "ESP"]),
    Mutation("a C! line whose direction flag is wrong", m_pattern, {"pattern"}, ["check failed", "direction flag"]),
    Mutation("a wrong pixel", m_pixel, {"pixels"}, ["row 2, x 3", "expected index"]),
    Mutation("a missing speaker event", m_speaker, {"speaker"}, ["expected", "got"]),
    Mutation("extra output at the end", m_extra, {"extra"}, ["extra output", "JUNK"]),
    Mutation("a wrong time between syncs", m_gap, {"gap"}, ["timing"]),
    Mutation("a slower interval than its reference", m_gap_diff, {"gap"}, ["timing", "reference"]),
]


def selftest_image(image, work_dir, sizes=None, label=""):
    """Simulate the image, check that a perfect run passes and every applicable mutation fails with a message that
    names the problem. Returns (ok, lines)."""
    exp = image.simulate()
    plan = image.plan()
    out = []
    ok = True
    run_dir = os.path.join(work_dir, "perfect")
    perfect = perfect_run(exp, plan, run_dir)
    rep = compare(exp, perfect, run_dir, sizes, None, label)
    if not rep.passed:
        out.append("  the simulated perfect run FAILED the comparison:")
        out.append("    " + rep.text().replace("\n", "\n    "))
        return False, out
    out.append("  perfect run passes (%s)" % "; ".join(rep.checked))
    caught = []
    skipped = []
    for k, mu in enumerate(MUTATIONS):
        wd = os.path.join(work_dir, "mut%d" % k)
        r = _clone(perfect, run_dir, wd)
        r2 = mu.fn(exp, r, run_dir=wd)
        if r2 is None:
            skipped.append(mu.name)
            continue
        rep = compare(exp, r2, wd, sizes, None, label)
        text = rep.text().lower()
        if rep.passed:
            ok = False
            out.append("  MUTATION NOT DETECTED: %s" % mu.name)
        elif not (rep.kinds() & mu.kinds):
            ok = False
            out.append("  MUTATION %s gave the wrong report (kinds %s, wanted one of %s):" % (
                mu.name, sorted(rep.kinds()), sorted(mu.kinds)))
            out.append("    " + rep.text().replace("\n", "\n    "))
        elif not all(w.lower() in text for w in mu.words):
            ok = False
            out.append("  MUTATION %s: the message does not say %s:" % (mu.name, [w for w in mu.words if w.lower() not in text]))
            out.append("    " + rep.text().replace("\n", "\n    "))
        else:
            caught.append(mu.name)
    out.append("  %d mutation(s) caught: %s" % (len(caught), ", ".join(caught)))
    if skipped:
        out.append("  not applicable here: %s" % ", ".join(skipped))
    return ok, out
