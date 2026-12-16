# Coverage of cards/REFERENCE.md by tests/refcard

Written by the card-verifier. Regenerate the table with `tools/refcheck --coverage`.

## How the card is checked

The ground truth is the emulated CPU (v86 0.4.0), driven by `tools/run`. Every snippet is typed in hex by hand from the bytes on the card, its effect is predicted from the
instruction's meaning (never from its bytes) and the machine's result is compared with the prediction.

- `tools/refcheck --quiet`: builds the test image (own boot sector `boot.hex`, driver `driver.hex`, real-mode routines `r16.hex` and `r16b.hex`, the snippet records), runs all
  snippets, prints failures and a summary. The driver sets registers, runs the snippet and prints `idx EAX EBX ECX EDX ESI EDI EFL ESP [watched dwords]`.
  Registers and flags the snippet does not list must be unchanged.
- `tools/refcheck --text-checks`: formula checks on the card text (every cell of every regular table against its stated formula, the jump tables, the ruler arithmetic,
  the ASCII chart, the section 1 address and byte columns against DESIGN.md).
- `tools/refcheck --gen-tables`: regenerates `snippets/10-tables.snip` from the card text. The section 1 cells (entry call and jump sequences, stubs, globals, keys, tables,
  ports) and every cell of both R-JTAB tables are pasted verbatim and run as real code, so a typo in any of those cells fails a run.
- `tools/refcheck --examples`: every backticked plain-hex example in the card must occur byte for byte in a snippet, `r16.hex`, `r16b.hex` or a `place`.
- `tools/refcheck --coverage`: the table below.

Mutation test: a copy of the card with a wrong CALL ModR/M byte, a wrong store opcode in a global's row, a wrong KEYS_HIT address byte and a wrong R-JTAB cell was checked
with `REFCHECK_CARD` and `REFCHECK_SNIPDIR` pointing at the copy: the snippet run failed 4 snippets (one per mutation) and `--text-checks` failed 6 checks. Both detect all four.

Files:
- `snippets/01-rr.snip`: 69 snippets
- `snippets/02-abs.snip`: 40 snippets
- `snippets/03-regmem.snip`: 79 snippets
- `snippets/04-imm.snip`: 137 snippets
- `snippets/05-stack-str.snip`: 124 snippets
- `snippets/06-flow.snip`: 27 snippets
- `snippets/07-x87.snip`: 39 snippets
- `snippets/08-ports-special.snip`: 24 snippets
- `snippets/10-tables.snip`: 613 snippets
- `snippets/11-r16.snip`: 2 snippets
- `snippets/12-variants.snip`: 2 snippets
- `snippets/13-prose.snip`: 20 snippets
- `snippets/14-examples.snip`: 53 snippets
- `boot.hex`, `driver.hex`, `r16.hex`, `r16b.hex`: hand-typed machine code of the test image (comments after `#`).

## Result

- Card ids: 429. Named by at least one snippet or text check: 427. Not run: R-CONV-HEX, R-PROBE-BISECT (below).
- Snippets: 1229, failing: 0. Text checks: 33, failing: 0. Mismatches between the card and the CPU: none found.
- Card examples (backticked plain hex): 250, of which 247 run byte for byte. The other three are not code sequences or cannot run as written (below).

## Not run

| id or example | reason |
|---|---|
| R-CONV-HEX | A file-format rule for the program files (hex digits and whitespace only, one instruction per line, `CC` filler). It is not a CPU property; `tools/build lint` checks it. |
| R-PROBE-BISECT | A debugging method (put the probe halfway, move it), not bytes. The probe bytes it relies on (R-PROBE-RET, R-PROBE-HANG, R-PROBE-CC, R-PROBE-FILL) are run. |
| example `E5 E7 ED EF` (R-WARN-DWORDIO) | A list of four opcodes the card says not to use; the opcodes are run one at a time in `08-ports-special.snip` (dword in and out forms). |
| example `E4 E6 EC EE` (R16-SAME, R-WARN-DWORDIO) | A list of four opcodes; each is run on its own (32-bit: `08-ports-special.snip`; real mode: `r16.hex` EC, EE and `r16b.hex` E4, E6). |
| example `EA 52 7C 08 00` (R16-FARJMP) | Jumps to selector 8 offset 0x7C52, which lies in the middle of the boot sector's own disk loop, so it cannot run as written. The same form `EA <off16> <sel16>` with offset 0x7C89 is what `boot.hex` executes to enter protected mode, and a bad operand order would fail the boot. |

