#!/usr/bin/env python3
"""Level text format and the LEVEL rules (DESIGN.md section 9, D01 LEVEL).

Text format (blank lines and lines starting with # are ignored):

    START_X 12.5
    START_Y 20.5
    START_ANGLE 768
    CRYSTALS_TOTAL 7
    111111111111111111111111        (24 lines of 24 digits)
    ...

Digits: 0 empty, 1 stone, 2 brick, 3 wood, 4 moss, 5 crystal, 6 gate. START_X and START_Y are decimal numbers
(cells; stored as 16.16 fixed point) or 0x-prefixed raw fixed-point values.

Command line:   python3 tools/model/level.py check FILE [--hex]
"""
import random
import struct
import sys
from fractions import Fraction

W = H = 24
CELLS = W * H
HEADER_KEYS = ("START_X", "START_Y", "START_ANGLE", "CRYSTALS_TOTAL")
GATE = 6
CRYSTAL = 5
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1))


class LevelParseError(ValueError):
    pass


class Level:
    """start_x, start_y: 16.16 fixed point; start_angle, crystals_total: integers; cells: 576 ints (y * 24 + x)."""

    def __init__(self, start_x, start_y, start_angle, crystals_total, cells):
        self.start_x = start_x
        self.start_y = start_y
        self.start_angle = start_angle
        self.crystals_total = crystals_total
        self.cells = list(cells)

    def __eq__(self, other):
        return isinstance(other, Level) and self.as_tuple() == other.as_tuple()

    def __repr__(self):
        return "Level(start=(%s, %s), angle=%d, total=%d)" % (
            _fx_text(self.start_x), _fx_text(self.start_y), self.start_angle, self.crystals_total)

    def as_tuple(self):
        return (self.start_x, self.start_y, self.start_angle, self.crystals_total, tuple(self.cells))

    def cell(self, x, y):
        return self.cells[y * W + x]

    def rows(self):
        return ["".join(str(self.cells[y * W + x]) for x in range(W)) for y in range(H)]

    def to_text(self):
        head = ["START_X %s" % _fx_text(self.start_x), "START_Y %s" % _fx_text(self.start_y),
                "START_ANGLE %d" % self.start_angle, "CRYSTALS_TOTAL %d" % self.crystals_total]
        return "\n".join(head + self.rows()) + "\n"


def _fx_text(v):
    """FX value as a decimal text that parses back exactly (a 16.16 value has at most 16 fraction digits)."""
    v = v - (1 << 32) if v >= 1 << 31 else v
    f = Fraction(v, 65536)
    if f.denominator == 1:
        return str(f.numerator)
    digits = 0
    d = f.denominator
    while d > 1:
        d //= 2
        digits += 1
    return _exact_decimal(f, digits)


def _exact_decimal(f, digits):
    scaled = f * 10 ** digits                      # an integer, since the denominator is 2^digits
    n = scaled.numerator // scaled.denominator
    sign = "-" if n < 0 else ""
    n = abs(n)
    text = str(n).rjust(digits + 1, "0")
    return sign + text[:-digits] + "." + text[-digits:].rstrip("0")


def _parse_fx(text, key):
    t = text.strip()
    try:
        if t.lower().startswith("0x"):
            return int(t, 16) & 0xFFFFFFFF
        f = Fraction(t) * 65536
    except (ValueError, ZeroDivisionError):
        raise LevelParseError("%s: %r is not a number" % (key, text)) from None
    if f.denominator != 1:
        raise LevelParseError("%s: %s is not a multiple of 1/65536" % (key, text))
    return f.numerator & 0xFFFFFFFF


