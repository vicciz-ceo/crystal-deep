# M18 BACKGROUND: the ceiling and the floor

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M18.hex`.

## 1. Header

**What it is for.** BACKGROUND paints the whole 320 x 200 frame buffer with the cave ceiling (dark blue-grey, darker towards the horizon) in the top half and the floor (grey, lighter towards the bottom) in the bottom half; the walls are drawn over it afterwards. RENDER_FRAME calls it at the start of every frame, so it runs about 60 times a second and must repaint every pixel, whatever the buffer held before.

| Item | Value |
|---|---|
| Module | M18 BACKGROUND |
| Wave | A |
| File | `src/M18.hex` (the coding sheet is `sheets/M18.md`) |
| Slot | 0x9200-0x92FF (the module's code starts at 0x9200) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 69 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-BACKGROUND`: 0x5480-0x54BF (64 B), first dword bytes `80 54 00 00`. This module needs no scratch memory. |
| Output | BACKBUF: 64,000 bytes at 0x20000-0x2F9FF (`R-TBL-BACKBUF`, address bytes `00 00 02 00`), pixel (x, y) at 0x20000 + y x 320 + x |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M18` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-BACKGROUND-BACKGROUND`) | Registers it takes |
|---|---|---|---|---|
| BACKGROUND (slot +0) | 0x9200 | `00 92 00 00` | `BD 00 92 00 00 FF D5` | none |

