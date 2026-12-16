"""MAIN's model and its frame-synchronous test images (DESIGN.md section 9 MAIN, section 10).

    from model.game import GameModel, FrameImage, hold, press, release, tap, wait

GameModel follows the MAIN part of section 9 step by step, composed from the module models (modules.call): the
set-up (zero the globals, speaker off, PALETTE, MATH, SHADE, the seven textures, PACE_INIT, LEVEL_INIT, CAMERA, STATE = 0),
then one frame at a time: remember STATE, INPUT, exactly one of the three state blocks (chosen by the remembered STATE),
clear KEYS_HIT when STATE changed, SOUND.TICK, WAIT_TICK, COPY, FRAME += 1. WAIT_TICK is where the test's frame-sync
fixture (tests/fixtures/frame_sync.hex) sends `S <FRAME>` and waits for the runner's `G`: the model calls a hook there.

Timing (the same for the model and the real run; n = FRAME):
    * the S line of frame n is sent after the frame's drawing and before COPY, so a screenshot at sync n shows the
      picture frame n-1 copied (at sync 0 the screen is still blank);
    * keys sent at sync n are in the keyboard buffer when frame n+1 starts: INPUT reads them in frame n+1;
    * speaker events of frame n (BEEP in MOVE or MINE, SOUND.TICK) happen before the S line of frame n.
FRAME is 0 in the first frame. When FRAME is at least the limit at WAIT_TICK, the fixture halts through SYS.HALT.

FrameImage is the test image: the modules of the game, MAIN from src/M01.hex, a 8-byte patch over PRESENT's WAIT_TICK stub,
the frame-sync fixture at 0xA700 and its limit at 0xA7F8. A key script is made by running a "pilot" (a generator that yields
the scancodes to send at each sync and may ask the model what happened: hold a key until a crystal is mined) on the model;
the finished script is plain data (sync number -> scancodes), so the real run needs no feedback.

    t = FrameImage("cycle", "...", parts=GAME_PARTS, substitute={"D01": hex_text(level_bytes(level))}, limit=200)
    def pilot(d):
        yield from wait(3)
        yield from tap("Enter")
        yield from hold("Up", until=lambda: d.crystals >= 1)
        d.shoot("mined")            # a screenshot of the picture frame d.frame has just drawn (at sync d.frame + 1)
        yield []
    t.play(pilot)
    t.expect_changes([(4, 0, 1)])   # STATE changes planned by hand: (frame, STATE before, STATE after)
"""
import os
import struct
import sys

_TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import layout  # noqa: E402

from model import modules  # noqa: E402
from model.machine import ModelError  # noqa: E402
from model.testrun import (Expected, ImageBase, Seg, Shot, TestError, _flat_keys, canvas_palette, make,  # noqa: E402
                           normalize_model_sound, read_hex_file, release as _release_codes)

G = layout.GLOBAL_ADDR
T = layout.TABLES
SC = layout.SCANCODES
ROOT = os.path.dirname(_TOOLS)

SYNC_FIXTURE = "tests/fixtures/frame_sync.hex"
SYNC_PATCH = "tests/fixtures/wait_tick_patch.hex"
SYNC_ADDR = layout.FIXTURE                       # 0xA700: the frame-sync fixture
LIMIT_ADDR = layout.FIXTURE + 0xF8               # 0xA7F8: the limit dword (written by the model)
WAIT_TICK_STUB = 0x8310                          # PRESENT's third stub
STATE_NAMES = {0: "title", 1: "playing", 2: "escaped"}

# every module of the game except MAIN, in slot order: what a MAIN test needs to have passed
GAME_PARTS = tuple(m["id"] for m in sorted(layout.GAME_MODULES, key=lambda m: m["slot"]) if m["id"] not in ("M00", "M01", "M02"))


# ---------------------------------------------------------------------------------------------------
# the model of MAIN
# ---------------------------------------------------------------------------------------------------

