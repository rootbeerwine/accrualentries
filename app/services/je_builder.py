from datetime import date
from decimal import Decimal


def _line(amount: Decimal, account_ref: str, posting_type: str):
    return {
        'Amount': float(amount),
        'DetailType': 'JournalEntryLineDetail',
        'JournalEntryLineDetail': {
            'PostingType': posting_type,
            'AccountRef': {'value': account_ref},
        },
    }


def build_reclass_je(*, txn_date: date, amount: Decimal, prepaid_account_ref: str,
                     expense_account_ref: str, private_note: str) -> dict:
    return {
        'TxnDate': txn_date.isoformat(),
        'PrivateNote': private_note,
        'Line': [
            _line(amount, prepaid_account_ref, 'Debit'),
            _line(amount, expense_account_ref, 'Credit'),
        ],
    }


def build_recognition_je(*, je_date: date, amount: Decimal, prepaid_account_ref: str,
                         expense_account_ref: str, private_note: str) -> dict:
    return {
        'TxnDate': je_date.isoformat(),
        'PrivateNote': private_note,
        'Line': [
            _line(amount, expense_account_ref, 'Debit'),
            _line(amount, prepaid_account_ref, 'Credit'),
        ],
    }


def build_reversal_je(*, original_lines: list[dict], je_date: date, private_note: str) -> dict:
    reversed_lines = []
    for line in original_lines:
        detail = line['JournalEntryLineDetail']
        posting = 'Debit' if detail['PostingType'] == 'Credit' else 'Credit'
        reversed_lines.append({
            'Amount': line['Amount'],
            'DetailType': 'JournalEntryLineDetail',
            'JournalEntryLineDetail': {
                'PostingType': posting,
                'AccountRef': detail['AccountRef'],
            },
        })
    return {'TxnDate': je_date.isoformat(), 'PrivateNote': private_note, 'Line': reversed_lines}
