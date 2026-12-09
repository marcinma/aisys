"""Buduje agentów i lidera (Agno Team, tryb route) na podstawie agents.yaml."""
import json
import os
import pathlib
import re
from dataclasses import dataclass

import yaml
from agno.agent import Agent
from agno.team import Team, TeamMode

from tools import TOOLS

CONFIG = pathlib.Path(__file__).parent / "agents.yaml"


def get_model():
    """Model z ustawień: MODEL_PROVIDER=ollama (domyślnie) lub claude."""
    provider = os.getenv("MODEL_PROVIDER", "ollama").lower()
    if provider == "claude":
        from agno.models.anthropic import Claude
        # Bez temperature: nowe modele Claude nie obsługują temperature/top_p/top_k.
        return Claude(id=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=2048)
    from agno.models.ollama import Ollama
    return Ollama(
        id=os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
        host=os.getenv("OLLAMA_HOST", "http://localhost:11434"),
        options={"temperature": 0, "num_ctx": 8192},
    )


def load_config(path: pathlib.Path = CONFIG) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build_agent(agent_id: str, cfg: dict, debug: bool = False) -> Agent:
    unknown = [t for t in cfg.get("tools", []) if t not in TOOLS]
    if unknown:
        raise ValueError(f"{agent_id}: nieznane narzędzia w agents.yaml: {unknown}")
    return Agent(
        id=agent_id,                       # stały identyfikator – lider deleguje po nim
        name=cfg["name"],
        role=cfg["role"],                  # lider widzi role w <team_members>
        description=cfg.get("description"),
        instructions=cfg.get("instructions", []),
        tools=[TOOLS[t] for t in cfg.get("tools", [])],
        model=get_model(),
        markdown=True,
        debug_mode=debug,
    )


def members_summary(agents_cfg: dict) -> list[str]:
    """Skrót ról i instrukcji agentów dla lidera (Agno domyślnie pokazuje mu tylko role i opisy)."""
    lines = ["Członkowie zespołu i ich instrukcje (z agents.yaml):"]
    for agent_id, cfg in agents_cfg.items():
        lines.append(f"- {agent_id} ({cfg['name']}): {cfg['role']}")
        lines += [f"    * {i}" for i in cfg.get("instructions", [])]
    return ["\n".join(lines)]


def build_team(config_path: pathlib.Path = CONFIG) -> Team:
    cfg = load_config(config_path)
    debug = os.getenv("AGNO_DEBUG", "false").lower() == "true"
    members = [build_agent(agent_id, a, debug) for agent_id, a in cfg["agents"].items()]
    leader = cfg["leader"]
    return Team(
        name=leader["name"],
        role=leader["role"],
        mode=TeamMode.route,                       # lider wybiera JEDNEGO członka, jego odpowiedź wraca wprost
        model=get_model(),
        members=members,
        instructions=leader["instructions"]
        + (members_summary(cfg["agents"]) if leader.get("include_member_instructions", False) else []),
        determine_input_for_members=False,         # członek dostaje oryginalne pytanie użytkownika
        markdown=True,
        debug_mode=debug,
    )


# ---------------------------------------------------------------------------
# Uruchomienie z fallbackiem dla modeli, które zapisują wywołanie narzędzia jako TEKST
# ---------------------------------------------------------------------------
# Małe modele lokalne czasem nie zwracają pola tool_calls, tylko piszą w odpowiedzi np.:
#   delegate_task_to_member {"member_id": "sop_agent", "task": "..."}
# Agno traktuje to jako zwykłą odpowiedź lidera i nie uruchamia członka zespołu.
# Fallback: odczytujemy member_id z tekstu i uruchamiamy tego agenta sami.

@dataclass
class RoutedResult:
    content: str
    members: list[str]     # kto odpowiedział (pusta lista = lider odpowiedział sam)
    fallback: bool         # True = delegacja odczytana z tekstu, nie z tool_calls


def extract_delegation(text: str) -> str | None:
    """Zwraca member_id z delegacji zapisanej jako tekst (JSON w dowolnym miejscu odpowiedzi).

    Obsługuje m.in.:
      delegate_task_to_member {"member_id": "sop_agent", ...}
      {"name": "delegate_task_to_member", "arguments": {"member_id": "sop_agent"}}
      {"name": "...", "arguments": "{\"member_id\": \"sop_agent\"}"}   (argumenty jako napis JSON)
    """
    if not text:
        return None
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        for candidate in (obj, obj.get("arguments"), obj.get("parameters"), obj.get("args")):
            if isinstance(candidate, str):
                try:
                    candidate = json.loads(candidate)
                except ValueError:
                    continue
            if isinstance(candidate, dict) and isinstance(candidate.get("member_id"), str):
                return candidate["member_id"]
    return None


def find_member(team: Team, member_id: str):
    """Szuka członka po id, a potem po nazwie (bez rozróżniania wielkości liter, spacje = - lub _)."""
    norm = lambda s: re.sub(r"[\s_-]+", "-", (s or "").strip().lower())
    for member in team.members:
        if member_id == getattr(member, "id", None):
            return member
    for member in team.members:
        if norm(member_id) in (norm(getattr(member, "id", "")), norm(getattr(member, "name", ""))):
            return member
    return None


def run_routed(team: Team, question: str) -> RoutedResult:
    """Uruchamia zespół; jeśli lider zapisał delegację jako tekst – uruchamia wybranego członka."""
    response = team.run(question)
    members = [getattr(m, "agent_id", None) or getattr(m, "agent_name", "?") for m in (response.member_responses or [])]
    content = response.content if isinstance(response.content, str) else str(response.content or "")
    if members:                                   # normalna ścieżka Agno: prawdziwe tool_calls
        return RoutedResult(content, members, fallback=False)
    member_id = extract_delegation(content)
    member = find_member(team, member_id) if member_id else None
    if member is None:                            # lider naprawdę odpowiedział sam
        return RoutedResult(content, [], fallback=False)
    member_response = member.run(question)        # oryginalne pytanie, jak przy determine_input_for_members=False
    member_content = member_response.content if isinstance(member_response.content, str) else str(member_response.content or "")
    return RoutedResult(member_content, [member.id], fallback=True)