class GameModel:
    """MAIN (DESIGN.md section 9) on a Machine. draw: None = draw every frame; otherwise a container of the frame numbers
    whose picture is looked at (RENDER_FRAME, MINIMAP and the HUDs run only in those frames: they change nothing but
    BACKBUF, so every other value is the same, and the model is much faster)."""

    def __init__(self, m, draw=None):
        self.m = m
        self.draw = draw
        self.changes = []           # (frame, STATE before, STATE after) of every frame in which STATE changed
        self.trace = {}             # frame -> dict(state, state_end, crystals, gate_open, show_map, angle, pos)

    def _call(self, name):
        modules.call(self.m, name)

    def _drawing(self, frame):
        return self.draw is None or frame in self.draw

    def start(self):
        """Step 1 to 6 of the set-up: the globals, the speaker, the tables, the level, the camera, STATE = 0."""
        m = self.m
        m.write(G["FRAME"], bytes(G["BOOT_DRIVE"] - G["FRAME"]))        # 0x1004-0x109B: 38 dwords
        m.write(G["KEYS"], bytes(0x100))                                # 0x1100-0x11FF: KEYS and KEYS_HIT
        m.sound.append(("off",))                                        # port 0x61 = (port 0x61) & 0xFC
        for name in ("M05", "M06", "M07", "M11", "M12", "M13", "M14", "M15", "M16", "M17",
                     "M03.PACE_INIT", "M26", "M23"):
            self._call(name)
        m.setg("STATE", 0)

    def frame(self, wait_tick):
        """One pass of the loop. wait_tick(frame) stands for PRESENT.WAIT_TICK; it returns False when the program stops
        there (the fixture halted). Returns False in that case, True when the frame is complete (COPY, FRAME += 1)."""
        m = self.m
        f = m.g("FRAME")
        remembered = m.g("STATE")
        self._call("M04")                                               # INPUT
        draw = self._drawing(f)
        enter = SC["Enter"]
        if remembered == 0:                                             # title
            m.setg("ANGLE", m.g("ANGLE") + 1)
            self._call("M23")
            if draw:
                self._call("M22")
                self._call("M29")
            if m.key_hit(enter):
                self._call("M26")
                self._call("M23")
                m.setg("STATE", 1)
        elif remembered == 1:                                           # playing
            self._call("M24")
            if draw:
                self._call("M22")
                self._call("M27")
                self._call("M28")
        else:                                                           # escaped
            if draw:
                self._call("M22")
                self._call("M30")
            if m.key_hit(enter):
                self._call("M26")
                m.setg("STATE", 0)
        state_end = m.g("STATE")
        if state_end != remembered:
            m.write(G["KEYS_HIT"], bytes(128))
            self.changes.append((f, remembered, state_end))
        self._call("M31.TICK")
        self.trace[f] = {"state": remembered, "state_end": state_end, "crystals": m.g("CRYSTALS"),
                         "total": m.g("CRYSTALS_TOTAL"), "gate_open": m.g("GATE_OPEN"), "show_map": m.g("SHOW_MAP"),
                         "angle": m.g("ANGLE"), "pos": (m.g("POS_X"), m.g("POS_Y")), "sound_left": m.g("SOUND_LEFT")}
        if not wait_tick(f):
            return False
        self._call("M03.COPY")
        m.setg("FRAME", f + 1)
        return True


# ---------------------------------------------------------------------------------------------------
# key scripts: generators that yield the scancodes to send at each sync
# ---------------------------------------------------------------------------------------------------

def _codes(names, fn):
    out = []
    for n in names:
        out.extend(fn(n))
    return out


def wait(n):
    """n syncs without keys."""
    for _ in range(n):
        yield []


def press(*names):
    """One sync: the keys go down."""
    yield _codes(names, make)


def release(*names):
    """One sync: the keys come up."""
    yield _codes(names, _release_codes)


def tap(name):
    """One sync: make and break together (INPUT reads both in the same frame: KEYS_HIT is set, KEYS ends clear)."""
    yield make(name) + _release_codes(name)


def hold(name, until, limit=600):
    """Press the key at this sync, send nothing until until() is true (the condition is looked at once per sync, after the
    frame), then release it. The key is down in the frames after the press up to the frame before the release is read."""
    yield make(name)
    n = 0
    while not until():
        n += 1
        if n > limit:
            raise TestError("hold(%r): the condition did not become true within %d frames" % (name, limit))
        yield []
    yield _release_codes(name)


def hold_for(name, frames):
    """Press, keep the key down for `frames` frames (frames 1 to `frames` after the press sync), release."""
    yield make(name)
    for _ in range(frames - 1):
        yield []
    yield _release_codes(name)


