"""Hitung kunci jawaban dari data ekstraksi, mengikuti aturan di kontrak.md."""

CODE_ORDER = [
    "GAJI_TIDAK_COCOK",
    "SETORAN_TAK_WAJAR",
    "CICILAN_TERSEMBUNYI",
    "TUNGGAKAN",
    "AGUNAN_KURANG",
    "DOKUMEN_HILANG",
]

DSR_MAKS = 0.40
LTV_MAKS = 0.90
SELISIH_GAJI = 0.05
SETORAN_RASIO = 0.5
AGUNAN_SELISIH = 0.10


def cicilan_anuitas(pokok: int, bunga_tahunan: float, tenor_bulan: int) -> int:
    """Cicilan bulanan anuitas, dibulatkan ke rupiah terdekat."""
    r = bunga_tahunan / 12
    if r == 0:
        return round(pokok / tenor_bulan)
    return round(pokok * r / (1 - (1 + r) ** -tenor_bulan))


def _bulan(transaksi: list[dict]) -> list[str]:
    return sorted({t["tanggal"][:7] for t in transaksi})


def _gaji_masuk(transaksi: list[dict]) -> list[dict]:
    return [
        t
        for t in transaksi
        if t["jenis"] == "kredit" and "GAJI" in t["keterangan"].upper()
    ]


def _cicilan_mutasi(transaksi: list[dict]) -> list[dict]:
    return [
        t
        for t in transaksi
        if t["jenis"] == "debit"
        and (
            "ANGSURAN" in t["keterangan"].upper()
            or "CICILAN" in t["keterangan"].upper()
        )
    ]


def hitung_kunci(ekstraksi: dict) -> dict:
    """Terima dict dengan key Formulir, SlipGaji, Mutasi, RiwayatKredit, Appraisal."""
    f = ekstraksi.get("Formulir")
    s = ekstraksi.get("SlipGaji")
    m = ekstraksi.get("Mutasi")
    rk = ekstraksi.get("RiwayatKredit")
    ap = ekstraksi.get("Appraisal")

    transaksi = m["transaksi"] if m is not None else []
    bulan = _bulan(transaksi)
    gaji_masuk = _gaji_masuk(transaksi)
    if bulan and gaji_masuk:
        rata_gaji_masuk = sum(t["nominal"] for t in gaji_masuk) / len(bulan)
    else:
        rata_gaji_masuk = None

    temuan: list[str] = []

    # Gaji di slip berbeda dengan gaji masuk di mutasi.
    if s is not None and m is not None and rata_gaji_masuk is not None:
        slip = s["gaji_bersih"]
        if slip > 0 and abs(slip - rata_gaji_masuk) / slip > SELISIH_GAJI:
            temuan.append("GAJI_TIDAK_COCOK")

    # Penghasilan terverifikasi.
    if s is not None and m is not None and rata_gaji_masuk is not None:
        penghasilan = min(s["gaji_bersih"], rata_gaji_masuk)
    elif s is not None and m is None:
        penghasilan = s["gaji_bersih"]
    elif m is not None and s is None:
        penghasilan = rata_gaji_masuk if rata_gaji_masuk is not None else 0
    elif s is not None:
        penghasilan = s["gaji_bersih"]
    elif m is None and s is None:
        penghasilan = f["gaji_bersih_dinyatakan"] if f is not None else 0
    else:
        penghasilan = 0

    # Setoran bukan gaji lebih dari setoran_rasio x gaji.
    basis_setoran = s["gaji_bersih"] if s is not None else penghasilan
    if m is not None and basis_setoran and basis_setoran > 0:
        batas_setoran = SETORAN_RASIO * basis_setoran
        for t in transaksi:
            if t["jenis"] != "kredit" or "GAJI" in t["keterangan"].upper():
                continue
            if t["nominal"] > batas_setoran:
                temuan.append("SETORAN_TAK_WAJAR")
                break

    # Cicilan di mutasi yang tidak cocok dengan fasilitas aktif.
    fasilitas = rk["fasilitas"] if rk is not None else []
    aktif = [x for x in fasilitas if x["status"] == "aktif"]
    tersembunyi_per_bulan = 0.0
    if m is not None:
        tersembunyi = []
        for t in _cicilan_mutasi(transaksi):
            cocok = False
            for a in aktif:
                if abs(t["nominal"] - a["cicilan_bulanan"]) <= 0.01 * a["cicilan_bulanan"]:
                    cocok = True
                    break
            if not cocok:
                tersembunyi.append(t["nominal"])
        if tersembunyi:
            temuan.append("CICILAN_TERSEMBUNYI")
            if bulan:
                tersembunyi_per_bulan = sum(tersembunyi) / len(bulan)

    if rk is not None:
        cicilan_lama = sum(a["cicilan_bulanan"] for a in aktif) + tersembunyi_per_bulan
    elif f is not None:
        cicilan_lama = f["cicilan_lain_dinyatakan"]
    else:
        cicilan_lama = 0

    # Tunggakan.
    if rk is not None and any(x["kolektibilitas"] >= 2 for x in fasilitas):
        temuan.append("TUNGGAKAN")

    # Harga beli jauh di atas nilai appraisal.
    if (
        f is not None
        and ap is not None
        and f["harga_rumah"] > ap["nilai_pasar"] * (1 + AGUNAN_SELISIH)
    ):
        temuan.append("AGUNAN_KURANG")

    for dokumen in (f, s, m, rk, ap):
        if dokumen is None:
            temuan.append("DOKUMEN_HILANG")

    temuan = sorted(temuan, key=CODE_ORDER.index)

    if f is not None:
        kpr = cicilan_anuitas(f["jumlah_pinjaman"], f["bunga_tahunan"], f["tenor_bulan"])
        dsr = round((cicilan_lama + kpr) / penghasilan, 4) if penghasilan else None
        ltv = round(f["jumlah_pinjaman"] / ap["nilai_pasar"], 4) if ap is not None else None
        max_kol = max((x["kolektibilitas"] for x in fasilitas), default=None) if rk is not None else None
        tidak_layak = (
            (dsr is not None and dsr > DSR_MAKS)
            or (ltv is not None and ltv > LTV_MAKS)
            or (max_kol is not None and max_kol >= 3)
        )
        if tidak_layak:
            rekomendasi = "tidak_layak"
        elif temuan:
            rekomendasi = "perlu_data"
        else:
            rekomendasi = "layak"
    else:
        dsr = None
        ltv = None
        rekomendasi = "perlu_data"

    return {
        "temuan": temuan,
        "rekomendasi": rekomendasi,
        "dsr": dsr,
        "ltv": ltv,
    }
