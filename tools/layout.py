#!/usr/bin/env python3
"""Crystal Deep: the single source of truth for addresses (DESIGN.md sections 7, 8, 9).

Python:  import layout            (tools/ must be on sys.path)
Node:    python3 tools/layout.py --json   prints everything as JSON.
"""
import json
import sys

BASE = 0x7C00
IMAGE_SIZE = 18432
FILL = 0xCC
GAME_END = 0xA700          # the game image uses BASE .. GAME_END-1 (0x7C00-0xA6FF)

FIXTURE = 0xA700
FIXTURE_SIZE = 2304
DESCRIPTOR = 0xB000
DESCRIPTOR_SIZE = 5120     # 320 commands of 16 bytes
DESCRIPTOR_COMMANDS = 320

AREAS = {
    "FIXTURE": {"addr": FIXTURE, "size": FIXTURE_SIZE},
    "DESCRIPTOR": {"addr": DESCRIPTOR, "size": DESCRIPTOR_SIZE},
}

# id, name, slot, max_size, entries [(name, offset, registers in)], wave
_M = []


def _add(id_, name, slot, size, entries, wave):
    _M.append({"id": id_, "name": name, "slot": slot, "max_size": size,
               "entries": [{"name": n, "offset": o, "registers": r} for (n, o, r) in entries],
               "wave": wave, "file": "src/%s.hex" % id_})


def _tex(i, id_, name, slot):
    _add(id_, name, slot, 256, [("FILL", 0, "")], "A")


_add("M00", "BOOT", 0x7C00, 512, [], "0")
_add("T01", "TESTRUN", 0x7E00, 1024, [("RUN", 0, "")], "0")
_add("M02", "SYS", 0x8200, 256, [("PUTC", 0, "AL"), ("HEX32", 8, "EAX"),
     ("DUMP", 16, "ESI = address, ECX = count"), ("HALT", 24, "")], "0")
_add("M03", "PRESENT", 0x8300, 256, [("COPY", 0, ""), ("PACE_INIT", 8, ""), ("WAIT_TICK", 16, "")], "A")
_add("M04", "INPUT", 0x8400, 256, [("INPUT", 0, "")], "A")
_add("M05", "PALETTE", 0x8500, 256, [("PALETTE", 0, "")], "A")
_add("M06", "MATH", 0x8600, 256, [("MATH", 0, "")], "A")
_add("M07", "SHADE", 0x8700, 256, [("SHADE", 0, "")], "A")
_add("M08", "GLYPH", 0x8800, 256, [("DRAW_CHAR", 0, "EAX = character 0-127")], "A")
_add("M09", "RECT", 0x8900, 256, [("FILL_RECT", 0, "")], "A")
_add("M10", "TEXT", 0x8A00, 256, [("DRAW_STR", 0, ""), ("DRAW_NUM", 8, "EAX")], "B")
_tex(1, "M11", "TEX_STONE", 0x8B00)
_tex(2, "M12", "TEX_BRICK", 0x8C00)
_tex(3, "M13", "TEX_WOOD", 0x8D00)
_tex(4, "M14", "TEX_MOSS", 0x8E00)
_tex(5, "M15", "TEX_CRYSTAL", 0x8F00)
_tex(6, "M16", "TEX_GATE", 0x9000)
_tex(7, "M17", "TEX_GATE_OPEN", 0x9100)
_add("M18", "BACKGROUND", 0x9200, 256, [("BACKGROUND", 0, "")], "A")
_add("M19", "RAY_SETUP", 0x9300, 256, [("RAY_SETUP", 0, "")], "B")
_add("M20", "RAY_DDA", 0x9400, 512, [("RAY_DDA", 0, "")], "B")
_add("M21", "COLUMN_DRAW", 0x9600, 512, [("COLUMN_DRAW", 0, "")], "B")
_add("M22", "RENDER_FRAME", 0x9800, 256, [("RENDER_FRAME", 0, "")], "C")
_add("M23", "CAMERA", 0x9900, 256, [("CAMERA", 0, "")], "B")
_add("M24", "MOVE", 0x9A00, 512, [("MOVE", 0, "")], "C")
_add("M25", "MINE", 0x9C00, 256, [("TOUCH", 0, "EAX = cell index")], "B")
_add("M26", "LEVEL_INIT", 0x9D00, 256, [("LEVEL_INIT", 0, "")], "A")
_add("M27", "MINIMAP", 0x9E00, 256, [("MINIMAP", 0, "")], "B")
_add("M28", "HUD_PLAY", 0x9F00, 256, [("HUD_PLAY", 0, "")], "C")
_add("M29", "HUD_TITLE", 0xA000, 256, [("HUD_TITLE", 0, "")], "C")
_add("M30", "HUD_ESCAPED", 0xA100, 256, [("HUD_ESCAPED", 0, "")], "C")
_add("M31", "SOUND", 0xA200, 256, [("BEEP", 0, "EAX = PIT divisor, EBX = frames"), ("TICK", 8, "")], "A")
_add("D01", "LEVEL", 0xA300, 1024, [], "A")
_add("M01", "MAIN", 0x7E00, 1024, [("MAIN", 0, "")], "D")
MODULES = _M
MODULE_BY_ID = {m["id"]: m for m in MODULES}
# T01 and M01 share the slot at 0x7E00 and never appear in the same image.
GAME_MODULES = [m for m in MODULES if m["id"] != "T01"]

