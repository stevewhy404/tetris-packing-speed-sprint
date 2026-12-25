# Tetris Packing Speed Sprint

[![Competition](https://make.fun/badge/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991.svg)](https://make.fun/bounty/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991)
[![Rank](https://make.fun/badge/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991/stevewhy404/tetris-packing-speed-sprint/rank.svg)](https://make.fun/bounty/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991)
[![Reward](https://make.fun/badge/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991/stevewhy404/tetris-packing-speed-sprint/reward.svg)](https://make.fun/bounty/u-kin-tetris-packing-speed-sprint-fastest-exact-8fcb2991)

A fast exact tetromino packing solver in pure Python (standard
library only), built for the make.fun bounty above.

Each input file holds many instances back to back. Every piece of an
instance is laid exactly once, turned but never mirrored, on free
cells; blocked cells stay blocked and spare free cells stay empty.
Pieces are named in input order, `0` to `9` then `A` to `J`.

The board is one integer bitmask in a 16-wide grid, so placements are
translations of fixed patterns for every board size. The search goes
to the dead ends first — free cells with a single free neighbour —
lays at once what has no other choice, branches on the dead end with
the fewest placements, and otherwise on the first free cell. Which
placements fit at a cell depends only on the occupied cells they can
reach, so that local pattern keys a cache shared by every instance
in the file.

## Running

The grader mounts one test file in the input directory and reads the
packings from the output directory:

    MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 -P -s main.py
