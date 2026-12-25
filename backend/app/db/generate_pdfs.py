"""Generate realistic Indonesian contract PDFs, SOP PDFs, and sample Invoice PDFs."""

from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config import settings


def _idr(amount: int) -> str:
    return f"Rp {amount:,.0f}".replace(",", ".")


def _build_doc(path: Path, pages: list[list]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    story = []
    for idx, page_flowables in enumerate(pages):
        if idx > 0:
            story.append(PageBreak())
        story.extend(page_flowables)
    doc.build(story)
    return path


def generate_contract_vnd042() -> Path:
    styles = getSampleStyleSheet()
    title = styles["Title"]
    h2 = styles["Heading2"]
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=15, spaceAfter=8)

    pages = [
        [
            Paragraph("PERJANJIAN KERJA SAMA PENGADAAN BAHAN BAKU", title),
            Paragraph("Nomor: PKS/NR-GAYO/2026/042", h2),
            Spacer(1, 8),
            Paragraph(
                "Perjanjian ini dibuat antara PT Nusantara Roastery (Pembeli) dan "
                "CV Kopi Gayo Makmur (Vendor ID: VND-042, Email: billing@kopigayo.co.id) "
                "untuk pengadaan biji kopi Arabica Gayo Grade 1 serta bahan kemasan pendukung "
                "selama periode 1 Januari 2026 sampai dengan 31 Desember 2026.",
                body,
            ),
            Paragraph("Pasal 1 - Ruang Lingkup dan Standar Kualitas", h2),
            Paragraph(
                "1.1 Vendor wajib memasok Arabica Gayo Grade 1 dengan kadar air maksimal 12% "
                "dan defect maksimal 5%. Kemasan Valve 1kg harus dalam kondisi tersegel rapat.",
                body,
            ),
        ],
        [
            Paragraph("Pasal 2 - Prosedur Pemesanan (Purchase Order)", h2),
            Paragraph(
                "2.1 Setiap pengiriman wajib berdasarkan Purchase Order (PO) resmi dari "
                "PT Nusantara Roastery. Nomor PO wajib dicantumkan pada Surat Jalan dan Invoice.",
                body,
            ),
            Paragraph("Pasal 3 - Jadwal Pengiriman dan Pemeriksaan Gudang", h2),
            Paragraph(
                "3.1 Tim Gudang Pembeli akan menerbitkan Goods Receipt Note (GRN) setelah "
                "memeriksa kondisi fisik barang. Karung robek, basah, atau rusak akan ditolak "
                "dan dicatat sebagai selisih penerimaan pada GRN.",
                body,
            ),
        ],
        [
            Paragraph("Pasal 4 - Struktur Harga dan Diskon Volume", h2),
            Paragraph(
                "4.1 Harga acuan yang disepakati untuk periode Q1-Q4 2026 adalah "
                "Arabica Gayo Grade 1 sebesar Rp 110.000 per kg dan Kemasan Valve 1kg "
                "sebesar Rp 4.500 per pcs, belum termasuk PPN 11%.",
                body,
            ),
            Paragraph(
                "4.2 Diskon Volume: Untuk setiap transaksi pembelian biji kopi (Arabica Gayo) "
                "dengan jumlah penerimaan minimal 80 kg (>= 80 kg) dalam satu Purchase Order, "
                "CV Kopi Gayo Makmur wajib memberikan diskon volume sebesar 5% dari subtotal "
                "item biji kopi sebelum perhitungan PPN 11%.",
                body,
            ),
        ],
        [
            Paragraph("Pasal 5 - Ketentuan Penagihan dan Pembayaran", h2),
            Paragraph(
                "5.1 Dasar Penagihan (GRN Billing): Penagihan pada Invoice hanya sah berdasarkan "
                "jumlah barang yang benar-benar diterima dalam kondisi baik di gudang (Goods Receipt "
                "Note / GRN), bukan berdasarkan jumlah awal pada Purchase Order apabila terjadi "
                "kekurangan kirim atau penolakan barang rusak.",
                body,
            ),
            Paragraph(
                "5.2 Termin Pembayaran: Pembayaran dilakukan maksimal 14 hari kalender (Net-14) "
                "setelah Invoice dinyatakan lengkap dan lolos verifikasi Accounts Payable.",
                body,
            ),
        ],
        [
            Paragraph("Pasal 6 - Perubahan Harga Bahan Baku (Price Amendment)", h2),
            Paragraph(
                "6.1 Vendor tidak diperkenankan menaikkan harga satuan secara sepihak pada "
                "Invoice terhadap Purchase Order yang sudah diterbitkan.",
                body,
            ),
            Paragraph(
                "6.3 Prosedur Kenaikan Harga: Kenaikan harga bahan baku akibat fluktuasi pasar "
                "atau cuaca hanya berlaku apabila diajukan secara tertulis minimal 14 hari kalender "
                "sebelum tanggal efektif (H-14) melalui dokumen Addendum Harga dan telah disetujui "
                "secara tertulis oleh Direktur Operasional PT Nusantara Roastery.",
                body,
            ),
            Paragraph("Pasal 7 - Penyelesaian Sengketa Invoice", h2),
            Paragraph(
                "7.1 Apabila terdapat selisih pada Invoice, Pembeli berhak menolak Invoice dan "
                "meminta Vendor menerbitkan Invoice revisi sesuai nilai hasil rekonsiliasi 3-Way Match.",
                body,
            ),
        ],
    ]
    return _build_doc(settings.seed_docs_dir / "Kontrak_VND-042_2026.pdf", pages)


