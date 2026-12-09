"""Log analysis with an LLM - with checks against hallucination.

Pipeline:
  1. read the log, number every line            (evidence = line numbers)
  2. reduce noise: mask variable parts, group into templates, count
  3. build a small context: template summary + first errors + lines around them
  4. ask the LLM for STRICT JSON (suspected source, evidence, fix, confidence)
  5. VERIFY the answer in code: every cited line must exist and the quote
     must really be in that line. Unverified findings are flagged.

Usage:
  python analyze_logs.py sample-incident.log --dry-run      # no LLM, shows context + prompt
  python analyze_logs.py sample-incident.log                # LLM via OpenAI-compatible API
  python analyze_logs.py sample-incident.log --runbooks known-errors.md

Env (OpenAI-compatible endpoint: Ollama, vLLM, LM Studio, Azure OpenAI proxy...):
  LLM_BASE_URL=http://localhost:11434/v1   LLM_MODEL=qwen2.5:7b   LLM_API_KEY=(optional)
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from collections import OrderedDict

LEVEL_RE = re.compile(r"\b(TRACE|DEBUG|INFO|WARN|WARNING|ERROR|FATAL|SEVERE)\b")
MASKS = [
    (re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}[,.]\d+\s*"), ""),          # timestamp
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"), "<UUID>"),
    (re.compile(r"\b\d{1,3}(\.\d{1,3}){3}(:\d+)?\b"), "<IP>"),
    (re.compile(r"\b[0-9a-f]{16,}\b"), "<HEX>"),
    (re.compile(r"\((default task|EJB default|MSC service thread)[^)]*\)"), "(<THREAD>)"),
    (re.compile(r"\d+"), "<N>"),
]

SYSTEM_PROMPT = """You are a senior operations engineer analysing an incident.
RULES:
- Use ONLY the log lines given below. Do not invent log lines, components or numbers.
- Every finding MUST cite line numbers in the form of integers and a short exact quote
  (max 12 words) copied from that line.
- Find the FIRST cause in time, not the most frequent message. Frequent repeated
  messages are often noise.
