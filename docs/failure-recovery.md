# Failure Handling and Recovery - Bazar.com Lab 2

## 1. Overview

The replicated Bazar.com system detects communication,
replication, database and cache coordination failures.

The recovery mechanism follows the fixed Primary-Backup
architecture used by the Catalog and Order services.

The primary remains responsible for coordinating writes
and restoring the backup state.

The system implements manual recovery rather than
automatic primary election or automatic failover.

The main recovery objectives are:

- Detect unsuccessful replica synchronization.
- Prevent additional writes after replication failure.
- Preserve locally committed database records.
- Prevent affected cached entries from being served
  while recovery is pending.
- Restore replica equality through REST synchronization.
- Resume normal operations after successful recovery.

## 2. Failure Handling Strategy

The system uses HTTP status codes, communication timeouts,
acknowledgment validation and application-level recovery flags.

| Failure | System Response |
| --- | --- |
| Primary unavailable | Backup forwarding fails |
| Backup unavailable during replication | Primary returns HTTP 503 |
| Invalid replication acknowledgment | Synchronization is not confirmed |
| Catalog cache invalidation failure | Local write is not executed |
| Catalog cache release failure | Recovery is required |
| Insufficient stock | HTTP 409 |
| Local Order database failure | HTTP 500 |

Insufficient stock is a normal application-level rejection,
not a replica failure.

A failed HTTP request does not always indicate that no
database changes occurred.

## 3. Recovery State

Each primary maintains a replication failure flag.

The Catalog primary additionally tracks pending cache entries
that require release.

When a replication failure occurs, the primary enters
a recovery-required state.

```mermaid
stateDiagram-v2
    [*] --> Operational
    Operational --> RecoveryRequired: Coordination failure
    RecoveryRequired --> RecoveryRequired: Reject new writes
    RecoveryRequired --> Synchronizing: Manual sync request
    Synchronizing --> RecoveryRequired: Synchronization failed
    Synchronizing --> Operational: Required recovery completed
```

The recovery flags are stored in application memory.

They are not persisted in the SQLite databases.

The diagram describes the logical recovery behavior,
not a separate implemented state-machine component.

## 4. Catalog Backup Failure

When the Catalog backup becomes unavailable during
a coordinated write, the primary may already have
committed the local database update.

With cache coordination enabled, the affected Frontend
cache entry remains blocked.

The primary returns HTTP 503 and rejects subsequent
coordinated writes until recovery succeeds.

### Failure Sequence

```mermaid
sequenceDiagram
    participant U as Client
    participant P as Catalog Primary
    participant F as Frontend
    participant B as Catalog Backup

    U->>P: Update stock
    P->>F: Invalidate book
    F-->>P: ACK
    Note over P: Commit local update
    P->>B: Replicate snapshot
    Note over B: Backup unavailable
    Note over P: Set recovery flag
    P-->>U: HTTP 503
    U->>P: Another write
    P-->>U: HTTP 503 recovery required
    U->>F: Lookup affected book
    F-->>U: HTTP 503 update in progress
```

### Relevant Error Identifiers

- replication_failed
- replication_recovery_required
- book_update_in_progress

### Recovery Procedure

Restore the backup container:

```powershell
docker compose start catalog-2
```

