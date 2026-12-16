# M08 GLYPH

## 1. Header

| Item | Value |
|---|---|
| Module | M08 GLYPH |
| Purpose | GLYPH draws one character of the BIOS 8×8 font into the back buffer, at any scale from 1 to 4, in one colour, clipped to the screen, and moves the pen to the right. TEXT and the three HUD screens write every word of the game by calling it once per character. |
| Wave | A |
| File | `src/M08.hex` |
| Slot | 0x8800 to 0x88FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 180) |
| Scratch block | R-SCR-GLYPH: 0x5200 to 0x523F (64 bytes), first dword `00 52 00 00`. The plan below uses the first four dwords. |
| Tests need first | M00, T01, M02 |

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-GLYPH-DRAW_CHAR) | Registers in |
|---|---|---|---|---|
| DRAW_CHAR | 0x8800 | `00 88 00 00` | `BD 00 88 00 00 FF D5` | EAX = character code 0-127 |

(TESTRUN's CALL also sets ESI = the code, EBX = ECX = 0 and EDX = EDI = 0; only EAX is part of the contract.)

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| EAX (register) | | | dword | unsigned | 0-127 | the character code on entry |
| FONT_PTR (R-GLB-FONT_PTR) | 0x1000 | `00 10 00 00` | dword | unsigned | a linear address (0xC8280 in the emulator) | read; unchanged. The glyph of code k is the 8 bytes at FONT_PTR + 8k |
| DRAW_X (R-GLB-DRAW_X) | 0x1080 | `80 10 00 00` | dword | **signed** | any, in practice -20,000 to 20,000 | read; **written**: DRAW_X += 8 × DRAW_SCALE, even if the glyph is completely off screen |
| DRAW_Y (R-GLB-DRAW_Y) | 0x1084 | `84 10 00 00` | dword | **signed** | any | read; unchanged |
| DRAW_COLOR (R-GLB-DRAW_COLOR) | 0x1088 | `88 10 00 00` | dword | unsigned | a palette index 0-255 | read (the low byte is the colour); unchanged |
| DRAW_SCALE (R-GLB-DRAW_SCALE) | 0x108C | `8C 10 00 00` | dword | unsigned | 1-4 | read; unchanged |
| TXT_PTR, RECT_W, RECT_H | 0x1090, 0x1094, 0x1098 | `90 10 00 00`, `94 10 00 00`, `98 10 00 00` | dwords | | | unchanged (the test holds sentinels in them and dumps them after every call) |
| BACKBUF (R-TBL-BACKBUF) | 0x20000 | `00 00 02 00` | 64,000 bytes, BACKBUF[y × 320 + x] | unsigned | colours | written: only the pixels of set glyph bits that are on screen; all other pixels are left alone (no background is drawn) |
| scratch dwords 0-3 | 0x5200, 0x5204, 0x5208, 0x520C | `00 52 00 00`, `04 52 00 00`, `08 52 00 00`, `0C 52 00 00` | dwords | | | the plan's counters (below) |

Jump conditions that apply (clipping, DESIGN.md section 9: "Clipping compares are signed"):

- A pixel is on screen when 0 ≤ x < 320 and 0 ≤ y < 200 (signed values). The two signed tests "x ≥ 0 and x < 320" are the same as the single **unsigned** test "x < 320" (a negative number looks like a number above 0x80000000 when read unsigned). So one `cmp x, 320` and JAE (R-JAE: jump if x ≥ 320 unsigned, which includes every negative x) skips the pixel. The same for y against 200. This is the trick RAY_DDA uses for its map bounds. If you prefer, write both signed tests (R-JL for x < 0, R-JGE for x ≥ 320): the result is the same.
- Whether a glyph bit is set: `test` of the font byte against a one-bit mask, then JE (clear) or fall through.
- Loop counters: DEC then JNE.

## 4. Calls it makes

None. GLYPH reads the font through FONT_PTR; it calls no module.

## 5. What it does

DESIGN.md section 9, quoted:

> **GLYPH**: DRAW_CHAR(EAX = character code 0–127), S = DRAW_SCALE. Glyph row r (0–7) is the byte at FONT_PTR + code × 8 + r; bit 7 is the leftmost pixel. For each set bit (column k, row r), fill the S×S block at (DRAW_X + k × S, DRAW_Y + r × S) with DRAW_COLOR, clipped to the screen. Background pixels are left alone. Then DRAW_X += 8 × S.

And from the first lines of section 9: "All drawing goes to BACKBUF, never straight to the screen". Table row: M08 GLYPH, slot 0x8800, max 256 bytes, entry +0 DRAW_CHAR(EAX = character 0-127), wave A.

### The same as numbered steps

1. S = DRAW_SCALE, X = DRAW_X, Y = DRAW_Y, colour = the low byte of DRAW_COLOR. font = FONT_PTR + 8 × code.
2. For glyph row r = 0 … 7: the font byte B = the byte at font + r.
3. For each of the S pixel rows of this glyph row (sy = 0 … S−1): the screen row is py = Y + r × S + sy.
   1. If py is not on screen (py < 0 or py ≥ 200): skip this pixel row.
   2. Otherwise, for each bit k = 0 … 7 (bit 7 of B first, then bit 6, … bit 0): if the bit is set, then for each of S pixels (sx = 0 … S−1) the screen column is px = X + k × S + sx. If px is on screen (0 ≤ px < 320), store the colour at BACKBUF[py × 320 + px].
4. When all 8 glyph rows are done: DRAW_X = X + 8 × S. (This happens also if nothing was visible.)
5. Return. DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W, RECT_H and FONT_PTR keep their values.

Bit k of the row is the bit with the value 0x80 >> k: k = 0 is the leftmost pixel (the top bit, 0x80), k = 7 the rightmost (0x01).

### Worked example 1: 'A' (code 65) at scale 2

The font bytes of 'A' (from the BIOS font the test uses): `30 78 CC CC FC CC CC 00`, which as bits are:

| r | byte | bits (k = 0 … 7) | set columns k |
|---|---|---|---|
| 0 | 0x30 | 0 0 1 1 0 0 0 0 | 2, 3 |
| 1 | 0x78 | 0 1 1 1 1 0 0 0 | 1, 2, 3, 4 |
| 2 | 0xCC | 1 1 0 0 1 1 0 0 | 0, 1, 4, 5 |
| 3 | 0xCC | 1 1 0 0 1 1 0 0 | 0, 1, 4, 5 |
| 4 | 0xFC | 1 1 1 1 1 1 0 0 | 0 … 5 |
| 5 | 0xCC | 1 1 0 0 1 1 0 0 | 0, 1, 4, 5 |
| 6 | 0xCC | 1 1 0 0 1 1 0 0 | 0, 1, 4, 5 |
| 7 | 0x00 | 0 | none |

DRAW_X = 10, DRAW_Y = 20, DRAW_SCALE = 2, DRAW_COLOR = 200. Each set bit makes a 2 × 2 block at (10 + 2k, 20 + 2r). Pixel columns coloured (from the model; "14-17" means x = 14, 15, 16, 17):

| Screen rows | Glyph row r | Columns coloured |
|---|---|---|
| 20, 21 | 0 | 14-17 |
| 22, 23 | 1 | 12-19 |
| 24, 25, 26, 27 | 2 and 3 | 10-13 and 18-21 |
| 28, 29 | 4 | 10-21 |
| 30, 31, 32, 33 | 5 and 6 | 10-13 and 18-21 |
| 34, 35 | 7 | none |

After the call DRAW_X = 10 + 8 × 2 = 26. Every other global is as before.

### Worked example 2: clipping, 'A' at scale 1 at (-2, 3)

DRAW_X = -2 (as a dword: 0xFFFFFFFE), DRAW_Y = 3, S = 1. The glyph is drawn from x = -2; the first two pixel columns are off screen.

| Screen row | r | byte | set k | px = -2 + k | stored (0 ≤ px < 320) |
|---|---|---|---|---|---|
| 3 | 0 | 0x30 | 2, 3 | 0, 1 | x = 0-1 |
| 4 | 1 | 0x78 | 1, 2, 3, 4 | -1, 0, 1, 2 | x = 0-2 (px = -1 clipped) |
| 5 | 2 | 0xCC | 0, 1, 4, 5 | -2, -1, 2, 3 | x = 2-3 (two clipped) |
| 7 | 4 | 0xFC | 0 … 5 | -2 … 3 | x = 0-3 (two clipped) |

DRAW_X afterwards = -2 + 8 = 6. Walk through row 3 with the plan's registers: EDI = 3 × 320 = 960; EBX = 0x30; mask ESI = 0x80, EDX = X = -2. k = 0: the mask 0x80 hits a clear bit, EDX becomes -1. k = 1 (mask 0x40): clear, EDX = 0. k = 2 (mask 0x20): set; EDX = 0 < 320 unsigned, so BACKBUF[960 + 0] = colour; EDX = 1. k = 3 (mask 0x10): set; BACKBUF[960 + 1] = colour; EDX = 2. k = 4 … 7: clear. Done: the row has two pixels at x = 0 and x = 1.

## 6. A suggested plan

The plan draws one screen pixel row at a time (S times per glyph row) and walks across the 8 glyph columns for each, with a small loop of S pixels inside every set bit. Four counters live in memory (the scratch block); the registers hold what the inner loops need.

**Scratch block** (R-SCR-GLYPH, dword k at base + 4k, R-SCR-DWORD):

| Dword | Address | Address bytes | Holds |
|---|---|---|---|
| 0 | 0x5200 | `00 52 00 00` | the address of the current font byte: FONT_PTR + 8 × code + r (starts at r = 0, +1 per glyph row) |
| 1 | 0x5204 | `04 52 00 00` | py: the screen row being drawn (starts at DRAW_Y, +1 per pixel row) |
| 2 | 0x5208 | `08 52 00 00` | pixel rows left in this glyph row (starts at S) |
| 3 | 0x520C | `0C 52 00 00` | glyph rows left (starts at 8) |

**Registers inside a pixel row.**

| Register | Holds |
|---|---|
| EAX | py, then AL = the colour just before a store |
| EBX | the font byte B |
| ECX | pixels left in the current S-wide block |
| EDX | px, the current screen column (starts at DRAW_X, +1 per pixel) |
| ESI | the bit mask: 0x80, 0x40, … 0x01; the row ends when it becomes 0 |
| EDI | py × 320 (the row's offset into BACKBUF) |

**Shape.**

```
    EAX = code
    EAX = EAX << 3 ;  EAX = EAX + [FONT_PTR] ;  [d0] = EAX
    [d1] = [DRAW_Y] ;  [d2] = [DRAW_SCALE] ;  [d3] = 8
ROW:
    EAX = [d1]
    cmp EAX, 200 ;  if EAX >= 200 (unsigned) jump AFTER           (row off screen)
    EDI = EAX * 320
    EBX = [d0] ;  EBX = byte at [EBX]                             (the font byte)
    ESI = 0x80 ;  EDX = [DRAW_X]
K:
    ECX = [DRAW_SCALE]
X:
    test EBX, ESI ;  if zero jump NOPLOT                          (bit clear)
    cmp EDX, 320 ;  if EDX >= 320 (unsigned) jump NOPLOT          (off screen, left or right)
    AL = byte [DRAW_COLOR]
    byte [EDI + EDX + BACKBUF] = AL
NOPLOT:
    EDX = EDX + 1 ;  ECX = ECX - 1 ;  if not zero jump X
    ESI = ESI >> 1 ;  if not zero jump K                          (shift sets the zero flag)
AFTER:
    [d1] = [d1] + 1
    [d2] = [d2] - 1 ;  if not zero jump ROW
    [d0] = [d0] + 1 ;  [d2] = [DRAW_SCALE]
    [d3] = [d3] - 1 ;  if not zero jump ROW
    EAX = [DRAW_SCALE] ;  EAX = EAX << 3 ;  EAX = EAX + [DRAW_X] ;  [DRAW_X] = EAX
    ret
```

DRAW_X itself is changed only at the very end, so every pixel row of the glyph starts from the same X.

**Order of the code and the jumps.** The code runs from the top down; ROW, K and X are the loop heads (backward jumps whose distance is known when you write them). The forward jumps (to AFTER and to NOPLOT) are written with a `00` distance first and corrected when the target line is written. The longest backward jump is the last `jnz ROW`: about 114 bytes back. A short jump reaches only 128 bytes back (R-JREL), so **do not add instructions inside the ROW loop without re-checking it**. If it ever exceeds 128, replace that jump with the long form: the opposite short jump over a `mov ebp, ROW / jmp ebp` sequence (R-LONGJCC).

**Byte budget (about).**

| Part | Bytes |
|---|---|
| prologue (code × 8 + FONT_PTR, three counter stores, the 8) | 44 |
| ROW head (read py, clip, × 320, font byte, mask, X) | 38 |
| K and X loops (block of S pixels per bit) | 38 |
| AFTER (the three counters, the two jumps) | 38 |
| final DRAW_X and ret | 20 |
| Total | about 178 of 256 |

**Instruction ids you will need.**

- R-ABS-LOAD-EAX, R-ABS-STORE-EAX (the globals and the scratch dwords; address bytes in the table above and in R-GLB-DRAW_X etc.), R-ABS-LOAD (a register from an absolute address), R-ABS-LOAD-AL (`mov al, [DRAW_COLOR]`), R-ABS-MOV-IMM32 (`mov dword [d3], 8`: the value 8 = `08 00 00 00`), R-ABS-INC, R-ABS-DEC (counters in memory), R-ABS-ALU-LOAD (`add eax, [FONT_PTR]`, `add eax, [DRAW_X]`).
- R-SHL-IMM (× 8), R-SHR-1 (the mask), R-IMUL3-32 (`imul edi, eax, 320`: 320 = `40 01 00 00`), R-REG-LOAD-B (`movzx ebx, byte [ebx]`), R-MOV-IMM32 (the mask 0x80 = `80 00 00 00` into ESI), R-TEST-RR (`test ebx, esi`), R-CMP-EAX-IMM, R-CMP-IMM32 (200 = `C8 00 00 00` and 320 = `40 01 00 00` do not fit a sign-extended imm8), R-INC, R-DEC.
- The store: R-SIB2-STORE-B (`mov [base + index*1 + disp32], al` with base EDI, index EDX, scale x1, displacement `00 00 02 00` = BACKBUF).
- Jumps: R-JAE, R-JE, R-JNE, R-JTAB; R-LONGJCC only if needed; R-RET.

## 7. The test

`tools/test M08 --describe` prints (the per-command lines are left out here; run it for the full list of commands):

```
Test plan for M08 GLYPH (test definition: tools/model/tests/m08.py)
  slot 0x8800, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  4 image(s):

  image 'ascii': GLYPH draws all 128 characters at scale 1, chained through DRAW_X
      contains: M00, T01, M02, M08
      commands: 157 of at most 320 (END included)
      - commands
          plus 8 set-up commands (FILL, SET)
      - characters 0-31 at scale 1, colour 200, drawn one after the other without touching DRAW_X
          ... 21 more commands that print or check
          plus 3 set-up commands (SET)
      - characters 32-63 at scale 1, colour 42, drawn one after the other without touching DRAW_X
          ... 21 more commands that print or check
          plus 3 set-up commands (SET)
      - characters 64-95 at scale 1, colour 255, drawn one after the other without touching DRAW_X
          ... 21 more commands that print or check
          plus 3 set-up commands (SET)
      - characters 96-127 at scale 1, colour 128, drawn one after the other without touching DRAW_X
          ... 26 more commands that print or check
          plus 3 set-up commands (SET)
      compared with the model: the serial text of every command in order
        5 DUMP(s), byte for byte (116 bytes), differences named by global, table cell or address
        128 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'scales': GLYPH at scales 1-4, background pixels left alone, DRAW_X advancing by 8 * scale
      contains: M00, T01, M02, M08
      commands: 109 of at most 320 (END included)
      - commands
          plus 8 set-up commands (FILL, SET)
      - a banded background: the glyph's clear pixels must show it
          plus 3 set-up commands (FILL)
      - scale 1: 'Jumpy q,;g'
          plus 4 set-up commands (SET)
      - scale 2: 'Quick fox'
          plus 4 set-up commands (SET)
      - scale 3: 'Maze@#'
          plus 4 set-up commands (SET)
      - scale 4: 'Gjpq'
          plus 4 set-up commands (SET)
      - scale 1: 'Scale one again: 0123456789'
          ... 16 more commands that print or check
          plus 4 set-up commands (SET)
      - scale 2: '{|}~\x7f\x01\x02'
          ... 1 more commands that print or check
          plus 4 set-up commands (SET)
      compared with the model: the serial text of every command in order
        7 DUMP(s), byte for byte (172 bytes), differences named by global, table cell or address
        63 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'clip1': GLYPH at scale 1 across every edge and corner of the screen and far away
      contains: M00, T01, M02, M08
      commands: 199 of at most 320 (END included)
      - commands
          plus 8 set-up commands (FILL, SET)
      - left edge: x = -1, -3, -4, -7, -8 (the last is fully off-screen)
          plus 20 set-up commands (SET)
      - right edge: x = 313, 316, 319, 320
          plus 16 set-up commands (SET)
      - top edge: y = -1, -3, -7, -8
          plus 16 set-up commands (SET)
      - bottom edge: y = 193, 196, 199, 200
          plus 16 set-up commands (SET)
      - the four corners
          plus 16 set-up commands (SET)
      - far away: nothing may be drawn and nothing may wrap around (signed compares)
          ... 4 more commands that print or check
          plus 32 set-up commands (SET)
      - a glyph with the left edge pixel set, just inside: x = 0 and x = 312
          plus 8 set-up commands (SET)
      compared with the model: the serial text of every command in order
        32 DUMP(s), byte for byte (872 bytes), differences named by global, table cell or address
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'clip2': GLYPH at scales 2-4 across the edges: partial S x S blocks are clipped pixel-exactly
      contains: M00, T01, M02, M08
      commands: 169 of at most 320 (END included)
      - commands
          plus 8 set-up commands (FILL, SET)
      - scale 2
          ... 4 more commands that print or check
          plus 32 set-up commands (SET)
      - scale 3
          ... 4 more commands that print or check
          plus 32 set-up commands (SET)
      - scale 4
          ... 13 more commands that print or check
          plus 40 set-up commands (SET)
      compared with the model: the serial text of every command in order
        27 DUMP(s), byte for byte (732 bytes), differences named by global, table cell or address
        26 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

How the images work: BACKBUF is filled with colour 1 (a sentinel), the characters are drawn, then IDPAL, BLIT and a screenshot give the exact palette index of every pixel. TXT_PTR, RECT_W and RECT_H hold 0xDEADBEEF, 0x11111111 and 0x22222222, and DRAW_X to RECT_H (28 bytes at 0x1080) are dumped after every character (images `clip1`, `clip2`), after every string (image `scales`) or after each row of 32 characters (image `ascii`).

### How to read a failure

A wrong advance of the pen:

```
M08 / scales: FAIL
1. DUMP DIFFERS (DRAW_X .. RECT_H after scale 2 'Quick fox' (DRAW_X = 154))
   1 of 28 bytes at 0x1080 differ (command 40: DUMP 28 bytes at 0x1080 (...))
   DRAW_X expected 0000009A got 00000052
   ok: DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W, RECT_H
```

DRAW_X advanced by 8 per character (0x52 = 82 = 10 + 9 × 8) instead of 8 × S = 16 (0x9A = 154 = 10 + 9 × 16). The final step must multiply by the scale.

A clipping error (image `clip1`, the case `x = -1`):

```
M08 / clip1: FAIL
1. SCREENSHOT 'clip1' (sync 1) DIFFERS from the expected picture
   7 of 64000 pixels differ; bounding box x 319-319, y 11-17
   row 11, x 319: expected index 1 got index 200
   row 12, x 319: expected index 42 got index 200
   ...
```

The glyph was drawn with its left column at x = -1, and the pixels with a negative x were not skipped: they landed at the end of the row above (x = 319 of the previous row). The test of px must reject negative values (an unsigned compare against 320 does).

Other readings:

- `DRAW_Y expected ... got ...`, `TXT_PTR ...` or `RECT_W ...` differences: the module wrote a global it must not write (a scratch counter pointed at the wrong address).
- A glyph mirrored or a pixel column off by one: the bit order is wrong (bit 7 is the leftmost pixel) or the mask starts at 0x01.
- A glyph one row too high or low: the font byte is read at the wrong row, or py is advanced at the wrong moment.
- At scale 2 to 4, blocks missing at the edges only: the clip tests the block start instead of every pixel.
- The first and last glyph rows wrong at scales above 1: the S-row counter (dword 2) was not reloaded at every glyph row, or the font pointer advanced after every pixel row instead of after every S pixel rows.
- `FONT_PTR expected ... got ...` (the line "FONT_PTR unchanged"): FONT_PTR was overwritten.
- A HANG: a loop counter is never zero (a wrong `dec`/`jnz` target), or DRAW_SCALE is read as a byte of a larger dword.

## 8. Pitfalls

- **Signedness.** DRAW_X and DRAW_Y are signed. A negative position must not wrap into the previous row or off the end of the buffer: test every pixel's px and py (unsigned compare against 320 and 200, or both signed tests).
- **DRAW_X is advanced even for clipped glyphs** and at every scale: by 8 × S.
- **Do not write DRAW_X during the glyph.** Each pixel row starts from the original X; update it only at the end.
- **Do not touch DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_W, RECT_H.** Keep working values in the scratch block and in registers.
- **Background pixels are left alone.** Draw only the set bits. Never fill the glyph cell.
- **The colour is a byte.** Load it with R-ABS-LOAD-AL (a byte load); store AL.
- **Byte registers.** Only AL, CL, DL, BL are byte registers (R-WARN-BYTEREG). The font byte is widened to EBX with a zero-extending load (R-REG-LOAD-B).
- **ESP and EBP.** Not used; no push/pop is needed.
- **Immediates.** 200 (`C8 00 00 00`) and 320 (`40 01 00 00`) do not fit a sign-extended imm8: use the imm32 forms (R-WARN-IMM8). `0x80` (`80 00 00 00`) as an imm8 would be -128: put the mask in ESI with `mov esi, imm32`.
- **Backward jump range.** The last `jnz ROW` is about 114 bytes back: close to the limit of 128.
- **Direction flag.** Not used here, but never set it.
- **TEXT and the HUDs rely on DRAW_X** chaining from one character to the next: the final update is part of the contract.

## 9. Not specified

- The scratch block 0x5200-0x523F.
- Every register and the flags on return.
- A character code above 127 or a DRAW_SCALE outside 1-4: never occur, not tested.
- DRAW_X's value is specified (always +8 × S); nothing else the module may leave as it likes in the globals.
