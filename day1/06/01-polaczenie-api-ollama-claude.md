# Ćwiczenie 1.6A – Połączenie z API: Ollama i Claude z jednego kodu



## Wymagania
```bash
pip install requests anthropic openai
ollama pull llama3.2
export ANTHROPIC_API_KEY=...        # lub plik .env (NIE commitować!)
```


## Krok 1 – curl
```bash
# Ollama
curl -s http://localhost:11434/api/chat -d '{
  "model": "llama3.2", "stream": false,
  "messages": [{"role": "user", "content": "Wyjaśnij w 1 zdaniu, co robi polecenie df -h"}]
}'

# Claude
curl -s https://api.anthropic.com/v1/messages \
  -H "x-api-key: $ANTHROPIC_API_KEY" -H "anthropic-version: 2023-06-01" -H "content-type: application/json" \
  -d '{"model": "claude-sonnet-5-5", "max_tokens": 200,
       "messages": [{"role": "user", "content": "Wyjaśnij w 1 zdaniu, co robi polecenie df -h"}]}'
```
Porównaj strukturę odpowiedzi

## Krok 2 – Wspólny klient
```python
# llm_client.py
import os, time, requests, anthropic
from dataclasses import dataclass

@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    latency_s: float

class OllamaClient:
    def __init__(self, model=None, url=None):
        self.model = model or os.getenv("OLLAMA_MODEL", "llama3.2")
        self.url = url or os.getenv("OLLAMA_URL", "http://localhost:11434")
    def ask(self, prompt, system=None, temperature=0.2):
        msgs = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        t = time.time()
        r = requests.post(f"{self.url}/api/chat", json={"model": self.model, "messages": msgs, "stream": False,
                          "options": {"temperature": temperature}}, timeout=120)
        r.raise_for_status(); j = r.json()
        return LLMResult(j["message"]["content"], "ollama", self.model, j.get("prompt_eval_count", 0), j.get("eval_count", 0), time.time() - t)

class ClaudeClient:
    def __init__(self, model=None):
        self.model = model or os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")
        self.client = anthropic.Anthropic()          # czyta ANTHROPIC_API_KEY ze środowiska
    def ask(self, prompt, system=None, temperature=None):
        # temperature przyjmujemy dla wspólnego interfejsu, ale NIE wysyłamy:
        # nowe modele Claude (i API od 2026-10-21) nie obsługują temperature/top_p/top_k
        t = time.time()
        kw = {"system": system} if system else {}
        m = self.client.messages.create(model=self.model, max_tokens=1024,
                                        messages=[{"role": "user", "content": prompt}], **kw)
        text = next((b.text for b in m.content if b.type == "text"), "")   # pomijamy np. bloki thinking
        return LLMResult(text, "claude", self.model, m.usage.input_tokens, m.usage.output_tokens, time.time() - t)

def get_client(provider: str):
    return {"ollama": OllamaClient, "claude": ClaudeClient}[provider]()

if __name__ == "__main__":
    q = "Podaj 3 najczęstsze przyczyny błędu 'Too many open files' w Linux. Krótko."
    for p in ("ollama", "claude"):
        r = get_client(p).ask(q, system="Odpowiadaj po polsku, zwięźle.")
        print(f"--- {r.provider} {r.model} | in={r.input_tokens} out={r.output_tokens} | {r.latency_s:.1f}s\n{r.text}\n")
```



- Dlaczego warto mieć warstwę abstrakcji nad dostawcą (zmiana modelu, fallback, testy)?


