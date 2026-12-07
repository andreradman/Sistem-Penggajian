"""
app.py - Front end Streamlit: Sistem Penggajian & Presensi PT A3 Jaya

Jalankan:
    pip install -r requirements.txt
    streamlit run app.py

Pembagian tugas file:
    app.py        -> struktur halaman, alur, pemanggilan backend      (file ini)
    style.css     -> tampilan; warna mengikuti tema Streamlit (System / Light / Dark)
    kalender.py   -> jumlah minggu kerja NYATA per bulan + jam standar tiap minggu
    database.py / perhitungan.py / laporan.py / validasi.py / main.py
                  -> backend (dipakai bersama oleh versi menu teks dan versi web)

CRUD yang tersedia di antarmuka web:
    Karyawan   : tambah (satu / banyak), lihat, ubah nama & kelas, hapus
    Kelas      : tambah, lihat, ubah gaji pokok & tarif lembur, hapus (bila tidak dipakai)
    Presensi   : tambah / ubah per minggu, isi jam standar, lihat, hapus presensi satu periode
    Penggajian : proses (tambah / hitung ulang), lihat, hapus hasil gaji
    Laporan    : rekap, presensi, tim lembur, proyeksi, ekspor
"""
import csv
import html
import io
import re
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import database as db
import kalender as kal
import laporan as lap
import main as demo                 # hanya untuk data contoh (KARYAWAN_DEMO, JAM_DEMO)
import perhitungan as hitung
import validasi as cek

st.set_page_config(
    page_title="Penggajian - PT A3 Jaya",
    page_icon=":material/payments:",
    layout="wide",
    initial_sidebar_state="expanded",
)

BULAN = kal.NAMA_BULAN

# nama halaman -> objek st.Page; diisi ulang oleh main() tiap eksekusi dan dipakai untuk tautan antarhalaman
PAGES = {}

# Warna aksen & warna kelas: nilai tengah yang terbaca di tema System / Light / Dark. Harus sama dengan --accent dan --kelas-0 ... --kelas-5 di style.css.
AKSEN = "#4F6BF0"

# Warna kelas dibagikan otomatis menurut urutan abjad kelas (A, B, C, D, ...).
PALET_KELAS = ["#4F6BF0", "#14A394", "#D9901A", "#D6478A", "#8B5CF6", "#2A9BD6"]
PETA_KELAS = {}                     # diisi ulang di main() pada setiap render

rp = lap.format_rupiah
nama_periode = kal.nama_periode


# =============================================================================
# 1. HELPER TAMPILAN  (HTML kecil yang gayanya diatur di style.css)
# =============================================================================
class Raw(str):
    """Penanda: isi sel sudah berupa HTML yang aman (tidak di-escape lagi)."""


def e(nilai):
    return nilai if isinstance(nilai, Raw) else html.escape(str(nilai))


def tampil_html(teks):
    # dijadikan satu baris agar tidak dibaca sebagai blok kode oleh Markdown
    st.markdown(" ".join(teks.split()), unsafe_allow_html=True)


def muat_css():
    """Baca style.css. Bila file tidak ada, aplikasi tetap jalan dengan tampilan bawaan Streamlit."""
    try:
        css = Path(__file__).with_name("style.css").read_text(encoding="utf-8")
    except (FileNotFoundError, PermissionError):
        st.caption("style.css tidak ditemukan, jadi aplikasi memakai tampilan bawaan Streamlit.")
        return
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def jaga_pilihan(kunci, opsi):
    """Buang pilihan lama di session_state bila sudah tidak ada di daftar opsi (ganti periode, data terhapus)."""
    if kunci in st.session_state and st.session_state[kunci] not in opsi:
        del st.session_state[kunci]


def page_head(judul, sub, periode=None):
    keterangan = f"{sub} Periode {nama_periode(periode)}." if periode else sub
    st.header(judul, anchor=False)
    tampil_html(f'<div class="page-sub">{e(keterangan)}</div>')


def judul_kartu(judul, sub=""):
    sub_html = f'<div class="card-sub">{e(sub)}</div>' if sub else '<div class="card-sub"></div>'
    tampil_html(f'<div class="card-title">{e(judul)}</div>{sub_html}')


def kpi(label, nilai, hint="", aksen=False):
    kelas = "kpi accent" if aksen else "kpi"
    hint_html = f'<div class="kpi-hint">{e(hint)}</div>' if hint else ""
    return (f'<div class="{kelas}"><div class="kpi-label">{e(label)}</div>'
            f'<div class="kpi-value">{e(nilai)}</div>{hint_html}</div>')


def badge(teks, jenis="info"):
    return Raw(f'<span class="badge b-{jenis}">{html.escape(teks)}</span>')


def idx_kelas(kelas):
    return PETA_KELAS.get(kelas, 0) % len(PALET_KELAS)


def badge_kelas(kelas):
    return Raw(f'<span class="badge k-{idx_kelas(kelas)}">Kelas {html.escape(kelas)}</span>')


def badge_jam(status, selisih):
    """Badge status jam kerja satu minggu: Lembur / Standar / Kurang."""
    if status == "Lembur":
        return badge(f"Lembur +{selisih:g} jam", "ok")
    if status == "Kurang":
        return badge(f"Kurang {selisih:g} jam", "bad")
    return badge("Standar", "info")


def kelipatan_ok(jam):
    """True bila jam kerja kelipatan 0,5 (memakai perhitungan.kelipatan_setengah_jam, math.remainder)."""
    return bool(hitung.kelipatan_setengah_jam(jam))


def sel_jam(jam, standar, terisi=True):
    """Sel angka jam kerja berwarna menurut status; '—' bila minggu belum diisi."""
    if not terisi:
        return Raw('<span class="hrs none">—</span>')
    status, _ = hitung.status_jam_kerja(jam, standar)
    kelas = {"Lembur": "over", "Standar": "ok", "Kurang": "under"}[status]
    return Raw(f'<span class="hrs {kelas}">{jam:g}</span>')


def html_table(kepala, baris, rata=None, footer=None):
    """Tabel HTML. rata: daftar 'l' / 'r' / 'c' per kolom. footer: baris total."""
    rata = rata or ["l"] * len(kepala)

    def baris_html(tag, nilai):
        return "".join(f'<{tag} class="a-{a}">{e(v)}</{tag}>' for v, a in zip(nilai, rata))

    thead = f"<thead><tr>{baris_html('th', kepala)}</tr></thead>"
    tbody = "".join(f"<tr>{baris_html('td', r)}</tr>" for r in baris)
    tfoot = "".join(f'<tr class="total">{baris_html("td", r)}</tr>' for r in (footer or []))
    return f'<div class="tbl-wrap"><table class="tbl">{thead}<tbody>{tbody}{tfoot}</tbody></table></div>'


def list_row(kiri, kanan, sub="", awal=""):
    sub_html = f'<span class="sub">{e(sub)}</span>' if sub else ""
    return (f'<div class="list-row"><div class="l">{awal}<div>{e(kiri)}'
            f'{"<br>" if sub else ""}{sub_html}</div></div><div class="r">{e(kanan)}</div></div>')


def empty_state(judul, teks):
    st.info(f"**{judul}**\n\n{teks}")


def tautan_ke(halaman, label, **opsi):
    """Tautan ke halaman lain di bilah navigasi atas."""
    st.page_link(PAGES[halaman], label=label, **opsi)


def chips(pasangan):
    isi = "".join(f'<span class="chip">{e(k)} <b>{e(v)}</b></span>' for k, v in pasangan)
    return f'<div class="chips">{isi}</div>'


def bar_progres(persen):
    persen = max(0, min(100, int(persen)))
    return f'<div class="progress"><div class="progress-bar" style="width:{persen}%"></div></div>'


def flash(pesan, ikon=":material/check_circle:"):
    """Simpan pesan agar muncul sebagai toast setelah halaman dimuat ulang."""
    st.session_state["_flash"] = (pesan, ikon)


def tampil_flash():
    if "_flash" in st.session_state:
        pesan, ikon = st.session_state.pop("_flash")
        st.toast(pesan, icon=ikon)


# --- grafik (Altair) ---------------------------------------------------------
def skala_kelas():
    daftar = list(PETA_KELAS) or ["A"]
    return alt.Scale(domain=daftar, range=[PALET_KELAS[idx_kelas(k)] for k in daftar])


def gaya_chart(chart, tinggi=290):
    # warna teks, garis, dan latar grafik diambil dari tema Streamlit (theme="streamlit")
    return (chart.properties(height=tinggi)
            .configure_view(stroke=None)
            .configure_legend(orient="top", symbolType="circle"))


def tampil_chart(chart):
    if chart is None:
        st.caption("Belum ada data untuk ditampilkan pada grafik.")
        return
    st.altair_chart(chart, theme="streamlit", width="stretch")


