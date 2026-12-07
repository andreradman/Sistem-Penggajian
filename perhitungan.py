"""
perhitungan.py - Logika bisnis penggajian

Jam standar tiap minggu mengikuti kalender nyata (kalender.py): minggu penuh 40 jam,
minggu terpotong awal/akhir bulan = hari kerja x 8 jam.

Materi yang dipakai:
  P1/P2 percabangan if-elif-else, f-string | P3 list comprehension
  P4 tuple, dictionary | P5 operator aritmatika, modul math, NumPy, fungsi kustom (def)
  P6 try-except-else
"""
import math
import numpy as np

from kalender import JAM_PER_HARI, JAM_STANDAR_PENUH   # satu sumber untuk jam kerja per hari dan standar minggu penuh

JAM_STANDAR = JAM_STANDAR_PENUH   # jam kerja standar per minggu (40)
PERSEN_POTONGAN = 3               # potongan BPJS (disederhanakan)


def status_jam_kerja(jam, standar=JAM_STANDAR):
    """
    Menentukan status jam kerja satu minggu. Mengembalikan tuple (status, selisih).
    standar = jam standar minggu itu (40 untuk minggu penuh; lebih kecil untuk minggu
    yang terpotong awal/akhir bulan, lihat kalender.py).
    """
    if jam > standar:
        return ("Lembur", jam - standar)
    elif jam == standar:
        return ("Standar", 0)
    else:
        return ("Kurang", standar - jam)


def standar_default(jumlah):
    """Jam standar bila kalender tidak diberikan: semua minggu dianggap penuh (40 jam)."""
    return [JAM_STANDAR] * jumlah


def ringkas_status(jam_per_minggu, standar_per_minggu=None):
    """List of tuple (minggu, status, selisih) untuk semua minggu."""
    standar_per_minggu = standar_per_minggu or standar_default(len(jam_per_minggu))
    return [(minggu, *status_jam_kerja(jam, std))
            for minggu, (jam, std) in enumerate(zip(jam_per_minggu, standar_per_minggu), start=1)]


def hitung_jam_lembur(jam_per_minggu, standar_per_minggu=None):
    """Total lembur sebulan (kelebihan di atas standar tiap minggu), dibulatkan ke atas."""
    standar_per_minggu = standar_per_minggu or standar_default(len(jam_per_minggu))
    kelebihan = [jam - std for jam, std in zip(jam_per_minggu, standar_per_minggu) if jam > std]
    # round(..., 6) membuang derau floating point (mis. 40.1 + 40.2 + 40.7 - 120 = 1.0000000000000142)
    # supaya total yang sebenarnya bulat tidak ikut terbulatkan ke atas satu jam.
    return math.ceil(round(math.fsum(kelebihan), 6))


def konversi_jam(total_jam):
    """Mengubah jam menjadi (hari, sisa jam) memakai // dan %."""
    total = int(total_jam)
    return total // JAM_PER_HARI, total % JAM_PER_HARI


def hitung_potongan(gaji_kotor, persen):
    """Fungsi kustom bergaya hitung_total_belanja: gaji dikali persen/100."""
    return gaji_kotor * (persen / 100)


def hitung_gaji(kelas, jam_lembur, tabel_kelas):
    """
    Menghitung rincian gaji. Mengembalikan dictionary, atau None bila kelas tidak valid.
    """
    gaji_pokok, tarif = tabel_kelas.get(kelas, (0, 0))        # .get() dengan nilai default
    if gaji_pokok == 0:
        return None

    uang_lembur = math.prod([jam_lembur, tarif])               # jam x tarif
    gaji_kotor = math.fsum([gaji_pokok, uang_lembur])          # penjumlahan presisi
    potongan = math.ceil(hitung_potongan(gaji_kotor, PERSEN_POTONGAN))
    gaji_bersih = math.floor(gaji_kotor - potongan)

    return {
        "kelas": kelas,
        "gaji_pokok": gaji_pokok,
        "tarif_lembur": tarif,
        "jam_lembur": jam_lembur,
        "uang_lembur": int(uang_lembur),
        "gaji_kotor": int(gaji_kotor),
        "potongan": potongan,
        "gaji_bersih": gaji_bersih,
    }


def kelipatan_setengah_jam(jam):
    """
    True bila jam kerja berupa kelipatan 0,5 jam (40, 40.5, 41 ...). Sisa bagi dihitung dengan
    math.remainder (P5); nilainya bisa negatif, jadi yang dibandingkan adalah harga mutlaknya.
    Dipakai sebagai catatan peringatan saat input presensi, misalnya jam 42.3 patut dicek ulang.
    """
    return abs(math.remainder(jam, 0.5)) < 1e-9


def jumlah_susunan_tim(n, k):
    """
    Banyak susunan tim beranggota k orang yang bisa dipilih dari n karyawan: n! / (k! x (n - k)!).
    Dihitung dengan math.factorial (P5). Mengembalikan 0 bila k di luar 0..n.
    """
    if not 0 <= k <= n:
        return 0
    return math.factorial(n) // (math.factorial(k) * math.factorial(n - k))


def aman_bagi(a, b):
    """Pembagian yang tidak crash bila b = 0 (materi P6)."""
    try:
        hasil = a / b
    except ZeroDivisionError:
        hasil = 0.0
    else:
        hasil = round(hasil, 2)
    return hasil


def statistik_gaji(daftar_gaji):
    """Statistik gaji memakai NumPy (vektorisasi) dan modul math."""
    if not daftar_gaji:
        return {}
    larik = np.array(daftar_gaji, dtype=float)                 # list -> array NumPy
    rata = float(np.mean(larik))
    simpangan = float(np.sqrt(np.mean((larik - rata) ** 2)))   # element-wise, tanpa for
    galat_baku = aman_bagi(simpangan, math.sqrt(len(daftar_gaji)))
    return {
        "jumlah": len(daftar_gaji),
        "total": math.fsum(daftar_gaji),
        "rata": rata,
        "maks": float(np.max(larik)),
        "min": float(np.min(larik)),
        "simpangan": simpangan,
        "galat_baku": galat_baku,
    }


def proyeksi_gaji(gaji, persen_naik, tahun):
    """Proyeksi gaji per tahun dengan kenaikan majemuk (pangkat). Mengembalikan list tuple."""
    faktor = 1 + persen_naik / 100
    return [(t, math.floor(gaji * math.pow(faktor, t))) for t in range(1, tahun + 1)]