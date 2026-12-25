"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  BarChart3,
  BookOpen,
  Inbox,
  Menu,
  RefreshCw,
  Search,
  Sliders,
  Upload,
  X,
} from "lucide-react";
import {
  AgentRunDetail,
  AgentRunSummary,
  EvalReport,
  HealthStatus,
  KnowledgeDoc,
  RunsResponse,
  SampleScenario,
  api,
  formatIDR,
} from "@/lib/api";
import { ReconciliationChart } from "@/components/ReconciliationChart";
import { RunInspector } from "@/components/RunInspector";
import { KnowledgeTab } from "@/components/KnowledgeTab";
import { EvalTab } from "@/components/EvalTab";
import { N8nPolicyTab } from "@/components/N8nPolicyTab";

type TabId = "inbox" | "knowledge" | "eval" | "n8n";

function VeriOpsMark() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 18 18"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      <rect
        x="1.5"
        y="1.5"
        width="15"
        height="15"
        rx="3.5"
        stroke="#ededed"
        strokeWidth="1.5"
      />
      <path
        d="M5.2 9.4L7.8 12L12.8 6.4"
        stroke="#ededed"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

const TAB_TITLES: Record<TabId, { title: string; subtitle: string }> = {
  inbox: {
    title: "Audit inbox",
    subtitle: "PT Nusantara Roastery · Accounts Payable",
  },
  knowledge: {
    title: "Knowledge base",
    subtitle: "Kontrak vendor & SOP Finance terindeks di pgvector",
  },
  eval: {
    title: "Evaluations",
    subtitle: "Benchmark objektif RAG, audit deterministik, dan guardrail",
  },
  n8n: {
    title: "Automation & policy",
    subtitle: "Konfigurasi SOP Aturan 2.1 dan orkestrasi n8n",
  },
};

