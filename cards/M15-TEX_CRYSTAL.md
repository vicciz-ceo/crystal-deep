# M15 TEX_CRYSTAL: texture 5, the crystal-vein rock

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M15.hex`.

## 1. Header

**What it is for.** Texture 5 is the dark rock cut by bright diagonal crystal veins; it is shown for every map cell with value 5, the crystal blocks you mine. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it (and makes it glow by halving its fog level).

| Item | Value |
|---|---|
| Module | M15 TEX_CRYSTAL (texture 5) |
| Wave | A |
| File | `src/M15.hex` (the coding sheet is `sheets/M15.md`) |
| Slot | 0x8F00-0x8FFF (the module's code starts at 0x8F00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 87 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_CRYSTAL`: 0x53C0-0x53FF (64 B), first dword bytes `C0 53 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 5: 4,096 bytes at 0x35000-0x35FFF (`R-TBL-TEX5`, address bytes `00 50 03 00`), texel (u, v) at 0x35000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M15` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_CRYSTAL-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_CRYSTAL.FILL, slot +0) | 0x8F00 | `00 8F 00 00` | `BD 00 8F 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 5 (TEX5) | 0x35000-0x35FFF | `00 50 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x34FC0-0x34FFF | `C0 4F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x36000-0x3603F | `00 60 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x53C0-0x53FF | `C0 53 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): unsigned, JB (`R-JB`).
- `cmp eax, 6` and `cmp eax, 3` come AFTER `and eax, 31`, so the value compared is 0 to 31 and never negative: unsigned JB (`R-JB`). Do not compare u - v itself: it is negative for v > u.

## 4. Calls it makes

None. TEX_CRYSTAL calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 5 crystal: vein if ((u + v) & 31) < 6 or ((u − v) & 31) < 3. Texel = vein ? 152 + n : 14 + n.

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x35000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. A texel is on a vein if (u + v) & 31 < 6, or (u - v) & 31 < 3. (u - v is negative when v is larger; the AND with 31 turns it into 0 to 31 in two's complement: for example (3 - 5) & 31 = (-2) & 31 = 30.)
   - b. n = (u*7 + v*13 + ((u*v) >> 3)) & 7 (the common noise).
   - c. The texel is 152 + n on a vein (152 to 159), otherwise 14 + n (14 to 21).
3. After the 4,096th store the pointer is 0x36000 (texture base + 0x1000). Return. Nothing outside 0x35000-0x35FFF was written.

Colours are palette indices (hue x 32 + shade): 14-21 is the dark grey rock (hue 0, shades 14-21); 152-159 are the cyan vein shades (hue 4, shades 24-31). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(5, u, v)`):

- (u=0, v=0): (u + v) & 31 = 0 (< 6): vein. n = 0; texel = 152 + 0 = 152. Address 0x35000 + 0*64 + 0 = 0x35000, content 152 = 0x98.
- (u=5, v=4): (u + v) & 31 = 9 (not < 6); u - v = 1, & 31 = 1 (< 3): vein. n = 1; texel = 152 + 1 = 153. Address 0x35000 + 4*64 + 5 = 0x35105, content 153 = 0x99.
- (u=30, v=0): (u + v) & 31 = 30 (not < 6); u - v = 30, & 31 = 30 (not < 3): rock. n = 2; texel = 14 + 2 = 16. Address 0x35000 + 0*64 + 30 = 0x3501E, content 16 = 0x10.
- (u=7, v=4): (u + v) & 31 = 11 (not < 6); u - v = 3, & 31 = 3 (not < 3): rock. n = 0; texel = 14 + 0 = 14. Address 0x35000 + 4*64 + 7 = 0x35107, content 14 = 0x0E.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
98 9F 9E 9D 9C 9B 10 0F 0E 15 14 13 12 11 10 0F 
9D 9C 9B 9A 99 0E 15 14 14 13 12 11 10 0F 0E 15 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x35000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch; ESI = holds n (or the base) while EAX and ECX are reused. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M15.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, the 4 little-endian bytes when a 4-byte immediate is used)

