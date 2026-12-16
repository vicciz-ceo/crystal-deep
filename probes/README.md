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
| `sync` | 16-bit real mode: mode 13h; DAC entry 1 = (10, 20, 30), entry 2 = (63, 1, 33); fills A000:0000 with colour 1; sends `S 00000001` and a newline; waits for a COM1 byte and echoes it and a newline; fills with colour 2; `S 00000002`; waits and echoes; sends `HALT`; `cli`, `hlt`, jump back | serial `S 00000001`, `G`, `S 00000002`, `G`, `HALT` (each on its own line) when the runner answers each S line with `G`; screenshot after sync 1 is uniformly (40, 80, 120), after sync 2 uniformly (255, 7, 135); status ok |
| `spk` | 16-bit real mode: PIT channel 2 = mode 3 (port 0x43 = 0xB6), divisor 1356 (`4C 05` to port 0x42); port 0x61 bits 0 and 1 set; sends `S 00000001`; waits for a byte; clears port 0x61 bits 0 and 1; sends `HALT`; halts | speaker events after the BIOS's own beep (`enable`, `update [0,0]` twice, `update [0,2048]`, `disable` within the first ~250 ms): `update [3,2048]`, `update [3,2124]`, `update [3,1356]`, `enable` together when the program starts the tone, then `disable` after the `G`; status ok |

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

## Run with the test runner

`tools/run` (Node, headless Chromium; see `tools/run --help` for the plan format and the output) is the
workshop's test runner. First `tools/fetch-v86` once (puts the emulator in `vendor/`, checks its SHA-256). From the
repository root, after `probes/build.sh`:

```bash
tools/run probes/out/sync.img --plan <(echo '{"syncs":{"1":[{"screenshot":"one"}],"2":[{"screenshot":"two"}]}}') --out /tmp/sync
```

The two screenshots are `/tmp/sync/one.rgb` and `/tmp/sync/two.rgb` (raw R, G, B per pixel, 192,000 bytes each):
uniform (40, 80, 120) and (255, 7, 135).

```bash
tools/run probes/out/spk.img --out /tmp/spk
```

`/tmp/spk/result.json` lists the speaker events with their times (`speaker`). The other probes:

```bash
tools/run probes/out/pm.img                         # crash: serial BXYP, then a page error
tools/run probes/out/kb.img --timeout 1500 --plan <(echo '{"on_text":[{"text":"P","do":[{"keys":["1E","9E","E0","48","E0","C8","1C","9C"]}]}]}')   # hang (never sends HALT); serial BXYP + the same 8 bytes
tools/run probes/out/idt.img                        # crash: dwords 00007C5A 00000008 00000006 00000000
tools/run probes/out/idt.img --plan <(echo '{"expect_crash":true,"stop":{"text":"B","occurrence":2}}')   # ok: the reboot is seen
tools/run probes/out/sin.img --out /tmp/sin --plan <(echo '{"stop":{"text":"E","extra_ms":50}}'); python3 probes/check_sin.py /tmp/sin/serial.bin
```

`pit` and `pace` never send `HALT`: use `--timeout` and read the `T`, `F` and `G` times from `result.json`
(`serial_text` with `serial_bytes_times`).
