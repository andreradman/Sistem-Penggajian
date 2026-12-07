# CARA MENJALANKAN (Mac/Linux, dari folder proyek)
- streamlit run app.py -> buka http://localhost:8501 / https://sistem-penggajian.streamlit.app

# Sistem Penggajian & Presensi - PT A3 Jaya

Project besar Python: dari koneksi database (SQLite) sampai laporan untuk pengguna, dengan dua antarmuka
(menu teks dan aplikasi web Streamlit) yang memakai backend yang sama.
Dikembangkan dari studi kasus slip gaji PT A3 Jaya (P1 & P2). Penjelasan lengkap ada di `PENJELASAN.pdf`.

## Yang baru di versi 0.4
- **Dashboard edukatif.** Panel *Cara kerja sistem: arsitektur dan konsep Python* (alur Input -> SQLite -> Perhitungan -> Laporan).
  Panduan "Langkah bulan ini" dari v0.3 dihapus agar dashboard langsung menampilkan angka ringkasan dan grafik.
- **Presensi lebih cepat dan jelas.** Tombol **Isi Jam Standar**, pratinjau estimasi lembur/gaji secara real-time (dengan penanda
  "Belum disimpan"), peringatan non-blokir bila jam bukan kelipatan 0,5 (`math.remainder`), dan tabel *Kalender nyata*
  yang menjelaskan minggu penuh vs minggu terpotong.
- **Transparansi rumus.** Panel *Rumus perhitungan, langkah demi langkah* di Penggajian dan Slip Gaji memakai angka asli karyawan.
- **Laporan > Tim lembur.** Karyawan lembur disimpan sebagai tuple, jumlah susunan tim dihitung dengan `math.factorial`,
  lalu disalin ke list dan diambil dengan `pop(0)` (contoh tim + cadangan).
- **Penggajian.** Kartu Proses periode berisi tiga kotak ringkasan (Sudah diproses, Siap diproses, Presensi belum lengkap);
  tombol Proses hanya muncul bila ada yang siap, dan hanya memproses karyawan yang memang perlu (hasil lama tidak dihitung ulang tanpa sebab).
- **Stabilitas.** `style.css` dimuat dengan try-except (aplikasi tetap jalan tanpa file itu), `jaga_pilihan()` membuang pilihan lama
  di `session_state` saat periode/data berubah, key input mengikuti karyawan + periode, nilai awal `number_input` diamankan,
  grafik aman untuk data kosong, nama file unduhan slip disanitasi, dan teks nama di dialog di-escape.
- **Perbaikan bug backend.** `hitung_jam_lembur` kini membulatkan derau floating point sebelum `math.ceil`
  (contoh: 40,1 + 40,2 + 40,7 jam kini 1 jam lembur, bukan 2). `minta_angka` menolak `nan` dan `inf`.
  Konstanta jam kerja (`JAM_PER_HARI`, `JAM_STANDAR`) kini satu sumber di `kalender.py`.

## Yang baru di versi 0.3
- **Tampilan web lebih sederhana dan mengikuti tema.** Warna latar, teks, sidebar, dan grafik mengikuti pilihan
  Streamlit (System / Light / Dark) secara otomatis. `style.css` tidak lagi menetapkan warna dasar; ubah/hapus
  digabung jadi satu panel; logo, label huruf kapital, dan kartu bertumpuk dibuang.
- **Alur kerja lebih jelas.** Dashboard punya panduan "Langkah bulan ini" (dihapus lagi di v0.4). Navigasi berupa bilah menu di bagian atas (`st.navigation`, tanpa ikon); sidebar hanya berisi periode aktif dan data contoh. Halaman Karyawan dibagi tiga tab (Daftar, Tambah, Kelas & tarif).
  Presensi otomatis memilih karyawan yang belum lengkap dan punya tombol Berikutnya. Penggajian: tombol Proses ada di bagian atas.
- **Perbaikan:** pesan error `minta_angka` bila tanpa batas maksimum, docstring `kalender.py`, set kosong dan
  konversi tuple/list yang eksplisit di `main.py`.

