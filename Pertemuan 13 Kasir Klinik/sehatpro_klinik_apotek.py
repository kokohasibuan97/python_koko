#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SehatPro - Aplikasi Klinik & Apotek
Fitur   : Kasir obat + resi cetak (58mm / 80mm / A5) + etiket obat, pendaftaran & antrean pasien, pemeriksaan & rekam medis,
          resep dokter, surat sakit, data obat (golongan, batch, kedaluwarsa), stok & restok, pasien, dokter, supplier,
          riwayat transaksi, dashboard & grafik, laporan (Excel / PDF / CSV / teks), backup & pengaturan.
Install : pip install customtkinter pandas numpy matplotlib openpyxl pillow
Jalankan: python sehatpro_klinik_apotek.py
Login   : admin / admin123  (pemilik)   kasir / kasir123  (apoteker/kasir)   dokter / dokter123  (dokter)
"""
import os, sys, io, re, json, pathlib, math, sqlite3, hashlib, secrets, random, shutil, base64, tempfile, textwrap, html, webbrowser
import datetime as dt
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font as tkfont

try:
    import numpy as np
    import pandas as pd
    import customtkinter as ctk
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.patches
    from matplotlib.figure import Figure
    from matplotlib.ticker import FuncFormatter
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.backends.backend_pdf import PdfPages
    from PIL import Image, ImageDraw, ImageTk, ImageFilter, ImageChops
except ImportError as e:
    print("Pustaka belum lengkap:", e)
    print("Jalankan: pip install customtkinter pandas numpy matplotlib openpyxl pillow")
    sys.exit(1)

APP_NAME = "SehatPro"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sehatpro.db")

# ------------------------------------------------------------------ PALET "MEDICAL CARE"
# Biru medis tepercaya + hijau kesehatan (gradasi utama), aksen merah palang & amber.
BG, CARD, BORDER = "#F2F7FE", "#FFFFFF", "#DCE7F7"
PRI, PRI_D, PRI_L = "#2563EB", "#1B4BB8", "#E3EEFF"
EMER, CORAL, GOLD = "#16A34A", "#EF4444", "#F59E0B"
TEXT, MUTED, SIDE = "#0B1F3A", "#5B6F8F", "#0B2447"
NAV_TXT, NAV_HOVER = "#B9CCEE", "#163E75"
GA, GB = (30, 90, 220), (34, 190, 110)
PAL = [PRI, EMER, CORAL, GOLD, "#06B6D4", "#8B5CF6", "#EC4899", "#14B8A6", "#94A3B8"]
NUMRE = re.compile(r"^(Rp\s)?[\s\d\.,\-\+%]*$")
ctk.set_appearance_mode("light")

def lerp_hex(t, a=GA, b=GB):
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _grad(w, h, c1, c2, dx=1.0, dy=1.0):
    t = (np.add.outer(np.arange(h) * dy, np.arange(w) * dx) / max(1, (h - 1) * dy + (w - 1) * dx))[..., None]
    return Image.fromarray((np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)).convert("RGBA")





# ------------------------------------------------------------------ GRAFIS
def make_logo(size=256):
    """Logo: squircle gradasi biru-hijau, strip diagonal, salib medis putih, kapsul merah-putih, garis detak jantung."""
    S = size * 4
    im = _grad(S, S, GA, GB)
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)
    for x0, x1, a in [(.02, .24, 46), (.30, .36, 32)]:
        o.polygon([(x0 * S, 0), (x1 * S, 0), ((x1 - .55) * S, S), ((x0 - .55) * S, S)], fill=(255, 255, 255, a))
    o.polygon([(S, .55 * S), (S, S), (.45 * S, S)], fill=(8, 30, 70, 90))
    im = Image.alpha_composite(im, ov)

    def cross(dy=0.0):
        m = Image.new("L", (S, S), 0)
        d = ImageDraw.Draw(m)
        cx, cy, a, b = .40, .40 + dy, .095, .25
        d.rounded_rectangle([(cx - a) * S, (cy - b) * S, (cx + a) * S, (cy + b) * S], radius=int(.05 * S), fill=255)
        d.rounded_rectangle([(cx - b) * S, (cy - a) * S, (cx + b) * S, (cy + a) * S], radius=int(.05 * S), fill=255)
        return m
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", (S, S), (8, 30, 70, 110)), (0, 0), cross(.02))
    im = Image.alpha_composite(im, sh)
    im.paste(_grad(S, S, (255, 255, 255), (206, 232, 255), .3, 1.0), (0, 0), cross())
    # kapsul (putih + merah) diputar 40 derajat
    cap = Image.new("L", (S, S), 0)
    L, W = .34 * S, .15 * S
    ImageDraw.Draw(cap).rounded_rectangle([S / 2 - L / 2, S / 2 - W / 2, S / 2 + L / 2, S / 2 + W / 2], radius=int(W / 2), fill=255)
    left = Image.new("L", (S, S), 0)
    ImageDraw.Draw(left).rectangle([0, 0, S / 2, S], fill=255)
    red = ImageChops.multiply(cap, left)

    def place(m):
        return ImageChops.offset(m.rotate(40, resample=Image.BICUBIC), int(.24 * S), int(.22 * S))
    capsh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    capsh.paste(Image.new("RGBA", (S, S), (8, 30, 70, 120)), (0, 0), ImageChops.offset(place(cap), int(.01 * S), int(.015 * S)))
    im = Image.alpha_composite(im, capsh)
    im.paste(Image.new("RGBA", (S, S), (255, 255, 255, 255)), (0, 0), place(cap))
    im.paste(Image.new("RGBA", (S, S), (239, 68, 68, 255)), (0, 0), place(red))
    d = ImageDraw.Draw(im)
    pts = [(.08, .87), (.26, .87), (.31, .80), (.37, .93), (.43, .78), (.48, .87), (.60, .87)]       # detak jantung
    d.line([(x * S, y * S) for x, y in pts], fill=(255, 255, 255, 235), width=max(3, int(S * .016)), joint="curve")
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .26), fill=255)
    im.putalpha(m)
    return im.resize((size, size), Image.LANCZOS)


def make_bg(w, h):
    """Latar login: gradasi navy-biru, strip diagonal, pola salib medis dan garis detak jantung."""
    w, h = max(200, int(w)), max(200, int(h))
    im = _grad(w, h, (6, 18, 52), (18, 78, 170), .5, .9)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x0, x1, col in [(.02, .26, (30, 90, 220, 70)), (.30, .37, (34, 190, 110, 60)), (.55, .95, (255, 255, 255, 12)), (.80, .86, (30, 90, 220, 60))]:
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w - h * .55, h), (x0 * w - h * .55, h)], fill=col)
    rnd = random.Random(5)
    for _ in range(40):                                         # salib medis tipis
        r, x, y = rnd.randint(8, 26), rnd.randint(0, w), rnd.randint(0, h)
        c = (255, 255, 255, rnd.randint(18, 48))
        t = max(3, r // 3)
        d.rectangle([x - t, y - r, x + t, y + r], outline=c, width=2)
        d.rectangle([x - r, y - t, x + r, y + t], outline=c, width=2)
    base = h * .90
    pts = []
    for x in range(0, w + 6, 6):
        u = (x % 520) / 520
        yy = 0
        if .30 < u < .34:
            yy = -(u - .30) / .04 * 26
        elif .34 <= u < .38:
            yy = -26 + (u - .34) / .04 * 70
        elif .38 <= u < .42:
            yy = 44 - (u - .38) / .04 * 44
        pts.append((x, base + yy))
    d.line(pts, fill=(34, 190, 110, 150), width=3)
    d.line([(x, y + 26) for x, y in pts], fill=(255, 255, 255, 40), width=2)
    return Image.alpha_composite(im, ov).convert("RGB")


def make_grad_btn(w, h, r, c1, c2, boost=0.0):
    im = _grad(w, h, c1, c2, 1.0, 0.0)
    if boost:
        im = Image.blend(im, Image.new("RGBA", im.size, (255, 255, 255, 255)), boost)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    im.putalpha(m)
    return im


def make_feat_card(w, h, sc=1.0):
    pad = int(10 * sc)
    out = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 4 * sc, pad + w, pad + h + 4 * sc], radius=int(16 * sc), fill=(0, 0, 0, 90))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(8 * sc)))
    ImageDraw.Draw(out).rounded_rectangle([pad, pad, pad + w, pad + h], radius=int(16 * sc),
                                          fill=(255, 255, 255, 22), outline=(255, 255, 255, 60), width=1)
    return out


def make_icon_disc(size, c1, c2):
    im = _grad(size, size, c1, c2)
    m = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(m).ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
    im.putalpha(m.resize((size, size), Image.LANCZOS))
    return im


def logo_b64(size=120):
    b = io.BytesIO()
    make_logo(size).save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode()




# ------------------------------------------------------------------ FORMAT & UTIL
def rp(v):
    return "Rp " + f"{int(round(v)):,}".replace(",", ".")


def rp0(v):
    return f"{int(round(v)):,}".replace(",", ".")


def short_rp(v):
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:.1f}M"
    if a >= 1e6:
        return f"{v / 1e6:.1f}jt"
    if a >= 1e3:
        return f"{v / 1e3:.0f}rb"
    return f"{v:.0f}"


def parse_money(t):
    d = re.sub(r"\D", "", str(t or ""))
    return int(d) if d else 0


def tgl_fmt(s, with_time=True):
    try:
        d = dt.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        return d.strftime("%d-%m-%Y %H:%M" if with_time else "%d-%m-%Y")
    except Exception:
        return s


HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def hari_id(d=None):
    d = d or dt.datetime.now()
    return f"{HARI[d.weekday()]}, {d.day:02d} {BULAN[d.month - 1]} {d.year}"


def short(n, k=14):
    return n if len(n) <= k else n[:k - 1] + "…"


PERIODS = ["Hari Ini", "7 Hari Terakhir", "30 Hari Terakhir", "Bulan Ini", "Tahun Ini", "Semua"]


def period_range(p):
    t = dt.date.today()
    a = {"Hari Ini": t, "7 Hari Terakhir": t - dt.timedelta(days=6), "30 Hari Terakhir": t - dt.timedelta(days=29),
         "Bulan Ini": t.replace(day=1), "Tahun Ini": t.replace(month=1, day=1)}.get(p, dt.date(2000, 1, 1))
    return a.isoformat(), t.isoformat()


def hash_pw(pw, salt):
    return hashlib.sha256((salt + pw).encode()).hexdigest()




CATEGORIES = ["Analgesik & Antipiretik", "Antibiotik", "Obat Batuk & Flu", "Saluran Cerna", "Vitamin & Suplemen", "Obat Kulit", "Obat Mata & Telinga",
              "Kardiovaskular & Diabetes", "Obat Herbal", "Antiseptik & P3K", "Alat Kesehatan", "Perawatan & Bayi", "Layanan Klinik"]
GOLONGAN = ["Bebas", "Bebas Terbatas", "Keras (Resep)", "Herbal/Jamu", "Alkes/Umum", "Jasa"]
UNITS = ["strip", "tablet", "kapsul", "botol", "tube", "sachet", "box", "pcs", "ampul", "set", "kali"]
ATURAN = ["3 x 1 sesudah makan", "2 x 1 sesudah makan", "3 x 1 sebelum makan", "1 x 1 malam hari", "2 x 1 pagi & malam", "Bila perlu (demam/nyeri)", "Dioleskan 2 x sehari", "Diminum sesuai petunjuk dokter"]
GOL_BADGE = {"Bebas": "🟢", "Bebas Terbatas": "🔵", "Keras (Resep)": "🔴", "Herbal/Jamu": "🌿", "Alkes/Umum": "🩺", "Jasa": "🏥"}

DEFAULT_SET = {
    "toko_nama": "Klinik & Apotek Sehat Sentosa", "toko_alamat": "Jl. Kesehatan No. 21, Kota Anda", "toko_telp": "0812-3456-7890",
    "sia": "SIA: 503/0123/DPMPTSP/2026", "apoteker": "apt. Nama Apoteker, S.Farm  (SIPA: 19900101/SIPA/2026)",
    "footer": "Semoga lekas sembuh.\nTerima kasih telah berobat di tempat kami.",
    "garansi": "Obat yang sudah dibeli tidak dapat ditukar / dikembalikan. Simpan di tempat sejuk & kering, jauhkan dari jangkauan anak.",
    "pajak": "0", "kertas": "80mm", "tampil_logo": "1", "stok_min": "10", "exp_hari": "90",
}
RECEIPT_W = {"58mm": (58, 32), "80mm": (80, 42), "A5": (148, 60)}

SEED_PRODUCTS = [  # nama, kategori, golongan, satuan, beli, jual, stok, min
    ("Paracetamol 500mg", "Analgesik & Antipiretik", "Bebas", "strip", 3000, 5500, 200, 30), ("Paracetamol Sirup 60ml", "Analgesik & Antipiretik", "Bebas", "botol", 9000, 15000, 60, 10),
    ("Bodrex Extra", "Analgesik & Antipiretik", "Bebas", "strip", 2500, 4000, 150, 20), ("Panadol Biru", "Analgesik & Antipiretik", "Bebas", "strip", 7000, 10500, 90, 15),
    ("Ibuprofen 400mg", "Analgesik & Antipiretik", "Keras (Resep)", "strip", 4500, 8000, 100, 15), ("Asam Mefenamat 500mg", "Analgesik & Antipiretik", "Keras (Resep)", "strip", 5000, 9000, 100, 15),
    ("Amoxicillin 500mg", "Antibiotik", "Keras (Resep)", "strip", 6000, 12000, 120, 20), ("Cefadroxil 500mg", "Antibiotik", "Keras (Resep)", "strip", 9000, 18000, 70, 15),
    ("Ciprofloxacin 500mg", "Antibiotik", "Keras (Resep)", "strip", 11000, 22000, 60, 10), ("Azithromycin 500mg", "Antibiotik", "Keras (Resep)", "strip", 25000, 45000, 40, 8),
    ("CTM 4mg", "Obat Batuk & Flu", "Bebas Terbatas", "strip", 1500, 3000, 200, 30), ("OBH Combi Batuk Flu 100ml", "Obat Batuk & Flu", "Bebas Terbatas", "botol", 12000, 18000, 50, 10),
    ("Ambroxol 30mg", "Obat Batuk & Flu", "Bebas Terbatas", "strip", 3000, 6000, 90, 15), ("Decolgen", "Obat Batuk & Flu", "Bebas Terbatas", "strip", 2500, 4000, 150, 20),
    ("Vicks Formula 44 54ml", "Obat Batuk & Flu", "Bebas Terbatas", "botol", 15000, 24000, 40, 8),
    ("Antasida Doen", "Saluran Cerna", "Bebas", "strip", 2000, 4000, 180, 25), ("Promag", "Saluran Cerna", "Bebas", "strip", 7000, 10000, 120, 20),
    ("Omeprazole 20mg", "Saluran Cerna", "Keras (Resep)", "strip", 8000, 15000, 100, 15), ("Oralit", "Saluran Cerna", "Bebas", "sachet", 1500, 3000, 200, 30),
    ("Loperamide 2mg", "Saluran Cerna", "Bebas Terbatas", "strip", 3000, 6000, 80, 12), ("Mylanta Sirup 150ml", "Saluran Cerna", "Bebas", "botol", 13000, 20000, 35, 8),
    ("Vitamin C 500mg", "Vitamin & Suplemen", "Bebas", "botol", 15000, 25000, 70, 10), ("Becom-C", "Vitamin & Suplemen", "Bebas", "strip", 6000, 9500, 90, 15),
    ("Enervon-C", "Vitamin & Suplemen", "Bebas", "strip", 8000, 12000, 90, 15), ("Imboost Force", "Vitamin & Suplemen", "Bebas", "box", 38000, 55000, 30, 6),
    ("Vitamin D3 1000IU", "Vitamin & Suplemen", "Bebas", "botol", 35000, 55000, 25, 5), ("Zinc 20mg", "Vitamin & Suplemen", "Bebas", "strip", 7000, 12000, 60, 10),
    ("Salep Hydrocortisone 1%", "Obat Kulit", "Keras (Resep)", "tube", 8000, 15000, 40, 8), ("Salep Gentamicin", "Obat Kulit", "Keras (Resep)", "tube", 7000, 13000, 40, 8),
    ("Miconazole Krim", "Obat Kulit", "Bebas Terbatas", "tube", 9000, 16000, 35, 8), ("Bedak Salisil", "Obat Kulit", "Bebas", "pcs", 5000, 9000, 50, 10),
    ("Tetes Mata Insto 7,5ml", "Obat Mata & Telinga", "Bebas Terbatas", "botol", 12000, 18000, 40, 8), ("Tetes Mata Visine 15ml", "Obat Mata & Telinga", "Bebas Terbatas", "botol", 14000, 22000, 30, 6),
    ("Amlodipine 5mg", "Kardiovaskular & Diabetes", "Keras (Resep)", "strip", 5000, 11000, 100, 15), ("Metformin 500mg", "Kardiovaskular & Diabetes", "Keras (Resep)", "strip", 4000, 9000, 100, 15),
    ("Simvastatin 20mg", "Kardiovaskular & Diabetes", "Keras (Resep)", "strip", 6000, 13000, 70, 12), ("Captopril 25mg", "Kardiovaskular & Diabetes", "Keras (Resep)", "strip", 3000, 7000, 80, 12),
    ("Glimepiride 2mg", "Kardiovaskular & Diabetes", "Keras (Resep)", "strip", 9000, 18000, 60, 10),
    ("Tolak Angin (box 12)", "Obat Herbal", "Herbal/Jamu", "box", 28000, 38000, 40, 8), ("Antangin JRG (box 12)", "Obat Herbal", "Herbal/Jamu", "box", 30000, 40000, 35, 8),
    ("Habbatussauda Kapsul", "Obat Herbal", "Herbal/Jamu", "botol", 30000, 45000, 25, 5),
    ("Betadine 30ml", "Antiseptik & P3K", "Bebas", "botol", 12000, 19000, 60, 10), ("Alkohol 70% 100ml", "Antiseptik & P3K", "Bebas", "botol", 6000, 11000, 80, 12),
    ("Rivanol 100ml", "Antiseptik & P3K", "Bebas", "botol", 7000, 12000, 40, 8), ("Plester Hansaplast", "Antiseptik & P3K", "Alkes/Umum", "box", 8000, 14000, 70, 10),
    ("Kasa Steril", "Antiseptik & P3K", "Alkes/Umum", "pcs", 4000, 8000, 80, 12),
    ("Masker Medis 3ply (box 50)", "Alat Kesehatan", "Alkes/Umum", "box", 18000, 30000, 50, 10), ("Termometer Digital", "Alat Kesehatan", "Alkes/Umum", "pcs", 25000, 45000, 25, 5),
    ("Tensimeter Digital", "Alat Kesehatan", "Alkes/Umum", "pcs", 280000, 420000, 8, 2), ("Alat Cek Gula Darah", "Alat Kesehatan", "Alkes/Umum", "set", 150000, 230000, 10, 3),
    ("Strip Gula Darah (50)", "Alat Kesehatan", "Alkes/Umum", "box", 50000, 80000, 20, 4), ("Sarung Tangan Latex (box)", "Alat Kesehatan", "Alkes/Umum", "box", 45000, 70000, 20, 4),
    ("Spuit 3cc", "Alat Kesehatan", "Alkes/Umum", "pcs", 1500, 3500, 150, 25),
    ("Minyak Telon 60ml", "Perawatan & Bayi", "Bebas", "botol", 14000, 22000, 40, 8), ("Minyak Kayu Putih 60ml", "Perawatan & Bayi", "Bebas", "botol", 15000, 24000, 50, 10),
    ("Hand Sanitizer 100ml", "Perawatan & Bayi", "Bebas", "botol", 8000, 15000, 60, 10),
    ("Jasa Konsultasi Dokter Umum", "Layanan Klinik", "Jasa", "kali", 0, 50000, 9999, 0), ("Jasa Suntik / Injeksi", "Layanan Klinik", "Jasa", "kali", 3000, 25000, 9999, 0),
    ("Cek Gula Darah", "Layanan Klinik", "Jasa", "kali", 3000, 20000, 9999, 0), ("Cek Tekanan Darah", "Layanan Klinik", "Jasa", "kali", 0, 10000, 9999, 0),
    ("Cek Kolesterol", "Layanan Klinik", "Jasa", "kali", 8000, 40000, 9999, 0), ("Cek Asam Urat", "Layanan Klinik", "Jasa", "kali", 6000, 30000, 9999, 0),
    ("Jasa Rawat Luka", "Layanan Klinik", "Jasa", "kali", 5000, 60000, 9999, 0), ("Surat Keterangan Sehat", "Layanan Klinik", "Jasa", "kali", 0, 30000, 9999, 0),
]
SEED_DOCTORS = [("dr. Andi Wijaya", "Umum", 50000), ("dr. Sari Putri, Sp.A", "Anak", 100000), ("dr. Rahmat Hidayat, Sp.PD", "Penyakit Dalam", 120000)]
SEED_PATIENTS = [("Budi Santoso", "L", "1985-03-12", "0812-1111-2222", "Jl. Melati 5", ""), ("Siti Rahma", "P", "1992-07-21", "0813-3333-4444", "Jl. Kenanga 9", "Penisilin"),
                 ("Andi Pratama", "L", "1978-11-02", "0857-5555-6666", "Perum Indah Blok C2", ""), ("Dewi Lestari", "P", "1990-01-30", "0821-7777-8888", "Jl. Anggrek 21", ""),
                 ("Rizky Aditya", "L", "2015-05-17", "0878-9999-0000", "Jl. Cempaka 3", ""), ("Maya Putri", "P", "2019-09-09", "0896-1212-3434", "Jl. Dahlia 8", ""),
                 ("Hendra Gunawan", "L", "1965-12-25", "0852-4545-6767", "Jl. Mawar 14", "Sulfa"), ("Lina Marlina", "P", "1988-04-04", "0813-8989-1010", "Jl. Flamboyan 2", ""),
                 ("Agus Salim", "L", "1972-08-17", "0821-2020-3030", "Jl. Pahlawan 40", ""), ("Fitri Handayani", "P", "2001-02-14", "0877-6767-8989", "Jl. Teratai 6", "")]
SEED_SUPPLIERS = [("PT Kimia Farma Trading", "021-1111-222", "Jakarta"), ("PT Enseval Putera Megatrading", "021-3333-444", "Jakarta"),
                  ("PBF Mandiri Farma", "0812-0000-1111", "Kota Anda"), ("PT Apotek Distribusi Sejahtera", "0813-2222-3333", "Kota Anda")]
KELUHAN = ["Demam 2 hari", "Batuk pilek", "Nyeri ulu hati", "Pusing & tekanan darah tinggi", "Gatal-gatal pada kulit", "Nyeri tenggorokan", "Diare sejak kemarin", "Nyeri otot & sendi"]
DIAGNOSA = ["ISPA", "Demam / Febris", "Gastritis", "Hipertensi", "Dermatitis", "Faringitis", "Diare akut", "Myalgia"]


# ------------------------------------------------------------------ DATABASE
class DB:
    def __init__(s, path=DB_PATH):
        s.path = path
        s.con = sqlite3.connect(path)
        s.con.row_factory = sqlite3.Row
        s.init()

    def q(s, sql, p=()):
        cur = s.con.execute(sql, p)
        s.con.commit()
        return cur

    def all(s, sql, p=()):
        return [dict(r) for r in s.con.execute(sql, p).fetchall()]

    def one(s, sql, p=()):
        r = s.con.execute(sql, p).fetchone()
        return dict(r) if r else None

    def df(s, sql, p=()):
        return pd.read_sql_query(sql, s.con, params=p)

    def init(s):
        s.con.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE, pw TEXT, salt TEXT, nama TEXT, role TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, kode TEXT UNIQUE, nama TEXT, kategori TEXT, golongan TEXT, satuan TEXT,
            harga_beli INTEGER, harga_jual INTEGER, stok INTEGER, stok_min INTEGER, batch TEXT DEFAULT '', exp TEXT DEFAULT '', aktif INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, no_rm TEXT UNIQUE, nama TEXT, jk TEXT, tgl_lahir TEXT, telp TEXT, alamat TEXT, alergi TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS doctors(id INTEGER PRIMARY KEY, nama TEXT, spesialis TEXT, tarif INTEGER, aktif INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS suppliers(id INTEGER PRIMARY KEY, nama TEXT, telp TEXT, alamat TEXT);
        CREATE TABLE IF NOT EXISTS visits(id INTEGER PRIMARY KEY, antrian TEXT, tgl TEXT, patient_id INTEGER, doctor_id INTEGER, keluhan TEXT,
            status TEXT DEFAULT 'Menunggu', tensi TEXT DEFAULT '', suhu TEXT DEFAULT '', bb TEXT DEFAULT '', diagnosa TEXT DEFAULT '', tindakan TEXT DEFAULT '',
            catatan TEXT DEFAULT '', resep TEXT DEFAULT '[]', biaya_jasa INTEGER DEFAULT 0, biaya_tindakan INTEGER DEFAULT 0, sale_id INTEGER);
        CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY, no_resi TEXT UNIQUE, tgl TEXT, kasir TEXT, patient_id INTEGER, patient_nama TEXT, visit_id INTEGER,
            dokter TEXT, no_resep TEXT, subtotal INTEGER, diskon INTEGER, pajak INTEGER, total INTEGER, bayar INTEGER, kembali INTEGER, metode TEXT, catatan TEXT,
            hpp_total INTEGER, status TEXT DEFAULT 'Selesai');
        CREATE TABLE IF NOT EXISTS sale_items(id INTEGER PRIMARY KEY, sale_id INTEGER, product_id INTEGER, kode TEXT, nama TEXT, kategori TEXT, golongan TEXT,
            harga INTEGER, qty INTEGER, hpp INTEGER, subtotal INTEGER, aturan TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS stock_moves(id INTEGER PRIMARY KEY, tgl TEXT, product_id INTEGER, tipe TEXT, qty INTEGER, ket TEXT, user TEXT);
        """)
        for k, v in DEFAULT_SET.items():
            s.con.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))
        if not s.one("SELECT id FROM users LIMIT 1"):
            for u, p, n, r in [("admin", "admin123", "Pemilik Klinik", "Admin"), ("kasir", "kasir123", "Apoteker / Kasir", "Kasir"), ("dokter", "dokter123", "dr. Andi Wijaya", "Dokter")]:
                salt = secrets.token_hex(8)
                s.con.execute("INSERT INTO users(username,pw,salt,nama,role) VALUES(?,?,?,?,?)", (u, hash_pw(p, salt), salt, n, r))
        s.con.commit()

    # ---- pengaturan & akun
    def settings(s):
        d = dict(DEFAULT_SET)
        d.update({r["k"]: r["v"] for r in s.all("SELECT k,v FROM settings")})
        return d

    def set(s, k, v):
        s.q("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))

    def login(s, u, p):
        r = s.one("SELECT * FROM users WHERE username=?", (u.strip(),))
        return r if r and secrets.compare_digest(r["pw"], hash_pw(p, r["salt"])) else None

    def change_pw(s, uid, new):
        salt = secrets.token_hex(8)
        s.q("UPDATE users SET pw=?, salt=? WHERE id=?", (hash_pw(new, salt), salt, uid))

    # ---- obat & layanan
    def products(s, aktif=True):
        return s.all("SELECT * FROM products" + (" WHERE aktif=1" if aktif else "") + " ORDER BY nama")

    def next_kode(s, kat, gol):
        pre = "JSA" if gol == "Jasa" else re.sub(r"[^A-Z]", "", kat.upper())[:3].ljust(3, "X")
        n = s.one("SELECT COUNT(*) c FROM products WHERE kode LIKE ?", (pre + "-%",))["c"] + 1
        while s.one("SELECT 1 FROM products WHERE kode=?", (f"{pre}-{n:03d}",)):
            n += 1
        return f"{pre}-{n:03d}"

    def upsert_product(s, d, pid=None):
        kode = (d.get("kode") or "").strip().upper() or s.next_kode(d["kategori"], d["golongan"])
        if s.one("SELECT id FROM products WHERE kode=? AND id IS NOT ?", (kode, pid)):
            raise ValueError(f"Kode '{kode}' sudah dipakai produk lain.")
        jasa = d["golongan"] == "Jasa"
        v = (kode, d["nama"].strip(), d["kategori"].strip(), d["golongan"], d["satuan"], int(d["harga_beli"]), int(d["harga_jual"]),
             9999 if jasa else int(d["stok"]), 0 if jasa else int(d["stok_min"]), d.get("batch", "") or "", "" if jasa else (d.get("exp", "") or ""))
        if pid:
            s.q("UPDATE products SET kode=?,nama=?,kategori=?,golongan=?,satuan=?,harga_beli=?,harga_jual=?,stok=?,stok_min=?,batch=?,exp=?,aktif=1 WHERE id=?", v + (pid,))
        else:
            cur = s.q("INSERT INTO products(kode,nama,kategori,golongan,satuan,harga_beli,harga_jual,stok,stok_min,batch,exp) VALUES(?,?,?,?,?,?,?,?,?,?,?)", v)
            pid = cur.lastrowid
            if not jasa and int(d["stok"]) > 0:
                s.q("INSERT INTO stock_moves(tgl,product_id,tipe,qty,ket,user) VALUES(?,?,?,?,?,?)", (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), pid, "Stok Awal", int(d["stok"]), "Produk baru", ""))
        return pid

    def stock_adjust(s, pid, jenis, qty, ket="", user="", harga_beli=None, batch=None, exp=None, supplier=None):
        p = s.one("SELECT * FROM products WHERE id=?", (pid,))
        delta = qty if jenis == "Restok" else (-qty if jenis in ("Rusak", "Kedaluwarsa (Musnahkan)") else qty - p["stok"])
        if p["stok"] + delta < 0:
            raise ValueError("Stok tidak boleh negatif.")
        s.con.execute("UPDATE products SET stok=stok+? WHERE id=?", (delta, pid))
        if jenis == "Restok":
            if harga_beli:
                s.con.execute("UPDATE products SET harga_beli=? WHERE id=?", (int(harga_beli), pid))
            if batch:
                s.con.execute("UPDATE products SET batch=? WHERE id=?", (batch, pid))
            if exp:
                s.con.execute("UPDATE products SET exp=? WHERE id=?", (exp, pid))
        note = " | ".join(x for x in [ket, f"Supplier: {supplier}" if supplier else "", f"Batch {batch}" if batch else ""] if x)
        s.con.execute("INSERT INTO stock_moves(tgl,product_id,tipe,qty,ket,user) VALUES(?,?,?,?,?,?)", (dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), pid, jenis, delta, note, user))
        s.con.commit()

    def low_stock(s):
        return s.all("SELECT * FROM products WHERE aktif=1 AND golongan!='Jasa' AND stok<=stok_min ORDER BY stok - stok_min, nama")

    def expiring(s, days=None):
        days = int(s.settings()["exp_hari"]) if days is None else days
        lim = (dt.date.today() + dt.timedelta(days=days)).isoformat()
        return s.all("SELECT * FROM products WHERE aktif=1 AND golongan!='Jasa' AND exp!='' AND exp<=? AND stok>0 ORDER BY exp", (lim,))

    # ---- pasien, dokter, kunjungan
    def next_rm(s):
        n = (s.one("SELECT MAX(id) m FROM patients")["m"] or 0) + 1
        while s.one("SELECT 1 FROM patients WHERE no_rm=?", (f"RM-{n:06d}",)):
            n += 1
        return f"RM-{n:06d}"

    def add_patient(s, d):
        cur = s.q("INSERT INTO patients(no_rm,nama,jk,tgl_lahir,telp,alamat,alergi) VALUES(?,?,?,?,?,?,?)",
                  (s.next_rm(), d["nama"], d["jk"], d["tgl_lahir"], d["telp"], d["alamat"], d["alergi"]))
        return cur.lastrowid

    def register_visit(s, pat_id, doc_id, keluhan, when=None):
        now = when or dt.datetime.now()
        n = s.one("SELECT COUNT(*) c FROM visits WHERE substr(tgl,1,10)=?", (now.strftime("%Y-%m-%d"),))["c"] + 1
        d = s.one("SELECT tarif FROM doctors WHERE id=?", (doc_id,))
        cur = s.con.execute("INSERT INTO visits(antrian,tgl,patient_id,doctor_id,keluhan,status,biaya_jasa) VALUES(?,?,?,?,?,'Menunggu',?)",
                            (f"A-{n:03d}", now.strftime("%Y-%m-%d %H:%M:%S"), pat_id, doc_id, keluhan, d["tarif"] if d else 0))
        s.con.commit()
        return cur.lastrowid

    def save_exam(s, vid, d):
        s.q("UPDATE visits SET tensi=?,suhu=?,bb=?,keluhan=?,diagnosa=?,tindakan=?,biaya_tindakan=?,catatan=?,resep=?,status='Selesai' WHERE id=?",
            (d["tensi"], d["suhu"], d["bb"], d["keluhan"], d["diagnosa"], d["tindakan"], int(d["biaya_tindakan"]), d["catatan"], json.dumps(d["resep"]), vid))

    def visits_df(s, a, b):
        return s.df("SELECT v.*, p.nama pasien, p.no_rm, d.nama dokter FROM visits v LEFT JOIN patients p ON p.id=v.patient_id "
                    "LEFT JOIN doctors d ON d.id=v.doctor_id WHERE date(v.tgl) BETWEEN ? AND ? ORDER BY v.tgl DESC", (a, b))

    # ---- transaksi
    def _next_resi(s, now):
        n = s.one("SELECT COUNT(*) c FROM sales WHERE substr(tgl,1,10)=?", (now.strftime("%Y-%m-%d"),))["c"] + 1
        while s.one("SELECT 1 FROM sales WHERE no_resi=?", (f"INV-{now:%y%m%d}-{n:04d}",)):
            n += 1
        return f"INV-{now:%y%m%d}-{n:04d}"

    def create_sale(s, cart, kasir, pat_id, pat_nama, diskon, pajak, bayar, metode, visit_id=None, dokter="", no_resep="", catatan="", when=None, commit=True):
        now = when or dt.datetime.now()
        try:
            for i in cart:
                if i["id"] is None or i["golongan"] == "Jasa":
                    continue
                r = s.one("SELECT stok FROM products WHERE id=?", (i["id"],))
                if not r or r["stok"] < i["qty"]:
                    raise ValueError(f"Stok '{i['nama']}' tidak cukup (sisa {r['stok'] if r else 0}).")
            subtotal = sum(i["harga"] * i["qty"] for i in cart)
            total = subtotal - diskon + pajak
            hpp = sum(i["hpp"] * i["qty"] for i in cart)
            no, tg = s._next_resi(now), now.strftime("%Y-%m-%d %H:%M:%S")
            cur = s.con.execute("INSERT INTO sales(no_resi,tgl,kasir,patient_id,patient_nama,visit_id,dokter,no_resep,subtotal,diskon,pajak,total,bayar,kembali,metode,catatan,hpp_total,status) "
                                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'Selesai')",
                                (no, tg, kasir, pat_id, pat_nama, visit_id, dokter, no_resep, subtotal, diskon, pajak, total, bayar, max(0, bayar - total), metode, catatan, hpp))
            sid = cur.lastrowid
            for i in cart:
                s.con.execute("INSERT INTO sale_items(sale_id,product_id,kode,nama,kategori,golongan,harga,qty,hpp,subtotal,aturan) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (sid, i["id"], i["kode"], i["nama"], i["kategori"], i["golongan"], i["harga"], i["qty"], i["hpp"], i["harga"] * i["qty"], i.get("aturan", "")))
                if i["id"] is not None and i["golongan"] != "Jasa":
                    s.con.execute("UPDATE products SET stok=stok-? WHERE id=?", (i["qty"], i["id"]))
                    s.con.execute("INSERT INTO stock_moves(tgl,product_id,tipe,qty,ket,user) VALUES(?,?,?,?,?,?)", (tg, i["id"], "Penjualan", -i["qty"], no, kasir))
            if visit_id:
                s.con.execute("UPDATE visits SET sale_id=? WHERE id=?", (sid, visit_id))
            if commit:
                s.con.commit()
            return sid
        except Exception:
            s.con.rollback()
            raise

    def cancel_sale(s, sid, user):
        sale = s.one("SELECT * FROM sales WHERE id=?", (sid,))
        if not sale or sale["status"] != "Selesai":
            raise ValueError("Transaksi sudah dibatalkan atau tidak ditemukan.")
        tg = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for i in s.all("SELECT * FROM sale_items WHERE sale_id=?", (sid,)):
            if i["product_id"] is not None and i["golongan"] != "Jasa":
                s.con.execute("UPDATE products SET stok=stok+? WHERE id=?", (i["qty"], i["product_id"]))
                s.con.execute("INSERT INTO stock_moves(tgl,product_id,tipe,qty,ket,user) VALUES(?,?,?,?,?,?)", (tg, i["product_id"], "Batal Jual", i["qty"], sale["no_resi"], user))
        s.con.execute("UPDATE sales SET status='Batal' WHERE id=?", (sid,))
        s.con.execute("UPDATE visits SET sale_id=NULL WHERE sale_id=?", (sid,))
        s.con.commit()

    # ---- analitik
    def sales_df(s, a, b, status="Selesai"):
        df = s.df("SELECT * FROM sales WHERE date(tgl) BETWEEN ? AND ?" + (" AND status=?" if status else "") + " ORDER BY tgl DESC", (a, b, status) if status else (a, b))
        df["laba"] = df["total"] - df["pajak"] - df["hpp_total"]
        return df

    def items_df(s, a, b):
        df = s.df("SELECT i.*, s.no_resi, s.tgl, s.metode FROM sale_items i JOIN sales s ON s.id=i.sale_id WHERE s.status='Selesai' AND date(s.tgl) BETWEEN ? AND ?", (a, b))
        df["laba"] = (df["harga"] - df["hpp"]) * df["qty"]
        return df

    def reset_sales(s):
        for t in ("sale_items", "sales", "stock_moves", "visits"):
            s.con.execute(f"DELETE FROM {t}")
        s.con.commit()

    def reset_all(s):
        s.reset_sales()
        for t in ("products", "patients", "doctors", "suppliers"):
            s.con.execute(f"DELETE FROM {t}")
        s.con.commit()

    def seed_demo(s, days=45):
        rnd = random.Random(21)
        today = dt.datetime.now()
        if not s.one("SELECT id FROM products LIMIT 1"):
            for n, k, g, u, hb, hj, st, mn in SEED_PRODUCTS:
                e = "" if g == "Jasa" else (today + dt.timedelta(days=rnd.choice([20, 45, 75, 150, 240, 400, 520, 700, 900]) if rnd.random() > .08 else -10)).date().isoformat()
                s.upsert_product(dict(kode="", nama=n, kategori=k, golongan=g, satuan=u, harga_beli=hb, harga_jual=hj, stok=st * 2 if g != "Jasa" else 9999, stok_min=mn,
                                      batch=f"B{rnd.randint(1000, 9999)}" if g != "Jasa" else "", exp=e))
        if not s.one("SELECT id FROM doctors LIMIT 1"):
            for n, sp, t in SEED_DOCTORS:
                s.q("INSERT INTO doctors(nama,spesialis,tarif) VALUES(?,?,?)", (n, sp, t))
        if not s.one("SELECT id FROM patients LIMIT 1"):
            for n, jk, tl, tp, al, alg in SEED_PATIENTS:
                s.add_patient(dict(nama=n, jk=jk, tgl_lahir=tl, telp=tp, alamat=al, alergi=alg))
        if not s.one("SELECT id FROM suppliers LIMIT 1"):
            for n, t, a in SEED_SUPPLIERS:
                s.q("INSERT INTO suppliers(nama,telp,alamat) VALUES(?,?,?)", (n, t, a))
        prods = [p for p in s.products() if p["golongan"] != "Jasa"]
        w = [1.0 / math.sqrt(max(p["harga_jual"], 1000)) for p in prods]
        pats, docs = s.all("SELECT * FROM patients"), s.all("SELECT * FROM doctors")
        kasirs = ["Apoteker / Kasir", "Pemilik Klinik"]

        def cart_of(ps):
            cart = []
            for p in ps:
                if any(c["id"] == p["id"] for c in cart):
                    continue
                cart.append(dict(id=p["id"], uid=str(p["id"]), kode=p["kode"], nama=p["nama"], kategori=p["kategori"], golongan=p["golongan"], harga=p["harga_jual"],
                                 qty=rnd.randint(1, 3) if p["harga_jual"] < 60000 else 1, hpp=p["harga_beli"], aturan=rnd.choice(ATURAN)))
            return cart
        for d in range(days, -1, -1):
            day = today - dt.timedelta(days=d)
            for _ in range(rnd.randint(2, 6) if d else 5):
                when = day.replace(hour=rnd.randint(8, 19), minute=rnd.randint(0, 59), second=rnd.randint(0, 59))
                if when > today:
                    continue
                pt, dc = rnd.choice(pats), rnd.choice(docs)
                vid = s.register_visit(pt["id"], dc["id"], rnd.choice(KELUHAN), when)
                if d == 0 and rnd.random() < .35:
                    continue
                cart = cart_of(rnd.choices(prods, w, k=rnd.randint(1, 3)))
                tind = rnd.choice([0, 0, 25000, 60000])
                s.save_exam(vid, dict(tensi=f"{rnd.randint(105, 150)}/{rnd.randint(65, 95)}", suhu=f"{rnd.choice([36.5, 36.8, 37.2, 38.1, 38.6])}", bb=str(rnd.randint(8, 80)),
                                      keluhan=rnd.choice(KELUHAN), diagnosa=rnd.choice(DIAGNOSA), tindakan="Pemeriksaan fisik" if not tind else "Tindakan / rawat luka",
                                      biaya_tindakan=tind, catatan="Istirahat cukup, banyak minum air putih.",
                                      resep=[dict(pid=c["id"], nama=c["nama"], qty=c["qty"], aturan=c["aturan"]) for c in cart]))
                if d > 0 or rnd.random() < .4:
                    items = list(cart) + [dict(id=None, uid=f"J{vid}", kode="JSA-KON", nama=f"Jasa Konsultasi - {dc['nama']}", kategori="Layanan Klinik", golongan="Jasa", harga=dc["tarif"], qty=1, hpp=0, aturan="")]
                    if tind:
                        items.append(dict(id=None, uid=f"T{vid}", kode="JSA-TND", nama="Jasa Tindakan", kategori="Layanan Klinik", golongan="Jasa", harga=tind, qty=1, hpp=0, aturan=""))
                    tot = sum(i["harga"] * i["qty"] for i in items)
                    try:
                        s.create_sale(items, rnd.choice(kasirs), pt["id"], pt["nama"], 0, 0, math.ceil(tot / 50000) * 50000 if rnd.random() < .5 else tot,
                                      rnd.choice(["Tunai", "Tunai", "QRIS", "Transfer", "BPJS/Asuransi"]), visit_id=vid, dokter=dc["nama"], no_resep=f"RSP-{vid:05d}", when=when, commit=False)
                    except ValueError:
                        pass
            for _ in range(rnd.randint(3, 8)):                        # penjualan apotek tanpa resep
                when = day.replace(hour=rnd.randint(8, 21), minute=rnd.randint(0, 59), second=rnd.randint(0, 59))
                if when > today:
                    continue
                cart = [c for c in cart_of(rnd.choices([p for p in prods if p["golongan"] != "Keras (Resep)"], k=rnd.randint(1, 4)))]
                tot = sum(c["harga"] * c["qty"] for c in cart)
                try:
                    s.create_sale(cart, rnd.choice(kasirs), None, "Umum", 0, 0, math.ceil(tot / 10000) * 10000, rnd.choice(["Tunai", "Tunai", "QRIS", "Debit"]), when=when, commit=False)
                except ValueError:
                    pass
        for _ in range(2):                                         # antrean hari ini: menunggu
            s.register_visit(rnd.choice(pats)["id"], rnd.choice(docs)["id"], rnd.choice(KELUHAN))
        for _ in range(2):                                         # sudah diperiksa, resep belum ditebus
            pt, dc = rnd.choice(pats), rnd.choice(docs)
            vid = s.register_visit(pt["id"], dc["id"], rnd.choice(KELUHAN))
            cart = cart_of(rnd.choices(prods, w, k=2))
            s.save_exam(vid, dict(tensi="120/80", suhu="37.2", bb="60", keluhan=rnd.choice(KELUHAN), diagnosa=rnd.choice(DIAGNOSA), tindakan="Pemeriksaan fisik", biaya_tindakan=0,
                                  catatan="Banyak istirahat.", resep=[dict(pid=c["id"], nama=c["nama"], qty=c["qty"], aturan=c["aturan"]) for c in cart]))
        s.con.commit()


# ------------------------------------------------------------------ RESI, ETIKET, RESEP, SURAT
def get_sale(db, sid):
    return db.one("SELECT * FROM sales WHERE id=?", (sid,)), db.all("SELECT * FROM sale_items WHERE sale_id=? ORDER BY id", (sid,))


def lr(a, b, w):
    return a + " " * max(1, w - len(a) - len(b)) + b


def umur(tgl):
    try:
        d = dt.date.fromisoformat(tgl)
        t = dt.date.today()
        y = t.year - d.year - ((t.month, t.day) < (d.month, d.day))
        return f"{y} th" if y >= 1 else f"{(t.year - d.year) * 12 + t.month - d.month} bln"
    except Exception:
        return "-"


def receipt_text(sale, items, st, w=42):
    C = lambda t: t.center(w)
    sep, dbl = "-" * w, "=" * w
    L = [C(l) for l in textwrap.wrap(st["toko_nama"].upper(), w)] + [C(l) for l in textwrap.wrap(st["toko_alamat"], w)]
    if st["toko_telp"]:
        L.append(C("Telp. " + st["toko_telp"]))
    if st["sia"]:
        L += [C(l) for l in textwrap.wrap(st["sia"], w)]
    L += [dbl, f"No     : {sale['no_resi']}", f"Tanggal: {tgl_fmt(sale['tgl'])}", f"Kasir  : {sale['kasir']}", f"Pasien : {sale['patient_nama'] or 'Umum'}"]
    if sale.get("dokter"):
        L.append(f"Dokter : {sale['dokter']}")
    if sale.get("no_resep"):
        L.append(f"No Resep: {sale['no_resep']}")
    L.append(sep)
    for i in items:
        for ln in textwrap.wrap(i["nama"], w) or [""]:
            L.append(ln)
        L.append(lr(f"  {i['qty']} x {rp0(i['harga'])}", rp0(i["subtotal"]), w))
        if i.get("aturan"):
            L += ["  " + x for x in textwrap.wrap("Aturan: " + i["aturan"], w - 2)]
    L += [sep, lr("Subtotal", rp0(sale["subtotal"]), w)]
    if sale["diskon"]:
        L.append(lr("Diskon", "-" + rp0(sale["diskon"]), w))
    if sale["pajak"]:
        L.append(lr(f"Pajak {st['pajak']}%", rp0(sale["pajak"]), w))
    L += [dbl, lr("TOTAL", rp(sale["total"]), w), dbl, lr(f"Bayar ({sale['metode']})", rp0(sale["bayar"]), w), lr("Kembali", rp0(sale["kembali"]), w), sep,
          C(f"{len(items)} jenis, {sum(i['qty'] for i in items)} item")]
    if sale["status"] == "Batal":
        L += ["", C("*** TRANSAKSI DIBATALKAN ***")]
    L.append("")
    for t in st["footer"].split("\n"):
        L += [C(x) for x in textwrap.wrap(t, w)] or [""]
    if st["apoteker"]:
        L += ["", C("Apoteker Penanggung Jawab:")] + [C(x) for x in textwrap.wrap(st["apoteker"], w)]
    if st["garansi"]:
        L.append("")
        L += [C(x) for x in textwrap.wrap(st["garansi"], w)]
    return "\n".join(L)


def _page_css(kertas, extra=""):
    mm = RECEIPT_W[kertas][0]
    a5 = kertas == "A5"
    return f"""@page {{ size:{'A5' if a5 else f'{mm}mm auto'}; margin:3mm }}
*{{box-sizing:border-box}} body{{font-family:'Courier New',monospace;font-size:{'13' if a5 else '11'}px;color:#000;width:{mm - 6}mm;margin:0 auto;padding:2mm 0}}
.c{{text-align:center}} .logo{{width:{'28mm' if a5 else '20mm'};display:block;margin:0 auto 2mm}} h1{{font-size:{'18' if a5 else '14'}px;margin:0}}
table{{width:100%;border-collapse:collapse}} td{{padding:1px 0;vertical-align:top}} .r{{text-align:right}} .sm{{padding-left:8px}} .nm{{font-weight:bold}}
hr{{border:0;border-top:1px dashed #000;margin:5px 0}} .tot td{{font-size:{'16' if a5 else '13'}px;font-weight:bold}} .ar{{padding-left:8px;font-style:italic;font-size:{'12' if a5 else '10'}px}}
.batal{{border:2px solid #000;text-align:center;font-weight:bold;margin:6px 0;padding:3px}} .g{{font-size:{'11' if a5 else '9'}px;margin-top:6px}} {extra}"""


def _wrap_html(title, css, body, auto_print=True):
    sc = "<script>window.onload=function(){setTimeout(function(){window.print()},300)}</script>" if auto_print else ""
    return f'<!DOCTYPE html><html lang="id"><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>{css}</style></head><body>{body}{sc}</body></html>'


def _head_html(st, big_logo=False):
    esc = html.escape
    logo = f'<img class=logo src="data:image/png;base64,{logo_b64(160)}">' if st.get("tampil_logo") == "1" else ""
    return (f"{logo}<div class=c><h1>{esc(st['toko_nama'])}</h1>{esc(st['toko_alamat'])}<br>{('Telp. ' + esc(st['toko_telp'])) if st['toko_telp'] else ''}"
            f"<br>{esc(st['sia'])}</div><hr>")


def receipt_html(sale, items, st, auto_print=True):
    esc = html.escape
    rows = ""
    for i in items:
        rows += f"<tr><td colspan=2 class=nm>{esc(i['nama'])}</td></tr><tr><td class=sm>{i['qty']} x {rp0(i['harga'])}</td><td class=r>{rp0(i['subtotal'])}</td></tr>"
        if i.get("aturan"):
            rows += f"<tr><td colspan=2 class=ar>Aturan: {esc(i['aturan'])}</td></tr>"
    extra = (f"<tr><td>Diskon</td><td class=r>-{rp0(sale['diskon'])}</td></tr>" if sale["diskon"] else "") + \
            (f"<tr><td>Pajak {esc(st['pajak'])}%</td><td class=r>{rp0(sale['pajak'])}</td></tr>" if sale["pajak"] else "")
    info = f"<tr><td>No</td><td class=r>{esc(sale['no_resi'])}</td></tr><tr><td>Tanggal</td><td class=r>{tgl_fmt(sale['tgl'])}</td></tr><tr><td>Kasir</td><td class=r>{esc(sale['kasir'])}</td></tr>" \
           f"<tr><td>Pasien</td><td class=r>{esc(sale['patient_nama'] or 'Umum')}</td></tr>"
    if sale.get("dokter"):
        info += f"<tr><td>Dokter</td><td class=r>{esc(sale['dokter'])}</td></tr>"
    if sale.get("no_resep"):
        info += f"<tr><td>No Resep</td><td class=r>{esc(sale['no_resep'])}</td></tr>"
    batal = "<div class=batal>DIBATALKAN</div>" if sale["status"] == "Batal" else ""
    foot = "<br>".join(esc(x) for x in st["footer"].split("\n"))
    body = (_head_html(st) + f"<table>{info}</table><hr><table>{rows}</table><hr><table><tr><td>Subtotal</td><td class=r>{rp0(sale['subtotal'])}</td></tr>{extra}</table><hr>"
            f"<table class=tot><tr><td>TOTAL</td><td class=r>{rp(sale['total'])}</td></tr></table><hr><table><tr><td>Bayar ({esc(sale['metode'])})</td><td class=r>{rp0(sale['bayar'])}</td></tr>"
            f"<tr><td>Kembali</td><td class=r>{rp0(sale['kembali'])}</td></tr></table>{batal}<hr><div class=c>{foot}</div>"
            f"<div class='c g'>Apoteker Penanggung Jawab:<br>{esc(st['apoteker'])}</div><div class='c g'>{esc(st['garansi'])}</div>")
    return _wrap_html("Resi " + sale["no_resi"], _page_css(st.get("kertas", "80mm")), body, auto_print)


def etiket_html(sale, items, st, auto_print=True):
    esc = html.escape
    labs = ""
    for i in items:
        if i["golongan"] == "Jasa":
            continue
        p = i.get("_p") or {}
        labs += (f"<div class=lb><div class=lh><b>{esc(st['toko_nama'])}</b><br><small>{esc(st['toko_telp'])}</small></div>"
                 f"<div>Nama: <b>{esc(sale['patient_nama'] or 'Umum')}</b> &nbsp; Tgl: {tgl_fmt(sale['tgl'], False)}</div>"
                 f"<div class=ob>{esc(i['nama'])}</div><div>Jumlah: <b>{i['qty']}</b></div>"
                 f"<div class=ar2>{esc(i.get('aturan') or 'Sesuai petunjuk dokter / apoteker')}</div>"
                 f"<div><small>{esc(i['golongan'])}{(' • ED: ' + esc(p.get('exp', ''))) if p.get('exp') else ''}</small></div></div>")
    css = ("@page{size:A5 landscape;margin:6mm}body{font-family:Arial,sans-serif;margin:0}.lb{display:inline-block;vertical-align:top;width:66mm;height:40mm;border:1.5px solid #1B4BB8;"
           "border-radius:8px;padding:2.5mm;margin:1.5mm;font-size:10px;overflow:hidden;page-break-inside:avoid}.lh{border-bottom:1.5px solid #16A34A;margin-bottom:2px;color:#1B4BB8}"
           ".ob{font-size:13px;font-weight:bold;margin:2px 0}.ar2{background:#E3EEFF;padding:2px 4px;border-radius:4px;font-weight:bold;margin:2px 0}")
    return _wrap_html("Etiket Obat " + sale["no_resi"], css, labs or "<p>Tidak ada obat pada transaksi ini.</p>", auto_print)


def resep_html(visit, pat, doc, st, auto_print=True):
    esc = html.escape
    rs = json.loads(visit["resep"] or "[]")
    rows = "".join(f"<p><b>R/</b> {esc(r['nama'])} &nbsp; No. {r['qty']}<br><i>&nbsp;&nbsp;&nbsp;&nbsp;S. {esc(r.get('aturan') or '-')}</i></p>" for r in rs) or "<p>-</p>"
    css = "body{font-family:Georgia,serif;width:140mm;margin:10mm auto}h1{color:#1B4BB8;margin:0}.hd{border-bottom:3px solid #16A34A;padding-bottom:6px;margin-bottom:10px}.r{float:right}.ttd{margin-top:40px;text-align:right}"
    body = (f"<div class=hd><img src='data:image/png;base64,{logo_b64(120)}' width=54 style='float:left;margin-right:10px'><h1>{esc(st['toko_nama'])}</h1><small>{esc(st['toko_alamat'])} • Telp. {esc(st['toko_telp'])}</small></div>"
            f"<div><b>{esc(doc['nama'] if doc else '-')}</b> <small>({esc(doc['spesialis'] if doc else '')})</small><span class=r>{tgl_fmt(visit['tgl'], False)}</span></div><hr>{rows}<hr>"
            f"<div>Pro: <b>{esc(pat['nama'])}</b> ({esc(pat['no_rm'])}) &nbsp; Umur: {umur(pat['tgl_lahir'])}<br>Alergi: {esc(pat['alergi'] or 'Tidak ada')}</div>"
            f"<div class=ttd>{esc(doc['nama'] if doc else '')}<br><br>( tanda tangan )</div>")
    return _wrap_html("Resep " + visit["antrian"], css, body, auto_print)


def surat_sakit_html(visit, pat, doc, st, hari, auto_print=True):
    esc = html.escape
    t0 = dt.date.fromisoformat(visit["tgl"][:10])
    t1 = t0 + dt.timedelta(days=max(1, hari) - 1)
    css = "body{font-family:Georgia,serif;width:150mm;margin:14mm auto;line-height:1.6}h1{text-align:center;color:#1B4BB8;margin:0}.hd{border-bottom:3px solid #16A34A;margin-bottom:14px;text-align:center}.ttd{margin-top:50px;text-align:right}"
    body = (f"<div class=hd><h1>{esc(st['toko_nama'])}</h1><small>{esc(st['toko_alamat'])} • Telp. {esc(st['toko_telp'])}</small></div><h3 style='text-align:center;text-decoration:underline'>SURAT KETERANGAN SAKIT</h3>"
            f"<p>Yang bertanda tangan di bawah ini, dokter pemeriksa, menerangkan bahwa:</p><table><tr><td width=110>Nama</td><td>: <b>{esc(pat['nama'])}</b></td></tr><tr><td>No. RM</td><td>: {esc(pat['no_rm'])}</td></tr>"
            f"<tr><td>Umur</td><td>: {umur(pat['tgl_lahir'])}</td></tr><tr><td>Alamat</td><td>: {esc(pat['alamat'] or '-')}</td></tr></table>"
            f"<p>Berdasarkan pemeriksaan yang dilakukan, yang bersangkutan perlu istirahat selama <b>{hari} hari</b>, terhitung dari <b>{t0:%d-%m-%Y}</b> sampai dengan <b>{t1:%d-%m-%Y}</b>.</p>"
            f"<p>Demikian surat keterangan ini dibuat agar dapat dipergunakan sebagaimana mestinya.</p><div class=ttd>{t0:%d-%m-%Y}<br>Dokter Pemeriksa,<br><br><br><b>{esc(doc['nama'] if doc else '')}</b></div>")
    return _wrap_html("Surat Sakit " + visit["antrian"], css, body, auto_print)


def open_html(name, content):
    p = os.path.join(tempfile.gettempdir(), name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
    webbrowser.open(pathlib.Path(p).as_uri())


def receipt_pdf(path, sale, items, st):
    mm, ch = RECEIPT_W[st.get("kertas", "80mm")]
    lines = receipt_text(sale, items, st, ch).split("\n")
    wi = mm / 25.4
    fs = (wi * 72 - 14) / (ch * 0.602)
    lh = fs * 1.38 / 72
    top = 0.75 if st.get("tampil_logo") == "1" else 0.25
    hi = len(lines) * lh + top + 0.3
    fig = Figure(figsize=(wi, hi))
    if st.get("tampil_logo") == "1":
        ax = fig.add_axes([(wi - .5) / 2 / wi, 1 - .62 / hi, .5 / wi, .5 / hi])
        ax.imshow(np.array(make_logo(200)))
        ax.axis("off")
    for i, ln in enumerate(lines):
        fig.text(7 / (wi * 72), 1 - (top + (i + .8) * lh) / hi, ln, family="DejaVu Sans Mono", fontsize=fs, va="baseline")
    fig.savefig(path, format="pdf")


# ------------------------------------------------------------------ LAPORAN
def metrics(S, I, V):
    om, trx = float(S["total"].sum()), len(S)
    obat = I[I["golongan"] != "Jasa"] if len(I) else I
    return dict(omzet=om, laba=float(S["laba"].sum()), trx=trx, item=int(obat["qty"].sum()) if len(obat) else 0, avg=om / trx if trx else 0.0,
                diskon=float(S["diskon"].sum()), kunjungan=int((V["status"] != "Batal").sum()) if len(V) else 0)


def report_frames(db, a, b):
    S, I, V = db.sales_df(a, b), db.items_df(a, b), db.visits_df(a, b)
    out = {"S": S, "I": I, "V": V, "m": metrics(S, I, V)}
    E = pd.DataFrame
    out.update({k: E() for k in ("harian", "obat", "layanan", "kategori", "metode", "dokter", "kunjungan", "transaksi")})
    if len(S):
        h = S.assign(Tanggal=S["tgl"].str[:10]).groupby("Tanggal").agg(Transaksi=("id", "count"), Omzet=("total", "sum"), Diskon=("diskon", "sum"), Laba=("laba", "sum")).reset_index()
        ob = I[I["golongan"] != "Jasa"]
        it = ob.assign(Tanggal=ob["tgl"].str[:10]).groupby("Tanggal")["qty"].sum().rename("Item")
        h = h.merge(it, on="Tanggal", how="left")
        kv = V[V["status"] != "Batal"].assign(Tanggal=V["tgl"].str[:10]).groupby("Tanggal").size().rename("Kunjungan") if len(V) else pd.Series(dtype=int, name="Kunjungan")
        out["harian"] = h.merge(kv, on="Tanggal", how="left").fillna(0)[["Tanggal", "Kunjungan", "Transaksi", "Item", "Omzet", "Diskon", "Laba"]]
        out["obat"] = (ob.groupby(["kode", "nama", "kategori", "golongan"]).agg(Terjual=("qty", "sum"), Penjualan=("subtotal", "sum"), Laba=("laba", "sum")).reset_index()
                       .sort_values("Terjual", ascending=False).rename(columns={"kode": "Kode", "nama": "Obat / Produk", "kategori": "Kategori", "golongan": "Golongan"}))
        jj = I[I["golongan"] == "Jasa"]
        if len(jj):
            out["layanan"] = jj.assign(Layanan=jj["nama"].str.replace(r" - .*", "", regex=True)).groupby("Layanan").agg(Jumlah=("qty", "sum"), Pendapatan=("subtotal", "sum")).reset_index().sort_values("Pendapatan", ascending=False)
        k = I.groupby("kategori").agg(Terjual=("qty", "sum"), Penjualan=("subtotal", "sum"), Laba=("laba", "sum")).reset_index().sort_values("Penjualan", ascending=False)
        k["Kontribusi %"] = (k["Penjualan"] / k["Penjualan"].sum() * 100).round(1)
        out["kategori"] = k.rename(columns={"kategori": "Kategori"})
        out["metode"] = S.groupby("metode").agg(Transaksi=("id", "count"), Omzet=("total", "sum")).reset_index().rename(columns={"metode": "Metode"}).sort_values("Omzet", ascending=False)
        out["transaksi"] = S[["no_resi", "tgl", "kasir", "patient_nama", "dokter", "subtotal", "diskon", "pajak", "total", "metode", "laba"]].rename(
            columns={"no_resi": "No Resi", "tgl": "Tanggal", "kasir": "Kasir", "patient_nama": "Pasien", "dokter": "Dokter", "subtotal": "Subtotal", "diskon": "Diskon", "pajak": "Pajak", "total": "Total", "metode": "Metode", "laba": "Laba"})
    if len(V):
        out["dokter"] = V.groupby("dokter").agg(Kunjungan=("id", "count"), Selesai=("status", lambda x: int((x == "Selesai").sum())), Batal=("status", lambda x: int((x == "Batal").sum()))).reset_index().rename(columns={"dokter": "Dokter"})
        out["kunjungan"] = V[["antrian", "tgl", "no_rm", "pasien", "dokter", "keluhan", "diagnosa", "status"]].rename(
            columns={"antrian": "Antrian", "tgl": "Tanggal", "no_rm": "No RM", "pasien": "Pasien", "dokter": "Dokter", "keluhan": "Keluhan", "diagnosa": "Diagnosa", "status": "Status"})
    return out


def fill_days(h, a, b):
    if h.empty:
        return h
    start = max(dt.date.fromisoformat(a), dt.date.fromisoformat(h["Tanggal"].min()))
    idx = pd.date_range(start, dt.date.fromisoformat(b)).strftime("%Y-%m-%d")
    return h.set_index("Tanggal").reindex(idx, fill_value=0).rename_axis("Tanggal").reset_index()


def report_text(R, st, a, b):
    m = R["m"]
    L = [f"LAPORAN {st['toko_nama'].upper()}", f"Periode : {a} s/d {b}", f"Dicetak : {dt.datetime.now():%d-%m-%Y %H:%M}", "",
         f"Total Omzet       : {rp(m['omzet'])}", f"Laba Kotor        : {rp(m['laba'])}", f"Jumlah Transaksi  : {m['trx']}", f"Kunjungan Pasien : {m['kunjungan']}",
         f"Obat Terjual      : {m['item']}", f"Rata-rata / Trx   : {rp(m['avg'])}", ""]
    if not R["obat"].empty:
        L.append("5 Obat Terlaris:")
        for i, (_, r) in enumerate(R["obat"].head(5).iterrows(), 1):
            L.append(f"  {i}. {r['Obat / Produk']} - {int(r['Terjual'])} terjual ({rp(r['Penjualan'])})")
    return "\n".join(L)


def export_excel(path, R, st, a, b):
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.chart import BarChart, PieChart, Reference
    from openpyxl.utils import get_column_letter
    m = R["m"]
    summary = pd.DataFrame({"Keterangan": ["Klinik / Apotek", "Periode", "Total Omzet", "Laba Kotor", "Jumlah Transaksi", "Kunjungan Pasien", "Obat Terjual", "Rata-rata / Transaksi", "Total Diskon"],
                            "Nilai": [st["toko_nama"], f"{a} s/d {b}", m["omzet"], m["laba"], m["trx"], m["kunjungan"], m["item"], m["avg"], m["diskon"]]})
    I = R["I"]
    det = I[["no_resi", "tgl", "kode", "nama", "kategori", "golongan", "harga", "qty", "subtotal", "laba", "aturan"]].rename(
        columns={"no_resi": "No Resi", "tgl": "Tanggal", "kode": "Kode", "nama": "Item", "kategori": "Kategori", "golongan": "Golongan", "harga": "Harga", "qty": "Qty", "subtotal": "Subtotal", "laba": "Laba", "aturan": "Aturan Pakai"})
    sheets = [("Ringkasan", summary), ("Harian", R["harian"]), ("Obat", R["obat"]), ("Layanan", R["layanan"]), ("Kategori", R["kategori"]), ("Metode Bayar", R["metode"]),
              ("Dokter", R["dokter"]), ("Kunjungan", R["kunjungan"]), ("Transaksi", R["transaksi"]), ("Detail Item", det)]
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets:
            (df if len(df) else pd.DataFrame({"Info": ["Tidak ada data pada periode ini"]})).to_excel(xw, sheet_name=name, index=False)
        thin = Side(style="thin", color="DCE7F7")
        money = {"Omzet", "Diskon", "Laba", "Penjualan", "Subtotal", "Pajak", "Total", "Harga", "Nilai", "Pendapatan"}
        for name, df in sheets:
            ws = xw.sheets[name]
            ws.sheet_properties.tabColor = "2563EB"
            ws.freeze_panes = "A2"
            for c in ws[1]:
                c.fill = PatternFill("solid", fgColor="1B4BB8")
                c.font = Font(bold=True, color="FFFFFF")
                c.alignment = Alignment(horizontal="center", vertical="center")
            for ci, col in enumerate(ws.columns, 1):
                hd = str(col[0].value)
                ws.column_dimensions[get_column_letter(ci)].width = min(46, max(12, max(len(str(c.value)) if c.value is not None else 0 for c in col) + 3))
                for c in col[1:]:
                    c.border = Border(bottom=thin)
                    if hd in money and isinstance(c.value, (int, float)):
                        c.number_format = '"Rp" #,##0'
            for ri in range(3, ws.max_row + 1, 2):
                for c in ws[ri]:
                    c.fill = PatternFill("solid", fgColor="F2F7FE")
        wg = xw.book.create_sheet("Grafik")
        wg.sheet_properties.tabColor = "16A34A"
        wg["A1"] = f"Grafik {st['toko_nama']}  {a} s/d {b}"
        wg["A1"].font = Font(bold=True, size=14, color="1B4BB8")
        if len(R["harian"]) > 0:
            ws = xw.sheets["Harian"]
            n = ws.max_row
            ch = BarChart()
            ch.title, ch.height, ch.width = "Omzet & Laba Harian", 9, 22
            ch.add_data(Reference(ws, min_col=5, min_row=1, max_row=n), titles_from_data=True)
            ch.add_data(Reference(ws, min_col=7, min_row=1, max_row=n), titles_from_data=True)
            ch.set_categories(Reference(ws, min_col=1, min_row=2, max_row=n))
            wg.add_chart(ch, "A3")
            c2 = BarChart()
            c2.title, c2.height, c2.width = "Kunjungan Pasien per Hari", 8, 22
            c2.add_data(Reference(ws, min_col=2, min_row=1, max_row=n), titles_from_data=True)
            c2.set_categories(Reference(ws, min_col=1, min_row=2, max_row=n))
            wg.add_chart(c2, "A22")
        if len(R["kategori"]) > 0:
            ws = xw.sheets["Kategori"]
            pc = PieChart()
            pc.title, pc.height, pc.width = "Penjualan per Kategori", 9, 12
            pc.add_data(Reference(ws, min_col=3, min_row=1, max_row=ws.max_row), titles_from_data=True)
            pc.set_categories(Reference(ws, min_col=1, min_row=2, max_row=ws.max_row))
            wg.add_chart(pc, "A39")


def export_pdf(path, R, st, a, b):
    m = R["m"]
    with PdfPages(path) as pdf:
        fig = Figure(figsize=(8.27, 11.69))
        ax = fig.add_axes([0, .90, 1, .10])
        ax.imshow(np.array(_grad(400, 40, GA, GB, 1, 0))[..., :3], aspect="auto", extent=[0, 1, 0, 1])
        ax.axis("off")
        ax.text(.11, .5, st["toko_nama"], color="white", fontsize=16, fontweight="bold", va="center", transform=ax.transAxes)
        ax.text(.95, .5, f"Laporan Klinik & Apotek\n{a} s/d {b}", color="white", fontsize=10, va="center", ha="right", transform=ax.transAxes)
        la = fig.add_axes([.015, .91, .08, .08])
        la.imshow(np.array(make_logo(120)))
        la.axis("off")
        for i, (t, v) in enumerate([("Omzet", rp(m["omzet"])), ("Laba Kotor", rp(m["laba"])), ("Transaksi", str(m["trx"])), ("Kunjungan Pasien", str(m["kunjungan"]))]):
            x = .05 + i * .225
            fig.patches.append(matplotlib.patches.FancyBboxPatch((x, .81), .205, .065, boxstyle="round,pad=0.002,rounding_size=0.01", transform=fig.transFigure, fc="#E3EEFF", ec="#DCE7F7"))
            fig.text(x + .012, .855, t, fontsize=8, color=MUTED)
            fig.text(x + .012, .823, v, fontsize=11 if len(v) < 13 else 9, fontweight="bold", color=PRI_D)
        h = fill_days(R["harian"], a, b)
        if len(h):
            ax = fig.add_axes([.09, .56, .86, .21])
            style_ax(ax)
            ax.bar(range(len(h)), h["Omzet"], color=PRI, label="Omzet")
            ax.plot(range(len(h)), h["Laba"], color=CORAL, marker="o", ms=3, label="Laba")
            step = max(1, len(h) // 10)
            ax.set_xticks(range(0, len(h), step))
            ax.set_xticklabels([h["Tanggal"].iloc[i][5:] for i in range(0, len(h), step)], fontsize=7)
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: short_rp(v)))
            ax.set_title("Omzet & Laba Harian", loc="left", fontsize=10, fontweight="bold", color=TEXT)
            ax.legend(frameon=False, fontsize=8)
            k = R["kategori"]
            donut(fig.add_axes([.06, .27, .38, .22]), list(k["Kategori"]), list(k["Penjualan"]), "Penjualan per Kategori")
            p = R["obat"].head(7).iloc[::-1]
            ax3 = fig.add_axes([.62, .29, .34, .20])
            style_ax(ax3)
            ax3.barh([short(x, 18) for x in p["Obat / Produk"]], p["Terjual"], color=EMER)
            ax3.set_title("Obat Terlaris (qty)", loc="left", fontsize=10, fontweight="bold", color=TEXT)
            ax3.tick_params(labelsize=7)
            ax4 = fig.add_axes([.09, .05, .38, .17])
            style_ax(ax4)
            ax4.bar(range(len(h)), h["Kunjungan"], color="#06B6D4")
            ax4.set_title("Kunjungan Pasien per Hari", loc="left", fontsize=10, fontweight="bold", color=TEXT)
            ax4.set_xticks([])
            me = R["metode"]
            donut(fig.add_axes([.58, .05, .30, .17]), list(me["Metode"]), list(me["Omzet"]), "Metode Pembayaran")
        else:
            fig.text(.5, .6, "Tidak ada transaksi pada periode ini", ha="center", color=MUTED)
        fig.text(.5, .01, f"Dicetak {dt.datetime.now():%d-%m-%Y %H:%M} • {APP_NAME}", ha="center", fontsize=7, color=MUTED)
        pdf.savefig(fig)
        for title, df, money_cols in [("Ringkasan Harian", R["harian"], {"Omzet", "Diskon", "Laba"}), ("Obat Terlaris", R["obat"], {"Penjualan", "Laba"}),
                                      ("Daftar Kunjungan Pasien", R["kunjungan"], set()), ("Daftar Transaksi", R["transaksi"], {"Subtotal", "Diskon", "Pajak", "Total", "Laba"})]:
            if df.empty:
                continue
            d = df.copy()
            for c in d.columns:
                if c in money_cols:
                    d[c] = d[c].map(rp0)
            for p0 in range(0, len(d), 32):
                f2 = Figure(figsize=(8.27, 11.69))
                ax = f2.add_axes([.04, .04, .92, .86])
                ax.axis("off")
                f2.text(.04, .94, f"{title}  ({a} s/d {b})", fontsize=13, fontweight="bold", color=PRI_D)
                chunk = d.iloc[p0:p0 + 32]
                tb = ax.table(cellText=chunk.astype(str).values.tolist(), colLabels=list(chunk.columns), loc="upper center", cellLoc="left")
                tb.auto_set_font_size(False)
                tb.set_fontsize(7)
                tb.auto_set_column_width(list(range(len(chunk.columns))))
                tb.scale(1, 1.5)
                for (r, c), cell in tb.get_celld().items():
                    cell.set_edgecolor("#DCE7F7")
                    if r == 0:
                        cell.set_facecolor("#1B4BB8")
                        cell.set_text_props(color="white", fontweight="bold")
                    elif r % 2 == 0:
                        cell.set_facecolor("#F2F7FE")
                f2.text(.5, .015, f"Halaman {pdf.get_pagecount() + 1} • {APP_NAME}", ha="center", fontsize=7, color=MUTED)
                pdf.savefig(f2)

def style_ax(ax):
    ax.set_facecolor("white")
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(BORDER)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color="#E5EEFA")
    ax.set_axisbelow(True)


