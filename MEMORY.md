# MEMORY.md — Proyek API Sistem Kantin

> **Baca file ini dulu sebelum mengerjakan apa pun.**
> Ini catatan lengkap dari sesi 18 November 2026. Tujuan: sesi baru langsung paham tanpa mengulang pembahasan.

---

## 0. Status cepat

| Hal | Status |
|---|---|
| Tugas | Bikin API backend **Sistem Kantin** (kasir + manajemen stok) |
| Stack | Python + Flask + Flask-SQLAlchemy + PyMySQL |
| Database | MySQL XAMPP, nama `db_kantin`, user `root`, **password kosong** |
| Skema SQL | ✅ `D:\tugal proyek kl2\db_kantin.sql` (salinan lama: `D:\postman project\database\kantin.sql`) |
| Backend Flask | ✅ `D:\tugal proyek kl2\backend\` — 9 endpoint (8 + ganti password), auth Bearer, sudah dites |
| Collection Postman | ✅ `D:\tugal proyek kl2\postman\Sistem_Kantin.postman_collection.json` — 10 request + token otomatis |
| Flowchart | ✅ `flowchart_kantin.drawio`; 4 perbaikan selesai 30 Des 2026 |
| Bukti database | ✅ `laporan\bukti-database\` — 5 screenshot phpMyAdmin (tabel, Designer, data) |
| GitHub | ✅ `https://github.com/marcel957/sistem-kantin` (publik) + CI GitHub Actions |
| Langkah berikutnya | Tidak ada yang wajib; opsional: jalankan Docker Compose di mesin ber-Docker (CI sudah membuktikan) |

> **Update 19 Nov 2026:** backend & collection Postman sudah selesai. Status di tabel ini sudah disinkronkan dengan isi folder saat ini.

> **Update 23 Nov 2026:** 3 item target sudah hijau. Bukti ada di tabel bawah.

> **Update 27 Des 2026:** packaging deploy selesai — Postman v2.1 + environment, `openapi.yaml`, 50 test pytest, `Dockerfile` + `compose.yaml`, README cara deploy. Detail di bagian 17.

> **Update 30 Des 2026:** auth nyata (token Bearer bertanda tangan + middleware di 8 endpoint bisnis + `PUT /pengguna/password`), 58 test pytest, Postman 10 request, OpenAPI valid, screenshot phpMyAdmin, 4 perbaikan flowchart, repo GitHub + CI (pytest + Docker Compose + Newman). Detail di bagian 18.

### Checklist 3 item (23 Nov 2026)

| Item | Status | Bukti |
|---|---|---|
| Fitur login | ✅ | `POST /login` → 200 (kredensial benar), 401 (salah) |
| Koneksi login | ✅ | Request Postman `1. Login` + body raw JSON tersambung ke Flask |
| Mengisi transaksi | ✅ | `TRX-001` tersimpan: 2 Nasi + 1 Es Teh, total 35.000, pajak 3.500, bayar 38.500, kembali 11.500 |

---

## 1. Profil user & gaya kerja

- Bahasa Indonesia, santai, **pemula**.
- Benci penjelasan panjang. Minta versi **"caveman"**: pendek, poin, tabel, langsung kerja.
- Suka langkah bernomor + blok copy-paste + path file yang jelas.
- Windows. Python sudah terinstall. XAMPP sudah terinstall. Root MySQL tanpa password.
- Tugas kelompok. **Tidak wajib frontend** — Postman jadi alat demo.
- Pernah bingung: "GET Users" dikira menu bawaan Postman, dan label "HTTP" saat Add Request. Ingat: itu normal.

**Aturan menjawab:** maksimal ±1 layar. Jangan ulang teori. Kalau perlu detail, taruh di tabel. Jangan mengubah keputusan tanpa tanya.

---

## 2. Ketentuan tugas (dari dosen)

1. **Analisis & flowchart wajib** — flowchart alur logika bisnis untuk setiap fitur/endpoint, dibuat **sebelum** ngoding.
2. **Database** — minimal 2 tabel berelasi, pakai **SQLAlchemy**. Boleh SQLite atau MySQL/XAMPP. → Kita pakai MySQL.
3. **Minimal 5 endpoint** — POST data master & transaksi, GET (tampil/filter), PUT (update data/status), DELETE. Tidak wajib frontend.
4. **Algoritma dasar** — wajib ada `if-elif-else`, `for`/`while`, perhitungan/manipulasi data, dan validasi input.

**Kita punya 8 endpoint, 4 tabel (3 berelasi + `pengguna`), semua algoritma terpenuhi.**

---

## 3. Keputusan final (jangan diubah tanpa tanya)

