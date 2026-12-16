# M11 TEX_STONE: texture 1, the grey stone wall

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M11.hex`.

## 1. Header

**What it is for.** Texture 1 is the grey stone with mortar lines laid like bricks in alternating rows; it is what every map cell with value 1 looks like, the most common wall in the maze. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it.

| Item | Value |
|---|---|
| Module | M11 TEX_STONE (texture 1) |
| Wave | A |
| File | `src/M11.hex` (the coding sheet is `sheets/M11.md`) |
| Slot | 0x8B00-0x8BFF (the module's code starts at 0x8B00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 75 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_STONE`: 0x52C0-0x52FF (64 B), first dword bytes `C0 52 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 1: 4,096 bytes at 0x31000-0x31FFF (`R-TBL-TEX1`, address bytes `00 10 03 00`), texel (u, v) at 0x31000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M11` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_STONE-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_STONE.FILL, slot +0) | 0x8B00 | `00 8B 00 00` | `BD 00 8B 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 1 (TEX1) | 0x31000-0x31FFF | `00 10 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x30FC0-0x30FFF | `C0 0F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x32000-0x3203F | `00 20 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x52C0-0x52FF | `C0 52 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): u and v run 0 to 64 and are never negative: unsigned, JB (`R-JB`).
- The two mortar tests end with an AND, which sets the zero flag from the result: JE (`R-JE`) jumps when the AND result is 0. No compare instruction is needed.

## 4. Calls it makes

None. TEX_STONE calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 1 stone: mortar if (v & 15) = 0 or ((u + (v & 16)) & 31) = 0. Texel = mortar ? 9 : 18 + n.

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x31000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest, so the texels are written in memory order), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. If (v & 15) = 0 the texel is mortar, 9. (Rows 0, 16, 32 and 48 are mortar all the way across.)
   - b. Otherwise let m = (u + (v & 16)) & 31. If m = 0 the texel is mortar, 9. (In rows with bit 4 of v clear that is u = 0 and u = 32; in rows with bit 4 set it is u = 16 and u = 48: the vertical joints are shifted by half a brick on every other course.)
   - c. Otherwise n = (u*7 + v*13 + ((u*v) >> 3)) & 7 and the texel is 18 + n (a value from 18 to 25).
3. After the 4,096th store the pointer is 0x32000 (texture base + 0x1000). Return. Nothing outside 0x31000-0x31FFF was written.

Colours are palette indices (hue x 32 + shade): 9 is a dark grey mortar line, 18-25 are the lighter grey stone shades (both hue 0, the UI grey). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(1, u, v)`):

- (u=5, v=0): v & 15 = 0: mortar, texel = 9. Address 0x31000 + 0*64 + 5 = 0x31005, content 9 = 0x09.
- (u=0, v=1): v & 15 = 1 (not 0); v & 16 = 0, u + 0 = 0, & 31 = 0 (zero): mortar, texel = 9. Address 0x31000 + 1*64 + 0 = 0x31040, content 9 = 0x09.
- (u=5, v=1): v & 15 = 1 (not 0); v & 16 = 0, u + 0 = 5, & 31 = 5 (not 0): not mortar. u*7 = 35, v*13 = 13, (u*v)>>3 = 0, sum = 48, n = 48 & 7 = 0; texel = 18 + 0 = 18. Address 0x31000 + 1*64 + 5 = 0x31045, content 18 = 0x12.
- (u=16, v=17): v & 15 = 1 (not 0); v & 16 = 16, u + 16 = 32, & 31 = 0 (zero): mortar, texel = 9. Address 0x31000 + 17*64 + 16 = 0x31450, content 9 = 0x09.
- (u=40, v=50): v & 15 = 2 (not 0); v & 16 = 16, u + 16 = 56, & 31 = 24 (not 0): not mortar. u*7 = 280, v*13 = 650, (u*v)>>3 = 250, sum = 1180, n = 1180 & 7 = 4; texel = 18 + 4 = 22. Address 0x31000 + 50*64 + 40 = 0x31CA8, content 22 = 0x16.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
09 09 09 09 09 09 09 09 09 09 09 09 09 09 09 09 
09 16 15 14 13 12 19 18 18 17 16 15 14 13 12 19 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x31000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M11.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, and how the plan uses each one. Every constant here is a one-byte immediate, so no 4-byte form is typed in this module.)