def donut(ax, labels, values, title="", k=1.0):
    ax.clear()
    ax.grid(False)
    if not len(values) or sum(values) <= 0:
        ax.axis("off")
        return
    ax.pie(values, colors=PAL[:len(values)], startangle=90, counterclock=False, radius=.55 + .45 * k,
           wedgeprops=dict(width=.36, edgecolor="white"))
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")
    ax.legend([short(str(x), 16) for x in labels], loc="center left", bbox_to_anchor=(1.0, .5), frameon=False, fontsize=7.5, handlelength=1)


# ------------------------------------------------------------------ WIDGET UI
def F(size=12, bold=False):
    return ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


def card(master, **kw):
    return ctk.CTkFrame(master, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER, **kw)


def scale_of(w):
    try:
        return float(ctk.ScalingTracker.get_widget_scaling(w))
    except Exception:
        try:
            return w.winfo_fpixels("1i") / 96
        except Exception:
            return 1.0


def bg_of(w):
    while w is not None:
        try:
            c = w.cget("fg_color")
            if isinstance(c, (tuple, list)):
                c = c[0]
            if c and c != "transparent":
                return c
        except Exception:
            pass
        try:
            c = w.cget("bg")
            if c:
                return c
        except Exception:
            pass
        w = getattr(w, "master", None)
    return CARD


