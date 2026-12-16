# M05 PALETTE

## 1. Header

| Item | Value |
|---|---|
| Module | M05 PALETTE |
| Purpose | PALETTE programs all 256 colours of the VGA palette (the DAC) once at start-up: eight hues (stone, brick, wood, moss, crystal, gate, cave ceiling, gold), each in 32 shades from black to the full colour. Every other module draws with palette indices and never sets a colour itself. |
| Wave | A |
| File | `src/M05.hex` |
| Slot | 0x8500 to 0x85FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 95, including 24 bytes of data) |
| Scratch block | R-SCR-PALETTE: 0x5140 to 0x517F (64 bytes), first dword `40 51 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 |

PALETTE's test is the only module test that looks at **real colours** (all others compare palette indices through the IDPAL palette). It must program all 256 entries exactly.

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-PALETTE-PALETTE) | Registers in |
|---|---|---|---|---|
| PALETTE | 0x8500 | `00 85 00 00` | `BD 00 85 00 00 FF D5` | none |

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| Port 0x3C8 (R-PORT-3C8) | | `C8 03 00 00` (as `mov edx, port`) | byte | unsigned | 0-255 | DAC write index: write 0 first |
| Port 0x3C9 (R-PORT-3C9) | | `C9 03 00 00` (as `mov edx, port`) | byte | unsigned | 0-63 (6 bits) | DAC data: 768 writes, R, G, B for colour 0, then colour 1, ... colour 255. The index counts up by itself after every third byte |
| the colour table (data in the module) | 0x8502 | `02 85 00 00` | 24 bytes | unsigned | 0-63 | read: the eight base colours (below) |
| all globals, tables, memory | | | | | | left unchanged |

The module reads no global and writes no memory (the plan stores nothing); its only output is the 768 bytes sent to port 0x3C9.

Jump conditions that apply: the loop counters are small non-negative numbers compared with constants: use JB (unsigned less than) to repeat, JAE to leave if you jump forward. For the end of the hue loop the compare is of an address in ESI with the end of the table: also unsigned (JB).

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, quoted:

> **PALETTE**: program all 256 DAC entries: port 0x3C8 = 0, then R, G, B for colours 0–255 in order to port 0x3C9. Colour c = hue × 32 + shade, hue = c >> 5, shade = c & 31. Each channel = floor(base × shade / 31). Base colours (R, G, B, each 0–63):
>
> | Hue | Use | Base |
> |---|---|---|
> | 0 | stone, floor, UI grey | 52, 52, 56 |
> | 1 | brick | 58, 22, 14 |
> | 2 | wood | 48, 32, 16 |
> | 3 | moss | 20, 48, 18 |
> | 4 | crystal veins (the rock between them is hue 0) | 20, 60, 63 |
> | 5 | gate | 44, 20, 60 |
> | 6 | cave ceiling | 14, 18, 34 |
> | 7 | gold (UI, player marker) | 63, 52, 16 |

Table row: M05 PALETTE, slot 0x8500, max 256 bytes, entry +0, wave A.

### The same as numbered steps

1. Write the value 0 to port 0x3C8 (start at colour 0).
2. For hue = 0, 1, … 7:
   1. For shade = 0, 1, … 31 (the colour number is c = hue × 32 + shade, so the colours come out in order 0, 1, … 255):
      1. For each of the three channels R, G, B (in that order): channel value = floor(base × shade ÷ 31), where base is the hue's R, G or B from the table. Write this value (0-63) to port 0x3C9.
3. Return.

"floor" means integer division that drops the remainder: 20 × 4 = 80, 80 ÷ 31 = 2 remainder 18, so the channel is 2.

The DAC holds 6-bit values (0-63). The screen shows them as 8-bit: `(v << 2) | ((v & 1) × 3)`. So 63 shows as 255, 52 as 208, 16 as 64, 1 as 7, 2 as 8. The test compares these screen colours, so a channel that is wrong by one shows.

### The data bytes (the module must contain them)

The 24 base colour bytes, in hex, one hue per row (R G B):

| Hue | Bytes |
|---|---|
| 0 | `34 34 38` |
| 1 | `3A 16 0E` |
| 2 | `30 20 10` |
| 3 | `14 30 12` |
| 4 | `14 3C 3F` |
| 5 | `2C 14 3C` |
| 6 | `0E 12 22` |
| 7 | `3F 34 10` |

(Each byte is the decimal number of DESIGN.md's table in hex: 52 = 0x34, 56 = 0x38, 58 = 0x3A, 22 = 0x16, 14 = 0x0E, 48 = 0x30, 32 = 0x20, 16 = 0x10, 20 = 0x14, 18 = 0x12, 60 = 0x3C, 63 = 0x3F, 44 = 0x2C, 34 = 0x22.)

### Worked example

Colour c = 100: hue = 100 >> 5 = 3 (moss, base 20, 48, 18), shade = 100 & 31 = 4.

| Step | Value |
|---|---|
| R = floor(20 × 4 / 31) | 80 / 31 = 2.58, so 2 |
| G = floor(48 × 4 / 31) | 192 / 31 = 6.19, so 6 |
| B = floor(18 × 4 / 31) | 72 / 31 = 2.32, so 2 |
| bytes sent to port 0x3C9 | 2, 6, 2 |
| shown on screen | (8, 24, 8) |

More values (from the model): colour 0 = (0, 0, 0); colour 1 = (1, 1, 1); colour 31 = (52, 52, 56); colour 32 = (0, 0, 0); colour 63 = (58, 22, 14); colour 127 = (20, 48, 18); colour 191 = (44, 20, 60); colour 223 = (14, 18, 34); colour 255 = (63, 52, 16), shown as (255, 208, 64).

## 6. A suggested plan

**The data.** The module's first instruction is a short jump over the table (R-JMP-SHORT), so the entry is still the first byte of the slot, and the table sits at a fixed address you know before you write any code:

| Part | Offset | Address | Bytes |
|---|---|---|---|
| jump over the table | +0 | 0x8500 | 2 (the distance is 24 = 0x18, the length of the table) |
| the table, one hue per line | +2 | 0x8502 (`02 85 00 00`) | 24 |
| the end of the table | +26 | 0x851A (`1A 85 00 00`) | |
| the code | +26 | 0x851A | about 65 |

The ruler must show the first code line at +26. Type the table lines exactly as in the data table above.

**Registers.**

| Register | Holds |
|---|---|
| ESI | address of the current hue's R byte: starts at 0x8502, +3 per hue, ends when it reaches 0x851A |
| EBX | shade 0-31 |
| ECX | channel 0-2 |
| EDI | the divisor 31 (0x1F, bytes `1F 00 00 00`) |
| EAX | the product, then the quotient (the value to send) |
| EDX | the port number 0x3C9, loaded again before every `out` (DIV overwrites EDX with the remainder, so EDX cannot keep the port) |

**Shape.**

```
    EDX = 0x3C8;  AL = 0;  out dx, al             (start at colour 0)
    ESI = 0x8502;  EDI = 31
