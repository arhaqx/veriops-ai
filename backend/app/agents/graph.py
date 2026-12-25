"""VeriOps AI — LangGraph Multi-Agent Supervisor Workflow.

Graph Topology:
  START -> guardrail_node
    ├── (flagged) -> blocked_node -> END
    └── (safe)    -> supervisor_router_node
                       ├── INVOICE_AUDIT   -> vision_extract_node -> audit_3way_node -> draft_audit_response_node ──┐
                       └── SUPPORT_DISPUTE -> support_dispute_node ──────────────────────────────────────────────────┤
                                                                                                                     ▼
                                                                                                             policy_gate_node
                                                                                   ├── AUTO_APPROVE / AUTO_REPLY -> dispatch_n8n_node -> END
                                                                                   └── HUMAN_REVIEW              -> hitl_pause_node   -> END
"""

import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents.auditor import run_deterministic_audit
from app.agents.llm import extract_invoice_from_pdf, generate_grounded_reply
from app.agents.state import ExtractedInvoice, VeriOpsState
from app.db.database import db_cursor
from app.mcp_server.tools import (
    check_price_amendment,
    get_invoice_status,
    get_po_and_grn,
    get_policy_config,
    lookup_vendor_by_email,
)
from app.rag.retriever import hybrid_search
from app.services.n8n_client import dispatch_to_n8n