_IMG = {}


def _rimg(w, h, r, fill=None, grad=False, boost=0.0):
    key = (w, h, r, fill, grad, boost)
    if key in _IMG:
        return _IMG[key]
    S = 2
    if grad:
        im = _grad(w * S, h * S, GA, GB, 1.0, 0.0)
        if boost:
            im = Image.blend(im, Image.new("RGBA", im.size, (255, 255, 255, 255)), boost)
    else:
        im = Image.new("RGBA", (w * S, h * S), fill)
    if fill != (0, 0, 0, 0):
        m = Image.new("L", (w * S, h * S), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=r * S, fill=255)
        im.putalpha(m)
    _IMG[key] = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS))
    return _IMG[key]


class GBtn(tk.Canvas):
    """Tombol gradasi teal-emerald (kind='grad'), item menu sidebar ('nav'/'logout')."""

    def __init__(s, master, text, cmd=None, w=None, h=34, size=11, kind="grad", anchor="center", static=False, pill=False, bg=None):
        sc = scale_of(master)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(size * sc)), weight="bold")
        pw = int(w * sc) if w else s.font.measure(text) + int(36 * sc)
        ph = int(h * sc)
        super().__init__(master, width=pw, height=ph, bg=bg or bg_of(master), highlightthickness=0, bd=0, cursor="" if static else "hand2")
        s.pw, s.ph, s.kind, s.cmd, s.active = pw, ph, kind, cmd, False
        r = ph // 2 if pill else int(9 * sc)
        s.I = {"act": _rimg(pw, ph, r, grad=True), "hov": _rimg(pw, ph, r, grad=True, boost=.2)}
        if kind == "grad":
            s.I["n"] = s.I["act"]
        else:
            s.I["n"] = _rimg(pw, ph, r, fill=(0, 0, 0, 0))
            s.I["hov"] = _rimg(pw, ph, r, fill=(22, 62, 117, 255) if kind == "nav" else (110, 40, 45, 255))
        s.base = {"grad": "white", "nav": NAV_TXT, "logout": "#FFA9A9"}[kind]
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        s.tx = s.create_text(pw // 2 if anchor == "center" else int(16 * sc), ph // 2, text=text, font=s.font, fill=s.base, anchor=anchor)
        if not static:
            s.bind("<Enter>", lambda e: s._st("hov"))
            s.bind("<Leave>", lambda e: s._st("n"))
            s.bind("<ButtonRelease-1>", s._rel)

    def _st(s, st):
        if s.kind == "grad":
            img, col = s.I["hov"] if st == "hov" else s.I["n"], "white"
        elif s.active:
            img, col = s.I["act"], "white"
        else:
            img = s.I["hov"] if st == "hov" else s.I["n"]
            col = "white" if st == "hov" else s.base
        s.itemconfig(s.bgid, image=img)
        s.itemconfig(s.tx, fill=col)

    def set_active(s, a):
        s.active = a
        s._st("n")

    def _rel(s, e):
        if s.cmd and 0 <= e.x <= s.pw and 0 <= e.y <= s.ph:
            s._st("n")
            s.cmd()


class GStrip(tk.Canvas):
    """Garis aksen gradasi selebar induknya."""

    def __init__(s, master, h=4):
        sc = scale_of(master)
        s._h, s._w = max(2, int(h * sc)), 0
        super().__init__(master, height=s._h, width=10, bg=bg_of(master), highlightthickness=0, bd=0)
        s.bind("<Configure>", s._draw)

    def _draw(s, e):
        if e.width < 4 or e.width == s._w:
            return
        s._w = e.width
        try:
            im = _grad(e.width, s._h, GA, GB, 1.0, 0.0)
            m = Image.new("L", im.size, 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2, fill=255)
            im.putalpha(m)
            s._ph = ImageTk.PhotoImage(im)
            s.delete("all")
            s.create_image(0, 0, anchor="nw", image=s._ph)
        except tk.TclError:
            pass


def btn(master, text, cmd, kind="primary", width=None, h=34, size=11):
    if kind == "primary":
        return GBtn(master, text, cmd, w=width, h=h, size=size)
    col = {"ghost": ("#EAF1FC", "#D6E4FA", TEXT), "danger": ("#FFE9E9", "#FFD6CF", "#C23B28"),
           "sky": ("#E3EEFF", "#CFE1FF", PRI_D), "side": ("#163E75", "#1F5199", "#E3EEFF"),
           "coral": (CORAL, "#F0533E", "white")}[kind]
    f = tkfont.Font(family="Segoe UI", size=-size, weight="bold")
    return ctk.CTkButton(master, text=text, command=cmd, fg_color=col[0], hover_color=col[1], text_color=col[2],
                         corner_radius=8, height=h, width=width or f.measure(text) + 30, font=F(size, True))


def style_tree():
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=28, borderwidth=0, font=("Segoe UI", 10))
    st.configure("Treeview.Heading", background="#E6EFFD", foreground=PRI_D, relief="flat", font=("Segoe UI", 10, "bold"), padding=(6, 6))
    st.map("Treeview", background=[("selected", "#C9DCFB")], foreground=[("selected", TEXT)])
    st.map("Treeview.Heading", background=[("active", "#D3E3FB")])


