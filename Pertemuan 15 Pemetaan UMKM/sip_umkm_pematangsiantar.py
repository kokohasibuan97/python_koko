# ======================================================================
# BAGIAN: database
# ======================================================================
import os
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_DIR = os.path.join(BASE_DIR, "database")
DB_PATH = os.path.join(DB_DIR, "sipumkm_siantar.db")
BACKUP_DIR = os.path.join(DB_DIR, "backup")
FOTO_DIR = os.path.join(BASE_DIR, "assets", "foto")
SESSION = {"user": None}
# Batas perkiraan Kota Pematangsiantar: (lat_min, lat_maks, lon_min, lon_maks)
BOUNDS = (2.88, 3.02, 99.00, 99.14)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL, salt TEXT NOT NULL, nama TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','petugas')), aktif INTEGER DEFAULT 1, created_at TEXT);
CREATE TABLE IF NOT EXISTS provinsi(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT UNIQUE NOT NULL);
CREATE TABLE IF NOT EXISTS kabupaten(id INTEGER PRIMARY KEY AUTOINCREMENT, provinsi_id INTEGER NOT NULL REFERENCES provinsi(id), nama TEXT NOT NULL, UNIQUE(provinsi_id,nama));
CREATE TABLE IF NOT EXISTS kecamatan(id INTEGER PRIMARY KEY AUTOINCREMENT, kabupaten_id INTEGER NOT NULL REFERENCES kabupaten(id), nama TEXT NOT NULL, UNIQUE(kabupaten_id,nama));
CREATE TABLE IF NOT EXISTS kelurahan(id INTEGER PRIMARY KEY AUTOINCREMENT, kecamatan_id INTEGER NOT NULL REFERENCES kecamatan(id), nama TEXT NOT NULL, UNIQUE(kecamatan_id,nama));
CREATE TABLE IF NOT EXISTS kategori(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT UNIQUE NOT NULL, warna TEXT NOT NULL DEFAULT '#64748B');
CREATE TABLE IF NOT EXISTS umkm(id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT, nama_usaha TEXT NOT NULL, pemilik TEXT NOT NULL,
  nik TEXT, telepon TEXT, alamat TEXT, provinsi_id INTEGER REFERENCES provinsi(id), kabupaten_id INTEGER REFERENCES kabupaten(id),
  kecamatan_id INTEGER REFERENCES kecamatan(id), kelurahan_id INTEGER REFERENCES kelurahan(id),
  kategori_id INTEGER REFERENCES kategori(id), jenis_produk TEXT, tahun_berdiri INTEGER, jumlah_karyawan INTEGER DEFAULT 0,
  modal REAL DEFAULT 0, omzet REAL DEFAULT 0, status TEXT DEFAULT 'Aktif', latitude REAL, longitude REAL,
  foto TEXT, deskripsi TEXT, is_contoh INTEGER DEFAULT 0, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS aktivitas(id INTEGER PRIMARY KEY AUTOINCREMENT, waktu TEXT, username TEXT, aksi TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS pengaturan(kunci TEXT PRIMARY KEY, nilai TEXT);
CREATE TABLE IF NOT EXISTS pembinaan(id INTEGER PRIMARY KEY AUTOINCREMENT, umkm_id INTEGER NOT NULL REFERENCES umkm(id) ON DELETE CASCADE,
  tanggal TEXT NOT NULL, jenis TEXT NOT NULL, status TEXT DEFAULT 'Terjadwal', keterangan TEXT, petugas TEXT, created_at TEXT);
"""

UMKM_SQL = """SELECT u.*, k.nama AS kategori, COALESCE(k.warna,'#64748B') AS warna, p.nama AS provinsi,
 kb.nama AS kabupaten, kc.nama AS kecamatan, kl.nama AS kelurahan FROM umkm u
 LEFT JOIN kategori k ON k.id=u.kategori_id LEFT JOIN provinsi p ON p.id=u.provinsi_id
 LEFT JOIN kabupaten kb ON kb.id=u.kabupaten_id LEFT JOIN kecamatan kc ON kc.id=u.kecamatan_id
 LEFT JOIN kelurahan kl ON kl.id=u.kelurahan_id"""

ORDERS = {"Terbaru": "u.id DESC", "Nama A-Z": "u.nama_usaha COLLATE NOCASE ASC", "Nama Z-A": "u.nama_usaha COLLATE NOCASE DESC",
          "Omzet Tertinggi": "u.omzet DESC", "Omzet Terendah": "u.omzet ASC", "Tahun Berdiri (Terlama)": "u.tahun_berdiri ASC",
          "Karyawan Terbanyak": "u.jumlah_karyawan DESC"}

FIELDS = ["nama_usaha", "pemilik", "nik", "telepon", "alamat", "provinsi_id", "kabupaten_id", "kecamatan_id", "kelurahan_id",
          "kategori_id", "jenis_produk", "tahun_berdiri", "jumlah_karyawan", "modal", "omzet", "status", "latitude", "longitude",
          "foto", "deskripsi"]

KATEGORI_LAMA = [("Kuliner", "#EF4444"), ("Fashion", "#A855F7"), ("Kerajinan Tangan", "#F59E0B"), ("Pertanian", "#22C55E"),
                 ("Peternakan", "#84CC16"), ("Perdagangan", "#3B82F6"), ("Jasa", "#0EA5E9"), ("Teknologi", "#6366F1"),
                 ("Kecantikan", "#EC4899"), ("Lainnya", "#64748B")]
# Palet "Aurora" (pink - ungu - biru - cyan) selaras tema aplikasi
KATEGORI = [("Kuliner", "#FF3D8B"), ("Fashion", "#B44DFF"), ("Kerajinan Tangan", "#FF7A59"), ("Pertanian", "#14D6A0"),
            ("Peternakan", "#A3E635"), ("Perdagangan", "#2F7BFF"), ("Jasa", "#19C3FF"), ("Teknologi", "#5B5CFF"),
            ("Kecantikan", "#FF9AD5"), ("Lainnya", "#4B5C8A")]

KATEGORI_NAVY = [("Kuliner", "#F97316"), ("Fashion", "#8B5CF6"), ("Kerajinan Tangan", "#F59E0B"), ("Pertanian", "#16A34A"),
                ("Peternakan", "#84CC16"), ("Perdagangan", "#2563EB"), ("Jasa", "#0891B2"), ("Teknologi", "#4F46E5"),
                ("Kecantikan", "#EC4899"), ("Lainnya", "#64748B")]

# Kelurahan: (latitude, longitude) pusat PERKIRAAN - hanya untuk data contoh (verifikasi bila dipakai resmi)
WIL = {
    "Siantar Barat": {"Proklamasi": (2.9570, 99.0540), "Bantan": (2.9640, 99.0520), "Teladan": (2.9520, 99.0590)},
    "Siantar Timur": {"Asuhan": (2.9610, 99.0720), "Pardamean": (2.9590, 99.0770), "Bane": (2.9660, 99.0740)},
    "Siantar Utara": {"Martimbang": (2.9760, 99.0650), "Melayu": (2.9710, 99.0690), "Baringin": (2.9730, 99.0610)},
    "Siantar Selatan": {"Sukamaju": (2.9440, 99.0680), "Aek Nauli": (2.9400, 99.0740)},
    "Siantar Marihat": {"Marihat Jaya": (2.9330, 99.0450), "Nagahuta": (2.9380, 99.0500)},
    "Siantar Martoba": {"Tambun Nabolon": (2.9640, 99.1050), "Siopat Suhu": (2.9500, 99.0880)},
    "Siantar Sitalasari": {"Gurilla": (2.9380, 99.0830), "Setia Negara": (2.9300, 99.0900)},
    "Siantar Marimbun": {"Simarimbun": (2.9230, 99.0560), "Marihat Baru": (2.9280, 99.0480)},
}
JT = 1_000_000
# nama, pemilik, kategori, produk, kelurahan, tahun, karyawan, modal, omzet/bulan, status
DUMMY = [
    ("Warung Mie Gomak Kak Rosma", "Rosmaida Simanjuntak", "Kuliner", "Mie gomak & arsik", "Proklamasi", 2012, 6, 25 * JT, 45 * JT, "Aktif"),
    ("Kopi Siantar Roastery", "Dimas Sinaga", "Kuliner", "Kopi sangrai", "Asuhan", 2018, 5, 80 * JT, 60 * JT, "Aktif"),
    ("Roti Panggang Bang Ucok", "Ucok Siregar", "Kuliner", "Roti bakar & kopi", "Pardamean", 2005, 8, 30 * JT, 70 * JT, "Aktif"),
    ("Butik Ulos Boru Purba", "Lasma Purba", "Fashion", "Busana ulos modern", "Martimbang", 2015, 12, 150 * JT, 120 * JT, "Aktif"),
    ("Distro Kaos Horas", "Rizky Damanik", "Fashion", "Kaos sablon", "Melayu", 2019, 7, 90 * JT, 85 * JT, "Aktif"),
    ("Anyaman Pandan Mak Butet", "Butet Sitorus", "Kerajinan Tangan", "Tikar & tas pandan", "Marihat Jaya", 2008, 10, 40 * JT, 35 * JT, "Aktif"),
    ("Ukiran Kayu Batak Sihombing", "Hendra Sihombing", "Kerajinan Tangan", "Ukiran kayu", "Sukamaju", 2016, 6, 120 * JT, 50 * JT, "Aktif"),
    ("Tani Hidroponik Segar Siantar", "Agus Tambunan", "Pertanian", "Sayur hidroponik", "Simarimbun", 2020, 4, 60 * JT, 28 * JT, "Aktif"),
    ("Kebun Jamur Setia", "Yusuf Nainggolan", "Pertanian", "Jamur tiram", "Setia Negara", 2017, 5, 35 * JT, 22 * JT, "Tidak Aktif"),
    ("Ternak Ayam Kampung Gurilla", "Dedi Saragih", "Peternakan", "Ayam kampung", "Gurilla", 2014, 3, 50 * JT, 30 * JT, "Aktif"),
    ("Budidaya Lele Berkah", "Tono Manurung", "Peternakan", "Lele konsumsi", "Marihat Baru", 2018, 4, 45 * JT, 18 * JT, "Tidak Aktif"),
    ("Toko Kelontong Horas Jaya", "Mamat Hutagalung", "Perdagangan", "Sembako", "Bantan", 2001, 4, 100 * JT, 90 * JT, "Aktif"),
    ("Grosir Alat Tulis Teladan", "Lina Marpaung", "Perdagangan", "Alat tulis kantor", "Teladan", 2011, 6, 200 * JT, 150 * JT, "Aktif"),
    ("Laundry Kilat Baringin", "Fajar Nugraha", "Jasa", "Laundry kiloan", "Baringin", 2019, 5, 70 * JT, 40 * JT, "Aktif"),
    ("Bengkel Motor Jaya Abadi", "Slamet Riyadi", "Jasa", "Servis motor", "Bane", 2010, 4, 60 * JT, 55 * JT, "Aktif"),
    ("Pixel Studio Web & Aplikasi", "Bayu Lumbantobing", "Teknologi", "Pembuatan website", "Aek Nauli", 2021, 8, 90 * JT, 110 * JT, "Aktif"),
    ("Servis Gadget Siopat Digital", "Rama Putra", "Teknologi", "Servis ponsel", "Siopat Suhu", 2016, 3, 40 * JT, 32 * JT, "Aktif"),
    ("Salon Cantik Alami", "Maya Pasaribu", "Kecantikan", "Salon & spa", "Nagahuta", 2013, 7, 85 * JT, 65 * JT, "Aktif"),
    ("Racikan Herbal Nusantara", "Putri Girsang", "Kecantikan", "Skincare herbal", "Tambun Nabolon", 2020, 5, 55 * JT, 38 * JT, "Tidak Aktif"),
    ("Oleh-Oleh Khas Siantar Corner", "Eka Silalahi", "Lainnya", "Suvenir & makanan khas", "Proklamasi", 2009, 9, 130 * JT, 160 * JT, "Aktif"),
    ("Dapur Bolu Kak Nia", "Nia Situmorang", "Kuliner", "Bolu & kue kering", "Marihat Jaya", 2017, 6, 40 * JT, 52 * JT, "Aktif"),
    ("Konveksi Seragam Martimbang", "Dani Firmansyah", "Fashion", "Seragam & jaket", "Martimbang", 2007, 15, 250 * JT, 210 * JT, "Aktif"),
]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


def q(sql, p=()):
    c = conn()
    try:
        return c.execute(sql, p).fetchall()
    finally:
        c.close()


def ex(sql, p=()):
    c = conn()
    try:
        cur = c.execute(sql, p)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


# ---------------------------------------------------------------- keamanan
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex(), salt


def authenticate(username, pw):
    r = q("SELECT * FROM users WHERE username=? AND aktif=1", (username,))
    if r and secrets.compare_digest(hash_pw(pw, r[0]["salt"])[0], r[0]["password_hash"]):
        return dict(r[0])
    return None


def current_user():
    return SESSION["user"] or {"username": "-", "nama": "-", "role": "petugas"}


def is_admin():
    return current_user()["role"] == "admin"


def log(aksi, detail=""):
    try:
        ex("INSERT INTO aktivitas(waktu,username,aksi,detail) VALUES(?,?,?,?)", (now(), current_user()["username"], aksi, detail))
    except sqlite3.Error:
        pass


def ensure():
    """Pastikan semua tabel ada (mis. setelah restore dari backup lama)."""
    c = conn()
    try:
        c.executescript(SCHEMA)
    finally:
        c.close()


def setting(key, default=""):
    try:
        r = q("SELECT nilai FROM pengaturan WHERE kunci=?", (key,))
    except sqlite3.OperationalError:
        ensure()
        r = q("SELECT nilai FROM pengaturan WHERE kunci=?", (key,))
    return r[0]["nilai"] if r and r[0]["nilai"] not in (None, "") else default


def set_setting(key, value):
    try:
        ex("INSERT OR REPLACE INTO pengaturan(kunci,nilai) VALUES(?,?)", (key, str(value)))
    except sqlite3.OperationalError:
        ensure()
        ex("INSERT OR REPLACE INTO pengaturan(kunci,nilai) VALUES(?,?)", (key, str(value)))


# ---------------------------------------------------------------- init & seed
def init_db():
    for d in (DB_DIR, BACKUP_DIR, FOTO_DIR):
        os.makedirs(d, exist_ok=True)
    c = conn()
    c.executescript(SCHEMA)
    # migrasi: ganti warna bawaan lama dengan palet baru (warna yang sudah diubah pengguna tidak disentuh)
    for daftar in (KATEGORI_LAMA, KATEGORI_NAVY):
        for (nm, lama), (_n, baru) in zip(daftar, KATEGORI):
            c.execute("UPDATE kategori SET warna=? WHERE nama=? AND UPPER(warna)=UPPER(?)", (baru, nm, lama))
    c.commit()
    first = c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    c.close()
    if first:
        _seed()


def _seed():
    c = conn()
    for u, pw, nama, role in (("admin", "admin123", "Administrator", "admin"), ("petugas", "petugas123", "Petugas Lapangan", "petugas")):
        h, s = hash_pw(pw)
        c.execute("INSERT INTO users(username,password_hash,salt,nama,role,created_at) VALUES(?,?,?,?,?,?)", (u, h, s, nama, role, now()))
    prov = c.execute("INSERT INTO provinsi(nama) VALUES('Sumatera Utara')").lastrowid
    kab = c.execute("INSERT INTO kabupaten(provinsi_id,nama) VALUES(?,?)", (prov, "Kota Pematangsiantar")).lastrowid
    kel = {}
    for kec, kels in WIL.items():
        kid = c.execute("INSERT INTO kecamatan(kabupaten_id,nama) VALUES(?,?)", (kab, kec)).lastrowid
        for nama, (la, lo) in kels.items():
            lid = c.execute("INSERT INTO kelurahan(kecamatan_id,nama) VALUES(?,?)", (kid, nama)).lastrowid
            kel[nama] = (kid, lid, la, lo)
    cat = {}
    for n, w in KATEGORI:
        cat[n] = c.execute("INSERT INTO kategori(nama,warna) VALUES(?,?)", (n, w)).lastrowid
    total = len(DUMMY)
    for i, (nama, pem, kt, prod, kl, th, kar, modal, omzet, st) in enumerate(DUMMY):
        kid, lid, la, lo = kel[kl]
        lat = round(la + ((i * 37) % 21 - 10) * 0.0003, 6)
        lon = round(lo + ((i * 53) % 21 - 10) * 0.0003, 6)
        ts = (datetime.now() - timedelta(days=(total - i) * 3, hours=i)).strftime("%Y-%m-%d %H:%M:%S")
        cur = c.execute(
            """INSERT INTO umkm(nama_usaha,pemilik,telepon,alamat,provinsi_id,kabupaten_id,kecamatan_id,kelurahan_id,kategori_id,
            jenis_produk,tahun_berdiri,jumlah_karyawan,modal,omzet,status,latitude,longitude,deskripsi,is_contoh,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)""",
            (nama, pem, f"0812-0000-{1000 + i}", f"Jl. Contoh No. {i + 1}, {kl}", prov, kab, kid, lid, cat[kt], prod, th, kar,
             modal, omzet, st, lat, lon, "[DATA CONTOH] Data ini hanya untuk pengujian dan demonstrasi aplikasi.", ts, ts))
        c.execute("UPDATE umkm SET kode=? WHERE id=?", (f"UMKM-{cur.lastrowid:04d}", cur.lastrowid))
    c.execute("INSERT INTO aktivitas(waktu,username,aksi,detail) VALUES(?,?,?,?)", (now(), "system", "Inisialisasi", "Database dibuat dengan data contoh"))
    c.commit()
    c.close()


# ---------------------------------------------------------------- helper data
def skala(omzet_bulan):
    th = (omzet_bulan or 0) * 12
    return "Mikro" if th <= 2e9 else "Kecil" if th <= 15e9 else "Menengah"


def opts(table, parent_col=None, pid=None):
    """Kembalikan dict {nama: id} untuk tabel referensi."""
    if parent_col:
        rows = q(f"SELECT id,nama FROM {table} WHERE {parent_col}=? ORDER BY nama", (pid,))
    else:
        rows = q(f"SELECT id,nama FROM {table} ORDER BY nama")
    return {r["nama"]: r["id"] for r in rows}


def get_or_create(table, nama, parent_col=None, pid=None):
    nama = nama.strip()
    if parent_col:
        r = q(f"SELECT id FROM {table} WHERE {parent_col}=? AND nama=? COLLATE NOCASE", (pid, nama))
    else:
        r = q(f"SELECT id FROM {table} WHERE nama=? COLLATE NOCASE", (nama,))
    if r:
        return r[0]["id"]
    if parent_col:
        return ex(f"INSERT INTO {table}({parent_col},nama) VALUES(?,?)", (pid, nama))
    return ex(f"INSERT INTO {table}(nama) VALUES(?)", (nama,))


def _enrich(r):
    d = dict(r)
    d["skala"] = skala(d.get("omzet"))
    return d


def list_umkm(search="", kategori_id=None, kecamatan_id=None, kelurahan_id=None, status=None, order="Terbaru"):
    w, p = [], []
    if search:
        w.append("(u.nama_usaha LIKE ? OR u.pemilik LIKE ? OR u.kode LIKE ? OR u.jenis_produk LIKE ? OR u.alamat LIKE ?)")
        p += [f"%{search}%"] * 5
    for col, val in (("u.kategori_id", kategori_id), ("u.kecamatan_id", kecamatan_id), ("u.kelurahan_id", kelurahan_id), ("u.status", status)):
        if val:
            w.append(f"{col}=?")
            p.append(val)
    sql = UMKM_SQL + (" WHERE " + " AND ".join(w) if w else "") + " ORDER BY " + ORDERS.get(order, ORDERS["Terbaru"])
    return [_enrich(r) for r in q(sql, p)]


def get_umkm(uid):
    r = q(UMKM_SQL + " WHERE u.id=?", (uid,))
    return _enrich(r[0]) if r else None


def exists_umkm(nama, pemilik, exclude_id=None):
    r = q("SELECT id FROM umkm WHERE nama_usaha=? COLLATE NOCASE AND pemilik=? COLLATE NOCASE AND id<>?", (nama.strip(), pemilik.strip(), exclude_id or 0))
    return bool(r)


def save_umkm(d, uid=None):
    vals = [d.get(f) for f in FIELDS]
    if uid:
        ex("UPDATE umkm SET " + ",".join(f + "=?" for f in FIELDS) + ",updated_at=? WHERE id=?", vals + [now(), uid])
        return uid
    uid = ex("INSERT INTO umkm(" + ",".join(FIELDS) + ",created_at,updated_at) VALUES(" + ",".join("?" * (len(FIELDS) + 2)) + ")", vals + [now(), now()])
    ex("UPDATE umkm SET kode=? WHERE id=?", (f"UMKM-{uid:04d}", uid))
    return uid


def delete_umkm(uid):
    ex("DELETE FROM umkm WHERE id=?", (uid,))

import types as _types
db = _types.SimpleNamespace(**{k: v for k, v in list(globals().items()) if not k.startswith('__')})


# ======================================================================
# BAGIAN: theme
# ======================================================================
import threading
import math
import re
import tkinter as tk
import tkinter.font as tkfont
from functools import lru_cache
import numpy as np
import customtkinter as ctk
from tkinter import ttk, messagebox
from PIL import Image, ImageDraw, ImageTk

# ----------------------------------------------------------------------
# Palet "Neon Sunset": ink gelap + gradien ungu -> pink -> jingga, aksen cyan
# ----------------------------------------------------------------------
INK, INK2, INK3 = "#07050F", "#140B2A", "#26124F"
PINK, PINK_D = "#FF4FB0", "#D91E8F"
ORANGE, GOLD = "#FF8AD0", "#FFD6F0"
VIOLET, VIOLET_D = "#8B5CF6", "#7C3AED"
CYAN, BLUE = "#2EE6FF", "#2F8BFF"
NAVY, NAVY2, NAVY3 = "#1A1040", INK2, INK3
TEAL, TEAL_D = PINK, PINK_D  # nama lama dipertahankan agar kode lain tetap jalan
BG, WHITE, TEXT, MUTED, BORDER = "#F3F1FB", "#FFFFFF", "#1A1040", "#6E6A94", "#E3E0F6"
OK, DANGER, WARN, INFO = "#10B981", "#F43F5E", "#F59E0B", "#06B6D4"
FIELD_BG, FIELD_BD = "#F6F4FF", "#D9D4F5"
FONT = "Segoe UI"
ALL = "Semua"


def ui_scale(widget):
    """Faktor skala DPI customtkinter (kanvas tk memakai piksel asli, jadi ukuran widget ctk harus dibagi faktor ini)."""
    try:
        return float(ctk.ScalingTracker.get_widget_scaling(widget))
    except Exception:  # noqa: BLE001
        try:
            return widget.winfo_fpixels("1i") / 96.0
        except Exception:  # noqa: BLE001
            return 1.0


def pick_font():
    """Pakai font yang lebih modern bila terpasang (Poppins / Nunito), jika tidak tetap Segoe UI."""
    global FONT
    try:
        have = {f.lower(): f for f in tkfont.families()}
        for name in ("Poppins", "Nunito", "Plus Jakarta Sans", "Segoe UI"):
            if name.lower() in have:
                FONT = have[name.lower()]
                return
    except Exception:  # noqa: BLE001
        pass


def _h2r(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def _st(*cols):
    """Daftar warna -> stops gradien (posisi merata). Hashable agar bisa di-cache."""
    n = max(len(cols) - 1, 1)
    return tuple((i / n, _h2r(c) if isinstance(c, str) else tuple(c)) for i, c in enumerate(cols))


def _adj(stops, p):
    """p>0 mencerahkan, p<0 menggelapkan."""
    out = []
    for pos, c in stops:
        c2 = tuple(int(v + (255 - v) * p) for v in c) if p >= 0 else tuple(int(v * (1 + p)) for v in c)
        out.append((pos, c2))
    return tuple(out)


G_MAIN = _st("#00C2FF", "#7A3CFF")
G_HOT = _st("#2E7BFF", "#C026FF")
G_BRAND = _st("#009DFF", "#5A4BFF", "#B026FF")
G_RAIN = _st("#1FE5FF", "#2E7BFF", "#8B3DFF", "#E040FF")
G_NAV = _st("#009DFF", "#5A4BFF", "#B026FF")
G_HEAD = _st("#14105C", "#3B35E8", "#A52BFF")


@lru_cache(maxsize=256)
def grad_image(w, h, stops, radius=0, angle=0.0, ss=3):
    """Gambar RGBA gradien (angle 0 = kiri->kanan, 90 = atas->bawah), sudut membulat anti-alias."""
    w, h = max(int(w), 1), max(int(h), 1)
    W, H = max(w * ss, 2), max(h * ss, 2)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    a = math.radians(angle)
    proj = xx * math.cos(a) + yy * math.sin(a)
    lo, hi = float(proj.min()), float(proj.max())
    t = (proj - lo) / max(hi - lo, 1e-6)
    pos = [s[0] for s in stops]
    out = np.zeros((H, W, 3), np.float32)
    for ch in range(3):
        out[..., ch] = np.interp(t, pos, [s[1][ch] for s in stops])
    img = Image.fromarray(out.clip(0, 255).astype("uint8"), "RGB").convert("RGBA")
    if radius:
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=float(radius) * ss, fill=255)
        img.putalpha(mask)
    return img.resize((w, h), Image.LANCZOS) if ss != 1 else img


def ctk_img(pil, size=None):
    return ctk.CTkImage(light_image=pil, dark_image=pil, size=size or pil.size)


def _glossy(im):
    """Tambahkan kilau lembut di separuh atas gambar tombol/ubin agar tampak 'timbul'."""
    w, h = im.size
    ss = 3
    hl = Image.new("RGBA", (w * ss, h * ss), (255, 255, 255, 0))
    ImageDraw.Draw(hl).rounded_rectangle([h * .30 * ss, 2 * ss, (w - h * .30) * ss, h * .47 * ss], radius=max(h * .2, 2) * ss,
                                         fill=(255, 255, 255, 38))
    return Image.alpha_composite(im.convert("RGBA"), hl.resize((w, h), Image.LANCZOS))


def _neon_rim(im, stops):
    """Garis tepi terang (warna gradien yang dicerahkan) agar tombol tampak menyala."""
    w, h = im.size
    edge = grad_image(w, h, _adj(stops, 0.55), angle=0).copy()
    edge.putalpha(_panel(w, h, h // 2, (255, 255, 255), (255, 255, 255), 2, fa=0, ba=235).getchannel("A"))
    return Image.alpha_composite(im, edge)


@lru_cache(maxsize=128)
def _glyph(kind, color=(255, 255, 255, 255), size=26):
    """Ikon garis seragam untuk tombol mode & tab (digambar sendiri, tidak bergantung emoji)."""
    S = size * 8
    u = S / 100.0
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(int(S * 0.085), 2)
    c = tuple(color)

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def R(x0, y0, x1, y1):
        return [x0 * u, y0 * u, x1 * u, y1 * u]

    if kind == "pin":
        d.ellipse(R(26, 8, 74, 56), outline=c, width=w)
        d.line(P((31, 48), (50, 90), (69, 48)), fill=c, width=w, joint="curve")
        d.ellipse(R(42, 24, 58, 40), fill=c)
    elif kind == "cluster":
        d.ellipse(R(6, 40, 50, 84), outline=c, width=w)
        d.ellipse(R(36, 8, 86, 58), outline=c, width=w)
        d.ellipse(R(54, 56, 94, 96), outline=c, width=w)
        for cx, cy in ((28, 62), (61, 33), (74, 76)):
            d.ellipse(R(cx - 6, cy - 6, cx + 6, cy + 6), fill=c)
    elif kind == "heat":
        for r, a in ((46, 70), (32, 130), (17, 255)):
            d.ellipse(R(50 - r, 50 - r, 50 + r, 50 + r), fill=c[:3] + (min(255, int(c[3] * a / 255)),))
    elif kind == "tag":
        d.line(P((12, 12), (52, 12), (90, 50), (52, 88), (12, 48), (12, 12)), fill=c, width=w, joint="curve")
        d.ellipse(R(24, 24, 38, 38), outline=c, width=w)
    elif kind == "layers":
        for y in (12, 40, 68):
            d.rounded_rectangle(R(10, y, 90, y + 22), radius=7 * u, outline=c, width=w)
    elif kind == "users":
        d.ellipse(R(18, 16, 46, 44), outline=c, width=w)
        d.arc(R(6, 54, 58, 112), start=180, end=360, fill=c, width=w)
        d.ellipse(R(56, 22, 80, 46), outline=c, width=w)
        d.arc(R(52, 58, 92, 112), start=200, end=340, fill=c, width=w)
    elif kind == "user":
        d.ellipse(R(30, 10, 70, 50), outline=c, width=w)
        d.arc(R(12, 56, 88, 130), start=195, end=345, fill=c, width=w)
    elif kind == "clock":
        d.ellipse(R(10, 10, 90, 90), outline=c, width=w)
        d.line(P((50, 26), (50, 50), (68, 62)), fill=c, width=w, joint="curve")
    return im.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=16)
def _chev_img(up=False, size=26, gray=False):
    """Ikon dropdown: lingkaran gradien dengan chevron putih (di Bukuverse-style)."""
    S = size * 4
    stops = _st("#D9D4EE", "#C4BDE0") if gray else G_MAIN
    big = grad_image(S, S, stops, radius=S / 2, angle=45, ss=1).copy()
    d = ImageDraw.Draw(big)
    pts = [(S * .30, S * .60), (S * .50, S * .40), (S * .70, S * .60)] if up else [(S * .30, S * .40), (S * .50, S * .60), (S * .70, S * .40)]
    d.line(pts, fill=(255, 255, 255, 255), width=max(int(S * .11), 2), joint="curve")
    return big.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=8)
def _search_icon(size=34):
    S = size * 4
    big = grad_image(S, S, G_HOT, radius=S / 2, angle=45, ss=1).copy()
    d = ImageDraw.Draw(big)
    r, c = S * .17, S * .45
    d.ellipse([c - r, c - r, c + r, c + r], outline=(255, 255, 255, 255), width=max(int(S * .075), 2))
    d.line([(c + r * .75, c + r * .75), (S * .74, S * .74)], fill=(255, 255, 255, 255), width=max(int(S * .085), 2))
    return big.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=32)
def _popup_bg(W, H):
    """Latar popup dropdown: kartu putih membulat dengan bingkai gradien."""
    ss = 3
    base = grad_image(W * ss, H * ss, G_BRAND, radius=18 * ss, angle=35, ss=1).copy()
    inner = Image.new("L", (W * ss, H * ss), 0)
    ImageDraw.Draw(inner).rounded_rectangle([2.5 * ss, 2.5 * ss, W * ss - 1 - 2.5 * ss, H * ss - 1 - 2.5 * ss], radius=16 * ss, fill=255)
    base.paste(Image.new("RGBA", (W * ss, H * ss), (255, 255, 255, 255)), (0, 0), inner)
    return base.resize((W, H), Image.LANCZOS)


def font(size=13, weight="normal"):
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def fmt_rp(v):
    try:
        return "Rp " + f"{float(v or 0):,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "Rp 0"


def card(parent, **kw):
    return ctk.CTkFrame(parent, fg_color=WHITE, corner_radius=20, border_width=1, border_color=BORDER, **kw)


def label(parent, text, size=13, weight="normal", color=TEXT, **kw):
    return ctk.CTkLabel(parent, text=text, font=font(size, weight), text_color=color, **kw)


# ----------------------------------------------------------------------
# Tombol gradien
# ----------------------------------------------------------------------
_BTN = {
    "primary": (_st("#009DFF", "#7A3CFF"), "white"),
    "teal": (_st("#8B3DFF", "#D926FF"), "white"),
    "danger": (_st("#FF2D75", "#D500C8"), "white"),
    "ghost": (_st("#2A2A9E", "#6A2BC9"), "white"),
    "ok": (_st("#00F5A0", "#00D9FF"), "#08123A"),
    "amber": (_st("#FFE53B", "#FF8A2B"), "#2A0A38"),
    "sky": (_st("#1FE5FF", "#2E9BFF"), "#08123A"),
    "violet": (_st("#4F5BFF", "#B026FF"), "white"),
    "title": (_st("#009DFF", "#5A4BFF", "#B026FF"), "white"),
}
_DIS = _st("#DDD8F0", "#E9E5F6")
_DIS_TXT = "#9893BE"


class GradButton(ctk.CTkLabel):
    """Tombol pil bergradien (gambar PIL anti-alias) dengan efek hover & tekan."""

    def __init__(self, parent, text, command=None, kind="primary", width=120, height=44, size=13, clickable=True, **kw):
        state = kw.pop("state", "normal")
        kw.pop("corner_radius", None)
        self._gb_kind, self._gb_w, self._gb_h = kind, int(width), int(height)
        self._gb_cmd, self._gb_state = command, state
        self._gb_hover = self._gb_down = False
        self._gb_cache = {}
        super().__init__(parent, text=text, width=self._gb_w, height=self._gb_h, image=self._gb_image(), compound="center",
                         font=font(size, "bold"), text_color=self._gb_tc(), fg_color="transparent", **kw)
        if clickable:
            self.bind("<Enter>", self._gb_enter)
            self.bind("<Leave>", self._gb_leave)
            self.bind("<ButtonPress-1>", self._gb_press)
            self.bind("<ButtonRelease-1>", self._gb_release)
            try:
                self._label.configure(cursor="hand2")
            except Exception:  # noqa: BLE001
                pass

    def _gb_tc(self):
        return _DIS_TXT if self._gb_state == "disabled" else _BTN[self._gb_kind][1]

    def _gb_image(self):
        key = "off" if self._gb_state == "disabled" else "down" if self._gb_down else "hov" if self._gb_hover else "n"
        im = self._gb_cache.get(key)
        if im is None:
            base = _BTN[self._gb_kind][0]
            stops = _DIS if key == "off" else _adj(base, -0.10) if key == "down" else _adj(base, 0.14) if key == "hov" else base
            pil = grad_image(self._gb_w, self._gb_h, stops, radius=self._gb_h / 2, angle=0)
            im = ctk_img(pil if key == "off" else _neon_rim(_glossy(pil), stops), (self._gb_w, self._gb_h))
            self._gb_cache[key] = im
        return im

    def _gb_refresh(self):
        ctk.CTkLabel.configure(self, image=self._gb_image(), text_color=self._gb_tc())

    def _gb_enter(self, _e=None):
        self._gb_hover = True
        self._gb_refresh()

    def _gb_leave(self, _e=None):
        self._gb_hover = False
        self._gb_refresh()

    def _gb_press(self, _e=None):
        if self._gb_state != "disabled":
            self._gb_down = True
            self._gb_refresh()

    def _gb_release(self, e=None):
        self._gb_down = False
        if self._gb_state == "disabled":
            return
        self._gb_refresh()
        inside = True
        if e is not None:
            try:
                x, y = e.x_root - self.winfo_rootx(), e.y_root - self.winfo_rooty()
                inside = -2 <= x <= self.winfo_width() + 2 and -2 <= y <= self.winfo_height() + 2
            except Exception:  # noqa: BLE001
                inside = True
        if inside and self._gb_cmd:
            self._gb_cmd()

    def configure(self, require_redraw=False, **kw):
        redraw = False
        if "state" in kw:
            self._gb_state, redraw = kw.pop("state"), True
        if "command" in kw:
            self._gb_cmd = kw.pop("command")
        if kw:
            ctk.CTkLabel.configure(self, require_redraw=require_redraw, **kw)
        if redraw:
            self._gb_refresh()


def button(parent, text, command=None, kind="primary", width=120, **kw):
    return GradButton(parent, text, command, kind, width, **kw)


class WideButton(GradButton):
    """Tombol gradien yang otomatis selebar induknya (gambar dibuat ulang saat lebar induk berubah)."""

    def __init__(self, parent, text, command=None, kind="primary", height=46, **kw):
        super().__init__(parent, text, command, kind, 60, height, **kw)
        parent.bind("<Configure>", self._wb_fit, add="+")

    def _wb_fit(self, e):
        try:
            w = int(e.width / ui_scale(self)) - 1
        except Exception:  # noqa: BLE001
            return
        if w < 60 or abs(w - self._gb_w) < 2:
            return
        self._gb_w, self._gb_cache = w, {}
        ctk.CTkLabel.configure(self, width=w, image=self._gb_image())


def pill_title(parent, text, width=180, height=42):
    """Judul seksi/filter: aksen gradien + teks tebal (sengaja tidak berbentuk tombol)."""
    f = ctk.CTkFrame(parent, fg_color="transparent", width=width, height=36)
    f.pack_propagate(False)
    bar = ctk_img(grad_image(6, 26, G_BRAND, radius=3, angle=90), (6, 26))
    f._bar = bar
    ctk.CTkLabel(f, image=bar, text="", width=6, height=26).pack(side="left", padx=(4, 10))
    ctk.CTkLabel(f, text=text, font=font(15, "bold"), text_color=NAVY, anchor="w").pack(side="left")
    return f


class GradBar(tk.Canvas):
    """Garis gradien tipis yang melebar mengikuti lebar induknya."""

    def __init__(self, parent, height=4, stops=G_RAIN, bg=WHITE, rounded=True):
        super().__init__(parent, height=height, bg=bg, highlightthickness=0, bd=0)
        self._gh, self._gstops, self._ground, self._gwidth, self._gimg = height, stops, rounded, 0, None
        self.bind("<Configure>", self._draw)

    def _draw(self, e):
        if e.width < 4 or e.width == self._gwidth:
            return
        self._gwidth = e.width
        self._gimg = ImageTk.PhotoImage(grad_image(e.width, self._gh, self._gstops, radius=self._gh / 2 if self._ground else 0, ss=2))
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self._gimg)


# ----------------------------------------------------------------------
# Input: entry pil, kotak pencarian, dan dropdown bergaya Bukuverse
# ----------------------------------------------------------------------
class PillTabs(tk.Canvas):
    """Tab berbentuk kapsul: jalur lembut + kapsul gradien berkilau pada tab aktif, ikon garis, efek hover."""

    def __init__(self, parent, values, width=290, height=50, command=None, bg=WHITE, icons=None, size=12):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._vals, self._cmd, self._val, self._hov = list(values), command, list(values)[0], None
        self._icons = list(icons) if icons else [None] * len(self._vals)
        self._tw, self._th, self._size = width, height, size
        self._fm = tkfont.Font(family=FONT, size=size, weight="bold")
        raw = [self._fm.measure(v) + (36 if ic else 0) + 40 for v, ic in zip(self._vals, self._icons)]
        inner = width - 12
        self._seg = []
        x = 6.0
        for r in raw:
            w = inner * r / sum(raw)
            self._seg.append((x, x + w))
            x += w
        ph = height - 12
        self._track = ImageTk.PhotoImage(_panel(width, height, height // 2, (228, 238, 250), (205, 220, 238), 1))
        self._act = [ImageTk.PhotoImage(_glossy(grad_image(int(b - a), ph, G_BRAND, radius=ph / 2, angle=0))) for a, b in self._seg]
        self._hv = [ImageTk.PhotoImage(_panel(int(b - a), ph, ph // 2, (255, 255, 255), (120, 180, 255), 2)) for a, b in self._seg]
        isz = 24
        self._g_on = [ImageTk.PhotoImage(_glyph(ic, (255, 255, 255, 255), isz)) if ic else None for ic in self._icons]
        self._g_off = [ImageTk.PhotoImage(_glyph(ic, (10, 95, 200, 255), isz)) if ic else None for ic in self._icons]
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._move)
        self.bind("<Leave>", lambda _e: self._set_hover(None))
        self._draw()

    def _index(self, x):
        for i, (a, b) in enumerate(self._seg):
            if a <= x < b:
                return i
        return None

    def _set_hover(self, i):
        if i != self._hov:
            self._hov = i
            self._draw()

    def _move(self, e):
        self._set_hover(self._index(e.x))

    def _click(self, e):
        i = self._index(e.x)
        if i is not None:
            self.set(self._vals[i])
            if self._cmd:
                self._cmd(self._val)

    def get(self):
        return self._val

    def set(self, v):
        if v in self._vals:
            self._val = v
            self._draw()

    def _draw(self):
        self.delete("all")
        self.create_image(0, 0, anchor="nw", image=self._track)
        for i, (a, b) in enumerate(self._seg):
            on = self._vals[i] == self._val
            if on:
                self.create_image(a, 6, anchor="nw", image=self._act[i])
            elif i == self._hov:
                self.create_image(a, 6, anchor="nw", image=self._hv[i])
            ic = self._icons[i]
            gw = self._fm.measure(self._vals[i]) + (34 if ic else 0)
            x0 = (a + b) / 2 - gw / 2
            if ic:
                self.create_image(x0 + 12, self._th / 2, image=(self._g_on if on else self._g_off)[i])
            self.create_text(x0 + (34 if ic else 0), self._th / 2, text=self._vals[i], anchor="w", font=(FONT, self._size, "bold"),
                             fill="white" if on else "#2E2478")


class ModeTiles(tk.Canvas):
    """Pilihan mode berbentuk ubin besar (2 kolom): ikon + teks. Ubin aktif bergradien berkilau, ubin lain putih dengan hover."""

    def __init__(self, parent, items, width=316, command=None, bg=WHITE, cols=2, th=78, gap=10):
        n = len(items)
        rows = -(-n // cols)
        tw = (width - gap * (cols - 1)) // cols
        super().__init__(parent, width=width, height=rows * th + (rows - 1) * gap, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
        self._vals = [v for v, _ in items]
        self._cmd, self._val, self._hov, self._th, self._tw = command, self._vals[0], None, th, tw
        self._rects = []
        for i in range(n):
            r, c = divmod(i, cols)
            x0, y0 = c * (tw + gap), r * (th + gap)
            self._rects.append((x0, y0, x0 + tw, y0 + th))
        self._im_n = ImageTk.PhotoImage(_panel(tw, th, 22, (255, 255, 255), (205, 220, 238), 2))
        self._im_h = ImageTk.PhotoImage(_panel(tw, th, 22, (240, 247, 255), (80, 160, 255), 2))
        self._im_a = ImageTk.PhotoImage(_glossy(grad_image(tw, th, G_BRAND, radius=22, angle=25)))
        bd = 40
        badge = _circle_img(bd, (255, 255, 255))
        badge.putalpha(badge.getchannel("A").point(lambda v: v * 60 // 255))
        self._bd_on = ImageTk.PhotoImage(badge)
        self._bd_off = ImageTk.PhotoImage(_circle_img(bd, (228, 238, 250)))
        self._g_on = [ImageTk.PhotoImage(_glyph(ic, (255, 255, 255, 255), 26)) for _, ic in items]
        self._g_off = [ImageTk.PhotoImage(_glyph(ic, (10, 95, 200, 255), 26)) for _, ic in items]
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", lambda e: self._set_hover(self._index(e.x, e.y)))
        self.bind("<Leave>", lambda _e: self._set_hover(None))
        self._draw()

    def _index(self, x, y):
        for i, (x0, y0, x1, y1) in enumerate(self._rects):
            if x0 <= x < x1 and y0 <= y < y1:
                return i
        return None

    def _set_hover(self, i):
        if i != self._hov:
            self._hov = i
            self._draw()

    def _click(self, e):
        i = self._index(e.x, e.y)
        if i is not None:
            self.set(self._vals[i])
            if self._cmd:
                self._cmd(self._val)

    def get(self):
        return self._val

    def set(self, v):
        if v in self._vals:
            self._val = v
            self._draw()

    def _draw(self):
        self.delete("all")
        for i, (x0, y0, x1, y1) in enumerate(self._rects):
            on = self._vals[i] == self._val
            self.create_image(x0, y0, anchor="nw", image=self._im_a if on else self._im_h if i == self._hov else self._im_n)
            cx = (x0 + x1) / 2
            self.create_image(cx, y0 + 28, image=self._bd_on if on else self._bd_off)
            self.create_image(cx, y0 + 28, image=(self._g_on if on else self._g_off)[i])
            self.create_text(cx, y1 - 18, text=self._vals[i], font=(FONT, 11, "bold"), fill="white" if on else "#2E2478")


class FancyTabs(ctk.CTkFrame):
    """Pengganti CTkTabview: bilah tab kapsul gradien + isi tab. Pakai .add(nama) untuk mengambil frame isi tab."""

    def __init__(self, parent, names, icons=None):
        super().__init__(parent, fg_color=WHITE, corner_radius=22, border_width=1, border_color=BORDER)
        self.frames = {}
        self.bar = None
        if len(names) > 1:
            self.bar = PillTabs(self, names, width=min(len(names) * 250, 780), height=56, command=self.select, bg=WHITE, icons=icons, size=12)
            self.bar.pack(anchor="w", padx=18, pady=(16, 8))
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=14, pady=(6, 12))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        for n in names:
            f = ctk.CTkFrame(body, fg_color="transparent")
            f.grid(row=0, column=0, sticky="nsew")
            self.frames[n] = f
        self.select(names[0])

    def add(self, name):
        return self.frames[name]

    def select(self, name):
        if self.bar is not None:
            self.bar.set(name)
        Dropdown.close_active()
        self.frames[name].tkraise()


def entry(parent, placeholder="", width=200, **kw):
    e = ctk.CTkEntry(parent, placeholder_text=placeholder, width=width, height=46, corner_radius=23, border_width=2, border_color=FIELD_BD,
                     fg_color=FIELD_BG, text_color=TEXT, placeholder_text_color="#9B96C2", font=font(13), **kw)
    e.bind("<FocusIn>", lambda _e: e.configure(border_color=VIOLET), add="+")
    e.bind("<FocusOut>", lambda _e: e.configure(border_color=FIELD_BD), add="+")
    return e


class SearchBox(ctk.CTkFrame):
    """Kolom pencarian pil dengan tombol bulat gradien berikon kaca pembesar."""

    def __init__(self, parent, placeholder="Cari...", width=320):
        super().__init__(parent, width=width, height=48, corner_radius=24, fg_color=FIELD_BG, border_width=2, border_color=FIELD_BD)
        self.pack_propagate(False)
        self._img = ctk_img(_search_icon(30), (30, 30))
        self.entry = ctk.CTkEntry(self, placeholder_text=placeholder, border_width=0, fg_color="transparent", height=40, text_color=TEXT,
                                  placeholder_text_color="#9B96C2", font=font(13))
        self.entry.pack(side="left", fill="x", expand=True, padx=(16, 4))
        btn = ctk.CTkLabel(self, text="", image=self._img, width=30, height=30)
        btn.pack(side="right", padx=(0, 9))   # konsentris dengan ujung kapsul (radius 24 = 9 + 15)
        btn.bind("<Button-1>", lambda _e: self.entry.focus_set())
        self.entry.bind("<FocusIn>", lambda _e: self.configure(border_color=VIOLET), add="+")
        self.entry.bind("<FocusOut>", lambda _e: self.configure(border_color=FIELD_BD), add="+")

    def get(self):
        return self.entry.get()

    def insert(self, *a):
        return self.entry.insert(*a)

    def delete(self, *a):
        return self.entry.delete(*a)

    def bind(self, sequence=None, command=None, add=True):
        return self.entry.bind(sequence, command, add)

    def focus_set(self):
        self.entry.focus_set()


def _rrect(cv, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, splinesteps=12, **kw)


def _foreign_foreground():
    """True bila jendela aktif saat ini milik proses lain (mis. File Explorer). Hanya Windows; selain itu selalu False."""
    try:
        import sys
        if sys.platform != "win32":
            return False
        import ctypes
        u = ctypes.windll.user32
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return False
        pid = ctypes.c_ulong(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return pid.value != os.getpid()
    except Exception:  # noqa: BLE001
        return False


class Dropdown(ctk.CTkFrame):
    """Dropdown pil: ikon chevron dalam lingkaran gradien + daftar pilihan melayang membulat.
    API kompatibel dengan CTkComboBox: get(), set(), configure(values=..., state=..., command=...)."""
    _active = None
    _hooked = False
    ITEM_H = 40
    MAX_VIS = 8

    def __init__(self, master, values, width=170, command=None, caption=None, icon=None, state="readonly", **kw):
        super().__init__(master, fg_color="transparent", width=width, height=48 + (26 if caption else 0))
        self.pack_propagate(False)
        self._values = [str(v) for v in values] or [""]
        self._value = self._values[0]
        self._cmd, self._state, self._pop, self._hover = command, state, None, False
        if caption:
            ctk.CTkLabel(self, text=f"{icon or '▾'}  {caption}", font=font(12, "bold"), text_color=VIOLET, anchor="w",
                         height=22).pack(anchor="w", padx=10, pady=(0, 2))
        self._pill = ctk.CTkFrame(self, height=48, corner_radius=24, fg_color=FIELD_BG, border_width=2, border_color=FIELD_BD)
        self._pill.pack(fill="x")
        self._pill.pack_propagate(False)
        self._img_dn = ctk_img(_chev_img(False), (26, 26))
        self._img_up = ctk_img(_chev_img(True), (26, 26))
        self._img_off = ctk_img(_chev_img(False, 26, True), (26, 26))
        self._chip = ctk.CTkLabel(self._pill, text="", image=self._img_dn, width=28, height=28)
        self._chip.pack(side="right", padx=(2, 10))
        self._txt = ctk.CTkLabel(self._pill, text=self._value, anchor="w", font=font(13, "bold"), text_color=TEXT)
        self._txt.pack(side="left", fill="x", expand=True, padx=(16, 2))
        for w in (self, self._pill, self._txt, self._chip):
            w.bind("<Button-1>", self._toggle)
        for w in (self._pill, self._txt, self._chip):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
        self._apply_state()

    # ------------------------------------------------------------ API
    def get(self):
        return self._value

    def set(self, v):
        self._value = str(v)
        self._txt.configure(text=self._value)

    def cget(self, key):
        if key == "values":
            return list(self._values)
        if key == "state":
            return self._state
        return super().cget(key)

    def configure(self, require_redraw=False, **kw):
        if "values" in kw:
            self._values = [str(v) for v in kw.pop("values")] or [""]
        if "state" in kw:
            self._state = kw.pop("state")
            self._apply_state()
        if "command" in kw:
            self._cmd = kw.pop("command")
        for k in ("dropdown_font", "font", "button_color", "button_hover_color", "text_color", "border_color", "border_width", "corner_radius"):
            kw.pop(k, None)
        if kw:
            super().configure(require_redraw=require_redraw, **kw)

    def destroy(self):
        self._close()
        super().destroy()

    # ------------------------------------------------------------ tampilan
    def _apply_state(self):
        off = self._state == "disabled"
        try:
            self._pill.configure(fg_color="#EFEAFB" if off else FIELD_BG)
            self._txt.configure(text_color=_DIS_TXT if off else TEXT)
            self._chip.configure(image=self._img_off if off else (self._img_up if self._pop is not None else self._img_dn))
            self._paint()
            for w in (self._pill, self._txt, self._chip):
                for attr in ("_canvas", "_label"):
                    o = getattr(w, attr, None)
                    if o is not None:
                        o.configure(cursor="arrow" if off else "hand2")
        except Exception:  # noqa: BLE001
            pass

    def _paint(self):
        try:
            if self._state == "disabled":
                bd = "#E4DCFB"
            elif self._pop is not None:
                bd = VIOLET
            elif self._hover:
                bd = "#A78BFA"
            else:
                bd = FIELD_BD
            self._pill.configure(border_color=bd)
        except Exception:  # noqa: BLE001
            pass

    def _on_enter(self, _e=None):
        self._hover = True
        self._paint()

    def _on_leave(self, _e=None):
        self.after(40, self._leave_check)

    def _leave_check(self):
        try:
            x, y = self.winfo_pointerxy()
            w = self.winfo_containing(x, y)
            p = str(self._pill)
            self._hover = w is not None and (str(w) == p or str(w).startswith(p + "."))
        except Exception:  # noqa: BLE001
            self._hover = False
        self._paint()

    # ------------------------------------------------------------ popup
    @classmethod
    def _hook(cls, widget):
        if not cls._hooked:
            cls._hooked = True
            tk.Misc.bind_all(widget, "<ButtonPress>", cls._global_click, add="+")
            tk.Misc.bind_all(widget, "<MouseWheel>", cls._global_click, add="+")   # menggulir halaman -> popup ditutup

    @classmethod
    def close_active(cls):
        a = cls._active
        if a is not None:
            a._close()

    def _pill_visible(self):
        """True bila kolom dropdown benar-benar terlihat (tidak tertutup halaman lain yang di-tkraise)."""
        if not self._pill.winfo_viewable():
            return False
        x = self._pill.winfo_rootx() + self._pill.winfo_width() // 2
        y = self._pill.winfo_rooty() + self._pill.winfo_height() // 2
        w = self.winfo_containing(x, y)
        if w is None:
            return False
        w, p = str(w), str(self._pill)
        return w == p or w.startswith(p + ".")

    @classmethod
    def _root_changed(cls, e):
        a = cls._active
        if a is None:
            return
        try:
            if e.widget is not a.winfo_toplevel():
                return
        except Exception:  # noqa: BLE001
            return
        a._close()

    @classmethod
    def _global_click(cls, e):
        a = cls._active
        if a is None:
            return
        try:
            w, p, s = str(e.widget), str(a._pop), str(a._pill)
        except Exception:  # noqa: BLE001
            return
        for base in (p, s):
            if w == base or w.startswith(base + "."):
                return
        a._close()

    def _watch(self):
        """Selama popup terbuka: tutup bila kolom/jendela bergeser, jendela di-minimize, atau aplikasi lain menjadi jendela aktif.
        Ada masa tenggang setelah dibuka dan toleransi posisi, sehingga popup tidak pernah menutup sendiri sesaat setelah diklik."""
        import time as _t
        self._watch_job = None
        if self._pop is None:
            return
        bad = False
        try:
            age = _t.time() - self._t_open
            root = self.winfo_toplevel()
            cur = (self._pill.winfo_rootx(), self._pill.winfo_rooty(), root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height())
            if self._base is None and age > 0.3:
                self._base = cur            # posisi acuan diambil setelah tata letak selesai menetap
            elif self._base is not None:
                moved = any(abs(x - y) > 3 for x, y in zip(cur, self._base))
                hidden = root.state() == "iconic" or not self._pill.winfo_viewable()
                self._nofocus = self._nofocus + 1 if _foreign_foreground() else 0
                bad = moved or hidden or self._nofocus >= 2
        except Exception:  # noqa: BLE001
            bad = False                     # bila ragu, biarkan terbuka
        if bad:
            self._close()
        else:
            self._watch_job = self.after(100, self._watch)

    def _toggle(self, _e=None):
        import time as _t
        if self._state == "disabled":
            return
        if _t.time() - getattr(self, "_t_toggle", 0) < 0.3:   # satu klik tak boleh memicu dua kali
            return
        self._t_toggle = _t.time()
        if self._pop is not None:
            self._close()
        else:
            self._open()

    @staticmethod
    def _ell(s, maxw, f):
        if f.measure(s) <= maxw:
            return s
        while s and f.measure(s + "…") > maxw:
            s = s[:-1]
        return s + "…"

    def _open(self):
        vals = self._values
        if not any(vals):
            return
        if Dropdown._active is not None and Dropdown._active is not self:
            Dropdown._active._close()
        Dropdown._hook(self)
        IH = self.ITEM_H
        n = len(vals)
        fb = tkfont.Font(family=FONT, size=11, weight="bold")
        PAD, GAP = 10, 6
        px, py, ph = self._pill.winfo_rootx(), self._pill.winfo_rooty(), self._pill.winfo_height()
        W = int(self._pill.winfo_width())              # panel selebar kolom dropdown, rata kiri-kanan dengannya
        try:   # batas bawah diukur di ruang koordinat yang sama dengan posisi kolom (winfo_screen* bisa lebih kecil di layar ber-skala DPI)
            rt = self.winfo_toplevel()
            win_bottom = rt.winfo_rooty() + rt.winfo_height()
        except Exception:  # noqa: BLE001
            win_bottom = 0
        limit = max(win_bottom - 6, self.winfo_screenheight() - 56)
        fit_below = (limit - (py + ph + GAP) - 2 * PAD) // IH
        fit_above = (py - GAP - 8 - 2 * PAD) // IH
        vis = min(n, self.MAX_VIS)
        below = fit_below >= min(vis, 3) or fit_below >= fit_above   # utamakan di bawah; baris dikurangi (bisa digulir) bila layar sempit
        vis = max(1, min(vis, fit_below if below else fit_above))
        scroll = n > vis
        iw, ih = W - 2 * PAD, vis * IH
        H = ih + 2 * PAD

        top = tk.Toplevel(self.winfo_toplevel())
        top.withdraw()
        top.overrideredirect(True)
        key = "#F3EEFF"   # warna transparan senada agar tepi membulat tidak berbingkai gelap
        try:
            top.attributes("-transparentcolor", key)
            bgc = key
        except tk.TclError:
            bgc = WHITE
        top.configure(bg=bgc)
        try:
            top.transient(self.winfo_toplevel())   # hanya di atas jendela aplikasi ini, bukan di atas aplikasi lain
        except tk.TclError:
            pass
        outer = tk.Canvas(top, width=W, height=H, bg=bgc, highlightthickness=0, bd=0)
        outer.pack()
        self._bg_img = ImageTk.PhotoImage(_popup_bg(W, H))
        outer.create_image(0, 0, anchor="nw", image=self._bg_img)
        cv = tk.Canvas(outer, width=iw, height=ih, bg=WHITE, highlightthickness=0, bd=0, yscrollincrement=IH, scrollregion=(0, 0, iw, n * IH))
        outer.create_window(PAD, PAD, anchor="nw", window=cv)

        right = iw - (14 if scroll else 6)
        sel = vals.index(self._value) if self._value in vals else -1
        tids = []
        for i, v in enumerate(vals):
            y0 = i * IH
            if i == sel:
                _rrect(cv, 6, y0 + 3, right, y0 + IH - 3, 12, fill="#FFE3EF", outline="")
                cv.create_text(right - 14, y0 + IH / 2, text="✓", font=(FONT, 12, "bold"), fill=PINK_D)
            tids.append(cv.create_text(20, y0 + IH / 2, text=self._ell(v, iw - 70, fb), anchor="w",
                                       font=(FONT, 11, "bold") if i == sel else (FONT, 11), fill=PINK_D if i == sel else TEXT))
        st = {"hi": -1, "hl": None}

        def hover(i):
            i = i if 0 <= i < n else -1
            if i == st["hi"]:
                return
            if st["hl"] is not None:
                cv.delete(st["hl"])
                st["hl"] = None
            if st["hi"] >= 0:
                cv.itemconfigure(tids[st["hi"]], fill=PINK_D if st["hi"] == sel else TEXT)
            st["hi"] = i
            if i >= 0:
                y0 = i * IH
                st["hl"] = _rrect(cv, 6, y0 + 3, right, y0 + IH - 3, 12, fill="#F0E8FF", outline="")
                cv.tag_lower(st["hl"])
                cv.itemconfigure(tids[i], fill=VIOLET)

        def thumb():
            if not scroll:
                return
            cv.delete("thumb")
            total, topy = n * IH, cv.canvasy(0)
            th = max(30, ih * vis / n)
            ty = topy + (topy / max(total - ih, 1)) * (ih - th)
            _rrect(cv, iw - 9, ty + 2, iw - 4, ty + th - 2, 2.5, fill="#C9BCFA", outline="", tags="thumb")

        def to_index(e):
            return int(cv.canvasy(e.y) // IH)

        def pick(i):
            if 0 <= i < n:
                self._select(vals[i])

        def wheel(e):
            if scroll:
                up = getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0
                cv.yview_scroll(-1 if up else 1, "units")
                thumb()
                hover(-1)
            return "break"

        def keys(e):
            if e.keysym == "Escape":
                self._close()
            elif e.keysym in ("Down", "Up"):
                cur = st["hi"] if st["hi"] >= 0 else sel
                i = max(0, min(n - 1, cur + (1 if e.keysym == "Down" else -1)))
                first = round(cv.canvasy(0) / IH)
                if i < first:
                    cv.yview_moveto(i / n)
                elif i >= first + vis:
                    cv.yview_moveto((i - vis + 1) / n)
                thumb()
                hover(i)
            elif e.keysym in ("Return", "KP_Enter") and st["hi"] >= 0:
                pick(st["hi"])
            return "break"

        cv.bind("<Motion>", lambda e: hover(to_index(e)))
        cv.bind("<Leave>", lambda _e: hover(-1))
        cv.bind("<Button-1>", lambda e: pick(to_index(e)))
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            cv.bind(seq, wheel)
        cv.bind("<Key>", keys)
        if scroll and sel >= 0:
            cv.yview_moveto(max(0, min(sel - 2, n - vis)) / n)
        thumb()

        top.update_idletasks()
        y = py + ph + GAP if below else max(py - GAP - H, 0)   # tepat di bawah kolom (jarak kecil)
        x = px                                                 # sisi kiri panel tepat sejajar sisi kiri kolom (lebar sama, tak mungkin keluar layar)
        top.geometry(f"{W}x{H}+{x}+{y}")
        top.deiconify()
        top.lift()
        try:
            cv.focus_force()
        except tk.TclError:
            pass
        self._pop = top
        Dropdown._active = self
        import time as _t
        self._t_open, self._base, self._nofocus = _t.time(), None, 0
        self._watch_job = self.after(150, self._watch)
        self._chip.configure(image=self._img_up)
        self._paint()

    def _close(self):
        top, self._pop = getattr(self, "_pop", None), None
        job, self._watch_job = getattr(self, "_watch_job", None), None
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:  # noqa: BLE001
                pass
        if Dropdown._active is self:
            Dropdown._active = None
        if top is not None:
            try:
                top.destroy()
            except Exception:  # noqa: BLE001
                pass
        try:
            self._chip.configure(image=self._img_off if self._state == "disabled" else self._img_dn)
            self._paint()
        except Exception:  # noqa: BLE001
            pass

    def _select(self, v):
        self.set(v)
        self._close()
        if self._cmd:
            self._cmd(v)


def combo(parent, values, width=170, command=None, caption=None, icon=None, **kw):
    return Dropdown(parent, values, width, command, caption=caption, icon=icon, **kw)


def set_combo(cb, values, keep=True):
    """Perbarui daftar pilihan combobox; pertahankan pilihan lama bila masih ada."""
    cur = cb.get()
    values = list(values) or [""]
    cb.configure(values=values)
    cb.set(cur if keep and cur in values else values[0])


def stat_card(parent, icon, title, color):
    c = card(parent)
    base = _h2r(color)
    stops = ((0.0, tuple(int(v + (255 - v) * .38) for v in base)), (1.0, base))
    img = ctk_img(grad_image(58, 58, stops, radius=29, angle=45), (58, 58))
    chip = ctk.CTkLabel(c, text=icon, image=img, compound="center", width=58, height=58, text_color="white", font=font(24))
    chip._keep = img
    chip.pack(side="left", padx=(18, 14), pady=18)
    box = ctk.CTkFrame(c, fg_color="transparent")
    box.pack(side="left", fill="x", expand=True, padx=(0, 10))
    label(box, title, 12, color=MUTED).pack(anchor="w")
    val = label(box, "0", 26, "bold", NAVY)
    val.pack(anchor="w")
    return c, val


# ----------------------------------------------------------------------
# Tabel
# ----------------------------------------------------------------------
_styled = False


def style_tree():
    global _styled
    if _styled:
        return
    s = ttk.Style()
    s.theme_use("clam")
    s.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    s.configure("Treeview", background="white", fieldbackground="white", foreground=TEXT, rowheight=54, borderwidth=0,
                bordercolor="white", lightcolor="white", darkcolor="white", font=(FONT, 12))
    s.configure("Treeview.Heading", background="white", foreground="white", font=(FONT, 1), relief="flat", borderwidth=0,
                bordercolor="white", lightcolor="white", darkcolor="white", padding=0)
    s.map("Treeview", background=[("selected", PINK)], foreground=[("selected", "white")])
    s.map("Treeview.Heading", background=[("active", "white")])
    s.configure("Modern.Vertical.TScrollbar", background="#C9BCFA", troughcolor="#F3EFFF", bordercolor="#F3EFFF", lightcolor="#C9BCFA",
                darkcolor="#C9BCFA", arrowsize=11, gripcount=0, relief="flat", borderwidth=0)
    s.map("Modern.Vertical.TScrollbar", background=[("pressed", VIOLET_D), ("active", VIOLET)], lightcolor=[("pressed", VIOLET_D), ("active", VIOLET)],
          darkcolor=[("pressed", VIOLET_D), ("active", VIOLET)])
    s.layout("Modern.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
        ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    _styled = True


def _tags_of(tree, iid):
    t = tree.item(iid, "tags")
    return t.split() if isinstance(t, str) else list(t)


def _sort_key(s):
    t = str(s).strip()
    m = re.fullmatch(r"(?:Rp\s*)?(-?[\d.]+)(?:,(\d+))?(?:\s+[A-Za-z]+)?", t)
    if m:
        try:
            return (0, float(m.group(1).replace(".", "") + ("." + m.group(2) if m.group(2) else "")), "")
        except ValueError:
            pass
    return (1, 0.0, t.casefold())


def _sort_tree(tree, key):
    cur, asc = getattr(tree, "_sort_state", (None, False))
    asc = not asc if cur == key else True
    tree._sort_state = (key, asc)
    rows = sorted(((tree.set(i, key), i) for i in tree.get_children("")), key=lambda x: _sort_key(x[0]), reverse=not asc)
    for idx, (_v, iid) in enumerate(rows):
        tree.move(iid, "", idx)
        tg = [t for t in _tags_of(tree, iid) if t not in ("odd", "hover")]
        if idx % 2:
            tg.append("odd")
        tree.item(iid, tags=tg)
    tree._hov = None
    getattr(tree, "_hdr", None) and tree._hdr.redraw()


def _hover_row(tree, e):
    row = tree.identify_row(e.y) or None
    cur = getattr(tree, "_hov", None)
    if row == cur:
        return
    if cur and tree.exists(cur):
        tg = [t for t in _tags_of(tree, cur) if t != "hover"]
        if tree.index(cur) % 2:
            tg.append("odd")
        tree.item(cur, tags=tg)
    if row:
        tg = [t for t in _tags_of(tree, row) if t not in ("odd", "hover")] + ["hover"]
        tree.item(row, tags=tg)
    tree._hov = row


class TableHeader(tk.Canvas):
    """Header tabel kustom: kapsul gradien berkilau, teks tebal, efek hover, panah urutan. Klik untuk mengurutkan."""
    H = 48

    def __init__(self, parent, tree):
        super().__init__(parent, height=self.H, bg=WHITE, highlightthickness=0, bd=0, cursor="hand2")
        self.tree, self._gw, self._img, self._hov, self._cols = tree, 0, None, None, []
        self.bind("<Configure>", lambda _e: self.redraw())
        self.bind("<Motion>", self._move)
        self.bind("<Leave>", lambda _e: self._hover(None))
        self.bind("<Button-1>", self._click)
        tree.bind("<Configure>", lambda _e: self.after(30, self.redraw), add="+")

    def _col_at(self, x):
        for a, b, k in self._cols:
            if a <= x < b:
                return k
        return None

    def _hover(self, k):
        if k != self._hov:
            self._hov = k
            self.redraw()

    def _move(self, e):
        self._hover(self._col_at(e.x))

    def _click(self, e):
        k = self._col_at(e.x)
        if k:
            _sort_tree(self.tree, k)

    def redraw(self):
        try:
            w = self.winfo_width()
            if w < 20:
                return
            if w != self._gw or self._img is None:
                self._gw = w
                self._img = ImageTk.PhotoImage(_glossy(grad_image(w, self.H - 4, G_HEAD, radius=(self.H - 4) / 2, angle=0)))
            self.delete("all")
            self.create_image(0, 2, anchor="nw", image=self._img)
            self._cols, x = [], 0
            cur, asc = getattr(self.tree, "_sort_state", (None, False))
            for k, title in self.tree._titles.items():
                cw = int(self.tree.column(k, "width"))
                self._cols.append((x, x + cw, k))
                on = k == self._hov
                self.create_text(x + 22, self.H / 2, text=title, anchor="w", font=(FONT, 12, "bold"), fill="#BDEBFF" if on else "white")
                if k == cur:
                    self.create_text(x + cw - 20, self.H / 2, text="▲" if asc else "▼", font=(FONT, 9, "bold"), fill="#67E8F9")
                if x > 0:
                    self.create_line(x, 14, x, self.H - 14, fill="#8B5CF6", width=1)
                x += cw
        except tk.TclError:
            pass


def table(parent, cols, height=12):
    """cols: [(key, judul, lebar)] -> (frame, treeview). Judul kolom (header gradien) bisa diklik untuk mengurutkan."""
    style_tree()
    wrap = ctk.CTkFrame(parent, fg_color=WHITE, corner_radius=20, border_width=1, border_color=BORDER)
    body = ctk.CTkFrame(wrap, fg_color="transparent")
    body.pack(fill="both", expand=True, padx=(12, 8), pady=12)
    left = tk.Frame(body, bg=WHITE)
    tree = ttk.Treeview(left, columns=[c[0] for c in cols], show="headings", height=height, selectmode="browse")
    tree._titles = {c[0]: c[1] for c in cols}
    tree._hov = None
    for key, title, w in cols:
        tree.column(key, width=int(w * 1.2), minwidth=int(w * 0.75), anchor="w")
    hdr = TableHeader(left, tree)
    tree._hdr = hdr
    hdr.pack(fill="x", pady=(0, 4))
    tree.pack(fill="both", expand=True)
    left.pack(side="left", fill="both", expand=True)
    vs = ttk.Scrollbar(body, orient="vertical", command=tree.yview, style="Modern.Vertical.TScrollbar")
    tree.configure(yscrollcommand=vs.set)
    vs.pack(side="right", fill="y", pady=(TableHeader.H + 4, 0), padx=(4, 2))
    tree.tag_configure("odd", background="#FAF7FF")
    tree.tag_configure("hover", background="#F0E8FF")
    tree.tag_configure("bad", foreground=DANGER)
    tree.tag_configure("muted", foreground=MUTED)
    tree.bind("<Motion>", lambda e: _hover_row(tree, e), add="+")
    tree.bind("<Leave>", lambda e: _hover_row(tree, type("E", (), {"y": -5})()), add="+")
    return wrap, tree


def fill(tree, items):
    """items: [(iid, values, tags_tuple)]."""
    tree._hov = None
    tree._sort_state = (None, False)
    getattr(tree, "_hdr", None) and tree._hdr.redraw()
    tree.delete(*tree.get_children())
    for i, (iid, vals, tags) in enumerate(items):
        t = tuple(tags or ()) + (("odd",) if i % 2 else ())
        tree.insert("", "end", iid=str(iid), values=vals, tags=t)


def selected_id(tree):
    s = tree.selection()
    return int(s[0]) if s else None


def toast(widget, msg, kind="ok"):
    """Notifikasi kecil yang meluncur masuk dari kanan lalu menghilang dengan halus."""
    try:
        top = widget.winfo_toplevel()
        col = {"ok": OK, "err": DANGER, "warn": WARN}.get(kind, OK)
        ico = {"ok": "✓", "err": "✕", "warn": "!"}.get(kind, "✓")
        lbl = ctk.CTkLabel(top, text=f"  {ico}   {msg}  ", fg_color=col, text_color="white", corner_radius=14,
                           font=font(13, "bold"), height=44, wraplength=560)

        def put(dx):
            lbl.place(relx=0.99, rely=0.97, anchor="se", x=dx)
            lbl.lift()

        def slide_in(i=0, n=9):
            try:
                if not lbl.winfo_exists():
                    return
                e = 1 - (1 - i / n) ** 3
                put(int(120 * (1 - e)))
                if i < n:
                    lbl.after(14, slide_in, i + 1)
            except Exception:  # noqa: BLE001
                pass

        def slide_out(i=0, n=9):
            try:
                if not lbl.winfo_exists():
                    return
                e = (i / n) ** 2
                put(int(160 * e))
                if i < n:
                    lbl.after(14, slide_out, i + 1)
                else:
                    lbl.destroy()
            except Exception:  # noqa: BLE001
                pass
        slide_in()
        top.after(5000 if kind == "err" else 3000, slide_out)
    except Exception:  # noqa: BLE001
        pass


def count_up(lbl, target, steps=16, delay=20):
    """Animasi angka naik dari 0 ke nilai akhir (dipakai pada kartu statistik dashboard)."""
    try:
        target = int(target or 0)
        tok = lbl._cu = getattr(lbl, "_cu", 0) + 1
    except Exception:  # noqa: BLE001
        return

    def step(i=1):
        try:
            if getattr(lbl, "_cu", None) != tok or not lbl.winfo_exists():
                return
            e = 1 - (1 - i / steps) ** 3
            lbl.configure(text=f"{int(round(target * e)):,}".replace(",", "."))
            if i < steps:
                lbl.after(delay, step, i + 1)
        except Exception:  # noqa: BLE001
            pass
    step()


def fade_in(win, steps=8, delay=14):
    """Jendela popup muncul dengan efek memudar masuk (aman bila platform tidak mendukung)."""
    try:
        win.attributes("-alpha", 0.0)
    except Exception:  # noqa: BLE001
        return

    def step(i=1):
        try:
            if not win.winfo_exists():
                return
            win.attributes("-alpha", min(1.0, i / steps))
            if i < steps:
                win.after(delay, step, i + 1)
        except Exception:  # noqa: BLE001
            pass
    win.after(40, step)
    win.after(600, lambda: win.winfo_exists() and win.attributes("-alpha", 1.0))


def fit_window(win, w, h, root=None, min_w=420, min_h=280):
    """Ukuran popup dibatasi agar SELALU muat di layar (memperhitungkan skala DPI Windows), di tengah jendela utama,
    bisa diubah ukurannya, dan muncul dengan efek fade-in."""
    try:
        sc = ui_scale(win)
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        max_w = max(int((sw - 80) / sc), 360)
        max_h = max(int((sh - 150) / sc), 300)
        w, h = int(min(w, max_w)), int(min(h, max_h))
        root = root or win.master.winfo_toplevel()
        cx = root.winfo_rootx() + root.winfo_width() / 2
        cy = root.winfo_rooty() + root.winfo_height() / 2
        x = int(min(max(cx - w * sc / 2, 0), max(sw - w * sc - 10, 0)))
        y = int(min(max(cy - h * sc / 2, 0), max(sh - h * sc - 90, 0)))
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.minsize(min(min_w, w), min(min_h, h))
        win.resizable(True, True)
    except Exception:  # noqa: BLE001
        try:
            win.geometry(f"{int(w)}x{int(h)}")
        except Exception:  # noqa: BLE001
            pass
    fade_in(win)


def confirm(msg, title="Konfirmasi"):
    return messagebox.askyesno(title, msg, icon="warning")


def modal(parent, title, w, h):
    top = ctk.CTkToplevel(parent)
    top.title(title)
    top.configure(fg_color=BG)
    root = parent.winfo_toplevel()
    fit_window(top, w, h, root)
    top.transient(root)

    def grab():
        if top.winfo_exists():
            top.grab_set()
            top.focus_force()
    top.after(200, grab)
    return top


def ask_text(parent, title, prompt, initial=""):
    top = modal(parent, title, 400, 190)
    res = {"v": None}
    label(top, prompt, 13, "bold").pack(anchor="w", padx=22, pady=(22, 6))
    e = entry(top, width=356)
    e.pack(padx=22)
    e.insert(0, initial)
    e.after(250, e.focus_set)

    def ok():
        res["v"] = e.get().strip()
        top.destroy()
    row = ctk.CTkFrame(top, fg_color="transparent")
    row.pack(pady=18)
    button(row, "Simpan", ok, "teal", 110).pack(side="left", padx=6)
    button(row, "Batal", top.destroy, "ghost", 110).pack(side="left", padx=6)
    e.bind("<Return>", lambda _e: ok())
    parent.wait_window(top)
    return res["v"] or None


def run_async(widget, fn, cb):
    """Jalankan fn di thread; panggil cb(hasil, error) di thread utama."""
    box = {}

    def work():
        try:
            box["r"] = fn()
        except Exception as e:  # noqa: BLE001
            box["e"] = e
    t = threading.Thread(target=work, daemon=True)
    t.start()

    def poll():
        try:
            if t.is_alive():
                widget.after(150, poll)
            elif widget.winfo_exists():
                cb(box.get("r"), box.get("e"))
        except Exception:
            pass
    widget.after(150, poll)


class Page(ctk.CTkFrame):
    """Kelas dasar halaman: header judul + method refresh()."""

    def __init__(self, master, app, title="", subtitle=""):
        super().__init__(master, fg_color=BG, corner_radius=0)
        self.app = app
        if title:
            h = card(self)
            h.pack(fill="x", padx=26, pady=(18, 10))
            self._bar_img = ctk_img(grad_image(7, 46, G_BRAND, radius=3, angle=90), (7, 46))
            ctk.CTkLabel(h, image=self._bar_img, text="", width=7, height=46).pack(side="left", padx=(16, 0), pady=12)
            box = ctk.CTkFrame(h, fg_color="transparent")
            box.pack(side="left", padx=14, pady=10)
            label(box, title, 19, "bold", NAVY).pack(anchor="w")
            if subtitle:
                label(box, subtitle, 11, color=MUTED).pack(anchor="w")
            self.actions = ctk.CTkFrame(h, fg_color="transparent", width=1, height=1)
            self.actions.pack(side="right", padx=16)

    def refresh(self):
        pass

# ======================================================================
# BAGIAN: analisis
# ======================================================================
from collections import Counter
import customtkinter as ctk
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import FancyBboxPatch

PALETTE = ["#FF3D8B", "#B44DFF", "#2F7BFF", "#19C3FF", "#5B5CFF", "#FF7A59", "#14D6A0", "#FF9AD5"]
TRACK = "#ECEEFA"


class _RBar(FancyBboxPatch):
    """Batang dengan ujung membulat penuh (kapsul). Jari-jari dihitung ulang saat digambar
    sehingga tetap bulat sempurna berapa pun ukuran jendela/grafik."""

    def __init__(self, x, y, w, h, **kw):
        super().__init__((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.001", mutation_aspect=1.0, **kw)
        self._wh = (w, h)

    def draw(self, renderer):
        try:
            ax = self.axes
            bb = ax.get_window_extent(renderer)
            (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
            a = (abs(y1 - y0) / max(bb.height, 1)) / (abs(x1 - x0) / max(bb.width, 1))
            w, h = self._wh
            self.set_mutation_aspect(a)
            self.set_boxstyle("round", pad=0, rounding_size=max(min(w / 2, h / (2 * a)), 1e-9))
        except Exception:  # noqa: BLE001
            pass
        super().draw(renderer)


def _smooth(xs, ys, n=180):
    """Interpolasi kubik monoton (tanpa overshoot) agar garis tampak mulus, bukan patah-patah."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    if len(xs) < 3:
        return xs, ys
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        m[i] = 0.0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i])
    t = np.linspace(xs[0], xs[-1], n)
    k = np.clip(np.searchsorted(xs, t, side="right") - 1, 0, len(xs) - 2)
    u = (t - xs[k]) / h[k]
    y = ((2 * u ** 3 - 3 * u ** 2 + 1) * ys[k] + (u ** 3 - 2 * u ** 2 + u) * h[k] * m[k]
         + (-2 * u ** 3 + 3 * u ** 2) * ys[k + 1] + (u ** 3 - u ** 2) * h[k] * m[k + 1])
    return t, y


