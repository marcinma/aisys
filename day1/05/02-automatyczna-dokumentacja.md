# Ćwiczenie 1.5B – Automatyczna dokumentacja z konfiguracji i skryptów



## Dane – zapisz jako `backup.sh`
```bash
#!/usr/bin/env bash
set -euo pipefail
DB_HOST="${DB_HOST:-db-prod-01}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
TARGET="/mnt/backup/pg/$(date +%F)"
mkdir -p "$TARGET"
pg_dump -h "$DB_HOST" -U backup -Fc shop > "$TARGET/shop.dump"
sha256sum "$TARGET/shop.dump" > "$TARGET/shop.dump.sha256"
aws s3 cp "$TARGET" "s3://corp-backups/pg/$(date +%F)/" --recursive --storage-class STANDARD_IA
find /mnt/backup/pg -maxdepth 1 -type d -mtime +"$RETENTION_DAYS" -exec rm -rf {} +
curl -fsS -m 10 "https://hc.example.com/ping/backup-pg" > /dev/null
```
oraz `backup.cron`:
```
30 1 * * * backup /opt/scripts/backup.sh >> /var/log/backup.log 2>&1
```



## Krok 1 – Runbook z kodu
Prompt:
```
Na podstawie plików poniżej napisz runbook w Markdown po polsku:
## Cel, ## Harmonogram, ## Zależności (narzędzia, uprawnienia, systemy zewnętrzne),
## Zmienne konfiguracyjne (tabela: nazwa, domyślna wartość, opis),
## Jak sprawdzić, że backup działa, ## Jak odtworzyć bazę z backupu, ## Znane ryzyka.
Zasada: opisuj tylko to, co wynika z kodu. Jeśli coś zakładasz, oznacz jako [ZAŁOŻENIE].
```
```bash
cat backup.sh backup.cron | ollama run qwen2.5:7b "$(cat prompt.txt)" > runbook_ollama.md
cat backup.sh backup.cron | claude -p "$(cat prompt.txt)" > runbook_claude.md
```

## Krok 2 – Weryfikacja faktów
Zaznacz w obu runbookach:
- ✅ zgodne z kodem, ❌ zmyślone, ⚠️ założenie nieoznaczone.



## Przykład – Skrypt do CI (docs-as-code)
```python
# gen_docs.py – uruchamiany w pipeline po zmianie w katalogu scripts/
import pathlib, os, anthropic, hashlib
SRC = sorted(pathlib.Path("scripts").glob("*.sh"))
client = anthropic.Anthropic()
for f in SRC:
    out = pathlib.Path("docs") / (f.stem + ".md")
    digest = hashlib.sha256(f.read_bytes()).hexdigest()[:12]
    if out.exists() and digest in out.read_text(encoding="utf-8"):
        continue                                  # bez zmian – nie generuj ponownie (koszt!)
    r = client.messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5"), max_tokens=2000,
        messages=[{"role": "user", "content": open("prompt.txt", encoding="utf-8").read() + "\n\n" + f.read_text(encoding="utf-8")}])
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"<!-- generated from {f.name} sha:{digest} – review required -->\n" + next(b.text for b in r.content if b.type == "text"), encoding="utf-8")
    print("zaktualizowano", out)
```
Wygenerowany plik trafia do **Pull Requesta** – człowiek go przegląda przed merge.

## Wnioski
- Który model lepiej oznaczał założenia?
- Czy model zauważył ryzyka? Których nie zauważył żaden model?
- Dlaczego dokumentacja generowana powinna mieć znacznik „generated – review required”?


