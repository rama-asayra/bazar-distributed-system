# Frontend Caching and Load Balancing Design

## 1. Introduction

Lab 2 extends the Bazar.com distributed bookstore with
backend replication, frontend caching, load balancing,
and server-push cache invalidation.

The caching subsystem reduces repeated communication
with Catalog replicas while coordinating cached data
with backend modifications.

The Frontend remains a single client-facing service.

## 2. Design Objectives

The main objectives are:

- Reduce repeated book lookup latency.
- Reduce unnecessary Catalog requests.
- Distribute backend requests among replicas.
- Prevent invalidated data from being reused.
- Coordinate cache invalidation with backend writes.
- Support concurrent frontend requests.
- Preserve the existing REST API.
- Allow performance comparison with and without caching.

## 3. Relationship to Course Concepts

The design applies concepts covered in the distributed
systems course.

| Course Concept | Project Implementation |
|---|---|
| Client-side caching | Frontend caches Catalog lookup responses |
| Replication | Two Catalog and two Order replicas |
| Permanent replicas | Backend replicas remain deployed |
| Primary-backup protocol | Writes are coordinated by the primary |
| Remote-write protocol | Backup replicas forward writes to the primary |
| Server-push approach | Catalog primary sends invalidation requests |
| Mutual exclusion | Locks protect shared state and serialize primary writes |
| Load balancing | Round Robin replica selection |

The Frontend acts as a client of the backend services
and as an API gateway for external users.

The local cache version counter is an implementation
mechanism for detecting invalidated outstanding lookups.

It is not a distributed clock, consensus algorithm,
or distributed version-vector protocol.

## 4. System Architecture

The deployed system contains one Frontend and four
backend replicas.

```mermaid
flowchart TD
    U[Client] --> F[Frontend API]
    F --> C[Book Cache]
    F --> CLB[Catalog Load Balancer]
    F --> OLB[Order Load Balancer]

    CLB --> C1[Catalog Primary]
    CLB --> C2[Catalog Backup]

    OLB --> O1[Order Primary]
    OLB --> O2[Order Backup]

    C2 -->|Forward writes| C1
    C1 -->|Synchronize| C2

    O2 -->|Forward purchases| O1
    O1 -->|Synchronize| O2
    O1 -->|Catalog operations| C1

    C1 -->|Invalidate and release| F
```

Each backend replica maintains an independent SQLite
database.

The Frontend cache is stored in process memory.

## 5. Implementation Components

| File | Responsibility |
|---|---|
| `services/frontend/app/cache.py` | Thread-safe cache and version validation |
| `services/frontend/app/load_balancer.py` | Round Robin replica selection |
| `services/frontend/app/routes.py` | Client-facing REST endpoints |
| `services/frontend/app/invalidation.py` | Internal invalidation and release APIs |
| `services/frontend/app/config.py` | Cache and replica configuration |
| `services/frontend/app/__init__.py` | Application and cache initialization |
| `services/frontend/app/clients/catalog_client.py` | Catalog communication |
| `services/frontend/app/clients/order_client.py` | Order communication |
| `services/catalog/app/cache_client.py` | Server-push cache requests |
| `services/catalog/app/write_coordinator.py` | Write and cache coordination |

## 6. Cache Data Structure

The cache is implemented by the BookCache class.

It maintains four main components.

| Component | Data Structure | Purpose |
|---|---|---|
| `_data` | Dictionary | Stores cached book information |
| `_blocked` | Set | Tracks books undergoing updates |
| `_versions` | Dictionary | Tracks local invalidation versions |
| `_lock` | Thread lock | Protects shared cache state |

The book identifier is used as the cache key.

The cached value contains the successful Catalog
lookup response, including title, price, and quantity.

Illustrative cached entry:

```python
{
    5: {
        "title": "How to finish Project 3 on time",
        "price": 45.0,
        "quantity": 10
    }
}
```

The dictionary key represents the book identifier.

Cache methods return or store copies of book dictionaries
to avoid unintended modification of cached values.

