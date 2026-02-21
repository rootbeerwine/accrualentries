import asyncio
from sqlalchemy import select
from app.db.session import SessionLocal
from app.models import Company
from app.services.accrual_engine import process_transaction


def process_event_job(company_id: int, entity_name: str, entity_id: str):
    db = SessionLocal()
    try:
        company = db.execute(select(Company).where(Company.id == company_id)).scalar_one()
        asyncio.run(process_transaction(db, company, entity_name, entity_id))
    finally:
        db.close()
