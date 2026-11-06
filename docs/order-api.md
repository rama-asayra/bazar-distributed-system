# Order Service REST API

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
5. Returns the purchase confirmation and order details.

Purchases within a single Order Service process are serialized using a Python threading lock. The Catalog Service also performs an atomic stock decrease to protect stock quantities against concurrent requests.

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

Retrieve all successfully recorded purchases from the Order Service's persistent SQLite database.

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

The Order Service uses a `threading.Lock` to serialize purchases within a single Python process.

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

Inside Docker Compose, the Catalog Service is addressed using its service name, such as `http://catalog:5001`.

---

## 6. Summary

The Order Service provides two REST endpoints:

- `POST /purchase/<item_id>` — Purchases a book, decreases stock, and records the order.
- `GET /orders` — Returns the persisted purchase history.

The service includes error handling, logging, persistent order storage, and concurrency protection through coordination with the Catalog Service.
