"""Przykład uruchomienia zespołu.

  python run_example.py                  # 4 pytania przykładowe
  python run_example.py "Twoje pytanie"  # własne pytanie
"""
import os
import sys
import time

from team import build_team, run_routed

EXAMPLES = [
    ("API zwraca 502 – co mam zrobić krok po kroku?", "sop_agent"),
    ("Co się działo w logach api 7 września około 09:14?", "log_agent"),
    ("Dlaczego zadanie 9c1e w stt-worker zakończyło się błędem?", "log_agent"),
    ("Jak dodać nowy model do Ollamy na serwerze GPU?", "sop_agent"),
]


def ask(team, question: str, expected: str | None = None) -> tuple[bool, bool]:
    """Zwraca (routing poprawny, użyto fallbacku)."""
    print("=" * 80)
    print("PYTANIE:", question)
    t = time.time()
    result = run_routed(team, question)
    ok = expected in result.members if expected else None
    mark = "" if expected is None else ("  ✅ zgodnie z oczekiwaniem" if ok else f"  ❌ oczekiwano: {expected}")
    how = "  (fallback: model zapisał wywołanie narzędzia jako tekst)" if result.fallback else ""
    print(f"LIDER WYBRAŁ: {', '.join(result.members) or 'nikogo (odpowiedział sam)'}{mark}{how}   [{time.time() - t:.1f}s]")
    print("-" * 80)
    print(result.content)
    return bool(ok), result.fallback


def main():
    print(f"Dostawca modelu: {os.getenv('MODEL_PROVIDER', 'ollama')}")
    team = build_team()
    if len(sys.argv) > 1:
        ask(team, " ".join(sys.argv[1:]))
        return
    results = [ask(team, q, exp) for q, exp in EXAMPLES]
    print("=" * 80)
    print(f"Routing poprawny: {sum(ok for ok, _ in results)}/{len(results)}"
          f"   (w tym przez fallback: {sum(fb for _, fb in results)})")


if __name__ == "__main__":
    main()