## Yang baru di versi 0.2
- **Minggu kalender nyata.** Jumlah minggu sebulan mengikuti kalender (4 atau 5 minggu), bukan lagi tetap 4.
  Minggu yang terpotong di awal/akhir bulan memakai jam standar proporsional (hari kerja x 8 jam). Lihat `kalender.py`.
- **CRUD dilengkapi** di tempat yang memang diperlukan: ubah karyawan, kelola kelas & tarif (tambah/ubah/hapus),
  hapus presensi, hapus hasil gaji.
- **Antarmuka web Streamlit** (`app.py` + `style.css`) dengan dashboard, grafik, slip gaji yang bisa dicetak, dan ekspor.
- **Migrasi otomatis** database lama (minggu 1-4) ke skema baru tanpa kehilangan data.

## Menjalankan
    pip install -r requirements.txt

    streamlit run app.py          # antarmuka web  -> http://localhost:8501
    python main.py --demo         # menu teks: data contoh + semua laporan
    python main.py                # menu teks interaktif

Tanpa virtual environment pun bisa (`pip install -r requirements.txt` langsung); venv hanya disarankan agar
library tidak bentrok dengan project Python lain. Di web, tombol **Muat data contoh** (sidebar > Data contoh)
mengisi 5 karyawan, presensi November 2026, dan gajinya.

## Alur sistem
    Input (validasi.py) -> Database (database.py) -> Perhitungan (perhitungan.py)
                        -> Laporan layar / TXT / CSV (laporan.py)  -> folder laporan/
    Kalender kerja (kalender.py) dipakai database, perhitungan, laporan, dan kedua antarmuka.
    Antarmuka: main.py (menu teks)  |  app.py + style.css (web Streamlit)

## File
| File | Fungsi |
|---|---|
| main.py | Antarmuka menu teks dan mode `--demo` |
| app.py | Antarmuka web Streamlit: halaman, alur, pemanggilan backend |
| style.css | Tampilan tambahan web; warna aksen/status/kelas ada di blok "Design tokens"; latar dan teks mengikuti tema Streamlit |
| kalender.py | Jumlah minggu nyata per periode, tanggal tiap minggu, jam standar tiap minggu |
| database.py | Koneksi SQLite, pembuatan & migrasi tabel, CRUD kelas / karyawan / presensi / gaji |
| perhitungan.py | Status jam kerja, lembur, gaji, potongan, statistik NumPy, proyeksi |
| validasi.py | Input aman: loop while True + try/except/else/finally (menolak nan/inf) |
| laporan.py | Slip gaji, rekap, presensi, proyeksi, ekspor CSV & TXT |
| requirements.txt, .streamlit/config.toml | Daftar library dan konfigurasi Streamlit (tanpa tema paksa, jadi mengikuti System/Light/Dark) |
| PENJELASAN.pdf | Dokumen penjelasan sistem |

## Kalender kerja (minggu nyata)
- Minggu = Senin-Minggu menurut kalender; hanya minggu yang punya minimal 1 hari kerja (Senin-Jumat) di bulan itu yang dihitung.
- Jam standar minggu = hari kerja di bulan itu x 8 jam. Minggu penuh = 40 jam.
- Contoh November 2026 (1 Nov = Minggu): 5 minggu -> 2-8, 9-15, 16-22, 23-29 Nov (40 jam) dan 30 Nov (8 jam).
  Februari 2027: tepat 4 minggu penuh.
- Hari libur nasional belum diperhitungkan.
- Data lama minggu 1-4 tetap tersimpan. Periode yang ternyata 5 minggu (mis. Nov 2026) tampil "Presensi belum lengkap"
  sampai minggu ke-5 diisi; penggajian hanya memproses karyawan yang semua minggunya terisi.

