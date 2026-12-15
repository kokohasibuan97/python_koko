#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SIDISPA - Sistem Analisis Disparitas Pendapatan Daerah  (v3.0, tema futuristik)
==============================================================================
Fitur utama:
  * Login & Register (SQLite lokal, password di-hash PBKDF2-HMAC-SHA256 + salt acak)
  * Data multi-tahun (kolom Tahun), pilih tahun aktif, Tabel Tahun & tren disparitas
  * Indeks Williamson, Gini (terbobot penduduk), Theil, Koefisien Variasi, Rasio Maks/Min
  * Dashboard sidebar bertema neon indigo-cyan-ungu, grafik, ekspor Excel/CSV/TXT
  * Modul perlindungan hak cipta source code (UU No. 28 Tahun 2014) & panduan PyInstaller

Arsitektur MVC : DisparitasModel + AuthModel | AuthWindow + MainView | Controller
Instalasi      : pip install customtkinter pandas numpy matplotlib openpyxl pillow
Menjalankan    : python sidispa_app.py
PENTING        : ubah konstanta pada bagian "IDENTITAS & HAK CIPTA".
"""

import datetime
import hashlib
import hmac
import os
import queue
import random
import re
import sqlite3
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk
import matplotlib
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

# ============================================================================
# IDENTITAS & HAK CIPTA  (SESUAIKAN)
# ============================================================================
APP_NAMA = "SIDISPA"
APP_NAMA_LENGKAP = "Sistem Analisis Disparitas Pendapatan Daerah"
APP_VERSI = "3.0.0"
PENCIPTA = "[Nama Pencipta / Tim Pengembang]"
PEMEGANG_HAK = "Pemerintah Kota [Nama Kota]"
INSTANSI = "Dinas [Nama Dinas]"
TAHUN = datetime.datetime.now().year

# --- Palet futuristik (indigo gelap + cyan neon + ungu neon) ---
BG, BG_DEEP = "#15154F", "#0D0C3A"               # latar utama / sidebar & footer
PANEL, PANEL2, BORDER = "#1B1B66", "#24247D", "#3F39C4"
ENTRY_BG = "#12124A"
CYAN, CYAN_HV = "#22B8F0", "#67D4FA"
PURPLE, PURPLE_HV = "#8B5CF6", "#A78BFA"
BLUE = "#3B5BFF"
MUTED, SIDE_TXT = "#B6B9F0", "#C9CCFF"
GOOD, WARN, BAD = "#34D399", "#FBBF24", "#F87171"
C_OK, C_BAD = "#10B981", "#EF4444"
FONT = "Segoe UI"          # untuk ttk.Treeview & Canvas (Tk otomatis fallback bila font tidak ada)


# ============================================================================
# ======================  MODEL  (tanpa kode GUI)  ===========================
# ============================================================================
def fmt_id(v, desimal=0):
    """Format angka gaya Indonesia: 1.234.567,89"""
    return f"{v:,.{desimal}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def parse_angka(teks):
    """'Rp 1.234.567,50' | '1,234,567' | '1234567' -> float"""
    s = re.sub(r"[^\d,.\-]", "", str(teks))
    if not s or s in "-.,":
        raise ValueError(f"Angka tidak valid: '{teks}'")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    elif "." in s and re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    return float(s)


def kategori_indeks(v, batas=(0.30, 0.50)):
    return "Rendah" if v < batas[0] else "Sedang" if v < batas[1] else "Tinggi"


def validasi_baris(rows):
    """Validasi input SEBELUM logika bisnis. rows = (daerah, tahun, PAD, penduduk). Return (DataFrame, error)."""
    errs, data, seen = [], [], set()
    for i, (n, t, p, k) in enumerate(rows, 1):
        n, ok = str(n).strip(), True
        if not n:
            errs.append(f"Baris {i}: nama daerah kosong.")
            ok = False
        try:
            th = int(parse_angka(t))
            if not 1990 <= th <= 2100:
                raise ValueError
        except ValueError:
            errs.append(f"Baris {i} ({n or '?'}): tahun harus angka 1990-2100.")
            ok, th = False, None
        if ok:
            if (n.lower(), th) in seen:
                errs.append(f"Baris {i}: data '{n}' tahun {th} duplikat.")
                ok = False
            seen.add((n.lower(), th))
        try:
            pv = parse_angka(p)
            if pv < 0:
                raise ValueError
        except ValueError:
            errs.append(f"Baris {i} ({n or '?'}): PAD harus angka >= 0.")
            ok = False
        try:
            kv = parse_angka(k)
            if kv <= 0:
                raise ValueError
        except ValueError:
            errs.append(f"Baris {i} ({n or '?'}): jumlah penduduk harus angka > 0.")
            ok = False
        if ok:
            data.append((n, th, pv, kv))
    df = pd.DataFrame(data, columns=["Daerah", "Tahun", "PAD", "Penduduk"])
    if not rows:
        errs.append("Data kosong. Impor data atau muat data contoh terlebih dahulu.")
    if not errs:
        for th, g in df.groupby("Tahun"):
            if len(g) < 2:
                errs.append(f"Tahun {th}: minimal 2 daerah diperlukan.")
            elif g["PAD"].sum() <= 0:
                errs.append(f"Tahun {th}: total PAD harus lebih dari 0.")
    return df, errs


BASIS = [  # (daerah, PAD 2022, penduduk 2022, pertumbuhan PAD/thn, pertumbuhan penduduk/thn)  DATA FIKTIF
    ("Kecamatan Utara", 48.5e9, 92000, 0.07, 0.010), ("Kecamatan Selatan", 31.2e9, 118000, 0.05, 0.012),
    ("Kecamatan Timur", 12.4e9, 76500, 0.04, 0.008), ("Kecamatan Barat", 9.8e9, 81000, 0.03, 0.006),
    ("Kecamatan Tengah", 95.3e9, 64000, 0.12, 0.015), ("Kecamatan Pesisir", 6.1e9, 54300, 0.04, 0.009),
    ("Kecamatan Hulu", 4.7e9, 47800, 0.02, 0.005), ("Kecamatan Industri", 66.9e9, 88200, 0.09, 0.011)]


def data_contoh():
    """Data ilustrasi (fiktif) 2022-2024 - ganti dengan data resmi."""
    rows = []
    for th in (2022, 2023, 2024):
        t = th - 2022
        for n, p, k, gp, gk in BASIS:
            rows.append((n, th, int(round(p * (1 + gp) ** t, -6)), int(round(k * (1 + gk) ** t))))
    return rows


# ---------------------------------------------------------------- akun pengguna
class AuthModel:
    """Akun pengguna lokal (SQLite). Password TIDAK disimpan; hanya hash PBKDF2-HMAC-SHA256 + salt acak."""
    ITER = 200_000
    MAKS_GAGAL, KUNCI_DETIK = 5, 30

    def __init__(self, path=None):
        self.path = path or os.path.join(os.path.expanduser("~"), ".sidispa", "sidispa_users.db")
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._gagal = {}
        self._q("""CREATE TABLE IF NOT EXISTS users(
                   id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE COLLATE NOCASE NOT NULL,
                   nama TEXT NOT NULL, salt BLOB NOT NULL, hash BLOB NOT NULL, iters INTEGER NOT NULL,
                   dibuat TEXT NOT NULL)""", commit=True)

    def _q(self, sql, args=(), one=False, commit=False):
        con = sqlite3.connect(self.path)
        try:
            cur = con.execute(sql, args)
            res = cur.fetchone() if one else cur.fetchall()
            if commit:
                con.commit()
            return res
        finally:
            con.close()

    def _hash(self, pw, salt, iters=None):
        return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, iters or self.ITER)

    def register(self, nama, username, pw, pw2):
        nama, username = nama.strip(), username.strip()
        if len(nama) < 3:
            raise ValueError("Nama lengkap minimal 3 karakter.")
        if not re.fullmatch(r"[A-Za-z0-9_]{4,20}", username):
            raise ValueError("Username 4-20 karakter: huruf, angka, atau garis bawah (_).")
        if len(pw) < 8 or not re.search(r"[A-Za-z]", pw) or not re.search(r"\d", pw):
            raise ValueError("Password minimal 8 karakter dan harus mengandung huruf serta angka.")
        if pw != pw2:
            raise ValueError("Konfirmasi password tidak sama.")
        if self._q("SELECT 1 FROM users WHERE username=?", (username,), one=True):
            raise ValueError("Username sudah dipakai. Pilih username lain.")
        salt = os.urandom(16)
        self._q("INSERT INTO users(username,nama,salt,hash,iters,dibuat) VALUES(?,?,?,?,?,?)",
                (username, nama, salt, self._hash(pw, salt), self.ITER, datetime.datetime.now().isoformat(timespec="seconds")),
                commit=True)

    def login(self, username, pw):
        key = username.strip().lower()
        n, sampai = self._gagal.get(key, (0, 0))
        if n >= self.MAKS_GAGAL and time.monotonic() < sampai:
            raise ValueError(f"Terlalu banyak percobaan. Coba lagi dalam {int(sampai - time.monotonic()) + 1} detik.")
        row = self._q("SELECT id,username,nama,salt,hash,iters FROM users WHERE username=?", (username.strip(),), one=True)
        if row:
            ok = hmac.compare_digest(self._hash(pw, row[3], row[5]), row[4])
        else:
            self._hash(pw, b"0" * 16)               # samakan waktu proses bila username tidak ada
            ok = False
        if not ok:
            n += 1
            self._gagal[key] = (n, time.monotonic() + self.KUNCI_DETIK if n >= self.MAKS_GAGAL else 0)
            raise ValueError("Username atau password salah.")
        self._gagal.pop(key, None)
        return {"id": row[0], "username": row[1], "nama": row[2]}

    def update_profile(self, uid, nama, username, pw_lama="", pw_baru="", pw_baru2=""):
        """Ubah nama/username; ganti password hanya bila kolom password baru diisi (wajib password saat ini)."""
        nama, username = nama.strip(), username.strip()
        if len(nama) < 3:
            raise ValueError("Nama lengkap minimal 3 karakter.")
        if not re.fullmatch(r"[A-Za-z0-9_]{4,20}", username):
            raise ValueError("Username 4-20 karakter: huruf, angka, atau garis bawah (_).")
        row = self._q("SELECT salt,hash,iters FROM users WHERE id=?", (uid,), one=True)
        if not row:
            raise ValueError("Akun tidak ditemukan.")
        if self._q("SELECT 1 FROM users WHERE username=? AND id<>?", (username, uid), one=True):
            raise ValueError("Username sudah dipakai. Pilih username lain.")
        if pw_baru or pw_baru2:
            if not hmac.compare_digest(self._hash(pw_lama, row[0], row[2]), row[1]):
                raise ValueError("Password saat ini salah.")
            if len(pw_baru) < 8 or not re.search(r"[A-Za-z]", pw_baru) or not re.search(r"\d", pw_baru):
                raise ValueError("Password baru minimal 8 karakter dan harus mengandung huruf serta angka.")
            if pw_baru != pw_baru2:
                raise ValueError("Konfirmasi password baru tidak sama.")
            salt = os.urandom(16)
            self._q("UPDATE users SET username=?,nama=?,salt=?,hash=?,iters=? WHERE id=?",
                    (username, nama, salt, self._hash(pw_baru, salt), self.ITER, uid), commit=True)
        else:
            self._q("UPDATE users SET username=?,nama=? WHERE id=?", (username, nama, uid), commit=True)
        return {"id": uid, "username": username, "nama": nama}


TEKS_HUKUM = """\
PERLINDUNGAN HUKUM HAK CIPTA ATAS SOURCE CODE (PROGRAM KOMPUTER)
Rujukan utama: UU No. 28 Tahun 2014 tentang Hak Cipta (UUHC)

1. OBJEK PERLINDUNGAN
   Program komputer termasuk ciptaan yang dilindungi (Pasal 40 ayat (1) huruf s).
   Perlindungan mencakup source code, object code, dan dokumentasinya. Ide, metode,
   dan rumus matematis murni (mis. Williamson/Gini) tidak dilindungi; yang dilindungi
   adalah EKSPRESI-nya: kode dan struktur program yang ditulis.

2. PERLINDUNGAN OTOMATIS (DEKLARATIF)
   Hak cipta timbul otomatis sejak ciptaan diwujudkan dalam bentuk nyata
   (Pasal 1 angka 1 dan Pasal 64). Pencatatan ke DJKI bukan syarat lahirnya hak,
   tetapi SANGAT DISARANKAN sebagai alat bukti bila terjadi sengketa.

3. HAK MORAL DAN HAK EKONOMI
   - Hak moral (Pasal 5): dicantumkan sebagai pencipta dan menjaga integritas karya.
   - Hak ekonomi (Pasal 8-9): menerbitkan, menggandakan, mengadaptasi, mendistribusikan,
     dan melisensikan ciptaan.

4. KEPEMILIKAN DALAM HUBUNGAN DINAS / KERJA  (PERHATIAN KHUSUS)
   UUHC (Pasal 36 dan 37) mengatur ciptaan dalam hubungan dinas/kerja. Umumnya, kecuali
   diperjanjikan lain, pemegang hak cipta adalah instansi/pemberi kerja, sedangkan
   pegawai tetap berstatus pencipta (hak moral). Karena itu:
   - Tetapkan tertulis siapa PENCIPTA dan siapa PEMEGANG HAK CIPTA.
   - Bila dikembangkan di luar tugas dinas/memakai sumber daya pribadi, buat perjanjian
     pengalihan atau lisensi tertulis dengan instansi.
   - Periksa aturan aset daerah/SPBE dan kontrak pengadaan yang berlaku.

