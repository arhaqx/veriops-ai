"""Deterministic 3-Way Match Math & SOP Policy Gate Auditor.

PURE PYTHON ARITHMETIC — zero LLM math hallucination!
Compares Extracted Invoice JSON against:
  1. Purchase Order (PO) prices
  2. Warehouse Goods Receipt Note (GRN) received quantities
  3. Vendor Contract volume discount rules (Pasal 4.2 & 5.1)
  4. Internal arithmetic & 11% PPN consistency
  5. SOP Finance Aturan 2.1 (Auto-Approve vs Human-in-the-Loop threshold)
"""

from typing import Any

from app.agents.state import AuditResult, DiscrepancyItem, ExtractedInvoice


def _idr(amount: int) -> str:
    return f"Rp {amount:,.0f}".replace(",", ".")


def _find_matching_po_item(invoice_item_name: str, po_items: list[dict[str, Any]]) -> dict[str, Any] | None:
    inv_norm = invoice_item_name.lower().strip()
    for po_item in po_items:
        po_norm = po_item["item_name"].lower().strip()
        if inv_norm == po_norm or inv_norm in po_norm or po_norm in inv_norm:
            return po_item
    # Token overlap fallback
    inv_tokens = set(inv_norm.split())
    best_match = None
    best_overlap = 0
    for po_item in po_items:
        overlap = len(inv_tokens & set(po_item["item_name"].lower().split()))
        if overlap >= 2 and overlap > best_overlap:
            best_overlap = overlap
            best_match = po_item
    return best_match


