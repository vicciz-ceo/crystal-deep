# M04 INPUT

## 1. Header

| Item | Value |
|---|---|
| Module | M04 INPUT |
| Purpose | INPUT reads the keyboard controller once per frame and keeps two tables up to date: KEYS (1 while a key is held) and KEYS_HIT (1 after a fresh press, until the game clears it). Everything that reacts to the keyboard (movement, the M key, Enter on the title screen) reads those two tables, never the ports. |
| Wave | A |
| File | `src/M04.hex` |
| Slot | 0x8400 to 0x84FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 70) |
| Scratch block | R-SCR-INPUT: 0x5100 to 0x513F (64 bytes), first dword `00 51 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 |

## 2. Entries

One entry. The code starts at the first byte of the slot (R-CONV-STUB: a one-entry module has no stub).

| Entry | Address | Address bytes | CALL bytes (R-ENT-INPUT-INPUT) | Registers in |
|---|---|---|---|---|
| INPUT | 0x8400 | `00 84 00 00` | `BD 00 84 00 00 FF D5` | none |

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| Port 0x64 (R-PORT-64) | | | byte | unsigned | bit 0 = a byte is waiting, bit 5 = it is a mouse byte | read, once per turn |
| Port 0x60 (R-PORT-60) | | | byte | unsigned | a scancode (set 1) | read, once per turn that finds bit 0 set |
| KEYS (R-TBL-KEYS) | 0x1100 | `00 11 00 00` | 128 bytes, index = scancode 0-127 | unsigned | 0 or 1 | read and written; one byte per key |
| KEYS_HIT (R-TBL-KEYS_HIT) | 0x1180 | `80 11 00 00` | 128 bytes | unsigned | 0 or 1 | set to 1 on a fresh press, never cleared by INPUT |
| everything else | | | | | | left unchanged. The test fills 16 guard bytes before KEYS and after KEYS_HIT with 0xA5 and dumps them: one stray byte write shows |

KEYS[code] is the byte at 0x1100 + code; KEYS_HIT[code] is the byte at 0x1180 + code, for code 0-127 (0x00-0x7F). The two tables touch each other (KEYS ends at 0x117F, KEYS_HIT starts at 0x1180).

Jump conditions that apply: every compare here is an equality test on a byte or a bit test (JE, JNE after `cmp` or `test`), so signedness does not matter. The turn counter uses `loop` (R-LOOP), which counts down in ECX.

## 4. Calls it makes

None. INPUT calls no module.

## 5. What it does

DESIGN.md section 9, quoted:

> **INPUT**: repeat at most 64 times: read port 0x64; if bit 0 is clear, stop. Read port 0x60 (every byte read uses one of the 64 turns, 0xE0 included). If the status had bit 5 set (a mouse byte), ignore the byte. Ignore 0xE0. If bit 7 is set: KEYS[code & 0x7F] = 0. Otherwise: if KEYS[code] = 0, KEYS_HIT[code] = 1; then KEYS[code] = 1. (Auto-repeat sends repeated make codes; they must not set KEYS_HIT again.)

Table row: M04 INPUT, slot 0x8400, max 256 bytes, entry +0, wave A. Section 8 adds: arrows arrive as E0 followed by the code; INPUT ignores E0, so arrows land on the same codes as the keypad.

### The same as numbered steps

Do the following up to 64 times (one "turn" per pass):

1. Read port 0x64 (status). If bit 0 is 0: nothing is waiting, **stop** (return).
2. Read port 0x60 (the byte). Remember that this turn is used up now, whatever happens next.
3. If the status read in step 1 had bit 5 (0x20) set: the byte is a mouse byte. Ignore it: go to step 7.
4. If the byte is 0xE0 (the prefix of arrow keys): ignore it: go to step 7.
5. code = byte AND 0x7F. If the byte has bit 7 (0x80) set, it is a break (key released): KEYS[code] = 0 and go to step 7. KEYS_HIT is not touched.
6. Otherwise it is a make (key pressed, or auto-repeat). If KEYS[code] = 0: KEYS_HIT[code] = 1. Then KEYS[code] = 1.
7. End of the turn: count it. If 64 turns have been used, stop (return). Otherwise go to step 1.

KEYS and KEYS_HIT hold the byte values 0 and 1 only (store a byte, never a dword).

### Why 64 turns, and why 0xE0 counts

The loop has a fixed limit of 64 so that a flood of bytes can never keep INPUT busy for more than a bounded time; whatever is left stays in the controller and the next call (the next frame) reads it. A turn is one read of port 0x60. The prefix byte 0xE0 is a byte like any other: reading it uses one turn. An arrow press (E0 48) therefore uses 2 turns, a plain key (11) uses 1.

Counted example from the test (image `queue`): the runner sends 72 bytes: first the make 0x01, then 35 pairs (E0, 0x10), (E0, 0x11), … (E0, 0x32), then the make 0x02. That is 1 + 70 + 1 = 72 bytes.

- First INPUT call, 64 turns: turn 1 reads 0x01 (KEYS[0x01] = 1). Turns 2 to 63 read 31 pairs: E0 is ignored, then 0x10 … 0x2E are made (KEYS[0x10] … KEYS[0x2E] = 1). Turn 64 reads the E0 of the 32nd pair. Then the loop stops. KEYS[0x2F] is still 0, and the bytes 0x2F, E0, 0x30, E0, 0x31, E0, 0x32, 0x02 (8 bytes) are still waiting in the controller.
- Second call: those 8 bytes are read (turns 1 to 8); then port 0x64 shows bit 0 clear and INPUT stops. KEYS[0x2F], [0x30], [0x31], [0x32] and [0x02] are now 1.

If the E0 bytes did not use a turn, the first call would have gone on to read 0x2F as well: the test catches exactly that (`KEYS[0x2F] expected 00 got 01`).

### Worked example (image `keys`)

All of KEYS and KEYS_HIT are 0. The runner sends 0x1E, 0x1E, 0x9E (A pressed, auto-repeat, A released) and INPUT is called once:

| Turn | Status bit 0 | Byte | What happens | KEYS[0x1E] | KEYS_HIT[0x1E] |
|---|---|---|---|---|---|
| 1 | 1 | 0x1E | make; KEYS was 0, so KEYS_HIT = 1; KEYS = 1 | 1 | 1 |
| 2 | 1 | 0x1E | make; KEYS was 1, so KEYS_HIT is left alone; KEYS = 1 | 1 | 1 |
| 3 | 1 | 0x9E | break (bit 7 set): code = 0x1E; KEYS = 0 | 0 | 1 |
| 4 | 0 | | nothing waiting: stop | 0 | 1 |

An arrow: the runner sends 0xE0, 0x48 (Up pressed): turn 1 reads 0xE0, ignored. Turn 2 reads 0x48: make, KEYS[0x48] = 1, KEYS_HIT[0x48] = 1. The release sends 0xE0, 0xC8: E0 ignored, then 0xC8 has bit 7 set, code = 0xC8 AND 0x7F = 0x48, KEYS[0x48] = 0.

Another: "make, break, make" of A in one call (0x1E, 0x9E, 0x1E) with KEYS_HIT[0x1E] cleared beforehand ends with KEYS[0x1E] = 1 and KEYS_HIT[0x1E] = 1 (a second hit after the release).

## 6. A suggested plan

**Registers.**

| Register | Holds |
|---|---|
| ECX | turns left; starts at 64 (0x40, bytes `40 00 00 00`) |
| AL | the status byte, then the data byte |
| DL | a copy of the status byte (so that bit 5 can be tested after AL has been overwritten by the data byte) |
| EBX | the key code 0-127 (the byte AND 0x7F), used as an index |

DL and AL are byte registers (R-WARN-BYTEREG: use only AL, CL, DL, BL for bytes).

**Shape of the loop.**

```
    ECX = 64