def chart_gaji(rows):
    if not rows:
        return None
    df = pd.DataFrame([{"Nama": r["nama"], "Kelas": r["kelas"], "Gaji bersih": r["gaji_bersih"],
                        "Rupiah": rp(r["gaji_bersih"])} for r in rows])
    batang = alt.Chart(df).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=38).encode(
        x=alt.X("Nama:N", sort="-y", axis=alt.Axis(title=None, labelAngle=0)),
        y=alt.Y("Gaji bersih:Q", axis=alt.Axis(
            title=None, labelExpr="'Rp ' + format(datum.value / 1000000, '.1f') + ' jt'")),
        color=alt.Color("Kelas:N", scale=skala_kelas(), legend=alt.Legend(title="Kelas")),
        tooltip=["Nama", "Kelas", alt.Tooltip("Rupiah:N", title="Gaji bersih")],
    )
    return gaya_chart(batang)


def chart_jam_mingguan(rata_minggu, periode):
    """Batang = rata-rata jam kerja tiap minggu; garis merah pendek = jam standar minggu itu."""
    minggu = kal.minggu_kalender(periode)
    if not minggu:
        return None
    rata = list(rata_minggu)[:len(minggu)]
    rata += [0.0] * (len(minggu) - len(rata))        # panjang data selalu sama dengan jumlah minggu
    df = pd.DataFrame({
        "Minggu": [f"M{m[0]}" for m in minggu],
        "Rentang": [kal.label_rentang(m[1], m[2]) for m in minggu],
        "Rata-rata jam": rata,
        "Standar": [m[4] for m in minggu],
    })
    batas = max(hitung.JAM_STANDAR + 10, int(max(rata, default=0) * 1.2) + 1)
    x = alt.X("Minggu:N", axis=alt.Axis(title=None, labelAngle=0))
    batang = alt.Chart(df).mark_bar(color=AKSEN, opacity=0.5, cornerRadiusTopLeft=6,
                                    cornerRadiusTopRight=6, size=46).encode(
        x=x, y=alt.Y("Rata-rata jam:Q", scale=alt.Scale(domain=[0, batas]), axis=alt.Axis(title=None)),
        tooltip=["Minggu", "Rentang", alt.Tooltip("Rata-rata jam:Q", format=".1f"), "Standar"],
    )
    standar = alt.Chart(df).mark_tick(color="#E5484D", thickness=2.5, size=62).encode(
        x=x, y="Standar:Q", tooltip=["Minggu", "Standar"])
    angka = batang.mark_text(dy=-9, color="#8A94AB", fontWeight=600).encode(
        text=alt.Text("Rata-rata jam:Q", format=".1f"))
    return gaya_chart(alt.layer(batang, standar, angka))


def chart_proyeksi(awal, hasil):
    df = pd.DataFrame([{"Tahun": 0, "Gaji": awal}] + [{"Tahun": t, "Gaji": g} for t, g in hasil])
    df["Rupiah"] = df["Gaji"].map(rp)
    dasar = alt.Chart(df).encode(
        x=alt.X("Tahun:O", axis=alt.Axis(title="Tahun ke-", labelAngle=0)),
        y=alt.Y("Gaji:Q", scale=alt.Scale(zero=False), axis=alt.Axis(
            title=None, labelExpr="'Rp ' + format(datum.value / 1000000, '.2f') + ' jt'")),
        tooltip=["Tahun", "Rupiah"],
    )
    garis = dasar.mark_line(color=AKSEN, strokeWidth=2.5)
    titik = dasar.mark_point(color=AKSEN, filled=True, size=70)
    return gaya_chart(alt.layer(garis, titik))


# =============================================================================
# 2. LAYANAN DATA  (menjembatani UI dengan modul backend, tanpa print/input)
# =============================================================================
@st.cache_resource
def siapkan_database():
    db.siapkan_database()          # membuat tabel, memigrasi DB lama (minggu 1-4 -> 1-6), isi kelas awal
    return True


def hitung_untuk(info, tabel_kelas, standar):
    jam_lembur = hitung.hitung_jam_lembur(info["jam"], standar)
    return hitung.hitung_gaji(info["kelas"], jam_lembur, tabel_kelas)


def status_penggajian(periode):
    """Status tiap karyawan untuk satu periode (dipakai Penggajian, Dashboard, Slip)."""
    tabel_kelas = db.muat_kelas()
    standar = kal.standar_per_minggu(periode)
    n_minggu = len(standar)
    presensi = db.ambil_presensi(periode)
    terisi = db.ambil_minggu_terisi(periode)
    gaji = {r["id"]: r for r in db.ambil_gaji(periode)}
    hasil = []
    for k in db.daftar_karyawan():
        n, tersimpan = terisi.get(k["id"], 0), gaji.get(k["id"])
        if n == 0:
            status, jenis = "Belum ada presensi", "muted"
        elif n < n_minggu:
            status, jenis = "Presensi belum lengkap", "warn"
        elif tersimpan is None:
            status, jenis = "Belum diproses", "info"
        else:
            baru = hitung_untuk(presensi[k["id"]], tabel_kelas, standar)
            usang = baru and (baru["gaji_bersih"] != tersimpan["gaji_bersih"]
                              or baru["jam_lembur"] != tersimpan["jam_lembur"])
            status, jenis = ("Perlu diproses ulang", "warn") if usang else ("Sudah diproses", "ok")
        hasil.append({"id": k["id"], "nama": k["nama"], "kelas": k["kelas"], "minggu": n,
                      "total_minggu": n_minggu, "status": status, "jenis": jenis, "gaji": tersimpan})
    return hasil


def proses_periode(periode):
    """Hitung & simpan gaji karyawan yang presensinya lengkap (semua minggu kalender terisi) dan belum
    berstatus 'Sudah diproses'. Mengembalikan jumlah karyawan yang diproses."""
    tabel_kelas = db.muat_kelas()
    standar = kal.standar_per_minggu(periode)
    presensi = db.ambil_presensi(periode)
    diproses = 0
    for s in status_penggajian(periode):
        if s["minggu"] == len(standar) and s["status"] != "Sudah diproses":
            gaji = hitung_untuk(presensi[s["id"]], tabel_kelas, standar)
            if gaji and db.simpan_gaji(s["id"], periode, gaji) is not None:
                diproses += 1
    return diproses


def segarkan_input_presensi():
    """Naikkan versi kunci kolom jam supaya semua kolom input presensi dibuat ulang dari data terbaru."""
    st.session_state["ver_presensi"] = st.session_state.get("ver_presensi", 0) + 1


def muat_contoh():
    """Callback tombol 'Muat data contoh': isi karyawan + presensi + proses gaji."""
    demo.isi_data_contoh(db.muat_kelas())
    proses_periode(demo.PERIODE_DEMO)
    tahun, bulan = kal.pecah_periode(demo.PERIODE_DEMO)
    st.session_state["tahun"], st.session_state["bulan"] = tahun, bulan
    segarkan_input_presensi()
    flash(f"Data contoh periode {nama_periode(demo.PERIODE_DEMO)} dimuat.")


def label_karyawan(rows):
    peta = {r["id"]: f"{r['nama']} (Kelas {r['kelas']})" for r in rows}
    return lambda i: peta.get(i, str(i))


def format_kelas(tabel_kelas):
    """format_func untuk selectbox kelas: 'Kelas A - Rp 5.000.000'."""
    return lambda k: f"Kelas {k} - {rp(tabel_kelas[k][0])}"


def md(teks):
    """Escape karakter khusus Markdown (termasuk $ untuk rumus) pada teks buatan pengguna, mis. nama karyawan."""
    return re.sub(r"([\\`*_{}\[\]()#+!|$~<>])", r"\\\1", str(teks))


def chips_kalender(periode):
    """Chip tiap minggu kerja: 'M1 2-8 Nov, 40 j'."""
    return chips([(f"M{no}", f"{kal.label_rentang(awal, akhir)}, {std} j")
                  for no, awal, akhir, _, std in kal.minggu_kalender(periode)])


def ringkas_kalender(periode):
    minggu = kal.minggu_kalender(periode)
    return (f"{len(minggu)} minggu kerja, {sum(m[3] for m in minggu)} hari kerja, "
            f"{sum(m[4] for m in minggu)} jam standar")


def tabel_presensi(periode):
    """(html tabel, rata-rata per minggu): matriks karyawan x minggu kalender; None bila kosong."""
    data = db.ambil_presensi(periode)
    if not data:
        return None
    minggu = kal.minggu_kalender(periode)
    n = len(minggu)
    standar = [m[4] for m in minggu]
    baris = []
    for no, info in enumerate(data.values(), start=1):
        jam = info["jam"]
        sel = [sel_jam(j, std, t) for j, std, t in zip(jam, standar, info["terisi"])]
        lembur = hitung.hitung_jam_lembur(jam, standar)
        baris.append([no, info["nama"], badge_kelas(info["kelas"]), *sel, f"{sum(jam):g}", f"{lembur:g} j"])
    rata = []
    for k in range(n):                       # rata-rata hanya dari karyawan yang minggu itu sudah terisi
        nilai = [i["jam"][k] for i in data.values() if i["terisi"][k]]
        rata.append(hitung.aman_bagi(sum(nilai), len(nilai)))
    footer = [["", "Rata-rata", "", *[f"{r:g}" for r in rata], "", ""],
              ["", "Standar", "", *[f"{s:g}" for s in standar], f"{sum(standar):g}", ""]]
    kepala = ["No", "Nama", "Kelas", *[f"M{i}" for i in range(1, n + 1)], "Total jam", "Lembur"]
    rata_kolom = ["l", "l", "l", *["c"] * n, "r", "r"]
    legenda = ('<div class="legend"><span><span class="hrs over">42</span> lembur (di atas standar)</span>'
               '<span><span class="hrs ok">40</span> standar</span>'
               '<span><span class="hrs under">36</span> kurang</span>'
               '<span><span class="hrs none">—</span> belum diisi</span></div>'
               + chips([(f"M{no}", f"{kal.label_rentang(a, b)}, standar {std} j")
                        for no, a, b, _, std in minggu]))
    return html_table(kepala, baris, rata_kolom, footer) + legenda, rata


