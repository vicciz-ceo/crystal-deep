#!/usr/bin/env python3
"""Crystal Deep integration play-through: the whole game, the real maze, from the title to the escaped screen and back.

    python3 tests/integration/playthrough.py [--describe] [--selftest] [--keep-going]

One image: every game module from src/ (the real level D01 exactly as src/D01.hex has it, no substitute), MAIN from src/M01.hex,
the WAIT_TICK patch and the hand-typed frame-sync fixture (tools/model/game.py FrameImage, the same as MAIN's own test images).
A pilot plays the game on the model: the title for a few frames, Enter, then the shortest route through the maze that mines all
seven crystals and ends in the opened gate (tests/integration/planner.py), steered from what the model shows each frame (position,
angle, crystals, STATE: turn to the next direction, then hold Up until the next cell centre), the escaped screen, Enter, the title.
The finished key script is plain data. The image is built with tools/build, run with tools/run and compared with tools/model's
expectation by tools/model/compare.py, the same comparison tools/test uses: every S line, the STATE changes, the speaker events
frame by frame and every screenshot pixel by pixel in real colours.

The pilot's view of the model never decides what is expected: the expected serial text and screens come from the model run of the
finished script. The STATE order (title, playing, escaped, title), the Enter frames and the crystal counts are checked on the model
besides, from the key script alone.

Exit status: 0 INTEGRATION PASSED, 1 INTEGRATION FAILED, 2 not run (a module has not passed its own test, or the test definition is wrong).
"""
import argparse
import importlib.machinery
import importlib.util
import json
import os
import shutil
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
TOOLS = os.path.join(ROOT, "tools")
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
import layout  # noqa: E402
import planner  # noqa: E402
from model import compare  # noqa: E402
from model.game import FrameImage, GameModel, STATE_NAMES, hold, tap, wait  # noqa: E402
from model.testrun import TestError, read_hex_file  # noqa: E402

T = layout.TABLES
SRC = os.path.join(ROOT, "src")
OUT = os.path.join(ROOT, "build", "integration")
TITLE_FRAMES = 5                  # frames of the title before Enter
MARGIN = 20                       # frames after the last screenshot: the title keeps turning
START_MS, FRAME_MS, SHOT_MS = 60000, 40, 300     # the time limit: 60 s to start, 40 ms a frame, 300 ms a screenshot


class PlayImage(FrameImage):
    """MAIN's frame-sync image with a time limit that fits this run (the default 300 ms a frame is made for short tests)."""

    def timeout_ms(self, shots=None):
        if shots is None:
            shots = len(self._shotnames)
        return START_MS + FRAME_MS * self.limit + SHOT_MS * shots


class _Finished(Exception):
    pass


def level_bytes():
    """The level exactly as src/D01.hex has it: 16 header bytes, then 576 map bytes."""
    data = read_hex_file(os.path.join(SRC, "D01.hex"))
    if len(data) != 16 + planner.W * planner.H:
        raise TestError("src/D01.hex has %d bytes, a level has %d" % (len(data), 16 + planner.W * planner.H))
    return data


def level_facts(data):
    start_x = int.from_bytes(data[0:4], "little")
    start_y = int.from_bytes(data[4:8], "little")
    angle = int.from_bytes(data[8:12], "little")
    total = int.from_bytes(data[12:16], "little")
    if start_x & 0xFFFF != 0x8000 or start_y & 0xFFFF != 0x8000:
        raise TestError("the start of src/D01.hex is not the centre of a cell")
    return (start_x >> 16, start_y >> 16), angle, total, list(data[16:])


