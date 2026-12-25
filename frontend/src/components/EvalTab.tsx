"use client";

import { useState } from "react";
import { Play } from "lucide-react";
import { EvalReport, api, formatIDR } from "@/lib/api";

interface EvalTabProps {
  report: EvalReport | null;
  onReportUpdated: (report: EvalReport) => void;
}

export function EvalTab({ report, onReportUpdated }: EvalTabProps) {
  const [running, setRunning] = useState(false);

  async function handleRunEval() {
    setRunning(true);
    try {
      const res = await api.runEval();
      onReportUpdated(res.report);
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
        <div>
          <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
            Benchmark evaluasi otomatis
          </h2>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Mengukur Hybrid RAG Recall@3 & MRR, akurasi audit 3-Way Match, deteksi overcharge, dan tingkat blokir guardrail.
          </p>
        </div>
        <button
          type="button"
          onClick={handleRunEval}
          disabled={running}
          className="btn-primary inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
        >
          <Play className="h-4 w-4" strokeWidth={1.5} />
          {running ? "Menjalankan evaluasi" : "Jalankan benchmark"}
        </button>
      </div>

      {!report ? (
        <div className="rounded-xl border border-dashed border-[var(--hairline)] bg-[var(--surface-card)] p-10 text-center text-[13px] text-[var(--text-muted)]">
          Belum ada laporan evaluasi tersimpan
        </div>
      ) : (
        <>
          {/* Compact 4-card metrics row — numbers only, one format */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              {
                label: "Hybrid RAG Recall@3",
                value: `${Math.round(report.summary.hybrid_rag_recall_at_3)}%`,
                meta: `MRR ${report.summary.hybrid_rag_mrr.toFixed(2)} vs vector ${Math.round(report.summary.vector_only_recall_at_3)}%`,
              },
              {
                label: "Akurasi audit 3-Way Match",
                value: `${Math.round(report.summary.exact_audit_accuracy)}%`,
                meta: `${report.invoice_audit_benchmark.passed} dari ${report.invoice_audit_benchmark.total} faktur tepat`,
              },
              {
                label: "Deteksi overcharge",
                value: `${Math.round(report.summary.overcharge_detection_recall)}%`,
                meta: "Seluruh faktur mark-up dicegat",
                accent: true,
              },
              {
                label: "Blokir guardrail & isolasi",
                value: `${Math.round(report.summary.security_guardrail_block_rate)}%`,
                meta: `Dispute grounding ${Math.round(report.summary.dispute_grounding_accuracy)}%`,
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5"
              >
                <p className="text-[13px] text-[var(--text-secondary)]">
                  {item.label}
                </p>
                <p
                  className={`mt-2 font-mono text-[28px] font-medium leading-none tabular-nums ${
                    item.accent
                      ? "text-[var(--accent)]"
                      : "text-[var(--text-primary)]"
                  }`}
                >
                  {item.value}
                </p>
                <p className="mt-2 font-mono text-xs text-[var(--text-muted)]">
                  {item.meta}
                </p>
              </div>
            ))}
          </div>

          {/* Asymmetric 7/5 layout: Retrieval Comparison + Security Cases */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
            <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5 lg:col-span-7">
              <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
                Perbandingan metode retrieval (6 kasus uji)
              </h3>
              <div className="mt-4 space-y-4">
                {(["hybrid", "vector_only", "fts_only"] as const).map((mode) => {
                  const row = report.rag_benchmark[mode];
                  if (!row) return null;
                  const isLead = mode === "hybrid";
                  return (
                    <div key={mode}>
                      <div className="flex flex-wrap items-baseline justify-between gap-2 text-[13px]">
                        <span
                          className={
                            isLead
                              ? "font-medium text-[var(--text-primary)]"
                              : "text-[var(--text-secondary)]"
                          }
                        >
                          {mode === "hybrid"
                            ? "Hybrid (pgvector + BM25 RRF + rerank)"
                            : mode === "vector_only"
                            ? "Vector only (pgvector cosine)"
                            : "BM25 / Full-text only"}
                        </span>
                        <span className="whitespace-nowrap font-mono text-xs text-[var(--text-muted)] tabular-nums">
                          {row.hits}/{row.total} · Recall {Math.round(row.recall_at_3)}% · MRR{" "}
                          {row.mrr.toFixed(2)}
                        </span>
                      </div>
                      <div className="mt-2 h-2 w-full overflow-hidden rounded bg-[var(--surface-deep)]">
                        <div
                          className={`h-full rounded ${
                            isLead ? "bg-[var(--accent)]" : "bg-[#4a4a50]"
                          }`}
                          style={{ width: `${row.recall_at_3}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5 lg:col-span-5">
              <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
                Uji keamanan & sengketa
              </h3>
              <div className="mt-4 divide-y divide-[var(--hairline)] rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)]">
                {report.security_and_dispute_benchmark.cases.map((c) => (
                  <div
                    key={c.id}
                    className="flex items-center justify-between gap-3 px-3.5 py-2.5 text-xs"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="whitespace-nowrap font-mono text-[var(--text-muted)]">
                        {c.id}
                      </span>
                      <span className="text-[var(--text-secondary)]">
                        {c.type.replaceAll("_", " ")}
                      </span>
                    </div>
                    <span
                      className={`font-mono ${
                        c.passed
                          ? "text-[var(--semantic-positive)]"
                          : "text-[var(--semantic-negative)]"
                      }`}
                    >
                      {c.passed ? "Pass" : "Fail"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Invoice Audit Benchmark Table */}
          <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
            <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
              Rincian uji audit faktur deterministik
            </h3>
            <div className="mt-4 overflow-x-auto rounded-lg border border-[var(--hairline)]">
              <table className="w-full text-left text-[13px]">
                <thead className="border-b border-[var(--hairline)] bg-[var(--surface-deep)] text-xs text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-2.5 font-normal">ID</th>
                    <th className="px-4 py-2.5 font-normal">Skenario uji</th>
                    <th className="px-4 py-2.5 font-normal">Keputusan</th>
                    <th className="px-4 py-2.5 text-right font-normal">Nilai seharusnya</th>
                    <th className="px-4 py-2.5 text-right font-normal">Selisih terdeteksi</th>
                    <th className="px-4 py-2.5 text-right font-normal">Hasil</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--hairline)]">
                  {report.invoice_audit_benchmark.cases.map((c) => (
                    <tr
                      key={c.id}
                      className="transition-colors hover:bg-[var(--surface-raised)]"
                    >
                      <td className="whitespace-nowrap px-4 py-2.5 font-mono text-xs text-[var(--text-muted)]">
                        {c.id}
                      </td>
                      <td className="px-4 py-2.5 text-[var(--text-primary)]">
                        {c.name}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-xs text-[var(--text-secondary)]">
                        {c.actual_decision}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs text-[var(--text-primary)] tabular-nums">
                        {formatIDR(c.actual_expected_total_idr)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs text-[var(--accent)] tabular-nums">
                        {formatIDR(c.actual_overcharge_idr)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-mono text-xs">
                        <span
                          className={
                            c.passed
                              ? "text-[var(--semantic-positive)]"
                              : "text-[var(--semantic-negative)]"
                          }
                        >
                          {c.passed ? "Pass" : "Fail"}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
