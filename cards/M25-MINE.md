# M25 MINE

## 1. Header

- **Module**: M25 MINE (its entry is called TOUCH), wave B. Small, but it calls SOUND.BEEP, which changes every register, so values have to be reloaded from memory after a call.
- **What it is for**: MOVE calls TOUCH(EAX = cell index) whenever the player walks into a cell that is not empty. TOUCH mines a crystal (and opens the gate when the last one is mined) or lets the player through an open gate (which ends the game).
- **File**: `src/M25.hex`
- **Slot**: 0x9C00 to 0x9CFF (256 bytes). Size limit: 256 bytes. The plan in section 6 needs about 130 bytes.
- **Scratch block** (R-SCR-MINE): 0x5640-0x567F (64 bytes). First dword at 0x5640, address bytes `40 56 00 00`. The plan does not need it.
- **Needs before it can be tested**: M00, T01, M02 and M31 (SOUND) must have passed. The test runs the real BEEP and checks the speaker.

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table).

| Entry | Address | Address bytes | CALL (R-ENT-MINE-TOUCH) | Registers in |
|---|---|---|---|---|
| MINE.TOUCH | 0x9C00 | `00 9C 00 00` | `BD 00 9C 00 00 FF D5` | EAX = cell index 0-575 (row x 24 + column) |

It ends with `ret` (R-RET) on every path. The caller may lose every register except ESP.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Access |
|---|---|---|---|---|---|---|
| index (in EAX) | | | dword | unsigned | 0-575 | read |
| MAP table | 0x2000 | `00 20 00 00` | 576 bytes, one per cell | unsigned byte | 0-6 | read; the byte at MAP + index is **set to 0** when it is a crystal |
| CRYSTALS | 0x100C | `0C 10 00 00` | dword | unsigned | 0-65535 in the test | read, then **written** (+1) for a crystal |
| CRYSTALS_TOTAL | 0x1010 | `10 10 00 00` | dword | unsigned | 0-65535 in the test | read |
| GATE_OPEN | 0x1014 | `14 10 00 00` | dword | unsigned | 0 or 1 | read; **written** (1) when the last crystal is mined |
| STATE | 0x1008 | `08 10 00 00` | dword | unsigned | 0, 1 or 2 | **written** (2) by the open gate |
| SOUND_LEFT | 0x101C | `1C 10 00 00` | dword | unsigned | 0 to 0x7FFFFFFF (the game uses 1-30) | not written by MINE; BEEP sets it (see below) |
| every other global and every other map byte | | | | | | left unchanged (the test dumps FRAME to SOUND_LEFT and the map) |

Jump conditions, one per compare:

| Compare | Meaning | Jump |
|---|---|---|
| the map byte against 5 | equality (byte compare) | JNE = not a crystal (R-JNE) |
| CRYSTALS against CRYSTALS_TOTAL | **equality only**, not "at least" | JNE = no gate yet (R-JNE) |
| the map byte against 6 | equality (byte compare) | JNE = not the gate (R-JNE) |
| GATE_OPEN against 1 | equality | JNE = gate sealed (R-JNE) |

No product, no division, no signed number.

## 4. Calls it makes

| Call | Bytes | What the callee needs | What it changes |
|---|---|---|---|
| SOUND.BEEP (R-ENT-SOUND-BEEP) | `BD 00 A2 00 00 FF D5` | EAX = PIT divisor, EBX = number of frames | every register (EAX-EDI) and the flags; sets SOUND_LEFT = EBX and starts the speaker; keeps ESP |

The three beeps (EAX = divisor, EBX = frames), with the divisor as the bytes to type:

| When | EAX = divisor | bytes | EBX = frames | bytes |
|---|---|---|---|---|
| a crystal is mined | 1356 | `4C 05 00 00` | 6 | `06 00 00 00` |
| ... and it was the last one | 2712 | `98 0A 00 00` | 30 | `1E 00 00 00` |
| the open gate is entered | 1140 | `74 04 00 00` | 20 | `14 00 00 00` |