| Topik | Keputusan |
|---|---|
| Tema | Sistem Kantin: kasir + manajemen stok |
| Acuan alur | Flowchart user `flowchart_kantin.drawio` |
| Database | MySQL XAMPP `db_kantin` |
| Tabel | `produk`, `transaksi`, `detail_transaksi` (3 tabel berelasi) + `pengguna` (login) |
| Login | Tabel `pengguna`, password di-hash, seed `admin` / `admin123` (bisa `KANTIN_ADMIN_PASSWORD`), token Bearer bertanda tangan 12 jam |
| Pajak | 10% (`PAJAK_PERSEN = 10`) |
| Metode bayar | `tunai`, `qris`, `debit` |
| Uang | Integer rupiah. **Jangan float.** |
| Stok menipis | Cukup field `peringatan_stok` di response. Tidak ada WA/email |
| Cetak struk | Cukup response JSON. Tidak ada printer |
| Export PDF | Skip. JSON + screenshot sudah cukup |
| Barcode | Kolom opsional, input manual. Tidak ada scanner |
| Frontend | Tidak ada |
| Postman | Workspace Local View di `D:\postman project`, collection nanti bernama `Sistem Kantin` |

---

## 4. Skema database

**Source of truth:** `database/kantin.sql`. Kalau ubah kolom, ubah SQL + model + request Postman sekaligus.

### `pengguna` (login)

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT AI PK | |
| username | VARCHAR(50) | unik, wajib |
| password_hash | VARCHAR(255) | hash Werkzeug, wajib |
| created_at | DATETIME | auto |

> Seed otomatis saat `python app.py`: user `admin`, password `admin123` atau `KANTIN_ADMIN_PASSWORD` (disimpan sebagai hash). Hash valid tidak diubah saat startup; hash rusak diperbaiki saat startup.

### `produk` (master)

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT AI PK | |
| barcode | VARCHAR(50) NULL | unik, boleh kosong |
| nama | VARCHAR(100) | wajib |
| harga | INT | ≥ 0 |
| stok | INT | ≥ 0, default 0 |
| stok_minimum | INT | ≥ 0, default 5 |
| created_at | DATETIME | auto |
| updated_at | DATETIME | auto update |

### `transaksi` (header/struk)

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT AI PK | |
| kode | VARCHAR(20) | unik, format `TRX-001` |
| tanggal | DATETIME | default sekarang |
| total | INT | ≥ 0 |
| pajak | INT | ≥ 0 |
| total_bayar | INT | ≥ 0 |
| metode_bayar | VARCHAR(20) | tunai/qris/debit |
| nominal_bayar | INT | ≥ 0 |
| kembalian | INT | ≥ 0 |

### `detail_transaksi` (item)

| Kolom | Tipe | Aturan |
|---|---|---|
| id | INT AI PK | |
| transaksi_id | INT FK → `transaksi.id` | ON DELETE CASCADE |
| produk_id | INT FK → `produk.id` | ON DELETE RESTRICT |
| jumlah | INT | > 0 |
| harga_satuan | INT | snapshot harga saat transaksi |
| subtotal | INT | harga_satuan × jumlah |

**Relasi:**
- 1 `transaksi` → banyak `detail_transaksi`
- 1 `produk` → banyak `detail_transaksi`
- `ON DELETE RESTRICT` pada produk = produk yang punya riwayat tidak bisa dihapus.

**Data contoh sudah ada di SQL:**
Nasi Goreng 15.000 (stok 20) · Es Teh Manis 5.000 (50) · Ayam Geprek 18.000 (15) · Air Mineral 3.000 (100).

---

## 5. Endpoint final (8 + ganti password)

Semua endpoint bisnis wajib header `Authorization: Bearer <token>`. Publik: `GET /`, `GET /demo`, `POST /login`.

| # | Method & URL | Fungsi | Bagian flowchart |
|---|---|---|---|
| 1 | `POST /login` | cek tabel `pengguna`, balas token Bearer | Login |
| 2 | `POST /produk` | tambah produk | Input Data Produk Baru |
| 3 | `GET /produk?q=&stok_menipis=` | lihat + filter | Lihat Daftar Stok |
| 4 | `PUT /produk/<id>` | restock / opname / edit (3 mode) | Restock, Opname, Edit |
| 5 | `DELETE /produk/<id>` | hapus produk | Edit/Hapus |
| 6 | `POST /transaksi` | kasir: keranjang → hitung → potong stok → struk | Kasir |
| 7 | `GET /transaksi?dari=&sampai=` | laporan + rekap | Laporan |
| 8 | `GET /transaksi/<id>` | detail 1 transaksi | Cetak Struk |
| 9 | `PUT /pengguna/password` | ganti password (`password_lama`, `password_baru` ≥ 8); token lama gugur | Tambahan |