- If the logs are not enough, set "root_cause_determined": false and list missing data.
- Answer in Polish. Output ONLY valid JSON with this schema:
{
  "summary": "1-2 sentences",
  "timeline": [{"line": int, "event": "..."}],
  "suspected_source": {"component": "...", "explanation": "...", "confidence": "high|medium|low"},
  "evidence": [{"line": int, "quote": "exact text from that line"}],
  "other_hypotheses": [{"hypothesis": "...", "how_to_confirm": "..."}],
  "noise": [{"template": "...", "why_not_relevant": "..."}],
  "suggested_fix": [{"step": "...", "risk": "low|medium|high", "needs_approval": true}],
  "root_cause_determined": true,
  "missing_data": ["..."]
}"""


def read_lines(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return [line.rstrip("\n") for line in f]


def level_of(line):
    m = LEVEL_RE.search(line[:80])
    return (m.group(1).replace("WARNING", "WARN") if m else "OTHER")


def template_of(line):
    t = line
    for rx, rep in MASKS:
        t = rx.sub(rep, t)
    return t.strip()


def summarize(lines):
    groups = OrderedDict()
    for no, line in enumerate(lines, 1):
        if not line.strip():
            continue
        t = template_of(line)
        g = groups.setdefault(t, {"level": level_of(line), "count": 0, "first": no, "last": no})
        g["count"] += 1
        g["last"] = no
    return groups


def build_context(lines, groups, before=10, after=3, max_lines=60):
    """Pick lines the model must see:
    - the first line of EVERY template (rare INFO lines like 'job started' matter),
    - a window before and after the first ERROR (the cause is usually just before it).
    """
    picked = {g["first"] for g in groups.values()}
    errs = [no for no, l in enumerate(lines, 1) if level_of(l) in ("ERROR", "FATAL", "SEVERE")]
    if errs:
        picked.update(range(max(1, errs[0] - before), errs[0] + after + 1))
    return sorted(n for n in picked if 1 <= n <= len(lines))[:max_lines]


def make_prompt(lines, groups, chosen, runbooks=""):
    tmpl = "\n".join(
        f'- {g["level"]:<5} x{g["count"]:<4} lines {g["first"]}-{g["last"]}: {t[:160]}'
        for t, g in sorted(groups.items(), key=lambda kv: kv[1]["first"]))
    ctx = "\n".join(f"[L{n}] {lines[n-1]}" for n in chosen)
    kb = f"\n\nKNOWN ERRORS / RUNBOOKS (internal knowledge, may be used for suggested_fix):\n{runbooks}" if runbooks else ""
    return (f"LOG FILE: {len(lines)} lines.\n\nTEMPLATES (masked, with count and line range):\n{tmpl}"
            f"\n\nSELECTED LOG LINES:\n{ctx}{kb}\n\nReturn the JSON now.")


def call_llm(system, user):
    base = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/")
    body = {
        "model": os.environ.get("LLM_MODEL", "qwen2.5:7b"),
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    req = urllib.request.Request(f"{base}/chat/completions", json.dumps(body).encode(), headers)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def parse_json(text):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, re.S)  # model wrapped JSON in text
        return json.loads(m.group(0)) if m else None


def norm(s):
    return re.sub(r"\s+", " ", s).strip().lower()


def verify(answer, lines):
    """Check every citation against the real log. Returns list of problems."""
    problems = []
    required = ["summary", "suspected_source", "evidence", "suggested_fix", "root_cause_determined"]
    for k in required:
        if k not in answer:
            problems.append(f"missing field: {k}")
    for i, ev in enumerate(answer.get("evidence", [])):
        n, q = ev.get("line"), str(ev.get("quote", ""))
        if not isinstance(n, int) or not 1 <= n <= len(lines):
            problems.append(f"evidence[{i}]: line {n} does not exist")
            ev["verified"] = False
        elif norm(q) not in norm(lines[n - 1]):
            problems.append(f"evidence[{i}]: quote not found in line {n}: '{q}'")
            ev["verified"] = False
        else:
            ev["verified"] = True
    for i, t in enumerate(answer.get("timeline", [])):
        n = t.get("line")
        if not isinstance(n, int) or not 1 <= n <= len(lines):
            problems.append(f"timeline[{i}]: line {n} does not exist")
    if answer.get("root_cause_determined") and not any(e.get("verified") for e in answer.get("evidence", [])):
        problems.append("root cause claimed, but no verified evidence")
    return problems


def report(answer, problems):
    ss = answer.get("suspected_source", {})
    out = [
        "=" * 70,
        f"PODSUMOWANIE: {answer.get('summary', '')}",
        f"PODEJRZEWANE ŹRÓDŁO: {ss.get('component', '?')}  (pewność: {ss.get('confidence', '?')})",
        f"  {ss.get('explanation', '')}",
        "DOWODY:",
        *[f"  [{'OK ' if e.get('verified') else 'NIE'}] L{e.get('line')}: \"{e.get('quote')}\"" for e in answer.get("evidence", [])],
        "OŚ CZASU:",
        *[f"  L{t.get('line')}: {t.get('event')}" for t in answer.get("timeline", [])],
        "INNE HIPOTEZY:",
        *[f"  - {h.get('hypothesis')}  -> sprawdź: {h.get('how_to_confirm')}" for h in answer.get("other_hypotheses", [])],
        "SZUM (pominięte):",
        *[f"  - {n.get('template', '')[:80]}" for n in answer.get("noise", [])],
        "SUGEROWANA NAPRAWA (wymaga zatwierdzenia):",
        *[f"  - [{s.get('risk')}] {s.get('step')}" for s in answer.get("suggested_fix", [])],
        f"PRZYCZYNA USTALONA: {answer.get('root_cause_determined')}   BRAKUJĄCE DANE: {answer.get('missing_data', [])}",
        "-" * 70,
        "WERYFIKACJA ODPOWIEDZI MODELU: " + ("OK - wszystkie cytaty znalezione w logu" if not problems else "PROBLEMY:"),
        *[f"  ! {p}" for p in problems],
        "=" * 70,
    ]
    return "\n".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("logfile")
    p.add_argument("--dry-run", action="store_true", help="no LLM: print templates, context and prompt")
    p.add_argument("--runbooks", help="optional file with known errors / runbooks (RAG light)")
    p.add_argument("--json-out", help="save verified JSON answer to this file")
    a = p.parse_args()

    lines = read_lines(a.logfile)
    groups = summarize(lines)
    chosen = build_context(lines, groups)
    runbooks = open(a.runbooks, encoding="utf-8").read() if a.runbooks else ""
    user = make_prompt(lines, groups, chosen, runbooks)

    print(f"Log: {len(lines)} lines -> {len(groups)} templates -> {len(chosen)} lines sent to the model\n")
    if a.dry_run:
        print("----- SYSTEM PROMPT -----\n" + SYSTEM_PROMPT)
        print("\n----- USER PROMPT -----\n" + user)
        return

    raw = call_llm(SYSTEM_PROMPT, user)
    answer = parse_json(raw)
    if answer is None:
        print("Model did not return JSON. Raw answer:\n" + raw)
        sys.exit(2)
    problems = verify(answer, lines)
    print(report(answer, problems))
    if a.json_out:
        json.dump({"answer": answer, "verification_problems": problems}, open(a.json_out, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
