# 05: Review Analis

## Tujuan

Di ticket 05, graph berhenti sebelum memo final. Analis memeriksa draft memo, mengoreksi angka yang salah baca, lalu mengambil Keputusan. Koreksi memicu hitung ulang tanpa membaca dokumen lagi. Semua perubahan dan alasan tercatat.

Yang kamu buat di ticket ini:

- Node `review` dengan `interrupt()` di `nodes/review.py`.
- Node `close_memo` yang menambahkan Keputusan Analis ke memo final.
- Jalur koreksi yang menghitung ulang dari `extracted` tanpa memanggil `read_document`.
- Checkpoint SQLite supaya review bisa dilanjutkan setelah aplikasi ditutup.
- Streaming progres tiap langkah dengan `graph.stream`.

## Konsep dari academy

Buka notebook ini saat membaca:

- `module-3/breakpoints.ipynb` dan `module-3/learning/breakpoints.md`: graph berhenti di titik tertentu. Checkpointer menyimpan state saat berhenti.
- `module-3/edit-state-human-feedback.ipynb` dan `module-3/learning/edit-state-human-feedback.md`: manusia memberi umpan balik, lalu graph melanjutkan dengan `Command`.
- `module-3/streaming-interruption.ipynb` dan `module-3/learning/streaming-interruption.md`: `graph.stream` mengirim progres per langkah dengan mode `updates` dan `values`.
- `module-2/state-reducers.ipynb`: reducer menggabungkan update. Ada kasus ketika kita perlu menimpa list, bukan menambah.

Istilah baru yang kamu pakai:

- `interrupt()`: fungsi dari `langgraph.types`. Node berhenti di tengah jalan dan menyimpan state ke checkpointer. Nilai yang dikirim ke `interrupt()` muncul ke pemanggil sebagai usulan.
- Resume: melanjutkan graph yang berhenti. Pemanggil mengirim `Command(resume=nilai)`. Node yang berhenti dijalankan ulang dari awal, lalu `interrupt()` mengembalikan `nilai`.
- `Command`: instruksi dari node ke graph. Isinya `goto` untuk memilih node berikutnya dan `update` untuk mengubah state.
- `Overwrite`: pembungkus nilai dari `langgraph.types`. Nilai di dalamnya mengganti isi key secara penuh, walaupun key punya reducer.
- Checkpointer SQLite: penyimpan state di file database. Dengan ini, thread bisa dibuka lagi setelah proses Python berhenti.

`interrupt()` penting dipahami dengan benar. Saat resume, node dijalankan ulang dari baris pertama. Karena itu, jangan menaruh efek samping, seperti menulis file atau memanggil layanan luar, sebelum `interrupt()`. Di ticket ini, semua kerja sebelum `interrupt()` hanya membaca state.

## Aturan yang ditambahkan

1. Setelah `write_memo`, graph masuk ke node `review`. Node memanggil `interrupt` dengan payload berisi `memo`, `recommendation`, dan `extracted`.
2. Resume dengan `{"action": "correct", "corrections": [...], "reason": "..."}`:
   - Setiap item koreksi berisi `document`, `field`, dan `value`.
   - Nilai lama dibaca dari `extracted` sebelum diganti.
   - Satu item ditambahkan ke `correction_history` dengan isian `document`, `field`, `old`, `new`, dan `reason`.
   - `findings` dikosongkan dengan `Overwrite([])`, lalu graph kembali ke `check_documents`. Subgraph berjalan lagi dan menghitung Temuan baru. `read_document` tidak dijalankan, jadi PDF tidak dibaca lagi.
   - Graph berhenti lagi di `review` dengan draft memo baru.
3. Resume dengan `{"action": "decide", "decision": "approved"|"rejected", "reason": "..."}`:
   - `decision` diisi dictionary `{"decision": ..., "reason": ..., "recommendation": ...}`.
   - Graph masuk ke `close_memo`, lalu selesai.
4. `close_memo` menambahkan baris Keputusan Analis dan alasannya ke memo. Teks memo dari LLM tidak hilang.
5. Review hanya bisa dilanjutkan jika graph punya checkpointer. Tanpa checkpointer, state jeda tidak tersimpan.
6. Progres tiap node dikirim lewat streaming. Chunk `__interrupt__` menandakan graph menunggu Analis.

## Langkah 1: node review di `nodes/review.py`

Buat file baru `src/kpr_copilot/nodes/review.py`. File ini berisi `review` dan `close_memo`. `graph.py` tidak lagi memuat logika review.

**File: `src/kpr_copilot/nodes/review.py`**