def make_pilot(path, total, notes):
    """The pilot generator for the route `path`. notes collects what the script did: the frames of Enter, the shots, the end."""
    runs = planner.legs(path)
    gate = path[-1]

    def pilot(d, on_end=None):
        seen = [0]
        mined_at = notes.setdefault("mined", [])

        def watch():
            """Called once a frame while walking: a screenshot of the frame in which a crystal was mined."""
            if d.crystals > seen[0]:
                seen[0] = d.crystals
                d.shoot("mined_%d" % seen[0])                      # the picture of the frame that has just run (sync frame + 1)
                mined_at.append(d.frame)
                if seen[0] == total:
                    d.shoot_at_sync(d.frame + 1 + 6, "gate_open")  # six frames later: the message THE GATE IS OPEN

        def turn(angle):
            side, _n = planner.turn_direction(d.angle % 1024, angle)
            if side:
                yield from hold(side, until=lambda: d.angle % 1024 == angle, limit=200)

        def walk(angle, cell, limit):
            """Hold Up until the player's position has reached the centre of `cell` along the heading."""
            c = ((cell[0] << 16) + 0x8000, (cell[1] << 16) + 0x8000)

            def reached():
                watch()
                x, y = d.pos
                return {0: x >= c[0], 256: y >= c[1], 512: x <= c[0], 768: y <= c[1]}[angle]
            yield from hold("Up", until=reached, limit=limit)

        yield from wait(TITLE_FRAMES)
        d.shoot("title")                                   # the title, turning
        yield []
        notes["enter_sync"] = d.frame
        yield from tap("Enter")                            # read by INPUT in the next frame: the title ends
        yield from wait(1)
        d.shoot("play_start")                              # the first walking frame
        yield []
        for k, (angle, cells) in enumerate(runs):
            last = k == len(runs) - 1
            yield from turn(angle)
            if not last:
                yield from walk(angle, cells[-1], limit=40 * len(cells) + 40)
                continue
            if len(cells) > 1:
                yield from walk(angle, cells[-2], limit=40 * len(cells) + 40)
            if cells[-1] != gate:
                raise TestError("the route does not end in the gate")
            yield from wait(2)
            d.shoot("toward_gate")                         # standing in the cell before the gate, facing it, the gate open
            yield []
            notes["gate_walk"] = d.frame
            yield from hold("Up", until=lambda: watch() or d.state == 2, limit=200)
        d.shoot("escaped")                                 # the frame after the one in which STATE became 2 drew the escaped screen
        notes["escaped_seen"] = d.frame
        yield from wait(5)
        notes["enter2_sync"] = d.frame
        yield from tap("Enter")
        yield from wait(2)
        d.shoot("title_again")                             # a fresh maze: the title again
        yield from wait(4)
        notes["end"] = d.frame
        if on_end:
            on_end()

    return pilot


def build_image():
    """(image, model run, notes, route facts). Two passes: the first plays the pilot with a very long limit to learn how many frames
    the game takes, the second builds the image with that many frames and a margin."""
    data = level_bytes()
    start, angle0, total, cells = level_facts(data)
    order, path = planner.plan_route(cells, start)
    counts = planner.simulate_mining(cells, path)
    facts = {"start": start, "order": order, "path": path, "steps": len(path) - 1, "legs": len(planner.legs(path)),
             "total": total, "counts": counts}

    def finish(limit):
        img = PlayImage("playthrough", "the whole game in the real maze (src/D01.hex): the title, Enter, the route that mines all %d "
                        "crystals, the gate opens, the escaped screen, Enter, the title with a fresh maze" % total, limit=limit)
        img.expect_bytes(T["LEVEL"], data)
        return img

    probe = finish(40000)
    probe_notes = {}

    def stop():
        raise _Finished()
    try:
        probe.play(lambda d: make_pilot(path, total, probe_notes)(d, on_end=stop))
    except _Finished:
        pass
    if "end" not in probe_notes:
        raise TestError("the pilot did not finish within 40000 frames")
    img = finish(probe_notes["end"] + 1 + MARGIN)
    notes = {}
    gm = img.play(make_pilot(path, total, notes))
    if notes != probe_notes:
        raise TestError("the pilot is not repeatable: %s against %s" % (notes, probe_notes))
    return img, gm, notes, facts


