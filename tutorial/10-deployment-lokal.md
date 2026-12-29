# 10: Deployment lokal

## Tujuan

Di ticket 10, semua graph berjalan di server lokal `langgraph dev`. Graph dipanggil lewat LangGraph SDK dari skrip Python. Analis bisa melihat progres tiap langkah, melanjutkan review, bertanya lewat graph `qa`, dan mengirim dua pesan berturut-turut. Untuk pesan saat proses masih berjalan, proyek ini memilih satu strategi double texting: `enqueue`.

Yang kamu lakukan di ticket ini:

- Mendaftarkan tiga graph di `langgraph.json`: `kpr`, `qa`, dan `rules`.
- Memasang paket proyek dengan `pip install -e .`.
- Menjalankan `langgraph dev`.
- Menulis skrip SDK untuk streaming, resume, dan double texting.
- Menguji dan menjelaskan pilihan `multitask_strategy="enqueue"`.

## Konsep dari academy

Buka notebook ini saat membaca:

- `module-6/connecting.ipynb`: membuat client SDK, thread, dan run.
- `module-6/creating.ipynb`: `client.runs.create()` dan `client.runs.join()`. Run dimulai tanpa menunggu selesai.
- `module-6/assistant.ipynb`: daftar assistant dan graph yang tersedia di server.
- `module-6/double-texting.ipynb`: empat pilihan `multitask_strategy`: `reject`, `enqueue`, `interrupt`, dan `rollback`.
- `module-6/deployment/langgraph.json`: mendaftarkan graph untuk server.
- `module-3/learning/streaming-interruption.md` bagian 8 dan 9: membaca interrupt dan streaming lewat SDK.

Istilah baru yang kamu pakai:

- Server: proses yang menjalankan graph di belakang HTTP API. `langgraph dev` menjalankan server lokal.
- SDK: library `langgraph_sdk`. `get_client(url=...)` membuat client. Client mengirim permintaan ke server.
- Thread: wadah state dan riwayat checkpoint di server. `client.threads.create()` membuat thread baru.
- Run: satu eksekusi graph pada satu thread. `client.runs.create()` memulai run. `client.runs.stream()` memulai run dan menerima event. `client.runs.join()` menunggu run selesai.
- Assistant: graph yang terdaftar di server. ID-nya bisa berupa nama graph, seperti `"kpr"`, `"qa"`, atau `"rules"`.
- Double texting: dua pesan atau dua run pada satu thread ketika run pertama belum selesai. `multitask_strategy` menentukan nasib run kedua.

Di server, `graph.invoke` tidak dipanggil langsung. Client mengirim input atau perintah resume ke server. Server memilih checkpointer dan Store sendiri. Karena itu, graph yang didaftarkan di `langgraph.json` tidak boleh dikompilasi dengan checkpointer SQLite lokal. Variabel `graph = build_graph()`, `qa_graph = build_qa_graph()`, dan `rules_graph = build_rules_graph()` sudah benar: ketiganya tanpa checkpointer dan tanpa store. Server mengisi keduanya.

## Langkah 1: `langgraph.json` untuk tiga graph

Ganti isi `langgraph.json` di root proyek dengan kode ini.

**File: `langgraph.json`**

```json
{
  "dependencies": ["."],
  "graphs": {
    "kpr": "kpr_copilot.graph:graph",
    "qa": "kpr_copilot.qa:qa_graph",
    "rules": "kpr_copilot.rules:rules_graph"
  },
  "env": "./.env",
  "python_version": "3.13"
}
```

Bentuk `"kpr_copilot.graph:graph"` adalah bentuk modul, bukan path file. Artinya: modul Python `kpr_copilot.graph`, lalu variabel `graph` di dalamnya. Bentuk path file seperti `"./src/kpr_copilot/graph.py:graph"` tidak cocok untuk paket yang memakai impor relatif seperti `from .context import Context`. Server akan memberi error `ImportError: attempted relative import with no known parent package`.

