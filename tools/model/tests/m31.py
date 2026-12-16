"""SOUND (M31): BEEP(EAX = PIT divisor, EBX = frames) and TICK.

BEEP: port 0x43 = 0xB6, divisor low byte then high byte to port 0x42, port 0x61 |= 3, SOUND_LEFT = EBX.
TICK: if SOUND_LEFT > 0, SOUND_LEFT -= 1 and, if that made it 0, port 0x61 &= 0xFC.
The speaker events are compared per interval between two SYNCs (an 'on' with the PIT reload, or an 'off'), so each
case puts a SYNC after the step whose sound it checks. Every write to port 0x61 produces an event in v86 even when
the bits do not change, so a TICK that only counts down (or that finds SOUND_LEFT = 0) must not write port 0x61:
those intervals expect no event at all. SOUND_LEFT is dumped after every step, together with the globals around it
(FRAME .. RECT_H are filled with 0x5A first and must not change).
SOUND_LEFT is a small non-negative frame count (the game uses 0-30; BEEP's EBX is a count of frames): "SOUND_LEFT > 0" is
tested as "not zero" by the model, and values of 2^31 or more are out of spec (a signed or an unsigned compare would
differ there), so they are not tested and the module card must say so.
Image 'beeps': the game's sounds (1356 for 6 frames, 2712 for 30, 1140 for 20), a beep cut short by another, a
beep of one frame, TICK with nothing playing, divisors with a zero low byte, a zero high byte and all bits set,
a large frame count and a TICK that reaches zero without a beep (still a port write).
"""
import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
LO, HI = G["FRAME"], G["BOOT_DRIVE"]


def _state(t, why):
    t.dump(LO, HI - LO, label="FRAME .. RECT_H (SOUND_LEFT among them) after " + why)


def _prep(t):
    t.case("globals filled with 0x5A, SOUND_LEFT set to junk")
    t.fill(LO, 0x5A, HI - LO)
    t.set_global("SOUND_LEFT", 0x7777)


def beeps_image():
    t = TestImage("beeps", "SOUND: BEEP starts the speaker with the right divisor and frame count, TICK counts "
                  "down and stops it exactly when SOUND_LEFT reaches 0", parts=("M31",))
    _prep(t)
    t.sync(note="start")
    t.case("a mining beep: BEEP(1356, 3), three TICKs")
    t.call("M31.BEEP", 1356, 3, note="BEEP(1356, 3)")
    _state(t, "BEEP(1356, 3): SOUND_LEFT = 3")
    t.sync(note="interval: the speaker goes on at reload 1356")
    t.call("M31.TICK", note="TICK 1 (3 -> 2)")
    _state(t, "TICK 1: SOUND_LEFT = 2")
    t.sync(note="interval: no event (TICK must not write port 0x61 before the end)")
    t.call("M31.TICK", note="TICK 2 (2 -> 1)")
    _state(t, "TICK 2: SOUND_LEFT = 1")
    t.sync(note="interval: no event")
    t.call("M31.TICK", note="TICK 3 (1 -> 0)")
    _state(t, "TICK 3: SOUND_LEFT = 0")
    t.sync(note="interval: the speaker goes off")
    t.case("TICK with SOUND_LEFT = 0 does nothing")
    t.call("M31.TICK", note="TICK with nothing playing")
    t.call("M31.TICK", note="TICK with nothing playing, again")
    _state(t, "two TICKs at 0: SOUND_LEFT stays 0 (no wrap to 0xFFFFFFFF)")
    t.sync(note="interval: no event (no port 0x61 write when SOUND_LEFT is 0)")

    t.case("a beep of one frame: BEEP(2712, 1), one TICK")
    t.call("M31.BEEP", 2712, 1, note="BEEP(2712, 1)")
    _state(t, "BEEP(2712, 1): SOUND_LEFT = 1")
    t.sync(note="interval: on at reload 2712")
    t.call("M31.TICK", note="TICK (1 -> 0)")
    _state(t, "TICK: SOUND_LEFT = 0")
    t.sync(note="interval: off")

    t.case("a new BEEP while one plays replaces it: BEEP(1356, 6) then BEEP(2712, 30) in one interval")
    t.call("M31.BEEP", 1356, 6, note="BEEP(1356, 6)")
    t.call("M31.BEEP", 2712, 30, note="BEEP(2712, 30)")
    _state(t, "two BEEPs: SOUND_LEFT = 30 (the second replaced the first)")
    t.sync(note="interval: on at 1356, then on at 2712")
    t.case("29 TICKs: the gate beep is still playing")
    for k in range(29):
        t.call("M31.TICK", note="TICK %d" % (k + 1))
        if k in (0, 9, 28):
            _state(t, "TICK %d: SOUND_LEFT = %d" % (k + 1, 30 - (k + 1)))
    t.sync(note="interval: no event during 29 TICKs")
    t.call("M31.TICK", note="TICK 30 (1 -> 0)")
    _state(t, "TICK 30: SOUND_LEFT = 0")
    t.sync(note="interval: off")

    t.case("the exit beep BEEP(1140, 20): 19 TICKs and the last one")
    t.call("M31.BEEP", 1140, 20, note="BEEP(1140, 20)")
    t.sync(note="interval: on at reload 1140")
    for k in range(19):
        t.call("M31.TICK", note="TICK %d" % (k + 1))
    _state(t, "19 TICKs: SOUND_LEFT = 1")
    t.sync(note="interval: no event")
    t.call("M31.TICK", note="TICK 20")
    _state(t, "TICK 20: SOUND_LEFT = 0")
    t.sync(note="interval: off")

    t.case("divisor bytes: low byte 0, high byte 0, both bytes distinct, high bit set, all ones")
    for d in (0x0100, 0x00FF, 0x1234, 0x8001, 0xFFFF):
        t.call("M31.BEEP", d, 2, note="BEEP(0x%04X, 2)" % d)
    _state(t, "five BEEPs: SOUND_LEFT = 2")
    t.sync(note="interval: five 'on' events with reloads 256, 255, 4660, 32769, 65535")
    t.call("M31.TICK", note="TICK (2 -> 1)")
    t.call("M31.TICK", note="TICK (1 -> 0)")
    _state(t, "two TICKs: SOUND_LEFT = 0")
    t.sync(note="interval: off")

    t.case("a frame count that needs more than 16 bits: BEEP(1000, 0x12345)")
    t.call("M31.BEEP", 1000, 0x12345, note="BEEP(1000, 0x12345)")
    t.call("M31.TICK", note="TICK")
    _state(t, "BEEP(1000, 0x12345) then one TICK: SOUND_LEFT = 0x12344")
    t.sync(note="interval: on at reload 1000, no off")
    t.case("switch it off: the test sets SOUND_LEFT = 1, so the next TICK reaches 0 and writes port 0x61")
    t.set_global("SOUND_LEFT", 1)
    t.call("M31.TICK", note="TICK (1 -> 0)")
    _state(t, "TICK: SOUND_LEFT = 0")
    t.sync(note="interval: off")
    return t


def images():
    return [beeps_image()]
