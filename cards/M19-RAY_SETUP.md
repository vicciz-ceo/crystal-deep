# M19 RAY_SETUP

## 1. Header

- **Module**: M19 RAY_SETUP, wave B. This is one of the hard modules: it has 64-bit products, an unsigned division and three kinds of sign handling. Read sections 5 and 6 slowly, and type the module in the order of section 6.
- **What it is for**: for the screen column COL it works out the direction of the ray (RAY_DIR), how far the ray travels along itself for one grid cell in each axis (DELTA), how far to the first grid line (SIDE), which way it steps (STEP) and the cell the player is in (MAP). RAY_DDA then walks the grid with these values.
- **File**: `src/M19.hex`
- **Slot**: 0x9300 to 0x93FF (256 bytes). Size limit: 256 bytes. The plan in section 6 needs about 180 bytes.
- **Scratch block** (R-SCR-RAY_SETUP): 0x54C0-0x54FF (64 bytes). First dword at 0x54C0, address bytes `C0 54 00 00`. The plan below keeps everything in registers and does not need it.
- **Needs before it can be tested**: M00, T01, M02 and M06 must have passed (MATH makes the CAMX table that this module reads; the test checks MATH first and blames it if CAMX is wrong).

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table). In the plan of section 6 the module also contains one **helper routine** that is called twice; its address is part of the plan, not an entry.

| Entry | Address | Address bytes | CALL (R-ENT-RAY_SETUP-RAY_SETUP) | Registers in |
|---|---|---|---|---|
| RAY_SETUP | 0x9300 | `00 93 00 00` | `BD 00 93 00 00 FF D5` | none (it reads the global COL) |

It ends with `ret` (R-RET). The caller may lose every register except ESP.

## 3. Inputs and outputs

All globals are dwords. Every address below is the **X** address; the Y global is always 4 higher (this is what makes the tip in section 5 work).

| Name | Address (X) | Address bytes | Signed? | Range | Access |
|---|---|---|---|---|---|
| COL | 0x1040 | `40 10 00 00` | unsigned | 0-319 | read |
| CAMX table | 0x3000 | `00 30 00 00` | 320 dwords, signed FX | -65536 to 65536 (CAMX[c] = (2c - 319) x 65536 / 320, rounded) | read; entry c is at 0x3000 + 4 c |
| POS_X (POS_Y at +4) | 0x1020 | `20 10 00 00` | unsigned in practice (the test also uses values beyond the map) | FX 16.16 | read |
| DIR_X (DIR_Y at +4) | 0x102C | `2C 10 00 00` | signed FX | -65536 to 65536 | read |
| PLANE_X (PLANE_Y at +4) | 0x1034 | `34 10 00 00` | signed FX | about -43254 to 43254 | read |
| RAY_DIR_X (RAY_DIR_Y at +4) | 0x1044 | `44 10 00 00` | signed FX | about -108,000 to 108,000 | **written** |
| DELTA_X (DELTA_Y at +4) | 0x104C | `4C 10 00 00` | unsigned FX | 1 to 0x10000000, or 0x7FFFFFFF | **written** |
| SIDE_X (SIDE_Y at +4) | 0x1054 | `54 10 00 00` | unsigned FX | 0 up to about 0x10000000, or 0x7FFFFFFF | **written** |
| STEP_X (STEP_Y at +4) | 0x105C | `5C 10 00 00` | signed | exactly +1 (`01 00 00 00`) or -1 (`FF FF FF FF`) | **written** |
| MAP_X (MAP_Y at +4) | 0x1064 | `64 10 00 00` | signed | POS >> 16 (arithmetic) | **written** |
| every other global (ANGLE, FRAME, STATE, HIT_SIDE, HIT_CELL, PERP_DIST ...) | | | | | left unchanged (the test dumps 76 bytes from 0x1020 to 0x106B) |

The eight X addresses of the **routine** (the ones you type in `[ebx + address]`) as bytes: POS `20 10 00 00`, DIR `2C 10 00 00`, PLANE `34 10 00 00`, RAY_DIR `44 10 00 00`, DELTA `4C 10 00 00`, SIDE `54 10 00 00`, STEP `5C 10 00 00`, MAP `64 10 00 00`. CAMX is `00 30 00 00`, COL is `40 10 00 00`.

Jump conditions, one per compare:

