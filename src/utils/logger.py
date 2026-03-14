"""
logger.py - Human-readable terminal logging with emoji headers.

Configures Python's logging module and provides helper print functions
for the battlefield narrative output.
"""

import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logger to write pretty output to stdout."""
    fmt = "%(message)s"
    logging.basicConfig(
        level=level,
        format=fmt,
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    # Silence noisy third-party loggers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("groq").setLevel(logging.WARNING)


# ─── Narrative helpers ────────────────────────────────────────────────────────

def print_separator(char: str = "═", width: int = 60) -> None:
    print(char * width)


def print_turn_header(turn: int, max_turns: int) -> None:
    print_separator()
    print(f"📜  TURN {turn} / {max_turns}")
    print_separator()


def print_general_header(general_name: str, budget: int) -> None:
    print(f"\n🎖️  General {general_name}  |  Budget: {budget:,} pts")
    print("─" * 40)


def print_reasoning(general_name: str, reasoning: str) -> None:
    print(f'💭 "{reasoning}"')


def print_action_result(result: str) -> None:
    print(f"   {result}")


def print_army_status(general) -> None:
    alive = [u for u in general.units if u.is_alive]
    if not alive:
        print(f"   ☠️  {general.name}'s army has been ELIMINATED!")
        return
    print(f"   🗡️  Army status for {general.name}:")
    for u in alive:
        emoji = {"infantry": "⚔️ ", "archers": "🏹", "cavalry": "🐎",
                 "catapult": "💣", "fort": "🏰"}.get(u.name, "🔹")
        print(f"      {emoji} {u.name.capitalize():10s} × {u.count:4d}  "
              f"@ ({u.position[0]},{u.position[1]})")


def print_game_over(winner: str, reason: str) -> None:
    print_separator("★")
    print(f"🏆  GAME OVER — Winner: {winner}")
    print(f"   Reason: {reason}")
    print_separator("★")
