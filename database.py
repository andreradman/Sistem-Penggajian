"""
database.py - Lapisan koneksi dan operasi database (SQLite)

CRUD yang tersedia:
  kelas_pegawai : tambah_kelas, muat_kelas, ubah_kelas, hapus_kelas
  karyawan      : tambah_karyawan, daftar_karyawan, cari_karyawan, ubah_karyawan, hapus_karyawan
  presensi      : simpan_presensi (tambah/ubah), ambil_presensi, hapus_presensi
  penggajian    : simpan_gaji (tambah/ubah), ambil_gaji, hapus_gaji

Jumlah minggu per periode mengikuti kalender nyata (lihat kalender.py), bukan lagi tetap 4.

Materi yang dipakai:
  P3 list & list bersarang | P4 dictionary, tuple, set, comprehension
  P6 try-except-else-finally
"""
import os
import sqlite3

import kalender as kal

NAMA_DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "penggajian.db")

# Dictionary berisi tuple: kelas -> (gaji_pokok, tarif_lembur)   [P4]
DATA_KELAS = {
    "A": (5000000, 50000),
    "B": (4000000, 35000),
    "C": (3500000, 20000),
}

# Minggu 1..6: jumlah minggu kerja sebulan mengikuti kalender (4 atau 5, batas aman 6)
PERINTAH_PRESENSI = f"""CREATE TABLE IF NOT EXISTS presensi (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        karyawan_id INTEGER NOT NULL REFERENCES karyawan(id) ON DELETE CASCADE,
        periode     TEXT NOT NULL,
        minggu      INTEGER NOT NULL CHECK (minggu BETWEEN 1 AND {kal.MAKS_MINGGU}),
        jam_kerja   REAL NOT NULL CHECK (jam_kerja >= 0),
        UNIQUE (karyawan_id, periode, minggu)
    )"""

# List berisi perintah pembuatan tabel   [P3]
PERINTAH_TABEL = [
    """CREATE TABLE IF NOT EXISTS kelas_pegawai (
        kelas        TEXT PRIMARY KEY,
        gaji_pokok   INTEGER NOT NULL,
        tarif_lembur INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS karyawan (
        id    INTEGER PRIMARY KEY AUTOINCREMENT,
        nama  TEXT NOT NULL UNIQUE,
        kelas TEXT NOT NULL REFERENCES kelas_pegawai(kelas)
    )""",
    PERINTAH_PRESENSI,
    """CREATE TABLE IF NOT EXISTS penggajian (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        karyawan_id INTEGER NOT NULL REFERENCES karyawan(id) ON DELETE CASCADE,
        periode     TEXT NOT NULL,
        jam_lembur  REAL NOT NULL,
        gaji_pokok  INTEGER NOT NULL,
        uang_lembur INTEGER NOT NULL,
        potongan    INTEGER NOT NULL,
        gaji_bersih INTEGER NOT NULL,
        UNIQUE (karyawan_id, periode)
    )""",
]


def buka_koneksi():
    """Membuka koneksi ke file database. Mengembalikan None bila gagal."""
    try:
        koneksi = sqlite3.connect(NAMA_DB)
        koneksi.row_factory = sqlite3.Row          # hasil bisa diakses lewat nama kolom
        koneksi.execute("PRAGMA foreign_keys = ON")
    except sqlite3.Error as e:
        print(f"Gagal   : koneksi database bermasalah ({e})")
        return None
    else:
        return koneksi


def jalankan(sql, parameter=(), ambil=False):
    """
    Menjalankan satu perintah SQL dengan penanganan error lengkap.
    - ambil=True  -> mengembalikan list baris hasil SELECT
    - ambil=False -> mengembalikan id baris terakhir
    - gagal       -> mengembalikan None
    """
    koneksi = buka_koneksi()
    if koneksi is None:
        return None
    try:
        kursor = koneksi.execute(sql, parameter)
        hasil = kursor.fetchall() if ambil else kursor.lastrowid
    except sqlite3.IntegrityError as e:
        koneksi.rollback()
        print(f"Gagal   : data melanggar aturan database ({e})")
        return None
    except sqlite3.Error as e:
        koneksi.rollback()
        print(f"Gagal   : kesalahan database ({e})")
        return None
    else:
        koneksi.commit()           # hanya jalan kalau try sukses
        return hasil
    finally:
        koneksi.close()            # selalu dijalankan, sukses maupun gagal


