# Catalog Service REST API - Lab 2

This document describes the REST API endpoints provided by the Catalog
service. Each endpoint is documented with its purpose, request format,
response format, status codes, and example usage.

---

## Search Books by Topic

### Endpoint

`GET /search/<topic>`

### Purpose

Search the catalog for books belonging to a specific topic.

The topic search is case-insensitive. A successful request returns a JSON
array containing the item ID and title of each matching book.

### Path Parameter

- `topic` — The book topic to search for.

Spaces in the topic are URL-encoded when sent in an HTTP request.

Example:

`distributed systems` → `distributed%20systems`

### Example Request

`GET /search/distributed%20systems`

### Successful Response

**Status:** `200 OK`

```json
[
  {
    "id": 1,
    "title": "How to get a good grade in DOS in 40 minutes a day"
  },
  {
    "id": 2,
    "title": "RPCs for Noobs"
  },
  {
    "id": 5,
    "title": "How to finish Project 3 on time"
  }
]
```

---

## Get Book Information

### Endpoint

`GET /info/<item_id>`

### Purpose

Retrieve detailed catalog information for a specific book using its unique
item ID.

A successful request returns the book title, current available quantity,
and price.

### Path Parameter

- `item_id` — The integer identifier of the requested catalog item.

### Example Request

`GET /info/2`

### Successful Response

**Status:** `200 OK`

```json
{
  "title": "RPCs for Noobs",
  "quantity": 5,
  "price": 50.0
}
```

### Book Not Found

If the requested item ID does not exist in the catalog, the service returns
`404 Not Found`.

Example request:

`GET /info/999`

Response:

```json
{
  "error": "book_not_found",
  "message": "Book with item ID 999 was not found."
}
```

### Status Codes

| Status Code     | Meaning                                                                |
| --------------- | ---------------------------------------------------------------------- |
| `200 OK`        | The requested book was found and its catalog information was returned. |
| `404 Not Found` | No catalog book exists with the requested item ID.                     |

### Response Fields

| Field      | Type    | Description                         |
| ---------- | ------- | ----------------------------------- |
| `title`    | String  | Title of the requested book.        |
| `quantity` | Integer | Current number of available copies. |
| `price`    | Number  | Current price of the book.          |

### Error Response Fields

| Field     | Type   | Description                              |
| --------- | ------ | ---------------------------------------- |
| `error`   | String | Machine-readable error identifier.       |
| `message` | String | Human-readable description of the error. |

### Logging

The Catalog service records each book information request and whether the
requested item was found.

Successful request example:

```text
[CATALOG] Book info request received for item ID: 2
[CATALOG] Book info request completed for item ID 2: RPCs for Noobs
```

Missing book example:

```text
[CATALOG] Book info request received for item ID: 999
[CATALOG] Book info request failed: item ID 999 not found
```

---

## Update Book Price

### Endpoint

`PUT /update/price/<item_id>`

### Purpose

Update the price of a specific book in the Catalog service.

The new price is provided as JSON in the request body and is stored
persistently in the SQLite catalog database.

### Path Parameter

- `item_id` — The integer identifier of the book whose price will be updated.

### Request Body

The request body must contain a non-negative numeric `price` value.

Example:

```json
{
  "price": 55.0
}
```

### Example Request

`PUT /update/price/2`

Request body:

```json
{
  "price": 55.0
}
```

### Successful Response

**Status:** `200 OK`

```json
{
  "title": "RPCs for Noobs",
  "quantity": 5,
  "price": 55.0
}
```

The returned object represents the current catalog information after the
price update has been persisted.

### Book Not Found

If the requested item ID does not exist, the service returns
`404 Not Found`.

```json
{
  "error": "book_not_found",
  "message": "Book with item ID 999 was not found."
}
```

### Missing Price

If the request body does not contain a `price` field, the service returns
`400 Bad Request`.

```json
{
  "error": "invalid_request",
  "message": "Request body must contain a price."
}
```

### Invalid Price

The price must be a non-negative number. Negative or non-numeric values
are rejected with `400 Bad Request`.

```json
{
  "error": "invalid_price",
  "message": "Price must be a non-negative number."
}
```

### Status Codes

