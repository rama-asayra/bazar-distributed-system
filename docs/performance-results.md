# Lab 2 Performance Evaluation

## 1. Introduction

This report evaluates the performance of the replicated
Bazar.com distributed bookstore with and without frontend
caching.

The evaluation measures lookup response time, purchase
response time, cache effectiveness, invalidation overhead,
and lookup latency after cache invalidation.

The results are based on executed experiments and recorded
CSV files rather than estimated response times.

## 2. Evaluation Objectives

The experiments investigate the following questions:

1. Does frontend caching reduce average lookup latency?
2. What is the effect of cache coordination on purchase latency?
3. Does the cache return updated information after backend writes?
4. How much time is spent on invalidation and release requests?
5. How does the first lookup after invalidation compare with
   the subsequent cache hit?

## 3. Experimental Environment

The experiments were executed locally using Docker Compose
on a Windows development environment.

The deployed system contains:

- One Frontend Service.
- Two Catalog replicas.
- Two Order replicas.
- Four independent SQLite databases.
- REST communication between services.
- Round Robin backend request selection.
- Synchronous primary-backup replication.

Python scripts use the requests library to execute HTTP
operations and time.perf_counter() to measure elapsed time.

Matplotlib is used to generate performance plots.

The reported response times are measured in milliseconds.

## 4. Experimental Configurations

Two configurations were evaluated.

| Configuration | With Cache | Without Cache |
|---|---|---|
| Frontend caching | Enabled | Disabled |
| Server-push invalidation | Enabled | Disabled |
| Catalog replicas | 2 | 2 |
| Order replicas | 2 | 2 |
| Synchronous replication | Enabled | Enabled |
| Round Robin | Enabled | Enabled |
| Initial number of books | 7 | 7 |
| Initial purchase-book stock | 30 | 30 |
| Initial order count | 0 | 0 |

Separate Docker Compose projects and database volumes
were used to isolate the two benchmark configurations.

The initial Catalog data and Order data were verified
to be equivalent before benchmarking.

The regular development database volumes were preserved.

## 5. Benchmark Methodology

Each benchmark configuration executes:

- 100 measured book lookup requests.
- 20 measured purchase requests.

Book 1 is used for the repeated lookup workload.

Book 6 is used for the purchase workload.

The purchase book starts with 30 available copies.

The Frontend is restarted before each benchmark to reset
its in-memory cache and load-balancer state.

The benchmark performs a lookup before each purchase.

These preparatory lookups are not included in the measured
100-request lookup workload or the purchase response-time
measurement.

They allow the purchase experiment to exercise invalidation
of previously retrieved book information.

Each measured request records:

- Operation type.
- Cache configuration.
- Request number.
- HTTP response status.
- Cache response status, when applicable.
- Elapsed response time.

A successful lookup must return HTTP 200.

A successful purchase must return HTTP 201.

The two benchmark datasets contain 120 measured requests
each, for a total of 240 measured requests.

## 6. Evaluation Scripts

| Script | Purpose |
|---|---|
| scripts/benchmark_performance.py | Execute lookup and purchase benchmarks |
| scripts/test_cache_consistency.py | Verify invalidation and updated lookup responses |
| scripts/generate_performance_plots.py | Generate benchmark comparison plots |
| scripts/analyze_cache_overhead.py | Analyze latency statistics and coordination overhead |

The benchmark scripts validate HTTP responses and cache
statuses.

The consistency experiment additionally checks the
updated book information and replica data.

## 7. Average Lookup Response Time

| Metric | With Cache | Without Cache |
|---|---:|---:|
| Requests | 100 | 100 |
| Successful requests | 100 | 100 |
| Average latency (ms) | 10.5448 | 14.8270 |
| Minimum latency (ms) | 4.3358 | 7.2047 |
| Maximum latency (ms) | 30.5116 | 38.0472 |
| Median latency (ms) | 6.0007 | 8.8826 |
| Standard deviation (ms) | 7.2034 | 9.2345 |