# --- penjelasan interaktif untuk presentasi ----------------------------------
def ringkasan_arsitektur():
    """Dashboard: alur Input -> SQLite -> Perhitungan -> Laporan dan konsep Python yang dipakai."""
    tahap = [
        ("1. Input", "Form Streamlit untuk karyawan, kelas, dan jam kerja", "app.py, validasi.py"),
        ("2. SQLite", "Data tersimpan permanen di database", "database.py"),
        ("3. Perhitungan", "Lembur, gaji kotor, potongan BPJS, gaji bersih", "perhitungan.py, kalender.py"),
        ("4. Laporan", "Slip gaji, rekap, grafik, dan ekspor CSV / TXT", "laporan.py"),
    ]
    isi = '<span class="flow-arrow">→</span>'.join(
        f'<div class="flow-box"><b>{e(a)}</b><span>{e(b)}</span><span class="flow-file">{e(c)}</span></div>'
        for a, b, c in tahap)
    with st.expander("Cara kerja sistem: arsitektur dan konsep Python"):
        tampil_html(f'<div class="flow">{isi}</div>')
        st.markdown(
            "**Konsep Python yang diterapkan**\n\n"
            "- **Modularisasi:** satu modul backend untuk satu tugas; `app.py` hanya memanggil fungsinya, "
            "jadi menu teks dan versi web memakai hitungan yang sama.\n"
            "- **dict, set, dan list comprehension:** tabel kelas, presensi per karyawan, dan deteksi nama kembar.\n"
            "- **tuple dan list:** daftar karyawan lembur disimpan sebagai `tuple`, lalu disalin ke `list` "
            "(lihat Laporan, tab Tim lembur).\n"
            "- **Modul `math`:** `ceil` (lembur dan potongan), `floor` (gaji bersih), `remainder` "
            "(cek kelipatan 0,5 jam), `factorial` (jumlah susunan tim).\n"
            "- **Penanganan error:** `try-except` agar aplikasi tidak berhenti saat file atau data bermasalah.\n"
            "- **Kalender nyata:** jumlah minggu kerja mengikuti kalender, bukan angka tetap 4.")


def penjelasan_kalender(periode):
    """Presensi: mengapa satu bulan bisa punya 4 atau 5 (bahkan 6) minggu kerja."""
    minggu = kal.minggu_kalender(periode)
    if not minggu:
        return
    hari_penuh = int(hitung.aman_bagi(hitung.JAM_STANDAR, hitung.JAM_PER_HARI)) or 5
    baris = []
    for i, (no, awal, akhir, hari, std) in enumerate(minggu):
        if hari >= hari_penuh:
            ket = badge("Minggu penuh", "ok")
        elif i == 0:
            ket = badge("Terpotong di awal bulan", "warn")
        elif i == len(minggu) - 1:
            ket = badge("Terpotong di akhir bulan", "warn")
        else:
            ket = badge("Terpotong", "warn")
        persen = hitung.aman_bagi(std, hitung.JAM_STANDAR) * 100
        baris.append([f"M{no}", kal.label_rentang(awal, akhir), f"{hari} hari",
                      f"{hari} × {hitung.JAM_PER_HARI} = {std:g} j", Raw(bar_progres(persen)), ket])
    with st.expander("Kalender nyata: mengapa sebulan bisa 4 atau 5 minggu kerja?"):
        st.markdown(
            "Minggu dihitung dari **kalender sebenarnya** (Senin sampai Minggu). Tanggal 1 jarang jatuh di hari Senin, "
            "jadi minggu pertama dan terakhir sering **terpotong**: sebagian harinya masuk bulan lain. "
            f"Akibatnya {nama_periode(periode)} punya **{len(minggu)} minggu kerja**.\n\n"
            f"- Minggu penuh = **{hitung.JAM_STANDAR} jam** ({hari_penuh} hari × {hitung.JAM_PER_HARI} jam).\n"
            f"- Minggu terpotong = **hari kerja × {hitung.JAM_PER_HARI} jam**, sehingga standarnya lebih kecil.")
        tampil_html(html_table(["Minggu", "Rentang", "Hari kerja", "Jam standar", "Porsi", "Keterangan"], baris,
                               ["l", "l", "l", "l", "l", "l"]))
        st.caption("Hari libur nasional belum diperhitungkan.")


def html_rumus(row, jam_minggu, periode, tabel_kelas):
    """Langkah demi langkah perhitungan gaji satu karyawan, memakai angka asli dari hasil gaji tersimpan."""
    minggu = kal.minggu_kalender(periode)
    standar = [m[4] for m in minggu]
    selisih = [max(j - s, 0) for j, s in zip(jam_minggu, standar)]
    mentah = sum(selisih)
    rincian = ", ".join(f"M{no}: {s:g}" for (no, *_), s in zip(minggu, selisih)) or "tidak ada minggu"
    tarif = tabel_kelas.get(row["kelas"], (0, 0))[1]
    kotor = row["gaji_pokok"] + row["uang_lembur"]
    langkah_rumus = [
        ("Jam lembur tiap minggu", "maks(jam kerja − jam standar minggu itu, 0)", f"{rincian}; jumlah {mentah:g} jam"),
        ("Jam lembur dibulatkan ke atas (math.ceil)", f"ceil({mentah:g})", f"{row['jam_lembur']:g} jam"),
        ("Uang lembur", f"{row['jam_lembur']:g} jam × {rp(tarif)}", rp(row["uang_lembur"])),
        ("Gaji kotor", f"{rp(row['gaji_pokok'])} + {rp(row['uang_lembur'])}", rp(kotor)),
        (f"Potongan BPJS {hitung.PERSEN_POTONGAN}% (math.ceil)",
         f"ceil({hitung.PERSEN_POTONGAN}% × {rp(kotor)})", rp(row["potongan"])),
        ("Gaji bersih (math.floor)", f"floor({rp(kotor)} − {rp(row['potongan'])})", rp(row["gaji_bersih"])),
    ]
    isi = "".join(
        f'<div class="rumus-step"><span class="step-no">{i}</span><div>'
        f'<div class="step-title">{e(judul)}</div>'
        f'<div class="formula">{e(rumus)} <span class="formula-eq">=</span> <b>{e(hasil)}</b></div></div></div>'
        for i, (judul, rumus, hasil) in enumerate(langkah_rumus, start=1))
    return f'<div class="rumus">{isi}</div>'


# =============================================================================
# 3. DIALOG KONFIRMASI HAPUS  (tombol "ya" diberi key 'hapus-ya-...' agar berwarna merah di CSS)
# =============================================================================
@st.dialog("Hapus karyawan")
def dialog_hapus_karyawan(karyawan):
    st.write(f"Hapus **{md(karyawan['nama'])}** (Kelas {md(karyawan['kelas'])})?")
    st.caption("Seluruh presensi dan data gaji karyawan ini ikut terhapus dan tidak bisa dikembalikan.")
    ya, batal = st.columns(2)
    if ya.button("Ya, hapus", type="primary", width="stretch", key="hapus-ya-karyawan"):
        db.hapus_karyawan(karyawan["id"])
        segarkan_input_presensi()
        flash(f"{karyawan['nama']} dihapus.", ":material/delete:")
        st.rerun()
    if batal.button("Batal", width="stretch", key="hapus-batal-karyawan"):
        st.rerun()


@st.dialog("Hapus presensi")
def dialog_hapus_presensi(karyawan, periode):
    st.write(f"Hapus seluruh presensi **{md(karyawan['nama'])}** untuk {nama_periode(periode)}?")
    st.caption("Hasil gaji karyawan ini pada periode yang sama juga ikut dihapus.")
    ya, batal = st.columns(2)
    if ya.button("Ya, hapus", type="primary", width="stretch", key="hapus-ya-presensi"):
        db.hapus_presensi(karyawan["id"], periode)
        segarkan_input_presensi()                      # segarkan kolom input
        flash(f"Presensi {karyawan['nama']} dihapus.", ":material/delete:")
        st.rerun()
    if batal.button("Batal", width="stretch", key="hapus-batal-presensi"):
        st.rerun()