export default function VeriOpsWorkspace() {
  const [activeTab, setActiveTab] = useState<TabId>("inbox");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [runsData, setRunsData] = useState<RunsResponse | null>(null);
  const [scenarios, setScenarios] = useState<SampleScenario[]>([]);
  const [docs, setDocs] = useState<KnowledgeDoc[]>([]);
  const [evalReport, setEvalReport] = useState<EvalReport | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [selectedRun, setSelectedRun] = useState<AgentRunDetail | null>(null);
  const [initialLoading, setInitialLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [triggeringId, setTriggeringId] = useState<string | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);

  // Upload drawer state
  const [showUpload, setShowUpload] = useState(false);
  const [customEmail, setCustomEmail] = useState("billing@kopigayo.co.id");
  const [customSubject, setCustomSubject] = useState("Tagihan PO-2026-1045");
  const [customBody, setCustomBody] = useState("Terlampir faktur untuk verifikasi.");
  const [customFile, setCustomFile] = useState<File | null>(null);
  const [uploadingCustom, setUploadingCustom] = useState(false);

  const searchInputRef = useRef<HTMLInputElement>(null);

  const loadRunDetail = useCallback(async (runId: string) => {
    setSelectedRunId(runId);
    setLoadingDetail(true);
    try {
      const detail = await api.runDetail(runId);
      setSelectedRun(detail);
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      setBackendError(null);
      const [h, r, s, k, e] = await Promise.all([
        api.health(),
        api.runs(),
        api.scenarios(),
        api.knowledgeDocs(),
        api.latestEval(),
      ]);
      setHealth(h);
      setRunsData(r);
      setScenarios(s.scenarios);
      setDocs(k.documents);
      setEvalReport(e.report);

      if (r.runs.length > 0) {
        setSelectedRunId((prev) => {
          const nextId = prev || r.runs[0].run_id;
          void loadRunDetail(nextId);
          return nextId;
        });
      }
    } catch (err) {
      setBackendError(
        err instanceof Error
          ? err.message
          : "Tidak dapat terhubung ke server backend"
      );
    } finally {
      setInitialLoading(false);
    }
  }, [loadRunDetail]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  // Press "/" to focus search
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      if (
        e.key === "/" &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA"
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  async function handleRunScenario(scenario: SampleScenario) {
    setTriggeringId(scenario.id);
    setMobileNavOpen(false);
    try {
      const res = await api.triggerIntake(scenario.payload);
      const latestRuns = await api.runs();
      setRunsData(latestRuns);
      await loadRunDetail(res.run_id);
      setActiveTab("inbox");
    } catch (err) {
      setBackendError(
        err instanceof Error ? err.message : "Gagal menjalankan simulasi"
      );
    } finally {
      setTriggeringId(null);
    }
  }

  async function handleCustomUpload(e: React.FormEvent) {
    e.preventDefault();
    setUploadingCustom(true);
    try {
      const fd = new FormData();
      fd.append("sender_email", customEmail);
      fd.append("subject", customSubject);
      fd.append("body", customBody);
      if (customFile) {
        fd.append("file", customFile);
      }
      const res = await api.uploadInvoice(fd);
      const latestRuns = await api.runs();
      setRunsData(latestRuns);
      await loadRunDetail(res.run_id);
      setShowUpload(false);
      setCustomFile(null);
      setActiveTab("inbox");
    } catch (err) {
      setBackendError(err instanceof Error ? err.message : "Unggah gagal");
    } finally {
      setUploadingCustom(false);
    }
  }

  async function handleResumeSubmit(
    runId: string,
    payload: {
      human_decision: string;
      human_notes: string;
      final_response: string;
    }
  ) {
    const updated = await api.resumeRun(runId, payload);
    const latestRuns = await api.runs();
    setRunsData(latestRuns);
    return updated;
  }

  const metrics = runsData?.metrics;
  const allRuns: AgentRunSummary[] = useMemo(
    () => runsData?.runs || [],
    [runsData]
  );

  const filteredRuns = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return allRuns;
    return allRuns.filter(
      (r) =>
        r.run_id.toLowerCase().includes(q) ||
        r.subject.toLowerCase().includes(q) ||
        r.sender_email.toLowerCase().includes(q) ||
        (r.audit_json?.invoice_number || "").toLowerCase().includes(q)
    );
  }, [allRuns, searchQuery]);

  const navItems: Array<{
    id: TabId;
    label: string;
    icon: typeof Inbox;
    meta: string;
  }> = [
    {
      id: "inbox",
      label: "Audit inbox",
      icon: Inbox,
      meta: String(metrics?.total_runs ?? 0),
    },
    {
      id: "knowledge",
      label: "Knowledge base",
      icon: BookOpen,
      meta: String(docs.length),
    },
    {
      id: "eval",
      label: "Evaluations",
      icon: BarChart3,
      meta: evalReport
        ? `${Math.round(evalReport.summary.exact_audit_accuracy)}%`
        : "—",
    },
    {
      id: "n8n",
      label: "Automation & policy",
      icon: Sliders,
      meta: health?.n8n_configured ? "Live" : "Local",
    },
  ];

  const scenarioDotColor = (outcome: string) => {
    if (outcome === "AUTO_APPROVE") return "bg-[var(--semantic-positive)]";
    if (outcome === "BLOCKED") return "bg-[var(--semantic-negative)]";
    return "bg-[var(--accent)]";
  };

  return (
    <div className="flex min-h-screen w-full bg-[var(--surface-page)] text-[var(--text-primary)]">
      {/* Mobile Drawer Backdrop */}
      {mobileNavOpen ? (
        <div
          onClick={() => setMobileNavOpen(false)}
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
        />
      ) : null}

      {/* Left Fixed Sidebar (256px desktop, Graphite deepest surface #0f0f10) */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-[var(--hairline)] bg-[var(--surface-deep)] transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand Row (56px) */}
        <div className="flex h-14 items-center justify-between border-b border-[var(--hairline)] px-4">
          <div className="flex items-center gap-2.5">
            <VeriOpsMark />
            <span className="text-base font-medium leading-none tracking-[-0.01em] text-[var(--text-primary)]">
              VeriOps
            </span>
          </div>
          <button
            type="button"
            onClick={() => setMobileNavOpen(false)}
            className="rounded-lg p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)] lg:hidden"
            aria-label="Tutup menu"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-4 py-4">
          {/* Quiet Search Input */}
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-[var(--text-muted)]"
              strokeWidth={1.5}
            />
            <input
              ref={searchInputRef}
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search"
              className="h-9 w-full rounded-lg border border-[var(--hairline)] bg-[var(--surface-card)] pl-8 pr-8 text-[13px] text-[var(--text-primary)] placeholder-[var(--text-muted)] transition-colors focus:border-[var(--hairline-strong)] focus:outline-none"
            />
            <kbd className="pointer-events-none absolute right-2 top-2 rounded border border-[var(--hairline-strong)] bg-[var(--surface-raised)] px-1.5 py-0.5 font-mono text-[10px] leading-none text-[var(--text-muted)]">
              /
            </kbd>
          </div>

          {/* Navigation Group (24px above label, 8px below, 36px rows, 4px gap) */}
          <div className="mt-6">
            <p className="mb-2 px-2 text-xs text-[var(--text-muted)]">
              Navigation
            </p>
            <nav className="space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setActiveTab(item.id);
                      setMobileNavOpen(false);
                    }}
                    className={`flex h-9 w-full items-center justify-between rounded-lg px-2.5 text-sm transition-colors ${
                      active
                        ? "nav-row-active font-medium"
                        : "border border-transparent text-[var(--text-secondary)] hover:bg-[var(--surface-card)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    <span className="flex items-center gap-2.5">
                      <span className="flex w-4 items-center justify-center">
                        <Icon
                          className={`h-4 w-4 ${
                            active
                              ? "text-[var(--text-primary)]"
                              : "text-[var(--text-muted)]"
                          }`}
                          strokeWidth={1.5}
                        />
                      </span>
                      <span>{item.label}</span>
                    </span>
                    <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                      {item.meta}
                    </span>
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Case Study Simulations Group */}
          <div className="mt-6 border-t border-[var(--hairline)] pt-5">
            <div className="mb-2 flex items-center justify-between px-2">
              <p className="text-xs text-[var(--text-muted)]">
                Simulasi kasus
              </p>
              <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                {scenarios.length}
              </span>
            </div>
            <div className="space-y-1">
              {scenarios.map((sc, idx) => {
                const busy = triggeringId === sc.id;
                return (
                  <button
                    key={sc.id}
                    type="button"
                    disabled={triggeringId !== null}
                    onClick={() => void handleRunScenario(sc)}
                    title={sc.description}
                    className="flex h-8 w-full items-center justify-between gap-2 rounded-lg px-2.5 text-left text-[13px] text-[var(--text-secondary)] transition-colors hover:bg-[var(--surface-card)] hover:text-[var(--text-primary)] disabled:opacity-50"
                  >
                    <span className="flex min-w-0 items-center gap-2.5">
                      <span
                        className={`h-1.5 w-1.5 shrink-0 rounded-full ${scenarioDotColor(
                          sc.expected_outcome
                        )}`}
                      />
                      <span className="truncate">
                        {busy
                          ? "Memproses..."
                          : sc.badge.replace(/^Skenario\s+\d+\s*·\s*/, "")}
                      </span>
                    </span>
                    <span className="shrink-0 font-mono text-xs text-[var(--text-muted)] tabular-nums">
                      0{idx + 1}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>

        {/* Footer Live Connection Status */}
        <div className="border-t border-[var(--hairline)] px-4 py-3">
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="inline-flex shrink-0 items-center gap-2 whitespace-nowrap text-[var(--text-secondary)]">
              <span
                className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                  health?.db_ok
                    ? "bg-[var(--semantic-positive)]"
                    : "bg-[var(--semantic-negative)]"
                }`}
              />
              {health?.db_ok ? "pgvector aktif" : "Offline"}
            </span>
            <span className="min-w-0 truncate font-mono text-[11px] text-[var(--text-muted)]">
              {health?.llm_mode === "demo-deterministic"
                ? "demo"
                : health?.llm_mode?.replace("gemini:", "") || "—"}
            </span>
          </div>
        </div>
      </aside>

      {/* Fluid Main Content Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Quiet 56px Top Bar */}
        <header className="flex h-14 items-center justify-between border-b border-[var(--hairline)] px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--surface-card)] hover:text-[var(--text-primary)] lg:hidden"
              aria-label="Buka navigasi"
            >
              <Menu className="h-4 w-4" strokeWidth={1.5} />
            </button>
            <span className="text-sm text-[var(--text-secondary)]">
              {TAB_TITLES[activeTab].title}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void refreshAll()}
              className="btn-secondary inline-flex h-8 items-center gap-2 rounded-lg px-3 text-xs font-medium"
            >
              <RefreshCw
                className="h-3.5 w-3.5 text-[var(--text-muted)]"
                strokeWidth={1.5}
              />
              Muat ulang
            </button>
            <button
              type="button"
              onClick={() => setShowUpload((v) => !v)}
              className="btn-primary inline-flex h-8 items-center gap-2 rounded-lg px-3 text-xs font-medium"
            >
              <Upload className="h-3.5 w-3.5" strokeWidth={1.5} />
              Upload faktur
            </button>
          </div>
        </header>

        {/* Fluid Workspace Container (capped at 1440px) */}
        <main className="enter-panel mx-auto w-full max-w-[1440px] flex-1 px-6 py-6 lg:px-8 lg:py-8">
          {/* Page Context Header */}
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h1 className="text-[28px] font-normal leading-[1.15] tracking-[-0.02em] text-[var(--text-primary)]">
              {TAB_TITLES[activeTab].title}{" "}
              <span className="text-[var(--text-muted)]">
                {activeTab === "inbox" ? "Desember 2026" : ""}
              </span>
            </h1>
            <p className="text-[13px] text-[var(--text-muted)]">
              {TAB_TITLES[activeTab].subtitle}
            </p>
          </div>

          {initialLoading && !health ? (
            <div className="mt-4 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-card)] px-4 py-3 text-[13px] text-[var(--text-secondary)]">
              Menghubungkan ke server VeriOps (pada cloud free tier, wake-up pertama dapat memakan 20–40 detik)
            </div>
          ) : null}

          {backendError ? (
            <div className="mt-4 rounded-lg border border-[rgba(229,72,77,0.3)] bg-[rgba(229,72,77,0.08)] px-4 py-3 text-[13px] text-[var(--semantic-negative)]">
              Koneksi backend terputus: {backendError}
            </div>
          ) : null}

          {/* Collapsible Custom Upload Form */}
          {showUpload ? (
            <form
              onSubmit={handleCustomUpload}
              className="mt-5 rounded-xl border border-[var(--hairline-strong)] bg-[var(--surface-card)] p-5"
            >
              <div className="flex items-center justify-between">
                <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
                  Unggah faktur PDF atau kirim pesan dispute
                </h2>
                <button
                  type="button"
                  onClick={() => setShowUpload(false)}
                  className="text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                >
                  Tutup
                </button>
              </div>
              <div className="mt-4 grid grid-cols-1 gap-3 text-[13px] md:grid-cols-2">
                <input
                  type="email"
                  required
                  value={customEmail}
                  onChange={(e) => setCustomEmail(e.target.value)}
                  placeholder="Email pengirim vendor"
                  className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] focus:outline-none"
                />
                <input
                  type="text"
                  required
                  value={customSubject}
                  onChange={(e) => setCustomSubject(e.target.value)}
                  placeholder="Subjek"
                  className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] focus:outline-none"
                />
                <textarea
                  rows={2}
                  value={customBody}
                  onChange={(e) => setCustomBody(e.target.value)}
                  placeholder="Isi pesan (kosongkan PDF untuk jalur sengketa)"
                  className="rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] p-3 text-[var(--text-primary)] focus:outline-none md:col-span-2"
                />
                <input
                  type="file"
                  accept=".pdf"
                  onChange={(e) => setCustomFile(e.target.files?.[0] || null)}
                  className="rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] p-1.5 text-xs text-[var(--text-secondary)] file:mr-3 file:rounded-md file:border file:border-[var(--hairline-strong)] file:bg-[var(--surface-raised)] file:px-3 file:py-1 file:text-xs file:text-[var(--text-primary)]"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={uploadingCustom}
                    className="btn-primary h-9 rounded-lg px-5 text-[13px] font-medium disabled:opacity-50"
                  >
                    {uploadingCustom ? "Memproses" : "Jalankan audit"}
                  </button>
                </div>
              </div>
            </form>
          ) : null}

          {/* TAB 1: AUDIT INBOX */}
          {activeTab === "inbox" ? (
            <div className="mt-6 space-y-6">
              {/* 4 Compact Stat Cards — Numbers Only, Uniform Height */}
              <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
                  <p className="text-[13px] text-[var(--text-secondary)]">
                    Overcharge dicegah
                  </p>
                  <p className="mt-2 font-mono text-[28px] font-medium leading-none tracking-[-0.02em] text-[var(--text-primary)] tabular-nums">
                    {formatIDR(metrics?.overcharge_prevented_idr || 0)}
                  </p>
                  <p className="mt-2.5 font-mono text-xs text-[var(--semantic-positive)] tabular-nums">
                    Dari {metrics?.total_runs ?? 0} total run audit
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
                  <p className="text-[13px] text-[var(--text-secondary)]">
                    Menunggu review
                  </p>
                  <p
                    className={`mt-2 font-mono text-[28px] font-medium leading-none tracking-[-0.02em] tabular-nums ${
                      (metrics?.awaiting_hitl ?? 0) > 0
                        ? "text-[var(--accent)]"
                        : "text-[var(--text-primary)]"
                    }`}
                  >
                    {metrics?.awaiting_hitl ?? 0}
                  </p>
                  <p className="mt-2.5 font-mono text-xs text-[var(--text-muted)]">
                    Memerlukan keputusan HITL
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
                  <p className="text-[13px] text-[var(--text-secondary)]">
                    Selesai otomatis
                  </p>
                  <p className="mt-2 font-mono text-[28px] font-medium leading-none tracking-[-0.02em] text-[var(--text-primary)] tabular-nums">
                    {metrics?.auto_resolved ?? 0}
                  </p>
                  <p className="mt-2.5 font-mono text-xs text-[var(--text-muted)]">
                    Sesuai SOP Aturan 2.1
                  </p>
                </div>

                <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
                  <p className="text-[13px] text-[var(--text-secondary)]">
                    Diblokir guardrail
                  </p>
                  <p className="mt-2 font-mono text-[28px] font-medium leading-none tracking-[-0.02em] text-[var(--text-primary)] tabular-nums">
                    {metrics?.blocked_security ?? 0}
                  </p>
                  <p className="mt-2.5 font-mono text-xs text-[var(--text-muted)]">
                    Prompt injection dicegah
                  </p>
                </div>
              </section>

              {/* Asymmetric Data Moment: 8-col Reconciliation Chart + 4-col Run Queue */}
              <section className="grid grid-cols-1 gap-4 xl:grid-cols-12">
                <div className="xl:col-span-8">
                  <ReconciliationChart
                    runs={allRuns}
                    selectedRunId={selectedRunId}
                    onSelectRun={(id) => void loadRunDetail(id)}
                  />
                </div>

                <div className="flex flex-col rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] xl:col-span-4">
                  <div className="flex items-center justify-between border-b border-[var(--hairline)] px-4 py-3">
                    <h2 className="text-[13px] font-medium text-[var(--text-primary)]">
                      Antrean eksekusi
                    </h2>
                    <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
                      {filteredRuns.length} item
                    </span>
                  </div>
                  <div className="max-h-[268px] flex-1 divide-y divide-[var(--hairline)] overflow-y-auto">
                    {filteredRuns.length === 0 ? (
                      <p className="p-6 text-center text-[13px] text-[var(--text-muted)]">
                        Tidak ada run yang cocok
                      </p>
                    ) : (
                      filteredRuns.map((r) => {
                        const isSelected = r.run_id === selectedRunId;
                        const overcharge = r.audit_json?.overcharge_idr || 0;
                        const dot =
                          r.status === "AWAITING_HUMAN_REVIEW"
                            ? "bg-[var(--accent)]"
                            : r.status === "BLOCKED_GUARDRAIL"
                            ? "bg-[var(--semantic-negative)]"
                            : "bg-[var(--semantic-positive)]";
                        return (
                          <button
                            key={r.run_id}
                            type="button"
                            onClick={() => void loadRunDetail(r.run_id)}
                            className={`flex w-full items-center justify-between gap-3 px-4 py-2.5 text-left transition-colors ${
                              isSelected
                                ? "bg-[var(--surface-raised)]"
                                : "hover:bg-[rgba(237,237,237,0.03)]"
                            }`}
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <span
                                  className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`}
                                />
                                <span className="truncate text-[13px] font-medium text-[var(--text-primary)]">
                                  {r.subject}
                                </span>
                              </div>
                              <p className="mt-0.5 pl-3.5 font-mono text-xs text-[var(--text-muted)]">
                                {r.run_id} · {r.vendor_id || "Eksternal"}
                              </p>
                            </div>
                            <div className="shrink-0 text-right font-mono text-xs tabular-nums">
                              {overcharge > 0 ? (
                                <span className="text-[var(--accent)]">
                                  +{formatIDR(overcharge)}
                                </span>
                              ) : (
                                <span className="text-[var(--text-muted)]">
                                  {r.human_decision || r.decision || r.status}
                                </span>
                              )}
                            </div>
                          </button>
                        );
                      })
                    )}
                  </div>
                </div>
              </section>

              {/* Full-Width Run Inspector & HITL Decision Workbench */}
              <section>
                <RunInspector
                  run={selectedRun}
                  loading={loadingDetail}
                  onResumed={(updated) => setSelectedRun(updated)}
                  onResumeSubmit={handleResumeSubmit}
                />
              </section>
            </div>
          ) : null}

          {/* TAB 2: KNOWLEDGE BASE */}
          {activeTab === "knowledge" ? (
            <div className="mt-6">
              <KnowledgeTab
                docs={docs}
                onDocsUpdated={async () => {
                  const k = await api.knowledgeDocs();
                  setDocs(k.documents);
                }}
              />
            </div>
          ) : null}

          {/* TAB 3: EVALUATIONS */}
          {activeTab === "eval" ? (
            <div className="mt-6">
              <EvalTab
                report={evalReport}
                onReportUpdated={(rep) => setEvalReport(rep)}
              />
            </div>
          ) : null}

          {/* TAB 4: AUTOMATION & POLICY */}
          {activeTab === "n8n" ? (
            <div className="mt-6">
              <N8nPolicyTab
                health={health}
                onPolicyUpdated={async () => {
                  const h = await api.health();
                  setHealth(h);
                }}
              />
            </div>
          ) : null}
        </main>
      </div>
    </div>
  );
}
