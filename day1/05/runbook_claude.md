# Runbook: Backup bazy PostgreSQL `shop`

## Cel

Skrypt `/opt/scripts/backup.sh` robi codzienny backup bazy PostgreSQL `shop`:

1. Wykonuje zrzut bazy `shop` w formacie custom (`pg_dump -Fc`) z hosta `$DB_HOST` jako użytkownik `backup`.
2. Zapisuje zrzut lokalnie w `/mnt/backup/pg/RRRR-MM-DD/shop.dump`.
3. Liczy sumę kontrolną SHA-256 i zapisuje ją w `shop.dump.sha256`.
4. Kopiuje katalog dnia do `s3://corp-backups/pg/RRRR-MM-DD/` w klasie `STANDARD_IA`.
5. Usuwa lokalne katalogi starsze niż `$RETENTION_DAYS` dni.
6. Wysyła ping do `https://hc.example.com/ping/backup-pg`. Ping idzie tylko po udanym przejściu wszystkich wcześniejszych kroków, bo skrypt ma `set -euo pipefail`.

## Harmonogram

| Element | Wartość |
|---|---|
| Wpis cron | `30 1 * * * backup /opt/scripts/backup.sh >> /var/log/backup.log 2>&1` |
| Częstotliwość | codziennie o 01:30 |
| Strefa czasowa | strefa systemowa serwera [ZAŁOŻENIE: cron używa domyślnej TZ systemu, w kodzie nie jest ustawiona] |
| Użytkownik systemowy | `backup` |
| Lokalizacja wpisu | `/etc/crontab` lub `/etc/cron.d/*` [ZAŁOŻENIE: wpis ma pole użytkownika, więc nie pochodzi z crontaba użytkownika] |
| Log | `/var/log/backup.log`. Logi są dopisywane, stdout i stderr trafiają do jednego pliku |
| Retencja lokalna | katalogi z `mtime` powyżej 14 dni (`find -mtime +14`, czyli w praktyce co najmniej 15 pełnych dób) |
| Retencja w S3 | **skrypt jej nie obsługuje** |

## Zależności

### Narzędzia (na hoście, na którym działa skrypt)
- `bash`
- `pg_dump` (klient PostgreSQL) [ZAŁOŻENIE: wersja zgodna z serwerem lub nowsza, bo pg_dump tego wymaga, a w kodzie nie jest to sprawdzane]
- `sha256sum` (coreutils)
- `aws` (AWS CLI)
- `find`, `rm`, `mkdir`, `date`
- `curl`
- `cron`

### Uprawnienia
- Użytkownik systemowy `backup` musi mieć:
  - zapis do `/mnt/backup/pg/` (tworzenie i usuwanie katalogów),
  - zapis do `/var/log/backup.log`,
  - prawo uruchomienia `/opt/scripts/backup.sh`.
- Rola PostgreSQL `backup` musi mieć prawo odczytu wszystkich obiektów bazy `shop`.
- Uwierzytelnienie do PostgreSQL: skrypt nie podaje hasła. [ZAŁOŻENIE: `~backup/.pgpass`, zmienna `PGPASSWORD` albo uwierzytelnianie bez hasła w `pg_hba.conf`]
- AWS: prawo `s3:PutObject` do `corp-backups/pg/*`. [ZAŁOŻENIE: poświadczenia pochodzą z rola IAM instancji lub `~backup/.aws/credentials`, skrypt ich nie ustawia]

### Systemy zewnętrzne
- Serwer PostgreSQL `db-prod-01` (domyślnie), z dostępem sieciowym z hosta backupu.
- Bucket AWS S3 `corp-backups`.
- Monitoring heartbeat `hc.example.com`. [ZAŁOŻENIE: usługa typu Healthchecks, która alarmuje przy braku pingu w oczekiwanym czasie]
- Punkt montowania `/mnt/backup`. [ZAŁOŻENIE: osobny dysk lub udział, z kodu wynika tylko ścieżka]

## Zmienne konfiguracyjne

Zmienne, które można nadpisać przez środowisko:

| Nazwa | Domyślna wartość | Opis |
|---|---|---|
| `DB_HOST` | `db-prod-01` | Host PostgreSQL, z którego robiony jest zrzut |
| `RETENTION_DAYS` | `14` | Po ilu dniach (`mtime`) lokalne katalogi backupu są usuwane |

