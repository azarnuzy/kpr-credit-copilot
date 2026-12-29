"""Bangun data/berkas dan data/kunci dari skenario."""

import json
import random
import shutil
from pathlib import Path

from .kunci import hitung_kunci
from .pdfs import (
    render_appraisal,
    render_formulir,
    render_mutasi,
    render_riwayat,
    render_slip,
)
from .scan import jadikan_scan
from .scenarios import build_cases

ROOT = Path(__file__).resolve().parent.parent

# kunci dokumen -> ( nama PDF, fungsi render )
DOKUMEN = {
    "formulir": ("formulir.pdf", render_formulir),
    "slip_gaji": ("slip_gaji.pdf", render_slip),
    "mutasi": ("mutasi.pdf", render_mutasi),
    "riwayat_kredit": ("riwayat_kredit.pdf", render_riwayat),
    "appraisal": ("appraisal.pdf", render_appraisal),
}


def _tulis_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def generate(seed: int = 42, out_dir: str | Path | None = None, scan: bool = False) -> list[dict]:
    """Tulis 30 berkas dan kuncinya. Hasil sama untuk seed yang sama.

    scan=True menulis PDF tiruan hasil scan. Folder default-nya data/scan.
    """
    default = ROOT / "data" / "scan" if scan else ROOT / "data"
    out = Path(out_dir) if out_dir is not None else default
    berkas_root = out / "berkas"
    kunci_root = out / "kunci"
    for folder in (berkas_root, kunci_root):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)

    hasil = []
    for case in build_cases(seed):
        cid = case["id"]
        folder = berkas_root / cid
        folder.mkdir(parents=True, exist_ok=True)
        missing = set(case["missing"])

        if "formulir" not in missing:
            _tulis_json(folder / "formulir.json", case["ekstraksi"]["Formulir"])
        for nama, (file_pdf, render) in DOKUMEN.items():
            if nama in missing:
                continue
            render(case, folder / file_pdf)
            if scan:
                jadikan_scan(folder / file_pdf, random.Random(f"{seed}:{cid}:{file_pdf}"))

        kunci = {"ekstraksi": case["ekstraksi"]}
        kunci.update(hitung_kunci(case["ekstraksi"]))
        _tulis_json(kunci_root / f"{cid}.json", kunci)
        hasil.append({
            "id": cid,
            "judul": case["judul"],
            "temuan": kunci["temuan"],
            "rekomendasi": kunci["rekomendasi"],
            "dsr": kunci["dsr"],
            "ltv": kunci["ltv"],
            "missing": case["missing"],
        })
    return hasil