## 7. Cache Scope and Policy

Only successful book information lookups are cached.

| Operation | Cached |
|---|---|
| GET /info/item_id | Yes, when enabled |
| GET /search/topic | No |
| POST /purchase/item_id | No |
| GET /health | No |
| Failed backend lookup | No |

The cache is populated on demand.

The first successful lookup retrieves information from
a Catalog replica and stores the result.

Subsequent lookups can reuse the stored information.

The implementation does not use a time-to-live policy.

Entries are removed by explicit invalidation, cache
clearing, or process restart.

The current implementation does not include a bounded
cache capacity or LRU replacement.

LRU is a possible future improvement rather than an
implemented feature.

## 8. Cache Lookup Algorithm

The Frontend processes book lookups as follows:

1. Read the current cache state and local version.
2. Reject the lookup if the book is blocked.
3. Return cached information if caching is enabled
   and a valid entry exists.
4. Otherwise, select a Catalog replica.
5. Retrieve book information through REST.
6. Validate that the local version has not changed
   and that the book is not blocked.
7. Store the successful response if caching is enabled.
8. Return the book information to the client.

```mermaid
flowchart TD
    A[Book lookup request] --> B[Read cache state and version]
    B --> C{Book blocked?}
    C -->|Yes| D[Return HTTP 503]
    C -->|No| E{Enabled and cached?}
    E -->|Yes| F[Return 200 HIT]
    E -->|No| G[Select Catalog replica]
    G --> H[Retrieve book information]
    H --> I{Backend success?}
    I -->|No| J[Return mapped error]
    I -->|Yes| K{Version valid and not blocked?}
    K -->|No| D
    K -->|Yes| L{Cache enabled?}
    L -->|Yes| M[Store book information]
    M --> N[Return 200 MISS]
    L -->|No| O[Return 200 DISABLED]
```

The successful response contains an X-Cache header.

| Header | Description |
|---|---|
| HIT | Served from local cache |
| MISS | Retrieved from backend with caching enabled |
| DISABLED | Retrieved from backend without cache storage |

## 9. Round Robin Load Balancing

The Frontend maintains two independent load balancers.

The Catalog load balancer handles search requests and
book lookups that require backend communication.

The Order load balancer handles purchase requests.

Each load balancer maintains a list of replica URLs and
a current index.

The selection algorithm is:

```text
Acquire lock

selected_replica = replicas[current_index]

current_index =
    (current_index + 1) mod number_of_replicas

Release lock

Return selected_replica
```

For two replicas, successive selections alternate:

```text
Replica 1
Replica 2
Replica 1
Replica 2
```

Cache hits do not advance the Catalog load balancer.

The Catalog search and lookup operations share the
same Catalog selection index.

The Order load balancer maintains a separate index.

Round Robin distributes requests but does not measure
replica workload or availability.

No automatic retry or health-aware failover is implemented.

## 10. Server-Push Cache Invalidation

Cached information becomes outdated when the Catalog
changes a book's price or available quantity.

The project uses server-push invalidation rather than
periodic client polling.

The Catalog primary initiates invalidation before
applying a database modification.

The Frontend does not periodically query the Catalog
to check whether cached entries have changed.

The invalidation protocol is used for:

- Price updates.
- Stock increases.
- Stock decreases.
- Stock decreases caused by purchases.

## 11. Invalidation and Release Protocol

The successful coordinated write sequence is:

1. The Catalog primary acquires its write lock.
2. The primary sends an invalidation request.
3. The Frontend removes the cached entry.
4. The Frontend blocks the affected book and increments
   its local version.
5. The Frontend acknowledges invalidation.
6. The Catalog primary applies the database write.
7. The primary synchronizes its backup.
8. The backup acknowledges synchronization.
9. The primary sends a cache release request.
10. The Frontend removes the blocked status.
11. The Frontend acknowledges release.
12. The primary returns the successful write response.