def _fig(w=5.0, h=3.2):
    f = Figure(figsize=(w, h), dpi=100, facecolor="white")
    return f, f.add_subplot(111)


def _style(ax, title, grid="y"):
    ax.set_title(title, fontsize=12, fontweight="bold", color=NAVY, loc="left", pad=14)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(BORDER)
    ax.tick_params(labelsize=9, colors=MUTED, length=0)
    ax.set_axisbelow(True)
    if grid in ("x", "y", "both"):
        ax.grid(axis=grid, alpha=0.6, linestyle=(0, (3, 4)), color="#DDE2F4", linewidth=0.8)


def _empty(ax, title=""):
    ax.set_title(title, fontsize=11, fontweight="bold", color=NAVY, loc="left")
    ax.text(0.5, 0.5, "Belum ada data", ha="center", va="center", color=MUTED, transform=ax.transAxes)
    ax.axis("off")


def _pie(title, labels, vals, colors):
    f, ax = _fig()
    if not sum(vals):
        _empty(ax, title)
        return f
    ax.pie(vals, colors=colors, startangle=90, counterclock=False, autopct=lambda p: f"{p:.0f}%" if p >= 6 else "", pctdistance=0.8,
           wedgeprops=dict(width=0.38, edgecolor="white", linewidth=3, joinstyle="round"), textprops=dict(fontsize=10, color="white", fontweight="bold"))
    ax.text(0, 0.07, str(sum(vals)), ha="center", va="center", fontsize=24, fontweight="bold", color=NAVY)
    ax.text(0, -0.2, "UMKM", ha="center", va="center", fontsize=10, color=MUTED)
    # Legenda di BAWAH donut (bukan di kanan) supaya donut besar dan teksnya tidak terpotong pada kartu yang sempit.
    ncol = min(len(labels), 3)
    rows = -(-len(labels) // ncol)
    ax.legend([f"{l} ({v})" for l, v in zip(labels, vals)], loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=ncol, fontsize=10,
              frameon=False, labelcolor=TEXT, handlelength=1.0, handleheight=1.0, columnspacing=1.4)
    ax.set_title(title, fontsize=12, fontweight="bold", color=NAVY, loc="left", pad=10)
    f.subplots_adjust(left=0.04, right=0.96, top=0.88, bottom=0.07 + 0.075 * rows)
    return f


def _barh(title, names, vals, colors, fmt="{:.0f}"):
    f, ax = _fig()
    if not names or not any(vals):
        _empty(ax, title)
        return f
    mx = max(vals) or 1
    n, H = len(names), 0.58
    for i, v in enumerate(vals):
        ax.add_patch(_RBar(0, i - H / 2, mx * 1.14, H, fc=TRACK, ec="none", zorder=1))   # jalur latar membulat
        if v > 0:
            ax.add_patch(_RBar(0, i - H / 2, v, H, fc=colors[i], ec="none", zorder=2))   # batang kapsul
            ax.add_patch(_RBar(v * 0.05, i + H * 0.02, v * 0.90, H * 0.30, fc="white", ec="none", alpha=0.28, zorder=3))  # kilau
        ax.text(v + mx * 0.02, i, fmt.format(v), va="center", fontsize=9, fontweight="bold", color=TEXT, zorder=4)
    ax.set_yticks(range(n))
    ax.set_yticklabels(names)
    ax.set_xlim(0, mx * 1.2)
    ax.set_ylim(-0.6, n - 0.4)
    ax.xaxis.set_visible(False)
    _style(ax, title, "none")
    ax.spines["bottom"].set_visible(False)
    f.tight_layout()
    return f


def fig_kategori():
    r = db.q("SELECT k.nama,k.warna,COUNT(u.id) n FROM kategori k LEFT JOIN umkm u ON u.kategori_id=k.id GROUP BY k.id ORDER BY n,k.nama")
    return _barh("Jumlah UMKM per Kategori", [x["nama"] for x in r], [x["n"] for x in r], [x["warna"] for x in r])


def fig_persen_jenis():
    r = db.q("SELECT k.nama,k.warna,COUNT(u.id) n FROM kategori k JOIN umkm u ON u.kategori_id=k.id GROUP BY k.id ORDER BY n DESC")
    return _pie("Persentase UMKM per Jenis Usaha", [x["nama"] for x in r], [x["n"] for x in r], [x["warna"] for x in r])


def fig_status():
    r = {x["status"]: x["n"] for x in db.q("SELECT status,COUNT(*) n FROM umkm GROUP BY status")}
    return _pie("Status Usaha", ["Aktif", "Tidak Aktif"], [r.get("Aktif", 0), r.get("Tidak Aktif", 0)], ["#19D3B0", "#FF3D8B"])


def fig_skala():
    c = Counter(db.skala(x["omzet"]) for x in db.q("SELECT omzet FROM umkm"))
    return _pie("Perbandingan Skala Usaha", ["Mikro", "Kecil", "Menengah"], [c["Mikro"], c["Kecil"], c["Menengah"]], ["#2F7BFF", "#B44DFF", "#FF3D8B"])


def fig_wilayah():
    r = db.q("SELECT kc.nama,COUNT(u.id) n FROM kecamatan kc LEFT JOIN umkm u ON u.kecamatan_id=kc.id GROUP BY kc.id ORDER BY n,kc.nama")
    return _barh("Persebaran UMKM per Kecamatan", [x["nama"] for x in r], [x["n"] for x in r], [PALETTE[i % len(PALETTE)] for i in range(len(r))])


def fig_omzet():
    r = db.q("SELECT k.nama,k.warna,AVG(u.omzet)/1000000.0 v FROM kategori k JOIN umkm u ON u.kategori_id=k.id GROUP BY k.id ORDER BY v")
    return _barh("Rata-rata Omzet/Bulan per Kategori (juta Rp)", [x["nama"] for x in r], [x["v"] for x in r], [x["warna"] for x in r], "{:.1f}")


def fig_karyawan():
    r = db.q("SELECT k.nama,k.warna,AVG(u.jumlah_karyawan) v FROM kategori k JOIN umkm u ON u.kategori_id=k.id GROUP BY k.id ORDER BY v")
    return _barh("Rata-rata Karyawan per Kategori", [x["nama"] for x in r], [x["v"] for x in r], [x["warna"] for x in r], "{:.1f}")


def fig_growth():
    f, ax = _fig()
    r = db.q("SELECT tahun_berdiri t,COUNT(*) n FROM umkm WHERE tahun_berdiri IS NOT NULL GROUP BY t ORDER BY t")
    if not r:
        _empty(ax, "Perkembangan Jumlah UMKM")
        return f
    yrs, new, cum, tot = [x["t"] for x in r], [x["n"] for x in r], [], 0
    for n in new:
        tot += n
        cum.append(tot)
    top = max(max(cum), max(new))
    for i, (yr, n) in enumerate(zip(yrs, new)):
        ax.add_patch(_RBar(yr - 0.3, 0, 0.6, n, fc="#FF8AD0", ec="none", label="Baru per tahun" if i == 0 else None, zorder=2))
        ax.add_patch(_RBar(yr - 0.2, n * 0.10, 0.12, n * 0.80, fc="white", ec="none", alpha=0.30, zorder=3))
    sx, sy = _smooth(yrs, cum)
    ax.fill_between(sx, sy, color="#2F8BFF", alpha=0.12, zorder=1)
    ax.plot(sx, sy, color="#2F8BFF", lw=3, solid_capstyle="round", solid_joinstyle="round", label="Kumulatif", zorder=4)
    ax.plot(yrs, cum, ls="none", marker="o", ms=7, mfc="white", mec="#2F8BFF", mew=2.2, zorder=5)
    ax.set_xlim(yrs[0] - 0.9, yrs[-1] + 0.9)
    ax.set_ylim(0, top * 1.18)
    ax.annotate(str(cum[-1]), (yrs[-1], cum[-1]), textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8, color=NAVY)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=9))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(fontsize=8, frameon=False, loc="upper left")
    _style(ax, "Perkembangan Jumlah UMKM (berdasarkan tahun berdiri)")
    f.tight_layout()
    return f