The percentage reduction is calculated as:

```text
Reduction (%) =
    (Without cache - With cache)
    / Without cache * 100
```

Using the measured average response times:

```text
Lookup latency reduction = 28.88%
```

The average lookup response time decreased by approximately
4.2822 ms.

![Average lookup response time](performance/lookup_comparison.png)

**Figure 1.** Average lookup latency with and without caching.

The improvement is consistent with the cache design:
cache hits avoid an additional HTTP request to a Catalog
replica and avoid the associated backend processing.

The measured latency still includes client-to-Frontend
communication and Frontend processing.

## 8. Cache Hit Ratio

| Cache Status | Enabled Mode | Disabled Mode |
|---|---:|---:|
| HIT | 99 | 0 |
| MISS | 1 | Not applicable |
| DISABLED | 0 | 100 |
| Total lookups | 100 | 100 |

The enabled-mode hit ratio is:

```text
Cache hit ratio = Cache hits / Total lookups * 100

Cache hit ratio = 99 / 100 * 100

Cache hit ratio = 99%
```

The first lookup retrieves the book from a Catalog replica.

The remaining 99 measured lookups reuse the cached entry.

For this repeated-book workload, caching avoids 99 Catalog
lookup requests.

The measured hit ratio reflects the selected workload.
It should not be interpreted as the expected hit ratio
for all possible bookstore workloads.

## 9. Average Purchase Response Time

| Metric | With Cache | Without Cache |
|---|---:|---:|
| Requests | 20 | 20 |
| Successful purchases | 20 | 20 |
| Average latency (ms) | 53.1745 | 42.8154 |
| Minimum latency (ms) | 43.2773 | 33.8549 |
| Maximum latency (ms) | 74.0713 | 57.1684 |
| Median latency (ms) | 49.7661 | 39.4545 |
| Standard deviation (ms) | 9.6240 | 7.5812 |

The percentage increase is calculated as:

```text
Increase (%) =
    (With cache - Without cache)
    / Without cache * 100
```

The measured purchase latency increased by:

```text
Absolute increase = 10.3591 ms

Percentage increase = 24.19%
```

![Average purchase response time](performance/purchase_comparison.png)

**Figure 2.** Average purchase latency with and without caching.

Unlike a lookup, a purchase modifies backend state.

With cache coordination enabled, the Catalog primary
must invalidate the affected cached entry before modifying
stock and release the entry after Catalog synchronization.

These additional REST requests contribute to purchase
latency.

Synchronous Catalog and Order replication remains enabled
in both configurations.

The complete observed difference cannot be attributed
exclusively to cache coordination because execution
conditions may also vary between benchmark runs.

## 10. Benchmark Outcome Verification

Both configurations completed all 20 purchases successfully.

| Database Property | Initial | Final |
|---|---:|---:|
| Purchase-book stock | 30 | 10 |
| Number of orders | 0 | 20 |

The final Catalog replicas were checked for equivalent
book information.

The final Order replicas were checked for equivalent
order records within each configuration.

Order identifiers and timestamps do not need to match
between independent benchmark executions.

The initial and final database snapshots are preserved
as JSON evidence.

The results demonstrate equivalent successful purchase
outcomes for the tested workloads.

## 11. Cache Consistency Experiment

A separate experiment verifies that cached book information
is invalidated after backend modifications.

The experiment uses book 5.

It performs the following operations:

1. Retrieve book information.
2. Repeat the lookup to obtain a cache hit.
3. Update the book price through the Catalog primary.
4. Verify that the next lookup is a cache miss and returns
   the updated price.
5. Verify that a subsequent lookup is a cache hit.
6. Update stock through the Catalog backup.
7. Verify that the next lookup is a cache miss and returns
   the updated stock.
8. Verify that a subsequent lookup is a cache hit.
9. Purchase the book.
10. Verify that the next lookup returns the decreased stock
    with a cache miss.
11. Verify that a subsequent lookup is a cache hit.

