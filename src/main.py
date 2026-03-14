"""
main.py - Entry point for the LLM Strategy Arena simulation.

Usage:
    python main.py [--seed SEED] [--turns TURNS] [--key GROQ_API_KEY]

If --key is omitted the simulation runs in MOCK mode (no real API calls),
which is useful for testing without a Groq account.
"""

import argparse
import logging
import os
import sys

from game_state import GameState
from llm_agent import LLMAgent
from turn_manager import run_turn
import database as db
import logger as narrator

# ─── Configuration ────────────────────────────────────────────────────────────

GENERAL_A_NAME  = "Atlas"
GENERAL_A_MODEL = "llama3-8b-8192"

GENERAL_B_NAME  = "Orion"
GENERAL_B_MODEL = "mixtral-8x7b-32768"

DEFAULT_SEED    = 42
DEFAULT_TURNS   = 10


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    # ── CLI args ──────────────────────────────────────────────────────────────
    parser = argparse.ArgumentParser(description="LLM Strategy Arena")
    parser.add_argument("--seed",  type=int, default=DEFAULT_SEED,
                        help="Map generation seed (default: 42)")
    parser.add_argument("--turns", type=int, default=DEFAULT_TURNS,
                        help="Number of turns to simulate (default: 10)")
    parser.add_argument("--key",   type=str, default=None,
                        help="Groq API key (overrides GROQ_API_KEY env var)")
    parser.add_argument("--debug", action="store_true",
                        help="Enable verbose debug logging")
    args = parser.parse_args()

    # ── Logging ───────────────────────────────────────────────────────────────
    log_level = logging.DEBUG if args.debug else logging.INFO
    narrator.setup_logging(log_level)
    log = logging.getLogger("main")

    # ── API key ───────────────────────────────────────────────────────────────
    api_key = args.key or os.environ.get("GROQ_API_KEY", "")
    mock_mode = api_key == ""
    if mock_mode:
        log.info("⚠️  No GROQ_API_KEY found – running in MOCK mode (no real LLM calls).\n")

    # ── Database ──────────────────────────────────────────────────────────────
    conn = db.init_db()

    # ── Game state ────────────────────────────────────────────────────────────
    gs = GameState.new_game(
        name_a=GENERAL_A_NAME,  model_a=GENERAL_A_MODEL,
        name_b=GENERAL_B_NAME,  model_b=GENERAL_B_MODEL,
        map_seed=args.seed,
        max_turns=args.turns,
    )

    # Insert simulation record and store the ID back on the game state
    gs.simulation_id = db.insert_simulation(
        conn,
        map_seed=args.seed,
        max_turns=args.turns,
        general_a=GENERAL_A_NAME,
        model_a=GENERAL_A_MODEL,
        general_b=GENERAL_B_NAME,
        model_b=GENERAL_B_MODEL,
    )

    # ── Agents ────────────────────────────────────────────────────────────────
    agents = [
        LLMAgent(GENERAL_A_NAME, GENERAL_A_MODEL, api_key),
        LLMAgent(GENERAL_B_NAME, GENERAL_B_MODEL, api_key),
    ]

    # ── Intro banner ──────────────────────────────────────────────────────────
    narrator.print_separator("═")
    print("⚔️   LLM STRATEGY ARENA  ⚔️")
    print(f"   {GENERAL_A_NAME} ({GENERAL_A_MODEL})  vs  {GENERAL_B_NAME} ({GENERAL_B_MODEL})")
    print(f"   Map Seed: {args.seed}  |  Turns: {args.turns}  |  Mode: {'MOCK' if mock_mode else 'LIVE'}")
    narrator.print_separator("═")
    print()

    # Print initial army status
    print("🏕️  Starting Armies:")
    for g in gs.generals:
        narrator.print_army_status(g)
    print()

    # ── Turn loop ─────────────────────────────────────────────────────────────
    while not gs.is_game_over():
        run_turn(gs, agents, conn)
        gs.check_winner()

    # ── Game over ─────────────────────────────────────────────────────────────
    winner = gs.winner or "Draw"
    if winner == "Draw":
        reason = "Both armies survived all turns with equal strength."
    else:
        defeated = [g for g in gs.generals if g.name != winner]
        loser = defeated[0] if defeated else None
        if loser and loser.is_defeated():
            reason = f"General {loser.name}'s army was completely eliminated."
        else:
            scores = {g.name: g.total_strength() for g in gs.generals}
            reason = (
                f"After {args.turns} turns, {winner} holds superior strength "
                f"({scores.get(winner, 0):,} vs "
                f"{scores.get(loser.name if loser else '', 0):,})."
            )

    narrator.print_game_over(winner, reason)

    # ── Final stats ───────────────────────────────────────────────────────────
    print("\n📈 Final Army Strengths:")
    for g in gs.generals:
        print(f"   {g.name}: {g.total_strength():,} strength  |  {g.budget:,} pts budget remaining")

    # Update DB
    db.update_simulation_end(conn, gs.simulation_id, winner)
    conn.close()

    print(f"\n💾 Simulation data saved to arena.db (simulation_id={gs.simulation_id})")


if __name__ == "__main__":
    main()