HUE:
    EBX = 0
SHADE:
    ECX = 0
CHANNEL:
    EAX = byte [ESI + ECX]            (movzx, base + index form)
    EAX = EAX * EBX
    EDX = 0;  EAX = EAX / EDI         (unsigned div; quotient in EAX)
    EDX = 0x3C9;  out dx, al
    ECX = ECX + 1;  if ECX < 3 jump CHANNEL
    EBX = EBX + 1;  if EBX < 32 jump SHADE
    ESI = ESI + 3;  if ESI < 0x851A jump HUE
    ret
```

All three loop jumps are backward and short (the longest, back to HUE, is about 46 bytes): read their distances off the ruler (R-JTAB, backward table).

**Byte budget (about).**

| Part | Bytes |
|---|---|
| jump + table | 26 |
| set-up (port 0x3C8, ESI, EDI) | 18 |
| loop heads (EBX, ECX) | 4 |
| channel body (movzx, imul, xor, div, mov edx, out) | 17 |
| three loop ends | 20 |
| ret | 1 |
| Total | about 95 of 256 |

**Instruction ids you will need.**

- First instruction: R-JMP-SHORT.
- Port: R-PORT-3C8 and R-PORT-3C9 give `mov edx, port` as `BA ...` (R-PORT-DX); `out dx, al` is R-OUT-DX; AL = 0: R-XOR-RR on EAX (or R-MOV-IMM8).
- ESI, EDI: R-MOV-IMM32 (`mov esi, 0x8502`, `mov edi, 31`).
- Table read: R-SIB1-MOVZX-B (`movzx eax, byte [esi + ecx*1]`: base ESI, index ECX, scale x1, no displacement).
- Multiply: R-IMUL2 (`imul eax, ebx`; the product is at most 63 × 31 = 1,953, so 32 bits are plenty). Divide: R-XOR-RR (EDX = 0) then R-DIV with the divisor in EDI.
- Counting: R-INC, R-CMP-IMM8 (compare with 3 and with 32), R-ADD-IMM8 (ESI + 3), R-CMP-IMM32 (ESI against 0x851A), R-JB, R-RET.

## 7. The test

`tools/test M05 --describe` prints:

```
Test plan for M05 PALETTE (test definition: tools/model/tests/m05.py)
  slot 0x8500, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'cold': PALETTE right after boot: all 256 colours, compared through the model's DAC (real colours)
      contains: M00, T01, M02, M05
      fixtures: 256 bytes at 0xA700
      commands: 14 of at most 320 (END included)
      - diagonal stripes that contain every palette index many times
          plus 10 set-up commands (COPY, FILL)
      - PALETTE, then show BACKBUF with BLIT
          11. CALL M05 PALETTE (b=0x0, c=0x0) - PALETTE
          12. BLIT (BACKBUF to the screen)
          13. SYNC 1 (screenshot stripes) - real colours: hue = index >> 5, shade = index & 31
          14. END
      compared with the model: the serial text of every command in order
        1 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'bars': PALETTE: each hue as a row of 32 flat shades (8 hues x 32 shades, 8 x 25 pixel blocks)
      contains: M00, T01, M02, M05
      fixtures: 2048 bytes at 0xA700
      commands: 53 of at most 320 (END included)
      - blocks: colour c = hue * 32 + shade is an 8 x 25 pixel block at column (c & 31) * 8, row (c >> 5) * 25
          50. CALL M05 PALETTE (b=0x0, c=0x0) - PALETTE
          51. BLIT (BACKBUF to the screen)
          52. SYNC 1 (screenshot bars) - 8 hue rows of 32 shades each
          53. END
          plus 49 set-up commands (COPY, FILL)
      compared with the model: the serial text of every command in order
        1 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'twice': PALETTE called twice: the second call leaves the same colours (the DAC index restarts at 0)
      contains: M00, T01, M02, M05
      fixtures: 256 bytes at 0xA700
      commands: 19 of at most 320 (END included)
      - commands
          plus 10 set-up commands (COPY, FILL)
      - first PALETTE
          11. CALL M05 PALETTE (b=0x0, c=0x0) - PALETTE, first call
          12. BLIT (BACKBUF to the screen)
          13. SYNC 1 (screenshot first) - after the first call
      - second PALETTE after the picture changed (a band of colour 255 and 0)
          16. CALL M05 PALETTE (b=0x0, c=0x0) - PALETTE, second call
          17. BLIT (BACKBUF to the screen)
          18. SYNC 2 (screenshot second) - the same colours; the changed band shows colours 255 and 0
          19. END
          plus 2 set-up commands (FILL)
      compared with the model: the serial text of every command in order
        2 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

