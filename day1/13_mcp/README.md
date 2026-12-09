# MCP


```bash
python3 -m venv .venv
source .ven/bin/activate
pip install -r requirements.txt
python ops_tools.py jboss-status --area server
```

Oczekiwany wynik:

```json
{
  "ok": true,
  "healthy": true,
  "command": ":read-attribute(name=server-state)",
  "output": "{\n    \"outcome\" => \"success\",\n    \"result\" => \"running\"\n}"
}
```

Inne odczyty:

```bash
python ops_tools.py jboss-status --area datasource
python ops_tools.py container-status --name demo-app
```

Dry-run restartu:

```bash
python ops_tools.py container-restart --name demo-app
```

Oczekiwany wynik:

```json
{ "executed": false, "dry_run": true, "plan": "docker restart demo-app" }
```

Kontener spoza allowlisty:

```bash
python ops_tools.py container-restart --name grafana --execute
```

Oczekiwany wynik:

```json
{ "executed": false, "blocked": "grafana not on allowlist ['demo-app', 'jboss']" }
```

Prawdziwy restart, a potem drugi zaraz po nim:

```bash
python ops_tools.py container-restart --name demo-app --execute   # "executed": true, "verify_after": true
python ops_tools.py container-restart --name demo-app --execute   # "blocked": "cooldown: ..."
```

Symulacja PROD:

```bash
# PowerShell: $env:OPS_ENV="PROD"; python ops_tools.py jboss-reload --execute
OPS_ENV=PROD python ops_tools.py jboss-reload --execute
```

Oczekiwany wynik: `"blocked": "changes not allowed in PROD (prepare only, a human executes)"`

E-mail:

```bash
python ops_tools.py notify --subject "[P3] test z labu" --body "Hello"
```

Mail powinien być widoczny na http://localhost:8025.
