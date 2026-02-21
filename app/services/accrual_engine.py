from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, AccrualJob, AccrualEntry
from app.services.accrual_math import month_count_inclusive, month_ends, monthly_amounts_trueup, compute_schedule_hash
from app.services.je_builder import build_reclass_je, build_recognition_je, build_reversal_je
from app.services.parsing import parse_trigger, validate_full_month_range
from app.services.qbo_client import QBOClient


def derive_line_key(line: dict, index: int) -> str:
    if line.get('Id'):
        return f"id:{line['Id']}"
    raw = f"{line.get('Amount')}|{line.get('Description','')}|{line.get('AccountBasedExpenseLineDetail',{}).get('AccountRef',{}).get('value')}|{index}"
    import hashlib
    return 'hash:' + hashlib.sha256(raw.encode()).hexdigest()[:24]


def _extract_lines(txn: dict) -> list[dict]:
    return txn.get('Line', [])


async def process_transaction(db: Session, company: Company, entity_name: str, entity_id: str):
    client = QBOClient(company)
    raw = await (client.get_bill(entity_id) if entity_name == 'Bill' else client.get_purchase(entity_id))
    body = raw.get('Bill') or raw.get('Purchase') or {}
    txn_date = date.fromisoformat(body['TxnDate'])
    doc_number = body.get('DocNumber')

    prepaid = await client.query_account_by_name_type(company.prepaid_account_name)
    if not prepaid and company.auto_create_prepaid:
        create_result = await client.create_prepaid_account(company.prepaid_account_name)
        prepaid = create_result.get('Account', create_result)

    found_trigger_keys = set()
    for idx, line in enumerate(_extract_lines(body)):
        description = line.get('Description', '')
        parsed, parse_error = parse_trigger(description)
        if not parsed and not parse_error:
            continue

        line_key = derive_line_key(line, idx)
        found_trigger_keys.add(line_key)
        amount = Decimal(str(abs(line.get('Amount', 0))))
        expense_ref = line.get('AccountBasedExpenseLineDetail', {}).get('AccountRef', {}).get('value')

        job = db.execute(select(AccrualJob).where(
            AccrualJob.company_id == company.id,
            AccrualJob.source_entity_type == entity_name,
            AccrualJob.source_entity_id == entity_id,
            AccrualJob.line_key == line_key,
        )).scalar_one_or_none()
        if not job:
            job = AccrualJob(company_id=company.id, source_entity_type=entity_name, source_entity_id=entity_id,
                             source_doc_number=doc_number, source_txn_date=txn_date, line_key=line_key,
                             line_index=idx, amount=amount, expense_account_ref=expense_ref)
            db.add(job)
            db.flush()

        if parse_error:
            job.status, job.reason = 'Needs review', parse_error
            continue
        if amount <= 0:
            job.status, job.reason = 'Needs review', 'Line amount must be positive'
            continue
        ok, reason = validate_full_month_range(parsed.start_date, parsed.end_date)
        if not ok:
            job.status, job.reason = 'Needs review', reason
            continue
        if not expense_ref:
            job.status, job.reason = 'Needs review', 'Missing expense account reference'
            continue
        if not prepaid:
            job.status, job.reason = 'Failed', 'Prepaid account missing and auto-create disabled'
            continue

        months = month_count_inclusive(parsed.start_date, parsed.end_date)
        schedule_hash = compute_schedule_hash(
            source_entity_id=entity_id,
            txn_date=txn_date,
            line_key=line_key,
            amount=f'{amount:.2f}',
            expense_account_ref=expense_ref,
            start=parsed.start_date,
            end=parsed.end_date,
            prepaid_account_ref=prepaid['Id'],
        )

        if job.schedule_hash == schedule_hash:
            job.status, job.reason = 'Applied', 'No change detected'
            continue

        if job.schedule_hash and job.schedule_hash != schedule_hash:
            await reverse_existing_entries(db, client, job)

        await create_schedule_entries(
            db, client, job, entity_name, doc_number or entity_id, txn_date,
            amount, expense_ref, prepaid['Id'], parsed.start_date, parsed.end_date, months, schedule_hash,
        )

    existing_jobs = db.execute(select(AccrualJob).where(
        AccrualJob.company_id == company.id,
        AccrualJob.source_entity_type == entity_name,
        AccrualJob.source_entity_id == entity_id,
    )).scalars().all()

    for job in existing_jobs:
        if job.line_key not in found_trigger_keys and job.status == 'Applied':
            await reverse_existing_entries(db, client, job)
            job.status = 'Removed'
            job.reason = 'Trigger removed from line'

    if not found_trigger_keys and parse_trigger((body.get('PrivateNote') or body.get('Memo') or ''))[0]:
        db.add(AccrualJob(
            company_id=company.id,
            source_entity_type=entity_name,
            source_entity_id=entity_id,
            source_doc_number=doc_number,
            source_txn_date=txn_date,
            line_key='txn-memo',
            line_index=-1,
            amount=0,
            status='Needs review',
            reason='Trigger found in transaction-level memo but not in line descriptions',
        ))

    db.commit()


