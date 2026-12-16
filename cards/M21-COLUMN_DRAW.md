# M21 COLUMN_DRAW

## 1. Header

- **Module**: M21 COLUMN_DRAW, wave B. One of the hard modules: a clipped, scaled copy of one texture column with two table look-ups per pixel, a division, a signed clamp at each end and a loop that must write exactly the right pixels and no others.
- **What it is for**: after RAY_DDA has found a wall, COLUMN_DRAW draws that wall's vertical slice into the back buffer at screen column COL: the right texture, the right row of the shade table (fog), scaled to LINE_H pixels and cut off at the top and bottom of the screen.
- **File**: `src/M21.hex`
- **Slot**: 0x9600 to 0x97FF (512 bytes). Size limit: 512 bytes. The plan in section 6 needs about 250 bytes.
- **Scratch block** (R-SCR-COLUMN_DRAW): 0x5540-0x557F (64 bytes). First dword at 0x5540, address bytes `40 55 00 00`. The plan uses dword 0 (`40 55 00 00`) for `step` and dword 1 (`44 55 00 00`) for the end pointer.
- **Needs before it can be tested**: M00, T01, M02, M07 and the texture and shade modules M11-M17 must have passed (the test makes SHADE and the textures with them and checks them first; a difference there blames the dependency).

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table).

| Entry | Address | Address bytes | CALL (R-ENT-COLUMN_DRAW-COLUMN_DRAW) | Registers in |
|---|---|---|---|---|
| COLUMN_DRAW | 0x9600 | `00 96 00 00` | `BD 00 96 00 00 FF D5` | none (it reads the globals) |

It ends with `ret` (R-RET). The caller may lose every register except ESP.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Access |
|---|---|---|---|---|---|---|
| HIT_CELL | 0x1070 | `70 10 00 00` | dword | unsigned | 1-6 | read |
| HIT_SIDE | 0x106C | `6C 10 00 00` | dword | unsigned | 0 or 1 | read |
| GATE_OPEN | 0x1014 | `14 10 00 00` | dword | unsigned | 0 or 1 | read |
| PERP_DIST | 0x1074 | `74 10 00 00` | dword | **unsigned** FX | 0x400 to 0xFFFFFFFF (the test goes up to the maximum) | read |
| LINE_H | 0x1078 | `78 10 00 00` | dword | unsigned | 1 to 0x10000 in the test (never 0; real values up to 12800) | read |
| TEX_X | 0x107C | `7C 10 00 00` | dword | unsigned | 0-63 | read |
| COL | 0x1040 | `40 10 00 00` | dword | unsigned | 0-319 | read |
| SHADE table | 0x10000 | `00 00 01 00` | 32 rows of 256 bytes; row r at 0x10000 + 256 r | | colour indices | read; SHADE[r x 256 + texel] is the shaded colour |
| TEX table n | 0x30000 + n x 0x1000 | n = 1: `00 10 03 00`; 2: `00 20 03 00`; 3: `00 30 03 00`; 4: `00 40 03 00`; 5: `00 50 03 00`; 6: `00 60 03 00`; 7: `00 70 03 00` | 64 x 64 bytes, row after row (texel (x, v) at base + v x 64 + x) | | colour indices | read |
| BACKBUF | 0x20000 | `00 00 02 00` | 320 x 200 bytes, row after row (pixel (x, y) at 0x20000 + y x 320 + x) | | colour indices | **written**: only the pixels (COL, y0) to (COL, y1 - 1) |
| every other global and every other byte of memory | | | | | | left unchanged (the test fills 640 guard bytes before and after BACKBUF with 0xFE and checks them) |

SHADE rows 0 to 23 are used (the level is at most 20 + 3). Texture 7 is the open gate, 6 the sealed gate (cell value 6 uses texture 6 unless GATE_OPEN = 1).

Jump conditions, one per compare:

| Compare | Meaning | Jump |
|---|---|---|
| HIT_CELL against 6; GATE_OPEN against 1 | equality | JNE (R-JNE) skips the change to 7 |
| PERP_DIST >> 15 against 20 | **unsigned** (the shifted value is 0 to 0x1FFFF, so signed would also do, but use unsigned) | JBE = keep, otherwise use 20 (R-JBE) |
| t against 5, then against 7 | equality | JE / JNE (R-JE, R-JNE) |
| HIT_SIDE against 0 | non-zero adds 3 | JE skips (R-JE) |
| bottom against 200 | **signed** (top can be about -6000, but bottom is positive; use the signed one anyway) | JLE = keep, otherwise use 200 (R-JLE) |
| top against 0 | **signed** (top is negative for tall slices) | JNS = keep, otherwise use 0 (R-JNS) |
| destination pointer against the end pointer | unsigned addresses | JB = go round again (R-JB) |

