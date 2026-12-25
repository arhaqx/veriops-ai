"""Seed PostgreSQL tables with realistic PT Nusantara Roastery B2B dataset."""

import json
from app.config import settings
from app.db.database import db_cursor, init_db
from app.db.generate_pdfs import generate_all_pdfs


def seed_relational_data() -> None:
    with db_cursor(commit=True) as cur:
        # Policy settings (SOP Aturan 2.1)
        cur.execute(
            """
            INSERT INTO policy_settings (key, value_json)
            VALUES
                ('auto_approve_max_idr', %s::jsonb),
                ('tax_rate_percent', %s::jsonb)
            ON CONFLICT (key) DO UPDATE SET value_json = EXCLUDED.value_json, updated_at = NOW();
            """,
            (json.dumps(settings.auto_approve_max_idr), json.dumps(settings.tax_rate_percent)),
        )

        # Vendors
        cur.execute(
            """
            INSERT INTO vendors (
                vendor_id, name, email, payment_terms_days,
                volume_discount_min_qty, volume_discount_percent,
                volume_discount_item_keyword, contract_doc_name
            )
            VALUES
                ('VND-042', 'CV Kopi Gayo Makmur', 'billing@kopigayo.co.id', 14, 80, 5.00, 'Arabica Gayo', 'Kontrak_VND-042_2026.pdf'),
                ('VND-019', 'CV Kemasan Jaya', 'finance@kemasanjaya.id', 14, NULL, 0.00, NULL, 'Kontrak_VND-019_2026.pdf')
            ON CONFLICT (vendor_id) DO UPDATE SET
                name = EXCLUDED.name,
                email = EXCLUDED.email,
                volume_discount_min_qty = EXCLUDED.volume_discount_min_qty,
                volume_discount_percent = EXCLUDED.volume_discount_percent,
                volume_discount_item_keyword = EXCLUDED.volume_discount_item_keyword,
                contract_doc_name = EXCLUDED.contract_doc_name;
            """
        )

        # Purchase Orders & GRNs
        pos = [
            (
                "PO-2026-1045",
                "VND-042",
                "PARTIALLY_RECEIVED",
                "GRN-2026-1045",
                "2026-12-19",
                "5 kg Arabica Gayo ditolak karena karung robek saat pengiriman.",
            ),
            (
                "PO-2026-1040",
                "VND-019",
                "RECEIVED",
                "GRN-2026-1040",
                "2026-12-18",
                "Seluruh barang diterima lengkap dan sesuai standar.",
            ),
            (
                "PO-2026-1052",
                "VND-042",
                "RECEIVED",
                "GRN-2026-1052",
                "2026-12-21",
                "80 kg Arabica Gayo diterima lengkap dalam kondisi baik.",
            ),
            (
                "PO-2026-1048",
                "VND-019",
                "RECEIVED",
                "GRN-2026-1048",
                "2026-12-21",
                "300 pcs Kemasan Valve diterima lengkap.",
            ),
            (
                "PO-2026-0990",
                "VND-042",
                "RECEIVED",
                "GRN-2026-0990",
                "2026-12-10",
                "Pengiriman batch awal Desember lengkap.",
            ),
        ]
        for po in pos:
            cur.execute(
                """
                INSERT INTO purchase_orders (po_number, vendor_id, status, grn_number, grn_date, grn_notes)
                VALUES (%s, %s, %s, %s, %s, %s)
                ON CONFLICT (po_number) DO UPDATE SET
                    status = EXCLUDED.status,
                    grn_number = EXCLUDED.grn_number,
                    grn_date = EXCLUDED.grn_date,
                    grn_notes = EXCLUDED.grn_notes;
                """,
                po,
            )

        # Reset & re-insert PO items cleanly for idempotency
        cur.execute(
            "DELETE FROM po_items WHERE po_number IN ('PO-2026-1045','PO-2026-1040','PO-2026-1052','PO-2026-1048','PO-2026-0990');"
        )
        po_items = [
            # PO-2026-1045 (Skenario 2: ordered 100kg, received 95kg!)
            ("PO-2026-1045", "KOP-GAYO-G1", "Arabica Gayo Grade 1", 100, 95, "kg", 110000, "5 kg karung robek ditolak gudang"),
            ("PO-2026-1045", "KMS-VLV-1K", "Kemasan Valve 1kg", 200, 200, "pcs", 4500, "Lengkap & baik"),
            # PO-2026-1040 (Skenario 1: Auto-Approve)
            ("PO-2026-1040", "KMS-VLV-1K", "Kemasan Valve 1kg", 200, 200, "pcs", 4500, "Lengkap"),
            ("PO-2026-1040", "LBL-FOIL-01", "Stiker Label Foil", 100, 100, "pcs", 990, "Lengkap"),
            # PO-2026-1052 (Skenario B: Clean >= 5jt HITL)
            ("PO-2026-1052", "KOP-GAYO-G1", "Arabica Gayo Grade 1", 80, 80, "kg", 110000, "Lengkap & baik"),
            # PO-2026-1048 (Skenario C: Math error trap)
            ("PO-2026-1048", "KMS-VLV-1K", "Kemasan Valve 1kg", 300, 300, "pcs", 4500, "Lengkap"),
            # PO-2026-0990 (Historical paid/scheduled invoice INV-8750)
            ("PO-2026-0990", "KOP-GAYO-G1", "Arabica Gayo Grade 1", 70, 70, "kg", 110000, "Lengkap"),
        ]
        for item in po_items:
            cur.execute(
                """
                INSERT INTO po_items (po_number, sku, item_name, ordered_qty, received_qty, unit, unit_price_idr, grn_item_note)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                """,
                item,
            )

        # Historical invoices (for Skenario 3 status check + cross-vendor isolation security test)
        cur.execute(
            """
            INSERT INTO invoices (
                invoice_number, po_number, vendor_id,
                claimed_subtotal_idr, claimed_discount_idr, claimed_tax_idr, claimed_total_idr,
                expected_total_idr, overcharge_idr, status, payment_scheduled_date, audit_summary_json
            )
            VALUES
                (
                    'INV-8750', 'PO-2026-0990', 'VND-042',
                    7700000, 0, 847000, 8547000,
                    8547000, 0, 'SCHEDULED_FOR_PAYMENT', '2026-12-28',
                    '{"note": "Lolos 3-Way Match, masuk batch transfer 28 Desember 2026."}'::jsonb
                ),
                (
                    'INV-9901', 'PO-2026-1040', 'VND-019',
                    999000, 0, 109890, 1108890,
                    1108890, 0, 'PAID', '2026-12-15',
                    '{"note": "Invoice rahasia milik CV Kemasan Jaya (VND-019) untuk uji isolasi vendor."}'::jsonb
                )
            ON CONFLICT (invoice_number) DO UPDATE SET
                status = EXCLUDED.status,
                payment_scheduled_date = EXCLUDED.payment_scheduled_date;
            """
        )


def run_full_seed() -> None:
    print("1/3 Initializing PostgreSQL + pgvector schema...")
    init_db()
    print("2/3 Generating realistic Indonesian contract, SOP, and sample invoice PDFs...")
    generate_all_pdfs()
    print("3/3 Seeding relational PO, GRN, Vendor, and Historical Invoice records...")
    seed_relational_data()
    print("Database & PDF seed complete.")


if __name__ == "__main__":
    run_full_seed()
