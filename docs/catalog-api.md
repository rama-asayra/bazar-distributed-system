# Catalog Service REST API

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
