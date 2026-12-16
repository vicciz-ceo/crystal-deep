# T01 TESTRUN: the test driver (test images only)

**What it is for.** TESTRUN is not part of the game. In every test image it sits in MAIN's slot and runs a list of 16-byte commands (the test descriptor, written by `tools/model`): set memory, call the module under test with chosen registers, dump memory to the serial port, copy the picture to the screen, and synchronise with the test runner for screenshots and key presses. It also checks that every called routine keeps the rules (ESP, direction flag, x87 stack) and recovers when one does not.

| | |
|---|---|
| Module | T01 TESTRUN (takes MAIN's slot; M01 MAIN replaces it in the game image) |
| Wave | 0 (pilot; needs M00 BOOT and M02 SYS to have passed) |
| File | `src/T01.hex` |
| Slot | 0x7E00 to 0x81FF (1,024 bytes; SYS starts at 0x8200) |
| Size | at most 1,024 bytes (the plan needs about 820) |
| Scratch block | R-SCR-TESTRUN: 0x5800-0x58FF (256 bytes), first dword `00 58 00 00`. The fixtures' own scratch (0x5900-0x5FFF) is never used by TESTRUN. |

## 1. Entry

One entry, `RUN` (R-ENT-TESTRUN-RUN), at the first byte of the slot: address 0x7E00, bytes `00 7E 00 00`. BOOT jumps to it (R-ENT-MAIN-MAIN) in 32-bit mode with ESP = 0x9F000, DF clear, interrupts off, and BOOT's `P` has just been sent. TESTRUN is never called and never returns: it ends in SYS.HALT.

## 2. Inputs and outputs

### The test descriptor (R-TBL-DESCRIPTOR)

320 commands of 16 bytes from 0xB000 (address bytes `00 B0 00 00`) to 0xC3FF. Command n (n = 1 for the first, as in the test reports) starts at 0xB000 + 16 (n - 1): the first is at 0xB000, the 320th at 0xC3F0. Each command is four dwords, little-endian, unsigned:

| Offset in the command | Field | Meaning | Offset bytes for `[reg + disp32]` | Address of first command | Address of 320th command |
|---|---|---|---|---|---|
| +0 | op | which operation (below) | `[reg]` (no displacement) | 0xB000: `00 B0 00 00` | 0xC3F0: `F0 C3 00 00` |
| +4 | a | address, number or sync number | `04 00 00 00` | 0xB004: `04 B0 00 00` | 0xC3F4: `F4 C3 00 00` |
| +8 | b | value, source address or register value | `08 00 00 00` | 0xB008: `08 B0 00 00` | 0xC3F8: `F8 C3 00 00` |
| +12 | c | count or register value | `0C 00 00 00` | 0xB00C: `0C B0 00 00` | 0xC3FC: `FC C3 00 00` |

The command pointer (the address of the next command) lives in TESTRUN's scratch block. Every test ends with op 0 (END) or with an unknown op; the area after the last command is `CC` padding.

### TESTRUN's scratch block (dword k at 0x5800 + 4k, R-SCR-DWORD: only the first address byte changes)

| Dword | Address | Address bytes | Holds |
|---|---|---|---|
| 0 | 0x5800 | `00 58 00 00` | the target address of the CALL op (called with R-CALL-MEM) |
| 1 | 0x5804 | `04 58 00 00` | the saved ESP (restored with R-ESP-LOAD) |
| 2 | 0x5808 | `08 58 00 00` | the command pointer: the address of the next command, starts at 0xB000 |
| 3 | 0x580C | `0C 58 00 00` | ESP as it was right after the CALL returned |
| 4 | 0x5810 | `10 58 00 00` | EFLAGS right after the CALL returned |
| 5 | 0x5814 | `14 58 00 00` | the x87 tag word (low 16 bits, zero-extended) right after the CALL returned |
| 8..14 | 0x5820-0x583B | `20 58 00 00` | the 28-byte area `fnstenv` writes; its tag word is the dword at 0x5828 (`28 58 00 00`) |

Dwords 0 and 1 are the two the reference card's examples use (R-CALL-MEM reads dword 0, R-ESP-LOAD reads dword 1).

### Other memory and ports

| Name | Address | Address bytes | Size | Used for |
|---|---|---|---|---|
| BACKBUF (R-TBL-BACKBUF) | 0x20000 | `00 00 02 00` | 64,000 bytes | BLIT source |
| VGA (R-TBL-VGA) | 0xA0000 | `00 00 0A 00` | 64,000 bytes | BLIT destination |
| any address | from the descriptor | | | SET, SETB, FILL, COPY write; DUMP reads (the tests use 0x5900-0x5FFF and BACKBUF) |
| COM1 data, R-PORT-3F8 | 0x3F8 | `F8 03 00 00` | | SYS writes it; SYNC reads one byte |
| COM1 status, R-PORT-3FD | 0x3FD | `FD 03 00 00` | | SYNC polls bit 0 (a byte is waiting) |
| DAC index, R-PORT-3C8 | 0x3C8 | `C8 03 00 00` | | IDPAL writes 0 |
| DAC data, R-PORT-3C9 | 0x3C9 | `C9 03 00 00` | | IDPAL writes 768 values |

Every compare in TESTRUN is an equality or a zero test (op number, ESP, flag bits, tag word, loop counts): **JE / JNE**. There is no signed or ordered compare; the descriptor fields are unsigned.

## 3. Calls it makes

| Entry | CALL bytes (entry rows of REFERENCE.md section 1.1) | In | Preserves |
|---|---|---|---|
| SYS.PUTC | `BD 00 82 00 00 FF D5` | AL = byte | every register except EBP |
| SYS.HEX32 | `BD 08 82 00 00 FF D5` | EAX = number (sent as 8 uppercase hex digits) | every register except EBP |
| SYS.DUMP | `BD 10 82 00 00 FF D5` | ESI = address, ECX = count | every register except EBP |
| SYS.HALT | `BD 18 82 00 00 FF D5` (or the JUMP form `BD 18 82 00 00 FF E5`) | none | never returns |
| the CALL op's target | R-CALL-MEM with the address bytes `00 58 00 00` | see op 1 | nothing: **any register may change, ESP may even be wrong** |

SYS keeps every register except EBP, so after a SYS call EBX (the command address) and EAX/ECX/ESI you loaded for the next call are still valid.

## 4. What it does

### DESIGN.md section 9, quoted verbatim

> **TESTRUN** (test images only): sends `T` and a newline, then runs 16-byte commands from 0xB000 onward. Each command is four dwords: op, a, b, c.
> - 0 END: send `END` and a newline, then SYS.HALT.
> - 1 CALL: set EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0, then call address a. Afterwards, if ESP differs from its value before the call, or the direction flag is set, or the x87 tag word (from `fnstenv`) is not 0xFFFF: send `C! `, ESP, a space, EFLAGS, a space, the tag word (HEX32 each) and a newline, then restore ESP, `cld`, `fninit`, and go on.
> - 2 DUMP: send `D `, HEX32(a), `:` and a newline, then SYS.DUMP(ESI = a, ECX = b).
> - 3 COPY: copy c bytes from address b to address a.
> - 4 SET: store dword b at address a.
> - 5 SETB: store the low byte of b at address a.
> - 6 FILL: store the low byte of b in c bytes from address a.
> - 7 BLIT: copy 64,000 bytes from 0x20000 to 0xA0000.
> - 8 SYNC: send `S `, HEX32(a) and a newline, then wait until a byte arrives on COM1 (poll port 0x3FD bit 0, then read port 0x3F8). The runner performs the test's action for sync number a (screenshot, keys, a pause) and then sends `G`.
> - 9 IDPAL: program the 256 DAC entries so that every palette index shows as a different colour: port 0x3C8 = 0, then for i = 0–255: i & 63, i >> 6 and 0 to port 0x3C9. A screenshot then gives the exact palette index of every pixel: index = (R >> 2) + 64 × (G >> 2).
> - any other op: send `OP? `, HEX32(op) and a newline, then SYS.HALT.
>
> TESTRUN keeps its own state (the command pointer, the saved ESP) in its scratch block at 0x5800, since a called module may change every register. Its stack depth is the same at every CALL, so every `C!` line of a run shows the same saved ESP plus the fault (the test checks this). COPY and FILL are only used with a count of 1 or more. Its `T` follows BOOT's `P` on the same line (`BDFVPT`).

### The exact serial output of every op

(All hex numbers are 8 uppercase digits, sent with SYS.HEX32. `\n` is the byte 0x0A.)

| When | Serial text |
|---|---|
| start (before the first command) | `T\n` (so the whole stream begins `BDFVPT\n`) |
| op 0 END | `END\n`, then SYS.HALT's own `\nHALT\n`: together `END\n\nHALT\n` (TESTRUN sends no extra newline) |
| op 1 CALL, rules kept | nothing |
| op 1 CALL, a rule broken | `C! <ESP> <EFLAGS> <TAG>\n` |
| op 2 DUMP | `D <a>:\n`, then SYS.DUMP's text (`xx ` per byte, `\n` after every 16th byte, a final `\n` unless one was just sent; with b = 0 only the `D <a>:\n` line) |
| ops 3, 4, 5, 6, 7, 9 | nothing |
| op 8 SYNC | `S <a>\n`, then it waits for one byte |
| any other op | `OP? <op>\n` (with a space after the `?`), then SYS.HALT's `\nHALT\n` |

### The C! line

`C! ` ESP ` ` EFLAGS ` ` TAG `\n`: three numbers of 8 hex digits each, separated by single spaces.
- **ESP** = the value of ESP right after the called routine returned (before TESTRUN restores it).
- **EFLAGS** = the flags register at that moment (`pushfd`, `pop`): bit 1 is always set, bit 10 is the direction flag. Other bits are not specified.
- **TAG** = the low 16 bits of the tag word that `fnstenv` stored (zero-extended to 32 bits: `0000FFFF` when the x87 stack is empty, `00003FFF` with one value on it).
- It is printed when ESP differs from the saved ESP, or EFLAGS bit 10 is set, or TAG is not 0xFFFF. Whether or not a line is printed, TESTRUN recovers first (step 4.6: restores ESP from the saved value, `cld` and `fninit`) and prints afterwards from the captured values; DESIGN lists the recovery after the printing, but the serial output is identical. Then it goes on with the next command.

### In numbered steps

1. **Start**: send `T` and a newline (SYS.PUTC). Set the command pointer (scratch dword 2) to 0xB000.
2. **Loop**: load the command pointer into a register; load the op; add 16 to the command pointer (in memory); dispatch on the op. Handlers read their fields through the command address. Every handler ends by going back to the loop.
3. **END (0)**: send `E` `N` `D` `\n` (45 4E 44 0A), then jump to SYS.HALT.
4. **CALL (1)**:
   1. Store a (the target) at scratch dword 0.
   2. Read ESP (the form `8B F4`: `mov esi, esp`, allowed by R-WARN-ESPEBP) and store it at scratch dword 1. (ESP is 0x9F000 at every CALL: the loop pushes nothing.)
   3. Load c and b; set EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0 (load c first: EBX held the command address). Direction flag clear and the x87 stack empty.
   4. R-CALL-MEM with scratch dword 0: `mov ebp, [0x5800]`, `call ebp`.
   5. Right after the return, before anything else changes the state: `mov esi, esp` and store it (dword 3); `pushfd`, `pop eax`, store it (dword 4); `fnstenv [0x5820]`, load the word at 0x5828 with `movzx` and store it (dword 5).
   6. Recover, always: ESP = [0x5804] (R-ESP-LOAD), `cld`, `fninit`. (Doing it before the printing means the printing runs on the right stack with DF clear and the x87 empty.)
   7. If dword 3 differs from dword 1, or dword 4 has bit 10 (0x400) set, or dword 5 is not 0xFFFF: send `C! `, HEX32 of dwords 3, 4, 5 with single spaces between, and `\n`. Otherwise print nothing.
5. **DUMP (2)**: send `D`, a space; HEX32(a); `:`, newline; then SYS.DUMP with ESI = a and ECX = b.
6. **COPY (3)**: EDI = a, ESI = b, ECX = c, `cld`, `rep movsb`. Source and destination never overlap in the tests.
7. **SET (4)**: store the dword b at address a (a may be odd). **SETB (5)**: store the low byte of b at address a.
8. **FILL (6)**: EDI = a, AL = low byte of b, ECX = c, `cld`, `rep stosb`.
9. **BLIT (7)**: ESI = 0x20000, EDI = 0xA0000, ECX = 16,000, `cld`, `rep movsd` (16,000 dwords = 64,000 bytes).
10. **SYNC (8)**: send `S`, space, HEX32(a), newline. Then wait: EDX = 0x3FD; repeat `in al, dx`, `test al, 1` until bit 0 is set; EDX = 0x3F8; `in al, dx` (one byte, its value is ignored). No other delay: the runner does the screenshot and the keys, then sends `G`.
11. **IDPAL (9)**: port 0x3C8 = 0 (EDX = 0x3C8, AL = 0, `out`). EDX = 0x3C9. For i = 0 to 255: send i & 63, then i >> 6, then 0 to port 0x3C9 (768 writes in all).
12. **Any other op**: keep the op in a register that SYS preserves (EBX), send `O` `P` `?` space (4F 50 3F 20), HEX32(op), newline, then jump to SYS.HALT.

### Worked examples (real command records from the test, and what must happen)

**A. FILL, FILL, DUMP** (commands 1 to 3 of image `ops`, at 0xB000, 0xB010, 0xB020):

```
06 00 00 00  00 59 00 00  00 00 00 00  00 01 00 00    FILL 256 bytes at 0x5900 with 0x00
06 00 00 00  00 59 00 00  A5 00 00 00  20 00 00 00    FILL 32 bytes at 0x5900 with 0xA5
02 00 00 00  00 59 00 00  20 00 00 00  00 00 00 00    DUMP 32 bytes at 0x5900
```

The stream so far is `BDFVPT\n`; the DUMP adds `D 00005900:\n` and then `A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 A5 \n` twice (32 bytes: two full lines, no third newline).

**B. CALL REC** (command 18 of `ops`, at 0xB110): `01 00 00 00 | 00 A7 00 00 | 78 56 34 12 | F0 DE BC 9A` = op CALL, a = 0xA700 (REC), b = 0x12345678, c = 0x9ABCDEF0.

| Step | State |
|---|---|
| store a | [0x5800] = 0x0000A700 |
| save ESP | [0x5804] = 0x0009F000 |
| set registers | EAX = ESI = 0x12345678; EBX = ECX = 0x9ABCDEF0; EDX = EDI = 0 |
| REC runs | it stores EAX, EBX, ECX, EDX, ESI, EDI at 0x5900, 0x5904 ... 0x5914 |
| after return | ESP = 0x9F000, DF = 0, tag = 0xFFFF: no `C!` line |
| the next command DUMPs 24 bytes at 0x5900 | `78 56 34 12 F0 DE BC 9A F0 DE BC 9A 00 00 00 00 \n78 56 34 12 00 00 00 00 \n` |

**C. CALL BAD** (command 27, at 0xB1A0: `01 00 00 00 | 40 A7 00 00 | 00 00 00 00 | 00 00 00 00`). BAD does `fld1`, `std`, `pop eax`, `push eax`, `push eax`, `ret`. The call pushed the return address (ESP 0x9EFFC); `pop` brings ESP to 0x9F000, the two pushes to 0x9EFF8, `ret` pops one: ESP = 0x9EFFC on return.

| Step | State |
|---|---|
| after return | ESP = 0x9EFFC (4 below the saved 0x9F000), EFLAGS bit 10 = 1 (e.g. 0x00000446), tag = 0x3FFF |
| recover | ESP = 0x9F000, DF = 0, x87 empty |
| output | `C! 0009EFFC 00000446 00003FFF\n` (EFLAGS may show other bits: only bit 1 (set) and bit 10 are compared) |

The four single-fault fixtures give, apart from the EFLAGS digits: BAD_ESP `C! 0009EFFC xxxxxx46 0000FFFF`; BAD_DF `C! 0009F000 xxxxxx46 0000FFFF` with bit 10 set (so a digit group like 446); BAD_X87 `C! 0009F000 xxxxxx46 00003FFF`; BAD_ESP_UP `C! 0009F004 xxxxxx46 0000FFFF`. The EFLAGS value is whatever the fixture's last flag-changing instruction left: any value with bit 1 set and bit 10 as stated is accepted (the fixture README lists the real values). The ESP values assume ESP at the CALL = 0x9F000. The test checks that each printed ESP lies in 0x9E000-0x9F100 and is a multiple of 4, and that the saved ESP (printed ESP minus the fixture's delta) is the same in every line of a run.

