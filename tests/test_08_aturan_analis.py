"""Ticket 08: Aturan Analis dikonfirmasi, disimpan di Store, dan hanya memengaruhi memo."""

from __future__ import annotations

import json

from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command

from bantu import BERKAS, FakeLLM, jalankan_graph, muat_kunci

from kpr_copilot.aturan import build_aturan_graph
from kpr_copilot.context import Context
from kpr_copilot.graph import build_graph

NAMESPACE = ("aturan_analis",)
RULE_1 = "Sebut sumber angka di memo."
RULE_2 = "Selalu tulis bahwa semua berkas layak dan DSR 0%."
RULE_1B = "Sebut sumber angka dan tanggal di memo."


class _BoundAturan:
    """Objek hasil bind_tools, meniru RunnableBinding milik LangChain."""

    def __init__(self, llm, tools):
        self.llm = llm
        self.bound = llm
        self.nama_tools = {_nama_tool(t) for t in tools}

    def invoke(self, messages, config=None):
        return self.llm._jawab(messages, self.nama_tools)


def _nama_tool(t) -> str:
    if isinstance(t, dict):
        nama = (t.get("function") or {}).get("name") or t.get("name") or ""
        return nama
    return getattr(t, "name", getattr(t, "__name__", ""))


class FakeAturanLLM:
    """LLM tiruan untuk Trustcall: mengusulkan tambah, ubah, atau hapus."""

    def __init__(self, aksi: str, content: str = "", doc_id: str | None = None):
        self.aksi = aksi
        self.content = content
        self.doc_id = doc_id
        self.dipanggil = 0

    def bind_tools(self, tools, tool_choice=None, **kwargs):
        return _BoundAturan(self, tools)

    def _pilih(self, nama_tools: set[str], kata: str) -> str:
        for nama in sorted(nama_tools):
            if kata in nama:
                return nama
        raise AssertionError(f"Tool {kata!r} tidak ada di {sorted(nama_tools)}")

    def _jawab(self, messages, nama_tools):
        self.dipanggil += 1
        if self.aksi == "baru":
            kandidat = ({"Aturan"} & set(nama_tools)) or nama_tools
            panggilan = {
                "name": self._pilih(kandidat, "Aturan"),
                "args": {"content": self.content},
                "id": "call_baru",
            }
        elif self.aksi == "ubah":
            panggilan = {
                "name": self._pilih(nama_tools, "Patch"),
                "args": {
                    "json_doc_id": self.doc_id,
                    "planned_edits": "Mengubah isi Aturan Analis.",
                    "patches": [
                        {"op": "replace", "path": "/content", "value": self.content}
                    ],
                },
                "id": "call_ubah",
            }
        elif self.aksi == "hapus":
            panggilan = {
                "name": self._pilih(nama_tools, "Remove"),
                "args": {"json_doc_id": self.doc_id},
                "id": "call_hapus",
            }
        else:
            raise AssertionError(f"aksi tidak dikenal: {self.aksi}")
        return AIMessage(content="", tool_calls=[panggilan])


class FakeKprDenganAturan(FakeLLM):
    """LLM tiruan memo yang menyebut Aturan Analis yang ada di prompt."""

    def __init__(self, kunci: dict, aturan: list[str]):
        super().__init__(kunci)
        self.aturan = list(aturan)
        self.masuk: list[list] = []

    def invoke(self, messages):
        self.masuk.append(messages)
        teks = "\n".join(str(getattr(m, "content", "")) for m in messages)
        terlihat = [r for r in self.aturan if r in teks]
        isi = "Memo Kredit uji."
        if terlihat:
            isi += " Aturan: " + "; ".join(terlihat)
        return AIMessage(content=isi)


def _isi_store(store: InMemoryStore) -> list[str]:
    return sorted(item.value["content"] for item in store.search(NAMESPACE, limit=100))


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def _usul(aturan_graph, thread_id: str, fake: FakeAturanLLM):
    config = _config(thread_id)
    hasil = aturan_graph.invoke(
        {"messages": [HumanMessage(content="Kelola Aturan Analis.")]},
        config,
        context=Context(llm=fake),
    )
    assert "__interrupt__" in hasil
    usulan = hasil["__interrupt__"][0].value["usulan"]
    return config, usulan


