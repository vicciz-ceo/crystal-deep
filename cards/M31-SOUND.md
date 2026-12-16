# M31 SOUND

## 1. Header

| Item | Value |
|---|---|
| Module | M31 SOUND |
| Purpose | SOUND makes the beeps of the game on the PC speaker. BEEP programs the PIT with a divisor and switches the speaker on; TICK, called once per frame, counts the beep down and switches the speaker off when the count reaches 0. |
| Wave | A |
| File | `src/M31.hex` |
| Slot | 0xA200 to 0xA2FF (256 bytes) |
| Size limit | 256 bytes at most (the stub table takes 16 of them; the plan below needs about 70 in all) |
| Scratch block | R-SCR-SOUND: 0x57C0 to 0x57FF (64 bytes), first dword `C0 57 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 (BOOT, TESTRUN, SYS must have passed) |

This is a multi-entry module (two entries), so it starts with a table of two stubs.

## 2. Entries

| Entry | Address | Address bytes | CALL bytes (R-ENT row) | Registers in |
|---|---|---|---|---|
| BEEP (R-ENT-SOUND-BEEP) | 0xA200 | `00 A2 00 00` | `BD 00 A2 00 00 FF D5` | EAX = the PIT divisor, EBX = the number of frames |
| TICK (R-ENT-SOUND-TICK) | 0xA208 | `08 A2 00 00` | `BD 08 A2 00 00 FF D5` | none |

### The stub table (R-STUB-SOUND, R-CONV-STUB)

Every entry, including +0, is a stub of exactly 8 bytes: `BD <body address, 4 bytes> FF E5 CC` (mov ebp, body; jmp ebp; int3 as padding). The two stubs fill 0xA200 to 0xA20F (16 bytes). The bodies follow the table back to back, in this order: BEEP, TICK. The first body starts at 0xA210 (`10 A2 00 00`).

Exact bytes of stub 0 (BEEP), at 0xA200:

```
BD 10 A2 00 00 FF E5 CC
```

Stub 1 (TICK), at 0xA208, has the same shape, but the TICK body starts right after the BEEP body, so its address depends on the size of your BEEP. The procedure:

1. Write stub 0 as above. Write stub 1 as `BD 10 A2 00 00 FF E5 CC` too, for now (it only holds the place so that the table is 16 bytes).
2. Write the BEEP body after the table, then the TICK body right after it, with no gap.
3. Run `tools/build ruler src/M31.hex`. Find the line where the TICK body starts. Its address is `0xA2xx`. The stub is `BD xx A2 00 00 FF E5 CC` (low byte first, then `A2`).
4. Put that address into stub 1.
5. Whenever the size of the BEEP body changes, the TICK body moves. Run the ruler again and check stub 1 against it again.

Example of the arithmetic only (not your number): if the BEEP body were 24 bytes long, TICK would start at 0xA210 + 24 = 0xA228 and its stub would be `BD 28 A2 00 00 FF E5 CC`.

Type each stub as a single line of 8 bytes (an exception to "one instruction per line"), so that the ruler shows one line per stub.

The ruler must show the two stub lines at offsets +0 and +8, and the BEEP body line at +16.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| EAX on entering BEEP | register | | dword | unsigned | the PIT divisor; the game uses 1356, 2712 and 1140; the test uses 0x0100 to 0xFFFF; only the low 16 bits are sent | read |
| EBX on entering BEEP | register | | dword | unsigned | frames; the game uses 1 to 30; the test goes up to 0x12345 | read; stored as the whole dword into SOUND_LEFT |
| SOUND_LEFT (R-GLB-SOUND_LEFT) | 0x101C | `1C 10 00 00` | dword | unsigned (a count, see below) | 0 = silent or just ended | BEEP writes it (replacing the old value, never adding to it); TICK reads it, counts it down and writes it |
| Port 0x43 (R-PORT-43) | | | byte | | | BEEP writes 0xB6 (channel 2, low byte then high byte, square wave) |
| Port 0x42 (R-PORT-42) | | | byte | | | BEEP writes the divisor's low byte, then its high byte |
| Port 0x61 (R-PORT-61) | | | byte | | | BEEP: reads it, ORs 3, writes it back. TICK: only when the count reaches 0: reads it, ANDs 0xFC, writes it back |
| All other globals | 0x1000-0x109C | | | | | left unchanged: the test fills FRAME to RECT_H with 0x5A and dumps them after every step |

The game uses 1 to 30; the test also uses 0x12345. Any value from 0 to 0x7FFFFFFF must work (store the whole dword, test only for zero). 2^31 and above is out of spec and not tested; whether you compare as signed or unsigned does not matter. The only compare TICK needs is "is it zero?": use the equal and not-equal jumps (JE, JNE) and no other.

Jump conditions that apply: `cmp dword [SOUND_LEFT], 0` then JE (zero: nothing to do); `dec dword [SOUND_LEFT]` then JNE (not zero yet: leave the speaker on). No signed or unsigned compare is needed.

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, quoted:

> **SOUND**: BEEP(EAX = divisor, EBX = frames): port 0x43 = 0xB6; divisor low byte, then high byte, to port 0x42; port 0x61 = (port 0x61) | 3; SOUND_LEFT = EBX. TICK: if SOUND_LEFT > 0: SOUND_LEFT −= 1, and if it is now 0: port 0x61 = (port 0x61) & 0xFC. SOUND_LEFT is a dword count from 0 to 0x7FFFFFFF (the game uses 1–30, the test up to 0x12345): store and count down the whole dword; a signed or an unsigned test against 0 both work.

### The same as numbered steps

**BEEP** (EAX = divisor, EBX = frames):

1. Send 0xB6 to port 0x43.
2. Send the low byte of the divisor (bits 0-7 of EAX) to port 0x42.
3. Send the high byte of the divisor (bits 8-15 of EAX) to port 0x42.
4. Read port 0x61; set bits 0 and 1 (OR 3); write the result back to port 0x61. This is the **only** write to port 0x61 in BEEP, and it comes after the three PIT writes.
5. Store the whole of EBX into SOUND_LEFT (a dword store, 32 bits).
6. Return.

**TICK**:

1. If SOUND_LEFT is 0: return. Nothing at all is written, not even a port.
2. Subtract 1 from SOUND_LEFT.
3. If SOUND_LEFT is still not 0: return. Nothing is written to port 0x61.
4. Otherwise (it just reached 0): read port 0x61; clear bits 0 and 1 (AND 0xFC); write the result back to port 0x61.
5. Return.

### Why the number of port 0x61 writes matters

In the emulator, **every write to port 0x61 produces a speaker event** ("on" or "off"), even if the bits do not change. The test compares the events that happen between two SYNC commands. So:

- BEEP writes port 0x61 exactly once: one "on" event, carrying the divisor the PIT last received (the events of ports 0x43 and 0x42 are updates; only the last one holds the whole divisor, which is why the PIT writes come first).
- A TICK that only counts down (3 to 2, 2 to 1) writes nothing: expected "no events".
- A TICK that finds SOUND_LEFT = 0 writes nothing.
- The TICK that brings the count to 0 writes port 0x61 once: one "off" event.

The platform lets a program read port 0x61 and write it back with the bits changed. Do exactly that (read, change two bits, write); do not write a constant.

### Worked examples (from the model)

**A. BEEP(1356, 3), then three TICKs.** The divisor 1356 is 0x054C: low byte `4C`, high byte `05`. EAX = `4C 05 00 00`, EBX = `03 00 00 00` on entry.

| Step | Port writes | Events seen | SOUND_LEFT after |
|---|---|---|---|
| BEEP | 0x43 = B6; 0x42 = 4C; 0x42 = 05; 0x61 = (old) | 3 PIT updates, then one "on" with reload 1356 (about 880 Hz) | 3 (`03 00 00 00`) |
| TICK 1 | none | none | 2 |
| TICK 2 | none | none | 1 |
| TICK 3 | 0x61 = (old) with bits 0-1 cleared | one "off" | 0 |
| TICK 4 (spare) | none | none | stays 0 (never 0xFFFFFFFF) |

**B. BEEP(2712, 1), one TICK.** 2712 = 0x0A98 (low byte `98`, high byte `0A`). SOUND_LEFT = 1 after BEEP. The first TICK counts it to 0 and writes "off" at once.

**C. A new BEEP replaces a beep that is playing.** BEEP(1356, 6) then BEEP(2712, 30) in the same interval: SOUND_LEFT = 30 (replaced, not 36). Two "on" events: reload 1356, then reload 2712.

**D. The divisor bytes (the test sends these five in one interval):**

| Divisor | Low byte (first to 0x42) | High byte (second to 0x42) |
|---|---|---|
| 0x0100 = 256 | `00` | `01` |
| 0x00FF = 255 | `FF` | `00` |
| 0x1234 = 4660 | `34` | `12` |
| 0x8001 = 32769 | `01` | `80` |
| 0xFFFF = 65535 | `FF` | `FF` |

**E. BEEP(1000, 0x12345).** EBX = `45 23 01 00`. SOUND_LEFT must hold the whole dword 0x00012345 (a word or byte store would lose bits 16-31). After one TICK it is 0x00012344, and the speaker stays on (no "off").

**F. TICK that reaches 0 although no beep was started.** The test sets SOUND_LEFT = 1 and calls TICK: the count goes to 0 and port 0x61 is written (an "off" event is expected). Your TICK does this by its normal path; no special case is needed.

## 6. A suggested plan

**Registers.**

| Entry | Register | Holds |
|---|---|---|
| BEEP | EAX | the divisor on entry; then AL = the byte to send |
| BEEP | ECX | a copy of the divisor, shifted right by 8 for the high byte |
| BEEP | EBX | the frames; stored at the end |
| TICK | EAX (AL) | the value of port 0x61 |

Neither entry needs the scratch block, a stack, or EDX (the ports 0x43, 0x42 and 0x61 are below 0x100, so the imm8 forms of in and out do).

**BEEP, in order.**

```
    ECX = EAX                         (a copy: AL is about to be overwritten)
    AL = 0xB6 ;  out 0x43, AL
    AL = CL   ;  out 0x42, AL         low byte
    ECX = ECX >> 8
    AL = CL   ;  out 0x42, AL         high byte
    in AL, 0x61 ;  AL = AL | 3 ;  out 0x61, AL
    [SOUND_LEFT] = EBX
    ret
