"""Operational tools for an AI agent (lab, DEV only).

The same functions are used:
  - from the command line (this file), and
  - as MCP tools (mcp_server.py).

Safety rules built in:
  - allowlist of containers and JBoss areas
  - every change is DRY-RUN unless execute=True
  - rate limit: max 1 restart per target per RESTART_COOLDOWN_S
  - every call is written to the audit log (JSONL)

Examples:
  python ops_tools.py jboss-status --area server
  python ops_tools.py jboss-status --area datasource
  python ops_tools.py jboss-reload                 # dry-run
  python ops_tools.py jboss-reload --execute
  python ops_tools.py container-status --name demo-app
  python ops_tools.py container-restart --name demo-app --execute
  python ops_tools.py notify --subject "[P3] test" --body "hello"
"""
import argparse
import json
import os
import smtplib
import subprocess
import time
from datetime import datetime, timezone
from email.message import EmailMessage

ENVIRONMENT = os.environ.get("OPS_ENV", "DEV")
JBOSS_CONTAINER = os.environ.get("JBOSS_CONTAINER", "jboss")
JBOSS_CLI = os.environ.get("JBOSS_CLI", "/opt/jboss/wildfly/bin/jboss-cli.sh")
CONTAINER_ALLOWLIST = set(os.environ.get("CONTAINER_ALLOWLIST", "demo-app,jboss").split(","))
CHANGE_ALLOWED_ENVS = {"DEV", "TEST"}
RESTART_COOLDOWN_S = int(os.environ.get("RESTART_COOLDOWN_S", "900"))
AUDIT_FILE = os.environ.get("AUDIT_FILE", "audit.jsonl")
SMTP_HOST = os.environ.get("SMTP_HOST", "localhost")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "1025"))
MAIL_TO = os.environ.get("MAIL_TO", "ops-team@example.local")

JBOSS_AREAS = {
    "server": ":read-attribute(name=server-state)",
    "deployments": "/deployment=*:read-attribute(name=status)",
    "datasource": "/subsystem=datasources/data-source=ExampleDS:test-connection-in-pool",
}


