#!/usr/bin/env python3
"""Numeric model and verification of DESIGN.md, sections 8 and 9 (written for v0.2, updated for v0.3:
SIDE is clamped with DELTA for axis-parallel rays, as v0.3 adopts).

One function per module.  Integer arithmetic only, mirroring the 32-bit
signed/unsigned semantics the document states.  `Ranges.fit` raises
RangeError whenever a value that the document says fits 32 bits does not
(and records the extremes seen, for the report).  It seeded the real
tools/model; the verification code is at the bottom (`python3 tools/verify_design.py [--quick]`).
"""
import math
import multiprocessing
import random
import sys

M32 = 0xFFFFFFFF
S32_MIN, S32_MAX = -(1 << 31), (1 << 31) - 1

# --------------------------------------------------------------------------
# helpers: 32-bit semantics and range tracking
# --------------------------------------------------------------------------


def u32(x):
    return x & M32


def s32(x):
    x &= M32
    return x - (1 << 32) if x & 0x80000000 else x


class RangeError(Exception):
    pass


class Ranges:
    """Records min/max of named intermediate values; raises if one does not fit."""

    def __init__(self):
        self.seen = {}

    def fit(self, name, v, kind):
        lo, hi = (S32_MIN, S32_MAX) if kind == "s32" else (0, M32)
        e = self.seen.get(name)
        if e is None:
            self.seen[name] = [v, v, kind]
        else:
            if v < e[0]:
                e[0] = v
            if v > e[1]:
                e[1] = v
        if v < lo or v > hi:
            raise RangeError("%s = %d does not fit %s" % (name, v, kind))
        return v


RG = Ranges()

# --------------------------------------------------------------------------
# section 8: globals; section 7: memory
# --------------------------------------------------------------------------

SC = dict(ESC=0x01, W=0x11, A=0x1E, S=0x1F, D=0x20, M=0x32, ENTER=0x1C,
          SPACE=0x39, UP=0x48, DOWN=0x50, LEFT=0x4B, RIGHT=0x4D)

MAPW = 24
R_BOX = 0x4000          # MOVE: half width of the player box
SPEED = 0x0F00          # MOVE: forward step per frame


class Globals:
    def __init__(self):
        self.FRAME = 0
        self.STATE = 0
        self.CRYSTALS = 0
        self.CRYSTALS_TOTAL = 0
        self.GATE_OPEN = 0
        self.SHOW_MAP = 0
        self.SOUND_LEFT = 0
        self.POS_X = self.POS_Y = 0
        self.ANGLE = 0
        self.DIR_X = self.DIR_Y = self.PLANE_X = self.PLANE_Y = 0
        self.COL = 0
        self.RAY_DIR_X = self.RAY_DIR_Y = 0
        self.DELTA_X = self.DELTA_Y = self.SIDE_X = self.SIDE_Y = 0
        self.STEP_X = self.STEP_Y = 0
        self.MAP_X = self.MAP_Y = 0
        self.HIT_SIDE = self.HIT_CELL = 0
        self.PERP_DIST = self.LINE_H = self.TEX_X = 0
        self.MAP = [0] * (MAPW * MAPW)
        self.beeps = []          # (divisor, frames) per BEEP call, in order
        self.steps = 0           # DDA steps used by the last RAY_DDA (model only)

# --------------------------------------------------------------------------
# MATH (M06), SHADE (M07), PALETTE (M05), BACKGROUND (M18)
# --------------------------------------------------------------------------


def math_sin():
    """SIN[i] = round(sin(2*pi*i/1024) * 65536); fistp rounds to nearest even."""
    return [round(math.sin(2 * math.pi * i / 1024) * 65536) for i in range(1024)]


