"""VeriOps AI — Standalone Model Context Protocol (MCP) Server.

Exposes read-only enterprise ERP/AP database tools and Hybrid RAG search
over the standard MCP protocol (stdio / streamable HTTP) with strict vendor isolation.

Run standalone:
    uv run python -m app.mcp_server.server
"""

import json

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer  # type: ignore[no-redef]

from app.mcp_server.tools import (
    check_price_amendment,
    get_invoice_status,
    get_po_and_grn,
    get_policy_config,
    lookup_vendor_by_email,
)
from app.rag.retriever import hybrid_search

mcp = _MCPServer(
    "veriops-enterprise-mcp",
    instructions=(
        "Read-only enterprise tools for PT Nusantara Roastery AP & Vendor Operations. "
        "All invoice and contract queries enforce strict vendor_id tenant isolation."
    ),
)


@mcp.tool()
def mcp_lookup_vendor(sender_email: str) -> str:
    """Identify registered vendor profile and contract terms by official email."""
    res = lookup_vendor_by_email(sender_email)
    return json.dumps(res or {"found": False}, ensure_ascii=False)


@mcp.tool()
def mcp_get_po_and_grn(po_number: str, vendor_id: str | None = None) -> str:
    """Fetch Purchase Order items, prices, and warehouse GRN received quantities (read-only)."""
    return json.dumps(get_po_and_grn(po_number, vendor_id=vendor_id), ensure_ascii=False)


@mcp.tool()
def mcp_get_invoice_status(invoice_number: str, vendor_id: str) -> str:
    """Check invoice audit history and payment schedule strictly scoped to vendor_id."""
    return json.dumps(get_invoice_status(invoice_number, vendor_id=vendor_id), ensure_ascii=False)


@mcp.tool()
def mcp_check_price_amendment(vendor_id: str, item_keyword: str = "Arabica") -> str:
    """Verify whether an H-14 written price amendment has been approved by Operations Director."""
    return json.dumps(check_price_amendment(vendor_id, item_keyword=item_keyword), ensure_ascii=False)


@mcp.tool()
def mcp_search_contracts_and_sop(query: str, vendor_id: str | None = None, top_k: int = 3) -> str:
    """Hybrid Search (pgvector + BM25 RRF) across vendor contracts and Finance SOP with citations."""
    chunks = hybrid_search(query=query, vendor_id=vendor_id, top_k=top_k, mode="hybrid")
    return json.dumps(chunks, ensure_ascii=False)


@mcp.tool()
def mcp_get_policy_config() -> str:
    """Read Finance SOP policy thresholds (e.g., auto_approve_max_idr, tax_rate_percent)."""
    return json.dumps(get_policy_config(), ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
