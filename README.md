# KPR Copilot

KPR Copilot adalah asisten untuk Analis kredit KPR. Asisten membaca satu Berkas Pengajuan, mencocokkan angka antar dokumen, menghitung DSR dan LTV, dan menyusun Memo Kredit. Analis memeriksa hasil, mengoreksi angka yang salah baca, lalu mengambil Keputusan.

Proyek ini adalah proyek belajar LangGraph modul 1 sampai 6. Semua data sintetis. Angka batas hanya contoh, bukan kebijakan bank. Proyek ini bukan alat keputusan kredit.

Kode yang memakai LLM hanya membaca dokumen dan menulis penjelasan. Kode biasa yang menentukan angka, Temuan, dan Rekomendasi. Hasil selalu sama untuk angka yang sama.

## Cara kerja

```mermaid
flowchart TD
    A["Berkas Pengajuan: 5 PDF"] --> B["Ekstraksi paralel dengan Send: VLM membaca halaman PDF"]
    B --> C["Subgraph pendapatan"]
    B --> D["Subgraph riwayat kredit"]
    B --> E["Subgraph agunan"]
    C --> F["Hitung DSR dan LTV"]
    D --> F
    E --> F
    F --> G["Tentukan Rekomendasi"]
    G --> H["Tulis Memo Kredit"]
    H --> I{"Review Analis: interrupt"}
    I -->|"Koreksi angka"| J["Hitung ulang dari ekstraksi tanpa baca PDF"]
    J --> F
    I -->|"Keputusan"| K["Memo final"]
    H -.-> W["What-if: thread baru dari checkpoint"]
    K -.-> T["Tanya jawab: ReAct dengan tool hitung dan baca bukti"]
    R["Aturan Analis di Store"] -.-> H
    U["Usulan aturan, lalu konfirmasi"] -.-> R
```

Penjelasan singkat:

- Graph `kpr` membaca lima PDF, lalu menjalankan tiga subgraph. File PDF dikirim utuh ke model, sehingga hasil scan dan foto juga bisa dibaca.
- Dokumen yang tidak terbaca, atau mutasi yang saldonya tidak cocok, menjadi Temuan dokumen hilang.
- Graph berhenti di `review` memakai `interrupt()`. Analis bisa mengoreksi angka atau mengambil Keputusan.
- Koreksi menghitung ulang angka, Temuan, dan Rekomendasi. Riwayat koreksi mencatat nilai lama, nilai baru, dan alasan.
- What-if mencoba tenor atau uang muka lain di thread baru. Berkas asli tidak berubah.
- Graph `tanya` menjawab pertanyaan tentang memo dan bukti. Graph ini hanya membaca hasil berkas.
- Graph `aturan` mengusulkan Aturan Analis, menunggu konfirmasi, lalu menyimpan ke Store. Aturan hanya memengaruhi isi memo. Aturan tidak mengubah rumus, batas, Temuan, atau Rekomendasi.

## Struktur folder

```text
kpr-copilot/
├── src/kpr_copilot/     # kode LangGraph milik pemilik proyek (ditulis mengikuti tutorial)
├── generator/           # pembuat 30 Berkas Pengajuan sintetis dan kunci jawaban
├── data/berkas/         # 30 Berkas Pengajuan sintetis
├── data/kunci/          # kunci jawaban untuk test, eval, dan mode demo UI
├── data/scan/           # varian scan, dibuat dengan --scan (tidak masuk git)
├── tests/               # test pytest dengan LLM tiruan
├── eval/                # skrip evaluasi dan laporannya
├── tutorial/            # tutorial langkah demi langkah
├── ui/                  # UI web Streamlit
├── GLOSSARY.md          # istilah proyek
├── requirements.txt
└── README.md
```

## Setup