```

Instruction ids: R-MOV-RR (`mov ecx, eax`), R-MOV-IMM8 (`mov al, 0xB6`), R-OUT-IMM, R-MOV8-RR (`mov al, cl`: AL is the destination, CL the source; remember the direction rule R-RR-TABLE), R-SHR-IMM, R-IN-IMM, R-OR-AL-IMM, R-ABS-STORE (`mov [SOUND_LEFT], ebx`: the dword store with EBX as the register), R-RET. Port numbers: 0x43 = `43`, 0x42 = `42`, 0x61 = `61` (R-PORT-43, R-PORT-42, R-PORT-61).

**TICK, in order.**

```
    cmp dword [SOUND_LEFT], 0 ;  JE DONE
    dec dword [SOUND_LEFT]    ;  JNE DONE
    in AL, 0x61 ;  AL = AL & 0xFC ;  out 0x61, AL
DONE:
    ret
```

Instruction ids: R-ABS-ALU-IMM8 (the compare with /7), R-JE, R-ABS-DEC, R-JNE, R-IN-IMM, R-AND-AL-IMM, R-OUT-IMM, R-RET. The address bytes of SOUND_LEFT are `1C 10 00 00` (R-GLB-SOUND_LEFT lists the first bytes of both forms).

Jumps: both are short forward jumps (R-JREL): the distance is the number of bytes from the end of the jump instruction to DONE. Use the ruler. With the plan above the JE jumps over 14 bytes and the JNE over 6 bytes; if your ruler shows other numbers, check your instructions.

**Byte budget.**

| Part | Bytes |
|---|---|
| stub table | 16 |
| BEEP | about 30 |
| TICK | about 24 |
| Total | about 70 of 256 |

**Order of work.** (1) Write TICK first (it is shorter) or BEEP first, your choice; (2) put both bodies after the stub table; (3) run the ruler; (4) copy the TICK address into stub 1; (5) run the test.

## 7. The test

`tools/test M31 --describe` prints (the per-command lines are left out here; run it for the full list of commands):

```
Test plan for M31 SOUND (test definition: tools/model/tests/m31.py)
  slot 0xA200, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'beeps': SOUND: BEEP starts the speaker with the right divisor and frame count, TICK counts down and stops it exactly when SOUND_LEFT reaches 0
      contains: M00, T01, M02, M31
      commands: 111 of at most 320 (END included)
      - globals filled with 0x5A, SOUND_LEFT set to junk
          plus 2 set-up commands (FILL, SET)
      - a mining beep: BEEP(1356, 3), three TICKs
      - TICK with SOUND_LEFT = 0 does nothing
      - a beep of one frame: BEEP(2712, 1), one TICK
      - a new BEEP while one plays replaces it: BEEP(1356, 6) then BEEP(2712, 30) in one interval
      - 29 TICKs: the gate beep is still playing
          ... 24 more commands that print or check
      - the exit beep BEEP(1140, 20): 19 TICKs and the last one
          ... 14 more commands that print or check
      - divisor bytes: low byte 0, high byte 0, both bytes distinct, high bit set, all ones
      - a frame count that needs more than 16 bits: BEEP(1000, 0x12345)
      - switch it off: the test sets SOUND_LEFT = 1, so the next TICK reaches 0 and writes port 0x61
          plus 1 set-up command (SET)
      compared with the model: the serial text of every command in order
        18 DUMP(s), byte for byte (2736 bytes), differences named by global, table cell or address
        71 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: the sound events between the syncs (17 expected)
