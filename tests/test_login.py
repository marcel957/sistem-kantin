import base64

from app import siapkan_admin
from models import Pengguna, db
from werkzeug.security import check_password_hash


def test_login_berhasil(client):
    resp = client.post("/login", json={"username": "admin", "password": "admin123"})

    assert resp.status_code == 200
    body = resp.get_json()
    assert body["message"] == "Login berhasil"
    assert body["data"]["username"] == "admin"
    assert body["data"]["token_type"] == "Bearer"
    assert body["data"]["expires_in"] == 12 * 60 * 60
    assert body["data"]["token"] != "dummy-token"
    assert body["data"]["token"].count(".") == 2


def test_login_password_salah_401(client):
    resp = client.post("/login", json={"username": "admin", "password": "salah"})

    assert resp.status_code == 401
    assert resp.get_json() == {"message": "Username atau password salah"}


def test_login_username_tidak_ada_401(client):
    resp = client.post("/login", json={"username": "bukan_admin", "password": "admin123"})

    assert resp.status_code == 401
    assert resp.get_json()["message"] == "Username atau password salah"


def test_login_body_kosong_400(client):
    resp = client.post("/login", json={})

    assert resp.status_code == 400
    assert resp.get_json()["message"] == "Body kosong. Isi username dan password (raw JSON)."


def test_login_tanpa_password_400(client):
    resp = client.post("/login", json={"username": "admin"})

    assert resp.status_code == 400
    assert resp.get_json()["message"] == "Password belum diisi."


def test_login_username_case_insensitive_dan_spasi_dibuang(client):
    resp = client.post("/login", json={"username": " ADMIN ", "password": " admin123 "})

    assert resp.status_code == 200
    assert resp.get_json()["data"]["username"] == "admin"


def test_login_menerima_form_query_dan_basic_auth(client):
    basic = base64.b64encode(b"admin:admin123").decode()

    form = client.post("/login", data={"username": "admin", "password": "admin123"})
    query = client.post("/login?username=admin&password=admin123")
    basic_auth = client.post("/login", headers={"Authorization": f"Basic {basic}"})

    assert form.status_code == 200
    assert query.status_code == 200
    assert basic_auth.status_code == 200


def test_password_tidak_disimpan_plaintext(app):
    with app.app_context():
        admin = Pengguna.query.filter_by(username="admin").one()

        assert admin.password_hash != "admin123"
        assert admin.password_hash.startswith(("scrypt:", "pbkdf2:", "argon2"))
        assert check_password_hash(admin.password_hash, "admin123")


def test_hash_rusak_ditolak_saat_login_dan_diperbaiki_saat_siapkan_admin(
    app, client_tanpa_token
):
    with app.app_context():
        admin = Pengguna.query.filter_by(username="admin").one()
        admin.password_hash = "admin123"
        db.session.commit()

    # Login tidak lagi "menyembuhkan" hash rusak (celah siapa pun bisa masuk).
    resp = client_tanpa_token.post(
        "/login", json={"username": "admin", "password": "admin123"}
    )
    assert resp.status_code == 401

    with app.app_context():
        siapkan_admin()
        admin = Pengguna.query.filter_by(username="admin").one()
        assert admin.password_hash.startswith(("scrypt:", "pbkdf2:", "argon2"))
        assert check_password_hash(admin.password_hash, "admin123")

    assert (
        client_tanpa_token.post(
            "/login", json={"username": "admin", "password": "admin123"}
        ).status_code
        == 200
    )
