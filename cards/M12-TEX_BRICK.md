# M12 TEX_BRICK: texture 2, the red brick wall

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M12.hex`.

## 1. Header

**What it is for.** Texture 2 is the red-brown brick wall with grey mortar, shown for every map cell with value 2 (mostly in the north-east wing of the game maze). FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it.

| Item | Value |
|---|---|
| Module | M12 TEX_BRICK (texture 2) |
| Wave | A |
| File | `src/M12.hex` (the coding sheet is `sheets/M12.md`) |
| Slot | 0x8C00-0x8CFF (the module's code starts at 0x8C00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 75 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_BRICK`: 0x5300-0x533F (64 B), first dword bytes `00 53 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 2: 4,096 bytes at 0x32000-0x32FFF (`R-TBL-TEX2`, address bytes `00 20 03 00`), texel (u, v) at 0x32000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M12` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_BRICK-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_BRICK.FILL, slot +0) | 0x8C00 | `00 8C 00 00` | `BD 00 8C 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 2 (TEX2) | 0x32000-0x32FFF | `00 20 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x31FC0-0x31FFF | `C0 1F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x33000-0x3303F | `00 30 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5300-0x533F | `00 53 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): u and v run 0 to 64 and are never negative: unsigned, JB (`R-JB`).
- The two mortar tests end with an AND, which sets the zero flag from the result: JE (`R-JE`) jumps when the AND result is 0. No compare instruction is needed.

## 4. Calls it makes

None. TEX_BRICK calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 2 brick: mortar if (v & 7) = 0 or ((u + (v & 8)) & 15) = 0. Texel = mortar ? 12 : 48 + n.

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x32000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. If (v & 7) = 0 the texel is mortar, 12. (Rows 0, 8, 16, ... 56 are mortar all the way across.)
   - b. Otherwise let m = (u + (v & 8)) & 15. If m = 0 the texel is mortar, 12. (In rows with bit 3 of v clear that is u = 0, 16, 32, 48; in rows with bit 3 set it is u = 8, 24, 40, 56: the joints are shifted by half a brick on every other course.)
   - c. Otherwise n = (u*7 + v*13 + ((u*v) >> 3)) & 7 and the texel is 48 + n (a value from 48 to 55).
3. After the 4,096th store the pointer is 0x33000 (texture base + 0x1000). Return. Nothing outside 0x32000-0x32FFF was written.

Colours are palette indices (hue x 32 + shade): 12 is a mid-dark grey mortar (hue 0), 48-55 are the brick shades (hue 1, shades 16-23). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(2, u, v)`):

- (u=5, v=0): v & 7 = 0: mortar, texel = 12. Address 0x32000 + 0*64 + 5 = 0x32005, content 12 = 0x0C.
- (u=0, v=1): v & 7 = 1 (not 0); v & 8 = 0, u + 0 = 0, & 15 = 0 (zero): mortar, texel = 12. Address 0x32000 + 1*64 + 0 = 0x32040, content 12 = 0x0C.
- (u=8, v=9): v & 7 = 1 (not 0); v & 8 = 8, u + 8 = 16, & 15 = 0 (zero): mortar, texel = 12. Address 0x32000 + 9*64 + 8 = 0x32248, content 12 = 0x0C.
- (u=4, v=1): v & 7 = 1 (not 0); v & 8 = 0, u + 0 = 4, & 15 = 4 (not 0): not mortar. u*7 = 28, v*13 = 13, (u*v)>>3 = 0, sum = 41, n = 1; texel = 48 + 1 = 49. Address 0x32000 + 1*64 + 4 = 0x32044, content 49 = 0x31.
- (u=20, v=9): v & 7 = 1 (not 0); v & 8 = 8, u + 8 = 28, & 15 = 12 (not 0): not mortar. u*7 = 140, v*13 = 117, (u*v)>>3 = 22, sum = 279, n = 7; texel = 48 + 7 = 55. Address 0x32000 + 9*64 + 20 = 0x32254, content 55 = 0x37.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 0C 
0C 34 33 32 31 30 37 36 36 35 34 33 32 31 30 37 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x32000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M12.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, and how the plan uses each one. Every constant here is a one-byte immediate, so no 4-byte form is typed in this module.)