Supaya modul `kpr_copilot` bisa diimpor server, paket proyek harus terpasang dalam mode editable. Di tutorial 01 kamu sudah menjalankan perintah ini. Jika belum, jalankan sekali dari root proyek dengan venv aktif:

```powershell
cd C:\coding\BTN\kpr-copilot
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
```

Di bash:

```bash
cd /c/coding/BTN/kpr-copilot
source .venv/Scripts/activate
python -m pip install -e .
```

Perintah ini membaca `pyproject.toml`. Bagian `[tool.setuptools.packages.find]` dengan `where = ["src"]` membuat paket `kpr_copilot` dikenali. Setelah itu, Python di venv bisa mengimpor `kpr_copilot` dari folder mana pun. Jika kamu mengubah nama variabel di file graph, ubah juga `langgraph.json`.

File `.env` dibaca karena `"env": "./.env"`. Salin dari `.env.example` jika belum ada. Isi kunci milikmu. Jangan pakai kunci asli di `.env.example`, dan jangan kirim `.env` ke git.

## Langkah 2: menjalankan `langgraph dev`

Dari root proyek, jalankan:

```powershell
langgraph dev
```

Atau tanpa membuka browser otomatis:

```powershell
langgraph dev --no-browser
```

Untuk mematikan reload otomatis saat mengubah file, tambahkan `--no-reload`. Untuk memakai port lain, tambahkan `--port 8123` lalu sesuaikan URL di skrip SDK.

Saat server siap, terminal menampilkan alamat API `http://127.0.0.1:2024` dan alamat Studio. Di log, kamu melihat ketiga graph diimpor:

```text
Importing graph ... graph_id=kpr
Importing graph ... graph_id=qa
Importing graph ... graph_id=rules
Application started up ...
```

Buka Studio di browser jika mau. Pilih graph `kpr`, `qa`, atau `rules` di panel. Pilih graph `kpr`, isi:

```json
{"application_dir": "data/berkas/kasus-01"}
```

Graph berhenti di `review`. Panel interrupt menampilkan `memo`, `recommendation`, dan `extracted`. Lanjutkan dengan resume JSON, misalnya:

```json
{"action": "decide", "decision": "approved", "reason": "Sesuai rekomendasi."}
```

Catatan penting tentang penyimpanan server lokal: `langgraph dev` memakai checkpointer dan Store di memori server. Data hilang saat server dihentikan. Ini berbeda dari `SqliteSaver` di ticket 05 yang menyimpan ke file. Untuk belajar dan mencoba UI, penyimpanan di memori sudah cukup. Kontrak proyek memakai penyimpanan server sendiri untuk `langgraph dev`.

## Langkah 3: skrip SDK

Buat skrip sementara `sdk_contoh.py` di root proyek. Skrip ini menjalankan empat hal:

1. Menjalankan graph `kpr` lewat SDK sampai berhenti di review, lalu membaca state.
2. Menanyakan hasil itu ke graph `qa` di thread lain.
3. Melanjutkan review graph `kpr` dengan `command={"resume": ...}`.
4. Mengirim dua pesan ke graph `qa` pada satu thread dengan `multitask_strategy="enqueue"`.

Jalankan dengan server masih hidup di terminal lain. Simpan skrip ini sebagai `sdk_contoh.py`.

**File: `sdk_contoh.py`**

