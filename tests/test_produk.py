def tambah_produk(client, **data):
    payload = {"nama": "Produk Uji", "harga": 10000}
    payload.update(data)
    return client.post("/produk", json=payload)


def test_tambah_produk_berhasil_dengan_nilai_default(client):
    resp = tambah_produk(client, nama="  Produk Uji  ")

    assert resp.status_code == 201
    body = resp.get_json()
    assert body["message"] == "Produk ditambahkan"
    data = body["data"]
    assert data["id"] == 1
    assert data["nama"] == "Produk Uji"
    assert data["harga"] == 10000
    assert data["stok"] == 0
    assert data["stok_minimum"] == 5
    assert data["barcode"] is None
    assert data["created_at"]
    assert data["updated_at"]


def test_tambah_produk_lengkap_dengan_barcode(client):
    resp = tambah_produk(
        client,
        barcode=" 8990000000099 ",
        nama="Mie Ayam",
        harga=12000,
        stok=10,
        stok_minimum=3,
    )

    assert resp.status_code == 201
    data = resp.get_json()["data"]
    assert data["barcode"] == "8990000000099"
    assert data["stok"] == 10
    assert data["stok_minimum"] == 3


def test_tambah_produk_barcode_duplikat_409(client):
    assert tambah_produk(client, barcode="SAMA-1").status_code == 201

    resp = tambah_produk(client, nama="Produk Lain", barcode="SAMA-1")

    assert resp.status_code == 409
    assert resp.get_json() == {"message": "Barcode sudah dipakai produk lain"}


def test_barcode_kosong_disimpan_null_dan_boleh_berulang(client):
    pertama = tambah_produk(client, barcode="   ")
    kedua = tambah_produk(client, nama="Produk Kedua", barcode="")

    assert pertama.status_code == 201
    assert kedua.status_code == 201
    assert pertama.get_json()["data"]["barcode"] is None
    assert kedua.get_json()["data"]["barcode"] is None


def test_tambah_produk_input_tidak_valid_ditolak(client):
    kasus = [
        ({"harga": 1000}, "Nama wajib diisi, minimal 3 karakter"),
        ({"nama": "Ab", "harga": 1000}, "Nama wajib diisi, minimal 3 karakter"),
        ({"nama": "   ", "harga": 1000}, "Nama wajib diisi, minimal 3 karakter"),
        ({"nama": 123, "harga": 1000}, "Nama wajib diisi, minimal 3 karakter"),
        ({"nama": "Produk Uji"}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": 0}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": -1}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": "1000"}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": 10.5}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": True}, "Harga harus angka bulat lebih dari 0"),
        ({"nama": "Produk Uji", "harga": 1000, "stok": -1}, "Stok harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok": "5"}, "Stok harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok": 1.5}, "Stok harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok": True}, "Stok harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok_minimum": -1}, "Stok minimum harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok_minimum": "5"}, "Stok minimum harus angka bulat 0 atau lebih"),
        ({"nama": "Produk Uji", "harga": 1000, "stok_minimum": False}, "Stok minimum harus angka bulat 0 atau lebih"),
    ]

    for payload, pesan in kasus:
        resp = client.post("/produk", json=payload)
        assert resp.status_code == 400, payload
        assert resp.get_json()["message"] == pesan, payload

    assert client.get("/produk").get_json()["data"] == []


def test_daftar_produk_kosong(client):
    resp = client.get("/produk")

    assert resp.status_code == 200
    assert resp.get_json() == {"message": "Daftar produk", "data": []}


def test_daftar_produk_urut_nama_ascending(client, produk):
    data = client.get("/produk").get_json()["data"]

    assert [p["nama"] for p in data] == [
        "Air Mineral",
        "Ayam Geprek",
        "Es Teh Manis",
        "Nasi Goreng",
    ]


def test_cari_produk_berdasarkan_nama(client, produk):
    data = client.get("/produk?q=teh").get_json()["data"]

    assert [p["nama"] for p in data] == ["Es Teh Manis"]


def test_cari_produk_berdasarkan_barcode(client, produk):
    data = client.get("/produk?q=8990000000035").get_json()["data"]

    assert [p["nama"] for p in data] == ["Ayam Geprek"]


def test_cari_produk_tidak_ketemu(client, produk):
    resp = client.get("/produk?q=menu-tidak-ada")

    assert resp.status_code == 200
    assert resp.get_json()["data"] == []


def test_filter_stok_menipis(client, produk):
    assert tambah_produk(client, nama="Roti", stok=2, stok_minimum=5).status_code == 201
    assert tambah_produk(client, nama="Kopi", stok=5, stok_minimum=5).status_code == 201
    assert tambah_produk(client, nama="Susu", stok=6, stok_minimum=5).status_code == 201

    for nilai in ("true", "1", "ya"):
        data = client.get(f"/produk?stok_menipis={nilai}").get_json()["data"]
        assert [p["nama"] for p in data] == ["Kopi", "Roti"], nilai

    semua = client.get("/produk?stok_menipis=false").get_json()["data"]
    assert len(semua) == 7


def test_ubah_produk_tidak_ditemukan_404(client):
    resp = client.put("/produk/999", json={"tambah_stok": 1})

    assert resp.status_code == 404
    assert resp.get_json() == {"message": "Produk tidak ditemukan"}


def test_ubah_produk_body_kosong_400(client, produk):
    produk_id = produk["Nasi Goreng"]["id"]

    resp = client.put(f"/produk/{produk_id}", json={})

    assert resp.status_code == 400
    assert resp.get_json()["message"] == "Body JSON tidak boleh kosong"


