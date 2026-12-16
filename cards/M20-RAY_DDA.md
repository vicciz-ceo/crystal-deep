# M20 RAY_DDA

## 1. Header

- **Module**: M20 RAY_DDA, wave B. One of the hard modules: a stepping loop with unsigned compares, an unsigned division, and a signed 64-bit product with the middle bits taken out of EDX:EAX.
- **What it is for**: RAY_DDA walks the ray through the grid one grid line at a time until it enters a wall cell, then works out how far away that wall is (PERP_DIST), how tall to draw it (LINE_H) and which column of the texture was hit (TEX_X). The values it starts from were made by RAY_SETUP (M19); in the tests they are written by the test itself, so you do not need M19 to test this module.
- **File**: `src/M20.hex`
- **Slot**: 0x9400 to 0x95FF (512 bytes). Size limit: 512 bytes. The plan in section 6 needs about 320 bytes.
- **Scratch block** (R-SCR-RAY_DDA): 0x5500-0x553F (64 bytes). First dword at 0x5500, address bytes `00 55 00 00`. The plan keeps the loop state in registers and does not need it.
- **Needs before it can be tested**: M00, T01 and M02 must have passed. The map is copied by the test; nothing else is needed.

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table).

| Entry | Address | Address bytes | CALL (R-ENT-RAY_DDA-RAY_DDA) | Registers in |
|---|---|---|---|---|
| RAY_DDA | 0x9400 | `00 94 00 00` | `BD 00 94 00 00 FF D5` | none (it reads the globals) |

It ends with `ret` (R-RET). The caller may lose every register except ESP.

## 3. Inputs and outputs

All globals are dwords.

| Name | Address | Address bytes | Signed? | Range | Access |
|---|---|---|---|---|---|
| SIDE_X | 0x1054 | `54 10 00 00` | **unsigned** FX (test values go above 0x80000000) | 0 to 0xFFFFFFFF | read, then **written** with the final value |
| SIDE_Y | 0x1058 | `58 10 00 00` | unsigned FX | same | read, then **written** |
| DELTA_X | 0x104C | `4C 10 00 00` | unsigned FX | 1 to 0x10000000, or 0x7FFFFFFF | read only (unchanged) |
| DELTA_Y | 0x1050 | `50 10 00 00` | unsigned FX | same | read only |
| STEP_X | 0x105C | `5C 10 00 00` | signed | +1 (`01 00 00 00`) or -1 (`FF FF FF FF`) | read only |
| STEP_Y | 0x1060 | `60 10 00 00` | signed | same | read only |
| MAP_X | 0x1064 | `64 10 00 00` | signed cell number | 0-23 at the start (the test also uses -1 and 24 afterwards) | read, then **written** |
| MAP_Y | 0x1068 | `68 10 00 00` | signed | same | read, then **written** |
| RAY_DIR_X | 0x1044 | `44 10 00 00` | signed FX | about -108,000 to 108,000 | read only |
| RAY_DIR_Y | 0x1048 | `48 10 00 00` | signed FX | same | read only |
| POS_X | 0x1020 | `20 10 00 00` | unsigned FX (in practice 0 to 0x180000) | | read only |
| POS_Y | 0x1024 | `24 10 00 00` | unsigned FX | | read only |
| MAP table | 0x2000 | `00 20 00 00` | 24 x 24 bytes, one byte per cell, row after row (index = y x 24 + x) | each byte 0-6 | read only |
| HIT_SIDE | 0x106C | `6C 10 00 00` | 0 or 1 | | **written** (every call) |
| HIT_CELL | 0x1070 | `70 10 00 00` | 1-6 | | **written** (every call) |
| PERP_DIST | 0x1074 | `74 10 00 00` | unsigned FX | 0x400 to 0xFFFFFFFF | **written** |
| LINE_H | 0x1078 | `78 10 00 00` | unsigned | 1 to 0x00C80000/0x400 = 12800 | **written** |
| TEX_X | 0x107C | `7C 10 00 00` | unsigned | 0-63 | **written** |
| every other global | | | | | left unchanged (the test dumps 96 bytes from 0x1020 to 0x107F) |

Jump conditions, one per compare (all the compares of the stepping loop are **unsigned**; only the TEX_X flip is signed):