def migrasi_presensi():
    """
    Database versi lama membatasi minggu 1-4 (CHECK constraint). SQLite tidak bisa mengubah
    CHECK langsung, jadi tabel dibangun ulang dan seluruh data lama dipindahkan.
    Aman dijalankan berulang: bila sudah versi baru, tidak melakukan apa-apa.
    """
    baris = jalankan("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'presensi'",
                     ambil=True) or []
    if not baris or "AND 4" not in baris[0]["sql"]:
        return False
    koneksi = buka_koneksi()
    if koneksi is None:
        return False
    try:
        koneksi.execute("PRAGMA foreign_keys = OFF")
        koneksi.executescript(
            "BEGIN;"
            "ALTER TABLE presensi RENAME TO presensi_lama;"
            + PERINTAH_PRESENSI + ";"
            "INSERT INTO presensi (id, karyawan_id, periode, minggu, jam_kerja) "
            "SELECT id, karyawan_id, periode, minggu, jam_kerja FROM presensi_lama;"
            "DROP TABLE presensi_lama;"
            "COMMIT;")
    except sqlite3.Error as e:
        koneksi.rollback()
        print(f"Gagal   : migrasi tabel presensi bermasalah ({e})")
        return False
    else:
        return True
    finally:
        koneksi.close()


def siapkan_database():
    """Membuat tabel, memigrasi database lama, dan mengisi kelas awal HANYA bila master kosong."""
    for sql in PERINTAH_TABEL:
        jalankan(sql)
    migrasi_presensi()
    # Kelas awal hanya diisi saat tabel masih kosong, supaya kelas yang sengaja dihapus
    # lewat menu CRUD tidak muncul lagi setiap program dibuka.
    if not muat_kelas():
        for kelas, (gaji_pokok, tarif) in DATA_KELAS.items():      # unpacking bersarang
            jalankan("INSERT OR IGNORE INTO kelas_pegawai VALUES (?, ?, ?)",
                     (kelas, gaji_pokok, tarif))


def muat_kelas():
    """Membaca master kelas dari database menjadi dictionary {kelas: (pokok, tarif)}."""
    baris = jalankan("SELECT * FROM kelas_pegawai ORDER BY kelas", ambil=True) or []
    return {r["kelas"]: (r["gaji_pokok"], r["tarif_lembur"]) for r in baris}


def tambah_kelas(kelas, gaji_pokok, tarif_lembur):
    return jalankan("INSERT INTO kelas_pegawai (kelas, gaji_pokok, tarif_lembur) VALUES (?, ?, ?)",
                    (kelas, int(gaji_pokok), int(tarif_lembur)))


def ubah_kelas(kelas, gaji_pokok, tarif_lembur):
    return jalankan("UPDATE kelas_pegawai SET gaji_pokok = ?, tarif_lembur = ? WHERE kelas = ?",
                    (int(gaji_pokok), int(tarif_lembur), kelas))


def hapus_kelas(kelas):
    """Hanya berhasil bila tidak ada karyawan di kelas itu (dijaga FOREIGN KEY)."""
    return jalankan("DELETE FROM kelas_pegawai WHERE kelas = ?", (kelas,))


# ---------------------------------------------------------------- KARYAWAN
def tambah_karyawan(nama, kelas):
    return jalankan("INSERT INTO karyawan (nama, kelas) VALUES (?, ?)", (nama, kelas))


def daftar_karyawan():
    return jalankan("SELECT * FROM karyawan ORDER BY id", ambil=True) or []


def cari_karyawan(id_karyawan):
    hasil = jalankan("SELECT * FROM karyawan WHERE id = ?", (id_karyawan,), ambil=True)
    return hasil[0] if hasil else None


def ubah_karyawan(id_karyawan, nama, kelas):
    return jalankan("UPDATE karyawan SET nama = ?, kelas = ? WHERE id = ?", (nama, kelas, id_karyawan))


def hapus_karyawan(id_karyawan):
    return jalankan("DELETE FROM karyawan WHERE id = ?", (id_karyawan,))


