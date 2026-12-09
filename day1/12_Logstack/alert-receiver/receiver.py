"""AI alert receiver (lab).

Flow:  Prometheus -> Alertmanager -> POST /alert -> this service
       1. classify the alert (P1..P4) with deterministic rules (rules.json)
       2. drop duplicates
       3. run the runbook step:
            - read-only steps (collect logs / metrics) run automatically
            - a change (restart) runs automatically ONLY when
              AUTO_ACTIONS=true, the environment is allowed and the
              container is on the allowlist; otherwise it is only PROPOSED
       4. optional: ask an LLM for a short summary (LLM_BASE_URL set)
       5. send e-mail (Mailpit in the lab) and write an audit line

Only the Python standard library is used.

Endpoints: POST /alert, GET /health, GET /audit
"""
import http.client
import json
import os
import smtplib
import socket
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

RULES = json.load(open(os.environ.get("RULES_FILE", "/app/rules.json"), encoding="utf-8"))
ENVIRONMENT = os.environ.get("ENVIRONMENT", RULES.get("environment", "DEV"))
AUTO_ACTIONS = os.environ.get("AUTO_ACTIONS", "false").lower() == "true"
LOKI_URL = os.environ.get("LOKI_URL", "http://loki:3100")
PROM_URL = os.environ.get("PROM_URL", "http://prometheus:9090")
SMTP_HOST = os.environ.get("SMTP_HOST", "mailpit")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
MAIL_TO = os.environ.get("MAIL_TO", "ops-team@example.local")
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "")  # e.g. http://ollama:11434/v1
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen2.5:7b")
AUDIT_FILE = os.environ.get("AUDIT_FILE", "/data/audit.jsonl")
DOCKER_SOCK = "/var/run/docker.sock"

