# SKill

- `name` i `description` w nagłówku decydują, **kiedy** agent użyje skilla. Opis musi mówić „co robi” i „kiedy użyć”.
- Treść `SKILL.md` mówi, **jak** wykonać zadanie: zasady, kroki, format wyniku, znane wzorce.
- Skrypty robią część deterministyczną, np. zbierają dane. Model interpretuje wynik i pisze raport.

```sh
claude -p "/k8syml Create pod with image nginx:1.27.3 " --permission-mode acceptEdits
```

# Zadanie 

Napisz zestaw 2 skill'i które przyspieszą Twoją codzienną pracę
Rozbij to na:

1. Analiza - co najczęściej robisz i co najbardziej się powtarza
2. Zasadnośc pod kątem LLM - czy skill nadaje się do zadania dla LLM czy raczej wymaga parsera
3. Ile osób w zespole użyje skill?