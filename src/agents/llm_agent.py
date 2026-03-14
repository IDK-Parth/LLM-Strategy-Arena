"""
llm_agent.py - Handles all communication with the Groq LLM API.

Responsibilities:
  - Build and send prompts to Groq
  - Parse and validate JSON responses with Pydantic
  - Retry once on invalid JSON
  - Return validated command objects or None on failure
"""

import json
import logging
import time
from typing import Optional, List, Dict, Any

from pydantic import BaseModel, Field, validator

log = logging.getLogger("llm_agent")

# ─── Pydantic command models ──────────────────────────────────────────────────

class MoveCommand(BaseModel):
    unit: str
    to: List[int] = Field(..., min_items=2, max_items=2)

    @validator("unit")
    def unit_lower(cls, v):
        return v.lower()


class BuildCommand(BaseModel):
    structure: str
    location: List[int] = Field(..., min_items=2, max_items=2)

    @validator("structure")
    def structure_lower(cls, v):
        return v.lower()


class AttackCommand(BaseModel):
    target: str

    @validator("target")
    def target_lower(cls, v):
        return v.lower()


class GeneralCommands(BaseModel):
    """Top-level validated response from the LLM general."""
    reasoning: str = ""
    move:   List[MoveCommand]   = Field(default_factory=list)
    build:  List[BuildCommand]  = Field(default_factory=list)
    attack: List[AttackCommand] = Field(default_factory=list)


# ─── LLM caller ───────────────────────────────────────────────────────────────

class LLMAgent:
    """Wrapper around the Groq client for one general."""

    def __init__(self, general_name: str, model: str, api_key: str):
        self.general_name = general_name
        self.model = model

        # Lazy import so the rest of the code works even if groq isn't installed
        try:
            from groq import Groq
            self.client = Groq(api_key=api_key)
        except ImportError:
            log.warning("groq package not installed – falling back to mock agent.")
            self.client = None

        self._system_prompt: str = ""

    def set_system_prompt(self, prompt: str) -> None:
        self._system_prompt = prompt

    # ── Core call ─────────────────────────────────────────────────────────────

    def get_commands(
        self,
        user_prompt: str,
        retry: bool = True,
    ) -> Optional[GeneralCommands]:
        """
        Send the turn prompt to the LLM and return validated commands.

        Returns None if both attempts fail (turn is then skipped).
        """
        if self.client is None:
            return self._mock_commands()

        raw = self._call_api(user_prompt)
        if raw is None:
            return None

        commands = self._parse_commands(raw)
        if commands is None and retry:
            log.warning(
                "%s: First parse failed – retrying with hint.", self.general_name
            )
            time.sleep(1)
            raw2 = self._call_api(user_prompt + "\nRemember: reply ONLY with JSON.")
            if raw2:
                commands = self._parse_commands(raw2)

        if commands is None:
            log.error("%s: Both attempts failed – skipping turn.", self.general_name)

        return commands

    # ── API call ──────────────────────────────────────────────────────────────

    def _call_api(self, user_prompt: str) -> Optional[str]:
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self._system_prompt},
                    {"role": "user",   "content": user_prompt},
                ],
                temperature=0.7,
                max_tokens=512,
            )
            content = response.choices[0].message.content
            log.debug("%s raw response: %s", self.general_name, content[:200])
            return content
        except Exception as exc:
            log.error("%s API call failed: %s", self.general_name, exc)
            return None

    # ── Parsing ───────────────────────────────────────────────────────────────

    def _parse_commands(self, raw: str) -> Optional[GeneralCommands]:
        """Strip markdown fences if present, then parse JSON + validate."""
        # Remove ```json ... ``` wrappers that some models add
        text = raw.strip()
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.strip()

        try:
            data = json.loads(text)
            return GeneralCommands(**data)
        except (json.JSONDecodeError, Exception) as exc:
            log.warning("%s parse error: %s", self.general_name, exc)
            return None

    # ── Mock fallback (used when groq is not installed) ───────────────────────

    def _mock_commands(self) -> GeneralCommands:
        """
        Returns a deterministic set of sensible commands so the simulation
        can be tested without a live API key.
        """
        import random
        rng = random.Random(id(self) + int(time.time()))

        moves = []
        attacks = []

        # Random move for cavalry
        tx = rng.randint(0, 9)
        ty = rng.randint(0, 9)
        moves.append(MoveCommand(unit="cavalry", to=[tx, ty]))

        # Always try to attack infantry
        attacks.append(AttackCommand(target="enemy_infantry"))

        return GeneralCommands(
            reasoning="Advancing aggressively to seize terrain advantage.",
            move=moves,
            build=[],
            attack=attacks,
        )
