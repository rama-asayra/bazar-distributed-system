# Order Service REST API - Lab 2

This document describes the REST API endpoints provided by the Order Service in the Bazar.com distributed bookstore.

The Order Service communicates with the Catalog Service to verify book availability and decrease stock. Successful purchases are recorded persistently in a separate SQLite database.

Each endpoint is documented with its purpose, request format, response format, HTTP status codes, and logging behavior.

---

## 1. Purchase a Book

### Endpoint

`POST /purchase/<item_id>`

### Purpose

Purchase one copy of a book identified by its item ID.

The Order Service performs the following operations:

1. Requests the book information from the Catalog Service.
2. Checks whether the book is available.
3. Requests a stock decrease of one copy.
4. Records the successful purchase in the Order database.
5. Synchronizes the Order backup when synchronous replication is enabled.
6. Returns the purchase confirmation and order details after successful synchronization.

Purchases are forwarded to the primary Order replica and serialized using a centralized Python threading lock. The Catalog Service also performs an atomic stock decrease to protect stock quantities against concurrent requests.

### Path Parameter

- `item_id` — Integer identifier of the book being purchased.

### Request Body

No JSON request body is required.

### Example Request

```http
POST /purchase/2
```

PowerShell command:

```powershell
curl.exe -i -X POST http://localhost:5002/purchase/2
```

### Successful Response

**Status:** `201 Created`

Example response from a successful execution:

```json
{
  "message": "bought book RPCs for Noobs",
  "order": {
    "created_at": "2026-11-06T19:38:02.538325+00:00",
    "id": 2,
    "item_id": 2,
    "title": "RPCs for Noobs"
  }
}
```

The order ID and timestamp are generated during execution and vary between purchases.

### Response Fields

| Field              | Type    | Description                                     |
| ------------------ | ------- | ----------------------------------------------- |
| `message`          | String  | Purchase confirmation containing the book title |
| `order`            | Object  | Details of the recorded order                   |
| `order.id`         | Integer | Unique order identifier                         |
| `order.item_id`    | Integer | Purchased book identifier                       |
| `order.title`      | String  | Purchased book title                            |
| `order.created_at` | String  | Order creation timestamp                        |

### Error Responses

#### Book Not Found

If the requested item does not exist in the Catalog Service:

**Status:** `404 Not Found`

```json
{
  "error": "Item not found"
}
```

#### Out of Stock

If no copies are available, or the Catalog rejects the stock decrease because stock is insufficient:

**Status:** `409 Conflict`

```json
{
  "error": "Item is out of stock"
}
```

The Order Service does not record a purchase when stock availability validation fails.

#### Catalog Service Unavailable

If the Catalog Service cannot be reached or its client reports an availability failure:

**Status:** `503 Service Unavailable`

```json
{
  "error": "Catalog service unavailable"
}
```

#### Order Database Failure

If the Catalog stock decrease succeeds but recording the order in SQLite fails:

**Status:** `500 Internal Server Error`

```json
{
  "error": "Order could not be recorded; stock may have changed"
}
```

This is a known limitation: the stock decrease and order insertion occur in separate services and databases, so they do not share one atomic transaction.

### Status Codes

| Status Code                 | Meaning                               |
| --------------------------- | ------------------------------------- |
| `201 Created`               | Purchase completed and order recorded |
| `404 Not Found`             | Requested book does not exist         |
| `409 Conflict`              | Requested book is out of stock        |
| `503 Service Unavailable`   | Catalog Service is unavailable        |
| `500 Internal Server Error` | Order could not be recorded           |

### Logging

The Order Service records successful purchases and failures using Python logging.

**Successful purchase:**

```text
bought book RPCs for Noobs
```

**Book not found:**

```text
Purchase failed: item 999 not found
```

**Out of stock:**

```text
Purchase failed: item 2 out of stock
```

**Catalog unavailable:**

```text
Purchase failed: Catalog unavailable for item 2
```

**Database recording failure:**

