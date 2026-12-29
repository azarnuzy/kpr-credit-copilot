"""Render PDF sintetis bergaya dokumen KPR dengan reportlab.

Semua teks dapat diekstrak pypdf. Tiap halaman memuat tanda air DATA SINTETIS.
"""

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#1F3864")
LIGHT = colors.HexColor("#EAF0F8")
GRID = colors.HexColor("#8EA9C1")
RED = colors.HexColor("#B23A48")
RED_BG = colors.HexColor("#FDECEC")
GRAY = colors.HexColor("#555555")
ZEBRA = colors.HexColor("#F5F7FA")

WIDTH = A4[0] - 72  # margin kiri + kanan 36 pt

S = {
    "bank": ParagraphStyle("bank", fontName="Helvetica-Bold", fontSize=13, leading=16, textColor=NAVY),
    "addr": ParagraphStyle("addr", fontName="Helvetica", fontSize=8, leading=10, textColor=GRAY),
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=12, leading=15, textColor=colors.black),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=8.5, leading=11, textColor=GRAY),
    "banner": ParagraphStyle("banner", fontName="Helvetica-Bold", fontSize=8.5, leading=10, textColor=RED),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=9.5, leading=12, textColor=NAVY),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=8.8, leading=11.5),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=7.8, leading=10, textColor=GRAY),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.3, leading=10.5),
    "cellb": ParagraphStyle("cellb", fontName="Helvetica-Bold", fontSize=8.3, leading=10.5),
    "th": ParagraphStyle("th", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white),
    "tiny": ParagraphStyle("tiny", fontName="Helvetica", fontSize=7.4, leading=9.2),
    "tinyb": ParagraphStyle("tinyb", fontName="Helvetica-Bold", fontSize=7.4, leading=9.2),
    "biglabel": ParagraphStyle("biglabel", fontName="Helvetica-Bold", fontSize=10, leading=13, textColor=NAVY),
    "bigval": ParagraphStyle("bigval", fontName="Helvetica-Bold", fontSize=16, leading=20, textColor=NAVY),
}


def rupiah(n: int) -> str:
    return "Rp " + f"{int(n):,}".replace(",", ".")


def angka(n: int) -> str:
    return f"{int(n):,}".replace(",", ".")


def persen(x: float) -> str:
    return f"{x * 100:.2f}".replace(".", ",") + "%"


def _p(text: str, style: str = "cell") -> Paragraph:
    return Paragraph(escape(str(text)), S[style])


def _banner() -> Table:
    t = Table([[Paragraph("DATA SINTETIS - DOKUMEN FIKTIF - BUKAN DOKUMEN RESMI", S["banner"])]],
              colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), RED_BG),
        ("BOX", (0, 0), (-1, -1), 0.7, RED),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _section(text: str) -> Table:
    t = Table([[Paragraph(escape(text), S["h2"])]], colWidths=[WIDTH])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("LINEBELOW", (0, 0), (-1, -1), 0.8, NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def _kop(instansi: str, alamat: str, judul: str, subjudul: str = "") -> list:
    items = [
        Paragraph(escape(instansi), S["bank"]),
        Paragraph(escape(alamat), S["addr"]),
        Spacer(1, 7),
        Paragraph(escape(judul), S["title"]),
    ]
    if subjudul:
        items.append(Paragraph(escape(subjudul), S["subtitle"]))
    items.extend([Spacer(1, 5), _banner(), Spacer(1, 7)])
    return items


def _kv(rows: list[tuple[str, str]], label_width: int = 165) -> Table:
    data = [[_p(k, "cellb"), _p(v, "cell")] for k, v in rows]
    t = Table(data, colWidths=[label_width, WIDTH - label_width])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F4F7FB")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _grid_table(data: list[list], widths: list[float], header: bool = True,
                align_right_from: int | None = None, font: str = "cell") -> Table:
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]
    if header:
        style.extend([
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ])
        style.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]))
    t.setStyle(TableStyle(style))
    return t


