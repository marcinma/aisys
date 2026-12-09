## Cel
Skrypt ma na celu tworzenie regularnych kopii zapasowych bazy PostgreSQL z lokalnego systemu plików do usługi AWS S3. Ponadto, skrypt usuwa stare kopie zapasowe po określonym czasie, aby utrzymać zgodność z zasadami zachowania danych.

## Harmonogram
Skrypt jest uruchamiany 매일 실행 됩니다.

## Zależności (narzędzia, uprawnienia, systemy zewnętrzne)
- **Narzędzia**:
  - `bash` - skrypt jest napisany w języku bash.
  - `pg_dump` - narzędzie do tworzenia kopii zapasowych PostgreSQL.
  - `sha256sum` - narzędzie do generowania sumy SHA256.
  - `aws` - narzędzie do interakcji z usługą AWS.
  - `find` - narzędzie do wyszukiwania plików.
  - `curl` - narzędzie do wykonywania HTTP żądań.

- **Uprawnienia**:
  - Upewnij się, że użytkownik uruchamiający skrypt ma odpowiednie uprawnienia do:
    - Właściwości bazy danych.
    - Właściwości katalogu `/mnt/backup/pg`.
    - Dodawania plików do katalogu `/mnt/backup/pg`.
    - Dodawania plików do AWS S3.

- **Systemy zewnętrzne**:
  - AWS S3 bucket `s3://corp-backups/pg`.
  - URL `https://hc.example.com/ping/backup-pg` do sprawdzenia statusu serwera.

## Zmienne konfiguracyjne (tabela: nazwa, domyślna wartość, opis)
| Nazwa                  | Domyślna wartość | Opis                                                                                   |
|------------------------|------------------|----------------------------------------------------------------------------------------|
| DB_HOST                | db-prod-01        | Adres hosta bazy danych PostgreSQL.                                                     |
| RETENTION_DAYS         | 14               | Liczba dni, po których pliki kopii zapasowej zostaną usunięte.                          |
| TARGET                 | /mnt/backup/pg/\$(date +%F) | Katalog docelowy, w którym pliki kopii zapasowej zostaną przechowywane.                |
| aws_access_key_id      | (zależy od konfiguracji) | Klucz dostępu do AWS.                                                                   |
| aws_secret_access_key  | (zależy od konfiguracji) | Tajne słowo tajne do AWS.                                                               |
| backup                | (zależy od konfiguracji) | Skrypt, który jest uruchamiany dla kopii zapasowej.                                     |
| /opt/scripts/backup.sh| -                | Ścieżka do skryptu tworzenia kopii zapasowej.                                           |
| /var/log/backup.log    | -                | Ścieżka do pliku logowania skryptu kopii zapasowej.                                     |

## Jak sprawdzić, że backup działa
- Po uruchomieniu skryptu, sprawdź, czy pliki `shop.dump` i `shop.dump.sha256` zostały utworzone w katalogu `/mnt/backup/pg/`.
- Sprawdź, czy pliki zostali zaktualizowane co dzień.
- Sprawdź, czy pliki zostali przeniesione do AWS S3 bucket `s3://corp-backups/pg/`.
- Sprawdź, czy starsze kopie zapasowe zostały usunięte.

## Jak odtworzyć bazę z backupu
1. Pobierz plik `shop.dump` z AWS S3 bucket `s3://corp-backups/pg/`.
2. Otwórz konsolę PostgreSQL.
3. Uruchom następujące polecenia:
   ```sql
   pg_restore -h <DB_HOST> -U backup -Fc <ścieżka do shop.dump> -d shop
   ```
   Gdzie `<DB_HOST>` to adres hosta bazy danych PostgreSQL, a `<ścieżka do shop.dump>` to ścieżka do pliku `shop.dump` na lokalnym systemie plików.

## Znane ryzyka
- [ZAŁOŻENIE] Zależność od konfiguracji AWS: Skrypt zażywa AWS CLI do przenoszenia plików na S3. W przypadku zaktualizowania lub zmiany konfiguracji AWS, może być konieczne aktualizowanie skryptu.
- [ZAŁOŻENIE] Uprawnienia do plików: Upewnij się, że użytkownik uruchamiający skrypt ma odpowiednie uprawnienia do plików i katalogów.
- [ZAŁOŻENIE] Utrata danych: W przypadku usunięcia starszych kopii zapasowych, może być trudno odzyskać stare dane, jeśli nie zostanie przechowywana dodatkowa kopię zapasowa.
- [ZAŁOŻENIE] Konfiguracja AWS: Jeśli AWS S3 bucket jest zmieniony lub usunięty, skrypt może zacząć generować błędy.
- [ZAŁOŻENIE] Problemy z internetem: W przypadku niedostępu do internetu, skrypt nie będzie mógł przesyłać kopii zapasowej do AWS S3.

