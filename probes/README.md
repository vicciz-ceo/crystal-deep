# Platform probes

Small programs, typed as hex by hand, that proved the platform facts the design relies on
(DESIGN.md section 4, "Platform facts"). They are experiments, not part of the game.

| Probe | What it does | Expected result |
|---|---|---|
| `pm` | int 13h reads 17 + 18 sectors, sends the first and last loaded byte, loads the GDT, enters 32-bit mode, sends `P`, then runs `ud2` | serial `42 58 59 50` (`BXYP`), then CRASH `unreachable` (v86 0.4.0 stops on a triple fault) |
| `kb` | same start, then polls port 0x64 bit 0 and echoes port 0x60 to COM1, interrupts off | with keys `1E 9E E0 48 E0 C8 1C 9C` sent: the same bytes after `BXYP` |
| `pit` | 32-bit mode; x87 `sin(π/6) × 65536` sent as 4 bytes; PIT channel 0 at 60 Hz, `T` after every 60 wraps | serial `42 50 00 80 00 00 54 54 …`, 1000 ms between `T`s |
| `idt` | 32-bit mode; 32 interrupt gates at 0x600 point to a handler that sends `X` and the 4 dwords at ESP in hex, then reboots through port 0x64; the program sends `P`, then runs `ud2` | `BPX 00007C5A 00000008 00000006 00000000`, once per reboot |
| `idt3` | the same, but the fault is `int3` (`CC`), as for a stray jump into slot padding | `BPX 00007C5B …` (the address just after the `CC`) |
| `pace` | free-running PIT (reload `FF FF`); each frame waits until 19,886 ticks (1/60 s) have passed since the last; 60 frames with no work, then `F`; 60 frames with 20 ms of work, then `G`; repeat | about 1,000 ms before each `F`, about 1,218 ms before each `G` |
| `sin` | the MATH recipe for all 1,024 SIN entries, sent raw over COM1, then `E` | `check_sin.py` reports an exact match (v86 0.4.0 drops byte 0xFF on serial output; the check allows for that) |

## Run

Fetch the emulator once (the npm package `v86` 0.4.0, the same files the web page loads):

```bash
cd probes/harness && mkdir -p npm && npm pack v86@0.4.0 && tar xzf v86-0.4.0.tgz && mv package npm/v86@0.4.0 && rm v86-0.4.0.tgz
```

Then, from `probes/`:

```bash
./build.sh
```

```bash
node harness/run.js out/pm.img 3000
```

```bash
node harness/run.js out/kb.img 1500 1E 9E E0 48 E0 C8 1C 9C
```

```bash
node harness/run.js out/pit.img 5000
```

```bash
node harness/run.js out/idt.img 1000
```

```bash
GAPS=FG node harness/run.js out/pace.img 7000
```

```bash
DUMP=out/sin.bin node harness/run.js out/sin.img 4000 && python3 check_sin.py out/sin.bin
```

`build.sh` only turns hex text into bytes, pads with zeros and adds the `55 AA` boot signature.
`harness/run.js` boots an image in headless Chromium (Playwright), sends scancodes after the program
has sent `P`, and prints what the program sent to COM1 (first 300 bytes; `GAPS=xy` also prints the
milliseconds between those characters, `DUMP=file` saves everything) plus whether the emulator crashed.
