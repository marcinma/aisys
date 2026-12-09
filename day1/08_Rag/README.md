```sh
python3 -m venv .venv
source .venv/bin/activate
pip install uv
touch rag.py
uv init .
uv add requests numpy
uv run rag.py
```

# Zadanie

zbuduj własną bazę więdzy dla narzędzi którymi na codzien się posługujesz

- Połączyć wyszukiwanie (retrieval) z generowaniem odpowiedzi (generation).
- Wymusić odpowiedzi tylko na podstawie kontekstu, z cytowaniem ID fragmentu.
- Obsłużyć przypadek „brak odpowiedzi w dokumentacji”.