**Konvensi response:**
- Sukses: `{"message": "...", "data": ...}`
- Error: `{"message": "..."}`
- Status: 200 OK, 201 Created, 400 validasi, 401 login salah/token tidak valid, 404 tidak ada, 409 duplikat.

---

## 6. Aturan bisnis per endpoint

### 1. `POST /login`
- Body: `{"username": "admin", "password": "admin123"}`
- Cari `username` di tabel `pengguna`, lalu cek hash password.
- Cocok → 200 `{"message":"Login berhasil","data":{"username":"admin","token":"<token>","token_type":"Bearer","expires_in":43200}}`
- Salah → 401 `{"message":"Username atau password salah"}`
- Hash rusak/kosong ditolak saat login (tidak ada lagi perbaikan hash lewat login).
- Token = `itsdangerous.URLSafeTimedSerializer(SECRET_KEY, salt="kantin-login")` berisi `{uid, username, pw: sha256(password_hash)[:16]}`; umur default 12 jam (`KANTIN_TOKEN_MAX_AGE`).
- Dekorator `@wajib_login` memeriksa `Authorization: Bearer <token>` + user + sidik hash → 401 JSON kalau gagal.
- Password **tidak boleh** disimpan plaintext; pakai `generate_password_hash` / `check_password_hash`.

### 9. `PUT /pengguna/password` (tambahan)
- Wajib Bearer token. Body: `{"password_lama": "...", "password_baru": "..."}`.
- Validasi: keduanya wajib (400), `password_baru` ≥ 8 karakter (400), beda dari lama (400), `password_lama` salah → 401 `"Password lama salah"`.
- Sukses → 200 `{"message":"Password berhasil diganti. Token lama sudah tidak berlaku.","data":{"username","token","token_type","expires_in"}}`; token lama langsung gugur.

### 2. `POST /produk`
- Body: `{"barcode":"...", "nama":"...", "harga":15000, "stok":20, "stok_minimum":5}`
- Validasi:
  - `nama` wajib, minimal 3 karakter → 400
  - `harga` int > 0 → 400
  - `stok` int ≥ 0 → 400
  - `stok_minimum` int ≥ 0 → 400
  - `barcode` duplikat → 409
- Sukses → 201 + data produk.

### 3. `GET /produk`
- `q` → cari di `nama` atau `barcode` (LIKE).
- `stok_menipis=true` → filter `stok <= stok_minimum`.
- Urut nama A-Z.
- 200 + array.

### 4. `PUT /produk/<id>`
- 404 kalau produk tidak ada.
- **Mode ditentukan isi body, urutan cek:**
  1. Ada `tambah_stok` → **restock**. Nilai int > 0. `stok += tambah_stok`.
  2. Ada `stok` → **opname**. Nilai int ≥ 0. `stok = stok` (set fisik).
  3. Selain itu → **edit** `nama` / `harga` / `barcode` / `stok_minimum`.
- Kalau `tambah_stok` dan `stok` dikirim bersamaan → 400 "pilih salah satu".
- Sukses → 200 + produk terbaru.

Contoh:
```json
{ "tambah_stok": 5 }
{ "stok": 18 }
{ "nama": "Nasi Goreng Spesial", "harga": 16000 }
```

### 5. `DELETE /produk/<id>`
- Tidak ada → 404.
- Punya `detail_transaksi` → 400 `{"message":"Produk punya riwayat transaksi, tidak bisa dihapus"}`.
- Aman → 200 `{"message":"Produk dihapus"}`.

### 6. `POST /transaksi`
Body:
```json
{
  "metode_bayar": "tunai",
  "nominal_bayar": 50000,
  "items": [
    { "produk_id": 1, "jumlah": 2 },
    { "produk_id": 2, "jumlah": 1 }
  ]
}
```
Validasi:
- `items` tidak kosong → 400
- `metode_bayar` ∈ tunai/qris/debit → 400
- tiap `produk_id` ada → 404/400
- tiap `jumlah` int > 0 → 400
- stok cukup untuk semua item → 400 `"Stok X tidak cukup"`
- `nominal_bayar` int ≥ 0
- total_bayar dihitung dulu; kalau `nominal_bayar < total_bayar` → 400

Hitung:
```
subtotal   = harga_satuan × jumlah        (per item, for loop)
total      = jumlah semua subtotal
pajak      = round(total × 10%)
total_bayar= total + pajak
kembalian  = nominal_bayar − total_bayar
```
Kode:
```
nomor = 1
while Transaksi.query.filter_by(kode=f"TRX-{nomor:03d}").first():
    nomor += 1
```
Efek:
- stok tiap produk dikurangi
- simpan 1 transaksi + banyak detail (satu commit)
- `peringatan_stok` = produk yang stok barunya `<= stok_minimum`
- response 201 berisi struk

