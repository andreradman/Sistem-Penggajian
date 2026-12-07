"""
validasi.py - Input aman dari pengguna

Materi yang dipakai:
  P2 input() & konversi tipe | P3 list (append, remove) | P4 isinstance, dictionary.keys()
  P5 math (isfinite) | P6/P8 while True + try-except-else-finally
"""
import math
from datetime import datetime


def minta_teks(pesan):
    while True:
        teks = input(pesan).strip()
        if teks:
            return teks
        print("Peringatan: isian tidak boleh kosong!")


def minta_angka(pesan, minimum=0, maksimum=None):
    """Meminta angka desimal sampai valid (pola UTS P8)."""
    percobaan = 0
    valid = False
    angka = 0.0
    while not valid:
        try:
            angka = float(input(pesan))
        except ValueError:
            print("Peringatan: input harus berupa angka!")
        else:
            di_luar = angka < minimum or (maksimum is not None and angka > maksimum)
            if not math.isfinite(angka):          # float() menerima 'nan' dan 'inf'; keduanya bukan angka yang wajar
                print("Peringatan: input harus berupa angka biasa (bukan nan atau inf)!")
            elif di_luar and maksimum is None:
                print(f"Peringatan: nilai minimal {minimum}.")
            elif di_luar:
                print(f"Peringatan: nilai harus di antara {minimum} dan {maksimum}.")
            else:
                valid = True
        finally:
            percobaan += 1
            if not valid and percobaan % 3 == 0:
                print("Tips    : ketik angka saja, desimal pakai titik (contoh 42.5).")
    return angka


def minta_bilangan_bulat(pesan):
    while True:
        try:
            nilai = int(input(pesan))
        except ValueError:
            print("Peringatan: input harus berupa bilangan bulat!")
        else:
            return nilai


def minta_kelas(tabel_kelas):
    while True:
        kelas = input(f"Kelas pegawai ({'/'.join(tabel_kelas.keys())}): ").strip().upper()
        if kelas in tabel_kelas.keys():
            return kelas
        print("Peringatan: kelas pegawai tidak valid!")


def minta_periode():
    """Periode format YYYY-MM, contoh 2026-11."""
    while True:
        teks = input("Periode (YYYY-MM, contoh 2026-11): ").strip()
        try:
            tanggal = datetime.strptime(teks, "%Y-%m")
        except ValueError:
            print("Peringatan: format periode salah!")
        else:
            return tanggal.strftime("%Y-%m")


def bersihkan_daftar_nama(daftar):
    """Merapikan daftar nama: buang kosong, Title Case, hapus duplikat (urutan tetap)."""
    bersih = [n.strip().title() for n in daftar if isinstance(n, str)]
    while "" in bersih:                       # pola while + remove (P3 Tugas 1)
        bersih.remove("")
    return [n for i, n in enumerate(bersih) if n not in bersih[:i]]   # filter duplikat


def konfirmasi(pesan):
    return input(f"{pesan} (y/n): ").strip().lower() == "y"