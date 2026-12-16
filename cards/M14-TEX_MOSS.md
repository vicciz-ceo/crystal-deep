# M14 TEX_MOSS: texture 4, the mossy stone wall

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M14.hex`.

## 1. Header

**What it is for.** Texture 4 is the mossy wall of the north-west part of the maze: the same stone and mortar pattern as texture 1, with irregular green moss patches. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it.

| Item | Value |
|---|---|
| Module | M14 TEX_MOSS (texture 4) |
| Wave | A |
| File | `src/M14.hex` (the coding sheet is `sheets/M14.md`) |
| Slot | 0x8E00-0x8EFF (the module's code starts at 0x8E00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 112 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_MOSS`: 0x5380-0x53BF (64 B), first dword bytes `80 53 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 4: 4,096 bytes at 0x34000-0x34FFF (`R-TBL-TEX4`, address bytes `00 40 03 00`), texel (u, v) at 0x34000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M14` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_MOSS-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_MOSS.FILL, slot +0) | 0x8E00 | `00 8E 00 00` | `BD 00 8E 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 4 (TEX4) | 0x34000-0x34FFF | `00 40 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x33FC0-0x33FFF | `C0 3F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x35000-0x3503F | `00 50 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5380-0x53BF | `80 53 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): unsigned, JB (`R-JB`).
- The two mortar tests end with an AND, which sets the zero flag: JE (`R-JE`).
- `cmp eax, 6` on t: t is 0 to 15 after the AND with 15, so unsigned JB (`R-JB`) is right (a signed JL would give the same answer).

## 4. Calls it makes

None. TEX_MOSS calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 4 moss: mortar as stone. Texel = mortar ? 9 : (((u × 3 + v × 5 + (u & v)) & 15) < 6 ? 112 + n : 18 + n).

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x34000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. Mortar, exactly as in stone: if (v & 15) = 0, or ((u + (v & 16)) & 31) = 0, the texel is 9.
   - b. Otherwise n = (u*7 + v*13 + ((u*v) >> 3)) & 7 (the common noise) and t = (u*3 + v*5 + (u & v)) & 15, where `u & v` is the bitwise AND of the two numbers.
   - c. If t < 6 the texel is a moss patch, 112 + n (112 to 119); otherwise it is bare rock, 18 + n (18 to 25).
3. After the 4,096th store the pointer is 0x35000 (texture base + 0x1000). Return. Nothing outside 0x34000-0x34FFF was written.

Colours are palette indices (hue x 32 + shade): 9 is the dark grey mortar and 18-25 the grey rock between the patches (hue 0, as in texture 1); 112-119 are the moss shades (hue 3, shades 16-23). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(4, u, v)`):

- (u=5, v=0): v & 15 = 0: mortar, texel = 9. Address 0x34000 + 0*64 + 5 = 0x34005, content 9 = 0x09.
- (u=5, v=1): v & 15 = 1; v & 16 = 0, (u + 0) & 31 = 5 (not mortar). n = 0. u*3 = 15, v*5 = 5, u & v = 1, sum = 21, & 15 = t = 5 (< 6): moss patch, texel = 112 + 0 = 112. Address 0x34000 + 1*64 + 5 = 0x34045, content 112 = 0x70.
- (u=9, v=5): v & 15 = 5; v & 16 = 0, (u + 0) & 31 = 9 (not mortar). n = 5. u*3 = 27, v*5 = 25, u & v = 1, sum = 53, & 15 = t = 5 (< 6): moss patch, texel = 112 + 5 = 117. Address 0x34000 + 5*64 + 9 = 0x34149, content 117 = 0x75.
- (u=37, v=35): v & 15 = 3; v & 16 = 0, (u + 0) & 31 = 5 (not mortar). n = 3. u*3 = 111, v*5 = 175, u & v = 33, sum = 319, & 15 = t = 15 (not < 6): rock, texel = 18 + 3 = 21. Address 0x34000 + 35*64 + 37 = 0x348E5, content 21 = 0x15.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
09 09 09 09 09 09 09 09 09 09 09 09 09 09 09 09 
09 16 15 14 71 70 19 18 18 75 74 15 14 13 12 77 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x34000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch; ESI = holds n (or the base) while EAX and ECX are reused. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M14.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, and how the plan uses each one. Every constant here is a one-byte immediate, so no 4-byte form is typed in this module.)

