"""Check that the lab stack works. Run on the host after `docker compose up -d`:

    python verify.py

Only the Python standard library is used (Windows, Linux, macOS).
Exit code 0 = all checks PASS.
"""
import json
import subprocess
import sys
import time
import urllib.parse
import urllib.request

CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


@check("demo-app /health")
def _():
    s, b = get("http://localhost:8000/health")
    return s == 200 and "UP" in b, b.strip()


@check("demo-app /metrics has demo_requests_total")
def _():
    _, b = get("http://localhost:8000/metrics")
    return "demo_requests_total" in b, f"{b.count('demo_requests_total{')} series"


@check("Loki ready")
def _():
    s, b = get("http://localhost:3100/ready")
    return s == 200, b.strip()


@check("Loki has demo-app logs (last 15 min)")
def _():
    q = urllib.parse.urlencode({"query": 'count_over_time({service_name="demo-app"}[15m])'})
    _, b = get(f"http://localhost:3100/loki/api/v1/query?{q}")
    res = json.loads(b)["data"]["result"]
    n = int(float(res[0]["value"][1])) if res else 0
    return n > 0, f"{n} log lines"


@check("Prometheus ready")
def _():
    s, _ = get("http://localhost:9090/-/ready")
    return s == 200, "ready"


@check("Prometheus target demo-app is UP")
def _():
    q = urllib.parse.urlencode({"query": 'up{job="demo-app"}'})
    _, b = get(f"http://localhost:9090/api/v1/query?{q}")
    res = json.loads(b)["data"]["result"]
    return bool(res) and res[0]["value"][1] == "1", f"up={res[0]['value'][1] if res else 'none'}"


@check("Prometheus alert rules loaded (3)")
def _():
    _, b = get("http://localhost:9090/api/v1/rules")
    names = [r["name"] for g in json.loads(b)["data"]["groups"] for r in g["rules"]]
    return len(names) == 3, ", ".join(names)


@check("Alertmanager ready")
def _():
    s, _ = get("http://localhost:9093/-/ready")
    return s == 200, "ready"


@check("alert-receiver /health")
def _():
    _, b = get("http://localhost:5001/health")
    return '"UP"' in b, b.strip()


@check("Grafana /api/health")
def _():
    _, b = get("http://localhost:3000/api/health")
    return '"ok"' in b, json.loads(b).get("version", "")


@check("Mailpit UI")
def _():
    s, _ = get("http://localhost:8025/")
    return s == 200, "http://localhost:8025"


@check("JBoss (WildFly) server-state = running")
def _():
    out = subprocess.run(
        ["docker", "exec", "jboss", "/opt/jboss/wildfly/bin/jboss-cli.sh", "--connect",
         "--commands=:read-attribute(name=server-state)"],
        capture_output=True, text=True, timeout=60)
    return '"running"' in out.stdout, (out.stdout or out.stderr).strip().replace("\n", " ")[:80]


def main():
    print(f"AI Ops lab - verify ({time.strftime('%H:%M:%S')})\n")
    failed = 0
    for name, fn in CHECKS:
        try:
            ok, info = fn()
        except Exception as e:  # noqa: BLE001
            ok, info = False, f"{type(e).__name__}: {e}"
        failed += not ok
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<45} {info}")
    print(f"\nSummary: {len(CHECKS) - failed}/{len(CHECKS)} PASS")
    if failed:
        print("See README.md -> 'Najczestsze problemy'.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