TOP:
    read port 0x64 into AL; copy AL to DL
    test AL, 1;  if zero: jump to DONE
    read port 0x60 into AL
    test DL, 0x20;  if not zero: jump to NEXT          (mouse byte)
    cmp AL, 0xE0;  if equal: jump to NEXT              (prefix)
    EBX = AL (movzx);  EBX = EBX AND 0x7F
    test AL, 0x80;  if not zero: jump to BREAK
    cmp byte KEYS[EBX], 0;  if not equal: jump to SETKEY
    KEYS_HIT[EBX] = 1  (byte store)
SETKEY:
    KEYS[EBX] = 1  (byte store);  jump to NEXT
BREAK:
    KEYS[EBX] = 0  (byte store)
NEXT:
    loop TOP          (ECX = ECX - 1; jump if not zero)
DONE:
    ret
```

Every path to the end of a turn goes to NEXT, so every read of port 0x60 is counted. The two ways out of the loop are DONE (nothing waiting) and falling out of `loop` after the 64th turn.

**Order of the code.** TOP first (the loop head, so the `loop` jump is backward and its distance is known from the ruler). Then the forward jumps (JE DONE, JNE NEXT, JE NEXT, JNE BREAK, JNE SETKEY, JMP NEXT): write each with the distance `00` first, then fix it when the target line has been written and the ruler shows its offset (distance = target offset − offset of the line after the jump, R-JREL, R-JTAB). All are well under 127 bytes.

**Byte budget (about).**

| Part | Bytes |
|---|---|
| set ECX | 5 |
| read status, copy, test, jump | 8 |
| read data, test DL, test E0, 2 jumps | 9 |
| movzx, and, test, jump | 10 |
| make branch (cmp, jump, store, store, jump) | 25 |
| break branch (store) | 7 |
| loop, ret | 3 |
| Total | about 70 of 256 |

**Instruction ids you will need.**

- ECX = 64: R-MOV-IMM32. Port reads: R-IN-IMM (ports 0x64 and 0x60 are below 0x100). Copy AL to DL: R-MOV8-RR.
- Tests: R-TEST-AL-IMM (`test al, imm8`), R-TEST-B-IMM (`test dl, imm8`), R-CMP-AL-IMM.
- Index: R-MOVZX-B (`movzx ebx, al`), R-AND-IMM8 (the mask 0x7F is below 128, so imm8 is safe).
- Table access with a register index: R-DISP-ALU-IMM8-B (`cmp byte [ebx + KEYS], 0`: /7 is cmp, the displacement is the KEYS address bytes `00 11 00 00`), R-DISP-MOV-IMM8 (`mov byte [ebx + disp32], imm8`; the displacement is `00 11 00 00` for KEYS and `80 11 00 00` for KEYS_HIT).
- Jumps: R-JE, R-JNE, R-JMP-SHORT, R-LOOP, R-RET, R-JTAB.

## 7. The test

`tools/test M04 --describe` prints (the per-command lines are left out here; run it for the full list of commands):

```
Test plan for M04 INPUT (test definition: tools/model/tests/m04.py)
  slot 0x8400, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'keys': INPUT: make, auto-repeat, break, E0 arrows, several keys per call, ordering inside one call, KEYS_HIT rules
      contains: M00, T01, M02, M04
      commands: 93 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL)
      - nothing pending: INPUT changes nothing
      - make W (0x11): KEYS[W] = 1 and KEYS_HIT[W] = 1
      - the game clears KEYS_HIT[W] when it reacts
          plus 1 set-up command (SETB)
      - auto-repeat: make W again while held: KEYS_HIT[W] stays 0
      - two more repeats in one call: still no new hit
      - break W (0x91): KEYS[W] = 0, KEYS_HIT[W] unchanged (0)
      - make W again after a break: a new hit
      - break W while KEYS_HIT[W] = 1: KEYS_HIT[W] stays 1
          plus 1 set-up command (SETB)
      - make, make, break of A in one call (A = 0x1E): KEYS_HIT[A] = 1 from the first make, KEYS[A] = 0
          plus 1 set-up command (SETB)
      - make, break, make of A in one call: KEYS[A] = 1, KEYS_HIT[A] = 1 (a second hit after the release)
          plus 1 set-up command (SETB)
      - break then make of A in one call, A already held: KEYS[A] = 1 and a new hit
          plus 1 set-up command (SETB)
      - break of A, then of S (never held): KEYS[A] = 0, S stays 0 and KEYS_HIT[S] stays 0
      - KEYS_HIT already 1 when the make arrives (the game did not react yet): it stays 1
          plus 1 set-up command (SETB)
      - make D with KEYS_HIT[D] = 1 already set
          plus 1 set-up command (SETB)
      - break D
      - make Up (E0 48): the E0 prefix is ignored, KEYS[0x48] and KEYS_HIT[0x48] are set, nothing at 0x60
          plus 1 set-up command (SETB)
      - auto-repeat of Up (E0 48 E0 48) after the game cleared KEYS_HIT[Up]: no new hit
      - break Up (E0 C8): KEYS[0x48] = 0
      - Left and Right made in one call, then Down; E0 does not change KEYS[0x60]
      - Left released, Down released, Right still held
      - Right released
      - clear every hit
          plus 1 set-up command (FILL)
      - several keys in one call: W A S D Space Enter M Esc and Up, Down, Left, Right (12 makes, 4 E0)
      - release W, S, Enter, Up and Left; the other seven stay held
      - clear the hits, then press W again (released: new hit) and A again (still held: no hit)
          plus 1 set-up command (FILL)
      - make W (was released) and A (still held)
      - release everything that is held
      - tap: make and break of one key in a call
          plus 1 set-up command (FILL)
      - tap Space (0x39 0xB9): released again, but the hit stays
      - tap Enter and tap M in one call
      - lowest scancodes: make 0x01 (Esc) and 0x02, break 0x01
      compared with the model: the serial text of every command in order
        26 DUMP(s), byte for byte (7488 bytes), differences named by global, table cell or address
        26 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'queue': INPUT reads at most 64 bytes per call: 72 pending make codes need two calls
      contains: M00, T01, M02, M04
      commands: 26 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL)
      - 72 make codes 0x01-0x48 sent in three syncs of 24 bytes (nothing reads them yet)
      - first INPUT call: exactly the first 64 bytes are processed (codes 0x01-0x40)
      - second INPUT call: the remaining 8 bytes (codes 0x41-0x48)
      - a third call with nothing pending changes nothing
      - 32 breaks (0x81-0xA0) and 32 makes of new codes (0x50-0x6F) in two syncs: 64 bytes, one call
          plus 1 set-up command (FILL)
      - E0 prefixes use up iterations of the 64-loop (every read of port 0x60 is one iteration): 72 pending bytes = make 0x01, 35 pairs (E0, 0x10 + k), make 0x02
          plus 1 set-up command (FILL)
      compared with the model: the serial text of every command in order
        6 DUMP(s), byte for byte (1728 bytes), differences named by global, table cell or address
        6 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'top': INPUT with the highest scancodes: 0x7F and its break 0xFF, 0x7E and 0xFE
      contains: M00, T01, M02, M04
      commands: 15 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL)
      - make 0x7F and 0x7E (the last two table entries): KEYS[0x7F] and KEYS[0x7E] set, no hit outside
      - break 0xFF (clears KEYS[0x7F]) and 0xFE (clears KEYS[0x7E])
      - the game clears the hits of 0x7E and 0x7F
          plus 2 set-up commands (SETB)
      - make 0x7F again (a new hit), then break 0xFF in the same call (KEYS[0x7F] = 0)
      compared with the model: the serial text of every command in order
        3 DUMP(s), byte for byte (864 bytes), differences named by global, table cell or address
        3 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

