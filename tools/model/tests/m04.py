"""INPUT (M04): the keyboard poll. Scancodes are sent by the runner at a SYNC (keys step, then a short wait so that
every byte has reached the keyboard controller), then INPUT is called and KEYS and KEYS_HIT (256 bytes at 0x1100,
with 16 guard bytes on each side) are dumped. The model's keyboard queue sees the same bytes.

Image 'keys': make, make (auto-repeat), break of one key (KEYS_HIT only after the first make); the E0 prefix is
ignored; several keys in one call; break then make; make, break, make; a break for a key that was never held;
KEYS_HIT cleared with SETB where the case needs it, and set beforehand where the case needs it.
Image 'queue': 72 bytes pending in one call: INPUT reads at most 64 of them, a second call reads the rest; then 72
bytes with E0 prefixes, which pins that an E0 byte uses up one of the 64 iterations (the card says: every read of port 0x60
counts, E0 included).
Image 'top': the highest scancode 0x7F and its break 0xFF, 0x7E and 0xFE (bit 7 masked off).
The mouse-byte case (status bit 5) cannot be produced with the mouse disabled: untested in v1 (DESIGN.md section 10).
"""
import layout
from model.testrun import TestImage, make, release, tap

G = layout.GLOBAL_ADDR
SC = layout.SCANCODES
KEYS = G["KEYS"]
HIT = G["KEYS_HIT"]
GUARD = 16
SENT = 0xA5
WAIT = 40            # ms the runner waits after sending keys, before it answers the SYNC


def _prep(t):
    t.fill(KEYS - GUARD, SENT, GUARD, note="guard before KEYS")
    t.fill(KEYS, 0, 256, note="KEYS and KEYS_HIT all clear")
    t.fill(HIT + 128, SENT, GUARD, note="guard after KEYS_HIT")


def _step(t, title, keys, note=""):
    """Send keys at a SYNC, call INPUT, dump KEYS, KEYS_HIT and the guards."""
    t.case(title)
    t.sync(keys=keys, wait_ms=WAIT, note=note or "send the scancodes")
    t.call("M04", note="INPUT")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="KEYS, KEYS_HIT and 16 guard bytes each side after: " + title)


def keys_image():
    t = TestImage("keys", "INPUT: make, auto-repeat, break, E0 arrows, several keys per call, ordering inside one "
                  "call, KEYS_HIT rules", parts=("M04",))
    _prep(t)
    _step(t, "nothing pending: INPUT changes nothing", [])
    _step(t, "make W (0x11): KEYS[W] = 1 and KEYS_HIT[W] = 1", [0x11])
    t.case("the game clears KEYS_HIT[W] when it reacts")
    t.setb(HIT + SC["W"], 0)
    _step(t, "auto-repeat: make W again while held: KEYS_HIT[W] stays 0", [0x11])
    _step(t, "two more repeats in one call: still no new hit", [0x11, 0x11])
    _step(t, "break W (0x91): KEYS[W] = 0, KEYS_HIT[W] unchanged (0)", [0x91])
    _step(t, "make W again after a break: a new hit", [0x11])
    t.case("a break does not clear KEYS_HIT")
    _step(t, "break W while KEYS_HIT[W] = 1: KEYS_HIT[W] stays 1", [0x91])
    t.setb(HIT + SC["W"], 0)

    _step(t, "make, make, break of A in one call (A = 0x1E): KEYS_HIT[A] = 1 from the first make, KEYS[A] = 0",
          [0x1E, 0x1E, 0x9E])
    t.setb(HIT + SC["A"], 0)
    _step(t, "make, break, make of A in one call: KEYS[A] = 1, KEYS_HIT[A] = 1 (a second hit after the release)",
          [0x1E, 0x9E, 0x1E])
    t.setb(HIT + SC["A"], 0)
    _step(t, "break then make of A in one call, A already held: KEYS[A] = 1 and a new hit",
          [0x9E, 0x1E])
    t.setb(HIT + SC["A"], 0)
    _step(t, "break of A, then of S (never held): KEYS[A] = 0, S stays 0 and KEYS_HIT[S] stays 0", [0x9E, 0x9F])

    t.case("KEYS_HIT already 1 when the make arrives (the game did not react yet): it stays 1")
    t.setb(HIT + SC["D"], 1)
    _step(t, "make D with KEYS_HIT[D] = 1 already set", [0x20])
    t.setb(HIT + SC["D"], 0)
    _step(t, "break D", [0xA0])

    _step(t, "make Up (E0 48): the E0 prefix is ignored, KEYS[0x48] and KEYS_HIT[0x48] are set, nothing at 0x60",
          make("Up"))
    t.setb(HIT + SC["Up"], 0)
    _step(t, "auto-repeat of Up (E0 48 E0 48) after the game cleared KEYS_HIT[Up]: no new hit",
          make("Up") + make("Up"))
    _step(t, "break Up (E0 C8): KEYS[0x48] = 0", release("Up"))
    _step(t, "Left and Right made in one call, then Down; E0 does not change KEYS[0x60]",
          make("Left") + make("Right") + make("Down"))
    _step(t, "Left released, Down released, Right still held", release("Left") + release("Down"))
    _step(t, "Right released", release("Right"))

    t.case("clear every hit")
    t.fill(HIT, 0, 128)
    _step(t, "several keys in one call: W A S D Space Enter M Esc and Up, Down, Left, Right (12 makes, 4 E0)",
          [SC["W"], SC["A"], SC["S"], SC["D"], SC["Space"], SC["Enter"], SC["M"], SC["Esc"]] +
          make("Up") + make("Down") + make("Left") + make("Right"))
    _step(t, "release W, S, Enter, Up and Left; the other seven stay held",
          release("W") + release("S") + release("Enter") + release("Up") + release("Left"))
    t.case("clear the hits, then press W again (released: new hit) and A again (still held: no hit)")
    t.fill(HIT, 0, 128)
    _step(t, "make W (was released) and A (still held)", [SC["W"], SC["A"]])
    _step(t, "release everything that is held", release("W") + release("A") + [SC["D"] | 0x80, SC["Space"] | 0x80,
                                                                              SC["M"] | 0x80, SC["Esc"] | 0x80] +
          release("Down") + release("Right"))

    t.case("tap: make and break of one key in a call")
    t.fill(HIT, 0, 128)
    _step(t, "tap Space (0x39 0xB9): released again, but the hit stays", tap("Space"))
    _step(t, "tap Enter and tap M in one call", tap("Enter") + tap("M"))
    _step(t, "lowest scancodes: make 0x01 (Esc) and 0x02, break 0x01", [0x01, 0x02, 0x81])
    return t


