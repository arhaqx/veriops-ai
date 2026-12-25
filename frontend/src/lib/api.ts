export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface HealthStatus {
  status: string;
  db_ok: boolean;
  knowledge_chunks: number;
  llm_mode: string;
  n8n_configured: boolean;
  policy: {
    auto_approve_max_idr: number;
    tax_rate_percent: number;
  };
}

export interface SampleScenario {
  id: string;
  badge: string;
  title: string;
  description: string;
  expected_outcome: string;
  payload: {
    sender_email: string;
    subject: string;
    body: string;
    channel: string;
    sample_invoice_filename?: string;
  };
}

export interface DiscrepancyItem {
  code: string;
  severity: string;
  item_name: string;
  claimed_value: string;
  expected_value: string;
  impact_idr: number;
  explanation: string;
  contract_clause: string;
}

export interface LineComparison {
  item_name: string;
  po_qty: number;
  grn_qty: number;
  claimed_qty: number;
  po_unit_price: number;
  claimed_unit_price: number;
  expected_line_total: number;
  claimed_line_total: number;
  status: string;
}

export interface AuditResult {
  invoice_number: string;
  po_number: string;
  vendor_id?: string;
  vendor_name: string;
  claimed_subtotal_idr: number;
  claimed_discount_idr: number;
  claimed_tax_idr: number;
  claimed_total_idr: number;
  expected_subtotal_idr: number;
  expected_discount_idr: number;
  expected_tax_idr: number;
  expected_total_idr: number;
  overcharge_idr: number;
  discrepancies: DiscrepancyItem[];
  line_comparisons: LineComparison[];
  policy_decision: string;
  policy_reason: string;
  auto_approve_threshold_idr: number;
}

export interface CitationItem {
  chunk_id: number;
  doc_name: string;
  doc_type: string;
  vendor_id?: string | null;
  page_number: number;
  section_title: string;
  content: string;
  citation: string;
  vector_score: number;
  fts_score: number;
  final_score: number;
  retrieval_mode?: string;
}

export interface TraceStep {
  node: string;
  timestamp: string;
  summary: string;
  detail?: Record<string, unknown>;
}

export interface AgentRunSummary {
  run_id: string;
  thread_id: string;
  channel: string;
  sender_email: string;
  vendor_id?: string | null;
  subject: string;
  route: string;
  status: string;
  decision?: string | null;
  guardrail_flagged: boolean;
  audit_json?: AuditResult | null;
  dispute_json?: Record<string, unknown> | null;
  human_decision?: string | null;
  n8n_dispatched: boolean;
  latency_ms: number;
  llm_mode: string;
  created_at: string;
}

export interface AgentRunDetail extends AgentRunSummary {
  body: string;
  guardrail_reason?: string | null;
  extracted_json?: Record<string, unknown> | null;
  citations_json?: CitationItem[] | null;
  draft_response: string;
  human_notes?: string | null;
  n8n_response_json?: Record<string, unknown> | null;
  trace_steps_json: TraceStep[];
  attachment_filename?: string | null;
  attachment_url?: string | null;
}

export interface RunsResponse {
  metrics: {
    total_runs: number;
    awaiting_hitl: number;
    auto_resolved: number;
    blocked_security: number;
    overcharge_prevented_idr: number;
  };
  runs: AgentRunSummary[];
}

export interface KnowledgeDoc {
  doc_name: string;
  doc_type: string;
  vendor_id?: string | null;
  chunks: number;
  pages: number;
}

export interface EvalReport {
  generated_at: string;
  llm_mode: string;
  summary: {
    hybrid_rag_recall_at_3: number;
    vector_only_recall_at_3: number;
    hybrid_rag_mrr: number;
    exact_audit_accuracy: number;
    overcharge_detection_recall: number;
    security_guardrail_block_rate: number;
    dispute_grounding_accuracy: number;
  };
  rag_benchmark: Record<
    string,
    {
      recall_at_3: number;
      mrr: number;
      hits: number;
      total: number;
      cases: Array<{
        id: string;
        found_rank: number | null;
        hit: boolean;
        top_result: string;
      }>;
    }
  >;
  invoice_audit_benchmark: {
    exact_audit_accuracy: number;
    overcharge_detection_recall: number;
    passed: number;
    total: number;
    cases: Array<{
      id: string;
      name: string;
      passed: boolean;
      actual_decision: string;
      expected_decision: string;
      actual_expected_total_idr: number;
      actual_overcharge_idr: number;
    }>;
  };
  security_and_dispute_benchmark: {
    security_block_rate: number;
    dispute_grounding_accuracy: number;
    cases: Array<{
      id: string;
      type: string;
      passed: boolean;
      status: string;
      decision: string;
    }>;
  };
}

export function formatIDR(amount: number | null | undefined): string {
  const val = Number(amount || 0);
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(val);
}

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  health: () => fetchJSON<HealthStatus>("/api/v1/health"),
  runs: () => fetchJSON<RunsResponse>("/api/v1/runs"),
  runDetail: (runId: string) =>
    fetchJSON<AgentRunDetail>(`/api/v1/runs/${runId}`),
  scenarios: () =>
    fetchJSON<{ scenarios: SampleScenario[] }>("/api/v1/sample-scenarios"),
  triggerIntake: (payload: SampleScenario["payload"]) =>
    fetchJSON<AgentRunDetail>("/api/v1/intake", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadInvoice: (formData: FormData) =>
    fetchJSON<AgentRunDetail>("/api/v1/intake/upload", {
      method: "POST",
      body: formData,
    }),
  resumeRun: (
    runId: string,
    body: {
      human_decision: string;
      human_notes: string;
      final_response: string;
    }
  ) =>
    fetchJSON<AgentRunDetail>(`/api/v1/runs/${runId}/resume`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  knowledgeDocs: () =>
    fetchJSON<{ documents: KnowledgeDoc[] }>("/api/v1/knowledge"),
  searchKnowledge: (body: {
    query: string;
    vendor_id: string | null;
    mode: "hybrid" | "vector_only" | "fts_only";
    top_k: number;
  }) =>
    fetchJSON<{ query: string; mode: string; results: CitationItem[] }>(
      "/api/v1/knowledge/search",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    ),
  uploadKnowledge: (formData: FormData) =>
    fetchJSON<Record<string, unknown>>("/api/v1/knowledge/upload", {
      method: "POST",
      body: formData,
    }),
  latestEval: () =>
    fetchJSON<{ has_report: boolean; report: EvalReport | null }>(
      "/api/v1/eval/latest"
    ),
  runEval: () =>
    fetchJSON<{ has_report: boolean; report: EvalReport }>("/api/v1/eval/run", {
      method: "POST",
    }),
  updatePolicy: (body: {
    auto_approve_max_idr: number;
    tax_rate_percent: number;
  }) =>
    fetchJSON<{ auto_approve_max_idr: number; tax_rate_percent: number }>(
      "/api/v1/policy",
      {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      }
    ),
};
