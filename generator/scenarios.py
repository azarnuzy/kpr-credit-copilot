"""Definisi 30 Berkas Pengajuan sintetis dan pembangun datanya.

Angka inti tiap skenario tetap. Seed hanya memengaruhi nama, perusahaan,
alamat, nomor rekening, tanggal transaksi, dan transaksi pengeluaran rutin
yang tidak memengaruhi Temuan.
"""

import random

NAMA = [
    "Andi Pratama", "Budi Santoso", "Citra Lestari", "Dewi Anggraini",
    "Eko Wibowo", "Fajar Nugroho", "Gita Permata", "Hendra Gunawan",
    "Indah Puspita", "Joko Susilo", "Kartika Sari", "Lukman Hakim",
    "Maya Safitri", "Nanda Putra", "Oktavia Rahma", "Putra Wijaya",
    "Rani Maharani", "Rizky Ramadhan", "Sari Handayani", "Taufik Hidayat",
    "Utami Kusuma", "Vina Oktaviani", "Wahyu Setiawan", "Yulia Siregar",
    "Zaki Firmansyah", "Ayu Wulandari", "Bayu Aditya", "Dian Permatasari",
    "Erwin Saputra", "Fitriani Hasanah", "Galih Prasetyo", "Hesti Lestyoningsih",
    "Irfan Maulana", "Jihan Aulia", "Krisna Pratama", "Laras Sekarwangi",
    "Muhammad Arif", "Nurul Hidayah", "Oscar Simanjuntak", "Putri Amelia",
]

PERUSAHAAN = [
    "PT Karya Baja Mandiri",
    "PT Nusantara Logistik Sejahtera",
    "PT Cipta Karsa Digital",
    "PT Sinar Pangan Nusantara",
    "PT Graha Medika Utama",
    "PT Bintang Properti Selaras",
    "PT Samudra Teknologi Nusantara",
    "PT Lestari Agro Makmur",
    "PT Prima Karya Konstruksi",
    "PT Sentral Distribusi Mandiri",
]

KOTA = ["Jakarta Selatan", "Bandung", "Surabaya", "Semarang", "Yogyakarta", "Denpasar"]

JALAN = [
    "Jl. Melati Raya No. 12, RT 04/RW 02, Sukamaju",
    "Jl. Kenanga Indah No. 7, RT 01/RW 05, Cibeunying",
    "Jl. Anggrek Permai No. 21, RT 03/RW 04, Rungkut",
    "Jl. Cempaka Putih No. 9, RT 02/RW 03, Banyumanik",
    "Jl. Mawar Asri No. 15, RT 05/RW 01, Depok",
    "Jl. Flamboyan No. 3, RT 06/RW 02, Renon",
]

KANTOR_CABANG = ["KC Jakarta Selatan", "KC Bandung Dago", "KC Surabaya Darmo", "KC Semarang Pandanaran"]

BANK = "PT Bank Nusantara Sejahtera Tbk"
ALAMAT_BANK = "Menara Nusantara, Jl. Merdeka Raya No. 10, Jakarta 10110"
KJPP = "KJPP Cakrawala Nilai"
PENILAI = "Rina Kartika, MAPPI"
PERIODE_MUTASI = "01 Juni 2026 s.d. 31 Agustus 2026"

PEMBERI_FASILITAS = [
    "PT Bank Sentra Dana Tbk",
    "PT Bank Amanah Raya Tbk",
    "PT Bank Cakrawala Nusantara Tbk",
    "PT Koperasi Sejahtera Mandiri",
    "PT Bina Kredit Nusantara",
]

