# M02 SYS: serial output routines

**What it is for.** SYS is the game's only way to talk to the outside world: it sends bytes, 32-bit numbers and memory dumps to the serial port (COM1), and it can stop the machine with a message. TESTRUN, every test image and the crash reports of later modules use it; it keeps every register intact (except EBP) so a caller never has to save anything around a call.

| | |
|---|---|
| Module | M02 SYS (four entries) |
| Wave | 0 (pilot; needs M00 BOOT to have passed) |
| File | `src/M02.hex` |
| Slot | 0x8200 to 0x82FF (256 bytes) |
| Size | at most 256 bytes: the stub table takes 32, so 224 bytes are left for code |
| Scratch block | R-SCR-SYS: 0x5080-0x50BF (64 bytes), first dword `80 50 00 00`. The plan below does not need it (it saves registers with `pushad`). |

## 1. Entries and the stub table

Every entry, +0 included, is an 8-byte stub `BD <body address> FF E5 CC` at slot + 8k (R-CONV-STUB, R-STUB-SYS). The bodies follow the table back to back; the first body is at 0x8220.

| Entry | Address | Address bytes | CALL (7 bytes, from the entry rows of REFERENCE.md section 1.1) | Registers in |
|---|---|---|---|---|
| PUTC | 0x8200 | `00 82 00 00` | `BD 00 82 00 00 FF D5` | AL = the byte |
| HEX32 | 0x8208 | `08 82 00 00` | `BD 08 82 00 00 FF D5` | EAX = the number |
| DUMP | 0x8210 | `10 82 00 00` | `BD 10 82 00 00 FF D5` | ESI = address, ECX = count |
| HALT | 0x8218 | `18 82 00 00` | `BD 18 82 00 00 FF D5` | none |

Preserved: **every register except EBP** (EAX, EBX, ECX, EDX, ESI, EDI), ESP, and the direction flag. Not preserved: the other flags (not specified).

### The stub table and how to finish it

Write the plan's bodies in this order: PUTC, the NIBBLE helper, HEX32, DUMP, HALT. The first body (PUTC) starts at 0x8220, so the first stub is known now:

| Stub | At | Bytes (to type) |
|---|---|---|
| +0 PUTC | 0x8200 | `BD 20 82 00 00 FF E5 CC` (body at 0x8220) |
| +8 HEX32 | 0x8208 | `BD <HEX32 body address> FF E5 CC` |
| +16 DUMP | 0x8210 | `BD <DUMP body address> FF E5 CC` |
| +24 HALT | 0x8218 | `BD <HALT body address> FF E5 CC` |

Procedure for the other three stubs:

1. Write the three stubs with the body address `00 00 00 00` first, and the 8th byte `CC`.
2. Write all the bodies back to back after the stub table.
3. Run `tools/build ruler src/M02.hex` and read the address of the first line of each body.
4. Copy each address into its stub, little-endian (for example a body at 0x8229 is `29 82 00 00`).
5. Check all four stubs against the ruler again **whenever any body changes size**: every address after the change moves.

## 2. Inputs and outputs

SYS reads and writes no global variable and no table. The only things it touches:

| What | Address | Bytes | Direction | Notes |
|---|---|---|---|---|
| COM1 data port (R-PORT-3F8) | 0x3F8 | `F8 03 00 00` (`BA` + these = `mov edx, 0x3F8`) | write | unsigned byte, ASCII only, **never 0xFF** (the serial port drops it) |
| memory at ESI .. ESI + ECX - 1 | caller's | | DUMP reads | unsigned bytes; the memory is left unchanged |
| the scratch block | 0x5080 | `80 50 00 00` | not used by the plan | left unchanged |

Jump conditions that apply: all compares in SYS are unsigned or equality: a hex digit against `9` (`cmp al, 0x39`): **JBE / JA** (unsigned); counters and column counts against zero or 16: **JE / JNE**. No signed compare.

## 3. Calls it makes

SYS calls no other module. Inside itself it calls its own PUTC entry and one helper:

| Call | Bytes | Needs set first | What it changes |
|---|---|---|---|
| PUTC (R-ENT-SYS-PUTC) | `BD 00 82 00 00 FF D5` | AL = byte | nothing but EBP (that is PUTC's own promise) |
| NIBBLE (your own helper; its address comes from the ruler, the call is `BD <addr> FF D5`, R-CALL-SEQ) | | AL = 0..15 | EAX, EDX (and EBP); it sends one hex digit |

EBP may change (every call sequence uses it), so a SYS body never keeps a value in EBP.

## 4. What it does

### DESIGN.md section 9, quoted verbatim

> **SYS** (preserve every register except EBP): PUTC sends AL to COM1 (port 0x3F8; never 0xFF). HEX32 sends EAX as 8 uppercase hex digits. DUMP sends ECX bytes starting at ESI, each as two uppercase hex digits and a space, a newline after every 16th byte, and a final newline unless one was just sent (ECX = 0 sends nothing). HALT sends a newline, `HALT` and a newline, then stops forever (`cli`, `hlt`, jump back to the `hlt`).

### In numbered steps

**PUTC** (AL = byte):
1. Send AL to port 0x3F8: EDX = 0x3F8 (clobbers EDX, so save it first), `out dx, al`, restore EDX.
2. Return. EAX is untouched (AL is only read).

**NIBBLE** (internal helper; AL = a number 0 to 15; clobbers EAX and EDX):
1. AL = AL + 0x30. If AL is above 0x39 (the number was 10 to 15), AL = AL + 7. (So 10 = 0x41 `A`, 15 = 0x46 `F`: uppercase.)
2. EDX = 0x3F8; send AL; return.

**HEX32** (EAX = number):
1. Save every register.
2. EBX = EAX; ECX = 8.
3. Repeat 8 times: EAX = EBX >> 28 (logical), call NIBBLE, EBX = EBX << 4.
4. Restore every register; return.

**DUMP** (ESI = address, ECX = count):
1. Save every register. If ECX = 0: restore and return (nothing at all is sent, not even a newline).
2. EBX = 0 (the number of bytes sent on the current line).
3. For each of the ECX bytes: take the byte at [ESI] (zero-extended) into EDI, ESI += 1. Send its high nibble (EDI >> 4) with NIBBLE, then its low nibble (EDI & 0x0F) with NIBBLE, then a space (0x20) with PUTC. EBX += 1. If EBX = 16: send a newline (0x0A) and EBX = 0.
4. After the last byte: if EBX is not 0, send a newline. (If the count is a multiple of 16 a newline has just been sent, so no second one.)
5. Restore every register; return.

**HALT**:
1. Send 0x0A, `H` `A` `L` `T` (48 41 4C 54), 0x0A, each with PUTC.
2. `cli`, `hlt`, then a short jump back to the `hlt` (distance 3 back). Never returns.

### Worked example (from tools/model)

`HEX32` with EAX = 0x0123ABCD sends `0123ABCD`. The loop (step 3), EBX before each turn:

| Turn | EBX | EAX = EBX >> 28 | + 0x30 (+7 if above 0x39) | Sent |
|---|---|---|---|---|
| 1 | 0123ABCD | 0 | 30 | `0` |
| 2 | 123ABCD0 | 1 | 31 | `1` |
| 3 | 23ABCD00 | 2 | 32 | `2` |
| 4 | 3ABCD000 | 3 | 33 | `3` |
| 5 | ABCD0000 | A (10) | 3A, above 39, so 41 | `A` |
| 6 | BCD00000 | B | 42 | `B` |
| 7 | CD000000 | C | 43 | `C` |
| 8 | D0000000 | D | 44 | `D` |

(After turn 8 EBX = 0xD0000000 << 4 = 0.) With EAX = 0xFEDC5678 the text is `FEDC5678`.

`DUMP` with ESI = 0x7F80 and ECX = 20 over the bytes `00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C 11 22 33 44` sends exactly `00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n11 22 33 44 \n`:

| After byte | EBX | What was sent |
|---|---|---|
| 1 (`00`) | 1 | `00 ` |
| 10 (`A5`) | 10 | `A5 ` (the high nibble 0xA = `A`, the low 5 = `5`) |
| 16 (`3C`) | 16, so a newline is sent and EBX = 0 | `3C ` then `\n` |
| 20 (`44`) | 4 | `44 ` |
| after the loop | 4, not 0, so | `\n` |

With ECX = 16 the same bytes send the first line and its newline only (EBX is 0 after byte 16, so no final newline). With ECX = 0 nothing is sent.

## 5. A suggested plan

| Part | Bytes (about) |
|---|---|
| stub table | 32 |
| PUTC body: save EDX (R-PUSH), `mov edx, 0x3F8` (R-PORT-3F8), `out dx, al` (R-OUT-DX), restore EDX (R-POP), `ret` | 9 |
| NIBBLE: add 0x30 (R-ADD-AL-IMM), compare with 0x39 (R-CMP-AL-IMM), skip the next instruction when below or equal (R-JBE, distance 2), add 7, `mov edx`, `out`, `ret` | 15 |
| HEX32 | 27 |
| DUMP (its backward loop jump spans about 57 bytes: still a short jump) | 81 |
| HALT: 6 characters x (`mov al, <ASCII code>` + PUTC call) = 54, plus `cli`, `hlt`, jump back | 58 |
| total | about 222 of 256 (about 34 spare) |

**Registers.** PUTC saves EDX on the stack. HEX32 and DUMP begin with `pushad` and end with `popad` (R-PUSHAD, R-POPAD): inside, EAX, EBX, ECX, EDX, ESI, EDI are free to use. Every `pushad` has its `popad` on every path to a `ret`; a path that returns early (ECX = 0 in DUMP) has its own `popad`.

| Register | In HEX32 | In DUMP |
|---|---|---|
| EAX | digit (shifted down), NIBBLE input | nibble value, then the constant to send |
| EBX | the number being shifted | bytes on the current line (0..16) |
| ECX | turns left (8): R-LOOP | bytes left: R-DEC then R-JNE |
| EDX | clobbered by NIBBLE | clobbered by NIBBLE |
| ESI | | the read pointer; read with R-REG-LOAD-B (`movzx edi, byte [esi]`), then R-INC; this does not depend on the direction flag |
| EDI | | the current byte |

**Loop idioms.**
- HEX32: `mov ecx, 8` (R-MOV-IMM32: `08 00 00 00`), the turn, then R-LOOP back to the start of the turn.
- DUMP: the empty case is handled first: R-TEST-RR `ecx, ecx`, R-JNE forward over `popad`+`ret` (distance 2), then the two instructions `popad`, `ret`; the main loop follows. The newline test inside the loop is `inc ebx`, `cmp ebx, 16` (R-CMP-IMM8), R-JNE forward over `mov al, 0x0A`, the PUTC call and `xor ebx, ebx` (distance 11). After the loop: R-TEST-RR `ebx, ebx`, R-JE forward over `mov al, 0x0A` and the PUTC call (distance 9), then `popad`, `ret`. All these forward distances are constants you can count; confirm them with the ruler.
- Order of the code: PUTC first (so its first stub is known), NIBBLE next, so HEX32 and DUMP call backward to known addresses.

**Card ids you will need:** R-PUSH, R-POP, R-PUSHAD, R-POPAD, R-MOV-IMM32, R-MOV-IMM8, R-PORT-3F8, R-OUT-DX, R-RET, R-ADD-AL-IMM, R-CMP-AL-IMM, R-JBE, R-MOV-RR, R-SHR-IMM, R-SHL-IMM, R-LOOP, R-DEC, R-INC, R-AND-IMM8, R-CMP-IMM8, R-TEST-RR, R-XOR-RR, R-JE, R-JNE, R-REG-LOAD-B, R-CALL-SEQ, R-ENT-SYS-PUTC, R-STUB-SYS, R-CLI, R-HLT, R-JMP-SHORT, R-JTAB, R-ASCII-NL.

## 6. The test

Output of `tools/test M02 --describe`:

```
Test plan for M02 SYS (test definition: tools/model/tests/m02.py)
  slot 0x8200, at most 256 bytes
  these modules must have passed their own tests first: M00
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'sys': SYS runs the SYS fixture: PUTC, HEX32, DUMP and HALT called with known values in all registers; every register, ESP and the direction flag must survive each call
      contains: M00, M02
      hand-typed file sys_fixture.hex at 0x7E00 (495 bytes)
      expected serial text, in order:
        'A ok\n'
        '0123ABCD ok\n'
        'FEDC5678 ok\n'
        '00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n11 22 33 44 \n ok\n'
        '00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n ok\n'
        ' ok\n'
        '\nHALT\n'
```

The SYS fixture (hand-typed test data placed in MAIN's slot, run with the real BOOT and the real SYS; you do not need to read it) calls the seven entries in this order with EBX = 0x22222222, EDX = 0x44444444, EDI = 0x66666666 in every call. For each call it sends, after what SYS sent, a space and `ok` if EAX, EBX, ECX, EDX, ESI, EDI, ESP and the direction flag are as before, or `!` and one letter per violation: `a` EAX, `b` EBX, `c` ECX, `d` EDX, `s` ESI, `i` EDI, `p` ESP, `f` direction flag. The fixture's EAX, ESI and ECX values:

| # | Entry | EAX | ESI | ECX | Text |
|---|---|---|---|---|---|
| 1 | PUTC | 0x11111141 | 0x55555555 | 0x33333333 | `A ok\n` |
| 2 | HEX32 | 0x0123ABCD | 0x55555555 | 0x33333333 | `0123ABCD ok\n` |
| 3 | HEX32 | 0xFEDC5678 | 0x55555555 | 0x33333333 | `FEDC5678 ok\n` |
| 4 | DUMP | 0x77777777 | 0x7F80 | 20 | `00 01 ... 3C \n11 22 33 44 \n ok\n` |
| 5 | DUMP | 0x77777777 | 0x7F80 | 16 | `00 01 ... 3C \n ok\n` |
| 6 | DUMP | 0x77777777 | 0x7F80 | 0 | ` ok\n` |
| 7 | HALT | 0x11111111 | 0x55555555 | 0x33333333 | `\nHALT\n` and nothing more |

Call 1 has AL = 0x41 (`A`) but the rest of EAX = 0x111111: PUTC must leave those bits alone. DUMP is called with EAX = 0x77777777, which DUMP must not change either.

### How to read a failure

```
M02: FAIL
1. WRONG OUTPUT: the serial text differs from the expected text
   expected: A ok\n
   got:      A !bf\n
   they first differ at character 3 of the line
   call 1: PUTC with EAX = 0x11111141 (AL = 'A')
   The fixture says this call changed: EBX, the direction flag (std without cld) (SYS must preserve every register except EBP).
```
PUTC sent the right byte but changed EBX and the direction flag. Look for a register used without being saved, or an instruction that sets the flag.

```
   expected: 0123ABCD ok\n
   got:      0123abcd ok\n
   they first differ at character 5 of the line
   call 2: HEX32 with EAX = 0x0123ABCD
   The registers survived, but the text SYS sent before ' ok' is wrong.
```
The digits are lowercase: the conversion adds the wrong constant for 10..15 (`A` is 0x41 = 0x30 + 10 + 7).

```
   expected: 11 22 33 44 \n
   got:      11 22 33 44  ok\n
   (the first 49 characters of this output matched; the difference is in line 2 of it, at character 13)
   call 4: DUMP of 20 bytes at 0x7F80 (a full line, then 4 bytes and a newline)
```
The final newline is missing: after the loop EBX = 4 and a newline must be sent.

A `HANG` after `0123ABCD ok` / `FEDC5678 ok` with an unfinished DUMP line means a loop never ends: check the count loop's decrement and jump. A `CRASH (BOOT's handler reported it)` line names the offset inside M02 and, once `src/M02.hex` exists, the line of your file; a stub still holding `00 00 00 00` jumps to address 0 and gives a crash or hang far from SYS; a stub holding a wrong but plausible address lands in the middle of another body or in `CC` padding after the last body, and the X line then names that address: compare it with the ruler.

## 7. Pitfalls

- **Stub addresses.** Every stub body address must equal the ruler's address of that body, little-endian. Re-check after any change that moves a body. A stub still holding `00 00 00 00` jumps to address 0 and the machine crashes.
- **Stub shape.** Each stub is 8 bytes, the last is `CC`; the entry points are +0, +8, +16, +24 and the test calls those addresses.
- **EBP is the only register you may change.** NIBBLE and the call sequences use EBP; everything else must come back as it went in: use `pushad`/`popad`, or `push`/`pop` for EDX in PUTC. Every path to a `ret` pops what it pushed (ESP must be unchanged).
- **EDX is the port register.** PUTC is called with arbitrary EDX values (the fixture uses 0x44444444): save it.
- **PUTC leaves EAX unchanged.** It reads AL only: do not `mov al` anywhere inside PUTC itself.
- **Do not use prefix 66** (R-WARN-66), and use the 4-byte `BA` for the port (R-PORT-DX).
- **Uppercase.** `A`-`F` are 0x41-0x46. The step is +0x30, and +7 more for digits above 9.
- **Shift counts.** `EAX >> 28` is a logical shift (R-SHR-IMM), not an arithmetic one; the top nibble of EBX is shifted out by `shl ebx, 4`.
- **DUMP reads with `movzx`.** A sign-extending load would turn the byte 0x9A into 0xFFFFFF9A and break the nibbles. The high nibble is `edi >> 4`; the low nibble is `edi & 0x0F` (the imm8 `0F` is positive, so R-AND-IMM8 is safe).
- **DUMP with ECX = 0 sends nothing**, not even a newline. DUMP with ECX = 16 sends one newline, not two.
- **The count loop** needs ECX >= 1 when it starts (R-LOOP with 0 runs 2^32 times); the empty case is handled before the loop.
- **Never send 0xFF** and never anything but ASCII.
- **HALT never returns**: it ends with the `hlt` and a jump back to it.
- **x87 and flags.** SYS does not use the x87 unit; it needs no `cld` because it uses no string instructions.

## 8. Not specified

- The flags other than the direction flag after any entry (they are not compared).
- The scratch block 0x5080-0x50BF (the plan does not use it).
- What PUTC does with an AL of 0xFF (the tests never send it).
- The contents of EBP after any call (it belongs to the call sequence).
