"""Initial migration - create all tables.

Revision ID: 001_initial
Revises:
Create Date: 2026-11-28 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON, JSONB

# revision identifiers, used by Alembic.
revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create cases table
    op.create_table(
        'cases',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('case_id', sa.String(50), nullable=False),
        sa.Column('society', sa.String(100), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='draft'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('case_id'),
    )
    op.create_index('ix_cases_status_created', 'cases', ['status', 'created_at'])
    op.create_index('ix_cases_society', 'cases', ['society'])

    # Create documents table
    op.create_table(
        'documents',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('doc_id', sa.String(50), nullable=False),
        sa.Column('case_id', sa.String(50), nullable=False),
        sa.Column('file_ref', sa.String(500), nullable=False),
        sa.Column('original_filename', sa.String(255), nullable=False),
        sa.Column('mime_type', sa.String(100), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('doc_type', sa.String(20), nullable=False, server_default='unknown'),
        sa.Column('page_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('ocr_backend', sa.String(50), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='queued'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(['case_id'], ['cases.case_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('doc_id'),
    )
    op.create_index('ix_documents_case_status', 'documents', ['case_id', 'status'])
    op.create_index('ix_documents_type', 'documents', ['doc_type'])

    # Create extracted_records table
    op.create_table(
        'extracted_records',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('record_id', sa.String(50), nullable=False),
        sa.Column('doc_id', sa.String(50), nullable=False),
        sa.Column('fields', JSONB(), nullable=False, server_default='{}'),
        sa.Column('confidences', JSONB(), nullable=False, server_default='{}'),
        sa.Column('corrected_fields', JSONB(), nullable=False, server_default='{}'),
        sa.ForeignKeyConstraint(['doc_id'], ['documents.doc_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('record_id'),
    )
    op.create_index('ix_extracted_records_doc', 'extracted_records', ['doc_id'])

    # Create flags table
    op.create_table(
        'flags',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('flag_id', sa.String(50), nullable=False),
        sa.Column('case_id', sa.String(50), nullable=False),
        sa.Column('rule_id', sa.String(50), nullable=False),
        sa.Column('severity', sa.String(10), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('evidence', JSONB(), nullable=False, server_default='{}'),
        sa.Column('confidence', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('suggested_next_step', sa.Text(), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='open'),
        sa.Column('user_feedback', sa.String(20), nullable=True),
        sa.ForeignKeyConstraint(['case_id'], ['cases.case_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('flag_id'),
    )
    op.create_index('ix_flags_case_severity', 'flags', ['case_id', 'severity'])
    op.create_index('ix_flags_rule', 'flags', ['rule_id'])
    op.create_index('ix_flags_status', 'flags', ['status'])

    # Create rule_results table
    op.create_table(
        'rule_results',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('case_id', sa.String(50), nullable=False),
        sa.Column('rule_id', sa.String(50), nullable=False),
        sa.Column('result', sa.String(20), nullable=False),
        sa.Column('details', sa.String(500), nullable=True),
        sa.Column('fields_compared', sa.String(500), nullable=True),
        sa.ForeignKeyConstraint(['case_id'], ['cases.case_id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('case_id', 'rule_id', name='uq_rule_results_case_rule'),
    )
    op.create_index('ix_rule_results_result', 'rule_results', ['result'])

    # Create knowledge_docs table
    op.create_table(
        'knowledge_docs',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('kb_id', sa.String(50), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('source', sa.String(500), nullable=True),
        sa.Column('language', sa.String(10), nullable=False, server_default='en'),
        sa.Column('society', sa.String(100), nullable=True),
        sa.Column('version', sa.String(50), nullable=True),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('chunk_count', sa.Integer(), nullable=False, server_default='0'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('kb_id'),
    )
    op.create_index('ix_knowledge_docs_language', 'knowledge_docs', ['language'])
    op.create_index('ix_knowledge_docs_society', 'knowledge_docs', ['society'])

    # Create audit_logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('log_id', sa.String(50), nullable=False),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('case_id', sa.String(50), nullable=True),
        sa.Column('user_id', sa.String(50), nullable=True),
        sa.Column('details', JSONB(), nullable=False, server_default='{}'),
        sa.Column('ip_address', sa.String(45), nullable=True),
        sa.Column('user_agent', sa.String(500), nullable=True),
        sa.ForeignKeyConstraint(['case_id'], ['cases.case_id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('log_id'),
    )
    op.create_index('ix_audit_logs_case', 'audit_logs', ['case_id'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_created', 'audit_logs', ['created_at'])


def downgrade() -> None:
    op.drop_table('audit_logs')
    op.drop_table('knowledge_docs')
    op.drop_table('rule_results')
    op.drop_table('flags')
    op.drop_table('extracted_records')
    op.drop_table('documents')
    op.drop_table('cases')