class View:
    """What a pilot can see of the model (read only) and the screenshots it can ask for."""

    def __init__(self, machine, limit, shots):
        self._m = machine
        self.limit = limit
        self.frame = 0
        self._shots = shots
        self.trace = {}

    @property
    def m(self):
        return self._m

    state = property(lambda self: self._m.g("STATE"))
    crystals = property(lambda self: self._m.g("CRYSTALS"))
    gate_open = property(lambda self: self._m.g("GATE_OPEN"))
    show_map = property(lambda self: self._m.g("SHOW_MAP"))
    angle = property(lambda self: self._m.g("ANGLE"))
    pos = property(lambda self: (self._m.g("POS_X"), self._m.g("POS_Y")))

    def shoot(self, name, of=0):
        """A screenshot of the picture that frame (self.frame + of) drew: it is taken at the sync of the next frame, because
        the S line of frame n comes before COPY. of = 0 is the frame whose sync is being decided now."""
        sync = self.frame + 1 + of
        if sync < 1 or sync >= self.limit:
            raise TestError("shoot(%r, of=%d) at frame %d: sync %d is outside 1 to %d (the limit)" % (name, of, self.frame, sync, self.limit - 1))
        if sync in self._shots:
            raise TestError("two screenshots at sync %d (%r and %r)" % (sync, self._shots[sync], name))
        self._shots[sync] = name

    def shoot_at_sync(self, sync, name):
        """A screenshot at an explicit sync (it shows what frame sync - 1 drew)."""
        self.shoot(name, of=sync - self.frame - 1)


# ---------------------------------------------------------------------------------------------------
# the test image
# ---------------------------------------------------------------------------------------------------

def key_name(codes):
    """The scancodes of one sync in words: ['E0', '4B', 'CB'] -> 'Left down, Left up'."""
    names = {v: k for k, v in SC.items()}
    out = []
    i = 0
    arrow = False
    while i < len(codes):
        c = codes[i]
        if c == 0xE0:
            arrow = True
            i += 1
            continue
        up = bool(c & 0x80)
        n = names.get(c & 0x7F, "scancode %02X" % (c & 0x7F))
        out.append("%s %s%s" % (n, "up" if up else "down", " (E0 prefix)" if arrow else ""))
        arrow = False
        i += 1
    return ", ".join(out)


