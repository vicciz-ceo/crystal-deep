# M22 RENDER_FRAME

## 1. Header

**What it is for.** RENDER_FRAME draws one whole 3D view into BACKBUF: first the ceiling and floor, then one vertical wall slice for each of the 320 screen columns. It is the small loop that ties the renderer's four modules together, so it makes no calculation of its own.

| | |
|---|---|
| Wave | C |
| File | `src/M22.hex` |
| Slot | 0x9800 to 0x98FF (256 bytes at most; this module needs about 60) |
| Scratch block | 0x5580-0x55BF, first dword 80 55 00 00 (R-SCR-RENDER_FRAME). This module needs none: nothing has to be kept anywhere except in COL. |
| Must have passed before you start | M00, T01, M02, M06, M07, M11 to M17, M18, M19, M20, M21, M23 (the test image contains them all) |

Read first: `cards/HOW-TO-WORK.md`, `cards/REFERENCE.md`, DESIGN.md sections 3, 6, 7, 8 and the RENDER_FRAME, RAY_SETUP, RAY_DDA and COLUMN_DRAW parts of section 9.

## 2. Entries

One entry: the code starts at the first byte of the slot (R-CONV-STUB: a one-entry module has no stub table).

| Entry | Address | Address bytes | CALL bytes (R-ENT-RENDER_FRAME-RENDER_FRAME) | Registers in |
|---|---|---|---|---|
| RENDER_FRAME (+0) | 0x9800 | 00 98 00 00 | `BD 00 98 00 00 FF D5` | none (every input is a global) |

Return with `ret` (R-RET). ESP must be the same on return as on entry (push nothing), the direction flag stays clear and the x87 stack stays empty (you use no x87 instruction).

## 3. Inputs and outputs

This module itself touches one global. The ray globals are written by the three modules it calls; they are listed so that you know what the test looks at afterwards.

| Name | Address | Address bytes | Size | Signed? | Range | What this module does |
|---|---|---|---|---|---|---|
| COL | 0x1040 | 40 10 00 00 | dword | unsigned | 0 to 319 while drawing | **written** (it is the loop counter; the three callees read it). After the call: not specified, leave it as you like (it ends as 320 if you count up and test afterwards) |
| POS_X, POS_Y | 0x1020, 0x1024 | 20 10 00 00 ; 24 10 00 00 | dword | signed FX | 1.0 and up | left unchanged (read by RAY_SETUP, RAY_DDA) |
| ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y | 0x1028 to 0x1038 | | dword | signed | | left unchanged (CAMERA made them before; RENDER_FRAME does not call CAMERA) |
| GATE_OPEN | 0x1014 | 14 10 00 00 | dword | unsigned | 0 or 1 | left unchanged (read by COLUMN_DRAW) |
| RAY_DIR_X to TEX_X | 0x1044 to 0x107C | | dword | mixed | | **written by the callees, not by you.** After the call they must hold what the last column (319) left in them; the test compares them with the model. Do not write them and do not save and restore them |
| MAP (0x2000), CAMX (0x3000), SIN (0x4000), SHADE (0x10000), TEX (0x31000 to 0x37FFF) | | | | | | read by the callees only |
| BACKBUF | 0x20000 | 00 00 02 00 | 64,000 bytes | | | written by BACKGROUND and COLUMN_DRAW only; the test checks 640 guard bytes before and after BACKBUF stay untouched |
| every other global (STATE, CRYSTALS, KEYS, FRAME ...) | | | | | | left unchanged |

**Jump conditions.** The only compare is the loop test on COL, which is never negative: `cmp dword [COL], 320`, then **JB** (unsigned, R-JB) to repeat. 320 = 0x140 = 40 01 00 00 as a dword. (The imm8 forms cannot hold 320: use R-ABS-ALU-IMM32.)

## 4. Calls it makes

Every callee may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags. None of them changes ESP, COL, or the inputs above.

| Callee | CALL bytes | Needs set first | What it changes |
|---|---|---|---|
| BACKGROUND (M18) | `BD 00 92 00 00 FF D5` | nothing | writes all 64,000 bytes of BACKBUF (ceiling and floor) |
| RAY_SETUP (M19) | `BD 00 93 00 00 FF D5` | COL = the column to draw, POS, DIR, PLANE, CAMX | RAY_DIR_X/Y, DELTA_X/Y, MAP_X/Y, STEP_X/Y, SIDE_X/Y |
| RAY_DDA (M20) | `BD 00 94 00 00 FF D5` | everything RAY_SETUP wrote, MAP | SIDE_X/Y, MAP_X/Y, HIT_SIDE, HIT_CELL, PERP_DIST, LINE_H, TEX_X |
| COLUMN_DRAW (M21) | `BD 00 96 00 00 FF D5` | everything RAY_DDA wrote, COL, GATE_OPEN, SHADE, TEX | writes the wall slice of column COL into BACKBUF |