5. JANGKA WAKTU
   Program komputer dilindungi 50 tahun sejak pertama kali diumumkan (Pasal 59).
   Dokumentasikan tanggal rilis pertama.

6. LISENSI DAN PENGALIHAN
   Pemegang hak dapat memberi lisensi (Pasal 80) melalui perjanjian tertulis.

7. PENCATATAN CIPTAAN (PP No. 16 Tahun 2020)
   Diajukan elektronik ke Direktorat Jenderal Kekayaan Intelektual (DJKI). Dokumen lazim:
   surat permohonan, surat pernyataan kepemilikan, contoh ciptaan (cuplikan kode/
   tangkapan layar/uraian), identitas pencipta & pemegang hak, bukti pembayaran PNBP.
   Untuk instansi pemerintah biasanya diperlukan surat kuasa/penugasan pimpinan.

8. PENEGAKAN HUKUM
   Gugatan perdata (ganti rugi, Pasal 99) dan pidana (Bab XVII, Pasal 112 dst.).
   Pelanggaran hak cipta umumnya merupakan delik aduan.

9. LANGKAH PRAKTIS PROTEKSI SOURCE CODE
   [ ] Cantumkan notice hak cipta di setiap file (generator di panel kanan)
   [ ] Simpan riwayat versi (Git) sebagai bukti proses penciptaan
   [ ] Catat sidik jari SHA-256 setiap rilis dan arsipkan bersama tanggalnya
   [ ] Buat perjanjian pencipta-instansi tentang kepemilikan & lisensi
   [ ] Daftarkan pencatatan ciptaan ke DJKI
   [ ] Distribusikan sebagai .exe (tab Distribusi) dan batasi akses repositori.
       Catatan: PyInstaller BUKAN enkripsi; bytecode masih dapat didekompilasi,
       sehingga perlindungan utama tetap bersandar pada hukum dan kontrak.
   [ ] Periksa lisensi pustaka pihak ketiga (CustomTkinter, pandas, numpy, matplotlib
       umumnya permisif: MIT/BSD/PSF; PyInstaller GPL dengan pengecualian bootloader
       sehingga hasil build umumnya boleh proprietary). Verifikasi versi yang dipakai.

CATATAN: Informasi ini bersifat umum dan edukatif, BUKAN nasihat hukum. Konsultasikan
dengan Bagian Hukum Pemko atau konsultan KI/DJKI untuk kepastian.
"""

LISENSI = {
    "Hak Milik Instansi (Proprietary)":
        "Dilarang menggandakan, memodifikasi, mendistribusikan, atau menggunakan program ini,\n"
        "seluruhnya maupun sebagian, tanpa izin tertulis dari Pemegang Hak Cipta.",
    "Lisensi Internal Pemerintah":
        "Program ini dilisensikan secara terbatas, non-eksklusif, dan tidak dapat dialihkan\n"
        "untuk penggunaan internal perangkat daerah. Pengubahan dan distribusi ke pihak lain\n"
        "memerlukan persetujuan tertulis Pemegang Hak Cipta.",
    "Lisensi Evaluasi / Uji Coba":
        "Program ini diberikan hanya untuk evaluasi dalam jangka waktu terbatas. Dilarang\n"
        "rekayasa balik (reverse engineering) dan penggunaan produksi tanpa lisensi tertulis.",
}


def path_program():
    """Path source (.py) atau executable bila sudah di-build PyInstaller."""
    return sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__)


class DisparitasModel:
    """Seluruh logika bisnis analisis. Tidak menyentuh widget apa pun (pemisahan MVC)."""

    def __init__(self):
        self.hasil_tahun, self.tahun_list, self.tahun_aktif = {}, [], None
        self.indeks = self.hasil = self.lorenz = None
        self.ringkasan = self.pivot = None

    # ---- impor -----------------------------------------------------------
    @staticmethod
    def muat_file(path):
        if path.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(path)
        else:
            df = pd.read_csv(path, sep=None, engine="python")
        cols = list(df.columns)
        if len(cols) < 3:
            raise ValueError("File minimal memiliki 3 kolom (daerah, PAD, penduduk); kolom tahun opsional.")
        used = set()

        def cari(pola):
            c = next((c for c in cols if c not in used and re.search(pola, str(c), re.I)), None)
            if c is not None:
                used.add(c)
            return c

        ct = cari(r"tahun|year|periode")
        cd = cari(r"daerah|kecamatan|kabupaten|kota|wilayah|nama")
        cp = cari(r"pad|pendapatan")
        ck = cari(r"penduduk|populasi|jiwa")

        def sisa():                                  # cadangan: kolom berikutnya yang belum terpakai
            try:
                c = next(c for c in cols if c not in used)
            except StopIteration:
                raise ValueError("Kolom tidak cukup: butuh daerah, PAD, penduduk (dan tahun bila ada).") from None
            used.add(c)
            return c

        cd = cd if cd is not None else sisa()
        cp = cp if cp is not None else sisa()
        ck = ck if ck is not None else sisa()
        rows = []
        for _, r in df.iterrows():
            try:
                th = str(int(parse_angka(r[ct]))) if ct is not None else str(TAHUN)
                rows.append((str(r[cd]).strip(), th, fmt_id(parse_angka(r[cp])), fmt_id(parse_angka(r[ck]))))
            except ValueError:
                continue
        info = f"{len(rows)} baris dari {os.path.basename(path)}" + ("" if ct is not None else " (tanpa kolom tahun: dianggap tahun berjalan)")
        return rows, info

    # ---- analisis --------------------------------------------------------
    @staticmethod
    def _hitung(df):
        """Hitung seluruh indikator untuk SATU tahun. df: Daerah, PAD, Penduduk."""
        y, p = df["PAD"].to_numpy(float), df["Penduduk"].to_numpy(float)
        pc, rata = y / p, y.sum() / p.sum()
        sp, sy = p / p.sum(), y / y.sum()
        iw = float(np.sqrt(np.sum((pc - rata) ** 2 * sp)) / rata)            # Williamson
        m = sy > 0
        theil = float(np.sum(sy[m] * np.log(sy[m] / sp[m])))                  # Theil
        o = np.argsort(pc)
        X = np.concatenate([[0], np.cumsum(sp[o])])
        Y = np.concatenate([[0], np.cumsum(sy[o])])
        gini = float(1 - np.sum((X[1:] - X[:-1]) * (Y[1:] + Y[:-1])))        # Gini (Lorenz)
        kv = float(np.std(pc) / np.mean(pc))
        rasio = float(pc.max() / pc.min()) if pc.min() > 0 else float("inf")
        h = df.copy()
        h["PAD per Kapita"] = pc
        h["Pangsa PAD (%)"] = sy * 100
        h["Pangsa Penduduk (%)"] = sp * 100
        h["Indeks thd Rata-rata (%)"] = pc / rata * 100
        h["Kategori"] = np.where(h["Indeks thd Rata-rata (%)"] >= 120, "Tinggi",
                                 np.where(h["Indeks thd Rata-rata (%)"] >= 80, "Sedang", "Rendah"))
        h = h.sort_values("PAD per Kapita", ascending=False).reset_index(drop=True)
        h.insert(0, "Peringkat", np.arange(1, len(h) + 1))
        ix = {"Indeks Williamson": iw, "Koefisien Gini": gini, "Indeks Theil": theil, "Koefisien Variasi": kv,
              "Rasio Maks/Min": rasio, "Rata-rata PAD per Kapita": float(rata), "Total PAD": float(y.sum()),
              "Total Penduduk": float(p.sum()), "Jumlah Daerah": len(df),
              "Daerah Tertinggi": h.iloc[0]["Daerah"], "Daerah Terendah": h.iloc[-1]["Daerah"],
              "PC Tertinggi": float(h.iloc[0]["PAD per Kapita"]), "PC Terendah": float(h.iloc[-1]["PAD per Kapita"]),
              "Kategori Williamson": kategori_indeks(iw), "Kategori Gini": kategori_indeks(gini)}
        return ix, h, (X, Y)

    def analisis(self, rows):
        df, errs = validasi_baris(rows)
        if errs:
            raise ValueError("\n".join(errs[:12]) + ("\n..." if len(errs) > 12 else ""))
        self.hasil_tahun = {}
        for th in sorted(df["Tahun"].unique()):
            ix, h, lor = self._hitung(df[df["Tahun"] == th][["Daerah", "PAD", "Penduduk"]].reset_index(drop=True))
            ix["Tahun"] = int(th)
            self.hasil_tahun[int(th)] = (ix, h, lor)
        self.tahun_list = sorted(self.hasil_tahun)
        self._bangun_ringkasan()
        self.set_tahun(self.tahun_list[-1])
        return self.tahun_list

    def set_tahun(self, th):
        self.tahun_aktif = int(th)
        self.indeks, self.hasil, self.lorenz = self.hasil_tahun[self.tahun_aktif]

    def _bangun_ringkasan(self):
        rows, prev = [], None
        for th in self.tahun_list:
            ix = self.hasil_tahun[th][0]
            iw = ix["Indeks Williamson"]
            tren = "-" if prev is None else "Melebar" if iw - prev > 0.005 else "Menyempit" if iw - prev < -0.005 else "Stabil"
            rows.append({"Tahun": th, "Jumlah Daerah": ix["Jumlah Daerah"], "Total PAD": ix["Total PAD"],
                         "Total Penduduk": ix["Total Penduduk"], "PAD/Kapita Rata-rata": ix["Rata-rata PAD per Kapita"],
                         "Williamson": iw, "Gini": ix["Koefisien Gini"], "Theil": ix["Indeks Theil"],
                         "Koef. Variasi": ix["Koefisien Variasi"], "Rasio Maks/Min": ix["Rasio Maks/Min"],
                         "Tren Disparitas": tren})
            prev = iw
        self.ringkasan = pd.DataFrame(rows)
        self.pivot = pd.concat([self.hasil_tahun[th][1].set_index("Daerah")["PAD per Kapita"].rename(th)
                                for th in self.tahun_list], axis=1).sort_index()

    def kesimpulan(self):
        ix, th = self.indeks, self.tahun_aktif
        teks = (f"Pada tahun {th} ({ix['Jumlah Daerah']} daerah), disparitas PAD per kapita tergolong "
                f"{ix['Kategori Williamson'].upper()} (Indeks Williamson {fmt_id(ix['Indeks Williamson'], 4)}) dan ketimpangan "
                f"distribusi tergolong {ix['Kategori Gini'].upper()} (Gini {fmt_id(ix['Koefisien Gini'], 4)}). PAD per kapita "
                f"tertinggi di {ix['Daerah Tertinggi']} (Rp {fmt_id(ix['PC Tertinggi'])}) dan terendah di "
                f"{ix['Daerah Terendah']} (Rp {fmt_id(ix['PC Terendah'])}), selisih {fmt_id(ix['Rasio Maks/Min'], 2)} kali lipat. "
                f"Rata-rata agregat Rp {fmt_id(ix['Rata-rata PAD per Kapita'])} per jiwa.")
        i = self.tahun_list.index(th)
        if i > 0:
            pt = self.tahun_list[i - 1]
            d = ix["Indeks Williamson"] - self.hasil_tahun[pt][0]["Indeks Williamson"]
            teks += (f" Dibanding {pt}, Indeks Williamson {'naik' if d > 0 else 'turun'} {fmt_id(abs(d), 4)} "
                     f"sehingga disparitas {'melebar' if d > 0 else 'menyempit'}.")
        return teks

    # ---- ekspor ----------------------------------------------------------
    def ekspor_csv(self, path):
        self.hasil.to_csv(path, index=False, encoding="utf-8-sig")

    def ekspor_xlsx(self, path):
        idx = pd.DataFrame({"Indikator": list(self.indeks), "Nilai": [str(v) for v in self.indeks.values()]})
        cat = pd.DataFrame({"Catatan": [f"(c) {TAHUN} {PEMEGANG_HAK}. Dihasilkan oleh {APP_NAMA} v{APP_VERSI}."]})
        with pd.ExcelWriter(path, engine="openpyxl") as w:
            self.hasil.to_excel(w, sheet_name=f"Hasil {self.tahun_aktif}", index=False)
            idx.to_excel(w, sheet_name=f"Indikator {self.tahun_aktif}", index=False)
            self.ringkasan.to_excel(w, sheet_name="Indikator per Tahun", index=False)
            self.pivot.reset_index().to_excel(w, sheet_name="PAD per Kapita x Tahun", index=False)
            cat.to_excel(w, sheet_name="Hak Cipta", index=False)

    def ekspor_txt(self, path):
        ix = self.indeks
        L = ["=" * 82, f"LAPORAN ANALISIS DISPARITAS PENDAPATAN DAERAH ({APP_NAMA} v{APP_VERSI})",
             f"{PEMEGANG_HAK} - {INSTANSI}", f"Tahun analisis: {self.tahun_aktif}    Dibuat: {datetime.datetime.now():%d-%m-%Y %H:%M}",
             "=" * 82, "", "INDIKATOR UTAMA"]
        L += [f"  {k:<26}: {ix[k]:.4f}" for k in ["Indeks Williamson", "Koefisien Gini", "Indeks Theil", "Koefisien Variasi"]]
        L += [f"  {'Rasio Maks/Min':<26}: {ix['Rasio Maks/Min']:.2f}x", "", "KESIMPULAN", self.kesimpulan(), "",
              f"PERINGKAT PAD PER KAPITA TAHUN {self.tahun_aktif}"]
        L += [f"  {r['Peringkat']:>2}. {r['Daerah']:<28} Rp {fmt_id(r['PAD per Kapita']):>12}  "
              f"{r['Indeks thd Rata-rata (%)']:>6.1f}%  {r['Kategori']}" for _, r in self.hasil.iterrows()]
        L += ["", "INDIKATOR PER TAHUN", f"  {'Tahun':<7}{'Williamson':>12}{'Gini':>10}{'Theil':>10}{'Rasio':>9}  Tren"]
        L += [f"  {r['Tahun']:<7}{r['Williamson']:>12.4f}{r['Gini']:>10.4f}{r['Theil']:>10.4f}{r['Rasio Maks/Min']:>9.2f}  {r['Tren Disparitas']}"
              for _, r in self.ringkasan.iterrows()]
        L += ["", "-" * 82, f"(c) {TAHUN} {PEMEGANG_HAK}. Dilindungi UU No. 28 Tahun 2014 tentang Hak Cipta."]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(L))

    # ---- hak cipta & distribusi -----------------------------------------
    @staticmethod
    def buat_notice(program, pencipta, pemegang, tahun, jenis):
        return (f"Copyright (c) {tahun} {pemegang}. Seluruh hak dilindungi undang-undang.\n"
                f"Program Komputer   : {program}\n"
                f"Pencipta           : {pencipta}\n"
                f"Pemegang Hak Cipta : {pemegang}\n\n"
                f"{LISENSI[jenis]}\n\n"
                f"Dilindungi oleh UU No. 28 Tahun 2014 tentang Hak Cipta. Pelanggaran dapat dikenai\n"
                f"sanksi perdata dan/atau pidana sesuai peraturan perundang-undangan.")

    @staticmethod
    def sha256(path):
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for blok in iter(lambda: f.read(65536), b""):
                h.update(blok)
        return h.hexdigest()

    @staticmethod
    def perintah_build(skrip):
        return ("pip install pyinstaller",
                f"pyinstaller --onefile --noconsole --collect-all customtkinter --name {APP_NAMA} {skrip}",
                f"dist\\{APP_NAMA}.exe")

    @staticmethod
    def isi_requirements():
        return "customtkinter\npandas\nnumpy\nmatplotlib\nopenpyxl\npillow\npyinstaller\n"


# ============================================================================
# =====================  VIEW  (hanya tampilan & widget)  ====================
# ============================================================================
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September",
         "Oktober", "November", "Desember"]
MENU = [("Menu Utama", [("dashboard", "\u2302", "Dashboard"), ("data", "\u2630", "Data Masukan"),
                        ("hasil", "\u2211", "Hasil Analisis"), ("tahun", "\u25A6", "Tabel Tahun"),
                        ("grafik", "\u25A5", "Visualisasi")]),
        ("Layanan", [("hukum", "\u00A9", "Hak Cipta"), ("distribusi", "\u21E9", "Distribusi")])]
JUDUL = {"dashboard": "Dashboard", "data": "Data Masukan", "hasil": "Hasil Analisis", "tahun": "Tabel Tahun",
         "grafik": "Visualisasi", "hukum": "Hak Cipta", "distribusi": "Distribusi"}


def campur(c1, c2, t):
    """Interpolasi dua warna hex (untuk gradien)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * t) for x, y in zip(a, b))