def fig_persebaran():
    f, ax = _fig()
    r = db.q("SELECT u.latitude la,u.longitude lo,k.nama kn,k.warna w FROM umkm u LEFT JOIN kategori k ON k.id=u.kategori_id WHERE u.latitude IS NOT NULL AND u.longitude IS NOT NULL")
    if not r:
        _empty(ax, "Peta Persebaran UMKM")
        return f
    seen = {}
    for x in r:
        n = x["kn"] or "-"
        ax.scatter(x["lo"], x["la"], s=46, color=x["w"] or MUTED, edgecolor="white", lw=0.8, zorder=3, label=None if n in seen else n)
        seen[n] = 1
    ax.set_facecolor("#F3F7FC")
    ax.set_aspect("equal", adjustable="datalim")
    ax.legend(fontsize=6.5, frameon=False, loc="center left", bbox_to_anchor=(1, 0.5))
    _style(ax, "Peta Persebaran UMKM (koordinat)", "both")
    ax.set_xlabel("Longitude", fontsize=8, color=MUTED)
    ax.set_ylabel("Latitude", fontsize=8, color=MUTED)
    f.tight_layout()
    return f


class ChartCard(ctk.CTkFrame):
    """Kartu berisi grafik matplotlib; render() mengambil data terbaru dari database."""

    def __init__(self, master, fn, height=300):
        super().__init__(master, fg_color=WHITE, corner_radius=16, border_width=1, border_color=BORDER, height=height)
        self.pack_propagate(False)
        self.fn = fn

    def render(self):
        for w in self.winfo_children():
            w.destroy()
        try:
            cv = FigureCanvasTkAgg(self.fn(), master=self)
            cv.draw()
            cv.get_tk_widget().pack(fill="both", expand=True, padx=8, pady=8)
        except Exception as e:  # noqa: BLE001
            label(self, f"Gagal memuat grafik: {e}", 12, color=DANGER).pack(expand=True)


class AnalisisPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Analisis & Statistik", "Seluruh grafik diambil langsung dari database")
        button(self.actions, "⟳  Perbarui", self.refresh, "teal", 120).pack()
        sc = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        sc.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="a")
        self.vals = []
        for i, (ic, t, col) in enumerate((("👷", "Rata-rata Karyawan", "#8B5CF6"), ("💰", "Rata-rata Omzet/Bulan", "#19C3FF"),
                                           ("🏆", "Wilayah Terbanyak", "#FF4FB0"), ("📉", "Wilayah Tersedikit", "#2F8BFF"))):
            c, v = stat_card(sc, ic, t, col)
            v.configure(font=ctk.CTkFont(family=FONT, size=15, weight="bold"), wraplength=150, justify="left", anchor="w")
            v.pack_configure(fill="x")
            v.master.bind("<Configure>", lambda e, lb=v: lb.configure(wraplength=max(80, int(e.width / ui_scale(lb)) - 6)), add="+")
            c.grid(row=0, column=i, sticky="ew", padx=6, pady=6)
            self.vals.append(v)
        fns = [fig_kategori, fig_persen_jenis, fig_wilayah, fig_skala, fig_omzet, fig_karyawan, fig_growth, fig_status]
        self.charts = []
        for i, fn in enumerate(fns):
            c = ChartCard(sc, fn, 310)
            c.grid(row=1 + i // 2, column=(i % 2) * 2, columnspan=2, sticky="ew", padx=6, pady=6)
            self.charts.append(c)

    def refresh(self):
        s = db.q("SELECT AVG(jumlah_karyawan) k, AVG(omzet) o FROM umkm")[0]
        self.vals[0].configure(text=f"{(s['k'] or 0):.1f} orang")
        self.vals[1].configure(text=fmt_rp(s["o"]))
        w = db.q("SELECT kc.nama,COUNT(u.id) n FROM kecamatan kc LEFT JOIN umkm u ON u.kecamatan_id=kc.id GROUP BY kc.id ORDER BY n DESC,kc.nama")
        self.vals[2].configure(text=f"{w[0]['nama']} ({w[0]['n']})" if w else "-")
        self.vals[3].configure(text=f"{w[-1]['nama']} ({w[-1]['n']})" if w else "-")
        for c in self.charts:
            c.render()


# ======================================================================
# BAGIAN: login
# ======================================================================
import time
import customtkinter as ctk


import math
import random
import tkinter as tk
import numpy as np
from PIL import Image, ImageDraw, ImageTk

L_BG = (24, 30, 96)
# nama variabel lama dipertahankan; nilainya kini palet aurora: biru, pink, pink muda, cyan, ungu
C_ORANGE, C_PINK, C_GOLD = (46, 85, 255), (205, 80, 255), (215, 190, 255)
C_CYAN, C_VIOLET, C_WHITE = (127, 222, 255), (196, 151, 255), (255, 255, 255)
L_STOPS = []  # tidak dipakai lagi (latar kini mesh gradient)


def _rgb(c):
    return "#%02x%02x%02x" % tuple(int(v) for v in c)


def _mix(a, b, p):
    return _rgb([a[i] + (b[i] - a[i]) * p for i in range(3)])


_PAL = [(30, 215, 255), (60, 120, 255), (130, 70, 255), (195, 60, 255), (110, 140, 255)]


def _pal(sv):
    """Palet warna periodik: biru listrik - cyan - violet - magenta - jingga (skalar atau array posisi 0..1)."""
    xs = np.linspace(0, 1, len(_PAL) + 1)
    sv = np.mod(sv, 1.0)
    return np.stack([np.interp(sv, xs, [p[c] for p in _PAL] + [_PAL[0][c]]) for c in range(3)], axis=-1)


@lru_cache(maxsize=2)
def _gradient(w, h):
    """Latar navy-indigo dengan cahaya neon cyan & ungu serta cincin halus di tengah."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = xx / w, yy / h
    out = np.zeros((h, w, 3), np.float32) + np.array((21, 27, 74), np.float32)

    def glow(cx, cy, rx, ry, col, st):
        r2 = ((u - cx) / rx) ** 2 + ((v - cy) / ry) ** 2
        return (np.exp(-r2 * 2.0) * st)[..., None] * np.array(col, np.float32)

    out += glow(0.50, 0.50, 0.60, 0.70, (16, 18, 60), 1.0)      # tengah lebih terang
    out += glow(0.00, 0.00, 0.40, 0.42, (170, 20, 235), 1.00)   # ungu neon kiri-atas
    out += glow(1.00, 1.00, 0.40, 0.42, (170, 20, 235), 1.00)   # ungu neon kanan-bawah
    out += glow(0.00, 0.95, 0.34, 0.42, (0, 160, 255), 0.85)    # biru neon kiri-bawah
    out += glow(1.00, 0.05, 0.34, 0.42, (0, 160, 255), 0.85)    # biru neon kanan-atas
    out += np.random.default_rng(3).normal(0, 0.8, out.shape).astype(np.float32)
    return Image.fromarray(np.clip(out, 0, 255).astype("uint8"))


def _neon_text(text, px, color, glow):
    """Teks neon (isi cerah + pendar). Mengembalikan None bila font tidak ditemukan."""
    from PIL import ImageFilter, ImageFont
    for name in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            f = ImageFont.truetype(name, int(px))
            break
        except OSError:
            continue
    else:
        return None
    m = int(px * 0.7)
    x0, y0, x1, y1 = f.getbbox(text)
    size = (x1 - x0 + 2 * m, y1 - y0 + 2 * m)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).text((m - x0, m - y0), text, font=f, fill=255)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    for blur, gain in ((px * 0.22, 2.2), (px * 0.08, 1.4)):
        a = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(int(v * gain), 255))
        layer = Image.new("RGBA", size, glow + (255,))
        layer.putalpha(a)
        out.alpha_composite(layer)
    top = Image.new("RGBA", size, color + (255,))
    top.putalpha(mask)
    out.alpha_composite(top)
    return out


def _shine_frames(base, n=22):
    """Bingkai kilau yang menyapu tombol dari kiri ke kanan (terpotong mengikuti bentuk kapsul)."""
    w, h = base.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    ba = np.asarray(base.getchannel("A"), np.float32) / 255.0
    out = []
    for i in range(n):
        c = -0.15 * w + 1.3 * w * i / (n - 1)
        a_ = np.exp(-(((xx - yy * 0.6) - c) / (w * 0.06)) ** 2) * 110 * ba
        lay = np.zeros((h, w, 4), np.uint8)
        lay[..., :3] = 255
        lay[..., 3] = a_.clip(0, 255).astype(np.uint8)
        out.append(Image.alpha_composite(base.convert("RGBA"), Image.fromarray(lay, "RGBA")))
    return out


def _logo(size, stops=None):
    """Logo aplikasi: lencana bulat gradien ungu-pink-jingga, cincin orbit, pin peta putih dengan inti emas."""
    S = size * 4
    base = grad_image(S, S, stops or G_BRAND, radius=S / 2, angle=50, ss=1).copy()
    d = ImageDraw.Draw(base)
    d.ellipse([S * .10, S * .10, S * .90, S * .90], outline=(255, 255, 255, 80), width=max(int(S * .02), 2))
    cx, cy, r = S / 2, S * 0.43, S * 0.19
    d.ellipse([cx - S * .16, S * .73, cx + S * .16, S * .80], fill=(5, 10, 50, 120))
    d.polygon([(cx - r * 0.92, cy + r * 0.45), (cx + r * 0.92, cy + r * 0.45), (cx, S * 0.76)], fill=(255, 255, 255, 255))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
    d.ellipse([cx - r * 0.46, cy - r * 0.46, cx + r * 0.46, cy + r * 0.46], fill=(46, 230, 255, 255))
    d.ellipse([S * .70, S * .17, S * .79, S * .26], fill=(255, 255, 255, 235))
    d.ellipse([S * .21, S * .66, S * .26, S * .71], fill=(255, 255, 255, 170))
    return base.resize((size, size), Image.LANCZOS)


def _panel(w, h, r, fill, border, bw, fa=255, ba=255):
    """Panel membulat RGBA anti-alias (sudut transparan sungguhan). fa/ba = alpha isi/bingkai."""
    from PIL import ImageChops
    ss = 4
    outer = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(outer).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=r * ss, fill=255)
    inner = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(inner).rounded_rectangle([bw * ss, bw * ss, w * ss - 1 - bw * ss, h * ss - 1 - bw * ss], radius=max(r - bw, 1) * ss, fill=255)
    outer, inner = outer.resize((w, h), Image.LANCZOS), inner.resize((w, h), Image.LANCZOS)
    ring = ImageChops.subtract(outer, inner)
    lb = Image.new("RGBA", (w, h), tuple(border) + (255,))
    lb.putalpha(ring.point(lambda v: v * ba // 255))
    lf = Image.new("RGBA", (w, h), tuple(fill) + (255,))
    lf.putalpha(inner.point(lambda v: v * fa // 255))
    return Image.alpha_composite(lb, lf)


def _circle_img(d, col):
    ss = 4
    m = Image.new("L", (d * ss, d * ss), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d * ss - 1, d * ss - 1], fill=255)
    im = Image.new("RGBA", (d * ss, d * ss), tuple(col) + (255,))
    im.putalpha(m)
    return im.resize((d, d), Image.LANCZOS)


def _login_card(w, h, r, m=26):
    """Kartu login kaca gelap: isi semi-transparan, bingkai gradien pink-ungu-biru, dan cahaya lembut di sekelilingnya."""
    from PIL import ImageFilter
    stops = _st("#22D3FF", "#2E6BFF", "#8B3DFF", "#C43CFF")
    ring = _panel(w, h, r, (255, 255, 255), (255, 255, 255), 3, fa=0, ba=255).getchannel("A")
    edge = grad_image(w, h, stops, radius=r, angle=50).copy()
    edge.putalpha(ring)
    glow = Image.new("RGBA", (w + 2 * m, h + 2 * m), (80, 110, 255, 0))
    glow.paste(edge, (m, m), edge)
    glow = glow.filter(ImageFilter.GaussianBlur(m * 0.55))
    glow.putalpha(glow.getchannel("A").point(lambda a: a * 6 // 10))
    body = _panel(w, h, r, (24, 28, 90), (24, 28, 90), 0, fa=210, ba=0)
    card = Image.alpha_composite(body, edge)
    glow.alpha_composite(card, (m, m))
    return glow


def _logo_ring(d, stops=None):
    ss = 4
    S = d * ss
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse([0, 0, S - 1, S - 1], fill=(255, 255, 255, 255))
    t = int(S * 0.045)
    dr.ellipse([t, t, S - 1 - t, S - 1 - t], fill=(8, 10, 50, 255))
    im = im.resize((d, d), Image.LANCZOS)
    lg = _logo(int(d * 0.64), stops)
    im.alpha_composite(lg, ((d - lg.width) // 2, (d - lg.height) // 2))
    return im


def _logo_stops(p):
    """Gradien logo yang berputar mengikuti palet (p = 0..1)."""
    return _st(*[tuple(int(c) for c in _pal(p + i / 4.0)) for i in range(4)])


@lru_cache(maxsize=4)
def _logo_frames(size, n=24):
    return [_logo(size, _logo_stops(k / n)) for k in range(n)]


@lru_cache(maxsize=4)
def _ring_frames(d, n=24):
    return [_logo_ring(d, _logo_stops(k / n)) for k in range(n)]


class LoginFrame(ctk.CTkFrame):
    FEATURES = (("📍", "Peta Interaktif", "Persebaran UMKM Kota Pematangsiantar", (34, 211, 255)),
                ("📊", "Analisis Real-time", "Statistik & grafik langsung dari database", (95, 130, 255)),
                ("📄", "Laporan Profesional", "PDF, Excel & CSV siap cetak", (191, 149, 255)))
    FIELD = (17, 21, 70)

    def __init__(self, master, on_success, notice=""):
        super().__init__(master, fg_color=_rgb(L_BG), corner_radius=0)
        self.on_success, self.fail, self.locked_until = on_success, 0, 0
        self.W = self.H = self.t = 0
        self.lx = self.ly = 0
        self.running, self.showing = True, False
        self._job = self._rs = None
        self.huds, self.p_lines, self.p_dots = [], [], []
        self.caps, self.comets, self.diamonds, self.arcs, self.stars = [], [], [], [], []
        self.sparks, self.cross = [], []
        self.off_card, self.off_feat = 120, [-120, -120, -120]
        self._keep, self._fld = [], {}
        self._msg_text, self._msg_col = notice, "#FDE68A" if notice else "#BFD0FF"
        self._msg_id = self._btn_item = None
        self._btn_frames, self._btn_hov, self._deco_top = [], False, None
        self._flow = self._bgimg = self._logo_item = self._ring_item = self._ring_c = None
        self._bg_wh, self._every, self._lframes, self._rframes, self.halo, self.rarcs = (1, 1), 1, [], [], [], []
        self.cv = tk.Canvas(self, highlightthickness=0, bd=0, bg=_rgb(L_BG))
        self.cv.place(x=0, y=0, relwidth=1, relheight=1)

        fcol = _rgb(self.FIELD)
        self.user = ctk.CTkEntry(self.cv, placeholder_text="Username", border_width=0, corner_radius=0, fg_color=fcol,
                                 text_color="#FFFFFF", placeholder_text_color="#8FA2E0", font=font(15), bg_color=fcol)
        self.pw = ctk.CTkEntry(self.cv, placeholder_text="Password", border_width=0, corner_radius=0, fg_color=fcol,
                               text_color="#FFFFFF", placeholder_text_color="#8FA2E0", font=font(15), show="•", bg_color=fcol)
        for key, w in (("user", self.user), ("pw", self.pw)):
            w.bind("<Return>", lambda _e: self.login())
            w.bind("<FocusIn>", lambda _e, k=key: self._focus(k, True), add="+")
            w.bind("<FocusOut>", lambda _e, k=key: self._focus(k, False), add="+")

        self.cv.bind("<Configure>", self._resize)
        self.after(300, self.user.focus_set)
        self._intro_i = 0
        self.after(60, self._intro)
        self._job = self.after(40, self._tick)

    # ------------------------------------------------------------ interaksi
    def _focus(self, key, on):
        f = self._fld.get(key)
        if f:
            try:
                self.cv.itemconfigure(f[0], image=f[2] if on else f[1])
            except Exception:  # noqa: BLE001
                pass

    def _toggle(self):
        self.showing = not self.showing
        self.pw.configure(show="" if self.showing else "•")

    def _btn_hover(self, on):
        self._btn_hov = on
        if self._btn_item is not None:
            self.cv.itemconfigure(self._btn_item, image=self._btn_imgs[1 if on else 0])
        self.cv.configure(cursor="hand2" if on else "")

    def _set_card_off(self, v):
        d = v - self.off_card
        self.off_card = v
        self.cv.move("loginbg", d, 0)

    def _set_feat_off(self, i, v):
        d = v - self.off_feat[i]
        self.off_feat[i] = v
        self.cv.move(f"feat{i}", d, 0)

    # ------------------------------------------------------------ latar & animasi
    def _resize(self, e):
        if abs(e.width - self.W) < 2 and abs(e.height - self.H) < 2:
            return
        self.W, self.H = e.width, e.height
        if self._rs:
            try:
                self.after_cancel(self._rs)
            except Exception:  # noqa: BLE001
                pass
        self._rs = self.after(150, self._layout)

    def _layout(self):
        self._rs = None
        W, H = self.W, self.H
        if not self.running or W < 100 or H < 100:
            return
        cv = self.cv
        cv.delete("all")
        self._keep, self._fld = [], {}
        self._bgimg = ImageTk.PhotoImage(_gradient(W, H))
        cv.create_image(0, 0, image=self._bgimg, anchor="nw")
        self.caps, self.comets, self.diamonds, self.stars, self.sparks, self.cross = [], [], [], [], [], []
        self._make_deco()

        # kolom kiri: logo, judul, kartu fitur
        sf = min(max(H / 700.0, 0.9), 1.25)
        self.lx, self.ly = int(W * 0.27), int(H * 0.15)
        self.huds = []
        self._lframes = [ImageTk.PhotoImage(im) for im in _logo_frames(int(120 * sf))]
        self._logo_item = cv.create_image(self.lx, self.ly, image=self._lframes[0])
        self._make_hud(self.lx, self.ly, 93 * sf)
        cx = self.lx
        self._neon(cx, H * .32, "SIP-UMKM", int(40 * sf), C_CYAN, (0, 170, 255))
        cv.create_text(cx, H * .385, text="Sistem Informasi Pemetaan UMKM", font=(FONT, int(13 * sf)), fill=_rgb(C_CYAN))
        cv.create_text(cx, H * .425, text="KOTA PEMATANGSIANTAR", font=(FONT, int(12 * sf), "bold"), fill=_rgb(C_GOLD))
        cv.create_text(cx, H * .465, text="Pendataan • Pemetaan • Analisis • Pelaporan", font=(FONT, int(10 * sf)), fill="#B3C2FF")
        cv.create_text(W / 2, H - 18, text="© 2026 SIP-UMKM  •  Kota Pematangsiantar", font=(FONT, 9), fill="#8FA2E0")

        fw, fh = int(440 * sf), int(82 * sf)
        sp = max(fh * 1.2, 92)
        for i, (ic, t1, t2, col) in enumerate(self.FEATURES):
            fx, fy = W * 0.27 + self.off_feat[i], H * .555 + i * sp
            tag = f"feat{i}"
            pn = ImageTk.PhotoImage(_panel(fw, fh, int(26 * sf), (255, 255, 255), (255, 255, 255), 1, fa=30, ba=70))
            dcir = int(50 * sf)
            ci = ImageTk.PhotoImage(_circle_img(dcir, col))
            self._keep += [pn, ci]
            left = fx - fw / 2
            cv.create_image(fx, fy, image=pn, tags=(tag,))
            cv.create_image(left + 18 * sf + dcir / 2, fy, image=ci, tags=(tag,))
            cv.create_text(left + 18 * sf + dcir / 2, fy, text=ic, font=("Segoe UI Emoji", int(16 * sf)), fill="#0C0A2B", tags=(tag,))
            tx = left + 18 * sf + dcir + 14 * sf
            cv.create_text(tx, fy - 13 * sf, text=t1, anchor="w", font=(FONT, int(14 * sf), "bold"), fill="white", tags=(tag,))
            cv.create_text(tx, fy + 13 * sf, text=t2, anchor="w", font=(FONT, int(10 * sf)), fill="#BFD0FF", tags=(tag,))

        # kartu login (kanan) - semua isi digambar di kanvas di atas panel gradien kaca
        ch = int(min(max(H * 0.80, 500), 680))
        cw = int(min(ch * 0.84, W * 0.33))
        s = ch / 640.0
        ccx, ccy = min(W * 0.75, W - cw / 2 - 28), H * 0.5
        top = ccy - ch / 2
        T = ("loginbg",)
        self._card_photo = ImageTk.PhotoImage(_login_card(cw, ch, int(46 * s)))
        self._keep.append(self._card_photo)
        ox = ccx + self.off_card
        cv.create_image(ox, ccy, image=self._card_photo, tags=T)
        d = int(ch * 0.19)
        self._rframes = [ImageTk.PhotoImage(im) for im in _ring_frames(d)]
        ry = top + ch * 0.165
        self._ring_item = cv.create_image(ox, ry, image=self._rframes[0], tags=T)
        self._make_hud(ox, ry, d * 0.78, card=True, tags=T)
        self._neon(ox, top + ch * 0.355, "Selamat Datang", int(27 * s), C_VIOLET, (135, 50, 255), T)
        cv.create_text(ox, top + ch * 0.412, text="Masuk untuk melanjutkan ke SIP-UMKM", font=(FONT, int(12 * s) + 1), fill="#BFD0FF", tags=T)

        pw_w, pw_h = int(cw * 0.80), int(54 * s)
        for key, icon, ent, yf, eye in (("user", "👤", self.user, 0.505, False), ("pw", "🔒", self.pw, 0.605, True)):
            y = top + ch * yf
            # diam: kolom polos tanpa garis tepi; diklik: bingkai teal-mint 3px muncul
            n_img = ImageTk.PhotoImage(_panel(pw_w, pw_h, pw_h // 2, self.FIELD, (58, 72, 160), 1))
            f_img = ImageTk.PhotoImage(_panel(pw_w, pw_h, pw_h // 2, self.FIELD, (127, 222, 255), 3))
            self._keep += [n_img, f_img]
            bg = cv.create_image(ox, y, image=n_img, tags=T)
            left = ox - pw_w / 2
            cv.create_text(left + 30 * s, y, text=icon, font=("Segoe UI Emoji", int(14 * s)), fill="#6FE3FF", tags=T)
            ew = int(pw_w - 62 * s - (58 * s if eye else 26 * s))
            sc_ = ui_scale(self)
            ent.configure(width=max(int(ew / sc_), 20), height=max(int((pw_h - 14) / sc_), 20), font=font(max(13, int(14 * s))))
            cv.create_window(left + 58 * s, y, window=ent, anchor="w", tags=T)
            if eye:
                cv.create_text(left + pw_w - 32 * s, y, text="👁", font=("Segoe UI Emoji", int(14 * s)), fill="#6FE3FF", tags=T + ("eye",))
            self._fld[key] = (bg, n_img, f_img)
        cv.tag_bind("eye", "<Button-1>", lambda _e: self._toggle())
        cv.tag_bind("eye", "<Enter>", lambda _e: cv.configure(cursor="hand2"))
        cv.tag_bind("eye", "<Leave>", lambda _e: cv.configure(cursor=""))

        self._msg_id = cv.create_text(ox, top + ch * 0.705, text=self._msg_text, font=(FONT, int(11 * s) + 1), fill=self._msg_col,
                                      width=pw_w, justify="center", tags=T)
        bh = int(54 * s)
        base = _st("#16C8FF", "#2E6BFF", "#7A3CFF", "#B93CFF")
        base_pil = grad_image(pw_w, bh, base, radius=bh / 2, angle=0)
        self._btn_imgs = (ImageTk.PhotoImage(base_pil),
                          ImageTk.PhotoImage(grad_image(pw_w, bh, _adj(base, .18), radius=bh / 2, angle=0)))
        self._btn_frames = [ImageTk.PhotoImage(fr) for fr in _shine_frames(base_pil)]
        self._btn_hov = False
        self._keep += list(self._btn_imgs) + self._btn_frames
        by = top + ch * 0.79
        self._btn_item = cv.create_image(ox, by, image=self._btn_imgs[0], tags=T + ("btn",))
        cv.create_text(ox, by, text="Masuk  →", font=(FONT, int(15 * s) + 1, "bold"), fill="white", tags=T + ("btn",))
        cv.tag_bind("btn", "<Enter>", lambda _e: self._btn_hover(True))
        cv.tag_bind("btn", "<Leave>", lambda _e: self._btn_hover(False))
        cv.tag_bind("btn", "<Button-1>", lambda _e: self.login())
        cv.create_text(ox, top + ch * 0.91, text="Akun demo:  admin / admin123   •   petugas / petugas123", font=(FONT, int(10 * s)),
                       fill="#BFD0FF", tags=T)

    # ------------------------------------------------------------ dekorasi animasi
    def _neon(self, x, y, text, size, color, glow, tags=()):
        img = _neon_text(text, size * self.winfo_fpixels("1i") / 72.0, color, glow)
        if img is None:
            self.cv.create_text(x, y, text=text, font=(FONT, size, "bold"), fill=_rgb(color), tags=tags)
            return
        photo = ImageTk.PhotoImage(img)
        self._keep.append(photo)
        self.cv.create_image(x, y, image=photo, tags=tags)

    def _make_deco(self):
        """Particle network: titik-titik bergerak sendiri, tersambung garis hanya saat berdekatan."""
        cv, W, H = self.cv, self.W, self.H
        rnd = random.Random()
        self.bg_px = np.asarray(_gradient(W, H), np.float32)
        n = max(35, min(int(W * H / 15000), 85))
        self.p_pos = np.array([(rnd.uniform(0, W), rnd.uniform(0, H)) for _ in range(n)])
        self.p_vel = np.array([(rnd.choice((-1, 1)) * rnd.uniform(.25, .9), rnd.choice((-1, 1)) * rnd.uniform(.25, .9)) for _ in range(n)])
        self.p_col = [(30, 225, 255), (80, 160, 255), (185, 105, 255), (240, 90, 255)]
        self.p_cid = [rnd.randrange(4) for _ in range(n)]
        self.p_r = [rnd.choice((2, 2.5, 3, 4, 5)) for _ in range(n)]
        self.p_lines = [cv.create_line(0, 0, 1, 1, state="hidden") for _ in range(n * 3)]
        self.p_dots = [cv.create_oval(0, 0, 1, 1, fill=_rgb(self.p_col[c]), outline="") for c in self.p_cid]

    def _move_deco(self):
        cv, W, H = self.cv, self.W, self.H
        pos, vel = self.p_pos, self.p_vel
        pos += vel
        for ax, lim in ((0, W), (1, H)):                              # memantul di tepi layar
            vel[pos[:, ax] < 0, ax] = np.abs(vel[pos[:, ax] < 0, ax])
            vel[pos[:, ax] > lim, ax] = -np.abs(vel[pos[:, ax] > lim, ax])
        for dot, (x, y), r in zip(self.p_dots, pos, self.p_r):
            cv.coords(dot, x - r, y - r, x + r, y + r)
        reach = 150.0
        dist = np.hypot(*(pos[:, None, :] - pos[None, :, :]).transpose(2, 0, 1))
        ii, jj = np.nonzero(np.triu(dist < reach, 1))
        used = 0
        for i, j in zip(ii[:len(self.p_lines)], jj[:len(self.p_lines)]):
            x, y = (pos[i] + pos[j]) / 2
            bg = self.bg_px[int(min(max(y, 0), H - 1)), int(min(max(x, 0), W - 1))]
            line = self.p_lines[used]
            cv.coords(line, *pos[i], *pos[j])
            cv.itemconfigure(line, state="normal", fill=_mix(bg, self.p_col[self.p_cid[i]], 0.75 * (1 - dist[i, j] / reach)))
            used += 1
        for line in self.p_lines[used:]:
            cv.itemconfigure(line, state="hidden")

    def _make_hud(self, x, y, R, card=False, tags=()):
        """Lingkaran HUD berputar mengelilingi logo."""
        cv = self.cv
        cyan, blue, violet, pink = (40, 230, 255), (105, 160, 255), (185, 120, 255), (240, 90, 255)
        k = R / 100.0
        arcs = []
        for rad, start, ext, width, speed, col in (
                (1.00, 0, 70, 4, 1.4, cyan), (1.00, 130, 45, 4, 1.4, violet), (1.00, 230, 80, 4, 1.4, blue),
                (0.92, 40, 250, 1, -0.9, blue), (0.86, 0, 100, 7, -1.8, violet), (0.86, 180, 75, 7, -1.8, blue),
                (0.73, 90, 280, 2, 2.6, cyan), (0.67, 0, 90, 3, -3.2, pink)):
            r = R * rad
            item = cv.create_arc(x - r, y - r, x + r, y + r, start=start, extent=ext, style="arc",
                                 width=max(1, round(width * k)), outline=_rgb(col), tags=tags)
            arcs.append((item, start, speed))
        ticks = [(cv.create_line(0, 0, 1, 1, width=1, fill=_rgb(blue), tags=tags), i * 10) for i in range(36)]
        self.huds.append((x - (self.off_card if card else 0), y, R, card, arcs, ticks))

    def _spin_hud(self, t):
        for x, y, R, card, arcs, ticks in self.huds:
            x += self.off_card if card else 0
            for item, start, speed in arcs:
                self.cv.itemconfigure(item, start=(start + t * speed) % 360)
            for line, deg in ticks:
                a = math.radians(deg + t * 0.6)
                c, s = math.cos(a), math.sin(a)
                self.cv.coords(line, x + R * .76 * c, y + R * .76 * s, x + R * .81 * c, y + R * .81 * s)

    def _tick(self):
        if not self.running:
            return
        self.t += 1
        t, cv = self.t, self.cv
        try:
            hue = t * 0.0025
            try:
                self._move_deco()
            except Exception:  # noqa: BLE001  (dekorasi tak boleh menghentikan animasi logo)
                pass
            if self._lframes and t % 4 == 0:                          # logo: gradien berputar mengikuti palet
                k = (t // 4) % len(self._lframes)
                cv.itemconfigure(self._logo_item, image=self._lframes[k])
                if self._ring_item is not None and self._rframes:
                    cv.itemconfigure(self._ring_item, image=self._rframes[k % len(self._rframes)])
            self._spin_hud(t)
        except tk.TclError:
            pass
        if self._btn_item is not None and self._btn_frames and not self._btn_hov:   # kilau menyapu tombol Masuk
            n = len(self._btn_frames)
            k = t % 100
            try:
                if k < n:
                    cv.itemconfigure(self._btn_item, image=self._btn_frames[k])
                elif k == n:
                    cv.itemconfigure(self._btn_item, image=self._btn_imgs[0])
            except tk.TclError:
                pass
        self._job = self.after(40, self._tick)

    def _intro(self):
        """Animasi masuk: kartu fitur meluncur dari kiri, kartu login dari kanan."""
        if not self.running:
            return
        i = self._intro_i
        self._intro_i += 1
        try:
            self._set_card_off(int(120 * (1 - min(i / 18, 1)) ** 3))
            for k in range(3):
                pk = max(0, min((i - k * 4) / 18, 1))
                self._set_feat_off(k, int(-120 * (1 - pk) ** 3))
        except Exception:  # noqa: BLE001
            return
        if i < 34:
            self.after(25, self._intro)

    def _shake(self, i=0):
        if not self.running:
            return
        seq = (0, -12, 12, -9, 9, -5, 5, 0)
        self._set_card_off(seq[i])
        if i < len(seq) - 1:
            self.after(35, lambda: self._shake(i + 1))

    def destroy(self):
        self.running = False
        for j in (self._job, self._rs):
            try:
                if j:
                    self.after_cancel(j)
            except Exception:  # noqa: BLE001
                pass
        super().destroy()

    # ------------------------------------------------------------ logika login
    def err(self, t):
        self._msg_text, self._msg_col = t, "#FECACA"
        if self._msg_id is not None:
            self.cv.itemconfigure(self._msg_id, text=t, fill=self._msg_col)
        self._shake()

    def login(self):
        if time.time() < self.locked_until:
            return self.err(f"Terlalu banyak percobaan. Coba lagi dalam {int(self.locked_until - time.time())} detik.")
        u, p = self.user.get().strip(), self.pw.get()
        if not u or not p:
            return self.err("Username dan password wajib diisi.")
        row = db.authenticate(u, p)
        if row:
            db.SESSION["user"] = row
            db.log("Login", "Berhasil masuk")
            self.on_success()
            return
        self.fail += 1
        db.log("Login gagal", f"Username: {u}") if self.fail == 1 else None
        if self.fail >= 5:
            self.locked_until, self.fail = time.time() + 30, 0
            return self.err("5 kali gagal. Login dikunci selama 30 detik.")
        self.err(f"Username atau password salah. (percobaan {self.fail}/5)")

# ======================================================================
# BAGIAN: dashboard
# ======================================================================
import customtkinter as ctk


class DashboardPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Dashboard", "Ringkasan data dan persebaran UMKM")
        button(self.actions, "🗺️ Buka Peta Interaktif", lambda: app.navigate("peta"), "teal", 244).pack()
        sc = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        sc.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="d")
        self.vals = []
        for i, (ic, t, col) in enumerate((("🏪", "Total UMKM Terdaftar", "#FF4FB0"), ("✅", "UMKM Aktif", "#14D6A0"),
                                           ("⛔", "UMKM Tidak Aktif", "#FF5C7A"), ("👷", "Total Tenaga Kerja", "#8B5CF6"))):
            c, v = stat_card(sc, ic, t, col)
            c.grid(row=0, column=i, sticky="ew", padx=6, pady=6)
            self.vals.append(v)
        self.charts = [ChartCard(sc, fn, 300) for fn in (fig_growth, fig_status, fig_kategori, fig_wilayah, fig_persebaran)]
        g = self.charts
        g[0].grid(row=1, column=0, columnspan=3, sticky="ew", padx=6, pady=6)
        g[1].grid(row=1, column=3, sticky="ew", padx=6, pady=6)
        g[2].grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        g[3].grid(row=2, column=2, columnspan=2, sticky="ew", padx=6, pady=6)
        g[4].grid(row=3, column=0, columnspan=2, sticky="ew", padx=6, pady=6)

        lc = card(sc)
        lc.grid(row=3, column=2, columnspan=2, sticky="nsew", padx=6, pady=6)
        label(lc, "🆕  UMKM Terbaru Ditambahkan", 14, "bold", NAVY).pack(anchor="w", padx=16, pady=(14, 4))
        w, self.tree = table(lc, [("nama", "Nama Usaha", 190), ("kat", "Kategori", 100), ("kec", "Kecamatan", 100)], 6)
        w.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self.ac = card(sc)
        self.ac.grid(row=4, column=0, columnspan=4, sticky="ew", padx=6, pady=6)
        label(self.ac, "🕘  Aktivitas Terbaru", 14, "bold", NAVY).pack(anchor="w", padx=16, pady=(14, 6))
        self.act_box = ctk.CTkFrame(self.ac, fg_color="transparent")
        self.act_box.pack(fill="x", padx=16, pady=(0, 14))

    def refresh(self):
        s = db.q("SELECT COUNT(*) t, SUM(status='Aktif') a, SUM(status<>'Aktif') n, SUM(jumlah_karyawan) k FROM umkm")[0]
        for v, x in zip(self.vals, (s["t"], s["a"], s["n"], s["k"])):
            count_up(v, x)
        for c in self.charts:
            c.render()
        rows = db.q("SELECT u.id,u.nama_usaha,k.nama kat,kc.nama kec FROM umkm u LEFT JOIN kategori k ON k.id=u.kategori_id "
                    "LEFT JOIN kecamatan kc ON kc.id=u.kecamatan_id ORDER BY u.id DESC LIMIT 6")
        fill(self.tree, [(r["id"], (r["nama_usaha"], r["kat"] or "-", r["kec"] or "-"), ()) for r in rows])
        for w in self.act_box.winfo_children():
            w.destroy()
        acts = db.q("SELECT * FROM aktivitas ORDER BY id DESC LIMIT 7")
        if not acts:
            label(self.act_box, "Belum ada aktivitas.", 12, color=MUTED).pack(anchor="w")
        for a in acts:
            row = ctk.CTkFrame(self.act_box, fg_color="transparent")
            row.pack(fill="x", pady=2)
            label(row, "●", 10, color=TEAL).pack(side="left", padx=(0, 8))
            label(row, a["waktu"], 11, color=MUTED, width=130, anchor="w").pack(side="left")
            label(row, f"{a['username']}", 12, "bold", width=90, anchor="w").pack(side="left")
            label(row, f"{a['aksi']} — {a['detail'] or ''}", 12, anchor="w").pack(side="left", fill="x", expand=True)


# ======================================================================
# BAGIAN: umkm
# ======================================================================
import os
import re
import shutil
import uuid
from datetime import datetime
import customtkinter as ctk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont

STATUS = ["Aktif", "Tidak Aktif"]


def photo_image(umkm, size=(260, 190)):
    """CTkImage foto usaha, atau placeholder berinisial bila belum ada foto."""
    img = None
    if umkm.get("foto"):
        p = os.path.join(db.FOTO_DIR, umkm["foto"])
        if os.path.exists(p):
            try:
                img = Image.open(p).convert("RGB")
                img.thumbnail((size[0] * 2, size[1] * 2))
            except Exception:  # noqa: BLE001
                img = None
    if img is None:
        img = Image.new("RGB", (size[0] * 2, size[1] * 2), NAVY)
        d = ImageDraw.Draw(img)
        try:
            fnt = ImageFont.truetype("arial.ttf", int(size[1] * 0.8))
        except Exception:  # noqa: BLE001
            fnt = ImageFont.load_default()
        ini = "".join(w[0] for w in umkm["nama_usaha"].split()[:2]).upper()
        d.text((size[0], size[1]), ini, fill="#67E8F9", anchor="mm", font=fnt)
    return ctk.CTkImage(img, size=(min(size[0], int(img.width / 2)), min(size[1], int(img.height / 2))) if umkm.get("foto") else size)


def mask_nik(nik):
    if not nik:
        return "-"
    return nik if db.is_admin() else nik[:4] + "•" * 8 + nik[-4:]


class UMKMPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Data UMKM", "Kelola data usaha: tambah, ubah, hapus, cari, dan filter")
        button(self.actions, "＋  Tambah UMKM", self.add, "teal", 160).pack()
        bar = card(self)
        bar.pack(fill="x", padx=26, pady=(0, 10))
        top = ctk.CTkFrame(bar, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(14, 8))
        pill_title(top, "⇅  Filter Data", 170).pack(side="left")
        self.search = SearchBox(top, "Cari nama, pemilik, kode, produk, alamat", 430)
        self.search.pack(side="right")
        self.search.bind("<KeyRelease>", lambda e: self.load())
        r = ctk.CTkFrame(bar, fg_color="transparent")
        r.pack(fill="x", padx=14, pady=(0, 14))
        self.f_kat = combo(r, [ALL], 190, lambda v: self.load(), caption="Kategori", icon="🏷️")
        self.f_kec = combo(r, [ALL], 190, lambda v: self.load(), caption="Kecamatan", icon="📍")
        self.f_st = combo(r, [ALL] + STATUS, 160, lambda v: self.load(), caption="Status", icon="✅")
        self.f_ord = combo(r, list(db.ORDERS), 210, lambda v: self.load(), caption="Urutkan", icon="⇅")
        for w in (self.f_kat, self.f_kec, self.f_st, self.f_ord):
            w.pack(side="left", padx=(0, 12))
        self.f_ord.set("Terbaru")
        wrap, self.tree = table(self, [("kode", "Kode", 80), ("nama", "Nama Usaha", 210), ("pemilik", "Pemilik", 150), ("kat", "Kategori", 120),
                                       ("kec", "Kecamatan", 120), ("skala", "Skala", 80), ("omzet", "Omzet/Bulan", 120), ("st", "Status", 90)], 14)
        wrap.pack(fill="both", expand=True, padx=26)
        self.tree.bind("<Double-1>", lambda e: self.detail())
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(fill="x", padx=26, pady=10)
        self.count = label(foot, "", 12, color=MUTED)
        self.count.pack(side="left")
        for t, k, c in (("🗑 Hapus", "danger", self.delete), ("✏️ Edit", "amber", self.edit), ("📍 Lihat di Peta", "sky", self.on_map), ("👁 Detail", "primary", self.detail)):
            button(foot, t, c, k, 130).pack(side="right", padx=4)

    def refresh(self):
        self.kat, self.kec = db.opts("kategori"), db.opts("kecamatan")
        set_combo(self.f_kat, [ALL] + list(self.kat))
        set_combo(self.f_kec, [ALL] + list(self.kec))
        self.load()

    def load(self):
        rows = db.list_umkm(self.search.get().strip(), self.kat.get(self.f_kat.get()), self.kec.get(self.f_kec.get()), None,
                            None if self.f_st.get() == ALL else self.f_st.get(), self.f_ord.get())
        fill(self.tree, [(r["id"], (r["kode"], r["nama_usaha"], r["pemilik"], r["kategori"] or "-", r["kecamatan"] or "-", r["skala"],
                                    fmt_rp(r["omzet"]), r["status"]), ("muted",) if r["status"] != "Aktif" else ()) for r in rows])
        self.count.configure(text=f"{len(rows)} data ditemukan")

    def _sel(self):
        i = selected_id(self.tree)
        if not i:
            toast(self, "Pilih satu data pada tabel terlebih dahulu.", "warn")
        return i

    def add(self):
        UMKMForm(self)

    def edit(self):
        i = self._sel()
        i and UMKMForm(self, db.get_umkm(i))

    def detail(self):
        i = self._sel()
        i and UMKMDetail(self, db.get_umkm(i))

    def on_map(self):
        i = self._sel()
        if i:
            u = db.get_umkm(i)
            if u["latitude"] is None:
                return toast(self, "UMKM ini belum memiliki koordinat.", "warn")
            show_on_map(self.app, u)

    def delete(self):
        i = self._sel()
        if i:
            self.remove(i)

    def remove(self, i):
        if not db.is_admin():
            return toast(self, "Hanya administrator yang dapat menghapus data.", "err")
        u = db.get_umkm(i)
        if confirm(f"Hapus UMKM '{u['nama_usaha']}'?\nTindakan ini tidak dapat dibatalkan."):
            db.delete_umkm(i)
            db.log("Hapus UMKM", f"{u['kode']} {u['nama_usaha']}")
            toast(self, "Data UMKM berhasil dihapus.")
            self.load()
            return True


def calm_map(m):
    """Jinakkan peta untuk touchpad: tanpa luncuran setelah digeser, zoom dibatasi satu tingkat per gerakan."""
    last = [0.0]

    def wheel(e):
        now = datetime.now().timestamp()
        up = getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0
        if now - last[0] > 0.4:
            last[0] = now
            m.set_zoom(max(10, min(round(m.zoom) + (1 if up else -1), 20)))
        return "break"

    def stop_fling(_e):
        m.move_velocity = (0, 0)

    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        m.canvas.bind(seq, wheel)
    m.canvas.bind("<ButtonRelease-1>", stop_fling, add="+")


class MapPicker(ctk.CTkToplevel):
    """Pilih koordinat manual: titik selalu di tengah (tanda bidik), peta digeser dengan klik atau tombol panah."""

    def __init__(self, form):
        super().__init__(form)
        self.form = form
        self.title("Pilih Lokasi di Peta")
        self.configure(fg_color=BG)
        fit_window(self, 820, 660, form.winfo_toplevel())
        self.transient(form)
        label(self, "Klik lokasi usaha → titik pindah ke tanda bidik. Haluskan dengan tombol panah (Shift = lebih halus).",
              12, "bold", NAVY, wraplength=760, justify="left").pack(anchor="w", padx=16, pady=(12, 6))
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=12, pady=(6, 12))
        self.pos = label(self, "", 12, "bold", TEXT)
        self.pos.pack(side="bottom", anchor="w", padx=16)
        for txt, cmd in (("←", lambda: self.pan(-1, 0)), ("↑", lambda: self.pan(0, 1)), ("↓", lambda: self.pan(0, -1)),
                         ("→", lambda: self.pan(1, 0)), ("＋", lambda: self.zoom(1)), ("－", lambda: self.zoom(-1))):
            button(bar, txt, cmd, "primary", 54).pack(side="left", padx=2)
        button(bar, "✅ Gunakan Titik Ini", self.use, "ok", 190).pack(side="right", padx=4)
        button(bar, "Batal", self.close, "ghost", 90).pack(side="right", padx=4)
        self.map = m = tkintermapview.TkinterMapView(self, width=760, height=460, corner_radius=12)
        m.pack(fill="both", expand=True, padx=14)
        m.set_tile_server(GOOGLE_TILES["Peta"], max_zoom=21)
        try:
            start = (float(form.w["latitude"].get().replace(",", ".")), float(form.w["longitude"].get().replace(",", ".")))
            z = 18
        except ValueError:
            start, z = DEFAULT_CENTER, 15
        m.set_position(*start)
        m.set_zoom(z)
        calm_map(m)
        m.add_left_click_map_command(lambda c: m.set_position(*c))
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0), ("Up", 0, 1), ("Down", 0, -1)):
            self.bind(f"<{key}>", lambda _e, x=dx, y=dy: self.pan(x, y))
            self.bind(f"<Shift-{key}>", lambda _e, x=dx, y=dy: self.pan(x, y, 5))
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(250, lambda: self.winfo_exists() and (self.grab_set(), self.focus_force()))
        self._cross()

    def pan(self, dx, dy, px=40):
        lat, lon = self.map.get_position()
        step = px * 360.0 / (256 * 2 ** round(self.map.zoom))
        self.map.set_position(lat + dy * step, lon + dx * step)

    def zoom(self, d):
        self.map.set_zoom(max(10, min(round(self.map.zoom) + d, 20)))

    def _cross(self):
        """Gambar tanda bidik di tengah peta dan tampilkan koordinatnya (diperbarui berkala)."""
        if not self.winfo_exists():
            return
        cv = self.map.canvas
        x, y = cv.winfo_width() / 2, cv.winfo_height() / 2
        cv.delete("bidik")
        for width, col in ((6, "white"), (2, "#E0006A")):
            cv.create_oval(x - 12, y - 12, x + 12, y + 12, outline=col, width=width, tags="bidik")
            for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                cv.create_line(x + ax * 6, y + ay * 6, x + ax * 24, y + ay * 24, fill=col, width=width, tags="bidik")
        lat, lon = self.map.get_position()
        self.pos.configure(text=f"Latitude {lat:.6f}    Longitude {lon:.6f}")
        self.after(100, self._cross)

    def use(self):
        lat, lon = self.map.get_position()
        if not (db.BOUNDS[0] <= lat <= db.BOUNDS[1] and db.BOUNDS[2] <= lon <= db.BOUNDS[3]):
            return self.pos.configure(text="Titik di luar Kota Pematangsiantar, geser lagi.")
        for k, v in (("latitude", lat), ("longitude", lon)):
            self.form.w[k].delete(0, "end")
            self.form.w[k].insert(0, f"{v:.6f}")
        self.form.geo_info.configure(text="  Koordinat diambil dari peta.")
        self.close()

    def close(self):
        form = self.form
        self.grab_release()
        self.destroy()
        if form.winfo_exists():
            form.grab_set()


class UMKMForm(ctk.CTkToplevel):
    def __init__(self, page, data=None):
        super().__init__(page)
        self.page, self.data = page, data
        self.title("Edit UMKM" if data else "Tambah UMKM")
        self.configure(fg_color=BG)
        root = page.winfo_toplevel()
        fit_window(self, 860, 720, root)
        self.transient(root)
        self.after(200, lambda: self.winfo_exists() and (self.grab_set(), self.focus_force()))
        self.foto = (data or {}).get("foto")
        sc = ctk.CTkScrollableFrame(self, fg_color=WHITE, corner_radius=12)
        sc.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        sc.grid_columnconfigure((0, 1), weight=1)
        self.w = {}
        self.row = 0

        def sec(t):
            label(sc, t, 14, "bold", TEAL).grid(row=self.row, column=0, columnspan=2, sticky="w", padx=12, pady=(14, 2))
            self.row += 1

        def fld(key, text, widget, col=0, span=1):
            f = ctk.CTkFrame(sc, fg_color="transparent")
            f.grid(row=self.row, column=col, columnspan=span, sticky="ew", padx=10, pady=4)
            label(f, text, 11, "bold", MUTED).pack(anchor="w")
            widget(f).pack(fill="x") if callable(widget) else None
            self.w[key] = f.winfo_children()[-1]
            if col == 1 or span == 2:
                self.row += 1

        E = lambda ph="": (lambda p: entry(p, ph, 300))
        sec("Identitas Usaha")
        fld("nama_usaha", "Nama usaha *", E()), fld("pemilik", "Nama pemilik *", E(), 1)
        fld("nik", "NIK pemilik (16 digit, opsional – hanya admin)", E()), fld("telepon", "Nomor telepon *", E("08xxxxxxxxxx"), 1)
        self.row += 0
        fld("kategori", "Kategori usaha *", lambda p: combo(p, list(db.opts("kategori")), 300))
        fld("jenis_produk", "Jenis produk", E(), 1)
        fld("tahun_berdiri", "Tahun berdiri *", E("contoh: 2018")), fld("jumlah_karyawan", "Jumlah karyawan *", E("0"), 1)
        fld("modal", "Modal usaha (Rp) *", E("0")), fld("omzet", "Omzet per bulan (Rp) *", E("0"), 1)
        fld("status", "Status usaha *", lambda p: combo(p, STATUS, 300))
        self.row += 1
        sec("Lokasi")
        fld("alamat", "Alamat lengkap *", lambda p: ctk.CTkTextbox(p, height=60, border_width=1, border_color=BORDER, fg_color="#FAF7FF"), 0, 2)
        P = db.opts("provinsi")
        fld("provinsi", "Provinsi *", lambda p: combo(p, list(P), 300, self._prov)), fld("kabupaten", "Kabupaten/Kota *", lambda p: combo(p, [""], 300, self._kab), 1)
        fld("kecamatan", "Kecamatan *", lambda p: combo(p, [""], 300, self._kec)), fld("kelurahan", "Kelurahan *", lambda p: combo(p, [""], 300), 1)
        fld("latitude", "Latitude * (contoh 2.959500)", E()), fld("longitude", "Longitude * (contoh 99.068700)", E(), 1)
        gf = ctk.CTkFrame(sc, fg_color="transparent")
        gf.grid(row=self.row, column=0, columnspan=2, sticky="w", padx=10, pady=4)
        button(gf, "🔎 Cari Koordinat dari Alamat", self.geo, "primary", 230).pack(side="left")
        button(gf, "🗺️ Pilih di Peta", self.pick_map, "sky", 160).pack(side="left", padx=8)
        self.geo_info = label(gf, "  (butuh internet)", 11, color=MUTED)
        self.geo_info.pack(side="left")
        self.row += 1
        sec("Foto & Deskripsi")
        ff = ctk.CTkFrame(sc, fg_color="transparent")
        ff.grid(row=self.row, column=0, columnspan=2, sticky="w", padx=10, pady=4)
        button(ff, "🖼 Pilih Foto Usaha", self.pick_foto, "ghost", 170).pack(side="left")
        self.foto_lbl = label(ff, self.foto or "  belum ada foto", 11, color=MUTED)
        self.foto_lbl.pack(side="left", padx=8)
        self.row += 1
        fld("deskripsi", "Deskripsi usaha", lambda p: ctk.CTkTextbox(p, height=80, border_width=1, border_color=BORDER, fg_color="#FAF7FF"), 0, 2)

        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.pack(side="bottom", fill="x", padx=14, pady=(0, 12), before=getattr(sc, "_parent_frame", sc))
        self.err = label(self, "", 12, "bold", DANGER, wraplength=700, justify="left")
        self.err.pack(side="bottom", anchor="w", padx=20, before=getattr(sc, "_parent_frame", sc))
        button(bt, "💾 Simpan", self.save, "teal", 140).pack(side="right", padx=4)
        button(bt, "Batal", self.destroy, "ghost", 110).pack(side="right", padx=4)
        if not db.is_admin():
            self.w["nik"].configure(state="disabled", placeholder_text="Hanya admin")
        self.prefill()

    # ---- cascade wilayah
    def _prov(self, _v=None):
        self.kab = db.opts("kabupaten", "provinsi_id", db.opts("provinsi").get(self.w["provinsi"].get()))
        set_combo(self.w["kabupaten"], list(self.kab), keep=False)
        self._kab()

    def _kab(self, _v=None):
        self.kec = db.opts("kecamatan", "kabupaten_id", getattr(self, "kab", {}).get(self.w["kabupaten"].get()))
        set_combo(self.w["kecamatan"], list(self.kec), keep=False)
        self._kec()

    def _kec(self, _v=None):
        self.kel = db.opts("kelurahan", "kecamatan_id", getattr(self, "kec", {}).get(self.w["kecamatan"].get()))
        set_combo(self.w["kelurahan"], list(self.kel), keep=False)

    def prefill(self):
        d = self.data
        self._prov()
        if not d:
            self.w["status"].set("Aktif")
            self.w["kategori"].set(list(db.opts("kategori"))[0] if db.opts("kategori") else "")
            return
        for k in ("nama_usaha", "pemilik", "telepon", "jenis_produk", "tahun_berdiri", "jumlah_karyawan", "latitude", "longitude"):
            if d.get(k) is not None:
                self.w[k].insert(0, str(d[k]))
        for k in ("modal", "omzet"):
            self.w[k].insert(0, str(int(d[k] or 0)))
        if d.get("nik") and db.is_admin():
            self.w["nik"].insert(0, d["nik"])
        self.w["alamat"].insert("1.0", d["alamat"] or "")
        self.w["deskripsi"].insert("1.0", d["deskripsi"] or "")
        self.w["kategori"].set(d["kategori"] or ""), self.w["status"].set(d["status"])
        self.w["provinsi"].set(d["provinsi"] or ""), self._prov()
        self.w["kabupaten"].set(d["kabupaten"] or ""), self._kab()
        self.w["kecamatan"].set(d["kecamatan"] or ""), self._kec()
        self.w["kelurahan"].set(d["kelurahan"] or "")

    def pick_foto(self):
        p = filedialog.askopenfilename(parent=self, filetypes=[("Gambar", "*.png *.jpg *.jpeg *.webp")])
        if p:
            name = f"{uuid.uuid4().hex[:12]}{os.path.splitext(p)[1].lower()}"
            os.makedirs(db.FOTO_DIR, exist_ok=True)
            shutil.copyfile(p, os.path.join(db.FOTO_DIR, name))
            self.foto = name
            self.foto_lbl.configure(text=os.path.basename(p))

    def pick_map(self):
        if tkintermapview is None:
            return self.geo_info.configure(text="  Pasang dulu: pip install tkintermapview")
        MapPicker(self)

    def geo(self):
        qs = ", ".join(x for x in (self.w["alamat"].get("1.0", "end").strip(), self.w["kelurahan"].get(), self.w["kecamatan"].get(),
                                   self.w["kabupaten"].get()) if x)
        if not qs:
            return self.geo_info.configure(text="  Isi alamat/wilayah dahulu.")
        self.geo_info.configure(text="  Mencari...")

        def done(res, err):
            if err or not res:  # coba lagi dengan wilayah saja
                return self.geo_info.configure(text="  Tidak ditemukan / tanpa internet. Isi koordinat manual.")
            for k, v in (("latitude", res[0]), ("longitude", res[1])):
                self.w[k].delete(0, "end")
                self.w[k].insert(0, f"{v:.6f}")
            self.geo_info.configure(text="  Koordinat ditemukan. Periksa kembali di peta.")
        run_async(self, lambda: geocode(qs), done)

    def collect(self):
        g = lambda k: self.w[k].get().strip()
        errs, d = [], {}
        for k in ("nama_usaha", "pemilik", "telepon"):
            d[k] = g(k)
            if not d[k]:
                errs.append(f"{k.replace('_', ' ').capitalize()} wajib diisi.")
        d["alamat"] = self.w["alamat"].get("1.0", "end").strip()
        d["deskripsi"] = self.w["deskripsi"].get("1.0", "end").strip()
        d["jenis_produk"], d["status"] = g("jenis_produk"), g("status")
        if not d["alamat"]:
            errs.append("Alamat wajib diisi.")
        if d["telepon"] and not re.fullmatch(r"[0-9+\-\s]{8,16}", d["telepon"]):
            errs.append("Nomor telepon tidak valid (8–16 digit).")
        nik = g("nik") if db.is_admin() else (self.data or {}).get("nik")
        if nik and not re.fullmatch(r"\d{16}", nik):
            errs.append("NIK harus 16 digit angka.")
        d["nik"] = nik or None
        try:
            d["tahun_berdiri"] = int(g("tahun_berdiri"))
            assert 1900 <= d["tahun_berdiri"] <= datetime.now().year
        except (ValueError, AssertionError):
            errs.append(f"Tahun berdiri harus angka 1900–{datetime.now().year}.")
        for k, lbl in (("jumlah_karyawan", "Jumlah karyawan"), ("modal", "Modal"), ("omzet", "Omzet")):
            try:
                d[k] = float(g(k).replace(".", "").replace(",", ".") or "x") if k != "jumlah_karyawan" else int(g(k))
                assert d[k] >= 0
            except (ValueError, AssertionError):
                errs.append(f"{lbl} harus berupa angka ≥ 0.")
        try:
            d["latitude"], d["longitude"] = float(g("latitude").replace(",", ".")), float(g("longitude").replace(",", "."))
            assert db.BOUNDS[0] <= d["latitude"] <= db.BOUNDS[1] and db.BOUNDS[2] <= d["longitude"] <= db.BOUNDS[3]
        except (ValueError, AssertionError):
            errs.append("Koordinat harus angka valid di wilayah Kota Pematangsiantar (lat 2.88–3.02, lon 99.00–99.14).")
        kat = db.opts("kategori").get(g("kategori"))
        pv, kb, kc, kl = (db.opts("provinsi").get(g("provinsi")), getattr(self, "kab", {}).get(g("kabupaten")),
                          getattr(self, "kec", {}).get(g("kecamatan")), getattr(self, "kel", {}).get(g("kelurahan")))
        if not kat:
            errs.append("Pilih kategori usaha.")
        if not all((pv, kb, kc, kl)):
            errs.append("Lengkapi provinsi, kabupaten/kota, kecamatan, dan kelurahan (tambahkan di menu Wilayah bila belum ada).")
        d.update(kategori_id=kat, provinsi_id=pv, kabupaten_id=kb, kecamatan_id=kc, kelurahan_id=kl, foto=self.foto)
        if d["nama_usaha"] and d["pemilik"] and db.exists_umkm(d["nama_usaha"], d["pemilik"], (self.data or {}).get("id")):
            errs.append("UMKM dengan nama usaha dan pemilik yang sama sudah terdaftar.")
        return d, errs

    def save(self):
        d, errs = self.collect()
        if errs:
            return self.err.configure(text="• " + "\n• ".join(errs))
        uid = db.save_umkm(d, (self.data or {}).get("id"))
        db.log("Ubah UMKM" if self.data else "Tambah UMKM", f"{d['nama_usaha']} (ID {uid})")
        toast(self.page, "Data UMKM berhasil disimpan.")
        self.page.load()
        self.destroy()


class UMKMDetail(ctk.CTkToplevel):
    def __init__(self, page, u):
        super().__init__(page)
        self.page, self.u = page, u
        self.title(f"Profil UMKM — {u['nama_usaha']}")
        self.configure(fg_color=BG)
        root = page.winfo_toplevel()
        fit_window(self, 820, 680, root)
        self.transient(root)
        self.after(200, lambda: self.winfo_exists() and self.grab_set())
        head = ctk.CTkFrame(self, fg_color=NAVY, corner_radius=0)
        head.pack(fill="x")
        self.img = photo_image(u, (170, 125))
        ctk.CTkLabel(head, image=self.img, text="").pack(side="left", padx=20, pady=10)
        hb = ctk.CTkFrame(head, fg_color="transparent")
        hb.pack(side="left", fill="both", expand=True)
        label(hb, u["nama_usaha"], 22, "bold", "white", wraplength=420, justify="left").pack(anchor="w", pady=(14, 2))
        label(hb, f"{u['kode']}  •  {u['kategori'] or '-'}  •  Skala {u['skala']}", 13, color="#BFE9FF").pack(anchor="w")
        ctk.CTkLabel(hb, text=f"  {u['status']}  ", fg_color="#16A34A" if u["status"] == "Aktif" else "#DC2626", corner_radius=8,
                     text_color="white", font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=10)
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True, padx=14, pady=8)
        sc.grid_columnconfigure((0, 1), weight=1, uniform="x")
        blocks = [
            ("Identitas Usaha", [("Nama usaha", u["nama_usaha"]), ("Jenis produk", u["jenis_produk"]), ("Tahun berdiri", u["tahun_berdiri"]),
                                 ("Jumlah karyawan", u["jumlah_karyawan"])]),
            ("Identitas Pemilik", [("Nama pemilik", u["pemilik"]), ("NIK", mask_nik(u["nik"])), ("Telepon", u["telepon"])]),
            ("Informasi Lokasi", [("Alamat", u["alamat"]), ("Kelurahan", u["kelurahan"]), ("Kecamatan", u["kecamatan"]),
                                  ("Kab/Kota", u["kabupaten"]), ("Provinsi", u["provinsi"])]),
            ("Titik Lokasi di Peta", [("Latitude", u["latitude"]), ("Longitude", u["longitude"])]),
            ("Informasi Ekonomi", [("Modal usaha", fmt_rp(u["modal"])), ("Omzet / bulan", fmt_rp(u["omzet"])), ("Skala usaha", u["skala"])]),
            ("Deskripsi", [("", u["deskripsi"])]),
        ]
        for i, (t, items) in enumerate(blocks):
            c = card(sc)
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            label(c, t, 13, "bold", TEAL).pack(anchor="w", padx=14, pady=(10, 4))
            for k, v in items:
                r = ctk.CTkFrame(c, fg_color="transparent")
                r.pack(fill="x", padx=14, pady=1)
                if k:
                    label(r, k, 11, color=MUTED, width=110, anchor="w").pack(side="left", anchor="n")
                label(r, "-" if v in (None, "") else str(v), 12, wraplength=230 if k else 640, justify="left", anchor="w").pack(side="left", fill="x")
            ctk.CTkFrame(c, height=8, fg_color="transparent").pack()
        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.pack(side="bottom", fill="x", padx=14, pady=10, before=getattr(sc, "_parent_frame", sc))
        button(bt, "Tutup", self.destroy, "ghost", 90).pack(side="right", padx=3)
        button(bt, "🗑 Hapus", self.delete, "danger", 100).pack(side="right", padx=3)
        button(bt, "✏️ Edit", self.edit, "amber", 100).pack(side="right", padx=3)
        button(bt, "🖨 Cetak Profil", self.print_pdf, "violet", 130).pack(side="right", padx=3)
        button(bt, "📍 Lihat Lokasi", self.on_map, "sky", 130).pack(side="right", padx=3)

    def on_map(self):
        if self.u["latitude"] is None:
            return toast(self, "Koordinat belum diisi.", "warn")
        app, u = self.page.app, self.u
        self.destroy()
        show_on_map(app, u)

    def edit(self):
        self.destroy()
        UMKMForm(self.page, self.u)

    def delete(self):
        if self.page.remove(self.u["id"]):
            self.destroy()

    def print_pdf(self):
        p = filedialog.asksaveasfilename(parent=self, defaultextension=".pdf", initialfile=f"Profil_{self.u['kode']}.pdf", filetypes=[("PDF", "*.pdf")])
        if p:
            try:
                generate_profile(self.u["id"], p)
                db.log("Cetak profil", self.u["nama_usaha"])
                toast(self, "Profil UMKM berhasil dibuat.")
                open_file(p)
            except Exception as e:  # noqa: BLE001
                toast(self, f"Gagal membuat PDF: {e}", "err")


# ======================================================================
# BAGIAN: pemetaan
# ======================================================================
import os
import html
import webbrowser
import functools
import threading
import http.server
from collections import Counter
from pathlib import Path
import customtkinter as ctk
import folium
from folium import plugins
from PIL import Image, ImageDraw, ImageFont, ImageTk
try:
    import tkintermapview
except ImportError:  # peta tertanam butuh: pip install tkintermapview
    tkintermapview = None

MODES = ["Marker", "Cluster", "Heatmap", "Per Kategori"]
MAP_FILE = os.path.join(db.DB_DIR, "peta_umkm.html")
DEFAULT_CENTER = (2.9595, 99.0687)  # pusat Kota Pematangsiantar


def geocode(query):
    """Cari koordinat lokasi lewat Nominatim (butuh internet). Return (lat, lon, alamat) atau None."""
    from geopy.geocoders import Nominatim
    from geopy.point import Point
    la0, la1, lo0, lo1 = db.BOUNDS
    if "siantar" not in query.lower():
        query += ", Pematangsiantar"
    loc = Nominatim(user_agent="sip-umkm-desktop", timeout=8).geocode(
        query, country_codes="id", viewbox=[Point(la1, lo0), Point(la0, lo1)], bounded=True)
    return (loc.latitude, loc.longitude, loc.address) if loc else None


def popup_html(r):
    e = html.escape
    return (f"<div style='font-family:Segoe UI,Arial;min-width:230px'>"
            f"<div style='background:{r['warna']};color:#fff;padding:7px 10px;font-weight:bold;border-radius:6px 6px 0 0'>{e(r['nama_usaha'])}</div>"
            f"<div style='padding:8px 10px;font-size:12px;line-height:1.55'>"
            f"<b>Pemilik:</b> {e(r['pemilik'])}<br>"
            f"<b>Alamat:</b> {e(r['alamat'] or '-')}, {e(r['kelurahan'] or '')}, {e(r['kecamatan'] or '')}<br>"
            f"<b>Kategori:</b> {e(r['kategori'] or '-')}<br><b>Kontak:</b> {e(r['telepon'] or '-')}<br>"
            f"<b>Status:</b> {e(r['status'] or '-')}<br>"
            f"<b>Koordinat:</b> {r['latitude']:.6f}, {r['longitude']:.6f}</div></div>")


def _pin(color):
    return folium.DivIcon(icon_size=(24, 24), icon_anchor=(12, 24), html=(
        f"<div style='background:{color};width:22px;height:22px;border-radius:50% 50% 50% 0;transform:rotate(-45deg);"
        f"border:2px solid #fff;box-shadow:0 1px 5px rgba(0,0,0,.5)'></div>"))


def build_map(rows, mode="Marker", extra=None, focus=None):
    """Bangun file HTML peta. extra=(lat, lon, label) titik tambahan; focus=id UMKM yang dipusatkan."""
    rows = [r for r in rows if r.get("latitude") is not None and r.get("longitude") is not None]
    if focus:
        f = [r for r in rows if r["id"] == focus]
        center, zoom = ((f[0]["latitude"], f[0]["longitude"]), 17) if f else (DEFAULT_CENTER, 13)
    elif extra:
        center, zoom = (extra[0], extra[1]), 16
    elif rows:
        center, zoom = (sum(r["latitude"] for r in rows) / len(rows), sum(r["longitude"] for r in rows) / len(rows)), 13
    else:
        center, zoom = DEFAULT_CENTER, 12
    la0, la1, lo0, lo1 = db.BOUNDS
    m = folium.Map(location=center, zoom_start=zoom, tiles=None, control_scale=True, min_zoom=11, max_bounds=True,
                   min_lat=la0, max_lat=la1, min_lon=lo0, max_lon=lo1, double_click_zoom=False)
    folium.TileLayer(GOOGLE_TILES["Peta"], name="Google Maps", attr="Map data &copy; Google", max_zoom=21, show=True).add_to(m)
    folium.TileLayer(GOOGLE_TILES["Satelit"], name="Google Satelit", attr="Imagery &copy; Google", max_zoom=21, show=False).add_to(m)
    folium.TileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", name="Peta Jalan (CARTO / data OpenStreetMap)",
                     attr="&copy; OpenStreetMap contributors &copy; CARTO", subdomains="abcd", max_zoom=20, show=False).add_to(m)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap Standar", show=False).add_to(m)
    plugins.Fullscreen().add_to(m)
    plugins.MousePosition(prefix="Koordinat:").add_to(m)
    plugins.MiniMap(toggle_display=True).add_to(m)

    def marker(r, target):
        folium.Marker([r["latitude"], r["longitude"]], tooltip=r["nama_usaha"], icon=_pin(r["warna"]),
                      popup=folium.Popup(popup_html(r), max_width=320, show=(r["id"] == focus))).add_to(target)

    if mode == "Cluster":
        cl = plugins.MarkerCluster().add_to(m)
        for r in rows:
            marker(r, cl)
    elif mode == "Heatmap":
        if rows:
            plugins.HeatMap([[r["latitude"], r["longitude"], 1] for r in rows], radius=30, blur=22).add_to(m)
        for r in rows:
            folium.CircleMarker([r["latitude"], r["longitude"]], radius=4, color="#2E2478", fill=True, fill_opacity=0.9,
                                tooltip=r["nama_usaha"], popup=folium.Popup(popup_html(r), max_width=320)).add_to(m)
    elif mode == "Per Kategori":
        groups = {}
        for r in rows:
            groups.setdefault(r["kategori"] or "Tanpa kategori", []).append(r)
        for nama, items in sorted(groups.items()):
            fg = folium.FeatureGroup(name=f"{nama} ({len(items)})").add_to(m)
            for r in items:
                folium.CircleMarker([r["latitude"], r["longitude"]], radius=10, color="#fff", weight=2, fill=True,
                                    fill_color=r["warna"], fill_opacity=0.95, tooltip=r["nama_usaha"],
                                    popup=folium.Popup(popup_html(r), max_width=320, show=(r["id"] == focus))).add_to(fg)
    else:
        for r in rows:
            marker(r, m)

    if extra:
        folium.Marker([extra[0], extra[1]], tooltip=extra[2], icon=folium.Icon(color="red", icon="search"),
                      popup=folium.Popup(f"<b>{html.escape(extra[2])}</b><br>{extra[0]:.6f}, {extra[1]:.6f}", max_width=300, show=True)).add_to(m)
    if len(rows) > 1 and not focus and not extra:
        m.fit_bounds([[min(r["latitude"] for r in rows), min(r["longitude"] for r in rows)],
                      [max(r["latitude"] for r in rows), max(r["longitude"] for r in rows)]])

    folium.LayerControl(collapsed=(mode != "Per Kategori")).add_to(m)
    cats = Counter((r["kategori"] or "-", r["warna"]) for r in rows)
    kec = Counter(r["kecamatan"] or "-" for r in rows)
    legend = ("<div style='position:fixed;bottom:24px;left:12px;z-index:9999;background:#fff;padding:10px 14px;border-radius:10px;"
              "box-shadow:0 2px 10px rgba(0,0,0,.3);font:12px Segoe UI,Arial;max-height:60vh;overflow:auto'>"
              f"<b style='color:#2E2478'>SIP-UMKM Pematangsiantar — {len(rows)} UMKM</b><hr style='margin:5px 0'>"
              + "".join(f"<div><span style='display:inline-block;width:11px;height:11px;border-radius:50%;background:{c};margin-right:6px'></span>{html.escape(n)}: <b>{v}</b></div>"
                        for (n, c), v in sorted(cats.items()))
              + "<hr style='margin:5px 0'><b>Per kecamatan</b>"
              + "".join(f"<div>{html.escape(n)}: <b>{v}</b></div>" for n, v in sorted(kec.items()))
              + "</div>")
    m.get_root().html.add_child(folium.Element(legend))
    os.makedirs(db.DB_DIR, exist_ok=True)
    m.save(MAP_FILE)
    return MAP_FILE


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


_SERVER = {"port": None}


def _port():
    """Sajikan folder database lewat http://127.0.0.1 agar browser mengirim Referer (OSM menolak file://)."""
    if not _SERVER["port"]:
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_QuietHandler, directory=db.DB_DIR))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        _SERVER["port"] = srv.server_address[1]
    return _SERVER["port"]


