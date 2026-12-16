# M07 SHADE

## 1. Header

| Item | Value |
|---|---|
| Module | M07 SHADE |
| Purpose | SHADE builds the distance-fog table once at start-up: for each of 32 fog levels and each of the 256 colours it gives the darker colour to use (same hue, shade lowered by the level, never below 0). COLUMN_DRAW looks every wall pixel up in this table, so walls get darker with distance. |
| Wave | A |
| File | `src/M07.hex` |
| Slot | 0x8700 to 0x87FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 50) |
| Scratch block | R-SCR-SHADE: 0x51C0 to 0x51FF (64 bytes), first dword `C0 51 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 |

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-SHADE-SHADE) | Registers in |
|---|---|---|---|---|
| SHADE | 0x8700 | `00 87 00 00` | `BD 00 87 00 00 FF D5` | none |

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| SHADE table (R-TBL-SHADE) | 0x10000 | `00 00 01 00` | 8,192 bytes = 32 levels × 256 colours; SHADE[l × 256 + c] at 0x10000 + 256 l + c | unsigned bytes | any colour 0-255 | written, every byte |
| everything else | | | | | | left unchanged: the test fills the 64 bytes before and after the table with a sentinel and expects them untouched |

Jump conditions that apply:

- The loops count a small non-negative number against a constant (256, 32): `cmp` then JB (unsigned less than).
- The clamp "max(0, shade − level)": the difference `(c & 31) − l` can be negative, so test the **sign** of the result of the subtraction: JNS (R-JNS: jumps if the result's top bit is clear, i.e. not negative) skips the clamp; JS or the fall-through sets it to 0. The values are tiny (−31 to 31), so signed and unsigned borrow tests agree, but use the sign flag.

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, quoted:

> **SHADE**: SHADE[l × 256 + c] = (c & 0xE0) | max(0, (c & 31) − l), for l = 0–31, c = 0–255.

Table row: M07 SHADE, slot 0x8700, max 256 bytes, entry +0, wave A.

### The same as numbered steps

1. EDI = 0x10000 (the start of the table); the bytes will be written one after the other, so the order of the loops fixes the address: level outer, colour inner.
2. For level l = 0, 1, … 31:
   1. For colour c = 0, 1, … 255:
      1. shade = c AND 31 (the low 5 bits). diff = shade − l.
      2. If diff < 0, diff = 0.
      3. hue bits = c AND 0xE0 (the top 3 bits, already in place).
      4. byte = hue bits OR diff. Store it at [EDI] and advance EDI by 1 (`stosb`).
3. Return. EDI ends at 0x12000.

c AND 31 is the shade 0-31 and c AND 0xE0 is the hue × 32 (DESIGN.md: colour c = hue × 32 + shade). The result keeps the hue and only lowers the shade, down to 0 (black of that hue).

### Worked example (from the model)

| Level l | Colour c | c AND 31 | − l | clamped | c AND 0xE0 | byte | Address |
|---|---|---|---|---|---|---|---|
| 0 | 0x00 | 0 | 0 | 0 | 0x00 | 0x00 | 0x10000 |
| 0 | 0xFF | 31 | 31 | 31 | 0xE0 | 0xFF | 0x100FF |
| 3 | 0x25 (hue 1, shade 5) | 5 | 2 | 2 | 0x20 | 0x22 | 0x10325 |
| 5 | 0x23 (hue 1, shade 3) | 3 | -2 | 0 | 0x20 | 0x20 | 0x10523 |
| 10 | 0x3F (hue 1, shade 31) | 31 | 21 | 21 | 0x20 | 0x35 | 0x10A3F |
| 20 | 0x9F (hue 4, shade 31) | 31 | 11 | 11 | 0x80 | 0x8B | 0x1149F |
| 31 | 0x20 (hue 1, shade 0) | 0 | -31 | 0 | 0x20 | 0x20 | 0x11F20 |
| 31 | 0xFF | 31 | 0 | 0 | 0xE0 | 0xE0 | 0x11FFF |

Row 0 of the table (level 0) is the identity: SHADE[c] = c. The last row (level 31) is every colour with its shade set to 0: SHADE[31 × 256 + c] = c AND 0xE0.

## 6. A suggested plan

**Registers.**

| Register | Holds |
|---|---|
| EDI | the write pointer, 0x10000 up to 0x12000 |
| EBX | level 0-31 |
| ECX | colour 0-255 |
| EAX | the value being built (AL is stored) |
| EDX | c AND 0xE0 |

**Shape.**

```
    EDI = 0x10000 ;  EBX = 0
LEVEL:
    ECX = 0
COLOUR:
    EAX = ECX ;  EAX = EAX AND 31 ;  EAX = EAX - EBX
    if EAX is not negative jump KEEP
    EAX = 0
KEEP:
    EDX = ECX ;  EDX = EDX AND 0xE0 ;  EAX = EAX OR EDX
    stosb  (store AL at [EDI], EDI = EDI + 1)
    ECX = ECX + 1 ;  if ECX < 256 jump COLOUR
    EBX = EBX + 1 ;  if EBX < 32 jump LEVEL
    ret
