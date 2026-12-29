# 06: What-if

## Tujuan

Di ticket 06, Analis bisa mencoba tenor atau uang muka lain dari checkpoint yang ada. Graph membuat cabang baru di thread baru. DSR, LTV, Temuan, dan Rekomendasi dihitung ulang. Berkas asli tidak berubah, dan dokumen tidak dibaca ulang.

Yang kamu buat di ticket ini:

- Fungsi `what_if` di `src/kpr_copilot/whatif.py`.
- Jalur masuk kedua di graph: cabang what-if melewati `prepare` dan `read_document`.
- Cabang what-if berhenti setelah `write_memo`, tanpa masuk ke `review`.

## Konsep dari academy

Buka notebook ini saat membaca:

- `module-3/time-travel.ipynb` dan `module-3/learning/time-travel.md`: checkpoint, `get_state`, browsing history, replay, dan fork. Fork membuat cabang dari checkpoint lama.
- `module-3/edit-state-human-feedback.ipynb`: `update_state` membuat checkpoint baru dari checkpoint lama. Checkpoint asli tetap ada.

Istilah baru yang kamu pakai:

- Cabang: satu jalur hitung baru yang berdiri sendiri. Di proyek ini, cabang what-if memakai thread baru, bukan thread asli.
- Snapshot: isi state pada satu checkpoint. `graph.get_state(config).values` memberi snapshot terbaru.
- `deepcopy`: salinan penuh dictionary. Kita perlu ini supaya perubahan di cabang tidak menyentuh state asli.

Time travel di academy memakai `update_state` pada thread yang sama. Di proyek ini, kontrak meminta cabang what-if berada di thread baru. Thread asli harus tetap utuh, termasuk riwayat checkpoint-nya. Karena itu, `what_if` membaca snapshot thread asli, menyalin `extracted`, lalu menjalankan graph di thread baru dengan `thread_id` berbeda.

## Aturan yang ditambahkan

1. `what_if(graph, config, *, tenor_months=None, down_payment=None, context=None) -> dict`.
2. Fungsi membaca `graph.get_state(config).values` dari thread asli.
3. `extracted` disalin dengan `deepcopy`. Jika `tenor_months` diisi, `application_form["tenor_months"]` diganti. Jika `down_payment` diisi, `application_form["loan_amount"] = application_form["house_price"] - down_payment`.
4. Jika `application_form` tidak ada di checkpoint dan Analis memberi `tenor_months` atau `down_payment`, fungsi memberi `ValueError`. Jika `down_payment` lebih besar dari `house_price`, fungsi juga memberi `ValueError`.
5. Cabang dijalankan di thread baru dengan `thread_id` berawalan `what-if-`. Input cabang berisi `what_if: True`, `extracted` hasil salinan, dan nilai awal key lain.
6. Graph memilih jalur awal berdasarkan `what_if`:
   - `False` atau tidak ada: jalur biasa `START -> prepare -> read_document ...`.
   - `True`: `START -> check_documents`. `prepare` dan `read_document` dilewati. Dokumen tidak dibaca ulang. `check_documents` tetap memeriksa dokumen yang hilang dari `extracted` salinan.
7. Setelah `write_memo`, graph memeriksa `what_if` lagi. Jika `True`, graph selesai di `END`. Jika `False`, graph masuk ke `review` seperti ticket 05.
8. Cabang memakai `Context.limits` yang sama. Keputusan di cabang selalu `None`. Cabang adalah percobaan, bukan Keputusan baru.
9. Thread asli tidak menerima checkpoint baru. Nilai dan riwayat thread asli tetap sama.

## Langkah 1: tambah `what_if` di `state.py`

Ganti isi `src/kpr_copilot/state.py` dengan kode ini. Satu-satunya perubahan adalah key `what_if` di `State`.

**File: `src/kpr_copilot/state.py`**

```python
"""Graph state schemas and reducers."""

import operator
from typing import Annotated, TypedDict


def merge_dicts(left: dict, right: dict) -> dict:
    return {**(left or {}), **(right or {})}


class State(TypedDict, total=False):
    application_dir: str
    what_if: bool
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

## Langkah 2: graph dengan dua jalur masuk di `graph.py`

Ganti isi `src/kpr_copilot/graph.py` dengan kode ini. Perbedaannya dari ticket 05: fungsi `choose_start`, fungsi `after_memo`, dan dua conditional edge baru.

**File: `src/kpr_copilot/graph.py`**

```python
"""KPR Copilot graph. Ticket 06: review, correction, Decision, and what-if."""

from langgraph.graph import END, START, StateGraph

from .context import Context
from .nodes.assessment import calculate, determine_recommendation
from .nodes.documents import check_documents, prepare, read_document, send_workers
from .nodes.memo import write_memo
from .nodes.review import close_memo, review
from .state import State
from .subgraphs.collateral import collateral_graph
from .subgraphs.credit_history import credit_history_graph
from .subgraphs.income import income_graph


def choose_start(state: State) -> str:
    if state.get("what_if"):
        return "check_documents"
    return "prepare"


