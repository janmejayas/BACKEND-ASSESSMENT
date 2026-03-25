# Customer Data Pipeline

A 3-service Docker data pipeline that ingests customer data from a Flask mock server into PostgreSQL via a FastAPI pipeline service.

## Architecture

```
Flask Mock Server (port 5000)
        │
        │  JSON (paginated)
        ▼
FastAPI Pipeline Service (port 8000)
        │
        │  Upsert via SQLAlchemy
        ▼
  PostgreSQL (port 5432)
```

## Prerequisites

- Docker Desktop (running)
- Docker Compose v2+

## Quick Start

```bash
# Clone / unzip the project, then:
docker-compose up --build -d

# Watch logs until all services are healthy
docker-compose logs -f
```

## Testing the Services

### Flask Mock Server

```bash
# Health check
curl http://localhost:5000/api/health

# All customers (paginated)
curl "http://localhost:5000/api/customers?page=1&limit=5"

# Single customer
curl http://localhost:5000/api/customers/CUST-001

# 404 example
curl http://localhost:5000/api/customers/CUST-999
```

### FastAPI Pipeline Service

```bash
# Health check
curl http://localhost:8000/api/health

# Ingest all customers from Flask → PostgreSQL
curl -X POST http://localhost:8000/api/ingest

# Query customers from DB (paginated)
curl "http://localhost:8000/api/customers?page=1&limit=5"

# Single customer from DB
curl http://localhost:8000/api/customers/CUST-001
```

### Interactive API Docs

FastAPI auto-generates Swagger UI:

```
http://localhost:8000/docs
```

## Project Structure

```
project-root/
├── docker-compose.yml
├── README.md
├── mock-server/
│   ├── app.py                  # Flask REST API
│   ├── data/
│   │   └── customers.json      # 22 customer records
│   ├── Dockerfile
│   └── requirements.txt
└── pipeline-service/
    ├── main.py                 # FastAPI app + endpoints
    ├── database.py             # SQLAlchemy engine & session
    ├── models/
    │   └── customer.py         # Customer ORM model
    ├── services/
    │   └── ingestion.py        # Fetch + upsert + dlt pipeline
    ├── Dockerfile
    └── requirements.txt
```

## Service Details

### Flask Mock Server (port 5000)

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Health check |
| `/api/customers` | GET | Paginated list (`page`, `limit` params) |
| `/api/customers/<id>` | GET | Single customer or 404 |

Response format for list:
```json
{
  "data": [...],
  "total": 22,
  "page": 1,
  "limit": 10
}
```

### FastAPI Pipeline Service (port 8000)

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Health check |
| `/api/ingest` | POST | Fetch from Flask, upsert into PostgreSQL |
| `/api/customers` | GET | Paginated results from DB |
| `/api/customers/{id}` | GET | Single customer from DB or 404 |

### PostgreSQL (port 5432)

- **Host:** localhost
- **Port:** 5432
- **User:** postgres
- **Password:** password
- **Database:** customer_db
- **Table:** customers

## Key Implementation Details

- **Pagination:** Flask server supports `page` + `limit` query params; FastAPI ingest auto-paginates through all pages automatically.
- **Upsert logic:** Uses PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` so re-running `/api/ingest` is idempotent.
- **dlt integration:** `services/ingestion.py` includes a `customers_resource` dlt resource and `run_dlt_pipeline()` function demonstrating the dlt library pattern.
- **Health checks:** docker-compose waits for postgres and mock-server to be healthy before starting pipeline-service.
- **Error handling:** All endpoints return appropriate HTTP status codes with JSON error bodies.

## Stopping Services

```bash
docker-compose down          # Stop containers
docker-compose down -v       # Stop and remove volumes (wipes DB)
```
