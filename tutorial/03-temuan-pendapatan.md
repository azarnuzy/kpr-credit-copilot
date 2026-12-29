# 03: Temuan pendapatan

## Tujuan

Di ticket 03, graph menghitung penghasilan terverifikasi dan menemukan masalah pendapatan. Dua jenis Temuan lahir di sini: `SALARY_MISMATCH` dan `UNUSUAL_DEPOSIT`. Berkas yang bersih tidak boleh menghasilkan Temuan.

Yang kamu buat di ticket ini:

- Subgraph `income` dengan schema state sendiri dan output schema sendiri.
- Aturan penghasilan terverifikasi sesuai kontrak.
- Temuan gaji tidak cocok dengan bukti.
- Temuan setoran tidak wajar dengan bukti.
- DSR memakai penghasilan terverifikasi, bukan gaji yang dinyatakan di formulir.

## Konsep dari academy

Buka notebook ini:

- `module-4/sub-graph.ipynb`: subgraph adalah graph yang dipakai sebagai node di graph lain. Subgraph dan parent graph berkomunikasi lewat key yang namanya sama. Subgraph boleh punya state sendiri dan output schema sendiri.
- `module-2/multiple-schemas.ipynb`: graph bisa punya schema input, state internal, dan output yang berbeda. `output_schema` membatasi key yang keluar dari subgraph ke parent.
- `module-1/chain.ipynb`: node di dalam subgraph tetap dijalankan berurutan dengan edge.

Istilah baru:

- Subgraph: graph kecil yang di-compile lalu dipasang sebagai node di graph utama.
- `output_schema`: schema yang menentukan key apa yang dikembalikan subgraph ke parent. Key kerja internal tidak ikut keluar.
- Overlapping key: key yang ada di parent dan subgraph dengan nama sama, misalnya `extracted`, `income`, dan `findings`.

## Aturan yang dipakai

Baca ulang `kontrak.md` bagian aturan deterministik. Ringkasannya dengan nama kode bahasa Inggris:

1. Gaji masuk adalah transaksi `credit` di mutasi dengan keterangan berisi `"GAJI"`. Pencocokan tidak peka huruf besar kecil.
2. Rata-rata gaji masuk per bulan = jumlah kredit `GAJI` dibagi jumlah bulan berbeda (`YYYY-MM`) di transaksi mutasi.
3. Penghasilan terverifikasi = nilai terkecil dari gaji bersih di slip dan rata-rata gaji masuk di mutasi. Jika satu sumber hilang, pakai sumber yang ada. Jika keduanya hilang, pakai `stated_net_salary` di formulir.
4. `SALARY_MISMATCH` muncul jika `|net_salary slip - rata-rata mutasi| / net_salary slip` lebih dari `salary_gap`. Batas bawaan 0.05.
5. `UNUSUAL_DEPOSIT` muncul untuk setiap transaksi `credit` bukan gaji yang nominalnya lebih dari `deposit_ratio` x gaji. Batas bawaan 0.5. Gaji acuan adalah gaji slip jika ada, atau penghasilan terverifikasi.
6. Semua batas datang dari `runtime.context.limits`.

Nama key state: `extracted`, `income`, `findings`, `dsr`, `ltv`, `recommendation`. Nama dokumen di Temuan: `payslip` dan `bank_statement`.

Contoh: gaji slip Rp10.000.000 dan rata-rata gaji masuk Rp8.000.000. Selisihnya `2.000.000 / 10.000.000 = 20%`. Itu lebih dari 5%, jadi muncul `SALARY_MISMATCH`. Penghasilan terverifikasi menjadi `min(10.000.000, 8.000.000) = 8.000.000`.

## Langkah 1: aturan ekstraksi dan pendapatan di `domain/`

Buat dua file baru: `src/kpr_copilot/domain/extraction.py` dan `src/kpr_copilot/domain/income.py`. Keduanya berisi fungsi deterministik. LLM tidak dipakai di sini.

**File: `src/kpr_copilot/domain/extraction.py`**

```python
"""Convert extraction data into Pydantic objects."""

from typing import TypeVar

from pydantic import BaseModel

M = TypeVar("M", bound=BaseModel)


def parse_model(extracted: dict, key: str, model: type[M]) -> M | None:
    data = (extracted or {}).get(key)
    if not data:
        return None
    return model.model_validate(data)
```

**File: `src/kpr_copilot/domain/income.py`**