Additional verification lookups are included in the
recorded consistency dataset.

The experiment also checks Catalog and Order replica data.

## 12. Cache Consistency Results

| Scenario | Before Modification | First Lookup After Modification | Subsequent Lookup | Result |
|---|---|---|---|---|
| Price update | HIT | MISS | HIT | PASS |
| Stock update | HIT | MISS | HIT | PASS |
| Purchase | HIT | MISS | HIT | PASS |

The experiment verifies that successful backend changes
are reflected in subsequent frontend lookups.

The first lookup after invalidation retrieves updated
information from a Catalog replica.

The next lookup reuses the newly populated cache entry.

![Cache consistency experiment](performance/cache_consistency.png)

**Figure 3.** Measured response times for the cache
consistency experiment.

These results demonstrate successful invalidation for
the tested price, stock, and purchase operations.

They do not constitute a formal proof of consistency
under all possible failures or concurrent executions.

## 13. Cache Invalidation and Release Overhead

The Catalog cache client records the elapsed time of
successful invalidation and release HTTP operations.

The analysis script extracts these measurements from
the recorded Catalog logs.

The enabled purchase benchmark contains:

- 20 invalidation measurements.
- 20 release measurements.

The separate consistency experiment contains:

- 3 invalidation measurements.
- 3 release measurements.

| Experiment | Invalidation Samples | Release Samples | Mean Invalidation (ms) | Mean Release (ms) | Mean Combined (ms) |
|---|---:|---:|---:|---:|---:|
| Purchase benchmark | 20 | 20 | 3.3134 | 3.2098 | 6.5232 |
| Consistency experiment | 3 | 3 | 3.3642 | 3.0994 | 6.4635 |

The combined value is calculated using the unrounded
mean invalidation and release measurements.

![Cache coordination overhead](performance/cache_coordination_overhead.png)

**Figure 4.** Average measured invalidation and release latency.

For the enabled purchase benchmark, the average combined
coordination time represents approximately 12.27% of
the measured average purchase response time.

This is a measured component of purchase latency, not
an independently isolated estimate of the entire net
performance penalty caused by caching.

The measurements include HTTP communication and handling
of the corresponding cache requests.

## 14. Lookup Latency After Invalidation

The first successful lookup after invalidation must
retrieve the current book information from a Catalog
replica.

The following lookup can reuse the newly cached response.

| Scenario | First Lookup MISS (ms) | Subsequent HIT (ms) | Reduction (ms) | Reduction (%) |
|---|---:|---:|---:|---:|
| Price update | 8.2836 | 5.0306 | 3.2530 | 39.27 |
| Stock update | 7.7165 | 4.1942 | 3.5223 | 45.65 |
| Purchase | 25.1585 | 5.1989 | 19.9596 | 79.34 |

Across the three measured scenarios:

| Metric | Value |
|---|---:|
| Mean post-invalidation MISS | 13.7195 ms |
| Mean subsequent HIT | 4.8079 ms |
| Reduction between the two means | 64.96% |

![Post-invalidation lookup comparison](performance/post_invalidation_comparison.png)

**Figure 5.** First lookup and subsequent cache hit
following backend modifications.

The subsequent cache hit was faster in each tested scenario.

The sample contains one MISS/HIT pair per modification
type, so these results should be interpreted as
demonstrations rather than statistically robust
per-operation estimates.

## 15. Overall Performance Comparison

| Operation | Without Cache (ms) | With Cache (ms) | Observed Effect |
|---|---:|---:|---|
| Lookup | 14.8270 | 10.5448 | 28.88% lower latency |
| Purchase | 42.8154 | 53.1745 | 24.19% higher latency |

The results demonstrate a trade-off between read
performance and write coordination.

Caching improves repeated read operations by avoiding
backend communication.

Server-push invalidation adds coordination to operations
that modify cached data.

The usefulness of caching therefore depends on the
frequency of repeated lookups, the update rate, and
the cost of backend communication.

