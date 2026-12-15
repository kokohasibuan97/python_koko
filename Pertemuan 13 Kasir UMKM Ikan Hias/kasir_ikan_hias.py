#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, sys, json, math, sqlite3, hashlib, secrets, random, shutil, tempfile, subprocess, textwrap, \
    datetime as dt
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import tkinter.font as tkfont
import re

try:
    import numpy as np
    import pandas as pd
    import customtkinter as ctk
    import matplotlib
    matplotlib.use("TkAgg")
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    from matplotlib.ticker import FuncFormatter
    from PIL import Image, ImageDraw, ImageTk, ImageFilter, ImageChops
except ImportError as e:
    print("Pustaka belum lengkap:", e)
    print("Jalankan: pip install customtkinter pandas numpy matplotlib openpyxl pillow")
    sys.exit(1)

APP_NAME = "AquaKasir Pro"
APP_SUB = "Kasir UMKM Ikan Hias"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "aquakasir.db")

# ------------------------------------------------------------------ PALET OCEAN
# Aqua teal -> emerald (gradasi utama), aksen coral & amber, sidebar deep ocean
BG, CARD, BORDER = "#F1F8F9", "#FFFFFF", "#D6EBEE"
PRI, PRI_D, PRI_L = "#0891B2", "#0E7490", "#E0F7FA"          # aqua / cyan
ACC, CORAL, AMBER, ROSE = "#10B981", "#FF6B4A", "#F5A524", "#E5487A"
TEXT, MUTED, SIDE = "#0F2A33", "#5F7A84", "#06262F"
NAV_TXT, NAV_HOVER = "#B4E4EA", "#0B3E4C"
TEAL_D = "#0B5D6B"
A_RGB, B_RGB = (6, 182, 212), (16, 185, 129)                  # cyan -> emerald
NUMRE = re.compile(r"^(Rp\s)?[\s\d\.,\-\+%]*$")


def lerp_hex(t, a=A_RGB, b=B_RGB):
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


ctk.set_appearance_mode("light")
try:                                                       # bingkai kolom isian lebih lembut & selaras tema
    _T = ctk.ThemeManager.theme
    _T["CTkEntry"]["border_color"] = ["#A9D6DE", "#A9D6DE"]
    _T["CTkEntry"]["fg_color"] = ["#FFFFFF", "#FFFFFF"]
except Exception:
    pass


def _grad(w, h, c1, c2, dx=1.0, dy=1.0):
    t = (np.add.outer(np.arange(h) * dy, np.arange(w) * dx) / max(1, (h - 1) * dy + (w - 1) * dx))[..., None]
    return Image.fromarray((np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)).convert("RGBA")


def _grad3(w, h, stops):
    tt = np.add.outer(np.arange(h), np.arange(w)) / max(1, (h - 1) + (w - 1))
    xs = np.linspace(0, 1, len(stops))
    ch = [np.interp(tt, xs, [s_[c] for s_ in stops]) for c in range(3)]
    return Image.fromarray(np.stack(ch, -1).astype(np.uint8)).convert("RGBA")


# ------------------------------------------------------------------ LOGO IKAN
def _fish_mask(S, cx, cy, U):
    """Siluet ikan hias (menghadap kanan) sebagai mask L."""
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    P = lambda pts: [(cx + x * U, cy + y * U) for x, y in pts]
    d.polygon(P([(-.30, 0), (-.64, -.27), (-.53, 0), (-.64, .27)]), fill=255)            # ekor
    d.polygon(P([(-.20, -.15), (-.02, -.38), (.22, -.17)]), fill=255)                    # sirip punggung
    d.polygon(P([(-.08, .15), (.06, .34), (.20, .15)]), fill=255)                        # sirip perut
    d.ellipse([cx - .42 * U, cy - .23 * U, cx + .46 * U, cy + .23 * U], fill=255)        # badan
    return m


def make_logo(size=256):
    """Logo: squircle gradasi aqua-emerald, ombak, ikan hias coral bergaya stiker, gelembung."""
    S = size * 4
    im = _grad(S, S, (6, 182, 212), (5, 150, 105))
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)
    for x0, x1, a in [(.02, .22, 50), (.28, .33, 38)]:
        o.polygon([(x0 * S, 0), (x1 * S, 0), ((x1 - .55) * S, S), ((x0 - .55) * S, S)], fill=(255, 255, 255, a))
    # ombak bawah
    xs = np.linspace(0, S, 80)
    for base, amp, ph, col in [(.84, .028, 0.0, (255, 255, 255, 60)), (.90, .03, 1.7, (4, 60, 75, 110))]:
        pts = [(x, base * S + amp * S * math.sin(x / S * 6.5 + ph)) for x in xs]
        o.polygon(pts + [(S, S), (0, S)], fill=col)
    im = Image.alpha_composite(im, ov)
    # ikan: outline putih (dilasi mask) lalu badan gradasi coral
    cx, cy, U = .55 * S, .46 * S, .60 * S
    fm = _fish_mask(S, cx, cy, U)
    halo = fm.filter(ImageFilter.GaussianBlur(S * .012)).point(lambda v: 255 if v > 8 else 0)
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    sh.paste((4, 50, 64, 110), (0, int(S * .016)), halo)
    im = Image.alpha_composite(im, sh)
    wh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    wh.paste((255, 255, 255, 255), (0, 0), halo)
    im = Image.alpha_composite(im, wh)
    im.paste(_grad(S, S, (255, 190, 70), (255, 84, 84), .5, 1.0), (0, 0), fm)
    d = ImageDraw.Draw(im, "RGBA")
    # kilap & belang koi
    d.ellipse([cx - .26 * U, cy - .20 * U, cx + .10 * U, cy - .13 * U], fill=(255, 255, 255, 60))
    for bx, wd in ((-.20, .05), (-.04, .04)):
        d.ellipse([cx + bx * U - wd * U, cy - .06 * U, cx + bx * U + wd * U, cy + .17 * U], fill=(255, 255, 255, 135))
    # mata & insang
    ex, ey, er = cx + .28 * U, cy - .06 * U, .062 * U
    d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(255, 255, 255, 255))
    pr = er * .52
    d.ellipse([ex - pr * .7, ey - pr, ex + pr * 1.3, ey + pr], fill=(6, 38, 47, 255))
    d.arc([cx + .06 * U, cy - .17 * U, cx + .24 * U, cy + .17 * U], 100, 260, fill=(255, 255, 255, 190),
          width=max(2, int(S * .008)))
    # gelembung
    lw = max(2, int(S * .010))
    for bx, by, br in [(.84, .20, .045), (.73, .10, .028), (.90, .34, .022)]:
        d.ellipse([(bx - br) * S, (by - br) * S, (bx + br) * S, (by + br) * S], outline=(255, 255, 255, 235), width=lw)
        d.ellipse([(bx - br * .45) * S, (by - br * .55) * S, (bx - br * .1) * S, (by - br * .2) * S],
                  fill=(255, 255, 255, 220))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .26), fill=255)
    im.putalpha(m)
    return im.resize((size, size), Image.LANCZOS)


OCEAN_STOPS = [(3, 105, 161), (8, 145, 178), (20, 184, 166)]      # biru laut -> aqua -> teal
FLD_N, FLD_F = "#06303B", "#0B4555"


def make_neon_bg(w, h):
    """Latar login: air laut dalam -> turquoise, berkas cahaya dari permukaan, cahaya warna-warni, ombak, pil neon."""
    w, h = max(200, int(w)), max(200, int(h))
    t = np.clip(np.linspace(0, 1, h)[:, None] + (np.arange(w) / w * .18)[None, :], 0, 1)
    xs = [0, .38, .78, 1]
    stops = [(2, 10, 36), (4, 44, 98), (0, 118, 150), (22, 196, 176)]
    im = Image.fromarray(np.stack([np.interp(t, xs, [c[k] for c in stops]) for k in range(3)], -1).astype(np.uint8)).convert("RGBA")
    u = min(w, h)
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    for cx, cy, r, col in [(.08, .95, .40, (0, 235, 230, 125)), (.94, .06, .34, (255, 107, 110, 105)),
                           (.06, .08, .26, (236, 72, 153, 70)), (.52, .52, .40, (60, 120, 255, 45)),
                           (.90, .92, .26, (52, 211, 153, 90))]:
        gd.ellipse([cx * w - r * u, cy * h - r * u, cx * w + r * u, cy * h + r * u], fill=col)
    im = Image.alpha_composite(im, gl.filter(ImageFilter.GaussianBlur(u * .13)))
    rays = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for x0, wd, a in [(.05, .05, 26), (.20, .09, 20), (.38, .05, 30), (.55, .12, 18), (.72, .06, 26), (.88, .08, 20)]:
        rd.polygon([(x0 * w, 0), ((x0 + wd) * w, 0), ((x0 + wd) * w + h * .55, h), (x0 * w + h * .30, h)],
                   fill=(210, 255, 255, a))
    im = Image.alpha_composite(im, rays.filter(ImageFilter.GaussianBlur(max(4, u * .02))))
    wv = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    wd_ = ImageDraw.Draw(wv)
    xx = np.linspace(0, w, 90)
    for base, amp, ph, col in [(.90, .018, 0.0, (255, 255, 255, 22)), (.94, .02, 1.9, (0, 60, 80, 90)),
                               (.97, .015, 3.4, (0, 30, 50, 120))]:
        wd_.polygon([(x, base * h + amp * h * math.sin(x / w * 7 + ph)) for x in xx] + [(w, h), (0, h)], fill=col)
    im = Image.alpha_composite(im, wv)

    S = 2
    ov = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    U = u * S

    def tr(c, x, y):
        return (x * U, y * U) if c == 0 else (w * S - x * U, h * S - y * U)

    def paste_grad(mask, c1, c2):
        bb = mask.getbbox()
        if bb:
            ov.paste(_grad(bb[2] - bb[0], bb[3] - bb[1], c1, c2), (bb[0], bb[1]), mask.crop(bb))

    def pill(c, p0, p1, wd, c1, c2):
        a, b, r = tr(c, *p0), tr(c, *p1), wd * U / 2
        m = Image.new("L", ov.size, 0)
        md = ImageDraw.Draw(m)
        md.line([a, b], fill=255, width=int(wd * U))
        for q in (a, b):
            md.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=255)
        paste_grad(m, c1, c2)

    for c in (0, 1):
        od.polygon([tr(c, 0, 0), tr(c, .42, 0), tr(c, 0, .42)], fill=(255, 255, 255, 14))
        pill(c, (-.02, .66), (.30, .34), .08, (34, 211, 238), (52, 211, 153))
        pill(c, (-.02, .53), (.12, .39), .045, (255, 140, 90), (251, 191, 36))
    ov = ov.resize((w, h), Image.LANCZOS)
    return Image.alpha_composite(im, ov).convert("RGB")


def make_neon_card(w, h, sc=1.0):
    """Kartu form: gradasi cyan-teal-emerald, cahaya, bingkai kaca, logo di cakram gelap."""
    pad = int(40 * sc)
    W, H = w + pad * 2, h + pad * 2
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([pad, pad + int(14 * sc), pad + w, pad + h + int(14 * sc)],
                                         radius=int(28 * sc), fill=(34, 211, 238, 160))
    out = Image.alpha_composite(out, gl.filter(ImageFilter.GaussianBlur(24 * sc)))
    cd = _grad3(w, h, OCEAN_STOPS)
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    for x0, x1, a in [(.05, .30, 26), (.40, .47, 20), (.62, .98, 14)]:
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w - h * .6, h), (x0 * w - h * .6, h)], fill=(255, 255, 255, a))
    cd = Image.alpha_composite(cd, st)
    d2 = ImageDraw.Draw(cd)
    cx, cy = w // 2, int(70 * sc)
    for rr, col in [(int(48 * sc), (255, 255, 255, 70)), (int(44 * sc), (4, 30, 40, 255))]:
        d2.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=col)
    lg = make_logo(int(64 * sc))
    cd.alpha_composite(lg, (cx - lg.width // 2, cy - lg.height // 2))
    d2.rounded_rectangle([1, 1, w - 2, h - 2], radius=int(28 * sc), outline=(255, 255, 255, 80), width=2)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(28 * sc), fill=255)
    cd.putalpha(m)
    out.alpha_composite(cd, (pad, pad))
    return out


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
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + 4 * sc, pad + w, pad + h + 4 * sc], radius=int(16 * sc),
                                         fill=(0, 0, 0, 90))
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


