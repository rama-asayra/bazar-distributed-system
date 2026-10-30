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