def _draw_page(canv, doc):
    # Tanda air diagonal di belakang isi.
    canv.saveState()
    canv.setFont("Helvetica-Bold", 56)
    canv.setFillColor(colors.HexColor("#E2E2E2"))
    canv.translate(A4[0] / 2, A4[1] / 2)
    canv.rotate(33)
    canv.drawCentredString(0, 0, "DATA SINTETIS")
    canv.restoreState()
    # Kaki halaman.
    canv.saveState()
    canv.setStrokeColor(GRID)
    canv.setLineWidth(0.5)
    canv.line(36, 38, A4[0] - 36, 38)
    canv.setFont("Helvetica", 7)
    canv.setFillColor(GRAY)
    canv.drawString(36, 27, "DATA SINTETIS - dokumen fiktif untuk pengujian. Bukan dokumen resmi.")
    canv.drawRightString(A4[0] - 36, 27, f"Halaman {doc.page}")
    canv.restoreState()


def _build(path: Path, story: list, title: str) -> None:
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=32,
        bottomMargin=48,
        title=title,
        author="KPR Copilot (data sintetis)",
        subject="DATA SINTETIS",
        creator="KPR Copilot generator",
        invariant=1,
    )
    doc.build(story, onFirstPage=_draw_page, onLaterPages=_draw_page)


def render_formulir(case: dict, path: Path) -> None:
    f = case["ekstraksi"]["Formulir"]
    uang_muka = f["harga_rumah"] - f["jumlah_pinjaman"]
    story = _kop(
        "PT BANK NUSANTARA SEJAHTERA Tbk",
        "Menara Nusantara, Jl. Merdeka Raya No. 10, Jakarta 10110 | Layanan KPR Konvensional",
        "FORMULIR PERMOHONAN KREDIT PEMILIKAN RUMAH (KPR)",
        "Produk KPR Konvensional - Bunga Tetap | Formulir KPR-F01",
    )
    story += [
        _section("DATA PENGAJUAN"),
        _kv([
            ("Nomor Pengajuan", case["nomor_pengajuan"]),
            ("Tanggal Pengajuan", "2026-09-01"),
            ("Kantor Cabang", case["cabang"]),
        ]),
        Spacer(1, 6),
        _section("A. DATA PEMOHON"),
        _kv([
            ("Nama (sesuai KTP)", f["nama"]),
            ("NIK", case["nik"]),
            ("Pekerjaan", "Karyawan Tetap"),
            ("Nama Perusahaan", case["perusahaan"]),
            ("Alamat Tempat Tinggal", f"{case['alamat_rumah']}, {case['kota']}"),
        ]),
        Spacer(1, 6),
        _section("B. DATA PINJAMAN / PEMBIAYAAN"),
        _kv([
            ("Tujuan Pinjaman", "Pembelian Rumah"),
            ("Harga Rumah", rupiah(f["harga_rumah"])),
            ("Jumlah Pinjaman", rupiah(f["jumlah_pinjaman"])),
            ("Uang Muka", rupiah(uang_muka)),
            ("Tenor (jangka waktu)", f"{f['tenor_bulan']} bulan"),
            ("Suku Bunga Tetap", f"{persen(f['bunga_tahunan'])} per tahun"),
        ]),
        Spacer(1, 6),
        _section("C. DATA PENGHASILAN DAN PENGELUARAN"),
        _kv([
            ("Gaji Bersih Dinyatakan (penghasilan bersih pemohon)",
             f"{rupiah(f['gaji_bersih_dinyatakan'])} per bulan"),
            ("Cicilan Lain Dinyatakan", f"{rupiah(f['cicilan_lain_dinyatakan'])} per bulan"),
        ]),
        Spacer(1, 6),
        _section("D. DATA AGUNAN"),
        _kv([
            ("Jenis Agunan", "Rumah Tinggal"),
            ("Alamat Agunan", case["alamat_agunan"]),
            ("Status Sertifikat", "Hak Milik"),
            ("Luas Tanah / Bangunan", "120 m2 / 90 m2"),
        ]),
        Spacer(1, 8),
        Paragraph(
            "PERNYATAAN PEMOHON: Pemohon menyatakan bahwa seluruh data pada formulir ini benar "
            "dan lengkap. Dokumen ini adalah data sintetis untuk pengujian dan bukan dokumen resmi.",
            S["body"],
        ),
        Spacer(1, 16),
    ]
    ttd = Table([
        [_p("Pemohon,", "body"), _p("Petugas Bank,", "body")],
        [_p("\n\n\n" + f["nama"], "body"), _p("\n\n\nAnalis Kredit", "body")],
    ], colWidths=[WIDTH / 2, WIDTH / 2])
    ttd.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(ttd)
    _build(path, story, "Formulir Permohonan KPR - DATA SINTETIS")


