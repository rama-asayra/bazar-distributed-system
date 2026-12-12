# Frontend Service REST API

> **Version note:** Sections 1-8 document the original Lab 1 implementation.
> Sections 9-21 describe the current Lab 2 implementation and supersede
> earlier descriptions wherever routing, caching, configuration, or
> logging behavior has changed.


This document describes the REST API endpoints provided by the Frontend Service in the Bazar.com distributed bookstore.

The Frontend Service acts as an API gateway. It receives HTTP requests from clients and communicates with the Catalog and Order microservices.

Each endpoint is documented with its purpose, request format, response format, HTTP status codes, error handling, and logging behavior.

---

## 1. Search Books by Topic

### Endpoint

`GET /search/<topic>`

### Purpose

Search for books belonging to a specified topic.

The Frontend forwards the request to the Catalog Service and returns the resulting list of books.

### Path Parameter

- `topic` — The topic to search for. Spaces must be URL-encoded.

### Example Request

```powershell
curl.exe -i "http://localhost:5000/search/distributed%20systems"
```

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
  }
]
```

If no books match the requested topic, the Catalog may return an empty list:

```json
[]
```

### Error Responses

**404 Not Found**

Returned when the Catalog client raises `BookNotFound`.

```json
{
  "error": "<error message from Catalog client>"
}
```

**503 Service Unavailable**

Returned when the Catalog client raises `CatalogUnavailable`.

```json
{
  "error": "<error message from Catalog client>"
}
```

### Logging

The route does not explicitly write application log messages. HTTP access logs and logging configured elsewhere in the application may record the request.

The Catalog Service also logs the corresponding search operation.

---

## 2. Retrieve Book Information

### Endpoint

`GET /info/<item_id>`

### Purpose

Retrieve the title, price, and available quantity of a specific book.

The Frontend forwards the request to the Catalog Service.

### Path Parameter

- `item_id` — Integer identifier of the requested book.

### Example Request

```powershell
curl.exe -i http://localhost:5000/info/2
```

### Successful Response

**Status:** `200 OK`

Example from a previous execution:

```json
{
  "price": 50.0,
  "quantity": 3,
  "title": "RPCs for Noobs"
}
```

The available quantity may change after purchases or stock updates.

### Error Responses

**404 Not Found**

Returned when the Catalog client raises `BookNotFound`.

Example observed response:

```json
{
  "error": "Book not found"
}
```

**503 Service Unavailable**

Returned when the Catalog client raises `CatalogUnavailable`.

The response contains the exception message in the `error` field.

### Logging

The Frontend route does not explicitly log this operation.

The Catalog Service logs book information requests, including successful lookups and missing items.

---

## 3. Purchase a Book

### Endpoint

`POST /purchase/<item_id>`

### Purpose

Purchase one copy of a specified book.

The Frontend forwards the request to the Order Service. The Order Service coordinates with the Catalog Service to check availability, decrease stock, and record the purchase.

### Path Parameter

- `item_id` — Integer identifier of the book being purchased.

### Request Body

No JSON request body is required.

### Example Request

```powershell
curl.exe -i -X POST http://localhost:5000/purchase/2
```

### Successful Response

**Status:** `201 Created`

Example from a previous execution:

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

Order identifiers and timestamps are generated during execution.

### Error Responses

**404 Not Found**

Returned when the Order client raises `BookNotFound`.

**409 Conflict**

Returned when the Order client raises `OutOfStock`.

**503 Service Unavailable**

Returned when the Order client raises `OrderUnavailable`.

All three responses use the following structure:

```json
{
  "error": "<error message from Order client>"
}
```

The exact error message depends on the corresponding client exception.

### Logging

The Frontend route does not explicitly log the purchase.

The Order Service logs successful purchases and purchase failures. The Catalog Service logs the related book lookup and stock decrease.

A successful purchase generates an Order Service log message such as:

```text
bought book RPCs for Noobs
```

---

## 4. Health Check

### Endpoint

`GET /health`

### Purpose

Verify that the Frontend Service is running and responding to HTTP requests.

This endpoint does not check the availability of the Catalog or Order services.

### Example Request

```powershell
curl.exe -i http://localhost:5000/health
```

### Successful Response

**Status:** `200 OK`

```json
{
  "service": "frontend",
  "status": "ok"
}
```

### Logging

The route does not explicitly generate application log messages. The request may appear in the HTTP access logs.

---

## 5. API Summary

| HTTP Method | Endpoint              | Description                 | Success Status |
| ----------- | --------------------- | --------------------------- | -------------- |
| GET         | `/search/<topic>`     | Search books by topic       | 200            |
| GET         | `/info/<item_id>`     | Retrieve book details       | 200            |
| POST        | `/purchase/<item_id>` | Purchase a book             | 201            |
| GET         | `/health`             | Check Frontend availability | 200            |

### Error Status Codes

| Status | Meaning                              |
| ------ | ------------------------------------ |
| 404    | Requested book not found             |
| 409    | Book out of stock                    |
| 503    | Required backend service unavailable |

---

## 6. Service Configuration

The Frontend Service uses environment variables to configure communication with backend services.

| Environment Variable | Default                 | Description                             |
| -------------------- | ----------------------- | --------------------------------------- |
| `CATALOG_URL`        | `http://localhost:5001` | Catalog Service address                 |
| `ORDER_URL`          | `http://localhost:5002` | Order Service address                   |
| `FRONTEND_PORT`      | `5000`                  | Frontend listening port                 |
| `REQUEST_TIMEOUT`    | `3`                     | Backend HTTP request timeout in seconds |

