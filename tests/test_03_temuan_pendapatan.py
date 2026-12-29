"""Ticket 03: Temuan pendapatan (gaji tidak cocok dan setoran tak wajar)."""

from __future__ import annotations

import copy

from bantu import (
    BERKAS,
    FakeLLM,
    cicilan_anuitas,
    jalankan_graph,
    kode_temuan,
    muat_kunci,
    periksa_temuan,
)

from kpr_copilot.config import Batas


def _kunci_kasus_01() -> dict:
    return copy.deepcopy(muat_kunci("kasus-01"))


def _ganti_gaji_mutasi(kunci: dict, nominal: int) -> None:
    for t in kunci["ekstraksi"]["Mutasi"]["transaksi"]:
        if t["jenis"] == "kredit" and "GAJI" in t["keterangan"].upper():
            t["nominal"] = nominal


def test_berkas_bersih_tidak_menghasilkan_temuan():
    kunci = muat_kunci("kasus-01")

    _, _, state = jalankan_graph(BERKAS / "kasus-01", case_id="kasus-01")

    assert state["temuan"] == []
    assert state["rekomendasi"] == "layak"
    assert state["dsr"] == kunci["dsr"]


def test_gaji_tidak_cocok_memakai_penghasilan_terkecil():
    kunci = muat_kunci("kasus-06")
    formulir = kunci["ekstraksi"]["Formulir"]
    ckpr = cicilan_anuitas(
        formulir["jumlah_pinjaman"], formulir["bunga_tahunan"], formulir["tenor_bulan"]
    )

    _, _, state = jalankan_graph(BERKAS / "kasus-06", case_id="kasus-06")

    periksa_temuan(state)
    assert kode_temuan(state) == {"GAJI_TIDAK_COCOK"}
    # Gaji slip 25 juta, gaji mutasi 20 juta -> penghasilan terverifikasi 20 juta.
    assert state["dsr"] == round((0 + ckpr) / 20_000_000, 4)
    assert state["dsr"] == kunci["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_setoran_tak_wajar_terdeteksi():
    kunci = muat_kunci("kasus-07")

    _, _, state = jalankan_graph(BERKAS / "kasus-07", case_id="kasus-07")

    periksa_temuan(state)
    assert kode_temuan(state) == {"SETORAN_TAK_WAJAR"}
    assert state["dsr"] == kunci["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_batas_selisih_gaji_dari_context_tidak_mengubah_angka():
    ketat = muat_kunci("kasus-06")
    _, _, longgar = jalankan_graph(
        BERKAS / "kasus-06",
        case_id="kasus-06",
        batas=Batas(selisih_gaji=0.25),
    )

    assert kode_temuan(longgar) == set()
    assert longgar["dsr"] == ketat["dsr"]
    assert longgar["rekomendasi"] == "layak"


def test_batas_setoran_dari_context_tidak_mengubah_angka():
    kunci = muat_kunci("kasus-07")
    _, _, longgar = jalankan_graph(
        BERKAS / "kasus-07",
        case_id="kasus-07",
        batas=Batas(setoran_rasio=1.0),
    )

    assert kode_temuan(longgar) == set()
    assert longgar["dsr"] == kunci["dsr"]
    assert longgar["rekomendasi"] == "layak"


def test_selisih_gaji_tepat_lima_persen_bukan_temuan():
    kunci = _kunci_kasus_01()
    kunci["ekstraksi"]["SlipGaji"]["gaji_bersih"] = 20_000_000
    _ganti_gaji_mutasi(kunci, 19_000_000)
    formulir = kunci["ekstraksi"]["Formulir"]
    ckpr = cicilan_anuitas(
        formulir["jumlah_pinjaman"], formulir["bunga_tahunan"], formulir["tenor_bulan"]
    )

    _, _, state = jalankan_graph(BERKAS / "kasus-01", kunci=kunci, llm=FakeLLM(kunci))

    assert kode_temuan(state) == set()
    assert state["dsr"] == round((0 + ckpr) / 19_000_000, 4)

    kunci["ekstraksi"]["SlipGaji"]["gaji_bersih"] = 20_000_000
    _ganti_gaji_mutasi(kunci, 18_980_000)
    _, _, state = jalankan_graph(BERKAS / "kasus-01", kunci=kunci, llm=FakeLLM(kunci))
    assert kode_temuan(state) == {"GAJI_TIDAK_COCOK"}


def test_setoran_tepat_lima_puluh_persen_bukan_temuan():
    kunci = _kunci_kasus_01()
    transaksi = kunci["ekstraksi"]["Mutasi"]["transaksi"]
    transaksi.append(
        {
            "tanggal": "2026-07-03",
            "keterangan": "SETORAN TUNAI",
            "jenis": "kredit",
            "nominal": 12_500_000,
        }
    )
    _, _, state = jalankan_graph(BERKAS / "kasus-01", kunci=kunci, llm=FakeLLM(kunci))
    assert kode_temuan(state) == set()
    assert state["rekomendasi"] == "layak"

    transaksi[-1]["nominal"] = 12_500_001
    _, _, state = jalankan_graph(BERKAS / "kasus-01", kunci=kunci, llm=FakeLLM(kunci))
    assert kode_temuan(state) == {"SETORAN_TAK_WAJAR"}
    assert state["rekomendasi"] == "perlu_data"