| What | Decimal | Hex | Used as | imm8 form safe? |
|---|---|---|---|---|
| mortar texel | 9 | 0x9 | imm8 (one byte) | yes |
| stone base | 18 | 0x12 | imm8 (one byte) | yes |
| mask for v: rows | 15 | 0xF | imm8 (one byte) | yes |
| mask for v: course bit | 16 | 0x10 | imm8 (one byte) | yes |
| mask for the joint test | 31 | 0x1F | imm8 (one byte) | yes |
| noise: multiplier of u | 7 | 0x7 | imm8 (one byte) | yes |
| noise: multiplier of v | 13 | 0xD | imm8 (one byte) | yes |
| noise: shift | 3 | 0x3 | imm8 (one byte) | yes |
| noise: mask | 7 | 0x7 | imm8 (one byte) | yes |
| loop limit | 64 | 0x40 | imm8 (one byte) | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x31000 (the texture's first byte; address bytes 00 10 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX1) | R-TBL-TEX1 (or R-MOV-IMM32, register EDI = 7) | 5 |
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
| +54 |  | add eax, 18 (stone base) | R-ADD-IMM8 | 3 |
| +57 |  | jmp STORE (forward, over the next line) | R-JMP-SHORT | 2 |
| +59 | **MORTAR** | mov al, 9 | R-MOV-IMM8 | 2 |
| +61 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +62 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +63 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +66 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +68 |  | inc edx (v = v + 1) | R-INC | 1 |
| +69 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +72 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +74 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; mortar tests 19; noise 25; texel 7; loops 14; total about **75** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-AND-IMM8`, `R-JE`, `R-ADD-RR`, `R-IMUL3-8`, `R-IMUL2`, `R-SHR-IMM`, `R-ADD-IMM8`, `R-JMP-SHORT`, `R-MOV-IMM8`, `R-STOSB`, `R-INC`, `R-CMP-IMM8`, `R-JB`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX1`.

## 7. The test

`tools/test M11 --describe` prints (copied from the tool):

```
Test plan for M11 TEX_STONE (test definition: tools/model/tests/m11.py)
  slot 0x8B00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M11 fills texture 1 (stone) exactly and writes nothing around it
      contains: M00, T01, M02, M11
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_STONE
          2. CALL M11 TEX_STONE (b=0x0, c=0x0) - TEX_STONE
          3. DUMP 64 bytes at 0x30FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x31000 (first call: texture 1, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x32000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_STONE again
          7. CALL M11 TEX_STONE (b=0x0, c=0x0) - TEX_STONE, second call
          8. DUMP 64 bytes at 0x30FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x31000 (second call: texture 1, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x32000 (second call: the 64 bytes after the texture are untouched)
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
M11 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 1, 64 rows of 64 texels)
   120 of 4096 bytes at 0x31000 differ (command 4: DUMP 4096 bytes at 0x31000 (first call: texture 1, 64 rows of 64 texels))
   texture 1 texel (u=0, v=17) expected 17 got 09
   texture 1 texel (u=16, v=17) expected 09 got 19
   texture 1 texel (u=32, v=17) expected 13 got 09
   texture 1 texel (u=48, v=17) expected 09 got 15
   texture 1 texel (u=0, v=18) expected 14 got 09
   texture 1 texel (u=16, v=18) expected 09 got 18
   texture 1 texel (u=32, v=18) expected 14 got 09
   ...
```

In the first rows of the report the module put mortar (09) at u = 0 and 32 in row 17 and stone at u = 16, 48: it applied the joint positions of row 1 to every row. The second mortar test left out the `v & 16` term: it computes `u & 31` instead of `(u + (v & 16)) & 31`. All 120 wrong texels lie in rows 17-31 and 49-63 (the rows with bit 4 of v set, except the mortar rows 16 and 48, which are right).

The line `N of 4096 bytes at 0x31000 differ` says how many; texels are named `texture 1 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x32000 differ (command 5: DUMP 64 bytes at 0x32000 (first call: the 64 bytes after the texture are untouched))
   texture 2 texel (u=0, v=0) expected A5 got 09
   texture 2 texel (u=1, v=0) expected A5 got 09
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x30FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M11.hex`; compare with `tools/build ruler src/M11.hex`.

## 8. Pitfalls

- **The `v & 16` term.** Test b uses `u + (v & 16)`, not `u`. Without the term all rows would have their joints at u = 0 and 32 (the report shows mortar where stone belongs and the reverse, from row 17 on: see the failure example).
- **Two different masks.** Test a masks v with 15 (the low four bits, `0x0F`), test b masks v with 16 (bit 4 only, `0x10`) and the sum with 31 (`0x1F`). Do not swap them or write `0xF0`.
- **Mortar needs no noise.** Compute the noise only on the not-mortar path, or compute it first and ignore it for mortar; either gives the same texels.
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x32000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms sign-extend their immediate. No constant of this module is above 127, so the imm8 forms in the plan are safe; use them as the listing says and do not type a 4-byte immediate where the plan has a one-byte one.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x52C0-0x52FF, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x52C0-0x52FF).
