```sh
claude -p "Wygeneruj manifest Kubernetes z pliku wymagania.txt. Zwróć tylko YAML, bez komentarzy i bez znaczników bloku kodu." < /dev/null > claude.yaml
```

```sh
sed -i '/^```/d' claude.yaml          # just in case: remove ``` lines
```

```sh
claude -p "Wygeneruj foldery X i Y a w środku pusty plik a" --permission-mode acceptEdits
```

# Zadanie

1. Które z zadan automatyzowałbyś LLM a które skryptem?
2. Gdzie widzisz role podejścia hybrydowego?