| Status Code       | Meaning                                            |
| ----------------- | -------------------------------------------------- |
| `200 OK`          | The book price was successfully updated.           |
| `400 Bad Request` | The price is missing or invalid.                   |
| `404 Not Found`   | No catalog book exists with the requested item ID. |

### Logging

The Catalog service records price update requests and successful changes.

Example:

```text
[CATALOG] Price update request received for item ID: 2
[CATALOG] Price updated for item ID 2: 50.00 -> 55.00
```

Invalid and missing-item update attempts are also recorded as warning
messages.

---

## Increase Book Stock

### Endpoint

`PUT /update/stock/increase/<item_id>`

### Purpose

Increase the available stock quantity of a specific book in the Catalog
service.

The number of additional copies is provided as JSON in the request body.
The updated quantity is stored persistently in the SQLite catalog database.

### Path Parameter

- `item_id` — The integer identifier of the book whose stock will be increased.

### Request Body

The request body must contain a positive integer `amount` value.

Example:

```json
{
  "amount": 3
}
```

### Example Request

`PUT /update/stock/increase/2`

Request body:

```json
{
  "amount": 3
}
```

### Successful Response

**Status:** `200 OK`

For example, if the current quantity is `5`, increasing the stock by `3`
returns:

```json
{
  "title": "RPCs for Noobs",
  "quantity": 8,
  "price": 50.0
}
```

The returned object represents the current catalog information after the
stock increase has been persisted.

### Book Not Found

If the requested item ID does not exist, the service returns
`404 Not Found`.

```json
{
  "error": "book_not_found",
  "message": "Book with item ID 999 was not found."
}
```

### Missing Amount

If the request body does not contain an `amount` field, the service returns
`400 Bad Request`.

```json
{
  "error": "invalid_request",
  "message": "Request body must contain an amount."
}
```

### Invalid Amount

The amount must be a positive integer. Zero, negative, decimal, and
non-integer values are rejected with `400 Bad Request`.

```json
{
  "error": "invalid_amount",
  "message": "Amount must be a positive integer."
}
```

### Status Codes

| Status Code       | Meaning                                            |
| ----------------- | -------------------------------------------------- |
| `200 OK`          | The book stock was successfully increased.         |
| `400 Bad Request` | The amount is missing or invalid.                  |
| `404 Not Found`   | No catalog book exists with the requested item ID. |

### Logging

The Catalog service records stock increase requests and successful quantity
changes.

Example:

```text
[CATALOG] Stock increase request received for item ID: 2
[CATALOG] Stock increased for item ID 2: 5 -> 8
```

Invalid and missing-item update attempts are also recorded as warning
messages.

---

## Decrease Book Stock

### Endpoint

`PUT /update/stock/decrease/<item_id>`

### Purpose

Decrease the available stock quantity of a specific book in the Catalog
service.

The number of copies to remove is provided as JSON in the request body.
The Catalog service performs the stock availability check and quantity
decrease atomically to prevent the stored quantity from becoming negative.

### Path Parameter

- `item_id` — The integer identifier of the book whose stock will be decreased.

### Request Body

The request body must contain a positive integer `amount` value.

Example:

```json
{
  "amount": 1
}
```

### Example Request

`PUT /update/stock/decrease/2`

Request body:

```json
{
  "amount": 1
}
```

### Successful Response

**Status:** `200 OK`

For example, if the current quantity is `5`, decreasing the stock by `1`
returns:

```json
{
  "title": "RPCs for Noobs",
  "quantity": 4,
  "price": 50.0
}
```

The returned object represents the current catalog information after the
stock decrease has been persisted.

### Book Not Found

If the requested item ID does not exist, the service returns
`404 Not Found`.

```json
{
  "error": "book_not_found",
  "message": "Book with item ID 999 was not found."
}
```

### Missing Amount

If the request body does not contain an `amount` field, the service returns
`400 Bad Request`.

```json
{
  "error": "invalid_request",
  "message": "Request body must contain an amount."
}
```

### Invalid Amount

The amount must be a positive integer. Zero, negative, decimal, and
non-integer values are rejected with `400 Bad Request`.

```json
{
  "error": "invalid_amount",
  "message": "Amount must be a positive integer."
}
```

### Insufficient Stock

If the requested decrease exceeds the currently available quantity, the
service returns `409 Conflict`.

