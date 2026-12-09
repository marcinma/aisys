# Szybki start – projekt 09_Agno (5 minut)

Zespół agentów Agno: **lider** (tryb `route`) wybiera jednego specjalistę – `sop_agent` (procedury) lub `log_agent` (logi).

## Wymagania
- Python **3.10+** (`python --version`)
- **Ollama** z modelem obsługującym narzędzia (tools), np. `qwen2.5:7b` – albo klucz **Claude API**



## Uruchomienie
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run_example.py                                   # 4 pytania przykładowe + wynik routingu
python run_example.py "Co się stało z task 9c1e?"       # własne pytanie
AGNO_DEBUG=true python run_example.py "API zwraca 502"  # pełne prompty i wywołania narzędzi
```


# Zadanie

1. Zaproponuj zbiór agentów dla swojego projektu, jakie miałyby cechy i narzędzia?
2. Jak minimalizowałbyś ryzyko przerostu nadprodukcji kodu?
3. Co delegowałbyś do agentów i kiedy?