Wpis cron nie ustawia żadnej z tych zmiennych, więc w praktyce działają wartości domyślne. [ZAŁOŻENIE: nie są ustawione w innym miejscu, np. na początku pliku cron]

Wartości wpisane na stałe w skrypcie (zmiana wymaga edycji kodu):

| Wartość | Gdzie | Opis |
|---|---|---|
| `backup` | `pg_dump -U` | Rola PostgreSQL |
| `shop` | `pg_dump` | Nazwa bazy |
| `/mnt/backup/pg` | `TARGET`, `find` | Lokalny katalog backupów |
| `s3://corp-backups/pg/` | `aws s3 cp` | Docelowy bucket i prefiks |
| `STANDARD_IA` | `aws s3 cp` | Klasa składowania S3 |
| `https://hc.example.com/ping/backup-pg` | `curl` | URL heartbeat |
| `10` s | `curl -m` | Timeout pingu |

## Jak sprawdzić, że backup działa

1. **Monitoring heartbeat.** W panelu `hc.example.com` sprawdź, czy check `backup-pg` dostał ping po 01:30. Brak pingu oznacza, że któryś krok się nie udał albo skrypt się nie uruchomił.
2. **Log:**
   ```bash
   tail -n 50 /var/log/backup.log
   ```
   Skrypt sam niczego nie wypisuje. W logu są tylko komunikaty narzędzi, np. linie `upload: ...` z `aws s3 cp`, oraz błędy. Wpisy nie mają znaczników czasu.
3. **Pliki lokalne:**
   ```bash
   ls -lh /mnt/backup/pg/$(date +%F)/
   # oczekiwane: shop.dump (rozmiar > 0) i shop.dump.sha256
   ```
4. **Suma kontrolna.** Plik `.sha256` zawiera ścieżkę absolutną, więc sprawdzaj go na hoście backupu:
   ```bash
   sha256sum -c /mnt/backup/pg/$(date +%F)/shop.dump.sha256
   ```
5. **Kopia w S3:**
   ```bash
   aws s3 ls s3://corp-backups/pg/$(date +%F)/
   ```
6. **Czytelność zrzutu:**
   ```bash
   pg_restore -l /mnt/backup/pg/$(date +%F)/shop.dump | head
   ```
7. **Okresowy test odtworzenia** do bazy testowej, według sekcji poniżej. [ZAŁOŻENIE: skrypt tego nie robi, to zalecana praktyka]

## Jak odtworzyć bazę z backupu

Kod nie zawiera procedury odtwarzania. Poniższe kroki wynikają z formatu `-Fc`, który wymaga `pg_restore`. Hosty, użytkownicy i nazwy baz docelowych to [ZAŁOŻENIE].

1. **Wybierz datę** i pobierz pliki. Kopia lokalna jest dostępna przez około 14 dni, starsze tylko z S3:
   ```bash
   D=2026-12-08
   mkdir -p /tmp/restore && cd /tmp/restore
   aws s3 cp s3://corp-backups/pg/$D/ . --recursive
   ```
2. **Zweryfikuj sumę.** Plik `.sha256` wskazuje ścieżkę `/mnt/backup/pg/$D/shop.dump`, więc poza tym miejscem `sha256sum -c` nie zadziała. Porównaj hashe ręcznie:
   ```bash
   sha256sum shop.dump
   cat shop.dump.sha256
   # pierwsze pola obu wyników muszą być identyczne
   ```
3. **Utwórz bazę docelową.** Zalecane jest najpierw odtworzenie do nowej bazy, a nie nadpisywanie produkcji. [ZAŁOŻENIE]
   ```bash
   createdb -h <HOST_DOCELOWY> -U <ADMIN> shop_restore
   ```
4. **Odtwórz zrzut:**
   ```bash
   pg_restore -h <HOST_DOCELOWY> -U <ADMIN> -d shop_restore --no-owner --exit-on-error -j 4 shop.dump
   ```
   `--no-owner` pomija właścicieli obiektów. Pomiń tę flagę, jeśli role z produkcji istnieją na serwerze docelowym. Zrzut nie zawiera ról ani uprawnień globalnych, patrz ryzyka.