def entry(master, var=None, ph="", width=200, h=34, **kw):
    """CTkEntry + placeholder yang tetap tampil walau memakai StringVar (disinkronkan manual)."""
    e = ctk.CTkEntry(master, placeholder_text=ph, width=width, height=h, corner_radius=8, fg_color="white",
                     border_color=BORDER, text_color=TEXT, placeholder_text_color="#8AA6C9", font=F(12), **kw)
    if var is not None:
        if var.get():
            e.insert(0, var.get())

        def sync(*_):
            try:
                if e.get() != var.get():
                    stt = e.cget("state")
                    e.configure(state="normal")
                    e.delete(0, "end")
                    if var.get():
                        e.insert(0, var.get())
                    e.configure(state=stt)
            except tk.TclError:
                pass
        e.bind("<KeyRelease>", lambda ev: var.set(e.get()), add="+")
        var.trace_add("write", sync)
    return e


def money_entry(master, var, width=160, h=34, **kw):
    e = entry(master, var, "0", width, h, **kw)

    def fm(_=None):
        d = re.sub(r"\D", "", var.get())
        var.set(f"{int(d):,}".replace(",", ".") if d else "")
        e.icursor("end")
    e.bind("<KeyRelease>", fm)
    return e


def option(master, values, var, cmd=None, width=170, h=34):
    return ctk.CTkOptionMenu(master, values=values, variable=var, command=cmd, width=width, height=h, corner_radius=8, fg_color="white",
                             button_color=PRI, button_hover_color=PRI_D, text_color=TEXT, dropdown_fg_color="white", dropdown_text_color=TEXT,
                             dropdown_hover_color=PRI_L, font=F(12), dropdown_font=F(12))


class Table(ctk.CTkFrame):
    def __init__(s, master, height=12):
        super().__init__(master, fg_color=CARD, corner_radius=10, border_width=1, border_color=BORDER)
        s.tv = ttk.Treeview(s, show="headings", height=height, selectmode="browse")
        s.tv.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        s.grid_rowconfigure(0, weight=1)
        s.grid_columnconfigure(0, weight=1)
        sbk = dict(fg_color=CARD, button_color="#B6CDF0", button_hover_color=PRI, corner_radius=5, border_spacing=1)
        s.vs = ctk.CTkScrollbar(s, orientation="vertical", width=11, command=s.tv.yview, **sbk)
        s.hs = ctk.CTkScrollbar(s, orientation="horizontal", height=11, command=s.tv.xview, **sbk)
        s._need, s._hover = {"v": False, "h": False}, False

        def mk_set(key, bar):
            def _set(lo, hi):
                bar.set(lo, hi)
                s._need[key] = float(lo) > 0.0 or float(hi) < 1.0
                s._bars()
            return _set
        s.tv.configure(yscrollcommand=mk_set("v", s.vs), xscrollcommand=mk_set("h", s.hs))
        for w in (s, s.tv, s.vs, s.hs):
            w.bind("<Enter>", s._enter, add="+")
            w.bind("<Leave>", s._leave, add="+")
        s.tv.tag_configure("alt", background="#F5F9FF")
        s.tv.tag_configure("top", background=PRI_L)
        s.tv.tag_configure("bad", background="#FFECEC")
        s.tv.tag_configure("warn", background="#FFF5DC")

    def _bars(s):
        if s._hover and s._need["v"]:
            s.vs.place(relx=1.0, rely=0.0, y=6, x=-5, relheight=1.0, anchor="ne")
            s.vs.lift()
        else:
            s.vs.place_forget()
        if s._hover and s._need["h"]:
            s.hs.place(relx=0.0, rely=1.0, x=6, y=-5, relwidth=1.0, anchor="sw")
            s.hs.lift()
        else:
            s.hs.place_forget()

    def _enter(s, _e=None):
        s._hover = True
        s._bars()

    def _leave(s, _e=None):
        def chk():
            try:
                x, y = s.winfo_pointerxy()
                w = s.winfo_containing(x, y)
                s._hover = w is not None and str(w).startswith(str(s))
                s._bars()
            except Exception:
                pass
        s.after(120, chk)

    def load(s, cols, rows, widths=None, tags=None, iids=None, stretch=None, center=()):
        s.tv.delete(*s.tv.get_children())
        s.tv["columns"] = cols
        for ci, c in enumerate(cols):
            vals = [str(r[ci]) for r in rows[:60]]
            a = "center" if (c in center or (vals and all(NUMRE.match(v) for v in vals))) else "w"
            s.tv.heading(c, text=c, anchor=a)
            kw = {} if stretch is None else {"stretch": c == stretch}
            s.tv.column(c, width=(widths or {}).get(c, 95), minwidth=50, anchor=a, **kw)
        for i, r in enumerate(rows):
            tag = (tags[i] if tags and tags[i] else ("alt" if i % 2 else ""))
            s.tv.insert("", "end", iid=str(iids[i]) if iids else None, values=r, tags=(tag,))

    def selected(s):
        sel = s.tv.selection()
        return sel[0] if sel else None


class Chart(ctk.CTkFrame):
    def __init__(s, master, w=5, h=3, fixed=None):
        super().__init__(master, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER, **({"height": fixed, "width": 10} if fixed else {}))
        if fixed:
            s.pack_propagate(False)
        s.fig = Figure(figsize=(w, h), dpi=100, facecolor=CARD)
        s.cv = FigureCanvasTkAgg(s.fig, master=s)
        s.cv.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)

    def anim(s, fn, frames=14):
        def step(i):
            if not s.winfo_exists():
                return
            s.draw(lambda ax: fn(ax, 1 - (1 - i / frames) ** 3))
            if i < frames:
                s.after(28, lambda: step(i + 1))
        step(1)

    def draw(s, fn):
        s.fig.clf()
        ax = s.fig.add_subplot(111)
        style_ax(ax)
        fn(ax)
        try:
            s.fig.tight_layout()
        except Exception:
            pass
        s.cv.draw_idle()


def chart_trend(ax, h, k=1.0, title="Omzet & Laba Harian"):
    x = np.arange(len(h))
    ax.bar(x, h["Omzet"] * k, color=PRI, label="Omzet", width=.7)
    ax.plot(x, h["Laba"] * k, color=CORAL, marker="o", ms=3, lw=2, label="Laba")
    step = max(1, math.ceil(len(h) / 7))
    ax.set_xticks(x[::step])
    ax.set_xticklabels([t[8:] + "/" + t[5:7] for t in h["Tanggal"].iloc[::step]], fontsize=8)
    ax.set_ylim(0, max(1, float(h["Omzet"].max()) * k) * 1.3)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: short_rp(v)))
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper left", ncol=2)


def chart_barh(ax, labels, vals, title, color=EMER, k=1.0):
    ax.barh([short(x, 20) for x in labels][::-1], [v * k for v in vals][::-1], color=color)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#E5EEFA")
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")


class Page(ctk.CTkFrame):
    def __init__(s, app, master):
        super().__init__(master, fg_color=BG)
        s.app, s.db = app, app.db
        s.build()

    def build(s):
        pass


class ScrollPage(ctk.CTkScrollableFrame):
    def __init__(s, app, master):
        super().__init__(master, fg_color=BG, corner_radius=0, scrollbar_button_color="#BCD3F5", scrollbar_button_hover_color="#9CBBEA")
        s.app, s.db = app, app.db
        s.build()

    def place_configure(s, cnf={}, **kw):
        return s._parent_frame.place_configure(cnf, **kw)

    def build(s):
        pass


def kpi_card(parent, col, t, v, sub, ic, color, tint, h=104, strip=True):
    c = card(parent, width=10, height=h)
    c.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 10, 0))
    c.pack_propagate(False)
    ctk.CTkLabel(c, text=ic, width=46, height=46, corner_radius=12, fg_color=tint, text_color=color, font=F(20)).pack(side="left", padx=(14, 10), pady=14)
    b = ctk.CTkFrame(c, fg_color="transparent")
    b.pack(side="left", fill="both", expand=True, pady=12)
    ctk.CTkLabel(b, text=t, font=F(11), text_color=MUTED).pack(anchor="w")
    vl = ctk.CTkLabel(b, text=v, font=F(18 if h <= 96 else 20, True), text_color=TEXT)
    vl.pack(anchor="w")
    sl = ctk.CTkLabel(b, text=sub, font=F(10), text_color=color)
    sl.pack(anchor="w")
    if strip:
        GStrip(c, h=4).place(x=12, y=1, relwidth=1, width=-24)
    return vl


def empty_state(parent, app, title, sub, demo=True):
    e = card(parent, height=430)
    e.grid(row=1, column=0, columnspan=2, rowspan=3, sticky="nsew", pady=(10, 0))
    mid = ctk.CTkFrame(e, fg_color="transparent")
    mid.place(relx=.5, rely=.45, anchor="center")
    app.empty_logo = ctk.CTkImage(make_logo(160), size=(84, 84))
    ctk.CTkLabel(mid, image=app.empty_logo, text="").pack()
    ctk.CTkLabel(mid, text=title, font=F(18, True), text_color=TEXT).pack(pady=(12, 4))
    ctk.CTkLabel(mid, text=sub, font=F(12), text_color=MUTED).pack()
    if demo:
        btn(mid, "⚡ Isi Data Demo (produk & 45 hari transaksi)", app.load_demo, width=330).pack(pady=16)


class Dialog(ctk.CTkToplevel):
    def __init__(s, master, title, w=440, h=500):
        super().__init__(master)
        s.title(title)
        s.configure(fg_color=BG)
        s.resizable(False, False)
        s.geometry(f"{w}x{h}+{max(0, master.winfo_rootx() + (master.winfo_width() - w) // 2)}+{max(0, master.winfo_rooty() + (master.winfo_height() - h) // 3)}")
        s.transient(master)
        s.after(150, lambda: (s.lift(), s.focus_force(), s.grab_set()))
        s.body = ctk.CTkFrame(s, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        s.body.pack(fill="both", expand=True, padx=14, pady=14)
        s.body.grid_columnconfigure(1, weight=1)
        s.r = 0
        ctk.CTkLabel(s.body, text=title, font=F(16, True), text_color=TEXT).grid(row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 8))
        GStrip(s.body, h=3).grid(row=1, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 8))
        s.r = 2

    def add(s, label, widget):
        ctk.CTkLabel(s.body, text=label, font=F(11, True), text_color=MUTED).grid(row=s.r, column=0, sticky="w", padx=(18, 8), pady=5)
        widget.grid(row=s.r, column=1, sticky="ew", padx=(0, 18), pady=5)
        s.r += 1

    def buttons(s, on_ok, ok="💾 Simpan"):
        f = ctk.CTkFrame(s.body, fg_color="transparent")
        f.grid(row=s.r, column=0, columnspan=2, sticky="e", padx=18, pady=(14, 14))
        btn(f, "Batal", s.destroy, "ghost").pack(side="left", padx=6)
        btn(f, ok, on_ok).pack(side="left")





# ------------------------------------------------------------------ DASHBOARD
def exp_status(p):
    """Kembalikan (label, tag) status kedaluwarsa: expired / segera / aman."""
    if p.get("golongan") == "Jasa" or not p.get("exp"):
        return "", None
    try:
        d = (dt.date.fromisoformat(p["exp"]) - dt.date.today()).days
    except ValueError:
        return "", None
    if d < 0:
        return "KEDALUWARSA", "bad"
    if d <= 90:
        return f"{d} hari lagi", "warn"
    return "", None


class Dashboard(ScrollPage):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1, uniform="d")
        s.grid_rowconfigure(2, minsize=330)
        db = s.db
        today = dt.date.today()
        t0 = today.isoformat()
        y0 = (today - dt.timedelta(days=1)).isoformat()
        S, I, V = db.sales_df(t0, t0), db.items_df(t0, t0), db.visits_df(t0, t0)
        m = metrics(S, I, V)
        yo = float(db.sales_df(y0, y0)["total"].sum())
        low, exp = db.low_stock(), db.expiring()
        wait = int((V["status"] == "Menunggu").sum()) if len(V) else 0
        row = ctk.CTkFrame(s, fg_color="transparent")
        row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        row.grid_columnconfigure(tuple(range(5)), weight=1, uniform="c")
        row.grid_rowconfigure(0, minsize=104)
        delta = ("▲ " if m["omzet"] >= yo else "▼ ") + (f"{abs(m['omzet'] - yo) / yo * 100:.0f}% vs kemarin" if yo else "kemarin belum ada transaksi")
        for i, (t, sub, ic, col, tint, num, fn) in enumerate([
                ("Omzet Hari Ini", delta, "💰", PRI, "#E3EEFF", m["omzet"], rp), ("Kunjungan Pasien", f"{wait} pasien menunggu", "🩺", "#0891B2", "#DDF5FA", m["kunjungan"], lambda v: f"{v:.0f}"),
                ("Laba Kotor", f"{m['trx']} transaksi hari ini", "📈", EMER, "#DFF5E8", m["laba"], rp), ("Stok Menipis", "perlu restok" if low else "stok aman", "📦", GOLD, "#FFF3D6", len(low), lambda v: f"{v:.0f}"),
                ("Obat Kedaluwarsa", f"≤ {db.settings()['exp_hari']} hari / sudah ED" if exp else "tidak ada", "⏳", CORAL, "#FFE9E9", len(exp), lambda v: f"{v:.0f}")]):
            s.app.count_up(kpi_card(row, i, t, "0", sub, ic, col, tint), num, fn)
        if not db.products():
            return empty_state(s, s.app, "Belum ada data klinik & apotek", "Tambahkan obat di menu Obat & Layanan atau isi data demo untuk mencoba semua fitur.")
        a = (today - dt.timedelta(days=13)).isoformat()
        R = report_frames(db, a, t0)
        h = fill_days(R["harian"], a, t0)
        if h.empty:
            h = pd.DataFrame({"Tanggal": pd.date_range(a, t0).strftime("%Y-%m-%d"), "Omzet": 0, "Laba": 0, "Kunjungan": 0})
        c1, c2 = Chart(s, 5, 3.2, fixed=330), Chart(s, 5, 3.2, fixed=330)
        c1.grid(row=2, column=0, sticky="nsew", padx=(0, 5))
        c2.grid(row=2, column=1, sticky="nsew", padx=(5, 0))
        c1.anim(lambda ax, k: chart_trend(ax, h, k, "Omzet & Laba 14 Hari Terakhir"))
        R30 = report_frames(db, (today - dt.timedelta(days=29)).isoformat(), t0)
        k_ = R30["kategori"]
        if len(k_):
            lab, val = list(k_["Kategori"]), list(k_["Penjualan"])
            c2.anim(lambda ax, k: donut(ax, lab, val, "Penjualan per Kategori (30 hari)", k))
        row3 = ctk.CTkFrame(s, fg_color="transparent")
        row3.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        row3.grid_columnconfigure((0, 1), weight=1, uniform="r")
        c3 = Chart(row3, 5, 3.2, fixed=310)
        c3.grid(row=0, column=0, sticky="nsew", padx=(0, 5))

        def kunj(ax, k):
            ax.bar(range(len(h)), h["Kunjungan"] * k, color="#06B6D4")
            st_ = max(1, math.ceil(len(h) / 7))
            ax.set_xticks(range(0, len(h), st_))
            ax.set_xticklabels([t[8:] + "/" + t[5:7] for t in h["Tanggal"].iloc[::st_]], fontsize=8)
            ax.set_title("Kunjungan Pasien 14 Hari Terakhir", fontsize=10, color=TEXT, loc="left", fontweight="bold")
        c3.anim(kunj)
        box = card(row3, height=310)
        box.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        box.pack_propagate(False)
        ctk.CTkLabel(box, text="🩺 Antrean Pasien Hari Ini", font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 4))
        vs = V.sort_values("tgl").to_dict("records") if len(V) else []
        if not vs:
            ctk.CTkLabel(box, text="Belum ada pasien terdaftar hari ini.", text_color=MUTED, font=F(11)).pack(pady=30)
        cols = {"Menunggu": ("#FFF3D6", "#B7791F"), "Diperiksa": ("#DDF5FA", "#0E7490"), "Selesai": ("#DFF5E8", "#15803D"), "Batal": ("#FFE9E9", "#B91C1C")}
        for i, v in enumerate(vs[-6:][::-1]):
            fr = ctk.CTkFrame(box, fg_color="#F3F8FF" if i % 2 == 0 else "#FFFFFF", corner_radius=10)
            fr.pack(fill="x", padx=10, pady=2)
            ctk.CTkLabel(fr, text=v["antrian"], width=56, height=30, corner_radius=8, fg_color=PRI_L, text_color=PRI_D, font=F(11, True)).pack(side="left", padx=8, pady=6)
            tb = ctk.CTkFrame(fr, fg_color="transparent")
            tb.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(tb, text=v["pasien"] or "-", font=F(11, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(tb, text=f"{v['dokter'] or '-'} • {short(v['keluhan'] or '', 28)}", font=F(9), text_color=MUTED, anchor="w").pack(anchor="w")
            bg, fgc = cols.get(v["status"], cols["Menunggu"])
            ctk.CTkLabel(fr, text=v["status"], height=22, corner_radius=11, fg_color=bg, text_color=fgc, font=F(10, True)).pack(side="right", padx=10)
        row4 = ctk.CTkFrame(s, fg_color="transparent")
        row4.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        row4.grid_columnconfigure((0, 1), weight=1, uniform="w")
        for col, (title, data, bad_fn) in enumerate([(f"📦 Stok Menipis ({len(low)})", low, lambda p: (p["stok"] <= 0, "HABIS" if p["stok"] <= 0 else f"sisa {p['stok']} {p['satuan']}")),
                                                     (f"⏳ Segera Kedaluwarsa ({len(exp)})", exp, lambda p: (exp_status(p)[1] == "bad", exp_status(p)[0] or p["exp"]))]):
            lb = card(row4)
            lb.grid(row=0, column=col, sticky="nsew", padx=(0, 5) if col == 0 else (5, 0))
            ctk.CTkLabel(lb, text=title, font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 6))
            if not data:
                ctk.CTkLabel(lb, text="Semua dalam kondisi aman. 🎉", text_color=MUTED, font=F(11)).pack(anchor="w", padx=14, pady=(0, 12))
            for p in data[:7]:
                bad, txt = bad_fn(p)
                ch = ctk.CTkFrame(lb, fg_color="#FFE9E9" if bad else "#FFF5DC", corner_radius=10)
                ch.pack(fill="x", padx=10, pady=2)
                ctk.CTkLabel(ch, text=short(p["nama"], 30), font=F(11, True), text_color=TEXT, anchor="w").pack(side="left", padx=10, pady=7)
                ctk.CTkLabel(ch, text=txt, font=F(10, True), text_color="#B91C1C" if bad else "#B7791F").pack(side="right", padx=10)
            ctk.CTkFrame(lb, height=8, fg_color="transparent").pack()


# ------------------------------------------------------------------ DIALOG PENDUKUNG KASIR
class AturanDialog(Dialog):
    def __init__(s, master, item, on_ok):
        super().__init__(master, "Aturan Pakai", 460, 300)
        s.item, s.on_ok = item, on_ok
        s.v = tk.StringVar(value=item.get("aturan", ""))
        ctk.CTkLabel(s.body, text=short(item["nama"], 40), font=F(12, True), text_color=PRI_D).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18)
        s.r += 1
        s.add("Aturan Pakai", ctk.CTkComboBox(s.body, values=ATURAN, variable=s.v, height=34, fg_color="white", border_color=BORDER, button_color=PRI, button_hover_color=PRI_D,
                                              text_color=TEXT, dropdown_fg_color="white", dropdown_text_color=TEXT, font=F(12)))
        s.buttons(s.save, "✔ Terapkan")

    def save(s):
        s.item["aturan"] = s.v.get().strip()
        s.destroy()
        s.on_ok()


class PasienPicker(Dialog):
    def __init__(s, master, db, on_pick):
        super().__init__(master, "Pilih Pasien", 620, 560)
        s.db, s.on_pick = db, on_pick
        s.body.grid_rowconfigure(3, weight=1)
        s.v_q = tk.StringVar()
        e = entry(s.body, s.v_q, "🔍 Cari nama / No. RM / telepon…", 300)
        e.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(0, 6))
        s.v_q.trace_add("write", lambda *a: s.load())
        s.t = Table(s.body, height=10)
        s.t.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=14, pady=4)
        s.t.tv.bind("<Double-1>", lambda ev: s.pick())
        f = ctk.CTkFrame(s.body, fg_color="transparent")
        f.grid(row=4, column=0, columnspan=2, sticky="e", padx=18, pady=(8, 14))
        btn(f, "Pasien Umum (tanpa data)", lambda: s.pick(True), "ghost").pack(side="left", padx=6)
        btn(f, "Batal", s.destroy, "ghost").pack(side="left", padx=6)
        GBtn(f, "✔ Pilih", s.pick, h=34).pack(side="left")
        s.load()

    def load(s):
        q = s.v_q.get().strip().lower()
        s.rows = [p for p in s.db.all("SELECT * FROM patients ORDER BY nama") if not q or q in p["nama"].lower() or q in p["no_rm"].lower() or q in (p["telp"] or "")]
        s.t.load(["No RM", "Nama", "JK", "Umur", "Alergi"], [[p["no_rm"], p["nama"], p["jk"], umur(p["tgl_lahir"]), p["alergi"] or "-"] for p in s.rows],
                 {"No RM": 90, "Nama": 200, "JK": 40, "Umur": 60, "Alergi": 120}, iids=[p["id"] for p in s.rows], stretch="Nama", center=("JK",))

    def pick(s, umum=False):
        i = s.t.selected()
        if not umum and not i:
            return messagebox.showinfo("Pasien", "Pilih pasien terlebih dahulu.", parent=s)
        p = None if umum else next(x for x in s.rows if str(x["id"]) == i)
        s.destroy()
        s.on_pick(p)


class TebusResepDialog(Dialog):
    def __init__(s, master, db, on_pick):
        super().__init__(master, "Tebus Resep Dokter", 720, 520)
        s.db, s.on_pick = db, on_pick
        s.body.grid_rowconfigure(2, weight=1)
        s.rows = db.all("SELECT v.*, p.nama pasien, p.no_rm, d.nama dokter FROM visits v LEFT JOIN patients p ON p.id=v.patient_id LEFT JOIN doctors d ON d.id=v.doctor_id "
                        "WHERE v.status='Selesai' AND v.sale_id IS NULL ORDER BY v.tgl DESC")
        ctk.CTkLabel(s.body, text="Kunjungan yang sudah diperiksa dan belum dibayar / belum ditebus:", font=F(11), text_color=MUTED).grid(row=2, column=0, columnspan=2, sticky="nw", padx=18)
        s.body.grid_rowconfigure(3, weight=1)
        s.t = Table(s.body, height=10)
        s.t.grid(row=3, column=0, columnspan=2, sticky="nsew", padx=14, pady=6)
        s.t.load(["Antrian", "Tanggal", "Pasien", "Dokter", "Diagnosa", "Obat"], [[r["antrian"], tgl_fmt(r["tgl"]), r["pasien"], r["dokter"], r["diagnosa"], len(json.loads(r["resep"] or "[]"))] for r in s.rows],
                 {"Antrian": 70, "Tanggal": 110, "Pasien": 130, "Dokter": 150, "Diagnosa": 130, "Obat": 50}, iids=[r["id"] for r in s.rows], stretch="Pasien", center=("Obat",))
        s.t.tv.bind("<Double-1>", lambda ev: s.pick())
        f = ctk.CTkFrame(s.body, fg_color="transparent")
        f.grid(row=4, column=0, columnspan=2, sticky="e", padx=18, pady=(6, 14))
        btn(f, "Batal", s.destroy, "ghost").pack(side="left", padx=6)
        GBtn(f, "📋 Muat ke Kasir", s.pick, h=34).pack(side="left")

    def pick(s):
        i = s.t.selected()
        if not i:
            return messagebox.showinfo("Resep", "Pilih kunjungan terlebih dahulu.", parent=s)
        v = next(r for r in s.rows if str(r["id"]) == i)
        s.destroy()
        s.on_pick(v)


