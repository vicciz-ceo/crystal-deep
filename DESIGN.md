# Crystal Deep: a 3D maze written in bare machine-code bytes

Design document, v1.0: the game as built (after two reviews, a verification, the workshop and the integration). Section 14 lists what changed in each version.

## 1. The project

A first-person 3D maze explorer, written entirely as bare x86 machine-code bytes by Haiku agents. No compiler, assembler, linker, disassembler or debugger ever touches it. It boots on a PC with no operating system, from our own boot loader, and runs in a web page through v86, an open-source PC emulator.

## 2. The game

You are lost in an underground labyrinth. Seven crystal veins run through its walls. Walk into a crystal wall to mine it: the block vanishes, which also opens new paths. When all seven are mined, the sealed gate starts to glow. Walk through it to escape.

Version 1:
- 320×200 pixels, 256 colours (VGA mode 13h), shown at 4:3 like a CRT
- wall textures computed at startup from integer formulas (no stored images)
- distance fog; walls facing north/south drawn darker than east/west; crystals and the open gate glow
- smooth movement with wall sliding; arrow keys or WASD
- minimap (M toggles it), crystal counter, title screen, escape screen
- PC-speaker sound effects

Later ideas: a random maze on every boot, textured floor and ceiling, sprites, a timer.

## 3. Rules (hardcore mode, chosen by the user)

1. Program files contain hex digits and whitespace only. Every byte is written as exactly two hex digits, and bytes are separated by whitespace (so counting bytes means counting pairs). No notes, comments, labels or listings anywhere. A lint step rejects anything else. Layout convention: one instruction per line.
2. Nobody uses an assembler, compiler, linker, disassembler or debugger. No tool translates, generates, decodes or interprets program bytes. One exception, counting: the build tool reports the address at which each line of a program file starts, and its offset from the slot start in decimal (the "ruler"); the test tool uses the same counting to name the module and line that hold a crash address. Agents work out every byte, offset and jump distance themselves.
3. Allowed workshop, outside the program:
   - this document, and one module card (specification) per module
   - the instruction reference card, like a printed opcode chart; its entries are checked by running test snippets, not by a disassembler
   - the build tool: lints, prints the ruler, places each module's bytes at its fixed address and pads the gaps
   - the test runner: boots an image in v86, sends keys and serial input, records the screen, the serial output and the PC speaker, and detects crashes and hangs. It never reads emulator memory or registers.
   - expected results, computed by `tools/model` from this specification, never from program bytes
   - test data: bootstrap fixtures, test descriptors, fixture tables (not part of the program)
4. The program may report status through the serial port, including its own crash report (section 5). That is its own output, i.e. "running it and seeing".
5. Agents run only the test command, `tools/test <module>`. They do not run code of their own.

## 4. Platform

