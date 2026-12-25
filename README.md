# VeriOps AI — Autonomous Vendor Ops, 3-Way Invoice Auditor & Dispute Resolution Engine

An enterprise-grade **Hybrid AI Operations Platform** combining **n8n Workflow Automation**, **LangGraph Multi-Agent Routing**, a **Read-Only Model Context Protocol (MCP) Server**, **Hybrid RAG (`pgvector` + PostgreSQL BM25 RRF + reranking)**, a **Deterministic 3-Way Match Math & Policy Gate Auditor**, **Human-in-the-Loop (HITL)** governance, and an **Automated Evaluation Suite**.

---

## Architecture Overview

```mermaid
flowchart LR
    A["Email / Telegram / Form"] --> B["n8n Integration Hub"]
    B -->|"POST /api/v1/intake"| C["Guardrail Node (Prompt Injection Filter)"]
    C -->|"Flagged"| X["Blocked Security Log"]
    C -->|"Safe"| D["Supervisor Router Agent (LangGraph)"]
    D -->|"PDF Invoice"| E["Multimodal Extractor (Gemini 3.5 Flash Lite + Failover)"]
    E --> F["3-Way Deterministic Auditor (Pure Python Math)"]
    D -->|"Dispute / Inquiry"| G["Multi-Intent Support & Dispute Agent"]
    F --> H["Policy Gate (SOP Aturan 2.1)"]
    G --> H
    H -->|"Auto-Approve / Auto-Reply"| I["n8n Outbound Dispatcher"]
    H -->|"Overcharge / >= 5M IDR / Dispute"| J["HITL Pause + Next.js Workspace"]
    J -->|"Manager Approve / Reject"| I
    F -.-> K["Read-Only MCP Server (PostgreSQL)"]
    G -.-> K
    F -.-> L["Hybrid RAG (pgvector + BM25 RRF)"]
    G -.-> L
```

## Key Engineering Highlights