## CRUD
| Data | Tambah | Lihat | Ubah | Hapus |
|---|---|---|---|---|
| Kelas pegawai | `tambah_kelas` | `muat_kelas` | `ubah_kelas` | `hapus_kelas` (ditolak bila masih dipakai) |
| Karyawan | `tambah_karyawan` | `daftar_karyawan`, `cari_karyawan` | `ubah_karyawan` | `hapus_karyawan` (presensi & gaji ikut terhapus) |
| Presensi | `simpan_presensi` | `ambil_presensi`, `ambil_presensi_satu` | `simpan_presensi` (upsert) | `hapus_presensi` (gaji periode itu ikut terhapus) |
| Penggajian | `simpan_gaji` | `ambil_gaji`, `ambil_gaji_satu` | `simpan_gaji` (hitung ulang) | `hapus_gaji` (satu karyawan / satu periode) |

Semua operasi tersedia di antarmuka web. Menu teks belum memiliki menu untuk ubah karyawan, kelola kelas,
dan hapus presensi/gaji (fungsinya sudah ada di `database.py`).
Perubahan kelas/tarif/presensi setelah gaji diproses menandai status "Perlu diproses ulang" di menu Penggajian.

## Peta materi -> lokasi penggunaan
| Pertemuan | Materi | Dipakai di |
|---|---|---|
| P1 | input(), if-elif-else, list 2D, indeks, `exit()` | `perhitungan.status_jam_kerja`, `main.JAM_DEMO`, `laporan.susun_presensi`, `main.main` (`exit(1)`) |
| P1 | Slip gaji kelas A/B/C, format Rp dengan `replace(",", ".")` | `laporan.buat_slip`, `laporan.format_rupiah` |
| P2 | Konversi tipe (int/float/str), f-string, `.title()`, format angka `:,.0f`, `:.2f`, `:g`, `round(x, 2)` | `validasi.py`, seluruh `laporan.py` (`:.2f` di `susun_presensi`), `perhitungan.aman_bagi` |
| P2 | Jam kerja > / == / < standar | `perhitungan.status_jam_kerja` |
| P3 | list: append, pop, del, remove, list bersarang | `main.menu_presensi` (append, `list()`, `pop()` tanpa indeks, del slice), `main.proses_penggajian` (`pop(0)`), `validasi.bersihkan_daftar_nama` (while + remove) |
| P3 | Hapus data kembar dengan filter | `validasi.bersihkan_daftar_nama` |
| P3 | tuple <-> list | `app.bagian_tim_lembur`, `main.menu_presensi` (`tuple([...])` dan `tuple(jam_minggu)`), `main.menu_tim_lembur` (`list(tuple)`), `perhitungan.status_jam_kerja` (return tuple), `kalender.minggu_kalender` (list of tuple), `KARYAWAN_DEMO` |
| P4 | dictionary, `.get()`, keys/values/items, `.pop(key)`, `dict()` | `database.DATA_KELAS`, `perhitungan.hitung_gaji`, `laporan.susun_rekap` (`dict()`), `main.proses_penggajian` (`data.pop`), `kalender.minggu_kalender` (`setdefault`) |
| P4 | tuple packing/unpacking | `for kelas, (pokok, tarif) in ...`, `gaji_pokok, tarif = ...` |
| P4 | set: irisan `&`, selisih `-` | `laporan.susun_rekap`, `main.proses_penggajian` |
| P4 | list comprehension + filter, isinstance | `perhitungan.hitung_jam_lembur`, `validasi.bersihkan_daftar_nama` |
| P4 | list/tuple/dict/set kosong | list `[]` di `main.menu_presensi`; set `set()` di `main.proses_penggajian`; dict `{}` di `database.ambil_presensi` dan `laporan.susun_rekap`; tuple `()` di `database.jalankan` |
| P5 | Operator `+ - * / // % **` | `konversi_jam` (`//`, `%`), `statistik_gaji` (`**`) |
| P5 | Modul math: fsum, prod, floor, ceil, sqrt, pow, remainder, factorial, isfinite | `perhitungan.hitung_gaji`, `hitung_jam_lembur`, `statistik_gaji`, `proyeksi_gaji`, `kelipatan_setengah_jam` (remainder), `jumlah_susunan_tim` (factorial) |
| P5 | NumPy: array, sqrt, mean, vektorisasi | `perhitungan.statistik_gaji` |
| P5 | Fungsi kustom `def` + `return` | Semua modul; contoh `hitung_potongan` (setara `hitung_total_belanja`) |
| P6 | try / except / else / finally | `app.muat_css`, `database.jalankan`, `database.migrasi_presensi`, `validasi.minta_angka`, `perhitungan.aman_bagi`, `laporan.ekspor_laporan` |
| P8 (UTS) | `while True` + `float(input())` + `ValueError` | `validasi.minta_angka` |
| Tambahan | modul `calendar` & `datetime`; Streamlit, pandas, Altair | `kalender.py`, `app.py` |

