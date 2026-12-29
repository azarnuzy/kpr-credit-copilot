"""Ticket 09: generator deterministik, 30 berkas, dan evaluasi offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from bantu import DATA, KODE_TEMUAN, ROOT, muat_kunci


def _muat_eval():
    path = ROOT / "eval" / "evaluate.py"
    spec = importlib.util.spec_from_file_location("eval_evaluate", path)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_data_berisi_30_berkas_dan_kunci_lengkap():
    folder = sorted(p.name for p in (DATA / "berkas").iterdir() if p.is_dir())
    kunci = sorted(p.stem for p in (DATA / "kunci").glob("*.json"))

    assert len(folder) == 30
    assert folder == kunci
    ada_bersih = False
    for cid in folder:
        k = muat_kunci(cid)
        assert set(k["ekstraksi"]) == {
            "Formulir",
            "SlipGaji",
            "Mutasi",
            "RiwayatKredit",
            "Appraisal",
        }
        assert set(k["temuan"]) <= KODE_TEMUAN
        assert k["rekomendasi"] in {"layak", "tidak_layak", "perlu_data"}
        if not k["temuan"] and k["rekomendasi"] == "layak":
            ada_bersih = True
    assert ada_bersih


def test_generator_sama_untuk_seed_sama(tmp_path: Path):
    from generator.build import generate

    a = tmp_path / "a"
    b = tmp_path / "b"
    hasil_a = generate(seed=42, out_dir=a)
    hasil_b = generate(seed=42, out_dir=b)

    assert len(hasil_a) == 30
    assert [r["id"] for r in hasil_a] == [r["id"] for r in hasil_b]

    file_a = sorted(p.relative_to(a) for p in a.rglob("*") if p.is_file())
    file_b = sorted(p.relative_to(b) for p in b.rglob("*") if p.is_file())
    assert file_a == file_b
    for rel in file_a:
        assert (a / rel).read_bytes() == (b / rel).read_bytes(), str(rel)


def test_evaluasi_fake_offline_tanpa_api_key(monkeypatch):
    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    modul = _muat_eval()

    lap = modul.jalankan_fake(DATA)

    assert lap["jumlah_berkas"] == 30
    assert lap["temuan"]["tepat_semua"] == 30
    assert lap["rekomendasi_tepat"] == 30
    assert lap["temuan"]["alarm_palsu"]["total"] == 0
    for kode, d in lap["temuan"]["deteksi"].items():
        assert d["harapan"] > 0, kode
        assert d["rasio"] == 1.0, kode
        assert d["terlewat"] == 0, kode
    assert lap["ekstraksi"]["akurasi_field"] == 1.0
    assert lap["ekstraksi"]["akurasi_dokumen"] == 1.0