def model_checks(img, gm, notes, facts):
    """Checks on the model run that do not use the model's STATE frame numbers as the plan: the order of the screens, the Enter
    frames (the key script's own: a key sent at sync n is read in frame n + 1) and the crystal counts. Returns [(name, ok, text)]."""
    out = []
    states = [(b, a) for _f, b, a in gm.changes]
    out.append(("screens in order", states == [(0, 1), (1, 2), (2, 0)],
                "STATE changes %s (want title -> playing -> escaped -> title)" % " ; ".join(
                    "%s -> %s" % (STATE_NAMES[b], STATE_NAMES[a]) for b, a in states)))
    f = [c[0] for c in gm.changes]
    ok = len(f) == 3 and f[0] == notes["enter_sync"] + 1 and f[2] == notes["enter2_sync"] + 1 and f[0] < f[1] < f[2]
    out.append(("Enter frames", ok, "playing starts in frame %s (Enter sent at sync %d), the title returns in frame %s (Enter sent at "
                "sync %d), escaped in frame %s" % (f[0] if f else "?", notes["enter_sync"], f[2] if len(f) > 2 else "?",
                                                    notes["enter2_sync"], f[1] if len(f) > 1 else "?")))
    tr = gm.trace
    top = max(t["crystals"] for t in tr.values())
    steps = [tr[n]["crystals"] for n in sorted(tr)]
    sts = [tr[n]["state"] for n in sorted(tr)]
    # per frame the count rises by 0 or 1; it falls to 0 only when the game leaves the escaped screen for the title
    mono = all((0 <= b - a <= 1) or (b == 0 and 0 in (sa, sb)) or (b == 0 and sa == 2) for a, b, sa, sb in zip(steps, steps[1:], sts, sts[1:]))
    first_open = min((n for n in tr if tr[n]["gate_open"]), default=None)
    seventh = min((n for n in tr if tr[n]["crystals"] == facts["total"]), default=None)
    out.append(("crystals", top == facts["total"] and len(notes["mined"]) == facts["total"] and mono and first_open == seventh,
                "CRYSTALS rises one at a time to %d of %d in frames %s; the gate opens in frame %s" % (
                    top, facts["total"], ", ".join(str(n) for n in notes["mined"]), first_open)))
    fresh = tr[max(tr)]
    out.append(("fresh game", fresh["state"] == 0 and fresh["crystals"] == 0 and fresh["gate_open"] == 0,
                "the last frame is the title with CRYSTALS %d and the gate %s" % (fresh["crystals"], "open" if fresh["gate_open"] else "shut")))
    esc = [n for n in tr if tr[n]["state"] == 2]
    out.append(("escaped screen", bool(esc) and tr[esc[0]]["crystals"] == facts["total"],
                "the escaped screen is shown for %d frames, with %d crystals mined" % (len(esc), tr[esc[0]]["crystals"] if esc else -1)))
    return out


def run_tool(argv):
    return subprocess.run(argv, capture_output=True, text=True)