All products and sums stay below 2^32, so 32-bit `imul` (low 32 bits, R-IMUL2 / R-IMUL3-32 / R-ABS-IMUL) is enough. The division is **unsigned** (R-DIV).

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, verbatim:

> **COLUMN_DRAW** (for column COL):
> - t = 7 if HIT_CELL = 6 and GATE_OPEN = 1, else HIT_CELL. Texture base = 0x30000 + t × 0x1000.
> - level = min(20, PERP_DIST >> 15); if t is 5 or 7: level = level >> 1 (glowing); if HIT_SIDE = 1: level = level + 3.
> - top = 100 − (LINE_H >> 1); bottom = top + LINE_H (signed). y0 = max(0, top); y1 = min(200, bottom).
> - step = floor(0x400000 / LINE_H) (texture rows per pixel, FX); texpos = (y0 − top) × step.
> - For y = y0 … y1 − 1: v = (texpos >> 16) & 63; BACKBUF[y × 320 + COL] = SHADE[level × 256 + TEX[base + v × 64 + TEX_X]]; texpos += step.

The same as numbered steps:

1. t = HIT_CELL. If HIT_CELL = 6 and GATE_OPEN = 1, t = 7. (Compare GATE_OPEN with exactly 1.)
2. level = PERP_DIST >> 15 (a logical shift); if level > 20 (unsigned), level = 20. If t = 5 or t = 7, level = level >> 1. If HIT_SIDE is not 0, level = level + 3. The row pointer is shade = 0x10000 + level x 256.
3. tex = 0x30000 + t x 0x1000 + TEX_X (a pointer to the top texel of the wanted column).
4. step = 0x400000 / LINE_H: EDX:EAX = 0:0x00400000, unsigned `div` by LINE_H (R-DIV: EAX = quotient). Keep step in the scratch dword 0.
5. top = 100 - (LINE_H >> 1) (a signed number, negative when LINE_H > 200); bottom = top + LINE_H; y1 = bottom, but 200 if bottom > 200 (signed).
6. y0 = top, but 0 if top < 0 (signed). texpos = (y0 - top) x step (0 when the slice starts inside the screen).
7. end = 0x20000 + y1 x 320 + COL (store it in scratch dword 1); dest = 0x20000 + y0 x 320 + COL.
8. Do-while loop (there is always at least one row to draw, because the slice is centred on row 100): v = (texpos >> 16) AND 63; texel = byte [tex + v x 64]; colour = byte [shade + texel]; store the colour byte at [dest]; texpos = texpos + step; dest = dest + 320; loop while dest < end (unsigned).

**Worked example 1** (a normal wall; COL = 11, HIT_CELL = 3 (wood), HIT_SIDE = 1, GATE_OPEN = 0, PERP_DIST = 0x00028000, LINE_H = 120, TEX_X = 33):

| Step | Value |
|---|---|
| 1 | t = 3 |
| 2 | PERP_DIST >> 15 = 5; t is not 5 or 7; HIT_SIDE = 1 so level = 5 + 3 = 8; shade row = 0x10000 + 8 x 256 = **0x10800** |
| 3 | tex = 0x30000 + 3 x 0x1000 + 33 = 0x33000 + 0x21 = **0x33021** |
| 4 | step = 0x400000 / 120 = 34952 = **0x00008888** (`88 88 00 00`) |
| 5 | top = 100 - 60 = 40; bottom = 160; y1 = 160 |
| 6 | y0 = 40; texpos = (40 - 40) x step = 0 |
| 7 | dest = 0x20000 + 40 x 320 + 11 = **0x2320B**; end = 0x20000 + 160 x 320 + 11 = **0x2C80B** |
| 8 | 120 rows; row y = 40: v = 0, texel = TEX[0x33021] = 83 (0x53), colour = SHADE[8 x 256 + 83] = 75 (0x4B), written at 0x2320B; texpos becomes 0x8888, then 0x11110 (v = 1) for row 42 ... |

The first four pixels are all colour 75; the last pixel (row 159) is 74 and row 160 is not touched.