def render_slip(case: dict, path: Path) -> None:
    s = case["ekstraksi"]["SlipGaji"]
    net = s["gaji_bersih"]
    gross = int(round(net * 1.15 / 1000.0) * 1000)
    bpjs = int(round(gross * 0.02 / 1000.0) * 1000)
    pph = gross - net - bpjs
    pokok = int(round(gross * 0.75 / 1000.0) * 1000)
    transport = int(round(gross * 0.10 / 1000.0) * 1000)
    makan = gross - pokok - transport

    story = _kop(
        s["perusahaan"].upper(),
        f"Kawasan Industri Nusantara Blok B-12, {case['kota']} | Divisi Sumber Daya Manusia",
        "SLIP GAJI KARYAWAN",
        "Periode: 01 - 31 Agustus 2026 | Tanggal Bayar: 2026-08-25",
    )
    story += [
        _section("DATA KARYAWAN"),
        _kv([
            ("Nama Perusahaan", s["perusahaan"]),
            ("Nama Karyawan", s["nama"]),
            ("Jabatan", "Staf Senior"),
            ("Status Karyawan", "Karyawan Tetap"),
            ("Departemen", "Operasional"),
        ]),
        Spacer(1, 6),
        _section("RINCIAN PENERIMAAN"),
    ]
    rows = [[_p("Komponen Penerimaan", "th"), _p("Jumlah (Rp)", "th")]]
    for label, val in [("Gaji Pokok", pokok), ("Tunjangan Transportasi", transport),
                       ("Tunjangan Makan", makan), ("Total Penerimaan", gross)]:
        rows.append([_p(label, "cellb" if label.startswith("Total") else "cell"),
                     _p(angka(val), "cellb" if label.startswith("Total") else "cell")])
    t = Table(rows, colWidths=[WIDTH - 150, 150])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, -1), (-1, -1), LIGHT),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    story += [t, Spacer(1, 6), _section("RINCIAN POTONGAN")]
    rows = [[_p("Komponen Potongan", "th"), _p("Jumlah (Rp)", "th")]]
    for label, val in [("BPJS Kesehatan dan Ketenagakerjaan", bpjs), ("PPh 21", pph),
                       ("Total Potongan", bpjs + pph)]:
        rows.append([_p(label, "cellb" if label.startswith("Total") else "cell"),
                     _p(angka(val), "cellb" if label.startswith("Total") else "cell")])
    t = Table(rows, colWidths=[WIDTH - 150, 150])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, GRID),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, -1), (-1, -1), LIGHT),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
    ]))
    story += [t, Spacer(1, 8)]
    net_table = Table(
        [[_p("GAJI BERSIH (DITERIMA)", "biglabel"), _p(rupiah(net), "bigval")]],
        colWidths=[WIDTH - 200, 200],
    )
    net_table.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.9, NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [
        net_table,
        Spacer(1, 8),
        Paragraph(
            "Slip gaji ini adalah data sintetis untuk pengujian dan bukan bukti pembayaran yang sah.",
            S["small"],
        ),
        Spacer(1, 14),
    ]
    ttd = Table([
        [_p("Diterima oleh,", "body"), _p("Dibayarkan oleh,", "body")],
        [_p("\n\n\n" + s["nama"], "body"), _p("\n\n\nHRD " + s["perusahaan"], "body")],
    ], colWidths=[WIDTH / 2, WIDTH / 2])
    ttd.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story.append(ttd)
    _build(path, story, "Slip Gaji - DATA SINTETIS")