def open_map(path=MAP_FILE):
    webbrowser.open(f"http://127.0.0.1:{_port()}/{os.path.basename(path)}")


def open_single(umkm):
    """Buka peta yang difokuskan pada satu UMKM."""
    open_map(build_map([umkm], "Marker", focus=umkm["id"]))


GOOGLE_TILES = {
    "Peta": "https://mt0.google.com/vt/lyrs=m&hl=id&x={x}&y={y}&z={z}",
    "Satelit": "https://mt0.google.com/vt/lyrs=y&hl=id&x={x}&y={y}&z={z}",
}
_ICONS = {}


def _cluster_icon(n):
    """Lingkaran bernomor untuk penanda klaster (dibuat dengan PIL, disimpan agar tidak di-garbage-collect)."""
    if n in _ICONS:
        return _ICONS[n]
    d, S = (44 if n < 10 else 52), 4
    im = Image.new("RGBA", (d * S, d * S), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.ellipse((0, 0, d * S - 1, d * S - 1), fill=(255, 255, 255, 255))
    p = 4 * S
    dr.ellipse((p, p, d * S - 1 - p, d * S - 1 - p), fill=(47, 139, 255, 255))
    try:
        try:
            f = ImageFont.load_default(size=16 * S)
        except TypeError:
            f = ImageFont.load_default()
        dr.text((d * S / 2, d * S / 2), str(n), fill="white", font=f, anchor="mm")
    except Exception:  # noqa: BLE001
        pass
    _ICONS[n] = ImageTk.PhotoImage(im.resize((d, d), Image.LANCZOS))
    return _ICONS[n]


def show_on_map(app, umkm):
    """Tampilkan satu UMKM di menu Pemetaan (di dalam aplikasi); cadangan: buka di browser."""
    if tkintermapview is None:
        return open_single(umkm)
    app.navigate("peta")
    app.pages["peta"].focus_umkm(umkm["id"])


class PemetaanPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Pemetaan UMKM", "Peta Google Maps Kota Pematangsiantar — tampil langsung di dalam aplikasi")
        self.rows, self.kat, self.kec, self.kel = [], {}, {}, {}
        self._pts, self._byid, self._hidden = [], {}, set()
        self._job = self._rkey = self._extra = None
        self._sync = False
        try:
            sh = self.winfo_screenheight()
        except Exception:  # noqa: BLE001
            sh = 800
        mh = int(max(520, min(860, sh * 0.72 / ui_scale(self))))   # tinggi peta menyesuaikan layar
        self.sc = sc = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))

        # ---------- 1) PETA LEBAR di bagian atas (di bawah judul halaman)
        mc = card(sc)
        mc.pack(fill="x", padx=10, pady=(0, 12))
        head = ctk.CTkFrame(mc, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(12, 6))
        self.count = label(head, "", 14, "bold", NAVY)
        self.count.pack(side="left")
        box = ctk.CTkFrame(mc, fg_color=WHITE, corner_radius=16, height=mh)
        box.pack(fill="x", padx=10, pady=(0, 8))
        box.pack_propagate(False)
        self.map = None
        if tkintermapview is None:
            label(box, "Komponen peta tertanam belum terpasang.\n\nJalankan di terminal:  pip install tkintermapview\nlalu buka ulang aplikasi.\n\n"
                       "Sementara itu tombol “Buka di Browser” tetap bisa dipakai.", 13, color=MUTED, justify="center").pack(expand=True, padx=20, pady=20)
        else:
            self.style = PillTabs(head, list(GOOGLE_TILES), width=300, height=44, command=self._style, bg=WHITE,
                                  icons=["pin", "layers"], size=11)
            self.style.pack(side="right")
            self.map = tkintermapview.TkinterMapView(box, width=300, height=120, corner_radius=16)
            self.map.pack(fill="both", expand=True)
            self.map.set_tile_server(GOOGLE_TILES["Peta"], max_zoom=21)
            self.map.set_position(*DEFAULT_CENTER)
            self.map.set_zoom(13)
            try:  # jangan ada zoom tak sengaja dari klik ganda
                self.map.canvas.unbind("<Double-Button-1>")
            except Exception:  # noqa: BLE001
                pass
            calm_map(self.map)  # nyaman untuk touchpad
            self.map.add_right_click_menu_command(label="📍 Ambil koordinat titik ini", command=self._pick_coord, pass_coords=True)
        self.detail = label(mc, "Klik penanda pada peta untuk melihat detail UMKM.", 12, color=TEXT, wraplength=1000, justify="left", anchor="w")
        self.detail.pack(fill="x", padx=16, pady=(2, 2))
        self.legend = ctk.CTkFrame(mc, fg_color="transparent", width=1, height=1)
        self.legend.pack(fill="x", padx=12, pady=(0, 12))

        # ---------- 2) TAMPILAN PETA, FILTER, PENCARIAN KOORDINAT
        cc = card(sc)
        cc.pack(fill="x", padx=10, pady=(0, 12))
        # ----- baris atas: Tampilan Peta (empat ubin memanjang ke samping)
        tp = ctk.CTkFrame(cc, fg_color="transparent")
        tp.pack(fill="x", padx=14, pady=(12, 0))
        pill_title(tp, "🗺️  Tampilan Peta", 300).pack(anchor="w", pady=(0, 6))
        self._tiles_host = ctk.CTkFrame(tp, fg_color="transparent", height=78)
        self._tiles_host.pack(fill="x", padx=2)
        self._tiles_host.pack_propagate(False)
        self._tiles_w, self._tiles_job = 0, None
        self.mode = None
        self._build_tiles(900)
        self._tiles_host.bind("<Configure>", lambda _e: self._tiles_later(), add="+")
        label(tp, "Pilih mode untuk mengubah tampilan peta di atas.", 11, color=MUTED).pack(anchor="w", padx=4, pady=(6, 0))

        # ----- baris bawah: Pencarian Koordinat (kiri) bersebelahan dengan Filter Peta (kanan)
        bt = ctk.CTkFrame(cc, fg_color="transparent")
        bt.pack(fill="x", padx=14, pady=(10, 12))
        bt.grid_columnconfigure(0, weight=1, uniform="pcol")
        bt.grid_columnconfigure(1, weight=1, uniform="pcol")
        colL = ctk.CTkFrame(bt, fg_color="transparent")
        colL.grid(row=0, column=0, sticky="new", padx=(0, 10))
        colR = ctk.CTkFrame(bt, fg_color="transparent")
        colR.grid(row=0, column=1, sticky="new", padx=(10, 0))

        pill_title(colL, "🔎  Pencarian Koordinat", 300).pack(anchor="w", pady=(0, 6))
        cg = ctk.CTkFrame(colL, fg_color="transparent")
        cg.pack(fill="x", padx=2)
        cg.grid_columnconfigure((0, 1), weight=1, uniform="cg")
        self.q_loc = entry(cg, "Alamat / nama tempat (butuh internet)", 100)
        self.q_loc.grid(row=0, column=0, columnspan=2, sticky="ew")
        h1 = ctk.CTkFrame(cg, fg_color="transparent", height=46)
        h1.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        WideButton(h1, "🔎  Cari Koordinat", self.find_coord, "primary", 46).pack(fill="x")
        self.lat, self.lon = entry(cg, "Latitude", 100), entry(cg, "Longitude", 100)
        self.lat.grid(row=2, column=0, sticky="ew", padx=(0, 4), pady=(14, 0))
        self.lon.grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=(14, 0))
        h2 = ctk.CTkFrame(cg, fg_color="transparent", height=46)
        h2.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        WideButton(h2, "📍  Tampilkan Titik", self.show_point, "ok", 46).pack(fill="x")
        self.info = label(colL, "Tip: klik kanan pada peta untuk mengambil koordinat titik itu.", 11, color=MUTED, wraplength=420, justify="left")
        self.info.pack(anchor="w", padx=4, pady=(8, 0))

        # ----- kolom kanan: Filter Peta
        pill_title(colR, "⇅  Filter Peta", 300).pack(anchor="w", pady=(0, 6))
        self.search = SearchBox(colR, "Cari nama usaha / pemilik / alamat", 100)
        self.search.pack(fill="x", padx=2, pady=(0, 10))
        self.search.bind("<KeyRelease>", lambda e: self.load())
        fr = ctk.CTkFrame(colR, fg_color="transparent")
        fr.pack(fill="x", padx=2)
        fr.grid_columnconfigure((0, 1), weight=1, uniform="fr")
        self.f_kat = combo(fr, [ALL], 100, lambda _v: self.load(), caption="Kategori usaha", icon="🏷️")
        self.f_kec = combo(fr, [ALL], 100, self._kec_changed, caption="Kecamatan", icon="📍")
        self.f_kel = combo(fr, [ALL], 100, lambda _v: self.load(), caption="Kelurahan", icon="🏘️")
        self.f_st = combo(fr, [ALL, "Aktif", "Tidak Aktif"], 100, lambda _v: self.load(), caption="Status", icon="✅")
        self.f_kat.grid(row=0, column=0, sticky="ew", padx=(0, 6), pady=(0, 10))
        self.f_kec.grid(row=0, column=1, sticky="ew", padx=(6, 0), pady=(0, 10))
        self.f_kel.grid(row=1, column=0, sticky="ew", padx=(0, 6))
        self.f_st.grid(row=1, column=1, sticky="ew", padx=(6, 0))
        br = ctk.CTkFrame(colR, fg_color="transparent")
        br.pack(fill="x", padx=2, pady=(16, 0))
        br.grid_columnconfigure((0, 1, 2), weight=1, uniform="br")
        for i, (txt, cmd, kd) in enumerate((("🔄  Perbarui Peta", self.refresh_map, "teal"), ("🌐  Buka di Browser", self.open_browser, "violet"),
                                             ("↺  Reset Filter", self.reset, "amber"))):
            hb = ctk.CTkFrame(br, fg_color="transparent", height=46)
            hb.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0 if i == 2 else 4))
            WideButton(hb, txt, cmd, kd, 46, size=12).pack(fill="x")

        # ---------- 3) TABEL DAFTAR UMKM di bawah (gulir halaman ke bawah)
        tc = card(sc)
        tc.pack(fill="x", padx=10, pady=(0, 12))
        tabs = self.tabsbar = ctk.CTkFrame(tc, fg_color="transparent")
        tabs.pack(fill="x", padx=14, pady=(14, 4))
        self._tbl_open = True
        self.view = PillTabs(tabs, ["Daftar UMKM", "Jumlah per Wilayah"], width=440, height=46, command=self._swap, bg=WHITE,
                             icons=["pin", "layers"], size=11)
        self.view.pack(side="left")
        self.tbl_btn = button(tabs, "▾  Sembunyikan Tabel", self._toggle_table, "sky", 210, height=44)
        self.tbl_btn.pack(side="right")
        self.hint = label(tc, "💡  Klik satu baris = peta bergeser ke UMKM itu   •   klik dua kali = perbesar peta", 12, "bold", "#4B4780",
                          wraplength=1000, justify="left", anchor="w")
        self.hint.pack(fill="x", padx=18, pady=(4, 8))
        self.host = ctk.CTkFrame(tc, fg_color="transparent", width=1, height=1)
        self.host.pack(fill="x", padx=10, pady=(0, 12))
        self.w1, self.tree = table(self.host, [("nama", "Nama Usaha", 200), ("kat", "Kategori", 110), ("kec", "Kecamatan", 110),
                                               ("lat", "Latitude", 90), ("lon", "Longitude", 90)], 8)
        self.w2, self.tree2 = table(self.host, [("wil", "Wilayah", 260), ("jml", "Jumlah UMKM", 120)], 3)
        self.w1.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", self._row_select)
        self.tree.bind("<Double-1>", lambda e: self.focus_selected())
        self.after(800, self._poll)

    # ------------------------------------------------------------ data
    def refresh(self):
        self.kat, self.kec = db.opts("kategori"), db.opts("kecamatan")
        set_combo(self.f_kat, [ALL] + list(self.kat))
        set_combo(self.f_kec, [ALL] + list(self.kec))
        self._kec_changed(None, reload=False)
        self.load()

    def _build_tiles(self, width):
        """Ubin mode peta selebar kolomnya (kanvas memakai piksel asli, jadi dibuat ulang bila lebar kolom berubah)."""
        cur = self.mode.get() if self.mode is not None else db.setting("peta_mode", "Marker")
        if cur not in MODES:
            cur = "Marker"
        if self.mode is not None:
            self.mode.destroy()
        self.mode = ModeTiles(self._tiles_host, [("Marker", "pin"), ("Cluster", "cluster"), ("Heatmap", "heat"), ("Per Kategori", "tag")], width,
                              command=self._mode_click, cols=4, th=78, gap=10)
        self.mode.set(cur)
        self.mode.pack(anchor="w")
        self._tiles_w = width

    def _tiles_later(self):
        if self._tiles_job is not None:
            try:
                self.after_cancel(self._tiles_job)
            except Exception:  # noqa: BLE001
                pass
        self._tiles_job = self.after(120, self._tiles_fit)

    def _tiles_fit(self):
        self._tiles_job = None
        try:
            w = self._tiles_host.winfo_width() - 4
            if w >= 360 and abs(w - self._tiles_w) > 6:
                self._build_tiles(w)
        except Exception:  # noqa: BLE001
            pass

    def _kec_changed(self, _v, reload=True):
        self.kel = db.opts("kelurahan", "kecamatan_id", self.kec.get(self.f_kec.get())) if self.f_kec.get() != ALL else db.opts("kelurahan")
        set_combo(self.f_kel, [ALL] + list(self.kel), keep=False)
        self.f_kel.set(ALL)
        if reload:
            self.load()

    def _filtered(self):
        g = lambda cb, d: d.get(cb.get())
        return db.list_umkm(self.search.get().strip(), g(self.f_kat, self.kat), g(self.f_kec, self.kec), g(self.f_kel, self.kel),
                            None if self.f_st.get() == ALL else self.f_st.get())

    def load(self):
        self.rows = self._filtered()
        self._byid = {r["id"]: r for r in self.rows}
        self.count.configure(text=f"{len(self.rows)} UMKM sesuai filter")
        fill(self.tree, [(r["id"], (r["nama_usaha"], r["kategori"] or "-", r["kecamatan"] or "-",
                                    "-" if r["latitude"] is None else f"{r['latitude']:.6f}",
                                    "-" if r["longitude"] is None else f"{r['longitude']:.6f}"), ()) for r in self.rows])
        c = Counter(r["kecamatan"] or "-" for r in self.rows)
        fill(self.tree2, [(i, (k, v), ()) for i, (k, v) in enumerate(c.most_common())])
        # tabel ditampilkan penuh (tanpa gulir sendiri) supaya roda mouse menggulir halaman
        self.tree.configure(height=max(3, min(len(self.rows), 60)))
        self.tree2.configure(height=max(3, min(len(c), 40)))
        self._schedule()

    def reset(self):
        self.search.delete(0, "end")
        self._extra = None
        self._hidden.clear()
        for cb in (self.f_kat, self.f_kec, self.f_kel, self.f_st):
            cb.set(ALL)
        self._kec_changed(None)

    def _toggle_table(self):
        self._tbl_open = not self._tbl_open
        if self._tbl_open:
            self.host.pack(fill="x", padx=10, pady=(0, 12), after=self.hint)
        else:
            self.host.pack_forget()
        self.tbl_btn.configure(text="▾  Sembunyikan Tabel" if self._tbl_open else "▴  Tampilkan Tabel")

    def _swap(self, v):
        if not self._tbl_open:
            self._toggle_table()
        a, b = (self.w1, self.w2) if v == "Daftar UMKM" else (self.w2, self.w1)
        b.pack_forget()
        a.pack(fill="x")

    def _scroll_top(self):
        """Gulir halaman kembali ke atas agar peta langsung terlihat."""
        try:
            self.sc._parent_canvas.yview_moveto(0)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------ peta
    def _style(self, v):
        if self.map is not None:
            self.map.set_tile_server(GOOGLE_TILES[v], max_zoom=21)

    def _mode_click(self, _v):
        if self.map is None:
            return self.open_browser()
        self._rkey = None
        self._schedule(fit=False)

    def refresh_map(self):
        if self.map is None:
            return self.open_browser()
        self._schedule(fit=True)

    def _schedule(self, fit=True, focus=None, goto_extra=False):
        if self.map is None:
            return
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(250, lambda: self.draw_map(fit, focus, goto_extra))

    def _poll(self):
        """Klaster dihitung ulang saat level zoom berubah (peta Google tidak memberi event zoom)."""
        try:
            if not self.winfo_exists():
                return
            try:
                if self.map is not None and self.winfo_ismapped() and self.mode.get() == "Cluster" and round(self.map.zoom) != self._rkey:
                    self.draw_map(fit=False)
            except Exception:  # noqa: BLE001
                pass
            self.after(500, self._poll)
        except tk.TclError:
            pass

    def _pin(self, r, circle, outside):
        self.map.set_marker(r["latitude"], r["longitude"], marker_color_circle=circle, marker_color_outside=outside,
                            command=lambda _m, rid=r["id"]: self.on_pick(rid))

    def draw_map(self, fit=True, focus=None, goto_extra=False):
        self._job = None
        m = self.map
        if m is None or not self.winfo_exists():
            return
        m.delete_all_marker()
        self._pts = [r for r in self.rows if r["latitude"] is not None and r["longitude"] is not None]
        mode = self.mode.get()
        shown = [r for r in self._pts if mode != "Per Kategori" or (r["kategori"] or "-") not in self._hidden]
        self._legend(mode)
        z = m.zoom
        if mode == "Cluster":
            self._rkey = round(z)
            cell = 360 / (2 ** max(round(z), 1)) * 0.16
            groups = {}
            for r in shown:
                groups.setdefault((int(r["latitude"] // cell), int(r["longitude"] // cell)), []).append(r)
            for g in groups.values():
                if len(g) == 1:
                    self._pin(g[0], "#FFFFFF", g[0]["warna"])
                else:
                    la, lo = sum(x["latitude"] for x in g) / len(g), sum(x["longitude"] for x in g) / len(g)
                    ids = [x["id"] for x in g]
                    m.set_marker(la, lo, icon=_cluster_icon(len(g)), command=lambda _m, ids=ids: self.on_cluster(ids))
        elif mode == "Heatmap":
            rad = 0.0063  # ± 700 m
            dens = [sum(1 for b in shown if (a["latitude"] - b["latitude"]) ** 2 + (a["longitude"] - b["longitude"]) ** 2 <= rad * rad) for a in shown]
            top = max(dens, default=1)
            for a, n in zip(shown, dens):
                k = n / top
                self._pin(a, "#FFFFFF", "#22C55E" if k < 0.34 else "#F59E0B" if k < 0.67 else "#EF4444")
        else:
            for r in shown:
                self._pin(r, "#FFFFFF", r["warna"])
        if self._extra:
            m.set_marker(self._extra[0], self._extra[1], text=self._extra[2], text_color="#B91C1C", font=(FONT, 10, "bold"),
                         marker_color_circle="#FFFFFF", marker_color_outside="#DC2626")
        if focus and focus in self._byid and self._byid[focus]["latitude"] is not None:
            f = self._byid[focus]
            m.set_position(f["latitude"], f["longitude"])
            m.set_zoom(17)
            self.on_pick(focus)
        elif goto_extra and self._extra:
            m.set_position(self._extra[0], self._extra[1])
            m.set_zoom(17)
        elif fit:
            self._fit(self._pts)

    def _fit(self, pts):
        m = self.map
        try:
            if not pts:
                m.set_position(*DEFAULT_CENTER)
                m.set_zoom(13)
            elif len(pts) == 1:
                m.set_position(pts[0]["latitude"], pts[0]["longitude"])
                m.set_zoom(16)
            else:
                la, lo = [p["latitude"] for p in pts], [p["longitude"] for p in pts]
                m.fit_bounding_box((max(la) + 0.003, min(lo) - 0.003), (min(la) - 0.003, max(lo) + 0.003))
        except Exception:  # noqa: BLE001
            m.set_position(*DEFAULT_CENTER)
            m.set_zoom(13)

    def _legend(self, mode):
        for w in self.legend.winfo_children():
            w.destroy()
        if mode == "Heatmap":
            label(self.legend, "Warna penanda = kepadatan UMKM sekitar (radius ± 700 m):  hijau = jarang,  oranye = sedang,  merah = padat.",
                  11, color=MUTED, wraplength=820, justify="left").pack(anchor="w")
            return
        if mode == "Cluster":
            label(self.legend, "Angka pada lingkaran = jumlah UMKM yang berdekatan. Klik lingkaran untuk melihat daftarnya (peta tidak ikut ter-zoom).",
                  11, color=MUTED, wraplength=820, justify="left").pack(anchor="w")
            return
        cats = Counter((r["kategori"] or "-", r["warna"]) for r in self._pts)
        for i, ((nama, warna), n) in enumerate(sorted(cats.items())):
            if mode == "Per Kategori":
                var = tk.BooleanVar(value=nama not in self._hidden)
                w = ctk.CTkCheckBox(self.legend, text=f"{nama} ({n})", variable=var, fg_color=warna, hover_color=warna, border_color=warna,
                                    checkbox_width=18, checkbox_height=18, font=font(11), text_color=TEXT,
                                    command=lambda nm=nama, v=var: self._toggle(nm, v))
            else:
                w = ctk.CTkFrame(self.legend, fg_color="transparent")
                label(w, "●", 14, color=warna).pack(side="left")
                label(w, f" {nama} ({n})", 11, color=TEXT).pack(side="left")
            w.grid(row=i // 6, column=i % 6, sticky="w", padx=6, pady=1)

    def _toggle(self, nama, var):
        (self._hidden.discard if var.get() else self._hidden.add)(nama)
        self.draw_map(fit=False)

    # ------------------------------------------------------------ interaksi
    def on_pick(self, rid, move=False):
        r = self._byid.get(rid)
        if not r:
            return
        self.detail.configure(text=(
            f"🏪 {r['nama_usaha']}  —  {r['kategori'] or '-'}  •  {r['kecamatan'] or '-'}, {r['kelurahan'] or '-'}\n"
            f"👤 {r['pemilik']}    📞 {r['telepon'] or '-'}    ✅ {r['status'] or '-'}\n"
            f"📌 {r['alamat'] or '-'}"
            + ("" if r["latitude"] is None else f"    ({r['latitude']:.6f}, {r['longitude']:.6f})")))
        self._sync = True
        try:
            self.tree.selection_set(str(rid))
            self.tree.see(str(rid))
        except tk.TclError:
            pass
        self.after(150, lambda: setattr(self, "_sync", False))
        if move and self.map is not None and r["latitude"] is not None:
            self.map.set_position(r["latitude"], r["longitude"])

    def on_cluster(self, ids):
        names = [self._byid[i]["nama_usaha"] for i in ids if i in self._byid]
        extra = f", dan {len(names) - 6} lainnya" if len(names) > 6 else ""
        self.detail.configure(text=f"📍 {len(names)} UMKM berdekatan: " + ", ".join(names[:6]) + extra +
                              "\nPerbesar peta (scroll / tombol +) untuk memisahkan penandanya.")

    def _row_select(self, _e=None):
        if self._sync:
            return
        i = selected_id(self.tree)
        if i:
            r = self._byid.get(i)
            if r and r["latitude"] is None:
                return toast(self, "UMKM ini belum memiliki koordinat.", "warn")
            self.on_pick(i, move=True)
            self._scroll_top()

    def focus_selected(self):
        i = selected_id(self.tree)
        if i:
            self.focus_umkm(i)

    def focus_umkm(self, uid):
        """Pusatkan & perbesar peta pada satu UMKM (filter di-reset bila UMKM itu tersaring)."""
        if uid not in self._byid:
            self.reset()
        r = self._byid.get(uid)
        if r is None or r["latitude"] is None:
            return toast(self, "UMKM ini belum memiliki koordinat.", "warn")
        if self.map is None:
            return open_single(db.get_umkm(uid))
        self._scroll_top()
        self._schedule(fit=False, focus=uid)

    def open_browser(self):
        if not any(r["latitude"] is not None for r in self.rows) and not self._extra:
            return toast(self, "Tidak ada UMKM untuk ditampilkan.", "warn")
        try:
            open_map(build_map(self.rows, self.mode.get(), extra=self._extra))
            db.log("Buka peta", f"Browser, mode {self.mode.get()}, {len(self.rows)} UMKM")
        except Exception as e:  # noqa: BLE001
            toast(self, f"Gagal membuat peta: {e}", "err")

    def _pick_coord(self, coords):
        self.lat.delete(0, "end"), self.lon.delete(0, "end")
        self.lat.insert(0, f"{coords[0]:.6f}")
        self.lon.insert(0, f"{coords[1]:.6f}")
        self.info.configure(text="Koordinat diambil dari klik kanan pada peta. Tekan “Tampilkan Titik Koordinat” untuk menandai.")

    def find_coord(self):
        qs = self.q_loc.get().strip()
        if not qs:
            return toast(self, "Isi alamat atau nama tempat dahulu.", "warn")
        self.info.configure(text="Mencari koordinat...")

        def done(res, err):
            if err or not res:
                self.info.configure(text="Tidak ditemukan / tidak ada koneksi internet.")
                return
            self.lat.delete(0, "end"), self.lon.delete(0, "end")
            self.lat.insert(0, f"{res[0]:.6f}")
            self.lon.insert(0, f"{res[1]:.6f}")
            self.info.configure(text=res[2])
        run_async(self, lambda: geocode(qs), done)

    def show_point(self):
        try:
            la, lo = float(self.lat.get().replace(",", ".")), float(self.lon.get().replace(",", "."))
            assert db.BOUNDS[0] <= la <= db.BOUNDS[1] and db.BOUNDS[2] <= lo <= db.BOUNDS[3]
        except (ValueError, AssertionError):
            return toast(self, "Koordinat tidak valid atau di luar Kota Pematangsiantar.", "err")
        self._extra = (la, lo, self.q_loc.get().strip() or "Titik koordinat")
        if self.map is None:
            return self.open_browser()
        self._schedule(fit=False, goto_extra=True)


# ======================================================================
# BAGIAN: kategori
# ======================================================================
import re
from collections import defaultdict
import customtkinter as ctk
from tkinter import colorchooser

GROUPS = ["Skala Usaha", "Status Operasional", "Tahun Berdiri", "Jumlah Tenaga Kerja", "Wilayah Usaha (Kecamatan)"]


def group_key(r, mode):
    if mode == "Skala Usaha":
        return r["skala"]
    if mode == "Status Operasional":
        return r["status"]
    if mode == "Tahun Berdiri":
        t = r["tahun_berdiri"]
        return f"{t // 5 * 5}–{t // 5 * 5 + 4}" if t else "-"
    if mode == "Jumlah Tenaga Kerja":
        k = r["jumlah_karyawan"] or 0
        return "0–4 orang (Mikro)" if k < 5 else "5–19 orang (Kecil)" if k < 20 else "20–99 orang (Menengah)" if k < 100 else "100+ orang"
    return r["kecamatan"] or "-"


class KategoriPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Kategori & Klasifikasi", "Kelola kategori usaha dan lihat pengelompokan UMKM")
        tabs = FancyTabs(self, ["Kategori Usaha", "Klasifikasi Tambahan"], icons=["tag", "layers"])
        tabs.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        t1, t2 = tabs.add("Kategori Usaha"), tabs.add("Klasifikasi Tambahan")
        w, self.tree = table(t1, [("nama", "Nama Kategori", 250), ("warna", "Warna", 120), ("jml", "Jumlah UMKM", 120)], 12)
        w.pack(fill="both", expand=True, pady=(4, 8))
        bar = ctk.CTkFrame(t1, fg_color="transparent")
        bar.pack(fill="x")
        label(bar, "Penambahan/pengubahan/penghapusan kategori khusus administrator.", 11, color=MUTED).pack(side="left")
        for t, k, c in (("🗑 Hapus", "danger", self.delete), ("✏️ Ubah", "amber", self.edit), ("＋ Tambah", "teal", self.add)):
            button(bar, t, c, k, 110).pack(side="right", padx=3)
        top = ctk.CTkFrame(t2, fg_color="transparent")
        top.pack(fill="x", pady=6)
        self.mode = combo(top, GROUPS, 300, lambda v: self.load_groups(), caption="Kelompokkan berdasarkan", icon="🧩")
        self.mode.pack(side="left")
        w2, self.tree2 = table(t2, [("g", "Kelompok", 260), ("n", "Jumlah UMKM", 110), ("a", "Rata-rata Omzet", 160), ("k", "Total Tenaga Kerja", 150)], 12)
        w2.pack(fill="both", expand=True, pady=6)

    def refresh(self):
        rows = db.q("SELECT k.id,k.nama,k.warna,COUNT(u.id) n FROM kategori k LEFT JOIN umkm u ON u.kategori_id=k.id GROUP BY k.id ORDER BY k.nama")
        fill(self.tree, [(r["id"], (r["nama"], r["warna"], r["n"]), ()) for r in rows])
        for r in rows:  # beri warna pada teks kolom
            self.tree.tag_configure(f"c{r['id']}", foreground=r["warna"])
            self.tree.item(str(r["id"]), tags=(f"c{r['id']}",))
        self.load_groups()

    def load_groups(self):
        g = defaultdict(list)
        for r in db.list_umkm():
            g[group_key(r, self.mode.get())].append(r)
        fill(self.tree2, [(i, (k, len(v), fmt_rp(sum(x["omzet"] or 0 for x in v) / len(v)), sum(x["jumlah_karyawan"] or 0 for x in v)), ())
                          for i, (k, v) in enumerate(sorted(g.items()))])

    def _admin(self):
        if not db.is_admin():
            toast(self, "Hanya administrator yang dapat mengelola kategori.", "err")
        return db.is_admin()

    def add(self):
        self._admin() and KategoriDialog(self)

    def edit(self):
        i = selected_id(self.tree)
        if not self._admin():
            return
        if not i:
            return toast(self, "Pilih kategori terlebih dahulu.", "warn")
        KategoriDialog(self, db.q("SELECT * FROM kategori WHERE id=?", (i,))[0])

    def delete(self):
        i = selected_id(self.tree)
        if not self._admin():
            return
        if not i:
            return toast(self, "Pilih kategori terlebih dahulu.", "warn")
        n = db.q("SELECT COUNT(*) c FROM umkm WHERE kategori_id=?", (i,))[0]["c"]
        if n:
            return toast(self, f"Tidak dapat dihapus: dipakai {n} UMKM.", "err")
        nama = db.q("SELECT nama FROM kategori WHERE id=?", (i,))[0]["nama"]
        if confirm(f"Hapus kategori '{nama}'?"):
            db.ex("DELETE FROM kategori WHERE id=?", (i,))
            db.log("Hapus kategori", nama)
            toast(self, "Kategori dihapus.")
            self.refresh()


class KategoriDialog(ctk.CTkToplevel):
    def __init__(self, page, data=None):
        super().__init__(page)
        self.page, self.data = page, data
        self.title("Ubah Kategori" if data else "Tambah Kategori")
        self.configure(fg_color=BG)
        root = page.winfo_toplevel()
        fit_window(self, 440, 340, root)
        self.transient(root)
        self.after(200, lambda: self.winfo_exists() and self.grab_set())
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(side="bottom", fill="x")
        body = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, padx=2, pady=(2, 0))
        label(body, "Nama kategori *", 12, "bold").pack(anchor="w", padx=24, pady=(22, 2))
        self.nama = entry(body, "", 350)
        self.nama.pack(padx=24)
        label(body, "Warna penanda (hex) *", 12, "bold").pack(anchor="w", padx=24, pady=(12, 2))
        r = ctk.CTkFrame(body, fg_color="transparent")
        r.pack(anchor="w", padx=24)
        self.warna = entry(r, "#10B981", 200)
        self.warna.pack(side="left")
        self.sw = ctk.CTkLabel(r, text="", width=36, height=36, corner_radius=8, fg_color="#64748B")
        self.sw.pack(side="left", padx=8)
        button(r, "Pilih", self.pick, "ghost", 70).pack(side="left")
        self.err = label(body, "", 12, color=DANGER)
        self.err.pack(anchor="w", padx=24, pady=6)
        button(foot, "💾 Simpan", self.save, "teal", 350).pack(padx=24, pady=(4, 16))
        if data:
            self.nama.insert(0, data["nama"])
            self.warna.insert(0, data["warna"])
            self.sw.configure(fg_color=data["warna"])

    def pick(self):
        c = colorchooser.askcolor(parent=self, title="Pilih warna")[1]
        if c:
            self.warna.delete(0, "end")
            self.warna.insert(0, c.upper())
            self.sw.configure(fg_color=c)

    def save(self):
        n, w = self.nama.get().strip(), self.warna.get().strip()
        if not n:
            return self.err.configure(text="Nama kategori wajib diisi.")
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", w):
            return self.err.configure(text="Warna harus format hex, contoh #10B981.")
        dup = db.q("SELECT id FROM kategori WHERE nama=? COLLATE NOCASE AND id<>?", (n, (self.data or {"id": 0})["id"]))
        if dup:
            return self.err.configure(text="Nama kategori sudah ada.")
        if self.data:
            db.ex("UPDATE kategori SET nama=?,warna=? WHERE id=?", (n, w, self.data["id"]))
            db.log("Ubah kategori", n)
        else:
            db.ex("INSERT INTO kategori(nama,warna) VALUES(?,?)", (n, w))
            db.log("Tambah kategori", n)
        toast(self.page, "Kategori disimpan.")
        self.page.refresh()
        self.destroy()


# ======================================================================
# BAGIAN: wilayah
# ======================================================================
import sqlite3
import customtkinter as ctk

LEVELS = [("provinsi", "Provinsi", None, "kabupaten"), ("kabupaten", "Kabupaten/Kota", "provinsi_id", "kecamatan"),
          ("kecamatan", "Kecamatan", "kabupaten_id", "kelurahan"), ("kelurahan", "Kelurahan", "kecamatan_id", None)]


class Column(ctk.CTkFrame):
    def __init__(self, master, page, idx):
        super().__init__(master, fg_color="transparent")
        self.page, self.idx = page, idx
        self.table, self.title, self.pcol, self.child = LEVELS[idx]
        self.parent_id = None
        c = card(self)
        c.pack(fill="both", expand=True)
        label(c, self.title, 15, "bold", NAVY).pack(anchor="w", padx=14, pady=(12, 0))
        self.cnt = label(c, "", 11, color=MUTED)
        self.cnt.pack(anchor="w", padx=14)
        w, self.tree = table(c, [("nama", "Nama", 160)], 14)
        w.pack(fill="both", expand=True, padx=10, pady=8)
        self.tree.bind("<<TreeviewSelect>>", lambda e: page.on_select(idx))
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(pady=(0, 12))
        button(r, "＋", self.add, "teal", 44).pack(side="left", padx=2)
        button(r, "✏️", self.edit, "primary", 44).pack(side="left", padx=2)
        button(r, "🗑", self.delete, "danger", 44).pack(side="left", padx=2)

    def load(self, parent_id=None):
        self.parent_id = parent_id
        if self.pcol:
            rows = db.q(f"SELECT id,nama FROM {self.table} WHERE {self.pcol}=? ORDER BY nama", (parent_id,)) if parent_id else []
        else:
            rows = db.q(f"SELECT id,nama FROM {self.table} ORDER BY nama")
        fill(self.tree, [(r["id"], (r["nama"],), ()) for r in rows])
        self.cnt.configure(text=f"{len(rows)} data")

    def sel(self):
        return selected_id(self.tree)

    def add(self):
        if self.pcol and not self.parent_id:
            return toast(self, f"Pilih {LEVELS[self.idx - 1][1]} terlebih dahulu.", "warn")
        n = ask_text(self, f"Tambah {self.title}", f"Nama {self.title}:")
        if not n:
            return
        try:
            if self.pcol:
                db.ex(f"INSERT INTO {self.table}({self.pcol},nama) VALUES(?,?)", (self.parent_id, n))
            else:
                db.ex(f"INSERT INTO {self.table}(nama) VALUES(?)", (n,))
        except sqlite3.IntegrityError:
            return toast(self, "Nama sudah ada pada wilayah induk yang sama.", "err")
        db.log(f"Tambah {self.title}", n)
        toast(self, f"{self.title} ditambahkan.")
        self.load(self.parent_id)

    def edit(self):
        i = self.sel()
        if not db.is_admin():
            return toast(self, "Hanya administrator yang dapat mengubah wilayah.", "err")
        if not i:
            return toast(self, "Pilih data terlebih dahulu.", "warn")
        old = db.q(f"SELECT nama FROM {self.table} WHERE id=?", (i,))[0]["nama"]
        n = ask_text(self, f"Ubah {self.title}", f"Nama {self.title}:", old)
        if not n or n == old:
            return
        try:
            db.ex(f"UPDATE {self.table} SET nama=? WHERE id=?", (n, i))
        except sqlite3.IntegrityError:
            return toast(self, "Nama sudah ada.", "err")
        db.log(f"Ubah {self.title}", f"{old} → {n}")
        toast(self, "Perubahan disimpan.")
        self.load(self.parent_id)

    def delete(self):
        i = self.sel()
        if not db.is_admin():
            return toast(self, "Hanya administrator yang dapat menghapus wilayah.", "err")
        if not i:
            return toast(self, "Pilih data terlebih dahulu.", "warn")
        if self.child and db.q(f"SELECT COUNT(*) c FROM {self.child} WHERE {self.table}_id=?", (i,))[0]["c"]:
            return toast(self, "Tidak dapat dihapus: masih memiliki wilayah di bawahnya.", "err")
        if db.q(f"SELECT COUNT(*) c FROM umkm WHERE {self.table}_id=?", (i,))[0]["c"]:
            return toast(self, "Tidak dapat dihapus: dipakai oleh data UMKM.", "err")
        nama = db.q(f"SELECT nama FROM {self.table} WHERE id=?", (i,))[0]["nama"]
        if confirm(f"Hapus {self.title} '{nama}'?"):
            db.ex(f"DELETE FROM {self.table} WHERE id=?", (i,))
            db.log(f"Hapus {self.title}", nama)
            toast(self, "Data dihapus.")
            self.load(self.parent_id)
            self.page.on_select(self.idx)


class WilayahPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Manajemen Wilayah", "Pilih wilayah pada kolom kiri untuk melihat wilayah di bawahnya")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        body.grid_rowconfigure(0, weight=1)
        self.cols = []
        for i in range(4):
            body.grid_columnconfigure(i, weight=1, uniform="w")
            c = Column(body, self, i)
            c.grid(row=0, column=i, sticky="nsew", padx=6)
            self.cols.append(c)

    def refresh(self):
        self.cols[0].load()
        for c in self.cols[1:]:
            c.load(None)

    def on_select(self, idx):
        if idx >= 3:
            return
        sel = self.cols[idx].sel()
        self.cols[idx + 1].load(sel)
        for c in self.cols[idx + 2:]:
            c.load(None)


# ======================================================================
# BAGIAN: laporan
# ======================================================================
import io
import os
import sys
import subprocess
import tempfile
from collections import Counter, defaultdict
from datetime import datetime
from xml.sax.saxutils import escape
import customtkinter as ctk
from tkinter import filedialog
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage

KINDS = ["Laporan Seluruh UMKM", "Laporan per Kategori", "Laporan per Kecamatan", "Laporan per Status Usaha",
         "Laporan Persebaran UMKM", "Laporan Statistik Keseluruhan"]
C_NAVY, C_TEAL = colors.HexColor("#1A1040"), colors.HexColor("#FF4FB0")
ST = getSampleStyleSheet()
CELL = ParagraphStyle("cell", parent=ST["Normal"], fontSize=8, leading=10)
H2 = ParagraphStyle("h2", parent=ST["Heading2"], textColor=colors.HexColor("#6D28D9"), fontSize=12, spaceBefore=10, spaceAfter=4)
TITLE = ParagraphStyle("t", parent=ST["Title"], textColor=colors.HexColor("#5B21B6"), fontSize=17, alignment=0, spaceAfter=2)
SUB = ParagraphStyle("s", parent=ST["Normal"], textColor=colors.HexColor("#64748B"), fontSize=9)


def open_file(path, do_print=False):
    """Buka (atau cetak) file memakai aplikasi bawaan sistem."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path, "print" if do_print else "open")  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:  # noqa: BLE001
        if do_print:
            open_file(path)


class NumberedCanvas(rl_canvas.Canvas):
    """Canvas yang menambahkan nomor halaman 'Halaman x dari y'."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._saved)
        for st in self._saved:
            self.__dict__.update(st)
            w = self._pagesize[0]
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.grey)
            self.drawString(1.5 * cm, 0.9 * cm, "SIP-UMKM - Sistem Informasi Pemetaan UMKM")
            self.drawRightString(w - 1.5 * cm, 0.9 * cm, f"Halaman {self._pageNumber} dari {n}")
            super().showPage()
        super().save()


def _kop(c, doc):
    """Kop laporan bergaya cerah: latar gradien lembut, pita warna-warni, lencana logo, judul berwarna."""
    w, h = doc.pagesize
    HH = 2.6 * cm
    c.saveState()
    # latar gradien lembut (biru muda -> lavender -> merah muda)
    p = c.beginPath()
    p.rect(0, h - HH, w, HH)
    c.clipPath(p, stroke=0, fill=0)
    c.linearGradient(0, h, w, h - HH, [colors.HexColor("#E0F2FE"), colors.HexColor("#EDE9FE"), colors.HexColor("#FCE7F3")], (0, 0.55, 1))
    # lingkaran dekoratif lembut
    c.setFillColor(colors.Color(1, 1, 1, alpha=0.55))
    c.circle(w - 1.2 * cm, h - 0.2 * cm, 2.2 * cm, fill=1, stroke=0)
    c.setFillColor(colors.Color(0.65, 0.55, 0.98, alpha=0.16))
    c.circle(w - 4.6 * cm, h - 2.4 * cm, 1.5 * cm, fill=1, stroke=0)
    c.setFillColor(colors.Color(1, 0.31, 0.69, alpha=0.12))
    c.circle(w * 0.55, h - 0.1 * cm, 1.1 * cm, fill=1, stroke=0)
    c.restoreState()

    c.saveState()
    # pita gradien warna-warni di tepi atas & bawah header
    for y0, hh, cols in ((h - 0.22 * cm, 0.22 * cm, ("#7C3AED", "#FF4FB0", "#FF9A3C")), (h - HH - 0.12 * cm, 0.12 * cm, ("#22D3EE", "#7C3AED", "#FF4FB0"))):
        c.saveState()
        pp = c.beginPath()
        pp.rect(0, y0, w, hh)
        c.clipPath(pp, stroke=0, fill=0)
        c.linearGradient(0, y0, w, y0, [colors.HexColor(x) for x in cols], (0, 0.55, 1))
        c.restoreState()
    c.restoreState()

    c.saveState()
    # lencana logo
    cx, cy = 2.5 * cm, h - 1.45 * cm
    c.setFillColor(colors.HexColor("#DDD2FA"))
    c.circle(cx + 0.06 * cm, cy - 0.06 * cm, 0.95 * cm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#7C3AED"))
    c.circle(cx, cy, 0.95 * cm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#FF4FB0"))
    c.circle(cx, cy, 0.78 * cm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 13)
    c.drawCentredString(cx, cy - 0.17 * cm, "SIP")
    # teks judul
    c.setFillColor(colors.HexColor("#4C1D95"))
    c.setFont("Helvetica-Bold", 19)
    c.drawString(3.9 * cm, h - 1.3 * cm, "SIP-UMKM")
    c.setFillColor(colors.HexColor("#6D5BD0"))
    c.setFont("Helvetica", 10)
    inst = (db.setting("instansi") or "").strip()
    c.drawString(3.9 * cm, h - 1.9 * cm, (inst or "Sistem Informasi Pemetaan UMKM \u2014 Kota Pematangsiantar")[:95])
    alamat = " | ".join(x for x in ((db.setting("alamat_instansi") or "").strip(), (db.setting("kontak_instansi") or "").strip()) if x)
    if alamat:
        c.setFont("Helvetica", 7.5)
        c.drawString(3.9 * cm, h - 2.3 * cm, alamat[:120])
    # kapsul tanggal cetak
    stamp = "Dicetak: " + datetime.now().strftime("%d-%m-%Y %H:%M")
    c.setFont("Helvetica-Bold", 8)
    tw = c.stringWidth(stamp, "Helvetica-Bold", 8)
    bx, by, bw, bh = w - 1.5 * cm - tw - 0.8 * cm, h - 1.75 * cm, tw + 0.8 * cm, 0.62 * cm
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#C4B5FD"))
    c.setLineWidth(0.8)
    c.roundRect(bx, by, bw, bh, bh / 2, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#7C3AED"))
    c.drawString(bx + 0.4 * cm, by + 0.2 * cm, stamp)
    c.restoreState()


def _doc(path, portrait=False):
    size = A4 if portrait else landscape(A4)
    return SimpleDocTemplate(path, pagesize=size, leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=3.4 * cm, bottomMargin=1.8 * cm,
                             title="Laporan SIP-UMKM", author=db.current_user()["nama"])


def _head(title, sub):
    return [Paragraph(escape(title), TITLE),
            Paragraph(f"{escape(sub)}<br/>Tanggal pembuatan: {datetime.now().strftime('%d-%m-%Y %H:%M')} &nbsp;•&nbsp; "
                      f"Dibuat oleh: {escape(db.current_user()['nama'])}", SUB), Spacer(1, 10)]


def _p(t):
    return Paragraph(escape(str(t if t not in (None, "") else "-")), CELL)


def _tbl(data, widths, header=True, align_right=()):
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    s = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#CBD5E1")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
         ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
         ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")])]
    if header:
        s += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#7C3AED")), ("LINEBELOW", (0, 0), (-1, 0), 1.5, C_TEAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, 0), 8)]
    s += [("ALIGN", (c, 1), (c, -1), "RIGHT") for c in align_right]
    t.setStyle(TableStyle(s))
    return t


def _umkm_table(rows, coords=False):
    head = ["No", "Kode", "Nama Usaha", "Pemilik", "Kategori", "Kecamatan", "Latitude" if coords else "Skala", "Longitude" if coords else "Status", "Omzet/Bulan"]
    data = [head]
    for i, r in enumerate(rows, 1):
        a = (f"{r['latitude']:.6f}" if r["latitude"] is not None else "-", f"{r['longitude']:.6f}" if r["longitude"] is not None else "-") if coords else (r["skala"], r["status"])
        data.append([i, r["kode"], _p(r["nama_usaha"]), _p(r["pemilik"]), _p(r["kategori"]), _p(r["kecamatan"]), a[0], a[1], fmt_rp(r["omzet"])])
    if len(data) == 1:
        data.append(["", "", "Tidak ada data", "", "", "", "", "", ""])
    return _tbl(data, [1 * cm, 2.2 * cm, 5.2 * cm, 3.8 * cm, 3 * cm, 3.2 * cm, 2.4 * cm, 2.4 * cm, 3.3 * cm], align_right=(8,))


def _img(fn, width=12.5 * cm):
    fig = fn()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150)
    buf.seek(0)
    return RLImage(buf, width=width, height=width * fig.get_figheight() / fig.get_figwidth())


def _rows(kind, value):
    rows = db.list_umkm()
    key = {"Laporan per Kategori": "kategori", "Laporan per Kecamatan": "kecamatan", "Laporan per Status Usaha": "status"}.get(kind)
    if key and value != ALL:
        rows = [r for r in rows if r[key] == value]
    return rows, key


def filter_values(kind):
    if kind == "Laporan per Kategori":
        return [ALL] + list(db.opts("kategori"))
    if kind == "Laporan per Kecamatan":
        return [ALL] + list(db.opts("kecamatan"))
    if kind == "Laporan per Status Usaha":
        return [ALL, "Aktif", "Tidak Aktif"]
    return [ALL]


def generate_report(kind, value, path):
    rows, key = _rows(kind, value)
    sub = f"Ringkasan: {len(rows)} UMKM" + (f" • Filter: {value}" if key and value != ALL else "")
    story = _head(kind, sub)
    if kind == "Laporan Statistik Keseluruhan":
        n = len(rows) or 1
        data = [["Indikator", "Nilai"], ["Total UMKM", len(rows)], ["UMKM aktif", sum(r["status"] == "Aktif" for r in rows)],
                ["UMKM tidak aktif", sum(r["status"] != "Aktif" for r in rows)], ["Total tenaga kerja", sum(r["jumlah_karyawan"] or 0 for r in rows)],
                ["Rata-rata karyawan", f"{sum(r['jumlah_karyawan'] or 0 for r in rows) / n:.1f}"],
                ["Total modal usaha", fmt_rp(sum(r["modal"] or 0 for r in rows))], ["Rata-rata omzet/bulan", fmt_rp(sum(r["omzet"] or 0 for r in rows) / n)]]
        story += [_tbl(data, [9 * cm, 7 * cm], align_right=(1,)), Spacer(1, 12)]
        for a, b in ((fig_kategori, fig_status), (fig_wilayah, fig_skala), (fig_growth, fig_omzet)):
            story += [Table([[_img(a), _img(b)]], colWidths=[13 * cm, 13 * cm]), Spacer(1, 6)]
    elif kind == "Laporan Persebaran UMKM":
        c = Counter((r["kecamatan"] or "-", r["kelurahan"] or "-") for r in rows)
        data = [["Kecamatan", "Kelurahan", "Jumlah UMKM"]] + [[k, l, v] for (k, l), v in sorted(c.items())]
        story += [Paragraph("Jumlah UMKM per Wilayah", H2), _tbl(data, [8 * cm, 8 * cm, 4 * cm], align_right=(2,)), Spacer(1, 8),
                  _img(fig_persebaran, 17 * cm), Paragraph("Daftar UMKM beserta titik koordinat", H2), _umkm_table(rows, True)]
    elif key and value == ALL:
        g = defaultdict(list)
        for r in rows:
            g[r[key] or "-"].append(r)
        for k, items in sorted(g.items()):
            story += [Paragraph(f"{escape(str(k))} — {len(items)} UMKM", H2), _umkm_table(items)]
    else:
        story.append(_umkm_table(rows))
    _doc(path).build(story, onFirstPage=_kop, onLaterPages=_kop, canvasmaker=NumberedCanvas)
    return path


def generate_profile(uid, path):
    u = db.get_umkm(uid)
    story = _head("Profil UMKM", f"{u['kode']} — {u['nama_usaha']}")
    foto = os.path.join(db.FOTO_DIR, u["foto"]) if u.get("foto") else None
    if foto and os.path.exists(foto):
        try:
            story += [RLImage(foto, width=7 * cm, height=5 * cm, kind="proportional"), Spacer(1, 8)]
        except Exception:  # noqa: BLE001
            pass

    def block(title, items):
        return [Paragraph(title, H2), _tbl([[Paragraph(f"<b>{k}</b>", CELL), _p(v)] for k, v in items], [5 * cm, 12.5 * cm], header=False)]
    story += block("Identitas Usaha", [("Nama usaha", u["nama_usaha"]), ("Kategori", u["kategori"]), ("Jenis produk", u["jenis_produk"]),
                                       ("Tahun berdiri", u["tahun_berdiri"]), ("Jumlah karyawan", u["jumlah_karyawan"]), ("Status", u["status"])])
    story += block("Identitas Pemilik", [("Nama pemilik", u["pemilik"]), ("NIK", mask_nik(u["nik"])), ("Telepon", u["telepon"])])
    story += block("Informasi Lokasi", [("Alamat", u["alamat"]), ("Kelurahan", u["kelurahan"]), ("Kecamatan", u["kecamatan"]), ("Kabupaten/Kota", u["kabupaten"]),
                                        ("Provinsi", u["provinsi"]), ("Koordinat", f"{u['latitude']}, {u['longitude']}")])
    story += block("Informasi Ekonomi", [("Modal usaha", fmt_rp(u["modal"])), ("Omzet per bulan", fmt_rp(u["omzet"])), ("Skala usaha", u["skala"])])
    story += block("Deskripsi", [("Keterangan", u["deskripsi"])])
    _doc(path, True).build(story, onFirstPage=_kop, onLaterPages=_kop, canvasmaker=NumberedCanvas)
    return path


class LaporanPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Laporan & Cetak", "Buat laporan PDF, cetak, dan ekspor data")
        c = card(self)
        c.pack(fill="x", padx=26, pady=6)
        label(c, "Laporan Data UMKM", 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 8))
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=20)
        self.kind = combo(r, KINDS, 300, self._kind, caption="Jenis laporan", icon="📑")
        self.val = combo(r, [ALL], 240, caption="Filter", icon="⇅")
        self.kind.grid(row=0, column=0)
        self.val.grid(row=0, column=1, padx=12)
        self.info = label(c, "", 12, color=MUTED)
        self.info.pack(anchor="w", padx=20, pady=8)
        b = ctk.CTkFrame(c, fg_color="transparent")
        b.pack(anchor="w", padx=20, pady=(0, 18))
        for t, k, cmd in (("📄 Buat PDF", "teal", self.pdf), ("🖨 Cetak", "primary", self.print), ("📗 Ekspor Excel", "ok", lambda: self.export("xlsx")),
                          ("📑 Ekspor CSV", "sky", lambda: self.export("csv"))):
            button(b, t, cmd, k, 140).pack(side="left", padx=(0, 8))
        c2 = card(self)
        c2.pack(fill="x", padx=26, pady=10)
        label(c2, "Cetak Profil UMKM", 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 8))
        r2 = ctk.CTkFrame(c2, fg_color="transparent")
        r2.pack(fill="x", padx=20, pady=(0, 18))
        self.pick = combo(r2, [""], 440, caption="Pilih UMKM", icon="🏪")
        self.pick.pack(side="left")
        button(r2, "📄 PDF Profil", self.profile, "teal", 130).pack(side="left", padx=10, anchor="s")
        button(r2, "🖨 Cetak", lambda: self.profile(True), "primary", 110).pack(side="left", anchor="s")
        self.map = {}

    def refresh(self):
        self.map = {f"{r['kode']} — {r['nama_usaha']}": r["id"] for r in db.list_umkm(order="Nama A-Z")}
        set_combo(self.pick, list(self.map))
        self._kind()

    def _kind(self, _v=None):
        set_combo(self.val, filter_values(self.kind.get()), keep=False)
        self.val.configure(state="readonly" if len(filter_values(self.kind.get())) > 1 else "disabled")
        self.info.configure(text=f"{len(_rows(self.kind.get(), ALL)[0])} UMKM tersedia dalam database.")

    def _build(self, path):
        generate_report(self.kind.get(), self.val.get() or ALL, path)
        db.log("Buat laporan", f"{self.kind.get()} / {self.val.get()}")

    def pdf(self):
        p = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"{self.kind.get().replace(' ', '_')}.pdf", filetypes=[("PDF", "*.pdf")])
        if p:
            try:
                self._build(p)
                toast(self, "Laporan PDF berhasil dibuat.")
                open_file(p)
            except Exception as e:  # noqa: BLE001
                toast(self, f"Gagal membuat PDF: {e}", "err")

    def print(self):
        p = os.path.join(tempfile.gettempdir(), "sipumkm_cetak.pdf")
        try:
            self._build(p)
            open_file(p, True)
            toast(self, "Laporan dikirim ke printer / penampil PDF.")
        except Exception as e:  # noqa: BLE001
            toast(self, f"Gagal mencetak: {e}", "err")

    def profile(self, do_print=False):
        uid = self.map.get(self.pick.get())
        if not uid:
            return toast(self, "Pilih UMKM terlebih dahulu.", "warn")
        p = os.path.join(tempfile.gettempdir(), "sipumkm_profil.pdf") if do_print else filedialog.asksaveasfilename(
            defaultextension=".pdf", initialfile="Profil_UMKM.pdf", filetypes=[("PDF", "*.pdf")])
        if p:
            try:
                generate_profile(uid, p)
                db.log("Cetak profil", self.pick.get())
                open_file(p, do_print)
                toast(self, "Profil UMKM dibuat.")
            except Exception as e:  # noqa: BLE001
                toast(self, f"Gagal: {e}", "err")

    def export(self, fmt):
        rows = _rows(self.kind.get(), self.val.get() or ALL)[0]
        p = filedialog.asksaveasfilename(defaultextension=f".{fmt}", initialfile=f"data_umkm.{fmt}",
                                         filetypes=[("Excel", "*.xlsx")] if fmt == "xlsx" else [("CSV", "*.csv")])
        if p:
            try:
                (export_excel if fmt == "xlsx" else export_csv)(p, rows)
                db.log(f"Ekspor {fmt.upper()}", f"{len(rows)} data")
                toast(self, f"{len(rows)} data berhasil diekspor.")
            except Exception as e:  # noqa: BLE001
                toast(self, f"Gagal ekspor: {e}", "err")