**Worked example 2** (a tall slice that is cut off; COL = 11, HIT_CELL = 3, HIT_SIDE = 0, PERP_DIST = 0x6000, LINE_H = 300, TEX_X = 5): level = 0x6000 >> 15 = 0, side 0, so level 0 and the shade row is 0x10000. top = 100 - 150 = **-50**, bottom = 250. y0 = **0** (clamped), y1 = **200** (clamped), so 200 rows. step = 0x400000 / 300 = 13981 = 0x369D. texpos = (0 - (-50)) x 13981 = 699,050 = **0x000AAAAA**: the first pixel (row 0) already uses v = 0xAAAAA >> 16 = 10, not 0. dest = 0x2000B, end = 0x2FA0B. The first pixels are 82, 82, 82, 82 (v = 10, 10, 11, 11); row 199 is 87; the byte at 0x2FA0B (row 200) is not written.

**Worked example 3** (glow; COL = 200, HIT_CELL = 5 (crystal), HIT_SIDE = 0, PERP_DIST = 0x60000, LINE_H = 60, TEX_X = 10): t = 5. PERP_DIST >> 15 = 12; t is 5, so level = 12 >> 1 = 6; side 0, no addition. Shade row 0x10600, tex = 0x3500A. top = 70, y0 = 70, y1 = 130, step = 0x400000 / 60 = 69905 = 0x11111. Rows 70-73 read texel (10, v) for v = 0, 1, 2, 3 = 20, 18, 16, 14 and write SHADE[6 x 256 + texel] = 14, 12, 10, 8.

## 6. A suggested plan

**Registers** (nothing is called): during the set-up EAX is the working register; at the start of the loop ESI = tex pointer (base + TEX_X), ECX = shade row pointer (0x10000 + level x 256), EBX = texpos, EDI = dest. The scratch block holds `step` (dword 0, `40 55 00 00`) and `end` (dword 1, `44 55 00 00`).

**Order of the code** (set-up first, the loop last; the loop is about 41 bytes, so its backward jump is short; the ruler gives every distance):

1. t (about 28 bytes). EAX = [HIT_CELL] (R-ABS-LOAD-EAX, address bytes `70 10 00 00`); `cmp eax, 6` (R-CMP-IMM8); JNE to T_DONE (R-JNE); `cmp dword [GATE_OPEN], 1` (R-ABS-ALU-IMM8, n = 7, address bytes `14 10 00 00`); JNE to T_DONE; EAX = 7 (R-MOV-IMM32, immediate `07 00 00 00`). T_DONE: EDX = EAX (R-MOV-RR). EDX = t from here on.
2. level (about 50 bytes). EAX = [PERP_DIST] (R-ABS-LOAD-EAX); `shr eax, 15` (R-SHR-IMM, count 15 = `0F`); `cmp eax, 20` (R-CMP-IMM8); JBE to L1 (R-JBE); EAX = 20 (R-MOV-IMM32, immediate `14 00 00 00`). L1: `cmp edx, 5` (R-CMP-IMM8); JE to HALF (R-JE); `cmp edx, 7`; JNE to L2 (R-JNE); HALF: `shr eax, 1` (R-SHR-1). L2: `cmp dword [HIT_SIDE], 0` (R-ABS-ALU-IMM8); JE to L3; `add eax, 3` (R-ADD-IMM8). L3: `shl eax, 8` (R-SHL-IMM); `add eax, 0x10000` (R-ADD-EAX-IMM, immediate `00 00 01 00`); ECX = EAX (R-MOV-RR).
3. tex pointer (about 18 bytes). ESI = EDX (R-MOV-RR); `shl esi, 12` (R-SHL-IMM, count 12 = `0C`); `add esi, 0x30000` (R-ADD-IMM32, immediate `00 00 03 00`); `add esi, [TEX_X]` (R-ABS-ALU-LOAD, address bytes `7C 10 00 00`).
4. step (about 22 bytes). EBX = [LINE_H] (R-ABS-LOAD, address bytes `78 10 00 00`); EAX = 0x400000 (R-MOV-IMM32, immediate `00 00 40 00`); EDX = 0 (R-XOR-RR); `div ebx` (R-DIV: EDX:EAX = 0:0x400000 before; EAX = quotient, EDX = remainder after); [step] = EAX (R-ABS-STORE-EAX, address bytes `40 55 00 00`).
5. top and bottom (about 28 bytes). EDX = EBX (R-MOV-RR); `shr edx, 1` (R-SHR-1); `neg edx` (R-NEG); `add edx, 100` (R-ADD-IMM8; 100 is below 128, so the imm8 form is fine). EDX = top. `add ebx, edx` (R-ADD-RR): EBX = bottom. `cmp ebx, 200` (**R-CMP-IMM32**, immediate `C8 00 00 00`: an imm8 of C8 would be -56, R-WARN-IMM8); JLE to B1 (R-JLE); EBX = 200 (R-MOV-IMM32). B1: EBX = y1.
6. y0, texpos, pointers (about 50 bytes). EDI = EDX (R-MOV-RR); `test edi, edi` (R-TEST-RR); JNS to Y1 (R-JNS); EDI = 0 (R-XOR-RR). Y1: EAX = EDI (R-MOV-RR); `sub eax, edx` (R-SUB-RR): EAX = y0 - top; `imul eax, [step]` (R-ABS-IMUL, address bytes `40 55 00 00`): EAX = texpos. EBX = EBX x 320 (R-IMUL3-32, source and destination EBX, immediate 320 = `40 01 00 00`); `add ebx, [COL]` (R-ABS-ALU-LOAD, address bytes `40 10 00 00`); `add ebx, 0x20000` (R-ADD-IMM32, immediate `00 00 02 00`); [end] = EBX (R-ABS-STORE, address bytes `44 55 00 00`). EDI = EDI x 320 (R-IMUL3-32); `add edi, [COL]`; `add edi, 0x20000`. EBX = EAX (R-MOV-RR): EBX = texpos.
7. The loop (about 41 bytes), label LOOP: EAX = EBX (R-MOV-RR); `shr eax, 16` (R-SHR-IMM, count 16 = `10`); `and eax, 63` (R-AND-IMM8; 63 is below 128); `shl eax, 6` (R-SHL-IMM); EAX = byte [esi + eax] zero-extended (R-SIB1-MOVZX-B, base ESI, index EAX, scale x1); EAX = byte [ecx + eax] zero-extended (R-SIB1-MOVZX-B, base ECX); byte [edi] = AL (R-REG-STORE-B); `add ebx, [step]` (R-ABS-ALU-LOAD); `add edi, 320` (R-ADD-IMM32, immediate `40 01 00 00`); `cmp edi, [end]` (R-ABS-ALU-LOAD, cmp, address bytes `44 55 00 00`); JB to LOOP (R-JB; a backward jump: 256 minus the distance, the ruler gives it).
8. `ret` (R-RET).

