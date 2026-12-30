# PENJELASAN LENGKAP — Proyek API Sistem Kantin

> Dokumen ini merangkum semua yang dikerjakan dan semua masalah yang dialami, dari awal sampai Postman bisa dipakai.
> Pendamping file `MEMORY.md`. Tanggal: 18 November 2026. Diperbarui: 23 November 2026.

---

## 0. Ringkasan satu menit

| Hal | Keterangan |
|---|---|
| Yang dibuat | Backend API **Sistem Kantin** (kasir + stok), tanpa frontend |
| Bahasa | Python |
| Framework | Flask + Flask-SQLAlchemy |
| Database | MySQL XAMPP, nama `db_kantin` |
| Alat demo | Postman |
| Jumlah tabel | 3: `produk`, `transaksi`, `detail_transaksi` |
| Jumlah endpoint | 8 |
| Status backend | ✅ selesai dan sudah dites |
| Status Postman | ✅ collection `Sistem Kantin` sudah dibuat, 8 request siap |
| Status server | ✅ hidup di `http://127.0.0.1:5000` |
| Isi database saat ini | 5 produk (4 contoh + Mie Ayam), 1 transaksi `TRX-001` |

---

## 1. Analogi sederhana

Bayangkan rumah makan:

| Bagian | Analogi | Di proyek |
|---|---|---|
| MySQL | Gudang | Menyimpan produk, transaksi, detail |
| Flask | Pelayan | Menerima request, memproses pesanan |
| SQLAlchemy | Penerjemah | Menerjemahkan Python ke perintah SQL |
| Postman | Pelanggan | Mengirim pesanan ke pelayan |
| JSON | Bahasa pesanan | Format data yang dikirim dan dibalas |

Alurnya:

```
Postman  ──request──▶  Flask  ──SQLAlchemy──▶  MySQL
Postman  ◀──response──  Flask  ◀──data────────  MySQL
```

Tanpa Postman, tidak ada yang bisa "memesan" karena proyek ini tidak punya tampilan web.

---

## 2. File yang dibuat dan fungsinya

| File | Fungsi |
|---|---|
| `D:\tugal proyek kl2\backend\app.py` | Semua endpoint, validasi, perhitungan, aturan bisnis |
| `D:\tugal proyek kl2\backend\models.py` | Definisi 4 tabel + relasi + `to_dict()` untuk JSON |
| `D:\tugal proyek kl2\backend\requirements.txt` | Daftar library yang dibutuhkan |
| `D:\tugal proyek kl2\backend\demo.html` | Halaman demo di browser (tombol seperti `Send` Postman), dibuka lewat `http://127.0.0.1:5000/demo` |
| `D:\tugal proyek kl2\db_kantin.sql` | Skema database siap import ke phpMyAdmin |
| `D:\tugal proyek kl2\MEMORY.md` | Catatan keputusan proyek |
| `D:\tugal proyek kl2\README.md` | Cara install, menjalankan, dan daftar endpoint |
| `D:\postman project\postman\collections\Sistem Kantin\` | Collection Postman berisi 8 request |

> Catatan: kode backend ada di folder tugas `D:\tugal proyek kl2`, sedangkan collection Postman ada di workspace Postman `D:\postman project`. Keduanya terhubung lewat alamat `http://127.0.0.1:5000`.

---

## 3. Database

### 3.1 Empat tabel dan relasinya

```
produk (1) ─────< detail_transaksi >───── (1) transaksi

pengguna (berdiri sendiri, khusus login)
```

| Tabel | Isi | Relasi |
|---|---|---|
| `produk` | Data barang, harga, stok | 1 produk bisa muncul di banyak detail |
| `transaksi` | Satu struk/nota | 1 transaksi punya banyak detail |
| `detail_transaksi` | Item yang dibeli di satu struk | Menyimpan jumlah, harga saat itu, subtotal |
| `pengguna` | Akun untuk login | Tidak berelasi ke tabel bisnis |

> Tiga tabel pertama adalah inti bisnis. `pengguna` ditambahkan khusus supaya login dicek ke database, bukan hardcode.

