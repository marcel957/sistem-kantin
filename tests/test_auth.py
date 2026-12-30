from app import UMUR_TOKEN_DETIK, buat_token
from models import Pengguna, db
from werkzeug.security import check_password_hash


def login_token(client, username="admin", password="admin123"):
    resp = client.post("/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]["token"]


def test_endpoint_terlindungi_tanpa_token_401(client_tanpa_token):
    kasus = [
        ("get", "/produk", None),
        ("post", "/produk", {"nama": "Produk Uji", "harga": 1000}),
        ("put", "/produk/1", {"tambah_stok": 1}),
        ("delete", "/produk/1", None),
        ("post", "/transaksi", {"items": [{"produk_id": 1, "jumlah": 1}], "metode_bayar": "tunai", "nominal_bayar": 5000}),
        ("get", "/transaksi", None),
        ("get", "/transaksi/1", None),
        ("put", "/pengguna/password", {"password_lama": "admin123", "password_baru": "rahasia123"}),
    ]

    for method, url, body in kasus:
        resp = getattr(client_tanpa_token, method)(url, json=body)
        assert resp.status_code == 401, (method, url)
        assert resp.headers.get("WWW-Authenticate") == "Bearer"
        assert resp.get_json()["message"].startswith("Token tidak ada"), (method, url)


def test_endpoint_publik_tetap_bisa_diakses_tanpa_token(client_tanpa_token):
    assert client_tanpa_token.get("/").status_code == 200
    assert client_tanpa_token.get("/demo").status_code == 200
    assert (
        client_tanpa_token.post(
            "/login", json={"username": "admin", "password": "admin123"}
        ).status_code
        == 200
    )


def test_token_ngawur_dan_skema_salah_ditolak(client_tanpa_token):
    ngawur = client_tanpa_token.get(
        "/produk", headers={"Authorization": "Bearer token-palsu"}
    )
    assert ngawur.status_code == 401
    assert ngawur.get_json() == {"message": "Token tidak valid atau kedaluwarsa"}

    skema_salah = client_tanpa_token.get(
        "/produk", headers={"Authorization": "Basic YWRtaW46YWRtaW4xMjM="}
    )
    assert skema_salah.status_code == 401
    assert skema_salah.get_json()["message"].startswith("Token tidak ada")


def test_token_login_bisa_akses_endpoint(client_tanpa_token):
    token = login_token(client_tanpa_token)

    for header in (f"Bearer {token}", f"bearer {token}"):
        resp = client_tanpa_token.get("/produk", headers={"Authorization": header})
        assert resp.status_code == 200
        assert resp.get_json() == {"message": "Daftar produk", "data": []}


def test_token_kedaluwarsa_ditolak(app, client_tanpa_token):
    with app.app_context():
        admin = Pengguna.query.filter_by(username="admin").one()
        token = buat_token(admin)

    app.config["TOKEN_MAX_AGE"] = -1
    try:
        resp = client_tanpa_token.get(
            "/produk", headers={"Authorization": f"Bearer {token}"}
        )
    finally:
        app.config["TOKEN_MAX_AGE"] = UMUR_TOKEN_DETIK

    assert resp.status_code == 401
    assert resp.get_json() == {"message": "Token tidak valid atau kedaluwarsa"}


def test_ganti_password_berhasil_dan_token_lama_gugur(app, client_tanpa_token):
    token_lama = login_token(client_tanpa_token)
    headers_lama = {"Authorization": f"Bearer {token_lama}"}

    resp = client_tanpa_token.put(
        "/pengguna/password",
        headers=headers_lama,
        json={"password_lama": "admin123", "password_baru": "rahasiaBaru123"},
    )

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["message"].startswith("Password berhasil diganti")
    assert body["data"]["username"] == "admin"
    token_baru = body["data"]["token"]
    assert token_baru != token_lama

    with app.app_context():
        admin = Pengguna.query.filter_by(username="admin").one()
        assert admin.password_hash != "rahasiaBaru123"
        assert check_password_hash(admin.password_hash, "rahasiaBaru123")

    # Token lama langsung tidak berlaku; token baru jalan.
    assert client_tanpa_token.get("/produk", headers=headers_lama).status_code == 401
    assert (
        client_tanpa_token.get(
            "/produk", headers={"Authorization": f"Bearer {token_baru}"}
        ).status_code
        == 200
    )

    # Password lama ditolak, password baru bisa login.
    assert (
        client_tanpa_token.post(
            "/login", json={"username": "admin", "password": "admin123"}
        ).status_code
        == 401
    )
    token_login_baru = login_token(
        client_tanpa_token, password="rahasiaBaru123"
    )
    assert (
        client_tanpa_token.get(
            "/produk", headers={"Authorization": f"Bearer {token_login_baru}"}
        ).status_code
        == 200
    )


def test_ganti_password_validasi(app, client_tanpa_token):
    token = login_token(client_tanpa_token)
    headers = {"Authorization": f"Bearer {token}"}
    kasus = [
        ({}, 400, "Password lama wajib diisi"),
        ({"password_lama": "  "}, 400, "Password lama wajib diisi"),
        ({"password_lama": "admin123"}, 400, "Password baru wajib diisi"),
        ({"password_lama": "admin123", "password_baru": "  "}, 400, "Password baru wajib diisi"),
        ({"password_lama": "admin123", "password_baru": "pendek"}, 400, "Password baru minimal 8 karakter"),
        ({"password_lama": "salah", "password_baru": "rahasiaBaru123"}, 401, "Password lama salah"),
        ({"password_lama": "admin123", "password_baru": "admin123"}, 400, "Password baru harus berbeda dari password lama"),
    ]

    for payload, status, pesan in kasus:
        resp = client_tanpa_token.put("/pengguna/password", headers=headers, json=payload)
        assert resp.status_code == status, payload
        assert resp.get_json() == {"message": pesan}, payload

    # Password tidak berubah setelah semua percobaan gagal.
    with app.app_context():
        admin = Pengguna.query.filter_by(username="admin").one()
        assert check_password_hash(admin.password_hash, "admin123")
    assert (
        client_tanpa_token.get("/produk", headers=headers).status_code == 200
    )


def test_password_admin_awal_bisa_dari_env(app, monkeypatch):
    monkeypatch.setenv("KANTIN_ADMIN_PASSWORD", "dariEnv12345")
    with app.app_context():
        db.drop_all()
        db.create_all()
        from app import siapkan_admin

        siapkan_admin()
        admin = Pengguna.query.filter_by(username="admin").one()
        assert check_password_hash(admin.password_hash, "dariEnv12345")
        assert not check_password_hash(admin.password_hash, "admin123")