def render_mutasi(case: dict, path: Path) -> None:
    m = case["ekstraksi"]["Mutasi"]
    meta = case["mutasi_meta"]
    story = _kop(
        "PT BANK NUSANTARA SEJAHTERA Tbk",
        "Menara Nusantara, Jl. Merdeka Raya No. 10, Jakarta 10110",
        "LAPORAN MUTASI REKENING",
        "Rekening Tabungan Nusantara | Periode 3 bulan",
    )
    story += [
        _section("DATA REKENING"),
        _kv([
            ("Nama Pemilik Rekening", case["nama"]),
            ("Nomor Rekening", case["rekening"]),
            ("Periode Mutasi", "01 Juni 2026 s.d. 31 Agustus 2026"),
            ("Mata Uang", "IDR (Rupiah)"),
            ("Saldo Awal", rupiah(meta["saldo_awal"])),
            ("Saldo Akhir", rupiah(meta["saldo_akhir"])),
        ]),
        Spacer(1, 6),
        _section("RINCIAN TRANSAKSI"),
    ]
    header = [
        _p("Tanggal", "th"), _p("Keterangan", "th"), _p("Debit (Rp)", "th"),
        _p("Kredit (Rp)", "th"), _p("Saldo (Rp)", "th"),
    ]
    rows = [header]
    saldo = meta["saldo_awal"]
    for t in m["transaksi"]:
        saldo += t["nominal"] if t["jenis"] == "kredit" else -t["nominal"]
        debit = angka(t["nominal"]) if t["jenis"] == "debit" else "-"
        kredit = angka(t["nominal"]) if t["jenis"] == "kredit" else "-"
        rows.append([
            _p(t["tanggal"], "tiny"),
            _p(t["keterangan"], "tiny"),
            _p(debit, "tiny"),
            _p(kredit, "tiny"),
            _p(angka(saldo), "tiny"),
        ])
    table = Table(rows, colWidths=[52, 203, 82, 82, 96], repeatRows=1)
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.35, GRID),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
    ]))
    story += [
        table,
        Spacer(1, 8),
        Paragraph(
            f"Saldo Akhir: {rupiah(meta['saldo_akhir'])}. Mutasi rekening ini adalah data sintetis "
            "untuk pengujian dan bukan catatan transaksi yang sebenarnya.",
            S["small"],
        ),
    ]
    _build(path, story, "Laporan Mutasi Rekening - DATA SINTETIS")


KOLEKTIBILITAS = {
    1: "Lancar",
    2: "Dalam Perhatian Khusus",
    3: "Kurang Lancar",
    4: "Diragukan",
    5: "Macet",
}


