# M16 TEX_GATE: texture 6, the sealed gate

Card for the module agent. Read `cards/HOW-TO-WORK.md` first (how you work), then this card, then the parts of `cards/REFERENCE.md` it names. Your file is `src/M16.hex`.

## 1. Header

**What it is for.** Texture 6 is the sealed purple gate: a dark frame band along the top and bottom and vertical bars with planks between them. It is shown for the map cell with value 6 while GATE_OPEN is 0. FILL computes its 4,096 texels once at start-up (MAIN calls it after SHADE), and COLUMN_DRAW then reads one texel column per screen column from it.

| Item | Value |
|---|---|
| Module | M16 TEX_GATE (texture 6) |
| Wave | A |
| File | `src/M16.hex` (the coding sheet is `sheets/M16.md`) |
| Slot | 0x9000-0x90FF (the module's code starts at 0x9000) |
| Size limit | 256 bytes (the build tool fills the unused rest of the slot with `CC`; do not type those). This module needs about 90 bytes (section 6), so there is room to spare. |
| Scratch block | `R-SCR-TEX_GATE`: 0x5400-0x543F (64 B), first dword bytes `00 54 00 00`. This module needs no scratch memory: it never calls anything and keeps every value in registers. |
| Output | texture 6: 4,096 bytes at 0x36000-0x36FFF (`R-TBL-TEX6`, address bytes `00 60 03 00`), texel (u, v) at 0x36000 + v x 64 + u |
| Must have passed first | M00, T01, M02 (the test image holds them; nothing else) |
| Test | `tools/test M16` |

## 2. Entries

One entry, no stub table (`R-CONV-STUB`: a one-entry module starts its code at the first byte of its slot).

| Entry | Address | Address bytes | CALL bytes (`R-ENT-TEX_GATE-FILL`) | Registers it takes |
|---|---|---|---|---|
| FILL (TEX_GATE.FILL, slot +0) | 0x9000 | `00 90 00 00` | `BD 00 90 00 00 FF D5` | none |

Nothing is passed in. The test calls FILL with EAX, EBX, ECX, EDX, ESI and EDI all 0; MAIN will call it with whatever the registers hold. **Set up every register you use yourself.** Return with `ret` (`R-RET`). Any register except ESP may hold anything on return (`R-CONV-REGS`); the direction flag must be clear and the x87 stack empty on return (`R-CONV-FLAGS`; this module uses no x87 instruction).

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range of values | What this module does with it |
|---|---|---|---|---|---|---|
| texture 6 (TEX6) | 0x36000-0x36FFF | `00 60 03 00` | 4,096 bytes | unsigned bytes | see section 5 | **written**: every one of the 4,096 bytes, exactly once |
| the 64 bytes before the texture | 0x35FC0-0x35FFF | `C0 5F 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| the 64 bytes after the texture | 0x37000-0x3703F | `00 70 03 00` | 64 bytes | - | - | left unchanged (the test checks them) |
| every global (0x1000-0x109C), KEYS, MAP, SIN, CAMX, SHADE, BACKBUF, LEVEL | - | - | - | - | - | not read, not written |
| this module's scratch block | 0x5400-0x543F | `00 54 00 00` | 64 bytes | - | - | not needed; if you use it, it is never compared |

The module reads no global and no table: its output depends on nothing but u and v.

**Jump conditions that apply to this module's compares** (JB/JAE are the unsigned jumps, JL/JGE/JG/JLE the signed ones):

- `cmp ebx, 64` and `cmp edx, 64` (the loops): unsigned, JB (`R-JB`).
- `cmp edx, 6`: v is 0 to 63, never negative: JB (`R-JB`) for v < 6. `cmp edx, 58`: JAE (`R-JAE`) for v >= 58 (the opposite of JB; mind that it is 'above or equal', not 'above').
- `cmp ecx, 3` on u & 7 (0 to 7): JB (`R-JB`).

## 4. Calls it makes

None. TEX_GATE calls no other module (DESIGN.md section 9, table of calls and test-time needs), so there are no CALL bytes in this module, no register has to survive a call, and nothing needs saving. If you push a register anyway, pop it before `ret` (the test reports a `C!` line if ESP differs after the call).

## 5. What it does

DESIGN.md section 9, quoted verbatim (the common texture paragraph and this texture's line):

> **Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
>
> - 6 sealed gate: texel = (v < 6 or v ≥ 58) ? 180 + (n & 3) : ((u & 7) < 3 ? 184 + (n & 3) : 176 + (v & 3)).

In words, as numbered steps. In this card `n` is the noise value of the formula, **not** the texture number; `u` is the column, `v` the row (both 0 to 63), and `>>` is a logical shift right, `&` a bitwise AND.

1. Set the write pointer to the texture's first byte, 0x36000, and v = 0.
2. For every row v = 0 to 63, and in each row every column u = 0 to 63 (u changes fastest), compute one texel and store it at the write pointer, then add 1 to the pointer:
   - a. n = (u*7 + v*13 + ((u*v) >> 3)) & 7 (the common noise); only its low two bits, n & 3, are used (n & 3 is the same as taking the AND with 3 instead of 7 at the end of the noise).
   - b. If v < 6 or v >= 58 (the top six rows and the bottom six rows) the texel is 180 + (n & 3) (180 to 183).
   - c. Otherwise, if (u & 7) < 3 (the left three texels of every group of 8 columns: a bar) the texel is 184 + (n & 3) (184 to 187).
   - d. Otherwise the texel is 176 + (v & 3) (176 to 179): the planks between the bars have no noise, just a four-row stripe.
3. After the 4,096th store the pointer is 0x37000 (texture base + 0x1000). Return. Nothing outside 0x36000-0x36FFF was written.

Colours are palette indices (hue x 32 + shade): all of them are hue 5 (the gate hue): 180-183 the frame bands (shades 20-23), 184-187 the bars (shades 24-27), 176-179 the planks between the bars (shades 16-19). The module only chooses indices; PALETTE decides what they look like.

**Worked example** (every number below was computed with the workshop's model; the texel is checked against the model's `texel(6, u, v)`):

- (u=5, v=0): n = 3, n & 3 = 3. v = 0 is in the top or bottom band (v < 6 or v >= 58): texel = 180 + 3 = 183. Address 0x36000 + 0*64 + 5 = 0x36005, content 183 = 0xB7.
- (u=0, v=58): n = 2, n & 3 = 2. v = 58 is in the top or bottom band (v < 6 or v >= 58): texel = 180 + 2 = 182. Address 0x36000 + 58*64 + 0 = 0x36E80, content 182 = 0xB6.
- (u=2, v=6): n = 5, n & 3 = 1. v = 6 is between the bands; u & 7 = 2 (< 3): bar, texel = 184 + 1 = 185. Address 0x36000 + 6*64 + 2 = 0x36182, content 185 = 0xB9.
- (u=4, v=10): v = 10 is between the bands; u & 7 = 4 (not < 3): plank, texel = 176 + (v & 3) = 176 + 2 = 178. Address 0x36000 + 10*64 + 4 = 0x36284, content 178 = 0xB2.

The test's dump prints 16 texels per line, in hex. The first two lines of the dump of this texture (row 0, texels u = 0..15; row 1, texels u = 0..15) are:

```
B4 B7 B6 B5 B4 B7 B6 B5 B4 B7 B6 B5 B4 B7 B6 B5 
B5 B4 B7 B6 B5 B4 B7 B6 B6 B5 B4 B7 B6 B5 B4 B7 
```

## 6. A suggested plan

Two nested counted loops, rows outside and columns inside, so that the texels are produced in memory order and one `stosb` (`R-STOSB`) per texel stores them. This is a suggestion; any code that writes the right 4,096 bytes passes. The listing names each instruction in words with the card id to look the bytes up under; you type the bytes yourself, following `cards/REFERENCE.md`.

**Registers.** EDI = write pointer (starts at 0x36000, advanced by `stosb`); EDX = v (row); EBX = u (column); EAX = the texel being built (AL is what `stosb` stores); ECX = scratch; ESI = holds n (or the base) while EAX and ECX are reused. ESP is never touched; EBP is not used (there are no calls). No push, no pop, no scratch block.

**Loop idiom.** Counted loops with `inc`, `cmp` and a backward `JB`: u and v are needed as values in the formulas, so count up, not down. The inner loop's `jb` goes back to the label COL, the outer loop's to ROW (the line that clears u).

**Order of the code.** (1) set-up, (2) ROW and COL, the texel code leaving the texel in AL (EAX), the special case placed *after* the normal case, (3) the store and the loop control at the end. The only forward jumps are the ones inside the texel code (distances under 90 bytes, so every rel8 fits); the two loop jumps are backward. Recipe for a forward jump: type it as `<opcode> 00`, finish the module, run `tools/build ruler src/M16.hex`, then rel8 = (address of the target line) - (address of the line after the jump) (`R-JREL`, `R-JTAB`, `R-JEX`) and put it in. Re-do every rel8 after any edit that changes a size.

**Constants.** (decimal, hex, the 4 little-endian bytes when a 4-byte immediate is used)

| What | Decimal | Hex | 4-byte form (only if you use a 4-byte immediate) | imm8 form safe? |
|---|---|---|---|---|
| top band: v below | 6 | 0x6 | 06 00 00 00 | yes |
| bottom band: v from | 58 | 0x3A | 3A 00 00 00 | yes |
| band base | 180 | 0xB4 | B4 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| bar base | 184 | 0xB8 | B8 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| plank base | 176 | 0xB0 | B0 00 00 00 | NO: above 127, see R-WARN-IMM8 |
| bar test: mask of u | 7 | 0x7 | 07 00 00 00 | yes |
| bar test: limit | 3 | 0x3 | 03 00 00 00 | yes |
| mask of n and of v | 3 | 0x3 | 03 00 00 00 | yes |
| noise: multiplier of u | 7 | 0x7 | 07 00 00 00 | yes |
| noise: multiplier of v | 13 | 0xD | 0D 00 00 00 | yes |
| noise: shift | 3 | 0x3 | 03 00 00 00 | yes |
| noise: mask | 7 | 0x7 | 07 00 00 00 | yes |
| loop limit | 64 | 0x40 | 40 00 00 00 | yes |

**The listing.** Sizes are the card writer's estimate of each form's length; the ruler shows the real values. Offsets are from the slot start, cumulative.

| Offset | Label | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| +0 |  | cld (the direction flag is clear on entry; this only makes sure) | R-CLD | 1 |
| +1 |  | mov edi, 0x36000 (the texture's first byte; address bytes 00 60 03 00; ready-made bytes: the "mov edi,addr" column of R-TBL-TEX6) | R-TBL-TEX6 (or R-MOV-IMM32, register EDI = 7) | 5 |
| +6 |  | xor edx, edx (v = 0) | R-XOR-RR | 2 |
| +8 | **ROW** | xor ebx, ebx (u = 0) | R-XOR-RR | 2 |
| +10 | **COL** | mov eax, ebx (EAX = u) | R-MOV-RR | 2 |
| +12 |  | imul eax, eax, 7 (EAX = u*7) | R-IMUL3-8 | 3 |
| +15 |  | mov ecx, edx (ECX = v) | R-MOV-RR | 2 |
| +17 |  | imul ecx, ecx, 13 (ECX = v*13) | R-IMUL3-8 | 3 |
| +20 |  | add eax, ecx | R-ADD-RR | 2 |
| +22 |  | mov ecx, ebx (ECX = u) | R-MOV-RR | 2 |
| +24 |  | imul ecx, edx (ECX = u*v) | R-IMUL2 | 3 |
| +27 |  | shr ecx, 3 (ECX = (u*v) >> 3) | R-SHR-IMM | 3 |
| +30 |  | add eax, ecx | R-ADD-RR | 2 |
| +32 |  | and eax, 3 (the low two bits of n) (EAX = n) | R-AND-IMM8 | 3 |
| +35 |  | mov esi, eax (ESI = n & 3) | R-MOV-RR | 2 |
| +37 |  | cmp edx, 6 | R-CMP-IMM8 | 3 |
| +40 |  | jb EDGE (forward; v < 6, unsigned) | R-JB | 2 |
| +42 |  | cmp edx, 58 | R-CMP-IMM8 | 3 |
| +45 |  | jae EDGE (forward; v >= 58, unsigned) | R-JAE | 2 |
| +47 |  | mov ecx, ebx | R-MOV-RR | 2 |
| +49 |  | and ecx, 7 (u & 7) | R-AND-IMM8 | 3 |
| +52 |  | cmp ecx, 3 | R-CMP-IMM8 | 3 |
| +55 |  | jb BAR (forward; u & 7 < 3) | R-JB | 2 |
| +57 |  | mov eax, edx | R-MOV-RR | 2 |
| +59 |  | and eax, 3 (v & 3) | R-AND-IMM8 | 3 |
| +62 |  | add al, 176 (plain byte add: the imm8 of add al is not sign-extended) | R-ADD-AL-IMM | 2 |
| +64 |  | jmp STORE (forward, over BAR and EDGE) | R-JMP-SHORT | 2 |
| +66 | **BAR** | mov eax, esi | R-MOV-RR | 2 |
| +68 |  | add al, 184 | R-ADD-AL-IMM | 2 |
| +70 |  | jmp STORE (forward, over EDGE) | R-JMP-SHORT | 2 |
| +72 | **EDGE** | mov eax, esi | R-MOV-RR | 2 |
| +74 |  | add al, 180 | R-ADD-AL-IMM | 2 |
| +76 | **STORE** | stosb (store AL at [EDI], EDI = EDI + 1) | R-STOSB | 1 |
| +77 |  | inc ebx (u = u + 1) | R-INC | 1 |
| +78 |  | cmp ebx, 64 | R-CMP-IMM8 | 3 |
| +81 |  | jb COL (backward: more columns in this row) | R-JB | 2 |
| +83 |  | inc edx (v = v + 1) | R-INC | 1 |
| +84 |  | cmp edx, 64 | R-CMP-IMM8 | 3 |
| +87 |  | jb ROW (backward: more rows) | R-JB | 2 |
| +89 |  | ret | R-RET | 1 |

**Byte budget.** set-up 10; noise 25; bands 22; texel 19; loops 14; total about **90** of 256 bytes.

**Card ids you will need:** `R-CLD`, `R-MOV-IMM32`, `R-XOR-RR`, `R-MOV-RR`, `R-IMUL3-8`, `R-ADD-RR`, `R-IMUL2`, `R-SHR-IMM`, `R-AND-IMM8`, `R-CMP-IMM8`, `R-JB`, `R-JAE`, `R-ADD-AL-IMM`, `R-JMP-SHORT`, `R-STOSB`, `R-INC`, `R-RET`. For the rules: `R-USE-LE`, `R-WARN-IMM8`, `R-WARN-DIR`, `R-JREL`, `R-JTAB`, `R-JEX`, `R-CONV-REGS`, `R-CONV-FLAGS`; for the address bytes: `R-TBL-TEX6`.

## 7. The test

`tools/test M16 --describe` prints (copied from the tool):

```
Test plan for M16 TEX_GATE (test definition: tools/model/tests/m16.py)
  slot 0x9000, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'texture': M16 fills texture 6 (sealed gate) exactly and writes nothing around it
      contains: M00, T01, M02, M16
      commands: 11 of at most 320 (END included)
      - area spoiled with 0xA5, then TEX_GATE
          2. CALL M16 TEX_GATE (b=0x0, c=0x0) - TEX_GATE
          3. DUMP 64 bytes at 0x35FC0 (first call: the 64 bytes before the texture are untouched)
          4. DUMP 4096 bytes at 0x36000 (first call: texture 6, 64 rows of 64 texels)
          5. DUMP 64 bytes at 0x37000 (first call: the 64 bytes after the texture are untouched)
          plus 1 set-up command (FILL)
      - area spoiled with 0x00, then TEX_GATE again
          7. CALL M16 TEX_GATE (b=0x0, c=0x0) - TEX_GATE, second call
          8. DUMP 64 bytes at 0x35FC0 (second call: the 64 bytes before the texture are untouched)
          9. DUMP 4096 bytes at 0x36000 (second call: texture 6, 64 rows of 64 texels)
          10. DUMP 64 bytes at 0x37000 (second call: the 64 bytes after the texture are untouched)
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
M16 / image 'texture': FAIL
  checked: BOOT's breadcrumbs BDFVP; 8 output piece(s), 4 DUMP(s) byte for byte; speaker events in 1 interval(s)
1. DUMP DIFFERS (first call: texture 6, 64 rows of 64 texels)
   64 of 4096 bytes at 0x36000 differ (command 4: DUMP 4096 bytes at 0x36000 (first call: texture 6, 64 rows of 64 texels))
   texture 6 texel (u=0, v=58) expected B6 got BA
   texture 6 texel (u=1, v=58) expected B4 got B8
   texture 6 texel (u=2, v=58) expected B6 got BA
   texture 6 texel (u=3, v=58) expected B4 got B2
   texture 6 texel (u=4, v=58) expected B7 got B2
   texture 6 texel (u=5, v=58) expected B5 got B2
   texture 6 texel (u=6, v=58) expected B7 got B2
   ...
```

All 64 wrong texels are in one row, v = 58 (the first row of the bottom band): expected 0xB6, 0xB4 (182, 180: band, 180 + (n & 3)) got 0xBA, 0xB8 (186, 184: bar, 184 + (n & 3)) for u & 7 < 3, and the plank stripe (0xB2 at u = 3) for the others. The module tested `v > 58` where the design says `v >= 58`, so row 58 was drawn as ordinary gate instead of as part of the band.

The line `N of 4096 bytes at 0x36000 differ` says how many; texels are named `texture 6 texel (u=.., v=..) expected XX got YY` with the model's value first. Read the first few: the pattern of (u, v) shows which part of the formula is wrong (all texels of some rows or columns, texels from a certain u on, one single row). Other reports you may get:

- A write past the end of the texture (a loop that runs once too often, or a pointer that starts too high). The values after `got` are what a 65th row would write (the first two texels of row 64 of this texture), so yours may differ if the fault is another one:

```
1. DUMP DIFFERS (first call: the 64 bytes after the texture are untouched)
   2 of 64 bytes at 0x37000 differ (command 5: DUMP 64 bytes at 0x37000 (first call: the 64 bytes after the texture are untouched))
   texture 7 texel (u=0, v=0) expected A5 got B4
   texture 7 texel (u=1, v=0) expected A5 got B7
```

  The first call's dump of the 64 bytes after the texture must be all `A5`. (Before the texture: the dump of the 64 bytes at 0x35FC0.)
- A texel never written shows as `A5` (first call) or `00` (second call) in its place, and the report names its (u, v).
- `C! 0009EFF8 ...` (ESP, flags, tag word): after the call ESP is not 0x9F000 (a push without its pop, or an extra pop), or the direction flag is set. The report explains each part in words.
- A `CRASH` report with an address inside this module's slot: the CPU ran off the end of the code (a missing `ret`) or a rel8 is wrong. The report names the offset from the slot start and the line of `src/M16.hex`; compare with `tools/build ruler src/M16.hex`.

## 8. Pitfalls

- **v >= 58, not v > 58.** Row 58 belongs to the bottom band (the failure example shows the row that goes wrong with `>`). JAE jumps for v = 58, JA does not.
- **Only two bits of the noise.** n & 3, not n. The plank texels (176 + (v & 3)) use v & 3, not the noise.
- **Everything is above 127.** 176, 180 and 184 do not fit the sign-extended imm8 form (`R-WARN-IMM8`). Use the AL form (`R-ADD-AL-IMM`, a plain byte add; the value in AL is at most 3 so nothing carries) or a 4-byte immediate.
- **Keep n & 3 across the tests** (the plan puts it in ESI), because the band tests and the bar test reuse EAX and ECX.
- **Which test comes first.** The band test decides before the bar test: a texel in row 3 with u & 7 < 3 is a band texel (180-183), not a bar texel.
- **Exactly 4,096 stores.** Compare u and v with 64 (not 63, not 65): the loops run 64 times each. EDI must end at 0x37000; a 65th row or column writes into the guard bytes after the texture (or into the next texture).
- **The imm8 trap** (`R-WARN-IMM8`): the imm8 forms (the short ones, `R-WARN-IMM8`) sign-extend their immediate. Every constant of this module that is above 127 is marked in the table of section 6; use the 4-byte form or the AL form for those.
- **Direction of register forms** (`R-WARN-DIR`): in mov, add, sub, cmp, and, or and xor between two registers the reg field is the destination and the r/m field the source, ModR/M = C0 + 8 x destination + source. `imul r32, r/m32` (`R-IMUL2`) and `imul r32, r/m32, imm8` (`R-IMUL3-8`) work the same way. Check every register line of your sheet against this once.
- **The direction flag** must be clear for `stosb`; never run `std`. The first line of the plan (`cld`) is only a belt-and-braces measure.
- **Set every register yourself.** EDI, EDX and EBX are not guaranteed to be 0 when MAIN calls you.
- **The jump over the special case.** The plan puts the special case after the normal case and skips it with a short `jmp`. Without that `jmp`, or with a wrong distance, the special value overwrites every texel (all of them the same value). Compute its distance with the ruler. Put no instruction that changes the flags (add, sub, and, cmp, inc) between the instruction that sets them (the `and` or the `cmp`) and the conditional jump that uses them.
- **Jump distances move.** After you change any instruction's size, every rel8 that crosses it changes. Re-run the ruler and redo them (`R-JEX`).
- **Do not store anything else** anywhere (no scratch writes outside 0x5400-0x543F, no flags in memory): the test dumps only the guards, but MAIN relies on the rest of memory staying as it is.

## 9. Not specified

DESIGN.md section 14 (v0.4) lists the results the design leaves unspecified; none of them belongs to this module, so every byte of the texture and the guard bytes are compared. What the tests do not compare, and you may leave as you like (**not specified: leave it as you like**): the values of all registers except ESP when FILL returns, the flags, and this module's scratch block (0x5400-0x543F).