Aturan penting:

- `detail_transaksi.transaksi_id` → `transaksi.id`, jika transaksi dihapus detail ikut terhapus (`ON DELETE CASCADE`).
- `detail_transaksi.produk_id` → `produk.id`, produk yang punya riwayat tidak boleh dihapus (`ON DELETE RESTRICT`).
- Harga disimpan sebagai **integer rupiah**, bukan desimal.
- `harga_satuan` di detail adalah **foto harga saat transaksi**, jadi kalau harga produk berubah nanti, struk lama tidak ikut berubah.

### 3.2 Data contoh

| Produk | Harga | Stok | Stok minimum |
|---|---:|---:|---:|
| Nasi Goreng | 15.000 | 20 | 5 |
| Es Teh Manis | 5.000 | 50 | 10 |
| Ayam Geprek | 18.000 | 15 | 5 |
| Air Mineral | 3.000 | 100 | 20 |

---

## 4. Delapan endpoint

| # | Method & URL | Fungsi |
|---|---|---|
| 1 | `POST /login` | Cek username/password di tabel `pengguna` |
| 2 | `POST /produk` | Tambah produk baru |
| 3 | `GET /produk?q=&stok_menipis=` | Lihat, cari, filter stok menipis |
| 4 | `PUT /produk/<id>` | Restock / opname / edit produk |
| 5 | `DELETE /produk/<id>` | Hapus produk |
| 6 | `POST /transaksi` | Kasir: hitung, potong stok, buat struk |
| 7 | `GET /transaksi?dari=&sampai=` | Laporan + rekap |
| 8 | `GET /transaksi/<id>` | Detail satu transaksi |

### Konvensi response

| Kondisi | Status | Bentuk |
|---|---|---|
| Sukses | 200 / 201 | `{"message": "...", "data": ...}` |
| Validasi gagal | 400 | `{"message": "..."}` |
| Login salah | 401 | `{"message": "..."}` |
| Data tidak ada | 404 | `{"message": "..."}` |
| Duplikat | 409 | `{"message": "..."}` |
| Database mati | 503 | `{"message": "..."}` |

---

## 5. Semua yang dialami, langkah demi langkah

### 5.1 Mulai dari MEMORY dan file SQL

Yang pertama dilakukan: membaca `MEMORY.md` dan `db_kantin.sql`.

Tujuannya supaya tidak mengulang pembahasan lama. Dari situ diketahui:

- Database sudah diputuskan: `db_kantin`.
- Tabel bisnis: `produk`, `transaksi`, `detail_transaksi`.
- Login awalnya hardcode; sekarang memakai tabel `pengguna` dengan password hash.
- Pajak 10%.
- Uang harus integer.
- Tidak ada frontend, Postman yang jadi alat demo.

**Pelajaran:** file MEMORY mempercepat pekerjaan karena keputusan tidak diulang dari nol.

---

### 5.2 Library Python belum ada

**Gejala:** Flask, Flask-SQLAlchemy, dan PyMySQL belum terpasang.

**Solusi:** install lewat pip:

```
pip install flask flask-sqlalchemy pymysql
```

Yang terpasang:

- Flask 3.1.3
- Flask-SQLAlchemy 3.1.1
- PyMySQL 1.2.4
- SQLAlchemy 2.1.9

**Pelajaran:** kode tidak bisa jalan kalau library-nya belum ada. Daftar library disimpan di `requirements.txt` supaya orang lain bisa install dengan satu perintah.

---

### 5.3 Membuat model database

File `models.py` dibuat dengan 3 class:

- `Produk`
- `Transaksi`
- `DetailTransaksi`

Setiap class punya method `to_dict()`, yaitu pengubah data database menjadi JSON yang bisa dibaca Postman.

Contoh hasil `to_dict()` produk:

```json
{
  "id": 1,
  "barcode": "8990000000011",
  "nama": "Nasi Goreng",
  "harga": 15000,
  "stok": 20,
  "stok_minimum": 5
}
```