```python
"""Income rules: salary inflow, verified income, and findings."""

from ..config import Limits
from ..schemas import ApplicationForm, BankStatement, Finding, Payslip
from .extraction import parse_model


def salary_inflow_per_month(statement: BankStatement) -> int | None:
    salaries = [
        transaction.amount
        for transaction in statement.transactions
        if transaction.type == "credit"
        and "GAJI" in transaction.description.upper()
    ]
    if not salaries:
        return None
    months = {
        transaction.date[:7]
        for transaction in statement.transactions
        if transaction.date
    }
    month_count = len(months) or 1
    return round(sum(salaries) / month_count)


def verified_income(extracted: dict) -> int | None:
    application_form = parse_model(extracted, "application_form", ApplicationForm)
    payslip = parse_model(extracted, "payslip", Payslip)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    payslip_salary = payslip.net_salary if payslip else None
    statement_salary = salary_inflow_per_month(statement) if statement else None
    if payslip_salary is not None and statement_salary is not None:
        return min(payslip_salary, statement_salary)
    if payslip_salary is not None:
        return payslip_salary
    if statement_salary is not None:
        return statement_salary
    return application_form.stated_net_salary if application_form else None


def income_findings(extracted: dict, income: int | None, limits: Limits) -> list[dict]:
    payslip = parse_model(extracted, "payslip", Payslip)
    statement = parse_model(extracted, "bank_statement", BankStatement)
    findings = []

    if payslip and statement:
        statement_salary = salary_inflow_per_month(statement)
        if statement_salary is not None and payslip.net_salary > 0:
            gap = abs(payslip.net_salary - statement_salary) / payslip.net_salary
            if gap > limits.salary_gap:
                findings.append(
                    Finding(
                        code="SALARY_MISMATCH",
                        message=(
                            f"Gaji bersih di slip (Rp{payslip.net_salary:,}) berbeda {gap:.1%} "
                            f"dari gaji masuk di mutasi (Rp{statement_salary:,})."
                        ),
                        evidence=[
                            f"slip gaji: Rp{payslip.net_salary:,}",
                            f"mutasi rata-rata gaji masuk: Rp{statement_salary:,}",
                        ],
                        document="payslip",
                    ).model_dump()
                )

    salary_base = payslip.net_salary if payslip else income
    if statement and salary_base and salary_base > 0:
        deposit_limit = limits.deposit_ratio * salary_base
        for transaction in statement.transactions:
            if transaction.type != "credit" or "GAJI" in transaction.description.upper():
                continue
            if transaction.amount > deposit_limit:
                findings.append(
                    Finding(
                        code="UNUSUAL_DEPOSIT",
                        message=(
                            f"Setoran bukan gaji pada {transaction.date} sebesar Rp{transaction.amount:,} "
                            f"melebihi {limits.deposit_ratio:.0%} dari gaji."
                        ),
                        evidence=[
                            f"{transaction.date} {transaction.description}: Rp{transaction.amount:,}",
                            f"gaji acuan: Rp{salary_base:,}",
                        ],
                        document="bank_statement",
                    ).model_dump()
                )

    return findings
```

Cara membaca fungsi:

- `parse_model` mengubah dictionary hasil ekstraksi menjadi objek Pydantic. Jika data tidak ada, hasilnya `None`.
- `salary_inflow_per_month` mengambil semua transaksi `credit` dengan kata `GAJI` di `description`. Lalu fungsi menghitung jumlah bulan berbeda dari kolom `date`. Contohnya `"2026-01-25"` menjadi `"2026-01"`.
- `verified_income` mengikuti urutan aturan: dua sumber ada, satu sumber ada, atau tidak ada keduanya.
- `income_findings` membuat Temuan dengan `evidence` dan `document`. Setiap Temuan langsung diubah menjadi dictionary dengan `model_dump()` karena state menyimpan `findings` sebagai `list[dict]`.
- Perbandingan memakai `>` (lebih dari), bukan `>=`. Nilai yang sama dengan batas tidak menghasilkan Temuan.

## Langkah 2: schema subgraph di `state.py`

Ganti isi `src/kpr_copilot/state.py` dengan kode ini. Ada dua schema baru: `IncomeState` untuk state internal dan `IncomeOutput` untuk key yang dikembalikan ke parent.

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
```

## Langkah 3: subgraph `income` di `subgraphs/income.py`

Buat file kosong `src/kpr_copilot/subgraphs/__init__.py`.

**File: `src/kpr_copilot/subgraphs/__init__.py`**

```python

```

Buat file baru `src/kpr_copilot/subgraphs/income.py`.

**File: `src/kpr_copilot/subgraphs/income.py`**

```python
"""Income subgraph: compute verified income and income findings."""

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from ..context import Context
from ..domain.income import income_findings, verified_income
from ..state import IncomeOutput, IncomeState