def test_restock_dan_opname_produk(client, produk):
    produk_id = produk["Nasi Goreng"]["id"]

    restock = client.put(f"/produk/{produk_id}", json={"tambah_stok": 5})
    assert restock.status_code == 200
    assert restock.get_json()["message"] == "Produk diperbarui"
    assert restock.get_json()["data"]["stok"] == 25
    assert restock.get_json()["data"]["harga"] == 15000

    opname = client.put(f"/produk/{produk_id}", json={"stok": 18})
    assert opname.status_code == 200
    assert opname.get_json()["data"]["stok"] == 18


def test_edit_data_produk_dan_kosongkan_barcode(client, produk):
    produk_id = produk["Nasi Goreng"]["id"]

    edit = client.put(
        f"/produk/{produk_id}",
        json={
            "nama": "  Nasi Goreng Spesial ",
            "harga": 16000,
            "stok_minimum": 3,
            "barcode": "BARU-1",
        },
    )
    assert edit.status_code == 200
    data = edit.get_json()["data"]
    assert data["nama"] == "Nasi Goreng Spesial"
    assert data["harga"] == 16000
    assert data["stok_minimum"] == 3
    assert data["barcode"] == "BARU-1"
    assert data["stok"] == 20

    kosong = client.put(f"/produk/{produk_id}", json={"barcode": None})
    assert kosong.status_code == 200
    assert kosong.get_json()["data"]["barcode"] is None


def test_barcode_sendiri_boleh_dipakai_lagi(client, produk):
    nasi = produk["Nasi Goreng"]

    resp = client.put(f"/produk/{nasi['id']}", json={"barcode": nasi["barcode"]})

    assert resp.status_code == 200
    assert resp.get_json()["data"]["barcode"] == nasi["barcode"]


def test_barcode_duplikat_saat_edit_409(client, produk):
    nasi = produk["Nasi Goreng"]
    teh = produk["Es Teh Manis"]

    resp = client.put(f"/produk/{nasi['id']}", json={"barcode": teh["barcode"]})

    assert resp.status_code == 409
    assert resp.get_json() == {"message": "Barcode sudah dipakai produk lain"}


def test_dua_mode_stok_sekaligus_400(client, produk):
    produk_id = produk["Nasi Goreng"]["id"]

    resp = client.put(f"/produk/{produk_id}", json={"tambah_stok": 5, "stok": 18})

    assert resp.status_code == 400
    assert resp.get_json()["message"] == "Pilih salah satu: tambah_stok atau stok"


def test_input_tidak_valid_saat_ubah_produk_ditolak(client, produk):
    produk_id = produk["Nasi Goreng"]["id"]
    kasus = [
        ({"tambah_stok": 0}, "tambah_stok harus angka bulat lebih dari 0"),
        ({"tambah_stok": -1}, "tambah_stok harus angka bulat lebih dari 0"),
        ({"tambah_stok": "5"}, "tambah_stok harus angka bulat lebih dari 0"),
        ({"tambah_stok": True}, "tambah_stok harus angka bulat lebih dari 0"),
        ({"tambah_stok": 1.5}, "tambah_stok harus angka bulat lebih dari 0"),
        ({"stok": -1}, "Stok harus angka bulat 0 atau lebih"),
        ({"stok": "18"}, "Stok harus angka bulat 0 atau lebih"),
        ({"stok": True}, "Stok harus angka bulat 0 atau lebih"),
        ({"nama": "Ab"}, "Nama wajib diisi, minimal 3 karakter"),
        ({"nama": "   "}, "Nama wajib diisi, minimal 3 karakter"),
        ({"harga": 0}, "Harga harus angka bulat lebih dari 0"),
        ({"harga": "16000"}, "Harga harus angka bulat lebih dari 0"),
        ({"stok_minimum": -1}, "Stok minimum harus angka bulat 0 atau lebih"),
        ({"foo": "bar"}, "Tidak ada data yang diubah. Kirim nama, harga, barcode, stok_minimum, tambah_stok, atau stok"),
    ]

    for payload, pesan in kasus:
        resp = client.put(f"/produk/{produk_id}", json=payload)
        assert resp.status_code == 400, payload
        assert resp.get_json()["message"] == pesan, payload

    nasi = [p for p in client.get("/produk").get_json()["data"] if p["id"] == produk_id][0]
    assert nasi["nama"] == "Nasi Goreng"
    assert nasi["harga"] == 15000
    assert nasi["stok"] == 20


def test_hapus_produk_tanpa_riwayat(client, produk):
    produk_id = produk["Air Mineral"]["id"]

    resp = client.delete(f"/produk/{produk_id}")

    assert resp.status_code == 200
    assert resp.get_json() == {"message": "Produk dihapus"}
    assert client.put(f"/produk/{produk_id}", json={"tambah_stok": 1}).status_code == 404
    sisa = [p["id"] for p in client.get("/produk").get_json()["data"]]
    assert produk_id not in sisa


def test_hapus_produk_tidak_ditemukan_404(client):
    resp = client.delete("/produk/999")

    assert resp.status_code == 404
    assert resp.get_json() == {"message": "Produk tidak ditemukan"}


def test_hapus_produk_dengan_riwayat_transaksi_ditolak(client, produk):
    nasi = produk["Nasi Goreng"]
    transaksi = client.post(
        "/transaksi",
        json={
            "items": [{"produk_id": nasi["id"], "jumlah": 1}],
            "metode_bayar": "tunai",
            "nominal_bayar": 20000,
        },
    )
    assert transaksi.status_code == 201

    resp = client.delete(f"/produk/{nasi['id']}")

    assert resp.status_code == 400
    assert resp.get_json() == {"message": "Produk punya riwayat transaksi, tidak bisa dihapus"}
    assert nasi["id"] in [p["id"] for p in client.get("/produk").get_json()["data"]]