```json
{
  "error": "insufficient_stock",
  "message": "Insufficient stock for item ID 2."
}
```

The failed operation does not modify the stored quantity.

### Status Codes

| Status Code       | Meaning                                            |
| ----------------- | -------------------------------------------------- |
| `200 OK`          | The book stock was successfully decreased.         |
| `400 Bad Request` | The amount is missing or invalid.                  |
| `404 Not Found`   | No catalog book exists with the requested item ID. |
| `409 Conflict`    | The requested amount exceeds the available stock.  |

### Concurrency and Stock Safety

The Catalog repository performs the stock availability check and quantity
decrease in a single atomic SQL update. This prevents concurrent requests
from reducing the quantity below zero or overselling the available stock.

### Logging

The Catalog service records stock decrease requests, successful quantity
changes, and rejected operations.

Example successful update:

```text
[CATALOG] Stock decrease request received for item ID: 2
[CATALOG] Stock decreased for item ID 2: 5 -> 4
```

Insufficient-stock attempts are recorded as warning messages and do not
modify the stored quantity.

---

## Lab 2 Replicated Architecture

The Catalog service uses two permanent replicas following the
Remote-Write Primary-Backup replication protocol.

Both replicas execute the same Catalog application code but maintain
independent SQLite databases and persistent Docker volumes.

### Replica Configuration

| Replica | Role | Host Port | Internal URL |
| --- | --- | --- | --- |
| catalog-1 | Primary | 5001 | http://catalog-1:5001 |
| catalog-2 | Backup | 5003 | http://catalog-2:5001 |

The primary is responsible for coordinating all Catalog write operations.

Both replicas can independently serve search and book information
requests from their local databases.

The Frontend distributes Catalog read requests using Round Robin
load balancing. Write requests received by the backup are forwarded
to the primary.

### Persistent Storage

| Replica | Docker Volume |
| --- | --- |
| catalog-1 | catalog-data |
| catalog-2 | catalog-backup-data |

Each replica stores its database at `/app/data/catalog.db` inside
its own container.

The database files are not shared between replicas. Synchronization
is performed through HTTP REST requests.

---

## Initial Catalog Data

The Catalog contains seven predefined books.

| ID | Title | Topic | Initial Quantity | Initial Price |
| --- | --- | --- | ---: | ---: |
| 1 | How to get a good grade in DOS in 40 minutes a day | distributed systems | 10 | 50.0 |
| 2 | RPCs for Noobs | distributed systems | 5 | 50.0 |
| 3 | Xen and the Art of Surviving Undergraduate School | undergraduate school | 8 | 40.0 |
| 4 | Cooking for the Impatient Undergrad | undergraduate school | 6 | 30.0 |
| 5 | How to finish Project 3 on time | distributed systems | 10 | 45.0 |
| 6 | Why theory classes are so hard. | undergraduate school | 8 | 35.0 |
| 7 | Spring in the Pioneer Valley | undergraduate school | 12 | 25.0 |

Books 5, 6, and 7 were introduced in Lab 2.

Database initialization inserts missing seed books without overwriting
existing records. Previously updated prices and stock quantities are
preserved across container restarts.

The quantities and prices shown above are initial values, not
guaranteed runtime values.

The public API response examples throughout this document illustrate
request and response formats using example inventory values.

---

## Public REST API Summary

| Method | Endpoint | Primary | Backup |
| --- | --- | --- | --- |
| GET | `/search/<topic>` | Local read | Local read |
| GET | `/info/<item_id>` | Local read | Local read |
| PUT | `/update/price/<item_id>` | Coordinated write | Forward |
| PUT | `/update/stock/increase/<item_id>` | Coordinated write | Forward |
| PUT | `/update/stock/decrease/<item_id>` | Coordinated write | Forward |

Search requests perform case-insensitive topic matching and return
results ordered by item ID.

A search with no matching books returns HTTP 200 with an empty
JSON array.

Direct Catalog reads do not use the Frontend cache.

Boolean values are rejected when validating prices and stock amounts.

All write requests should use the `application/json` content type.

---

## Write Forwarding

When a write request reaches the backup, the backup forwards the
HTTP PUT request to the primary using the configured peer URL.

The original request path and JSON data are forwarded.

