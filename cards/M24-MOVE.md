# M24 MOVE

## 1. Header

**What it is for.** MOVE runs once per frame while the player is playing: it reads the keys, turns the player, walks the player forward or backward, and stops at walls, sliding along them. Walking into a crystal or the open gate calls MINE.TOUCH, which is how crystals are mined and the level is finished.

| | |
|---|---|
| Wave | C |
| File | `src/M24.hex` |
| Slot | 0x9A00 to 0x9BFF (512 bytes at most; the plan below needs about 430) |
| Scratch block | 0x5600-0x563F, first dword 00 56 00 00 (R-SCR-MOVE) |
| Must have passed before you start | M00, T01, M02, M06 (MATH), M23 (CAMERA), M25 (MINE), M31 (SOUND): the test image contains them |

This is the most intricate module of the game. Read this card from top to bottom before you write a byte, and read DESIGN.md section 9 "MOVE" and "MINE" too.

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-MOVE-MOVE) | Registers in |
|---|---|---|---|---|
| MOVE (+0) | 0x9A00 | 00 9A 00 00 | `BD 00 9A 00 00 FF D5` | none (the keys and the player are globals) |

Return with `ret` (R-RET). ESP unchanged (every push popped), direction flag clear, x87 stack empty.

## 3. Inputs and outputs