## 5. What it does

DESIGN.md section 9, verbatim:

> **MINE**: TOUCH(EAX = cell index 0–575). v = MAP[index].
> - v = 5: MAP[index] = 0; CRYSTALS += 1; BEEP(1356, 6). If now CRYSTALS = CRYSTALS_TOTAL: GATE_OPEN = 1; BEEP(2712, 30).
> - v = 6 and GATE_OPEN = 1: STATE = 2; BEEP(1140, 20).
> - Anything else: nothing.

The same as numbered steps:

1. v = the byte at MAP + index (the index is in EAX; do not change EAX until you are done with it).
2. If v = 5: set that map byte to 0; add 1 to the dword CRYSTALS; call BEEP with EAX = 1356, EBX = 6. After the call load CRYSTALS from memory (BEEP has destroyed every register) and compare it with CRYSTALS_TOTAL. If they are **equal**: GATE_OPEN = 1, then BEEP with EAX = 2712, EBX = 30. Return.
3. If v = 6 and GATE_OPEN = 1: STATE = 2, then BEEP with EAX = 1140, EBX = 20. Return.
4. Otherwise return without changing anything (including cells 0-4, the sealed gate and a gate when GATE_OPEN is anything other than 1).

**Worked example 1** (the last crystal): MAP[274] = 5, CRYSTALS = 6, CRYSTALS_TOTAL = 7, GATE_OPEN = 0, EAX = 274. After the call: MAP[274] = 0, CRYSTALS = 7, GATE_OPEN = 1; BEEP(1356, 6) was called first and BEEP(2712, 30) second, so SOUND_LEFT ends as **30** (0x1E: BEEP sets it to the frames argument; the second beep overwrites the first). STATE is unchanged.

**Worked example 2** (not the last): CRYSTALS = 2, CRYSTALS_TOTAL = 7, MAP[index] = 5: CRYSTALS becomes 3, one beep (1356, 6), SOUND_LEFT = 6, GATE_OPEN unchanged (0).

**Worked example 3** (equality, not "at least"): CRYSTALS = 7, CRYSTALS_TOTAL = 7, GATE_OPEN = 1 or 0, a crystal is touched: CRYSTALS becomes 8; 8 is not equal to 7, so GATE_OPEN is **not** touched (it stays as it was) and there is only one beep. The same with CRYSTALS = 8, total 7, and with CRYSTALS_TOTAL = 0 (1 is not equal to 0). With CRYSTALS = 6, total 7, GATE_OPEN already 1: GATE_OPEN stays 1 and both beeps still sound.

**Worked example 4** (the gate): MAP[index] = 6, GATE_OPEN = 1, STATE = 1: STATE becomes 2, one beep (1140, 20), SOUND_LEFT = 20. The gate cell is **not** cleared. With GATE_OPEN = 0: nothing at all (no beep, STATE unchanged).

## 6. A suggested plan

**Registers**: EAX = the index at entry and then the working register; EBX = frames for BEEP. Nothing needs to survive a call except the memory globals, so no scratch dword is used; after each call reload from memory.

**Order of the code** (one entry, several `ret`; the longest jump is about 70 bytes, so all jumps are short and the ruler gives the distances):