```text
Order record failed after stock decrement for item 2
```

The database failure is logged with exception information.

---

## 2. Retrieve Order History

### Endpoint

`GET /orders`

### Purpose

Retrieve all locally recorded purchases from the selected Order replica's persistent SQLite database.

### Request Body

No request body is required.

### Example Request

```http
GET /orders
```

PowerShell command:

```powershell
curl.exe -i http://localhost:5002/orders
```

### Successful Response

**Status:** `200 OK`

Example response from a previous execution:

```json
[
  {
    "created_at": "2026-11-06T19:02:36.594918+00:00",
    "id": 1,
    "item_id": 2,
    "title": "RPCs for Noobs"
  },
  {
    "created_at": "2026-11-06T19:38:02.538325+00:00",
    "id": 2,
    "item_id": 2,
    "title": "RPCs for Noobs"
  }
]
```

If no orders have been recorded, the endpoint returns an empty JSON array:

```json
[]
```

### Database Error

If SQLite cannot retrieve the order history:

**Status:** `500 Internal Server Error`

```json
{
  "error": "Order log unavailable"
}
```

### Status Codes

| Status Code                 | Meaning                              |
| --------------------------- | ------------------------------------ |
| `200 OK`                    | Order history successfully retrieved |
| `500 Internal Server Error` | Failed to read the order database    |

### Logging

The route explicitly logs failures to read the order history:

```text
Failed to read order log
```

Successful `GET /orders` requests do not have a dedicated application log message in this route. They may still appear in Flask's HTTP access logs.

---

## 3. Data Persistence

The Order Service uses SQLite to store purchase records.

The database path is configured using the `ORDER_DB_PATH` environment variable.

When deployed using a persistent Docker volume, order records can survive container recreation, provided the volume is preserved.

---

## 4. Concurrency and Consistency

The primary Order replica uses a `threading.Lock` to serialize purchases and manual synchronization within its application process.

The Catalog Service independently performs atomic stock decrements to prevent negative inventory during concurrent requests.

**Known limitation:** The stock decrease and order insertion are not part of a distributed transaction. If order recording fails after stock has already decreased, the system may have inconsistent inventory and order records.

A possible future improvement is to implement a reservation mechanism, transactional outbox, or compensating transaction to improve cross-service consistency.

---

## 5. Service Configuration

| Environment Variable | Default Value           | Purpose                            |
| -------------------- | ----------------------- | ---------------------------------- |
| `CATALOG_URL`        | `http://localhost:5001` | Catalog Service base URL           |
| `ORDER_DB_PATH`      | `orders.db`             | SQLite order database path         |
| `ORDER_PORT`         | `5002`                  | Order Service listening port       |
| `CATALOG_TIMEOUT`    | `3`                     | Catalog request timeout in seconds |

Inside Docker Compose, the Catalog Service is addressed using its service name, such as `http://catalog-1:5001`.

---

## 6. Summary

The Order Service provides two public REST endpoints:

- `POST /purchase/<item_id>` — Purchases a book, decreases stock, and records the order.
- `GET /orders` — Returns the persisted purchase history.

The service includes error handling, logging, persistent order storage, and concurrency protection through coordination with the Catalog Service.

---

## 7. Lab 2 Replicated Architecture

The Order Service uses two permanent replicas following the
Remote-Write Primary-Backup replication protocol.

Both replicas execute the same application code and maintain
independent SQLite databases.

### Replica Configuration

| Replica | Role | Host Port | Internal URL |
| --- | --- | --- | --- |
| order-1 | Primary | 5002 | http://order-1:5002 |
| order-2 | Backup | 5004 | http://order-2:5002 |

The Frontend distributes purchase requests across the two Order
replicas using Round Robin load balancing.

The primary is responsible for executing all purchase operations.

The backup forwards purchase requests to the primary and maintains
a synchronized copy of the order database.

Both replicas can serve local order-history requests.

### Persistent Storage