@st.dialog("Hapus hasil gaji")
def dialog_hapus_gaji(periode, id_karyawan, nama):
    cakupan = "seluruh karyawan" if id_karyawan is None else nama
    st.write(f"Hapus hasil gaji **{md(cakupan)}** untuk {nama_periode(periode)}?")
    st.caption("Presensi tidak ikut terhapus; gaji dapat dihitung ulang kapan saja lewat tombol Proses.")
    ya, batal = st.columns(2)
    if ya.button("Ya, hapus", type="primary", width="stretch", key="hapus-ya-gaji"):
        db.hapus_gaji(periode, id_karyawan)
        flash(f"Hasil gaji {cakupan} dihapus.", ":material/delete:")
        st.rerun()
    if batal.button("Batal", width="stretch", key="hapus-batal-gaji"):
        st.rerun()


@st.dialog("Hapus kelas")
def dialog_hapus_kelas(kelas):
    st.write(f"Hapus **Kelas {md(kelas)}** dari master kelas?")
    st.caption("Hanya kelas yang tidak dipakai karyawan manapun yang bisa dihapus.")
    ya, batal = st.columns(2)
    if ya.button("Ya, hapus", type="primary", width="stretch", key="hapus-ya-kelas"):
        if db.hapus_kelas(kelas) is None:
            st.error("Gagal menghapus kelas.")
        else:
            flash(f"Kelas {kelas} dihapus.", ":material/delete:")
            st.rerun()
    if batal.button("Batal", width="stretch", key="hapus-batal-kelas"):
        st.rerun()


# =============================================================================
# 4. HALAMAN
# =============================================================================
def halaman_dashboard(periode):
    page_head("Dashboard", "Ringkasan penggajian dan jam kerja karyawan.", periode)
    karyawan = db.daftar_karyawan()
    if not karyawan:
        empty_state("Belum ada data karyawan",
                    "Tambahkan karyawan lewat menu Karyawan, atau muat data contoh untuk mencoba alurnya.")
        kiri, kanan, _ = st.columns([1, 1, 2])
        with kiri:
            st.button("Muat data contoh", type="primary", on_click=muat_contoh, key="demo_kosong", width="stretch")
        with kanan:
            tautan_ke("Karyawan", "Tambah karyawan")
        ringkasan_arsitektur()
        return

    gaji = db.ambil_gaji(periode)
    status = status_penggajian(periode)
    n_minggu = kal.jumlah_minggu(periode)
    n_karyawan = len(karyawan)
    ada_gaji = sum(1 for s in status if s["gaji"] is not None)

    # --- Ringkasan angka
    st.write("")
    kolom = st.columns(4)
    if not gaji:
        kolom[0].markdown(kpi("Karyawan", n_karyawan, "terdaftar"), unsafe_allow_html=True)
        kolom[1].markdown(kpi("Kalender kerja", f"{n_minggu} minggu", ringkas_kalender(periode)),
                          unsafe_allow_html=True)
        st.write("")
        ringkasan_arsitektur()
        return
    stat = hitung.statistik_gaji([r["gaji_bersih"] for r in gaji])
    terbanyak = max(gaji, key=lambda r: r["jam_lembur"])
    total_lembur = sum(r["jam_lembur"] for r in gaji)
    kolom[0].markdown(kpi("Karyawan", n_karyawan, f"{ada_gaji} dari {n_karyawan} sudah diproses"),
                      unsafe_allow_html=True)
    kolom[1].markdown(kpi("Total gaji bersih", rp(stat["total"]), f"{n_minggu} minggu kerja", True),
                      unsafe_allow_html=True)
    kolom[2].markdown(kpi("Rata-rata gaji bersih", rp(stat["rata"]), f"Simpangan baku {rp(stat['simpangan'])}"),
                      unsafe_allow_html=True)
    kolom[3].markdown(kpi("Total lembur", f"{total_lembur:g} jam",
                          f"Terbanyak: {terbanyak['nama']} ({terbanyak['jam_lembur']:g} jam)"
                          if total_lembur else "Tidak ada lembur"), unsafe_allow_html=True)

    # --- Grafik (kiri) dan ringkasan (kanan)
    st.write("")
    kiri, kanan = st.columns([3, 2], gap="large")
    with kiri:
        with st.container(border=True):
            judul_kartu("Gaji bersih per karyawan", "Diwarnai menurut kelas pegawai")
            tampil_chart(chart_gaji(gaji))
        hasil_presensi = tabel_presensi(periode)
        if hasil_presensi:
            with st.container(border=True):
                judul_kartu("Rata-rata jam kerja per minggu",
                            "Garis merah = jam standar minggu tersebut (minggu terpotong < 40 jam)")
                tampil_chart(chart_jam_mingguan(hasil_presensi[1], periode))
    with kanan, st.container(border=True):
        judul_kartu("Ringkasan per kelas", "Jumlah orang dan total gaji bersih")
        jumlah, total = {}, {}
        for r in gaji:
            jumlah[r["kelas"]] = jumlah.get(r["kelas"], 0) + 1
            total[r["kelas"]] = total.get(r["kelas"], 0) + r["gaji_bersih"]
        tampil_html("".join(list_row(f"{jumlah[k]} orang", rp(total[k]), awal=str(badge_kelas(k)))
                            for k in sorted(jumlah)))
        st.write("")
        judul_kartu("Gaji bersih tertinggi", "Tiga teratas periode ini")
        urut = sorted(gaji, key=lambda r: r["gaji_bersih"], reverse=True)[:3]
        tampil_html("".join(
            list_row(r["nama"], rp(r["gaji_bersih"]), f"Kelas {r['kelas']}, lembur {r['jam_lembur']:g} jam",
                     awal=f'<span class="sub">{i}.</span>')
            for i, r in enumerate(urut, start=1)))

    st.write("")
    ringkasan_arsitektur()


# -----------------------------------------------------------------------------
def bagian_daftar(rows, tabel_kelas):
    """Tab 'Daftar': tabel karyawan, lalu ubah atau hapus satu karyawan."""
    with st.container(border=True):
        judul_kartu("Daftar karyawan", f"{len(rows)} orang terdaftar")
        if not rows:
            empty_state("Belum ada karyawan", "Buka tab Tambah untuk menambah karyawan pertama.")
            return
        baris = [[r["id"], r["nama"], badge_kelas(r["kelas"]),
                  rp(tabel_kelas.get(r["kelas"], (0, 0))[0]), rp(tabel_kelas.get(r["kelas"], (0, 0))[1])]
                 for r in rows]
        tampil_html(html_table(["ID", "Nama", "Kelas", "Gaji pokok", "Tarif lembur"], baris,
                               ["l", "l", "l", "r", "r"]))

    with st.container(border=True):
        judul_kartu("Ubah atau hapus karyawan", "Pilih satu karyawan, lalu ubah nama atau kelasnya, atau hapus")
        jaga_pilihan("ubah_pilih", [r["id"] for r in rows])
        pilih = st.selectbox("Karyawan", [r["id"] for r in rows],
                             format_func=label_karyawan(rows), key="ubah_pilih")
        k = next(r for r in rows if r["id"] == pilih)
        daftar_kelas = list(tabel_kelas)
        kolom_nama, kolom_kelas = st.columns(2)
        # nama & kelas tersimpan ikut masuk ke key: bila data di database berubah, isian dibuat ulang dari data baru
        nama_baru = kolom_nama.text_input("Nama", value=k["nama"], key=f"ubah_nama_{pilih}_{k['nama']}")
        kelas_baru = kolom_kelas.selectbox("Kelas", daftar_kelas, format_func=format_kelas(tabel_kelas),
                                           index=daftar_kelas.index(k["kelas"]) if k["kelas"] in daftar_kelas else 0,
                                           key=f"ubah_kelas_{pilih}_{k['kelas']}")
        simpan, hapus, _ = st.columns([2, 1, 4])
        if hapus.button("Hapus", key="hapus_buka", width="stretch"):
            dialog_hapus_karyawan(k)
        if simpan.button("Simpan perubahan", type="primary", key="ubah_simpan", width="stretch"):
            nama_baru = " ".join(nama_baru.split()).title()
            lain = {r["nama"].lower() for r in rows if r["id"] != pilih}
            if not nama_baru:
                st.error("Nama tidak boleh kosong.")
            elif nama_baru.lower() in lain:
                st.error(f"{nama_baru} sudah dipakai karyawan lain.")
            elif nama_baru == k["nama"] and kelas_baru == k["kelas"]:
                st.info("Tidak ada perubahan.")
            elif db.ubah_karyawan(pilih, nama_baru, kelas_baru) is None:
                st.error("Gagal menyimpan perubahan.")
            else:
                catatan = (" Gaji periode yang sudah diproses ditandai “Perlu diproses ulang”."
                           if kelas_baru != k["kelas"] else "")
                flash(f"Data {nama_baru} diperbarui.{catatan}")
                st.rerun()