When running inside Docker Compose, service names are used for communication:

- Catalog: `http://catalog:5001`
- Order: `http://order:5002`

---

## 7. Request Flow

### Search and Book Information

Client → Frontend → Catalog → Frontend → Client

### Purchase

Client → Frontend → Order → Catalog → Order → Frontend → Client

The Order Service also stores successful purchases in its SQLite database.

---

## 8. Summary

The Frontend Service exposes four REST endpoints and provides a single client-facing entry point to the distributed bookstore.

It forwards search and book information requests to the Catalog Service and purchase requests to the Order Service.

The Frontend translates recognized backend client exceptions into appropriate HTTP status codes and JSON error responses.

---

## 9. Lab 2 Frontend Architecture

Lab 2 extends the Frontend Service to support replicated backend
services, Round Robin load balancing, in-memory caching, and
server-push cache invalidation.

The Frontend remains the single client-facing entry point.

The deployed system contains:

- One Frontend Service.
- Two Catalog replicas.
- Two Order replicas.
- Independent databases for each backend replica.

The Frontend communicates with the backend replicas using REST APIs.

```mermaid
flowchart TD
    Client --> Frontend
    Frontend --> Cache[In-Memory Book Cache]
    Frontend --> CLB[Catalog Round Robin]
    Frontend --> OLB[Order Round Robin]
    CLB --> C1[Catalog Primary]
    CLB --> C2[Catalog Backup]
    OLB --> O1[Order Primary]
    OLB --> O2[Order Backup]
    C1 -. Invalidate and Release .-> Frontend
```

## 10. Current API Summary

| Method | Endpoint | Purpose | Success |
|---|---|---|---|
| GET | `/search/<topic>` | Search books by topic | 200 |
| GET | `/info/<item_id>` | Retrieve book information | 200 |
| POST | `/purchase/<item_id>` | Purchase one book | 201 |
| GET | `/health` | Check Frontend availability | 200 |
| POST | `/internal/cache/invalidate` | Invalidate and block a cached book | 200 |
| POST | `/internal/cache/release` | Release a blocked book | 200 |

The first four endpoints are client-facing APIs.

The last two endpoints are intended for internal coordination
between the Catalog and Frontend services.

## 11. Search Books by Topic