def math_camx():
    """CAMX[c] = floor(c * 2048 / 5) - 65536."""
    return [c * 2048 // 5 - 65536 for c in range(320)]


def shade_table():
    """SHADE[l*256 + c] = (c & 0xE0) | max(0, (c & 31) - l)."""
    return [(c & 0xE0) | max(0, (c & 31) - l) for l in range(32) for c in range(256)]


HUE_BASE = [(52, 52, 56), (58, 22, 14), (48, 32, 16), (20, 48, 18),
            (20, 60, 63), (44, 20, 60), (14, 18, 34), (63, 52, 16)]


def palette():
    """DAC values (6-bit) for colours 0..255: channel = floor(base * shade / 31)."""
    return [tuple(b * (c & 31) // 31 for b in HUE_BASE[c >> 5]) for c in range(256)]


def dac_to_rgb8(v):
    """Canvas value of a 6-bit DAC value: (v << 2) | ((v & 1) * 3)."""
    return (v << 2) | ((v & 1) * 3)


def background_row(y):
    """BACKGROUND: colour of every pixel in row y."""
    return 196 + ((99 - y) >> 3) if y < 100 else 3 + ((y - 100) >> 3)


def background():
    return bytearray(background_row(y) for y in range(200) for _ in range(320))

# --------------------------------------------------------------------------
# textures M11..M17: returns 4096 texels, texel (u, v) at v*64 + u
# --------------------------------------------------------------------------


def _noise(u, v):
    return (u * 7 + v * 13 + ((u * v) >> 3)) & 7


def _stone_mortar(u, v):
    return (v & 15) == 0 or ((u + (v & 16)) & 31) == 0


def _texel(n, u, v):
    k = _noise(u, v)
    if n == 1:
        return 9 if _stone_mortar(u, v) else 18 + k
    if n == 2:
        mortar = (v & 7) == 0 or ((u + (v & 8)) & 15) == 0
        return 12 if mortar else 48 + k
    if n == 3:
        if (u & 15) == 0:
            return 70
        return 80 + (((u & 15) * 5 + (u >> 4) * 3 + (v >> 3)) & 7)
    if n == 4:
        if _stone_mortar(u, v):
            return 9
        return 112 + k if ((u * 3 + v * 5 + (u & v)) & 15) < 6 else 18 + k
    if n == 5:
        vein = ((u + v) & 31) < 6 or ((u - v) & 31) < 3
        return 152 + k if vein else 14 + k
    if n == 6:
        if v < 6 or v >= 58:
            return 180 + (k & 3)
        return 184 + (k & 3) if (u & 7) < 3 else 176 + (v & 3)
    if n == 7:
        d = max(abs(u - 32), abs(v - 32))
        return 184 + ((d >> 1) & 7)
    raise ValueError(n)


def texture(n):
    return [_texel(n, u, v) for v in range(64) for u in range(64)]

# --------------------------------------------------------------------------
# LEVEL (D01), LEVEL_INIT (M26)
# --------------------------------------------------------------------------


def level_rules(cells, start_x, start_y, total):
    """Returns a list of rule violations for a level (empty list = valid)."""
    bad = []
    if len(cells) != 576:
        return ["map is not 576 cells"]
    if any(not 0 <= c <= 6 for c in cells):
        bad.append("cell value outside 0..6")
    ring = [(x, y) for y in range(24) for x in range(24) if x in (0, 23) or y in (0, 23)]
    if any(cells[y * 24 + x] not in (1, 2, 3, 4, 6) for x, y in ring):
        bad.append("outer ring holds something other than 1-4 or the gate")
    if cells.count(5) != 7 or total != 7:
        bad.append("crystal count is not 7")
    if cells.count(6) != 1:
        bad.append("gate count is not 1")
    if start_x & 0xFFFF != 0x8000 or start_y & 0xFFFF != 0x8000:
        bad.append("start is not a cell centre")
    sx, sy = start_x >> 16, start_y >> 16
    if cells[sy * 24 + sx] != 0:
        bad.append("start cell is not empty")
        return bad
    seen, todo = {(sx, sy)}, [(sx, sy)]
    while todo:                      # crystals count as opened (walkable)
        x, y = todo.pop()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < 24 and 0 <= ny < 24 and (nx, ny) not in seen \
                    and cells[ny * 24 + nx] in (0, 5):
                seen.add((nx, ny))
                todo.append((nx, ny))
    for i, c in enumerate(cells):
        if c in (5, 6):
            x, y = i % 24, i // 24
            if not any(p in seen for p in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))):
                bad.append("cell %d (%d,%d) is not reachable" % (c, x, y))
    return bad


def make_sample_level(seed=7):
    """A sample 24x24 level obeying the LEVEL rules: (header dict, 576 cells)."""
    rng = random.Random(seed)
    m = [[1] * 24 for _ in range(24)]
    for i in range(24):                       # outer ring: texture variety 1..4
        for (x, y) in ((i, 0), (i, 23), (0, i), (23, i)):
            m[y][x] = 1 + (i // 6) % 4
    # perfect maze on the odd cells 1,3,..,21 by depth-first search
    seen = {(1, 1)}
    m[1][1] = 0
    stack = [(1, 1)]
    while stack:
        x, y = stack[-1]
        nb = [(x + dx, y + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
              if 1 <= x + dx <= 21 and 1 <= y + dy <= 21 and (x + dx, y + dy) not in seen]
        if not nb:
            stack.pop()
            continue
        nx, ny = rng.choice(nb)
        m[(y + ny) // 2][(x + nx) // 2] = 0
        m[ny][nx] = 0
        seen.add((nx, ny))
        stack.append((nx, ny))
    for i in range(1, 23):                    # open corridors along row 22 / column 22
        m[22][i] = 0
        m[i][22] = 0
    for _ in range(20):                       # a few loops
        x, y = rng.randrange(2, 21), rng.randrange(2, 21)
        if (x + y) % 2 == 1:
            m[y][x] = 0
    for y in range(1, 23):                    # wall texture by region
        for x in range(1, 23):
            if m[y][x] == 1:
                m[y][x] = 1 + ((x // 6) + (y // 6)) % 4
    # 7 crystals: wall cells with open cells on two opposite sides
    cand = [(x, y) for y in range(2, 22) for x in range(2, 22) if m[y][x] != 0 and
            ((m[y][x - 1] == 0 and m[y][x + 1] == 0) or (m[y - 1][x] == 0 and m[y + 1][x] == 0))]
    rng.shuffle(cand)
    for x, y in cand[:7]:
        m[y][x] = 5
    m[11][23] = 6                             # gate in the east ring wall
    cells = [m[y][x] for y in range(24) for x in range(24)]
    hdr = dict(START_X=(1 << 16) + 0x8000, START_Y=(1 << 16) + 0x8000, START_ANGLE=0, TOTAL=7)
    return hdr, cells


def level_init(g, hdr, cells):
    g.MAP = list(cells)
    g.POS_X, g.POS_Y = hdr["START_X"], hdr["START_Y"]
    g.ANGLE, g.CRYSTALS_TOTAL = hdr["START_ANGLE"], hdr["TOTAL"]
    g.CRYSTALS = g.GATE_OPEN = 0
    g.SHOW_MAP = 1

# --------------------------------------------------------------------------
# CAMERA (M23)
# --------------------------------------------------------------------------

SIN = math_sin()
CAMX = math_camx()
SHADE = shade_table()


def camera(g):
    g.ANGLE &= 1023
    g.DIR_X = SIN[(g.ANGLE + 256) & 1023]
    g.DIR_Y = SIN[g.ANGLE]
    # 32-bit signed products: the document says they fit
    px = RG.fit("CAMERA (-DIR_Y)*21627", (-g.DIR_Y) * 21627, "s32")
    py = RG.fit("CAMERA DIR_X*21627", g.DIR_X * 21627, "s32")
    g.PLANE_X = px >> 15
    g.PLANE_Y = py >> 15

# --------------------------------------------------------------------------
# RAY_SETUP (M19)
# --------------------------------------------------------------------------


SIDE_CLAMP_FIX = True    # adopted in v0.3 (see verify_clamp_issue): SIDE = 0x7FFFFFFF too when |RAY_DIR| < 16


def _axis_setup(pos, ray_dir):
    """The shared X/Y routine: returns (DELTA, STEP, SIDE)."""
    a = abs(ray_dir)
    if a < 16:
        delta = 0x7FFFFFFF
    else:
        delta = (1 << 32) // a                      # EDX:EAX = 1:0 divided by a
        RG.fit("RAY_SETUP DELTA quotient", delta, "u32")
    frac = pos & 0xFFFF
    if ray_dir < 0:
        step, side = -1, (frac * delta) >> 16       # unsigned 64-bit product
    else:
        step, side = 1, ((0x10000 - frac) * delta) >> 16
    if a < 16 and SIDE_CLAMP_FIX:
        side = 0x7FFFFFFF
    RG.fit("RAY_SETUP SIDE", side, "u32")
    return delta, step, side


def ray_setup(g, col):
    g.COL = col
    cam = CAMX[col]
    g.RAY_DIR_X = RG.fit("RAY_SETUP RAY_DIR_X", g.DIR_X + ((g.PLANE_X * cam) >> 16), "s32")
    g.RAY_DIR_Y = RG.fit("RAY_SETUP RAY_DIR_Y", g.DIR_Y + ((g.PLANE_Y * cam) >> 16), "s32")
    g.DELTA_X, g.STEP_X, g.SIDE_X = _axis_setup(g.POS_X, g.RAY_DIR_X)
    g.DELTA_Y, g.STEP_Y, g.SIDE_Y = _axis_setup(g.POS_Y, g.RAY_DIR_Y)
    g.MAP_X = g.POS_X >> 16
    g.MAP_Y = g.POS_Y >> 16

# --------------------------------------------------------------------------
# RAY_DDA (M20)
# --------------------------------------------------------------------------


def ray_dda(g):
    hit = False
    for n in range(64):
        if g.SIDE_X < g.SIDE_Y:                              # unsigned compare
            g.SIDE_X = RG.fit("RAY_DDA SIDE_X + DELTA_X (no wrap)", g.SIDE_X + g.DELTA_X, "u32")
            g.MAP_X += g.STEP_X
            g.HIT_SIDE = 0
        else:
            g.SIDE_Y = RG.fit("RAY_DDA SIDE_Y + DELTA_Y (no wrap)", g.SIDE_Y + g.DELTA_Y, "u32")
            g.MAP_Y += g.STEP_Y
            g.HIT_SIDE = 1
        if u32(g.MAP_X) > 23 or u32(g.MAP_Y) > 23:           # unsigned: negatives count
            g.HIT_CELL = 1
            hit = True
        elif g.MAP[g.MAP_Y * 24 + g.MAP_X] != 0:
            g.HIT_CELL = g.MAP[g.MAP_Y * 24 + g.MAP_X]
            hit = True
        if hit:
            g.steps = n + 1
            break
    else:
        g.HIT_CELL = 1
        g.steps = 64
    perp = (g.SIDE_X - g.DELTA_X) if g.HIT_SIDE == 0 else (g.SIDE_Y - g.DELTA_Y)
    RG.fit("RAY_DDA SIDE-DELTA (no borrow)", perp, "u32")
    if perp < 0x400:
        perp = 0x400
    g.PERP_DIST = perp
    g.LINE_H = max(1, 0xC80000 // perp)
    RG.fit("RAY_DDA LINE_H", g.LINE_H, "u32")
    RG.fit("RAY_DDA PERP_DIST as signed (imul operand)", perp, "s32")
    rd = g.RAY_DIR_Y if g.HIT_SIDE == 0 else g.RAY_DIR_X
    pos = g.POS_Y if g.HIT_SIDE == 0 else g.POS_X
    w = RG.fit("RAY_DDA W", pos + ((perp * rd) >> 16), "s32")
    tex_x = (w & 0xFFFF) >> 10
    if (g.HIT_SIDE == 0 and g.RAY_DIR_X < 0) or (g.HIT_SIDE == 1 and g.RAY_DIR_Y > 0):
        tex_x = 63 - tex_x
    g.TEX_X = tex_x

# --------------------------------------------------------------------------
# COLUMN_DRAW (M21), RENDER_FRAME (M22)
# --------------------------------------------------------------------------

TEXTURES = {n: texture(n) for n in range(1, 8)}


def column_draw(g, back):
    """Draws column g.COL into the bytearray `back` (BACKBUF, 64000 bytes)."""
    t = 7 if (g.HIT_CELL == 6 and g.GATE_OPEN == 1) else g.HIT_CELL
    tex = TEXTURES[t]
    level = min(20, g.PERP_DIST >> 15)
    if t in (5, 7):
        level >>= 1
    if g.HIT_SIDE == 1:
        level += 3
    RG.fit("COLUMN_DRAW level", level, "u32")
    assert level <= 31
    top = 100 - (g.LINE_H >> 1)
    bottom = top + g.LINE_H
    y0, y1 = max(0, top), min(200, bottom)
    step = 0x400000 // g.LINE_H
    texpos = RG.fit("COLUMN_DRAW texpos start", (y0 - top) * step, "s32")
    for y in range(y0, y1):
        v = (texpos >> 16) & 63
        back[y * 320 + g.COL] = SHADE[level * 256 + tex[v * 64 + g.TEX_X]]
        texpos += step
        RG.fit("COLUMN_DRAW texpos", texpos, "s32")
    return y0, y1, level


def render_frame(g, back):
    back[:] = background()
    for col in range(320):
        ray_setup(g, col)
        ray_dda(g)
        column_draw(g, back)

# --------------------------------------------------------------------------
# SOUND (M31), MINE (M25), MOVE (M24)
# --------------------------------------------------------------------------


def beep(g, divisor, frames):
    g.beeps.append((divisor, frames))
    g.SOUND_LEFT = frames


def touch(g, index):
    """MINE.TOUCH"""
    v = g.MAP[index]
    if v == 5:
        g.MAP[index] = 0
        g.CRYSTALS += 1
        beep(g, 1356, 6)
        if g.CRYSTALS == g.CRYSTALS_TOTAL:
            g.GATE_OPEN = 1
            beep(g, 2712, 30)
    elif v == 6 and g.GATE_OPEN == 1:
        g.STATE = 2
        beep(g, 1140, 20)


def _try_axis(g, pos_along, pos_across, d, along_is_x):
    """Steps 3/4 of MOVE for one axis; returns the new position along the axis."""
    s = 1 if d > 0 else -1
    n = pos_along + d
    c = (n + s * R_BOX) >> 16
    blocked = False
    for lo_hi in (-R_BOX, R_BOX):
        o = (pos_across + lo_hi) >> 16
        index = (o * 24 + c) if along_is_x else (c * 24 + o)
        if g.MAP[index] != 0:                 # read at this moment
            blocked = True                    # sticky: stays set for the second test
            touch(g, index)
    return pos_along if blocked else n


def move(g, keys, keys_hit):
    """MOVE; keys / keys_hit map scancode -> 0/1."""
    if keys.get(SC["LEFT"]) or keys.get(SC["A"]):
        g.ANGLE -= 8
    if keys.get(SC["RIGHT"]) or keys.get(SC["D"]):
        g.ANGLE += 8
    camera(g)
    sp = 0
    if keys.get(SC["UP"]) or keys.get(SC["W"]):
        sp += SPEED
    if keys.get(SC["DOWN"]) or keys.get(SC["S"]):
        sp -= SPEED
    dx = RG.fit("MOVE DIR_X*sp", g.DIR_X * sp, "s32") >> 16
    dy = RG.fit("MOVE DIR_Y*sp", g.DIR_Y * sp, "s32") >> 16
    if dx != 0:
        g.POS_X = _try_axis(g, g.POS_X, g.POS_Y, dx, True)
    if dy != 0:
        g.POS_Y = _try_axis(g, g.POS_Y, g.POS_X, dy, False)
    if keys_hit.get(SC["M"]):
        keys_hit[SC["M"]] = 0
        g.SHOW_MAP = 1 - g.SHOW_MAP

# --------------------------------------------------------------------------
# MINIMAP (M27), GLYPH/RECT/TEXT geometry, HUD modules (M28..M30)
# --------------------------------------------------------------------------


def minimap_rects(g):
    """MINIMAP as a list of (x, y, w, h, colour) in drawing order."""
    if g.SHOW_MAP == 0:
        return []
    out = []
    for y in range(24):
        for x in range(24):
            v = g.MAP[y * 24 + x]
            c = 3 if v == 0 else 16 if v <= 4 else 159 if v == 5 else (191 if g.GATE_OPEN else 176)
            out.append((244 + 3 * x, 4 + 3 * y, 3, 3, c))
    x0 = 244 + ((3 * g.POS_X) >> 16) - 1
    y0 = 4 + ((3 * g.POS_Y) >> 16) - 1
    out.append((x0, y0, 2, 2, 255))
    out.append((x0 + 1 + ((3 * g.DIR_X + 0x8000) >> 16),
                y0 + 1 + ((3 * g.DIR_Y + 0x8000) >> 16), 1, 1, 255))
    return out


def paint(back, rects):
    """RECT semantics: fill clipped to the screen; returns pixels clipped away."""
    lost = 0
    for x, y, w, h, c in rects:
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < 320 and 0 <= yy < 200:
                    back[yy * 320 + xx] = c
                else:
                    lost += 1
    return lost


def text_box(x, y, scale, s):
    """Bounding box (x, y, w, h) of a string drawn by DRAW_STR at DRAW_SCALE."""
    return (x, y, 8 * scale * len(s), 8 * scale)


def hud_play(g):
    items = [(4, 190, 1, 255, "CRYSTALS %d/%d" % (g.CRYSTALS, g.CRYSTALS_TOTAL))]
    if g.GATE_OPEN == 1:
        items.append((4, 180, 1, 191, "THE GATE IS OPEN"))
    return items


def hud_title():
    return [(16, 40, 3, 159, "CRYSTAL DEEP"), (116, 120, 1, 255, "PRESS ENTER"),
            (68, 140, 1, 16, "ARROWS OR WASD, M = MAP")]


def hud_escaped():
    return [(64, 60, 2, 191, "YOU ESCAPED!"), (116, 120, 1, 255, "PRESS ENTER")]

# --------------------------------------------------------------------------
# verification
# --------------------------------------------------------------------------

REPORT = []


def say(msg):
    REPORT.append(msg)
    print(msg)


def verify_tables():
    say("== tables ==")
    assert len(SIN) == 1024 and SIN[0] == 0 and SIN[256] == 65536 and SIN[512] == 0 and SIN[768] == -65536
    assert all(SIN[i] == -SIN[(1024 - i) & 1023] for i in range(1024)), "SIN odd symmetry"
    assert all(SIN[i] == SIN[(512 - i) & 1023] for i in range(1024)), "SIN mirror symmetry"
    tie = min(abs((math.sin(2 * math.pi * i / 1024) * 65536) % 1 - 0.5) for i in range(1024))
    say("SIN: range %d..%d; closest approach to a .5 rounding tie = %.3g (safe if >> 1e-9)"
        % (min(SIN), max(SIN), tie))
    lens = [math.hypot(SIN[(a + 256) & 1023], SIN[a]) / 65536 for a in range(1024)]
    say("DIR length over all angles: %.6f .. %.6f" % (min(lens), max(lens)))
    say("CAMX: first %d, c=160 -> %d, last %d (right edge is not +65536)"
        % (CAMX[0], CAMX[160], CAMX[319]))
    assert CAMX[0] == -65536 and CAMX[160] == 0 and CAMX[319] == 65126
    assert all(CAMX[c + 1] - CAMX[c] in (409, 410) for c in range(319))
    assert len(SHADE) == 8192 and all(0 <= s < 256 for s in SHADE)
    for c in range(256):
        assert SHADE[c] == c and (SHADE[31 * 256 + c] & 31) == 0
        for l in range(32):
            assert SHADE[l * 256 + c] >> 5 == c >> 5
    pal = palette()
    assert all(0 <= v <= 63 for rgb in pal for v in rgb)
    assert pal[0] == (0, 0, 0)
    say("PALETTE: all 768 DAC values within 0..63; colour 255 = %s, 191 = %s, 159 = %s, 16 = %s, 3 = %s"
        % (pal[255], pal[191], pal[159], pal[16], pal[3]))
    say("  rgb8 of DAC 63 = %d, 1 = %d, 2 = %d" % (dac_to_rgb8(63), dac_to_rgb8(1), dac_to_rgb8(2)))
    rows = [background_row(y) for y in range(200)]
    assert min(rows[:100]) == 196 and max(rows[:100]) == 208 and rows[99] == 196 and rows[0] == 208
    assert min(rows[100:]) == 3 and max(rows[100:]) == 15
    assert all(r >> 5 == 6 for r in rows[:100]) and all(r >> 5 == 0 for r in rows[100:])
    assert all(rows[y] >= rows[y + 1] for y in range(99)), "ceiling gets darker toward the horizon"
    assert all(rows[y] <= rows[y + 1] for y in range(100, 199)), "floor gets lighter toward bottom"
    say("BACKGROUND: ceiling 196..208 (hue 6), floor 3..15 (hue 0); rows 99/100 = %d/%d" % (rows[99], rows[100]))
    expect_hues = {1: {0}, 2: {0, 1}, 3: {2}, 4: {0, 3}, 5: {0, 4}, 6: {5}, 7: {5}}
    for n in range(1, 8):
        t = TEXTURES[n]
        assert len(t) == 4096
        hues = {x >> 5 for x in t}
        shades = sorted({x & 31 for x in t})
        assert 0 <= min(t) and max(t) <= 255
        assert hues == expect_hues[n], (n, hues)
        assert all(0 <= x & 31 <= 31 for x in t)
        say("TEX %d: hues %s, shades %d..%d, distinct texels %d" %
            (n, sorted(hues), shades[0], shades[-1], len(set(t))))
    # hue / shade ranges per feature (the document's implied ranges)
    assert {x for x in TEXTURES[5] if x >= 128} <= set(range(152, 160))
    assert {x for x in TEXTURES[7]} == set(range(184, 192))
    assert {x for x in TEXTURES[6]} <= set(range(176, 192))
    assert {x for x in TEXTURES[3]} <= {70} | set(range(80, 88))
    # fog: darkest reachable shade for each wall texture at the maximum levels
    for n in range(1, 8):
        glow = n in (5, 7)
        lvl = (20 >> 1 if glow else 20) + 3
        worst = max(SHADE[lvl * 256 + x] & 31 for x in TEXTURES[n])
        best = min(SHADE[lvl * 256 + x] & 31 for x in TEXTURES[n])
        say("  TEX %d at max fog level %d (side wall): shade %d..%d" % (n, lvl, best, worst))


def verify_camera():
    say("== CAMERA ==")
    worst = 0
    for d in range(-65536, 65537):
        a = (d * 21627) >> 15
        b = (d * 43254) >> 16
        assert a == b, d
        assert S32_MIN <= d * 21627 <= S32_MAX
        worst = max(worst, abs(d * 21627))
        if not S32_MIN <= d * 43254 <= S32_MAX:
            pass
    say("PLANE: (D*21627)>>15 == (D*43254)>>16 for every D in -65536..65536; max |D*21627| = %d (2^31 = %d)"
        % (worst, 1 << 31))
    say("  note: D*43254 itself reaches %d, which does NOT fit signed 32 bits (only the *21627>>15 form does)"
        % (65536 * 43254))
    g = Globals()
    plen = []
    for a in range(1024):
        g.ANGLE = a
        camera(g)
        plen.append(math.hypot(g.PLANE_X, g.PLANE_Y) / 65536)
        dot = g.DIR_X * g.PLANE_X + g.DIR_Y * g.PLANE_Y
        assert abs(dot) < (1 << 18), (a, dot)   # rounding only: ideal value is 0
    say("PLANE length / 65536 over all angles: %.5f .. %.5f (want 0.66)" % (min(plen), max(plen)))
    g.ANGLE = -8
    camera(g)
    assert g.ANGLE == 1016
    g.ANGLE = 5000
    camera(g)
    assert g.ANGLE == 5000 & 1023
    g.ANGLE = 0
    camera(g)
    assert (g.DIR_X, g.DIR_Y, g.PLANE_X, g.PLANE_Y) == (65536, 0, 0, 43254)
    # right-hand perpendicular on a y-down screen: facing east the plane points south (+y)
    assert g.PLANE_Y > 0


def sample_positions(g, rng, n):
    """Random positions whose closed box (R = 0x4000) lies in empty cells, plus edge values."""
    out = []
    specials = [0, 1, 0x4000, 0x7FFF, 0x8000, 0xC000, 0xFFFF]
    while len(out) < n:
        cx, cy = rng.randrange(1, 23), rng.randrange(1, 23)
        fx = rng.choice(specials) if rng.random() < 0.3 else rng.randrange(65536)
        fy = rng.choice(specials) if rng.random() < 0.3 else rng.randrange(65536)
        px, py = cx * 65536 + fx, cy * 65536 + fy
        if box_clear(g, px, py):
            out.append((px, py))
    return out


def box_clear(g, px, py):
    """True if the closed player box [P-R, P+R] touches only empty cells."""
    for yy in range((py - R_BOX) >> 16, ((py + R_BOX) >> 16) + 1):
        for xx in range((px - R_BOX) >> 16, ((px + R_BOX) >> 16) + 1):
            if g.MAP[yy * 24 + xx] != 0:
                return False
    return True


MIN_KEYS = ("minperp", "minh", "minabs_rd")
MAX_KEYS = ("maxsteps", "maxperp", "maxh", "maxlevel")


def _ray_scan(job):
    """Casts every ray of a job list [((px, py), angles-or-None), ...]; returns (stats, examples, ranges)."""
    hdr, cells, plan = job
    g = Globals()
    level_init(g, hdr, cells)
    back = bytearray(64000)
    st = dict(rays=0, maxsteps=0, minperp=1 << 40, maxperp=0, minh=1 << 40, maxh=0, clamp_perp=0,
              minabs_rd=1 << 40, clamp_delta=0, both_small=0, maxlevel=0, flat_runs=0, flat_viol=0,
              flat_viol_clamped=0, flat_viol_wrap=0)
    examples = []
    for (px, py), angles in plan:
        g.POS_X, g.POS_Y = px, py
        for ang in (range(1024) if angles is None else angles):
            g.ANGLE = ang
            camera(g)
            prev = None
            for col in range(320):
                ray_setup(g, col)
                small_x, small_y = abs(g.RAY_DIR_X) < 16, abs(g.RAY_DIR_Y) < 16
                st["clamp_delta"] += small_x + small_y
                st["both_small"] += small_x and small_y
                for v in (g.RAY_DIR_X, g.RAY_DIR_Y):
                    if abs(v) >= 16:
                        st["minabs_rd"] = min(st["minabs_rd"], abs(v))
                ray_dda(g)
                y0, y1, level = column_draw(g, back)
                assert 0 <= y0 < y1 <= 200 and g.LINE_H >= 1 and 0 <= g.TEX_X <= 63
                assert g.HIT_CELL in (1, 2, 3, 4, 5, 6) and g.steps < 64
                st["rays"] += 1
                st["maxsteps"] = max(st["maxsteps"], g.steps)
                st["minperp"] = min(st["minperp"], g.PERP_DIST)
                st["maxperp"] = max(st["maxperp"], g.PERP_DIST)
                st["minh"] = min(st["minh"], g.LINE_H)
                st["maxh"] = max(st["maxh"], g.LINE_H)
                st["maxlevel"] = max(st["maxlevel"], level)
                st["clamp_perp"] += g.PERP_DIST == 0x400
                face = (g.MAP_X, g.MAP_Y, g.HIT_SIDE)
                small = small_x or small_y
                if prev is not None and prev[0] == face:
                    st["flat_runs"] += 1
                    if g.TEX_X < prev[1]:
                        st["flat_viol"] += 1
                        st["flat_viol_clamped"] += small or prev[2]
                        st["flat_viol_wrap"] += (prev[1] >= 56 and g.TEX_X <= 7) and not (small or prev[2])
                        if len(examples) < 6:
                            examples.append((px, py, ang, col, face, prev[1], g.TEX_X,
                                             g.RAY_DIR_X, g.RAY_DIR_Y))
                prev = (face, g.TEX_X, small)
    return st, examples, RG.seen


def verify_rays(quick):
    say("== RAY_SETUP / RAY_DDA / COLUMN_DRAW ==")
    hdr, cells = make_sample_level()
    bad = level_rules(cells, hdr["START_X"], hdr["START_Y"], hdr["TOTAL"])
    assert not bad, bad
    say("sample level obeys the LEVEL rules; maze:")
    for y in range(24):
        say("   " + "".join(str(cells[y * 24 + x]) for x in range(24)))
    g = Globals()
    level_init(g, hdr, cells)
    rng = random.Random(12345)
    n_full, n_rand, n_ang = (2, 20, 40) if quick else (6, 80, 200)
    plan = [(p, None) for p in sample_positions(g, rng, n_full)]
    plan += [(p, rng.sample(range(1024), n_ang)) for p in sample_positions(g, rng, n_rand)]
    plan += [(p, [0, 256, 512, 768]) for p in sample_positions(g, rng, 60)]     # cardinal facings
    jobs = [(hdr, cells, plan[i::8]) for i in range(8)]
    with multiprocessing.Pool(4) as pool:
        results = pool.map(_ray_scan, jobs)
    st = results[0][0]
    for r, _, _ in results[1:]:
        for k, v in r.items():
            st[k] = min(st[k], v) if k in MIN_KEYS else max(st[k], v) if k in MAX_KEYS else st[k] + v
    seen = {}
    for _, _, rs in results:
        for k, (lo, hi, kind) in rs.items():
            e = seen.setdefault(k, [lo, hi, kind])
            e[0], e[1] = min(e[0], lo), max(e[1], hi)
    say("rays cast: %d (%d positions: %d with all 1024 angles, %d with %d random angles, 60 with the 4 cardinal angles)"
        % (st["rays"], len(plan), n_full, n_rand, n_ang))
    say("max DDA steps used: %d (cap 64; no valid-map ray comes near it)" % st["maxsteps"])
    say("PERP_DIST range: 0x%X .. 0x%X; PERP clamped to 0x400 in %d rays" %
        (st["minperp"], st["maxperp"], st["clamp_perp"]))
    say("LINE_H range: %d .. %d; max fog level seen %d" % (st["minh"], st["maxh"], st["maxlevel"]))
    say("columns with |RAY_DIR| < 16 (DELTA clamped to 0x7FFFFFFF): %d; both axes small at once: %d; "
        "smallest |RAY_DIR| >= 16 seen: %d" % (st["clamp_delta"], st["both_small"], st["minabs_rd"]))
    say("TEX_X flat-run check: adjacent columns with the same (MAP_X, MAP_Y, HIT_SIDE): %d; TEX_X decreased: %d "
        "(of which: involving a clamped column (see verify_clamp_issue): %d; 63->0-style wrap at a face corner: %d; other: %d)"
        % (st["flat_runs"], st["flat_viol"], st["flat_viol_clamped"], st["flat_viol_wrap"],
           st["flat_viol"] - st["flat_viol_clamped"] - st["flat_viol_wrap"]))
    for _, ex, _ in results:
        for e in ex[:2]:
            say("   decrease example (POS_X, POS_Y, angle, col, face, TEX_X prev, TEX_X, RAY_DIR_X, RAY_DIR_Y): %s" % (e,))
    for k in sorted(seen):
        say("   range %-44s %d .. %d (%s)" % (k, seen[k][0], seen[k][1], seen[k][2]))
    return hdr, cells, st


def verify_ranges_exhaustive():
    """Exhaustive range checks that need no maze."""
    say("== exhaustive range checks ==")
    # DELTA for every |RAY_DIR| that can occur (|RAY_DIR| <= 0.66^2+1 -> 78,524)
    worst_delta = 0
    for a in range(16, 78600):
        d = (1 << 32) // a
        assert d <= 0x10000000 and d * a <= (1 << 32) < (d + 1) * a
        worst_delta = max(worst_delta, d)
    say("DELTA = floor(2^32/a) for a = 16..78599: max 0x%X (fits 32 bits; the divisor 16 keeps the quotient far below 2^32)"
        % worst_delta)
    # SIDE: every fractional part, extreme DELTAs
    for delta in (0x7FFFFFFF, 0x10000000, 54696, 65536):
        mx = max(max((f * delta) >> 16, ((0x10000 - f) * delta) >> 16) for f in range(0, 65536, 17))
        assert mx <= 0x7FFFFFFF
    # texpos for every LINE_H: start value, final value, and that (texpos >> 16) < 64 (so '& 63' never wraps)
    worst_start = worst_vmax = 0
    for lh in range(1, 12801):
        top = 100 - (lh >> 1)
        y0, y1 = max(0, top), min(200, top + lh)
        step = 0x400000 // lh
        tp = (y0 - top) * step
        worst_start = max(worst_start, tp)
        last = tp + (y1 - y0 - 1) * step
        worst_vmax = max(worst_vmax, last >> 16)
        assert 0 <= tp < 1 << 31 and last < 0x400000 and y0 < y1
    say("COLUMN_DRAW: for every LINE_H 1..12800: start texpos <= %d, largest texel row used = %d (the '& 63' never acts)"
        % (worst_start, worst_vmax))
    # PERP_DIST * RAY_DIR_Y and (y0 - top) range: largest possible PERP on a 24x24 map
    say("largest PERP_DIST on a 24x24 map is < 48 cells = 0x%X, so PERP_DIST (signed imul operand) never reaches 2^31"
        % (48 << 16))


def verify_clamp_issue(hdr, cells):
    """DELTA is clamped to 0x7FFFFFFF when |RAY_DIR| < 16, but SIDE = frac * DELTA is not: near a grid line
    the clamped axis still takes a (spurious) step."""
    global SIDE_CLAMP_FIX
    say("== clamp issue: |RAY_DIR| < 16 with the player within ~46 units of a grid line ==")
    g = Globals()
    level_init(g, hdr, cells)

    def cast(col, fix):
        global SIDE_CLAMP_FIX
        saved, SIDE_CLAMP_FIX = SIDE_CLAMP_FIX, fix
        ray_setup(g, col)
        ray_dda(g)
        SIDE_CLAMP_FIX = saved
        return (g.MAP_X, g.MAP_Y, g.HIT_SIDE, g.HIT_CELL, g.PERP_DIST, g.TEX_X)

    g.POS_X, g.POS_Y, g.ANGLE = 0x118000, 0x5FFFF, 0          # x = 17.5, y = 5.99998; facing east
    camera(g)
    doc, fixed = cast(160, False), cast(160, True)
    say("   POS=(0x%X, 0x%X) angle 0, col 160 (RAY_DIR_Y = %d): doc -> cell (%d,%d) side %d value %d perp 0x%X tex %d;"
        % (g.POS_X, g.POS_Y, g.RAY_DIR_Y, doc[0], doc[1], doc[2], doc[3], doc[4], doc[5]))
    say("   with SIDE also clamped            -> cell (%d,%d) side %d value %d perp 0x%X tex %d"
        % (fixed[0], fixed[1], fixed[2], fixed[3], fixed[4], fixed[5]))
    assert doc != fixed and fixed[:2] == (18, 5)
    # how near the grid line must the player be?  Use an empty room: the wall is 16.5 cells away.
    room = [[1] * 24 for _ in range(24)]
    for y in range(2, 22):
        for x in range(2, 22):
            room[y][x] = 0
    g2 = Globals()
    level_init(g2, hdr, [room[y][x] for y in range(24) for x in range(24)])
    g2.ANGLE = 0
    camera(g2)
    g, gm = g2, g
    worst = 0
    for d in range(1, 200):
        g.POS_X, g.POS_Y = 5 * 65536 + 0x8000, 10 * 65536 + 0x10000 - d
        if cast(160, False) != cast(160, True):
            worst = d
    say("   in an empty room (east wall 16.5 cells away) a horizontal ray (RAY_DIR_Y = 0) mis-steps when the player "
        "is up to %d units (%.5f cell) below a grid line: about 2 x wall distance in cells" % (worst, worst / 65536))
    g = gm
    # with the fix, everything agrees with the exact reference
    rng = random.Random(4)
    diffs = 0
    for _ in range(3000):
        cx, cy = rng.randrange(1, 23), rng.randrange(1, 23)
        px = cx * 65536 + rng.choice([0, 1, 0xFFFF, 0xFFF0, 0x20, rng.randrange(65536)])
        py = cy * 65536 + rng.choice([0, 1, 0xFFFF, 0xFFF0, 0x20, rng.randrange(65536)])
        if not box_clear(g, px, py):
            continue
        g.POS_X, g.POS_Y = px, py
        for ang in (0, 256, 512, 768):
            g.ANGLE = ang
            camera(g)
            prev = None
            for col in range(150, 171):
                r = cast(col, True)
                if prev is not None and prev[:3] == r[:3] and r[5] < prev[5]:
                    diffs += 1
                prev = r
    say("   with the fix: TEX_X decreases on the same face near the centre column in %d of the probed positions" % diffs)
    assert diffs == 0


def verify_tex_direction(hdr, cells):
    """TEX_X must grow from left to right on a flat wall for each facing."""
    say("== TEX_X direction (flat walls) ==")
    g = Globals()
    room = [[1] * 24 for _ in range(24)]
    for y in range(2, 22):
        for x in range(2, 22):
            room[y][x] = 0
    level_init(g, dict(hdr, START_ANGLE=0), [room[y][x] for y in range(24) for x in range(24)])
    results = {}
    names = {0: "east", 256: "south", 512: "west", 768: "north"}
    for ang, pos in ((0, (6 * 65536 + 0x3000, 11 * 65536 + 0x9000)),
                     (256, (11 * 65536 + 0x9000, 6 * 65536 + 0x3000)),
                     (512, (17 * 65536 + 0x2345, 11 * 65536 + 0x9000)),
                     (768, (11 * 65536 + 0x9000, 17 * 65536 + 0x6789))):
        g.POS_X, g.POS_Y = pos
        for off in (-12, -5, 0, 5, 12):     # a bit off-axis too
            g.ANGLE = (ang + off) & 1023
            camera(g)
            seq = []
            for col in range(320):
                ray_setup(g, col)
                ray_dda(g)
                seq.append((g.MAP_X, g.MAP_Y, g.HIT_SIDE, g.TEX_X, g.RAY_DIR_X, g.RAY_DIR_Y))
            faces = {s[:3] for s in seq}
            # one flat wall = the longest run of one face
            best = max(faces, key=lambda f: sum(1 for s in seq if s[:3] == f))
            run = [s[3] for s in seq if s[:3] == best]
            inc = all(run[i] <= run[i + 1] for i in range(len(run) - 1)) and run[0] < run[-1]
            results[(names[ang], off)] = (inc, run[0], run[-1], len(run))
            assert inc, (names[ang], off, run[:5], run[-5:])
    for k, v in results.items():
        if k[1] == 0:
            say("   facing %-5s: TEX_X rises %d -> %d over %d columns" % (k[0], v[1], v[2], v[3]))
    say("   all %d facings x offsets: TEX_X non-decreasing and rising left to right" % len(results))
    # without the flip rule, a west-facing wall would run backwards (use the biggest single face)
    g.POS_X, g.POS_Y = 17 * 65536 + 0x2345, 11 * 65536 + 0x9000
    g.ANGLE = 512
    camera(g)
    seq = []
    for col in range(320):
        ray_setup(g, col)
        ray_dda(g)
        raw = 63 - g.TEX_X if (g.HIT_SIDE == 0 and g.RAY_DIR_X < 0) else g.TEX_X
        seq.append(((g.MAP_X, g.MAP_Y, g.HIT_SIDE), raw))
    face = seq[160][0]
    run = [r for f, r in seq if f == face]
    assert run[0] > run[-1]
    say("   (sanity: without the flip a west-facing wall cell runs %d -> %d, i.e. mirrored)" % (run[0], run[-1]))


def verify_move(hdr, cells, quick):
    say("== MOVE ==")
    rng = random.Random(99)
    frames_total = 150_000 if quick else 600_000
    g = Globals()
    level_init(g, hdr, cells)
    camera(g)
    assert box_clear(g, g.POS_X, g.POS_Y)
    keys, hit = {}, {}
    names = ["UP", "DOWN", "LEFT", "RIGHT", "W", "S", "A", "D"]
    targets = [i for i, c in enumerate(cells) if c in (5, 6)]
    held = {}
    minx = miny = 1 << 40
    maxx = maxy = 0
    resets = mined_events = gate_events = same_cell = 0
    for f in range(frames_total):
        if f % 400 == 0:
            # teleport to an empty cell next to a crystal or the gate, facing it, for coverage
            t = rng.choice(targets if g.GATE_OPEN == 0 else [i for i in targets if cells[i] == 6])
            tx, ty = t % 24, t // 24
            opts = [(tx + dx, ty + dy, a) for dx, dy, a in ((1, 0, 512), (-1, 0, 0), (0, 1, 768), (0, -1, 256))
                    if g.MAP[(ty + dy) * 24 + tx + dx] == 0]
            if opts:
                nx, ny, a = rng.choice(opts)
                g.POS_X = nx * 65536 + rng.choice((0x8000, 0x4000, 0xC000, 0x8000))
                g.POS_Y = ny * 65536 + rng.choice((0x8000, 0x4000, 0xC000, 0x8000))
                g.ANGLE = a + rng.randrange(-60, 61)
                if not box_clear(g, g.POS_X, g.POS_Y):
                    g.POS_X, g.POS_Y = nx * 65536 + 0x8000, ny * 65536 + 0x8000
        if f % 15 == 0:
            held = {SC[k]: 1 if rng.random() < (0.55 if k in ("UP", "W") else 0.25) else 0 for k in names}
        keys.update(held)
        before_crystals, before_state = g.CRYSTALS, g.STATE
        if (g.POS_Y - R_BOX) >> 16 == (g.POS_Y + R_BOX) >> 16:
            same_cell += 1
        move(g, keys, hit)
        assert box_clear(g, g.POS_X, g.POS_Y), ("box overlaps a wall", f, g.POS_X, g.POS_Y)
        assert g.MAP[(g.POS_Y >> 16) * 24 + (g.POS_X >> 16)] == 0
        assert g.POS_X >= 0x10000 and g.POS_Y >= 0x10000
        assert g.POS_X < 23 * 65536 and g.POS_Y < 23 * 65536
        minx, maxx = min(minx, g.POS_X), max(maxx, g.POS_X)
        miny, maxy = min(miny, g.POS_Y), max(maxy, g.POS_Y)
        mined_events += g.CRYSTALS - before_crystals
        if g.STATE == 2 and before_state != 2:
            gate_events += 1
        if g.STATE == 2 or f % 20000 == 19999 or g.CRYSTALS == 7 and f % 400 == 399:
            level_init(g, hdr, cells)
            g.STATE = 1
            resets += 1
            if rng.random() < 0.5:                  # gate-open variant: all crystals already mined
                g.MAP = [0 if c == 5 else c for c in g.MAP]
                g.CRYSTALS, g.GATE_OPEN = g.CRYSTALS_TOTAL, 1
    say("random walk: %d frames, player box never overlapped a wall cell; centre cell always empty" % frames_total)
    say("  frames where both test cells were the same cell: %d; POS_X range %.3f..%.3f, POS_Y %.3f..%.3f"
        % (same_cell, minx / 65536, maxx / 65536, miny / 65536, maxy / 65536))
    say("  crystals mined in the walk: %d; gate escapes in the walk: %d; level resets %d"
        % (mined_events, gate_events, resets))
    verify_move_scenarios(hdr)


def _scene(cells_dict, pos, angle, total=7, crystals=0, gate_open=0):
    g = Globals()
    m = [0] * 576
    for (x, y), v in cells_dict.items():
        m[y * 24 + x] = v
    for i in range(24):
        for (x, y) in ((i, 0), (i, 23), (0, i), (23, i)):
            m[y * 24 + x] = m[y * 24 + x] or 1
    g.MAP = m
    g.POS_X, g.POS_Y = pos
    g.ANGLE = angle
    g.CRYSTALS_TOTAL, g.CRYSTALS, g.GATE_OPEN = total, crystals, gate_open
    g.STATE = 1
    camera(g)
    return g


def verify_move_scenarios(hdr):
    say("-- MOVE scenarios (corner cases) --")
    up = {SC["UP"]: 1}
    # 1. both test cells identical (player centred in its row), crystal ahead
    g = _scene({(6, 5): 5}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
    move(g, up, {})
    say("1. same cell tested twice, crystal ahead: mined=%d CRYSTALS=%d beeps=%s POS_X=0x%X (not moved: blocked is sticky)"
        % (g.MAP[5 * 24 + 6] == 0, g.CRYSTALS, g.beeps, g.POS_X))
    assert g.MAP[5 * 24 + 6] == 0 and g.CRYSTALS == 1 and g.beeps == [(1356, 6)]
    assert g.POS_X == 5 * 65536 + 0xBF00
    move(g, up, {})
    assert g.POS_X > 5 * 65536 + 0xBF00
    # same scenario with a NON-sticky reading of 'blocked' (only the last test counts)
    g2 = _scene({(6, 5): 5}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
    s = 1
    nx = g2.POS_X + ((g2.DIR_X * SPEED) >> 16)
    c = (nx + R_BOX) >> 16
    last_blocked = False
    for off in (-R_BOX, R_BOX):
        idx = ((g2.POS_Y + off) >> 16) * 24 + c
        last_blocked = g2.MAP[idx] != 0
        if last_blocked:
            touch(g2, idx)
    say("   non-sticky reading would give POS_X %s and a crystal mined in the same frame: AMBIGUOUS wording"
        % ("advanced into the mined cell" if not last_blocked else "unchanged"))
    assert not last_blocked
    # 2. two different crystal cells straddled in one frame
    g = _scene({(6, 5): 5, (6, 6): 5}, (5 * 65536 + 0xBF00, 6 * 65536), 0)
    # centre y = 6.0 exactly: rows (6.0-0.25)>>16 = 5 and (6.0+0.25)>>16 = 6
    move(g, up, {})
    say("2. two crystals straddled: mined both in one frame: CRYSTALS=%d beeps=%s" % (g.CRYSTALS, g.beeps))
    assert g.CRYSTALS == 2
    # 3. seventh crystal opens the gate, in order
    g = _scene({(6, 5): 5}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0, crystals=6)
    move(g, up, {})
    say("3. 7th crystal: GATE_OPEN=%d beeps=%s" % (g.GATE_OPEN, g.beeps))
    assert g.GATE_OPEN == 1 and g.beeps == [(1356, 6), (2712, 30)]
    # 4. gate closed: solid, nothing happens; gate open: STATE=2, and a double TOUCH beeps twice
    g = _scene({(6, 5): 6}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0)
    move(g, up, {})
    assert g.STATE == 1 and g.beeps == [] and g.POS_X == 5 * 65536 + 0xBF00
    g = _scene({(6, 5): 6}, (5 * 65536 + 0xBF00, 5 * 65536 + 0x8000), 0, gate_open=1, crystals=7)
    move(g, up, {})
    say("4. open gate pressed from a cell centre: STATE=%d beeps=%s (two tests hit the same gate cell)"
        % (g.STATE, g.beeps))
    assert g.STATE == 2 and g.beeps == [(1140, 20), (1140, 20)]
    # 5. gate on a corner of the box: touched by the X test and again by the Y test the same frame
    g = _scene({(6, 6): 6}, (5 * 65536 + 0xBF00, 5 * 65536 + 0xBF00), 128, gate_open=1, crystals=7)
    move(g, {SC["UP"]: 1}, {})
    say("5. diagonal approach to an open gate: POS=(0x%X,0x%X) STATE=%d beeps=%s"
        % (g.POS_X, g.POS_Y, g.STATE, g.beeps))
    # 6. sliding along a wall at 45 degrees: both axes move independently
    g = _scene({}, (5 * 65536 + 0x8000, 1 * 65536 + 0x4000), 896)
    start = (g.POS_X, g.POS_Y)
    for _ in range(40):
        move(g, up, {})
        assert box_clear(g, g.POS_X, g.POS_Y)
    say("6. slide north-east against the north wall: from %s to (%d, %d), POS_Y stays at 0x%X"
        % (start, g.POS_X, g.POS_Y, g.POS_Y))
    assert g.POS_Y == 1 * 65536 + 0x4000
    # 7. the minimum distance from a wall is exactly R (0x4000), never nearer
    g = _scene({}, (5 * 65536 + 0x8000, 3 * 65536 + 0x8000), 256)
    for _ in range(600):
        move(g, up, {})
    say("7. walking south into the south wall stops at POS_Y=0x%X (= 23.0 - 0.25 - one step remainder)" % g.POS_Y)
    assert g.POS_Y + R_BOX < 23 * 65536 and g.POS_Y + R_BOX + SPEED >= 23 * 65536
    # 8. M key
    g = _scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
    g.SHOW_MAP = 1
    hit = {SC["M"]: 1}
    move(g, {}, hit)
    assert g.SHOW_MAP == 0 and hit[SC["M"]] == 0
    # 9. angle wrap at 0
    g = _scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 0)
    move(g, {SC["LEFT"]: 1}, {})
    assert g.ANGLE == 1016
    # 10. facing exactly north/south: DIR_X == 0 so dx == 0 and no x test happens
    g = _scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 768)
    assert g.DIR_X == 0
    px = g.POS_X
    move(g, up, {})
    assert g.POS_X == px and g.POS_Y < 5 * 65536 + 0x8000
    # 11. backward step vs forward step differ by the floor of a negative product
    g = _scene({}, (5 * 65536 + 0x8000, 5 * 65536 + 0x8000), 1)
    d_f = (g.DIR_X * SPEED) >> 16
    d_b = (g.DIR_X * -SPEED) >> 16
    say("11. floor asymmetry at angle 1: forward dx=%d, backward dx=%d (|b| = |f|+1 when the product is not a multiple of 65536)"
        % (d_f, d_b))
    assert d_b == -d_f - 1 or d_b == -d_f


def verify_minimap_hud(hdr, cells):
    say("== MINIMAP / HUD ==")
    g = Globals()
    level_init(g, hdr, cells)
    g.GATE_OPEN = 1
    rng = random.Random(5)
    back = bytearray(64000)
    lost_total = 0
    minx = miny = 1 << 30
    maxx = maxy = -1
    for pos in range(4000):
        g.POS_X = rng.randrange(0x10000 + 0x4000, 23 * 65536 - 0x4000 + 1)
        g.POS_Y = rng.randrange(0x10000 + 0x4000, 23 * 65536 - 0x4000 + 1)
        g.ANGLE = rng.randrange(1024)
        camera(g)
        rects = minimap_rects(g)
        lost_total += paint(back, rects)
        for x, y, w, h, c in rects[-2:]:
            minx, maxx, miny, maxy = min(minx, x), max(maxx, x + w - 1), min(miny, y), max(maxy, y + h - 1)
    assert lost_total == 0
    say("MINIMAP: 4000 random player states, no pixel clipped; player dot+pointer span x %d..%d, y %d..%d "
        "(map block x 244..315, y 4..75)" % (minx, maxx, miny, maxy))
    assert 244 <= minx and maxx <= 315 and 4 <= miny and maxy <= 75
    blocks = minimap_rects(g)
    assert all(0 <= x and x + w <= 320 and 0 <= y and y + h <= 200 for x, y, w, h, c in blocks)
    assert max(x + w for x, y, w, h, c in blocks[:576]) == 316 and max(y + h for x, y, w, h, c in blocks[:576]) == 76
    # pointer never hides inside the dot
    for a in range(1024):
        g.ANGLE = a
        camera(g)
        dot, ptr = minimap_rects(g)[-2:]
        inside = dot[0] <= ptr[0] < dot[0] + 2 and dot[1] <= ptr[1] < dot[1] + 2
        assert not inside, a
    say("  pointer pixel is outside the 2x2 dot for all 1024 angles")
    box_map = (244, 4, 72, 72)
    screens = {"play(0/7)": hud_play(_cnt(0, 7, 0)), "play(7/7,gate)": hud_play(_cnt(7, 7, 1)),
               "title": hud_title(), "escaped": hud_escaped()}
    for name, items in screens.items():
        for x, y, scale, colour, s in items:
            bx, by, bw, bh = text_box(x, y, scale, s)
            assert 0 <= bx and bx + bw <= 320 and 0 <= by and by + bh <= 200, (name, s)
            ov = not (bx + bw <= box_map[0] or bx >= box_map[0] + box_map[2] or
                      by + bh <= box_map[1] or by >= box_map[1] + box_map[3])
            on_minimap_screen = name.startswith("play")      # only STATE 1 draws the minimap
            say("   %-15s %-26r at (%3d,%3d) scale %d: x %3d..%3d, y %3d..%3d%s" %
                (name, s, x, y, scale, bx, bx + bw - 1, by, by + bh - 1,
                 "  (overlaps the minimap box, but that screen has no minimap)" if ov else ""))
            assert not (ov and on_minimap_screen)
    # centring claims implied by the numbers
    for (x, y, scale, colour, s) in hud_title() + hud_escaped():
        w = 8 * scale * len(s)
        say("   centre check %-26r left margin %d, right margin %d" % (s, x, 320 - x - w))
    # strings stay within the font's 0..127 range
    for name, items in screens.items():
        for it in items:
            assert all(ord(ch) < 128 for ch in it[4])


def _cnt(c, t, gate):
    g = Globals()
    g.CRYSTALS, g.CRYSTALS_TOTAL, g.GATE_OPEN = c, t, gate
    return g


def verify_render_frame(hdr, cells):
    say("== RENDER_FRAME (full frame, start position, all four cardinal angles) ==")
    g = Globals()
    level_init(g, hdr, cells)
    back = bytearray(64000)
    for ang in (0, 256, 512, 768, 3):
        g.ANGLE = ang
        camera(g)
        render_frame(g, back)
        assert len(back) == 64000
        used = sorted(set(back))
        say("   angle %4d: distinct palette indices %d (min %d max %d)" % (ang, len(used), used[0], used[-1]))


def main():
    quick = "--quick" in sys.argv
    verify_tables()
    verify_camera()
    verify_ranges_exhaustive()
    hdr, cells, stats = verify_rays(quick)
    verify_clamp_issue(hdr, cells)
    verify_tex_direction(hdr, cells)
    verify_move(hdr, cells, quick)
    verify_minimap_hud(hdr, cells)
    verify_render_frame(hdr, cells)
    say("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
