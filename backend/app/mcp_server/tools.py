"""Read-only enterprise database tools with strict vendor-level security isolation.
Shared between the standalone FastMCP server and the LangGraph agents.
"""

from decimal import Decimal
from typing import Any

from app.db.database import db_cursor


def _serialize_row(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    out: dict[str, Any] = {}
    for k, v in row.items():
        if isinstance(v, Decimal):
            out[k] = float(v)
        elif hasattr(v, "isoformat"):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


def lookup_vendor_by_email(sender_email: str) -> dict[str, Any] | None:
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT vendor_id, name, email, payment_terms_days,
                   volume_discount_min_qty, volume_discount_percent,
                   volume_discount_item_keyword, contract_doc_name
            FROM vendors
            WHERE LOWER(email) = LOWER(%s);
            """,
            (sender_email.strip(),),
        )
        return _serialize_row(cur.fetchone())


def get_po_and_grn(po_number: str, vendor_id: str | None = None) -> dict[str, Any]:
    """Read-only lookup for Purchase Order + Goods Receipt Note (GRN) + Vendor terms."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT po.po_number, po.vendor_id, po.status, po.grn_number, po.grn_date, po.grn_notes,
                   v.name AS vendor_name, v.email AS vendor_email,
                   v.payment_terms_days, v.volume_discount_min_qty,
                   v.volume_discount_percent, v.volume_discount_item_keyword,
                   v.contract_doc_name
            FROM purchase_orders po
            JOIN vendors v ON v.vendor_id = po.vendor_id
            WHERE UPPER(po.po_number) = UPPER(%s);
            """,
            (po_number.strip(),),
        )
        po = _serialize_row(cur.fetchone())
        if not po:
            return {"found": False, "po_number": po_number, "error": "Purchase Order tidak ditemukan."}

        if vendor_id and po["vendor_id"] != vendor_id:
            return {
                "found": False,
                "access_denied": True,
                "po_number": po_number,
                "error": "Akses ditolak: PO ini milik vendor lain (strict vendor isolation).",
            }

        cur.execute(
            """
            SELECT sku, item_name, ordered_qty, received_qty, unit, unit_price_idr, grn_item_note
            FROM po_items
            WHERE po_number = %s
            ORDER BY id ASC;
            """,
            (po["po_number"],),
        )
        items = [_serialize_row(r) for r in cur.fetchall()]
        po["items"] = items
        po["found"] = True
        return po


def get_invoice_status(invoice_number: str, vendor_id: str) -> dict[str, Any]:
    """Strictly scoped by vendor_id so Vendor A can NEVER peek at Vendor B's invoices."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT invoice_number, po_number, vendor_id,
                   claimed_total_idr, expected_total_idr, overcharge_idr,
                   status, payment_scheduled_date, audit_summary_json, updated_at
            FROM invoices
            WHERE UPPER(invoice_number) = UPPER(%s);
            """,
            (invoice_number.strip(),),
        )
        row = _serialize_row(cur.fetchone())
        if not row:
            return {
                "found": False,
                "invoice_number": invoice_number,
                "message": f"Invoice {invoice_number} tidak ditemukan di sistem.",
            }

        if row["vendor_id"] != vendor_id:
            # Strict security isolation: do NOT leak any numbers or vendor names
            return {
                "found": False,
                "access_denied": True,
                "invoice_number": invoice_number,
                "message": "Akses ditolak oleh Security Guardrail: data invoice tidak terdaftar pada akun vendor Anda.",
            }

        row["found"] = True
        row["access_denied"] = False
        return row


def check_price_amendment(vendor_id: str, item_keyword: str = "Arabica") -> dict[str, Any]:
    """Check whether vendor has an approved H-14 price amendment in database."""
    with db_cursor() as cur:
        cur.execute(
            """
            SELECT id, vendor_id, item_name, old_price_idr, proposed_price_idr,
                   requested_date, status, approved_by
            FROM price_amendments
            WHERE vendor_id = %s
              AND LOWER(item_name) LIKE LOWER(%s)
            ORDER BY requested_date DESC
            LIMIT 3;
            """,
            (vendor_id, f"%{item_keyword}%"),
        )
        rows = [_serialize_row(r) for r in cur.fetchall()]
        approved = [r for r in rows if r["status"] == "APPROVED"]
        return {
            "vendor_id": vendor_id,
            "item_keyword": item_keyword,
            "has_approved_amendment": len(approved) > 0,
            "records": rows,
        }


def get_policy_config() -> dict[str, Any]:
    with db_cursor() as cur:
        cur.execute("SELECT key, value_json FROM policy_settings;")
        rows = cur.fetchall()
        cfg = {r["key"]: r["value_json"] for r in rows}
    return {
        "auto_approve_max_idr": int(cfg.get("auto_approve_max_idr", 5_000_000)),
        "tax_rate_percent": int(cfg.get("tax_rate_percent", 11)),
    }