| Replica | Docker Volume | Database Path |
| --- | --- | --- |
| order-1 | order-data | /data/orders.db |
| order-2 | order-backup-data | /data/orders.db |

The replicas do not share database files.

Order records are synchronized through HTTP REST requests.

### Public API Behavior

| Method | Endpoint | Primary | Backup |
| --- | --- | --- | --- |
| POST | `/purchase/<item_id>` | Execute purchase | Forward to primary |
| GET | `/orders` | Local read | Local read |

---

## 8. Purchase Forwarding

When a purchase request reaches the backup Order replica,
the backup forwards it to the primary using its configured
PEER_URL.

The backup does not independently decrease Catalog stock
or create a new order.

It returns the JSON response and HTTP status received from
the primary.

### Example

Send a purchase request directly to the backup:

```powershell
curl.exe -i -X POST http://localhost:5004/purchase/5
```

No request body is required.

If the purchase succeeds, the response has HTTP status 201
and contains the order created by the primary.

Illustrative response:

```json
{
  "message": "bought book How to finish Project 3 on time",
  "order": {
    "id": 15,
    "item_id": 5,
    "title": "How to finish Project 3 on time",
    "created_at": "2026-12-11T17:40:00+00:00"
  }
}
```

The ID and timestamp above are illustrative values.

### Forwarding Failure

If the primary cannot be reached, the backup returns HTTP 503.

```json
{
  "error": "purchase_forwarding_failed",
  "message": "Order primary is unavailable or purchase outcome is unknown."
}
```

Other forwarding failures include a missing primary URL or
an invalid JSON response from the primary.

The backup does not automatically retry purchases because
the primary may already have processed a timed-out request.

---

## 9. Coordinated Purchase Protocol

The primary serializes purchases using a centralized
threading.Lock.

When synchronous replication is enabled, a successful purchase
follows these steps:

1. Acquire the primary Order purchase lock.
2. Check whether Order replication recovery is required.
3. Request book information from the Catalog primary.
4. Verify that the requested book is available.
5. Request an atomic stock decrease of one copy.
6. Wait for successful completion of the Catalog operation.
7. Insert the order into the primary Order database.
8. Export the complete Order snapshot.
9. Send the snapshot to the Order backup.
10. Wait for the backup synchronization acknowledgment.
11. Release the purchase lock.
12. Return HTTP 201 with the recorded order.

### Mutual Exclusion

The primary uses the purchase_lock defined in
purchase_coordinator.py.

The same lock is shared by purchase operations and the
manual synchronization endpoint.

This prevents concurrent primary purchases and manual
synchronization from executing inside the same critical
section simultaneously.

The lock is local to the running primary application process.

Backup forwarding takes place before acquiring the primary
purchase lock.

### Catalog Communication

Both Order replicas are configured to communicate with
the Catalog primary:

```text
http://catalog-1:5001
```

The Order primary retrieves the book information and requests
a stock decrease through the Catalog REST API.

The Catalog independently protects inventory using its own
write lock and atomic conditional SQL update.

The Order availability check alone is not sufficient to
prevent overselling. The Catalog atomic decrement provides
the final stock availability protection.

### Cache Coordination During Purchases

The Order Service does not directly modify the Frontend cache.

Instead, the stock-decrease request triggers the Catalog
primary's server-push cache coordination protocol.

With cache invalidation enabled, the Catalog:

1. Invalidates and blocks the affected Frontend cache entry.
2. Decreases the stock in its primary database.
3. Synchronizes the Catalog backup.
4. Releases the blocked cache entry.
5. Returns the successful stock-decrease response.

The Order primary then records and replicates the purchase.

The cache entry is released after Catalog synchronization,
not after Order synchronization.

Consequently, the updated stock can become visible before
the entire purchase operation finishes.

The next successful Frontend lookup retrieves the updated
stock and may store it in the cache.

---

## 10. Synchronous Order Replication

The primary sends a complete snapshot of its Order database
after recording a successful purchase.

Each snapshot preserves the original:

- Order ID.
- Purchased item ID.
- Book title.
- UTC creation timestamp.