**Pelajaran:** satu tabel = satu class. Relasi antar tabel ditulis di model, bukan di Postman.

---

### 5.4 Membuat endpoint di `app.py`

Semua aturan bisnis ditulis di sini:

- Login mencari `username` di tabel `pengguna`, lalu mencocokkan hash password.
- Validasi nama minimal 3 karakter.
- Validasi harga lebih dari 0.
- Validasi stok tidak boleh negatif.
- Barcode tidak boleh kembar.
- Tiga mode `PUT /produk`: restock, opname, edit.
- Produk yang punya riwayat tidak boleh dihapus.
- Transaksi menghitung subtotal, total, pajak, total bayar, kembalian.
- Stok dipotong setelah semua item divalidasi.
- Kode transaksi dicari pakai `while` sampai dapat nomor yang belum dipakai.
- Laporan memakai `for` untuk menghitung rekap.

**Pelajaran:** request dari Postman harus divalidasi di server. Jangan percaya begitu saja pada input.

---

### 5.5 Menguji 39 skenario

Sebelum dipakai, backend diuji otomatis memakai database tiruan bernama `db_kantin_test`.

Kenapa database tiruan?

- Supaya data asli `db_kantin` tidak kotor.
- Supaya bisa dihapus setelah tes.

Yang diuji antara lain:

| Kelompok | Contoh yang diuji |
|---|---|
| Login | benar → 200, salah → 401 |
| Produk | tambah, barcode duplikat, nama pendek, harga 0 |
| Filter | cari `q`, filter `stok_menipis=true`, urut A-Z |
| Update | restock, opname, edit, dua mode sekaligus |
| Hapus | produk dengan riwayat → 400, produk bersih → 200 |
| Transaksi | total, pajak, kembalian, stok turun, stok kurang, nominal kurang |
| Laporan | rekap pendapatan, pajak, jumlah item, filter tanggal |
| Error | tanggal salah, produk tidak ada, transaksi tidak ada |

Hasil: **39 pemeriksaan lulus semua**.

Setelah tes, database tiruan dihapus. Database asli tetap bersih.

**Pelajaran:** tes otomatis membuktikan endpoint benar sebelum didemokan ke dosen.

---

### 5.6 Error: `can't open file 'D:\tugal proyek kl2\app.py'`

**Gejala:**

```
python.exe: can't open file 'D:\tugal proyek kl2\app.py': [Errno 2] No such file or directory
```

**Penyebab:** terminal berada di folder utama, sedangkan `app.py` ada di subfolder `backend`.

**Solusi:**

```
cd "D:\tugal proyek kl2\backend"
python app.py
```

Atau dari folder utama:

```
python backend\app.py
```

**Pelajaran:** perintah `python app.py` mencari file di folder yang sedang aktif. Cek dengan `dir` kalau ragu.

---

### 5.7 Server tidak bisa dibuka di `http://127.0.0.1:5000`

**Gejala:** browser atau Postman menulis "could not connect" / "unable to connect".

**Penyebab:** server Flask hanya hidup selama terminal `python app.py` masih terbuka. Server yang dipakai untuk tes sebelumnya sudah dimatikan.

**Solusi:**

1. Start MySQL di XAMPP.
2. Jalankan `python app.py`.
3. Biarkan terminal tetap terbuka.
4. Baru buka Postman.

**Pelajaran:**

- `127.0.0.1` = komputer sendiri (localhost).
- `5000` = port tempat Flask mendengarkan.
- Kalau terminal ditutup, server mati, Postman otomatis gagal.

---

### 5.8 Bingung soal "API key"

**Gejala:** Postman punya menu **Auth → API Key**, sehingga dikira wajib diisi.

**Kenyataan:** proyek ini **tidak memakai API key**, tetapi memakai **token Bearer** hasil login.

| Istilah | Arti | Di proyek ini |
|---|---|---|
| API key | Kunci akses dari server | Tidak dipakai |
| Token | Bukti login | Token Bearer bertanda tangan dari `POST /login`, berlaku 12 jam |
| Login | Cek username/password | Tabel `pengguna`, seed `admin` / `admin123` |

