# Crystal Deep

A first-person 3D maze game written entirely as x86 machine-code bytes, typed as hexadecimal digits. No assembler, compiler, linker, disassembler or debugger ever touched the game. It boots from its own boot loader with no operating system, draws a textured maze in 320 × 200 VGA graphics at 60 frames per second, and runs in a web page inside v86, an open-source PC emulator.

AI module agents (Haiku, coordinated by an orchestrator) typed the game one part at a time from module cards. Every part was tested in the emulator against a Python model of the design before it was accepted.

## Status: finished (version 1)

| | |
|---|---|
| The game | 33 parts, **5,514 bytes**, 1,330 typed lines (plus T01, an 819-byte test runner used only by the tests) |
| Module tests | all 34 pass in the emulator (`tools/test <ID>`); `tools/test --selftest` proves every test against the model: a perfect run passes and damaged runs fail |
| Whole game | a play-through of the real image passes: 4,502 frames from the title through all seven crystals, the gate and the escaped screen, back to the title. It is compared with the model line by line, speaker event by speaker event, and in 13 screenshots pixel by pixel |
| Speed | holds 60 frames per second in v86 (`tools/fps` measured 59.4 to 60.0); one frame of work takes about 5 ms (median, in v86) of the 16.7 ms budget |
| Tools | 200 unit tests pass |

## Play

`python3 tools/web` builds the page into one file, `build/web/index.html`, with the program's hex embedded in it. Serve it and open it in a browser:

```bash
python3 tools/web
```

```bash
python3 -m http.server -d build/web 8000
```

Then open http://localhost:8000 and press **Power on**. The page loads v86 0.4.0 from cdn.jsdelivr.net (about 2.9 MB) and boots the program.

- **Enter** on the title screen starts the game.
- **Arrow keys** or **W A S D** move and turn. **M** shows or hides the minimap.
- Walk into the cyan crystal walls to mine them. When all seven are mined the gate opens: walk through it.
- On a phone, use the on-screen pad under the screen.

The page also shows every part's bytes exactly as they were typed.

## How it was made

1. **Design** (`DESIGN.md`): the game, the boot sequence, the memory map, the calling convention, 34 modules with exact formulas, and platform facts proven by small probe programs (`probes/`).
2. **Workshop**: a build tool that places each part at its address and counts bytes but never decodes them (`tools/build`); a test runner that boots an image in v86 in headless Chromium and records only what the program shows: serial output, screenshots and PC-speaker events, never memory (`tools/run`); an instruction reference card whose byte sequences were checked on the emulated CPU by 1,311 hand-typed snippets (`cards/REFERENCE.md`, `tools/refcheck`); a module card per part (`cards/`); and a Python model that computes the expected output of every test (`tools/model/`).
3. **Module agents**: each agent got one card, wrote `src/<ID>.hex` and a coding sheet (`sheets/<ID>.md`), and ran only its test until it passed. Two parts needed more than one try: RAY_DDA passed in its second round (a missing `mov eax, ecx`), and MAIN passed with its first bytes after a fix to the test's comparison of speaker-event times.
4. **Integration**: the whole-game play-through, the frame-rate check and the web page.

## The parts

