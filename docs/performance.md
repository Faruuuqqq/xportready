# Performance investigation

All measurements are synthetic 30-second workloads against a single FastAPI process and disposable PostgreSQL on GitHub-hosted CPU runners. The lexical/extractive workload reads reports and sources and requests advisor evidence. No Gemini, OCR or rate limiting. Each load level is a separate runner, so small changes in throughput may reflect runner variance. The authenticated workload uses three synthetic sessions and checks owner/viewer reads and expected outsider/viewer-write denials; it is a different workload and not directly comparable to the lexical test.

## Baseline before optimization

[Release run 48953654388](https://github.com/Faruuuqqq/xportready/actions/runs/48953654388), commit 336c706:

| Workload | Requests | req/s | p95 ms | HTTP failures | Business failures | p95 <300 ms |
|---|---:|---:|---:|---:|---:|---|
| 10 VU lexical | 3848 | 127.32 | 32.37 | 0% | 0% | Pass |
| 50 VU lexical | 6695 | 221.29 | 329.57 | 0% | 0% | Fail |
| 100 VU lexical | 6854 | 224.81 | 743.27 | 0% | 0% | Fail |
| 20 VU authenticated | 5090 | 167.10 | 169.36 | 0% | 0% | Pass |

50 and 100 VU missed the latency target. The nearly flat throughput suggests saturation in this test, not a verified maximum service capacity. Preserve failed results and thresholds.

## Candidate fix and follow-up

Inspection found synchronous database calls inside async advisor and upload handlers. Move them to Starlette's threadpool so they do not block the event loop during database waits. Retain context propagation and existing transactional authorization. Add per-endpoint p95 metrics to the lexical k6 script without relaxing its threshold. This is a hypothesis, not a proven cause or improvement until a repeat run confirms it. Further diagnosis may require DB pool wait time, event-loop lag, CPU profiling and multi-worker comparisons. Avoid storing private user questions in shared caches.

## Boundaries

No capacity or production SLO claim. Longer soak runs, live AI workloads, worker concurrency, Redis rate limiting under load, infrastructure recovery and independent reproduction remain pending.