def bagian_tambah(rows, tabel_kelas):
    """Tab 'Tambah': satu karyawan atau banyak sekaligus."""
    ada = {r["nama"].lower() for r in rows}
    kolom, _ = st.columns([3, 2])
    with kolom, st.container(border=True):
        judul_kartu("Tambah karyawan", "Satu per satu atau banyak sekaligus")
        tab_satu, tab_banyak = st.tabs(["Satu karyawan", "Banyak sekaligus"])

        with tab_satu:
            with st.form("form_tambah", clear_on_submit=True, border=False):
                nama = st.text_input("Nama karyawan", placeholder="mis. Rina Aulia")
                kelas = st.selectbox("Kelas pegawai", list(tabel_kelas), format_func=format_kelas(tabel_kelas))
                kirim = st.form_submit_button("Tambah karyawan", type="primary", width="stretch")
            if kirim:
                nama = " ".join(nama.split()).title()
                if not nama:
                    st.error("Nama tidak boleh kosong.")
                elif nama.lower() in ada:
                    st.error(f"{nama} sudah terdaftar.")
                elif db.tambah_karyawan(nama, kelas) is None:
                    st.error("Gagal menyimpan ke database.")
                else:
                    flash(f"{nama} ditambahkan (Kelas {kelas}).")
                    st.rerun()

        with tab_banyak:
            with st.form("form_banyak", clear_on_submit=True, border=False):
                teks = st.text_area("Nama-nama", height=110, placeholder="Rina, Budi, Sari",
                                    help="Pisahkan dengan koma atau baris baru. Nama kembar dan kosong dibuang otomatis.")
                kelas_b = st.selectbox("Kelas untuk semua nama", list(tabel_kelas), format_func=format_kelas(tabel_kelas),
                                       key="kelas_banyak")
                kirim_b = st.form_submit_button("Tambah semua", type="primary", width="stretch")
            if kirim_b:
                daftar = cek.bersihkan_daftar_nama(teks.replace("\n", ",").split(","))
                baru = [n for n in daftar if n.lower() not in ada]
                if not daftar:
                    st.error("Tidak ada nama yang valid.")
                elif not baru:
                    st.error("Semua nama tersebut sudah terdaftar.")
                else:
                    berhasil = [n for n in baru if db.tambah_karyawan(n, kelas_b) is not None]
                    lewat = len(daftar) - len(berhasil)
                    flash(f"{len(berhasil)} karyawan ditambahkan ke Kelas {kelas_b}"
                          + (f" ({lewat} dilewati)." if lewat else "."))
                    st.rerun()


def bagian_kelas(rows, tabel_kelas):
    """Tab 'Kelas & tarif': tabel master kelas, lalu tambah (kiri) dan ubah atau hapus (kanan)."""
    jumlah = {}
    for r in rows:
        jumlah[r["kelas"]] = jumlah.get(r["kelas"], 0) + 1

    with st.container(border=True):
        judul_kartu("Master kelas pegawai", "Gaji pokok dan tarif lembur dipakai saat penggajian dihitung")
        if tabel_kelas:
            baris = [[badge_kelas(k), rp(p), rp(t), f"{jumlah.get(k, 0)} orang"] for k, (p, t) in tabel_kelas.items()]
            tampil_html(html_table(["Kelas", "Gaji pokok", "Tarif lembur / jam", "Dipakai"], baris,
                                   ["l", "r", "r", "r"]))
        else:
            empty_state("Belum ada kelas", "Tambahkan kelas pertama lewat formulir di bawah.")
        st.caption("Mengubah gaji pokok atau tarif tidak mengubah gaji lama secara otomatis; periode yang sudah "
                   "diproses akan ditandai “Perlu diproses ulang” di menu Penggajian.")

    kiri, kanan = st.columns(2, gap="large")
    with kiri, st.container(border=True):
        judul_kartu("Tambah kelas", "Kelas baru langsung bisa dipilih untuk karyawan")
        with st.form("form_kelas_tambah", clear_on_submit=True, border=False):
            kode = st.text_input("Kode kelas", max_chars=10, placeholder="mis. D")
            pokok = st.number_input("Gaji pokok (Rp)", min_value=1, value=3_000_000, step=100_000)
            tarif = st.number_input("Tarif lembur per jam (Rp)", min_value=0, value=20_000, step=5_000)
            kirim = st.form_submit_button("Tambah kelas", type="primary", width="stretch")
        if kirim:
            kode = kode.strip().upper()
            if not kode or not (kode.isascii() and kode.isalnum()):
                st.error("Kode kelas hanya boleh huruf/angka tanpa spasi (maks. 10 karakter).")
            elif kode in tabel_kelas:
                st.error(f"Kelas {kode} sudah ada.")
            elif db.tambah_kelas(kode, pokok, tarif) is None:
                st.error("Gagal menyimpan kelas.")
            else:
                flash(f"Kelas {kode} ditambahkan.")
                st.rerun()

    with kanan, st.container(border=True):
        judul_kartu("Ubah atau hapus kelas", "Pilih kelas, lalu ubah tarifnya atau hapus")
        if not tabel_kelas:
            st.caption("Belum ada kelas.")
            return
        jaga_pilihan("kelas_ubah_pilih", list(tabel_kelas))
        pilih = st.selectbox("Kelas", list(tabel_kelas), key="kelas_ubah_pilih",
                             format_func=lambda k: f"Kelas {k}")
        pokok_lama, tarif_lama = tabel_kelas[pilih]
        pokok_lama, tarif_lama = int(pokok_lama), int(tarif_lama)
        # nilai tersimpan ikut masuk ke key agar isian ikut berubah bila database berubah
        pokok_baru = st.number_input("Gaji pokok (Rp)", min_value=1, value=max(1, pokok_lama), step=100_000,
                                     key=f"kelas_pokok_{pilih}_{pokok_lama}")
        tarif_baru = st.number_input("Tarif lembur per jam (Rp)", min_value=0, value=max(0, tarif_lama),
                                     step=5_000, key=f"kelas_tarif_{pilih}_{tarif_lama}")
        dipakai = jumlah.get(pilih, 0)
        simpan, hapus = st.columns([3, 2])
        if hapus.button("Hapus", key="kelas_hapus_buka", width="stretch",
                        disabled=bool(dipakai) or len(tabel_kelas) == 1):
            dialog_hapus_kelas(pilih)
        if simpan.button("Simpan perubahan", type="primary", key="kelas_ubah_simpan", width="stretch"):
            if (pokok_baru, tarif_baru) == (pokok_lama, tarif_lama):
                st.info("Tidak ada perubahan.")
            elif db.ubah_kelas(pilih, pokok_baru, tarif_baru) is None:
                st.error("Gagal menyimpan perubahan.")
            else:
                flash(f"Kelas {pilih} diperbarui. Proses ulang penggajian bila perlu.")
                st.rerun()
        if dipakai:
            st.caption(f"Kelas {pilih} masih dipakai {dipakai} karyawan, jadi belum bisa dihapus. "
                       "Pindahkan mereka ke kelas lain lewat menu Karyawan, tab Daftar.")
        elif len(tabel_kelas) == 1:
            st.caption("Ini kelas terakhir; minimal harus ada satu kelas.")


def halaman_karyawan(periode):
    page_head("Karyawan", "Kelola data pegawai, kelas, dan tarif.")
    tabel_kelas = db.muat_kelas()
    rows = db.daftar_karyawan()
    tab_daftar, tab_tambah, tab_kelas = st.tabs(["Daftar", "Tambah", "Kelas & tarif"])
    with tab_daftar:
        if not tabel_kelas:
            empty_state("Belum ada kelas pegawai", "Tambahkan kelas dulu di tab Kelas & tarif.")
        else:
            bagian_daftar(rows, tabel_kelas)
    with tab_tambah:
        if not tabel_kelas:
            empty_state("Belum ada kelas pegawai", "Tambahkan kelas dulu di tab Kelas & tarif sebelum menambah karyawan.")
        else:
            bagian_tambah(rows, tabel_kelas)
    with tab_kelas:
        bagian_kelas(rows, tabel_kelas)


# -----------------------------------------------------------------------------
def karyawan_berikutnya(ids):
    """Callback tombol 'Berikutnya': pindah ke karyawan sesudahnya (kembali ke awal bila sudah di ujung)."""
    sekarang = st.session_state.get("presensi_karyawan")
    i = ids.index(sekarang) if sekarang in ids else -1
    st.session_state["presensi_karyawan"] = ids[(i + 1) % len(ids)]


def isi_jam_standar(id_karyawan, periode, ver, standar):
    """Callback tombol 'Isi Jam Standar': isi semua minggu karyawan terpilih dengan jam standar minggu itu."""
    for no, std in enumerate(standar, start=1):
        st.session_state[f"jam_{id_karyawan}_{periode}_{no}_{ver}"] = float(std)
    flash("Semua minggu diisi jam standar. Klik Simpan presensi untuk menyimpan.", ":material/bolt:")


