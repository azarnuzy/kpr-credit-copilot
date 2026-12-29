# 04: Kredit, agunan, dan Rekomendasi

## Tujuan

Di ticket 04, semua jenis Temuan sudah lengkap. Tiga subgraph berjalan paralel: `income`, `credit_history`, dan `collateral`. Cicilan yang hanya terlihat di mutasi masuk ke DSR. Kode menentukan Rekomendasi, bukan LLM. Berkas yang tidak lengkap diarahkan ke `needs_data`.

Yang kamu buat di ticket ini:

- Subgraph `credit_history` untuk `existing_installments`, `max_collectibility`, `HIDDEN_INSTALLMENT`, dan `ARREARS`.
- Subgraph `collateral` untuk `INSUFFICIENT_COLLATERAL`.
- Fungsi aturan baru di `domain/credit_history.py` dan `domain/collateral.py`.
- Tiga subgraph paralel dengan reducer di `graph.py`.
- Rekomendasi final: `eligible`, `needs_data`, atau `not_eligible`.

## Konsep dari academy

Buka notebook ini:

- `module-4/parallelization.ipynb`: fan-out dan fan-in. Dua atau lebih node berjalan di super-step yang sama. Node pengumpul menunggu semua node paralel selesai.
- `module-4/sub-graph.ipynb`: subgraph dengan schema dan output sendiri. Dua subgraph boleh mengembalikan key yang sama. Parent graph butuh reducer untuk key itu.
- `module-4/map-reduce.ipynb`: pemakaian `Send` dan reducer. `Send` dipakai untuk lima worker dokumen, reducer menggabungkan hasilnya.
- `module-2/state-reducers.ipynb`: `Annotated[list, operator.add]` menyambung list. Tanpa reducer, dua node paralel yang menulis `findings` menimbulkan `InvalidUpdateError`.

Istilah baru:

- Paralel: beberapa node berjalan di super-step yang sama. Urutan selesai tidak dijamin. Graph menunggu semua node di super-step itu selesai sebelum lanjut.
- Kolektibilitas: kelas kelancaran bayar dari 1 sampai 5. Nilai 1 berarti lancar. Nilai 2 atau lebih berarti ada tunggakan.
- Cicilan tersembunyi: cicilan yang muncul sebagai debit di mutasi, tetapi tidak ada fasilitas aktif yang cocok di Riwayat Kredit.

## Aturan yang ditambahkan

Aturan ini melengkapi ticket 03. Semua angka batas datang dari `Limits`.

1. Cicilan di mutasi adalah transaksi `debit` dengan keterangan berisi `"ANGSURAN"` atau `"CICILAN"`.
2. Transaksi cicilan yang sama berulang tiap bulan dihitung satu kali per pasangan `(description, amount)`. Tiga debit Rp1.500.000 dengan keterangan sama adalah satu cicilan bulanan, bukan tiga.
3. Cicilan di mutasi disebut tersembunyi jika tidak ada fasilitas `active` di Riwayat Kredit dengan `monthly_installment` dalam selisih 1%. Contohnya fasilitas Rp1.000.000 cocok dengan debit Rp1.010.000, tetapi tidak cocok dengan debit Rp1.500.000.
4. `existing_installments` = jumlah `monthly_installment` semua fasilitas `active` + jumlah cicilan tersembunyi per bulan. Jika Riwayat Kredit tidak ada atau tidak terbaca, `existing_installments` = `stated_other_installments` di formulir.
5. `ARREARS` muncul untuk setiap fasilitas dengan `collectibility` 2 atau lebih.
6. `HIDDEN_INSTALLMENT` muncul untuk setiap cicilan tersembunyi di mutasi.
7. `INSUFFICIENT_COLLATERAL` muncul jika `house_price` lebih dari `1 + collateral_gap` kali `market_value` appraisal. Batas bawaan 0.10, artinya 10% di atas nilai appraisal.
8. DSR = `(existing_installments + mortgage_installment) / income`. LTV = `loan_amount / market_value`. Keduanya dibulatkan 4 angka.
9. Rekomendasi `not_eligible` jika DSR melewati `max_dsr`, atau LTV melewati `max_ltv`, atau ada `collectibility` 3 atau lebih. Jika tidak, Rekomendasi `needs_data` jika ada Temuan apa pun. Selain itu `eligible`.
10. Tanpa formulir, DSR bernilai `None` dan Rekomendasi selalu `needs_data`.

