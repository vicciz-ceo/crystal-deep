# M01 MAIN

## 1. Header

**What it is for.** MAIN is the whole program: BOOT jumps to it, it sets the machine up (clears the globals, speaker off, builds the palette, tables and textures, loads the level) and then runs the frame loop forever: read the keys, do what the current state (title, playing, escaped) says, draw, wait for the next 1/60 s tick, copy the picture to the screen. It never returns. Every other module is one of its callees.

| | |
|---|---|
| Wave | D (last: every module it calls must already have passed its own test) |
| File | `src/M01.hex` |
| Slot | 0x7E00 to 0x81FF (1,024 bytes at most; the plan below needs about 365) |
| Scratch block | 0x5040-0x507F, first dword 40 50 00 00 (R-SCR-MAIN). One dword is used: the remembered STATE. |
| Shares its slot with | T01 TESTRUN (same address 0x7E00). The two are never in the same image. |
| Test | **none yet.** MAIN is tested in integration (phase 7), which is not written, and the first run of the full image is the orchestrator's, not yours. `tools/test M01 --describe` prints `error: there is no test for M01 MAIN yet (it would be tools/model/tests/m01.py)`. Section 7 says what to check by hand and exactly what to report. |

Read first: `cards/HOW-TO-WORK.md`, `cards/REFERENCE.md`, DESIGN.md sections 3, 5 (what BOOT leaves), 6 (calls), 8 (globals) and the MAIN part of section 9.

## 2. Entries

| Entry | Address | Address bytes | CALL bytes (R-ENT-MAIN-MAIN) | Registers in |
|---|---|---|---|---|
| MAIN (+0) | 0x7E00 | 00 7E 00 00 | `BD 00 7E 00 00 FF D5` (nobody calls it: BOOT jumps there) | none you may rely on; ESP = 0x9F000 (BOOT set it) |

