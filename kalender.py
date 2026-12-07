"""
kalender.py - Kalender kerja: jumlah minggu NYATA dalam satu periode (bulan)

Aturan:
  - Minggu dihitung Senin-Minggu menurut kalender sebenarnya.
  - Hanya minggu yang punya minimal 1 hari kerja (Senin-Jumat) di dalam bulan itu yang dihitung.
  - Minggu yang terpotong awal/akhir bulan ikut dihitung, dengan jam standar proporsional:
        jam standar minggu = jumlah hari kerja di bulan itu x 8 jam
    Minggu penuh = 5 hari x 8 jam = 40 jam (sama dengan standar lama).

Contoh: November 2026 (1 Nov = Minggu) punya 5 minggu kerja:
    Minggu 1: 2-8 Nov (40 jam) ... Minggu 4: 23-29 Nov (40 jam), Minggu 5: 30 Nov (8 jam).

Hari libur nasional belum diperhitungkan (semua Senin-Jumat dianggap hari kerja).

Materi yang dipakai:
  P1 list & indeks | P3 list comprehension | P4 dictionary, tuple | P5 fungsi def + return
  Tambahan: modul calendar & datetime
"""
import calendar
from datetime import date, timedelta

JAM_PER_HARI = 8
HARI_KERJA_PER_MINGGU = 5          # Senin-Jumat
JAM_STANDAR_PENUH = JAM_PER_HARI * HARI_KERJA_PER_MINGGU     # 40 jam
MAKS_MINGGU = 6                    # batas atas aman (praktiknya paling banyak 5)

NAMA_BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni",
              "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
SINGKAT_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
                 "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def pecah_periode(periode):
    """'2026-11' -> (2026, 11)."""
    tahun, bulan = periode.split("-")
    return int(tahun), int(bulan)


def minggu_kalender(periode):
    """
    Daftar minggu kerja dalam satu periode.
    Mengembalikan list of tuple: (nomor, tanggal_awal, tanggal_akhir, hari_kerja, jam_standar)
    """
    tahun, bulan = pecah_periode(periode)
    jumlah_hari = calendar.monthrange(tahun, bulan)[1]

    # kelompokkan tanggal per minggu; kunci = tanggal Senin minggu itu  [dictionary, P4]
    kelompok = {}
    for tanggal in range(1, jumlah_hari + 1):
        hari = date(tahun, bulan, tanggal)
        senin = hari - timedelta(days=hari.weekday())
        info = kelompok.setdefault(senin, [hari, hari, 0])    # [awal, akhir, hari_kerja]
        info[1] = hari
        if hari.weekday() < HARI_KERJA_PER_MINGGU:
            info[2] += 1

    hasil = []
    for senin in sorted(kelompok):
        awal, akhir, hari_kerja = kelompok[senin]
        if hari_kerja == 0:                      # minggu yang isinya hanya Sabtu/Minggu dilewati
            continue
        hasil.append((len(hasil) + 1, awal, akhir, hari_kerja, hari_kerja * JAM_PER_HARI))
    return hasil


def jumlah_minggu(periode):
    return len(minggu_kalender(periode))


def standar_per_minggu(periode):
    """List jam standar tiap minggu, contoh November 2026: [40, 40, 40, 40, 8]."""
    return [m[4] for m in minggu_kalender(periode)]


def label_rentang(awal, akhir):
    """date(2026,11,2), date(2026,11,6) -> '2-6 Nov';  satu hari -> '30 Nov'."""
    bln = SINGKAT_BULAN[awal.month - 1]
    return f"{awal.day} {bln}" if awal == akhir else f"{awal.day}-{akhir.day} {bln}"


def nama_periode(periode):
    tahun, bulan = pecah_periode(periode)
    return f"{NAMA_BULAN[bulan - 1]} {tahun}"