### Endpoint

`GET /search/<topic>`

Search requests are forwarded to a Catalog replica selected using
Round Robin load balancing.

Search results are not cached.

### Example

```powershell
curl.exe -i "http://localhost:5000/search/distributed%20systems"
```

### Illustrative Response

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

### Response Status Codes

| Status | Meaning |
|---|---|
| 200 | Search completed successfully |
| 404 | Catalog returned a not-found response |
| 503 | Catalog communication or response failure |

An empty result list is returned with HTTP 200 when no books match.

### Logging

The Catalog HTTP client records the selected replica:

```text
Catalog search routed to http://catalog-1:5001
Catalog search routed to http://catalog-2:5001
```

These messages illustrate the routing behavior.

## 12. Retrieve Book Information

### Endpoint

`GET /info/<item_id>`

The Frontend retrieves the title, price, and available quantity
of the requested book.

Unlike Lab 1, successful lookup requests may be served directly
from the Frontend cache.

### Example

```powershell
curl.exe -i http://localhost:5000/info/5
```

### Illustrative Response

```json
{
  "title": "How to finish Project 3 on time",
  "price": 45.0,
  "quantity": 10
}
```

The price and quantity depend on the current database state.

### Cache Response Header

Successful lookup responses contain the `X-Cache` header.

| Header | Meaning |
|---|---|
| HIT | Response served from the Frontend cache |
| MISS | Response retrieved from a Catalog replica |
| DISABLED | Cache storage and retrieval are disabled |

The header is not guaranteed to be present on error responses.

### Cache HIT

When a valid cached entry exists, the Frontend returns it without
sending a request to either Catalog replica.

```text
HTTP/1.1 200 OK
X-Cache: HIT
```

### Cache MISS

When no valid cached entry exists, the Frontend selects a Catalog
replica, retrieves the book, validates the lookup version, and
stores the successful response if caching is enabled.

```text
HTTP/1.1 200 OK
X-Cache: MISS
```

### Cache Disabled

When caching is disabled, lookup requests are forwarded to the
Catalog replicas without storing their responses.

```text
HTTP/1.1 200 OK
X-Cache: DISABLED
```

### Update in Progress

If the requested book is blocked by an invalidation operation,
the Frontend rejects the lookup temporarily.

```json
{
  "error": "book_update_in_progress"
}
```

HTTP status: `503 Service Unavailable`.

The same response is returned if an invalidation occurs during
an outstanding backend lookup and its version is no longer valid.

### Response Status Codes

| Status | Meaning |
|---|---|
| 200 | Book information retrieved |
| 404 | Book not found |
| 503 | Backend failure or book update in progress |

Failed backend lookups are not cached.

## 13. Purchase a Book

### Endpoint

`POST /purchase/<item_id>`

Purchase requests are distributed between the Order replicas
using a separate Round Robin load balancer.

No request body is required.

### Example

```powershell
curl.exe -i -X POST http://localhost:5000/purchase/5
```

### Request Processing

1. The Frontend selects an Order replica.
2. A backup Order replica forwards the purchase to its primary.
3. The primary Order replica checks book availability.
4. The Catalog primary coordinates cache invalidation and stock
   modification.
5. The Catalog primary synchronizes its backup.
6. The Catalog primary releases the blocked cache entry.
7. The Order primary records the purchase and synchronizes its
   backup.
8. The successful purchase response is returned to the client.

This sequence describes a successful purchase when synchronous
replication and cache invalidation are enabled.

### Illustrative Successful Response

```json
{
  "message": "bought book How to finish Project 3 on time",
  "order": {
    "id": 21,
    "item_id": 5,
    "title": "How to finish Project 3 on time",
    "created_at": "<generated timestamp>"
  }
}
```

HTTP status: `201 Created`.

The example identifier and timestamp are illustrative.

### Response Status Codes

| Status | Meaning |
|---|---|
| 201 | Purchase completed successfully |
| 404 | Book not found |
| 409 | Book is out of stock |
| 503 | Order communication or processing failure |

