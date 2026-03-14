"""
turn_manager.py - Orchestrates a single turn for one general.

For each general per turn:
  1. Build the battlefield report (prompt)
  2. Call the LLM agent
  3. Log LLM usage
  4. Execute move / build / attack commands via battle_engine
  5. Save actions to the database
  6. Print narrative to terminal
"""

import time
import logging
from typing import List

from engine.game_state import GameState, General
from agents.llm_agent import LLMAgent, GeneralCommands
from engine.battle_engine import execute_move, execute_build, execute_attack
from utils.prompts import build_user_prompt, format_system_prompt
from world.map_generator import dominant_terrain, get_tile
import database.database as db
import utils.logger as narrator

log = logging.getLogger("turn_manager")


# ─── Map snapshot helper ──────────────────────────────────────────────────────

def _map_snapshot(gs: GameState) -> str:
    """
    Generate a compact ASCII snapshot of the 10×10 map.
    Each cell shows the dominant terrain initial.
    """
    initials = {"plains": "P", "forest": "F", "mountain": "M", "river": "R"}
    lines = ["    " + " ".join(str(x) for x in range(gs.map_size))]
    for y in range(gs.map_size):
        row = [initials[dominant_terrain(get_tile(gs.grid, x, y))]
               for x in range(gs.map_size)]
        lines.append(f" {y:2d} " + " ".join(row))
    return "\n".join(lines)


# ─── Single-general turn ──────────────────────────────────────────────────────

def run_general_turn(
    gs: GameState,
    general: General,
    enemy_general: General,
    agent: LLMAgent,
    conn,
) -> None:
    """Execute one turn for a single general."""

    if general.is_defeated():
        log.info("   ☠️  %s is already defeated – skipping.", general.name)
        return

    narrator.print_general_header(general.name, general.budget)

    # ── 1. Build prompt ───────────────────────────────────────────────────────
    agent.set_system_prompt(format_system_prompt(general.name))
    user_prompt = build_user_prompt(
        general_name=general.name,
        turn=gs.current_turn,
        friendly_army=general.army_summary(),
        enemy_army=enemy_general.army_summary(),
        budget=general.budget,
        map_snapshot=_map_snapshot(gs),
    )

    # ── 2. Call LLM ───────────────────────────────────────────────────────────
    t0 = time.time()
    commands: GeneralCommands = agent.get_commands(user_prompt)
    duration = time.time() - t0
    success = commands is not None

    # ── 3. Log LLM usage ─────────────────────────────────────────────────────
    db.log_llm_call(
        conn, gs.simulation_id, gs.current_turn,
        general.name, general.model, duration, success,
    )

    if not success:
        log.warning("   ⚠️  %s issued no commands this turn.", general.name)
        return

    # ── 4. Print reasoning ────────────────────────────────────────────────────
    narrator.print_reasoning(general.name, commands.reasoning)

    # ── 5. Log turn snapshot to DB ────────────────────────────────────────────
    db.log_turn(
        conn, gs.simulation_id, gs.current_turn,
        general.name, commands.reasoning, general.army_summary(),
    )

    # ── 6. Execute MOVE commands ──────────────────────────────────────────────
    if commands.move:
        print("\n   📍 Movement orders:")
    for mv in commands.move:
        result = execute_move(gs, general, mv.dict())
        narrator.print_action_result(result)
        db.log_action(conn, gs.simulation_id, gs.current_turn,
                      general.name, "move", mv.dict(), result)

    # ── 7. Execute BUILD commands ─────────────────────────────────────────────
    if commands.build:
        print("\n   🔨 Construction orders:")
    for bld in commands.build:
        result = execute_build(gs, general, bld.dict())
        narrator.print_action_result(result)
        db.log_action(conn, gs.simulation_id, gs.current_turn,
                      general.name, "build", bld.dict(), result)

    # ── 8. Execute ATTACK commands ────────────────────────────────────────────
    if commands.attack:
        print("\n   ⚔️  Attack orders:")
    for atk in commands.attack:
        result = execute_attack(gs, general, atk.dict(), enemy_general)
        narrator.print_action_result(result)
        db.log_action(conn, gs.simulation_id, gs.current_turn,
                      general.name, "attack", atk.dict(), result)


# ─── Full turn (both generals) ────────────────────────────────────────────────

def run_turn(
    gs: GameState,
    agents: List[LLMAgent],
    conn,
) -> None:
    """
    Run one complete game turn for both generals.
    General order alternates so neither always goes first.
    """
    gs.current_turn += 1
    narrator.print_turn_header(gs.current_turn, gs.max_turns)

    # Alternate which general acts first each turn
    if gs.current_turn % 2 == 1:
        order = [0, 1]
    else:
        order = [1, 0]

    for idx in order:
        general = gs.generals[idx]
        enemy   = gs.generals[1 - idx]
        agent   = agents[idx]

        run_general_turn(gs, general, enemy, agent, conn)

        # Check mid-turn elimination
        if enemy.is_defeated():
            log.info("\n   ☠️  %s has been ELIMINATED!", enemy.name)
            break

    # ── End-of-turn army status ───────────────────────────────────────────────
    print("\n📊 End-of-Turn Status:")
    for g in gs.generals:
        narrator.print_army_status(g)

    print()
