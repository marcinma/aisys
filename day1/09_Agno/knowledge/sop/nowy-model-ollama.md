# SOP-AI-03: Dodanie nowego modelu do Ollama

**Zakres:** serwery inferencji `gpu-01`, `gpu-02` (Ollama jako usługa systemd).
**Właściciel:** zespół AI Platform.

## Kroki
1. **Sprawdź, czy model jest zatwierdzony** – lista w repozytorium `ai-platform/approved-models.md`. Modeli spoza listy nie instalujemy.
2. **Sprawdź miejsce i pamięć:** `df -h /var/lib/ollama` (min. 2× rozmiar modelu wolne) i `nvidia-smi` (VRAM).
3. **Pobierz model w oknie serwisowym:** `ollama pull <model>:<tag>` – zawsze konkretny tag (np. `qwen2.5:7b`), nie `latest`.
4. **Test:** `ollama run <model>:<tag> "Powiedz OK"` oraz `curl http://localhost:11434/api/tags`.
5. **Zarejestruj model:** dopisz nazwę, tag i datę do `approved-models.md` (Pull Request) i powiadom użytkowników na #ai-platform.

## Uwagi
- Usuwanie starego modelu (`ollama rm`) tylko po potwierdzeniu, że nikt go nie używa.
- Zmiana `OLLAMA_NUM_PARALLEL` lub `OLLAMA_MAX_LOADED_MODELS` wymaga restartu usługi `ollama` i zgody właściciela.
