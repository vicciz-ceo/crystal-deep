# M09 RECT

## 1. Header

| Item | Value |
|---|---|
| Module | M09 RECT |
| Purpose | RECT fills a rectangle of the back buffer with one colour, clipped to the screen, so a drawing module can paint a block with one call. MINIMAP may use it for the map cells and the player dot. |
| Wave | A |
| File | `src/M09.hex` |
| Slot | 0x8900 to 0x89FF (256 bytes) |
| Size limit | 256 bytes at most (the plan below needs about 110) |
| Scratch block | R-SCR-RECT: 0x5240 to 0x527F (64 bytes), first dword `40 52 00 00`. The plan below does not need it. |
| Tests need first | M00, T01, M02 |

## 2. Entries

One entry; the code starts at the first byte of the slot.

| Entry | Address | Address bytes | CALL bytes (R-ENT-RECT-FILL_RECT) | Registers in |
|---|---|---|---|---|
| FILL_RECT | 0x8900 | `00 89 00 00` | `BD 00 89 00 00 FF D5` | none (the inputs are globals) |

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Use |
|---|---|---|---|---|---|---|
| DRAW_X (R-GLB-DRAW_X) | 0x1080 | `80 10 00 00` | dword | **signed** | any (the test goes to ±100,000) | read; unchanged |
| DRAW_Y (R-GLB-DRAW_Y) | 0x1084 | `84 10 00 00` | dword | **signed** | any | read; unchanged |
| DRAW_COLOR (R-GLB-DRAW_COLOR) | 0x1088 | `88 10 00 00` | dword | unsigned | a palette index 0-255 (the low byte is the colour) | read; unchanged |
| RECT_W (R-GLB-RECT_W) | 0x1094 | `94 10 00 00` | dword | **signed** | any; 0 means nothing is drawn | read; unchanged |
| RECT_H (R-GLB-RECT_H) | 0x1098 | `98 10 00 00` | dword | **signed** | any; 0 means nothing is drawn | read; unchanged |
| BACKBUF (R-TBL-BACKBUF) | 0x20000 | `00 00 02 00` | 64,000 bytes, BACKBUF[y × 320 + x] | unsigned | colours | written: exactly the pixels of the rectangle that are on screen |
| DRAW_SCALE, TXT_PTR | 0x108C, 0x1090 | `8C 10 00 00`, `90 10 00 00` | dwords | | | unchanged (sentinels in the test) |

Jump conditions that apply: DRAW_X, DRAW_Y, RECT_W, RECT_H and the sums made from them can be negative, so every compare is **signed**: JLE (R-JLE) and JNS (R-JNS) or JGE (R-JGE). Unsigned jumps (JB, JA, JAE) would treat a negative number as a huge one and draw wrong things.

## 4. Calls it makes

None.

## 5. What it does

DESIGN.md section 9, quoted:

> **RECT**: FILL_RECT fills RECT_W × RECT_H pixels with top-left (DRAW_X, DRAW_Y) with DRAW_COLOR, clipped to the screen. It leaves DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W and RECT_H unchanged.

And from the start of section 9: "All drawing goes to BACKBUF, never straight to the screen... Clipping compares are signed." Table row: M09 RECT, slot 0x8900, max 256 bytes, entry +0 FILL_RECT, wave A.

### The same as numbered steps

The screen is 320 columns (x = 0 … 319) and 200 rows (y = 0 … 199). Work with signed numbers.

1. x0 = DRAW_X. x1 = DRAW_X + RECT_W (one past the last column).
2. If x1 > 320: x1 = 320. If x0 < 0: x0 = 0.
3. width = x1 − x0. If width ≤ 0: return (nothing to draw).
4. y0 = DRAW_Y. y1 = DRAW_Y + RECT_H.
5. If y1 > 200: y1 = 200. If y0 < 0: y0 = 0.
6. rows = y1 − y0. If rows ≤ 0: return.
7. For each row y = y0 … y1 − 1: store the colour (the low byte of DRAW_COLOR) in the `width` bytes starting at BACKBUF + y × 320 + x0.
8. Return. Nothing in the globals changes.

A rectangle that lies completely off one side makes width or rows zero or negative at step 3 or 6 (for example x0 = 400, x1 = 320 gives width −80). Zero or negative sizes (RECT_W = 0, RECT_H = 0) also end there.

### Worked examples (from the model)

**A.** DRAW_X = −5, DRAW_Y = −3, RECT_W = 20, RECT_H = 10, colour 7.

| Step | Values |
|---|---|
| x0, x1 | −5, 15 |
| clamp | x1 = 15 stays (≤ 320); x0 = −5 → 0 |
| width | 15 − 0 = 15 |
| y0, y1 | −3, 7 |
| clamp | y1 = 7 stays; y0 = −3 → 0 |
| rows | 7 |
| result | rows 0 … 6, columns 0 … 14 are colour 7; nothing else |

**B.** DRAW_X = 310, DRAW_Y = 195, RECT_W = 20, RECT_H = 10: x1 = 330 → 320, x0 = 310, width 10; y1 = 205 → 200, y0 = 195, rows 5. Columns 310 … 319 of rows 195 … 199 are coloured.

