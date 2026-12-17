# SpendSense load test results

Measured 16 Dec 2026 on a MacBook Air (Linux VM, 4 vCPU, aarch64). 1 Uvicorn worker, SQLite with
3,000 seeded transactions, Locust on the same machine, 45 s per run.
Mix: list 40 / add 30 / summary 15 / cash-flow risk 10 / unusual 5. Reproduce: `bash bench/run.sh <users> 45s 3000`

## 50 concurrent users

| Version | Requests | Failures | Throughput (req/s) | p50 ms | p95 ms | p99 ms |
| --- | --- | --- | --- | --- | --- | --- |
| Original (shared SQLite connection) | 839 | 6 | 19.1 | 2400 | 4100 | 6800 |
| + connection per thread, WAL, cached baselines | 818 | 0 | 18.6 | 2400 | 6100 | 7000 |
| + unusual-spend filter in SQL, indexes | 984 | 0 | 22.4 | 2400 | 3200 | 3500 |
| + single-flight baseline recompute | 5693 | 0 | 129.2 | 89 | 2200 | 3500 |
| + cash-flow risk reads only its 30-day window | 17343 | 0 | 393.7 | 84 | 330 | 510 |

## 5 concurrent users

| Version | Requests | Failures | Throughput (req/s) | p50 ms | p95 ms | p99 ms |
| --- | --- | --- | --- | --- | --- | --- |
| Original | 3807 | 9 | 86.4 | 20 | 79 | 160 |
| Connection per thread + cached baselines | 5218 | 0 | 118.5 | 4 | 67 | 94 |
| All fixes | 7289 | 0 | 164.8 | 2 | 9 | 25 |

## What each fix did

1. **Shared SQLite connection** across threads mixed up rows under load (IndexError) -> one connection per thread, WAL mode, busy timeout.
2. **/insights/unusual** scored every transaction in Python -> each category's cutoff (median + 3.5 x MAD / 0.6745) is pushed into a SQL WHERE clause, with indexes on (date) and (category, amount); results capped by `limit`.
3. **Thundering herd**: every write invalidated the cached baselines and all threads rescanned the table at once -> single-flight recompute; other threads serve the previous baselines meanwhile.
4. **Cash-flow risk** loaded and parsed every transaction to sum 30 days -> SQL date-range filter on the indexed date column.

## SQLite and PostgreSQL side by side

Measured 17 Dec 2026 in a 2-core Linux container (x86_64), so compare these rows only with each other.
50 concurrent users, 30 s per run, 3,000 seeded transactions, two runs each, no failed requests.
Database, server and Locust shared the same machine.

| Database | Throughput (req/s) | p50 ms | p95 ms | p99 ms |
| --- | --- | --- | --- | --- |
| SQLite | 394 / 409 | 83 / 79 | 200 / 190 | 440 / 410 |
| PostgreSQL 16 | 352 / 319 | 110 / 120 | 200 / 220 | 260 / 260 |

SQLite is a little faster here because it runs inside the server process, while every PostgreSQL query
crosses a connection. PostgreSQL is used for the deployed app because its data survives restarts.
