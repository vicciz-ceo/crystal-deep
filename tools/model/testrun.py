"""Test images: a TESTRUN descriptor, fixture data, a run plan, and the expected results (DESIGN.md sections 9, 10).

A module test is a list of TestImage objects. Each one is "BOOT + TESTRUN + SYS + the module under test + the
modules it needs + fixture data + a descriptor". The descriptor is a sequence of commands for TESTRUN; the
expected serial text, dumps, screenshots and speaker events are found by running the same commands on the model
(tools/model), so a test is only a sequence of commands, and it can be proven against its own simulation before
any program bytes exist (tools/test --selftest).

Writing a test (tools/model/tests/<id lowercase>.py), worked example for RAY_SETUP at column 160:

    from model.testrun import TestImage
    import layout
    G = layout.GLOBAL_ADDR

    def images():
        t = TestImage("centre", "RAY_SETUP for the middle column with the player facing east",
                      parts=("M06", "M19"))              # modules from src/ besides BOOT, TESTRUN and SYS
        t.case("CAMX table made by MATH is right (preflight)")
        t.call("M06")                                    # MATH makes SIN and CAMX
        t.dump(layout.TABLES["CAMX"], 1280, label="preflight:M06")   # a wrong table blames M06, not M19
        t.case("column 160, angle 0")
        t.set(G["POS_X"], 0x00018000)                    # the model runs the same commands
        t.set(G["POS_Y"], 0x00018000)
        t.set(G["DIR_X"], 0x00010000)
        t.set(G["DIR_Y"], 0)
        t.set(G["PLANE_X"], 0)
        t.set(G["PLANE_Y"], 0x0000A8F5)
        t.set(G["COL"], 160)
        t.call("M19")                                    # entry name, 'M10.DRAW_NUM' or an address
        t.dump(G["RAY_DIR_X"], 4 * 10, label="RAY_SETUP outputs")      # RAY_DIR_X..MAP_Y; the model gives the bytes
        return [t]

API (every command method returns the command's number, starting at 1; at most 320 commands per image):
    TestImage(name, about, parts=(), substitute=None, base=("M00", "T01", "M02"))
        parts       module ids taken from src/ besides the base (the module under test is added by tools/test
                    if you forget it); substitute = {id: hex text} puts that text in the module's slot instead
                    of src/<id>.hex (a test level in D01's slot: see hex_text()); base can change for
                    bootstrap tests.
    set(addr, value) setb(addr, value) fill(addr, byte, count) copy(dst, src, count)
    set_global(name, value)            dump_globals(first, last=None, label="")   by tools/layout.py names
    call(entry, b=0, c=0, note="")     EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0 (TESTRUN's CALL)
    dump(addr, count, label="", ignore=())   expected bytes = the model's memory at that moment; bytes the model
                    cannot predict (marked by the model, e.g. PACE_LAST) and the ignore items (a global name,
                    (addr, size), or a range object) are not compared. label "preflight:<ID>" blames <ID>.
    blit() idpal() end() bad_op(op)    sync(keys=(), screenshot=None, wait_ms=0, note="")
    sync returns its number (1, 2, ...). screenshot=True names it "s<N>"; a string names it. keys: scancodes
                    (ints, "1E" hex strings, or make("W"), release("W"), tap("W") lists); they are also queued in the
                    model's keyboard, so INPUT's model sees them. Sync steps run in the order screenshot, keys, wait.
    expect_gap_diff(a1, b1, a2, b2, tolerance_ms)   gap(a2, b2) - gap(a1, b1) within plus or minus tolerance_ms
    expect_gap(sync_a, sync_b, ms, tolerance_ms)   time from sync a's S line to sync b's S line (it includes a's
                    own steps, so use syncs without steps to time a WAIT_TICK loop)
    case(title)                        a heading for the commands that follow (used by --describe and reports)
    put(data, at=None) -> addr         bytes into the fixture area 0xA700-0xAFFF (2,304 bytes)
    put_hex_file(path, at=None) -> addr    the bytes of a hand-typed hex file, into the fixture area
    at_hex(address, path)              a hand-typed hex file anywhere (tools/build --at)
    expect_bytes(addr, data)           what the model should believe is at addr (D01: the card's level bytes)
    model_routine(addr, fn, name)      a Python model of a fixture routine: fn(machine, regs) may return
                    Breaks(esp=-4, df=True, x87=1) to say TESTRUN will print a C! line after it
    encode() -> descriptor bytes      plan() -> tools/run plan      simulate(image_bytes=None) -> Expected
    RawImage(name, about, ...)         images without TESTRUN (BOOT and SYS tests): expect_text, expect_line,
                    expect_prefix, expect_fill, expect_screen, plan_sync.
The expected values are never computed from program bytes: simulate() runs on an image whose module slots are CC.
"""
import hashlib
import math
import os
import re
import struct
import sys

_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import layout  # noqa: E402

from model import modules, rom  # noqa: E402
from model.machine import Machine, ModelError, boot_machine, u32  # noqa: E402

ROOT = os.path.dirname(_TOOLS)

OP_END, OP_CALL, OP_DUMP, OP_COPY, OP_SET, OP_SETB, OP_FILL, OP_BLIT, OP_SYNC, OP_IDPAL = range(10)
OP_NAMES = {OP_END: "END", OP_CALL: "CALL", OP_DUMP: "DUMP", OP_COPY: "COPY", OP_SET: "SET", OP_SETB: "SETB",
            OP_FILL: "FILL", OP_BLIT: "BLIT", OP_SYNC: "SYNC", OP_IDPAL: "IDPAL"}
MAX_COMMANDS = layout.DESCRIPTOR_COMMANDS
STACK_TOP = layout.TABLES["STACK_TOP"]
SYNC_RE_NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
BOOT_CRUMBS = "BDFVP"


