"""UI web sederhana KPR Copilot (Streamlit).

Jalankan dari root proyek:
    streamlit run ui/app.py

Mode demo tanpa API key:
    KPR_FAKE_LLM=1 streamlit run ui/app.py
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import importlib.util

if importlib.util.find_spec("kpr_copilot") is None:
    _src = ROOT / "src"
    if _src.is_dir() and str(_src) not in sys.path:
        sys.path.insert(0, str(_src))

import streamlit as st

st.set_page_config(page_title="KPR Copilot", page_icon="🏠", layout="wide")

try:
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.store.sqlite import SqliteStore
    from langgraph.types import Command

    from kpr_copilot.aturan import build_aturan_graph
    from kpr_copilot.context import Context
    from kpr_copilot.graph import build_graph
    from kpr_copilot.tanya import build_tanya_graph
    from kpr_copilot.whatif import what_if
except ModuleNotFoundError as exc:
    modul = exc.name or ""
    st.title("KPR Copilot")
    if modul == "kpr_copilot" or modul.startswith("kpr_copilot."):
        st.error(
            "Paket `kpr_copilot` belum ada. Pemilik proyek perlu menulis `src/kpr_copilot/` "
            "mengikuti tutorial 01 sampai 08 lebih dulu."
        )
        st.markdown(
            "1. Tulis kode graph di `src/kpr_copilot/` mengikuti `tutorial/01-memo-pertama.md` "
            "sampai `tutorial/08-aturan-analis.md`.\n"
            "2. Pasang paket dengan `python -m pip install -e .`, atau atur `PYTHONPATH=src`.\n"
            "3. Muat ulang halaman ini."
        )
    else:
        st.error(f"Paket Python `{modul}` belum terpasang. Jalankan `python -m pip install -r requirements.txt`.")
    st.stop()

from ui.demo import FakeAturanLLM, FakeLLM, FakeTanyaLLM, muat_kunci

BERKAS_DIR = ROOT / "data" / "berkas"
KUNCI_DIR = ROOT / "data" / "kunci"
DB_PATH = ROOT / "ui" / ".state" / "kpr_ui.sqlite"
NAMESPACE_ATURAN = ("aturan_analis",)
DOKUMEN = ["formulir.pdf", "slip_gaji.pdf", "mutasi.pdf", "riwayat_kredit.pdf", "appraisal.pdf"]
MODE_PALSU = os.environ.get("KPR_FAKE_LLM", "").strip().lower() in ("1", "true", "yes", "on")

LABEL_NODE = {
    "siapkan": "Menyiapkan state",
    "baca_dokumen": "Membaca dokumen secara paralel",
    "cek_dokumen": "Memeriksa dokumen hilang",
    "pendapatan": "Menghitung pendapatan",
    "riwayat_kredit": "Memeriksa Riwayat Kredit",
    "agunan": "Memeriksa agunan",
    "hitung": "Menghitung DSR dan LTV",
    "tentukan_rekomendasi": "Menentukan Rekomendasi",
    "tulis_memo": "Menulis Memo Kredit",
    "review": "Menunggu review Analis",
    "tutup_memo": "Menutup memo dengan Keputusan",
    "panggil_model": "Model menjawab",
    "tools": "Memakai tool",
    "ringkas": "Meringkas percakapan",
    "usulkan": "Mengusulkan Aturan Analis",
    "konfirmasi": "Menunggu konfirmasi aturan",
    "simpan": "Menyimpan Aturan Analis",
    "__interrupt__": "Menunggu review Analis",
}

REKOMENDASI_LABEL = {
    "layak": "layak",
    "perlu_data": "perlu data tambahan",
    "tidak_layak": "tidak layak",
}


@st.cache_resource
def sumber_persisten():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn_ckpt = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=30)
    checkpointer = SqliteSaver(conn_ckpt)
    checkpointer.setup()
    conn_ckpt.commit()
    conn_store = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=30)
    store = SqliteStore(conn_store)
    store.setup()
    conn_store.commit()
    return checkpointer, store


@st.cache_resource
def graph_kpr():
    checkpointer, store = sumber_persisten()
    return build_graph(checkpointer=checkpointer, store=store)


@st.cache_resource
def graph_tanya():
    checkpointer, _ = sumber_persisten()
    return build_tanya_graph(checkpointer=checkpointer)


@st.cache_resource
def graph_aturan():
    checkpointer, store = sumber_persisten()
    return build_aturan_graph(checkpointer=checkpointer, store=store)


def config_thread(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def persen(nilai) -> str:
    if nilai is None:
        return "-"
    try:
        return f"{float(nilai) * 100:.2f}%"
    except (TypeError, ValueError):
        return str(nilai)


def rupiah(nilai) -> str:
    if nilai is None:
        return "-"
    try:
        return "Rp " + f"{int(round(float(nilai))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(nilai)


def angka(nilai) -> str:
    if nilai is None:
        return "-"
    return f"{nilai} ({persen(nilai)})"


def buat_context(kasus: str) -> Context:
    if MODE_PALSU:
        kunci = muat_kunci(KUNCI_DIR / f"{kasus}.json")
        return Context(llm=FakeLLM(kunci))
    return Context()


def buat_context_tanya() -> Context:
    if MODE_PALSU:
        return Context(llm=FakeTanyaLLM())
    return Context()


def buat_context_aturan() -> Context:
    if MODE_PALSU:
        return Context(llm=FakeAturanLLM())
    return Context()


def parse_nilai(teks: str):
    teks = teks.strip()
    if not teks:
        raise ValueError("Nilai baru wajib diisi.")
    try:
        return json.loads(teks)
    except json.JSONDecodeError:
        return teks


def render_progres(baris: list[str]) -> str:
    ringkas: list[list] = []
    for item in baris:
        if ringkas and ringkas[-1][0] == item:
            ringkas[-1][1] += 1
        else:
            ringkas.append([item, 1])
    return "\n".join(
        f"- ✓ {label}" + (f" ×{jumlah}" if jumlah > 1 else "")
        for label, jumlah in ringkas
    )


def jalankan_dengan_progres(kunci_progres, app_graph, payload, config, context, judul: str) -> bool:
    baris: list[str] = []
    with st.status(judul, expanded=True) as status:
        log = st.empty()
        try:
            for chunk in app_graph.stream(
                payload, config, context=context, stream_mode="updates", subgraphs=False
            ):
                if isinstance(chunk, tuple) and len(chunk) == 2 and isinstance(chunk[1], dict):
                    update = chunk[1]
                else:
                    update = chunk
                if not isinstance(update, dict):
                    continue
                for node in update:
                    if node == "__interrupt__":
                        baris.append("Menunggu review Analis")
                    else:
                        baris.append(LABEL_NODE.get(node, node))
                    log.markdown(render_progres(baris))
        except Exception as exc:
            status.update(label="Gagal", state="error")
            st.session_state[f"galat_{kunci_progres}"] = str(exc)
            return False
        label_selesai = "Menunggu review Analis" if "Menunggu review Analis" in baris else "Selesai"
        status.update(label=label_selesai, state="complete")
    st.session_state[f"progres_{kunci_progres}"] = baris
    return True


def render_temuan(temuan: list[dict]) -> None:
    if not temuan:
        st.success("Tidak ada Temuan.")
        return
    for t in temuan:
        with st.container(border=True):
            st.markdown(f"**{t.get('kode')}** — {t.get('pesan')}")
            st.caption(f"Dokumen: {t.get('dokumen')}")
            bukti = t.get("bukti") or []
            if bukti:
                st.markdown("\n".join(f"- {b}" for b in bukti))


def render_ringkasan(snapshot) -> None:
    values = snapshot.values or {}
    if not values:
        return
    rekomendasi = values.get("rekomendasi") or "-"
    keputusan = values.get("keputusan")

    if rekomendasi == "layak":
        st.success(f"Rekomendasi: {REKOMENDASI_LABEL.get(rekomendasi, rekomendasi)}")
    elif rekomendasi == "tidak_layak":
        st.error(f"Rekomendasi: {REKOMENDASI_LABEL.get(rekomendasi, rekomendasi)}")
    else:
        st.warning(f"Rekomendasi: {REKOMENDASI_LABEL.get(rekomendasi, rekomendasi)}")

    if keputusan:
        st.info(
            f"Keputusan Analis: **{keputusan.get('keputusan')}**. "
            f"Alasan: {keputusan.get('alasan') or '-'}"
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("DSR", persen(values.get("dsr")), help="Rasio cicilan terhadap penghasilan. Batas contoh 40%.")
    c2.metric("LTV", persen(values.get("ltv")), help="Pinjaman dibagi nilai appraisal. Batas contoh 90%.")
    c3.metric("Cicilan KPR", rupiah(values.get("cicilan_kpr")), help="Cicilan bulanan dengan bunga anuitas.")
    c4.metric("Penghasilan terverifikasi", rupiah(values.get("penghasilan")))

    st.caption(
        f"DSR: {angka(values.get('dsr'))} · LTV: {angka(values.get('ltv'))} · "
        f"Cicilan lama: {rupiah(values.get('cicilan_lama'))}"
    )

    st.subheader("Temuan")
    render_temuan(values.get("temuan") or [])

    aturan_dipakai = values.get("aturan_dipakai") or []
    if aturan_dipakai:
        st.subheader("Aturan Analis yang dipakai")
        st.markdown("\n".join(f"- {a}" for a in aturan_dipakai))

    st.subheader("Memo Kredit")
    memo = values.get("memo") or ""
    with st.container(border=True):
        st.markdown(memo if memo.strip() else "_Memo belum ada._")

    riwayat = values.get("riwayat_koreksi") or []
    if riwayat:
        st.subheader("Riwayat koreksi")
        st.dataframe(
            [
                {
                    "dokumen": r.get("dokumen"),
                    "field": r.get("field"),
                    "lama": json.dumps(r.get("lama"), ensure_ascii=False, default=str),
                    "baru": json.dumps(r.get("baru"), ensure_ascii=False, default=str),
                    "alasan": r.get("alasan") or "-",
                }
                for r in riwayat
            ],
            hide_index=True,
        )

    ekstraksi = values.get("ekstraksi") or {}
    if ekstraksi:
        with st.expander("Data ekstraksi dan dokumen sumber"):
            st.json(ekstraksi, expanded=False)


def render_review(kasus: str, snapshot, config: dict) -> None:
    graph = graph_kpr()
    values = snapshot.values or {}
    ekstraksi = values.get("ekstraksi") or {}
    dokumen_ada = [nama for nama, isi in ekstraksi.items() if isinstance(isi, dict)]

    st.divider()
    st.subheader("Review Analis")
    st.caption(
        "Agen berhenti sebelum memo final. Periksa draft, koreksi angka yang salah baca, "
        "lalu ambil Keputusan. Koreksi memicu hitung ulang tanpa membaca PDF lagi."
    )

    kiri, kanan = st.columns(2)
    with kiri:
        st.markdown("**Koreksi angka**")
        if dokumen_ada:
            dok = st.selectbox(
                "Dokumen", dokumen_ada, key=f"koreksi_dok_{kasus}"
            )
            data_dok = ekstraksi.get(dok) or {}
            fields = list(data_dok.keys())
            field = st.selectbox(
                "Field", fields, key=f"koreksi_field_{kasus}_{dok}"
            )
            st.caption(
                "Nilai sekarang: "
                + json.dumps(data_dok.get(field), ensure_ascii=False, default=str)[:400]
            )
            with st.form("form_koreksi"):
                nilai_teks = st.text_input(
                    "Nilai baru",
                    key=f"koreksi_nilai_{kasus}_{dok}_{field}",
                    help="Tulis angka, teks, atau JSON. Contoh: 25000000",
                )
                alasan_k = st.text_input("Alasan koreksi (opsional)", key="koreksi_alasan")
                kirim_k = st.form_submit_button("Kirim koreksi")
            if kirim_k:
                try:
                    nilai = parse_nilai(nilai_teks)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    ok = jalankan_dengan_progres(
                        kasus,
                        graph,
                        Command(
                            resume={
                                "aksi": "koreksi",
                                "koreksi": [{"dokumen": dok, "field": field, "nilai": nilai}],
                                "alasan": alasan_k.strip(),
                            }
                        ),
                        config,
                        buat_context(kasus),
                        "Menghitung ulang setelah koreksi...",
                    )
                    if ok or st.session_state.get(f"galat_{kasus}"):
                        st.rerun()
        else:
            st.info("Data ekstraksi tidak tersedia untuk dikoreksi.")

    with kanan:
        st.markdown("**Keputusan Analis**")
        with st.form("form_keputusan"):
            kep = st.radio(
                "Keputusan",
                ["disetujui", "ditolak"],
                horizontal=True,
                key=f"keputusan_pilih_{kasus}",
            )
            alasan_p = st.text_area("Alasan Keputusan", key="keputusan_alasan")
            kirim_p = st.form_submit_button("Kirim Keputusan", type="primary")
        if kirim_p:
            if not alasan_p.strip():
                st.error("Alasan Keputusan wajib diisi.")
            else:
                ok = jalankan_dengan_progres(
                    kasus,
                    graph,
                    Command(
                        resume={
                            "aksi": "putuskan",
                            "keputusan": kep,
                            "alasan": alasan_p.strip(),
                        }
                    ),
                    config,
                    buat_context(kasus),
                    "Menyimpan Keputusan...",
                )
                if ok or st.session_state.get(f"galat_{kasus}"):
                    st.rerun()


def render_whatif(kasus: str, config: dict) -> None:
    graph = graph_kpr()
    snapshot = graph.get_state(config)
    formulir = ((snapshot.values or {}).get("ekstraksi") or {}).get("formulir") if snapshot.values else None
    if not formulir:
        st.info("Jalankan agen untuk berkas ini lebih dulu. What-if butuh ekstraksi formulir.")
        return

    st.caption(
        "Coba tenor atau uang muka lain. What-if membuat thread baru dari checkpoint. "
        "Berkas asli tidak berubah dan PDF tidak dibaca ulang."
    )
    c1, c2 = st.columns(2)
    harga_rumah = int(formulir.get("harga_rumah") or 0)
    dp_awal = max(0, harga_rumah - int(formulir.get("jumlah_pinjaman") or 0))
    tenor = c1.number_input(
        "Tenor (bulan)",
        min_value=1,
        max_value=600,
        step=1,
        value=int(formulir.get("tenor_bulan") or 180),
        key=f"wi_tenor_{kasus}",
    )
    uang_muka = c2.number_input(
        "Uang muka (rupiah)",
        min_value=0,
        max_value=max(harga_rumah, 0),
        step=1_000_000,
        value=min(dp_awal, max(harga_rumah, 0)),
        key=f"wi_dp_{kasus}",
    )
    if st.button("Hitung what-if", key=f"tombol_whatif_{kasus}"):
        try:
            with st.spinner("Menghitung cabang what-if..."):
                hasil = what_if(
                    graph,
                    config,
                    tenor_bulan=int(tenor),
                    uang_muka=int(uang_muka),
                    context=buat_context(kasus),
                )
        except Exception as exc:
            st.error(f"What-if gagal: {exc}")
        else:
            st.session_state[f"whatif_{kasus}"] = {
                "tenor": int(tenor),
                "uang_muka": int(uang_muka),
                "jumlah_pinjaman": (
                    (hasil.get("ekstraksi") or {}).get("formulir") or {}
                ).get("jumlah_pinjaman"),
                "dsr": hasil.get("dsr"),
                "ltv": hasil.get("ltv"),
                "cicilan_kpr": hasil.get("cicilan_kpr"),
                "rekomendasi": hasil.get("rekomendasi"),
                "temuan": hasil.get("temuan") or [],
                "memo": hasil.get("memo") or "",
            }
            st.rerun()

    wi = st.session_state.get(f"whatif_{kasus}")
    if wi:
        asli = snapshot.values or {}
        st.markdown(
            f"**Cabang what-if**: tenor {wi['tenor']} bulan, uang muka {rupiah(wi['uang_muka'])}, "
            f"jumlah pinjaman {rupiah(wi['jumlah_pinjaman'])}."
        )
        tabel = [
            {
                "Angka": "DSR",
                "Berkas asli": persen(asli.get("dsr")),
                "What-if": persen(wi.get("dsr")),
            },
            {
                "Angka": "LTV",
                "Berkas asli": persen(asli.get("ltv")),
                "What-if": persen(wi.get("ltv")),
            },
            {
                "Angka": "Cicilan KPR",
                "Berkas asli": rupiah(asli.get("cicilan_kpr")),
                "What-if": rupiah(wi.get("cicilan_kpr")),
            },
            {
                "Angka": "Rekomendasi",
                "Berkas asli": REKOMENDASI_LABEL.get(asli.get("rekomendasi"), asli.get("rekomendasi")),
                "What-if": REKOMENDASI_LABEL.get(wi.get("rekomendasi"), wi.get("rekomendasi")),
            },
        ]
        st.table(tabel)
        kode = ", ".join(t.get("kode", "") for t in wi.get("temuan") or []) or "tidak ada"
        st.markdown(f"**Temuan what-if**: {kode}")
        with st.expander("Memo what-if"):
            st.markdown(wi.get("memo") or "_Tidak ada memo._")
        st.caption("Thread asli tidak berubah. Riwayat berkas asli tetap utuh.")


def render_tanya(kasus: str) -> None:
    graph = graph_kpr()
    config = config_thread(f"ui-{kasus}")
    snapshot = graph.get_state(config)
    if not snapshot.values:
        st.info("Jalankan agen untuk berkas ini lebih dulu.")
        return

    if f"tanya_nonce_{kasus}" not in st.session_state:
        st.session_state[f"tanya_nonce_{kasus}"] = uuid.uuid4().hex
    nonce = st.session_state[f"tanya_nonce_{kasus}"]
    tcfg = config_thread(f"tanya-{kasus}-{nonce}")
    tgraph = graph_tanya()
    state_t = tgraph.get_state(tcfg)
    pesan = state_t.values.get("messages", []) if state_t.values else []

    if not pesan:
        st.caption("Tanya tentang Memo Kredit, angka, dan Temuan. Jawaban hanya membaca hasil berkas.")
    for m in pesan:
        if isinstance(m, HumanMessage):
            with st.chat_message("user"):
                st.write(m.content)
        elif isinstance(m, AIMessage) and m.content:
            with st.chat_message("assistant"):
                st.write(m.content)

    with st.form("form_tanya", clear_on_submit=True):
        pertanyaan = st.text_input(
            "Pertanyaan",
            placeholder="Contoh: Mengapa rekomendasinya tidak layak?",
            key="tanya_input",
        )
        tanya_klik = st.form_submit_button("Tanya")
    if tanya_klik:
        if not pertanyaan.strip():
            st.warning("Tulis pertanyaan dulu.")
        else:
            with st.spinner("Menjawab..."):
                try:
                    tgraph.invoke(
                        {
                            "messages": [HumanMessage(content=pertanyaan.strip())],
                            "hasil": dict(snapshot.values),
                        },
                        tcfg,
                        context=buat_context_tanya(),
                    )
                except Exception as exc:
                    st.error(f"Gagal menjawab: {exc}")
                else:
                    st.rerun()


def render_aturan() -> None:
    _, store = sumber_persisten()
    graph = graph_aturan()

    if "aturan_pesan" in st.session_state:
        st.success(st.session_state.pop("aturan_pesan"))
    if "galat_aturan" in st.session_state:
        st.error(st.session_state.pop("galat_aturan"))

    if "aturan_thread" not in st.session_state:
        st.session_state["aturan_thread"] = f"aturan-{uuid.uuid4().hex}"
    thread_id = st.session_state["aturan_thread"]
    config = config_thread(thread_id)

    st.markdown("**Aturan Analis yang tersimpan**")
    items = store.search(NAMESPACE_ATURAN, limit=100) if store is not None else []
    if not items:
        st.caption("Belum ada Aturan Analis.")
    for item in items:
        isi = (item.value or {}).get("content", "")
        kolom_isi, kolom_hapus = st.columns([5, 1])
        kolom_isi.write(isi)
        if kolom_hapus.button("Hapus", key=f"hapus_aturan_{item.key}"):
            store.delete(NAMESPACE_ATURAN, item.key)
            st.session_state["aturan_pesan"] = f"Aturan dihapus: {isi}"
            st.rerun()

    st.caption(
        "Aturan hanya memengaruhi cara agen membaca dan isi memo. "
        "Aturan tidak mengubah rumus, batas, Temuan, atau Rekomendasi."
    )

    with st.form("form_aturan", clear_on_submit=True):
        usulan_teks = st.text_area(
            "Usulan Aturan Analis",
            placeholder="Contoh: Sebut sumber angka di memo.",
            key="aturan_input",
        )
        ajukan = st.form_submit_button("Ajukan usulan")
    if ajukan:
        if not usulan_teks.strip():
            st.warning("Tulis usulan Aturan dulu.")
        else:
            ok = jalankan_dengan_progres(
                "aturan",
                graph,
                {"messages": [HumanMessage(content=usulan_teks.strip())]},
                config,
                buat_context_aturan(),
                "Mengusulkan Aturan Analis...",
            )
            if ok or st.session_state.get("galat_aturan"):
                st.rerun()

    if "progres_aturan" in st.session_state:
        with st.expander("Progres langkah aturan"):
            st.markdown(render_progres(st.session_state["progres_aturan"]))

    state = graph.get_state(config)
    if state.interrupts:
        nilai = state.interrupts[0].value or {}
        usulan = nilai.get("usulan") or []
        st.warning("Usulan menunggu konfirmasi Analis. Belum ada yang disimpan.")
        for u in usulan:
            st.markdown(f"- **{u.get('aksi')}**: {u.get('content')}")
        c1, c2 = st.columns(2)
        if c1.button("Simpan Aturan", type="primary", key="simpan_aturan"):
            with st.spinner("Menyimpan Aturan Analis..."):
                graph.invoke(Command(resume={"setuju": True}), config, context=buat_context_aturan())
            pesan = graph.get_state(config).values.get("messages") or []
            isi = pesan[-1].content if pesan else "Aturan disimpan."
            st.session_state["aturan_pesan"] = isi if isinstance(isi, str) else str(isi)
            st.session_state["aturan_thread"] = f"aturan-{uuid.uuid4().hex}"
            st.rerun()
        if c2.button("Batalkan", key="batal_aturan"):
            with st.spinner("Membatalkan usulan..."):
                graph.invoke(Command(resume={"setuju": False}), config, context=buat_context_aturan())
            st.session_state["aturan_pesan"] = "Usulan aturan dibatalkan."
            st.session_state["aturan_thread"] = f"aturan-{uuid.uuid4().hex}"
            st.rerun()


def main() -> None:
    st.title("KPR Copilot")
    st.caption(
        "Asisten untuk Analis kredit KPR. Semua data sintetis. "
        "Angka batas hanya contoh, bukan kebijakan bank. Proyek ini bukan alat keputusan kredit."
    )

    if not BERKAS_DIR.is_dir():
        st.error(f"Folder data tidak ditemukan: {BERKAS_DIR}")
        st.stop()
    daftar_kasus = sorted(p.name for p in BERKAS_DIR.iterdir() if p.is_dir())
    if not daftar_kasus:
        st.error("Belum ada Berkas Pengajuan di data/berkas/.")
        st.stop()

    with st.sidebar:
        st.header("Berkas Pengajuan")
        kasus = st.selectbox("Pilih berkas", daftar_kasus, key="pilih_kasus")
        folder = BERKAS_DIR / kasus
        baris_dokumen = []
        for nama in DOKUMEN:
            ada = (folder / nama).is_file()
            baris_dokumen.append(f"{'✓' if ada else '✗'} {nama}")
        st.caption("Dokumen di folder:")
        st.markdown("\n".join(f"- {b}" for b in baris_dokumen))

        jalankan = st.button("Jalankan agen", type="primary", key="tombol_jalankan")
        st.caption("Menjalankan ulang memproses berkas dari awal.")

        if MODE_PALSU:
            st.warning(
                "Mode demo: **model palsu** (`KPR_FAKE_LLM=1`). "
                "Ekstraksi dan jawaban diambil dari `data/kunci/`. Ini bukan model asli."
            )
        else:
            st.info(
                "Mode model asli. Pastikan `OPENROUTER_API_KEY` ada di environment. "
                "Tidak ada data asli yang boleh dipakai."
            )

    graph = graph_kpr()
    config = config_thread(f"ui-{kasus}")

    if jalankan:
        st.session_state.pop(f"whatif_{kasus}", None)
        st.session_state[f"tanya_nonce_{kasus}"] = uuid.uuid4().hex
        ok = jalankan_dengan_progres(
            kasus,
            graph,
            {"folder_berkas": str(folder)},
            config,
            buat_context(kasus),
            f"Memproses {kasus}...",
        )
        if ok or st.session_state.get(f"galat_{kasus}"):
            st.rerun()

    tab_berkas, tab_whatif, tab_tanya, tab_aturan = st.tabs(
        ["Berkas", "What-if", "Tanya jawab", "Aturan Analis"]
    )

    with tab_berkas:
        if f"galat_{kasus}" in st.session_state:
            st.error(f"Gagal memproses berkas: {st.session_state.pop(f'galat_{kasus}')}")
        snapshot = graph.get_state(config)
        if snapshot.values:
            if f"progres_{kasus}" in st.session_state:
                with st.expander("Progres langkah terakhir"):
                    st.markdown(render_progres(st.session_state[f"progres_{kasus}"]))
            render_ringkasan(snapshot)
            if snapshot.interrupts:
                render_review(kasus, snapshot, config)
        else:
            st.info("Pilih Berkas Pengajuan di sidebar, lalu tekan **Jalankan agen**.")

    with tab_whatif:
        render_whatif(kasus, config)

    with tab_tanya:
        render_tanya(kasus)

    with tab_aturan:
        render_aturan()


main()