**Pelajaran:** semua endpoint bisnis wajib header `Authorization: Bearer <token>`. Di Postman, collection mengisi `{{token}}` otomatis setelah request `1. Login`; kalau mengisi manual, pilih tab **Auth → Bearer Token** atau tambahkan header tersebut.

---

### 5.9 Error 401 Unauthorized saat `POST /login`

**Gejala:** response `401 Unauthorized`.

**Penyebab:** kredensial yang dikirim salah, atau user belum ada di tabel `pengguna`.

`baca_kredensial()` sekarang membaca kredensial dari mana saja:
- JSON body (`username`, `password`)
- form-data / x-www-form-urlencoded
- query parameter
- Basic Auth header

Spasi depan/belakang juga dibuang, dan JSON tetap terbaca walau `Content-Type` Postman salah. Kalau kredensial kosong, server balas **400** dengan pesan `Body kosong. Isi username dan password (raw JSON).` Kredensial yang dikirim tetapi salah tetap **401**.

Kalau tetap 401, cek tabel `pengguna`:

```sql
SELECT id, username, LEFT(password_hash, 28) FROM db_kantin.pengguna;
```

Harus terlihat `scrypt:...`. User `admin` dibuat otomatis saat `python app.py` dijalankan.

**Penting:** jangan mengisi `password_hash` lewat phpMyAdmin dengan mengetik teks biasa atau mengosongkannya. Kolom itu harus berisi hash (awalan `scrypt:`). Hash rusak **tidak** lagi bisa dipakai login; untuk `admin` hash diperbaiki otomatis saat startup (`siapkan_admin()`), memakai `KANTIN_ADMIN_PASSWORD` atau `admin123`.

**Cara benar di Postman:**

1. Method: `POST`
2. URL: `http://127.0.0.1:5000/login`
3. Tab **Body**
4. Pilih **raw**
5. Dropdown kanan pilih **JSON**
6. Isi:

```json
{
  "username": "admin",
  "password": "admin123"
}
```

7. Klik **Send**.

Hasil yang benar:

```json
{
  "message": "Login berhasil",
  "data": {
    "username": "admin",
    "token": "eyJ1aWQiOjEsInVzZXJuYW1lIjoiYWRtaW4iLCJwdyI6Ii4uLiJ9...",
    "token_type": "Bearer",
    "expires_in": 43200
  }
}
```

Token itu dipakai di header `Authorization: Bearer <token>` untuk request lain. Setelah login, ganti password lewat `PUT /pengguna/password` (body `password_lama`, `password_baru` minimal 8 karakter). Token lama langsung gugur dan response mengembalikan token baru.

**Pelajaran:** 401 bukan berarti server rusak. Artinya data yang dikirim tidak cocok, atau token tidak ada/tidak valid/kedaluwarsa. Cek body dan header terlebih dahulu.

---

### 5.10 Bingung cara pakai Postman

Masalah yang muncul:

- Tidak tahu harus klik apa.
- Takut salah memilih method.
- Bingung membedakan nama request dan tipe HTTP.
- Tidak yakin body mana yang harus diisi.

**Solusi:** dibuat collection `Sistem Kantin` langsung di workspace Postman:

```
D:\postman project\postman\collections\Sistem Kantin
```

Collection di `postman/Sistem_Kantin.postman_collection.json` berisi 10 request dengan:

- Method sudah benar.
- URL sudah benar.
- Body JSON sudah terisi.
- Urutan sudah diberi nomor 1 sampai 10.
- Ada catatan singkat di tiap request.
- Request `1. Login` menyimpan token ke variable `{{token}}`; request 2–10 mengirim header `Authorization: Bearer {{token}}`.
- Request `9. Ganti Password` dan `10. Ganti Password (kembalikan)` menguji ganti password dan mengembalikannya ke `admin123`.

Postman Local View otomatis mendeteksi folder ini. Tidak perlu import manual.

**Pelajaran:** untuk pemula, collection yang sudah jadi lebih aman daripada mengisi request satu per satu.

