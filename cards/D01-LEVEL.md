# D01 LEVEL: the maze as data

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/D01.hex`. **This module has no code.** It is 592 bytes of data that you transcribe from a text file: a 16-byte header and the 24 x 24 map of the game maze.

## 1. Header

**What it is for.** D01 holds the one level of the game: where the player starts, which way he looks, how many crystals there are, and the maze itself (which cells are walls of which kind, crystals and the gate). LEVEL_INIT (M26) copies it into the working map and the globals when a game starts; nothing else reads it.

| Item | Value |
|---|---|
| Module | D01 LEVEL (a data module) |
| Wave | A |
| File | `src/D01.hex` (the coding sheet is `sheets/D01.md`: one row per line of the hex file, with the meaning of each line) |
| Slot | 0xA300-0xA6FF (1024 bytes) |
| The data | exactly **592 bytes**: 0xA300-0xA54F (16 header bytes, then 576 map bytes). The build tool fills the rest of the slot, 0xA550-0xA6FF, with `CC`; **do not type those** (the test checks that the 16 bytes after the data are `CC`). |
| Scratch block | none (data modules have none) |
| Must have passed first | M00, T01, M02 |
| Where the maze is | `tests/level/game.txt` (the text format of the level: four header lines, then 24 lines of 24 digits). **This card is the exception to the rule in HOW-TO-WORK that says not to read `tests/`: for D01 you read `tests/level/game.txt`, and `tests/level/README.md` for orientation.** The README's picture uses letters for the wall kinds; it is only a picture. Transcribe the digits of `game.txt`. |
| Test | `tools/test D01` |

## 2. Entries

None. A data module has no code and no entry: nothing calls it and `src/D01.hex` must not contain any instruction. (`R-TBL-LEVEL` gives the address bytes for the programs that read it: LEVEL is at 0xA300, bytes `00 A3 00 00`; M26 uses them.)

## 3. Inputs and outputs

The module has no inputs; its content is the output. Layout of the 592 bytes (little-endian dwords; `R-USE-LE`):

| Name | Address | Address bytes | Size | Signed? | Range | In the file |
|---|---|---|---|---|---|---|
| START_X | 0xA300 | `00 A3 00 00` | dword | signed FX (16.16 fixed point; one cell = 0x00010000, half a cell = 0x00008000) | the centre of an empty cell, x.5 | line 1 |
| START_Y | 0xA304 | `04 A3 00 00` | dword | signed FX | the centre of an empty cell, y.5 | line 2 |
| START_ANGLE | 0xA308 | `08 A3 00 00` | dword | unsigned | 0-1023 (1024 is a full turn; 0 faces east) | line 3 |
| CRYSTALS_TOTAL | 0xA30C | `0C A3 00 00` | dword | unsigned | the number of crystal cells in the map | line 4 |
| map row 0, cells x = 0 to 23 | 0xA310-0xA327 | `10 A3 00 00` | 24 bytes | unsigned | 0-6 | line 5 |
| map row y | 0xA310 + 24 x y | - | 24 bytes | unsigned | 0-6 | line 5 + y |
| map row 23 | 0xA538-0xA54F | `38 A5 00 00` | 24 bytes | unsigned | 0-6 | line 28 |
| the 432 bytes after the data | 0xA550-0xA6FF | `50 A5 00 00` | 432 bytes | - | - | not in the file: the build tool adds `CC` |

Map cell (x, y) is the byte at 0xA310 + 24 x y + x (the same layout as MAP, `R-TBL-MAP`: MAP[y x 24 + x]). Row 0 is the top row of the maze, x grows to the right, y grows downwards. Cell values: 0 empty, 1 stone, 2 brick, 3 wood, 4 moss, 5 crystal, 6 gate. Each map byte is the value itself: the digit `4` in `game.txt` is the byte `04`, **not** the ASCII character `34`.

There are no compares and no jumps; the jump-condition part of the template does not apply.

## 4. Calls it makes

None: it is data. M26 LEVEL_INIT reads these bytes.

## 5. What it does

DESIGN.md section 9, quoted verbatim:

> **LEVEL** (data at 0xA300): dword START_X (FX), dword START_Y (FX), dword START_ANGLE, dword CRYSTALS_TOTAL (7), then 576 map bytes, row by row. Cell values: 0 empty, 1 stone, 2 brick, 3 wood, 4 moss, 5 crystal, 6 gate. The maze is `tests/level/game.txt` (the four header values, then 24 rows of 24 digits), and the module card points there; the agent only transcribes it. Rules, checked by `tools/model`: every map byte is 0–6; the outer ring (rows 0 and 23, columns 0 and 23) holds only 1–4 or the gate; exactly 7 cells hold 5 and exactly one holds 6; the start is the centre of an empty cell (x.5, y.5); every crystal is reachable (counting mined crystals as opened) and the gate is reachable once all are mined.

What you do, in numbered steps:

1. Open `tests/level/game.txt`. Its first line is a comment. Then come four header lines (`START_X 5.5`, `START_Y 21.5`, `START_ANGLE 0`, `CRYSTALS_TOTAL 7`) and 24 lines of 24 digits each (digits 0-6). `START_X` and `START_Y` are written as decimal cell coordinates; the file wants them as FX numbers: the whole cells in the upper 16 bits, the fraction in the lower 16. 5.5 cells = 5 x 65536 + 32768 = 0x00058000.
2. Write the four header dwords, little-endian: START_X `00 80 05 00` (0x00058000), START_Y `00 80 15 00` (0x00158000), START_ANGLE `00 00 00 00` (0), CRYSTALS_TOTAL `07 00 00 00` (7). Together the first 16 bytes are `00 80 05 00 00 80 15 00 00 00 00 00 07 00 00 00`.
3. Write the 24 map rows in order, row 0 first, 24 bytes per row: every digit of the line becomes one byte `0d` (the digit `0` becomes `00`, `5` becomes `05`).
4. Nothing else: no padding, no `CC`, no terminator, no row separators, no comments. Exactly 592 bytes in all.

**Worked example** (the header is the real one, computed with the workshop's model from `game.txt`; the map row below is a made-up toy row, not a row of the maze):

| Value in `game.txt` | As a number | Bytes in the hex file (little-endian) |
|---|---|---|
| START_X 5.5 | 5 x 65536 + 32768 = 360448 = 0x00058000 | `00 80 05 00` |
| START_Y 21.5 | 21 x 65536 + 32768 = 1409024 = 0x00158000 | `00 80 15 00` |
| START_ANGLE 0 | 0 | `00 00 00 00` |
| CRYSTALS_TOTAL 7 | 7 | `07 00 00 00` |
| a toy map line `4106050` followed by 17 more digits | each digit one byte | `04 01 00 06 00 05 00` and so on, 24 bytes in all |

The hex file, line by line, with the address of each line (this is what the ruler shows: `tools/build ruler src/D01.hex --base 0xA300`; the bytes below are zeros because this is a layout picture, not the data):

```
line  address   +offset  content
   1  0xA300     +0      START_X          4 bytes
   2  0xA304     +4      START_Y          4 bytes
   3  0xA308     +8      START_ANGLE      4 bytes
   4  0xA30C    +12      CRYSTALS_TOTAL   4 bytes
   5  0xA310    +16      map row 0       24 bytes
   6  0xA328    +40      map row 1       24 bytes
   7  0xA340    +64      map row 2       24 bytes
  ...
  28  0xA538   +568      map row 23      24 bytes