The backup replaces its existing order records using a
SQLite transaction.

Order IDs and timestamps are preserved rather than generated
again at the backup.

### Order Database Schema

```sql
CREATE TABLE IF NOT EXISTS orders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL,
    title      TEXT    NOT NULL,
    created_at TEXT    NOT NULL
);
```

The primary generates order IDs using SQLite AUTOINCREMENT.

The Order model generates a UTC timestamp when a creation
timestamp is not supplied.

Order history and snapshots are returned in ascending
order ID.

### Replication Acknowledgment

The primary validates:

- HTTP status 200.
- A valid JSON object.
- The status value "synchronized".
- An order_count equal to the number of transmitted records.

A successful acknowledgment is required before the primary
returns HTTP 201 when synchronous replication is enabled.

---

## 11. Internal REST APIs

The following endpoints support synchronization between
Order replicas and administrative recovery.

| Method | Endpoint | Allowed Role |
| --- | --- | --- |
| GET | `/internal/snapshot` | Primary |
| POST | `/internal/snapshot` | Backup |
| POST | `/internal/sync` | Primary |

### Export Order Snapshot

**Endpoint:** `GET /internal/snapshot`

**Allowed role:** Primary only.

**Successful status:** HTTP 200.

Example request:

```powershell
curl.exe http://localhost:5002/internal/snapshot
```

Illustrative response:

```json
{
  "orders": [
    {
      "id": 1,
      "item_id": 2,
      "title": "RPCs for Noobs",
      "created_at": "2026-11-06T19:02:36.594918+00:00"
    }
  ]
}
```

The actual response contains every order stored in the
primary database.

If no orders exist, the orders array is empty.

Calling this endpoint on the backup returns HTTP 403.

```json
{
  "error": "not_primary"
}
```

The snapshot export route does not explicitly catch database
exceptions. An unexpected database failure may produce
Flask's default HTTP 500 response.

### Apply Order Snapshot

**Endpoint:** `POST /internal/snapshot`

**Allowed role:** Backup only.

**Content type:** application/json.

The request must contain an orders array.

Each order record contains:

| Field | Type | Description |
| --- | --- | --- |
| id | Integer | Original primary order ID |
| item_id | Integer | Purchased book ID |
| title | String | Purchased book title |
| created_at | String | Original creation timestamp |

The backup replaces its existing order records inside a
single SQLite transaction.

Illustrative successful response:

```json
{
  "status": "synchronized",
  "order_count": 21
}
```

The order_count depends on the transmitted snapshot.

| HTTP Status | Error | Meaning |
| --- | --- | --- |
| 200 | None | Snapshot applied successfully |
| 400 | invalid_snapshot | Invalid payload or rejected records |
| 403 | not_backup | Request sent to a non-backup replica |
| 500 | database_error | Database operation failed |

This endpoint replaces the complete backup order history.

An incomplete snapshot must not be submitted during normal
operation.

### Synchronize Order Backup

**Endpoint:** `POST /internal/sync`

**Allowed role:** Primary only.

No request body is required.

Example:

```powershell
curl.exe -i -X POST http://localhost:5002/internal/sync
```

Illustrative successful response:

```json
{
  "status": "synchronized",
  "order_count": 21,
  "peer": "http://order-2:5002"
}
```

The primary acquires the purchase lock, exports its current
Order database and sends the snapshot to the backup.

The replication failure flag is cleared only after successful
synchronization.

| HTTP Status | Error | Meaning |
| --- | --- | --- |
| 200 | None | Synchronization completed |
| 403 | not_primary | Request sent to the backup |
| 503 | replication_failed | Backup synchronization failed |

---

## 12. Additional Purchase Error Responses

The following responses extend the public purchase API
documented in Section 1.

### Purchase Forwarding Failed

**Status:** HTTP 503.

```json
{
  "error": "purchase_forwarding_failed",
  "message": "Order primary is unavailable or purchase outcome is unknown."
}
```

