from datetime import date
from decimal import Decimal
from app.services.accrual_math import month_count_inclusive, month_ends, monthly_amounts_trueup, compute_schedule_hash


def test_month_count_and_ends():
    assert month_count_inclusive(date(2026,1,1), date(2026,3,31)) == 3
    assert month_ends(date(2026,1,1), date(2026,3,31)) == [date(2026,1,31), date(2026,2,28), date(2026,3,31)]


def test_trueup_rounding():
    amounts = monthly_amounts_trueup(Decimal('100.00'), 3)
    assert amounts == [Decimal('33.33'), Decimal('33.33'), Decimal('33.34')]


def test_schedule_hash_stable():
    h1 = compute_schedule_hash(source_entity_id='1', txn_date=date(2026,1,5), line_key='id:3', amount='100.00', expense_account_ref='7', start=date(2026,1,1), end=date(2026,3,31), prepaid_account_ref='10')
    h2 = compute_schedule_hash(source_entity_id='1', txn_date=date(2026,1,5), line_key='id:3', amount='100.00', expense_account_ref='7', start=date(2026,1,1), end=date(2026,3,31), prepaid_account_ref='10')
    assert h1 == h2
