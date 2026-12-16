"""Route planner for the integration play-through (no emulator, no program bytes).

The maze is a list of 576 map bytes (y * 24 + x): 0 empty, 1-4 walls, 5 crystal, 6 gate. Walking into a crystal mines it
(the cell becomes empty), so for the search every crystal cell is passable; the gate is a wall until every crystal is
mined and then it ends the game, so it is only ever the last cell of a route.

    start, crystals, gate = find_things(cells, start_cell)
    order, path = plan_route(cells, start_cell)     # crystals in visiting order; the cells walked, start to gate
    legs(path)                                      # [(angle, [cells])]: straight runs, angle 0 east, 256 south, 512 west, 768 north
"""
import itertools
from collections import deque

W = H = 24
EMPTY, CRYSTAL, GATE = 0, 5, 6
# neighbour order decides ties between equal routes: east, south, west, north
DIRS = ((1, 0, 0), (0, 1, 256), (-1, 0, 512), (0, -1, 768))


class PlanError(ValueError):
    pass


def things(cells):
    """(crystal cells in map order, the gate cell)."""
    crystals = [(i % W, i // W) for i, v in enumerate(cells) if v == CRYSTAL]
    gates = [(i % W, i // W) for i, v in enumerate(cells) if v == GATE]
    if len(gates) != 1:
        raise PlanError("the map has %d gates, not 1" % len(gates))
    return crystals, gates[0]


def _walkable(cells, x, y):
    return 0 <= x < W and 0 <= y < H and cells[y * W + x] in (EMPTY, CRYSTAL)


def bfs(cells, src):
    """Shortest walks from src over empty and crystal cells (the gate is reached but not walked through):
    (dist, parent) as dicts keyed by cell."""
    dist = {src: 0}
    parent = {src: None}
    queue = deque([src])
    while queue:
        cx, cy = queue.popleft()
        if cells[cy * W + cx] == GATE:
            continue
        for dx, dy, _a in DIRS:
            nx, ny = cx + dx, cy + dy
            if (nx, ny) in dist or not 0 <= nx < W or not 0 <= ny < H:
                continue
            if not _walkable(cells, nx, ny) and cells[ny * W + nx] != GATE:
                continue
            dist[(nx, ny)] = dist[(cx, cy)] + 1
            parent[(nx, ny)] = (cx, cy)
            queue.append((nx, ny))
    return dist, parent


def _walk(parent, dst):
    cells = []
    c = dst
    while c is not None:
        cells.append(c)
        c = parent[c]
    return cells[::-1]


def plan_route(cells, start):
    """The shortest route from start through every crystal (any order) to the gate: (crystals in visiting order, the cells
    walked from start to the gate, start and gate included). Ties go to the first order found in map order."""
    crystals, gate = things(cells)
    nodes = [start] + crystals
    tables = {n: bfs(cells, n) for n in nodes}
    for n in nodes:
        for m in crystals + [gate]:
            if m not in tables[n][0]:
                raise PlanError("%s cannot be reached from %s" % (m, n))
    best = None
    for order in itertools.permutations(crystals):
        seq = (start,) + order
        cost = sum(tables[a][0][b] for a, b in zip(seq, seq[1:])) + tables[order[-1]][0][gate] if order else tables[start][0][gate]
        if best is None or cost < best[0]:
            best = (cost, order)
    order = list(best[1])
    path = [start]
    seq = [start] + order + [gate]
    for a, b in zip(seq, seq[1:]):
        path.extend(_walk(tables[a][1], b)[1:])
    return order, path


def simulate_mining(cells, path):
    """Walk the path on a copy of the map the way the game does: a crystal cell entered is mined (the number of crystals
    mined so far after each cell is returned); the gate must come last, with every crystal mined. Raises PlanError if a wall is entered."""
    cells = list(cells)
    total = sum(1 for v in cells if v == CRYSTAL)
    mined = 0
    counts = []
    for i, (x, y) in enumerate(path):
        v = cells[y * W + x]
        if v == CRYSTAL:
            cells[y * W + x] = EMPTY
            mined += 1
        elif v == GATE:
            if i != len(path) - 1 or mined != total:
                raise PlanError("the route reaches the gate at step %d with %d of %d crystals" % (i, mined, total))
        elif v != EMPTY:
            raise PlanError("the route walks into the wall at %s" % ((x, y),))
        if i and abs(x - path[i - 1][0]) + abs(y - path[i - 1][1]) != 1:
            raise PlanError("step %d is not to a neighbouring cell" % i)
        counts.append(mined)
    if mined != total or path[-1] != gate_of(cells):
        raise PlanError("the route does not end at the gate with every crystal mined")
    return counts


def gate_of(cells):
    return things(cells)[1]


def legs(path):
    """Split a route into straight runs: [(angle, [cells entered])]. A run holds the cells entered while heading one way."""
    out = []
    for a, b in zip(path, path[1:]):
        d = (b[0] - a[0], b[1] - a[1])
        angle = {(1, 0): 0, (0, 1): 256, (-1, 0): 512, (0, -1): 768}[d]
        if out and out[-1][0] == angle:
            out[-1][1].append(b)
        else:
            out.append((angle, [b]))
    return out


def turn_direction(current, target):
    """('Right' | 'Left' | None, number of frames at 8 per frame) for turning from current to target (angles 0-1023)."""
    diff = (target - current) % 1024
    if diff == 0:
        return None, 0
    if diff <= 512:
        return "Right", diff // 8
    return "Left", (1024 - diff) // 8
