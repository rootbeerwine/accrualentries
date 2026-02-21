"""initial schema"""
from alembic import op
import sqlalchemy as sa

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'companies',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('realm_id', sa.String(50), nullable=False, unique=True),
        sa.Column('access_token_encrypted', sa.Text(), nullable=False),
        sa.Column('refresh_token_encrypted', sa.Text(), nullable=False),
        sa.Column('token_expires_at', sa.DateTime(), nullable=True),
        sa.Column('token_updated_at', sa.DateTime(), nullable=False),
        sa.Column('prepaid_account_name', sa.String(100), nullable=False, server_default='Prepaid Expenses'),
        sa.Column('auto_create_prepaid', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_companies_realm_id', 'companies', ['realm_id'], unique=True)

    op.create_table(
        'accrual_jobs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=False),
        sa.Column('source_entity_type', sa.String(20), nullable=False),
        sa.Column('source_entity_id', sa.String(50), nullable=False),
        sa.Column('source_doc_number', sa.String(100), nullable=True),
        sa.Column('source_txn_date', sa.Date(), nullable=True),
        sa.Column('line_key', sa.String(120), nullable=False),
        sa.Column('line_index', sa.Integer(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('expense_account_ref', sa.String(50), nullable=True),
        sa.Column('prepaid_account_ref', sa.String(50), nullable=True),
        sa.Column('parsed_start_date', sa.Date(), nullable=True),
        sa.Column('parsed_end_date', sa.Date(), nullable=True),
        sa.Column('months_count', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('schedule_hash', sa.String(64), nullable=True),
        sa.Column('metadata_json', sa.Text(), nullable=True),
        sa.Column('last_processed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.UniqueConstraint('company_id', 'source_entity_type', 'source_entity_id', 'line_key', name='uq_job_line'),
    )
    op.create_index('ix_accrual_jobs_company_id', 'accrual_jobs', ['company_id'])

    op.create_table(
        'accrual_entries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('job_id', sa.Integer(), sa.ForeignKey('accrual_jobs.id'), nullable=False),
        sa.Column('je_id', sa.String(50), nullable=False),
        sa.Column('je_type', sa.String(20), nullable=False),
        sa.Column('je_date', sa.Date(), nullable=False),
        sa.Column('amount', sa.Numeric(14, 2), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_accrual_entries_job_id', 'accrual_entries', ['job_id'])
    op.create_index('ix_accrual_entries_je_id', 'accrual_entries', ['je_id'])

    op.create_table(
        'app_logs',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('company_id', sa.Integer(), sa.ForeignKey('companies.id'), nullable=True),
        sa.Column('level', sa.String(15), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table('app_logs')
    op.drop_index('ix_accrual_entries_je_id', table_name='accrual_entries')
    op.drop_index('ix_accrual_entries_job_id', table_name='accrual_entries')
    op.drop_table('accrual_entries')
    op.drop_index('ix_accrual_jobs_company_id', table_name='accrual_jobs')
    op.drop_table('accrual_jobs')
    op.drop_index('ix_companies_realm_id', table_name='companies')
    op.drop_table('companies')
