# ⚔️ LLM Strategy Arena

A turn-based military strategy simulation where **two LLM agents** act as generals
commanding armies on a 10×10 mixed-terrain battlefield.

---

## Project Structure

```
llm_strategy_arena/
├── main.py            ← Entry point; starts the simulation
├── game_state.py      ← Central mutable state (generals, grid, turn counter)
├── turn_manager.py    ← Orchestrates each turn for both generals
├── battle_engine.py   ← Resolves combat & validates move/build/attack commands
├── llm_agent.py       ← Groq API calls + Pydantic command validation
├── prompts.py         ← System and user prompt templates
├── logger.py          ← Emoji-rich terminal logging helpers
├── units.py           ← Unit dataclasses and stat constants
├── database.py        ← SQLite persistence (arena.db)
├── map_generator.py   ← Random mixed-terrain 10×10 grid generation
└── requirements.txt
```

---

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run in MOCK mode (no API key needed)

```bash
python main.py
```

Mock mode uses a deterministic fallback agent so you can test the full
simulation loop without a Groq account.

### 3. Run with a real Groq API key

```bash
export GROQ_API_KEY=your_key_here
python main.py
```

Or pass the key directly:

```bash
python main.py --key your_key_here
```

### 4. Optional flags

| Flag | Default | Description |
|------|---------|-------------|
| `--seed` | 42 | Map generation seed |
| `--turns` | 10 | Number of turns to simulate |
| `--key` | env | Groq API key |
| `--debug` | off | Verbose logging |

---

## How It Works

### Terrain System
Each of the 100 tiles on the 10×10 map contains a **weighted mix** of four terrain types
(plains, forest, mountain, river). Combat modifiers are computed as a **weighted average**
across the tile's composition:

```
effective_attack  = unit_count × unit_attack  × (1 + weighted_attack_modifier)
effective_defense = unit_count × unit_defense × (1 + weighted_defense_modifier)
```

### Budget System
Each general starts with **500,000 points**. The starting army costs ~50,000, leaving
450,000 for in-game construction.

| Unit | Cost |
|------|------|
| Infantry | 100 |
| Archers | 150 |
| Cavalry | 300 |
| Catapult | 1,000 |
| Fort | 5,000 |

### LLM Command Format
Each turn the LLM receives a battlefield report and must respond with valid JSON:

```json
{
  "reasoning": "Enemy archers are exposed – flank with cavalry.",
  "move":   [{"unit": "cavalry", "to": [5, 4]}],
  "build":  [{"structure": "fort", "location": [3, 3]}],
  "attack": [{"target": "enemy_archers"}]
}
```

If the JSON is invalid, the engine retries once. If the second attempt also fails,
the general's turn is skipped.

### Database
All turn data is persisted to **arena.db** (SQLite). Tables:

- `simulation_runs` – one row per game
- `turn_logs` – reasoning and army snapshot per general per turn
- `actions` – every move/build/attack command and its result
- `llm_usage` – API call duration and success flag

---

## Victory Conditions

- A general **wins immediately** if the enemy army is fully eliminated.
- If both armies survive all turns, the general with **higher total strength**
  (sum of count × attack across all units) wins.

---

## Customising Generals

Edit the constants near the top of `main.py`:

```python
GENERAL_A_NAME  = "Atlas"
GENERAL_A_MODEL = "llama3-8b-8192"

GENERAL_B_NAME  = "Orion"
GENERAL_B_MODEL = "mixtral-8x7b-32768"
```

Any Groq-hosted model can be substituted.