**D. SYNC and IDPAL**: `08 00 00 00 | 01 00 00 00 | 00... ` sends `S 00000001\n` and waits for a byte. IDPAL writes, in order, `00 00 00`, `01 00 00`, ... `3F 00 00` (i = 63), `00 01 00` (i = 64), ... `3F 03 00` (i = 255) to port 0x3C9.

**E. END**: `00 00 00 00 ...` at 0xB720 (the 115th command of `ops`) sends `END\n`; SYS.HALT adds `\nHALT\n`; the stream ends `S 00000004\nEND\n\nHALT\n`.

## 5. A suggested plan

**Order of the code** (so every jump to a handler is backward and known):

| Part | Notes | Bytes (about) |
|---|---|---|
| INIT (at +0) | optional `fninit`; send `T` and `\n`; command pointer = 0xB000 (R-ABS-MOV-IMM32 into dword 2, value `00 B0 00 00`) | 30 |
| LOOP | EBX = [command pointer]; EAX = [EBX] (the op); add 16 to [command pointer] (R-ABS-ALU-IMM8); **JUMP to DISPATCH** (forward: see below) | 22 |
| handlers, in any order, each ending with a JUMP back to LOOP (R-JMP-SEQ, address known) | | |
| &nbsp;&nbsp;SET, SETB | EDX = a, EAX = b, store (R-REG-STORE / R-REG-STORE-B) | 21 each |
| &nbsp;&nbsp;FILL, COPY | loads of a, b, c, `cld`, `rep` | 28 each |
| &nbsp;&nbsp;BLIT | | 25 |
| &nbsp;&nbsp;IDPAL | | 46 |
| &nbsp;&nbsp;DUMP | | 75 |
| &nbsp;&nbsp;SYNC | | 63 |
| &nbsp;&nbsp;END | | 43 |
| &nbsp;&nbsp;CALL | set-up 47, capture 33, recover 9, check 44, print 97 | 230 |
| DISPATCH | for op 0 to 9: `cmp eax, n` (R-CMP-IMM8), then R-LONGJCC (the short jump with the opposite condition over a 7-byte JUMP to that handler) | 120 |
| the unknown-op code | falls straight out of the end of DISPATCH: `mov ebx, eax`, `OP? `, HEX32, `\n`, JUMP to SYS.HALT | 63 |
| total | | about 820 of 1,024 |