# ======================================================================
# BAGIAN: import_export
# ======================================================================
import re
from datetime import datetime
import pandas as pd
import customtkinter as ctk
from tkinter import filedialog

COLS = [("Nama Usaha", "nama_usaha"), ("Pemilik", "pemilik"), ("NIK", "nik"), ("Telepon", "telepon"), ("Alamat", "alamat"),
        ("Provinsi", "provinsi"), ("Kabupaten/Kota", "kabupaten"), ("Kecamatan", "kecamatan"), ("Kelurahan", "kelurahan"),
        ("Kategori", "kategori"), ("Jenis Produk", "jenis_produk"), ("Tahun Berdiri", "tahun_berdiri"), ("Jumlah Karyawan", "jumlah_karyawan"),
        ("Modal", "modal"), ("Omzet per Bulan", "omzet"), ("Status", "status"), ("Latitude", "latitude"), ("Longitude", "longitude"),
        ("Deskripsi", "deskripsi")]
REQUIRED = ["nama_usaha", "pemilik", "alamat", "kategori", "kecamatan", "kelurahan", "latitude", "longitude"]


def _frame(rows):
    out = []
    for r in rows:
        d = {h: r.get(k) for h, k in COLS}
        if not db.is_admin():
            d["NIK"] = None
        out.append(d)
    return pd.DataFrame(out, columns=[h for h, _ in COLS])


