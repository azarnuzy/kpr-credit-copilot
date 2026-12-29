"""Model tiruan untuk mode demo UI (KPR_FAKE_LLM=1).

Semua data berasal dari data/kunci/<kasus>.json. Tidak ada panggilan jaringan.
Mode ini hanya untuk demo dan test. Mode ini tidak mengukur kualitas model asli.
"""

from __future__ import annotations

import json
import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage


def _teks(content) -> str:
    if isinstance(content, str):
        return content
    return json.dumps(content, ensure_ascii=False, default=str)


def _persen(nilai) -> str:
    if nilai is None:
        return "-"
    return f"{nilai * 100:.2f}%"


def _rupiah(nilai) -> str:
    if nilai is None:
        return "-"
    try:
        return "Rp " + f"{int(round(nilai)):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(nilai)


class _StructuredFake:
    def __init__(self, llm: "FakeLLM", schema):
        self.llm = llm
        self.schema = schema

    def invoke(self, messages):
        nama = self.schema.__name__
        data = (self.llm.kunci.get("ekstraksi") or {}).get(nama)
        if data is None:
            raise ValueError(f"Kunci untuk dokumen {nama} tidak ada.")
        return self.schema.model_validate(data)


class FakeLLM:
    """Meniru LLM untuk graph kpr: ekstraksi dari kunci, memo dari state."""

    def __init__(self, kunci: dict):
        self.kunci = kunci

    def with_structured_output(self, schema):
        return _StructuredFake(self, schema)

    def invoke(self, messages):
        ringkasan: dict = {}
        system = ""
        for pesan in messages:
            if isinstance(pesan, SystemMessage):
                system = _teks(pesan.content)
            elif isinstance(pesan, HumanMessage):
                try:
                    ringkasan = json.loads(_teks(pesan.content))
                except (TypeError, json.JSONDecodeError):
                    pass
        return AIMessage(content=_tulis_memo(ringkasan, system))


def _tulis_memo(ringkasan: dict, system: str) -> str:
    ekstraksi = ringkasan.get("ekstraksi") or {}
    formulir = ekstraksi.get("formulir") or {}
    temuan = ringkasan.get("temuan") or []

    baris = ["Memo Kredit (mode demo, model palsu).", ""]
    if formulir.get("nama"):
        baris.append(f"Pemohon: {formulir['nama']}.")
    baris.append(f"Penghasilan terverifikasi: {_rupiah(ringkasan.get('penghasilan'))}.")
    baris.append(f"Cicilan KPR: {_rupiah(ringkasan.get('cicilan_kpr'))}.")
    baris.append(f"Cicilan lama: {_rupiah(ringkasan.get('cicilan_lama'))}.")
    baris.append(
        f"DSR: {_persen(ringkasan.get('dsr'))} ({ringkasan.get('dsr')}). "
        f"LTV: {_persen(ringkasan.get('ltv'))} ({ringkasan.get('ltv')})."
    )
    baris.append("")
    if temuan:
        baris.append("Temuan:")
        for t in temuan:
            bukti = "; ".join(t.get("bukti") or [])
            baris.append(
                f"- {t.get('kode')}: {t.get('pesan')} "
                f"(dokumen: {t.get('dokumen')}; bukti: {bukti})"
            )
    else:
        baris.append("Temuan: tidak ada.")
    baris.append("")
    baris.append(f"Rekomendasi: {ringkasan.get('rekomendasi')}.")

    aturan = re.findall(r"^- (.+)$", system, flags=re.MULTILINE)
    if aturan:
        baris.append("")
        baris.append("Aturan Analis dipakai:")
        baris.extend(f"- {isi}" for isi in aturan)
    return "\n".join(baris)