## Deliberate departures from the brief (also in the final report)

- Table cells of section 1 and R-JTAB are pasted by a generator, not retyped.
- The test image has its own boot sector and 7 extra floppy tracks instead of `tools/build image` (its 18432-byte limit is too small for the snippets).
- A few expectations are arithmetic expressions (for example `$P(0x4008)`); the x87 sine values come from Python's `math.sin`.
- The card's R-JEX example is placed at 0xC100 instead of 0x8400.
- Hand-typed probes that are not on the card: `sidt`/`sgdt` read-backs (real and protected mode), and the bodies behind the SYS, PRESENT, TEXT and SOUND stubs.

## Platform observations (not card errors)

- SeaBIOS int 13h refuses a read that crosses a 64 KB boundary.
- v86 ignores the top base byte of a 16-bit `lgdt` (both 0xFF and 0x01 boot).
- v86 does not return the bits 0 and 1 written to port 0x61 (bit 4 toggles).
- v86 ignores the real-mode IDTR base for `int` dispatch (it uses the table at 0).
- Entering a snippet with IF=1 can deliver a pending IRQ and crash; the CLI test masks the PIC first. One full run showed a single failure of `cli-clears-if`
  that did not come back in more than 30 further runs (hypothesis: the same pending-IRQ race).
- The PIC master mask after boot is 0xB8.

## Per-id table (snippet count, snippet files, text checks)