def make_bubble(size):
    """Gelembung air transparan: cincin, isi bening, kilau."""
    S = max(8, int(size)) * 4
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, S - 3, S - 3], fill=(200, 245, 255, 22), outline=(220, 250, 255, 170), width=max(2, S // 22))
    d.arc([S * .12, S * .12, S * .88, S * .88], 200, 290, fill=(255, 255, 255, 190), width=max(2, S // 16))
    d.ellipse([S * .24, S * .20, S * .38, S * .32], fill=(255, 255, 255, 215))
    return im.resize((int(size), int(size)), Image.LANCZOS)


def make_fish_sil(size, color, flip=False):
    """Siluet ikan transparan untuk hiasan latar login."""
    S = int(size) * 3
    m = _fish_mask(S, S * .56, S * .5, S * .82)
    img = Image.new("RGBA", (S, S), tuple(color[:3]) + (0,))
    img.putalpha(m.point(lambda v: v * color[3] // 255))
    img = img.resize((int(size), int(size)), Image.LANCZOS)
    return img.transpose(Image.FLIP_LEFT_RIGHT) if flip else img


_RANK_IMG = {}
_RANK_PAL = {1: ((255, 205, 70), (240, 130, 15)),
             2: ((214, 222, 235), (116, 130, 154)),
             3: ((232, 164, 108), (168, 88, 36))}


def rank_badge(rk, total, size=40):
    """Badge peringkat: top 3 emas/perak/perunggu, lainnya gradasi aqua -> emerald."""
    t = min(1.0, rk / max(10, total))
    key = (rk if rk <= 3 else round(t, 2), size)
    if key in _RANK_IMG:
        return _RANK_IMG[key]
    c1, c2 = _RANK_PAL.get(rk, (A_RGB, B_RGB))
    if rk > 3:
        mix = tuple(int(A_RGB[i] + (B_RGB[i] - A_RGB[i]) * t) for i in range(3))
        c1, c2 = mix, tuple(max(0, v - 35) for v in mix)
    S = 4
    W = size * S
    out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ring = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([0, 0, W - 1, W - 1], fill=tuple(c1) + (60,))
    out = Image.alpha_composite(out, ring)
    pad = int(W * 0.09)
    d = W - pad * 2
    disc = _grad(d, d, c1, c2)
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    disc.putalpha(m)
    gl = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    ImageDraw.Draw(gl).ellipse([int(d * .12), int(d * .04), int(d * .88), int(d * .55)], fill=(255, 255, 255, 55))
    disc = Image.alpha_composite(disc, gl)
    disc.putalpha(m)
    out.alpha_composite(disc, (pad, pad))
    ImageDraw.Draw(out).ellipse([pad, pad, pad + d - 1, pad + d - 1], outline=(255, 255, 255, 150), width=max(1, S))
    im = ctk.CTkImage(light_image=out.resize((size, size), Image.LANCZOS), size=(size, size))
    _RANK_IMG[key] = im
    return im


def F(size=12, bold=False):
    return ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


# ------------------------------------------------------------------ FORMAT
def rp(v):
    try:
        return "Rp " + f"{int(round(float(v))):,}".replace(",", ".")
    except Exception:
        return "Rp 0"


def num_id(v):
    """Angka tanpa 'Rp' dengan pemisah titik."""
    return f"{int(round(float(v))):,}".replace(",", ".")


def parse_num(txt, default=0):
    d = re.sub(r"[^\d]", "", str(txt or ""))
    return int(d) if d else default


def kfmt(v):
    v = float(v)
    a = abs(v)
    if a >= 1e9:
        return f"{v / 1e9:.1f}M".replace(".0M", "M")
    if a >= 1e6:
        return f"{v / 1e6:.1f}jt".replace(".0jt", "jt")
    if a >= 1e3:
        return f"{v / 1e3:.0f}rb"
    return f"{v:.0f}"


def fmt_dt(s, f="%d/%m/%Y %H:%M"):
    try:
        return dt.datetime.fromisoformat(str(s)).strftime(f)
    except Exception:
        return str(s)


def short(n, k=12):
    n = str(n)
    return n if len(n) <= k else n[:k - 1] + "…"


# ------------------------------------------------------------------ DATABASE
KATEGORI = ["Ikan Hias", "Pakan", "Aquarium & Alat", "Perawatan & Dekor"]
SATUAN = ["ekor", "pasang", "pcs", "pak", "botol", "porsi", "meter", "kg", "set"]
METODE = ["Tunai", "Transfer", "QRIS"]
BIAYA = ["Operasional", "Pakan & Stok Kultur", "Listrik & Air", "Gaji", "Sewa", "Transport", "Peralatan", "Lainnya"]
PROD_COLS = ["kode", "nama", "kategori", "satuan", "harga_beli", "harga_jual", "stok", "stok_min"]


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


class DB:
    DEF_SET = {"toko": "Aqua Koi Corner", "alamat": "Jl. Raya Mina No. 8, Kota Anda", "telp": "0812-3456-7890",
               "footer": "Terima kasih! Ikan sehat, hati senang.", "pajak": "0", "kertas": "80", "prefix": "INV"}

    def __init__(s, path=DB_PATH):
        s.path = path
        s.c = sqlite3.connect(path)
        s.c.row_factory = sqlite3.Row
        s.c.executescript("""
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt TEXT, pw TEXT, nama TEXT, role TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS produk(id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE, nama TEXT,
            kategori TEXT, satuan TEXT, harga_beli REAL, harga_jual REAL, stok INTEGER, stok_min INTEGER,
            aktif INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS pelanggan(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, hp TEXT, alamat TEXT);
        CREATE TABLE IF NOT EXISTS transaksi(id INTEGER PRIMARY KEY AUTOINCREMENT, no TEXT UNIQUE, tgl TEXT,
            kasir TEXT, pelanggan TEXT, subtotal REAL, diskon REAL, pajak REAL, total REAL, bayar REAL,
            kembali REAL, metode TEXT, status TEXT DEFAULT 'Selesai', catatan TEXT);
        CREATE TABLE IF NOT EXISTS transaksi_item(id INTEGER PRIMARY KEY AUTOINCREMENT, trx_id INTEGER,
            produk_id INTEGER, kode TEXT, nama TEXT, qty INTEGER, harga REAL, harga_beli REAL, subtotal REAL);
        CREATE TABLE IF NOT EXISTS stok_log(id INTEGER PRIMARY KEY AUTOINCREMENT, tgl TEXT, produk_id INTEGER,
            jumlah INTEGER, ket TEXT);
        CREATE TABLE IF NOT EXISTS pengeluaran(id INTEGER PRIMARY KEY AUTOINCREMENT, tgl TEXT, kategori TEXT,
            ket TEXT, jumlah REAL);
        CREATE INDEX IF NOT EXISTS ix_trx_tgl ON transaksi(tgl);
        CREATE INDEX IF NOT EXISTS ix_item_trx ON transaksi_item(trx_id);
        """)
        if not s.all("SELECT 1 FROM users"):
            salt = secrets.token_hex(16)
            s.q("INSERT INTO users VALUES(?,?,?,?,?)", ("admin", salt, hash_pw("admin123", salt), "Administrator", "admin"))
        for k, v in s.DEF_SET.items():
            s.q("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))

    # ---- dasar
    def q(s, sql, p=()):
        cur = s.c.execute(sql, p)
        s.c.commit()
        return cur

    def all(s, sql, p=()):
        return [dict(r) for r in s.c.execute(sql, p).fetchall()]

    def one(s, sql, p=()):
        r = s.c.execute(sql, p).fetchone()
        return dict(r) if r else None

    # ---- pengaturan & user
    def settings(s):
        d = {r["k"]: r["v"] for r in s.all("SELECT * FROM settings")}
        for k, v in s.DEF_SET.items():
            d.setdefault(k, v)
        try:
            pajak = float(str(d["pajak"]).replace(",", "."))
        except ValueError:
            pajak = 0.0
        return {"toko": d["toko"], "alamat": d["alamat"], "telp": d["telp"], "footer": d["footer"],
                "pajak": pajak, "kertas": 58 if str(d["kertas"]) == "58" else 80, "prefix": d["prefix"] or "INV"}

    def set(s, k, v):
        s.q("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))

    def login(s, u, p):
        r = s.all("SELECT * FROM users WHERE username=?", (u.strip(),))
        if r and secrets.compare_digest(r[0]["pw"], hash_pw(p, r[0]["salt"])):
            return r[0]
        return None

    def change_pw(s, user, new):
        salt = secrets.token_hex(16)
        s.q("UPDATE users SET salt=?, pw=? WHERE username=?", (salt, hash_pw(new, salt), user))

    def add_user(s, username, pw, nama, role):
        salt = secrets.token_hex(16)
        s.q("INSERT INTO users VALUES(?,?,?,?,?)", (username.strip(), salt, hash_pw(pw, salt), nama.strip(), role))

    def users(s):
        return s.all("SELECT username, nama, role FROM users ORDER BY username")

    def del_user(s, username):
        s.q("DELETE FROM users WHERE username=?", (username,))

    # ---- produk
    def products(s, q="", kat=None, aktif=True):
        sql, p = "SELECT * FROM produk WHERE aktif=1" if aktif else "SELECT * FROM produk WHERE 1=1", []
        if q:
            sql += " AND (kode LIKE ? OR nama LIKE ?)"
            p += [f"%{q}%", f"%{q}%"]
        if kat and kat != "Semua Kategori":
            sql += " AND kategori=?"
            p.append(kat)
        return s.all(sql + " ORDER BY kategori, nama", p)

    def next_kode(s, kat):
        pre = {"Ikan Hias": "IKN", "Pakan": "PKN", "Aquarium & Alat": "ALT", "Perawatan & Dekor": "RWT"}.get(kat, "BRG")
        n = 1
        for r in s.all("SELECT kode FROM produk WHERE kode LIKE ?", (pre + "-%",)):
            try:
                n = max(n, int(r["kode"].split("-")[1]) + 1)
            except (ValueError, IndexError):
                pass
        return f"{pre}-{n:03d}"

    def upsert_product(s, d, id_=None):
        vals = [d[c] for c in PROD_COLS]
        if id_:
            s.q("UPDATE produk SET " + ",".join(f"{c}=?" for c in PROD_COLS) + " WHERE id=?", vals + [id_])
        else:
            s.q("INSERT INTO produk(" + ",".join(PROD_COLS) + ",aktif) VALUES(" + ",".join("?" * len(PROD_COLS)) +
                ",1) ON CONFLICT(kode) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in PROD_COLS[1:]) +
                ", aktif=1", vals)

    def delete_product(s, id_):
        r = s.one("SELECT kode FROM produk WHERE id=?", (id_,))
        if not r:
            return
        if s.one("SELECT 1 AS x FROM transaksi_item WHERE produk_id=?", (id_,)):      # punya riwayat -> arsipkan
            s.q("UPDATE produk SET aktif=0, kode=? WHERE id=?", (f"{r['kode']}#arsip{id_}", id_))
        else:
            s.q("DELETE FROM produk WHERE id=?", (id_,))

    def add_stock(s, id_, jumlah, ket="Stok masuk"):
        s.q("UPDATE produk SET stok = MAX(0, stok + ?) WHERE id=?", (jumlah, id_))
        s.q("INSERT INTO stok_log(tgl,produk_id,jumlah,ket) VALUES(?,?,?,?)",
            (dt.datetime.now().isoformat(sep=" ", timespec="seconds"), id_, jumlah, ket))

    def low_stock(s, n=None):
        sql = "SELECT * FROM produk WHERE aktif=1 AND stok<=stok_min ORDER BY (stok*1.0/MAX(stok_min,1)), nama"
        return s.all(sql + (f" LIMIT {int(n)}" if n else ""))

    # ---- pelanggan
    def customers(s):
        return s.all("""SELECT p.*, COUNT(t.id) AS jml, COALESCE(SUM(t.total),0) AS belanja FROM pelanggan p
                        LEFT JOIN transaksi t ON t.pelanggan=p.nama AND t.status='Selesai'
                        GROUP BY p.id ORDER BY p.nama""")

    def upsert_customer(s, d, id_=None):
        if id_:
            s.q("UPDATE pelanggan SET nama=?, hp=?, alamat=? WHERE id=?", (d["nama"], d["hp"], d["alamat"], id_))
        else:
            s.q("INSERT INTO pelanggan(nama,hp,alamat) VALUES(?,?,?)", (d["nama"], d["hp"], d["alamat"]))

    # ---- transaksi
    def next_no(s, now):
        pre = s.settings()["prefix"]
        base = f"{pre}-{now:%y%m%d}-"
        n = (s.one("SELECT COUNT(*) AS n FROM transaksi WHERE no LIKE ?", (base + "%",)) or {"n": 0})["n"] + 1
        while s.one("SELECT 1 AS x FROM transaksi WHERE no=?", (f"{base}{n:04d}",)):
            n += 1
        return f"{base}{n:04d}"

    def create_sale(s, items, subtotal, diskon, pajak, total, bayar, metode, pelanggan, kasir, catatan=""):
        """items: [{id, qty, harga}]. Atomik: cek stok, simpan transaksi, kurangi stok."""
        if not items:
            raise ValueError("Keranjang masih kosong.")
        cur = s.c.cursor()
        try:
            rows = []
            for it in items:
                r = cur.execute("SELECT * FROM produk WHERE id=?", (it["id"],)).fetchone()
                if not r or not r["aktif"]:
                    raise ValueError("Produk tidak ditemukan / sudah dinonaktifkan.")
                if r["stok"] < it["qty"]:
                    raise ValueError(f"Stok '{r['nama']}' tidak cukup (sisa {r['stok']}).")
                rows.append((it, r))
            now = dt.datetime.now()
            no = s.next_no(now)
            cur.execute("""INSERT INTO transaksi(no,tgl,kasir,pelanggan,subtotal,diskon,pajak,total,bayar,kembali,
                           metode,status,catatan) VALUES(?,?,?,?,?,?,?,?,?,?,?,'Selesai',?)""",
                        (no, now.isoformat(sep=" ", timespec="seconds"), kasir, pelanggan, subtotal, diskon, pajak,
                         total, bayar, max(0, bayar - total), metode, catatan))
            tid = cur.lastrowid
            for it, r in rows:
                cur.execute("""INSERT INTO transaksi_item(trx_id,produk_id,kode,nama,qty,harga,harga_beli,subtotal)
                               VALUES(?,?,?,?,?,?,?,?)""",
                            (tid, r["id"], r["kode"], r["nama"], it["qty"], it["harga"], r["harga_beli"],
                             it["qty"] * it["harga"]))
                cur.execute("UPDATE produk SET stok = stok - ? WHERE id=?", (it["qty"], r["id"]))
            s.c.commit()
            return tid
        except Exception:
            s.c.rollback()
            raise

    def void_sale(s, id_):
        t = s.one("SELECT * FROM transaksi WHERE id=?", (id_,))
        if not t or t["status"] == "Batal":
            return False
        for it in s.all("SELECT * FROM transaksi_item WHERE trx_id=?", (id_,)):
            s.c.execute("UPDATE produk SET stok = stok + ? WHERE id=?", (it["qty"], it["produk_id"]))
        s.c.execute("UPDATE transaksi SET status='Batal' WHERE id=?", (id_,))
        s.c.commit()
        return True

    def trx(s, id_):
        t = s.one("SELECT * FROM transaksi WHERE id=?", (id_,))
        return t, (s.all("SELECT * FROM transaksi_item WHERE trx_id=? ORDER BY id", (id_,)) if t else [])

    def trx_list(s, d1, d2, q="", status=None):
        sql = "SELECT * FROM transaksi WHERE tgl BETWEEN ? AND ?"
        p = [f"{d1} 00:00:00", f"{d2} 23:59:59"]
        if q:
            sql += " AND (no LIKE ? OR pelanggan LIKE ? OR kasir LIKE ?)"
            p += [f"%{q}%"] * 3
        if status and status != "Semua Status":
            sql += " AND status=?"
            p.append(status)
        return s.all(sql + " ORDER BY tgl DESC, id DESC", p)

    # ---- pengeluaran
    def add_expense(s, tgl, kat, ket, jml):
        s.q("INSERT INTO pengeluaran(tgl,kategori,ket,jumlah) VALUES(?,?,?,?)", (tgl, kat, ket, jml))

    # ---- backup JSON (produk + pelanggan + pengaturan)
    def export_json(s, path):
        data = {"produk": s.products(aktif=False), "pelanggan": s.all("SELECT nama,hp,alamat FROM pelanggan"),
                "settings": s.settings(), "dibuat": dt.datetime.now().isoformat(timespec="seconds")}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def import_json(s, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for p in data.get("produk", []):
            s.upsert_product(validate_product(p))
        for c in data.get("pelanggan", []):
            if not s.one("SELECT 1 AS x FROM pelanggan WHERE nama=?", (c["nama"],)):
                s.upsert_customer({"nama": c["nama"], "hp": c.get("hp", ""), "alamat": c.get("alamat", "")})
        for k, v in data.get("settings", {}).items():
            if k in DB.DEF_SET:
                s.set(k, v)


def validate_product(d):
    """Validasi & normalisasi satu baris produk. Melempar ValueError bila tidak valid."""
    out = {}
    out["kode"] = str(d.get("kode", "")).strip().upper()
    out["nama"] = str(d.get("nama", "")).strip()
    if not out["kode"] or not out["nama"]:
        raise ValueError("Kode dan nama produk wajib diisi.")
    out["kategori"] = str(d.get("kategori") or KATEGORI[0]).strip()
    out["satuan"] = str(d.get("satuan") or "pcs").strip()
    try:
        out["harga_beli"] = float(d.get("harga_beli") or 0)
        out["harga_jual"] = float(d.get("harga_jual") or 0)
        out["stok"] = int(float(d.get("stok") or 0))
        out["stok_min"] = int(float(d.get("stok_min") or 0))
    except (TypeError, ValueError):
        raise ValueError(f"Angka tidak valid pada produk {out['kode']}.")
    if min(out["harga_beli"], out["harga_jual"], out["stok"], out["stok_min"]) < 0:
        raise ValueError(f"Nilai tidak boleh negatif ({out['kode']}).")
    return out


# ------------------------------------------------------------------ DATA DUMMY
DUMMY_PROD = [
    # kode, nama, kategori, satuan, beli, jual, stok_min
    ("Cupang Halfmoon Blue", "Ikan Hias", "ekor", 15000, 35000, 6), ("Cupang Plakat Red", "Ikan Hias", "ekor", 10000, 25000, 8),
    ("Cupang Giant Koi", "Ikan Hias", "ekor", 40000, 90000, 4), ("Cupang Serit Candy", "Ikan Hias", "ekor", 12000, 30000, 6),
    ("Guppy Fancy Mix", "Ikan Hias", "pasang", 8000, 20000, 10), ("Guppy Moscow Blue", "Ikan Hias", "pasang", 7000, 18000, 10),
    ("Molly Balon", "Ikan Hias", "ekor", 5000, 12000, 10), ("Platy Sunset", "Ikan Hias", "ekor", 3000, 8000, 15),
    ("Neon Tetra", "Ikan Hias", "ekor", 1500, 4000, 30), ("Rasbora Harlequin", "Ikan Hias", "ekor", 2500, 6000, 20),
    ("Koi Kohaku 15cm", "Ikan Hias", "ekor", 60000, 150000, 3), ("Koi Showa 20cm", "Ikan Hias", "ekor", 120000, 280000, 2),
    ("Koi Shusui 15cm", "Ikan Hias", "ekor", 55000, 140000, 3), ("Goldfish Oranda", "Ikan Hias", "ekor", 35000, 80000, 4),
    ("Komet Gold", "Ikan Hias", "ekor", 4000, 10000, 15), ("Louhan SRD", "Ikan Hias", "ekor", 150000, 350000, 2),
    ("Oscar Albino", "Ikan Hias", "ekor", 25000, 60000, 3), ("Arwana Silver 10cm", "Ikan Hias", "ekor", 350000, 700000, 1),
    ("Discus Pigeon", "Ikan Hias", "ekor", 120000, 250000, 2), ("Black Ghost", "Ikan Hias", "ekor", 20000, 50000, 3),
    ("Pleco Sapu-sapu", "Ikan Hias", "ekor", 15000, 35000, 4),
    ("Pelet Tetra Min 100g", "Pakan", "pcs", 28000, 42000, 6), ("Pelet Hikari Koi 500g", "Pakan", "pak", 85000, 120000, 4),
    ("Cacing Sutra", "Pakan", "porsi", 3000, 6000, 20), ("Artemia Instan 20g", "Pakan", "pcs", 20000, 35000, 5),
    ("Pakan Cupang 20g", "Pakan", "pcs", 9000, 18000, 10), ("Kutu Air (Daphnia)", "Pakan", "porsi", 4000, 8000, 15),
    ("Aquarium 40cm", "Aquarium & Alat", "set", 150000, 250000, 3), ("Aquarium 60cm", "Aquarium & Alat", "set", 280000, 450000, 2),
    ("Toples Cupang", "Aquarium & Alat", "pcs", 5000, 12000, 20), ("Filter Internal Mini", "Aquarium & Alat", "pcs", 25000, 55000, 5),
    ("Aerator Mini", "Aquarium & Alat", "pcs", 35000, 70000, 5), ("Heater 50W", "Aquarium & Alat", "pcs", 55000, 100000, 4),
    ("Lampu LED 40cm", "Aquarium & Alat", "pcs", 60000, 110000, 4), ("Batu Aerasi", "Aquarium & Alat", "pcs", 2000, 5000, 25),
    ("Selang Aerator", "Aquarium & Alat", "meter", 3000, 8000, 20), ("Jaring Ikan", "Aquarium & Alat", "pcs", 4000, 10000, 10),
    ("Obat Anti Jamur", "Perawatan & Dekor", "botol", 15000, 30000, 6), ("Garam Ikan 250g", "Perawatan & Dekor", "pak", 5000, 12000, 10),
    ("Water Conditioner", "Perawatan & Dekor", "botol", 20000, 40000, 6), ("Pasir Silika 5kg", "Perawatan & Dekor", "pak", 25000, 50000, 5),
    ("Tanaman Anubias", "Perawatan & Dekor", "pcs", 12000, 25000, 8), ("Hiasan Gua Resin", "Perawatan & Dekor", "pcs", 15000, 35000, 6),
    ("Batu Hias Warna", "Perawatan & Dekor", "pak", 5000, 12000, 10),
]


def gen_dummy(db, days=75, seed=11):
    """Isi produk, pelanggan, riwayat transaksi & pengeluaran contoh agar grafik langsung terisi."""
    rnd = random.Random(seed)
    for nama, kat, sat, beli, jual, smin in DUMMY_PROD:
        db.upsert_product({"kode": db.next_kode(kat), "nama": nama, "kategori": kat, "satuan": sat,
                           "harga_beli": beli, "harga_jual": jual, "stok": rnd.randint(smin * 2, smin * 8 + 10),
                           "stok_min": smin})
    # beberapa produk sengaja menipis / habis
    for p in rnd.sample(db.products(), 6):
        db.q("UPDATE produk SET stok=? WHERE id=?", (rnd.randint(0, max(1, p["stok_min"])), p["id"]))
    for nm, hp, al in [("Budi Santoso", "0812-1111-2201", "Jl. Melati 12"), ("Siti Rahma", "0813-2222-3302", "Jl. Kenanga 5"),
                       ("Andi Wijaya", "0857-3333-4403", "Perum Indah Blok C3"), ("Dewi Lestari", "0821-4444-5504", "Jl. Mawar 7"),
                       ("Rizky Pratama", "0896-5555-6605", "Jl. Pahlawan 21"), ("Toko Mina Jaya", "0811-6666-7706", "Pasar Hewan Blok B"),
                       ("Hendra Gunawan", "0852-7777-8807", "Jl. Cemara 3"), ("Putri Ayu", "0878-8888-9908", "Jl. Anggrek 9")]:
        if not db.one("SELECT 1 AS x FROM pelanggan WHERE nama=?", (nm,)):
            db.upsert_customer({"nama": nm, "hp": hp, "alamat": al})
    prods = db.all("SELECT * FROM produk WHERE aktif=1")
    cust = [c["nama"] for c in db.all("SELECT nama FROM pelanggan")]
    cur = db.c.cursor()
    today = dt.date.today()
    seq = {}
    for back in range(days, -1, -1):
        day = today - dt.timedelta(days=back)
        n = rnd.randint(3, 8) + (3 if day.weekday() >= 5 else 0)
        if back == 0:
            n = rnd.randint(2, 5)
        for _ in range(n):
            tm = dt.datetime.combine(day, dt.time(rnd.randint(8, 19), rnd.randint(0, 59), rnd.randint(0, 59)))
            if tm > dt.datetime.now():
                tm = dt.datetime.now() - dt.timedelta(minutes=rnd.randint(1, 240))
                if tm.date() != day:
                    continue
            chosen = rnd.sample(prods, rnd.randint(1, 4))
            items, sub = [], 0
            for p in chosen:
                w = 1 if p["harga_jual"] > 150000 else rnd.choice([1, 1, 2, 2, 3, 4])
                items.append((p, w))
                sub += w * p["harga_jual"]
            dsk = rnd.choice([0, 0, 0, 0, 5000, 10000]) if sub > 50000 else 0
            total = sub - dsk
            met = rnd.choices(METODE, [6, 2, 3])[0]
            bayar = total if met != "Tunai" else int(math.ceil(total / 10000.0) * 10000 + rnd.choice([0, 0, 10000, 50000]))
            k = tm.strftime("%y%m%d")
            seq[k] = seq.get(k, 0) + 1
            no = f"INV-{k}-{seq[k]:04d}"
            pel = rnd.choice(cust) if rnd.random() < .35 else "Umum"
            cur.execute("""INSERT INTO transaksi(no,tgl,kasir,pelanggan,subtotal,diskon,pajak,total,bayar,kembali,metode,
                           status,catatan) VALUES(?,?,?,?,?,?,?,?,?,?,?,'Selesai','')""",
                        (no, tm.replace(microsecond=0).isoformat(sep=" "), "Administrator", pel, sub, dsk, 0, total, bayar,
                         max(0, bayar - total), met))
            tid = cur.lastrowid
            for p, w in items:
                cur.execute("""INSERT INTO transaksi_item(trx_id,produk_id,kode,nama,qty,harga,harga_beli,subtotal)
                               VALUES(?,?,?,?,?,?,?,?)""",
                            (tid, p["id"], p["kode"], p["nama"], w, p["harga_jual"], p["harga_beli"], w * p["harga_jual"]))
    for back in range(0, days, 6):
        day = today - dt.timedelta(days=back)
        kat = rnd.choice(BIAYA)
        cur.execute("INSERT INTO pengeluaran(tgl,kategori,ket,jumlah) VALUES(?,?,?,?)",
                    (day.isoformat(), kat, f"Biaya {kat.lower()}", rnd.choice([50000, 75000, 120000, 200000, 350000])))
    db.c.commit()


# ------------------------------------------------------------------ DATA LAPORAN
def period_range(name, today=None):
    t = today or dt.date.today()
    if name == "Hari Ini":
        return t, t
    if name == "7 Hari Terakhir":
        return t - dt.timedelta(days=6), t
    if name == "30 Hari Terakhir":
        return t - dt.timedelta(days=29), t
    if name == "Bulan Ini":
        return t.replace(day=1), t
    if name == "Bulan Lalu":
        e = t.replace(day=1) - dt.timedelta(days=1)
        return e.replace(day=1), e
    if name == "Tahun Ini":
        return t.replace(month=1, day=1), t
    return t, t


PERIODS = ["Hari Ini", "7 Hari Terakhir", "30 Hari Terakhir", "Bulan Ini", "Bulan Lalu", "Tahun Ini", "Kustom"]


def report_data(db, d1, d2):
    """Kumpulkan seluruh data laporan untuk rentang tanggal (inklusif). d1/d2: date atau 'YYYY-MM-DD'."""
    d1, d2 = str(d1), str(d2)
    a, b = f"{d1} 00:00:00", f"{d2} 23:59:59"
    trx = pd.read_sql_query("SELECT * FROM transaksi WHERE status='Selesai' AND tgl BETWEEN ? AND ? ORDER BY tgl",
                            db.c, params=(a, b))
    items = pd.read_sql_query("""SELECT i.*, t.no, t.tgl, COALESCE(p.kategori,'Lainnya') AS kategori
                                 FROM transaksi_item i JOIN transaksi t ON t.id=i.trx_id
                                 LEFT JOIN produk p ON p.id=i.produk_id
                                 WHERE t.status='Selesai' AND t.tgl BETWEEN ? AND ?""", db.c, params=(a, b))
    exp = pd.read_sql_query("SELECT * FROM pengeluaran WHERE tgl BETWEEN ? AND ? ORDER BY tgl", db.c, params=(d1, d2))
    omzet = float((trx["subtotal"] - trx["diskon"]).sum()) if len(trx) else 0.0
    hpp = float((items["qty"] * items["harga_beli"]).sum()) if len(items) else 0.0
    biaya = float(exp["jumlah"].sum()) if len(exp) else 0.0
    kpi = {"omzet": omzet, "hpp": hpp, "laba_kotor": omzet - hpp, "biaya": biaya, "laba_bersih": omzet - hpp - biaya,
           "jml_trx": int(len(trx)), "jml_item": int(items["qty"].sum()) if len(items) else 0,
           "rata": omzet / len(trx) if len(trx) else 0.0, "diskon": float(trx["diskon"].sum()) if len(trx) else 0.0,
           "pajak": float(trx["pajak"].sum()) if len(trx) else 0.0}
    idx = pd.date_range(d1, d2, freq="D")
    if len(trx):
        t2 = trx.assign(day=pd.to_datetime(trx["tgl"], format="ISO8601").dt.normalize(), net=trx["subtotal"] - trx["diskon"])
        daily = t2.groupby("day")["net"].sum().reindex(idx, fill_value=0.0)
    else:
        daily = pd.Series(0.0, index=idx)
    if len(items):
        top = (items.assign(laba=items["subtotal"] - items["qty"] * items["harga_beli"])
               .groupby(["kode", "nama", "kategori"], as_index=False)
               .agg(qty=("qty", "sum"), omzet=("subtotal", "sum"), laba=("laba", "sum"))
               .sort_values(["qty", "omzet"], ascending=False).reset_index(drop=True))
        cat = items.groupby("kategori")["subtotal"].sum().sort_values(ascending=False)
    else:
        top = pd.DataFrame(columns=["kode", "nama", "kategori", "qty", "omzet", "laba"])
        cat = pd.Series(dtype=float)
    method = (trx.assign(net=trx["subtotal"] - trx["diskon"]).groupby("metode")["net"].sum()
              if len(trx) else pd.Series(dtype=float))
    return {"d1": d1, "d2": d2, "trx": trx, "items": items, "exp": exp, "kpi": kpi, "daily": daily,
            "top": top, "cat": cat, "method": method}


# ------------------------------------------------------------------ STRUK / RESI
def receipt_lines(t, items, st, cols=None):
    """Susun struk teks. Lebar 32 kolom (kertas 58mm) atau 42 kolom (80mm)."""
    cols = cols or (32 if st["kertas"] == 58 else 42)
    ln = "-" * cols
    dbl = "=" * cols

    def c(x):
        return x.center(cols)

    def lr(l, r):
        l, r = str(l), str(r)
        if len(l) + len(r) + 1 > cols:
            l = l[:max(1, cols - len(r) - 1)]
        return l + " " * (cols - len(l) - len(r)) + r

    L = [c(st["toko"].upper()[:cols])]
    L += [c(w) for w in textwrap.wrap(st["alamat"], cols)] or []
    if st["telp"]:
        L.append(c("Telp: " + st["telp"]))
    L += [dbl, lr("No", t["no"]), lr("Tanggal", fmt_dt(t["tgl"], "%d/%m/%Y %H:%M")), lr("Kasir", t["kasir"]),
          lr("Pelanggan", str(t["pelanggan"])[:cols - 11]), ln]
    for it in items:
        for w in (textwrap.wrap(it["nama"], cols) or [""]):
            L.append(w)
        L.append(lr(f"  {it['qty']} x {num_id(it['harga'])}", num_id(it["subtotal"])))
    L.append(ln)
    L.append(lr("Subtotal", num_id(t["subtotal"])))
    if t["diskon"] > 0:
        L.append(lr("Diskon", "-" + num_id(t["diskon"])))
    if t["pajak"] > 0:
        L.append(lr("Pajak", num_id(t["pajak"])))
    L += [dbl, lr("TOTAL", rp(t["total"])), dbl, lr("Metode", t["metode"])]
    if t["metode"] == "Tunai":
        L += [lr("Bayar", rp(t["bayar"])), lr("Kembali", rp(t["kembali"]))]
    L.append(ln)
    L.append(c("*** DIBATALKAN ***" if t["status"] == "Batal" else "*** LUNAS ***"))
    for w in textwrap.wrap(st["footer"], cols):
        L.append(c(w))
    L.append(c("Simpan struk sebagai bukti."))
    return L


def export_receipt_pdf(path, t, items, st):
    """Struk PDF berukuran roll thermal (58 / 80 mm) lengkap dengan logo; tingginya menyesuaikan isi."""
    lines = receipt_lines(t, items, st)
    cols = 32 if st["kertas"] == 58 else 42
    wmm = 58 if st["kertas"] == 58 else 80
    W = wmm / 25.4 * 72                                     # lebar dalam poin
    mg = 4 / 25.4 * 72
    fs = (W - 2 * mg) / (cols * 0.602)
    lh = fs * 1.34
    logo_h = 15 / 25.4 * 72
    H = mg * 2 + logo_h + 6 + len(lines) * lh
    fig = Figure(figsize=(W / 72, H / 72), facecolor="white")
    lw_f, lh_f = logo_h / W, logo_h / H
    ax = fig.add_axes([0.5 - lw_f / 2, 1 - (mg + logo_h) / H, lw_f, lh_f])
    ax.imshow(np.array(make_logo(200)))
    ax.axis("off")
    y0 = mg + logo_h + 6
    for i, ln in enumerate(lines):
        fig.text(mg / W, 1 - (y0 + (i + 0.85) * lh) / H, ln, family="DejaVu Sans Mono", fontsize=fs, va="baseline",
                 ha="left", color="black")
    fig.savefig(path, format="pdf", facecolor="white")


def print_file(path):
    """Kirim file ke printer default (Windows: verb 'print'; macOS/Linux: lp). Mengembalikan True bila terkirim."""
    try:
        if sys.platform.startswith("win"):
            os.startfile(path, "print")                      # noqa
        else:
            subprocess.run(["lp", path], check=True, timeout=15)
        return True
    except Exception:
        return False


def open_file(path):
    try:
        if sys.platform.startswith("win"):
            os.startfile(path)                               # noqa
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


# ------------------------------------------------------------------ GRAFIK (dipakai GUI & PDF)
def trend_chart(ax, daily, title="", k=1.0):
    d = daily
    if len(d) > 62:                                          # rentang panjang -> per bulan
        d = d.resample("MS").sum()
        labels = [x.strftime("%b %y") for x in d.index]
    else:
        labels = [x.strftime("%d/%m") for x in d.index]
    x = np.arange(len(d))
    cols = [lerp_hex(i / max(1, len(d) - 1)) for i in range(len(d))]
    ax.bar(x, d.values * k, color=cols, width=0.72)
    ymax = max(1.0, float(d.max()))
    ax.set_ylim(0, ymax * 1.18)
    step = max(1, len(d) // 12)
    ax.set_xticks(x[::step])
    ax.set_xticklabels(labels[::step], rotation=45, ha="right")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: kfmt(v)))
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")


def top_chart(ax, top, n=5, title="", k=1.0):
    d = top.head(n).iloc[::-1]
    y = np.arange(len(d))
    cols = [lerp_hex(1 - i / max(1, len(d) - 1)) for i in range(len(d))]
    ax.barh(y, d["qty"].values * k, color=cols, height=0.62)
    ax.set_yticks(y)
    ax.set_yticklabels([short(v, 20) for v in d["nama"]])
    ax.set_xlim(0, max(1, float(d["qty"].max() if len(d) else 1)) * 1.2)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color="#E3F1F3")
    for yy, v in zip(y, d["qty"].values):
        ax.text(v * k + max(1, d["qty"].max() if len(d) else 1) * .02, yy, f"{int(v)}", va="center", fontsize=8, color=MUTED)
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")


DONUT_COLS = [PRI, ACC, CORAL, AMBER, "#6366F1", ROSE]


def donut(ax, series, title="", k=1.0, below=False):
    ax.grid(False)
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")
    if series is None or len(series) == 0 or float(series.sum()) <= 0:
        ax.text(0.5, 0.5, "Belum ada data", ha="center", va="center", color=MUTED, transform=ax.transAxes)
        ax.axis("off")
        return
    cols = DONUT_COLS[:len(series)]
    ax.pie(series.values, colors=cols, startangle=90, counterclock=False, radius=max(0.05, k),
           wedgeprops=dict(width=.4 * max(0.05, k) if k < 1 else .4, edgecolor="white"))
    ax.text(0, 0, kfmt(series.sum()), ha="center", va="center", fontsize=12, fontweight="bold", color=TEXT)
    labs = [f"{short(i, 18)}  {v / series.sum() * 100:.0f}%" for i, v in zip(series.index, series.values)]
    if below:
        ax.legend(labs, loc="upper center", bbox_to_anchor=(0.5, -0.02), fontsize=8, frameon=False)
    else:
        ax.legend(labs, loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=8, frameon=False)


# ------------------------------------------------------------------ EKSPOR LAPORAN
def report_text(rep, st):
    k = rep["kpi"]
    L = [f"LAPORAN PENJUALAN - {st['toko'].upper()}", f"Periode : {rep['d1']} s/d {rep['d2']}",
         f"Dicetak : {dt.datetime.now():%d-%m-%Y %H:%M}", "=" * 48,
         f"Jumlah transaksi   : {k['jml_trx']}", f"Barang terjual     : {k['jml_item']}",
         f"Penjualan bersih   : {rp(k['omzet'])}", f"HPP (modal)        : {rp(k['hpp'])}",
         f"Laba kotor         : {rp(k['laba_kotor'])}", f"Pengeluaran        : {rp(k['biaya'])}",
         f"LABA BERSIH        : {rp(k['laba_bersih'])}", f"Rata-rata/transaksi: {rp(k['rata'])}", "", "TOP PRODUK TERLARIS"]
    for i, r in rep["top"].head(10).iterrows():
        L.append(f"{i + 1:>2}. {r['nama'][:28]:<28} {int(r['qty']):>4}x  {rp(r['omzet'])}")
    L += ["", "PENJUALAN PER METODE BAYAR"]
    for m, v in rep["method"].items():
        L.append(f"  {m:<10} {rp(v)}")
    return "\n".join(L)


def trx_frame(rep):
    t = rep["trx"]
    if not len(t):
        return pd.DataFrame(columns=["No Transaksi", "Tanggal", "Kasir", "Pelanggan", "Metode", "Subtotal", "Diskon",
                                     "Pajak", "Total"])
    return pd.DataFrame({"No Transaksi": t["no"], "Tanggal": t["tgl"].map(lambda v: fmt_dt(v)), "Kasir": t["kasir"],
                         "Pelanggan": t["pelanggan"], "Metode": t["metode"], "Subtotal": t["subtotal"],
                         "Diskon": t["diskon"], "Pajak": t["pajak"], "Total": t["total"]})


def export_excel(path, rep, db):
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    st, k = db.settings(), rep["kpi"]
    hdr, zeb, tint = (PatternFill("solid", fgColor=c) for c in ("0891B2", "F5FBFC", "E0F7FA"))
    thin = Side(style="thin", color="D6EBEE")
    bd = Border(top=thin, bottom=thin, left=thin, right=thin)
    money = {"Subtotal", "Diskon", "Pajak", "Total", "Harga Beli", "Harga Jual", "Omzet", "Laba", "Jumlah", "Harga",
             "Harga Beli ", "Nilai Stok"}

    def style(ws, df):
        for c in ws[1]:
            c.fill, c.font = hdr, Font(bold=True, color="FFFFFF")
            c.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24
        for r in range(2, ws.max_row + 1):
            for c in ws[r]:
                c.border = bd
                if r % 2 == 0:
                    c.fill = zeb
        for i, col in enumerate(df.columns, 1):
            if col in money:
                for r in range(2, ws.max_row + 1):
                    ws.cell(row=r, column=i).number_format = '"Rp" #,##0'
            w = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)]) + 3
            ws.column_dimensions[get_column_letter(i)].width = min(w, 40)
        ws.freeze_panes = "A2"

    tf = trx_frame(rep)
    it = pd.DataFrame({"No Transaksi": rep["items"]["no"], "Tanggal": rep["items"]["tgl"].map(lambda v: fmt_dt(v)),
                       "Kode": rep["items"]["kode"], "Produk": rep["items"]["nama"], "Kategori": rep["items"]["kategori"],
                       "Qty": rep["items"]["qty"], "Harga": rep["items"]["harga"],
                       "Subtotal": rep["items"]["subtotal"]}) if len(rep["items"]) else \
        pd.DataFrame(columns=["No Transaksi", "Tanggal", "Kode", "Produk", "Kategori", "Qty", "Harga", "Subtotal"])
    tp = rep["top"].rename(columns={"kode": "Kode", "nama": "Produk", "kategori": "Kategori", "qty": "Qty Terjual",
                                    "omzet": "Omzet", "laba": "Laba"})
    stok = pd.DataFrame(db.products())
    if len(stok):
        stok = pd.DataFrame({"Kode": stok["kode"], "Produk": stok["nama"], "Kategori": stok["kategori"],
                             "Satuan": stok["satuan"], "Harga Beli": stok["harga_beli"], "Harga Jual": stok["harga_jual"],
                             "Stok": stok["stok"], "Stok Min": stok["stok_min"],
                             "Nilai Stok": stok["stok"] * stok["harga_beli"]})
    ex = rep["exp"].rename(columns={"tgl": "Tanggal", "kategori": "Kategori", "ket": "Keterangan", "jumlah": "Jumlah"}) \
        .drop(columns=["id"], errors="ignore")
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, d in [("Transaksi", tf), ("Detail Item", it), ("Produk Terlaris", tp), ("Stok", stok),
                        ("Pengeluaran", ex)]:
            d.to_excel(xw, sheet_name=name, index=False)
            style(xw.sheets[name], d)
        ws = xw.book.create_sheet("Ringkasan", 0)
        ws.sheet_view.showGridLines = False
        ws.merge_cells("A1:D1")
        ws["A1"] = f"LAPORAN PENJUALAN - {st['toko'].upper()}"
        ws["A1"].font, ws["A1"].fill = Font(bold=True, size=16, color="FFFFFF"), hdr
        ws["A1"].alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[1].height = 36
        ws.merge_cells("A2:D2")
        ws["A2"] = f"Periode {rep['d1']} s/d {rep['d2']}  |  dicetak {dt.datetime.now():%d-%m-%Y %H:%M}"
        ws["A2"].font = Font(color="5F7A84", italic=True)
        info = [("Jumlah Transaksi", k["jml_trx"]), ("Barang Terjual", k["jml_item"]),
                ("Penjualan Bersih", k["omzet"]), ("HPP (Modal)", k["hpp"]), ("Laba Kotor", k["laba_kotor"]),
                ("Pengeluaran", k["biaya"]), ("Laba Bersih", k["laba_bersih"]), ("Rata-rata / Transaksi", k["rata"])]
        for i, (a, b) in enumerate(info, 4):
            ws.cell(row=i, column=1, value=a).font = Font(bold=True, color="0F2A33")
            c = ws.cell(row=i, column=2, value=b)
            c.alignment = Alignment(horizontal="left")
            if isinstance(b, float):
                c.number_format = '"Rp" #,##0'
            for col in (1, 2):
                ws.cell(row=i, column=col).border = bd
                ws.cell(row=i, column=col).fill = tint if i % 2 == 0 else zeb
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 28, 26


def export_pdf(path, rep, st):
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch
    cmap = LinearSegmentedColormap.from_list("ac", [PRI, ACC])
    k = rep["kpi"]
    figs = []
    sub = f"{st['toko']}  |  Periode {rep['d1']} s/d {rep['d2']}  |  dicetak {dt.datetime.now():%d-%m-%Y %H:%M}"

    def newpage(title, subtitle):
        fig = Figure(figsize=(11.69, 8.27))
        ax = fig.add_axes([0, .88, 1, .12])
        ax.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap=cmap)
        ax.axis("off")
        fig.text(.05, .945, title, color="white", fontsize=17, fontweight="bold", va="center")
        fig.text(.05, .903, subtitle, color="#E0F7FA", fontsize=9, va="center")
        fig.text(.95, .925, APP_NAME, color="white", fontsize=12, fontweight="bold", va="center", ha="right")
        figs.append(fig)
        return fig

    def table(fig, d, ytop, H, rows_max):
        if d.empty:
            fig.text(.5, ytop - .1, "Tidak ada data.", ha="center", color=MUTED)
            return
        hh = H * (len(d) + 1) / (rows_max + 1)
        ax = fig.add_axes([.04, ytop - H, .92, H])
        ax.axis("off")
        tb = ax.table(cellText=d.values.tolist(), colLabels=list(d.columns), loc="upper center", cellLoc="center",
                      bbox=[0, 1 - hh, 1, hh])
        tb.auto_set_font_size(False)
        tb.set_fontsize(8)
        for (r, c), cell in tb.get_celld().items():
            cell.set_edgecolor("#D6EBEE")
            if r == 0:
                cell.set_facecolor(PRI)
                cell.get_text().set_color("white")
                cell.get_text().set_fontweight("bold")
            elif r % 2 == 0:
                cell.set_facecolor("#F5FBFC")

    fig = newpage("LAPORAN PENJUALAN & LABA RUGI", sub)
    boxes = [(str(k["jml_trx"]), "Transaksi"), (rp(k["omzet"]), "Penjualan Bersih"), (rp(k["laba_kotor"]), "Laba Kotor"),
             (rp(k["laba_bersih"]), "Laba Bersih")]
    for i, (v, l) in enumerate(boxes):
        x = .05 + i * .235
        fig.add_artist(FancyBboxPatch((x, .70), .21, .13, boxstyle="round,pad=0.004,rounding_size=0.015",
                                      transform=fig.transFigure, fc="#E0F7FA", ec="#BCE8EE"))
        fig.text(x + .105, .775, v, fontsize=17, fontweight="bold", color=PRI_D, ha="center", va="center")
        fig.text(x + .105, .725, l, fontsize=9, color=MUTED, ha="center", va="center")
    fig.text(.05, .665, "Produk Terlaris", fontsize=12, fontweight="bold", color=TEXT)
    tp = rep["top"].head(12)
    table(fig, pd.DataFrame({"Kode": tp["kode"], "Produk": tp["nama"], "Kategori": tp["kategori"], "Qty": tp["qty"],
                             "Omzet": tp["omzet"].map(rp), "Laba": tp["laba"].map(rp)}), .65, .50, 12)
    f3 = newpage("Visualisasi Penjualan", "Tren, produk terlaris, kategori & metode pembayaran")
    trend_chart(f3.add_axes([.07, .52, .86, .28]), rep["daily"], "Penjualan Bersih")
    top_chart(f3.add_axes([.14, .08, .30, .30]), rep["top"], 6, "Top Produk (Qty)")
    donut(f3.add_axes([.52, .24, .18, .17]), rep["cat"], "Kategori", below=True)
    donut(f3.add_axes([.77, .24, .18, .17]), rep["method"], "Metode Bayar", below=True)
    tf = trx_frame(rep)
    for c in ("Subtotal", "Diskon", "Pajak", "Total"):
        tf[c] = tf[c].map(rp)
    tf = tf.drop(columns=["Subtotal", "Diskon", "Pajak"])
    for i in range(0, len(tf), 24):
        table(newpage("Daftar Transaksi", sub), tf.iloc[i:i + 24], .85, .78, 24)
    with PdfPages(path) as pdf:
        for i, f in enumerate(figs):
            f.text(.5, .02, f"{APP_NAME}  •  Halaman {i + 1}/{len(figs)}", ha="center", fontsize=8, color=MUTED)
            pdf.savefig(f)


# ================================================================== KOMPONEN UI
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


def _rimg(w, h, r, fill=None, grad=False, boost=0.0, cols=None):
    key = (w, h, r, fill, grad, boost, cols)
    if key in _IMG:
        return _IMG[key]
    S = 2
    if grad:
        c1, c2 = cols or (A_RGB, B_RGB)
        im = _grad(w * S, h * S, c1, c2, 1.0, 0.0)
        gl = Image.new("RGBA", im.size, (255, 255, 255, 0))            # kilau setengah atas
        ImageDraw.Draw(gl).rounded_rectangle([0, 0, w * S - 1, h * S // 2], radius=r * S, fill=(255, 255, 255, 38))
        im = Image.alpha_composite(im, gl)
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
    """Tombol/pill gradasi aqua-emerald (kind='grad'), item menu sidebar ('nav'/'logout')."""

    def __init__(s, master, text, cmd=None, w=None, h=34, size=11, kind="grad", anchor="center",
                 static=False, pill=False, bg=None, colors=None):
        sc = scale_of(master)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(size * sc)), weight="bold")
        pw = int(w * sc) if w else s.font.measure(text) + int(36 * sc)
        ph = int(h * sc)
        super().__init__(master, width=pw, height=ph, bg=bg or bg_of(master), highlightthickness=0, bd=0,
                         cursor="" if static else "hand2")
        s.pw, s.ph, s.kind, s.cmd, s.active = pw, ph, kind, cmd, False
        s.r, s.colors, s.sc, s.anchor = ph // 2 if pill else int(9 * sc), colors, sc, anchor
        s._imgs()
        s.base = {"grad": "white", "nav": NAV_TXT, "logout": "#FF9BB5"}[kind]
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        s.tx = s.create_text(pw // 2 if anchor == "center" else int(16 * sc), ph // 2, text=text, font=s.font,
                             fill=s.base, anchor=anchor)
        s.bind("<Configure>", s._conf, add="+")
        if not static:
            s.bind("<Enter>", lambda e: s._st("hov"))
            s.bind("<Leave>", lambda e: s._st("n"))
            s.bind("<ButtonRelease-1>", s._rel)

    def _imgs(s):
        pw, ph, r, colors = s.pw, s.ph, s.r, s.colors
        s.I = {"act": _rimg(pw, ph, r, grad=True, cols=colors), "hov": _rimg(pw, ph, r, grad=True, boost=.2, cols=colors)}
        if s.kind == "grad":
            s.I["n"] = s.I["act"]
        else:
            s.I["n"] = _rimg(pw, ph, r, fill=(0, 0, 0, 0))
            s.I["hov"] = _rimg(pw, ph, r, fill=(11, 62, 76, 255) if s.kind == "nav" else (96, 28, 48, 255))

    def _conf(s, e):
        """Tombol ikut memanjang penuh bila di-pack/grid melebar (fill='x' / sticky='ew')."""
        if e.width < 20 or abs(e.width - s.pw) <= 1:
            return
        s.pw = e.width
        s._imgs()
        s.coords(s.tx, s.pw // 2 if s.anchor == "center" else int(16 * s.sc), s.ph // 2)
        s._st("n")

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
    """Garis aksen gradasi aqua-emerald selebar induknya."""

    def __init__(s, master, h=4):
        sc = scale_of(master)
        s._h, s._w = max(2, int(h * sc)), 0
        super().__init__(master, height=s._h, width=10, bg=bg_of(master), highlightthickness=0, bd=0)
        s.bind("<Configure>", s._draw)

    def _draw(s, e):
        if e.width < 4 or e.width == s._w:
            return
        s._w = e.width
        im = _grad(e.width, s._h, A_RGB, B_RGB, 1.0, 0.0)
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2, fill=255)
        im.putalpha(m)
        s._ph = ImageTk.PhotoImage(im)
        s.delete("all")
        s.create_image(0, 0, anchor="nw", image=s._ph)


class Seg(tk.Canvas):
    """Tombol pilihan (segmented) digambar sendiri: latar teal gelap + pil berwarna untuk pilihan aktif.
    API mirip CTkSegmentedButton: get(), set(v), configure(command=...), variable=StringVar."""

    def __init__(s, master, values, variable=None, command=None, sel=ACC, height=30, width=None, **_ignored):
        sc = scale_of(master)
        s.sc, s.vals, s.var, s.cmd, s.sel = sc, list(values), variable, command, sel
        s.ph = int(height * sc)
        s.pw = int((width or max(120, 76 * len(s.vals))) * sc)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(11 * sc)), weight="bold")
        super().__init__(master, width=s.pw, height=s.ph, bg=bg_of(master), highlightthickness=0, bd=0, cursor="hand2")
        cur = variable.get() if variable is not None else ""
        s.cur = cur if cur in s.vals else s.vals[0]
        s.bind("<Configure>", s._conf)
        s.bind("<Button-1>", s._click)
        if variable is not None:
            variable.trace_add("write", lambda *a: s._sync())
        s._draw()

    def _conf(s, e):
        if e.width >= 20 and abs(e.width - s.pw) > 1:
            s.pw = e.width
            s._draw()

    def _sync(s):
        try:
            v = s.var.get()
            if v in s.vals and v != s.cur:
                s.cur = v
                s._draw()
        except Exception:
            pass

    def _click(s, e):
        i = max(0, min(len(s.vals) - 1, int(e.x / (s.pw / len(s.vals)))))
        v = s.vals[i]
        s.set(v)
        if s.cmd:
            s.cmd(v)

    def get(s):
        return s.cur

    def set(s, v):
        if v not in s.vals:
            return
        s.cur = v
        if s.var is not None and s.var.get() != v:
            s.var.set(v)
        s._draw()

    def configure(s, **kw):
        if "command" in kw:
            s.cmd = kw.pop("command")
        if kw:
            super().configure(**kw)

    def _draw(s):
        S, n = 2, len(s.vals)
        W, H = s.pw * S, s.ph * S
        r = int(min(H / 2, 11 * s.sc * S))
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=(27, 91, 110, 255))
        pad, sw = int(3 * s.sc * S), W / n
        i = s.vals.index(s.cur)
        x0, x1 = int(i * sw + pad), int((i + 1) * sw - pad)
        col = tuple(int(s.sel[k:k + 2], 16) for k in (1, 3, 5))
        pill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        pr = max(3, r - pad)
        ImageDraw.Draw(pill).rounded_rectangle([x0, pad, x1, H - 1 - pad], radius=pr, fill=col + (255,))
        gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(gl).rounded_rectangle([x0, pad, x1, H // 2], radius=pr, fill=(255, 255, 255, 42))
        gl.putalpha(ImageChops.multiply(gl.getchannel("A"), pill.getchannel("A")))
        im = Image.alpha_composite(im, Image.alpha_composite(pill, gl))
        s._img = ImageTk.PhotoImage(im.resize((s.pw, s.ph), Image.LANCZOS))
        s.delete("all")
        s.create_image(0, 0, anchor="nw", image=s._img)
        for j, v in enumerate(s.vals):
            s.create_text((j + .5) * s.pw / n, s.ph // 2, text=v, fill="white", font=s.font)


BTN_COLORS = {"sky": ((37, 99, 235), (6, 182, 212)),         # biru -> cyan
              "ghost": ((99, 102, 241), (168, 85, 247)),     # indigo -> ungu
              "danger": ((239, 68, 68), (249, 115, 22)),     # merah -> oranye
              "coral": ((255, 107, 74), (251, 176, 64)),     # coral -> amber
              "green": ((22, 163, 74), (74, 222, 128))}      # hijau


def btn(master, text, cmd, kind="primary", width=None, h=34, size=11):
    """Tombol gradasi berkilau. kind: primary (aqua-emerald), sky, ghost, danger, coral, green."""
    if kind == "primary" or kind in BTN_COLORS:
        return GBtn(master, text, cmd, w=width, h=h, size=size, colors=BTN_COLORS.get(kind))
    f = tkfont.Font(family="Segoe UI", size=-size, weight="bold")
    return ctk.CTkButton(master, text=text, command=cmd, fg_color="#0B3E4C", hover_color="#12586B", text_color="#E0F7FA",
                         corner_radius=8, height=h, width=width or f.measure(text) + 30, font=F(size, True))


def _darken(hx, k=.82):
    return "#%02x%02x%02x" % tuple(int(int(hx[i:i + 2], 16) * k) for i in (1, 3, 5))


def seg(master, values, variable=None, command=None, sel=ACC, **kw):
    """Tombol pilihan berwarna (Seg): latar teal gelap, pilihan aktif berwarna cerah, tanpa garis di ujung."""
    return Seg(master, values, variable=variable, command=command, sel=sel, **kw)


def cbx(master, **kw):
    kw.setdefault("button_color", PRI)
    kw.setdefault("button_hover_color", PRI_D)
    kw.setdefault("border_color", "#A9D6DE")
    kw.setdefault("dropdown_hover_color", "#CFF1F6")
    return ctk.CTkComboBox(master, **kw)


def style_tree():
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=28,
                 borderwidth=0, font=("Segoe UI", 10))
    st.configure("Treeview.Heading", background="#E3F4F6", foreground=PRI_D, relief="flat",
                 font=("Segoe UI", 10, "bold"), padding=(6, 6))
    st.map("Treeview", background=[("selected", "#BDEBF1")], foreground=[("selected", TEXT)])
    st.map("Treeview.Heading", background=[("active", "#CFE9EE")])


class Table(ctk.CTkFrame):
    def __init__(s, master, height=12):
        super().__init__(master, fg_color=CARD, corner_radius=10, border_width=1, border_color=BORDER)
        s.tv = ttk.Treeview(s, show="headings", height=height, selectmode="browse")
        s.tv.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        s.grid_rowconfigure(0, weight=1)
        s.grid_columnconfigure(0, weight=1)
        # scrollbar tipis melayang: hanya muncul saat kursor berada di tabel
        sbk = dict(fg_color=CARD, button_color="#B5DDE4", button_hover_color=PRI, corner_radius=5, border_spacing=1)
        s.vs = ctk.CTkScrollbar(s, orientation="vertical", width=11, command=s.tv.yview, **sbk)
        s.hs = ctk.CTkScrollbar(s, orientation="horizontal", height=11, command=s.tv.xview, **sbk)
        s._need = {"v": False, "h": False}
        s._hover = False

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
        s.tv.bind("<Shift-MouseWheel>",
                  lambda e: (s.tv.xview_scroll(-3 if e.delta > 0 else 3, "units"), "break")[1])
        s.tv.tag_configure("alt", background="#F5FBFC")
        s.tv.tag_configure("top", background=PRI_L)
        s.tv.tag_configure("bad", background="#FDECE8")
        s.tv.tag_configure("low", background="#FFF4E0")

    def _bars(s):
        if s._hover and s._need["v"]:
            s.vs.place(relx=1.0, rely=0.0, y=6, x=-5, relheight=1.0, height=-(28 if s._need["h"] else 12), anchor="ne")
            s.vs.lift()
        else:
            s.vs.place_forget()
        if s._hover and s._need["h"]:
            s.hs.place(relx=0.0, rely=1.0, x=6, y=-5, relwidth=1.0, width=-(28 if s._need["v"] else 12), anchor="sw")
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
        keep = s.tv.selection()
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
        if keep and iids:
            for k in keep:
                if s.tv.exists(k):
                    s.tv.selection_set(k)
                    break

    def selected(s):
        sel = s.tv.selection()
        return sel[0] if sel else None


class Chart(ctk.CTkFrame):
    def __init__(s, master, w=5, h=3, fixed=None):
        super().__init__(master, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER,
                         **({"height": fixed, "width": 10} if fixed else {}))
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
        ax.set_facecolor(CARD)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(BORDER)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.grid(axis="y", color="#E3F1F3")
        ax.set_axisbelow(True)
        fn(ax)
        s.fig.tight_layout()
        s.cv.draw_idle()


class Page(ctk.CTkFrame):
    def __init__(s, app, master):
        super().__init__(master, fg_color=BG)
        s.app, s.db = app, app.db
        s.build()

    def build(s):
        pass


class ScrollPage(ctk.CTkScrollableFrame):
    """Halaman yang bisa digulir vertikal."""

    def __init__(s, app, master):
        super().__init__(master, fg_color=BG, corner_radius=0,
                         scrollbar_button_color="#BDEBF1", scrollbar_button_hover_color="#8FD9E3")
        s.app, s.db = app, app.db
        s.build()

    def place_configure(s, cnf={}, **kw):
        """Animasi geser harus menggerakkan bingkai luar, bukan bingkai isi yang dikelola canvas."""
        return s._parent_frame.place_configure(cnf, **kw)

    def build(s):
        pass


def search_box(master, ph, width, on_change):
    """Kolom cari ber-placeholder (tanpa textvariable agar placeholder CTk tampil). Gunakan .get() / .delete()."""
    e = ctk.CTkEntry(master, placeholder_text=ph, width=width)
    e.bind("<KeyRelease>", lambda ev: on_change())
    return e


def kpi_cards(parent, items, h=104):
    """Baris kartu KPI. items: (judul, teks, sub, ikon, warna, tint, angka|None, formatter)."""
    row = ctk.CTkFrame(parent, fg_color="transparent")
    n = len(items)
    row.grid_columnconfigure(tuple(range(n)), weight=1, uniform="c")
    row.grid_rowconfigure(0, minsize=h)
    ics = 40 if n >= 5 else 46
    for i, (t, v, sub, ic, col, tint, num, nf) in enumerate(items):
        c = card(row, width=10, height=h)
        c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
        c.pack_propagate(False)
        ctk.CTkLabel(c, text=ic, width=ics, height=ics, corner_radius=12, fg_color=tint, text_color=col,
                     font=F(18)).pack(side="left", padx=(12, 8), pady=14)
        b = ctk.CTkFrame(c, fg_color="transparent")
        b.pack(side="left", fill="both", expand=True, pady=12, padx=(0, 8))
        ctk.CTkLabel(b, text=t, font=F(11), text_color=MUTED).pack(anchor="w")
        vl = ctk.CTkLabel(b, text=v, font=F(20, True), text_color=TEXT)
        vl.pack(anchor="w")
        ctk.CTkLabel(b, text=sub, font=F(10), text_color=col).pack(anchor="w")
        GStrip(c, h=4).place(x=12, y=1, relwidth=1, width=-24)

        def fit(e=None, b=b, vl=vl, text=v):
            """Kecilkan font angka sampai muat di kartu (tidak terpotong)."""
            avail = b.winfo_width() - 6
            if avail < 40:
                return
            sc = scale_of(b)
            for sz in range(21, 9, -1):
                if tkfont.Font(family="Segoe UI", size=-int(sz * sc), weight="bold").measure(text) <= avail:
                    break
            if getattr(vl, "_fit", None) != sz:
                vl._fit = sz
                vl.configure(font=F(sz, True))
        b.bind("<Configure>", fit, add="+")
        if num is not None and nf is not None:
            parent.winfo_toplevel().count_up(vl, num, nf)
    return row


TINTS = ["#E0F7FA", "#DDF8EE", "#FFEDE7", "#FEF3D9", "#E8F0FE"]
KCOL = [PRI, ACC, CORAL, "#D98A0B", "#4F6BED"]


# ================================================================== DASHBOARD
class Dashboard(ScrollPage):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1, uniform="d")
        s.grid_rowconfigure(1, minsize=340)
        st, today = s.db.settings(), dt.date.today()
        prods = s.db.products()
        if not prods:
            return s.empty()
        rt = report_data(s.db, today, today)
        ry = report_data(s.db, today - dt.timedelta(days=1), today - dt.timedelta(days=1))
        r14 = report_data(s.db, today - dt.timedelta(days=13), today)
        r30 = report_data(s.db, today - dt.timedelta(days=29), today)
        low = s.db.low_stock()
        k, ky = rt["kpi"], ry["kpi"]
        if ky["omzet"] > 0:
            dlt = (k["omzet"] - ky["omzet"]) / ky["omzet"] * 100
            sub1 = f"{'▲' if dlt >= 0 else '▼'} {abs(dlt):.0f}% vs kemarin"
        else:
            sub1 = f"{k['jml_trx']} transaksi"
        nilai = sum(p["stok"] * p["harga_beli"] for p in prods)
        data = [("Penjualan Hari Ini", rp(k["omzet"]), sub1, "💰", KCOL[0], TINTS[0], k["omzet"], rp),
                ("Laba Kotor Hari Ini", rp(k["laba_kotor"]), "omzet - modal", "📈", KCOL[1], TINTS[1], k["laba_kotor"], rp),
                ("Transaksi Hari Ini", str(k["jml_trx"]), f"{k['jml_item']} barang terjual", "🧾", KCOL[2], TINTS[2],
                 k["jml_trx"], "{:.0f}"),
                ("Total Produk", str(len(prods)), f"nilai stok {kfmt(nilai)}", "🐠", KCOL[3], TINTS[3], len(prods), "{:.0f}"),
                ("Stok Menipis", str(len(low)), "perlu restok" if low else "semua aman", "⚠", KCOL[4], TINTS[4],
                 len(low), "{:.0f}")]
        kpi_cards(s, data).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        c1, c2 = Chart(s, 5, 3.4, fixed=340), Chart(s, 5, 3.4, fixed=340)
        c1.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        c2.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        c1.anim(lambda ax, kk: trend_chart(ax, r14["daily"], "Penjualan 14 Hari Terakhir", kk))
        c2.anim(lambda ax, kk: donut(ax, r30["cat"], "Penjualan per Kategori (30 hari)", kk))
        # produk terlaris
        tb = card(s)
        tb.grid(row=2, column=0, sticky="nsew", padx=(0, 5), pady=(10, 0))
        ctk.CTkLabel(tb, text="🏆 Produk Terlaris (30 hari)", font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 4))
        top = r30["top"].head(5)
        mx = max(1, float(top["qty"].max())) if len(top) else 1
        if not len(top):
            ctk.CTkLabel(tb, text="Belum ada penjualan.", text_color=MUTED).pack(pady=30)
        for i, (_, r) in enumerate(top.iterrows()):
            fr = ctk.CTkFrame(tb, fg_color="#F5FBFC" if i % 2 == 0 else "#FFFFFF", corner_radius=10,
                              border_width=1, border_color="#E3F1F3")
            fr.pack(fill="x", padx=10, pady=2)
            bs = 44 if i < 3 else 38
            ctk.CTkLabel(fr, text=str(i + 1), image=rank_badge(i + 1, 5, bs), compound="center", width=bs, height=bs,
                         fg_color="transparent", text_color="white", font=F(16 if i < 3 else 13, True)).pack(side="left", padx=8, pady=5)
            nm = ctk.CTkFrame(fr, fg_color="transparent")
            nm.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(nm, text=short(r["nama"], 26), font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(nm, text=f"{r['kategori']}  •  {rp(r['omzet'])}", font=F(10), text_color=MUTED, anchor="w").pack(anchor="w")
            cell = ctk.CTkFrame(fr, fg_color="transparent")
            cell.pack(side="right", padx=10)
            pb = ctk.CTkProgressBar(cell, width=90, height=8, corner_radius=4, progress_color=lerp_hex(i / 4),
                                    fg_color="#DCEFF2")
            pb.set(float(r["qty"]) / mx)
            pb.pack(side="left")
            ctk.CTkLabel(cell, text=f"{int(r['qty'])} terjual", font=F(11, True), text_color=TEXT).pack(side="left", padx=8)
        ctk.CTkFrame(tb, height=8, fg_color="transparent").pack()
        # stok menipis
        sb = card(s)
        sb.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=(10, 0))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="⚠ Stok Menipis", font=F(13, True), text_color=TEXT).pack(side="left")
        btn(hd, "Kelola Stok", lambda: s.app.show("produk"), "sky", h=26, size=10).pack(side="right")
        if not low:
            ctk.CTkLabel(sb, text="✔ Semua stok masih aman.", text_color="#0F8A5F", font=F(12, True)).pack(pady=36)
        for i, p in enumerate(low[:5]):
            fr = ctk.CTkFrame(sb, fg_color="#F5FBFC" if i % 2 == 0 else "#FFFFFF", corner_radius=10,
                              border_width=1, border_color="#E3F1F3")
            fr.pack(fill="x", padx=10, pady=2)
            nm = ctk.CTkFrame(fr, fg_color="transparent")
            nm.pack(side="left", fill="x", expand=True, padx=12, pady=7)
            ctk.CTkLabel(nm, text=short(p["nama"], 26), font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(nm, text=f"{p['kode']}  •  min. {p['stok_min']} {p['satuan']}", font=F(10), text_color=MUTED,
                         anchor="w").pack(anchor="w")
            empty = p["stok"] <= 0
            ctk.CTkLabel(fr, text="Habis" if empty else f"Sisa {p['stok']}", height=24, width=70, corner_radius=12,
                         fg_color="#FDE8E4" if empty else "#FEF0D2", text_color="#B8402B" if empty else "#A8680A",
                         font=F(10, True)).pack(side="right", padx=10)
        ctk.CTkFrame(sb, height=8, fg_color="transparent").pack()
        # transaksi terbaru
        rb = card(s)
        rb.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        rb.grid_columnconfigure(0, weight=1)
        hd = ctk.CTkFrame(rb, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="🧾 Transaksi Terbaru", font=F(13, True), text_color=TEXT).pack(side="left")
        btn(hd, "Lihat Semua", lambda: s.app.show("trx"), "sky", h=26, size=10).pack(side="right")
        t = Table(rb, height=6)
        t.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))
        rows = s.db.all("SELECT * FROM transaksi ORDER BY tgl DESC, id DESC LIMIT 8")
        t.load(["No Transaksi", "Waktu", "Pelanggan", "Kasir", "Metode", "Total", "Status"],
               [[r["no"], fmt_dt(r["tgl"]), r["pelanggan"], r["kasir"], r["metode"], rp(r["total"]), r["status"]] for r in rows],
               {"No Transaksi": 150, "Waktu": 130, "Pelanggan": 150, "Kasir": 140, "Total": 120},
               ["bad" if r["status"] == "Batal" else None for r in rows], stretch="Pelanggan")

    def empty(s):
        e = card(s, height=430)
        e.grid(row=0, column=0, columnspan=2, sticky="nsew")
        mid = ctk.CTkFrame(e, fg_color="transparent")
        mid.place(relx=.5, rely=.5, anchor="center")
        s.app.empty_logo = ctk.CTkImage(make_logo(160), size=(84, 84))
        ctk.CTkLabel(mid, image=s.app.empty_logo, text="").pack()
        ctk.CTkLabel(mid, text="Selamat datang di " + APP_NAME, font=F(18, True), text_color=TEXT).pack(pady=(12, 4))
        ctk.CTkLabel(mid, text="Belum ada produk. Tambahkan produk Anda atau isi data contoh untuk mencoba semua fitur.",
                     font=F(12), text_color=MUTED).pack()
        row = ctk.CTkFrame(mid, fg_color="transparent")
        row.pack(pady=16)
        btn(row, "⚡ Isi Data Contoh", s.app.load_dummy, width=190).pack(side="left", padx=6)
        btn(row, "➕ Tambah Produk", lambda: s.app.show("produk"), "sky", h=34).pack(side="left", padx=6)