The runner sends the scancodes at a SYNC, then waits 40 ms so that every byte has reached the controller, then TESTRUN calls INPUT once and dumps KEYS, KEYS_HIT and 16 guard bytes on each side (0x10F0 to 0x120F). In the model, "the queue" is the list of bytes sent and not yet read.

### How to read a failure

A failing dump names the table cell:

```
M04 / queue: FAIL
1. DUMP DIFFERS (after 64 bytes with E0 prefixes: codes 0x01, 0x10-0x2E held, 0x2F-0x32 and 0x02 still pending (an E0 that did not use an iteration would let more through))
   1 of 288 bytes at 0x10F0 differ (command 23: DUMP 288 bytes at 0x10F0 (...))
   KEYS[0x2F] expected 00 got 01
```

It means the E0 byte did not use a turn (an E0 or mouse path jumps to TOP and not to the `loop` instruction): INPUT read more than 64 bytes in the first call.

Other readings:

- `KEYS_HIT[0x11] expected 00 got 01` after "auto-repeat: make W again while held": KEYS_HIT is set without first checking that KEYS was 0 (or KEYS was set before the check).
- `KEYS_HIT[0x11] expected 01 got 00` after a break: a break must not clear KEYS_HIT (and a make after a break must set it).
- `address 0x10FF expected A5 got 00` or `address 0x1200 expected A5 got 00`: a guard byte (the 16 bytes before KEYS and after KEYS_HIT) was overwritten: a dword store instead of a byte store, or a wrong index (for example code not masked with 0x7F on a break, so a break writes at 0x1100 + 0x80 + code, which lands in KEYS_HIT).
- Image `top`: `KEYS[0x7F]` or `KEYS[0x7E]` wrong after the break 0xFF or 0xFE: the break code was not masked with 0x7F (the AND is missing).
- A HANG: the status test jumps the wrong way, or ECX is never decremented, so the loop reads port 0x60 forever (when nothing is waiting, the status bit is clear and the loop should have ended).

