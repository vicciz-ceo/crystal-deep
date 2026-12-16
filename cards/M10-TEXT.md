# M10 TEXT

## 1. Header

- **Module**: M10 TEXT, wave B. It has **two entries** (DRAW_STR and DRAW_NUM), so it starts with a stub table; read section 2 before you type anything. It calls GLYPH (M08), so every register is lost at each call and values that must survive one live in memory or on the stack.
- **What it is for**: TEXT draws strings and decimal numbers with the 8 x 8 font, one character at a time through GLYPH.DRAW_CHAR. The HUD modules and the title screen use it: "CRYSTALS ", a number, "/", a number.
- **File**: `src/M10.hex`
- **Slot**: 0x8A00 to 0x8AFF (256 bytes). Size limit: 256 bytes: 16 bytes of stubs, so at most 240 bytes of code. The plan in section 6 needs 16 + about 80 bytes.
- **Scratch block** (R-SCR-TEXT): 0x5280-0x52BF (64 bytes). First dword at 0x5280, address bytes `80 52 00 00`. The plan uses dword 0 in both entries: DRAW_STR keeps its own copy of the string pointer there, DRAW_NUM keeps the digit counter there.
- **Needs before it can be tested**: M00, T01, M02 and M08 (GLYPH) must have passed.

## 2. Entries

Two entries, so the slot begins with a **stub table** (R-CONV-STUB, R-STUB-TEXT): stub k is 8 bytes at slot + 8k, exactly `BD <body address> FF E5 CC` (a `mov ebp, body` and a `jmp ebp`, then one filler byte). The callers use the stub addresses, never the body addresses.

| Entry | Stub address | Address bytes | CALL | Registers in |
|---|---|---|---|---|
| TEXT.DRAW_STR (R-ENT-TEXT-DRAW_STR) | 0x8A00 | `00 8A 00 00` | `BD 00 8A 00 00 FF D5` | none (it reads TXT_PTR) |
| TEXT.DRAW_NUM (R-ENT-TEXT-DRAW_NUM) | 0x8A08 | `08 8A 00 00` | `BD 08 8A 00 00 FF D5` | EAX = the number, unsigned |

**The stub table and how to fill it in.** The table is 16 bytes (two stubs); the bodies follow it back to back, the first body at 0x8A10 (bytes `10 8A 00 00`, R-STUB-TEXT).

