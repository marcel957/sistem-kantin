# Sistem Kantin — API Backend

API backend kasir + manajemen stok untuk tugas sekolah. Tanpa frontend; pengujian memakai Postman, OpenAPI, atau halaman demo browser.

Stack: **Python + Flask + Flask-SQLAlchemy + PyMySQL + MySQL 8.4**, dideploy dengan **Docker Compose** + Gunicorn.

---

## Isi paket

| File / folder | Fungsi |
|---|---|
| `backend/app.py` | 8 endpoint API + `PUT /pengguna/password` + halaman `/demo` |
| `backend/models.py` | Model `Produk`, `Transaksi`, `DetailTransaksi`, `Pengguna` |
| `backend/wsgi.py` | Entry point Gunicorn |
| `backend/init_db.py` | `create_all()` + seed user `admin` saat container start |
| `backend/demo.html` | Halaman demo browser (opsional) |
| `db_kantin.sql` | Skema 4 tabel + 4 produk contoh (di-mount ke MySQL container) |
| `Dockerfile` | Image multi-stage, non-root, Gunicorn 2 worker |
| `compose.yaml` | Service `api` + `db` (MySQL 8.4), healthcheck, volume `db_data` |
| `.env.example` | Template kredensial & port; salin menjadi `.env` |
| `requirements.txt` | Dependency runtime (versi dipin) |
| `requirements-dev.txt` | Dependency tes (`pytest`, `PyYAML`) |
| `openapi.yaml` | Spesifikasi OpenAPI 3.0.3 untuk 9 endpoint (termasuk ganti password) |
| `postman/Sistem_Kantin.postman_collection.json` | Collection Postman v2.1, 10 request + test otomatis |
| `postman/Sistem_Kantin.postman_environment.json` | Environment `baseUrl` |
| `tests/` | Test otomatis pytest (database SQLite sementara) |
| `.github/workflows/ci.yml` | CI: pytest + validasi OpenAPI + Docker Compose + Newman |
| `laporan/bukti-database/` | Screenshot phpMyAdmin: tabel, Designer, data |
| `PENJELASAN.md` | Dokumentasi belajar lengkap + troubleshooting |
| `flowchart_kantin.drawio` | Flowchart alur sistem |

---

## Deploy cepat dengan Docker Compose

Prasyarat: Docker Engine 24+ dan Compose v2 (`docker compose version`). Di Windows pakai Docker Desktop + WSL2.

```bash
# 1. Siapkan environment (wajib diganti untuk deploy publik)
cp .env.example .env
# edit .env -> ganti MYSQL_ROOT_PASSWORD, MYSQL_PASSWORD, KANTIN_SECRET_KEY,
# KANTIN_ADMIN_PASSWORD

# 2. Build image dan jalankan api + db
docker compose up -d --build

# 3. Cek status dan log
docker compose ps
docker compose logs -f api

# 4. Tes dari host
curl http://127.0.0.1:5000/
```

Tanpa `.env`, Compose memakai kredensial **development** (`kantin_root_dev` / `kantin_dev_password`) supaya demo lokal langsung jalan. Jangan pakai kredensial itu di server publik.

Saat pertama kali volume `db_data` dibuat, MySQL otomatis menjalankan `db_kantin.sql` (4 tabel + 4 produk contoh). Container `api` menunggu `db` sehat, menjalankan `init_db.py` (membuat tabel yang belum ada + seed `admin` / `admin123` atau `KANTIN_ADMIN_PASSWORD`), lalu start Gunicorn di port `5000`.

| Variabel `.env` | Default | Keterangan |
|---|---|---|
| `MYSQL_ROOT_PASSWORD` | `kantin_root_dev` | Password root MySQL (hanya internal container) |
| `MYSQL_USER` | `kantin` | User aplikasi; jangan diisi `root` |
| `MYSQL_PASSWORD` | `kantin_dev_password` | Password user aplikasi |
| `KANTIN_SECRET_KEY` | `kantin_dev_secret_ganti_di_produksi` | Kunci penandatangan token Bearer; wajib diganti acak di server publik |
| `KANTIN_TOKEN_MAX_AGE` | `43200` | Umur token login (detik), default 12 jam |
| `KANTIN_ADMIN_PASSWORD` | `admin123` | Password admin saat pertama kali seed; setelah itu ganti lewat `PUT /pengguna/password` |
| `API_BIND` | `127.0.0.1` | Alamat bind API di host; `0.0.0.0` hanya untuk demo/LAN |
| `API_PORT` | `5000` | Port API di host |

