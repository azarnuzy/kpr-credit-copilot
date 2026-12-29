"""Ticket 04: Temuan kredit dan agunan, DSR/LTV, dan Rekomendasi."""

from __future__ import annotations

import pytest

from bantu import (
    BERKAS,
    cicilan_anuitas,
    jalankan_graph,
    kode_temuan,
    muat_kunci,
    periksa_temuan,
)

from kpr_copilot.config import Batas


def _ckpr(kunci: dict) -> int:
    f = kunci["ekstraksi"]["Formulir"]
    return cicilan_anuitas(f["jumlah_pinjaman"], f["bunga_tahunan"], f["tenor_bulan"])


def test_berkas_bersih_lengkap_layak():
    kunci = muat_kunci("kasus-01")
    _, _, state = jalankan_graph(BERKAS / "kasus-01", case_id="kasus-01")

    periksa_temuan(state)
    assert state["temuan"] == []
    assert state["dsr"] == kunci["dsr"]
    assert state["ltv"] == kunci["ltv"]
    assert state["rekomendasi"] == "layak"


def test_cicilan_tersembunyi_masuk_dsr_sekali_per_bulan():
    kunci = muat_kunci("kasus-08")
    ckpr = _ckpr(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-08", case_id="kasus-08")

    periksa_temuan(state)
    assert kode_temuan(state) == {"CICILAN_TERSEMBUNYI"}
    # Cicilan aktif 2,5 juta + cicilan tersembunyi 1,5 juta (sekali, bukan tiga bulan).
    assert state["dsr"] == round((2_500_000 + 1_500_000 + ckpr) / 35_000_000, 4)
    assert state["dsr"] != round((2_500_000 + 3 * 1_500_000 + ckpr) / 35_000_000, 4)
    assert state["dsr"] == kunci["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_tunggakan_kolektibilitas_dua_dan_tiga():
    kunci_dua = muat_kunci("kasus-09")
    _, _, state = jalankan_graph(BERKAS / "kasus-09", case_id="kasus-09")
    periksa_temuan(state)
    assert kode_temuan(state) == {"TUNGGAKAN"}
    assert state["rekomendasi"] == "perlu_data"
    assert state["dsr"] == kunci_dua["dsr"]

    kunci_tiga = muat_kunci("kasus-18")
    _, _, state = jalankan_graph(BERKAS / "kasus-18", case_id="kasus-18")
    periksa_temuan(state)
    assert kode_temuan(state) == {"TUNGGAKAN"}
    assert state["rekomendasi"] == "tidak_layak"
    assert state["dsr"] == kunci_tiga["dsr"]


def test_agunan_kurang_dan_batas_agunan():
    kunci = muat_kunci("kasus-10")
    _, _, state = jalankan_graph(BERKAS / "kasus-10", case_id="kasus-10")

    periksa_temuan(state)
    assert kode_temuan(state) == {"AGUNAN_KURANG"}
    assert state["ltv"] == round(720_000_000 / 900_000_000, 4)
    assert state["rekomendasi"] == "perlu_data"

    _, _, longgar = jalankan_graph(
        BERKAS / "kasus-10", case_id="kasus-10", batas=Batas(agunan_selisih=0.30)
    )
    assert kode_temuan(longgar) == set()
    assert longgar["rekomendasi"] == "layak"
    assert longgar["dsr"] == state["dsr"]
    assert longgar["ltv"] == state["ltv"]


def test_batas_dsr_dan_ltv_dari_context():
    kunci_dsr = muat_kunci("kasus-16")
    _, _, state = jalankan_graph(BERKAS / "kasus-16", case_id="kasus-16")
    assert state["temuan"] == []
    assert state["dsr"] > 0.40
    assert state["dsr"] == kunci_dsr["dsr"]
    assert state["rekomendasi"] == "tidak_layak"

    _, _, longgar = jalankan_graph(
        BERKAS / "kasus-16", case_id="kasus-16", batas=Batas(dsr_maks=0.50)
    )
    assert longgar["dsr"] == state["dsr"]
    assert longgar["rekomendasi"] == "layak"

    kunci_ltv = muat_kunci("kasus-17")
    _, _, state = jalankan_graph(BERKAS / "kasus-17", case_id="kasus-17")
    assert state["temuan"] == []
    assert state["ltv"] == kunci_ltv["ltv"]
    assert state["ltv"] > 0.90
    assert state["rekomendasi"] == "tidak_layak"

    _, _, longgar = jalankan_graph(
        BERKAS / "kasus-17", case_id="kasus-17", batas=Batas(ltv_maks=0.95)
    )
    assert longgar["ltv"] == state["ltv"]
    assert longgar["rekomendasi"] == "layak"


def test_ltv_tepat_di_batas_bukan_tidak_layak():
    _, _, state = jalankan_graph(BERKAS / "kasus-29", case_id="kasus-29")
    assert state["ltv"] == 0.9
    assert state["temuan"] == []
    assert state["rekomendasi"] == "layak"


@pytest.mark.parametrize(
    "case_id, kode",
    [
        ("kasus-06", "GAJI_TIDAK_COCOK"),
        ("kasus-07", "SETORAN_TAK_WAJAR"),
        ("kasus-08", "CICILAN_TERSEMBUNYI"),
        ("kasus-09", "TUNGGAKAN"),
        ("kasus-10", "AGUNAN_KURANG"),
    ],
)
def test_tiap_jenis_temuan_tunggal(case_id: str, kode: str):
    kunci = muat_kunci(case_id)
    _, _, state = jalankan_graph(BERKAS / case_id, case_id=case_id)
    periksa_temuan(state)
    assert kode_temuan(state) == {kode}
    assert state["dsr"] == kunci["dsr"]
    assert state["ltv"] == kunci["ltv"]
    assert state["rekomendasi"] == kunci["rekomendasi"]


def test_riwayat_hilang_memakai_cicilan_lain_dinyatakan():
    kunci = muat_kunci("kasus-13")
    ckpr = _ckpr(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-13", case_id="kasus-13")

    periksa_temuan(state)
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["dsr"] == round((1_000_000 + ckpr) / 25_000_000, 4)
    assert state["dsr"] == kunci["dsr"]
    assert state["ltv"] == kunci["ltv"]
    assert state["rekomendasi"] == "perlu_data"


def test_appraisal_hilang_ltv_kosong():
    _, _, state = jalankan_graph(BERKAS / "kasus-14", case_id="kasus-14")
    periksa_temuan(state)
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["ltv"] is None
    assert state["dsr"] == muat_kunci("kasus-14")["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_mutasi_hilang_memakai_gaji_slip_dan_fasilitas_aktif():
    kunci = muat_kunci("kasus-12")
    ckpr = _ckpr(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-12", case_id="kasus-12")

    periksa_temuan(state)
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["dsr"] == round((1_500_000 + ckpr) / 25_000_000, 4)
    assert state["dsr"] == kunci["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_slip_hilang_memakai_gaji_mutasi():
    kunci = muat_kunci("kasus-11")
    ckpr = _ckpr(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-11", case_id="kasus-11")

    periksa_temuan(state)
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["dsr"] == round((0 + ckpr) / 25_000_000, 4)
    assert state["dsr"] == kunci["dsr"]
    assert state["rekomendasi"] == "perlu_data"


def test_formulir_hilang_perlu_data_dan_angka_kosong():
    _, _, state = jalankan_graph(BERKAS / "kasus-30", case_id="kasus-30")
    periksa_temuan(state)
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["dsr"] is None
    assert state["ltv"] is None
    assert state["rekomendasi"] == "perlu_data"