5. **Sprawdź dane**: liczności kluczowych tabel, logowanie aplikacji. [ZAŁOŻENIE]
6. **Przełącz aplikację** albo zmień nazwy baz (`ALTER DATABASE ... RENAME`) zgodnie z procedurą zmiany. [ZAŁOŻENIE]

## Znane ryzyka

| # | Ryzyko | Skąd wynika | Skutek |
|---|---|---|---|
| 1 | **Brak retencji w S3** | skrypt tylko kopiuje do S3, nic tam nie usuwa | Nieograniczony przyrost danych i kosztów, chyba że bucket ma regułę lifecycle [ZAŁOŻENIE] |
| 2 | **`find` bez `-mindepth 1`** | `find /mnt/backup/pg -maxdepth 1 -type d` obejmuje też sam katalog `/mnt/backup/pg` | Gdyby `mtime` katalogu głównego przekroczył `RETENTION_DAYS`, `rm -rf` usunie **wszystkie** lokalne backupy, łącznie z dzisiejszym. Normalnie codzienny `mkdir` odświeża ten `mtime`, ale nie jest to zabezpieczenie |
| 3 | **Brak backupu obiektów globalnych** | tylko `pg_dump shop`, bez `pg_dumpall --globals-only` | Role, hasła i tablespace'y nie są w backupie, a odtworzenie na czystym serwerze wymaga ich ręcznego utworzenia |
| 4 | **Ścieżka absolutna w `.sha256`** | `sha256sum "$TARGET/shop.dump"` | `sha256sum -c` nie działa na pliku pobranym z S3 w inne miejsce |
| 5 | **Brak poświadczeń w kodzie** | `pg_dump` i `aws` bez jawnej konfiguracji | Ukryta zależność od `.pgpass` i profilu AWS. Ich wygaśnięcie lub zmiana psuje backup (wtedy wykrywa to tylko brak pingu) |
| 6 | **Brak sprawdzania miejsca na dysku** | brak `df` przed zrzutem | Przy pełnym `/mnt/backup` zrzut się nie uda. Ping nie zostanie wysłany, ale stare kopie też nie zostaną usunięte, bo `find` jest po uploadzie |
| 7 | **Nadpisanie przy ponownym uruchomieniu tego samego dnia** | `TARGET` zależy tylko od daty | Ręczne uruchomienie nadpisuje poranny zrzut lokalnie i w S3 |
| 8 | **Dwukrotne wywołanie `date +%F`** | osobno dla `TARGET` i ścieżki S3 | Przy przejściu przez północ podczas działania skryptu katalog lokalny i prefiks S3 będą miały różne daty |
| 9 | **Brak blokady (`flock`)** | brak w kodzie | Ręczne uruchomienie w trakcie przebiegu z cron może prowadzić do równoległych zapisów do tego samego katalogu |
| 10 | **Ubogi log** | brak `echo` i znaczników czasu, zapis przez `>>` | Trudna diagnostyka. Plik rośnie bez końca, chyba że działa logrotate [ZAŁOŻENIE] |
| 11 | **Fałszywy alarm z monitoringu** | `curl -fsS -m 10` jest ostatnim krokiem | Awaria `hc.example.com` daje brak pingu, mimo że backup się udał. Skrypt kończy się wtedy kodem błędu |
| 12 | **Kopia S3 sprawdzana tylko przez AWS CLI** | brak porównania sumy po uploadzie | Integralność obiektu w S3 nie jest sprawdzana względem `.sha256` |
| 13 | **Szyfrowanie** | brak `--sse` w `aws s3 cp` | Szyfrowanie w S3 zależy wyłącznie od domyślnej konfiguracji bucketu [ZAŁOŻENIE] |
| 14 | **Koszt `STANDARD_IA`** | `--storage-class STANDARD_IA` | Minimalny okres naliczania opłat w tej klasie to 30 dni, więc krótka retencja w S3 nie obniży kosztu poniżej tego progu |
| 15 | **Testy odtworzenia nie są automatyczne** | skrypt kończy się na uploadzie i pingu | Udany ping nie dowodzi, że z backupu da się odtworzyć bazę |

Runbook jest tylko w tej wiadomości, nie zapisałem go do pliku.
