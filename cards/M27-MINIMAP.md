# M27 MINIMAP

## 1. Header

- **Module**: M27 MINIMAP, wave B. The arithmetic is simple, but the module is **tight on space** (about 215 of 256 bytes in the plan below) and every pixel is checked, so follow the plan, in particular the way the colour table is placed.
- **What it is for**: when the player has switched the map on (SHOW_MAP = 1) it draws the whole 24 x 24 maze as 3 x 3 pixel blocks in the top right corner of the back buffer, and the player as a small 2 x 2 dot with one extra pixel that shows the viewing direction. It draws straight into BACKBUF; the HUD and the frame copy come later.
- **File**: `src/M27.hex`
- **Slot**: 0x9E00 to 0x9EFF (256 bytes). Size limit: 256 bytes.
- **Scratch block** (R-SCR-MINIMAP): 0x56C0-0x56FF (64 bytes). First dword at 0x56C0, address bytes `C0 56 00 00`. The plan does not need it.
- **Needs before it can be tested**: M00, T01, M02 and M09 (RECT) must have passed. The plan below does not call RECT, but the test image contains it because DESIGN allows a MINIMAP that draws through it.

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table). In the plan the slot starts with a short jump over seven bytes of data; the entry address is still the first byte, 0x9E00.

| Entry | Address | Address bytes | CALL (R-ENT-MINIMAP-MINIMAP) | Registers in |
|---|---|---|---|---|
| MINIMAP | 0x9E00 | `00 9E 00 00` | `BD 00 9E 00 00 FF D5` | none (it reads the globals) |

It ends with `ret` (R-RET) on every path. The caller may lose every register except ESP.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Access |
|---|---|---|---|---|---|---|
| SHOW_MAP | 0x1018 | `18 10 00 00` | dword | unsigned | 0 or 1 | read |
| GATE_OPEN | 0x1014 | `14 10 00 00` | dword | unsigned | 0 or 1 | read |
| POS_X | 0x1020 | `20 10 00 00` | dword | FX 16.16, treated as signed (3 x POS fits in 32 bits) | 0x10000 to 0x17FFFF in the test | read |
| POS_Y | 0x1024 | `24 10 00 00` | dword | same | same | read |
| DIR_X | 0x102C | `2C 10 00 00` | dword | **signed** FX | -65536 to 65536 | read |
| DIR_Y | 0x1030 | `30 10 00 00` | dword | **signed** FX | -65536 to 65536 | read |
| MAP table | 0x2000 | `00 20 00 00` | 576 bytes | unsigned byte | 0-6 | read; cell (x, y) at MAP + y x 24 + x |
| BACKBUF | 0x20000 | `00 00 02 00` | 320 x 200 bytes | colour indices | | **written**: pixel (x, y) at 0x20000 + y x 320 + x; only the area x 244-315, y 4-75 (72 x 72 pixels) is touched |
| DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W, RECT_H | 0x1080 ... | | | | | **not specified** afterwards (see section 9); this plan does not touch them |
| every other global | | | | | | left unchanged |

Colours (palette indices, as the bytes to type): empty cell 3 = `03`; stone, brick, wood, moss (cell values 1-4) 16 = `10`; crystal (5) 159 = `9F`; gate (6) 176 = `B0`; open gate 191 = `BF`; player 255 = `FF`.

Jump conditions, one per compare:

| Compare | Meaning | Jump |
|---|---|---|
| SHOW_MAP against 0 | equality | JNE = draw (R-JNE); equal = return |
| the looked-up colour against 176 (0xB0) | equality (byte compare) | JNE = not a gate (R-JNE) |
| GATE_OPEN against 1 | equality | JNE = gate sealed (R-JNE) |
| the cell counter and the row counter | loop ends at 0 | JNE = go round again (R-JNE) |

The shifts of 3 x POS and 3 x DIR + 0x8000 are **arithmetic** (R-SAR-IMM): DIR can be negative and the result -1 or -2 is needed.

## 4. Calls it makes

None in the plan (RECT is allowed by DESIGN but not needed).

## 5. What it does

DESIGN.md section 9, verbatim:

> **MINIMAP**: does nothing if SHOW_MAP = 0. Otherwise each cell (x, y) is a 3×3 block at (244 + 3x, 4 + 3y): empty = colour 3, 1–4 = colour 16, crystal = 159, gate = 176, or 191 when GATE_OPEN = 1. Then the player: a 2×2 dot in colour 255 with its top-left at x0 = 244 + ((3 × POS_X) >> 16) − 1, y0 = 4 + ((3 × POS_Y) >> 16) − 1, and one pixel in colour 255 at (x0 + 1 + ((3 × DIR_X + 0x8000) >> 16), y0 + 1 + ((3 × DIR_Y + 0x8000) >> 16)) (arithmetic shifts).