| What | Decimal | Hex | Used as | imm8 form safe? |
|---|---|---|---|---|
| mortar texel | 12 | 0xC | imm8 (one byte) | yes |
| brick base | 48 | 0x30 | imm8 (one byte) | yes |
| mask for v: rows | 7 | 0x7 | imm8 (one byte) | yes |
| mask for v: course bit | 8 | 0x8 | imm8 (one byte) | yes |
| mask for the joint test | 15 | 0xF | imm8 (one byte) | yes |
| noise: multiplier of u | 7 | 0x7 | imm8 (one byte) | yes |
| noise: multiplier of v | 13 | 0xD | imm8 (one byte) | yes |
| noise: shift | 3 | 0x3 | imm8 (one byte) | yes |
| noise: mask | 7 | 0x7 | imm8 (one byte) | yes |
| loop limit | 64 | 0x40 | imm8 (one byte) | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x32000 (the texture's first byte; address bytes 00 20 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX2) | R-TBL-TEX2 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov eax, edx | R-MOV-RR | 2 |
| +12 |  | and eax, 7 (v & 7) | R-AND-IMM8 | 3 |
| +15 |  | je MORTAR (forward) | R-JE | 2 |
| +17 |  | mov eax, edx | R-MOV-RR | 2 |
| +19 |  | and eax, 8 (v & 8) | R-AND-IMM8 | 3 |
| +22 |  | add eax, ebx (+ u) | R-ADD-RR | 2 |
| +24 |  | and eax, 15 | R-AND-IMM8 | 3 |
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
| +54 |  | add eax, 48 (brick base) | R-ADD-IMM8 | 3 |
| +57 |  | jmp STORE (forward, over the next line) | R-JMP-SHORT | 2 |
| +59 | **MORTAR** | mov al, 12 | R-MOV-IMM8 | 2 |
| +61 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +62 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +63 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +66 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +68 |  | inc edx (v = v + 1) | R-INC | 1 |
| +69 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +72 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +74 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; mortar tests 19; noise 25; texel 7; loops 14; total about **75** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-AND-IMM8`, `R-JE`, `R-ADD-RR`, `R-IMUL3-8`, `R-IMUL2`, `R-SHR-IMM`, `R-ADD-IMM8`, `R-JMP-SHORT`, `R-MOV-IMM8`, `R-STOSB`, `R-INC`, `R-CMP-IMM8`, `R-JB`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX2`.

## 7. The test

`tools/test M12 --describe` prints (copied from the tool):

```
Test plan for M12 TEX_BRICK (test definition: tools/model/tests/m12.py)
  slot 0x8C00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M12 fills texture 2 (brick) exactly and writes nothing around it
      contains: M00, T01, M02, M12
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_BRICK
          2. CALL M12 TEX_BRICK (b=0x0, c=0x0) - TEX_BRICK
          3. DUMP 64 bytes at 0x31FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x32000 (first call: texture 2, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x33000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_BRICK again
          7. CALL M12 TEX_BRICK (b=0x0, c=0x0) - TEX_BRICK, second call
          8. DUMP 64 bytes at 0x31FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x32000 (second call: texture 2, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x33000 (second call: the 64 bytes after the texture are untouched)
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
M12 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 2, 64 rows of 64 texels)
   2960 of 4096 bytes at 0x32000 differ (command 4: DUMP 4096 bytes at 0x32000 (first call: texture 2, 64 rows of 64 texels))
   texture 2 texel (u=8, v=1) expected 36 got 35
   texture 2 texel (u=9, v=1) expected 35 got 34
   texture 2 texel (u=10, v=1) expected 34 got 33
   texture 2 texel (u=11, v=1) expected 33 got 32
   texture 2 texel (u=12, v=1) expected 32 got 31
   texture 2 texel (u=13, v=1) expected 31 got 30
   texture 2 texel (u=14, v=1) expected 30 got 37
   ...
```

The first difference is texel (u=8, v=1): expected 0x36 (54 = 48 + 6) got 0x35 (53 = 48 + 5), and the next texels of the row are each one step lower in the 8-step pattern. For u = 8 the term (u*v) >> 3 is 1 (8*1 = 8, 8 >> 3 = 1) and the module did not add it; texels with u*v < 8 (such as u = 4 or u = 5 in row 1) are still right, which is why the first wrong texel is not at u = 0. The module computed n = (u*7 + v*13) & 7 and left out the `(u*v) >> 3` term. About 2,960 of 4,096 texels are wrong because the term is non-zero for most texels.

The line `N of 4096 bytes at 0x32000 differ` says how many; texels are named `texture 2 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x33000 differ (command 5: DUMP 64 bytes at 0x33000 (first call: the 64 bytes after the texture are untouched))
   texture 3 texel (u=0, v=0) expected A5 got 0C
   texture 3 texel (u=1, v=0) expected A5 got 0C
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x31FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M12.hex`; compare with `tools/build ruler src/M12.hex`.

## 8. Pitfalls

- **Smaller masks than stone.** Brick uses 7, 8 and 15 where stone uses 15, 16 and 31. A brick that is copied from stone's constants has 16 rows per course instead of 8.
- **The noise formula is the same as stone's** (`n = (u*7 + v*13 + ((u*v) >> 3)) & 7`); only the base (48) and the mortar value (12) differ. The `(u*v) >> 3` term is easy to forget (see the failure example).
- **Mortar is colour 12, brick is 48-55.** They are in different hues; do not add 48 to the mortar.
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x33000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms sign-extend their immediate. No constant of this module is above 127, so the imm8 forms in the plan are safe; use them as the listing says and do not type a 4-byte immediate where the plan has a one-byte one.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x5300-0x533F, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x5300-0x533F).
