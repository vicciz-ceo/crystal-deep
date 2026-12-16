"""MAIN (M01): the whole game, played frame by frame (DESIGN.md section 9 MAIN, section 10 "MAIN's test").

There is no TESTRUN here. Every image holds the real game: every module M03-M31 and D01 from src/, MAIN from src/M01.hex.
PRESENT's WAIT_TICK stub (8 bytes at 0x8310) is overwritten by a jump to the frame-sync fixture (tests/fixtures/frame_sync.hex
at 0xA700, hand-typed): at the end of every frame it sends `S <FRAME in hex>` and waits for the runner's `G`, or halts through SYS.HALT
when FRAME reaches the limit the test wrote at 0xA7F8. PACE_INIT and COPY are PRESENT's own code. The model (tools/model/game.py)
plays the same frames: the serial text is one S line per frame, the screenshots are compared pixel by pixel in real colours, and the
speaker events are compared frame by frame. A screenshot at sync n shows the picture frame n-1 copied; keys sent at sync n are read
by INPUT in frame n+1.

Image 'title': the game's real level (tests/level/game.txt, D01 from src/): no keys; the camera turns by 1 (ANGLE = 1, 2, ...) in every frame.
Image 'cycle': a test level with 3 crystals; the whole game: title, Enter, walk (Up held), turn (Right held), mine every crystal, the gate
opens, walk through it, the escaped screen, Enter, the title with a fresh maze. The STATE changes are planned by hand below and checked
against the model (a wrong plan is a wrong test, not a wrong program).
Image 'keys': a one-room test level; the input rules: KEYS_HIT cleared on every STATE change (a stale M tap and an Enter held across a
change do nothing), one block per frame (the frame of the title's Enter does not run MOVE), auto-repeat ignored, the M toggle, a tap of Enter in
the very frame the gate is touched (the escaped screen must be shown), Enter held across escaped -> title.
"""
import layout
from model import level as lv
from model.game import FrameImage, hold, tap, wait
from model.testrun import hex_text, make, release
from model.tests import d01

T = layout.TABLES


def _cells(rows):
    return [v for r in rows for v in r]


def _level(x, y, angle, total, put):
    cells = [1] * 576
    for (cx, cy), v in put.items():
        cells[cy * 24 + cx] = v
    return lv.Level(x, y, angle, total, cells)


# a room 6 x 3 cells (x 1-6, y 1-3); start (1.5, 1.5) facing east; crystals at (3,1), (5,1), (4,3); the gate at (4,4)
def cycle_level():
    put = {(x, y): 0 for x in range(1, 7) for y in range(1, 4)}
    put.update({(3, 1): 5, (5, 1): 5, (4, 3): 5, (4, 4): 6})
    return _level(0x18000, 0x18000, 0, 3, put)


# a corridor of three cells (x 1-3, y 1): the crystal at (1,1), the player starts in (2,1) facing east, the gate at (3,1)
def keys_level():
    return _level(0x28000, 0x18000, 0, 1, {(1, 1): 5, (2, 1): 0, (3, 1): 6})


def _substitute(level):
    return {"D01": hex_text(lv.level_bytes(level))}


def title_image():
    t = FrameImage("title", "the game's own level and the title screen: the camera turns by 1 in every frame, nothing else happens",
                   limit=20)
    t.expect_bytes(T["LEVEL"], lv.level_bytes(d01.game_level()))
    for sync in (1, 2, 9, 19):
        t.shot_at(sync, "frame%d" % (sync - 1))
    return t


def cycle_image():
    t = FrameImage("cycle", "a whole game in a test level of 3 crystals: title, Enter, walk and turn, mine every crystal, the gate opens, "
                   "walk through it, the escaped screen, Enter, the title with a fresh maze", substitute=_substitute(cycle_level()),
                   limit=156)

    def pilot(d):
        yield from wait(2)
        d.shoot("title")                                  # sync 3: the title, frame 2 (ANGLE = 3)
        yield []
        yield from tap("Enter")                           # sync 3: read in frame 4: the title ends
        yield from wait(1)
        d.shoot("play_start")                             # sync 6: frame 5, the first walking frame
        yield []
        yield from hold("Up", until=lambda: d.crystals >= 1)
        d.shoot("mined_1", of=-1)
        yield from hold("Up", until=lambda: d.crystals >= 2)
        d.shoot("mined_2", of=-1)
        yield from hold("Right", until=lambda: d.angle >= 256)
        d.shoot("turned", of=-1)                          # facing south
        yield from hold("Up", until=lambda: d.crystals >= 3)
        d.shoot("gate_open", of=-1)
        yield from hold("Up", until=lambda: d.state == 2)
        d.shoot("escaped")
        yield from wait(5)
        yield from tap("Enter")
        yield from wait(2)
        d.shoot("title_again")                            # a fresh maze: the 3 crystals are back
        yield from wait(4)

    t.play(pilot)
    t.expect_changes([(4, 0, 1), (139, 1, 2), (146, 2, 0)])
    return t


def keys_image():
    t = FrameImage("keys", "a one-room test level and the input rules: KEYS_HIT cleared on STATE changes, one block per frame, "
                   "auto-repeat, the M toggle, Enter in the frame the gate is touched, Enter held across a change",
                   substitute=_substitute(keys_level()), limit=45)
    k = t.keys_at

    def tp(name):
        return make(name) + release(name)

    k(2, *tp("M"))                                        # a tap of M on the title: KEYS_HIT[M] stays set (the title never reads it)
    k(4, *make("Enter"), *make("S"))                      # Enter and S down together: frame 5 is the title's last frame
    k(5, *make("Enter"), *make("S"))                      # auto-repeat of both: ignored
    k(7, *release("Enter"))
    k(8, *tp("M"))                                        # frame 9: the map goes off
    k(10, *release("S"))                                  # the crystal was mined in frame 10: S up in frame 11
    k(12, *make("M"))                                     # frame 13: the map comes on, once
    k(13, *make("M"))                                     # auto-repeat of M: ignored
    k(15, *release("M"))
    k(16, *make("Up"))                                    # walk east to the gate (open)
    k(24, *tp("Enter"))                                   # frame 25 is the frame the gate is touched: the tap must not skip the escaped screen
    k(25, *release("Up"))
    k(30, *make("Enter"))                                 # frame 31: escaped -> title
    k(31, *make("Enter"))                                 # auto-repeat of Enter: the title must not start the game
    k(32, *release("Enter"))
    k(36, *tp("Enter"))                                   # frame 37: title -> playing, a fresh maze
    for sync, name in ((5, "title_enter"), (7, "first_step"), (10, "map_off"), (11, "mined"), (14, "map_on"), (28, "escaped"),
                       (34, "title_held_enter"), (39, "fresh_game")):
        t.shot_at(sync, name)
    t.expect_changes([(5, 0, 1), (25, 1, 2), (31, 2, 0), (37, 0, 1)])
    return t


def images():
    return [title_image(), cycle_image(), keys_image()]