Synchronize the backup from the primary:

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
```

The primary performs the following operations:

1. Acquires the Catalog write lock.
2. Exports the current primary Catalog snapshot.
3. Sends the snapshot to the backup.
4. Validates the synchronization acknowledgment.
5. Releases pending Frontend cache entries.
6. Clears the recovery-required flag.
7. Returns HTTP 200.

If synchronization or cache release fails, recovery
remains required.

## 5. Verified Catalog Failure Experiment

The Catalog backup failure experiment was performed
using book 5.

The initial quantity was nine copies on both replicas.

The Frontend cache was populated before stopping the
backup container.

| Stage | Observed Result |
| --- | --- |
| Initial primary stock | 9 |
| Initial backup stock | 9 |
| Initial cached lookup | HIT |
| Stop catalog-2 | Backup unavailable |
| Increase primary stock by 2 | HTTP 503 |
| Primary stock after failed replication | 11 |
| Additional stock increase | HTTP 503 |
| Lookup affected cached book | HTTP 503 |
| Restore catalog-2 | Backup available |
| Manual synchronization | HTTP 200 |
| Primary stock after recovery | 11 |
| Backup stock after recovery | 11 |
| First lookup after recovery | MISS |
| Second lookup after recovery | HIT |
| Increase stock through backup by 1 | HTTP 200 |
| Final primary stock | 12 |
| Final backup stock | 12 |

The experiment demonstrated that the local update
remained committed even though replication failed.

Additional writes were blocked until successful recovery.

The affected cached entry was released after synchronization.

A subsequent write through the backup completed successfully.

## 6. Order Backup Failure

The Order primary executes the Catalog stock decrease
before inserting the local order.

After inserting the order, it synchronizes the Order backup.

If Order replication fails, the local order may already
exist and the Catalog stock may already have decreased.

The Order primary returns HTTP 503 and blocks subsequent
purchases until successful synchronization.

### Failure Sequence

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Order Primary
    participant C as Catalog Primary
    participant B as Order Backup

    U->>O: Purchase book
    O->>C: Decrease stock
    C-->>O: HTTP 200
    Note over O: Record order locally
    O->>B: Replicate orders
    Note over B: Backup unavailable
    Note over O: Set recovery flag
    O-->>U: HTTP 503
    U->>O: Another purchase
    O-->>U: HTTP 503 recovery required
```

### Relevant Error Identifiers

- replication_failed
- recovery_required

### Recovery Procedure

Restore the Order backup:

```powershell
docker compose start order-2
```

Synchronize the Order replicas:

```powershell
curl.exe -i -X POST http://localhost:5002/internal/sync
```

The Order primary acquires its purchase lock and
transmits the complete order history to the backup.

After receiving a valid acknowledgment, it clears
the replication failure flag.

New purchases can then be accepted.

## 7. Verified Order Failure Experiment

The Order backup failure experiment was performed
using book 5.

Initially, both Order replicas contained 19 orders.

| Stage | Observed Result |
| --- | --- |
| Initial primary order count | 19 |
| Initial backup order count | 19 |
| Initial Catalog stock | 12 |
| Stop order-2 | Backup unavailable |
| Purchase through primary | HTTP 503 |
| Primary order count | 20 |
| Backup order count before recovery | 19 |
| Additional purchase attempt | HTTP 503 |
| Restore order-2 | Backup available |
| Manual synchronization | HTTP 200 |
| Primary orders after synchronization | 20 |
| Backup orders after synchronization | 20 |
| Purchase through recovered backup | HTTP 201 |
| Final primary order count | 21 |
| Final backup order count | 21 |
| Final Catalog stock | 10 |
| Complete Order history equality | True |
| Complete Catalog equality | True |

The experiment verified that the primary blocked
additional purchases after detecting replication failure.

Manual synchronization restored the Order backup.

The recovered system successfully accepted another purchase.

The failed replication response did not automatically
reverse the original purchase.

## 8. Primary Failure

The system uses fixed primary and backup roles.

If the primary becomes unavailable, the backup cannot
independently execute writes.

Catalog backup write forwarding returns HTTP 503
when communication with the primary fails.

Order backup purchase forwarding also returns HTTP 503
when communication with the primary fails.

The relevant error identifiers are:

- write_forwarding_failed
- purchase_forwarding_failed

Local reads from the backup may remain available.

However, backup data may be outdated if the failure
occurred before synchronization completed.

The Frontend Round Robin load balancer does not implement
automatic health-aware failover.

Requests directed to an unavailable replica may fail.

### Recovery

Restore the original primary.

Inspect its persisted database state and synchronize
the corresponding backup before resuming normal traffic.

The system does not automatically promote the backup
to become the new primary.

## 9. Cache Invalidation Failure