- Stub 0 (at 0x8A00, DRAW_STR) is exactly these 8 bytes: `BD 10 8A 00 00 FF E5 CC`.
- Stub 1 (at 0x8A08, DRAW_NUM) is `BD <address of the DRAW_NUM body, 4 bytes little-endian> FF E5 CC`. You cannot know the address before you have written the DRAW_STR body. **Procedure**: (1) write both stubs with a placeholder address (for example the first body's address in both); (2) write the DRAW_STR body, then the DRAW_NUM body; (3) run the ruler (`tools/build ruler src/M10.hex`) and read the address of the first byte of the DRAW_NUM body; (4) copy that address into stub 1, low byte first (for example 0x8A36 is `36 8A 00 00`); (5) run the ruler again: **every time a body changes size, re-check every stub**, and finally check that each stub's address equals the ruler's address of its body. With the plan of section 6 the DRAW_STR body is 38 bytes, so DRAW_NUM starts at 0x8A10 + 38 = 0x8A36: stub 1 = `BD 36 8A 00 00 FF E5 CC` (check it against the ruler).
- The filler byte after `FF E5` is `CC` (R-INT3); it is never executed.

Both bodies end with `ret` (R-RET). The caller may lose every register except ESP.

## 3. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | Access |
|---|---|---|---|---|---|---|
| TXT_PTR | 0x1090 | `90 10 00 00` | dword | unsigned address | points at a 0-terminated string of ASCII codes 1-127 | read by DRAW_STR. Afterwards not specified; the plan leaves it unchanged (neither entry writes it; see the note under this table) |
| DRAW_X | 0x1080 | `80 10 00 00` | dword | signed (may be off screen, negative or above 320) | any signed 32-bit value (the test uses 0x20000 and negative values) | read and changed **by GLYPH**, not by TEXT; TEXT must not write it itself |
| DRAW_Y | 0x1084 | `84 10 00 00` | dword | signed | | unchanged by TEXT; used by GLYPH |
| DRAW_COLOR | 0x1088 | `88 10 00 00` | dword | unsigned | 0-255 | unchanged by TEXT; used by GLYPH |
| DRAW_SCALE | 0x108C | `8C 10 00 00` | dword | unsigned | 1-4 | unchanged by TEXT; used by GLYPH |
| FONT_PTR | 0x1000 | `00 10 00 00` | dword | unsigned | | unchanged; used by GLYPH |
| the number (DRAW_NUM) | EAX | | dword | **unsigned** | 0 to 0xFFFFFFFF (the test uses 0x80000000 and 0xFFFFFFFF) | read |
| BACKBUF | 0x20000 | `00 00 02 00` | 320 x 200 bytes | | | **written by GLYPH only** (TEXT does not write pixels itself) |
| every other global and the strings | | | | | | left unchanged |

**TXT_PTR is not written by this plan.** DESIGN v0.4 calls TXT_PTR after TEXT "not specified", and the tests set TXT_PTR again before every DRAW_STR, so any value you leave there passes. The plan keeps it simple: DRAW_STR works on a **copy** of TXT_PTR in the scratch dword 0, and DRAW_NUM does not touch TXT_PTR.

Jump conditions, one per compare:

| Compare | Meaning | Jump |
|---|---|---|
| the string byte against 0 (`test`) | zero = end of the string | JE = done (R-JE) |
| the quotient against 0 (`test eax, eax`) | zero = that was the last digit | JNE = divide again (R-JNE) |
| the digit counter after `dec` | zero = all digits drawn | JNE = draw the next (R-JNE) |

The division is **unsigned** (R-DIV, not R-IDIV): EDX must be 0 before it.

## 4. Calls it makes

| Call | Bytes | What the callee needs | What it changes |
|---|---|---|---|
| GLYPH.DRAW_CHAR (R-ENT-GLYPH-DRAW_CHAR) | `BD 00 88 00 00 FF D5` | EAX = character code 0-127 (the high bits of EAX must be 0); DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE, FONT_PTR set | draws the character, then DRAW_X = DRAW_X + 8 x DRAW_SCALE; **every register EAX-EDI and the flags**; keeps ESP |

## 5. What it does

DESIGN.md section 9, verbatim:

> **TEXT**: DRAW_STR calls DRAW_CHAR for each byte at TXT_PTR up to the 0 byte. DRAW_NUM draws EAX (unsigned) in decimal with no leading zeros ("0" for zero). Both leave DRAW_X just after the last character, so calls chain. TXT_PTR afterwards is not specified.

The same as numbered steps:

**DRAW_STR**
1. At entry only: copy the dword TXT_PTR into the scratch dword 0 (load TXT_PTR into EAX, store EAX there). TXT_PTR itself is never written.
2. Load the pointer from the scratch dword 0; load the byte it points at (zero-extended into EAX).
3. If the byte is 0: return.
4. Call DRAW_CHAR (EAX = the byte).
5. Add 1 to the scratch dword 0 in memory (GLYPH may have destroyed any register, so reload the pointer from memory at the top of every round; do not keep it in a register across the call). Go to step 2.

**DRAW_NUM**
1. Divide: start with ECX = 0 (digit count) and ESI = 10.
2. Repeat (a do-while, so the number 0 gives one digit): EDX = 0; divide EDX:EAX by 10 (unsigned `div`, R-DIV: EAX = quotient, EDX = remainder = the next digit counted from the right); push EDX; add 1 to ECX; until the quotient EAX is 0.
3. Store the digit count ECX in the scratch dword 0 (the call destroys ECX).
4. Repeat: pop a digit into EAX; add 0x30 (ASCII "0"); call DRAW_CHAR; subtract 1 from the scratch dword; until it is 0. (The digits come off the stack most significant first.)
5. Return. The stack is exactly as it was at entry.

**Worked example 1** (DRAW_NUM, EAX = 1234567890 = 0x499602D2):

| Round | EAX before | quotient (EAX after) | remainder (pushed) |
|---|---|---|---|
| 1 | 1234567890 | 123456789 | 0 |
| 2 | 123456789 | 12345678 | 9 |
| 3 | 12345678 | 1234567 | 8 |
| 4 | 1234567 | 123456 | 7 |
| 5 | 123456 | 12345 | 6 |
| 6 | 12345 | 1234 | 5 |
| 7 | 1234 | 123 | 4 |
| 8 | 123 | 12 | 3 |
| 9 | 12 | 1 | 2 |
| 10 | 1 | 0 (stop) | 1 |

ECX = 10. The pops give 1, 2, 3, 4, 5, 6, 7, 8, 9, 0, so the characters 0x31 0x32 ... 0x39 0x30 are drawn: "1234567890". With DRAW_SCALE = 1 DRAW_X has grown by 10 x 8 = **80**. Before each division EDX:EAX is 0:EAX (EDX = 0); the divisor is in ESI (R-DIV with ESI).

**Worked example 2** (zero): EAX = 0: the first round divides 0 by 10, quotient 0, remainder 0, one digit is pushed, and the loop stops. One character "0" (0x30) is drawn. A loop that tests before dividing would draw nothing.

**Worked example 3** (the largest): EAX = 0xFFFFFFFF = 4294967295: ten rounds, digits 5, 9, 2, 7, 6, 9, 4, 9, 2, 4 pushed in that order, "4294967295" drawn. A signed `idiv` or `cdq` instead of `xor edx, edx` gives a negative quotient and a wrong or endless result.

**Worked example 4** (DRAW_STR, "AB", at DRAW_X = 100, DRAW_SCALE = 2, TXT_PTR = P): round 1: byte 0x41 drawn, the scratch pointer = P + 1, DRAW_X = 116; round 2: byte 0x42 drawn, the scratch pointer = P + 2, DRAW_X = 132; round 3: byte 0, return. TXT_PTR is still P (a second call without a new set-up draws "AB" again). DRAW_X ends at **132**. An empty string (the byte at P is 0) draws nothing and leaves DRAW_X as it was.

## 6. A suggested plan

**Layout of the slot**

| Part | Address | What |
|---|---|---|
| stub 0 | 0x8A00 | `BD 10 8A 00 00 FF E5 CC` (DRAW_STR) |
| stub 1 | 0x8A08 | `BD 36 8A 00 00 FF E5 CC` (DRAW_NUM; the address is for a 38-byte DRAW_STR body: take the real one from the ruler) |
| DRAW_STR body | 0x8A10 | 38 bytes |
| DRAW_NUM body | 0x8A36 (if the above is 38 bytes) | about 42 bytes |

**DRAW_STR registers**: only EAX; the working pointer lives in memory, in the scratch dword 0 (address bytes `80 52 00 00`), never in TXT_PTR.

0. Entry: EAX = [TXT_PTR] (R-ABS-LOAD-EAX, address bytes `90 10 00 00`); [scratch dword 0] = EAX (R-ABS-STORE-EAX, address bytes `80 52 00 00`). 10 bytes.
1. LOOP: EAX = [scratch dword 0] (R-ABS-LOAD-EAX, `80 52 00 00`); EAX = byte [eax] zero-extended (R-REG-LOAD-B); `test eax, eax` (R-TEST-RR); JE to DONE (R-JE). 12 bytes.
2. Call DRAW_CHAR (R-CALL-SEQ, `BD 00 88 00 00 FF D5`); `inc dword [scratch dword 0]` (R-ABS-INC, address bytes `80 52 00 00`); a short jump back to LOOP (R-JMP-SHORT; backward: 256 minus the distance). 15 bytes.
3. DONE: `ret` (R-RET). 1 byte. Total 38.

**DRAW_NUM registers**: EAX = the working number / digit; ECX = digit count; ESI = 10; EDX = remainder. The digits wait on the stack, the counter in the scratch dword 0 (`80 52 00 00`).

1. ECX = 0 (R-XOR-RR); ESI = 10 (R-MOV-IMM32, immediate `0A 00 00 00`). 7 bytes.
2. DIVLOOP: EDX = 0 (R-XOR-RR); `div esi` (R-DIV; EDX:EAX = 0:EAX before, EAX = quotient and EDX = remainder after); `push edx` (R-PUSH); `inc ecx` (R-INC); `test eax, eax` (R-TEST-RR); JNE to DIVLOOP (R-JNE; backward). About 10 bytes.
3. [scratch dword 0] = ECX (R-ABS-STORE, address bytes `80 52 00 00`). 6 bytes.
4. OUTLOOP: `pop eax` (R-POP); `add al, 0x30` (R-ADD-AL-IMM); call DRAW_CHAR (R-CALL-SEQ); `dec dword [scratch dword 0]` (R-ABS-DEC, address bytes `80 52 00 00`); JNE to OUTLOOP (R-JNE; backward). About 18 bytes.
5. `ret` (R-RET). 1 byte. Total about 42.

**Byte budget**: 16 + 38 + 42 = about 96 bytes of 256 (240 available for code).

**Card ids you will need**: R-CONV-STUB, R-STUB-TEXT, R-ENT-GLYPH-DRAW_CHAR, R-ABS-LOAD-EAX, R-REG-LOAD-B, R-TEST-RR, R-ABS-INC, R-ABS-DEC, R-ABS-STORE, R-XOR-RR, R-MOV-IMM32, R-DIV, R-PUSH, R-POP, R-INC, R-ADD-AL-IMM, R-CALL-SEQ, R-JE, R-JNE, R-JMP-SHORT, R-JREL, R-JTAB, R-RET, R-INT3. For checking: R-SCR-DWORD, R-USE-LE.

## 7. The test

`tools/test M10 --describe` prints the following:

```
Test plan for M10 TEXT (test definition: tools/model/tests/m10.py)
  slot 0x8A00, at most 256 bytes
  these modules must have passed their own tests first: M00, T01, M02, M08
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  3 image(s):

  image 'str': DRAW_STR: all characters 1-127, scales 1-4, clipping at the four edges, empty string, suffix, chained calls; pixels and DRAW_X after each call
      contains: M00, T01, M02, M08
      fixtures: 41 bytes at 0xA700; 20 bytes at 0xA730; 41 bytes at 0xA750; 20 bytes at 0xA780; 41 bytes at 0xA7A0; 20 bytes at 0xA7D0; 8 bytes at 0xA7F0; 20 bytes at 0xA800; 22 bytes at 0xA820; 20 bytes at 0xA840; 15 bytes at 0xA860; 20 bytes at 0xA870; 14 bytes at 0xA890; 20 bytes at 0xA8A0; 6 bytes at 0xA8C0; 20 bytes at 0xA8D0; 1 bytes at 0xA8F0; 20 bytes at 0xA900; 2 bytes at 0xA920; 20 bytes at 0xA930; 2 bytes at 0xA950; 20 bytes at 0xA960; 9 bytes at 0xA980; 20 bytes at 0xA990; 15 bytes at 0xA9B0; 20 bytes at 0xA9C0; 10 bytes at 0xA9E0; 20 bytes at 0xA9F0; 4 bytes at 0xAA10; 20 bytes at 0xAA20; 7 bytes at 0xAA40; 20 bytes at 0xAA50; 7 bytes at 0xAA70; 20 bytes at 0xAA80; 8 bytes at 0xAAA0; 20 bytes at 0xAAB0; 3 bytes at 0xAAD0; 20 bytes at 0xAAE0; 6 bytes at 0xAB00; 20 bytes at 0xAB10
      commands: 78 of at most 320 (END included)
      - BOOT left FONT_PTR (GLYPH and TEXT read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
      - IDPAL, then sentinel colour everywhere, so a stray pixel shows
          2. IDPAL (every palette index gets its own colour)
          plus 1 set-up command (FILL)
      - every character code 1-127 (in rows of 40, scale 1, colour 255)
          5. CALL M10 TEXT.DRAW_STR (b=0x9ABCDEF0, c=0x9ABCDEF0) - characters 1-40
          6. DUMP 20 bytes at 0x1080 (DRAW_X after 40 characters)
          8. CALL M10 TEXT.DRAW_STR (b=0x9ABCDEF0, c=0x9ABCDEF0) - characters 41-80
          9. DUMP 20 bytes at 0x1080 (DRAW_X after 40 characters)
          11. CALL M10 TEXT.DRAW_STR (b=0x9ABCDEF0, c=0x9ABCDEF0) - characters 81-120
          12. DUMP 20 bytes at 0x1080 (DRAW_X after 40 characters)
          14. CALL M10 TEXT.DRAW_STR (b=0x9ABCDEF0, c=0x9ABCDEF0) - characters 121-127
          15. DUMP 20 bytes at 0x1080 (DRAW_X after 7 characters)
          plus 4 set-up commands (COPY)
      - scales 1-4 with different colours; DRAW_X moves 8 x scale per character
          17. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - scale 1
          18. DUMP 20 bytes at 0x1080 (scale 1 (21 characters))
          20. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - scale 2
          21. DUMP 20 bytes at 0x1080 (scale 2 (14 characters))
          23. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - scale 3
          24. DUMP 20 bytes at 0x1080 (scale 3 (13 characters))
          26. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - scale 4
          27. DUMP 20 bytes at 0x1080 (scale 4 (5 characters))
          plus 4 set-up commands (COPY)
      - empty string: nothing is drawn and DRAW_X stays; a one-character string; a string of one space
          29. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - empty string
          30. DUMP 20 bytes at 0x1080 (empty string: DRAW_X unchanged at 50)
          32. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - one character
          33. DUMP 20 bytes at 0x1080 (one character: DRAW_X = 60 + 16)
          35. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - one space
          36. DUMP 20 bytes at 0x1080 (a space draws nothing but still advances DRAW_X)
          plus 3 set-up commands (COPY)
      - TXT_PTR in the middle of a string draws the rest; a second call continues at DRAW_X
          38. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - suffix TAIL
          39. DUMP 20 bytes at 0x1080 (suffix: DRAW_X = 150 + 32)
          41. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - the whole string HEADTAIL from where DRAW_X was left
          42. DUMP 20 bytes at 0x1080 (chained: DRAW_X = 150 + 32 + 64)
          43. BLIT (BACKBUF to the screen)
          44. SYNC 1 (screenshot text)
          plus 2 set-up commands (COPY, SET)
      - clipping: text partly outside the screen on every side and an advance beyond 320 (signed DRAW_X, DRAW_Y)
          47. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - runs off the right edge
          48. DUMP 20 bytes at 0x1080 (DRAW_X = 292 + 112 (beyond the screen))
          50. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - starts left of the screen (DRAW_X = -20)
          51. DUMP 20 bytes at 0x1080 (DRAW_X = -20 + 72)
          53. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - cut at the top (DRAW_Y = -5)
          54. DUMP 20 bytes at 0x1080 (DRAW_X = 10 + 48)
          56. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - cut at the bottom (DRAW_Y = 194)
          57. DUMP 20 bytes at 0x1080 (DRAW_X = 10 + 96)
          59. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - cut at the top-left corner, scale 3
          60. DUMP 20 bytes at 0x1080 (DRAW_X = -11 + 144)
          62. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - starts far to the right of the screen
          63. DUMP 20 bytes at 0x1080 (DRAW_X = 0x20000 + 56)
          ... 7 more commands that print or check
          plus 10 set-up commands (COPY, FILL, SET)
      - TEXT must not change any other global or the strings
          74. DUMP 56 bytes at 0x1004 (globals before DRAW_X are unchanged)
          75. DUMP 64 bytes at 0x1040 (globals before DRAW_X are unchanged (COL .. TEX_X))
          76. DUMP 9 bytes at 0x1094 (globals after TXT_PTR are unchanged)
          77. DUMP 400 bytes at 0xA700 (fixture strings are unchanged)
          78. END
      compared with the model: the serial text of every command in order
        26 DUMP(s), byte for byte (953 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        22 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'num': DRAW_NUM: every digit count 1-10, powers of ten and their neighbours, unsigned extremes (0x80000000 and 0xFFFFFFFF), scales 1-4; pixels and DRAW_X after each call
      contains: M00, T01, M02, M08
      fixtures: 20 bytes at 0xA700; 20 bytes at 0xA720; 20 bytes at 0xA740; 20 bytes at 0xA760; 20 bytes at 0xA780; 20 bytes at 0xA7A0; 20 bytes at 0xA7C0; 20 bytes at 0xA7E0; 20 bytes at 0xA800; 20 bytes at 0xA820; 20 bytes at 0xA840; 20 bytes at 0xA860; 20 bytes at 0xA880; 20 bytes at 0xA8A0; 20 bytes at 0xA8C0; 20 bytes at 0xA8E0; 20 bytes at 0xA900; 20 bytes at 0xA920; 20 bytes at 0xA940; 20 bytes at 0xA960; 20 bytes at 0xA980; 20 bytes at 0xA9A0; 20 bytes at 0xA9C0; 20 bytes at 0xA9E0; 20 bytes at 0xAA00; 20 bytes at 0xAA20; 20 bytes at 0xAA40; 20 bytes at 0xAA60; 20 bytes at 0xAA80; 20 bytes at 0xAAA0; 20 bytes at 0xAAC0; 20 bytes at 0xAAE0; 20 bytes at 0xAB00; 20 bytes at 0xAB20; 20 bytes at 0xAB40; 20 bytes at 0xAB60; 20 bytes at 0xAB80; 20 bytes at 0xABA0; 20 bytes at 0xABC0; 20 bytes at 0xABE0; 20 bytes at 0xAC00; 20 bytes at 0xAC20; 20 bytes at 0xAC40; 20 bytes at 0xAC60; 20 bytes at 0xAC80; 20 bytes at 0xACA0; 20 bytes at 0xACC0; 20 bytes at 0xACE0; 20 bytes at 0xAD00; 20 bytes at 0xAD20; 20 bytes at 0xAD40; 20 bytes at 0xAD60; 20 bytes at 0xAD80; 20 bytes at 0xADA0; 20 bytes at 0xADC0; 20 bytes at 0xADE0; 20 bytes at 0xAE00; 20 bytes at 0xAE20; 20 bytes at 0xAE40; 20 bytes at 0xAE60; 20 bytes at 0xAE80; 20 bytes at 0xAEA0; 20 bytes at 0xAEC0; 20 bytes at 0xAEE0; 20 bytes at 0xAF00; 20 bytes at 0xAF20; 20 bytes at 0xAF40; 20 bytes at 0xAF60; 20 bytes at 0xAF80; 20 bytes at 0xAFA0
      commands: 222 of at most 320 (END included)
      - BOOT left FONT_PTR (GLYPH and TEXT read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
      - IDPAL, then sentinel colour everywhere, so a stray pixel shows
          2. IDPAL (every palette index gets its own colour)
          plus 1 set-up command (FILL)
      - numbers at scale 1 on a grid of 4 columns (80 pixels each; 10 digits fill one column)
          5. CALL M10 TEXT.DRAW_NUM (b=0x0, c=0x9ABCDEF0) - number 0
          6. DUMP 20 bytes at 0x1080 (DRAW_X after 0 (1 digits))
          8. CALL M10 TEXT.DRAW_NUM (b=0x1, c=0x0) - number 1
          9. DUMP 20 bytes at 0x1080 (DRAW_X after 1 (1 digits))
          11. CALL M10 TEXT.DRAW_NUM (b=0x2, c=0x0) - number 2
          12. DUMP 20 bytes at 0x1080 (DRAW_X after 2 (1 digits))
          14. CALL M10 TEXT.DRAW_NUM (b=0x5, c=0x9ABCDEF0) - number 5
          15. DUMP 20 bytes at 0x1080 (DRAW_X after 5 (1 digits))
          17. CALL M10 TEXT.DRAW_NUM (b=0x9, c=0x0) - number 9
          18. DUMP 20 bytes at 0x1080 (DRAW_X after 9 (1 digits))
          20. CALL M10 TEXT.DRAW_NUM (b=0xA, c=0x0) - number 10
          21. DUMP 20 bytes at 0x1080 (DRAW_X after 10 (2 digits))
          ... 112 more commands that print or check
          plus 61 set-up commands (COPY)
      - scales 2, 3 and 4, colours, and the digit count that crosses the screen edge
          191. CALL M10 TEXT.DRAW_NUM (b=0x0, c=0x0) - number 0 at scale 4
          192. DUMP 20 bytes at 0x1080 (DRAW_X after 0 at scale 4)
          194. CALL M10 TEXT.DRAW_NUM (b=0x7, c=0x0) - number 7 at scale 4
          195. DUMP 20 bytes at 0x1080 (DRAW_X after 7 at scale 4)
          197. CALL M10 TEXT.DRAW_NUM (b=0x499602D2, c=0x0) - number 1234567890 at scale 2
          198. DUMP 20 bytes at 0x1080 (DRAW_X after 1234567890 at scale 2)
          200. CALL M10 TEXT.DRAW_NUM (b=0xFFFFFFFF, c=0x0) - number 4294967295 at scale 3
          201. DUMP 20 bytes at 0x1080 (DRAW_X after 4294967295 at scale 3)
          203. CALL M10 TEXT.DRAW_NUM (b=0x10000, c=0x0) - number 65536 at scale 4
          204. DUMP 20 bytes at 0x1080 (DRAW_X after 65536 at scale 4)
          206. CALL M10 TEXT.DRAW_NUM (b=0x80000000, c=0x0) - number 2147483648 at scale 2
          207. DUMP 20 bytes at 0x1080 (DRAW_X after 2147483648 at scale 2)
          ... 8 more commands that print or check
          plus 10 set-up commands (COPY, FILL)
      - TEXT must not change any other global
          219. DUMP 56 bytes at 0x1004 (globals before DRAW_X are unchanged)
          220. DUMP 64 bytes at 0x1040 (globals before DRAW_X are unchanged (COL .. TEX_X))
          221. DUMP 9 bytes at 0x1094 (globals after TXT_PTR are unchanged)
          222. END
      compared with the model: the serial text of every command in order
        74 DUMP(s), byte for byte (1533 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        70 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P

  image 'chain': the HUD pattern: DRAW_STR, DRAW_NUM, DRAW_STR, DRAW_NUM in one line, each continuing at the DRAW_X the last call left, and DRAW_NUM followed by DRAW_STR
      contains: M00, T01, M02, M08
      fixtures: 10 bytes at 0xA700; 2 bytes at 0xA710; 5 bytes at 0xA720; 20 bytes at 0xA730; 20 bytes at 0xA750; 20 bytes at 0xA770; 20 bytes at 0xA790; 20 bytes at 0xA7B0; 20 bytes at 0xA7D0; 20 bytes at 0xA7F0; 20 bytes at 0xA810
      commands: 64 of at most 320 (END included)
      - BOOT left FONT_PTR (GLYPH and TEXT read it): preflight
          1. DUMP 4 bytes at 0x1000 (preflight:M00)
      - IDPAL, then sentinel colour everywhere, so a stray pixel shows
          2. IDPAL (every palette index gets its own colour)
          plus 1 set-up command (FILL)
      - CRYSTALS n/m for several n and m, as HUD_PLAY draws it
          5. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - CRYSTALS at scale 1
          6. CALL M10 TEXT.DRAW_NUM (b=0x0, c=0x0) - the number 0
          8. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - slash
          9. CALL M10 TEXT.DRAW_NUM (b=0x7, c=0x0) - the number 7
          10. DUMP 20 bytes at 0x1080 (DRAW_X at the end of 'CRYSTALS 0/7')
          12. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - CRYSTALS at scale 1
          13. CALL M10 TEXT.DRAW_NUM (b=0x3, c=0x0) - the number 3
          15. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - slash
          16. CALL M10 TEXT.DRAW_NUM (b=0x7, c=0x0) - the number 7
          17. DUMP 20 bytes at 0x1080 (DRAW_X at the end of 'CRYSTALS 3/7')
          19. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - CRYSTALS at scale 1
          20. CALL M10 TEXT.DRAW_NUM (b=0x7, c=0x0) - the number 7
          ... 23 more commands that print or check
          plus 14 set-up commands (COPY, SET)
      - number, string, number: DRAW_NUM leaves DRAW_X where the next DRAW_STR needs it
          54. CALL M10 TEXT.DRAW_NUM (b=0x2A, c=0x0) - 42
          56. CALL M10 TEXT.DRAW_STR (b=0x0, c=0x0) - ' of '
          57. CALL M10 TEXT.DRAW_NUM (b=0x3E8, c=0x0) - 1000
          58. DUMP 20 bytes at 0x1080 (DRAW_X after '42 of 1000' (scale 2 from 100))
          59. BLIT (BACKBUF to the screen)
          60. SYNC 1 (screenshot hud)
          plus 2 set-up commands (COPY, SET)
      - TEXT must not change any other global
          61. DUMP 56 bytes at 0x1004 (globals before DRAW_X are unchanged)
          62. DUMP 64 bytes at 0x1040 (globals before DRAW_X are unchanged (COL .. TEX_X))
          63. DUMP 9 bytes at 0x1094 (globals after TXT_PTR are unchanged)
          64. END
      compared with the model: the serial text of every command in order
        12 DUMP(s), byte for byte (293 bytes), differences named by global, table cell or address
        preflight checks of: M00 (a difference there blames the dependency, not this module)
        31 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        1 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
```

Each case is a CALL followed by a DUMP of the drawing globals (DRAW_X ... DRAW_SCALE) and, in the picture cases, a screenshot compared pixel for pixel. Start with `tools/test M10 --image num` (numbers only) or `str`, then `chain`.

**How to read a failure.** Real examples:

```
M10 / num: FAIL
  checked: BOOT's breadcrumbs BDFVP; 78 output piece(s), 73 DUMP(s) byte for byte; 2 screenshot(s), every pixel; speaker events in 3 interval(s)
1. DUMP DIFFERS (DRAW_X after 10 (2 digits))
   1 of 20 bytes at 0x1080 differ (command 21: DUMP 20 bytes at 0x1080 (DRAW_X after 10 (2 digits)))
   DRAW_X expected 00000060 got 00000058
   ok: DRAW_Y, DRAW_COLOR, DRAW_SCALE
```

This says: after DRAW_NUM(10) (two digits) DRAW_X should have moved to 0x60 and is 0x58, exactly one character (8 pixels at scale 1) too little: only one of the two digits was drawn. The digit loop is one round short: check the count that goes into the scratch dword and the `dec` / JNE (or a loop that decrements before the first draw).

```
CRASH (BOOT's handler reported it)
   line received: X 00008A5D 00000008 00000046 00000000
   No error code: a breakpoint (int3 = CC) or an invalid instruction (6) or a divide error (0).
   EIP 0x8A5D means the CPU executed a CC at 0x8A5C.
   the byte at EIP-1 (int3 reports the address after its CC): address 0x8A5C is in M10 TEXT (slot 0x8A00-0x8AFF), offset 92 from the slot start
   M10 has only 92 byte(s), so offset 92 is past its last byte, in the CC padding.
   The CPU ran off the end of the module: a ret or jump is missing at the end of the code, or a conditional jump fell through to the end.
```

This is a crash report: the CPU executed a CC (the filler after the module) at 0x8A5C. The report says that the address lies in M10 and past its last byte, that is the code ran off the end: a `ret` is missing at the end of a body, or a conditional jump fell through to the end. (The stubs themselves are fine if the first call got that far.)

```
M10 / num: FAIL
  checked: BOOT's breadcrumbs BDFVP; speaker events in 0 interval(s)
1. HANG: the output stops here and nothing more arrives
   No serial byte arrived for 5000 ms, so the run was stopped.
   last output received: 40 00 00 00 6C 00 00 00 C8 00 00 00 01 00 00 00  / 00 00 00 00 
   next expected output: D 00001080:\n  (from command 117: DUMP 20 bytes at 0x1080 (DRAW_X after 99999999 (8 digits)))
   The program was running one of these commands (nothing is printed between them):
      command 115: COPY 20 bytes from 0xABA0 to 0x1080
      command 116: CALL M10 TEXT.DRAW_NUM (b=0x5F5E0FF, c=0x0) - number 99999999   <- most likely: the only CALL
      command 117: DUMP 20 bytes at 0x1080 (DRAW_X after 99999999 (8 digits))
note: screenshot 'grid' not compared: sync 1 was not reached
note: screenshot 'scales' not compared: sync 2 was not reached
```

This is a hang: no more output for 5 seconds, during DRAW_NUM(99999999). A digit loop that never ends: the quotient is never reduced (for instance EAX is reloaded in every round, or EDX is not 0 so `div` faults differently), or the output loop's counter never reaches 0 (it lives in the scratch dword and must be decremented there, since a call destroys ECX).

If the whole picture is right but DRAW_X is off after a string, check whether TEXT wrote DRAW_X itself (it must not: GLYPH advances it). If DRAW_STR draws one character and stops, the scratch pointer was not incremented in memory. If the second of two DRAW_STR calls draws nothing, DRAW_STR wrote TXT_PTR (it must only read it). If a `C!` line follows a DRAW_NUM call, the pushes and pops do not balance (ESP differs).

## 8. Pitfalls

- **Stubs**: stub 1's address bytes must equal the ruler's address of the DRAW_NUM body; re-check it every time DRAW_STR changes size. A wrong stub jumps into the middle of another instruction (the report is a crash or garbage).
- **Callers use 0x8A00 and 0x8A08**, which are the stubs. Do not put code at 0x8A08: it is the second stub.
- **Everything is lost at a call** (R-CONV-REGS): after DRAW_CHAR the pointer, the digit count and the number are gone from the registers. The string pointer lives in the scratch dword 0 (a copy of TXT_PTR), the count in the scratch dword (DRAW_NUM), the digits on the stack.
- **EAX must hold a clean character**: use a zero-extending load (R-REG-LOAD-B), not a plain byte move that leaves old high bits (DRAW_CHAR may index a table with the whole of EAX). For the digit, the value after `pop` is a remainder 0-9 with clean upper bits; adding to AL is then enough.
- **Unsigned division with EDX = 0.** `xor edx, edx` (R-XOR-RR) before every `div`; never `cdq` / `idiv` (0x80000000 and 0xFFFFFFFF are tested).
- **Do-while for the digits**: the zero gives "0". Test the quotient after the division, not before.
- **Push and pop balance**: exactly ECX pushes and ECX pops; ESP must be the same on return.
- **The string pointer lives in the scratch dword 0**, not in TXT_PTR: DRAW_STR copies TXT_PTR there at entry and advances the copy. (Writing TXT_PTR would also pass, since its value afterwards is not compared, but the plan does not need to.)
- **The scratch dword is yours alone.** TEXT is called from HUD modules that keep their own state in their own blocks.
- **TEXT must not write DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE** or any pixel: GLYPH does that.
- Do not use EBP except in call sequences (R-CONV-EBP); no x87; do not touch the direction flag.

## 9. Not specified

From DESIGN section 14 (v0.4): **TXT_PTR after TEXT is not specified** (the tests set it again before every DRAW_STR; the plan leaves it unchanged anyway, see section 3). Everything else in the drawing globals is compared exactly, and so is every pixel. The registers and flags on return and the scratch block 0x5280-0x52BF are not compared.