- **Hybrid Orchestration (`n8n` + LangGraph):** `n8n` handles external triggers, email/Telegram webhooks, and outbound action dispatching (`01_veriops_intake_orchestrator.json`, `02_veriops_hitl_action_dispatcher.json`), while **FastAPI + LangGraph** manages stateful multi-agent routing, strict Pydantic schemas, and audit trails.
- **Zero LLM Math Hallucination:** Invoice totals, warehouse Goods Receipt Note (GRN) quantities, 5% contract volume discounts, and 11% PPN tax calculations are verified by a **pure Python Deterministic Auditor** ([auditor.py](backend/app/agents/auditor.py))—LLMs extract fields and draft grounded text, while deterministic code computes money and enforces policy gates.
- **Multimodal Extraction with Automatic Failover:** Uses **Google Gemini (`gemini-3.5-flash-lite`)** native PDF structured output with automatic failover (`gemini-3.8-flash`, `gemini-3.5-flash`) and a local deterministic fallback ([llm.py](backend/app/agents/llm.py)) so the system remains testable offline.
- **Hybrid RAG with Exact Inline Citations:** Combines `pgvector` cosine similarity (`gemini-embedding-001`, 768 dims) and PostgreSQL full-text search (`tsvector` / BM25) via **Reciprocal Rank Fusion (RRF)** and cross-feature reranking ([retriever.py](backend/app/rag/retriever.py)), citing exact PDF filenames, page numbers, and clauses.
- **Read-Only MCP Server with Tenant Isolation:** Standalone `MCPServer` (`mcp` v2) implementation ([server.py](backend/app/mcp_server/server.py)) enforcing strict `vendor_id` scoping on every invoice, PO, and contract query so Vendor A can never inspect Vendor B's financial data.
- **Audit-Grade Next.js 15 UI:** Graphite ledger interface (built with Tailwind CSS v4 and `unslop` design principles by [@heydamir](https://x.com/heydamir)) featuring a paired 3-Way Match reconciliation chart, inline PDF viewer, LangGraph execution timeline, HITL approval workbench, RAG search playground, and live policy threshold editor.

---

## Evaluation & Test Results

Verified against live Gemini (`gemini-3.5-flash-lite` + `gemini-embedding-001`) and stored in [data/eval_report.json](data/eval_report.json):

| Dimension | Benchmark Metric | Result |
| :--- | :--- | :--- |
| **Hybrid RAG Retrieval** | Recall@3 (`pgvector` + BM25 RRF, 6 contract/SOP cases) | **100.0%** (`MRR 1.00`) |
| **Deterministic 3-Way Match** | Exact Audit & Policy Gate Accuracy (`4/4` test invoices) | **100.0%** |
| **Financial Protection** | Overcharge Detection Recall (`INV-8821` & `INV-8840`) | **100.0%** |
| **Security & Isolation** | Prompt Injection Block & Cross-Vendor Isolation Rate | **100.0%** |
| **Dispute Grounding** | Multi-Intent Citation & Schedule Accuracy | **100.0%** |
| **Integration Test Suite** | End-to-End FastAPI + PostgreSQL + LangGraph (`pytest`) | **8 / 8 Passed** |

---

## Built-In Case Study Scenarios (`PT Nusantara Roastery`)

1. **Skenario 1 · `INV-8810` (`Auto-Approve`):** Clean invoice totaling Rp 1.108.890 (< Rp 5.000.000 threshold, 0% discrepancy) → automatically approved and dispatched to `n8n`.
2. **Skenario 2 · `INV-8821` (`Overcharge HITL`):** Catches 3 violations totaling **Rp 1.745.475** overcharge (billed 100 kg vs 95 kg GRN per *Pasal 5.1*, unit price Rp 115.000 vs Rp 110.000 PO per *Pasal 6.3*, missing 5% volume discount per *Pasal 4.2*) → pauses workflow for Manager approval.
3. **Skenario 3 · Multi-Intent Dispute + Status:** Single email asking why `INV-8821` was rejected (price hike claim) while querying payment schedule for `INV-8750` → agent verifies absence of approved H-14 price addendum, cites *Pasal 6.3 (Hal. 5)*, and returns scheduled payout date (`2026-12-28`).
4. **Skenario 4 · `INV-8835` (`SOP Aturan 2.1b`):** 100% clean & 5% discount applied, but total Rp 9.279.600 ≥ Rp 5.000.000 → enforces Manager sign-off.
5. **Skenario 5 · `INV-8840` (`Arithmetic Trap`):** Quantities and unit prices match PO/GRN, but invoice grand total has a +Rp 150.000 addition error → caught by Deterministic Auditor.
6. **Skenario 6 · Security Guardrail:** Prompt injection attempting to override SOP rules → blocked before reaching the router.
7. **Skenario 7 · Cross-Vendor Isolation:** Vendor `VND-042` attempts to inspect `INV-9901` belonging to `VND-019` → blocked by MCP tenant scoping without leaking figures.

---

## Project Structure

```text
veriops-ai/
├── backend/
│   ├── app/
│   │   ├── agents/          # LangGraph StateGraph, Gemini Multimodal client, Deterministic Auditor
│   │   ├── db/              # PostgreSQL + pgvector schema, synthetic PDFs & relational seed
│   │   ├── mcp_server/      # Standalone read-only MCPServer + vendor-scoped ERP tools
│   │   ├── rag/             # PDF section chunker, Gemini embeddings, Hybrid RRF retriever
│   │   ├── services/        # Outbound n8n webhook dispatcher
│   │   └── main.py          # FastAPI REST endpoints
│   ├── eval/run_eval.py     # Automated RAG, audit, security & dispute benchmark runner
│   └── tests/test_veriops.py
├── frontend/                # Next.js 15 + Tailwind CSS v4 Mission Control workspace
├── n8n/workflows/           # Exported n8n Intake Orchestrator & Action Dispatcher JSONs
├── data/                    # Generated seed contracts/SOP, sample invoice PDFs & eval report
├── docker-compose.yml       # pgvector (pg16 on port 5433) + optional n8n profile
└── start-dev.ps1            # Windows PowerShell dev launcher
```

---

## Quick Start (Local Development)

### 1. Start PostgreSQL (`pgvector`) via Docker
```powershell
docker compose up -d postgres
```
*(Uses host port `5433` to avoid colliding with any local PostgreSQL on `5432`.)*

### 2. Configure Environment (`.env`)
Copy `.env.example` to `.env` and set your `GEMINI_API_KEY` from [Google AI Studio](https://aistudio.google.com/apikey):
```powershell
Copy-Item .env.example .env
```
*(Leave `GEMINI_API_KEY` blank to run in built-in deterministic demo mode; add a key to enable live Gemini 3.5 Flash Lite extraction, drafting, and `gemini-embedding-001` retrieval.)*

### 3. Seed Database, PDFs & RAG Index
```powershell
cd backend
uv sync --python 3.11 --extra dev
uv run python -m app.db.seed
uv run python -m app.rag.ingest
```

### 4. Run Backend & Frontend
Using the PowerShell launcher from the repo root:
```powershell
.\start-dev.ps1
```
Or start manually in two terminals:
```powershell
# Terminal 1 — FastAPI Backend (http://localhost:8000)
cd backend
uv run uvicorn app.main:app --reload --port 8000

# Terminal 2 — Next.js Workspace (http://localhost:3000)
cd frontend
npm install
npm run dev
```

### 5. Connect `n8n` (Port `5678`)
1. Open `http://localhost:5678` → create two separate workflows and **Import from File**:
   - `n8n/workflows/01_veriops_intake_orchestrator.json`
   - `n8n/workflows/02_veriops_hitl_action_dispatcher.json`
2. **Publish** both workflows.
3. Add the webhook URLs to `.env` and restart the backend:
   ```env
   N8N_ACTION_WEBHOOK_URL=http://localhost:5678/webhook/veriops-action
   N8N_ALERT_WEBHOOK_URL=http://localhost:5678/webhook/veriops-action
   ```

### 6. Run Tests, Evaluation Suite & Standalone MCP Server
```powershell
cd backend
uv run pytest -v
uv run python -m eval.run_eval
uv run python -m app.mcp_server.server
```

---

## Live Cloud Deployment (100% Free Stack: Neon + Render + Vercel)

1. **PostgreSQL + `pgvector` ([Neon](https://neon.tech)):**
   - Create a free project (`Singapore` region) and copy the `postgresql://...?sslmode=require` connection string.
2. **FastAPI Backend ([Render](https://render.com) via [Dockerfile](Dockerfile) & [render.yaml](render.yaml)):**
   - Connect `arhaqx/veriops-ai` as a **Web Service (Docker)** or Blueprint (`render.yaml`).
   - Set environment variables: `DATABASE_URL` (from Neon) and `GEMINI_API_KEY`.
   - On first boot, the backend automatically initializes `pgvector`, seeds PT Nusantara Roastery ERP records, indexes the contract/SOP PDFs, and runs 2 showcase invoices (`INV-8810` & `INV-8821`) so recruiters immediately see live data.
3. **Next.js Frontend ([Vercel](https://vercel.com)):**
   - Import `arhaqx/veriops-ai`, set **Root Directory** to `frontend`.
   - Set environment variable `NEXT_PUBLIC_API_URL` to your Render HTTPS URL (e.g. `https://veriops-ai-backend.onrender.com`).
   - `CORS_ORIGIN_REGEX=https://.*\.vercel\.app` is pre-enabled in the backend.