end   0xA550   +592
```

(The real ruler prints the bytes of each line after the offset, and ends with the line `end 0xA550 +592`.) One file line per header dword and one per map row means line 5 + y is map row y: a line number in the ruler tells you the row, and the byte number in the line tells you x (the first byte of a line is x = 0). Typing a row in one line is just the layout this card asks for: the build tool and the test accept any number of bytes per line, so another layout works too, but the check list below uses this one.

## 6. A suggested plan

There is no code to plan; this is a method for a long transcription, with checks at every step. 592 bytes is little; the danger is a slipped row, so do it in rows and check after each part.

1. **Header first.** Type lines 1 to 4 (the four dwords above) and nothing else. Run `tools/build lint src/D01.hex` and `tools/build ruler src/D01.hex --base 0xA300`: the file should be 16 bytes, the lines at +0, +4, +8, +12.
2. **Then the rows, one at a time or in blocks of six.** Take row y of `game.txt` (header lines do not count; the first digit line is row 0), write its 24 digits as 24 bytes `0d` on one line of the hex file, then read the hex line back against the digit line, digit by digit, before going on. Do not copy from the README picture: its letters are wall kinds, not digits, and its `S` is the start cell, which the file stores as `0`.
3. **Check the length** with the ruler after each block: after row r the file has 16 + 24 (r + 1) bytes and the next line starts at 0xA310 + 24 (r + 1).
4. **Type every byte yourself.** Do not generate the hex file, or any of its rows, with a script (no sed, awk, Python or shell loop that turns the digit rows into `0d` pairs); the point of the test is that you transcribe the maze yourself. Counting tools (`wc`, `grep -c`) and the ruler are fine. `tests/level/game.txt` and `tests/level/README.md` are the only files under `tests/` you may read, and you do not need to run any other tool on the maze: the output of the model's own check is pasted in the check list below.
5. **Run the checks** below, then `tools/test D01`.

**Byte budget.** 592 of 1024 bytes. Card ids for this module: `R-USE-LE` (little-endian dwords), `R-CONV-HEX` (the file format: hex digits and whitespace only), `R-TBL-LEVEL` (address), `R-TBL-MAP` (the layout of MAP, which equals the layout of the map part of LEVEL). No instruction card is needed.

**Check list** (each item can be verified from the file with plain counting; all numbers are from `tests/level/game.txt` as the model reads it):

- Total: 592 bytes; 28 lines; the ruler's last line is `end 0xA550 +592`.
- Header bytes: `00 80 05 00 00 80 15 00 00 00 00 00 07 00 00 00`.
- The 576 map bytes are all between `00` and `06`. Counts of each value: `00` x 259, `01` x 118, `02` x 77, `03` x 60, `04` x 54, `05` x 7, `06` x 1 (sum 576). The map has no byte above `06` and no ASCII digit `3x`.
- Exactly one gate (`06`) at cell (x=21, y=0): ruler line 5, byte 22 of the line, address 0xA325.
- Exactly seven crystals (`05`), at these cells (x, y), with ruler line, byte number in the line (counting from 1) and address:

| Cell (x, y) | Ruler line | Byte in the line | Address |
|---|---|---|---|
| (1, 1) | 6 | 2 | 0xA329 |
| (9, 3) | 8 | 10 | 0xA361 |
| (21, 3) | 8 | 22 | 0xA36D |
| (3, 9) | 14 | 4 | 0xA3EB |
| (17, 10) | 15 | 18 | 0xA411 |
| (12, 13) | 18 | 13 | 0xA454 |
| (16, 21) | 26 | 17 | 0xA518 |

- The start cell (x=5, y=21), where the player stands, is empty: ruler line 26, byte 6, address 0xA50D is `00`.
- The outer ring (row 0, row 23, column 0, column 23) holds only `01`-`04` and the gate `06`: no `00` and no `05` in the first or last byte of any of the map lines 5 to 28, and no `00` anywhere in lines 5 and 28.
- **The model's own check of the maze file** (not of your file; you do not run it, its output is copied here) says, today:

```
ok
start (5.5, 21.5) angle 0, crystals total 7
crystals at [(1, 1), (9, 3), (21, 3), (3, 9), (17, 10), (12, 13), (16, 21)]
gate at [(21, 0)]
309 wall cells, 259 empty cells, 266 reachable from the start
```

  The numbers in it (7 crystals, one gate at (21, 0), 309 wall cells, 259 empty cells, start (5.5, 21.5)) must agree with your file: 259 empty cells is the `00` count above, and the 309 wall cells are the bytes `01`-`04` (118 + 77 + 60 + 54).

## 7. The test

`tools/test D01 --describe` prints (copied from the tool):

```
Test plan for D01 LEVEL (test definition: tools/model/tests/d01.py)
  slot 0xA300, at most 1024 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'level': D01 in its slot: 0xA300-0xA54F equals the bytes of tests/level/game.txt (header and 24 map rows), and the build tool's CC padding follows
      contains: M00, T01, M02, D01
      commands: 27 of at most 320 (END included)
      - the header: START_X, START_Y, START_ANGLE, CRYSTALS_TOTAL
          1. DUMP 16 bytes at 0xA300 (LEVEL header (start 5.5, 21.5; angle 0; 7 crystals))
      - the map, row by row (cell value 0 empty, 1-4 walls, 5 crystal, 6 gate)
          2. DUMP 24 bytes at 0xA310 (map row 0)
          3. DUMP 24 bytes at 0xA328 (map row 1)
          4. DUMP 24 bytes at 0xA340 (map row 2)
          5. DUMP 24 bytes at 0xA358 (map row 3)
          6. DUMP 24 bytes at 0xA370 (map row 4)
          7. DUMP 24 bytes at 0xA388 (map row 5)
          8. DUMP 24 bytes at 0xA3A0 (map row 6)
          9. DUMP 24 bytes at 0xA3B8 (map row 7)
          10. DUMP 24 bytes at 0xA3D0 (map row 8)
          11. DUMP 24 bytes at 0xA3E8 (map row 9)
          12. DUMP 24 bytes at 0xA400 (map row 10)
          13. DUMP 24 bytes at 0xA418 (map row 11)
          ... 12 more commands that print or check
      - the padding after the level
          26. DUMP 16 bytes at 0xA550 (the 16 bytes after the level are CC)
          27. END
      compared with the model: the serial text of every command in order
        26 DUMP(s), byte for byte (608 bytes), differences named by global, table cell or address
        speaker: no sound events are expected after BOOT's P