def run_deterministic_audit(
    extracted: ExtractedInvoice,
    po_record: dict[str, Any],
    policy_config: dict[str, Any],
) -> AuditResult:
    auto_approve_max = int(policy_config.get("auto_approve_max_idr", 5_000_000))
    tax_rate = int(policy_config.get("tax_rate_percent", 11))

    discrepancies: list[DiscrepancyItem] = []
    line_comparisons: list[dict[str, Any]] = []

    if not po_record.get("found"):
        discrepancies.append(
            DiscrepancyItem(
                code="PO_NOT_FOUND",
                severity="CRITICAL",
                item_name=extracted.po_number or "N/A",
                claimed_value=extracted.po_number or "Kosong",
                expected_value="PO Resmi Terdaftar",
                impact_idr=extracted.grand_total_idr,
                explanation=po_record.get("error", "Purchase Order tidak ditemukan di database ERP."),
                contract_clause="Kontrak Pasal 2.1 / SOP Aturan 1.1",
            )
        )
        return AuditResult(
            invoice_number=extracted.invoice_number,
            po_number=extracted.po_number,
            vendor_name=extracted.vendor_name,
            claimed_subtotal_idr=extracted.subtotal_idr,
            claimed_discount_idr=extracted.discount_idr,
            claimed_tax_idr=extracted.tax_idr,
            claimed_total_idr=extracted.grand_total_idr,
            expected_total_idr=0,
            overcharge_idr=extracted.grand_total_idr,
            discrepancies=discrepancies,
            policy_decision="HUMAN_REVIEW",
            policy_reason="Purchase Order tidak ditemukan — wajib verifikasi manual Finance (SOP Aturan 1.1 & 2.1).",
            auto_approve_threshold_idr=auto_approve_max,
        )

    po_items = po_record.get("items", [])
    discount_min_qty = po_record.get("volume_discount_min_qty")
    discount_pct = float(po_record.get("volume_discount_percent") or 0)
    discount_keyword = (po_record.get("volume_discount_item_keyword") or "").lower().strip()
    contract_doc = po_record.get("contract_doc_name") or "Kontrak Vendor"

    expected_subtotal = 0
    expected_discount = 0

    # 1. Compare every claimed line item against PO price & GRN received qty
    for inv_item in extracted.items:
        po_item = _find_matching_po_item(inv_item.name, po_items)
        if not po_item:
            discrepancies.append(
                DiscrepancyItem(
                    code="UNKNOWN_ITEM",
                    severity="CRITICAL",
                    item_name=inv_item.name,
                    claimed_value=f"{inv_item.qty} {inv_item.unit} @ {_idr(inv_item.unit_price_idr)}",
                    expected_value="Tidak ada pada PO",
                    impact_idr=inv_item.line_total_idr,
                    explanation=f"Item '{inv_item.name}' tidak tercantum dalam {extracted.po_number}.",
                    contract_clause="SOP_Finance_2026.pdf Hal. 1 (Aturan 1.1)",
                )
            )
            line_comparisons.append(
                {
                    "item_name": inv_item.name,
                    "po_qty": 0,
                    "grn_qty": 0,
                    "claimed_qty": inv_item.qty,
                    "po_unit_price": 0,
                    "claimed_unit_price": inv_item.unit_price_idr,
                    "expected_line_total": 0,
                    "claimed_line_total": inv_item.line_total_idr,
                    "status": "MISMATCH",
                }
            )
            continue

        grn_qty = int(po_item["received_qty"])
        po_price = int(po_item["unit_price_idr"])
        expected_line_total = grn_qty * po_price
        expected_subtotal += expected_line_total

        item_ok = True

        # Check GRN qty (Pasal 5.1)
        if inv_item.qty != grn_qty:
            item_ok = False
            qty_diff = inv_item.qty - grn_qty
            discrepancies.append(
                DiscrepancyItem(
                    code="QTY_MISMATCH",
                    severity="CRITICAL",
                    item_name=po_item["item_name"],
                    claimed_value=f"{inv_item.qty} {inv_item.unit}",
                    expected_value=f"{grn_qty} {po_item['unit']} (GRN: {po_record.get('grn_number')})",
                    impact_idr=qty_diff * po_price,
                    explanation=(
                        f"Tagihan menagih {inv_item.qty} {inv_item.unit}, padahal gudang ({po_record.get('grn_number')}) "
                        f"hanya menerima baik {grn_qty} {po_item['unit']}. Catatan gudang: {po_item.get('grn_item_note') or '-'}."
                    ),
                    contract_clause=f"{contract_doc} Hal. 4 (Pasal 5.1 - Dasar Penagihan GRN)",
                )
            )

        # Check PO unit price (Pasal 4.1 & 6.1)
        if inv_item.unit_price_idr != po_price:
            item_ok = False
            price_diff = inv_item.unit_price_idr - po_price
            discrepancies.append(
                DiscrepancyItem(
                    code="PRICE_MISMATCH",
                    severity="CRITICAL",
                    item_name=po_item["item_name"],
                    claimed_value=_idr(inv_item.unit_price_idr),
                    expected_value=_idr(po_price),
                    impact_idr=price_diff * inv_item.qty,
                    explanation=(
                        f"Harga satuan ditagih {_idr(inv_item.unit_price_idr)}, melebihi harga PO {_idr(po_price)} "
                        f"tanpa Addendum Harga yang disetujui."
                    ),
                    contract_clause=f"{contract_doc} Hal. 3 & 5 (Pasal 4.1 & 6.3 - Kenaikan Harga)",
                )
            )

        # Check Volume Discount eligibility (Pasal 4.2)
        if (
            discount_min_qty is not None
            and discount_pct > 0
            and discount_keyword
            and discount_keyword in po_item["item_name"].lower()
            and grn_qty >= int(discount_min_qty)
        ):
            expected_discount += round(expected_line_total * discount_pct / 100)

        line_comparisons.append(
            {
                "item_name": po_item["item_name"],
                "po_qty": int(po_item["ordered_qty"]),
                "grn_qty": grn_qty,
                "claimed_qty": inv_item.qty,
                "po_unit_price": po_price,
                "claimed_unit_price": inv_item.unit_price_idr,
                "expected_line_total": expected_line_total,
                "claimed_line_total": inv_item.line_total_idr,
                "status": "MATCH" if item_ok else "MISMATCH",
            }
        )

    # 2. Validate contract volume discount
    if expected_discount > 0 and extracted.discount_idr < expected_discount:
        missing_disc = expected_discount - extracted.discount_idr
        discrepancies.append(
            DiscrepancyItem(
                code="MISSING_CONTRACT_DISCOUNT",
                severity="HIGH",
                item_name="Diskon Volume Kontrak",
                claimed_value=_idr(extracted.discount_idr),
                expected_value=_idr(expected_discount),
                impact_idr=missing_disc,
                explanation=(
                    f"Pembelian memenuhi syarat diskon volume {discount_pct:.0f}% (>= {discount_min_qty} kg), "
                    f"namun invoice hanya mencantumkan diskon {_idr(extracted.discount_idr)} "
                    f"(seharusnya {_idr(expected_discount)})."
                ),
                contract_clause=f"{contract_doc} Hal. 3 (Pasal 4.2 - Diskon Volume 5%)",
            )
        )

    # 3. Deterministic Expected Total & Supplier Internal Arithmetic Check
    expected_taxable = expected_subtotal - expected_discount
    expected_tax = round(expected_taxable * tax_rate / 100)
    expected_total = expected_taxable + expected_tax

    # Internal math consistency check on supplier's own claimed numbers
    claimed_lines_sum = sum(i.qty * i.unit_price_idr for i in extracted.items)
    claimed_calc_tax = round((claimed_lines_sum - extracted.discount_idr) * tax_rate / 100)
    claimed_calc_total = (claimed_lines_sum - extracted.discount_idr) + claimed_calc_tax
    if extracted.grand_total_idr != claimed_calc_total:
        math_diff = extracted.grand_total_idr - claimed_calc_total
        discrepancies.append(
            DiscrepancyItem(
                code="ARITHMETIC_ERROR",
                severity="CRITICAL",
                item_name="Perhitungan Total / PPN Invoice",
                claimed_value=_idr(extracted.grand_total_idr),
                expected_value=_idr(claimed_calc_total),
                impact_idr=math_diff,
                explanation=(
                    f"Kesalahan penjumlahan/PPN pada dokumen invoice: total tertera {_idr(extracted.grand_total_idr)}, "
                    f"padahal hasil hitung deterministik dari rincian item + PPN {tax_rate}% adalah {_idr(claimed_calc_total)} "
                    f"(selisih {_idr(math_diff)})."
                ),
                contract_clause="SOP_Finance_2026.pdf Hal. 2 (Aturan 2.1 - Akurasi PPN & Total)",
            )
        )

    overcharge_idr = extracted.grand_total_idr - expected_total

    # 4. SOP Finance Aturan 2.1 — Deterministic Policy Gate
    has_discrepancy = len(discrepancies) > 0 or overcharge_idr != 0
    is_high_value = extracted.grand_total_idr >= auto_approve_max

    if not has_discrepancy and not is_high_value:
        policy_decision = "AUTO_APPROVE"
        policy_reason = (
            f"Memenuhi seluruh syarat Auto-Approve (SOP_Finance_2026.pdf Hal. 2 Aturan 2.1): "
            f"selisih Rp 0, tidak ada pelanggaran kontrak, dan total {_idr(extracted.grand_total_idr)} "
            f"< batas {_idr(auto_approve_max)}."
        )
    else:
        policy_decision = "HUMAN_REVIEW"
        reasons = []
        if has_discrepancy:
            reasons.append(
                f"ditemukan {len(discrepancies)} temuan audit dengan selisih {_idr(overcharge_idr)}"
            )
        if is_high_value:
            reasons.append(
                f"total tagihan {_idr(extracted.grand_total_idr)} >= ambang batas {_idr(auto_approve_max)}"
            )
            if not has_discrepancy:
                discrepancies.append(
                    DiscrepancyItem(
                        code="HIGH_VALUE_THRESHOLD",
                        severity="INFO",
                        item_name="Ambang Batas Persetujuan Manajer",
                        claimed_value=_idr(extracted.grand_total_idr),
                        expected_value=f"< {_idr(auto_approve_max)} untuk Auto-Approve",
                        impact_idr=0,
                        explanation=(
                            "Data PO, GRN, diskon, dan PPN cocok 100% (selisih Rp 0), namun karena nominal "
                            f">= {_idr(auto_approve_max)}, wajib persetujuan Manajer Finance."
                        ),
                        contract_clause="SOP_Finance_2026.pdf Hal. 2 (Aturan 2.1b)",
                    )
                )
        policy_reason = (
            f"Wajib Human Review / HITL (SOP_Finance_2026.pdf Hal. 2 Aturan 2.1b): "
            + " dan ".join(reasons)
            + "."
        )

    return AuditResult(
        invoice_number=extracted.invoice_number,
        po_number=extracted.po_number,
        vendor_id=po_record.get("vendor_id"),
        vendor_name=po_record.get("vendor_name") or extracted.vendor_name,
        claimed_subtotal_idr=extracted.subtotal_idr,
        claimed_discount_idr=extracted.discount_idr,
        claimed_tax_idr=extracted.tax_idr,
        claimed_total_idr=extracted.grand_total_idr,
        expected_subtotal_idr=expected_subtotal,
        expected_discount_idr=expected_discount,
        expected_tax_idr=expected_tax,
        expected_total_idr=expected_total,
        overcharge_idr=overcharge_idr,
        discrepancies=discrepancies,
        line_comparisons=line_comparisons,
        policy_decision=policy_decision,
        policy_reason=policy_reason,
        auto_approve_threshold_idr=auto_approve_max,
    )