GLOBALS = [
    ("FONT_PTR", 0x1000, 4, "linear address of the BIOS 8x8 font"),
    ("FRAME", 0x1004, 4, "frame counter"),
    ("STATE", 0x1008, 4, "0 = title, 1 = playing, 2 = escaped"),
    ("CRYSTALS", 0x100C, 4, "crystals mined so far"),
    ("CRYSTALS_TOTAL", 0x1010, 4, "crystals in the level"),
    ("GATE_OPEN", 0x1014, 4, "0 or 1"),
    ("SHOW_MAP", 0x1018, 4, "0 or 1"),
    ("SOUND_LEFT", 0x101C, 4, "frames left on the current beep"),
    ("POS_X", 0x1020, 4, "player x, FX (always >= 1.0)"),
    ("POS_Y", 0x1024, 4, "player y, FX"),
    ("ANGLE", 0x1028, 4, "0-1023 (CAMERA masks it back into range)"),
    ("DIR_X", 0x102C, 4, "FX, signed"),
    ("DIR_Y", 0x1030, 4, "FX, signed"),
    ("PLANE_X", 0x1034, 4, "FX, signed: camera plane, 0.66 x right-hand perpendicular of DIR"),
    ("PLANE_Y", 0x1038, 4, "FX, signed"),
    ("PACE_LAST", 0x103C, 4, "low word: PIT count when WAIT_TICK last returned"),
    ("COL", 0x1040, 4, "current screen column, 0-319"),
    ("RAY_DIR_X", 0x1044, 4, "FX, signed"),
    ("RAY_DIR_Y", 0x1048, 4, "FX, signed"),
    ("DELTA_X", 0x104C, 4, "FX, unsigned"),
    ("DELTA_Y", 0x1050, 4, "FX, unsigned"),
    ("SIDE_X", 0x1054, 4, "FX, unsigned"),
    ("SIDE_Y", 0x1058, 4, "FX, unsigned"),
    ("STEP_X", 0x105C, 4, "+1 or -1"),
    ("STEP_Y", 0x1060, 4, "+1 or -1"),
    ("MAP_X", 0x1064, 4, "cell x, signed"),
    ("MAP_Y", 0x1068, 4, "cell y, signed"),
    ("HIT_SIDE", 0x106C, 4, "0 = vertical grid line (east/west face), 1 = horizontal (north/south)"),
    ("HIT_CELL", 0x1070, 4, "cell value that was hit (1-6)"),
    ("PERP_DIST", 0x1074, 4, "FX, unsigned, >= 0x400"),
    ("LINE_H", 0x1078, 4, "wall slice height in pixels, >= 1 (can exceed 200)"),
    ("TEX_X", 0x107C, 4, "texture column 0-63"),
    ("DRAW_X", 0x1080, 4, "left edge for GLYPH, TEXT and RECT, pixels, signed"),
    ("DRAW_Y", 0x1084, 4, "top edge, pixels, signed"),
    ("DRAW_COLOR", 0x1088, 4, "palette index"),
    ("DRAW_SCALE", 0x108C, 4, "1-4"),
    ("TXT_PTR", 0x1090, 4, "address of a 0-terminated ASCII string"),
    ("RECT_W", 0x1094, 4, "rectangle width, pixels"),
    ("RECT_H", 0x1098, 4, "rectangle height, pixels"),
    ("BOOT_DRIVE", 0x109C, 1, "byte: DL as passed by the BIOS"),
    ("KEYS", 0x1100, 128, "1 while the key with that scancode is held"),
    ("KEYS_HIT", 0x1180, 128, "set to 1 when a key goes from released to held; whoever reacts clears it"),
]
GLOBAL_ADDR = {g[0]: g[1] for g in GLOBALS}

