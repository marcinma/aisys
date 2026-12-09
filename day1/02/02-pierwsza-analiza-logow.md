# Ćwiczenie 1.2B – Pierwsza analiza logów z LLM



## Dane – zapisz jako `incident.log`
```
2026-12-08T02:10:01Z host=web-01 nginx: upstream timed out (110: Connection timed out) while reading response header from upstream, upstream: "http://10.0.2.15:8080/api/cart"
2026-12-08T02:10:02Z host=web-02 nginx: upstream timed out (110) upstream: "http://10.0.2.15:8080/api/cart"
2026-12-08T02:10:03Z host=app-03 java: INFO  CartController - GET /api/cart user=4411 took 29880ms
2026-12-08T02:10:05Z host=app-03 java: WARN  HikariPool-1 - Thread starvation or clock leap detected (housekeeper delta=1m2s)
2026-12-08T02:10:07Z host=app-03 java: ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms
2026-12-08T02:10:09Z host=db-01 postgres[1201]: LOG:  checkpoints are occurring too frequently (9 seconds apart)
2026-12-08T02:10:10Z host=db-01 postgres[1201]: HINT:  Consider increasing the configuration parameter "max_wal_size".
2026-12-08T02:10:15Z host=db-01 kernel: sdb: I/O error, dev sdb, sector 88123344 op 0x1:(WRITE)
2026-12-08T02:10:16Z host=db-01 postgres[1201]: PANIC:  could not fsync file "base/16384/2619": Input/output error
2026-12-08T02:10:17Z host=db-01 systemd: postgresql.service: Main process exited, code=killed, status=6/ABRT
2026-12-08T02:10:20Z host=app-03 java: ERROR CartRepository - org.postgresql.util.PSQLException: Connection to db-01:5432 refused
2026-12-08T02:10:21Z host=monitor alertmanager: FIRING HighErrorRate service=cart value=37%
2026-12-08T02:10:30Z host=web-01 nginx: 10.0.9.1 - - "GET /health HTTP/1.1" 200 2
2026-12-08T02:10:31Z host=web-02 nginx: 10.0.9.1 - - "GET /health HTTP/1.1" 200 2
```

`cp incident.log incident_big.log`
Do testu skali dodaj szum: `python -c "[print(f'2026-12-08T02:1{i%10}:00Z host=web-0{i%3} nginx: \"GET /health HTTP/1.1\" 200 2') for i in range(3000)]" >> incident_big.log`

## Krok 1 – Streszczenie (10 min)
Prompt:
```
Jesteś inżynierem SRE na dyżurze. Przeanalizuj logi i odpowiedz:
1. Co się stało (max 3 zdania)?
2. Prawdopodobna przyczyna źródłowa (root cause) – oznacz jako HIPOTEZA.
3. Łańcuch zdarzeń w kolejności czasowej.
4. Które usługi są dotknięte?
5. 3 pierwsze kroki diagnostyczne (tylko polecenia do odczytu, bez zmian).
```
```bash
# Ollama
ollama run llama3.2 "$(cat prompt.txt) $(cat incident.log)"
# Claude Code
cat incident.log | claude -p "$(cat prompt.txt)"
```

## Krok 2 – Dużo szumu (10 min)
1. Wyślij `incident_big.log` w całości (Ollama z domyślnym kontekstem i Claude). `cat incident_big.log | ollama run llama3.2 "$(cat prompt.txt)"` 
2. Odfiltruj szum i wyślij ponownie:
```bash
grep -Ev '"GET /health' incident_big.log | grep -Ei 'error|warn|panic|fail|timed out|refused|firing' > filtered.log
wc -l incident_big.log filtered.log
```
Porównaj: czy model znalazł właściwą przyczynę? Ile tokenów zużyto?

## Krok 3 – Ocena jakości
Oceń model, zapisz własną „wzorcową” odpowiedź: co było przyczyną, a co tylko objawem?