| Compare | Meaning | Jump |
|---|---|---|
| ECX (the absolute value of RAY_DIR) against 16 | below 16, **unsigned** | JB (R-JB); JAE (R-JAE) for "16 or more" |
| the sign of RAY_DIR (after `test`) | negative = signed | JS / JNS (R-JS, R-JNS) |
| ECX after the `neg` | the unsigned compare with 16 is correct for every value, including 0x80000000 (which stays negative as a signed number) | JB |

The three products: `RAY_DIR` uses PLANE x cam, which is **signed** (R-IMUL1: EDX:EAX = EAX x register); SIDE uses (frac x DELTA), which is **unsigned** (R-MUL: EDX:EAX = EAX x register). The division is **unsigned** (R-DIV).

## 4. Calls it makes

None to other modules. (It calls its own helper twice, see section 6.)

## 5. What it does

DESIGN.md section 9, verbatim:

> **RAY_SETUP** (for column COL):
> - cam = CAMX[COL].
> - RAY_DIR_X = DIR_X + ((PLANE_X × cam) >> 16); RAY_DIR_Y = DIR_Y + ((PLANE_Y × cam) >> 16). Signed 64-bit products.
> - DELTA_X = 0x7FFFFFFF if |RAY_DIR_X| < 16, else floor(2^32 / |RAY_DIR_X|) (EDX = 1, EAX = 0, unsigned `div`). Same for Y.
> - MAP_X = POS_X >> 16; MAP_Y = POS_Y >> 16.
> - If RAY_DIR_X < 0: STEP_X = −1, SIDE_X = ((POS_X & 0xFFFF) × DELTA_X) >> 16; else STEP_X = +1, SIDE_X = ((0x10000 − (POS_X & 0xFFFF)) × DELTA_X) >> 16. Unsigned 64-bit products. Same for Y.
> - If |RAY_DIR_X| < 16, SIDE_X = 0x7FFFFFFF as well (overriding the line above), so that an axis-parallel ray never steps along the axis it does not move on. Same for Y. (The two axes are never both below 16.)
> - Tip: X and Y use the same code with addresses 4 apart (POS, DIR, PLANE, RAY_DIR, DELTA, SIDE, STEP, MAP), so one routine addressed through `[ebx + address]` can run twice, with EBX = 0 and EBX = 4.

The same as numbered steps for ONE axis (the routine does this for X when EBX = 0 and for Y when EBX = 4; "axis" below stands for X or Y):

1. cam = CAMX[COL] (the dword at 0x3000 + 4 x COL).
2. The 64-bit signed product PLANE[axis] x cam sits in EDX:EAX (R-IMUL1; EAX = PLANE, the other factor in any other register). Take bits 16 to 47 of it: `shrd eax, edx, 16` (R-SHRD-IMM: EAX = low 32 bits of EDX:EAX >> 16; the register in the reg field of the ModR/M byte is the **source**, EDX). Add DIR[axis] (32-bit add, wraps). Store the sum as RAY_DIR[axis]. Call this value rd.
3. m = |rd|: copy rd to a second register, test it, negate it if negative. (rd = 0x80000000 stays 0x80000000, which is still "16 or more" as an unsigned compare: that is why the compare with 16 must be unsigned.)
4. If m < 16 (unsigned): DELTA = 0x7FFFFFFF. Otherwise DELTA = floor(2^32 / m): set EDX = 1, EAX = 0, then `div` by m (R-DIV: EAX = quotient, EDX = remainder). The quotient always fits in 32 bits because m >= 16 gives at most 0x10000000.
5. Store DELTA. Keep a copy in a register (the plan uses ESI).
6. frac = POS[axis] AND 0xFFFF (use an imm32 mask: R-AND-EAX-IMM; the imm8 forms are sign-extended: R-WARN-IMM8).
7. If rd < 0: STEP = -1 (store the dword `FF FF FF FF`) and the multiplier is frac. Otherwise STEP = +1 (store `01 00 00 00`) and the multiplier is 0x10000 - frac (`00 00 01 00` is 0x10000; with frac = 0 the multiplier is 0x10000, not 0).
8. EDX:EAX = multiplier x DELTA, unsigned (R-MUL, the other factor in ESI). SIDE = `shrd eax, edx, 16` (bits 16-47). The product can have more than 32 bits, so the high half must come from EDX; a plain `shr eax, 16` loses it.
9. If m < 16: SIDE = 0x7FFFFFFF, replacing what step 8 gave (do the compare again, it is cheap).
10. Store SIDE.
11. MAP[axis] = POS[axis] >> 16 with an **arithmetic** shift (R-SAR-IMM), stored as dword.