TEXTURES = {n: 0x30000 + n * 0x1000 for n in range(1, 8)}
TABLES = {
    "IDT": 0x600, "IDT_SIZE": 256,
    "GLOBALS": 0x1000, "GLOBALS_SIZE": 512,
    "MAP": 0x2000, "MAP_SIZE": 576,
    "CAMX": 0x3000, "CAMX_SIZE": 1280,
    "SIN": 0x4000, "SIN_SIZE": 4096,
    "SHADE": 0x10000, "SHADE_SIZE": 8192,
    "BACKBUF": 0x20000, "BACKBUF_SIZE": 64000,
    "TEX": 0x30000,
    "TEX_ADDR": TEXTURES,
    "VGA": 0xA0000, "VGA_SIZE": 64000,
    "STACK_TOP": 0x9F000,
    "LEVEL": 0xA300,
    "SCRATCH": 0x5000, "SCRATCH_SIZE": 0x800,             # 64 bytes per module Mnn at 0x5000 + 0x40 * nn
    "SCRATCH_TESTRUN": 0x5800, "SCRATCH_TESTRUN_SIZE": 0x100,
    "SCRATCH_FIXTURE": 0x5900, "SCRATCH_FIXTURE_SIZE": 0x700,
}


def scratch(module_id):
    """Address of a module's 64-byte scratch block (DESIGN.md sections 6 and 7)."""
    if module_id == "T01":
        return TABLES["SCRATCH_TESTRUN"]
    if module_id.startswith("M") and module_id[1:].isdigit() and int(module_id[1:]) < 32:
        return TABLES["SCRATCH"] + 0x40 * int(module_id[1:])
    raise ValueError("no scratch block for %s" % module_id)


for _m in MODULES:
    _m["scratch"] = scratch(_m["id"]) if _m["id"] != "D01" else None
SCANCODES = {"Esc": 0x01, "W": 0x11, "A": 0x1E, "S": 0x1F, "D": 0x20, "M": 0x32,
             "Enter": 0x1C, "Space": 0x39, "Up": 0x48, "Down": 0x50, "Left": 0x4B, "Right": 0x4D}


def _check():
    mods = sorted(GAME_MODULES, key=lambda m: m["slot"])
    prev = None
    for m in mods:
        end = m["slot"] + m["max_size"]
        assert BASE <= m["slot"] and end <= GAME_END, "%s lies outside 0x7C00-0xA6FF" % m["id"]
        if prev:
            assert m["slot"] >= prev["slot"] + prev["max_size"], \
                "%s overlaps %s" % (m["id"], prev["id"])
        prev = m
    assert len({m["id"] for m in MODULES}) == len(MODULES)
    assert sum(m["max_size"] for m in GAME_MODULES) == GAME_END - BASE == 11008, "game image size"
    assert MODULE_BY_ID["T01"]["slot"] == MODULE_BY_ID["M01"]["slot"]
    assert MODULE_BY_ID["T01"]["slot"] + MODULE_BY_ID["T01"]["max_size"] <= MODULE_BY_ID["M02"]["slot"]
    assert MODULE_BY_ID["M00"]["max_size"] == 512
    assert FIXTURE == GAME_END and FIXTURE + FIXTURE_SIZE <= DESCRIPTOR
    assert DESCRIPTOR + DESCRIPTOR_SIZE <= BASE + IMAGE_SIZE
    assert DESCRIPTOR_SIZE == DESCRIPTOR_COMMANDS * 16
    assert IMAGE_SIZE == 36 * 512


_check()


def as_dict():
    return {
        "BASE": BASE, "IMAGE_SIZE": IMAGE_SIZE, "FILL": FILL, "GAME_END": GAME_END,
        "AREAS": AREAS, "FIXTURE": FIXTURE, "FIXTURE_SIZE": FIXTURE_SIZE,
        "DESCRIPTOR": DESCRIPTOR, "DESCRIPTOR_SIZE": DESCRIPTOR_SIZE,
        "MODULES": MODULES,
        "GLOBALS": [{"name": n, "addr": a, "size": s, "meaning": t} for (n, a, s, t) in GLOBALS],
        "GLOBAL_ADDR": GLOBAL_ADDR,
        "TABLES": TABLES, "TEXTURES": {str(k): v for k, v in TEXTURES.items()},
        "SCANCODES": SCANCODES,
    }


if __name__ == "__main__":
    if "--json" in sys.argv[1:]:
        json.dump(as_dict(), sys.stdout, indent=1)
        print()
    else:
        print("usage: python3 tools/layout.py --json   (prints the whole layout as JSON)")
        sys.exit(0 if "-h" in sys.argv or "--help" in sys.argv else 2)
