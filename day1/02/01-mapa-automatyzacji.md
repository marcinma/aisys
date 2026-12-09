# Ćwiczenie 1.2A – Co automatyzować? Mapa zadań utrzymaniowych



## Krok 1 – Lista zadań
Wypisz min. 10 zadań z Twojej pracy. Jeśli brak pomysłów, użyj listy startowej:
```
1. Przegląd logów po nocnym alarmie
2. Klasyfikacja zgłoszeń (incydent / zapytanie / zmiana)
3. Pisanie raportu post-mortem
4. Aktualizacja dokumentacji po zmianie konfiguracji
5. Sprawdzanie wolnego miejsca na dyskach
6. Odnawianie certyfikatów TLS
7. Odpowiadanie na pytania "jak to działa" od deweloperów
8. Przygotowanie zmian w Terraform / Helm
9. Analiza wolnych zapytań SQL
10. Przewidywanie zapełnienia dysku / wzrostu ruchu
```
Zapisz je w pliku `zadania.txt`.

## Krok 2 – Ocena z pomocą LLM
Prompt (ten sam dla obu modeli):
```
Jesteś doświadczonym architektem SRE. Oceń każde zadanie z listy w skali 1–5:
- CZĘSTOTLIWOŚĆ (jak często występuje),
- CZAS (ile czasu zajmuje człowiekowi),
- RYZYKO (jak groźny jest błąd automatu; 5 = bardzo groźny),
- PASUJE_DO_LLM (czy to praca na tekście: logi, dokumenty, opisy).
Wybierz typ automatyzacji: "skrypt/klasyczna", "LLM", "ML/statystyka", "nie automatyzować".
Zwróć tabelę Markdown i na końcu TOP 3 kandydatów z krótkim uzasadnieniem.
Zadania:
<wklej zawartość zadania.txt>
```
**Ollama:**
```bash
ollama run qwen2.5:7b "$(cat prompt.txt)"
```
**Claude Code:**
```bash
claude -p "$(cat prompt.txt)" > ocena_claude.md
```
**Claude API:** jak w ćwiczeniu 1.1B, treść promptu w `messages`.

## Krok 3 – Człowiek vs model
1. Oceń samodzielnie te same zadania (bez patrzenia na wynik modelu).
2. Porównaj swoje TOP 3 z TOP 3 modeli.
3. Wypisz co byś zautomatyzował u siebie w pierwszej kolejności

Zapytaj model dodatkowo:
```
Dla zadania "<twój nr 1>" opisz: dane wejściowe, wynik, co może pójść źle,
jak człowiek zatwierdza wynik (human-in-the-loop), i jak zmierzyć sukces (KPI).
```


## Porównanie i wnioski
- Gdzie model przecenił możliwości AI (np. „automatycznie restartuj bazę”)?
- Które zadania lepiej rozwiązać zwykłym skryptem niż LLM? (np. sprawdzanie miejsca na dysku)
- Czy lokalny model dał sensowną tabelę? Czy trzymał się formatu?


