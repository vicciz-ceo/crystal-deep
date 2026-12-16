# tests/level/game.txt: the game maze

**Where the maze lives.** DESIGN.md section 9 says the maze is given in the LEVEL module card; the card (cards/D01-LEVEL.md, to be written) points here: the maze is `tests/level/game.txt`, and the picture below is the same maze. D01's test (`tools/model/tests/d01.py`) reads `game.txt`.

`game.txt` is the level in the text format of `tools/model/level.py` (header, then 24 rows of 24 digits). It is the data that D01 (LEVEL) must carry. Check it with `python3 tools/model/level.py check tests/level/game.txt [--hex]`.

Start: (5.5, 21.5), START_ANGLE 0 (facing east, along row 21: four open cells ahead, a stone wall at x = 10). Gate: (21, 0) in the north ring, in the north-east. Crystals: 7.

## Picture

x runs right, y runs down. Columns and rows are the cell coordinates.

```
    012345678901234567890123
 0  mmmmmmmmmsmssbbbbbbbbGbb
 1  mCm...m.....b...b.....bb
 2  m.m.m.m.mms.b.bbb.b.b.bb
 3  m.m.m...mCs.s.....b.bCbb
 4  m.m.m...m.s.b.bbb.b.bbbb
 5  m...m.............b...bb
 6  mmmm....mm..sbbbb.bbb.bb
 7  m...m.........b...b...bb
 8  m.m.m...m.s.sbb.bbb.bbbb
 9  m.mCm.m...m.b.....b...bb
10  m.mmm.m.m.sss.bbbC.bb.sb
11  s.....s.s.m...b.......sb
12  s.smsss.sww.wsb.bsbbs.sb
13  s...s.......C...w.....ss
14  sss.sssw.wwws.wwwws.ssss
15  s.s.....w...w.....w...ss
16  s.sssss.s.w.wwwww.w.s.ss
17  s.....s.s.....w...s...ss
18  s.sss.s.s.....w.www.ssss
19  s...s.s.w.....w.w.w...ss
20  s.s.ssw.w.w.w.w.w.wss.ss
21  s.s..S....w.....C.....ss
22  ssssssssswwwwwwwwwwsssss
23  ssssssssswwwwwwwwwwwssss
```

Legend: `.` empty, `s` stone (1), `b` brick (2), `w` wood (3), `m` moss (4), `C` crystal (5), `G` gate (6), `S` the start cell (an empty cell, 0, in the file).

Counts: 259 empty cells, 309 wall cells (118 stone, 77 brick, 60 wood, 54 moss), 7 crystals, 1 gate. Row 22 and column 22 are solid (the maze is an 11 x 11 lattice on the odd coordinates, which leaves the last interior row and column as extra wall).

## Zones

- Stone (1): the south-west start halls (x 0-7, y 10-21), the centre and the east edge. The rows of stone also form the south and east rim of the maze. Main hall texture.
- Moss (4): the north-west block (x 0-9, y 0-10): narrow winding passages, many dead ends, three crystals. Mixes into stone along its south and east edges (x 8-12, y 0-12).
- Brick (2): the north-east wing (x 12-23, y 0-12), with the gate in the middle of the brick wall (the two cells next to the gate are brick). Mixes into stone and moss around x 10-12 and into stone at y 10-12.
- Wood (3): the mine-shaft area in the south centre (x 8-19, y 12-23), long shafts running north-south and a few open rooms, two crystals. Mixes into stone around its edges.

Borders are ragged on purpose (single cells of the neighbouring texture), so a wall seen at an angle shows where you are.

## Features

- Open rooms (2x2 blocks of empty cells): a 2-wide room at x 5-6, y 3-7 (north-west, in the moss), a 2x2 nook at (10, 5-6) and a 5x2 hall at x 9-13, y 17-18 (the wood area). The remaining space is one-cell corridors with side openings.
- 29 independent loops, 18 dead ends. Long straight runs: row 5 (x 5-17, 13 cells), column 7 (13 cells), column 5 (11 cells), rows 7 and column 11 (9 cells). Each has side openings or niches along it so the raycaster sees depth changes.
- Every crystal is reachable with all crystals treated as open (the checker's rule), and also without mining anything: the gate is reachable on foot from the start in 48 steps, but it stays sealed (and shut) until all seven crystals are mined.

## Crystals

Three crystals sit in a corridor wall between two ends of the maze (mining them opens a shortcut); four close dead ends. The "walk without" figures are the shortest walk between the two sides with the crystal still solid.

| Crystal | Zone | Kind | What mining it opens |
|---|---|---|---|
| (16, 21) | wood, south | blocks the bottom corridor between (15, 21) and (17, 21) | shortcut: 42 steps become 2. Joins the west and east halves of the bottom corridor |
| (12, 13) | wood, centre | blocks the cross corridor between (11, 13) and (13, 13) | shortcut: 46 steps become 2. Links the west half of the centre to the east wing |
| (17, 10) | brick, east | blocks the column between (17, 9) and (17, 11) | shortcut: 34 steps become 2. Links the brick wing's middle rooms with the corridor system south of it |
| (9, 3) | moss, north | dead end at the end of the passage x = 9, y 4-5 | nothing new, a reward for exploring the moss passages |
| (21, 3) | brick, north-east | dead end of column 21 directly below the gate corridor (21, 1-2) | nothing new, but it is the crystal nearest the gate |
| (1, 1) | moss, north-west corner | dead end of the long west column x = 1 | nothing new, the farthest crystal from the start |
| (3, 9) | moss, west | dead end of a short branch at (3, 8-9) | nothing new |

## Intended route

From the start, go east along row 21 to the crystal at (16, 21) (15 steps, walking round, because the bottom corridor is closed at x = 10), then north to the centre crystal (12, 13), then the brick-wing crystal (17, 10), then into the moss (9, 3), the brick dead end (21, 3), the far moss corner (1, 1) and the west branch (3, 9), then walk to the gate (21, 0) through the corridor (17, 1)-(21, 1). One greedy order mining every crystal takes about 190 steps in total (150 to the last crystal, 38 more to the gate). At the game's speed (0x0F00/65536 cell per frame, about 3.5 cells per second at 60 frames) that is about a minute for a player who knows the maze; a first-time player with 18 dead ends and the minimap off takes some minutes. These are estimates from the model, not play-test measurements.

## Check output

```
$ python3 tools/model/level.py check tests/level/game.txt
ok
start (5.5, 21.5) angle 0, crystals total 7
crystals at [(1, 1), (9, 3), (21, 3), (3, 9), (17, 10), (12, 13), (16, 21)]
gate at [(21, 0)]
309 wall cells, 259 empty cells, 266 reachable from the start
```

Start to gate: 48 steps along the shortest path, a Manhattan distance of 16 + 21 = 37 in a 24 x 24 map.
