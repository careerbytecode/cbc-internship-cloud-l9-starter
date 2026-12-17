"""Practice telemetry of the Cloud & DevOps internship, Level 2 (CareerByteCode). Plain Python 3, nothing to install, offline.
Every set (1-20) is one practice online service with one week (10 to 16 March 2025) of what a real team sees:
logs/requests.jsonl (one JSON line per request: time, endpoint, status, milliseconds, app version),
logs/metrics.csv (CPU %, memory MB and requests per minute, every 5 minutes) and logs/deploys.csv (every release).
Somewhere in the week a release broke something. You find it like an SRE: measure, set SLOs, alert, explain, prevent."""
import datetime as _dt
import json
import random

SERVICES = ["Anna Notes", "Kaveri Bookings", "Sri Ram Payments", "Lotus Clinic App", "Nila Tickets", "Green Valley Orders",
            "Vision Stream", "Star Wallet", "Ganga Shop API", "Pearl Claims", "Orbit Chat", "Sunrise School App",
            "Bright Meter", "Royal Rooms", "Coral Pharmacy", "Summit Service Desk", "Lakeview Listings", "Maple Cart",
            "Horizon Check-in", "Unity Loans"]
CITIES = ["Chennai", "Madurai", "Bengaluru", "Coimbatore", "Pune", "Hyderabad", "Kochi", "Mumbai", "Delhi", "Jaipur",
          "Lucknow", "Kolkata", "Ahmedabad", "Mysuru", "Trichy", "Chandigarh", "Indore", "Goa", "Vizag", "Puducherry"]
ENDPOINTS = [("GET /api/items", 60, 0.40), ("GET /api/items/{id}", 45, 0.25), ("POST /api/items", 120, 0.12),
             ("GET /api/search", 180, 0.15), ("POST /api/login", 90, 0.08)]
START = _dt.datetime(2025, 3, 10)


def shop(s):
    """The practice service of set s (the name 'shop' keeps every internship's helper the same)."""
    s = max(1, min(20, int(s))); r = random.Random(2200 + s)
    return {"set": s, "biz": SERVICES[s - 1], "city": CITIES[s - 1], "kind": "online service with one week of telemetry",
            "bad_version": f"1.{4 + s % 3}.0", "bad_day": 2 + s % 3, "bad_endpoint": r.choice(["GET /api/search", "POST /api/items"]),
            "slo": 99.5, "latency_ms": 800, "leak_mb": 2 + s % 4}


def _week(s):
    A = shop(s); r = random.Random(5900 + 71 * s)
    versions = ["1.3.0"]
    deploys = [{"time": START.isoformat(sep=" "), "version": "1.3.0", "by": "pipeline", "note": "baseline"}]
    good_next = A["bad_version"].replace(".0", ".1")
    bad_at = START + _dt.timedelta(days=A["bad_day"], hours=14, minutes=5)
    fix_at = bad_at + _dt.timedelta(hours=3, minutes=10)
    deploys.append({"time": (START + _dt.timedelta(days=1, hours=11)).isoformat(sep=" "), "version": "1.3.1", "by": "pipeline", "note": "small fixes"})
    deploys.append({"time": bad_at.isoformat(sep=" "), "version": A["bad_version"], "by": "pipeline", "note": "new search ranking + cache change"})
    deploys.append({"time": fix_at.isoformat(sep=" "), "version": good_next, "by": "on-call", "note": "roll forward: fix + cache size"})
    reqs, metrics = [], []
    mem = 420.0
    for minute in range(7 * 24 * 60):
        t = START + _dt.timedelta(minutes=minute)
        ver = [d["version"] for d in deploys if _dt.datetime.fromisoformat(d["time"]) <= t][-1]
        bad = bad_at <= t < fix_at
        hour = t.hour
        load = 0.25 + 0.75 * max(0.0, 1 - abs(hour - 13) / 9) + 0.03 * (minute / 1440)   # busy in the afternoon, slowly growing
        n = int(load * 6 + r.random() * 2)
        for _ in range(n):
            ep, base, _w = r.choices(ENDPOINTS, weights=[e[2] for e in ENDPOINTS])[0]
            ms = int(r.lognormvariate(0, 0.45) * base)
            st = 200 if ep.startswith("GET") else 201
            if r.random() < 0.0015:
                st = 500
            if r.random() < 0.01:
                st = 404 if ep.startswith("GET") else 400
            if bad and ep == A["bad_endpoint"]:
                ms = int(ms * 6 + 300)
                if r.random() < 0.35:
                    st = 503
            reqs.append({"ts": (t + _dt.timedelta(seconds=r.randint(0, 59))).isoformat(sep=" "), "endpoint": ep, "status": st, "ms": ms, "version": ver})
        if minute % 5 == 0:
            if bad:
                mem += A["leak_mb"] * 2
            elif ver == good_next or ver == "1.3.0" or ver == "1.3.1":
                mem = max(420.0, mem - 15) if mem > 430 else mem + r.uniform(-1, 1)
            cpu = min(99.0, 12 + 55 * load + r.uniform(-3, 3) + (25 if bad else 0))
            metrics.append({"time": t.isoformat(sep=" "), "cpu": round(cpu, 1), "mem_mb": round(mem, 1), "rpm": n})
    reqs.sort(key=lambda x: x["ts"])
    return A, reqs, metrics, deploys


def write(s, root="."):
    """Writes logs/requests.jsonl, logs/metrics.csv and logs/deploys.csv of set s when missing. Returns the folder."""
    import csv, os
    folder = os.path.join(root, "logs")
    if all(os.path.exists(os.path.join(folder, n)) for n in ("requests.jsonl", "metrics.csv", "deploys.csv")):
        return folder
    os.makedirs(folder, exist_ok=True)
    A, reqs, metrics, deploys = _week(s)
    with open(os.path.join(folder, "requests.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for x in reqs:
            f.write(json.dumps(x) + "\n")
    for name, rows in (("metrics.csv", metrics), ("deploys.csv", deploys)):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows(rows)
    return folder