```python
"""Analyst review node and memo closing."""

from copy import deepcopy

from langgraph.types import Command, Overwrite, interrupt

from ..state import State


def review(state: State) -> Command:
    answer = interrupt(
        {
            "memo": state.get("memo", ""),
            "recommendation": state.get("recommendation", ""),
            "extracted": state.get("extracted", {}),
        }
    )
    action = answer.get("action")
    if action == "correct":
        reason = answer.get("reason", "")
        extracted = deepcopy(state.get("extracted", {}))
        history = list(state.get("correction_history", []))
        for item in answer.get("corrections", []):
            document = item["document"]
            field = item["field"]
            value = item["value"]
            data = extracted.get(document) or {}
            old = data.get(field)
            data[field] = value
            extracted[document] = data
            history.append(
                {
                    "document": document,
                    "field": field,
                    "old": old,
                    "new": value,
                    "reason": reason,
                }
            )
        return Command(
            goto="check_documents",
            update={
                "extracted": extracted,
                "correction_history": history,
                "findings": Overwrite([]),
                "decision": None,
            },
        )
    if action == "decide":
        return Command(
            goto="close_memo",
            update={
                "decision": {
                    "decision": answer.get("decision"),
                    "reason": answer.get("reason", ""),
                    "recommendation": state.get("recommendation", ""),
                }
            },
        )
    raise ValueError("action must be 'correct' or 'decide'")


def close_memo(state: State) -> dict:
    decision = state.get("decision") or {}
    memo = state.get("memo", "")
    line = (
        f"\n\nKeputusan Analis: {decision.get('decision', '-')}. "
        f"Alasan: {decision.get('reason', '-')}"
    )
    return {"memo": memo + line}
```

Cara membaca:

1. `review` memanggil `interrupt({...})` berisi `memo`, `recommendation`, dan `extracted`.
2. Saat Analis mengirim koreksi, `review` menyalin `extracted`, mengganti field yang dikoreksi, mencatat nilai lama dan baru, lalu mengembalikan `Command(goto="check_documents", update=...)`.
3. `Overwrite([])` wajib dipakai untuk `findings`. Tanpa itu, reducer `operator.add` menambah Temuan baru ke Temuan lama, dan Temuan menjadi ganda.
4. Saat Analis memutuskan, `review` mengembalikan `Command(goto="close_memo", update={"decision": ...})`. `close_memo` menambahkan baris Keputusan ke memo, lalu graph selesai.

## Langkah 2: graph dengan jeda review di `graph.py`

Ganti isi `src/kpr_copilot/graph.py` dengan kode ini. Bagian membaca dokumen, subgraph, `calculate`, dan `determine_recommendation` tidak berubah. Yang baru adalah node `review`, node `close_memo`, dan edge ke review.

**File: `src/kpr_copilot/graph.py`**

```python
"""KPR Copilot graph. Ticket 05: review pause, correction, and Decision."""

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
    builder.add_edge("write_memo", "review")
    builder.add_edge("close_memo", END)

    return builder.compile(checkpointer=checkpointer, store=store)


graph = build_graph()
```

Cara membaca alur baru:

1. Graph berjalan sampai `write_memo`, lalu masuk ke `review`.
2. `review` memanggil `interrupt({...})`. Graph berhenti di situ dan state tersimpan di checkpointer. `__interrupt__` berisi payload `memo`, `recommendation`, dan `extracted`.
3. Saat Analis mengirim koreksi, `review` menyalin `extracted`, mengganti field yang dikoreksi, mencatat nilai lama dan baru, lalu mengembalikan `Command(goto="check_documents", update=...)`.
4. `check_documents` membaca `extracted`, bukan PDF. Edge setelahnya menjalankan tiga subgraph lagi, lalu `calculate`, `determine_recommendation`, dan `write_memo`. Graph berhenti lagi di `review`.
5. `Overwrite([])` wajib dipakai untuk `findings`. Tanpa itu, reducer `operator.add` menambah Temuan baru ke Temuan lama, dan Temuan menjadi ganda.
6. Saat Analis memutuskan, `review` mengembalikan `Command(goto="close_memo", update={"decision": ...})`. `close_memo` menambahkan baris Keputusan ke memo, lalu graph selesai.

Gambar alurnya:

```text
START -> prepare -> (5 read_document) -> check_documents
                                             |
                              +--------------+--------------+
                              |              |              |
                           income   credit_history    collateral
                              |              |              |
                              +--------------+--------------+
                                             |
                                         calculate
                                             |
                                 determine_recommendation
                                             |
                                        write_memo
                                             |
                                          review  <---------+
                                         /      \          |
                       correct: goto check_documents  decide
                                                          v
                                                     close_memo -> END
```