## Langkah 1: aturan kredit dan agunan di `domain/`

Buat dua file baru: `src/kpr_copilot/domain/credit_history.py` dan `src/kpr_copilot/domain/collateral.py`. Kode pendapatan di `domain/income.py` tidak berubah.

**File: `src/kpr_copilot/domain/credit_history.py`**

```python
"""Credit history rules: existing installments, collectibility, and findings."""

from ..schemas import ApplicationForm, BankStatement, CreditHistory, Facility, Finding, Transaction
from .extraction import parse_model


def installment_transactions(statement: BankStatement) -> list[Transaction]:
    result = {}
    for transaction in statement.transactions:
        description = transaction.description.upper()
        if transaction.type == "debit" and (
            "ANGSURAN" in description or "CICILAN" in description
        ):
            key = (description.strip(), transaction.amount)
            if key not in result:
                result[key] = transaction
    return list(result.values())


def active_facilities(history: CreditHistory) -> list[Facility]:
    return [facility for facility in history.facilities if facility.status == "active"]


def hidden_installments(
    statement: BankStatement, history: CreditHistory
) -> list[Transaction]:
    active = active_facilities(history)
    result = []
    for transaction in installment_transactions(statement):
        matched = any(
            facility.monthly_installment > 0
            and abs(facility.monthly_installment - transaction.amount)
            <= 0.01 * facility.monthly_installment
            for facility in active
        )
        if not matched:
            result.append(transaction)
    return result


def existing_installments(extracted: dict) -> int:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    history = parse_model(extracted, "credit_history", CreditHistory)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    if history is None:
        return application_form.stated_other_installments if application_form else 0
    total = sum(facility.monthly_installment for facility in active_facilities(history))
    if statement is not None:
        total += sum(
            transaction.amount for transaction in hidden_installments(statement, history)
        )
    return total


def max_collectibility(extracted: dict) -> int:
    history = parse_model(extracted, "credit_history", CreditHistory)
    if history is None or not history.facilities:
        return 0
    return max(facility.collectibility for facility in history.facilities)


def credit_history_findings(extracted: dict) -> list[dict]:
    history = parse_model(extracted, "credit_history", CreditHistory)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    findings = []

    if history is not None:
        for facility in history.facilities:
            if facility.collectibility >= 2:
                findings.append(
                    Finding(
                        code="ARREARS",
                        message=f"Fasilitas {facility.lender} memiliki kolektibilitas {facility.collectibility}.",
                        evidence=[
                            f"{facility.lender}: kolektibilitas {facility.collectibility}, "
                            f"cicilan Rp{facility.monthly_installment:,}, status {facility.status}"
                        ],
                        document="credit_history",
                    ).model_dump()
                )

    if history is not None and statement is not None:
        for transaction in hidden_installments(statement, history):
            findings.append(
                Finding(
                    code="HIDDEN_INSTALLMENT",
                    message=(
                        f"Cicilan pada {transaction.date} ({transaction.description}) sebesar Rp{transaction.amount:,} "
                        "tidak ada di Riwayat Kredit."
                    ),
                    evidence=[
                        f"{transaction.date} {transaction.description}: Rp{transaction.amount:,}"
                    ],
                    document="bank_statement",
                ).model_dump()
            )

    return findings
```

**File: `src/kpr_copilot/domain/collateral.py`**

