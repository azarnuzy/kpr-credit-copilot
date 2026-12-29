"""Alat bantu test: Berkas Pengajuan asli, kunci jawaban, dan LLM tiruan."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))
DATA = ROOT / "data"
BERKAS = DATA / "berkas"
KUNCI = DATA / "kunci"

# Schema ekstraksi -> key dokumen di state ekstraksi.
SKEMA_KE_EKSTRAKSI = {
    "Formulir": "formulir",
    "SlipGaji": "slip_gaji",
    "Mutasi": "mutasi",
    "RiwayatKredit": "riwayat_kredit",
    "Appraisal": "appraisal",
}

KODE_TEMUAN = {
    "GAJI_TIDAK_COCOK",
    "SETORAN_TAK_WAJAR",
    "CICILAN_TERSEMBUNYI",
    "TUNGGAKAN",
    "AGUNAN_KURANG",
    "DOKUMEN_HILANG",
}


def muat_kunci(case_id: str) -> dict:
    return json.loads((KUNCI / f"{case_id}.json").read_text(encoding="utf-8"))


def kode_temuan(state: dict) -> set[str]:
    return {t["code"] for t in (state.get("findings") or [])}


def cicilan_anuitas(pokok: int, bunga_tahunan: float, tenor_bulan: int) -> int:
    r = bunga_tahunan / 12
    if r == 0:
        return round(pokok / tenor_bulan)
    faktor = (1 + r) ** tenor_bulan
    return round(pokok * r * faktor / (faktor - 1))


def periksa_temuan(state: dict) -> None:
    for t in state.get("temuan") or []:
        assert t["kode"] in KODE_TEMUAN
        assert isinstance(t["dokumen"], str) and t["dokumen"]
        assert isinstance(t["bukti"], list) and t["bukti"]
        assert all(isinstance(b, str) and b for b in t["bukti"])


class _StructuredLLM:
    def __init__(self, llm: "FakeLLM", schema):
        self.llm = llm
        self.schema = schema

    def invoke(self, messages):
        nama = self.schema.__name__
        self.llm.dipanggil.append(nama)
        data = self.llm.kunci["ekstraksi"].get(nama)
        if data is None:
            raise AssertionError(f"LLM dipanggil untuk dokumen yang hilang: {nama}")
        return self.schema.model_validate(data)


class FakeLLM:
    """LLM tiruan yang menjawab dari data/kunci, tanpa panggilan jaringan."""

    def __init__(self, kunci: dict):
        self.kunci = kunci
        self.dipanggil: list[str] = []

    def with_structured_output(self, schema):
        return _StructuredLLM(self, schema)

    def invoke(self, messages):
        from langchain_core.messages import AIMessage

        return AIMessage(content="Memo Kredit uji. Angka dan Temuan berasal dari kode.")


def fake_llm(case_id: str) -> FakeLLM:
    return FakeLLM(muat_kunci(case_id))


def jalankan_graph(
    folder: str | Path,
    *,
    case_id: str | None = None,
    kunci: dict | None = None,
    batas=None,
    llm=None,
    checkpointer=None,
    thread_id: str | None = None,
):
    """Jalankan graph lewat API publik dan kembalikan (graph, config, state)."""
    from langgraph.checkpoint.memory import InMemorySaver

    from kpr_copilot.context import Context
    from kpr_copilot.graph import build_graph

    if llm is None:
        llm = FakeLLM(kunci if kunci is not None else muat_kunci(case_id))
    if checkpointer is None:
        checkpointer = InMemorySaver()
    graph = build_graph(checkpointer=checkpointer)
    config = {"configurable": {"thread_id": thread_id or str(folder)}}
    kwargs = {"llm": llm}
    if batas is not None:
        kwargs["limits"] = batas
    graph.invoke({"application_dir": str(folder)}, config, context=Context(**kwargs))
    state = graph.get_state(config).values
    return graph, config, state


def salin_berkas(case_id: str, tmp_path: Path, nama: str | None = None) -> Path:
    tujuan = tmp_path / (nama or case_id)
    shutil.copytree(BERKAS / case_id, tujuan)
    return tujuan