How the images work: a 256-byte row 0, 1, … 255 is copied over and over into BACKBUF so every palette index appears many times; PALETTE is called; BLIT puts BACKBUF on the screen; the runner takes a screenshot and the test converts every palette index to its expected real colour through the model's DAC: `(v << 2) | ((v & 1) × 3)` per channel. Image `cold` runs PALETTE right after boot, when the DAC still holds the BIOS palette (so an entry that is never written stays wrong). Image `bars` draws each of the 256 colours as a big flat block (8 pixels wide, 25 pixels tall) so that a wrong entry is easy to find. Image `twice` calls PALETTE two times: the second call must give the same colours (the DAC index must restart at 0 each time).

### How to read a failure

```
M05 / bars: FAIL
1. SCREENSHOT 'bars' (sync 1) DIFFERS from the expected picture
   200 of 64000 pixels differ; bounding box x 32-39, y 75-99
   row 75, x 32-39: expected index 100 (8,24,8) got colour (8,24,15), not in the palette
   row 76, x 32-39: expected index 100 (8,24,8) got colour (8,24,15), not in the palette
   ...
```

The block at x 32-39, y 75-99 is colour 100 (column = (100 & 31) × 8 = 32, row = (100 >> 5) × 25 = 75). The red and green channels are right, the blue is wrong: the screen shows blue 15, which is the 6-bit value 3 ((3 << 2) | 3 = 15), instead of 8, the 6-bit value 2. That points at the blue channel of hue 3 (moss) at shade 4: the blue byte of hue 3 in your table must be `12` (18); check it, and check that the third value of every colour is really sent third. One block = one wrong colour.