The backup returns the JSON response and HTTP status received from
the primary.

### Example

A stock increase sent to the backup:

```powershell
$body = @{amount=2} | ConvertTo-Json -Compress

Invoke-RestMethod `
    -Method Put `
    -Uri "http://localhost:5003/update/stock/increase/5" `
    -ContentType "application/json" `
    -Body $body
```

The backup forwards the operation to catalog-1.

The primary executes the write, synchronizes the backup, coordinates
cache invalidation and returns the result.

The backup does not independently execute the original stock update.

### Forwarding Failure

If the primary cannot be reached, or its response cannot be
interpreted, the backup returns HTTP 503.

Example:

```json
{
  "error": "write_forwarding_failed",
  "message": "Primary replica is unavailable or the write outcome is unknown"
}
```

Forwarded writes are not automatically retried because a timeout
does not necessarily mean that the primary failed to apply the write.

---

## Coordinated Write Protocol

All three public Catalog write endpoints use the coordinated_write
decorator.

When synchronous replication and cache invalidation are enabled,
a successful write follows this sequence:

1. Acquire the primary Catalog write lock.
2. Check whether recovery is required.
3. Send a cache invalidation request to the Frontend.
4. Wait for the invalidation acknowledgment.
5. Execute the local database write.
6. Export the updated Catalog snapshot.
7. Send the snapshot to the backup replica.
8. Wait for the backup acknowledgment.
9. Release the blocked Frontend cache entry.
10. Wait for the cache release acknowledgment.
11. Release the write lock.
12. Return the successful HTTP response.

### Mutual Exclusion

The primary uses a Python threading.Lock to serialize coordinated
Catalog writes.

Only one coordinated Catalog write executes inside the primary
critical section at a time.

Manual synchronization through `/internal/sync` also uses this lock.

The lock is centralized at the designated primary and is local
to the running primary application process.

### Synchronous Replication

The primary sends a full Catalog snapshot after a successful
database update.

The backup replaces its local Catalog records inside a SQLite
transaction.

The primary waits for confirmation before returning HTTP 200.

This provides synchronized replica state after successfully
completed writes under normal operation.

### Atomic Stock Decrease

The stock availability check and decrement are performed in one
SQL statement:

```sql
UPDATE books
SET quantity = quantity - ?
WHERE id = ?
  AND quantity >= ?;
```

If the available stock is insufficient, the update affects no rows
and the service returns HTTP 409.

This prevents concurrent stock-decrement operations from producing
negative inventory.

---

## Server-Push Cache Coordination

The Catalog primary communicates directly with the Frontend
through internal REST endpoints.

| Method | Frontend Endpoint | Purpose |
| --- | --- | --- |
| POST | `/internal/cache/invalidate` | Remove and block a cached book |
| POST | `/internal/cache/release` | Allow fresh lookups |

Both requests contain the affected book ID.

```json
{
  "book_id": 5
}
```

### Invalidation Acknowledgment

```json
{
  "status": "invalidated",
  "book_id": 5
}
```

### Release Acknowledgment

```json
{
  "status": "released",
  "book_id": 5
}
```

The Catalog validates the HTTP status, acknowledgment status,
and returned book ID.

The cache entry is invalidated before the database write.

During the update, the affected Frontend book lookup is blocked.

After successful synchronization, the entry is released so the
next lookup can retrieve updated information from a Catalog replica.

The Catalog also releases the entry after a rejected client request
that did not modify the database.

If replication fails after a local write, the affected cache entry
remains blocked until recovery succeeds.

The Catalog tracks pending cache entries in application memory.

---

## Internal REST APIs

Internal endpoints support replica synchronization and recovery.

These endpoints are intended for communication between trusted
services and manual administrative testing.

They are not ordinary bookstore client endpoints.

### Export Catalog Snapshot

**Endpoint:** `GET /internal/snapshot`

**Allowed role:** Primary only.

Returns the complete Catalog, including item IDs, titles, topics,
quantities and prices.

**Successful status:** HTTP 200.

Illustrative response structure:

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

The example shows one record for readability. The actual response
contains all records in the primary database.

Example request:

```powershell
curl.exe http://localhost:5001/internal/snapshot
```

Calling this endpoint on the backup returns HTTP 403:

```json
{
  "error": "not_primary"
}
```

### Apply Catalog Snapshot

**Endpoint:** `POST /internal/snapshot`

**Allowed role:** Backup only.

Accepts a JSON object containing a `books` array.

Each record contains:

| Field | Type |
| --- | --- |
| id | Integer |
| title | String |
| topic | String |
| quantity | Integer |
| price | Number |

The backup replaces its existing records with the received snapshot
inside a SQLite transaction.

Successful response:

```json
{
  "status": "synchronized",
  "book_count": 7
}
```

| Status | Error | Meaning |
| --- | --- | --- |
| 200 | None | Snapshot applied successfully |
| 400 | invalid_snapshot | Invalid payload or rejected records |
| 403 | not_backup | Request sent to a non-backup replica |
| 500 | database_error | Database operation failed |

The primary normally invokes this endpoint automatically.

A partial snapshot must not be submitted during normal operation,
because the endpoint replaces the entire backup Catalog.

### Synchronize Backup Replica

**Endpoint:** `POST /internal/sync`

**Allowed role:** Primary only.

No request body is required.

Example:

```powershell
curl.exe -i -X POST http://localhost:5001/internal/sync
```

Successful response:

```json
{
  "status": "synchronized",
  "book_count": 7,
  "peer": "http://catalog-2:5001"
}
```

The primary acquires the write lock, exports its current database,
synchronizes the backup, and releases pending cache entries.

The recovery-required flag is cleared only after synchronization
and pending cache recovery both succeed.

| Status | Error | Meaning |
| --- | --- | --- |
| 200 | None | Synchronization and recovery completed |
| 403 | not_primary | Request sent to the backup |
| 503 | replication_failed | Backup synchronization failed |
| 503 | cache_release_failed | Pending cache recovery failed |

---

## Additional Write Error Responses

The following errors supplement the public API status codes
documented earlier.

| HTTP Status | Error | Meaning |
| --- | --- | --- |
| 503 | write_forwarding_failed | Backup could not complete forwarding |
| 503 | cache_invalidation_failed | Invalidation was not confirmed |
| 503 | replication_failed | Local write applied but backup synchronization was not confirmed |
| 503 | cache_release_failed | Cache release was not confirmed |
| 503 | replication_recovery_required | New writes are blocked until recovery |
| 500 | missing_book_id | Internal coordination error |

A successful HTTP 200 write response in the integrated configuration
indicates that the local write, backup synchronization, and required
cache coordination completed successfully.

HTTP 503 does not always mean that the database remained unchanged.

For example, the primary may commit a stock update before discovering
that the backup is unavailable.

Clients must inspect the current state and complete recovery before
retrying an operation whose outcome is uncertain.

---

## Configuration Reference

| Variable | Integrated Value | Purpose |
| --- | --- | --- |
| DATABASE_PATH | /app/data/catalog.db | SQLite database path |
| PORT | 5001 | Internal HTTP port |
| LOG_LEVEL | INFO | Logging verbosity |
| REPLICA_ID | catalog-1 or catalog-2 | Replica identifier |
| REPLICA_ROLE | primary or backup | Replica responsibility |
| PEER_URL | Other Catalog replica URL | Replication or forwarding target |
| FRONTEND_URL | http://frontend:5000 | Cache coordination target |
| REPLICATION_TIMEOUT | 3 | Snapshot request timeout in seconds |
| WRITE_FORWARD_TIMEOUT | 15 | Forwarded write timeout in seconds |
| SYNCHRONOUS_REPLICATION | true | Enable synchronous replication |
| CACHE_INVALIDATION_ENABLED | true | Enable server-push coordination |
| CACHE_TIMEOUT | 3 | Cache request timeout in seconds |

The standalone application configuration defaults synchronous
replication and cache invalidation to false.

Docker Compose enables these features for the integrated system.

Cache invalidation can be disabled for controlled performance
experiments. The Frontend cache must also be disabled in the
corresponding no-cache experiment.

---

## Failure Handling and Recovery

### Backup Failure

If the backup becomes unavailable after a local write:

- The primary returns HTTP 503.
- The local write may remain committed.
- The affected Frontend cache entry remains blocked when cache
  coordination is enabled.
- Subsequent coordinated writes are rejected until recovery.