Contoh response:
```json
{
  "message": "Transaksi berhasil",
  "data": {
    "kode": "TRX-001",
    "tanggal": "2026-11-18 20:00:00",
    "items": [
      {"produk_id":1,"nama_produk":"Nasi Goreng","jumlah":2,"harga_satuan":15000,"subtotal":30000},
      {"produk_id":2,"nama_produk":"Es Teh Manis","jumlah":1,"harga_satuan":5000,"subtotal":5000}
    ],
    "total": 35000,
    "pajak": 3500,
    "total_bayar": 38500,
    "metode_bayar": "tunai",
    "nominal_bayar": 50000,
    "kembalian": 11500,
    "peringatan_stok": []
  }
}
```

### 7. `GET /transaksi`
- Query opsional `dari` & `sampai` format `YYYY-MM-DD`.
- Filter inklusif: `tanggal >= dari 00:00` dan `tanggal < sampai + 1 hari`.
- Format tanggal salah → 400.
- Urut terbaru dulu.
- `rekap` dihitung pakai `for`:
  - `jumlah_transaksi`
  - `total_pendapatan` (sum `total_bayar`)
  - `total_pajak`
  - `total_item` (sum `jumlah` semua detail)

Response:
```json
{
  "message": "Laporan transaksi",
  "data": [ ... ],
  "rekap": {
    "jumlah_transaksi": 1,
    "total_pendapatan": 38500,
    "total_pajak": 3500,
    "total_item": 3
  }
}
```

### 8. `GET /transaksi/<id>`
- 404 kalau tidak ada.
- 200 + transaksi + semua item.

---

## 7. Contoh hitungan (buat demo)

2 Nasi Goreng × 15.000 = 30.000
1 Es Teh × 5.000 = 5.000
**total = 35.000**
pajak 10% = **3.500**
**total_bayar = 38.500**
bayar 50.000 → **kembalian 11.500**

Stok: Nasi 20 → 18 · Es Teh 50 → 49.

---

## 8. Algoritma wajib → lokasi

| Konsep | Dipakai di |
|---|---|
| `if-elif-else` | login, validasi stok, metode bayar, 3 mode PUT, cek stok minimum, filter laporan |
| `for` | loop item keranjang, rekap laporan |
| `while` | generate kode `TRX-XXX` unik |
| Perhitungan | subtotal, total, pajak, total_bayar, kembalian, update stok |
| Validasi | semua endpoint (field wajib, angka positif, produk ada, stok cukup, tanggal valid) |

---

## 9. Flowchart

**File:** `D:\tugal proyek kl2\flowchart_kantin.drawio`
(salinan lama: `C:\penyimpanan utama\Download\flowchart_kantin.drawio`)
**Judul diagram:** Sistem Kasir & Manajemen Stok Kantin

Alur: `Login → Menu Utama → Kasir / Laporan / Stok → Database → Selesai`

**4 perbaikan yang perlu dicek:**
1. Panah **"Opname"** sekarang mulai dari "Input Jumlah Restock" → pindahkan ke belah ketupat **"Pilih Aksi?"**.
2. Ada **2 panah** dari "Pilih Aksi?" ke "Input Jumlah Restock" (satu tanpa label) → hapus yang tanpa label.
3. Panah login gagal balik ke kotak "Login" → balikkan ke **"Input Username dan password"**.
4. (Opsional) Tambah belah ketupat **"Pembayaran berhasil?"** sebelum "Cetak Struk"; Tidak → balik ke "Pilih Metode Pembayaran".

**Pemetaan fitur flowchart ke realita API:**
- "Cetak Struk" = response JSON, bukan printer.
- "Export PDF" = skip, JSON + screenshot.
- "Kirim Notifikasi Stok Menipis" = field `peringatan_stok`.
- "Scan Barcode" = input `barcode` manual.

---

## 10. Runbook MySQL / XAMPP

1. XAMPP Control Panel → **Start MySQL** + **Start Apache**.
2. `http://localhost/phpmyadmin` → tab **Import** → pilih `database/kantin.sql` → Go.
   - SQL otomatis membuat `db_kantin`.
   - Hasil: 4 tabel (`produk`, `transaksi`, `detail_transaksi`, `pengguna`) + 4 produk contoh.
   - Cek relasi di tab **Designer**.
3. Install library (dari folder backend):
   ```
   cd D:\tugal proyek kl2\backend
   pip install -r requirements.txt
   ```
4. Config Flask:
   ```python
   app.config["SQLALCHEMY_DATABASE_URI"] = \
       "mysql+pymysql://root:@localhost/db_kantin?charset=utf8mb4"
   app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
   ```
