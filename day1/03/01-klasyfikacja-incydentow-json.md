# Ćwiczenie 1.3A – Klasyfikacja incydentów ze strukturalnym wynikiem (JSON)


## Cel
- Zmusić model do zwracania poprawnego JSON według schematu.
- Sklasyfikować serię zgłoszeń/alertów (kategoria, priorytet, zespół).
- Zmierzyć trafność względem „złotej” etykiety (ground truth).

## Dane – zapisz jako `tickets.jsonl`
```json
{"id": 1, "text": "Alert: disk usage 96% on /var/lib/docker on node k8s-w-04", "expected": {"category": "storage", "priority": "P2", "team": "platform"}}
{"id": 2, "text": "Users report login page returns 500 since 09:12, error rate 40%", "expected": {"category": "application", "priority": "P1", "team": "app"}}
{"id": 3, "text": "Certificate for api.example.com expires in 6 days", "expected": {"category": "security", "priority": "P3", "team": "platform"}}
{"id": 4, "text": "Replication lag on db-replica-02 is 45 minutes and growing", "expected": {"category": "database", "priority": "P2", "team": "dba"}}
{"id": 5, "text": "Can you add my colleague to the grafana-viewers group?", "expected": {"category": "access_request", "priority": "P4", "team": "servicedesk"}}
{"id": 6, "text": "BGP session to ISP-B down, traffic failed over to ISP-A, latency +30ms", "expected": {"category": "network", "priority": "P2", "team": "network"}}
{"id": 7, "text": "Multiple failed SSH logins from 185.22.x.x to bastion-01, 400 attempts in 5 min", "expected": {"category": "security", "priority": "P2", "team": "security"}}
{"id": 8, "text": "Checkout service pods in CrashLoopBackOff after deploy v2.14.0", "expected": {"category": "application", "priority": "P1", "team": "app"}}
{"id": 9, "text": "Nightly backup job for postgres-prod finished with warnings: 2 tables skipped", "expected": {"category": "database", "priority": "P2", "team": "dba"}}
{"id": 10, "text": "Please document how to rotate the Kafka TLS keys", "expected": {"category": "documentation", "priority": "P4", "team": "platform"}}
```


## Krok 1 – Ollama z `format` (JSON Schema)
```python
# classify.py
import json, os, requests, sys

SCHEMA = {
  "type": "object",
  "properties": {
    "category": {"type": "string", "enum": ["storage","application","security","database","network","access_request","documentation","other"]},
    "priority": {"type": "string", "enum": ["P1","P2","P3","P4"]},
    "team": {"type": "string", "enum": ["platform","app","dba","network","security","servicedesk"]},
    "reason": {"type": "string"}
  },
  "required": ["category","priority","team","reason"],
  "additionalProperties": False
}
SYSTEM = """Klasyfikujesz zgłoszenia IT. Priorytety:
P1 = awaria dotykająca klientów teraz; P2 = poważne ryzyko lub degradacja; P3 = zaplanowane ryzyko (dni); P4 = prośba/informacja.
Zwracaj tylko JSON zgodny ze schematem."""

def ollama(text):
    r = requests.post("http://localhost:11434/api/chat", json={
        "model": os.getenv("OLLAMA_MODEL", "llama3.2"), "stream": False, "format": SCHEMA,
        "options": {"temperature": 0},
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}]})
    return json.loads(r.json()["message"]["content"])

if __name__ == "__main__":
    for line in open("tickets.jsonl", encoding="utf-8"):
        t = json.loads(line)
        print(t["id"], ollama(t["text"]))
```

## Krok 2 – Claude ze strukturalnym wynikiem (structured outputs)
Schemat JSON przekazujemy w `output_config` – API zwraca wtedy JSON zgodny ze schematem.
```python
# classify_claude.py
import json, os, anthropic
from classify import SCHEMA, SYSTEM
client = anthropic.Anthropic()

def claude(text):
    msg = client.messages.create(
        model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=1024, system=SYSTEM,
        output_config={"format": {"type": "json_schema", "schema": SCHEMA}},   # structured outputs
        messages=[{"role": "user", "content": text}])
    return json.loads(next(b.text for b in msg.content if b.type == "text"))
```



## Krok 3 – Pomiar trafności
```python
# evaluate.py
import json
from classify import ollama
from classify_claude import claude
for name, fn in [("ollama", ollama), ("claude", claude)]:
    ok = {"category": 0, "priority": 0, "team": 0}; n = 0
    for line in open("tickets.jsonl", encoding="utf-8"):
        t = json.loads(line); n += 1
        res = fn(t["text"])
        for k in ok: ok[k] += res[k] == t["expected"][k]
    print(name, {k: f"{v}/{n}" for k, v in ok.items()})
```



- Gdzie modele się nie zgadzają z etykietą? Czy etykieta była na pewno dobra?
- Dlaczego `enum` w schemacie jest ważny?
- Co zrobić, gdy model nie jest pewny klasyfikacji?


