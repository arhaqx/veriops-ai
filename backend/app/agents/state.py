"""Strict Pydantic schemas and LangGraph shared state definition."""

from typing import Any, Literal, TypedDict
from pydantic import BaseModel, Field


class InvoiceLineItem(BaseModel):
    name: str = Field(..., description="Item description on invoice")
    qty: int = Field(..., ge=0)
    unit: str = Field(default="pcs")
    unit_price_idr: int = Field(..., ge=0)
    line_total_idr: int = Field(..., ge=0)


class ExtractedInvoice(BaseModel):
    invoice_number: str
    po_number: str
    vendor_name: str
    vendor_email: str = ""
    invoice_date: str = ""
    items: list[InvoiceLineItem]
    subtotal_idr: int = 0
    discount_idr: int = 0
    tax_idr: int = 0
    grand_total_idr: int = 0
    confidence_score: float = Field(default=0.95, ge=0.0, le=1.0)
    extraction_notes: str = ""


class DiscrepancyItem(BaseModel):
    code: Literal[
        "QTY_MISMATCH",
        "PRICE_MISMATCH",
        "MISSING_CONTRACT_DISCOUNT",
        "ARITHMETIC_ERROR",
        "PO_NOT_FOUND",
        "UNKNOWN_ITEM",
        "HIGH_VALUE_THRESHOLD",
    ]
    severity: Literal["CRITICAL", "HIGH", "MEDIUM", "INFO"]
    item_name: str
    claimed_value: str
    expected_value: str
    impact_idr: int = 0
    explanation: str
    contract_clause: str = ""


class AuditResult(BaseModel):
    invoice_number: str
    po_number: str
    vendor_id: str | None = None
    vendor_name: str = ""
    claimed_subtotal_idr: int = 0
    claimed_discount_idr: int = 0
    claimed_tax_idr: int = 0
    claimed_total_idr: int = 0
    expected_subtotal_idr: int = 0
    expected_discount_idr: int = 0
    expected_tax_idr: int = 0
    expected_total_idr: int = 0
    overcharge_idr: int = 0
    discrepancies: list[DiscrepancyItem] = Field(default_factory=list)
    line_comparisons: list[dict[str, Any]] = Field(default_factory=list)
    policy_decision: Literal["AUTO_APPROVE", "HUMAN_REVIEW"] = "HUMAN_REVIEW"
    policy_reason: str = ""
    auto_approve_threshold_idr: int = 5_000_000


class VeriOpsState(TypedDict, total=False):
    # Input envelope
    run_id: str
    thread_id: str
    channel: str
    sender_email: str
    vendor_id: str | None
    vendor_name: str | None
    subject: str
    body: str
    attachment_path: str | None

    # Guardrail & routing
    guardrail_flagged: bool
    guardrail_reason: str | None
    route: str  # INVOICE_AUDIT | SUPPORT_DISPUTE | BLOCKED

    # Branch outputs
    extracted_invoice: dict[str, Any] | None
    audit_result: dict[str, Any] | None
    dispute_result: dict[str, Any] | None
    citations: list[dict[str, Any]]

    # Policy gate & output
    decision: str  # AUTO_APPROVE | AUTO_REPLY | HUMAN_REVIEW | BLOCKED
    status: str  # COMPLETED | AWAITING_HUMAN_REVIEW | BLOCKED_GUARDRAIL
    draft_response: str
    n8n_dispatched: bool
    n8n_response: dict[str, Any] | None

    # Observability trace
    trace_steps: list[dict[str, Any]]
    llm_mode: str