1. `cmp byte [eax + MAP], 5` (R-DISP-ALU-IMM8-B, base EAX, n = 7, disp32 `00 20 00 00`, imm8 = 5); JNE to GATE (R-JNE). About 9 bytes.
2. Crystal path: byte [eax + MAP] = 0 (R-DISP-MOV-IMM8, base EAX, disp32 `00 20 00 00`); `inc dword [CRYSTALS]` (R-ABS-INC, address bytes `0C 10 00 00`); EAX = 1356 (R-MOV-IMM32); EBX = 6 (R-MOV-IMM32); call BEEP (R-CALL-SEQ, `BD 00 A2 00 00 FF D5`). About 30 bytes.
3. EAX = [CRYSTALS] (R-ABS-LOAD-EAX); `cmp eax, [CRYSTALS_TOTAL]` (R-ABS-ALU-LOAD, cmp, address bytes `10 10 00 00`); JNE to DONE (R-JNE). About 13 bytes.
4. dword [GATE_OPEN] = 1 (R-ABS-MOV-IMM32, address bytes `14 10 00 00`, immediate `01 00 00 00`); EAX = 2712 (R-MOV-IMM32); EBX = 30 (R-MOV-IMM32); call BEEP (R-CALL-SEQ). About 27 bytes.
5. DONE: `ret` (R-RET). 1 byte.
6. GATE: `cmp byte [eax + MAP], 6` (R-DISP-ALU-IMM8-B); JNE to DONE; `cmp dword [GATE_OPEN], 1` (R-ABS-ALU-IMM8, n = 7); JNE to DONE. About 20 bytes.
7. dword [STATE] = 2 (R-ABS-MOV-IMM32, address bytes `08 10 00 00`, immediate `02 00 00 00`); EAX = 1140 (R-MOV-IMM32); EBX = 20 (R-MOV-IMM32); call BEEP (R-CALL-SEQ); `ret` (R-RET). About 29 bytes. (A jump back to DONE instead of a second `ret` is also fine.)

**Byte budget**: about 9 + 30 + 13 + 27 + 1 + 20 + 29 = 129 bytes of 256.

**Card ids you will need**: R-DISP-ALU-IMM8-B, R-DISP-MOV-IMM8, R-ABS-INC, R-ABS-LOAD-EAX, R-ABS-ALU-LOAD, R-ABS-ALU-IMM8, R-ABS-MOV-IMM32, R-MOV-IMM32, R-CALL-SEQ, R-JNE, R-JREL, R-JTAB, R-RET, R-ENT-SOUND-BEEP. For checking: R-CONV-CALL, R-CONV-REGS, R-USE-LE.

## 7. The test

`tools/test M25 --describe` prints the following (the numbered command lines under each heading are left out of this copy to keep the card short; run the command to see every line):