The purchase outcome may be uncertain.

### Order Replication Failed

**Status:** HTTP 503.

```json
{
  "error": "replication_failed",
  "message": "Purchase recorded at primary, but backup synchronization was not confirmed."
}
```

This response occurs after the local order has been recorded
but synchronization has not been confirmed.

The Catalog stock may already have decreased.

The local order is not automatically rolled back.

### Recovery Required

**Status:** HTTP 503.

```json
{
  "error": "recovery_required",
  "message": "Order replicas must be synchronized before accepting new purchases."
}
```

New purchases are blocked when synchronous replication
is enabled and the replication failure flag is set.

The recovery check occurs before contacting the Catalog.

### Complete Purchase Status Summary

| HTTP Status | Meaning |
| --- | --- |
| 201 | Purchase recorded and required replication completed |
| 404 | Book not found |
| 409 | Insufficient stock |
| 500 | Local order recording failed |
| 503 | Catalog unavailable, forwarding failed, replication failed, or recovery required |

HTTP 503 does not guarantee that the purchase had no effect.

Clients must inspect inventory and order history before
retrying an operation with an uncertain outcome.

---

## 13. Lab 2 Configuration Reference

The following table distinguishes standalone application
defaults from the integrated Docker Compose configuration.

| Variable | Application Default | Integrated Value |
| --- | --- | --- |
| CATALOG_URL | http://localhost:5001 | http://catalog-1:5001 |
| ORDER_DB_PATH | orders.db | /data/orders.db |
| ORDER_PORT | 5002 | 5002 |
| CATALOG_TIMEOUT | 3 | 15 |
| REPLICA_ID | order-1 | order-1 or order-2 |
| REPLICA_ROLE | primary | primary or backup |
| PEER_URL | Empty string | Other Order replica URL |
| REPLICATION_TIMEOUT | 3 | 3 |
| PURCHASE_FORWARD_TIMEOUT | 15 | 45 |
| SYNCHRONOUS_REPLICATION | false | true |

All timeout values are expressed in seconds.

The primary peer URL is:

```text
http://order-2:5002
```

The backup peer URL is:

```text
http://order-1:5002
```

The larger integrated purchase-forwarding timeout allows
time for the primary to communicate with the Catalog and
synchronize its Order backup.

These timeout values do not guarantee a successful response
under every possible failure or workload.

---

## 14. Failure Handling and Recovery

### Order Backup Failure

If the backup becomes unavailable after the primary records
a purchase:

1. The primary detects a replication failure.
2. The replication failure flag is set.
3. The primary returns HTTP 503.
4. The locally recorded order remains in the database.
5. Subsequent purchases are blocked until recovery.

The Catalog stock may already have decreased successfully.

After restoring the backup, synchronize it from the primary:

```powershell
docker compose start order-2

curl.exe -i -X POST http://localhost:5002/internal/sync
```

The primary sends its complete Order snapshot.

After receiving a valid acknowledgment, it clears the
replication failure flag and accepts new purchases.

### Order Primary Failure

The backup cannot independently execute purchases when
the primary is unavailable.

It returns a forwarding error if communication fails.

Local order-history reads may remain available, but they
may contain outdated records.

Automatic primary election and automatic failover are
not implemented.

### Catalog Failure

If the Catalog client reports an availability failure,
the Order Service returns HTTP 503.

The Order Service does not continue to local order insertion
when the Catalog operation raises CatalogUnavailable.

However, the Catalog may have already committed a stock
decrease before returning an error or losing its response.

Catalog recovery and Order recovery are separate operations.

### Order Database Failure

If the stock decrease succeeds but local order insertion
fails, the Order Service returns HTTP 500.

The stock decrease is not automatically reversed.

The two services do not participate in a distributed
atomic transaction.

---

## 15. Logging and Monitoring

The Order Service records:

- Purchase forwarding.
- Purchase lock acquisition and release.
- Order replication attempts.
- Backup synchronization acknowledgments.
- Successful purchase confirmations.
- Database recording failures.
- Replication and recovery failures.

