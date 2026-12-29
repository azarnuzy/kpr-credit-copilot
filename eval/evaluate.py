"""Evaluasi 30 Berkas Pengajuan sintetis.

Dua mode:
- ``--fake``: LLM tiruan dari ``data/kunci``. Tidak butuh API key dan tidak
  mengirim data ke LangSmith.
- tanpa ``--fake``: menjalankan evaluasi LangSmith dengan model OpenRouter.

Ukuran yang dilaporkan: deteksi per kode Temuan, alarm palsu, kecocokan
Rekomendasi, dan ketepatan ekstraksi per field serta per dokumen.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent

if importlib.util.find_spec("kpr_copilot") is None:
    sys.path.insert(0, str(ROOT / "src"))

KODE_TEMUAN = [
    "GAJI_TIDAK_COCOK",
    "SETORAN_TAK_WAJAR",
    "CICILAN_TERSEMBUNYI",
    "TUNGGAKAN",
    "AGUNAN_KURANG",
    "DOKUMEN_HILANG",
]

# key dokumen di state ekstraksi -> nama schema di data/kunci
DOKUMEN = {
    "formulir": "Formulir",
    "slip_gaji": "SlipGaji",
    "mutasi": "Mutasi",
    "riwayat_kredit": "RiwayatKredit",
    "appraisal": "Appraisal",
}


class _StructuredFake:
    def __init__(self, llm: "FakeLLM", schema):
        self.llm = llm
        self.schema = schema

    def invoke(self, messages):
        data = self.llm.kunci["ekstraksi"].get(self.schema.__name__)
        if data is None:
            raise RuntimeError(f"LLM tiruan diminta untuk dokumen yang tidak ada: {self.schema.__name__}")
        return self.schema.model_validate(data)


class FakeLLM:
    """Mengembalikan ekstraksi dari kunci jawaban, tanpa panggilan jaringan."""

    def __init__(self, kunci: dict):
        self.kunci = kunci

    def with_structured_output(self, schema):
        return _StructuredFake(self, schema)

    def invoke(self, messages):
        from langchain_core.messages import AIMessage

        return AIMessage(content="Memo Kredit uji. Angka dan Temuan berasal dari kode.")


def _bersihkan(nilai: Any) -> Any:
    if hasattr(nilai, "model_dump"):
        return nilai.model_dump()
    if isinstance(nilai, dict):
        return {str(k): _bersihkan(v) for k, v in nilai.items()}
    if isinstance(nilai, (list, tuple)):
        return [_bersihkan(v) for v in nilai]
    return nilai


def muat_kasus(data_dir: Path) -> list[dict]:
    berkas_root = data_dir / "berkas"
    kunci_root = data_dir / "kunci"
    hasil = []
    for folder in sorted(p for p in berkas_root.iterdir() if p.is_dir()):
        kunci_path = kunci_root / f"{folder.name}.json"
        if not kunci_path.exists():
            continue
        kunci = json.loads(kunci_path.read_text(encoding="utf-8"))
        hasil.append({"id": folder.name, "folder": folder, "kunci": kunci})
    return hasil


def ringkas(state: dict) -> dict:
    """Ambil hanya field hasil yang dinilai dari state graph."""
    ekstraksi = state.get("ekstraksi") or {}
    return {
        "temuan": sorted({t["kode"] for t in (state.get("temuan") or [])}),
        "rekomendasi": state.get("rekomendasi"),
        "dsr": state.get("dsr"),
        "ltv": state.get("ltv"),
        "ekstraksi": {
            nama: _bersihkan(ekstraksi.get(key))
            for key, nama in DOKUMEN.items()
        },
    }


def _jalankan_graph(folder: Path, kunci: dict | None, llm: Any) -> dict:
    from langgraph.checkpoint.memory import InMemorySaver

    from kpr_copilot.context import Context
    from kpr_copilot.graph import build_graph

    graph = build_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": f"eval-{folder.name}-{uuid.uuid4()}"}}
    if llm is None and kunci is not None:
        llm = FakeLLM(kunci)
    graph.invoke(
        {"folder_berkas": str(folder)},
        config,
        context=Context(llm=llm),
    )
    return ringkas(graph.get_state(config).values)


def akurasi_ekstraksi(prediksi: dict | None, acuan: dict | None) -> dict:
    """Hitung kecocokan field dan dokumen utuh terhadap kunci jawaban."""
    prediksi = prediksi or {}
    acuan = acuan or {}
    field_akurat = 0
    field_total = 0
    dokumen_akurat = 0
    dokumen_total = 0
    per_dokumen: dict[str, dict] = {}

    for nama in DOKUMEN.values():
        harapan = acuan.get(nama)
        dapat = prediksi.get(nama)
        dokumen_total += 1
        if harapan is None:
            dokumen_ok = not dapat
            field_total += 1
            field_akurat += 1 if dokumen_ok else 0
        else:
            dokumen_ok = isinstance(dapat, dict) and dapat == harapan
            for key, nilai in harapan.items():
                field_total += 1
                if isinstance(dapat, dict) and dapat.get(key) == nilai:
                    field_akurat += 1
        if dokumen_ok:
            dokumen_akurat += 1
        per_dokumen[nama] = {"akurat": 1 if dokumen_ok else 0, "total": 1}

    return {
        "field_akurat": field_akurat,
        "field_total": field_total,
        "dokumen_akurat": dokumen_akurat,
        "dokumen_total": dokumen_total,
        "per_dokumen": per_dokumen,
    }


def laporan(baris: list[dict]) -> dict:
    """Gabungkan hasil per berkas menjadi laporan agregat."""
    jumlah = len(baris)
    deteksi = {
        kode: {"harapan": 0, "terdeteksi": 0, "terlewat": 0, "rasio": None}
        for kode in KODE_TEMUAN
    }
    alarm_palsu_per_kode = {kode: 0 for kode in KODE_TEMUAN}
    alarm_palsu_total = 0
    alarm_palsu_berkas = 0
    temuan_tepat = 0
    rekomendasi_tepat = 0

    field_akurat = field_total = 0
    dokumen_akurat = dokumen_total = 0
    per_dokumen = {
        nama: {"akurat": 0, "total": 0} for nama in DOKUMEN.values()
    }

    for b in baris:
        ref = b["ref"]
        pred = b["pred"] or {}
        harapan = set(ref.get("temuan") or [])
        dapat = set(pred.get("temuan") or [])

        for kode in harapan:
            deteksi[kode]["harapan"] += 1
            if kode in dapat:
                deteksi[kode]["terdeteksi"] += 1
            else:
                deteksi[kode]["terlewat"] += 1
        palsu = sorted(dapat - harapan)
        if palsu:
            alarm_palsu_berkas += 1
            alarm_palsu_total += len(palsu)
            for kode in palsu:
                alarm_palsu_per_kode[kode] = alarm_palsu_per_kode.get(kode, 0) + 1
        if harapan == dapat:
            temuan_tepat += 1
        if pred.get("rekomendasi") == ref.get("rekomendasi"):
            rekomendasi_tepat += 1

        ex = akurasi_ekstraksi(pred.get("ekstraksi"), ref.get("ekstraksi"))
        field_akurat += ex["field_akurat"]
        field_total += ex["field_total"]
        dokumen_akurat += ex["dokumen_akurat"]
        dokumen_total += ex["dokumen_total"]
        for nama, nilai in ex["per_dokumen"].items():
            per_dokumen[nama]["akurat"] += nilai["akurat"]
            per_dokumen[nama]["total"] += nilai["total"]

    for kode, d in deteksi.items():
        d["rasio"] = d["terdeteksi"] / d["harapan"] if d["harapan"] else None

    return {
        "jumlah_berkas": jumlah,
        "temuan": {
            "tepat_semua": temuan_tepat,
            "deteksi": deteksi,
            "alarm_palsu": {
                "total": alarm_palsu_total,
                "berkas": alarm_palsu_berkas,
                "per_kode": alarm_palsu_per_kode,
            },
        },
        "rekomendasi_tepat": rekomendasi_tepat,
        "ekstraksi": {
            "field_akurat": field_akurat,
            "field_total": field_total,
            "akurasi_field": field_akurat / field_total if field_total else None,
            "dokumen_akurat": dokumen_akurat,
            "dokumen_total": dokumen_total,
            "akurasi_dokumen": dokumen_akurat / dokumen_total if dokumen_total else None,
            "per_dokumen": per_dokumen,
        },
    }


def cetak_laporan(lap: dict) -> None:
    n = lap["jumlah_berkas"]
    print(f"Laporan evaluasi KPR Copilot ({n} Berkas Pengajuan)")
    print()
    print("Deteksi per kode Temuan:")
    for kode, d in lap["temuan"]["deteksi"].items():
        rasio = "-" if d["rasio"] is None else f"{d['rasio']:.1%}"
        print(
            f"  {kode:<20} {d['terdeteksi']:>3}/{d['harapan']:<3} "
            f"terdeteksi, {d['terlewat']:>2} terlewat, rasio {rasio}"
        )
    palsu = lap["temuan"]["alarm_palsu"]
    print()
    print(
        f"Alarm palsu: {palsu['total']} Temuan pada {palsu['berkas']} dari {n} berkas"
    )
    rinci_palsu = {k: v for k, v in palsu["per_kode"].items() if v}
    if rinci_palsu:
        print("  per kode: " + ", ".join(f"{k}={v}" for k, v in rinci_palsu.items()))
    print(f"Temuan tepat semua: {lap['temuan']['tepat_semua']}/{n}")
    print(f"Rekomendasi tepat: {lap['rekomendasi_tepat']}/{n}")
    print()
    ek = lap["ekstraksi"]
    print("Ketepatan ekstraksi:")
    print(
        f"  field: {ek['field_akurat']}/{ek['field_total']} "
        f"({(ek['akurasi_field'] or 0):.1%})"
    )
    print(
        f"  dokumen utuh: {ek['dokumen_akurat']}/{ek['dokumen_total']} "
        f"({(ek['akurasi_dokumen'] or 0):.1%})"
    )
    for nama, d in ek["per_dokumen"].items():
        print(f"  {nama:<15} {d['akurat']}/{d['total']}")


def jalankan_fake(data_dir: Path) -> dict:
    """Evaluasi offline dengan LLM tiruan. Tidak butuh API key."""
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    baris = []
    for kasus in muat_kasus(data_dir):
        pred = _jalankan_graph(kasus["folder"], kasus["kunci"], llm=None)
        baris.append({"id": kasus["id"], "pred": pred, "ref": kasus["kunci"]})
    return laporan(baris)


def buat_evaluator():
    """Evaluator LangSmith per contoh."""

    def evaluator(run, example):
        pred = run.outputs or {}
        ref = example.outputs or {}
        harapan = set(ref.get("temuan") or [])
        dapat = set(pred.get("temuan") or [])
        hasil = []
        for kode in sorted(harapan):
            hasil.append(
                {
                    "key": f"deteksi_{kode}",
                    "score": 1.0 if kode in dapat else 0.0,
                }
            )
        hasil.append(
            {"key": "alarm_palsu", "score": float(len(dapat - harapan))}
        )
        hasil.append(
            {
                "key": "temuan_tepat",
                "score": 1.0 if harapan == dapat else 0.0,
            }
        )
        hasil.append(
            {
                "key": "rekomendasi_tepat",
                "score": 1.0
                if pred.get("rekomendasi") == ref.get("rekomendasi")
                else 0.0,
            }
        )
        ex = akurasi_ekstraksi(pred.get("ekstraksi"), ref.get("ekstraksi"))
        hasil.append(
            {
                "key": "ekstraksi_field",
                "score": ex["field_akurat"] / ex["field_total"]
                if ex["field_total"]
                else 0.0,
            }
        )
        hasil.append(
            {
                "key": "ekstraksi_dokumen",
                "score": ex["dokumen_akurat"] / ex["dokumen_total"]
                if ex["dokumen_total"]
                else 0.0,
            }
        )
        return hasil

    return evaluator


def jalankan_langsmith(data_dir: Path, dataset_name: str) -> dict:
    """Jalankan graph dengan model OpenRouter di LangSmith."""
    if not os.environ.get("LANGSMITH_API_KEY"):
        raise SystemExit(
            "LANGSMITH_API_KEY belum diatur. Pakai --fake untuk evaluasi offline, "
            "atau atur LANGSMITH_API_KEY dan OPENROUTER_API_KEY."
        )

    from langsmith import Client, evaluate

    kasus = muat_kasus(data_dir)
    if not kasus:
        raise SystemExit(f"Tidak ada berkas di {data_dir}")

    client = Client()
    if not client.has_dataset(dataset_name=dataset_name):
        client.create_dataset(
            dataset_name=dataset_name,
            description="30 Berkas Pengajuan KPR sintetis dengan kunci jawaban.",
        )

    namespace = uuid.UUID("6f6a5c8e-4e8a-4f6b-9a4e-2f2f5d4c8b11")
    contoh = []
    peta_folder = {}
    for k in kasus:
        peta_folder[k["id"]] = k["folder"]
        contoh.append(
            {
                "id": str(uuid.uuid5(namespace, f"{dataset_name}/{k['id']}")),
                "inputs": {"id": k["id"]},
                "outputs": k["kunci"],
            }
        )
    client.create_examples(dataset_name=dataset_name, examples=contoh)

    def target(inputs: dict) -> dict:
        cid = inputs["id"]
        folder = peta_folder[cid]
        return _jalankan_graph(folder, kunci=None, llm=None)

    hasil = evaluate(
        target,
        data=dataset_name,
        evaluators=[buat_evaluator()],
        experiment_prefix="kpr-eval",
        client=client,
    )

    baris = []
    for row in hasil:
        run = row["run"]
        example = row["example"]
        baris.append(
            {
                "id": example.inputs.get("id"),
                "pred": run.outputs or {},
                "ref": example.outputs or {},
            }
        )

    print(f"Eksperimen LangSmith: {hasil.experiment_name}")
    if getattr(hasil, "url", None):
        print(f"URL: {hasil.url}")
    print()
    return laporan(baris)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Evaluasi KPR Copilot pada 30 Berkas Pengajuan sintetis."
    )
    parser.add_argument(
        "--fake",
        action="store_true",
        help="Pakai LLM tiruan dari data/kunci. Tidak butuh API key.",
    )
    parser.add_argument(
        "--data",
        default=str(ROOT / "data"),
        help="Folder data (berisi berkas/ dan kunci/). Default: data/.",
    )
    parser.add_argument(
        "--dataset",
        default="kpr-copilot-eval-30",
        help="Nama dataset LangSmith (mode tanpa --fake).",
    )
    args = parser.parse_args(argv)
    data_dir = Path(args.data)

    if args.fake:
        lap = jalankan_fake(data_dir)
    else:
        lap = jalankan_langsmith(data_dir, args.dataset)

    cetak_laporan(lap)


if __name__ == "__main__":
    main()
