# Ćwiczenie 1.5A – Generowanie konfiguracji z walidacją



## Wymagania (dowolne z poniższych)
```bash
kubectl version --client        # + opcjonalnie: kubeconform
docker run --rm nginx:1.27 nginx -v
terraform -version
```



## Krok 1 – Wymagania → manifest
Wymagania:
```
Usługa "invoice-api" dla Kubernetes, obraz registry.example.com/invoice-api:1.4.2, port 8080.
3 repliki, requests cpu 200m / mem 256Mi, limits cpu 500m / mem 512Mi.
Readiness: GET /health/ready, liveness: GET /health/live.
Kontener nie działa jako root, system plików tylko do odczytu.
Zmienna DB_PASSWORD z Secret "invoice-db" klucz "password".
Namespace: billing. Dodaj Service typu ClusterIP i PodDisruptionBudget minAvailable 2.
Zwróć tylko YAML (wiele dokumentów oddzielonych ---), bez komentarzy poza YAML, bez ```.
```
```bash
ollama run qwen2.5:7b "$(cat wymagania.txt)" > ollama.yaml
claude -p "$(cat wymagania.txt)" > claude.yaml
```

## Krok 2 – Walidacja i automatyczna poprawka

### Przykład
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install pyyaml requests
```

```sh
cat deployment.yaml | docker run -i --rm stackrox/kube-linter lint -
```

```python
# validate_loop.py
import subprocess, sys, yaml, requests, os
REQ = open("wymagania.txt", encoding="utf-8").read()

def validate(text):
    try:
        docs = [d for d in yaml.safe_load_all(text) if d]
    except yaml.YAMLError as e:
        return f"YAML error: {e}"
    kinds = {d.get("kind") for d in docs}
    missing = {"Deployment", "Service", "PodDisruptionBudget"} - kinds
    if missing: return f"Brakuje obiektów: {missing}"
    r = subprocess.run(
        ["docker", "run", "-i", "--rm", "stackrox/kube-linter", "lint", "-"],
        input=text,
        text=True,
        capture_output=True,
    )
    if r.returncode == 0:
        return None
    return (r.stdout + r.stderr).strip()

def ask(prompt):
    r = requests.post("http://localhost:11434/api/generate",
        json={"model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"), "prompt": prompt, "stream": False, "options": {"temperature": 0}})
    fence = "`" * 3                                   # znacznik bloku kodu Markdown
    return r.json()["response"].replace(fence + "yaml", "").replace(fence, "")

text = ask(REQ)
for attempt in range(3):
    err = validate(text)
    print(f"próba {attempt+1}:", "OK" if not err else err[:300])
    if not err: break
    text = ask(f"{REQ}\n\nTwoja poprzednia odpowiedź:\n{text}\n\nBłąd walidacji:\n{err}\nPopraw i zwróć tylko YAML.")
open("final.yaml", "w").write(text)
```

### Zadanie

1. Dla narzędzia w którym pracujesz, zainstaluj wymagany validator i spróbuj w pętli wygenerować konfigurację
2. Zaproponuj szablon konfiguracji, który mógłby być używany w Twoim projekcie



- Model może wygenerować poprawny składniowo, ale niebezpieczny plik – walidacja składni nie wystarczy.
- Wygenerowana konfiguracja przechodzi normalny proces: PR → review → CI.