class FakeTanyaLLM:
    """Meniru LLM tanya jawab: selalu meminta bukti lewat tool, lalu merangkum."""

    def __init__(self):
        self.tools: list = []

    def bind_tools(self, tools, **kwargs):
        self.tools = list(tools)
        return self

    def invoke(self, messages, **kwargs):
        terakhir = messages[-1]
        if isinstance(terakhir, ToolMessage):
            return AIMessage(content=self._rangkum(messages))

        pertanyaan = ""
        for pesan in reversed(messages):
            if isinstance(pesan, HumanMessage):
                pertanyaan = _teks(pesan.content)
                break
        nama_bukti = None
        for tool in self.tools:
            nama = getattr(tool, "name", "")
            if "bukti" in nama:
                nama_bukti = nama
                break
        if nama_bukti is None:
            return AIMessage(content="Jawaban mode demo (model palsu): tool bukti tidak tersedia.")

        teks = pertanyaan.lower()
        bagian = ["angka"]
        if "temu" in teks or "bukti" in teks or "masalah" in teks:
            bagian.append("temuan")
        if "memo" in teks:
            bagian.append("memo")
        if "ekstrak" in teks or "dokumen" in teks:
            bagian.append("ekstraksi")
        panggilan = [
            {
                "name": nama_bukti,
                "args": {"bagian": nama_bagian},
                "id": f"demo_bukti_{i}",
                "type": "tool_call",
            }
            for i, nama_bagian in enumerate(bagian, start=1)
        ]
        return AIMessage(content="", tool_calls=panggilan)

    def _rangkum(self, messages) -> str:
        hasil_tool = []
        for pesan in reversed(messages):
            if isinstance(pesan, HumanMessage):
                break
            if isinstance(pesan, ToolMessage):
                hasil_tool.append(pesan.content)
        hasil_tool.reverse()

        baris = ["Jawaban mode demo (model palsu, data dari kunci):"]
        for konten in hasil_tool:
            try:
                data = json.loads(konten)
            except (TypeError, json.JSONDecodeError):
                data = konten
            if isinstance(data, dict) and "rekomendasi" in data:
                baris.append(
                    f"- Angka: DSR {_persen(data.get('dsr'))}, LTV {_persen(data.get('ltv'))}, "
                    f"Rekomendasi {data.get('rekomendasi')}, Keputusan {data.get('keputusan')}."
                )
                aturan = data.get("aturan_dipakai") or []
                if aturan:
                    baris.append("- Aturan dipakai: " + "; ".join(aturan) + ".")
            elif isinstance(data, list):
                if not data:
                    baris.append("- Temuan: tidak ada.")
                for t in data:
                    if isinstance(t, dict):
                        baris.append(f"- Temuan {t.get('kode')}: {t.get('pesan')}")
            elif isinstance(data, dict):
                for kunci, nilai in data.items():
                    baris.append(f"- {kunci}: {nilai}")
            else:
                baris.append(f"- {str(data)[:800]}")
        return "\n".join(baris)


def _nama_tool(tool) -> str:
    if isinstance(tool, dict):
        return (tool.get("function") or {}).get("name") or tool.get("name") or ""
    return getattr(tool, "name", getattr(tool, "__name__", ""))


class _BoundAturan:
    def __init__(self, llm: "FakeAturanLLM", tools):
        self.llm = llm
        self.nama_tools = {_nama_tool(t) for t in tools}

    def invoke(self, messages, config=None):
        return self.llm._jawab(messages, self.nama_tools)


class FakeAturanLLM:
    """Meniru LLM Trustcall untuk mode demo: selalu mengusulkan aturan baru."""

    def __init__(self):
        self.dipanggil = 0

    def bind_tools(self, tools, tool_choice=None, **kwargs):
        return _BoundAturan(self, tools)

    def _jawab(self, messages, nama_tools: set[str]) -> AIMessage:
        self.dipanggil += 1
        isi = ""
        for pesan in reversed(messages):
            if isinstance(pesan, HumanMessage):
                isi = _teks(pesan.content).strip()
                break
        if not isi:
            isi = "Aturan baru dari mode demo."

        kandidat = sorted(nama for nama in nama_tools if "Aturan" in nama)
        if not kandidat:
            kandidat = sorted(nama_tools)
        if not kandidat:
            return AIMessage(content="Tidak ada tool aturan.")
        panggilan = {
            "name": kandidat[0],
            "args": {"content": isi},
            "id": "demo_aturan_1",
            "type": "tool_call",
        }
        return AIMessage(content="", tool_calls=[panggilan])


def muat_kunci(path) -> dict:
    from pathlib import Path

    return json.loads(Path(path).read_text(encoding="utf-8"))