**C.** DRAW_X = 400, RECT_W = 50: x1 = 450 → 320, x0 = 400: width = −80: nothing is drawn.

**D.** DRAW_X = −1,000, RECT_W = 1,100: x1 = 100, x0 = −1,000 → 0: width = 100: columns 0 … 99.

**E.** DRAW_X = 0, DRAW_Y = 0, RECT_W = 320, RECT_H = 200: x1 = 320 (not above 320, no clamp), width 320, rows 200: the whole of BACKBUF, 64,000 bytes.

## 6. A suggested plan

**Registers.**

| Register | Holds |
|---|---|
| EBX | x0 (the left edge, clamped) |
| ESI | the width |
| ECX | y0 while computing; then the byte count of `rep stosb` for each row |
| EDX | the number of rows left |
| EDI | the write pointer |
| EAX | the working sum; at the end AL = the colour |

Nothing needs the scratch block: all five globals are only read.

**Shape.**

```
    EAX = [DRAW_X] ;  EBX = EAX ;  EAX = EAX + [RECT_W]                  x1 in EAX, x0 in EBX
    cmp EAX, 320 ;  if EAX <= 320 (signed) jump L1 ;  EAX = 320
L1: test EBX, EBX ;  if EBX >= 0 (not negative) jump L2 ;  EBX = 0
L2: EAX = EAX - EBX ;  if EAX <= 0 (signed) jump DONE ;  ESI = EAX         width
    EAX = [DRAW_Y] ;  ECX = EAX ;  EAX = EAX + [RECT_H]                  y1 in EAX, y0 in ECX
    cmp EAX, 200 ;  if EAX <= 200 jump L3 ;  EAX = 200
L3: test ECX, ECX ;  if ECX >= 0 jump L4 ;  ECX = 0
L4: EAX = EAX - ECX ;  if EAX <= 0 jump DONE ;  EDX = EAX                  rows
    EDI = ECX * 320 ;  EDI = EDI + EBX ;  EDI = EDI + BACKBUF
    AL = byte [DRAW_COLOR]
ROW:
    ECX = ESI ;  rep stosb                       (EDI advances by width)
    EDI = EDI + 320 ;  EDI = EDI - ESI           (next row, same left edge)
    EDX = EDX - 1 ;  if not zero jump ROW
DONE:
    ret
```

The "if ... jump" after `sub` uses the flags of that subtraction: do not put an instruction that changes the flags between the `sub` and the jump. The two JLE DONE jumps are forward jumps of about 73 and 36 bytes (still within 127): take every distance from the ruler. The only backward jump (ROW) is about 15 bytes.

**Byte budget (about).**

| Part | Bytes |
|---|---|
| the x part | 37 |
| the y part | 37 |
| start pointer and colour | 19 |
| the row loop | 15 |
| ret | 1 |
| Total | about 110 of 256 |

**Instruction ids you will need.**

