"""
battle_engine.py - Resolves combat and validates/executes movement & build actions.

Key responsibilities:
  - Compute terrain-weighted modifiers for a tile
  - Execute LLM move/build/attack commands
  - Resolve combat using modified battle scores
"""

import logging
from typing import Dict, List, Tuple, Any, Optional
from game_state import GameState, General
from units import Unit, create_unit, UNIT_COSTS
from map_generator import get_tile, terrain_summary

log = logging.getLogger("battle_engine")

# ─── Terrain combat modifiers (constants) ────────────────────────────────────
TERRAIN_MODIFIERS: Dict[str, Dict[str, float]] = {
    "plains":   {"attack": 0.00,  "defense": 0.00,  "movement": 1.00},
    "forest":   {"attack": -0.05, "defense": 0.10,  "movement": 0.90},
    "mountain": {"attack": -0.10, "defense": 0.20,  "movement": 0.70},
    "river":    {"attack": -0.15, "defense": -0.05, "movement": 0.60},
}

# Percentage of troops lost by the loser in a battle
BASE_LOSS_PCT = 0.30


# ─── Terrain helpers ─────────────────────────────────────────────────────────

def compute_terrain_modifier(tile: Dict, stat: str) -> float:
    """
    Weighted average of a terrain stat across the tile's terrain_mix.

    stat: "attack" | "defense" | "movement"
    """
    return sum(
        pct * TERRAIN_MODIFIERS[terrain][stat]
        for terrain, pct in tile["terrain_mix"].items()
    )


def effective_attack(unit: Unit, tile: Dict) -> float:
    mod = compute_terrain_modifier(tile, "attack")
    return unit.count * unit.attack * (1 + mod)


def effective_defense(unit: Unit, tile: Dict) -> float:
    mod = compute_terrain_modifier(tile, "defense")
    return unit.count * unit.defense * (1 + mod)


# ─── Move command ─────────────────────────────────────────────────────────────

def execute_move(gs: GameState, general: General, cmd: Dict) -> str:
    """
    Move a unit to a new position.

    cmd = {"unit": "cavalry", "to": [x, y]}
    Returns a human-readable result string.
    """
    unit_type = cmd.get("unit", "").lower()
    to_pos = cmd.get("to", [])

    unit = general.get_unit(unit_type)
    if unit is None:
        return f"⚠️  {general.name} has no alive {unit_type} unit – move skipped."

    if len(to_pos) != 2:
        return f"⚠️  Invalid target position for {unit_type} – move skipped."

    tx, ty = int(to_pos[0]), int(to_pos[1])

    # Validate bounds
    if not (0 <= tx < gs.map_size and 0 <= ty < gs.map_size):
        return f"⚠️  Position ({tx},{ty}) is out of bounds – move skipped."

    # Validate movement range (Chebyshev distance so diagonal counts as 1)
    cx, cy = unit.position
    distance = max(abs(tx - cx), abs(ty - cy))
    if distance > unit.movement:
        return (
            f"⚠️  {unit_type} can only move {unit.movement} tile(s) per turn "
            f"(requested {distance}) – move skipped."
        )

    # Apply movement
    unit.movement_history.append(unit.position)
    unit.position = (tx, ty)

    tile = get_tile(gs.grid, tx, ty)
    return (
        f"{unit_type.capitalize()} moved ({cx},{cy})→({tx},{ty}) "
        f"[terrain: {terrain_summary(tile)}]"
    )


# ─── Build command ────────────────────────────────────────────────────────────