# ================================================================== KASIR
class ReceiptWindow(ctk.CTkToplevel):
    """Pratinjau resi + cetak (printer default) + simpan PDF ukuran roll 58/80 mm."""

    def __init__(s, app, tid):
        super().__init__(app)
        s.app, s.db = app, app.db
        s.t, s.items = s.db.trx(tid)
        s.st = s.db.settings()
        s.title(f"Resi {s.t['no']}")
        s.configure(fg_color=BG)
        s.resizable(False, True)
        top = ctk.CTkFrame(s, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 4))
        ctk.CTkLabel(top, text="🧾 Resi Transaksi", font=F(16, True), text_color=TEXT).pack(side="left")
        s.seg = seg(top, values=["58 mm", "80 mm"], sel=CORAL, command=s.set_paper, width=120)
        s.seg.set(f"{s.st['kertas']} mm")
        s.seg.pack(side="right")
        s.paper = ctk.CTkFrame(s, fg_color="#FFFFFF", corner_radius=6, border_width=1, border_color="#BFDDE3")
        s.paper.pack(padx=18, pady=6)
        s.logo = ctk.CTkImage(make_logo(160), size=(54, 54))
        ctk.CTkLabel(s.paper, image=s.logo, text="").pack(pady=(12, 2))
        s.txt = tk.Text(s.paper, bg="#FFFFFF", fg="#111111", relief="flat", bd=0, highlightthickness=0,
                        font=("Courier New", 10), wrap="none", cursor="arrow", padx=14, pady=6)
        s.txt.pack(padx=6, pady=(0, 12))
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.pack(pady=(6, 14))
        btn(bar, "🖨 Cetak Resi", s.do_print, width=150, h=36).pack(side="left", padx=4)
        btn(bar, "📄 Simpan PDF", s.save_pdf, "sky", h=36).pack(side="left", padx=4)
        btn(bar, "Tutup", s.destroy, "ghost", h=36).pack(side="left", padx=4)
        s.render()
        s.after(150, lambda: (s.lift(), s.focus_force()))

    def render(s):
        lines = receipt_lines(s.t, s.items, s.st)
        cols = 32 if s.st["kertas"] == 58 else 42
        s.txt.configure(state="normal", width=cols + 1, height=len(lines))
        s.txt.delete("1.0", "end")
        s.txt.insert("1.0", "\n".join(lines))
        s.txt.configure(state="disabled")

    def set_paper(s, v):
        s.st["kertas"] = 58 if v.startswith("58") else 80
        s.render()

    def do_print(s):
        lines = receipt_lines(s.t, s.items, s.st)
        p = os.path.join(tempfile.gettempdir(), f"resi_{s.t['no']}.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n\n\n")
        if print_file(p):
            messagebox.showinfo("Cetak", "Resi dikirim ke printer default.", parent=s)
        else:
            open_file(p)
            messagebox.showinfo("Cetak", "Printer tidak dapat dihubungi otomatis.\nBerkas resi dibuka, "
                                         "silakan cetak manual (Ctrl+P).", parent=s)

    def save_pdf(s):
        p = filedialog.asksaveasfilename(defaultextension=".pdf", initialfile=f"resi_{s.t['no']}",
                                         filetypes=[("PDF", "*.pdf")], parent=s)
        if not p:
            return
        try:
            export_receipt_pdf(p, s.t, s.items, s.st)
        except Exception as e:
            return messagebox.showerror("PDF", str(e), parent=s)
        if messagebox.askyesno("PDF", "Resi PDF tersimpan. Buka sekarang untuk dicetak?", parent=s):
            open_file(p)


