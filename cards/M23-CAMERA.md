# M23 CAMERA

## 1. Header

- **Module**: M23 CAMERA, wave B.
- **What it is for**: CAMERA turns the player's viewing angle into the two direction vectors the raycaster needs: DIR (where the player looks) and PLANE (the camera plane, 0.66 times the right-hand perpendicular of DIR). MOVE calls it after every turn and MAIN calls it for the turning title screen, so it must also accept angles outside 0-1023 (it wraps them).
- **File**: `src/M23.hex`
- **Slot**: 0x9900 to 0x99FF (256 bytes). Size limit: 256 bytes. The build tool pads the unused rest with `CC`.
- **Scratch block** (R-SCR-CAMERA): 0x55C0-0x55FF (64 bytes). First dword at 0x55C0, address bytes `C0 55 00 00`. The plan below does not need it.
- **Needs before it can be tested**: M00, T01, M02 and M06 (MATH makes the SIN table) must have passed.

## 2. Entries

One entry, so the code starts at the first byte of the slot (no stub table).

| Entry | Address | Address bytes | CALL (R-ENT-CAMERA-CAMERA) | Registers in |
|---|---|---|---|---|
| CAMERA | 0x9900 | `00 99 00 00` | `BD 00 99 00 00 FF D5` | none (it reads the global ANGLE) |

It ends with `ret` (R-RET). The caller may lose every register except ESP.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Access |
|---|---|---|---|---|---|---|
| ANGLE | 0x1028 | `28 10 00 00` | dword | read as a plain 32-bit pattern (only the low 10 bits matter) | any 32-bit value: the test uses -8 (`F8 FF FF FF`), 1024, 1031, 0xFFFFFC00, 0x7FFFFFFF ... | **read, then written back** masked to 0-1023 |
| SIN table | 0x4000 | `00 40 00 00` | 1,024 dwords | signed (FX 16.16, -65536 to +65536) | SIN[i] = round(sin(2 pi i / 1024) x 65536) | read only; entry i is at 0x4000 + 4 i |
| DIR_X | 0x102C | `2C 10 00 00` | dword | signed FX | -65536 to 65536 | **written** |
| DIR_Y | 0x1030 | `30 10 00 00` | dword | signed FX | -65536 to 65536 | **written** |
| PLANE_X | 0x1034 | `34 10 00 00` | dword | signed FX | about -43254 to 43254 | **written** |
| PLANE_Y | 0x1038 | `38 10 00 00` | dword | signed FX | about -43254 to 43254 | **written** |
| every other global, KEYS, KEYS_HIT, SIN | | | | | | left unchanged (the test dumps them) |

Jump conditions: CAMERA contains no compare and no conditional jump. Its two sign-sensitive steps (the negation of DIR_Y and the shift by 15) are done with `neg` and `sar`, not with jumps. Remember for the products: they are **signed** and fit in 32 bits (the largest is 65536 x 21627 = 1,417,347,072, which is below 2^31 = 2,147,483,648), so the two-operand or three-operand `imul` (low 32 bits) is enough and no EDX:EAX pair is involved.

## 4. Calls it makes

None. (SIN must have been made by MATH before CAMERA is called; CAMERA does not call it.)

## 5. What it does

DESIGN.md section 9, verbatim:

> **CAMERA**: ANGLE = ANGLE & 1023 (stored back). DIR_X = SIN[(ANGLE + 256) & 1023]; DIR_Y = SIN[ANGLE]. PLANE_X = ((−DIR_Y) × 21627) >> 15; PLANE_Y = (DIR_X × 21627) >> 15 (arithmetic shifts; 21627/32768 = 0.66; the products fit in 32 bits).

The same as numbered steps:

1. Load ANGLE (a full dword), AND it with 0x000003FF (1023), store the result back into ANGLE. The mask must act on the whole dword: -8 (0xFFFFFFF8) becomes 1016, not 248.
2. DIR_Y = the dword SIN[ANGLE] (address 0x4000 + 4 x ANGLE).
3. Let k = (ANGLE + 256) AND 0x3FF. DIR_X = the dword SIN[k].
4. PLANE_X: take -DIR_Y (two's complement negation), multiply by 21627 (0x547B) keeping the low 32 bits, shift right **arithmetically** by 15.
5. PLANE_Y: take DIR_X, multiply by 21627 (low 32 bits), shift right arithmetically by 15.

Constants as bytes (you type them as immediates): 0x3FF = 1023 = `FF 03 00 00`; 256 = `00 01 00 00`; 21627 = 0x547B = `7B 54 00 00`.

**Worked example 1** (a required test case): ANGLE = -8 = `F8 FF FF FF`.

| Step | Value |
|---|---|
| after step 1 | ANGLE = 0xFFFFFFF8 AND 0x3FF = 0x3F8 = 1016 (stored back) |
| step 2 | DIR_Y = SIN[1016] = -3216 = 0xFFFFF370 |
| step 3 | k = (1016 + 256) AND 1023 = 248; DIR_X = SIN[248] = 65457 = 0x0000FFB1 |
| step 4 | -DIR_Y = 3216 (0x00000C90); x 21627 = 69,552,432 (0x04254930); >> 15 = 2122 = 0x0000084A, so PLANE_X = 0x0000084A |
| step 5 | DIR_X x 21627 = 1,415,638,539 (0x5460EE0B); >> 15 = 43201 = 0x0000A8C1, so PLANE_Y = 0x0000A8C1 |

**Worked example 2** (negative products, which show why the shift is `sar`): ANGLE = 300.

| Step | Value |
|---|---|
| after step 1 | ANGLE = 300 = 0x12C (unchanged) |
| step 2 | DIR_Y = SIN[300] = 63162 = 0x0000F6BA |
| step 3 | k = (300 + 256) AND 1023 = 556; DIR_X = SIN[556] = -17479 = 0xFFFFBBB9 |
| step 4 | -DIR_Y = -63162 (0xFFFF0946); x 21627 = -1,366,004,574 (0xAE946CA2); sar 15 = -41688 = 0xFFFF5D28, so PLANE_X = 0xFFFF5D28 |
| step 5 | DIR_X x 21627 = -378,018,333 (0xE977E5E3); sar 15 = -11537 = 0xFFFFD2EF, so PLANE_Y = 0xFFFFD2EF |

Four sanity values of SIN: SIN[0] = 0, SIN[256] = 65536 (`00 00 01 00`), SIN[512] = 0, SIN[768] = -65536 (`00 00 FF FF`).

## 6. A suggested plan

**Registers** (no call is made, so nothing needs to survive anywhere else): EAX = the working angle and later the products; EDX = DIR_Y; ECX = DIR_X. The scratch block is not needed.

**Order of the code** (one straight run, no jumps, no loop; the module has no short jump at all):

1. EAX = ANGLE (R-ABS-LOAD-EAX, address bytes `28 10 00 00`); AND EAX with the imm32 0x3FF (R-AND-EAX-IMM; **not** an imm8 form, which is sign-extended: R-WARN-IMM8); store EAX into ANGLE (R-ABS-STORE-EAX).
2. EDX = dword [EAX x 4 + SIN] (R-SIB0-LOAD: index EAX, scale x4 from the table R-SIB-NOBASE, disp32 = `00 40 00 00`); store EDX into DIR_Y (R-ABS-STORE, address bytes `30 10 00 00`).
3. EAX = EAX + 256 (R-ADD-EAX-IMM); EAX = EAX AND 0x3FF (R-AND-EAX-IMM); ECX = dword [EAX x 4 + SIN] (R-SIB0-LOAD); store ECX into DIR_X (R-ABS-STORE, address bytes `2C 10 00 00`).
4. EAX = EDX (R-MOV-RR); negate EAX (R-NEG); EAX = EAX x 21627 (R-IMUL3-32: the three-operand form `imul eax, eax, imm32`, source EAX, immediate `7B 54 00 00`); EAX = EAX >> 15 arithmetic (R-SAR-IMM, count 15 = `0F`); store EAX into PLANE_X (R-ABS-STORE-EAX, address bytes `34 10 00 00`).
5. EAX = ECX x 21627 (R-IMUL3-32, destination EAX, source ECX); `sar` 15; store EAX into PLANE_Y (R-ABS-STORE-EAX, address bytes `38 10 00 00`).
6. `ret` (R-RET).

**Byte budget** (estimates from the card's forms): step 1 about 15 bytes; step 2 13; step 3 23; step 4 18; step 5 14; ret 1. Total about 84 bytes of the 256, so there is room to spare. Do not use the room: a bigger program only means more places for a mistake.

**Card ids you will need**: R-ABS-LOAD-EAX, R-ABS-STORE-EAX, R-ABS-STORE, R-AND-EAX-IMM, R-ADD-EAX-IMM, R-SIB0-LOAD, R-SIB-NOBASE, R-MOV-RR, R-NEG, R-IMUL3-32, R-SAR-IMM, R-RET. For checking: R-USE-LE, R-WARN-IMM8.

## 7. The test

`tools/test M23 --describe` prints the following (the numbered command lines under each heading are left out of this copy to keep the card short; run the command to see every line):

```
Test plan for M23 CAMERA (test definition: tools/model/tests/m23.py)
  slot 0x9900, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M06
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  11 image(s):

  image 'wrap': CAMERA with ANGLE outside 0-1023 (negative, 1024 and more, high bits), the quadrant edges, and the globals it must not touch
      contains: M00, T01, M02, M06
      commands: 146 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - required: ANGLE = -8, 1024 and 1031 give the DIR of 1016, 0 and 7
          plus 3 set-up commands (SET)
      - negative angles and exact multiples of the circle (the mask must act on the whole dword)
          plus 9 set-up commands (SET)
      - angles of 1024 and more, 16-bit and 32-bit overflow of the mask
          plus 12 set-up commands (SET)
      - the quadrant edges and their neighbours: where (ANGLE + 256) wraps and where DIR changes sign
          plus 13 set-up commands (SET)
      - angles 8 apart around the wrap, as MOVE produces them
          plus 8 set-up commands (SET)
      - CAMERA must not touch any other global, the key tables or the SIN table
      compared with the model: the serial text of every command in order
        50 DUMP(s), byte for byte (9477 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        46 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep0': CAMERA for every angle 0-102 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 0-102
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep1': CAMERA for every angle 103-205 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 103-205
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep2': CAMERA for every angle 206-308 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 206-308
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep3': CAMERA for every angle 309-411 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 309-411
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep4': CAMERA for every angle 412-514 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 412-514
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep5': CAMERA for every angle 515-617 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 515-617
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep6': CAMERA for every angle 618-720 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 618-720
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep7': CAMERA for every angle 721-823 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 721-823
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep8': CAMERA for every angle 824-926 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 316 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 824-926
          plus 103 set-up commands (SET)
      compared with the model: the serial text of every command in order
        104 DUMP(s), byte for byte (6156 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        104 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'sweep9': CAMERA for every angle 927-1023 (DIR and PLANE compared exactly with the model)
      contains: M00, T01, M02, M06
      commands: 298 of at most 320 (END included)
      - MATH makes SIN; it must be right before CAMERA is judged (preflight)
      - the outputs start as garbage, so a module that forgets one of them shows
          plus 4 set-up commands (SET)
      - angles 927-1023
          plus 97 set-up commands (SET)
      compared with the model: the serial text of every command in order
        98 DUMP(s), byte for byte (6036 bytes), differences named by global, table cell or address
        preflight checks of: M06 (a difference there blames the dependency, not this module)
        98 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

The 'wrap' image holds the required cases (ANGLE = -8, 1024, 1031 must give the DIR of 1016, 0 and 7) and is the one to run first (`tools/test M23 --image wrap`). The ten 'sweep' images together call CAMERA once for every angle 0-1023, because the title screen turns the camera by one step and MOVE by eight steps at a time.

**How to read a failure.** Every angle is a CALL followed by a DUMP of the 20 bytes ANGLE .. PLANE_Y. The report names the global and prints expected and actual as dwords. A real example:

```
M23 / wrap: FAIL
  checked: BOOT's breadcrumbs BDFVP; 52 output piece(s), 49 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (CAMERA outputs for ANGLE = -8 (DIR of 1016))
   3 of 20 bytes at 0x1028 differ (command 9: DUMP 20 bytes at 0x1028 (CAMERA outputs for ANGLE = -8 (DIR of 1016)))
   ANGLE expected 000003F8 got FFFFFFF8
   ok: DIR_X, DIR_Y, PLANE_X, PLANE_Y
```

This says: for ANGLE = -8 the module stored the unmasked ANGLE back (or did not store it) while DIR and PLANE came out right, so the mask was used for the table index but the store of the masked value is missing or happened before the AND. Another real example:

```
M23 / sweep0: FAIL
  checked: BOOT's breadcrumbs BDFVP; 106 output piece(s), 103 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (CAMERA outputs for ANGLE = 100)
   4 of 20 bytes at 0x1028 differ (command 309: DUMP 20 bytes at 0x1028 (CAMERA outputs for ANGLE = 100))
   PLANE_X expected FFFF9EB6 got 00006149
   ok: ANGLE, DIR_X, DIR_Y, PLANE_Y
```

This says: PLANE_X has the wrong sign (0x00006149 = +24905 instead of -24906): the negation of DIR_Y is missing. A wrong shift (`shr` instead of `sar`) would show a huge positive PLANE value such as 0x0001xxxx for a negative expected value.

If the line is `C!` with a changed ESP, the module pushed or popped something; if it is a CRASH `X` line with an address inside 0x9900-0x99FF, a jump or `ret` is wrong (this module has no jumps, so check that the last byte of the code is the `ret`).

## 8. Pitfalls

- **Mask the whole dword, with an imm32.** The imm8 forms are sign-extended (R-WARN-IMM8): 0x3FF does not fit one, and an imm8 of FF would be -1 and mask nothing. Use the EAX short form with a 4-byte immediate (R-AND-EAX-IMM).
- **Store the masked ANGLE back** (the test compares ANGLE: -8 must become 1016).
- **Table index is x4**: SIN holds dwords. Index scale code 2 in the SIB (x4) from R-SIB-NOBASE. A scale of x1 would read the middle of two entries.
- **Negative angles.** After the AND the index is always 0-1023, so the table read never leaves the table. If you use `movzx` or a 16-bit AND, high bits survive and the read goes outside SIN.
- **Signedness**: DIR and PLANE are signed FX. The product is signed and fits in 32 bits, so a 32-bit `imul` is right. Use `sar` (arithmetic) for the shift, never `shr`.
- **Negate DIR_Y before the multiply and the shift** (the order matters): (-x) x 21627 >> 15 is not -(x x 21627 >> 15); the second is off by one for many angles, because `sar` rounds towards minus infinity. Example: ANGLE = 100, DIR_Y = 37736: the right order gives PLANE_X = **0xFFFF9EB6** (-24906, bytes `B6 9E FF FF`); negating afterwards gives -24905 = 0xFFFF9EB7, which fails the sweep images by one in hundreds of places.
- **Which input goes where**: PLANE_X uses **-DIR_Y**, PLANE_Y uses **DIR_X**. A swapped pair gives a camera plane that is parallel to DIR instead of perpendicular.
- Do not use EBP, ESP; do not push anything (nothing is called).
- No x87 and no direction-flag use; both are untouched.

## 9. Not specified

Nothing about CAMERA's results is left open: ANGLE, DIR_X, DIR_Y, PLANE_X and PLANE_Y are compared exactly for every test angle. The values of EAX, EBX, ECX, EDX, ESI, EDI and the flags on return are not compared (the caller may not depend on them). The scratch block 0x55C0-0x55FF is never read by the test.