The Catalog primary sends an invalidation request
before executing a database write.

If the invalidation acknowledgment is not received
or is invalid, the primary does not execute the write.

It returns HTTP 503 with the following error identifier:

```text
cache_invalidation_failed
```

The affected book ID remains in the pending cache
coordination set.

The primary enters a recovery-required state.

After restoring Frontend communication, invoke Catalog
synchronization to complete pending recovery.

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
```

An invalidation timeout does not necessarily mean
that the Frontend failed to process the request.

The Frontend may have invalidated and blocked the entry
before the acknowledgment was lost.

## 10. Cache Release Failure

A cache release failure occurs after the Catalog
has attempted to complete its write coordination.

The database update and backup synchronization may
already have completed.

The primary returns HTTP 503 with the error identifier:

```text
cache_release_failed
```

The affected book remains tracked as pending recovery.

Depending on whether the Frontend processed the release
request, the cache entry may still be blocked.

The primary rejects additional coordinated writes
until successful recovery.

Manual synchronization attempts to release pending
cache entries after backup synchronization succeeds.

The failure flag is cleared only when the required
recovery operations complete successfully.

## 11. Catalog and Order Partial Failures

Catalog and Order operations are coordinated separately.

A purchase consists of:

1. Catalog stock verification.
2. Catalog stock decrease.
3. Catalog replica synchronization.
4. Local Order insertion.
5. Order replica synchronization.

The system does not implement a distributed atomic
transaction across the Catalog and Order databases.

The following partial outcomes are possible:

| Failure Point | Possible Persisted State |
| --- | --- |
| Catalog replication failure | Primary stock decreased; no new order |
| Catalog response lost | Stock decrease outcome uncertain |
| Order database insertion failure | Stock decreased; no new order |
| Order replication failure | Stock decreased; order exists at primary |
| Purchase response lost | Purchase may have completed |

Manual replica synchronization restores replica equality.

It does not automatically repair business-level
inconsistencies between inventory and order history.

Such inconsistencies require administrative inspection
and an appropriate corrective action.

## 12. Timeout and Retry Policy

The integrated configuration uses the following
communication timeout values.

| Operation | Timeout |
| --- | ---: |
| Cache coordination | 3 seconds |
| Replica synchronization | 3 seconds |
| Catalog write forwarding | 15 seconds |
| Order-to-Catalog communication | 15 seconds |
| Order purchase forwarding | 45 seconds |
| Frontend backend requests | 55 seconds |

Longer outer request timeouts allow time for nested
service communication.

These values are configuration choices and do not
guarantee completion under every failure scenario.

Write forwarding and purchase forwarding do not
automatically retry uncertain operations.

A timeout may occur after the receiving service
has already committed its database update.

Blind retries can therefore duplicate a purchase
or apply a stock update more than once.

The current implementation does not provide
exactly-once execution or idempotency keys.

## 13. Administrative Recovery Runbook

### Step 1 - Suspend Client Traffic

Stop external clients from submitting new operations.

Keep the Frontend service available when pending cache
coordination must be completed.

### Step 2 - Inspect Container Status

```powershell
docker compose ps
```

### Step 3 - Inspect Service Logs

```powershell
docker compose logs --tail=100 catalog-1 catalog-2
docker compose logs --tail=100 order-1 order-2
docker compose logs --tail=100 frontend
```

### Step 4 - Restore Unavailable Services

Start the affected existing containers as necessary.

```powershell
docker compose start catalog-2
docker compose start order-2
```

Do not delete persistent Docker volumes.

### Step 5 - Synchronize Catalog

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
```

Expected status: HTTP 200.

### Step 6 - Synchronize Order

```powershell
curl.exe -i -X POST http://localhost:5002/internal/sync
```

Expected status: HTTP 200.

### Step 7 - Verify Replica Equality

Compare all seven Catalog records and the complete
Order histories.

