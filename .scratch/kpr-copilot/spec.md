# Spec: KPR Copilot

**Status:** ready-for-agent

Istilah dengan huruf besar di awal, misalnya Analis dan Temuan, dijelaskan di `GLOSSARY.md`.

## Problem Statement

Analis memeriksa beberapa dokumen untuk satu pengajuan KPR. Ia mencocokkan angka antar dokumen dengan tangan. Pekerjaan ini lambat, dan ketidakcocokan mudah terlewat. Alasan di balik sebuah Keputusan juga sulit ditelusuri kembali.

Pemilik proyek juga ingin melatih materi LangGraph modul 1 sampai 6 dengan menulis sendiri proyek yang layak menjadi portofolio.

## Solution

Analis memberikan satu Berkas Pengajuan. Agen membaca semua dokumen, mencocokkan angka, menghitung DSR dan LTV, lalu menyusun Memo Kredit. Memo memuat setiap Temuan dengan buktinya dan satu Rekomendasi. Analis memeriksa memo, mengoreksi angka yang salah baca, lalu mengambil Keputusan.

## User Stories

Berkas dan ekstraksi:

1. Sebagai Analis, saya ingin memberikan satu Berkas Pengajuan sekaligus, sehingga saya tidak memasukkan dokumen satu per satu.
2. Sebagai Analis, saya ingin agen membaca formulir pengajuan, sehingga saya tahu jumlah pinjaman, tenor, dan harga rumah.
3. Sebagai Analis, saya ingin agen membaca slip gaji, sehingga saya tahu gaji bersih yang dinyatakan.
4. Sebagai Analis, saya ingin agen membaca mutasi rekening 3 bulan, sehingga saya tahu uang yang benar-benar masuk dan keluar.
5. Sebagai Analis, saya ingin agen membaca Riwayat Kredit, sehingga saya tahu cicilan dan tunggakan Pemohon.
6. Sebagai Analis, saya ingin agen membaca Laporan Appraisal, sehingga saya tahu nilai agunan.
7. Sebagai Analis, saya ingin melihat dokumen sumber dari setiap angka, sehingga saya bisa memeriksanya.
8. Sebagai Analis, saya ingin diberi tahu jika sebuah dokumen tidak ada atau tidak terbaca, sehingga saya bisa memintanya.
9. Sebagai Analis, saya ingin dokumen dibaca secara paralel, sehingga saya tidak menunggu lama.
10. Sebagai Analis, saya ingin melihat progres tiap langkah, sehingga saya tahu agen masih bekerja.

Temuan dan perhitungan:

11. Sebagai Analis, saya ingin Temuan saat gaji di slip berbeda dengan uang gaji di mutasi, sehingga saya bisa meminta penjelasan.
12. Sebagai Analis, saya ingin Temuan saat ada setoran besar tak wajar, sehingga saldo "titipan" tidak menipu saya.
13. Sebagai Analis, saya ingin Temuan saat mutasi menunjukkan cicilan yang tidak ada di Riwayat Kredit, sehingga DSR tidak terlalu rendah.
14. Sebagai Analis, saya ingin Temuan saat Pemohon pernah menunggak, sehingga risiko ini terlihat.
15. Sebagai Analis, saya ingin Temuan saat harga beli jauh di atas nilai appraisal, sehingga pinjaman tidak melebihi nilai agunan.
16. Sebagai Analis, saya ingin DSR dan LTV dihitung dengan kode, sehingga hasilnya selalu sama untuk angka yang sama.
17. Sebagai Analis, saya ingin melihat rumus dan angka masukan, sehingga saya bisa menghitung ulang.
18. Sebagai Analis, saya ingin satu Rekomendasi dengan alasannya, sehingga saya tahu dari mana saran itu datang.
19. Sebagai Analis, saya ingin berkas bersih tidak menghasilkan Temuan, sehingga saya percaya pada alarm yang muncul.
20. Sebagai pemilik kebijakan, saya ingin batas DSR, LTV, dan ambang Temuan ada di konfigurasi, sehingga angkanya bisa diubah tanpa mengubah graph.

Review dan Keputusan:

