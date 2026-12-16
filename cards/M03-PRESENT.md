# M03 PRESENT

## 1. Header

| Item | Value |
|---|---|
| Module | M03 PRESENT |
| Purpose | PRESENT puts the finished frame on the screen (COPY) and keeps the game at 60 frames per second (PACE_INIT and WAIT_TICK, which count PIT ticks). It is the only module that writes the VGA screen at 0xA0000 in the game. |
| Wave | A |
| File | `src/M03.hex` |
| Slot | 0x8300 to 0x83FF (256 bytes) |
| Size limit | 256 bytes at most (the stub table takes 24 of them; the plan below needs about 130 in all) |
| Scratch block | R-SCR-PRESENT: 0x50C0 to 0x50FF (64 bytes), first dword `C0 50 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 (BOOT, TESTRUN, SYS must have passed) |

This is a multi-entry module (three entries), so it starts with a table of three stubs.

## 2. Entries

| Entry | Address | Address bytes | CALL bytes (R-ENT row) | Registers in |
|---|---|---|---|---|
| COPY (R-ENT-PRESENT-COPY) | 0x8300 | `00 83 00 00` | `BD 00 83 00 00 FF D5` | none |
| PACE_INIT (R-ENT-PRESENT-PACE_INIT) | 0x8308 | `08 83 00 00` | `BD 08 83 00 00 FF D5` | none |
| WAIT_TICK (R-ENT-PRESENT-WAIT_TICK) | 0x8310 | `10 83 00 00` | `BD 10 83 00 00 FF D5` | none |

### The stub table (R-STUB-PRESENT, R-CONV-STUB)

Every entry, including +0, is a stub of exactly 8 bytes: `BD <body address, 4 bytes> FF E5 CC` (mov ebp, body; jmp ebp; int3 as padding). The three stubs fill 0x8300 to 0x8317 (24 bytes). The bodies follow the table back to back, in this order: COPY, PACE_INIT, WAIT_TICK. The first body starts at 0x8318 (`18 83 00 00`).

Exact bytes of stub 0 (COPY), at 0x8300:

```
BD 18 83 00 00 FF E5 CC
```

Stubs 1 and 2 have the same shape, but their body addresses are not known until the bodies are written. The procedure:

1. Write stub 0 as above. Write stubs 1 and 2 as `BD 18 83 00 00 FF E5 CC` too, for now (any address will do, it only holds the place so that the table is 24 bytes).
2. Write the three bodies after the table: COPY, then PACE_INIT, then WAIT_TICK, with no gap.
3. Run `tools/build ruler src/M03.hex`. Find the line where the PACE_INIT body starts. Its address is `0x83xx`. Its stub is `BD xx 83 00 00 FF E5 CC` (low byte first, then `83`). Do the same for WAIT_TICK.
4. Put those two body addresses into stubs 1 and 2.
5. Whenever the size of any body changes (COPY or PACE_INIT grows or shrinks), the bodies after it move. Run the ruler again and check every stub against it again.

Example of the arithmetic only (not your numbers): if the COPY body were 20 bytes long, PACE_INIT would start at 0x8318 + 20 = 0x832C and its stub would be `BD 2C 83 00 00 FF E5 CC`.

Type each stub as a single line of 8 bytes (an exception to "one instruction per line"), so that the ruler shows one line per stub.

The ruler must show the three stub lines at offsets +0, +8 and +16 and the first body line at +24.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| BACKBUF (R-TBL-BACKBUF) | 0x20000 | `00 00 02 00` | 64,000 bytes | bytes | any | COPY reads it; left unchanged |
| VGA screen (R-TBL-VGA) | 0xA0000 | `00 00 0A 00` | 64,000 bytes | bytes | any | COPY writes exactly 64,000 bytes here, not one more (the 64 bytes after 0xAFA00 must stay as they were) |
| PACE_LAST (R-GLB-PACE_LAST) | 0x103C | `3C 10 00 00` | dword | unsigned | low word = a PIT count, 0-65535 | PACE_INIT writes it, WAIT_TICK reads it and writes it. Its value is real time: the test does not compare it |
| All other globals | 0x1000-0x109C | | | | | left unchanged: the test dumps FRAME to RECT_H around PACE_LAST and expects them untouched |
| Port 0x43 (R-PORT-43) | | | byte | | | PIT command: PACE_INIT writes 0x34; the count read writes 0x00 (latch) |
| Port 0x40 (R-PORT-40) | | | byte | | | PIT channel 0: PACE_INIT writes `FF`, `FF`; the count read reads it twice (low byte, then high byte) |

Jump conditions that apply:

- WAIT_TICK compares the elapsed ticks `(PACE_LAST - count) & 0xFFFF` with 19,886. This is a number from 0 to 65,535, so the compare is **unsigned**: use JAE (R-JAE) to leave the loop. A signed jump (JGE) would work for values below 32,768 only, and the wrap-around would break it.
- The guard counter (0x200000 turns) is a plain countdown: DEC then JNE (R-DEC, R-JNE).

## 4. Calls it makes

None. PRESENT calls no other module, so no register has to survive a call. Registers EAX, EBX, ECX, EDX, ESI, EDI and the flags may be changed freely; ESP must come back unchanged, and the direction flag and the x87 stack stay as they were (flag clear, stack empty).

## 5. What it does

DESIGN.md section 9, quoted:

> **PRESENT**:
> - COPY: copy 16,000 dwords from 0x20000 to 0xA0000.
> - PACE_INIT: program PIT channel 0 as a free-running counter: port 0x43 = 0x34, then `FF`, `FF` to port 0x40. Then read the count (below) and store it in PACE_LAST.
> - WAIT_TICK: repeat at most 0x200000 times: read the count; if (PACE_LAST − count) & 0xFFFF ≥ 19,886 (1/60 s), stop. Then PACE_LAST = the last count read. (The limit only guards against a broken timer.)
> - Reading the count: port 0x43 = 0x00 (latch channel 0), then read port 0x40 twice: low byte, then high byte.
> - Never read port 0x3DA to wait for vertical retrace: in v86 0.4.0's graphics modes bit 3 is never set.

Table row (section 9): M03 PRESENT, slot 0x8300, max 256 bytes, entries +0 COPY, +8 PACE_INIT, +16 WAIT_TICK, wave A.

### The same as numbered steps

**Reading the count** (used by PACE_INIT and WAIT_TICK). The result is a 16-bit number in EAX (upper bits 0):

1. Write the byte 0x00 to port 0x43. (This latches the current count of channel 0.)
2. Read one byte from port 0x40: it is the low byte.
3. Read another byte from port 0x40: it is the high byte.
4. EAX = high byte × 256 + low byte. (AH is not allowed on the card, so keep the low byte in another register, make the high byte a full register with MOVZX, shift it left by 8 and OR the low byte in.)

**COPY**

1. ESI = 0x20000 (BACKBUF), EDI = 0xA0000 (VGA), ECX = 16,000 (0x3E80, bytes `80 3E 00 00`).
2. Copy ECX dwords from [ESI] to [EDI] (`rep movsd`, R-REP-MOVSD). 16,000 dwords × 4 = 64,000 bytes. The direction flag is already clear (it is clear on entry to every module).
3. Return.

**PACE_INIT**

1. Write 0x34 to port 0x43. (Channel 0, low byte then high byte, mode 2 = free running rate generator, binary.)
2. Write 0xFF to port 0x40, and 0xFF to port 0x40 again. The counter now counts down from 65,535 and starts over.
3. Read the count (above) and store it in PACE_LAST.
4. Return.

**WAIT_TICK**

1. Set a guard counter to 0x200000 (bytes `00 00 20 00`).
2. Read the count into EAX.
3. EBX = PACE_LAST − EAX; keep only the low 16 bits (EBX AND 0xFFFF). This is the number of ticks that have passed since the last call (the counter counts down, so the old value is larger; the AND handles the wrap).
4. If EBX ≥ 19,886 (0x4DAE, bytes `AE 4D 00 00`), unsigned: go to step 6.
5. Decrement the guard counter; if it is not zero, go to step 2.
6. PACE_LAST = EAX (the last count read). Return.

19,886 ticks of the 1,193,182 Hz PIT clock = 1/60 s.

### Worked example (WAIT_TICK)

PACE_LAST = 0x6000 (24,576) after the last call. Time passes. The loop reads the count several times:

| Read | count (EAX) | PACE_LAST − count | & 0xFFFF | ≥ 19,886? |
|---|---|---|---|---|
| 1 | 0x5F00 = 24,320 | 256 | 256 | no, read again |
| 2 | 0x3000 = 12,288 | 12,288 | 12,288 | no |
| 3 | 0x1A00 = 6,656 | 17,920 | 17,920 | no |
| 4 | 0x1000 = 4,096 | 20,480 | 20,480 | yes: stop; PACE_LAST = 0x1000 |

A wrapped example: PACE_LAST = 0x1000 (4,096), and the counter has run down to 0 and started again, so the next read is 0xC000 (49,152): 4,096 − 49,152 = −45,056, which as a 32-bit number is 0xFFFF5000; AND 0xFFFF = 0x5000 = 20,480 ticks. That is right: 4,096 ticks down to 0, then 16,384 more from 65,536 down to 49,152 = 20,480 ticks. 20,480 ≥ 19,886, so WAIT_TICK stops, and PACE_LAST = 0xC000.

## 6. A suggested plan

**Registers.** COPY: ESI source, EDI destination, ECX count. PACE_INIT: EAX and ECX are used by the count read. WAIT_TICK: EAX = the count just read, ECX = the low byte while reading, EBX = elapsed ticks, EDX = guard counter. Nothing needs the scratch block.

**Order of the file.** Stub table (24 bytes), COPY body, PACE_INIT body, WAIT_TICK body. The only jumps are inside WAIT_TICK: the exit JAE jumps forward (write it with `00` and fix it when the target line is written), the guard loop jumps backward (read the distance off the ruler, R-JTAB). Both stay far below 127 bytes. Type "read the count" in full in both PACE_INIT and WAIT_TICK (it is 19 bytes; sharing it through an internal call saves nothing).

**Byte budget (about).**

| Part | Bytes |
|---|---|
| Stub table | 24 (exactly) |
| COPY | about 18 |
| PACE_INIT | about 35 |
| WAIT_TICK | about 55 |
| Total | about 132 of 256 |

**Instruction ids you will need** (look up and type the bytes yourself):

- Load a constant into a register: R-MOV-IMM32 (the ready-made `mov esi,addr` / `mov edi,addr` bytes for BACKBUF and VGA are in R-TBL-BACKBUF and R-TBL-VGA); a byte constant into AL: R-MOV-IMM8.
- Copy: R-REP-MOVSD, R-RET.
- Ports with a number below 256: R-OUT-IMM (`out imm8, al`) and R-IN-IMM (`in al, imm8`). Port numbers of the card: R-PORT-43, R-PORT-40.
- Build the 16-bit count: R-MOVZX-B, R-SHL-IMM, R-OR-RR.
- Globals: R-ABS-LOAD (a register from PACE_LAST), R-ABS-STORE-EAX (EAX into PACE_LAST; the address bytes are in R-GLB-PACE_LAST).
- Compare and loop: R-SUB-RR, R-AND-IMM32 (the mask 0xFFFF = `FF FF 00 00` does not fit an imm8: R-WARN-IMM8), R-CMP-IMM32, R-JAE, R-DEC, R-JNE, R-JTAB.

## 7. The test

`tools/test M03 --describe` prints:

```
Test plan for M03 PRESENT (test definition: tools/model/tests/m03.py)
  slot 0x8300, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'copy': PRESENT.COPY copies all 64,000 bytes of BACKBUF to the screen (screenshots with exact palette indices), twice, the second time after BACKBUF changed in its first dword, its last dword and a band
      contains: M00, T01, M02, M03
      fixtures: 2304 bytes at 0xA700
      commands: 49 of at most 320 (END included)
      - make a 64,000 byte pattern in BACKBUF from fixture bytes (28 copies of up to 2,304 bytes)
          35. IDPAL (every palette index gets its own colour)
          plus 34 set-up commands (COPY, FILL, SET)
      - COPY the pattern to the screen; the screen shows BACKBUF exactly
          36. CALL M03 PRESENT.COPY (b=0x0, c=0x0) - BACKBUF to the screen
          37. SYNC 1 (screenshot copy1) - all 64,000 pixels are BACKBUF's pixels
          38. DUMP 32 bytes at 0x20000 (BACKBUF unchanged by COPY (first 32 bytes))
          39. DUMP 32 bytes at 0x2F9E0 (BACKBUF unchanged by COPY (last 32 bytes))
          40. DUMP 64 bytes at 0x1FFC0 (the guard before BACKBUF is untouched)
          41. DUMP 64 bytes at 0x2FA00 (the guard after BACKBUF is untouched)
          42. DUMP 64 bytes at 0xAFA00 (video memory after the 64,000 screen bytes is untouched: COPY moves exactly 16,000 dwords, not one more (a 16,001st dword would copy the guard after BACKBUF here))
      - change the first dword, the last dword and a band of 5 rows, COPY again
          47. CALL M03 PRESENT.COPY (b=0x0, c=0x0) - second COPY
          48. SYNC 2 (screenshot copy2) - the screen follows every change, including the first and last dword
          49. END
          plus 4 set-up commands (FILL, SET)
      compared with the model: the serial text of every command in order
        5 DUMP(s), byte for byte (256 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'pace': PACE_INIT then 60 calls of WAIT_TICK take 1,000 ms, 30 calls 500 ms; the neighbouring globals do not change
      contains: M00, T01, M02, M03
      commands: 102 of at most 320 (END included)
      - set the globals around PACE_LAST to a pattern
          plus 3 set-up commands (FILL, SET)
      - 60 frames of WAIT_TICK (1,000 ms)
          4. SYNC 1 - start of the 60-frame timing
          5. CALL M03 PRESENT.PACE_INIT (b=0x0, c=0x0)
          6. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          7. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          8. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          9. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          10. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          11. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          12. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          13. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          14. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          15. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          ... 51 more commands that print or check
      - 30 more frames after a fresh PACE_INIT (500 ms): each call waits one 1/60 s
          67. CALL M03 PRESENT.PACE_INIT (b=0x0, c=0x0)
          68. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          69. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          70. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          71. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          72. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          73. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          74. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          75. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          76. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          77. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          78. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          ... 20 more commands that print or check
      - after both timings (dumps come last so that they do not add to the timed intervals)
          99. DUMP 56 bytes at 0x1004 (globals before PACE_LAST are unchanged)
          100. DUMP 92 bytes at 0x1040 (globals after PACE_LAST are unchanged)
          101. DUMP 4 bytes at 0x103C (PACE_LAST (real time: not compared))
          102. END
      compared with the model: the serial text of every command in order
        3 DUMP(s), byte for byte (152 bytes), differences named by global, table cell or address
        92 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
        the time from sync 1 to sync 2: 1000 ms, plus or minus 50
        the time from sync 2 to sync 3: 500 ms, plus or minus 50

  image 'late': WAIT_TICK returns at once when more than 1/60 s has already passed (a 30 ms pause at a SYNC between two ticks adds no extra delay), checked against a reference run of the same syncs
      contains: M00, T01, M02, M03
      commands: 64 of at most 320 (END included)
      - reference: 20 cycles of SYNC with a 30 ms pause and no WAIT_TICK
          1. SYNC 1 (wait 30 ms) - reference cycle 0
          2. SYNC 2 (wait 30 ms) - reference cycle 1
          3. SYNC 3 (wait 30 ms) - reference cycle 2
          4. SYNC 4 (wait 30 ms) - reference cycle 3
          5. SYNC 5 (wait 30 ms) - reference cycle 4
          6. SYNC 6 (wait 30 ms) - reference cycle 5
          7. SYNC 7 (wait 30 ms) - reference cycle 6
          8. SYNC 8 (wait 30 ms) - reference cycle 7
          9. SYNC 9 (wait 30 ms) - reference cycle 8
          10. SYNC 10 (wait 30 ms) - reference cycle 9
          11. SYNC 11 (wait 30 ms) - reference cycle 10
          12. SYNC 12 (wait 30 ms) - reference cycle 11
          ... 9 more commands that print or check
      - PACE_INIT, then 20 cycles of: SYNC with a 30 ms pause, WAIT_TICK (30 ms plus the runner's delay is more than 1/60 s and less than the PIT's 54.9 ms wrap, so WAIT_TICK finds the time already up)
          22. CALL M03 PRESENT.PACE_INIT (b=0x0, c=0x0)
          23. SYNC 22 (wait 30 ms) - cycle 0
          24. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          25. SYNC 23 (wait 30 ms) - cycle 1
          26. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          27. SYNC 24 (wait 30 ms) - cycle 2
          28. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          29. SYNC 25 (wait 30 ms) - cycle 3
          30. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          31. SYNC 26 (wait 30 ms) - cycle 4
          32. CALL M03 PRESENT.WAIT_TICK (b=0x0, c=0x0)
          33. SYNC 27 (wait 30 ms) - cycle 5
          ... 31 more commands that print or check
      compared with the model: the serial text of every command in order
        21 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
        the time from sync 22 to sync 42 equals the time from sync 1 to sync 21, plus or minus 80 ms (the second interval has the code under test in it, the first is the reference)
```

### How to read a failure

A failure is reported in words after the plan. Real examples of the framework's format:

1. COPY copies one dword too few (15,999 instead of 16,000), so the last four pixels of the screen stay black:

```
M03 / copy: FAIL
1. SCREENSHOT 'copy1' (sync 1) DIFFERS from the expected picture
   4 of 64000 pixels differ; bounding box x 316-319, y 199-199
   row 199, x 316: expected index 10 got index 0
   row 199, x 317: expected index 11 got index 0
   row 199, x 318: expected index 12 got index 0
   row 199, x 319: expected index 13 got index 0
```

It means the ECX count of `rep movsd` is wrong (15,999 = 0x3E7F) or ECX was changed before the copy. If instead the pixels differ everywhere from row 0, look at ESI and EDI.

2. WAIT_TICK returns at once, without waiting (the compare jumps the wrong way, or the mask is wrong):

```
1. TIMING: sync 1 to sync 2 took 300 ms, expected 1000 ms (plus or minus 50)
   Too short: the code between the two syncs does not wait long enough (for WAIT_TICK: it returned early).
```

3. A figure far too long (`took 1200 ms, expected 500 ms`) means WAIT_TICK waits more than one tick per call (for example PACE_LAST is not updated at the end) or the PIT was programmed with a wrong reload.

4. In image `late`: `TIMING: sync 22 to sync 42 took ... ms, but the reference interval ... took ... ms` with "Too long" means that WAIT_TICK waits a full tick even when more than a tick has already passed (it must return as soon as the elapsed time is at least 19,886 ticks; it must not wait for the next tick edge).

5. A `HANG` with `last output received: S 0000000n` means the guard loop never ends (the DEC/JNE pair is wrong) or a jump went into the padding.

A `CRASH` report (`X <address> 00000008 ...`) whose address lies inside 0x8300-0x8317 or just after one of your bodies means a stub jumps into `CC` padding or into the middle of a body: a stub's body address is wrong. Recheck every stub against the ruler.

## 8. Pitfalls

- **Stub addresses.** Every time a body changes size, re-run the ruler and re-check all stubs. A stub that points at the wrong place lands in `CC` padding or in the middle of an instruction.
- **Exactly 16,000 dwords.** Not 64,000 (that is the byte count; a count of 64,000 dwords overruns the screen by 192,000 bytes). The test dumps the 64 bytes after the screen to catch a 16,001st dword.
- **Direction flag.** It is clear on entry, so no `cld` is needed. Never set it.
- **Port reads and AH.** Byte forms use only AL, CL, DL, BL. AH, CH, DH, BH are different registers (R-WARN-BYTEREG). Build the 16-bit count with MOVZX and a shift.
- **Latch first, then two reads.** Port 0x43 gets 0x00 before the two reads of port 0x40, in that order (low, high). Reading port 0x40 without the latch gives a wrong value.
- **The mask.** `& 0xFFFF` (= `FF FF 00 00`) needs the imm32 form (R-AND-IMM32): the imm8 form would sign-extend 0xFF to 0xFFFFFFFF (`and ebx, -1`) and do nothing (R-WARN-IMM8).
- **Unsigned compare.** The elapsed count is compared with JAE, not JGE.
- **Which count is stored.** At the end WAIT_TICK stores the last count read (EAX), not PACE_LAST minus something and not the old PACE_LAST.
- **Never use port 0x3DA** (vertical retrace): in v86 its bit 3 never changes in mode 13h, so a wait on it hangs.
- **No extra globals.** PRESENT writes PACE_LAST and nothing else in the globals.
- **Stack and EBP.** No push without its pop; EBP only in the call sequences (this module has none).

## 9. Not specified

- The value of PACE_LAST after PACE_INIT and WAIT_TICK: it is real time. The test does not compare it (it dumps it and ignores it). Leave it as you like, as long as WAIT_TICK works from it. (The plan stores a clean 16-bit count, upper bits 0.)
- The contents of the scratch block 0x50C0-0x50FF.
- Every register and the flags on return.
- How long WAIT_TICK takes when more than one tick has passed beyond the PIT wrap of 54.9 ms (DESIGN.md section 13).