---

### 5.11 Dua kebingungan lama tentang Postman

| Yang dikira | Kenyataan |
|---|---|
| "GET Users" itu menu bawaan Postman | Itu cuma **nama request** yang dibuat sendiri |
| Label "HTTP" saat Add Request itu aneh | Itu normal, artinya tipe request HTTP |

**Pelajaran:** Postman tidak punya daftar endpoint bawaan. Semua request dibuat manual atau diimport.

---

## 6. Kamus istilah

| Istilah | Arti sederhana |
|---|---|
| API | Pintu tempat program lain mengirim permintaan |
| Endpoint | Alamat spesifik di API, contoh `/produk` |
| Method | Jenis aksi: GET ambil, POST tambah, PUT ubah, DELETE hapus |
| JSON | Format data `{ "nama": "Nasi Goreng" }` |
| Request | Pesanan yang dikirim Postman |
| Response | Balasan dari server |
| Status code | Kode hasil: 200 sukses, 201 dibuat, 400 salah input, 401 belum login, 404 tidak ada, 409 duplikat |
| localhost / 127.0.0.1 | Komputer sendiri |
| Port | Nomor pintu server, Flask default 5000 |
| API key | Kunci akses, tidak dipakai di proyek ini |
| Token | Bukti login, di proyek ini token Bearer bertanda tangan (berlaku 12 jam) |
| Collection | Kumpulan request di Postman |
| Raw JSON | Body mentah berformat JSON, bukan form |

---

## 7. Cara menjalankan dari nol

### Urutan wajib

1. Buka **XAMPP Control Panel**.
2. Klik **Start MySQL**.
3. Buka terminal.
4. Masuk ke folder backend:

```
cd "D:\tugal proyek kl2\backend"
```

5. Install library (sekali saja):

```
pip install -r requirements.txt
```

6. Jalankan server:

```
python app.py
```

7. Tunggu sampai muncul:

```
* Running on http://127.0.0.1:5000
```

8. Buka **Postman → Local View → Collections → Sistem Kantin**.
9. Klik `1. Login`, lalu **Send**.
10. Kalau 200, lanjut ke request lain.

### Kalau database belum ada

1. Buka `http://localhost/phpmyadmin`.
2. Tab **Import**.
3. Pilih `D:\tugal proyek kl2\db_kantin.sql`.
4. Klik **Go**.
5. Akan terbentuk database `db_kantin` + 4 tabel + 4 produk.
6. Jalankan `python app.py`; user `admin` dibuat otomatis di tabel `pengguna`.

---

## 8. Urutan demo dan hasil yang diharapkan

| # | Request | Hasil yang benar |
|---|---|---|
| 1 | `1. Login` | 200, dapat token Bearer; otomatis disimpan ke `{{token}}` |
| 2 | `2. Tambah Produk` | 201, produk baru masuk |
| 3 | `3. Lihat Produk` | 200, 4 produk urut A-Z |
| 4 | `4. Restock / Opname / Edit` | 200, stok berubah |
| 5 | `5. Hapus Produk` | 200 kalau produk belum pernah dibeli |
| 6 | `6. Kasir / Transaksi` | 201, total 35.000, pajak 3.500, bayar 38.500, kembali 11.500 |
| 7 | `7. Laporan Transaksi` | 200, ada rekap |
| 8 | `8. Detail Transaksi` | 200, item lengkap |
| 9 | `9. Ganti Password` | 200, password jadi `admin45678`, dapat token baru |
| 10 | `10. Ganti Password (kembalikan)` | 200, password kembali `admin123`, dapat token baru |
| 11 | Transaksi jumlah 999 | **400** stok tidak cukup |
| 12 | Hapus produk yang sudah dibeli | **400** punya riwayat |

Langkah 11 dan 12 sengaja dibuat gagal. Itu bukti validasi bekerja, bukan error.

### Hitungan transaksi contoh