def parse_level(text):
    """Parse the level text format into a Level. Raises LevelParseError on a malformed file.

    Digits 7-9 are accepted here so that check_level can report them as rule violations."""
    header = {}
    rows = []
    for no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line[0].isdigit():
            if header.keys() != set(HEADER_KEYS):
                raise LevelParseError("line %d: map row before all four header lines" % no)
            if len(line) != W or not line.isdigit() or not line.isascii():
                raise LevelParseError("line %d: a map row is exactly 24 digits, got %r" % (no, line))
            rows.append(line)
            continue
        if rows:
            raise LevelParseError("line %d: header line after map rows" % no)
        parts = line.split()
        if len(parts) != 2 or parts[0] not in HEADER_KEYS:
            raise LevelParseError("line %d: expected one of %s and a value, got %r" % (no, ", ".join(HEADER_KEYS), line))
        if parts[0] in header:
            raise LevelParseError("line %d: %s appears twice" % (no, parts[0]))
        if parts[0] in ("START_X", "START_Y"):
            header[parts[0]] = _parse_fx(parts[1], parts[0])
        else:
            try:
                header[parts[0]] = int(parts[1], 0)
            except ValueError:
                raise LevelParseError("line %d: %s needs a whole number" % (no, parts[0])) from None
    missing = [k for k in HEADER_KEYS if k not in header]
    if missing:
        raise LevelParseError("missing header line(s): %s" % ", ".join(missing))
    if len(rows) != H:
        raise LevelParseError("expected 24 map rows, got %d" % len(rows))
    cells = [int(ch) for row in rows for ch in row]
    return Level(header["START_X"], header["START_Y"], header["START_ANGLE"], header["CRYSTALS_TOTAL"], cells)


def level_bytes(level):
    """The 592 bytes of D01: four little-endian dwords START_X, START_Y, START_ANGLE, CRYSTALS_TOTAL, then
    the 576 map bytes row by row."""
    if len(level.cells) != CELLS:
        raise ValueError("a level has 576 cells, this one has %d" % len(level.cells))
    head = struct.pack("<IIII", level.start_x & 0xFFFFFFFF, level.start_y & 0xFFFFFFFF,
                       level.start_angle & 0xFFFFFFFF, level.crystals_total & 0xFFFFFFFF)
    return head + bytes(level.cells)


def reachable(level):
    """Set of (x, y) cells reached from the start by 4-neighbour moves through 0 and 5 cells
    (crystals count as open). Empty if the start is not an empty cell inside the map."""
    sx, sy = level.start_x >> 16, level.start_y >> 16
    if not (0 <= sx < W and 0 <= sy < H) or level.cells[sy * W + sx] != 0:
        return set()
    seen, todo = {(sx, sy)}, [(sx, sy)]
    while todo:
        x, y = todo.pop()
        for dx, dy in NEIGHBOURS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < W and 0 <= ny < H and (nx, ny) not in seen and level.cells[ny * W + nx] in (0, CRYSTAL):
                seen.add((nx, ny))
                todo.append((nx, ny))
    return seen


def check_level(level):
    """Every rule of DESIGN.md section 9 LEVEL. Returns a list of problems in words (empty = valid)."""
    cells = level.cells
    if len(cells) != CELLS:
        return ["the map has %d cells instead of 576" % len(cells)]
    bad = []
    outside = sorted({c for c in cells if not 0 <= c <= 6})
    if outside:
        bad.append("map bytes must be 0-6, found %s" % ", ".join(str(c) for c in outside))
    ring = [(x, y) for y in range(H) for x in range(W) if x in (0, W - 1) or y in (0, H - 1)]
    for x, y in ring:
        if cells[y * W + x] not in (1, 2, 3, 4, 6):
            bad.append("outer ring cell (%d, %d) holds %d: the ring holds only 1-4 or the gate" % (x, y, cells[y * W + x]))
    n5, n6 = cells.count(CRYSTAL), cells.count(GATE)
    if n5 != 7:
        bad.append("exactly 7 cells must hold 5 (crystal), found %d" % n5)
    if n6 != 1:
        bad.append("exactly 1 cell must hold 6 (gate), found %d" % n6)
    if level.crystals_total != 7:
        bad.append("CRYSTALS_TOTAL must be 7, it is %d" % level.crystals_total)
    sx, sy = level.start_x >> 16, level.start_y >> 16
    start_ok = True
    if level.start_x & 0xFFFF != 0x8000 or level.start_y & 0xFFFF != 0x8000:
        bad.append("the start (%s, %s) is not the centre of a cell (x.5, y.5)" % (_fx_text(level.start_x), _fx_text(level.start_y)))
        start_ok = False
    if not (1 <= sx <= W - 2 and 1 <= sy <= H - 2):
        bad.append("the start cell (%d, %d) is on the outer ring or outside the map" % (sx, sy))
        start_ok = False
    elif cells[sy * W + sx] != 0:
        bad.append("the start cell (%d, %d) is not empty (it holds %d)" % (sx, sy, cells[sy * W + sx]))
        start_ok = False
    if start_ok:
        seen = reachable(level)
        for y in range(H):
            for x in range(W):
                v = cells[y * W + x]
                if v == CRYSTAL and (x, y) not in seen:
                    bad.append("crystal (%d, %d) is not reachable from the start" % (x, y))
                elif v == GATE and not any((x + dx, y + dy) in seen for dx, dy in NEIGHBOURS):
                    bad.append("the gate (%d, %d) is not next to a reachable cell" % (x, y))
    return bad