Constants of this module (DESIGN.md section 9): R = 0x4000 (half the player's width, 0.25 cell) = 16384 = 00 40 00 00; speed 0x0F00 = 3840 = 00 0F 00 00; turn step 8 (fits an imm8); the map is 24 cells wide, so `index = row * 24 + column` (24 = 0x18).

| Name | Address | Address bytes | Size | Signed? | Range | What MOVE does |
|---|---|---|---|---|---|---|
| ANGLE | 0x1028 | 28 10 00 00 | dword | signed | 0 to 1023 normally; the test also uses -8, 1027, 5000 and 0x10000, and MOVE itself leaves -8 or 1028 for CAMERA to fix | **read and written** (-8 / +8), then CAMERA stores it back masked to 0 to 1023 |
| POS_X | 0x1020 | 20 10 00 00 | dword | signed FX | at least 0x00010000 | **read, written** only when the x step is not blocked |
| POS_Y | 0x1024 | 24 10 00 00 | dword | signed FX | at least 0x00010000 | **read, written** only when the y step is not blocked |
| DIR_X | 0x102C | 2C 10 00 00 | dword | signed FX | -65536 to 65536 | read (written by CAMERA) |
| DIR_Y | 0x1030 | 30 10 00 00 | dword | signed FX | -65536 to 65536 | read (written by CAMERA) |
| PLANE_X, PLANE_Y | 0x1034, 0x1038 | 34 10 00 00 ; 38 10 00 00 | dword | signed | | written by CAMERA only; MOVE never touches them |
| SHOW_MAP | 0x1018 | 18 10 00 00 | dword | unsigned | 0 or 1 | **read, written** (toggled by the M key) |
| KEYS[sc] | 0x1100 + sc | see the key table | byte each | unsigned | 0 or 1 | read only |
| KEYS_HIT[M] | 0x1180 + 0x32 = 0x11B2 | B2 11 00 00 | byte | unsigned | 0 or 1 | **read, cleared** when set; no other KEYS_HIT byte is touched |
| MAP | 0x02000 | 00 20 00 00 | 576 bytes | unsigned | 0 to 6 per byte | read only (MINE.TOUCH changes it, not you) |
| STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SOUND_LEFT | 0x1008 to 0x101C | | dword | unsigned | | not touched by MOVE's own code; TOUCH and BEEP change them |
| SIN | 0x04000 | | 1,024 dwords | signed | | read by CAMERA only |
| every other global | | | | | | left unchanged (the test dumps them) |

Keys (scancodes from DESIGN.md section 8; the row gives the address bytes of the KEYS byte):

| Key | Scancode | KEYS[sc] address bytes | Card row to load it into AL | Use |
|---|---|---|---|---|
| Left | 4B | 4B 11 00 00 | R-KEY-LEFT | turn left |
| A | 1E | 1E 11 00 00 | R-KEY-A | turn left |
| Right | 4D | 4D 11 00 00 | R-KEY-RIGHT | turn right |
| D | 20 | 20 11 00 00 | R-KEY-D | turn right |
| Up | 48 | 48 11 00 00 | R-KEY-UP | walk forward |
| W | 11 | 11 11 00 00 | R-KEY-W | walk forward |
| Down | 50 | 50 11 00 00 | R-KEY-DOWN | walk backward |
| S | 1F | 1F 11 00 00 | R-KEY-S | walk backward |
| M | 32 | 32 11 00 00 (KEYS) / B2 11 00 00 (KEYS_HIT) | R-KEY-M: its columns give the AL load of KEYS_HIT[M] and `KEYS_HIT[M] = 0` | toggle the minimap |

The R-KEY rows give the one-byte load into AL (it leaves the rest of EAX alone). To load a second key into CL use R-ABS-LOAD-B with CL and the key's address bytes. **Never load a key with a dword form:** a dword at KEYS[sc] would read four different keys.

**Jump conditions.** Signed values: dx, dy, sp, ANGLE, POS and DIR are signed; test "dx is not zero" with `test eax, eax` and JE/JNE; to tell the sign of dx use JG (R-JG: signed greater) after `test`. The shifts that cut a product down to 16.16 are **`sar`** (R-SAR-IMM: arithmetic, keeps the sign), never `shr`. "key held" tests are byte or/test results: JE (none held) / JNE. The map byte test: `test` and JE/JNE. There is no unsigned compare in this module.

## 4. Calls it makes

Both callees may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags. **Nothing you hold in a register survives either call**: keep every value you still need in the scratch block or recompute it from the globals.

| Callee | CALL bytes | Needs set first | What it changes |
|---|---|---|---|
| CAMERA (M23) | `BD 00 99 00 00 FF D5` | ANGLE (any 32-bit value), SIN | ANGLE = ANGLE & 1023 (stored back), DIR_X, DIR_Y, PLANE_X, PLANE_Y |
| MINE.TOUCH (M25) | `BD 00 9C 00 00 FF D5` | **EAX = the cell index (0 to 575)** | if MAP[index] = 5: MAP[index] = 0, CRYSTALS + 1, BEEP(1356, 6), and when CRYSTALS reaches CRYSTALS_TOTAL: GATE_OPEN = 1 and BEEP(2712, 30). If MAP[index] = 6 and GATE_OPEN = 1: STATE = 2 and BEEP(1140, 20). Anything else: nothing. (BEEP sets SOUND_LEFT and starts the speaker.) |

Inside MOVE you will also call your own helper (section 6) with the same `BD <address> FF D5` pattern; section 6 gives its planned address and the ruler confirms it.

## 5. What it does

**What matters most** (each is shown in a worked example below): a blocked test is sticky, either test sets it and nothing clears it inside the axis (example G); the upper test cell comes first (H); the y step uses the POS_X the x step left (F); use `sar`, not `shr`, after the products (B, C); dx = 0 or dy = 0 skips the whole axis (A).

DESIGN.md section 9, verbatim:

> **MOVE** (once per frame while playing), R = 0x4000:
> 1. If Left or A (either or both) is held: ANGLE −= 8, once. If Right or D (either or both) is held: ANGLE += 8, once. (Left and Right together cancel.) Then call CAMERA.
> 2. sp = 0; if Up or W (either or both) is held: sp += 0x0F00, once; if Down or S (either or both) is held: sp −= 0x0F00, once. dx = (DIR_X × sp) >> 16, dy = (DIR_Y × sp) >> 16 (arithmetic shifts; 32-bit products suffice).
> 3. If dx ≠ 0: s = sign(dx); nx = POS_X + dx; cx = (nx + s × R) >> 16; the two test cells are (cx, (POS_Y − R) >> 16) and (cx, (POS_Y + R) >> 16), in that order. blocked = 0; for each test cell: index = cy × 24 + cx; if MAP[index] ≠ 0 (read at that moment): blocked = 1, and call TOUCH(index). blocked is never cleared within the step: when the first TOUCH mines a crystal and the second test reads the same cell as 0, the step stays blocked. If blocked = 0: POS_X = nx.
> 4. If dy ≠ 0: the same for y, using the POS_X that step 3 left: s = sign(dy); ny = POS_Y + dy; cy = (ny + s × R) >> 16; test cells ((POS_X − R) >> 16, cy) and ((POS_X + R) >> 16, cy), in that order; blocked starts at 0 again. If blocked = 0: POS_Y = ny.
> 5. If KEYS_HIT[M]: KEYS_HIT[M] = 0; SHOW_MAP = 1 − SHOW_MAP.
>
> TOUCH is called once for every test that finds a non-zero cell, so one frame can touch the same cell twice (an open gate: two BEEP(1140, 20)) or mine two crystals (two BEEP(1356, 6)), and MOVE always runs all five steps, even when a TOUCH has set STATE = 2.

The same as numbered steps, with every name spelled out:

1. **Turn.** (a) If KEYS[Left] or KEYS[A] is 1 (one or both): ANGLE = ANGLE - 8, one time only. (b) If KEYS[Right] or KEYS[D] is 1: ANGLE = ANGLE + 8, one time only. Both (a) and (b) can happen in one frame; then the two cancel. (c) Call CAMERA, always, even when no key is held. CAMERA masks ANGLE into 0 to 1023 and sets DIR and PLANE from it.
2. **Speed.** sp = 0. If KEYS[Up] or KEYS[W]: sp = sp + 3840 (once). If KEYS[Down] or KEYS[S]: sp = sp - 3840 (once). So sp is 3840, -3840 or 0. Then dx = (DIR_X * sp) >> 16 and dy = (DIR_Y * sp) >> 16, signed product in 32 bits (the biggest product is 65536 * 3840, which fits), arithmetic shift (rounds toward minus infinity: -3741.4 becomes -3742).
3. **The x step**, only if dx is not 0:
   1. nx = POS_X + dx.
   2. The leading edge: if dx > 0, edge = nx + 0x4000; if dx < 0, edge = nx - 0x4000. cx = edge >> 16 (the map column the edge is in).
   3. blocked = 0.
   4. First test cell: row = (POS_Y - 0x4000) >> 16 (the player's **old** POS_Y), index = row * 24 + cx. Read MAP[index]. If it is not 0: blocked = 1 and call TOUCH(index).
   5. Second test cell: row = (POS_Y + 0x4000) >> 16, index = row * 24 + cx. Read MAP[index] **now** (a crystal that step 4 just mined reads 0). If it is not 0: blocked = 1 and call TOUCH(index). Never set blocked back to 0.
   6. If blocked is 0: POS_X = nx. Otherwise POS_X is left as it was.
4. **The y step**, only if dy is not 0, in the same way with the roles swapped and with the POS_X that step 3 left: ny = POS_Y + dy; edge = ny + 0x4000 (dy > 0) or ny - 0x4000 (dy < 0); cy = edge >> 16; blocked = 0; first test cell column = (POS_X - 0x4000) >> 16, index = cy * 24 + column; second test cell column = (POS_X + 0x4000) >> 16; TOUCH for each non-zero cell; if blocked is 0: POS_Y = ny.
5. **The M key.** If KEYS_HIT[M] is 1: set KEYS_HIT[M] = 0 and SHOW_MAP = 1 - SHOW_MAP (0 becomes 1, 1 becomes 0). The value of KEYS[M] does not matter, and no other KEYS_HIT byte changes.

Step 5 is always reached; **so are steps 3 and 4 after a TOUCH has set STATE = 2** (MOVE does not look at STATE).

### Worked examples

All numbers come from `tools/model` (the same functions the test uses). POS values are hex FX; 0x00010000 is one cell.

**A. Turning (step 1).** Open room, POS = (12.5, 12.5), no walking keys, so sp = 0, dx = dy = 0 and steps 3 and 4 do nothing.

| Keys | ANGLE on entry | after (a), (b) | after CAMERA: ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y |
|---|---|---|---|
| Left | 300 | 292 | 292, -14359, 63944, -42204, -9477 |
| Left + A | 300 | 292 (once only) | the same |
| Left + Right | 300 | 300 (cancel) | 300, -17479, 63162, -41688, -11537 |
| none | 100 | 100 | 100, 53581, 37736, -24906, 35363 |
| Left | 0 | 0xFFFFFFF8 (-8) | 1016, 65457, -3216, 2122, 43201 |
| Right | 1020 | 1028 | 4, 65516, 1608, -1062, 43240 |
| none | 5000 | 5000 | 904 (5000 & 1023) |

(So MOVE stores -8 or 1028 and CAMERA does the wrapping: do not mask yourself.)

**B. Walking (step 2).** Open room, POS = (0x000C5A00, 0x000BC300), ANGLE = 37 (DIR_X = 63854, DIR_Y = 14751).

| Keys | sp | dx | dy | POS after |
|---|---|---|---|---|
| Up (or W, or both) | 3840 | (63854 * 3840) >> 16 = 3741 | 864 | (0x000C689D, 0x000BC660) |
| Down | -3840 | -3742 | -865 | (0x000C4B62, 0x000BBF9F) |
| Up + Down | 0 | 0 | 0 | unchanged |

Note the Down line: the exact value is -3741.4, and the arithmetic shift gives -3742, not -3741. `shr` would give a huge positive number. At ANGLE = 256 (DIR_X = 0) with Up: dx = 0, so **the x step is skipped** and only POS_Y moves (to 0x000BD200). At ANGLE = 0 with Up: dy = 0, the y step is skipped, POS_X becomes 0x000C6900.

**C. A step that is free, and a step that is blocked (steps 3 and 4).** Wall cells of the test map: a vertical wall of brick (value 2) in column 15, rows 2 to 8. ANGLE = 0, Up, so dx = 3840, dy = 0, POS_Y = 5.5 (0x00058000); both test rows are 5.

| POS_X before | nx | edge = nx + 0x4000 | cx | the two test cells: index = 5 * 24 + cx | blocked | POS_X after |
|---|---|---|---|---|---|---|
| 0x000EB0FF (one unit short) | 0x000EBFFF | 0x000EFFFF | 14 | index 134, MAP = 0 and 0 | no | 0x000EBFFF |
| 0x000EB100 (edge exactly 15.0) | 0x000EC000 | 0x000F0000 | 15 | index 135, MAP = 2 and 2 | **yes** (TOUCH(135) twice, which does nothing for a brick) | 0x000EB100 |

Moving west (Down at ANGLE 0, dx = -3840): the edge is nx - 0x4000. From POS_X = 0x00104F00: nx = 0x00104000, edge = 0x00100000, cx = 16, index 136 is empty: free, POS_X = 0x00104000. One unit closer, POS_X = 0x00104EFF: nx = 0x00103FFF, edge = 0x000FFFFF, cx = 15, index 135 is brick: blocked.

**D. The two test cells are different cells (a block at column 20, row 10, value 3).** ANGLE 0, Up, POS_X = 0x0013B100 (nx = 0x0013C000, cx = 20):

| POS_Y | rows of the two tests | indices | MAP | result |
|---|---|---|---|---|
| 0x0009BFFF | (POS_Y - R) >> 16 = 9 and (POS_Y + R) >> 16 = 9 | 236 and 236 | 0 and 0 | free: POS_X = 0x0013C000 |
| 0x0009C000 | 9 and 10 | 236 and 260 | 0 and **3** | blocked (only the second test finds the block): POS_X stays 0x0013B100 |

**E. Sliding (both steps in one frame).** Wall brick in column 15, rows 2 to 8; ANGLE 128 (diagonal south-east: dx = dy = 2715 with Up), POS = (0x000EBAB2, 0x00058000).

- x step: nx = 0x000EC54D, cx = (0x000EC54D + 0x4000) >> 16 = 15, test cells (15, 5) and (15, 5): index 135, MAP = 2: blocked. POS_X stays 0x000EBAB2.
- y step (uses the POS_X that step 3 left, 0x000EBAB2): ny = 0x00058A9B, cy = (0x00058A9B + 0x4000) >> 16 = 5; columns (0x000EBAB2 - 0x4000) >> 16 = 14 and (0x000EBAB2 + 0x4000) >> 16 = 14; index 5 * 24 + 14 = 134, MAP = 0: free. POS_Y = 0x00058A9B.
- Result: POS = (0x000EBAB2, 0x00058A9B): the player slid south along the wall.

**F. The y step uses the POS_X the x step left.** Block of brick at column 13, row 6. ANGLE 128, POS = (0x000CB765, 0x0005B765), dx = dy = 2715.
- x step: nx = 0x000CC200, cx = 13, rows (0x5B765 -/+ 0x4000) >> 16 = 5 and 5, index 5 * 24 + 13 = 133, MAP 0: free. POS_X = 0x000CC200.
- y step: ny = 0x0005C200, cy = (0x5C200 + 0x4000) >> 16 = 6; columns **from the new POS_X**: (0xCC200 - 0x4000) >> 16 = 12 and (0xCC200 + 0x4000) >> 16 = 13; indices 156 and 157; MAP = 0 and **2**: blocked. POS_Y stays 0x0005B765. (If you used the old POS_X for the columns you would get 12 and 12 and let the player through.)
- With POS_X = 0x000CB564 (one step earlier in x) nx = 0x000CBFFF, column 12 only, and the y step is free.

**G. TOUCH once per blocking test, and sticky blocked.** Crystals have value 5. ANGLE 0, Up, POS_X = 0x0009B100 (nx = 0x0009C000, cx = 10), CRYSTALS = 0, CRYSTALS_TOTAL = 7.

| Case | POS_Y | test cells (index: MAP) | calls and results |
|---|---|---|---|
| one crystal, both tests read the same cell | 0x00058000 | 130: 5, then 130: 0 | the first test mines it: TOUCH(130) -> CRYSTALS = 1, BEEP(1356, 6), SOUND_LEFT = 6. The second test reads 0, so no second TOUCH. **blocked stays 1**: POS_X stays 0x0009B100. |
| two crystals above each other | 0x00090000 | 202: 5, 226: 5 | TOUCH(202), TOUCH(226): CRYSTALS = 2, speaker events 1356, 1356, SOUND_LEFT = 6, blocked |
| the same with CRYSTALS = 5 | 0x00090000 | 202, 226 | second crystal makes 7 = TOTAL: events 1356, 1356, 2712; GATE_OPEN = 1; SOUND_LEFT = 30 |
| the same with CRYSTALS = 6 | 0x00090000 | 202, 226 | first crystal makes 7: events 1356, 2712; the second is number 8 (not equal to TOTAL): 1356. Final SOUND_LEFT = 6, CRYSTALS = 8 |
| open gate (value 6, GATE_OPEN = 1, CRYSTALS = 7) in two cells | 0x000D0000 | 298: 6, 322: 6 | TOUCH(298), TOUCH(322): STATE = 2, two BEEP(1140, 20), SOUND_LEFT = 20, blocked |
| sealed gate (GATE_OPEN = 0) | 0x000D0000 | 298: 6, 322: 6 | two TOUCH calls that do nothing: blocked, no sound, STATE unchanged |
| wall, then crystal | 0x00140000 | 466: 2, 490: 5 | TOUCH(466) does nothing, TOUCH(490) mines: CRYSTALS = 1, one BEEP(1356, 6) |

**H. The order of the two tests (upper cell first).** The last BEEP decides SOUND_LEFT and the speaker events come in call order, so the test can see the order. ANGLE 0, Up, POS_X = 0x0009B100, CRYSTALS = 3, GATE_OPEN = 1, TOTAL 7:

| POS_Y | first cell (POS_Y - R) | second cell (POS_Y + R) | events | SOUND_LEFT after |
|---|---|---|---|---|
| 0x00030000 | index 58: 6 (gate) | index 82: 5 (crystal) | 1140, then 1356 | 6 |
| 0x00160000 | index 514: 5 (crystal) | index 538: 6 (gate) | 1356, then 1140 | 20 |

On the y axis the left cell ((POS_X - R) >> 16) comes first: moving south (ANGLE 256, Up) from POS = (17.0, 0x000DB100): cells 352 (gate) then 353 (crystal): events 1140, 1356, SOUND_LEFT = 6; from POS = (14.0, 0x000DB100): cells 349 (crystal) then 350 (gate): events 1356, 1140, SOUND_LEFT = 20. In both, STATE ends as 2 and CRYSTALS as 4.

**I. STATE = 2 does not stop MOVE.** ANGLE 896, Up, POS = (0x000EC565, 0x00053000), CRYSTALS = 7, GATE_OPEN = 1, an open gate at column 15, row 5 (dx = 2715, dy = -2716). x step: nx = 0x000ED000, cx = 15, test cells 111 (empty) and 135 (gate): TOUCH(135) once: STATE = 2, BEEP(1140, 20); blocked, POS_X stays. The y step still runs: ny = 0x00052564, cy = 4, cells 110 and 111 are empty: POS_Y = 0x00052564. Step 5 also still runs.

**J. The M key.** KEYS_HIT[M] = 1, SHOW_MAP = 1: after MOVE KEYS_HIT[M] = 0 and SHOW_MAP = 0. KEYS_HIT[M] = 0 with KEYS[M] = 1 (key held, no new press): nothing changes. KEYS_HIT[Enter] and the other hit bytes are never cleared by MOVE.

## 6. A suggested plan

**Scratch block** 0x5600-0x563F (five dwords; each address is the base plus 4 times the number, R-SCR-DWORD). Load a dword into EAX with R-ABS-LOAD-EAX and store EAX with R-ABS-STORE-EAX, using the address bytes below:

| Dword | Address | Address bytes | Holds |
|---|---|---|---|
| S0 | 0x5600 | 00 56 00 00 | dx |
| S1 | 0x5604 | 04 56 00 00 | dy |
| S2 | 0x5608 | 08 56 00 00 | the new position nx or ny |
| S3 | 0x560C | 0C 56 00 00 | x step: cx. y step: cy * 24 |
| S4 | 0x5610 | 10 56 00 00 | blocked (0 or 1) |

For `mov dword [S4], 0` and `, 1` use R-ABS-MOV-IMM32; for `cmp dword [S4], 0` use R-ABS-ALU-IMM8 (/7).

**Registers.** Nothing lives in a register across a call. Inside a straight run of instructions: EAX is the working value, ECX holds +R or -R (the edge offset) only between the sign test and the addition, EDX holds sp only in step 2.

**Code order.** Write the code in this order, so every short jump but the first is a known distance when you write it:

| Part | What | Bytes |
|---|---|---|
| 0 | `jmp short` over the helper (R-JMP-SHORT): the distance is the size of the helper. This keeps your first instruction at slot+0 | 2 |
| H | **helper TESTCELL** (EAX = cell index): `movzx edx, byte [eax + MAP]` (R-DISP-MOVZX-B, base EAX, displacement 00 20 00 00); `test edx, edx` (R-TEST-RR); `je` to the ret (R-JE); `mov dword [S4], 1`; the CALL of TOUCH (EAX still holds the index: do not change EAX before the call); `ret`. Its address is the ruler's address of its first line | 29 |
| 1 | turn: for Left/A: `mov al, [KEYS Left]` (R-KEY-LEFT), `mov cl, [KEYS A]` (R-ABS-LOAD-B), `or al, cl` (R-OR8-RR), `je` over the next line, `sub dword [ANGLE], 8` (R-ABS-ALU-IMM8, /5). The same for Right/D with `add` (/0). Then the CAMERA CALL | 22 + 22 + 7 |
| 2 | `xor edx, edx` (R-XOR-RR) for sp. Up/W: two key loads, `or`, `je`, `add edx, 0x0F00` (R-ADD-IMM32). Down/S: the same with `sub edx, 0x0F00` (R-SUB-IMM32). Then `mov eax, [DIR_X]`, `imul eax, edx` (R-IMUL2), `sar eax, 16` (R-SAR-IMM), store to S0; the same for DIR_Y into S1 | 2 + 21 + 21 + 16 + 16 |
| 3 | x step (below) | 126 |
| 4 | y step (below) | 123 |
| 5 | M key: `mov al, [KEYS_HIT M]` (R-KEY-M), `test al, al` (R-TEST8-RR), `je` to the end, `mov byte [KEYS_HIT M], 0` (R-KEY-M), `xor dword [SHOW_MAP], 1` (R-ABS-ALU-IMM8, /6; for 0 or 1 this is 1 - SHOW_MAP) | 23 |
| 6 | `ret` | 1 |

Total about 431 bytes of 512. If you are past 480, look for a repeated sequence you wrote twice by mistake.

**Part 3, the x step**, instruction by instruction in words (sizes with the card's forms):

1. `mov eax, [S0]` (dx); `test eax, eax`; `je` to part 4 (R-JE: the distance is about 117 bytes, which still fits a short jump (maximum 127); if your code is larger, use R-LONGJCC).
2. `mov ecx, 0x4000` (R-MOV-IMM32: 00 40 00 00); `jg` over the next line (R-JG: the flags are still those of the `test`; `mov` does not change them); `neg ecx` (R-NEG). Now ECX = +R if dx > 0 and -R if dx < 0.
3. `add eax, [POS_X]` (R-ABS-ALU-LOAD, opcode 03): EAX = nx. Store it to S2. `add eax, ecx`; `sar eax, 16`; store to S3 (cx).
4. `mov dword [S4], 0`.
5. First test cell: `mov eax, [POS_Y]`; `sub eax, 0x4000` (R-SUB-EAX-IMM); `sar eax, 16`; `imul eax, eax, 24` (R-IMUL3-8, imm8 = 0x18); `add eax, [S3]` (R-ABS-ALU-LOAD); CALL the helper.
6. Second test cell: the same with `add eax, 0x4000` (R-ADD-EAX-IMM).
7. `cmp dword [S4], 0`; `jne` over the next two lines (10 bytes); `mov eax, [S2]`; `mov [POS_X], eax`.

**Part 4, the y step**: the same, with POS_Y in place of POS_X:
1. `mov eax, [S1]` (dy); `test`; `je` to part 5; ECX = +R or -R as above.
2. `add eax, [POS_Y]` (ny); store to S2; `add eax, ecx`; `sar eax, 16`; `imul eax, eax, 24` (so S3 = cy * 24); store to S3.
3. `mov dword [S4], 0`.
4. First test cell: `mov eax, [POS_X]` (the value step 3 left); `sub eax, 0x4000`; `sar eax, 16`; `add eax, [S3]` (index = cy * 24 + column); CALL the helper. Second: the same with `add eax, 0x4000`.
5. `cmp dword [S4], 0`; `jne` over the next two lines; `mov eax, [S2]`; `mov [POS_Y], eax`.

**Cross-check values.** With part 0 as the 2-byte `jmp short` and the helper (29 bytes) right after it, the jump distance is 29 (0x1D) and the helper starts at slot+2 = 0x9A02, so its CALL bytes are `BD 02 9A 00 00 FF D5` (R-CALL-SEQ). If your ruler shows another address, your helper size differs from 29 or the plan is not followed: fix it, or use the ruler value (the ruler wins).

After the ruler, write each short jump's byte from the +offsets (R-JEX), and put the helper's address (from the ruler) into the four bytes of its CALL sequences (R-CALL-SEQ: `BD` address `FF D5`). You may type the helper's CALL sequences with `02 9A 00 00` from the start; check them against the ruler, and again after every change of size.

Card ids you will need: R-ENT rows (CAMERA, MINE.TOUCH), R-KEY-LEFT/A/RIGHT/D/UP/W/DOWN/S/M, R-ABS-LOAD-B, R-ABS-LOAD-EAX, R-ABS-STORE-EAX, R-ABS-MOV-IMM32, R-ABS-ALU-IMM8, R-ABS-ALU-LOAD, R-OR8-RR, R-TEST-RR, R-TEST8-RR, R-XOR-RR, R-ADD-IMM32, R-SUB-IMM32, R-ADD-EAX-IMM, R-SUB-EAX-IMM, R-ADD-RR, R-IMUL2, R-IMUL3-8, R-SAR-IMM, R-NEG, R-MOV-IMM32, R-DISP-MOVZX-B, R-JE, R-JNE, R-JG, R-JMP-SHORT, R-LONGJCC, R-CALL-SEQ, R-RET, R-JTAB-TABLES, R-JEX.

## 7. The test

`tools/test M24 --describe` (the numbered command lines of every case are left out here; they are long. Run the command to see them):

```
Test plan for M24 MOVE (test definition: tools/model/tests/m24.py)
  slot 0x9A00, at most 512 bytes
  these modules must have passed their own tests first: M00, T01, M02, M06, M23, M25, M31
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  6 image(s):

  image 'turn': MOVE turning: every combination of Left, A, Right, D, keys that do nothing, the wrap of ANGLE, no key, and the M key (KEYS_HIT cleared, SHOW_MAP toggled once)
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 1260 bytes at 0xA940
      commands: 282 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - no key: ANGLE stays 100, CAMERA still runs (DIR, PLANE of 100)
      - Left from angle 300: ANGLE becomes 292, 308 or stays
      - A from angle 300: ANGLE becomes 292, 308 or stays
      - Left + A (counts once) from angle 300: ANGLE becomes 292, 308 or stays
      - Right from angle 300: ANGLE becomes 292, 308 or stays
      - D from angle 300: ANGLE becomes 292, 308 or stays
      - Right + D (counts once) from angle 300: ANGLE becomes 292, 308 or stays
      - Left + Right (cancel) from angle 300: ANGLE becomes 292, 308 or stays
      - A + D (cancel) from angle 300: ANGLE becomes 292, 308 or stays
      - Left + D (cancel) from angle 300: ANGLE becomes 292, 308 or stays
      - A + Right (cancel) from angle 300: ANGLE becomes 292, 308 or stays
      - Left + A + Right from angle 300: ANGLE becomes 292, 308 or stays
      - Left + A + Right + D from angle 300: ANGLE becomes 292, 308 or stays
      - Left + Right + D from angle 300: ANGLE becomes 292, 308 or stays
      - Left at angle 0: -8, DIR of 1016
      - A at angle 4: -4, DIR of 1020
      - Right at 1020: 1028, DIR of 4
      - D at 1023: DIR of 7
      - Left at 7: -1, DIR of 1023
      - Right at 1016: 1024, DIR of 0
      - ANGLE -8, Left: -16, DIR of 1008
      - ANGLE 5000, no key: DIR of 904
      - ANGLE 5000, Right: 5008, DIR of 912
      - ANGLE 1027, Left: 1019
      - ANGLE 0x10000, Left: 0xFFF8
      - other keys do nothing: Enter, Space, Esc held
      - other keys do nothing: M held (without KEYS_HIT)
      - other keys do nothing: no key held
      - M toggle: KEYS_HIT[M] set, SHOW_MAP 1 -> 0, KEYS_HIT[M] cleared; other KEYS_HIT bytes stay
      - M toggle: SHOW_MAP 0 -> 1
      - M toggle with the key already released (only KEYS_HIT set): SHOW_MAP 1 -> 0
      - M held but KEYS_HIT[M] clear: SHOW_MAP stays 1 and a hit for another key changes nothing
      - M toggle together with turning: Left + M
      - M toggle twice in a row: the second frame has no KEYS_HIT any more
      - M toggle during STATE = 2: MOVE always runs all steps
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        46 DUMP(s), byte for byte (7357 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        37 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'walk_a': MOVE walking: Up, W, Down, S alone and combined (Up+W counts once, Up+Down cancel), Up in 19 directions
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 1116 bytes at 0xA940
      commands: 233 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - Up at angle 37: forward 0x0F00 once, backward once, or nothing
      - W at angle 37: forward 0x0F00 once, backward once, or nothing
      - Up + W (counts once) at angle 37: forward 0x0F00 once, backward once, or nothing
      - Down at angle 37: forward 0x0F00 once, backward once, or nothing
      - S at angle 37: forward 0x0F00 once, backward once, or nothing
      - Down + S (counts once) at angle 37: forward 0x0F00 once, backward once, or nothing
      - Up + Down (cancel) at angle 37: forward 0x0F00 once, backward once, or nothing
      - W + S (cancel) at angle 37: forward 0x0F00 once, backward once, or nothing
      - Up + S (cancel) at angle 37: forward 0x0F00 once, backward once, or nothing
      - W + Down (cancel) at angle 37: forward 0x0F00 once, backward once, or nothing
      - Up + W + Down at angle 37: forward 0x0F00 once, backward once, or nothing
      - all four at angle 37: forward 0x0F00 once, backward once, or nothing
      - Up at angle 0: dx = 3840, dy = 0
      - Up at angle 128: dx = 2715, dy = 2715
      - Up at angle 256: dx = 0, dy = 3840
      - Up at angle 384: dx = -2716, dy = 2715
      - Up at angle 512: dx = -3840, dy = 0
      - Up at angle 640: dx = -2716, dy = -2716
      - Up at angle 768: dx = 0, dy = -3840
      - Up at angle 896: dx = 2715, dy = -2716
      - Up at angle 1: dx = 3839, dy = 23
      - Up at angle 255: dx = 23, dy = 3839
      - Up at angle 257: dx = -24, dy = 3839
      - Up at angle 511: dx = -3840, dy = 23
      - Up at angle 513: dx = -3840, dy = -24
      - Up at angle 1023: dx = 3839, dy = -24
      - Up at angle 100: dx = 3139, dy = 2211
      - Up at angle 333: dx = -1748, dy = 3419
      - Up at angle 555: dx = -3708, dy = -1002
      - Up at angle 777: dx = 211, dy = -3835
      - Up at angle 999: dx = 3794, dy = -587
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        34 DUMP(s), byte for byte (6181 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        32 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'walk_b': MOVE walking backwards, dx = 0 and dy = 0, turning and walking together, runs of frames
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 576 bytes at 0xA940
      commands: 233 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - Down at angle 0: dx = -3840, dy = 0 (negative products shift arithmetically)
      - Down at angle 128: dx = -2716, dy = -2716 (negative products shift arithmetically)
      - Down at angle 256: dx = 0, dy = -3840 (negative products shift arithmetically)
      - Down at angle 640: dx = 2715, dy = 2715 (negative products shift arithmetically)
      - Down at angle 777: dx = -212, dy = 3834 (negative products shift arithmetically)
      - Down at angle 1: dx = -3840, dy = -24 (negative products shift arithmetically)
      - Down at angle 255: dx = -24, dy = -3840 (negative products shift arithmetically)
      - Down at angle 257: dx = 23, dy = -3840 (negative products shift arithmetically)
      - dx = 0 (angle 256) with Up: only POS_Y changes
      - dy = 0 (angle 0) with Up: only POS_X changes
      - turning and walking together: Left + Up at angle 300
      - turning and walking together: Right + Down at angle 1020
      - a turn is made before the walk: Right + W at angle 248 (the new angle 256 has dx = 0)
      - a run of 12 frames walking east-south-east (angle 20) with Up
      - a run of 8 frames turning left and walking back (angle 700) with A + S
      - a run of 20 frames with Right + W turning in a circle
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        56 DUMP(s), byte for byte (7413 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        54 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'collide': MOVE collision: the leading edge exactly at a cell boundary and one unit short (both axes, both signs), the four test cells at their row and column boundaries, sliding, corners, the y step after the x step
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 1080 bytes at 0xA940
      commands: 215 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - east into the wall x = 15 (y = 5.5): the edge is exactly at 15.0: blocked
      - east, one unit short: not blocked, POS_X moves
      - west from x = 16.3 (moving west with Down at angle 0): edge exactly 16.0: free
      - west, one unit closer: edge below 16.0: blocked by the wall x = 15
      - south into the wall y = 15 (x = 6.5): exactly at the edge: blocked
      - south, one unit short: free
      - north from below the wall y = 15 (Down at 256): edge exactly 16.0: free
      - north, one unit closer: blocked
      - north (angle 768, Up) into the wall y = 15 from below: blocked
      - east into the block (20, 10): POS_Y 0x9BFFF: both test rows are 9: free
      - east into the block (20, 10): POS_Y 0x9C000: the lower row (POS_Y + R) is 10: blocked
      - east into the block (20, 10): POS_Y 0xB3FFF: the upper row (POS_Y - R) is 10: blocked
      - east into the block (20, 10): POS_Y 0xB4000: both rows are 11: free
      - south into the block (20, 10): POS_X 0x13BFFF: both test columns are 19: free
      - south into the block (20, 10): POS_X 0x13C000: the right column (POS_X + R) is 20: blocked
      - south into the block (20, 10): POS_X 0x153FFF: the left column (POS_X - R) is 20: blocked
      - south into the block (20, 10): POS_X 0x154000: both columns are 21: free
      - sliding: angle 128 into the wall x = 15: x blocked, y moves
      - sliding: angle 384 (south-west) along the east face of the wall x = 15: x blocked, y moves
      - sliding: angle 128 into the wall y = 15 (from the north): y blocked, x moves
      - sliding: angle 640 (north-west) along the south face of the wall y = 15: y blocked, x moves
      - sliding backwards: Down at angle 640 into the wall x = 15 from the west
      - both blocked: angle 640 into the corner of the L at (18, 18) from inside (19.28, 19.28)
      - both free: the same corner from the outside, angle 128 at (17.7, 17.7)
      - the y step uses the POS_X the x step left: the block (13, 6) is reached only by the new POS_X + R: x moves, y blocked
      - the same one unit earlier in x: the new POS_X + R stays in column 12, so y is free and both move
      - the same block from the south-east, angle 640 (north-west): x moves, the y step sees the new POS_X - R
      - near the ring wall at x = 22.7 going east: blocked by the ring (value 1)
      - near the north ring wall at y = 1.25 going north: free until the edge reaches 1.0
      - near the north ring wall: edge exactly 1.0 - 1 unit: blocked
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        33 DUMP(s), byte for byte (6125 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'runs': MOVE over runs of frames: sliding along a wall and past its end, walking into a corner
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 72 bytes at 0xA940
      commands: 253 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - a run of 40 frames at angle 100 from (14.5, 4.0): walks into the wall x = 15, slides south along it and past its end
      - a run of 40 frames at angle 600 from (19.9, 20.4): west into the arm x = 18 of an L of walls, sliding north along it, stopping in the corner against the arm y = 18
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        83 DUMP(s), byte for byte (8925 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        81 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'touch': MOVE and MINE together: sticky blocked, two crystals in one frame, the open gate touched twice, a crystal beside a wall in both orders, the opening of the gate, the skipped step at dx = 0 or dy = 0, with the speaker events of every frame
      contains: M00, T01, M02, M06, M23, M25, M31
      fixtures: 576 bytes at 0xA700; 1152 bytes at 0xA940
      commands: 272 of at most 320 (END included)
      - MATH makes SIN, which CAMERA reads: it must be right first (preflight)
      - sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move
      - the same one unit short: no touch, POS_X moves, the crystal stays
      - two crystals in one frame: (10, 8) and (10, 9), CRYSTALS 0 -> 2, two BEEP(1356, 6)
      - two crystals with CRYSTALS 5 of 7: the second one opens the gate (beeps 1356, 1356, 2712)
      - two crystals with CRYSTALS 6 of 7: the first opens the gate, the second is number 8 (1356, 2712, 1356)
      - two crystals with CRYSTALS 7 of 7 and the gate open: 8 and 9, no new gate beep
      - the open gate in both test cells ((10, 12), (10, 13)): two BEEP(1140, 20), STATE = 2, POS_X does not move
      - the open gate in one cell (both tests read (10, 12)): still two touches
      - the open gate touched in two frames: the second frame touches it again
      - the sealed gate: nothing is touched that does anything, blocked, no sound
      - a crystal, then a wall: ((10, 16) then (10, 17)): the crystal is mined, the wall does nothing
      - a wall, then a crystal: ((10, 19) then (10, 20)): the second test still mines the crystal
      - one frame, two different crystals: the x step mines (6, 5), the y step mines (5, 6)
      - north-east (angle 896): the x step touches the open gate (15, 5) once, STATE = 2, then the y step still moves POS_Y
      - moving west into a crystal: cx = (nx - R) >> 16 = 3: mined
      - moving west (angle 512, Up) into the same crystal
      - moving south into a crystal below: angle 256 ... (20, 20) from above
      - moving north into the same crystal from below with Up at angle 768
      - backwards (Down at angle 256) into the crystal (20, 20) from below
      - dx = 0 (angle 256): the x step is skipped, so the overlapped crystal (11, 3) is not mined
      - dy = 0 (angle 0): the y step is skipped, so the overlapped crystal (4, 5) is not mined
      - STATE = 2 does not stop MOVE: the gate sets it, the M key still toggles the map
      - the gate opening beeps with CRYSTALS_TOTAL 1 and one crystal: GATE_OPEN = 1 (1356, 2712)
      - a crystal with the gate already open and CRYSTALS = total - 1: mined, GATE_OPEN stays 1, both beeps
      - x axis, moving east, (10, 2) gate above (10, 3) crystal: the upper (-R) cell is tested first: the open gate beep, then the crystal beep (SOUND_LEFT 6)
      - x axis, moving west, (10, 2) gate above (10, 3) crystal: the upper (-R) cell is tested first: the open gate beep, then the crystal beep (SOUND_LEFT 6)
      - x axis, moving east, (10, 21) crystal above (10, 22) gate: the upper (-R) cell is tested first: the crystal beep, then the open gate beep (SOUND_LEFT 20)
      - x axis, moving west, (10, 21) crystal above (10, 22) gate: the upper (-R) cell is tested first: the crystal beep, then the open gate beep (SOUND_LEFT 20)
      - y axis, moving south, (16, 14) gate left of (17, 14) crystal: the left (-R) cell is tested first: the open gate beep, then the crystal beep (SOUND_LEFT 6)
      - y axis, moving north, (16, 14) gate left of (17, 14) crystal: the left (-R) cell is tested first: the open gate beep, then the crystal beep (SOUND_LEFT 6)
      - y axis, moving south, (13, 14) crystal left of (14, 14) gate: the left (-R) cell is tested first: the crystal beep, then the open gate beep (SOUND_LEFT 20)
      - y axis, moving north, (13, 14) crystal left of (14, 14) gate: the left (-R) cell is tested first: the crystal beep, then the open gate beep (SOUND_LEFT 20)
      - MOVE must not change the keys, the other globals or (here) the rest of the map
      compared with the model: the serial text of every command in order
        72 DUMP(s), byte for byte (8925 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        35 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: the sound events between the syncs (51 expected)
```

Each scenario sets the keys with SETB, copies a record that sets STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT, POS_X, POS_Y and ANGLE, and copies the fixture map to MAP. After MOVE it dumps FRAME to PLANE_Y (56 bytes) and, where a crystal or gate is touched, 72 bytes of the map around it; every call is followed by a SYNC so that the speaker events of each frame are compared on their own.

**How to read a failure.** The report names the global, so you know which step to look at.

1. A step was not blocked (or blocked when it should not be): this is the report for scenario C, "edge exactly at 15.0", when the module moved although a wall was there:

```
M24 / image 'collide': FAIL
  checked: BOOT's breadcrumbs BDFVP; 65 output piece(s), 32 DUMP(s) byte for byte; speaker events in 31 interval(s)
1. DUMP DIFFERS (MOVE: east into the wall x = 15 (y = 5.5): the edge is exactly at 15.0: blocked)
   1 of 56 bytes at 0x1004 differ (command 8: DUMP 56 bytes at 0x1004 (MOVE: east into the wall x = 15 (y = 5.5): the edge is exactly at 15.0: blocked))
   POS_X expected 000EB100 got 000EC000
   ok: FRAME, STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y
```

   POS_X moved by 0x0F00 (3840): the leading edge test was one unit too generous: the edge was computed from POS_X and not from nx, or the sign of dx was not used for the edge, or the compare read the wrong cell. Write down the test's title, because it names the scenario (the case numbers in section 5).

2. Sticky blocked. If MOVE clears `blocked` between the two tests, then in scenario G (one crystal read twice) the module moves although it mined the crystal:

```
M24 / image 'touch': FAIL
  checked: BOOT's breadcrumbs BDFVP; 108 output piece(s), 71 DUMP(s) byte for byte; speaker events in 35 interval(s)
1. DUMP DIFFERS (MOVE: sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move (frame 1))
   1 of 56 bytes at 0x1004 differ (command 8: DUMP 56 bytes at 0x1004 (MOVE: sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move (frame 1)))
   POS_X expected 0009B100 got 0009C000
   ok: FRAME, STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, SOUND_LEFT, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y
```

3. A touch that should have happened did not (the crystal was not mined: the module did not call TOUCH, or called it with the wrong index, or with the index in the wrong register):

```
M24 / image 'touch': FAIL
  checked: BOOT's breadcrumbs BDFVP; 108 output piece(s), 71 DUMP(s) byte for byte; speaker events in 35 interval(s)
1. DUMP DIFFERS (map rows around cell 130 after: sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move (frame 1))
   1 of 72 bytes at 0x206A differ (command 9: DUMP 72 bytes at 0x206A (map rows around cell 130 after: sticky blocked: crystal (10, 5) entered exactly: first test mines it, the second reads 0, POS_X does not move (frame 1)))
   MAP cell (x=10, y=5) expected 00 got 05
```

4. Speaker events (the number of TOUCH calls or their order is wrong). Here the interval of scenario G with CRYSTALS = 5 shows only two of its three beeps:

```
M24 / image 'touch': FAIL
  checked: BOOT's breadcrumbs BDFVP; 108 output piece(s), 72 DUMP(s) byte for byte
1. SPEAKER EVENTS differ between sync 4 and sync 5
   expected: on (reload 1356, about 880 Hz), on (reload 1356, about 880 Hz), on (reload 2712, about 440 Hz)
   got:      on (reload 1356, about 880 Hz), on (reload 2712, about 440 Hz)
```

   Look at the dump reports above it: CRYSTALS, GATE_OPEN and the map show whether a TOUCH was missing (a test cell skipped after the first blocked) or made twice. If the events are the right ones in the wrong order, the two test cells were visited in the wrong order (the cell at +R before the cell at -R), see scenario H.

5. A line that starts `preflight:M06` or names M23, M25, M31 blames the dependency: stop and report it.
6. A CRASH line (`X 00009A..`) gives an address in your slot: the test tool names the line of `src/M24.hex`. A crash at an address in the slot's CC padding means a jump went past the end.

## 8. Pitfalls

- **dx = 0 or dy = 0 means no step at all** (no test cell, no TOUCH), even when the player's box overlaps a crystal. Test for zero, not for "not positive".
- **The test cells are tested in the order -R, +R, and both are always tested**, even when the first blocked and even when the first mined the crystal. Do not stop after the first blocking cell.
- **Read MAP at the moment of the test.** The second test must see the first TOUCH's effect. Do not read both cells before calling TOUCH.
- **`blocked` is set by either test and never cleared inside the step.** Reset it to 0 only at the start of each axis.
- **Step 4 uses the POS_X that step 3 left**, not the value you read at the start.
- **Use `sar`, not `shr`,** after the products; the negative products must round down. And use `imul`, not `mul` (R-IMUL2 is a signed 32-bit product).
- **CAMERA must be called after ANGLE is changed and before DIR is read, and always**, also with no key held. Do not mask ANGLE yourself.
- **Two keys for one action count once.** `or al, cl` first, then one `sub`/`add` (or one `add edx`/`sub edx`). Up and Down together cancel (sp = 0).
- **Key bytes, not dwords.** Load a key with a byte form (R-ABS-LOAD-AL, R-ABS-LOAD-B, R-KEY-*), and compare with the byte forms (R-ABS-ALU-IMM8-B). A dword load reads four keys.
- **TOUCH wants the cell index in EAX (0 to 575), not an address.** `index = row * 24 + column`; for the x step the row comes from POS_Y and the column is cx; for the y step the row is cy and the column comes from POS_X. Do not swap them.
- **Every call clobbers every register.** After CAMERA reload from globals; after TOUCH use only S0 to S4 and the globals.
- **The edge offset is +R if dx > 0, -R if dx < 0**; the two test cells use POS_Y -/+ R whatever the sign of dx.
- **Imm8 forms are sign-extended.** 0x4000 and 0x0F00 need the imm32 forms; 8 and 24 fit imm8.
- **The first line of the module must be your first instruction.** If the helper sits before the code, start with the short jump over it.
- **Re-check every short jump against the ruler** whenever a part changes size, and the helper's address in its CALL sequences too.
- **MOVE runs all five steps even when STATE = 2**: never read STATE here.

## 9. Not specified

Nothing is left open in the outputs: POS, ANGLE, DIR, PLANE, SHOW_MAP, KEYS_HIT[M], CRYSTALS, GATE_OPEN, STATE, SOUND_LEFT, MAP and the speaker events are all compared with the model after every call, and every other global and key byte must be unchanged. The scratch block is yours and is never read by a test. The registers on return are not specified.