```python
"""Collateral rules: house price compared with appraised value."""

from ..config import Limits
from ..schemas import Appraisal, ApplicationForm, Finding
from .extraction import parse_model


def collateral_findings(extracted: dict, limits: Limits) -> list[dict]:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    appraisal = parse_model(extracted, "appraisal", Appraisal)
    if application_form is None or appraisal is None or appraisal.market_value <= 0:
        return []
    if application_form.house_price > appraisal.market_value * (1 + limits.collateral_gap):
        return [
            Finding(
                code="INSUFFICIENT_COLLATERAL",
                message=(
                    f"Harga rumah Rp{application_form.house_price:,} lebih dari "
                    f"{limits.collateral_gap:.0%} di atas nilai appraisal "
                    f"Rp{appraisal.market_value:,}."
                ),
                evidence=[
                    f"harga rumah: Rp{application_form.house_price:,}",
                    f"nilai pasar appraisal: Rp{appraisal.market_value:,}",
                ],
                document="appraisal",
            ).model_dump()
        ]
    return []
```

Penjelasan bagian kredit dan agunan:

- `installment_transactions` mengambil debit dengan kata `ANGSURAN` atau `CICILAN`. Dictionary `result` membuang transaksi berulang dengan keterangan dan nominal yang sama. Transaksi pertama dipakai sebagai bukti.
- `active_facilities` hanya memilih fasilitas berstatus `"active"`. Fasilitas `"closed"` tidak menambah cicilan lama.
- `hidden_installments` membandingkan setiap cicilan mutasi dengan semua fasilitas aktif. Batas cocok adalah 1% dari cicilan fasilitas. Jika tidak ada yang cocok, cicilan itu tersembunyi.
- `existing_installments` menjumlahkan cicilan fasilitas aktif dan cicilan tersembunyi. Jika Riwayat Kredit tidak ada, fungsi memakai `stated_other_installments` dari formulir.
- `max_collectibility` mengambil nilai tertinggi dari semua fasilitas. Nilai 0 dipakai jika tidak ada data.
- `collateral_findings` hanya membuat Temuan jika harga rumah lebih dari 10% di atas nilai appraisal. Jika appraisal tidak ada, fungsi mengembalikan list kosong karena dokumen hilang sudah ditangani `check_documents`.

## Langkah 2: schema subgraph di `state.py`

Ganti isi `src/kpr_copilot/state.py` dengan kode ini. Ada empat schema baru untuk dua subgraph.

**File: `src/kpr_copilot/state.py`**

```python
"""Graph state schemas and reducers."""

import operator
from typing import Annotated, TypedDict


def merge_dicts(left: dict, right: dict) -> dict:
    return {**(left or {}), **(right or {})}


class State(TypedDict, total=False):
    application_dir: str
    extracted: Annotated[dict, merge_dicts]
    income: int | None
    mortgage_installment: int | None
    existing_installments: int
    max_collectibility: int
    dsr: float | None
    ltv: float | None
    findings: Annotated[list, operator.add]
    recommendation: str
    memo: str
    decision: dict | None
    correction_history: list
    applied_rules: list[str]


class WorkerState(TypedDict):
    application_dir: str
    document: str


class IncomeState(TypedDict):
    extracted: dict
    income: int | None
    findings: list


class IncomeOutput(TypedDict):
    income: int | None
    findings: list


class CreditHistoryState(TypedDict):
    extracted: dict
    existing_installments: int
    max_collectibility: int
    findings: list


class CreditHistoryOutput(TypedDict):
    existing_installments: int
    max_collectibility: int
    findings: list


class CollateralState(TypedDict):
    extracted: dict
    findings: list


class CollateralOutput(TypedDict):
    findings: list
```

## Langkah 3: subgraph `credit_history.py`

Buat file baru `src/kpr_copilot/subgraphs/credit_history.py`.

**File: `src/kpr_copilot/subgraphs/credit_history.py`**

