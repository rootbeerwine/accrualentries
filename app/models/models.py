from datetime import datetime, date
from sqlalchemy import String, DateTime, Boolean, ForeignKey, Integer, Date, Numeric, UniqueConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


class Company(Base):
    __tablename__ = 'companies'

    id: Mapped[int] = mapped_column(primary_key=True)
    realm_id: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    access_token_encrypted: Mapped[str] = mapped_column(Text)
    refresh_token_encrypted: Mapped[str] = mapped_column(Text)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    token_updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    prepaid_account_name: Mapped[str] = mapped_column(String(100), default='Prepaid Expenses')
    auto_create_prepaid: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AccrualJob(Base):
    __tablename__ = 'accrual_jobs'
    __table_args__ = (
        UniqueConstraint('company_id', 'source_entity_type', 'source_entity_id', 'line_key', name='uq_job_line'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey('companies.id'), index=True)
    source_entity_type: Mapped[str] = mapped_column(String(20))
    source_entity_id: Mapped[str] = mapped_column(String(50))
    source_doc_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source_txn_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    line_key: Mapped[str] = mapped_column(String(120))
    line_index: Mapped[int] = mapped_column(Integer)
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    expense_account_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    prepaid_account_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    parsed_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    parsed_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    months_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default='Detected')
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    schedule_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    company = relationship('Company')
    entries = relationship('AccrualEntry', back_populates='job', cascade='all, delete-orphan')


class AccrualEntry(Base):
    __tablename__ = 'accrual_entries'

    id: Mapped[int] = mapped_column(primary_key=True)
    job_id: Mapped[int] = mapped_column(ForeignKey('accrual_jobs.id'), index=True)
    je_id: Mapped[str] = mapped_column(String(50), index=True)
    je_type: Mapped[str] = mapped_column(String(20))
    je_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    job = relationship('AccrualJob', back_populates='entries')


class AppLog(Base):
    __tablename__ = 'app_logs'

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey('companies.id'), nullable=True)
    level: Mapped[str] = mapped_column(String(15), default='INFO')
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