| What | Decimal | Hex | 4-byte form (only if you use a 4-byte immediate) | imm8 form safe? |
|---|---|---|---|---|
| rock base | 14 | 0xE | 0E 00 00 00 | yes |
| vein base | 152 | 0x98 | 98 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| mask of the diagonal test | 31 | 0x1F | 1F 00 00 00 | yes |
| limit of the first diagonal | 6 | 0x6 | 06 00 00 00 | yes |
| limit of the second diagonal | 3 | 0x3 | 03 00 00 00 | yes |
| noise: multiplier of u | 7 | 0x7 | 07 00 00 00 | yes |
| noise: multiplier of v | 13 | 0xD | 0D 00 00 00 | yes |
| noise: shift | 3 | 0x3 | 03 00 00 00 | yes |
| noise: mask | 7 | 0x7 | 07 00 00 00 | yes |
| loop limit | 64 | 0x40 | 40 00 00 00 | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x35000 (the texture's first byte; address bytes 00 50 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX5) | R-TBL-TEX5 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov esi, 14 (ESI = base for rock; the 4 bytes of the constant are 0E 00 00 00) | R-MOV-IMM32 (register ESI = 6) | 5 |
| +15 |  | mov eax, ebx | R-MOV-RR | 2 |
| +17 |  | add eax, edx (u + v) | R-ADD-RR | 2 |
| +19 |  | and eax, 31 | R-AND-IMM8 | 3 |
| +22 |  | cmp eax, 6 | R-CMP-IMM8 | 3 |
| +25 |  | jb VEIN (forward; unsigned) | R-JB | 2 |
| +27 |  | mov eax, ebx | R-MOV-RR | 2 |
| +29 |  | sub eax, edx (u - v: may be negative) | R-SUB-RR | 2 |
| +31 |  | and eax, 31 (makes it 0..31 again) | R-AND-IMM8 | 3 |
| +34 |  | cmp eax, 3 | R-CMP-IMM8 | 3 |
| +37 |  | jb VEIN (forward; unsigned) | R-JB | 2 |
| +39 |  | jmp NOISE (forward, over the next line) | R-JMP-SHORT | 2 |
| +41 | **VEIN** | mov esi, 152 (ESI = base for a vein; the 4 bytes of the constant are 98 00 00 00) | R-MOV-IMM32 (register ESI = 6) | 5 |
| +46 | **NOISE** | mov eax, ebx (EAX = u) | R-MOV-RR | 2 |
| +48 |  | imul eax, eax, 7 (EAX = u*7) | R-IMUL3-8 | 3 |
| +51 |  | mov ecx, edx (ECX = v) | R-MOV-RR | 2 |
| +53 |  | imul ecx, ecx, 13 (ECX = v*13) | R-IMUL3-8 | 3 |
| +56 |  | add eax, ecx | R-ADD-RR | 2 |
| +58 |  | mov ecx, ebx (ECX = u) | R-MOV-RR | 2 |
| +60 |  | imul ecx, edx (ECX = u*v) | R-IMUL2 | 3 |
| +63 |  | shr ecx, 3 (ECX = (u*v) >> 3) | R-SHR-IMM | 3 |
| +66 |  | add eax, ecx | R-ADD-RR | 2 |
| +68 |  | and eax, 7 (EAX = n) | R-AND-IMM8 | 3 |
| +71 |  | add eax, esi (EAX = 14 + n or 152 + n; the value is below 256) | R-ADD-RR | 2 |
| +73 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +74 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +75 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +78 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +80 |  | inc edx (v = v + 1) | R-INC | 1 |
| +81 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +84 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +86 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; vein tests 36; noise 25; texel 2; loops 14; total about **87** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-ADD-RR`, `R-AND-IMM8`, `R-CMP-IMM8`, `R-JB`, `R-SUB-RR`, `R-JMP-SHORT`, `R-IMUL3-8`, `R-IMUL2`, `R-SHR-IMM`, `R-STOSB`, `R-INC`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX5`.

## 7. The test

`tools/test M15 --describe` prints (copied from the tool):

```
Test plan for M15 TEX_CRYSTAL (test definition: tools/model/tests/m15.py)
  slot 0x8F00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M15 fills texture 5 (crystal) exactly and writes nothing around it
      contains: M00, T01, M02, M15
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_CRYSTAL
          2. CALL M15 TEX_CRYSTAL (b=0x0, c=0x0) - TEX_CRYSTAL
          3. DUMP 64 bytes at 0x34FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x35000 (first call: texture 5, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x36000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_CRYSTAL again
          7. CALL M15 TEX_CRYSTAL (b=0x0, c=0x0) - TEX_CRYSTAL, second call
          8. DUMP 64 bytes at 0x34FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x35000 (second call: texture 5, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x36000 (second call: the 64 bytes after the texture are untouched)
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
M15 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 5, 64 rows of 64 texels)
   416 of 4096 bytes at 0x35000 differ (command 4: DUMP 4096 bytes at 0x35000 (first call: texture 5, 64 rows of 64 texels))
   texture 5 texel (u=30, v=0) expected 10 got 9A
   texture 5 texel (u=31, v=0) expected 0F got 99
   texture 5 texel (u=62, v=0) expected 10 got 9A
   texture 5 texel (u=63, v=0) expected 0F got 99
   texture 5 texel (u=4, v=2) expected 9F got 15
   texture 5 texel (u=36, v=2) expected 9F got 15
   texture 5 texel (u=4, v=3) expected 9C got 12
   ...
```

The first wrong texel is (u=30, v=0): expected 0x10 (16 = 14 + 2, rock) got 0x9A (154 = 152 + 2, vein). Row 0 has veins at u = 0..5 and 32..37 (where (u + v) & 31 < 6) and, for the second diagonal, at u = 0..2, 32..34. The module also marked u = 30, 31, 62 and 63 as veins: (v - u) & 31 is 2 or 1 there, which is what `(v - u) & 31 < 3` gives, while (u - v) & 31 is 30 or 31. The subtraction was the wrong way round, so the second set of diagonals runs the other way (mirrored left to right). 416 texels are wrong.

The line `N of 4096 bytes at 0x35000 differ` says how many; texels are named `texture 5 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x36000 differ (command 5: DUMP 64 bytes at 0x36000 (first call: the 64 bytes after the texture are untouched))
   texture 6 texel (u=0, v=0) expected A5 got 98
   texture 6 texel (u=1, v=0) expected A5 got 9F
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x34FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M15.hex`; compare with `tools/build ruler src/M15.hex`.

## 8. Pitfalls

- **u - v can be negative.** Do the AND with 31 first, then the compare. `and` with 31 on a negative number is correct (it takes the low five bits of the two's complement). A signed compare of u - v with 3 would call every negative value a vein.
- **Subtract in the right order.** `u - v`, not `v - u` (the failure example shows the mirrored veins that come from `v - u`).
- **152 is above 127.** `add eax, 152` with the imm8 form would add -104 (`R-WARN-IMM8`). Load it with the 4-byte form (`R-MOV-IMM32`) as the plan does, or use the AL form `R-ADD-AL-IMM` (a plain byte add).
- **The vein base and the rock base both need the noise.** Choose the base first (14 or 152), then add n to it; do not skip the noise for veins.
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x36000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms (the short ones, `R-WARN-IMM8`) sign-extend their immediate. Every constant of this module that is above 127 is marked in the table of section 6; use the 4-byte form or the AL form for those.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x53C0-0x53FF, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x53C0-0x53FF).
