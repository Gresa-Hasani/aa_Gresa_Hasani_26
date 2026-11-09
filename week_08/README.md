# Network Intrusion Detection: IP Address Tracking with Hash Tables

A security system reads a stream of login logs (`timestamp`, `ip`, `server`, `status`) and must find IP addresses that make **N or more failed logins inside a sliding time window**. When an IP reaches the threshold for the first time, the system raises one alert with the number of failures and the servers they hit, then blacklists the IP. Later failures from that IP are still recorded but raise no new alert.

The window is **inclusive**: with a 10-minute window, failures at 14:00, 14:05 and 14:10 count together.

Hash tables (Python `dict` and `set`) find an IP's history in Θ(1) average time, and deques let old failures leave the window from the front in Θ(1). Together they make every log entry cost Θ(1) amortized, so the system can keep up with millions of entries per hour.

## Files

| File | Description |
|---|---|
| `intrusion.py` | `IntrusionDetector` (`process`, `_evict`, `is_blacklisted`), `parse_line`, `format_alert`, `run`, plus a self-check (assignment example, inclusive-window test, 200 random streams against a brute-force reference) and a 1,000,000-event benchmark |

## How to run

```
python intrusion.py                      # self-check
python intrusion.py --benchmark          # 1,000,000 events in one hour of traffic
python intrusion.py logs.jsonl 3 10      # own file: one JSON log per line, threshold N, window in minutes
```

Output of `python intrusion.py`:

```
=== Example from the assignment ===
ALERT at 2025-10-23 14:04:00:
IP: 192.168.1.100 - 3 failed attempts in 4 minutes
Servers affected: WEB-01, WEB-02, WEB-03
Status: BLACKLISTED
ALERT at 2025-10-23 14:08:00:
IP: 10.0.0.75 - 3 failed attempts in 2 minutes
Servers affected: WEB-02, WEB-03
Status: BLACKLISTED
matches expected output: True
is_blacklisted('192.168.1.100') -> True (expected True)
is_blacklisted('10.0.0.50')     -> False (expected False)
=== Inclusive window: failures at 14:00, 14:05, 14:10 with a 10-minute window ===
alerts: 1 (expected 1)
third failure at 14:10:01 -> alerts: 0 (expected 0)
=== Random streams vs. brute force ===
200 random streams agree with brute force: True
```

No external packages are needed; everything uses the Python standard library.

## Data structures

| Name | Type | Holds |
|---|---|---|
| `windows` | `dict`: ip → `deque` of `(timestamp, server)` | the IP's failures that are still inside the window, oldest first |
| `servers` | `dict`: ip → `dict` server → count | how many of those failures hit each server |
| `blacklist` | `set` of ip | every IP that has already been alerted |
| `recent` | `deque` of `(timestamp, ip)` | every failure of every IP still inside the window, oldest first |

An IP is in `windows` and `servers` only while it has at least one failure inside the window, so memory depends on the traffic of the last few minutes, not on every IP ever seen.

## Approach

### process(ts, ip, server, failed)

```
if ts is earlier than the previous log: error (logs must be in time order)
evict(ts)
if the login succeeded: return
append (ts, server) to windows[ip], add 1 to servers[ip][server], append (ts, ip) to recent
if ip is in blacklist or len(windows[ip]) < N: return     # recorded, but no alert
add ip to blacklist
alert: count = len(windows[ip])
       span  = ts - (first timestamp in windows[ip])
       servers affected = sorted keys of servers[ip]
```

The failure is recorded **before** the blacklist check, so a blacklisted IP still has its full history (the 14:05 failure in the example).

### evict(now)

```
while recent is not empty and now - (oldest timestamp in recent) > window:
    (t, ip) = recent.popleft()
    windows[ip].popleft()                 # the same failure
    servers[ip][its server] -= 1, delete the server if it reaches 0
    delete ip from windows and servers if it has no failures left
```

The test is `>`, not `>=`: a failure exactly `window` minutes old stays, which makes the window inclusive.

The oldest failure in `recent` that belongs to some IP is always the **first** element of that IP's deque, because both deques receive failures in the same time order. So `windows[ip].popleft()` removes exactly the failure that `recent` just removed, without searching.

Evicting for **all** IPs on every log (not only for the current IP) is what frees the memory of IPs that stop sending traffic.

### Counting servers with a counter table