**The one forward reference.** LOOP's jump to DISPATCH is the only forward address. Write it with `00 00 00 00` as the address first (R-JMP-SEQ), finish the file, run `tools/build ruler src/T01.hex`, and patch the address (little-endian, e.g. 0x80A0 is `A0 80 00 00`). Everything else points backward at code already placed.

**Registers.**

| Register | Holds |
|---|---|
| EBX | the command address (from LOOP); SYS preserves it, so it survives the PUTC / HEX32 / DUMP calls inside a handler |
| EAX | the op at dispatch (unchanged by `cmp`), then scratch |
| ECX, EDX, ESI, EDI | loaded from the command fields for string ops, ports and SYS.DUMP |
| EBP | only in the call sequences |

**Sending a character:** `mov al, <ASCII>` (R-MOV-IMM8), then the SYS.PUTC CALL bytes. Do not keep anything in AL across it except what you load. A number: `mov eax, <value>` then SYS.HEX32.

**Order of the CALL handler's check** (avoids any forward distance you cannot count): after the recovery, in this order:
1. `mov eax, [dword 3]`; `cmp eax, [dword 1]` (R-ABS-ALU-LOAD); JNE to PRINT.
2. `test dword [dword 4], 0x400` (R-ABS-TEST, the value `00 04 00 00`); JNE to PRINT.
3. `cmp dword [dword 5], 0xFFFF` (R-ABS-ALU-IMM32, the value `FF FF 00 00`, **not** the imm8 form); JNE to PRINT.
4. JUMP to LOOP.
5. `PRINT:` the C! line, then JUMP to LOOP.