class TestError(Exception):
    """The test definition itself is wrong (not a program fault): the message says what to change."""
    __test__ = False


# ---------------------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------------------

def parse_hex_text(text, where="hex text"):
    """The bytes written in a hex text (two-digit tokens separated by whitespace). Counting and formatting only."""
    out = bytearray()
    for ln, line in enumerate(text.replace("\r", "\n").split("\n"), 1):
        for tok in line.split():
            if len(tok) != 2 or any(ch not in "0123456789abcdefABCDEF" for ch in tok):
                raise TestError("%s, line %d: '%s' is not a two-digit hex byte" % (where, ln, tok))
            out.append(int(tok, 16))
    return bytes(out)


def read_hex_file(path):
    p = path if os.path.isabs(path) else os.path.join(ROOT, path)
    try:
        with open(p, "r", encoding="ascii") as f:
            return parse_hex_text(f.read(), p)
    except OSError as e:
        raise TestError("cannot read hex file %s: %s" % (path, e.strerror)) from None


def hex_text(data, per_line=16):
    """Format bytes as hex text (two digits per byte, spaces between, per_line bytes on a line)."""
    data = bytes(data)
    return "".join(" ".join("%02X" % b for b in data[i:i + per_line]) + "\n" for i in range(0, len(data), per_line))


def _flat_keys(items):
    out = []
    for k in items:
        if isinstance(k, (list, tuple)):
            out.extend(_flat_keys(k))
        elif isinstance(k, int):
            out.append(k & 0xFF)
        elif isinstance(k, str):
            if k in layout.SCANCODES:
                out.extend(make(k))
            else:
                try:
                    out.append(int(k, 16) & 0xFF)
                except ValueError:
                    raise TestError("key %r is not a scancode (use an int, a hex string like '1E', or make('W'))" % (k,)) from None
        else:
            raise TestError("key %r is not a scancode" % (k,))
    return out


def make(name):
    """Scancodes sent when the key goes down ('W', 'Enter', 'Up', ...); arrows get the E0 prefix."""
    code = layout.SCANCODES[name]
    return [0xE0, code] if name in ("Up", "Down", "Left", "Right") else [code]


def release(name):
    code = layout.SCANCODES[name] | 0x80
    return [0xE0, code] if name in ("Up", "Down", "Left", "Right") else [code]


def tap(name):
    return make(name) + release(name)


class Breaks:
    """Returned by a fixture routine's model: TESTRUN will find its rules broken and print a C! line.
    esp: bytes added to ESP (negative = lower); df: direction flag left set; x87: values left on the x87 stack."""

    def __init__(self, esp=0, df=False, x87=0):
        self.esp, self.df, self.x87 = esp, df, x87


def entry_names():
    """address -> display name ('M19 RAY_SETUP', 'M10 TEXT.DRAW_NUM')."""
    names = {}
    for mod in layout.MODULES:
        for e in mod["entries"]:
            addr = mod["slot"] + e["offset"]
            names[addr] = ("%s %s" % (mod["id"], mod["name"])) if len(mod["entries"]) == 1 else \
                "%s %s.%s" % (mod["id"], mod["name"], e["name"])
    return names


_ENTRY_NAMES = entry_names()


# ---------------------------------------------------------------------------------------------------
# expected results
# ---------------------------------------------------------------------------------------------------

class Command:
    """One 16-byte TESTRUN command (op, a, b, c) plus what the test writer said about it."""
    __slots__ = ("op", "a", "b", "c", "note", "label", "ignore", "case", "keys", "screenshot", "wait_ms", "number")

    def __init__(self, op, a=0, b=0, c=0, note="", label="", ignore=(), case="", keys=(), screenshot=None,
                 wait_ms=0):
        self.op, self.a, self.b, self.c = op, u32(a), u32(b), u32(c)
        self.note, self.label, self.ignore, self.case = note, label, tuple(ignore), case
        self.keys, self.screenshot, self.wait_ms = tuple(keys), screenshot, wait_ms
        self.number = 0

    def encode(self):
        return struct.pack("<4I", self.op, self.a, self.b, self.c)

    def describe(self, extra_names=None):
        names = dict(_ENTRY_NAMES)
        names.update(extra_names or {})
        op = self.op
        if op == OP_CALL:
            s = "CALL %s (b=0x%X, c=0x%X)" % (names.get(self.a, "address 0x%X" % self.a), self.b, self.c)
        elif op == OP_DUMP:
            s = "DUMP %d byte%s at 0x%X" % (self.b, "" if self.b == 1 else "s", self.a)
            if self.label:
                s += " (%s)" % self.label
        elif op == OP_COPY:
            s = "COPY %d byte%s from 0x%X to 0x%X" % (self.c, "" if self.c == 1 else "s", self.b, self.a)
        elif op == OP_SET:
            s = "SET dword 0x%X = 0x%08X" % (self.a, self.b)
        elif op == OP_SETB:
            s = "SETB byte 0x%X = 0x%02X" % (self.a, self.b & 0xFF)
        elif op == OP_FILL:
            s = "FILL %d byte%s at 0x%X with 0x%02X" % (self.c, "" if self.c == 1 else "s", self.a, self.b & 0xFF)
        elif op == OP_BLIT:
            s = "BLIT (BACKBUF to the screen)"
        elif op == OP_SYNC:
            parts = []
            if self.screenshot:
                parts.append("screenshot %s" % self.screenshot)
            if self.keys:
                parts.append("keys %s" % " ".join("%02X" % k for k in self.keys))
            if self.wait_ms:
                parts.append("wait %d ms" % self.wait_ms)
            s = "SYNC %d%s" % (self.a, (" (" + ", ".join(parts) + ")") if parts else "")
        elif op == OP_IDPAL:
            s = "IDPAL (every palette index gets its own colour)"
        elif op == OP_END:
            s = "END"
        else:
            s = "unknown op 0x%X" % op
        if self.note:
            s += " - " + self.note
        return s


