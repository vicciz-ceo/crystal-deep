"""One model function per module entry (DESIGN.md v0.3, section 9).

    fn(m: Machine, regs: dict) -> None

regs = {'eax', 'ebx', 'ecx', 'edx', 'esi', 'edi'} as TESTRUN's CALL sets them: EAX = ESI = b, EBX = ECX = c,
EDX = EDI = 0 (see regs_for()). Each function reads and writes Machine state exactly as section 9 says, with
32-bit wraparound and the signedness the section states. A module that calls another calls that model
function through call(), exactly as the real modules call each other. MAIN is not modelled.

The formulas are those of tools/verify_design.py (doc-faithful for v0.3), restructured to work on a Machine.
"""
import math
import struct

from . import rom
from .machine import M32, ModelError, s32v, u32
from .machine import GLOBAL_ADDR as G
from .machine import layout

T = layout.TABLES
MAP = T["MAP"]
CAMX = T["CAMX"]
SIN = T["SIN"]
SHADE = T["SHADE"]
BACKBUF = T["BACKBUF"]
VGA = T["VGA"]
LEVEL = T["LEVEL"]
TEX = T["TEX"]
SC = layout.SCANCODES

MAPW = 24
R_BOX = 0x4000     # MOVE: half width of the player box
SPEED = 0x0F00     # MOVE: forward step per frame

# ---------------------------------------------------------------------------------------------------
# registry
# ---------------------------------------------------------------------------------------------------

_FUNCS = {}        # (module id, entry name) -> model function
ENTRIES = {}       # entry address -> model function
ENTRY_BY_NAME = {}  # 'M19', 'M10.DRAW_NUM', 'RAY_SETUP', 'TEXT.DRAW_NUM', ... -> entry address


def _model(module_id, entry):
    def deco(fn):
        _FUNCS[(module_id, entry)] = fn
        return fn
    return deco


def regs_for(b=0, c=0):
    """The registers TESTRUN's CALL sets for the command (op 1, a, b, c)."""
    return {"eax": u32(b), "ebx": u32(c), "ecx": u32(c), "edx": 0, "esi": u32(b), "edi": 0}


def call(m, name, b=0, c=0):
    """Call a model function by entry address or name ('M19', 'M10.DRAW_NUM', 'RAY_SETUP', ...) the way
    TESTRUN's CALL does: EAX = ESI = b, EBX = ECX = c."""
    addr = name if isinstance(name, int) else ENTRY_BY_NAME[name]
    ENTRIES[addr](m, regs_for(b, c))


def _eax(regs):
    return regs.get("eax", 0) & M32


# ---------------------------------------------------------------------------------------------------
# SYS (M02)
# ---------------------------------------------------------------------------------------------------

@_model("M02", "PUTC")
def sys_putc(m, regs):
    al = _eax(regs) & 0xFF
    if al == 0xFF:
        raise ModelError("SYS.PUTC(0xFF): the serial port drops byte 0xFF (DESIGN.md section 4)")
    m.serial.append(chr(al))


@_model("M02", "HEX32")
def sys_hex32(m, regs):
    m.serial.append("%08X" % _eax(regs))


@_model("M02", "DUMP")
def sys_dump(m, regs):
    addr, count = regs.get("esi", 0) & M32, regs.get("ecx", 0) & M32
    if count == 0:
        return
    data = m.read(addr, count)
    out = []
    for i, b in enumerate(data):
        out.append("%02X " % b)
        if i % 16 == 15:
            out.append("\n")
    if count % 16 != 0:
        out.append("\n")
    m.serial.append("".join(out))


@_model("M02", "HALT")
def sys_halt(m, regs):
    m.serial.append("\nHALT\n")
    m.halted = True


# ---------------------------------------------------------------------------------------------------
# PRESENT (M03)
# ---------------------------------------------------------------------------------------------------

@_model("M03", "COPY")
def present_copy(m, regs):
    n = T["BACKBUF_SIZE"]
    m.mem[VGA:VGA + n] = m.mem[BACKBUF:BACKBUF + n]


@_model("M03", "PACE_INIT")
def present_pace_init(m, regs):
    m.mark_unknown_global("PACE_LAST", "PIT count when PACE_INIT / WAIT_TICK last read it (real time)")


@_model("M03", "WAIT_TICK")
def present_wait_tick(m, regs):
    m.mark_unknown_global("PACE_LAST", "PIT count when PACE_INIT / WAIT_TICK last read it (real time)")


