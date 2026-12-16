# M28 HUD_PLAY

## 1. Header

**What it is for.** HUD_PLAY writes the text overlay of the playing screen into BACKBUF: the crystal counter at the bottom left ("CRYSTALS 3/7") and, once all crystals are mined, the line "THE GATE IS OPEN" above it. It only sets the pen (position, colour, size) and hands the strings and numbers to TEXT, which draws them with GLYPH.

| | |
|---|---|
| Wave | C |
| File | `src/M28.hex` |
| Slot | 0x9F00 to 0x9FFF (256 bytes at most; the plan below needs about 195) |
| Scratch block | 0x5700-0x573F, first dword 00 57 00 00 (R-SCR-HUD_PLAY). This module needs none. |
| Must have passed before you start | M00, T01, M02, M08 (GLYPH), M10 (TEXT) |

Read first: `cards/HOW-TO-WORK.md`, `cards/REFERENCE.md`, DESIGN.md sections 3, 6, 8 and the GLYPH, TEXT and HUD parts of section 9.

## 2. Entries

One entry; the code starts at the first byte of the slot. The strings (data) come **after** the code, behind the `ret`.

| Entry | Address | Address bytes | CALL bytes (R-ENT-HUD_PLAY-HUD_PLAY) | Registers in |
|---|---|---|---|---|
| HUD_PLAY (+0) | 0x9F00 | 00 9F 00 00 | `BD 00 9F 00 00 FF D5` | none (every input is a global) |

