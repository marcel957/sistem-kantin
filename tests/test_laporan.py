from datetime import datetime

from models import Transaksi, db


def kirim_transaksi(client, items, nominal=50000):
    return client.post(
        "/transaksi",
        json={"items": items, "metode_bayar": "tunai", "nominal_bayar": nominal},
    )


def test_laporan_kosong(client):
    resp = client.get("/transaksi")

    assert resp.status_code == 200
    assert resp.get_json() == {
        "message": "Laporan transaksi",
        "data": [],
        "rekap": {
            "jumlah_transaksi": 0,
            "total_pendapatan": 0,
            "total_pajak": 0,
            "total_item": 0,
        },
    }


def test_rekap_laporan_dua_transaksi(client, produk):
    nasi = produk["Nasi Goreng"]["id"]
    teh = produk["Es Teh Manis"]["id"]
    ayam = produk["Ayam Geprek"]["id"]

    assert kirim_transaksi(client, [{"produk_id": nasi, "jumlah": 2}, {"produk_id": teh, "jumlah": 1}], 50000).status_code == 201
    assert kirim_transaksi(client, [{"produk_id": ayam, "jumlah": 1}], 20000).status_code == 201

    body = client.get("/transaksi").get_json()

    assert body["message"] == "Laporan transaksi"
    assert [t["kode"] for t in body["data"]] == ["TRX-001", "TRX-002"] or [t["kode"] for t in body["data"]] == ["TRX-002", "TRX-001"]
    assert body["rekap"] == {
        "jumlah_transaksi": 2,
        "total_pendapatan": 58300,
        "total_pajak": 5300,
        "total_item": 4,
    }


def test_filter_tanggal_inklusif_dan_urutan_terbaru(app, client, produk):
    nasi = produk["Nasi Goreng"]["id"]
    for _ in range(4):
        assert kirim_transaksi(client, [{"produk_id": nasi, "jumlah": 1}], 20000).status_code == 201

    jadwal = {
        "TRX-001": datetime(2026, 11, 1, 0, 0, 0),
        "TRX-002": datetime(2026, 11, 15, 12, 0, 0),
        "TRX-003": datetime(2026, 11, 18, 23, 59, 59),
        "TRX-004": datetime(2026, 11, 19, 0, 0, 0),
    }
    with app.app_context():
        for kode, tanggal in jadwal.items():
            trx = Transaksi.query.filter_by(kode=kode).one()
            trx.tanggal = tanggal
        db.session.commit()

    rentang = client.get("/transaksi?dari=2026-11-01&sampai=2026-11-18").get_json()
    assert [t["kode"] for t in rentang["data"]] == ["TRX-003", "TRX-002", "TRX-001"]
    assert rentang["rekap"] == {
        "jumlah_transaksi": 3,
        "total_pendapatan": 49500,
        "total_pajak": 4500,
        "total_item": 3,
    }

    dari = client.get("/transaksi?dari=2026-11-19").get_json()
    assert [t["kode"] for t in dari["data"]] == ["TRX-004"]

    sampai = client.get("/transaksi?sampai=2026-11-01").get_json()
    assert [t["kode"] for t in sampai["data"]] == ["TRX-001"]


def test_format_tanggal_salah_400(client, produk):
    kasus = [
        "/transaksi?dari=18-11-2026",
        "/transaksi?sampai=2026/11/18",
        "/transaksi?dari=2026-11-01&sampai=bukan-tanggal",
    ]

    for url in kasus:
        resp = client.get(url)
        assert resp.status_code == 400, url
        assert resp.get_json() == {"message": "Format tanggal harus YYYY-MM-DD"}


def test_detail_transaksi(client, produk):
    nasi = produk["Nasi Goreng"]
    teh = produk["Es Teh Manis"]

    dibuat = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 2}, {"produk_id": teh["id"], "jumlah": 1}],
        50000,
    ).get_json()["data"]
    diharapkan = {k: v for k, v in dibuat.items() if k != "peringatan_stok"}

    resp = client.get(f"/transaksi/{dibuat['id']}")

    assert resp.status_code == 200
    assert resp.get_json() == {"message": "Detail transaksi", "data": diharapkan}


def test_detail_transaksi_tidak_ditemukan_404(client):
    resp = client.get("/transaksi/999")

    assert resp.status_code == 404
    assert resp.get_json() == {"message": "Transaksi tidak ditemukan"}


def test_harga_di_detail_transaksi_tidak_berubah_setelah_edit_produk(client, produk):
    nasi = produk["Nasi Goreng"]
    dibuat = kirim_transaksi(client, [{"produk_id": nasi["id"], "jumlah": 2}], 50000).get_json()["data"]

    edit = client.put(f"/produk/{nasi['id']}", json={"harga": 17000, "nama": "Nasi Goreng Baru"})
    assert edit.status_code == 200

    detail = client.get(f"/transaksi/{dibuat['id']}").get_json()["data"]
    assert detail["items"][0]["nama_produk"] == "Nasi Goreng Baru"
    assert detail["items"][0]["harga_satuan"] == 15000
    assert detail["items"][0]["subtotal"] == 30000
    assert detail["total"] == 30000