The same as numbered steps:

1. If SHOW_MAP = 0, return at once (nothing may be drawn or changed).
2. For every map row y = 0-23 and every column x = 0-23: c = colour of MAP[y x 24 + x] (0 gives 3, 1-4 give 16, 5 gives 159, 6 gives 176, but 191 if GATE_OPEN = 1); fill the 3 x 3 pixels with top-left (244 + 3x, 4 + 3y) with c. The address of that top-left pixel is 0x20000 + (4 + 3y) x 320 + 244 + 3x; the first block (x = 0, y = 0) starts at 0x20000 + 4 x 320 + 244 = **0x205F4** (bytes `F4 05 02 00`).
3. The dot: x3 = (3 x POS_X) >> 16 and y3 = (3 x POS_Y) >> 16 (arithmetic). x0 = 244 + x3 - 1, y0 = 4 + y3 - 1. Colour 255 at (x0, y0), (x0 + 1, y0), (x0, y0 + 1), (x0 + 1, y0 + 1).
4. The direction pixel: dxp = (3 x DIR_X + 0x8000) >> 16 and dyp = (3 x DIR_Y + 0x8000) >> 16 (arithmetic). Colour 255 at (x0 + 1 + dxp, y0 + 1 + dyp). It is drawn after the dot, so it can overwrite a dot pixel (then nothing changes) or land on the map.

**Worked example 1** (a frame; the player at (12.37, 9.76), angle 128): POS_X = 0x000C5E20, POS_Y = 0x0009C3A1, DIR = (0x0000B505, 0x0000B505).

| Step | Value |
|---|---|
| x3 | 3 x 0xC5E20 = 2,431,584; >> 16 = 37 |
| y3 | 3 x 0x9C3A1 = 1,919,715; >> 16 = 29 |
| x0, y0 | x0 = 244 + 37 - 1 = **280**, y0 = 4 + 29 - 1 = **32** |
| dot | pixels (280, 32), (281, 32), (280, 33), (281, 33) get colour 255 |
| dxp, dyp | (3 x 0xB505 + 0x8000) >> 16 = (139,023 + 32,768) >> 16 = 2; dyp = 2 likewise |
| direction pixel | (280 + 1 + 2, 32 + 1 + 2) = **(283, 35)**, colour 255 |
| address of the dot's first pixel | 0x20000 + 32 x 320 + 280 = 0x22918 |

With angle 900 at the same position (DIR = (0x0000B968, 0xFFFF4F7A)): dxp = (142,392 + 32,768) >> 16 = 2; dyp = (-135,570 + 32,768) >> 16 = -102,802 >> 16 = **-2** (arithmetic shift of a negative number), so the direction pixel is at (283, 32 + 1 - 2) = (283, 31).

**Worked example 2** (the rounding thresholds, image 'frames_b'): DIR_X = 0x2AAA gives 3 x 10922 + 32768 = 65534, shifted 0; DIR_X = 0x2AAB gives 65537, shifted **1**. DIR_Y = 0xFFFFD556 (-10922) gives -32766 + 32768 = 2, shifted 0; DIR_Y = 0xFFFFD555 (-10923) gives -32769 + 32768 = -1, shifted **-1** (a logical shift would give 65535).

**Worked example 3** (the cell blocks): the cell (7, 3) is the block with top-left pixel (244 + 21, 4 + 9) = (265, 13), covering x 265-267 and y 13-15; its top-left address is 0x20000 + 13 x 320 + 265 = 0x21149. Moving one cell right adds 3 to the address, one row down adds 960 (= 3 x 320).

## 6. A suggested plan

**Layout of the slot** (this keeps the colour table inside the module and inside short-jump range):

| Offset | Address | What |
|---|---|---|
| +0 | 0x9E00 | a short jump (R-JMP-SHORT) over the table: distance 7 |
| +2 to +8 | 0x9E02-0x9E08 | the colour table, 7 data bytes: `03 10 10 10 10 9F B0` (index = cell value 0-6). Table address bytes `02 9E 00 00` |
| +9 | 0x9E09 | the code |

The table address `0x9E02` is used as the disp32 of the look-up (R-DISP-MOVZX-B, base EAX). If you change the layout, change the address bytes too.