Nothing is passed in. The test calls it with EAX, EBX, ECX, EDX, ESI and EDI all 0; RENDER_FRAME will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| BACKBUF | 0x20000-0x2F9FF | `00 00 02 00` | 64,000 bytes (200 rows of 320) | unsigned bytes (palette indices) | ceiling 196-208, floor 3-15 | **written**: every byte, exactly once |
| the 64 bytes before BACKBUF | 0x1FFC0-0x1FFFF | `C0 FF 01 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after BACKBUF | 0x2FA00-0x2FA3F | `00 FA 02 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the screen (VGA, 0xA0000) | 0xA0000-0xAF9FF | `00 00 0A 00` | 64,000 bytes | - | - | not touched (only PRESENT.COPY and TESTRUN's BLIT copy BACKBUF to the screen) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, textures, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5480-0x54BF | `80 54 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: the picture is the same every time.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones): the only compares are the two row counters against 100 (`cmp edx, 100`), a count that is 0 to 100 and never negative: unsigned, JB (`R-JB`). There are no signed compares; 99 - y is never negative because y stops at 99.

## 4. Calls it makes

None. BACKGROUND calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module and nothing needs saving. If you push a register anyway, pop it before `ret`.

## 5. What it does

DESIGN.md section 9, quoted verbatim:

> **BACKGROUND**: for y = 0–99, every pixel of row y = 196 + ((99 − y) >> 3) (ceiling, hue 6, darker towards the horizon); for y = 100–199, = 3 + ((y − 100) >> 3) (floor, hue 0, lighter towards the bottom).

The colour of a pixel is its palette index (PALETTE: colour = hue x 32 + shade). The ceiling uses hue 6 (196 = 6 x 32 + 4 up to 208 = 6 x 32 + 16), the floor uses hue 0, the UI grey (3 up to 15). `>>` is a logical shift right.

1. Row y = 0 to 99 (the ceiling, the top half): every one of its 320 pixels gets colour 196 + ((99 - y) >> 3). The colour is 208 for rows 0-3, 207 for rows 4-11, and so on, one lower every 8 rows, down to 196 for rows 92-99.
2. Row y = 100 to 199 (the floor, the bottom half): every one of its 320 pixels gets colour 3 + ((y - 100) >> 3). The colour is 3 for rows 100-107, 4 for rows 108-115, and so on, one higher every 8 rows, up to 15 for rows 196-199 (the last band is only 4 rows high).
3. Row y starts at address 0x20000 + y x 320; row 99 ends at 0x27CFF and row 100 starts at 0x27D00 (320 x 100 = 32,000 = 0x7D00). All 64,000 bytes are written, in order; nothing else is written.

**Worked example** (computed with the workshop's model; the colour a row gets, and the row's first address):

| Row y | Half | Step values | Colour (decimal) | Colour (hex) | Row starts at | The 4 bytes of the dword for `rep stosd` |
|---|---|---|---|---|---|---|
| 0 | ceiling | 99 - 0 = 99, >> 3 = 12, + 196 | 208 | 0xD0 | 0x20000 | `D0 D0 D0 D0` |
| 3 | ceiling | 99 - 3 = 96, >> 3 = 12, + 196 | 208 | 0xD0 | 0x203C0 | `D0 D0 D0 D0` |
| 4 | ceiling | 99 - 4 = 95, >> 3 = 11, + 196 | 207 | 0xCF | 0x20500 | `CF CF CF CF` |
| 91 | ceiling | 99 - 91 = 8, >> 3 = 1, + 196 | 197 | 0xC5 | 0x271C0 | `C5 C5 C5 C5` |
| 92 | ceiling | 99 - 92 = 7, >> 3 = 0, + 196 | 196 | 0xC4 | 0x27300 | `C4 C4 C4 C4` |
| 99 | ceiling | 99 - 99 = 0, >> 3 = 0, + 196 | 196 | 0xC4 | 0x27BC0 | `C4 C4 C4 C4` |
| 100 | floor | 100 - 100 = 0, >> 3 = 0, + 3 | 3 | 0x03 | 0x27D00 | `03 03 03 03` |
| 107 | floor | 107 - 100 = 7, >> 3 = 0, + 3 | 3 | 0x03 | 0x285C0 | `03 03 03 03` |
| 108 | floor | 108 - 100 = 8, >> 3 = 1, + 3 | 4 | 0x04 | 0x28700 | `04 04 04 04` |
| 196 | floor | 196 - 100 = 96, >> 3 = 12, + 3 | 15 | 0x0F | 0x2F500 | `0F 0F 0F 0F` |
| 199 | floor | 199 - 100 = 99, >> 3 = 12, + 3 | 15 | 0x0F | 0x2F8C0 | `0F 0F 0F 0F` |

(The 4-byte pattern is the colour times 0x01010101: for colour 208, 0xD0 x 0x01010101 = 0xD0D0D0D0, stored little-endian as `D0 D0 D0 D0`.)

## 6. A suggested plan

Two counted loops of 100 rows each, one for the ceiling and one for the floor, with EDI running on through BACKBUF without being reloaded. In each row one multiply spreads the colour into all four bytes of EAX and one `rep stosd` writes 80 dwords (320 bytes). This is a suggestion; any code that writes the right 64,000 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x20000, advanced by `rep stosd`; it is never reloaded between the two loops); EDX = the row counter (0 to 99 in each loop); EAX = the colour; ECX = the `rep` count (80, reloaded for every row because `rep` leaves it 0). ESP is never touched; EBP is not used. No push, no pop, no scratch block.

**Loop idiom.** `inc edx`, `cmp edx, 100`, backward `JB` (both loops run for y = 0 to 99). Both jumps are backward, so there is no forward jump at all in this module; every distance is known when you write it (`R-JREL`, `R-JTAB`, `R-JEX`; run `tools/build ruler src/M18.hex`). Re-do them after any edit that changes a size.

**Smaller, slower alternative.** Skip the multiply and use `rep stosb` (`R-REP-STOSB`) with ECX = 320 (bytes `40 01 00 00`) and the colour in AL: about 12 bytes shorter, four times as many string steps. The dword plan is the one to try first; the byte plan is the fall-back if something about the dword plan confuses you.

**Constants.**

| What | Decimal | Hex | 4-byte form (only if you use a 4-byte immediate) | imm8 form safe? |
|---|---|---|---|---|
| start value of the ceiling formula (99 - y) | 99 | 0x63 | 63 00 00 00 | yes |
| ceiling base | 196 | 0xC4 | C4 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| floor base | 3 | 0x3 | 03 00 00 00 | yes |
| dwords per row (320 / 4) | 80 | 0x50 | 50 00 00 00 | yes |
| rows per half | 100 | 0x64 | 64 00 00 00 | yes |
| colour spreader | 16843009 | 0x1010101 | 01 01 01 01 | NO: above 127, see R-WARN-IMM8 |