## Fitur pelengkap materi (menu teks dan web)
Empat hal di materi P1-P5 tidak muncul secara alami di penggajian, jadi dibuatkan fitur kecil agar tetap terpakai.
Ini pelengkap, bukan kebutuhan inti sistem. Tiga yang pertama ada di menu teks dan di web (Laporan > Tim lembur, Presensi); `exit()` hanya di menu teks:
- `math.factorial` (P5): `perhitungan.jumlah_susunan_tim(n, k)` menghitung banyak susunan tim k orang dari n karyawan (n! / (k! x (n-k)!)). Dipakai oleh **menu 13, Susun tim lembur** dan tab **Laporan > Tim lembur** di web.
- `list(tuple)` (P3): menu 13 menyimpan nama karyawan lembur sebagai tuple, lalu menyalinnya ke list agar bisa diambil dengan `pop(0)` untuk contoh tim dan cadangan.
- `math.remainder` (P5): `perhitungan.kelipatan_setengah_jam(jam)` memberi catatan saat input presensi bila jam bukan kelipatan 0,5 (misalnya 42.3). Sisa bagi bisa negatif, sehingga dibandingkan dengan harga mutlak. Jam tetap tersimpan; ini hanya peringatan salah ketik.
- `exit()` (P1): `main.main()` memanggil `exit(1)` bila database gagal disiapkan, supaya program berhenti dengan kode gagal.

## Skema database
- `kelas_pegawai(kelas, gaji_pokok, tarif_lembur)`
- `karyawan(id, nama UNIQUE, kelas -> kelas_pegawai)`
- `presensi(karyawan_id, periode, minggu 1-6, jam_kerja)`  UNIQUE per karyawan+periode+minggu
  (batas 1-6 hanya pengaman; jumlah minggu sebenarnya 4 atau 5 menurut `kalender.py`)
- `penggajian(karyawan_id, periode, jam_lembur, gaji_pokok, uang_lembur, potongan, gaji_bersih)`

Menghapus karyawan otomatis menghapus presensi dan gajinya (ON DELETE CASCADE).
Kelas yang masih dipakai karyawan tidak dapat dihapus (FOREIGN KEY). Kelas awal A/B/C hanya diisi saat tabel kelas masih kosong.
Database lama dengan batas minggu 1-4 dimigrasi otomatis oleh `database.migrasi_presensi()` saat program dibuka.

## Aturan hitung
- Lembur per minggu = jam kerja - jam standar minggu itu (hanya jika lebih besar), dijumlah sebulan, dibulatkan ke atas.
- Uang lembur = jam lembur x tarif kelas. Gaji kotor = gaji pokok + uang lembur.
- Potongan BPJS = 3% dari gaji kotor (dibulatkan ke atas). Gaji bersih dibulatkan ke bawah.

## Tema web
Tema mengikuti menu Streamlit (titik tiga > Settings > Theme: System / Light / Dark). Jangan menaruh bagian
`[theme]` di `.streamlit/config.toml`, karena itu memaksa satu tema. Warna aksen dan warna kelas ada di blok
"Design tokens" `style.css`; bila diubah, samakan dengan `AKSEN` dan `PALET_KELAS` di `app.py` (dipakai grafik).

## Catatan penerapan web
- Streamlit Community Cloud memakai filesystem sementara: `penggajian.db` bisa hilang saat restart. Cukup untuk demo; untuk pemakaian nyata pindahkan ke database server.
- Belum ada login. Beri autentikasi sebelum dibagikan.
- Setelah mengubah `style.css`, tekan `R` di browser (Streamlit hanya memantau file Python).