Port MySQL `3306` sengaja **tidak** dipublish ke host. Untuk mengakses database dari host gunakan `docker compose exec db mysql ...`.

> Mengubah `MYSQL_PASSWORD` di `.env` setelah volume `db_data` terbentuk tidak mengubah password di database. Untuk instalasi baru, reset dengan `docker compose down -v` (menghapus volume/data) lalu `docker compose up -d --build`.

### Perintah harian

```bash
docker compose stop          # hentikan container, data tetap aman
docker compose start         # nyalakan lagi
docker compose down          # hapus container + network, volume db_data TETAP ada
docker compose down -v       # HAPUS container + volume db_data (data hilang)
docker compose up -d --build # rebuild setelah kode/requirements berubah
```

---

## Deploy ke VPS (Ubuntu) + reverse proxy

1. **Install Docker Engine + Compose plugin** di VPS (ikuti dokumentasi resmi Docker untuk Ubuntu, atau `curl -fsSL https://get.docker.com | sh`), lalu logout/login agar grup `docker` aktif.
2. **Upload/clone project** ke VPS, misalnya `/opt/sistem-kantin`.
3. **Siapkan `.env`**:
   ```bash
   cd /opt/sistem-kantin
   cp .env.example .env
   nano .env
   ```
   Isi password kuat (huruf/angka aman untuk `.env`), biarkan `API_BIND=127.0.0.1` dan `API_PORT=5000`.
4. **Jalankan**:
   ```bash
   docker compose up -d --build
   docker compose ps
   curl http://127.0.0.1:5000/
   ```
5. **Reverse proxy + HTTPS** (disarankan). Pasang Caddy, lalu isi `/etc/caddy/Caddyfile`:
   ```
   api.domainkamu.com {
       reverse_proxy 127.0.0.1:5000
   }
   ```
   Arahkan domain ke IP VPS, buka port 80/443 di firewall, lalu reload Caddy (`sudo systemctl reload caddy`). API tetap listen di loopback sehingga tidak bisa diakses langsung dari internet.
   ```bash
   sudo ufw allow OpenSSH
   sudo ufw allow 80,443/tcp
   sudo ufw enable
   ```
   Jangan buka port `3306` (MySQL) atau `5000` ke publik.

   Untuk demo LAN tanpa reverse proxy, set `API_BIND=0.0.0.0` di `.env`, buka port API di firewall seperlunya, lalu akses `http://IP-VPS:5000`. Tidak disarankan untuk produksi.

6. **Update aplikasi**:
   ```bash
   git pull
   docker compose up -d --build
   ```
7. **Backup database**:
   ```bash
   docker compose exec -T db sh -c 'mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" db_kantin' > backup_$(date +%F).sql
   ```
   Salin file backup ke luar VPS secara berkala.

Catatan keamanan: `POST /login` mengembalikan token Bearer bertanda tangan (berlaku 12 jam) dan semua endpoint bisnis wajib header `Authorization: Bearer <token>`. Ganti `KANTIN_SECRET_KEY` dan password admin awal sebelum deploy publik. Akun `admin` / `admin123` hanya seed demo.

---

## Jalankan lokal tanpa Docker (XAMPP)

1. Buka XAMPP Control Panel → **Start MySQL** (Apache hanya perlu untuk phpMyAdmin).
2. Buka `http://localhost/phpmyadmin` → tab **Import** → pilih `db_kantin.sql` → **Go**. Database `db_kantin` berisi 4 tabel + 4 produk contoh.
3. Install dependency dari root project:
   ```powershell
   cd "D:\tugal proyek kl2"
   pip install -r requirements.txt
   ```
