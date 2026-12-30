def kirim_transaksi(client, items, metode="tunai", nominal=50000):
    return client.post(
        "/transaksi",
        json={
            "items": items,
            "metode_bayar": metode,
            "nominal_bayar": nominal,
        },
    )


def stok_produk(client, produk_id):
    daftar = client.get("/produk").get_json()["data"]
    return next(p["stok"] for p in daftar if p["id"] == produk_id)


def test_transaksi_tunai_berhasil(client, produk):
    nasi = produk["Nasi Goreng"]
    teh = produk["Es Teh Manis"]

    resp = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 2}, {"produk_id": teh["id"], "jumlah": 1}],
        nominal=50000,
    )

    assert resp.status_code == 201
    body = resp.get_json()
    assert body["message"] == "Transaksi berhasil"
    data = body["data"]
    assert data["id"] == 1
    assert data["kode"] == "TRX-001"
    assert data["tanggal"]
    assert data["items"] == [
        {
            "produk_id": nasi["id"],
            "nama_produk": "Nasi Goreng",
            "jumlah": 2,
            "harga_satuan": 15000,
            "subtotal": 30000,
        },
        {
            "produk_id": teh["id"],
            "nama_produk": "Es Teh Manis",
            "jumlah": 1,
            "harga_satuan": 5000,
            "subtotal": 5000,
        },
    ]
    assert data["total"] == 35000
    assert data["pajak"] == 3500
    assert data["total_bayar"] == 38500
    assert data["metode_bayar"] == "tunai"
    assert data["nominal_bayar"] == 50000
    assert data["kembalian"] == 11500
    assert data["peringatan_stok"] == []
    assert stok_produk(client, nasi["id"]) == 18
    assert stok_produk(client, teh["id"]) == 49


def test_kode_transaksi_berurutan(client, produk):
    teh = produk["Es Teh Manis"]

    pertama = kirim_transaksi(client, [{"produk_id": teh["id"], "jumlah": 1}], nominal=10000)
    kedua = kirim_transaksi(client, [{"produk_id": teh["id"], "jumlah": 1}], nominal=10000)

    assert pertama.get_json()["data"]["kode"] == "TRX-001"
    assert kedua.get_json()["data"]["kode"] == "TRX-002"


def test_metode_qris_dan_debit_dengan_uang_pas(client, produk):
    teh = produk["Es Teh Manis"]

    qris = kirim_transaksi(client, [{"produk_id": teh["id"], "jumlah": 1}], "qris", 5500)
    debit = kirim_transaksi(client, [{"produk_id": teh["id"], "jumlah": 1}], "debit", 6000)

    assert qris.status_code == 201
    assert qris.get_json()["data"]["metode_bayar"] == "qris"
    assert qris.get_json()["data"]["total_bayar"] == 5500
    assert qris.get_json()["data"]["kembalian"] == 0
    assert debit.status_code == 201
    assert debit.get_json()["data"]["metode_bayar"] == "debit"
    assert debit.get_json()["data"]["kembalian"] == 500
    assert stok_produk(client, teh["id"]) == 48


def test_peringatan_stok_saat_stok_menyentuh_minimum(client, produk):
    roti = client.post(
        "/produk",
        json={"nama": "Roti", "harga": 4000, "stok": 3, "stok_minimum": 2},
    ).get_json()["data"]

    resp = kirim_transaksi(
        client,
        [{"produk_id": roti["id"], "jumlah": 1}],
        nominal=5000,
    )

    assert resp.status_code == 201
    data = resp.get_json()["data"]
    assert data["total"] == 4000
    assert data["pajak"] == 400
    assert data["total_bayar"] == 4400
    assert data["kembalian"] == 600
    assert data["peringatan_stok"] == [{"produk_id": roti["id"], "nama": "Roti", "stok": 2}]
    assert stok_produk(client, roti["id"]) == 2


def test_produk_sama_dijumlahkan_untuk_cek_stok(client, produk):
    nasi = produk["Nasi Goreng"]

    gagal = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 15}, {"produk_id": nasi["id"], "jumlah": 10}],
        nominal=500000,
    )

    assert gagal.status_code == 400
    assert gagal.get_json()["message"] == "Stok Nasi Goreng tidak cukup"
    assert stok_produk(client, nasi["id"]) == 20
    assert client.get("/transaksi").get_json()["data"] == []