GRAD_A, GRAD_B = "#1D1C7C", "#0B0A33"           # gradien latar (login kiri & kanan, seragam)
FORM_BG = campur(GRAD_A, GRAD_B, 0.5)             # warna kartu form = warna tengah gradien


def gradien_latar(cv, w, h):
    """Gradien vertikal indigo gelap; dipakai sama persis di sisi kiri dan kanan halaman login."""
    for i in range(48):
        col = campur(GRAD_A, GRAD_B, i / 47)
        cv.create_rectangle(0, h * i / 48, w, h * (i + 1) / 48 + 1, fill=col, outline=col)


def buat_logo(px=256):
    """Logo SIDISPA (digambar lewat kode, tanpa file gambar): lencana bulat indigo, cincin neon cyan-ungu,
    batang pendapatan yang tidak sama tinggi (= disparitas) dan garis tren bertitik jaringan."""
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(g)
    a, b = [int("#2A29A8"[i:i + 2], 16) for i in (1, 3, 5)], [int("#0B0A33"[i:i + 2], 16) for i in (1, 3, 5)]
    for y in range(S):
        t = y / (S - 1)
        gd.line([(0, y), (S, y)], fill=tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3)) + (255,))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse([40, 40, S - 40, S - 40], fill=255)
    im.paste(g, (0, 0), m)
    d = ImageDraw.Draw(im)
    d.ellipse([86, 86, S - 86, S - 86], outline="#3730A3", width=6)
    box = [40, 40, S - 40, S - 40]
    d.ellipse(box, outline="#25248F", width=14)
    d.arc(box, start=200, end=330, fill=CYAN, width=30)
    d.arc(box, start=20, end=95, fill=PURPLE, width=30)
    base, w, gap = 700, 118, 40
    hs, cols = [190, 330, 250, 440], [BLUE, PURPLE, "#4F8CFF", CYAN]
    x0 = (S - (4 * w + 3 * gap)) // 2
    tops = []
    for i, (hh, c) in enumerate(zip(hs, cols)):
        x = x0 + i * (w + gap)
        d.rounded_rectangle([x, base - hh, x + w, base], radius=34, fill=c)
        tops.append((x + w / 2, base - hh - 70))
    d.rounded_rectangle([x0 - 24, base + 26, x0 + 4 * w + 3 * gap + 24, base + 44], radius=9, fill="#5B5FD6")
    d.line(tops, fill="white", width=14, joint="curve")
    for x, y in tops:
        d.ellipse([x - 26, y - 26, x + 26, y + 26], fill="#0B0A33", outline="white", width=12)
    return im.resize((px, px), Image.LANCZOS)


