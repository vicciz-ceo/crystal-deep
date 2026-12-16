# Zero-code: Crystal Deep

A first-person 3D maze game written entirely as bare x86 machine-code bytes. Nobody uses a compiler, assembler, linker, disassembler or debugger. It boots with no operating system from its own boot loader, and runs in a web page inside v86, an open-source PC emulator. Small AI agents (Haiku first, Sonnet if they get stuck) write the modules byte by byte, coordinated by an orchestrator.

Status: planning. The design is at draft v0.2, after three independent reviews. Probes have proven the platform facts it relies on.

## What is here

| Path | What it is |
|---|---|
| `DESIGN.md` | the full plan: the game, the rules, the boot sequence, memory map, the 34 modules with exact formulas, testing, how the agents work, phases |
| `probes/` | seven tiny programs, typed as hex by hand, that proved the platform facts in DESIGN.md section 4; `build.sh` builds them and `harness/run.js` runs one in the emulator |
| `web-test/index.html` | the first web page test: a 79-byte boot-sector program that draws a pattern and text, run by v86 in the page |
| `00-demo/` | an annotated introduction made before the hardcore rules: a 173-byte Linux program written byte by byte (`hello.hex`, with notes) and the first boot sector (`bootprobe.img`, with its screenshot). The game's own program files never carry notes. |

## The rules (hardcore mode)

1. Program files hold hex digits and whitespace only: no notes, labels or listings.
2. No assembler, compiler, linker, disassembler or debugger. No tool translates or decodes program bytes. The build tool may count them: it reports the address where each line starts.
3. The workshop around the program is allowed: the design, module cards, an instruction reference card, the build tool, the test runner, and expected results computed from the design.
4. The program reports through its serial port, including its own crash report.
5. Agents run only the test command.