Return with `ret` (R-RET). ESP unchanged, direction flag clear, x87 stack empty.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | What HUD_PLAY does |
|---|---|---|---|---|---|---|
| CRYSTALS | 0x100C | 0C 10 00 00 | dword | **unsigned** | 0 to 0xFFFFFFFF (the test goes up to 4294967295) | read (passed to DRAW_NUM in EAX) |
| CRYSTALS_TOTAL | 0x1010 | 10 10 00 00 | dword | unsigned | 0 to 0xFFFFFFFF | read (passed to DRAW_NUM in EAX) |
| GATE_OPEN | 0x1014 | 14 10 00 00 | dword | unsigned | 0 or 1 | read |
| DRAW_X | 0x1080 | 80 10 00 00 | dword | signed | pixels | **written** (set before drawing; TEXT advances it). After the call: not specified |
| DRAW_Y | 0x1084 | 84 10 00 00 | dword | signed | pixels | **written**. After the call: not specified |
| DRAW_COLOR | 0x1088 | 88 10 00 00 | dword | unsigned | palette index | **written**. After the call: not specified |
| DRAW_SCALE | 0x108C | 8C 10 00 00 | dword | unsigned | 1 to 4 | **written** (the test sets it wrong first). After the call: not specified |
| TXT_PTR | 0x1090 | 90 10 00 00 | dword | unsigned | address | **written** (it points into this module's own slot). After the call: not specified |
| RECT_W, RECT_H | 0x1094, 0x1098 | 94 10 00 00 ; 98 10 00 00 | dword | | | **left unchanged**: do not touch them |
| FONT_PTR | 0x1000 | 00 10 00 00 | dword | | | read by GLYPH only |
| BACKBUF | 0x20000 | 00 00 02 00 | 64,000 bytes | | | written by GLYPH (through TEXT); only the glyph pixels change, every other pixel stays |
| every other global | | | | | | left unchanged (the test dumps 0x1004 to 0x109C afterwards) |

**Jump conditions.** One compare: `GATE_OPEN` against 1, then JNE (R-JNE) to skip the second line. GATE_OPEN is 0 or 1, so JE/JNE after `cmp dword [GATE_OPEN], 1` (R-ABS-ALU-IMM8, /7) is exact; no signed or unsigned meaning matters. Do **not** compare CRYSTALS with CRYSTALS_TOTAL: the gate line follows GATE_OPEN only.

## 4. Calls it makes

Every callee may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags (TEXT may also change TXT_PTR). Nothing you hold in a register survives a call, so every value is loaded from its global just before it is used.

| Callee | CALL bytes | Needs set first | What it changes |
|---|---|---|---|
| TEXT.DRAW_STR | `BD 00 8A 00 00 FF D5` | TXT_PTR = address of a 0-terminated string; DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE | draws the string; DRAW_X = just after the last character; TXT_PTR not specified afterwards (so set it again before every DRAW_STR) |
| TEXT.DRAW_NUM | `BD 08 8A 00 00 FF D5` | **EAX = the number** (unsigned); the pen as above | draws it in decimal with no leading zeros ("0" for 0); DRAW_X = just after it |

DRAW_Y, DRAW_COLOR and DRAW_SCALE stay as set; only DRAW_X moves, so the calls chain along the line. (Each character is 8 * scale pixels wide: scale 1 gives 8.)

## 5. What it does

DESIGN.md section 9, verbatim:

> **HUD_PLAY**: scale 1, colour 255, at (4, 190): `CRYSTALS `, then the number CRYSTALS, `/`, the number CRYSTALS_TOTAL. If GATE_OPEN = 1: colour 191 at (4, 180): `THE GATE IS OPEN`.

and, from the end of the HUD part: "After HUD_PLAY, HUD_TITLE and HUD_ESCAPED, DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR are not specified (their tests compare the pixels); RECT_W and RECT_H are left unchanged. The HUD strings are stored inside each HUD module as ASCII bytes ending in 0."

Values to store (decimal, then little-endian bytes, R-USE-LE):

| Global | Line 1 | Line 2 (gate) |
|---|---|---|
| DRAW_X | 4 = 04 00 00 00 | 4 = 04 00 00 00 |
| DRAW_Y | 190 = BE 00 00 00 | 180 = B4 00 00 00 |
| DRAW_COLOR | 255 = FF 00 00 00 | 191 = BF 00 00 00 |
| DRAW_SCALE | 1 = 01 00 00 00 | 1 = 01 00 00 00 |

The strings, as bytes with the 0 terminator (R-STR-1, R-STR-2, R-STR-3). They are data: type them as given.

| String | Bytes |
|---|---|
| `CRYSTALS ` (with the trailing space, 9 characters) | 43 52 59 53 54 41 4C 53 20 00 |
| `/` | 2F 00 |
| `THE GATE IS OPEN` | 54 48 45 20 47 41 54 45 20 49 53 20 4F 50 45 4E 00 |

Numbered steps:

1. DRAW_X = 4, DRAW_Y = 190, DRAW_COLOR = 255, DRAW_SCALE = 1 (all four, every time: the caller's values are arbitrary).
2. TXT_PTR = the address of the string `CRYSTALS `; call DRAW_STR. DRAW_X is now 4 + 9 * 8 = 76.
3. EAX = CRYSTALS; call DRAW_NUM.
4. TXT_PTR = the address of the string `/`; call DRAW_STR.
5. EAX = CRYSTALS_TOTAL; call DRAW_NUM.
6. If GATE_OPEN = 1: DRAW_X = 4, DRAW_Y = 180, DRAW_COLOR = 191, DRAW_SCALE = 1 (set all four again); TXT_PTR = the address of `THE GATE IS OPEN`; call DRAW_STR.
7. Return.

**Worked example** (from `tools/model`; the background is filled with colour 0x55 = 85 and the globals start with a wrong pen). CRYSTALS = 3, CRYSTALS_TOTAL = 7, GATE_OPEN = 0:

| After step | DRAW_X | What is on BACKBUF |
|---|---|---|
| 1 | 4 | nothing yet |
| 2 | 76 | `CRYSTALS ` in colour 255, text row 190 to 196 |
| 3 | 84 | `3` |
| 4 | 92 | `/` |
| 5 | 100 | `7` |
| 6 | | GATE_OPEN = 0: skipped |

All the drawn pixels (258 of them, all colour 255) lie in the box x 4 to 97, y 190 to 196. With CRYSTALS = 7, CRYSTALS_TOTAL = 7 and GATE_OPEN = 1 the box is x 4 to 130, y 180 to 196: 348 pixels of colour 191 (the gate line, `THE GATE IS OPEN`) and 255 pixels of colour 255. With CRYSTALS = 4294967295 (0xFFFFFFFF), CRYSTALS_TOTAL = 1 and GATE_OPEN = 1 the first line is `CRYSTALS 4294967295/1`, ten digits, x 4 to 169. With GATE_OPEN = 1 and CRYSTALS = 5 of 7 the gate line is still drawn.

## 6. A suggested plan

No value has to survive a call, so there is no register plan and no scratch use: every instruction group below loads what it needs from a global or an immediate.

Order of the code (data after the `ret`):

| Part | What | Bytes |
|---|---|---|
| 1 | four `mov dword [global], imm32` (R-ABS-MOV-IMM32): DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE (values above) | 40 |
| 2 | `mov dword [TXT_PTR], <address of "CRYSTALS ">` (R-ABS-MOV-IMM32); CALL DRAW_STR | 10 + 7 |
| 3 | `mov eax, [CRYSTALS]` (R-ABS-LOAD-EAX); CALL DRAW_NUM | 5 + 7 |
| 4 | `mov dword [TXT_PTR], <address of "/">`; CALL DRAW_STR | 10 + 7 |
| 5 | `mov eax, [CRYSTALS_TOTAL]`; CALL DRAW_NUM | 5 + 7 |
| 6 | `cmp dword [GATE_OPEN], 1` (R-ABS-ALU-IMM8); `jne` to the `ret` (R-JNE; forward, the distance is the size of part 7, 57 bytes with these forms: check it on the ruler) | 7 + 2 |
| 7 | the four pen stores for line 2; `mov dword [TXT_PTR], <address of "THE GATE IS OPEN">`; CALL DRAW_STR | 40 + 10 + 7 |
| 8 | `ret` (R-RET) | 1 |
| data | the three strings, one hex line each (section 5) | 10 + 2 + 17 |

About 194 bytes in all; 256 is the limit.

**The string addresses.** A string's address is the slot start plus its ruler offset: with the plan in the table above the code is 165 bytes, so `CRYSTALS ` is at ruler offset +165 = `0x9FA5` (immediate bytes `A5 9F 00 00`, R-USE-LE), the first `/` follows 10 bytes later at `0x9FAF` (`AF 9F 00 00`) and `THE GATE IS OPEN` is at `0x9FB1` (`B1 9F 00 00`). If your ruler shows other values, your code differs from the plan; the ruler wins. Write the code first with `00 00 00 00` for each of the three string addresses, put the three string lines after the `ret`, run `tools/build ruler src/M28.hex`, and then replace each `00 00 00 00` with the string's ruler address. The code does not change size, so the addresses stay valid. Check each one again in the desk-check.

Card ids you will need: R-ENT-TEXT-DRAW_STR, R-ENT-TEXT-DRAW_NUM (section 4), R-ABS-MOV-IMM32, R-ABS-LOAD-EAX, R-ABS-ALU-IMM8, R-JNE, R-JTAB-TABLES, R-RET, R-STR-1, R-STR-2, R-STR-3, R-USE-LE, R-JEX.

## 7. The test

`tools/test M28 --describe` (exact output):

```
Test plan for M28 HUD_PLAY (test definition: tools/model/tests/m28.py)
  slot 0x9F00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M08, M10
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'counts': HUD_PLAY for several CRYSTALS / CRYSTALS_TOTAL values with the gate sealed and open, from wrong pen settings
      contains: M00, T01, M02, M08, M10
      commands: 198 of at most 320 (END included)
      - BOOT left FONT_PTR (TEXT and GLYPH read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
          2. IDPAL (every palette index gets its own colour)
      - case 1: 0/7, the gate sealed
          14. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 0/7, the gate sealed
          15. BLIT (BACKBUF to the screen)
          16. SYNC 1 (screenshot h01)
          17. DUMP 153 bytes at 0x1004 (globals after: 0/7, the gate sealed)
          plus 11 set-up commands (FILL, SET)
      - case 2: 1/7
          29. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 1/7
          30. BLIT (BACKBUF to the screen)
          31. SYNC 2 (screenshot h02)
          32. DUMP 153 bytes at 0x1004 (globals after: 1/7)
          plus 11 set-up commands (FILL, SET)
      - case 3: 3/7
          44. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 3/7
          45. BLIT (BACKBUF to the screen)
          46. SYNC 3 (screenshot h03)
          47. DUMP 153 bytes at 0x1004 (globals after: 3/7)
          plus 11 set-up commands (FILL, SET)
      - case 4: 6/7
          59. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 6/7
          60. BLIT (BACKBUF to the screen)
          61. SYNC 4 (screenshot h04)
          62. DUMP 153 bytes at 0x1004 (globals after: 6/7)
          plus 11 set-up commands (FILL, SET)
      - case 5: 7/7 with the gate open: both lines, colour 191 above
          74. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 7/7 with the gate open: both lines, colour 191 above
          75. BLIT (BACKBUF to the screen)
          76. SYNC 5 (screenshot h05)
          77. DUMP 153 bytes at 0x1004 (globals after: 7/7 with the gate open: both lines, colour 191 above)
          plus 11 set-up commands (FILL, SET)
      - case 6: 7/7 but GATE_OPEN = 0: one line
          89. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 7/7 but GATE_OPEN = 0: one line
          90. BLIT (BACKBUF to the screen)
          91. SYNC 6 (screenshot h06)
          92. DUMP 153 bytes at 0x1004 (globals after: 7/7 but GATE_OPEN = 0: one line)
          plus 11 set-up commands (FILL, SET)
      - case 7: 5/7 with GATE_OPEN = 1: the gate line follows GATE_OPEN, not the count
          104. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 5/7 with GATE_OPEN = 1: the gate line follows GATE_OPEN, not the count
          105. BLIT (BACKBUF to the screen)
          106. SYNC 7 (screenshot h07)
          107. DUMP 153 bytes at 0x1004 (globals after: 5/7 with GATE_OPEN = 1: the gate line follows GATE_OPEN, not the count)
          plus 11 set-up commands (FILL, SET)
      - case 8: 0/0
          119. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 0/0
          120. BLIT (BACKBUF to the screen)
          121. SYNC 8 (screenshot h08)
          122. DUMP 153 bytes at 0x1004 (globals after: 0/0)
          plus 11 set-up commands (FILL, SET)
      - case 9: 10/12: two-digit numbers
          134. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 10/12: two-digit numbers
          135. BLIT (BACKBUF to the screen)
          136. SYNC 9 (screenshot h09)
          137. DUMP 153 bytes at 0x1004 (globals after: 10/12: two-digit numbers)
          plus 11 set-up commands (FILL, SET)
      - case 10: 99/100, gate open
          149. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 99/100, gate open
          150. BLIT (BACKBUF to the screen)
          151. SYNC 10 (screenshot h10)
          152. DUMP 153 bytes at 0x1004 (globals after: 99/100, gate open)
          plus 11 set-up commands (FILL, SET)
      - case 11: 123/4000
          164. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 123/4000
          165. BLIT (BACKBUF to the screen)
          166. SYNC 11 (screenshot h11)
          167. DUMP 153 bytes at 0x1004 (globals after: 123/4000)
          plus 11 set-up commands (FILL, SET)
      - case 12: 4294967295/1: ten digits, gate open
          179. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 4294967295/1: ten digits, gate open
          180. BLIT (BACKBUF to the screen)
          181. SYNC 12 (screenshot h12)
          182. DUMP 153 bytes at 0x1004 (globals after: 4294967295/1: ten digits, gate open)
          plus 11 set-up commands (FILL, SET)
      - case 13: 2147483648/2147483648: unsigned
          194. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 2147483648/2147483648: unsigned
          195. BLIT (BACKBUF to the screen)
          196. SYNC 13 (screenshot h13)
          197. DUMP 153 bytes at 0x1004 (globals after: 2147483648/2147483648: unsigned)
          198. END
          plus 11 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        14 DUMP(s), byte for byte (1993 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        13 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        13 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'pattern': HUD_PLAY drawn over a pattern background: only the glyph pixels change
      contains: M00, T01, M02, M08, M10
      fixtures: 320 bytes at 0xA700; 320 bytes at 0xA840
      commands: 49 of at most 320 (END included)
      - BOOT left FONT_PTR (TEXT and GLYPH read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
          2. IDPAL (every palette index gets its own colour)
      - case 1: 4/7 over a pattern
          22. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 4/7 over a pattern
          23. BLIT (BACKBUF to the screen)
          24. SYNC 1 (screenshot h01)
          25. DUMP 153 bytes at 0x1004 (globals after: 4/7 over a pattern)
          plus 19 set-up commands (COPY, SET)
      - case 2: 7/7 with the gate open over a pattern
          45. CALL M28 HUD_PLAY (b=0x0, c=0x0) - 7/7 with the gate open over a pattern
          46. BLIT (BACKBUF to the screen)
          47. SYNC 2 (screenshot h02)
          48. DUMP 153 bytes at 0x1004 (globals after: 7/7 with the gate open over a pattern)
          49. END
          plus 19 set-up commands (COPY, SET)
      compared with the model: the serial text of every command in order
        3 DUMP(s), byte for byte (310 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

Each case sets DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W and RECT_H to values that are wrong for the HUD, fills BACKBUF with colour 0x55 (or a pattern of colours 64 to 127 in the `pattern` image), sets CRYSTALS, CRYSTALS_TOTAL and GATE_OPEN, calls HUD_PLAY, copies BACKBUF to the screen with IDPAL active and takes a screenshot. The picture must be the model's, pixel for pixel. Then 153 bytes of globals at 0x1004 are dumped: they must be as set, except the pen and TXT_PTR (not compared).

**How to read a failure.** A `preflight:M00` line blames BOOT (the font pointer); a crash or `C!` line blames this module or the TEXT and GLYPH it calls (the report tells you the address). The usual one is a screenshot report. Here the gate line is missing (case 5, 7/7 with the gate open), with lines cut:

```
M28 / image 'counts': FAIL
  checked: BOOT's breadcrumbs BDFVP; 29 output piece(s), 14 DUMP(s) byte for byte; 12 screenshot(s), every pixel; speaker events in 14 interval(s)
1. SCREENSHOT 'h05' (sync 5) DIFFERS from the expected picture
   348 of 64000 pixels differ; bounding box x 4-130, y 180-186
   row 180, x 4-9: expected index 191 got index 85
   row 180, x 12-13: expected index 191 got index 85
   row 180, x 16-17: expected index 191 got index 85
   row 180, x 20-26: expected index 191 got index 85
   row 180, x 38-41: expected index 191 got index 85
   ...
   ... and 118 more spans in 7 rows in all
```

- `expected index 191 got index 85` at rows 180 and below: the line should be there in colour 191 and the screen still has the background (85): the `jne` skipped when GATE_OPEN = 1, or the compare used the wrong global, or TXT_PTR pointed at a wrong string.
- The right shape in the wrong colour (`expected index 191 got index 255`): line 2 was drawn but DRAW_COLOR was not set again.
- Everything shifted sideways by a few pixels or the whole line at another y: a pen value is wrong, check the little-endian bytes of the number against section 5.
- Glyph shapes wrong in the number only: EAX was not loaded right before DRAW_NUM (a callee changed it), or the wrong global was loaded.
- Characters at 2 or 3 times the size: DRAW_SCALE was not set to 1 (the test starts with 2 to 4).
- Gaps or `/` in the wrong place: the string bytes differ from R-STR-1 to R-STR-3 (a missing trailing space in `CRYSTALS ` moves everything after it 8 pixels left).

## 8. Pitfalls

- **Set all four pen globals every time.** The test starts the pen at wrong values (scale 2 to 4, strange colours and positions) and the caller (MAIN) leaves anything in them.
- **Set TXT_PTR before every DRAW_STR** (TEXT may leave it changed) and **load EAX right before every DRAW_NUM** (every call changes EAX).
- **The numbers are unsigned dwords**: pass the whole EAX; never sign-extend or compare them.
- **The gate line depends on GATE_OPEN only**, not on CRYSTALS = CRYSTALS_TOTAL. It is colour 191 at (4, 180), the counter is colour 255 at (4, 190).
- **Put the data after the `ret`**, never before the first instruction (the slot starts executing at its first byte) and never between code that falls through.
- **Each string ends with a `00` byte**, and `CRYSTALS ` has a trailing space (`20` before the `00`).
- **The TXT_PTR immediates are absolute addresses** (slot start + ruler offset), four bytes little-endian. After any change of size recheck them against the ruler; a TXT_PTR into the code makes TEXT print garbage.
- **Do not touch RECT_W or RECT_H**; do not write any global other than the pen and TXT_PTR.
- **The imm8 forms (R-ABS-ALU-IMM8 and the other imm8 rows) sign-extend their byte**: `cmp dword [GATE_OPEN], 1` with imm8 1 is fine; all the pen values are stored with the imm32 form (255 and 190 would turn into negative numbers as imm8).
- **No push, no pop**: the stack stays as it was; call only with the ready-made CALL bytes (`BD` ... `FF D5`).

## 9. Not specified

After the call, DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR are not specified: leave them as you like. Every other global must be unchanged (RECT_W and RECT_H included), and the scratch block is yours.