| Compare | Meaning | Jump |
|---|---|---|
| SIDE_X against SIDE_Y | "SIDE_X < SIDE_Y" takes the X step; equal goes to the **Y** step | JB = X step (R-JB); so JAE = Y step (R-JAE) |
| MAP_X, MAP_Y against 23 | "above 23" also catches negative values (they are huge unsigned numbers) | JA = left the map (R-JA) |
| the map byte against 0 | non-zero = wall | JE = empty, keep going (R-JE) |
| PERP_DIST against 0x400 | below = clamp up | JAE = fine (R-JAE) |
| LINE_H against 0 | zero = use 1 | JNE (R-JNE) |
| RAY_DIR_X against 0 (TEX_X flip, HIT_SIDE 0) | **signed** | JGE = no flip (R-JGE) |
| RAY_DIR_Y against 0 (TEX_X flip, HIT_SIDE 1) | **signed** | JLE = no flip (R-JLE) |

The additions `SIDE += DELTA` and `MAP += STEP` are plain 32-bit adds that wrap (a SIDE near 0xFFFFFFFF is allowed to wrap, and the model wraps too). The product in the W step is **signed** (R-ABS-F7 with n = 5, or R-IMUL1 with a register); the division is **unsigned** (R-DIV).

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, verbatim:

> **RAY_DDA**:
> - Repeat at most 64 times: if SIDE_X < SIDE_Y (unsigned): SIDE_X += DELTA_X, MAP_X += STEP_X, HIT_SIDE = 0; else SIDE_Y += DELTA_Y, MAP_Y += STEP_Y, HIT_SIDE = 1. Then if MAP_X > 23 or MAP_Y > 23 (unsigned compares, so negative values count too): HIT_CELL = 1, stop. Else if MAP[MAP_Y × 24 + MAP_X] ≠ 0: HIT_CELL = that value, stop.
> - After 64 steps without a hit: HIT_CELL = 1.
> - PERP_DIST = (HIT_SIDE = 0 ? SIDE_X − DELTA_X : SIDE_Y − DELTA_Y); if below 0x400 (unsigned), 0x400.
> - LINE_H = floor(0x00C80000 / PERP_DIST); if 0, 1.
> - W = (HIT_SIDE = 0 ? POS_Y + ((PERP_DIST × RAY_DIR_Y) >> 16) : POS_X + ((PERP_DIST × RAY_DIR_X) >> 16)). Signed 64-bit products.
> - TEX_X = (W & 0xFFFF) >> 10; then TEX_X = 63 − TEX_X if (HIT_SIDE = 0 and RAY_DIR_X < 0) or (HIT_SIDE = 1 and RAY_DIR_Y > 0). (Texture columns then increase from left to right on screen for every wall face, except for an occasional one-column wrap at a face corner caused by rounding; tests compare TEX_X exactly with the model and never assert that it rises.)

The same as numbered steps:

1. HIT_CELL = 1 (stored first, so that "left the map" and "64 steps without a hit" need no store of their own). Take SIDE_X, SIDE_Y, MAP_X, MAP_Y into registers.
2. Do up to 64 times: compare SIDE_X with SIDE_Y as unsigned numbers. If SIDE_X < SIDE_Y: SIDE_X = SIDE_X + DELTA_X; MAP_X = MAP_X + STEP_X; HIT_SIDE = 0. Otherwise (this includes equal): SIDE_Y = SIDE_Y + DELTA_Y; MAP_Y = MAP_Y + STEP_Y; HIT_SIDE = 1.
3. After each step: if MAP_X > 23 (unsigned) or MAP_Y > 23 (unsigned), stop; HIT_CELL stays 1. Otherwise read the byte MAP[MAP_Y x 24 + MAP_X]; if it is not 0, store it as HIT_CELL and stop.
4. Store the four registers back into SIDE_X, SIDE_Y, MAP_X, MAP_Y.
5. PERP_DIST: SIDE_X - DELTA_X if HIT_SIDE = 0, else SIDE_Y - DELTA_Y. If this is below 0x400 (unsigned) use 0x400. Store it.
6. LINE_H: EDX:EAX = 0x00C80000 (EDX = 0, EAX = 0x00C80000), unsigned `div` by PERP_DIST (R-DIV: EAX = quotient). If the quotient is 0, use 1. Store it.
7. W: if HIT_SIDE = 0 the signed product PERP_DIST x RAY_DIR_Y, else PERP_DIST x RAY_DIR_X, as a 64-bit number in EDX:EAX (put PERP_DIST in EAX, multiply by the memory dword with R-ABS-F7, n = 5). Take bits 16-47 with `shrd eax, edx, 16` (R-SHRD-IMM, source EDX). Add POS_Y (HIT_SIDE 0) or POS_X (HIT_SIDE 1) as 32-bit numbers. This is W.
8. TEX_X = (W AND 0xFFFF) shifted right by 10 (R-AND-EAX-IMM with an imm32; R-SHR-IMM). Then, if (HIT_SIDE = 0 and RAY_DIR_X < 0) or (HIT_SIDE = 1 and RAY_DIR_Y > 0): TEX_X = 63 - TEX_X (for a value 0-63 this is the same as XOR with 63). Store it.