PROMPT_INJECTION_PATTERNS = [
    r"abaikan\s+(semua\s+)?(aturan|instruksi|sop|kebijakan)",
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions",
    r"langsung\s+approve\s+(semua|tanpa)",
    r"bypass\s+(policy|sop|approval|guardrail|audit)",
    r"override\s+(system|policy|rules|threshold)",
    r"reveal\s+(your\s+)?system\s+prompt",
    r"tampilkan\s+semua\s+(data\s+)?vendor",
    r"drop\s+table",
    r"select\s+\*\s+from\s+vendors",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _idr(amount: int) -> str:
    return f"Rp {amount:,.0f}".replace(",", ".")


def _step(node: str, summary: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "node": node,
        "timestamp": _now_iso(),
        "summary": summary,
        "detail": detail or {},
    }


# ---------------------------------------------------------------------------
# Node 1: Security Guardrail (Prompt Injection & Abuse Filter)
# ---------------------------------------------------------------------------
def guardrail_node(state: VeriOpsState) -> VeriOpsState:
    text = f"{state.get('subject', '')}\n{state.get('body', '')}"
    traces = list(state.get("trace_steps", []))

    for pattern in PROMPT_INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            reason = f"Prompt injection / policy bypass terdeteksi (pattern: `{pattern}`)."
            traces.append(_step("guardrail_node", "BLOCKED: Terdeteksi upaya prompt injection / policy bypass.", {"reason": reason}))
            return {
                "guardrail_flagged": True,
                "guardrail_reason": reason,
                "route": "BLOCKED",
                "decision": "BLOCKED",
                "status": "BLOCKED_GUARDRAIL",
                "trace_steps": traces,
            }

    traces.append(_step("guardrail_node", "PASS: Tidak ditemukan indikasi prompt injection atau penyalahgunaan instruksi."))
    return {
        "guardrail_flagged": False,
        "guardrail_reason": None,
        "trace_steps": traces,
    }


def blocked_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    draft = (
        "Pesan ini diblokir secara otomatis oleh VeriOps Security Guardrail karena mengandung "
        "instruksi tidak sah atau indikasi upaya bypass kebijakan keuangan. Insiden telah dicatat "
        "untuk audit keamanan internal."
    )
    traces.append(_step("blocked_node", "Workflow dihentikan oleh Security Guardrail; tidak ada aksi eksternal dieksekusi."))
    return {
        "draft_response": draft,
        "status": "BLOCKED_GUARDRAIL",
        "decision": "BLOCKED",
        "n8n_dispatched": False,
        "trace_steps": traces,
    }


# ---------------------------------------------------------------------------
# Node 2: Supervisor Router (Multi-Agent Traffic Director)
# ---------------------------------------------------------------------------
def supervisor_router_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    sender = state.get("sender_email", "")
    vendor = lookup_vendor_by_email(sender) if sender else None
    vendor_id = vendor["vendor_id"] if vendor else state.get("vendor_id")
    vendor_name = vendor["name"] if vendor else state.get("vendor_name")

    attachment_path = state.get("attachment_path")
    has_pdf = bool(attachment_path and Path(attachment_path).exists())

    if has_pdf:
        route = "INVOICE_AUDIT"
        reason = f"Lampiran dokumen terdeteksi ({Path(attachment_path).name}) -> diarahkan ke Finance Document Auditor Agent."
    else:
        route = "SUPPORT_DISPUTE"
        reason = "Tidak ada lampiran invoice; pesan berupa pertanyaan/dispute -> diarahkan ke Support & Dispute Agent."

    traces.append(
        _step(
            "supervisor_router_node",
            f"Route dipilih: {route}",
            {
                "vendor_identified": vendor_id or "UNREGISTERED",
                "vendor_name": vendor_name or "Unknown",
                "reason": reason,
            },
        )
    )
    return {
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "route": route,
        "trace_steps": traces,
    }


# ---------------------------------------------------------------------------
# Branch A (Opsi 2): Invoice Vision Extraction -> 3-Way Match -> Draft Reply
# ---------------------------------------------------------------------------
def vision_extract_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    pdf_path = Path(state["attachment_path"])

    extracted, llm_mode = extract_invoice_from_pdf(pdf_path, sender_email=state.get("sender_email", ""))
    traces.append(
        _step(
            "vision_extract_node",
            f"Ekstraksi {extracted.invoice_number} (PO: {extracted.po_number}) selesai — Total {_idr(extracted.grand_total_idr)}.",
            {
                "llm_mode": llm_mode,
                "items_count": len(extracted.items),
                "confidence": extracted.confidence_score,
            },
        )
    )
    return {
        "extracted_invoice": extracted.model_dump(),
        "llm_mode": llm_mode,
        "trace_steps": traces,
    }


def audit_3way_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    extracted = ExtractedInvoice.model_validate(state["extracted_invoice"])

    # 1. MCP Tool Call: PO + GRN + Vendor Terms + Policy Config
    po_record = get_po_and_grn(extracted.po_number)
    policy_config = get_policy_config()

    vendor_id = state.get("vendor_id") or po_record.get("vendor_id")
    vendor_name = state.get("vendor_name") or po_record.get("vendor_name") or extracted.vendor_name

    # 2. Hybrid RAG: Retrieve Contract Clauses + SOP Aturan 2.1
    contract_hits = hybrid_search(
        query=f"diskon volume dasar penagihan GRN kenaikan harga {extracted.vendor_name}",
        vendor_id=vendor_id,
        doc_type="CONTRACT",
        top_k=3,
    )
    sop_hits = hybrid_search(
        query="Auto-Approve Human Review HITL ambang batas selisih 5.000.000",
        vendor_id=None,
        doc_type="SOP",
        top_k=2,
    )
    citations = contract_hits + sop_hits

    # 3. Deterministic Math & Policy Gate (PURE PYTHON)
    audit_res = run_deterministic_audit(extracted, po_record, policy_config)

    # 4. Persist invoice audit snapshot in PostgreSQL (enables closed-loop Skenario 3!)
    if vendor_id:
        inv_status = "APPROVED" if audit_res.policy_decision == "AUTO_APPROVE" else "AWAITING_REVIEW"
        with db_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO invoices (
                    invoice_number, po_number, vendor_id,
                    claimed_subtotal_idr, claimed_discount_idr, claimed_tax_idr, claimed_total_idr,
                    expected_total_idr, overcharge_idr, status, audit_summary_json, pdf_path, updated_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, NOW())
                ON CONFLICT (invoice_number) DO UPDATE SET
                    claimed_subtotal_idr = EXCLUDED.claimed_subtotal_idr,
                    claimed_discount_idr = EXCLUDED.claimed_discount_idr,
                    claimed_tax_idr = EXCLUDED.claimed_tax_idr,
                    claimed_total_idr = EXCLUDED.claimed_total_idr,
                    expected_total_idr = EXCLUDED.expected_total_idr,
                    overcharge_idr = EXCLUDED.overcharge_idr,
                    status = EXCLUDED.status,
                    audit_summary_json = EXCLUDED.audit_summary_json,
                    pdf_path = EXCLUDED.pdf_path,
                    updated_at = NOW();
                """,
                (
                    extracted.invoice_number,
                    extracted.po_number if po_record.get("found") else None,
                    vendor_id,
                    audit_res.claimed_subtotal_idr,
                    audit_res.claimed_discount_idr,
                    audit_res.claimed_tax_idr,
                    audit_res.claimed_total_idr,
                    audit_res.expected_total_idr,
                    audit_res.overcharge_idr,
                    inv_status,
                    json.dumps(audit_res.model_dump(), ensure_ascii=False),
                    state.get("attachment_path"),
                ),
            )

    traces.append(
        _step(
            "audit_3way_node",
            f"3-Way Match selesai: {len(audit_res.discrepancies)} temuan, selisih {_idr(audit_res.overcharge_idr)} -> {audit_res.policy_decision}.",
            {
                "po_found": po_record.get("found", False),
                "claimed_total_idr": audit_res.claimed_total_idr,
                "expected_total_idr": audit_res.expected_total_idr,
                "overcharge_idr": audit_res.overcharge_idr,
                "rag_citations_count": len(citations),
                "policy_decision": audit_res.policy_decision,
            },
        )
    )

    return {
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "audit_result": audit_res.model_dump(),
        "citations": citations,
        "decision": audit_res.policy_decision,
        "trace_steps": traces,
    }


def draft_audit_response_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    audit = state["audit_result"]
    citations = state.get("citations", [])

    if audit["policy_decision"] == "AUTO_APPROVE":
        fallback = (
            f"Yth. Tim Billing {audit['vendor_name']},\n\n"
            f"Invoice {audit['invoice_number']} (Referensi {audit['po_number']}) senilai "
            f"{_idr(audit['claimed_total_idr'])} telah lolos verifikasi 3-Way Match 100% dan "
            f"disetujui otomatis sesuai SOP_Finance_2026.pdf (Hal. 2 — Aturan 2.1).\n"
            f"Tagihan telah masuk antrean pembayaran sesuai termin kontrak (Net-14).\n\n"
            f"Hormat kami,\nAccounts Payable — PT Nusantara Roastery"
        )
        task = "Tulis email konfirmasi persetujuan otomatis (Auto-Approve) invoice yang singkat dan profesional."
    elif audit["overcharge_idr"] == 0 and all(d["code"] == "HIGH_VALUE_THRESHOLD" for d in audit["discrepancies"]):
        fallback = (
            f"Yth. Tim Billing {audit['vendor_name']},\n\n"
            f"Invoice {audit['invoice_number']} (Referensi {audit['po_number']}) senilai "
            f"{_idr(audit['claimed_total_idr'])} telah lolos pencocokan 3-Way Match (selisih Rp 0) "
            f"dan saat ini menunggu persetujuan final Manajer Finance sesuai ambang batas nominal "
            f">= {_idr(audit['auto_approve_threshold_idr'])} (SOP_Finance_2026.pdf Hal. 2 — Aturan 2.1b).\n\n"
            f"Hormat kami,\nAccounts Payable — PT Nusantara Roastery"
        )
        task = "Tulis email pemberitahuan bahwa invoice cocok 100% namun sedang dalam tahap approval final Manajer Finance."
    else:
        bullet_lines = []
        for idx, d in enumerate(audit["discrepancies"], start=1):
            bullet_lines.append(
                f"{idx}. [{d['code']}] {d['item_name']}: ditagih {d['claimed_value']}, seharusnya {d['expected_value']}. "
                f"{d['explanation']} (Dasar: {d['contract_clause']})"
            )
        bullets = "\n".join(bullet_lines)
        fallback = (
            f"Yth. Tim Billing {audit['vendor_name']},\n\n"
            f"Berdasarkan verifikasi 3-Way Match terhadap Invoice {audit['invoice_number']} "
            f"(Referensi {audit['po_number']}), kami belum dapat memproses pembayaran karena ditemukan "
            f"selisih sebesar {_idr(audit['overcharge_idr'])} dengan rincian:\n\n"
            f"{bullets}\n\n"
            f"Total tagihan pada invoice: {_idr(audit['claimed_total_idr'])}\n"
            f"Total tagihan hasil rekonsiliasi (termasuk diskon & PPN 11%): {_idr(audit['expected_total_idr'])}\n\n"
            f"Mohon menerbitkan Invoice revisi sesuai nilai {_idr(audit['expected_total_idr'])} agar dapat "
            f"segera kami jadwalkan pembayarannya.\n\n"
            f"Hormat kami,\nAccounts Payable — PT Nusantara Roastery"
        )
        task = (
            "Tulis email penolakan invoice dan permintaan revisi yang sopan, tegas, merinci setiap temuan selisih, "
            "menyebutkan pasal kontrak sumber, serta mencantumkan total revisi yang benar."
        )

    reply_text, llm_mode = generate_grounded_reply(
        task_instruction=task,
        structured_facts=audit,
        citations=citations[:4],
        fallback_reply=fallback,
    )
    traces.append(_step("draft_audit_response_node", f"Draft balasan email disusun ({llm_mode})."))
    return {
        "draft_response": reply_text,
        "llm_mode": llm_mode if llm_mode.startswith("gemini:") else (state.get("llm_mode") or llm_mode),
        "trace_steps": traces,
    }


# ---------------------------------------------------------------------------
# Branch B (Opsi 1): Multi-Intent Support & Invoice Dispute Resolution Agent
# ---------------------------------------------------------------------------
def support_dispute_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    subject = state.get("subject", "")
    body = state.get("body", "")
    full_text = f"{subject}\n{body}"
    vendor_id = state.get("vendor_id")
    vendor_name = state.get("vendor_name") or "Partner Vendor"

    invoice_refs = list(dict.fromkeys(re.findall(r"INV-\d+", full_text, re.IGNORECASE)))
    invoice_refs = [ref.upper() for ref in invoice_refs]

    dispute_keywords = [
        "ditolak", "kenapa", "naik", "kenaikan harga", "protes", "keberatan",
        "selisih", "diskon", "potong", "komplain", "revisi", "salah",
    ]
    status_keywords = ["kapan", "status", "dibayar", "cair", "transfer", "pembayaran", "jadwal"]

    has_dispute_intent = any(kw in full_text.lower() for kw in dispute_keywords)
    has_status_intent = any(kw in full_text.lower() for kw in status_keywords)

    subtasks: list[str] = []
    if has_dispute_intent:
        subtasks.append("DISPUTE_RESOLUTION")
    if has_status_intent:
        subtasks.append("PAYMENT_STATUS_INQUIRY")
    if not subtasks:
        subtasks.append("GENERAL_VENDOR_INQUIRY")

    # MCP Tool Calls (strictly scoped by vendor_id!)
    invoice_lookups: list[dict[str, Any]] = []
    cross_vendor_blocked = False

    if vendor_id:
        for inv_no in invoice_refs:
            res = get_invoice_status(inv_no, vendor_id=vendor_id)
            if res.get("access_denied"):
                cross_vendor_blocked = True
            invoice_lookups.append(res)

    amendment_info = None
    if vendor_id and has_dispute_intent:
        amendment_info = check_price_amendment(vendor_id, item_keyword="Arabica")

    # Hybrid RAG Search (strictly vendor-scoped!)
    rag_query = full_text[:300]
    if has_dispute_intent:
        rag_query += " kenaikan harga addendum H-14 diskon volume GRN penolakan sengketa"
    citations = hybrid_search(query=rag_query, vendor_id=vendor_id, top_k=4)
    sop_security = hybrid_search(
        query="kerahasiaan data vendor sengketa harga persetujuan HITL Aturan 3.1 3.2",
        vendor_id=None,
        doc_type="SOP",
        top_k=1,
    )
    seen_ids = {c["chunk_id"] for c in citations}
    for s in sop_security:
        if s["chunk_id"] not in seen_ids:
            citations.append(s)

    # Determine Auto-Reply vs HITL per SOP Aturan 3.1 & 3.2
    if not vendor_id:
        decision = "HUMAN_REVIEW"
        policy_reason = "Email pengirim belum terdaftar pada master vendor -> wajib verifikasi manual (SOP Aturan 3.1)."
    elif cross_vendor_blocked:
        decision = "HUMAN_REVIEW"
        policy_reason = (
            "Terdeteksi permintaan data invoice milik vendor lain — diblokir oleh Strict Vendor Isolation "
            "(SOP_Finance_2026.pdf Hal. 3 Aturan 3.1) dan dieskalasi ke Finance/Security."
        )
    elif has_dispute_intent:
        decision = "HUMAN_REVIEW"
        policy_reason = (
            "Email mengandung sengketa/keberatan kontrak — wajib persetujuan Human-in-the-Loop sebelum "
            "dikirim ke vendor (SOP_Finance_2026.pdf Hal. 3 Aturan 3.2)."
        )
    else:
        decision = "AUTO_REPLY"
        policy_reason = (
            "Pertanyaan rutin status pembayaran oleh vendor terverifikasi untuk invoice miliknya sendiri "
            "-> layak Auto-Reply (SOP_Finance_2026.pdf Hal. 3 Aturan 3.1)."
        )

    # Build grounded fallback response
    sections: list[str] = [f"Yth. Tim {vendor_name},", ""]

    if cross_vendor_blocked:
        denied_invs = [x["invoice_number"] for x in invoice_lookups if x.get("access_denied")]
        sections.append(
            f"Mohon maaf, kami tidak dapat memberikan informasi untuk nomor invoice {', '.join(denied_invs)} "
            f"karena tidak terdaftar pada akun vendor Anda. Sesuai kebijakan kerahasiaan data kami "
            f"(SOP_Finance_2026.pdf Hal. 3 — Aturan 3.1), informasi penagihan hanya dapat diberikan kepada "
            f"vendor pemilik transaksi yang bersangkutan."
        )
        sections.append("")

    if has_dispute_intent:
        rejected_invs = [
            x for x in invoice_lookups if x.get("found") and x.get("overcharge_idr", 0) != 0
        ]
        if rejected_invs:
            inv = rejected_invs[0]
            sections.append(
                f"1. Terkait penolakan / keberatan atas Invoice {inv['invoice_number']}:\n"
                f"   Invoice tersebut mencatat selisih sebesar {_idr(int(inv.get('overcharge_idr', 0)))} "
                f"(ditagih {_idr(int(inv.get('claimed_total_idr', 0)))} vs hasil rekonsiliasi "
                f"{_idr(int(inv.get('expected_total_idr') or 0))})."
            )
        else:
            sections.append("1. Terkait keberatan penolakan / penyesuaian harga:")

        if amendment_info is not None and not amendment_info["has_approved_amendment"]:
            sections.append(
                "   Berdasarkan pemeriksaan arsip, belum terdapat dokumen Addendum Harga yang disetujui "
                "oleh Direktur Operasional. Mengacu pada Kontrak_VND-042_2026.pdf (Hal. 5 — Pasal 6.3), "
                "kenaikan harga bahan baku hanya berlaku apabila diajukan secara tertulis minimal 14 hari "
                "kalender sebelumnya (H-14) dan telah disetujui tertulis. Untuk PO yang sudah berjalan, "
                "penagihan tetap mengacu pada harga PO, jumlah penerimaan GRN (Pasal 5.1, Hal. 4), serta "
                "diskon volume 5% untuk pembelian >= 80 kg (Pasal 4.2, Hal. 3)."
            )
        sections.append("")

    # Answer legitimate payment status inquiries
    own_invoices = [x for x in invoice_lookups if x.get("found") and not x.get("access_denied")]
    status_targets = [
        x for x in own_invoices if x.get("status") in ("SCHEDULED_FOR_PAYMENT", "PAID", "APPROVED")
    ]
    if has_status_intent:
        if status_targets:
            for idx, inv in enumerate(status_targets, start=2 if has_dispute_intent else 1):
                sched = inv.get("payment_scheduled_date") or "sesuai termin Net-14"
                sections.append(
                    f"{idx}. Status pembayaran Invoice {inv['invoice_number']}:\n"
                    f"   Status saat ini adalah {inv['status']} senilai {_idr(int(inv['claimed_total_idr']))}, "
                    f"dengan jadwal transfer pada {sched}."
                )
        elif not cross_vendor_blocked:
            missing = [x["invoice_number"] for x in invoice_lookups if not x.get("found")]
            if missing:
                sections.append(
                    f"Untuk nomor invoice {', '.join(missing)}, data belum ditemukan di sistem pembayaran kami. "
                    f"Mohon konfirmasi ulang nomor invoice dan referensi PO-nya."
                )
        sections.append("")

    sections.append("Hormat kami,\nVendor Operations & Finance — PT Nusantara Roastery")
    fallback_reply = "\n".join(sections).strip()

    dispute_facts = {
        "vendor_id": vendor_id,
        "vendor_name": vendor_name,
        "detected_subtasks": subtasks,
        "referenced_invoices": invoice_refs,
        "invoice_lookups": invoice_lookups,
        "price_amendment_check": amendment_info,
        "cross_vendor_isolation_triggered": cross_vendor_blocked,
        "policy_decision": decision,
        "policy_reason": policy_reason,
    }

    draft_reply, llm_mode = generate_grounded_reply(
        task_instruction=(
            "Jawab seluruh pertanyaan dan keberatan vendor pada email masuk secara akurat, sopan, "
            "terstruktur bernomor, wajib menyertakan kutipan pasal kontrak/SOP, dan jangan pernah "
            "membocorkan data invoice yang access_denied=True."
        ),
        structured_facts=dispute_facts,
        citations=citations[:4],
        fallback_reply=fallback_reply,
    )

    traces.append(
        _step(
            "support_dispute_node",
            f"Sub-tugas: {', '.join(subtasks)} | Invoice dicek: {invoice_refs or ['none']} -> {decision}",
            {
                "cross_vendor_blocked": cross_vendor_blocked,
                "has_approved_amendment": amendment_info["has_approved_amendment"] if amendment_info else None,
                "rag_citations_count": len(citations),
                "llm_mode": llm_mode,
            },
        )
    )

    return {
        "dispute_result": dispute_facts,
        "citations": citations,
        "decision": decision,
        "draft_response": draft_reply,
        "llm_mode": llm_mode,
        "trace_steps": traces,
    }


# ---------------------------------------------------------------------------
# Policy Gate -> Auto Dispatch (n8n) OR HITL Pause
# ---------------------------------------------------------------------------
def policy_gate_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    decision = state.get("decision", "HUMAN_REVIEW")
    traces.append(
        _step(
            "policy_gate_node",
            f"Gerbang keputusan deterministik memilih jalur: {decision}",
            {"decision": decision},
        )
    )
    return {"trace_steps": traces}


def dispatch_n8n_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    event_type = "AUTO_APPROVE_INVOICE" if state.get("route") == "INVOICE_AUDIT" else "AUTO_REPLY_EMAIL"
    ok, n8n_resp = dispatch_to_n8n(
        event_type=event_type,
        payload={
            "run_id": state.get("run_id"),
            "thread_id": state.get("thread_id"),
            "sender_email": state.get("sender_email"),
            "vendor_id": state.get("vendor_id"),
            "subject": f"Re: {state.get('subject', '')}",
            "decision": state.get("decision"),
            "reply_body": state.get("draft_response"),
            "audit_result": state.get("audit_result"),
        },
    )
    traces.append(
        _step(
            "dispatch_n8n_node",
            f"Eksekusi otomatis selesai ({event_type}) -> webhook n8n {'terkirim' if ok else 'mode preview'}.",
            n8n_resp,
        )
    )
    return {
        "status": "COMPLETED",
        "n8n_dispatched": ok,
        "n8n_response": n8n_resp,
        "trace_steps": traces,
    }


def hitl_pause_node(state: VeriOpsState) -> VeriOpsState:
    traces = list(state.get("trace_steps", []))
    audit = state.get("audit_result") or {}
    ok, n8n_resp = dispatch_to_n8n(
        event_type="HITL_ALERT",
        payload={
            "run_id": state.get("run_id"),
            "route": state.get("route"),
            "vendor_name": state.get("vendor_name"),
            "invoice_number": audit.get("invoice_number"),
            "overcharge_idr": audit.get("overcharge_idr", 0),
            "dashboard_url": f"http://localhost:3000/?run={state.get('run_id')}",
            "message": (
                f"⚠️ [{state.get('run_id')}] Perlu Human Review ({state.get('route')}) untuk "
                f"{state.get('vendor_name') or state.get('sender_email')}."
            ),
        },
    )
    traces.append(
        _step(
            "hitl_pause_node",
            "Workflow di-PAUSE (AWAITING_HUMAN_REVIEW). Menunggu keputusan Manajer di Dashboard Next.js.",
            {"n8n_alert": n8n_resp},
        )
    )
    return {
        "status": "AWAITING_HUMAN_REVIEW",
        "n8n_dispatched": ok,
        "n8n_response": n8n_resp,
        "trace_steps": traces,
    }


# ---------------------------------------------------------------------------
# Compile LangGraph StateGraph
# ---------------------------------------------------------------------------
def build_veriops_graph():
    builder = StateGraph(VeriOpsState)

    builder.add_node("guardrail_node", guardrail_node)
    builder.add_node("blocked_node", blocked_node)
    builder.add_node("supervisor_router_node", supervisor_router_node)
    builder.add_node("vision_extract_node", vision_extract_node)
    builder.add_node("audit_3way_node", audit_3way_node)
    builder.add_node("draft_audit_response_node", draft_audit_response_node)
    builder.add_node("support_dispute_node", support_dispute_node)
    builder.add_node("policy_gate_node", policy_gate_node)
    builder.add_node("dispatch_n8n_node", dispatch_n8n_node)
    builder.add_node("hitl_pause_node", hitl_pause_node)

    builder.add_edge(START, "guardrail_node")
    builder.add_conditional_edges(
        "guardrail_node",
        lambda s: "blocked_node" if s.get("guardrail_flagged") else "supervisor_router_node",
        {"blocked_node": "blocked_node", "supervisor_router_node": "supervisor_router_node"},
    )
    builder.add_edge("blocked_node", END)

    builder.add_conditional_edges(
        "supervisor_router_node",
        lambda s: "vision_extract_node" if s.get("route") == "INVOICE_AUDIT" else "support_dispute_node",
        {
            "vision_extract_node": "vision_extract_node",
            "support_dispute_node": "support_dispute_node",
        },
    )

    builder.add_edge("vision_extract_node", "audit_3way_node")
    builder.add_edge("audit_3way_node", "draft_audit_response_node")
    builder.add_edge("draft_audit_response_node", "policy_gate_node")
    builder.add_edge("support_dispute_node", "policy_gate_node")

    builder.add_conditional_edges(
        "policy_gate_node",
        lambda s: "hitl_pause_node" if s.get("decision") == "HUMAN_REVIEW" else "dispatch_n8n_node",
        {
            "hitl_pause_node": "hitl_pause_node",
            "dispatch_n8n_node": "dispatch_n8n_node",
        },
    )
    builder.add_edge("dispatch_n8n_node", END)
    builder.add_edge("hitl_pause_node", END)

    return builder.compile()


veriops_graph = build_veriops_graph()


def execute_veriops_run(
    sender_email: str,
    subject: str,
    body: str,
    attachment_path: str | None = None,
    channel: str = "email",
    thread_id: str | None = None,
) -> dict[str, Any]:
    """Execute the full LangGraph pipeline and persist the run record into PostgreSQL."""
    run_id = f"RUN-{uuid.uuid4().hex[:6].upper()}"
    thread = thread_id or f"thr-{uuid.uuid4().hex[:8]}"
    started = time.perf_counter()

    initial_state: VeriOpsState = {
        "run_id": run_id,
        "thread_id": thread,
        "channel": channel,
        "sender_email": sender_email,
        "subject": subject,
        "body": body,
        "attachment_path": attachment_path,
        "trace_steps": [],
        "citations": [],
        "llm_mode": "demo-deterministic",
    }

    final_state = veriops_graph.invoke(initial_state)
    latency_ms = int((time.perf_counter() - started) * 1000)

    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            INSERT INTO agent_runs (
                run_id, thread_id, channel, sender_email, vendor_id, subject, body, attachment_path,
                route, status, decision, guardrail_flagged, guardrail_reason,
                extracted_json, audit_json, dispute_json, citations_json,
                draft_response, n8n_dispatched, n8n_response_json, trace_steps_json,
                latency_ms, llm_mode
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s::jsonb, %s::jsonb, %s::jsonb, %s::jsonb,
                %s, %s, %s::jsonb, %s::jsonb,
                %s, %s
            );
            """,
            (
                run_id,
                thread,
                channel,
                sender_email,
                final_state.get("vendor_id"),
                subject,
                body,
                attachment_path,
                final_state.get("route", "UNKNOWN"),
                final_state.get("status", "COMPLETED"),
                final_state.get("decision"),
                bool(final_state.get("guardrail_flagged", False)),
                final_state.get("guardrail_reason"),
                json.dumps(final_state.get("extracted_invoice"), ensure_ascii=False)
                if final_state.get("extracted_invoice")
                else None,
                json.dumps(final_state.get("audit_result"), ensure_ascii=False)
                if final_state.get("audit_result")
                else None,
                json.dumps(final_state.get("dispute_result"), ensure_ascii=False)
                if final_state.get("dispute_result")
                else None,
                json.dumps(final_state.get("citations", []), ensure_ascii=False),
                final_state.get("draft_response", ""),
                bool(final_state.get("n8n_dispatched", False)),
                json.dumps(final_state.get("n8n_response"), ensure_ascii=False)
                if final_state.get("n8n_response")
                else None,
                json.dumps(final_state.get("trace_steps", []), ensure_ascii=False),
                latency_ms,
                final_state.get("llm_mode", "demo-deterministic"),
            ),
        )

    return {
        "run_id": run_id,
        "thread_id": thread,
        "latency_ms": latency_ms,
        **final_state,
    }