Reading the pattern:

- Every block of one hue is wrong in one channel: a wrong byte in that hue's row of the table.
- Colours slightly off, growing with shade: rounding instead of floor, or the divisor 32 instead of 31.
- Everything from some colour onward is shifted: a channel was skipped or sent twice (768 writes needed, in R, G, B order).
- Image `twice` fails but `cold` passes: PALETTE did not write 0 to port 0x3C8 first (the second call starts where the DAC index stopped).
- A `CRASH` at an address just after the entry: the first instruction (the jump over the table) lands in the table or in the middle of an instruction: check the distance (24).

## 8. Pitfalls

- **The table address.** The code addresses the table at 0x8502 only because the first instruction is a 2-byte jump. If you move the table, change every reference to it and the ESI end address (0x851A).
- **The jump over the table.** Its distance is the length of the table, 24, as one byte `18`. The ruler must show the first code line at +26.
- **EDX is destroyed by DIV.** `div` writes the remainder to EDX. Load the port number into EDX again after the division and before the `out`.
- **Zero EDX before DIV.** Unsigned `div` divides EDX:EAX; a leftover EDX makes a wrong quotient or a crash (divide error).
- **Floor, not rounding.** Integer division already floors. Do not add 15 first.
- **6-bit values.** Send the quotient as it is (0-63). Do not shift it left by 2.
- **Order.** Hue outer, shade middle, channel inner, so the 768 bytes come out in colour order. (Shade outer would give a different colour order.)
- **The start index.** Write 0 to port 0x3C8 every time PALETTE runs.
- **The byte read.** `movzx` from the table, not a dword load (a dword load reads three more bytes and gives a huge number).
- **No stray `66` prefix.** `mov edx, 0x3C8` must not get a 66 prefix (R-WARN-66), or every later byte shifts. Use R-PORT-DX with 4 bytes.
- **Port numbers over 0xFF** cannot be an imm8: use the DX forms.

## 9. Not specified

- The scratch block 0x5140-0x517F.
- Every register and the flags on return.
- The DAC write index after the call (it wraps to 0 after 256 colours).
- Everything else in memory and in the globals: left unchanged (not just unspecified).
