import os
import sys

# Tetrominoes I O T S Z J L, drawn as in the brief, x a cell.
SHAPES = (
    ((0, 0), (0, 1), (0, 2), (0, 3)),          # I xxxx
    ((0, 0), (0, 1), (1, 0), (1, 1)),          # O xx/xx
    ((0, 0), (0, 1), (0, 2), (1, 1)),          # T xxx/.x.
    ((0, 1), (0, 2), (1, 0), (1, 1)),          # S .xx/xx.
    ((0, 0), (0, 1), (1, 1), (1, 2)),          # Z xx./.xx
    ((0, 0), (1, 0), (1, 1), (1, 2)),          # J x../xxx
    ((0, 2), (1, 0), (1, 1), (1, 2)),          # L ..x/xxx
)
LETTER = [0] * 256
for _i, _ch in enumerate(b"IOTSZJL"):
    LETTER[_ch] = _i
NAMES = b"0123456789ABCDEFGHIJ"
# Fixed order in which letters are tried at a branch.
ORDER = (0, 2, 3, 4, 5, 6, 1)

# The board sits in a grid 16 cells wide, four rows down from the
# top, whatever its own size: bit (r+4)*16+c is row r, column c, and
# every bit outside the board's rectangle is set in the occupied
# mask, so a placement that would leave the board never fits.
# Placement masks are then translations of fixed patterns, the same
# for every board size, and a target cell is always at bit 64 or
# higher, so relative patterns can be anchored at bit 64.
W = 16
DIRS = ((0, 1), (0, -1), (1, 0), (-1, 0))  # east, west, south, north


def build_tables():
    """Relative placements covering a target cell.

    Five tables: those also covering the neighbour in each of the
    four directions (for a dead end, a free cell with one free
    neighbour), and those that can cover the first free cell in
    reading order (nothing above it, nothing west of it in its row).
    Each table is (reach, entries): entries are (letter, relative
    mask) with the target cell at bit 64, in branch order, and reach
    is the union of the relative masks, the cells a placement in
    this table can touch.  Which entries fit depends only on the
    occupied bits inside reach, so that local pattern keys a cache.
    """
    per_letter = []
    for shape in SHAPES:
        seen = []
        cur = shape
        orients = []
        for _ in range(4):
            mr = min(r for r, c in cur)
            mc = min(c for r, c in cur)
            norm = tuple(sorted((r - mr, c - mc) for r, c in cur))
            if norm not in seen:
                seen.append(norm)
                orients.append(norm)
            cur = tuple((c, -r) for r, c in cur)
        by_dir = [[], [], [], []]
        corner = []
        known = set()
        for orient in orients:
            pattern = 0
            for r, c in orient:
                pattern |= 1 << (r * W + c)
            cells = set(orient)
            for r, c in orient:
                shift = 64 - (r * W + c)
                if (shift, pattern) in known:
                    continue
                known.add((shift, pattern))
                rel = pattern << shift
                for d, (dr, dc) in enumerate(DIRS):
                    if (r + dr, c + dc) in cells:
                        by_dir[d].append(rel)
                if all(rr >= r and (rr > r or cc >= c) for rr, cc in orient):
                    corner.append(rel)
        per_letter.append((by_dir, corner))
    tables = []
    for d in range(5):
        entries = []
        reach = 0
        for letter in ORDER:
            rels = per_letter[letter][0][d] if d < 4 else per_letter[letter][1]
            for rel in rels:
                entries.append((letter, rel))
                reach |= rel
        tables.append((reach, tuple(entries)))
    return tuple(tables)


TABLES = build_tables()
# Local occupied pattern -> entries that fit it, one cache per table.
CACHES = [{} for _ in range(5)]