**Worked example 1** (both axes; angle 900, POS = (0x00054000, 0x0007C000) = (5.25, 7.75), COL = 37; DIR = (0x0000B968, 0xFFFF4F7A), PLANE = (0x00007481, 0x00007A5E); cam = CAMX[37] = -50381 = 0xFFFF3B33):

| | X axis (EBX = 0) | Y axis (EBX = 4) |
|---|---|---|
| step 2 product | 29825 x -50381 = -1,502,613,325: EDX:EAX = FFFFFFFF:A66FF0B3 | 31326 x -50381 = -1,578,235,206: EDX:EAX = FFFFFFFF:A1EE0ABA |
| `shrd` 16 | 0xFFFFA66F (-22929) | 0xFFFFA1EE (-24082) |
| + DIR | + 47464 = **RAY_DIR_X = 24535 = 0x00005FD7** | + (-45190) = **RAY_DIR_Y = -69272 = 0xFFFEF168** |
| step 3 | m = 24535, not below 16 | m = 69272 |
| step 4 | DELTA_X = floor(2^32 / 24535) = **175054 = 0x0002ABCE** (EDX:EAX = 00000001:00000000 before `div`) | DELTA_Y = **62001 = 0x0000F231** |
| step 6 | frac = 0x54000 AND 0xFFFF = 0x4000 | frac = 0x7C000 AND 0xFFFF = 0xC000 |
| step 7 | rd >= 0: STEP_X = +1, multiplier 0x10000 - 0x4000 = 0xC000 | rd < 0: STEP_Y = -1, multiplier = frac = 0xC000 |
| step 8 | 0xC000 x 175054: EDX:EAX = 00000002:00DA8000; `shrd` 16 gives **SIDE_X = 0x000200DA** | 0xC000 x 62001: EDX:EAX = 00000000:B5A4C000; `shrd` 16 gives **SIDE_Y = 0x0000B5A4** |
| step 11 | **MAP_X = 0x54000 >> 16 = 5** | **MAP_Y = 0x7C000 >> 16 = 7** |

**Worked example 2** (the sentinel; angle 0, POS = (0x0003FFFF, 0x0008FFFF), COL = 160 so cam = 0 and RAY_DIR = DIR = (0x00010000, 0)): for Y, rd = 0, m = 0 < 16, so DELTA_Y = 0x7FFFFFFF (no `div` is executed at all). STEP_Y = +1 (rd = 0 is not negative). Step 8 would give ((0x10000 - 0xFFFF) x 0x7FFFFFFF) >> 16 = 0x7FFF, **but** step 9 replaces it: **SIDE_Y = 0x7FFFFFFF**. For X: RAY_DIR_X = 65536, DELTA_X = 0x10000, STEP_X = +1, SIDE_X = ((0x10000 - 0xFFFF) x 0x10000) >> 16 = 1.

## 6. A suggested plan

**Layout** (the main part is short; the helper does all the work):

| Part | Address | What |
|---|---|---|
| main | 0x9300 | EBX = 0 (R-XOR-RR); call the helper (R-CALL-SEQ, helper address bytes `16 93 00 00`); EBX = 4 (R-MOV-IMM32, immediate `04 00 00 00`); call the helper again; `ret` (R-RET). 22 bytes in all, so the helper starts at 0x9316 = bytes `16 93 00 00`. |
| helper | 0x9316 | the eleven steps of section 5 for one axis, ending with `ret`. Estimated 155 bytes. |

Check the helper address with the ruler (`tools/build ruler src/M19.hex`; read the address of the first helper line). If you change the main part, change the address bytes in both call sequences.

**EBX must not be changed anywhere in the helper** (the helper does not call anything, so nothing else touches it). Every access to POS, DIR, PLANE, RAY_DIR, DELTA, SIDE, STEP and MAP is a `[ebx + disp32]` form (R-DISP-LOAD, R-DISP-STORE, R-DISP-ALU-LOAD, R-DISP-MOV-IMM32) whose disp32 is always the **X address** from section 3. Only COL and CAMX are addressed without EBX. R-MEM-DISP has the ModR/M byte for every register with base EBX (the column of base EBX); R-USE-MODRM shows how to read it.