def _audit(tool, args, result):
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "env": ENVIRONMENT, "user": os.environ.get("USERNAME") or os.environ.get("USER"),
             "tool": tool, "args": args, "result": result}
    with open(AUDIT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return result


def _run(cmd, timeout=90):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except FileNotFoundError:
        return 127, f"command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s"


def _jboss_cli(command):
    return _run(["docker", "exec", JBOSS_CONTAINER, JBOSS_CLI, "--connect", f"--commands={command}"])


def _last_change(tool, target):
    """Timestamp of the last executed change for this target (from audit log)."""
    try:
        with open(AUDIT_FILE, encoding="utf-8") as f:
            for line in reversed(f.read().splitlines()):
                e = json.loads(line)
                if e["tool"] == tool and e["args"].get("target") == target and e["result"].get("executed"):
                    return datetime.fromisoformat(e["ts"]).timestamp()
    except (OSError, ValueError, KeyError):
        pass
    return None


def _change_guard(tool, target):
    """Return None if the change is allowed, else the reason."""
    if ENVIRONMENT not in CHANGE_ALLOWED_ENVS:
        return f"changes not allowed in {ENVIRONMENT} (prepare only, a human executes)"
    last = _last_change(tool, target)
    if last and time.time() - last < RESTART_COOLDOWN_S:
        return f"cooldown: last change {int(time.time() - last)}s ago (< {RESTART_COOLDOWN_S}s)"
    return None


# ------------------------------------------------------------------ read-only tools
def jboss_status(area="server"):
    """Read-only. Check a JBoss/WildFly area: server | deployments | datasource."""
    if area not in JBOSS_AREAS:
        return _audit("jboss_status", {"area": area},
                      {"ok": False, "error": f"unknown area, allowed: {sorted(JBOSS_AREAS)}"})
    rc, out = _jboss_cli(JBOSS_AREAS[area])
    healthy = rc == 0 and '"outcome" => "success"' in out and (
        area != "server" or '"running"' in out)
    return _audit("jboss_status", {"area": area},
                  {"ok": rc == 0, "healthy": healthy, "command": JBOSS_AREAS[area], "output": out[-2000:]})


def container_status(name):
    """Read-only. Status, health and last 20 log lines of a container."""
    rc, state = _run(["docker", "inspect", "--format",
                      "{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}} "
                      "restarts={{.RestartCount}} started={{.State.StartedAt}}", name])
    _, logs = _run(["docker", "logs", "--tail", "20", name])
    healthy = rc == 0 and state.startswith("running") and "unhealthy" not in state
    return _audit("container_status", {"name": name},
                  {"ok": rc == 0, "healthy": healthy, "state": state, "last_logs": logs[-3000:]})


# ------------------------------------------------------------------ change tools
def jboss_reload(execute=False):
    """CHANGE. Reload JBoss/WildFly server. Dry-run unless execute=True."""
    target = JBOSS_CONTAINER
    plan = f"docker exec {target} jboss-cli.sh --connect --commands=:reload"
    if not execute:
        return _audit("jboss_reload", {"target": target, "execute": False},
                      {"executed": False, "dry_run": True, "plan": plan})
    reason = _change_guard("jboss_reload", target)
    if reason:
        return _audit("jboss_reload", {"target": target, "execute": True},
                      {"executed": False, "blocked": reason, "plan": plan})
    rc, out = _jboss_cli(":reload")
    time.sleep(10)
    after = jboss_status("server")
    return _audit("jboss_reload", {"target": target, "execute": True},
                  {"executed": rc == 0, "output": out[-1000:], "verify_after": after.get("healthy")})


def container_restart(name, execute=False):
    """CHANGE. Restart a container from the allowlist. Dry-run unless execute=True."""
    plan = f"docker restart {name}"
    if name not in CONTAINER_ALLOWLIST:
        return _audit("container_restart", {"target": name, "execute": execute},
                      {"executed": False, "blocked": f"{name} not on allowlist {sorted(CONTAINER_ALLOWLIST)}"})
    if not execute:
        return _audit("container_restart", {"target": name, "execute": False},
                      {"executed": False, "dry_run": True, "plan": plan})
    reason = _change_guard("container_restart", name)
    if reason:
        return _audit("container_restart", {"target": name, "execute": True},
                      {"executed": False, "blocked": reason, "plan": plan})
    before = container_status(name)
    rc, out = _run(["docker", "restart", "-t", "10", name])
    time.sleep(15)
    after = container_status(name)
    return _audit("container_restart", {"target": name, "execute": True},
                  {"executed": rc == 0, "output": out, "state_before": before.get("state"),
                   "state_after": after.get("state"), "verify_after": after.get("healthy")})


def notify(subject, body):
    """Send an e-mail (Mailpit in the lab)."""
    msg = EmailMessage()
    msg["From"] = "ai-agent@example.local"
    msg["To"] = MAIL_TO
    msg["Subject"] = subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as s:
            s.send_message(msg)
        res = {"sent": True, "to": MAIL_TO}
    except OSError as e:
        res = {"sent": False, "error": str(e)}
    return _audit("notify", {"subject": subject}, res)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("jboss-status"); s.add_argument("--area", default="server", choices=JBOSS_AREAS)
    s = sub.add_parser("jboss-reload"); s.add_argument("--execute", action="store_true")
    s = sub.add_parser("container-status"); s.add_argument("--name", required=True)
    s = sub.add_parser("container-restart"); s.add_argument("--name", required=True); s.add_argument("--execute", action="store_true")
    s = sub.add_parser("notify"); s.add_argument("--subject", required=True); s.add_argument("--body", required=True)
    a = p.parse_args()
    result = {
        "jboss-status": lambda: jboss_status(a.area),
        "jboss-reload": lambda: jboss_reload(a.execute),
        "container-status": lambda: container_status(a.name),
        "container-restart": lambda: container_restart(a.name, a.execute),
        "notify": lambda: notify(a.subject, a.body),
    }[a.cmd]()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
