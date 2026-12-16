# M26 LEVEL_INIT: start a game from the level data

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M26.hex`.

## 1. Header

**What it is for.** LEVEL_INIT copies the maze from the level data module (D01 LEVEL) into the working map MAP, takes the player's start position, start angle and the number of crystals from the level's header, and sets the counters for a new game. MAIN calls it whenever a new game starts (at start-up, on Enter from the title screen, and on Enter from the escape screen), so it must give the same result however much the previous game changed.

| Item | Value |
|---|---|
| Module | M26 LEVEL_INIT |
| Wave | A |
| File | `src/M26.hex` (the coding sheet is `sheets/M26.md`) |
| Slot | 0x9D00-0x9DFF (the module's code starts at 0x9D00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 89 bytes (section 6). |
| Scratch block | `R-SCR-LEVEL_INIT`: 0x5680-0x56BF (64 B), first dword bytes `80 56 00 00`. This module needs no scratch memory. |
| Must have passed first | M00, T01, M02 (the test image holds them; the level data D01 is **not** needed: the test puts its own test level into D01's slot) |
| Test | `tools/test M26` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-LEVEL_INIT-LEVEL_INIT`) | Registers it takes |
|---|---|---|---|---|
| LEVEL_INIT (slot +0) | 0x9D00 | `00 9D 00 00` | `BD 00 9D 00 00 FF D5` | none |

Nothing is passed in (the test calls with all registers 0). **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; no x87 here).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| LEVEL, START_X | 0xA300 | `00 A3 00 00` | dword | signed 16.16 fixed point (FX) | 1.5 to 22.5 in a real level (one cell = 0x00010000) | **read**, copied unchanged to POS_X |
| LEVEL, START_Y | 0xA304 | `04 A3 00 00` | dword | signed FX | 1.5 to 22.5 | **read**, copied unchanged to POS_Y |
| LEVEL, START_ANGLE | 0xA308 | `08 A3 00 00` | dword | unsigned angle, 0-1023 (1024 = full turn) | 0 to 1023 | **read**, copied unchanged to ANGLE |
| LEVEL, CRYSTALS_TOTAL | 0xA30C | `0C A3 00 00` | dword | unsigned | 7 in the game, 3 in one test | **read**, copied unchanged to CRYSTALS_TOTAL (do not write a 7 yourself) |
| LEVEL, the map | 0xA310-0xA54F | `10 A3 00 00` (first byte) | 576 bytes | unsigned bytes | 0-6 (cell kinds) | **read**, copied unchanged to MAP |
| MAP | 0x2000-0x223F | `00 20 00 00` | 576 bytes, MAP[y x 24 + x] | unsigned bytes | 0-6 | **written**: all 576 bytes |
| the 16 bytes before MAP and the 16 after it | 0x1FF0-0x1FFF and 0x2240-0x224F | `F0 1F 00 00` and `40 22 00 00` | 16 bytes each | - | - | unchanged (the test checks them) |
| POS_X | 0x1020 | `20 10 00 00` | dword | signed FX | any | **written**: LEVEL START_X |
| POS_Y | 0x1024 | `24 10 00 00` | dword | signed FX | any | **written**: LEVEL START_Y |
| ANGLE | 0x1028 | `28 10 00 00` | dword | unsigned | 0-1023 | **written**: LEVEL START_ANGLE |
| CRYSTALS_TOTAL | 0x1010 | `10 10 00 00` | dword | unsigned | 0-255 | **written**: LEVEL CRYSTALS_TOTAL |
| CRYSTALS | 0x100C | `0C 10 00 00` | dword | unsigned | 0 | **written**: 0 (value bytes `00 00 00 00`) |
| GATE_OPEN | 0x1014 | `14 10 00 00` | dword | unsigned | 0 | **written**: 0 (`00 00 00 00`) |
| SHOW_MAP | 0x1018 | `18 10 00 00` | dword | unsigned | 1 | **written**: 1 (value bytes `01 00 00 00`) |
| STATE | 0x1008 | `08 10 00 00` | dword | unsigned | any | **unchanged** (LEVEL_INIT does not start the game; MAIN sets the state) |
| every other global from FRAME (0x1004) to RECT_H (0x1098), SOUND_LEFT, DIR_X, DIR_Y included | 0x1004-0x109B | - | - | - | - | **unchanged** (the test pre-fills them with `5A 5A 5A 5A` and compares them) |
| the module's scratch block | 0x5680-0x56BF | `80 56 00 00` | 64 bytes | - | - | not needed; never compared |