## 5. What it does

DESIGN.md section 9, verbatim:

> **RENDER_FRAME**: call BACKGROUND; then for COL = 0–319: RAY_SETUP, RAY_DDA, COLUMN_DRAW.

The same as numbered steps:

1. Call BACKGROUND (once, first: it overwrites the whole of BACKBUF, so anything drawn before it would vanish).
2. Set COL = 0.
3. Call RAY_SETUP, then RAY_DDA, then COLUMN_DRAW, in this order, with COL unchanged between the three calls.
4. Add 1 to COL.
5. If COL is below 320, go back to step 3. Otherwise return. (Columns drawn: 0, 1, 2, ..., 319: that is 320 passes.)

**Worked example** (computed with `tools/model`; the test's `gallery` frame 1: POS_X = 6.5 = 0x00068000 = 00 80 06 00, POS_Y = 10.5 = 0x000A8000, ANGLE = 0, GATE_OPEN = 0, after CAMERA: DIR_X = 0x00010000, DIR_Y = 0, PLANE_X = 0, PLANE_Y = 0x0000A8F6). The wall in front is a lineup wall at x = 12.

| After step | COL | What the callees leave behind |
|---|---|---|
| 1 (BACKGROUND) | not set yet | every pixel of BACKBUF row y is 196 + ((99 - y) >> 3) for y = 0 to 99 (row 0 = 208, row 99 = 196) and 3 + ((y - 100) >> 3) for y = 100 to 199 (row 100 = 3, row 199 = 15) |
| 3, pass COL = 0 | 0 | RAY_DIR_X = 65536, RAY_DIR_Y = -43254, HIT_SIDE = 0, HIT_CELL = 2 (brick), PERP_DIST = 0x00058000 (5.5 cells), LINE_H = 0x24 (36 pixels), TEX_X = 0x37. Column 0 pixels: y = 0: 208, y = 50: 202, y = 100: 38, y = 150: 9, y = 199: 15 |
| 4 | 1 | |
| 3, pass COL = 160 | 160 | RAY_DIR_X = 65536, RAY_DIR_Y = 0, DELTA_Y = SIDE_Y = 0x7FFFFFFF (the ray runs along x), HIT_CELL = 3 (wood), PERP_DIST = 0x00058000, LINE_H = 0x24, TEX_X = 0x20. Column 160 pixels: y = 0: 208, y = 50: 202, y = 100: 64, y = 150: 9, y = 199: 15 |
| 3, pass COL = 319 | 319 | RAY_DIR_Y = 42983 (0x0000A7E7), MAP_Y = 14, HIT_CELL = 5 (crystal), PERP_DIST = 0x00058000, LINE_H = 0x24, TEX_X = 6. Column 319 pixels: y = 100: 151 |
| 4 | 320 | the loop test fails: return |

After the return the ray globals hold the column-319 values of the last row; COL holds 320 (or whatever your loop leaves: not compared).

## 6. A suggested plan

Nothing has to survive a call except the column number, and the column number already lives in the global COL, which the callees read and never write (DESIGN.md sections 8 and 9). So **no register holds anything across a call**: load nothing before the calls and store nothing after them.

Order of the code (about 57 bytes in all):

| Part | What | Bytes |
|---|---|---|
| 1 | call BACKGROUND (the CALL bytes of section 4) | 7 |
| 2 | COL = 0: `mov dword [COL], 0` (R-ABS-MOV-IMM32 with the COL address bytes 40 10 00 00) | 10 |
| 3 | **loop head**: the CALL of RAY_SETUP, of RAY_DDA, of COLUMN_DRAW | 21 |
| 4 | `inc dword [COL]` (R-ABS-INC) | 6 |
| 5 | `cmp dword [COL], 320` (R-ABS-ALU-IMM32, /7) | 10 |
| 6 | `jb` back to the loop head (R-JB). The distance back is the size of parts 3 to 6 together, 39 bytes with the sizes above: read it from the ruler (next instruction's +offset minus the loop head's +offset) and look it up in R-JTAB-TABLES, see R-JEX | 2 |
| 7 | `ret` (R-RET) | 1 |

Card ids you will need: R-ENT rows (section 4), R-ABS-MOV-IMM32, R-ABS-INC, R-ABS-ALU-IMM32, R-JB, R-JTAB-TABLES, R-RET, R-JEX. If you are over 100 bytes, something is wrong.

Because the loop is a plain counted loop with a backward jump, there is no forward jump at all in this module.

## 7. The test

`tools/test M22 --describe` (the numbered command lines of every case are left out here; run the command yourself to see them):

```
Test plan for M22 RENDER_FRAME (test definition: tools/model/tests/m22.py)
  slot 0x9800, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M06, M07, M11, M12, M13, M14, M15, M16, M17, M18, M19, M20, M21, M23
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'gallery': RENDER_FRAME in a closed test map: all six cell kinds, four directions and oblique views, the gate sealed and open, right against a wall (clamped distance), a long corridor (fog)
      contains: M00, T01, M02, M06, M07, M11, M12, M13, M14, M15, M16, M17, M18, M19, M20, M21, M23
      fixtures: 576 bytes at 0xA700
      commands: 207 of at most 320 (END included)
      - MATH, SHADE and the textures are made by their modules and dumped first (preflight)
      - IDPAL; guard bytes before and after BACKBUF; the map goes to MAP
      - frame 1: facing the lineup wall from 5.5 cells, gate sealed
      - frame 2: the same with the gate open (texture 7 on the gate cells)
      - frame 3: facing south: the wooden outer wall
      - frame 4: facing west: the moss outer wall
      - frame 5: facing north: the stone outer wall, a crystal at (6, 4)
      - frame 6: angle -8 (1016): slightly left of the lineup wall
      - frame 7: angle 40: slightly right of the lineup wall
      - frame 8: from the north-west corner looking south-east (diagonal)
      - frame 9: angle 100 from the same place
      - frame 10: angle 300 from the same place
      - frame 11: 0.1 cell from the brick segment of the lineup wall
      - frame 12: right against the wall: PERP_DIST is clamped to 0x400 in the middle columns
      - frame 13: right against the crystal segment, gate open
      - frame 14: right against the sealed gate segment
      - frame 15: right against the open gate segment
      - frame 16: along the corridor y = 22.5: far wall 21.5 cells away, fog level 20
      - frame 17: angle 1000 (north-east) from the south-west corner
      - frame 18: from the north-east corner looking south-west, gate open
      - frame 19: from the east of the lineup wall: its other side, a moss block behind
      - frame 20: between the moss block and the crystal, gate open
      - RENDER_FRAME must not write outside BACKBUF
      compared with the model: the serial text of every command in order
        52 DUMP(s), byte for byte (46320 bytes), differences named by global, table cell or address
        preflight checks of: M06, M07, M11, M12, M13, M14, M15, M16, M17, M23 (a difference there blames the dependency, not this module)
        49 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        20 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'maze_a': RENDER_FRAME in a small maze made by tools/model (seed 2): the start pose, the four directions from it, other poses, the gate open and sealed
      contains: M00, T01, M02, M06, M07, M11, M12, M13, M14, M15, M16, M17, M18, M19, M20, M21, M23
      fixtures: 576 bytes at 0xA700
      commands: 112 of at most 320 (END included)
      - MATH, SHADE and the textures are made by their modules and dumped first (preflight)
      - IDPAL; guard bytes before and after BACKBUF; the map goes to MAP
      - frame 1: the level's start pose
      - frame 2: turned by 1 quarter turns
      - frame 3: turned by 2 quarter turns
      - frame 4: turned by 3 quarter turns
      - frame 5: start pose turned by 3, gate open
      - frame 6: pose (0x00010000, 0x00010000) angle 128
      - frame 7: pose (0x00018000, 0x00034000) angle 700
      - frame 8: pose (0x0001E000, 0x0001E000) angle 640
      - frame 9: start moved a little, gate open
      - RENDER_FRAME must not write outside BACKBUF
      compared with the model: the serial text of every command in order
        30 DUMP(s), byte for byte (44780 bytes), differences named by global, table cell or address
        preflight checks of: M06, M07, M11, M12, M13, M14, M15, M16, M17, M23 (a difference there blames the dependency, not this module)
        27 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        9 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'maze_b': RENDER_FRAME in a small maze made by tools/model (seed 9): the start pose, the four directions from it, other poses, the gate open and sealed
      contains: M00, T01, M02, M06, M07, M11, M12, M13, M14, M15, M16, M17, M18, M19, M20, M21, M23
      fixtures: 576 bytes at 0xA700
      commands: 111 of at most 320 (END included)
      - MATH, SHADE and the textures are made by their modules and dumped first (preflight)
      - IDPAL; guard bytes before and after BACKBUF; the map goes to MAP
      - frame 1: the level's start pose
      - frame 2: turned by 1 quarter turns
      - frame 3: turned by 2 quarter turns
      - frame 4: turned by 3 quarter turns
      - frame 5: start pose turned by 3, gate open
      - frame 6: pose (0x00014000, 0x00014000) angle 100
      - frame 7: pose (0x00038000, 0x00018000) angle 5
      - frame 8: pose (0x00018000, 0x00018000) angle 1020
      - frame 9: start moved a little, gate open
      - RENDER_FRAME must not write outside BACKBUF
      compared with the model: the serial text of every command in order
        30 DUMP(s), byte for byte (44780 bytes), differences named by global, table cell or address
        preflight checks of: M06, M07, M11, M12, M13, M14, M15, M16, M17, M23 (a difference there blames the dependency, not this module)
        27 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        9 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

The test sets POS, ANGLE and GATE_OPEN, calls CAMERA, fills BACKBUF with the sentinel colour 254 (0xFE), calls RENDER_FRAME, copies BACKBUF to the screen with IDPAL active and takes a screenshot. The whole 320 x 200 picture must equal the model's, pixel for pixel, and the globals STATE to TEX_X are dumped afterwards.

**How to read a failure.** Lines that start with `preflight` or name another module (M06, M18, M19 ...) blame a dependency, not you: report them and stop. For your module the common reports are:

1. A column missing. Every pixel of one column still has the sentinel colour 254 (this is a real report with a few lines cut):

```
1. SCREENSHOT 'f01' (sync 1) DIFFERS from the expected picture
   200 of 64000 pixels differ; bounding box x 319-319, y 0-199
   row 0, x 319: expected index 208 got index 254
   row 1, x 319: expected index 208 got index 254
   ...
   ... and 182 more spans in 200 rows in all
```

   It means column 319 was never drawn: the loop stopped one pass early (compare with 319, or test before incrementing in the wrong place). A box at x = 0 means column 0 was skipped (COL started at 1).

2. Nothing sentinel, but every wall slice wrong: the order of the three calls, or COL changed between them, or BACKGROUND was called after the walls (the walls vanish and only the ceiling and floor remain: the bounding box is the whole screen).

3. A hang:

```
M22 / gallery: FAIL
  checked: BOOT's breadcrumbs BDFVP; speaker events in 0 interval(s)
1. HANG: the output stops here and nothing more arrives
   No serial byte arrived for 5000 ms, so the run was stopped.
   last output received: 00 00 00 00 00 00 01 00 00 00 00 00 00 00 00 00  / F6 A8 00 00 
   next expected output: S 00000001\n  (from command 33: SYNC 1 (screenshot f01))
   The program was running one of these commands (nothing is printed between them):
      command 30: FILL 64000 bytes at 0x20000 with 0xFE
      command 31: CALL M22 RENDER_FRAME (b=0x0, c=0x0) - facing the lineup wall from 5.5 cells, gate sealed   <- most likely: the only CALL
      command 32: BLIT (BACKBUF to the screen)
      command 33: SYNC 1 (screenshot f01)
```

   The program never got back from `command 31: CALL M22 RENDER_FRAME`. Your loop never ends: COL is never incremented, or the backward jump goes to the wrong address (check it against the ruler), or the compare uses the wrong global.

4. A `C!` line after the CALL means ESP, the direction flag or the x87 stack was left wrong: this module has no push, no `std` and no x87, so look for a stray byte.

## 8. Pitfalls

- **320 passes, columns 0 to 319.** `cmp` with 320 after the increment and JB. Comparing with 319 draws 319 columns.
- **The order is BACKGROUND, then (RAY_SETUP, RAY_DDA, COLUMN_DRAW) per column.** Never BACKGROUND inside the loop (it would erase every earlier column).
- **Increment COL after COLUMN_DRAW**, never before RAY_SETUP, or every column is drawn one place to the right.
- **No register survives a call.** ECX as a loop counter does not work; the counter is the global COL. Every callee may change all registers.
- **The imm8 forms cannot compare with 320.** The imm8 forms (R-ABS-ALU-IMM8 and the other imm8 rows) sign-extend their byte: 320 needs the imm32 form (R-ABS-ALU-IMM32). The imm32 is 40 01 00 00.
- **COL is a dword at 0x1040**: the address bytes are 40 10 00 00. A byte store (R-ABS-MOV-IMM8) would leave the other three bytes as they were.
- **Do not write the ray globals** or try to "save and restore" them: the test wants them as column 319 left them.
- **After you change a byte count, recheck the backward jump** with the ruler (R-JEX): the distance is the difference of two "+offset" values.
- **The CALL bytes are the ready-made ones above** (`BD` address `FF D5`); never `E8`.

## 9. Not specified

COL after the call: leave it as you like. Nothing else is left open: every other global must be unchanged or as the callees leave it, and BACKBUF must be exactly the model's picture.
