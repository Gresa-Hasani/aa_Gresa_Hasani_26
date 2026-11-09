"""
Network Intrusion Detection - IP Address Tracking

Reads a stream of login logs and raises one alert per IP the first time it has
N or more failed attempts inside a sliding, inclusive time window.

Hash tables used:
    windows   : dict  ip -> deque of (timestamp, server) failures inside the window
    servers   : dict  ip -> dict server -> count of that IP's failures on it in the window
    blacklist : set   of blacklisted IPs (O(1) membership query)
"""
import json
import random
import sys
import time
from collections import deque
from datetime import datetime, timedelta

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class IntrusionDetector:
    def __init__(self, threshold, window_minutes):
        if threshold < 1 or window_minutes < 0:
            raise ValueError("threshold must be >= 1 and window must be >= 0")
        self.threshold = threshold
        self.window = timedelta(minutes=window_minutes)
        self.windows = {}        # ip -> deque[(ts, server)]
        self.servers = {}        # ip -> {server: count}
        self.blacklist = set()
        self.recent = deque()    # every failure still in the window, in time order: (ts, ip)
        self.last_ts = None

    def _evict(self, now):
        """Drop every failure older than the window, for all IPs.
        Inclusive window: a failure at time t is kept while now - t <= window."""
        recent = self.recent
        while recent and now - recent[0][0] > self.window:
            _, ip = recent.popleft()
            # The globally oldest failure of this IP is also the leftmost one in its own deque.
            _, server = self.windows[ip].popleft()
            counts = self.servers[ip]
            counts[server] -= 1
            if counts[server] == 0:
                del counts[server]
            if not self.windows[ip]:       # IP has no failures left in the window: free its memory
                del self.windows[ip]
                del self.servers[ip]

    def process(self, ts, ip, server, failed):
        """Handle one log entry. Returns an alert dict, or None."""
        if self.last_ts is not None and ts < self.last_ts:
            raise ValueError(f"log out of order: {ts} comes after {self.last_ts}")
        self.last_ts = ts
        self._evict(ts)

        if not failed:
            return None

        # Record the failure (also for IPs that are already blacklisted).
        q = self.windows.get(ip)
        if q is None:
            q = self.windows[ip] = deque()
            self.servers[ip] = {}
        q.append((ts, server))
        counts = self.servers[ip]
        counts[server] = counts.get(server, 0) + 1
        self.recent.append((ts, ip))

        if ip in self.blacklist or len(q) < self.threshold:
            return None

        self.blacklist.add(ip)
        return {
            "time": ts,
            "ip": ip,
            "count": len(q),
            "span": ts - q[0][0],
            "servers": sorted(counts),
        }

    def is_blacklisted(self, ip):
        return ip in self.blacklist


def parse_line(line):
    e = json.loads(line)
    ts = datetime.strptime(e["timestamp"], TIME_FORMAT)
    return ts, e["ip"], e["server"], e["status"].upper() == "FAIL"


def format_minutes(span):
    minutes = span.total_seconds() / 60
    if minutes == int(minutes):
        minutes = int(minutes)
    return f"{minutes} minute" + ("" if minutes == 1 else "s")


def format_alert(a):
    return (f"ALERT at {a['time'].strftime(TIME_FORMAT)}:\n"
            f"IP: {a['ip']} - {a['count']} failed attempts in {format_minutes(a['span'])}\n"
            f"Servers affected: {', '.join(a['servers'])}\n"
            f"Status: BLACKLISTED")


def run(lines, threshold, window_minutes):
    det = IntrusionDetector(threshold, window_minutes)
    alerts = []
    for line in lines:
        line = line.strip()
        if line:
            a = det.process(*parse_line(line))
            if a:
                alerts.append(a)
    return det, alerts


# ---------------------------------------------------------------- checks

EXAMPLE = """
{"timestamp": "2025-10-23 14:00:00", "ip": "192.168.1.100", "server": "WEB-01", "status": "FAIL"}
{"timestamp": "2025-10-23 14:02:00", "ip": "192.168.1.100", "server": "WEB-02", "status": "FAIL"}
{"timestamp": "2025-10-23 14:03:00", "ip": "10.0.0.50", "server": "WEB-01", "status": "SUCCESS"}
{"timestamp": "2025-10-23 14:04:00", "ip": "192.168.1.100", "server": "WEB-03", "status": "FAIL"}
{"timestamp": "2025-10-23 14:05:00", "ip": "192.168.1.100", "server": "WEB-01", "status": "FAIL"}
{"timestamp": "2025-10-23 14:06:00", "ip": "10.0.0.75", "server": "WEB-02", "status": "FAIL"}
{"timestamp": "2025-10-23 14:07:00", "ip": "10.0.0.75", "server": "WEB-02", "status": "FAIL"}
{"timestamp": "2025-10-23 14:08:00", "ip": "10.0.0.75", "server": "WEB-03", "status": "FAIL"}
""".strip().splitlines()

