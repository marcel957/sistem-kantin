import os
from datetime import datetime, timedelta
from functools import wraps
from hashlib import sha256

from flask import Flask, current_app, g, jsonify, request, send_from_directory
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import func, or_
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError

from models import DetailTransaksi, Pengguna, Produk, Transaksi, db

PAJAK_PERSEN = 10
METODE_BAYAR = ["tunai", "qris", "debit"]
UMUR_TOKEN_DETIK = 12 * 60 * 60
KATA_SANDI_ADMIN_DEFAULT = "admin123"


def url_database():
    # Prioritas: URL lengkap (mis. SQLite untuk tes) -> komponen KANTIN_DB_* (Docker)
    # -> default MySQL XAMPP, user root, password kosong.
    url = os.getenv("KANTIN_DATABASE_URL")
    if url:
        return url
    host = os.getenv("KANTIN_DB_HOST")
    if host:
        return URL.create(
            "mysql+pymysql",
            username=os.getenv("KANTIN_DB_USER", "kantin"),
            password=os.getenv("KANTIN_DB_PASSWORD", ""),
            host=host,
            port=int(os.getenv("KANTIN_DB_PORT", "3306")),
            database=os.getenv("KANTIN_DB_NAME", "db_kantin"),
            query={"charset": "utf8mb4"},
        )
    return "mysql+pymysql://root:@localhost/db_kantin?charset=utf8mb4"


def env_angka(nama, default):
    try:
        return int(os.getenv(nama, str(default)))
    except ValueError:
        return default


app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = url_database()
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
# Kunci penandatangan token. WAJIB diganti di server publik lewat KANTIN_SECRET_KEY.
app.config["SECRET_KEY"] = os.getenv(
    "KANTIN_SECRET_KEY", "kantin-dev-secret-ganti-di-produksi"
)
app.config["TOKEN_MAX_AGE"] = env_angka("KANTIN_TOKEN_MAX_AGE", UMUR_TOKEN_DETIK)
app.json.sort_keys = False

db.init_app(app)


def baca_json():
    # force=True: JSON tetap terbaca walau Content-Type Postman salah/kosong.
    return request.get_json(silent=True, force=True) or {}


def hash_valid(nilai):
    return isinstance(nilai, str) and nilai.startswith(("scrypt:", "pbkdf2:", "argon2"))


def baca_kredensial():
    data = baca_json()

    def ambil(*kunci):
        for kunci_data in kunci:
            nilai = data.get(kunci_data)
            if isinstance(nilai, str):
                return nilai
        return None

    username = ambil("username", "user")
    password = ambil("password", "pass")

    if username is None:
        username = request.form.get("username") or request.form.get("user")
    if password is None:
        password = request.form.get("password") or request.form.get("pass")

    if username is None:
        username = request.args.get("username") or request.args.get("user")
    if password is None:
        password = request.args.get("password") or request.args.get("pass")

    auth = request.authorization
    if auth is not None:
        username = username or auth.username
        password = password or auth.password

    if isinstance(username, str):
        username = username.strip()
    if isinstance(password, str):
        password = password.strip()

    return username, password


def angka_bulat(nilai):
    return isinstance(nilai, int) and not isinstance(nilai, bool)


# ---------------------------------------------------------------- token auth


def sidik_password(pengguna):
    # Sidik hash password dimasukkan ke token: ganti password = token lama gugur.
    return sha256(pengguna.password_hash.encode("utf-8")).hexdigest()[:16]


def serializer_token():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="kantin-login")


def buat_token(pengguna):
    return serializer_token().dumps(
        {
            "uid": pengguna.id,
            "username": pengguna.username,
            "pw": sidik_password(pengguna),
        }
    )


def baca_token(token):
    try:
        data = serializer_token().loads(
            token, max_age=current_app.config["TOKEN_MAX_AGE"]
        )
    except (SignatureExpired, BadSignature):
        return None
    if not isinstance(data, dict) or not angka_bulat(data.get("uid")):
        return None
    pengguna = db.session.get(Pengguna, data["uid"])
    if pengguna is None or data.get("username") != pengguna.username:
        return None
    if data.get("pw") != sidik_password(pengguna):
        return None
    return pengguna