class KasirPage(Page):
    def build(s):
        s.st = s.db.settings()
        s.cart = s.app.cart
        s._last_met = "Tunai"
        s.grid_columnconfigure(0, weight=3, uniform="k")
        s.grid_columnconfigure(1, weight=2, uniform="k")
        s.grid_rowconfigure(0, weight=1)
        L = ctk.CTkFrame(s, fg_color="transparent")
        L.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        L.grid_columnconfigure(0, weight=1)
        L.grid_rowconfigure(1, weight=1)
        bar = card(L)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=10)
        s.q = s.e_q = search_box(r1, "🔍 Cari nama / scan kode lalu Enter...", 260, s.load_products)
        s.e_q.pack(side="left", padx=4)
        s.e_q.bind("<Return>", s.enter_search)
        s.fk = ctk.CTkOptionMenu(r1, values=["Semua Kategori"] + KATEGORI, width=160, fg_color="#DDF6F9",
                                 button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6", text_color=TEXT, command=lambda v: s.load_products())
        s.fk.pack(side="left", padx=4)
        btn(r1, "➕ Tambah ke Keranjang", s.add_selected, h=32).pack(side="right", padx=4)
        s.pt = Table(L)
        s.pt.grid(row=1, column=0, sticky="nsew")
        s.pt.tv.bind("<Double-1>", lambda e: s.add_selected())
        s.pt.tv.bind("<Return>", lambda e: s.add_selected())
        # ---- keranjang
        R = card(s)
        R.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        R.grid_columnconfigure(0, weight=1)
        R.grid_rowconfigure(1, weight=1)
        hd = ctk.CTkFrame(R, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="🛒 Keranjang", font=F(14, True), text_color=TEXT).pack(side="left")
        s.lb_cnt = ctk.CTkLabel(hd, text="0 item", font=F(10), text_color=MUTED)
        s.lb_cnt.pack(side="right")
        s.ct = Table(R, height=4)
        s.ct.grid(row=1, column=0, sticky="nsew", padx=10)
        s.ct.tv.bind("<Double-1>", lambda e: s.edit_qty())
        ab = ctk.CTkFrame(R, fg_color="transparent")
        ab.grid(row=2, column=0, sticky="ew", padx=10, pady=(6, 2))
        for t, c, k, w in [("＋", lambda: s.chg(1), "sky", 40), ("－", lambda: s.chg(-1), "sky", 40),
                           ("✏ Qty", s.edit_qty, "ghost", 70), ("🗑 Hapus", s.remove, "danger", 80),
                           ("Kosongkan", s.clear_cart, "ghost", 90)]:
            btn(ab, t, c, k, width=w, h=28, size=10).pack(side="left", padx=2)
        f = ctk.CTkFrame(R, fg_color="transparent")
        f.grid(row=3, column=0, sticky="ew", padx=14, pady=(6, 0))
        f.grid_columnconfigure(1, weight=1)
        names = ["Umum"] + [c["nama"] for c in s.db.all("SELECT nama FROM pelanggan ORDER BY nama")]
        s.v_pel, s.v_met = tk.StringVar(value="Umum"), tk.StringVar(value="Tunai")
        s.v_dsk, s.v_dtp, s.v_bayar = tk.StringVar(), tk.StringVar(value="Rp"), tk.StringVar()
        ctk.CTkLabel(f, text="Pelanggan", text_color=MUTED, font=F(11)).grid(row=0, column=0, sticky="w", pady=3)
        ctk.CTkOptionMenu(f, values=names, variable=s.v_pel, fg_color="#DDF6F9", button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6",
                          text_color=TEXT, height=28).grid(row=0, column=1, sticky="ew", padx=(8, 0), pady=3)
        ctk.CTkLabel(f, text="Metode", text_color=MUTED, font=F(11)).grid(row=1, column=0, sticky="w", pady=3)
        seg(f, values=METODE, sel="#10B981", variable=s.v_met, command=lambda v: s.recalc(),
                               height=28).grid(
            row=1, column=1, sticky="ew", padx=(8, 0), pady=3)
        ctk.CTkLabel(f, text="Diskon", text_color=MUTED, font=F(11)).grid(row=2, column=0, sticky="w", pady=3)
        dr = ctk.CTkFrame(f, fg_color="transparent")
        dr.grid(row=2, column=1, sticky="ew", padx=(8, 0), pady=3)
        dr.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(dr, textvariable=s.v_dsk, placeholder_text="0", height=28).grid(row=0, column=0, sticky="ew")
        seg(dr, values=["Rp", "%"], sel="#F59E0B", variable=s.v_dtp, command=lambda v: s.recalc(),
                               height=28, width=90).grid(
            row=0, column=1, padx=(6, 0))
        s.v_dsk.trace_add("write", s.recalc)
        # ---- total
        tt = ctk.CTkFrame(R, fg_color="#E8F8FA", corner_radius=10)
        tt.grid(row=4, column=0, sticky="ew", padx=14, pady=(8, 4))
        tt.grid_columnconfigure(1, weight=1)
        s.lb_sub, s.lb_dsk, s.lb_pjk = (ctk.CTkLabel(tt, text="Rp 0", font=F(11), text_color=TEXT, anchor="e") for _ in range(3))
        for i, (lbl, w) in enumerate([("Subtotal", s.lb_sub), ("Diskon", s.lb_dsk),
                                      (f"Pajak ({s.st['pajak']:g}%)", s.lb_pjk)]):
            ctk.CTkLabel(tt, text=lbl, font=F(11), text_color=MUTED).grid(row=i, column=0, sticky="w", padx=(12, 0), pady=(6 if i == 0 else 0, 0))
            w.grid(row=i, column=1, sticky="e", padx=12, pady=(6 if i == 0 else 0, 0))
        ctk.CTkLabel(tt, text="TOTAL", font=F(13, True), text_color=PRI_D).grid(row=3, column=0, sticky="w", padx=12, pady=(2, 8))
        s.lb_tot = ctk.CTkLabel(tt, text="Rp 0", font=F(24, True), text_color=PRI_D, anchor="e")
        s.lb_tot.grid(row=3, column=1, sticky="e", padx=12, pady=(2, 8))
        # ---- bayar
        by = ctk.CTkFrame(R, fg_color="transparent")
        by.grid(row=5, column=0, sticky="ew", padx=14, pady=(2, 0))
        by.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(by, text="Diterima", text_color=MUTED, font=F(11)).grid(row=0, column=0, sticky="w")
        s.e_bayar = ctk.CTkEntry(by, textvariable=s.v_bayar, placeholder_text="0", height=32, font=F(14, True), justify="right")
        s.e_bayar.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        s.e_bayar.bind("<FocusOut>", s.fmt_bayar)
        s.e_bayar.bind("<Return>", lambda e: (s.fmt_bayar(), s.checkout()))
        s.v_bayar.trace_add("write", s.recalc)
        qk = ctk.CTkFrame(by, fg_color="transparent")
        qk.grid(row=1, column=0, columnspan=2, sticky="e", pady=(4, 0))
        for t, v in [("Uang Pas", None), ("50rb", 50000), ("100rb", 100000), ("200rb", 200000)]:
            btn(qk, t, lambda v=v: s.quick(v), "ghost", h=26, size=10).pack(side="left", padx=2)
        s.lb_kem = ctk.CTkLabel(R, text="", font=F(13, True), text_color="#0F8A5F")
        s.lb_kem.grid(row=6, column=0, pady=(6, 0))
        btn(R, "💳  Bayar & Cetak Resi", s.checkout, width=250, h=46, size=13).grid(row=7, column=0, pady=(4, 14))
        s.load_products()
        s.refresh_cart()
        s.after(250, s.e_q.focus_set)

    # ---- daftar produk
    def load_products(s):
        s.rows = s.db.products(s.q.get().strip(), s.fk.get())
        tags = ["bad" if p["stok"] <= 0 else "low" if p["stok"] <= p["stok_min"] else None for p in s.rows]
        s.pt.load(["Kode", "Nama", "Kategori", "Harga", "Stok"],
                  [[p["kode"], p["nama"], p["kategori"], rp(p["harga_jual"]), f"{p['stok']} {p['satuan']}"] for p in s.rows],
                  {"Kode": 80, "Nama": 200, "Kategori": 130, "Harga": 100, "Stok": 80}, tags,
                  [p["id"] for p in s.rows], stretch="Nama")

    def enter_search(s, _=None):
        q = s.q.get().strip().lower()
        if not q or not s.rows:
            return
        exact = [p for p in s.rows if p["kode"].lower() == q]
        pick = exact[0] if exact else (s.rows[0] if len(s.rows) == 1 else None)
        if pick:
            s.add_product(pick)
            s.q.delete(0, "end")
            s.load_products()
        else:
            kids = s.pt.tv.get_children()
            if kids:
                s.pt.tv.focus_set()
                s.pt.tv.selection_set(kids[0])
                s.pt.tv.focus(kids[0])

    def add_selected(s):
        iid = s.pt.selected()
        if iid is None:
            return messagebox.showinfo("Kasir", "Pilih produk terlebih dahulu.")
        p = next((x for x in s.rows if str(x["id"]) == iid), None)
        if p:
            s.add_product(p)

    # ---- keranjang
    def add_product(s, p):
        cur = s.cart.get(p["id"])
        n = (cur["qty"] if cur else 0) + 1
        if p["stok"] <= 0:
            return messagebox.showwarning("Stok Habis", f"Stok '{p['nama']}' sedang habis.")
        if n > p["stok"]:
            return messagebox.showwarning("Stok", f"Stok '{p['nama']}' hanya {p['stok']} {p['satuan']}.")
        s.cart[p["id"]] = {"id": p["id"], "kode": p["kode"], "nama": p["nama"], "harga": p["harga_jual"],
                           "qty": n, "stok": p["stok"]}
        s.refresh_cart(p["id"])

    def refresh_cart(s, focus=None):
        items = list(s.cart.values())
        s.ct.load(["Item", "Qty", "Harga", "Subtotal"],
                  [[i["nama"], i["qty"], num_id(i["harga"]), num_id(i["qty"] * i["harga"])] for i in items],
                  {"Item": 140, "Qty": 45, "Harga": 80, "Subtotal": 90}, None, [i["id"] for i in items], stretch="Item")
        if focus is not None and s.ct.tv.exists(str(focus)):
            s.ct.tv.selection_set(str(focus))
            s.ct.tv.see(str(focus))
        s.lb_cnt.configure(text=f"{sum(i['qty'] for i in items)} item")
        s.recalc()

    def sel_item(s):
        iid = s.ct.selected()
        return s.cart.get(int(iid)) if iid else None

    def chg(s, d):
        it = s.sel_item()
        if not it:
            return
        n = it["qty"] + d
        if n <= 0:
            return s.remove()
        if n > it["stok"]:
            return messagebox.showwarning("Stok", f"Stok tersedia hanya {it['stok']}.")
        it["qty"] = n
        s.refresh_cart(it["id"])

    def edit_qty(s):
        it = s.sel_item()
        if not it:
            return
        v = ctk.CTkInputDialog(text=f"Jumlah untuk {it['nama']}:", title="Ubah Qty").get_input()
        if v is None:
            return
        n = parse_num(v, -1)
        if n < 0:
            return messagebox.showerror("Validasi", "Masukkan angka bulat.")
        if n == 0:
            return s.remove()
        if n > it["stok"]:
            return messagebox.showwarning("Stok", f"Stok tersedia hanya {it['stok']}.")
        it["qty"] = n
        s.refresh_cart(it["id"])

    def remove(s):
        it = s.sel_item()
        if it:
            s.cart.pop(it["id"], None)
            s.refresh_cart()

    def clear_cart(s):
        if s.cart and messagebox.askyesno("Kosongkan", "Kosongkan seluruh keranjang?"):
            s.cart.clear()
            s.refresh_cart()

    # ---- hitung
    def calc(s):
        sub = sum(i["qty"] * i["harga"] for i in s.cart.values())
        dv = parse_num(s.v_dsk.get())
        dsk = sub * min(dv, 100) / 100 if s.v_dtp.get() == "%" else min(dv, sub)
        dsk = int(round(dsk))
        pj = int(round((sub - dsk) * s.st["pajak"] / 100))
        return sub, dsk, pj, sub - dsk + pj

    def recalc(s, *_):
        sub, dsk, pj, tot = s.calc()
        s.lb_sub.configure(text=rp(sub))
        s.lb_dsk.configure(text="- " + rp(dsk))
        s.lb_pjk.configure(text=rp(pj))
        s.lb_tot.configure(text=rp(tot))
        met, prev = s.v_met.get(), s._last_met
        s._last_met = met                       # diset sebelum v_bayar.set agar trace tidak berulang tanpa henti
        if met != "Tunai":
            txt = num_id(tot)
            if s.v_bayar.get() != txt:
                s.v_bayar.set(txt)
        elif prev != "Tunai":
            s.v_bayar.set("")
        bayar = parse_num(s.v_bayar.get())
        if not s.cart:
            s.lb_kem.configure(text="")
        elif bayar >= tot:
            s.lb_kem.configure(text=f"Kembalian: {rp(bayar - tot)}", text_color="#0F8A5F")
        else:
            s.lb_kem.configure(text=f"Kurang: {rp(tot - bayar)}", text_color=ROSE)

    def fmt_bayar(self, _=None):
        v = parse_num(self.v_bayar.get(), None)
        if v is not None and self.v_bayar.get() != num_id(v):
            self.v_bayar.set(num_id(v))

    def quick(s, v):
        tot = s.calc()[3]
        if s.v_met.get() != "Tunai":
            return
        s.v_bayar.set(num_id(tot if v is None else v))

    def checkout(s):
        if not s.cart:
            return messagebox.showwarning("Kasir", "Keranjang masih kosong.")
        sub, dsk, pj, tot = s.calc()
        met, bayar = s.v_met.get(), parse_num(s.v_bayar.get())
        if met == "Tunai" and bayar < tot:
            return messagebox.showwarning("Pembayaran", "Uang diterima kurang dari total belanja.")
        if met != "Tunai":
            bayar = tot
        items = [{"id": i["id"], "qty": i["qty"], "harga": i["harga"]} for i in s.cart.values()]
        try:
            tid = s.db.create_sale(items, sub, dsk, pj, tot, bayar, met, s.v_pel.get(), s.app.user["nama"])
        except ValueError as e:
            return messagebox.showerror("Transaksi Gagal", str(e))
        s.cart.clear()
        s.v_dsk.set("")
        s.v_bayar.set("")
        s.v_met.set("Tunai")
        s._last_met = "Tunai"
        s.load_products()
        s.refresh_cart()
        ReceiptWindow(s.app, tid)


# ================================================================== FORM & BAR BERSAMA
class PeriodBar(ctk.CTkFrame):
    """Pemilih periode (preset + tanggal kustom YYYY-MM-DD)."""

    def __init__(s, master, on_change, default="30 Hari Terakhir"):
        super().__init__(master, fg_color="transparent")
        s.cb = on_change
        s.v1, s.v2 = tk.StringVar(), tk.StringVar()
        s.op = ctk.CTkOptionMenu(s, values=PERIODS, width=165, fg_color="#DDF6F9", button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6",
                                 text_color=TEXT, command=s.pick)
        s.op.pack(side="left", padx=4)
        ctk.CTkLabel(s, text="Dari", text_color=MUTED, font=F(11)).pack(side="left", padx=(8, 2))
        e1 = ctk.CTkEntry(s, textvariable=s.v1, width=100)
        e1.pack(side="left")
        ctk.CTkLabel(s, text="s/d", text_color=MUTED, font=F(11)).pack(side="left", padx=4)
        e2 = ctk.CTkEntry(s, textvariable=s.v2, width=100)
        e2.pack(side="left")
        for e in (e1, e2):
            e.bind("<Return>", s.custom)
        btn(s, "Terapkan", s.custom, "sky", h=30, size=10).pack(side="left", padx=6)
        s.op.set(default)
        s.pick(default, fire=False)

    def pick(s, v, fire=True):
        if v != "Kustom":
            a, b = period_range(v)
            s.v1.set(a.isoformat())
            s.v2.set(b.isoformat())
        if fire:
            s.cb()

    def custom(s, _=None):
        s.op.set("Kustom")
        s.cb()

    def range(s):
        try:
            a, b = dt.date.fromisoformat(s.v1.get().strip()), dt.date.fromisoformat(s.v2.get().strip())
        except ValueError:
            messagebox.showerror("Tanggal", "Format tanggal harus YYYY-MM-DD, contoh 2026-12-08.")
            return None
        return (b, a) if a > b else (a, b)


class SimpleForm(ctk.CTkToplevel):
    """Form teks sederhana: fields = [(key, label)]."""

    def __init__(s, master, title, fields, data, on_save, size="420x330"):
        super().__init__(master)
        s.title(title)
        s.geometry(size)
        s.configure(fg_color=BG)
        s.after(120, s.grab_set)
        s.on_save, s.vars = on_save, {}
        ctk.CTkLabel(s, text=title, font=F(16, True), text_color=TEXT).pack(pady=(14, 6))
        g = card(s)
        g.pack(fill="both", expand=True, padx=16, pady=8)
        g.grid_columnconfigure(1, weight=1)
        for i, (k, lab) in enumerate(fields):
            v = tk.StringVar(value=str(data.get(k, "") or ""))
            s.vars[k] = v
            ctk.CTkLabel(g, text=lab, text_color=MUTED, font=F(11)).grid(row=i, column=0, sticky="w", padx=(14, 8), pady=8)
            ctk.CTkEntry(g, textvariable=v).grid(row=i, column=1, sticky="ew", padx=(0, 14), pady=8)
        btn(s, "💾 Simpan", s.save).pack(pady=10)

    def save(s):
        try:
            s.on_save({k: v.get().strip() for k, v in s.vars.items()})
            s.destroy()
        except ValueError as e:
            messagebox.showerror("Validasi", str(e), parent=s)


class ProdukForm(ctk.CTkToplevel):
    def __init__(s, master, db, data, on_save):
        super().__init__(master)
        s.db, s.on_save, s.vars, s.new = db, on_save, {}, not data
        s.title("Data Produk")
        s.geometry("560x430")
        s.configure(fg_color=BG)
        s.after(120, s.grab_set)
        ctk.CTkLabel(s, text="Form Produk" + (" Baru" if s.new else ""), font=F(16, True), text_color=TEXT).pack(pady=(14, 6))
        g = card(s)
        g.pack(fill="both", expand=True, padx=16, pady=8)
        g.grid_columnconfigure((1, 3), weight=1)
        fields = [("kode", "Kode"), ("kategori", "Kategori"), ("nama", "Nama Produk"), ("satuan", "Satuan"),
                  ("harga_beli", "Harga Beli (Rp)"), ("harga_jual", "Harga Jual (Rp)"), ("stok", "Stok"),
                  ("stok_min", "Stok Minimum")]
        for i, (f, lab) in enumerate(fields):
            r, c = divmod(i, 2)
            raw = data.get(f)
            if f in ("harga_beli", "harga_jual") and raw is not None:
                raw = int(raw)
            v = tk.StringVar(value="" if raw is None else str(raw))
            s.vars[f] = v
            ctk.CTkLabel(g, text=lab, text_color=MUTED, font=F(11)).grid(row=r, column=c * 2, sticky="w", padx=(14, 6), pady=8)
            if f == "kategori":
                w = cbx(g, values=KATEGORI, variable=v, width=170, command=s.on_kat)
                if not v.get():
                    v.set(KATEGORI[0])
            elif f == "satuan":
                w = cbx(g, values=SATUAN, variable=v, width=170)
                if not v.get():
                    v.set("ekor")
            else:
                w = ctk.CTkEntry(g, textvariable=v, width=170)
            w.grid(row=r, column=c * 2 + 1, sticky="ew", padx=(0, 12), pady=8)
        if s.new:
            s.vars["kode"].set(db.next_kode(s.vars["kategori"].get()))
            s.vars["stok"].set("0")
            s.vars["stok_min"].set("5")
        ctk.CTkLabel(s, text="Harga ditulis angka tanpa titik, contoh: 35000", font=F(10), text_color=MUTED).pack()
        btn(s, "💾 Simpan", s.save).pack(pady=10)

    def on_kat(s, v):
        if s.new:
            s.vars["kode"].set(s.db.next_kode(v))

    def save(s):
        try:
            d = {k: v.get() for k, v in s.vars.items()}
            for k in ("harga_beli", "harga_jual", "stok", "stok_min"):
                d[k] = parse_num(d[k])
            s.on_save(validate_product(d))
            s.destroy()
        except sqlite3.IntegrityError:
            messagebox.showerror("Validasi", "Kode produk sudah digunakan.", parent=s)
        except ValueError as e:
            messagebox.showerror("Validasi", str(e), parent=s)


def after_export(p, what="Berkas"):
    if messagebox.askyesno("Export", f"{what} tersimpan.\nBuka sekarang?"):
        open_file(p)


# ================================================================== PRODUK & STOK
class ProdukPage(Page):
    LABEL = {"kode": "Kode", "nama": "Nama", "kategori": "Kategori", "satuan": "Satuan", "harga_beli": "Harga Beli",
             "harga_jual": "Harga Jual", "stok": "Stok", "stok_min": "Stok Min"}

    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=(10, 4))
        s.q = search_box(r1, "🔍 Cari kode / nama...", 240, lambda: s.load())
        s.q.pack(side="left", padx=4)
        om = dict(fg_color="#DDF6F9", button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6", text_color=TEXT, command=lambda v: s.load())
        s.fk = ctk.CTkOptionMenu(r1, values=["Semua Kategori"] + KATEGORI, width=170, **om)
        s.fk.pack(side="left", padx=4)
        s.fs = ctk.CTkOptionMenu(r1, values=["Semua Stok", "Stok Menipis", "Stok Habis"], width=140, **om)
        s.fs.pack(side="left", padx=4)
        s.cnt = ctk.CTkLabel(r1, text="", text_color=MUTED)
        s.cnt.pack(side="right", padx=8)
        r2 = ctk.CTkFrame(bar, fg_color="transparent")
        r2.pack(fill="x", padx=10, pady=(0, 10))
        for t, c, k in [("➕ Tambah", s.add, "primary"), ("✏ Edit", s.edit, "sky"), ("📦 Stok Masuk", s.stock, "sky"),
                        ("🗑 Hapus", s.delete, "danger"), ("📥 Import", s.imp, "ghost"), ("📤 Export", s.exp, "ghost"),
                        ("📄 Template", s.tpl, "ghost"), ("⚡ Data Contoh", s.app.load_dummy, "primary")]:
            btn(r2, t, c, k, h=30).pack(side="left", padx=3)
        s.tb = Table(s)
        s.tb.grid(row=1, column=0, sticky="nsew")
        s.tb.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()

    def load(s):
        rows = s.db.products(s.q.get().strip(), s.fk.get())
        f = s.fs.get()
        if f == "Stok Menipis":
            rows = [r for r in rows if r["stok"] <= r["stok_min"]]
        elif f == "Stok Habis":
            rows = [r for r in rows if r["stok"] <= 0]
        tags = ["bad" if r["stok"] <= 0 else "low" if r["stok"] <= r["stok_min"] else None for r in rows]
        mg = lambda r: f"{(r['harga_jual'] - r['harga_beli']) / r['harga_jual'] * 100:.0f}%" if r["harga_jual"] else "-"
        s.tb.load(["Kode", "Nama", "Kategori", "Satuan", "Harga Beli", "Harga Jual", "Margin", "Stok", "Stok Min"],
                  [[r["kode"], r["nama"], r["kategori"], r["satuan"], rp(r["harga_beli"]), rp(r["harga_jual"]), mg(r),
                    r["stok"], r["stok_min"]] for r in rows],
                  {"Kode": 80, "Nama": 200, "Kategori": 140, "Satuan": 70, "Harga Beli": 105, "Harga Jual": 105,
                   "Margin": 70, "Stok": 60, "Stok Min": 75}, tags, [r["id"] for r in rows], stretch="Nama")
        s.cnt.configure(text=f"{len(rows)} produk")

    def _save(s, d, id_=None):
        if id_ is None and s.db.one("SELECT 1 AS x FROM produk WHERE kode=?", (d["kode"],)):
            raise ValueError("Kode produk sudah digunakan.")
        s.db.upsert_product(d, id_)
        s.load()

    def add(s):
        ProdukForm(s, s.db, {}, lambda d: s._save(d))

    def edit(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih produk terlebih dahulu.")
        ProdukForm(s, s.db, s.db.one("SELECT * FROM produk WHERE id=?", (iid,)), lambda d: s._save(d, int(iid)))

    def delete(s):
        iid = s.tb.selected()
        if iid and messagebox.askyesno("Hapus", "Hapus produk terpilih?\n(Riwayat transaksi tetap tersimpan.)"):
            s.db.delete_product(int(iid))
            s.load()

    def stock(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih produk terlebih dahulu.")
        p = s.db.one("SELECT * FROM produk WHERE id=?", (iid,))
        v = ctk.CTkInputDialog(text=f"Jumlah stok masuk untuk {p['nama']}\n(stok saat ini {p['stok']}; minus = koreksi):",
                               title="Stok Masuk").get_input()
        if v is None:
            return
        try:
            n = int(v.strip())
            assert n != 0
        except Exception:
            return messagebox.showerror("Validasi", "Masukkan bilangan bulat selain 0.")
        s.db.add_stock(int(iid), n, "Restok manual" if n > 0 else "Koreksi stok")
        s.load()

    def df(s):
        rows = s.db.products()
        return pd.DataFrame([{s.LABEL[c]: r[c] for c in PROD_COLS} for r in rows], columns=[s.LABEL[c] for c in PROD_COLS])

    def exp(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")],
                                         initialfile="data_produk")
        if p:
            try:
                d = s.df()
                d.to_csv(p, index=False, encoding="utf-8-sig") if p.endswith(".csv") else d.to_excel(p, index=False)
            except Exception as e:
                return messagebox.showerror("Export", str(e))
            after_export(p, "Data produk")

    def tpl(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                         initialfile="template_import_produk")
        if p:
            ex = [{"Kode": "IKN-901", "Nama": "Cupang Halfmoon Red", "Kategori": "Ikan Hias", "Satuan": "ekor",
                   "Harga Beli": 15000, "Harga Jual": 35000, "Stok": 20, "Stok Min": 5},
                  {"Kode": "PKN-901", "Nama": "Pelet Cupang 20g", "Kategori": "Pakan", "Satuan": "pcs",
                   "Harga Beli": 9000, "Harga Jual": 18000, "Stok": 30, "Stok Min": 8}]
            pd.DataFrame(ex).to_excel(p, index=False)
            messagebox.showinfo("Template", "Template disimpan. Isi sesuai contoh lalu gunakan tombol Import.")

    def imp(s):
        p = filedialog.askopenfilename(filetypes=[("Excel/CSV", "*.xlsx *.xls *.csv")])
        if not p:
            return
        try:
            df = pd.read_csv(p) if p.lower().endswith(".csv") else pd.read_excel(p)
        except Exception as e:
            return messagebox.showerror("Import", f"Gagal membaca file:\n{e}")
        norm = lambda x: str(x).lower().replace(" ", "").replace("_", "")
        alias = {norm(v): k for k, v in s.LABEL.items()}
        alias.update({norm(c): c for c in PROD_COLS})
        df = df.rename(columns={c: alias[norm(c)] for c in df.columns if norm(c) in alias})
        miss = [s.LABEL[c] for c in ("kode", "nama", "harga_jual") if c not in df.columns]
        if miss:
            return messagebox.showerror("Import", "Kolom wajib tidak ditemukan: " + ", ".join(miss))
        ok, errs = 0, []
        for i, r in df.iterrows():
            try:
                row = {k: ("" if pd.isna(v) else v) for k, v in r.to_dict().items()}
                s.db.upsert_product(validate_product(row))
                ok += 1
            except Exception as e:
                errs.append(f"Baris {i + 2}: {e}")
        s.load()
        msg = f"Berhasil: {ok} produk. Gagal: {len(errs)}."
        if errs:
            msg += "\n\n" + "\n".join(errs[:8]) + ("\n..." if len(errs) > 8 else "")
        messagebox.showinfo("Hasil Import", msg)


# ================================================================== PELANGGAN
class PelangganPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=10)
        s.q = search_box(r1, "🔍 Cari nama / no. HP...", 240, lambda: s.load())
        s.q.pack(side="left", padx=4)
        for t, c, k in [("➕ Tambah", s.add, "primary"), ("✏ Edit", s.edit, "sky"), ("🗑 Hapus", s.delete, "danger")]:
            btn(r1, t, c, k, h=30).pack(side="left", padx=3)
        s.cnt = ctk.CTkLabel(r1, text="", text_color=MUTED)
        s.cnt.pack(side="right", padx=8)
        s.tb = Table(s)
        s.tb.grid(row=1, column=0, sticky="nsew")
        s.tb.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()

    FIELDS = [("nama", "Nama"), ("hp", "No. HP"), ("alamat", "Alamat")]

    def load(s):
        q = s.q.get().lower().strip()
        rows = [r for r in s.db.customers() if not q or q in r["nama"].lower() or q in (r["hp"] or "")]
        s.tb.load(["Nama", "No. HP", "Alamat", "Transaksi", "Total Belanja"],
                  [[r["nama"], r["hp"], r["alamat"], r["jml"], rp(r["belanja"])] for r in rows],
                  {"Nama": 180, "No. HP": 130, "Alamat": 260, "Transaksi": 90, "Total Belanja": 130},
                  None, [r["id"] for r in rows], stretch="Alamat")
        s.cnt.configure(text=f"{len(rows)} pelanggan")

    def _save(s, d, id_=None):
        if not d["nama"]:
            raise ValueError("Nama pelanggan wajib diisi.")
        if d["nama"].lower() == "umum":
            raise ValueError("Nama 'Umum' sudah dipakai sistem untuk pembeli tanpa data.")
        s.db.upsert_customer(d, id_)
        s.load()

    def add(s):
        SimpleForm(s, "Pelanggan Baru", s.FIELDS, {}, lambda d: s._save(d))

    def edit(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih pelanggan terlebih dahulu.")
        d = s.db.one("SELECT * FROM pelanggan WHERE id=?", (iid,))
        SimpleForm(s, "Edit Pelanggan", s.FIELDS, d, lambda n: s._save(n, int(iid)))

    def delete(s):
        iid = s.tb.selected()
        if iid and messagebox.askyesno("Hapus", "Hapus pelanggan terpilih?\n(Riwayat transaksi tetap tersimpan.)"):
            s.db.q("DELETE FROM pelanggan WHERE id=?", (iid,))
            s.load()


# ================================================================== RIWAYAT TRANSAKSI
class TrxPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=3)
        s.grid_rowconfigure(2, weight=2)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=(10, 4))
        s.pb = PeriodBar(r1, s.load, "7 Hari Terakhir")
        s.pb.pack(side="left")
        s.q = search_box(r1, "🔍 No / pelanggan / kasir", 190, lambda: s.load())
        s.q.pack(side="left", padx=6)
        s.fs = ctk.CTkOptionMenu(r1, values=["Semua Status", "Selesai", "Batal"], width=130, fg_color="#DDF6F9",
                                 button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6", text_color=TEXT, command=lambda v: s.load())
        s.fs.pack(side="left", padx=4)
        r2 = ctk.CTkFrame(bar, fg_color="transparent")
        r2.pack(fill="x", padx=10, pady=(0, 10))
        for t, c, k in [("🧾 Lihat / Cetak Resi", s.show_receipt, "primary"), ("✖ Batalkan Transaksi", s.void, "danger"),
                        ("📤 Export", s.exp, "ghost")]:
            btn(r2, t, c, k, h=30).pack(side="left", padx=3)
        s.sum = ctk.CTkLabel(r2, text="", text_color=MUTED, font=F(11))
        s.sum.pack(side="right", padx=8)
        s.tb = Table(s, height=8)
        s.tb.grid(row=1, column=0, sticky="nsew")
        s.tb.tv.bind("<Double-1>", lambda e: s.show_receipt())
        s.tb.tv.bind("<<TreeviewSelect>>", lambda e: s.detail())
        dc = ctk.CTkFrame(s, fg_color="transparent")
        dc.grid(row=2, column=0, sticky="nsew", pady=(10, 0))
        dc.grid_columnconfigure(0, weight=1)
        dc.grid_rowconfigure(1, weight=1)
        s.dl = ctk.CTkLabel(dc, text="Detail Item  (pilih transaksi di atas)", font=F(12, True), text_color=TEXT)
        s.dl.grid(row=0, column=0, sticky="w", pady=(0, 4))
        s.dt = Table(dc, height=4)
        s.dt.grid(row=1, column=0, sticky="nsew")
        s.load()

    def load(s):
        rg = s.pb.range()
        if not rg:
            return
        s.rows = s.db.trx_list(rg[0], rg[1], s.q.get().strip(), s.fs.get())
        s.tb.load(["No Transaksi", "Waktu", "Pelanggan", "Kasir", "Metode", "Subtotal", "Diskon", "Total", "Status"],
                  [[r["no"], fmt_dt(r["tgl"]), r["pelanggan"], r["kasir"], r["metode"], rp(r["subtotal"]),
                    rp(r["diskon"]), rp(r["total"]), r["status"]] for r in s.rows],
                  {"No Transaksi": 140, "Waktu": 125, "Pelanggan": 140, "Kasir": 120, "Metode": 80, "Subtotal": 105,
                   "Diskon": 85, "Total": 110, "Status": 80},
                  ["bad" if r["status"] == "Batal" else None for r in s.rows], [r["id"] for r in s.rows], stretch="Pelanggan")
        ok = [r for r in s.rows if r["status"] == "Selesai"]
        s.sum.configure(text=f"{len(s.rows)} transaksi  •  total selesai {rp(sum(r['total'] for r in ok))}")
        s.detail()

    def detail(s):
        iid = s.tb.selected()
        if iid is None:
            s.dt.load(["Produk", "Qty", "Harga", "Subtotal"], [])
            s.dl.configure(text="Detail Item  (pilih transaksi di atas)")
            return
        t, items = s.db.trx(int(iid))
        s.dl.configure(text=f"Detail Item  •  {t['no']}  •  {t['status']}")
        s.dt.load(["Produk", "Qty", "Harga", "Subtotal"],
                  [[i["nama"], i["qty"], rp(i["harga"]), rp(i["subtotal"])] for i in items],
                  {"Produk": 300, "Qty": 60, "Harga": 110, "Subtotal": 120}, stretch="Produk")

    def show_receipt(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih transaksi terlebih dahulu.")
        ReceiptWindow(s.app, int(iid))

    def void(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih transaksi terlebih dahulu.")
        t = s.db.one("SELECT * FROM transaksi WHERE id=?", (iid,))
        if t["status"] == "Batal":
            return messagebox.showinfo("Info", "Transaksi ini sudah dibatalkan.")
        if messagebox.askyesno("Batalkan Transaksi", f"Batalkan {t['no']} senilai {rp(t['total'])}?\n"
                                                     "Stok barang akan dikembalikan."):
            s.db.void_sale(int(iid))
            s.load()

    def exp(s):
        if not s.rows:
            return messagebox.showinfo("Export", "Tidak ada data untuk diekspor.")
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")],
                                         initialfile="riwayat_transaksi")
        if p:
            d = pd.DataFrame([{"No Transaksi": r["no"], "Waktu": fmt_dt(r["tgl"]), "Pelanggan": r["pelanggan"],
                               "Kasir": r["kasir"], "Metode": r["metode"], "Subtotal": r["subtotal"],
                               "Diskon": r["diskon"], "Pajak": r["pajak"], "Total": r["total"], "Status": r["status"]}
                              for r in s.rows])
            d.to_csv(p, index=False, encoding="utf-8-sig") if p.endswith(".csv") else d.to_excel(p, index=False)
            after_export(p, "Riwayat transaksi")


# ================================================================== PENGELUARAN
class PengeluaranPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(2, weight=1)
        fc = card(s)
        fc.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(fc, text="Catat Pengeluaran", font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 2))
        r = ctk.CTkFrame(fc, fg_color="transparent")
        r.pack(fill="x", padx=10, pady=(0, 12))
        s.vt, s.vk, s.vn, s.vj = (tk.StringVar() for _ in range(4))
        s.vt.set(dt.date.today().isoformat())
        s.vk.set(BIAYA[0])

        def col(lab, mk):
            f = ctk.CTkFrame(r, fg_color="transparent")
            f.pack(side="left", padx=4)
            ctk.CTkLabel(f, text=lab, text_color=MUTED, font=F(10)).pack(anchor="w")
            mk(f).pack()
        col("Tanggal (YYYY-MM-DD)", lambda f: ctk.CTkEntry(f, textvariable=s.vt, width=140))
        col("Kategori", lambda f: cbx(f, values=BIAYA, variable=s.vk, width=180))
        col("Keterangan", lambda f: ctk.CTkEntry(f, textvariable=s.vn, width=240))
        col("Jumlah (Rp)", lambda f: ctk.CTkEntry(f, textvariable=s.vj, width=140))
        bf = ctk.CTkFrame(r, fg_color="transparent")
        bf.pack(side="left", padx=6)
        ctk.CTkLabel(bf, text=" ", font=F(10)).pack()
        btn(bf, "➕ Simpan", s.add, h=32).pack()
        bar = card(s)
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        r2 = ctk.CTkFrame(bar, fg_color="transparent")
        r2.pack(fill="x", padx=10, pady=10)
        s.pb = PeriodBar(r2, s.load, "Bulan Ini")
        s.pb.pack(side="left")
        btn(r2, "🗑 Hapus", s.delete, "danger", h=30).pack(side="left", padx=6)
        s.sum = ctk.CTkLabel(r2, text="", font=F(12, True), text_color=PRI_D)
        s.sum.pack(side="right", padx=8)
        s.tb = Table(s)
        s.tb.grid(row=2, column=0, sticky="nsew")
        s.load()

    def load(s):
        rg = s.pb.range()
        if not rg:
            return
        rows = s.db.all("SELECT * FROM pengeluaran WHERE tgl BETWEEN ? AND ? ORDER BY tgl DESC, id DESC",
                        (rg[0].isoformat(), rg[1].isoformat()))
        s.tb.load(["Tanggal", "Kategori", "Keterangan", "Jumlah"],
                  [[r["tgl"], r["kategori"], r["ket"], rp(r["jumlah"])] for r in rows],
                  {"Tanggal": 110, "Kategori": 170, "Keterangan": 320, "Jumlah": 130}, None, [r["id"] for r in rows],
                  stretch="Keterangan")
        s.sum.configure(text=f"Total: {rp(sum(r['jumlah'] for r in rows))}  ({len(rows)} catatan)")

    def add(s):
        try:
            d = dt.date.fromisoformat(s.vt.get().strip())
        except ValueError:
            return messagebox.showerror("Validasi", "Tanggal harus berformat YYYY-MM-DD.")
        j = parse_num(s.vj.get())
        if j <= 0:
            return messagebox.showerror("Validasi", "Jumlah harus lebih dari 0.")
        s.db.add_expense(d.isoformat(), s.vk.get().strip() or "Lainnya", s.vn.get().strip(), j)
        s.vn.set("")
        s.vj.set("")
        s.load()

    def delete(s):
        iid = s.tb.selected()
        if iid and messagebox.askyesno("Hapus", "Hapus catatan pengeluaran terpilih?"):
            s.db.q("DELETE FROM pengeluaran WHERE id=?", (iid,))
            s.load()


# ================================================================== LAPORAN
class LaporanPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        r = ctk.CTkFrame(bar, fg_color="transparent")
        r.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(r, text="Periode laporan", font=F(12, True), text_color=TEXT).pack(side="left", padx=(6, 4))
        s.pb = PeriodBar(r, s.refresh, "30 Hari Terakhir")
        s.pb.pack(side="left")
        s.body = ctk.CTkFrame(s, fg_color="transparent")
        s.body.grid(row=1, column=0, sticky="nsew")
        s.rep = None
        s.refresh()

    def refresh(s):
        rg = s.pb.range()
        if not rg:
            return
        for w in s.body.winfo_children():
            w.destroy()
        s.rep = rep = report_data(s.db, rg[0], rg[1])
        k = rep["kpi"]
        b = s.body
        b.grid_columnconfigure(0, weight=3, uniform="l")
        b.grid_columnconfigure(1, weight=2, uniform="l")
        b.grid_rowconfigure(1, weight=1)
        items = [("Penjualan Bersih", rp(k["omzet"]), f"{k['jml_trx']} transaksi", "💰", KCOL[0], TINTS[0], k["omzet"], rp),
                 ("Laba Kotor", rp(k["laba_kotor"]), f"modal {kfmt(k['hpp'])}", "📈", KCOL[1], TINTS[1], k["laba_kotor"], rp),
                 ("Pengeluaran", rp(k["biaya"]), "biaya operasional", "💸", KCOL[2], TINTS[2], k["biaya"], rp),
                 ("Laba Bersih", rp(k["laba_bersih"]), "laba kotor - biaya", "🏆", KCOL[3], TINTS[3], k["laba_bersih"], rp),
                 ("Rata-rata / Transaksi", rp(k["rata"]), f"{k['jml_item']} barang terjual", "🧮", KCOL[4], TINTS[4], k["rata"], rp)]
        kpi_cards(b, items, h=96).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        lf = ctk.CTkFrame(b, fg_color="transparent")
        lf.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        lf.grid_columnconfigure(0, weight=1)
        lf.grid_rowconfigure(2, weight=1)
        c1 = Chart(lf, 5, 2.4, fixed=240)
        c1.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        c1.anim(lambda ax, kk: trend_chart(ax, rep["daily"], "Tren Penjualan Bersih", kk), 10)
        ctk.CTkLabel(lf, text="Produk Terlaris", font=F(13, True), text_color=TEXT).grid(row=1, column=0, sticky="w", pady=(0, 4))
        t = Table(lf, height=6)
        t.grid(row=2, column=0, sticky="nsew")
        tp = rep["top"].head(30)
        t.load(["No", "Kode", "Produk", "Kategori", "Qty", "Omzet", "Laba"],
               [[i + 1, r["kode"], r["nama"], r["kategori"], int(r["qty"]), rp(r["omzet"]), rp(r["laba"])]
                for i, (_, r) in enumerate(tp.iterrows())],
               {"No": 45, "Kode": 80, "Produk": 190, "Kategori": 130, "Qty": 55, "Omzet": 110, "Laba": 110}, stretch="Produk")
        rf = ctk.CTkFrame(b, fg_color="transparent")
        rf.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        rf.grid_columnconfigure(0, weight=1)
        rf.grid_rowconfigure(2, weight=1)
        sg = seg(rf, values=["Kategori", "Metode Bayar"], sel="#06B6D4", )
        sg.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        c2 = Chart(rf, 4, 2, fixed=220)
        c2.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        def don(v):
            ser, ttl = (rep["cat"], "Penjualan per Kategori") if v == "Kategori" else (rep["method"], "Penjualan per Metode Bayar")
            c2.draw(lambda ax: donut(ax, ser, ttl))
        sg.configure(command=don)
        sg.set("Kategori")
        don("Kategori")
        ex = card(rf)
        ex.grid(row=2, column=0, sticky="nsew")
        ex.grid_columnconfigure(0, weight=1)
        ex.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(ex, text="Ekspor & Cetak Laporan", font=F(13, True), text_color=TEXT).grid(
            row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        sf = ctk.CTkScrollableFrame(ex, fg_color="transparent", corner_radius=0, height=120,
                                    scrollbar_button_color="#BDEBF1", scrollbar_button_hover_color="#8FD9E3")
        sf.grid(row=1, column=0, sticky="nsew", padx=(6, 2), pady=(0, 8))
        for ic, ti, de, cmd, kind, lb in [
                ("📗", "Excel Lengkap", "Ringkasan, transaksi, item, stok & biaya", s.xls, "primary", "Unduh"),
                ("📕", "PDF Laporan", "Siap cetak, lengkap dengan grafik", s.pdf, "primary", "Unduh"),
                ("🖨", "Cetak Laporan", "Buka PDF laporan untuk dicetak", s.print_pdf, "coral", "Cetak"),
                ("📄", "CSV Transaksi", "Data ringkas untuk olah lanjut", s.csv, "sky", "Unduh"),
                ("📝", "Ringkasan Teks", "Untuk WhatsApp / dokumen", s.txt, "sky", "Unduh")]:
            rr = ctk.CTkFrame(sf, fg_color="#F5FBFC", corner_radius=10)
            rr.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(rr, text=ic, width=38, height=38, corner_radius=10, fg_color="#E0F7FA", font=F(16)).pack(side="left", padx=8, pady=8)
            btn(rr, lb, cmd, kind, h=30).pack(side="right", padx=10)
            tb = ctk.CTkFrame(rr, fg_color="transparent")
            tb.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(tb, text=ti, font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(tb, text=de, font=F(10), text_color=MUTED, wraplength=170, justify="left", anchor="w").pack(anchor="w")

    def path(s, ext, name):
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=name)

    def xls(s):
        if s.rep and (p := s.path(".xlsx", f"laporan_{s.rep['d1']}_{s.rep['d2']}")):
            try:
                export_excel(p, s.rep, s.db)
            except Exception as e:
                return messagebox.showerror("Excel", str(e))
            after_export(p, "Laporan Excel")

    def pdf(s):
        if s.rep and (p := s.path(".pdf", f"laporan_{s.rep['d1']}_{s.rep['d2']}")):
            try:
                export_pdf(p, s.rep, s.db.settings())
            except Exception as e:
                return messagebox.showerror("PDF", str(e))
            after_export(p, "Laporan PDF")

    def print_pdf(s):
        if not s.rep:
            return
        p = os.path.join(tempfile.gettempdir(), f"laporan_{s.rep['d1']}_{s.rep['d2']}.pdf")
        try:
            export_pdf(p, s.rep, s.db.settings())
        except Exception as e:
            return messagebox.showerror("PDF", str(e))
        open_file(p)
        messagebox.showinfo("Cetak", "Laporan dibuka di penampil PDF.\nTekan Ctrl+P untuk mencetak.")

    def csv(s):
        if s.rep and (p := s.path(".csv", f"transaksi_{s.rep['d1']}_{s.rep['d2']}")):
            trx_frame(s.rep).to_csv(p, index=False, encoding="utf-8-sig")
            after_export(p, "CSV")

    def txt(s):
        if s.rep and (p := s.path(".txt", f"ringkasan_{s.rep['d1']}_{s.rep['d2']}")):
            with open(p, "w", encoding="utf-8") as f:
                f.write(report_text(s.rep, s.db.settings()))
            after_export(p, "Ringkasan")


# ================================================================== PENGATURAN
class SettingPage(ScrollPage):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1)
        st = s.db.settings()
        a = card(s)
        a.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ctk.CTkLabel(a, text="Identitas Toko & Resi", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 6))
        s.v = {k: tk.StringVar(value=str(st[k])) for k in ("toko", "alamat", "telp", "footer", "pajak", "prefix")}
        for lbl, k in [("Nama Toko", "toko"), ("Alamat", "alamat"), ("No. Telepon / WA", "telp"),
                       ("Pesan Penutup Resi", "footer"), ("Pajak / PPN (%) - 0 = nonaktif", "pajak"),
                       ("Awalan Nomor Transaksi", "prefix")]:
            ctk.CTkLabel(a, text=lbl, text_color=MUTED, font=F(11)).pack(anchor="w", padx=18)
            ctk.CTkEntry(a, textvariable=s.v[k]).pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkLabel(a, text="Ukuran Kertas Printer Thermal", text_color=MUTED, font=F(11)).pack(anchor="w", padx=18)
        s.v["kertas"] = tk.StringVar(value=f"{st['kertas']} mm")
        seg(a, values=["58 mm", "80 mm"], sel=CORAL, variable=s.v["kertas"], ).pack(fill="x", padx=18, pady=(0, 12))
        row = ctk.CTkFrame(a, fg_color="transparent")
        row.pack(anchor="w", padx=18, pady=(0, 16))
        btn(row, "💾 Simpan Pengaturan", s.save).pack(side="left")
        btn(row, "🧾 Pratinjau Resi Terakhir", s.preview, "sky", h=34).pack(side="left", padx=8)
        b = card(s)
        b.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ctk.CTkLabel(b, text="Backup, Restore & Data", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 6))
        for t, c, k in [("💾 Backup Database (.db)", s.bk_db, "sky"), ("🧾 Backup JSON (produk & pelanggan)", s.bk_json, "sky"),
                        ("♻ Restore dari JSON", s.rs_json, "ghost"), ("⚡ Isi Data Contoh", s.app.load_dummy, "ghost"),
                        ("🧹 Hapus Seluruh Riwayat Transaksi", s.reset_trx, "danger"),
                        ("⚠ Reset Total (produk, transaksi, pengaturan)", s.reset_all, "danger")]:
            btn(b, t, c, k).pack(fill="x", padx=18, pady=4)
        p = card(s)
        p.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(12, 0))
        ctk.CTkLabel(p, text="Ganti Password Saya", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        s.pw = tk.StringVar()
        ctk.CTkLabel(p, text="Password baru (min. 6 karakter)", text_color=MUTED, font=F(11)).pack(anchor="w", padx=18)
        r = ctk.CTkFrame(p, fg_color="transparent")
        r.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkEntry(r, textvariable=s.pw, show="•", width=250).pack(side="left")
        btn(r, "Perbarui", s.chpw, "ghost").pack(side="left", padx=8)
        u = card(s)
        u.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(12, 0))
        ctk.CTkLabel(u, text="Akun Kasir", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        s.nr = tk.StringVar(value="kasir")
        r1 = ctk.CTkFrame(u, fg_color="transparent")
        r1.pack(fill="x", padx=18)
        s.nu = ctk.CTkEntry(r1, placeholder_text="Username", width=120)
        s.nu.pack(side="left", padx=(0, 4))
        s.nn = ctk.CTkEntry(r1, placeholder_text="Nama lengkap", width=140)
        s.nn.pack(side="left", padx=4)
        s.np = ctk.CTkEntry(r1, placeholder_text="Password (min. 6)", show="•", width=130)
        s.np.pack(side="left", padx=4)
        r2 = ctk.CTkFrame(u, fg_color="transparent")
        r2.pack(fill="x", padx=18, pady=(6, 4))
        seg(r2, values=["kasir", "admin"], sel="#8B5CF6", variable=s.nr, width=140).pack(side="left")
        btn(r2, "➕ Tambah Akun", s.add_user, "sky", h=32).pack(side="left", padx=8)
        r3 = ctk.CTkFrame(u, fg_color="transparent")
        r3.pack(fill="x", padx=18, pady=(2, 14))
        s.du = tk.StringVar()
        s.om_user = ctk.CTkOptionMenu(r3, values=s.user_names(), variable=s.du, fg_color="#DDF6F9", button_color="#06B6D4", button_hover_color=PRI_D, dropdown_hover_color="#CFF1F6",
                                      text_color=TEXT, width=200)
        s.om_user.pack(side="left")
        btn(r3, "🗑 Hapus Akun", s.del_user, "danger", h=32).pack(side="left", padx=8)

    def user_names(s):
        return [f"{u['username']}" for u in s.db.users()] or ["-"]

    def refresh_users(s):
        names = s.user_names()
        s.om_user.configure(values=names)
        s.du.set(names[0])

    def save(s):
        try:
            pj = float(s.v["pajak"].get().replace(",", "."))
            assert 0 <= pj <= 100
        except Exception:
            return messagebox.showerror("Validasi", "Pajak harus berupa angka 0 sampai 100.")
        if not s.v["toko"].get().strip():
            return messagebox.showerror("Validasi", "Nama toko wajib diisi.")
        for k in ("toko", "alamat", "telp", "footer", "prefix"):
            s.db.set(k, s.v[k].get().strip())
        s.db.set("pajak", pj)
        s.db.set("kertas", "58" if s.v["kertas"].get().startswith("58") else "80")
        messagebox.showinfo("Pengaturan", "Pengaturan tersimpan.")
        s.app.show_main()
        s.app.show("setting")

    def preview(s):
        r = s.db.one("SELECT id FROM transaksi ORDER BY id DESC LIMIT 1")
        if not r:
            return messagebox.showinfo("Resi", "Belum ada transaksi. Lakukan satu transaksi di menu Kasir.")
        ReceiptWindow(s.app, r["id"])

    def bk_db(s):
        p = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"backup_aquakasir_{dt.date.today()}")
        if p:
            dst = sqlite3.connect(p)
            s.db.c.backup(dst)
            dst.close()
            messagebox.showinfo("Backup", "Database dicadangkan.\nUntuk restore, ganti berkas aquakasir.db dengan berkas backup ini.")

    def bk_json(s):
        p = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"backup_aquakasir_{dt.date.today()}")
        if p:
            s.db.export_json(p)
            messagebox.showinfo("Backup", "Backup JSON tersimpan.")

    def rs_json(s):
        p = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if p and messagebox.askyesno("Restore", "Produk & pelanggan dari berkas akan digabungkan ke data saat ini. Lanjutkan?"):
            try:
                s.db.import_json(p)
                messagebox.showinfo("Restore", "Data berhasil dipulihkan.")
                s.app.show("setting")
            except Exception as e:
                messagebox.showerror("Restore", f"File tidak valid: {e}")

    def reset_trx(s):
        if messagebox.askyesno("Reset", "Hapus SELURUH riwayat transaksi dan pengeluaran?\nTindakan ini tidak dapat dibatalkan."):
            for t in ("transaksi_item", "transaksi", "stok_log", "pengeluaran"):
                s.db.q(f"DELETE FROM {t}")
            s.app.cart.clear()
            messagebox.showinfo("Reset", "Riwayat transaksi dihapus.")

    def reset_all(s):
        if messagebox.askyesno("Reset Total", "Hapus SEMUA produk, pelanggan, transaksi, pengeluaran dan kembalikan pengaturan?\n"
                                              "Akun pengguna tidak dihapus."):
            for t in ("transaksi_item", "transaksi", "stok_log", "pengeluaran", "produk", "pelanggan", "settings"):
                s.db.q(f"DELETE FROM {t}")
            for k, v in DB.DEF_SET.items():
                s.db.set(k, v)
            s.app.cart.clear()
            s.app.show_main()
            s.app.show("setting")

    def chpw(s):
        if len(s.pw.get()) < 6:
            return messagebox.showerror("Validasi", "Password minimal 6 karakter.")
        s.db.change_pw(s.app.user["username"], s.pw.get())
        s.pw.set("")
        messagebox.showinfo("Password", "Password diperbarui.")

    def add_user(s):
        u, n, p = s.nu.get().strip(), s.nn.get().strip(), s.np.get()
        if not u or not n or len(p) < 6:
            return messagebox.showerror("Validasi", "Username, nama wajib diisi dan password minimal 6 karakter.")
        try:
            s.db.add_user(u, p, n, s.nr.get())
        except sqlite3.IntegrityError:
            return messagebox.showerror("Validasi", "Username sudah digunakan.")
        for e in (s.nu, s.nn, s.np):
            e.delete(0, "end")
        s.refresh_users()
        messagebox.showinfo("Akun", "Akun berhasil ditambahkan.")

    def del_user(s):
        u = s.du.get()
        if u in ("", "-"):
            return
        if u == s.app.user["username"]:
            return messagebox.showwarning("Akun", "Anda tidak dapat menghapus akun yang sedang dipakai.")
        if u == "admin":
            return messagebox.showwarning("Akun", "Akun 'admin' utama tidak dapat dihapus.")
        if messagebox.askyesno("Hapus Akun", f"Hapus akun '{u}'?"):
            s.db.del_user(u)
            s.refresh_users()


