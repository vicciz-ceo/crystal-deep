# M06 MATH

## 1. Header

| Item | Value |
|---|---|
| Module | M06 MATH |
| Purpose | MATH makes the two lookup tables of the game once at start-up: SIN (a sine for each of 1,024 angles, used by CAMERA to turn the player) and CAMX (the camera position of each of the 320 screen columns, used by RAY_SETUP to aim every ray). Nothing in the game computes a sine any other way. |
| Wave | A |
| File | `src/M06.hex` |
| Slot | 0x8600 to 0x86FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 110) |
| Scratch block | R-SCR-MATH: 0x5180 to 0x51BF (64 bytes), first dword `80 51 00 00`. The plan uses the first three dwords (the x87 instructions read their operands from memory). |
| Tests need first | M00, T01, M02 |

MATH is the only module that uses the x87 floating-point unit (besides TESTRUN's checks). The recipe of DESIGN.md has been run on the emulator and gives `round(sin(2πi/1024) × 65536)` bit for bit for all 1,024 entries, so the test compares every entry exactly. Follow the recipe step by step, in this order, with these instructions and no others.

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-MATH-MATH) | Registers in |
|---|---|---|---|---|
| MATH | 0x8600 | `00 86 00 00` | `BD 00 86 00 00 FF D5` | none |

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| SIN (R-TBL-SIN) | 0x4000 | `00 40 00 00` | 1,024 dwords (4,096 bytes), SIN[i] at 0x4000 + 4i | signed | -65,536 to 65,536 (FX: value × 65,536) | written, every entry, from the formula |
| CAMX (R-TBL-CAMX) | 0x3000 | `00 30 00 00` | 320 dwords (1,280 bytes), CAMX[c] at 0x3000 + 4c | signed | -65,536 to 65,126 | written, every entry |
| scratch dword 0 | 0x5180 | `80 51 00 00` | dword | signed | 0-1,023 | the counter i, stored for `fild` |
| scratch dword 1 | 0x5184 | `84 51 00 00` | dword | signed | constant 1,024 = `00 04 00 00` | the operand of `fidiv` |
| scratch dword 2 | 0x5188 | `88 51 00 00` | dword | signed | constant 65,536 = `00 00 01 00` | the operand of `fimul` |
| everything else | | | | | | left unchanged: the test spoils the 64 bytes before CAMX and the whole gap 0x3500-0x3FFF with a sentinel and checks that MATH did not write there |

Jump conditions that apply: the two loops count a non-negative index against a constant (1,024 and 320): `cmp` then JB (unsigned less than) to repeat. The division `c × 2048 ÷ 5` is unsigned (R-DIV, EDX = 0): the dividend is at most 653,312, so the sign does not matter, but use `div`, not `idiv`.

## 4. Calls it makes

None. MATH calls no module.

## 5. What it does

DESIGN.md section 9, quoted:

> **MATH**: `fninit` first. For i = 0–1023: `fldpi`; `fadd st0, st0`; `fild` dword i; `fmulp`; `fidiv` dword 1024; `fsin`; `fimul` dword 65536; `fistp` dword SIN[i]. (This exact recipe gives round(sin(2πi/1024)·65536) bit for bit in v86 0.4.0, so the test is exact.) CAMX[c] = floor(c × 2048 / 5) − 65536 for c = 0–319.

Table row: M06 MATH, slot 0x8600, max 256 bytes, entry +0, wave A.

### The same as numbered steps

1. `fninit` (R-X87-FNINIT): the x87 unit is reset: empty stack, round to nearest.
2. Store the constants in the scratch block: dword 1 = 1,024 and dword 2 = 65,536 (R-ABS-MOV-IMM32).
3. SIN loop: for i = 0 to 1,023:
   1. Store i in scratch dword 0 (`fild` can only read a number from memory, never from a register).
   2. Run the eight x87 steps of the table below.
   3. i = i + 1.
4. CAMX loop: for c = 0 to 319: value = floor(c × 2048 ÷ 5) − 65,536, stored as a dword at 0x3000 + 4c. Use an unsigned divide by 5: EAX = c shifted left by 11 (× 2048), EDX = 0, EAX = EAX ÷ EBX with EBX = 5, then subtract 65,536. A negative result is just the two's complement dword (for example −65,536 is `00 00 FF FF`: little-endian bytes of 0xFFFF0000).
5. Return. The x87 stack is empty (each pass of the SIN loop ends with `fistp`, which pops).

### The x87 stack after every step, with the rounding

ST0 is the top of the x87 stack. "π" etc. are the values at the 64-bit-mantissa precision of the unit. The example column is i = 1.