# ------------------------------------------------------------------ KASIR APOTEK
class KasirPage(Page):
    def build(s):
        s.cart, s.ctx = s.app.cart, s.app.ctx
        s.grid_columnconfigure(0, weight=3, uniform="k")
        s.grid_columnconfigure(1, weight=2, uniform="k")
        s.grid_rowconfigure(0, weight=1)
        s.pajak_pct = float(s.db.settings().get("pajak") or 0)
        s.prods = s.db.products()
        s.pmap = {p["id"]: p for p in s.prods}
        L = ctk.CTkFrame(s, fg_color="transparent")
        L.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        L.grid_columnconfigure(0, weight=1)
        L.grid_rowconfigure(1, weight=1)
        bar = card(L)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.v_q, s.v_kat = tk.StringVar(), tk.StringVar(value="Semua Kategori")
        s.ent_q = entry(bar, s.v_q, "🔍 Cari obat / layanan / kode, atau scan barcode lalu Enter…", 300)
        s.ent_q.pack(side="left", padx=12, pady=10, fill="x", expand=True)
        option(bar, ["Semua Kategori"] + sorted({p["kategori"] for p in s.prods}), s.v_kat, lambda _: s.filt(), 200).pack(side="left", padx=(0, 12))
        s.v_q.trace_add("write", lambda *a: s.filt())
        s.ent_q.bind("<Return>", s.enter_search)
        s.tb = Table(L, height=14)
        s.tb.grid(row=1, column=0, sticky="nsew")
        s.tb.tv.bind("<Double-1>", lambda e: s.add_sel())
        s.tb.tv.bind("<Return>", lambda e: s.add_sel())
        hint = ctk.CTkFrame(L, fg_color="transparent")
        hint.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ctk.CTkLabel(hint, text="💡 Klik 2x untuk menambah  •  🔴 obat keras  •  kuning = menipis / hampir ED, merah = habis / kedaluwarsa", font=F(10), text_color=MUTED).pack(side="left")
        btn(hint, "＋ Tambah", s.add_sel, h=28, size=10).pack(side="right")
        R = card(s)
        R.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        R.grid_columnconfigure(0, weight=1)
        R.grid_rowconfigure(2, weight=1)
        hd = ctk.CTkFrame(R, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 2))
        ctk.CTkLabel(hd, text="🛒 Keranjang", font=F(14, True), text_color=TEXT).pack(side="left")
        btn(hd, "Kosongkan", s.clear_cart, "danger", h=26, size=10).pack(side="right")
        btn(hd, "🗑", s.del_item, "ghost", width=34, h=26).pack(side="right", padx=3)
        btn(hd, "＋", lambda: s.chg(1), "sky", width=34, h=26).pack(side="right", padx=2)
        btn(hd, "－", lambda: s.chg(-1), "sky", width=34, h=26).pack(side="right", padx=2)
        btn(hd, "📝 Aturan", s.aturan, "sky", h=26, size=10).pack(side="right", padx=2)
        pr = ctk.CTkFrame(R, fg_color="#F3F8FF", corner_radius=10)
        pr.grid(row=1, column=0, sticky="ew", padx=10, pady=(2, 6))
        s.l_pat = ctk.CTkLabel(pr, text="", font=F(11, True), text_color=PRI_D, anchor="w", justify="left")
        s.l_pat.pack(side="left", padx=10, pady=6, fill="x", expand=True)
        btn(pr, "📋 Tebus Resep", s.tebus, "sky", h=28, size=10).pack(side="right", padx=(0, 8))
        btn(pr, "👤 Pasien", s.pick_pat, "ghost", h=28, size=10).pack(side="right", padx=4)
        s.ct = Table(R, height=6)
        s.ct.grid(row=2, column=0, sticky="nsew", padx=10, pady=(0, 6))
        s.ct.tv.bind("<Double-1>", lambda e: s.aturan())
        sm = ctk.CTkFrame(R, fg_color="#F3F8FF", corner_radius=10)
        sm.grid(row=3, column=0, sticky="ew", padx=10, pady=(0, 6))
        sm.grid_columnconfigure(1, weight=1)
        s.l_sub = s._lbl(sm, "Subtotal", 0)
        s.l_dl = ctk.CTkLabel(sm, text="Diskon", font=F(11), text_color=MUTED)
        s.l_dl.grid(row=1, column=0, sticky="w", padx=12, pady=2)
        dr = ctk.CTkFrame(sm, fg_color="transparent")
        dr.grid(row=1, column=1, sticky="e", padx=10)
        s.v_disk, s.v_dt = tk.StringVar(), tk.StringVar(value="Rp")
        entry(dr, s.v_disk, "0", 90, 28).pack(side="left", padx=4)
        s.v_disk.trace_add("write", lambda *a: s.recalc())
        ctk.CTkSegmentedButton(dr, values=["Rp", "%"], variable=s.v_dt, command=lambda _: s.recalc(), height=26, width=80, fg_color="#E3EEFF", selected_color=PRI, selected_hover_color=PRI_D,
                               unselected_color="#E3EEFF", unselected_hover_color="#CFE1FF", text_color=TEXT, font=F(11, True)).pack(side="left")
        s.l_pjk = s._lbl(sm, f"Pajak ({s.pajak_pct:g}%)", 2)
        tr = ctk.CTkFrame(sm, fg_color=PRI, corner_radius=10)
        tr.grid(row=3, column=0, columnspan=2, sticky="ew", padx=8, pady=(4, 8))
        ctk.CTkLabel(tr, text="TOTAL", font=F(12, True), text_color="#CFE1FF").pack(side="left", padx=12, pady=8)
        s.l_tot = ctk.CTkLabel(tr, text=rp(0), font=F(22, True), text_color="white")
        s.l_tot.pack(side="right", padx=12)
        br = ctk.CTkFrame(R, fg_color="transparent")
        br.grid(row=4, column=0, sticky="ew", padx=10)
        br.grid_columnconfigure(2, weight=1)
        s.v_met = tk.StringVar(value="Tunai")
        option(br, ["Tunai", "QRIS", "Transfer", "Debit", "BPJS/Asuransi"], s.v_met, lambda _: s.met_changed(), 120, 36).grid(row=0, column=0, padx=(0, 6))
        s.v_pay = tk.StringVar()
        s.e_pay = money_entry(br, s.v_pay, 100, 36)
        s.e_pay.grid(row=0, column=1, columnspan=2, sticky="ew")
        s.e_pay.bind("<Return>", lambda e: s.checkout())
        s.v_pay.trace_add("write", lambda *a: s.upd_change())
        s.l_chg = ctk.CTkLabel(R, text="Kembali: Rp 0", font=F(12, True), text_color=EMER)
        s.l_chg.grid(row=5, column=0, sticky="e", padx=14, pady=(2, 0))
        s.qk = ctk.CTkFrame(R, fg_color="transparent")
        s.qk.grid(row=6, column=0, sticky="ew", padx=10, pady=(2, 2))
        s.qbtn = []
        for i in range(4):
            b = ctk.CTkButton(s.qk, text="", height=26, corner_radius=8, fg_color="#EAF1FC", hover_color="#D6E4FA", text_color=PRI_D, font=F(10, True))
            b.grid(row=0, column=i, sticky="ew", padx=2)
            s.qk.grid_columnconfigure(i, weight=1, uniform="q")
            s.qbtn.append(b)
        GBtn(R, "🧾  Proses & Cetak Resi", s.checkout, h=46, size=13, w=330).grid(row=7, column=0, pady=(6, 12))
        s.filt()
        s.show_pat()
        s.refresh_cart()

    def _lbl(s, parent, text, r):
        ctk.CTkLabel(parent, text=text, font=F(11), text_color=MUTED).grid(row=r, column=0, sticky="w", padx=12, pady=2)
        v = ctk.CTkLabel(parent, text=rp(0), font=F(12, True), text_color=TEXT)
        v.grid(row=r, column=1, sticky="e", padx=12)
        return v

    # ---- pasien & resep
    def show_pat(s):
        p = s.ctx.get("pat")
        t = "👤 Pasien Umum (tanpa data)" if not p else f"👤 {p['nama']}  •  {p['no_rm']}" + (f"\n⚠ Alergi: {p['alergi']}" if p["alergi"] else "")
        if s.ctx.get("resep"):
            t += f"\n📋 {s.ctx['resep']} • {s.ctx.get('dokter', '')}"
        s.l_pat.configure(text=t, text_color=CORAL if p and p["alergi"] else PRI_D)

    def pick_pat(s):
        def ok(p):
            s.ctx["pat"] = p
            s.show_pat()
            if p and p["alergi"]:
                s.check_allergy(show_ok=False)
        PasienPicker(s.app, s.db, ok)

    def tebus(s):
        def ok(v):
            pat = s.db.one("SELECT * FROM patients WHERE id=?", (v["patient_id"],))
            s.cart.clear()
            miss = []
            for r in json.loads(v["resep"] or "[]"):
                p = s.pmap.get(r["pid"])
                if not p:
                    miss.append(r["nama"])
                    continue
                q = min(r["qty"], max(p["stok"], 0))
                if q < r["qty"]:
                    miss.append(f"{p['nama']} (stok {p['stok']}, diminta {r['qty']})")
                if q > 0:
                    s.cart.append(dict(id=p["id"], uid=str(p["id"]), kode=p["kode"], nama=p["nama"], kategori=p["kategori"], golongan=p["golongan"], harga=p["harga_jual"], qty=q,
                                       hpp=p["harga_beli"], aturan=r.get("aturan", "")))
            if v["biaya_jasa"]:
                s.cart.append(dict(id=None, uid=f"J{v['id']}", kode="JSA-KON", nama=f"Jasa Konsultasi - {v['dokter']}", kategori="Layanan Klinik", golongan="Jasa", harga=v["biaya_jasa"], qty=1, hpp=0, aturan=""))
            if v["biaya_tindakan"]:
                s.cart.append(dict(id=None, uid=f"T{v['id']}", kode="JSA-TND", nama=f"Jasa Tindakan - {v['tindakan'] or 'Tindakan'}", kategori="Layanan Klinik", golongan="Jasa", harga=v["biaya_tindakan"], qty=1, hpp=0, aturan=""))
            s.ctx.update(pat=pat, visit=v["id"], dokter=v["dokter"] or "", resep=f"RSP-{v['id']:05d}")
            s.show_pat()
            s.refresh_cart()
            if miss:
                messagebox.showwarning("Resep", "Sebagian obat tidak dapat dimuat penuh:\n- " + "\n- ".join(miss))
            s.check_allergy(show_ok=False)
        TebusResepDialog(s.app, s.db, ok)

    def check_allergy(s, show_ok=True):
        p = s.ctx.get("pat")
        if not p or not p["alergi"]:
            return True
        keys = [k.strip().lower() for k in re.split(r"[,;/]", p["alergi"]) if len(k.strip()) >= 3]
        hit = [c["nama"] for c in s.cart if any(k in c["nama"].lower() for k in keys)]
        if hit:
            return messagebox.askyesno("⚠ Peringatan Alergi", f"{p['nama']} tercatat alergi: {p['alergi']}\n\nItem yang mungkin terkait:\n- " + "\n- ".join(hit) + "\n\nTetap lanjutkan?")
        return True

    # ---- katalog
    def filt(self):
        q, k = self.v_q.get().strip().lower(), self.v_kat.get()
        self.view = [p for p in self.prods if (k == "Semua Kategori" or p["kategori"] == k) and (not q or q in p["nama"].lower() or q in p["kode"].lower())]
        rows, tags = [], []
        for p in self.view:
            lab, et = exp_status(p)
            jasa = p["golongan"] == "Jasa"
            rows.append([p["kode"], p["nama"], GOL_BADGE.get(p["golongan"], "") + " " + p["golongan"].split(" ")[0], rp0(p["harga_jual"]), "-" if jasa else f"{p['stok']} {p['satuan']}", p["exp"][2:] if p["exp"] else "-"])
            tags.append("bad" if (not jasa and p["stok"] <= 0) or et == "bad" else ("warn" if (not jasa and p["stok"] <= p["stok_min"]) or et == "warn" else None))
        self.tb.load(["Kode", "Nama Produk", "Golongan", "Harga", "Stok", "ED"], rows, {"Kode": 80, "Nama Produk": 200, "Golongan": 90, "Harga": 80, "Stok": 80, "ED": 90}, tags, [p["id"] for p in self.view], stretch="Nama Produk")

    def enter_search(self, _=None):
        q = self.v_q.get().strip().lower()
        ex = [p for p in self.prods if p["kode"].lower() == q]
        pick = ex[0] if ex else (self.view[0] if len(self.view) == 1 else None)
        if pick:
            self.add(pick["id"])
            self.v_q.set("")
        elif self.view:
            self.tb.tv.focus_set()
            self.tb.tv.selection_set(str(self.view[0]["id"]))

    def add_sel(self):
        i = self.tb.selected()
        if i:
            self.add(int(i))

    def add(self, pid, qty=1):
        p = self.pmap[pid]
        jasa = p["golongan"] == "Jasa"
        it = next((c for c in self.cart if c["uid"] == str(pid)), None)
        have = it["qty"] if it else 0
        if not jasa:
            if exp_status(p)[1] == "bad":
                return messagebox.showwarning("Kedaluwarsa", f"'{p['nama']}' sudah kedaluwarsa (ED {p['exp']}) dan tidak boleh dijual.")
            if p["stok"] <= 0:
                return messagebox.showwarning("Stok Habis", f"'{p['nama']}' sedang habis.")
            if have + qty > p["stok"]:
                return messagebox.showwarning("Stok Tidak Cukup", f"Stok '{p['nama']}' hanya {p['stok']} {p['satuan']}.")
        if it:
            it["qty"] += qty
        else:
            self.cart.append(dict(id=pid, uid=str(pid), kode=p["kode"], nama=p["nama"], kategori=p["kategori"], golongan=p["golongan"], harga=p["harga_jual"], qty=qty, hpp=p["harga_beli"], aturan=""))
        self.refresh_cart(str(pid))
        if not jasa and p["golongan"] != "Alkes/Umum" and not it:
            self.aturan()

    # ---- keranjang
    def sel_item(self):
        i = self.ct.selected()
        return next((c for c in self.cart if c["uid"] == i), None) if i else None

    def maxq(self, it):
        return 10 ** 6 if it["golongan"] == "Jasa" or it["id"] is None else self.pmap.get(it["id"], {"stok": 0})["stok"]

    def chg(self, d):
        it = self.sel_item()
        if not it:
            return
        if it["qty"] + d < 1:
            return self.del_item()
        if it["qty"] + d > self.maxq(it):
            return messagebox.showwarning("Stok Tidak Cukup", f"Stok hanya {self.maxq(it)}.")
        it["qty"] += d
        self.refresh_cart(it["uid"])

    def aturan(self):
        it = self.sel_item() or (self.cart[-1] if self.cart else None)
        if it and it["golongan"] != "Jasa":
            AturanDialog(self.app, it, lambda: self.refresh_cart(it["uid"]))

    def del_item(self):
        it = self.sel_item()
        if it:
            self.cart.remove(it)
            self.refresh_cart()

    def clear_cart(self):
        if (self.cart or self.ctx.get("pat")) and messagebox.askyesno("Kosongkan", "Reset keranjang dan data pasien?"):
            self.cart.clear()
            self.ctx.clear()
            self.show_pat()
            self.refresh_cart()

    def refresh_cart(self, keep=None):
        self.ct.load(["Item", "Qty", "Harga", "Subtotal"], [[c["nama"], c["qty"], rp0(c["harga"]), rp0(c["harga"] * c["qty"])] for c in self.cart],
                     {"Item": 130, "Qty": 36, "Harga": 78, "Subtotal": 88}, iids=[c["uid"] for c in self.cart], stretch="Item", center=("Qty",))
        for c in self.cart:       # tampilkan aturan dalam satu baris agar rapi
            self.ct.tv.set(c["uid"], "Item", c["nama"] + (f"  ({c['aturan']})" if c.get("aturan") else ""))
        if keep and self.ct.tv.exists(keep):
            self.ct.tv.selection_set(keep)
        self.recalc()

    def totals(self):
        sub = sum(c["harga"] * c["qty"] for c in self.cart)
        dv = parse_money(self.v_disk.get())
        dsc = round(sub * min(dv, 100) / 100) if self.v_dt.get() == "%" else min(dv, sub)
        pj = round((sub - dsc) * self.pajak_pct / 100)
        return sub, dsc, pj, sub - dsc + pj

    def recalc(self):
        sub, dsc, pj, tot = self.totals()
        self.l_sub.configure(text=rp(sub))
        self.l_dl.configure(text=f"Diskon  (-{rp0(dsc)})" if dsc else "Diskon", text_color=CORAL if dsc else MUTED)
        self.l_pjk.configure(text=rp(pj))
        self.l_tot.configure(text=rp(tot))
        if self.v_met.get() != "Tunai":
            self.v_pay.set(rp0(tot) if tot else "")
        sug = [tot]
        for step in (5000, 10000, 50000, 100000):
            v = math.ceil(tot / step) * step if tot else 0
            if v and v not in sug:
                sug.append(v)
        for i, b in enumerate(self.qbtn):
            if i < len(sug) and tot:
                b.configure(text="Uang Pas" if i == 0 else rp0(sug[i]), command=lambda v=sug[i]: self.v_pay.set(rp0(v)), state="normal")
            else:
                b.configure(text="", state="disabled")
        self.upd_change()

    def upd_change(self):
        d = parse_money(self.v_pay.get()) - self.totals()[3]
        self.l_chg.configure(text=f"Kembali: {rp(d)}" if d >= 0 else f"Kurang: {rp(-d)}", text_color=EMER if d >= 0 else CORAL)

    def met_changed(self):
        if self.v_met.get() == "Tunai":
            self.e_pay.configure(state="normal")
            self.v_pay.set("")
        else:
            self.e_pay.configure(state="disabled")
        self.recalc()

    def checkout(self):
        if not self.cart:
            return messagebox.showinfo("Keranjang Kosong", "Tambahkan obat atau layanan ke keranjang terlebih dahulu.")
        sub, dsc, pj, tot = self.totals()
        bayar = parse_money(self.v_pay.get())
        if bayar < tot:
            return messagebox.showwarning("Pembayaran Kurang", f"Uang bayar kurang {rp(tot - bayar)}.")
        keras = [c["nama"] for c in self.cart if c["golongan"] == "Keras (Resep)"]
        if keras and not self.ctx.get("resep") and not messagebox.askyesno("Obat Keras", "Keranjang berisi obat keras (wajib resep dokter):\n- " + "\n- ".join(keras[:6]) + "\n\nPastikan resep dokter sudah diperiksa. Lanjutkan?"):
            return
        if not self.check_allergy():
            return
        p = self.ctx.get("pat")
        try:
            sid = self.db.create_sale(self.cart, self.app.user["nama"], p["id"] if p else None, p["nama"] if p else "Umum", dsc, pj, bayar, self.v_met.get(),
                                      visit_id=self.ctx.get("visit"), dokter=self.ctx.get("dokter", ""), no_resep=self.ctx.get("resep", ""))
        except ValueError as e:
            return messagebox.showwarning("Transaksi Gagal", str(e))
        self.cart.clear()
        self.ctx.clear()
        self.v_disk.set("")
        self.v_pay.set("")
        self.v_met.set("Tunai")
        self.e_pay.configure(state="normal")
        self.prods = self.db.products()
        self.pmap = {x["id"]: x for x in self.prods}
        self.filt()
        self.show_pat()
        self.refresh_cart()
        ReceiptWindow(self.app, sid)


# ------------------------------------------------------------------ RESI
class ReceiptWindow(ctk.CTkToplevel):
    def __init__(s, app, sid):
        super().__init__(app)
        s.app, s.db = app, app.db
        s.sale, s.items = get_sale(s.db, sid)
        for i in s.items:
            i["_p"] = s.db.one("SELECT exp FROM products WHERE id=?", (i["product_id"],)) if i["product_id"] else {}
        s.st = s.db.settings()
        s.title(f"Resi {s.sale['no_resi']}")
        s.configure(fg_color=BG)
        s.geometry(f"520x760+{max(0, app.winfo_rootx() + (app.winfo_width() - 520) // 2)}+{max(0, app.winfo_rooty() + 10)}")
        s.transient(app)
        s.after(150, lambda: (s.lift(), s.focus_force()))
        hd = ctk.CTkFrame(s, fg_color="transparent")
        hd.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(hd, text="✅ Transaksi Berhasil" if s.sale["status"] == "Selesai" else "Resi (Dibatalkan)", font=F(16, True), text_color=TEXT).pack(side="left")
        s.v_k = tk.StringVar(value=s.st["kertas"])
        option(hd, list(RECEIPT_W), s.v_k, lambda _: s.render(), 100, 30).pack(side="right")
        ctk.CTkLabel(hd, text="Kertas:", font=F(11), text_color=MUTED).pack(side="right", padx=6)
        paper = ctk.CTkFrame(s, fg_color="#D3E2F8", corner_radius=12)
        paper.pack(fill="both", expand=True, padx=16, pady=6)
        s.txt = tk.Text(paper, font=("Courier New", 10), bg="white", fg="#111", relief="flat", bd=0, padx=14, pady=14, wrap="none", cursor="arrow")
        sb = ctk.CTkScrollbar(paper, command=s.txt.yview, width=11, fg_color="#D3E2F8", button_color="#9CBBEA", button_hover_color=PRI)
        s.txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y", pady=8, padx=2)
        s.txt.pack(fill="both", expand=True, padx=10, pady=10)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(6, 14))
        GBtn(bar, "🖨 Cetak Resi", s.print, h=40, size=12).pack(side="left")
        btn(bar, "🏷 Etiket Obat", s.etiket, "sky", h=40).pack(side="left", padx=6)
        btn(bar, "📄 PDF", s.pdf, "sky", h=40).pack(side="left")
        btn(bar, "📋", s.copy, "ghost", width=44, h=40).pack(side="left", padx=6)
        btn(bar, "Tutup", s.destroy, "ghost", h=40).pack(side="right")
        s.render()

    def cfg(s):
        st = dict(s.st)
        st["kertas"] = s.v_k.get()
        return st

    def render(s):
        w = RECEIPT_W[s.v_k.get()][1]
        s.txt.configure(state="normal", width=w + 2)
        s.txt.delete("1.0", "end")
        s.txt.insert("1.0", receipt_text(s.sale, s.items, s.cfg(), w))
        s.txt.configure(state="disabled")

    def print(s):
        open_html(f"resi_{s.sale['no_resi']}.html", receipt_html(s.sale, s.items, s.cfg(), True))

    def etiket(s):
        if not any(i["golongan"] != "Jasa" for i in s.items):
            return messagebox.showinfo("Etiket", "Tidak ada obat pada transaksi ini.", parent=s)
        open_html(f"etiket_{s.sale['no_resi']}.html", etiket_html(s.sale, s.items, s.cfg(), True))

    def pdf(s):
        p = filedialog.asksaveasfilename(parent=s, defaultextension=".pdf", initialfile=f"Resi_{s.sale['no_resi']}.pdf", filetypes=[("PDF", "*.pdf")])
        if p:
            try:
                receipt_pdf(p, s.sale, s.items, s.cfg())
                messagebox.showinfo("Resi", f"Resi PDF tersimpan:\n{p}", parent=s)
            except Exception as e:
                messagebox.showerror("Resi", f"Gagal menyimpan PDF: {e}", parent=s)

    def copy(s):
        s.clipboard_clear()
        s.clipboard_append(s.txt.get("1.0", "end"))
        messagebox.showinfo("Resi", "Teks resi disalin ke clipboard.", parent=s)


# ------------------------------------------------------------------ OBAT & LAYANAN
def valid_date(t):
    try:
        dt.date.fromisoformat(t)
        return True
    except ValueError:
        return False


def combo(master, values, var):
    return ctk.CTkComboBox(master, values=values, variable=var, height=34, fg_color="white", border_color=BORDER, button_color=PRI, button_hover_color=PRI_D,
                           text_color=TEXT, dropdown_fg_color="white", dropdown_text_color=TEXT, font=F(12))


class ObatForm(Dialog):
    def __init__(s, master, db, data, on_save):
        super().__init__(master, "Edit Obat / Layanan" if data else "Tambah Obat / Layanan", 480, 700)
        s.db, s.data, s.on_save = db, data, on_save
        d = data or {}
        s.v = {k: tk.StringVar(value=str(d.get(k, df))) for k, df in [("kode", ""), ("nama", ""), ("kategori", CATEGORIES[0]), ("golongan", "Bebas"), ("satuan", "strip"), ("harga_beli", ""),
                                                                      ("harga_jual", ""), ("stok", "0"), ("stok_min", db.settings()["stok_min"]), ("batch", ""), ("exp", "")]}
        for k in ("harga_beli", "harga_jual"):
            if d:
                s.v[k].set(rp0(d[k]))
        s.add("Kode", entry(s.body, s.v["kode"], "otomatis jika kosong"))
        s.add("Nama *", entry(s.body, s.v["nama"], "mis. Paracetamol 500mg"))
        s.add("Kategori *", combo(s.body, sorted(set(CATEGORIES) | {p["kategori"] for p in db.products()}), s.v["kategori"]))
        s.add("Golongan", option(s.body, GOLONGAN, s.v["golongan"], None, 200))
        s.add("Satuan", option(s.body, UNITS, s.v["satuan"], None, 200))
        s.add("Harga Beli *", money_entry(s.body, s.v["harga_beli"], 200))
        s.add("Harga Jual *", money_entry(s.body, s.v["harga_jual"], 200))
        s.add("Stok", entry(s.body, s.v["stok"], "0"))
        s.add("Stok Minimum", entry(s.body, s.v["stok_min"], "10"))
        s.add("No. Batch", entry(s.body, s.v["batch"], "mis. B2031"))
        s.add("Kedaluwarsa (ED)", entry(s.body, s.v["exp"], "YYYY-MM-DD, mis. 2028-05-31"))
        ctk.CTkLabel(s.body, text="Golongan 'Jasa' = layanan klinik (tanpa stok & tanpa ED).", font=F(10), text_color=MUTED).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18)
        s.r += 1
        s.buttons(s.save)

    def save(s):
        try:
            d = {k: v.get().strip() for k, v in s.v.items()}
            if not d["nama"] or not d["kategori"]:
                raise ValueError("Nama dan kategori wajib diisi.")
            d["harga_beli"], d["harga_jual"] = parse_money(d["harga_beli"]), parse_money(d["harga_jual"])
            if d["harga_jual"] <= 0:
                raise ValueError("Harga jual harus lebih dari 0.")
            if d["golongan"] != "Jasa":
                if not (d["stok"].isdigit() and d["stok_min"].isdigit()):
                    raise ValueError("Stok dan stok minimum harus berupa angka (≥ 0).")
                if d["exp"] and not valid_date(d["exp"]):
                    raise ValueError("Format ED harus YYYY-MM-DD, mis. 2028-05-31.")
            else:
                d["stok"] = d["stok_min"] = "0"
            s.db.upsert_product(d, s.data["id"] if s.data else None)
        except ValueError as e:
            return messagebox.showwarning("Validasi", str(e), parent=s)
        s.destroy()
        s.on_save()