(The `cmp edx, 100` and `add eax, 3` forms use an imm8 and are safe: 100 and 3 are below 128. 196 is not: use the AL form `R-ADD-AL-IMM` as in the listing, or a 4-byte immediate.)

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, BACKBUF (0x20000; address bytes 00 00 02 00; ready-made bytes: the "mov edi,addr" column of R-TBL-BACKBUF) | R-TBL-BACKBUF (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (y = 0) | R-XOR-RR | 2 |
| +8 | **CEIL** | mov eax, 99 (the 4 bytes of the constant are 63 00 00 00) | R-MOV-IMM32 (register EAX = 0) | 5 |
| +13 |  | sub eax, edx (EAX = 99 - y) | R-SUB-RR | 2 |
| +15 |  | shr eax, 3 ((99 - y) >> 3, 0 to 12) | R-SHR-IMM | 3 |
| +18 |  | add al, 196 (plain byte add; EAX is now the colour, 196 to 208, with the upper 24 bits 0) | R-ADD-AL-IMM | 2 |
| +20 |  | imul eax, eax, 0x01010101 (the colour in all four bytes; constant bytes 01 01 01 01) | R-IMUL3-32 | 6 |
| +26 |  | mov ecx, 80 (dwords per row; constant bytes 50 00 00 00) | R-MOV-IMM32 (register ECX = 1) | 5 |
| +31 |  | rep stosd (80 dwords = 320 pixels of this row; EDI moves on to the next row, ECX ends at 0) | R-REP-STOSD | 2 |
| +33 |  | inc edx | R-INC | 1 |
| +34 |  | cmp edx, 100 | R-CMP-IMM8 | 3 |
| +37 |  | jb CEIL (backward) | R-JB | 2 |
| +39 |  | xor edx, edx (y = 0 again, now counting rows from 100) | R-XOR-RR | 2 |
| +41 | **FLOOR** | mov eax, edx | R-MOV-RR | 2 |
| +43 |  | shr eax, 3 (y >> 3, 0 to 12) | R-SHR-IMM | 3 |
| +46 |  | add eax, 3 (EAX = the colour, 3 to 15) | R-ADD-IMM8 | 3 |
| +49 |  | imul eax, eax, 0x01010101 | R-IMUL3-32 | 6 |
| +55 |  | mov ecx, 80 | R-MOV-IMM32 (register ECX = 1) | 5 |
| +60 |  | rep stosd | R-REP-STOSD | 2 |
| +62 |  | inc edx | R-INC | 1 |
| +63 |  | cmp edx, 100 | R-CMP-IMM8 | 3 |
| +66 |  | jb FLOOR (backward) | R-JB | 2 |
| +68 |  | ret | R-RET | 1 |

**Byte budget.** set-up 8; ceiling 31; between 2; floor 27; end 1; total about **69** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-SUB-RR`, `R-SHR-IMM`, `R-ADD-AL-IMM`, `R-IMUL3-32`, `R-REP-STOSD`, `R-INC`, `R-CMP-IMM8`, `R-JB`, `R-MOV-RR`, `R-ADD-IMM8`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-BACKBUF`; for the byte fall-back: `R-REP-STOSB`.

## 7. The test

`tools/test M18 --describe` prints (copied from the tool):

```
Test plan for M18 BACKGROUND (test definition: tools/model/tests/m18.py)
  slot 0x9200, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'once': BACKGROUND paints ceiling and floor rows exactly (exact palette indices on the screenshot)
      contains: M00, T01, M02, M18
      commands: 8 of at most 320 (END included)
      - BACKBUF spoiled with 0xA5, then BACKGROUND
          2. CALL M18 BACKGROUND (b=0x0, c=0x0) - BACKGROUND
          3. IDPAL (every palette index gets its own colour)
          4. BLIT (BACKBUF to the screen)
          5. SYNC 1 (screenshot background) - ceiling colours 196-208, floor colours 3-15
          6. DUMP 64 bytes at 0x1FFC0 (after BACKGROUND: the 64 bytes before BACKBUF are untouched)
          7. DUMP 64 bytes at 0x2FA00 (after BACKGROUND: the 64 bytes after BACKBUF are untouched)
          8. END
          plus 1 set-up command (FILL)
      compared with the model: the serial text of every command in order
        2 DUMP(s), byte for byte (128 bytes), differences named by global, table cell or address
        1 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'twice': BACKGROUND repaints a frame that already holds other pixels
      contains: M00, T01, M02, M18
      commands: 15 of at most 320 (END included)
      - BACKBUF all 0xFF, then BACKGROUND
          2. CALL M18 BACKGROUND (b=0x0, c=0x0) - BACKGROUND over 0xFF
          3. IDPAL (every palette index gets its own colour)
          4. BLIT (BACKBUF to the screen)
          5. SYNC 1 (screenshot over_ff) - no 0xFF pixel survives
          plus 1 set-up command (FILL)
      - a few 'wall' columns and a patch drawn over the background, then BACKGROUND again
          10. CALL M18 BACKGROUND (b=0x0, c=0x0) - BACKGROUND again
          11. BLIT (BACKBUF to the screen)
          12. SYNC 2 (screenshot repainted) - the same picture as before: the old pixels are gone
          13. DUMP 64 bytes at 0x1FFC0 (after the second BACKGROUND: the 64 bytes before BACKBUF are untouched)
          14. DUMP 64 bytes at 0x2FA00 (after the second BACKGROUND: the 64 bytes after BACKBUF are untouched)
          15. END
          plus 4 set-up commands (FILL)
      compared with the model: the serial text of every command in order
        2 DUMP(s), byte for byte (128 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

In words: image `once` spoils BACKBUF and 64 bytes on each side with `A5`, calls BACKGROUND, programs a palette in which every index has its own colour (IDPAL), copies BACKBUF to the screen (BLIT) and takes a screenshot, so every pixel's exact palette index is compared (64,000 pixels); then it dumps the two 64-byte guard areas, which must still be `A5`. Image `twice` fills BACKBUF with `FF`, calls BACKGROUND, checks the picture, then draws 'wall' pixels over the seam rows 99 and 100, the first and last pixels of the frame and a patch in the ceiling, calls BACKGROUND again and checks that the picture is the same as before: BACKGROUND must repaint everything and may not assume the buffer holds the old background.

**How to read a failure.** Pictures are compared pixel by pixel and the differences are reported as spans of equal rows (screen row y, columns x0-x1, expected and actual palette index). A realistic report (a module whose floor steps every 4 rows instead of every 8; excerpt):

```
M18 / image 'once': FAIL
  checked: BOOT's breadcrumbs BDFVP; 5 output piece(s), 2 DUMP(s) byte for byte; speaker events in 2 interval(s)
1. SCREENSHOT 'background' (sync 1) DIFFERS from the expected picture
   30720 of 64000 pixels differ; bounding box x 0-319, y 104-199
   row 104, x 0-319: expected index 3 got index 4
   row 105, x 0-319: expected index 3 got index 4
   row 106, x 0-319: expected index 3 got index 4
   row 107, x 0-319: expected index 3 got index 4
   row 108, x 0-319: expected index 4 got index 5
   row 109, x 0-319: expected index 4 got index 5
   row 110, x 0-319: expected index 4 got index 5
   row 111, x 0-319: expected index 4 got index 5
   ...
```

The first wrong row is 104 (expected index 3, got 4): the module's floor colour already steps up at row 104, four rows after the floor starts, so it shifts by `>> 2` instead of `>> 3` (`(y - 100) >> 2` is 1 at y = 104; the correct `(y - 100) >> 3` is still 0). The ceiling rows are right. The same style of report appears for a wrong seam:

```
M18 / image 'once': FAIL
  checked: BOOT's breadcrumbs BDFVP; 5 output piece(s), 2 DUMP(s) byte for byte; speaker events in 2 interval(s)
1. SCREENSHOT 'background' (sync 1) DIFFERS from the expected picture
   320 of 64000 pixels differ; bounding box x 0-319, y 99-99
   row 99, x 0-319: expected index 196 got index 3
```

That is a module that chose the floor colour for row 99 by mistake (for example a single loop with a compare against 99 instead of 100). If the floor loop instead starts one row early (or the ceiling loop is one row short and EDI is not reloaded), every floor row is shifted by one: about 14 rows differ, the colour steps appearing one row early (rows 107, 115 and so on), and row 199 is left unwritten (still `A5`). Other reports you may get:

- `DUMP DIFFERS (after BACKGROUND: the 64 bytes after BACKBUF are untouched)` with lines like `address 0x2FA00 expected A5 got 0F`: a write past the end of BACKBUF (a loop that runs 101 rows, or `rep stosd` with a count that is too big). The guard before BACKBUF is 0x1FFC0-0x1FFFF.
- A screenshot that is all one colour, or striped: EAX did not hold the colour in all four bytes when `rep stosd` ran (the upper bytes were not 0 before the multiply), or ECX was not reloaded (it is 0 after `rep`).
- `twice`: pixels of the old picture (index 255 or the 'wall' patch) still visible: not every pixel is rewritten.
- `C! ...`: ESP, the direction flag or the x87 stack differ after the call (a push without a pop; `std` left on).
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M18.hex`.

## 8. Pitfalls

- **The seam.** Rows 0-99 are the ceiling, rows 100-199 the floor. 99 - y, not y - 99, in the ceiling; y - 100 (the second loop's own counter) in the floor. The ceiling is darkest (196) at row 99, next to the floor's first row (colour 3).
- **Four bytes of colour.** `stosd` stores all of EAX. EAX must be colour x 0x01010101 (`D0 D0 D0 D0` for 208), with the upper 24 bits of EAX zero before the multiply: load 99 into the whole register (not just AL) and add the base with the AL form, so no garbage is left in bits 8-31.
- **ECX is used up.** `rep stosd` counts ECX down to 0. Reload 80 for every row (or use the `rep stosb` plan with ECX = 320).
- **Do not reload EDI between rows or between the loops**: `rep stosd` leaves it at the next byte, which is exactly where the next row starts. The floor loop begins at 0x27D00 without any help.
- **Do not use the one-operand `mul` or `imul`.** To spread the colour use the three-operand `imul` (`R-IMUL3-32`). The one-operand forms (`R-MUL`, `R-IMUL1`) overwrite EDX, which holds the row counter in the plan.
- **Counts.** 100 rows per half, 80 dwords per row: 2 x 100 x 80 x 4 = 64,000 bytes. A count of 320 with `rep stosd` writes four times too much and the report shows the guard bytes overwritten.
- **The imm8 trap** (`R-WARN-IMM8`): 196 is above 127. the imm8 forms sign-extend, so `add eax, 196` as an imm8 form would add -60. Use the AL form (`R-ADD-AL-IMM`) or a 4-byte immediate. 3 and 100 are fine as imm8.
- **Direction of register forms** (`R-WARN-DIR`): in mov, sub, add, cmp between two registers the reg field is the destination, ModR/M = C0 + 8 x destination + source (`R-IMUL3-32` takes destination and source the same way).
- **The direction flag** must be clear for `rep stosd`; never run `std`.
- **Repaint everything.** Do not rely on the old contents of BACKBUF (the second image repaints a frame that holds 0xFF and 'wall' pixels). Do not write to the screen (0xA0000): BACKGROUND works on BACKBUF only.
- **Jump distances move.** After any edit that changes an instruction's size, re-run the ruler and redo every rel8 (`R-JEX`).

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every pixel of BACKBUF and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when BACKGROUND returns, the flags, and this module's scratch block (0x5480-0x54BF).