def solve(R, C, blocked, counts, indices):
    """Return a list of (mask, name byte) placements, one per piece."""
    row_mask = (1 << C) - 1
    full = 0
    for r in range(R):
        full |= row_mask << ((r + 4) * W)
    total = sum(counts)
    empties0 = (R * C - blocked.bit_count()) - 4 * total
    ptrs = [0] * 7
    chosen = []
    tables = TABLES
    caches = CACHES

    def fitting(table_index, cell, occ, present):
        # Entries that fit at cell, for letters still in hand.
        # present is a 7-bit mask of letters with a piece left; it is
        # part of the cache key, so a cached tuple needs no filtering.
        reach, entries = tables[table_index]
        local = (occ >> (cell - 64)) & reach
        cache = caches[table_index]
        key = (local << 7) | present
        got = cache.get(key)
        if got is None:
            got = tuple((letter, rel) for letter, rel in entries
                        if present >> letter & 1 and not rel & local)
            cache[key] = got
        return got

    def options(cell, occ, empties, table_index, present):
        shift = cell - 64
        opts = [(letter, rel << shift)
                for letter, rel in fitting(table_index, cell, occ, present)]
        if empties:
            opts.append((-1, 1 << cell))
        return opts

    def search(occ, empties, left, present):
        # Forced moves are applied in a loop; `forced` records the
        # letters laid so a failure can undo them all.
        forced = None
        while True:
            if not left:
                return True
            free = full & ~occ
            # Neighbour-existence masks: a bit is set when that cell
            # has a free neighbour in the given direction.  Padding
            # columns are never free, so nothing wraps across a row.
            a = free >> 1
            b = free << 1
            c = free << W
            d = free >> W
            any_nb = a | b | c | d
            isolated = free & ~any_nb
            if isolated:
                # No tetromino can cover an isolated cell.
                n = isolated.bit_count()
                if n > empties:
                    break
                occ |= isolated
                empties -= n
                continue
            # Exactly one free neighbour: odd parity, and not three
            # (three always contains the a-and-b or c-and-d pair).
            dead = free & (a ^ b ^ c ^ d) & ~((a & b) | (c & d))
            if dead:
                # Branch on the dead end with the fewest options;
                # a single option is forced, none is a failure.
                best_n = 99
                best_cell = 0
                best_dir = 0
                rest = dead
                while rest:
                    lsb = rest & -rest
                    rest ^= lsb
                    # The dead end's one free neighbour, as a direction:
                    # a, b, c, d hold the cells with a free neighbour
                    # east, west, north, south.
                    if lsb & a:
                        dir_index = 0
                    elif lsb & b:
                        dir_index = 1
                    elif lsb & c:
                        dir_index = 3
                    else:
                        dir_index = 2
                    cell = lsb.bit_length() - 1
                    n = len(fitting(dir_index, cell, occ, present))
                    if empties:
                        n += 1
                    if n < best_n:
                        best_n = n
                        best_cell = cell
                        best_dir = dir_index
                        if best_n <= 1:
                            break
                opts = options(best_cell, occ, empties, best_dir, present)
            else:
                cell = (free & -free).bit_length() - 1
                opts = options(cell, occ, empties, 4, present)
            if not opts:
                break
            if len(opts) == 1:
                letter, mask = opts[0]
                occ |= mask
                if letter < 0:
                    empties -= 1
                else:
                    counts[letter] -= 1
                    if not counts[letter]:
                        present &= ~(1 << letter)
                    chosen.append((mask, indices[letter][ptrs[letter]]))
                    ptrs[letter] += 1
                    if forced is None:
                        forced = [letter]
                    else:
                        forced.append(letter)
                    left -= 1
                continue
            for letter, mask in opts:
                if letter < 0:
                    if search(occ | mask, empties - 1, left, present):
                        return True
                else:
                    counts[letter] -= 1
                    child_present = present
                    if not counts[letter]:
                        child_present = present & ~(1 << letter)
                    chosen.append((mask, indices[letter][ptrs[letter]]))
                    ptrs[letter] += 1
                    if search(occ | mask, empties, left - 1, child_present):
                        return True
                    ptrs[letter] -= 1
                    chosen.pop()
                    counts[letter] += 1
            break
        # Undo this node's forced placements.
        if forced:
            for letter in reversed(forced):
                ptrs[letter] -= 1
                chosen.pop()
                counts[letter] += 1
        return False

    present = 0
    for letter in range(7):
        if counts[letter]:
            present |= 1 << letter
    # Every bit outside the rectangle counts as occupied.
    search(~full | blocked, empties0, total, present)
    return chosen


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = None
    for entry in os.listdir(in_dir):
        if entry.endswith(".in"):
            name = entry
            break
    with open(os.path.join(in_dir, name), "rb") as fh:
        toks = fh.read().split()
    out = bytearray()
    i = 0
    n = len(toks)
    while i < n:
        R = int(toks[i])
        C = int(toks[i + 1])
        K = int(toks[i + 2])
        i += 3
        blocked = 0
        rows = []
        for r in range(R):
            row = toks[i]
            i += 1
            rows.append(row)
            base = (r + 4) * W
            for c, ch in enumerate(row):
                if ch == 35:  # '#'
                    blocked |= 1 << (base + c)
        counts = [0] * 7
        indices = [[] for _ in range(7)]
        for k in range(K):
            letter = LETTER[toks[i][0]]
            i += 1
            counts[letter] += 1
            indices[letter].append(NAMES[k])
        chosen = solve(R, C, blocked, counts, indices)
        grid = [bytearray(row) for row in rows]
        for mask, name_byte in chosen:
            m = mask
            while m:
                lsb = m & -m
                m ^= lsb
                cell = lsb.bit_length() - 1
                grid[(cell >> 4) - 4][cell & 15] = name_byte
        for row in grid:
            out += row
            out += b"\n"
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, name[:-3] + ".out"), "wb") as fh:
        fh.write(out)


if __name__ == "__main__":
    main()