class RestokForm(Dialog):
    JENIS = ["Restok", "Rusak", "Kedaluwarsa (Musnahkan)", "Koreksi"]

    def __init__(s, master, db, user, on_save, pid=None):
        super().__init__(master, "Restok / Koreksi Stok", 500, 640)
        s.db, s.user, s.on_save = db, user, on_save
        s.names = {f"{p['kode']} - {p['nama']}": p for p in db.products() if p["golongan"] != "Jasa"}
        sel = next((k for k, p in s.names.items() if p["id"] == pid), list(s.names)[0] if s.names else "")
        s.v_p, s.v_j, s.v_q, s.v_h, s.v_b, s.v_e, s.v_k, s.v_s = (tk.StringVar(value=sel), tk.StringVar(value="Restok"), tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar(), tk.StringVar(value="-"))
        s.add("Produk", option(s.body, list(s.names) or ["-"], s.v_p, lambda _: s.fill(), 300))
        s.add("Jenis", option(s.body, s.JENIS, s.v_j, lambda _: s.fill(), 300))
        s.l_cur = ctk.CTkLabel(s.body, text="", font=F(11, True), text_color=PRI_D)
        s.add("Stok Saat Ini", s.l_cur)
        s.l_q = ctk.CTkLabel(s.body, text="Jumlah", font=F(11, True), text_color=MUTED)
        s.l_q.grid(row=s.r, column=0, sticky="w", padx=(18, 8), pady=5)
        entry(s.body, s.v_q, "0").grid(row=s.r, column=1, sticky="ew", padx=(0, 18), pady=5)
        s.r += 1
        s.add("Harga Beli Baru", money_entry(s.body, s.v_h, 200))
        s.add("No. Batch Baru", entry(s.body, s.v_b, "opsional"))
        s.add("ED Batch Baru", entry(s.body, s.v_e, "YYYY-MM-DD (opsional)"))
        s.add("Supplier", option(s.body, ["-"] + [x["nama"] for x in db.all("SELECT nama FROM suppliers ORDER BY nama")], s.v_s, None, 300))
        s.add("Keterangan", entry(s.body, s.v_k, "no. faktur / alasan"))
        s.buttons(s.save)
        s.fill()

    def fill(s):
        p = s.names.get(s.v_p.get())
        if p:
            s.l_cur.configure(text=f"{p['stok']} {p['satuan']}   •   batch {p['batch'] or '-'}   •   ED {p['exp'] or '-'}")
            if s.v_j.get() == "Restok" and not s.v_h.get():
                s.v_h.set(rp0(p["harga_beli"]))
        s.l_q.configure(text={"Restok": "Jumlah Masuk", "Rusak": "Jumlah Rusak", "Kedaluwarsa (Musnahkan)": "Jumlah Dimusnahkan", "Koreksi": "Stok Sebenarnya"}[s.v_j.get()])

    def save(s):
        p = s.names.get(s.v_p.get())
        if not p or not s.v_q.get().strip().isdigit():
            return messagebox.showwarning("Validasi", "Pilih produk dan isi jumlah berupa angka.", parent=s)
        if s.v_e.get().strip() and not valid_date(s.v_e.get().strip()):
            return messagebox.showwarning("Validasi", "Format ED harus YYYY-MM-DD.", parent=s)
        rs = s.v_j.get() == "Restok"
        try:
            s.db.stock_adjust(p["id"], s.v_j.get(), int(s.v_q.get()), s.v_k.get().strip(), s.user["nama"], parse_money(s.v_h.get()) if rs else None,
                              s.v_b.get().strip() if rs else None, s.v_e.get().strip() if rs else None, None if s.v_s.get() == "-" else s.v_s.get())
        except ValueError as e:
            return messagebox.showwarning("Validasi", str(e), parent=s)
        s.destroy()
        s.on_save()


class ObatPage(Page):
    COLS = ["Kode", "Nama", "Kategori", "Golongan", "Sat.", "H. Beli", "H. Jual", "Margin", "Stok", "Min", "Batch", "ED"]
    TPL = ["Kode", "Nama", "Kategori", "Golongan", "Satuan", "Harga Beli", "Harga Jual", "Stok", "Stok Min", "Batch", "ED"]

    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        tb = card(s)
        tb.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.v_q, s.v_kat, s.v_gol = tk.StringVar(), tk.StringVar(value="Semua Kategori"), tk.StringVar(value="Semua Golongan")
        entry(tb, s.v_q, "🔍 Cari obat / kode…", 190).pack(side="left", padx=(12, 6), pady=10)
        s.v_q.trace_add("write", lambda *a: s.load())
        s.opt = option(tb, ["Semua Kategori"], s.v_kat, lambda _: s.load(), 170)
        s.opt.pack(side="left", padx=3)
        option(tb, ["Semua Golongan"] + GOLONGAN, s.v_gol, lambda _: s.load(), 150).pack(side="left", padx=3)
        for t, c, k in [("＋ Tambah", s.add, "primary"), ("✎ Edit", s.edit, "sky"), ("📦 Restok", s.restok, "sky"), ("🗑 Hapus", s.delete, "danger"), ("📥 Import", s.imp, "ghost"),
                        ("📄 Template", s.tpl, "ghost"), ("⬇ Export", s.exp, "ghost")][::-1]:
            (GBtn(tb, t, c, h=32, size=10) if k == "primary" else btn(tb, t, c, k, h=32, size=10)).pack(side="right", padx=3, pady=10)
        s.t = Table(s)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.edit())
        s.info = ctk.CTkLabel(s, text="", font=F(10), text_color=MUTED)
        s.info.grid(row=2, column=0, sticky="w", pady=(6, 0))
        s.load()

    def load(s):
        s.prods = s.db.products()
        s.opt.configure(values=["Semua Kategori"] + sorted({p["kategori"] for p in s.prods}))
        q, k, g = s.v_q.get().strip().lower(), s.v_kat.get(), s.v_gol.get()
        v = [p for p in s.prods if (k == "Semua Kategori" or p["kategori"] == k) and (g == "Semua Golongan" or p["golongan"] == g) and (not q or q in p["nama"].lower() or q in p["kode"].lower())]
        rows, tags = [], []
        for p in v:
            jasa = p["golongan"] == "Jasa"
            rows.append([p["kode"], p["nama"], p["kategori"], p["golongan"], p["satuan"], rp0(p["harga_beli"]), rp0(p["harga_jual"]), f"{(p['harga_jual'] - p['harga_beli']) / p['harga_jual'] * 100:.0f}%",
                         "-" if jasa else p["stok"], "-" if jasa else p["stok_min"], p["batch"] or "-", p["exp"] or "-"])
            tags.append("bad" if (not jasa and p["stok"] <= 0) or exp_status(p)[1] == "bad" else ("warn" if (not jasa and p["stok"] <= p["stok_min"]) or exp_status(p)[1] == "warn" else None))
        s.t.load(s.COLS, rows, {"Kode": 80, "Nama": 210, "Kategori": 150, "Golongan": 110, "Sat.": 55, "H. Beli": 80, "H. Jual": 80, "Margin": 60, "Stok": 55, "Min": 45, "Batch": 70, "ED": 90}, tags, [p["id"] for p in v], stretch="Nama")
        val = sum(p["stok"] * p["harga_beli"] for p in s.prods if p["golongan"] != "Jasa")
        s.info.configure(text=f"{len(v)} dari {len(s.prods)} item  •  nilai persediaan (HPP): {rp(val)}  •  kuning = stok menipis / ED ≤ 90 hari, merah = habis / kedaluwarsa")

    def cur(s):
        i = s.t.selected()
        return next((p for p in s.prods if str(p["id"]) == i), None) if i else None

    def add(s):
        ObatForm(s.app, s.db, None, s.load)

    def edit(s):
        p = s.cur()
        ObatForm(s.app, s.db, p, s.load) if p else messagebox.showinfo("Obat", "Pilih item terlebih dahulu.")

    def restok(s):
        p = s.cur()
        RestokForm(s.app, s.db, s.app.user, s.load, p["id"] if p and p["golongan"] != "Jasa" else None)

    def delete(s):
        p = s.cur()
        if p and messagebox.askyesno("Hapus", f"Hapus '{p['nama']}'?\n(Riwayat transaksi lama tetap tersimpan.)"):
            s.db.q("UPDATE products SET aktif=0 WHERE id=?", (p["id"],))
            s.load()

    def df(s):
        return pd.DataFrame([[p["kode"], p["nama"], p["kategori"], p["golongan"], p["satuan"], p["harga_beli"], p["harga_jual"], p["stok"], p["stok_min"], p["batch"], p["exp"]] for p in s.prods], columns=s.TPL)

    def exp(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="data_obat.xlsx", filetypes=[("Excel", "*.xlsx")])
        if p:
            s.df().to_excel(p, index=False)
            messagebox.showinfo("Export", f"Data obat tersimpan:\n{p}")

    def tpl(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="template_obat.xlsx", filetypes=[("Excel", "*.xlsx")])
        if p:
            pd.DataFrame([["", "Paracetamol 500mg", "Analgesik & Antipiretik", "Bebas", "strip", 3000, 5500, 100, 20, "B1001", "2028-05-31"]], columns=s.TPL).to_excel(p, index=False)
            messagebox.showinfo("Template", f"Template tersimpan:\n{p}")

    def imp(s):
        p = filedialog.askopenfilename(filetypes=[("Excel/CSV", "*.xlsx *.xls *.csv")])
        if not p:
            return
        try:
            d = pd.read_csv(p) if p.lower().endswith(".csv") else pd.read_excel(p)
            miss = [c for c in s.TPL[:9] if c not in d.columns]
            if miss:
                raise ValueError("Kolom tidak lengkap: " + ", ".join(miss))
            ok = 0
            clean = lambda v: "" if str(v) in ("nan", "NaT", "None") else str(v).strip()
            for _, r in d.iterrows():
                kd = clean(r["Kode"]).upper()
                ex = s.db.one("SELECT id FROM products WHERE kode=?", (kd,)) if kd else None
                s.db.upsert_product(dict(kode=kd, nama=clean(r["Nama"]), kategori=clean(r["Kategori"]), golongan=clean(r["Golongan"]) or "Bebas", satuan=clean(r["Satuan"]) or "pcs",
                                         harga_beli=int(r["Harga Beli"]), harga_jual=int(r["Harga Jual"]), stok=int(r["Stok"]), stok_min=int(r["Stok Min"]),
                                         batch=clean(r.get("Batch", "")), exp=clean(r.get("ED", ""))[:10]), ex["id"] if ex else None)
                ok += 1
            s.load()
            messagebox.showinfo("Import", f"{ok} item berhasil diimpor.")
        except Exception as e:
            messagebox.showerror("Import", f"Gagal mengimpor: {e}")


# ------------------------------------------------------------------ STOK
class StokPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=2, uniform="s")
        s.grid_columnconfigure(1, weight=3, uniform="s")
        s.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(s, fg_color="transparent")
        top.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        GBtn(top, "📦 Restok / Koreksi / Musnahkan", lambda: RestokForm(s.app, s.db, s.app.user, s.app.refresh), h=36, size=11).pack(side="left")
        ctk.CTkLabel(top, text="  Catat barang masuk, obat rusak, pemusnahan obat kedaluwarsa, atau stok opname.", font=F(11), text_color=MUTED).pack(side="left")
        lf = ctk.CTkFrame(s, fg_color="transparent")
        lf.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        lf.grid_columnconfigure(0, weight=1)
        lf.grid_rowconfigure((1, 3), weight=1)
        low, exp = s.db.low_stock(), s.db.expiring()
        ctk.CTkLabel(lf, text=f"⚠ Perlu Restok ({len(low)})", font=F(13, True), text_color=TEXT).grid(row=0, column=0, sticky="w", pady=(0, 4))
        t = Table(lf, height=6)
        t.grid(row=1, column=0, sticky="nsew")
        t.load(["Obat", "Stok", "Min"], [[p["nama"], f"{p['stok']} {p['satuan']}", p["stok_min"]] for p in low], {"Obat": 190, "Stok": 80, "Min": 50}, ["bad" if p["stok"] <= 0 else "warn" for p in low], stretch="Obat")
        ctk.CTkLabel(lf, text=f"⏳ Kedaluwarsa ≤ {s.db.settings()['exp_hari']} hari ({len(exp)})", font=F(13, True), text_color=TEXT).grid(row=2, column=0, sticky="w", pady=(8, 4))
        t3 = Table(lf, height=6)
        t3.grid(row=3, column=0, sticky="nsew")
        t3.load(["Obat", "ED", "Sisa", "Status"], [[p["nama"], p["exp"], p["stok"], exp_status(p)[0]] for p in exp], {"Obat": 150, "ED": 85, "Sisa": 45, "Status": 95}, [exp_status(p)[1] for p in exp], stretch="Obat")
        rf = ctk.CTkFrame(s, fg_color="transparent")
        rf.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        rf.grid_columnconfigure(0, weight=1)
        rf.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(rf, text="Riwayat Mutasi Stok (300 terakhir)", font=F(13, True), text_color=TEXT).grid(row=0, column=0, sticky="w", pady=(0, 4))
        m = s.db.all("SELECT m.*, p.nama FROM stock_moves m LEFT JOIN products p ON p.id=m.product_id ORDER BY m.tgl DESC, m.id DESC LIMIT 300")
        t2 = Table(rf)
        t2.grid(row=1, column=0, sticky="nsew")
        t2.load(["Tanggal", "Obat", "Jenis", "Qty", "Keterangan"], [[tgl_fmt(r["tgl"]), r["nama"] or "-", r["tipe"], f"{r['qty']:+d}", r["ket"] or ""] for r in m],
                {"Tanggal": 110, "Obat": 190, "Jenis": 120, "Qty": 55, "Keterangan": 160}, stretch="Obat", center=("Qty",))


# ------------------------------------------------------------------ PASIEN
class PasienForm(Dialog):
    def __init__(s, master, db, data, on_save):
        super().__init__(master, "Edit Data Pasien" if data else "Pasien Baru", 480, 560)
        s.db, s.data, s.on_save = db, data, on_save
        d = data or {}
        s.v = {k: tk.StringVar(value=d.get(k, df) or df) for k, df in [("nama", ""), ("jk", "L"), ("tgl_lahir", ""), ("telp", ""), ("alamat", ""), ("alergi", "")]}
        if data:
            ctk.CTkLabel(s.body, text=f"No. RM: {data['no_rm']}", font=F(12, True), text_color=PRI_D).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18)
            s.r += 1
        s.add("Nama Lengkap *", entry(s.body, s.v["nama"], "Nama pasien"))
        s.add("Jenis Kelamin", ctk.CTkSegmentedButton(s.body, values=["L", "P"], variable=s.v["jk"], selected_color=PRI, selected_hover_color=PRI_D, unselected_color="#E3EEFF",
                                                      unselected_hover_color="#CFE1FF", text_color=TEXT, font=F(11, True)))
        s.add("Tgl Lahir *", entry(s.body, s.v["tgl_lahir"], "YYYY-MM-DD, mis. 1990-05-21"))
        s.add("Telepon", entry(s.body, s.v["telp"], "08xx-xxxx-xxxx"))
        s.add("Alamat", entry(s.body, s.v["alamat"], "Alamat singkat"))
        s.add("Alergi Obat", entry(s.body, s.v["alergi"], "mis. Penisilin, Sulfa (pisahkan koma)"))
        ctk.CTkLabel(s.body, text="Catatan alergi akan memunculkan peringatan otomatis di kasir.", font=F(10), text_color=MUTED).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18)
        s.r += 1
        s.buttons(s.save)

    def save(s):
        d = {k: v.get().strip() for k, v in s.v.items()}
        if not d["nama"]:
            return messagebox.showwarning("Validasi", "Nama wajib diisi.", parent=s)
        if not valid_date(d["tgl_lahir"]):
            return messagebox.showwarning("Validasi", "Tanggal lahir harus berformat YYYY-MM-DD.", parent=s)
        if s.data:
            s.db.q("UPDATE patients SET nama=?,jk=?,tgl_lahir=?,telp=?,alamat=?,alergi=? WHERE id=?", (d["nama"], d["jk"], d["tgl_lahir"], d["telp"], d["alamat"], d["alergi"], s.data["id"]))
            pid = s.data["id"]
        else:
            pid = s.db.add_patient(d)
        s.destroy()
        s.on_save(pid)


class PasienPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        tb = card(s)
        tb.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.v_q = tk.StringVar()
        entry(tb, s.v_q, "🔍 Cari nama / No. RM / telepon…", 260).pack(side="left", padx=12, pady=10)
        s.v_q.trace_add("write", lambda *a: s.load())
        btn(tb, "🗑 Hapus", s.delete, "danger", h=32, size=10).pack(side="right", padx=(3, 12))
        if s.app.user["role"] in ("Admin", "Dokter"):
            btn(tb, "📋 Rekam Medis", s.rm, "sky", h=32, size=10).pack(side="right", padx=3)
        btn(tb, "✎ Edit", s.edit, "sky", h=32, size=10).pack(side="right", padx=3)
        GBtn(tb, "＋ Pasien Baru", lambda: PasienForm(s.app, s.db, None, lambda _: s.load()), h=32, size=10).pack(side="right", padx=3)
        s.t = Table(s)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()

    def load(s):
        q = s.v_q.get().strip().lower()
        s.rows = s.db.all("SELECT p.*, COUNT(v.id) kunj FROM patients p LEFT JOIN visits v ON v.patient_id=p.id AND v.status!='Batal' GROUP BY p.id ORDER BY p.nama")
        v = [r for r in s.rows if not q or q in r["nama"].lower() or q in r["no_rm"].lower() or q in (r["telp"] or "")]
        s.t.load(["No RM", "Nama", "JK", "Umur", "Telepon", "Alamat", "Alergi", "Kunjungan"], [[r["no_rm"], r["nama"], r["jk"], umur(r["tgl_lahir"]), r["telp"], r["alamat"], r["alergi"] or "-", r["kunj"]] for r in v],
                 {"No RM": 90, "Nama": 180, "JK": 40, "Umur": 60, "Telepon": 120, "Alamat": 220, "Alergi": 110, "Kunjungan": 80}, ["bad" if r["alergi"] else None for r in v], [r["id"] for r in v], stretch="Alamat", center=("JK",))

    def cur(s):
        i = s.t.selected()
        return next((r for r in s.rows if str(r["id"]) == i), None) if i else None

    def edit(s):
        r = s.cur()
        PasienForm(s.app, s.db, r, lambda _: s.load()) if r else messagebox.showinfo("Pasien", "Pilih pasien terlebih dahulu.")

    def rm(s):
        r = s.cur()
        if r:
            s.app.rm_pick = r["id"]
            s.app.show("rm")
        else:
            messagebox.showinfo("Pasien", "Pilih pasien terlebih dahulu.")

    def delete(s):
        r = s.cur()
        if not r:
            return
        if r["kunj"]:
            return messagebox.showwarning("Pasien", "Pasien memiliki riwayat kunjungan dan tidak dapat dihapus.")
        if messagebox.askyesno("Hapus", f"Hapus pasien '{r['nama']}'?"):
            s.db.q("DELETE FROM patients WHERE id=?", (r["id"],))
            s.load()


# ------------------------------------------------------------------ ANTREAN & PEMERIKSAAN
class DaftarForm(Dialog):
    def __init__(s, master, db, on_save):
        super().__init__(master, "Pendaftaran Pasien", 500, 470)
        s.db, s.on_save, s.pat = db, on_save, None
        s.docs = {f"{d['nama']} ({d['spesialis']})": d for d in db.all("SELECT * FROM doctors WHERE aktif=1 ORDER BY nama")}
        s.l_p = ctk.CTkLabel(s.body, text="Belum dipilih", font=F(12, True), text_color=CORAL, anchor="w", justify="left")
        s.add("Pasien *", s.l_p)
        f = ctk.CTkFrame(s.body, fg_color="transparent")
        f.grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 6))
        btn(f, "🔍 Cari Pasien", lambda: PasienPicker(s, db, s.set_pat), "sky", h=30, size=10).pack(side="left")
        btn(f, "＋ Pasien Baru", lambda: PasienForm(s, db, None, s.new_pat), "ghost", h=30, size=10).pack(side="left", padx=6)
        s.r += 1
        s.v_d, s.v_k = tk.StringVar(value=list(s.docs)[0] if s.docs else ""), tk.StringVar()
        s.add("Dokter *", option(s.body, list(s.docs) or ["-"], s.v_d, lambda _: s.tarif(), 300))
        s.l_t = ctk.CTkLabel(s.body, text="", font=F(11, True), text_color=PRI_D)
        s.add("Tarif Konsultasi", s.l_t)
        s.add("Keluhan Utama", entry(s.body, s.v_k, "mis. demam 2 hari"))
        s.buttons(s.save, "✔ Daftarkan")
        s.tarif()

    def tarif(s):
        d = s.docs.get(s.v_d.get())
        s.l_t.configure(text=rp(d["tarif"]) if d else "-")

    def set_pat(s, p):
        s.pat = p
        s.l_p.configure(text=f"{p['nama']}  •  {p['no_rm']}" + (f"\n⚠ Alergi: {p['alergi']}" if p["alergi"] else ""), text_color=PRI_D if not p["alergi"] else CORAL) if p else None

    def new_pat(s, pid):
        s.set_pat(s.db.one("SELECT * FROM patients WHERE id=?", (pid,)))

    def save(s):
        d = s.docs.get(s.v_d.get())
        if not s.pat or not d:
            return messagebox.showwarning("Validasi", "Pilih pasien (atau buat pasien baru) dan dokter terlebih dahulu.", parent=s)
        s.db.register_visit(s.pat["id"], d["id"], s.v_k.get().strip())
        s.destroy()
        s.on_save()


class PemeriksaanForm(Dialog):
    def __init__(s, master, db, visit, on_save):
        super().__init__(master, f"Pemeriksaan {visit['antrian']}", 760, 780)
        s.db, s.v, s.on_save = db, visit, on_save
        s.pat = db.one("SELECT * FROM patients WHERE id=?", (visit["patient_id"],))
        s.rs = json.loads(visit["resep"] or "[]")
        s.body.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(s.body, text=f"{s.pat['nama']}  •  {s.pat['no_rm']}  •  {s.pat['jk']} / {umur(s.pat['tgl_lahir'])}" + (f"\n⚠ ALERGI: {s.pat['alergi']}" if s.pat["alergi"] else ""),
                     font=F(12, True), text_color=CORAL if s.pat["alergi"] else PRI_D, justify="left").grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18, pady=(0, 4))
        s.r += 1
        vs = {k: tk.StringVar(value=str(visit[k] or "")) for k in ("tensi", "suhu", "bb", "keluhan", "diagnosa", "tindakan", "catatan")}
        s.vs, s.v_bt = vs, tk.StringVar(value=rp0(visit["biaya_tindakan"]) if visit["biaya_tindakan"] else "")
        tt = ctk.CTkFrame(s.body, fg_color="transparent")
        tt.grid(row=s.r, column=0, columnspan=2, sticky="ew", padx=14, pady=4)
        for i, (lab, k, ph) in enumerate([("Tensi (mmHg)", "tensi", "120/80"), ("Suhu (°C)", "suhu", "36.8"), ("BB (kg)", "bb", "60")]):
            ctk.CTkLabel(tt, text=lab, font=F(10, True), text_color=MUTED).grid(row=0, column=i, sticky="w", padx=6)
            entry(tt, vs[k], ph, 150).grid(row=1, column=i, padx=6)
        s.r += 1
        s.add("Keluhan", entry(s.body, vs["keluhan"], "keluhan pasien"))
        s.add("Diagnosa *", combo(s.body, DIAGNOSA, vs["diagnosa"]))
        s.add("Tindakan", entry(s.body, vs["tindakan"], "mis. pemeriksaan fisik / rawat luka"))
        s.add("Biaya Tindakan", money_entry(s.body, s.v_bt, 200))
        s.add("Catatan / Anjuran", entry(s.body, vs["catatan"], "anjuran untuk pasien"))
        ctk.CTkLabel(s.body, text="💊 Resep Obat", font=F(13, True), text_color=TEXT).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18, pady=(8, 2))
        s.r += 1
        s.names = {f"{p['nama']}  [{p['golongan'].split(' ')[0]}]": p for p in db.products() if p["golongan"] != "Jasa"}
        s.v_o, s.v_q, s.v_a = tk.StringVar(), tk.StringVar(value="1"), tk.StringVar(value=ATURAN[0])
        rr = ctk.CTkFrame(s.body, fg_color="transparent")
        rr.grid(row=s.r, column=0, columnspan=2, sticky="ew", padx=14)
        s.cb = combo(rr, list(s.names), s.v_o)
        s.cb.configure(width=260)
        s.cb.pack(side="left", padx=4)
        entry(rr, s.v_q, "Qty", 50).pack(side="left", padx=4)
        combo(rr, ATURAN, s.v_a).configure(width=190)
        rr.winfo_children()[-1].pack(side="left", padx=4)
        btn(rr, "＋ Tambah", s.add_obat, "sky", h=32, size=10).pack(side="left", padx=4)
        s.r += 1
        s.body.grid_rowconfigure(s.r, weight=1)
        s.t = Table(s.body, height=5)
        s.t.grid(row=s.r, column=0, columnspan=2, sticky="nsew", padx=14, pady=4)
        s.r += 1
        btn(s.body, "🗑 Hapus Obat Terpilih", s.del_obat, "danger", h=28, size=10).grid(row=s.r, column=0, columnspan=2, sticky="w", padx=18)
        s.r += 1
        s.buttons(s.save, "✔ Simpan Pemeriksaan")
        s.draw()

    def draw(s):
        s.t.load(["Obat", "Qty", "Aturan Pakai"], [[r["nama"], r["qty"], r.get("aturan", "")] for r in s.rs], {"Obat": 280, "Qty": 50, "Aturan Pakai": 250}, iids=list(range(len(s.rs))), stretch="Aturan Pakai", center=("Qty",))

    def add_obat(s):
        p = s.names.get(s.v_o.get())
        if not p or not s.v_q.get().strip().isdigit() or int(s.v_q.get()) < 1:
            return messagebox.showwarning("Resep", "Pilih obat dan isi jumlah (angka ≥ 1).", parent=s)
        keys = [k.strip().lower() for k in re.split(r"[,;/]", s.pat["alergi"] or "") if len(k.strip()) >= 3]
        if any(k in p["nama"].lower() for k in keys) and not messagebox.askyesno("⚠ Alergi", f"Pasien tercatat alergi: {s.pat['alergi']}.\n'{p['nama']}' mungkin terkait. Tetap tambahkan?", parent=s):
            return
        s.rs.append(dict(pid=p["id"], nama=p["nama"], qty=int(s.v_q.get()), aturan=s.v_a.get().strip()))
        s.v_o.set("")
        s.draw()

    def del_obat(s):
        i = s.t.selected()
        if i is not None:
            s.rs.pop(int(i))
            s.draw()

    def save(s):
        d = {k: v.get().strip() for k, v in s.vs.items()}
        if not d["diagnosa"]:
            return messagebox.showwarning("Validasi", "Diagnosa wajib diisi.", parent=s)
        d.update(biaya_tindakan=parse_money(s.v_bt.get()), resep=s.rs)
        s.db.save_exam(s.v["id"], d)
        s.destroy()
        s.on_save()


def ask_days(master):
    v = ctk.CTkInputDialog(text="Lama istirahat (hari):", title="Surat Keterangan Sakit").get_input()
    return int(v) if v and v.strip().isdigit() and int(v) > 0 else None


