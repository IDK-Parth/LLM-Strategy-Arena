"""
map_generator.py - Generates a 10x10 battlefield with mixed-terrain tiles.

Each tile has a terrain_mix dict whose values sum to 1.0.
Terrain types: plains, forest, mountain, river.
"""

import random
from typing import List, Dict


# ─── Terrain type list ───────────────────────────────────────────────────────
TERRAIN_TYPES = ["plains", "forest", "mountain", "river"]


def _random_terrain_mix(rng: random.Random) -> Dict[str, float]:
    """
    Generate a random terrain composition that sums to 1.0.
    Uses a Dirichlet-like approach: draw 4 uniform values then normalise.
    """
    raw = [rng.random() for _ in TERRAIN_TYPES]
    total = sum(raw)
    mix = {t: round(v / total, 4) for t, v in zip(TERRAIN_TYPES, raw)}

    # Fix floating-point rounding so values sum to exactly 1.0
    diff = 1.0 - sum(mix.values())
    mix[TERRAIN_TYPES[0]] = round(mix[TERRAIN_TYPES[0]] + diff, 4)
    return mix


def generate_map(seed: int = 42, size: int = 10) -> List[List[Dict]]:
    """
    Build a 2-D array of tile dicts.

    Returns:
        grid[y][x] = {
            "x": int,
            "y": int,
            "terrain_mix": {"plains": float, "forest": float, ...}
        }
    """
    rng = random.Random(seed)
    grid: List[List[Dict]] = []

    for y in range(size):
        row = []
        for x in range(size):
            tile = {
                "x": x,
                "y": y,
                "terrain_mix": _random_terrain_mix(rng),
            }
            row.append(tile)
        grid.append(row)

    return grid


def get_tile(grid: List[List[Dict]], x: int, y: int) -> Dict:
    """Safe tile accessor."""
    return grid[y][x]


def dominant_terrain(tile: Dict) -> str:
    """Return the terrain type with the highest percentage in a tile."""
    return max(tile["terrain_mix"], key=lambda t: tile["terrain_mix"][t])


def terrain_summary(tile: Dict) -> str:
    """Human-readable one-liner for logging."""
    parts = [f"{t}:{v:.0%}" for t, v in sorted(
        tile["terrain_mix"].items(), key=lambda kv: -kv[1])]
    return ", ".join(parts)