class FrameImage(ImageBase):
    """A MAIN test image (see the module docstring). limit = the number of frames the program runs before the fixture halts it."""
    __test__ = False
    frame_sync = True

    def __init__(self, name, about, parts=GAME_PARTS, substitute=None, limit=60, base=("M00", "M02")):
        super().__init__(name, about, parts, substitute, base)
        self._code = _read_hex(SYNC_FIXTURE)
        self._patch = (WAIT_TICK_STUB, _read_hex(SYNC_PATCH), SYNC_PATCH)
        self._limit = None
        self._keys = {}                  # sync number -> scancodes sent there
        self._shotnames = {}             # sync number -> screenshot name
        self._planned = None
        self._cache = None
        self.limit = limit
        self.check_speaker = True

    # -- the limit and the script ---------------------------------------------------------------------

    @property
    def limit(self):
        return self._limit

    @limit.setter
    def limit(self, n):
        if n < 1:
            raise TestError("the limit is the number of frames, at least 1")
        self._limit = n
        self._fixture = [(SYNC_ADDR, self._code), (LIMIT_ADDR, struct.pack("<I", n))]
        self._cache = None

    def play(self, pilot, draw_nothing=True):
        """Run the pilot on the model (no drawing) and keep the script it made: the keys of every sync and the screenshots it asked for."""
        m = self.new_machine()
        gm = GameModel(m, draw=set())
        keys, shots = {}, {}
        view = View(m, self.limit, shots)
        gen = pilot(view)
        done = [False]

        def wait_tick(frame):
            if frame >= self.limit:
                return False
            view.frame = frame
            view.trace = gm.trace
            codes = []
            if not done[0]:
                try:
                    codes = list(next(gen))
                except StopIteration:
                    done[0] = True
            if codes:
                keys[frame] = codes
            m.keys.extend(codes)
            return True

        gm.start()
        while gm.frame(wait_tick):
            pass
        if not done[0]:
            try:
                next(gen)
                raise TestError("image %s: the key script is not finished after %d frames (raise the limit)" % (self.name, self.limit))
            except StopIteration:
                pass
        self._keys, self._shotnames = keys, shots
        self._cache = None
        return gm

    def keys_at(self, sync, *keys):
        """Keys (names like 'Enter', or scancodes) sent at one sync, without a pilot."""
        self._keys[sync] = _flat_keys(keys)
        self._cache = None

    def shot_at(self, sync, name):
        self._shotnames[sync] = name
        self._cache = None

    def expect_changes(self, changes):
        """The STATE changes planned by hand: [(frame, STATE before, STATE after), ...]; simulate() checks them."""
        self._planned = [tuple(c) for c in changes]
        self._cache = None

    def patch(self, addr, path):
        self._patch = (addr, _read_hex(path), path)

    # -- the image -------------------------------------------------------------------------------------

    def dependencies(self, module_id=None):
        """Every module of the game except MAIN has to have passed (D01 included, also when a test level replaces it)."""
        return [m["id"] for m in layout.GAME_MODULES if m["id"] != "M01"]

    def build_args(self, out_dir, img_path, src_dir=None, module_id=None):
        args = super().build_args(out_dir, img_path, src_dir, module_id)
        addr, _data, path = self._patch
        return args + ["--patch", "0x%X=%s" % (addr, path if os.path.isabs(path) else os.path.join(ROOT, path))]

    def parts_table(self, module_id=None):
        out = [{"label": "the WAIT_TICK patch stub (hand-typed %s)" % os.path.basename(self._patch[2]), "id": None,
                "start": self._patch[0], "slot_end": self._patch[0] + len(self._patch[1]), "used": len(self._patch[1]),
                "path": self._patch[2]}]
        out.append({"label": "the frame-sync fixture (hand-typed %s)" % os.path.basename(SYNC_FIXTURE), "id": None,
                    "start": SYNC_ADDR, "slot_end": SYNC_ADDR + len(self._code), "used": len(self._code), "path": SYNC_FIXTURE})
        return out + [p for p in super().parts_table(module_id) if p["label"] != "fixture data"]

    def plan(self):
        syncs = {}
        shots = 0
        for n in sorted(set(self._keys) | set(self._shotnames)):
            steps = []
            if n in self._shotnames:
                steps.append({"screenshot": self._shotnames[n]})
                shots += 1
            if self._keys.get(n):
                steps.append({"keys": ["%02X" % k for k in self._keys[n]]})
            if steps:
                syncs[str(n)] = steps
        return {"timeout_ms": self.timeout_ms(shots), "idle_ms": IDLE_MS, "syncs": syncs,
                "stop": {"text": "HALT\n", "occurrence": 1, "extra_ms": 100}, "expect_crash": False}

    def timeout_ms(self, shots=None):
        """MAIN's images do not use the 30 s default: 60 s to start (BOOT, then MAIN builds its tables and textures before
        frame 0), 300 ms for every frame (a frame draws 320 columns in the emulated CPU and answers one sync) and 150 ms
        for every screenshot."""
        if shots is None:
            shots = len(self._shotnames)
        return START_MS + FRAME_MS * self.limit + 150 * shots

    # -- simulation ------------------------------------------------------------------------------------

    def _draw_frames(self):
        return {n - 1 for n in self._shotnames if n >= 1}

    def simulate(self, image_bytes=None):
        if self._cache is not None:
            return self._cache
        for n in set(self._keys) | set(self._shotnames):
            if not 0 <= n < self.limit:
                raise TestError("image %s: sync %d is outside the %d frames the program runs" % (self.name, n, self.limit))
        m = self.new_machine()
        gm = GameModel(m, draw=self._draw_frames())
        exp = Expected(self.name)
        exp.parts = self.parts_table()
        exp.expect_crash = False
        pal = None
        sound_from = [0]
        intervals = []

        def wait_tick(frame):
            if frame >= self.limit:
                exp.segments.append(Seg("text", "\nHALT\n", None, hint="the frame-sync fixture halts the program (SYS.HALT) at FRAME = %d" % self.limit))
                m.serial.append("\nHALT\n")
                m.halted = True
                return False
            tr = gm.trace[frame]
            text = "S %08X\n" % frame
            m.serial.append(text)
            exp.segments.append(Seg("text", text, None, hint=_hint(frame, tr)))
            exp.sync_numbers.append(frame)
            intervals.append(normalize_model_sound(m.sound[sound_from[0]:]))
            sound_from[0] = len(m.sound)
            if frame in self._shotnames:
                exp.shots.append(Shot(frame, self._shotnames[frame], m.read(T["VGA"], T["VGA_SIZE"]),
                                      canvas_palette(m.dac), False))
            m.keys.extend(self._keys.get(frame, ()))
            return True

        try:
            gm.start()
            while gm.frame(wait_tick):
                pass
        except ModelError as e:
            raise TestError("the model refused a step of MAIN: %s" % e) from None
        intervals.append(normalize_model_sound(m.sound[sound_from[0]:]))
        exp.speaker = intervals if self.check_speaker else None
        exp.changes = list(gm.changes)
        exp.trace = gm.trace
        if self._planned is not None and gm.changes != self._planned:
            raise TestError("image %s: the STATE changes planned in the test are %s but the model gives %s: the key script or the "
                            "plan is wrong" % (self.name, _fmt_changes(self._planned), _fmt_changes(gm.changes)))
        self._cache = exp
        return exp

    # -- description -----------------------------------------------------------------------------------

    def describe(self, indent="  "):
        lines = ["image '%s': %s" % (self.name, self.about)]
        ids = self.module_ids("M01")
        lines.append("%scontains: %s%s" % (indent, ", ".join(ids), ("; test data in the slot of " + ", ".join(sorted(self.substitute))
                                                                    if self.substitute else "")))
        addr, data, path = self._patch
        lines.append("%sframe sync: PRESENT's WAIT_TICK stub (%d bytes at 0x%X, patched from %s) jumps to %s at 0x%X: when FRAME is "
                     "below the limit %d it sends 'S ' and FRAME in hex and a newline and waits for the runner's G; at the limit "
                     "it halts through SYS.HALT" % (indent, len(data), addr, os.path.basename(path), os.path.basename(SYNC_FIXTURE),
                                                    SYNC_ADDR, self.limit))
        lines.append("%sMAIN's other calls are real (PACE_INIT and COPY run PRESENT's own code)" % indent)
        exp = self.simulate()
        lines.append("%sexpected serial text: BDFVP, then 'S 00000000' ... 'S %08X' (one line per frame, %d in all), then the HALT text" % (
            indent, self.limit - 1, self.limit))
        if self._keys:
            lines.append("%skeys the runner sends (at the S line of the frame; INPUT reads them in the next frame):" % indent)
            for n in sorted(self._keys):
                if self._keys[n]:
                    lines.append("%s  at sync %d: %s" % (indent, n, key_name(self._keys[n])))
        else:
            lines.append("%sno keys are sent" % indent)
        if exp.changes:
            lines.append("%sSTATE changes the model expects (frame: before -> after): %s" % (indent, _fmt_changes(exp.changes)))
        for sh in exp.shots:
            tr = exp.trace.get(sh.sync - 1, {})
            what = "what frame %d drew" % (sh.sync - 1)
            if tr:
                what += " (%s; CRYSTALS %d of %d%s)" % (STATE_NAMES.get(tr["state"], "?"), tr["crystals"], tr["total"],
                                                         ", gate open" if tr["gate_open"] else "")
            lines.append("%sscreenshot '%s' at sync %d: %s, 320x200 pixels, %d distinct colour(s), every pixel compared in real colours" % (
                indent, sh.name, sh.sync, what, len(set(sh.indices))))
        events = sum(len(x) for x in exp.speaker or [])
        lines.append("%sspeaker: %d event(s) expected, per frame: %s" % (indent, events, _fmt_sound(exp)))
        lines.append("%stime limits: %d ms in all (%d ms to start + %d ms a frame + 150 ms a screenshot), %d ms without serial output" % (
            indent, self.timeout_ms(), START_MS, FRAME_MS, IDLE_MS))
        return "\n".join(lines)


