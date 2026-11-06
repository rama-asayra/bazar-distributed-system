# Frontend Service REST API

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