def test_produk_sama_valid_dihitung_per_baris(client, produk):
    nasi = produk["Nasi Goreng"]

    resp = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 2}, {"produk_id": nasi["id"], "jumlah": 3}],
        nominal=100000,
    )

    assert resp.status_code == 201
    data = resp.get_json()["data"]
    assert data["total"] == 75000
    assert data["pajak"] == 7500
    assert data["total_bayar"] == 82500
    assert data["kembalian"] == 17500
    assert [item["jumlah"] for item in data["items"]] == [2, 3]
    assert stok_produk(client, nasi["id"]) == 15


def test_transaksi_gagal_tidak_mengubah_stok_produk_lain(client, produk):
    nasi = produk["Nasi Goreng"]
    ayam = produk["Ayam Geprek"]

    resp = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 2}, {"produk_id": ayam["id"], "jumlah": 999}],
        nominal=500000,
    )

    assert resp.status_code == 400
    assert resp.get_json()["message"] == "Stok Ayam Geprek tidak cukup"
    assert stok_produk(client, nasi["id"]) == 20
    assert stok_produk(client, ayam["id"]) == 15
    assert client.get("/transaksi").get_json()["data"] == []


def test_transaksi_produk_tidak_ditemukan_404(client, produk):
    nasi = produk["Nasi Goreng"]

    resp = kirim_transaksi(
        client,
        [{"produk_id": nasi["id"], "jumlah": 2}, {"produk_id": 9999, "jumlah": 1}],
        nominal=500000,
    )

    assert resp.status_code == 404
    assert resp.get_json()["message"] == "Produk dengan id 9999 tidak ditemukan"
    assert stok_produk(client, nasi["id"]) == 20


def test_input_transaksi_tidak_valid_ditolak_tanpa_mengubah_data(client, produk):
    nasi = produk["Nasi Goreng"]
    nasi_id = nasi["id"]
    valid_item = [{"produk_id": nasi_id, "jumlah": 1}]
    kasus = [
        ({"items": [], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "Items tidak boleh kosong"),
        ({"items": "nasi", "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "Items tidak boleh kosong"),
        ({"items": ["nasi"], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "Format item tidak valid"),
        ({"items": valid_item, "metode_bayar": "kartu", "nominal_bayar": 50000}, 400, "Metode bayar harus tunai, qris, atau debit"),
        ({"items": valid_item, "nominal_bayar": 50000}, 400, "Metode bayar harus tunai, qris, atau debit"),
        ({"items": [{"jumlah": 1}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "produk_id harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": 0, "jumlah": 1}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "produk_id harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": "1", "jumlah": 1}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "produk_id harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": True, "jumlah": 1}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "produk_id harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": nasi_id, "jumlah": 0}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "jumlah harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": nasi_id, "jumlah": -1}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "jumlah harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": nasi_id, "jumlah": "2"}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "jumlah harus angka bulat lebih dari 0"),
        ({"items": [{"produk_id": nasi_id, "jumlah": True}], "metode_bayar": "tunai", "nominal_bayar": 50000}, 400, "jumlah harus angka bulat lebih dari 0"),
        ({"items": valid_item, "metode_bayar": "tunai"}, 400, "Nominal bayar harus angka bulat 0 atau lebih"),
        ({"items": valid_item, "metode_bayar": "tunai", "nominal_bayar": -1}, 400, "Nominal bayar harus angka bulat 0 atau lebih"),
        ({"items": valid_item, "metode_bayar": "tunai", "nominal_bayar": "50000"}, 400, "Nominal bayar harus angka bulat 0 atau lebih"),
        ({"items": valid_item, "metode_bayar": "tunai", "nominal_bayar": True}, 400, "Nominal bayar harus angka bulat 0 atau lebih"),
        ({"items": valid_item, "metode_bayar": "tunai", "nominal_bayar": 1000}, 400, "Nominal bayar kurang. Total bayar 16500"),
    ]

    for payload, status, pesan in kasus:
        resp = client.post("/transaksi", json=payload)
        assert resp.status_code == status, payload
        assert resp.get_json()["message"] == pesan, payload

    assert stok_produk(client, nasi_id) == 20
    laporan = client.get("/transaksi").get_json()
    assert laporan["data"] == []
    assert laporan["rekap"] == {
        "jumlah_transaksi": 0,
        "total_pendapatan": 0,
        "total_pajak": 0,
        "total_item": 0,
    }