def print_resep(db, vid):
    v = db.one("SELECT * FROM visits WHERE id=?", (vid,))
    open_html(f"resep_{v['antrian']}.html", resep_html(v, db.one("SELECT * FROM patients WHERE id=?", (v["patient_id"],)), db.one("SELECT * FROM doctors WHERE id=?", (v["doctor_id"],)), db.settings()))


def print_sakit(db, vid, hari):
    v = db.one("SELECT * FROM visits WHERE id=?", (vid,))
    open_html(f"sakit_{v['antrian']}.html", surat_sakit_html(v, db.one("SELECT * FROM patients WHERE id=?", (v["patient_id"],)), db.one("SELECT * FROM doctors WHERE id=?", (v["doctor_id"],)), db.settings(), hari))


class AntreanPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(2, weight=1)
        tb = card(s)
        tb.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(tb, text=f"📅 {hari_id()}", font=F(12, True), text_color=PRI_D).pack(side="left", padx=14, pady=10)
        s.v_f = tk.StringVar(value="Semua")
        ctk.CTkSegmentedButton(tb, values=["Semua", "Menunggu", "Selesai"], variable=s.v_f, command=lambda _: s.load(), selected_color=PRI, selected_hover_color=PRI_D, unselected_color="#E3EEFF",
                               unselected_hover_color="#CFE1FF", text_color=TEXT, font=F(11, True), height=30).pack(side="left", padx=8)
        btn(tb, "✖ Batalkan", s.batal, "danger", h=32, size=10).pack(side="right", padx=(3, 12))
        btn(tb, "📄 Surat Sakit", s.sakit, "ghost", h=32, size=10).pack(side="right", padx=3)
        btn(tb, "🖨 Resep", s.resep, "ghost", h=32, size=10).pack(side="right", padx=3)
        if s.app.user["role"] in ("Admin", "Dokter"):
            btn(tb, "🩺 Periksa", s.periksa, "sky", h=32, size=10).pack(side="right", padx=3)
        GBtn(tb, "＋ Daftarkan Pasien", lambda: DaftarForm(s.app, s.db, s.load), h=32, size=10).pack(side="right", padx=3)
        s.kp = ctk.CTkFrame(s, fg_color="transparent")
        s.kp.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        s.kp.grid_columnconfigure(tuple(range(4)), weight=1, uniform="c")
        s.kp.grid_rowconfigure(0, minsize=80)
        s.t = Table(s)
        s.t.grid(row=2, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.periksa() if s.app.user["role"] in ("Admin", "Dokter") else None)
        s.tip = ctk.CTkLabel(s, text="💡 Klik dua kali baris untuk memeriksa (dokter). Setelah selesai, pasien menebus resep & membayar di menu Kasir Apotek → Tebus Resep.", font=F(10), text_color=MUTED)
        s.tip.grid(row=3, column=0, sticky="w", pady=(6, 0))
        s.load()

    def load(s):
        t0 = dt.date.today().isoformat()
        V = s.db.visits_df(t0, t0)
        s.rows = V.sort_values("tgl").to_dict("records") if len(V) else []
        cnt = lambda st_: sum(1 for r in s.rows if r["status"] == st_)
        for w in s.kp.winfo_children():
            w.destroy()
        for i, (t, v, ic, col, tint) in enumerate([("Total Hari Ini", len(s.rows), "🧑‍⚕️", PRI, "#E3EEFF"), ("Menunggu", cnt("Menunggu"), "⏳", GOLD, "#FFF3D6"),
                                                    ("Selesai Diperiksa", cnt("Selesai"), "✅", EMER, "#DFF5E8"), ("Dibatalkan", cnt("Batal"), "✖", CORAL, "#FFE9E9")]):
            c = card(s.kp, width=10, height=80)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            c.pack_propagate(False)
            ctk.CTkLabel(c, text=ic, width=40, height=40, corner_radius=10, fg_color=tint, text_color=col, font=F(18)).pack(side="left", padx=(12, 10))
            ctk.CTkLabel(c, text=f"{v}", font=F(22, True), text_color=TEXT).pack(side="left")
            ctk.CTkLabel(c, text=t, font=F(11), text_color=MUTED).pack(side="left", padx=10)
        f = s.v_f.get()
        v = [r for r in s.rows if f == "Semua" or r["status"] == f]
        s.cur_rows = v
        s.t.load(["Antrian", "Jam", "No RM", "Pasien", "Dokter", "Keluhan", "Diagnosa", "Status"], [[r["antrian"], r["tgl"][11:16], r["no_rm"], r["pasien"], r["dokter"], r["keluhan"], r["diagnosa"] or "-", r["status"]] for r in v],
                 {"Antrian": 70, "Jam": 55, "No RM": 90, "Pasien": 150, "Dokter": 170, "Keluhan": 200, "Diagnosa": 120, "Status": 85},
                 ["top" if r["status"] == "Menunggu" else ("bad" if r["status"] == "Batal" else None) for r in v], [r["id"] for r in v], stretch="Keluhan", center=("Jam",))

    def cur(s):
        i = s.t.selected()
        if not i:
            messagebox.showinfo("Antrean", "Pilih pasien terlebih dahulu.")
        return next((r for r in s.cur_rows if str(r["id"]) == i), None) if i else None

    def periksa(s):
        r = s.cur()
        if r and r["status"] != "Batal":
            PemeriksaanForm(s.app, s.db, r, s.load)
        elif r:
            messagebox.showinfo("Antrean", "Kunjungan ini sudah dibatalkan.")

    def batal(s):
        r = s.cur()
        if r and r["status"] != "Selesai" and messagebox.askyesno("Batalkan", f"Batalkan antrean {r['antrian']} - {r['pasien']}?"):
            s.db.q("UPDATE visits SET status='Batal' WHERE id=?", (r["id"],))
            s.load()
        elif r and r["status"] == "Selesai":
            messagebox.showinfo("Antrean", "Kunjungan yang sudah diperiksa tidak dapat dibatalkan.")

    def resep(s):
        r = s.cur()
        if r and r["status"] == "Selesai":
            print_resep(s.db, r["id"])
        elif r:
            messagebox.showinfo("Resep", "Pasien belum diperiksa.")

    def sakit(s):
        r = s.cur()
        if r and r["status"] == "Selesai":
            h = ask_days(s.app)
            if h:
                print_sakit(s.db, r["id"], h)
        elif r:
            messagebox.showinfo("Surat Sakit", "Pasien belum diperiksa.")


# ------------------------------------------------------------------ REKAM MEDIS
class RekamMedisPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=2, uniform="m")
        s.grid_columnconfigure(1, weight=3, uniform="m")
        s.grid_rowconfigure(0, weight=1)
        lf = ctk.CTkFrame(s, fg_color="transparent")
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lf.grid_columnconfigure(0, weight=1)
        lf.grid_rowconfigure(1, weight=1)
        s.v_q = tk.StringVar()
        entry(lf, s.v_q, "🔍 Cari pasien (nama / No. RM)…", 260).grid(row=0, column=0, sticky="ew", pady=(0, 6))
        s.v_q.trace_add("write", lambda *a: s.load_pat())
        s.tp = Table(lf)
        s.tp.grid(row=1, column=0, sticky="nsew")
        s.tp.tv.bind("<<TreeviewSelect>>", lambda e: s.load_visits())
        rf = ctk.CTkFrame(s, fg_color="transparent")
        rf.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        rf.grid_columnconfigure(0, weight=1)
        rf.grid_rowconfigure((1, 3), weight=1)
        s.l_h = ctk.CTkLabel(rf, text="Pilih pasien di sebelah kiri", font=F(14, True), text_color=TEXT, anchor="w", justify="left")
        s.l_h.grid(row=0, column=0, sticky="w", pady=(0, 6))
        s.tv_ = Table(rf, height=6)
        s.tv_.grid(row=1, column=0, sticky="nsew")
        s.tv_.tv.bind("<<TreeviewSelect>>", lambda e: s.detail())
        bar = ctk.CTkFrame(rf, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", pady=6)
        btn(bar, "📄 Surat Sakit", s.sakit, "ghost", h=30, size=10).pack(side="right", padx=3)
        btn(bar, "🖨 Cetak Resep", s.resep, "sky", h=30, size=10).pack(side="right", padx=3)
        ctk.CTkLabel(bar, text="Detail Kunjungan", font=F(12, True), text_color=TEXT).pack(side="left")
        s.tx = ctk.CTkTextbox(rf, fg_color="white", border_width=1, border_color=BORDER, text_color=TEXT, font=("Segoe UI", 12), corner_radius=10)
        s.tx.grid(row=3, column=0, sticky="nsew")
        s.tx.configure(state="disabled")
        s.pat, s.vis = None, []
        s.load_pat()
        if getattr(s.app, "rm_pick", None):
            i = str(s.app.rm_pick)
            s.app.rm_pick = None
            if s.tp.tv.exists(i):
                s.tp.tv.selection_set(i)
                s.tp.tv.see(i)

    def load_pat(s):
        q = s.v_q.get().strip().lower()
        s.pats = [p for p in s.db.all("SELECT * FROM patients ORDER BY nama") if not q or q in p["nama"].lower() or q in p["no_rm"].lower()]
        s.tp.load(["No RM", "Nama", "Umur"], [[p["no_rm"], p["nama"], umur(p["tgl_lahir"])] for p in s.pats], {"No RM": 90, "Nama": 180, "Umur": 60}, ["bad" if p["alergi"] else None for p in s.pats], [p["id"] for p in s.pats], stretch="Nama")

    def load_visits(s):
        i = s.tp.selected()
        if not i:
            return
        s.pat = next(p for p in s.pats if str(p["id"]) == i)
        s.vis = s.db.all("SELECT v.*, d.nama dokter FROM visits v LEFT JOIN doctors d ON d.id=v.doctor_id WHERE v.patient_id=? AND v.status!='Batal' ORDER BY v.tgl DESC", (s.pat["id"],))
        s.l_h.configure(text=f"{s.pat['nama']}  •  {s.pat['no_rm']}  •  {s.pat['jk']} / {umur(s.pat['tgl_lahir'])}" + (f"\n⚠ Alergi: {s.pat['alergi']}" if s.pat["alergi"] else ""), text_color=CORAL if s.pat["alergi"] else TEXT)
        s.tv_.load(["Tanggal", "Dokter", "Keluhan", "Diagnosa", "Status"], [[tgl_fmt(v["tgl"]), v["dokter"], v["keluhan"], v["diagnosa"] or "-", v["status"]] for v in s.vis],
                   {"Tanggal": 110, "Dokter": 150, "Keluhan": 160, "Diagnosa": 110, "Status": 80}, iids=[v["id"] for v in s.vis], stretch="Keluhan")
        s.set_text("Pilih salah satu kunjungan untuk melihat detail." if s.vis else "Pasien ini belum memiliki riwayat kunjungan.")
        if s.vis:
            s.tv_.tv.selection_set(str(s.vis[0]["id"]))

    def set_text(s, t):
        s.tx.configure(state="normal")
        s.tx.delete("1.0", "end")
        s.tx.insert("1.0", t)
        s.tx.configure(state="disabled")

    def cur(s):
        i = s.tv_.selected()
        return next((v for v in s.vis if str(v["id"]) == i), None) if i else None

    def detail(s):
        v = s.cur()
        if not v:
            return
        rs = json.loads(v["resep"] or "[]")
        t = (f"No. Antrian : {v['antrian']}    Tanggal : {tgl_fmt(v['tgl'])}\nDokter      : {v['dokter']}\n\nTensi : {v['tensi'] or '-'} mmHg    Suhu : {v['suhu'] or '-'} °C    BB : {v['bb'] or '-'} kg\n\n"
             f"Keluhan   : {v['keluhan'] or '-'}\nDiagnosa  : {v['diagnosa'] or '-'}\nTindakan  : {v['tindakan'] or '-'}\nCatatan   : {v['catatan'] or '-'}\n\nResep:\n")
        t += "\n".join(f"  R/ {r['nama']}  x{r['qty']}   ({r.get('aturan', '')})" for r in rs) if rs else "  -"
        t += f"\n\nStatus: {v['status']}" + ("  •  sudah ditebus / dibayar" if v["sale_id"] else "  •  belum dibayar")
        s.set_text(t)

    def resep(s):
        v = s.cur()
        if v and v["status"] == "Selesai":
            print_resep(s.db, v["id"])
        else:
            messagebox.showinfo("Resep", "Pilih kunjungan yang sudah selesai diperiksa.")

    def sakit(s):
        v = s.cur()
        if v and v["status"] == "Selesai":
            h = ask_days(s.app)
            if h:
                print_sakit(s.db, v["id"], h)
        else:
            messagebox.showinfo("Surat Sakit", "Pilih kunjungan yang sudah selesai diperiksa.")


# ------------------------------------------------------------------ DOKTER & SUPPLIER
class SimpleForm(Dialog):
    def __init__(s, master, title, fields, data, on_save, money=()):
        super().__init__(master, title, 460, 300 + 40 * len(fields))
        s.fields, s.on_save, s.money = fields, on_save, money
        s.v = {k: tk.StringVar(value=(rp0(data[k]) if k in money and data else str((data or {}).get(k, "") or ""))) for k, _ in fields}
        for k, lab in fields:
            s.add(lab, money_entry(s.body, s.v[k], 200) if k in money else entry(s.body, s.v[k]))
        s.buttons(s.save)

    def save(s):
        d = {k: v.get().strip() for k, v in s.v.items()}
        if not d[s.fields[0][0]]:
            return messagebox.showwarning("Validasi", f"{s.fields[0][1]} wajib diisi.", parent=s)
        for k in s.money:
            d[k] = parse_money(d[k])
        s.destroy()
        s.on_save(d)


class MasterPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        tb = card(s)
        tb.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.v_m = tk.StringVar(value="Dokter")
        ctk.CTkSegmentedButton(tb, values=["Dokter", "Supplier", "Pengguna"], variable=s.v_m, command=lambda _: s.load(), selected_color=PRI, selected_hover_color=PRI_D, unselected_color="#E3EEFF",
                               unselected_hover_color="#CFE1FF", text_color=TEXT, font=F(12, True), height=32).pack(side="left", padx=12, pady=10)
        btn(tb, "🗑 Hapus", s.delete, "danger", h=32, size=10).pack(side="right", padx=(3, 12))
        btn(tb, "✎ Edit", s.edit, "sky", h=32, size=10).pack(side="right", padx=3)
        GBtn(tb, "＋ Tambah", s.add, h=32, size=10).pack(side="right", padx=3)
        s.t = Table(s)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()

    def load(s):
        m = s.v_m.get()
        if m == "Dokter":
            s.rows = s.db.all("SELECT * FROM doctors WHERE aktif=1 ORDER BY nama")
            s.t.load(["Nama Dokter", "Spesialis", "Tarif Konsultasi"], [[r["nama"], r["spesialis"], rp(r["tarif"])] for r in s.rows], {"Nama Dokter": 260, "Spesialis": 180, "Tarif Konsultasi": 150}, iids=[r["id"] for r in s.rows], stretch="Nama Dokter")
        elif m == "Supplier":
            s.rows = s.db.all("SELECT * FROM suppliers ORDER BY nama")
            s.t.load(["Nama Supplier", "Telepon", "Alamat"], [[r["nama"], r["telp"], r["alamat"]] for r in s.rows], {"Nama Supplier": 260, "Telepon": 150, "Alamat": 260}, iids=[r["id"] for r in s.rows], stretch="Alamat")
        else:
            s.rows = s.db.all("SELECT * FROM users ORDER BY id")
            s.t.load(["Username", "Nama", "Peran"], [[r["username"], r["nama"], r["role"]] for r in s.rows], {"Username": 160, "Nama": 240, "Peran": 120}, iids=[r["id"] for r in s.rows], stretch="Nama")

    def cur(s):
        i = s.t.selected()
        return next((r for r in s.rows if str(r["id"]) == i), None) if i else None

    def add(s):
        m = s.v_m.get()
        if m == "Dokter":
            SimpleForm(s.app, "Tambah Dokter", [("nama", "Nama Dokter *"), ("spesialis", "Spesialis"), ("tarif", "Tarif Konsultasi")], None, lambda d: (s.db.q("INSERT INTO doctors(nama,spesialis,tarif) VALUES(?,?,?)", (d["nama"], d["spesialis"], d["tarif"])), s.load()), money=("tarif",))
        elif m == "Supplier":
            SimpleForm(s.app, "Tambah Supplier", [("nama", "Nama Supplier *"), ("telp", "Telepon"), ("alamat", "Alamat")], None, lambda d: (s.db.q("INSERT INTO suppliers(nama,telp,alamat) VALUES(?,?,?)", (d["nama"], d["telp"], d["alamat"])), s.load()))
        else:
            SimpleForm(s.app, "Tambah Pengguna", [("username", "Username *"), ("nama", "Nama Lengkap"), ("role", "Peran (Admin/Kasir/Dokter)"), ("pw", "Password (min 6)")], None, s.save_user)

    def save_user(s, d):
        if d["role"] not in ("Admin", "Kasir", "Dokter") or len(d["pw"]) < 6 or s.db.one("SELECT 1 FROM users WHERE username=?", (d["username"],)):
            return messagebox.showwarning("Pengguna", "Peran harus Admin/Kasir/Dokter, password minimal 6 karakter, dan username belum dipakai.")
        salt = secrets.token_hex(8)
        s.db.q("INSERT INTO users(username,pw,salt,nama,role) VALUES(?,?,?,?,?)", (d["username"], hash_pw(d["pw"], salt), salt, d["nama"] or d["username"], d["role"]))
        s.load()

    def edit(s):
        r, m = s.cur(), s.v_m.get()
        if not r:
            return messagebox.showinfo("Data", "Pilih data terlebih dahulu.")
        if m == "Dokter":
            SimpleForm(s.app, "Edit Dokter", [("nama", "Nama Dokter *"), ("spesialis", "Spesialis"), ("tarif", "Tarif Konsultasi")], r, lambda d: (s.db.q("UPDATE doctors SET nama=?,spesialis=?,tarif=? WHERE id=?", (d["nama"], d["spesialis"], d["tarif"], r["id"])), s.load()), money=("tarif",))
        elif m == "Supplier":
            SimpleForm(s.app, "Edit Supplier", [("nama", "Nama Supplier *"), ("telp", "Telepon"), ("alamat", "Alamat")], r, lambda d: (s.db.q("UPDATE suppliers SET nama=?,telp=?,alamat=? WHERE id=?", (d["nama"], d["telp"], d["alamat"], r["id"])), s.load()))
        else:
            messagebox.showinfo("Pengguna", "Untuk mengganti password pengguna, hapus lalu buat ulang akun, atau login sebagai pengguna tersebut (menu Pengaturan).")

    def delete(s):
        r, m = s.cur(), s.v_m.get()
        if not r or not messagebox.askyesno("Hapus", "Hapus data terpilih?"):
            return
        if m == "Dokter":
            s.db.q("UPDATE doctors SET aktif=0 WHERE id=?", (r["id"],))
        elif m == "Supplier":
            s.db.q("DELETE FROM suppliers WHERE id=?", (r["id"],))
        elif r["id"] == s.app.user["id"] or r["username"] == "admin":
            return messagebox.showwarning("Pengguna", "Akun yang sedang dipakai / admin utama tidak dapat dihapus.")
        else:
            s.db.q("DELETE FROM users WHERE id=?", (r["id"],))
        s.load()


# ------------------------------------------------------------------ RIWAYAT
class RiwayatPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        tb = card(s)
        tb.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.v_q, s.v_p = tk.StringVar(), tk.StringVar(value="30 Hari Terakhir")
        entry(tb, s.v_q, "🔍 Cari no. resi / pasien / kasir…", 250).pack(side="left", padx=(12, 6), pady=10)
        s.v_q.trace_add("write", lambda *a: s.load())
        option(tb, PERIODS, s.v_p, lambda _: s.load(), 160).pack(side="left", padx=4)
        if s.app.user["role"] == "Admin":
            btn(tb, "⛔ Batalkan", s.cancel, "danger", h=32, size=10).pack(side="right", padx=(3, 12))
        btn(tb, "📄 Resi PDF", s.pdf, "sky", h=32, size=10).pack(side="right", padx=3)
        GBtn(tb, "🖨 Lihat / Cetak Resi", s.show, h=32, size=10).pack(side="right", padx=3)
        s.t = Table(s)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.show())
        s.info = ctk.CTkLabel(s, text="", font=F(10), text_color=MUTED)
        s.info.grid(row=2, column=0, sticky="w", pady=(6, 0))
        s.load()

    def load(s):
        a, b = period_range(s.v_p.get())
        q = s.v_q.get().strip().lower()
        d = s.db.sales_df(a, b, status=None)
        qm = {r["sale_id"]: r["q"] for r in s.db.all("SELECT sale_id, SUM(qty) q FROM sale_items GROUP BY sale_id")}
        s.rows = [r for r in d.to_dict("records") if not q or q in r["no_resi"].lower() or q in (r["patient_nama"] or "").lower() or q in r["kasir"].lower()]
        s.t.load(["No Resi", "Tanggal", "Pasien", "Dokter", "Kasir", "Item", "Total", "Metode", "Status"],
                 [[r["no_resi"], tgl_fmt(r["tgl"]), r["patient_nama"] or "Umum", r["dokter"] or "-", r["kasir"], qm.get(r["id"], 0), rp0(r["total"]), r["metode"], r["status"]] for r in s.rows],
                 {"No Resi": 125, "Tanggal": 115, "Pasien": 140, "Dokter": 150, "Kasir": 110, "Item": 45, "Total": 95, "Metode": 90, "Status": 75},
                 ["bad" if r["status"] == "Batal" else None for r in s.rows], [r["id"] for r in s.rows], stretch="Pasien", center=("Item",))
        ok = [r for r in s.rows if r["status"] == "Selesai"]
        s.info.configure(text=f"{len(s.rows)} transaksi  •  total selesai {rp(sum(r['total'] for r in ok))}  •  baris merah = dibatalkan  •  klik dua kali untuk membuka resi")

    def cur(s):
        i = s.t.selected()
        if not i:
            messagebox.showinfo("Riwayat", "Pilih transaksi terlebih dahulu.")
        return int(i) if i else None

    def show(s):
        i = s.cur()
        if i:
            ReceiptWindow(s.app, i)

    def pdf(s):
        i = s.cur()
        if i:
            sale, items = get_sale(s.db, i)
            p = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"Resi_{sale['no_resi']}.pdf", filetypes=[("PDF", "*.pdf")])
            if p:
                receipt_pdf(p, sale, items, s.db.settings())
                messagebox.showinfo("Resi", f"Resi PDF tersimpan:\n{p}")

    def cancel(s):
        i = s.cur()
        if i and messagebox.askyesno("Batalkan Transaksi", "Batalkan transaksi ini? Stok obat akan dikembalikan dan omzet dikurangi."):
            try:
                s.db.cancel_sale(i, s.app.user["nama"])
            except ValueError as e:
                messagebox.showwarning("Batalkan", str(e))
            s.load()