**Registers in the helper**: EDI = cam first, then rd; ECX = m (|rd|); ESI = DELTA; EAX and EDX = the working pair; EBX = 0 or 4 (never changed).

**Order of the code** (all jumps are short; the ruler gives every distance):

1. EAX = COL (R-ABS-LOAD-EAX). EDI = dword [EAX x 4 + CAMX] (R-SIB0-LOAD with R-SIB-NOBASE, disp32 `00 30 00 00`; scale x4 = **scale code 2** in the SIB byte: the SIB table uses codes x1 = 0, x2 = 1, x4 = 2, x8 = 3). About 12 bytes.
2. EAX = [ebx + PLANE]; EDX:EAX = EAX x EDI signed (R-IMUL1); `shrd` EAX, EDX, 16 (R-SHRD-IMM; source EDX, destination EAX); EAX = EAX + [ebx + DIR] (R-DISP-ALU-LOAD, opcode for add); [ebx + RAY_DIR] = EAX (R-DISP-STORE). About 24 bytes.
3. EDI = EAX and ECX = EAX (R-MOV-RR twice); `test ecx, ecx` (R-TEST-RR); JNS over the next instruction (R-JNS); `neg ecx` (R-NEG). About 10 bytes.
4. EAX = 0x7FFFFFFF (R-MOV-IMM32, bytes `FF FF FF 7F`); compare ECX with 16 (R-CMP-IMM8; a small positive imm8 is fine); JB to step 5 (R-JB); EDX = 1 (R-MOV-IMM32, immediate `01 00 00 00`); EAX = 0 (R-XOR-RR); `div ecx` (R-DIV). About 19 bytes.
5. [ebx + DELTA] = EAX (R-DISP-STORE); ESI = EAX (R-MOV-RR). About 8 bytes.
6. EAX = [ebx + POS] (R-DISP-LOAD); EAX = EAX AND 0xFFFF (R-AND-EAX-IMM, immediate `FF FF 00 00`). About 11 bytes.
7. `test edi, edi` (R-TEST-RR); JNS to the "positive" part (R-JNS). Negative part: [ebx + STEP] = `FF FF FF FF` (R-DISP-MOV-IMM32), then a short jump over the positive part (R-JMP-SHORT). Positive part: [ebx + STEP] = 1 (R-DISP-MOV-IMM32); EAX = 0 - EAX (R-NEG); EAX = EAX + 0x10000 (R-ADD-EAX-IMM, immediate `00 00 01 00`). About 33 bytes.
8. `mul esi` (R-MUL; EDX:EAX = EAX x ESI unsigned); `shrd` EAX, EDX, 16 (R-SHRD-IMM). About 6 bytes.
9. Compare ECX with 16 (R-CMP-IMM8); JAE past the next instruction (R-JAE); EAX = 0x7FFFFFFF (R-MOV-IMM32). About 10 bytes.
10. [ebx + SIDE] = EAX (R-DISP-STORE). 6 bytes.
11. EAX = [ebx + POS] (R-DISP-LOAD); `sar` EAX, 16 (R-SAR-IMM, count 16 = `10`); [ebx + MAP] = EAX (R-DISP-STORE). About 15 bytes.
12. `ret` (R-RET). 1 byte.

**Byte budget**: 22 (main) + 155 (helper) = about 177 bytes of 256. If a part grows by a few bytes, nothing else changes except the helper address bytes in the two calls.

**Card ids you will need**: R-ABS-LOAD-EAX, R-SIB0-LOAD, R-SIB-NOBASE, R-DISP-LOAD, R-DISP-STORE, R-DISP-ALU-LOAD, R-DISP-MOV-IMM32, R-MEM-DISP, R-IMUL1, R-MUL, R-DIV, R-SHRD-IMM, R-SHRD-TABLE, R-SAR-IMM, R-NEG, R-MOV-RR, R-XOR-RR, R-TEST-RR, R-AND-EAX-IMM, R-ADD-EAX-IMM, R-MOV-IMM32, R-CMP-IMM8, R-JB, R-JAE, R-JS, R-JNS, R-JMP-SHORT, R-JREL, R-CALL-SEQ, R-RET. For checking: R-WARN-IMM8, R-USE-LE.