def after_memo(state: State) -> str:
    if state.get("what_if"):
        return END
    return "review"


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
    builder.add_node("review", review)
    builder.add_node("close_memo", close_memo)

    builder.add_conditional_edges(
        START, choose_start, {"prepare": "prepare", "check_documents": "check_documents"}
    )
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
    builder.add_conditional_edges(
        "write_memo", after_memo, {"review": "review", END: END}
    )
    builder.add_edge("close_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()
```

Cara membaca perubahan ini:

1. `START` punya conditional edge. Untuk berkas biasa, `choose_start` mengembalikan `"prepare"`. Untuk cabang what-if, ia mengembalikan `"check_documents"`.
2. Cabang what-if melewati `prepare` dan `read_document`. Karena itu, `extracted` dari checkpoint asli tidak dihapus atau diganti dengan hasil baca PDF.
3. `check_documents` tetap jalan supaya Temuan `MISSING_DOCUMENT` ikut dihitung dari `extracted` salinan.
4. Subgraph, `calculate`, `determine_recommendation`, dan `write_memo` berjalan seperti biasa. Semua angka dihitung ulang dengan `tenor_months` atau `loan_amount` baru.
5. `after_memo` memilih `END` untuk cabang what-if dan `review` untuk berkas biasa. Cabang what-if tidak menunggu keputusan Analis.

## Langkah 3: fungsi `what_if` di `whatif.py`

Buat file baru `src/kpr_copilot/whatif.py`.

**File: `src/kpr_copilot/whatif.py`**

```python
"""What-if branch: recalculate in a new thread from an existing checkpoint."""

import uuid
from copy import deepcopy

from .context import Context


def what_if(graph, config, *, tenor_months=None, down_payment=None, context=None) -> dict:
    snapshot = graph.get_state(config).values
    extracted = deepcopy(snapshot.get("extracted") or {})
    application_form = dict(extracted.get("application_form") or {})
    if not application_form and (tenor_months is not None or down_payment is not None):
        raise ValueError("Formulir tidak tersedia di checkpoint ini")

    if tenor_months is not None:
        application_form["tenor_months"] = tenor_months
    if down_payment is not None:
        loan_amount = application_form["house_price"] - down_payment
        if loan_amount < 0:
            raise ValueError("Uang muka lebih besar dari harga rumah")
        application_form["loan_amount"] = loan_amount
    extracted["application_form"] = application_form

    branch_config = {"configurable": {"thread_id": f"what-if-{uuid.uuid4()}"}}
    branch_input = {
        "what_if": True,
        "extracted": extracted,
        "income": None,
        "mortgage_installment": None,
        "existing_installments": 0,
        "max_collectibility": 0,
        "dsr": None,
        "ltv": None,
        "findings": [],
        "recommendation": "",
        "memo": "",
        "decision": None,
        "correction_history": [],
        "applied_rules": [],
    }
    graph.invoke(branch_input, branch_config, context=context or Context())
    return graph.get_state(branch_config).values
```

Penjelasan bagian penting:

- `deepcopy` mencegah perubahan di cabang mengubah `extracted` di state asli. Ingat, `graph.get_state(...).values` mengembalikan dictionary yang masih dipakai checkpointer.
- `down_payment` adalah uang muka dalam rupiah, bukan persen. `down_payment=200_000_000` berarti `loan_amount = house_price - 200_000_000`.
- Jika `tenor_months` dan `down_payment` keduanya diisi, keduanya dipakai.
- `branch_input` mengisi semua key awal. Kita butuh ini karena cabang melewati `prepare`. Tanpa nilai awal, key seperti `decision` dan `correction_history` tidak ada di state cabang.
- `branch_config` memakai `thread_id` baru. Thread asli hanya dibaca lewat `get_state`.
- `context` diteruskan ke `graph.invoke`. Dengan begitu, `Context(limits=...)` dan `Context(llm=...)` yang sama dipakai di cabang. Jika `context=None`, `what_if` memakai `Context()` bawaan, lalu `write_memo` membuat model OpenRouter dari environment.
- Nilai balik adalah `graph.get_state(branch_config).values`: dictionary state lengkap cabang. Isinya termasuk `dsr`, `ltv`, `mortgage_installment`, `findings`, `recommendation`, `memo`, `applied_rules`, dan `what_if: True`.

Cabang tidak masuk ke `review`, jadi `graph.invoke` selesai tanpa `__interrupt__`. `decision` bernilai `None`, `correction_history` kosong, dan `memo` berisi draft baru untuk skema percobaan.

## Langkah 4: contoh pemakaian

Jalankan dulu satu berkas sampai berhenti di review dengan `SqliteSaver` seperti ticket 05. Setelah itu, panggil `what_if` dari skrip yang sama atau skrip lain yang membuka database yang sama. Simpan contoh ini sebagai `whatif_example.py`.

**File: `whatif_example.py`**

```python
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.graph import build_graph
from kpr_copilot.whatif import what_if

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-01"}}

original = graph.get_state(config).values
print("asli:", original["dsr"], original["ltv"], original["recommendation"])

branch = what_if(graph, config, tenor_months=84, down_payment=200000000)
print("cabang:", branch["dsr"], branch["ltv"], branch["recommendation"])
print("pinjaman cabang:", branch["extracted"]["application_form"]["loan_amount"])
print("keputusan cabang:", branch["decision"])

conn.close()
```

Kamu bisa memanggil `what_if` beberapa kali dengan angka berbeda. Setiap panggilan memakai thread baru sendiri. Thread asli tetap berisi state dan riwayat yang sama.

Jika `application_dir` asli memakai `Context(limits=Limits(...))`, teruskan `context=Context(limits=...)` ke `what_if`. Jika tidak, cabang memakai batas bawaan, dan hasilnya bisa berbeda dari berkas asli.

## Jalankan dan periksa ticket 06

Test otomatis di `tests/` belum diperbarui ke nama bahasa Inggris yang baru. Periksa secara manual dengan skrip contoh di atas.

### Hasil yang harus benar

Cukup `data/berkas/kasus-01`. Jalankan sampai berhenti di review, lalu panggil `what_if` dengan `tenor_months=84` dan `down_payment=200000000`.

| State | `dsr` (kira-kira) | `ltv` | `recommendation` |
| --- | --- | --- | --- |
| Thread asli | `0.3151` | `0.8` | `eligible` |
| Cabang what-if | `0.5068` | `0.8` | `not_eligible` |

`ltv` tidak berubah karena uang muka Rp200.000.000 menghasilkan pinjaman Rp800.000.000, sama dengan pinjaman asli. Hasil yang harus benar:

- `branch["what_if"]` bernilai `True`.
- `branch["extracted"]["application_form"]["tenor_months"]` sama dengan nilai baru.
- `branch["extracted"]["application_form"]["loan_amount"]` sama dengan `house_price - down_payment`.
- `branch["mortgage_installment"]` sama dengan `annuity_installment` untuk pinjaman dan tenor baru.
- `branch["dsr"]` dan `branch["ltv"]` dihitung ulang dari angka baru.
- `branch["recommendation"]` mengikuti batas `Context.limits`.
- `branch["findings"]` dihitung ulang dari `extracted` salinan. `MISSING_DOCUMENT` tetap muncul jika ada dokumen yang tidak ada di `extracted`.
- `branch["decision"]` bernilai `None` dan `branch["correction_history"]` kosong.
- Dokumen tidak dibaca ulang. LLM tidak dipanggil dengan `with_structured_output`. Hanya `write_memo` yang memanggil LLM untuk menulis memo cabang.
- State thread asli sama persis sebelum dan sesudah `what_if`. Jumlah checkpoint di `graph.get_state_history(config)` juga tidak bertambah.

Jika tidak ada perubahan angka (`tenor_months=None` dan `down_payment=None`), cabang tetap dibuat dengan angka yang sama. Itu berguna untuk membandingkan hasil hitung.

## Kesalahan umum

- State asli ikut berubah setelah what-if: kamu mengubah `extracted` tanpa `deepcopy`. Selalu salin dulu.
- Riwayat thread asli bertambah: kamu memakai `thread_id` asli untuk cabang. Pakai thread baru di dalam `what_if`.
- Cabang membaca PDF lagi: `choose_start` tidak memeriksa `what_if`, atau input cabang tidak berisi `what_if: True`. Akibatnya graph masuk ke `prepare`. `prepare` mengosongkan `extracted` lalu `read_document` jalan lagi.
- Cabang berhenti di review: `after_memo` tidak memeriksa `what_if`, atau cabang tidak membawa flag itu sampai ke `write_memo`.
- `KeyError: 'decision'` di state cabang: `branch_input` tidak mengisi key awal. Cabang melewati `prepare`, jadi key yang tidak pernah ditulis node tetap tidak ada.
- `decision` di cabang berisi Keputusan lama: cabang tidak boleh menyalin `decision` asli. Isi `None` seperti contoh.
- `ValueError: Formulir tidak tersedia di checkpoint ini`: thread asli tidak punya `application_form`, misalnya berkas tanpa formulir. What-if tidak bisa mengubah tenor atau uang muka tanpa formulir.
- `ValueError: Uang muka lebih besar dari harga rumah`: angka uang muka melebihi harga rumah. Perbaiki input.
- DSR/LTV tidak berubah: `whatif.py` lupa mengganti `application_form["loan_amount"]` atau `application_form["tenor_months"]`. Periksa juga bahwa `calculate` memakai `extracted` cabang, bukan state asli.
- `AttributeError: 'NoneType' object has no attribute 'values'`: `graph.get_state(config)` tidak menemukan thread. Pastikan thread asli sudah dijalankan dengan checkpointer yang sama.
- Memanggil `what_if` dengan graph tanpa checkpointer: `get_state` tidak bisa dipakai. Graph harus punya checkpointer.
- Package `uuid` belum diimpor di `whatif.py`: tambahkan `import uuid`. `uuid.uuid4()` membuat `thread_id` unik untuk setiap cabang.

Setelah ticket 06, Analis bisa mencoba skema lain tanpa menyentuh berkas asli. Ticket 07 menambah tanya jawab tentang memo dan bukti.