The three JNE jump forward over a few bytes whose size you can count: with the forms of REFERENCE.md they are 31, 19 and 7 bytes (check with the ruler).

**Loop idioms.** IDPAL: EBX = 0 (R-XOR-RR), body, R-INC, R-CMP-IMM32 with 256 (`00 01 00 00`), R-JNE back. SYNC's wait: R-IN-DX, R-TEST-AL-IMM, JE (jump if zero, i.e. bit clear) back to the `in`. Do not use R-LOOP for COPY and FILL (`rep` does the job; a count of 0 would otherwise run 2^32 times; the tests never use 0).

**Numbers you will type** (number, then bytes low byte first): command pointer start 0xB000 `00 B0 00 00`; add 16: `10`; BACKBUF `00 00 02 00`; VGA `00 00 0A 00`; 16,000 = 0x3E80 `80 3E 00 00`; 0x400 `00 04 00 00`; 0xFFFF `FF FF 00 00`; 256 `00 01 00 00`; 63 (the mask, imm8 `3F`); shift 6 (`06`); ports 0x3C8 `C8 03 00 00`, 0x3C9 `C9 03 00 00`, 0x3FD `FD 03 00 00`, 0x3F8 `F8 03 00 00`.

**ASCII you will send:** `T` 54, `E` 45, `N` 4E, `D` 44, `S` 53, `C` 43, `!` 21, `O` 4F, `P` 50, `?` 3F, space 20, `:` 3A, newline 0A.

