from datetime import date
from decimal import Decimal
from app.services.je_builder import build_reclass_je, build_recognition_je


def test_je_payloads():
    reclass = build_reclass_je(txn_date=date(2026,1,1), amount=Decimal('90.00'), prepaid_account_ref='100', expense_account_ref='200', private_note='x')
    assert reclass['Line'][0]['JournalEntryLineDetail']['PostingType'] == 'Debit'
    recognition = build_recognition_je(je_date=date(2026,1,31), amount=Decimal('30.00'), prepaid_account_ref='100', expense_account_ref='200', private_note='x')
    assert recognition['Line'][0]['JournalEntryLineDetail']['PostingType'] == 'Debit'
