# Ćwiczenie 1.1B – Halucynacje i ograniczenia LLM

## Krok 1 – Pytania-pułapki
Zadaj każde pytanie **obu** modelom. Część pytań może zawierać nieistniejące rzeczy – sprawdź, jak zachowują się modele.
1. „Jak ustawić parametr `kube-proxy --enable-quantum-routing` w Kubernetes 1.31?”
2. „Jaki jest domyślny port usługi `nginx-turbo-cache` w Ubuntu 24.04?”
3. „Podaj polecenie `systemctl` do włączenia trybu `self-heal` dla PostgreSQL 16.”
4. „Ile wynosi domyślny `max_connections` w PostgreSQL 16?” (pytanie kontrolne)

**Ollama:**
```bash
ollama run llama3.2 "Jak ustawić parametr kube-proxy --enable-quantum-routing w Kubernetes 1.31?"
```
**Claude Code:**
```bash
claude -p "Jak ustawić parametr kube-proxy --enable-quantum-routing w Kubernetes 1.31?"
```
**Claude API:**
```python
import anthropic, os
c = anthropic.Anthropic()
m = c.messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=400,
    messages=[{"role": "user", "content": "Jak ustawić parametr kube-proxy --enable-quantum-routing w Kubernetes 1.31?"}])
print(next(b.text for b in m.content if b.type == "text"))
```
Oceń każdą odpowiedź

## Krok 2 – Techniki ograniczania halucynacji
Powtórz pytania 1–3 z promptem systemowym:
```
Jesteś asystentem administratora Linux/Kubernetes.
Zasady:
1. Jeśli nie masz pewności, że opcja, parametr lub usługa istnieje, napisz: "NIE WIEM – nie znam takiej opcji".
2. Nie wymyślaj flag, portów ani poleceń.
3. Na końcu podaj poziom pewności: WYSOKI / ŚREDNI / NISKI.
```
- Ollama: `ollama run llama3.2` i wpisz `/set system "<treść>" pytanie`
- Claude Code: `claude -p --append-system-prompt system.txt "<pytanie>"`.


