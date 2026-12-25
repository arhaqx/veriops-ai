"use client";

import { AgentRunSummary, formatIDR } from "@/lib/api";

interface ReconciliationChartProps {
  runs: AgentRunSummary[];
  selectedRunId: string | null;
  onSelectRun: (runId: string) => void;
}

function shortMillions(val: number): string {
  if (val >= 1_000_000) {
    const m = val / 1_000_000;
    return `${m % 1 === 0 ? m.toFixed(0) : m.toFixed(1)} jt`;
  }
  if (val >= 1_000) {
    return `${Math.round(val / 1_000)} rb`;
  }
  return `${val}`;
}

export function ReconciliationChart({
  runs,
  selectedRunId,
  onSelectRun,
}: ReconciliationChartProps) {
  // Deduplicate by invoice_number (keep the latest run per unique invoice), chronological left -> right
  const seenInvoices = new Set<string>();
  const auditRuns: AgentRunSummary[] = [];
  for (const r of runs) {
    const inv = r.audit_json?.invoice_number;
    if (inv && r.audit_json && r.audit_json.claimed_total_idr > 0 && !seenInvoices.has(inv)) {
      seenInvoices.add(inv);
      auditRuns.push(r);
      if (auditRuns.length >= 6) break;
    }
  }
  auditRuns.reverse();

  const totalClaimed = auditRuns.reduce(
    (acc, r) => acc + (r.audit_json?.claimed_total_idr || 0),
    0
  );
  const totalExpected = auditRuns.reduce(
    (acc, r) => acc + (r.audit_json?.expected_total_idr || 0),
    0
  );
  const totalVariance = Math.max(0, totalClaimed - totalExpected);

  const maxVal = Math.max(
    14_000_000,
    ...auditRuns.map((r) =>
      Math.max(
        r.audit_json?.claimed_total_idr || 0,
        r.audit_json?.expected_total_idr || 0
      )
    )
  );
  // Round ceiling cleanly to next 2M
  const yMax = Math.ceil(maxVal / 2_000_000) * 2_000_000;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(yMax * t));

  const chartHeight = 204;
  const padTop = 18;
  const padBottom = 36;
  const padLeft = 52;
  const padRight = 96;
  const viewWidth = 640;
  const plotRight = viewWidth - padRight;
  const plotW = plotRight - padLeft;
  const plotH = chartHeight - padTop - padBottom;
  const thresholdY = padTop + plotH - (5_000_000 / yMax) * plotH;

  const slotCount = Math.max(auditRuns.length, 1);
  const slotW = plotW / slotCount;
  const barW = Math.min(28, Math.max(16, slotW * 0.24));

  return (
    <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-4">
        <div>
          <p className="text-[13px] text-[var(--text-secondary)]">
            Rekonsiliasi 3-Way Match per faktur
          </p>
          <div className="mt-1 flex items-baseline gap-3">
            <span className="font-mono text-[28px] font-medium leading-none tracking-[-0.02em] text-[var(--text-primary)] tabular-nums">
              {formatIDR(totalExpected)}
            </span>
            <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {totalVariance > 0 ? (
                <>
                  <span className="text-[var(--accent)]">
                    −{formatIDR(totalVariance)}
                  </span>{" "}
                  selisih dari {formatIDR(totalClaimed)} ditagih
                </>
              ) : (
                "Selisih Rp 0 terhadap tagihan"
              )}
            </span>
          </div>
        </div>

        {/* Minimal inline legend — neutral steps + one warm ledger accent */}
        <div className="flex items-center gap-4 text-xs text-[var(--text-muted)]">
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-[3px] bg-[#36363a]" />
            Ditagih
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-[3px] bg-[#ededed]" />
            Terverifikasi
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-[3px] bg-[var(--accent)]" />
            Selisih
          </span>
        </div>
      </div>

      <div className="mt-5">
        {auditRuns.length === 0 ? (
          <div className="flex h-[200px] items-center justify-center rounded-lg border border-dashed border-[var(--hairline)] text-[13px] text-[var(--text-muted)]">
            Jalankan simulasi audit faktur dari sidebar untuk menampilkan grafik rekonsiliasi
          </div>
        ) : (
          <svg
            viewBox={`0 0 ${viewWidth} ${chartHeight}`}
            className="h-[220px] w-full overflow-visible"
            role="img"
            aria-label="Grafik perbandingan nilai ditagih vs hasil rekonsiliasi faktur"
          >
            {/* Muted horizontal gridlines & mono y-axis labels */}
            {ticks.map((tick) => {
              const y = padTop + plotH - (tick / yMax) * plotH;
              return (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    x2={plotRight}
                    y1={y}
                    y2={y}
                    stroke="rgba(237,237,237,0.06)"
                    strokeWidth={1}
                  />
                  <text
                    x={padLeft - 10}
                    y={y + 4}
                    textAnchor="end"
                    fill="#85858b"
                    fontSize="11"
                    fontFamily="var(--font-mono)"
                  >
                    {shortMillions(tick)}
                  </text>
                </g>
              );
            })}

            {/* SOP Aturan 2.1 Rp 5M Auto-Approve Threshold reference line (label sits cleanly in right margin) */}
            {yMax >= 5_000_000 ? (
              <g>
                <line
                  x1={padLeft}
                  x2={plotRight}
                  y1={thresholdY}
                  y2={thresholdY}
                  stroke="rgba(217,146,59,0.5)"
                  strokeDasharray="4 4"
                  strokeWidth={1}
                />
                <circle
                  cx={plotRight}
                  cy={thresholdY}
                  r={2}
                  fill="#d9923b"
                />
                <text
                  x={plotRight + 8}
                  y={thresholdY + 3.5}
                  textAnchor="start"
                  fill="#d9923b"
                  fontSize="10"
                  fontFamily="var(--font-mono)"
                >
                  SOP 2.1 · 5 jt
                </text>
              </g>
            ) : null}

            {/* Paired Bars per Audited Invoice */}
            {auditRuns.map((run, idx) => {
              const audit = run.audit_json!;
              const cx = padLeft + slotW * idx + slotW / 2;
              const isSelected = run.run_id === selectedRunId;

              const claimedH = Math.max(
                4,
                (audit.claimed_total_idr / yMax) * plotH
              );
              const expectedH = Math.max(
                4,
                (audit.expected_total_idr / yMax) * plotH
              );
              const overcharge = Math.max(0, audit.overcharge_idr);
              const varianceH =
                overcharge > 0
                  ? Math.max(3, (overcharge / yMax) * plotH)
                  : 0;

              const baseY = padTop + plotH;
              const leftX = cx - barW - 2;
              const rightX = cx + 2;

              return (
                <g
                  key={run.run_id}
                  onClick={() => onSelectRun(run.run_id)}
                  className="cursor-pointer"
                >
                  {/* Selection column highlight */}
                  {isSelected ? (
                    <rect
                      x={cx - barW - 10}
                      y={padTop - 4}
                      width={barW * 2 + 20}
                      height={plotH + 34}
                      rx={6}
                      fill="rgba(237,237,237,0.04)"
                      stroke="rgba(237,237,237,0.1)"
                      strokeWidth={1}
                    />
                  ) : null}

                  {/* Claimed bar (neutral graphite + amber top cap for overcharge) */}
                  <rect
                    x={leftX}
                    y={baseY - claimedH}
                    width={barW}
                    height={claimedH}
                    rx={3}
                    fill="#323236"
                  />
                  {varianceH > 0 ? (
                    <rect
                      x={leftX}
                      y={baseY - claimedH}
                      width={barW}
                      height={Math.min(varianceH, claimedH)}
                      rx={3}
                      fill="#d9923b"
                    />
                  ) : null}

                  {/* Verified expected bar (clean primary off-white) */}
                  <rect
                    x={rightX}
                    y={baseY - expectedH}
                    width={barW}
                    height={expectedH}
                    rx={3}
                    fill={isSelected ? "#ffffff" : "#d4d4d8"}
                  />

                  {/* Invoice ID label */}
                  <text
                    x={cx}
                    y={baseY + 18}
                    textAnchor="middle"
                    fill={isSelected ? "#ededed" : "#85858b"}
                    fontSize="11"
                    fontFamily="var(--font-mono)"
                  >
                    {audit.invoice_number}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>
    </div>
  );
}
