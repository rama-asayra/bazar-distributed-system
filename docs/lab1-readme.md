# Bazar.com — Multi-tier Online Book Store

A distributed online bookstore developed for the **Distributed and Operating Systems — Fall 2026** course.

The project implements a lightweight, multi-tier architecture using three independent Python Flask microservices. The services communicate through HTTP REST APIs and run in separate Docker containers managed by Docker Compose.

## 1. System Architecture

The application consists of a frontend tier and a backend tier.

```text
                    Client (HTTP / curl)
                            |
                            v
                 Frontend Service (5000)
                     /             \
                    v               v
         Catalog Service (5001)   Order Service (5002)
                    ^               |
                    |_______________|
                       HTTP REST
```

### Frontend Service

The Frontend acts as an API gateway and handles client requests.

Responsibilities:

- Search for books by topic.
- Retrieve book information.
- Forward purchase requests to the Order Service.
- Handle downstream service errors.
- Provide a health-check endpoint.

### Catalog Service

The Catalog manages the bookstore inventory.

Responsibilities:

- Store the four predefined books.
- Search books by topic.
- Retrieve book details.
- Update prices.
- Increase or decrease stock.
- Prevent negative stock during concurrent updates.

Catalog data is stored persistently using SQLite.

### Order Service

The Order Service processes book purchases.

Responsibilities:

- Verify book availability through the Catalog Service.
- Request a stock decrement.
- Record successful purchases.
- Handle unavailable books and insufficient stock.
- Maintain persistent order history using SQLite.

## 2. Technologies

- Python 3.12
- Flask
- HTTP REST APIs
- SQLite
- Docker and Docker Compose
- Pytest
- Git and GitHub

## 3. REST API Endpoints

### Frontend — Port 5000

| Method | Endpoint              | Description                   |
| ------ | --------------------- | ----------------------------- |
| GET    | `/health`             | Check Frontend service status |
| GET    | `/search/<topic>`     | Search books by topic         |
| GET    | `/info/<item_id>`     | Retrieve book details         |
| POST   | `/purchase/<item_id>` | Purchase a book               |

### Catalog — Port 5001

| Method | Endpoint                           | Description               |
| ------ | ---------------------------------- | ------------------------- |
| GET    | `/search/<topic>`                  | Search the catalog        |
| GET    | `/info/<item_id>`                  | Retrieve book information |
| PUT    | `/update/price/<item_id>`          | Update a book's price     |
| PUT    | `/update/stock/increase/<item_id>` | Increase available stock  |
| PUT    | `/update/stock/decrease/<item_id>` | Decrease available stock  |

### Order — Port 5002

| Method | Endpoint              | Description              |
| ------ | --------------------- | ------------------------ |
| POST   | `/purchase/<item_id>` | Process a purchase       |
| GET    | `/orders`             | Retrieve recorded orders |

## 4. Running the Application

### Prerequisites

- Docker Desktop with Docker Compose
- Git
- Python 3.12 for running tests locally

### Clone the Repository

```bash
git clone https://github.com/rama-asayra/bazar-distributed-system.git
cd bazar-distributed-system
```

### Start the Services

From the project root:

```bash
docker compose up --build -d
```

Docker Compose builds and starts the three services.

### Verify Container Status

```bash
docker compose ps
```

All three services should show an `Up` status.

### Stop the Services

```bash
docker compose down
```

The persistent database volumes are preserved.

**Note:** Running `docker compose down -v` removes the named volumes and deletes the stored database data.

## 5. Testing the REST APIs

The following examples use `curl.exe` in Windows PowerShell.

### Health Check

```powershell
curl.exe http://localhost:5000/health
```

### Search for Books

```powershell
curl.exe "http://localhost:5000/search/distributed%20systems"
```

The response should include the two books belonging to the distributed systems topic.

### Retrieve Book Information

```powershell
curl.exe http://localhost:5000/info/2
```

### Purchase a Book

```powershell
curl.exe -X POST http://localhost:5000/purchase/2
```

A successful purchase returns a confirmation message and order information.

### View Order History

```powershell
curl.exe http://localhost:5002/orders
```