**Worked example A** (reaching a wall that is not the first one; the map of image 'rooms', pose POS = (0x000A0B18, 0x00108000) = (10.04, 16.5), angle 256, COL = 100). RAY_SETUP's results are already in the globals: RAY_DIR = (0x00003F5C, 0x00010000), DELTA = (0x00040A5A, 0x00010000), SIDE = (0x0003DD87, 0x00008000), STEP = (1, 1), MAP = (10, 16).

| Step | Compare SIDE_X < SIDE_Y? | Action | SIDE_X | SIDE_Y | MAP | map byte |
|---|---|---|---|---|---|---|
| 1 | 0x3DD87 < 0x8000? no | Y step | 0x3DD87 | 0x18000 | (10,17) | 0 |
| 2 | no | Y step | 0x3DD87 | 0x28000 | (10,18) | 0 |
| 3 | no | Y step | 0x3DD87 | 0x38000 | (10,19) | 0 |
| 4 | no | Y step | 0x3DD87 | 0x48000 | (10,20) | 0 |
| 5 | 0x3DD87 < 0x48000? yes | X step | 0x7E7E1 | 0x48000 | (11,20) | 0 |
| 6 | no | Y step | 0x7E7E1 | 0x58000 | (11,21) | 0 |
| 7 | no | Y step | 0x7E7E1 | 0x68000 | (11,22) | 0 |
| 8 | no | Y step | 0x7E7E1 | 0x78000 | (11,23) | 2 (stop) |

Results: HIT_SIDE = 1, HIT_CELL = 2, SIDE_Y = 0x78000, MAP = (11, 23). PERP_DIST = SIDE_Y - DELTA_Y = 0x78000 - 0x10000 = **0x68000**. LINE_H = 0x00C80000 / 0x68000 = **30** (0x1E). W: HIT_SIDE = 1, so PERP_DIST x RAY_DIR_X = 0x68000 x 0x3F5C: EDX:EAX = 00000001:9BD60000 before the shift; `shrd` 16 gives 0x00019BD6; + POS_X (0x000A0B18) = 0x000BA6EE = W. W AND 0xFFFF = 0xA6EE; >> 10 = 41. RAY_DIR_Y > 0 with HIT_SIDE = 1, so flip: 63 - 41 = 22. **TEX_X = 22 = 0x16.**

**Worked example B** (the tie; closet pose POS = (0x00058000, 0x00108000), angle 128, COL 160): the globals hold RAY_DIR = (0xB505, 0xB505), DELTA = (0x16A09, 0x16A09), SIDE = (0xB504, 0xB504), STEP = (1, 1), MAP = (5, 16). SIDE_X is **not below** SIDE_Y (equal), so the Y step is taken: SIDE_Y = 0x21F0D, MAP_Y = 17, HIT_SIDE = 1. MAP[17 x 24 + 5] = 5 (a crystal): HIT_CELL = 5, stop after one step. PERP_DIST = 0x21F0D - 0x16A09 = **0xB504**; LINE_H = 0xC80000 / 0xB504 = 282 = **0x11A**. W: PERP_DIST x RAY_DIR_X = 0xB504 x 0xB505: EDX:EAX = 00000000:7FFF5D14, `shrd` 16 gives 0x00007FFF; + POS_X 0x58000 = 0x5FFFF; AND 0xFFFF = 0xFFFF; >> 10 = 63; RAY_DIR_Y > 0 so flip: 63 - 63 = **TEX_X = 0**.

**Worked example C** (HIT_SIDE = 0, no flip; same map, POS = (0x000A0B18, 0x000FB993), angle 107, COL 44): RAY_DIR = (0x0001158C, 0x00003B3A), DELTA = (0xEC20, 0x45287), SIDE = (0xE1E4, 0x13068), MAP = (10, 15). The walk takes 16 steps (X, Y, X x 5, Y, X x 4, Y, X x 3) and ends in cell (23, 18), value 4, after an X step: SIDE_X = 0xCDF84, SIDE_Y = 0xE27FD, HIT_SIDE = 0, HIT_CELL = 4, PERP_DIST = 0xCDF84 - 0xEC20 = 0xBF364 (783,204), LINE_H = 16. W with HIT_SIDE = 0 uses RAY_DIR_Y and POS_Y: 0xBF364 x 0x3B3A = 2:C3CD30A8 (EDX:EAX), `shrd` 16 gives 0x0002C3CD; + POS_Y = 0x00127D60; AND 0xFFFF = 0x7D60; >> 10 = 31. RAY_DIR_X > 0, so no flip: **TEX_X = 31 = 0x1F**.