def load_test_tool():
    loader = importlib.machinery.SourceFileLoader("crystal_test_tool", os.path.join(TOOLS, "test"))
    spec = importlib.util.spec_from_loader("crystal_test_tool", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def frame_times(result):
    """Seconds-free timing from tools/run's result.json: the time between the S line of frame n-1 and the S line of frame n, for the
    frames whose predecessor's sync had no steps (nothing the runner did: no keys, no screenshot). Frame 0 (set-up) is left out."""
    syncs = {s["number"]: s for s in result.get("syncs", [])}
    gaps = []
    for n in sorted(syncs):
        if n >= 1 and (n - 1) in syncs and not syncs[n - 1]["steps"]:
            gaps.append((syncs[n]["t"] - syncs[n - 1]["t"], n))
    return gaps


def timing_text(result):
    gaps = frame_times(result)
    if not gaps:
        return ["no frame without steps to time"]
    ms = sorted(g for g, _n in gaps)
    slow = sorted(gaps, reverse=True)[:5]
    quick = min(gaps)
    p95 = ms[int(0.95 * (len(ms) - 1))]
    return ["frames without steps: %d of %d" % (len(gaps), len(result.get("syncs", []))),
            "time between S lines of such a frame (the emulated cost of one whole frame without WAIT_TICK, emulator clock): "
            "median %.1f ms, mean %.1f ms, 95th percentile %.1f ms, fastest %.1f ms (frame %d), slowest %.1f ms (frame %d)" % (
                statistics.median(ms), statistics.fmean(ms), p95, quick[0], quick[1], slow[0][0], slow[0][1]),
            "the slowest five: %s (frame 1 follows the set-up and the first screen)" % ", ".join("frame %d %.1f ms" % (n, g) for g, n in slow),
            "for comparison only: one frame at 60 frames per second is 16.7 ms; %d of these frames took longer. These figures are v86 in headless "
            "Chromium, depend on machine load, include the runner's answer to G, and say nothing about real hardware; they are not a pass criterion" % sum(1 for g in ms if g > 16.7)]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Crystal Deep integration play-through (the real game, the real maze).")
    ap.add_argument("--describe", action="store_true", help="print the route and the test plan in words and stop")
    ap.add_argument("--selftest", action="store_true", help="prove the comparison against the model alone (no program bytes)")
    ap.add_argument("--out", default=OUT, help="run folder (default build/integration)")
    args = ap.parse_args(argv)
    out = print
    t0 = time.time()
    tool = load_test_tool()
    try:
        img, gm, notes, facts = build_image()
    except (TestError, planner.PlanError) as e:
        out("the test definition is wrong (not the program): %s" % e)
        out("INTEGRATION FAILED")
        return 2
    t_model = time.time() - t0
    checks = model_checks(img, gm, notes, facts)
    if args.describe:
        out("Integration play-through (tests/integration/playthrough.py)")
        out("  route (planner.py): %d steps in %d straight runs from cell %s, crystals in the order %s, then the gate at %s" % (
            facts["steps"], facts["legs"], facts["start"], facts["order"], facts["path"][-1]))
        out("  steering: turn at 8 per frame (Left/Right held until ANGLE is the heading), then hold Up until the position is at the "
            "centre of the next cell on the line (0x0F00 per frame)")
        for name, ok, text in checks:
            out("  model check %s: %s (%s)" % (name, "ok" if ok else "WRONG", text))
        out("")
        for line in img.describe(indent="    ").split("\n"):
            out("  " + line)
        return 0
    deps = [m for m in img.dependencies("M01")] + ["M01"]
    for d in deps:
        if not os.path.exists(os.path.join(SRC, d + ".hex")):
            out("needs %s: src/%s.hex does not exist" % (d, d))
            return 2
        if not tool.has_passed(os.path.join(ROOT, "build"), SRC, d):
            out("needs %s to pass first: run tools/test %s (no matching pass record in build/passed)" % (d, d))
            return 2
    out("== integration / image '%s': %s" % (img.name, img.about))
    out("route: %d steps in %d straight runs, crystals mined in the order %s, the gate at %s; %d frames, %d key syncs, %d screenshots; model run %.1f s" % (
        facts["steps"], facts["legs"], facts["order"], facts["path"][-1], img.limit, sum(1 for v in img._keys.values() if v),
        len(img._shotnames), t_model))
    if args.selftest:
        work = os.path.join(ROOT, "build", "integration-selftest")
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        ok, lines = compare.selftest_image(img, work, None, "integration / playthrough")
        for ln in lines:
            out(ln)
        out("selftest %s" % ("PASSED" if ok and all(c[1] for c in checks) else "FAILED"))
        return 0 if ok else 1
    d = args.out
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    sizes = tool.module_sizes(SRC, deps)
    exp = img.simulate()
    b = run_tool([sys.executable, tool.BUILD] + img.build_args(d, os.path.join(d, "image.img"), SRC, "M01"))
    if b.returncode != 0:
        out((b.stdout + b.stderr).rstrip())
        out("the image could not be built: see above.")
        out("INTEGRATION FAILED")
        return 1
    plan_path = os.path.join(d, "plan.json")
    with open(plan_path, "w") as f:
        json.dump(img.plan(), f, indent=1)
    out("run limits: %d ms in all (%d ms to start + %d ms a frame + %d ms a screenshot), %d ms without serial output" % (
        img.timeout_ms(), START_MS, FRAME_MS, SHOT_MS, img.plan()["idle_ms"]))
    t1 = time.time()
    rr = run_tool([tool.RUN, os.path.join(d, "image.img"), "--plan", plan_path, "--out", d])
    wall_run = time.time() - t1
    with open(os.path.join(d, "run.txt"), "w") as f:
        f.write(rr.stdout + rr.stderr)
    try:
        with open(os.path.join(d, "result.json")) as f:
            result = json.load(f)
    except (OSError, ValueError):
        result = {"status": "error", "error": "tools/run gave no result.json: " + (rr.stderr or rr.stdout).strip()}
    rep = compare.compare(exp, result, d, sizes, SRC, "integration / image 'playthrough'")
    text = rep.text()
    with open(os.path.join(d, "report.txt"), "w") as f:
        f.write(text + "\n")
    out(text)
    out("run folder: %s (report.txt, result.json, serial.bin, one .png and .rgb for each screenshot, and expected and diff pictures)" % d)
    out("")
    all_ok = rep.passed
    for name, ok, line in checks:
        out("model check %s: %s (%s)" % (name, "ok" if ok else "FAILED", line))
        all_ok = all_ok and ok
    out("")
    out("frames: %d (S 00000000 to S %08X)" % (img.limit, img.limit - 1))
    out("wall time: %.1f s in all (%.1f s the model, building and comparing; %.1f s tools/run: emulator %.1f s)" % (
        time.time() - t0, time.time() - t0 - wall_run, wall_run, result.get("elapsed_ms", 0) / 1000.0))
    for line in timing_text(result):
        out(line)
    out("")
    out("INTEGRATION PASSED" if all_ok else "INTEGRATION FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
