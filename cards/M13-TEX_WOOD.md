# M13 TEX_WOOD: texture 3, the wooden planks

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M13.hex`.

## 1. Header

**What it is for.** Texture 3 is the wooden mine-shaft planking: vertical planks 16 texels wide, separated by dark gaps, shown for every map cell with value 3. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it.

| Item | Value |
|---|---|
| Module | M13 TEX_WOOD (texture 3) |
| Wave | A |
| File | `src/M13.hex` (the coding sheet is `sheets/M13.md`) |
| Slot | 0x8D00-0x8DFF (the module's code starts at 0x8D00) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 61 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_WOOD`: 0x5340-0x537F (64 B), first dword bytes `40 53 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 3: 4,096 bytes at 0x33000-0x33FFF (`R-TBL-TEX3`, address bytes `00 30 03 00`), texel (u, v) at 0x33000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M13` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_WOOD-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_WOOD.FILL, slot +0) | 0x8D00 | `00 8D 00 00` | `BD 00 8D 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 3 (TEX3) | 0x33000-0x33FFF | `00 30 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x32FC0-0x32FFF | `C0 2F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x34000-0x3403F | `00 40 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5340-0x537F | `40 53 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): u and v run 0 to 64 and are never negative: unsigned, JB (`R-JB`).
- The gap test is `and eax, 15` followed by JE (`R-JE`): the AND sets the zero flag. No other compare exists in this module.

## 4. Calls it makes

None. TEX_WOOD calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 3 wood: gap if (u & 15) = 0. Texel = gap ? 70 : 80 + (((u & 15) × 5 + (u >> 4) × 3 + (v >> 3)) & 7).

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x33000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. Let p = u & 15. If p = 0 the texel is a gap, 70. (Columns u = 0, 16, 32, 48, in every row.)
   - b. Otherwise q = p*5 + (u >> 4)*3 + (v >> 3), and the texel is 80 + (q & 7) (a value from 80 to 87). There is no noise term in wood; v only matters through v >> 3, so the texture changes every 8 rows.
3. After the 4,096th store the pointer is 0x34000 (texture base + 0x1000). Return. Nothing outside 0x33000-0x33FFF was written.

Colours are palette indices (hue x 32 + shade): 70 is the dark gap (hue 2, shade 6), 80-87 are the plank shades (hue 2, shades 16-23). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(3, u, v)`):

- (u=16, v=5): u & 15 = 0: gap, texel = 70. Address 0x33000 + 5*64 + 16 = 0x33150, content 70 = 0x46.
- (u=3, v=0): u & 15 = 3 (not 0); (u&15)*5 = 15, u>>4 = 0, *3 = 0, v>>3 = 0, sum = 15, & 7 = 7; texel = 80 + 7 = 87. Address 0x33000 + 0*64 + 3 = 0x33003, content 87 = 0x57.
- (u=17, v=9): u & 15 = 1 (not 0); (u&15)*5 = 5, u>>4 = 1, *3 = 3, v>>3 = 1, sum = 9, & 7 = 1; texel = 80 + 1 = 81. Address 0x33000 + 9*64 + 17 = 0x33251, content 81 = 0x51.
- (u=40, v=63): u & 15 = 8 (not 0); (u&15)*5 = 40, u>>4 = 2, *3 = 6, v>>3 = 7, sum = 53, & 7 = 5; texel = 80 + 5 = 85. Address 0x33000 + 63*64 + 40 = 0x33FE8, content 85 = 0x55.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
46 55 52 57 54 51 56 53 50 55 52 57 54 51 56 53 
46 55 52 57 54 51 56 53 50 55 52 57 54 51 56 53 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x33000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M13.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, and how the plan uses each one. Every constant here is a one-byte immediate, so no 4-byte form is typed in this module.)

