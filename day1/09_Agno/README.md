# 09_Agno – zespół agentów: lider + sop_agent + log_agent

Projekt pokazuje wzorzec **multi-agent** w [Agno](https://docs.agno.com): lider zespołu czyta role i instrukcje agentów
i kieruje pytanie do **jednego** specjalisty (tryb `route`). 

## Architektura
```
pytanie ──> Ops Lead (lider, TeamMode.route)
              │  widzi: id, name, role, description członków (Agno)
              │       + skrót instrukcji z agents.yaml (team.py)
              ├──> sop_agent  [list_sops, read_sop]           -> knowledge/sop/*.md
              └──> log_agent  [list_logs, grep_log, tail_log] -> knowledge/logs/*.log
odpowiedź wybranego agenta wraca do użytkownika bez zmian
```

## Pliki
| Plik | Rola |
|---|---|
| `agents.yaml` | role, opisy, narzędzia i instrukcje agentów oraz lidera – **jedyne miejsce zmian zachowania** |
| `team.py` | buduje agentów i zespół z `agents.yaml`; wybór modelu (`MODEL_PROVIDER`); `run_routed` z fallbackiem |
| `tools.py` | narzędzia tylko do odczytu; blokada ścieżek poza `knowledge/` |
| `run_example.py` | 4 pytania przykładowe z oczekiwanym agentem + własne pytanie z linii poleceń |
| `knowledge/sop/` | `restart-api.md` (502, 5 kroków), `nowy-model-ollama.md` |
| `knowledge/logs/` | `api-2026-09-07.log` (09:14 redis connection refused), `stt-worker-2026-09-07.log` (09:15 task 9c1e FAILURE) |
| `.env.example` | zmienne środowiskowe (bez prawdziwych kluczy) |

## Jak lider wybiera agenta
1. Agno dodaje do promptu lidera listę `<team_members>` z `id`, `name`, `role` i `description` każdego agenta.
2. Opcjonalnie (`leader.include_member_instructions: true` w `agents.yaml`) `team.py` dopisuje liderowi skrót **instrukcji** każdego agenta.
   Domyślnie wyłączone: krótszy prompt = mniej błędów wywołań narzędzi w małych modelach lokalnych.
3. Lider wywołuje narzędzie `delegate_task_to_member` dla jednego członka; w trybie `route` odpowiedź członka wraca wprost.
4. **Fallback** (`team.run_routed`): gdy model zapisze to wywołanie jako tekst zamiast `tool_calls`, kod odczytuje `member_id`
   z tekstu i sam uruchamia wybranego agenta. Szczegóły: [QUICKSTART.md, sekcja 6](QUICKSTART.md).
5. `run_example.py` pokazuje wybór lidera, oznacza użycie fallbacku i porównuje wynik z oczekiwanym agentem.

Uwaga: instrukcje lidera **kierują** wyborem, ale go nie wymuszają – to decyzja modelu. Dlatego `run_example.py` mierzy trafność routingu.

## Bezpieczeństwo
- Agenci mają tylko narzędzia do odczytu, ograniczone do `knowledge/`.
- `log_agent` nie proponuje zmian; zmiany na PROD (np. restart api) wymagają zgody człowieka – tak mówi SOP.
- Klucz API tylko w zmiennej środowiskowej, nigdy w repozytorium.

## Pomysły na rozbudowę
- tryb `coordinate` (lider łączy odpowiedź `log_agent` + `sop_agent` dla pytań typu „502 od 09:14 – co robić?”),
- wiedza przez embeddingi (Agno Knowledge + `nomic-embed-text`) zamiast prostych narzędzi plikowych,
- maskowanie danych w `grep_log` (ćw. 2.1A) przed wysłaniem logów do Claude.