```python
"""Credit history subgraph: existing installments, collectibility, and findings."""

from langgraph.graph import END, START, StateGraph

from ..domain.credit_history import (
    credit_history_findings,
    existing_installments,
    max_collectibility,
)
from ..state import CreditHistoryOutput, CreditHistoryState


def compute_installments(state: CreditHistoryState) -> dict:
    return {
        "existing_installments": existing_installments(state["extracted"]),
        "max_collectibility": max_collectibility(state["extracted"]),
    }


def find_credit_findings(state: CreditHistoryState) -> dict:
    return {"findings": credit_history_findings(state["extracted"])}


def build_credit_history_graph():
    builder = StateGraph(
        CreditHistoryState,
        output_schema=CreditHistoryOutput,
    )
    builder.add_node("compute_installments", compute_installments)
    builder.add_node("find_credit_findings", find_credit_findings)
    builder.add_edge(START, "compute_installments")
    builder.add_edge("compute_installments", "find_credit_findings")
    builder.add_edge("find_credit_findings", END)
    return builder.compile()


credit_history_graph = build_credit_history_graph()
```

Subgraph ini tidak memakai LLM dan tidak memakai `Limits`, jadi tidak perlu `context_schema`. Output schema mengirim `existing_installments`, `max_collectibility`, dan `findings` ke parent. `extracted` hanya key input, tidak ikut keluar.

## Langkah 4: subgraph `collateral.py`

Buat file baru `src/kpr_copilot/subgraphs/collateral.py`.

**File: `src/kpr_copilot/subgraphs/collateral.py`**

```python
"""Collateral subgraph: house price compared with appraised value."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from ..context import Context
from ..domain.collateral import collateral_findings
from ..state import CollateralOutput, CollateralState


def find_collateral_findings(
    state: CollateralState, runtime: Runtime[Context]
) -> dict:
    findings = collateral_findings(state["extracted"], runtime.context.limits)
    return {"findings": findings}


def build_collateral_graph():
    builder = StateGraph(
        CollateralState,
        output_schema=CollateralOutput,
        context_schema=Context,
    )
    builder.add_node("find_collateral_findings", find_collateral_findings)
    builder.add_edge(START, "find_collateral_findings")
    builder.add_edge("find_collateral_findings", END)
    return builder.compile()


collateral_graph = build_collateral_graph()
```

Subgraph ini memakai `Limits` lewat Context. Batas `collateral_gap` bisa diganti tanpa mengubah graph. Output schema hanya mengirim `findings` ke parent.

## Langkah 5: `calculate` di `nodes/assessment.py`

Ganti isi `src/kpr_copilot/nodes/assessment.py` dengan kode ini. Perubahan dari ticket 03: `calculate` memakai `parse_model`, membaca `existing_installments` dari state, dan tidak lagi mengembalikan `existing_installments`.

**File: `src/kpr_copilot/nodes/assessment.py`**

```python
"""Assessment nodes: calculate DSR/LTV and determine recommendation."""

from langgraph.runtime import Runtime

from ..context import Context
from ..domain.extraction import parse_model
from ..domain.formulas import annuity_installment, compute_dsr, compute_ltv
from ..schemas import Appraisal, ApplicationForm
from ..state import State


def calculate(state: State) -> dict:
    extracted = state.get("extracted", {})
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    if application_form is None:
        return {"mortgage_installment": None, "dsr": None, "ltv": None}
    mortgage_installment = annuity_installment(
        application_form.loan_amount,
        application_form.annual_rate,
        application_form.tenor_months,
    )
    appraisal = parse_model(extracted, "appraisal", Appraisal)
    market_value = appraisal.market_value if appraisal else None
    ltv = compute_ltv(application_form.loan_amount, market_value)
    dsr = compute_dsr(
        state.get("existing_installments", 0),
        mortgage_installment,
        state.get("income"),
    )
    return {"mortgage_installment": mortgage_installment, "dsr": dsr, "ltv": ltv}


def determine_recommendation(state: State, runtime: Runtime[Context]) -> dict:
    if not state.get("extracted", {}).get("application_form"):
        return {"recommendation": "needs_data"}
    limits = runtime.context.limits
    dsr = state.get("dsr")
    ltv = state.get("ltv")
    max_collectibility = state.get("max_collectibility", 0)
    if (
        (dsr is not None and dsr > limits.max_dsr)
        or (ltv is not None and ltv > limits.max_ltv)
        or max_collectibility >= 3
    ):
        return {"recommendation": "not_eligible"}
    if state.get("findings"):
        return {"recommendation": "needs_data"}
    return {"recommendation": "eligible"}
```

