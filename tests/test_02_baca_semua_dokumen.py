"""Ticket 02: lima dokumen dibaca paralel menjadi data terstruktur."""

from __future__ import annotations

from pathlib import Path

from bantu import (
    BERKAS,
    SKEMA_KE_EKSTRAKSI,
    FakeLLM,
    jalankan_graph,
    kode_temuan,
    muat_kunci,
    periksa_temuan,
    salin_berkas,
)



def test_lima_dokumen_terbaca_dari_pdf_dengan_llm_tiruan():
    kunci = muat_kunci("kasus-01")
    llm = FakeLLM(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-01", kunci=kunci, llm=llm)

    ekstraksi = state["ekstraksi"]
    assert set(ekstraksi) == set(SKEMA_KE_EKSTRAKSI.values())
    for skema, key in SKEMA_KE_EKSTRAKSI.items():
        assert ekstraksi[key] == kunci["ekstraksi"][skema], key

    assert sorted(llm.dipanggil) == sorted(SKEMA_KE_EKSTRAKSI)
    assert state["temuan"] == []
    assert state["rekomendasi"] == "layak"
    assert state["dsr"] == kunci["dsr"]
    assert state["ltv"] == kunci["ltv"]


def test_dokumen_hilang_tercatat_dan_tidak_dibaca_llm():
    kunci = muat_kunci("kasus-11")
    llm = FakeLLM(kunci)

    _, _, state = jalankan_graph(BERKAS / "kasus-11", kunci=kunci, llm=llm)

    assert not state["ekstraksi"].get("slip_gaji")
    for skema, key in SKEMA_KE_EKSTRAKSI.items():
        if skema == "SlipGaji":
            continue
        assert state["ekstraksi"][key] == kunci["ekstraksi"][skema], key

    assert "SlipGaji" not in llm.dipanggil
    periksa_temuan(state)
    hilang = [t for t in state["temuan"] if t["kode"] == "DOKUMEN_HILANG"]
    assert [t["dokumen"] for t in hilang] == ["slip_gaji"]
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}


def test_pdf_rusak_dianggap_dokumen_hilang(tmp_path: Path):
    folder = salin_berkas("kasus-01", tmp_path)
    (folder / "appraisal.pdf").write_bytes(b"bukan pdf yang terbaca")
    kunci = muat_kunci("kasus-01")
    llm = FakeLLM(kunci)

    _, _, state = jalankan_graph(folder, kunci=kunci, llm=llm)

    assert not state["ekstraksi"].get("appraisal")
    assert "Appraisal" not in llm.dipanggil
    assert state["ltv"] is None
    periksa_temuan(state)
    hilang = [t for t in state["temuan"] if t["kode"] == "DOKUMEN_HILANG"]
    assert [t["dokumen"] for t in hilang] == ["appraisal"]
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}


def test_folder_kosong_mencatat_semua_dokumen_hilang(tmp_path: Path):
    folder = tmp_path / "kosong"
    folder.mkdir()
    kunci = muat_kunci("kasus-01")

    _, _, state = jalankan_graph(folder, kunci=kunci)

    periksa_temuan(state)
    hilang = [t for t in state["temuan"] if t["kode"] == "DOKUMEN_HILANG"]
    assert {t["dokumen"] for t in hilang} == set(SKEMA_KE_EKSTRAKSI.values())
    assert len(hilang) == 5
    assert kode_temuan(state) == {"DOKUMEN_HILANG"}
    assert state["dsr"] is None
    assert state["ltv"] is None
    assert state["rekomendasi"] == "perlu_data"
