# 02: Baca semua dokumen

**What to build:** Lima PDF dalam satu Berkas Pengajuan dibaca paralel menjadi data terstruktur. Model membaca halaman PDF secara visual, sehingga hasil scan dan foto juga didukung.

**Blocked by:** 01

**Status:** ready-for-human

**Penulis:** Anda menulis kode LangGraph dan kalkulator secara manual. Asisten menulis tutorial, data, dan test. Asisten tidak menulis atau menjalankan implementasinya.

- [ ] Satu worker per dokumen lewat Send, hasil digabung dengan reducer
- [ ] Setiap angka mencatat dokumen sumbernya
- [ ] File PDF dikirim utuh ke model, tanpa ekstraksi teks lebih dulu
- [ ] Dokumen hilang atau tidak terbaca tercatat, termasuk saat model tidak bisa membaca angka atau saldo mutasi tidak cocok
- [ ] Model bisa diganti LLM tiruan
- [ ] Asisten: generator PDF sintetis yang meniru tata letak referensi, dengan nama fiktif dan tanda air
- [ ] Asisten: varian scan dari generator (miring, buram, berbayang, tanpa lapisan teks)