## 7. The test

`tools/test M19 --describe` prints the following (the numbered command lines under each heading are left out of this copy to keep the card short; run the command to see every line):

```
Test plan for M19 RAY_SETUP (test definition: tools/model/tests/m19.py)
  slot 0x9300, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M06
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  10 image(s):

  image 'thresh': RAY_SETUP at the thresholds: |RAY_DIR| 15 and 16 (sentinel 0x7FFFFFFF), both signs, both axes, and DELTA for round, awkward, large and small directions
      contains: M00, T01, M02, M06
      commands: 207 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - |RAY_DIR_X| just below and just at 16 (COL 160, so RAY_DIR = DIR): sentinel below, real DELTA at 16
          plus 26 set-up commands (FILL, SET)
      - the same on the Y axis
          plus 13 set-up commands (FILL, SET)
      - the sentinel with POS fractions 0 and 0xFFFF (SIDE would be tiny without the override)
          plus 31 set-up commands (FILL, SET)
      - DELTA = floor(2^32 / |RAY_DIR|) for round and awkward values, both signs
          plus 52 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        42 DUMP(s), byte for byte (4396 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        42 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'borders': RAY_SETUP with POS at exact cell borders, in the first and last cells and beyond, and COL 0, 1, 159-161, 318, 319
      contains: M00, T01, M02, M06
      commands: 199 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - POS at the first and the last cell, at exact cell borders and one step either side (MAP = POS >> 16)
          plus 126 set-up commands (FILL, SET)
      - COL 0, 1, 159, 160, 161, 318, 319 with a PLANE of both signs and a unit-length DIR
          plus 20 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        26 DUMP(s), byte for byte (3180 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        26 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'axis0': RAY_SETUP for the axis-parallel angles 0 and 256 at COL 0, 160, 319, with the player at cell borders (fractions 0x0000, 0xFFFF), mixed and at the cell centre
      contains: M00, T01, M02, M06
      commands: 167 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - angle 0: DIR = (0x00010000, 0x00000000)
          plus 52 set-up commands (FILL, SET)
      - angle 256: DIR = (0x00000000, 0x00010000)
          plus 52 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        31 DUMP(s), byte for byte (3560 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'axis1': RAY_SETUP for the axis-parallel angles 512 and 768 at COL 0, 160, 319, with the player at cell borders (fractions 0x0000, 0xFFFF), mixed and at the cell centre
      contains: M00, T01, M02, M06
      commands: 167 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - angle 512: DIR = (0xFFFF0000, 0x00000000)
          plus 52 set-up commands (FILL, SET)
      - angle 768: DIR = (0x00000000, 0xFFFF0000)
          plus 52 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        31 DUMP(s), byte for byte (3560 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'poses_a': RAY_SETUP at 8 oblique poses (angle and position with irregular fractions) in all four quadrants, at 9 columns each
      contains: M00, T01, M02, M06
      commands: 243 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - angle 13 at (0x00010111, 0x00047001)
          plus 14 set-up commands (SET)
      - angle 155 at (0x000B578B, 0x001224E3)
          plus 14 set-up commands (SET)
      - angle 297 at (0x0015AE05, 0x0009D9C5)
          plus 14 set-up commands (SET)
      - angle 439 at (0x0008047F, 0x00178EA7)
          plus 14 set-up commands (SET)
      - angle 581 at (0x00125AF9, 0x000E4389)
          plus 14 set-up commands (SET)
      - angle 723 at (0x0005B173, 0x0005F86B)
          plus 14 set-up commands (SET)
      - angle 865 at (0x000F07ED, 0x0013AD4D)
          plus 14 set-up commands (SET)
      - angle 1007 at (0x00025E67, 0x000A622F)
          plus 14 set-up commands (SET)
      compared with the model: the serial text of every command in order
        65 DUMP(s), byte for byte (6144 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        65 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'poses_b': RAY_SETUP at 8 oblique poses (angle and position with irregular fractions) in all four quadrants, at 9 columns each
      contains: M00, T01, M02, M06
      commands: 243 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - angle 89 at (0x00062C4E, 0x000BCA72)
          plus 14 set-up commands (SET)
      - angle 231 at (0x001082C8, 0x00027F54)
          plus 14 set-up commands (SET)
      - angle 373 at (0x0003D942, 0x00103436)
          plus 14 set-up commands (SET)
      - angle 515 at (0x000D2FBC, 0x0007E918)
          plus 14 set-up commands (SET)
      - angle 657 at (0x00178636, 0x00159DFA)
          plus 14 set-up commands (SET)
      - angle 799 at (0x000ADCB0, 0x000C52DC)
          plus 14 set-up commands (SET)
      - angle 941 at (0x0014332A, 0x000307BE)
          plus 14 set-up commands (SET)
      - angle 59 at (0x000789A4, 0x0011BCA0)
          plus 14 set-up commands (SET)
      compared with the model: the serial text of every command in order
        65 DUMP(s), byte for byte (6144 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        65 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'col0': RAY_SETUP for the columns c = 0 mod 4 (80 columns, 0-319 all covered by col0-col3), angle 53, POS = (0x00059E37, 0x00151B8F)
      contains: M00, T01, M02, M06
      commands: 249 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - RAY_SETUP cases
          plus 6 set-up commands (SET)
      - columns 0, 4, ... 316
          plus 80 set-up commands (SET)
      compared with the model: the serial text of every command in order
        81 DUMP(s), byte for byte (7360 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        81 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'col1': RAY_SETUP for the columns c = 1 mod 4 (80 columns, 0-319 all covered by col0-col3), angle 311, POS = (0x00114C21, 0x0008D3A0)
      contains: M00, T01, M02, M06
      commands: 249 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - RAY_SETUP cases
          plus 6 set-up commands (SET)
      - columns 1, 5, ... 317
          plus 80 set-up commands (SET)
      compared with the model: the serial text of every command in order
        81 DUMP(s), byte for byte (7360 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        81 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'col2': RAY_SETUP for the columns c = 2 mod 4 (80 columns, 0-319 all covered by col0-col3), angle 589, POS = (0x000C7777, 0x000D0A55)
      contains: M00, T01, M02, M06
      commands: 249 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - RAY_SETUP cases
          plus 6 set-up commands (SET)
      - columns 2, 6, ... 318
          plus 80 set-up commands (SET)
      compared with the model: the serial text of every command in order
        81 DUMP(s), byte for byte (7360 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        81 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'col3': RAY_SETUP for the columns c = 3 mod 4 (80 columns, 0-319 all covered by col0-col3), angle 861, POS = (0x0002F00D, 0x00035EED)
      contains: M00, T01, M02, M06
      commands: 249 of at most 320 (END included)
      - MATH makes CAMX; it must be right before RAY_SETUP is judged (preflight)
      - RAY_SETUP cases
          plus 6 set-up commands (SET)
      - columns 3, 7, ... 319
          plus 80 set-up commands (SET)
      compared with the model: the serial text of every command in order
        81 DUMP(s), byte for byte (7360 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        81 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

Start with the smallest image that shows your first mistake: `tools/test M19 --image thresh` has the boundary cases (|RAY_DIR| 15 and 16), `axis0` and `axis1` have rays parallel to an axis (the sentinel), `poses_a`/`poses_b`/`col0`-`col3` have ordinary rays at many positions.

**How to read a failure.** After each RAY_SETUP call the test dumps 76 bytes from 0x1020 (POS_X ... MAP_Y) and compares every global by name. The inputs (POS, ANGLE, DIR, PLANE, COL) must come back unchanged; the eight results are compared exactly. Real examples:

```
M19 / thresh: FAIL
  checked: BOOT's breadcrumbs BDFVP; 44 output piece(s), 41 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (RAY_SETUP: RAY_DIR_X = 16, RAY_DIR_Y = 1.0)
   1 of 76 bytes at 0x1020 differ (command 24: DUMP 76 bytes at 0x1020 (RAY_SETUP: RAY_DIR_X = 16, RAY_DIR_Y = 1.0))
   DELTA_X expected 10000000 got 00000000
   ok: POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X, RAY_DIR_Y, DELTA_Y, SIDE_X, SIDE_Y ...
