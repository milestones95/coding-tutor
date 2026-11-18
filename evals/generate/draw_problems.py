"""Draw replacement-test problems at random, before any story is written (T-051, rule 2). Tester-owned.

    uv run python evals/generate/draw_problems.py --seed 51            # first draw (replaced, see below)
    uv run python evals/generate/draw_problems.py --seed 52 --spread   # the T-051 draw

`--spread` (added 2026-11-18 at the human's request, after seed 51 drew 3 Math & Geometry problems
and no array, linked-list or two-pointer problem): every problem comes from a different `category`,
and the first Linked List problem in shuffled order is taken first.

Pool (fixed before the draw): LeetCode problems #1–1000 in the capture DB's `problems` table that are
free, not SQL / shell / concurrency / interactive, and not used by any session in the dataset (real or
synthetic). The pool is sorted by slug, shuffled with `random.Random(seed)`, and the first problems of
each difficulty are taken in shuffled order. Same seed and same DB, same draw.
"""

import argparse
import json
import random
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CAPTURE = REPO / "data" / "capture.db"
SPECS = REPO / "evals" / "data" / "sessions" / "synthetic"
EXCLUDED_TAGS = ("database", "shell", "concurrency", "interactive")
WANT = {"Easy": 1, "Medium": 6, "Hard": 1}


def used_slugs() -> set[str]:
    used = set()
    for name in ("specs.jsonl", "specs.draft.jsonl"):
        p = SPECS / name
        if p.exists():
            used |= {json.loads(x)["problem"]["slug"] for x in p.read_text().splitlines() if x.strip()}
    real = REPO / "evals" / "data" / "sessions" / "real" / "labels.jsonl"
    used |= {json.loads(x)["slug"] for x in real.read_text().splitlines() if x.strip()}
    return used


def pool(con: sqlite3.Connection, used: set[str]) -> list[tuple[str, str, str]]:
    rows = con.execute("SELECT slug, title, difficulty, tags, category FROM problems WHERE paid_only = 0 "
                       "AND CAST(frontend_id AS INTEGER) BETWEEN 1 AND 1000 ORDER BY slug").fetchall()
    return [(s, t, d, c) for s, t, d, tags, c in rows
            if s not in used and not any(x in json.loads(tags) for x in EXCLUDED_TAGS)]


def draw(candidates: list[tuple[str, str, str, str]], seed: int, spread: bool = False) -> list[tuple[str, str, str, str]]:
    shuffled = list(candidates)
    random.Random(seed).shuffle(shuffled)
    if spread:   # Linked List first, then the shuffled order
        shuffled.sort(key=lambda p: p[3] != "Linked List")
    left, out, cats = dict(WANT), [], set()
    for p in shuffled:
        if left.get(p[2], 0) > 0 and not (spread and p[3] in cats):
            out.append(p)
            left[p[2]] -= 1
            cats.add(p[3])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=52)
    ap.add_argument("--spread", action="store_true")
    args = ap.parse_args()
    seed = args.seed
    con = sqlite3.connect(CAPTURE.resolve().as_uri() + "?mode=ro", uri=True)
    used = used_slugs()
    cands = pool(con, used)
    print(f"seed {seed}; pool {len(cands)} problems ({len(used)} dataset problems excluded)")
    for slug, title, diff, cat in draw(cands, seed, args.spread):
        print(f"{diff:6}  {cat:18}  {title}  ({slug})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