5. Setelah model dibuat:
   ```python
   with app.app_context():
       db.create_all()
       siapkan_admin()
   ```
   `siapkan_admin()` membuat user `admin` kalau tabel `pengguna` masih kosong.
6. Jalankan (dari folder backend):
   ```
   cd D:\tugal proyek kl2\backend
   python app.py
   ```
   Server: `http://127.0.0.1:5000`

**Urutan nyala:** XAMPP → `python app.py` → Postman. Dibalik = error.

**Troubleshooting:**

| Gejala | Obat |
|---|---|
| `Can't connect to MySQL server` | Start MySQL di XAMPP |
| `Access denied for user 'root'` | Pastikan password kosong: `root:@` |
| `Unknown database 'db_kantin'` | Import SQL dulu |
| `No module named 'pymysql'` | `pip install pymysql` |
| Port 3306 in use | Stop MySQL lain / ganti XAMPP ke 3307 + ubah URI |
| Tabel tidak muncul | `create_all()` harus di dalam `with app.app_context():` |
| `Cannot add foreign key constraint` | Import SQL satu file sekaligus, jangan tabel satu-satu |

---

## 11. Postman

**Status:** ✅ Collection `Sistem Kantin` v2.1 — 10 request di `postman/Sistem_Kantin.postman_collection.json` (request 1 menyimpan `{{token}}`; request 2–10 membawa `Authorization: Bearer {{token}}`; request 9–10 ganti password lalu kembalikan ke `admin123`). Lulus 24 assertion via Newman terhadap MySQL XAMPP (30 Des 2026). Workspace lama di `D:\postman project` tetap ada tapi di-ignore dari repo.

**Workspace:** Local View → `D:\postman project`.
`.postman/resources.yaml` menunjuk workspace id `1c15ef89-2541-4106-8efd-6332f02331e7`. Semua isi folder `postman/` otomatis terdaftar.

**Alur bikin collection:**
1. Collections → **+** → Blank Collection → nama `Sistem Kantin`.
2. **⋯ pada collection → Add request**. Kalau muncul pilihan tipe → pilih **HTTP**.
3. Rename request lewat sidebar (klik 2x / klik kanan → Rename).
4. Method di kiri URL. URL placeholder `http://` cuma contoh.
5. Untuk POST: **Body → raw → JSON**.
6. Simpan **Ctrl+S**. Export: **⋯ → Export → Collection v2.1**.
7. Environment/variable: `baseUrl = http://127.0.0.1:5000`, pakai `{{baseUrl}}/produk`.

**Test script (tab Scripts → Post-response / Tests):**
```js
pm.test("Status 200", function () {
  pm.response.to.have.status(200);
});
```

**Jebakan:**
- Lupa pilih method / lupa Body raw JSON.
- "GET Users" bukan menu bawaan — itu nama buatan sendiri.
- Label "HTTP" saat Add Request itu normal.
- `jsonplaceholder` cuma latihan, **bukan** untuk tugas.
- Server Flask mati → "Could not send request".
- Request di luar collection → hilang.

**Rencana tes (urut):**

| # | Request | Harap |
|---|---|---|
| 1 | POST /login admin/admin123 | 200 |
| 2 | POST /produk Nasi 15000 stok 20 | 201 |
| 3 | POST /produk Es Teh 5000 stok 50 | 201 |
| 4 | GET /produk | 200, 2+ produk |
| 5 | PUT /produk/1 `{"tambah_stok":5}` | 200, stok naik |
| 6 | POST /transaksi (2 nasi + 1 teh, tunai 50000) | 201, total 35000, pajak 3500, bayar 38500, kembali 11500 |
| 7 | POST /transaksi jumlah 999 | **400** stok kurang |
| 8 | GET /transaksi?dari=2026-11-01&sampai=2026-11-18 | 200 + rekap |
| 9 | DELETE /produk/1 | **400** punya riwayat |
| 10 | POST produk baru → DELETE | 200 |
| 11 | PUT /produk/2 `{"stok":48}` | 200 opname |

Langkah 7 & 9 sengaja gagal = bukti validasi. Screenshot semua.

---

## 12. Struktur folder aktual

```
D:\tugal proyek kl2\
├── backend\
│   ├── app.py               ✅ 9 endpoint + auth Bearer + /demo
│   ├── models.py            ✅ 4 model (termasuk Pengguna) + relasi
│   ├── init_db.py, wsgi.py  ✅ seed startup & entry point Gunicorn
│   ├── demo.html            ✅ halaman demo browser (menyimpan token)
│   └── requirements.txt     ✅ (root)
├── postman\                 ✅ collection 10 request + environment
├── tests\                   ✅ 58 test pytest
├── .github\workflows\ci.yml ✅ pytest + OpenAPI + Docker Compose + Newman
├── laporan\bukti-database\  ✅ 5 screenshot phpMyAdmin
├── db_kantin.sql            ✅ skema 4 tabel + 4 produk contoh
├── flowchart_kantin.drawio  ✅ 4 perbaikan selesai 30 Des 2026
├── Dockerfile, compose.yaml, .env.example, .dockerignore
├── openapi.yaml             ✅ OpenAPI 3.0.3 valid (9 endpoint + bearerAuth)
├── MEMORY.md, PENJELASAN.md, AGENTS.md, README.md
└── .venv\                   (lokal, di-ignore)

Folder `postman project\` (embed repo Postman lama) di-ignore dari repo root.
```

