"""PRESENT (M03): COPY (BACKBUF to the screen) and the PIT pacing pair PACE_INIT / WAIT_TICK.

Image 'copy': a pseudo-random pattern is built in BACKBUF from fixture bytes; PRESENT.COPY (not BLIT) puts it on the
screen; the screenshot must show every pixel, including the first and the last dword; a second COPY after a change
of the first dword, the last dword and a band in the middle shows that COPY really copies (not ORs) and that it
copies exactly 16,000 dwords (the 64 bytes of video memory after the picture, 0xAFA00-0xAFA3F, hold 0x5A before
and must hold 0x5A after: a 16,001st dword would copy BACKBUF's guard there; v86 reads video memory back there).
Image 'pace': PACE_INIT, then 60 calls of WAIT_TICK between two SYNCs must take 1,000 ms (plus or minus 50), then
30 calls after another PACE_INIT 500 ms; the other globals around PACE_LAST must not change (PACE_LAST itself is
real time and is not compared).
Image 'late': 20 cycles of (a SYNC with a 30 ms pause, WAIT_TICK) take as long as 20 SYNCs with the same pause and no
WAIT_TICK (plus or minus 80 ms in all): when more than 1/60 s has already passed, WAIT_TICK returns at once. A pause of
30 ms plus the runner's delay stays below the PIT's wrap (54.9 ms), where DESIGN.md section 13 allows an extra tick.
"""
import random

import layout
from model.testrun import TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
BACKBUF = T["BACKBUF"]
BACKBUF_SIZE = T["BACKBUF_SIZE"]
FIX = layout.FIXTURE
FIX_SIZE = layout.FIXTURE_SIZE
SENT = 0xA5
VGA_END = T["VGA"] + T["VGA_SIZE"]          # 0xAFA00: the first byte of video memory below the picture


def _pattern():
    rng = random.Random(0x5C0FFEE)
    return bytes(rng.randrange(256) for _ in range(FIX_SIZE))


def copy_image():
    t = TestImage("copy", "PRESENT.COPY copies all 64,000 bytes of BACKBUF to the screen (screenshots with exact "
                  "palette indices), twice, the second time after BACKBUF changed in its first dword, its last "
                  "dword and a band", parts=("M03",))
    t.put(_pattern(), FIX)
    t.case("make a 64,000 byte pattern in BACKBUF from fixture bytes (28 copies of up to 2,304 bytes)")
    t.fill(BACKBUF - 64, SENT, 64, note="guard before BACKBUF")
    t.fill(BACKBUF + BACKBUF_SIZE, SENT, 64, note="guard after BACKBUF")
    t.fill(VGA_END, 0x5A, 64, note="guard after the 64,000 screen bytes (video memory beyond the picture)")
    off = 0
    while off < BACKBUF_SIZE:
        n = min(FIX_SIZE, BACKBUF_SIZE - off)
        t.copy(BACKBUF + off, FIX, n)
        off += n
    t.set(BACKBUF, 0x04030201)                       # first dword
    t.set(BACKBUF + 4 * 7999, 0xA1B2C3D4)            # a dword in the middle (row 100, x 0..3 is offset 32000)
    t.set(BACKBUF + BACKBUF_SIZE - 4, 0x0D0C0B0A)    # the last dword
    t.idpal()
    t.case("COPY the pattern to the screen; the screen shows BACKBUF exactly")
    t.call("M03.COPY", note="BACKBUF to the screen")
    t.sync(screenshot="copy1", note="all 64,000 pixels are BACKBUF's pixels")
    t.dump(BACKBUF, 32, label="BACKBUF unchanged by COPY (first 32 bytes)")
    t.dump(BACKBUF + BACKBUF_SIZE - 32, 32, label="BACKBUF unchanged by COPY (last 32 bytes)")
    t.dump(BACKBUF - 64, 64, label="the guard before BACKBUF is untouched")
    t.dump(BACKBUF + BACKBUF_SIZE, 64, label="the guard after BACKBUF is untouched")
    t.dump(VGA_END, 64, label="video memory after the 64,000 screen bytes is untouched: COPY moves exactly 16,000 dwords, "
                              "not one more (a 16,001st dword would copy the guard after BACKBUF here)")
    t.case("change the first dword, the last dword and a band of 5 rows, COPY again")
    t.set(BACKBUF, 0xFFEEDDCC)
    t.set(BACKBUF + BACKBUF_SIZE - 4, 0x01020304)
    t.fill(BACKBUF + 320 * 60, 0x00, 320 * 5)
    t.fill(BACKBUF + 320 * 199, 0x7E, 320, note="the whole bottom row")
    t.call("M03.COPY", note="second COPY")
    t.sync(screenshot="copy2", note="the screen follows every change, including the first and last dword")
    return t


def pace_image():
    t = TestImage("pace", "PACE_INIT then 60 calls of WAIT_TICK take 1,000 ms, 30 calls 500 ms; the neighbouring "
                  "globals do not change", parts=("M03",))
    pace = G["PACE_LAST"]
    t.case("set the globals around PACE_LAST to a pattern")
    t.fill(G["FRAME"], 0x5A, pace - G["FRAME"])
    t.fill(pace + 4, 0x3C, G["BOOT_DRIVE"] - (pace + 4))
    t.set(pace, 0x12345678, note="PACE_LAST, overwritten by PACE_INIT with a PIT count")
    t.case("60 frames of WAIT_TICK (1,000 ms)")
    s1 = t.sync(note="start of the 60-frame timing")
    t.call("M03.PACE_INIT")
    for _ in range(60):
        t.call("M03.WAIT_TICK")
    s2 = t.sync(note="end of the 60-frame timing")
    t.expect_gap(s1, s2, 1000, 50)
    t.case("30 more frames after a fresh PACE_INIT (500 ms): each call waits one 1/60 s")
    t.call("M03.PACE_INIT")
    for _ in range(30):
        t.call("M03.WAIT_TICK")
    s3 = t.sync(note="end of the 30-frame timing")
    t.expect_gap(s2, s3, 500, 50)
    t.case("after both timings (dumps come last so that they do not add to the timed intervals)")
    t.dump(G["FRAME"], pace - G["FRAME"], label="globals before PACE_LAST are unchanged")
    t.dump(pace + 4, G["BOOT_DRIVE"] - (pace + 4), label="globals after PACE_LAST are unchanged")
    t.dump(pace, 4, label="PACE_LAST (real time: not compared)")
    return t


def late_image():
    t = TestImage("late", "WAIT_TICK returns at once when more than 1/60 s has already passed (a 30 ms pause at a SYNC "
                  "between two ticks adds no extra delay), checked against a reference run of the same syncs",
                  parts=("M03",))
    t.case("reference: 20 cycles of SYNC with a 30 ms pause and no WAIT_TICK")
    first = t.sync(wait_ms=30, note="reference cycle 0")
    for i in range(20):
        last = t.sync(wait_ms=30, note="reference cycle %d" % (i + 1))
    ref = (first, last)
    t.case("PACE_INIT, then 20 cycles of: SYNC with a 30 ms pause, WAIT_TICK (30 ms plus the runner's delay is more than "
           "1/60 s and less than the PIT's 54.9 ms wrap, so WAIT_TICK finds the time already up)")
    t.call("M03.PACE_INIT")
    first = t.sync(wait_ms=30, note="cycle 0")
    for i in range(20):
        t.call("M03.WAIT_TICK")
        last = t.sync(wait_ms=30, note="cycle %d" % (i + 1))
    t.expect_gap_diff(ref[0], ref[1], first, last, 80)
    return t


def images():
    return [copy_image(), pace_image(), late_image()]