4. Jalankan server:
   ```powershell
   python backend\app.py
   ```
   Tunggu sampai muncul `Running on http://127.0.0.1:5000`. Biarkan terminal tetap terbuka.
5. Cek `http://127.0.0.1:5000/` (JSON) dan `http://127.0.0.1:5000/demo` (halaman bantu browser).

Koneksi default: MySQL XAMPP `root` tanpa password, database `db_kantin`. Bisa dioverride lewat environment variable:

| Variabel | Contoh | Keterangan |
|---|---|---|
| `KANTIN_DATABASE_URL` | `mysql+pymysql://user:pass@host:3306/db_kantin?charset=utf8mb4` | Prioritas utama; bisa juga SQLite untuk tes |
| `KANTIN_DB_HOST` | `db` | Alternatif komponen (dipakai Compose) |
| `KANTIN_DB_PORT` | `3306` | Default `3306` |
| `KANTIN_DB_NAME` | `db_kantin` | Default `db_kantin` |
| `KANTIN_DB_USER` | `kantin` | Default `kantin` |
| `KANTIN_DB_PASSWORD` | `rahasia` | Password user database |
| `KANTIN_SECRET_KEY` | `kantin-dev-secret-ganti-di-produksi` | Kunci penandatangan token Bearer |
| `KANTIN_TOKEN_MAX_AGE` | `43200` | Umur token login (detik) |
| `KANTIN_ADMIN_PASSWORD` | `admin123` | Password admin awal saat seed |

---

## Endpoint API

| # | Method & URL | Fungsi |
|---|---|---|
| 1 | `POST /login` | Cek user di tabel `pengguna` (hash password), balas token Bearer |
| 2 | `POST /produk` | Tambah produk |
| 3 | `GET /produk?q=&stok_menipis=` | Lihat/cari/filter produk, urut A-Z |
| 4 | `PUT /produk/<id>` | Restock (`tambah_stok`), opname (`stok`), atau edit |
| 5 | `DELETE /produk/<id>` | Hapus produk (ditolak jika punya riwayat transaksi) |
| 6 | `POST /transaksi` | Kasir: hitung total + pajak 10%, potong stok, struk JSON |
| 7 | `GET /transaksi?dari=&sampai=` | Laporan + rekap pendapatan/pajak/item |
| 8 | `GET /transaksi/<id>` | Detail satu transaksi |
| 9 | `PUT /pengguna/password` | Ganti password (`password_lama`, `password_baru`); token lama gugur, dapat token baru |

Endpoint bantu: `GET /` (cek server) dan `GET /demo` (halaman demo browser). Uang selalu integer rupiah. Detail skema, contoh body, dan semua response ada di `openapi.yaml`.

**Autentikasi:** semua endpoint kecuali `POST /login`, `GET /`, dan `GET /demo` wajib header:

```
Authorization: Bearer <token>
```

Token didapat dari `POST /login` (atau `PUT /pengguna/password`) dan berlaku default 12 jam. Tanpa token / token salah / kedaluwarsa → `401` dengan `{"message": "..."}`.

Contoh body login:

```json
{ "username": "admin", "password": "admin123" }
```

Contoh body transaksi:

```json
{
  "items": [
    { "produk_id": 1, "jumlah": 2 },
    { "produk_id": 2, "jumlah": 1 }
  ],
  "metode_bayar": "tunai",
  "nominal_bayar": 50000
}
```

Hasil: total `35000`, pajak `3500`, total bayar `38500`, kembalian `11500`.

---

## Postman

1. Import `postman/Sistem_Kantin.postman_collection.json` dan `postman/Sistem_Kantin.postman_environment.json`.
2. Pilih environment **Sistem Kantin - Lokal** (`baseUrl = http://127.0.0.1:5000`).
3. Pastikan database berisi 4 produk contoh dari `db_kantin.sql` karena request **6. Kasir / Transaksi** memakai produk id `1` (Nasi Goreng) dan `2` (Es Teh Manis).
4. Jalankan collection berurutan lewat **Collection Runner** (atau klik Send satu per satu). Tiap request punya test otomatis.
5. Request **1. Login** menyimpan token ke variable `{{token}}`; request 2–10 otomatis mengirim header `Authorization: Bearer {{token}}`. Request **9. Ganti Password** (`admin123` → `admin45678`) dan **10. Ganti Password (kembalikan)** (`admin45678` → `admin123`) menguji ganti password sekaligus menjaga collection bisa diulang.