def wajib_login(fungsi):
    @wraps(fungsi)
    def pembungkus(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else ""
        if not token:
            return (
                jsonify(
                    message="Token tidak ada. Kirim header Authorization: Bearer <token>"
                ),
                401,
                {"WWW-Authenticate": "Bearer"},
            )
        pengguna = baca_token(token)
        if pengguna is None:
            return (
                jsonify(message="Token tidak valid atau kedaluwarsa"),
                401,
                {"WWW-Authenticate": "Bearer"},
            )
        g.pengguna = pengguna
        return fungsi(*args, **kwargs)

    return pembungkus


def data_token(pengguna, token):
    return {
        "username": pengguna.username,
        "token": token,
        "token_type": "Bearer",
        "expires_in": current_app.config["TOKEN_MAX_AGE"],
    }


# ---------------------------------------------------------------- beranda


@app.get("/")
def beranda():
    return jsonify(
        message="API Sistem Kantin jalan",
        data=[
            "POST /login",
            "PUT /pengguna/password",
            "POST /produk",
            "GET /produk?q=&stok_menipis=",
            "PUT /produk/<id>",
            "DELETE /produk/<id>",
            "POST /transaksi",
            "GET /transaksi?dari=&sampai=",
            "GET /transaksi/<id>",
        ],
    )


# ---------------------------------------------------------------- demo browser


@app.get("/demo")
def demo():
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "demo.html")


# ---------------------------------------------------------------- login


@app.post("/login")
def login():
    username, password = baca_kredensial()

    if not isinstance(username, str) or not username.strip():
        return jsonify(message="Body kosong. Isi username dan password (raw JSON)."), 400
    if not isinstance(password, str) or not password.strip():
        return jsonify(message="Password belum diisi."), 400

    pengguna = Pengguna.query.filter_by(username=username).first()
    if pengguna is None and isinstance(username, str):
        pengguna = Pengguna.query.filter(
            func.lower(Pengguna.username) == username.lower()
        ).first()
    if pengguna is None or not hash_valid(pengguna.password_hash):
        return jsonify(message="Username atau password salah"), 401

    if not pengguna.check_password(password):
        return jsonify(message="Username atau password salah"), 401

    return (
        jsonify(
            message="Login berhasil",
            data=data_token(pengguna, buat_token(pengguna)),
        ),
        200,
    )


@app.put("/pengguna/password")
@wajib_login
def ganti_password():
    data = baca_json()
    password_lama = data.get("password_lama")
    password_baru = data.get("password_baru")

    if not isinstance(password_lama, str) or not password_lama.strip():
        return jsonify(message="Password lama wajib diisi"), 400
    if not isinstance(password_baru, str) or not password_baru.strip():
        return jsonify(message="Password baru wajib diisi"), 400

    password_lama = password_lama.strip()
    password_baru = password_baru.strip()
    if len(password_baru) < 8:
        return jsonify(message="Password baru minimal 8 karakter"), 400
    if not g.pengguna.check_password(password_lama):
        return jsonify(message="Password lama salah"), 401
    if password_baru == password_lama:
        return jsonify(message="Password baru harus berbeda dari password lama"), 400

    g.pengguna.set_password(password_baru)
    db.session.commit()

    return (
        jsonify(
            message="Password berhasil diganti. Token lama sudah tidak berlaku.",
            data=data_token(g.pengguna, buat_token(g.pengguna)),
        ),
        200,
    )


# ---------------------------------------------------------------- produk


@app.post("/produk")
@wajib_login
def tambah_produk():
    data = baca_json()

    nama = data.get("nama")
    if not isinstance(nama, str) or len(nama.strip()) < 3:
        return jsonify(message="Nama wajib diisi, minimal 3 karakter"), 400
    nama = nama.strip()

    harga = data.get("harga")
    if not angka_bulat(harga) or harga <= 0:
        return jsonify(message="Harga harus angka bulat lebih dari 0"), 400

    stok = data.get("stok", 0)
    if not angka_bulat(stok) or stok < 0:
        return jsonify(message="Stok harus angka bulat 0 atau lebih"), 400

    stok_minimum = data.get("stok_minimum", 5)
    if not angka_bulat(stok_minimum) or stok_minimum < 0:
        return jsonify(message="Stok minimum harus angka bulat 0 atau lebih"), 400

    barcode = data.get("barcode")
    if barcode is not None:
        barcode = str(barcode).strip() or None
    if barcode and Produk.query.filter_by(barcode=barcode).first():
        return jsonify(message="Barcode sudah dipakai produk lain"), 409

    produk = Produk(
        barcode=barcode,
        nama=nama,
        harga=harga,
        stok=stok,
        stok_minimum=stok_minimum,
    )
    db.session.add(produk)
    db.session.commit()

    return jsonify(message="Produk ditambahkan", data=produk.to_dict()), 201


@app.get("/produk")
@wajib_login
def daftar_produk():
    q = request.args.get("q", "").strip()
    stok_menipis = request.args.get("stok_menipis", "").lower() in ("true", "1", "ya")

    query = Produk.query
    if q:
        query = query.filter(
            or_(Produk.nama.like(f"%{q}%"), Produk.barcode.like(f"%{q}%"))
        )
    if stok_menipis:
        query = query.filter(Produk.stok <= Produk.stok_minimum)

    daftar = query.order_by(Produk.nama.asc()).all()
    return jsonify(message="Daftar produk", data=[p.to_dict() for p in daftar]), 200