def export_csv(path, rows):
    _frame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def export_excel(path, rows):
    from openpyxl import load_workbook
    from openpyxl.styles import PatternFill, Font
    _frame(rows).to_excel(path, index=False, sheet_name="UMKM")
    wb = load_workbook(path)
    ws = wb.active
    for c in ws[1]:
        c.fill, c.font = PatternFill("solid", fgColor="2A1458"), Font(bold=True, color="FFFFFF")
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = min(max(len(str(c.value or "")) for c in col) + 3, 40)
    ws.freeze_panes = "A2"
    wb.save(path)


def export_template(path):
    ex = {"Nama Usaha": "Contoh Usaha", "Pemilik": "Nama Pemilik", "Telepon": "081200000000", "Alamat": "Jl. Contoh No. 1",
          "Provinsi": "Sumatera Utara", "Kabupaten/Kota": "Kota Pematangsiantar", "Kecamatan": "Siantar Barat", "Kelurahan": "Proklamasi", "Kategori": "Kuliner",
          "Jenis Produk": "Makanan", "Tahun Berdiri": 2020, "Jumlah Karyawan": 3, "Modal": 10000000, "Omzet per Bulan": 15000000,
          "Status": "Aktif", "Latitude": 2.957, "Longitude": 99.054, "Deskripsi": "Contoh"}
    pd.DataFrame([ex], columns=[h for h, _ in COLS]).to_excel(path, index=False)


def read_file(path):
    df = pd.read_csv(path, dtype=str, encoding="utf-8-sig") if path.lower().endswith(".csv") else pd.read_excel(path, dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    return df.fillna("")


def _num(s, as_int=False):
    s = re.sub(r"[^\d.\-]", "", str(s).replace(",", "."))
    if s in ("", "-", "."):
        raise ValueError
    return int(float(s)) if as_int else float(s)


def validate(df):
    """Return list of (dict_data | None, pesan). Pesan 'OK' bila valid."""
    cats = {k.lower(): v for k, v in db.opts("kategori").items()}
    seen = {(r["nama_usaha"].lower(), r["pemilik"].lower()) for r in db.q("SELECT nama_usaha,pemilik FROM umkm")}
    missing = [h for h, k in COLS if k in REQUIRED and h not in df.columns]
    if missing:
        return [(None, "Kolom wajib tidak ditemukan: " + ", ".join(missing))]
    out = []
    for _, row in df.iterrows():
        g = lambda h: str(row.get(h, "")).strip()
        d, errs = {k: g(h) for h, k in COLS}, []
        for h, k in COLS:
            if k in REQUIRED and not d[k]:
                errs.append(f"{h} kosong")
        for k, as_int in (("tahun_berdiri", True), ("jumlah_karyawan", True), ("modal", False), ("omzet", False), ("latitude", False), ("longitude", False)):
            try:
                d[k] = _num(d[k], as_int) if d[k] or k in REQUIRED else (datetime.now().year if k == "tahun_berdiri" else 0)
            except ValueError:
                errs.append(f"{k.replace('_', ' ')} bukan angka")
        if not errs:
            if not (db.BOUNDS[0] <= d["latitude"] <= db.BOUNDS[1] and db.BOUNDS[2] <= d["longitude"] <= db.BOUNDS[3]):
                errs.append("koordinat di luar Kota Pematangsiantar")
            if not 1900 <= d["tahun_berdiri"] <= datetime.now().year:
                errs.append("tahun berdiri tidak valid")
        if d["kategori"] and d["kategori"].lower() not in cats:
            errs.append(f"kategori '{d['kategori']}' tidak dikenal")
        if d["nik"] and not re.fullmatch(r"\d{16}", d["nik"]):
            errs.append("NIK harus 16 digit")
        if d["telepon"] and not re.fullmatch(r"[0-9+\-\s]{8,16}", d["telepon"]):
            errs.append("telepon tidak valid")
        d["status"] = "Tidak Aktif" if d["status"].lower().replace(" ", "") in ("tidakaktif", "nonaktif") else "Aktif"
        key = (d["nama_usaha"].lower(), d["pemilik"].lower())
        if key in seen and d["nama_usaha"]:
            errs.append("duplikat (nama usaha + pemilik sudah ada)")
        seen.add(key)
        out.append((None if errs else d, "OK" if not errs else "; ".join(errs), d))
    return out


def insert_valid(items):
    cats = {k.lower(): v for k, v in db.opts("kategori").items()}
    n = 0
    for d, _msg, _raw in items:
        if not d:
            continue
        p = db.get_or_create("provinsi", d["provinsi"] or "Tidak diketahui")
        kb = db.get_or_create("kabupaten", d["kabupaten"] or "Tidak diketahui", "provinsi_id", p)
        kc = db.get_or_create("kecamatan", d["kecamatan"], "kabupaten_id", kb)
        kl = db.get_or_create("kelurahan", d["kelurahan"], "kecamatan_id", kc)
        d.update(provinsi_id=p, kabupaten_id=kb, kecamatan_id=kc, kelurahan_id=kl, kategori_id=cats[d["kategori"].lower()], foto=None,
                 nik=d["nik"] or None)
        db.save_umkm(d)
        n += 1
    return n


class ImportExportPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Import & Ekspor Data", "Impor dari Excel/CSV dengan preview dan validasi")
        c = card(self)
        c.pack(fill="x", padx=26, pady=6)
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(fill="x", padx=20, pady=16)
        label(r, "Ekspor semua data:", 13, "bold", NAVY).pack(side="left", padx=(0, 12))
        button(r, "📗 Excel (.xlsx)", lambda: self.export("xlsx"), "teal", 150).pack(side="left", padx=4)
        button(r, "📑 CSV (.csv)", lambda: self.export("csv"), "primary", 140).pack(side="left", padx=4)
        button(r, "📋 Unduh Template Impor", self.template, "ghost", 200).pack(side="left", padx=4)
        c2 = card(self)
        c2.pack(fill="both", expand=True, padx=26, pady=6)
        r2 = ctk.CTkFrame(c2, fg_color="transparent")
        r2.pack(fill="x", padx=20, pady=(16, 6))
        label(r2, "Impor data:", 13, "bold", NAVY).pack(side="left", padx=(0, 12))
        button(r2, "📂 Pilih File & Preview", self.choose, "teal", 190).pack(side="left")
        self.btn = button(r2, "✅ Impor Data Valid", self.do_import, "ok", 170, state="disabled")
        self.btn.pack(side="left", padx=8)
        self.sum = label(r2, "", 12, color=MUTED)
        self.sum.pack(side="left", padx=8)
        w, self.tree = table(c2, [("no", "Baris", 50), ("nama", "Nama Usaha", 200), ("pem", "Pemilik", 140), ("kat", "Kategori", 100),
                                  ("kec", "Kecamatan", 110), ("st", "Hasil Validasi", 380)], 12)
        w.pack(fill="both", expand=True, padx=20, pady=(6, 16))
        self.items = []

    def export(self, fmt):
        rows = db.list_umkm()
        p = filedialog.asksaveasfilename(defaultextension=f".{fmt}", initialfile=f"data_umkm.{fmt}",
                                         filetypes=[("Excel", "*.xlsx")] if fmt == "xlsx" else [("CSV", "*.csv")])
        if p:
            try:
                (export_excel if fmt == "xlsx" else export_csv)(p, rows)
                db.log(f"Ekspor {fmt.upper()}", f"{len(rows)} data")
                toast(self, f"{len(rows)} data diekspor.")
            except Exception as e:  # noqa: BLE001
                toast(self, f"Gagal ekspor: {e}", "err")

    def template(self):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="template_impor_umkm.xlsx", filetypes=[("Excel", "*.xlsx")])
        if p:
            export_template(p)
            toast(self, "Template disimpan.")

    def choose(self):
        p = filedialog.askopenfilename(filetypes=[("Excel / CSV", "*.xlsx *.csv")])
        if not p:
            return
        try:
            self.items = validate(read_file(p))
        except Exception as e:  # noqa: BLE001
            return toast(self, f"File tidak dapat dibaca: {e}", "err")
        if len(self.items) == 1 and self.items[0][0] is None and self.items[0][1].startswith("Kolom"):
            self.items = [(None, self.items[0][1], {})]
        ok = sum(1 for d, *_ in self.items if d)
        rows = []
        for i, (d, msg, raw) in enumerate(self.items, 2):
            raw = raw or {}
            rows.append((i, (i, raw.get("nama_usaha", ""), raw.get("pemilik", ""), raw.get("kategori", ""), raw.get("kecamatan", ""), msg), () if d else ("bad",)))
        fill(self.tree, rows)
        self.sum.configure(text=f"{ok} valid, {len(self.items) - ok} bermasalah (tidak akan diimpor)")
        self.btn.configure(state="normal" if ok else "disabled")

    def do_import(self):
        n = insert_valid(self.items)
        db.log("Impor data", f"{n} UMKM berhasil diimpor")
        toast(self, f"{n} UMKM berhasil diimpor.")
        self.items = []
        fill(self.tree, [])
        self.sum.configure(text="")
        self.btn.configure(state="disabled")


# ======================================================================
# BAGIAN: backup
# ======================================================================
import os
import shutil
import sqlite3
from datetime import datetime
import customtkinter as ctk
from tkinter import filedialog


def make_backup(path=None, auto=False):
    """Salin database ke file backup memakai API backup SQLite (aman saat database terbuka)."""
    os.makedirs(db.BACKUP_DIR, exist_ok=True)
    if not path:
        path = os.path.join(db.BACKUP_DIR, f"{'auto' if auto else 'backup'}_{datetime.now():%Y%m%d_%H%M%S}.db")
    src, dst = sqlite3.connect(db.DB_PATH), sqlite3.connect(path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    if auto:  # simpan 5 backup otomatis terakhir
        try:
            keep = max(1, int(db.setting("backup_simpan", "5")))
        except ValueError:
            keep = 5
        olds = sorted(f for f in os.listdir(db.BACKUP_DIR) if f.startswith("auto_"))
        for f in olds[:-keep]:
            os.remove(os.path.join(db.BACKUP_DIR, f))
    return path


def restore_backup(path):
    c = sqlite3.connect(path)
    try:
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        c.close()
    if not {"umkm", "users", "kategori"} <= names:
        raise ValueError("File bukan database SIP-UMKM yang valid.")
    make_backup(auto=False)  # cadangan pengaman sebelum menimpa
    shutil.copyfile(path, db.DB_PATH)


class BackupPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Backup & Restore", "Amankan data Anda dan pulihkan bila diperlukan")
        c = card(self)
        c.pack(fill="x", padx=26, pady=6)
        label(c, "Cadangkan & Pulihkan", 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 2))
        label(c, "Backup menyimpan seluruh data (tidak termasuk file foto di folder assets/foto).", 12, color=MUTED).pack(anchor="w", padx=20)
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(anchor="w", padx=20, pady=16)
        button(r, "💾 Backup Sekarang", self.backup, "teal", 180).pack(side="left", padx=(0, 8))
        button(r, "💾 Simpan Backup ke Lokasi Lain", self.backup_as, "primary", 250).pack(side="left", padx=(0, 8))
        button(r, "♻️ Restore dari File", self.restore, "danger", 180).pack(side="left")
        label(self, "Riwayat file backup (folder database/backup)", 13, "bold", NAVY).pack(anchor="w", padx=26, pady=(10, 4))
        w, self.tree = table(self, [("f", "Nama File", 340), ("t", "Waktu", 170), ("s", "Ukuran", 100)], 10)
        w.pack(fill="both", expand=True, padx=26, pady=(0, 16))

    def refresh(self):
        items = []
        if os.path.isdir(db.BACKUP_DIR):
            for i, f in enumerate(sorted(os.listdir(db.BACKUP_DIR), reverse=True)):
                p = os.path.join(db.BACKUP_DIR, f)
                if f.endswith(".db"):
                    items.append((i, (f, datetime.fromtimestamp(os.path.getmtime(p)).strftime("%d-%m-%Y %H:%M:%S"), f"{os.path.getsize(p) / 1024:.0f} KB"), ()))
        fill(self.tree, items)

    def backup(self):
        try:
            p = make_backup()
            db.log("Backup database", os.path.basename(p))
            toast(self, "Backup berhasil dibuat.")
            self.refresh()
        except Exception as e:  # noqa: BLE001
            toast(self, f"Backup gagal: {e}", "err")

    def backup_as(self):
        p = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"sipumkm_{datetime.now():%Y%m%d}.db", filetypes=[("Database", "*.db")])
        if p:
            try:
                make_backup(p)
                db.log("Backup database", p)
                toast(self, "Backup disimpan.")
            except Exception as e:  # noqa: BLE001
                toast(self, f"Backup gagal: {e}", "err")

    def restore(self):
        p = filedialog.askopenfilename(filetypes=[("Database", "*.db *.sqlite *.sqlite3")], initialdir=db.BACKUP_DIR)
        if p and confirm("Restore akan MENIMPA seluruh data saat ini.\n(Backup pengaman dibuat otomatis.)\n\nLanjutkan?"):
            try:
                restore_backup(p)
                db.SESSION["user"] = None
                toast(self, "Restore berhasil. Silakan login ulang.")
                self.after(1200, self.app.show_login)
            except Exception as e:  # noqa: BLE001
                toast(self, f"Restore gagal: {e}", "err")


# ======================================================================
# BAGIAN: pengguna
# ======================================================================
import re
import sqlite3
import customtkinter as ctk


class PenggunaPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Pengguna & Keamanan", "Akun, hak akses, riwayat aktivitas, dan password")
        self.admin = db.is_admin()
        names = ["Pengguna", "Riwayat Aktivitas", "Profil Saya"] if self.admin else ["Profil Saya"]
        tabs = FancyTabs(self, names, icons=["users", "clock", "user"] if self.admin else ["user"])
        tabs.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        if self.admin:
            t1, t2 = tabs.add("Pengguna"), tabs.add("Riwayat Aktivitas")
            w, self.tree = table(t1, [("u", "Username", 140), ("n", "Nama", 200), ("r", "Hak Akses", 110), ("a", "Status", 90), ("c", "Dibuat", 150)], 12)
            w.pack(fill="both", expand=True, pady=(4, 8))
            bar = ctk.CTkFrame(t1, fg_color="transparent")
            bar.pack(fill="x")
            for t, k, c in (("🗑 Hapus", "danger", self.delete), ("🔑 Reset Password", "ghost", self.reset_pw), ("✏️ Ubah", "amber", self.edit), ("＋ Tambah", "teal", self.add)):
                button(bar, t, c, k, 140 if "Reset" in t else 110).pack(side="right", padx=3)
            top = ctk.CTkFrame(t2, fg_color="transparent")
            top.pack(fill="x", pady=4)
            self.q = SearchBox(top, "Cari pengguna / aksi / detail", 400)
            self.q.pack(side="left")
            self.q.bind("<KeyRelease>", lambda e: self.load_log())
            w2, self.tlog = table(t2, [("w", "Waktu", 150), ("u", "Pengguna", 110), ("a", "Aksi", 150), ("d", "Detail", 420)], 12)
            w2.pack(fill="both", expand=True, pady=6)
        t3 = tabs.add("Profil Saya")
        label(t3, "Ganti Password", 15, "bold", NAVY).pack(anchor="w", padx=16, pady=(14, 6))
        self.me = label(t3, "", 12, color=MUTED)
        self.me.pack(anchor="w", padx=16)
        self.pw = [entry(t3, ph, 320, show="•") for ph in ("Password lama", "Password baru (min. 6 karakter)", "Ulangi password baru")]
        for e in self.pw:
            e.pack(anchor="w", padx=16, pady=5)
        self.msg = label(t3, "", 12, color=DANGER)
        self.msg.pack(anchor="w", padx=16)
        button(t3, "💾 Simpan Password", self.change_pw, "teal", 200).pack(anchor="w", padx=16, pady=6)

    def refresh(self):
        u = db.current_user()
        self.me.configure(text=f"Masuk sebagai {u['nama']} ({u['username']}) — hak akses: {u['role']}")
        if self.admin:
            rows = db.q("SELECT * FROM users ORDER BY id")
            fill(self.tree, [(r["id"], (r["username"], r["nama"], r["role"].capitalize(), "Aktif" if r["aktif"] else "Nonaktif", r["created_at"]), ()) for r in rows])
            self.load_log()

    def load_log(self):
        s = f"%{self.q.get().strip()}%"
        rows = db.q("SELECT * FROM aktivitas WHERE username LIKE ? OR aksi LIKE ? OR detail LIKE ? ORDER BY id DESC LIMIT 500", (s, s, s))
        fill(self.tlog, [(r["id"], (r["waktu"], r["username"], r["aksi"], r["detail"]), ()) for r in rows])

    def add(self):
        UserDialog(self)

    def edit(self):
        i = selected_id(self.tree)
        i and UserDialog(self, db.q("SELECT * FROM users WHERE id=?", (i,))[0]) or (not i and toast(self, "Pilih pengguna dahulu.", "warn"))

    def reset_pw(self):
        i = selected_id(self.tree)
        if not i:
            return toast(self, "Pilih pengguna dahulu.", "warn")
        u = db.q("SELECT username FROM users WHERE id=?", (i,))[0]["username"]
        if confirm(f"Reset password '{u}' menjadi 'sipumkm123'?"):
            h, s = db.hash_pw("sipumkm123")
            db.ex("UPDATE users SET password_hash=?,salt=? WHERE id=?", (h, s, i))
            db.log("Reset password", u)
            toast(self, "Password direset ke: sipumkm123")

    def delete(self):
        i = selected_id(self.tree)
        if not i:
            return toast(self, "Pilih pengguna dahulu.", "warn")
        u = db.q("SELECT * FROM users WHERE id=?", (i,))[0]
        if u["id"] == db.current_user()["id"]:
            return toast(self, "Tidak dapat menghapus akun yang sedang dipakai.", "err")
        if u["role"] == "admin" and db.q("SELECT COUNT(*) c FROM users WHERE role='admin' AND aktif=1")[0]["c"] <= 1:
            return toast(self, "Minimal harus ada satu administrator aktif.", "err")
        if confirm(f"Hapus pengguna '{u['username']}'?"):
            db.ex("DELETE FROM users WHERE id=?", (i,))
            db.log("Hapus pengguna", u["username"])
            toast(self, "Pengguna dihapus.")
            self.refresh()

    def change_pw(self):
        old, new, rep = (e.get() for e in self.pw)
        me = db.current_user()
        if not db.authenticate(me["username"], old):
            return self.msg.configure(text="Password lama salah.")
        if len(new) < 6:
            return self.msg.configure(text="Password baru minimal 6 karakter.")
        if new != rep:
            return self.msg.configure(text="Konfirmasi password tidak cocok.")
        h, s = db.hash_pw(new)
        db.ex("UPDATE users SET password_hash=?,salt=? WHERE id=?", (h, s, me["id"]))
        db.log("Ganti password", me["username"])
        for e in self.pw:
            e.delete(0, "end")
        self.msg.configure(text="")
        toast(self, "Password berhasil diganti.")


class UserDialog(ctk.CTkToplevel):
    def __init__(self, page, data=None):
        super().__init__(page)
        self.page, self.data = page, data
        self.title("Ubah Pengguna" if data else "Tambah Pengguna")
        self.configure(fg_color=BG)
        root = page.winfo_toplevel()
        fit_window(self, 440, 540, root)
        self.transient(root)
        self.after(200, lambda: self.winfo_exists() and self.grab_set())
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(side="bottom", fill="x")
        body = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, padx=2, pady=(2, 0))
        self.f = {}
        for k, t in (("username", "Username * (min. 4, huruf/angka/_)"), ("nama", "Nama lengkap *"), ("password", "Password " + ("(kosongkan bila tidak diubah)" if data else "* (min. 6)"))):
            label(body, t, 12, "bold").pack(anchor="w", padx=24, pady=(12, 2))
            self.f[k] = entry(body, "", 350, show="•" if k == "password" else "")
            self.f[k].pack(padx=24)
        label(body, "Hak akses *", 12, "bold").pack(anchor="w", padx=24, pady=(12, 2))
        self.role = combo(body, ["petugas", "admin"], 350)
        self.role.pack(padx=24)
        self.aktif = ctk.CTkSwitch(body, text="Akun aktif", progress_color=TEAL)
        self.aktif.select()
        self.aktif.pack(anchor="w", padx=24, pady=12)
        self.err = label(body, "", 12, color=DANGER, wraplength=350, justify="left")
        self.err.pack(anchor="w", padx=24)
        button(foot, "💾 Simpan", self.save, "teal", 350).pack(padx=24, pady=(6, 16))
        if data:
            self.f["username"].insert(0, data["username"])
            self.f["username"].configure(state="disabled")
            self.f["nama"].insert(0, data["nama"])
            self.role.set(data["role"])
            self.aktif.select() if data["aktif"] else self.aktif.deselect()

    def save(self):
        u, n, p = (self.f[k].get().strip() if k != "password" else self.f[k].get() for k in ("username", "nama", "password"))
        if self.data:
            u = self.data["username"]
        if not re.fullmatch(r"\w{4,}", u):
            return self.err.configure(text="Username min. 4 karakter (huruf, angka, underscore).")
        if not n:
            return self.err.configure(text="Nama lengkap wajib diisi.")
        if (not self.data and len(p) < 6) or (p and len(p) < 6):
            return self.err.configure(text="Password minimal 6 karakter.")
        role, aktif = self.role.get(), int(self.aktif.get())
        try:
            if self.data:
                if self.data["id"] == db.current_user()["id"] and (role != "admin" or not aktif):
                    return self.err.configure(text="Anda tidak dapat menurunkan/menonaktifkan akun sendiri.")
                db.ex("UPDATE users SET nama=?,role=?,aktif=? WHERE id=?", (n, role, aktif, self.data["id"]))
                if p:
                    h, s = db.hash_pw(p)
                    db.ex("UPDATE users SET password_hash=?,salt=? WHERE id=?", (h, s, self.data["id"]))
                db.log("Ubah pengguna", u)
            else:
                h, s = db.hash_pw(p)
                db.ex("INSERT INTO users(username,password_hash,salt,nama,role,aktif,created_at) VALUES(?,?,?,?,?,?,?)", (u, h, s, n, role, aktif, db.now()))
                db.log("Tambah pengguna", u)
        except sqlite3.IntegrityError:
            return self.err.configure(text="Username sudah dipakai.")
        toast(self.page, "Pengguna disimpan.")
        self.page.refresh()
        self.destroy()


# ======================================================================
# BAGIAN: main
# ======================================================================
import time
import traceback
# ======================================================================
# BAGIAN: pembinaan, pengaturan, bantuan
# ======================================================================
import platform
import sys

JENIS_BINA = ["Pelatihan", "Pendampingan", "Kunjungan Lapangan", "Bantuan Modal", "Perizinan / Sertifikasi", "Pemasaran / Promosi", "Lainnya"]
STATUS_BINA = ["Terjadwal", "Selesai", "Dibatalkan"]


def _tgl_ui(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d-%m-%Y")
    except (TypeError, ValueError):
        return iso or ""


class PembinaanPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app, "Pembinaan & Kunjungan", "Catat pelatihan, pendampingan, dan kunjungan ke UMKM binaan")
        db.ensure()
        sm = ctk.CTkFrame(self, fg_color="transparent")
        sm.pack(fill="x", padx=20, pady=(0, 4))
        sm.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="pb")
        self.sum = {}
        for i, (key, ic, col) in enumerate((("Total Kegiatan", "🗂️", "#8B5CF6"), ("Terjadwal", "🗓️", "#2F8BFF"),
                                            ("Selesai", "✅", "#14B88A"), ("Dibatalkan", "⛔", "#FF4FB0"))):
            c, v = stat_card(sm, ic, key, col)
            c.grid(row=0, column=i, sticky="ew", padx=6, pady=4)
            self.sum[key] = v
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=26, pady=(4, 6))
        self.search = SearchBox(bar, "Cari usaha / jenis / keterangan / petugas", 340)
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.refresh())
        self.f_st = combo(bar, [ALL] + STATUS_BINA, 190, lambda _v: self.refresh())
        self.f_st.pack(side="left", padx=10)
        for t, k, cmd in (("🗑 Hapus", "danger", self.delete), ("✏️ Ubah", "amber", self.edit), ("＋ Tambah", "teal", self.add)):
            button(bar, t, cmd, k, 110).pack(side="right", padx=3)
        w, self.tree = table(self, [("tgl", "Tanggal", 100), ("umkm", "Nama Usaha", 220), ("jenis", "Jenis Kegiatan", 170),
                                    ("st", "Status", 100), ("ptg", "Petugas", 140), ("ket", "Keterangan", 300)], 12)
        w.pack(fill="both", expand=True, padx=26, pady=(0, 16))
        self.tree.bind("<Double-1>", lambda e: self.edit())

    def refresh(self):
        s, st = f"%{self.search.get().strip()}%", self.f_st.get()
        rows = db.q("""SELECT b.*, u.nama_usaha FROM pembinaan b JOIN umkm u ON u.id=b.umkm_id
                       WHERE (u.nama_usaha LIKE ? OR b.jenis LIKE ? OR IFNULL(b.keterangan,'') LIKE ? OR IFNULL(b.petugas,'') LIKE ?)
                       AND (?=? OR b.status=?) ORDER BY b.tanggal DESC, b.id DESC""", (s, s, s, s, st, ALL, st))
        fill(self.tree, [(r["id"], (_tgl_ui(r["tanggal"]), r["nama_usaha"], r["jenis"], r["status"], r["petugas"] or "-",
                                    (r["keterangan"] or "").replace("\n", " ")), ("bad",) if r["status"] == "Dibatalkan" else ()) for r in rows])
        cnt = {r["status"]: r["n"] for r in db.q("SELECT status, COUNT(*) n FROM pembinaan GROUP BY status")}
        self.sum["Total Kegiatan"].configure(text=str(sum(cnt.values())))
        for k in STATUS_BINA:
            self.sum[k].configure(text=str(cnt.get(k, 0)))

    def add(self):
        if not db.q("SELECT 1 FROM umkm LIMIT 1"):
            return toast(self, "Belum ada data UMKM. Tambahkan UMKM terlebih dahulu.", "warn")
        PembinaanDialog(self)

    def edit(self):
        i = selected_id(self.tree)
        if not i:
            return toast(self, "Pilih kegiatan terlebih dahulu.", "warn")
        PembinaanDialog(self, db.q("SELECT * FROM pembinaan WHERE id=?", (i,))[0])

    def delete(self):
        i = selected_id(self.tree)
        if not db.is_admin():
            return toast(self, "Hanya administrator yang dapat menghapus kegiatan.", "err")
        if not i:
            return toast(self, "Pilih kegiatan terlebih dahulu.", "warn")
        r = db.q("SELECT b.jenis, u.nama_usaha FROM pembinaan b JOIN umkm u ON u.id=b.umkm_id WHERE b.id=?", (i,))[0]
        if confirm(f"Hapus kegiatan '{r['jenis']}' untuk {r['nama_usaha']}?"):
            db.ex("DELETE FROM pembinaan WHERE id=?", (i,))
            db.log("Hapus pembinaan", f"{r['nama_usaha']} — {r['jenis']}")
            toast(self, "Kegiatan dihapus.")
            self.refresh()