```

The test is one image, 'beeps'. After every step it dumps 152 bytes of globals (FRAME to RECT_H, with SOUND_LEFT among them), after setting all of them to 0x5A (and SOUND_LEFT to the junk value 0x7777 before the first BEEP, so a BEEP that adds instead of storing fails). Between the SYNC commands the framework compares the **speaker events**: "on" with the reload that the PIT held, or "off". Events before the program's first SYNC (the BIOS beep at boot) are ignored.

### How to read a failure

A TICK that writes port 0x61 although the beep goes on (for example it always does `in`, `and`, `out`):

```
M31 / beeps: FAIL
1. SPEAKER EVENTS differ between sync 3 and sync 4
   expected: no events
   got:      off
```

The interval between sync 3 and sync 4 holds TICK 2 (2 to 1). It expected nothing and got an "off": your TICK wrote port 0x61 before the count reached 0. Do the `dec` and test the result before touching the port.

A wrong divisor:

```
1. SPEAKER EVENTS differ between sync 1 and sync 2
   expected: on (reload 1356, about 880 Hz)
   got:      on (reload 1360, about 877 Hz)
```

The bytes sent to port 0x42 are wrong. Check the low byte (AL = CL for the first, the second after the shift) and the shift count. The reload differs by a few units: probably the shift or the register copied.

BEEP does nothing audible:

```
1. SPEAKER EVENTS differ between sync 1 and sync 2
   expected: on (reload 1356, about 880 Hz)
   got:      no events
   no sound was started: BEEP must write the PIT (port 0x43, 0x42 twice) and set bits 0-1 of port 0x61