| Step | Instruction (card id) | Stack after the step (ST0, then ST1) | Example, i = 1 |
|---|---|---|---|
| 0 | `fninit` (R-X87-FNINIT), once | empty | empty |
| 1 | `fldpi` (R-X87-FLDPI) | ST0 = π | 3.141592654 |
| 2 | `fadd st0, st0` (R-X87-FADD) | ST0 = 2π | 6.283185307 |
| 3 | `fild dword [i]` (R-X87-FILD) | ST0 = i, ST1 = 2π (two entries) | ST0 = 1, ST1 = 6.283185307 |
| 4 | `fmulp st1, st0` (R-X87-FMULP) | ST0 = 2π × i (the product replaces ST1, then ST0 is popped: one entry) | 6.283185307 |
| 5 | `fidiv dword [1024]` (R-X87-FIDIV) | ST0 = 2π × i ÷ 1024 | 0.006135923 |
| 6 | `fsin` (R-X87-FSIN) | ST0 = sin(ST0) | 0.006135885 |
| 7 | `fimul dword [65536]` (R-X87-FIMUL) | ST0 = ST0 × 65,536 | 402.1213 |
| 8 | `fistp dword [SIN + 4i]` (R-X87-FISTP-SIB) | ST0 rounded to the nearest integer (a tie goes to the even one), stored as a dword; then popped: empty | SIN[1] = 402 = 0x00000192 |

The stack never holds more than two entries and is empty after step 8. TESTRUN checks the x87 tag word after the call: a value left on the stack makes a `C!` line.

The rounding is done by `fistp` alone, in round-to-nearest mode, which `fninit` sets. Do not change the control word, do not scale by 65,536 before the `fsin`, do not use a precomputed constant for 2π/1,024: any change of the recipe can change the last bit of some entry.

### Worked examples (from the model)

| i | 2π × i ÷ 1024 | sin | × 65,536 | rounded | SIN[i] as a dword |
|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | `00 00 00 00` (0x00000000) |
| 1 | 0.006135923 | 0.006135885 | 402.1213 | 402 | 0x00000192 |
| 3 | 0.018407769 | 0.018406730 | 1206.3035 | 1206 | 0x000004B6 |
| 128 | 0.785398163 | 0.707106781 | 46340.9500 | 46341 | 0x0000B505 |
| 255 | 1.564660404 | 0.999981175 | 65534.7663 | 65535 | 0x0000FFFF |
| 256 | 1.570796327 | 1 | 65536 | 65536 | 0x00010000 |
| 512 | 3.141592654 | 0 | 0 | 0 | 0x00000000 |
| 768 | 4.712388980 | -1 | -65536 | -65536 | 0xFFFF0000 |
| 1023 | 6.277049 | -0.006135885 | -402.1213 | -402 | 0xFFFFFE6E |

(The decimals are shown to 9 places; the x87 keeps more.) Other model values: SIN[2] = 804, SIN[257] = 65,535, SIN[511] = 402, SIN[769] = −65,535, SIN[1000] = −9,616 (0xFFFFDA70).

CAMX: value = floor(c × 2048 ÷ 5) − 65,536.

| c | c × 2048 | ÷ 5, floor | − 65,536 | as a dword |
|---|---|---|---|---|
| 0 | 0 | 0 | -65,536 | 0xFFFF0000 |
| 1 | 2,048 | 409 | -65,127 | 0xFFFF0199 |
| 2 | 4,096 | 819 | -64,717 | 0xFFFF0333 |
| 3 | 6,144 | 1,228 (1,228.8 is rounded **down**) | -64,308 | 0xFFFF04CC |
| 160 | 327,680 | 65,536 | 0 | 0x00000000 |
| 318 | 651,264 | 130,252 | 64,716 | 0x0000FCCC |
| 319 | 653,312 | 130,662 | 65,126 | 0x0000FE66 |

## 6. A suggested plan

**Registers.** ECX = the counter (i, then c). EAX, EDX, EBX are used only in the CAMX loop: EAX = the dividend and then the quotient, EDX = 0 for the divide, EBX = 5.

**Scratch block** (R-SCR-MATH, dword k at base + 4k, R-SCR-DWORD):

| Dword | Address | Address bytes | Holds |
|---|---|---|---|
| 0 | 0x5180 | `80 51 00 00` | i, stored before each `fild` |
| 1 | 0x5184 | `84 51 00 00` | 1,024 (set once at the start) |
| 2 | 0x5188 | `88 51 00 00` | 65,536 (set once at the start) |

