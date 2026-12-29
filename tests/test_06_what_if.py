"""Ticket 06: what-if membuat cabang baru tanpa mengubah berkas asli."""

from __future__ import annotations

import copy

from bantu import BERKAS, FakeLLM, cicilan_anuitas, jalankan_graph, muat_kunci

from kpr_copilot.context import Context
from kpr_copilot.whatif import what_if


def test_what_if_tenor_dan_uang_muka_tidak_mengubah_thread_asli():
    kunci = muat_kunci("kasus-01")
    graph, config, asli = jalankan_graph(BERKAS / "kasus-01", case_id="kasus-01")
    asli_salin = copy.deepcopy(asli)
    jumlah_riwayat = len(list(graph.get_state_history(config)))
    llm_cabang = FakeLLM(kunci)

    hasil = what_if(
        graph,
        config,
        tenor_bulan=240,
        uang_muka=300_000_000,
        context=Context(llm=llm_cabang),
    )

    assert llm_cabang.dipanggil == []
    assert hasil["ekstraksi"]["formulir"]["tenor_bulan"] == 240
    assert hasil["ekstraksi"]["formulir"]["jumlah_pinjaman"] == 700_000_000
    ckpr = cicilan_anuitas(700_000_000, 0.085, 240)
    assert hasil["cicilan_kpr"] == ckpr
    assert hasil["dsr"] == round((0 + ckpr) / 25_000_000, 4)
    assert hasil["dsr"] != asli["dsr"]
    assert hasil["ltv"] == 0.7
    assert hasil["ltv"] != asli["ltv"]
    assert hasil["rekomendasi"] == "layak"
    assert hasil["temuan"] == []
    assert hasil["keputusan"] is None

    assert graph.get_state(config).values == asli_salin
    assert len(list(graph.get_state_history(config))) == jumlah_riwayat


def test_what_if_mengubah_rekomendasi_di_cabang_saja():
    kunci = muat_kunci("kasus-16")
    graph, config, asli = jalankan_graph(BERKAS / "kasus-16", case_id="kasus-16")
    assert asli["rekomendasi"] == "tidak_layak"
    assert asli["dsr"] > 0.40
    asli_salin = copy.deepcopy(asli)

    hasil = what_if(
        graph,
        config,
        tenor_bulan=360,
        context=Context(llm=FakeLLM(kunci)),
    )

    ckpr = cicilan_anuitas(900_000_000, 0.085, 360)
    assert hasil["cicilan_kpr"] == ckpr
    assert hasil["dsr"] == round(ckpr / 20_000_000, 4)
    assert hasil["dsr"] < 0.40
    assert hasil["ltv"] == 0.8
    assert hasil["rekomendasi"] == "layak"
    assert hasil["keputusan"] is None

    assert graph.get_state(config).values == asli_salin
    assert graph.get_state(config).values["rekomendasi"] == "tidak_layak"
