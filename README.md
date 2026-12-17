# Bazar.com - Distributed Online Bookstore

Distributed Operating Systems | Lab 2

Department of Computer Engineering<br>
An-Najah National University

## 1. Project Overview

Bazar.com is a distributed online bookstore that allows users
to search for books by topic, retrieve book information, and
purchase available books.

The original Lab 1 implementation consisted of three independent
microservices: Frontend, Catalog, and Order.

Lab 2 extends this architecture through service replication,
load balancing, synchronization, and frontend caching.

The main objectives are to:

- Improve lookup performance through caching.
- Distribute requests across service replicas.
- Maintain synchronized catalog and order databases.
- Protect shared resources against concurrent modifications.
- Prevent negative inventory and overselling.
- Maintain cache consistency through server-push invalidation.
- Evaluate system performance with and without caching.
- Detect replication failures and support manual recovery.

## 2. Development Team

| Member | Responsibilities |
| --- | --- |
| Rama Asayra | Catalog and Order replication, synchronization, mutual exclusion, backend cache coordination, Docker integration, backend testing and documentation |
| Aseel Dwikat | Frontend load balancing, caching, invalidation endpoints, performance evaluation, frontend testing and documentation |

Both members contributed to system integration, verification,
and final project documentation.

## 3. System Architecture

The system consists of five independently running service
instances:

- One Frontend service.
- Two Catalog replicas.
- Two Order replicas.

All inter-service communication uses REST APIs over HTTP.

```mermaid
flowchart TD
    Client[Client] --> F[Frontend]
    F --- Cache[In-memory Book Cache]
    F --> C1[Catalog Primary]
    F --> C2[Catalog Backup]
    F --> O1[Order Primary]
    F --> O2[Order Backup]
    C2 -->|Forward writes| C1
    C1 -->|Replicate snapshot| C2
    O2 -->|Forward purchases| O1
    O1 -->|Replicate snapshot| O2
    O1 -->|Inventory operations| C1
    C1 -->|Invalidate and release| F
    C1 --- CD1[(Catalog DB 1)]
    C2 --- CD2[(Catalog DB 2)]
    O1 --- OD1[(Order DB 1)]
    O2 --- OD2[(Order DB 2)]
```

### Service Responsibilities

| Service | Responsibility |
| --- | --- |
| Frontend | Client requests, Round Robin load balancing, lookup caching and cache coordination |
| Catalog Primary | Book information, inventory updates, price updates and catalog replication |
| Catalog Backup | Local reads, write forwarding and replicated catalog storage |
| Order Primary | Purchase processing, order recording and order replication |
| Order Backup | Purchase forwarding, local order history and replicated order storage |

### Host Port Mapping

| Service | Host Port | Container Port |
| --- | ---: | ---: |
| Frontend | 5000 | 5000 |
| Catalog Primary | 5001 | 5001 |
| Catalog Backup | 5003 | 5001 |
| Order Primary | 5002 | 5002 |
| Order Backup | 5004 | 5002 |

Each backend replica maintains its own SQLite database
and persistent Docker volume.

## 4. Technologies

| Technology | Purpose |
| --- | --- |
| Python | Service implementation |
| Flask | REST API development |
| SQLite | Persistent catalog and order storage |
| Requests | Inter-service HTTP communication |
| Docker | Service containerization |
| Docker Compose | Multi-container deployment |
| Pytest | Automated testing |
| Matplotlib | Performance visualization |
| Git and GitHub | Version control and collaboration |

## 5. Distributed System Concepts

The implementation applies concepts covered in the
Distributed Operating Systems course.

| Course Concept | Implementation |
| --- | --- |
| Permanent Replicas | Two persistent replicas for each backend service |
| Remote-Write Primary-Backup | Backup replicas forward write operations to the primary |
| Synchronous Replication | Successful writes wait for backup acknowledgment |
| Centralized Mutual Exclusion | Primary-side locks serialize conflicting write operations |
| Server-Push Invalidation | Catalog notifies the frontend before modifying book data |
| Load Balancing | Round Robin selection of backend replicas |
| Caching | In-memory storage of previously retrieved book information |

The primary-backup protocol follows the course's remote-write
model. The implementation does not claim a formal guarantee
of consistency under arbitrary network failures or restarts.

## 6. Catalog Data

The original catalog is extended from four to seven books.

The three additional Lab 2 titles are:

| Book ID | Title |
| ---: | --- |
| 5 | How to finish Project 3 on time |
| 6 | Why theory classes are so hard. |
| 7 | Spring in the Pioneer Valley |

Catalog initialization preserves existing book prices and
inventory when a persistent database is restarted.

## 7. Replication and Synchronization

### Catalog Replication

Both catalog replicas support local read operations.

All price and inventory modifications are executed by the
primary replica.

When a write request reaches the backup, it is forwarded
to the primary through a REST request.

The primary coordinates successful writes using the following
sequence:

1. Acquire the catalog write lock.
2. Invalidate and temporarily block the affected cache entry.
3. Wait for the frontend acknowledgment.
4. Apply the local database modification.
5. Send the updated catalog snapshot to the backup.
6. Wait for the backup acknowledgment.
7. Release the affected cache entry.
8. Return the successful response and release the lock.

SQLite conditional updates prevent inventory from becoming
negative during concurrent stock decreases.

### Order Replication

Purchase requests are executed by the Order primary.

The Order backup forwards purchase requests to the primary.

The primary serializes purchase processing, communicates with
the Catalog primary, decreases available inventory, records the
order locally, and synchronizes the Order backup.

A successful purchase response is returned after the required
replication acknowledgment.

Catalog and Order operations are not implemented as a single
distributed atomic transaction.

For additional details, see
[Replication Design](docs/replication-design.md).

## 8. Load Balancing

The frontend maintains independent Round Robin load balancers
for Catalog and Order requests.

Catalog searches and uncached book lookups are distributed
between the two Catalog replicas.

Purchase requests are distributed between the two Order replicas.

Cache hits are served directly by the frontend and do not
require a Catalog request.

Round Robin selection is thread-safe.

The current implementation does not provide automatic primary
election or health-aware replica failover.

## 9. Frontend Caching

The frontend maintains a thread-safe, in-memory cache indexed
by book ID.

Cached information includes the book title, price and available
quantity.

Only book information lookups are cached. Search and purchase
operations are not cached.

### Cache Response Headers

| X-Cache Value | Meaning |
| --- | --- |
| HIT | Information returned directly from the frontend cache |
| MISS | Information retrieved from a Catalog replica |
| DISABLED | Caching is disabled for the current deployment |

### Cache Consistency

The Catalog primary sends an invalidation request to the
frontend before changing a book's price or inventory.

The affected cache entry is removed and temporarily blocked
until the write and required replication are completed.

A release notification allows subsequent lookups to retrieve
the updated information.

Local version tracking prevents an older in-flight lookup
from repopulating an invalidated cache entry.

The next successful lookup after invalidation produces a MISS.
Following lookups can produce HIT responses.

The cache is lost when the frontend process restarts.

For implementation details, see
[Caching Design](docs/caching-design.md).

## 10. Project Structure

```text
bazar-distributed-system/
|-- services/
|   |-- catalog/
|   |   |-- app/
|   |   |-- tests/
|   |   |-- Dockerfile
|   |   `-- requirements.txt
|   |-- order/
|   |   |-- app/
|   |   |-- tests/
|   |   |-- Dockerfile
|   |   `-- requirements.txt
|   `-- frontend/
|       |-- app/
|       |-- tests/
|       |-- Dockerfile
|       `-- requirements.txt
|-- scripts/
|   |-- benchmark_performance.py
|   |-- test_cache_consistency.py
|   |-- generate_performance_plots.py
|   |-- analyze_cache_overhead.py
|   |-- test_concurrent_writes.py
|   `-- test_concurrent_purchases.py
|-- docs/
|   |-- catalog-api.md
|   |-- order-api.md
|   |-- frontend-api.md
|   |-- replication-design.md
|   |-- caching-design.md
|   |-- failure-recovery.md
|   |-- performance-results.md
|   |-- design-document.md
|   |-- sample-output.txt
|   |-- lab1-readme.md
|   `-- performance/
|-- docker-compose.yml
|-- .env.example
`-- README.md
```

## 11. Installation and Deployment

### Prerequisites

- Git.
- Docker Desktop or Docker Engine.
- Docker Compose.
- Python and pip for local tests and evaluation scripts.
- PowerShell for the following command examples.

Ensure that host ports 5000 through 5004 are available.

### Clone the Repository

```powershell
git clone https://github.com/rama-asayra/bazar-distributed-system.git
cd bazar-distributed-system
```

Use the branch designated for submission. During development,
the integrated Lab 2 implementation is maintained on
`develop/lab2`.

### Start the Backend Replicas

Enable the normal Lab 2 deployment configuration:

```powershell
$env:CACHE_ENABLED = "true"
$env:CACHE_INVALIDATION_ENABLED = "true"