class Seg:
    """One piece of the expected serial stream. kind: 'text' (exact), 'pattern' (a regex, whole lines, with named
    checks), 'dump' (a DUMP's header and bytes), 'prefix' (the stream must continue with this; the rest is ignored).
    cmd: index of the command that prints it (-1 = TESTRUN's own start, None = not a TESTRUN command)."""

    def __init__(self, kind, text="", cmd=None, regex=None, checks=(), sample="", dump=None, hint="", explain=None,
                 crash=False):
        self.kind, self.text, self.cmd = kind, text, cmd
        self.regex = re.compile(regex) if regex is not None else None
        self.checks = list(checks)       # [(name, fn(match) -> bool)]
        self.sample = sample
        self.dump = dump
        self.hint = hint
        self.explain = explain
        self.crash = crash

    def render(self):
        """The text a correct program sends for this piece."""
        if self.kind == "pattern":
            return self.sample
        return self.text


class Dump:
    def __init__(self, addr, count, data, mask, label=""):
        self.addr, self.count, self.data, self.mask, self.label = addr, count, bytes(data), bytes(mask), label


class Shot:
    """An expected screenshot: 64,000 palette indices and the 256 canvas colours they show."""

    def __init__(self, sync, name, indices, palette, idpal):
        self.sync, self.name, self.indices, self.palette, self.idpal = sync, name, bytes(indices), palette, idpal

    def rgb(self):
        out = bytearray()
        for i in self.indices:
            out += bytes(self.palette[i])
        return bytes(out)


class Expected:
    """What a correct run looks like: serial segments, screenshots, speaker events per sync interval, gaps."""

    def __init__(self, name):
        self.name = name
        self.boot = True                 # the stream starts with BDFVP
        self.segments = []
        self.shots = []
        self.speaker = None              # list of lists of ('on', reload) / ('off',), one per sync interval
        self.gaps = []                   # (sync_a, sync_b, ms, tolerance_ms)
        self.gap_diffs = []              # (a1, b1, a2, b2, tolerance_ms): gap(a2, b2) - gap(a1, b1)
        self.sync_numbers = []           # the SYNC numbers in order of execution
        self.commands = []
        self.parts = []                  # regions of the image (dicts) for naming crash addresses
        self.expect_crash = False
        self.extra_names = {}

    def text(self):
        """The whole serial text of a perfect run (after BDFVP)."""
        return "".join(s.render() for s in self.segments)

    def command_text(self, idx):
        if idx is None or idx < 0 or idx >= len(self.commands):
            return "TESTRUN's own start"
        c = self.commands[idx]
        return "command %d: %s" % (idx + 1, c.describe(self.extra_names))

    def window(self, last_cmd, next_cmd):
        """The commands that were running when the output stopped: after the command of the last output that
        arrived, up to and including the command that should have printed the next output."""
        if next_cmd is None:
            return []
        lo = -1 if last_cmd is None else last_cmd
        hi = min(next_cmd, len(self.commands) - 1)
        return [i for i in range(lo + 1, hi + 1)]


def normalize_reload(d):
    """The PIT reload as the emulator reports it: 0 is stored as 65,535."""
    d &= 0xFFFF
    return d if d else 65535


def normalize_model_sound(events):
    out = []
    for e in events:
        out.append(("on", normalize_reload(e[1])) if e[0] == "on" else ("off",))
    return out


def idpal_palette():
    """The canvas colours of IDPAL's DAC: index i = (i & 63, i >> 6, 0) as 6-bit values."""
    return [tuple(rom.canvas_rgb(v) for v in (i & 63, i >> 6, 0)) for i in range(256)]


def canvas_palette(dac):
    return [tuple(rom.canvas_rgb(v) for v in e) for e in dac]


# ---------------------------------------------------------------------------------------------------
# images
# ---------------------------------------------------------------------------------------------------