## 8. Pitfalls

- **Every byte read is a turn, E0 included, and so is a mouse byte.** All "ignore" paths must still run the `loop` instruction.
- **Test KEYS before storing.** KEYS_HIT[code] = 1 only when KEYS[code] was 0 *before* the new store of 1.
- **A break never clears KEYS_HIT.** It only clears KEYS.
- **Byte stores, not dword stores.** The two tables are bytes and are adjacent; a dword store spills into the next three entries and the guard bytes.
- **Mask the code on a break.** A break code is the make code + 0x80. Without the AND 0x7F you index 128 bytes too far (into KEYS_HIT, or beyond). AND the code first for both paths (it is harmless for a make).
- **Immediates.** `and ebx, 0x7F` fits the sign-extended imm8 form (R-WARN-IMM8), 0x80 or 0xE0 do not: the imm8 form of 0x80 would be sign-extended to 0xFFFFFF80. For tests of single bits on AL, use the AL forms R-TEST-AL-IMM and R-CMP-AL-IMM (byte immediates).
- **Widen with MOVZX.** Use R-MOVZX-B (zero extension). With the AND 0x7F in place a sign-extending form would give the same result here, so the missing mask is the real cause of any break-code failure.
- **The status byte is overwritten.** Reading port 0x60 into AL destroys the status; copy it to DL first.
- **No AH.** The status copy lives in DL, not DH or AH.
- **ECX at the loop start.** `loop` with ECX = 0 runs 2^32 times (R-LOOP): set it to 64 before TOP, never inside the loop.
- **The mouse bit.** Bit 5 of the status is tested on the status, not on the data byte. This case cannot be produced in the emulator (the mouse is disabled, DESIGN.md section 10), so the test does not check it: write it anyway, it is part of the specification.
- **Jumps.** Every forward jump must be re-checked against the ruler after bytes are added or removed anywhere before its target.

## 9. Not specified

- The scratch block 0x5100-0x513F (unused in the plan).
- The registers and the flags on return.
- What happens for a mouse byte: nothing observable (untested), but it must be ignored as the steps say.
- Everything in KEYS and KEYS_HIT is specified, including the entries that are not touched; nothing is left open there.
