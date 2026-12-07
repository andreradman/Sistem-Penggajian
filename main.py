"""
main.py - Program utama: Sistem Penggajian & Presensi PT A3 Jaya

Jalankan:
    python main.py           # mode menu interaktif
    python main.py --demo    # isi data contoh, proses gaji, tampilkan laporan
"""
import sys

import database as db
import kalender as kal
import laporan as lap
import perhitungan as hitung
import validasi as cek

PERIODE_DEMO = "2026-11"

# Data contoh: list of tuple (nama, kelas) dan list 2D jam kerja per minggu   [P1, P3, P4]
# November 2026 punya 5 minggu kerja menurut kalender; minggu ke-5 hanya 30 Nov (standar 8 jam).
KARYAWAN_DEMO = [("Andi", "A"), ("Bea", "B"), ("Citra", "C"), ("Dewi", "B"), ("Eko", "A")]
JAM_DEMO = [
    [42, 45, 40, 38, 8],
    [40, 40, 41, 39, 8],
    [44, 40, 40, 40, 8],
    [36, 40, 40, 43, 9],
    [50, 46, 40, 41, 11],
]


def tampilkan(baris):
    print("\n".join(baris))


def tampilkan_menu():
    print("\n" + "=" * 46)
    print(" SISTEM PENGGAJIAN & PRESENSI - PT A3 JAYA")
    print("=" * 46)
    for kode, teks in [
        ("1", "Tambah karyawan"),
        ("2", "Tambah banyak karyawan sekaligus"),
        ("3", "Lihat daftar karyawan"),
        ("4", "Hapus karyawan"),
        ("5", "Input presensi mingguan"),
        ("6", "Proses penggajian satu periode"),
        ("7", "Cetak slip gaji"),
        ("8", "Laporan rekap penggajian"),
        ("9", "Laporan presensi"),
        ("10", "Ekspor laporan (CSV & TXT)"),
        ("11", "Proyeksi kenaikan gaji"),
        ("12", "Isi data contoh (demo)"),
        ("13", "Susun tim lembur"),
        ("0", "Keluar"),
    ]:
        print(f" {kode:>2}. {teks}")


# ----------------------------------------------------------------- KARYAWAN
def menu_tambah(tabel_kelas):
    nama = cek.minta_teks("Nama karyawan: ").title()
    kelas = cek.minta_kelas(tabel_kelas)
    if db.tambah_karyawan(nama, kelas):
        print(f"Sukses  : {nama} (kelas {kelas}) ditambahkan.")


def menu_tambah_banyak(tabel_kelas):
    mentah = input("Nama-nama (pisahkan koma): ").split(",")
    daftar = cek.bersihkan_daftar_nama(mentah)
    if not daftar:
        print("Peringatan: tidak ada nama yang valid.")
        return
    kelas = cek.minta_kelas(tabel_kelas)
    berhasil = [n for n in daftar if db.tambah_karyawan(n, kelas)]
    print(f"Sukses  : {len(berhasil)} dari {len(daftar)} nama ditambahkan ke kelas {kelas}.")


def menu_lihat():
    rows = db.daftar_karyawan()
    if not rows:
        print("Belum ada karyawan.")
        return
    print(f"\n{'ID':<5}{'Nama':<18}{'Kelas':<6}")
    print("-" * 29)
    for r in rows:
        print(f"{r['id']:<5}{r['nama']:<18}{r['kelas']:<6}")


def menu_hapus():
    menu_lihat()
    id_k = cek.minta_bilangan_bulat("ID karyawan yang dihapus: ")
    karyawan = db.cari_karyawan(id_k)
    if karyawan is None:
        print("Gagal   : ID tidak ditemukan.")
    elif cek.konfirmasi(f"Hapus {karyawan['nama']} beserta presensi & gajinya?"):
        db.hapus_karyawan(id_k)
        print("Sukses  : karyawan dihapus.")