### Invalid Book ID

```powershell
curl.exe -i http://localhost:5000/info/999
```

The service returns HTTP 404 when the requested book does not exist.

## 6. Automated Testing

The project includes unit tests for all three services.

### Catalog Tests

```bash
cd services/catalog
python -m pytest -v
```

### Order Tests

```bash
cd services/order
python -m pytest -v
```

### Frontend Tests

```bash
cd services/frontend
python -m pytest -v
```

Latest verified test results:

| Service   | Passed Tests |
| --------- | -----------: |
| Catalog   |           40 |
| Order     |           31 |
| Frontend  |           29 |
| **Total** |      **100** |

The tests cover repository operations, API routes, HTTP client behavior, error handling, purchase logic, stock availability, and concurrent stock updates.

## 7. Persistence and Concurrency

The Catalog and Order services use separate SQLite databases.

Docker named volumes preserve database contents across container restarts.

Catalog stock updates use atomic SQL operations to prevent overselling and ensure that inventory cannot become negative during concurrent stock-decrement requests.

## 8. Logging and Monitoring

Each service produces logs for relevant operations and HTTP requests.

To view the logs:

```bash
docker compose logs
```

To view recent logs:

```bash
docker compose logs --tail=30
```

Successful purchases generate a message such as:

```text
[ORDER] INFO bought book RPCs for Noobs
```

The Catalog also logs search requests, book information requests, and stock updates.

## 9. Project Structure

```text
bazar-distributed-system/
├── docker-compose.yml
├── README.md
├── .env.example
├── .gitignore
├── docs/
│   ├── catalog-api.md
│   ├── frontend-api.md
│   ├── order-api.md
│   ├── design-document.md
│   └── sample-output.txt
└── services/
    ├── catalog/
    │   ├── app/
    │   ├── tests/
    │   ├── Dockerfile
    │   └── requirements.txt
    ├── order/
    │   ├── app/
    │   ├── tests/
    │   ├── Dockerfile
    │   ├── requirements.txt
    │   └── requirements-dev.txt
    └── frontend/
        ├── app/
        │   └── clients/
        ├── tests/
        ├── Dockerfile
        ├── requirements.txt
        └── requirements-dev.txt
```

The project separates the three microservices into independent directories. Each service contains its application code, dependencies, Docker configuration, and automated tests.

The `docs/` directory contains the API documentation for all three services, the system design document, and actual execution results collected during testing.

The design document and sample output are maintained in the `docs/` directory.

## 10. Documentation

The project includes the following documentation files:

| File                      | Description                                                                                                                                                                                                        |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `README.md`               | Project overview, system architecture, installation, execution instructions, API endpoints, testing, and project structure.                                                                                        |
| `docs/catalog-api.md`     | Catalog Service API documentation, including book searches, information retrieval, price updates, stock management, request and response formats, and error handling.                                              |
| `docs/frontend-api.md`    | Frontend Service API documentation, including search, book information, purchase requests, health checks, and communication with backend services.                                                                 |
| `docs/order-api.md`       | Order Service API documentation, including purchase processing, inventory verification, order history, HTTP responses, and error handling.                                                                         |
| `docs/design-document.md` | System design report describing the architecture, service responsibilities, communication flow, data persistence, concurrency control, design decisions, trade-offs, known limitations, and possible improvements. |
| `docs/sample-output.txt`  | Actual program execution results collected during testing, including HTTP requests and responses, successful purchases, stock updates, error scenarios, and Docker service logs.                                   |

### Testing Evidence

The `docs/sample-output.txt` file contains 11 successfully executed API test scenarios, including normal operations and error handling.

The project also includes automated tests for all three services, with 100 tests passing during the latest verified test run.

### Additional Information

Detailed instructions for building, running, and testing the application are provided in this README. Individual service API documentation is maintained separately to avoid duplicating endpoint details throughout the project.

## 11. Project Scope

The application focuses on distributed service communication, REST interfaces, persistent storage, concurrency, testing, and Docker-based deployment.

A graphical user interface is not required. The Frontend is implemented as a REST API gateway, and clients can interact with the system using HTTP tools such as curl.
