

## Serwisy

| Usługa | Rola | Adres |
|---|---|---|
| `demo-app` | Przykładowa aplikacja. Daje logi JSON i metryki | http://localhost:8000 |
| `loadgen` | Generuje ruch do `demo-app` | – |
| `jboss` | WildFly (wersja community JBoss EAP) do ćwiczeń z agentem | http://localhost:8081 |
| `otel-collector` | Czyta plik logów i wysyła go do Loki przez OTLP | 4317 / 4318 |
| `loki` | Przechowuje logi | http://localhost:3100 |
| `prometheus` | Metryki i reguły alertów | http://localhost:9090 |
| `alertmanager` | Grupuje alerty i wysyła webhook | http://localhost:9093 |
| `alert-receiver` | Klasyfikacja alertu, runbook, e-mail, audyt (moduł 05) | http://localhost:5001 |
| `grafana` | Dashboard „Demo app – AI Ops lab” (login admin/admin) | http://localhost:3000 |
| `mailpit` | Testowy serwer poczty. Maile widać w przeglądarce | http://localhost:8025 |
| `ollama` | Lokalny model LLM (profil `llm`, opcja) | http://localhost:11434 |

```
demo-app ──plik logów──► otel-collector ──OTLP──► Loki ──► Grafana
    │                                                        ▲
    └──/metrics──► Prometheus ──alert──► Alertmanager        │
                       │                     │               │
                       └─────────────────────┼───────────────┘
                                             ▼
                                      alert-receiver ──► Mailpit (e-mail)
                                             │
                                      (opcja) Ollama / LLM
```



## Start


```bash
ollama pull qwen2.5:7b
docker compose --profile llm up -d


curl -sG http://localhost:3100/loki/api/v1/query_range \
  --data-urlencode 'query={service_name="demo-app"}' \
  --data-urlencode 'since=15m' \
  --data-urlencode 'limit=5000' \
  --data-urlencode 'direction=forward' \
| jq -r '[.data.result[].values[]] | sort_by(.[0]) | .[][1]' > incident.log

export LLM_BASE_URL=http://localhost:11434/v1
export LLM_MODEL=qwen3:4b-instruct
python analyze_logs.py incident.log --runbooks known-errors.md --json-out wynik.json

```

## Alerts

Make ollama listen on all ports

```sh
sudo systemctl edit ollama
# add:
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
# then:
sudo systemctl restart ollama
```

```sh
docker compose exec loadgen python loadgen.py --mode errors --seconds 180
# wait 1-2 min
# stop
#  go http://localhost:8025/
```

Ustaw `LLM_BASE_URL=http://127.0.0.1:11434/v1` w `.env`, uruchom `docker compose --profile llm up -d` i powtórz scenariusz A. W mailu pojawi się sekcja `AI summary (check against evidence!)`.



## Sprzątanie

```bash
docker compose --profile llm down -v     
rm incident.log
rm wynik.json
```

