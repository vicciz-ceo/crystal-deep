"""MOVE (M24): turning, walking, collision with sliding, TOUCH calls, the M key (DESIGN.md section 9).

MOVE reads KEYS and KEYS_HIT, which the test sets with SETB (INPUT is not in the image). It calls CAMERA (M23), which
reads SIN (made by MATH, dumped first as a preflight), and MINE.TOUCH (M25), which calls SOUND.BEEP (M31), so the speaker
events of every scenario are checked: each MOVE call is followed by a SYNC.

A scenario starts with FILL (KEYS and KEYS_HIT cleared), SETB for the held keys, one COPY of a 36-byte record that sets
STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT, POS_X, POS_Y and ANGLE, and a COPY of the fixture map to MAP
(so mined crystals come back). After each call STATE .. PLANE_Y is dumped (ANGLE, DIR and PLANE after CAMERA, POS,
CRYSTALS, GATE_OPEN, STATE, SHOW_MAP, SOUND_LEFT), plus the map rows around a crystal or a gate where one is touched.
R = 0x4000 and the speed 0x0F00 are those of DESIGN.md. Boundary scenarios put POS exactly where the leading edge enters
a cell (and one unit short of it), with the dx or dy that the model computes from DIR and 0x0F00.

Images:
  turn      Left, A, Right, D alone and in every combination (Left+Right cancel, Left+A counts once, Left+D cancel);
            keys that do nothing; ANGLE wrap (0 - 8, 1020 + 8, negative, above 1023); no keys; the M key
  walk_a    Up, W, Down, S alone and combined (Up+W once, Up+Down cancel); Up in 19 directions (both signs of dx and dy)
  walk_b    Down in 8 directions (exact rounding of the negative products); dx = 0 and dy = 0; turning and walking
            together; runs of frames
  collide   walls: the leading edge exactly at a cell boundary and one short, the four test cells of every move
            direction, sliding along a wall in both axes, a corner, the y step using the POS_X the x step left
  runs      40 and 30 frames: sliding along a wall and past its end, walking into the corner of an L
  touch     crystals and gates: the order of the two test cells (an open gate in one and a crystal in the other, both
            ways round, both axes, both directions: SOUND_LEFT and the speaker events show the order),
            a crystal that is mined and then does not block again (sticky blocked), two crystals in one
            frame, the open gate touched twice, the sealed gate, the gate opening on the last crystal, dx = 0 and dy = 0
            (no test is made), STATE = 2 does not stop the other steps
"""
import struct

import layout
from model import modules
from model.testrun import TestError, TestImage

G = layout.GLOBAL_ADDR
T = layout.TABLES
MAP = T["MAP"]
SC = layout.SCANCODES
KEYS, HIT = G["KEYS"], G["KEYS_HIT"]
STATE_BLOCK = G["STATE"]
R = 0x4000
SP = 0x0F00
SINT = modules.sin_table()


def fx(i, frac=0):
    return (i << 16) | frac


def dirxy(angle):
    a = angle & 1023
    return SINT[(a + 256) & 1023], SINT[a]


def step(angle, sign=1):
    """(dx, dy) of one frame at this angle when walking forward (sign 1) or backward (-1)."""
    dx, dy = dirxy(angle)
    return (dx * SP * sign) >> 16, (dy * SP * sign) >> 16


def grid():
    return [[0] * 24 for _ in range(24)]


def ring(g):
    for i in range(24):
        g[0][i] = g[23][i] = g[i][0] = g[i][23] = 1


def to_bytes(g):
    return bytes(v for row in g for v in row)