# ------------------------------------------------------------------ LAPORAN
class LaporanPage(Page):
    TABS = {"Harian": "harian", "Obat": "obat", "Layanan": "layanan", "Kategori": "kategori", "Dokter": "dokter", "Kunjungan": "kunjungan", "Metode": "metode", "Transaksi": "transaksi"}

    def build(s):
        s.grid_columnconfigure(0, weight=3, uniform="l")
        s.grid_columnconfigure(1, weight=2, uniform="l")
        s.grid_rowconfigure(2, weight=1)
        s.st = s.db.settings()
        tb = ctk.CTkFrame(s, fg_color="transparent")
        tb.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(tb, text="Periode laporan:", font=F(12, True), text_color=TEXT).pack(side="left")
        s.v_p = tk.StringVar(value="30 Hari Terakhir")
        option(tb, PERIODS, s.v_p, lambda _: s.refresh(), 190).pack(side="left", padx=10)
        s.l_per = ctk.CTkLabel(tb, text="", font=F(11), text_color=MUTED)
        s.l_per.pack(side="left")
        s.kp = ctk.CTkFrame(s, fg_color="transparent")
        s.kp.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        s.kp.grid_columnconfigure(tuple(range(5)), weight=1, uniform="c")
        s.kp.grid_rowconfigure(0, minsize=96)
        s.body = ctk.CTkFrame(s, fg_color="transparent")
        s.body.grid(row=2, column=0, columnspan=2, sticky="nsew")
        s.body.grid_columnconfigure(0, weight=3, uniform="b")
        s.body.grid_columnconfigure(1, weight=2, uniform="b")
        s.body.grid_rowconfigure(0, weight=1)
        s.refresh()

    def refresh(s):
        for w in s.kp.winfo_children() + s.body.winfo_children():
            w.destroy()
        s.a, s.b = period_range(s.v_p.get())
        s.l_per.configure(text=f"{s.a}  s/d  {s.b}")
        s.R = R = report_frames(s.db, s.a, s.b)
        m = R["m"]
        for i, (t, v, sub, ic, col, tint) in enumerate([
                ("Total Omzet", rp(m["omzet"]), "pendapatan kotor", "💰", PRI, "#E3EEFF"), ("Laba Kotor", rp(m["laba"]), "omzet - HPP - pajak", "📈", EMER, "#DFF5E8"),
                ("Transaksi", str(m["trx"]), f"diskon {rp(m['diskon'])}", "🧾", "#0891B2", "#DDF5FA"), ("Kunjungan Pasien", str(m["kunjungan"]), "tidak termasuk batal", "🩺", GOLD, "#FFF3D6"),
                ("Obat Terjual", str(m["item"]), f"rata-rata {rp(m['avg'])}/trx", "💊", CORAL, "#FFE9E9")]):
            kpi_card(s.kp, i, t, v, sub, ic, col, tint, h=96)
        lf = ctk.CTkFrame(s.body, fg_color="transparent")
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        lf.grid_columnconfigure(0, weight=1)
        lf.grid_rowconfigure(1, weight=1)
        s.v_t = tk.StringVar(value="Harian")
        ctk.CTkSegmentedButton(lf, values=list(s.TABS), variable=s.v_t, command=lambda _: s.table(), selected_color=PRI, selected_hover_color=PRI_D, unselected_color="#E3EEFF",
                               unselected_hover_color="#CFE1FF", text_color=TEXT, font=F(10, True), height=28).grid(row=0, column=0, sticky="w", pady=(0, 6))
        s.t = Table(lf)
        s.t.grid(row=1, column=0, sticky="nsew")
        rf = ctk.CTkFrame(s.body, fg_color="transparent")
        rf.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        rf.grid_columnconfigure(0, weight=1)
        rf.grid_rowconfigure(1, weight=1)
        ch = Chart(rf, 4, 2, fixed=210)
        ch.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        h = fill_days(R["harian"], s.a, s.b)
        if len(h):
            ch.draw(lambda ax: chart_trend(ax, h, 1.0, "Tren Omzet & Laba"))
        ex = card(rf)
        ex.grid(row=1, column=0, sticky="nsew")
        ex.grid_columnconfigure(0, weight=1)
        ex.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(ex, text="Ekspor Laporan", font=F(13, True), text_color=TEXT).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        sf = ctk.CTkScrollableFrame(ex, fg_color="transparent", corner_radius=0, height=120, scrollbar_button_color="#BCD3F5", scrollbar_button_hover_color="#9CBBEA")
        sf.grid(row=1, column=0, sticky="nsew", padx=(6, 2), pady=(0, 8))
        for ic, ti, de, cmd, kind in [("📗", "Excel Lengkap", "10 sheet + grafik: harian, obat, layanan, dokter, kunjungan", s.xls, "primary"), ("📕", "PDF Laporan", "Siap cetak A4 dengan grafik & tabel", s.pdf, "primary"),
                                      ("📄", "CSV Transaksi", "Data mentah untuk olah lanjut", s.csv, "sky"), ("📝", "Ringkasan Teks", "Untuk dikirim via WhatsApp / dokumen", s.txt, "sky")]:
            r = ctk.CTkFrame(sf, fg_color="#F3F8FF", corner_radius=10)
            r.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(r, text=ic, width=38, height=38, corner_radius=10, fg_color="#E3EEFF", font=F(16)).pack(side="left", padx=8, pady=8)
            btn(r, "Unduh", cmd, kind, h=30).pack(side="right", padx=10)
            tb = ctk.CTkFrame(r, fg_color="transparent")
            tb.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(tb, text=ti, font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(tb, text=de, font=F(10), text_color=MUTED, wraplength=190, justify="left", anchor="w").pack(anchor="w")
        s.table()

    def table(s):
        d = s.R[s.TABS[s.v_t.get()]]
        if d.empty:
            return s.t.load(["Info"], [["Tidak ada data pada periode ini"]], {"Info": 300})
        money = {"Omzet", "Diskon", "Laba", "Penjualan", "Subtotal", "Pajak", "Total", "Pendapatan"}
        rows = [[(rp0(v) if c in money else (tgl_fmt(v) if c == "Tanggal" and len(str(v)) > 10 else (f"{v:g}" if isinstance(v, float) else v))) for c, v in zip(d.columns, r)] for r in d.values.tolist()]
        s.t.load(list(d.columns), rows, {"Obat / Produk": 190, "No Resi": 125, "Tanggal": 110, "Pasien": 130, "Dokter": 150, "Keluhan": 160, "Layanan": 200}, stretch=None)

    def need(s):
        if not s.R["m"]["trx"] and not s.R["m"]["kunjungan"]:
            messagebox.showinfo("Laporan", "Belum ada data pada periode ini.")
            return False
        return True

    def path(s, ext, name):
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=f"{name}_{s.a}_{s.b}{ext}")

    def xls(s):
        if s.need() and (p := s.path(".xlsx", "Laporan_Klinik_Apotek")):
            try:
                export_excel(p, s.R, s.st, s.a, s.b)
                messagebox.showinfo("Excel", f"Laporan Excel tersimpan:\n{p}")
            except Exception as e:
                messagebox.showerror("Excel", f"Gagal mengekspor: {e}")

    def pdf(s):
        if s.need() and (p := s.path(".pdf", "Laporan_Klinik_Apotek")):
            try:
                export_pdf(p, s.R, s.st, s.a, s.b)
                messagebox.showinfo("PDF", f"Laporan PDF tersimpan:\n{p}")
            except Exception as e:
                messagebox.showerror("PDF", f"Gagal mengekspor: {e}")

    def csv(s):
        if s.need() and (p := s.path(".csv", "Transaksi")):
            s.R["transaksi"].to_csv(p, index=False, encoding="utf-8-sig")
            messagebox.showinfo("CSV", f"CSV tersimpan:\n{p}")

    def txt(s):
        if s.need() and (p := s.path(".txt", "Ringkasan")):
            with open(p, "w", encoding="utf-8") as f:
                f.write(report_text(s.R, s.st, s.a, s.b))
            messagebox.showinfo("Teks", f"Ringkasan tersimpan:\n{p}")


# ------------------------------------------------------------------ PENGATURAN
class SettingPage(ScrollPage):
    def build(s):
        st = s.db.settings()
        s.grid_columnconfigure((0, 1), weight=1, uniform="g")
        s.v = {k: tk.StringVar(value=st[k]) for k in ("toko_nama", "toko_alamat", "toko_telp", "sia", "apoteker", "garansi", "pajak", "kertas", "stok_min", "exp_hari")}
        s.v_logo = tk.BooleanVar(value=st["tampil_logo"] == "1")

        def sec(title, r, c):
            f = card(s)
            f.grid(row=r, column=c, sticky="nsew", padx=(0 if c == 0 else 6, 6 if c == 0 else 0), pady=6)
            f.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(f, text=title, font=F(13, True), text_color=TEXT).grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(12, 6))
            return f

        def row(f, r, label, w):
            ctk.CTkLabel(f, text=label, font=F(11, True), text_color=MUTED).grid(row=r, column=0, sticky="w", padx=(16, 8), pady=4)
            w.grid(row=r, column=1, sticky="ew", padx=(0, 16), pady=4)
        f1 = sec("🏥 Profil Klinik & Apotek", 0, 0)
        for i, (lab, k) in enumerate([("Nama", "toko_nama"), ("Alamat", "toko_alamat"), ("Telepon", "toko_telp"), ("No. SIA / Izin", "sia"), ("Apoteker PJ", "apoteker"), ("Catatan Resi", "garansi")], 1):
            row(f1, i, lab, entry(f1, s.v[k]))
        row(f1, 7, "Pesan Penutup", ctk.CTkTextbox(f1, height=58, fg_color="white", border_width=1, border_color=BORDER, text_color=TEXT, font=F(12)))
        s.tb_foot = f1.grid_slaves(row=7, column=1)[0]
        s.tb_foot.insert("1.0", st["footer"])
        f2 = sec("🧾 Transaksi & Cetak", 0, 1)
        row(f2, 1, "Pajak (%)", entry(f2, s.v["pajak"], "0", 120))
        row(f2, 2, "Ukuran Kertas Resi", option(f2, list(RECEIPT_W), s.v["kertas"], None, 140))
        row(f2, 3, "Stok Minimum Default", entry(f2, s.v["stok_min"], "10", 120))
        row(f2, 4, "Peringatan ED (hari)", entry(f2, s.v["exp_hari"], "90", 120))
        row(f2, 5, "Logo di Resi", ctk.CTkSwitch(f2, text="Tampilkan logo", variable=s.v_logo, progress_color=PRI, font=F(11)))
        ctk.CTkLabel(f2, text="Resi, etiket obat, resep & surat sakit dicetak lewat browser (Ctrl+P):\nkompatibel dengan printer thermal 58/80 mm maupun printer biasa A4/A5.", font=F(10), text_color=MUTED, justify="left").grid(row=6, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 6))
        GBtn(f2, "💾 Simpan Pengaturan", s.save, h=36, size=11).grid(row=7, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 14))
        f3 = sec("🔐 Akun Saya", 1, 0)
        s.v_np = tk.StringVar()
        row(f3, 1, "Password Baru", entry(f3, s.v_np, "min. 6 karakter", show="•"))
        btn(f3, "Ganti Password", s.chpw, "sky").grid(row=2, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 6))
        ctk.CTkLabel(f3, text="⚕ Catatan: aplikasi ini membantu administrasi. Keputusan klinis dan\npenyerahan obat tetap menjadi tanggung jawab tenaga kesehatan.", font=F(10), text_color=MUTED, justify="left").grid(row=3, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 12))
        f4 = sec("🗄 Data & Backup", 1, 1)
        for i, (t, c, k) in enumerate([("💾 Backup Database", s.backup, "sky"), ("♻ Restore Database", s.restore, "sky"), ("⚡ Isi Data Demo", s.app.load_demo, "ghost"),
                                       ("🧹 Hapus Transaksi & Kunjungan", s.reset_tx, "danger"), ("🗑 Reset Semua Data", s.reset_all, "danger")]):
            btn(f4, t, c, k, h=32, size=11).grid(row=1 + i // 2, column=i % 2, sticky="w", padx=(16, 4), pady=4)
        ctk.CTkLabel(f4, text=f"Database: {DB_PATH}", font=F(9), text_color=MUTED, wraplength=360, justify="left").grid(row=5, column=0, columnspan=2, sticky="w", padx=16, pady=(4, 12))

    def save(s):
        try:
            pj = float(s.v["pajak"].get().replace(",", ".") or 0)
            sm, ex = int(s.v["stok_min"].get() or 0), int(s.v["exp_hari"].get() or 0)
            if not (0 <= pj <= 100) or sm < 0 or ex < 0:
                raise ValueError
        except ValueError:
            return messagebox.showwarning("Pengaturan", "Pajak harus 0-100; stok minimum dan hari ED berupa angka.")
        for k in ("toko_nama", "toko_alamat", "toko_telp", "sia", "apoteker", "garansi", "kertas"):
            s.db.set(k, s.v[k].get().strip())
        s.db.set("pajak", f"{pj:g}")
        s.db.set("stok_min", sm)
        s.db.set("exp_hari", ex)
        s.db.set("footer", s.tb_foot.get("1.0", "end").strip())
        s.db.set("tampil_logo", "1" if s.v_logo.get() else "0")
        messagebox.showinfo("Pengaturan", "Pengaturan tersimpan.")

    def chpw(s):
        p = s.v_np.get()
        if len(p) < 6:
            return messagebox.showwarning("Password", "Password minimal 6 karakter.")
        s.db.change_pw(s.app.user["id"], p)
        s.v_np.set("")
        messagebox.showinfo("Password", "Password berhasil diganti.")

    def backup(s):
        p = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"backup_sehatpro_{dt.date.today()}.db", filetypes=[("SQLite DB", "*.db")])
        if p:
            dst = sqlite3.connect(p)
            s.db.con.backup(dst)
            dst.close()
            messagebox.showinfo("Backup", f"Backup tersimpan:\n{p}")

    def restore(s):
        p = filedialog.askopenfilename(filetypes=[("SQLite DB", "*.db")])
        if p and messagebox.askyesno("Restore", "Data saat ini akan DITIMPA oleh file backup. Lanjutkan?"):
            s.db.con.close()
            shutil.copy(p, DB_PATH)
            s.app.db = DB()
            messagebox.showinfo("Restore", "Database dipulihkan. Silakan login kembali.")
            s.app.show_login()

    def reset_tx(s):
        if messagebox.askyesno("Hapus", "Hapus SEMUA transaksi, kunjungan & riwayat stok? Stok obat tidak berubah."):
            s.db.reset_sales()
            s.app.cart.clear()
            s.app.ctx.clear()
            messagebox.showinfo("Selesai", "Data transaksi dan kunjungan telah dihapus.")

    def reset_all(s):
        if messagebox.askyesno("Reset", "Hapus SEMUA obat, pasien, dokter, supplier, dan transaksi?") and messagebox.askyesno("Yakin?", "Tindakan ini tidak dapat dibatalkan."):
            s.db.reset_all()
            s.app.cart.clear()
            s.app.ctx.clear()
            messagebox.showinfo("Selesai", "Semua data telah dihapus.")


# ------------------------------------------------------------------ APLIKASI UTAMA
class App(ctk.CTk):
    NAV = [("dash", "🏠  Dashboard", Dashboard, "Dashboard", ("Admin", "Kasir", "Dokter")), ("kasir", "🛒  Kasir Apotek", KasirPage, "Kasir Apotek (Point of Sale)", ("Admin", "Kasir")),
           ("antrean", "🩺  Pendaftaran & Antrean", AntreanPage, "Pendaftaran & Antrean Pasien", ("Admin", "Kasir", "Dokter")), ("rm", "📋  Rekam Medis", RekamMedisPage, "Rekam Medis Pasien", ("Admin", "Dokter")),
           ("obat", "💊  Obat & Layanan", ObatPage, "Data Obat & Layanan Klinik", ("Admin", "Kasir")), ("stok", "📦  Stok & Kedaluwarsa", StokPage, "Stok, Restok & Kedaluwarsa", ("Admin", "Kasir")),
           ("pasien", "👥  Pasien", PasienPage, "Data Pasien", ("Admin", "Kasir", "Dokter")), ("master", "🏥  Dokter & Supplier", MasterPage, "Dokter, Supplier & Pengguna", ("Admin",)),
           ("riwayat", "🧾  Riwayat Transaksi", RiwayatPage, "Riwayat Transaksi", ("Admin", "Kasir")), ("lap", "📊  Laporan", LaporanPage, "Laporan & Ekspor", ("Admin",)),
           ("setting", "⚙  Pengaturan", SettingPage, "Pengaturan Aplikasi", ("Admin",))]

    def __init__(s):
        super().__init__()
        s.title(f"{APP_NAME} - Klinik & Apotek")
        s.geometry("1240x740")
        s.minsize(1060, 640)
        s.attributes("-alpha", 0.0)
        s.after(80, s._maximize)
        s.after(160, s._fade)
        s.after(350, s._set_icon)
        s.configure(fg_color=BG)
        s.db, s.user, s.fails, s.cart, s.ctx, s.rm_pick, s.cur = DB(), None, 0, [], {}, None, "dash"
        style_tree()
        s.show_login()

    # ---- util
    def count_up(s, lbl, target, fn, steps=18):
        def tick(i=0):
            if not lbl.winfo_exists():
                return
            lbl.configure(text=fn(target * (1 - (1 - i / steps) ** 3)))
            if i < steps:
                lbl.after(36, lambda: tick(i + 1))
        tick()

    def _fade(s, a=0.0):
        a = min(1.0, a + .12)
        try:
            s.attributes("-alpha", a)
        except Exception:
            return
        if a < 1.0:
            s.after(22, lambda: s._fade(a))

    def _slide(s, w, y):
        if not w.winfo_exists():
            return
        y = 0 if y < 1 else y
        w.place_configure(y=int(y))
        if y:
            s.after(14, lambda: s._slide(w, y * .7))

    def _maximize(s):
        try:
            s.state("zoomed")
        except Exception:
            try:
                s.attributes("-zoomed", True)
            except Exception:
                pass

    def _set_icon(s):
        try:
            s._ico = ImageTk.PhotoImage(make_logo(64))
            s.iconphoto(True, s._ico)
        except Exception:
            pass

    def clear(s):
        for w in s.winfo_children():
            w.destroy()

    def load_demo(s):
        if messagebox.askyesno("Data Demo", "Isi aplikasi dengan data obat & layanan, dokter, pasien, kunjungan, dan transaksi 45 hari terakhir?\n(Data yang sudah ada tidak dihapus.)"):
            s.config(cursor="watch")
            s.update_idletasks()
            s.db.seed_demo()
            s.config(cursor="")
            s.cart.clear()
            s.ctx.clear()
            s.show(s.cur if s.user else "dash")

    def refresh(s):
        s.show(s.cur)

    def logout(s):
        if messagebox.askyesno("Logout", "Yakin ingin keluar dari aplikasi?"):
            s.cart.clear()
            s.ctx.clear()
            s.show_login()

    # ---- login
    def show_login(s):
        s.clear()
        s.user = None
        s.unbind("<F2>")
        s.grid_columnconfigure(1, weight=0)
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(0, weight=1)
        cv = tk.Canvas(s, highlightthickness=0, bd=0, bg="#040E24")
        cv.grid(row=0, column=0, sticky="nsew")
        sc = scale_of(s)
        FW, FH = int(350 * sc), int(60 * sc)
        s._lgp = ImageTk.PhotoImage(make_logo(int(170 * sc)))
        s._feat = ImageTk.PhotoImage(make_feat_card(FW, FH, sc))
        s._fbg = None
        bg_id = cv.create_image(0, 0, anchor="nw")
        logo_id = cv.create_image(0, 0, image=s._lgp)
        app_id = cv.create_text(0, 0, text=APP_NAME, fill="white", font=("Segoe UI", 30, "bold"))
        desc_id = cv.create_text(0, 0, fill="#A9C8F5", font=("Segoe UI", 12), justify="center", text="Aplikasi Klinik & Apotek\nKasir Obat • Antrean • Rekam Medis")
        feats, s._ficons = [], []
        for ic, ti, de, c1, c2 in [("💊", "Kasir Apotek & Tebus Resep", "Obat keras, alergi & kedaluwarsa terpantau", (37, 99, 235), (34, 190, 110)),
                                   ("🏷", "Resi, Etiket & Resep Cetak", "Thermal 58/80 mm, A5, surat sakit", (255, 182, 39), (255, 107, 87)),
                                   ("🩺", "Antrean, Rekam Medis & Laporan", "Dashboard grafik, ekspor Excel / PDF / CSV", (108, 140, 255), (176, 124, 255))]:
            dsc = ImageTk.PhotoImage(make_icon_disc(int(38 * sc), c1, c2))
            s._ficons.append(dsc)
            feats.append((cv.create_image(0, 0, image=s._feat), cv.create_image(0, 0, image=dsc), cv.create_text(0, 0, text=ic, font=("Segoe UI Emoji", 12), fill="white"),
                          cv.create_text(0, 0, text=ti, anchor="w", fill="white", font=("Segoe UI", 11, "bold")),
                          cv.create_text(0, 0, text=de, anchor="w", fill="#A9C8F5", font=("Segoe UI", 9))))
        foot_id = cv.create_text(0, 0, text=f"© {dt.date.today().year} {APP_NAME}  •  Klinik & Apotek", fill="#7FA0D6", font=("Segoe UI", 9))
        CARDBG = "#0E2A55"
        fc = ctk.CTkFrame(cv, fg_color=CARDBG, bg_color="#12407F", corner_radius=22, border_width=1, border_color="#2A5DA8", width=390, height=470)
        fc.pack_propagate(False)
        card_win = cv.create_window(0, 0, window=fc)
        ctk.CTkLabel(fc, text="Selamat Datang", font=F(22, True), text_color="white").pack(pady=(30, 2))
        ctk.CTkLabel(fc, text="Masuk untuk melayani pasien", font=F(12), text_color="#A9C8F5").pack(pady=(0, 16))
        u, p = tk.StringVar(), tk.StringVar()
        ek = dict(height=44, corner_radius=12, fg_color="#081C3F", border_color="#2F69B8", text_color="white", font=F(13), width=300)
        ctk.CTkLabel(fc, text="Username", font=F(11, True), text_color="#A9C8F5").pack(anchor="w", padx=45)
        ue = ctk.CTkEntry(fc, textvariable=u, **ek)
        ue.pack(pady=(2, 8))
        ctk.CTkLabel(fc, text="Password", font=F(11, True), text_color="#A9C8F5").pack(anchor="w", padx=45)
        pw = ctk.CTkFrame(fc, fg_color="transparent")
        pw.pack(pady=(2, 5))
        pe = ctk.CTkEntry(pw, textvariable=p, show="•", **{**ek, "width": 300})
        pe.pack()
        vis = {"v": False}

        def eye():
            vis["v"] = not vis["v"]
            pe.configure(show="" if vis["v"] else "•")
        ctk.CTkButton(pw, text="👁", width=30, height=30, fg_color="transparent", hover_color="#2A5DA8", text_color="#A9C8F5", command=eye, font=F(13)).place(relx=1.0, x=-6, rely=.5, anchor="e")
        msg = ctk.CTkLabel(fc, text="", font=F(11, True), text_color="#FFB8B8")
        msg.pack(pady=(6, 0))

        def go(_=None):
            if s.fails >= 5:
                return msg.configure(text="Terlalu banyak percobaan. Tunggu 30 detik.")
            r = s.db.login(u.get(), p.get())
            if r:
                s.user, s.fails = r, 0
                s.cur = "dash"
                s.show_main()
            else:
                s.fails += 1
                msg.configure(text="⚠ Username atau password salah.")
                if s.fails >= 5:
                    s.after(30000, lambda: setattr(s, "fails", 0))
        ue.bind("<Return>", go)
        pe.bind("<Return>", go)
        GBtn(fc, "Masuk  →", go, w=300, h=46, size=13, bg=CARDBG).pack(pady=(10, 8))
        ctk.CTkLabel(fc, text="admin/admin123  •  kasir/kasir123  •  dokter/dokter123", font=F(10), text_color="#7FA0D6").pack(pady=(4, 0))
        pos = {"cx": 0, "ly": 0}

        def layout(_=None):
            w, h = cv.winfo_width(), cv.winfo_height()
            if w < 50 or h < 50:
                return
            cx = max(w * .72, w - 195 * sc - 50 * sc)
            lx = max(min(w * .27, cx - 195 * sc - 240 * sc), FW / 2 + 30 * sc)
            cy = h / 2
            pos["cx"], pos["ly"] = lx, cy - 170 * sc
            cv.coords(app_id, lx, cy - 50 * sc)
            cv.coords(desc_id, lx, cy - 4 * sc)
            for i, (cd, dsc, ic, ti, de) in enumerate(feats):
                y, x0 = cy + (58 + i * 72) * sc, lx - FW / 2
                cv.coords(cd, lx, y)
                cv.coords(dsc, x0 + 34 * sc, y)
                cv.coords(ic, x0 + 34 * sc, y)
                cv.coords(ti, x0 + 66 * sc, y - 10 * sc)
                cv.coords(de, x0 + 66 * sc, y + 10 * sc)
            cv.coords(foot_id, w / 2, h - 22 * sc)
            cv.coords(card_win, cx, cy)
            if s._fbg is None or s._fbg[0] != (w, h):
                s._pend = getattr(s, "_pend", None)
                if s._pend:
                    cv.after_cancel(s._pend)
                s._pend = cv.after(120, lambda: draw_bg(w, h))

        def draw_bg(w, h):
            if not cv.winfo_exists():
                return
            im = ImageTk.PhotoImage(make_bg(w, h))
            s._fbg = ((w, h), im)
            cv.itemconfigure(bg_id, image=im)
            cv.tag_lower(bg_id)
        cv.bind("<Configure>", layout)

        def float_logo(t=0.0):
            if not cv.winfo_exists():
                return
            cv.coords(logo_id, pos["cx"], pos["ly"] + 8 * math.sin(t))
            cv.after(33, lambda: float_logo(t + .12))
        float_logo()
        ue.focus_set()

    # ---- main
    def show_main(s):
        s.clear()
        s.grid_columnconfigure(0, weight=0)
        s.grid_columnconfigure(1, weight=1)
        s.grid_rowconfigure(0, weight=1)
        role = s.user["role"]
        s.nav_items = [n for n in s.NAV if role in n[4]]
        sb = ctk.CTkFrame(s, fg_color=SIDE, width=240, corner_radius=0)
        sb.grid(row=0, column=0, sticky="ns")
        sb.pack_propagate(False)
        s.logo_img = ctk.CTkImage(make_logo(160), size=(44, 44))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=18, pady=(20, 14))
        ctk.CTkLabel(hd, image=s.logo_img, text="").pack(side="left")
        tb = ctk.CTkFrame(hd, fg_color="transparent")
        tb.pack(side="left", padx=10)
        ctk.CTkLabel(tb, text=APP_NAME, font=F(17, True), text_color="white").pack(anchor="w")
        ctk.CTkLabel(tb, text="Klinik & Apotek", font=F(10), text_color="#8FB6F0").pack(anchor="w")
        ctk.CTkLabel(sb, text="MENU", font=F(10, True), text_color="#6B8FCB").pack(anchor="w", padx=22, pady=(0, 6))
        s.navb = {}
        for key, label, _, _, _ in s.nav_items:
            b = GBtn(sb, label, lambda k=key: s.show(k), w=212, h=36, size=12, kind="nav", anchor="w", bg=SIDE)
            b.pack(padx=14, pady=2)
            s.navb[key] = b
        ctk.CTkFrame(sb, height=1, fg_color="#2A5DA8").pack(fill="x", padx=20, pady=8)
        GBtn(sb, "⏻  Logout", s.logout, w=212, h=36, size=12, kind="logout", anchor="w", bg=SIDE).pack(padx=14, pady=2)
        ctk.CTkFrame(sb, fg_color="transparent").pack(expand=True)
        chip = ctk.CTkFrame(sb, fg_color="#163E75", corner_radius=12)
        chip.pack(fill="x", padx=14, pady=(0, 16))
        ctk.CTkLabel(chip, text=f"👤  {s.user['nama']}", font=F(12, True), text_color="white").pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(chip, text={"Admin": "Pemilik / Admin", "Kasir": "Apoteker / Kasir", "Dokter": "Dokter"}[role] + ("" if role == "Dokter" else "  •  F2 = Kasir"), font=F(10), text_color="#8FB6F0").pack(anchor="w", padx=14, pady=(0, 10))
        main = ctk.CTkFrame(s, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=18, pady=14)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        s.head = ctk.CTkLabel(main, text="", font=F(22, True), text_color=TEXT)
        s.head.grid(row=0, column=0, sticky="w", pady=(0, 10))
        hr = ctk.CTkFrame(main, fg_color="transparent")
        hr.grid(row=0, column=0, sticky="e", pady=(0, 10))
        s.clock = ctk.CTkLabel(hr, text="", font=F(11, True), text_color=PRI_D, fg_color="#E3EEFF", corner_radius=15, height=30)
        s.clock.pack(side="left", ipadx=12)
        s.tick()
        s.body = ctk.CTkFrame(main, fg_color=BG)
        s.body.grid(row=1, column=0, sticky="nsew")
        s.body.grid_columnconfigure(0, weight=1)
        s.body.grid_rowconfigure(0, weight=1)
        s.bind("<F2>", lambda e: s.show("kasir"))
        s.show("dash")

    def tick(s):
        try:
            if s.clock.winfo_exists():
                s.clock.configure(text=f"🕒  {hari_id()}  •  {dt.datetime.now():%H:%M:%S}")
                s.after(1000, s.tick)
        except Exception:
            pass

    def show(s, key):
        if key not in s.navb:
            key = "dash"
        s.cur = key
        for w in s.body.winfo_children():
            w.destroy()
        for k, b in s.navb.items():
            b.set_active(k == key)
        _, _, cls, title, _ = next(n for n in s.nav_items if n[0] == key)
        s.head.configure(text=title)
        pg = cls(s, s.body)
        pg.place(x=0, y=18, relwidth=1, relheight=1)
        s._slide(pg, 18)


if __name__ == "__main__":
    App().mainloop()