## Langkah 3: review dengan checkpointer SQLite

`graph.invoke` tanpa checkpointer tidak bisa menjeda. Untuk jeda review, compile graph dengan checkpointer. Di proyek ini, penyimpan lokal memakai `SqliteSaver`.

Contoh menjalankan review dari skrip Python. Simpan sebagai `review_start.py` sementara, lalu jalankan dari root proyek. Pastikan `OPENROUTER_API_KEY` sudah ada di environment terminal.

**File: `review_start.py`**

```python
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))

config = {"configurable": {"thread_id": "berkas-01"}}
result = graph.invoke({"application_dir": "data/berkas/kasus-01"}, config)
print("rekomendasi:", result["__interrupt__"][0].value["recommendation"])
print("memo:", result["__interrupt__"][0].value["memo"][:200])

conn.close()
```

Sekarang tutup aplikasi. Buka lagi skrip baru atau jalankan sel berikutnya. State review masih ada di `review.sqlite`. Simpan skrip kedua sebagai `review_resume.py`.

**File: `review_resume.py`**

```python
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-01"}}

# The Analyst corrects one number. The graph recalculates without reading the PDF again.
graph.invoke(
    Command(
        resume={
            "action": "correct",
            "corrections": [
                {"document": "payslip", "field": "net_salary", "value": 20000000}
            ],
            "reason": "Salah baca slip gaji.",
        }
    ),
    config,
)

# The graph stops at review again. Now the Analyst makes a Decision.
graph.invoke(
    Command(
        resume={
            "action": "decide",
            "decision": "rejected",
            "reason": "Data pendukung belum lengkap.",
        }
    ),
    config,
)

state = graph.get_state(config).values
print(state["correction_history"])
print(state["decision"])
print(state["memo"])
conn.close()
```

Di `kasus-01`, gaji slip yang benar adalah `25000000`. Contoh ini sengaja mengubahnya menjadi `20000000` supaya hasil hitung ulang terlihat. Setelah koreksi, periksa `correction_history`. Setelah Keputusan, periksa `decision` dan bagian akhir `memo`.

Catatan tentang `sqlite3.connect`:

- `check_same_thread=False` membuat koneksi bisa dipakai dari thread lain. LangGraph kadang menjalankan node di thread pekerja.
- Tutup koneksi dengan `conn.close()` setelah selesai.
- Jangan buka dua proses yang menulis file SQLite yang sama dalam waktu bersamaan.

`langgraph dev` di ticket 10 memakai checkpointer server sendiri. Kamu tidak perlu memberi `SqliteSaver` ke variabel `graph` di `graph.py`. Variabel `graph = build_graph()` tetap tanpa checkpointer.

## Langkah 4: streaming progres tiap langkah

Dengan `graph.stream`, setiap node mengirim update begitu selesai. Ini yang dipakai UI untuk menampilkan progres. Simpan skrip contoh ini sebagai `stream_progress.py`.

**File: `stream_progress.py`**

```python
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver

from kpr_copilot.graph import build_graph

conn = sqlite3.connect("review.sqlite", check_same_thread=False)
graph = build_graph(checkpointer=SqliteSaver(conn))
config = {"configurable": {"thread_id": "berkas-stream"}}

for chunk in graph.stream(
    {"application_dir": "data/berkas/kasus-01"},
    config,
    stream_mode="updates",
):
    for name, update in chunk.items():
        if name == "__interrupt__":
            print(name, "menunggu Analis")
        else:
            print(name, list(update.keys()))

conn.close()
```

Hasilnya kurang lebih:

```text
prepare ['extracted', 'income', ...]
read_document ['extracted']
read_document ['extracted']
...
check_documents ['findings']
credit_history ['existing_installments', 'max_collectibility', 'findings']
income ['income', 'findings']
collateral ['findings']
calculate ['mortgage_installment', 'dsr', 'ltv']
determine_recommendation ['recommendation']
write_memo ['memo']
__interrupt__ menunggu Analis
```

Urutan tiga subgraph bisa berbeda. Itu wajar karena ketiganya berjalan paralel. Jika kamu memakai `stream_mode="values"`, setiap chunk berisi seluruh state setelah langkah itu. Mode `updates` lebih ringkas untuk menampilkan nama langkah.

Saat resume dengan `graph.stream(Command(resume=...), config, stream_mode="updates")`, kamu melihat langkah `check_documents`, tiga subgraph, `calculate`, `determine_recommendation`, `write_memo`, lalu `__interrupt__` lagi (untuk koreksi) atau `close_memo` (untuk Keputusan).