```
Test plan for M25 MINE (test definition: tools/model/tests/m25.py)
  slot 0x9C00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M31
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'values': MINE.TOUCH for every cell value: crystals at the edges of the equal test, the gate open and sealed, with the speaker events of each case
      contains: M00, T01, M02, M31
      fixtures: 576 bytes at 0xA700; 744 bytes at 0xA940
      commands: 159 of at most 320 (END included)
      - the map goes to MAP
          plus 1 set-up command (COPY)
      - cell value 0 with GATE_OPEN = 0: nothing happens
          plus 1 set-up command (COPY)
      - cell value 0 with GATE_OPEN = 1: nothing happens
          plus 1 set-up command (COPY)
      - cell value 1 with GATE_OPEN = 0: nothing happens
          plus 1 set-up command (COPY)
      - cell value 1 with GATE_OPEN = 1: nothing happens
          plus 1 set-up command (COPY)
      - cell value 2 with GATE_OPEN = 0: nothing happens
          plus 1 set-up command (COPY)
      - cell value 2 with GATE_OPEN = 1: nothing happens
          plus 1 set-up command (COPY)
      - cell value 3 with GATE_OPEN = 0: nothing happens
          plus 1 set-up command (COPY)
      - cell value 3 with GATE_OPEN = 1: nothing happens
          plus 1 set-up command (COPY)
      - cell value 4 with GATE_OPEN = 0: nothing happens
          plus 1 set-up command (COPY)
      - cell value 4 with GATE_OPEN = 1: nothing happens
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 0, total 7, GATE_OPEN = 0: the first crystal of 7
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 5, total 7, GATE_OPEN = 0: crystal 6 of 7: no gate yet
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 6, total 7, GATE_OPEN = 0: the last crystal of 7: the gate opens (second beep)
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 7, total 7, GATE_OPEN = 1: an eighth crystal after the seventh: CRYSTALS 8 is not equal to 7, GATE_OPEN stays 1
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 7, total 7, GATE_OPEN = 0: CRYSTALS already 7 with the gate closed: 8 is not equal to 7, no gate
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 8, total 7, GATE_OPEN = 0: CRYSTALS above the total
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 0, total 1, GATE_OPEN = 0: a one-crystal level: the first opens the gate
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 99, total 100, GATE_OPEN = 0: crystal 100 of 100 (two-digit counts)
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 0, total 0, GATE_OPEN = 0: CRYSTALS_TOTAL 0: 1 is not equal to 0
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 6, total 7, GATE_OPEN = 1: the gate already open, the last crystal: GATE_OPEN stays 1, both beeps
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 65534, total 65535, GATE_OPEN = 0: crystal 65535 of 65535
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 2, total 7, GATE_OPEN = 0: crystal 3 of 7
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 3, total 7, GATE_OPEN = 0: crystal 4 of 7
          plus 1 set-up command (COPY)
      - crystal with CRYSTALS = 4, total 7, GATE_OPEN = 0: crystal 5 of 7
          plus 1 set-up command (COPY)
      - the open gate with STATE = 1: STATE becomes 2, BEEP(1140, 20)
          plus 1 set-up command (COPY)
      - the open gate with STATE = 0: STATE becomes 2, BEEP(1140, 20)
          plus 1 set-up command (COPY)
      - the open gate with STATE = 2: STATE becomes 2, BEEP(1140, 20)
          plus 1 set-up command (COPY)
      - the sealed gate with all crystals mined but GATE_OPEN = 0: nothing
          plus 1 set-up command (COPY)
      - the sealed gate: nothing
          plus 1 set-up command (COPY)
      - the open gate with CRYSTALS 3: the gate decides, not the count
          plus 1 set-up command (COPY)
      - the sealed gate with STATE 0: nothing
          plus 1 set-up command (COPY)
      - MINE must not change any other map cell or global
      compared with the model: the serial text of every command in order
        64 DUMP(s), byte for byte (1690 bytes), differences named by global, table cell or address
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: the sound events between the syncs (23 expected)

  image 'index': MINE.TOUCH at 40 different cell indices from 0 to 575: crystals mined (CRYSTALS counts up to 34, total 100) and open-gate cells touched
      contains: M00, T01, M02, M31
      fixtures: 576 bytes at 0xA700
      commands: 184 of at most 320 (END included)
      - the map goes to MAP; CRYSTALS_TOTAL 100, nothing mined yet
          plus 6 set-up commands (COPY, SET)
      - crystals at the first and last cells and at row ends
      - the sealed gate at indices 2, 21, 300, 301, 555, 570: nothing (GATE_OPEN = 0)
      - the open gate at 6 indices: STATE becomes 2 each time (reset to 1 before the next)
          plus 7 set-up commands (SET)
      - MINE must not change any other map cell or global
      compared with the model: the serial text of every command in order
        86 DUMP(s), byte for byte (2031 bytes), differences named by global, table cell or address
        42 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: the sound events between the syncs (40 expected)

  image 'sequence': MINE.TOUCH in the order of the game: walls, the sealed gate, seven crystals (the seventh opens the gate), the gate, a mined cell again
      contains: M00, T01, M02, M31
      fixtures: 576 bytes at 0xA700
      commands: 75 of at most 320 (END included)
      - a new game: 7 crystals in the level, gate sealed, STATE 1
          plus 7 set-up commands (COPY, SET)
      - touching walls, empty space and the sealed gate changes nothing
      - the crystals one after the other
      - the gate opens at the seventh; now the gate ends the game
      - a mined cell again, the gate again after the escape
          plus 1 set-up command (SET)
      - MINE must not change any other map cell or global
      compared with the model: the serial text of every command in order
        34 DUMP(s), byte for byte (1225 bytes), differences named by global, table cell or address
        16 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: the sound events between the syncs (11 expected)
```

