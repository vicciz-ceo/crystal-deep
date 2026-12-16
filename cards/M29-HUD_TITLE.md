# M29 HUD_TITLE

## 1. Header

**What it is for.** HUD_TITLE writes the text of the title screen into BACKBUF: the big name "CRYSTAL DEEP", the line "PRESS ENTER" and the line of key hints. It only sets the pen (position, colour, size) and hands the three strings to TEXT.

| | |
|---|---|
| Wave | C |
| File | `src/M29.hex` |
| Slot | 0xA000 (256 bytes at most; the plan below needs about 221) |
| Scratch block | 0x5740-0x577F, first dword 40 57 00 00 (R-SCR-HUD_TITLE). This module needs none. |
| Must have passed before you start | M00, T01, M02, M08 (GLYPH), M10 (TEXT) |

Read first: `cards/HOW-TO-WORK.md`, `cards/REFERENCE.md`, DESIGN.md sections 3, 6, 8 and the GLYPH, TEXT and HUD parts of section 9.

## 2. Entries

One entry; the code starts at the first byte of the slot. The strings (data) come **after** the code, behind the `ret`.

| Entry | Address | Address bytes | CALL bytes (R-ENT-HUD_TITLE-HUD_TITLE) | Registers in |
|---|---|---|---|---|
| HUD_TITLE (+0) | 0xA000 | 00 A0 00 00 | `BD 00 A0 00 00 FF D5` | none (every input is a global) |