def test_level(seed):
    """A small valid level for tests, unlike any game level: a maze of k x k rooms (k = 5..9) in the north-west
    corner, solid rock elsewhere, a random start cell and facing, the gate on the west or north wall."""
    rng = random.Random(seed)
    k = 5 + rng.randrange(5)
    lim = 2 * k - 1                        # the maze occupies cells 1..lim in x and y
    m = [[0] * W for _ in range(H)]
    tex = seed % 4
    for y in range(H):
        for x in range(W):
            m[y][x] = 1 + (x // 4 + y // 4 + tex) % 4       # rock everywhere, texture by region
    for y in range(1, lim + 1, 2):                          # rooms
        for x in range(1, lim + 1, 2):
            m[y][x] = 0
    seen = {(1, 1)}
    stack = [(1, 1)]
    while stack:                                            # depth-first search carves the passages
        x, y = stack[-1]
        nb = [(x + dx, y + dy) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))
              if 1 <= x + dx <= lim and 1 <= y + dy <= lim and (x + dx, y + dy) not in seen]
        if not nb:
            stack.pop()
            continue
        nx, ny = rng.choice(nb)
        m[(y + ny) // 2][(x + nx) // 2] = 0
        seen.add((nx, ny))
        stack.append((nx, ny))
    for _ in range(k):                                      # a few loops
        x, y = rng.randrange(2, lim), rng.randrange(2, lim)
        if (x + y) % 2 == 1:
            m[y][x] = 0
    cand = [(x, y) for y in range(2, lim) for x in range(2, lim) if m[y][x] != 0 and
            ((m[y][x - 1] == 0 and m[y][x + 1] == 0) or (m[y - 1][x] == 0 and m[y + 1][x] == 0))]
    rng.shuffle(cand)
    for x, y in cand[:7]:
        m[y][x] = CRYSTAL
    odd = [i for i in range(1, lim + 1, 2)]
    if rng.random() < 0.5:
        m[rng.choice(odd)][0] = GATE
    else:
        m[0][rng.choice(odd)] = GATE
    sx, sy = rng.choice(odd), rng.choice(odd)
    cells = [m[y][x] for y in range(H) for x in range(W)]
    return Level((sx << 16) + 0x8000, (sy << 16) + 0x8000, rng.randrange(1024), 7, cells)


def _summary(level):
    crystals = [(i % W, i // W) for i, c in enumerate(level.cells) if c == CRYSTAL]
    gate = [(i % W, i // W) for i, c in enumerate(level.cells) if c == GATE]
    walls = sum(1 for c in level.cells if 1 <= c <= 4)
    return ["start (%s, %s) angle %d, crystals total %d" % (_fx_text(level.start_x), _fx_text(level.start_y),
                                                            level.start_angle, level.crystals_total),
            "crystals at %s" % (crystals,), "gate at %s" % (gate,),
            "%d wall cells, %d empty cells, %d reachable from the start" % (
                walls, level.cells.count(0), len(reachable(level)))]


def hex_lines(data, per_line=16):
    return ["".join(" %02X" % b for b in data[i:i + per_line])[1:] for i in range(0, len(data), per_line)]


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    flags = [a for a in argv if a.startswith("--")]
    if len(args) != 2 or args[0] != "check" or any(f != "--hex" for f in flags):
        print("usage: level.py check FILE [--hex]")
        return 2
    try:
        with open(args[1], "r", encoding="utf-8") as f:
            level = parse_level(f.read())
    except (OSError, LevelParseError) as e:
        print("%s: %s" % (args[1], e))
        return 1
    problems = check_level(level)
    if problems:
        for p in problems:
            print("%s: %s" % (args[1], p))
        return 1
    print("ok")
    for line in _summary(level):
        print(line)
    if "--hex" in flags:
        data = level_bytes(level)
        print("%d bytes:" % len(data))
        print("\n".join(hex_lines(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