```

The jump over `EAX = 0` is the only forward jump (3 or so bytes); the two loop jumps are backward and under 40 bytes (R-JTAB).

**Byte budget (about).**

| Part | Bytes |
|---|---|
| EDI, EBX | 7 |
| ECX = 0 | 2 |
| colour body (and, sub, jns, zero, copy, and, or, stosb) | about 26 |
| loop ends | 16 |
| ret | 1 |
| Total | about 50 of 256 |

**Instruction ids you will need.**

- R-MOV-IMM32 (`mov edi, 0x10000`: the ready-made bytes are in R-TBL-SHADE, column "mov edi,addr"), R-XOR-RR (zero a register), R-MOV-RR.
- R-AND-IMM8 (mask 31; sign-extended imm8 is fine because 31 < 128), R-AND-IMM32 (mask 0xE0 = `E0 00 00 00`: as an imm8 it would become 0xFFFFFFE0 — see Pitfalls), R-SUB-RR, R-OR-RR.
- R-JNS, R-STOSB, R-INC, R-CMP-IMM32 (256 does not fit an imm8) and R-CMP-IMM8 (32), R-JB, R-RET, R-JTAB.

## 7. The test

`tools/test M07 --describe` prints:

```
Test plan for M07 SHADE (test definition: tools/model/tests/m07.py)
  slot 0x8700, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'table': SHADE writes the whole 8 KB table exactly and nothing around it; a second call after spoiling the table gives the same result
      contains: M00, T01, M02, M07
      commands: 11 of at most 320 (END included)
      - table spoiled with 0xA5, then SHADE
          2. CALL M07 SHADE (b=0x0, c=0x0) - SHADE
          3. DUMP 64 bytes at 0xFFC0 (first call: the 64 bytes before the table are untouched)
          4. DUMP 8192 bytes at 0x10000 (first call: SHADE[0..8191] (level * 256 + colour))
          5. DUMP 64 bytes at 0x12000 (first call: the 64 bytes after the table are untouched)
          plus 1 set-up command (FILL)
      - table spoiled with 0x00, then SHADE again
          7. CALL M07 SHADE (b=0x0, c=0x0) - SHADE, second call
          8. DUMP 64 bytes at 0xFFC0 (second call: the 64 bytes before the table are untouched)
          9. DUMP 8192 bytes at 0x10000 (second call: SHADE[0..8191] (level * 256 + colour))
          10. DUMP 64 bytes at 0x12000 (second call: the 64 bytes after the table are untouched)
          11. END
          plus 1 set-up command (FILL)
      compared with the model: the serial text of every command in order
        6 DUMP(s), byte for byte (16640 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

The whole table (8,192 bytes) is dumped and compared byte for byte, together with 64 guard bytes on each side. The table and the guards are spoiled with a sentinel (0xA5, then 0x00) before each call, so a byte SHADE does not write shows.

### How to read a failure

```
M07 / table: FAIL
1. DUMP DIFFERS (first call: SHADE[0..8191] (level * 256 + colour))
   2 of 8192 bytes at 0x10000 differ (command 4: DUMP 8192 bytes at 0x10000 (first call: SHADE[0..8191] (level * 256 + colour)))
   SHADE[level 3, colour 37] expected 22 got 02
   SHADE[level 5, colour 35] expected 20 got 00
```

- The hue bits are missing (expected `22`, got `02`; expected `20`, got `00`): the OR with `c AND 0xE0` is missing or EDX is wrong.
- The shade is clamped to 0 but the hue is lost, or the other way: check the order of the clamp and the OR (clamp first, then OR the hue).
- Wrong bytes for exactly the colours whose shade is below the level: negative differences not clamped (expected `20` got something like `3E` or `FE`, the shade having wrapped around to a large number).
- `address 0xFFFF expected A5 got ...` or `address 0x12000 expected A5 got ...`: a guard byte was written: the pointer ran past the end (a loop count too high) or began too early.
- A second call that differs from the first: the table was built using the old contents (for example `or` into the existing byte); every byte must be written fresh.

## 8. Pitfalls

- **Mask 0xE0.** `and edx, 0xE0` as the imm8 form is `and edx, 0xFFFFFFE0` (sign-extended, R-WARN-IMM8). Since ECX holds a value below 256 the result would happen to be the same here, but use the imm32 form (or the EAX/AL forms) so the habit is right.
- **The order of the loops.** Level outer, colour inner. Colour outer would give SHADE[c × 32 + l], which is wrong. EDI simply increments, so the nesting must match the index l × 256 + c.
- **Clamp, then OR.** `max(0, …)` applies to the shade only, before the hue bits go in.
- **Do not clamp with an unsigned compare.** A negative difference looks like a huge unsigned number. Use the sign (JNS).
- **Direction flag.** `stosb` counts upward only when the direction flag is clear (it is, on entry). Do not touch it.
- **Registers.** `stosb` stores AL at [EDI]: keep the result in EAX/AL and the pointer in EDI.
- **Counts.** 256 needs imm32 (`00 01 00 00`); 32 fits imm8. The table has exactly 8,192 bytes: 32 × 256.
- **No other writes.** The guards are checked.

## 9. Not specified

- The scratch block 0x51C0-0x51FF.
- Every register and the flags on return.
- Nothing else in memory: everything outside the table is left unchanged.