class Scn:
    def __init__(self, title, pos_x, pos_y, angle, keys=(), hit=(), crystals=0, total=7, gate=0, state=1, show=1,
                 sound=0, frames=1, watch=None, dump_hit=False, per_frame=None):
        self.title = title
        self.pos_x, self.pos_y, self.angle = pos_x & 0xFFFFFFFF, pos_y & 0xFFFFFFFF, angle & 0xFFFFFFFF
        self.keys, self.hit = tuple(keys), tuple(hit)
        self.crystals, self.total, self.gate, self.state, self.show, self.sound = crystals, total, gate, state, show, sound
        self.frames, self.watch, self.dump_hit = frames, watch, dump_hit
        self.per_frame = per_frame            # optional: fn(t, frame_index) run before each frame after the first

    def record(self):
        return struct.pack("<9I", self.state, self.crystals, self.total, self.gate, self.show, self.sound,
                           self.pos_x, self.pos_y, self.angle)


def build(name, about, mapbytes, scns):
    t = TestImage(name, about, parts=("M06", "M23", "M25", "M31"))
    t.case("MATH makes SIN, which CAMERA reads: it must be right first (preflight)")
    t.call("M06", note="MATH")
    t.dump(T["SIN"], T["SIN_SIZE"], label="preflight:M06")
    map_at = t.put(mapbytes)
    rec_at = t.put(b"".join(s.record() for s in scns))
    for i, s in enumerate(scns):
        t.case(s.title)
        t.fill(KEYS, 0, 256)
        for k in s.keys:
            t.setb(KEYS + SC[k], 1)
        for k in s.hit:
            t.setb(HIT + SC[k], 1)
        t.copy(STATE_BLOCK, rec_at + 36 * i, 36)
        t.copy(MAP, map_at, 576)
        for f in range(s.frames):
            if f and s.per_frame:
                s.per_frame(t, f)
            note = s.title + ("" if s.frames == 1 else " (frame %d)" % (f + 1))
            t.call("M24", note=note)
            t.dump_globals("FRAME", "PLANE_Y", label="MOVE: " + note)
            if s.watch is not None:
                lo = max(0, s.watch - 24)
                t.dump(MAP + lo, 72, label="map rows around cell %d after: %s" % (s.watch, note))
            if s.dump_hit:
                t.dump(HIT, 128, label="KEYS_HIT after: " + note)
            t.sync(note="speaker events of: " + note)
    t.case("MOVE must not change the keys, the other globals or (here) the rest of the map")
    t.dump(KEYS, 256, label="KEYS and KEYS_HIT (only the M entry of KEYS_HIT may have been cleared)")
    t.dump_globals("COL", "BOOT_DRIVE", label="globals after PLANE_Y")
    return t


# ---------------------------------------------------------------------------------------------------
# turn
# ---------------------------------------------------------------------------------------------------

