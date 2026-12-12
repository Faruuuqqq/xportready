# Release candidate verification

## Measured local/CI baseline

[Release engineering run 48952653618](https://github.com/Faruuuqqq/xportready/actions/runs/48952653618) completed successfully. A 30-second k6 test with 10 virtual users, one FastAPI process, PostgreSQL, and lexical/extractive advisor executed 3,509 HTTP requests at approximately 115.69 requests/s, p95 56.25 ms, HTTP failures 0%, business-check failures 0%. This is a short synthetic workload; no Gemini, auth, rate limiter, OCR, internet traffic, or capacity ceiling was tested. Thresholds were p95 under 300 ms and both failure rates under 1%.

The same release workflow verified a local Compose API, Prometheus scrape, Grafana health and Jaeger service ingestion. Dependency advisory reports were generated (report-only scans). Python audit reported no known vulnerabilities in its scanned environment, not a comprehensive security assurance.

[Rate limiting CI 48952532403](https://github.com/Faruuuqqq/xportready/actions/runs/48952532403) passed, including real Redis quota concurrency and PostgreSQL integration. The rate limiter is opt-in and fails closed on Redis connection failure.

## Release gates

- [x] Baseline regression and authenticated organization browser tests
- [x] Real embedding and reranker evaluation (39 author-labeled cases)
- [x] Real Redis atomic quota integration
- [x] Offline PostgreSQL k6 baseline
- [x] Local metrics and trace ingestion smoke test
- [x] Verify latest kind rollout and Terraform validation ([run 48952936563](https://github.com/Faruuuqqq/xportready/actions/runs/48952936563))
- [x] Commit and verify base Python constraints and npm lockfile ([CI 48954809991](https://github.com/Faruuuqqq/xportready/actions/runs/48954809991))
- [x] Execute container vulnerability scans; retain full reports
- [x] Latest distroless runtime scan: both Critical gates pass ([48955515848](https://github.com/Faruuuqqq/xportready/actions/runs/48955515848))
- [x] Latest local Compose and Kind rollout ([48955515855](https://github.com/Faruuuqqq/xportready/actions/runs/48955515855))
- [ ] Review remaining High matches; optional extras and digest locks remain
- [x] Real Celery interruption/manual retry drill ([CI 48955291439](https://github.com/Faruuuqqq/xportready/actions/runs/48955291439))
- [x] 120-second synthetic short soak and 50 VU workload meet target in recorded runs
- [ ] Consistent 100 VU latency and endpoint-specific SLOs, dedicated-runner and long endurance tests
- [x] Frozen additional challenge set with limitations documented
- [x] Product UI polish and Playwright screenshot artifact
- [ ] Independent legal and claim-level factuality evaluation
- [ ] Live Gemini and optional external OTLP validation with explicit credentials
- [ ] Harden identity, public ingress, network policies, backup/restore, deployment secrets
- [ ] Authorized cloud deployment and authenticated load/recovery benchmark

Do not label the release production-ready. No live cloud resources, official compliance approval, or security certification are claimed.

## Additional hardening and recovery

[Security regression run 48953431104](https://github.com/Faruuuqqq/xportready/actions/runs/48953431104) passed the bounded request body changes. [Recovery regression run 48953545732](https://github.com/Faruuuqqq/xportready/actions/runs/48953545732) passed PostgreSQL backup and private local originals restoration, stale attempt fencing and worker integration. See [recovery.md](recovery.md). A synthetic stale-worker model is not a measured live crash recovery time. Advanced load reports are recorded separately when complete.

[Advanced load run 48953654388](https://github.com/Faruuuqqq/xportready/actions/runs/48953654388): 10 VU and 20 VU authenticated workloads passed; 50 and 100 VU missed the p95 latency threshold despite zero HTTP/business failures. See [performance investigation](performance.md). Do not mark advanced performance as passed until verified.

See [performance](performance.md) for subsequent successful and failed 100 VU runs; passing once is not a stable capacity guarantee. See [supply chain](supply-chain.md) for the critical scanner gate and remediation attempt. No production release tag is published by this checklist.

## Portfolio and staging verification

- [x] Redesigned workspace and authenticated one-click demo ([48957419188](https://github.com/Faruuuqqq/xportready/actions/runs/48957419188))
- [x] Browser-only public tour and static export subpath verification ([48958809282](https://github.com/Faruuuqqq/xportready/actions/runs/48958809282))
- [x] Trusted local HTTPS staging, secure cookies, disabled registration and authenticated demo creation ([48959004556](https://github.com/Faruuuqqq/xportready/actions/runs/48959004556))
- [x] Publish static portfolio via existing personal website Pages deployment
- [ ] Public full-stack hosting and live provider validation

The latest application CI [48959004602](https://github.com/Faruuuqqq/xportready/actions/runs/48959004602) passed. Release engineering [48959004534](https://github.com/Faruuuqqq/xportready/actions/runs/48959004534) passed all other jobs but both 100 VU latency thresholds failed. See performance.md for exact measurements.

## Published portfolio release candidate

- [x] Branded application regression ([48962983263](https://github.com/Faruuuqqq/xportready/actions/runs/48962983263)) and subsequent regression ([48963139064](https://github.com/Faruuuqqq/xportready/actions/runs/48963139064)) passed.
- [x] Seven permanent synthetic screenshots and [v1.0.0-rc.1 pre-release](https://github.com/Faruuuqqq/xportready/releases/tag/v1.0.0-rc.1) published by [48963139067](https://github.com/Faruuuqqq/xportready/actions/runs/48963139067).
- [x] Static demo integration deployment: [personal portfolio CI](https://github.com/Faruuuqqq/Faruuuqqq.github.io/actions/runs/48963967161); build, deploy and public-route checks passed. Public preview: https://faruuuqqq.github.io/demos/xportready/

Production gates remain open. The pre-release is for synthetic portfolio demonstrations only.
