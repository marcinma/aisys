# SOP-API-01: API zwraca 502 Bad Gateway

**Zakres:** usługa `api` (FastAPI za nginx) w środowiskach TEST, STAGE i PROD.
**Właściciel:** zespół Platform. **Przegląd:** co 6 miesięcy.

## Objawy
- nginx zwraca `502 Bad Gateway` dla `/api/*`,
- w logu nginx: `connect() failed (111: Connection refused) while connecting to upstream`.

## Kroki (5)
1. **Sprawdź, czy proces api działa:** `systemctl status api` lub `kubectl -n app get pods -l app=api`.
   Jeśli pod jest w `CrashLoopBackOff` – przejdź do kroku 2, nie restartuj od razu.
2. **Sprawdź logi api z ostatnich 15 minut:** `journalctl -u api --since "-15 min"` lub `kubectl -n app logs deploy/api --since=15m`.
   Szukaj: `ERROR`, `connection refused`, `Traceback`.
3. **Sprawdź zależności:** Redis (`redis-cli -h redis ping` → `PONG`) i bazę (`pg_isready -h db`).
   Jeśli zależność nie działa – napraw ją najpierw (restart api nic nie da).
4. **Zrestartuj api** (dopiero gdy zależności działają):
   `systemctl restart api` lub `kubectl -n app rollout restart deploy/api`.
   Na PROD: **wymaga zgody kierownika dyżuru** i wpisu w tickecie.
5. **Zweryfikuj:** `curl -fsS https://<host>/api/health` zwraca 200, błędy 502 w nginx ustały, alert się wyłączył.
   Jeśli 502 wraca w ciągu 10 minut – eskaluj do zespołu Platform (#ops-platform).

## Po incydencie
Zapisz przyczynę i godziny w tickecie; jeśli przyczyną była zależność, dodaj alert na tę zależność.