**Byte budget**: 28 + 50 + 18 + 22 + 28 + 50 + 41 + 1 = about 238; allow up to 250. The limit is 512, so there is room; do not use it.

**Card ids you will need**: R-ABS-LOAD-EAX, R-ABS-LOAD, R-ABS-STORE, R-ABS-STORE-EAX, R-ABS-ALU-LOAD, R-ABS-ALU-IMM8, R-ABS-IMUL, R-IMUL3-32, R-MOV-IMM32, R-MOV-RR, R-XOR-RR, R-CMP-IMM8, R-CMP-IMM32, R-ADD-IMM8, R-ADD-IMM32, R-ADD-EAX-IMM, R-ADD-RR, R-SUB-RR, R-AND-IMM8, R-TEST-RR, R-NEG, R-SHL-IMM, R-SHR-IMM, R-SHR-1, R-DIV, R-SIB1-MOVZX-B, R-REG-STORE-B, R-JE, R-JNE, R-JBE, R-JLE, R-JNS, R-JB, R-JREL, R-JTAB, R-RET. For checking: R-WARN-IMM8, R-WARN-BYTEREG, R-USE-LE, R-SCR-DWORD.

## 7. The test

`tools/test M21 --describe` prints the following (the numbered command lines under each heading are left out of this copy to keep the card short; run the command to see every line):