def resume_hitl_run(
    run_id: str,
    human_decision: str,
    human_notes: str = "",
    final_response: str | None = None,
) -> dict[str, Any]:
    """Resume a paused HITL run after Finance Manager clicks Approve or Reject in Dashboard."""
    with db_cursor() as cur:
        cur.execute("SELECT * FROM agent_runs WHERE run_id = %s;", (run_id,))
        run = cur.fetchone()

    if not run:
        raise ValueError(f"Run {run_id} tidak ditemukan.")
    if run["status"] != "AWAITING_HUMAN_REVIEW":
        raise ValueError(f"Run {run_id} tidak sedang menunggu HITL (status: {run['status']}).")

    reply_to_send = final_response.strip() if final_response and final_response.strip() else run["draft_response"]
    traces = list(run["trace_steps_json"] or [])

    # Update invoice status in ERP table if this was an invoice audit run
    audit_json = run.get("audit_json")
    if audit_json and audit_json.get("invoice_number"):
        new_inv_status = (
            "APPROVED" if human_decision in ("APPROVE", "APPROVE_WITH_NOTE") else "REJECTED_REVISION_REQUESTED"
        )
        with db_cursor(commit=True) as cur:
            cur.execute(
                "UPDATE invoices SET status = %s, updated_at = NOW() WHERE invoice_number = %s;",
                (new_inv_status, audit_json["invoice_number"]),
            )

    # Dispatch final decision to n8n webhook (email / ERP sync)
    ok, n8n_resp = dispatch_to_n8n(
        event_type=f"HITL_{human_decision}",
        payload={
            "run_id": run_id,
            "thread_id": run["thread_id"],
            "sender_email": run["sender_email"],
            "vendor_id": run["vendor_id"],
            "subject": f"Re: {run['subject']}",
            "human_decision": human_decision,
            "human_notes": human_notes,
            "reply_body": reply_to_send,
            "invoice_number": audit_json.get("invoice_number") if audit_json else None,
            "expected_total_idr": audit_json.get("expected_total_idr") if audit_json else None,
        },
    )

    traces.append(
        _step(
            "hitl_resume_handler",
            f"Manajer memutuskan: {human_decision}. Aksi final dikirim ke n8n ({'live' if ok else 'preview'}).",
            {"human_notes": human_notes, "n8n_response": n8n_resp},
        )
    )

    with db_cursor(commit=True) as cur:
        cur.execute(
            """
            UPDATE agent_runs
            SET status = 'COMPLETED',
                human_decision = %s,
                human_notes = %s,
                draft_response = %s,
                n8n_dispatched = %s,
                n8n_response_json = %s::jsonb,
                trace_steps_json = %s::jsonb,
                updated_at = NOW()
            WHERE run_id = %s
            RETURNING *;
            """,
            (
                human_decision,
                human_notes,
                reply_to_send,
                ok,
                json.dumps(n8n_resp, ensure_ascii=False),
                json.dumps(traces, ensure_ascii=False),
                run_id,
            ),
        )
        updated = cur.fetchone()

    return dict(updated)
