import os
import requests
import dlt
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert as pg_insert

from models.customer import Customer

FLASK_BASE_URL = os.getenv("FLASK_BASE_URL", "http://mock-server:5000")


def fetch_all_customers_from_flask() -> list[dict]:
    """Fetch all customer records from Flask mock server, handling pagination."""
    all_customers = []
    page = 1
    limit = 10

    while True:
        url = f"{FLASK_BASE_URL}/api/customers"
        response = requests.get(url, params={"page": page, "limit": limit}, timeout=10)
        response.raise_for_status()

        payload = response.json()
        data = payload.get("data", [])
        total = payload.get("total", 0)

        all_customers.extend(data)

        if len(all_customers) >= total or len(data) == 0:
            break

        page += 1

    return all_customers


def _coerce_customer(raw: dict) -> dict:
    """Parse raw dict fields into proper Python types for DB insertion."""
    dob = raw.get("date_of_birth")
    if dob and isinstance(dob, str):
        dob = date.fromisoformat(dob)

    created_at = raw.get("created_at")
    if created_at and isinstance(created_at, str):
        created_at = datetime.fromisoformat(created_at)

    balance = raw.get("account_balance")
    if balance is not None:
        balance = Decimal(str(balance))

    return {
        "customer_id": raw["customer_id"],
        "first_name": raw["first_name"],
        "last_name": raw["last_name"],
        "email": raw["email"],
        "phone": raw.get("phone"),
        "address": raw.get("address"),
        "date_of_birth": dob,
        "account_balance": balance,
        "created_at": created_at,
    }


def upsert_customers(db: Session, customers_raw: list[dict]) -> int:
    """Upsert customer records into PostgreSQL using INSERT ... ON CONFLICT DO UPDATE."""
    if not customers_raw:
        return 0

    records = [_coerce_customer(c) for c in customers_raw]

    stmt = pg_insert(Customer).values(records)
    stmt = stmt.on_conflict_do_update(
        index_elements=["customer_id"],
        set_={
            "first_name": stmt.excluded.first_name,
            "last_name": stmt.excluded.last_name,
            "email": stmt.excluded.email,
            "phone": stmt.excluded.phone,
            "address": stmt.excluded.address,
            "date_of_birth": stmt.excluded.date_of_birth,
            "account_balance": stmt.excluded.account_balance,
            "created_at": stmt.excluded.created_at,
        }
    )

    db.execute(stmt)
    db.commit()
    return len(records)


# ---------------------------------------------------------------------------
# Optional: dlt-based pipeline (demonstrates dlt usage as required)
# ---------------------------------------------------------------------------

@dlt.resource(name="customers", write_disposition="merge", primary_key="customer_id")
def customers_resource(flask_url: str = FLASK_BASE_URL):
    """dlt resource that paginates through Flask and yields customer dicts."""
    page = 1
    limit = 10

    while True:
        response = requests.get(
            f"{flask_url}/api/customers",
            params={"page": page, "limit": limit},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data", [])
        total = payload.get("total", 0)

        yield data

        if page * limit >= total or len(data) == 0:
            break
        page += 1


def run_dlt_pipeline():
    """Run dlt pipeline to load customers into a staging destination (demo)."""
    pipeline = dlt.pipeline(
        pipeline_name="customer_pipeline",
        destination="duckdb",          # lightweight local destination for demo
        dataset_name="customers_staging",
    )
    load_info = pipeline.run(customers_resource())
    return load_info