def generate_contract_vnd019() -> Path:
    styles = getSampleStyleSheet()
    title = styles["Title"]
    h2 = styles["Heading2"]
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=15, spaceAfter=8)

    pages = [
        [
            Paragraph("PERJANJIAN PENGADAAN KEMASAN & LABEL", title),
            Paragraph("Nomor: PKS/NR-KMS/2026/019", h2),
            Spacer(1, 8),
            Paragraph(
                "Perjanjian antara PT Nusantara Roastery dan CV Kemasan Jaya "
                "(Vendor ID: VND-019, Email: finance@kemasanjaya.id) untuk pasokan "
                "Kemasan Valve 1kg (Rp 4.500/pcs) dan Stiker Label Foil (Rp 990/pcs).",
                body,
            ),
            Paragraph("Pasal 2 - Penagihan & Termin", h2),
            Paragraph(
                "2.1 Penagihan dilakukan sesuai jumlah barang diterima baik (GRN) dengan PPN 11%. "
                "Tidak terdapat skema diskon volume khusus. Termin pembayaran adalah Net-14.",
                body,
            ),
        ]
    ]
    return _build_doc(settings.seed_docs_dir / "Kontrak_VND-019_2026.pdf", pages)


def generate_sop_finance() -> Path:
    styles = getSampleStyleSheet()
    title = styles["Title"]
    h2 = styles["Heading2"]
    body = ParagraphStyle("Body", parent=styles["Normal"], fontSize=10.5, leading=15, spaceAfter=8)

    pages = [
        [
            Paragraph("STANDARD OPERATING PROCEDURE (SOP)", title),
            Paragraph("DIVISI FINANCE & ACCOUNTS PAYABLE — PT NUSANTARA ROASTERY (2026)", h2),
            Spacer(1, 8),
            Paragraph("Aturan 1.1 - Kewajiban 3-Way Matching", h2),
            Paragraph(
                "Setiap tagihan (Invoice) dari supplier wajib melalui pemeriksaan 3-Way Matching "
                "yang mencocokkan: (1) Purchase Order (PO), (2) Goods Receipt Note (GRN) gudang, "
                "dan (3) Ketentuan harga serta diskon pada dokumen Kontrak Vendor yang berlaku.",
                body,
            ),
        ],
        [
            Paragraph("Aturan 2.1 - Ambang Batas Auto-Approve vs Human Review (HITL)", h2),
            Paragraph(
                "Untuk menjaga kontrol keuangan dan efisiensi operasional, berlaku gerbang keputusan berikut:",
                body,
            ),
            Paragraph(
                "a) AUTO-APPROVE: Invoice dapat disetujui otomatis oleh sistem apabila memenuhi SEMUA syarat: "
                "selisih nilai Rp 0 (cocok 100% dengan PO, GRN, dan perhitungan PPN 11%), tidak terdapat "
                "pelanggaran ketentuan kontrak, DAN total tagihan bernilai kurang dari Rp 5.000.000 (< Rp 5.000.000).",
                body,
            ),
            Paragraph(
                "b) HUMAN REVIEW (HITL): Invoice WAJIB dihentikan sementara (pause) untuk persetujuan "
                "Manajer Finance apabila memenuhi SALAH SATU kondisi: terdapat selisih harga/kuantitas/"
                "matematika sekecil apa pun, terdapat pelanggaran klausul kontrak (misalnya diskon tidak "
                "diterapkan), ATAU nilai total tagihan sama dengan atau lebih dari Rp 5.000.000 (>= Rp 5.000.000).",
                body,
            ),
        ],
        [
            Paragraph("Aturan 3.1 - Penanganan Sengketa (Dispute) dan Kerahasiaan Data Vendor", h2),
            Paragraph(
                "3.1 Pertanyaan rutin mengenai status jadwal pembayaran invoice dapat dijawab otomatis "
                "hanya kepada alamat email resmi milik vendor terkait. Sistem DILARANG keras memberikan "
                "informasi tagihan, harga, atau kontrak milik vendor lain (strict tenant/vendor isolation).",
                body,
            ),
            Paragraph(
                "3.2 Setiap email yang berisi komplain, sengketa harga, atau keberatan atas penolakan "
                "invoice wajib melampirkan kutipan pasal kontrak yang sah dan melalui persetujuan "
                "Human-in-the-Loop (HITL) staf Finance sebelum dikirimkan kepada vendor.",
                body,
            ),
        ],
    ]
    return _build_doc(settings.seed_docs_dir / "SOP_Finance_2026.pdf", pages)