class ImageBase:
    """What every test image shares: its parts, fixture bytes, hand-typed files, the plan and the image bytes."""

    def __init__(self, name, about, parts=(), substitute=None, base=("M00", "T01", "M02")):
        if not SYNC_RE_NAME.match(name):
            raise TestError("image name %r must match [A-Za-z0-9_.-]+ (it becomes a folder name)" % name)
        self.name, self.about = name, about
        self.base = tuple(base)
        self.parts = tuple(parts)
        self.substitute = dict(substitute or {})
        for mid in self.base + self.parts + tuple(self.substitute):
            if mid not in layout.MODULE_BY_ID:
                raise TestError("image %s: unknown module id %r (known: %s)" % (
                    name, mid, ", ".join(m["id"] for m in layout.MODULES)))
        self._fixture = []               # [(addr, bytes)]
        self._at = []                    # [(addr, path, bytes)]
        self._expect_bytes = []
        self._routines = {}
        self._routine_names = {}
        self._syncs = {}                 # number -> dict(keys, screenshot, wait_ms)
        self.stop_text = "HALT\n"
        self.stop_extra_ms = 100
        self.stop_occurrence = 1
        self.expect_crash = False
        self.extra_timeout_ms = 0
        self.idle_ms = None

    # -- parts and fixtures ------------------------------------------------------------------------

    def module_ids(self, extra=None):
        """Module ids placed from src/ (base, parts, and the module under test), without the substituted ones."""
        ids = []
        for mid in list(self.base) + list(self.parts) + ([extra] if extra else []):
            if mid not in ids and mid not in self.substitute:
                ids.append(mid)
        return ids

    def dependencies(self, module_id=None):
        """Ids of the other modules this image needs from src/ (these must have passed their own tests)."""
        return [m for m in self.module_ids(module_id) if m != module_id]

    def put(self, data, at=None):
        data = bytes(data)
        lo, hi = layout.FIXTURE, layout.FIXTURE + layout.FIXTURE_SIZE
        if at is None:
            at = lo
            for a, d in sorted(self._fixture):
                if a + len(d) > at:
                    at = (a + len(d) + 15) & ~15
        if at < lo or at + len(data) > hi:
            raise TestError("fixture data of %d bytes at 0x%X does not fit the fixture area 0x%X-0x%X" % (
                len(data), at, lo, hi - 1))
        for a, d in self._fixture:
            if at < a + len(d) and a < at + len(data):
                raise TestError("fixture data at 0x%X overlaps earlier fixture data at 0x%X" % (at, a))
        self._fixture.append((at, data))
        return at

    def put_hex_file(self, path, at=None):
        return self.put(read_hex_file(path), at)

    def at_hex(self, address, path):
        data = read_hex_file(path)
        for a, p, d in self._at:
            if address < a + len(d) and a < address + len(data):
                raise TestError("hex file %s at 0x%X overlaps %s at 0x%X" % (path, address, p, a))
        self._at.append((address, path, data))

    def expect_bytes(self, addr, data):
        """Tell the model what is at addr when the program starts (D01: the card's bytes). The image is not changed."""
        self._expect_bytes.append((addr, bytes(data)))

    def model_routine(self, addr, fn, name=""):
        self._routines[addr] = fn
        if name:
            self._routine_names[addr] = name

    # -- sync plan ---------------------------------------------------------------------------------

    def _add_sync(self, number, keys, screenshot, wait_ms):
        if screenshot is True:
            screenshot = "s%d" % number
        if screenshot is not None and screenshot is not False:
            if not SYNC_RE_NAME.match(screenshot) or screenshot.startswith("."):
                raise TestError("screenshot name %r must match [A-Za-z0-9_.-]+" % (screenshot,))
        else:
            screenshot = None
        if wait_ms < 0:
            raise TestError("wait_ms must be >= 0")
        names = [s["screenshot"] for s in self._syncs.values() if s["screenshot"]]
        if screenshot and screenshot in names:
            raise TestError("two syncs use the screenshot name %r" % screenshot)
        self._syncs[number] = {"keys": _flat_keys(keys), "screenshot": screenshot, "wait_ms": int(wait_ms)}

    def plan(self):
        """The tools/run plan: the steps of every sync, the stop text and the limits."""
        syncs = {}
        waits = 0
        shots = 0
        for n in sorted(self._syncs):
            s = self._syncs[n]
            steps = []
            if s["screenshot"]:
                steps.append({"screenshot": s["screenshot"]})
                shots += 1
            if s["keys"]:
                steps.append({"keys": ["%02X" % k for k in s["keys"]]})
            if s["wait_ms"]:
                steps.append({"wait_ms": s["wait_ms"]})
                waits += s["wait_ms"]
            if steps:
                syncs[str(n)] = steps
        # DESIGN.md section 10 says "30 s in all". The runner's pauses (wait steps) and screenshot delays are part of the
        # run, so the limit is 30 s of the program's own time plus those: 30 s + the sum of the waits + 150 ms per screenshot.
        plan = {"timeout_ms": 30000 + waits + 150 * shots + self.extra_timeout_ms,
                "syncs": syncs,
                "stop": {"text": self.stop_text, "occurrence": self.stop_occurrence, "extra_ms": self.stop_extra_ms},
                "expect_crash": self.expect_crash}
        if self.idle_ms is not None:
            plan["idle_ms"] = self.idle_ms
        return plan

    # -- the image ---------------------------------------------------------------------------------

    def fixture_bytes(self):
        if not self._fixture:
            return b""
        end = max(a + len(d) for a, d in self._fixture)
        buf = bytearray([layout.FILL]) * (end - layout.FIXTURE)
        for a, d in self._fixture:
            buf[a - layout.FIXTURE:a - layout.FIXTURE + len(d)] = d
        return bytes(buf)

    def descriptor_bytes(self):
        return b""

    def build_args(self, out_dir, img_path, src_dir=None, module_id=None):
        """Write fixture, descriptor and substituted module files into out_dir; return the tools/build image
        arguments (without the program name)."""
        os.makedirs(out_dir, exist_ok=True)
        args = ["image", "-o", img_path]
        if src_dir:
            args += ["--src", src_dir]
        for mid in self.module_ids(module_id):
            args += ["--use", mid]
        for mid, text in self.substitute.items():
            p = os.path.join(out_dir, "substitute_%s.hex" % mid)
            with open(p, "w") as f:
                f.write(text)
            args += ["--use", "%s=%s" % (mid, p)]
        for addr, path, _data in self._at:
            args += ["--at", "0x%X=%s" % (addr, path if os.path.isabs(path) else os.path.join(ROOT, path))]
        fx = self.fixture_bytes()
        if fx:
            p = os.path.join(out_dir, "fixture.bin")
            with open(p, "wb") as f:
                f.write(fx)
            args += ["--fixture", p]
        desc = self.descriptor_bytes()
        if desc:
            p = os.path.join(out_dir, "descriptor.bin")
            with open(p, "wb") as f:
                f.write(desc)
            args += ["--descriptor", p]
        return args

    def placeholder_image(self):
        """The 18,432-byte image with every module slot filled with CC (program bytes never matter to the
        expected results); substituted modules, hand-typed files, fixture data and the descriptor are in place."""
        img = bytearray([layout.FILL]) * layout.IMAGE_SIZE

        def put(addr, data, what):
            if addr < layout.BASE or addr + len(data) > layout.BASE + layout.IMAGE_SIZE:
                raise TestError("%s at 0x%X (+%d) is outside the image" % (what, addr, len(data)))
            img[addr - layout.BASE:addr - layout.BASE + len(data)] = data

        for mid, text in self.substitute.items():
            mod = layout.MODULE_BY_ID[mid]
            data = parse_hex_text(text, "substitute for %s" % mid)
            if len(data) > mod["max_size"]:
                raise TestError("substitute for %s has %d bytes but the slot holds %d" % (mid, len(data), mod["max_size"]))
            put(mod["slot"], data, "substitute for " + mid)
        for addr, path, data in self._at:
            put(addr, data, path)
        for addr, data in self._fixture:
            put(addr, data, "fixture data")
        desc = self.descriptor_bytes()
        if desc:
            put(layout.DESCRIPTOR, desc, "descriptor")
        return bytes(img)

    def parts_table(self, module_id=None):
        """Regions of the image for naming a crash address: dicts with label, id, start, slot_end, used, path."""
        out = []
        for mid in self.module_ids(module_id):
            mod = layout.MODULE_BY_ID[mid]
            out.append({"label": "%s %s" % (mid, mod["name"]), "id": mid, "start": mod["slot"],
                        "slot_end": mod["slot"] + mod["max_size"], "used": None, "path": "src/%s.hex" % mid})
        for mid, text in self.substitute.items():
            mod = layout.MODULE_BY_ID[mid]
            n = len(parse_hex_text(text))
            out.append({"label": "%s %s (substituted by the test)" % (mid, mod["name"]), "id": mid, "start": mod["slot"],
                        "slot_end": mod["slot"] + mod["max_size"], "used": n, "path": None})
        for addr, path, data in self._at:
            out.append({"label": "hand-typed file %s" % path, "id": None, "start": addr, "slot_end": addr + len(data),
                        "used": len(data), "path": path})
        for addr, data in self._fixture:
            out.append({"label": "fixture data", "id": None, "start": addr, "slot_end": addr + len(data),
                        "used": len(data), "path": None})
        desc = self.descriptor_bytes()
        if desc:
            out.append({"label": "test descriptor", "id": None, "start": layout.DESCRIPTOR,
                        "slot_end": layout.DESCRIPTOR + len(desc), "used": len(desc), "path": None})
        return out

    def new_machine(self):
        m = boot_machine(self.placeholder_image())
        for addr, data in self._expect_bytes:
            m.write(addr, data)
        return m

    def describe(self, indent="  "):
        raise NotImplementedError