EXPECTED = """ALERT at 2025-10-23 14:04:00:
IP: 192.168.1.100 - 3 failed attempts in 4 minutes
Servers affected: WEB-01, WEB-02, WEB-03
Status: BLACKLISTED
ALERT at 2025-10-23 14:08:00:
IP: 10.0.0.75 - 3 failed attempts in 2 minutes
Servers affected: WEB-02, WEB-03
Status: BLACKLISTED"""


def brute_force(events, threshold, window_minutes):
    """Slow reference: for every failure, rescan all earlier failures of the same IP."""
    window = timedelta(minutes=window_minutes)
    history, blacklist, alerts = {}, set(), []
    for ts, ip, server, failed in events:
        if not failed:
            continue
        history.setdefault(ip, []).append((ts, server))
        inside = [(t, s) for t, s in history[ip] if ts - t <= window]
        if ip not in blacklist and len(inside) >= threshold:
            blacklist.add(ip)
            alerts.append({"time": ts, "ip": ip, "count": len(inside),
                           "span": ts - inside[0][0],
                           "servers": sorted({s for _, s in inside})})
    return alerts


def random_events(n, n_ips, n_servers, seed):
    rng = random.Random(seed)
    ts = datetime(2025, 10, 23, 14, 0, 0)
    events = []
    for _ in range(n):
        ts += timedelta(seconds=rng.choice([0, 0, 1, 5, 30, 60, 120]))
        events.append((ts, f"10.0.0.{rng.randrange(n_ips)}",
                       f"WEB-{rng.randrange(n_servers) + 1:02d}", rng.random() < 0.6))
    return events


def self_check():
    print("=== Example from the assignment ===")
    det, alerts = run(EXAMPLE, threshold=3, window_minutes=10)
    output = "\n".join(format_alert(a) for a in alerts)
    print(output)
    print("matches expected output:", output == EXPECTED)
    print("is_blacklisted('192.168.1.100') ->", det.is_blacklisted("192.168.1.100"), "(expected True)")
    print("is_blacklisted('10.0.0.50')     ->", det.is_blacklisted("10.0.0.50"), "(expected False)")

    print("=== Inclusive window: failures at 14:00, 14:05, 14:10 with a 10-minute window ===")
    lines = [json.dumps({"timestamp": f"2025-10-23 14:{m:02d}:00", "ip": "1.1.1.1",
                         "server": "WEB-01", "status": "FAIL"}) for m in (0, 5, 10)]
    _, a = run(lines, 3, 10)
    print("alerts:", len(a), "(expected 1)")
    lines[2] = lines[2].replace("14:10:00", "14:10:01")
    _, a = run(lines, 3, 10)
    print("third failure at 14:10:01 -> alerts:", len(a), "(expected 0)")

    print("=== Random streams vs. brute force ===")
    ok = True
    for seed in range(200):
        events = random_events(300, n_ips=8, n_servers=4, seed=seed)
        n, w = 1 + seed % 6, seed % 15
        det = IntrusionDetector(n, w)
        fast = [a for a in (det.process(*e) for e in events) if a]
        if fast != brute_force(events, n, w):
            ok = False
            print("MISMATCH for seed", seed)
    print("200 random streams agree with brute force:", ok)


def benchmark(n=1_000_000):
    """1,000,000 events in one hour: 50,000 normal users (5% failures) and 100 attackers."""
    rng = random.Random(1)
    start_ts = datetime(2025, 10, 23, 14, 0, 0)
    events = []
    for i in range(n):
        ts = start_ts + timedelta(seconds=i * 3600 / n)
        if rng.random() < 0.01:
            ip, failed = f"66.6.6.{rng.randrange(100)}", True
        else:
            ip, failed = f"10.{rng.randrange(200)}.0.{rng.randrange(250)}", rng.random() < 0.05
        events.append((ts, ip, f"WEB-{rng.randrange(20) + 1:02d}", failed))
    det = IntrusionDetector(threshold=5, window_minutes=10)
    start = time.perf_counter()
    alerts = sum(1 for e in events if det.process(*e))
    sec = time.perf_counter() - start
    print(f"=== Benchmark: {n:,} events ===")
    print(f"{sec:.2f} s, {n / sec:,.0f} events/s, {alerts:,} alerts, "
          f"{len(det.windows):,} IPs still tracked in the window")


if __name__ == "__main__":
    # python intrusion.py                         -> checks
    # python intrusion.py --benchmark             -> 1,000,000 events
    # python intrusion.py logs.jsonl 3 10         -> real file: threshold N, window in minutes
    if len(sys.argv) == 1:
        self_check()
    elif sys.argv[1] == "--benchmark":
        benchmark()
    else:
        with open(sys.argv[1], encoding="utf-8") as f:
            _, alerts = run(f, int(sys.argv[2]), float(sys.argv[3]))
        for a in alerts:
            print(format_alert(a))