| What | Decimal | Hex | Used as | imm8 form safe? |
|---|---|---|---|---|
| gap texel | 70 | 0x46 | imm8 (one byte) | yes |
| plank base | 80 | 0x50 | imm8 (one byte) | yes |
| mask for u: plank column | 15 | 0xF | imm8 (one byte) | yes |
| multiplier of u & 15 | 5 | 0x5 | imm8 (one byte) | yes |
| shift of u: plank number | 4 | 0x4 | imm8 (one byte) | yes |
| multiplier of u >> 4 | 3 | 0x3 | imm8 (one byte) | yes |
| shift of v: band | 3 | 0x3 | imm8 (one byte) | yes |
| final mask | 7 | 0x7 | imm8 (one byte) | yes |
| loop limit | 64 | 0x40 | imm8 (one byte) | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x33000 (the texture's first byte; address bytes 00 30 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX3) | R-TBL-TEX3 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov eax, ebx (EAX = u) | R-MOV-RR | 2 |
| +12 |  | and eax, 15 (u & 15) | R-AND-IMM8 | 3 |
| +15 |  | je GAP (forward) | R-JE | 2 |
| +17 |  | imul eax, eax, 5 ((u & 15) * 5) | R-IMUL3-8 | 3 |
| +20 |  | mov ecx, ebx | R-MOV-RR | 2 |
| +22 |  | shr ecx, 4 (u >> 4) | R-SHR-IMM | 3 |
| +25 |  | imul ecx, ecx, 3 ((u >> 4) * 3) | R-IMUL3-8 | 3 |
| +28 |  | add eax, ecx | R-ADD-RR | 2 |
| +30 |  | mov ecx, edx | R-MOV-RR | 2 |
| +32 |  | shr ecx, 3 (v >> 3) | R-SHR-IMM | 3 |
| +35 |  | add eax, ecx | R-ADD-RR | 2 |
| +37 |  | and eax, 7 | R-AND-IMM8 | 3 |
| +40 |  | add eax, 80 (plank base) | R-ADD-IMM8 | 3 |
| +43 |  | jmp STORE (forward, over the next line) | R-JMP-SHORT | 2 |
| +45 | **GAP** | mov al, 70 | R-MOV-IMM8 | 2 |
| +47 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +48 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +49 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +52 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +54 |  | inc edx (v = v + 1) | R-INC | 1 |
| +55 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +58 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +60 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; texel 37; loops 14; total about **61** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-AND-IMM8`, `R-JE`, `R-IMUL3-8`, `R-SHR-IMM`, `R-ADD-RR`, `R-ADD-IMM8`, `R-JMP-SHORT`, `R-MOV-IMM8`, `R-STOSB`, `R-INC`, `R-CMP-IMM8`, `R-JB`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX3`.

## 7. The test

`tools/test M13 --describe` prints (copied from the tool):

```
Test plan for M13 TEX_WOOD (test definition: tools/model/tests/m13.py)
  slot 0x8D00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M13 fills texture 3 (wood) exactly and writes nothing around it
      contains: M00, T01, M02, M13
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_WOOD
          2. CALL M13 TEX_WOOD (b=0x0, c=0x0) - TEX_WOOD
          3. DUMP 64 bytes at 0x32FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x33000 (first call: texture 3, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x34000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_WOOD again
          7. CALL M13 TEX_WOOD (b=0x0, c=0x0) - TEX_WOOD, second call
          8. DUMP 64 bytes at 0x32FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x33000 (second call: texture 3, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x34000 (second call: the 64 bytes after the texture are untouched)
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
M13 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 3, 64 rows of 64 texels)
   3392 of 4096 bytes at 0x33000 differ (command 4: DUMP 4096 bytes at 0x33000 (first call: texture 3, 64 rows of 64 texels))
   texture 3 texel (u=8, v=0) expected 50 got 53
   texture 3 texel (u=9, v=0) expected 55 got 50
   texture 3 texel (u=10, v=0) expected 52 got 55
   texture 3 texel (u=11, v=0) expected 57 got 52
   texture 3 texel (u=12, v=0) expected 54 got 57
   texture 3 texel (u=13, v=0) expected 51 got 54
   texture 3 texel (u=14, v=0) expected 56 got 51
   ...
```

The first wrong texel is (u=8, v=0): expected 0x50, got 0x53. For u = 0..7 the plank number u >> 4 and the number u >> 3 are both 0, so those texels are right; at u = 8 the module's `u >> 3` is 1 where `u >> 4` is 0, and the texels are shifted by 3 steps of the pattern. The module used `u >> 3` for the plank number instead of `u >> 4`. The gap column (u = 0, 16, ...) is right in every row, because the gap test does not use the shift.

The line `N of 4096 bytes at 0x33000 differ` says how many; texels are named `texture 3 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x34000 differ (command 5: DUMP 64 bytes at 0x34000 (first call: the 64 bytes after the texture are untouched))
   texture 4 texel (u=0, v=0) expected A5 got 46
   texture 4 texel (u=1, v=0) expected A5 got 55
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x32FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M13.hex`; compare with `tools/build ruler src/M13.hex`.

## 8. Pitfalls

- **Wood has no noise.** Do not add the common noise n: the texel is `80 + (q & 7)` with q built only from `u & 15`, `u >> 4` and `v >> 3`.
- **Two different shifts.** `u >> 4` (the plank number 0-3) and `v >> 3` (the band 0-7). Using `u >> 3` is the typical slip (see the failure example).
- **Mask before adding the base.** q can reach 15*5 + 3*3 + 7 = 91; take `& 7` first, then add 80.
- **EAX holds `u & 15` after the gap test.** The plan multiplies it by 5 straight away and takes `u` for the shift from EBX again (EBX still holds u: nothing in this module changes it except the loop's `inc`).
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x34000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms sign-extend their immediate. No constant of this module is above 127, so the imm8 forms in the plan are safe; use them as the listing says and do not type a 4-byte immediate where the plan has a one-byte one.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x5340-0x537F, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x5340-0x537F).