- R-ABS-LOAD-EAX, R-ABS-ALU-LOAD (`add eax, [RECT_W]`: the card's form is `op r32, [addr]`), R-ABS-LOAD-AL (`mov al, [DRAW_COLOR]`), R-MOV-RR, R-MOV-IMM32 (EAX = 320: `40 01 00 00`), R-XOR-RR (zero).
- R-CMP-EAX-IMM (200 = `C8 00 00 00` and 320 = `40 01 00 00` are above 127, so imm32), R-TEST-RR (`test ebx, ebx`), R-SUB-RR, R-IMUL3-32 (`imul edi, ecx, 320`: 320 = `40 01 00 00`), R-ADD-RR (`add edi, ebx`), R-ADD-IMM32 (`add edi, BACKBUF` = `00 00 02 00`, and `add edi, 320` = `40 01 00 00`), R-SUB-RR (`sub edi, esi`), R-DEC.
- R-REP-STOSB (`rep stosb`: stores AL ECX times at [EDI], advancing EDI; the direction flag is clear).
- Jumps: R-JLE, R-JNS (or R-JGE after a `cmp ebx, 0`), R-JNE, R-JTAB, R-RET.

## 7. The test

`tools/test M09 --describe` prints (the per-command lines are left out here; run it for the full list of commands):

```
Test plan for M09 RECT (test definition: tools/model/tests/m09.py)
  slot 0x8900, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'inside': FILL_RECT inside the screen: sizes, lines, overlap, zero sizes, colours
      contains: M00, T01, M02, M09
      commands: 98 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL, SET)
      - ordinary rectangles
          plus 25 set-up commands (SET)
      - zero width, zero height, both: nothing is drawn
          plus 15 set-up commands (SET)
      - overlapping rectangles: the later one wins; colours 0 and 255
          plus 20 set-up commands (SET)
      - a rectangle drawn onto a rectangle's own area again, with a smaller size
          plus 5 set-up commands (SET)
      compared with the model: the serial text of every command in order
        13 DUMP(s), byte for byte (364 bytes), differences named by global, table cell or address
        13 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'clip': FILL_RECT across every edge and corner of the screen and far away
      contains: M00, T01, M02, M09
      commands: 224 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL, SET)
      - left edge
          plus 30 set-up commands (SET)
      - right edge
          plus 30 set-up commands (SET)
      - top edge
          plus 25 set-up commands (SET)
      - bottom edge
          plus 30 set-up commands (SET)
      - corners
          plus 20 set-up commands (SET)
      - entirely off-screen on each side
          plus 20 set-up commands (SET)
      compared with the model: the serial text of every command in order
        31 DUMP(s), byte for byte (868 bytes), differences named by global, table cell or address
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'full': FILL_RECT over the whole screen and over much more than the screen
      contains: M00, T01, M02, M09
      commands: 48 of at most 320 (END included)
      - commands
          plus 3 set-up commands (FILL, SET)
      - exactly the whole screen
          plus 5 set-up commands (SET)
      - a small rectangle, then a rectangle much larger than the screen
          plus 10 set-up commands (SET)
      - one pixel short: (0, 0, 319, 199) then (1, 1, 318, 198)
          plus 10 set-up commands (SET)
      compared with the model: the serial text of every command in order
        5 DUMP(s), byte for byte (140 bytes), differences named by global, table cell or address
        5 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        3 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

How the images work: BACKBUF is filled with colour 1 (a sentinel), TXT_PTR and DRAW_SCALE hold sentinels (0xDEADBEEF and 0x55), the rectangles are drawn (each call is followed by a dump of DRAW_X to RECT_H, 28 bytes at 0x1080), then IDPAL, BLIT and a screenshot give the exact palette index of every pixel.

### How to read a failure

If RECT counts down in a global (RECT_W or RECT_H) it fails like this:

```
M09 / inside: FAIL
1. DUMP DIFFERS (DRAW_X .. RECT_H after 33 x 17 (odd sizes))
   1 of 28 bytes at 0x1080 differ (command 38: DUMP 28 bytes at 0x1080 (...))
   RECT_W expected 00000021 got 00000000
   ok: DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, TXT_PTR, RECT_H
```

It means RECT counts down in RECT_W (or RECT_H) itself. Copy the value into a register first.

A missing clip (image `clip`, the case `x = -5, width 20`):

```
M09 / clip: FAIL
1. SCREENSHOT 'clip' (sync 1) DIFFERS from the expected picture
   50 of 64000 pixels differ; bounding box x 315-319, y 19-28
   row 19, x 315-319: expected index 1 got index 200
   row 20, x 315-319: expected index 128 got index 200
   ...
```

The five columns at the right end of the rows just above the rectangle are painted: the part of the rectangle at x = -5 … -1 was written at BACKBUF + y × 320 − 5 …, which is the end of the previous row. The left edge x0 must be clamped to 0 and the width reduced.

Other readings:

- A block that is too long on the right (the next row starts too far right) or a diagonal smear: after `rep stosb` EDI has moved by `width`; the step to the next row is 320 − width, not 320.
- A rectangle missing at the top or on the left only: x0 or y0 negative not clamped (JNS or JGE the wrong way, or an unsigned compare).
- Nothing drawn for a rectangle that starts at a negative position: an unsigned test sent the clamp the wrong way.
- Rectangle too big at the far side (images `clip` and `full`): the 320 or 200 clamp is missing or uses `JL` instead of `JLE` (the compare is `x1 > 320`, so `x1 = 320` must stay).
- A HANG or a CRASH in the fill: ECX is not reloaded for every row (`rep stosb` leaves ECX = 0) or the row counter is wrong.

## 8. Pitfalls

- **Signed compares everywhere.** Negative positions and sizes are normal. JB, JA, JAE would be wrong.
- **Clamp before subtracting.** First clamp x1 to ≤ 320 and x0 to ≥ 0, then width = x1 − x0. Do not clamp x0 to ≤ 320: a rectangle entirely to the right gives a negative width and is rejected.
- **Do not change the five globals.** The test dumps them after every call.
- **Flags.** Jump on the result of the `sub` immediately.
- **`rep stosb` uses ECX, EDI and AL.** Reload ECX with the width for every row; do not use ECX as the row counter (EDX does that); do not overwrite AL after loading the colour.
- **The colour is the low byte** of DRAW_COLOR: load it with R-ABS-LOAD-AL, not as a dword into AL's neighbours.
- **Row step.** After the fill EDI = row start + width. The next row's start = EDI + 320 − width.
- **Immediates.** 320 and 200 (and 0x20000) do not fit a sign-extended imm8: use the imm32 forms (R-WARN-IMM8).
- **Zero sizes.** RECT_W = 0 gives width 0, so `JLE DONE` ends it: a `rep stosb` with ECX = 0 would be harmless, but rows would still be walked, so exit early.
- **Direction flag** clear (it is on entry); never set it.
- **Stack and EBP.** No push/pop is needed; EBP only in calls (none here).

## 9. Not specified

- The scratch block 0x5240-0x527F.
- Every register and the flags on return.
- Negative RECT_W or RECT_H: never used and not tested (the plan draws nothing for them, which matches the model).
- Everything in the globals is specified: all five stay unchanged.