```
2 × Nasi Goreng  15.000 = 30.000
1 × Es Teh Manis  5.000 =  5.000
---------------------------------
total                    = 35.000
pajak 10%                =  3.500
total bayar              = 38.500
bayar                    = 50.000
kembalian                = 11.500
```

Stok setelah transaksi:

- Nasi Goreng: 20 → 18
- Es Teh Manis: 50 → 49

---

## 9. Troubleshooting

| Gejala | Penyebab | Obat |
|---|---|---|
| `can't open file app.py` | Salah folder | `cd backend` dulu |
| `Can't connect to MySQL server` | MySQL belum start | Start MySQL di XAMPP |
| `Unknown database 'db_kantin'` | SQL belum diimport | Import `db_kantin.sql` |
| `No module named 'flask'` | Library belum ada | `pip install -r requirements.txt` |
| `Access denied for user 'root'` | Password MySQL salah | Sesuaikan `KANTIN_DATABASE_URL` |
| Postman `Could not send request` | Server Flask mati | Jalankan `python app.py` |
| `401` saat login | Body bukan raw JSON / kosong | Body → raw → JSON |
| `404` di `/produk/5` | Id tidak ada | Cek id lewat `GET /produk` |
| `409` saat tambah produk | Barcode sudah dipakai | Ganti barcode |
| Collection tidak muncul | Postman belum refresh | Tutup lalu buka Postman |
| Port 5000 dipakai aplikasi lain | Bentrok | Ganti `app.run(port=5001)` |
| Tabel tidak muncul | `create_all()` tidak jalan | Pastikan `with app.app_context()` |

---

## 10. Algoritma wajib (untuk penilaian)

| Konsep | Dipakai di |
|---|---|
| `if-elif-else` | Login, validasi input, tiga mode PUT, cek stok, filter laporan |
| `for` | Loop item keranjang, hitung total, hitung rekap |
| `while` | Mencari kode `TRX-XXX` yang belum dipakai |
| Perhitungan | Subtotal, total, pajak, total bayar, kembalian, potong stok |
| Validasi | Nama, harga, stok, barcode, metode bayar, nominal, tanggal, stok cukup |

---

## 11. Bukti yang perlu di-screenshot

1. phpMyAdmin → daftar 4 tabel.
2. phpMyAdmin → tab Designer (garis relasi).
3. phpMyAdmin → isi tabel produk.
4. Postman → `1. Login` 200.
5. Postman → `3. Lihat Produk` 200.
6. Postman → `6. Kasir / Transaksi` 201 + struk.
7. Postman → `7. Laporan Transaksi` 200 + rekap.
8. Postman → transaksi stok kurang 400.
9. Postman → hapus produk beriwayat 400.
10. Terminal → tulisan `Running on http://127.0.0.1:5000`.

---

## 12. Status akhir

| Hal | Status |
|---|---|
| Database `db_kantin` | ✅ ada, 4 tabel, 5 produk, 1 transaksi, 1 user |
| Model SQLAlchemy | ✅ selesai |
| 8 endpoint | ✅ selesai |
| 3 item target (login, koneksi login, transaksi) | ✅ hijau, terverifikasi 23 Nov 2026 |
| Validasi + algoritma | ✅ selesai |
| Uji otomatis 39 skenario | ✅ lulus |
| Server lokal | ✅ hidup |
| Collection Postman | ✅ 8 request siap |
| Screenshot laporan | ⬜ belum diambil |
| Perbaikan flowchart (4 poin) | ⬜ belum |
| `README.md` proyek | ✅ dibuat |
| Export collection v2.1 | ⬜ belum |

---

## 13. Kalimat singkat untuk presentasi

> "Proyek ini adalah backend Sistem Kantin berbasis Flask dan MySQL. Ada tiga tabel bisnis berelasi (produk, transaksi, detail transaksi) ditambah tabel pengguna untuk login. Ada delapan endpoint untuk login, kelola produk, kasir, dan laporan. Karena tidak ada frontend, pengujian dilakukan lewat Postman. Validasi stok, perhitungan pajak 10%, dan penolakan hapus produk yang punya riwayat sudah diuji otomatis dengan 39 skenario."