| id | snippets | files | text checks |
|---|---|---|---|
| R-USE-LE | 1 | 14 | 1 |
| R-USE-FORMAT | 3 | 13,14 | 0 |
| R-USE-MODRM | 5 | 13 | 0 |
| R-USE-SIB | 2 | 13 | 0 |
| R-USE-NOTATION | 0 | - | 1 |
| R-CONV-CALL | 40 | 06,10 | 0 |
| R-CONV-JMP | 40 | 06,10 | 0 |
| R-CONV-STUB | 22 | 10 | 0 |
| R-CONV-EBP | 1 | 13 | 0 |
| R-CONV-REGS | 1 | 13 | 0 |
| R-CONV-FLAGS | 1 | 07 | 0 |
| R-CONV-PARAM | 1 | 13 | 0 |
| R-CONV-HEX | 0 | - | 0 |
| R-ENT-MAIN-MAIN | 2 | 10 | 0 |
| R-ENT-TESTRUN-RUN | 2 | 10 | 0 |
| R-ENT-SYS-PUTC | 2 | 10 | 0 |
| R-ENT-SYS-HEX32 | 2 | 10 | 0 |
| R-ENT-SYS-DUMP | 2 | 10 | 0 |
| R-ENT-SYS-HALT | 2 | 10 | 0 |
| R-ENT-PRESENT-COPY | 2 | 10 | 0 |
| R-ENT-PRESENT-PACE_INIT | 2 | 10 | 0 |
| R-ENT-PRESENT-WAIT_TICK | 2 | 10 | 0 |
| R-ENT-INPUT-INPUT | 2 | 10 | 0 |
| R-ENT-PALETTE-PALETTE | 2 | 10 | 0 |
| R-ENT-MATH-MATH | 2 | 10 | 0 |
| R-ENT-SHADE-SHADE | 2 | 10 | 0 |
| R-ENT-GLYPH-DRAW_CHAR | 2 | 10 | 0 |
| R-ENT-RECT-FILL_RECT | 2 | 10 | 0 |
| R-ENT-TEXT-DRAW_STR | 2 | 10 | 0 |
| R-ENT-TEXT-DRAW_NUM | 2 | 10 | 0 |
| R-ENT-TEX_STONE-FILL | 2 | 10 | 0 |
| R-ENT-TEX_BRICK-FILL | 2 | 10 | 0 |
| R-ENT-TEX_WOOD-FILL | 2 | 10 | 0 |
| R-ENT-TEX_MOSS-FILL | 2 | 10 | 0 |
| R-ENT-TEX_CRYSTAL-FILL | 2 | 10 | 0 |
| R-ENT-TEX_GATE-FILL | 2 | 10 | 0 |
| R-ENT-TEX_GATE_OPEN-FILL | 2 | 10 | 0 |
| R-ENT-BACKGROUND-BACKGROUND | 2 | 10 | 0 |
| R-ENT-RAY_SETUP-RAY_SETUP | 2 | 10 | 0 |
| R-ENT-RAY_DDA-RAY_DDA | 2 | 10 | 0 |
| R-ENT-COLUMN_DRAW-COLUMN_DRAW | 2 | 10 | 0 |
| R-ENT-RENDER_FRAME-RENDER_FRAME | 2 | 10 | 0 |
| R-ENT-CAMERA-CAMERA | 2 | 10 | 0 |
| R-ENT-MOVE-MOVE | 2 | 10 | 0 |
| R-ENT-MINE-TOUCH | 2 | 10 | 0 |
| R-ENT-LEVEL_INIT-LEVEL_INIT | 2 | 10 | 0 |
| R-ENT-MINIMAP-MINIMAP | 2 | 10 | 0 |
| R-ENT-HUD_PLAY-HUD_PLAY | 2 | 10 | 0 |
| R-ENT-HUD_TITLE-HUD_TITLE | 2 | 10 | 0 |
| R-ENT-HUD_ESCAPED-HUD_ESCAPED | 2 | 10 | 0 |
| R-ENT-SOUND-BEEP | 2 | 10 | 0 |
| R-ENT-SOUND-TICK | 2 | 10 | 0 |
| R-STUB-SYS | 8 | 10 | 0 |
| R-STUB-PRESENT | 6 | 10 | 0 |
| R-STUB-TEXT | 4 | 10 | 0 |
| R-STUB-SOUND | 4 | 10 | 0 |
| R-GLB-FONT_PTR | 4 | 10 | 0 |
| R-GLB-FRAME | 4 | 10 | 0 |
| R-GLB-STATE | 4 | 10 | 0 |
| R-GLB-CRYSTALS | 4 | 10 | 0 |
| R-GLB-CRYSTALS_TOTAL | 4 | 10 | 0 |
| R-GLB-GATE_OPEN | 4 | 10 | 0 |
| R-GLB-SHOW_MAP | 4 | 10 | 0 |
| R-GLB-SOUND_LEFT | 4 | 10 | 0 |
| R-GLB-POS_X | 4 | 10 | 0 |
| R-GLB-POS_Y | 4 | 10 | 0 |
| R-GLB-ANGLE | 4 | 10 | 0 |
| R-GLB-DIR_X | 4 | 10 | 0 |
| R-GLB-DIR_Y | 4 | 10 | 0 |
| R-GLB-PLANE_X | 4 | 10 | 0 |
| R-GLB-PLANE_Y | 4 | 10 | 0 |
| R-GLB-PACE_LAST | 4 | 10 | 0 |
| R-GLB-COL | 4 | 10 | 0 |
| R-GLB-RAY_DIR_X | 4 | 10 | 0 |
| R-GLB-RAY_DIR_Y | 4 | 10 | 0 |
| R-GLB-DELTA_X | 4 | 10 | 0 |
| R-GLB-DELTA_Y | 4 | 10 | 0 |
| R-GLB-SIDE_X | 4 | 10 | 0 |
| R-GLB-SIDE_Y | 4 | 10 | 0 |
| R-GLB-STEP_X | 4 | 10 | 0 |
| R-GLB-STEP_Y | 4 | 10 | 0 |
| R-GLB-MAP_X | 4 | 10 | 0 |
| R-GLB-MAP_Y | 4 | 10 | 0 |
| R-GLB-HIT_SIDE | 4 | 10 | 0 |
| R-GLB-HIT_CELL | 4 | 10 | 0 |
| R-GLB-PERP_DIST | 4 | 10 | 0 |
| R-GLB-LINE_H | 4 | 10 | 0 |
| R-GLB-TEX_X | 4 | 10 | 0 |
| R-GLB-DRAW_X | 4 | 10 | 0 |
| R-GLB-DRAW_Y | 4 | 10 | 0 |
| R-GLB-DRAW_COLOR | 4 | 10 | 0 |
| R-GLB-DRAW_SCALE | 4 | 10 | 0 |
| R-GLB-TXT_PTR | 4 | 10 | 0 |
| R-GLB-RECT_W | 4 | 10 | 0 |
| R-GLB-RECT_H | 4 | 10 | 0 |
| R-GLB-BOOT_DRIVE | 5 | 10 | 0 |
| R-KEY-ESC | 4 | 10 | 0 |
| R-KEY-W | 4 | 10 | 0 |
| R-KEY-A | 4 | 10 | 0 |
| R-KEY-S | 4 | 10 | 0 |
| R-KEY-D | 4 | 10 | 0 |
| R-KEY-M | 4 | 10 | 0 |
| R-KEY-ENTER | 4 | 10 | 0 |
| R-KEY-SPACE | 4 | 10 | 0 |
| R-KEY-UP | 4 | 10 | 0 |
| R-KEY-DOWN | 4 | 10 | 0 |
| R-KEY-LEFT | 4 | 10 | 0 |
| R-KEY-RIGHT | 4 | 10 | 0 |
| R-TBL-MAP | 3 | 10 | 0 |
| R-TBL-CAMX | 3 | 10 | 0 |
| R-TBL-SIN | 3 | 10 | 0 |
| R-TBL-SHADE | 3 | 10 | 0 |
| R-TBL-BACKBUF | 3 | 10 | 0 |
| R-TBL-VGA | 3 | 10 | 0 |
| R-TBL-TEX1 | 3 | 10 | 0 |
| R-TBL-TEX2 | 3 | 10 | 0 |
| R-TBL-TEX3 | 3 | 10 | 0 |
| R-TBL-TEX4 | 3 | 10 | 0 |
| R-TBL-TEX5 | 3 | 10 | 0 |
| R-TBL-TEX6 | 3 | 10 | 0 |
| R-TBL-TEX7 | 3 | 10 | 0 |
| R-TBL-LEVEL | 3 | 10 | 0 |
| R-TBL-FIXTURE | 3 | 10 | 0 |
| R-TBL-DESCRIPTOR | 3 | 10 | 0 |
| R-TBL-IDT | 2 | 10 | 0 |
| R-TBL-GLOBALS | 3 | 10 | 0 |
| R-TBL-KEYS | 3 | 10 | 0 |
| R-TBL-KEYS_HIT | 3 | 10 | 0 |
| R-TBL-STACK_TOP | 3 | 10 | 0 |
| R-PORT-40 | 2 | 08,10 | 0 |
| R-PORT-42 | 2 | 08,10 | 0 |
| R-PORT-43 | 3 | 08,10 | 0 |
| R-PORT-60 | 3 | 08,10 | 0 |
| R-PORT-61 | 4 | 08,10 | 0 |
| R-PORT-64 | 2 | 08,10 | 0 |
| R-PORT-3C8 | 2 | 08,10 | 0 |
| R-PORT-3C9 | 2 | 08,10 | 0 |
| R-PORT-3F8 | 2 | 08,10 | 0 |
| R-PORT-3FD | 2 | 08,10 | 0 |
| R-MOV-RR | 25 | 01 | 0 |
| R-ADD-RR | 2 | 01 | 0 |
| R-SUB-RR | 3 | 01,14 | 0 |
| R-CMP-RR | 8 | 01,14 | 0 |
| R-AND-RR | 2 | 01 | 0 |
| R-OR-RR | 2 | 01 | 0 |
| R-XOR-RR | 3 | 01,04 | 0 |
| R-ADC-RR | 4 | 01 | 0 |
| R-SBB-RR | 4 | 01 | 0 |
| R-TEST-RR | 5 | 01,06 | 0 |
| R-MOV8-RR | 7 | 01 | 0 |
| R-ADD8-RR | 1 | 01 | 0 |
| R-SUB8-RR | 1 | 01 | 0 |
| R-CMP8-RR | 2 | 01 | 0 |
| R-AND8-RR | 1 | 01 | 0 |
| R-OR8-RR | 1 | 01 | 0 |
| R-XOR8-RR | 1 | 01 | 0 |
| R-TEST8-RR | 3 | 01 | 0 |
| R-MEM-RULE | 4 | 03,05,13 | 0 |
| R-MEM-ESP | 5 | 05,13,14 | 0 |
| R-MEM-EBP | 4 | 05 | 0 |
| R-ABS-LOAD-EAX | 2 | 02,13 | 0 |
| R-ABS-STORE-EAX | 2 | 02,13 | 0 |
| R-ABS-LOAD-AL | 1 | 02 | 0 |
| R-ABS-STORE-AL | 1 | 02 | 0 |
| R-ABS-LOAD | 4 | 02,05,13,14 | 0 |
| R-ABS-STORE | 2 | 02,14 | 0 |
| R-ABS-LOAD-B | 2 | 02,14 | 0 |
| R-ABS-STORE-B | 2 | 02,14 | 0 |
| R-ABS-MOVZX-B | 2 | 02,14 | 0 |
| R-ABS-MOVZX-W | 1 | 02 | 0 |
| R-ABS-MOVSX-B | 2 | 02,14 | 0 |
| R-ABS-MOVSX-W | 2 | 02,14 | 0 |
| R-ABS-MOV-IMM32 | 2 | 02,13 | 0 |
| R-ABS-MOV-IMM8 | 2 | 02,08 | 0 |
| R-ABS-ALU-IMM8 | 4 | 02 | 0 |
| R-ABS-ALU-IMM32 | 3 | 02 | 0 |
| R-ABS-ALU-IMM8-B | 2 | 02 | 0 |
| R-ABS-INC | 1 | 02 | 0 |
| R-ABS-DEC | 1 | 02 | 0 |
| R-ABS-ALU-LOAD | 4 | 02 | 0 |
| R-ABS-F7 | 7 | 02,14 | 0 |
| R-ABS-IMUL | 2 | 02 | 0 |
| R-ABS-TEST-B | 2 | 02 | 0 |
| R-ABS-TEST | 2 | 02 | 0 |
| R-REG-LOAD | 3 | 03,14 | 0 |
| R-REG-STORE | 2 | 03,14 | 0 |
| R-REG-LOAD-B | 2 | 03,14 | 0 |
| R-REG-STORE-B | 2 | 03,14 | 0 |
| R-DISP-LOAD | 3 | 03,14 | 0 |
| R-DISP-STORE | 2 | 03,14 | 0 |
| R-DISP-MOVZX-B | 2 | 03,14 | 0 |
| R-DISP-MOVZX-W | 2 | 03,14 | 0 |
| R-DISP-MOVSX-B | 1 | 03 | 0 |
| R-DISP-STORE-B | 2 | 03,14 | 0 |
| R-DISP-MOV-IMM32 | 2 | 03,14 | 0 |
| R-DISP-MOV-IMM8 | 2 | 03,14 | 0 |
| R-DISP-ALU-IMM8 | 3 | 03,13 | 0 |
| R-DISP-ALU-IMM8-B | 2 | 03 | 0 |
| R-DISP-ALU-LOAD | 3 | 03,14 | 0 |
| R-SIB0-LOAD | 10 | 03,13,14 | 0 |
| R-SIB0-STORE | 5 | 03,14 | 0 |
| R-SIB0-MOVZX-B | 5 | 03,14 | 0 |
| R-SIB0-STORE-B | 4 | 03,14 | 0 |
| R-SIB2-LOAD | 9 | 03,14 | 0 |
| R-SIB2-STORE | 3 | 03,14 | 0 |
| R-SIB2-MOVZX-B | 3 | 03,14 | 0 |
| R-SIB2-STORE-B | 2 | 03,14 | 0 |
| R-SIB1-LOAD | 8 | 03 | 0 |
| R-SIB1-STORE | 3 | 03,14 | 0 |
| R-SIB1-MOVZX-B | 2 | 03 | 0 |
| R-SIB1-STORE-B | 1 | 03 | 0 |
| R-LEA-DISP | 3 | 03,14 | 0 |
| R-LEA-SIB1 | 1 | 03 | 0 |
| R-LEA-SIB2 | 10 | 03 | 0 |
| R-LEA-SIB0 | 1 | 03 | 0 |
| R-MOV-IMM32 | 5 | 04,13,14 | 0 |
| R-MOV-IMM8 | 2 | 04,13 | 0 |
| R-ALU-IMM8 | 18 | 04,14 | 0 |
| R-ALU-IMM32 | 17 | 04,14 | 0 |
| R-ADD-IMM8 | 3 | 04,05 | 0 |
| R-ADD-IMM32 | 2 | 04,05 | 0 |
| R-OR-IMM8 | 3 | 04,05 | 0 |
| R-OR-IMM32 | 1 | 04 | 0 |
| R-ADC-IMM8 | 3 | 04,05 | 0 |
| R-ADC-IMM32 | 1 | 04 | 0 |
| R-SBB-IMM8 | 3 | 04,05 | 0 |
| R-SBB-IMM32 | 1 | 04 | 0 |
| R-AND-IMM8 | 3 | 04,05 | 0 |
| R-AND-IMM32 | 2 | 04,14 | 0 |
| R-SUB-IMM8 | 3 | 04,05 | 0 |
| R-SUB-IMM32 | 2 | 04,05 | 0 |
| R-XOR-IMM8 | 3 | 04,05 | 0 |
| R-XOR-IMM32 | 1 | 04 | 0 |
| R-CMP-IMM8 | 10 | 04,05,14 | 0 |
| R-CMP-IMM32 | 8 | 04,14 | 0 |
| R-ADD-EAX-IMM | 1 | 04 | 0 |
| R-ADD-AL-IMM | 1 | 04 | 0 |
| R-OR-EAX-IMM | 1 | 04 | 0 |
| R-OR-AL-IMM | 2 | 04,08 | 0 |
| R-ADC-EAX-IMM | 1 | 04 | 0 |
| R-ADC-AL-IMM | 1 | 04 | 0 |
| R-SBB-EAX-IMM | 1 | 04 | 0 |
| R-SBB-AL-IMM | 1 | 04 | 0 |
| R-AND-EAX-IMM | 1 | 04 | 0 |
| R-AND-AL-IMM | 1 | 04 | 0 |
| R-SUB-EAX-IMM | 1 | 04 | 0 |
| R-SUB-AL-IMM | 1 | 04 | 0 |
| R-XOR-EAX-IMM | 1 | 04 | 0 |
| R-XOR-AL-IMM | 1 | 04 | 0 |
| R-CMP-EAX-IMM | 1 | 04 | 0 |
| R-CMP-AL-IMM | 1 | 04 | 0 |
| R-SHL-IMM | 4 | 04,05 | 0 |
| R-SHL-1 | 2 | 04 | 0 |
| R-SHL-CL | 4 | 04,05 | 0 |
| R-SHR-IMM | 5 | 04,05 | 0 |
| R-SHR-1 | 1 | 04 | 0 |
| R-SHR-CL | 1 | 04 | 0 |
| R-SAR-IMM | 2 | 04 | 0 |
| R-SAR-1 | 4 | 04,05 | 0 |
| R-SAR-CL | 1 | 04 | 0 |
| R-NOT | 3 | 04,05 | 0 |
| R-NEG | 5 | 04,05 | 0 |
| R-MUL | 8 | 04,05 | 0 |
| R-IMUL1 | 9 | 04,05 | 0 |
| R-DIV | 8 | 04,05 | 0 |
| R-IDIV | 7 | 04,05 | 0 |
| R-IMUL2 | 5 | 04,05 | 0 |
| R-IMUL3-8 | 1 | 04 | 0 |
| R-IMUL3-32 | 1 | 04 | 0 |
| R-CDQ | 8 | 04,05 | 0 |
| R-SHRD-IMM | 16 | 04,05,13 | 0 |
| R-SHRD-CL | 3 | 04,05 | 0 |
| R-SHLD-IMM | 16 | 04,05 | 0 |
| R-SHLD-CL | 3 | 04,05 | 0 |
| R-MOVZX-B | 6 | 04 | 0 |
| R-MOVZX-W | 7 | 04,05,14 | 0 |
| R-MOVSX-B | 7 | 04,05,14 | 0 |
| R-MOVSX-W | 7 | 04,05,14 | 0 |
| R-INC | 4 | 05 | 0 |
| R-DEC | 4 | 05 | 0 |
| R-PUSH | 3 | 05 | 0 |
| R-POP | 2 | 05 | 0 |
| R-PUSHAD | 3 | 05 | 0 |
| R-POPAD | 3 | 05 | 0 |
| R-PUSHFD | 2 | 05,08 | 0 |
| R-POPFD | 3 | 05,08 | 0 |
| R-CLD | 2 | 05 | 0 |
| R-STOSB | 1 | 05 | 0 |
| R-STOSD | 1 | 05 | 0 |
| R-LODSB | 1 | 05 | 0 |
| R-LODSD | 2 | 05 | 0 |
| R-MOVSB | 1 | 05 | 0 |
| R-MOVSD | 1 | 05 | 0 |
| R-REP-STOSB | 4 | 05 | 0 |
| R-REP-STOSD | 1 | 05 | 0 |
| R-REP-MOVSB | 1 | 05 | 0 |
| R-REP-MOVSD | 3 | 05 | 0 |
| R-IN-IMM | 5 | 08 | 0 |
| R-IN-EAX-IMM | 1 | 08 | 0 |
| R-OUT-IMM | 3 | 08 | 0 |
| R-OUT-EAX-IMM | 1 | 08 | 0 |
| R-IN-DX | 2 | 08 | 0 |
| R-IN-EAX-DX | 1 | 08 | 0 |
| R-OUT-DX | 3 | 08 | 0 |
| R-OUT-EAX-DX | 1 | 08 | 0 |
| R-PORT-DX | 5 | 08,14 | 0 |
| R-TEST-AL-IMM | 4 | 04,06 | 0 |
| R-TEST-EAX-IMM | 1 | 04 | 0 |
| R-TEST-B-IMM | 3 | 04 | 0 |
| R-TEST-R-IMM | 2 | 04 | 0 |
| R-SETB | 3 | 05 | 0 |
| R-SETAE | 2 | 05 | 0 |
| R-SETE | 3 | 05 | 0 |
| R-SETNE | 2 | 05 | 0 |
| R-SETBE | 3 | 05 | 0 |
| R-SETA | 3 | 05 | 0 |
| R-SETS | 2 | 05 | 0 |
| R-SETNS | 2 | 05 | 0 |
| R-SETL | 4 | 05 | 0 |
| R-SETGE | 4 | 05 | 0 |
| R-SETLE | 5 | 05 | 0 |
| R-SETG | 5 | 05 | 0 |
| R-X87-FNINIT | 30 | 07,14 | 0 |
| R-X87-FLDPI | 28 | 07 | 0 |
| R-X87-FADD | 27 | 07 | 0 |
| R-X87-FILD | 33 | 07,14 | 0 |
| R-X87-FIMUL | 28 | 07 | 0 |
| R-X87-FIDIV | 29 | 07 | 0 |
| R-X87-FISTP | 34 | 07,14 | 0 |
| R-X87-FMULP | 27 | 07 | 0 |
| R-X87-FSIN | 25 | 07 | 0 |
| R-X87-FNSTENV | 5 | 07 | 0 |
| R-X87-FISTP-SIB | 2 | 07 | 0 |
| R-CALL-SEQ | 43 | 06,10,13 | 0 |
| R-JMP-SEQ | 40 | 06,10 | 0 |
| R-CALL-EBP | 2 | 06,13 | 0 |
| R-JMP-EBP | 1 | 06 | 0 |
| R-RET | 2 | 06 | 0 |
| R-JMP-SHORT | 131 | 06,08,10 | 0 |
| R-LOOP | 130 | 06,10 | 0 |
| R-HLT | 1 | 08 | 0 |
| R-CLI | 2 | 08 | 0 |
| R-NOP | 3 | 08 | 0 |
| R-INT3 | 3 | 08 | 0 |
| R-SELFJMP | 2 | 08 | 0 |
| R-LONGJCC | 6 | 06,14 | 0 |
| R-JB | 10 | 06,14 | 0 |
| R-JAE | 7 | 06 | 0 |
| R-JE | 12 | 06 | 0 |
| R-JNE | 11 | 06 | 0 |
| R-JBE | 7 | 06 | 0 |
| R-JA | 7 | 06 | 0 |
| R-JS | 8 | 06 | 0 |
| R-JNS | 9 | 06 | 0 |
| R-JL | 7 | 06 | 0 |
| R-JGE | 7 | 06 | 0 |
| R-JLE | 7 | 06 | 0 |
| R-JG | 7 | 06 | 0 |
| R-WARN-66 | 3 | 13,14 | 0 |
| R-WARN-E8 | 3 | 13 | 0 |
| R-WARN-IMM8 | 5 | 02,04 | 0 |
| R-WARN-BYTEREG | 3 | 13 | 0 |
| R-WARN-DWORDIO | 5 | 08 | 0 |
| R-WARN-DIR | 3 | 13 | 0 |
| R-WARN-ESPEBP | 1 | 13 | 0 |
| R16-NOTE | 1 | 11 | 0 |
| R16-SAME | 1 | 11 | 0 |
| R16-SEG-LOAD | 2 | 11 | 0 |
| R16-MOV-IMM16 | 2 | 11 | 0 |
| R16-MOV-IMM8 | 2 | 11 | 0 |
| R16-XOR | 2 | 11 | 0 |
| R16-INT | 2 | 11 | 0 |
| R16-JCC | 2 | 11 | 0 |
| R16-OUT-DX | 1 | 11 | 0 |
| R16-IN-DX | 1 | 11 | 0 |
| R16-LOAD-WORD | 2 | 11 | 0 |
| R16-STORE-WORD | 2 | 11 | 0 |
| R16-LOAD-BYTE | 2 | 11 | 0 |
| R16-STORE-BYTE | 2 | 11 | 0 |
| R16-STORE-SEG | 2 | 11 | 0 |
| R16-LOAD-AX | 2 | 11 | 0 |
| R16-STORE-AX | 2 | 11 | 0 |
| R16-LOAD-AL | 2 | 11 | 0 |
| R16-STORE-AL | 2 | 11 | 0 |
| R16-LGDT | 3 | 11,12 | 0 |
| R16-LIDT | 2 | 11 | 0 |
| R-LGDT | 2 | 08,14 | 0 |
| R-LIDT | 2 | 08,14 | 0 |
| R16-MOV-EAX-CR0 | 1 | 11 | 0 |
| R16-MOV-CR0-EAX | 1 | 11 | 0 |
| R16-OR-AL | 1 | 11 | 0 |
| R16-OR-AX-IMM8 | 2 | 11 | 0 |
| R16-OR-AX-IMM16 | 2 | 11 | 0 |
| R16-FARJMP | 1 | 11 | 0 |
| R16-PFX-66 | 1 | 11 | 0 |
| R16-PFX-67 | 1 | 11 | 0 |
| R-JREL | 258 | 06,08,10 | 0 |
| R-JTAB | 257 | 06,07,10 | 0 |
| R-STR-1 | 0 | - | 1 |
| R-STR-2 | 0 | - | 1 |
| R-STR-3 | 0 | - | 1 |
| R-STR-4 | 0 | - | 1 |
| R-STR-5 | 0 | - | 1 |
| R-STR-6 | 0 | - | 1 |
| R-STR-7 | 0 | - | 1 |
| R-PROBE-RET | 1 | 08 | 0 |
| R-PROBE-HANG | 1 | 08 | 0 |
| R-PROBE-CC | 1 | 08 | 0 |
| R-PROBE-BISECT | 0 | - | 0 |
| R-PROBE-FILL | 3 | 08 | 0 |
| R-USE-REGS | 0 | - | 1 |
| R-RR-TABLE | 49 | 01,13 | 2 |
| R-MEM-MODRM | 2 | 03 | 1 |
| R-MEM-DISP | 20 | 03 | 1 |
| R-SIB-NOBASE | 19 | 03 | 1 |
| R-SIB-BASE | 34 | 03 | 4 |
| R-ABS-REGS | 10 | 02 | 1 |
| R-REGOP-TABLE | 8 | 04,05 | 1 |
| R-ALU-IMM-TABLE | 35 | 04,05 | 1 |
| R-SHIFT-TABLE | 11 | 04,05 | 1 |
| R-F7-TABLE | 34 | 04,05 | 1 |
| R-MOVX-TABLE | 22 | 04,05 | 1 |
| R16-SEG-TABLE | 1 | 11 | 1 |
| R16-IMM-TABLE | 1 | 11 | 1 |
| R16-MEM-TABLE | 1 | 11 | 1 |
| R-JTAB-TABLES | 254 | 10 | 1 |
| R-JEX | 2 | 06 | 1 |
| R-ASCII-NL | 0 | - | 1 |
| R-SHRD-TABLE | 36 | 04,05 | 1 |