**Jump conditions.** This module makes no comparisons and no jumps: it is one straight run of instructions, so there is nothing to choose between JB, JL and the other jumps.

## 4. Calls it makes

None. LEVEL_INIT calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in it. It only reads the level data (0xA300-0xA54F) and writes MAP and eight globals.

## 5. What it does

DESIGN.md section 9, quoted verbatim:

> **LEVEL_INIT**: copy the 576 map bytes from LEVEL+16 to MAP; POS_X, POS_Y, ANGLE, CRYSTALS_TOTAL from the LEVEL header; CRYSTALS = 0, GATE_OPEN = 0, SHOW_MAP = 1.

And the layout of the data it reads (also DESIGN.md section 9, verbatim, its first two sentences):

> **LEVEL** (data at 0xA300): dword START_X (FX), dword START_Y (FX), dword START_ANGLE, dword CRYSTALS_TOTAL (7), then 576 map bytes, row by row. Cell values: 0 empty, 1 stone, 2 brick, 3 wood, 4 moss, 5 crystal, 6 gate.

1. Copy the 576 map bytes that start at LEVEL + 16 (0xA310) to MAP (0x2000), byte for byte, in the same order. 576 bytes are 144 dwords, so a dword copy works.
2. Copy the four header dwords one by one: LEVEL + 0 (0xA300) to POS_X (0x1020), LEVEL + 4 (0xA304) to POS_Y (0x1024), LEVEL + 8 (0xA308) to ANGLE (0x1028), LEVEL + 12 (0xA30C) to CRYSTALS_TOTAL (0x1010). Note that the four targets are not in the same order as the header: POS_X, POS_Y, ANGLE sit together at 0x1020-0x1028, CRYSTALS_TOTAL is elsewhere, at 0x1010. START_X and START_Y are FX values (16.16 fixed point) and are copied as they are; nothing is converted.
3. Set the three counters: CRYSTALS (0x100C) = 0, GATE_OPEN (0x1014) = 0, SHOW_MAP (0x1018) = 1 (each a whole dword).
4. Change nothing else. In particular STATE (0x1008) and every other global keep their values.

**Worked example** (the test's 'pattern' level, computed with the workshop's model; the header and the first bytes of the map are what the test puts into the D01 slot):

- The 16 header bytes at 0xA300, as dwords and as bytes: START_X 22.5 = 0x00168000 = `00 80 16 00`; START_Y 1.5 = 0x00018000 = `00 80 01 00`; START_ANGLE 1023 = 0x000003FF = `FF 03 00 00`; CRYSTALS_TOTAL 3 = `03 00 00 00`. Together: `00 80 16 00 00 80 01 00 FF 03 00 00 03 00 00 00`.
- Map row 0 (bytes 0xA310-0xA327, and after the call MAP[0]-MAP[23] at 0x2000-0x2017): `00 05 03 01 06 04 02 00 05 03 01 06 04 02 00 05 03 01 06 04 02 00 05 03`.
- Map row 23 (the last 24 bytes: 0xA538-0xA54F in the level data, 0x2228-0x223F in MAP): `06 00 04 01 05 06 03 00 04 05 02 06 03 04 01 05 02 03 00 04 01 02 06 03`; the last four, which a copy that stops early forgets, are `01 02 06 03` (MAP cells (20, 23), (21, 23), (22, 23), (23, 23)).
- Before the call the test sets: MAP = `77` everywhere; STATE = 2; CRYSTALS = 99; CRYSTALS_TOTAL = 0x1234; GATE_OPEN = 1; SHOW_MAP = 0; POS_X = 0x00777777; POS_Y = 0x00888888; ANGLE = 0x555; every other global = 0x5A5A5A5A.
- After the call, expected: POS_X = 0x00168000, POS_Y = 0x00018000, ANGLE = 0x000003FF, CRYSTALS_TOTAL = 0x00000003, CRYSTALS = 0, GATE_OPEN = 0, SHOW_MAP = 1; STATE = 2 (kept); FRAME, SOUND_LEFT, DIR_X ... RECT_H = 0x5A5A5A5A (kept).
- The test then 'plays': it clears and changes map cells, sets CRYSTALS = 7, CRYSTALS_TOTAL = 7, GATE_OPEN = 1, SHOW_MAP = 0, STATE = 1, POS_X = 0x00123456, POS_Y = 0x00654321, ANGLE = 77, SOUND_LEFT = 5, and calls LEVEL_INIT a second time. Expected after it: the same map and the same seven values as after the first call; but STATE = 1 and SOUND_LEFT = 5 (kept, not reset).

