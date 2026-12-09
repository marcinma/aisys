"""Narzędzia agentów – tylko ODCZYT, tylko z katalogu knowledge/."""
import pathlib
import re

BASE = pathlib.Path(__file__).parent / "knowledge"
SOP_DIR = (BASE / "sop").resolve()
LOG_DIR = (BASE / "logs").resolve()
MAX_CHARS = 8000          # limit, aby nie przepełnić kontekstu modelu


def _safe(directory: pathlib.Path, name: str) -> pathlib.Path:
    """Blokuje ścieżki poza katalogiem (np. ../../etc/passwd)."""
    path = (directory / name).resolve()
    if directory not in path.parents:
        raise ValueError(f"niedozwolona ścieżka: {name}")
    if not path.is_file():
        raise FileNotFoundError(f"brak pliku: {name}")
    return path


def list_sops() -> str:
    """Zwraca listę procedur SOP: nazwa pliku i tytuł (pierwsza linia)."""
    rows = []
    for f in sorted(SOP_DIR.glob("*.md")):
        title = f.read_text(encoding="utf-8").splitlines()[0].lstrip("# ").strip()
        rows.append(f"{f.name}: {title}")
    return "\n".join(rows) or "brak procedur"


def read_sop(name: str) -> str:
    """Zwraca pełną treść procedury SOP.

    Args:
        name: nazwa pliku z list_sops, np. restart-api.md
    """
    try:
        return _safe(SOP_DIR, name).read_text(encoding="utf-8")[:MAX_CHARS]
    except Exception as e:
        return f"ERROR: {e}"


def list_logs() -> str:
    """Zwraca listę plików logów z rozmiarem (liczba linii)."""
    rows = [f"{f.name} ({len(f.read_text(encoding='utf-8').splitlines())} linii)" for f in sorted(LOG_DIR.glob("*.log"))]
    return "\n".join(rows) or "brak logów"


def grep_log(file: str, pattern: str, max_lines: int = 50) -> str:
    """Zwraca linie logu pasujące do wyrażenia regularnego (bez rozróżniania wielkości liter).

    Args:
        file: nazwa pliku z list_logs, np. api-2026-09-07.log
        pattern: wyrażenie regularne, np. "ERROR|FAILURE", "9c1e", "09:1[45]"
        max_lines: maksymalna liczba zwróconych linii
    """
    try:
        rx = re.compile(pattern, re.I)
        lines = [l for l in _safe(LOG_DIR, file).read_text(encoding="utf-8").splitlines() if rx.search(l)]
        return "\n".join(lines[: min(max_lines, 200)]) or "brak dopasowań"
    except Exception as e:
        return f"ERROR: {e}"


def tail_log(file: str, n: int = 20) -> str:
    """Zwraca ostatnie n linii logu.

    Args:
        file: nazwa pliku z list_logs
        n: liczba linii (max 200)
    """
    try:
        return "\n".join(_safe(LOG_DIR, file).read_text(encoding="utf-8").splitlines()[-min(n, 200):])
    except Exception as e:
        return f"ERROR: {e}"


# Rejestr: nazwa z agents.yaml -> funkcja
TOOLS = {f.__name__: f for f in (list_sops, read_sop, list_logs, grep_log, tail_log)}