## 16. Reproducing the Experiments

The commands below are intended for a controlled test
environment.

The benchmark and consistency scripts modify book stock,
prices, and order records.

Do not run them against a database whose contents must
remain unchanged.

### 16.1 Prepare the Environment

From the repository root, install the evaluation
dependencies if necessary:

```powershell
python -m pip install requests matplotlib
```

Stop the currently running Bazar Compose deployment
without deleting its volumes.

Use separate Compose projects for the two benchmark
configurations.

The project names below must refer to fresh benchmark
volumes, or equivalent explicitly prepared database states.

Because the Compose file uses fixed container names and
host ports, only one Bazar deployment should run at a time.

### 16.2 Cache-Enabled Configuration

```powershell
$env:CACHE_ENABLED = "true"
$env:CACHE_INVALIDATION_ENABLED = "true"

docker compose -p bazar-bench-enabled up -d --build catalog-1 catalog-2 order-1 order-2

curl.exe -i -X POST http://localhost:5001/internal/sync
curl.exe -i -X POST http://localhost:5002/internal/sync

docker compose -p bazar-bench-enabled up -d --build --no-deps frontend
```

Wait for the services to become ready before sending
synchronization requests.

Verify that both synchronization requests return HTTP 200.

Prepare book 6 with exactly 30 copies and verify that
both Order replicas initially contain no orders.

For example, on a fresh database, inspect the current
stock and increase it by the required difference:

```powershell
$book = Invoke-RestMethod http://localhost:5001/info/6
$delta = 30 - [int]$book.quantity

if ($delta -gt 0) {
    Invoke-RestMethod `
        -Method Put `
        -Uri http://localhost:5001/update/stock/increase/6 `
        -ContentType "application/json" `
        -Body (@{amount = $delta} | ConvertTo-Json)
}
```

If the stock exceeds 30 or orders already exist,
prepare an equivalent clean test state before proceeding.

Verify the initial Catalog and Order replica data.

Restart the Frontend and wait for it to become ready.

```powershell
docker compose -p bazar-bench-enabled restart frontend

python scripts/benchmark_performance.py --mode enabled --queries 100 --purchases 20
```

Record the benchmark execution start time and capture
Catalog, Frontend, and Order logs for the measured run.

Save the initial and final database snapshots.

### 16.3 Cache-Disabled Configuration

Stop the enabled deployment without deleting its volumes.

```powershell
docker compose -p bazar-bench-enabled down

$env:CACHE_ENABLED = "false"
$env:CACHE_INVALIDATION_ENABLED = "false"

docker compose -p bazar-bench-disabled up -d --build catalog-1 catalog-2 order-1 order-2

curl.exe -i -X POST http://localhost:5001/internal/sync
curl.exe -i -X POST http://localhost:5002/internal/sync

docker compose -p bazar-bench-disabled up -d --build --no-deps frontend
```

Wait for readiness and verify synchronization as before.

Prepare the same initial Catalog and Order data used
in the enabled experiment.

Book 6 must again contain exactly 30 copies.

Verify that caching and server-push invalidation are
both disabled.

Restart the Frontend and wait for readiness.

```powershell
docker compose -p bazar-bench-disabled restart frontend

python scripts/benchmark_performance.py --mode disabled --queries 100 --purchases 20
```

Capture the measured-run logs and final database snapshots.

The benchmark mode argument validates the expected cache
behavior. It does not change the running service configuration.

### 16.4 Cache Consistency Experiment

Stop the disabled deployment and restart the enabled
deployment using its existing benchmark volumes.

Set both cache-related environment variables to true.

Start and synchronize the backend replicas before
starting the Frontend.

Verify the initial database state and restart the Frontend.

```powershell
python scripts/test_cache_consistency.py
```

Capture the Catalog and other service logs for this
experiment separately.

### 16.5 Generate Performance Figures

The analysis scripts use the recorded benchmark CSV files,
consistency CSV file, and Catalog logs.