docker compose up -d --build catalog-1 catalog-2 order-1 order-2
docker compose ps
```

Wait until the backend services are accepting HTTP requests.

### Synchronize the Replicas

Before starting client traffic, synchronize both backup
databases with their corresponding primary databases.

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
curl.exe -i -X POST http://localhost:5002/internal/sync
```

Both synchronization requests must return HTTP 200.

If synchronization fails, inspect the service logs and resolve
the failure before continuing.

### Start the Frontend

```powershell
docker compose up -d --build --no-deps frontend
docker compose ps
curl.exe -i http://localhost:5000/health
```

All five service instances should be running.

### Stop the System

```powershell
docker compose down
```

Persistent databases are retained.

Do not use `docker compose down -v` unless permanent deletion
of the project's database volumes is intended.

## 12. REST API Reference

### Frontend API

Base URL: `http://localhost:5000`

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | /health | Frontend health check |
| GET | /search/{topic} | Search books by topic |
| GET | /info/{item_id} | Retrieve book information |
| POST | /purchase/{item_id} | Purchase one book |

### Catalog API

Primary: `http://localhost:5001`

Backup: `http://localhost:5003`

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | /search/{topic} | Search books by topic |
| GET | /info/{item_id} | Retrieve book information |
| PUT | /update/price/{item_id} | Update book price |
| PUT | /update/stock/increase/{item_id} | Increase inventory |
| PUT | /update/stock/decrease/{item_id} | Decrease inventory |

### Order API

Primary: `http://localhost:5002`

Backup: `http://localhost:5004`

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | /purchase/{item_id} | Purchase one book |
| GET | /orders | Retrieve recorded orders |

### Internal Coordination APIs

| Service | Method | Endpoint |
| --- | --- | --- |
| Catalog and Order | GET | /internal/snapshot |
| Catalog and Order | POST | /internal/snapshot |
| Catalog and Order | POST | /internal/sync |
| Frontend | POST | /internal/cache/invalidate |
| Frontend | POST | /internal/cache/release |

Snapshot export and synchronization are primary-side
operations. Snapshot application is a backup-side operation.

Internal endpoints are intended for trusted service
communication and administrative testing.

See the detailed API documentation for request bodies,
response formats, status codes and error handling.

## 13. Example Usage

### Retrieve Book Information

```powershell
curl.exe -i http://localhost:5000/info/5
curl.exe -i http://localhost:5000/info/5
```

With caching enabled and an initially empty cache, the first
successful lookup returns MISS and the second returns HIT.

### Search Books

```powershell
curl.exe -i "http://localhost:5000/search/distributed%20systems"
```

### Update a Book Price

```powershell
$body = @{ price = 55 } | ConvertTo-Json

Invoke-RestMethod `
    -Method Put `
    -Uri "http://localhost:5001/update/price/5" `
    -ContentType "application/json" `
    -Body $body
```

### Verify Cache Invalidation

```powershell
curl.exe -i http://localhost:5000/info/5
curl.exe -i http://localhost:5000/info/5
```

After a successful coordinated price update, the next lookup
returns MISS and retrieves the updated price. A following
lookup returns HIT.

### Purchase a Book

```powershell
curl.exe -i -X POST http://localhost:5000/purchase/5
```

A successful purchase returns HTTP 201, provided sufficient
inventory is available.

### Verify Replica Data

```powershell
curl.exe http://localhost:5001/info/5
curl.exe http://localhost:5003/info/5

curl.exe http://localhost:5002/orders
curl.exe http://localhost:5004/orders
```

After successful synchronization, corresponding replicas
should return matching data.

The update and purchase examples modify persistent test data.

## 14. Automated Testing

The project contains 286 automated tests.

| Service | Tests Passed |
| --- | ---: |
| Catalog | 125 |
| Order | 90 |
| Frontend | 71 |
| Total | 286 |

Install the required Python dependencies and run each service's
test suite separately.