**requirements.txt:**
```
flask
flask-sqlalchemy
pymysql
```

---

## 13. TODO berikutnya

- [x] Import `db_kantin.sql` ke XAMPP — DB berisi 4 produk contoh (per `PENJELASAN.md`).
- [x] Perbaiki 4 poin flowchart (user / agent) — 30 Des 2026.
- [x] Buat `backend/models.py` — Produk, Transaksi, DetailTransaksi + relasi + `to_dict()`.
- [x] Buat `backend/app.py` — config MySQL, 8 endpoint, validasi, algoritma.
- [x] Buat `backend/requirements.txt`.
- [x] Jalankan `python app.py` — server `http://127.0.0.1:5000`.
- [x] Tes Postman (39 skenario); collection `Sistem Kantin` 8 request sudah dibuat.
- [x] Fitur login — `POST /login` 200/401 terverifikasi 23 Nov 2026.
- [x] Koneksi login — request Postman `1. Login` + body JSON tersambung ke Flask.
- [x] Mengisi transaksi — `TRX-001` tersimpan (total 35.000, pajak 3.500, bayar 38.500, kembali 11.500).
- [x] Tabel `pengguna` + login database (password hash) — 23 Nov 2026.
- [x] Screenshot phpMyAdmin (tabel + Designer + data) — 30 Des 2026, 5 file di `laporan\bukti-database\`.
- [x] Tulis `README.md` (cara install, run, daftar endpoint) — 23 Nov 2026; diperbarui dengan cara deploy Docker/VPS — 27 Des 2026.
- [x] Export collection v2.1 untuk dikumpulkan — `postman/Sistem_Kantin.postman_collection.json` + environment — 27 Des 2026.
- [x] Tulis `PENJELASAN.md` — dokumentasi lengkap + troubleshooting.
- [x] `openapi.yaml` (OpenAPI 3.0.3) — 27 Des 2026.
- [x] Test otomatis pytest (`tests/`) — 50 test lulus — 27 Des 2026.
- [x] `Dockerfile`, `compose.yaml`, `.env.example`, `.dockerignore` — 27 Des 2026 (validasi schema).
- [x] Auth nyata: token Bearer + `@wajib_login` di 8 endpoint bisnis + `PUT /pengguna/password` + `KANTIN_SECRET_KEY`/`KANTIN_TOKEN_MAX_AGE`/`KANTIN_ADMIN_PASSWORD` — 30 Des 2026.
- [x] Repo Git + GitHub `marcel957/sistem-kantin`, CI GitHub Actions (pytest + OpenAPI + Docker Compose + Newman) — 30 Des 2026.
- [x] Venv lokal `.venv` (Python 3.15.2) untuk pytest — 30 Des 2026.

---

## 14. Larangan / jangan dilakukan

- Jangan pakai skema lama `menu` + `pesanan` — sudah dibuang.
- Jangan simpan password plaintext — pakai hash (`generate_password_hash`).
- Jangan hapus tabel `pengguna`; login sekarang membaca tabel itu.
- Jangan bikin frontend.
- Jangan pakai `float` untuk uang.
- Jangan lupa validasi input di setiap endpoint.
- Jangan pakai `jsonplaceholder` untuk tugas.
- Jangan ubah nama tabel/kolom tanpa update SQL + model + collection Postman.
- Jangan lupa `with app.app_context(): db.create_all()`.
- Jangan tes Postman sebelum Flask jalan.
- Jangan bikin penjelasan panjang ke user. Pendek. Tabel. Langkah.

---

## 15. Catatan implementasi Flask

- `PAJAK_PERSEN = 10`
- `METODE_BAYAR = ["tunai", "qris", "debit"]`
- Baca JSON: `data = request.get_json(silent=True) or {}`
- Untuk transaksi: validasi semua item dulu → baru kurangi stok → `db.session.add(...)` → `db.session.commit()` → kalau error `db.session.rollback()`.
- Generate kode pakai `while`.
- Filter tanggal: `datetime.strptime`, akhir hari pakai `< sampai + timedelta(days=1)`.
- `to_dict()` untuk semua model; tanggal format `"%Y-%m-%d %H:%M:%S"`.
- Login: `baca_kredensial()` menerima JSON (force), form, query, Basic Auth; spasi dibuang; kalau kosong balas 400.
- Hash password diawali `scrypt:` / `pbkdf2:` / `argon2`. Hash kosong/rusak **ditolak** saat login; hanya `admin` yang diperbaiki saat startup `siapkan_admin()` (pakai `KANTIN_ADMIN_PASSWORD` atau `admin123`). Jangan ditulis manual di phpMyAdmin.
- Auth: `SECRET_KEY` dari `KANTIN_SECRET_KEY` (default dev), `TOKEN_MAX_AGE` dari `KANTIN_TOKEN_MAX_AGE` (default 43200), serializer salt `kantin-login`, payload `{uid, username, pw}` dengan `pw = sha256(password_hash)[:16]`, dekorator `@wajib_login` menempel ke semua endpoint kecuali `/`, `/demo`, `/login`.
- `app.run(debug=True)` untuk demo.
- Model `created_at`/`updated_at` boleh pakai `db.func.now()`; kolom sudah ada di SQL.

---

## 16. Riwayat singkat

1. User tanya cara pakai Postman (bahasa bayi) → dijelaskan koleksi, request, method, body, variable, export.
2. User bingung "GET Users" & "HTTP" → diklarifikasi: nama request buatan sendiri, HTTP = tipe request.
3. User tunjukkan ketentuan tugas (flowchart, 2 tabel, 5 endpoint, algoritma) → rencana awal `menu` + `pesanan`.
4. User pilih tema **Sistem Kantin**, Python sudah ada.
5. User pilih **MySQL/XAMPP**, root tanpa password.
6. User punya flowchart lebih lengkap (`flowchart_kantin.drawio`) → rencana diubah: 3 tabel (`produk`, `transaksi`, `detail_transaksi`), 8 endpoint, login, pajak 10%, laporan.
7. `database/kantin.sql` dibuat dan siap diimport.
8. `MEMORY.md` + `AGENTS.md` dibuat untuk kelanjutan sesi.
9. `backend/models.py`, `app.py`, dan `requirements.txt` dibuat.
10. Backend dites 39 skenario; error path, port server, 401 login, dan alur Postman diatasi.
11. 23 Nov 2026: tabel `pengguna` ditambahkan; login pindah dari hardcode ke database dengan password hash.
12. `README.md` dan `requirements.txt` diperbarui; halaman demo browser `/demo` ditambahkan.
11. Collection Postman `Sistem Kantin` berisi 8 request dibuat di `D:\postman project`.
12. `PENJELASAN.md` ditulis; status `MEMORY.md` disinkronkan pada 19 Nov 2026.
13. 27 Des 2026: packaging deploy — Postman v2.1 + environment, `openapi.yaml`, 50 test pytest, `Dockerfile` multi-stage + Gunicorn, `compose.yaml` (API + MySQL 8.4), README cara deploy lokal/VPS.
14. 30 Des 2026: auth nyata (Bearer token, middleware, ganti password), 4 perbaikan flowchart, screenshot phpMyAdmin via XAMPP portable, Postman 10 request, OpenAPI valid, 58 test pytest, repo GitHub + CI (pytest + Docker Compose + Newman).

---

## 17. Packaging deploy (27 Des 2026)

| Item | File | Status / bukti |
|---|---|---|
| Postman Collection v2.1 | `postman/Sistem_Kantin.postman_collection.json` + `...environment.json` | 8 request, 20 assertion; lulus 2× run berturut-turut via Newman 6.2.3 |
| OpenAPI 3.0.3 | `openapi.yaml` | 8 endpoint + `/` + `/demo`; valid via `openapi-spec-validator` dan Redocly (5 warning gaya) |
| Test otomatis | `tests/` + `pytest.ini` + `requirements-dev.txt` | 50 test lulus (SQLite sementara, tidak menyentuh MySQL) |
| Container | `Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example` | multi-stage, non-root, Gunicorn 2 worker; MySQL 8.4 + healthcheck + volume `db_data`; schema Compose valid |
| README deploy | `README.md` | Docker Compose lokal, VPS Ubuntu + reverse proxy Caddy, XAMPP, Postman, test, troubleshooting |

**Perubahan kode kecil:**
- `backend/app.py`: `url_database()` mendukung `KANTIN_DATABASE_URL` (prioritas), komponen `KANTIN_DB_*` (untuk Compose, aman untuk password karakter khusus), atau default XAMPP; `siapkan_database()` dipakai bersama `__main__` dan `init_db.py`.
- `backend/wsgi.py` untuk Gunicorn; `backend/init_db.py` untuk `create_all()` + seed admin saat container start.
- `requirements.txt` dipin; gunicorn hanya diinstal di non-Windows.

**Catatan / risiko:**
- Docker CLI/daemon belum terpasang di laptop; `compose.yaml` baru divalidasi terhadap schema compose-spec, belum `docker compose up`.
- MySQL/MariaDB XAMPP tidak sedang jalan saat packaging; test API memakai SQLite. Koneksi MySQL 8.4 memakai `cryptography` untuk auth `caching_sha2_password`.
- Image runtime tidak membawa pytest; test dijalankan di host.
- Catatan 27 Des 2026: endpoint lain belum memakai auth (token login dummy) — sudah diganti 30 Des 2026 (lihat bagian 18).

---

## 18. Auth, bukti, dan rilis (30 Des 2026)

| Item | File | Status / bukti |
|---|---|---|
| Auth Bearer | `backend/app.py` | `POST /login` → token itsdangerous (12 jam) berisi sidik hash password; `@wajib_login` di 8 endpoint bisnis; 401 tanpa token/ngawur/kedaluwarsa; `/`, `/demo`, `/login` publik |
| Ganti password | `PUT /pengguna/password` | Validasi lama/baru/sama/min 8; token lama langsung gugur; token baru dikembalikan; tanpa token → 401 |
| Seed admin | `siapkan_admin()` | Pakai `KANTIN_ADMIN_PASSWORD` atau `admin123`; hash valid tidak disentuh; perbaikan hash lewat login dihapus |
| Demo browser | `backend/demo.html` | Simpan token dari response login, kirim `Authorization: Bearer` di request lain |
| Test otomatis | `tests/` (baru: `test_auth.py`) | 58 test pytest lulus (Python 3.15.2, `.venv`); fixture `client` login otomatis, `client_tanpa_token` untuk uji 401 |
| Postman | `postman/Sistem_Kantin.postman_collection.json` | 10 request, 24 assertion; request 2–10 pakai `{{token}}`; request 9–10 ganti password lalu kembalikan; lulus Newman 6.2.3 2× ke MySQL XAMPP |
| OpenAPI | `openapi.yaml` | `bearerAuth`, security global + override publik, response 401 di endpoint terlindungi, path `/pengguna/password`, `GantiPasswordRequest`; valid via `openapi-spec-validator` |
| Docker Compose | `compose.yaml`, `.env.example` | Tambah `KANTIN_SECRET_KEY`, `KANTIN_TOKEN_MAX_AGE`, `KANTIN_ADMIN_PASSWORD` |
| CI | `.github/workflows/ci.yml` | Job `test`: pytest + validasi OpenAPI; job `docker`: `docker compose up -d --build`, tunggu sehat, Newman ke stack Docker, cek tabel MySQL, down -v |
| Screenshot DB | `laporan/bukti-database/` | `01-tabel-db-kantin.png`, `02-designer-relasi.png` (4 tabel + 3 relasi), `03-data-produk.png`, `04-data-transaksi.png`, `05-data-pengguna.png` (hash scrypt) |
| Flowchart | `flowchart_kantin.drawio` | 4 perbaikan: edge login salah balik ke input kredensial; opname dari "Pilih Aksi?"; edge ganda restock dihapus; diamond "Pembayaran Berhasil?" (tidak → pilih metode bayar) |
| Git/GitHub | `https://github.com/marcel957/sistem-kantin` | Repo publik; `.venv`, `.env`, `postman project/` di-ignore |