**Registers**: ESI = pointer into MAP; EDI = pointer into BACKBUF (the destination of the next pixel); EBX = rows left (24 down to 0); ECX = cells left in this row (24 down to 0); EAX = the cell value / colour, later the dot arithmetic; EDX = x3 later. No call, so nothing needs to survive.

**Order of the code**:

1. If SHOW_MAP = 0 return: `cmp dword [SHOW_MAP], 0` (R-ABS-ALU-IMM8, n = 7, address bytes `18 10 00 00`); JNE to GO (R-JNE); `ret` (R-RET). About 10 bytes.
2. GO: ESI = 0x2000 (R-MOV-IMM32, immediate `00 20 00 00`); EDI = 0x205F4 (R-MOV-IMM32, immediate `F4 05 02 00`); EBX = 24 (R-MOV-IMM32, immediate `18 00 00 00`). About 15 bytes.
3. ROW: ECX = 24 (R-MOV-IMM32, immediate `18 00 00 00`). 5 bytes.
4. CELL (the loop over the 24 cells of a row, about 62 bytes):
   - EAX = byte [esi] zero-extended (R-REG-LOAD-B); EAX = byte [eax + table] zero-extended (R-DISP-MOVZX-B, base EAX, disp32 `02 9E 00 00`).
   - Gate patch: `cmp al, 0xB0` (R-CMP-AL-IMM); JNE to DRAW (R-JNE); `cmp dword [GATE_OPEN], 1` (R-ABS-ALU-IMM8, address bytes `14 10 00 00`); JNE to DRAW; `mov al, 0xBF` (R-MOV-IMM8).
   - DRAW (a 3 x 3 block = three pixel rows, each written the same way). Write the block out in full:
     - row 1: `stosb` three times (R-STOSB: AL to [EDI], EDI + 1), then `add edi, 317` (R-ADD-IMM32, immediate 317 = 0x13D = `3D 01 00 00`; 317 = 320 - 3 moves EDI to the start of the next pixel row of the block);
     - row 2: `stosb` three times, then `add edi, 317` again;
     - row 3: `stosb` three times, then `add edi, 317` **a third time** (the add is executed after every row, also after the last);
     - then `sub edi, 957` (R-SUB-IMM32, immediate 957 = 0x3BD = `BD 03 00 00`).
     - Check: three rows of (3 + 317) = 960, and 960 - 957 = +3, so after the block EDI = block start + 960 - 957 = **block start + 3**, the top-left pixel of the next cell. (Before the `sub`, EDI = block start + 960.) With only two adds you would be 317 bytes off.
   - `inc esi` (R-INC); `dec ecx` (R-DEC); JNE to CELL (R-JNE; a backward jump, 256 minus the distance, the ruler gives it).
5. Row end: `add edi, 888` (R-ADD-IMM32, immediate 888 = 0x378 = `78 03 00 00`; the cell loop left EDI 72 pixels to the right of the row start, so +888 reaches the row start + 960 = three pixel rows down); `dec ebx` (R-DEC); JNE to ROW (R-JNE). About 9 bytes.
6. The dot (about 49 bytes): EAX = [POS_X] (R-ABS-LOAD-EAX, address bytes `20 10 00 00`); EAX = EAX + EAX x 2 (R-LEA-SIB1, base EAX, index EAX, scale x2 = **scale code 1** in the SIB byte, see below); `sar eax, 16` (R-SAR-IMM); EDX = EAX (R-MOV-RR). EAX = [POS_Y]; the same lea and `sar` (EAX = y3). EAX = EAX x 320 (R-IMUL3-32, immediate `40 01 00 00`). EDI = EAX + EDX + 0x204B3 (R-LEA-SIB2, base EAX, index EDX, scale x1 = scale code 0, disp32 `B3 04 02 00`; 0x204B3 = 0x20000 + 3 x 320 + 243 is the address of (x0, y0) when x3 = y3 = 0). Then `mov al, 255` (R-MOV-IMM8); `stosb` twice; `add edi, 318` (R-ADD-IMM32, immediate 318 = `3E 01 00 00`); `stosb` twice. EDI is now x0 + 2, y0 + 1, that is 322 bytes after (x0, y0).
7. The direction pixel (about 51 bytes): EAX = [DIR_X] (R-ABS-LOAD-EAX, address bytes `2C 10 00 00`); `lea eax, [eax + eax*2]` (R-LEA-SIB1, scale x2 = scale code 1); `add eax, 0x8000` (R-ADD-EAX-IMM, immediate `00 80 00 00`); `sar eax, 16`; ECX = EAX (R-MOV-RR). EAX = [DIR_Y]; the same three steps; EAX = EAX x 320 (R-IMUL3-32); ECX = ECX + EAX (R-ADD-RR): ECX = dyp x 320 + dxp. `mov al, 255` (R-MOV-IMM8); store AL into the byte at [edi + ecx - 1] (R-SIB2-STORE-B, base EDI, index ECX, scale x1, disp32 = -1 = `FF FF FF FF`): the -1 corrects the 322 to the wanted 321 = x0 + 1, y0 + 1.
8. `ret` (R-RET).