```powershell
python -c "import requests; a=[requests.get(f'http://localhost:5001/info/{i}').json() for i in range(1,8)]; b=[requests.get(f'http://localhost:5003/info/{i}').json() for i in range(1,8)]; print('Catalog consistent:',a==b); assert a==b"

python -c "import requests; a=requests.get('http://localhost:5002/orders').json(); b=requests.get('http://localhost:5004/orders').json(); print('Order consistent:',a==b); assert a==b"
```

These comparisons assume successful HTTP responses
from all replica endpoints.

### Step 8 - Clear Potentially Stale Cache Data

After successful synchronization, and while external
traffic remains suspended, restart the Frontend if
cached data may be outdated.

```powershell
docker compose restart frontend
```

Restarting the Frontend clears its in-memory cache.

Do not use a Frontend restart as a substitute for
completing pending Catalog recovery.

### Step 9 - Verify Cache Behavior

With cache enabled:

```powershell
curl.exe -i http://localhost:5000/info/5
curl.exe -i http://localhost:5000/info/5
```

Expected behavior after clearing the cache:

- First successful lookup: X-Cache MISS.
- Second successful lookup: X-Cache HIT.
- Both responses contain the current book information.

### Step 10 - Resume Normal Traffic

Resume client operations only after successful
synchronization and state verification.

Inspect uncertain purchases and inventory changes
before retrying them.

## 14. Initial Startup and Restart Recovery

Persistent database records survive normal container
restarts when Docker volumes are preserved.

Recovery flags, pending cache entries and cached
book information are maintained in memory.

They may be lost when the corresponding application
process restarts.

For initial startup or a controlled full-system restart,
synchronize both backend replica pairs before accepting
normal Frontend traffic.

```powershell
docker compose up -d catalog-1 catalog-2 order-1 order-2

curl.exe -i -X POST http://localhost:5001/internal/sync

curl.exe -i -X POST http://localhost:5002/internal/sync

docker compose up -d frontend
```

Wait until each required service is ready before
sending synchronization requests.

For recovery involving existing pending cache entries,
the Frontend must be available to receive cache
release requests.

Manual startup synchronization is an operational
procedure, not automatic restart recovery.

## 15. Failure Recovery Testing

Failure-related behavior is covered by automated
Catalog and Order tests.

| Service | Total Passing Tests |
| --- | ---: |
| Catalog | 125 |
| Order | 90 |
| Frontend | 71 |
| Total | 286 |

The totals include normal functionality and failure tests.

Failure-related test coverage includes:

- Replication connection failures.
- Invalid replication acknowledgments.
- Forwarding failures.
- Cache invalidation failures.
- Cache release failures.
- Rejection of new writes during recovery.
- Successful manual synchronization.
- Resumption of operations after recovery.

Integrated backup failure experiments were also
performed using Docker containers.

The reported results describe the observed test
scenarios rather than a guarantee of recovery from
every possible distributed failure.

## 16. Known Limitations and Future Improvements

| Current Limitation | Possible Future Improvement |
| --- | --- |
| Fixed primary roles | Automatic primary election |
| Manual synchronization | Automated recovery procedures |
| In-memory recovery flags | Persistent recovery state |
| Full database snapshots | Incremental replication |
| No snapshot versioning | Ordered and versioned snapshots |
| No exactly-once execution | Idempotent operation identifiers |
| No cross-service atomic transaction | Transaction coordination |
| No health-aware routing | Replica health monitoring |
| Unauthenticated internal APIs | Service authentication |

These improvements are not implemented in Lab 2.

They are identified as possible extensions to the
current educational system.

## 17. Conclusion

The implemented recovery mechanism detects failed
replication and blocks additional coordinated writes
until manual synchronization succeeds.

Catalog recovery also coordinates the release of
affected Frontend cache entries.

The tested recovery procedures restored replica
equality and allowed successful operations to resume.

The system intentionally distinguishes successful
replica synchronization from distributed transaction
atomicity and automatic failover.

## Related Documentation

- catalog-api.md
- order-api.md
- replication-design.md
- caching-design.md
- performance-results.md