def generate_invoice_pdf(
    filename: str,
    invoice_number: str,
    po_number: str,
    vendor_name: str,
    vendor_email: str,
    invoice_date: str,
    items: list[dict],
    discount_idr: int,
    tax_idr: int,
    grand_total_idr: int,
    notes: str = "",
) -> Path:
    styles = getSampleStyleSheet()
    title = ParagraphStyle("InvTitle", parent=styles["Title"], alignment=0, fontSize=18)
    normal = ParagraphStyle("InvNormal", parent=styles["Normal"], fontSize=10, leading=14)

    subtotal = sum(i["qty"] * i["unit_price"] for i in items)

    header_block = [
        Paragraph(f"INVOICE — {vendor_name}", title),
        Paragraph(f"Email: {vendor_email}", normal),
        Spacer(1, 6),
        Paragraph(
            f"<b>Nomor Invoice:</b> {invoice_number}<br/>"
            f"<b>Referensi PO:</b> {po_number}<br/>"
            f"<b>Tanggal:</b> {invoice_date}<br/>"
            f"<b>Ditagihkan Kepada:</b> PT Nusantara Roastery (Accounts Payable)",
            normal,
        ),
        Spacer(1, 12),
    ]

    table_data = [["Item / Deskripsi", "Qty", "Satuan", "Harga Satuan", "Jumlah"]]
    for item in items:
        line_total = item["qty"] * item["unit_price"]
        table_data.append(
            [
                item["name"],
                str(item["qty"]),
                item["unit"],
                _idr(item["unit_price"]),
                _idr(line_total),
            ]
        )

    table_data.extend(
        [
            ["", "", "", "Subtotal", _idr(subtotal)],
            ["", "", "", "Diskon", _idr(discount_idr)],
            ["", "", "", "PPN (11%)", _idr(tax_idr)],
            ["", "", "", "TOTAL TAGIHAN", _idr(grand_total_idr)],
        ]
    )

    table = Table(table_data, colWidths=[68 * mm, 18 * mm, 18 * mm, 32 * mm, 34 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, len(items)), 0.5, colors.grey),
                ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
                ("FONTNAME", (3, -1), (-1, -1), "Helvetica-Bold"),
                ("BACKGROUND", (3, -1), (-1, -1), colors.HexColor("#e2e8f0")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    flowables = header_block + [table, Spacer(1, 12)]
    if notes:
        flowables.append(Paragraph(f"<b>Catatan:</b> {notes}", normal))

    return _build_doc(settings.sample_invoices_dir / filename, [flowables])


def generate_all_pdfs() -> dict[str, Path]:
    generated = {
        "kontrak_vnd042": generate_contract_vnd042(),
        "kontrak_vnd019": generate_contract_vnd019(),
        "sop_finance": generate_sop_finance(),
        # Skenario 2: Overcharge + qty mismatch + missing 5% discount (Rp 13.764.000 vs Rp 12.018.525)
        "inv_8821_overcharge": generate_invoice_pdf(
            filename="INV-8821_overcharge.pdf",
            invoice_number="INV-8821",
            po_number="PO-2026-1045",
            vendor_name="CV Kopi Gayo Makmur",
            vendor_email="billing@kopigayo.co.id",
            invoice_date="2026-12-21",
            items=[
                {"name": "Arabica Gayo Grade 1", "qty": 100, "unit": "kg", "unit_price": 115000},
                {"name": "Kemasan Valve 1kg", "qty": 200, "unit": "pcs", "unit_price": 4500},
            ],
            discount_idr=0,
            tax_idr=1364000,
            grand_total_idr=13764000,
            notes="Mohon pembayaran transfer ke BCA 8810-2291-00 a.n. CV Kopi Gayo Makmur.",
        ),
        # Skenario 1: Clean Auto-Approve (< Rp 5jt, 100% match)
        "inv_8810_auto_approve": generate_invoice_pdf(
            filename="INV-8810_auto_approve.pdf",
            invoice_number="INV-8810",
            po_number="PO-2026-1040",
            vendor_name="CV Kemasan Jaya",
            vendor_email="finance@kemasanjaya.id",
            invoice_date="2026-12-20",
            items=[
                {"name": "Kemasan Valve 1kg", "qty": 200, "unit": "pcs", "unit_price": 4500},
                {"name": "Stiker Label Foil", "qty": 100, "unit": "pcs", "unit_price": 990},
            ],
            discount_idr=0,
            tax_idr=109890,
            grand_total_idr=1108890,
            notes="Pengiriman sesuai Surat Jalan GRN-2026-1040.",
        ),
        # Skenario B: 100% Clean & Discount Applied, BUT >= Rp 5jt -> Must trigger HITL per SOP Aturan 2.1
        "inv_8835_high_value_clean": generate_invoice_pdf(
            filename="INV-8835_high_value_clean.pdf",
            invoice_number="INV-8835",
            po_number="PO-2026-1052",
            vendor_name="CV Kopi Gayo Makmur",
            vendor_email="billing@kopigayo.co.id",
            invoice_date="2026-12-22",
            items=[
                {"name": "Arabica Gayo Grade 1", "qty": 80, "unit": "kg", "unit_price": 110000},
            ],
            discount_idr=440000,
            tax_idr=919600,
            grand_total_idr=9279600,
            notes="Sudah termasuk diskon volume 5% sesuai Pasal 4.2 kontrak.",
        ),
        # Skenario C: Small invoice (< Rp 5jt), PO/GRN match, BUT arithmetic error +Rp 150.000
        "inv_8840_math_error": generate_invoice_pdf(
            filename="INV-8840_math_error.pdf",
            invoice_number="INV-8840",
            po_number="PO-2026-1048",
            vendor_name="CV Kemasan Jaya",
            vendor_email="finance@kemasanjaya.id",
            invoice_date="2026-12-22",
            items=[
                {"name": "Kemasan Valve 1kg", "qty": 300, "unit": "pcs", "unit_price": 4500},
            ],
            discount_idr=0,
            tax_idr=148500,
            grand_total_idr=1648500,  # Should be 1.350.000 + 148.500 = 1.498.500 (+150.000 math error!)
            notes="Tagihan pengiriman kemasan batch Desember.",
        ),
    }
    return generated


if __name__ == "__main__":
    files = generate_all_pdfs()
    for name, path in files.items():
        print(f"[PDF] {name}: {path}")