async def reverse_existing_entries(db: Session, client: QBOClient, job: AccrualJob):
    for entry in [e for e in job.entries if e.je_type in {'reclass', 'recognition'}]:
        je = await client.get_journal_entry(entry.je_id)
        journal = je.get('JournalEntry', je)
        reversal_payload = build_reversal_je(
            original_lines=journal['Line'],
            je_date=entry.je_date,
            private_note=f'Auto-reversal of JE {entry.je_id} due to source edit; JobId {job.id}',
        )
        created = await client.create_journal_entry(reversal_payload)
        created_je = created.get('JournalEntry', created)
        db.add(AccrualEntry(job_id=job.id, je_id=created_je['Id'], je_type='reversal', je_date=entry.je_date, amount=entry.amount))


async def create_schedule_entries(db: Session, client: QBOClient, job: AccrualJob, entity_type: str, doc_number: str,
                                  txn_date: date, amount: Decimal, expense_ref: str, prepaid_ref: str,
                                  start: date, end: date, months: int, schedule_hash: str):
    reclass_payload = build_reclass_je(
        txn_date=txn_date,
        amount=amount,
        prepaid_account_ref=prepaid_ref,
        expense_account_ref=expense_ref,
        private_note=f'Auto-prepaid reclass from {entity_type} {doc_number}; Period {start}-{end}; LineKey {job.line_key}; JobId {job.id}',
    )
    reclass = await client.create_journal_entry(reclass_payload)
    reclass_je = reclass.get('JournalEntry', reclass)
    db.add(AccrualEntry(job_id=job.id, je_id=reclass_je['Id'], je_type='reclass', je_date=txn_date, amount=amount))

    for idx, (rec_date, rec_amount) in enumerate(zip(month_ends(start, end), monthly_amounts_trueup(amount, months)), 1):
        rec_payload = build_recognition_je(
            je_date=rec_date,
            amount=rec_amount,
            prepaid_account_ref=prepaid_ref,
            expense_account_ref=expense_ref,
            private_note=(f'Auto-recognition from {entity_type} {doc_number}; Period {start}-{end}; '
                          f'month {idx}/{months}; LineKey {job.line_key}; JobId {job.id}'),
        )
        rec = await client.create_journal_entry(rec_payload)
        rec_je = rec.get('JournalEntry', rec)
        db.add(AccrualEntry(job_id=job.id, je_id=rec_je['Id'], je_type='recognition', je_date=rec_date, amount=rec_amount))

    job.status = 'Applied'
    job.reason = None
    job.parsed_start_date = start
    job.parsed_end_date = end
    job.months_count = months
    job.prepaid_account_ref = prepaid_ref
    job.schedule_hash = schedule_hash
    job.last_processed_at = datetime.utcnow()
    job.metadata_json = json.dumps({'source_doc_number': doc_number})