```

This says: for |RAY_DIR_X| = 16 (the smallest value that must use a real division) DELTA_X came out 0 instead of 0x10000000 = 2^32 / 16. The quotient 0 means the dividend was not 2^32: EDX was not 1 (or EAX not 0) when `div` ran. The other globals of that call are right, so steps 1-3 and 6-11 are fine.

```
M19 / axis0: FAIL
  checked: BOOT's breadcrumbs BDFVP; 33 output piece(s), 30 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (RAY_SETUP: angle 0, COL 160, POS = (3 + 0x0000, 8 + 0x0000))
   3 of 76 bytes at 0x1020 differ (command 12: DUMP 76 bytes at 0x1020 (RAY_SETUP: angle 0, COL 160, POS = (3 + 0x0000, 8 + 0x0000)))
   SIDE_Y expected 7FFFFFFF got 00007FFF
   ok: POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X, RAY_DIR_Y, DELTA_X, DELTA_Y, SIDE_X ...
```

This says: SIDE_Y came out 0x00007FFF where the sentinel 0x7FFFFFFF is expected. That is the number step 8 computes, so step 9 (the override after the product) is missing or tests the wrong register. (DELTA_Y was right, so the compare in step 4 works.)

```
M19 / col0: FAIL
  checked: BOOT's breadcrumbs BDFVP; 83 output piece(s), 80 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (RAY_SETUP: COL 4)
   4 of 76 bytes at 0x1020 differ (command 14: DUMP 76 bytes at 0x1020 (RAY_SETUP: COL 4))
   STEP_Y expected FFFFFFFF got 00000001
   ok: POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X, RAY_DIR_Y, DELTA_X, DELTA_Y, SIDE_X ...
