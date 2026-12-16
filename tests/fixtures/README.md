# Bootstrap fixtures

Hand-typed hex (32-bit code, hex digits and whitespace only, one instruction per line, no comments; `tools/build lint` passes on every file). They are test data, not part of the program. Placed with `tools/build image --at 0xADDR=PATH`. Addresses come from `tools/build ruler FILE --base 0xADDR`.

| File | Bytes | Placed at | Used by |
|---|---|---|---|
| `boot_fixture.hex` | 291 (ends 0x7F22) | 0x7E00 (MAIN's slot) | BOOT test |
| `marker_9ffc.hex` | 4 (`11 22 33 44`) | 0x9FFC | BOOT test |
| `marker_a000.hex` | 4 (`55 66 77 88`) | 0xA000 | BOOT test |
| `marker_c3fc.hex` | 4 (`99 AA BB CC`) | 0xC3FC | BOOT test |
| `sys_fixture.hex` | 495 (ends 0x7FEE) | 0x7E00 (MAIN's slot), with the real SYS at 0x8200 | SYS test |
| `rec.hex` | 36 (ends 0xA723) | 0xA700 | TESTRUN tests (CALL op) |
| `bad.hex` | 7 (ends 0xA746) | 0xA740 | TESTRUN tests (CALL op) |
| `bad_esp.hex` | 4 (ends 0xA753) | 0xA750 | TESTRUN tests: breaks only ESP (4 lower) |
| `bad_df.hex` | 2 (ends 0xA761) | 0xA760 | TESTRUN tests: sets only the direction flag |
| `bad_x87.hex` | 3 (ends 0xA772) | 0xA770 | TESTRUN tests: leaves only one value on the x87 stack |
| `bad_esp_up.hex` | 6 (ends 0xA785) | 0xA780 | TESTRUN tests: breaks only ESP (4 higher) |
| `frame_sync.hex` | 76 (ends 0xA74B) | 0xA700 (the fixture area; the limit dword at 0xA7F8 is data the model writes) | MAIN test (frame sync, section "frame_sync") |
| `wait_tick_patch.hex` | 8 | 0x8310 (over PRESENT's WAIT_TICK stub, `tools/build image --patch`) | MAIN test |
| `host/main_standin.hex` | 79 (ends 0x7E4E) | 0x7E00 | validation host only (stand-in MAIN for `validate.py frame`) |
| `host/present_standin.hex` | 45 (ends 0x832C) | 0x8300 | validation host only (stand-in PRESENT for `validate.py frame`) |
| `host/boot_host.hex` | 512 | BOOT's slot 0x7C00 | validation host only (stand-in BOOT), not part of any module test |
| `host/sys_standin.hex` | 203 | 0x8200 | validation host only (stand-in SYS) |
| `host/call_host.hex` | 261 (ends 0x7F04) | 0x7E00 | validation host only (calls rec, bad, bad_esp, ...) |
| `host/validate.py` | | | re-runs the validation (`boot`, `sys`, `call`, `frame`; see "The validation host") |

Image command for the BOOT test:
`tools/build image -o IMG --use M00 --at 0x7E00=tests/fixtures/boot_fixture.hex --at 0x9FFC=tests/fixtures/marker_9ffc.hex --at 0xA000=tests/fixtures/marker_a000.hex --at 0xC3FC=tests/fixtures/marker_c3fc.hex`
Image command for the MAIN test (`tools/test M01` builds it; `tools/test M01 --describe` says what each image holds): every game module from `src/`, then
`--patch 0x8310=tests/fixtures/wait_tick_patch.hex` and `--fixture FILE` (a 252-byte file: `frame_sync.hex` at 0xA700 and the limit dword at 0xA7F8, written by the model).
Image command for the SYS test:
`tools/build image -o IMG --use M00 --use M02 --at 0x7E00=tests/fixtures/sys_fixture.hex`

## boot_fixture (0x7E00)

BOOT jumps here in 32-bit mode with ESP = 0x9F000. The fixture writes to COM1 (port 0x3F8) with its own code (SYS is not used). Its first instruction is a short jump over its helper routines (PUTC at 0x7E02, HEX32 at 0x7E09, HEXN at 0x7E0E, all clobber EDX, and HEX32/HEXN also EAX, ECX, ESI); it then, in this order:

1. reads ESP (`mov esi, esp`) before anything else and stores it at 0x5900;
2. sends `M`, FONT_PTR (dword at 0x1000) as 8 uppercase hex digits, a space, BOOT_DRIVE (byte at 0x109C) as 2 digits, a space, the saved ESP as 8 digits, newline;
3. sends `K`, a space, the dwords at 0x9FFC, 0xA000 and 0xC3FC as 8 digits each, separated by spaces, newline;
4. fills 64,000 bytes at 0xA0000 with colour 4 (`cld`, `rep stosb`);
5. sends `S 00000001` and a newline, waits for one byte on COM1 (polls port 0x3FD bit 0, reads port 0x3F8);
6. jumps to 0x7FF0 (`BD F0 7F 00 00 FF E5`), which holds `CC` from the image padding.

Expected serial text from a correct BOOT, with the three markers placed (everything is exact; `\n` is a newline):

```
BDFVPM000C8280 00 0009F000\n
K 44332211 88776655 CCBBAA99\n
S 00000001\n
X 00007FF1 00000008 00000002 00000000\n
BDFVP...   (the reboot starts the whole sequence again)
```

As one string: `BDFVPM000C8280 00 0009F000\nK 44332211 88776655 CCBBAA99\nS 00000001\nX 00007FF1 00000008 00000002 00000000\nBDFVP...`

- The three `K` dwords are the little-endian dwords of the marker bytes. With no markers placed they read `CCCCCCCC` (padding), which shows that `K` really reads memory.
- Sync 1: screenshot. Every one of the 320 x 200 pixels is palette colour 4 of the BIOS default palette, which v86 shows as (168, 0, 0) (DAC value 42, 0, 0).
- The `X` line: the address after the `CC` is 00007FF1 and the selector 00000008 (both fixed). EFLAGS is 00000002 (the last flag-changing instruction is `test al, 1` on a COM1 line status with bit 0 set, so ZF = 0, PF = 0, SF = 0, interrupts off), the same on every run. The fourth dword is the dword at 0x9F000 (the old ESP; the fixture and the CPU's interrupt frame leave it alone): 00000000 in the validation host, but it is whatever BOOT left at 0x9F000, so a test should only check its format, or expect 00000000 and report a different value as a note.
- Run plan used for validation: `{"expect_crash":true,"syncs":{"1":[{"screenshot":"one"}]},"stop":{"text":"BDFVP","occurrence":2,"extra_ms":300}}` (the crash is expected, the stop is the `BDFVP` after the reboot). Without `expect_crash` the runner reports status `crash` at the X line, which is also the expected behaviour of this fixture.
- The fixture is shorter than 0x1F0 bytes, so 0x7FF0 is padding (CC) in every test image.

## sys_fixture (0x7E00, real SYS at 0x8200)

A table-driven loop over 7 call records (13 bytes each, at 0x7F94: entry offset byte, EAX, ECX, ESI as dwords). For each record it sets EAX, EBX = 0x22222222, ECX, EDX = 0x44444444, ESI, EDI = 0x66666666, records the expected register image on the stack (`6A 00`, `pushad`, so the saved ESP is the value at the call), saves ESP in memory, loads EBP with 0x8200 + entry offset, calls EBP, then immediately stores the ESP it got back, restores ESP to the expected value, pushes EFLAGS (masked to the direction flag) and a second `pushad`, and compares the two register images: EAX (a), EBX (b), ECX (c), EDX (d), ESI (s), EDI (i), ESP (p), direction flag (f). It prints, with its own port writes, a space and then `ok`, or `!` followed by one letter per violation in the order a b c d s i p f; then a newline. After the check it restores ESP and clears the direction flag (`cld`), so one violation does not spoil the later calls. Scratch use: 0x5900-0x590F (record pointer, entry address, saved ESP, actual ESP). The 20 bytes `00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C 11 22 33 44` are at file offset 0x180 (0x7F80), 90 (nop) fills the gap between the code end (0x7F11) and 0x7F80.

The calls (in order) and the text a correct SYS, with a correct BOOT, gives (serial text after `BDFVP`, exact; `\n` newline):

| # | Entry | EAX | ESI | ECX | Output |
|---|---|---|---|---|---|
| 1 | PUTC 0x8200 | 0x11111141 | 0x55555555 | 0x33333333 | `A ok\n` |
| 2 | HEX32 0x8208 | 0x0123ABCD | 0x55555555 | 0x33333333 | `0123ABCD ok\n` |
| 3 | HEX32 0x8208 | 0xFEDC5678 | 0x55555555 | 0x33333333 | `FEDC5678 ok\n` |
| 4 | DUMP 0x8210 | 0x77777777 | 0x7F80 | 20 | `00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n11 22 33 44 \n ok\n` |
| 5 | DUMP 0x8210 | 0x77777777 | 0x7F80 | 16 | `00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n ok\n` |
| 6 | DUMP 0x8210 | 0x77777777 | 0x7F80 | 0 | ` ok\n` |
| 7 | HALT 0x8218 | 0x11111111 | 0x55555555 | 0x33333333 | `\nHALT\n` (stops; no check follows) |

(EBX, EDX and EDI are 0x22222222, 0x44444444 and 0x66666666 in every call.) The whole text: `BDFVPA ok\n0123ABCD ok\nFEDC5678 ok\n00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n11 22 33 44 \n ok\n00 01 02 0A 0F 10 7F 80 9A A5 C3 F0 FE FF 5A 3C \n ok\n ok\n\nHALT\n`, then the runner stops on `HALT\n` (status ok).

Failure reports have the form `<what SYS sent> !<letters>\n`, e.g. a PUTC that changes EBX gives `A !b\n`; one that also leaves the direction flag set gives `A !bf\n`; one that returns with ESP 4 lower gives `A !p\n`.

## rec (0xA700), bad (0xA740) and the single-fault routines (0xA750-0xA780)

`rec`: `mov [0x5900], eax`, `mov [0x5904], ebx`, `[0x5908]` ecx, `[0x590C]` edx, `[0x5910]` esi, `[0x5914]` edi, `ret`. After a CALL with EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0, the dwords at 0x5900..0x5914 are b, c, c, 0, b, 0 (EAX, EBX, ECX, EDX, ESI, EDI). It breaks no rule, so TESTRUN sends no `C!` line.

`bad`: `fld1` (D9 E8), `std` (FD), `pop eax`, `push eax`, `push eax`, `ret`. It returns to the right place with ESP 4 below its value before the call (the call pushes the return address; the `pop` takes it, the two pushes put two copies back, `ret` takes one), the direction flag set and the x87 stack holding one value. After a CALL of it a correct TESTRUN sends `C! <ESP> <EFLAGS> 00003FFF\n`: `<ESP>` is 4 below the value TESTRUN saved (TESTRUN's own ESP at the CALL; e.g. 0009F000 gives 0009EFFC in the validation host), `<EFLAGS>` has bit 10 (0x400) set (0x00000446 in the validation host: bits 1, 2, 6 and 10), and 00003FFF is the x87 tag word after one `fld1` (low 16 bits of the tag field of `fnstenv`; the top 16 bits of that dword are 0 in v86). It then restores ESP, clears the direction flag and runs `fninit` (after which the tag word reads 0000FFFF and EFLAGS has bit 10 clear).

The four single-fault routines each break exactly one rule, so a TESTRUN that checks only one or two of the three conditions fails T01:

| File | Bytes | What it does | `C!` line after a CALL (E = TESTRUN's saved ESP) |
|---|---|---|---|
| `bad_esp.hex` | `58 50 50 C3` (`pop eax`, `push eax`, `push eax`, `ret`) | returns with ESP 4 lower | `C! <E-4> <EFLAGS, bit 10 clear> 0000FFFF` |
| `bad_df.hex` | `FD C3` (`std`, `ret`) | sets the direction flag | `C! <E> <EFLAGS, bit 10 set> 0000FFFF` |
| `bad_x87.hex` | `D9 E8 C3` (`fld1`, `ret`) | leaves one value on the x87 stack | `C! <E> <EFLAGS, bit 10 clear> 00003FFF` |
| `bad_esp_up.hex` | `58 83 C4 04 FF E0` (`pop eax`, `add esp, 4`, `jmp eax`) | returns with ESP 4 higher | `C! <E+4> <EFLAGS, bit 10 clear> 0000FFFF` |

T01's 'ops' image calls them in that order (ESP, DF, x87, ESP up), then `bad` (all three), `rec`, `bad` again and `bad_esp` once more. Every `C!` line of one run must show the same E (the ESP of each line minus its expected offset is equal for all of them; E itself is only range-checked, 0009E000-0009F100, so TESTRUN's stack depth is not pinned). So a TESTRUN that reports the wrong ESP, or does not restore ESP, the direction flag or the x87 stack after a bad CALL, fails the next line. EFLAGS is 00000006 / 00000493 / 00000087 / 00000002 / 00000483 in the validation host (the flag bits other than bit 10 and bit 1 are not checked).

## The validation host (tests/fixtures/host/)

There is no real BOOT, SYS or TESTRUN yet, so the fixtures were checked on a validation host kept in the repository (hand-typed hex like everything else; `python3 tests/fixtures/host/validate.py [boot|sys|call]` re-runs all of it with `tools/build image` and `tools/run`, and compares with the strings in this file):

- `boot_host.hex`: a 512-byte boot sector built from the `idt` probe, standing in for BOOT: reads the 35 sectors (17 to 0x7E00, 18 to 0xA000), mode 13h, enters 32-bit mode with the catch-all IDT (crash handler printing `X` and four dwords, then rebooting), stores FONT_PTR = 0x000C8280 and BOOT_DRIVE = 0, sends `BDFVP` and jumps to 0x7E00 with ESP = 0x9F000. Placed with `--use M00=tests/fixtures/host/boot_host.hex`.
- `sys_standin.hex`: stand-in SYS at 0x8200 (stubs, PUTC, HEX32, DUMP, HALT as DESIGN.md section 9 says; each body saves and restores every register with `pushad`/`popad`; three 8-byte slack lines of `90` in PUTC, HEX32 and DUMP are where `validate.py sys` puts register changes to break them on purpose).
- `call_host.hex`: at 0x7E00 (MAIN's slot), with its own PUTC and HEX32 helpers (as boot_fixture); it calls the six routines in a table at 0x7EED (0xA750, 0xA760, 0xA770, 0xA780, 0xA740, 0xA700) and prints one line per call: ESP before, ESP after, EFLAGS after, x87 tag word (after `fnstenv`, before it restores ESP, `cld` and `fninit`), then `HALT`.

**The validation host is not the real thing.** The first real pass of T01 (and of every TestImage-based test) is the real validation step: until then nothing has run TESTRUN, and the fixtures were only checked against stand-ins. When the real BOOT, SYS and TESTRUN exist, re-check with `tools/test M00`, `M02` and `T01`.

## What the validation covered

Everything below ran in v86 0.4.0 through `tools/run` on the validation host.

- boot_fixture with the three markers: serial text exactly `BDFVPM000C8280 00 0009F000\nK 44332211 88776655 CCBBAA99\nS 00000001\nX 00007FF1 00000008 00000002 00000000\n`, then `BDFVP` again after the reboot (the whole sequence repeats); the sync-1 screenshot has 64,000 pixels, all (168, 0, 0). Without markers the K line reads `CCCCCCCC CCCCCCCC CCCCCCCC`.
- sys_fixture with the stand-in SYS routines: the exact text above, byte for byte. Then each of the three stand-ins (PUTC, HEX32, DUMP) was broken on purpose, one at a time, by changing EAX, EBX, ECX, EDX, ESI, EDI, by leaving ESP 4 lower (`push [esp]` before `ret`), by setting the direction flag (`std`), and by combinations (b+f, c+p): in every case the fixture printed exactly the right letters (`a`, `b`, `c`, `d`, `s`, `i`, `p`, `f`, `bf`, `cp`) for the broken entry's calls only and `ok` for the others, in the right place, and the later calls still gave their normal text (30 variants). Not tried: an ESP that comes back higher than it should (an extra `pop`).
- rec, bad and the four single-fault routines, called from `call_host.hex`: rec leaves EAX..EDI as above (checked earlier from a small host that printed 0x5900..0x5914: `11111111 22222222 33333333 44444444 55555555 66666666`) and no rule broken (ESP 0009F000 before and after, EFLAGS bit 10 clear, tag 0000FFFF); bad_esp: ESP 0009EFFC after, nothing else; bad_df: ESP unchanged, EFLAGS 00000493 (bit 10 set), tag 0000FFFF; bad_x87: ESP unchanged, bit 10 clear, tag 00003FFF; bad_esp_up: ESP 0009F004 after, nothing else; bad: ESP 0009EFFC, EFLAGS 00000483, tag 00003FFF. After `mov esp`, `cld`, `fninit` the host reads tag 0000FFFF and EFLAGS bit 10 clear again.
- Video memory 0xAFA00-0xAFFFF (below the 64,000 screen bytes) can be written and read back (it reads 0 at start): T01 and PRESENT's test rely on this for their guard after the picture.

Not yet validated (needs the real modules): the fixtures against the real BOOT (its FONT_PTR value, its drive byte from the BIOS, the real 4th dword of the `X` line), against the real SYS (its stub table; preservation was only checked on stand-ins that use `pushad`/`popad`), and the `C!` line and recovery of the real TESTRUN.

## frame_sync (0xA700) and wait_tick_patch (0x8310): MAIN's frame sync

MAIN's test needs one `S <FRAME>` line per frame and a `G` from the runner before the next frame, without TESTRUN. PRESENT's WAIT_TICK stub (8 bytes at 0x8310) is overwritten by `wait_tick_patch.hex` (`mov ebp, 0xA700; jmp ebp; pad`), so MAIN's own `call WAIT_TICK` goes to `frame_sync.hex`. `tools/build image --patch 0x8310=...` allows this overwrite (the patch must lie entirely inside one placed part, patches must not overlap each other; every other overlap stays refused, and the image listing shows each patch). PACE_INIT and COPY stay the real PRESENT code; the pacing wait is replaced by the runner's `G`, so the frames are not paced (the model does not predict real time).

The fixture compares FRAME (0x1004) with the limit dword at 0xA7F8 (data: the model writes the image's frame count there). At or above the limit it jumps to SYS.HALT (`\nHALT\n`). Below it, it sends `S `, FRAME as 8 hex digits and a newline through SYS, then waits for one COM1 byte (polls port 0x3FD bit 0, reads port 0x3F8; the byte is the runner's `G`) and returns to MAIN. It changes EAX, EDX and EBP, never ESP, the direction flag or the x87 stack. Because BOOT's `P` is followed at once by MAIN's first sync line, the first line of a MAIN run reads `BDFVPS 00000000` (the runner accepts `BDFVP` in front of an `S` line).

Coding sheet of `frame_sync.hex` (one row per hex line; card ids from cards/REFERENCE.md):

| Line | Addr | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| 1 | 0xA700 | mov eax, [FRAME] | R-ABS-LOAD-EAX | A1 04 10 00 00 |
| 2 | 0xA705 | cmp eax, [0xA7F8] (the limit) | R-ABS-ALU-LOAD | 3B 05 F8 A7 00 00 |
| 3 | 0xA70B | jb +7 (below the limit: skip the halt jump) | R-JB | 72 07 |
| 4 | 0xA70D | jmp SYS.HALT (long jump through EBP) | R-JMP-SEQ, R-ENT-SYS-HALT | BD 18 82 00 00 FF E5 |
| 5 | 0xA714 | mov al, 'S' | R-MOV-IMM8 | B0 53 |
| 6 | 0xA716 | call SYS.PUTC | R-CALL-SEQ | BD 00 82 00 00 FF D5 |
| 7 | 0xA71D | mov al, ' ' | R-MOV-IMM8 | B0 20 |
| 8 | 0xA71F | call SYS.PUTC | R-CALL-SEQ | BD 00 82 00 00 FF D5 |
| 9 | 0xA726 | mov eax, [FRAME] | R-ABS-LOAD-EAX | A1 04 10 00 00 |
| 10 | 0xA72B | call SYS.HEX32 | R-CALL-SEQ | BD 08 82 00 00 FF D5 |
| 11 | 0xA732 | mov al, 0x0A | R-MOV-IMM8 | B0 0A |
| 12 | 0xA734 | call SYS.PUTC | R-CALL-SEQ | BD 00 82 00 00 FF D5 |
| 13 | 0xA73B | mov edx, 0x3FD (line status port) | R-PORT-3FD | BA FD 03 00 00 |
| 14 | 0xA740 | in al, dx (loop head) | R-IN-DX | EC |
| 15 | 0xA741 | test al, 1 (a byte has arrived) | R-TEST-AL-IMM | A8 01 |
| 16 | 0xA743 | je 0xA740 (back 5) | R-JE | 74 FB |
| 17 | 0xA745 | mov edx, 0x3F8 | R-PORT-3F8 | BA F8 03 00 00 |
| 18 | 0xA74A | in al, dx (read the `G`) | R-IN-DX | EC |
| 19 | 0xA74B | ret | R-RET | C3 |

Coding sheet of `wait_tick_patch.hex`:

| Line | Addr | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| 1 | 0x8310 | mov ebp, 0xA700; jmp ebp; pad (a stub, as section 6) | R-CONV-STUB | BD 00 A7 00 00 FF E5 CC |

### The frame-sync check without MAIN: `python3 tests/fixtures/host/validate.py frame`

The real BOOT (`src/M00.hex`) and SYS (`src/M02.hex`), the stand-in MAIN and PRESENT below, the patch and the fixture, run through `tools/run` with a plan of 40 frames. It checks: the serial text is `BDFVP`, then `S 00000000` to `S 00000027`, then `\nHALT\n`; the runner answered all 40 S lines (frames without steps at once: the check prints the median and the slowest time between S lines); three keys sent at syncs 3, 6 and 10 arrive (the stand-in reads one scancode byte per frame and fills the screen with `(FRAME + last scancode) & 0xFF`, so the colour in each of 8 screenshots, at syncs 2, 3, 5, 6, 8, 12, 13 and 39, shows which frame and which key it saw); no crash. Result on 2026-12-16: all of it exact, 40 frames in about 1.5 to 1.7 s, median about 5 to 11 ms between S lines.

`host/main_standin.hex` (at 0x7E00, 79 bytes):

| Line | Addr | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| 1 | 0x7E00 | cld | R-CLD | FC |
| 2 | 0x7E01 | mov dword [FRAME], 0 | R-ABS-MOV-IMM32 | C7 05 04 10 00 00 00 00 00 00 |
| 3 | 0x7E0B | mov dword [0x5040], 0 (K = the last scancode seen; MAIN's scratch dword) | R-ABS-MOV-IMM32, R-SCR-MAIN | C7 05 40 50 00 00 00 00 00 00 |
| 4 | 0x7E15 | in al, 0x64 (loop head: keyboard status) | R-IN-IMM | E4 64 |
| 5 | 0x7E17 | test al, 1 | R-TEST-AL-IMM | A8 01 |
| 6 | 0x7E19 | je +7 (no byte: skip the read) | R-JE | 74 07 |
| 7 | 0x7E1B | in al, 0x60 | R-IN-IMM | E4 60 |
| 8 | 0x7E1D | mov [K], al | R-ABS-STORE-AL | A2 40 50 00 00 |
| 9 | 0x7E22 | mov eax, [FRAME] | R-ABS-LOAD-EAX | A1 04 10 00 00 |
| 10 | 0x7E27 | add eax, [K] | R-ABS-ALU-LOAD | 03 05 40 50 00 00 |
| 11 | 0x7E2D | mov edi, BACKBUF (0x20000) | R-MOV-IMM32 | BF 00 00 02 00 |
| 12 | 0x7E32 | mov ecx, 64000 | R-MOV-IMM32 | B9 00 FA 00 00 |
| 13 | 0x7E37 | rep stosb (fill with AL) | R-REP-STOSB | F3 AA |
| 14 | 0x7E39 | call PRESENT.WAIT_TICK (0x8310) | R-CALL-SEQ | BD 10 83 00 00 FF D5 |
| 15 | 0x7E40 | call PRESENT.COPY (0x8300) | R-CALL-SEQ | BD 00 83 00 00 FF D5 |
| 16 | 0x7E47 | inc dword [FRAME] | R-ABS-INC | FF 05 04 10 00 00 |
| 17 | 0x7E4D | jmp 0x7E15 (back 58) | R-JMP-SHORT | EB C6 |

`host/present_standin.hex` (at 0x8300, 45 bytes; stubs as in section 6, bodies as DESIGN.md section 9 PRESENT; WAIT_TICK's body is only `ret` because the patch replaces its stub):

| Line | Addr | Instruction in words | Card id | Bytes |
|---|---|---|---|---|
| 1 | 0x8300 | stub +0 COPY: mov ebp, 0x8318; jmp ebp; pad | R-CONV-STUB | BD 18 83 00 00 FF E5 CC |
| 2 | 0x8308 | stub +8 PACE_INIT: mov ebp, 0x832B; jmp ebp; pad | R-CONV-STUB | BD 2B 83 00 00 FF E5 CC |
| 3 | 0x8310 | stub +16 WAIT_TICK: mov ebp, 0x832C; jmp ebp; pad (overwritten by the patch) | R-CONV-STUB | BD 2C 83 00 00 FF E5 CC |
| 4 | 0x8318 | COPY body: mov esi, BACKBUF | R-MOV-IMM32 | BE 00 00 02 00 |
| 5 | 0x831D | mov edi, VGA (0xA0000) | R-MOV-IMM32 | BF 00 00 0A 00 |
| 6 | 0x8322 | mov ecx, 16000 (dwords) | R-MOV-IMM32 | B9 80 3E 00 00 |
| 7 | 0x8327 | cld | R-CLD | FC |
| 8 | 0x8328 | rep movsd | R-REP-MOVSD | F3 A5 |
| 9 | 0x832A | ret | R-RET | C3 |
| 10 | 0x832B | PACE_INIT body: ret | R-RET | C3 |
| 11 | 0x832C | WAIT_TICK body: ret | R-RET | C3 |

Like the rest of the validation host these are stand-ins; the first real pass of `tools/test M01` is the real validation of the frame sync with the real PRESENT, MAIN and the full game (the S-line timing with the real code is not known until then).