**Card ids you will need:** R-ENT-SYS-PUTC, R-ENT-SYS-HEX32, R-ENT-SYS-DUMP, R-ENT-SYS-HALT, R-CALL-SEQ, R-JMP-SEQ, R-LONGJCC, R-CALL-MEM, R-ESP-LOAD, R-WARN-ESPEBP (`mov esi, esp`), R-SCR-TESTRUN, R-SCR-DWORD, R-ABS-MOV-IMM32, R-ABS-LOAD, R-ABS-LOAD-EAX, R-ABS-STORE, R-ABS-STORE-EAX, R-ABS-ALU-IMM8, R-ABS-ALU-IMM32, R-ABS-ALU-LOAD, R-ABS-TEST, R-ABS-MOVZX-W, R-REG-LOAD, R-REG-STORE, R-REG-STORE-B, R-DISP-LOAD, R-MOV-RR, R-XOR-RR, R-MOV-IMM32, R-MOV-IMM8, R-CMP-IMM8, R-CMP-IMM32, R-AND-IMM8, R-SHR-IMM, R-INC, R-PUSHFD, R-POP, R-X87-FNSTENV, R-X87-FNINIT, R-CLD, R-REP-STOSB, R-REP-MOVSB, R-REP-MOVSD, R-OUT-DX, R-IN-DX, R-TEST-AL-IMM, R-JE, R-JNE, R-PORT-3F8, R-PORT-3FD, R-PORT-3C8, R-PORT-3C9, R-TBL-BACKBUF, R-TBL-VGA, R-TBL-DESCRIPTOR, R-JTAB.