Butuh Python 3.13. Jalankan dari root proyek.

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -e .
```

Langkah `python -m pip install -e .` berjalan setelah pemilik menulis `src/kpr_copilot/` dan `pyproject.toml` mengikuti tutorial 01. Tanpa itu, UI dan skrip bisa memakai `PYTHONPATH=src`.

### Variabel lingkungan untuk model asli

Jangan taruh data asli di proyek ini. Untuk model asli, isi variabel berikut di shell atau environment. UI tidak membaca file `.env`.

```text
OPENROUTER_API_KEY=...
OPENROUTER_MODEL=...        # opsional
LANGSMITH_API_KEY=...        # untuk tracing dan eval
LANGSMITH_PROJECT=...
LANGSMITH_TRACING=true
```

### Mode demo UI tanpa API key

UI punya mode model palsu. Mode ini mengambil ekstraksi dan jawaban dari `data/kunci/`. UI menampilkan tanda peringatan saat mode ini aktif. Mode ini hanya untuk demo. Mode ini tidak mengukur kualitas model asli.

Windows PowerShell:

```powershell
$env:KPR_FAKE_LLM="1"
streamlit run ui/app.py
```

Linux/macOS atau Git Bash:

```bash
KPR_FAKE_LLM=1 streamlit run ui/app.py
```

## Urutan ticket dan tutorial

Pemilik proyek menulis kode LangGraph dan kalkulator kredit secara manual dari tutorial. Asisten menulis generator data, tutorial, test, evaluasi, UI, dan draft README.

| Ticket | Isi | Panduan |
| --- | --- | --- |
| 01 | Memo pertama: baca formulir, hitung cicilan, DSR, LTV | [tutorial/01-memo-pertama.md](tutorial/01-memo-pertama.md) |
| 02 | Baca semua dokumen secara paralel dengan `Send` | [tutorial/02-baca-semua-dokumen.md](tutorial/02-baca-semua-dokumen.md) |
| 03 | Temuan pendapatan: gaji tidak cocok dan setoran tak wajar | [tutorial/03-temuan-pendapatan.md](tutorial/03-temuan-pendapatan.md) |
| 04 | Temuan kredit dan agunan, DSR/LTV, Rekomendasi | [tutorial/04-kredit-agunan-rekomendasi.md](tutorial/04-kredit-agunan-rekomendasi.md) |
| 05 | Review Analis: jeda, koreksi, Keputusan, SQLite checkpointer | [tutorial/05-review-analis.md](tutorial/05-review-analis.md) |
| 06 | What-if di thread baru | [tutorial/06-what-if.md](tutorial/06-what-if.md) |
| 07 | Tanya jawab pola ReAct dengan tool | [tutorial/07-tanya-jawab.md](tutorial/07-tanya-jawab.md) |
| 08 | Aturan Analis dengan Trustcall dan Store | [tutorial/08-aturan-analis.md](tutorial/08-aturan-analis.md) |
| 09 | Evaluasi 30 berkas di LangSmith | [eval/README.md](eval/README.md) |
| 10 | Deployment lokal dengan `langgraph dev` dan SDK | [tutorial/10-deployment-lokal.md](tutorial/10-deployment-lokal.md) |
| 11 | UI web dan showcase | `ui/app.py` dan README ini |
| 12 | Chatbot di atas graph `kpr` | [tutorial/12-chatbot.md](tutorial/12-chatbot.md) |

## Perintah

Semua perintah dijalankan dari root proyek dengan venv aktif.

```bash
# Buat ulang 30 berkas sintetis dengan seed tetap
python -m generator --seed 42

# Buat varian scan di data/scan/ (miring, buram, tanpa lapisan teks)
python -m generator --scan

# Jalankan test tanpa API key
pytest

# Evaluasi mode offline tanpa API key (LLM tiruan)
python eval/evaluate.py --fake

# Evaluasi model asli dan catat ke LangSmith
python eval/evaluate.py
python eval/evaluate.py --data data/scan --dataset kpr-copilot-eval-30-scan

# Jalankan server LangGraph lokal
langgraph dev

