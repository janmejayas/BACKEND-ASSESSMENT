from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager

from database import get_db, init_db
from models.customer import Customer
from services.ingestion import fetch_all_customers_from_flask, upsert_customers


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB tables on startup."""
    init_db()
    yield


app = FastAPI(
    title="Customer Pipeline Service",
    description="Ingests customer data from Flask mock server into PostgreSQL",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/health")
def health():
    return {"status": "healthy", "service": "pipeline-service"}


@app.post("/api/ingest")
def ingest(db: Session = Depends(get_db)):
    """
    Fetch all customer records from Flask mock server (auto-paginated)
    and upsert them into PostgreSQL.
    """
    try:
        customers_raw = fetch_all_customers_from_flask()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch from mock-server: {str(e)}")

    try:
        count = upsert_customers(db, customers_raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upsert customers: {str(e)}")

    return {"status": "success", "records_processed": count}


@app.get("/api/customers")
def list_customers(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Records per page"),
    db: Session = Depends(get_db),
):
    """Return paginated customer list from PostgreSQL."""
    total = db.query(Customer).count()
    offset = (page - 1) * limit
    customers = db.query(Customer).offset(offset).limit(limit).all()

    return {
        "data": [c.to_dict() for c in customers],
        "total": total,
        "page": page,
        "limit": limit,
    }


@app.get("/api/customers/{customer_id}")
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    """Return a single customer by ID or 404."""
    customer = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {"data": customer.to_dict()}