def turn_image():
    g = grid()
    ring(g)
    mapb = to_bytes(g)
    c = (fx(12, 0x8000), fx(12, 0x8000))
    s = []

    def add(title, angle, keys=(), **kw):
        s.append(Scn(title, c[0], c[1], angle, keys, **kw))
    add("no key: ANGLE stays 100, CAMERA still runs (DIR, PLANE of 100)", 100)
    for keys, nm in ((("Left",), "Left"), (("A",), "A"), (("Left", "A"), "Left + A (counts once)"),
                      (("Right",), "Right"), (("D",), "D"), (("Right", "D"), "Right + D (counts once)"),
                      (("Left", "Right"), "Left + Right (cancel)"), (("A", "D"), "A + D (cancel)"),
                      (("Left", "D"), "Left + D (cancel)"), (("A", "Right"), "A + Right (cancel)"),
                      (("Left", "A", "Right"), "Left + A + Right"), (("Left", "A", "Right", "D"), "Left + A + Right + D"),
                      (("Left", "Right", "D"), "Left + Right + D")):
        add("%s from angle 300: ANGLE becomes 292, 308 or stays" % nm, 300, keys)
    for ang, keys, nm in ((0, ("Left",), "Left at angle 0: -8, DIR of 1016"), (4, ("A",), "A at angle 4: -4, DIR of 1020"),
                          (1020, ("Right",), "Right at 1020: 1028, DIR of 4"), (1023, ("D",), "D at 1023: DIR of 7"),
                          (7, ("Left",), "Left at 7: -1, DIR of 1023"), (1016, ("Right", "D"), "Right at 1016: 1024, DIR of 0"),
                          (0xFFFFFFF8, ("Left",), "ANGLE -8, Left: -16, DIR of 1008"),
                          (5000, (), "ANGLE 5000, no key: DIR of 904"), (5000, ("Right",), "ANGLE 5000, Right: 5008, DIR of 912"),
                          (1024 + 3, ("Left",), "ANGLE 1027, Left: 1019"), (0x00010000, ("Left",), "ANGLE 0x10000, Left: 0xFFF8")):
        add(nm, ang, keys)
    for keys, nm in ((("Enter", "Space", "Esc"), "Enter, Space, Esc held"), (("M",), "M held (without KEYS_HIT)"),
                     ((), "no key held")):
        add("other keys do nothing: " + nm, 500, keys)
    add("M toggle: KEYS_HIT[M] set, SHOW_MAP 1 -> 0, KEYS_HIT[M] cleared; other KEYS_HIT bytes stay", 300, ("M",),
        hit=("M", "Enter", "W"), show=1, dump_hit=True)
    add("M toggle: SHOW_MAP 0 -> 1", 300, ("M",), hit=("M",), show=0, dump_hit=True)
    add("M toggle with the key already released (only KEYS_HIT set): SHOW_MAP 1 -> 0", 300, (), hit=("M",), show=1,
        dump_hit=True)
    add("M held but KEYS_HIT[M] clear: SHOW_MAP stays 1 and a hit for another key changes nothing", 300, ("M",),
        hit=("Enter", "Space"), show=1, dump_hit=True)
    add("M toggle together with turning: Left + M", 300, ("Left", "M"), hit=("M",), show=1, dump_hit=True)
    add("M toggle twice in a row: the second frame has no KEYS_HIT any more", 300, ("M",), hit=("M",), show=1, frames=2,
        dump_hit=True)
    add("M toggle during STATE = 2: MOVE always runs all steps", 300, (), hit=("M",), show=1, state=2)
    return build("turn", "MOVE turning: every combination of Left, A, Right, D, keys that do nothing, the wrap of "
                 "ANGLE, no key, and the M key (KEYS_HIT cleared, SHOW_MAP toggled once)", mapb, s)


# ---------------------------------------------------------------------------------------------------
# walk
# ---------------------------------------------------------------------------------------------------

def walk_image(part):
    g = grid()
    ring(g)
    mapb = to_bytes(g)
    c = (fx(12, 0x5A00), fx(11, 0xC300))
    s = []

    def add(title, angle, keys=(), **kw):
        s.append(Scn(title, kw.pop("x", c[0]), kw.pop("y", c[1]), angle, keys, **kw))
    if part == "a":
      for keys, nm in ((("Up",), "Up"), (("W",), "W"), (("Up", "W"), "Up + W (counts once)"), (("Down",), "Down"),
                        (("S",), "S"), (("Down", "S"), "Down + S (counts once)"), (("Up", "Down"), "Up + Down (cancel)"),
                        (("W", "S"), "W + S (cancel)"), (("Up", "S"), "Up + S (cancel)"), (("W", "Down"), "W + Down (cancel)"),
                        (("Up", "W", "Down"), "Up + W + Down"), (("Up", "W", "Down", "S"), "all four")):
        add("%s at angle 37: forward 0x0F00 once, backward once, or nothing" % nm, 37, keys)
      for ang in (0, 128, 256, 384, 512, 640, 768, 896, 1, 255, 257, 511, 513, 1023, 100, 333, 555, 777, 999):
        dx, dy = step(ang)
        add("Up at angle %d: dx = %d, dy = %d" % (ang, dx, dy), ang, ("Up",))
      about = "MOVE walking: Up, W, Down, S alone and combined (Up+W counts once, Up+Down cancel), Up in 19 directions"
    else:
      for ang in (0, 128, 256, 640, 777, 1, 255, 257):
        dx, dy = step(ang, -1)
        add("Down at angle %d: dx = %d, dy = %d (negative products shift arithmetically)" % (ang, dx, dy), ang, ("Down",))
      add("dx = 0 (angle 256) with Up: only POS_Y changes", 256, ("Up",))
      add("dy = 0 (angle 0) with Up: only POS_X changes", 0, ("Up",))
      add("turning and walking together: Left + Up at angle 300", 300, ("Left", "Up"))
      add("turning and walking together: Right + Down at angle 1020", 1020, ("Right", "Down"))
      add("a turn is made before the walk: Right + W at angle 248 (the new angle 256 has dx = 0)", 248, ("Right", "W"))
      add("a run of 12 frames walking east-south-east (angle 20) with Up", 20, ("Up",), frames=12)
      add("a run of 8 frames turning left and walking back (angle 700) with A + S", 700, ("A", "S"), frames=8)
      add("a run of 20 frames with Right + W turning in a circle", 0, ("Right", "W"), frames=20)
      about = "MOVE walking backwards, dx = 0 and dy = 0, turning and walking together, runs of frames"
    return build("walk_" + part, about, mapb, s)