(The other two images, seed11 and seed12, use random levels made by the model, with other start cells, angles and wall textures; the same steps apply.)

## 6. A suggested plan

One straight run of instructions, no loop and no jump: a dword block copy for the map, then eight single-dword copies and stores. This is a suggestion; any code that gives the right memory passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** ESI = source pointer and EDI = destination pointer for the block copy (the string instructions use them); ECX = the dword count; EAX = the temporary for the header copy (a load and a store, `R-ABS-LOAD-EAX` and `R-ABS-STORE-EAX`). ESP is never touched; no push or pop; EBP unused. No scratch block.

**Constants and addresses you type.**

| What | Value | As 4 bytes (little-endian) |
|---|---|---|
| source of the copy: LEVEL + 16 | 0xA310 | `10 A3 00 00` |
| destination: MAP | 0x2000 | `00 20 00 00` |
| count: 576 / 4 | 144 = 0x90 | `90 00 00 00` |
| LEVEL + 0, + 4, + 8, + 12 | 0xA300, 0xA304, 0xA308, 0xA30C | `00 A3 00 00`, `04 A3 00 00`, `08 A3 00 00`, `0C A3 00 00` |
| POS_X, POS_Y, ANGLE, CRYSTALS_TOTAL | 0x1020, 0x1024, 0x1028, 0x1010 | `20 10 00 00`, `24 10 00 00`, `28 10 00 00`, `10 10 00 00` |
| CRYSTALS, GATE_OPEN, SHOW_MAP | 0x100C, 0x1014, 0x1018 | `0C 10 00 00`, `14 10 00 00`, `18 10 00 00` |
| the values 0 and 1 as dwords | 0, 1 | `00 00 00 00`, `01 00 00 00` |

Every constant here is a 4-byte address or a 4-byte immediate, so `R-WARN-IMM8` does not bite. All the bytes are ready to type; nothing needs computing.

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (direction flag clear: ESI and EDI count up) | R-CLD | 1 |
| +1 |  | mov esi, LEVEL+16 = 0xA310 (the map inside the level data; constant bytes 10 A3 00 00) | R-MOV-IMM32 (register ESI = 6) | 5 |
| +6 |  | mov edi, MAP = 0x2000 (constant bytes 00 20 00 00) | R-MOV-IMM32 (register EDI = 7) | 5 |
| +11 |  | mov ecx, 144 (576 / 4 dwords; constant bytes 90 00 00 00) | R-MOV-IMM32 (register ECX = 1) | 5 |
| +16 |  | rep movsd (copies the 576 map bytes) | R-REP-MOVSD | 2 |
| +18 |  | mov eax, [LEVEL+0] (START_X; address bytes 00 A3 00 00) | R-ABS-LOAD-EAX | 5 |
| +23 |  | mov [POS_X], eax (address bytes 20 10 00 00) | R-ABS-STORE-EAX | 5 |
| +28 |  | mov eax, [LEVEL+4] (START_Y; 04 A3 00 00) | R-ABS-LOAD-EAX | 5 |
| +33 |  | mov [POS_Y], eax (24 10 00 00) | R-ABS-STORE-EAX | 5 |
| +38 |  | mov eax, [LEVEL+8] (START_ANGLE; 08 A3 00 00) | R-ABS-LOAD-EAX | 5 |
| +43 |  | mov [ANGLE], eax (28 10 00 00) | R-ABS-STORE-EAX | 5 |
| +48 |  | mov eax, [LEVEL+12] (CRYSTALS_TOTAL; 0C A3 00 00) | R-ABS-LOAD-EAX | 5 |
| +53 |  | mov [CRYSTALS_TOTAL], eax (10 10 00 00) | R-ABS-STORE-EAX | 5 |
| +58 |  | mov dword [CRYSTALS], 0 (address 0C 10 00 00, value 00 00 00 00) | R-ABS-MOV-IMM32 | 10 |
| +68 |  | mov dword [GATE_OPEN], 0 (address 14 10 00 00, value 00 00 00 00) | R-ABS-MOV-IMM32 | 10 |
| +78 |  | mov dword [SHOW_MAP], 1 (address 18 10 00 00, value 01 00 00 00) | R-ABS-MOV-IMM32 | 10 |
| +88 |  | ret | R-RET | 1 |