class TestImage(ImageBase):
    """A TESTRUN test image: commands in, expected results out (see the module docstring)."""
    __test__ = False

    def __init__(self, name, about, parts=(), substitute=None, base=("M00", "T01", "M02")):
        super().__init__(name, about, parts, substitute, base)
        self.commands = []
        self._case = ""
        self._gaps = []
        self._gap_diffs = []
        self.check_speaker = True
        self._sync_count = 0
        self._esp_ref = {}

    # -- commands ----------------------------------------------------------------------------------

    def _add(self, cmd):
        if len(self.commands) >= MAX_COMMANDS:
            raise TestError("image %s: more than %d commands (the descriptor area holds 320 including END)" % (
                self.name, MAX_COMMANDS))
        cmd.case = self._case
        cmd.number = len(self.commands) + 1
        self.commands.append(cmd)
        return cmd.number

    def case(self, title):
        self._case = title

    def set(self, addr, value, note=""):
        return self._add(Command(OP_SET, addr, value, 0, note))

    def setb(self, addr, value, note=""):
        return self._add(Command(OP_SETB, addr, value, 0, note))

    def fill(self, addr, byte, count, note=""):
        if count == 0:
            raise TestError("FILL with a count of 0: DESIGN.md does not define it (a loop on ECX would run 2^32 times)")
        return self._add(Command(OP_FILL, addr, byte, count, note))

    def copy(self, dst, src, count, note=""):
        if count == 0:
            raise TestError("COPY with a count of 0: DESIGN.md does not define it (a loop on ECX would run 2^32 times)")
        return self._add(Command(OP_COPY, dst, src, count, note))

    def resolve_entry(self, entry):
        if isinstance(entry, int):
            return entry
        try:
            return modules.ENTRY_BY_NAME[entry]
        except KeyError:
            near = sorted(n for n in modules.ENTRY_BY_NAME if entry.lower() in n.lower() or n.lower() in entry.lower())
            raise TestError("no entry named %r%s (use 'M19', 'M10.DRAW_NUM' or an address)" % (
                entry, (": did you mean " + ", ".join(near[:6]) + "?") if near else "")) from None

    def call(self, entry, b=0, c=0, note=""):
        return self._add(Command(OP_CALL, self.resolve_entry(entry), b, c, note))

    def dump(self, addr, count, label="", ignore=(), note=""):
        if count < 0 or addr < 0 or addr + count > 0x100000:
            raise TestError("DUMP of %d bytes at 0x%X is outside the 1 MB machine" % (count, addr))
        return self._add(Command(OP_DUMP, addr, count, 0, note, label=label, ignore=ignore))

    def set_global(self, name, value, note=""):
        """SET (or SETB for BOOT_DRIVE) of a global by its tools/layout.py name."""
        if name not in layout.GLOBAL_ADDR:
            raise TestError("no global named %r" % (name,))
        size = {n: sz for (n, _a, sz, _t) in layout.GLOBALS}[name]
        if size != 4 and size != 1:
            raise TestError("%s is a table; use set() with an address" % name)
        return (self.set if size == 4 else self.setb)(layout.GLOBAL_ADDR[name], value, note)

    def dump_globals(self, first, last=None, label="", ignore=(), note=""):
        """DUMP from the start of global 'first' to the end of global 'last' (default: just 'first')."""
        last = last or first
        for n in (first, last):
            if n not in layout.GLOBAL_ADDR:
                raise TestError("no global named %r" % (n,))
        sizes = {n: sz for (n, _a, sz, _t) in layout.GLOBALS}
        lo, hi = layout.GLOBAL_ADDR[first], layout.GLOBAL_ADDR[last] + sizes[last]
        if hi <= lo:
            raise TestError("dump_globals(%r, %r): %s comes before %s in memory" % (first, last, last, first))
        return self.dump(lo, hi - lo, label, ignore, note)

    def blit(self, note=""):
        return self._add(Command(OP_BLIT, 0, 0, 0, note))

    def idpal(self, note=""):
        return self._add(Command(OP_IDPAL, 0, 0, 0, note))

    def sync(self, keys=(), screenshot=None, wait_ms=0, note=""):
        self._sync_count += 1
        n = self._sync_count
        self._add_sync(n, keys, screenshot, wait_ms)
        s = self._syncs[n]
        return self._add(Command(OP_SYNC, n, 0, 0, note, keys=s["keys"], screenshot=s["screenshot"],
                                 wait_ms=s["wait_ms"])) and n

    def end(self, note=""):
        return self._add(Command(OP_END, 0, 0, 0, note))

    def bad_op(self, op, note=""):
        if 0 <= op <= 9:
            raise TestError("bad_op(%d): %d is a real TESTRUN op" % (op, op))
        return self._add(Command(op & 0xFFFFFFFF, 0, 0, 0, note))

    def expect_gap(self, sync_a, sync_b, ms, tolerance_ms):
        self._gaps.append((sync_a, sync_b, ms, tolerance_ms))

    def expect_gap_diff(self, a1, b1, a2, b2, tolerance_ms):
        """The time from sync a2 to sync b2 minus the time from sync a1 to sync b1 is within 0 plus or minus tolerance_ms
        (a reference run of the same syncs without the code under test cancels the runner's own latency)."""
        self._gap_diffs.append((a1, b1, a2, b2, tolerance_ms))

    # -- encoding ----------------------------------------------------------------------------------

    def final_commands(self):
        """The commands as TESTRUN will see them: END is added when the list does not end with END or a bad op."""
        cmds = list(self.commands)
        if not cmds or (cmds[-1].op != OP_END and cmds[-1].op < 10):
            if len(cmds) >= MAX_COMMANDS:
                raise TestError("image %s: more than %d commands including the final END" % (self.name, MAX_COMMANDS))
            e = Command(OP_END)
            e.number = len(cmds) + 1
            e.case = self._case
            cmds.append(e)
        return cmds

    def encode(self):
        return b"".join(c.encode() for c in self.final_commands())

    def descriptor_bytes(self):
        return self.encode()

    # -- simulation --------------------------------------------------------------------------------

    def _check_syncs(self):
        known = set(self._syncs)
        for a, b, _ms, _tol in self._gaps:
            for n in (a, b):
                if n not in known:
                    raise TestError("expect_gap names sync %d but the image has only syncs 1-%d" % (n, len(known)))
        for *ns, _tol in self._gap_diffs:
            for n in ns:
                if n not in known:
                    raise TestError("expect_gap_diff names sync %d but the image has only syncs 1-%d" % (n, len(known)))

    def simulate(self, image_bytes=None):
        """Run the commands on the model and return Expected (see testrun's docstring)."""
        self._check_syncs()
        if image_bytes is None:
            m = self.new_machine()
        else:
            m = boot_machine(image_bytes)
            for addr, data in self._expect_bytes:
                m.write(addr, data)
        exp = Expected(self.name)
        exp.commands = self.final_commands()
        exp.parts = self.parts_table()
        exp.expect_crash = self.expect_crash
        exp.extra_names = dict(self._routine_names)
        exp.gaps = list(self._gaps)
        exp.gap_diffs = list(self._gap_diffs)
        cursor = [0]
        self._esp_ref = {}

        def flush(cmd_index, kind_hint=""):
            """Everything the model printed since the last flush becomes a text segment of that command."""
            text = "".join(m.serial[cursor[0]:])
            cursor[0] = len(m.serial)
            if text:
                exp.segments.append(Seg("text", text, cmd_index, hint=kind_hint))

        m.serial.append("T\n")
        flush(-1, "TESTRUN's first output ('T' and a newline)")
        idpal = False
        sound_from = 0
        intervals = []
        for idx, c in enumerate(exp.commands):
            op = c.op
            try:
                if op == OP_END:
                    m.serial.append("END\n")
                    modules.call(m, "M02.HALT")
                elif op == OP_CALL:
                    fn = self._routines.get(c.a) or modules.ENTRIES.get(c.a)
                    if fn is None:
                        raise TestError("command %d: no model for the entry at 0x%X: use model_routine(addr, fn) or an "
                                        "entry name the model knows" % (idx + 1, c.a))
                    res = fn(m, modules.regs_for(c.b, c.c))
                    flush(idx)
                    if isinstance(res, Breaks):
                        exp.segments.append(self._cbang_seg(res, idx))
                elif op == OP_DUMP:
                    self._sim_dump(m, exp, c, idx, cursor)
                elif op == OP_COPY:
                    m.write(c.a, m.read(c.b, c.c))
                elif op == OP_SET:
                    m.w32(c.a, c.b)
                elif op == OP_SETB:
                    m.w8(c.a, c.b)
                elif op == OP_FILL:
                    m.write(c.a, bytes([c.b & 0xFF]) * c.c)
                elif op == OP_BLIT:
                    modules.call(m, "M03.COPY")
                elif op == OP_SYNC:
                    m.serial.append("S %08X\n" % c.a)
                    flush(idx)
                    exp.sync_numbers.append(c.a)
                    intervals.append(normalize_model_sound(m.sound[sound_from:]))
                    sound_from = len(m.sound)
                    if c.screenshot:
                        pal = idpal_palette() if idpal else canvas_palette(m.dac)
                        exp.shots.append(Shot(c.a, c.screenshot, m.read(layout.TABLES["VGA"], layout.TABLES["VGA_SIZE"]),
                                              pal, idpal))
                    m.keys.extend(c.keys)
                elif op == OP_IDPAL:
                    idpal = True
                    m.dac = [[i & 63, i >> 6, 0] for i in range(256)]
                else:
                    m.serial.append("OP? %08X\n" % op)
                    modules.call(m, "M02.HALT")
            except ModelError as e:
                raise TestError("command %d (%s): the model refused it: %s" % (idx + 1, c.describe(exp.extra_names), e)) from None
            if op in (OP_END,) or op >= 10 or (op == OP_CALL and m.halted):
                flush(idx)
                break
        intervals.append(normalize_model_sound(m.sound[sound_from:]))
        exp.speaker = intervals if self.check_speaker else None
        return exp

    def _sim_dump(self, m, exp, c, idx, cursor):
        mask = bytearray(b"\x01" * c.b)
        for addr, size, _why in m.unknown:
            _mask_range(mask, c.a, addr, size)
        for item in c.ignore:
            for addr, size in _ignore_ranges(item):
                _mask_range(mask, c.a, addr, size)
        m.serial.append("D %08X:\n" % c.a)
        modules.call(m, "M02.DUMP", c.a, c.b)
        text = "".join(m.serial[cursor[0]:])
        cursor[0] = len(m.serial)
        exp.segments.append(Seg("dump", text, idx, dump=Dump(c.a, c.b, m.read(c.a, c.b), mask, c.label)))

    def _cbang_seg(self, res, idx):
        esp = STACK_TOP + res.esp
        eflags = 0x46 | (0x400 if res.df else 0)
        tag = (0xFFFF >> (2 * res.x87)) if res.x87 else 0xFFFF
        sample = "C! %08X %08X %08X\n" % (esp, eflags, tag)
        ref = self._esp_ref

        def esp_relative(g, delta=res.esp):
            """Every C! line of one run must show the same TESTRUN stack depth at its CALL: ESP - delta is equal for all of
            them. The first line sets it (its absolute value is only range-checked, because the design does not pin
            TESTRUN's stack depth). So a TESTRUN that reports a wrong ESP, or fails to restore ESP after a bad CALL,
            is caught by the next line."""
            esp = int(g.group(1), 16)
            if ref.get("text") is not g.string:
                ref["text"], ref["saved"] = g.string, esp - delta
                return True
            return esp - delta == ref["saved"]

        checks = [("ESP is a stack address (0009E000-0009F100, multiple of 4)",
                   lambda g: (int(g.group(1), 16) & 3) == 0 and 0x9E000 <= int(g.group(1), 16) <= 0x9F100),
                  ("ESP is %s TESTRUN's own ESP at the CALL (the same saved value in every C! line of this run)" % (
                      "%d below" % -res.esp if res.esp < 0 else "%d above" % res.esp if res.esp > 0 else "equal to"),
                   esp_relative),
                  ("EFLAGS bit 10 (direction flag) %s" % ("set" if res.df else "clear"),
                   lambda g, df=res.df: bool(int(g.group(2), 16) & 0x400) == df),
                  ("EFLAGS bit 1 set (always 1)", lambda g: bool(int(g.group(2), 16) & 2)),
                  ("x87 tag word %08X" % tag, lambda g, t=tag: int(g.group(3), 16) == t)]
        return Seg("pattern", cmd=idx, regex=r"C! ([0-9A-F]{8}) ([0-9A-F]{8}) ([0-9A-F]{8})\n", checks=checks,
                   sample=sample, hint="the C! line TESTRUN prints when a CALL breaks the register rules")

    # -- description -------------------------------------------------------------------------------

    def describe(self, indent="  "):
        lines = []
        lines.append("image '%s': %s" % (self.name, self.about))
        ids = self.module_ids()
        lines.append("%scontains: %s%s" % (indent, ", ".join(ids) if ids else "(nothing from src/)",
                                          ("; test data in the slot of " + ", ".join(sorted(self.substitute))
                                           if self.substitute else "")))
        if self._fixture or self._at:
            bits = ["%d bytes at 0x%X" % (len(d), a) for a, d in sorted(self._fixture)]
            bits += ["hand-typed %s at 0x%X" % (os.path.basename(p), a) for a, p, _d in self._at]
            lines.append("%sfixtures: %s" % (indent, "; ".join(bits)))
        cmds = self.final_commands()
        lines.append("%scommands: %d of at most %d (END included)" % (indent, len(cmds), MAX_COMMANDS))
        groups = []
        for c in cmds:
            if not groups or groups[-1][0] != c.case:
                groups.append([c.case, []])
            groups[-1][1].append(c)
        for title, cs in groups:
            lines.append("%s- %s" % (indent, title or "commands"))
            shown = [c for c in cs if c.op in (OP_CALL, OP_DUMP, OP_SYNC, OP_IDPAL, OP_BLIT, OP_END) or c.op >= 10]
            for c in shown[:12]:
                lines.append("%s    %d. %s" % (indent, c.number, c.describe(self._routine_names)))
            if len(shown) > 12:
                lines.append("%s    ... %d more commands that print or check" % (indent, len(shown) - 12))
            quiet = [c for c in cs if c not in shown]
            if quiet:
                used = sorted({OP_NAMES[c.op] for c in quiet})
                lines.append("%s    plus %d set-up command%s (%s)" % (indent, len(quiet), "" if len(quiet) == 1 else "s",
                                                                       ", ".join(used)))
        dumps = [c for c in cmds if c.op == OP_DUMP]
        calls = [c for c in cmds if c.op == OP_CALL]
        shots = [c for c in cmds if c.op == OP_SYNC and c.screenshot]
        lines.append("%scompared with the model: the serial text of every command in order" % indent)
        if dumps:
            lines.append("%s  %d DUMP(s), byte for byte (%d bytes), differences named by global, table cell or address" % (
                indent, len(dumps), sum(c.b for c in dumps)))
        pre = sorted({c.label.split(":", 1)[1] for c in dumps if c.label.startswith("preflight:")})
        if pre:
            lines.append("%s  preflight checks of: %s (a difference there blames the dependency, not this module)" % (
                indent, ", ".join(pre)))
        if calls:
            lines.append("%s  %d CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)" % (
                indent, len(calls)))
        if shots:
            lines.append("%s  %d screenshot(s) of 320x200 pixels, exact" % (indent, len(shots)))
        if self.check_speaker:
            try:
                events = sum(len(x) for x in (self.simulate().speaker or []))
            except (TestError, ModelError):
                events = None
            lines.append("%s  speaker: %s" % (indent, "no sound events are expected after BOOT's P" if events == 0 else
                                               "the sound events between the syncs (%s)" % (
                                                   "%d expected" % events if events else "from the model")))
        for a, b, ms, tol in self._gaps:
            lines.append("%s  the time from sync %d to sync %d: %d ms, plus or minus %d" % (indent, a, b, ms, tol))
        for a1, b1, a2, b2, tol in self._gap_diffs:
            lines.append("%s  the time from sync %d to sync %d equals the time from sync %d to sync %d, plus or minus %d ms "
                         "(the second interval has the code under test in it, the first is the reference)" % (
                             indent, a2, b2, a1, b1, tol))
        return "\n".join(lines)