@app.put("/produk/<int:id>")
@wajib_login
def ubah_produk(id):
    produk = db.session.get(Produk, id)
    if produk is None:
        return jsonify(message="Produk tidak ditemukan"), 404

    data = baca_json()
    if not data:
        return jsonify(message="Body JSON tidak boleh kosong"), 400

    if "tambah_stok" in data and "stok" in data:
        return jsonify(message="Pilih salah satu: tambah_stok atau stok"), 400

    if "tambah_stok" in data:
        # Mode restock
        tambah = data["tambah_stok"]
        if not angka_bulat(tambah) or tambah <= 0:
            return jsonify(message="tambah_stok harus angka bulat lebih dari 0"), 400
        produk.stok += tambah

    elif "stok" in data:
        # Mode opname (set stok fisik)
        stok = data["stok"]
        if not angka_bulat(stok) or stok < 0:
            return jsonify(message="Stok harus angka bulat 0 atau lebih"), 400
        produk.stok = stok

    else:
        # Mode edit data produk
        ada_perubahan = False

        if "nama" in data:
            nama = data["nama"]
            if not isinstance(nama, str) or len(nama.strip()) < 3:
                return jsonify(message="Nama wajib diisi, minimal 3 karakter"), 400
            produk.nama = nama.strip()
            ada_perubahan = True

        if "harga" in data:
            harga = data["harga"]
            if not angka_bulat(harga) or harga <= 0:
                return jsonify(message="Harga harus angka bulat lebih dari 0"), 400
            produk.harga = harga
            ada_perubahan = True

        if "stok_minimum" in data:
            stok_minimum = data["stok_minimum"]
            if not angka_bulat(stok_minimum) or stok_minimum < 0:
                return jsonify(
                    message="Stok minimum harus angka bulat 0 atau lebih"
                ), 400
            produk.stok_minimum = stok_minimum
            ada_perubahan = True

        if "barcode" in data:
            barcode = data["barcode"]
            barcode = str(barcode).strip() or None if barcode is not None else None
            if barcode:
                dipakai = Produk.query.filter(
                    Produk.barcode == barcode, Produk.id != produk.id
                ).first()
                if dipakai:
                    return jsonify(message="Barcode sudah dipakai produk lain"), 409
            produk.barcode = barcode
            ada_perubahan = True

        if not ada_perubahan:
            return jsonify(
                message="Tidak ada data yang diubah. Kirim nama, harga, barcode, stok_minimum, tambah_stok, atau stok"
            ), 400

    db.session.commit()
    return jsonify(message="Produk diperbarui", data=produk.to_dict()), 200


@app.delete("/produk/<int:id>")
@wajib_login
def hapus_produk(id):
    produk = db.session.get(Produk, id)
    if produk is None:
        return jsonify(message="Produk tidak ditemukan"), 404

    punya_riwayat = DetailTransaksi.query.filter_by(produk_id=id).first()
    if punya_riwayat:
        return jsonify(message="Produk punya riwayat transaksi, tidak bisa dihapus"), 400

    db.session.delete(produk)
    db.session.commit()
    return jsonify(message="Produk dihapus"), 200


# ---------------------------------------------------------------- transaksi