21. Sebagai Analis, saya ingin agen berhenti sebelum memo final, sehingga tidak ada Keputusan tanpa saya.
22. Sebagai Analis, saya ingin mengoreksi angka yang salah baca, sehingga memo dihitung ulang dengan angka benar.
23. Sebagai Analis, saya ingin koreksi saya tercatat dengan nilai lama dan baru, sehingga perubahan bisa diaudit.
24. Sebagai Analis, saya ingin menentukan Keputusan yang berbeda dari Rekomendasi dengan alasan, sehingga penilaian saya tetap berlaku.
25. Sebagai Analis, saya ingin melanjutkan review besok, sehingga pekerjaan tidak hilang saat aplikasi ditutup.
26. Sebagai auditor, saya ingin melihat riwayat tiap langkah sebuah berkas, sehingga saya tahu mengapa Keputusan diambil.
27. Sebagai Analis, saya ingin mencoba tenor atau uang muka lain, sehingga saya bisa menawarkan skema yang lebih aman.
28. Sebagai Analis, saya ingin percobaan itu tidak mengubah berkas asli, sehingga riwayatnya tetap utuh.

Tanya jawab dan ingatan:

29. Sebagai Analis, saya ingin bertanya tentang memo dalam bahasa biasa, sehingga saya cepat menemukan bukti.
30. Sebagai Analis, saya ingin diskusi panjang tetap nyambung, sehingga saya tidak mengulang konteks.
31. Sebagai Analis, saya ingin menambah Aturan Analis, sehingga agen memperhatikannya pada berkas berikutnya.
32. Sebagai Analis, saya ingin mengonfirmasi aturan sebelum disimpan, sehingga ucapan asal tidak menjadi aturan.
33. Sebagai Analis, saya ingin mengubah atau menghapus aturan, sehingga aturan lama tidak mengganggu.
34. Sebagai Analis, saya ingin memo menyebut aturan yang dipakai, sehingga pengaruhnya terlihat.
35. Sebagai Analis, saya ingin pesan baru saat agen masih bekerja ditangani dengan jelas, sehingga proses tidak rusak.

Portofolio dan pemilik proyek:

36. Sebagai pemilik proyek, saya ingin membuat 30 Berkas Pengajuan sintetis dengan kunci jawaban, sehingga saya bisa menguji agen.
37. Sebagai pemilik proyek, saya ingin generator memberi hasil sama untuk seed yang sama, sehingga test bisa diulang.
38. Sebagai pemilik proyek, saya ingin angka deteksi dan alarm palsu di LangSmith, sehingga klaim portofolio punya bukti.
39. Sebagai pemilik proyek, saya ingin test berjalan tanpa API key, sehingga gratis dan cepat.
40. Sebagai penilai portofolio, saya ingin README, diagram, dan video pendek, sehingga saya paham proyek dalam beberapa menit.
41. Sebagai penilai portofolio, saya ingin UI sederhana, sehingga saya bisa mencoba tanpa LangGraph Studio.
42. Sebagai pembaca, saya ingin tanda "DATA SINTETIS" di setiap dokumen, sehingga tidak ada yang mengira dokumen itu asli.

## Implementation Decisions

Pembagian kerja:

- Pemilik proyek menulis graph, node, state, dan kalkulator kredit dengan panduan tutorial.
- Asisten membuat generator data, kerangka test, evaluasi, dan UI.
- Asisten tidak menulis atau menjalankan kode LangGraph dan kalkulator. Untuk bagian itu asisten hanya menulis tutorial. Contoh kode boleh ada di tutorial untuk diketik sendiri.
- Kode memakai Python 3.13 dan versi library yang sama dengan repo belajar (LangGraph 1.3).

Cakupan produk:

- Hanya karyawan tetap dan KPR konvensional berbunga tetap dengan cicilan anuitas.
- Dokumen berupa PDF, baik berteks digital maupun hasil scan atau foto yang miring, buram, atau berbayang. Tata letaknya meniru dokumen publik, dengan nama bank dan perusahaan fiktif.

Alur graph:

- Satu worker per dokumen dijalankan dengan `Send`. Tiap worker memakai structured output.
- Worker mengirim file PDF utuh ke model yang bisa melihat halaman (VLM). Kode tidak mengekstrak teks lebih dulu. Engine PDF OpenRouter dikunci ke `native`.
- Tiga subgraph: pendapatan, riwayat kredit, dan agunan. Hasilnya digabung dengan reducer.
- Sesudah itu: cek silang, hitung DSR dan LTV, tentukan Rekomendasi, tulis draft memo, jeda review.
- Jeda memakai `interrupt()`, bukan `NodeInterrupt`.
- Koreksi Analis mengubah data ekstraksi, lalu graph menghitung ulang tanpa membaca dokumen lagi.
- Input dan output publik graph memakai schema yang terpisah dari state internal.
- What-if memakai cabang dari checkpoint (time travel).
- Tanya jawab memakai pola ReAct dengan tool hitung dan tool baca bukti. Riwayat pesan diringkas jika panjang.