# Jalankan UI web
streamlit run ui/app.py
```

## UI web

UI ada di `ui/app.py`. UI memanggil API publik graph secara in-process. UI memakai file SQLite di `ui/.state/kpr_ui.sqlite` untuk checkpoint dan Store. Jadi review bisa dilanjutkan setelah halaman ditutup.

Fitur UI:

- Memilih satu Berkas Pengajuan dari `data/berkas/`.
- Menampilkan progres tiap langkah saat agen bekerja.
- Menampilkan Temuan, DSR, LTV, cicilan, penghasilan, Rekomendasi, dan Memo Kredit.
- Menampilkan data ekstraksi dan dokumen sumber di panel yang bisa dibuka.
- Mengirim koreksi angka dengan alasan, lalu menghitung ulang.
- Mengirim Keputusan Analis dengan alasan.
- Mencoba what-if tenor atau uang muka di thread baru.
- Tanya jawab tentang hasil berkas.
- Menambah, mengonfirmasi, melihat, dan menghapus Aturan Analis.

Jika `src/kpr_copilot/` belum ada, UI menampilkan pesan yang jelas dan berhenti. Mode `KPR_FAKE_LLM=1` ditandai dengan peringatan di sidebar.

Catatan mode demo: model palsu selalu mengusulkan aturan baru dari teks yang kamu tulis. Untuk mengubah atau menghapus aturan lewat percakapan, pakai model asli. Tombol Hapus tetap bekerja di kedua mode.

## Hasil evaluasi

### Mode offline dengan `--fake`

Mode ini menguji jalur graph, aturan deterministik, dan kode laporan. Mode ini tidak mengukur kualitas model asli. Hasil untuk 30 Berkas Pengajuan:

- Deteksi semua kode Temuan: 100% (GAJI_TIDAK_COCOK 5/5, SETORAN_TAK_WAJAR 3/3, CICILAN_TERSEMBUNYI 4/4, TUNGGAKAN 5/5, AGUNAN_KURANG 5/5, DOKUMEN_HILANG 9/9).
- Alarm palsu: 0 Temuan pada 0 dari 30 berkas.
- Temuan tepat semua: 30/30.
- Rekomendasi tepat: 30/30.
- Ketepatan ekstraksi: 378/378 field (100%) dan 150/150 dokumen (100%).

### Mode model asli

Ganti bagian ini dengan hasil dari `python eval/evaluate.py` dan tautan eksperimen LangSmith.

**HASIL MODEL ASLI — ISI OLEH PEMILIK:** `[BELUM DIISI: tempel deteksi per kode Temuan, alarm palsu, kecocokan Rekomendasi, ketepatan ekstraksi, nama model, dan tautan eksperimen LangSmith]`

## Video demo

**VIDEO DEMO — ISI OLEH PEMILIK:** `[BELUM DIISI: tautan video demo sekitar 2 menit]`

## Angka batas adalah contoh

Semua angka batas adalah contoh, bukan kebijakan bank. Ubah angka di `kpr_copilot.config.Batas` tanpa mengubah graph.

| Batas | Nilai contoh |
| --- | --- |
| DSR maksimum | 0,40 (40%) |
| LTV maksimum | 0,90 (90%) |
| Selisih gaji maksimum | 0,05 (5%) |
| Rasio setoran tak wajar terhadap gaji | 0,5 (50%) |
| Selisih harga beli terhadap appraisal | 0,10 (10%) |

## Data sintetis

Semua data di `data/` dibuat oleh generator dengan seed 42. Seed yang sama selalu memberi berkas dan kunci yang sama. Setiap dokumen memuat tanda "DATA SINTETIS". Nama bank, perusahaan, orang, dan nomor rekening semuanya fiktif. Jangan ganti data ini dengan data nasabah asli.

## Keterbatasan

- Hanya karyawan tetap dan KPR konvensional dengan bunga tetap dan cicilan anuitas.
- Masukan hanya PDF. File JPG atau PNG lepas tidak didukung.
- Model membaca halaman PDF secara visual. Pada scan yang buruk, model bisa salah membaca angka. Pemeriksaan saldo hanya berlaku untuk mutasi.
- Model di `OPENROUTER_MODEL` harus menerima input file dan gambar.
- Tidak ada koneksi ke SLIK, core banking, atau sistem bank.
- Tidak ada login, hak akses, atau hosting cloud. UI hanya untuk demo lokal.
- Keputusan kredit tetap ada di tangan Analis. Proyek ini bukan alat keputusan kredit otomatis.
- LLM bisa salah membaca dokumen. Analis harus memeriksa angka dan memakai koreksi bila perlu.
- Aturan Analis hanya memengaruhi cara membaca dan isi memo. Aturan tidak bisa mengubah rumus, batas, Temuan, atau Rekomendasi.
- Mode `--fake` dan `KPR_FAKE_LLM=1` memakai kunci jawaban. Hasilnya tidak mewakili kualitas model asli.
- Hasil UI dan Store tersimpan di file SQLite lokal `ui/.state/`. File ini hanya untuk pemakaian lokal.
