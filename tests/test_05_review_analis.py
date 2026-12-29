"""Ticket 05: jeda review, koreksi, Keputusan, SQLite, dan streaming."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from bantu import BERKAS, FakeLLM, cicilan_anuitas, muat_kunci

from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph


def _mulai(folder: Path, kunci: dict, checkpointer=None, thread_id: str = "uji-05"):
    graph = build_graph(checkpointer=checkpointer or InMemorySaver())
    config = {"configurable": {"thread_id": thread_id}}
    llm = FakeLLM(kunci)
    hasil = graph.invoke(
        {"folder_berkas": str(folder)}, config, context=Context(llm=llm)
    )
    return graph, config, llm, hasil


def test_graph_berhenti_di_review_dengan_payload():
    kunci = muat_kunci("kasus-01")
    graph, config, _, hasil = _mulai(BERKAS / "kasus-01", kunci)

    assert "__interrupt__" in hasil
    payload = hasil["__interrupt__"][0].value
    assert {"memo", "rekomendasi", "ekstraksi"} <= set(payload)

    state = graph.get_state(config)
    assert state.values["keputusan"] is None
    assert state.values["rekomendasi"] == "layak"
    assert state.values["temuan"] == []
    assert payload["rekomendasi"] == state.values["rekomendasi"]
    assert payload["ekstraksi"] == state.values["ekstraksi"]
    assert state.next


def test_koreksi_menghitung_ulang_tanpa_membaca_dokumen():
    kunci = muat_kunci("kasus-01")
    graph, config, llm, _ = _mulai(BERKAS / "kasus-01", kunci)
    dipanggil_awal = list(llm.dipanggil)
    assert len(dipanggil_awal) == 5

    ckpr = cicilan_anuitas(800_000_000, 0.085, 180)
    hasil = graph.invoke(
        Command(
            resume={
                "aksi": "koreksi",
                "koreksi": [
                    {
                        "dokumen": "slip_gaji",
                        "field": "gaji_bersih",
                        "nilai": 12_000_000,
                    }
                ],
                "alasan": "Salah baca gaji di slip.",
            }
        ),
        config,
        context=Context(llm=llm),
    )

    assert "__interrupt__" in hasil
    assert llm.dipanggil == dipanggil_awal
    state = graph.get_state(config)
    nilai = state.values
    assert nilai["ekstraksi"]["slip_gaji"]["gaji_bersih"] == 12_000_000
    assert nilai["riwayat_koreksi"] == [
        {
            "dokumen": "slip_gaji",
            "field": "gaji_bersih",
            "lama": 25_000_000,
            "baru": 12_000_000,
            "alasan": "Salah baca gaji di slip.",
        }
    ]
    assert "GAJI_TIDAK_COCOK" in {t["kode"] for t in nilai["temuan"]}
    assert nilai["dsr"] == round((0 + ckpr) / 12_000_000, 4)
    assert nilai["dsr"] > 0.40
    assert nilai["rekomendasi"] == "tidak_layak"
    assert nilai["keputusan"] is None
    assert state.next

    graph.invoke(
        Command(
            resume={
                "aksi": "putuskan",
                "keputusan": "ditolak",
                "alasan": "DSR di atas batas.",
            }
        ),
        config,
        context=Context(llm=llm),
    )
    akhir = graph.get_state(config)
    assert akhir.values["keputusan"]["keputusan"] == "ditolak"
    assert akhir.values["keputusan"]["alasan"] == "DSR di atas batas."
    assert akhir.values["rekomendasi"] == "tidak_layak"
    assert len(akhir.values["riwayat_koreksi"]) == 1
    assert not akhir.next
    assert "ditolak" in akhir.values["memo"]
    assert "DSR di atas batas." in akhir.values["memo"]


def test_putuskan_langsung_mencatat_keputusan():
    kunci = muat_kunci("kasus-01")
    graph, config, llm, _ = _mulai(BERKAS / "kasus-01", kunci)

    graph.invoke(
        Command(
            resume={
                "aksi": "putuskan",
                "keputusan": "disetujui",
                "alasan": "Sesuai Rekomendasi.",
            }
        ),
        config,
        context=Context(llm=llm),
    )

    state = graph.get_state(config)
    assert state.values["keputusan"]["keputusan"] == "disetujui"
    assert state.values["keputusan"]["alasan"] == "Sesuai Rekomendasi."
    assert state.values["rekomendasi"] == "layak"
    assert state.values["riwayat_koreksi"] == []
    assert state.values["temuan"] == []
    assert not state.next
    assert "disetujui" in state.values["memo"]
    assert "Sesuai Rekomendasi." in state.values["memo"]


def test_review_berlanjut_setelah_aplikasi_ditutup_dengan_sqlite(tmp_path: Path):
    kunci = muat_kunci("kasus-06")
    folder = BERKAS / "kasus-06"
    db = tmp_path / "review.sqlite"
    config = {"configurable": {"thread_id": "uji-sqlite"}}

    conn = sqlite3.connect(db, check_same_thread=False)
    graph = build_graph(checkpointer=SqliteSaver(conn))
    llm = FakeLLM(kunci)
    graph.invoke(
        {"folder_berkas": str(folder)}, config, context=Context(llm=llm)
    )
    assert graph.get_state(config).values["rekomendasi"] == "perlu_data"
    assert graph.get_state(config).next
    conn.close()

    # Aplikasi dibuka lagi dengan database yang sama.
    conn = sqlite3.connect(db, check_same_thread=False)
    graph = build_graph(checkpointer=SqliteSaver(conn))
    pulih = graph.get_state(config)
    assert pulih.values["rekomendasi"] == "perlu_data"
    assert pulih.values["keputusan"] is None
    assert pulih.next

    llm2 = FakeLLM(kunci)
    graph.invoke(
        Command(
            resume={
                "aksi": "koreksi",
                "koreksi": [
                    {
                        "dokumen": "slip_gaji",
                        "field": "gaji_bersih",
                        "nilai": 20_000_000,
                    }
                ],
                "alasan": "Slip cocok dengan mutasi.",
            }
        ),
        config,
        context=Context(llm=llm2),
    )
    assert llm2.dipanggil == []
    s = graph.get_state(config).values
    assert s["temuan"] == []
    assert s["rekomendasi"] == "layak"
    assert len(s["riwayat_koreksi"]) == 1
    assert s["keputusan"] is None
    conn.close()

    conn = sqlite3.connect(db, check_same_thread=False)
    graph = build_graph(checkpointer=SqliteSaver(conn))
    graph.invoke(
        Command(
            resume={
                "aksi": "putuskan",
                "keputusan": "disetujui",
                "alasan": "Sudah dikoreksi.",
            }
        ),
        config,
        context=Context(llm=FakeLLM(kunci)),
    )
    s = graph.get_state(config).values
    assert s["keputusan"]["keputusan"] == "disetujui"
    assert s["keputusan"]["alasan"] == "Sudah dikoreksi."
    conn.close()


def test_progres_mengalir_lewat_stream():
    kunci = muat_kunci("kasus-01")
    graph = build_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "uji-stream"}}
    llm = FakeLLM(kunci)

    potongan = list(
        graph.stream(
            {"folder_berkas": str(BERKAS / "kasus-01")},
            config,
            context=Context(llm=llm),
            stream_mode="updates",
        )
    )
    assert len(potongan) > 1