# ----------------------------------------------------------------- PRESENSI
def menu_presensi():
    menu_lihat()
    id_k = cek.minta_bilangan_bulat("ID karyawan: ")
    karyawan = db.cari_karyawan(id_k)
    if karyawan is None:
        print("Gagal   : ID tidak ditemukan.")
        return
    periode = cek.minta_periode()

    minggu_kerja = kal.minggu_kalender(periode)                 # jumlah minggu mengikuti kalender nyata
    jumlah = len(minggu_kerja)
    print(f"Periode {periode} punya {jumlah} minggu kerja:")
    for nomor, awal, akhir, hari_kerja, standar in minggu_kerja:
        print(f"  Minggu {nomor}: {kal.label_rentang(awal, akhir)} ({hari_kerja} hari kerja, standar {standar} jam)")

    jam_minggu = list()                                         # list kosong lewat list(), diisi append
    pilihan_koreksi = tuple([str(i) for i in range(1, jumlah + 1)])   # list -> tuple
    while True:
        while len(jam_minggu) < jumlah:
            nomor = len(jam_minggu) + 1
            jam_minggu.append(cek.minta_angka(f"Jam kerja minggu ke-{nomor} (standar {minggu_kerja[nomor - 1][4]}): ", 0, 100))
        janggal = [j for j in jam_minggu if not hitung.kelipatan_setengah_jam(j)]
        if janggal:
            print(f"Catatan : jam {janggal} bukan kelipatan 0,5 jam; periksa lagi bila salah ketik.")
        print("Jam kerja tercatat:", tuple(jam_minggu))                # list -> tuple (hanya untuk ditampilkan)
        koreksi = input(f"Nomor minggu yang salah (1-{jumlah}), u = ulangi minggu terakhir, Enter jika sudah benar: ").strip().lower()
        if koreksi == "u":
            jam_minggu.pop()                                    # pop() tanpa indeks: buang item paling akhir
        elif koreksi in pilihan_koreksi:
            del jam_minggu[int(koreksi) - 1:]                   # hapus dari minggu itu sampai akhir
        else:
            break

    for minggu, jam in enumerate(jam_minggu, start=1):
        db.simpan_presensi(id_k, periode, minggu, jam)
    print(f"Sukses  : presensi {karyawan['nama']} periode {periode} tersimpan.")


# ---------------------------------------------------------------- PENGGAJIAN
def proses_penggajian(tabel_kelas, periode=None):
    periode = periode or cek.minta_periode()
    data = db.ambil_presensi(periode)
    semua_id = {k["id"] for k in db.daftar_karyawan()}
    belum = semua_id - set(data.keys())                         # selisih set

    n_minggu = kal.jumlah_minggu(periode)
    standar = kal.standar_per_minggu(periode)
    terisi = db.ambil_minggu_terisi(periode)
    antrian = [id_k for id_k in data if terisi.get(id_k, 0) == n_minggu]   # hanya yang presensinya lengkap
    belum_lengkap = set(data.keys()) - set(antrian)
    berhasil = 0
    gagal = set()                                               # set kosong, diisi add()
    while antrian:
        id_k = antrian.pop(0)                                   # pop mengambil item sambil menghapusnya
        info = data.pop(id_k)                                   # pop pada dictionary: ambil nilai sambil menghapus kuncinya
        jam_lembur = hitung.hitung_jam_lembur(info["jam"], standar)
        hasil = hitung.hitung_gaji(info["kelas"], jam_lembur, tabel_kelas)
        if hasil is None:
            gagal.add(id_k)
            continue
        db.simpan_gaji(id_k, periode, hasil)
        berhasil += 1

    print(f"Sukses  : {berhasil} karyawan diproses untuk periode {periode}.")
    if gagal:
        print(f"Gagal   : {len(gagal)} karyawan dilewati (kelas tidak valid).")
    if belum:
        print(f"Catatan : {len(belum)} karyawan belum punya presensi periode ini.")
    if belum_lengkap:
        print(f"Catatan : {len(belum_lengkap)} karyawan dilewati karena presensi belum lengkap {n_minggu} minggu.")


def menu_slip():
    menu_lihat()
    id_k = cek.minta_bilangan_bulat("ID karyawan: ")
    karyawan = db.cari_karyawan(id_k)
    if karyawan is None:
        print("Gagal   : ID tidak ditemukan.")
        return
    periode = cek.minta_periode()
    gaji = db.ambil_gaji_satu(id_k, periode)
    presensi = db.ambil_presensi(periode).get(id_k)
    if gaji is None or presensi is None:
        print("Gagal   : belum diproses. Jalankan menu 6 terlebih dahulu.")
        return
    tampilkan(lap.buat_slip(karyawan["nama"], karyawan["kelas"], periode, gaji, presensi["jam"]))