# ---------------------------------------------------------------------------------------------------
# INPUT (M04)
# ---------------------------------------------------------------------------------------------------

@_model("M04", "INPUT")
def input_poll(m, regs):
    keys, hit = G["KEYS"], G["KEYS_HIT"]
    for _ in range(64):
        if not m.keys:
            break
        code = m.keys.popleft() & 0xFF
        if code == 0xE0:
            continue
        if code & 0x80:
            m.mem[keys + (code & 0x7F)] = 0
        else:
            if m.mem[keys + code] == 0:
                m.mem[hit + code] = 1
            m.mem[keys + code] = 1


# ---------------------------------------------------------------------------------------------------
# PALETTE (M05), MATH (M06), SHADE (M07)
# ---------------------------------------------------------------------------------------------------

HUE_BASE = [(52, 52, 56), (58, 22, 14), (48, 32, 16), (20, 48, 18),
            (20, 60, 63), (44, 20, 60), (14, 18, 34), (63, 52, 16)]


def palette_table():
    """DAC values (6-bit) for colours 0..255: channel = floor(base * shade / 31)."""
    return [[b * (c & 31) // 31 for b in HUE_BASE[c >> 5]] for c in range(256)]


@_model("M05", "PALETTE")
def palette(m, regs):
    m.dac = palette_table()


_sin_cache = []


def sin_table():
    """SIN[i] = round(sin(2*pi*i/1024) * 65536); fistp rounds to nearest even, as Python's round does."""
    if not _sin_cache:
        _sin_cache.extend(round(math.sin(2 * math.pi * i / 1024) * 65536) for i in range(1024))
    return _sin_cache


def camx_table():
    """CAMX[c] = floor(c * 2048 / 5) - 65536."""
    return [c * 2048 // 5 - 65536 for c in range(320)]


@_model("M06", "MATH")
def math_fill(m, regs):
    m.write(SIN, struct.pack("<1024i", *sin_table()))
    m.write(CAMX, struct.pack("<320i", *camx_table()))


_shade_cache = []


def shade_table():
    """SHADE[l * 256 + c] = (c & 0xE0) | max(0, (c & 31) - l)."""
    if not _shade_cache:
        _shade_cache.append(bytes((c & 0xE0) | max(0, (c & 31) - l) for l in range(32) for c in range(256)))
    return _shade_cache[0]


@_model("M07", "SHADE")
def shade_fill(m, regs):
    m.write(SHADE, shade_table())


# ---------------------------------------------------------------------------------------------------
# textures M11..M17, BACKGROUND (M18)
# ---------------------------------------------------------------------------------------------------

def _noise(u, v):
    return (u * 7 + v * 13 + ((u * v) >> 3)) & 7


def _stone_mortar(u, v):
    return (v & 15) == 0 or ((u + (v & 16)) & 31) == 0


def texel(n, u, v):
    """Texture n (1-7), texel (u, v)."""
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


_tex_cache = {}


def texture_bytes(n):
    """The 4,096 texels of texture n, texel (u, v) at v * 64 + u."""
    if n not in _tex_cache:
        _tex_cache[n] = bytes(texel(n, u, v) for v in range(64) for u in range(64))
    return _tex_cache[n]


def _texture_model(n, module_id):
    @_model(module_id, "FILL")
    def fill(m, regs):
        m.write(T["TEX_ADDR"][n], texture_bytes(n))
    fill.__name__ = "texture_%d" % n
    return fill


for _n, _id in zip(range(1, 8), ("M11", "M12", "M13", "M14", "M15", "M16", "M17")):
    _texture_model(_n, _id)


def background_row(y):
    """BACKGROUND: colour of every pixel in row y."""
    return 196 + ((99 - y) >> 3) if y < 100 else 3 + ((y - 100) >> 3)


@_model("M18", "BACKGROUND")
def background(m, regs):
    for y in range(200):
        a = BACKBUF + y * 320
        m.mem[a:a + 320] = bytes([background_row(y)]) * 320


# ---------------------------------------------------------------------------------------------------
# drawing helpers; GLYPH (M08), RECT (M09), TEXT (M10)
# ---------------------------------------------------------------------------------------------------

def _fill_back(m, x, y, w, h, color):
    """Fill a w x h block at (x, y) in BACKBUF, clipped to the 320 x 200 screen (signed compares)."""
    x0, x1 = max(x, 0), min(x + w, 320)
    y0, y1 = max(y, 0), min(y + h, 200)
    if x0 >= x1 or y0 >= y1:
        return
    row = bytes([color & 0xFF]) * (x1 - x0)
    for yy in range(y0, y1):
        a = BACKBUF + yy * 320 + x0
        m.mem[a:a + x1 - x0] = row


@_model("M08", "DRAW_CHAR")
def glyph_draw_char(m, regs):
    code = _eax(regs)
    if code > 127:
        raise ModelError("GLYPH.DRAW_CHAR(%d): character codes are 0-127" % code)
    s = m.gs("DRAW_SCALE")
    x, y = m.gs("DRAW_X"), m.gs("DRAW_Y")
    color = m.g("DRAW_COLOR")
    font = m.g("FONT_PTR") + code * 8
    for r in range(8):
        bits = m.r8(font + r)
        for k in range(8):
            if bits & (0x80 >> k):
                _fill_back(m, x + k * s, y + r * s, s, s, color)
    m.setg("DRAW_X", x + 8 * s)


@_model("M09", "FILL_RECT")
def rect_fill_rect(m, regs):
    _fill_back(m, m.gs("DRAW_X"), m.gs("DRAW_Y"), m.gs("RECT_W"), m.gs("RECT_H"), m.g("DRAW_COLOR"))


def _draw_bytes(m, data):
    for b in data:
        call(m, "M08.DRAW_CHAR", b)


@_model("M10", "DRAW_STR")
def text_draw_str(m, regs):
    a = m.g("TXT_PTR")
    out = bytearray()
    while True:
        b = m.r8(a + len(out))
        if b == 0:
            break
        out.append(b)
    _draw_bytes(m, out)
    m.mark_unknown_global("TXT_PTR", "TEXT leaves TXT_PTR as it likes (unchanged or advanced)")


@_model("M10", "DRAW_NUM")
def text_draw_num(m, regs):
    _draw_bytes(m, str(_eax(regs)).encode("ascii"))
    m.mark_unknown_global("TXT_PTR", "TEXT leaves TXT_PTR as it likes (it may point DRAW_STR at a digit buffer)")


# ---------------------------------------------------------------------------------------------------
# LEVEL_INIT (M26), CAMERA (M23)
# ---------------------------------------------------------------------------------------------------

@_model("M26", "LEVEL_INIT")
def level_init(m, regs):
    m.write(MAP, m.read(LEVEL + 16, MAPW * MAPW))
    m.setg("POS_X", m.r32(LEVEL))
    m.setg("POS_Y", m.r32(LEVEL + 4))
    m.setg("ANGLE", m.r32(LEVEL + 8))
    m.setg("CRYSTALS_TOTAL", m.r32(LEVEL + 12))
    m.setg("CRYSTALS", 0)
    m.setg("GATE_OPEN", 0)
    m.setg("SHOW_MAP", 1)


@_model("M23", "CAMERA")
def camera(m, regs):
    ang = m.g("ANGLE") & 1023
    m.setg("ANGLE", ang)
    dir_x = m.s32(SIN + 4 * ((ang + 256) & 1023))
    dir_y = m.s32(SIN + 4 * ang)
    m.setg("DIR_X", dir_x)
    m.setg("DIR_Y", dir_y)
    # the products fit in 32 bits (section 9); a 32-bit imul truncates, so does the model
    m.setg("PLANE_X", s32v(s32v(-dir_y) * 21627) >> 15)
    m.setg("PLANE_Y", s32v(dir_x * 21627) >> 15)


# ---------------------------------------------------------------------------------------------------
# RAY_SETUP (M19), RAY_DDA (M20), COLUMN_DRAW (M21), RENDER_FRAME (M22)
# ---------------------------------------------------------------------------------------------------

def _axis_setup(pos, ray_dir):
    """The shared X / Y routine: returns (DELTA, STEP, SIDE), all as unsigned 32-bit values."""
    a = abs(ray_dir)
    delta = 0x7FFFFFFF if a < 16 else (1 << 32) // a          # EDX:EAX = 1:0 divided by a, unsigned
    frac = pos & 0xFFFF
    if ray_dir < 0:
        step, side = M32, (frac * delta) >> 16                  # STEP = -1; unsigned 64-bit product
    else:
        step, side = 1, ((0x10000 - frac) * delta) >> 16
    if a < 16:
        side = 0x7FFFFFFF                                       # axis-parallel ray: never steps along this axis
    return delta, step, u32(side)


@_model("M19", "RAY_SETUP")
def ray_setup(m, regs):
    col = m.g("COL")
    cam = m.s32(CAMX + 4 * col)
    rdx = s32v(m.gs("DIR_X") + ((m.gs("PLANE_X") * cam) >> 16))       # signed 64-bit product, low 32 bits
    rdy = s32v(m.gs("DIR_Y") + ((m.gs("PLANE_Y") * cam) >> 16))
    m.setg("RAY_DIR_X", rdx)
    m.setg("RAY_DIR_Y", rdy)
    px, py = m.g("POS_X"), m.g("POS_Y")
    for axis, pos, rd in (("X", px, rdx), ("Y", py, rdy)):
        delta, step, side = _axis_setup(pos, rd)
        m.setg("DELTA_" + axis, delta)
        m.setg("STEP_" + axis, step)
        m.setg("SIDE_" + axis, side)
    m.setg("MAP_X", s32v(px) >> 16)
    m.setg("MAP_Y", s32v(py) >> 16)


@_model("M20", "RAY_DDA")
def ray_dda(m, regs):
    side_x, side_y = m.g("SIDE_X"), m.g("SIDE_Y")
    delta_x, delta_y = m.g("DELTA_X"), m.g("DELTA_Y")
    step_x, step_y = m.g("STEP_X"), m.g("STEP_Y")
    map_x, map_y = m.g("MAP_X"), m.g("MAP_Y")
    hit_side = m.g("HIT_SIDE")
    hit_cell = 1
    mem = m.mem
    for _ in range(64):
        if side_x < side_y:                                     # unsigned compare
            side_x = u32(side_x + delta_x)
            map_x = u32(map_x + step_x)
            hit_side = 0
        else:
            side_y = u32(side_y + delta_y)
            map_y = u32(map_y + step_y)
            hit_side = 1
        if map_x > 23 or map_y > 23:                            # unsigned: negative values count too
            hit_cell = 1
            break
        v = mem[MAP + map_y * MAPW + map_x]
        if v != 0:
            hit_cell = v
            break
    else:
        hit_cell = 1
    perp = u32(side_x - delta_x) if hit_side == 0 else u32(side_y - delta_y)
    if perp < 0x400:
        perp = 0x400
    line_h = 0x00C80000 // perp or 1
    if hit_side == 0:
        rd, pos = m.gs("RAY_DIR_Y"), m.g("POS_Y")
    else:
        rd, pos = m.gs("RAY_DIR_X"), m.g("POS_X")
    # signed 64-bit product; signed or unsigned perp gives the same W & 0xFFFF (the products differ by rd * 2^32), so
    # PERP_DIST >= 2^31 is unobservable in TEX_X
    w = u32(pos + ((s32v(perp) * rd) >> 16))
    tex_x = (w & 0xFFFF) >> 10
    rdx, rdy = m.gs("RAY_DIR_X"), m.gs("RAY_DIR_Y")
    if (hit_side == 0 and rdx < 0) or (hit_side == 1 and rdy > 0):
        tex_x = 63 - tex_x
    m.setg("SIDE_X", side_x)
    m.setg("SIDE_Y", side_y)
    m.setg("MAP_X", map_x)
    m.setg("MAP_Y", map_y)
    m.setg("HIT_SIDE", hit_side)
    m.setg("HIT_CELL", hit_cell)
    m.setg("PERP_DIST", perp)
    m.setg("LINE_H", line_h)
    m.setg("TEX_X", tex_x)


@_model("M21", "COLUMN_DRAW")
def column_draw(m, regs):
    hit_cell, hit_side = m.g("HIT_CELL"), m.g("HIT_SIDE")
    t = 7 if (hit_cell == 6 and m.g("GATE_OPEN") == 1) else hit_cell
    base = TEX + t * 0x1000                   # TEX = 0x30000: texture t at 0x30000 + t * 0x1000
    level = min(20, m.g("PERP_DIST") >> 15)
    if t in (5, 7):
        level >>= 1
    if hit_side == 1:
        level += 3
    line_h = m.g("LINE_H")
    if line_h == 0:
        raise ModelError("COLUMN_DRAW with LINE_H = 0 (DESIGN.md guarantees LINE_H >= 1; the real code divides by it)")
    top = s32v(100 - (line_h >> 1))
    bottom = s32v(top + line_h)
    y0, y1 = max(0, top), min(200, bottom)
    step = 0x400000 // line_h
    texpos = u32((y0 - top) * step)
    col, tex_x = m.g("COL"), m.g("TEX_X")
    mem = m.mem
    shade = SHADE + level * 256
    try:
        for y in range(y0, y1):
            v = (texpos >> 16) & 63
            mem[BACKBUF + y * 320 + col] = mem[shade + mem[base + v * 64 + tex_x]]
            texpos = (texpos + step) & M32
    except IndexError:
        raise ModelError("COLUMN_DRAW read or wrote outside the modelled memory") from None


@_model("M22", "RENDER_FRAME")
def render_frame(m, regs):
    call(m, "M18")
    for col in range(320):
        m.setg("COL", col)
        call(m, "M19")
        call(m, "M20")
        call(m, "M21")
    m.mark_unknown_global("COL", "RENDER_FRAME leaves COL at 319 or 320, whatever its loop ends with")


# ---------------------------------------------------------------------------------------------------
# SOUND (M31), MINE (M25), MOVE (M24)
# ---------------------------------------------------------------------------------------------------

@_model("M31", "BEEP")
def sound_beep(m, regs):
    m.sound.append(("on", _eax(regs) & 0xFFFF))
    m.setg("SOUND_LEFT", regs.get("ebx", 0))


@_model("M31", "TICK")
def sound_tick(m, regs):
    left = m.g("SOUND_LEFT")
    if left >= 0x80000000:
        raise ModelError("TICK with SOUND_LEFT = 0x%X: a frame count of 2^31 or more is out of spec (a signed and an unsigned "
                         "compare of 'SOUND_LEFT > 0' differ there; the card says SOUND_LEFT is a small non-negative count)" % left)
    if left > 0:
        left -= 1
        m.setg("SOUND_LEFT", left)
        if left == 0:
            m.sound.append(("off",))


@_model("M25", "TOUCH")
def mine_touch(m, regs):
    index = _eax(regs)
    addr = u32(MAP + index)
    v = m.r8(addr)
    if v == 5:
        m.w8(addr, 0)
        m.setg("CRYSTALS", m.g("CRYSTALS") + 1)
        call(m, "M31.BEEP", 1356, 6)
        if m.g("CRYSTALS") == m.g("CRYSTALS_TOTAL"):
            m.setg("GATE_OPEN", 1)
            call(m, "M31.BEEP", 2712, 30)
    elif v == 6 and m.g("GATE_OPEN") == 1:
        m.setg("STATE", 2)
        call(m, "M31.BEEP", 1140, 20)


def _held(m, *codes):
    return any(m.key_down(c) for c in codes)


def _step_axis(m, x_axis, d):
    """Steps 3 / 4 of MOVE for one axis (d != 0)."""
    along, across = ("POS_X", "POS_Y") if x_axis else ("POS_Y", "POS_X")
    s = 1 if d > 0 else -1
    n = s32v(m.gs(along) + d)
    c = s32v(n + s * R_BOX) >> 16
    blocked = False
    for off in (-R_BOX, R_BOX):
        o = s32v(m.gs(across) + off) >> 16
        index = (o * MAPW + c) if x_axis else (c * MAPW + o)
        if m.r8(u32(MAP + index)) != 0:           # read at this moment
            blocked = True                        # never cleared within the step
            call(m, "M25", index)
    if not blocked:
        m.setg(along, n)


@_model("M24", "MOVE")
def move(m, regs):
    ang = m.gs("ANGLE")
    if _held(m, SC["Left"], SC["A"]):
        ang -= 8
    if _held(m, SC["Right"], SC["D"]):
        ang += 8
    m.setg("ANGLE", ang)
    call(m, "M23")
    sp = 0
    if _held(m, SC["Up"], SC["W"]):
        sp += SPEED
    if _held(m, SC["Down"], SC["S"]):
        sp -= SPEED
    dx = s32v(m.gs("DIR_X") * sp) >> 16
    dy = s32v(m.gs("DIR_Y") * sp) >> 16
    if dx != 0:
        _step_axis(m, True, dx)
    if dy != 0:
        _step_axis(m, False, dy)
    if m.key_hit(SC["M"]):
        m.set_key(SC["M"], m.key_down(SC["M"]), hit=0)
        m.setg("SHOW_MAP", 1 - m.g("SHOW_MAP"))


# ---------------------------------------------------------------------------------------------------
# MINIMAP (M27), HUD_PLAY (M28), HUD_TITLE (M29), HUD_ESCAPED (M30)
# ---------------------------------------------------------------------------------------------------

@_model("M27", "MINIMAP")
def minimap(m, regs):
    if m.g("SHOW_MAP") == 0:
        return
    gate_open = m.g("GATE_OPEN") == 1
    for y in range(24):
        for x in range(24):
            v = m.r8(MAP + y * MAPW + x)
            if v == 0:
                c = 3
            elif v <= 4:
                c = 16
            elif v == 5:
                c = 159
            elif v == 6:
                c = 191 if gate_open else 176
            else:
                raise ModelError("MINIMAP: map byte %d at (%d, %d) is outside 0-6" % (v, x, y))
            _fill_back(m, 244 + 3 * x, 4 + 3 * y, 3, 3, c)
    px, py = m.gs("POS_X"), m.gs("POS_Y")
    dx, dy = m.gs("DIR_X"), m.gs("DIR_Y")
    x0 = 244 + (s32v(3 * px) >> 16) - 1
    y0 = 4 + (s32v(3 * py) >> 16) - 1
    _fill_back(m, x0, y0, 2, 2, 255)
    _fill_back(m, x0 + 1 + (s32v(3 * dx + 0x8000) >> 16), y0 + 1 + (s32v(3 * dy + 0x8000) >> 16), 1, 1, 255)
    why = "MINIMAP may draw through RECT, which leaves its last rectangle in these globals"
    for name in ("DRAW_X", "DRAW_Y", "DRAW_COLOR", "RECT_W", "RECT_H"):
        m.mark_unknown_global(name, why)


def _text_at(m, x, y, scale, color):
    m.setg("DRAW_X", x)
    m.setg("DRAW_Y", y)
    m.setg("DRAW_SCALE", scale)
    m.setg("DRAW_COLOR", color)
    # the HUD strings live inside the HUD module at an address the model does not know
    m.mark_unknown_global("TXT_PTR", "the HUD modules point TXT_PTR at a string inside their own slot")


def _pen_unknown(m):
    """DESIGN.md pins what a HUD draws, where and in what colour, but not the order of its strings or the pen it leaves:
    the final DRAW_X, DRAW_Y, DRAW_COLOR and DRAW_SCALE are not compared (the pixels are)."""
    for name in ("DRAW_X", "DRAW_Y", "DRAW_COLOR", "DRAW_SCALE"):
        m.mark_unknown_global(name, "a HUD module does not pin the pen it leaves behind")


@_model("M28", "HUD_PLAY")
def hud_play(m, regs):
    _text_at(m, 4, 190, 1, 255)
    _draw_bytes(m, b"CRYSTALS ")
    call(m, "M10.DRAW_NUM", m.g("CRYSTALS"))
    _draw_bytes(m, b"/")
    call(m, "M10.DRAW_NUM", m.g("CRYSTALS_TOTAL"))
    if m.g("GATE_OPEN") == 1:
        _text_at(m, 4, 180, 1, 191)
        _draw_bytes(m, b"THE GATE IS OPEN")
    _pen_unknown(m)


@_model("M29", "HUD_TITLE")
def hud_title(m, regs):
    _text_at(m, 16, 40, 3, 159)
    _draw_bytes(m, b"CRYSTAL DEEP")
    _text_at(m, 116, 120, 1, 255)
    _draw_bytes(m, b"PRESS ENTER")
    _text_at(m, 68, 140, 1, 16)
    _draw_bytes(m, b"ARROWS OR WASD, M = MAP")
    _pen_unknown(m)


@_model("M30", "HUD_ESCAPED")
def hud_escaped(m, regs):
    _text_at(m, 64, 60, 2, 191)
    _draw_bytes(m, b"YOU ESCAPED!")
    _text_at(m, 116, 120, 1, 255)
    _draw_bytes(m, b"PRESS ENTER")
    _pen_unknown(m)


# ---------------------------------------------------------------------------------------------------
# registration: ENTRIES (address -> function) and ENTRY_BY_NAME
# ---------------------------------------------------------------------------------------------------

def _register():
    for mod in layout.MODULES:
        entries = mod["entries"]
        for e in entries:
            fn = _FUNCS.get((mod["id"], e["name"]))
            if fn is None:
                continue
            addr = mod["slot"] + e["offset"]
            ENTRIES[addr] = fn
            names = ["%s.%s" % (mod["id"], e["name"]), "%s.%s" % (mod["name"], e["name"])]
            if len(entries) == 1:
                names += [mod["id"], mod["name"]]
            for n in names:
                ENTRY_BY_NAME[n] = addr
    unused = set(_FUNCS) - {(mod["id"], e["name"]) for mod in layout.MODULES for e in mod["entries"]}
    assert not unused, "model functions without a layout entry: %s" % sorted(unused)


_register()
