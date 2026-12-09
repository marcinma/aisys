# Ćwiczenie 1.4A – Szablony promptów dla administratora


## Problem
Deweloper pyta: *„Aplikacja na Kubernetes jest wolna od wczoraj, co robić?”*
Dodatkowe dane (do kroku 2):
```
kubectl top pods -n shop
NAME                      CPU(cores)   MEMORY(bytes)
cart-7d9f8c-abc12         980m         1900Mi
cart-7d9f8c-def34         995m         1950Mi
catalog-5c6b7-xyz99       120m         300Mi
resources cart: requests cpu=250m memory=512Mi, limits cpu=1000m memory=2Gi
HPA cart: min=2 max=2 target CPU 70%
Wczoraj wdrożono cart v3.2.0
```

## Krok 1 – Prompt naiwny
```
Aplikacja na Kubernetes jest wolna od wczoraj, co robić?
```
Uruchom w Ollama i Claude. Zanotuj: długość, konkretność, czy pyta o dane.

## Krok 2 – Szablon RKZOF
**R**ola – **K**ontekst – **Z**adanie – **O**graniczenia – **F**ormat
```
# ROLA
Jesteś starszym inżynierem SRE (Kubernetes, Linux). Pomagasz w diagnozie, nie wykonujesz zmian.

# KONTEKST
Środowisko: {{srodowisko}} (DEV/TEST/STAGE/PROD).
Objaw: {{objaw}}
Dane:
{{dane}}

# ZADANIE
1. Podaj 3 najbardziej prawdopodobne hipotezy, posortowane wg prawdopodobieństwa.
2. Dla każdej: jakie dane ją potwierdzą lub wykluczą (polecenia tylko do odczytu).
3. Zaproponuj rekomendowane działanie.

# OGRANICZENIA
- Nie proponuj działań na PROD bez oznaczenia "WYMAGA ZATWIERDZENIA".
- Oddziel FAKTY (z danych) od HIPOTEZ.
- Jeśli brakuje danych, napisz jakich.

# FORMAT
Markdown: sekcje "Fakty", "Hipotezy", "Kroki diagnostyczne", "Rekomendacja", "Ryzyka".
```
Prosty renderer szablonu:
```python
# render.py
import pathlib, sys
tpl = pathlib.Path("templates/k8s_diagnoza.md").read_text(encoding="utf-8")
vals = {"srodowisko": "PROD", "objaw": "aplikacja wolna od wczoraj", "dane": pathlib.Path("dane.txt").read_text(encoding="utf-8")}
for k, v in vals.items(): tpl = tpl.replace("{{" + k + "}}", v)
print(tpl)
```
```bash
python render.py | ollama run qwen2.5:7b
python render.py | claude -p "Wykonaj instrukcje z wejścia"
```
Zapisz własną diagnozę na podstawie danych, zanim porównasz ją z modelami.



## Porównanie i wnioski

- Dlaczego szablony powinny być w Git, a nie w historii czatu?


# Zadanie

1. Napisz 3 prompty które byłyby użyteczne dla Twojego zespołu
2. Kieruj się najczęściej powtarzającymi się sytuacjami
3. Odpowiedz na pytanie - jak łatwo zlokalizować prompt? Jak zapobiec przerostowi?