## 6. The test

Output of `tools/test T01 --describe`:

```
Test plan for T01 TESTRUN (test definition: tools/model/tests/t01.py)
  slot 0x7E00, at most 1024 bytes
  these modules must have passed their own tests first: M00, M02
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  2 image(s):

  image 'ops': every TESTRUN op: SET, SETB, FILL, COPY, DUMP, CALL (with registers, with a rule-breaking routine), BLIT, IDPAL, SYNC, END
      contains: M00, T01, M02
      fixtures: 36 bytes at 0xA700; 7 bytes at 0xA740; 4 bytes at 0xA750; 2 bytes at 0xA760; 3 bytes at 0xA770; 6 bytes at 0xA780
      commands: 115 of at most 320 (END included)
      - FILL and DUMP: clear 256 bytes, fill 32 of them, dump (a full line and more)
          3. DUMP 32 bytes at 0x5900
          plus 2 set-up commands (FILL)
      - SET stores a dword, SETB only the low byte, SET works at an odd address
          7. DUMP 24 bytes at 0x5900
          plus 3 set-up commands (SET, SETB)
      - COPY moves bytes (a count of 0 is not specified by DESIGN.md: TESTRUN may loop 2^32 times, so it is never used)
          9. DUMP 24 bytes at 0x5920
          plus 1 set-up command (COPY)
      - a large FILL and its edges (0x5A00-0x5CFF)
          12. DUMP 16 bytes at 0x59F8
          13. DUMP 16 bytes at 0x5CF8
          plus 2 set-up commands (FILL)
      - DUMP lengths: 0, 1, 16, 17 bytes
          14. DUMP 0 bytes at 0x5900
          15. DUMP 1 byte at 0x5900
          16. DUMP 16 bytes at 0x5900
          17. DUMP 17 bytes at 0x5900
      - CALL sets EAX = ESI = b and EBX = ECX = c, EDX = EDI = 0 (REC records them)
          18. CALL REC (fixture) (b=0x12345678, c=0x9ABCDEF0) - REC
          19. DUMP 24 bytes at 0x5900 (registers REC saw: EAX, EBX, ECX, EDX, ESI, EDI)
      - CALL of SYS entries with registers
          20. CALL M02 SYS.HEX32 (b=0xDEADBEEF, c=0x0)
          21. CALL M02 SYS.PUTC (b=0xA, c=0x0)
          22. CALL M02 SYS.DUMP (b=0x5900, c=0x4)
      - CALL of routines that each break exactly one rule: a C! line naming that fault, and TESTRUN's own recovery
          23. CALL BAD_ESP (fixture: ESP 4 lower only) (b=0x0, c=0x0) - BAD_ESP: ESP 4 lower, DF clear, x87 empty
          24. CALL BAD_DF (fixture: direction flag only) (b=0x0, c=0x0) - BAD_DF: only the direction flag set
          25. CALL BAD_X87 (fixture: one x87 value only) (b=0x0, c=0x0) - BAD_X87: only one value left on the x87 stack
          26. CALL BAD_ESP_UP (fixture: ESP 4 higher only) (b=0x0, c=0x0) - BAD_ESP_UP: ESP 4 higher
      - CALL of a routine that breaks all three (BAD), twice in a row: equal ESP in both C! lines (TESTRUN restores its own stack); a REC call after each shows the recovery
          27. CALL BAD (fixture) (b=0x0, c=0x0) - BAD
          28. CALL REC (fixture) (b=0xBADF00D, c=0x600DCAFE) - REC again: TESTRUN must have restored ESP, cld and fninit
          29. DUMP 24 bytes at 0x5900 (registers REC saw after the recovery)
          30. CALL BAD (fixture) (b=0x0, c=0x0) - BAD again: the same ESP in the C! line as the first time
          31. CALL BAD_ESP (fixture: ESP 4 lower only) (b=0x0, c=0x0) - BAD_ESP once more: no stray DF or x87 left over from BAD
      - BLIT: BACKBUF all colour 7 to the screen; a screenshot with the default palette
          33. BLIT (BACKBUF to the screen)
          34. SYNC 1 (screenshot s1)
          plus 1 set-up command (FILL)
      - a pattern in BACKBUF made with SET, COPY and FILL; IDPAL; a screenshot with exact indices
          110. IDPAL (every palette index gets its own colour)
          111. BLIT (BACKBUF to the screen)
          112. SYNC 2 (screenshot s2)
          plus 75 set-up commands (COPY, FILL, SET)
      - SYNC waits for the runner: sync 3 makes the runner pause 300 ms before it answers
          113. SYNC 3 (wait 300 ms)
          114. SYNC 4
          115. END
      compared with the model: the serial text of every command in order
        11 DUMP(s), byte for byte (194 bytes), differences named by global, table cell or address
        12 CALL(s); each must keep ESP, the direction flag and the x87 stack (else a C! line)
        2 screenshot(s) of 320x200 pixels, exact
        speaker: no sound events are expected after BOOT's P
        the time from sync 3 to sync 4: 300 ms, plus or minus 150

  image 'badop': an unknown op: TESTRUN sends OP? and the op, then SYS.HALT
      contains: M00, T01, M02
      commands: 3 of at most 320 (END included)
      - a DUMP, then op 0x2A
          2. DUMP 8 bytes at 0x5900
          3. unknown op 0x2A
          plus 1 set-up command (FILL)
      compared with the model: the serial text of every command in order
        1 DUMP(s), byte for byte (8 bytes), differences named by global, table cell or address
        speaker: no sound events are expected after BOOT's P
```

