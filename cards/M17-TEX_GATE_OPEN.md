# M17 TEX_GATE_OPEN: texture 7, the open gate

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M17.hex`.

## 1. Header

**What it is for.** Texture 7 is the open gate: glowing concentric squares around the centre of the texture, shown instead of texture 6 for the gate cell once all seven crystals are mined. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it (and makes it glow by halving its fog level).

| Item | Value |
|---|---|
| Module | M17 TEX_GATE_OPEN (texture 7) |
| Wave | A |
| File | `src/M17.hex` (the coding sheet is `sheets/M17.md`) |
| Slot | 0x9100-0x91FF (the module's code starts at 0x9100) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 55 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_GATE_OPEN`: 0x5440-0x547F (64 B), first dword bytes `40 54 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 7: 4,096 bytes at 0x37000-0x37FFF (`R-TBL-TEX7`, address bytes `00 70 03 00`), texel (u, v) at 0x37000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M17` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_GATE_OPEN-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_GATE_OPEN.FILL, slot +0) | 0x9100 | `00 91 00 00` | `BD 00 91 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 7 (TEX7) | 0x37000-0x37FFF | `00 70 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x36FC0-0x36FFF | `C0 6F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x38000-0x3803F | `00 80 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5440-0x547F | `40 54 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): unsigned, JB (`R-JB`).
- `sub eax, 32` then JNS (`R-JNS`): jump when the subtraction result is not negative (sign flag clear); this is the signed test for the sign of u - 32 (u is 0 to 63, so u - 32 is -32 to 31, which fits).
- `cmp eax, ecx` then JGE (`R-JGE`): both numbers are 0 to 32, so signed and unsigned give the same answer; JGE keeps the larger in EAX (the plan jumps over the `mov eax, ecx`).

## 4. Calls it makes

None. TEX_GATE_OPEN calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 7 open gate: d = max(|u − 32|, |v − 32|); texel = 184 + ((d >> 1) & 7).

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x37000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. du = |u - 32| and dv = |v - 32| (absolute values; u - 32 is negative for u < 32).
   - b. d = the larger of du and dv (a value from 0 to 32): the 'square distance' from the centre (32, 32).
   - c. The texel is 184 + ((d >> 1) & 7) (184 to 191). Because of the `& 7`, d = 16, 17, 32 give 184 again, not 192.
3. After the 4,096th store the pointer is 0x38000 (texture base + 0x1000). Return. Nothing outside 0x37000-0x37FFF was written.

Colours are palette indices (hue x 32 + shade): 184-191, the brightest shades (24-31) of the gate hue 5, in square rings two texels wide: d = 0 and 1 give 184, d = 14 and 15 give 191, then the ring pattern starts again at 184 for d = 16 and 17, and d = 32 gives 184. The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(7, u, v)`):

- (u=32, v=32): |u - 32| = 0, |v - 32| = 0, d = 0, d >> 1 = 0, & 7 = 0; texel = 184 + 0 = 184. Address 0x37000 + 32*64 + 32 = 0x37820, content 184 = 0xB8.
- (u=0, v=0): |u - 32| = 32, |v - 32| = 32, d = 32, d >> 1 = 16, & 7 = 0; texel = 184 + 0 = 184. Address 0x37000 + 0*64 + 0 = 0x37000, content 184 = 0xB8.
- (u=40, v=35): |u - 32| = 8, |v - 32| = 3, d = 8, d >> 1 = 4, & 7 = 4; texel = 184 + 4 = 188. Address 0x37000 + 35*64 + 40 = 0x378E8, content 188 = 0xBC.
- (u=10, v=30): |u - 32| = 22, |v - 32| = 2, d = 22, d >> 1 = 11, & 7 = 3; texel = 184 + 3 = 187. Address 0x37000 + 30*64 + 10 = 0x3778A, content 187 = 0xBB.
- (u=63, v=63): |u - 32| = 31, |v - 32| = 31, d = 31, d >> 1 = 15, & 7 = 7; texel = 184 + 7 = 191. Address 0x37000 + 63*64 + 63 = 0x37FFF, content 191 = 0xBF.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 B8 
B8 BF BF BF BF BF BF BF BF BF BF BF BF BF BF BF 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x37000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M17.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, the 4 little-endian bytes when a 4-byte immediate is used)