def _ignore_ranges(item):
    if isinstance(item, str):
        if item not in layout.GLOBAL_ADDR:
            raise TestError("ignore=%r: no global with that name" % (item,))
        size = dict((n, s) for (n, _a, s, _t) in layout.GLOBALS)[item]
        return [(layout.GLOBAL_ADDR[item], size)]
    if isinstance(item, range):
        return [(item.start, len(item))]
    if isinstance(item, tuple) and len(item) == 2:
        return [(item[0], item[1])]
    raise TestError("ignore item %r: give a global name, (addr, size) or range(start, stop)" % (item,))


def _mask_range(mask, base, addr, size):
    lo, hi = max(addr, base), min(addr + size, base + len(mask))
    for a in range(lo, hi):
        mask[a - base] = 0


class RawImage(ImageBase):
    """An image without TESTRUN (the BOOT and SYS tests): the expected serial text, patterns and screenshots are
    given directly. The stream after BDFVP is the concatenation of what you add, in order."""

    def __init__(self, name, about, parts=(), substitute=None, base=("M00",)):
        super().__init__(name, about, parts, substitute, base)
        self._segs = []
        self._shots = []
        self.check_speaker = False
        self.boot = True

    def expect_text(self, text, hint="", explain=None):
        self._segs.append(Seg("text", text, None, hint=hint, explain=explain))

    def expect_line(self, regex, sample, checks=(), hint="", crash=False):
        """A whole line matching regex (without the newline); checks = [(name, fn(match))]; sample is a line
        that satisfies it (used for the simulated perfect run)."""
        self._segs.append(Seg("pattern", cmd=None, regex=regex + r"\n", checks=checks, sample=sample + "\n",
                              hint=hint, crash=crash))

    def expect_prefix(self, text, hint=""):
        """The stream continues with text; whatever follows is ignored (the run was stopped there)."""
        self._segs.append(Seg("prefix", text, None, hint=hint))

    def plan_sync(self, number, screenshot=None, keys=(), wait_ms=0):
        self._add_sync(number, keys, screenshot, wait_ms)

    def expect_screen(self, sync, indices, palette=None, idpal=False, name=None):
        """A screenshot of 64,000 palette indices; palette = 256 (r, g, b) canvas colours (default: the BIOS palette)."""
        if len(indices) != 64000:
            raise TestError("expect_screen needs 64,000 indices, not %d" % len(indices))
        pal = palette if palette is not None else canvas_palette(rom.default_palette())
        shot = self._syncs.get(sync, {}).get("screenshot") if name is None else name
        if not shot:
            raise TestError("expect_screen(%d): plan_sync(%d, screenshot=...) first" % (sync, sync))
        self._shots.append(Shot(sync, shot, indices, pal, idpal))

    def expect_fill(self, sync, index, name=None):
        self.expect_screen(sync, bytes([index]) * 64000, name=name)

    def simulate(self, image_bytes=None):
        exp = Expected(self.name)
        exp.boot = self.boot
        exp.segments = list(self._segs)
        exp.shots = list(self._shots)
        exp.expect_crash = self.expect_crash
        exp.parts = self.parts_table()
        exp.sync_numbers = sorted(self._syncs)
        exp.speaker = None
        return exp

    def describe(self, indent="  "):
        lines = ["image '%s': %s" % (self.name, self.about),
                 "%scontains: %s" % (indent, ", ".join(self.module_ids()) or "(nothing from src/)")]
        for a, p, d in self._at:
            lines.append("%shand-typed file %s at 0x%X (%d bytes)" % (indent, os.path.basename(p), a, len(d)))
        lines.append("%sexpected serial text, in order:" % indent)
        for s in self._segs:
            if s.kind == "text":
                lines.append("%s  %r" % (indent, s.text))
            elif s.kind == "pattern":
                what = s.sample.strip()
                chk = "; ".join(n for n, _f in s.checks)
                lines.append("%s  a line like %r%s" % (indent, what, (" (checked: %s)" % chk) if chk else ""))
            else:
                lines.append("%s  then %r again (the run stops there)" % (indent, s.text))
        for sh in self._shots:
            nd = len({b for b in sh.indices})
            lines.append("%sscreenshot at sync %d: 320x200 pixels, %d distinct colour(s)%s" % (
                indent, sh.sync, nd, ", exact palette indices" if sh.idpal else ", real colours of the BIOS palette"))
        if self.expect_crash:
            lines.append("%sthe run is expected to crash (BOOT's handler reports it and reboots)" % indent)
        return "\n".join(lines)
