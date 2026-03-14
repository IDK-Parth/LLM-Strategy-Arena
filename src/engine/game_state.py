"""
game_state.py - Holds all mutable state for a running simulation.

GameState is the single source of truth passed between modules each turn.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from units import Unit, create_unit, UNIT_COSTS
from map_generator import generate_map


# ─── Starting budget ─────────────────────────────────────────────────────────
STARTING_BUDGET = 500_000


@dataclass
class General:
    """One player (LLM agent) in the simulation."""
    name: str
    model: str                        # Groq model identifier
    units: List[Unit] = field(default_factory=list)
    budget: int = STARTING_BUDGET
    side: str = ""                    # "alpha" or "beta" – set by GameState

    # ── helpers ──────────────────────────────────────────────────────────────

    def total_strength(self) -> int:
        """Sum of (count * attack) for all living units."""
        return sum(u.count * u.attack for u in self.units if u.is_alive)

    def is_defeated(self) -> bool:
        return all(not u.is_alive for u in self.units)

    def get_unit(self, unit_type: str) -> Optional[Unit]:
        """Find a unit by type name (first match)."""
        for u in self.units:
            if u.name == unit_type and u.is_alive:
                return u
        return None

    def army_summary(self) -> Dict[str, Any]:
        return {
            "general": self.name,
            "budget": self.budget,
            "units": [u.to_dict() for u in self.units if u.is_alive],
        }


def _build_starting_army(general: General, side: str) -> None:
    """
    Spend a large portion of the budget on a balanced starting army.
    Alpha spawns near top-left; Beta near bottom-right.
    """
    # Fixed sensible starting composition (costs 20_000 + 15_000 + 15_000 = 50_000)
    roster = [
        ("infantry", 200),
        ("archers",  100),
        ("cavalry",  50),
    ]
    spawn_positions = {
        "alpha": [(1, 1), (1, 2), (2, 1)],
        "beta":  [(8, 8), (8, 7), (7, 8)],
    }
    for i, (unit_type, count) in enumerate(roster):
        cost = UNIT_COSTS[unit_type] * count
        if general.budget >= cost:
            pos = spawn_positions[side][i]
            unit = create_unit(unit_type, count, position=pos)
            general.units.append(unit)
            general.budget -= cost


@dataclass
class GameState:
    """Master game state shared across all modules."""
    map_seed: int = 42
    map_size: int = 10
    current_turn: int = 0
    max_turns: int = 10
    winner: Optional[str] = None
    simulation_id: Optional[int] = None  # set after DB insert

    # Battlefield grid (set in __post_init__)
    grid: List[List[Dict]] = field(default_factory=list)

    # The two generals
    generals: List[General] = field(default_factory=list)

    def __post_init__(self):
        self.grid = generate_map(seed=self.map_seed, size=self.map_size)

    # ── factory ──────────────────────────────────────────────────────────────

    @classmethod
    def new_game(
        cls,
        name_a: str, model_a: str,
        name_b: str, model_b: str,
        map_seed: int = 42,
        max_turns: int = 10,
    ) -> "GameState":
        """Initialise a fresh game with two generals and their starting armies."""
        gs = cls(map_seed=map_seed, max_turns=max_turns)

        gen_a = General(name=name_a, model=model_a, side="alpha")
        gen_b = General(name=name_b, model=model_b, side="beta")

        _build_starting_army(gen_a, "alpha")
        _build_starting_army(gen_b, "beta")

        gs.generals = [gen_a, gen_b]
        return gs

    # ── helpers ──────────────────────────────────────────────────────────────

    def get_general(self, name: str) -> Optional[General]:
        for g in self.generals:
            if g.name == name:
                return g
        return None

    def is_game_over(self) -> bool:
        if self.winner:
            return True
        for g in self.generals:
            if g.is_defeated():
                return True
        return self.current_turn >= self.max_turns

    def check_winner(self) -> Optional[str]:
        """Set and return the winner's name if a win condition is met."""
        for g in self.generals:
            if g.is_defeated():
                other = [x for x in self.generals if x.name != g.name][0]
                self.winner = other.name
                return self.winner

        if self.current_turn >= self.max_turns:
            # Highest remaining strength wins
            scores = {g.name: g.total_strength() for g in self.generals}
            self.winner = max(scores, key=scores.get)
            return self.winner

        return None