**Scale note** (steps 6 and 7): the SIB table of REFERENCE.md uses scale **codes**: x1 = 0, x2 = 1, x4 = 2, x8 = 3. "EAX + EAX x 2" means code **1**. Code 2 would be EAX + EAX x 4 = 5 x EAX, which is wrong. Check: after the lea, EAX = 3 x (the old EAX).

**Byte budget**: 2 (jump) + 7 (table) + 10 + 15 + 5 + 62 + 9 + 49 + 51 + 1 = about 211 of 256. About 45 bytes of room, so keep to this plan; every extra instruction costs bytes. If the module comes out over 256 bytes, look for a repeated sequence you wrote twice (the x and the y arithmetic have the same shape) before changing the design.

**Card ids you will need**: R-ABS-ALU-IMM8, R-ABS-LOAD-EAX, R-MOV-IMM32, R-MOV-IMM8, R-MOV-RR, R-REG-LOAD-B, R-DISP-MOVZX-B, R-CMP-AL-IMM, R-STOSB, R-ADD-IMM32, R-ADD-EAX-IMM, R-ADD-RR, R-SUB-IMM32, R-INC, R-DEC, R-LEA-SIB1, R-LEA-SIB2, R-IMUL3-32, R-SAR-IMM, R-SIB2-STORE-B, R-JMP-SHORT, R-JNE, R-JREL, R-JTAB, R-RET, R-CLD, R-WARN-DIR. For checking: R-USE-LE, R-WARN-IMM8, R-WARN-BYTEREG.

## 7. The test

`tools/test M27 --describe` prints the following (the numbered command lines under each heading are left out of this copy to keep the card short; run the command to see every line):

