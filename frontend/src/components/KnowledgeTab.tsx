"use client";

import { useState } from "react";
import { ArrowUpRight, Search, Upload } from "lucide-react";
import { API_BASE, CitationItem, KnowledgeDoc, api } from "@/lib/api";

interface KnowledgeTabProps {
  docs: KnowledgeDoc[];
  onDocsUpdated: () => Promise<void>;
}

export function KnowledgeTab({ docs, onDocsUpdated }: KnowledgeTabProps) {
  const [query, setQuery] = useState(
    "diskon volume minimal 80 kg kopi dan syarat kenaikan harga H-14"
  );
  const [vendorFilter, setVendorFilter] = useState<string>("VND-042");
  const [mode, setMode] = useState<"hybrid" | "vector_only" | "fts_only">("hybrid");
  const [results, setResults] = useState<CitationItem[]>([]);
  const [searching, setSearching] = useState(false);

  const [uploadDocType, setUploadDocType] = useState("SOP");
  const [uploadVendorId, setUploadVendorId] = useState("");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      const res = await api.searchKnowledge({
        query,
        vendor_id: vendorFilter === "ALL" ? null : vendorFilter,
        mode,
        top_k: 4,
      });
      setResults(res.results);
    } finally {
      setSearching(false);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setUploadMsg(null);
    try {
      const form = new FormData();
      form.append("file", uploadFile);
      form.append("doc_type", uploadDocType);
      if (uploadVendorId.trim()) {
        form.append("vendor_id", uploadVendorId.trim());
      }
      const res = await api.uploadKnowledge(form);
      setUploadMsg(
        `Terindeks: ${String(res.doc_name)} (${String(res.chunks_indexed)} chunks · ${String(res.embedding_mode)})`
      );
      setUploadFile(null);
      await onDocsUpdated();
    } catch (err) {
      setUploadMsg(err instanceof Error ? err.message : "Gagal mengunggah PDF");
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Indexed Documents + Upload */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
              Dokumen terindeks
            </h2>
            <span className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {docs.length} file
            </span>
          </div>

          <div className="mt-4 divide-y divide-[var(--hairline)] rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)]">
            {docs.map((doc) => (
              <div
                key={doc.doc_name}
                className="flex items-center justify-between gap-3 px-4 py-3 text-[13px]"
              >
                <div className="min-w-0">
                  <a
                    href={`${API_BASE}/api/v1/files/doc/${doc.doc_name}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 font-medium text-[var(--text-primary)] transition-colors hover:text-[var(--accent)]"
                  >
                    <span className="truncate">{doc.doc_name}</span>
                    <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" strokeWidth={1.5} />
                  </a>
                  <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                    {doc.doc_type === "CONTRACT" ? "Kontrak vendor" : "SOP global"} ·{" "}
                    {doc.vendor_id || "Semua vendor"}
                  </p>
                </div>
                <div className="shrink-0 text-right font-mono text-xs text-[var(--text-muted)] tabular-nums">
                  <div>{doc.chunks} chunks</div>
                  <div>{doc.pages} hal</div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <form
          onSubmit={handleUpload}
          className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5"
        >
          <h3 className="text-[15px] font-medium text-[var(--text-primary)]">
            Tambah kontrak atau SOP
          </h3>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            PDF akan dipecah per pasal dan diindeks ke pgvector serta PostgreSQL full-text search.
          </p>

          <div className="mt-4 space-y-3 text-[13px]">
            <div className="grid grid-cols-2 gap-3">
              <select
                value={uploadDocType}
                onChange={(e) => setUploadDocType(e.target.value)}
                className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] focus:outline-none"
              >
                <option value="SOP">SOP (Global)</option>
                <option value="CONTRACT">Kontrak vendor</option>
              </select>
              <input
                type="text"
                value={uploadVendorId}
                onChange={(e) => setUploadVendorId(e.target.value)}
                placeholder="Vendor ID (VND-042)"
                className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:outline-none"
              />
            </div>

            <input
              type="file"
              accept=".pdf"
              onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
              className="block w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] p-2 text-xs text-[var(--text-secondary)] file:mr-3 file:rounded-md file:border file:border-[var(--hairline-strong)] file:bg-[var(--surface-raised)] file:px-3 file:py-1 file:text-xs file:font-medium file:text-[var(--text-primary)]"
            />

            <button
              type="submit"
              disabled={!uploadFile || uploading}
              className="btn-primary inline-flex h-9 w-full items-center justify-center gap-2 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
            >
              <Upload className="h-4 w-4" strokeWidth={1.5} />
              {uploading ? "Mengindeks dokumen" : "Indeks ke pgvector & BM25"}
            </button>

            {uploadMsg ? (
              <p className="text-xs text-[var(--semantic-positive)]">{uploadMsg}</p>
            ) : null}
          </div>
        </form>
      </div>

      {/* Live Hybrid Search Workbench */}
      <div className="rounded-xl border border-[var(--hairline)] bg-[var(--surface-card)] p-5 lg:col-span-7">
        <h2 className="text-[15px] font-medium text-[var(--text-primary)]">
          Uji pencarian Hybrid RAG & isolasi vendor
        </h2>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Bandingkan hasil Hybrid (pgvector + BM25 RRF + reranker) melawan vector-only dan full-text search.
        </p>

        <form onSubmit={handleSearch} className="mt-4 space-y-3">
          <div className="relative">
            <Search
              className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]"
              strokeWidth={1.5}
            />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Cari pasal kontrak atau SOP"
              className="h-9 w-full rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] pl-9 pr-3 text-[13px] text-[var(--text-primary)] placeholder-[var(--text-muted)] focus:border-[rgba(237,237,237,0.3)] focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3 text-[13px]">
            <select
              value={mode}
              onChange={(e) =>
                setMode(e.target.value as "hybrid" | "vector_only" | "fts_only")
              }
              className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] focus:outline-none"
            >
              <option value="hybrid">Hybrid (pgvector + BM25 RRF)</option>
              <option value="vector_only">Vector only (pgvector)</option>
              <option value="fts_only">BM25 / Full-text only</option>
            </select>

            <select
              value={vendorFilter}
              onChange={(e) => setVendorFilter(e.target.value)}
              className="h-9 rounded-lg border border-[var(--hairline-strong)] bg-[var(--surface-deep)] px-3 text-[var(--text-primary)] focus:outline-none"
            >
              <option value="VND-042">Scope: VND-042 (Kopi Gayo) + SOP</option>
              <option value="VND-019">Scope: VND-019 (Kemasan Jaya) + SOP</option>
              <option value="ALL">Scope: Admin (Semua)</option>
            </select>

            <button
              type="submit"
              disabled={searching}
              className="btn-primary h-9 rounded-lg px-4 text-[13px] font-medium disabled:opacity-50"
            >
              {searching ? "Mencari" : "Cari"}
            </button>
          </div>
        </form>

        <div className="mt-5 space-y-2.5">
          {results.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[var(--hairline)] px-4 py-8 text-center text-[13px] text-[var(--text-muted)]">
              Klik Cari untuk melihat peringkat chunk dan skor kemiripan
            </div>
          ) : (
            results.map((r, i) => (
              <div
                key={r.chunk_id}
                className="rounded-lg border border-[var(--hairline)] bg-[var(--surface-deep)] p-4 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[var(--text-muted)]">
                      0{i + 1}
                    </span>
                    <span className="font-medium text-[var(--text-primary)]">
                      {r.doc_name}
                    </span>
                    <span className="rounded border border-[var(--hairline-strong)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--text-muted)]">
                      Hal. {r.page_number}
                    </span>
                  </div>
                  <span className="font-mono text-[var(--text-secondary)] tabular-nums">
                    skor {r.final_score.toFixed(4)} · vec {r.vector_score.toFixed(2)} · bm25{" "}
                    {r.fts_score.toFixed(2)}
                  </span>
                </div>
                <p className="mt-1 text-[var(--text-muted)]">
                  {r.section_title} · {r.vendor_id || "Global SOP"}
                </p>
                <p className="mt-2 leading-relaxed text-[var(--text-secondary)]">
                  {r.content}
                </p>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