| What | Decimal | Hex | 4-byte form (only if you use a 4-byte immediate) | imm8 form safe? |
|---|---|---|---|---|
| centre | 32 | 0x20 | 20 00 00 00 | yes |
| gate base | 184 | 0xB8 | B8 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| final mask | 7 | 0x7 | 07 00 00 00 | yes |
| loop limit | 64 | 0x40 | 40 00 00 00 | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x37000 (the texture's first byte; address bytes 00 70 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX7) | R-TBL-TEX7 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov eax, ebx | R-MOV-RR | 2 |
| +12 |  | sub eax, 32 (u - 32) | R-SUB-IMM8 | 3 |
| +15 |  | jns P1 (forward; skip the neg when the result is not negative) | R-JNS | 2 |
| +17 |  | neg eax (EAX = abs(u - 32)) | R-NEG | 2 |
| +19 | **P1** | mov ecx, edx | R-MOV-RR | 2 |
| +21 |  | sub ecx, 32 (v - 32) | R-SUB-IMM8 | 3 |
| +24 |  | jns P2 (forward) | R-JNS | 2 |
| +26 |  | neg ecx (ECX = abs(v - 32)) | R-NEG | 2 |
| +28 | **P2** | cmp eax, ecx | R-CMP-RR | 2 |
| +30 |  | jge P3 (forward; both are 0..32, so signed or unsigned is the same) | R-JGE | 2 |
| +32 |  | mov eax, ecx (EAX = d, the larger) | R-MOV-RR | 2 |
| +34 | **P3** | shr eax, 1 (d >> 1) | R-SHR-1 | 2 |
| +36 |  | and eax, 7 | R-AND-IMM8 | 3 |
| +39 |  | add al, 184 (plain byte add) | R-ADD-AL-IMM | 2 |
| +41 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +42 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +43 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +46 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +48 |  | inc edx (v = v + 1) | R-INC | 1 |
| +49 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +52 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +54 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; distance 24; texel 7; loops 14; total about **55** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-SUB-IMM8`, `R-JNS`, `R-NEG`, `R-CMP-RR`, `R-JGE`, `R-SHR-1`, `R-AND-IMM8`, `R-ADD-AL-IMM`, `R-STOSB`, `R-INC`, `R-CMP-IMM8`, `R-JB`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX7`.

## 7. The test

`tools/test M17 --describe` prints (copied from the tool):

```
Test plan for M17 TEX_GATE_OPEN (test definition: tools/model/tests/m17.py)
  slot 0x9100, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M17 fills texture 7 (open gate) exactly and writes nothing around it
      contains: M00, T01, M02, M17
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_GATE_OPEN
          2. CALL M17 TEX_GATE_OPEN (b=0x0, c=0x0) - TEX_GATE_OPEN
          3. DUMP 64 bytes at 0x36FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x37000 (first call: texture 7, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x38000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_GATE_OPEN again
          7. CALL M17 TEX_GATE_OPEN (b=0x0, c=0x0) - TEX_GATE_OPEN, second call
          8. DUMP 64 bytes at 0x36FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x37000 (second call: texture 7, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x38000 (second call: the 64 bytes after the texture are untouched)
          11. END
          plus 1 set-up command (FILL)
      compared with the model: the serial text of every command in order
        6 DUMP(s), byte for byte (8448 bytes), differences named by global, table cell or address
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        speaker: no sound events are expected after BOOT's P
```

In words: the test spoils the texture and 64 bytes on each side with `A5`, calls FILL, then dumps the 64 bytes before, the 4,096 bytes of the texture, and the 64 bytes after; it then spoils everything with `00`, calls FILL again, and dumps the same three areas. Every byte is compared with the model's texture (written from DESIGN.md, never from your code). Guard bytes must still be `A5` (first call) or `00` (second call). Values in reports are printed in **hex**: texel 18 is `12`.

**How to read a failure.** A realistic report (a module that forgot something in the formula; excerpt, the same finding follows for the second call):

```
M17 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 7, 64 rows of 64 texels)
   3135 of 4096 bytes at 0x37000 differ (command 4: DUMP 4096 bytes at 0x37000 (first call: texture 7, 64 rows of 64 texels))
   texture 7 texel (u=0, v=0) expected B8 got C8
   texture 7 texel (u=1, v=0) expected B8 got C8
   texture 7 texel (u=2, v=0) expected B8 got C8
   texture 7 texel (u=3, v=0) expected B8 got C8
   texture 7 texel (u=4, v=0) expected B8 got C8
   texture 7 texel (u=5, v=0) expected B8 got C8
   texture 7 texel (u=6, v=0) expected B8 got C8
   ...
```

The first wrong texel is (u=0, v=0): expected 0xB8 (184) got 0xC8 (200). There d = 32, d >> 1 = 16, and the module added 16 instead of 16 & 7 = 0: it left out the `& 7`. Every texel with d >= 16 is wrong (3,135 of 4,096 differ: those with d from 16 to 32); the rings with d = 0..15 are right.

The line `N of 4096 bytes at 0x37000 differ` says how many; texels are named `texture 7 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x38000 differ (command 5: DUMP 64 bytes at 0x38000 (first call: the 64 bytes after the texture are untouched))
   address 0x38000 expected A5 A5 got B8 B8
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x36FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M17.hex`; compare with `tools/build ruler src/M17.hex`.

## 8. Pitfalls

- **Absolute value.** `neg` only when the value is negative: the plan subtracts 32, jumps over the `neg` when the sign flag is clear (JNS), and negates otherwise. Do not negate unconditionally and do not use JS where JNS is meant.
- **d can be 32.** u = 0 gives |u - 32| = 32, and 32 >> 1 = 16; `(d >> 1) & 7` is 0 there (184), not 16 (200). The mask is part of the formula (the failure example shows the result of forgetting it).
- **The centre is 32, not 31.5.** The texel (32, 32) has d = 0 and the whole row v = 32 and column u = 32 are no special case.
- **184 is above 127.** Add it with the AL form (`R-ADD-AL-IMM`: a plain byte add, the value in AL is at most 7 so nothing carries) or a 4-byte immediate, never the imm8 form (`R-WARN-IMM8`).
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x38000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms (the short ones, `R-WARN-IMM8`) sign-extend their immediate. Every constant of this module that is above 127 is marked in the table of section 6; use the 4-byte form or the AL form for those.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x5440-0x547F, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x5440-0x547F).