MAIN never returns, so there is no `ret`. The first byte of the slot is its first instruction. BOOT does not promise anything about EAX to EDI, the flags or the direction flag, so MAIN sets what it needs itself (the direction flag is cleared before the first `rep stosd`, R-CLD). MAIN never pushes or pops anything: ESP stays 0x9F000 between calls (every `call ebp` pushes its return address and the callee's `ret` removes it).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | What MAIN does |
|---|---|---|---|---|---|---|
| FONT_PTR | 0x1000 | 00 10 00 00 | dword | | | **left unchanged** (BOOT's; not in the zeroed range) |
| FRAME .. RECT_H | 0x1004 to 0x109B | 04 10 00 00 (first) | 38 dwords | | | **zeroed** at the start. Includes STATE, CRYSTALS, GATE_OPEN, SOUND_LEFT, POS, ANGLE, the ray globals, the pen, PACE_LAST |
| BOOT_DRIVE | 0x109C | 9C 10 00 00 | byte | | | **left unchanged** (0x109C, one byte, just above the zeroed range) |
| KEYS, KEYS_HIT and the rest of 0x1100 to 0x11FF | 0x1100 to 0x11FF | 00 11 00 00 (first) | 64 dwords | | | **zeroed** at the start |
| STATE | 0x1008 | 08 10 00 00 | dword | unsigned | 0, 1 or 2 | written (0 after set-up; 1 and 0 on Enter); read (every frame); also written by MINE.TOUCH inside MOVE (to 2) |
| ANGLE | 0x1028 | 28 10 00 00 | dword | unsigned (0 to 1023, CAMERA masks it) | | read and written: +1 per title frame |
| FRAME | 0x1004 | 04 10 00 00 | dword | unsigned | wraps at 2^32 | +1 at the end of every frame |
| KEYS_HIT[Enter] | 0x119C | 9C 11 00 00 | byte | | 0 or 1 | read (state 0 and 2) |
| KEYS_HIT | 0x01180 | 80 11 00 00 | 128 bytes = 32 dwords | | | all cleared when STATE changed during the frame |
| remembered STATE | 0x5040 | 40 50 00 00 | dword | unsigned | 0 to 2 | scratch dword 0: written at the top of every frame, read by the dispatch and by the change test |
| port 0x61 | | the port byte is `61` (R-PORT-61) | byte | | | read, bits 0 and 1 cleared (AND with 0xFC, R-AND-AL-IMM), written back |
| every other global and table | | | | | | not touched by MAIN itself (only through its callees) |

**Jump conditions.** All the compares are equality tests of small numbers, so signed or unsigned does not matter; use JE and JNE (R-JE, R-JNE):

| Compare | Jump |
|---|---|
| remembered STATE with 0 (`cmp dword [S0], 0`, R-ABS-ALU-IMM8) | JNE: not the title: go on to the next test |
| remembered STATE with 1 | JNE: not playing: go to the escaped block |
| KEYS_HIT[Enter] with 0 (`cmp byte`, R-ABS-ALU-IMM8-B) | JE: Enter not hit: skip the restart |
| STATE with the remembered STATE (`cmp eax, [S0]`, R-ABS-ALU-LOAD) | JE: unchanged: skip the clearing of KEYS_HIT |

The backward jump at the end of the loop goes far (more than 127 bytes): use the long jump (R-JMP-SEQ).

## 4. Calls it makes

Every callee may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags and keeps ESP, the direction flag and the x87 stack. None of them needs a register set by MAIN (every input is a global), so MAIN keeps nothing in registers across a call: the only value that survives from the top of the frame to its end is the remembered STATE, in scratch dword 0. Each call is the 7-byte sequence of R-CALL-SEQ, copied from this table.

| Callee | CALL bytes | When | What it changes (for MAIN's purposes) |
|---|---|---|---|
| PALETTE | `BD 00 85 00 00 FF D5` | once, set-up | the 256 DAC colours |
| MATH | `BD 00 86 00 00 FF D5` | once | SIN and CAMX tables |
| SHADE | `BD 00 87 00 00 FF D5` | once | SHADE table |
| TEX_STONE.FILL | `BD 00 8B 00 00 FF D5` | once | texture 1 |
| TEX_BRICK.FILL | `BD 00 8C 00 00 FF D5` | once | texture 2 |
| TEX_WOOD.FILL | `BD 00 8D 00 00 FF D5` | once | texture 3 |
| TEX_MOSS.FILL | `BD 00 8E 00 00 FF D5` | once | texture 4 |
| TEX_CRYSTAL.FILL | `BD 00 8F 00 00 FF D5` | once | texture 5 |
| TEX_GATE.FILL | `BD 00 90 00 00 FF D5` | once | texture 6 |
| TEX_GATE_OPEN.FILL | `BD 00 91 00 00 FF D5` | once | texture 7 |
| PRESENT.PACE_INIT | `BD 08 83 00 00 FF D5` | once, after all the slow set-up | PIT channel 0, PACE_LAST |
| LEVEL_INIT | `BD 00 9D 00 00 FF D5` | set-up; title Enter; escaped Enter | MAP, POS_X, POS_Y, ANGLE, CRYSTALS_TOTAL, CRYSTALS = 0, GATE_OPEN = 0, SHOW_MAP = 1. It does **not** touch STATE |
| CAMERA | `BD 00 99 00 00 FF D5` | set-up; every title frame; title Enter | ANGLE = ANGLE & 1023, DIR_X, DIR_Y, PLANE_X, PLANE_Y |
| INPUT | `BD 00 84 00 00 FF D5` | every frame, first | KEYS, KEYS_HIT |
| MOVE | `BD 00 9A 00 00 FF D5` | state 1 | POS, ANGLE, CRYSTALS, GATE_OPEN, STATE (= 2 on the open gate), SOUND_LEFT, MAP, SHOW_MAP |
| RENDER_FRAME | `BD 00 98 00 00 FF D5` | states 0, 1, 2 | BACKBUF |
| MINIMAP | `BD 00 9E 00 00 FF D5` | state 1 | BACKBUF (corner map) |
| HUD_PLAY | `BD 00 9F 00 00 FF D5` | state 1 | BACKBUF (text) |
| HUD_TITLE | `BD 00 A0 00 00 FF D5` | state 0 | BACKBUF (text) |
| HUD_ESCAPED | `BD 00 A1 00 00 FF D5` | state 2 | BACKBUF (text) |
| SOUND.TICK | `BD 08 A2 00 00 FF D5` | every frame | SOUND_LEFT, speaker port |
| PRESENT.WAIT_TICK | `BD 10 83 00 00 FF D5` | every frame | waits until 1/60 s has passed since the last tick; PACE_LAST |
| PRESENT.COPY | `BD 00 83 00 00 FF D5` | every frame, last | the screen = BACKBUF |

## 5. What it does

DESIGN.md section 9, verbatim:

> **MAIN**: first set 0x1004–0x109B and 0x1100–0x11FF to zero (all globals except FONT_PTR and BOOT_DRIVE; memory is not guaranteed to be zero after a reboot) and switch the speaker off (port 0x61 = (port 0x61) & 0xFC). Then PALETTE, MATH, SHADE, the seven texture modules, PRESENT.PACE_INIT, LEVEL_INIT, CAMERA; STATE = 0. Then loop forever:
> - remember STATE; INPUT
> - STATE 0 (title): ANGLE += 1 (slowly turning camera); CAMERA; RENDER_FRAME; HUD_TITLE. If KEYS_HIT[Enter]: LEVEL_INIT; CAMERA; STATE = 1.
> - STATE 1 (playing): MOVE; RENDER_FRAME; MINIMAP; HUD_PLAY.
> - STATE 2 (escaped): RENDER_FRAME; HUD_ESCAPED. If KEYS_HIT[Enter]: LEVEL_INIT; STATE = 0 (so the title screen shows a fresh maze).
> - If STATE differs from the remembered value: clear all of KEYS_HIT.
> - SOUND.TICK; PRESENT.WAIT_TICK; PRESENT.COPY; FRAME += 1.

**How the three state bullets are read (DESIGN.md says so, section 9: "Exactly one of the three blocks below runs in each frame: the one for the remembered STATE").** "Remember STATE" means: copy STATE to scratch dword 0 first, and **choose the block by that copy**, not by STATE as it is later in the frame. Exactly one of the three blocks runs in a frame. So when the title block sets STATE = 1 the playing block does **not** run in that same frame, and when MOVE sets STATE = 2 (the player walked through the open gate) the rest of the playing block (RENDER_FRAME, MINIMAP, HUD_PLAY) still runs, and the escaped block runs from the next frame on. The change test at the end then compares the live STATE with the copy.

Numbered steps (set-up, run once):

1. Clear the direction flag (R-CLD). EAX = 0.
2. Zero 38 dwords from FRAME (04 10 00 00): EDI = 0x1004, ECX = 38 = 26 00 00 00, `rep stosd` (R-REP-STOSD). This ends at 0x109B; FONT_PTR (0x1000) and BOOT_DRIVE (0x109C) are outside it.
3. Zero 64 dwords from 0x1100 (00 11 00 00): EDI = 0x1100, ECX = 64 = 40 00 00 00, `rep stosd`. This covers KEYS and KEYS_HIT.
4. Speaker off: read port 0x61 into AL (R-IN-IMM), AND AL with 0xFC (R-AND-AL-IMM), write AL back to port 0x61 (R-OUT-IMM).
5. Call PALETTE, MATH, SHADE, then the seven textures in the order TEX_STONE, TEX_BRICK, TEX_WOOD, TEX_MOSS, TEX_CRYSTAL, TEX_GATE, TEX_GATE_OPEN, then PRESENT.PACE_INIT, LEVEL_INIT, CAMERA.
6. STATE = 0.

Numbered steps (the loop; the head of the loop is the first instruction of step 7):

7. Load STATE into EAX (R-ABS-LOAD-EAX) and store it in scratch dword 0 (R-ABS-STORE-EAX, 40 50 00 00). Call INPUT.
8. If the copy is 0 (title): ANGLE += 1 (R-ABS-INC); call CAMERA, RENDER_FRAME, HUD_TITLE. If KEYS_HIT[Enter] is not 0: call LEVEL_INIT, CAMERA; STATE = 1 (R-ABS-MOV-IMM32). Go to step 10.
9. Else, if the copy is 1 (playing): call MOVE, RENDER_FRAME, MINIMAP, HUD_PLAY; go to step 10. Else (escaped): call RENDER_FRAME, HUD_ESCAPED. If KEYS_HIT[Enter] is not 0: call LEVEL_INIT; STATE = 0.
10. EAX = STATE; compare EAX with the copy (R-ABS-ALU-LOAD). If they differ: EAX = 0, EDI = KEYS_HIT (80 11 00 00), ECX = 32 = 20 00 00 00, `rep stosd` (128 bytes, all of KEYS_HIT; KEYS, the held-key table below it, is **not** cleared).
11. Call SOUND.TICK, PRESENT.WAIT_TICK, PRESENT.COPY. FRAME += 1 (R-ABS-INC). Jump back to step 7 with the long jump (R-JMP-SEQ).

**Worked example** (computed with `tools/model` for the real maze `tests/level/game.txt`: start POS (5.5, 21.5), ANGLE 0, CRYSTALS_TOTAL 7; the model has no MAIN, so I ran its LEVEL_INIT and CAMERA in the order above and followed the globals by hand). Numbers are signed 16.16 fixed point (FX), shown as value = little-endian bytes (R-USE-LE).

*Set-up.* After step 6: STATE 0, FRAME 0, ANGLE 0, POS_X = 0x00058000 (00 80 05 00), POS_Y = 0x00158000 (00 80 15 00), CRYSTALS = 0, CRYSTALS_TOTAL = 7, GATE_OPEN = 0, SHOW_MAP = 1, DIR_X = 65536 = 00 00 01 00, DIR_Y = 0, PLANE_X = 0, PLANE_Y = 43254 = F6 A8 00 00.

*Title frames* (nobody presses a key; the remembered STATE is 0 each time):

| Frame | FRAME at the start | ANGLE after `+= 1` | DIR_X after CAMERA | DIR_Y after CAMERA | STATE at the end | KEYS_HIT cleared? |
|---|---|---|---|---|---|---|
| 1 | 0 | 1 | 65535 = FF FF 00 00 | 402 = 92 01 00 00 | 0 | no (STATE unchanged) |
| 2 | 1 | 2 | 65531 = FB FF 00 00 | 804 = 24 03 00 00 | 0 | no |
| 3 | 2 | 3 | 65525 = F5 FF 00 00 | 1206 = B6 04 00 00 | 0 | no |

FRAME is 3 after frame 3. POS stays at the start position.

*Enter on the title.* In frame 4 the player presses Enter, so after INPUT KEYS_HIT[Enter] = 1. Remembered STATE 0: ANGLE 3 becomes 4; CAMERA; RENDER_FRAME; HUD_TITLE; Enter is set: LEVEL_INIT puts POS back to (0x00058000, 0x00158000), ANGLE 0, CRYSTALS 0, GATE_OPEN 0, SHOW_MAP 1; CAMERA gives DIR_X = 65536 = 00 00 01 00, DIR_Y = 0; STATE = 1. STATE (1) differs from the remembered 0, so all of KEYS_HIT is cleared (the Enter key itself is still held in KEYS, so it does not hit again until it is released and pressed again). The playing block does **not** run in frame 4. FRAME = 4.

*Playing.* Frame 5: remembered 1: MOVE (with no key down it only calls CAMERA and changes nothing), RENDER_FRAME, MINIMAP, HUD_PLAY. STATE is still 1, no clearing.

*Through the gate.* In some frame the player's MOVE touches the open gate: MINE.TOUCH sets STATE = 2 and SOUND_LEFT = 20 (beep, divisor 1140). The remembered STATE is 1, so the same frame goes on with RENDER_FRAME, MINIMAP and HUD_PLAY (the picture still shows the playing screen), then STATE (2) differs from 1: KEYS_HIT is cleared; SOUND.TICK makes SOUND_LEFT 19. Next frame: remembered 2: RENDER_FRAME, HUD_ESCAPED; Enter not hit; no clearing. The speaker goes off 19 frames after the touch (SOUND.TICK writes port 0x61 & 0xFC when SOUND_LEFT reaches 0).

*Enter on the escaped screen.* Remembered 2, Enter hit: RENDER_FRAME, HUD_ESCAPED, then LEVEL_INIT (no CAMERA here), STATE = 0. STATE (0) differs from 2: KEYS_HIT cleared. The next frame is a title frame: ANGLE 0 becomes 1, CAMERA, and the title shows the fresh maze (DIR as in frame 1 above).

## 6. A suggested plan

**Registers.** Only EAX, ECX and EDI are used, and only inside set-up step 2 to 4 and loop step 10; every call may change all of them. No value is held in a register across a call.

**Scratch dword.** Dword 0 of the block (0x5040, address bytes 40 50 00 00) is the remembered STATE. The other dwords are unused.

**Loop idioms.** The clearing loops are `rep stosd` (R-REP-STOSD) with EAX = 0, EDI = start address, ECX = number of dwords. The numbers: 38 = 26 00 00 00, 64 = 40 00 00 00, 32 = 20 00 00 00. There is no counted loop of calls; the frame loop is the long jump back to its head.

**Order of the code** (no helpers; the three state blocks are laid out one after the other, each one ending with a short jump to the common tail at step 10; every block is under 127 bytes, so the short conditional and unconditional jumps (R-JNE, R-JE, R-JMP-SHORT) reach):

| Part | What | Bytes |
|---|---|---|
| 1 | step 1 to 4: `cld`, `xor eax, eax` (R-XOR-RR), EDI and ECX loaded (R-MOV-IMM32), two `rep stosd`; `in al, 0x61`; `and al, 0xFC`; `out 0x61, al` | 33 |
| 2 | step 5: 13 calls (R-CALL-SEQ) | 91 |
| 3 | step 6: `mov dword [STATE], 0` (R-ABS-MOV-IMM32) | 10 |
| 4 | step 7: load STATE, store to dword 0, CALL INPUT | 17 |
| 5 | title block (steps 8): `cmp dword [S0], 0`; `jne`; `inc` ANGLE; 3 calls; `cmp byte` Enter; `je`; 2 calls; `mov dword [STATE], 1`; `jmp short` to the tail | 7 + 2 + 6 + 21 + 7 + 2 + 14 + 10 + 2 = 71 |
| 6 | playing block: `cmp dword [S0], 1`; `jne`; 4 calls; `jmp short` to the tail | 7 + 2 + 28 + 2 = 39 |
| 7 | escaped block: 2 calls; `cmp byte` Enter; `je`; CALL LEVEL_INIT; `mov dword [STATE], 0` | 14 + 7 + 2 + 7 + 10 = 40 |
| 8 | tail (step 10, 11): load STATE; `cmp eax, [S0]`; `je`; clearing (4 instructions); 3 calls; `inc` FRAME; long jump to part 4 | 5 + 6 + 2 + 14 + 21 + 6 + 7 = 61 |

About 362 bytes in all; 1,024 is the limit. The jump distances: the `jne` of part 5 skips 62 bytes (the rest of part 5), the `jne` of part 6 skips 30 bytes, the `je` after the Enter test in part 5 skips 24 bytes, the `je` in part 7 skips 17 bytes, the `je` of part 8 skips 14 bytes. The `jmp short` at the end of part 5 skips 79 bytes (parts 6 and 7), the one at the end of part 6 skips 40 bytes (part 7). **Do not trust these**: take the real distances from `tools/build ruler`; they are only cross-checks.

**The long jump back.** It is `BD <address> FF E5` (R-JMP-SEQ) where the address is 0x7E00 + the ruler offset of the first line of part 4, four bytes, lowest byte first. Write the code with `00 00 00 00` there, run the ruler, then fix it; the code does not change size. With the part sizes above, part 4 starts at ruler offset 134, so the address is 0x7E86 and the long jump is `BD 86 7E 00 00 FF E5`; if your ruler shows another offset, your part sizes differ from the plan (not necessarily wrong, but look). (The address is also the one fixed point of the module: after any edit that changes sizes before part 4, fix it again.)

Card ids you will need: R-CLD, R-XOR-RR, R-MOV-IMM32, R-REP-STOSD, R-IN-IMM, R-AND-AL-IMM, R-OUT-IMM, R-PORT-61, R-CALL-SEQ, R-JMP-SEQ, R-ABS-LOAD-EAX, R-ABS-STORE-EAX, R-ABS-MOV-IMM32, R-ABS-ALU-IMM8, R-ABS-ALU-IMM8-B, R-ABS-ALU-LOAD, R-ABS-INC, R-JE, R-JNE, R-JMP-SHORT, R-JEX, R-USE-LE, and the R-ENT rows of the callees (section 4).

## 7. The test, and your report

There is no module test for MAIN yet. DESIGN.md section 10 makes MAIN part of the integration tests (phase 7: the whole game booted in v86 with scripted keys and screenshots, including real colours, speaker events and the real timing of WAIT_TICK). They are not written, so `tools/test M01 --describe` says:

```
error: there is no test for M01 MAIN yet (it would be tools/model/tests/m01.py)
```

So there is no pass or fail from the tools for this module. Do the following, and report exactly this:

1. `tools/build lint src/M01.hex` must pass (size within 1,024 bytes, whole bytes). Fix every error.
2. Desk-check against section 5, one step at a time, with `tools/build ruler src/M01.hex`. Tick each item off in your report:
   - every CALL is one of the rows of section 4 (copy-compare each address); 13 calls in set-up (PALETTE, MATH, SHADE, 7 textures, PACE_INIT, LEVEL_INIT, CAMERA);
   - the loop: INPUT; title block 3 calls (+2 after Enter); playing block 4 calls; escaped block 2 calls (+1 after Enter); tail 3 calls;
   - the two `rep stosd` counts are 38 = 26 00 00 00 from 04 10 00 00 and 64 = 40 00 00 00 from 00 11 00 00; the clearing count is 32 = 20 00 00 00 from 80 11 00 00;
   - every short jump lands on the first byte of an instruction (compare with the ruler offsets); the long jump goes to the loop head (expected 0x7E86 if your sizes match section 6);
   - no push, pop, ret or E8 anywhere.
3. In your report, give: `RESULT: written, untested` (never `passed`), the lint output, the ruler listing of the loop head and of the end of each of the three blocks (offsets), the desk-check list above with each item marked, and any place where your code differs from section 6. Write `TEST: none (no tools/model/tests/m01.py)` on the TEST line.

**What the first full-image run should show** (the orchestrator does it, not you): the breadcrumbs of BOOT, then a title screen with the maze turning slowly (ANGLE +1 per frame, frames 1 to 3 as in the worked example), Enter gives the playing screen from the next frame on, walking through the open gate gives the escaped screen from the next frame, and Enter there gives a fresh title screen.

If a callee or MAIN executes a bad instruction while the image is booted, BOOT's handler sends an `X` line with the EIP; an address inside 0x7E00 to 0x81FF is MAIN itself (offset = address - 0x7E00, look it up on the ruler), an address in another slot is that module.

## 8. Pitfalls

- **Dispatch on the remembered copy, never on the live STATE.** If the playing block is chosen from STATE after the title block has run, the title Enter frame runs both blocks; if the escaped block is chosen from the live STATE the gate frame is cut short.
- **Clear KEYS_HIT only when STATE changed**, and clear all 128 bytes (32 dwords), not KEYS. Clearing it every frame would lose every key press; never clearing it makes the Enter that started the game start the next screen at once.
- **STATE = 1 on Enter, but not before LEVEL_INIT and CAMERA** (the playing block must find a fresh maze and a CAMERA-made DIR); in the escaped block it is LEVEL_INIT and then STATE = 0, with no CAMERA call there.
- **Zero the two ranges before anything else** and leave FONT_PTR (0x1000) and BOOT_DRIVE (0x109C) alone: the first range ends at 0x109B, so its dword count is 38, not 39. The second range is 64 dwords (0x1100 to 0x11FF).
- **Order of the set-up.** MATH before CAMERA (CAMERA reads SIN), SHADE and the textures before the first RENDER_FRAME, LEVEL_INIT before CAMERA (POS and ANGLE come from the level), PRESENT.PACE_INIT where DESIGN.md puts it (after the textures, before LEVEL_INIT), STATE = 0 last.
- **Speaker off by read-modify-write**: `in`, AND with 0xFC (bits 0 and 1 off), `out` to the same port 0x61. Writing 0 or any fixed value also changes bits that are not the speaker's.
- **No push, no pop, no `ret`.** MAIN never returns and keeps ESP as BOOT set it; a push without a pop would move ESP down a little every frame.
- **Nothing lives in a register across a call.** The remembered STATE is in scratch dword 0 (R-SCR-DWORD), not in EBX.
- **Short jumps and sign.** The imm8 compare forms (R-ABS-ALU-IMM8, R-ABS-ALU-IMM8-B) sign-extend their byte: the compares with 0, 1 are fine; the `rep stosd` counts and the addresses are loaded with the 32-bit move (R-MOV-IMM32).
- **Do not use E8**: calls are `BD <address> FF D5` (R-CALL-SEQ), the long jump is `BD <address> FF E5` (R-JMP-SEQ).
- **The slot is shared with TESTRUN** in test images, so MAIN must not assume anything about what is at 0x7E00 beyond its own bytes, and must stay within 0x7E00 to 0x81FF.

## 9. Not specified

DESIGN.md leaves these open, so any value is fine: the register contents at the start and at any point in the loop; the values of the pen (DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE), TXT_PTR and PACE_LAST during the run (they are changed by the callees); the contents of the scratch block other than the use above; the **order of the seven texture calls** is the listed one, but the textures do not depend on each other. What DESIGN.md does pin: the order of the other calls inside a frame (INPUT first; the block; the change test; TICK, WAIT_TICK, COPY; FRAME += 1) and the reading of "remember STATE" in section 5.