```powershell
python -m pip install -r services/catalog/requirements.txt
python -m pip install -r services/order/requirements.txt
python -m pip install -r services/frontend/requirements.txt
python -m pip install pytest

foreach ($service in @("catalog", "order", "frontend")) {
    Push-Location "services/$service"

    try {
        python -m pytest -q

        if ($LASTEXITCODE -ne 0) {
            throw "$service tests failed"
        }
    }
    finally {
        Pop-Location
    }
}
```

The tests cover:

- REST API behavior and input validation.
- Database operations and inventory protection.
- Replica synchronization and write forwarding.
- Replication failures and recovery.
- Round Robin load balancing.
- Cache hits, misses and disabled-cache behavior.
- Server-push invalidation and release.
- Concurrent lookup protection.

Test configuration is isolated from the three deployment
feature flags: CACHE_ENABLED, CACHE_INVALIDATION_ENABLED
and SYNCHRONOUS_REPLICATION.

All 286 tests passed under three external environment
configurations, resulting in 858 successful test executions.

## 15. Integration Testing

The integrated five-container deployment was tested using
real REST communication.

| Experiment | Observed Result |
| --- | --- |
| Initial synchronization | Seven books synchronized |
| Catalog load balancing | Requests distributed between replicas |
| Order load balancing | Purchases routed to both replicas |
| Price update | Replicas synchronized and cache invalidated |
| Stock update through backup | Write forwarded and replicas synchronized |
| Purchase | Inventory and order records updated |
| Concurrent catalog writes | Four successful decreases and six rejected requests |
| Concurrent purchases | Four successful purchases and six rejected requests |
| Catalog backup failure | Failure detected and manual recovery verified |
| Order backup failure | Failure detected and manual recovery verified |

The concurrency experiments used an initial inventory of
four units and ten competing requests.

No negative inventory or overselling was observed in these
experiments.

See [Sample Output](docs/sample-output.txt) and
[Failure Recovery](docs/failure-recovery.md).

## 16. Performance Evaluation

The system was evaluated under two configurations:

- Cache and cache invalidation enabled.
- Cache and cache invalidation disabled.

Synchronous backend replication remained enabled in both
configurations.

Each configuration used the same initial catalog and order
state and executed:

- 100 book information lookups.
- 20 purchase requests.

A total of 240 measured benchmark requests completed
successfully.

### Average Response Time

| Operation | Without Cache | With Cache | Change |
| --- | ---: | ---: | --- |
| Lookup | 14.8270 ms | 10.5448 ms | 28.88% lower |
| Purchase | 42.8154 ms | 53.1745 ms | 24.19% higher |

### Lookup Performance

![Lookup performance](docs/performance/lookup_comparison.png)

The cache-enabled lookup workload achieved 99 cache hits
and one cache miss, corresponding to a 99% hit ratio.

### Purchase Performance

![Purchase performance](docs/performance/purchase_comparison.png)

Purchase latency increased when cache coordination was enabled.

The measured difference includes the effects of the complete
deployment configurations and is not an isolated measurement
of invalidation overhead.

### Cache Coordination Measurements

| Operation | Average Time |
| --- | ---: |
| Invalidation | 3.3134 ms |
| Release | 3.2098 ms |
| Combined | 6.5232 ms |

These measurements were obtained from 20 invalidation
requests and 20 release requests during the enabled benchmark.

![Cache coordination](docs/performance/cache_coordination_overhead.png)

### Cache Consistency Experiment

Price updates, stock updates and purchases were used to verify
that cached information was invalidated and refreshed.

| Scenario | First Lookup After Update | Following Cache Hit |
| --- | ---: | ---: |
| Price update | 8.2836 ms | 5.0306 ms |
| Stock update | 7.7165 ms | 4.1942 ms |
| Purchase | 25.1585 ms | 5.1989 ms |

![Cache consistency](docs/performance/cache_consistency.png)

![Post-invalidation lookup](docs/performance/post_invalidation_comparison.png)

The observed results demonstrate the lookup performance
benefit of caching and the additional coordination cost
associated with modifying cached data.

### Evaluation Limitations

The measurements were obtained from local Docker deployments.

Only one benchmark run per configuration was recorded.
The repeated lookup of the same book favors a high cache hit
ratio and does not represent every possible workload.

The results should not be interpreted as production-scale
performance guarantees.

For complete methodology, reproduction instructions, raw
measurements and statistical analysis, see
[Performance Evaluation](docs/performance-results.md).

## 17. Failure Handling and Recovery

The system detects failures during write forwarding,
replication and cache coordination.