def compute_income(state: IncomeState) -> dict:
    return {"income": verified_income(state["extracted"])}


def find_income_findings(state: IncomeState, runtime: Runtime[Context]) -> dict:
    findings = income_findings(
        state["extracted"], state.get("income"), runtime.context.limits
    )
    return {"findings": findings}


def build_income_graph():
    builder = StateGraph(
        IncomeState,
        output_schema=IncomeOutput,
        context_schema=Context,
    )
    builder.add_node("compute_income", compute_income)
    builder.add_node("find_income_findings", find_income_findings)
    builder.add_edge(START, "compute_income")
    builder.add_edge("compute_income", "find_income_findings")
    builder.add_edge("find_income_findings", END)
    return builder.compile()


income_graph = build_income_graph()
```

Perhatikan bagian penting:

1. `IncomeState` adalah schema internal subgraph. Isinya hanya `extracted`, `income`, dan `findings`. Key lain dari parent tidak perlu ikut.
2. `IncomeOutput` hanya berisi `income` dan `findings`. Hanya dua key ini yang dikembalikan ke parent graph.
3. Node pertama menghitung penghasilan. Node kedua memakai penghasilan itu untuk membuat Temuan.
4. `context_schema=Context` membuat subgraph bisa membaca `runtime.context.limits`. Context dari parent graph diteruskan ke subgraph.
5. `build_income_graph()` merangkai node dan mengembalikan graph yang sudah di-compile. `income_graph` adalah variabel hasil compile. Graph ini akan dipasang sebagai node di `graph.py`.

## Langkah 4: DSR memakai penghasilan terverifikasi di `nodes/assessment.py`

Ganti isi `src/kpr_copilot/nodes/assessment.py` dengan kode ini. Perubahan dari ticket 02: `calculate` memakai `state.get("income")` untuk DSR dan tidak lagi mengembalikan `income`.

**File: `src/kpr_copilot/nodes/assessment.py`**

```python
"""Assessment nodes: calculate DSR/LTV and determine recommendation."""

from langgraph.runtime import Runtime

from ..context import Context
from ..domain.formulas import annuity_installment, compute_dsr, compute_ltv
from ..schemas import Appraisal, ApplicationForm
from ..state import State


def calculate(state: State) -> dict:
    extracted = state.get("extracted", {})
    data = extracted.get("application_form")
    if not data:
        return {"mortgage_installment": None, "dsr": None, "ltv": None}
    application_form = ApplicationForm.model_validate(data)
    mortgage_installment = annuity_installment(
        application_form.loan_amount,
        application_form.annual_rate,
        application_form.tenor_months,
    )
    existing_installments = application_form.stated_other_installments
    dsr = compute_dsr(existing_installments, mortgage_installment, state.get("income"))
    ltv = None
    appraisal_data = extracted.get("appraisal")
    if appraisal_data:
        appraisal = Appraisal.model_validate(appraisal_data)
        ltv = compute_ltv(application_form.loan_amount, appraisal.market_value)
    return {
        "mortgage_installment": mortgage_installment,
        "existing_installments": existing_installments,
        "dsr": dsr,
        "ltv": ltv,
    }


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

## Langkah 5: pasang subgraph di `graph.py`

Ganti isi `src/kpr_copilot/graph.py` dengan kode ini. Perubahan dari ticket 02: graph mengimpor `income_graph`, menambah node `income`, dan `calculate` memakai `income` dari state.

**File: `src/kpr_copilot/graph.py`**

```python
"""KPR Copilot graph. Ticket 03: income subgraph with its own schemas."""

from langgraph.graph import END, START, StateGraph

from .context import Context
from .nodes.assessment import calculate, determine_recommendation
from .nodes.documents import check_documents, prepare, read_document, send_workers
from .nodes.memo import write_memo
from .state import State
from .subgraphs.income import income_graph


def build_graph(checkpointer=None, store=None):
    builder = StateGraph(State, context_schema=Context)
    builder.add_node("prepare", prepare)
    builder.add_node("read_document", read_document)
    builder.add_node("check_documents", check_documents)
    builder.add_node("income", income_graph)
    builder.add_node("calculate", calculate)
    builder.add_node("determine_recommendation", determine_recommendation)
    builder.add_node("write_memo", write_memo)

    builder.add_edge(START, "prepare")
    builder.add_conditional_edges("prepare", send_workers, ["read_document"])
    builder.add_edge("read_document", "check_documents")
    builder.add_edge("check_documents", "income")
    builder.add_edge("income", "calculate")
    builder.add_edge("calculate", "determine_recommendation")
    builder.add_edge("determine_recommendation", "write_memo")
    builder.add_edge("write_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()
```

