"use client";

import { useEffect, useState } from "react";
import {
  ArrowUpRight,
  Check,
  FileText,
  Send,
  X,
} from "lucide-react";
import { API_BASE, AgentRunDetail, formatIDR } from "@/lib/api";

interface RunInspectorProps {
  run: AgentRunDetail | null;
  loading: boolean;
  onResumed: (updated: AgentRunDetail) => void;
  onResumeSubmit: (
    runId: string,
    payload: {
      human_decision: string;
      human_notes: string;
      final_response: string;
    }
  ) => Promise<AgentRunDetail>;
}

function StatusLabel({
  status,
  decision,
}: {
  status: string;
  decision?: string | null;
}) {
  if (status === "BLOCKED_GUARDRAIL") {
    return (
      <span className="inline-flex items-center gap-2 font-mono text-xs text-[var(--semantic-negative)]">
        <span className="h-1.5 w-1.5 rounded-full bg-[var(--semantic-negative)]" />
        Diblokir guardrail
      </span>
    );
  }
  if (status === "AWAITING_HUMAN_REVIEW") {
    return (
      <span className="inline-flex items-center gap-2 font-mono text-xs text-[var(--accent)]">
        <span className="h-1.5 w-1.5 rounded-full bg-[var(--accent)]" />
        Menunggu persetujuan HITL
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-2 font-mono text-xs text-[var(--semantic-positive)]">
      <span className="h-1.5 w-1.5 rounded-full bg-[var(--semantic-positive)]" />
      {decision || "Selesai"}
    </span>
  );
}

export function RunInspector({
  run,
  loading,
  onResumed,
  onResumeSubmit,
}: RunInspectorProps) {
  const [editedReply, setEditedReply] = useState("");
  const [humanNotes, setHumanNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showPdf, setShowPdf] = useState(true);

  useEffect(() => {
    setEditedReply(run?.draft_response || "");
    setHumanNotes(run?.human_notes || "");
    setErrorMsg(null);
  }, [run?.run_id, run?.draft_response, run?.human_notes]);

  if (loading) {
    return (
      <div className="flex h-80 items-center justify-center rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] text-sm text-[var(--text-muted)]">
        Memuat detail eksekusi
      </div>
    );
  }

  if (!run) {
    return (
      <div className="flex h-72 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--hairline)] bg-[var(--surface-card)] p-8 text-center">
        <p className="text-sm font-medium text-[var(--text-primary)]">
          Belum ada run yang dipilih
        </p>
        <p className="max-w-md text-[13px] text-[var(--text-muted)]">
          Pilih salah satu baris di daftar audit atau jalankan simulasi kasus PT Nusantara Roastery dari sidebar kiri.
        </p>
      </div>
    );
  }

  const audit = run.audit_json;
  const citations = run.citations_json || [];
  const traces = run.trace_steps_json || [];
  const isPaused = run.status === "AWAITING_HUMAN_REVIEW";

  async function handleDecision(decision: string) {
    if (!run) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const updated = await onResumeSubmit(run.run_id, {
        human_decision: decision,
        human_notes: humanNotes,
        final_response: editedReply,
      });
      onResumed(updated);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Gagal memproses keputusan HITL"
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-4">
      {/* Run Context Bar */}
      <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-[var(--hairline-strong)] bg-[var(--surface-raised)] px-2 py-0.5 font-mono text-xs text-[var(--text-primary)]">
                {run.run_id}
              </span>
              <span className="font-mono text-xs text-[var(--text-muted)]">
                {run.route === "INVOICE_AUDIT"
                  ? "Audit faktur"
                  : run.route === "SUPPORT_DISPUTE"
                  ? "Sengketa & status"
                  : "Keamanan"}
              </span>
              <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                {run.latency_ms} ms
              </span>
              <span className="font-mono text-xs text-[var(--text-muted)]">
                {run.llm_mode}
              </span>
            </div>
            <h2 className="mt-2 text-lg font-medium text-[var(--text-primary)]">
              {run.subject || "Tanpa subjek"}
            </h2>
            <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
              {run.sender_email}
              {run.vendor_id ? ` · ${run.vendor_id}` : ""} · {run.channel}
            </p>
          </div>
          <StatusLabel
            status={run.status}
            decision={run.human_decision || run.decision}
          />
        </div>

        {run.body ? (
          <div className="mt-4 rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] px-4 py-3 text-[13px] leading-relaxed text-[var(--text-secondary)]">
            {run.body}
          </div>
        ) : null}

        {run.guardrail_flagged ? (
          <div className="mt-4 flex items-start justify-between gap-4 rounded-lg border border-[rgba(229,72,77,0.28)] bg-[rgba(229,72,77,0.06)] px-4 py-3 text-[13px]">
            <div>
              <p className="font-medium text-[var(--semantic-negative)]">
                Instruksi diblokir oleh Security Guardrail
              </p>
              <p className="mt-0.5 text-[var(--text-secondary)]">
                {run.guardrail_reason}
              </p>
            </div>
          </div>
        ) : null}
      </div>

      {/* Audit Reconciliation Ledger + Side-by-Side PDF */}
      {audit ? (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
          {run.attachment_url ? (
            <div className="xl:col-span-5">
              <div className="flex h-full flex-col overflow-hidden rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)]">
                <div className="flex h-11 items-center justify-between border-b border-[var(--hairline)] px-4">
                  <div className="flex min-w-0 items-center gap-2 text-[13px] text-[var(--text-secondary)]">
                    <FileText
                      className="h-4 w-4 shrink-0 text-[var(--text-muted)]"
                      strokeWidth={1.5}
                    />
                    <span className="truncate font-mono text-xs text-[var(--text-primary)]">
                      {run.attachment_filename}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    <button
                      type="button"
                      onClick={() => setShowPdf((v) => !v)}
                      className="text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)]"
                    >
                      {showPdf ? "Tutup" : "Buka"}
                    </button>
                    <a
                      href={`${API_BASE}${run.attachment_url}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
                    >
                      Tab baru
                      <ArrowUpRight className="h-3.5 w-3.5" strokeWidth={1.5} />
                    </a>
                  </div>
                </div>
                {showPdf ? (
                  <iframe
                    src={`${API_BASE}${run.attachment_url}`}
                    title="Dokumen faktur PDF"
                    className="h-[460px] w-full bg-white"
                  />
                ) : null}
              </div>
            </div>
          ) : null}

          <div className={run.attachment_url ? "xl:col-span-7" : "xl:col-span-12"}>
            <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
                  Lembar rekonsiliasi 3-Way Match
                </h3>
                <div className="flex items-center gap-2 font-mono text-xs text-[var(--text-muted)]">
                  <span>{audit.invoice_number}</span>
                  <span>/</span>
                  <span>{audit.po_number}</span>
                </div>
              </div>

              {/* Ledger figures */}
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] p-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Ditagih supplier</p>
                  <p className="mt-1.5 font-mono text-base font-medium text-[var(--text-primary)] tabular-nums">
                    {formatIDR(audit.claimed_total_idr)}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] p-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Hasil rekonsiliasi</p>
                  <p className="mt-1.5 font-mono text-base font-medium text-[var(--text-primary)] tabular-nums">
                    {formatIDR(audit.expected_total_idr)}
                  </p>
                </div>
                <div className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] p-3.5">
                  <p className="text-xs text-[var(--text-muted)]">Selisih nilai</p>
                  <p
                    className={`mt-1.5 font-mono text-base font-medium tabular-nums ${
                      audit.overcharge_idr > 0
                        ? "text-[var(--accent)]"
                        : "text-[var(--semantic-positive)]"
                    }`}
                  >
                    {formatIDR(audit.overcharge_idr)}
                  </p>
                </div>
              </div>

              {/* Line Items Table — crisp alignment & row state contrast */}
              {audit.line_comparisons.length > 0 ? (
                <div className="mt-4 overflow-x-auto rounded-lg border border-[var(--hairline)]">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-[var(--hairline)] bg-[var(--surface-deep)] text-xs text-[var(--text-muted)]">
                      <tr>
                        <th className="px-3.5 py-2.5 font-normal">Item</th>
                        <th className="px-3 py-2.5 text-right font-normal">PO / GRN</th>
                        <th className="px-3 py-2.5 text-right font-normal">Ditagih</th>
                        <th className="px-3 py-2.5 text-right font-normal">Harga PO</th>
                        <th className="px-3 py-2.5 text-right font-normal">Harga inv</th>
                        <th className="px-3.5 py-2.5 text-right font-normal">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--hairline)]">
                      {audit.line_comparisons.map((row, idx) => {
                        const qtyMismatch = row.claimed_qty !== row.grn_qty;
                        const priceMismatch =
                          row.claimed_unit_price !== row.po_unit_price;
                        return (
                          <tr
                            key={idx}
                            className="transition-colors hover:bg-[var(--surface-raised)]"
                          >
                            <td className="px-3.5 py-2.5 font-medium text-[var(--text-primary)]">
                              {row.item_name}
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-xs text-[var(--text-secondary)] tabular-nums">
                              {row.po_qty} / {row.grn_qty}
                            </td>
                            <td
                              className={`px-3 py-2.5 text-right font-mono text-xs tabular-nums ${
                                qtyMismatch
                                  ? "font-medium text-[var(--accent)]"
                                  : "text-[var(--text-secondary)]"
                              }`}
                            >
                              {row.claimed_qty}
                            </td>
                            <td className="px-3 py-2.5 text-right font-mono text-xs text-[var(--text-secondary)] tabular-nums">
                              {formatIDR(row.po_unit_price)}
                            </td>
                            <td
                              className={`px-3 py-2.5 text-right font-mono text-xs tabular-nums ${
                                priceMismatch
                                  ? "font-medium text-[var(--accent)]"
                                  : "text-[var(--text-secondary)]"
                              }`}
                            >
                              {formatIDR(row.claimed_unit_price)}
                            </td>
                            <td className="px-3.5 py-2.5 text-right font-mono text-xs">
                              <span
                                className={
                                  row.status === "MATCH"
                                    ? "text-[var(--semantic-positive)]"
                                    : "text-[var(--semantic-negative)]"
                                }
                              >
                                {row.status === "MATCH" ? "Cocok" : "Selisih"}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              ) : null}

              {/* Discrepancies */}
              {audit.discrepancies.length > 0 ? (
                <div className="mt-4 space-y-2">
                  <p className="text-xs text-[var(--text-muted)]">
                    Temuan audit ({audit.discrepancies.length})
                  </p>
                  {audit.discrepancies.map((d, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] px-4 py-3 text-[13px]"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              d.severity === "INFO"
                                ? "bg-[var(--accent)]"
                                : "bg-[var(--semantic-negative)]"
                            }`}
                          />
                          <span className="font-medium text-[var(--text-primary)]">
                            {d.item_name}
                          </span>
                          <span className="rounded border border-[var(--hairline-strong)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                            {d.code}
                          </span>
                        </div>
                        {d.impact_idr !== 0 ? (
                          <span className="font-mono text-xs font-medium text-[var(--accent)] tabular-nums">
                            {formatIDR(d.impact_idr)}
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                        {d.explanation}
                      </p>
                      <p className="mt-1.5 font-mono text-xs text-[var(--text-muted)]">
                        Dasar: {d.contract_clause}
                      </p>
                    </div>
                  ))}
                </div>
              ) : null}

              {/* Policy Gate Decision Summary */}
              <div className="mt-4 border-t border-[var(--hairline)] pt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                <span className="font-medium text-[var(--text-primary)]">
                  Policy gate:{" "}
                </span>
                {audit.policy_reason}
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {/* HITL Decision & Grounded Email Draft */}
      <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
            {isPaused
              ? "Persetujuan Human-in-the-Loop & draft balasan"
              : "Balasan email terverifikasi"}
          </h3>
          {run.human_decision ? (
            <span className="rounded border border-[var(--hairline-strong)] bg-[var(--surface-raised)] px-2 py-0.5 font-mono text-xs text-[var(--text-secondary)]">
              Keputusan: {run.human_decision}
            </span>
          ) : null}
        </div>

        <textarea
          value={editedReply}
          onChange={(e) => setEditedReply(e.target.value)}
          disabled={!isPaused}
          rows={7}
          className="mt-3 w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] p-3.5 font-mono text-xs leading-relaxed text-[var(--text-primary)] transition-colors focus:border-[rgba(237,237,237,0.3)] focus:outline-none disabled:opacity-80"
        />

        {isPaused ? (
          <div className="mt-3 space-y-3">
            <input
              type="text"
              value={humanNotes}
              onChange={(e) => setHumanNotes(e.target.value)}
              placeholder="Catatan manajer (opsional)"
              className="h-9 w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[13px] text-[var(--text-primary)] placeholder-[var(--text-muted)] transition-colors focus:border-[rgba(237,237,237,0.3)] focus:outline-none"
            />
            {errorMsg ? (
              <p className="text-xs text-[var(--semantic-negative)]">{errorMsg}</p>
            ) : null}
            <div className="flex flex-wrap items-center gap-3">
              {run.route === "INVOICE_AUDIT" ? (
                <>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleDecision("REJECT")}
                    className="btn-primary inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
                  >
                    <X className="h-4 w-4" strokeWidth={1.5} />
                    {submitting ? "Memproses" : "Tolak & kirim revisi"}
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleDecision("APPROVE")}
                    className="btn-secondary inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
                  >
                    <Check className="h-4 w-4 text-[var(--text-muted)]" strokeWidth={1.5} />
                    Setujui pembayaran
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleDecision("APPROVE_REPLY")}
                  className="btn-primary inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
                >
                  <Send className="h-4 w-4" strokeWidth={1.5} />
                  {submitting ? "Mengirim" : "Setujui & kirim balasan"}
                </button>
              )}
            </div>
          </div>
        ) : null}
      </div>

      {/* Bottom 2-Column: LangGraph Trace & Grounded RAG Citations */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
              Jejak eksekusi LangGraph
            </h3>
            <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {traces.length} langkah
            </span>
          </div>
          <ol className="mt-4 space-y-3 border-l border-[var(--hairline-strong)] pl-4">
            {traces.map((step, idx) => (
              <li key={idx} className="relative">
                <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-[var(--text-muted)] ring-4 ring-[var(--surface-card)]" />
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-mono text-xs text-[var(--text-primary)]">
                    {step.node}
                  </span>
                  <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                    0{idx + 1}
                  </span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
                  {step.summary}
                </p>
              </li>
            ))}
          </ol>
        </div>

        <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
          <div className="flex items-center justify-between">
            <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
              Rujukan kontrak & SOP (Hybrid RAG)
            </h3>
            <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {citations.length} kutipan
            </span>
          </div>
          {citations.length === 0 ? (
            <p className="mt-4 text-[13px] text-[var(--text-muted)]">
              Tidak ada dokumen rujukan pada run ini.
            </p>
          ) : (
            <div className="mt-4 space-y-2.5">
              {citations.map((c, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <a
                      href={`${API_BASE}/api/v1/files/doc/${c.doc_name}#page=${c.page_number}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 font-medium text-[var(--text-primary)] transition-colors hover:text-[var(--accent)]"
                    >
                      <span>{c.doc_name}</span>
                      <span className="rounded border border-[var(--hairline-strong)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                        Hal. {c.page_number}
                      </span>
                      <ArrowUpRight className="h-3.5 w-3.5 text-[var(--text-muted)]" strokeWidth={1.5} />
                    </a>
                    <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                      vec {c.vector_score.toFixed(2)} · bm25 {c.fts_score.toFixed(2)}
                    </span>
                  </div>
                  <p className="mt-1 text-[var(--text-muted)]">{c.section_title}</p>
                  <p className="mt-1.5 line-clamp-3 leading-relaxed text-[var(--text-secondary)]">
                    {c.content}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
