import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

OPERASI_API = {
    ("POST", "/login"),
    ("PUT", "/pengguna/password"),
    ("POST", "/produk"),
    ("GET", "/produk"),
    ("PUT", "/produk/{id}"),
    ("DELETE", "/produk/{id}"),
    ("POST", "/transaksi"),
    ("GET", "/transaksi"),
    ("GET", "/transaksi/{id}"),
}

OPERASI_PUBLIK = {("GET", "/"), ("GET", "/demo"), ("POST", "/login")}


def test_openapi_mendokumentasikan_semua_endpoint():
    spec = yaml.safe_load((ROOT / "openapi.yaml").read_text(encoding="utf-8"))

    assert spec["openapi"].startswith("3.")
    operasi = {}
    for path, item in spec["paths"].items():
        for method, detail in item.items():
            if method in {"get", "post", "put", "delete", "patch"}:
                operasi[(method.upper(), path)] = detail

    assert OPERASI_API <= set(operasi)
    for kunci, detail in operasi.items():
        assert detail["operationId"], kunci
        assert detail["responses"], kunci
        if kunci in OPERASI_PUBLIK:
            assert detail.get("security") == [], kunci
        else:
            assert "401" in detail["responses"], kunci

    skema = spec["components"]["securitySchemes"]
    assert skema["bearerAuth"] == {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "itsdangerous signed token (12 jam)",
        "description": (
            "Token dari `POST /login` atau `PUT /pengguna/password`. Kirim header\n"
            "`Authorization: Bearer <token>`. Token gugur jika password diganti.\n"
        ),
    }
    assert spec["security"] == [{"bearerAuth": []}]
    assert "GantiPasswordRequest" in spec["components"]["schemas"]


def test_postman_collection_10_request_lengkap_dengan_test():
    collection = json.loads(
        (ROOT / "postman" / "Sistem_Kantin.postman_collection.json").read_text(encoding="utf-8")
    )
    environment = json.loads(
        (ROOT / "postman" / "Sistem_Kantin.postman_environment.json").read_text(encoding="utf-8")
    )

    assert collection["info"]["schema"].endswith("/v2.1.0/collection.json")
    item = collection["item"]
    assert len(item) == 10
    assert [i["request"]["method"] for i in item] == [
        "POST", "POST", "GET", "PUT", "DELETE", "POST", "GET", "GET", "PUT", "PUT"
    ]
    assert [i["name"] for i in item] == [
        "1. Login",
        "2. Tambah Produk",
        "3. Lihat Produk",
        "4. Restock / Opname / Edit",
        "5. Hapus Produk",
        "6. Kasir / Transaksi",
        "7. Laporan Transaksi",
        "8. Detail Transaksi",
        "9. Ganti Password",
        "10. Ganti Password (kembalikan)",
    ]
    for req in item:
        event = {e["listen"]: e["script"]["exec"] for e in req.get("event", [])}
        assert "test" in event, req["name"]
        body = req["request"].get("body")
        if body and body.get("mode") == "raw" and "{{barcode_baru}}" not in body["raw"]:
            json.loads(body["raw"])
        assert "{{baseUrl}}" in req["request"]["url"]["raw"]

    # Login menyimpan token; semua request lain membawa Bearer {{token}}.
    login_script = "\n".join(
        {e["listen"]: e["script"]["exec"] for e in item[0]["event"]}["test"]
    )
    assert 'pm.collectionVariables.set("token"' in login_script
    for req in item[1:]:
        header = {h["key"]: h["value"] for h in req["request"].get("header", [])}
        assert header.get("Authorization") == "Bearer {{token}}", req["name"]

    variables = {v["key"]: v["value"] for v in collection["variable"]}
    assert "baseUrl" in variables
    assert variables["token"] == ""
    assert environment["values"][0] == {
        "key": "baseUrl",
        "value": "http://127.0.0.1:5000",
        "type": "default",
        "enabled": True,
    }


def test_compose_siap_dipakai_deploy():
    compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert {"api", "db"} <= set(services)
    assert services["db"]["image"].startswith("mysql:8.4")
    assert "latest" not in services["db"]["image"]
    assert services["db"]["healthcheck"]
    assert "db_data:/var/lib/mysql" in services["db"]["volumes"]
    assert any("db_kantin.sql" in v for v in services["db"]["volumes"])
    assert services["api"]["depends_on"]["db"]["condition"] == "service_healthy"
    assert services["api"]["healthcheck"]
    assert "KANTIN_SECRET_KEY" in services["api"]["environment"]
    assert "db_data" in compose["volumes"]
    assert (ROOT / "Dockerfile").exists()
    assert (ROOT / ".dockerignore").exists()
    assert (ROOT / ".env.example").exists()


def test_ci_menjalankan_pytest_docker_dan_newman():
    ci = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    assert {"test", "docker"} <= set(ci["jobs"])

    langkah_test = "\n".join(
        str(s.get("run", "")) for s in ci["jobs"]["test"]["steps"]
    )
    assert "pytest" in langkah_test
    assert "openapi" in langkah_test.lower()

    langkah_docker = [
        str(s.get("run", "")) for s in ci["jobs"]["docker"]["steps"]
    ]
    gabungan = "\n".join(langkah_docker)
    assert any("docker compose up -d --build" in s for s in langkah_docker)
    assert "newman" in gabungan
    assert "Sistem_Kantin.postman_collection.json" in gabungan
    assert "docker compose down -v" in gabungan