**Shape.**

```
    fninit
    [0x5184] = 1024 ;  [0x5188] = 65536
    ECX = 0
LOOP1:
    [0x5180] = ECX
    fldpi ; fadd st0,st0 ; fild [0x5180] ; fmulp ; fidiv [0x5184] ; fsin ; fimul [0x5188]
    fistp dword [ECX*4 + SIN]
    ECX = ECX + 1 ; if ECX < 1024 jump LOOP1
    ECX = 0 ; EBX = 5
LOOP2:
    EAX = ECX ; EAX = EAX << 11 ; EDX = 0 ; EAX = EAX / EBX ; EAX = EAX - 65536
    [ECX*4 + CAMX] = EAX
    ECX = ECX + 1 ; if ECX < 320 jump LOOP2
    ret
```

Both loop jumps are backward and under 60 bytes: take the distance from the ruler (R-JTAB).

**Byte budget (about).**

| Part | Bytes |
|---|---|
| fninit, two constant stores, ECX = 0 | 24 |
| the SIN loop body (store i, 8 x87 instructions, inc, cmp, jb) | 48 |
| ECX = 0, EBX = 5 | 7 |
| the CAMX loop | 30 |
| ret | 1 |
| Total | about 110 of 256 |

**Instruction ids you will need.**

- x87: R-X87-FNINIT, R-X87-FLDPI, R-X87-FADD, R-X87-FILD, R-X87-FMULP, R-X87-FIDIV, R-X87-FIMUL, R-X87-FSIN, R-X87-FISTP-SIB (the card's own example is `fistp dword [ecx*4 + SIN]`: index ECX, scale x4, displacement 0x4000).
- Memory operands: the address bytes of the scratch dwords above go where the card says `<addr32>` (ModR/M 05 + 8n is already in the card's bytes).
- Constants: R-ABS-MOV-IMM32 (`mov dword [addr], imm32`). Counter store: R-ABS-STORE (register ECX to an absolute address).
- Loop: R-XOR-RR, R-INC, R-CMP-IMM32 (1,024 = `00 04 00 00` and 320 = `40 01 00 00` do not fit an imm8), R-JB.
- CAMX: R-MOV-RR, R-SHL-IMM (shift by 11), R-XOR-RR (EDX = 0), R-MOV-IMM32 (EBX = 5), R-DIV (divisor EBX), R-SUB-EAX-IMM (subtract 65,536 = bytes `00 00 01 00`), R-SIB0-STORE (`mov [ecx*4 + CAMX], eax`, displacement `00 30 00 00`).
- R-RET.

## 7. The test

`tools/test M06 --describe` prints:

```
Test plan for M06 MATH (test definition: tools/model/tests/m06.py)
  slot 0x8600, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'tables': MATH fills SIN (1,024 dwords) and CAMX (320 dwords) exactly and writes nothing else
      contains: M00, T01, M02, M06
      commands: 8 of at most 320 (END included)
      - tables spoiled with 0xA5, then MATH
          3. CALL M06 MATH (b=0x0, c=0x0) - MATH
          4. DUMP 64 bytes at 0x2FC0 (after MATH: the 64 bytes before CAMX are untouched)
          5. DUMP 1280 bytes at 0x3000 (after MATH: CAMX[0..319])
          6. DUMP 2816 bytes at 0x3500 (after MATH: the gap between CAMX and SIN is untouched)
          7. DUMP 4096 bytes at 0x4000 (after MATH: SIN[0..1023])
          8. END
          plus 2 set-up commands (FILL)
      compared with the model: the serial text of every command in order
        4 DUMP(s), byte for byte (8256 bytes), differences named by global, table cell or address
        1 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P

  image 'again': MATH twice: the second call recomputes every entry whatever the tables held before
      contains: M00, T01, M02, M06
      commands: 13 of at most 320 (END included)
      - first call, tables spoiled with 0x00
          3. CALL M06 MATH (b=0x0, c=0x0) - MATH, first call
          4. DUMP 1280 bytes at 0x3000 (first call: CAMX[0..319])
          5. DUMP 4096 bytes at 0x4000 (first call: SIN[0..1023])
          plus 2 set-up commands (FILL)
      - second call after spoiling the tables with 0x5A
          8. CALL M06 MATH (b=0x0, c=0x0) - MATH, second call
          9. DUMP 64 bytes at 0x2FC0 (second call: the 64 bytes before CAMX are untouched)
          10. DUMP 1280 bytes at 0x3000 (second call: CAMX[0..319])
          11. DUMP 2816 bytes at 0x3500 (second call: the gap between CAMX and SIN is untouched)
          12. DUMP 4096 bytes at 0x4000 (second call: SIN[0..1023])
          13. END
          plus 2 set-up commands (FILL)
      compared with the model: the serial text of every command in order
        6 DUMP(s), byte for byte (13632 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

Both tables are filled with a sentinel before MATH runs (0xA5 in image `tables`; 0x00 then 0x5A in image `again`) so that an entry MATH does not write shows up. The dumps include the 64 bytes before CAMX and the gap between CAMX and SIN, which must keep the sentinel.

### How to read a failure

A wrong table entry is named by index:

```
M06 / tables: FAIL
1. DUMP DIFFERS (after MATH: CAMX[0..319])
   1 of 1280 bytes at 0x3000 differ (command 5: DUMP 1280 bytes at 0x3000 (after MATH: CAMX[0..319]))
   CAMX[3] expected FFFF04CC got FFFF04CD
2. DUMP DIFFERS (after MATH: SIN[0..1023])
   1 of 4096 bytes at 0x4000 differ (command 7: DUMP 4096 bytes at 0x4000 (after MATH: SIN[0..1023]))
   SIN[255] expected 0000FFFF got 0000FFFE
```

- `CAMX[3] ... 04CD` instead of `04CC`: 1,228.8 was rounded up: the division must floor (unsigned `div` already does; do not add anything first).
- A SIN entry wrong by one in the last bit: the recipe was changed (order of steps, a different constant, a changed control word). Go back to the recipe exactly.
- Only some SIN entries wrong and many equal to the sentinel: the loop stops early (ECX must be compared with 1,024, which needs the imm32 form: `00 04 00 00`; an imm8 cannot hold it) or the store index is wrong (scale x4, not x1).
- `address 0x2FFF expected A5 got 00` (before CAMX) or `address 0x3510 ...` (the gap): a store is out of range, for example a CAMX loop that runs one too many times or an index scaled wrongly.
- A `C!` line after the call:

```
1. C! LINE: a CALL broke the register rules (ESP, direction flag or x87 stack)
   line received: C! 0009F000 00000046 00003FFF
   ESP after the call: 0009F000 (equal to BOOT's 0009F000)
   x87 stack: tag word 00003FFF means 1 value(s) left on the x87 register stack: a load (fld, fild, fldpi ...) without the matching store-and-pop (fstp, fistp ...)
   TESTRUN has restored ESP, cleared the direction flag and run fninit, so the run goes on.
```

  One `fldpi`, `fild` or other load has no matching pop. Count the x87 stack in the table above after each instruction.
- A `CRASH` line: an x87 instruction with a wrong ModR/M may fault (an invalid opcode, vector 6). The `X` line gives the address: the test tool names the line of `src/M06.hex`.

## 8. Pitfalls

- **x87 stack balance.** Every `fldpi` and `fild` is paid back by one `fmulp` and one `fistp`: at the end of every pass the stack must be empty. Never use `fst` or `fld` for convenience.
- **Operands in memory.** `fild`, `fidiv`, `fimul` read a *dword in memory*. Put i, 1,024 and 65,536 in the scratch block and use their addresses. A register cannot be loaded this way.
- **The same dword for i every time.** Store the new counter (ECX) to scratch dword 0 at the top of every pass, before `fild`.
- **Do not reorder the recipe.** The result is only proven exact for this order and these instructions.
- **Store size.** `fistp` stores a dword (32 bits): R-X87-FISTP-SIB is the dword form. Do not use the 16-bit or 64-bit forms.
- **Floor.** CAMX is floor of a positive number: unsigned `div` (EDX = 0 first). Subtract 65,536 after the divide, not before.
- **imm8 and imm32.** The numbers 1,024 (`00 04 00 00`), 320 (`40 01 00 00`) and 65,536 (`00 00 01 00`) do not fit a sign-extended imm8: use the imm32 forms (R-WARN-IMM8). 11 (the shift) and 5 fit.
- **EDX.** `div` writes EDX; set EDX = 0 inside the loop before each divide (the plan does).
- **No stack use.** The plan needs no push or pop.
- **EBP** is used only in the call sequences (the module has none).
- **Do not write outside the tables.** SIN is 1,024 dwords (up to 0x4FFF, just before M00's scratch block at 0x5000) and CAMX is 320 dwords (up to 0x34FF).

## 9. Not specified

- The scratch block 0x5180-0x51BF (the plan writes its first three dwords; leave them as you like).
- The x87 control word and status word after the call (only an empty stack is checked).
- Every general register and the flags on return.