def buat_ikon_keluar(px=64, warna="#C9CCFF"):
    """Ikon pintu keluar: kusen pintu + panah keluar (bukan simbol power)."""
    S = 256
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = 22
    d.line([(150, 36), (48, 36), (48, 220), (150, 220)], fill=warna, width=lw, joint="curve")
    for x, y in [(150, 36), (150, 220)]:
        d.ellipse([x - lw // 2, y - lw // 2, x + lw // 2, y + lw // 2], fill=warna)
    d.line([(96, 128), (222, 128)], fill=warna, width=lw)
    d.line([(178, 84), (222, 128), (178, 172)], fill=warna, width=lw, joint="curve")
    for x, y in [(96, 128), (178, 84), (178, 172)]:
        d.ellipse([x - lw // 2, y - lw // 2, x + lw // 2, y + lw // 2], fill=warna)
    return im.resize((px, px), Image.LANCZOS)


def _font_tebal(ukuran):
    for nama in ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nama, ukuran)
        except OSError:
            continue
    try:
        return ImageFont.load_default(ukuran)
    except TypeError:
        return ImageFont.load_default()


def buat_avatar(huruf, px=96, warna="#F97316"):
    """Avatar profil bulat sempurna (anti-aliasing) dengan inisial dan cincin cyan."""
    S = px * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    t = int(S * 0.05)
    d.ellipse([0, 0, S - 1, S - 1], fill=warna, outline=CYAN, width=t)
    f = _font_tebal(int(S * 0.46))
    try:
        d.text((S / 2, S / 2), huruf, fill="white", font=f, anchor="mm")
    except (ValueError, TypeError):
        bb = d.textbbox((0, 0), huruf, font=f)
        d.text(((S - (bb[2] - bb[0])) / 2 - bb[0], (S - (bb[3] - bb[1])) / 2 - bb[1]), huruf, fill="white", font=f)
    return im.resize((px, px), Image.LANCZOS)


def gambar_dekor(cv, w, h, rapat=True, seed=7, hindari=None, cy_rel=0.52):
    """Hiasan futuristik di Canvas: kapsul neon diagonal, cincin, dan jaringan titik (mengikuti gaya referensi)."""
    cv.delete("all")
    for i in range(48):                                         # gradien latar
        col = campur("#1D1C7C", "#0B0A33", i / 47)
        cv.create_rectangle(0, h * i / 48, w, h * (i + 1) / 48 + 1, fill=col, outline=col)
    cx, cy = w * 0.5, h * cy_rel
    for r, col, wd in [(h * 0.40, "#25248F", 2), (h * 0.31, "#3730A3", 3), (h * 0.22, "#1E4F9C", 2)]:
        cv.create_oval(cx - r, cy - r, cx + r, cy + r, outline=col, width=wd)
    r = h * 0.31
    cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=35, extent=95, style="arc", outline=CYAN, width=7)
    cv.create_arc(cx - r, cy - r, cx + r, cy + r, start=215, extent=70, style="arc", outline=PURPLE, width=7)
    for (x1, y1, x2, y2, lb, wr) in [(0.70, -0.06, 1.02, 0.30, 44, CYAN), (0.86, -0.06, 1.06, 0.14, 30, PURPLE),
                                     (-0.04, 0.62, 0.26, 0.98, 52, CYAN), (-0.04, 0.78, 0.08, 0.92, 30, BLUE)]:
        cv.create_line(w * x1, h * y1, w * x2, h * y2, width=lb, capstyle="round", fill=wr)
    rng = random.Random(seed)
    pts = []
    while len(pts) < 44:
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        if hindari and hindari(x, y):
            continue
        pts.append((x, y))
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            if (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 < (min(w, h) * 0.2) ** 2:
                cv.create_line(a[0], a[1], b[0], b[1], fill="#3A39A8")
    for x, y in pts:
        cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill=rng.choice([CYAN, PURPLE_HV, BLUE]), outline="")
    return cx, cy


def tombol(master, teks, perintah, jenis="primary", lebar=140):
    """Tombol seragam bertema neon: primary (cyan), ghost (indigo), purple, danger."""
    gaya = {"primary": dict(fg_color=CYAN, hover_color=CYAN_HV, text_color=BG_DEEP),
            "ghost": dict(fg_color="#3A33B8", hover_color="#5547E6", text_color="white"),
            "purple": dict(fg_color=PURPLE, hover_color=PURPLE_HV, text_color="white"),
            "danger": dict(fg_color="#BE185D", hover_color="#DB2777", text_color="white")}[jenis]
    return ctk.CTkButton(master, text=teks, command=perintah, width=lebar, height=40, corner_radius=10,
                         font=master.winfo_toplevel().f_btn, **gaya)


def atur_jendela(win, w, h, min_w, min_h):
    """Ukuran jendela menyesuaikan layar (mencegah tombol terpotong di layar kecil / skala Windows 125-150%)."""
    skala = getattr(win, "_get_window_scaling", lambda: 1.0)()
    sw, sh = win.winfo_screenwidth() / skala, win.winfo_screenheight() / skala
    w, h = int(min(w, sw * 0.95)), int(min(h, sh * 0.86))
    px, py = int((win.winfo_screenwidth() - w * skala) / 2), int((win.winfo_screenheight() - h * skala) / 2.4)
    win.geometry(f"{w}x{h}+{max(0, px)}+{max(0, py)}")
    win.minsize(min(min_w, w), min(min_h, h))


# ------------------------------------------------------------------ LOGIN & REGISTER
class AuthWindow(ctk.CTk):
    """Jendela Login & Register bertema futuristik. self.user terisi bila berhasil masuk."""

    def __init__(self, auth):
        super().__init__()
        self.auth, self.user, self._rd = auth, None, None
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.title(f"{APP_NAMA} - Masuk")
        atur_jendela(self, 1120, 680, 900, 560)
        self.configure(fg_color=BG_DEEP)
        self.protocol("WM_DELETE_WINDOW", self.quit)
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2)
        self.grid_rowconfigure(0, weight=1)
        self.f_btn = ctk.CTkFont(size=15, weight="bold")
        self.f_txt = ctk.CTkFont(size=14)
        self.f_lbl = ctk.CTkFont(size=13, weight="bold")
        self.art = tk.Canvas(self, bg=BG_DEEP, highlightthickness=0)
        self.art.grid(row=0, column=0, sticky="nsew")
        self.art.bind("<Configure>", self._tunda)
        # Sisi kanan = kanvas bergradien yang SAMA dengan sisi kiri; kartu form diletakkan tepat di tengahnya
        self.kanan = tk.Canvas(self, bg=BG_DEEP, highlightthickness=0)
        self.kanan.grid(row=0, column=1, sticky="nsew")
        self.kanan.bind("<Configure>", self._tunda_kanan)
        self._geser, self._rk = 0, None
        self.card = ctk.CTkFrame(self.kanan, fg_color=FORM_BG, bg_color=FORM_BG, corner_radius=26,
                                 border_width=2, border_color=CYAN)
        self.f_login = ctk.CTkFrame(self.card, fg_color="transparent")
        self.f_reg = ctk.CTkFrame(self.card, fg_color="transparent")
        self._build_login()
        self._build_reg()
        self._tampil(self.f_login)
        self.after(150, self.e_user.focus)
        self.bind("<MouseWheel>", self._roda)

    # ---- latar seni
    def _tunda(self, _e=None):
        if self._rd:
            self.after_cancel(self._rd)
        self._rd = self.after(60, self._gambar)

    def _gambar(self):
        w, h = self.art.winfo_width(), self.art.winfo_height()
        if w < 80 or h < 80:
            return
        # cincin dipusatkan di tengah (cy_rel=0.5); judul + subjudul disusun simetris di tengah cincin
        cx, cy = gambar_dekor(self.art, w, h, cy_rel=0.5,
                              hindari=lambda x, y: abs(x - w * 0.5) < w * 0.32 and h * 0.16 < y < h * 0.84)
        c = self.art
        c.create_text(cx, cy - h * 0.075, text=APP_NAMA, fill=CYAN, font=(FONT, int(min(w, h) * 0.105), "bold"))
        c.create_text(cx, cy + h * 0.095, text="Sistem Analisis Disparitas\nPendapatan Daerah", fill=PURPLE_HV,
                      font=(FONT, max(15, int(min(w, h) * 0.036)), "bold"), justify="center")

    # ---- sisi kanan: latar gradien + kartu form di tengah
    def _tunda_kanan(self, _e=None):
        if self._rk:
            self.after_cancel(self._rk)
        self._rk = self.after(40, self._gambar_kanan)

    def _gambar_kanan(self):
        w, h = self.kanan.winfo_width(), self.kanan.winfo_height()
        if w < 80 or h < 80:
            return
        c = self.kanan
        c.delete("all")
        gradien_latar(c, w, h)
        c.create_line(w * 0.80, -20, w * 1.06, h * 0.12, width=30, capstyle="round", fill=PURPLE)
        c.create_line(-w * 0.06, h * 0.90, w * 0.18, h * 1.06, width=30, capstyle="round", fill=CYAN)
        c.create_line(0, 0, 0, h, fill=BORDER)
        self._tengahkan()

    def _tengahkan(self, _e=None):
        """Kartu tepat di tengah (vertikal & horizontal). Bila layar terlalu pendek, kartu bisa digulir dengan mouse."""
        try:
            H, W = self.kanan.winfo_height(), self.kanan.winfo_width()
            if H < 80:
                return
            self.card.update_idletasks()
            ch = self.card.winfo_reqheight()
            lebar = max(300, min(W - 48, 440))
            if ch + 24 <= H:
                self._geser = 0
                self.card.place(relx=0.5, rely=0.5, y=0, anchor="center", relwidth=lebar / W)
            else:
                self._geser = min(0, max(H - ch - 24, self._geser))
                self.card.place(relx=0.5, rely=0.0, y=12 + self._geser, anchor="n", relwidth=lebar / W)
        except tk.TclError:
            pass

    def _roda(self, e):
        if self.card.winfo_reqheight() + 24 > self.kanan.winfo_height():
            self._geser += 40 if e.delta > 0 else -40
            self._tengahkan()

    # ---- komponen
    def _entry(self, parent, label, show=None, ph=""):
        ctk.CTkLabel(parent, text=label, font=self.f_lbl, text_color=MUTED).pack(anchor="w", pady=(6, 2))
        e = ctk.CTkEntry(parent, height=40, width=220, font=self.f_txt, fg_color=BG_DEEP, border_color=BORDER,
                         text_color="white", placeholder_text=ph, show=show or "")
        e.pack(fill="x")
        return e

    def _tampil(self, frame):
        for f in (self.f_login, self.f_reg):
            f.pack_forget()
        frame.pack(fill="both", expand=True, padx=26, pady=22)
        self._geser = 0
        self.after(30, self._tengahkan)

    def _toggle(self, var, entries):
        for e in entries:
            e.configure(show="" if var.get() else "\u2022")

    def _build_login(self):
        f = self.f_login
        ctk.CTkLabel(f, text="Masuk", font=ctk.CTkFont(size=32, weight="bold"), text_color=CYAN).pack(anchor="w")
        ctk.CTkLabel(f, text="Silakan login untuk membuka dashboard.", font=self.f_txt, text_color=MUTED).pack(anchor="w", pady=(2, 8))
        self.e_user = self._entry(f, "Username", ph="contoh: admin_kota")
        self.e_pass = self._entry(f, "Password", show="\u2022", ph="Masukkan password")
        self.v_show1 = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(f, text="Tampilkan password", variable=self.v_show1, font=self.f_txt, text_color=MUTED,
                        fg_color=CYAN, hover_color=CYAN_HV, border_color=BORDER, checkmark_color=BG_DEEP,
                        command=lambda: self._toggle(self.v_show1, [self.e_pass])).pack(anchor="w", pady=(12, 4))
        self.l_err1 = ctk.CTkLabel(f, text="", text_color=BAD, wraplength=250, justify="left", font=self.f_txt, height=20)
        self.l_err1.pack(anchor="w", pady=(4, 4))
        tombol(f, "MASUK", self._masuk, "primary", 220).pack(fill="x", pady=(4, 8))
        ctk.CTkButton(f, text="Belum punya akun?  Daftar sekarang", fg_color="transparent", hover_color="#1F1F78",
                      text_color=PURPLE_HV, font=self.f_txt, command=lambda: (self._tampil(self.f_reg), self.r_nama.focus())).pack()
        for e in (self.e_user, self.e_pass):
            e.bind("<Return>", lambda ev: self._masuk())

    def _build_reg(self):
        f = self.f_reg
        ctk.CTkLabel(f, text="Daftar Akun", font=ctk.CTkFont(size=32, weight="bold"), text_color=PURPLE_HV).pack(anchor="w")
        ctk.CTkLabel(f, text="Buat akun baru untuk menggunakan SIDISPA.", font=self.f_txt, text_color=MUTED).pack(anchor="w", pady=(2, 4))
        self.r_nama = self._entry(f, "Nama Lengkap", ph="Nama Anda")
        self.r_user = self._entry(f, "Username", ph="4-20 karakter (huruf, angka, _)")
        self.r_pass = self._entry(f, "Password", show="\u2022", ph="Min. 8 karakter, huruf + angka")
        self.r_pass2 = self._entry(f, "Konfirmasi Password", show="\u2022", ph="Ulangi password")
        self.v_show2 = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(f, text="Tampilkan password", variable=self.v_show2, font=self.f_txt, text_color=MUTED,
                        fg_color=PURPLE, hover_color=PURPLE_HV, border_color=BORDER, checkmark_color="white",
                        command=lambda: self._toggle(self.v_show2, [self.r_pass, self.r_pass2])).pack(anchor="w", pady=(10, 2))
        self.l_err2 = ctk.CTkLabel(f, text="", text_color=BAD, wraplength=250, justify="left", font=self.f_txt, height=20)
        self.l_err2.pack(anchor="w", pady=(2, 2))
        tombol(f, "DAFTAR", self._daftar, "purple", 220).pack(fill="x", pady=(2, 6))
        ctk.CTkButton(f, text="Sudah punya akun?  Masuk", fg_color="transparent", hover_color="#1F1F78", text_color=CYAN,
                      font=self.f_txt, command=lambda: (self._tampil(self.f_login), self.e_user.focus())).pack()
        for e in (self.r_nama, self.r_user, self.r_pass, self.r_pass2):
            e.bind("<Return>", lambda ev: self._daftar())

    # ---- aksi
    def _masuk(self):
        try:
            self.user = self.auth.login(self.e_user.get(), self.e_pass.get())
        except ValueError as e:
            self.l_err1.configure(text=str(e), text_color=BAD)
            self.e_pass.delete(0, "end")
            return
        except Exception as e:  # noqa: BLE001
            self.l_err1.configure(text=f"Gagal masuk: {e}", text_color=BAD)
            return
        self.quit()

    def _daftar(self):
        try:
            self.auth.register(self.r_nama.get(), self.r_user.get(), self.r_pass.get(), self.r_pass2.get())
        except ValueError as e:
            self.l_err2.configure(text=str(e))
            return
        except Exception as e:  # noqa: BLE001
            self.l_err2.configure(text=f"Gagal menyimpan akun: {e}")
            return
        uname = self.r_user.get().strip()
        for e in (self.r_nama, self.r_user, self.r_pass, self.r_pass2):
            e.delete(0, "end")
        self.l_err2.configure(text="")
        self._tampil(self.f_login)
        self.e_user.delete(0, "end")
        self.e_user.insert(0, uname)
        self.e_pass.focus()
        self.l_err1.configure(text="Akun berhasil dibuat. Silakan masuk.", text_color=GOOD)


# ------------------------------------------------------------------ JENDELA UTAMA
class MainView(ctk.CTk):
    def __init__(self, ctl, user):
        super().__init__()
        self.ctl, self.user = ctl, user
        self._hasil_cache, self._ring, self._tahun_view, self.notif, self._rank = None, None, None, [], []
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=BG)
        self.title(f"{APP_NAMA} v{APP_VERSI} - {APP_NAMA_LENGKAP}")
        atur_jendela(self, 1440, 900, 1100, 700)
        self.protocol("WM_DELETE_WINDOW", self.quit)
        self.grid_columnconfigure(1, weight=1)       # kolom konten melebar mengikuti jendela
        self.grid_rowconfigure(0, weight=1)
        self.f_b = ctk.CTkFont(size=15, weight="bold")
        self.f_h2 = ctk.CTkFont(size=22, weight="bold")
        self.f_btn = ctk.CTkFont(size=14, weight="bold")
        self.f_txt = ctk.CTkFont(size=14)
        self.f_small = ctk.CTkFont(size=12)
        self.f_mono = ctk.CTkFont(family="Consolas", size=13)

        self._sidebar()
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=18, pady=(16, 8))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        self._topbar(main)
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew", pady=(14, 0))
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.pages = {}
        for key, builder in [("dashboard", self._pg_dashboard), ("data", self._pg_data), ("hasil", self._pg_hasil),
                             ("tahun", self._pg_tahun), ("grafik", self._pg_grafik), ("hukum", self._pg_hukum),
                             ("distribusi", self._pg_distribusi)]:
            if key == "dashboard":      # dashboard dapat di-scroll agar muat di layar laptop kecil
                f = ctk.CTkScrollableFrame(self.content, fg_color="transparent", scrollbar_button_color="#4A43D6",
                                           scrollbar_button_hover_color=CYAN)
            else:
                f = ctk.CTkFrame(self.content, fg_color="transparent")
            f.grid(row=0, column=0, sticky="nsew")
            f.grid_remove()
            self.pages[key] = f
            builder(f)
        self._footer()
        self._style_trees()
        self.bind("<Control-o>", lambda e: self.ctl.impor())
        self.bind("<F5>", lambda e: self.ctl.jalankan())
        self.navigasi("dashboard")

    # ------------------------------------------------------------ kerangka
    def _sidebar(self):
        sb = ctk.CTkFrame(self, fg_color=BG_DEEP, corner_radius=0, width=230)
        sb.grid(row=0, column=0, sticky="nsew")
        sb.pack_propagate(False)
        self.nav = {}
        # Elemen bawah dipasang DULU agar tombol Keluar selalu terlihat, walau layar pendek
        ctk.CTkLabel(sb, text=f"v{APP_VERSI}", font=self.f_small, text_color=PURPLE_HV).pack(side="bottom", pady=(0, 10))
        self.ico_keluar = ctk.CTkImage(light_image=buat_ikon_keluar(64), dark_image=buat_ikon_keluar(64), size=(20, 20))
        ctk.CTkButton(sb, text="   Keluar", image=self.ico_keluar, compound="left", anchor="w", height=42,
                      corner_radius=12, fg_color=PANEL2, hover_color="#3A33B8", text_color=SIDE_TXT,
                      font=self.f_btn, command=self.ctl.logout).pack(side="bottom", fill="x", padx=14, pady=(0, 6))
        logo = ctk.CTkFrame(sb, fg_color="transparent")
        logo.pack(fill="x", padx=16, pady=(20, 6))
        self.img_logo = ctk.CTkImage(light_image=buat_logo(220), dark_image=buat_logo(220), size=(52, 52))
        ctk.CTkLabel(logo, image=self.img_logo, text="", width=52, height=52).pack(side="left")
        tx = ctk.CTkFrame(logo, fg_color="transparent")
        tx.pack(side="left", padx=12)
        ctk.CTkLabel(tx, text=APP_NAMA, font=ctk.CTkFont(size=22, weight="bold"), text_color="white").pack(anchor="w")
        ctk.CTkLabel(tx, text="Analisis Disparitas PAD", font=self.f_small, text_color=PURPLE_HV).pack(anchor="w")

        def judul(t):
            ctk.CTkLabel(sb, text=t.upper(), font=ctk.CTkFont(size=12, weight="bold"), text_color=CYAN).pack(
                anchor="w", padx=22, pady=(12, 3))

        def item(teks, cmd):
            b = ctk.CTkButton(sb, text=teks, anchor="w", height=40, corner_radius=12, fg_color="transparent",
                              hover_color="#25257A", text_color=SIDE_TXT, font=self.f_btn, command=cmd)
            b.pack(fill="x", padx=12, pady=1)
            return b

        for sec, items in MENU:
            judul(sec)
            for key, ikon, nama in items:
                self.nav[key] = item(f"  {ikon}   {nama}", lambda k=key: self.navigasi(k))
        judul("Pengaturan")
        item("  \u2139   Tentang Aplikasi", self.tentang)
        dk = tk.Canvas(sb, height=80, bg=BG_DEEP, highlightthickness=0)       # hiasan; hilang otomatis bila layar pendek
        dk.pack(side="bottom", fill="x", pady=(4, 4))
        dk.bind("<Configure>", lambda e: self._dekor_kecil(dk, e.width, e.height))

    @staticmethod
    def _dekor_kecil(cv, w, h):
        cv.delete("all")
        rng = random.Random(3)
        pts = [(rng.uniform(8, w - 8), rng.uniform(8, h - 8)) for _ in range(16)]
        for i, a in enumerate(pts):
            for b in pts[i + 1:]:
                if (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 < 2400:
                    cv.create_line(a[0], a[1], b[0], b[1], fill="#3A39A8")
        for x, y in pts:
            cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill=rng.choice([CYAN, PURPLE_HV, BLUE]), outline="")
        cv.create_line(-10, h - 8, w * 0.5, h - 8, width=10, capstyle="round", fill=PURPLE)

    def _topbar(self, main):
        tb = ctk.CTkFrame(main, fg_color=PANEL2, corner_radius=18, height=72, border_width=1, border_color=BORDER)
        tb.grid(row=0, column=0, sticky="ew")
        tb.grid_propagate(False)
        tb.grid_rowconfigure(0, weight=1)
        tb.grid_columnconfigure(1, weight=1)
        sap = ctk.CTkFrame(tb, fg_color="transparent")
        sap.grid(row=0, column=0, padx=(22, 10), sticky="w")
        ctk.CTkLabel(sap, text="Selamat Datang,", font=self.f_small, text_color=MUTED).pack(anchor="w")
        self.lbl_sapa = ctk.CTkLabel(sap, text=self.user["nama"], font=self.f_b, text_color=WARN)
        self.lbl_sapa.pack(anchor="w")
        self.lbl_judul = ctk.CTkLabel(tb, text="", font=ctk.CTkFont(size=22, weight="bold"), text_color=CYAN)
        self.lbl_judul.grid(row=0, column=1)
        th = ctk.CTkFrame(tb, fg_color="transparent")
        th.grid(row=0, column=2, padx=8)
        ctk.CTkLabel(th, text="Tahun", font=self.f_txt, text_color=MUTED).pack(side="left", padx=(0, 8))
        self.opt_tahun = ctk.CTkOptionMenu(th, values=["-"], width=104, height=38, font=self.f_btn, fg_color=PANEL,
                                           button_color=PURPLE, button_hover_color=PURPLE_HV, dropdown_fg_color=PANEL,
                                           command=lambda v: self.ctl.pilih_tahun(v))
        self.opt_tahun.pack(side="left")
        ctk.CTkButton(tb, text="\U0001F514", width=44, height=44, corner_radius=22, fg_color="transparent",
                      hover_color=PANEL, text_color=WARN, font=ctk.CTkFont(size=22),
                      command=self.lihat_notif).grid(row=0, column=3)
        self.btn_avatar = ctk.CTkButton(tb, text="", image=self._img_avatar(), width=52, height=52, corner_radius=26,
                                        fg_color="transparent", hover_color=PANEL, command=self.edit_profil)
        self.btn_avatar.grid(row=0, column=4, padx=(4, 16))

    def _img_avatar(self):
        h = (self.user["nama"].strip()[:1] or "?").upper()
        self._av_pil = buat_avatar(h, 96)
        return ctk.CTkImage(light_image=self._av_pil, dark_image=self._av_pil, size=(46, 46))

    def _footer(self):
        f = ctk.CTkFrame(self, fg_color=BG_DEEP, corner_radius=0, height=36)
        f.grid(row=1, column=0, columnspan=2, sticky="ew")
        f.grid_columnconfigure(0, weight=1)
        self.status = ctk.CTkLabel(f, text="Siap. Impor data atau muat data contoh untuk memulai.",
                                   text_color="white", anchor="w", font=self.f_txt)
        self.status.grid(row=0, column=0, sticky="w", padx=16, pady=4)
        self.bar = ctk.CTkProgressBar(f, mode="indeterminate", width=160, height=8, progress_color=CYAN)
        self.bar.grid(row=0, column=1, padx=10)
        self.bar.grid_remove()
        ctk.CTkLabel(f, text=f"\u00A9 {TAHUN} {PEMEGANG_HAK}. Dilindungi UU No. 28 Tahun 2014 tentang Hak Cipta.",
                     text_color=PURPLE_HV, font=self.f_small).grid(row=0, column=2, padx=16)

    def navigasi(self, key):
        for f in self.pages.values():
            f.grid_remove()
        self.pages[key].grid()
        for k, b in self.nav.items():
            b.configure(fg_color=CYAN if k == key else "transparent", text_color=BG_DEEP if k == key else SIDE_TXT)
        self.lbl_judul.configure(text=JUDUL[key])
        if key == "dashboard":
            self.refresh_ringkasan()

    def _head(self, parent, teks, row=0):
        h = ctk.CTkFrame(parent, fg_color="transparent")
        h.grid(row=row, column=0, sticky="ew", pady=(0, 10))
        lbl = ctk.CTkLabel(h, text=teks, font=self.f_h2, text_color="white")
        lbl.pack(side="left")
        h.lbl = lbl
        return h

    def _panel(self, parent, **kw):
        return ctk.CTkFrame(parent, fg_color=PANEL, corner_radius=18, border_width=1, border_color=BORDER, **kw)

    def _tabel(self, parent, cols, heads, widths, anchors):
        wrap = self._panel(parent)
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)
        tr = ttk.Treeview(wrap, columns=cols, show="headings", selectmode="extended", style="S.Treeview")
        for c, h, w, a in zip(cols, heads, widths, anchors):
            tr.heading(c, text=h, anchor=a)
            tr.column(c, width=w, minwidth=60, anchor=a, stretch=True)
        sb = ctk.CTkScrollbar(wrap, command=tr.yview, button_color="#4A43D6", button_hover_color=CYAN)
        tr.configure(yscrollcommand=sb.set)
        tr.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        sb.grid(row=0, column=1, sticky="ns", pady=10, padx=(0, 6))
        return wrap, tr

    # ------------------------------------------------------------ Dashboard
    def _tile(self, parent, col, judul, aksen, aktif=False):
        f = ctk.CTkFrame(parent, corner_radius=18, fg_color="#4A2FD6" if aktif else PANEL2,
                         border_width=2 if aktif else 1, border_color=CYAN if aktif else BORDER)
        f.grid(row=0, column=col, sticky="nsew", padx=6)
        ctk.CTkFrame(f, height=5, corner_radius=3, fg_color=aksen).pack(fill="x", padx=28, pady=(14, 0))
        ctk.CTkLabel(f, text=judul.upper(), font=ctk.CTkFont(size=12, weight="bold"), text_color=MUTED).pack(pady=(10, 0))
        v = ctk.CTkLabel(f, text="-", font=ctk.CTkFont(size=34, weight="bold"), text_color="white" if aktif else CYAN)
        v.pack(pady=(2, 0))
        k = ctk.CTkLabel(f, text="Belum dihitung", font=ctk.CTkFont(size=12, weight="bold"), text_color=MUTED)
        k.pack(pady=(0, 16))
        return v, k

    def _pg_dashboard(self, p):
        p.grid_columnconfigure(0, weight=1)
        PX = (0, 8)                                           # jarak kanan agar tidak menempel scrollbar
        # ---- banner sambutan
        ban = ctk.CTkFrame(p, fg_color=PANEL2, corner_radius=22, border_width=2, border_color=BORDER)
        ban.grid(row=0, column=0, sticky="ew", padx=PX)
        ban.grid_columnconfigure(0, weight=1)
        dk = tk.Canvas(ban, width=360, height=130, bg=PANEL2, highlightthickness=0)
        for (x1, y1, x2, y2, lb, wr) in [(200, -20, 330, 110, 42, CYAN), (270, -20, 360, 70, 26, PURPLE), (120, 20, 170, 70, 18, BLUE)]:
            dk.create_line(x1, y1, x2, y2, width=lb, capstyle="round", fill=wr)
        dk.place(relx=1.0, x=-26, y=26, anchor="ne")
        tk.Misc.lower(dk)          # Canvas.lower() bawaan butuh argumen; pakai versi widget umum
        kiri = ctk.CTkFrame(ban, fg_color="transparent")
        kiri.grid(row=0, column=0, sticky="w", padx=30, pady=22)
        n = datetime.datetime.now()
        ctk.CTkLabel(kiri, text=f"\u25CF  {HARI[n.weekday()]}, {n.day} {BULAN[n.month - 1]} {n.year}", font=self.f_small,
                     text_color=CYAN).pack(anchor="w")
        baris = ctk.CTkFrame(kiri, fg_color="transparent")
        baris.pack(anchor="w", pady=(2, 0))
        big = ctk.CTkFont(size=30, weight="bold")
        ctk.CTkLabel(baris, text="Halo, ", font=big, text_color="white").pack(side="left")
        self.lbl_halo = ctk.CTkLabel(baris, text=f"{self.user['nama'].split()[0]} !", font=big, text_color=CYAN)
        self.lbl_halo.pack(side="left")
        ctk.CTkLabel(kiri, justify="left", wraplength=380, font=self.f_txt, text_color=MUTED,
                     text=f"Selamat datang di {APP_NAMA}, {INSTANSI}. Analisis disparitas pendapatan daerah "
                          f"multi-tahun secara otomatis dan konsisten.").pack(anchor="w", pady=(4, 8))
        self.lbl_thn = ctk.CTkLabel(kiri, text="Tahun analisis: -", font=self.f_btn, text_color=WARN, fg_color=PANEL,
                                    corner_radius=10, height=30)
        self.lbl_thn.pack(anchor="w")
        pills = ctk.CTkFrame(ban, fg_color="transparent")
        pills.grid(row=0, column=1, padx=26, pady=16)
        self.pill = []
        for i, cap in enumerate(["Daerah", "Tahun Data", "Total PAD (Rp miliar)", "Penduduk (jiwa)"]):
            f = ctk.CTkFrame(pills, fg_color=PANEL, corner_radius=16, width=190, height=70, border_width=1, border_color=CYAN)
            f.grid(row=i // 2, column=i % 2, padx=6, pady=5)
            f.pack_propagate(False)
            v = ctk.CTkLabel(f, text="0", font=ctk.CTkFont(size=22, weight="bold"), text_color=CYAN)
            v.pack(pady=(8, 0))
            ctk.CTkLabel(f, text=cap, font=self.f_small, text_color=MUTED).pack()
            self.pill.append(v)

        # ---- kartu indikator
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew", pady=14, padx=PX)
        self.kpi = {}
        aksen = [CYAN, PURPLE, BLUE, PURPLE_HV, CYAN_HV]
        for i, k in enumerate(["Indeks Williamson", "Koefisien Gini", "Indeks Theil", "Koefisien Variasi", "Rasio Maks/Min"]):
            row.grid_columnconfigure(i, weight=1, uniform="kpi")
            self.kpi[k] = self._tile(row, i, k, aksen[i], aktif=(i == 0))

        # ---- bawah: peringkat (kiri) | kesimpulan + aksi (kanan)
        low = ctk.CTkFrame(p, fg_color="transparent")
        low.grid(row=2, column=0, sticky="nsew", padx=PX)
        low.grid_columnconfigure(0, weight=3)
        low.grid_columnconfigure(1, weight=2, minsize=320)
        rk = self._panel(low)
        rk.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        rk.grid_columnconfigure(0, weight=1)
        rk.grid_rowconfigure(1, weight=1)
        hd = ctk.CTkFrame(rk, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 6))
        ctk.CTkLabel(hd, text="Peringkat PAD per Kapita", font=self.f_h2, text_color="white").pack(side="left")
        for t, c in [("Rendah", BAD), ("Sedang", WARN), ("Tinggi", GOOD)]:
            ctk.CTkLabel(hd, text=f"\u25CF {t}", font=self.f_small, text_color=c).pack(side="right", padx=(8, 0))
        self.rank = tk.Canvas(rk, width=420, height=330, bg=PANEL, highlightthickness=0)
        self.rank.grid(row=1, column=0, sticky="nsew", padx=22, pady=(0, 18))
        self.rank.bind("<Configure>", self.gambar_rank)
        kn = ctk.CTkFrame(low, fg_color="transparent")
        kn.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        kn.grid_columnconfigure(0, weight=1)
        kn.grid_rowconfigure(0, weight=1)
        kes = self._panel(kn)
        kes.grid(row=0, column=0, sticky="nsew")
        self.kes_judul = ctk.CTkLabel(kes, text="Kesimpulan Otomatis", font=self.f_h2, text_color="white")
        self.kes_judul.pack(anchor="w", padx=22, pady=(18, 4))
        self.kes = ctk.CTkTextbox(kes, height=170, wrap="word", font=ctk.CTkFont(size=15), fg_color=PANEL,
                                  text_color="#DCE6FA", border_width=0)
        self.kes.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        self._set_kes("Belum ada hasil. Muat data lalu klik \u201CJalankan Analisis\u201D.")
        aksi = self._panel(kn)
        aksi.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        ctk.CTkLabel(aksi, text="Aksi Cepat", font=self.f_h2, text_color="white").pack(anchor="w", padx=22, pady=(16, 8))
        tombol(aksi, "Muat Data Contoh", lambda: self.ctl.contoh(), "ghost", 260).pack(padx=22, pady=4, fill="x")
        tombol(aksi, "Impor CSV / Excel", lambda: self.ctl.impor(), "ghost", 260).pack(padx=22, pady=4, fill="x")
        tombol(aksi, "\u25B6  Jalankan Analisis", lambda: self.ctl.jalankan(), "primary", 260).pack(padx=22, pady=(4, 18), fill="x")

    def _set_kes(self, teks):
        self.kes.configure(state="normal")
        self.kes.delete("1.0", "end")
        self.kes.insert("1.0", teks)
        self.kes.configure(state="disabled")

    def gambar_rank(self, _e=None):
        """Grafik batang kapsul neon: peringkat PAD per kapita (maks. 8 daerah teratas)."""
        cv = self.rank
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 80 or h < 80:
            return
        cv.delete("all")
        if not self._rank:
            cv.create_text(w / 2, h / 2, text="Belum ada hasil.\nJalankan analisis untuk melihat peringkat.",
                           fill=MUTED, font=(FONT, 13), justify="center")
            return
        warna = {"Tinggi": GOOD, "Sedang": WARN, "Rendah": BAD}
        mx = max(d[1] for d in self._rank) or 1
        rowh, lab, val = h / len(self._rank), 140, 84
        x0, x1 = lab + 8, w - val - 14
        for i, (nm, pc, kat) in enumerate(self._rank):
            y = rowh * (i + 0.5)
            cv.create_text(2, y, text=nm.replace("Kecamatan ", "Kec. ")[:18], anchor="w", fill="white", font=(FONT, 12, "bold"))
            cv.create_line(x0, y, x1, y, width=16, capstyle="round", fill="#2B2B96")
            cv.create_line(x0, y, x0 + max(1, (x1 - x0) * pc / mx), y, width=16, capstyle="round", fill=warna[kat])
            cv.create_text(w - 2, y, text=f"{fmt_id(pc / 1000)} rb", anchor="e", fill=MUTED, font=(FONT, 12, "bold"))

    def refresh_ringkasan(self):
        daerah, per = set(), {}
        for r in self.get_rows():
            daerah.add(str(r[0]).strip().lower())
            try:
                th, pad, pen = int(parse_angka(r[1])), parse_angka(r[2]), parse_angka(r[3])
            except ValueError:
                continue
            a = per.setdefault(th, [0.0, 0.0])
            a[0] += pad
            a[1] += pen
        sel = int(self._tahun_view) if self._tahun_view and int(self._tahun_view) in per else (max(per) if per else None)
        pad, pen = per.get(sel, [0.0, 0.0])
        for v, t in zip(self.pill, [str(len(daerah)), str(len(per)), fmt_id(pad / 1e9, 1), fmt_id(pen)]):
            v.configure(text=t)

    # ------------------------------------------------------------ Data Masukan
    def _pg_data(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(2, weight=1)
        h = self._head(p, "Data PAD dan Jumlah Penduduk per Tahun")
        tombol(h, "\u25B6  Jalankan Analisis (F5)", lambda: self.ctl.jalankan(), "primary", 230).pack(side="right")
        bar = ctk.CTkFrame(p, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for txt, cmd in [("Impor CSV/Excel", self.ctl.impor), ("Data Contoh", self.ctl.contoh),
                         ("+ Tambah Baris", self.tambah_baris), ("Hapus Terpilih", self.hapus_terpilih),
                         ("Bersihkan", self.bersihkan)]:
            tombol(bar, txt, cmd, "ghost", 150).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(bar, text="Klik ganda sel untuk mengedit.", text_color=MUTED, font=self.f_txt).pack(side="left", padx=8)
        wrap, self.tree = self._tabel(p, ("Daerah", "Tahun", "PAD", "Penduduk"), ["Daerah", "Tahun", "PAD (Rp)", "Penduduk (jiwa)"],
                                      [420, 120, 300, 260], ["w", "center", "center", "center"])
        wrap.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", self._edit_sel)

    def _retag(self):
        for i, iid in enumerate(self.tree.get_children()):
            self.tree.item(iid, tags=("odd",) if i % 2 else ())

    def _edit_sel(self, event):
        """Editor sel: Entry ditempatkan dengan place() tepat di atas sel (koordinat piksel)."""
        t = self.tree
        if t.identify("region", event.x, event.y) != "cell":
            return
        row, col = t.identify_row(event.y), int(t.identify_column(event.x)[1:]) - 1
        x, y, w, h = t.bbox(row, col)
        ent = tk.Entry(t, relief="flat", bd=1, highlightthickness=1, font=(FONT, 13), justify="left" if col == 0 else "center")
        ent.place(x=x, y=y, width=w, height=h)
        ent.insert(0, t.item(row, "values")[col])
        ent.focus()
        ent.select_range(0, "end")
        done = {"v": False}

        def simpan(_e=None):
            if done["v"]:
                return
            done["v"] = True
            vals, val = list(t.item(row, "values")), ent.get().strip()
            if col > 0:
                try:
                    num = parse_angka(val)
                    val = str(int(num)) if col == 1 else fmt_id(num)
                except ValueError:
                    self.toast("Masukkan angka yang valid.", ok=False)
                    val = vals[col]
            vals[col] = val
            t.item(row, values=vals)
            ent.destroy()
            self.refresh_ringkasan()

        ent.bind("<Return>", simpan)
        ent.bind("<FocusOut>", simpan)
        ent.bind("<Escape>", lambda e: (done.update(v=True), ent.destroy()))

    def get_rows(self):
        return [tuple(self.tree.item(i, "values")) for i in self.tree.get_children()]

    def set_rows(self, rows):
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            self.tree.insert("", "end", values=r)
        self._retag()
        self.refresh_ringkasan()

    def tambah_baris(self):
        self.tree.insert("", "end", values=("Daerah Baru", str(TAHUN), "0", "0"))
        self._retag()
        self.refresh_ringkasan()

    def hapus_terpilih(self):
        for iid in self.tree.selection():
            self.tree.delete(iid)
        self._retag()
        self.refresh_ringkasan()

    def bersihkan(self):
        if self.tree.get_children() and messagebox.askyesno("Konfirmasi", "Hapus semua data?"):
            self.set_rows([])

    # ------------------------------------------------------------ Hasil Analisis
    def _pg_hasil(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=1)
        self.h_hasil = self._head(p, "Peringkat PAD per Kapita")
        for txt, cmd in [("Laporan .txt", self.ctl.ekspor_txt), ("CSV", self.ctl.ekspor_csv), ("Excel", self.ctl.ekspor_xlsx)]:
            tombol(self.h_hasil, f"Ekspor {txt}", cmd, "primary", 170).pack(side="right", padx=(8, 0))
        cols = ("No", "Daerah", "PAD", "Penduduk", "PC", "PangsaPAD", "PangsaPddk", "Indeks", "Kategori")
        heads = ["No", "Daerah", "PAD (Rp)", "Penduduk", "PAD/Kapita (Rp)", "Pangsa PAD %", "Pangsa Pddk %", "Indeks thd Rata2 %", "Kategori"]
        wrap, self.tr = self._tabel(p, cols, heads, [60, 240, 200, 130, 180, 140, 150, 170, 120],
                                    ["center", "w"] + ["center"] * 7)
        wrap.grid(row=1, column=0, sticky="nsew")

    def tampil_hasil(self, ix, hasil, lorenz, kesimpulan, tahun, pindah=True):
        self._hasil_cache = (ix, hasil, lorenz)
        self._tahun_view = str(tahun)
        pastel = {"Rendah": GOOD, "Sedang": WARN, "Tinggi": BAD}   # disparitas tinggi = merah
        nilai = {"Indeks Williamson": (fmt_id(ix["Indeks Williamson"], 4), ix["Kategori Williamson"]),
                 "Koefisien Gini": (fmt_id(ix["Koefisien Gini"], 4), ix["Kategori Gini"]),
                 "Indeks Theil": (fmt_id(ix["Indeks Theil"], 4), None),
                 "Koefisien Variasi": (fmt_id(ix["Koefisien Variasi"], 4), None),
                 "Rasio Maks/Min": (fmt_id(ix["Rasio Maks/Min"], 2) + "x", None)}
        for k, (v, kat) in nilai.items():
            self.kpi[k][0].configure(text=v)
            self.kpi[k][1].configure(text=f"Disparitas {kat}" if kat else "Indikator pendukung", text_color=pastel.get(kat, MUTED))
        self._set_kes(kesimpulan)
        self.lbl_thn.configure(text=f"Tahun analisis: {tahun}")
        self._rank = [(r["Daerah"], float(r["PAD per Kapita"]), r["Kategori"]) for _, r in hasil.head(8).iterrows()]
        self.gambar_rank()
        self.kes_judul.configure(text=f"Kesimpulan Otomatis - Tahun {tahun}")
        self.h_hasil.lbl.configure(text=f"Peringkat PAD per Kapita - Tahun {tahun}")
        self.tr.delete(*self.tr.get_children())
        for i, (_, r) in enumerate(hasil.iterrows()):
            self.tr.insert("", "end", tags=(r["Kategori"],) + (("odd",) if i % 2 else ()), values=(
                r["Peringkat"], r["Daerah"], fmt_id(r["PAD"]), fmt_id(r["Penduduk"]), fmt_id(r["PAD per Kapita"]),
                fmt_id(r["Pangsa PAD (%)"], 2), fmt_id(r["Pangsa Penduduk (%)"], 2),
                fmt_id(r["Indeks thd Rata-rata (%)"], 1), r["Kategori"]))
        self.refresh_ringkasan()
        self.gambar()
        if pindah:
            self.navigasi("dashboard")

    def set_tahun_list(self, daftar, aktif):
        self.opt_tahun.configure(values=[str(t) for t in daftar] or ["-"])
        self.opt_tahun.set(str(aktif))
        self._tahun_view = str(aktif)

    # ------------------------------------------------------------ Tabel Tahun
    def _pg_tahun(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=2)
        p.grid_rowconfigure(3, weight=3)
        self._head(p, "Indikator Disparitas per Tahun", row=0)
        cols = ("Tahun", "Jml", "TotalPAD", "PCrata", "IW", "Gini", "Theil", "Rasio", "Tren")
        heads = ["Tahun", "Jml Daerah", "Total PAD (Rp miliar)", "PAD/Kapita Rata2 (Rp)", "Williamson", "Gini", "Theil",
                 "Rasio Maks/Min", "Tren Disparitas"]
        w1, self.trt = self._tabel(p, cols, heads, [90, 110, 190, 200, 120, 100, 100, 140, 160], ["center"] * 9)
        w1.grid(row=1, column=0, sticky="nsew")
        self._head(p, "PAD per Kapita per Daerah dan Tahun (Rp)", row=2).grid_configure(pady=(14, 10))
        w2, self.trp = self._tabel(p, ("Daerah",), ["Daerah"], [300], ["w"])
        w2.grid(row=3, column=0, sticky="nsew")

    def tampil_tahunan(self, ring, pivot):
        self._ring = ring
        self.trt.delete(*self.trt.get_children())
        for i, (_, r) in enumerate(ring.iterrows()):
            tag = (r["Tren Disparitas"],) + (("odd",) if i % 2 else ())
            self.trt.insert("", "end", tags=tag, values=(
                r["Tahun"], r["Jumlah Daerah"], fmt_id(r["Total PAD"] / 1e9, 1), fmt_id(r["PAD/Kapita Rata-rata"]),
                fmt_id(r["Williamson"], 4), fmt_id(r["Gini"], 4), fmt_id(r["Theil"], 4), fmt_id(r["Rasio Maks/Min"], 2) + "x",
                {"Melebar": "\u25B2 Melebar", "Menyempit": "\u25BC Menyempit", "Stabil": "\u25AC Stabil"}.get(r["Tren Disparitas"], "-")))
        cols = ["Daerah"] + [str(c) for c in pivot.columns]
        self.trp.configure(columns=cols)
        for i, c in enumerate(cols):
            a = "w" if i == 0 else "center"
            self.trp.heading(c, text="Daerah" if i == 0 else f"Tahun {c}", anchor=a)
            self.trp.column(c, width=300 if i == 0 else 170, minwidth=100, anchor=a, stretch=True)
        self.trp.delete(*self.trp.get_children())
        for i, (nama, r) in enumerate(pivot.iterrows()):
            self.trp.insert("", "end", tags=("odd",) if i % 2 else (),
                            values=[nama] + ["-" if pd.isna(v) else fmt_id(v) for v in r])

    # ------------------------------------------------------------ Visualisasi
    def _pg_grafik(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=1)
        h = self._head(p, "Visualisasi Disparitas")
        tombol(h, "Simpan Grafik (PNG)", self.ctl.simpan_grafik, "primary", 210).pack(side="right")
        wrap = self._panel(p)
        wrap.grid(row=1, column=0, sticky="nsew")
        wrap.grid_columnconfigure(0, weight=1)
        wrap.grid_rowconfigure(0, weight=1)
        self.fig = Figure(figsize=(10, 5), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=wrap)
        self.canvas.get_tk_widget().grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        self.gambar()

    def gambar(self):
        bg, fg = "#171766", "#E6EEFF"
        f = self.fig
        f.clear()
        f.set_facecolor(bg)

        def gaya(ax):
            ax.set_facecolor(bg)
            ax.tick_params(colors=fg, labelsize=10)
            for s in ax.spines.values():
                s.set_color("#4A43D6")
            ax.spines[["top", "right"]].set_visible(False)
            ax.grid(alpha=0.2, color="#8B8FE8")
            ax.title.set_color(fg)
            ax.xaxis.label.set_color(fg)
            ax.yaxis.label.set_color(fg)

        if self._hasil_cache is None:
            ax = f.add_subplot(111)
            ax.set_facecolor(bg)
            ax.text(0.5, 0.5, "Belum ada hasil. Jalankan analisis terlebih dahulu.", ha="center", va="center",
                    color="#8B8FE8", fontsize=14)
            ax.axis("off")
            self.canvas.draw()
            return
        ix, h, (X, Y) = self._hasil_cache
        warna = {"Tinggi": GOOD, "Sedang": WARN, "Rendah": BAD}
        gs = f.add_gridspec(2, 2, width_ratios=[1.1, 1])
        ax1, ax2, ax3 = f.add_subplot(gs[:, 0]), f.add_subplot(gs[0, 1]), f.add_subplot(gs[1, 1])
        d = h.iloc[::-1]
        ax1.barh(d["Daerah"], d["PAD per Kapita"] / 1000, color=[warna[k] for k in d["Kategori"]])
        ax1.axvline(ix["Rata-rata PAD per Kapita"] / 1000, color=CYAN, ls="--", lw=1.6,
                    label=f"Rata-rata Rp {fmt_id(ix['Rata-rata PAD per Kapita'] / 1000)} rb")
        ax1.set_title(f"PAD per Kapita {self._tahun_view} (Rp ribu/jiwa)", fontsize=13, fontweight="bold")
        ax1.legend(fontsize=9, loc="lower right", facecolor=bg, labelcolor=fg, edgecolor="none")
        ax2.plot(X, Y, color=CYAN, lw=2.2, label=f"Kurva Lorenz (Gini {fmt_id(ix['Koefisien Gini'], 3)})")
        ax2.plot([0, 1], [0, 1], color="#8B8FE8", ls="--", label="Pemerataan sempurna")
        ax2.fill_between(X, X, Y, color=CYAN, alpha=0.18)
        ax2.set_title("Kurva Lorenz PAD", fontsize=13, fontweight="bold")
        ax2.legend(fontsize=9, facecolor=bg, labelcolor=fg, edgecolor="none")
        if self._ring is not None and len(self._ring):
            yrs = [int(t) for t in self._ring["Tahun"]]
            ax3.plot(yrs, self._ring["Williamson"], marker="o", color=CYAN, lw=2.2, label="Williamson")
            ax3.plot(yrs, self._ring["Gini"], marker="o", color=PURPLE_HV, lw=2.2, label="Gini")
            ax3.set_xticks(yrs)
            if int(self._tahun_view) in yrs:
                ax3.axvline(int(self._tahun_view), color=WARN, ls=":", lw=1.5)
            ax3.legend(fontsize=9, facecolor=bg, labelcolor=fg, edgecolor="none")
        ax3.set_title("Tren Disparitas per Tahun", fontsize=13, fontweight="bold")
        for a in (ax1, ax2, ax3):
            gaya(a)
        f.tight_layout()
        self.canvas.draw()

    # ------------------------------------------------------------ Hak Cipta
    def _pg_hukum(self, p):
        p.grid_columnconfigure(0, weight=3)
        p.grid_columnconfigure(1, weight=2)
        p.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(p, text="Aspek Perlindungan Hukum Source Code", font=self.f_h2, text_color="white").grid(
            row=0, column=0, sticky="w", pady=(0, 10))
        ctk.CTkLabel(p, text="Generator Notice Hak Cipta", font=self.f_h2, text_color="white").grid(
            row=0, column=1, sticky="w", padx=(12, 0), pady=(0, 10))
        box = ctk.CTkTextbox(p, wrap="word", font=ctk.CTkFont(size=15), corner_radius=18, fg_color=PANEL,
                             text_color="#E6EEFF", border_width=1, border_color=BORDER)
        box.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        box.insert("1.0", TEKS_HUKUM)
        box.configure(state="disabled")
        kn = ctk.CTkScrollableFrame(p, fg_color=PANEL, corner_radius=18, border_width=1, border_color=BORDER)
        kn.grid(row=1, column=1, sticky="nsew", padx=(12, 0))
        kn.grid_columnconfigure(1, weight=1)
        self.v = {k: tk.StringVar(value=val) for k, val in {
            "program": f"{APP_NAMA} - {APP_NAMA_LENGKAP}", "pencipta": PENCIPTA,
            "pemegang": PEMEGANG_HAK, "tahun": str(TAHUN)}.items()}
        for i, (lbl, key) in enumerate([("Nama program", "program"), ("Pencipta", "pencipta"),
                                        ("Pemegang hak cipta", "pemegang"), ("Tahun rilis pertama", "tahun")]):
            ctk.CTkLabel(kn, text=lbl, font=self.f_txt, text_color=MUTED).grid(row=i, column=0, sticky="w", pady=6, padx=(10, 0))
            ctk.CTkEntry(kn, textvariable=self.v[key], height=40, font=self.f_txt, fg_color=ENTRY_BG, border_color=BORDER,
                         text_color="white").grid(row=i, column=1, sticky="ew", padx=(10, 10), pady=6)
        ctk.CTkLabel(kn, text="Jenis lisensi", font=self.f_txt, text_color=MUTED).grid(row=4, column=0, sticky="w", pady=6, padx=(10, 0))
        self.opt_lis = ctk.CTkOptionMenu(kn, values=list(LISENSI), height=40, font=self.f_txt, fg_color="#3A33B8",
                                         button_color=PURPLE, button_hover_color=PURPLE_HV, dropdown_fg_color=PANEL)
        self.opt_lis.grid(row=4, column=1, sticky="ew", padx=(10, 10), pady=6)
        b = ctk.CTkFrame(kn, fg_color="transparent")
        b.grid(row=5, column=0, columnspan=2, sticky="w", pady=8, padx=10)
        for txt, cmd in [("Buat Notice", self.ctl.buat_notice), ("Salin", self.ctl.salin_notice),
                         ("Simpan LICENSE.txt", self.ctl.simpan_notice)]:
            tombol(b, txt, cmd, "primary" if txt == "Buat Notice" else "ghost", 130 if txt != "Simpan LICENSE.txt" else 170).pack(side="left", padx=(0, 8))
        self.out = ctk.CTkTextbox(kn, height=250, font=self.f_mono, wrap="word", corner_radius=12, fg_color=ENTRY_BG, text_color="#E6EEFF")
        self.out.grid(row=6, column=0, columnspan=2, sticky="ew", padx=10)
        ctk.CTkLabel(kn, text="Sidik Jari Digital (SHA-256)", font=self.f_b, text_color="white").grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(18, 6), padx=10)
        r = ctk.CTkFrame(kn, fg_color="transparent")
        r.grid(row=8, column=0, columnspan=2, sticky="w", padx=10)
        tombol(r, "Hash Program Ini", self.ctl.hash_diri, "primary", 170).pack(side="left", padx=(0, 8))
        tombol(r, "Pilih File Lain...", self.ctl.hash_pilih, "ghost", 170).pack(side="left")
        self.hash_var = tk.StringVar(value="-")
        ctk.CTkEntry(kn, textvariable=self.hash_var, state="readonly", font=self.f_mono, height=40, fg_color=ENTRY_BG,
                     border_color=BORDER, text_color="white").grid(row=9, column=0, columnspan=2, sticky="ew", pady=8, padx=10)
        ctk.CTkLabel(kn, text="Simpan hash beserta tanggal rilis pada arsip dinas sebagai bukti isi file tidak berubah. "
                              "Ini pelengkap, bukan pengganti pencatatan DJKI.", text_color=MUTED, justify="left",
                     wraplength=380).grid(row=10, column=0, columnspan=2, sticky="w", padx=10, pady=(0, 10))

    def get_notice_input(self):
        v = {k: x.get().strip() for k, x in self.v.items()}
        return v["program"], v["pencipta"], v["pemegang"], v["tahun"], self.opt_lis.get()

    def set_notice(self, teks):
        self.out.delete("1.0", "end")
        self.out.insert("1.0", teks)

    def get_notice(self):
        return self.out.get("1.0", "end").strip()

    # ------------------------------------------------------------ Distribusi
    def _pg_distribusi(self, p):
        p.grid_columnconfigure(0, weight=1)
        self._head(p, "Skrip Python menjadi Standalone Executable (.exe)")
        row = ctk.CTkFrame(p, fg_color="transparent")
        row.grid(row=1, column=0, sticky="ew")
        perintah = DisparitasModel.perintah_build("sidispa_app.py" if getattr(sys, "frozen", False) else os.path.basename(__file__))
        langkah = [("1. Install PyInstaller", "Gunakan paket installer standar dari PyPI via terminal.", perintah[0]),
                   ("2. Build Executable", "Kompilasi skrip tunggal tanpa membuka konsol terminal.", perintah[1]),
                   ("3. Siap Didistribusikan", "File .exe tersimpan di folder dist/ dan siap dijalankan di PC pengguna.", perintah[2])]
        for i, (jdl, ket, cmd) in enumerate(langkah):
            row.grid_columnconfigure(i, weight=1, uniform="step")
            f = self._panel(row)
            f.grid(row=0, column=i, sticky="nsew", padx=6)
            ctk.CTkLabel(f, text=jdl, font=self.f_b, text_color="white").pack(anchor="w", padx=20, pady=(18, 4))
            ctk.CTkLabel(f, text=ket, text_color=MUTED, wraplength=300, justify="left", font=self.f_txt).pack(anchor="w", padx=20)
            ctk.CTkLabel(f, text=cmd, font=self.f_mono, wraplength=320, justify="left", fg_color=BG_DEEP,
                         text_color=CYAN_HV, corner_radius=8).pack(anchor="w", padx=20, pady=16, fill="x")
        ctk.CTkLabel(p, justify="left", text_color=MUTED, wraplength=1100, font=self.f_txt,
                     text="Catatan: opsi --collect-all customtkinter memastikan tema/aset CustomTkinter ikut terbawa ke dalam .exe. "
                          "Jalankan perintah dari folder yang berisi sidispa_app.py. Gunakan Python virtual environment agar ukuran "
                          ".exe tidak membengkak.").grid(row=2, column=0, sticky="w", pady=16)
        b = ctk.CTkFrame(p, fg_color="transparent")
        b.grid(row=3, column=0, sticky="w")
        tombol(b, "Salin Perintah Build", self.ctl.salin_build, "primary", 210).pack(side="left", padx=(0, 10))
        tombol(b, "Simpan build_exe.bat", self.ctl.simpan_bat, "ghost", 210).pack(side="left", padx=(0, 10))
        tombol(b, "Simpan requirements.txt", self.ctl.simpan_req, "ghost", 230).pack(side="left")

    # ------------------------------------------------------------ profil
    def perbarui_profil(self):
        """Segarkan avatar, sapaan, dan banner setelah profil diubah."""
        self.lbl_sapa.configure(text=self.user["nama"])
        self.lbl_halo.configure(text=f"{self.user['nama'].split()[0]} !")
        self.btn_avatar.configure(image=self._img_avatar())

    def edit_profil(self):
        if getattr(self, "_dlg_profil", None) is not None and self._dlg_profil.winfo_exists():
            self._dlg_profil.focus()
            return
        dlg = ctk.CTkToplevel(self)
        self._dlg_profil = dlg
        dlg.title("Edit Profil")
        dlg.configure(fg_color=BG)
        dlg.resizable(False, False)
        skala = getattr(self, "_get_window_scaling", lambda: 1.0)()
        w = 430
        h = int(min(680, self.winfo_screenheight() / skala * 0.88))
        px = self.winfo_rootx() + max(0, (self.winfo_width() - int(w * skala)) // 2)
        py = max(0, self.winfo_rooty() + 20)
        dlg.geometry(f"{w}x{h}+{px}+{py}")
        dlg.transient(self)

        tb = ctk.CTkFrame(dlg, fg_color="transparent")
        tb.pack(side="bottom", fill="x", padx=26, pady=(4, 18))
        err = ctk.CTkLabel(dlg, text="", text_color=BAD, wraplength=370, justify="left", font=self.f_txt, height=20)
        err.pack(side="bottom", fill="x", padx=28)
        body = ctk.CTkScrollableFrame(dlg, fg_color="transparent", scrollbar_button_color=BORDER,
                                      scrollbar_button_hover_color=CYAN)
        body.pack(fill="both", expand=True, padx=(10, 4), pady=(10, 0))

        self._av_dlg_img = ctk.CTkImage(light_image=self._av_pil, dark_image=self._av_pil, size=(84, 84))
        ctk.CTkLabel(body, image=self._av_dlg_img, text="").pack(pady=(4, 2))
        ctk.CTkLabel(body, text="Edit Profil", font=ctk.CTkFont(size=24, weight="bold"), text_color=CYAN).pack()
        ctk.CTkLabel(body, text="Perbarui data akun Anda.", font=self.f_txt, text_color=MUTED).pack(pady=(0, 6))

        def kolom(label, nilai="", ph="", show=False):
            ctk.CTkLabel(body, text=label, font=self.f_small, text_color=MUTED).pack(anchor="w", padx=18, pady=(8, 2))
            e = ctk.CTkEntry(body, height=40, font=self.f_txt, fg_color=BG_DEEP, border_color=BORDER, text_color="white",
                             placeholder_text=ph, show="\u2022" if show else "")
            e.pack(fill="x", padx=18)
            if nilai:
                e.insert(0, nilai)
            return e

        e_nama = kolom("Nama Lengkap", self.user["nama"])
        e_user = kolom("Username", self.user["username"])
        ctk.CTkLabel(body, text="UBAH PASSWORD (opsional)", font=ctk.CTkFont(size=12, weight="bold"),
                     text_color=CYAN).pack(anchor="w", padx=18, pady=(18, 0))
        e_lama = kolom("Password saat ini", ph="Isi hanya bila ingin mengganti password", show=True)
        e_baru = kolom("Password baru", ph="Min. 8 karakter, huruf + angka", show=True)
        e_baru2 = kolom("Konfirmasi password baru", ph="Ulangi password baru", show=True)
        v = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(body, text="Tampilkan password", variable=v, font=self.f_txt, text_color=MUTED, fg_color=CYAN,
                        hover_color=CYAN_HV, border_color=BORDER, checkmark_color=BG_DEEP,
                        command=lambda: [e.configure(show="" if v.get() else "\u2022") for e in (e_lama, e_baru, e_baru2)]
                        ).pack(anchor="w", padx=18, pady=(12, 8))

        def simpan(_e=None):
            err.configure(text="")
            ok, pesan = self.ctl.simpan_profil(e_nama.get(), e_user.get(), e_lama.get(), e_baru.get(), e_baru2.get())
            if ok:
                dlg.destroy()
            else:
                err.configure(text=pesan)

        ctk.CTkButton(tb, text="Simpan", height=40, corner_radius=10, font=self.f_btn, fg_color=CYAN, hover_color=CYAN_HV,
                      text_color=BG_DEEP, command=simpan).pack(side="left", expand=True, fill="x", padx=(0, 6))
        ctk.CTkButton(tb, text="Batal", height=40, corner_radius=10, font=self.f_btn, fg_color="#3A33B8",
                      hover_color="#5547E6", text_color="white", command=dlg.destroy).pack(side="left", expand=True, fill="x", padx=(6, 0))
        dlg.bind("<Return>", simpan)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.after(250, lambda: (dlg.winfo_exists() and (dlg.grab_set(), e_nama.focus())))

    # ------------------------------------------------------------ util umum
    def _style_trees(self):
        """Tabel besar bertema neon: font 13, baris 44 px, nilai rata tengah, zebra."""
        s = ttk.Style(self)
        s.theme_use("clam")
        s.layout("S.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        s.configure("S.Treeview", background="#171766", fieldbackground="#171766", foreground="#F1F5F9",
                    rowheight=44, borderwidth=0, relief="flat", font=(FONT, 13))
        s.configure("S.Treeview.Heading", background="#3F39C4", foreground="#9BE7FF", font=(FONT, 13, "bold"),
                    padding=(8, 12), relief="flat", borderwidth=0)
        s.map("S.Treeview", background=[("selected", "#5B3DF5")], foreground=[("selected", "white")])
        s.map("S.Treeview.Heading", background=[("active", "#5547E6")])
        for tr in (self.tree, self.tr, self.trt, self.trp):
            tr.tag_configure("odd", background="#1E1E7C")
        for k, v in {"Tinggi": GOOD, "Sedang": WARN, "Rendah": BAD}.items():
            self.tr.tag_configure(k, foreground=v, font=(FONT, 13, "bold"))
        self.trt.tag_configure("Melebar", foreground=BAD, font=(FONT, 13, "bold"))
        self.trt.tag_configure("Menyempit", foreground=GOOD, font=(FONT, 13, "bold"))

    def set_status(self, teks):
        self.status.configure(text=teks)
        self.notif = (self.notif + [f"{datetime.datetime.now():%H:%M}  {teks}"])[-20:]

    def lihat_notif(self):
        messagebox.showinfo("Notifikasi", "\n".join(self.notif[-8:][::-1]) or "Belum ada notifikasi.")

    def tentang(self):
        messagebox.showinfo("Tentang Aplikasi",
                            f"{APP_NAMA} v{APP_VERSI}\n{APP_NAMA_LENGKAP}\n\nPengguna : {self.user['nama']} ({self.user['username']})\n"
                            f"Pencipta : {PENCIPTA}\nPemegang hak cipta : {PEMEGANG_HAK}\n\n\u00A9 {TAHUN} {PEMEGANG_HAK}.\n"
                            f"Dilindungi UU No. 28 Tahun 2014 tentang Hak Cipta.")

    def busy(self, on, msg=None):
        if on:
            self.bar.grid()
            self.bar.start()
        else:
            self.bar.stop()
            self.bar.grid_remove()
        if msg:
            self.set_status(msg)

    def toast(self, teks, ok=True):
        """Notifikasi singkat; memakai place() relatif terhadap jendela utama."""
        lbl = ctk.CTkLabel(self, text=f"   {teks}   ", fg_color=C_OK if ok else C_BAD, text_color="white",
                           corner_radius=12, height=46, font=self.f_btn)
        lbl.place(relx=0.985, rely=0.925, anchor="se")
        lbl.lift()
        self.after(3200, lbl.destroy)

    def error(self, judul, pesan):
        messagebox.showerror(judul, pesan)

    def info(self, judul, pesan):
        messagebox.showinfo(judul, pesan)

    @staticmethod
    def dlg_buka(**kw):
        return filedialog.askopenfilename(**kw)

    @staticmethod
    def dlg_simpan(ext, tipe, nama=""):
        return filedialog.asksaveasfilename(defaultextension=ext, filetypes=[tipe], initialfile=nama)


# ============================================================================
# ===================  CONTROLLER  (callback & koordinasi)  ==================
# ============================================================================
class Controller:
    def __init__(self, user, auth=None):
        self.user = user
        self.auth = auth or AuthModel()
        self.logout_diminta = False
        self.model = DisparitasModel()
        self.view = MainView(self, user)
        self.view.set_notice(self.model.buat_notice(*self.view.get_notice_input()))
        self.view.after(500, lambda: self.view.toast(f"Selamat datang, {user['nama']}"))

    def run(self):
        self.view.mainloop()                     # Event loop: mendengarkan aksi pengguna
        try:
            self.view.destroy()
        except tk.TclError:
            pass

    def simpan_profil(self, nama, username, pw_lama, pw_baru, pw_baru2):
        """Dipanggil dialog Edit Profil. Mengembalikan (berhasil, pesan)."""
        try:
            self.user.update(self.auth.update_profile(self.user["id"], nama, username, pw_lama, pw_baru, pw_baru2))
        except ValueError as e:
            return False, str(e)
        except Exception as e:  # noqa: BLE001
            return False, f"Gagal menyimpan profil: {e}"
        self.view.perbarui_profil()
        self.view.toast("Profil berhasil diperbarui")
        return True, ""

    def logout(self):
        if messagebox.askyesno("Keluar", "Keluar dari akun dan kembali ke halaman login?"):
            self.logout_diminta = True
            self.view.quit()

    # ---- helper multithreading: tugas berat di background, UI tetap responsif
    def _async(self, kerja, selesai, pesan="Memproses..."):
        self.view.busy(True, pesan)
        q = queue.Queue()

        def worker():
            try:
                q.put(("ok", kerja()))
            except Exception as e:  # noqa: BLE001
                q.put(("err", e))

        threading.Thread(target=worker, daemon=True).start()

        def poll():
            try:
                st, val = q.get_nowait()
            except queue.Empty:
                self.view.after(60, poll)
                return
            self.view.busy(False)
            if st == "ok":
                selesai(val)
            else:
                self.view.set_status("Terjadi kesalahan.")
                self.view.error("Proses gagal", str(val))

        self.view.after(60, poll)

    # ---- data
    def impor(self):
        p = self.view.dlg_buka(title="Pilih file data", filetypes=[("Excel / CSV", "*.xlsx *.xls *.csv *.txt"), ("Semua", "*.*")])
        if not p:
            return

        def selesai(hasil):
            rows, info = hasil
            self.view.set_rows(rows)
            self.view.set_status(f"Impor berhasil: {info}")
            self.view.toast(f"{len(rows)} baris diimpor")

        self._async(lambda: self.model.muat_file(p), selesai, "Mengimpor data...")

    def contoh(self):
        self.view.set_rows([(n, str(t), fmt_id(p), fmt_id(k)) for n, t, p, k in data_contoh()])
        self.view.set_status("Data contoh 2022-2024 (fiktif/ilustrasi) dimuat. Ganti dengan data resmi sebelum dipakai.")

    def _tampil(self, pindah=True):
        m = self.model
        self.view.tampil_hasil(m.indeks, m.hasil, m.lorenz, m.kesimpulan(), m.tahun_aktif, pindah)

    def jalankan(self):
        rows = self.view.get_rows()

        def selesai(daftar):
            m = self.model
            self.view.set_tahun_list(m.tahun_list, m.tahun_aktif)
            self.view.tampil_tahunan(m.ringkasan, m.pivot)
            self._tampil()
            self.view.set_status(f"Analisis selesai {datetime.datetime.now():%d-%m-%Y %H:%M}: "
                                 f"{len(daftar)} tahun, tahun aktif {m.tahun_aktif}.")
            self.view.toast("Analisis selesai")

        self._async(lambda: self.model.analisis(rows), selesai, "Menghitung indeks disparitas...")

    def pilih_tahun(self, th):
        if not self.model.hasil_tahun:
            self.view.toast("Jalankan analisis terlebih dahulu.", ok=False)
            return
        self.model.set_tahun(int(th))
        self._tampil(pindah=False)
        self.view.set_status(f"Menampilkan hasil tahun {th}.")

    # ---- ekspor
    def _ekspor(self, ext, tipe, fungsi, nama):
        if self.model.hasil is None:
            self.view.info("Belum ada hasil", "Jalankan analisis terlebih dahulu.")
            return
        p = self.view.dlg_simpan(ext, tipe, nama)
        if p:
            self._async(lambda: fungsi(p), lambda _: (self.view.toast("Berkas disimpan"), self.view.set_status(f"Disimpan: {p}")),
                        "Menyimpan berkas...")

    def ekspor_csv(self):
        self._ekspor(".csv", ("CSV", "*.csv"), self.model.ekspor_csv, "hasil_disparitas.csv")

    def ekspor_xlsx(self):
        self._ekspor(".xlsx", ("Excel", "*.xlsx"), self.model.ekspor_xlsx, "hasil_disparitas.xlsx")

    def ekspor_txt(self):
        self._ekspor(".txt", ("Teks", "*.txt"), self.model.ekspor_txt, "laporan_disparitas.txt")

    def simpan_grafik(self):
        if self.model.hasil is None:
            self.view.info("Belum ada hasil", "Jalankan analisis terlebih dahulu.")
            return
        p = self.view.dlg_simpan(".png", ("PNG", "*.png"), "grafik_disparitas.png")
        if p:
            self.view.fig.savefig(p, dpi=200, bbox_inches="tight", facecolor=self.view.fig.get_facecolor())
            self.view.toast("Grafik disimpan")

    # ---- hak cipta
    def buat_notice(self):
        self.view.set_notice(self.model.buat_notice(*self.view.get_notice_input()))

    def salin_notice(self):
        self.view.clipboard_clear()
        self.view.clipboard_append(self.view.get_notice())
        self.view.toast("Notice disalin ke clipboard")

    def simpan_notice(self):
        p = self.view.dlg_simpan(".txt", ("Teks", "*.txt"), "LICENSE.txt")
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.view.get_notice() + "\n")
            self.view.toast("LICENSE.txt disimpan")

    def _hash(self, path):
        def selesai(h):
            self.view.hash_var.set(h)
            self.view.set_status(f"SHA-256 {os.path.basename(path)} dihitung {datetime.datetime.now():%d-%m-%Y %H:%M:%S}")

        self._async(lambda: self.model.sha256(path), selesai, "Menghitung SHA-256...")

    def hash_diri(self):
        self._hash(path_program())

    def hash_pilih(self):
        p = self.view.dlg_buka(title="Pilih file")
        if p:
            self._hash(p)

    # ---- distribusi
    def _skrip(self):
        return "sidispa_app.py" if getattr(sys, "frozen", False) else os.path.basename(__file__)

    def salin_build(self):
        self.view.clipboard_clear()
        self.view.clipboard_append(self.model.perintah_build(self._skrip())[1])
        self.view.toast("Perintah build disalin")

    def simpan_bat(self):
        p = self.view.dlg_simpan(".bat", ("Batch", "*.bat"), "build_exe.bat")
        if p:
            c = self.model.perintah_build(self._skrip())
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"@echo off\r\n{c[0]}\r\n{c[1]}\r\necho.\r\necho Selesai. Hasil: {c[2]}\r\npause\r\n")
            self.view.toast("build_exe.bat disimpan")

    def simpan_req(self):
        p = self.view.dlg_simpan(".txt", ("Teks", "*.txt"), "requirements.txt")
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.model.isi_requirements())
            self.view.toast("requirements.txt disimpan")


def main():
    """Alur aplikasi: Login/Register -> Dashboard -> (Keluar) -> kembali ke Login."""
    auth = AuthModel()
    while True:
        win = AuthWindow(auth)
        win.mainloop()
        user = win.user
        try:
            win.destroy()
        except tk.TclError:
            pass
        if not user:
            break
        ctl = Controller(user, auth)
        ctl.run()
        if not ctl.logout_diminta:
            break


if __name__ == "__main__":
    main()