The Frontend does not cache purchase responses.

It does not automatically retry a failed purchase.

A 503 response does not necessarily mean that no backend changes
occurred. A local write may have completed before replication
or communication failed.

## 14. Health Check

### Endpoint

`GET /health`

### Example

```powershell
curl.exe -i http://localhost:5000/health
```

### Response

```json
{
  "service": "frontend",
  "status": "ok"
}
```

HTTP status: `200 OK`.

This endpoint checks only the Frontend process.

It does not verify backend replica availability, synchronization,
or cache consistency.

## 15. Internal Cache Invalidation API

### Endpoint

`POST /internal/cache/invalidate`

The Catalog primary invokes this endpoint before modifying
book data when cache invalidation is enabled.

### Request Body

```json
{
  "book_id": 5
}
```

The identifier must be a positive integer.

Missing identifiers, non-integer values, Boolean values,
non-object JSON bodies, and invalid JSON are rejected.

### Processing

The Frontend:

1. Removes the cached entry for the specified book.
2. Marks the book as blocked.
3. Increments the local cache version.
4. Returns an acknowledgment.

These operations are protected by a thread lock.

### Successful Response

```json
{
  "status": "invalidated",
  "book_id": 5
}
```

HTTP status: `200 OK`.

The acknowledgment confirms that the local invalidation
operation has completed.

### Invalid Request

```json
{
  "error": "invalid_book_id"
}
```

HTTP status: `400 Bad Request`.

### Logging

```text
CACHE INVALIDATED: Book 5
```

## 16. Internal Cache Release API

### Endpoint

`POST /internal/cache/release`

The Catalog primary normally invokes this endpoint after
successful synchronization.

The endpoint is also used during coordinated recovery and
when an invalidated write is rejected without changing data.

### Request Body

```json
{
  "book_id": 5
}
```

### Processing

The Frontend removes any remaining cached entry for the book
and removes its blocked status.

The next successful lookup can retrieve the current book
information from a Catalog replica.

### Successful Response

```json
{
  "status": "released",
  "book_id": 5
}
```

HTTP status: `200 OK`.

### Invalid Request

```json
{
  "error": "invalid_book_id"
}
```

HTTP status: `400 Bad Request`.

### Logging

```text
CACHE RELEASED: Book 5
```

## 17. Round Robin Load Balancing

The Frontend maintains two independent Round Robin load balancers:

- Catalog load balancer.
- Order load balancer.

Each load balancer maintains a list of replica URLs and a
current index.

After selecting a replica, the index advances using modulo
arithmetic.

A thread lock protects replica selection from concurrent
modification.

### Catalog Routing

Search requests and backend book lookups share the same
Catalog load balancer.

Cache HIT requests do not advance the Catalog load balancer
because they do not contact the backend.

### Order Routing

Purchase requests use the independent Order load balancer.

For two replicas, successive selections alternate between
the primary and backup.

### Limitations

The load balancers do not perform health-aware routing,
automatic failover, or automatic request retries.

Round Robin distributes requests, but does not guarantee equal
processing load or equal response times.

## 18. Current Service Configuration

| Variable | Application Default | Docker Compose Value |
|---|---|---|
| `CATALOG_URL` | `http://localhost:5001` | `http://catalog-1:5001` |
| `ORDER_URL` | `http://localhost:5002` | `http://order-1:5002` |
| `CATALOG_URLS` | Value of `CATALOG_URL` | `http://catalog-1:5001,http://catalog-2:5001` |
| `ORDER_URLS` | Value of `ORDER_URL` | `http://order-1:5002,http://order-2:5002` |
| `CACHE_ENABLED` | `true` | `true`, configurable |
| `FRONTEND_PORT` | `5000` | `5000` |
| `REQUEST_TIMEOUT` | `3` seconds | `55` seconds |

The plural URL variables accept comma-separated replica URLs.