# ================================================================== APLIKASI UTAMA
class App(ctk.CTk):
    # (kunci, label, kelas, judul halaman, khusus admin)
    NAV = [("dash", "🏠  Dashboard", Dashboard, "Dashboard", False),
           ("kasir", "🛒  Kasir", KasirPage, "Kasir (Point of Sale)", False),
           ("produk", "🐠  Produk & Stok", ProdukPage, "Produk & Stok Ikan Hias", False),
           ("pelanggan", "👥  Pelanggan", PelangganPage, "Data Pelanggan", False),
           ("trx", "🧾  Transaksi", TrxPage, "Riwayat Transaksi & Resi", False),
           ("biaya", "💸  Pengeluaran", PengeluaranPage, "Pengeluaran Operasional", True),
           ("lap", "📊  Laporan", LaporanPage, "Laporan, Grafik & Ekspor", True),
           ("setting", "⚙  Pengaturan", SettingPage, "Pengaturan Aplikasi", True)]

    def __init__(s):
        super().__init__()
        s.title(f"{APP_NAME} - {APP_SUB}")
        s.geometry("1200x720")
        s.minsize(1000, 640)
        s.attributes("-alpha", 0.0)
        s.after(80, s._maximize)
        s.after(160, s._fade)
        s.after(350, s._set_icon)
        s.configure(fg_color=BG)
        s.db, s.user, s.fails, s.cart, s.cur = DB(), None, 0, {}, "dash"
        style_tree()
        s.show_login()

    # ---- utilitas
    def load_dummy(s):
        if messagebox.askyesno("Data Contoh", "Isi data contoh (± 43 produk, pelanggan, riwayat penjualan 75 hari, "
                                              "dan pengeluaran)?\nData Anda yang sudah ada tetap dipertahankan."):
            try:
                gen_dummy(s.db)
            except Exception as e:
                return messagebox.showerror("Data Contoh", f"Gagal membuat data contoh:\n{e}")
            if s.user:
                s.show(s.cur)
            messagebox.showinfo("Data Contoh", "Data contoh berhasil dibuat. Silakan jelajahi dashboard & laporan.")

    def logout(s):
        if messagebox.askyesno("Logout", "Yakin ingin keluar dari aplikasi?"):
            s.cart.clear()
            s.show_login()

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

    def count_up(s, lbl, target, fmt="{:.0f}", steps=18):
        f = fmt if callable(fmt) else (lambda v: fmt.format(v))

        def tick(i=0):
            if not lbl.winfo_exists():
                return
            lbl.configure(text=f(target * (1 - (1 - i / steps) ** 3)))
            if i < steps:
                lbl.after(36, lambda: tick(i + 1))
        tick()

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

    # ---- login
    def show_login(s):
        s.clear()
        s.user = None
        s.unbind("<F2>")
        s.grid_columnconfigure(1, weight=0)
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(0, weight=1)
        cv = tk.Canvas(s, highlightthickness=0, bd=0, bg="#031018")
        cv.grid(row=0, column=0, sticky="nsew")
        sc = scale_of(s)
        CW, CH = int(400 * sc), int(460 * sc)
        FW, FH = int(350 * sc), int(60 * sc)
        s._fcard = ImageTk.PhotoImage(make_neon_card(CW, CH, sc))
        s._lgp = ImageTk.PhotoImage(make_logo(int(170 * sc)))
        s._feat = ImageTk.PhotoImage(make_feat_card(FW, FH, sc))
        s._fbg = None
        bg_id = cv.create_image(0, 0, anchor="nw")
        # gelembung air & ikan berenang (di belakang kartu & teks)
        rnd = random.Random()
        s._bub = [ImageTk.PhotoImage(make_bubble(int(d * sc))) for d in (9, 14, 20, 30, 44, 62)]
        bubs = []
        for i in range(34):
            k = rnd.choices(range(6), [5, 6, 6, 4, 2, 1])[0]
            bubs.append({"id": cv.create_image(-200, -200, image=s._bub[k]), "x": rnd.random(), "y": rnd.random() * 1.1,
                         "v": rnd.uniform(.0014, .0032) * (1 + k * .22), "amp": rnd.uniform(6, 22) * sc,
                         "f": rnd.uniform(.5, 1.4), "ph": rnd.uniform(0, 6.28)})
        s._fish = []
        fish = []
        for i, (sz, col, y, v) in enumerate([(78, (255, 150, 120, 120), .30, .0016), (54, (255, 255, 255, 70), .62, -.0011),
                                             (96, (130, 240, 255, 85), .78, .0010)]):
            for fl in (False, True):
                s._fish.append(ImageTk.PhotoImage(make_fish_sil(int(sz * sc), col, flip=fl)))
            fish.append({"id": cv.create_image(-300, -300, image=s._fish[-2 if v > 0 else -1]), "x": rnd.random(), "y": y,
                         "v": v, "ph": rnd.uniform(0, 6.28)})
        # sisi kiri: identitas aplikasi
        logo_id = cv.create_image(0, 0, image=s._lgp)
        app_id = cv.create_text(0, 0, text=APP_NAME, fill="white", font=("Segoe UI", 30, "bold"))
        desc_id = cv.create_text(0, 0, fill="#9FDDE6", font=("Segoe UI", 12), justify="center",
                                 text="Kasir Modern untuk UMKM Ikan Hias\nStok, Resi, Laporan & Grafik dalam satu aplikasi")
        feats, s._ficons = [], []
        for ic, ti, de, c1, c2 in [("🛒", "Kasir Cepat", "Cari, scan kode & bayar dalam hitungan detik", (34, 211, 238), (16, 185, 129)),
                                   ("🖨", "Resi Siap Cetak", "Struk thermal 58/80 mm & simpan PDF", (255, 140, 90), (244, 63, 94)),
                                   ("📊", "Laporan & Grafik", "Laba rugi, ekspor Excel, PDF & CSV", (251, 191, 36), (255, 107, 74))]:
            dsc = ImageTk.PhotoImage(make_icon_disc(int(38 * sc), c1, c2))
            s._ficons.append(dsc)
            feats.append((cv.create_image(0, 0, image=s._feat), cv.create_image(0, 0, image=dsc),
                          cv.create_text(0, 0, text=ic, font=("Segoe UI Emoji", 12), fill="white"),
                          cv.create_text(0, 0, text=ti, anchor="w", fill="white", font=("Segoe UI", 11, "bold")),
                          cv.create_text(0, 0, text=de, anchor="w", fill="#9FDDE6", font=("Segoe UI", 9))))
        foot_id = cv.create_text(0, 0, text=f"© {dt.date.today().year} {APP_NAME}  •  {APP_SUB}", fill="#6FAAB5",
                                 font=("Segoe UI", 9))
        # sisi kanan: kartu form
        card_id = cv.create_image(0, 0, image=s._fcard)
        title_id = cv.create_text(0, 0, text="Selamat Datang", fill="white", font=("Segoe UI", 20, "bold"))
        sub_id = cv.create_text(0, 0, text="Masuk untuk membuka kasir", fill="#D9F7FB", font=("Segoe UI", 11))
        msg_id = cv.create_text(0, 0, text="", fill="#FFE4D9", font=("Segoe UI", 10, "bold"))
        demo_id = cv.create_text(0, 0, text="Demo: admin / admin123", fill="#D9F7FB", font=("Segoe UI", 9))
        EW, EH, BW, BH = int(300 * sc), int(42 * sc), int(300 * sc), int(46 * sc)
        fld_n = _rimg(EW, EH, int(12 * sc), fill=(6, 48, 59, 255))
        fld_f = _rimg(EW, EH, int(12 * sc), fill=(11, 69, 85, 255))
        s._btn_n = ImageTk.PhotoImage(make_grad_btn(BW, BH, int(14 * sc), (255, 107, 74), (251, 176, 64)))
        s._btn_h = ImageTk.PhotoImage(make_grad_btn(BW, BH, int(14 * sc), (255, 107, 74), (251, 176, 64), .22))
        fld_ids = [cv.create_image(0, 0, image=fld_n) for _ in range(2)]
        ico_ids = [cv.create_text(0, 0, text=t_, font=("Segoe UI Emoji", 11), fill="white") for t_ in ("👤", "🔒")]
        eye_id = cv.create_text(0, 0, text="👁", font=("Segoe UI Emoji", 11), fill="#7FB8C4")
        btn_id = cv.create_image(0, 0, image=s._btn_n)
        btn_tx = cv.create_text(0, 0, text="Masuk  →", fill="white", font=("Segoe UI", 12, "bold"))
        u, p = tk.StringVar(), tk.StringVar()

        def mk_entry(var, ph, secret, idx):
            e = tk.Entry(cv, textvariable=var, relief="flat", bd=0, highlightthickness=0, bg=FLD_N, fg="white",
                         insertbackground="white", font=("Segoe UI", 12))
            e._ph, e._secret, e._vis = True, secret, False

            def show_ph(_=None):
                cv.itemconfigure(fld_ids[idx], image=fld_n)
                e.configure(bg=FLD_N)
                if not var.get():
                    e._ph = True
                    e.configure(fg="#7FB8C4", show="")
                    e.delete(0, "end")
                    e.insert(0, ph)

            def clear_ph(_=None):
                cv.itemconfigure(fld_ids[idx], image=fld_f)
                e.configure(bg=FLD_F)
                if e._ph:
                    e._ph = False
                    e.delete(0, "end")
                    e.configure(fg="white", show="" if (not secret or e._vis) else "•")
            e.insert(0, ph)
            e.configure(fg="#7FB8C4")
            e.bind("<FocusIn>", clear_ph)
            e.bind("<FocusOut>", show_ph)
            return e
        ue, pe = mk_entry(u, "Username", False, 0), mk_entry(p, "Password", True, 1)
        wins = [cv.create_window(0, 0, window=ue, width=EW - int(84 * sc), height=int(24 * sc)),
                cv.create_window(0, 0, window=pe, width=EW - int(84 * sc), height=int(24 * sc))]

        def toggle_eye(_=None):
            pe._vis = not pe._vis
            cv.itemconfigure(eye_id, fill="#5EEAD4" if pe._vis else "#7FB8C4")
            if not pe._ph:
                pe.configure(show="" if pe._vis else "•")
        cv.tag_bind(eye_id, "<ButtonRelease-1>", toggle_eye)
        cv.tag_bind(eye_id, "<Enter>", lambda e: cv.configure(cursor="hand2"))
        cv.tag_bind(eye_id, "<Leave>", lambda e: cv.configure(cursor=""))

        def getv(e, var):
            return "" if e._ph else var.get()

        def go(_=None):
            if s.fails >= 5:
                return cv.itemconfigure(msg_id, text="Terlalu banyak percobaan. Tunggu 30 detik.")
            r = s.db.login(getv(ue, u), getv(pe, p))
            if r:
                s.user, s.fails = r, 0
                s.show_main()
            else:
                s.fails += 1
                cv.itemconfigure(msg_id, text="⚠ Username atau password salah.")
                if s.fails >= 5:
                    s.after(30000, lambda: setattr(s, "fails", 0))
        ue.bind("<Return>", go)
        pe.bind("<Return>", go)
        for it in (btn_id, btn_tx):
            cv.tag_bind(it, "<Enter>", lambda e: (cv.itemconfigure(btn_id, image=s._btn_h), cv.configure(cursor="hand2")))
            cv.tag_bind(it, "<Leave>", lambda e: (cv.itemconfigure(btn_id, image=s._btn_n), cv.configure(cursor="")))
            cv.tag_bind(it, "<ButtonRelease-1>", go)
        pos = {"ly": 0, "cx": 0}

        def layout(_=None):
            w, h = cv.winfo_width(), cv.winfo_height()
            if w < 50 or h < 50:
                return
            cx = max(w * .70, w - CW / 2 - 40 * sc)
            top = h / 2 - CH / 2 - 6 * sc
            lx = max(min(w * .27, cx - CW / 2 - 230 * sc), FW / 2 + 40 * sc)
            cy = h / 2
            pos["cx"], pos["ly"] = lx, cy - 170 * sc
            cv.coords(app_id, lx, cy - 50 * sc)
            cv.coords(desc_id, lx, cy - 6 * sc)
            for i, (cd, dsc, ic, ti, de) in enumerate(feats):
                y, x0 = cy + (58 + i * 72) * sc, lx - FW / 2
                cv.coords(cd, lx, y)
                cv.coords(dsc, x0 + 34 * sc, y)
                cv.coords(ic, x0 + 34 * sc, y)
                cv.coords(ti, x0 + 66 * sc, y - 10 * sc)
                cv.coords(de, x0 + 66 * sc, y + 10 * sc)
            cv.coords(foot_id, w / 2, h - 22 * sc)
            cv.coords(card_id, cx, top + CH / 2)
            cv.coords(title_id, cx, top + 148 * sc)
            cv.coords(sub_id, cx, top + 178 * sc)
            for i, y in enumerate((228, 282)):
                cv.coords(fld_ids[i], cx, top + y * sc)
                cv.coords(wins[i], cx, top + y * sc)
                cv.coords(ico_ids[i], cx - EW / 2 + 22 * sc, top + y * sc)
            cv.coords(eye_id, cx + EW / 2 - 22 * sc, top + 282 * sc)
            cv.coords(msg_id, cx, top + 322 * sc)
            cv.coords(btn_id, cx, top + 366 * sc)
            cv.coords(btn_tx, cx, top + 366 * sc)
            cv.coords(demo_id, cx, top + 424 * sc)
            if s._fbg is None or s._fbg[0] != (w, h):
                s._pend = getattr(s, "_pend", None)
                if s._pend:
                    cv.after_cancel(s._pend)
                s._pend = cv.after(120, lambda: draw_bg(w, h))

        def draw_bg(w, h):
            if not cv.winfo_exists():
                return
            im = ImageTk.PhotoImage(make_neon_bg(w, h))
            s._fbg = ((w, h), im)
            cv.itemconfigure(bg_id, image=im)
            cv.tag_lower(bg_id)
        cv.bind("<Configure>", layout)

        def animate(t=0.0):
            if not cv.winfo_exists():
                return
            w, h = cv.winfo_width(), cv.winfo_height()
            if w > 50 and h > 50:
                cv.coords(logo_id, pos["cx"], pos["ly"] + 8 * math.sin(t))
                for b in bubs:
                    b["y"] -= b["v"]
                    if b["y"] < -0.08:
                        b["y"], b["x"] = 1.08, rnd.random()
                    cv.coords(b["id"], b["x"] * w + b["amp"] * math.sin(t * b["f"] + b["ph"]), b["y"] * h)
                for f in fish:
                    f["x"] += f["v"]
                    if f["v"] > 0 and f["x"] > 1.15:
                        f["x"] = -0.15
                    elif f["v"] < 0 and f["x"] < -0.15:
                        f["x"] = 1.15
                    cv.coords(f["id"], f["x"] * w, f["y"] * h + 16 * sc * math.sin(t * .6 + f["ph"]))
            cv.after(33, lambda: animate(t + .12))
        animate()

    # ---- main
    def show_main(s):
        s.clear()
        s.cart_cache = None
        s.grid_columnconfigure(0, weight=0)
        s.grid_columnconfigure(1, weight=1)
        s.grid_rowconfigure(0, weight=1)
        st = s.db.settings()
        is_admin = (s.user.get("role") == "admin")
        sb = ctk.CTkFrame(s, fg_color=SIDE, width=240, corner_radius=0)
        sb.grid(row=0, column=0, sticky="ns")
        sb.pack_propagate(False)
        s.logo_img = ctk.CTkImage(make_logo(160), size=(44, 44))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=18, pady=(26, 22))
        ctk.CTkLabel(hd, image=s.logo_img, text="").pack(side="left")
        tb = ctk.CTkFrame(hd, fg_color="transparent")
        tb.pack(side="left", padx=10)
        ctk.CTkLabel(tb, text=APP_NAME, font=F(17, True), text_color="white").pack(anchor="w")
        ctk.CTkLabel(tb, text="Kasir UMKM Ikan Hias", font=F(10), text_color="#7FC7D1").pack(anchor="w")
        ctk.CTkLabel(sb, text="MENU", font=F(10, True), text_color="#4F8A96").pack(anchor="w", padx=22, pady=(0, 6))
        s.navb = {}
        for key, label, _, _, adm in s.NAV:
            if adm and not is_admin:
                continue
            b = GBtn(sb, label, lambda k=key: s.show(k), w=212, h=40, size=13, kind="nav", anchor="w", bg=SIDE)
            b.pack(padx=14, pady=2)
            s.navb[key] = b
        ctk.CTkFrame(sb, height=1, fg_color="#14566A").pack(fill="x", padx=20, pady=8)
        GBtn(sb, "⏻  Logout", s.logout, w=212, h=40, size=13, kind="logout", anchor="w", bg=SIDE).pack(padx=14, pady=2)
        ctk.CTkFrame(sb, fg_color="transparent").pack(expand=True)
        chip = ctk.CTkFrame(sb, fg_color="#0B3E4C", corner_radius=12)
        chip.pack(fill="x", padx=14, pady=(0, 16))
        ctk.CTkLabel(chip, text=f"👤  {s.user['nama']}", font=F(12, True), text_color="white").pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(chip, text="Administrator" if is_admin else "Petugas Kasir", font=F(10),
                     text_color="#7FC7D1").pack(anchor="w", padx=14, pady=(0, 10))
        main = ctk.CTkFrame(s, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=18, pady=14)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        s.head = ctk.CTkLabel(main, text="", font=F(22, True), text_color=TEXT)
        s.head.grid(row=0, column=0, sticky="w", pady=(0, 10))
        hr = ctk.CTkFrame(main, fg_color="transparent")
        hr.grid(row=0, column=0, sticky="e", pady=(0, 10))
        btn(hr, "🛒 Transaksi Baru (F2)", lambda: s.show("kasir"), "sky", h=30, size=10).pack(side="left")
        GBtn(hr, f"{short(st['toko'], 24)}   |   {dt.datetime.now():%d-%m-%Y}", static=True, pill=True, h=30,
             size=10, bg=BG).pack(side="left", padx=(10, 0))
        s.body = ctk.CTkFrame(main, fg_color=BG)
        s.body.grid(row=1, column=0, sticky="nsew")
        s.body.grid_columnconfigure(0, weight=1)
        s.body.grid_rowconfigure(0, weight=1)
        s.bind("<F2>", lambda e: s.show("kasir"))
        s.show("dash")

    def show(s, key):
        s.cur = key
        for w in s.body.winfo_children():
            w.destroy()
        for k, b in s.navb.items():
            b.set_active(k == key)
        row = [n for n in s.NAV if n[0] == key][0]
        s.head.configure(text=row[3])
        pg = row[2](s, s.body)
        pg.place(x=0, y=18, relwidth=1, relheight=1)
        s._slide(pg, 18)


if __name__ == "__main__":
    App().mainloop()
