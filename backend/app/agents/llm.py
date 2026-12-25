"""Google Gemini LLM client with native Multimodal PDF extraction,
structured Pydantic output, automatic model failover, and deterministic fallback when API key is unset.
"""

import re
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from pypdf import PdfReader

from app.agents.state import ExtractedInvoice, InvoiceLineItem
from app.config import settings


def _parse_idr_to_int(raw: str) -> int:
    digits = re.sub(r"[^\d]", "", raw)
    return int(digits) if digits else 0


def _fallback_parse_invoice_pdf(pdf_path: Path, sender_email: str = "") -> ExtractedInvoice:
    """Deterministic text extractor used only when GEMINI_API_KEY is not configured."""
    reader = PdfReader(str(pdf_path))
    full_text = "\n".join((p.extract_text() or "") for p in reader.pages)
    lines = [ln.strip() for ln in full_text.splitlines() if ln.strip()]

    inv_match = re.search(r"Nomor Invoice:\s*([A-Z0-9-]+)", full_text, re.IGNORECASE)
    po_match = re.search(r"Referensi PO:\s*([A-Z0-9-]+)", full_text, re.IGNORECASE)
    date_match = re.search(r"Tanggal:\s*([0-9-]+)", full_text, re.IGNORECASE)
    email_match = re.search(r"Email:\s*([^\s]+@[^\s]+)", full_text, re.IGNORECASE)
    vendor_match = re.search(r"INVOICE\s+[—-]\s+(.+)", full_text, re.IGNORECASE)

    invoice_number = inv_match.group(1) if inv_match else pdf_path.stem.split("_")[0]
    po_number = po_match.group(1) if po_match else ""
    vendor_name = vendor_match.group(1).strip() if vendor_match else "Unknown Vendor"
    vendor_email = email_match.group(1).strip() if email_match else sender_email
    invoice_date = date_match.group(1).strip() if date_match else ""

    items: list[InvoiceLineItem] = []
    item_pattern = re.compile(
        r"^(.+?)\s+(\d+)\s+(kg|pcs|unit|box|liter)\s+Rp\s*([\d.,]+)\s+Rp\s*([\d.,]+)$",
        re.IGNORECASE,
    )
    for ln in lines:
        m = item_pattern.match(ln)
        if m:
            qty = int(m.group(2))
            unit_price = _parse_idr_to_int(m.group(4))
            line_total = _parse_idr_to_int(m.group(5))
            items.append(
                InvoiceLineItem(
                    name=m.group(1).strip(),
                    qty=qty,
                    unit=m.group(3).lower(),
                    unit_price_idr=unit_price,
                    line_total_idr=line_total,
                )
            )

    def _find_money(label_regex: str) -> int:
        m = re.search(label_regex + r"\s+Rp\s*([\d.,]+)", full_text, re.IGNORECASE)
        return _parse_idr_to_int(m.group(1)) if m else 0

    subtotal = _find_money(r"Subtotal")
    discount = _find_money(r"Diskon")
    tax = _find_money(r"PPN\s*\(\d+%\)")
    grand_total = _find_money(r"TOTAL TAGIHAN")

    if subtotal == 0 and items:
        subtotal = sum(i.line_total_idr for i in items)

    return ExtractedInvoice(
        invoice_number=invoice_number,
        po_number=po_number,
        vendor_name=vendor_name,
        vendor_email=vendor_email,
        invoice_date=invoice_date,
        items=items,
        subtotal_idr=subtotal,
        discount_idr=discount,
        tax_idr=tax,
        grand_total_idr=grand_total,
        confidence_score=0.96 if items and grand_total > 0 else 0.7,
        extraction_notes="Extracted via local deterministic PDF parser (set GEMINI_API_KEY for Gemini 2.5 Flash Multimodal).",
    )


def extract_invoice_from_pdf(pdf_path: Path, sender_email: str = "") -> tuple[ExtractedInvoice, str]:
    """Extract structured invoice JSON from PDF using Gemini Multimodal (with model failover)."""
    if settings.has_gemini_key:
        client = genai.Client(api_key=settings.gemini_api_key)
        pdf_bytes = pdf_path.read_bytes()
        prompt = (
            "Ekstrak seluruh data dari dokumen Invoice PDF ini ke format JSON terstruktur. "
            "Pastikan semua nominal Rupiah dalam bilangan bulat integer tanpa titik/koma. "
            "Jangan koreksi angka yang salah di invoice—ekstrak persis apa yang tertulis di dokumen."
        )
        for model_name in settings.gemini_model_candidates:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=[
                        types.Part.from_bytes(data=pdf_bytes, mime_type="application/pdf"),
                        prompt,
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=ExtractedInvoice,
                        temperature=0.0,
                    ),
                )
                parsed = ExtractedInvoice.model_validate_json(response.text)
                if not parsed.vendor_email and sender_email:
                    parsed.vendor_email = sender_email
                return parsed, f"gemini:{model_name}"
            except Exception as exc:
                print(f"[LLM] Gemini invoice extraction failed on {model_name} ({exc}); trying next.")

    return _fallback_parse_invoice_pdf(pdf_path, sender_email=sender_email), "demo-deterministic"


def generate_grounded_reply(
    task_instruction: str,
    structured_facts: dict[str, Any],
    citations: list[dict[str, Any]],
    fallback_reply: str,
) -> tuple[str, str]:
    """Draft professional Indonesian B2B email strictly grounded on MCP facts & RAG citations."""
    if settings.has_gemini_key:
        import json

        client = genai.Client(api_key=settings.gemini_api_key)
        citation_text = "\n".join(
            f"- [{c['citation']}]: {c['content']}" for c in citations
        )
        facts_json = json.dumps(structured_facts, indent=2, ensure_ascii=False, default=str)
        prompt = f"""Anda adalah AI Operations & Finance Assistant untuk PT Nusantara Roastery.
Tugas: {task_instruction}

ATURAN KETAT (ANTI-HALUSINASI):
1. Gunakan HANYA angka dan fakta dari DATA TERVERIFIKASI di bawah ini. Dilarang mengarang angka, tanggal, atau pasal.
2. Wajib sebutkan nomor pasal (contoh: Pasal 6.3, Pasal 5.1, Pasal 4.2, Aturan 2.1) & halaman dokumen sumber jika mengacu pada kontrak atau SOP.
3. Jika ada tanggal jadwal pembayaran (seperti 2026-12-28), sertakan persis tanggal YYYY-MM-DD tersebut dalam teks.
4. Tulis dalam Bahasa Indonesia bisnis yang sopan, tegas, ringkas, dan siap kirim lewat email.
5. Jangan pernah membocorkan data atau nominal milik vendor lain, terutama jika access_denied=True.

DATA TERVERIFIKASI (MCP & DETERMINISTIC AUDITOR):
{facts_json}

KUTIPAN DOKUMEN (HYBRID RAG):
{citation_text}
"""
        for model_name in settings.gemini_model_candidates:
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.15),
                )
                text = (response.text or "").strip()
                if text:
                    return text, f"gemini:{model_name}"
            except Exception as exc:
                print(f"[LLM] Gemini reply generation failed on {model_name} ({exc}); trying next.")

    return fallback_reply, "demo-deterministic"