```

This says: STEP_Y is +1 where -1 is expected while STEP_X was fine: the sign test of the second run looked at a stale register (for instance the value of the X run), or the negative part stores 1 instead of the dword -1. The failure shows only the first differing global; fix it and run again, because the next one may be hidden behind it.

A line starting with `C!` means ESP, the direction flag or the x87 stack changed; for this module the likely cause is a push without a pop or a `ret` reached with something on the stack. A CRASH report that names a divide error (0) with an address inside 0x9300-0x93FF means a `div` got a divisor of 0 or a quotient that does not fit in 32 bits: the divisor must be m >= 16, never 0, and EDX must be exactly 1.

## 8. Pitfalls

- **The compare with 16 is unsigned.** m = |rd| can be 0x80000000; a signed compare would call it below 16.
- **Do not forget `div` needs EDX:EAX = 1:0.** `xor edx, edx` (the usual habit) gives the wrong DELTA, usually 0. The dividend is 2^32, which is EDX = 1, EAX = 0.
- **`div` and `mul` change EDX.** After step 8 EDX holds the high half; ECX (m) and ESI (DELTA) are not touched by `mul` and `div` by ECX leaves ECX alone; EBX must never be used as a scratch register.
- **The X and Y runs share code; EBX is the only difference.** Do not put an absolute address of a Y global anywhere in the helper. If one X global is addressed with an absolute form, the Y run overwrites the X result.
- **Disp32 is the X address in every EBX form**: POS_X `20 10 00 00`, not POS_Y. A disp32 of the Y address makes the second run read 4 bytes too far (into the next global).
- **`shrd` direction**: the register in the reg field is the source (R-SHRD-TABLE). `shrd eax, edx, 16` means EAX = bits 16..47 of EDX:EAX. Swapped registers give wrong values that look random.
- **Signed versus unsigned products**: step 2 uses the signed one-operand multiply (R-IMUL1), step 8 the unsigned (R-MUL). Swapped, step 2 breaks for negative PLANE or cam, step 8 breaks only when DELTA >= 0x80000000 (the sentinel), which is exactly the case the override then hides, so the error appears only in the thresholds image.
- **STEP is a dword**: -1 is the four bytes `FF FF FF FF`. A byte store leaves the upper bytes at their old value.
- **The multiplier for positive rd is 0x10000 - frac**, which is 0x10000 when frac = 0. Using `not` instead of `neg` gives one too few.
- **MAP uses `sar`**, not `shr`: a POS above 0x80000000 would be wrong otherwise (the test goes beyond the map).
- Do not use EBP except in call sequences (R-CONV-EBP). Do not leave anything on the stack.
- No x87, no direction-flag use.

## 9. Not specified

Nothing about the results is left open: RAY_DIR_X/Y, DELTA_X/Y, SIDE_X/Y, STEP_X/Y and MAP_X/Y are compared exactly after every call. The inputs must come back unchanged. The values of EAX-EDI and the flags on return are not compared. The scratch block 0x54C0-0x54FF is never read by the test.
