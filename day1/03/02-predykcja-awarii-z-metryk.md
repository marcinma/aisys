# Ćwiczenie 1.3B – Predykcja awarii: metryki + statystyka + LLM



## Cel
- Zrozumieć podział ról: **liczenie** robi kod (statystyka), **interpretację i opis** robi LLM.
- Przewidzieć zapełnienie dysku na podstawie trendu.
- Wykryć anomalię i poprosić LLM o wyjaśnienie oraz rekomendację.

## Dane – wygeneruj `metrics.csv`
```python
# gen_metrics.py
import csv, random, datetime as dt
start = dt.datetime(2026, 11, 1)
with open("metrics.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["timestamp", "host", "disk_used_pct", "latency_ms", "error_rate"])
    for h in range(24 * 30):
        t = start + dt.timedelta(hours=h)
        disk = 55 + h * 0.045 + random.uniform(-0.5, 0.5)          # rośnie ok. 1%/dzień
        lat = random.gauss(120, 10) + (180 if 600 <= h <= 606 else 0)  # skok opóźnień
        err = max(0, random.gauss(0.5, 0.2)) + (6 if 600 <= h <= 606 else 0)
        w.writerow([t.isoformat(), "db-01", round(disk, 2), round(lat, 1), round(err, 2)])
```


## Krok 1 – Prognoza w kodzie
```python
# forecast.py
import csv, statistics, datetime as dt, json
rows = list(csv.DictReader(open("metrics.csv")))
xs = list(range(len(rows))); ys = [float(r["disk_used_pct"]) for r in rows]
slope, intercept = statistics.linear_regression(xs, ys)          # Python 3.10+
hours_to_90 = (90 - ys[-1]) / slope if slope > 0 else None
lat = [float(r["latency_ms"]) for r in rows]
mu, sd = statistics.mean(lat), statistics.stdev(lat)
anomalies = [r for r in rows if abs(float(r["latency_ms"]) - mu) > 3 * sd]
facts = {
  "host": "db-01",
  "disk_now_pct": ys[-1], "growth_pct_per_day": round(slope * 24, 2),
  "eta_90pct": (dt.datetime.fromisoformat(rows[-1]["timestamp"]) + dt.timedelta(hours=hours_to_90)).isoformat() if hours_to_90 else None,
  "latency_mean_ms": round(mu, 1), "latency_anomalies": [(a["timestamp"], a["latency_ms"], a["error_rate"]) for a in anomalies]
}
json.dump(facts, open("facts.json", "w"), indent=2); print(json.dumps(facts, indent=2))
```

## Krok 2 – LLM interpretuje fakty
Prompt:
```
Jesteś SRE. Poniżej FAKTY policzone przez system monitoringu (nie licz ich ponownie, nie zmieniaj liczb).
1. Oceń ryzyko (NISKIE/ŚREDNIE/WYSOKIE) dla dysku i dla opóźnień.
2. Napisz krótką notatkę dla zespołu (max 8 zdań) po polsku.
3. Zaproponuj 3 działania zapobiegawcze z terminem.
4. Jakich dodatkowych danych potrzebujesz, aby potwierdzić przyczynę skoku opóźnień?
FAKTY:
<wklej facts.json>
```
```bash
ollama run qwen2.5:7b "$(cat prompt.txt) $(cat facts.json)"
claude -p "$(cat prompt.txt) $(cat facts.json)"
```

## Krok 3 – Test kontrolny: LLM liczy sam
Wyślij modelom **surowe** `metrics.csv` (pierwsze i ostatnie 50 linii) i zapytaj: „Kiedy dysk osiągnie 90%?”.
Porównaj z wynikiem z kroku 1. Który model policzył dobrze? Czy LLM to dobre narzędzie do obliczeń na dużych danych?