## Langkah 6: graph final di `graph.py`

Ganti isi `src/kpr_copilot/graph.py` dengan kode ini. Graph sekarang punya tiga node subgraph yang berjalan paralel setelah `check_documents`.

**File: `src/kpr_copilot/graph.py`**

```python
"""KPR Copilot graph. Ticket 04: three parallel subgraphs and recommendation."""

from langgraph.graph import END, START, StateGraph

from .context import Context
from .nodes.assessment import calculate, determine_recommendation
from .nodes.documents import check_documents, prepare, read_document, send_workers
from .nodes.memo import write_memo
from .state import State
from .subgraphs.collateral import collateral_graph
from .subgraphs.credit_history import credit_history_graph
from .subgraphs.income import income_graph


def build_graph(checkpointer=None, store=None):
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("prepare", prepare)
    builder.add_node("read_document", read_document)
    builder.add_node("check_documents", check_documents)
    builder.add_node("income", income_graph)
    builder.add_node("credit_history", credit_history_graph)
    builder.add_node("collateral", collateral_graph)
    builder.add_node("calculate", calculate)
    builder.add_node("determine_recommendation", determine_recommendation)
    builder.add_node("write_memo", write_memo)

    builder.add_edge(START, "prepare")
    builder.add_conditional_edges("prepare", send_workers, ["read_document"])
    builder.add_edge("read_document", "check_documents")
    builder.add_edge("check_documents", "income")
    builder.add_edge("check_documents", "credit_history")
    builder.add_edge("check_documents", "collateral")
    builder.add_edge("income", "calculate")
    builder.add_edge("credit_history", "calculate")
    builder.add_edge("collateral", "calculate")
    builder.add_edge("calculate", "determine_recommendation")
    builder.add_edge("determine_recommendation", "write_memo")
    builder.add_edge("write_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()
```

Alur graph final:

```text
START -> prepare -> (5 worker read_document) -> check_documents
                                                     |
                                   +-----------------+-----------------+
                                   |                 |                 |
                                income      credit_history       collateral
                                   |                 |                 |
                                   +-----------------+-----------------+
                                                     |
                                                 calculate
                                                     |
                                         determine_recommendation
                                                     |
                                                write_memo
                                                     |
                                                    END
```

Hal yang harus dipahami:

1. Setelah `check_documents`, tiga edge keluar. Tiga subgraph berjalan di super-step yang sama.
2. Ketiganya mengembalikan `findings` ke parent. Parent memakai reducer `operator.add`, jadi Temuan dari ketiga subgraph dan Temuan `MISSING_DOCUMENT` digabung menjadi satu list.
3. `calculate` menunggu ketiga subgraph selesai. Node ini membaca `existing_installments`, `income`, dan `extracted`.
4. `determine_recommendation` hanya melihat angka dan Temuan. Tidak ada pemanggilan LLM di sini. LLM hanya menulis memo di `write_memo`.
5. `decision` tetap `None`, `correction_history` tetap list kosong, dan `applied_rules` tetap list kosong. Tiga key ini dipakai di ticket berikutnya.

## Jalankan dan periksa ticket 04

Test otomatis di `tests/` belum diperbarui ke nama bahasa Inggris yang baru. Periksa hasil graph secara manual lewat LangGraph Studio dengan `application_dir` menunjuk folder `data/berkas/kasus-NN`.

### Kasus yang dijalankan

Kamu tidak perlu menjalankan 30 berkas. Untuk ticket 04, jalankan lima berkas ini. Tiap berkas menguji satu aturan baru.