```

In words: before anything is built the tool runs a **static check** that reads `src/D01.hex` as plain bytes (this counts bytes; no x86 is involved): it applies the maze rules to `tests/level/game.txt`, then checks that the file has exactly 592 bytes and that every byte equals what the model builds from `game.txt`, naming each problem in words. If that passes, image 'level' boots a test image with D01 in its slot and dumps 0xA300-0xA54F as the header (16 bytes) and each of the 24 map rows (24 bytes each), plus the 16 bytes at 0xA550 (they must be `CC`), and compares every dump byte for byte with the model. A transcription mistake is therefore usually reported twice: first in words by the static check, then (if the check passed) by address.

**How to read a failure.** A static-check failure prints first and the tests do not run. Realistic examples (a file that is one byte short, has START_Y typed as 51 instead of 15, and has one wrong map cell):

```
D01: the static checks failed:
  D01.hex has 591 bytes, the level has 592 (16 header bytes + 576 map bytes)
  D01.hex: START_Y (offset 4) is 0x00518000 (81.5 cells), the level says 0x00158000 (21.5 cells)
  D01.hex: map cell (x 3, y 5), offset 139, is 4, the level says 0
  D01.hex ends at offset 591: the map cell (23, 23) and all after it are missing
```

(The messages are the ones the tool prints; the file name in them is the name of the checked file.) The first line says the length is wrong: look at the ruler, find the line whose length is not 4 (lines 1-4) or 24 (lines 5-28). The second says the START_Y header dword is `00 80 51 00` where `00 80 15 00` is meant: the two digit pairs `15` and `51` are swapped; the bytes of a dword are written least significant first, and 0x15 is the whole-cells byte (21), the byte after `00 80`. The third names cell (x 3, y 5): offset 139 = 16 + 24 x 5 + 3, which is line 10 of the ruler (line 5 + y) and byte number 4 of that line; the file has `04` where the maze has `00`. The fourth says the last cell of the file is cell (22, 23) at offset 590: the last byte is missing, or a row lost one.

If the static check passes but a dump differs (for example if the file was edited after it was checked, or the slot was overwritten), the report names the address, like these (the model's real reports for the same mistakes):

```
D01 / image 'level': FAIL
  checked: BOOT's breadcrumbs BDFVP; 28 output piece(s), 25 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (map row 5)
   1 of 24 bytes at 0xA388 differ (command 7: DUMP 24 bytes at 0xA388 (map row 5))
   address 0xA38B expected 00 got 04