```python
"""Example of calling the graphs through the LangGraph SDK."""

import asyncio

from langgraph_sdk import get_client

URL = "http://127.0.0.1:2024"
FOLDER = "data/berkas/kasus-01"


async def main():
    client = get_client(url=URL)

    # 1. Run kpr until it stops at review.
    thread = await client.threads.create()
    tid = thread["thread_id"]
    async for chunk in client.runs.stream(
        tid,
        "kpr",
        input={"application_dir": FOLDER},
        stream_mode="updates",
    ):
        if chunk.event == "updates" and "__interrupt__" in chunk.data:
            print("kpr berhenti menunggu Analis")
    state = await client.threads.get_state(tid)
    result = state["values"]
    print("rekomendasi:", result.get("recommendation"))

    # 2. Question answering in another thread uses the result.
    thread_qa = await client.threads.create()
    tid_qa = thread_qa["thread_id"]
    answers = []
    async for chunk in client.runs.stream(
        tid_qa,
        "qa",
        input={
            "messages": [
                {
                    "role": "user",
                    "content": "Berapa DSR berkas ini? Sebutkan temuan utamanya.",
                }
            ],
            "result": result,
        },
        stream_mode="updates",
    ):
        if chunk.event == "updates":
            for message in chunk.data.get("call_model", {}).get("messages", []):
                if message.get("type") == "ai" and message.get("content"):
                    answers.append(message["content"])
    print("jawaban qa:", answers[-1] if answers else "(kosong)")

    # 3. Resume the kpr review with a Decision.
    async for chunk in client.runs.stream(
        tid,
        "kpr",
        command={
            "resume": {
                "action": "decide",
                "decision": "approved",
                "reason": "Sesuai rekomendasi.",
            }
        },
        stream_mode="updates",
    ):
        pass
    state = await client.threads.get_state(tid)
    print("keputusan:", state["values"].get("decision"))

    # 4. Double texting: the second message arrives while the first run is still running.
    thread_dt = await client.threads.create()
    tid_dt = thread_dt["thread_id"]
    run1 = await client.runs.create(
        tid_dt,
        "qa",
        input={
            "messages": [{"role": "user", "content": "Apa temuan berkas ini?"}],
            "result": result,
        },
    )
    run2 = await client.runs.create(
        tid_dt,
        "qa",
        input={
            "messages": [{"role": "user", "content": "Lalu, berapa LTV-nya?"}],
            "result": result,
        },
        multitask_strategy="enqueue",
    )
    status1 = (await client.runs.get(tid_dt, run1["run_id"]))["status"]
    status2 = (await client.runs.get(tid_dt, run2["run_id"]))["status"]
    print("status awal:", status1, status2)
    await client.runs.join(tid_dt, run2["run_id"])
    state_dt = await client.threads.get_state(tid_dt)
    for message in state_dt["values"]["messages"]:
        if message.get("type") == "human":
            print("pesan Analis:", message["content"])
    print(
        "status akhir:",
        (await client.runs.get(tid_dt, run1["run_id"]))["status"],
        (await client.runs.get(tid_dt, run2["run_id"]))["status"],
    )


if __name__ == "__main__":
    asyncio.run(main())
```

Cara membaca skrip ini:

1. `get_client(url=URL)` membuat client async. Semua panggilan memakai `await`.
2. `threads.create()` membuat thread baru. `thread["thread_id"]` dipakai di setiap panggilan berikutnya.
3. `runs.stream(...)` mengembalikan event demi event. `chunk.event` bisa bernilai `metadata`, `updates`, `values`, `messages`, atau `end`. `chunk.data` berisi isi event. Pada mode `updates`, data adalah update node, sama seperti `graph.stream` lokal.
4. Saat graph berhenti di `interrupt()`, event `updates` memuat key `__interrupt__`. Setelah run selesai, state lengkap dibaca dengan `threads.get_state(tid)`. Hasilnya dictionary Python, bukan objek `StateSnapshot`. Nilainya ada di `state["values"]`.
5. Resume dikirim dengan parameter `command={"resume": ...}`, bukan lewat `input`. Bentuk isinya sama dengan `Command(resume=...)` lokal: `{"action": "decide", ...}` atau `{"action": "correct", ...}`.
6. Graph `qa` dipanggil di thread terpisah. `result` adalah snapshot state `kpr` yang dibaca di langkah 1. Graph `qa` hanya membaca `result`.
7. `runs.create(...)` mulai run tanpa menunggu. Dua panggilan berturut-turut mengirim dua pesan ke thread yang sama. Run kedua memakai `multitask_strategy="enqueue"`.

Kamu juga bisa memakai `stream_mode="values"` untuk menerima state lengkap, atau `stream_mode=["updates", "messages"]` untuk melihat token model. Untuk menampilkan progres langkah, mode `updates` paling ringkas.