After restoring the backup, the administrator invokes:

```powershell
docker compose start catalog-2

curl.exe -i -X POST http://localhost:5001/internal/sync
```

The primary synchronizes the backup and releases pending cache
entries before accepting new writes.

### Primary Failure

The backup cannot independently accept writes when the primary
is unavailable.

Direct backup reads may remain available, but their data may be
outdated if synchronization was interrupted.

Automatic primary election and automatic failover are not implemented.

### Cache Coordination Failure

If invalidation fails before the local write, the write is not
executed and recovery is required.

If cache release fails after the local write, the write may already
be committed and replicated.

The primary tracks the pending entry and blocks subsequent writes
until the recovery procedure succeeds.

---

## Logging and Performance Metrics

Catalog operations use the configured catalog logger.

The service records:

- Search and book information requests.
- Write forwarding.
- Write lock acquisition and release.
- Database updates.
- Snapshot synchronization.
- Backup acknowledgments.
- Cache coordination latency.
- Failure and recovery events.

### Verified Execution Example

The following messages were collected during an actual integrated
stock update for book 5:

```text
[CATALOG] Catalog write lock acquired
[CATALOG] CACHE_METRIC operation=invalidate book_id=5 latency_ms=5.2962
[CATALOG] Stock increase request received for item ID: 5
[CATALOG] Stock increased for item ID 5: 10 -> 11
[CATALOG] Backup acknowledged write
[CATALOG] CACHE_METRIC operation=release book_id=5 latency_ms=3.9381
[CATALOG] Catalog write lock releasing
```

| Metric | Observed Value |
| --- | ---: |
| Invalidation request latency | 5.2962 ms |
| Release request latency | 3.9381 ms |
| Combined cache coordination request latency | 9.2343 ms |

These values represent one observed operation, not average
benchmark results or total write latency.

The complete performance evaluation is documented separately.

To inspect cache metrics:

```powershell
docker compose logs catalog-1 | Select-String "CACHE_METRIC"
```

---

## Automated and Integration Testing

The Catalog service has 125 passing automated tests in the
verified Lab 2 implementation.

The tests cover:

- Database initialization and persistence.
- Public REST API behavior.
- Request validation.
- Atomic stock updates.
- Snapshot export and application.
- REST replication clients.
- Backup write forwarding.
- Synchronous write coordination.
- Cache invalidation and release.
- Failure detection and recovery.

Run the Catalog test suite:

```powershell
Push-Location services/catalog
python -m pytest -q
Pop-Location
```

### Concurrent Write Experiment

An integration experiment submitted ten concurrent stock-decrement
requests across both Catalog replicas.

The initial quantity was four copies.

| Result | Observed Value |
| --- | ---: |
| Concurrent requests | 10 |
| Successful requests (HTTP 200) | 4 |
| Rejected requests (HTTP 409) | 6 |
| Final primary quantity | 0 |
| Final backup quantity | 0 |
| Replica consistency | True |

The experiment verified that the tested concurrent requests did
not oversell the available inventory.

The concurrent write script requires book 2 to have exactly four
copies before execution.

```powershell
python scripts/test_concurrent_writes.py
```

This script modifies inventory and should be executed using
controlled test data.

---

## Design Trade-offs and Known Limitations

Full snapshot replication was selected because the Catalog
contains a small number of records and the approach is simple
to implement and verify.

Its communication cost increases as the database grows.

Synchronous replication and cache coordination increase write
latency because the primary waits for remote acknowledgments.

The centralized primary lock simplifies write ordering but
limits concurrent write throughput.

The system does not implement automatic failover, distributed
atomic transactions, automatic rollback of committed writes,
or exactly-once request execution.

Recovery flags and pending cache entries are maintained in
application memory and are not durable across process restarts.

Direct replica reads are not protected by the Frontend cache
blocking mechanism. Temporary replica differences may be
observable during an update or failure.

The internal snapshot endpoints are intended for trusted
administrative use and are not protected by authentication.

Manual synchronization should be performed before serving
Frontend traffic when initializing or repairing divergent
replicas. Existing cached data should be cleared when necessary.

The implementation is an educational distributed system
demonstrating primary-backup replication, centralized write
coordination, and server-push cache invalidation.
