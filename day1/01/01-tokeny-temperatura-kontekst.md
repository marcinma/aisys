# Ćwiczenie 1.1A – Tokeny, temperatura i okno kontekstu


## Wymagania
```bash
# Ollama
ollama --version
ollama pull llama3.2          # mały model, działa na laptopie
ollama pull qwen2.5:7b        # opcjonalnie, mocniejszy model

# Python
python3 -m venv .venv
source .venv/bin/activate
python -m pip install requests anthropic


export ANTHROPIC_API_KEY=...  
claude --version              
```


## Krok 1 – Ile kosztuje log? (tokeny)
Zapisz poniższy fragment jako `sample.log`:
```
2026-12-08T10:01:12Z nginx[2211]: 10.0.4.17 - - "GET /api/orders HTTP/1.1" 502 157 "-" "curl/8.4"
2026-12-08T10:01:13Z app[4410]: ERROR OrderService: Connection refused (db-primary:5432)
2026-12-08T10:01:14Z app[4410]: WARN  HikariPool-1 - Connection is not available, request timed out after 30000ms
2026-12-08T10:01:20Z kernel: [88123.551] Out of memory: Killed process 4410 (java) total-vm:8123456kB
```
**Ollama** – odpowiedź z API zawiera liczbę tokenów wejścia (`prompt_eval_count`) i wyjścia (`eval_count`):
```python
# tokens_ollama.py
import requests, pathlib
text = pathlib.Path("sample.log").read_text()
r = requests.post("http://localhost:11434/api/generate",
                  json={"model": "llama3.2", "prompt": text + "\n\nPodsumuj w 1 zdaniu.", "stream": False}).json()
print("tokeny wejścia:", r["prompt_eval_count"], "| tokeny wyjścia:", r["eval_count"])
print(r["response"])
```


**Claude (API)** – użyj endpointu do liczenia tokenów:
```python
# tokens_claude.py
import anthropic, pathlib, os
client = anthropic.Anthropic()
model = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
text = pathlib.Path("sample.log").read_text()
count = client.messages.count_tokens(model=model, messages=[{"role": "user", "content": text}])
print("tokeny wejścia (Claude):", count.input_tokens)
```
**Claude Code:** 

`cat sample.log | claude -p "Podsumuj ten log w 1 zdaniu"` 

`claude /cost` 



## Krok 2 – Temperatura
Uruchom 3 razy to samo zapytanie z `temperature = 0` i 3 razy z `temperature = 1.2`:
```python
# temperature.py
import requests
prompt = "Zaproponuj nazwę hosta dla serwera bazy danych w środowisku produkcyjnym. Podaj tylko nazwę."
for t in (0, 1.2):
    for i in range(3):
        r = requests.post("http://localhost:11434/api/generate",
            json={"model": "llama3.2", "prompt": prompt, "stream": False,
                  "options": {"temperature": t, "seed": i}}).json()
        print(t, "->", r["response"].strip())
```
**Claude:** aktualne modele Claude (oraz wszystkie modele od wersji API 2026-10-21) **nie przyjmują** parametrów `temperature`, `top_p` i `top_k` – zapytanie z nimi kończy się błędem. Uruchom to samo zapytanie 3 razy **bez** `temperature` i porównaj odpowiedzi:
```python
# temperature_claude.py
import anthropic, os
c = anthropic.Anthropic(); model = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
for i in range(3):
    m = c.messages.create(model=model, max_tokens=1024, messages=[{"role": "user",
        "content": "Zaproponuj nazwę hosta dla serwera bazy danych w środowisku produkcyjnym. Podaj tylko nazwę."}])
    print(i, "->", next(b.text for b in m.content if b.type == "text").strip())
```
**Pytanie dodatkowe:** skoro w Claude nie ma `temperature`, jak uzyskać powtarzalność (np. przy klasyfikacji) albo różnorodność (np. przy burzy mózgów)?