def render_riwayat(case: dict, path: Path) -> None:
    rk = case["ekstraksi"]["RiwayatKredit"]
    story = _kop(
        "SISTEM LAYANAN INFORMASI KEUANGAN (SLIK) - SIMULASI",
        "Dokumen sintetis untuk pengujian. Bukan laporan resmi Otoritas Jasa Keuangan.",
        "RINGKASAN RIWAYAT KREDIT PEMOHON",
        "Tanggal Permintaan: 2026-09-01 | Posisi Data Terakhir: 2026-08-31",
    )
    story += [
        _section("DATA DEBITUR"),
        _kv([
            ("Nama Debitur", case["nama"]),
            ("NIK", case["nik"]),
            ("Pekerjaan", "Karyawan Tetap"),
            ("Nama Perusahaan", case["perusahaan"]),
            ("Jumlah Fasilitas Tercatat", str(len(rk["fasilitas"]))),
        ]),
        Spacer(1, 6),
        _section("RINCIAN FASILITAS KREDIT"),
    ]
    if not rk["fasilitas"]:
        story.append(Paragraph("Tidak ada fasilitas kredit yang tercatat.", S["body"]))
    else:
        rows = [[
            _p("Pemberi Fasilitas", "th"),
            _p("Status", "th"),
            _p("Kolektibilitas", "th"),
            _p("Cicilan Bulanan (Rp)", "th"),
            _p("Sisa Pinjaman (Rp)", "th"),
        ]]
        for x in rk["fasilitas"]:
            kol = x["kolektibilitas"]
            rows.append([
                _p(x["pemberi"], "tiny"),
                _p(x["status"], "tiny"),
                _p(f"{kol} - {KOLEKTIBILITAS.get(kol, '-')}", "tiny"),
                _p(angka(x["cicilan_bulanan"]), "tiny"),
                _p(angka(x["sisa_pinjaman"]), "tiny"),
            ])
        table = _grid_table(rows, [165, 55, 115, 90, 90])
        table.setStyle(TableStyle([
            ("ALIGN", (3, 0), (-1, -1), "RIGHT"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.35, GRID),
            ("BACKGROUND", (0, 0), (-1, 0), NAVY),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
            ("LEFTPADDING", (0, 0), (-1, -1), 3.5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3.5),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(table)
    story += [
        Spacer(1, 8),
        Paragraph(
            "Kolektibilitas: 1 = Lancar, 2 = Dalam Perhatian Khusus, 3 = Kurang Lancar, "
            "4 = Diragukan, 5 = Macet.",
            S["small"],
        ),
        Paragraph(
            "Status fasilitas: aktif atau lunas. Riwayat Kredit ini adalah data sintetis "
            "untuk pengujian.",
            S["small"],
        ),
    ]
    _build(path, story, "Riwayat Kredit - DATA SINTETIS")


def render_appraisal(case: dict, path: Path) -> None:
    ap = case["ekstraksi"]["Appraisal"]
    story = _kop(
        "KANTOR JASA PENILAI PUBLIK (KJPP) CAKRAWALA NILAI",
        "Izin Usaha KJPP (fiktif) | Jl. Cendana No. 5, Jakarta 10310",
        "LAPORAN PENILAIAN AGUNAN (APPRAISAL)",
        "Penilaian untuk keperluan jaminan KPR - data sintetis",
    )
    story += [
        _section("DATA PENILAIAN"),
        _kv([
            ("Nomor Laporan", "APP-" + case["nomor_pengajuan"]),
            ("Tanggal Penilaian", "2026-08-20"),
            ("Pemohon", case["nama"]),
            ("Jenis Agunan", "Rumah Tinggal"),
            ("Alamat Agunan", case["alamat_agunan"]),
            ("Luas Tanah / Bangunan", "120 m2 / 90 m2"),
            ("Status Sertifikat", "Hak Milik"),
        ]),
        Spacer(1, 8),
        _section("HASIL PENILAIAN"),
        Spacer(1, 3),
    ]
    nilai = Table(
        [[_p("NILAI PASAR (MARKET VALUE)", "biglabel"), _p(rupiah(ap["nilai_pasar"]), "bigval")]],
        colWidths=[WIDTH - 220, 220],
    )
    nilai.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.9, NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story += [
        nilai,
        Spacer(1, 8),
        _kv([
            ("Nilai Pasar", f"{rupiah(ap['nilai_pasar'])} (Market Value)"),
            ("Pendekatan Penilaian", "Pendekatan Pasar dan Pendekatan Biaya"),
            ("Penilai", "Rina Kartika, MAPPI"),
            ("Kantor Penilai", "KJPP Cakrawala Nilai"),
        ], label_width=165),
        Spacer(1, 8),
        Paragraph(
            "Laporan appraisal ini adalah data sintetis untuk pengujian dan bukan dokumen resmi. "
            "Nilai pasar adalah estimasi pada tanggal penilaian.",
            S["small"],
        ),
    ]
    _build(path, story, "Laporan Appraisal - DATA SINTETIS")