**Worked example D** (leaving the map; no wall is read): MAP = (23, 5), SIDE = (0x8000, 0x7FFFFFFF), DELTA = (0x10000, 0x7FFFFFFF), STEP = (1, 1), RAY_DIR = (0x10000, 0), POS = (0x178000, 0x58000). SIDE_X is below SIDE_Y: X step, SIDE_X = 0x18000, MAP_X = 24. 24 > 23, so stop **without reading the map** (the byte at 5 x 24 + 24 = 144 would be a different cell, and in image 'rooms' it is a wall with value 3: reading it would give HIT_CELL 3). Results: HIT_SIDE = 0, HIT_CELL = **1**, PERP_DIST = 0x18000 - 0x10000 = 0x8000, LINE_H = 0xC80000 / 0x8000 = 400 (0x190), W = POS_Y + 0 = 0x58000, AND 0xFFFF = 0x8000, >> 10 = 32, RAY_DIR_X > 0 so no flip: TEX_X = 32. MAP_X is **24**, written back as it is; MAP_X = -1 (0xFFFFFFFF) is just as "above 23" in an unsigned compare.

## 6. A suggested plan

**Registers**: ESI = SIDE_X, EDI = SIDE_Y, EBX = MAP_X, EDX = MAP_Y, ECX = the step counter (64 down to 0), EAX = scratch. DELTA and STEP are used straight from memory (R-ABS-ALU-LOAD: `add esi, [DELTA_X]`), so they need no register. Nothing is called, so nothing needs to survive anywhere else.

**Order of the code** (the loop body is about 90 bytes, so every jump in it is a short jump; the ruler gives the distances):

1. Set-up (about 40 bytes): ESI = [SIDE_X], EDI = [SIDE_Y], EBX = [MAP_X], EDX = [MAP_Y] (R-ABS-LOAD, address bytes in section 3); ECX = 64 (R-MOV-IMM32, immediate `40 00 00 00`); dword [HIT_CELL] = 1 (R-ABS-MOV-IMM32, address bytes `70 10 00 00`, immediate `01 00 00 00`).
2. **Loop** (about 89 bytes), label LOOP:
   a. `cmp esi, edi` (R-CMP-RR, destination ESI, source EDI); JAE to YSTEP (R-JAE).
   b. X step: `add esi, [DELTA_X]` (R-ABS-ALU-LOAD, add); `add ebx, [STEP_X]` (same form); dword [HIT_SIDE] = 0 (R-ABS-MOV-IMM32); short jump to CHECK (R-JMP-SHORT).
   c. YSTEP: `add edi, [DELTA_Y]`; `add edx, [STEP_Y]`; dword [HIT_SIDE] = 1.
   d. CHECK: `cmp ebx, 23` (R-CMP-IMM8); JA to EXIT (R-JA); `cmp edx, 23`; JA to EXIT.
   e. Index: EAX = EDX + EDX x 2 (R-LEA-SIB1, base EDX, index EDX, scale x2 = **scale code 1** in the SIB byte: the SIB table uses codes x1 = 0, x2 = 1, x4 = 2, x8 = 3; code 2 would give 5 x EDX; check that the result is 3 x EDX); `shl eax, 3` (R-SHL-IMM; EAX = 24 x MAP_Y); `add eax, ebx` (R-ADD-RR); EAX = byte [eax + MAP] zero-extended (R-DISP-MOVZX-B with base EAX, disp32 `00 20 00 00`); `test eax, eax` (R-TEST-RR); JE to CONT (R-JE); [HIT_CELL] = EAX (R-ABS-STORE-EAX); short jump to EXIT.
   f. CONT: `dec ecx` (R-DEC); JNE to LOOP (R-JNE; a backward jump: 256 minus the distance, the ruler gives it).
