"""Demo application for the workshop lab.

Only the Python standard library is used, so there is nothing to install.

Endpoints:
  /         fast answer (200)
  /slow     slow answer (0.5-2.5 s)
  /error    error answer (500) with an ERROR log entry
  /health   health check for Docker and agents
  /metrics  Prometheus metrics (text format)

Logs are JSON lines in /var/log/demo/app.log (the OpenTelemetry Collector
reads this file and sends it to Loki) and on stdout (docker logs).
"""
import json
import os
import random
import threading
import time
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOG_FILE = os.environ.get("LOG_FILE", "/var/log/demo/app.log")
PORT = int(os.environ.get("PORT", "8000"))
BUCKETS = [0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0]

_lock = threading.Lock()
_requests = {}  # (path, status) -> count
_hist = {}  # path -> {"buckets": [...], "sum": float, "count": int}

ERRORS = [
    ("DB_POOL", "IJ000453: Unable to get managed connection for java:jboss/datasources/AppDS - pool exhausted (max=20)"),
    ("DB_TIMEOUT", "SQLTransientConnectionException: Connection to db-core:5432 timed out after 30000 ms"),
    ("UPSTREAM", "Upstream payments-api returned HTTP 503 Service Unavailable"),
]


def log(level, msg, **fields):
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "level": level,
        "service": "demo-app",
        "msg": msg,
        **fields,
    }
    line = json.dumps(entry, ensure_ascii=False)
    print(line, flush=True)
    try:
        os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass  # logging must never stop the app


def observe(path, status, seconds):
    with _lock:
        key = (path, status)
        _requests[key] = _requests.get(key, 0) + 1
        h = _hist.setdefault(path, {"buckets": [0] * len(BUCKETS), "sum": 0.0, "count": 0})
        for i, b in enumerate(BUCKETS):
            if seconds <= b:
                h["buckets"][i] += 1
        h["sum"] += seconds
        h["count"] += 1


def render_metrics():
    out = [
        "# HELP demo_requests_total Number of HTTP requests.",
        "# TYPE demo_requests_total counter",
    ]
    with _lock:
        for (path, status), n in sorted(_requests.items()):
            out.append(f'demo_requests_total{{path="{path}",status="{status}"}} {n}')
        out += [
            "# HELP demo_request_duration_seconds Request duration.",
            "# TYPE demo_request_duration_seconds histogram",
        ]
        for path, h in sorted(_hist.items()):
            for b, n in zip(BUCKETS, h["buckets"]):
                out.append(f'demo_request_duration_seconds_bucket{{path="{path}",le="{b}"}} {n}')
            out.append(f'demo_request_duration_seconds_bucket{{path="{path}",le="+Inf"}} {h["count"]}')
            out.append(f'demo_request_duration_seconds_sum{{path="{path}"}} {h["sum"]:.6f}')
            out.append(f'demo_request_duration_seconds_count{{path="{path}"}} {h["count"]}')
    return "\n".join(out) + "\n"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # silence default access log
        pass

    def _send(self, status, body, ctype="application/json"):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        start = time.perf_counter()
        path = self.path.split("?")[0]
        status = 200
        try:
            if path == "/metrics":
                self._send(200, render_metrics(), "text/plain; version=0.0.4")
                return
            if path == "/health":
                self._send(200, '{"status":"UP"}')
                return
            if path == "/":
                self._send(200, '{"ok":true}')
            elif path == "/slow":
                delay = random.uniform(0.5, 2.5)
                time.sleep(delay)
                if delay > 2.0:
                    log("WARN", "Slow request", path=path, duration_ms=int(delay * 1000))
                self._send(200, '{"ok":true,"slow":true}')
            elif path == "/error":
                code, text = random.choice(ERRORS)
                status = 500
                log("ERROR", text, path=path, error_code=code,
                    trace_id=f"{random.getrandbits(64):016x}")
                self._send(500, json.dumps({"error": code}))
            else:
                status = 404
                self._send(404, '{"error":"not found"}')
        except Exception:  # pragma: no cover - lab safety net
            status = 500
            log("ERROR", "Unhandled exception", path=path, stack=traceback.format_exc())
            self._send(500, '{"error":"internal"}')
        finally:
            if path not in ("/metrics", "/health"):
                observe(path, str(status), time.perf_counter() - start)


if __name__ == "__main__":
    log("INFO", "demo-app starting", port=PORT)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
