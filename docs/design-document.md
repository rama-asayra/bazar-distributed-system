# Bazar.com — Distributed Online Book Store

## System Design Document

**Course:** Distributed Operating Systems — Lab 1
**Architecture:** Three Microservices using REST APIs
**Technologies:** Python, Flask, SQLite, Docker, Docker Compose

### 1. System Overview

Bazar.com is a distributed online bookstore that allows clients to search for books by topic, retrieve book information, and purchase available books. The system consists of three independent REST microservices: Frontend, Catalog, and Order. Each service runs in a separate Docker container and communicates through HTTP requests using JSON.

The architecture demonstrates service separation, distributed communication, persistent storage, concurrency control, and error handling.

### 2. System Architecture

The system consists of three services with clearly defined responsibilities.

**Frontend Service (Port 5000):** Acts as the client's entry point. It forwards search and information requests to the Catalog service and purchase requests to the Order service. It also handles downstream service errors and provides a health-check endpoint.

**Catalog Service (Port 5001):** Manages the four predefined books, including their titles, topics, prices, and available quantities. It supports searching, retrieving book details, updating prices, and increasing or decreasing stock. Book data is stored in a persistent SQLite database.

**Order Service (Port 5002):** Processes purchase requests by communicating with the Catalog service. It checks book availability, requests a stock decrease, and records successful purchases in a separate SQLite database. It also provides access to order history.

**Communication Architecture:**

```text
                    Client
                      |
                      | HTTP / JSON
                      v
              Frontend Service
                 Port 5000
                 /       \
                v         v
          Catalog       Order
          Service       Service
          Port 5001     Port 5002
                ^         |
                |_________|
                 HTTP REST
              |             |
              v             v
         Catalog DB      Order DB
           SQLite         SQLite
```

The Frontend communicates with both backend services, while the Order service communicates directly with the Catalog to verify inventory and update stock.

### 3. System Operation

**Search:** The client sends `GET /search/<topic>` to the Frontend. The Catalog searches its database and returns matching book IDs and titles.

**Book Information:** The client sends `GET /info/<item_id>`. The Catalog returns the book's title, price, and available quantity.

**Purchase:** The client sends `POST /purchase/<item_id>` to the Frontend, which forwards it to the Order service. The Order service retrieves the book's information from the Catalog and checks availability. If stock is available, it requests a stock decrease and records the purchase in its database.

A successful purchase returns HTTP `201 Created`, an order record, and a confirmation message such as `bought book RPCs for Noobs`.

Invalid book IDs return HTTP `404 Not Found`, while insufficient stock or an out-of-stock purchase returns HTTP `409 Conflict`.

### 4. Data Persistence and Concurrency

The Catalog and Order services maintain separate SQLite databases. Docker named volumes preserve their data across container restarts and recreations, provided the volumes are not removed.

To prevent overselling, the Catalog performs atomic conditional SQL updates. A stock decrease succeeds only when the requested quantity is available, ensuring that inventory cannot become negative during concurrent stock-decrease requests.

The Order service additionally uses a process-local lock to serialize purchases within a single running process. This simplifies purchase handling but does not coordinate multiple Order service instances.

### 5. Design Decisions and Trade-offs

| Decision              | Advantages                                      | Trade-offs                                                |
| --------------------- | ----------------------------------------------- | --------------------------------------------------------- |
| Microservices         | Independent services and clear responsibilities | Network overhead and service dependencies                 |
| REST and JSON         | Simple, interoperable communication             | Additional latency between services                       |
| SQLite                | Lightweight, persistent, and transactional      | Limited scalability under heavy concurrent writes         |
| Synchronous purchases | Straightforward purchase workflow               | Purchases depend on Catalog availability                  |
| Docker Compose        | Reproducible deployment and service isolation   | Limited orchestration capabilities for larger deployments |

These choices prioritize simplicity, maintainability, and correctness within the laboratory project's scope.

### 6. Known Limitations and Improvements

The current system does not provide a distributed transaction across the Catalog and Order databases. If inventory decreases successfully but recording the order fails, the stock may be reduced without a corresponding purchase record.

Other limitations include the process-local purchase lock, SQLite's write-concurrency constraints, and the absence of authentication, payment processing, and a graphical user interface.

Future improvements could introduce compensating transactions for failed purchases, a database server such as PostgreSQL, message queues for asynchronous processing, centralized monitoring, authentication, and support for multiple service instances.

### 7. Deployment and Testing

The application runs in three Docker containers managed by Docker Compose. From the project root, the system can be started using:

```bash
docker compose up --build -d
```

Container status and service logs can be inspected using:

```bash
docker compose ps
docker compose logs
```

The Frontend is accessible at `http://localhost:5000`, the Catalog at port `5001`, and the Order service at port `5002`.

The implementation was validated through **100 automated unit tests**: 40 Catalog tests, 31 Order tests, and 29 Frontend tests. Additionally, 11 live API test scenarios verified searching, book information, purchases, order history, inventory updates, and error handling.

Actual HTTP responses and service logs are recorded in `docs/sample-output.txt`. Detailed endpoint descriptions are available in the three API documentation files.

### 8. Conclusion

Bazar.com demonstrates a distributed bookstore implemented using three cooperating REST microservices. The system provides persistent inventory and order management, supports concurrent stock updates, and handles unsuccessful requests through appropriate HTTP responses.

The implementation highlights the benefits of service separation as well as the challenges of communication, concurrency, and data consistency in distributed systems.