Every case is a CALL followed by a DUMP of the 28 bytes from FRAME to SOUND_LEFT (0x1004-0x101F) and of the three map bytes around the touched cell, and the speaker events between the syncs are compared too (which tone, in PIT reload value, is on). Start with `tools/test M25 --image sequence` (the game's own order, small), then `values` (every cell value and every boundary of the equal test), then `index` (40 different cell indices).

**How to read a failure.** Real examples:

```
M25 / sequence: FAIL
  checked: BOOT's breadcrumbs BDFVP; 52 output piece(s), 33 DUMP(s) byte for byte; speaker events in 17 interval(s)
1. DUMP DIFFERS (after TOUCH(index 274), crystal number 7)
   1 of 28 bytes at 0x1004 differ (command 53: DUMP 28 bytes at 0x1004 (after TOUCH(index 274), crystal number 7))
   GATE_OPEN expected 00000001 got 00000000
   ok: FRAME, STATE, CRYSTALS, CRYSTALS_TOTAL, SHOW_MAP, SOUND_LEFT
```

This says: after the 7th crystal (CRYSTALS = 7 = CRYSTALS_TOTAL) GATE_OPEN should be 1 but is 0. Everything else, SOUND_LEFT included, is right: SOUND_LEFT is 30 only if the second BEEP ran, so the compare took the right path and the beep was made; the store `GATE_OPEN = 1` is missing or was done to the wrong address.

```
M25 / sequence: FAIL
  checked: BOOT's breadcrumbs BDFVP; 52 output piece(s), 34 DUMP(s) byte for byte
1. SPEAKER EVENTS differ between sync 15 and sync 16
   expected: on (reload 1140, about 1047 Hz)
   got:      no events
   no sound was started: BEEP must write the PIT (port 0x43, 0x42 twice) and set bits 0-1 of port 0x61
```

This says: the speaker should have started the 1140 tone (the open gate) between two syncs and no event happened: BEEP was not called on the gate path (or the path was not taken: check `cmp dword [GATE_OPEN], 1` and the byte compare with 6). The last line says what BEEP must have done; BEEP itself passed its own test, so the cause is in MINE.

A `C!` line (ESP changed) after a TOUCH means a `push` without its `pop`; this module needs no push. A CRASH `X` line with an address inside 0x9C00-0x9CFF means a short jump went to the wrong place.

## 8. Pitfalls

- **Byte compare for the map.** The map has one byte per cell. A dword compare (`cmp dword [eax + MAP], 5`) reads three neighbour cells too. Use R-DISP-ALU-IMM8-B, whose displacement is the MAP address.
- **Equality for the gate**: CRYSTALS = CRYSTALS_TOTAL, not CRYSTALS >= CRYSTALS_TOTAL (CRYSTALS = 7 and 8 with total 7 must not open or re-open anything; with CRYSTALS_TOTAL = 0 a crystal gives 1, which is not equal to 0).
- **BEEP destroys every register** (R-CONV-REGS): after the first call EAX no longer holds the index or CRYSTALS; reload CRYSTALS from memory before the compare. Clear the map byte **before** the call (while EAX still holds the index).
- **Order of the two beeps**: BEEP(1356, 6) first, BEEP(2712, 30) second (SOUND_LEFT ends as 30 and the speaker events are compared in order).
- **GATE_OPEN must be exactly 1** for the gate to open the way out (compare with 1; a non-zero test would accept other values, the tests use only 0 and 1).
- **The gate cell is not cleared** and nothing else about the gate changes except STATE = 2.
- **Nothing else may change**: every other global and map byte is compared. In particular do not write SOUND_LEFT yourself (BEEP does it).
- **EBX is part of BEEP's input** (frames): set it before each call, after loading EAX.
- Use the exact CALL bytes of section 4 (EBP is the only register used for the jump); keep ESP unchanged; no x87; do not touch the direction flag.

## 9. Not specified

Nothing about the results is left open: the globals FRAME to SOUND_LEFT, the map bytes and the speaker events are compared exactly. The registers and flags on return are not compared. The scratch block 0x5640-0x567F is never read by the test.