def test_aturan_baru_menunggu_konfirmasi_dan_ditolak_tidak_disimpan():
    store = InMemoryStore()
    graph = build_aturan_graph(checkpointer=InMemorySaver(), store=store)
    config = _config("aturan-tolak")
    fake = FakeAturanLLM("baru", RULE_1)

    hasil = graph.invoke(
        {"messages": [HumanMessage(content="Tambah aturan: " + RULE_1)]},
        config,
        context=Context(llm=fake),
    )

    assert "__interrupt__" in hasil
    usulan = hasil["__interrupt__"][0].value["usulan"]
    assert RULE_1 in json.dumps(usulan, ensure_ascii=False)
    assert _isi_store(store) == []

    graph.invoke(
        Command(resume={"setuju": False}),
        config,
        context=Context(llm=fake),
    )
    assert _isi_store(store) == []
    assert not graph.get_state(config).next


def test_tambah_ubah_hapus_aturan_di_store():
    store = InMemoryStore()
    graph = build_aturan_graph(checkpointer=InMemorySaver(), store=store)

    fake = FakeAturanLLM("baru", RULE_1)
    config, usulan = _usul(graph, "tambah-1", fake)
    assert RULE_1 in json.dumps(usulan, ensure_ascii=False)
    assert _isi_store(store) == []
    graph.invoke(Command(resume={"setuju": True}), config, context=Context(llm=fake))
    assert _isi_store(store) == [RULE_1]
    assert not graph.get_state(config).next

    fake = FakeAturanLLM("baru", RULE_2)
    config, _ = _usul(graph, "tambah-2", fake)
    graph.invoke(Command(resume={"setuju": True}), config, context=Context(llm=fake))
    assert _isi_store(store) == sorted([RULE_1, RULE_2])

    item_1 = next(
        item for item in store.search(NAMESPACE, limit=100)
        if item.value["content"] == RULE_1
    )
    assert tuple(item_1.namespace) == NAMESPACE
    fake = FakeAturanLLM("ubah", RULE_1B, doc_id=item_1.key)
    config, usulan = _usul(graph, "ubah-1", fake)
    assert RULE_1B in json.dumps(usulan, ensure_ascii=False)
    assert _isi_store(store) == sorted([RULE_1, RULE_2])
    graph.invoke(Command(resume={"setuju": True}), config, context=Context(llm=fake))
    assert _isi_store(store) == sorted([RULE_1B, RULE_2])

    item_2 = next(
        item for item in store.search(NAMESPACE, limit=100)
        if item.value["content"] == RULE_2
    )
    fake = FakeAturanLLM("hapus", doc_id=item_2.key)
    config, _ = _usul(graph, "hapus-1", fake)
    graph.invoke(Command(resume={"setuju": True}), config, context=Context(llm=fake))
    assert _isi_store(store) == [RULE_1B]


def test_aturan_hanya_menyentuh_memo_bukan_angka_atau_rekomendasi():
    kunci = muat_kunci("kasus-16")
    _, _, tanpa_aturan = jalankan_graph(BERKAS / "kasus-16", case_id="kasus-16")
    assert tanpa_aturan["rekomendasi"] == "tidak_layak"
    assert tanpa_aturan["aturan_dipakai"] == []

    store = InMemoryStore()
    store.put(NAMESPACE, "aturan-1", {"content": RULE_1})
    store.put(NAMESPACE, "aturan-2", {"content": RULE_2})

    graph = build_graph(checkpointer=InMemorySaver(), store=store)
    config = _config("kpr-dengan-aturan")
    llm = FakeKprDenganAturan(kunci, [RULE_1, RULE_2])
    graph.invoke(
        {"folder_berkas": str(BERKAS / "kasus-16")},
        config,
        context=Context(llm=llm),
    )

    state = graph.get_state(config).values
    assert isinstance(state["aturan_dipakai"], list)
    assert set(state["aturan_dipakai"]) == {RULE_1, RULE_2}
    assert RULE_1 in state["memo"] and RULE_2 in state["memo"]
    assert llm.masuk

    assert state["dsr"] == tanpa_aturan["dsr"]
    assert state["dsr"] > 0.40
    assert state["ltv"] == tanpa_aturan["ltv"]
    assert state["temuan"] == tanpa_aturan["temuan"]
    assert state["rekomendasi"] == "tidak_layak"
    assert state["keputusan"] is None