Aturan bisnis. Semua angka adalah contoh di konfigurasi, bukan kebijakan bank:

- Penghasilan terverifikasi = nilai terkecil antara gaji bersih di slip dan rata-rata gaji masuk di mutasi.
- DSR = (cicilan lama + cicilan KPR baru) / penghasilan terverifikasi. Cicilan lama mencakup cicilan yang hanya terlihat di mutasi. Batas 40%.
- LTV = jumlah pinjaman / nilai appraisal. Batas 90%.
- Temuan gaji: selisih lebih dari 5%.
- Temuan setoran: setoran bukan gaji lebih dari 50% gaji bulanan.
- Temuan agunan: harga beli lebih dari 10% di atas nilai appraisal.
- Temuan tunggakan: kolektibilitas (kelas kelancaran bayar, 1 sampai 5) 2 atau lebih.
- Dokumen tidak terbaca: PDF rusak, model menyatakan angka wajib tidak bisa dibaca, atau mutasi yang memuat saldo awal dan akhir tidak cocok dengan jumlah transaksinya. Dokumen itu diperlakukan sama dengan dokumen hilang.
- "tidak layak": DSR atau LTV melewati batas, atau kolektibilitas 3 atau lebih.
- Jika tidak "tidak layak", "perlu data tambahan": ada dokumen hilang atau ada Temuan apa pun.
- Selain itu "layak".

Batas peran LLM:

- LLM membaca dokumen dan menulis penjelasan. Kode menentukan angka, Temuan, dan Rekomendasi.
- Aturan Analis hanya memengaruhi cara membaca dan isi catatan memo. Aturan itu tidak bisa mengubah rumus, batas, atau Rekomendasi.
- Teks di dalam dokumen diperlakukan sebagai data, bukan perintah.

Penyimpanan dan layanan:

- Checkpointer SQLite untuk menjalankan lokal. Server `langgraph dev` memakai penyimpanannya sendiri.
- Aturan Analis disimpan di Store sebagai collection yang diperbarui dengan Trustcall.
- Model lewat OpenRouter, sama dengan modul. Tracing LangSmith aktif. Hanya data sintetis.

## Testing Decisions

- Titik uji utama ada satu: jalankan graph lengkap dari Berkas Pengajuan sampai Memo Kredit dengan LLM tiruan.
- Untuk itu, graph menerima model dari luar (configuration atau context).
- Test memeriksa Temuan, angka, Rekomendasi, dan perilaku jeda review. Test tidak memeriksa nama node atau teks bebas buatan LLM.
- Test review mengirim koreksi dan Keputusan lewat cara resume yang sama dengan pemakaian asli.
- Akurasi model asli diukur terpisah dengan 30 berkas di LangSmith: deteksi per jenis Temuan, alarm palsu, dan ketepatan angka ekstraksi. Pengukuran dilakukan dua kali: pada PDF rapi (`data/`) dan pada varian scan (`data/scan/`).
- Repo belajar tidak punya test yang bisa dicontoh. Proyek ini memakai `pytest`.

## Out of Scope

- Wiraswasta, KPR syariah, KPR subsidi, dan bunga mengambang.
- Mesin OCR terpisah. Halaman scan dibaca langsung oleh model.
- File gambar lepas (JPG atau PNG). Masukan hanya PDF.
- Koneksi ke SLIK, core banking, atau sistem bank mana pun.
- Data nasabah atau dokumen internal asli.
- Keputusan kredit otomatis.
- Hosting cloud, login, dan hak akses.

## Further Notes

- Dokumen referensi hanya untuk meniru tata letak. Folder `referensi` tidak masuk git.
- README harus menyebut bahwa angka batas adalah contoh dan proyek bukan alat keputusan kredit.
- Tutorial langkah demi langkah dibuat setelah ticket disetujui, dengan gaya simple-english berbahasa Indonesia.