def halaman_presensi(periode):
    page_head("Presensi", "Catat jam kerja per minggu kalender; status lembur dihitung otomatis.", periode)
    rows = db.daftar_karyawan()
    if not rows:
        empty_state("Belum ada karyawan", "Tambahkan karyawan terlebih dahulu di menu Karyawan.")
        tautan_ke("Karyawan", "Ke menu Karyawan")
        return
    tabel_kelas = db.muat_kelas()
    minggu = kal.minggu_kalender(periode)
    standar = [m[4] for m in minggu]
    ver = st.session_state.get("ver_presensi", 0)
    ids = [r["id"] for r in rows]

    # pilihan awal: karyawan pertama yang presensinya belum lengkap
    if st.session_state.get("presensi_karyawan") not in ids:
        terisi = db.ambil_minggu_terisi(periode)
        belum = [i for i in ids if terisi.get(i, 0) < len(minggu)]
        st.session_state["presensi_karyawan"] = (belum or ids)[0]

    with st.container(border=True):
        judul_kartu("Input jam kerja", ringkas_kalender(periode))
        tampil_html(chips_kalender(periode))
        pilih = st.selectbox("Karyawan", ids, format_func=label_karyawan(rows), key="presensi_karyawan")
        karyawan = next(r for r in rows if r["id"] == pilih)
        tersimpan = db.ambil_presensi_satu(pilih, periode)

        kolom, nilai, bukan_kelipatan = st.columns(len(minggu)), [], False
        for (no, awal, akhir, _, std), kol in zip(minggu, kolom):
            # key memuat karyawan, periode, dan versi: tidak ada state yang nyangkut antar-karyawan / antar-periode
            kunci = f"jam_{pilih}_{periode}_{no}_{ver}"
            if kunci not in st.session_state:
                st.session_state[kunci] = min(100.0, max(0.0, float(tersimpan.get(no, std))))
            with kol:
                jam = st.number_input(f"Minggu {no}, {kal.label_rentang(awal, akhir)}", min_value=0.0,
                                      max_value=100.0, step=0.5, format="%.2f", key=kunci)
                nilai.append(jam)
                peringatan = ""
                if not kelipatan_ok(jam):
                    bukan_kelipatan = True
                    peringatan = f'<div class="inline-status">{badge("Bukan kelipatan 0,5", "warn")}</div>'
                tampil_html(f'<div class="inline-status">{badge_jam(*hitung.status_jam_kerja(jam, std))} '
                            f'<span class="week-std">std {std} j</span></div>{peringatan}')
        if bukan_kelipatan:
            st.caption("Ada jam kerja yang bukan kelipatan 0,5 jam (mis. 42,3). Data tetap bisa disimpan.")

        # pratinjau real-time: dihitung dari isian saat ini, sebelum disimpan
        lembur = hitung.hitung_jam_lembur(nilai, standar)
        hasil_gaji = hitung.hitung_gaji(karyawan["kelas"], lembur, tabel_kelas) or {}
        belum_simpan = any(tersimpan.get(no) != jam for no, jam in enumerate(nilai, start=1))
        status_simpan = badge("Belum disimpan", "warn") if belum_simpan else badge("Sama dengan data tersimpan", "ok")
        tampil_html(
            f'<div class="preview"><div class="preview-title">Pratinjau estimasi {status_simpan}</div>'
            + chips([("Total jam", f"{sum(nilai):g} dari {sum(standar):g}"),
                     ("Lembur bulan ini", f"{lembur:g} jam"),
                     ("Estimasi uang lembur", rp(hasil_gaji.get("uang_lembur", 0))),
                     ("Estimasi gaji bersih", rp(hasil_gaji.get("gaji_bersih", 0)))])
            + '</div>')
        if len(tersimpan) < len(minggu):
            st.caption("Presensi periode ini belum lengkap. Nilai awal tiap minggu adalah jam standarnya; "
                       "sesuaikan lalu simpan.")

        simpan, isi, berikut, hapus = st.columns(4)
        if simpan.button("Simpan presensi", type="primary", key="presensi_simpan", width="stretch"):
            gagal = [no for no, jam in enumerate(nilai, start=1) if db.simpan_presensi(pilih, periode, no, jam) is None]
            if gagal:
                st.error("Sebagian data gagal disimpan. Coba lagi.")
            else:
                usang = db.ambil_gaji_satu(pilih, periode) is not None
                flash(f"Presensi {karyawan['nama']} tersimpan."
                      + (" Jalankan ulang penggajian agar gaji ikut diperbarui." if usang else ""))
                st.rerun()
        isi.button("Isi Jam Standar", key="presensi_isi_standar", width="stretch", icon=":material/bolt:",
                   on_click=isi_jam_standar, args=(pilih, periode, ver, standar),
                   help="Mengisi semua minggu dengan jam standar sesuai kalender kerja bulan ini.")
        berikut.button("Berikutnya", key="presensi_berikutnya", width="stretch", icon=":material/arrow_forward:",
                       on_click=karyawan_berikutnya, args=(ids,),
                       help="Pindah ke karyawan sesudahnya. Simpan dulu bila ada yang diubah.")
        if hapus.button("Hapus presensi", key="presensi_hapus", disabled=not tersimpan, width="stretch"):
            dialog_hapus_presensi(karyawan, periode)

    penjelasan_kalender(periode)

    st.write("")
    with st.container(border=True):
        judul_kartu("Rekap presensi", f"Seluruh karyawan, {nama_periode(periode)}")
        hasil = tabel_presensi(periode)
        if hasil:
            tampil_html(hasil[0])
        else:
            empty_state("Belum ada presensi", "Data akan muncul di sini setelah Anda menyimpan jam kerja.")


# -----------------------------------------------------------------------------
def halaman_penggajian(periode):
    page_head("Penggajian", "Hitung gaji bulanan dari presensi yang sudah lengkap.", periode)
    status = status_penggajian(periode)
    if not status:
        empty_state("Belum ada karyawan", "Tambahkan karyawan dan isi presensi sebelum memproses gaji.")
        tautan_ke("Karyawan", "Ke menu Karyawan")
        return

    n_minggu = kal.jumlah_minggu(periode)
    siap = [s for s in status if s["minggu"] == n_minggu and s["status"] != "Sudah diproses"]
    sudah = sum(1 for s in status if s["status"] == "Sudah diproses")
    ada_gaji = [s for s in status if s["gaji"] is not None]
    belum_lengkap = [s["nama"] for s in status if s["minggu"] < n_minggu]

    # --- Proses periode: tiga kotak ringkasan; tombol Proses hanya muncul bila ada yang siap diproses
    with st.container(border=True):
        judul_kartu("Proses periode", f"{nama_periode(periode)}, {n_minggu} minggu kerja")
        kotak = st.columns(3)
        kotak[0].markdown(kpi("Sudah diproses", f"{sudah} dari {len(status)}", "karyawan", sudah == len(status)),
                          unsafe_allow_html=True)
        kotak[1].markdown(kpi("Siap diproses", len(siap), "karyawan"), unsafe_allow_html=True)
        kotak[2].markdown(kpi("Presensi belum lengkap", len(belum_lengkap), "karyawan"), unsafe_allow_html=True)
        st.write("")
        if siap:
            if st.button(f"Proses {len(siap)} karyawan", type="primary", key="gaji_proses"):
                n = proses_periode(periode)
                flash(f"{n} karyawan diproses untuk {nama_periode(periode)}.")
                st.rerun()
        if belum_lengkap:
            st.caption(f"Dilewati karena presensi belum lengkap {n_minggu} minggu: " + ", ".join(belum_lengkap) + ".")

    # --- Status per karyawan
    st.write("")
    with st.container(border=True):
        judul_kartu("Status per karyawan", "Perubahan presensi atau tarif setelah diproses ditandai “Perlu diproses ulang”")
        baris = [[no, s["nama"], badge_kelas(s["kelas"]), f"{s['minggu']}/{s['total_minggu']} minggu",
                  f"{s['gaji']['jam_lembur']:g} j" if s["gaji"] else "—",
                  rp(s["gaji"]["gaji_bersih"]) if s["gaji"] else "—", badge(s["status"], s["jenis"])]
                 for no, s in enumerate(status, start=1)]
        tampil_html(html_table(["No", "Nama", "Kelas", "Presensi", "Lembur", "Gaji bersih", "Status"], baris,
                               ["l", "l", "l", "l", "r", "r", "l"]))

    # --- Transparansi rumus
    with st.expander("Rumus perhitungan, langkah demi langkah"):
        st.markdown(
            f"- Jumlah minggu mengikuti **kalender nyata** (Senin–Minggu); {nama_periode(periode)} punya **{n_minggu} minggu kerja**.\n"
            f"- Jam standar minggu penuh **{hitung.JAM_STANDAR} jam**; minggu terpotong awal/akhir bulan = hari kerja × {hitung.JAM_PER_HARI} jam.\n"
            f"- Lembur tiap minggu = jam kerja − standar minggu itu (bila positif), dijumlah sebulan lalu dibulatkan ke atas (`math.ceil`).\n"
            f"- Uang lembur = jam lembur × tarif kelas. Gaji kotor = gaji pokok + uang lembur.\n"
            f"- Potongan BPJS **{hitung.PERSEN_POTONGAN}%** dari gaji kotor (`math.ceil`); gaji bersih dibulatkan ke bawah (`math.floor`).\n"
            f"- Hari libur nasional belum diperhitungkan.")
        if ada_gaji:
            ids_gaji = [s["id"] for s in ada_gaji]
            nama_gaji = {s["id"]: f"{s['nama']} (Kelas {s['kelas']})" for s in ada_gaji}
            jaga_pilihan("rumus_pilih", ids_gaji)
            pilih = st.selectbox("Contoh perhitungan untuk", ids_gaji, key="rumus_pilih",
                                 format_func=lambda i: nama_gaji.get(i, str(i)))
            row = next(s["gaji"] for s in ada_gaji if s["id"] == pilih)
            jam = db.ambil_presensi(periode).get(pilih, {}).get("jam", [0.0] * n_minggu)
            tampil_html(html_rumus(row, jam, periode, db.muat_kelas()))
        else:
            st.caption("Contoh dengan angka asli muncul setelah ada gaji yang diproses.")

    with st.expander("Hapus hasil gaji"):
        if not ada_gaji:
            st.caption("Belum ada hasil gaji pada periode ini.")
        else:
            nama_hapus = {s["id"]: s["nama"] for s in ada_gaji}
            opsi = [None] + list(nama_hapus)
            jaga_pilihan("hapus_gaji_pilih", opsi)
            cakupan = st.selectbox("Cakupan", opsi, key="hapus_gaji_pilih",
                                   format_func=lambda i: "Semua karyawan periode ini" if i is None else nama_hapus[i])
            if st.button("Hapus", key="hapus_gaji_buka"):
                dialog_hapus_gaji(periode, cakupan, nama_hapus.get(cakupan, ""))


