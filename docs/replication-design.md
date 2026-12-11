# Replication Design - Bazar.com Lab 2

## 1. Overview

Lab 2 extends the original distributed bookstore by introducing
service replication, load balancing, cache consistency, and
coordinated write operations.

The system retains its original REST-based microservice
architecture while introducing two Catalog replicas and
two Order replicas.

The main design objectives are:

- Maintain independent replicated databases.
- Keep replicas synchronized after successful writes.
- Prevent conflicting concurrent write operations.
- Support local reads from Catalog replicas.
- Coordinate Frontend cache invalidation with Catalog updates.
- Detect replication failures and support manual recovery.

## 2. System Architecture

The integrated system consists of five Docker containers.

| Service | Role | Host Port |
| --- | --- | --- |
| frontend | Client interface, cache and load balancing | 5000 |
| catalog-1 | Catalog primary | 5001 |
| catalog-2 | Catalog backup | 5003 |
| order-1 | Order primary | 5002 |
| order-2 | Order backup | 5004 |

```mermaid
flowchart TD
    Client --> F[Frontend]

    F --> C1[Catalog Primary]
    F --> C2[Catalog Backup]

    F --> O1[Order Primary]
    F --> O2[Order Backup]

    C2 -->|Forward writes| C1
    C1 -->|Replicate snapshot| C2

    O2 -->|Forward purchases| O1
    O1 -->|Replicate snapshot| O2

    O1 -->|REST requests| C1
    C1 -->|Invalidate and release cache| F

    C1 --- D1[(Catalog Primary DB)]
    C2 --- D2[(Catalog Backup DB)]
    O1 --- D3[(Order Primary DB)]
    O2 --- D4[(Order Backup DB)]
```

Each backend replica maintains an independent SQLite database
and persistent Docker volume.

All inter-service communication uses HTTP REST requests.

## 3. Relationship to Course Concepts

The design applies concepts introduced in the Distributed
Synchronization and Replication and Consistency lectures.

| Course Concept | Application in Bazar.com |
| --- | --- |
| Permanent Replicas | Fixed Catalog and Order replicas |
| Mirroring | Backup maintains a copy of primary data |
| Primary-Based Protocol | Each replicated service has one designated primary |
| Remote-Write Primary-Backup | Writes are forwarded to the primary |
| Synchronous Replication | Primary waits for backup acknowledgment |
| Centralized Mutual Exclusion | Primary serializes write operations |
| Server-Push Invalidation | Catalog notifies Frontend before modifying data |
| Sequential Consistency | Consistency objective motivating ordered writes |

The implementation follows the Remote-Write Primary-Backup
approach discussed in the course.

The implementation does not claim a formal guarantee of
sequential consistency for every possible execution,
particularly during failures and direct replica reads.

## 4. Permanent Replicas

The system uses permanent replicas with fixed roles.

### Catalog Replicas

- catalog-1 is the designated primary.
- catalog-2 is the designated backup.
- Both maintain independent copies of the Catalog.
- Both can serve local search and information requests.

### Order Replicas

- order-1 is the designated primary.
- order-2 is the designated backup.
- Both maintain independent copies of the order history.
- Both can serve local order-history requests.

Replica roles are configured through environment variables.

Roles do not migrate dynamically.

## 5. Remote-Write Primary-Backup Protocol

The primary is responsible for executing write operations.

A write request received by a backup is forwarded to
the corresponding primary.

The primary executes the operation locally and synchronizes
the backup before acknowledging a successful write.

### Catalog Write Operations

- Update book price.
- Increase book stock.
- Decrease book stock.

### Order Write Operations

- Purchase a book.
- Record the resulting order.

The backup does not independently execute the original
write operation.

This design avoids conflicting independent writes at
different replicas.

## 6. Catalog Write Sequence

```mermaid
sequenceDiagram
    participant Client
    participant P as Catalog Primary
    participant F as Frontend Cache
    participant B as Catalog Backup

    Client->>P: PUT book update
    Note over P: Acquire write lock
    P->>F: Invalidate book
    F-->>P: Invalidation ACK
    Note over P: Execute SQLite update
    P->>B: POST complete snapshot
    Note over B: Replace local records
    B-->>P: Synchronization ACK
    P->>F: Release cache entry
    F-->>P: Release ACK
    Note over P: Release write lock
    P-->>Client: HTTP 200
```

When a request reaches the Catalog backup, it is first
forwarded to the primary.

The primary coordinates cache invalidation, local database
updates, backup synchronization and cache release.

A successful HTTP 200 response is returned after the
required coordination completes.

## 7. Order Purchase Sequence