Alur graph sekarang:

```text
START -> prepare -> (5 worker read_document) -> check_documents -> income -> calculate -> determine_recommendation -> write_memo -> END
```

Subgraph `income` menulis key `income` dan `findings` ke parent. Parent menerima keduanya karena nama key sama. `findings` di parent memakai reducer `operator.add`, jadi Temuan `MISSING_DOCUMENT` dari `check_documents` tidak hilang. Temuan pendapatan ditambahkan ke list yang sama.

## Jalankan dan periksa ticket 03

Test otomatis di `tests/` belum diperbarui ke nama bahasa Inggris yang baru. Periksa hasil graph secara manual lewat LangGraph Studio dengan `application_dir` menunjuk folder berkas, lalu bandingkan angka dan Temuan.

### Kasus yang dijalankan

Kamu tidak perlu menjalankan 30 berkas. Untuk ticket 03, jalankan tiga berkas ini saja. Tiap berkas menguji satu perilaku.

| `application_dir` | Yang diuji | `income` | Kode di `findings` | `dsr` (kira-kira) | `recommendation` |
| --- | --- | --- | --- | --- | --- |
| `data/berkas/kasus-01` | Berkas bersih | `25000000` | kosong | `0.3151` | `eligible` |
| `data/berkas/kasus-06` | Gaji slip Rp25.000.000, mutasi Rp20.000.000 | `20000000` | `SALARY_MISMATCH` | `0.2954` | `needs_data` |
| `data/berkas/kasus-07` | Setoran tunai Rp15.000.000, gaji Rp25.000.000 | `25000000` | `UNUSUAL_DEPOSIT` | `0.3151` | `needs_data` |

Periksa juga isi Temuan:

- `SALARY_MISMATCH`: `document` bernilai `payslip`. `evidence` berisi angka slip dan angka mutasi.
- `UNUSUAL_DEPOSIT`: `document` bernilai `bank_statement`. `evidence` berisi tanggal, keterangan, nominal, dan gaji acuan.

Jika ketiganya cocok, ticket 03 selesai. Berkas berikut opsional, untuk memeriksa kasus gabungan dan sumber gaji yang hilang:

| `application_dir` | Yang diuji | `income` | Kode di `findings` |
| --- | --- | --- | --- |
| `data/berkas/kasus-19` | Dua masalah sekaligus | `24000000` | `SALARY_MISMATCH`, `UNUSUAL_DEPOSIT` |
| `data/berkas/kasus-11` | Slip gaji hilang, pakai mutasi | `25000000` | `MISSING_DOCUMENT` |
| `data/berkas/kasus-12` | Mutasi hilang, pakai slip | `25000000` | `MISSING_DOCUMENT` |

Semua 30 berkas baru dipakai di evaluasi (ticket 09).

## Kesalahan umum

- `KeyError: 'income'` di `calculate`: node `income` belum dijalankan atau key output salah nama. Pastikan nama key di `IncomeOutput` sama dengan nama key di `State` parent.
- `AttributeError: 'NoneType' object has no attribute 'limits'`: subgraph tidak memakai `context_schema=Context`. Tambahkan `context_schema=Context` saat membuat `StateGraph` subgraph.
- Batas kustom tidak berpengaruh: node memakai angka tetap seperti `0.05`, bukan `runtime.context.limits`. Periksa semua perbandingan.
- `TypeError: '<' not supported between instances of 'NoneType' and 'int'`: salah satu sumber gaji tidak ada. Gunakan urutan pengecekan di `verified_income`, jangan langsung memanggil `min` pada nilai yang mungkin `None`.
- Pembagian nol: gaji slip atau gaji acuan bisa nol. Kode memeriksa `> 0` sebelum membagi.
- Gaji tidak terdeteksi karena huruf kecil: keterangan dibandingkan dengan `.upper()`. Pastikan teks `"GAJI"` ada di keterangan transaksi.
- Rata-rata gaji salah: jumlah bulan dihitung dari bulan berbeda di transaksi, bukan jumlah transaksi. Tiga transaksi di satu bulan tetap dihitung satu bulan.
- Temuan `MISSING_DOCUMENT` hilang setelah subgraph jalan: key `findings` di parent tidak memakai reducer `operator.add`. Tanpa reducer, subgraph menimpa list lama.
- Subgraph mengembalikan key yang tidak diinginkan: periksa `output_schema`. Hanya key di `IncomeOutput` yang keluar ke parent.

Di ticket 04, graph menambah dua subgraph lagi: `credit_history` dan `collateral`. Ketiganya berjalan paralel.