If a required backup acknowledgment is unavailable, the
primary reports a failure and can block subsequent writes
until recovery is completed.

A failed response does not necessarily mean that the local
database modification was rolled back.

Recovery requires administrative intervention:

1. Suspend client traffic.
2. Inspect service status and logs.
3. Restore unavailable services.
4. Synchronize Catalog and Order replicas.
5. Verify matching replica data.
6. Clear potentially stale frontend cache data.
7. Verify normal operation before resuming traffic.

Do not automatically retry a failed purchase when its outcome
is uncertain, because the purchase may already have been
recorded.

See the complete
[Failure Recovery Runbook](docs/failure-recovery.md).

## 18. Design Trade-offs and Limitations

### Advantages

- Independent service deployment.
- Persistent backend replica storage.
- Reduced lookup latency through caching.
- Coordinated cache invalidation.
- Serialized primary-side write operations.
- Explicit replication acknowledgment.
- Reproducible performance experiments.

### Limitations and Future Improvements

- Full database snapshots increase replication cost as
  stored data grows.
- The primary remains a single point of failure for writes.
- Automatic primary election is not implemented.
- Backup reads may be stale during replication failures.
- Round Robin does not automatically exclude failed replicas.
- Cache entries and recovery flags are stored in memory.
- Recovery state is not durable across process restarts.
- Catalog and Order changes are not one distributed transaction.
- Failed requests may have partially completed.
- Internal coordination endpoints require stronger security
  before production deployment.
- The cache has no bounded eviction policy.
- Larger workloads and repeated benchmark runs are needed
  for broader performance conclusions.

Future improvements could include incremental replication,
durable recovery state, bounded cache replacement, health-aware
routing, authenticated internal communication and improved
failure recovery.

## 19. Documentation

| Document | Description |
| --- | --- |
| [System Design](docs/design-document.md) | Overall architecture and design decisions |
| [Catalog API](docs/catalog-api.md) | Catalog endpoints and replication behavior |
| [Order API](docs/order-api.md) | Purchase processing and order replication |
| [Frontend API](docs/frontend-api.md) | Client endpoints and cache coordination |
| [Replication Design](docs/replication-design.md) | Primary-backup protocol and synchronization |
| [Caching Design](docs/caching-design.md) | Round Robin, cache policy and invalidation |
| [Failure Recovery](docs/failure-recovery.md) | Failure handling and recovery procedures |
| [Performance Evaluation](docs/performance-results.md) | Benchmark methodology and measured results |
| [Sample Output](docs/sample-output.txt) | Integration test evidence |
| [Lab 1 README](docs/lab1-readme.md) | Archived original project documentation |

### Experimental Evidence

The `docs/performance/` directory contains 29 experimental
evidence files, including raw benchmark measurements,
statistical summaries, database snapshots, service logs
and five performance figures.

Selected evidence:

- [Cache-enabled benchmark](docs/performance/benchmark_enabled.csv)
- [Cache-disabled benchmark](docs/performance/benchmark_disabled.csv)
- [Performance summary](docs/performance/performance_summary.csv)
- [Detailed statistics](docs/performance/detailed_benchmark_summary.csv)
- [Consistency results](docs/performance/consistency_results.csv)
- [Coordination summary](docs/performance/cache_coordination_summary.csv)
- [Post-invalidation results](docs/performance/post_invalidation_summary.csv)

## 20. Conclusion

Bazar.com Lab 2 extends the original distributed bookstore
with replicated backend services, primary-backup
synchronization, Round Robin load balancing, and coordinated
frontend caching.

The implementation demonstrates the distributed systems
concepts studied in the course and evaluates their practical
performance and consistency trade-offs.

Automated tests, integration experiments, performance
measurements and detailed documentation provide evidence
of the implemented functionality and its known limitations.

## Final PDF Reports

| Document | Description |
|---|---|
| [Lab 1 - Final Sample Output](docs/Bazar_Lab1_Final_Sample_Output_Verified.pdf) | Original REST architecture, all 11 APIs, error handling, concurrency, and 100 automated tests. |
| [Lab 2 - Final Design Document](docs/Bazar_Lab2_Final_Design_Document.pdf) | Replication, synchronization, caching, deployment, performance results, and design trade-offs. |
| [Lab 2 - Final Sample Output](docs/Bazar_Lab2_Final_Sample_Output.pdf) | Actual execution screenshots and verification evidence for the replicated and cached system. |