# ---------------------------------------------------------------------------------------------------
# collide
# ---------------------------------------------------------------------------------------------------

def collide_map():
    g = grid()
    ring(g)
    for y in range(2, 9):
        g[y][15] = 2                  # vertical wall x = 15, y = 2-8
    for x in range(3, 10):
        g[15][x] = 3                  # horizontal wall y = 15, x = 3-9
    for i in range(18, 23):
        g[i][18] = 4                  # an L: x = 18 from y = 18, y = 18 from x = 18
        g[18][i] = 4
    g[6][13] = 2                      # block (13, 6)
    g[10][20] = 3                     # block (20, 10)
    return to_bytes(g)


def collide_image():
    s = []

    def add(title, x, y, angle, keys=("Up",), **kw):
        s.append(Scn(title, x, y, angle, keys, **kw))
    e = step(0)[0]                                      # 3840
    xb = 0xF0000 - R - e                                # POS_X where the east edge reaches x = 15
    add("east into the wall x = 15 (y = 5.5): the edge is exactly at 15.0: blocked", xb, fx(5, 0x8000), 0)
    add("east, one unit short: not blocked, POS_X moves", xb - 1, fx(5, 0x8000), 0)
    wb = 0x100000 + R + e                               # POS_X where the west edge stays at 16.0 after the step
    add("west from x = 16.3 (moving west with Down at angle 0): edge exactly 16.0: free", wb, fx(5, 0x8000), 0, ("Down",))
    add("west, one unit closer: edge below 16.0: blocked by the wall x = 15", wb - 1, fx(5, 0x8000), 0, ("Down",))
    add("south into the wall y = 15 (x = 6.5): exactly at the edge: blocked", fx(6, 0x8000), 0xF0000 - R - e, 256)
    add("south, one unit short: free", fx(6, 0x8000), 0xF0000 - R - e - 1, 256)
    add("north from below the wall y = 15 (Down at 256): edge exactly 16.0: free", fx(6, 0x8000), 0x100000 + R + e, 256, ("Down",))
    add("north, one unit closer: blocked", fx(6, 0x8000), 0x100000 + R + e - 1, 256, ("Down",))
    add("north (angle 768, Up) into the wall y = 15 from below: blocked", fx(6, 0x8000), 0x100000 + R + e - 1, 768)
    xe = 0x140000 - R - e                               # the east edge reaches the block (20, 10)
    for py, why in ((0x9BFFF, "POS_Y 0x9BFFF: both test rows are 9: free"), (0x9C000, "POS_Y 0x9C000: the lower row (POS_Y + R) is 10: blocked"),
                    (0xB3FFF, "POS_Y 0xB3FFF: the upper row (POS_Y - R) is 10: blocked"), (0xB4000, "POS_Y 0xB4000: both rows are 11: free")):
        add("east into the block (20, 10): " + why, xe, py, 0)
    ys = 0xA0000 - R - e                                # the south edge reaches the block (20, 10)
    for px, why in ((0x13BFFF, "POS_X 0x13BFFF: both test columns are 19: free"), (0x13C000, "POS_X 0x13C000: the right column (POS_X + R) is 20: blocked"),
                    (0x153FFF, "POS_X 0x153FFF: the left column (POS_X - R) is 20: blocked"), (0x154000, "POS_X 0x154000: both columns are 21: free")):
        add("south into the block (20, 10): " + why, px, ys, 256)
    d = step(128)[0]
    add("sliding: angle 128 into the wall x = 15: x blocked, y moves", 0xF0000 - R - d + d // 2, fx(5, 0x8000), 128)
    add("sliding: angle 384 (south-west) along the east face of the wall x = 15: x blocked, y moves", 0x104800, fx(4, 0x8000), 384)
    add("sliding: angle 128 into the wall y = 15 (from the north): y blocked, x moves", fx(5, 0x8000), 0xF0000 - R - d + d // 2, 128)
    add("sliding: angle 640 (north-west) along the south face of the wall y = 15: y blocked, x moves", fx(8, 0x8000), 0x104800, 640)
    add("sliding backwards: Down at angle 640 into the wall x = 15 from the west", 0xF0000 - R - d + d // 2, fx(5, 0x8000), 640, ("Down",))
    add("both blocked: angle 640 into the corner of the L at (18, 18) from inside (19.28, 19.28)", 0x13487B, 0x13487B, 640)
    add("both free: the same corner from the outside, angle 128 at (17.7, 17.7)", 0x11B333, 0x11B333, 128)
    add("the y step uses the POS_X the x step left: the block (13, 6) is reached only by the new POS_X + R: x moves, y blocked",
        0xD0000 - R - d + 0x200, 0x60000 - R - d + 0x200, 128)
    add("the same one unit earlier in x: the new POS_X + R stays in column 12, so y is free and both move",
        0xD0000 - R - d - 1, 0x60000 - R - d + 0x200, 128)
    add("the same block from the south-east, angle 640 (north-west): x moves, the y step sees the new POS_X - R", 0xE0000 + R + d - 0x200,
        0x70000 + R + d - 0x200, 640)
    add("near the ring wall at x = 22.7 going east: blocked by the ring (value 1)", 0x170000 - R - e, fx(11, 0x8000), 0)
    add("near the north ring wall at y = 1.25 going north: free until the edge reaches 1.0", fx(11, 0x8000), 0x14000 + e + 4, 768)
    add("near the north ring wall: edge exactly 1.0 - 1 unit: blocked", fx(11, 0x8000), 0x14000 + e - 1, 768)
    return build("collide", "MOVE collision: the leading edge exactly at a cell boundary and one unit short (both "
                 "axes, both signs), the four test cells at their row and column boundaries, sliding, corners, the y step "
                 "after the x step", collide_map(), s)


def runs_image():
    s = [Scn("a run of 40 frames at angle 100 from (14.5, 4.0): walks into the wall x = 15, slides south along it and past "
             "its end", fx(14, 0x8000), fx(4, 0), 100, ("Up",), frames=40),
         Scn("a run of 40 frames at angle 600 from (19.9, 20.4): west into the arm x = 18 of an L of walls, sliding north "
             "along it, stopping in the corner against the arm y = 18", 0x13E666, 0x146666, 600, ("Up",), frames=40)]
    return build("runs", "MOVE over runs of frames: sliding along a wall and past its end, walking into a corner", collide_map(), s)


# ---------------------------------------------------------------------------------------------------
# touch
# ---------------------------------------------------------------------------------------------------

def touch_map():
    g = grid()
    ring(g)
    g[5][10] = 5                                      # S1: a crystal (10, 5)
    g[8][10] = g[9][10] = 5                           # S2: two crystals (10, 8) and (10, 9)
    g[12][10] = g[13][10] = 6                         # S3: two gate cells (10, 12) and (10, 13)
    g[16][10], g[17][10] = 5, 2                       # S6: crystal then wall
    g[19][10], g[20][10] = 2, 5                       # S6: wall then crystal
    g[5][6], g[6][5] = 5, 5                           # S7: crystals (6, 5) and (5, 6)
    g[5][15] = 6                                      # S8: a gate (15, 5)
    g[12][3] = 5                                      # S9: a crystal (3, 12)
    g[3][11] = 5                                      # S10: a crystal (11, 3), dx = 0 case
    g[5][4] = 5                                       # S11: a crystal (4, 5), dy = 0 case
    g[20][20] = 5                                     # S12: a crystal (20, 20) approached backwards
    g[2][10], g[3][10] = 6, 5                         # S13: x axis, gate then crystal: (10, 2) and (10, 3)
    g[21][10], g[22][10] = 5, 6                       # S13: x axis, crystal then gate: (10, 21) and (10, 22)
    g[14][16], g[14][17] = 6, 5                       # S14: y axis, gate then crystal: (16, 14) and (17, 14)
    g[14][13], g[14][14] = 5, 6                       # S14: y axis, crystal then gate: (13, 14) and (14, 14)
    return to_bytes(g)


def touch_image():
    s = []

    def add(title, x, y, angle, keys=("Up",), **kw):
        s.append(Scn(title, x, y, angle, keys, **kw))
    e = step(0)[0]
    d = step(128)[0]
    xe = 0xA0000 - R - e                              # the east edge of a walker at angle 0 reaches x = 10.0
    cell = lambda x, y: y * 24 + x
    add("sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move",
        xe, fx(5, 0x8000), 0, crystals=0, watch=cell(10, 5), frames=2)
    add("the same one unit short: no touch, POS_X moves, the crystal stays", xe - 1, fx(5, 0x8000), 0, watch=cell(10, 5))
    add("two crystals in one frame: (10, 8) and (10, 9), CRYSTALS 0 -> 2, two BEEP(1356, 6)", xe, fx(9, 0), 0,
        watch=cell(10, 8))
    add("two crystals with CRYSTALS 5 of 7: the second one opens the gate (beeps 1356, 1356, 2712)", xe, fx(9, 0), 0,
        crystals=5, watch=cell(10, 8))
    add("two crystals with CRYSTALS 6 of 7: the first opens the gate, the second is number 8 (1356, 2712, 1356)", xe, fx(9, 0), 0,
        crystals=6, watch=cell(10, 8))
    add("two crystals with CRYSTALS 7 of 7 and the gate open: 8 and 9, no new gate beep", xe, fx(9, 0), 0, crystals=7, gate=1,
        watch=cell(10, 8))
    add("the open gate in both test cells ((10, 12), (10, 13)): two BEEP(1140, 20), STATE = 2, POS_X does not move", xe,
        fx(13, 0), 0, crystals=7, gate=1, watch=cell(10, 12))
    add("the open gate in one cell (both tests read (10, 12)): still two touches", xe, fx(12, 0x8000), 0, crystals=7, gate=1,
        watch=cell(10, 12))
    add("the open gate touched in two frames: the second frame touches it again", xe, fx(12, 0x8000), 0, crystals=7, gate=1,
        frames=2, watch=cell(10, 12))
    add("the sealed gate: nothing is touched that does anything, blocked, no sound", xe, fx(13, 0), 0, crystals=3, gate=0,
        watch=cell(10, 12))
    add("a crystal, then a wall: ((10, 16) then (10, 17)): the crystal is mined, the wall does nothing", xe, fx(17, 0), 0,
        watch=cell(10, 16))
    add("a wall, then a crystal: ((10, 19) then (10, 20)): the second test still mines the crystal", xe, fx(20, 0), 0,
        watch=cell(10, 19))
    add("one frame, two different crystals: the x step mines (6, 5), the y step mines (5, 6)", 0x60000 - R - d, 0x60000 - R - d,
        128, watch=cell(6, 5))
    add("north-east (angle 896): the x step touches the open gate (15, 5) once, STATE = 2, then the y step still moves POS_Y",
        0xF0000 - R - d + 0x1000, fx(5, 0x3000), 896, crystals=7, gate=1, watch=cell(15, 5))
    add("moving west into a crystal: cx = (nx - R) >> 16 = 3: mined", 0x44000, fx(12, 0x8000), 0, ("Down",), watch=cell(3, 12))
    add("moving west (angle 512, Up) into the same crystal", 0x44000, fx(12, 0x8000), 512, watch=cell(3, 12))
    add("moving south into a crystal below: angle 256 ... (20, 20) from above", fx(20, 0x8000), 0x140000 - R - e, 256,
        watch=cell(20, 20))
    add("moving north into the same crystal from below with Up at angle 768", fx(20, 0x8000), 0x150000 + R + e - 1, 768,
        watch=cell(20, 20))
    add("backwards (Down at angle 256) into the crystal (20, 20) from below", fx(20, 0x8000), 0x150000 + R + e - 1, 256,
        ("Down",), watch=cell(20, 20))
    add("dx = 0 (angle 256): the x step is skipped, so the overlapped crystal (11, 3) is not mined", 0xACCCC, 0x3E666, 256,
        watch=cell(11, 3))
    add("dy = 0 (angle 0): the y step is skipped, so the overlapped crystal (4, 5) is not mined", 0x4E666, fx(5, 0x8000), 0,
        watch=cell(4, 5))
    add("STATE = 2 does not stop MOVE: the gate sets it, the M key still toggles the map", xe, fx(12, 0x8000), 0,
        ("Up", "M"), hit=("M",), crystals=7, gate=1, show=1, watch=cell(10, 12), dump_hit=True)
    add("the gate opening beeps with CRYSTALS_TOTAL 1 and one crystal: GATE_OPEN = 1 (1356, 2712)", xe, fx(5, 0x8000), 0,
        crystals=0, total=1, watch=cell(10, 5))
    add("a crystal with the gate already open and CRYSTALS = total - 1: mined, GATE_OPEN stays 1, both beeps", xe, fx(5, 0x8000), 0,
        crystals=6, gate=1, watch=cell(10, 5))
    # The order of the two test cells: the -R cell is tested first, then the +R cell. The last BEEP decides SOUND_LEFT
    # (a crystal 6, the open gate 20) and the speaker events are in order, so a swapped order shows in both.
    play = {"gate first": "the open gate beep, then the crystal beep (SOUND_LEFT 6)",
            "crystal first": "the crystal beep, then the open gate beep (SOUND_LEFT 20)"}
    west_x = 0xB0000 + R + e - 1                      # a walker moving west whose edge has just entered column 10
    for order, nm, py, w in (("gate first", "(10, 2) gate above (10, 3) crystal", fx(3, 0), cell(10, 3)),
                             ("crystal first", "(10, 21) crystal above (10, 22) gate", fx(22, 0), cell(10, 21))):
        for how, px, keys in (("east", xe, ("Up",)), ("west", west_x, ("Down",))):
            add("x axis, moving %s, %s: the upper (-R) cell is tested first: %s" % (how, nm, play[order]),
                px, py, 0, keys, crystals=3, gate=1, watch=w)
    south_y = 0xE0000 - R - e                         # a walker moving south whose edge has just entered row 14
    north_y = 0xF0000 + R + e - 1                     # a walker moving north whose edge has just entered row 14
    for order, nm, px, w in (("gate first", "(16, 14) gate left of (17, 14) crystal", fx(17, 0), cell(16, 14)),
                             ("crystal first", "(13, 14) crystal left of (14, 14) gate", fx(14, 0), cell(13, 14))):
        for how, py, ang in (("south", south_y, 256), ("north", north_y, 768)):
            add("y axis, moving %s, %s: the left (-R) cell is tested first: %s" % (how, nm, play[order]),
                px, py, ang, ("Up",), crystals=3, gate=1, watch=w)
    return build("touch", "MOVE and MINE together: sticky blocked, two crystals in one frame, the open gate touched "
                 "twice, a crystal beside a wall in both orders, the opening of the gate, the skipped step at dx = 0 or "
                 "dy = 0, with the speaker events of every frame", touch_map(), s)


def images():
    return [turn_image(), walk_image("a"), walk_image("b"), collide_image(), runs_image(), touch_image()]