```mermaid
sequenceDiagram
    participant P as Catalog Primary
    participant F as Frontend
    participant B as Catalog Backup

    Note over P: Acquire write lock

    P->>F: POST /internal/cache/invalidate
    Note over F: Remove entry, block book, increment version
    F-->>P: Invalidation acknowledgment

    Note over P: Apply database write

    P->>B: POST /internal/snapshot
    B-->>P: Synchronization acknowledgment

    P->>F: POST /internal/cache/release
    Note over F: Remove blocked status
    F-->>P: Release acknowledgment

    Note over P: Return success and release lock
```

The cache is not populated directly by the Catalog.

The next successful lookup retrieves the updated
information from a Catalog replica.

## 12. Internal Coordination APIs

### Invalidation Endpoint

```text
POST /internal/cache/invalidate
```

Request:

```json
{
    "book_id": 5
}
```

Successful response:

```json
{
    "status": "invalidated",
    "book_id": 5
}
```

HTTP status: 200.

### Release Endpoint

```text
POST /internal/cache/release
```

Request:

```json
{
    "book_id": 5
}
```

Successful response:

```json
{
    "status": "released",
    "book_id": 5
}
```

HTTP status: 200.

Both endpoints validate that the book identifier is a
positive integer.

Invalid requests return HTTP 400.

## 13. Concurrent Lookup Protection

A lookup may begin before a Catalog update but finish
after the cache has been invalidated.

Without additional validation, its old response could
repopulate the cache after invalidation.

The implementation addresses this race using local
version counters.

Consider the following illustrative sequence:

1. A lookup begins with local version 0.
2. The Frontend sends a backend request.
3. An invalidation removes the cached entry and
   increments the local version to 1.
4. The outstanding lookup returns.
5. The Frontend compares version 0 with version 1.
6. The outdated lookup result is rejected.

The rejected lookup returns HTTP 503 with:

```json
{
    "error": "book_update_in_progress"
}
```

The same error is returned when a lookup targets a
currently blocked book.

```mermaid
sequenceDiagram
    participant U as Client
    participant F as Frontend
    participant C as Catalog Replica
    participant P as Catalog Primary

    U->>F: GET /info/5
    Note over F: Capture version 0

    F->>C: Retrieve book information

    P->>F: Invalidate book 5
    Note over F: Increment version to 1
    F-->>P: Acknowledgment

    C-->>F: Outstanding lookup response

    Note over F: Version mismatch
    F-->>U: HTTP 503
```

This mechanism prevents an invalidated outstanding
lookup from restoring an obsolete cache entry.

It does not provide a general distributed transaction
or a formal guarantee of linearizability.

## 14. Thread Safety and Mutual Exclusion

The cache protects its shared data structures using
a thread lock.

The lock protects operations involving cached entries,
blocked books, and local versions.

Backend HTTP requests are not performed while holding
the cache lock.

Instead, the lookup captures a version before contacting
the backend and validates it afterward.

This avoids holding the cache lock throughout network
communication.

The Round Robin selection index is protected by a
separate thread lock.

The Catalog primary also uses its own write lock to
serialize coordinated writes.

These locks protect shared state within their respective
service processes.

They are not a general distributed locking service.

## 15. Purchase Integration

Purchase responses are never served from the cache.

The Frontend forwards each purchase to a selected
Order replica.

If the backup receives the purchase, it forwards it
to the primary Order replica.

The Order primary communicates with the Catalog primary
to check and decrease stock.

The Catalog stock decrease triggers the same
invalidation and release protocol used for other
Catalog modifications.

After the successful stock decrease, the Order primary
records the order and synchronizes its backup.

The next book lookup retrieves the updated stock value.

The Catalog cache release occurs after Catalog
synchronization, not after the complete Order
replication sequence.

## 16. Failure Handling and Recovery

### Invalidation Failure

If the Catalog primary cannot confirm invalidation,
the coordinated write is rejected before applying
the database modification.

The primary enters its recovery-required state.

### Replication Failure

If the primary database write succeeds but the
Catalog backup cannot confirm synchronization,
the write returns HTTP 503.

The affected cache entry remains blocked when
invalidation was enabled.

