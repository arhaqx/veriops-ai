"use client";

import { useState } from "react";
import { Save } from "lucide-react";
import { HealthStatus, api, formatIDR } from "@/lib/api";

interface N8nPolicyTabProps {
  health: HealthStatus | null;
  onPolicyUpdated: () => Promise<void>;
}

export function N8nPolicyTab({ health, onPolicyUpdated }: N8nPolicyTabProps) {
  const [maxIdr, setMaxIdr] = useState(
    health?.policy.auto_approve_max_idr ?? 5000000
  );
  const [taxRate, setTaxRate] = useState(health?.policy.tax_rate_percent ?? 11);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setSavedMsg(null);
    try {
      await api.updatePolicy({
        auto_approve_max_idr: Number(maxIdr),
        tax_rate_percent: Number(taxRate),
      });
      await onPolicyUpdated();
      setSavedMsg("Ambang batas SOP Policy Gate tersimpan di PostgreSQL");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <form
        onSubmit={handleSave}
        className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5"
      >
        <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
          Ambang batas SOP Finance (Aturan 2.1)
        </h2>
        <p className="mt-1 text-xs leading-relaxed text-[var(--text-muted)]">
          Perubahan batas nominal langsung berlaku pada gerbang keputusan deterministik antara Auto-Approve dan Human Review.
        </p>

        <div className="mt-5 space-y-4 text-[13px]">
          <div>
            <div className="flex items-baseline justify-between">
              <label className="text-[var(--text-secondary)]">
                Batas maksimal Auto-Approve (IDR)
              </label>
              <span className="font-mono text-xs text-[var(--text-primary)] tabular-nums">
                {formatIDR(maxIdr)}
              </span>
            </div>
            <input
              type="number"
              step={500000}
              value={maxIdr}
              onChange={(e) => setMaxIdr(Number(e.target.value))}
              className="mt-2 h-9 w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 font-mono text-[var(--text-primary)] tabular-nums focus:border-[rgba(237,237,237,0.3)] focus:outline-none"
            />
            <p className="mt-1.5 text-xs text-[var(--text-muted)]">
              Ubah menjadi 10000000 lalu jalankan ulang Skenario 4 (INV-8835 Rp 9,27 jt) untuk menguji perpindahan dari HITL ke Auto-Approve.
            </p>
          </div>

          <div>
            <label className="block text-[var(--text-secondary)]">
              Tarif PPN (%)
            </label>
            <input
              type="number"
              value={taxRate}
              onChange={(e) => setTaxRate(Number(e.target.value))}
              className="mt-2 h-9 w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 font-mono text-[var(--text-primary)] tabular-nums focus:border-[rgba(237,237,237,0.3)] focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={saving}
            className="btn-primary inline-flex h-9 items-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
          >
            <Save className="h-4 w-4" strokeWidth={1.5} />
            {saving ? "Menyimpan" : "Simpan konfigurasi"}
          </button>

          {savedMsg ? (
            <p className="text-xs text-[var(--semantic-positive)]">{savedMsg}</p>
          ) : null}
        </div>
      </form>

      <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
            Koneksi workflow n8n
          </h2>
          <span className="inline-flex items-center gap-2 font-mono text-xs text-[var(--text-muted)]">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health?.n8n_configured
                  ? "bg-[var(--semantic-positive)]"
                  : "bg-[var(--accent)]"
              }`}
            />
            {health?.n8n_configured ? "Live webhook" : "Preview mode"}
          </span>
        </div>

        <ol className="mt-4 space-y-3 text-xs leading-relaxed text-[var(--text-secondary)]">
          <li>
            <span className="font-medium text-[var(--text-primary)]">
              1. Import dua file workflow di n8n (localhost:5678):
            </span>
            <div className="mt-1.5 space-y-1 rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] px-3 py-2 font-mono text-[var(--text-primary)]">
              <div>n8n/workflows/01_veriops_intake_orchestrator.json</div>
              <div>n8n/workflows/02_veriops_hitl_action_dispatcher.json</div>
            </div>
          </li>
          <li>
            <span className="font-medium text-[var(--text-primary)]">
              2. Endpoint intake dari container Docker n8n:
            </span>
            <div className="mt-1.5 rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] px-3 py-2 font-mono text-[var(--text-primary)]">
              http://host.docker.internal:8000/api/v1/intake
            </div>
          </li>
          <li>
            <span className="font-medium text-[var(--text-primary)]">
              3. Aktifkan workflow dispatcher lalu isi pada file .env:
            </span>
            <pre className="mt-1.5 overflow-x-auto rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] px-3 py-2.5 font-mono text-[var(--text-secondary)]">
{`N8N_ACTION_WEBHOOK_URL=http://localhost:5678/webhook/veriops-action
N8N_ALERT_WEBHOOK_URL=http://localhost:5678/webhook/veriops-action`}
            </pre>
          </li>
        </ol>
      </div>
    </div>
  );
}
