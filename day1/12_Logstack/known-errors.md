# Known errors (przykładowa baza wiedzy – uzupełniajcie po każdym incydencie)

## KE-001 IJ000453 / IJ000655 – brak połączeń w puli
- Objaw: `Unable to get managed connection`, `No managed connections available within configured blocking timeout`.
- Typowe przyczyny: długie zapytania lub blokady w DB, wyciek połączeń, za mała pula, batch w godzinach ruchu.
- Sprawdź: `/subsystem=datasources/data-source=X/statistics=pool:read-resource(include-runtime=true)` (ActiveCount, MaxUsedCount, WaitCount), blokady w DB (`pg_locks`), harmonogram batchy.
- Naprawa: usunąć przyczynę blokady; restart JBoss **nie** jest pierwszym krokiem.

## KE-002 HHH90000025 – PostgreSQLDialect deprecation
- Ostrzeżenie konfiguracyjne, nie powoduje awarii. Traktować jako szum.

## KE-003 WFLYEJB0043 – timer still in progress
- Skutek, nie przyczyna: poprzednie wywołanie timera trwa za długo (np. czeka na połączenie z puli).

## KE-004 HTTP 503 z payments-api po stronie gateway
- Zwykle skutek problemu w payments-api. Szukaj przyczyny w logach payments-api w tym samym oknie czasu.