_lock = threading.Lock()
_seen = {}  # fingerprint -> list of timestamps


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def audit(entry):
    entry = {"ts": now(), **entry}
    print(json.dumps(entry, ensure_ascii=False), flush=True)
    try:
        os.makedirs(os.path.dirname(AUDIT_FILE), exist_ok=True)
        with open(AUDIT_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------- classify
def classify(alert, repeats):
    labels = alert.get("labels", {})
    sev = labels.get("severity", "info")
    service = labels.get("service", "")
    if alert.get("status") == "resolved":
        return "RESOLVED", "alert resolved"
    prio = RULES["severity_to_priority"].get(sev, "P4")
    reason = [f"severity={sev} -> {prio}"]
    if service in RULES["critical_services"] and sev in RULES["critical_service_bonus"]:
        prio = RULES["critical_service_bonus"][sev]
        reason.append(f"critical service {service} -> {prio}")
    if repeats >= RULES["escalate_after_repeats"] and prio not in ("P1",):
        prio = f"P{max(1, int(prio[1]) - 1)}"
        reason.append(f"repeated {repeats}x -> escalated to {prio}")
    return prio, "; ".join(reason)


def track(fp):
    """Return (repeats_in_window, is_duplicate)."""
    t = time.time()
    with _lock:
        hist = [x for x in _seen.get(fp, []) if t - x < RULES["repeat_window_seconds"]]
        duplicate = bool(hist) and t - hist[-1] < RULES["dedup_seconds"]
        hist.append(t)
        _seen[fp] = hist
        return len(hist), duplicate


# ---------------------------------------------------------------- read-only steps
def http_get_json(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def collect_logs(service, minutes=10, limit=20):
    query = f'{{service_name="{service}"}} | json | level=~"ERROR|WARN"'
    params = urllib.parse.urlencode({
        "query": query,
        "limit": limit,
        "start": str(int((time.time() - minutes * 60) * 1e9)),
        "end": str(int(time.time() * 1e9)),
        "direction": "backward",
    })
    try:
        data = http_get_json(f"{LOKI_URL}/loki/api/v1/query_range?{params}")
        lines = [v[1] for s in data["data"]["result"] for v in s["values"]]
        return lines[:limit], query
    except Exception as e:  # noqa: BLE001 - lab: report, do not crash
        return [f"(cannot read Loki: {e})"], query


def collect_metrics():
    q = 'histogram_quantile(0.95, sum by (le, path) (rate(demo_request_duration_seconds_bucket[5m])))'
    try:
        data = http_get_json(f"{PROM_URL}/api/v1/query?" + urllib.parse.urlencode({"query": q}))
        return [f'p95 {r["metric"].get("path")}: {float(r["value"][1]):.2f}s' for r in data["data"]["result"]], q
    except Exception as e:  # noqa: BLE001
        return [f"(cannot read Prometheus: {e})"], q


# ---------------------------------------------------------------- change step
class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=60)
        self._path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.connect(self._path)


def restart_container(name):
    if not os.path.exists(DOCKER_SOCK):
        return "SKIPPED: docker socket not mounted (use docker-compose.auto-actions.yml)"
    conn = UnixHTTPConnection(DOCKER_SOCK)
    conn.request("POST", f"/containers/{urllib.parse.quote(name)}/restart?t=10")
    resp = conn.getresponse()
    resp.read()
    return f"DONE: docker restart {name} -> HTTP {resp.status}"


def decide_change(runbook, target):
    rb = RULES["runbooks"].get(runbook, {})
    checks = {
        "AUTO_ACTIONS=true": AUTO_ACTIONS,
        f"environment {ENVIRONMENT} allowed": ENVIRONMENT in RULES["auto_action_environments"],
        f"{target} on allowlist": target in RULES["container_allowlist"],
        "runbook auto_allowed": rb.get("auto_allowed", False),
    }
    failed = [k for k, ok in checks.items() if not ok]
    return (not failed), failed


# ---------------------------------------------------------------- LLM (optional)
def llm_summary(alert, evidence):
    if not LLM_BASE_URL:
        return None
    prompt = (
        "You are an operations assistant. Use ONLY the evidence below. "
        "If the evidence is not enough, say 'not enough data'. "
        "Answer in Polish, max 5 short lines: 1) what happened, "
        "2) suspected source with the exact evidence line, 3) suggested next step.\n\n"
        f"ALERT: {json.dumps(alert.get('labels', {}))} {json.dumps(alert.get('annotations', {}))}\n"
        "EVIDENCE:\n" + "\n".join(f"[{i+1}] {line}" for i, line in enumerate(evidence))
    )
    body = json.dumps({
        "model": LLM_MODEL,
        "temperature": 0,
        "messages": [{"role": "user", "content": prompt}],
    }).encode()
    req = urllib.request.Request(f"{LLM_BASE_URL}/chat/completions", body,
                                 {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())["choices"][0]["message"]["content"].strip()
    except Exception as e:  # noqa: BLE001
        return f"(LLM not available: {e})"


# ---------------------------------------------------------------- notify
def send_mail(subject, body):
    msg = EmailMessage()
    msg["From"] = "ai-alert-receiver@example.local"
    msg["To"] = MAIL_TO
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.send_message(msg)
        return "sent"
    except OSError as e:
        return f"failed: {e}"


# ---------------------------------------------------------------- main logic
def handle_alert(alert):
    labels = alert.get("labels", {})
    name = labels.get("alertname", "unknown")
    service = labels.get("service", "unknown")
    fp = alert.get("fingerprint") or f"{name}:{service}"
    repeats, duplicate = track(f"{fp}:{alert.get('status')}")
    prio, reason = classify(alert, repeats)

    if duplicate:
        audit({"alert": name, "service": service, "priority": prio, "decision": "duplicate - skipped"})
        return

    runbook = alert.get("annotations", {}).get("runbook", "")
    evidence, action = [], "none"
    if alert.get("status") == "firing":
        if runbook == "collect_logs":
            evidence, q = collect_logs(service)
            action = f"read-only: Loki query {q}"
        elif runbook == "collect_metrics":
            evidence, q = collect_metrics()
            action = f"read-only: Prometheus query {q}"
        elif runbook == "restart_container":
            allowed, failed = decide_change(runbook, service)
            if allowed:
                action = restart_container(service)
            else:
                action = (f"PROPOSED (not executed): docker restart {service}. "
                          f"Needs human approval. Blocked by: {', '.join(failed)}")

    summary = llm_summary(alert, evidence) if evidence else None
    body = "\n".join([
        f"Alert:     {name}",
        f"Status:    {alert.get('status')}",
        f"Service:   {service}",
        f"Priority:  {prio}  ({reason})",
        f"Env:       {ENVIRONMENT}",
        f"Summary:   {alert.get('annotations', {}).get('summary', '')}",
        f"Started:   {alert.get('startsAt', '')}",
        "",
        f"Action:    {action}",
        "",
        "Evidence:" if evidence else "",
        *[f"  [{i+1}] {line}" for i, line in enumerate(evidence)],
        "",
        "AI summary (check against evidence!):" if summary else "",
        summary or "",
    ])
    mail = send_mail(f"[{prio}] {name} - {service} ({alert.get('status')})", body)
    audit({"alert": name, "service": service, "status": alert.get("status"),
           "priority": prio, "reason": reason, "action": action,
           "evidence_lines": len(evidence), "llm": bool(summary), "mail": mail})


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            self._send(200, json.dumps({"status": "UP", "auto_actions": AUTO_ACTIONS,
                                        "environment": ENVIRONMENT, "llm": bool(LLM_BASE_URL)}))
        elif self.path == "/audit":
            try:
                lines = open(AUDIT_FILE, encoding="utf-8").read().splitlines()[-50:]
            except OSError:
                lines = []
            self._send(200, "[" + ",".join(lines) + "]")
        else:
            self._send(404, '{"error":"not found"}')

    def do_POST(self):
        if self.path != "/alert":
            self._send(404, '{"error":"not found"}')
            return
        payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        for alert in payload.get("alerts", []):
            threading.Thread(target=handle_alert, args=(alert,), daemon=True).start()
        self._send(202, '{"accepted":true}')


if __name__ == "__main__":
    audit({"event": "start", "environment": ENVIRONMENT, "auto_actions": AUTO_ACTIONS,
           "llm": bool(LLM_BASE_URL)})
    ThreadingHTTPServer(("0.0.0.0", 5001), Handler).serve_forever()
