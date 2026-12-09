---
name: log-triage
description: Analyse application or JBoss logs from an incident and report the suspected source of the problem and a suggested fix, with every claim tied to exact log lines. Use when someone pastes logs, points to a log file or Loki query, or asks why a service failed.
---

# Log triage with evidence

## Rules (against hallucination)
- Use **only** the log lines you were given or that you read with a tool. Do not use general knowledge as evidence.
- Every finding cites log line numbers like `[L123]`. A finding without a line number is not allowed.
- Separate **facts** (in the log) from **hypotheses** (your interpretation). Mark hypotheses with confidence: high / medium / low.
- If the logs do not show the cause, write `Root cause: not determined from these logs` and list which data is missing.
- Never propose a change on PROD as "done". Proposals are for a human to approve.

## Steps
1. Get the logs: a file path, a pasted fragment, or a Loki query (ask for time window and service if missing).
2. Reduce noise first: `python ../../04-analiza-logow/analyze_logs.py <file> --dry-run` prints grouped templates with counts, first and last line numbers.
3. Find the **first** error in time, not the most frequent one. Later errors are often consequences.
4. Build the timeline: first WARN, first ERROR, peak, last ERROR.
5. Write the report in this format:

```
Incident summary: <1-2 sentences>
Timeline: <time> [Lx] ... 
Suspected source: <component> - confidence <high|medium|low>
Evidence: [Lx] "<short quote>", [Ly] "<short quote>"
Other hypotheses: <what else could it be, and what would confirm it>
Suggested fix: <steps>, needs approval: yes
Missing data: <what would raise confidence>
```

## Known signatures (extend with your own incidents)
| Signature | Typical source |
|---|---|
| `IJ000453: Unable to get managed connection` | DB connection pool exhausted (slow queries, leak, too small pool) |
| `SQLTransientConnectionException ... timed out` | DB or network unreachable |
| `OutOfMemoryError: Java heap space` | Heap too small or memory leak |
| `HTTP 503` from upstream | Dependency service down or overloaded |