class PembinaanDialog:
    def __init__(self, page, data=None):
        self.page, self.data = page, data
        top = self.top = modal(page, "Ubah Kegiatan" if data else "Tambah Kegiatan", 520, 680)
        foot = ctk.CTkFrame(top, fg_color="transparent")
        foot.pack(side="bottom", fill="x")
        body = ctk.CTkScrollableFrame(top, fg_color="transparent", corner_radius=0)
        body.pack(fill="both", expand=True, padx=2, pady=(2, 0))
        rows = db.q("SELECT id,kode,nama_usaha FROM umkm ORDER BY nama_usaha COLLATE NOCASE")
        self.map = {f"{u['kode'] or '-'}  —  {u['nama_usaha']}": u["id"] for u in rows}
        label(body, "UMKM *", 12, "bold").pack(anchor="w", padx=24, pady=(18, 2))
        self.umkm = combo(body, list(self.map), 420)
        self.umkm.pack(padx=24)
        label(body, "Tanggal kegiatan * (DD-MM-YYYY)", 12, "bold").pack(anchor="w", padx=24, pady=(10, 2))
        self.tgl = entry(body, "20-12-2026", 420)
        self.tgl.pack(padx=24)
        label(body, "Jenis kegiatan *", 12, "bold").pack(anchor="w", padx=24, pady=(10, 2))
        self.jenis = combo(body, JENIS_BINA, 420)
        self.jenis.pack(padx=24)
        label(body, "Status *", 12, "bold").pack(anchor="w", padx=24, pady=(10, 2))
        self.status = combo(body, STATUS_BINA, 420)
        self.status.pack(padx=24)
        label(body, "Keterangan / hasil kegiatan", 12, "bold").pack(anchor="w", padx=24, pady=(10, 2))
        self.ket = ctk.CTkTextbox(body, width=420, height=90, corner_radius=14, border_width=2, border_color=BORDER, fg_color=WHITE, font=font(12))
        self.ket.pack(padx=24)
        self.err = label(body, "", 12, color=DANGER)
        self.err.pack(anchor="w", padx=24, pady=4)
        button(foot, "💾 Simpan", self.save, "teal", 420).pack(padx=24, pady=(4, 16))
        if data:
            for k, v in self.map.items():
                if v == data["umkm_id"]:
                    self.umkm.set(k)
            self.tgl.insert(0, _tgl_ui(data["tanggal"]))
            self.jenis.set(data["jenis"])
            self.status.set(data["status"])
            self.ket.insert("1.0", data["keterangan"] or "")
        else:
            self.tgl.insert(0, datetime.now().strftime("%d-%m-%Y"))

    def save(self):
        uid = self.map.get(self.umkm.get())
        try:
            iso = datetime.strptime(self.tgl.get().strip(), "%d-%m-%Y").strftime("%Y-%m-%d")
        except ValueError:
            return self.err.configure(text="Tanggal harus berformat DD-MM-YYYY, contoh 20-12-2026.")
        if not uid:
            return self.err.configure(text="Pilih UMKM terlebih dahulu.")
        ket = self.ket.get("1.0", "end").strip()
        nama = self.umkm.get().split("—", 1)[-1].strip()
        if self.data:
            db.ex("UPDATE pembinaan SET umkm_id=?,tanggal=?,jenis=?,status=?,keterangan=? WHERE id=?",
                  (uid, iso, self.jenis.get(), self.status.get(), ket, self.data["id"]))
            db.log("Ubah pembinaan", f"{nama} — {self.jenis.get()}")
        else:
            db.ex("INSERT INTO pembinaan(umkm_id,tanggal,jenis,status,keterangan,petugas,created_at) VALUES(?,?,?,?,?,?,?)",
                  (uid, iso, self.jenis.get(), self.status.get(), ket, db.current_user()["nama"], db.now()))
            db.log("Tambah pembinaan", f"{nama} — {self.jenis.get()}")
        toast(self.page, "Kegiatan disimpan.")
        self.page.refresh()
        self.top.destroy()


class PengaturanPage(Page):
    PROFIL = [("instansi", "Nama instansi / dinas", "mis. Dinas Koperasi dan UMKM"), ("alamat_instansi", "Alamat", "Alamat kantor"),
              ("kontak_instansi", "Telepon / email", "mis. (0622) 000000 | email@instansi.go.id"),
              ("pejabat", "Nama pejabat penandatangan", "Nama lengkap"), ("jabatan", "Jabatan / NIP", "mis. Kepala Dinas")]

    def __init__(self, master, app):
        super().__init__(master, app, "Pengaturan", "Atur profil instansi, keamanan, backup, peta, dan pemeliharaan sistem")
        db.ensure()
        sc = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        sc.grid_columnconfigure((0, 1), weight=1, uniform="pg")
        L = ctk.CTkFrame(sc, fg_color="transparent")
        L.grid(row=0, column=0, sticky="new", padx=6)
        R = ctk.CTkFrame(sc, fg_color="transparent")
        R.grid(row=0, column=1, sticky="new", padx=6)

        # ---- Profil instansi
        c = self._card(L, "🏛️  Profil Instansi", "Dipakai pada kop laporan PDF.")
        self.ent = {}
        for key, cap, ph in self.PROFIL:
            label(c, cap, 12, "bold").pack(anchor="w", padx=20, pady=(6, 2))
            self.ent[key] = entry(c, ph, 100)
            self.ent[key].pack(fill="x", padx=20)
        button(c, "💾 Simpan Profil", self.save_profil, "teal", 190).pack(anchor="w", padx=20, pady=(12, 16))

        # ---- Peta
        c = self._card(L, "🗺️  Peta", "Mode tampilan yang dipakai saat menu Pemetaan dibuka.")
        self.peta = combo(c, MODES, 100, caption="Mode tampilan peta awal", icon="🗺️")
        self.peta.pack(fill="x", padx=20)
        button(c, "💾 Simpan", self.save_peta, "teal", 150).pack(anchor="w", padx=20, pady=(12, 16))

        # ---- Keamanan
        c = self._card(R, "🔒  Keamanan & Sesi", "Sesi dikunci otomatis bila tidak ada aktivitas, lalu pengguna harus login ulang.")
        self.sesi = combo(c, ["5", "10", "15", "30", "60"], 100, caption="Kunci sesi setelah (menit tanpa aktivitas)", icon="⏱️")
        self.sesi.pack(fill="x", padx=20)
        button(c, "💾 Simpan", self.save_sesi, "teal", 150).pack(anchor="w", padx=20, pady=(12, 16))

        # ---- Backup
        c = self._card(R, "💾  Backup Otomatis", "Salinan database dibuat otomatis saat aplikasi ditutup.")
        self.auto = ctk.CTkSwitch(c, text="Backup otomatis saat aplikasi ditutup", font=font(12, "bold"), progress_color=VIOLET)
        self.auto.pack(anchor="w", padx=20, pady=(2, 8))
        self.keep = combo(c, ["3", "5", "10", "20"], 100, caption="Jumlah backup otomatis yang disimpan", icon="🗂️")
        self.keep.pack(fill="x", padx=20)
        r = ctk.CTkFrame(c, fg_color="transparent")
        r.pack(anchor="w", padx=20, pady=(12, 16))
        button(r, "💾 Simpan", self.save_backup, "teal", 140).pack(side="left", padx=(0, 8))
        button(r, "📂 Buka Folder Backup", lambda: self._open_folder(db.BACKUP_DIR), "ghost", 220).pack(side="left")

        # ---- Pemeliharaan
        c = self._card(R, "🧰  Pemeliharaan", "Menjaga database tetap ringan dan rapi.")
        self.dbinfo = label(c, "", 12, color=MUTED, justify="left")
        self.dbinfo.pack(anchor="w", padx=20, pady=(0, 6))
        button(c, "🧹 Optimalkan Database", self.optimize, "violet", 230).pack(anchor="w", padx=20, pady=(4, 10))
        self.hari = combo(c, ["30", "90", "180", "365"], 100, caption="Hapus riwayat aktivitas yang lebih lama dari (hari)", icon="🕘")
        self.hari.pack(fill="x", padx=20)
        button(c, "🗑 Hapus Riwayat Lama", self.purge_log, "danger", 230).pack(anchor="w", padx=20, pady=(12, 16))

        # ---- Tentang
        c = card(sc)
        c.grid(row=1, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        label(c, "ℹ️  Tentang Aplikasi", 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 6))
        self.about = label(c, "", 12, color=MUTED, justify="left")
        self.about.pack(anchor="w", padx=20, pady=(0, 16))

    def _card(self, parent, title, sub):
        c = card(parent)
        c.pack(fill="x", pady=6)
        label(c, title, 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 0))
        label(c, sub, 11, color=MUTED, wraplength=400, justify="left").pack(anchor="w", padx=20, pady=(0, 8))
        return c

    def refresh(self):
        for key, _cap, _ph in self.PROFIL:
            self.ent[key].delete(0, "end")
            self.ent[key].insert(0, db.setting(key))
        self.peta.set(db.setting("peta_mode", "Marker") if db.setting("peta_mode", "Marker") in MODES else "Marker")
        self.sesi.set(db.setting("sesi_menit", "15") if db.setting("sesi_menit", "15") in ("5", "10", "15", "30", "60") else "15")
        (self.auto.select if db.setting("backup_otomatis", "1") == "1" else self.auto.deselect)()
        self.keep.set(db.setting("backup_simpan", "5") if db.setting("backup_simpan", "5") in ("3", "5", "10", "20") else "5")
        size = os.path.getsize(db.DB_PATH) / 1024 if os.path.exists(db.DB_PATH) else 0
        n = lambda t: db.q(f"SELECT COUNT(*) c FROM {t}")[0]["c"]  # noqa: E731
        self.dbinfo.configure(text=f"Ukuran database: {size:,.0f} KB   •   Riwayat aktivitas: {n('aktivitas')} baris")
        self.about.configure(text=(f"SIP-UMKM — Sistem Informasi Pemetaan UMKM Kota Pematangsiantar\n"
                                   f"Database: {db.DB_PATH}\n"
                                   f"Data: {n('umkm')} UMKM   •   {n('users')} pengguna   •   {n('pembinaan')} kegiatan pembinaan\n"
                                   f"Python {sys.version.split()[0]}   •   {platform.system()} {platform.release()}"))

    # ------------------------------------------------------------ simpan
    def _only_admin(self):
        if not db.is_admin():
            toast(self, "Hanya administrator yang dapat mengubah pengaturan.", "err")
        return db.is_admin()

    def save_profil(self):
        if self._only_admin():
            for key, _cap, _ph in self.PROFIL:
                db.set_setting(key, self.ent[key].get().strip())
            db.log("Ubah pengaturan", "Profil instansi")
            toast(self, "Profil instansi disimpan. Kop laporan PDF akan memakainya.")

    def save_peta(self):
        if self._only_admin():
            db.set_setting("peta_mode", self.peta.get())
            db.log("Ubah pengaturan", f"Mode peta awal: {self.peta.get()}")
            toast(self, "Pengaturan peta disimpan (berlaku saat aplikasi dibuka kembali).")

    def save_sesi(self):
        if self._only_admin():
            db.set_setting("sesi_menit", self.sesi.get())
            db.log("Ubah pengaturan", f"Kunci sesi {self.sesi.get()} menit")
            toast(self, "Pengaturan sesi disimpan.")

    def save_backup(self):
        if self._only_admin():
            db.set_setting("backup_otomatis", "1" if self.auto.get() else "0")
            db.set_setting("backup_simpan", self.keep.get())
            db.log("Ubah pengaturan", "Backup otomatis")
            toast(self, "Pengaturan backup disimpan.")

    # ------------------------------------------------------------ pemeliharaan
    def _open_folder(self, path):
        try:
            os.makedirs(path, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(path)  # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])
        except Exception as e:  # noqa: BLE001
            toast(self, f"Tidak dapat membuka folder: {e}", "err")

    def optimize(self):
        if not self._only_admin():
            return
        try:
            c = sqlite3.connect(db.DB_PATH)
            try:
                c.execute("VACUUM")
            finally:
                c.close()
            db.log("Pemeliharaan", "Optimalkan database")
            toast(self, "Database dioptimalkan.")
            self.refresh()
        except Exception as e:  # noqa: BLE001
            toast(self, f"Gagal mengoptimalkan: {e}", "err")

    def purge_log(self):
        if not self._only_admin():
            return
        from datetime import timedelta
        cutoff = (datetime.now() - timedelta(days=int(self.hari.get()))).strftime("%Y-%m-%d %H:%M:%S")
        n = db.q("SELECT COUNT(*) c FROM aktivitas WHERE waktu < ?", (cutoff,))[0]["c"]
        if not n:
            return toast(self, "Tidak ada riwayat yang lebih lama dari batas itu.", "warn")
        if confirm(f"Hapus {n} baris riwayat aktivitas yang lebih lama dari {self.hari.get()} hari?"):
            db.ex("DELETE FROM aktivitas WHERE waktu < ?", (cutoff,))
            db.log("Pemeliharaan", f"Hapus {n} riwayat aktivitas lama")
            toast(self, f"{n} baris riwayat dihapus.")
            self.refresh()


class BantuanPage(Page):
    BLOK = [
        ("📘  Panduan Singkat", [
            ("Dashboard", "Ringkasan jumlah UMKM, omzet, dan aktivitas terbaru."),
            ("Data UMKM", "Tambah, ubah, hapus, cari, dan filter data usaha. Isi koordinat agar usaha muncul di peta."),
            ("Pemetaan", "Lihat sebaran UMKM dengan mode Marker, Cluster, Heatmap, atau Per Kategori. Klik kanan pada peta untuk mengambil koordinat."),
            ("Analisis", "Grafik dan statistik yang diambil langsung dari database."),
            ("Laporan", "Cetak laporan PDF daftar UMKM dan profil detail tiap UMKM."),
            ("Pembinaan", "Catat pelatihan, pendampingan, dan kunjungan ke UMKM beserta statusnya."),
            ("Import / Ekspor", "Memasukkan atau mengeluarkan data UMKM dalam bentuk file."),
        ]),
        ("🔑  Hak Akses", [
            ("Administrator", "Dapat membuka semua menu, termasuk Backup & Restore, Pengaturan, kelola pengguna, serta mengubah kategori dan wilayah."),
            ("Petugas", "Bekerja dengan data UMKM, pemetaan, analisis, laporan, dan pembinaan. Tidak dapat membuka Backup & Restore dan Pengaturan."),
        ]),
        ("💡  Tips Penting", [
            ("Backup rutin", "Backup otomatis dibuat saat aplikasi ditutup. Untuk keamanan ekstra, simpan salinan ke flashdisk lewat Backup & Restore."),
            ("Koordinat", "Gunakan Cari Koordinat di menu Pemetaan (butuh internet) atau ketik latitude dan longitude secara manual."),
            ("Sesi terkunci", "Aplikasi mengunci diri bila lama tidak dipakai. Lama waktunya dapat diatur di Pengaturan."),
        ]),
        ("❓  Pertanyaan Umum", [
            ("Peta tidak muncul?", "Pastikan perangkat terhubung ke internet, lalu klik Perbarui Peta. Anda juga dapat memakai tombol Buka di Browser."),
            ("Lupa password?", "Minta administrator memakai Pengguna → Reset Password, lalu segera ganti dengan password baru di tab Profil Saya."),
            ("Data terhapus tidak sengaja?", "Buka Backup & Restore dan pulihkan dari file backup terakhir."),
            ("Mengganti kop laporan?", "Isi Profil Instansi di menu Pengaturan; kop PDF akan memakainya."),
        ]),
    ]

    def __init__(self, master, app):
        super().__init__(master, app, "Bantuan & Panduan", "Cara memakai SIP-UMKM, hak akses, dan pertanyaan yang sering diajukan")
        sc = ctk.CTkScrollableFrame(self, fg_color=BG, corner_radius=0)
        sc.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        sc.grid_columnconfigure((0, 1), weight=1, uniform="bh")
        for i, (judul, items) in enumerate(self.BLOK):
            c = card(sc)
            c.grid(row=i // 2, column=i % 2, sticky="nsew", padx=6, pady=6)
            label(c, judul, 15, "bold", NAVY).pack(anchor="w", padx=20, pady=(16, 6))
            for hd, tx in items:
                label(c, hd, 12, "bold", VIOLET_D).pack(anchor="w", padx=20, pady=(6, 0))
                label(c, tx, 12, color=MUTED, wraplength=400, justify="left").pack(anchor="w", padx=20)
            ctk.CTkFrame(c, fg_color="transparent", height=14).pack()


from datetime import datetime
import customtkinter as ctk
from tkinter import messagebox

IDLE_LIMIT = 15 * 60  # detik: sesi dikunci otomatis bila tidak ada aktivitas
NAV = [("dashboard", "Dashboard", "🏠", DashboardPage, False), ("umkm", "Data UMKM", "🏪", UMKMPage, False),
       ("peta", "Pemetaan", "🗺️", PemetaanPage, False), ("analisis", "Analisis", "📊", AnalisisPage, False),
       ("kategori", "Kategori", "🏷️", KategoriPage, False), ("wilayah", "Wilayah", "📍", WilayahPage, False),
       ("laporan", "Laporan", "📄", LaporanPage, False), ("pembinaan", "Pembinaan", "📋", PembinaanPage, False),
       ("impex", "Import / Ekspor", "🔄", ImportExportPage, False), ("backup", "Backup & Restore", "💾", BackupPage, True),
       ("pengaturan", "Pengaturan", "⚙️", PengaturanPage, True), ("pengguna", "Pengguna", "👥", PenggunaPage, False),
       ("bantuan", "Bantuan", "❓", BantuanPage, False)]


HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]


def _tgl():
    n = datetime.now()
    return f"{HARI[n.weekday()]}, {n.day} {BULAN[n.month - 1]} {n.year}  •  {n:%H:%M}"


NAV_ICON = {"dashboard": "home", "umkm": "store", "peta": "map", "analisis": "chart", "kategori": "tag",
            "wilayah": "pin", "laporan": "doc", "impex": "sync", "backup": "save", "pengguna": "users",
            "pembinaan": "clip", "pengaturan": "gear", "bantuan": "help"}


@lru_cache(maxsize=64)
def _nav_icon(kind, color=(255, 255, 255, 255), size=22):
    """Ikon garis seragam (22x22) digambar sendiri agar semua menu berukuran sama."""
    S = size * 8
    u = S / 100.0
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(int(S * 0.085), 2)
    c = tuple(color)

    def P(*pts):
        return [(x * u, y * u) for x, y in pts]

    def R(x0, y0, x1, y1):
        return [x0 * u, y0 * u, x1 * u, y1 * u]

    def arrow(a, cx=50, cy=50, r=32):
        a = math.radians(a)
        px, py = cx + r * math.cos(a), cy + r * math.sin(a)
        tx, ty, nx, ny = -math.sin(a), math.cos(a), math.cos(a), math.sin(a)
        d.polygon(P((px + tx * 15, py + ty * 15), (px + nx * 13, py + ny * 13), (px - nx * 13, py - ny * 13)), fill=c)

    if kind == "home":
        d.line(P((10, 50), (50, 16), (90, 50)), fill=c, width=w, joint="curve")
        d.line(P((22, 42), (22, 86), (78, 86), (78, 42)), fill=c, width=w, joint="curve")
        d.rounded_rectangle(R(41, 58, 59, 86), radius=3 * u, outline=c, width=w)
    elif kind == "store":
        d.rounded_rectangle(R(10, 16, 90, 38), radius=5 * u, outline=c, width=w)
        d.line(P((18, 38), (18, 86), (82, 86), (82, 38)), fill=c, width=w, joint="curve")
        d.rounded_rectangle(R(40, 56, 60, 86), radius=3 * u, outline=c, width=w)
    elif kind == "map":
        pts = P((10, 22), (36, 12), (64, 22), (90, 12), (90, 78), (64, 88), (36, 78), (10, 88), (10, 22))
        d.line(pts, fill=c, width=w, joint="curve")
        d.line(P((36, 12), (36, 78)), fill=c, width=w)
        d.line(P((64, 22), (64, 88)), fill=c, width=w)
    elif kind == "chart":
        for x0, y0, x1 in ((14, 54, 33), (40, 30, 59), (66, 12, 85)):
            d.rounded_rectangle(R(x0, y0, x1, 88), radius=4 * u, fill=c)
    elif kind == "tag":
        d.line(P((12, 12), (52, 12), (90, 50), (52, 88), (12, 48), (12, 12)), fill=c, width=w, joint="curve")
        d.ellipse(R(24, 24, 38, 38), outline=c, width=w)
    elif kind == "pin":
        d.ellipse(R(26, 12, 74, 60), outline=c, width=w)
        d.line(P((31, 52), (50, 90), (69, 52)), fill=c, width=w, joint="curve")
        d.ellipse(R(42, 28, 58, 44), fill=c)
    elif kind == "doc":
        d.line(P((22, 10), (60, 10), (80, 30), (80, 90), (22, 90), (22, 10)), fill=c, width=w, joint="curve")
        d.line(P((60, 10), (60, 30), (80, 30)), fill=c, width=w, joint="curve")
        d.line(P((36, 54), (66, 54)), fill=c, width=w)
        d.line(P((36, 70), (66, 70)), fill=c, width=w)
    elif kind == "sync":
        d.arc(R(18, 18, 82, 82), start=200, end=330, fill=c, width=w)
        d.arc(R(18, 18, 82, 82), start=20, end=150, fill=c, width=w)
        arrow(330)
        arrow(150)
    elif kind == "save":
        d.rounded_rectangle(R(12, 12, 88, 88), radius=8 * u, outline=c, width=w)
        d.rectangle(R(30, 12, 70, 38), outline=c, width=w)
        d.rectangle(R(28, 58, 72, 88), outline=c, width=w)
    elif kind == "users":
        d.ellipse(R(18, 16, 46, 44), outline=c, width=w)
        d.arc(R(6, 54, 58, 112), start=180, end=360, fill=c, width=w)
        d.ellipse(R(56, 22, 80, 46), outline=c, width=w)
        d.arc(R(52, 58, 92, 112), start=200, end=340, fill=c, width=w)
    elif kind == "gear":
        d.ellipse(R(30, 30, 70, 70), outline=c, width=w)
        d.ellipse(R(43, 43, 57, 57), fill=c)
        for a in range(0, 360, 45):
            ra = math.radians(a)
            d.line(P((50 + 31 * math.cos(ra), 50 + 31 * math.sin(ra)), (50 + 44 * math.cos(ra), 50 + 44 * math.sin(ra))), fill=c, width=int(w * 1.5))
    elif kind == "clip":
        d.rounded_rectangle(R(20, 18, 80, 90), radius=7 * u, outline=c, width=w)
        d.rounded_rectangle(R(36, 8, 64, 26), radius=5 * u, fill=c)
        d.line(P((34, 50), (66, 50)), fill=c, width=w)
        d.line(P((34, 64), (66, 64)), fill=c, width=w)
        d.line(P((34, 78), (54, 78)), fill=c, width=w)
    elif kind == "help":
        d.ellipse(R(10, 10, 90, 90), outline=c, width=w)
        d.arc(R(34, 26, 66, 58), start=180, end=70, fill=c, width=w)
        d.line(P((60, 50), (50, 60), (50, 66)), fill=c, width=w, joint="curve")
        d.ellipse(R(45, 72, 55, 82), fill=c)
    elif kind == "logout":
        d.line(P((44, 14), (16, 14), (16, 86), (44, 86)), fill=c, width=w, joint="curve")
        d.line(P((36, 50), (86, 50)), fill=c, width=w)
        d.line(P((66, 30), (86, 50), (66, 70)), fill=c, width=w, joint="curve")
    return im.resize((size, size), Image.LANCZOS)


class NavButton(tk.Canvas):
    """Item menu sidebar: kapsul gradien yang MELUNCUR melebar saat aktif dan sorotan yang memudar halus saat di-hover."""
    W, H = 262, 44

    def __init__(self, parent, icon, text, command, h=None):
        if h:
            self.H = int(h)
        super().__init__(parent, width=self.W, height=self.H, bg=INK, highlightthickness=0, bd=0, cursor="hand2")
        self._icon, self._text, self._cmd = icon, text, command
        self._active = self._hover = False
        self._pa = self._ph = 0.0          # progres animasi: aktif & hover (0..1)
        self._job = None
        self._imgs = {}
        isz = int(min(30, self.H - 14))
        self._ic_off = ImageTk.PhotoImage(_nav_icon(icon, (200, 225, 255, 255), isz))
        self._ic_on = ImageTk.PhotoImage(_nav_icon(icon, (255, 255, 255, 255), isz))
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False))
        self.bind("<Button-1>", lambda _e: self._cmd())
        self._draw()

    def _act_img(self, w):
        k = ("a", w)
        if k not in self._imgs:
            pil = grad_image(w, self.H, G_NAV, radius=self.H // 2, angle=0)
            self._imgs[k] = ImageTk.PhotoImage(_glossy(pil) if w > self.H * 1.3 else pil)
        return self._imgs[k]

    def _hov_img(self, level):
        k = ("h", level)
        if k not in self._imgs:
            im = grad_image(self.W, self.H, _st("#1C0F3A", "#2B1558"), radius=self.H // 2 - 2, angle=0).copy()
            im.putalpha(im.getchannel("A").point(lambda v: int(v * level / 4)))
            self._imgs[k] = ImageTk.PhotoImage(im)
        return self._imgs[k]

    def _set(self, hover):
        self._hover = hover
        self._go()

    def set_active(self, on):
        self._active = on
        self._go()

    def _go(self):
        if self._job is None:
            self._job = self.after(15, self._tick)

    def _tick(self):
        self._job = None
        try:
            ta, th = (1.0 if self._active else 0.0), (1.0 if self._hover else 0.0)
            self._pa = ta if abs(ta - self._pa) < 0.03 else self._pa + (ta - self._pa) * 0.38
            self._ph = th if abs(th - self._ph) < 0.03 else self._ph + (th - self._ph) * 0.38
            self._draw()
            if self._pa != ta or self._ph != th:
                self._job = self.after(15, self._tick)
        except tk.TclError:
            pass

    def _draw(self):
        self.delete("all")
        if self._ph > 0.05 and self._pa < 0.97:
            self.create_image(0, 0, anchor="nw", image=self._hov_img(max(1, round(self._ph * 4))))
        if self._pa > 0.03:
            e = self._pa
            w = int(self.H + (self.W - self.H) * e)
            self.create_image(0, 0, anchor="nw", image=self._act_img(max(self.H, (w // 6) * 6 if w < self.W else self.W)))
        k = max(self._pa, self._ph)
        self.create_image(34, self.H / 2, image=self._ic_on if k > 0.5 else self._ic_off)
        self.create_text(66, self.H / 2, text=self._text, anchor="w", font=(FONT, 14 if self.H >= 46 else 13, "bold"),
                         fill=_mix((213, 226, 243), (255, 255, 255), k))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        pick_font()
        ctk.set_appearance_mode("light")
        self.title("SIP-UMKM — Pemetaan UMKM Kota Pematangsiantar")
        self.geometry("1366x800")
        self.minsize(1000, 620)
        self.configure(fg_color=BG)
        self.last = time.time()
        self.shell = self.login = None
        self.page_host = None
        self._slide_job = None
        self.pages, self.navbtn = {}, {}
        for ev in ("<Any-KeyPress>", "<Motion>", "<Button>"):
            tk.Misc.bind_all(self, ev, self._touch, add="+")
        self.report_callback_exception = self._on_error
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        db.init_db()
        self.show_login()
        self.after(30_000, self._idle_check)
        self.after(150, self._maximize)

    def _maximize(self):
        try:
            self.state("zoomed")
        except Exception:  # noqa: BLE001
            try:
                self.attributes("-zoomed", True)
            except Exception:  # noqa: BLE001
                pass

    def _touch(self, _e=None):
        self.last = time.time()

    def _on_error(self, exc, val, tb):
        traceback.print_exception(exc, val, tb)
        toast(self, f"Terjadi kesalahan: {val}", "err")

    # ------------------------------------------------------------ login / shell
    def _clear(self):
        for w in (self.shell, self.login):
            if w is not None:
                w.destroy()
        self.shell = self.login = None
        self.page_host = None
        self.pages, self.navbtn = {}, {}

    def show_login(self, notice=""):
        self._clear()
        self.login = LoginFrame(self, self.build_shell, notice)
        self.login.pack(fill="both", expand=True)

    def build_shell(self):
        self._clear()
        self._touch()
        self.shell = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.shell.pack(fill="both", expand=True)
        user = db.current_user()
        side = ctk.CTkFrame(self.shell, fg_color=INK, corner_radius=0, width=int(304 / ui_scale(self)))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=(18, 4), pady=(14, 10))
        self._brand_img = ctk.CTkImage(_logo(38), size=(38, 38))
        ctk.CTkLabel(brand, image=self._brand_img, text="").pack(side="left")
        bt = ctk.CTkFrame(brand, fg_color="transparent")
        bt.pack(side="left", padx=(10, 0))
        ctk.CTkLabel(bt, text="SIP-UMKM", font=font(16, "bold"), text_color="white", anchor="w", width=132).pack(anchor="w")
        ctk.CTkLabel(bt, text="Kota Pematangsiantar", font=font(9), text_color="#67E8F9", anchor="w", width=132).pack(anchor="w")
        nav = ctk.CTkFrame(side, fg_color="transparent", corner_radius=0)
        nav.pack(side="top", fill="x")
        # tinggi item menyesuaikan tinggi layar agar semua menu + tombol Keluar selalu terlihat
        n_item = sum(1 for n in NAV if not (n[4] and user["role"] != "admin")) + 1
        scl = ui_scale(self)
        avail = self.winfo_screenheight() - 90 - 92 * scl
        nav_h = int(max(34, min(56, avail / n_item - 2 * scl)))
        for key, text, icon, _cls, admin_only in NAV:
            if admin_only and user["role"] != "admin":
                continue
            b = NavButton(nav, NAV_ICON[key], text, lambda k=key: self.navigate(k), nav_h)
            b.pack(anchor="w", padx=(18, 0), pady=1)
            self.navbtn[key] = b
        # tombol Keluar tepat di bawah menu Bantuan
        ctk.CTkFrame(nav, height=1, fg_color="#2B1558", corner_radius=0).pack(fill="x", padx=(26, 26), pady=(6, 5))
        NavButton(nav, "logout", "Keluar", self.logout, nav_h).pack(anchor="w", padx=(18, 0), pady=1)

        main = ctk.CTkFrame(self.shell, fg_color=BG, corner_radius=0)
        main.pack(side="left", fill="both", expand=True)
        hd = ctk.CTkFrame(main, fg_color=WHITE, corner_radius=0, height=64)
        hd.pack(fill="x")
        hd.pack_propagate(False)
        chip = ctk.CTkFrame(hd, fg_color="#FFE6F5", corner_radius=26, border_width=2, border_color="#FF9BD6")
        chip.pack(side="right", padx=20, pady=10)
        label(chip, f"👤  {user['nama']}  •  {user['role'].capitalize()}", 13, "bold", "#D91E8F").pack(padx=16, pady=5)
        self.clock = label(hd, "", 12, color=MUTED)
        self.clock.pack(side="right", padx=8)
        self._tick()
        GradBar(main, 3, G_RAIN, BG, rounded=False).pack(fill="x")
        self.page_host = ctk.CTkFrame(main, fg_color=BG, corner_radius=0)
        self.page_host.pack(fill="both", expand=True)
        self.page_host.grid_rowconfigure(0, weight=1)
        self.page_host.grid_columnconfigure(0, weight=1)
        self.navigate("dashboard")

    def _tick(self):
        if self.shell is not None:
            self.clock.configure(text=_tgl())
            self.after(30_000, self._tick)

    def navigate(self, key):
        if key not in self.pages:
            cls = next(n[3] for n in NAV if n[0] == key)
            pg = cls(self.page_host, self)
            pg.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = pg
        for k, b in self.navbtn.items():
            b.set_active(k == key)
        Dropdown.close_active()   # popup dropdown halaman sebelumnya tidak boleh tertinggal
        self.pages[key].tkraise()
        self.pages[key].refresh()
        self._slide(self.pages[key])

    def _slide(self, pg, i=0, steps=6):
        """Transisi halaman: konten meluncur halus dari bawah ke posisinya."""
        try:
            if i == 0 and self._slide_job:
                self.after_cancel(self._slide_job)
            off = int(20 * (1 - i / steps) ** 2)
            pg.grid(row=0, column=0, sticky="nsew", pady=(off, 0))
            self._slide_job = self.after(14, self._slide, pg, i + 1) if i < steps else None
        except Exception:  # noqa: BLE001
            self._slide_job = None

    def logout(self):
        if confirm("Keluar dari aplikasi?"):
            db.log("Logout", "Keluar dari sistem")
            db.SESSION["user"] = None
            self.show_login()

    def _idle_check(self):
        try:
            limit = max(1, int(db.setting("sesi_menit", str(IDLE_LIMIT // 60)))) * 60
        except ValueError:
            limit = IDLE_LIMIT
        if self.shell is not None and db.SESSION["user"] and time.time() - self.last > limit:
            db.log("Sesi terkunci", "Tidak ada aktivitas")
            db.SESSION["user"] = None
            self.show_login("Sesi dikunci otomatis karena tidak ada aktivitas. Silakan login kembali.")
        self.after(30_000, self._idle_check)

    def on_close(self):
        try:
            if db.SESSION["user"]:
                db.log("Logout", "Aplikasi ditutup")
            if db.setting("backup_otomatis", "1") == "1":
                make_backup(auto=True)
        except Exception:  # noqa: BLE001
            pass
        self.destroy()


if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception as e:  # noqa: BLE001
        messagebox.showerror("SIP-UMKM", f"Aplikasi gagal dijalankan:\n{e}")
        raise
