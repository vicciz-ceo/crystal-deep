# How a module agent works

You write one module of Crystal Deep as raw x86 machine code: a file of hex bytes that you type yourself.
No assembler, compiler, disassembler or debugger exists in this project, and none may be used. The test tool
tells you whether your bytes do what the design says.

## Your files

| File | What it is |
|---|---|
| `src/<ID>.hex` | The module: the bytes, as hex text. Yours to write. |
| `sheets/<ID>.md` | Your coding sheet: one row per line of the hex file, with the instruction in words and the card id you took it from. Yours to write; it is a note for you and for the reviewer, and no program reads it. |

`<ID>` is your module's id, for example `M02`. Your module card names it.

## What to read

- Your module card, `cards/<ID>-<NAME>.md`: the slot, the entries, the inputs and outputs with their address bytes, the steps, a suggested register plan, the test and the pitfalls.
- The instruction reference card, `cards/REFERENCE.md`: every byte sequence you may use, each with an id. Every form on it has been run on the emulated CPU. If a form is not on the card, do not use it: ask.
- `DESIGN.md`: the specification. Sections 3, 6, 7 and 8, and your module's part of section 9, at least.
- Your test's definition, `tools/model/tests/<id>.py` (lower-case id), and your test runs' reports in `build/test/<ID>/`, when you need to see exactly what a failing case sets up.

Do not read other modules' files (`src/`, `sheets/`), `00-demo/`, `probes/`, `web-test/`, `tests/`, `vendor/`, other files under `tools/`, or `build/` (except your own reports in `build/test/<ID>/`). Write your module from the cards. (One exception: card D01 tells you to read `tests/level/game.txt` and `tests/level/README.md`, and nothing else under `tests/`.)

## The rules

1. The hex file holds hex digits and whitespace only: no comments, no labels. Every byte is exactly two hex digits. One instruction per line; a stub (R-CONV-STUB) is typed as one line of 8 bytes, and a row of data (a table row, a string) as one line.
2. Type every byte yourself, from the reference card. Never write or run a program that turns instruction names into bytes, or bytes into instruction names (that would be an assembler or a disassembler), in any language. You may use the shell or Python for plain arithmetic: a number's little-endian bytes, a jump distance, a sum. Counting tools (`wc`, `grep -c`) are fine too. Data you must transcribe (the maze of D01, strings) is typed by you as well: never generate its hex rows with a script.
3. Never change the tests, the model, the cards, the fixtures or the tools. If one of them looks wrong, say so in your report.
4. Unused bytes at the end of the slot are filled with `CC` by the build tool. Do not type them. (BOOT is the one exception: it types its own `00` fill and `55 AA`, as its card says.)
5. Do not run `git commit` or `git push`, and do not create or change any file other than `src/<ID>.hex` and `sheets/<ID>.md` (temporary files only in a scratch folder, deleted afterwards).

## The tools

```bash
tools/build lint src/M02.hex
```
Checks the file's format and its size against the slot. Fix every error it reports.

```bash
tools/build ruler src/M02.hex
```
Prints every line with its address and its offset in the slot, for example `   3  0x8208     +8  B8 01 00 00 00`. Use it for every jump distance and every body address.

```bash
tools/test M02
```
Builds every test image of your module, boots each one in the emulator, compares what happened with the model and prints a report in words. It ends with `M02 PASSED: ...` or `M02 FAILED: ...`, after the differences. Exit status 0 means every image passed; 1 means a test failed; 2 means the module was not tested (a missing file, or a module it needs has not passed yet). The full report of each image is also in `build/test/<ID>/<image>/report.txt`.

```bash
tools/test M02 --describe
```
Prints the test plan: what each image does and what it compares. Your module card includes it.

```bash
tools/test M02 --image NAME
```
Runs one test image only.

## A round

A round is: write the module (or change it), desk-check it, then run its test.

1. **Write.** Follow your card's steps. Write the coding sheet as you go: one row per hex line, with the instruction in words and its card id (for example `mov eax, [FRAME]  R-ABS-LOAD-EAX  A1 04 10 00 00`).
2. **Lint.** `tools/build lint src/<ID>.hex` until it is clean.
3. **Desk-check.** Run the ruler. Then read your hex line by line against the coding sheet:
   - the bytes on each line are the bytes of the card id named on the sheet, with the right register numbers and ModR/M byte;
   - every address and immediate is 4 bytes, little-endian (2 bytes in BOOT's 16-bit part, where the card says so);
   - every short jump's distance is the target's address minus the address of the line after the jump, as one byte (backward: 256 minus the distance), checked against the ruler's addresses;
   - every stub's body address matches the ruler's address of that body;
   - every call uses the card's ready-made bytes;
   - the registers your card says to keep are kept, every push has its pop, and the direction flag is clear at the end.
4. **Test.** `tools/test <ID>`.

If the test passes, report that it passed (below) and stop.

If the test fails, **stop and report**. Do not start guessing. A failing test is a setback: the orchestrator reads your report and tells you what to do next. Lint errors and mistakes you find in your own desk-check are not setbacks: fix them yourself.

## Your report

End your turn with a report in this form:

```
MODULE <ID> <NAME>, round <n>
RESULT: passed | failed | stuck
TEST: <the summary lines of tools/test, copied>
WHAT I SAW: <for a failure: the first differences, copied from the report: lines, globals, pixels, crash address and line, hang>
HYPOTHESIS: <what you think is wrong, pointing at lines of src/<ID>.hex>
PROPOSED CHANGE: <what you would change, in words>
QUESTION: <what you need from the orchestrator, if anything>
FILES: src/<ID>.hex (<size> bytes), sheets/<ID>.md
```

A failure report is useful when it copies the report's own words and names the lines of your file it suspects. If the card seems wrong or unclear, say exactly where. After the report, list briefly any place where your card or the reference card was unclear or seemed wrong (or say there was none).

## Finding a bug without moving bytes

When you do not know where a bug is, use the card's probe protocol (section 6 of `cards/REFERENCE.md`): a probe replaces bytes in place, so no address or jump distance changes. Ask the orchestrator before a round of probes, and take every probe out again before the final test.

## After three failed rounds

The orchestrator may give the module to another agent, which starts from your current hex file, your coding sheet and all your reports. Keep them accurate.
