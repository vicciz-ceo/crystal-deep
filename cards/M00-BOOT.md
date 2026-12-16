# M00 BOOT: the boot sector

**What it is for.** BOOT is the first code the PC runs: the BIOS loads this 512-byte sector to 0x7C00 and jumps to it in 16-bit real mode. BOOT loads the rest of the program from the floppy, finds the BIOS font, sets video mode 13h, switches the CPU to 32-bit protected mode, installs a crash handler for every CPU exception, and jumps to MAIN (in a test image: to TESTRUN) at 0x7E00. It also sends the letters `B D F V P` to the serial port, so a missing letter shows where it stopped.

| | |
|---|---|
| Module | M00 BOOT (the first module written; BOOT does not use SYS) |
| Wave | 0 (pilot) |
| File | `src/M00.hex` |
| Slot | 0x7C00 to 0x7DFF (512 bytes) |
| Size | exactly 512 bytes: your code and data, then `00` bytes until the ruler shows offset +510, then `55 AA` (bytes 510 and 511). `tools/build lint` checks both. |
| Scratch block | R-SCR-BOOT: 0x5000-0x503F (64 bytes), first dword `00 50 00 00`. The plan below uses its first dword as the disk-retry counter. |

The test is `tools/test M00`. It needs no other module (its fixture runs in MAIN's slot).

## 1. Entry

BOOT has no stub and is never called. The BIOS jumps to 0x7C00 (address bytes `00 7C 00 00`) in real mode with DL = the boot drive (0 for the floppy). The first byte of the file is therefore the first instruction.

BOOT leaves by jumping (not calling) to MAIN, R-ENT-MAIN-MAIN, ready-made:

| Target | Address | JUMP (7 bytes) |
|---|---|---|
| MAIN / TESTRUN | 0x7E00 | `BD 00 7E 00 00 FF E5` |

State at that jump (what the fixture and TESTRUN rely on): 32-bit protected mode, DS = ES = FS = GS = SS = 0x10, ESP = 0x9F000 exactly (nothing pushed since it was set), direction flag clear, interrupts off (IF = 0), IDT loaded.

## 2. Inputs and outputs

| Name | Address | Address bytes | Size | Signed? | Range | What BOOT does |
|---|---|---|---|---|---|---|
| BOOT_DRIVE (R-GLB-BOOT_DRIVE) | 0x109C | `9C 10 00 00` (16-bit code: `9C 10`) | byte | unsigned | 0 (floppy) | written: DL as passed by the BIOS |
| FONT_PTR (R-GLB-FONT_PTR) | 0x1000 | `00 10 00 00` (16-bit: `00 10`) | dword | unsigned | linear address, 000C8280 in v86 0.4.0 | written: first as two words (0x1000 = BP, 0x1002 = ES), then combined into one dword in 32-bit code |
| the ES word | 0x1002 | `02 10 00 00` (16-bit: `02 10`) | word | unsigned | 0xC000 in v86 0.4.0 | written as a word, read once, then overwritten by FONT_PTR's high half |
| retry counter | 0x5000 | `00 50 00 00` (16-bit: `00 50`) | word | unsigned | 0-3 | written and read by the plan (your own scratch) |
| IDT (R-TBL-IDT) | 0x0600-0x06FF | `00 06 00 00` | 32 gates of 8 bytes | | | written: 32 identical gates pointing at CRASH |
| program memory | 0x7E00-0x9FFF | | 17 sectors | | | written by the first disk read |
| program memory | 0xA000-0xC3FF | | 18 sectors | | | written by the second disk read |
| stack (real mode) | below 0x7C00 | | | | | used by `int`; SP = 0x7C00 |
| ESP (protected mode) | 0x9F000 | `00 F0 09 00` | | | | set once with mov esp, imm32 (R-REGOP-TABLE row ESP); left at exactly 0x9F000 |
| dword at 0x9F000 | 0x9F000 | `00 F0 09 00` | dword | | | not specified: leave it as you like (the crash line's fourth dword shows it when the exception has no error code) |
| all other globals (0x1004-0x1098, KEYS, KEYS_HIT) | | | | | | left unchanged, not specified (memory is not guaranteed to be zero after a reboot; MAIN clears it) |

Ports (R-PORT-3F8 and R-PORT-64): COM1 data 0x3F8 (`F8 03 00 00`, in 16-bit code `F8 03`): written, ASCII only, never 0xFF; keyboard controller 0x64 (`64 00 00 00`, imm8 form `E6 64`): written once with 0xFE, the reboot command. COM1 needs no set-up (the platform facts of DESIGN.md section 4).

CPU state BOOT changes: GDTR, IDTR, CR0 bit 0, the segment registers, ESP. BOOT compares nothing signed. The only compares are: the retry counter against zero (JNE/JE), the loop counters (R-LOOP, R-DEC and JNE), the CF flag after `int 13h` (R16-JCC), and a hex digit against `9` with `cmp al, 0x39` and **JBE** (unsigned, R-JBE).

### Letters and bytes you send (ASCII, R-ASCII-NL)

| Letter | Byte | When |
|---|---|---|
| `B` | 42 | after storing the boot drive |
| `D` | 44 | after both disk reads |
| `F` | 46 | after the font pointer words are stored |
| `V` | 56 | after video mode 13h |
| `P` | 50 | in 32-bit code, just before the jump to 0x7E00 |
| `E` | 45 | a disk read failed 3 times (then stop forever) |
| `X` | 58 | first byte of the crash line |
| space | 20 | before each of the 4 crash dwords |
| newline | 0A | end of the crash line |

## 3. Calls it makes

BOOT calls no module. It uses BIOS interrupts in real mode; after any `int` assume every general register may have changed except SP, DS and SS (reload what you need). `int 13h` AH=02 and AH=00 leave ES, DS, SS and SP as they were (only AX, the flags and what the call returns change), so ES is still 0 for read 2; `int 10h` AX=1130h changes ES, BP, CX and DX.

| BIOS call | In | Out | Used for |
|---|---|---|---|
| `int 13h` AH=02h (read sectors) | AL = sector count, CH = cylinder (low 8 bits), CL = sector (1-based), DH = head, DL = drive, ES:BX = buffer | CF set = error, AH = status | the two disk reads |
| `int 13h` AH=00h (reset disk) | DL = drive | | between retries |
| `int 10h` AX=1130h, BH=03h | | ES:BP = the 8x8 font (chars 0-127) | FONT_PTR |
| `int 10h` AX=0013h | | | video mode 13h (320x200, 256 colours) |

Do not touch the palette: the fixture's screenshot expects the BIOS default palette.

## 4. What it does

### DESIGN.md section 5, quoted verbatim

> The BIOS loads disk sector 1 to 0x7C00 and jumps to it in 16-bit real mode with DL = boot drive. BOOT sends a letter to COM1 after each stage, so a missing letter shows where it stopped: `B D F V P`.
>
> 1. `cli`; DS = ES = SS = 0; SP = 0x7C00; `cld`; store DL as a byte at BOOT_DRIVE (0x109C). Interrupts stay off: int 13h and int 10h work with interrupts off (SeaBIOS enables them internally where it needs them).
> 2. Send `B` to COM1 (port 0x3F8).
> 3. Read the rest of the program with int 13h AH=02h, drive = BOOT_DRIVE:
>    - 17 sectors: cylinder 0, head 0, sectors 2–18 → 0x0000:0x7E00
>    - 18 sectors: cylinder 0, head 1, sectors 1–18 → 0x0000:0xA000
>    - on error (CF set): reset the disk (AH=00h) and retry, up to 3 tries per read; if all fail, send `E` and stop (`cli`, `hlt`, jump back to `hlt`).
>    - Send `D`.
> 4. Get the BIOS 8×8 font (characters 0–127): int 10h AX=1130h BH=03h returns ES:BP. Store BP as a word at 0x1000 and ES as a word at 0x1002. Send `F`.
> 5. Set video mode 13h: int 10h AX=0013h. Send `V`.
> 6. `cli`; `cld`; `lgdt` (GDTR inside BOOT); EAX = CR0; set bit 0; CR0 = EAX; far jump to selector 0x08, offset of the 32-bit part.
> 7. 32-bit part: DS = ES = FS = GS = SS = 0x10; ESP = 0x9F000.
> 8. FONT_PTR (dword at 0x1000) = (word at 0x1002) × 16 + (word at 0x1000). This is done here, in 32-bit code, because it needs no operand-size prefixes.
> 9. Build the IDT: 32 interrupt gates at 0x0600–0x06FF, all pointing to CRASH (inside BOOT). Gate bytes: offset bits 0–15, `08 00`, `00`, `8E`, offset bits 16–31. Load it with `lidt`; the IDTR is 6 bytes: `FF 00` (limit) then `00 06 00 00` (base).
> 10. Send `P`; jump to MAIN at 0x7E00 (in test images, TESTRUN sits there).
>
> CRASH handler (inside BOOT, 32-bit code): DS = 0x10; send `X`, then four dwords read from [ESP], [ESP+4], [ESP+8], [ESP+12], each as a space and 8 uppercase hex digits, then a newline; then reboot with `out 0x64, 0xFE`, followed by `hlt` and a jump back to the `hlt`. For exceptions without an error code the line reads `X <EIP> 00000008 <EFLAGS> …`; with an error code (vectors 8, 10–14, 17) it reads `X <error code> <EIP> 00000008 …`. A jump into slot padding (`CC` = `int3`) reports the address just after that CC byte.
>
> Descriptor tables (inside BOOT):
> - GDT: null descriptor; 0x08 = code (base 0, limit 4 GB, 32-bit, ring 0): `FF FF 00 00 00 9A CF 00`; 0x10 = data: `FF FF 00 00 00 92 CF 00`.
> - GDTR, 6 bytes: limit `17 00`, then the GDT's 4-byte address, little-endian. (A wrong byte order here stops the machine before `P`; this happened in a probe.)

### The same, in numbered steps

Real-mode part (16-bit registers, `[disp16]` memory forms, section 3 of REFERENCE.md):

1. Interrupts off. AX = 0. DS = ES = SS = AX. SP = 0x7C00. Direction flag clear. Store DL (the BIOS drive) as a byte at BOOT_DRIVE. **Do this before anything else touches DX.**
2. Send `B`.
3. Disk read 1: up to 3 tries. Each try loads AX = 0x0211 (`11 02`: AH = 2, AL = 17 sectors), CX = 0x0002 (`02 00`: cylinder 0, sector 2), DH = 0 (head 0), DL from BOOT_DRIVE, BX = 0x7E00 (`00 7E`; ES is 0), then `int 13h`. CF clear: done. CF set: reset the disk (AH = 0, DL from BOOT_DRIVE, `int 13h`), decrement the retry counter, and try again; at zero, send `E` and stop forever. The sectors fill 0x7E00 to 0x9FFF.
4. Disk read 2: the same with AX = 0x0212 (`12 02`: 18 sectors), CX = 0x0001 (`01 00`: cylinder 0, sector 1), DH = 1 (head 1), BX = 0xA000 (`00 A0`). The sectors fill 0xA000 to 0xC3FF. Both reads end below 0x10000: the BIOS refuses a read that crosses a 64 KB boundary, so never change the buffers.
5. Send `D`.
6. AX = 0x1130 (`30 11`), BH = 3, `int 10h`. It returns ES:BP. Store BP as a word at 0x1000 and ES as a word at 0x1002 (both `[disp16]` stores; DS is still 0). Send `F`.
7. AX = 0x0013 (`13 00`), `int 10h`. Send `V`.
8. Interrupts off, direction flag clear, `lgdt` from the GDTR in BOOT, EAX = CR0, set bit 0 (read-modify-write, do not clear the other bits), CR0 = EAX, far jump to selector 0x0008 and the address of the first 32-bit instruction (the instruction right after the far jump).

32-bit part (flat; `A1`/`B8` take 4-byte values; never use prefix 66):

9. EAX = 0x10 (`10 00 00 00`); DS, ES, FS, GS, SS = AX (R16-SEG-LOAD works in 32-bit code); ESP = 0x9F000 (`00 F0 09 00`); direction flag clear.
10. FONT_PTR: EAX = word at 0x1002 (zero-extended), EAX = EAX << 4, ECX = word at 0x1000 (zero-extended), EAX = EAX + ECX, store EAX as the dword at 0x1000.
11. IDT: 32 times, write one gate at EDI = 0x600, 0x608, ... 0x6F8: dword 0 = `<CRASH low byte> <CRASH high byte> 08 00` (that is 0x0008 shifted up 16, plus CRASH's address), dword 1 = `00 8E 00 00` (value 0x00008E00; CRASH's high word is 0).
12. `lidt` from the IDTR in BOOT.
13. Send `P`. Jump to MAIN (ready-made bytes above). Nothing is ever pushed between step 9 and the jump.

CRASH handler (reached by any of the 32 vectors; the CPU has already pushed EFLAGS, CS, EIP, plus an error code for some vectors; interrupts are off, DF unknown):

14. Direction flag clear. DS = 0x10. ESI = ESP (the form `8B F4` is allowed by R-WARN-ESPEBP; **do not push anything before this**).
15. Send `X`. Then 4 times: `lodsd` (R-LODSD: EAX = dword at [ESI], ESI += 4); `mov edi, eax` (R-MOV-RR: the hex helper takes its value in EDI and clobbers EAX); EDX = 0x3F8, AL = space, send it (R-OUT-DX); CALL the hex helper (R-CALL-SEQ), which sends the 8 uppercase hex digits, most significant first; loop. Reload EDX = 0x3F8 before every letter you send from CRASH (the helper leaves EDX = 0x3F8, but do not rely on it). After the 4 dwords send a newline.
16. `out 0x64, 0xFE` (AL = FE, then R-OUT-IMM). Then `hlt` and a short jump back to the `hlt`.

### Worked example (numbers from the BOOT test and the model)

| Step | State after it |
|---|---|
| BIOS jump | CS:IP = 0000:7C00, DL = 00 |
| 1 | [0x109C] = 00, SP = 0x7C00 |
| 2 | serial `B` |
| 3 | AX = 0211h, CX = 0002h, DX = 0000h, ES:BX = 0000:7E00: 17 sectors = 8,704 bytes = 0x2200, so 0x7E00-0x9FFF; the last dword at 0x9FFC is the fixture's marker `11 22 33 44` |
| 4 | AX = 0212h, CX = 0001h, DX = 0100h (head 1, drive 0), ES:BX = 0000:A000: 18 sectors = 9,216 bytes = 0x2400, so 0xA000-0xC3FF; dwords at 0xA000 and 0xC3FC are the markers `55 66 77 88` and `99 AA BB CC`; serial `D` |
| 6 | the BIOS returns ES = 0xC000, BP = 0x8280: bytes at 0x1000..0x1003 are `80 82 00 C0`; serial `F` |
| 7 | serial `V` |
| 10 | EAX = 0xC000, << 4 = 0xC0000, ECX = 0x8280, EAX = 0x000C8280; bytes at 0x1000 are `80 82 0C 00`; the fixture prints `000C8280` |
| 11 | with CRASH at (for example) 0x7D5B the gate bytes are `5B 7D 08 00 00 8E 00 00`, written 32 times, ending at 0x6FF |
| 13 | serial `P`, then ESP = 0x9F000 at 0x7E00 |

CRASH example (the BOOT test): the fixture runs a `CC` at 0x7FF0. The CPU pushes EFLAGS = 00000002, CS = 00000008 and EIP = 00007FF1 (the address after the CC), so [ESP] = 00007FF1, [ESP+4] = 00000008, [ESP+8] = 00000002, [ESP+12] = the old dword at 0x9F000. The handler sends `X 00007FF1 00000008 00000002 00000000` and a newline (the last dword is not specified), then the machine reboots and `B D F V P` appears again.

## 5. A suggested plan

### Order of the file (the file is the sector, in this order)

| Offset | Address | Part | Notes |
|---|---|---|---|
| +0 | 0x7C00 | a short jump forward over the data (R-JMP-SHORT) | distance 36 (0x24, R-JTAB), so it lands at +38. **Its target is the first instruction of the 16-bit code.** |
| +2 | 0x7C02 | the GDT, 24 bytes (data below) | |
| +26 | 0x7C1A | the GDTR, 6 bytes | |
| +32 | 0x7C20 | the IDTR, 6 bytes | |
| +38 | 0x7C26 | 16-bit code (steps 1-8) | about 191 bytes |
| next | | 32-bit code (steps 9-13) | starts right after the far jump; about 95 bytes |
| next | | the hex helper (called by CRASH) | about 31 bytes |
| next | | CRASH (steps 14-16) | about 58 bytes |
| then | | `00` fill until the ruler shows +510, then `55 AA` | about 100 bytes of fill; the code ends near +413 |

The data, exactly as to be typed (all 36 bytes, in this order):

```
00 00 00 00 00 00 00 00     null descriptor (GDT +0)
FF FF 00 00 00 9A CF 00     0x08 code (GDT +8)
FF FF 00 00 00 92 CF 00     0x10 data (GDT +16)
17 00 02 7C 00 00           GDTR: limit 0x0017, base 0x00007C02 (the GDT's address, little-endian)
FF 00 00 06 00 00           IDTR: limit 0x00FF, base 0x00000600
```

(In the real file, one line per row, without the notes on the right.) Because the data comes first, every address you need is known before you write the code that uses it:

| What | Value | Bytes |
|---|---|---|
| GDTR address (for `lgdt` in 16-bit code) | 0x7C1A | `1A 7C` |
| IDTR address (for `lidt` in 32-bit code) | 0x7C20 | `20 7C 00 00` |
| the far jump's target | the address of the first byte after the far jump instruction: read it off the ruler (the far jump line's address + 5) | 2 bytes, low byte first, then the selector `08 00` |
| the hex helper's address (for the CALL in CRASH) | read it off the ruler: the helper is written before CRASH | `BD <address> FF D5` |

**The one forward reference** is CRASH's address inside the IDT-building instruction (step 11): the 32-bit code comes before CRASH. Write that `mov ebx, imm32` with `00 00 08 00` first, finish the file, run `tools/build ruler src/M00.hex`, then replace the first two bytes with CRASH's address (little-endian, for example 0x7D5B is `5B 7D`). `08 00` stays. A forgotten patch shows up as a crash at a wrong address.

### Values you will type (number, then bytes low byte first)

| Value | Where | Bytes |
|---|---|---|
| 0x7C00 | `mov sp` | `00 7C` |
| 0x03F8 | `mov dx` (COM1) in 16-bit code | `F8 03` |
| 3 | `mov si` (tries) | `03 00` |
| 0x0211 / 0x0212 | `mov ax` for read 1 / read 2 | `11 02` / `12 02` |
| 0x0002 / 0x0001 | `mov cx` for read 1 / read 2 | `02 00` / `01 00` |
| 0x7E00 / 0xA000 | `mov bx` for read 1 / read 2 | `00 7E` / `00 A0` |
| 0x1130 | `mov ax` for the font | `30 11` |
| 0x0013 | `mov ax` for mode 13h | `13 00` |
| 0x0008 | the far jump's selector | `08 00` |
| 0x10 | data selector (32-bit `mov eax`) | `10 00 00 00` |
| 0x9F000 | `mov esp` | `00 F0 09 00` |
| 0x600 | `mov edi` (the IDT) | `00 06 00 00` |
| 32 | `mov ecx` (gates) | `20 00 00 00` |
| 8 | `mov ebx` (digits), in the hex helper | `08 00 00 00` |
| 4 | `mov ecx` (dwords), in CRASH | `04 00 00 00` |
| 0x00008E00 | the gate's second dword (`mov edx`) | `00 8E 00 00` |
| 0x00080000 + CRASH | the gate's first dword (`mov ebx`) | `<CRASH low> <CRASH high> 08 00` |
| 0x3F8 | `mov edx` in 32-bit code (R-PORT-3F8) | `F8 03 00 00` |
| 0xFE | `mov al` before `out 0x64` | `FE` |

### Registers (16-bit part)

| Register | Holds |
|---|---|
| AX, CX, DX, BX | rebuilt before every `int 13h` (AX = function, CX = cylinder and sector, DH = head, DL = drive from BOOT_DRIVE, BX = buffer) |
| SI | the retry counter while you decrement it; the plan stores it at [0x5000] around the `int` (R16-STORE-WORD, R16-LOAD-WORD) because the BIOS may change SI |
| DX = 0x03F8 | for each letter: `mov dx, 0x3F8` (`F8 03`), `mov al, letter`, `out dx, al` |

### The retry loop for one read (copy the shape twice, once per read; inline, because the 16-bit card has no `call`)

1. SI = 3 (`03 00`); store SI at [0x5000].
2. `try:` load AX, CX, DH, DL, BX; `int 13h`; if CF clear (R16-JCC, `jnc`), jump forward over the failure code to `ok:`.
3. Failure: AH = 0; DL from BOOT_DRIVE; `int 13h` (reset); SI = [0x5000]; SI = SI - 1; store SI at [0x5000]; if the result is not zero, jump back to `try:`.
4. Fall into the stop code: send `E`, `cli`, `hlt`, a short jump back to the `hlt`.
5. `ok:`

The forward jump in step 2 skips the failure code and the stop code: with the forms of REFERENCE.md it is 29 bytes (8 + 11 + 10, check it with the ruler). Because the stop code is inline, every other jump in the 16-bit part is short and backward or a small constant.

### Registers (32-bit part and CRASH)

| Register | Holds |
|---|---|
| EAX | the data selector 0x10, then the font arithmetic; in CRASH the dword being printed, in the helper the current digit (AL) |
| ECX | the loop counter: 32 gates; in CRASH 4 dwords |
| EBX | in the IDT code: the gate's first dword; in the hex helper: the digit counter 8 |
| EDX | in the IDT code: the gate's second dword; for output: the port 0x3F8 |
| EDI | the IDT write pointer; in CRASH/helper: the value being printed |
| ESI | in CRASH: the pointer into the exception frame (`8B F4`, then R-LODSD) |

### The hex helper (CRASH calls it; it is a plain subroutine ending in `ret`)

Input EDI = the value. It clobbers EAX, EBX, EDX, EDI and nothing else. Loop 8 times: AL = EDI >> 28 (R-MOV-RR then R-SHR-IMM, count 28); add 0x30 (R-ADD-AL-IMM); if AL is above 0x39 (R-CMP-AL-IMM, R-JBE skips the next instruction) add 7 (so 10 becomes `A`, 15 becomes `F`: **uppercase**); EDX = 0x3F8; send AL (R-OUT-DX); EDI = EDI << 4 (R-SHL-IMM). Use EBX = 8 with R-DEC and R-JNE for the 8 turns, then `ret` (R-RET).

### Byte budget

| Part | Bytes (about) |
|---|---|
| jump, GDT, GDTR, IDTR | 38 |
| 16-bit code: init 17, `B` 6, two reads 2 x 55, `D` 6, font 15, `F` 6, mode 5, `V` 6, switch 20 | 191 |
| 32-bit code: segments and ESP 21, FONT_PTR 24, IDT loop 28, `lidt` 7, `P` 8, jump 7 | 95 |
| hex helper | 31 |
| CRASH | 58 |
| total | about 413, so about 97 bytes of `00` fill before `55 AA` |

### Card ids you will need

16-bit part: R16-NOTE, R16-SAME, R16-XOR, R16-SEG-LOAD (R16-SEG-TABLE), R16-MOV-IMM16, R16-MOV-IMM8, R16-STORE-BYTE, R16-LOAD-BYTE, R16-STORE-WORD, R16-LOAD-WORD, R16-OUT-DX, R16-INT, R16-JCC, R-CLI, R-CLD, R-HLT, R-JMP-SHORT, R-JTAB, R16-LGDT, R16-MOV-EAX-CR0, R16-OR-AL, R16-MOV-CR0-EAX, R16-FARJMP.
32-bit part: R-MOV-IMM32, R16-SEG-LOAD (section 3.1: works in 32-bit code), R-REGOP-TABLE (row ESP: mov esp, imm32), R-ABS-MOVZX-W, R-SHL-IMM, R-ADD-RR, R-ABS-STORE-EAX, R-MOV-RR, R-STOSD, R-LOOP, R-LIDT, R-PORT-3F8, R-OUT-DX, R-MOV-IMM8, R-ENT-MAIN-MAIN (the JUMP bytes).
Helper and CRASH: R-SHR-IMM, R-ADD-AL-IMM, R-CMP-AL-IMM, R-JBE, R-DEC, R-JNE, R-CALL-SEQ, R-RET, R-WARN-ESPEBP (mov esi, esp), R-LODSD, R-OUT-IMM, R-PORT-64, R-HLT.

## 6. The test

Output of `tools/test M00 --describe`:

```
Test plan for M00 BOOT (test definition: tools/model/tests/m00.py)
  slot 0x7C00, at most 512 bytes
  these modules must have passed their own tests first: none
  how a test runs: each image is built (BOOT, TESTRUN, SYS, the module and the modules it needs, plus fixture
  data and a command list), booted in v86, and its serial text, screenshots and speaker events are compared
  with what the model (tools/model, written from DESIGN.md) computes for the same commands.
  1 image(s):

  image 'boot': BOOT runs the boot fixture: reports FONT_PTR, drive and ESP, the disk-read markers, fills the screen with colour 4, then a CC byte crashes and BOOT reboots
      contains: M00
      hand-typed file boot_fixture.hex at 0x7E00 (291 bytes)
      hand-typed file marker_9ffc.hex at 0x9FFC (4 bytes)
      hand-typed file marker_a000.hex at 0xA000 (4 bytes)
      hand-typed file marker_c3fc.hex at 0xC3FC (4 bytes)
      expected serial text, in order:
        'M000C8280 00 0009F000\n'
        'K 44332211 88776655 CCBBAA99\n'
        'S 00000001\n'
        a line like 'X 00007FF1 00000008 00000002 00000000' (checked: EFLAGS has bit 1 set (always) and interrupts off (bit 9 clear))
        then 'BDFVP' again (the run stops there)
      screenshot at sync 1: 320x200 pixels, 1 distinct colour(s), real colours of the BIOS palette
      the run is expected to crash (BOOT's handler reports it and reboots)
```

The fixture (hand-typed test data with its own serial code, so it does not use SYS; you do not need to read it) is placed at 0x7E00 and BOOT jumps to it. This is exactly what it expects of BOOT:

| What | Expected | BOOT's job |
|---|---|---|
| serial stream | `BDFVP` first | the five letters in this order |
| `M` line | `M000C8280 00 0009F000` | FONT_PTR = 0x000C8280 (v86 returns C000:8280), BOOT_DRIVE = 00, ESP = 0x9F000 **at the fixture's first instruction** (the fixture reads ESP before anything else) |
| `K` line | `K 44332211 88776655 CCBBAA99` | the markers placed at 0x9FFC, 0xA000 and 0xC3FC are loaded by the two reads (with no read they would read `CCCCCCCC`) |
| `S 00000001` | then a screenshot | mode 13h is set and the palette untouched: the fixture fills 0xA0000 with colour 4 and every pixel must show the BIOS colour 4 = (168, 0, 0) |
| crash | `X 00007FF1 00000008 <EFLAGS> <dword>` | the fixture jumps to 0x7FF0 (padding `CC`); address after the CC = 00007FF1, selector 00000008; EFLAGS must have bit 1 set and bit 9 (IF) clear (expected 00000002); the fourth dword is any 8 hex digits |
| reboot | `BDFVP` again within 300 ms | `out 0x64, 0xFE` after the line |

### How to read a failure

Reports use the words of `tools/model/compare.py`. Examples:

```
M00: FAIL
1. BOOT breadcrumbs: received 'BDF', expected BDFVP
   BOOT got as far as 'F' but 'V' did not follow.
   What each letter means: after 'F' BOOT sets video mode 13h (int 10h AX=0013h)
   The run ended as HANG: no serial output for 5000 ms (the program is stuck or waiting)
```
BOOT stopped between the `F` and the `V`: look at step 7 (AX = 0x0013, `int 10h`) and at the letter's bytes.

```
1. BOOT breadcrumbs: received 'BE', expected BDFVP
   After 'B' came 'E': the disk read failed three times (int 13h returned an error).
   What each letter means: after 'B' BOOT reads the rest of the disk with int 13h (two reads, 3 tries each)
```
The first read failed 3 times: check AX, CX, DH, DL and BX of the read, and that DL comes from BOOT_DRIVE.

```
1. BOOT breadcrumbs: received 'BDFV', expected BDFVP
   BOOT got as far as 'V' but 'P' did not follow.
   What each letter means: after 'V' BOOT enters 32-bit protected mode, builds the IDT and sends 'P' just before jumping to MAIN/TESTRUN
   A wrong GDTR byte order stops the machine here: the GDTR is limit 17 00, then the GDT's address as 4 little-endian bytes.
```
The machine stopped after `V`: the switch to protected mode (step 8) or the 32-bit part before `P` failed: GDTR bytes, the far-jump target, the segment loads, or the IDT/lidt.

```
1. WRONG OUTPUT: the serial text differs from the expected text
   expected: M000C8280 00 0009F000\n
   got:      M00014280 00 0009F000\n
   they first differ at character 5 of the line
```
FONT_PTR is wrong (0x14280 = 0xC000 + 0x8280: the segment was added without the shift by 4). Check the word stores at 0x1000 and 0x1002 and the shift in step 10.

```
1. CRASH (BOOT's handler reported it)
   line received: X 00007C04 00000008 00000046 00000000
   EIP 0x7C04 ... address 0x7C03 is in M00 BOOT (slot 0x7C00-0x7DFF), offset 3 from the slot start
```
BOOT's own handler works (so the IDT is right) but BOOT itself faulted at that address, or executed a `CC` (int3) you typed by mistake (EIP is then the address after it): find it with `tools/build ruler src/M00.hex`. BOOT has no `CC` padding (its fill is `00`). A jump into the `00` fill or into the data does not crash by itself and usually ends in a hang or a wrong breadcrumb. Exceptions in the 16-bit part (before `lidt`) are not reported at all: the machine just stops after the last letter.

If the screenshot differs ("1 of 64000 pixels differ" or "expected index 4 got colour ..."), BOOT changed the palette or did not set mode 13h.

## 7. Pitfalls

- **Silent 16-bit faults.** No exception is reported before `lidt`: a bad 16-bit instruction just stops or loops after the last letter you saw. Debug by the breadcrumb letters.
- **Exactly 512 bytes.** Pad with `00` (not `CC`) until offset +510, then `55 AA`. Lint says `M00 must be exactly 512 bytes`.
- **16-bit versus 32-bit immediates.** Before the far jump, mov r16, imm16, the absolute-address eax forms and the `[disp16]` forms take 2-byte values; after it, mov r32, imm32, the absolute eax forms and movzx (R-ABS-MOVZX-W) take 4-byte values. Never use prefix 66 (R-WARN-66). A wrong size shifts every following byte.
- **GDTR and IDTR byte order.** `17 00` then the base little-endian. The GDT lies below 16 MB (24-bit base use of the 16-bit `lgdt`).
- **The second `cli`/`cld`** before the switch: SeaBIOS may re-enable interrupts inside `int 13h`/`int 10h`, and `stosd` and `lodsd` need the direction flag clear.
- **DL is the drive**, and it is lost as soon as DX is used for a port: store it at BOOT_DRIVE before the first letter, and reload DL from BOOT_DRIVE before every `int 13h`.
- **No `call` in the 16-bit part** (there is no card form): the plan writes the read twice, inline.
- **ES changes after the font call.** Do the font call after both reads. DS stays 0 for every `[disp16]` store.
- **Both reads stay below 0x10000** and end at 0xA000 and 0xC400. Do not move them.
- **ESP = 0x9F000 and nothing pushed.** The fixture reads ESP at its first instruction. Do not use `call` or `push` in the 32-bit main part (the hex helper and CRASH are reached only after an exception).
- **CRASH must read [ESP] before pushing anything**, and print the four dwords in memory order, uppercase. Do not look at which vector fired: the two line shapes come from the stack frame itself.
- **The IDT has 32 gates (ECX = 32), 8 bytes each**, all with CRASH's address. Gate bytes: low word of the address, `08 00`, `00`, `8E`, high word.
- **CRASH's patch**: the `mov ebx, imm32` with CRASH's low word is the only forward reference. Patch it after the ruler.
- **The hex digit** above 9 needs +7 on top of +0x30, not a different offset: `A` is 0x41.
- **Short jumps** are checked against the ruler: the first jump (36 bytes), the retry jumps, the `jbe` in the helper (distance 2), the final `hlt` loop (distance 3 back).
- **Do not use SYS**: it is not loaded when BOOT runs.

## 8. Not specified

Leave these as you like; the tests do not compare them:

- the dword at 0x9F000 (the fourth dword of the crash line when there is no error code);
- the registers other than ESP at the jump to 0x7E00, and EFLAGS except IF = 0 and DF = 0;
- every global except FONT_PTR and BOOT_DRIVE, and all of memory not named above;
- which fill bytes lie between your code and offset +510 (use `00`);
- the contents of the real-mode stack area below 0x7C00 and of BOOT's scratch block.