| What | Decimal | Hex | Used as | imm8 form safe? |
|---|---|---|---|---|
| mortar texel | 9 | 0x9 | imm8 (one byte) | yes |
| rock base | 18 | 0x12 | imm8 (one byte) | yes |
| moss base | 112 | 0x70 | imm8 (one byte) | yes |
| mask for v: rows | 15 | 0xF | imm8 (one byte) | yes |
| mask for v: course bit | 16 | 0x10 | imm8 (one byte) | yes |
| mask for the joint test | 31 | 0x1F | imm8 (one byte) | yes |
| noise: multiplier of u | 7 | 0x7 | imm8 (one byte) | yes |
| noise: multiplier of v | 13 | 0xD | imm8 (one byte) | yes |
| noise: shift | 3 | 0x3 | imm8 (one byte) | yes |
| noise: mask | 7 | 0x7 | imm8 (one byte) | yes |
| patch: multiplier of u | 3 | 0x3 | imm8 (one byte) | yes |
| patch: multiplier of v | 5 | 0x5 | imm8 (one byte) | yes |
| patch: mask | 15 | 0xF | imm8 (one byte) | yes |
| patch: threshold | 6 | 0x6 | imm8 (one byte) | yes |
| loop limit | 64 | 0x40 | imm8 (one byte) | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x34000 (the texture's first byte; address bytes 00 40 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX4) | R-TBL-TEX4 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov eax, edx | R-MOV-RR | 2 |
| +12 |  | and eax, 15 (v & 15) | R-AND-IMM8 | 3 |
| +15 |  | je MORTAR (forward; the AND set the zero flag) | R-JE | 2 |
| +17 |  | mov eax, edx | R-MOV-RR | 2 |
| +19 |  | and eax, 16 (v & 16) | R-AND-IMM8 | 3 |
| +22 |  | add eax, ebx (+ u) | R-ADD-RR | 2 |
| +24 |  | and eax, 31 | R-AND-IMM8 | 3 |
| +27 |  | je MORTAR (forward) | R-JE | 2 |
| +29 |  | mov eax, ebx (EAX = u) | R-MOV-RR | 2 |
| +31 |  | imul eax, eax, 7 (EAX = u*7) | R-IMUL3-8 | 3 |
| +34 |  | mov ecx, edx (ECX = v) | R-MOV-RR | 2 |
| +36 |  | imul ecx, ecx, 13 (ECX = v*13) | R-IMUL3-8 | 3 |
| +39 |  | add eax, ecx | R-ADD-RR | 2 |
| +41 |  | mov ecx, ebx (ECX = u) | R-MOV-RR | 2 |
| +43 |  | imul ecx, edx (ECX = u*v) | R-IMUL2 | 3 |
| +46 |  | shr ecx, 3 (ECX = (u*v) >> 3) | R-SHR-IMM | 3 |
| +49 |  | add eax, ecx | R-ADD-RR | 2 |
| +51 |  | and eax, 7 (EAX = n) | R-AND-IMM8 | 3 |
| +54 |  | mov esi, eax (ESI = n, kept while EAX and ECX are reused) | R-MOV-RR | 2 |
| +56 |  | mov eax, ebx | R-MOV-RR | 2 |
| +58 |  | imul eax, eax, 3 (u*3) | R-IMUL3-8 | 3 |
| +61 |  | mov ecx, edx | R-MOV-RR | 2 |
| +63 |  | imul ecx, ecx, 5 (v*5) | R-IMUL3-8 | 3 |
| +66 |  | add eax, ecx | R-ADD-RR | 2 |
| +68 |  | mov ecx, ebx | R-MOV-RR | 2 |
| +70 |  | and ecx, edx (u & v, bitwise) | R-AND-RR | 2 |
| +72 |  | add eax, ecx | R-ADD-RR | 2 |
| +74 |  | and eax, 15 (t) | R-AND-IMM8 | 3 |
| +77 |  | cmp eax, 6 | R-CMP-IMM8 | 3 |
| +80 |  | jb GREEN (forward; t < 6, unsigned) | R-JB | 2 |
| +82 |  | mov eax, esi (EAX = n) | R-MOV-RR | 2 |
| +84 |  | add eax, 18 (rock base) | R-ADD-IMM8 | 3 |
| +87 |  | jmp STORE (forward, over GREEN and MORTAR) | R-JMP-SHORT | 2 |
| +89 | **GREEN** | mov eax, esi | R-MOV-RR | 2 |
| +91 |  | add eax, 112 (moss base; 112 is below 128, so the imm8 form is safe) | R-ADD-IMM8 | 3 |
| +94 |  | jmp STORE (forward, over MORTAR) | R-JMP-SHORT | 2 |
| +96 | **MORTAR** | mov al, 9 | R-MOV-IMM8 | 2 |
| +98 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +99 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +100 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +103 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +105 |  | inc edx (v = v + 1) | R-INC | 1 |
| +106 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +109 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +111 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; mortar tests 19; noise 25; patch test 28; texel 16; loops 14; total about **112** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-AND-IMM8`, `R-JE`, `R-ADD-RR`, `R-IMUL3-8`, `R-IMUL2`, `R-SHR-IMM`, `R-AND-RR`, `R-CMP-IMM8`, `R-JB`, `R-ADD-IMM8`, `R-JMP-SHORT`, `R-MOV-IMM8`, `R-STOSB`, `R-INC`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX4`.

## 7. The test

`tools/test M14 --describe` prints (copied from the tool):

```
Test plan for M14 TEX_MOSS (test definition: tools/model/tests/m14.py)
  slot 0x8E00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M14 fills texture 4 (moss) exactly and writes nothing around it
      contains: M00, T01, M02, M14
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_MOSS
          2. CALL M14 TEX_MOSS (b=0x0, c=0x0) - TEX_MOSS
          3. DUMP 64 bytes at 0x33FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x34000 (first call: texture 4, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x35000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_MOSS again
          7. CALL M14 TEX_MOSS (b=0x0, c=0x0) - TEX_MOSS, second call
          8. DUMP 64 bytes at 0x33FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x34000 (second call: texture 4, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x35000 (second call: the 64 bytes after the texture are untouched)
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
M14 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 4, 64 rows of 64 texels)
   1680 of 4096 bytes at 0x34000 differ (command 4: DUMP 4096 bytes at 0x34000 (first call: texture 4, 64 rows of 64 texels))
   texture 4 texel (u=3, v=1) expected 14 got 72
   texture 4 texel (u=4, v=1) expected 71 got 13
   texture 4 texel (u=5, v=1) expected 70 got 12
   texture 4 texel (u=7, v=1) expected 18 got 76
   texture 4 texel (u=9, v=1) expected 75 got 17
   texture 4 texel (u=10, v=1) expected 74 got 16
   texture 4 texel (u=11, v=1) expected 15 got 73
   ...
```

The first wrong texel is (u=3, v=1): expected 0x14 (20 = 18 + 2, rock) got 0x72 (114 = 112 + 2, moss); the next one is the reverse: (u=4, v=1) expected 0x71 (moss) got 0x13 (rock). The patch test came out differently: for u = 3 and v = 1 the correct u & v is 1 (so t = 9 + 5 + 1 = 15 & 15 = 15, rock) but the module's value was 3 (u | v), giving t = 17 & 15 = 1, moss. The module used OR instead of AND in the patch test. The mortar lines are right everywhere; only the moss-or-rock choice is wrong.

The line `N of 4096 bytes at 0x34000 differ` says how many; texels are named `texture 4 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x35000 differ (command 5: DUMP 64 bytes at 0x35000 (first call: the 64 bytes after the texture are untouched))
   texture 5 texel (u=0, v=0) expected A5 got 09
   texture 5 texel (u=1, v=0) expected A5 got 09
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x33FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M14.hex`; compare with `tools/build ruler src/M14.hex`.

## 8. Pitfalls

- **`u & v` is a bitwise AND of the two registers** (`R-AND-RR`), not `u + v`, not `u * v`. (The report in the failure example comes from using OR.)
- **n is needed in both branches.** Compute it once and keep it in a register that the t computation does not touch (the plan uses ESI; EAX and ECX are reused for t). Do not keep it in EBP or ESP.
- **The mortar test is the stone one**, with the same masks 15, 16, 31 and the same value 9. The moss patches never overwrite mortar.
- **Two bases, 112 and 18.** Moss is 112 + n, rock is 18 + n. 112 is below 128, so the sign-extended imm8 form is safe here (`R-WARN-IMM8` does not bite).
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x35000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms sign-extend their immediate. No constant of this module is above 127, so the imm8 forms in the plan are safe; use them as the listing says and do not type a 4-byte immediate where the plan has a one-byte one.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x5380-0x53BF, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x5380-0x53BF).