```

The call returned without writing port 0x61 (or without the PIT writes). Check that the stub points at the BEEP body, that `out` follows `or`, and that the port byte is `61`.

SOUND_LEFT wrong:

```
1. DUMP DIFFERS (FRAME .. RECT_H (SOUND_LEFT among them) after TICK 1: SOUND_LEFT = 2)
   1 of 152 bytes at 0x1004 differ (command 8: DUMP 152 bytes at 0x1004 (...))
   SOUND_LEFT expected 00000002 got 00000003
   ok: FRAME, STATE, CRYSTALS, CRYSTALS_TOTAL, GATE_OPEN, SHOW_MAP, POS_X, POS_Y, ANGLE, DIR_X, DIR_Y, PLANE_X, PLANE_Y, PACE_LAST ...
```

TICK did not count down (a wrong `dec` form, or the jump went past it). A value `00000000` after BEEP means the store was missed or used another address. A value such as `00002345` after BEEP(1000, 0x12345) means a store of less than a dword.

Other readings:

- `expected: off  got: no events` after the last TICK: the count never reaches the `and` (JNE jumps the wrong way, or the compare uses the wrong form) or the `out` was left out.
- Two "on" events where one is expected: BEEP wrote port 0x61 twice.
- An "off" before the TICK that should end the beep: see the first example.
- `CRASH` with a position in the stub table (for example `X 0000A204 ...`): a stub points into the CC padding or the stub is not 8 bytes. Check stub 1 against the ruler.
- A `C!` line: ESP, the direction flag or the x87 stack was changed. SOUND has no reason to touch any of them.

## 8. Pitfalls

- **One write to port 0x61 in BEEP, none in a counting TICK.** Every write is an event. Do not "reset" the port first, and do not write it in TICK before the count is 0.
- **PIT writes before the port 0x61 write.** The "on" event carries the divisor that the PIT holds at that moment.
- **Low byte first, then high byte.** Both to port 0x42.
- **AL is both the byte to send and the register that `in` fills.** Copy the divisor to ECX before the first `mov al`, and do not use AH, CH or DH (byte registers are only AL, CL, DL, BL; R-WARN-BYTEREG).
- **Dword store.** `mov [SOUND_LEFT], ebx` stores all four bytes. A `mov byte`/`al` form would lose the high bytes of 0x12345.
- **Read-modify-write on port 0x61.** Read, OR 3 (or AND 0xFC), write. The imm8 forms of in and out are enough (R-IN-IMM, R-OUT-IMM; ports below 0x100). Do not use the dword forms (R-WARN-DWORDIO).
- **TICK at 0.** The count must not wrap to 0xFFFFFFFF and no port may be written. Test for 0 before the `dec`.
- **The jump after `dec` uses the flags of the `dec`.** Nothing that changes flags may come between the `dec` and its JNE. (`in` and `out` do not change flags, but `and` does.)
- **Stub 1.** The most common error is a stale TICK address after changing the size of BEEP. Re-run the ruler.
- **Immediates.** 0xFC as `and al, imm8` is the AL form (R-AND-AL-IMM, 2 bytes); it is not sign-extended. For the dword compare, the imm8 compare form (R-ABS-ALU-IMM8) is fine for 0.

## 9. Not specified

- BEEP with EBX = 0: never used and not tested (the speaker would stay on).
- BEEP with a divisor above 0xFFFF: only the low 16 bits are sent; not tested.
- SOUND_LEFT of 2^31 or more (signed against unsigned): out of spec, not tested.
- The value of port 0x61's other bits after BEEP and after the final TICK: not compared (the events only say on or off). Keep the bits you read, as the plan does.
- Every register and the flags on return.
- The scratch block 0x57C0-0x57FF.
- Everything else in the globals is specified: unchanged.
