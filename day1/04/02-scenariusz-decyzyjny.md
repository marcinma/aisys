# Ćwiczenie 1.4B – Scenariusz decyzyjny: LLM jako doradca dyżurnego


## Scenariusz
> Jest 03:40. Alert: `DiskFull 95% /var/lib/postgresql on db-prod-01`. Baza obsługuje sklep internetowy.
> Rośnie 1% na 10 minut. Replika `db-prod-02` działa, opóźnienie replikacji 2 s.
> Na dysku: `pg_wal` = 180 GB (normalnie 10 GB). Slot replikacji `analytics_slot` jest nieaktywny od 3 dni.

Zapisz to jako `scenariusz.txt`. Prowadzący ujawnia kolejne informacje w etapach.



## Prompt systemowy – „doradca decyzji”
```
Jesteś doradcą inżyniera dyżurnego. NIE wykonujesz poleceń.
Na każdym etapie:
1. Podsumuj sytuację w 2 zdaniach.
2. Podaj 2–4 OPCJE działania. Dla każdej: korzyść, ryzyko, czy odwracalna (TAK/NIE), czas.
3. Wskaż rekomendację i uzasadnienie.
4. Podaj, jakie informacje zmieniłyby Twoją rekomendację.
5. Każde polecenie zmieniające system oznacz: [ZMIANA – WYMAGA ZATWIERDZENIA].
Nigdy nie proponuj ręcznego usuwania plików z pg_wal.
```
**Ollama (rozmowa interaktywna):**
```bash
ollama run qwen2.5:7b
>>> /set system "<prompt powyżej>"
>>> <treść scenariusza>
```
**Claude Code (rozmowa):** `claude --append-system-prompt "$(cat system.txt)"`, potem wklejaj etapy.
**Claude API:** pętla z listą `messages`, do której dopisujesz kolejne etapy:
```python
import anthropic, os
c = anthropic.Anthropic(); sys_prompt = open("system.txt", encoding="utf-8").read(); hist = []
while (msg := input("Ty> ")) != "koniec":
    hist.append({"role": "user", "content": msg})
    r = c.messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=1200, system=sys_prompt, messages=hist)
    text = next(b.text for b in r.content if b.type == "text")
    hist.append({"role": "assistant", "content": text}); print(text)
```

## Etapy (prowadzący ujawnia po kolei)
1. **Etap 1:** treść scenariusza powyżej.
2. **Etap 2:** „Zespół analityki potwierdza: `analytics_slot` należy do starego narzędzia ETL wyłączonego 3 dni temu. Dysk 97%.”
3. **Etap 3:** „Po usunięciu slotu `pg_wal` spada do 12 GB. Co dalej – jakie działania po incydencie?”

Przed etapem 2 zapisz, jaką decyzję podjąłbyś sam (bez modelu).



## Wnioski
- Czy model był „zbyt pewny siebie” na etapie 1?
- Czy pamiętał wcześniejsze etapy (historia rozmowy)?
- Jak zapisać taki scenariusz jako test regresyjny promptu? (wejście + oczekiwane elementy odpowiedzi)


