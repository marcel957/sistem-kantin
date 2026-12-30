import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

_TMP_DIR = tempfile.mkdtemp(prefix="kantin-test-")
os.environ["KANTIN_DATABASE_URL"] = (
    "sqlite:///" + Path(_TMP_DIR, "test.db").as_posix()
)

from app import app as flask_app, db, siapkan_admin  # noqa: E402

SAMPLE_PRODUCTS = [
    {"barcode": "8990000000011", "nama": "Nasi Goreng", "harga": 15000, "stok": 20, "stok_minimum": 5},
    {"barcode": "8990000000028", "nama": "Es Teh Manis", "harga": 5000, "stok": 50, "stok_minimum": 10},
    {"barcode": "8990000000035", "nama": "Ayam Geprek", "harga": 18000, "stok": 15, "stok_minimum": 5},
    {"barcode": "8990000000042", "nama": "Air Mineral", "harga": 3000, "stok": 100, "stok_minimum": 20},
]


@pytest.fixture()
def app():
    flask_app.config.update(TESTING=True)
    with flask_app.app_context():
        db.drop_all()
        db.create_all()
        siapkan_admin()
    yield flask_app
    with flask_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    # Client utama sudah login sebagai admin; token ditempel ke semua request.
    client = app.test_client()
    login = client.post("/login", json={"username": "admin", "password": "admin123"})
    assert login.status_code == 200, login.get_json()
    token = login.get_json()["data"]["token"]
    client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    return client


@pytest.fixture()
def client_tanpa_token(app):
    # Client polos untuk menguji penolakan request tanpa token.
    return app.test_client()


@pytest.fixture()
def produk(client):
    hasil = {}
    for item in SAMPLE_PRODUCTS:
        resp = client.post("/produk", json=item)
        assert resp.status_code == 201, resp.get_json()
        hasil[item["nama"]] = resp.get_json()["data"]
    return hasil