```
Test plan for M21 COLUMN_DRAW (test definition: tools/model/tests/m21.py)
  slot 0x9600, at most 512 bytes
  these modules must have passed their own tests first: M00, T01, M02, M07, M11, M12, M13, M14, M15, M16, M17
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  5 image(s):

  image 'tex': COLUMN_DRAW for every texture on both faces (cell 6 with the gate sealed and open), four TEX_X and five heights each
      contains: M00, T01, M02, M07, M11, M12, M13, M14, M15, M16, M17
      fixtures: 1240 bytes at 0xA700
      commands: 212 of at most 320 (END included)
      - SHADE and the textures used here are made by their modules and must be right first (preflight)
      - IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0xFE
          plus 1 set-up command (FILL)
      - one column per case, 3 apart
          plus 126 set-up commands (COPY, SET)
      - the picture, the guards and every global
      compared with the model: the serial text of every command in order
        11 DUMP(s), byte for byte (38297 bytes), differences named by global, table cell or address
        preflight checks of: M07, M11, M12, M13, M14, M15, M16, M17 (a difference there blames the dependency, not this module)
        70 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'levels': COLUMN_DRAW fog: level = min(20, PERP_DIST >> 15), halved for the crystal and the open gate, +3 on the second face, every step of 0x8000 and the values just below it
      contains: M00, T01, M02, M07, M12, M13, M15, M17
      fixtures: 1840 bytes at 0xA700
      commands: 296 of at most 320 (END included)
      - SHADE and the textures used here are made by their modules and must be right first (preflight)
      - IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0xFE
          plus 1 set-up command (FILL)
      - wood side 0 (exact steps), wood side 1 (one below each step), crystal side 0 (top of each step), open gate side 1 (exact steps)
          plus 186 set-up commands (COPY, SET)
      - the picture, the guards and every global
      compared with the model: the serial text of every command in order
        8 DUMP(s), byte for byte (26009 bytes), differences named by global, table cell or address
        preflight checks of: M07, M12, M13, M15, M17 (a difference there blames the dependency, not this module)
        97 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'heights': COLUMN_DRAW for LINE_H from 1 to 0x10000: odd and even, below and above 200 (the slice is cut at the top and the bottom), the largest real value 12800
      contains: M00, T01, M02, M07, M11, M12, M13, M14, M15
      fixtures: 1160 bytes at 0xA700
      commands: 195 of at most 320 (END included)
      - SHADE and the textures used here are made by their modules and must be right first (preflight)
      - IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0xFE
          plus 1 set-up command (FILL)
      - one column per case, 5 apart, LINE_H in order
          plus 117 set-up commands (COPY, SET)
      - the picture, the guards and every global
      compared with the model: the serial text of every command in order
        9 DUMP(s), byte for byte (30105 bytes), differences named by global, table cell or address
        preflight checks of: M07, M11, M12, M13, M14, M15 (a difference there blames the dependency, not this module)
        64 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'misc': COLUMN_DRAW at the screen's left and right columns, PERP_DIST up to 0xFFFFFFFF, the sealed and the open gate at distance
      contains: M00, T01, M02, M07, M11, M16, M17
      fixtures: 1200 bytes at 0xA700
      commands: 199 of at most 320 (END included)
      - SHADE and the textures used here are made by their modules and must be right first (preflight)
      - IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0xFE
          plus 1 set-up command (FILL)
      - columns 0, 1, 318, 319; PERP_DIST extremes; gates
          plus 123 set-up commands (COPY, SET)
      - the picture, the guards and every global
      compared with the model: the serial text of every command in order
        7 DUMP(s), byte for byte (21913 bytes), differences named by global, table cell or address
        preflight checks of: M07, M11, M16, M17 (a difference there blames the dependency, not this module)
        64 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'texx': COLUMN_DRAW with TEX_X 0-63 on wood (every column, taller slice) and 0-58 step 2 on moss (smaller slice, the pixel column right of a wood column)
      contains: M00, T01, M02, M07, M13, M14
      fixtures: 1880 bytes at 0xA700
      commands: 297 of at most 320 (END included)
      - SHADE and the textures used here are made by their modules and must be right first (preflight)
      - IDPAL; BACKBUF and 640 guard bytes either side get the sentinel colour 0xFE
          plus 1 set-up command (FILL)
      - TEX_X in order
          plus 189 set-up commands (COPY, SET)
      - the picture, the guards and every global
      compared with the model: the serial text of every command in order
        6 DUMP(s), byte for byte (17817 bytes), differences named by global, table cell or address
        preflight checks of: M07, M13, M14 (a difference there blames the dependency, not this module)
        97 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

How a picture is checked: the test fills BACKBUF and 640 guard bytes on each side with the colour 0xFE, draws columns, and compares the whole 320 x 200 screenshot **exactly**, plus the guard bytes and every global. Start with `tools/test M21 --image levels` (it varies only the fog) or `texx` (one texture, all 64 texture columns), then `heights`, `tex`, `misc`.

**How to read a failure.** For a picture the report names the first rows and columns that differ, with "expected index" (the palette index the model has) and "got index" (what the module drew). The index 254 (0xFE) means "never written": the sentinel colour is still there. Real examples:

```
M21 / tex: FAIL
  checked: BOOT's breadcrumbs BDFVP; 14 output piece(s), 11 DUMP(s) byte for byte; speaker events in 2 interval(s)
