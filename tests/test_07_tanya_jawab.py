"""Ticket 07: tanya jawab ReAct memakai tool hitung dan baca bukti."""

from __future__ import annotations

import copy
import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from bantu import BERKAS, cicilan_anuitas, jalankan_graph, muat_kunci

from kpr_copilot.context import Context
from kpr_copilot.tanya import build_tanya_graph


class FakeTanyaLLM:
    """LLM tiruan dengan skrip jawaban; tiap jawaban bisa memanggil tool."""

    def __init__(self, langkah=None):
        self.langkah = list(langkah or [])
        self.tools = None
        self.panggilan: list[list] = []

    def bind_tools(self, tools, **kwargs):
        self.tools = list(tools)
        return self

    def invoke(self, messages, **kwargs):
        self.panggilan.append(list(messages))
        if self.langkah:
            return self.langkah.pop(0)(messages, self.tools)
        return AIMessage(content="Jawaban uji.")


def _cari_tool(tools, field: set[str]):
    for tool in tools or []:
        args = getattr(tool, "args", None) or {}
        if field <= set(args):
            return tool
    nama = [getattr(t, "name", str(t)) for t in (tools or [])]
    raise AssertionError(f"Tool dengan field {sorted(field)} tidak ada di {nama}")


def test_react_memakai_tool_hitung_dan_tool_baca_bukti():
    kunci = muat_kunci("kasus-06")
    _, _, hasil_awal = jalankan_graph(BERKAS / "kasus-06", case_id="kasus-06")
    assert hasil_awal["temuan"]
    hasil = dict(hasil_awal)
    hasil["keputusan"] = {"keputusan": "ditolak", "alasan": "uji", "rekomendasi": "perlu_data"}
    hasil_salin = copy.deepcopy(hasil)

    ckpr = cicilan_anuitas(600_000_000, 0.085, 180)
    harapan_dsr = round((0 + ckpr) / 20_000_000, 4)
    dipakai: dict[str, str] = {}

    def langkah_tool(messages, tools):
        dsr_tool = _cari_tool(tools, {"cicilan_lama", "cicilan_kpr", "penghasilan"})
        bukti_tool = _cari_tool(tools, {"bagian"})
        dipakai["dsr"] = dsr_tool.name
        dipakai["bukti"] = bukti_tool.name
        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": dsr_tool.name,
                    "args": {
                        "cicilan_lama": 0,
                        "cicilan_kpr": ckpr,
                        "penghasilan": 20_000_000,
                    },
                    "id": "call_dsr",
                    "type": "tool_call",
                },
                {
                    "name": bukti_tool.name,
                    "args": {"bagian": "temuan"},
                    "id": "call_bukti",
                    "type": "tool_call",
                },
            ],
        )

    fake = FakeTanyaLLM(
        [
            langkah_tool,
            lambda messages, tools: AIMessage(content="Jawaban uji."),
        ]
    )
    graph = build_tanya_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "tanya-1"}}
    graph.invoke(
        {
            "messages": [HumanMessage(content="Berapa DSR dan apa temuannya?")],
            "hasil": hasil,
        },
        config,
        context=Context(llm=fake),
    )

    state = graph.get_state(config).values
    assert fake.tools is not None and len(fake.tools) >= 2
    tool_pesan = [m for m in state["messages"] if isinstance(m, ToolMessage)]
    assert {m.name for m in tool_pesan} == {dipakai["dsr"], dipakai["bukti"]}

    pesan_hitung = next(m for m in tool_pesan if m.name == dipakai["dsr"])
    assert float(pesan_hitung.content) == harapan_dsr
    assert harapan_dsr == kunci["dsr"]

    pesan_bukti = next(m for m in tool_pesan if m.name == dipakai["bukti"])
    assert json.loads(pesan_bukti.content) == hasil["temuan"]
    assert any(t["kode"] == "GAJI_TIDAK_COCOK" for t in json.loads(pesan_bukti.content))

    assert isinstance(state["messages"][-1], AIMessage)
    assert state["messages"][-1].content == "Jawaban uji."
    assert state["hasil"] == hasil_salin
    assert state["hasil"]["keputusan"]["keputusan"] == "ditolak"


def test_riwayat_panjang_diringkas():
    kunci = muat_kunci("kasus-06")
    _, _, hasil = jalankan_graph(BERKAS / "kasus-06", case_id="kasus-06")
    pesan_masuk = []
    for i in range(15):
        pesan_masuk.append(HumanMessage(content=f"Pertanyaan {i}"))
        pesan_masuk.append(AIMessage(content=f"Jawaban {i}"))

    fake = FakeTanyaLLM()
    graph = build_tanya_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "tanya-panjang"}}
    graph.invoke(
        {"messages": pesan_masuk, "hasil": hasil},
        config,
        context=Context(llm=fake),
    )

    state = graph.get_state(config).values
    assert len(fake.panggilan) >= 2
    assert len(state["messages"]) < len(pesan_masuk)
    assert state["hasil"] == hasil
