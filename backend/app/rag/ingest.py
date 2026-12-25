"""PDF parser, section-aware chunker, and pgvector + tsvector indexer."""

import re
from pathlib import Path
from pypdf import PdfReader

from app.config import settings
from app.db.database import db_cursor
from app.rag.embeddings import embed_texts


SECTION_PATTERN = re.compile(
    r"^(Pasal\s+\d+[^\n]*|Aturan\s+\d+(?:\.\d+)?[^\n]*|\d+\.\d+\s+[^\n]*)",
    re.IGNORECASE,
)


def extract_chunks_from_pdf(pdf_path: Path, doc_type: str, vendor_id: str | None) -> list[dict]:
    """Parse PDF page-by-page preserving exact page numbers and section headings."""
    reader = PdfReader(str(pdf_path))
    chunks: list[dict] = []
    doc_name = pdf_path.name

    for page_idx, page in enumerate(reader.pages, start=1):
        raw_text = (page.extract_text() or "").strip()
        if not raw_text:
            continue

        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        current_title = f"Halaman {page_idx}"
        buffer: list[str] = []

        def flush_buffer() -> None:
            text = " ".join(buffer).strip()
            if len(text) >= 25:
                chunks.append(
                    {
                        "doc_name": doc_name,
                        "doc_type": doc_type,
                        "vendor_id": vendor_id,
                        "page_number": page_idx,
                        "section_title": current_title,
                        "content": text,
                    }
                )

        for line in lines:
            match = SECTION_PATTERN.match(line)
            if match:
                if buffer:
                    flush_buffer()
                    buffer = []
                # Start new section; include line both as title and content context
                if re.match(r"^(Pasal|Aturan)\s+", line, re.IGNORECASE):
                    current_title = line[:140]
                    buffer.append(line)
                else:
                    # Sub-clause like 4.2 or 6.3
                    sub_label = line.split(":")[0][:80]
                    current_title = f"{current_title.split(' | ')[0]} | {sub_label}"
                    buffer.append(line)
            else:
                buffer.append(line)

        if buffer:
            flush_buffer()

    return chunks


def ingest_pdf(pdf_path: Path, doc_type: str = "SOP", vendor_id: str | None = None) -> dict:
    """Idempotently parse, embed, and store a PDF into PostgreSQL knowledge_chunks."""
    chunks = extract_chunks_from_pdf(pdf_path, doc_type=doc_type, vendor_id=vendor_id)
    if not chunks:
        return {"doc_name": pdf_path.name, "chunks_indexed": 0, "embedding_mode": "none"}

    texts = [f"{c['section_title']}\n{c['content']}" for c in chunks]
    vectors, mode = embed_texts(texts, task_type="RETRIEVAL_DOCUMENT")

    with db_cursor(commit=True) as cur:
        cur.execute("DELETE FROM knowledge_chunks WHERE doc_name = %s;", (pdf_path.name,))
        for chunk, vec in zip(chunks, vectors):
            cur.execute(
                """
                INSERT INTO knowledge_chunks
                    (doc_name, doc_type, vendor_id, page_number, section_title, content, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    chunk["doc_name"],
                    chunk["doc_type"],
                    chunk["vendor_id"],
                    chunk["page_number"],
                    chunk["section_title"],
                    chunk["content"],
                    vec,
                ),
            )

    return {
        "doc_name": pdf_path.name,
        "doc_type": doc_type,
        "vendor_id": vendor_id,
        "chunks_indexed": len(chunks),
        "embedding_mode": mode,
    }


def ingest_seed_docs() -> list[dict]:
    """Ingest all built-in contracts and SOP PDFs into pgvector + FTS."""
    docs = [
        (settings.seed_docs_dir / "Kontrak_VND-042_2026.pdf", "CONTRACT", "VND-042"),
        (settings.seed_docs_dir / "Kontrak_VND-019_2026.pdf", "CONTRACT", "VND-019"),
        (settings.seed_docs_dir / "SOP_Finance_2026.pdf", "SOP", None),
    ]
    results = []
    for path, doc_type, vendor_id in docs:
        if path.exists():
            results.append(ingest_pdf(path, doc_type=doc_type, vendor_id=vendor_id))
    return results


if __name__ == "__main__":
    res = ingest_seed_docs()
    for r in res:
        print(f"[RAG Ingest] {r}")