**Perbaikan diagram (flowchart):**
1. Edge `e_valid_no` (validasi login gagal) diarahkan ke node input username/password `-HhrrbbZkgp5ZODgYpqL-5`, bukan ke node login.
2. `e_s2_s6` (opname) sumbernya node keputusan "Pilih Aksi?" `s2`, bukan node edit.
3. Edge duplikat tak berlabel `-HhrrbbZkgp5ZODgYpqL-3` dihapus; restock hanya lewat `e_s2_s4`.
4. Diamond `k7` "Pembayaran Berhasil?" ditambahkan; "Tidak" kembali ke pilih metode bayar `k5`, "Ya" lanjut cetak struk; node bawah digeser.

**Catatan / risiko:**
- Docker Desktop/WSL2 tidak ada di laptop (tanpa admin) → runtime Docker dibuktikan lewat job `docker` GitHub Actions, bukan lokal.
- MySQL/Apache yang dipakai untuk screenshot & Newman adalah XAMPP portable di `D:\xampp` (bukan XAMPP terinstal); hentikan prosesnya kalau tidak dipakai.
- `postman project/` (repo Postman Local View lama) di-ignore dari repo root dan tidak diubah.
- Token disimpan di memori (variabel JS) halaman demo; belum ada refresh token/revoke terpusat — cukup untuk tugas.
