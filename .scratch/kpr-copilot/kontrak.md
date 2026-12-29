# Kontrak antar bagian

Tutorial, generator, test, evaluasi, dan UI mengikuti nama di bawah ini.

## Folder

- `src/kpr_copilot/`: ditulis pemilik proyek, mengikuti tutorial.
- `generator/`, `tests/`, `eval/`, `ui/`, `tutorial/`, `README.md`: ditulis asisten.
- `data/berkas/<id>/`: `formulir.json`, `formulir.pdf`, `slip_gaji.pdf`, `mutasi.pdf`, `riwayat_kredit.pdf`, `appraisal.pdf`.
- `data/scan/berkas/<id>/` dan `data/scan/kunci/<id>.json`: varian scan dari berkas yang sama (halaman berupa gambar, tanpa lapisan teks). Dibuat dengan `python -m generator --scan`. Tidak masuk git.
- `data/kunci/<id>.json`: `{"ekstraksi": {"Formulir":…, "SlipGaji":…, "Mutasi":…, "RiwayatKredit":…, "Appraisal":…}, "temuan": [kode], "rekomendasi": …, "dsr": float|null, "ltv": float|null}`.

## Schema ekstraksi (`kpr_copilot.schemas`, Pydantic). Uang dalam rupiah (int).

- `Formulir`: nama, jumlah_pinjaman, tenor_bulan, harga_rumah, bunga_tahunan (contoh 0.085), gaji_bersih_dinyatakan, cicilan_lain_dinyatakan. `formulir.json` berisi field yang sama.
- `SlipGaji`: nama, perusahaan, gaji_bersih
- `Transaksi`: tanggal (YYYY-MM-DD), keterangan, jenis ("debit"|"kredit"), nominal
- `Mutasi`: transaksi: list[Transaksi]
- `Fasilitas`: pemberi, cicilan_bulanan, sisa_pinjaman, kolektibilitas (1-5), status ("aktif"|"lunas")
- `RiwayatKredit`: fasilitas: list[Fasilitas]
- `Appraisal`: nilai_pasar
- `Temuan`: kode, pesan, bukti: list[str], dokumen
- Kode Temuan: GAJI_TIDAK_COCOK, SETORAN_TAK_WAJAR, CICILAN_TERSEMBUNYI, TUNGGAKAN, AGUNAN_KURANG, DOKUMEN_HILANG
- Field bantu ekstraksi, tidak ikut `model_dump()`: `readable` di semua schema dokumen, `opening_balance` dan `closing_balance` di mutasi.

## Aturan deterministik

- Gaji masuk: kredit dengan keterangan berisi "GAJI". Rata-rata gaji masuk per bulan = jumlah kredit GAJI dibagi jumlah bulan berbeda (YYYY-MM) di transaksi mutasi. Penghasilan terverifikasi = min(gaji slip, rata-rata gaji masuk per bulan). Jika satu hilang, pakai yang ada. Jika keduanya hilang, pakai gaji_bersih_dinyatakan.
- Cicilan di mutasi: debit dengan keterangan berisi "ANGSURAN" atau "CICILAN". Debit yang sama berulang tiap bulan dihitung satu kali per (keterangan, nominal). Tersembunyi jika tidak ada fasilitas aktif dengan cicilan dalam selisih 1%.
- Cicilan lama = cicilan fasilitas aktif + cicilan tersembunyi per bulan. Tanpa Riwayat Kredit: cicilan_lain_dinyatakan.
- Setoran tak wajar: setiap transaksi kredit bukan gaji dengan nominal lebih dari `setoran_rasio` x gaji (slip, atau penghasilan terverifikasi).
- Temuan gaji: |gaji slip - rata-rata gaji masuk| / gaji slip lebih dari `selisih_gaji`.
- DSR = (cicilan lama + cicilan KPR anuitas) / penghasilan. LTV = jumlah_pinjaman / nilai_pasar (null tanpa appraisal). DSR dan LTV dibulatkan 4 angka.
- Ambang di `kpr_copilot.config.Batas` (dataclass): dsr_maks=0.40, ltv_maks=0.90, selisih_gaji=0.05, setoran_rasio=0.5, agunan_selisih=0.10.
- Rekomendasi: "tidak_layak" jika dsr > dsr_maks atau ltv > ltv_maks atau kolektibilitas >= 3; selain itu "perlu_data" jika ada Temuan apa pun; selain itu "layak".
- Tanpa Formulir: dsr null, rekomendasi "perlu_data".
- Dokumen tidak terbaca (`readable` false, atau saldo awal + kredit - debit tidak sama dengan saldo akhir) disimpan sebagai None dan menjadi Temuan DOKUMEN_HILANG.

## API

- `kpr_copilot.graph.build_graph(checkpointer=None, store=None)`; juga variabel modul `graph`.
- `kpr_copilot.context.Context` (dataclass): `llm: Any = None` (None berarti model OpenRouter), `batas: Batas`. Dipakai lewat `graph.invoke(input, config, context=Context(llm=…))`.
- Input: `{"folder_berkas": str}`. Ticket 01 hanya membaca `formulir.json`.
- Hasil (dibaca dari `graph.get_state(config).values`): ekstraksi (dict per dokumen: "formulir", "slip_gaji", "mutasi", "riwayat_kredit", "appraisal"), cicilan_kpr (int), dsr, ltv, temuan (list[dict]), rekomendasi, memo (str), keputusan (dict|None), riwayat_koreksi (list), aturan_dipakai (list[str]).
- LLM: file PDF dikirim utuh sebagai content block `{"type": "file", "base64": …, "mime_type": "application/pdf", "filename": …}` dengan engine OpenRouter `native`. `pypdf` hanya menolak file rusak. Ekstraksi memakai `llm.with_structured_output(Schema).invoke(messages)`. Narasi memo memakai `llm.invoke(messages)`.
- Review (mulai ticket 05): `interrupt({...memo, rekomendasi, ekstraksi})`. Resume `Command(resume={"aksi":"koreksi","koreksi":[{"dokumen":"slip_gaji","field":"gaji_bersih","nilai":…}],"alasan":…})` atau `{"aksi":"putuskan","keputusan":"disetujui"|"ditolak","alasan":…}`. Item riwayat_koreksi: dokumen, field, lama, baru, alasan.
- What-if: `kpr_copilot.whatif.what_if(graph, config, *, tenor_bulan=None, uang_muka=None, context=None) -> dict` (values hasil, di thread baru; thread asli tidak berubah). uang_muka mengubah jumlah_pinjaman = harga_rumah - uang_muka.
- Tanya jawab: `kpr_copilot.tanya.build_tanya_graph(checkpointer=None)`; input `{"messages": [...], "hasil": dict}`; context sama.
- Aturan: `kpr_copilot.aturan.build_aturan_graph(checkpointer=None, store=None)`; input `{"messages": [...]}`; `interrupt` berisi usulan, resume `{"setuju": bool}`; Store namespace `("aturan_analis",)`, value `{"content": str}` (schema Trustcall `Aturan(content: str)`).
- `langgraph.json` mendaftarkan graph `kpr`, `tanya`, `aturan`.