Two images. In `ops` the commands run in the order shown. The model computes the expected serial text from the same commands (test definition: `tools/model/tests/t01.py`). The six fixture routines REC, BAD, BAD_ESP, BAD_DF, BAD_X87 and BAD_ESP_UP are hand-typed test data at 0xA700, 0xA740, 0xA750, 0xA760, 0xA770 and 0xA780; you do not write or read them. Because REC and BAD are fixtures, the first real pass of T01 is also the first time they run against a real TESTRUN.

What the checks mean:
- `DUMP DIFFERS`: a SET, SETB, FILL, COPY or CALL wrote something different; the DUMP names the first wrong address.
- `C! LINE`: a CALL broke a rule and TESTRUN printed the line, which the test then decodes. A `LINE HAS THE RIGHT SHAPE BUT A CHECK FAILED` names the check that failed (ESP relative to the saved ESP, the direction flag, the tag word).
- `SCREENSHOT 's1' DIFFERS` / `'s2'`: BLIT or IDPAL put wrong pixels or colours on screen.
- `TIMING`: sync 3 to sync 4 must take about 300 ms (plus or minus 150), so TESTRUN must not add a delay of its own.

### How to read a failure

(Words are those of `tools/model/compare.py`.)

```
T01: FAIL
1. C! LINE: a CALL broke the register rules (ESP, direction flag or x87 stack)
   line received: C! 0009EFFC 00000446 00003FFF\n
   ESP after the call: 0009EFFC, 4 bytes lower than BOOT's 0009F000: the pushes and pops of the called code do not balance ...
   direction flag: SET (EFLAGS bit 10): ...
   x87 stack: tag word 00003FFF means 1 value(s) left on the x87 register stack ...
   It follows one of these CALLs (TESTRUN prints it right after the call returns):
      command 18: CALL REC (fixture) (b=0x12345678, c=0x9ABCDEF0) - REC
```
A C! line appeared after a call that must not break a rule (REC): TESTRUN's check is wrong (for example it compares ESP at the wrong moment, or reads the tag word before the call), or an earlier CALL left ESP, DF or the x87 stack wrong because the recovery is missing.

```
1. LINE HAS THE RIGHT SHAPE BUT A CHECK FAILED
   line received: C! 0009EFFC 00000446 0000FFFF\n
   check failed: EFLAGS bit 10 (direction flag) clear
   from command 23: CALL BAD_ESP (fixture: ESP 4 lower only) ...
```
After BAD_ESP the direction flag shows set although the routine did not set it: TESTRUN did not run `cld` after the earlier BAD call (the recovery must clear DF).

```
1. WRONG OUTPUT: the serial text differs from the expected text
   expected: \n
   got:      78 56 34 12 \n
   this output comes from command 21: CALL M02 SYS.PUTC (b=0xA, c=0x0)
```
The CALL of SYS.PUTC printed the dump of the next CALL: the registers (AL = 0x0A) were not set from b, or commands ran out of order (the command pointer was not advanced by exactly 16).