# ---------------------------------------------------------------- PRESENSI
def simpan_presensi(id_karyawan, periode, minggu, jam_kerja):
    """Tambah atau ubah (upsert) jam kerja satu minggu."""
    if not 1 <= minggu <= kal.jumlah_minggu(periode):
        print(f"Gagal   : periode {periode} hanya punya {kal.jumlah_minggu(periode)} minggu kerja.")
        return None
    return jalankan(
        """INSERT INTO presensi (karyawan_id, periode, minggu, jam_kerja)
           VALUES (?, ?, ?, ?)
           ON CONFLICT (karyawan_id, periode, minggu)
           DO UPDATE SET jam_kerja = excluded.jam_kerja""",
        (id_karyawan, periode, minggu, jam_kerja))


def ambil_presensi(periode):
    """
    Mengembalikan dict {id: {"nama", "kelas", "jam": [m1..mN], "terisi": [True/False x N]}}.
    N = jumlah minggu kalender periode; minggu yang belum diisi bernilai 0.0 dan terisi=False.
    """
    n = kal.jumlah_minggu(periode)
    baris = jalankan(
        """SELECT k.id, k.nama, k.kelas, p.minggu, p.jam_kerja
           FROM presensi p JOIN karyawan k ON k.id = p.karyawan_id
           WHERE p.periode = ? ORDER BY k.id, p.minggu""",
        (periode,), ambil=True) or []
    hasil = {}
    for r in baris:
        info = hasil.setdefault(r["id"], {"nama": r["nama"], "kelas": r["kelas"],
                                          "jam": [0.0] * n, "terisi": [False] * n})
        if 1 <= r["minggu"] <= n:
            info["jam"][r["minggu"] - 1] = r["jam_kerja"]
            info["terisi"][r["minggu"] - 1] = True
    return hasil


def ambil_presensi_satu(id_karyawan, periode):
    """{minggu: jam_kerja} milik satu karyawan pada satu periode (hanya minggu yang sudah diisi)."""
    baris = jalankan(
        "SELECT minggu, jam_kerja FROM presensi WHERE karyawan_id = ? AND periode = ?",
        (id_karyawan, periode), ambil=True) or []
    return {r["minggu"]: r["jam_kerja"] for r in baris}


def ambil_minggu_terisi(periode):
    """{karyawan_id: jumlah minggu yang sudah punya presensi}."""
    baris = jalankan(
        "SELECT karyawan_id, COUNT(*) AS n FROM presensi WHERE periode = ? GROUP BY karyawan_id",
        (periode,), ambil=True) or []
    return {r["karyawan_id"]: r["n"] for r in baris}


def hapus_presensi(id_karyawan, periode):
    """Menghapus presensi satu karyawan di satu periode, beserta gaji periode itu (agar tidak yatim)."""
    hasil = jalankan("DELETE FROM presensi WHERE karyawan_id = ? AND periode = ?", (id_karyawan, periode))
    if hasil is not None:
        hapus_gaji(periode, id_karyawan)
    return hasil


# --------------------------------------------------------------- PENGGAJIAN
def simpan_gaji(id_karyawan, periode, g):
    return jalankan(
        """INSERT INTO penggajian
             (karyawan_id, periode, jam_lembur, gaji_pokok, uang_lembur, potongan, gaji_bersih)
           VALUES (?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT (karyawan_id, periode) DO UPDATE SET
             jam_lembur = excluded.jam_lembur, gaji_pokok = excluded.gaji_pokok,
             uang_lembur = excluded.uang_lembur, potongan = excluded.potongan,
             gaji_bersih = excluded.gaji_bersih""",
        (id_karyawan, periode, g["jam_lembur"], g["gaji_pokok"],
         g["uang_lembur"], g["potongan"], g["gaji_bersih"]))


def ambil_gaji(periode):
    return jalankan(
        """SELECT k.id, k.nama, k.kelas, g.jam_lembur, g.gaji_pokok,
                  g.uang_lembur, g.potongan, g.gaji_bersih
           FROM penggajian g JOIN karyawan k ON k.id = g.karyawan_id
           WHERE g.periode = ? ORDER BY k.id""",
        (periode,), ambil=True) or []


def ambil_gaji_satu(id_karyawan, periode):
    for r in ambil_gaji(periode):
        if r["id"] == id_karyawan:
            return r
    return None


def hapus_gaji(periode, id_karyawan=None):
    """Menghapus hasil gaji satu karyawan, atau seluruh karyawan di periode itu bila id_karyawan=None."""
    if id_karyawan is None:
        return jalankan("DELETE FROM penggajian WHERE periode = ?", (periode,))
    return jalankan("DELETE FROM penggajian WHERE periode = ? AND karyawan_id = ?", (periode, id_karyawan))