@app.post("/transaksi")
@wajib_login
def buat_transaksi():
    data = baca_json()

    items = data.get("items")
    if not isinstance(items, list) or len(items) == 0:
        return jsonify(message="Items tidak boleh kosong"), 400

    metode_bayar = data.get("metode_bayar")
    if metode_bayar not in METODE_BAYAR:
        return jsonify(message="Metode bayar harus tunai, qris, atau debit"), 400

    # Validasi semua item dulu, belum ada stok yang dipotong.
    baris = []
    jumlah_per_produk = {}

    for item in items:
        if not isinstance(item, dict):
            return jsonify(message="Format item tidak valid"), 400

        produk_id = item.get("produk_id")
        jumlah = item.get("jumlah")

        if not angka_bulat(produk_id) or produk_id <= 0:
            return jsonify(message="produk_id harus angka bulat lebih dari 0"), 400
        if not angka_bulat(jumlah) or jumlah <= 0:
            return jsonify(message="jumlah harus angka bulat lebih dari 0"), 400

        produk = db.session.get(Produk, produk_id)
        if produk is None:
            return jsonify(message=f"Produk dengan id {produk_id} tidak ditemukan"), 404

        baris.append((produk, jumlah))
        jumlah_per_produk[produk_id] = jumlah_per_produk.get(produk_id, 0) + jumlah

    for produk_id, total_jumlah in jumlah_per_produk.items():
        produk = db.session.get(Produk, produk_id)
        if total_jumlah > produk.stok:
            return jsonify(message=f"Stok {produk.nama} tidak cukup"), 400

    nominal_bayar = data.get("nominal_bayar")
    if not angka_bulat(nominal_bayar) or nominal_bayar < 0:
        return jsonify(message="Nominal bayar harus angka bulat 0 atau lebih"), 400

    # Hitung total belanja.
    total = 0
    for produk, jumlah in baris:
        total += produk.harga * jumlah

    pajak = round(total * PAJAK_PERSEN / 100)
    total_bayar = total + pajak

    if nominal_bayar < total_bayar:
        return jsonify(message=f"Nominal bayar kurang. Total bayar {total_bayar}"), 400

    kembalian = nominal_bayar - total_bayar

    # Cari kode TRX-XXX berikutnya.
    nomor = 1
    while Transaksi.query.filter_by(kode=f"TRX-{nomor:03d}").first() is not None:
        nomor += 1

    transaksi = Transaksi(
        kode=f"TRX-{nomor:03d}",
        tanggal=datetime.now(),
        total=total,
        pajak=pajak,
        total_bayar=total_bayar,
        metode_bayar=metode_bayar,
        nominal_bayar=nominal_bayar,
        kembalian=kembalian,
    )
    db.session.add(transaksi)

    for produk, jumlah in baris:
        subtotal = produk.harga * jumlah
        transaksi.detail.append(
            DetailTransaksi(
                produk_id=produk.id,
                jumlah=jumlah,
                harga_satuan=produk.harga,
                subtotal=subtotal,
            )
        )
        produk.stok -= jumlah

    peringatan_stok = []
    sudah_dicek = set()
    for produk, _ in baris:
        if produk.id in sudah_dicek:
            continue
        sudah_dicek.add(produk.id)
        if produk.stok <= produk.stok_minimum:
            peringatan_stok.append(
                {
                    "produk_id": produk.id,
                    "nama": produk.nama,
                    "stok": produk.stok,
                }
            )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify(message="Transaksi gagal disimpan"), 500

    return (
        jsonify(
            message="Transaksi berhasil",
            data={**transaksi.to_dict(), "peringatan_stok": peringatan_stok},
        ),
        201,
    )


@app.get("/transaksi")
@wajib_login
def laporan_transaksi():
    dari = request.args.get("dari")
    sampai = request.args.get("sampai")

    query = Transaksi.query

    try:
        if dari:
            awal = datetime.strptime(dari, "%Y-%m-%d")
            query = query.filter(Transaksi.tanggal >= awal)
        if sampai:
            akhir = datetime.strptime(sampai, "%Y-%m-%d") + timedelta(days=1)
            query = query.filter(Transaksi.tanggal < akhir)
    except ValueError:
        return jsonify(message="Format tanggal harus YYYY-MM-DD"), 400

    daftar = query.order_by(Transaksi.tanggal.desc()).all()

    jumlah_transaksi = 0
    total_pendapatan = 0
    total_pajak = 0
    total_item = 0

    for transaksi in daftar:
        jumlah_transaksi += 1
        total_pendapatan += transaksi.total_bayar
        total_pajak += transaksi.pajak
        for detail in transaksi.detail:
            total_item += detail.jumlah

    return (
        jsonify(
            message="Laporan transaksi",
            data=[t.to_dict() for t in daftar],
            rekap={
                "jumlah_transaksi": jumlah_transaksi,
                "total_pendapatan": total_pendapatan,
                "total_pajak": total_pajak,
                "total_item": total_item,
            },
        ),
        200,
    )


@app.get("/transaksi/<int:id>")
@wajib_login
def detail_transaksi(id):
    transaksi = db.session.get(Transaksi, id)
    if transaksi is None:
        return jsonify(message="Transaksi tidak ditemukan"), 404

    return jsonify(message="Detail transaksi", data=transaksi.to_dict()), 200


# ---------------------------------------------------------------- error


@app.errorhandler(OperationalError)
def database_mati(error):
    return (
        jsonify(
            message="Database tidak tersambung. Nyalakan MySQL di XAMPP lalu coba lagi."
        ),
        503,
    )


def siapkan_admin():
    admin = Pengguna.query.filter_by(username="admin").first()
    if admin is None:
        admin = Pengguna(username="admin")
        db.session.add(admin)

    # Hash Werkzeug selalu diawali skema (scrypt:/pbkdf2:/argon2).
    # Kalau kolom ini pernah diisi teks biasa lewat phpMyAdmin, perbaiki.
    # Password awal bisa diganti lewat env KANTIN_ADMIN_PASSWORD sebelum seed.
    if not hash_valid(admin.password_hash):
        admin.set_password(os.getenv("KANTIN_ADMIN_PASSWORD") or KATA_SANDI_ADMIN_DEFAULT)

    db.session.commit()


def siapkan_database():
    db.create_all()
    siapkan_admin()


if __name__ == "__main__":
    with app.app_context():
        siapkan_database()
    app.run(debug=True)