```mermaid
sequenceDiagram
    participant F as Frontend
    participant O as Order Primary
    participant C as Catalog Primary
    participant CB as Catalog Backup
    participant OB as Order Backup

    F->>O: POST purchase
    Note over O: Acquire purchase lock
    O->>C: GET book information
    C-->>O: Book information
    O->>C: PUT decrease stock
    C->>F: Invalidate cache
    F-->>C: ACK
    Note over C: Decrease stock
    C->>CB: Replicate Catalog snapshot
    CB-->>C: ACK
    C->>F: Release cache entry
    F-->>C: ACK
    C-->>O: HTTP 200
    Note over O: Record order locally
    O->>OB: Replicate Order snapshot
    OB-->>O: ACK
    Note over O: Release purchase lock
    O-->>F: HTTP 201
```

If the Frontend selects the Order backup, the purchase
is forwarded to the Order primary.

Catalog replication and Order replication are separate
coordination operations.

The purchase is not implemented as one distributed
atomic transaction.

## 8. Centralized Mutual Exclusion

The primary-based architecture provides one coordination
point for each replicated service.

The Catalog primary uses a threading.Lock to serialize
Catalog writes.

The Order primary uses a separate threading.Lock to
serialize purchase operations.

Manual synchronization uses the same lock as the
corresponding service's write operations.

### Catalog Critical Section

The Catalog critical section includes:

1. Recovery-state validation.
2. Cache invalidation.
3. Local database update.
4. Backup synchronization.
5. Cache release.

### Order Critical Section

The Order critical section includes:

1. Recovery-state validation.
2. Catalog availability verification.
3. Catalog stock decrement.
4. Local order insertion.
5. Order backup synchronization.

The implementation uses local Python locks at designated
primaries rather than a separate distributed lock server.

The locks serialize operations within their respective
primary application processes.

## 9. Atomic Inventory Protection

The Catalog performs a conditional SQL update when
decreasing stock.

```sql
UPDATE books
SET quantity = quantity - ?
WHERE id = ?
  AND quantity >= ?;
```

The stock availability condition and stock decrement
are evaluated within the same database statement.

An insufficient-stock operation is rejected with
HTTP 409.

This provides an additional database-level protection
against negative inventory.

The Order Service's preliminary stock check does not
replace this atomic Catalog operation.

## 10. Snapshot-Based Replication

The primary exports its complete database records
after a successful local write.

The snapshot is transmitted to the backup through
the internal REST API.

### Catalog Snapshot

```json
{
  "books": [
    {
      "id": 5,
      "title": "How to finish Project 3 on time",
      "topic": "distributed systems",
      "quantity": 10,
      "price": 45.0
    }
  ]
}
```

### Order Snapshot

```json
{
  "orders": [
    {
      "id": 1,
      "item_id": 5,
      "title": "How to finish Project 3 on time",
      "created_at": "2026-12-11T17:00:00+00:00"
    }
  ]
}
```

These examples contain one illustrative record each.
Actual snapshots contain the complete database records.

The backup replaces its local records inside a SQLite
transaction.

Original identifiers and record values are preserved.

The primary validates the backup acknowledgment before
returning a successful write response.

## 11. Internal Synchronization Protocol

Both replicated services expose the following internal
REST endpoints.

| Method | Endpoint | Allowed Role |
| --- | --- | --- |
| GET | /internal/snapshot | Primary |
| POST | /internal/snapshot | Backup |
| POST | /internal/sync | Primary |

The snapshot export endpoint retrieves the primary state.

The snapshot application endpoint replaces the backup state.

The synchronization endpoint coordinates manual
synchronization and recovery.

Catalog acknowledgment:

```json
{
  "status": "synchronized",
  "book_count": 7
}
```

Order acknowledgment:

```json
{
  "status": "synchronized",
  "order_count": 21
}
```

The Order count is illustrative and changes as purchases
are recorded.

The primary validates the acknowledgment status and
record count.

## 12. Server-Push Cache Consistency

The Frontend maintains an in-memory cache of book
information retrieved through lookup requests.

The Catalog primary sends invalidation requests before
executing database writes.

The affected cache entry is removed and blocked while
the update is in progress.

After successful Catalog synchronization, the primary
releases the cache entry.

The next successful lookup retrieves updated information
from a Catalog replica.

This follows the server-push invalidation approach
discussed in the course.

Invalidation was selected instead of pushing updated
book values directly into the cache.

This keeps the Catalog responsible for authoritative
data and the Frontend responsible for cached copies.

## 13. Load Balancing and Replication