Return with `ret` (R-RET). ESP unchanged, direction flag clear, x87 stack empty.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | What HUD_TITLE does |
|---|---|---|---|---|---|---|
| DRAW_X | 0x1080 | 80 10 00 00 | dword | signed | pixels | **written** (set before every line; TEXT advances it). After the call: not specified |
| DRAW_Y | 0x1084 | 84 10 00 00 | dword | signed | pixels | **written**. After the call: not specified |
| DRAW_COLOR | 0x1088 | 88 10 00 00 | dword | unsigned | palette index | **written**. After the call: not specified |
| DRAW_SCALE | 0x108C | 8C 10 00 00 | dword | unsigned | 1 to 4 | **written** (the test sets it wrong first). After the call: not specified |
| TXT_PTR | 0x1090 | 90 10 00 00 | dword | unsigned | address | **written** (it points into this module's own slot). After the call: not specified |
| RECT_W, RECT_H | 0x1094, 0x1098 | 94 10 00 00 ; 98 10 00 00 | dword | | | **left unchanged**: do not touch them |
| FONT_PTR | 0x1000 | 00 10 00 00 | dword | | | read by GLYPH only |
| BACKBUF | 0x20000 | 00 00 02 00 | 64,000 bytes | | | written by GLYPH (through TEXT); only the glyph pixels change, every other pixel stays |
| every other global | | | | | | left unchanged (the test dumps 0x1004 to 0x109C afterwards). CRYSTALS, GATE_OPEN, STATE and the keys must not change the picture |

**Jump conditions.** None: the module has no compare and no jump. It is straight-line code that ends in `ret`.

## 4. Calls it makes

Every callee may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags (TEXT may also change TXT_PTR). Nothing you hold in a register survives a call; this module needs no value across a call anyway.

| Callee | CALL bytes | Needs set first | What it changes |
|---|---|---|---|
| TEXT.DRAW_STR | `BD 00 8A 00 00 FF D5` | TXT_PTR = address of a 0-terminated string; DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE | draws the string; DRAW_X = just after the last character (each character is 8 * scale pixels wide); TXT_PTR not specified afterwards (set it again before every DRAW_STR) |

DRAW_Y, DRAW_COLOR and DRAW_SCALE stay as set by you; only DRAW_X moves.

## 5. What it does

DESIGN.md section 9, verbatim:

> **HUD_TITLE**: scale 3, colour 159, at (16, 40): `CRYSTAL DEEP`. Scale 1, colour 255, at (116, 120): `PRESS ENTER`. Scale 1, colour 16, at (68, 140): `ARROWS OR WASD, M = MAP`.

and, from the end of the HUD part: "After HUD_PLAY, HUD_TITLE and HUD_ESCAPED, DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR are not specified (their tests compare the pixels); RECT_W and RECT_H are left unchanged. The HUD strings are stored inside each HUD module as ASCII bytes ending in 0."

Values to store (decimal, then little-endian bytes, R-USE-LE):

| Global | Line 1 | Line 2 | Line 3 |
|---|---|---|---|
| DRAW_X | 16 = 10 00 00 00 | 116 = 74 00 00 00 | 68 = 44 00 00 00 |
| DRAW_Y | 40 = 28 00 00 00 | 120 = 78 00 00 00 | 140 = 8C 00 00 00 |
| DRAW_COLOR | 159 = 9F 00 00 00 | 255 = FF 00 00 00 | 16 = 10 00 00 00 |
| DRAW_SCALE | 3 = 03 00 00 00 | 1 = 01 00 00 00 | 1 = 01 00 00 00 |

The strings, as bytes with the 0 terminator (R-STR-4, R-STR-5, R-STR-6). They are data: type them as given.

| String | Bytes |
|---|---|
| `CRYSTAL DEEP` (12 characters) | 43 52 59 53 54 41 4C 20 44 45 45 50 00 |
| `PRESS ENTER` (11 characters) | 50 52 45 53 53 20 45 4E 54 45 52 00 |
| `ARROWS OR WASD, M = MAP` (23 characters) | 41 52 52 4F 57 53 20 4F 52 20 57 41 53 44 2C 20 4D 20 3D 20 4D 41 50 00 |

Numbered steps:

1. DRAW_X = 16, DRAW_Y = 40, DRAW_COLOR = 159, DRAW_SCALE = 3 (all four, every time: the caller's values are arbitrary).
2. TXT_PTR = the address of the string `CRYSTAL DEEP`; call DRAW_STR.
3. DRAW_X = 116, DRAW_Y = 120, DRAW_COLOR = 255, DRAW_SCALE = 1 (all four, every time: the caller's values are arbitrary).
4. TXT_PTR = the address of the string `PRESS ENTER`; call DRAW_STR.
5. DRAW_X = 68, DRAW_Y = 140, DRAW_COLOR = 16, DRAW_SCALE = 1 (all four, every time: the caller's values are arbitrary).
6. TXT_PTR = the address of the string `ARROWS OR WASD, M = MAP`; call DRAW_STR.
7. Return.

**Worked example** (from `tools/model`, the background filled with colour 0x55 = 85, the globals starting with a wrong pen):

| After line | DRAW_X (end of the line) | Pixels drawn | Bounding box |
|---|---|---|---|
| 1 `CRYSTAL DEEP`, scale 3 (24 pixels per character) | 16 + 12 * 24 = 304 | 2646 of colour 159 | x 16 to 300, y 40 to 60 |
| 2 `PRESS ENTER`, scale 1 | 116 + 11 * 8 = 204 | 287 of colour 255 | x 116 to 202, y 120 to 126 |
| 3 `ARROWS OR WASD, M = MAP`, scale 1 | 68 + 23 * 8 = 252 | 499 of colour 16 | x 68 to 250, y 140 to 147 |

The whole drawing lies in x 16 to 300, y 40 to 147; every other pixel keeps its colour. (The comma of line 3 reaches down to row 147.) The test calls the module twice on the same picture: the second call draws the same pixels again, so nothing changes.

## 6. A suggested plan

No value has to survive a call, so there is no register plan and no scratch use: every instruction group below uses an immediate.

Order of the code (data after the `ret`):

| Part | What | Bytes |
|---|---|---|
| 1 | four `mov dword [global], imm32` (R-ABS-MOV-IMM32): DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE of line 1 | 40 |
| 2 | `mov dword [TXT_PTR], <address of string 1>` (R-ABS-MOV-IMM32); CALL DRAW_STR | 10 + 7 |
| 3 | four `mov dword [global], imm32` (R-ABS-MOV-IMM32): DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE of line 2 | 40 |
| 4 | `mov dword [TXT_PTR], <address of string 2>` (R-ABS-MOV-IMM32); CALL DRAW_STR | 10 + 7 |
| 5 | four `mov dword [global], imm32` (R-ABS-MOV-IMM32): DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE of line 3 | 40 |
| 6 | `mov dword [TXT_PTR], <address of string 3>` (R-ABS-MOV-IMM32); CALL DRAW_STR | 10 + 7 |
| 7 | `ret` (R-RET) | 1 |
| data | the 3 strings, one hex line each (section 5) | 49 |

About 221 bytes in all (code 172, data 49); 256 is the limit.

**The string addresses.** A string's address is the slot start plus its ruler offset: with the plan in the table above the code is 172 bytes, so `CRYSTAL DEEP` is at ruler offset +172 = `0xA0AC` (immediate bytes `AC A0 00 00`, R-USE-LE), `PRESS ENTER` follows 13 bytes later at `0xA0B9` (`B9 A0 00 00`) and `ARROWS OR WASD, M = MAP` 12 bytes after that at `0xA0C5` (`C5 A0 00 00`). If your ruler shows other values, your code differs from the plan; the ruler wins. Write the code first with `00 00 00 00` for each string address, put the string lines after the `ret`, run `tools/build ruler src/M29.hex`, and then replace each `00 00 00 00` with the string's ruler address. The code does not change size, so the addresses stay valid. Check each one again in the desk-check.

Card ids you will need: R-ENT-TEXT-DRAW_STR (section 4), R-ABS-MOV-IMM32, R-RET, R-STR-4, R-STR-5, R-STR-6, R-USE-LE, R-JEX.

## 7. The test

`tools/test M29 --describe` (exact output):

```
Test plan for M29 HUD_TITLE (test definition: tools/model/tests/m29.py)
  slot 0xA000, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M08, M10
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'screen': HUD_TITLE drawn from three different wrong pens, sentinels and global values
      contains: M00, T01, M02, M08, M10
      commands: 47 of at most 320 (END included)
      - BOOT left FONT_PTR (TEXT and GLYPH read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
          2. IDPAL (every palette index gets its own colour)
      - case 1: wrong pen 1, sentinel colour 85
          11. CALL M29 HUD_TITLE (b=0x0, c=0x0) - wrong pen 1, sentinel colour 85
          12. BLIT (BACKBUF to the screen)
          13. SYNC 1 (screenshot s01)
          14. DUMP 153 bytes at 0x1004 (globals after: wrong pen 1, sentinel colour 85)
          plus 8 set-up commands (FILL, SET)
      - case 2: wrong pen 2, sentinel colour 1
          28. CALL M29 HUD_TITLE (b=0x0, c=0x0) - wrong pen 2, sentinel colour 1
          29. BLIT (BACKBUF to the screen)
          30. SYNC 2 (screenshot s02)
          31. DUMP 153 bytes at 0x1004 (globals after: wrong pen 2, sentinel colour 1)
          plus 13 set-up commands (FILL, SET)
      - case 3: wrong pen 3, sentinel colour 254
          43. CALL M29 HUD_TITLE (b=0x0, c=0x0) - wrong pen 3, sentinel colour 254
          44. BLIT (BACKBUF to the screen)
          45. SYNC 3 (screenshot s03)
          46. DUMP 153 bytes at 0x1004 (globals after: wrong pen 3, sentinel colour 254)
          47. END
          plus 11 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        4 DUMP(s), byte for byte (463 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        3 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        3 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'pattern': HUD_TITLE over a pattern background, then drawn a second time over its own output
      contains: M00, T01, M02, M08, M10
      fixtures: 320 bytes at 0xA700
      commands: 30 of at most 320 (END included)
      - BOOT left FONT_PTR (TEXT and GLYPH read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
          2. IDPAL (every palette index gets its own colour)
      - case 1: over a pattern
          22. CALL M29 HUD_TITLE (b=0x0, c=0x0) - over a pattern
          23. BLIT (BACKBUF to the screen)
          24. SYNC 1 (screenshot s01)
          25. DUMP 153 bytes at 0x1004 (globals after: over a pattern)
          plus 19 set-up commands (COPY, SET)
      - case 2: the same call again over the first result (nothing may change)
          26. CALL M29 HUD_TITLE (b=0x0, c=0x0) - second call, same frame
          27. BLIT (BACKBUF to the screen)
          28. SYNC 2 (screenshot s02)
          29. DUMP 153 bytes at 0x1004 (globals after the second call)
          30. END
      compared with the model: the serial text of every command in order
        3 DUMP(s), byte for byte (310 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

Each case sets DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W and RECT_H to values that are wrong for the title, fills BACKBUF with a sentinel colour (85, 1 and 254; a pattern of colours 64 to 127 in the `pattern` image), sets other globals (CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, STATE, SHOW_MAP) to different values, calls HUD_TITLE, copies BACKBUF to the screen with IDPAL active and takes a screenshot. The picture must be the model's, pixel for pixel. Then 153 bytes of globals at 0x1004 are dumped: they must be as set, except the pen and TXT_PTR (not compared).

**How to read a failure.** A `preflight:M00` line blames BOOT (the font pointer); a crash or `C!` line blames this module or the TEXT and GLYPH it calls (the report tells you the address). The usual one is a screenshot report, here with the lines cut:

```
M29 / image 'screen': FAIL
  checked: BOOT's breadcrumbs BDFVP; 9 output piece(s), 4 DUMP(s) byte for byte; 2 screenshot(s), every pixel; speaker events in 4 interval(s)
1. SCREENSHOT 's01' (sync 1) DIFFERS from the expected picture
   499 of 64000 pixels differ; bounding box x 68-250, y 140-147
   row 140, x 70-71: expected index 16 got index 85
   row 140, x 76-81: expected index 16 got index 85
   row 140, x 84-89: expected index 16 got index 85
   row 140, x 94-96: expected index 16 got index 85
   row 140, x 100-101: expected index 16 got index 85
   ...
   ... and 173 more spans in 8 rows in all
```

- `expected index 16 got index 85` at rows 140 to 147: the third line is missing and the background (85) shows: the last block was left out, or it ran with a wrong TXT_PTR (an address that was not patched from the ruler).
- `expected index 159 got index 85` over a tall box (rows 40 to 60) means the big title is missing; `expected index 159 got index 255` means it was drawn in the colour of line 2, so DRAW_COLOR was not set for line 1.
- The title at the normal size (8 pixels per character, rows 40 to 46 only): DRAW_SCALE was not set to 3 for line 1; the test starts with 0, 2 and 4.
- A line shifted sideways or lower: one of the numbers is wrong; compare each against the little-endian bytes in section 5 (116 is `74 00 00 00`, 140 is `8C 00 00 00`).
- Line 3 starts right after line 2: DRAW_X was not set again (TEXT left it at 204).
- Garbage characters: a string address is wrong (not patched, or the code changed size after the ruler was read).

## 8. Pitfalls

- **Set all four pen globals before every line.** The test starts the pen at wrong values (scale 0 to 4, strange colours and positions, even DRAW_X near 0xFFFFFFF0) and the caller (MAIN) leaves anything in them.
- **Set TXT_PTR before every DRAW_STR** (TEXT may leave it changed).
- **Do not depend on any other global.** The test sets CRYSTALS, GATE_OPEN, STATE and the others to different values between calls; the picture must not change.
- **Put the data after the `ret`**, never before the first instruction (the slot starts executing at its first byte) and never between code that falls through.
- **Each string ends with a `00` byte.**
- **The TXT_PTR immediates are absolute addresses** (slot start + ruler offset), four bytes little-endian. After any change of size recheck them against the ruler; a TXT_PTR into the code makes TEXT print garbage.
- **Do not touch RECT_W or RECT_H**; do not write any global other than the pen and TXT_PTR.
- **Store the pen with the imm32 form.** The imm8 forms are sign-extended: 159, 255 and 191 would become negative numbers, and the DRAW_X, DRAW_Y values above 127 likewise.
- **No push, no pop**: the stack stays as it was; call only with the ready-made CALL bytes.
- **Three lines: the scale is 3 for line 1 and 1 for lines 2 and 3, and the colour changes every line, so every block sets all four.**

## 9. Not specified

After the call, DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR are not specified: leave them as you like. Every other global must be unchanged (RECT_W and RECT_H included), and the scratch block is yours.