## Jalankan dan periksa ticket 05

Test otomatis di `tests/` belum diperbarui ke nama bahasa Inggris yang baru. Periksa secara manual lewat skrip di atas atau LangGraph Studio.

### Kasus yang dijalankan

Cukup `data/berkas/kasus-01`. Ticket 05 menguji alur review, bukan aturan per berkas.

| Tahap | `income` | `dsr` (kira-kira) | Kode di `findings` | `recommendation` |
| --- | --- | --- | --- | --- |
| Sebelum koreksi | `25000000` | `0.3151` | kosong | `eligible` |
| Setelah `net_salary` dikoreksi ke `20000000` | `20000000` | `0.3939` | `SALARY_MISMATCH` | `needs_data` |

### Hasil yang harus benar

- `graph.invoke` pertama berhenti. Hasilnya memuat `__interrupt__` dengan payload berisi `memo`, `recommendation`, dan `extracted`. `decision` masih `None`.
- Resume koreksi mengubah `extracted`, menambah satu item di `correction_history` dengan `document`, `field`, `old`, `new`, dan `reason`.
- Setelah koreksi, `findings` tidak berisi duplikat. Temuan dihitung ulang dari `extracted` baru.
- PDF tidak dibaca lagi saat koreksi. Jika kamu memakai LLM tiruan yang mencatat panggilan `with_structured_output`, daftarnya tidak bertambah.
- Graph berhenti lagi di `review` setelah koreksi. Analis bisa mengoreksi beberapa kali sebelum memutuskan.
- Resume Keputusan mengisi `decision` dengan `decision`, `reason`, dan `recommendation`. Memo final memuat baris `Keputusan Analis: ... Alasan: ...`.
- Dengan `SqliteSaver`, state review masih bisa dilanjutkan setelah koneksi ditutup dan dibuka lagi.
- `graph.stream(..., stream_mode="updates")` menampilkan nama node yang selesai, lalu `__interrupt__`.

Kamu juga bisa mencoba lewat LangGraph Studio dengan `langgraph dev`. Pilih graph `kpr`, isi input `{"application_dir": "data/berkas/kasus-01"}`, dan graph akan berhenti di `review`. Panel interrupt di Studio menampilkan payload. Isi resume dengan JSON yang sesuai, misalnya:

```json
{"action": "decide", "decision": "approved", "reason": "Sesuai rekomendasi."}
```

## Kesalahan umum

- `GraphInterrupt` muncul tanpa bisa dilanjutkan: graph tidak punya checkpointer, atau kamu memanggil `build_graph()` tanpa checkpointer di skrip lokal. Berikan `checkpointer=SqliteSaver(conn)` atau `InMemorySaver()`.
- Salah mengirim resume: memakai `input={"action": ...}` akan memulai input baru. Yang benar adalah `graph.invoke(Command(resume={...}), config)`.
- `findings` menjadi ganda setelah koreksi: `review` tidak memakai `Overwrite([])`. Reducer `operator.add` menyambung Temuan baru ke Temuan lama.
- Dokumen dibaca ulang setelah koreksi: `Command` mengarah ke `prepare` atau `read_document`. Arahkan ke `check_documents` supaya `extracted` dipakai ulang.
- `KeyError: 'document'` saat koreksi: format item koreksi salah. Setiap item wajib punya `document`, `field`, dan `value`.
- Error `ValueError: action must be ...`: nilai `action` bukan `"correct"` atau `"decide"`, atau resume tidak berisi dictionary.
- Analis mengoreksi field yang berada di dalam list, seperti satu transaksi mutasi: contoh di ticket ini hanya menangani field tingkat atas dokumen. Untuk field bersarang, perluas kode `review` sesuai kebutuhan.
- `sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread`: lupa `check_same_thread=False`.
- `OperationalError: database is locked`: ada dua proses yang menulis file SQLite yang sama. Tutup koneksi lama atau pakai file lain.
- Memo kehilangan teks LLM setelah Keputusan: `close_memo` menimpa `memo` dengan string baru. Pastikan ia menyambung `state.get("memo", "")` ditambah baris Keputusan, bukan mengganti.
- `ImportError: cannot import name 'Overwrite'`: impor `Overwrite` dari `langgraph.types`, bukan dari modul lain.
- Streaming error saat mencetak `update.keys()` untuk chunk `__interrupt__`: nilai `__interrupt__` adalah list, bukan dictionary. Periksa nama node lebih dulu seperti contoh di atas.

Setelah ticket 05, graph sudah bisa berhenti, dikoreksi, dan diberi Keputusan. Ticket 06 menambah cabang what-if dari checkpoint.