| `application_dir` | Yang diuji | `existing_installments` | `dsr` (kira-kira) | `ltv` | Kode di `findings` | `recommendation` |
| --- | --- | --- | --- | --- | --- | --- |
| `data/berkas/kasus-01` | Berkas bersih | `0` | `0.3151` | `0.8` | kosong | `eligible` |
| `data/berkas/kasus-08` | Cicilan tersembunyi | `4000000` | `0.3622` | `0.8` | `HIDDEN_INSTALLMENT` | `needs_data` |
| `data/berkas/kasus-09` | Kolektibilitas 2 | `1500000` | `0.3751` | `0.8` | `ARREARS` | `needs_data` |
| `data/berkas/kasus-10` | Agunan kurang | `0` | `0.2836` | `0.8` | `INSUFFICIENT_COLLATERAL` | `needs_data` |
| `data/berkas/kasus-16` | DSR di atas batas | `0` | `0.4431` | `0.8` | kosong | `not_eligible` |

Yang perlu diperhatikan:

- `kasus-08`: `existing_installments` adalah cicilan fasilitas aktif Rp2.500.000 ditambah cicilan tersembunyi Rp1.500.000. Cicilan tersembunyi dihitung satu kali walaupun muncul di tiga bulan.
- `kasus-10`: harga rumah Rp1.100.000.000 lebih dari 10% di atas appraisal Rp900.000.000. `ltv` tetap dihitung dari jumlah pinjaman dibagi nilai appraisal.
- Teks `memo` bebas karena ditulis LLM.

Berkas berikut opsional:

| `application_dir` | Yang diuji | Hasil |
| --- | --- | --- |
| `data/berkas/kasus-18` | Kolektibilitas 3 | `ARREARS`, `not_eligible` |
| `data/berkas/kasus-17` | LTV di atas batas | `ltv` `0.9444`, `not_eligible` |
| `data/berkas/kasus-13` | Riwayat Kredit hilang | `existing_installments` `1000000` dari formulir, `MISSING_DOCUMENT` |
| `data/berkas/kasus-14` | Appraisal hilang | `ltv` `None`, `MISSING_DOCUMENT` |

## Kesalahan umum

- `InvalidUpdateError: At key 'findings': Can receive only one value per step`: key `findings` di parent tidak memakai `Annotated[list, operator.add]`. Tiga subgraph menulis key yang sama di super-step yang sama.
- Temuan dari satu subgraph hilang: subgraph mengembalikan list baru dan parent tidak memakai reducer. Periksa `State.findings`.
- `existing_installments` tiga kali lipat: debit cicilan yang sama di tiga bulan dijumlahkan tanpa deduplikasi. Pakai `installment_transactions` yang membuang pasangan `(description, amount)` yang sama.
- Cicilan yang cocok dianggap tersembunyi: perbandingan nominal salah. Cocok berarti selisih absolut kurang dari atau sama dengan 1% dari `monthly_installment` fasilitas aktif.
- Fasilitas `closed` ikut dijumlahkan: saring dengan `status == "active"` untuk cicilan lama. Kolektibilitas tetap dibaca dari semua fasilitas yang ada.
- Riwayat Kredit hilang membuat `existing_installments` nol: aturan kontrak meminta fallback ke `stated_other_installments` di formulir. Periksa cabang `if history is None` di `existing_installments`.
- LTV error saat appraisal hilang: jangan membagi dengan `None`. `compute_ltv` mengembalikan `None` jika nilai pasar kosong.
- Rekomendasi salah urutan: periksa `not_eligible` lebih dulu, lalu `needs_data` jika ada Temuan, lalu `eligible`. Tanpa formulir, kembalikan `needs_data` lebih dulu.
- Batas `collateral_gap` tidak berpengaruh: subgraph `collateral` tidak memakai `context_schema=Context`, atau node tidak membaca `runtime.context.limits`.
- `MISSING_DOCUMENT` tidak muncul untuk PDF rusak: `read_pdf` mengembalikan `None`, lalu worker mengembalikan `{name: None}`. Pastikan `check_documents` memeriksa nilai falsy, bukan hanya key yang tidak ada.

Setelah ticket 04, graph sudah menghitung semua angka dan Temuan. Ticket 05 akan menambah jeda review dengan `interrupt()`, koreksi Analis, dan Keputusan.