| ID | Name | Address | Bytes | Lines |
|---|---|---|---|---|
| M00 | BOOT | 0x7C00 | 512 | 151 |
| M01 | MAIN | 0x7E00 | 362 | 65 |
| M02 | SYS | 0x8200 | 222 | 71 |
| M03 | PRESENT | 0x8300 | 134 | 42 |
| M04 | INPUT | 0x8400 | 69 | 22 |
| M05 | PALETTE | 0x8500 | 95 | 32 |
| M06 | MATH | 0x8600 | 110 | 28 |
| M07 | SHADE | 0x8700 | 47 | 19 |
| M08 | GLYPH | 0x8800 | 178 | 41 |
| M09 | RECT | 0x8900 | 111 | 36 |
| M10 | TEXT | 0x8A00 | 96 | 27 |
| M11 | TEX_STONE | 0x8B00 | 75 | 33 |
| M12 | TEX_BRICK | 0x8C00 | 75 | 33 |
| M13 | TEX_WOOD | 0x8D00 | 61 | 27 |
| M14 | TEX_MOSS | 0x8E00 | 112 | 49 |
| M15 | TEX_CRYSTAL | 0x8F00 | 87 | 36 |
| M16 | TEX_GATE | 0x9000 | 90 | 40 |
| M17 | TEX_GATE_OPEN | 0x9100 | 55 | 26 |
| M18 | BACKGROUND | 0x9200 | 69 | 24 |
| M19 | RAY_SETUP | 0x9300 | 177 | 44 |
| M20 | RAY_DDA | 0x9400 | 318 | 75 |
| M21 | COLUMN_DRAW | 0x9600 | 244 | 67 |
| M22 | RENDER_FRAME | 0x9800 | 57 | 9 |
| M23 | CAMERA | 0x9900 | 84 | 18 |
| M24 | MOVE | 0x9A00 | 431 | 98 |
| M25 | MINE | 0x9C00 | 126 | 24 |
| M26 | LEVEL_INIT | 0x9D00 | 89 | 17 |
| M27 | MINIMAP | 0x9E00 | 211 | 64 |
| M28 | HUD_PLAY | 0x9F00 | 194 | 24 |
| M29 | HUD_TITLE | 0xA000 | 221 | 22 |
| M30 | HUD_ESCAPED | 0xA100 | 140 | 15 |
| M31 | SOUND | 0xA200 | 70 | 23 |
| D01 | LEVEL (the maze) | 0xA300 | 592 | 28 |
| | **The game** | | **5,514** | **1,330** |
| T01 | TESTRUN (tests only) | 0x7E00 | 819 | 187 |

## Commands

Python 3 runs the tools; `tools/run` also needs Node.js with Playwright's Chromium. First put the v86 npm package in `vendor/` (it checks the files' SHA-256):

```bash
tools/fetch-v86
```

Build the game image (18,432 bytes; gaps are filled with `CC`):

```bash
python3 tools/build image -o build/game.img --game
```

Run one module's test, or prove all the tests against the model:

```bash
tools/test M24
```

```bash
tools/test --selftest
```

Play the whole game against the model, measure the frame rate, run the unit tests:

```bash
python3 tests/integration/playthrough.py
```

```bash
tools/fps
```

```bash
python3 -m unittest discover -s tools/tests
```

## What is here

| Path | What it is |
|---|---|
| `src/` | the program: one `.hex` file per part, hex digits and spaces only, one instruction per line |
| `DESIGN.md` | the full plan and the proven platform facts |
| `cards/` | a module card per part, the instruction reference card, and how the agents work |
| `sheets/` | the agents' coding sheets: each line's address, instruction, card entry and bytes |
| `tools/` | build, run, test, refcheck, fps, web, the model and the test runner's page |
| `tests/` | fixtures, the maze and reference-card checks, and the integration play-through |
| `web/index.html` | the page template that `tools/web` fills with the program |
| `probes/` | the small programs that proved the platform facts |
| `web-test/` | the first web page test: a 79-byte boot sector run by v86 |
| `00-demo/` | an annotated introduction made before the hardcore rules (a 173-byte Linux program and the first boot sector) |

## The rules (hardcore mode)

1. Program files hold hex digits and whitespace only: no notes, labels or listings.
2. No assembler, compiler, linker, disassembler or debugger. No tool translates or decodes program bytes. The build tool may count them: it reports the address where each line starts.
3. The workshop around the program is allowed: the design, module cards, an instruction reference card, the build tool, the test runner, and expected results computed from the design.
4. The program reports through its serial port, including its own crash report.
5. Agents run only the test command.

## Credits

The page runs the game in the [v86](https://github.com/copy/v86) PC emulator (BSD-2-Clause), from its npm package v86 0.4.0 ([v86-module](https://github.com/giulioz/v86-module)), with SeaBIOS and the VGA BIOS (LGPL-3.0). They are loaded at run time and are not part of this repository.
