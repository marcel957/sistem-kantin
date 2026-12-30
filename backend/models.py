from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


class Pengguna(db.Model):
    __tablename__ = "pengguna"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        }


class Produk(db.Model):
    __tablename__ = "produk"

    id = db.Column(db.Integer, primary_key=True)
    barcode = db.Column(db.String(50), unique=True, nullable=True)
    nama = db.Column(db.String(100), nullable=False)
    harga = db.Column(db.Integer, nullable=False)
    stok = db.Column(db.Integer, nullable=False, default=0)
    stok_minimum = db.Column(db.Integer, nullable=False, default=5)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )

    detail = db.relationship("DetailTransaksi", back_populates="produk")

    def to_dict(self):
        return {
            "id": self.id,
            "barcode": self.barcode,
            "nama": self.nama,
            "harga": self.harga,
            "stok": self.stok,
            "stok_minimum": self.stok_minimum,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            "updated_at": self.updated_at.strftime("%Y-%m-%d %H:%M:%S"),
        }


class Transaksi(db.Model):
    __tablename__ = "transaksi"

    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    tanggal = db.Column(db.DateTime, nullable=False, default=datetime.now)
    total = db.Column(db.Integer, nullable=False, default=0)
    pajak = db.Column(db.Integer, nullable=False, default=0)
    total_bayar = db.Column(db.Integer, nullable=False, default=0)
    metode_bayar = db.Column(db.String(20), nullable=False, default="tunai")
    nominal_bayar = db.Column(db.Integer, nullable=False, default=0)
    kembalian = db.Column(db.Integer, nullable=False, default=0)

    detail = db.relationship(
        "DetailTransaksi",
        back_populates="transaksi",
        cascade="all, delete-orphan",
        order_by="DetailTransaksi.id",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "kode": self.kode,
            "tanggal": self.tanggal.strftime("%Y-%m-%d %H:%M:%S"),
            "items": [item.to_dict() for item in self.detail],
            "total": self.total,
            "pajak": self.pajak,
            "total_bayar": self.total_bayar,
            "metode_bayar": self.metode_bayar,
            "nominal_bayar": self.nominal_bayar,
            "kembalian": self.kembalian,
        }


class DetailTransaksi(db.Model):
    __tablename__ = "detail_transaksi"

    id = db.Column(db.Integer, primary_key=True)
    transaksi_id = db.Column(
        db.Integer,
        db.ForeignKey("transaksi.id", ondelete="CASCADE"),
        nullable=False,
    )
    produk_id = db.Column(
        db.Integer,
        db.ForeignKey("produk.id", ondelete="RESTRICT"),
        nullable=False,
    )
    jumlah = db.Column(db.Integer, nullable=False)
    harga_satuan = db.Column(db.Integer, nullable=False)
    subtotal = db.Column(db.Integer, nullable=False)

    transaksi = db.relationship("Transaksi", back_populates="detail")
    produk = db.relationship("Produk", back_populates="detail")

    def to_dict(self):
        return {
            "produk_id": self.produk_id,
            "nama_produk": self.produk.nama if self.produk else None,
            "jumlah": self.jumlah,
            "harga_satuan": self.harga_satuan,
            "subtotal": self.subtotal,
        }