START_MS = 60000
FRAME_MS = 300
IDLE_MS = 30000


def _read_hex(path):
    return read_hex_file(path if os.path.isabs(path) else os.path.join(ROOT, path))


def _fmt_changes(changes):
    return "; ".join("frame %d: %s -> %s" % (f, STATE_NAMES.get(a, a), STATE_NAMES.get(b, b)) for f, a, b in changes) or "none"


def _fmt_sound(exp):
    out = []
    for k, evs in enumerate(exp.speaker or []):
        if evs:
            out.append("frame %d: %s" % (exp.sync_numbers[k] if k < len(exp.sync_numbers) else exp.sync_numbers[-1] + 1,
                                         ", ".join("on %d" % e[1] if e[0] == "on" else "off" for e in evs)))
    return "; ".join(out) or "none"


def _hint(frame, tr):
    return ("the S line of frame %d (STATE %d, %s%s)%s" % (
        frame, tr["state"], STATE_NAMES.get(tr["state"], "?"),
        "" if tr["state"] == tr["state_end"] else ", changes to %d in this frame" % tr["state_end"],
        "; if it never comes MAIN hangs or crashes before its first WAIT_TICK (set-up, or the first frame)" if frame == 0 else
        "; if the number repeats FRAME += 1 is missing, if it skips MAIN ran a frame without WAIT_TICK"))
