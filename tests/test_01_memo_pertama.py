"""Ticket 01: formulir menjadi cicilan KPR, DSR, LTV, dan Memo Kredit."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path

from bantu import BERKAS, cicilan_anuitas, jalankan_graph, kode_temuan, muat_kunci

from kpr_copilot.config import Limits


def _tulis_formulir(tmp_path: Path, data: dict) -> tuple[Path, dict]:
    """Tulis formulir.json dan formulir.pdf.

    Ticket 01 membaca formulir.json saja. PDF disertakan supaya test yang
    sama tetap berlaku setelah ticket 02 membaca semua PDF.
    """
    folder = tmp_path / "berkas"
    folder.mkdir()
    (folder / "formulir.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    shutil.copy2(BERKAS / "kasus-01" / "formulir.pdf", folder / "formulir.pdf")
    kunci = copy.deepcopy(muat_kunci("kasus-01"))
    kunci["ekstraksi"] = {
        "Formulir": data,
        "SlipGaji": None,
        "Mutasi": None,
        "RiwayatKredit": None,
        "Appraisal": None,
    }
    return folder, kunci


def _formulir_bersih() -> dict:
    return {
        "nama": "Dewi Uji",
        "jumlah_pinjaman": 800_000_000,
        "tenor_bulan": 180,
        "harga_rumah": 1_000_000_000,
        "bunga_tahunan": 0.085,
        "gaji_bersih_dinyatakan": 25_000_000,
        "cicilan_lain_dinyatakan": 0,
    }


def test_alur_penuh_berkas_bersih_menghasilkan_memo_dan_layak():
    folder = BERKAS / "kasus-01"
    formulir = json.loads((folder / "formulir.json").read_text(encoding="utf-8"))
    ckpr = cicilan_anuitas(
        formulir["jumlah_pinjaman"], formulir["bunga_tahunan"], formulir["tenor_bulan"]
    )

    _, _, state = jalankan_graph(folder, case_id="kasus-01")

    assert state["mortgage_installment"] == ckpr
    assert state["dsr"] == round(
        (formulir["cicilan_lain_dinyatakan"] + ckpr) / formulir["gaji_bersih_dinyatakan"], 4
    )
    assert kode_temuan(state) == set()
    assert state["recommendation"] == "eligible"
    assert isinstance(state["memo"], str) and state["memo"].strip()
    assert state["decision"] is None
    assert state["correction_history"] == []


def test_ticket_01_hanya_membaca_formulir_json(tmp_path):
    """Folder hanya berisi formulir.json sudah cukup untuk angka inti."""
    formulir = _formulir_bersih()
    formulir["cicilan_lain_dinyatakan"] = 500_000
    folder, kunci = _tulis_formulir(tmp_path, formulir)
    ckpr = cicilan_anuitas(800_000_000, 0.085, 180)

    _, _, state = jalankan_graph(folder, kunci=kunci)

    assert state["extracted"]["application_form"]["name"] == formulir["nama"]
    assert state["mortgage_installment"] == ckpr
    assert state["dsr"] == round((500_000 + ckpr) / 25_000_000, 4)
    assert state["ltv"] is None


def test_formulir_dengan_nama_field_inggris_diterima(tmp_path):
    formulir = {
        "name": "Arya Pratama",
        "loan_amount": 400_000_000,
        "tenor_months": 240,
        "house_price": 500_000_000,
        "annual_rate": 0.085,
        "stated_net_salary": 15_000_000,
        "stated_other_installments": 1_000_000,
    }
    folder, kunci = _tulis_formulir(tmp_path, formulir)

    _, _, state = jalankan_graph(folder, kunci=kunci)

    assert state["mortgage_installment"] == 3_471_293
    assert state["dsr"] == 0.2981
    assert state["recommendation"] == "eligible"


def test_bunga_nol_memakai_pembagian_sederhana(tmp_path):
    formulir = _formulir_bersih()
    formulir["jumlah_pinjaman"] = 120_000_000
    formulir["tenor_bulan"] = 12
    formulir["bunga_tahunan"] = 0.0
    formulir["gaji_bersih_dinyatakan"] = 20_000_000
    folder, kunci = _tulis_formulir(tmp_path, formulir)

    _, _, state = jalankan_graph(folder, kunci=kunci)

    assert state["mortgage_installment"] == 10_000_000
    assert state["dsr"] == round((0 + 10_000_000) / 20_000_000, 4)


def test_formulir_hilang_menghasilkan_perlu_data(tmp_path):
    folder = tmp_path / "kosong"
    folder.mkdir()

    _, _, state = jalankan_graph(folder, case_id="kasus-01")

    assert not state["extracted"].get("application_form")
    assert state["dsr"] is None
    assert state["ltv"] is None
    assert state["recommendation"] == "needs_data"
    assert "MISSING_DOCUMENT" in kode_temuan(state)


def test_batas_dsr_dibaca_dari_context(tmp_path):
    formulir = _formulir_bersih()
    formulir["jumlah_pinjaman"] = 500_000_000
    formulir["tenor_bulan"] = 120
    formulir["harga_rumah"] = 600_000_000
    formulir["gaji_bersih_dinyatakan"] = 5_000_000
    folder, kunci = _tulis_formulir(tmp_path, formulir)

    _, _, ketat = jalankan_graph(folder, kunci=kunci)
    _, _, longgar = jalankan_graph(folder, kunci=kunci, batas=Limits(max_dsr=2.0))

    assert ketat["dsr"] is not None and ketat["dsr"] > 0.40
    assert ketat["recommendation"] == "not_eligible"
    assert longgar["dsr"] == ketat["dsr"]
    assert longgar["recommendation"] != "not_eligible"
