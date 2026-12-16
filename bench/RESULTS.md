# SpendSense load test results

Measured 16 Dec 2026 on a MacBook Air (Linux VM, 4 vCPU, aarch64). 1 Uvicorn worker, SQLite with 3,000 seeded transactions, Locust on the same machine, 45 s per run. Mix: list 40 / add 30 / summary 15 / cash-flow risk 10 / unusual 5.

| Run | Requests | Failures | Throughput (req/s) | p50 ms | p95 ms | p99 ms |
| --- | --- | --- | --- | --- | --- | --- |
| Before fix, 5 users | 3807 | 9 | 86.4 | 20 | 79 | 160 |
| After fix, 5 users | 5218 | 0 | 118.5 | 4 | 67 | 94 |
| Before fix, 50 users | 839 | 6 | 19.1 | 2400 | 4100 | 6800 |
| After fix, 50 users | 818 | 0 | 18.6 | 2400 | 6100 | 7000 |

Before = original code (one SQLite connection shared by all threads). After = one connection per thread + WAL + cached baselines. Reproduce: bash bench/run.sh <users> 45s 3000