```
1. HANG: the output stops here and nothing more arrives
   No serial byte arrived for 5000 ms, so the run was stopped.
   last output received: BDFVPT
   next expected output: D 00005900:\n  (from command 2: DUMP 8 bytes at 0x5900)
   The program was running one of these commands (nothing is printed between them):
      command 1: FILL 8 bytes at 0x5900 with 0x5A
      command 2: DUMP 8 bytes at 0x5900
```
Nothing came after `T`: FILL or the dispatch or the DUMP header hung (a wrong `rep` count, a jump into the wrong handler, a loop that never ends).

```
1. DUMP DIFFERS
   1 of 8 bytes at 0x5900 differ (command 2: DUMP 8 bytes at 0x5900)
   address 0x5900 expected 5A got 00
```
FILL wrote the wrong byte or the wrong count (it must use AL = the low byte of b and ECX = c).

```
1. CRASH (BOOT's handler reported it)
   line received: X 00008204 00000008 00000046 00000000
   EIP 0x8204 ... the byte at EIP-1: address 0x8203 is in M02 SYS ...
```
A CALL, JUMP or the return went into padding at an address named by the report: here a SYS stub that is wrong (that is SYS's fault if M02 has passed its own test, otherwise check the address bytes you typed in the CALL sequence).

```
1. TIMING: sync 3 to sync 4 took 755 ms, expected 300 ms (plus or minus 150)
```
SYNC waited too long: it must stop on the first byte, not wait for more.

## 7. Pitfalls

- **ESP at every CALL must be 0x9F000.** Never `push` in the main loop; every `call` returns. Handlers keep EBX, not the stack.
- **ESP is saved with `8B F4` plus a store; restored only with R-ESP-LOAD** `8B 25 <addr32>`. No other module and no other instruction writes ESP.
- **EBX is the command address and also the CALL's c register.** Load c (and b) into ECX and EAX first, then `mov esi, eax`, `mov ebx, ecx`.
- **The registers after SYS calls are intact, but after the CALL op nothing is.** Reload the command pointer from memory in LOOP; never keep a value across the called routine except in scratch memory.
- **Capture first, then recover, then print.** Read ESP, EFLAGS and the tag word before any instruction that could change them; restore ESP, `cld`, `fninit`; only then call SYS (which needs a sane stack and DF clear).
- **The tag word is 16 bits.** Load the word at 0x5828 with `movzx` (R-ABS-MOVZX-W) so the printed value is exactly `0000FFFF` or `00003FFF`.
- **`cmp ... 0xFFFF` needs the imm32 form** (the imm8 forms sign-extend and `FF` means -1: R-WARN-IMM8). The same for `0x400` in the test (R-ABS-TEST takes an imm32).
- **The C! line prints the ESP seen right after the call**, not the restored one.
- **CALL clears EDX and EDI and sets both copies of b and c**: EAX = ESI = b, EBX = ECX = c.
- **BLIT is 16,000 dwords** (`rep movsd`), not 64,000, and not bytes with a wrong count. Set DF clear first.
- **COPY and FILL use `rep movsb` / `rep stosb`** with ECX = c and the direction flag clear; FILL needs AL (not EAX's other bytes) to hold the byte.
- **SET and SETB work at any address**, including odd ones. SET stores 4 bytes, SETB one.
- **IDPAL writes exactly 768 bytes** to port 0x3C9 after one write of 0 to port 0x3C8.
- **SYNC prints before it waits**, polls port 0x3FD bit 0 (R-TEST-AL-IMM `01`), then reads one byte from 0x3F8. It never returns early and adds no delay of its own.
- **END ends with SYS.HALT** (a JUMP is fine); it prints `END\n` only: HALT supplies the second newline.
- **The unknown op's number is printed after `OP? `**; keep it in EBX while you send the letters, because `mov al, ...` destroys EAX's low byte.
- **Every short jump** (the `jne` in IDPAL's loop, the SYNC wait, the CALL check) is checked against the ruler. Handlers are far apart, so use JUMP (R-JMP-SEQ) between them, never a short jump.
- **No other ESP or EBP use.** EBP appears only in call and jump sequences and R-CALL-MEM.
- **The `T` follows `P`:** TESTRUN sends `T` and a newline as its first output; nothing before it.

## 8. Not specified

Leave these as you like; the tests do not compare them:

- the registers (other than the ones a CALL sets) after any op, and EFLAGS bits other than bit 10 (direction flag) and bit 1;
- the contents of TESTRUN's scratch block other than the use above (the tests never read 0x5800-0x58FF);
- COPY with overlapping ranges, and COPY or FILL with a count of 0 (never used);
- the dword at 0x9F000 and the saved ESP's absolute value (only 0x9E000-0x9F100 and the same value in every `C!` line of a run);
- what happens after the last command if it is neither END nor an unknown op (the tests always end with one of them);
- the value of the byte read by SYNC (the runner sends `G`).