## Strategi double texting yang dipilih

Saat run pertama masih berjalan dan pesan kedua datang, ada empat pilihan di `multitask_strategy`:

| Nilai | Perilaku | Cocok untuk |
| --- | --- | --- |
| `reject` | Run kedua ditolak dengan error selama run pertama aktif. | Operasi mahal yang tidak boleh ganda. |
| `enqueue` | Run kedua menunggu di antrean sampai run pertama selesai. | Pertanyaan berurutan yang keduanya perlu dijawab. |
| `interrupt` | Run pertama dihentikan, hasil sementara disimpan, lalu run kedua diproses. | Pesan baru menggantikan pekerjaan lama. |
| `rollback` | Run pertama dibatalkan dan dihapus, state dikembalikan, lalu run kedua diproses. | Pesan baru membatalkan pekerjaan lama sepenuhnya. |

Proyek ini memilih **`enqueue`** untuk graph `qa`. Alasannya:

1. Tanya jawab hanya membaca data. Tidak ada efek samping yang perlu dibatalkan. Menghentikan atau membuang jawaban pertama tidak memberi keuntungan.
2. Analis biasanya mengirim pertanyaan lanjutan, misalnya "Apa temuan utamanya?" lalu "Berapa LTV-nya?". Kedua pertanyaan layak dijawab, berurutan.
3. Dengan `enqueue`, tidak ada pertanyaan yang hilang dan tidak ada error yang membingungkan. Analis cukup menunggu jawaban muncul berurutan.
4. `reject` membuat pesan kedua gagal. `interrupt` bisa memotong jawaban pertama di tengah jalan. `rollback` membuang pekerjaan yang sudah dilakukan. Ketiganya tidak cocok untuk percakapan baca-saja.

Jangan tertukar antara dua hal bernama "interrupt":

- `interrupt()` di dalam graph (ticket 05 dan 08) adalah fungsi LangGraph yang menghentikan node dan menunggu resume manusia.
- `multitask_strategy="interrupt"` adalah pengaturan server untuk run baru pada thread yang masih sibuk.

Graph `kpr` yang sedang berhenti di review tidak perlu double texting. Untuk berkas baru, buat thread baru. Untuk berkas yang sama, lanjutkan review dengan `command={"resume": ...}`.

Hasil yang diharapkan dari langkah 4 saat run pertama masih aktif: status run pertama `running`, status run kedua `pending` atau `queued`. Setelah `runs.join` pada run kedua, keduanya berstatus `success`. Pesan Analis muncul berurutan: pertanyaan pertama lalu pertanyaan kedua. Jika model sangat cepat sehingga run pertama sudah selesai sebelum run kedua dibuat, keduanya tetap selesai berurutan. Inti strategi `enqueue` tetap sama: run kedua tidak pernah berjalan bersamaan dengan run pertama pada thread yang sama.

## Jalankan dan periksa ticket 10

Test otomatis di `tests/` belum diperbarui ke nama bahasa Inggris yang baru. Periksa server lokal dan skrip SDK secara manual. Cukup `data/berkas/kasus-01`, karena ticket ini menguji server, bukan aturan.

### Lewat server lokal

1. Pastikan `.env` sudah berisi kunci OpenRouter dan `python -m pip install -e .` sudah pernah dijalankan.
2. Jalankan `langgraph dev` dari root proyek. Tunggu sampai log menampilkan `Application started up`.
3. Di terminal lain, dengan venv aktif, jalankan `python sdk_contoh.py`.
4. Kamu melihat rekomendasi, jawaban qa, keputusan, status run, dan dua pesan Analis.
5. Hentikan server dengan `Ctrl+C`.

Hal yang harus benar:

- Tiga graph muncul di log: `kpr`, `qa`, `rules`.
- `kpr` berhenti di review. State di `threads.get_state` memuat `memo`, `recommendation`, dan `extracted`.
- Resume dengan `command={"resume": ...}` mengisi `decision` dan menambahkan baris Keputusan ke memo.
- Graph `qa` menjawab dengan memakai `result` dari thread `kpr`. Keputusan di thread `kpr` tidak berubah karena tanya jawab.
- `rules` bisa dipanggil lewat SDK. Saat berhenti, `state["tasks"][0]["interrupts"][0]["value"]` berisi `proposals`. Resume dengan `command={"resume": {"approve": true}}` menyimpan aturan ke Store server. Graph `kpr` berikutnya mencatat aturan itu di `applied_rules`.
- Dua run `qa` dengan `enqueue` selesai sukses dan pesan Analis tersimpan berurutan.
- Refresh halaman Studio tidak menghilangkan thread, karena state ada di checkpointer server selama server hidup.

## Kesalahan umum

- `ImportError: attempted relative import with no known parent package`: `langgraph.json` masih memakai path file untuk paket berimpor relatif. Ganti ke bentuk modul `"kpr_copilot.graph:graph"` dan jalankan `python -m pip install -e .` dari root proyek.
- `ModuleNotFoundError: No module named 'kpr_copilot'`: paket belum dipasang editable, atau server dijalankan dari folder yang salah. Jalankan `pip install -e .` dengan venv yang sama, lalu mulai ulang `langgraph dev`.
- Graph tidak muncul di daftar: nama file atau nama variabel di `langgraph.json` salah. Pastikan variabel `graph`, `qa_graph`, dan `rules_graph` ada di modul yang ditunjuk.
- `KeyError: 'OPENROUTER_API_KEY'`: `.env` belum dibuat atau belum diisi. `langgraph.json` memuat `./.env`, tetapi untuk skrip Python biasa kamu tetap perlu mengisi environment terminal atau memakai `Context(llm=...)`.
- Port 2024 sudah dipakai: hentikan server lain, atau jalankan `langgraph dev --port 8123` dan ubah `URL` di skrip SDK.
- State atau aturan hilang setelah server dimulai ulang: server lokal memakai penyimpanan di memori. Jangan mengharapkan data bertahan antar-restart.
- `404` atau `Graph not found`: ID graph pada panggilan SDK tidak cocok dengan key di `langgraph.json`. Pakai `"kpr"`, `"qa"`, atau `"rules"`.
- Resume tidak bekerja: memakai parameter `input` untuk resume. Gunakan `command={"resume": ...}`.
- `TypeError: object ... has no attribute ...` saat membaca state: di SDK, `threads.get_state` mengembalikan dictionary. Baca lewat `state["values"]`, bukan `state.values`. Sebaliknya, di lokal `graph.get_state(config)` mengembalikan `StateSnapshot`, dan isinya dibaca lewat `.values`.
- Menjalankan `skrip.py` berisi `await` tanpa `asyncio.run`: di notebook, `await` bisa ditulis langsung. Di file `.py`, bungkus dalam `async def main()` lalu panggil `asyncio.run(main())`.
- `httpx` error karena server belum siap: tunggu log `Application started up` sebelum menjalankan skrip SDK.
- Double texting memakai `reject` lalu run kedua error: itu perilaku `reject`. Proyek ini memilih `enqueue`.
- `enqueue` tetapi pesan tidak berurutan: kamu memakai `thread_id` berbeda untuk dua run, atau run pertama dan kedua ke graph berbeda. Double texting hanya berlaku untuk thread yang sama.
- Mengira `multitask_strategy="interrupt"` sama dengan `interrupt()`: dua hal berbeda. Satu pengaturan server untuk run bersamaan, satu fungsi di dalam node graph.
- Skrip SDK menggantung setelah `runs.create`: `create()` tidak menunggu selesai. Panggil `runs.join(thread_id, run_id)` atau pakai `runs.stream(...)` untuk menunggu dan melihat progres.

Setelah ticket 10, proyek punya tiga graph yang berjalan di server lokal, bisa dipanggil lewat SDK, dan punya perilaku jelas untuk pesan yang datang saat graph masih bekerja.
