# Evaluasi

Folder ini berisi skrip untuk mengukur KPR Copilot pada 30 Berkas Pengajuan sintetis di `data/`.

Skrip menjalankan graph lengkap untuk setiap berkas. Skrip membandingkan hasil graph dengan kunci jawaban di `data/kunci/`. Skrip melaporkan empat hal:

- Deteksi per kode Temuan. Untuk tiap kode, laporan menunjukkan jumlah berkas yang memuat kode itu, jumlah yang terdeteksi, jumlah yang terlewat, dan rasionya.
- Alarm palsu. Alarm palsu adalah kode Temuan yang muncul padahal kunci jawaban tidak memuat kode itu.
- Kecocokan Rekomendasi.
- Ketepatan ekstraksi. Ekstraksi dinilai per field dan per dokumen utuh.

## Dua mode

### Mode offline dengan `--fake`

Mode ini memakai LLM tiruan. LLM tiruan menjawab ekstraksi langsung dari `data/kunci/`. Mode ini tidak membutuhkan API key dan tidak mengirim data ke LangSmith.

```bash
python eval/evaluate.py --fake
```

Mode ini menguji jalur graph, aturan deterministik, dan kode laporan. Mode ini tidak mengukur kualitas model asli. Hasil yang diharapkan adalah deteksi 100%, alarm palsu 0, dan ekstraksi 100%.

### Mode LangSmith dengan model asli

Mode ini memakai model OpenRouter dan mencatat hasil ke LangSmith. Mode ini membutuhkan variabel lingkungan berikut:

- `LANGSMITH_API_KEY`
- `LANGSMITH_PROJECT`
- `LANGSMITH_TRACING=true`
- `OPENROUTER_API_KEY`
- `OPENROUTER_MODEL` (opsional, pakai nilai bawaan `context.py` jika kosong)

Jalankan dari root proyek:

```bash
python eval/evaluate.py
```

Langkah yang dilakukan skrip:

1. Skrip membuat dataset `kpr-copilot-eval-30` di LangSmith jika dataset itu belum ada.
2. Skrip mengunggah 30 contoh. Tiap contoh memuat `id` berkas di input dan kunci jawaban di output. ID contoh tetap untuk nama dataset dan seed yang sama.
3. Skrip menjalankan graph dengan model OpenRouter untuk setiap contoh.
4. Skrip mencatat feedback berikut di LangSmith: `deteksi_<KODE>`, `alarm_palsu`, `temuan_tepat`, `rekomendasi_tepat`, `ekstraksi_field`, dan `ekstraksi_dokumen`.
5. Skrip mencetak nama eksperimen, URL eksperimen, dan laporan yang sama dengan mode offline.

Semua data sintetis. Jangan pakai data nasabah asli.

## PDF hasil scan

PDF di `data/` rapi dan berteks digital. Kasus nyata sering berupa scan atau foto. Ukur model asli pada keduanya, dengan nama dataset yang berbeda:

```bash
python -m generator --scan
python eval/evaluate.py --data data/scan --dataset kpr-copilot-eval-30-scan
```

`--scan` menulis `data/scan/`: halaman berupa gambar yang miring, buram, berbayang, dan tanpa lapisan teks. Kunci jawabannya sama dengan `data/`, jadi selisih `ekstraksi_field` menunjukkan pengaruh kualitas gambar. Varian ini tidak mengubah tata letak dokumen. Mode `--fake` tidak membaca isi PDF, jadi hasilnya sama untuk kedua folder.

## Pilihan

- `--data PATH`: ganti folder data. Default-nya `data/` di root proyek.
- `--dataset NAMA`: ganti nama dataset LangSmith. Default-nya `kpr-copilot-eval-30`.

## Membuat ulang data

Data di `data/` dibuat oleh generator dengan seed 42:

```bash
python -m generator --seed 42
```

Seed yang sama selalu memberi berkas dan kunci yang sama. Seed lain hanya mengubah nama, perusahaan, alamat, nomor rekening, tanggal, dan transaksi rutin. Angka inti tiap skenario tidak berubah.

## Catatan laporan

Satu berkas bisa punya beberapa dokumen hilang, misalnya slip gaji dan appraisal. Graph membuat satu Temuan `DOKUMEN_HILANG` untuk tiap dokumen hilang. Kunci jawaban memakai aturan yang sama, jadi daftar kode di kunci memuat `DOKUMEN_HILANG` sejumlah dokumen hilang.

Laporan membandingkan kode Temuan sebagai himpunan untuk menghitung deteksi per kode dan alarm palsu. Dengan begitu, dua Temuan `DOKUMEN_HILANG` pada satu berkas dihitung sebagai satu kode yang terdeteksi.