Collection bisa dijalankan lewat CLI juga:

```bash
npx newman run postman/Sistem_Kantin.postman_collection.json \
  -e postman/Sistem_Kantin.postman_environment.json
```

Request **2. Tambah Produk** membuat barcode unik otomatis dan request **5. Hapus Produk** menghapus produk uji itu, jadi collection bisa diulang. Transaksi tetap mengurangi stok produk contoh; reset database dengan import ulang `db_kantin.sql` atau `docker compose down -v` jika stok habis. Request **1–10** sudah memeriksa token (10 request, 24 assertion).

---

## Test otomatis

```bash
pip install -r requirements-dev.txt
pytest -q
```

- Test memakai database SQLite sementara di folder temp; database MySQL/XAMPP tidak disentuh.
- Cakupan: login (JSON/form/query/Basic Auth, hash password), token Bearer (wajib di endpoint bisnis, token ngawur/kedaluwarsa ditolak, endpoint publik tetap terbuka), ganti password + token lama gugur, seed `KANTIN_ADMIN_PASSWORD`, CRUD produk, validasi input, filter/cari, 3 mode update, hapus produk + riwayat, transaksi (total, pajak, kembalian, stok, peringatan stok, atomicity), laporan + filter tanggal, detail transaksi, serta pengecekan `openapi.yaml`, collection Postman, `compose.yaml`, dan workflow CI.
- Image Docker runtime hanya membawa dependency produksi; jalankan `pytest` di host.
- Workflow `.github/workflows/ci.yml` menjalankan dua job: **Pytest + OpenAPI** dan **Docker Compose + MySQL + Newman** (build image, tunggu API sehat, jalankan collection Postman ke stack Docker, cek tabel MySQL).

---

## OpenAPI

`openapi.yaml` memakai OpenAPI 3.0.3 dan mendokumentasikan 9 endpoint utama (plus `/` dan `/demo`), skema request/response, security scheme `bearerAuth`, contoh, dan kode error.

```bash
# opsional: validasi spec
npx @redocly/cli lint openapi.yaml
```

File ini bisa diimpor ke Postman, Swagger Editor, Insomnia, atau Redoc.

---

## Troubleshooting

| Gejala | Solusi |
|---|---|
| `docker: command not found` | Install Docker Desktop (Windows + WSL2) atau Docker Engine + Compose plugin (Linux) |
| `port is already allocated` / `Address already in use` | Ganti `API_PORT` di `.env`, lalu `docker compose up -d` |
| Container `db` tidak sehat | Cek `docker compose logs db`; tunggu inisialisasi MySQL selesai |
| `Access denied for user 'kantin'` setelah ganti `.env` | Volume lama masih memakai password lama; reset `docker compose down -v` atau samakan password di database |
| `Can't connect to MySQL` saat lokal XAMPP | Start MySQL di XAMPP Control Panel |
| Login 401 | Cek username/password; body raw JSON; akun seed `admin` / `admin123` (atau `KANTIN_ADMIN_PASSWORD`) |
| Endpoint lain 401 `Token tidak ada` | Kirim header `Authorization: Bearer <token>`; di Postman jalankan `1. Login` dulu agar `{{token}}` terisi |
| 401 `Token tidak valid atau kedaluwarsa` | Login ulang; token gugur setelah 12 jam atau setelah password diganti |
| `No module named flask` / `pytest` | `pip install -r requirements.txt` atau `pip install -r requirements-dev.txt` |
| `Could not send request` di Postman | Pastikan API sudah jalan dan `baseUrl` environment benar |

Dokumentasi belajar lengkap ada di `PENJELASAN.md`; keputusan proyek ada di `MEMORY.md`.