1. SCREENSHOT 's1' (sync 1) DIFFERS from the expected picture
   4 of 64000 pixels differ; bounding box x 2-2, y 60-63
   row 60, x 2: expected index 22 got index 254
   row 61, x 2: expected index 22 got index 254
   row 62, x 2: expected index 22 got index 254
   row 63, x 2: expected index 19 got index 254
   pictures: build/test/M21/tex/s1.expected.png (expected), build/test/M21/tex/s1.diff.png (differences in magenta)
```

This says: in column 2 the rows 60-63 should hold colours 22, 22, 22, 19 but were never drawn (254 = the sentinel). The four missing pixels are the first four of that slice (the slice starts at row 60), so the loop started too late or `top` and `y0` were computed wrongly: check steps 5-7. The `.expected.png` and `.diff.png` files named in the report can be opened as pictures.

```
M21 / tex: FAIL
  checked: BOOT's breadcrumbs BDFVP; 14 output piece(s), 10 DUMP(s) byte for byte; 1 screenshot(s), every pixel; speaker events in 2 interval(s)
1. DUMP DIFFERS (guard bytes after BACKBUF are untouched)
   1 of 640 bytes at 0x2FA00 differ (command 210: DUMP 640 bytes at 0x2FA00 (guard bytes after BACKBUF are untouched))
   address 0x2FA00 expected FE got 57
```

This says: a guard byte after BACKBUF (the first byte after the last row, 0x2FA00) was overwritten (57 where 254 is expected): the module drew a pixel in row 200, off the bottom of the screen. The end pointer used `bottom` instead of `y1 = min(200, bottom)` (or the signed compare used the wrong jump). A guard byte before BACKBUF (0x1FD80-0x1FFFF) being overwritten would mean `y0` was not clamped to 0.

If the whole slice is drawn in the wrong shade, the pixel colours differ by a constant step: the shade row (step 2) is wrong; if the texture looks scrambled or stretched, check `step` (step 4) and `texpos` (step 6). A CRASH at a `div` means LINE_H was read as 0 or the dividend was not 0x400000 with EDX = 0.

## 8. Pitfalls

- **imm8 forms are sign-extended** (R-WARN-IMM8): `cmp ebx, 200` must use the imm32 form (200 as an imm8 is -56). 63, 100, 20, 6, 5, 7, 3 and 23 are small enough for imm8.
- **Byte registers** (R-WARN-BYTEREG): only AL, CL, DL, BL exist; the store `mov [edi], al` is fine, but do not read ESI or EDI as byte registers. Zero the rest of EAX with `movzx`, never rely on the upper bytes.
- **The two table look-ups are chained**: first the texel from the texture, then the colour from the shade row; the shade row pointer in ECX stays fixed for the whole column.
- **top can be negative.** `top = 100 - (LINE_H >> 1)` is about -6300 for LINE_H = 12800: use signed jumps (JNS, JLE) for the two clamps, never JAE/JB for them.
- **texpos starts at (y0 - top) x step, not 0** when the slice is cut off at the top (worked example 2). Forgetting this makes tall walls look wrong at the first pixel but pass the 'tex' image.
- **v = (texpos >> 16) AND 63**: the AND is needed because texpos grows beyond 64 << 16 for tall slices (the texture repeats).
- **The step is per pixel, 0x400000 / LINE_H, not 64 / LINE_H.** The result is in FX 16.16 (texture rows per screen pixel).
- **The loop is a do-while**: the first pixel is written before the first test. The pointer test is `dest < end` unsigned (JB). A `while` test at the top would also work only if the end is computed correctly.
- **dest advances by 320 per pixel**, not 1: the column goes down the screen.
- **Do not touch the pixels of other columns or rows**: the test compares the whole picture. The end of the loop is exclusive (y1 - 1 is the last row).
- **level counts after the shift and halving, +3 for HIT_SIDE = 1 comes last**: for t = 5 or 7 the order is PERP >> 15, min 20, halve, then add 3 (not add 3 before halving).
- Scratch dwords must be addressed with the exact addresses in the plan (`40 55 00 00`, `44 55 00 00`); R-SCR-DWORD shows how the first byte is computed.
- Keep ESP balanced; do not use EBP; no x87; do not touch the direction flag.

## 9. Not specified

Nothing about the picture is left open: every drawn pixel and every untouched pixel is compared exactly, and so are the guard bytes and all globals (they must come back unchanged). The registers and flags on return are not compared. The scratch block 0x5540-0x557F is never read by the test.
