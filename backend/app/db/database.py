from contextlib import contextmanager
from typing import Iterator

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from app.config import settings


def get_connection(register_vec: bool = True) -> psycopg.Connection:
    conn = psycopg.connect(settings.database_url, row_factory=dict_row)
    if register_vec:
        try:
            register_vector(conn)
        except Exception:
            # Extension may not be created yet on initial bootstrap
            pass
    return conn


@contextmanager
def db_cursor(commit: bool = False) -> Iterator[psycopg.Cursor]:
    conn = get_connection(register_vec=True)
    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = f"""
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS vendors (
    vendor_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    payment_terms_days INTEGER NOT NULL DEFAULT 14,
    volume_discount_min_qty INTEGER DEFAULT NULL,
    volume_discount_percent NUMERIC(5,2) DEFAULT 0,
    volume_discount_item_keyword TEXT DEFAULT NULL,
    contract_doc_name TEXT DEFAULT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS purchase_orders (
    po_number TEXT PRIMARY KEY,
    vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
    status TEXT NOT NULL DEFAULT 'OPEN',
    grn_number TEXT,
    grn_date DATE,
    grn_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS po_items (
    id SERIAL PRIMARY KEY,
    po_number TEXT NOT NULL REFERENCES purchase_orders(po_number) ON DELETE CASCADE,
    sku TEXT NOT NULL,
    item_name TEXT NOT NULL,
    ordered_qty INTEGER NOT NULL,
    received_qty INTEGER NOT NULL,
    unit TEXT NOT NULL DEFAULT 'pcs',
    unit_price_idr BIGINT NOT NULL,
    grn_item_note TEXT
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_number TEXT PRIMARY KEY,
    po_number TEXT REFERENCES purchase_orders(po_number),
    vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
    claimed_subtotal_idr BIGINT NOT NULL DEFAULT 0,
    claimed_discount_idr BIGINT NOT NULL DEFAULT 0,
    claimed_tax_idr BIGINT NOT NULL DEFAULT 0,
    claimed_total_idr BIGINT NOT NULL DEFAULT 0,
    expected_total_idr BIGINT,
    overcharge_idr BIGINT DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'PENDING',
    payment_scheduled_date DATE,
    audit_summary_json JSONB,
    pdf_path TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS price_amendments (
    id SERIAL PRIMARY KEY,
    vendor_id TEXT NOT NULL REFERENCES vendors(vendor_id),
    item_name TEXT NOT NULL,
    old_price_idr BIGINT NOT NULL,
    proposed_price_idr BIGINT NOT NULL,
    requested_date DATE NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    approved_by TEXT
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id SERIAL PRIMARY KEY,
    doc_name TEXT NOT NULL,
    doc_type TEXT NOT NULL DEFAULT 'SOP',
    vendor_id TEXT,
    page_number INTEGER NOT NULL DEFAULT 1,
    section_title TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    embedding vector({settings.embedding_dimensions}),
    tsv tsvector GENERATED ALWAYS AS (
        to_tsvector('simple', coalesce(section_title, '') || ' ' || coalesce(content, ''))
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_tsv
    ON knowledge_chunks USING GIN (tsv);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_doc_vendor
    ON knowledge_chunks (doc_name, vendor_id);

CREATE TABLE IF NOT EXISTS agent_runs (
    run_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'email',
    sender_email TEXT NOT NULL,
    vendor_id TEXT,
    subject TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    attachment_path TEXT,
    route TEXT NOT NULL DEFAULT 'PENDING',
    status TEXT NOT NULL DEFAULT 'PROCESSING',
    decision TEXT,
    guardrail_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    guardrail_reason TEXT,
    extracted_json JSONB,
    audit_json JSONB,
    dispute_json JSONB,
    citations_json JSONB,
    draft_response TEXT,
    human_decision TEXT,
    human_notes TEXT,
    n8n_dispatched BOOLEAN NOT NULL DEFAULT FALSE,
    n8n_response_json JSONB,
    trace_steps_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    latency_ms INTEGER DEFAULT 0,
    llm_mode TEXT NOT NULL DEFAULT 'gemini',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS policy_settings (
    key TEXT PRIMARY KEY,
    value_json JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
"""


def init_db() -> None:
    conn = get_connection(register_vec=False)
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()
