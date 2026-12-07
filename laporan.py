"""
laporan.py - Pembuatan laporan untuk pengguna (layar, TXT, CSV)

Materi yang dipakai:
  P1 list 2D | P2 f-string & format angka | P3 list bersarang
  P4 dictionary, set (irisan & selisih), list comprehension | P5 NumPy, math
  P6 try-except
"""
import csv
import os

import database as db
import kalender as kal
import perhitungan as hitung

FOLDER_LAPORAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "laporan")


def format_rupiah(angka):
    return f"Rp {angka:,.0f}".replace(",", ".")


def ambil_gaji_bersih(baris):
    """Fungsi kunci untuk pengurutan (baris[3] = gaji bersih)."""
    return baris[3]


# ------------------------------------------------------------------- SLIP
def buat_slip(nama, kelas, periode, gaji, jam_per_minggu):
    """
    Slip gaji (list baris teks). Jumlah minggu dan jam standar tiap minggu mengikuti
    kalender nyata periode tersebut (kalender.py).
    """
    lebar = 56
    garis = "-" * lebar
    minggu = kal.minggu_kalender(periode)
    standar = [m[4] for m in minggu]
    baris = [
        "", "=" * lebar, "SLIP GAJI KARYAWAN - PT A3 JAYA".center(lebar), "=" * lebar,
        f"Periode          : {kal.nama_periode(periode)} ({periode})",
        f"Nama Karyawan    : {nama}",
        f"Kelas Pegawai    : {kelas}",
        garis, "Rincian jam kerja (minggu menurut kalender):",
    ]
    status_minggu = hitung.ringkas_status(jam_per_minggu, standar)
    for (nomor, awal, akhir, _, std), jam, (_, status, selisih) in zip(minggu, jam_per_minggu, status_minggu):
        tanda = {"Lembur": f"+{selisih:g} jam", "Kurang": f"-{selisih:g} jam"}.get(status, "")
        rentang = kal.label_rentang(awal, akhir)
        baris.append(f"  Minggu {nomor} {rentang:<10}: {jam:>5g} jam (std {std:>2g})  {status} {tanda}".rstrip())

    hari, sisa = hitung.konversi_jam(gaji["jam_lembur"])
    gaji_kotor = gaji["gaji_pokok"] + gaji["uang_lembur"]
    baris += [
        garis,
        f"Gaji Pokok       : {format_rupiah(gaji['gaji_pokok']):>22}",
        f"Lembur           : {gaji['jam_lembur']:g} jam (= {hari} hari {sisa} jam)",
        f"Uang Lembur      : {format_rupiah(gaji['uang_lembur']):>22}",
        f"Gaji Kotor       : {format_rupiah(gaji_kotor):>22}",
        f"Potongan BPJS    : {format_rupiah(gaji['potongan']):>22}",
        garis,
        f"GAJI BERSIH      : {format_rupiah(gaji['gaji_bersih']):>22}",
        "=" * lebar,
    ]
    return baris


# ------------------------------------------------------------------ REKAP
def susun_rekap(periode):
    rows = db.ambil_gaji(periode)
    if not rows:
        return [f"Belum ada data penggajian untuk periode {periode}."]

    # List 2D: [nama, kelas, jam_lembur, gaji_bersih]
    tabel = [[r["nama"], r["kelas"], r["jam_lembur"], r["gaji_bersih"]] for r in rows]
    gaji_semua = [baris[3] for baris in tabel]                 # ambil satu kolom
    stat = hitung.statistik_gaji(gaji_semua)

    out = ["", "=" * 56, f"REKAP PENGGAJIAN - PT A3 JAYA - PERIODE {periode}".center(56), "=" * 56,
           f"{'No':<4}{'Nama':<16}{'Kelas':<7}{'Lembur':>8}{'Gaji Bersih':>21}", "-" * 56]
    for no, (nama, kelas, lembur, bersih) in enumerate(tabel, start=1):
        out.append(f"{no:<4}{nama:<16}{kelas:<7}{lembur:>6g} j{format_rupiah(bersih):>21}")
    out += ["-" * 56,
            f"{'Total pengeluaran gaji':<35}{format_rupiah(stat['total']):>21}",
            f"{'Rata-rata gaji bersih':<35}{format_rupiah(stat['rata']):>21}",
            f"{'Tertinggi':<35}{format_rupiah(stat['maks']):>21}",
            f"{'Terendah':<35}{format_rupiah(stat['min']):>21}",
            f"{'Simpangan baku (NumPy)':<35}{format_rupiah(stat['simpangan']):>21}",
            f"{'Galat baku rata-rata':<35}{format_rupiah(stat['galat_baku']):>21}"]

    # Dictionary penghitung per kelas
    jumlah, total = dict(), dict()                              # dictionary kosong lewat dict()
    for _, kelas, _, bersih in tabel:
        jumlah[kelas] = jumlah.get(kelas, 0) + 1
        total[kelas] = total.get(kelas, 0) + bersih
    out += ["", "Ringkasan per kelas:"]
    for kelas in sorted(jumlah.keys()):
        out.append(f"  Kelas {kelas}: {jumlah[kelas]} orang, total {format_rupiah(total[kelas])}")

    # Peringkat gaji (3 teratas)
    out += ["", "3 gaji bersih tertinggi:"]
    for urut, baris in enumerate(sorted(tabel, key=ambil_gaji_bersih, reverse=True)[:3], start=1):
        out.append(f"  {urut}. {baris[0]} - {format_rupiah(baris[3])}")

    # Operasi set: irisan dan selisih
    semua = {k["nama"] for k in db.daftar_karyawan()}
    sudah = {b[0] for b in tabel}
    kelas_a = {b[0] for b in tabel if b[1] == "A"}
    lembur = {b[0] for b in tabel if b[2] > 0}
    out.append("")
    out.append("Kelas A yang lembur : " + (", ".join(sorted(kelas_a & lembur)) or "-"))
    out.append("Belum diproses      : " + (", ".join(sorted(semua - sudah)) or "-"))
    return out