def execute_build(gs: GameState, general: General, cmd: Dict) -> str:
    """
    Build a structure (currently: fort) at a given location.

    cmd = {"structure": "fort", "location": [x, y]}
    """
    structure = cmd.get("structure", "").lower()
    loc = cmd.get("location", [])

    if structure not in UNIT_COSTS:
        return f"⚠️  Unknown structure '{structure}' – build skipped."

    cost = UNIT_COSTS[structure]
    if general.budget < cost:
        return (
            f"⚠️  {general.name} cannot afford {structure} "
            f"(cost {cost:,}, budget {general.budget:,}) – build skipped."
        )

    if len(loc) != 2:
        return f"⚠️  Invalid location for {structure} – build skipped."

    bx, by = int(loc[0]), int(loc[1])
    if not (0 <= bx < gs.map_size and 0 <= by < gs.map_size):
        return f"⚠️  Location ({bx},{by}) out of bounds – build skipped."

    # Create the structure as a unit with 1 count
    struct_unit = create_unit(structure, 1, position=(bx, by))
    general.units.append(struct_unit)
    general.budget -= cost

    return (
        f"🏰 {structure.capitalize()} built at ({bx},{by}) "
        f"[cost {cost:,} | remaining budget {general.budget:,}]"
    )


# ─── Attack command ───────────────────────────────────────────────────────────

def execute_attack(
    gs: GameState,
    attacker_general: General,
    cmd: Dict,
    defender_general: General,
) -> str:
    """
    Resolve a single attack command.

    cmd = {"target": "enemy_infantry"}
    """
    raw_target = cmd.get("target", "")
    # Strip common prefixes like "enemy_"
    target_type = raw_target.replace("enemy_", "").lower()

    # Find the attacking unit (use strongest alive unit if not specified)
    atk_unit = _pick_attacker(attacker_general, target_type)
    if atk_unit is None:
        return f"⚠️  {attacker_general.name} has no units able to attack – skipped."

    # Find defender unit
    def_unit = defender_general.get_unit(target_type)
    if def_unit is None:
        # Fall back to any alive unit
        alive = [u for u in defender_general.units if u.is_alive]
        if not alive:
            return f"⚠️  {defender_general.name} has no units to attack – skipped."
        def_unit = alive[0]

    # Compute terrain-adjusted scores at attacker's tile
    atk_tile = get_tile(gs.grid, *atk_unit.position)
    def_tile = get_tile(gs.grid, *def_unit.position)

    atk_score = effective_attack(atk_unit, atk_tile)
    def_score = effective_defense(def_unit, def_tile)

    result_lines = [
        f"⚔️  {attacker_general.name} [{atk_unit.name}×{atk_unit.count}] "
        f"attacks {defender_general.name} [{def_unit.name}×{def_unit.count}]"
    ]
    result_lines.append(
        f"   Attack score: {atk_score:.1f}  |  Defense score: {def_score:.1f}"
    )

    if atk_score >= def_score:
        # Attacker wins; defender loses troops
        loss_pct = min(0.6, BASE_LOSS_PCT * (atk_score / max(def_score, 1)))
        lost = def_unit.apply_losses(loss_pct)
        result_lines.append(
            f"   🟢 Attacker wins! Defender loses {lost} {def_unit.name} "
            f"({def_unit.count} remain)"
        )
        def_unit.combat_results.append({"result": "loss", "troops_lost": lost})
        atk_unit.combat_results.append({"result": "win"})
    else:
        # Defender wins; attacker takes minor losses
        loss_pct = BASE_LOSS_PCT * 0.5
        lost = atk_unit.apply_losses(loss_pct)
        result_lines.append(
            f"   🔴 Defender holds! Attacker loses {lost} {atk_unit.name} "
            f"({atk_unit.count} remain)"
        )
        atk_unit.combat_results.append({"result": "loss", "troops_lost": lost})
        def_unit.combat_results.append({"result": "win"})

    return "\n".join(result_lines)


# ─── Internal helpers ─────────────────────────────────────────────────────────

def _pick_attacker(general: General, prefer_type: str) -> Optional[Unit]:
    """Choose the best attacker; prefer a unit matching prefer_type."""
    alive = [u for u in general.units if u.is_alive and u.movement >= 0]
    if not alive:
        return None
    # Try to match preferred type first
    for u in alive:
        if u.name == prefer_type:
            return u
    # Otherwise pick highest attack score
    return max(alive, key=lambda u: u.battle_score)