Representative successful purchase log messages:

```text
Purchase lock acquired for item 5
Replicating 15 orders to backup
Order backup acknowledged synchronization
bought book How to finish Project 3 on time
Purchase lock releasing for item 5
```

Representative backup log messages:

```text
Forwarding purchase of item 5 to primary
Backup synchronized: 15 orders
```

The order count varies with the current database contents.

Inspect the Order service logs:

```powershell
docker compose logs --tail=100 order-1 order-2
```

---

## 16. Automated and Integration Testing

The verified Lab 2 Order implementation has 90 passing
automated tests.

The tests cover:

- Public purchase API behavior.
- Order-history retrieval.
- Persistent order storage.
- Catalog communication.
- Error handling.
- Snapshot export and application.
- REST replication clients.
- Purchase forwarding.
- Synchronous purchase replication.
- Mutual exclusion.
- Replication failure and recovery.

Run the Order test suite:

```powershell
Push-Location services/order
python -m pytest -q
Pop-Location
```

### Concurrent Purchase Experiment

Ten concurrent purchase requests were submitted across
both Order replicas.

The initial stock of book 7 was four copies.

| Metric | Observed Result |
| --- | ---: |
| Concurrent purchase requests | 10 |
| Successful purchases (HTTP 201) | 4 |
| Rejected purchases (HTTP 409) | 6 |
| Initial stock | 4 |
| Final Catalog primary stock | 0 |
| Final Catalog backup stock | 0 |
| Initial order count | 15 |
| Final Order primary count | 19 |
| Final Order backup count | 19 |
| Complete Order history equality | True |

The experiment demonstrated that the tested concurrent
purchase requests did not oversell the available stock.

Exactly four new orders were recorded and replicated.

Run the concurrent purchase experiment:

```powershell
python scripts/test_concurrent_purchases.py
```

The script requires book 7 to have exactly four copies
before execution.

This experiment modifies inventory and order history.
It should be performed using controlled test data.

### Backup Failure and Recovery Experiment

The Order backup was stopped during an integrated
failure-recovery experiment.

| Stage | Observed Result |
| --- | --- |
| Initial primary and backup order count | 19 |
| Purchase while backup unavailable | HTTP 503 |
| Primary order count after failed replication | 20 |
| Backup order count before recovery | 19 |
| Subsequent purchase attempt | HTTP 503 |
| Manual synchronization | HTTP 200 |
| Order count after synchronization | 20 on both replicas |
| Purchase after recovery | HTTP 201 |
| Final order count | 21 on both replicas |
| Final Order history equality | True |
| Final Catalog equality | True |

The experiment confirmed that new purchases were blocked
after replication failure and resumed after successful
manual synchronization.

It also demonstrated that an HTTP 503 purchase response
can occur after a local order has already been recorded.

---

## 17. Design Trade-offs and Known Limitations

Full snapshot replication simplifies synchronization and
verification for the small educational bookstore.

However, the Order database grows as purchases are recorded.

Sending the entire order history after each purchase
increases communication and database replacement costs.

The centralized purchase lock simplifies write ordering
but limits purchase throughput.

Round Robin distributes incoming requests, but all purchases
still execute at the primary. It does not distribute
independent write execution across the Order replicas.

Synchronous replication adds network communication and
acknowledgment latency to successful purchases.

The Order replication failure flag is stored in memory
and is not durable across application restarts.

Direct order-history reads may observe temporary replica
differences during replication or failure.

The system does not implement automatic failover,
distributed atomic transactions, automatic rollback,
or exactly-once purchase execution.

The internal synchronization endpoints are intended for
trusted services and are not protected by authentication.

The protocol does not implement snapshot versioning to
reject delayed or outdated snapshot requests.

Initial synchronization should be performed before
serving normal Frontend traffic.

The implementation demonstrates Remote-Write Primary-Backup
replication, centralized mutual exclusion, REST-based
communication, and synchronous replica coordination.