Further coordinated writes are rejected until recovery.

The local database modification is not automatically
rolled back.

### Release Failure

If the Catalog replicas synchronize successfully but
cache release cannot be confirmed, the primary returns
HTTP 503 and requires recovery.

### Manual Recovery

The Catalog primary exposes:

```text
POST /internal/sync
```

Recovery synchronizes the backup and attempts to release
pending cache entries.

The recovery-required state is cleared after successful
completion of these operations.

### Failure Limitations

The recovery state and blocked-book information are
stored in memory.

Process restarts may remove this information.

Direct backend reads are not protected by the Frontend
cache blocking mechanism.

Manual synchronization without a corresponding pending
invalidation does not automatically invalidate every
cached entry.

Therefore, the implemented protocol improves consistency
under the tested operating conditions but does not
guarantee consistency under every possible failure.

## 17. Cache Configuration

Caching is controlled through the CACHE_ENABLED
environment variable.

Catalog server-push invalidation is controlled through
CACHE_INVALIDATION_ENABLED.

The performance evaluation uses the following modes:

| Setting | Enabled Mode | Disabled Mode |
|---|---|---|
| CACHE_ENABLED | true | false |
| CACHE_INVALIDATION_ENABLED | true | false |
| Synchronous replication | true | true |
| Catalog replicas | 2 | 2 |
| Order replicas | 2 | 2 |
| Round Robin | enabled | enabled |

Both cache-related settings must be configured together
for the intended benchmark comparison.

Disabling invalidation while retaining cached lookup
responses can allow outdated cached information.

The internal cache endpoints remain registered even
when cache storage is disabled.

## 18. Design Trade-offs

### Advantages

- Repeated lookups can avoid backend communication.
- Server-push invalidation avoids periodic polling.
- Invalidation targets the affected book.
- Round Robin provides simple request distribution.
- Local locks protect shared state.
- Version validation protects against stale cache refill.
- The implementation is suitable for the educational
  five-service deployment.

### Costs

- Each coordinated update requires additional HTTP
  communication with the Frontend.
- Cache invalidation and release add write latency.
- Blocked books may temporarily return HTTP 503.
- Synchronous replication adds coordination latency.
- Full database snapshots increase synchronization cost
  as the stored data grows.
- The single Frontend remains a potential failure point.

## 19. Verification

The Frontend regression suite contains 71 passing tests
in the verified execution.

Integration and performance experiments demonstrate:

- Alternating Catalog replica selection.
- Alternating Order replica selection.
- Cache MISS followed by cache HIT.
- Cache-disabled lookup behavior.
- Invalidation after price updates.
- Invalidation after stock updates.
- Invalidation after purchases.
- Matching replica data after successful experiments.
- Manual recovery after tested replication failures.

The enabled benchmark produced 99 hits and one miss
for 100 repeated lookup requests.

The disabled benchmark produced 100 successful
uncached lookups.

Both modes completed 20 successful purchases.

Detailed measured response times are documented in
the performance results report.

## 20. Future Improvements

Possible improvements include:

- Bounded cache capacity and LRU replacement.
- Durable recovery and invalidation state.
- Health-aware replica selection.
- Automatic failover.
- Incremental replication instead of full snapshots.
- Authentication for internal REST endpoints.
- Improved handling of partially completed purchases.
- Evaluation with larger and more diverse workloads.

These are proposed improvements and are not claimed
as implemented Lab 2 features.

## 21. Conclusion

The Frontend combines Round Robin load balancing,
on-demand in-memory caching, and server-push invalidation
with the backend primary-backup replication protocol.

The design reduces repeated lookup communication while
coordinating cache updates with successful Catalog writes.

The implementation demonstrates the benefits and
coordination costs of caching in a replicated
distributed system.

## 22. Related Documentation

- [Frontend API](frontend-api.md)
- [Catalog API](catalog-api.md)
- [Order API](order-api.md)
- [Replication Design](replication-design.md)
- [Failure Recovery](failure-recovery.md)
- [Performance Results](performance-results.md)