```powershell
python scripts/generate_performance_plots.py

python scripts/analyze_cache_overhead.py
```

The additional analysis script expects the Catalog logs
to contain the measured CACHE_METRIC records for the
corresponding experiments.

Use the exact measured-run log windows, excluding
database preparation operations.

Generated files are written to docs/performance.

Re-running the scripts can overwrite existing output files.

Preserve the submitted experimental evidence before
performing additional experiments.

## 17. Experimental Evidence

### Raw Benchmark Data

- [Cache-enabled benchmark](performance/benchmark_enabled.csv)
- [Cache-disabled benchmark](performance/benchmark_disabled.csv)
- [Consistency experiment](performance/consistency_results.csv)

### Statistical Tables

- [Performance comparison](performance/performance_summary.csv)
- [Detailed benchmark statistics](performance/detailed_benchmark_summary.csv)
- [Cache coordination samples](performance/cache_coordination_samples.csv)
- [Cache coordination summary](performance/cache_coordination_summary.csv)
- [Post-invalidation summary](performance/post_invalidation_summary.csv)

### Database Snapshots

- [Enabled initial state](performance/initial_enabled.json)
- [Enabled final state](performance/final_enabled.json)
- [Disabled initial state](performance/initial_disabled.json)
- [Disabled final state](performance/final_disabled.json)
- [Consistency initial state](performance/consistency_initial.json)
- [Consistency final state](performance/consistency_final.json)

### Catalog Logs

- [Enabled Catalog log](performance/catalog_enabled.log)
- [Disabled Catalog log](performance/catalog_disabled.log)
- [Consistency Catalog log](performance/catalog_consistency.log)

Additional Frontend and Order logs are preserved in
the performance evidence directory.

## 18. Evaluation Limitations

The evaluation has the following limitations:

- Each benchmark configuration was measured in one run.
- The lookup workload repeatedly requests the same book.
- The purchase workload contains only 20 measured requests.
- The experiments use a small seven-book Catalog.
- The post-invalidation experiment contains only three
  modification scenarios.
- Measurements are obtained in a local Docker environment.
- Network, operating-system, and container scheduling
  effects may influence individual response times.
- The benchmark does not measure maximum throughput
  under sustained concurrent client load.
- Cache storage and invalidation are enabled or disabled
  together, so their individual causal effects are not
  fully isolated.
- Synchronous full-snapshot replication may behave
  differently with substantially larger databases.

The reported values describe the executed experiments.

They are not guaranteed production performance values.

## 19. Future Evaluation Improvements

Future evaluation could include:

- Multiple independent benchmark repetitions.
- Larger and more diverse book catalogs.
- Different lookup popularity distributions.
- Mixed read and write workloads.
- Different cache capacities.
- Concurrent-client throughput experiments.
- Percentile latency analysis.
- Experiments under controlled network delays.
- Comparison with incremental replication.

These are proposed evaluation improvements rather
than completed experiments.

## 20. Conclusion

The performance evaluation demonstrates the benefits
and costs of frontend caching in the replicated
Bazar.com distributed bookstore.

For the tested repeated-lookup workload, caching reduced
average lookup latency by 28.88% and achieved a 99%
cache hit ratio.

Average purchase latency increased by 24.19% when
caching and server-push invalidation were enabled.

The measured average invalidation and release cost
during the enabled purchase benchmark was 6.5232 ms.

The consistency experiment verified successful cache
invalidation after price updates, stock updates, and
purchases.

The first lookup after each tested modification retrieved
updated information, and the subsequent lookup reused
the refreshed cache entry.

The results illustrate the trade-off between improved
read performance and the coordination cost required
to maintain cached information during backend updates.

## 21. Related Documentation

- [Frontend API](frontend-api.md)
- [Caching Design](caching-design.md)
- [Catalog API](catalog-api.md)
- [Order API](order-api.md)
- [Replication Design](replication-design.md)
- [Failure Recovery](failure-recovery.md)
