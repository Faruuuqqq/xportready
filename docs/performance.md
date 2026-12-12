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

## First repeat after async DB offload

[Run 48953934320](https://github.com/Faruuuqqq/xportready/actions/runs/48953934320): 10 VU 130.84 req/s, p95 28.07 ms; 50 VU 258.50 req/s, p95 311.02 ms; 100 VU 309.70 req/s, p95 583.39 ms. All had zero HTTP/business errors. The 50/100 VU threshold remains failed. At 100 VU advisor p95 was 620.96 ms, report 458.18 ms, sources 444.13 ms. Runner variation prevents causal attribution from a single repeat.

Next experiment: normalized TF-IDF sparse dot product (equivalent to cosine for L2-normalized vectors), async static source endpoint, separate two-worker 100 VU profile, and 120-second 20 VU short soak. No caching of user questions, no authorization bypass, no threshold changes. Two-worker results are a separate configuration and not directly a single-worker optimization. The short soak is not a production endurance test.

## Sparse TF-IDF and static source endpoint experiment

[Run 48954512913](https://github.com/Faruuuqqq/xportready/actions/runs/48954512913):

| Workload | Requests | req/s | p95 ms | Result |
|---|---:|---:|---:|---|
| 10 VU / 1 worker | 4,076 | 134.30 | 23.86 | Pass |
| 50 VU / 1 worker | 9,716 | 319.36 | 219.65 | Pass |
| 100 VU / 1 worker | 12,314 | 401.52 | 398.79 | Fail latency |
| 100 VU / 2 workers | 8,912 | 286.32 | 690.54 | Fail latency |
| 20 VU / 1 worker / 120 s | 27,830 | 231.29 | 66.82 | Pass |

Zero HTTP/business failures for all five workloads. Two workers were slower on these shared runners; do not scale process count indiscriminately. The 50 VU target passed in this run, not the 100 VU target. Keep the single-worker local default. Next candidate: replace four nested BaseHTTP middleware layers with a single pure-ASGI pipeline that preserves auth-before-parsing, quotas, protected response no-store, headers, metrics and ContextVar lifetime. Regression tests cover concurrent principal isolation and early denial; run the same load matrix without changing thresholds.

## Pure ASGI middleware experiment

[Run 48955415827](https://github.com/Faruuuqqq/xportready/actions/runs/48955415827), same lexical workload and original threshold:

| Scenario | Requests | req/s | p95 ms |
|---|---:|---:|---:|
| 10 VU / 1 worker | 4,292 | 141.62 | 7.71 |
| 50 VU / 1 worker | 12,893 | 424.56 | 142.48 |
| 100 VU / 1 worker | 16,715 | 547.64 | 292.38 |
| 100 VU / 2 workers | 18,008 | 588.91 | 242.07 |
| 20 VU authenticated | 5,470 | 177.54 | 86.85 |

All five met the aggregate p95 target in this run, with zero HTTP/business failures. Advisor endpoint p95 was 386.68 ms in the single-worker 100 VU test; the threshold is global, not endpoint-specific. Regression [48955415842](https://github.com/Faruuuqqq/xportready/actions/runs/48955415842) passed, including protected principal isolation. However, a repeat [48955515855](https://github.com/Faruuuqqq/xportready/actions/runs/48955515855) recorded single-worker 100 VU p95 344.20 ms, 441.00 req/s, zero failures. The 100 VU target is not consistently met on shared runners. Preserve all results. No production capacity or causal guarantee is implied. For reproducible capacity planning, use dedicated hardware, repeated runs, endpoint-specific thresholds, real authenticated workloads, and separate resource/pool instrumentation.

Repeat run 48955515855 also passed two-worker 100 VU (22,142 requests, 725.16 req/s, p95 186.25 ms) and the 20 VU 120-second short soak (33,269 requests, 276.28 req/s, p95 14.56 ms). The one-worker 100 VU miss remains a release-engineering failure. Multi-process telemetry is not enabled in these k6 jobs; do not run multiple API workers with the current single-listener metrics configuration.

## Post-redesign verification

[Run 48957419191](https://github.com/Faruuuqqq/xportready/actions/runs/48957419191): 100 VU / two workers, 23,162 requests, 759.41 req/s, p95 210.06 ms; one worker, 19,157 requests, 627.17 req/s, p95 227.31 ms. Both passed, zero HTTP/business failures. [Latest repeat 48959004534](https://github.com/Faruuuqqq/xportready/actions/runs/48959004534): two workers, 13,742 requests, 449.48 req/s, p95 364.15 ms; one worker, 13,226 requests, 432.02 req/s, p95 351.06 ms. Both missed the latency target, zero HTTP/business failures. Shared-runner variation remains material; no consistent 100 VU capacity claim is justified.
