# KPR Copilot

Asisten untuk analis kredit saat menilai pengajuan KPR. Semua data dalam proyek ini sintetis.

## Language

**Pemohon**:
Orang yang mengajukan KPR. Versi pertama hanya karyawan tetap.
_Avoid_: Nasabah, debitur, customer

**Analis**:
Manusia yang memeriksa hasil agen dan mengambil Keputusan.
_Avoid_: User, admin, approver

**Berkas Pengajuan**:
Kumpulan dokumen dari satu Pemohon: formulir pengajuan, slip gaji, mutasi rekening 3 bulan, Riwayat Kredit, dan Laporan Appraisal.
_Avoid_: Aplikasi, file

**Riwayat Kredit**:
Ringkasan pinjaman Pemohon dan status pembayarannya, dengan model laporan SLIK.
_Avoid_: BI checking

**Laporan Appraisal**:
Dokumen penilaian harga rumah yang menjadi agunan.
_Avoid_: Laporan penilaian, survei

**Temuan**:
Satu masalah atau fakta penting pada Berkas Pengajuan, disertai bukti dari dokumen.
_Avoid_: Flag, issue, anomali

**Rekomendasi**:
Saran agen: "layak", "tidak layak", atau "perlu data tambahan".
_Avoid_: Keputusan, approval

**Keputusan**:
Hasil akhir yang ditentukan Analis atas satu Berkas Pengajuan.
_Avoid_: Rekomendasi

**Aturan Analis**:
Petunjuk tetap dari Analis, sudah dikonfirmasi, yang diperhatikan agen pada berkas berikutnya. Aturan ini tidak mengubah batas kredit.
_Avoid_: Kebijakan, instruksi

**Memo Kredit**:
Laporan untuk satu Berkas Pengajuan yang memuat Temuan, DSR, LTV, Rekomendasi, dan Keputusan.
_Avoid_: Report, summary

**DSR**:
Porsi penghasilan bulanan Pemohon yang dipakai untuk membayar semua cicilan.
_Avoid_: DBR

**LTV**:
Porsi pinjaman terhadap nilai rumah menurut Laporan Appraisal.
_Avoid_: FTV