def queue_image():
    t = TestImage("queue", "INPUT reads at most 64 bytes per call: 72 pending make codes need two calls",
                  parts=("M04",))
    _prep(t)
    t.case("72 make codes 0x01-0x48 sent in three syncs of 24 bytes (nothing reads them yet)")
    codes = list(range(0x01, 0x49))
    t.sync(keys=codes[0:24], wait_ms=WAIT, note="bytes 1-24")
    t.sync(keys=codes[24:48], wait_ms=WAIT, note="bytes 25-48")
    t.sync(keys=codes[48:72], wait_ms=WAIT, note="bytes 49-72")
    t.case("first INPUT call: exactly the first 64 bytes are processed (codes 0x01-0x40)")
    t.call("M04", note="INPUT (first call)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after the first call: codes 0x01-0x40 held, 0x41-0x48 still pending")
    t.case("second INPUT call: the remaining 8 bytes (codes 0x41-0x48)")
    t.call("M04", note="INPUT (second call)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after the second call: codes 0x01-0x48 held")
    t.case("a third call with nothing pending changes nothing")
    t.call("M04", note="INPUT (third call)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after the third call: unchanged")
    t.case("32 breaks (0x81-0xA0) and 32 makes of new codes (0x50-0x6F) in two syncs: 64 bytes, one call")
    t.fill(HIT, 0, 128)
    t.sync(keys=[c | 0x80 for c in range(0x01, 0x21)], wait_ms=WAIT, note="32 breaks")
    t.sync(keys=list(range(0x50, 0x70)), wait_ms=WAIT, note="32 makes")
    t.call("M04", note="INPUT (64 bytes in one call)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after 64 bytes in one call: both groups processed")
    t.case("E0 prefixes use up iterations of the 64-loop (every read of port 0x60 is one iteration): 72 pending bytes = "
           "make 0x01, 35 pairs (E0, 0x10 + k), make 0x02")
    t.fill(KEYS, 0, 256)
    seq = [0x01]
    for k in range(35):
        seq += [0xE0, 0x10 + k]
    seq += [0x02]
    for i in range(3):
        t.sync(keys=seq[24 * i:24 * i + 24], wait_ms=WAIT, note="bytes %d-%d of the E0 sequence" % (24 * i + 1, 24 * i + 24))
    t.call("M04", note="INPUT (first call: 64 bytes, the 64th is an E0)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after 64 bytes with E0 prefixes: codes 0x01, 0x10-0x2E held, 0x2F-0x32 and "
                                                    "0x02 still pending (an E0 that did not use an iteration would let "
                                                    "more through)")
    t.call("M04", note="INPUT (second call: the last 8 bytes)")
    t.dump(KEYS - GUARD, GUARD + 256 + GUARD, label="after the second call: every code held")
    return t


def top_image():
    t = TestImage("top", "INPUT with the highest scancodes: 0x7F and its break 0xFF, 0x7E and 0xFE",
                  parts=("M04",))
    _prep(t)
    _step(t, "make 0x7F and 0x7E (the last two table entries): KEYS[0x7F] and KEYS[0x7E] set, no hit outside",
          [0x7F, 0x7E])
    _step(t, "break 0xFF (clears KEYS[0x7F]) and 0xFE (clears KEYS[0x7E])", [0xFF, 0xFE])
    t.case("the game clears the hits of 0x7E and 0x7F")
    t.setb(HIT + 0x7F, 0)
    t.setb(HIT + 0x7E, 0)
    _step(t, "make 0x7F again (a new hit), then break 0xFF in the same call (KEYS[0x7F] = 0)", [0x7F, 0xFF])
    return t


def images():
    return [keys_image(), queue_image(), top_image()]