# --------------------------------------------------------------- PRESENSI
def susun_presensi(periode):
    data = db.ambil_presensi(periode)
    if not data:
        return [f"Belum ada data presensi untuk periode {periode}."]

    minggu = kal.minggu_kalender(periode)                      # jumlah kolom mengikuti kalender
    n = len(minggu)
    lebar = 16 + 6 * n + 8
    nama_list = [info["nama"] for info in data.values()]
    matriks = [info["jam"] for info in data.values()]          # list 2D: karyawan x minggu
    judul_kolom = "".join(f"{'M' + str(i):>6}" for i in range(1, n + 1))
    out = ["", "=" * lebar, f"LAPORAN PRESENSI MINGGUAN - PERIODE {periode}".center(lebar), "=" * lebar,
           f"{'Nama':<16}{judul_kolom}{'Total':>8}", "-" * lebar]
    for nama, jam in zip(nama_list, matriks):
        out.append(f"{nama:<16}" + "".join(f"{j:>6g}" for j in jam) + f"{sum(jam):>8g}")

    total_minggu = [sum(baris[k] for baris in matriks) for k in range(n)]   # jumlah tiap kolom
    rata_minggu = [hitung.aman_bagi(t, len(matriks)) for t in total_minggu]
    standar = [m[4] for m in minggu]
    out += ["-" * lebar,
            f"{'Total':<16}" + "".join(f"{t:>6g}" for t in total_minggu),
            f"{'Rata-rata':<16}" + "".join(f"{r:>6.2f}" for r in rata_minggu),
            f"{'Standar':<16}" + "".join(f"{s:>6g}" for s in standar) + f"{sum(standar):>8g}",
            "", "Kalender minggu kerja:"]
    out += [f"  M{no} = {kal.label_rentang(awal, akhir)} ({hk} hari kerja, standar {std} jam)"
            for no, awal, akhir, hk, std in minggu]
    return out


# ---------------------------------------------------------------- PROYEKSI
def susun_proyeksi(nama, gaji, persen, tahun):
    out = ["", f"Proyeksi gaji bersih {nama} (kenaikan {persen:g}%/tahun):"]
    for t, nilai in hitung.proyeksi_gaji(gaji, persen, tahun):
        out.append(f"  Tahun ke-{t}: {format_rupiah(nilai)}")
    return out


# ------------------------------------------------------------------ EKSPOR
def ekspor_laporan(periode):
    """Menyimpan rekap ke .csv dan laporan lengkap ke .txt. Mengembalikan list path."""
    rows = db.ambil_gaji(periode)
    if not rows:
        print(f"Gagal   : tidak ada data penggajian periode {periode}.")
        return []
    path_csv = os.path.join(FOLDER_LAPORAN, f"rekap_gaji_{periode}.csv")
    path_txt = os.path.join(FOLDER_LAPORAN, f"laporan_{periode}.txt")
    try:
        os.makedirs(FOLDER_LAPORAN, exist_ok=True)
        with open(path_csv, "w", newline="", encoding="utf-8") as f:
            penulis = csv.writer(f)
            penulis.writerow(["ID", "Nama", "Kelas", "Jam Lembur", "Gaji Pokok",
                              "Uang Lembur", "Potongan", "Gaji Bersih"])
            for r in rows:
                penulis.writerow([r["id"], r["nama"], r["kelas"], r["jam_lembur"],
                                  r["gaji_pokok"], r["uang_lembur"], r["potongan"], r["gaji_bersih"]])
        with open(path_txt, "w", encoding="utf-8") as f:
            f.write("\n".join(susun_rekap(periode) + susun_presensi(periode)) + "\n")
    except OSError as e:
        print(f"Gagal   : file tidak dapat ditulis ({e})")
        return []
    else:
        return [path_csv, path_txt]