def menu_tim_lembur():
    """Menyusun contoh tim dari karyawan yang lembur, dan menghitung banyak susunan tim yang mungkin."""
    periode = cek.minta_periode()
    lembur = tuple(sorted(r["nama"] for r in db.ambil_gaji(periode) if r["jam_lembur"] > 0))
    if not lembur:
        print("Gagal   : tidak ada karyawan lembur pada periode ini (proses penggajian dulu lewat menu 6).")
        return
    print("Karyawan lembur :", ", ".join(lembur))
    k = int(cek.minta_angka(f"Jumlah anggota tim (1-{len(lembur)}): ", 1, len(lembur)))
    print(f"Sukses  : ada {hitung.jumlah_susunan_tim(len(lembur), k)} kemungkinan tim {k} orang dari {len(lembur)} karyawan lembur.")
    kandidat = list(lembur)                                     # tuple tidak bisa diubah, jadi disalin ke list
    contoh = [kandidat.pop(0) for _ in range(k)]                # ambil k nama dari depan
    print("Contoh tim      :", ", ".join(contoh))
    print("Cadangan        :", ", ".join(kandidat) or "-")


def menu_proyeksi():
    gaji = cek.minta_angka("Gaji bersih saat ini (Rp): ", 1)
    persen = cek.minta_angka("Kenaikan per tahun (%): ", 0, 100)
    tahun = int(cek.minta_angka("Jumlah tahun proyeksi: ", 1, 30))
    tampilkan(lap.susun_proyeksi("karyawan", gaji, persen, tahun))


# --------------------------------------------------------------------- DEMO
def isi_data_contoh(tabel_kelas):
    ada = {k["nama"]: k["id"] for k in db.daftar_karyawan()}    # dict comprehension
    for (nama, kelas), jam in zip(KARYAWAN_DEMO, JAM_DEMO):
        if nama not in ada:
            ada[nama] = db.tambah_karyawan(nama, kelas)
        for minggu, jam_kerja in enumerate(jam, start=1):
            db.simpan_presensi(ada[nama], PERIODE_DEMO, minggu, jam_kerja)
    print(f"Sukses  : data contoh periode {PERIODE_DEMO} siap.")


def jalankan_demo(tabel_kelas):
    isi_data_contoh(tabel_kelas)
    proses_penggajian(tabel_kelas, PERIODE_DEMO)
    andi = next(k for k in db.daftar_karyawan() if k["nama"] == "Andi")
    gaji = db.ambil_gaji_satu(andi["id"], PERIODE_DEMO)
    jam = db.ambil_presensi(PERIODE_DEMO)[andi["id"]]["jam"]
    tampilkan(lap.buat_slip("Andi", "A", PERIODE_DEMO, gaji, jam))
    tampilkan(lap.susun_presensi(PERIODE_DEMO))
    tampilkan(lap.susun_rekap(PERIODE_DEMO))
    tampilkan(lap.susun_proyeksi("Andi", gaji["gaji_bersih"], 5, 3))
    for path in lap.ekspor_laporan(PERIODE_DEMO):
        print(f"File    : {path}")


# --------------------------------------------------------------------- MAIN
def main():
    db.siapkan_database()
    tabel_kelas = db.muat_kelas()
    if not tabel_kelas:
        print("Gagal   : database tidak dapat disiapkan. Program dihentikan.")
        exit(1)                                                 # exit() dari P1, kode 1 = berhenti karena gagal
    if "--demo" in sys.argv:
        jalankan_demo(tabel_kelas)
        return

    while True:
        tampilkan_menu()
        pilihan = input("Pilih menu: ").strip()
        if pilihan == "1":
            menu_tambah(tabel_kelas)
        elif pilihan == "2":
            menu_tambah_banyak(tabel_kelas)
        elif pilihan == "3":
            menu_lihat()
        elif pilihan == "4":
            menu_hapus()
        elif pilihan == "5":
            menu_presensi()
        elif pilihan == "6":
            proses_penggajian(tabel_kelas)
        elif pilihan == "7":
            menu_slip()
        elif pilihan == "8":
            tampilkan(lap.susun_rekap(cek.minta_periode()))
        elif pilihan == "9":
            tampilkan(lap.susun_presensi(cek.minta_periode()))
        elif pilihan == "10":
            for path in lap.ekspor_laporan(cek.minta_periode()):
                print(f"File    : {path}")
        elif pilihan == "11":
            menu_proyeksi()
        elif pilihan == "13":
            menu_tim_lembur()
        elif pilihan == "12":
            isi_data_contoh(tabel_kelas)
        elif pilihan == "0":
            print("Terima kasih. Sampai jumpa!")
            break
        else:
            print("Peringatan: menu tidak tersedia.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nProgram dihentikan oleh pengguna.")