```
Test plan for M27 MINIMAP (test definition: tools/model/tests/m27.py)
  slot 0x9E00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M09
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'frames_a': MINIMAP: SHOW_MAP = 0 draws nothing; the map with the gate sealed and open; the player at 8 angles; POS at 1.0, 23.99998 and where 3 x POS crosses a pixel
      contains: M00, T01, M02, M09
      fixtures: 576 bytes at 0xA700
      commands: 177 of at most 320 (END included)
      - IDPAL; the map goes to MAP
          plus 1 set-up command (COPY)
      - frame 1: SHOW_MAP = 0 (GATE_OPEN = 1): nothing is drawn
          plus 7 set-up commands (FILL, SET)
      - frame 2: SHOW_MAP = 0 (GATE_OPEN = 0): nothing is drawn
          plus 2 set-up commands (FILL, SET)
      - frame 3: the map, gate sealed (colour 176), player facing east
          plus 2 set-up commands (FILL, SET)
      - frame 4: the same with the gate open (colour 191)
          plus 2 set-up commands (FILL, SET)
      - frame 5: angle 128 at (12.37, 9.76)
          plus 6 set-up commands (FILL, SET)
      - frame 6: angle 256 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 7: angle 384 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 8: angle 512 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 9: angle 640 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 10: angle 768 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 11: angle 896 at (12.37, 9.76)
          plus 4 set-up commands (FILL, SET)
      - frame 12: POS = (0x00010000, 0x00010000) angle 0
          plus 5 set-up commands (FILL, SET)
      - frame 13: POS = (0x0017FFFF, 0x0017FFFF) angle 512
          plus 4 set-up commands (FILL, SET)
      - frame 14: POS = (0x00010000, 0x0017FFFF) angle 256
          plus 4 set-up commands (FILL, SET)
      - frame 15: POS = (0x0017FFFF, 0x00010000) angle 768
          plus 4 set-up commands (FILL, SET)
      - frame 16: POS = (0x000A5555, 0x000A5556) angle 100
          plus 5 set-up commands (FILL, SET)
      - frame 17: POS = (0x000A5556, 0x000A5555) angle 300
          plus 5 set-up commands (FILL, SET)
      - frame 18: POS = (0x000AAAAA, 0x000AAAAB) angle 600
          plus 5 set-up commands (FILL, SET)
      - frame 19: POS = (0x000AAAAB, 0x000AAAAA) angle 900
          plus 5 set-up commands (FILL, SET)
      - frame 20: POS = (0x000F0000, 0x000F0000) angle 37
          plus 5 set-up commands (FILL, SET)
      - frame 21: POS = (0x000FFFFF, 0x00080001) angle 211
          plus 5 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        21 DUMP(s), byte for byte (3213 bytes), differences named by global, table cell or address
        21 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        21 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'frames_b': MINIMAP on a second map: DIR at the rounding thresholds (both signs, 3 x DIR + 0x8000 >> 16) and 16 more real angles
      contains: M00, T01, M02, M09
      fixtures: 576 bytes at 0xA700
      commands: 265 of at most 320 (END included)
      - IDPAL; the map goes to MAP
          plus 1 set-up command (COPY)
      - frame 1: DIR = (0x00002AAA, 0xFFFFD556)
          plus 7 set-up commands (FILL, SET)
      - frame 2: DIR = (0x00002AAB, 0xFFFFD555)
          plus 3 set-up commands (FILL, SET)
      - frame 3: DIR = (0x00007FFF, 0xFFFF8001)
          plus 3 set-up commands (FILL, SET)
      - frame 4: DIR = (0x00008000, 0xFFFF8000)
          plus 3 set-up commands (FILL, SET)
      - frame 5: DIR = (0x0000D555, 0xFFFF2AAB)
          plus 3 set-up commands (FILL, SET)
      - frame 6: DIR = (0x0000D556, 0xFFFF2AAA)
          plus 3 set-up commands (FILL, SET)
      - frame 7: DIR = (0x00010000, 0x00000000)
          plus 3 set-up commands (FILL, SET)
      - frame 8: DIR = (0x00000000, 0xFFFF0000)
          plus 3 set-up commands (FILL, SET)
      - frame 9: DIR = (0xFFFF0000, 0x00000000)
          plus 3 set-up commands (FILL, SET)
      - frame 10: DIR = (0x00000000, 0x00010000)
          plus 3 set-up commands (FILL, SET)
      - frame 11: DIR = (0x00002AAA, 0x00002AAB)
          plus 3 set-up commands (FILL, SET)
      - frame 12: DIR = (0xFFFFD555, 0xFFFFD556)
          plus 3 set-up commands (FILL, SET)
      - frame 13: DIR = (0x00008001, 0x00007FFF)
          plus 3 set-up commands (FILL, SET)
      - frame 14: DIR = (0xFFFF7FFF, 0xFFFF8001)
          plus 3 set-up commands (FILL, SET)
      - frame 15: angle 21
          plus 6 set-up commands (FILL, SET)
      - frame 16: angle 96
          plus 6 set-up commands (FILL, SET)
      - frame 17: angle 171
          plus 6 set-up commands (FILL, SET)
      - frame 18: angle 246
          plus 6 set-up commands (FILL, SET)
      - frame 19: angle 321
          plus 6 set-up commands (FILL, SET)
      - frame 20: angle 396
          plus 6 set-up commands (FILL, SET)
      - frame 21: angle 471
          plus 6 set-up commands (FILL, SET)
      - frame 22: angle 546
          plus 6 set-up commands (FILL, SET)
      - frame 23: angle 621
          plus 6 set-up commands (FILL, SET)
      - frame 24: angle 696
          plus 6 set-up commands (FILL, SET)
      - frame 25: angle 771
          plus 6 set-up commands (FILL, SET)
      - frame 26: angle 846
          plus 6 set-up commands (FILL, SET)
      - frame 27: angle 921
          plus 6 set-up commands (FILL, SET)
      - frame 28: angle 996
          plus 6 set-up commands (FILL, SET)
      - frame 29: angle 47
          plus 6 set-up commands (FILL, SET)
      - frame 30: angle 122
          plus 6 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        30 DUMP(s), byte for byte (4590 bytes), differences named by global, table cell or address
        30 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        30 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

Each frame is a CALL, a DUMP of the globals and a screenshot of the whole 320 x 200 picture, which is compared **pixel for pixel**. BACKBUF starts as a flat sentinel colour (0x40) so that stray pixels outside the 72 x 72 area show. Start with `tools/test M27 --image frames_a` (frames 1 and 2 test SHOW_MAP = 0, frames 3 and 4 the plain map).

**How to read a failure.** The report names the screenshot (`m03` is frame 3), the number of differing pixels, their bounding box, and the first rows with "expected index" and "got index". Real example:

```
M27 / frames_a: FAIL
  checked: BOOT's breadcrumbs BDFVP; 44 output piece(s), 21 DUMP(s) byte for byte; 20 screenshot(s), every pixel; speaker events in 22 interval(s)