- Machine: a PC as emulated by v86, npm package `v86` version 0.4.0 (a bundler-friendly repackage of v86 from January 2023; its `build/binaries.js` embeds the emulator's WebAssembly, SeaBIOS and the VGA BIOS). 32 MB RAM. The web page loads `build/index.js` and `build/binaries.js` from cdn.jsdelivr.net/npm/v86@0.4.0. The test runner uses the same files from the npm package and checks their SHA-256:
  - `index.js` 1bda00bc006fc7a3e5441674f6a3ce0a34d8480f9d4619acca231343bbca3d01
  - `binaries.js` 596e019111c0667505951b9f2b799698fde25a70bb6d444e0470c9132ebd2aff
- Boot medium: a 1.44 MB floppy. The page and the test runner pad the 18,432-byte image with zeros to exactly 1,474,560 bytes (a shorter buffer makes v86 guess a smaller floppy geometry and the second read fails).
- The same image should also boot in QEMU and on PCs with legacy BIOS boot (nice to have, not tested in v1). COM1 diagnostics are v86-only in v1: SYS does not initialise the UART.
- Every page that loads v86 0.4.0 sets `globalThis.DEBUG = false` first (the build reads that undefined global after every serial byte), and serves the embedded files to v86 itself because `data:` fetches are blocked in claude.ai frames.

### Platform facts, proven on 2026-12-16 in v86 0.4.0 (probes in `probes/`, runnable with one command each)

| Fact | Probe |
|---|---|
| Two int 13h AH=02h reads (17 sectors c0 h0 s2 → 0x7E00, 18 sectors c0 h1 s1 → 0xA000) load the whole image; GDT, PE bit and far jump work; COM1 output works in both modes without UART set-up | `pm`: serial `BXYP` |
| Without an IDT, any CPU exception stops the emulator (page error `unreachable`); there is no reboot | `pm` (ends in `ud2`) |
| A catch-all IDT of 32 interrupt gates at 0x600 plus a handler works: `ud2` and `int3` reach the handler, which prints the faulting EIP (`X 00007C5A 00000008 …`); `out 0x64, 0xFE` then reboots cleanly | `idt`, `idt3` |
| Keyboard polling (port 0x64 bit 0, then port 0x60) works with interrupts off; codes are set 1; releases have bit 7 set; arrows arrive as `E0` + code; scancodes sent by the runner arrive in order | `kb` |
| x87 works after the PE switch; the MATH recipe reproduces round(sin(2πi/1024)·65536) exactly for all 1,024 entries | `pit`, `sin` |
| PIT channel 0 latch reads work and run on real time: with reload 0x4DAE, 60 wraps take 1,000 ms | `pit` |
| Elapsed-time pacing (free-running PIT, wait until 19,886 ticks have passed since the last frame): 60 frames take about 1,000 ms; with 20 ms of work per frame, 60 frames take about 1,218 ms (50 fps, not 30) | `pace` |
| COM1 output silently drops byte 0xFF, so all serial output must be ASCII | `sin` |
| The screen canvas is exactly 320×200 in mode 13h; a 6-bit DAC value v shows as `(v << 2) \| (v & 1) × 3` | first boot probe, v86 source |
| From the 0.4.0 source: port 0x3DA bit 3 is never set in graphics modes (never wait on it); a PIT reload of 0 is stored as 65,535; port 0x61 bit 0 switches the speaker (events `pcspeaker-enable/-disable`), channel 2 programming sends `pcspeaker-update`; window blur releases held keys; port 0x64 command 0xFE reboots | source |
| From the reviewers' probes: int 13h works with interrupts off; int 10h AX=1130h BH=03h returns C000:8280 in 0.4.0 (C000:8440 in 0.5.494), so the font must be located at boot; serial input works (`serial0_send`, poll port 0x3FD bit 0, read port 0x3F8) | reviewers |
| In a claude.ai-style frame: WebAssembly compiles, `blob:` workers run (v86's timer needs them), `blob:` audio worklets load, `data:` fetches are blocked, module imports from cdn.jsdelivr.net are allowed by the policy | frame check |
| The SYNC handshake works (the runner answers `S n` with `G` after its steps); screenshots of a programmed DAC match the 6-to-8-bit rule for every pixel; the screen canvas is 300×150 and hidden in text mode, 320×200 and shown in mode 13h | `sync` |
| Speaker events reach the runner even with `disable_speaker: true` (no AudioContext needed). `pcspeaker-update` carries [PIT mode, reload] and fires on every write to port 0x43 or 0x42, so BEEP's three writes give three updates and only the last holds the full divisor (mode 3, reload 1356); every write to port 0x61 fires `pcspeaker-enable` or `-disable`, even when the bits do not change. The BIOS beeps at every boot (enable, updates, disable about 65 ms in), so sound tests ignore events before the program's `P` | `spk` |
| The program's first serial byte arrives about 0.4–0.6 s after the emulator starts | all |
| SeaBIOS int 13h refuses a read that crosses a 64 KB boundary. BOOT's two reads end at 0xA000 and 0xC400, inside the first 64 KB, so they are safe; any later change to the reads must keep it so | card checker (`tests/refcard`) |
| v86 uses only 24 bits of the base of a 16-bit `lgdt`; v86 ignores the real-mode IDTR base for `int`; reading port 0x61 never returns bits 0 and 1 (read-modify-write still works: never test those bits); the PIC master mask after boot is 0xB8; with IF = 1 a pending IRQ is delivered at once, so interrupts stay off after BOOT and no module uses `sti` | card checker |
| Every byte sequence on the reference card does what the card says on the emulated CPU: 1,311 hand-typed snippets and 34 formula checks cover 464 of its 466 ids (the other two are a file rule and a method); deliberate errors put into the card were all caught | `tools/refcheck` |

### Web page (phase 8)

One HTML file published as a claude.ai artifact: a retro monitor with a Power button, the screen, controls help, the program's bytes on display and size facts. The program hex is embedded in the page.
- `tools/web` builds it (`build/web/index.html`) from `web/index.html`: it embeds the text of every `src/<ID>.hex` part with its address, and checks that the page's assembly (gaps 0xCC, then zeros to 1,474,560 bytes) equals `tools/build`'s image byte for byte. No emulator file ships with the page.
- Power on downloads v86 from jsDelivr (about 2.9 MB) and then constructs the emulator, so its AudioContext may be made after the click's user activation has expired: the page records every AudioContext and resumes a suspended one on the next key or pointer press. Options: `disable_speaker: false`, `disable_mouse: true` (the program never reads the mouse), `autostart: true`.
- The 320×200 screen is shown in a 4:3 box (`aspect-ratio: 4/3`, `image-rendering: pixelated`), like a CRT. The raycaster's wall height assumes this.
- Power on and a click on the screen give the screen the keyboard focus; Tab always leaves it (the page stops Tab before v86 sees it). v86's keyboard adapter listens on the window, calls `preventDefault` for keys it handles, and releases held keys on blur. Touch buttons send scancodes.
- If jsDelivr cannot be reached, the page says so plainly and Power on tries again with a fresh URL. If the virtual PC stops (its instruction counter stands still for two checks 2 s apart while the page is visible), the page says so; Restart resets the CPU and runs the emulator again, which also restarts a stopped one.

## 5. Boot sequence (module BOOT, 512 bytes at 0x7C00)

The BIOS loads disk sector 1 to 0x7C00 and jumps to it in 16-bit real mode with DL = boot drive. BOOT sends a letter to COM1 after each stage, so a missing letter shows where it stopped: `B D F V P`.

1. `cli`; DS = ES = SS = 0; SP = 0x7C00; `cld`; store DL as a byte at BOOT_DRIVE (0x109C). Interrupts stay off: int 13h and int 10h work with interrupts off (SeaBIOS enables them internally where it needs them).
2. Send `B` to COM1 (port 0x3F8).
3. Read the rest of the program with int 13h AH=02h, drive = BOOT_DRIVE:
   - 17 sectors: cylinder 0, head 0, sectors 2–18 → 0x0000:0x7E00
   - 18 sectors: cylinder 0, head 1, sectors 1–18 → 0x0000:0xA000
   - on error (CF set): reset the disk (AH=00h) and retry, up to 3 tries per read; if all fail, send `E` and stop (`cli`, `hlt`, jump back to `hlt`).
   - Send `D`.
4. Get the BIOS 8×8 font (characters 0–127): int 10h AX=1130h BH=03h returns ES:BP. Store BP as a word at 0x1000 and ES as a word at 0x1002. Send `F`.
5. Set video mode 13h: int 10h AX=0013h. Send `V`.
6. `cli`; `cld`; `lgdt` (GDTR inside BOOT); EAX = CR0; set bit 0; CR0 = EAX; far jump to selector 0x08, offset of the 32-bit part.
7. 32-bit part: DS = ES = FS = GS = SS = 0x10; ESP = 0x9F000.
8. FONT_PTR (dword at 0x1000) = (word at 0x1002) × 16 + (word at 0x1000). This is done here, in 32-bit code, because it needs no operand-size prefixes.
9. Build the IDT: 32 interrupt gates at 0x0600–0x06FF, all pointing to CRASH (inside BOOT). Gate bytes: offset bits 0–15, `08 00`, `00`, `8E`, offset bits 16–31. Load it with `lidt`; the IDTR is 6 bytes: `FF 00` (limit) then `00 06 00 00` (base).
10. Send `P`; jump to MAIN at 0x7E00 (in test images, TESTRUN sits there).

CRASH handler (inside BOOT, 32-bit code): DS = 0x10; send `X`, then four dwords read from [ESP], [ESP+4], [ESP+8], [ESP+12], each as a space and 8 uppercase hex digits, then a newline; then reboot with `out 0x64, 0xFE`, followed by `hlt` and a jump back to the `hlt`. For exceptions without an error code the line reads `X <EIP> 00000008 <EFLAGS> …`; with an error code (vectors 8, 10–14, 17) it reads `X <error code> <EIP> 00000008 …`. A jump into slot padding (`CC` = `int3`) reports the address just after that CC byte.

Descriptor tables (inside BOOT):
- GDT: null descriptor; 0x08 = code (base 0, limit 4 GB, 32-bit, ring 0): `FF FF 00 00 00 9A CF 00`; 0x10 = data: `FF FF 00 00 00 92 CF 00`.
- GDTR, 6 bytes: limit `17 00`, then the GDT's 4-byte address, little-endian. (A wrong byte order here stops the machine before `P`; this happened in a probe.)

Everything after BOOT runs in flat 32-bit protected mode with interrupts off. The A20 line is not needed: nothing lives above 1 MB.

## 6. Conventions for 32-bit modules

- **Calls**: `mov ebp, target` then `call ebp`: bytes `BD t0 t1 t2 t3 FF D5`, where t0–t3 is the target address, little-endian. Never `E8` (call rel32). The reference card lists every entry address as ready-made bytes. Return with `ret` (C3).
- **Long jumps** (beyond the reach of a short jump): `mov ebp, target` then `jmp ebp`: `BD t0 t1 t2 t3 FF E5`. For a long conditional jump, put a short jump with the opposite condition over it.
- **Short jumps**: `EB rel8`, and the conditional forms `7x rel8`. rel8 = target address − address of the next instruction, as one byte (backward: 256 − distance). The ruler gives the address of every line. Place helpers and loop heads before the code that uses them, so most distances are backward and known when written.
- **Entry points**: a module with one entry starts its code at the first byte of its slot. In a module with several entries, every entry, including +0, is an 8-byte stub at slot+0, +8, +16, …: `BD <body address> FF E5 CC` (jump to the body through EBP). The bodies start right after the stub table.
- **Registers**: any call may change EAX, EBX, ECX, EDX, ESI, EDI, EBP and the flags. ESP must come back unchanged. EBP belongs to the call and jump sequences: never keep a value in it. Keep anything that must survive a call either in the module's own scratch block (64 bytes at 0x5000 + 0x40 × nn for module Mnn, section 7) or on the stack (`push` before the call, `pop` after it; every push is popped before `ret`). SYS functions preserve every register except EBP.
- **ESP and EBP**: only BOOT sets ESP (`BC`, mov esp, imm32). Any module may read it with `8B F4` (mov esi, esp) and nothing else. TESTRUN alone writes it again: after a CALL that broke it, it restores its saved ESP with `8B 25 <addr32>` (mov esp, [addr32]). EBP is used only in the call and jump sequences, which include the call through an address stored in memory, `8B 2D <addr32> FF D5` (mov ebp, [addr32]; call ebp), for TESTRUN's CALL op.
- Direction flag clear and x87 register stack empty on entry and exit.
- Parameters and results pass through fixed global variables (section 8), or the registers named in the module table. A module never depends on another module's internal layout.
- **Arithmetic**: products that can exceed 31 bits use one-operand `imul r/m32` (signed) or `mul r/m32` (unsigned) into EDX:EAX, then `shrd eax, edx, 16` to take (EDX:EAX) >> 16. Each module card says which values are signed and which are unsigned, and so which jump conditions apply (JL/JG for signed, JB/JA for unsigned).
- Unused bytes of a slot are CC (filled by the build tool). A stray jump into them reports a crash with its address.
- Little-endian everywhere. "FX" = signed 16.16 fixed point (value × 65536).
- Map coordinates: x grows to the right (east), y grows downward (south). Angles run 0–1023 for a full circle: 0 = east, 256 = south, 512 = west, 768 = north. Increasing the angle turns clockwise on the minimap, i.e. to the right.

## 7. Memory map

| Address | Size | Contents |
|---|---|---|
| 0x00000–0x004FF | | BIOS interrupt table and data area: do not touch |
| 0x00600–0x006FF | 256 B | IDT: 32 gates (BOOT) |
| 0x01000–0x011FF | 512 B | GLOBALS (section 8) |
| 0x02000–0x0223F | 576 B | MAP: 24×24 cells, MAP[y×24 + x] |
| 0x03000–0x034FF | 1,280 B | CAMX: 320 dwords (FX) |
| 0x04000–0x04FFF | 4 KB | SIN: 1,024 dwords (FX) |
| 0x05000–0x057FF | 2 KB | SCRATCH: 64 bytes per module, module Mnn at 0x5000 + 0x40 × nn (M00 at 0x5000 … M31 at 0x57C0); free for the module's own use, never read by tests |
| 0x05800–0x058FF | 256 B | TESTRUN's scratch (test images only) |
| 0x05900–0x05FFF | 1,792 B | scratch for test fixtures (test images only) |
| 0x07C00–0x0A6FF | 11,008 B | the program's modules (section 9) |
| 0x0A700–0x0AFFF | 2,304 B | test images only: fixture data |
| 0x0B000–0x0C3FF | 5,120 B | test images only: test descriptor (320 commands) |
| 0x10000–0x11FFF | 8 KB | SHADE: 32 levels × 256 colours |
| 0x20000–0x2F9FF | 64,000 B | BACKBUF: the 320×200 frame being drawn, BACKBUF[y×320 + x] |
| 0x31000–0x37FFF | 28 KB | TEX: texture n (1–7) at 0x30000 + n×0x1000; 64×64 bytes, texel (u, v) at + v×64 + u |
| below 0x9F000 | | stack (ESP starts at 0x9F000, grows down) |
| 0xA0000–0xAF9FF | 64,000 B | VGA screen |
| 0xC0000– | | VGA BIOS ROM (the font lives here) |

BOOT loads disk sectors 2–36 to 0x7E00–0xC3FF, so the image file is 18,432 bytes (36 sectors).

## 8. Global variables (dwords unless noted)

| Address | Name | Meaning |
|---|---|---|
| 0x1000 | FONT_PTR | linear address of the BIOS 8×8 font (BOOT, section 5) |
| 0x1004 | FRAME | frame counter |
| 0x1008 | STATE | 0 = title, 1 = playing, 2 = escaped |
| 0x100C | CRYSTALS | crystals mined so far |
| 0x1010 | CRYSTALS_TOTAL | crystals in the level |
| 0x1014 | GATE_OPEN | 0 or 1 |
| 0x1018 | SHOW_MAP | 0 or 1 |
| 0x101C | SOUND_LEFT | frames left on the current beep |
| 0x1020 | POS_X | player x, FX (always ≥ 1.0) |
| 0x1024 | POS_Y | player y, FX |
| 0x1028 | ANGLE | 0–1023 (CAMERA masks it back into range) |
| 0x102C | DIR_X | FX, signed |
| 0x1030 | DIR_Y | FX, signed |
| 0x1034 | PLANE_X | FX, signed: camera plane, 0.66 × the right-hand perpendicular of DIR |
| 0x1038 | PLANE_Y | FX, signed |
| 0x103C | PACE_LAST | low word: PIT count when WAIT_TICK last returned |
| 0x1040 | COL | current screen column, 0–319 |
| 0x1044 | RAY_DIR_X | FX, signed |
| 0x1048 | RAY_DIR_Y | FX, signed |
| 0x104C | DELTA_X | FX, unsigned |
| 0x1050 | DELTA_Y | FX, unsigned |
| 0x1054 | SIDE_X | FX, unsigned |
| 0x1058 | SIDE_Y | FX, unsigned |
| 0x105C | STEP_X | +1 or −1 |
| 0x1060 | STEP_Y | +1 or −1 |
| 0x1064 | MAP_X | cell x, signed |
| 0x1068 | MAP_Y | cell y, signed |
| 0x106C | HIT_SIDE | 0 = crossed a vertical grid line (east/west face), 1 = horizontal (north/south face) |
| 0x1070 | HIT_CELL | cell value that was hit (1–6) |
| 0x1074 | PERP_DIST | FX, unsigned, ≥ 0x400 |
| 0x1078 | LINE_H | wall slice height in pixels, ≥ 1 (can exceed 200) |
| 0x107C | TEX_X | texture column 0–63 |
| 0x1080 | DRAW_X | left edge for GLYPH, TEXT and RECT, pixels, signed |
| 0x1084 | DRAW_Y | top edge, pixels, signed |
| 0x1088 | DRAW_COLOR | palette index |
| 0x108C | DRAW_SCALE | 1–4 |
| 0x1090 | TXT_PTR | address of a 0-terminated ASCII string |
| 0x1094 | RECT_W | rectangle width, pixels |
| 0x1098 | RECT_H | rectangle height, pixels |
| 0x109C | BOOT_DRIVE | byte: DL as passed by the BIOS |
| 0x1100 | KEYS[128] (bytes) | 1 while the key with that scancode is held |
| 0x1180 | KEYS_HIT[128] (bytes) | set to 1 when a key goes from released to held; whoever reacts clears it |

Scancodes (set 1): Esc 0x01, W 0x11, A 0x1E, S 0x1F, D 0x20, M 0x32, Enter 0x1C, Space 0x39, Up 0x48, Down 0x50, Left 0x4B, Right 0x4D. Arrow keys arrive as E0 followed by the code; INPUT ignores E0, so arrows land on the same codes as the keypad.

## 9. Modules

Each module lives in `src/<ID>.hex` and occupies a fixed slot. One agent writes each module.

| ID | Name | Slot | Max bytes | Entries (registers in) | Wave |
|---|---|---|---|---|---|
| M00 | BOOT | 0x7C00 | 512 (ends 55 AA) | – | 0 |
| T01 | TESTRUN (test images; takes MAIN's slot) | 0x7E00 | 1,024 | +0 | 0 |
| M02 | SYS | 0x8200 | 256 | +0 PUTC(AL), +8 HEX32(EAX), +16 DUMP(ESI = address, ECX = count), +24 HALT | 0 |
| M03 | PRESENT | 0x8300 | 256 | +0 COPY, +8 PACE_INIT, +16 WAIT_TICK | A |
| M04 | INPUT | 0x8400 | 256 | +0 | A |
| M05 | PALETTE | 0x8500 | 256 | +0 | A |
| M06 | MATH | 0x8600 | 256 | +0 | A |
| M07 | SHADE | 0x8700 | 256 | +0 | A |
| M08 | GLYPH | 0x8800 | 256 | +0 DRAW_CHAR(EAX = character 0–127) | A |
| M09 | RECT | 0x8900 | 256 | +0 FILL_RECT | A |
| M10 | TEXT | 0x8A00 | 256 | +0 DRAW_STR, +8 DRAW_NUM(EAX) | B |
| M11 | TEX_STONE (texture 1) | 0x8B00 | 256 | +0 | A |
| M12 | TEX_BRICK (2) | 0x8C00 | 256 | +0 | A |
| M13 | TEX_WOOD (3) | 0x8D00 | 256 | +0 | A |
| M14 | TEX_MOSS (4) | 0x8E00 | 256 | +0 | A |
| M15 | TEX_CRYSTAL (5) | 0x8F00 | 256 | +0 | A |
| M16 | TEX_GATE (6) | 0x9000 | 256 | +0 | A |
| M17 | TEX_GATE_OPEN (7) | 0x9100 | 256 | +0 | A |
| M18 | BACKGROUND | 0x9200 | 256 | +0 | A |
| M19 | RAY_SETUP | 0x9300 | 256 | +0 | B |
| M20 | RAY_DDA | 0x9400 | 512 | +0 | B |
| M21 | COLUMN_DRAW | 0x9600 | 512 | +0 | B |
| M22 | RENDER_FRAME | 0x9800 | 256 | +0 | C |
| M23 | CAMERA | 0x9900 | 256 | +0 | B |
| M24 | MOVE | 0x9A00 | 512 | +0 | C |
| M25 | MINE | 0x9C00 | 256 | +0 TOUCH(EAX = cell index) | B |
| M26 | LEVEL_INIT | 0x9D00 | 256 | +0 | A |
| M27 | MINIMAP | 0x9E00 | 256 | +0 | B |
| M28 | HUD_PLAY | 0x9F00 | 256 | +0 | C |
| M29 | HUD_TITLE | 0xA000 | 256 | +0 | C |
| M30 | HUD_ESCAPED | 0xA100 | 256 | +0 | C |
| M31 | SOUND | 0xA200 | 256 | +0 BEEP(EAX = PIT divisor, EBX = frames), +8 TICK | A |
| D01 | LEVEL (data) | 0xA300 | 1,024 | – | A |
| M01 | MAIN | 0x7E00 | 1,024 | +0 | D |

A wave starts when every module it depends on has passed. The game image uses 0x7C00–0xA6FF (11,008 bytes); the rest of the 18,432-byte image is CC.

**Stub tables** (multi-entry modules; each stub is `BD <body address> FF E5 CC`, and the bodies follow the table):

| Module | Stubs | Bodies from | Bytes left for code |
|---|---|---|---|
| SYS | 4: 0x8200–0x821F | 0x8220 | 224 |
| PRESENT | 3: 0x8300–0x8317 | 0x8318 | 232 |
| TEXT | 2: 0x8A00–0x8A0F | 0x8A10 | 240 |
| SOUND | 2: 0xA200–0xA20F | 0xA210 | 240 |

**Calls and test-time needs.** A module's test image holds BOOT, TESTRUN, SYS, the module, and the modules listed here (all from earlier waves, so already passed). Tables a module reads are made by calling the module that makes them, then checked against the model before use (preflight).

| Module | Calls | Reads (made by) |
|---|---|---|
| TESTRUN | SYS | – |
| GLYPH | – | FONT_PTR (BOOT) |
| TEXT | GLYPH | FONT_PTR |
| RAY_SETUP | – | CAMX (MATH); POS, DIR, PLANE (set by the test) |
| RAY_DDA | – | MAP (fixture map); all its inputs are set by the test, not by RAY_SETUP |
| COLUMN_DRAW | – | SHADE (SHADE), TEX 1–7 (texture modules) |
| CAMERA | – | SIN (MATH) |
| MINE | SOUND.BEEP | MAP (fixture map) |
| MINIMAP | RECT (optional) | MAP (fixture map) |
| LEVEL_INIT | – | LEVEL: the test places a level made by `tools/model` in D01's slot, so LEVEL_INIT does not wait for D01 |
| RENDER_FRAME | BACKGROUND, RAY_SETUP, RAY_DDA, COLUMN_DRAW | CAMX, SIN, SHADE, TEX, MAP; CAMERA sets DIR and PLANE |
| MOVE | CAMERA, MINE.TOUCH (and so SOUND.BEEP) | SIN, MAP, KEYS, KEYS_HIT |
| HUD_PLAY, HUD_TITLE, HUD_ESCAPED | TEXT (and so GLYPH) | FONT_PTR |
| MAIN | everything | everything |

All other modules call nothing and read no table. D01 (LEVEL) is data: it passes when `tools/model` accepts the maze in its card (the level rules below) and a DUMP of 0xA300–0xA54F matches the card byte for byte.

### What each module does

All drawing goes to BACKBUF, never straight to the screen; only PRESENT.COPY and TESTRUN's BLIT copy BACKBUF to 0xA0000. Clipping compares are signed.

**BOOT**: section 5.

**SYS** (preserve every register except EBP): PUTC sends AL to COM1 (port 0x3F8; never 0xFF). HEX32 sends EAX as 8 uppercase hex digits. DUMP sends ECX bytes starting at ESI, each as two uppercase hex digits and a space, a newline after every 16th byte, and a final newline unless one was just sent (ECX = 0 sends nothing). HALT sends a newline, `HALT` and a newline, then stops forever (`cli`, `hlt`, jump back to the `hlt`).

**TESTRUN** (test images only): sends `T` and a newline, then runs 16-byte commands from 0xB000 onward. Each command is four dwords: op, a, b, c.
- 0 END: send `END` and a newline, then SYS.HALT.
- 1 CALL: set EAX = ESI = b, EBX = ECX = c, EDX = EDI = 0, then call address a. Afterwards, if ESP differs from its value before the call, or the direction flag is set, or the x87 tag word (from `fnstenv`) is not 0xFFFF: send `C! `, ESP, a space, EFLAGS, a space, the tag word (HEX32 each) and a newline, then restore ESP, `cld`, `fninit`, and go on.
- 2 DUMP: send `D `, HEX32(a), `:` and a newline, then SYS.DUMP(ESI = a, ECX = b).
- 3 COPY: copy c bytes from address b to address a.
- 4 SET: store dword b at address a.
- 5 SETB: store the low byte of b at address a.
- 6 FILL: store the low byte of b in c bytes from address a.
- 7 BLIT: copy 64,000 bytes from 0x20000 to 0xA0000.
- 8 SYNC: send `S `, HEX32(a) and a newline, then wait until a byte arrives on COM1 (poll port 0x3FD bit 0, then read port 0x3F8). The runner performs the test's action for sync number a (screenshot, keys, a pause) and then sends `G`.
- 9 IDPAL: program the 256 DAC entries so that every palette index shows as a different colour: port 0x3C8 = 0, then for i = 0–255: i & 63, i >> 6 and 0 to port 0x3C9. A screenshot then gives the exact palette index of every pixel: index = (R >> 2) + 64 × (G >> 2).
- any other op: send `OP? `, HEX32(op) and a newline, then SYS.HALT.

TESTRUN keeps its own state (the command pointer, the saved ESP) in its scratch block at 0x5800, since a called module may change every register. Its stack depth is the same at every CALL, so every `C!` line of a run shows the same saved ESP plus the fault (the test checks this). COPY and FILL are only used with a count of 1 or more. It may capture ESP, EFLAGS and the tag word right after the call, restore ESP, `cld` and `fninit` first, and send the `C!` line from the captured values afterwards: the serial output is the same. Its `T` follows BOOT's `P` on the same line (`BDFVPT`).

**PRESENT**:
- COPY: copy 16,000 dwords from 0x20000 to 0xA0000.
- PACE_INIT: program PIT channel 0 as a free-running counter: port 0x43 = 0x34, then `FF`, `FF` to port 0x40. Then read the count (below) and store it in PACE_LAST.
- WAIT_TICK: repeat at most 0x200000 times: read the count; if (PACE_LAST − count) & 0xFFFF ≥ 19,886 (1/60 s), stop. Then PACE_LAST = the last count read. (The limit only guards against a broken timer.)
- Reading the count: port 0x43 = 0x00 (latch channel 0), then read port 0x40 twice: low byte, then high byte.
- Never read port 0x3DA to wait for vertical retrace: in v86 0.4.0's graphics modes bit 3 is never set.

**INPUT**: repeat at most 64 times: read port 0x64; if bit 0 is clear, stop. Read port 0x60 (every byte read uses one of the 64 turns, 0xE0 included). If the status had bit 5 set (a mouse byte), ignore the byte. Ignore 0xE0. If bit 7 is set: KEYS[code & 0x7F] = 0. Otherwise: if KEYS[code] = 0, KEYS_HIT[code] = 1; then KEYS[code] = 1. (Auto-repeat sends repeated make codes; they must not set KEYS_HIT again.)

**PALETTE**: program all 256 DAC entries: port 0x3C8 = 0, then R, G, B for colours 0–255 in order to port 0x3C9. Colour c = hue × 32 + shade, hue = c >> 5, shade = c & 31. Each channel = floor(base × shade / 31). Base colours (R, G, B, each 0–63):

| Hue | Use | Base |
|---|---|---|
| 0 | stone, floor, UI grey | 52, 52, 56 |
| 1 | brick | 58, 22, 14 |
| 2 | wood | 48, 32, 16 |
| 3 | moss | 20, 48, 18 |
| 4 | crystal veins (the rock between them is hue 0) | 20, 60, 63 |
| 5 | gate | 44, 20, 60 |
| 6 | cave ceiling | 14, 18, 34 |
| 7 | gold (UI, player marker) | 63, 52, 16 |

**MATH**: `fninit` first. For i = 0–1023: `fldpi`; `fadd st0, st0`; `fild` dword i; `fmulp`; `fidiv` dword 1024; `fsin`; `fimul` dword 65536; `fistp` dword SIN[i]. (This exact recipe gives round(sin(2πi/1024)·65536) bit for bit in v86 0.4.0, so the test is exact.) CAMX[c] = floor(c × 2048 / 5) − 65536 for c = 0–319.

**SHADE**: SHADE[l × 256 + c] = (c & 0xE0) | max(0, (c & 31) − l), for l = 0–31, c = 0–255.

**Textures**: each module fills one 64×64 texture at 0x30000 + n × 0x1000, texel (u, v) at + v × 64 + u, u and v = 0–63. All formulas are integer; >> is a shift, & a bitwise and. Common noise: n = (u × 7 + v × 13 + ((u × v) >> 3)) & 7.
- 1 stone: mortar if (v & 15) = 0 or ((u + (v & 16)) & 31) = 0. Texel = mortar ? 9 : 18 + n.
- 2 brick: mortar if (v & 7) = 0 or ((u + (v & 8)) & 15) = 0. Texel = mortar ? 12 : 48 + n.
- 3 wood: gap if (u & 15) = 0. Texel = gap ? 70 : 80 + (((u & 15) × 5 + (u >> 4) × 3 + (v >> 3)) & 7).
- 4 moss: mortar as stone. Texel = mortar ? 9 : (((u × 3 + v × 5 + (u & v)) & 15) < 6 ? 112 + n : 18 + n).
- 5 crystal: vein if ((u + v) & 31) < 6 or ((u − v) & 31) < 3. Texel = vein ? 152 + n : 14 + n.
- 6 sealed gate: texel = (v < 6 or v ≥ 58) ? 180 + (n & 3) : ((u & 7) < 3 ? 184 + (n & 3) : 176 + (v & 3)).
- 7 open gate: d = max(|u − 32|, |v − 32|); texel = 184 + ((d >> 1) & 7).

**BACKGROUND**: for y = 0–99, every pixel of row y = 196 + ((99 − y) >> 3) (ceiling, hue 6, darker towards the horizon); for y = 100–199, = 3 + ((y − 100) >> 3) (floor, hue 0, lighter towards the bottom).

**LEVEL** (data at 0xA300): dword START_X (FX), dword START_Y (FX), dword START_ANGLE, dword CRYSTALS_TOTAL (7), then 576 map bytes, row by row. Cell values: 0 empty, 1 stone, 2 brick, 3 wood, 4 moss, 5 crystal, 6 gate. The maze is `tests/level/game.txt` (the four header values, then 24 rows of 24 digits), and the module card points there; the agent only transcribes it. Rules, checked by `tools/model`: every map byte is 0–6; the outer ring (rows 0 and 23, columns 0 and 23) holds only 1–4 or the gate; exactly 7 cells hold 5 and exactly one holds 6; the start is the centre of an empty cell (x.5, y.5); every crystal is reachable (counting mined crystals as opened) and the gate is reachable once all are mined.

**LEVEL_INIT**: copy the 576 map bytes from LEVEL+16 to MAP; POS_X, POS_Y, ANGLE, CRYSTALS_TOTAL from the LEVEL header; CRYSTALS = 0, GATE_OPEN = 0, SHOW_MAP = 1.

**CAMERA**: ANGLE = ANGLE & 1023 (stored back). DIR_X = SIN[(ANGLE + 256) & 1023]; DIR_Y = SIN[ANGLE]. PLANE_X = ((−DIR_Y) × 21627) >> 15; PLANE_Y = (DIR_X × 21627) >> 15 (arithmetic shifts; 21627/32768 = 0.66; the products fit in 32 bits).

**RAY_SETUP** (for column COL):
- cam = CAMX[COL].
- RAY_DIR_X = DIR_X + ((PLANE_X × cam) >> 16); RAY_DIR_Y = DIR_Y + ((PLANE_Y × cam) >> 16). Signed 64-bit products.
- DELTA_X = 0x7FFFFFFF if |RAY_DIR_X| < 16, else floor(2^32 / |RAY_DIR_X|) (EDX = 1, EAX = 0, unsigned `div`). Same for Y.
- MAP_X = POS_X >> 16; MAP_Y = POS_Y >> 16.
- If RAY_DIR_X < 0: STEP_X = −1, SIDE_X = ((POS_X & 0xFFFF) × DELTA_X) >> 16; else STEP_X = +1, SIDE_X = ((0x10000 − (POS_X & 0xFFFF)) × DELTA_X) >> 16. Unsigned 64-bit products. Same for Y.
- If |RAY_DIR_X| < 16, SIDE_X = 0x7FFFFFFF as well (overriding the line above), so that an axis-parallel ray never steps along the axis it does not move on. Same for Y. (The two axes are never both below 16.)
- Tip: X and Y use the same code with addresses 4 apart (POS, DIR, PLANE, RAY_DIR, DELTA, SIDE, STEP, MAP), so one routine addressed through `[ebx + address]` can run twice, with EBX = 0 and EBX = 4.

**RAY_DDA**:
- Repeat at most 64 times: if SIDE_X < SIDE_Y (unsigned): SIDE_X += DELTA_X, MAP_X += STEP_X, HIT_SIDE = 0; else SIDE_Y += DELTA_Y, MAP_Y += STEP_Y, HIT_SIDE = 1. Then if MAP_X > 23 or MAP_Y > 23 (unsigned compares, so negative values count too): HIT_CELL = 1, stop. Else if MAP[MAP_Y × 24 + MAP_X] ≠ 0: HIT_CELL = that value, stop.
- After 64 steps without a hit: HIT_CELL = 1.
- PERP_DIST = (HIT_SIDE = 0 ? SIDE_X − DELTA_X : SIDE_Y − DELTA_Y); if below 0x400 (unsigned), 0x400.
- LINE_H = floor(0x00C80000 / PERP_DIST); if 0, 1.
- W = (HIT_SIDE = 0 ? POS_Y + ((PERP_DIST × RAY_DIR_Y) >> 16) : POS_X + ((PERP_DIST × RAY_DIR_X) >> 16)). Signed 64-bit products.
- TEX_X = (W & 0xFFFF) >> 10; then TEX_X = 63 − TEX_X if (HIT_SIDE = 0 and RAY_DIR_X < 0) or (HIT_SIDE = 1 and RAY_DIR_Y > 0). (Texture columns then increase from left to right on screen for every wall face, except for an occasional one-column wrap at a face corner caused by rounding; tests compare TEX_X exactly with the model and never assert that it rises.)

**COLUMN_DRAW** (for column COL):
- t = 7 if HIT_CELL = 6 and GATE_OPEN = 1, else HIT_CELL. Texture base = 0x30000 + t × 0x1000.
- level = min(20, PERP_DIST >> 15); if t is 5 or 7: level = level >> 1 (glowing); if HIT_SIDE = 1: level = level + 3.
- top = 100 − (LINE_H >> 1); bottom = top + LINE_H (signed). y0 = max(0, top); y1 = min(200, bottom).
- step = floor(0x400000 / LINE_H) (texture rows per pixel, FX); texpos = (y0 − top) × step.
- For y = y0 … y1 − 1: v = (texpos >> 16) & 63; BACKBUF[y × 320 + COL] = SHADE[level × 256 + TEX[base + v × 64 + TEX_X]]; texpos += step.

**RENDER_FRAME**: call BACKGROUND; then for COL = 0–319: RAY_SETUP, RAY_DDA, COLUMN_DRAW.

**MINE**: TOUCH(EAX = cell index 0–575). v = MAP[index].
- v = 5: MAP[index] = 0; CRYSTALS += 1; BEEP(1356, 6). If now CRYSTALS = CRYSTALS_TOTAL: GATE_OPEN = 1; BEEP(2712, 30).
- v = 6 and GATE_OPEN = 1: STATE = 2; BEEP(1140, 20).
- Anything else: nothing.

**MOVE** (once per frame while playing), R = 0x4000:
1. If Left or A (either or both) is held: ANGLE −= 8, once. If Right or D (either or both) is held: ANGLE += 8, once. (Left and Right together cancel.) Then call CAMERA.
2. sp = 0; if Up or W (either or both) is held: sp += 0x0F00, once; if Down or S (either or both) is held: sp −= 0x0F00, once. dx = (DIR_X × sp) >> 16, dy = (DIR_Y × sp) >> 16 (arithmetic shifts; 32-bit products suffice).
3. If dx ≠ 0: s = sign(dx); nx = POS_X + dx; cx = (nx + s × R) >> 16; the two test cells are (cx, (POS_Y − R) >> 16) and (cx, (POS_Y + R) >> 16), in that order. blocked = 0; for each test cell: index = cy × 24 + cx; if MAP[index] ≠ 0 (read at that moment): blocked = 1, and call TOUCH(index). blocked is never cleared within the step: when the first TOUCH mines a crystal and the second test reads the same cell as 0, the step stays blocked. If blocked = 0: POS_X = nx.
4. If dy ≠ 0: the same for y, using the POS_X that step 3 left: s = sign(dy); ny = POS_Y + dy; cy = (ny + s × R) >> 16; test cells ((POS_X − R) >> 16, cy) and ((POS_X + R) >> 16, cy), in that order; blocked starts at 0 again. If blocked = 0: POS_Y = ny.
5. If KEYS_HIT[M]: KEYS_HIT[M] = 0; SHOW_MAP = 1 − SHOW_MAP.

TOUCH is called once for every test that finds a non-zero cell, so one frame can touch the same cell twice (an open gate: two BEEP(1140, 20)) or mine two crystals (two BEEP(1356, 6)), and MOVE always runs all five steps, even when a TOUCH has set STATE = 2.

**MINIMAP**: does nothing if SHOW_MAP = 0. Otherwise each cell (x, y) is a 3×3 block at (244 + 3x, 4 + 3y): empty = colour 3, 1–4 = colour 16, crystal = 159, gate = 176, or 191 when GATE_OPEN = 1. Then the player: a 2×2 dot in colour 255 with its top-left at x0 = 244 + ((3 × POS_X) >> 16) − 1, y0 = 4 + ((3 × POS_Y) >> 16) − 1, and one pixel in colour 255 at (x0 + 1 + ((3 × DIR_X + 0x8000) >> 16), y0 + 1 + ((3 × DIR_Y + 0x8000) >> 16)) (arithmetic shifts).

**GLYPH**: DRAW_CHAR(EAX = character code 0–127), S = DRAW_SCALE. Glyph row r (0–7) is the byte at FONT_PTR + code × 8 + r; bit 7 is the leftmost pixel. For each set bit (column k, row r), fill the S×S block at (DRAW_X + k × S, DRAW_Y + r × S) with DRAW_COLOR, clipped to the screen. Background pixels are left alone. Then DRAW_X += 8 × S.

**RECT**: FILL_RECT fills RECT_W × RECT_H pixels with top-left (DRAW_X, DRAW_Y) with DRAW_COLOR, clipped to the screen. It leaves DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W and RECT_H unchanged.

**TEXT**: DRAW_STR calls DRAW_CHAR for each byte at TXT_PTR up to the 0 byte. DRAW_NUM draws EAX (unsigned) in decimal with no leading zeros ("0" for zero). Both leave DRAW_X just after the last character, so calls chain. TXT_PTR afterwards is not specified.

**HUD_PLAY**: scale 1, colour 255, at (4, 190): `CRYSTALS `, then the number CRYSTALS, `/`, the number CRYSTALS_TOTAL. If GATE_OPEN = 1: colour 191 at (4, 180): `THE GATE IS OPEN`.

**HUD_TITLE**: scale 3, colour 159, at (16, 40): `CRYSTAL DEEP`. Scale 1, colour 255, at (116, 120): `PRESS ENTER`. Scale 1, colour 16, at (68, 140): `ARROWS OR WASD, M = MAP`.

**HUD_ESCAPED**: scale 2, colour 191, at (64, 60): `YOU ESCAPED!`. Scale 1, colour 255, at (116, 120): `PRESS ENTER`.

After HUD_PLAY, HUD_TITLE and HUD_ESCAPED, DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR are not specified (their tests compare the pixels); RECT_W and RECT_H are left unchanged.

The HUD strings are stored inside each HUD module as ASCII bytes ending in 0.

**SOUND**: BEEP(EAX = divisor, EBX = frames): port 0x43 = 0xB6; divisor low byte, then high byte, to port 0x42; port 0x61 = (port 0x61) | 3; SOUND_LEFT = EBX. TICK: if SOUND_LEFT > 0: SOUND_LEFT −= 1, and if it is now 0: port 0x61 = (port 0x61) & 0xFC. SOUND_LEFT is a dword count from 0 to 0x7FFFFFFF (the game uses 1–30, the test up to 0x12345): store and count down the whole dword; a signed or an unsigned test against 0 both work.

**MAIN**: first set 0x1004–0x109B and 0x1100–0x11FF to zero (all globals except FONT_PTR and BOOT_DRIVE; memory is not guaranteed to be zero after a reboot) and switch the speaker off (port 0x61 = (port 0x61) & 0xFC). Then PALETTE, MATH, SHADE, the seven texture modules, PRESENT.PACE_INIT, LEVEL_INIT, CAMERA; STATE = 0. Then loop forever:
- remember STATE; INPUT. Exactly one of the three blocks below runs in each frame: the one for the remembered STATE (a block that changes STATE does not start another block in the same frame).
- STATE 0 (title): ANGLE += 1 (slowly turning camera); CAMERA; RENDER_FRAME; HUD_TITLE. If KEYS_HIT[Enter]: LEVEL_INIT; CAMERA; STATE = 1.
- STATE 1 (playing): MOVE; RENDER_FRAME; MINIMAP; HUD_PLAY.
- STATE 2 (escaped): RENDER_FRAME; HUD_ESCAPED. If KEYS_HIT[Enter]: LEVEL_INIT; STATE = 0 (so the title screen shows a fresh maze).
- If STATE differs from the remembered value: clear all of KEYS_HIT.
- SOUND.TICK; PRESENT.WAIT_TICK; PRESENT.COPY; FRAME += 1.

## 10. Testing (within the hardcore rules)

- **Build** (`tools/build`; `tools/layout.py` holds every address, for all tools): `lint` checks every program file (hex digits and whitespace only; every byte exactly two hex digits; size within its slot; BOOT exactly 512 bytes ending 55 AA) and reports each error as file:line:column in plain words; `ruler` prints each line's address and its offset from the slot start in decimal; `image` writes each module's bytes at (slot − 0x7C00) into an 18,432-byte image pre-filled with CC. Test images name their parts: `--use ID` (src/ID.hex in its slot), `--use ID=PATH` (another file in ID's slot), `--at 0xADDR=PATH` (a fixture or probe anywhere), `--fixture` (raw bytes at 0xA700) and `--descriptor` (raw bytes at 0xB000). Overlaps are refused, with one exception: `--patch 0xADDR=PATH` writes hand-typed bytes over bytes of a part already placed (MAIN's test uses it for PRESENT's WAIT_TICK stub). A patch must lie entirely inside one placed part (not in the CC filler, not across two parts), patches must not overlap each other, BOOT must stay 512 bytes ending 55 AA, and the image listing shows every patch.
- **Run** (`tools/run`): boots an image in v86 0.4.0 inside headless Chromium (the npm package in `vendor/v86@0.4.0`, fetched by `tools/fetch-v86` and SHA-256 checked before every run; image padded to 1,474,560 bytes; `globalThis.DEBUG = false`). A JSON plan says what to do: `syncs` (steps for each SYNC number: screenshot, keys, wait), `on_text` (steps when a text has arrived), `stop` (default: `HALT` and a newline) and `expect_crash`. It records serial output with timestamps; answers each TESTRUN `S n` line by doing the steps for n, then sending `G`; sends keys with `keyboard_send_scancodes` (exact make and break codes); records the speaker events (`pcspeaker-update`, `-enable`, `-disable`); and takes screenshots from the emulator's 320×200 canvas, at least 100 ms after the `S` line so the canvas has been redrawn, saved as PNG and as raw RGB. It reports a CRASH on an `X` line from BOOT's handler (anywhere in a line), or when the emulator stops with an error, and a HANG when the stop text does not arrive in time. Results go to a folder: `result.json`, `serial.bin` and the screenshots.
- **Screens**: a test that checks pixels draws into BACKBUF, runs IDPAL and BLIT, then SYNC with a screenshot, so it compares exact palette indices (section 9, TESTRUN). Only PALETTE's own test, and integration, compare real colours.
- **Model** (`tools/model`, Python): computes every expected value from this document: SIN, CAMX, SHADE, textures, palette (as RGB on the canvas: 8-bit = (v << 2) | (v & 1) × 3), background, rays and wall columns, camera, collision, minimap, text and HUD pixels (from the VGA BIOS font in the same npm package), sound events. It also writes the test descriptors and fixture data, and checks the level rules.
- **Module tests**: a test image = BOOT + TESTRUN + SYS + the module under test + the modules it calls + fixture data + a test descriptor. Modules a test depends on must have passed their own exhaustive tests (full tables compared exactly), so a failure points at the module under test. Before relying on a dependency's output, a test DUMPs it and compares it with the model ("preflight"); a mismatch is reported against the dependency, not the module under test, and deletes the dependency's pass record, so it must pass again. Failures are reported by name, e.g. `SIDE_Y expected 00018000 got 00000000; DELTA_X ok`, or as the screen region that differs, with expected and actual palette colours.
- **MAIN's test** (`tools/test M01`, `tools/model/tests/m01.py`, the model in `tools/model/game.py`): the whole game with no TESTRUN. Every module M03-M31 and D01 comes from `src/`, MAIN from `src/M01.hex`; M00, M02-M31 and D01 must have passed first. PRESENT's WAIT_TICK stub (8 bytes at 0x8310) is overwritten (`--patch`) by a jump to a hand-typed frame-sync fixture at 0xA700 (`tests/fixtures/frame_sync.hex`): at the end of every frame it compares FRAME with a limit dword at 0xA7F8 (written by the model) and halts through SYS.HALT at the limit; otherwise it sends `S `, FRAME in hex and a newline, waits for one COM1 byte (the runner's `G`) and returns. PACE_INIT and COPY stay real. The first line reads `BDFVPS 00000000` (no TESTRUN `T` line in between); the runner accepts `BDFVP` in front of an `S` line. The runner answers `S n` with the steps for n, then `G`; a frame without steps is answered at once. Timing (the same in the model and in the run): the S line of frame n comes after frame n's drawing and before its COPY, so a screenshot at sync n shows the picture of frame n-1 (blank at sync 0); keys sent at sync n are read by INPUT in frame n+1; speaker events of frame n come before the S line of frame n (the speaker-off at MAIN's start comes before the first one). The model follows the MAIN part of section 9 step by step with the module models, draws only the frames a screenshot shows (drawing changes nothing but BACKBUF), and takes the key script from a "pilot" that plays the game on the model (so a scripted run needs no feedback); the STATE changes are also planned by hand in the test and checked against the model. Images: `title` (the real level, the camera turns by 1 each frame), `cycle` (a 3-crystal test level in D01's slot: title, Enter, walk and turn with held keys, mine every crystal with its beeps, the gate opens, walk through, the escaped screen, Enter, a fresh title), `keys` (a one-room test level: KEYS_HIT cleared on STATE change, one block per frame, auto-repeat, the M toggle, Enter in the frame the gate is touched, Enter held across escaped -> title). Screenshots are compared in real colours (PALETTE's colours on the canvas) and speaker events frame by frame. MAIN's images do not use the 30 s default: timeout = 60 s to start + 300 ms per frame + 150 ms per screenshot (e.g. 66.6 s for `title`, 108 s for `cycle`) and 30 s without serial output (the idle clock starts at BOOT's last byte, so MAIN's whole set-up and first frame must reach the first S line within it). Without MAIN, `python3 tests/fixtures/host/validate.py frame` checks the mechanism (real BOOT and SYS, a stand-in MAIN and PRESENT, the patch and the fixture): S lines, `G` answers, keys, screenshots, HALT at the limit.
- **Bootstrap order**: BOOT is checked with a fixture in MAIN's slot (hand-typed hex, written in the workshop, with its own serial output code) that sends `M`, then FONT_PTR, BOOT_DRIVE and ESP in hex, then the 4 bytes at each of three markers the test places at the end of the first disk read (0x9FFC) and at both ends of the second (0xA000, 0xC3FC); fills the screen with colour 4; sends `S 00000001` and waits for `G` (the runner takes a screenshot); then runs a `CC` byte. The test expects `BDFVPM`, the font address 000C8280, drive 00, ESP 0009F000, the markers, the filled screen, a well-formed `X` line with the address just after the `CC`, and a reboot (`B` again). SYS is checked with a fixture in MAIN's slot that calls each SYS function with known values in all registers and checks that they survive. TESTRUN is checked with two descriptors that together use every op (one ends with END, one with an unknown op), with small fixture routines in the fixture area: one records the registers it was called with, one breaks the ESP, direction-flag and x87 rules so that the `C!` line and the recovery are checked. After that, every module is tested through TESTRUN.
- **Required test cases** (besides each module's full formula coverage): TEX_X across a flat wall, for all four faces, compared exactly with the model (which shows it rising); CAMERA with ANGLE = −8, 1024 and 1031 gives the DIR of 1016, 0 and 7; axis-parallel rays (angles 0, 256, 512, 768 at COL 160), and rays at COL 0 and 319, with POS fractions 0x0000 and 0xFFFF (the 0x7FFFFFFF sentinel and the unsigned compares); INPUT with make, make, break of one key sets KEYS_HIT only after the first make, and the E0 prefix is ignored; a sealed-gate wall at distance is still visible in a screenshot. (The mouse-byte case cannot be produced by the runner with the mouse disabled; it stays untested in v1.)
- **Limits**: a test image's run stops as a HANG after 30 s plus the sum of its SYNC pauses (and 150 ms per screenshot), or after 5 s without serial output (that clock stops while the runner does a SYNC's steps). WAIT_TICK's timing is measured from the serial timestamps of SYNC lines without steps around 60 calls (expected 1,000 ms ± 50 ms).
- **Reference card**: the instruction forms we use, with exact bytes, each verified by running a snippet and checking its result over COM1:
  - an allowed list of forms: absolute-address loads and stores (`A1`/`A3` for EAX; `8B`/`89` with ModR/M 05 + 8×reg for the others), register-to-register forms (one direction convention: the reg field is the destination) with a full table of ModR/M bytes for mod = 11, `[reg + disp32]` and `[reg]`, the SIB forms for table lookups (`[index×4 + table]`), immediates, the ALU forms (`add`, `sub`, `cmp`, `and`, `or`, `xor`, `adc`, `sbb`, `test`), `inc`/`dec`, `lea`, shifts, `imul`/`mul`/`div`/`idiv`/`neg`/`not`, `shrd`/`shld`, `cdq`, `movzx`/`movsx`, `push`/`pop`/`pushad`/`popad`/`pushfd`/`popfd`, `lodsb`/`stosb`/`stosd`/`movsb`/`movsd` and their `rep` forms, `loop`, `in`/`out`, the x87 forms MATH and TESTRUN need (including `fninit` and `fnstenv`), and the 16-bit forms BOOT needs. Each entry has a stable id, so the snippet checks (`tools/refcheck`) can report coverage by id
  - the call, long-jump and stub patterns (section 6), and every module entry and global address as ready-made little-endian bytes
  - the short-jump table (rel8 for distances −128…+127) and the conditional jumps with their signed or unsigned meaning (72 JB, 73 JAE, 74 JE, 75 JNE, 76 JBE, 77 JA, 7C JL, 7D JGE, 7E JLE, 7F JG, 78 JS, 79 JNS)
  - a warning that prefix 66 in 32-bit code means a 16-bit operand, and an ASCII table
  - the probe protocol for finding a bug without shifting bytes: overwrite an instruction with `C3` (return early) or `EB FE` (stop here) plus `90` fill, rerun, compare the globals.

## 11. How the agents work

- Each module gets one agent, Haiku first, with: this document, its module card, the reference card, the working guide (`cards/HOW-TO-WORK.md`) and the test command. Module cards use instruction names in words; program files stay hex only. Each agent keeps a coding sheet (`sheets/<ID>.md`: every hex line with its instruction in words and the card id); no program reads it.
- **Module card template** (`cards/<ID>-<NAME>.md`): slot, size limit, entries (and for multi-entry modules the exact stub bytes and body addresses); inputs and outputs by name, with their addresses as ready-made bytes; which values are signed and which unsigned, and so which jump conditions apply to each compare; the calls it makes, as ready-made byte sequences; the exact behaviour, as numbered steps in words with the expected globals after each step; a suggested register and memory plan (its scratch block, what lives in which register, which loop idioms to use: a counted loop with `dec` and `jnz`, skip-if, a switch on a global); the test, case by case, and how failures are reported; known pitfalls. The card never gives the module's own bytes.
- A round = write or change the module, then run its test (several runs are fine if each tests a new idea). Before the first test the agent desk-checks: it re-reads its hex line by line, names each instruction from the card, and checks every jump against the ruler.
- After a failed round the agent stops and reports to the orchestrator: what it observed (serial lines, crash report, globals that differ, screen differences), its hypothesis and a question. It waits for instructions.
- After 3 failed rounds on one module, a Sonnet agent takes it over, starting from the current hex and the full history of reports (still bytes only).
- Tests, fixtures, the model and the cards are written before the agents start; agents cannot change them.
- Wave 0 is the pilot. Its round counts decide whether the hardest later modules (RAY_SETUP, RAY_DDA, COLUMN_DRAW, MOVE, TEXT, MAIN) start with Haiku or go straight to Sonnet.

## 12. Phases

1. **Workshop**: repository; `tools/build` with lint and ruler; `tools/run`; `tools/model`; `tools/test`; the reference card and its checks; the 34 module cards (including the maze); bootstrap fixtures; test descriptors and fixture data.
2. **Wave 0 (pilot)**: BOOT → SYS → TESTRUN, in order.
3. **Wave A** (18 modules): PRESENT, INPUT, PALETTE, MATH, SHADE, GLYPH, RECT, the seven textures, BACKGROUND, SOUND, LEVEL, LEVEL_INIT.
4. **Wave B** (7): TEXT, CAMERA, RAY_SETUP, RAY_DDA, COLUMN_DRAW, MINE, MINIMAP.
5. **Wave C** (5): RENDER_FRAME, MOVE, HUD_PLAY, HUD_TITLE, HUD_ESCAPED.
6. **Wave D**: MAIN.
7. **Integration**: the full game image; a scripted play-through (start, mine all crystals, escape) with screenshots; frame-time measurement in headless Chromium; tuning.
8. **Publish**: the web page (section 4).

## 13. Known risks

- Haiku writing raw x86 without notes or a disassembler: expect many failed rounds. Mitigations: small modules with exact formulas, no relative calls (absolute call sequences), the ruler, memory-based interfaces, the reference card, the crash report with the faulting address, precise tests reported by name, escalation to Sonnet, and a pilot before committing.
- The page loads the emulator from jsDelivr at run time: if it is blocked or down, the game cannot start; the page says so. (The test runner cannot reach jsDelivr from this workshop and uses the identical npm package files instead.)
- v86 0.4.0 is a 2023 repackage with quirks: the `DEBUG` global, serial output dropping 0xFF, no reboot on a triple fault, no retrace bit in graphics modes, PIT reload 0 = 65,535. All were found by probes and are designed around.
- Speed on slow devices: frame time is measured in integration; elapsed-time pacing degrades smoothly (for example 50 fps instead of 30). The free-running PIT counter wraps every 54.9 ms, so a frame longer than that is measured modulo 54.9 ms and can be padded by up to one extra 1/60 s (a 60 ms frame becomes 71.6 ms); below about 18 fps pacing is no longer smooth. (Mode 2 with reload 0xFFFF counts 65,535 ticks per wrap, not 65,536: one tick of error per wrap, harmless.)
- Inside the claude.ai frame, keyboard focus and audio still need a check in the real page.
- The sealed gate is dark at full fog: on one face, every column with (u & 7) ≥ 3 is black, and 57–70% of a distant gate wall's pixels are black (the rest dark purple). RENDER_FRAME's test checks that a distant gate wall as a whole stays visible against the background; the minimap always shows the gate. Accepted for v1.
- WAIT_TICK is tested with pauses of up to 30 ms between ticks; pauses of 55 ms or more fall under the PIT wrap above.
- The maze (`tests/level/game.txt`) is an 11 × 11 lattice on odd cells, so row 22 and column 22 are solid; the gate can be reached without mining (it stays sealed); the minimap shows every crystal from the start. Good enough for v1; a better maze is a later idea.

## 14. Change log

### v1.0 (from the integration)

- The whole game passes `tests/integration/playthrough.py`: 4,502 frames on the real maze from the title through all seven crystals, the gate and the escaped screen back to the title, compared with the model line by line, speaker event by speaker event, and in 13 screenshots pixel by pixel. `planner.py` plans the route; the key script is plain data.
- `tools/fps` measures the unpatched game by matching title screenshots to the model's camera angle: 59.4 to 60.0 frames per second in v86. One frame's work is about 5 ms (median).
- `tools/model/compare.py`: speaker events stamped at the same time as BOOT's last breadcrumb belong to the program (the runner's clock has 0.1 ms steps). This fixed MAIN's test; MAIN's bytes did not change.
- The web page as built (section 4): one file from `tools/web`, the program embedded and assembled in the page, v86 from jsDelivr, the bytes of every part on show, a stopped-PC message.
- All 34 module tests pass with the final code, in one run of every test (2026-12-16).

### v0.4 (from the workshop: the reference card's checks, the model, the tests and their review)

- MAIN's test (section 10): `tools/build image --patch`, the frame-sync fixture over PRESENT's WAIT_TICK stub, the MAIN model `tools/model/game.py`, images `title`, `cycle` and `keys`, own time limits; the runner accepts `BDFVP` in front of an `S` line. Validated without MAIN by `tests/fixtures/host/validate.py frame`.

- Platform facts from the card checker: int 13h refuses reads that cross 64 KB (BOOT's reads do not); 24-bit `lgdt` base in 16-bit code; port 0x61 does not read back bits 0 and 1; a pending IRQ is delivered as soon as IF = 1, so interrupts stay off; the PIC master mask after boot is 0xB8.
- ESP and EBP (section 6): only BOOT sets ESP; any module reads it with `8B F4`; TESTRUN alone restores it (`8B 25 <addr32>`) and calls through an address stored in memory (`8B 2D <addr32> FF D5`). Both forms are on the reference card and checked.
- Unspecified results, which tests do not compare: TXT_PTR after TEXT; DRAW_X, DRAW_Y, DRAW_COLOR, DRAW_SCALE and TXT_PTR after the HUD modules; COL after RENDER_FRAME; DRAW_X, DRAW_Y, DRAW_COLOR, RECT_W and RECT_H after MINIMAP; PACE_LAST; the dword at 0x9F000 after BOOT.
- Clarified: TESTRUN may recover (ESP, `cld`, `fninit`) before it sends the `C!` line, from values captured after the call; MAIN runs exactly one state block per frame, chosen by the STATE the frame started with; every byte INPUT reads uses one of its 64 turns, 0xE0 included; SOUND_LEFT is a dword count from 0 to 0x7FFFFFFF; TESTRUN's stack depth is the same at every CALL; COPY and FILL are used only with a count of 1 or more; the maze lives in `tests/level/game.txt`.
- Testing: the run limit is 30 s plus the SYNC pauses, and 5 s without output (paused during a SYNC's steps); a preflight failure deletes the dependency's pass record. TESTRUN's test calls four routines that each break exactly one rule, then one that breaks all three, twice.
- The working guide `cards/HOW-TO-WORK.md` and the coding sheets (`sheets/<ID>.md`) are added to section 11.
- Known risks: the sealed gate's darkness at full fog; the maze's limits.

### v0.3 (from a consistency check, a numeric model of every formula, and the first workshop tools)

- Values that must survive a call: each module has a 64-byte scratch block at 0x5000 + 0x40 × nn, or uses the stack (balanced before `ret`); TESTRUN's state lives at 0x5800. The reference card's allowed forms now include push/pop, pushad/popad, pushfd/popfd, the ALU forms, lea, loop, the byte string ops and fnstenv.
- Section 9 gains the stub tables (body addresses and bytes left for code) and a table of calls and test-time needs. RAY_DDA's test sets all its inputs itself, and LEVEL_INIT's test uses a level made by the model, so neither waits for a module of its own wave. D01 passes by the model's level check plus a DUMP.
- TESTRUN gains op 9 IDPAL: a palette in which every index has its own colour, so screenshots give exact palette indices without reading video memory. SYS.DUMP with ECX = 0 sends nothing.
- MOVE: two keys for the same action count once. MAIN zeroes the globals (except FONT_PTR and BOOT_DRIVE) and switches the speaker off before anything else.
- Program files: every byte is exactly two hex digits. The ruler also prints the offset from the slot start in decimal; the test tool names the module and line of a crash address.
- Testing: the build tool's image options, the runner's plan, the BOOT fixture (drive, ESP, disk-read markers, a SYNC before the `CC` so the screen can be checked), two TESTRUN descriptors, a list of required test cases from the reviews, and time limits. Section 11 gains a module card template.
- From the numeric model (7.16 million rays, 600,000 MOVE frames, every formula; no arithmetic failure): MOVE's `blocked` is set by either test and never cleared within a step, and one frame may touch a cell twice or mine two crystals; an axis-parallel ray clamps SIDE as well as DELTA to 0x7FFFFFFF (otherwise it could step into the wrong row next to a grid line); TEX_X may wrap by one column at a face corner, so tests never assert that it rises; every map byte must be 0–6; FILL_RECT leaves its globals unchanged; leaving the escape screen runs LEVEL_INIT; the pacing limit for frames longer than 54.9 ms is stated in section 13.
- Not adopted: a runner-injected mouse byte for INPUT's bit-5 check (the mouse stays disabled; the case is untested in v1); clamping W to its cell to remove the corner wrap (a one-column artefact, not worth the extra code); de-duplicating TOUCH calls within a frame (the double calls are harmless and simpler to specify).

### v0.2 (from three independent reviews and seven probes)

- Crashes: BOOT installs an IDT whose handler prints `X` and the faulting address, then reboots (v0.1 had no IDT; a crash froze the emulator with no location).
- Calls and stubs use absolute addresses through EBP; every entry of a multi-entry module is a stub (v0.1's entry rule contradicted itself, and relative calls were the biggest error risk). The build tool gains a ruler.
- Pacing: free-running PIT and elapsed time instead of waiting for the next wrap (50 fps instead of 30 on slow frames); PRESENT is split into COPY, PACE_INIT and WAIT_TICK.
- Maths: texture columns were mirrored on every face (y-down world); 64-bit products are named everywhere; PLANE uses ×21627 >> 15 (fits 32 bits, same result); ANGLE wraps in CAMERA; rays that leave the map count as hitting stone, and the outer ring may hold only walls or the gate; LINE_H ≥ 1; the wall slice covers exactly LINE_H rows; collision tests the two corners of the leading edge and calls TOUCH; minimap rounding is exact; gentler fog with texel shade ranges.
- Modules split into smaller ones: TEXT → GLYPH, TEXT, RECT; PLAYER → MOVE, MINE, CAMERA, LEVEL_INIT; HUD → three screens; one texture per module; LEVEL_INIT and CAMERA are separate so their waves are earlier. 34 modules instead of 22.
- Exact expected values: closed-form textures (no random generator), exact HUD positions and strings, exact background shades, exact DUMP format; the maze is given in the LEVEL card.
- Testing: TESTRUN's CALL passes registers and checks ESP, the direction flag and the x87 stack; screenshots and key actions synchronise over the serial port (SYNC, answered with `G`); a BLIT op replaces SHOT's dependence on PRESENT; the descriptor grows to 320 commands; fixtures, preflight checks, failures reported by name.
- Boot: no `sti` (not needed), a second `cli` and `cld` before the PE switch, breadcrumbs `B D F V P`, the font pointer stored as two words and combined in 32-bit code.
- INPUT ignores mouse bytes and auto-repeat; MAIN clears KEYS_HIT on every state change.
- Web page: emulator constructed inside the Power click (sound), mouse off, 4:3 screen, crash and offline messages.
- Not adopted: runner post-mortem of registers and reading VGA memory for exact palette indices (both would read emulator internals, which the rules exclude; the in-program crash report and canvas screenshots cover the need); vendoring the 2.6 MB emulator file into the page (it cannot be published as our own file; the CDN stays, pinned to 0.4.0); routing the hard modules straight to Sonnet (the user chose Haiku first; the pilot decides).