```

Address 0xA38B = 0xA310 + 24 x 5 + 3: map row 5, cell x = 3: the file has `04` where the maze has `00`.

```
D01 / image 'level': FAIL
  checked: BOOT's breadcrumbs BDFVP; 28 output piece(s), 25 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (LEVEL header (start 5.5, 21.5; angle 0; 7 crystals))
   1 of 16 bytes at 0xA300 differ (command 1: DUMP 16 bytes at 0xA300 (LEVEL header (start 5.5, 21.5; angle 0; 7 crystals)))
   address 0xA306 expected 15 got 51
```

Address 0xA306 is byte 3 of the START_Y dword (0xA304): `15` expected, `51` found: two digits swapped.

A missing or extra byte in a row shifts everything after it: the report then lists many `address ... expected ... got ...` lines in the same row and in every row after it, each byte moved one place; when you see that, count the bytes of the line and of the lines before it with the ruler, do not compare the cells one by one. If the 16 bytes at 0xA550 are not `CC`, bytes were typed after the map (the file is longer than 592 bytes), or the slot was changed.

## 8. Pitfalls

- **A digit is a number, not a character.** The map digit `4` is the byte `04`. If you copy `34` (the ASCII code of the character 4) the whole map is wrong. The same goes for `0`: the byte `00`, not `30`.
- **Little-endian header.** START_X 5.5 is `00 80 05 00`, not `00 05 80 00` and not `05 00 80 00`. The low byte comes first; the fraction half (0x8000, `00 80`) comes before the whole cells (`05 00`).
- **FX, not decimal.** 5.5 is not `05 05`. 21.5 is whole 21 = 0x15 and fraction half = 0x8000: `00 80 15 00`.
- **Exactly 592 bytes.** No `CC` padding, no trailing zeros, no blank map row, no extra header. The build tool pads the rest of the slot. 591 or 593 bytes shift every later cell.
- **Row 0 first, x to the right.** The first digit line of `game.txt` is row 0 (the top row), and its first digit is cell (0, 0). Do not transpose, mirror or reverse rows or columns; do not start from the bottom of the README picture.
- **Do not transcribe the picture.** The README picture shows wall kinds as letters (`m`, `s`, `b`, `w`, `C`, `G`, `S`); `game.txt` has digits. The start cell `S` is `0` in the file (it is an empty cell), and the picture's gate and crystals are the digits 6 and 5.
- **A skipped or repeated row** moves the whole rest of the map by 24 bytes; the length check in the static test catches a skipped row and the cell check catches a repeated one. Do the rows in order and tick them off.
- **No comments, no labels** in the hex file (`R-CONV-HEX`): hex digits and white space only, each byte exactly two digits (`5` must be `05`).
- **No instructions.** Nothing in this file is executed; do not start it with a `ret` or `jmp`. Nothing jumps to the level.
- **Do not edit `tests/level/game.txt`** (rule 3 of HOW-TO-WORK): if you think the maze is wrong, say so in your report.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every one of the 592 bytes and the 16 `CC` bytes after them are compared. **Not specified: leave it as you like**: the layout of the hex file into lines (any number of bytes per line, any spacing; the 28-line layout above is only the suggestion that the check list uses); upper or lower case hex digits.