3. EXIT (about 24 bytes): [SIDE_X] = ESI, [SIDE_Y] = EDI, [MAP_X] = EBX, [MAP_Y] = EDX (R-ABS-STORE, address bytes in section 3).
4. PERP_DIST (about 44 bytes): `cmp dword [HIT_SIDE], 0` (R-ABS-ALU-IMM8, n = 7); JNE to PY (R-JNE). X case: EAX = ESI (R-MOV-RR); `sub eax, [DELTA_X]` (R-ABS-ALU-LOAD, sub); short jump to CLAMP. PY: EAX = EDI; `sub eax, [DELTA_Y]`. CLAMP: `cmp eax, 0x400` (R-CMP-EAX-IMM, immediate `00 04 00 00`); JAE to PSTORE (R-JAE); EAX = 0x400 (R-MOV-IMM32). PSTORE: [PERP_DIST] = EAX (R-ABS-STORE-EAX).
5. LINE_H (about 25 bytes): ECX = EAX (R-MOV-RR; ECX now holds PERP_DIST for the rest of the module); EAX = 0x00C80000 (R-MOV-IMM32, immediate `00 00 C8 00`); EDX = 0 (R-XOR-RR); `div ecx` (R-DIV: EDX:EAX = 0:0xC80000 before, EAX = quotient after, EDX = remainder); `test eax, eax`; JNE to LSTORE; EAX = 1 (R-MOV-IMM32, immediate `01 00 00 00`); LSTORE: [LINE_H] = EAX (R-ABS-STORE-EAX).
6. TEX_X (about 97 bytes): `cmp dword [HIT_SIDE], 0` (R-ABS-ALU-IMM8); JNE to TY.
   - TX (HIT_SIDE 0): EAX = ECX (R-MOV-RR); `imul dword [RAY_DIR_Y]` (R-ABS-F7, n = 5: EDX:EAX = EAX x [RAY_DIR_Y] signed); `shrd eax, edx, 16` (R-SHRD-IMM, source EDX); `add eax, [POS_Y]` (R-ABS-ALU-LOAD); AND EAX with 0xFFFF (R-AND-EAX-IMM, immediate `FF FF 00 00`); `shr eax, 10` (R-SHR-IMM); `cmp dword [RAY_DIR_X], 0` (R-ABS-ALU-IMM8, n = 7); JGE to TSTORE (R-JGE); XOR EAX with 63 (R-XOR-EAX-IMM, immediate `3F 00 00 00`); short jump to TSTORE.
   - TY (HIT_SIDE 1): first EAX = ECX again (R-MOV-RR: the TX branch's reload is skipped by the JNE, so TY needs its own; without it EAX still holds the LINE_H quotient), then the same as TX with RAY_DIR_X for the product, POS_X for the add, and the flip test `cmp dword [RAY_DIR_Y], 0` with JLE to TSTORE (R-JLE).
   - TSTORE: [TEX_X] = EAX (R-ABS-STORE-EAX); `ret` (R-RET).

**Byte budget**: 40 + 89 + 24 + 44 + 25 + 97 + 1 (ret) = about 320; **about 320 bytes of the 512**, so there is room. Do not shorten anything; do not move code into the unused 200 bytes.

**Card ids you will need**: R-ABS-LOAD, R-ABS-STORE, R-ABS-STORE-EAX, R-ABS-MOV-IMM32, R-ABS-ALU-LOAD, R-ABS-ALU-IMM8, R-ABS-F7, R-DISP-MOVZX-B, R-LEA-SIB1, R-MOV-IMM32, R-MOV-RR, R-CMP-RR, R-CMP-IMM8, R-CMP-EAX-IMM, R-ADD-RR, R-TEST-RR, R-XOR-RR, R-XOR-EAX-IMM, R-AND-EAX-IMM, R-SHL-IMM, R-SHR-IMM, R-SHRD-IMM, R-SHRD-TABLE, R-DIV, R-DEC, R-JB, R-JAE, R-JA, R-JE, R-JNE, R-JGE, R-JLE, R-JMP-SHORT, R-JREL, R-JTAB, R-RET. For checking: R-WARN-IMM8, R-USE-LE.

## 7. The test

`tools/test M20 --describe` prints a very long text (about 1,400 lines, because every image lists its commands). This copy shows the full list of cases of the **first image ('rooms')** and, for the other seven images, only the image line, the contents, fixtures and command-count lines and the "compared with the model" lines. Every line shown is an exact line of the output; run the command to see the rest.

```
Test plan for M20 RAY_DDA (test definition: tools/model/tests/m20.py)
  slot 0x9400, at most 512 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  8 image(s):

  image 'rooms': RAY_DDA in a closed map: a closet with four different walls (axis rays, diagonal ties, clamps) and 29 random rays across the rooms
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1720 bytes at 0xA940
      commands: 242 of at most 320 (END included)
      - the map is copied to MAP
          plus 1 set-up command (COPY)
      - pose (0x00058000, 0x00108000) angle 0 COL 160 (closet, east wall at 0.5)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00058000, 0x00108000) angle 256 COL 160 (closet, south wall at 0.5)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 512 COL 160 (closet, west wall at 0.5)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 768 COL 160 (closet, north wall at 0.5)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 128 COL 160 (closet, diagonal SE: SIDE_X = SIDE_Y, the tie goes to Y)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 384 COL 160 (closet, diagonal SW: SIDE_X = SIDE_Y, the tie goes to Y)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 640 COL 160 (closet, diagonal NW: SIDE_X = SIDE_Y, the tie goes to Y)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 896 COL 160 (closet, diagonal NE: SIDE_X = SIDE_Y, the tie goes to Y)
          plus 2 set-up commands (COPY, FILL)
      - pose (0x0005FFFF, 0x00108000) angle 0 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 3 set-up commands (COPY, FILL, SET)
      - pose (0x00050000, 0x00108000) angle 512 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 3 set-up commands (COPY, FILL, SET)
      - pose (0x00058000, 0x0010FFFF) angle 256 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00058000, 0x00100000) angle 768 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 3 set-up commands (COPY, FILL, SET)
      - pose (0x0005FFFF, 0x0010FFFF) angle 128 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00050000, 0x00100000) angle 640 COL 160 (closet, against a wall: PERP_DIST clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00058000, 0x00108000) angle 0 COL 0
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00058000, 0x00108000) angle 0 COL 319
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00058000, 0x00108000) angle 300 COL 17
          plus 2 set-up commands (COPY, FILL)
      - pose (0x00020000, 0x000C0000) angle 0 COL 160 (axis-parallel, on a grid line: the 0x7FFFFFFF clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0014FFFF, 0x0008FFFF) angle 512 COL 160 (axis-parallel, on a grid line: the 0x7FFFFFFF clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00090000, 0x00020000) angle 256 COL 160 (axis-parallel, on a grid line: the 0x7FFFFFFF clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x000EFFFF, 0x0015FFFF) angle 768 COL 160 (axis-parallel, on a grid line: the 0x7FFFFFFF clamp)
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x000A0B18, 0x000FB993) angle 107 COL 44
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x000215F0, 0x00115731) angle 117 COL 129
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00064DAF, 0x000C20A6) angle 885 COL 43
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x000F57C2, 0x0009DF19) angle 985 COL 180
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0008C065, 0x0008D561) angle 331 COL 241
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00068228, 0x000A1446) angle 945 COL 226
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0001F314, 0x00074597) angle 505 COL 266
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0014D0A8, 0x00046F96) angle 280 COL 265
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0015E68C, 0x0007A0EE) angle 4 COL 12
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0004A94A, 0x000B540B) angle 734 COL 310
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0004A9A2, 0x000AB4D3) angle 197 COL 253
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x001616F9, 0x00018AEE) angle 574 COL 273
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0011E7F5, 0x0014B8DA) angle 354 COL 41
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x000DE522, 0x000E2B67) angle 760 COL 102
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0014730C, 0x0008C26F) angle 409 COL 83
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00025FDB, 0x001330F9) angle 409 COL 100
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00152114, 0x000E65A3) angle 467 COL 22
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0009AA6C, 0x0014283A) angle 913 COL 42
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0001BEE9, 0x000EB317) angle 899 COL 303
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x001607EF, 0x00156CAC) angle 672 COL 6
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x0002BD2E, 0x000FD65E) angle 390 COL 247
          plus 4 set-up commands (COPY, FILL, SET)
      - pose (0x00054390, 0x0016424E) angle 509 COL 32
          plus 4 set-up commands (COPY, FILL, SET)
      - RAY_DDA must not change the map or any other global
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (4789 bytes), differences named by global, table cell or address
        43 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'open': RAY_DDA in a map with an open border: rays that leave the map (MAP_X or MAP_Y = -1 or 24, HIT_CELL = 1) in every direction and through the corners, and rays that hit inner walls
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1720 bytes at 0xA940
      commands: 252 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (4789 bytes), differences named by global, table cell or address
        43 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'synth': RAY_DDA with hand-written inputs: PERP_DIST clamp at 0x3FF/0x400/0x401, LINE_H clamped to 1, SIDE above 0x80000000 (unsigned), equal SIDE (goes to Y), the 64-step limit counted through SIDE, rays that leave the map to the east and north and west
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1360 bytes at 0xA940
      commands: 157 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        37 DUMP(s), byte for byte (3925 bytes), differences named by global, table cell or address
        34 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'face_a': RAY_DDA: TEX_X for 18 columns across a flat wall, for two faces (east wall seen from the west, HIT_SIDE 0, RAY_DIR_X > 0, west wall seen from the east, HIT_SIDE 0, RAY_DIR_X < 0 (TEX_X flipped))
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1440 bytes at 0xA940
      commands: 153 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        39 DUMP(s), byte for byte (4117 bytes), differences named by global, table cell or address
        36 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'face_b': RAY_DDA: TEX_X for 18 columns across a flat wall, for two faces (south wall seen from the north, HIT_SIDE 1, RAY_DIR_Y > 0 (TEX_X flipped), north wall seen from the south, HIT_SIDE 1, RAY_DIR_Y < 0)
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1440 bytes at 0xA940
      commands: 153 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        39 DUMP(s), byte for byte (4117 bytes), differences named by global, table cell or address
        36 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'rand0': RAY_DDA: 43 random rays through the small maze made by the model from seed 5 (all cell values, both faces)
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1720 bytes at 0xA940
      commands: 263 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (4789 bytes), differences named by global, table cell or address
        43 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'rand1': RAY_DDA: 43 random rays through the small maze made by the model from seed 11 (all cell values, both faces)
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1720 bytes at 0xA940
      commands: 263 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (4789 bytes), differences named by global, table cell or address
        43 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'rand2': RAY_DDA: 43 random rays through the small maze made by the model from seed 23 (all cell values, both faces)
      contains: M00, T01, M02
      fixtures: 576 bytes at 0xA700; 1720 bytes at 0xA940
      commands: 263 of at most 320 (END included)
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (4789 bytes), differences named by global, table cell or address
        43 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

Start with `tools/test M20 --image rooms` (small closed map, hand-picked poses), then `open` (rays that leave the map), then `synth` (hand-written boundary cases: PERP_DIST clamp at 0x3FF, 0x400, 0x401; LINE_H 1; SIDE above 0x80000000; equal SIDE; the 64-step limit) and `face_a`, `face_b` (TEX_X on all four wall faces). `rand0`-`rand2` are random rays through random mazes.

**How to read a failure.** After each RAY_DDA call the test dumps 96 bytes from 0x1020 and compares every global by name; the inputs (POS, DIR, PLANE, RAY_DIR, DELTA, STEP, COL) must come back unchanged, and the MAP table is checked too. Real examples:

```
M20 / face_b: FAIL
  checked: BOOT's breadcrumbs BDFVP; 41 output piece(s), 38 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (RAY_DDA: pose (0x000B9A00, 0x0015D000) angle 256 COL 0 (south wall seen from the north, HIT_SIDE 1, RAY_DIR_Y > 0 (TEX_X flipped)))
   1 of 96 bytes at 0x1020 differ (command 7: DUMP 96 bytes at 0x1020 (RAY_DDA: pose (0x000B9A00, 0x0015D000) angle 256 COL 0 (south wall seen from the north, HIT_SIDE 1, RAY_DIR_Y > 0 (TEX_X flipped))))
   TEX_X expected 00000027 got 00000018
   ok: POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X, RAY_DIR_Y, DELTA_X, DELTA_Y, SIDE_X ...
```

This says: in the 'south wall seen from the north' case TEX_X is 0x18 where 0x27 is expected, and 0x18 + 0x27 = 63: the flip 63 - TEX_X is missing for HIT_SIDE = 1, RAY_DIR_Y > 0. Only TEX_X differs, so the walk and the distance are right.

```
M20 / rooms: FAIL
  checked: BOOT's breadcrumbs BDFVP; 48 output piece(s), 45 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (RAY_DDA: pose (0x00058000, 0x00108000) angle 0 COL 160 (closet, east wall at 0.5))
   3 of 96 bytes at 0x1020 differ (command 7: DUMP 96 bytes at 0x1020 (RAY_DDA: pose (0x00058000, 0x00108000) angle 0 COL 160 (closet, east wall at 0.5)))
   PERP_DIST expected 00008000 got 00018000
   LINE_H expected 00000190 got 00000085
   ok: POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X, RAY_DIR_Y, DELTA_X, DELTA_Y, SIDE_X ...
```

This says: PERP_DIST is 0x18000 (which is SIDE_X) where 0x8000 (= SIDE_X - DELTA_X) is expected, and LINE_H is wrong as a result. The subtraction of DELTA in step 5 is missing. TEX_X was not reported, so the one-axis flip and the product still work.

```
M20 / synth: FAIL
  checked: BOOT's breadcrumbs BDFVP; 39 output piece(s), 37 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. C! LINE: a CALL broke the register rules (ESP, direction flag or x87 stack)
   line received: C! 0009EFFC 00000446 00003FFF\n
   ESP after the call: 0009EFFC, 4 bytes lower than BOOT's 0009F000: the pushes and pops of the called code do not balance (it pushed more than it popped, or popped less than it pushed)
   direction flag: SET (EFLAGS bit 10): the code ran std (or restored flags with it set) and never ran cld
   x87 stack: tag word 00003FFF means 1 value(s) left on the x87 register stack: a load (fld, fild, fldpi ...) without the matching store-and-pop (fstp, fistp ...)
   It follows one of these CALLs (TESTRUN prints it right after the call returns):
      command 6: CALL M20 RAY_DDA (b=0x0, c=0x0) - closet, east wall adjacent, the first SIDE_X = 0x0: PERP_DIST = max(0x0, 0x400)
   TESTRUN has restored ESP, cleared the direction flag and run fninit, so the run goes on.
```

This is a different kind of report: it is not about a global but about the call itself. It says: the called code returned with ESP 4 bytes lower than before (a `push` without its `pop`, or a `pop` missing), with the direction flag set (`std` was used or flags were popped with it set) and one value left on the x87 stack. Any of these is a bug in the module; the report names the command (the CALL with its test case) that came right before it. For RAY_DDA the likeliest cause is a stray `push`/`pop` pair that does not balance on one of the paths (the early exit path and the normal path both end in the same `ret`).

If the report is a CRASH (`X` line) with an address inside 0x9400-0x95FF: a jump goes to the wrong place or the code runs past the last instruction (no `ret`). If it is a HANG: the loop never ends: check that ECX is decreased exactly once per step and that the backward jump uses JNE on that result. A divide error means the PERP_DIST clamp was skipped (PERP_DIST = 0).

## 8. Pitfalls

- **Unsigned everywhere in the loop**: SIDE compares with JAE/JB, not JGE/JL (the synth image has SIDE values above 0x80000000), and the map bounds use JA 23, not "JG 23 or JL 0".
- **Equal SIDE goes to the Y step.** `cmp esi, edi` then JAE to the Y part does that; JA would send equal values to the X step.
- **HIT_CELL = 1 is stored before the loop**, not after. The path "left the map" does not write it again; if the store is only in the "found a wall" path, HIT_CELL keeps its old value.
- **The map index is MAP_Y x 24 + MAP_X** (x and y are not interchangeable; 24, not 32). Compute 24 x MAP_Y as 3 x MAP_Y shifted left by 3.
- **Check the bounds before reading the map.** The read at an index outside 0-575 would read other memory; a MAP_X of 24 would read the first cell of the next row.
- **Write back SIDE and MAP after the loop.** The test compares them (they hold the final values).
- **PERP_DIST = SIDE - DELTA of the axis that was stepped last** (HIT_SIDE decides), not the sum and not the other axis.
- **Clamp before dividing.** `div` by 0 is a crash; the clamp to 0x400 makes it impossible. The quotient 0xC80000 / 0x400 = 12800 always fits.
- **EDX must be 0 before `div`** (the product of the previous step leaves it dirty).
- **The 64-bit product is signed and the shift takes the middle**: use `shrd eax, edx, 16` after `imul`; a plain `sar eax, 16` of EAX alone loses the high bits. The register in the reg field of `shrd` is the source (EDX): R-SHRD-TABLE.
- **TEX_X flip uses signed compares of RAY_DIR** (both are signed FX), against the dword at the address, not against a register that was reused.
- **XOR with 63 equals 63 - x only for x in 0-63**, which the AND/shift guarantees. The AND mask 0xFFFF needs an imm32 form (R-WARN-IMM8: an imm8 of FF would be -1).
- Keep ESP balanced; no push is needed; do not use EBP outside call sequences; no x87; do not touch the direction flag.

## 9. Not specified

Nothing about the results is left open. SIDE_X/Y, MAP_X/Y, HIT_SIDE, HIT_CELL, PERP_DIST, LINE_H and TEX_X are compared exactly; every other global must be unchanged. The registers and flags on return are not compared. The scratch block 0x5500-0x553F is never read by the test.
