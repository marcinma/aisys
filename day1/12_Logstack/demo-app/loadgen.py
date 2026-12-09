"""Load generator for demo-app.

Default mode "normal" runs forever (service "loadgen" in docker compose).
Other modes are started by hand to trigger alerts, for example:

  docker compose exec loadgen python loadgen.py --mode errors --seconds 120
  docker compose exec loadgen python loadgen.py --mode slow --seconds 180
"""
import argparse
import os
import random
import threading
import time
import urllib.error
import urllib.request

TARGET = os.environ.get("TARGET", "http://demo-app:8000")

MODES = {
    # mode: list of (path, weight)
    "normal": [("/", 90), ("/slow", 8), ("/error", 2)],
    "errors": [("/", 50), ("/error", 50)],
    "slow": [("/", 30), ("/slow", 70)],
}


def hit(path):
    try:
        urllib.request.urlopen(TARGET + path, timeout=10).read()
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        pass  # errors are expected in this lab


def run(mode, seconds, rps):
    paths, weights = zip(*MODES[mode])
    end = time.time() + seconds if seconds > 0 else float("inf")
    print(f"loadgen: mode={mode} rps={rps} seconds={seconds or 'forever'} target={TARGET}", flush=True)
    while time.time() < end:
        threading.Thread(target=hit, args=(random.choices(paths, weights)[0],), daemon=True).start()
        time.sleep(1.0 / rps)
    print("loadgen: done", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=MODES, default="normal")
    p.add_argument("--seconds", type=int, default=0, help="0 = forever")
    p.add_argument("--rps", type=float, default=5.0)
    a = p.parse_args()
    run(a.mode, a.seconds, a.rps)