1. SCREENSHOT 'm03' (sync 3) DIFFERS from the expected picture
   6 of 64000 pixels differ; bounding box x 259-264, y 22-23
   row 22, x 259: expected index 255 got index 16
   row 22, x 261: expected index 16 got index 255
   row 23, x 259: expected index 255 got index 16
   row 23, x 261: expected index 16 got index 255
   row 23, x 263: expected index 255 got index 16
   row 23, x 264: expected index 16 got index 255
   pictures: build/test/M27/frames_a/m03.expected.png (expected), build/test/M27/frames_a/m03.diff.png (differences in magenta)
```

This says: in frame 3 six pixels differ in rows 22 and 23, columns 259-264. Read it as two pairs: at x = 259 the model has 255 (the player) and the module 16 (wall), at x = 261 the model has 16 and the module 255: the whole player dot (2 pixels per row) is one pixel too far right, and so is the direction pixel (x = 263 against 264) in row 23. Rows do not differ, so y0 is right: the `- 1` in x0 (or the `-1` displacement of the direction pixel) is wrong. The `.expected.png` and `.diff.png` files named in the report show the same as pictures. If the whole map block is shifted, EDI start (0x205F4) or the 317 / 957 / 888 adjustments are wrong: the first wrong pixel is at the corner of the map.

If SHOW_MAP = 0 shows a drawing, the first compare is wrong; if every block is the wrong colour, the table address or the order of the 7 colours is wrong; if only the gate is wrong, check the gate patch (176 stays 176 while GATE_OPEN = 0).

## 8. Pitfalls

- **The 3 x 3 block moves EDI around**: each pixel row of the block is 3 stores and then +317 (320 - 3); after three rows you are 3 x 320 below the top; subtract 957 (= 960 - 3) to get to the next cell's top-left. After 24 cells the row start is 72 pixels behind and 888 = 960 - 72 reaches the next block row.
- **Immediates above 127 need the imm32 form** (R-WARN-IMM8): 317, 957, 888, 318, 0x8000, 255 (as AL, `mov al, 255` is an 8-bit immediate and fine), the gate colour 0xB0 (use R-CMP-AL-IMM, a byte form) all need care. A sign-extended imm8 of 0xB0 is -80.
- **Byte registers** (R-WARN-BYTEREG): `stosb` stores AL; any `mov eax, ...` destroys AL, so set AL = 255 again after the arithmetic and before the stores, and set AL = the cell colour before the stosb run.
- **Gate colour**: cell value 6 gives 176 (0xB0) in the table; the patch changes 176 to 191 only if GATE_OPEN equals 1. A gate that is open must not be shown in the sealed colour and a sealed one must not be changed.
- **`sar`, not `shr`** for the direction pixel (dyp can be -1 or -2) and the arithmetic of 3 x POS.
- **Direction pixel is relative to the dot**: x0 + 1 + dxp (not the position x3 + 244). The extra +1 and the -1 displacement (R-SIB2-STORE-B with disp32 `FF FF FF FF`) cancel out the 322 left in EDI.
- **Direction flag clear** (R-WARN-DIR): `stosb` adds 1 to EDI only if the direction flag is clear. It is clear on entry (every module is called with DF clear); never run `std`.
- **Table address**: the look-up uses the module's own table at 0x9E02 (`02 9E 00 00`). The jump at the start must really skip all 7 bytes.
- **Do not draw when SHOW_MAP = 0**, and do not draw anything outside the 72 x 72 area: the sentinel check will find it.
- Do not use EBP except in call sequences; keep ESP unchanged; no x87.

## 9. Not specified

DESIGN section 14 (v0.4): the values of DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W and RECT_H after MINIMAP are **not specified: leave them as you like** (a MINIMAP built on RECT would leave its last rectangle there; the plan does not touch them). The test does not compare them. Every other global, every pixel of the picture and the map must be as described above; the registers and flags on return and the scratch block 0x56C0-0x56FF are not compared.