A plain `set` of servers per IP would not work, because when a failure leaves the window we cannot tell whether the same IP has another failure on that server still inside. The counter table answers that: a server is removed only when its count drops to 0. In the example, `10.0.0.75` has `{WEB-02: 2, WEB-03: 1}`, and the alert lists `WEB-02, WEB-03`.

### brute_force (reference for testing)

For every failure it rescans the IP's entire history and keeps the failures with `now - t <= window`. This is obviously correct but Θ(k) per log for an IP with k failures. The self-check runs 200 random streams (300 logs each, threshold 1 to 6, window 0 to 14 minutes) through both versions and compares every alert field.

## Results for the dataset

Threshold 3, window 10 minutes:

| Time | IP | Server | Status | Failures in window | Servers in window | Output |
|---|---|---|---|---|---|---|
| 14:00 | 192.168.1.100 | WEB-01 | FAIL | 1 | WEB-01 | – |
| 14:02 | 192.168.1.100 | WEB-02 | FAIL | 2 | WEB-01, WEB-02 | – |
| 14:03 | 10.0.0.50 | WEB-01 | SUCCESS | – | – | – (successes are not counted) |
| 14:04 | 192.168.1.100 | WEB-03 | FAIL | **3** | WEB-01, WEB-02, WEB-03 | **ALERT**, span 14:00 → 14:04 = 4 minutes |
| 14:05 | 192.168.1.100 | WEB-01 | FAIL | 4 | WEB-01 (×2), WEB-02, WEB-03 | – (already blacklisted) |
| 14:06 | 10.0.0.75 | WEB-02 | FAIL | 1 | WEB-02 | – |
| 14:07 | 10.0.0.75 | WEB-02 | FAIL | 2 | WEB-02 (×2) | – |
| 14:08 | 10.0.0.75 | WEB-03 | FAIL | **3** | WEB-02 (×2), WEB-03 | **ALERT**, span 14:06 → 14:08 = 2 minutes |

No failure is evicted here, because the whole example fits in 10 minutes.

### Inclusive window

| Failures (same IP) | 14:10 − 14:00 | Result |
|---|---|---|
| 14:00, 14:05, 14:10:00 | 10 min ≤ 10 min | 3 in the window → 1 alert |
| 14:00, 14:05, 14:10:01 | 10 min 1 s > 10 min | 14:00 is evicted → 2 in the window → no alert |

### Benchmark

`python intrusion.py --benchmark` creates 1,000,000 logs spread evenly over one hour (about 278 per second): 99% come from 50,000 normal IPs with 5% failures, and 1% are failures from 100 attacker IPs. Threshold 5, window 10 minutes.

| Result | Value |
|---|---|
| alerts | 103: all 100 attackers, plus 3 normal IPs that failed 5 times by chance |
| IPs still tracked at the end | 7,545 of the ~50,100 seen |
| time | about 0.3 s on my test machine (it depends on the computer; creating the data is not timed) |

## Complexity

n = number of logs, F = number of failures currently inside the window, s = number of servers in one alert.

| Function | Time | Extra space |
|---|---|---|
| `process` | Θ(1) amortized (Θ(1) average for the hash table lookups) | Θ(1) per failure |
| `_evict` | Θ(1) amortized: every failure is removed once | – |
| `is_blacklisted` | Θ(1) average | – |
| building an alert | Θ(s log s) for sorting the server names, at most once per IP | Θ(s) |
| whole stream | Θ(n) | Θ(F + number of blacklisted IPs) |
| `brute_force` | Θ(k) per failure for an IP with k failures, Θ(n²) worst case | Θ(n) |

A single call to `_evict` can remove many failures at once (for example after a quiet period), but each failure is added to and removed from each deque only once, so over the whole stream eviction costs Θ(n) in total.

Without the eviction, an IP's history grows forever and counting its window means scanning it, which is what `brute_force` does.

## Assumptions

- Logs arrive in time order (equal timestamps are allowed). An out-of-order log raises `ValueError`. A real system would buffer late logs for a few seconds and sort them first.
- A successful login is not counted and does not reset the failure count; the assignment does not ask for either.
- The blacklist is permanent, because the assignment does not say when an IP leaves it.
- An alert's count and servers are taken only from the failures inside the window at that moment.
- The duration is the time from the first failure in the window to the current one, printed in whole minutes when it is a whole number (`4 minutes`) and with decimals otherwise.
- `status` is compared without case: `FAIL` and `fail` are both failures; anything else counts as a success.
- Timestamps use the format `YYYY-MM-DD HH:MM:SS` without a time zone.