The Frontend uses Round Robin load balancing to select
Catalog and Order replicas.

Catalog search requests and uncached information requests
can be distributed across both Catalog replicas.

Cache hits do not require a Catalog request.

Purchase requests can be sent to either Order replica,
but purchases received by the backup are forwarded
to the primary.

Consequently, load balancing distributes incoming requests
but does not distribute independent write execution.

## 14. Consistency Properties

The design establishes one designated writer per
replicated service.

Successful writes are serialized at the corresponding
primary and acknowledged after required synchronization.

After successful synchronization, primary and backup
database records are expected to match.

The implementation was verified using direct comparisons
of Catalog records and complete Order histories.

Temporary differences can still be observed during
replication or failure.

Direct replica reads do not acquire the primary write lock.

Therefore, the implementation does not provide a formal
proof of sequential consistency or linearizability for
all possible executions.

## 15. Failure Detection and Recovery

A replication failure causes the corresponding primary
to enter a recovery-required state.

New coordinated writes or purchases are rejected until
manual synchronization succeeds.

The Catalog also tracks pending cache entries that
require release.

Recovery is performed by restoring the unavailable
replica and invoking the primary synchronization endpoint.

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
curl.exe -i -X POST http://localhost:5002/internal/sync
```

A local database write may already have committed before
replication failure is detected.

The system does not automatically roll back such writes.

Detailed failure scenarios and recovery procedures are
documented in failure-recovery.md.

## 16. Experimental Verification

The integrated implementation passed 286 automated tests.

| Service | Passed Tests |
| --- | ---: |
| Catalog | 125 |
| Order | 90 |
| Frontend | 71 |
| Total | 286 |

### Concurrent Catalog Writes

| Metric | Result |
| --- | ---: |
| Initial stock | 4 |
| Concurrent requests | 10 |
| Successful writes | 4 |
| Insufficient-stock responses | 6 |
| Final primary stock | 0 |
| Final backup stock | 0 |

### Concurrent Purchases

| Metric | Result |
| --- | ---: |
| Initial stock | 4 |
| Concurrent purchase requests | 10 |
| Successful purchases | 4 |
| Insufficient-stock responses | 6 |
| Final stock on both Catalog replicas | 0 |
| Initial order count | 15 |
| Final order count on both replicas | 19 |

Both experiments completed without overselling in the
tested scenarios.

Replica equality was verified after the experiments.

Additional integration experiments verified:

- Catalog Round Robin routing.
- Order Round Robin routing.
- Cache MISS and HIT behavior.
- Server-push invalidation.
- Price update synchronization.
- Backup write forwarding.
- Catalog backup failure and recovery.
- Order backup failure and recovery.

Performance measurements are documented separately.

## 17. Design Trade-offs

| Design Choice | Advantage | Limitation |
| --- | --- | --- |
| Permanent replicas | Simple deployment and configuration | Fixed replica roles |
| Primary-backup | Centralized write ordering | Primary write bottleneck |
| Synchronous replication | Confirmed synchronization before success | Additional write latency |
| Full snapshots | Simple synchronization and recovery | Increasing communication cost |
| Primary locks | Straightforward mutual exclusion | Serialized write throughput |
| Push invalidation | Prevents serving affected cached entries during updates | Additional REST requests |
| Round Robin | Simple request distribution | No health-aware routing |
| Independent SQLite databases | Persistent isolated replica storage | Requires explicit synchronization |

## 18. Known Limitations

The implementation is intended for an educational
distributed systems project.

Its limitations include:

- No automatic primary election or failover.
- No automatic rollback after replication failure.
- No distributed atomic transaction across Catalog and Order.
- No exactly-once request execution.
- No durable replication failure flags.
- No snapshot versioning to reject outdated snapshots.
- No automatic recovery after every possible process restart.
- No authentication for internal synchronization endpoints.
- Full snapshot costs increase with database size.
- Direct replica reads may temporarily observe different states.

Manual synchronization should be completed before serving
normal traffic when replicas are initialized or repaired.

## 19. Conclusion

The Lab 2 architecture extends Bazar.com using permanent
replicas, Remote-Write Primary-Backup replication,
centralized mutual exclusion, synchronous synchronization,
Round Robin load balancing and server-push cache invalidation.

The design demonstrates how the replication and
synchronization concepts introduced in the course can
be applied to a REST-based distributed bookstore.

Automated tests and integrated experiments validate
the implemented behavior under the tested workloads
and failure scenarios.

## Related Documentation

- catalog-api.md
- order-api.md
- frontend-api.md
- caching-design.md
- failure-recovery.md
- performance-results.md
