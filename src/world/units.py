"""
units.py - Unit definitions and stats for the LLM Strategy Arena.
Each unit type has attack, defense, and movement attributes.
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Any


# ─── Unit cost lookup (used by budget system) ───────────────────────────────
UNIT_COSTS = {
    "infantry": 100,
    "archers":  150,
    "cavalry":  300,
    "catapult": 1000,
    "fort":     5000,
}

# ─── Base stats per unit type ───────────────────────────────────────────────
UNIT_STATS = {
    "infantry": {"attack": 5,  "defense": 5,  "movement": 1, "emoji": "⚔️ "},
    "archers":  {"attack": 7,  "defense": 3,  "movement": 1, "emoji": "🏹"},
    "cavalry":  {"attack": 9,  "defense": 4,  "movement": 2, "emoji": "🐎"},
    "catapult": {"attack": 12, "defense": 2,  "movement": 1, "emoji": "💣"},
    "fort":     {"attack": 3,  "defense": 15, "movement": 0, "emoji": "🏰"},
}


@dataclass
class Unit:
    """Represents a single unit stack commanded by a general."""
    name: str                          # unit type: infantry, archers, etc.
    count: int                         # number of troops in this unit
    attack: int                        # base attack power per troop
    defense: int                       # base defense power per troop
    movement: int                      # tiles per turn (cavalry = 2)
    position: Tuple[int, int] = (0, 0) # (x, y) on the 10x10 grid
    movement_history: List[Tuple[int, int]] = field(default_factory=list)
    combat_results: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def is_alive(self) -> bool:
        return self.count > 0

    @property
    def battle_score(self) -> float:
        """Raw combat power before terrain modifiers."""
        return self.count * self.attack

    def apply_losses(self, loss_pct: float) -> int:
        """Reduce troop count by loss_pct (0.0–1.0). Returns troops lost."""
        lost = max(1, int(self.count * loss_pct))
        self.count = max(0, self.count - lost)
        return lost

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "count": self.count,
            "attack": self.attack,
            "defense": self.defense,
            "movement": self.movement,
            "position": list(self.position),
        }


def create_unit(unit_type: str, count: int, position: Tuple[int, int] = (0, 0)) -> Unit:
    """Factory helper – create a Unit from a type name and troop count."""
    stats = UNIT_STATS[unit_type]
    return Unit(
        name=unit_type,
        count=count,
        attack=stats["attack"],
        defense=stats["defense"],
        movement=stats["movement"],
        position=position,
    )