**Byte budget.** set-up 16; copy 2; header 40; constants 30; end 1; total about **89** of 256 bytes.

**Shorter variant (optional).** POS_X, POS_Y and ANGLE sit side by side at 0x1020, 0x1024, 0x1028, in the same order as the first three header dwords (0xA300, 0xA304, 0xA308). So one `rep movsd` with ECX = 3, ESI = 0xA300 and EDI = 0x1020 copies all three. ESI then points at 0xA30C, the CRYSTALS_TOTAL dword: `lodsd` (`R-LODSD`) loads it into EAX and moves ESI on to 0xA310, which is where the map copy starts, so ESI needs no reload for it. One `R-ABS-STORE-EAX` stores CRYSTALS_TOTAL. This saves about 20 bytes; it is no faster in any way that matters. Use the plain plan above first.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-REP-MOVSD`, `R-ABS-LOAD-EAX`, `R-ABS-STORE-EAX`, `R-ABS-MOV-IMM32`, `R-RET` (and `R-LODSD` for the variant). For the rules: `R-USE-LE`, `R-WARN-DIR`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the addresses: `R-TBL-LEVEL`, `R-TBL-MAP`, `R-GLB-POS_X`, `R-GLB-POS_Y`, `R-GLB-ANGLE`, `R-GLB-CRYSTALS`, `R-GLB-CRYSTALS_TOTAL`, `R-GLB-GATE_OPEN`, `R-GLB-SHOW_MAP`.

## 7. The test

`tools/test M26 --describe` prints (copied from the tool):

```
Test plan for M26 LEVEL_INIT (test definition: tools/model/tests/m26.py)
  slot 0x9D00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'seed11': LEVEL_INIT with the model's test level, seed 11
      contains: M00, T01, M02, M26; test data in the slot of D01
      commands: 28 of at most 320 (END included)
      - before: junk in the outputs, MAP spoiled with 0x77, the other globals 0x5A
          plus 10 set-up commands (FILL, SET)
      - LEVEL_INIT on a fresh start
          11. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT
          12. DUMP 608 bytes at 0x1FF0 (MAP (576 bytes) and its guards after LEVEL_INIT)
          13. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after LEVEL_INIT (STATE still 2))
      - LEVEL_INIT again after a game was played: crystals mined, gate open, map hidden, player moved
          25. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT (second call)
          26. DUMP 608 bytes at 0x1FF0 (MAP and its guards after the second LEVEL_INIT)
          27. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept))
          28. END
          plus 11 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        4 DUMP(s), byte for byte (1520 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'seed12': LEVEL_INIT with the model's test level, seed 12
      contains: M00, T01, M02, M26; test data in the slot of D01
      commands: 28 of at most 320 (END included)
      - before: junk in the outputs, MAP spoiled with 0x77, the other globals 0x5A
          plus 10 set-up commands (FILL, SET)
      - LEVEL_INIT on a fresh start
          11. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT
          12. DUMP 608 bytes at 0x1FF0 (MAP (576 bytes) and its guards after LEVEL_INIT)
          13. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after LEVEL_INIT (STATE still 2))
      - LEVEL_INIT again after a game was played: crystals mined, gate open, map hidden, player moved
          25. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT (second call)
          26. DUMP 608 bytes at 0x1FF0 (MAP and its guards after the second LEVEL_INIT)
          27. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept))
          28. END
          plus 11 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        4 DUMP(s), byte for byte (1520 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'pattern': LEVEL_INIT with a pattern map, start in the north-east, angle 1023, total 3
      contains: M00, T01, M02, M26; test data in the slot of D01
      commands: 28 of at most 320 (END included)
      - before: junk in the outputs, MAP spoiled with 0x77, the other globals 0x5A
          plus 10 set-up commands (FILL, SET)
      - LEVEL_INIT on a fresh start
          11. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT
          12. DUMP 608 bytes at 0x1FF0 (MAP (576 bytes) and its guards after LEVEL_INIT)
          13. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after LEVEL_INIT (STATE still 2))
      - LEVEL_INIT again after a game was played: crystals mined, gate open, map hidden, player moved
          25. CALL M26 LEVEL_INIT (b=0x0, c=0x0) - LEVEL_INIT (second call)
          26. DUMP 608 bytes at 0x1FF0 (MAP and its guards after the second LEVEL_INIT)
          27. DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept))
          28. END
          plus 11 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        4 DUMP(s), byte for byte (1520 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

In words: each of the three images (seed11, seed12, pattern) puts a different level into the D01 slot (the real game level is not used), then (1) fills MAP and 16 guard bytes on each side with `77`, fills all globals from FRAME to RECT_H with `5A 5A 5A 5A` and sets STATE = 2 and junk values in the eight output globals; (2) calls LEVEL_INIT and dumps 608 bytes at 0x1FF0 (16 guard bytes, MAP, 16 guard bytes) and 152 bytes at 0x1004 (all those globals); (3) plays a game in memory (changes map cells, counters, position, STATE = 1, SOUND_LEFT = 5), calls LEVEL_INIT a second time, and dumps both areas again. Every dump is compared byte for byte with what the model computes; differing bytes are reported by global name or MAP cell. Different levels in each image prove that you copy the data and do not assume the game level; the pattern level has a different value in nearly every neighbouring cell, so a copy that repeats or skips something shows at once.

**How to read a failure.** The report names the image, the dump, how many bytes differ, and then the globals or MAP cells that differ (`expected` is the model, `got` is your module). A realistic report (module that copied the wrong header dword into ANGLE, forgot to set SHOW_MAP and left the junk 0x1234 in CRYSTALS_TOTAL):

```
M26 / image 'pattern': FAIL
  checked: BOOT's breadcrumbs BDFVP; 6 output piece(s), 2 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (FRAME .. RECT_H after LEVEL_INIT (STATE still 2))
   6 of 152 bytes at 0x1004 differ (command 13: DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after LEVEL_INIT (STATE still 2)))
   CRYSTALS_TOTAL expected 00000003 got 00001234
   SHOW_MAP expected 00000001 got 00000000
   ANGLE expected 000003FF got 00018000
   ok: FRAME, STATE, CRYSTALS, GATE_OPEN, SOUND_LEFT, POS_X, POS_Y, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X ...
2. DUMP DIFFERS (FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept))
   5 of 152 bytes at 0x1004 differ (command 27: DUMP 152 bytes at 0x1004 (FRAME .. RECT_H after the second LEVEL_INIT (STATE 1 and SOUND_LEFT 5 kept)))
   CRYSTALS_TOTAL expected 00000003 got 00000007
   SHOW_MAP expected 00000001 got 00000000
   ANGLE expected 000003FF got 00018000
   ok: FRAME, STATE, CRYSTALS, GATE_OPEN, SOUND_LEFT, POS_X, POS_Y, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST, COL, RAY_DIR_X ...
```

Read it this way: the dump named 'FRAME .. RECT_H after LEVEL_INIT' differs in six bytes, in three globals. `CRYSTALS_TOTAL expected 00000003 got 00001234`: the junk the test left there is still there, the header dword was not copied (or it was stored into another address). `SHOW_MAP expected 00000001 got 00000000`: the 1 was not stored, or stored into the wrong dword. `ANGLE expected 000003FF got 00018000`: ANGLE holds START_Y (0x00018000), the header dword at LEVEL + 4 was copied instead of the one at LEVEL + 8. The line `ok: FRAME, STATE, ...` lists the globals that were right, including all the ones that had to stay unchanged. The same three lines appear again for the second dump, because the second call shows the same fault; only the `got` value of CRYSTALS_TOTAL differs, and the count is 5 bytes: before the second call the test leaves a 7 in CRYSTALS_TOTAL, so a module that never copies the header dword shows `got 00000007`. Other reports:

```
M26 / image 'pattern': FAIL
  checked: BOOT's breadcrumbs BDFVP; 6 output piece(s), 2 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (MAP (576 bytes) and its guards after LEVEL_INIT)
   4 of 608 bytes at 0x1FF0 differ (command 12: DUMP 608 bytes at 0x1FF0 (MAP (576 bytes) and its guards after LEVEL_INIT))
   MAP cell (x=20, y=23) expected 01 got 77
   MAP cell (x=21, y=23) expected 02 got 77
   MAP cell (x=22, y=23) expected 06 got 77
   MAP cell (x=23, y=23) expected 03 got 77
2. DUMP DIFFERS (MAP and its guards after the second LEVEL_INIT)
   ...
```

This is a copy that stops four bytes early (the count was 143 dwords): MAP cells (20, 23) to (23, 23), the last four, still hold the test's `77`. Cell (x, y) is at 0x2000 + y x 24 + x, so (20, 23) is 0x2000 + 552 + 20 = 0x223C.

- `524 of 608 bytes at 0x1FF0 differ` with `MAP cell (x=1, y=0) expected 05 got 80`, `(x=2, y=0) expected 03 got 16` and so on, ending in `... and 504 more differences`: the copy started at LEVEL + 0 instead of LEVEL + 16. The header bytes `00 80 16 00 00 80 01 00 ...` landed in the map cells (`80`, `16` ...) and the whole map is shifted by 16 bytes. (A report lists at most 20 differences, then counts the rest.)
- `address 0x1FF0 expected 77 77 got 00 00` or `address 0x2240 expected 77 77 77 77 got 01 02 03 04`: bytes outside MAP, in the 16-byte guard before it (0x1FF0-0x1FFF) or after it (0x2240-0x224F), were written. A count of 576 dwords instead of 144 writes four times too much and shows up like this (the extra writes go into the area after MAP, from 0x2240 up to 0x28FF).
- `STATE expected 00000002 got 00000000` (the first dump) or `STATE expected 00000001 got 00000000` (after the second call): the module wrote a global it must not touch, here it cleared STATE; the 'ok:' line shows every other global was right. The same report with any other global name means that one was changed.
- `C! ...`: after the call ESP, the direction flag or the x87 stack differ (a push without a pop, `std` left on).
- A `CRASH` report: the CPU ran off the end of the module (missing `ret`) or into a bad address; the report names the offset in the slot.

## 8. Pitfalls

- **The map starts at LEVEL + 16**, not at LEVEL + 0: the first 16 bytes are the header. Source 0xA310, not 0xA300.
- **144 dwords, not 576.** `rep movsd` counts dwords. (576 bytes / 4 = 144 = 0x90.) With a byte copy (`rep movsb`) the count is 576 = 0x240, bytes `40 02 00 00`.
- **The direction flag** must be clear for the string instructions (`cld` first costs one byte and makes it safe).
- **Pair the header dwords right.** LEVEL + 0 to POS_X, + 4 to POS_Y, + 8 to ANGLE, + 12 to CRYSTALS_TOTAL. The globals are not in the header's order (CRYSTALS_TOTAL is at 0x1010, the position at 0x1020). The `ANGLE expected 000003FF got 00018000` report above is that mistake.
- **Whole dwords.** All globals are dwords; store 4 bytes, never one (a byte store leaves the junk `5A`/`77` bytes in the other three). `R-ABS-MOV-IMM32` stores a whole dword; `R-ABS-MOV-IMM8` does not.
- **Do not hard-code the numbers.** The tests use levels with 3 crystals, other start cells and other angles: copy from the LEVEL header. A module that stores 7 or 5.5 passes the game level and fails the test.
- **SHOW_MAP = 1**, not 0: the map is visible at the start of a game (the player can hide it with M). CRYSTALS = 0 and GATE_OPEN = 0 reset a game that was played before; the second call in the test checks exactly that.
- **Touch nothing else.** STATE stays as MAIN set it, SOUND_LEFT and all the other globals are not yours; the test pre-fills them and compares.
- **Direction of register forms** (`R-WARN-DIR`): when two registers are named, the reg field is the destination.
- **No loops needed.** If you write one, keep every rel8 right (`tools/build ruler`); the plan above needs no jump at all.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of MAP, the guards and the globals FRAME to RECT_H is compared. Not compared, **not specified: leave it as you like**: all registers except ESP on return, the flags, this module's scratch block (0x5680-0x56BF), and the content of the level data itself (LEVEL is only read). BOOT_DRIVE (0x109C) is outside the compared range. What the module does if LEVEL holds invalid data (a map byte above 6, an angle above 1023) is not specified either: it copies, it does not check.