The singular variables provide backward-compatible defaults.

The Catalog services also use `CACHE_INVALIDATION_ENABLED`
to control server-push invalidation.

For the performance evaluation, caching and invalidation are
enabled together or disabled together.

Synchronous backend replication remains enabled in both modes.

### Host Port Mapping

| Service | Host Port | Container Port |
|---|---|---|
| Frontend | 5000 | 5000 |
| Catalog primary | 5001 | 5001 |
| Catalog backup | 5003 | 5001 |
| Order primary | 5002 | 5002 |
| Order backup | 5004 | 5002 |

Internal service communication uses Docker service names
and container ports.

## 19. Cache Coordination Request Flow

```mermaid
sequenceDiagram
    participant U as Client
    participant F as Frontend
    participant P as Catalog Primary
    participant B as Catalog Backup

    U->>F: GET /info/5
    F->>P: GET /info/5
    P-->>F: Book information
    F-->>U: 200 MISS

    U->>F: GET /info/5
    F-->>U: 200 HIT

    P->>F: POST /internal/cache/invalidate
    F-->>P: 200 invalidated

    Note over P: Apply database update

    P->>B: POST /internal/snapshot
    B-->>P: Synchronization acknowledgment

    P->>F: POST /internal/cache/release
    F-->>P: 200 released

    U->>F: GET /info/5
    F->>B: GET /info/5
    B-->>F: Updated book information
    F-->>U: 200 MISS

    U->>F: GET /info/5
    F-->>U: 200 HIT
```

The selected Catalog replicas in this diagram are illustrative.
Actual replica selection depends on the current Round Robin index.

## 20. Error Handling and Consistency Limitations

The Frontend translates recognized backend exceptions into
HTTP responses.

| Condition | Frontend Response |
|---|---|
| Book not found | 404 |
| Insufficient stock | 409 |
| Backend connection failure | 503 |
| Backend timeout | 503 |
| Invalid backend JSON | 503 |
| Unexpected backend HTTP failure | 503 |
| Book blocked during an update | 503 |
| Lookup version invalidated during retrieval | 503 |
| Invalid internal book identifier | 400 |

The cache uses an in-memory dictionary, blocked-book set,
local version counters, and a thread lock.

Version validation prevents an outstanding lookup from
repopulating the cache with a response invalidated during
that lookup.

The cache is not persistent.

Restarting the Frontend clears cached entries, blocked-book
state, and local version counters.

Consequently, a Frontend restart during an incomplete update
can remove its local protection against stale reads.

The implementation does not provide:

- Automatic backend failover.
- Durable cache coordination state.
- Distributed atomic transactions across services.
- Automatic rollback of partially completed purchases.
- Authentication for internal cache coordination endpoints.
- Bounded cache capacity or LRU eviction.

The internal endpoints are intended for the controlled
educational deployment and should be protected before
production use.

The implemented coordination improves consistency during
normal operation but does not guarantee strong consistency
under every possible failure scenario.

## 21. Verification and Related Documentation

The Frontend regression suite completed successfully:

```text
71 passed in 0.62s
```

The performance evaluation also verified:

- Round Robin routing between backend replicas.
- Cache HIT and MISS behavior.
- Cache-disabled lookup behavior.
- Cache invalidation following price updates.
- Cache invalidation following stock updates.
- Cache invalidation following purchases.
- Equivalent purchase outcomes with and without caching.
- Matching Catalog and Order replica data after the experiments.

The cache-enabled benchmark recorded 99 cache hits and one
cache miss across 100 repeated lookup requests.

The cache-disabled benchmark recorded 100 successful lookups
with the DISABLED cache status.

Both benchmark modes completed 20 successful purchases.

Related documentation:

- [Caching Design](caching-design.md)
- [Performance Results](performance-results.md)
- [Catalog API](catalog-api.md)
- [Order API](order-api.md)

The caching design and performance results documents are
completed in the subsequent documentation steps.