# -----------------------------------------------------------------------------
def html_slip(row, jam_minggu, periode):
    hari, sisa = hitung.konversi_jam(row["jam_lembur"])
    kotor = row["gaji_pokok"] + row["uang_lembur"]
    minggu = kal.minggu_kalender(periode)
    status_minggu = hitung.ringkas_status(jam_minggu, [m[4] for m in minggu])
    baris_minggu = "".join(
        f'<div class="slip-row"><span>Minggu {no}<span class="sub">{e(kal.label_rentang(awal, akhir))}, std {std} j</span></span>'
        f'<span>{jam:g} jam &nbsp;{badge_jam(s, d)}</span></div>'
        for (no, awal, akhir, _, std), jam, (_, s, d) in zip(minggu, jam_minggu, status_minggu))
    return (
        f'<div class="slip"><div class="slip-head">'
        f'<div><div class="slip-co">PT A3 Jaya</div><div class="slip-doc">Slip Gaji Karyawan</div></div>'
        f'<div class="slip-period"><span>Periode</span><b>{e(nama_periode(periode))}</b></div></div>'
        f'<div class="slip-meta"><div><span>Nama karyawan</span><b>{e(row["nama"])}</b></div>'
        f'<div><span>Kelas pegawai</span><b>{e(row["kelas"])}</b></div></div>'
        f'<div class="slip-section">Rincian jam kerja ({len(minggu)} minggu kalender)</div>{baris_minggu}'
        f'<div class="slip-section">Pendapatan &amp; potongan</div>'
        f'<div class="slip-row"><span>Gaji pokok</span><span class="v">{rp(row["gaji_pokok"])}</span></div>'
        f'<div class="slip-row"><span>Lembur<span class="sub">{row["jam_lembur"]:g} jam = {hari} hari {sisa} jam</span></span>'
        f'<span class="v">{rp(row["uang_lembur"])}</span></div>'
        f'<div class="slip-row strong"><span>Gaji kotor</span><span class="v">{rp(kotor)}</span></div>'
        f'<div class="slip-row minus"><span>Potongan BPJS<span class="sub">{hitung.PERSEN_POTONGAN}%</span></span>'
        f'<span class="v">− {rp(row["potongan"])}</span></div>'
        f'<div class="slip-net"><span>Gaji bersih</span><b>{rp(row["gaji_bersih"])}</b></div>'
        f'<div class="slip-foot">Dokumen ini dibuat otomatis oleh Sistem Penggajian PT A3 Jaya.</div></div>')


def nama_file_aman(nama):
    """Nama karyawan -> potongan nama file aman: huruf kecil, spasi jadi garis bawah, simbol dibuang."""
    aman = re.sub(r"[^a-z0-9_]", "", nama.lower().replace(" ", "_"))
    return aman or "karyawan"


def halaman_slip(periode):
    page_head("Slip Gaji", "Pratinjau dan unduh slip gaji per karyawan.", periode)
    gaji = db.ambil_gaji(periode)
    if not gaji:
        empty_state(f"Belum ada gaji untuk {nama_periode(periode)}",
                    "Proses penggajian periode ini terlebih dahulu di menu Penggajian.")
        tautan_ke("Penggajian", "Ke menu Penggajian")
        return

    ids = [r["id"] for r in gaji]
    jaga_pilihan("slip_karyawan", ids)                 # ganti periode: pilihan lama dibuang bila tidak ada
    kiri, kanan = st.columns([3, 2], vertical_alignment="bottom")
    with kiri:
        pilih = st.selectbox(f"Karyawan ({len(gaji)} slip tersedia)", ids,
                             format_func=label_karyawan(gaji), key="slip_karyawan")
    row = next(r for r in gaji if r["id"] == pilih)
    jam = db.ambil_presensi(periode).get(pilih, {}).get("jam", [0.0] * kal.jumlah_minggu(periode))
    teks = "\n".join(lap.buat_slip(row["nama"], row["kelas"], periode, row, jam)) + "\n"
    with kanan:
        st.download_button("Unduh slip (.txt)", data=teks.encode("utf-8"), type="primary",
                           file_name=f"slip_{nama_file_aman(row['nama'])}_{periode}.txt", mime="text/plain",
                           icon=":material/download:")
    st.caption("Untuk mencetak atau menyimpan PDF, gunakan Ctrl/Cmd + P. Tampilan cetak sudah dirapikan.")
    peringatan = {s["id"]: s["status"] for s in status_penggajian(periode)}.get(pilih)
    if peringatan in ("Perlu diproses ulang", "Presensi belum lengkap"):
        st.warning("Presensi atau tarif berubah setelah gaji diproses. Lengkapi presensi lalu jalankan ulang "
                   "penggajian agar slip akurat.")
    with st.expander("Bagaimana gaji bersih ini dihitung?"):
        tampil_html(html_rumus(row, jam, periode, db.muat_kelas()))
    tampil_html(html_slip(row, jam, periode))


# -----------------------------------------------------------------------------
def bagian_tim_lembur(periode, gaji):
    """Tab 'Tim lembur': tuple -> list, kombinasi susunan tim (math.factorial), contoh tim dengan .pop(0)."""
    with st.container(border=True):
        judul_kartu("Tim lembur", "Susunan tim dari karyawan yang lembur pada periode ini")
        # tuple: daftar tetap, tidak bisa diubah; urut dari lembur terbanyak
        lembur = tuple(r["nama"] for r in sorted(gaji, key=lambda r: (-r["jam_lembur"], r["nama"]))
                       if r["jam_lembur"] > 0)
        n = len(lembur)
        if n == 0:
            empty_state("Tidak ada karyawan yang lembur", "Tim lembur muncul bila ada jam lembur pada periode ini.")
            return
        if n == 1:
            k = 1
        else:
            k = int(st.number_input("Jumlah anggota dalam satu tim", min_value=1, max_value=n,
                                    value=min(2, n), step=1, key=f"tim_k_{periode}_{n}"))
        try:
            jumlah = hitung.jumlah_susunan_tim(n, k)
        except (ValueError, TypeError):
            st.error("Jumlah susunan tim tidak dapat dihitung untuk nilai ini.")
            return

        # list: salinan tuple yang boleh diubah; .pop(0) mengambil dari urutan paling depan
        kandidat = list(lembur)
        tim = [kandidat.pop(0) for _ in range(k)]
        cadangan = [kandidat.pop(0) for _ in range(min(2, len(kandidat)))]

        kolom = st.columns(3)
        kolom[0].markdown(kpi("Karyawan lembur", n, "dari seluruh karyawan yang diproses"), unsafe_allow_html=True)
        kolom[1].markdown(kpi("Anggota per tim", k, "dipilih di atas"), unsafe_allow_html=True)
        kolom[2].markdown(kpi("Jumlah susunan tim", f"{jumlah:,.0f}".replace(",", "."),
                              f"memilih {k} dari {n} orang", True), unsafe_allow_html=True)
        st.write("")
        tampil_html(
            list_row("Contoh anggota tim", ", ".join(tim), "diambil dari lembur terbanyak")
            + list_row("Cadangan", ", ".join(cadangan) or "—",
                       "sisa kandidat berikutnya" if cadangan else "tidak ada kandidat tersisa"))
        with st.expander("Konsep Python di balik tab ini"):
            st.markdown(
                "- **tuple** menyimpan daftar lembur karena isinya tidak boleh berubah.\n"
                "- Tuple disalin ke **list** supaya anggota bisa diambil satu per satu dengan `.pop(0)`.\n"
                f"- Jumlah susunan = n! / (k! × (n − k)!) = {n}! / ({k}! × {n - k}!) "
                f"= **{jumlah:,.0f}**, dihitung dengan `math.factorial`.".replace(",", "."))
            st.code(f"lembur = {lembur!r}          # tuple\n"
                    f"kandidat = list(lembur)       # salin ke list\n"
                    f"tim = [kandidat.pop(0) for _ in range({k})]\n"
                    f"cadangan = [kandidat.pop(0) for _ in range({len(cadangan)})]", language="python")


