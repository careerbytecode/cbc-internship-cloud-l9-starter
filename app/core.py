"""The core of the release health check: last week's normal (learned from the telemetry of your service, plain Python) and
the SLO of your Level 2 work: 99.5% good requests and 800 ms. No web code here."""
import random
from collections import defaultdict

import ops_data as DD

from app.my_set import SET   # Day 1 writes app/my_set.py with your set number;      # your set number: the service the check learns from
TITLE = "Release health check"
FIELDS = {"error_pct": {"type": "float", "min": 0.0, "max": 100.0}, "p95_ms": {"type": "int", "min": 0, "max": 60000},
          "cpu_pct": {"type": "int", "min": 0, "max": 100}, "mem_growth_mb": {"type": "float", "min": -1000.0, "max": 1000.0}}
_M = {}            # what was learned, made once per run


def _p95(values):
    v = sorted(values)
    return v[int(0.95 * (len(v) - 1))] if v else 0


def model():
    """Groups the week into hours (error %, p95, CPU, memory growth) and keeps the p95 of the healthy releases as normal."""
    if _M:
        return _M
    A, reqs, metrics, deploys = DD._week(SET)
    by, met = defaultdict(list), defaultdict(list)
    for q in reqs:
        by[q["ts"][:13]].append(q)
    for m in metrics:
        met[m["time"][:13]].append(m)
    hours = {}
    for h, qs in by.items():
        ms = met.get(h, [])
        hours[h] = {"error_pct": round(100 * sum(q["status"] >= 500 for q in qs) / len(qs), 2), "p95_ms": _p95([q["ms"] for q in qs]),
                    "cpu_pct": int(max((m["cpu"] for m in ms), default=0)), "mem_growth_mb": round(ms[-1]["mem_mb"] - ms[0]["mem_mb"], 1) if ms else 0.0,
                    "bad": 2 * sum(q["version"] == A["bad_version"] for q in qs) >= len(qs)}
    normal = _p95([q["ms"] for q in reqs if q["version"] != A["bad_version"]])
    _M.update(A=A, hours=hours, normal_p95=normal, slo=A["slo"], limit_ms=A["latency_ms"])
    return _M


def predict(x):
    """x = the last hour after a release. Returns label, score (risk 0-100) and every reason that added risk."""
    m = model(); budget = round(100 - m["slo"], 2); pts, why = 0, []
    if x["error_pct"] >= 4 * budget:
        pts += 50; why.append(f"errors {x['error_pct']}% burn the {budget}% error budget fast")
    elif x["error_pct"] >= budget:
        pts += 20; why.append(f"errors {x['error_pct']}% are over the {budget}% budget")
    if x["p95_ms"] >= m["limit_ms"]:
        pts += 40; why.append(f"p95 {x['p95_ms']} ms is over the {m['limit_ms']} ms SLO")
    if x["p95_ms"] >= 1.5 * m["normal_p95"]:
        pts += 15; why.append(f"p95 is {x['p95_ms'] / m['normal_p95']:.1f}x last week's normal ({m['normal_p95']} ms)")
    if x["cpu_pct"] >= 85:
        pts += 15; why.append(f"CPU {x['cpu_pct']}%")
    if x["mem_growth_mb"] >= 10:
        pts += 25; why.append(f"memory grew {x['mem_growth_mb']} MB in an hour (a leak?)")
    label = "roll back" if pts >= 60 else "watch" if pts >= 25 else "healthy"
    return {"label": label, "score": min(100, pts), "why": why or ["inside the SLO and like last week"]}


def sample(s, k):
    """A real hour of set s's practice week (every 4th one from the broken release)."""
    m = model(); r = random.Random(7300 + 19 * s + k)
    hs = sorted(h for h, v in m["hours"].items() if v["bad"] == (k % 4 == 3))
    return {c: v for c, v in m["hours"][r.choice(hs)].items() if c in FIELDS}


CASES = [   # 8 hours a senior SRE checked: 4 calm hours, 4 hours of a broken release
    ({"error_pct": 0.1, "p95_ms": 220, "cpu_pct": 45, "mem_growth_mb": 0.5}, "healthy"),
    ({"error_pct": 0.0, "p95_ms": 180, "cpu_pct": 30, "mem_growth_mb": -2.0}, "healthy"),
    ({"error_pct": 0.3, "p95_ms": 260, "cpu_pct": 60, "mem_growth_mb": 1.0}, "healthy"),
    ({"error_pct": 0.2, "p95_ms": 240, "cpu_pct": 70, "mem_growth_mb": 0.0}, "healthy"),
    ({"error_pct": 5.0, "p95_ms": 2400, "cpu_pct": 90, "mem_growth_mb": 48.0}, "roll back"),
    ({"error_pct": 3.5, "p95_ms": 1500, "cpu_pct": 80, "mem_growth_mb": 20.0}, "roll back"),
    ({"error_pct": 8.0, "p95_ms": 900, "cpu_pct": 95, "mem_growth_mb": 0.0}, "roll back"),
    ({"error_pct": 2.5, "p95_ms": 1200, "cpu_pct": 70, "mem_growth_mb": 60.0}, "roll back"),
]
