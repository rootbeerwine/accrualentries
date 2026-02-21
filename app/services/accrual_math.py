import hashlib
from calendar import monthrange
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def month_count_inclusive(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month) + 1


def month_ends(start: date, end: date) -> list[date]:
    ends = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        ends.append(date(year, month, monthrange(year, month)[1]))
        month += 1
        if month == 13:
            month = 1
            year += 1
    return ends


def monthly_amounts_trueup(total: Decimal, months: int) -> list[Decimal]:
    base = (total / Decimal(months)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    amounts = [base for _ in range(months - 1)]
    last = total - sum(amounts, Decimal('0.00'))
    amounts.append(last.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))
    return amounts


def compute_schedule_hash(*, source_entity_id: str, txn_date: date, line_key: str, amount: str,
                          expense_account_ref: str, start: date, end: date, prepaid_account_ref: str) -> str:
    payload = '|'.join([
        source_entity_id,
        txn_date.isoformat(),
        line_key,
        amount,
        expense_account_ref,
        start.isoformat(),
        end.isoformat(),
        prepaid_account_ref,
    ])
    return hashlib.sha256(payload.encode()).hexdigest()