def halaman_laporan(periode):
    page_head("Laporan", "Rekap penggajian, presensi, tim lembur, proyeksi, dan ekspor.", periode)
    tab_rekap, tab_presensi, tab_tim, tab_proyeksi, tab_ekspor = st.tabs(
        ["Rekap gaji", "Presensi", "Tim lembur", "Proyeksi", "Ekspor"])
    gaji = db.ambil_gaji(periode)

    with tab_rekap:
        if not gaji:
            empty_state(f"Belum ada gaji untuk {nama_periode(periode)}", "Proses penggajian di menu Penggajian.")
        else:
            stat = hitung.statistik_gaji([r["gaji_bersih"] for r in gaji])
            kolom = st.columns(4)
            for k, (lbl, val) in zip(kolom, [("Total pengeluaran", stat["total"]), ("Rata-rata", stat["rata"]),
                                             ("Tertinggi", stat["maks"]), ("Terendah", stat["min"])]):
                k.markdown(kpi(lbl, rp(val)), unsafe_allow_html=True)
            st.write("")
            with st.container(border=True):
                judul_kartu("Rekap penggajian", nama_periode(periode))
                baris = [[no, r["nama"], badge_kelas(r["kelas"]), f"{r['jam_lembur']:g} j", rp(r["gaji_pokok"]),
                          rp(r["uang_lembur"]), rp(r["potongan"]), rp(r["gaji_bersih"])]
                         for no, r in enumerate(gaji, start=1)]
                footer = [["", "Total", "", f"{sum(r['jam_lembur'] for r in gaji):g} j",
                           rp(sum(r["gaji_pokok"] for r in gaji)), rp(sum(r["uang_lembur"] for r in gaji)),
                           rp(sum(r["potongan"] for r in gaji)), rp(stat["total"])]]
                tampil_html(html_table(["No", "Nama", "Kelas", "Lembur", "Gaji pokok", "Uang lembur", "Potongan", "Gaji bersih"],
                                       baris, ["l", "l", "l", "r", "r", "r", "r", "r"], footer))
                st.write("")
                semua = {k["nama"] for k in db.daftar_karyawan()}
                sudah = {r["nama"] for r in gaji}
                kelas_a_lembur = {r["nama"] for r in gaji if r["kelas"] == "A" and r["jam_lembur"] > 0}
                tampil_html(chips([("Simpangan baku", rp(stat["simpangan"])), ("Galat baku", rp(stat["galat_baku"])),
                                   ("Kelas A yang lembur", ", ".join(sorted(kelas_a_lembur)) or "—"),
                                   ("Belum diproses", ", ".join(sorted(semua - sudah)) or "—")]))

    with tab_presensi:
        with st.container(border=True):
            judul_kartu("Laporan presensi mingguan", f"{nama_periode(periode)}, {ringkas_kalender(periode)}")
            hasil = tabel_presensi(periode)
            if hasil:
                tampil_html(hasil[0])
            else:
                empty_state("Belum ada presensi", "Isi presensi di menu Presensi.")

    with tab_tim:
        if not gaji:
            empty_state(f"Belum ada gaji untuk {nama_periode(periode)}",
                        "Tim lembur dibentuk dari hasil penggajian. Proses penggajian terlebih dahulu.")
        else:
            bagian_tim_lembur(periode, gaji)

    with tab_proyeksi:
        with st.container(border=True):
            judul_kartu("Proyeksi kenaikan gaji", "Kenaikan majemuk per tahun")
            opsi = ["manual"] + [r["id"] for r in gaji]
            nama_opsi = label_karyawan(gaji)
            jaga_pilihan("proj_dasar", opsi)
            dasar = st.selectbox("Dasar proyeksi", opsi, key="proj_dasar",
                                 format_func=lambda o: "Isi manual" if o == "manual" else nama_opsi(o))
            awal = 5_000_000 if dasar == "manual" else int(next(r for r in gaji if r["id"] == dasar)["gaji_bersih"])
            k1, k2, k3 = st.columns(3)
            gaji_awal = k1.number_input("Gaji bersih saat ini (Rp)", min_value=1, value=max(1, int(awal)),
                                        step=100_000, key=f"proj_gaji_{periode}_{dasar}_{awal}")
            persen = k2.number_input("Kenaikan per tahun (%)", min_value=0.0, max_value=100.0, value=5.0,
                                     step=0.5, key="proj_persen")
            tahun = k3.number_input("Jumlah tahun", min_value=1, max_value=30, value=5, step=1, key="proj_tahun")
            hasil = hitung.proyeksi_gaji(gaji_awal, persen, int(tahun))
            st.write("")
            kiri, kanan = st.columns([3, 2], gap="large")
            with kiri:
                tampil_chart(chart_proyeksi(gaji_awal, hasil))
            with kanan:
                baris = [[f"Tahun ke-{t}", rp(g), f"+ {rp(g - gaji_awal)}"] for t, g in hasil]
                tampil_html(html_table(["Tahun", "Gaji bersih", "Selisih"], baris, ["l", "r", "r"]))

    with tab_ekspor:
        with st.container(border=True):
            judul_kartu("Ekspor laporan", f"Periode {nama_periode(periode)}")
            if not gaji:
                empty_state("Belum ada data untuk diekspor", "Proses penggajian periode ini terlebih dahulu.")
            else:
                buf = io.StringIO()
                tulis = csv.writer(buf)
                tulis.writerow(["ID", "Nama", "Kelas", "Jam Lembur", "Gaji Pokok", "Uang Lembur", "Potongan", "Gaji Bersih"])
                for r in gaji:
                    tulis.writerow([r["id"], r["nama"], r["kelas"], r["jam_lembur"], r["gaji_pokok"],
                                    r["uang_lembur"], r["potongan"], r["gaji_bersih"]])
                teks = "\n".join(lap.susun_rekap(periode) + lap.susun_presensi(periode)) + "\n"
                kiri, kanan, _ = st.columns([1, 1, 2])
                kiri.download_button("Unduh CSV", data=buf.getvalue().encode("utf-8-sig"), type="primary",
                                     file_name=f"rekap_gaji_{periode}.csv", mime="text/csv",
                                     icon=":material/table_view:")
                kanan.download_button("Unduh TXT", data=teks.encode("utf-8"),
                                      file_name=f"laporan_{periode}.txt", mime="text/plain",
                                      icon=":material/description:")
                with st.expander("Pratinjau laporan teks"):
                    st.code(teks, language=None)


# =============================================================================
# 5. KERANGKA APLIKASI  (sidebar, navigasi, periode aktif)
# =============================================================================
def main():
    muat_css()
    siapkan_database()
    PETA_KELAS.clear()
    PETA_KELAS.update({k: i for i, k in enumerate(sorted(db.muat_kelas()))})

    hari_ini = date.today()
    st.session_state.setdefault("bulan", hari_ini.month)
    st.session_state.setdefault("tahun", hari_ini.year)
    tahun_opsi = sorted(set(range(hari_ini.year - 2, hari_ini.year + 2)) | {kal.pecah_periode(demo.PERIODE_DEMO)[0]})
    jaga_pilihan("tahun", tahun_opsi)
    st.session_state.setdefault("tahun", hari_ini.year)

    with st.sidebar:
        tampil_html('<div class="brand-name">PT A3 Jaya</div><div class="brand-sub">Penggajian &amp; Presensi</div>')
        st.caption("Periode aktif")
        kb, kt = st.columns([3, 2])
        bulan = kb.selectbox("Bulan", list(range(1, 13)), key="bulan", label_visibility="collapsed",
                             format_func=lambda b: BULAN[b - 1])
        tahun = kt.selectbox("Tahun", tahun_opsi, key="tahun", label_visibility="collapsed")
        tampil_html(f'<div class="side-note">{e(ringkas_kalender(f"{tahun}-{bulan:02d}"))}</div>')
        st.divider()
        with st.expander("Data contoh"):
            st.button("Muat data contoh", on_click=muat_contoh, key="demo_sidebar", width="stretch",
                      help="Mengisi 5 karyawan, presensi, dan gaji periode November 2026.")
        tampil_html('<div class="side-note">Versi 0.4</div>')

    periode = f"{tahun}-{bulan:02d}"

    # urutan = urutan alur kerja; tiap halaman menerima periode aktif lewat pembungkus kecil
    daftar = [("Dashboard", halaman_dashboard, "dashboard"), ("Karyawan", halaman_karyawan, "karyawan"),
              ("Presensi", halaman_presensi, "presensi"), ("Penggajian", halaman_penggajian, "penggajian"),
              ("Slip Gaji", halaman_slip, "slip-gaji"), ("Laporan", halaman_laporan, "laporan")]

    def bungkus(fungsi):
        def jalankan():
            fungsi(periode)
        return jalankan

    PAGES.clear()
    for urut, (judul, fungsi, alamat) in enumerate(daftar):
        PAGES[judul] = st.Page(bungkus(fungsi), title=judul, url_path=alamat, default=(urut == 0))
    st.navigation(list(PAGES.values()), position="top").run()
    tampil_flash()


main()