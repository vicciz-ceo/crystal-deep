# Integration play-through

`python3 tests/integration/playthrough.py [--describe] [--selftest]` plays the whole game on the real maze and compares it
with the model, frame by frame.

- The image: every game module from `src/`, the real level `src/D01.hex` (no substitute), MAIN from `src/M01.hex`, the WAIT_TICK patch and
  the hand-typed frame-sync fixture (the same `FrameImage` as MAIN's own test images, `tools/model/game.py`).
- The pilot (`playthrough.py`) runs on the model with no drawing: title for 5 frames, Enter, then it follows the shortest route that mines
  all seven crystals and ends in the gate. `planner.py` plans the route over the 24 x 24 cells (a crystal cell is passable and becomes empty;
  the gate is only the last cell). The steering reads the model's position, angle, crystals and STATE every frame: turn (Left or Right held
  until ANGLE is the heading, 8 per frame), then hold Up until the position is at the centre of the next cell on the line. Then the
  escaped screen, Enter, the fresh title. The key script it makes is plain data; the real run needs no feedback.
- Checks: tools/build builds the image, tools/run plays it, `tools/model/compare.py` compares every S line, the speaker events frame by
  frame and the 13 screenshots pixel by pixel in real colours (title, first walking frame, one after each crystal, the open-gate message,
  a view toward the open gate, the escaped screen, the fresh title). No STATE changes are planned from the model run (that would be
  circular); the script checks on the model the order title, playing, escaped, title, the Enter frames from the key script, and the crystal counts.
- The report ends with `INTEGRATION PASSED` or `INTEGRATION FAILED` (exit status 0 or 1; 2 if a module has no pass record or the test
  definition is wrong). It also prints the frame count, the wall time, and the time between S lines of frames without steps
  (median, slowest): the cost of one whole frame without WAIT_TICK, to compare with the 16.7 ms of a frame at 60 per second.
- Run folder: `build/integration/` (report.txt, result.json, serial.bin, the screenshots as .png and .rgb, expected and diff pictures).
- `--selftest` proves the comparison against the model alone (a perfect run passes, six kinds of damage are caught).
- The planner has unit tests in `tools/tests/test_integration_planner.py`.
- Timing is informational only: the figures are emulator wall-clock gaps (v86 in headless Chromium), vary with machine load, include the
  runner's answer to G, say nothing about real hardware speed, and are neither asserted nor covered by `--selftest` (which skips timing damage).