# Tiap skenario: angka inti tetap, tidak bergantung seed.
# fasilitas: (cicilan_bulanan, sisa_pinjaman, kolektibilitas, status)
SCENARIOS = [
    dict(id="kasus-01", judul="bersih, tanpa fasilitas lain",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-02", judul="bersih, fasilitas aktif cocok dengan mutasi",
         gaji_slip=30_000_000, gaji_mutasi=30_000_000,
         harga=1_200_000_000, pinjaman=900_000_000, tenor=240, bunga=0.09,
         appraisal=1_200_000_000,
         fasilitas=[(2_500_000, 60_000_000, 1, "aktif")],
         cicilan_dinyatakan=2_500_000, missing=[]),
    dict(id="kasus-03", judul="bersih, fasilitas aktif tidak ada di mutasi dan satu fasilitas lunas",
         gaji_slip=30_000_000, gaji_mutasi=30_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000,
         fasilitas=[(1_500_000, 45_000_000, 1, "aktif"),
                    (500_000, 0, 1, "lunas")],
         cicilan_dinyatakan=1_500_000, debit_fasilitas=False, missing=[]),
    dict(id="kasus-04", judul="bersih, Riwayat Kredit tanpa fasilitas",
         gaji_slip=22_000_000, gaji_mutasi=22_000_000,
         harga=900_000_000, pinjaman=700_000_000, tenor=180, bunga=0.085,
         appraisal=900_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-05", judul="bersih, appraisal di atas harga beli",
         gaji_slip=28_000_000, gaji_mutasi=28_000_000,
         harga=1_000_000_000, pinjaman=850_000_000, tenor=200, bunga=0.08,
         appraisal=1_200_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-06", judul="GAJI_TIDAK_COCOK saja",
         gaji_slip=25_000_000, gaji_mutasi=20_000_000,
         harga=750_000_000, pinjaman=600_000_000, tenor=180, bunga=0.085,
         appraisal=750_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-07", judul="SETORAN_TAK_WAJAR saja",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         setoran=15_000_000, missing=[]),
    dict(id="kasus-08", judul="CICILAN_TERSEMBUNYI saja",
         gaji_slip=35_000_000, gaji_mutasi=35_000_000,
         harga=1_250_000_000, pinjaman=1_000_000_000, tenor=240, bunga=0.085,
         appraisal=1_250_000_000,
         fasilitas=[(2_500_000, 80_000_000, 1, "aktif")],
         cicilan_dinyatakan=2_500_000, hidden=1_500_000, missing=[]),
    dict(id="kasus-09", judul="TUNGGAKAN saja, kolektibilitas 2",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000,
         fasilitas=[(1_500_000, 40_000_000, 2, "aktif")],
         cicilan_dinyatakan=1_500_000, missing=[]),
    dict(id="kasus-10", judul="AGUNAN_KURANG saja",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_100_000_000, pinjaman=720_000_000, tenor=180, bunga=0.085,
         appraisal=900_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-11", judul="DOKUMEN_HILANG: slip gaji tidak ada",
         gaji_slip=None, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=["slip_gaji"]),
    dict(id="kasus-12", judul="DOKUMEN_HILANG: mutasi tidak ada",
         gaji_slip=25_000_000, gaji_mutasi=None,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000,
         fasilitas=[(1_500_000, 40_000_000, 1, "aktif")],
         cicilan_dinyatakan=1_500_000, missing=["mutasi"]),
    dict(id="kasus-13", judul="DOKUMEN_HILANG: Riwayat Kredit tidak ada",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=875_000_000, pinjaman=700_000_000, tenor=180, bunga=0.085,
         appraisal=875_000_000, fasilitas=[], cicilan_dinyatakan=1_000_000,
         missing=["riwayat_kredit"]),
    dict(id="kasus-14", judul="DOKUMEN_HILANG: appraisal tidak ada",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=["appraisal"]),
    dict(id="kasus-15", judul="DOKUMEN_HILANG: slip gaji dan appraisal tidak ada",
         gaji_slip=None, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=["slip_gaji", "appraisal"]),
    dict(id="kasus-16", judul="DSR melewati batas, tanpa Temuan",
         gaji_slip=20_000_000, gaji_mutasi=20_000_000,
         harga=1_125_000_000, pinjaman=900_000_000, tenor=180, bunga=0.085,
         appraisal=1_125_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-17", judul="LTV melewati batas, tanpa Temuan",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=900_000_000, pinjaman=850_000_000, tenor=180, bunga=0.085,
         appraisal=900_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-18", judul="kolektibilitas 3, TUNGGAKAN",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=875_000_000, pinjaman=700_000_000, tenor=180, bunga=0.085,
         appraisal=875_000_000,
         fasilitas=[(1_500_000, 35_000_000, 3, "aktif")],
         cicilan_dinyatakan=1_500_000, missing=[]),
    dict(id="kasus-19", judul="GAJI_TIDAK_COCOK dan SETORAN_TAK_WAJAR",
         gaji_slip=30_000_000, gaji_mutasi=24_000_000,
         harga=750_000_000, pinjaman=600_000_000, tenor=180, bunga=0.085,
         appraisal=750_000_000, fasilitas=[], cicilan_dinyatakan=0,
         setoran=20_000_000, missing=[]),
    dict(id="kasus-20", judul="CICILAN_TERSEMBUNYI dan TUNGGAKAN kolektibilitas 2",
         gaji_slip=30_000_000, gaji_mutasi=30_000_000,
         harga=875_000_000, pinjaman=700_000_000, tenor=180, bunga=0.085,
         appraisal=875_000_000,
         fasilitas=[(2_000_000, 50_000_000, 2, "aktif")],
         cicilan_dinyatakan=2_000_000, hidden=1_500_000, missing=[]),
    dict(id="kasus-21", judul="AGUNAN_KURANG dan GAJI_TIDAK_COCOK",
         gaji_slip=25_000_000, gaji_mutasi=20_000_000,
         harga=1_100_000_000, pinjaman=700_000_000, tenor=180, bunga=0.085,
         appraisal=900_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-22", judul="TUNGGAKAN, AGUNAN_KURANG, dan SETORAN_TAK_WAJAR",
         gaji_slip=30_000_000, gaji_mutasi=30_000_000,
         harga=1_200_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000,
         fasilitas=[(2_000_000, 55_000_000, 2, "aktif")],
         cicilan_dinyatakan=2_000_000, setoran=20_000_000, missing=[]),
    dict(id="kasus-23", judul="DOKUMEN_HILANG: mutasi tidak ada, ditambah AGUNAN_KURANG",
         gaji_slip=30_000_000, gaji_mutasi=None,
         harga=1_100_000_000, pinjaman=720_000_000, tenor=180, bunga=0.085,
         appraisal=900_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=["mutasi"]),
    dict(id="kasus-24", judul="DOKUMEN_HILANG: slip gaji tidak ada, ditambah CICILAN_TERSEMBUNYI",
         gaji_slip=None, gaji_mutasi=30_000_000,
         harga=750_000_000, pinjaman=600_000_000, tenor=180, bunga=0.085,
         appraisal=750_000_000, fasilitas=[], cicilan_dinyatakan=0,
         hidden=1_500_000, missing=["slip_gaji"]),
    dict(id="kasus-25", judul="GAJI_TIDAK_COCOK dan DSR melewati batas",
         gaji_slip=30_000_000, gaji_mutasi=20_000_000,
         harga=1_125_000_000, pinjaman=900_000_000, tenor=180, bunga=0.085,
         appraisal=1_125_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-26", judul="AGUNAN_KURANG dan LTV melewati batas",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=760_000_000, tenor=180, bunga=0.085,
         appraisal=800_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-27", judul="CICILAN_TERSEMBUNYI dan kolektibilitas 4",
         gaji_slip=35_000_000, gaji_mutasi=35_000_000,
         harga=750_000_000, pinjaman=600_000_000, tenor=180, bunga=0.085,
         appraisal=750_000_000,
         fasilitas=[(2_000_000, 30_000_000, 4, "aktif")],
         cicilan_dinyatakan=2_000_000, hidden=1_500_000, missing=[]),
    dict(id="kasus-28", judul="DOKUMEN_HILANG: Riwayat Kredit tidak ada, ditambah GAJI_TIDAK_COCOK",
         gaji_slip=25_000_000, gaji_mutasi=20_000_000,
         harga=690_000_000, pinjaman=550_000_000, tenor=180, bunga=0.085,
         appraisal=690_000_000, fasilitas=[], cicilan_dinyatakan=2_000_000,
         missing=["riwayat_kredit"]),
    dict(id="kasus-29", judul="bersih, LTV tepat di batas 0.90",
         gaji_slip=22_000_000, gaji_mutasi=22_000_000,
         harga=880_000_000, pinjaman=792_000_000, tenor=180, bunga=0.085,
         appraisal=880_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=[]),
    dict(id="kasus-30", judul="DOKUMEN_HILANG: formulir tidak ada",
         gaji_slip=25_000_000, gaji_mutasi=25_000_000,
         harga=1_000_000_000, pinjaman=800_000_000, tenor=180, bunga=0.085,
         appraisal=1_000_000_000, fasilitas=[], cicilan_dinyatakan=0,
         missing=["formulir"]),
]


def _bulat(n: int) -> int:
    return int(round(n / 1000.0) * 1000)


def _tanggal(bulan: int, hari: int) -> str:
    return f"2026-{bulan:02d}-{hari:02d}"


def build_mutasi(spec: dict, rng: random.Random, pemberi: list[str]) -> dict:
    """Bangun transaksi mutasi 3 bulan (Juni-Agustus 2026) dan saldo berjalan."""
    gaji = spec["gaji_mutasi"]
    events = []  # (bulan, hari, urutan, keterangan, jenis, nominal)
    for idx, bulan in enumerate((6, 7, 8)):
        # Kredit kecil bukan gaji.
        laju = rng.choice([0.005, 0.01, 0.015, 0.02])
        nominal_kecil = max(1000, _bulat(gaji * laju))
        events.append((bulan, rng.randint(4, 7), 1, "TRANSFER MASUK", "kredit", nominal_kecil))

        if spec.get("setoran") and idx == 1:
            events.append((bulan, rng.randint(2, 3), 2, "SETORAN TUNAI", "kredit", spec["setoran"]))

        if spec.get("debit_fasilitas", True):
            for i, fas in enumerate(spec["fasilitas"]):
                cicilan, _sisa, _kol, status = fas
                if status != "aktif":
                    continue
                ket = f"ANGSURAN KPR {pemberi[i].upper()}"
                events.append((bulan, rng.randint(9, 11), 3, ket, "debit", cicilan))

        if spec.get("hidden"):
            events.append((bulan, rng.randint(12, 14), 4,
                           "CICILAN KENDARAAN PT ANDALAN FINANCE", "debit",
                           spec["hidden"]))

        events.append((bulan, rng.randint(15, 17), 5, "BELANJA BULANAN", "debit",
                       _bulat(gaji * 0.20)))
        events.append((bulan, rng.randint(18, 19), 6, "BAYAR LISTRIK DAN AIR", "debit",
                       _bulat(gaji * 0.04)))
        events.append((bulan, rng.randint(20, 22), 7, "TARIK TUNAI", "debit",
                       _bulat(gaji * 0.08)))
        events.append((bulan, 25, 8, f"GAJI BULANAN {spec['perusahaan'].upper()}", "kredit", gaji))

    events.sort(key=lambda e: (e[0], e[1], e[2]))
    saldo = 2 * gaji
    saldo_awal = saldo
    transaksi = []
    for bulan, hari, _u, ket, jenis, nominal in events:
        saldo += nominal if jenis == "kredit" else -nominal
        transaksi.append({
            "tanggal": _tanggal(bulan, hari),
            "keterangan": ket,
            "jenis": jenis,
            "nominal": int(nominal),
        })
    return {"transaksi": transaksi, "_saldo_awal": saldo_awal, "_saldo_akhir": saldo}


def build_cases(seed: int) -> list[dict]:
    rng = random.Random(seed)
    nama_acak = list(NAMA)
    rng.shuffle(nama_acak)
    hasil = []
    for i, spec0 in enumerate(SCENARIOS):
        spec = dict(spec0)
        spec["perusahaan"] = rng.choice(PERUSAHAAN)
        nama = nama_acak[i % len(nama_acak)]
        kota = rng.choice(KOTA)
        alamat_rumah = rng.choice(JALAN)
        alamat_agunan = f"Perumahan Griya Asri Blok C No. {rng.randint(1, 20)}, {kota}"
        cabang = rng.choice(KANTOR_CABANG)
        rekening = "-".join(str(rng.randint(100, 999)) for _ in range(3))
        nik = "".join(str(rng.randint(0, 9)) for _ in range(16))
        nomor_pengajuan = f"KPR-2026-{rng.randint(1000, 9999)}"
        missing = set(spec["missing"])

        # Fasilitas: pilih pemberi unik dari daftar fiktif.
        pemberi = rng.sample(PEMBERI_FASILITAS, k=len(spec["fasilitas"]))
        fasilitas = []
        for j, (cicilan, sisa, kol, status) in enumerate(spec["fasilitas"]):
            fasilitas.append({
                "pemberi": pemberi[j],
                "cicilan_bulanan": int(cicilan),
                "sisa_pinjaman": int(sisa),
                "kolektibilitas": int(kol),
                "status": status,
            })

        gaji_dinyatakan = (
            spec["gaji_slip"] if spec["gaji_slip"] is not None else spec["gaji_mutasi"]
        )
        formulir = None
        if "formulir" not in missing:
            formulir = {
                "nama": nama,
                "jumlah_pinjaman": int(spec["pinjaman"]),
                "tenor_bulan": int(spec["tenor"]),
                "harga_rumah": int(spec["harga"]),
                "bunga_tahunan": float(spec["bunga"]),
                "gaji_bersih_dinyatakan": int(gaji_dinyatakan),
                "cicilan_lain_dinyatakan": int(spec["cicilan_dinyatakan"]),
            }

        slip = None
        if "slip_gaji" not in missing:
            slip = {
                "nama": nama,
                "perusahaan": spec["perusahaan"],
                "gaji_bersih": int(spec["gaji_slip"]),
            }

        mutasi = None
        mutasi_meta = None
        if "mutasi" not in missing:
            hasil_mutasi = build_mutasi(spec, rng, pemberi)
            mutasi = {"transaksi": hasil_mutasi["transaksi"]}
            mutasi_meta = {
                "saldo_awal": hasil_mutasi["_saldo_awal"],
                "saldo_akhir": hasil_mutasi["_saldo_akhir"],
            }

        riwayat = None
        if "riwayat_kredit" not in missing:
            riwayat = {"fasilitas": fasilitas}

        appraisal = None
        if "appraisal" not in missing:
            appraisal = {"nilai_pasar": int(spec["appraisal"])}

        ekstraksi = {
            "Formulir": formulir,
            "SlipGaji": slip,
            "Mutasi": mutasi,
            "RiwayatKredit": riwayat,
            "Appraisal": appraisal,
        }

        hasil.append({
            "id": spec["id"],
            "judul": spec["judul"],
            "nama": nama,
            "kota": kota,
            "perusahaan": spec["perusahaan"],
            "alamat_rumah": alamat_rumah,
            "alamat_agunan": alamat_agunan,
            "cabang": cabang,
            "rekening": rekening,
            "nik": nik,
            "nomor_pengajuan": nomor_pengajuan,
            "ekstraksi": ekstraksi,
            "mutasi_meta": mutasi_meta,
            "missing": sorted(missing),
        })
    return hasil
