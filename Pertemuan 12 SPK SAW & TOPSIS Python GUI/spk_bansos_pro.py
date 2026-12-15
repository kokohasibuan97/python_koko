#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, sys, json, math, sqlite3, hashlib, secrets, random, shutil, datetime as dt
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
    from PIL import Image, ImageDraw, ImageTk, ImageFilter
except ImportError as e:
    print("Pustaka belum lengkap:", e)
    print("Jalankan: pip install customtkinter pandas numpy matplotlib openpyxl pillow")
    sys.exit(1)

APP_NAME = "SPK Bansos Pro"
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "spk_bansos.db")

# ------------------------------------------------------------------ PALET SOFT
# Palet mengikuti Presentasi_KMeans: royal blue, violet, deep navy, lavender
BG, CARD, BORDER = "#F4F5FB", "#FFFFFF", "#E6E3F8"
PRI, PRI_D, PRI_L = "#2755FD", "#1E43CC", "#E8EEFF"      # royal blue
SKY, AMBER, ROSE = "#9A1FEF", "#F5A524", "#E5487A"      # SKY = violet (aksen kedua)
TEXT, MUTED, SIDE = "#1A1A2E", "#6B6F8D", "#181F55"     # navy
NAV_TXT, NAV_HOVER = "#C9CDF2", "#262F75"
VIOLET_D = "#5B1FD1"
BLUE_RGB, VIOLET_RGB = (39, 85, 253), (154, 31, 239)
NUMRE = re.compile(r"^(Rp\s)?[\s\d\.,\-\+%]*$")


def lerp_hex(t, a=BLUE_RGB, b=VIOLET_RGB):
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

ctk.set_appearance_mode("light")


def _grad(w, h, c1, c2, dx=1.0, dy=1.0):
    t = (np.add.outer(np.arange(h) * dy, np.arange(w) * dx) / max(1, (h - 1) * dy + (w - 1) * dx))[..., None]
    return Image.fromarray((np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)).convert("RGBA")


def make_logo(size=256):
    """Logo: squircle gradasi biru-violet, strip diagonal, perisai putih, hati gradasi, node data."""
    S = size * 4
    im = _grad(S, S, (39, 85, 253), (154, 31, 239))
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)
    for x0, x1, a in [(.02, .24, 55), (.30, .36, 40)]:
        o.polygon([(x0 * S, 0), (x1 * S, 0), ((x1 - .55) * S, S), ((x0 - .55) * S, S)], fill=(255, 255, 255, a))
    o.polygon([(S, .55 * S), (S, S), (.45 * S, S)], fill=(24, 31, 85, 90))
    im = Image.alpha_composite(im, ov)
    d = ImageDraw.Draw(im)

    def bez(p0, p1, p2, n=30):
        return [((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * p1[0] + u * u * p2[0],
                 (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * p1[1] + u * u * p2[1]) for u in np.linspace(0, 1, n)]
    right = [(.5, .14), (.80, .25), (.80, .49)] + bez((.80, .49), (.78, .72), (.5, .87))
    left = [(1 - x, y) for x, y in reversed(right)]
    pts = [(x * S, y * S) for x, y in right + left]
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))                    # bayangan lembut
    ImageDraw.Draw(sh).polygon([(x, y + S * .018) for x, y in pts], fill=(24, 31, 85, 110))
    im = Image.alpha_composite(im, sh)
    d = ImageDraw.Draw(im)
    d.polygon(pts, fill=(255, 255, 255, 255))
    # hati bergradasi (mask)
    cx, cy, r = .5 * S, .44 * S, .085 * S
    hm = Image.new("L", (S, S), 0)
    h = ImageDraw.Draw(hm)
    h.ellipse([cx - 2 * r + r * .1, cy - r * 1.55, cx + r * .1, cy + r * .45], fill=255)
    h.ellipse([cx - r * .1, cy - r * 1.55, cx + 2 * r - r * .1, cy + r * .45], fill=255)
    h.polygon([(cx - 1.82 * r, cy - r * .35), (cx + 1.82 * r, cy - r * .35), (cx, cy + 2.15 * r)], fill=255)
    im.paste(_grad(S, S, (39, 85, 253), (154, 31, 239)), (0, 0), hm)
    d = ImageDraw.Draw(im)
    # node & garis data (motif presentasi)
    lw = max(2, int(S * .012))
    d.line([(.70 * S, .90 * S), (.90 * S, .72 * S)], fill=(255, 255, 255, 230), width=lw)
    d.ellipse([.90 * S - S * .035, .72 * S - S * .035, .90 * S + S * .035, .72 * S + S * .035], fill=(255, 255, 255, 255))
    d.ellipse([.70 * S - S * .02, .90 * S - S * .02, .70 * S + S * .02, .90 * S + S * .02], fill=(255, 255, 255, 200))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .26), fill=255)
    im.putalpha(m)
    return im.resize((size, size), Image.LANCZOS)


def make_bg(w=1400, h=1400):
    """Latar panel login: gradasi navy-violet dengan strip diagonal seperti pada slide."""
    im = _grad(w, h, (24, 31, 85), (91, 31, 209), .4, .6)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for x0, x1, col in [(.02, .26, (39, 85, 253, 95)), (.30, .37, (154, 31, 239, 110)),
                        (.55, .95, (255, 255, 255, 16)), (.80, .86, (39, 85, 253, 90))]:
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w - h * .55, h), (x0 * w - h * .55, h)], fill=col)
    return Image.alpha_composite(im, ov).convert("RGB")


def make_light_bg(w, h):
    """Latar login terang ala slide: putih keabuan, strip diagonal lembut, sudut navy + pil gradasi + node."""
    w, h = max(200, int(w)), max(200, int(h))
    im = _grad(w, h, (252, 252, 254), (238, 238, 243), 1.0, 1.0)
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    for x0, x1, col in [(-.05, .30, (0, 0, 0, 12)), (.22, .34, (255, 255, 255, 170)), (.46, .86, (0, 0, 0, 9)),
                        (.70, .96, (255, 255, 255, 150))]:
        sh = h * .9
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w + sh, h), (x0 * w + sh, h)], fill=col)
    im = Image.alpha_composite(im, st.filter(ImageFilter.GaussianBlur(14)))

    S = 2
    ov = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    u = min(w, h) * S

    def paste_grad(mask, c1, c2):
        bb = mask.getbbox()
        if not bb:
            return
        g = _grad(bb[2] - bb[0], bb[3] - bb[1], c1, c2)
        ov.paste(g, (bb[0], bb[1]), mask.crop(bb))

    def tr(corner, x, y):
        return (x * u, y * u) if corner == 0 else (w * S - x * u, h * S - y * u)

    def tri(corner, k):
        m = Image.new("L", ov.size, 0)
        ImageDraw.Draw(m).polygon([tr(corner, 0, 0), tr(corner, k, 0), tr(corner, 0, k)], fill=255)
        paste_grad(m, (24, 31, 85), (50, 48, 140))

    def pill(corner, p0, p1, wd, c1, c2):
        a, b, r = tr(corner, *p0), tr(corner, *p1), wd * u / 2
        m = Image.new("L", ov.size, 0)
        md = ImageDraw.Draw(m)
        md.line([a, b], fill=255, width=int(wd * u))
        for p in (a, b):
            md.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=255)
        paste_grad(m, c1, c2)

    def node_line(corner, pts, col):
        P = [tr(corner, *p) for p in pts]
        od.line(P, fill=col, width=int(.007 * u))

    def dot(corner, p, r, col):
        x, y = tr(corner, *p)
        r *= u
        od.ellipse([x - r, y - r, x + r, y + r], fill=col)

    for c in (0, 1):
        tri(c, .46)
        pill(c, (-.02, .66), (.30, .34), .085, (0, 174, 239), (0, 105, 175))
        pill(c, (-.02, .55), (.12, .41), .045, (39, 85, 253), (154, 31, 239))
        node_line(c, [(.07, .105), (.20, .09), (.27, .09)], (154, 31, 239, 255))
        node_line(c, [(.27, .09), (.36, 0)], (154, 31, 239, 255))
        dot(c, (.07, .105), .018, (39, 85, 253, 255))
        dot(c, (.27, .09), .017, (154, 31, 239, 255))
    ov = ov.resize((w, h), Image.LANCZOS)
    return Image.alpha_composite(im, ov).convert("RGB")


def make_form_card(w, h, sc=1.0):
    """Kartu form login bergradasi biru-ungu dengan bayangan lembut. Ukuran w,h dalam piksel."""
    pad = int(36 * sc)
    W, H = w + pad * 2, h + pad * 2
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + int(10 * sc), pad + w, pad + h + int(10 * sc)],
                                         radius=int(26 * sc), fill=(24, 31, 85, 95))
    out = Image.alpha_composite(out, sh.filter(ImageFilter.GaussianBlur(14 * sc)))
    card_im = _grad(w, h, (39, 85, 253), (154, 31, 239), 1.0, 1.0)
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    for x0, x1, a in [(.05, .30, 26), (.40, .47, 20), (.62, .98, 14)]:
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w - h * .6, h), (x0 * w - h * .6, h)], fill=(255, 255, 255, a))
    card_im = Image.alpha_composite(card_im, st)
    # lingkaran putih penyangga logo
    cx, cy, r = w // 2, int(70 * sc), int(44 * sc)
    d2 = ImageDraw.Draw(card_im)
    d2.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255))
    lg = make_logo(int(66 * sc))
    card_im.alpha_composite(lg, (cx - lg.width // 2, cy - lg.height // 2))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(26 * sc), fill=255)
    card_im.putalpha(m)
    out.alpha_composite(card_im, (pad, pad))
    return out


def _grad3(w, h, stops):
    """Gradasi diagonal multi-warna."""
    tt = np.add.outer(np.arange(h), np.arange(w)) / max(1, (h - 1) + (w - 1))
    xs = np.linspace(0, 1, len(stops))
    ch = [np.interp(tt, xs, [s_[c] for s_ in stops]) for c in range(3)]
    return Image.fromarray(np.stack(ch, -1).astype(np.uint8)).convert("RGBA")


NEON_STOPS = [(6, 182, 212), (79, 70, 229), (192, 38, 211)]      # cyan -> indigo -> fuchsia
FLD_N, FLD_F = "#10163F", "#1B2362"


def make_neon_bg(w, h):
    """Latar login gelap futuristik: navy-indigo, cahaya cyan & magenta, strip kaca, pil neon."""
    w, h = max(200, int(w)), max(200, int(h))
    im = _grad3(w, h, [(7, 11, 38), (21, 19, 88), (47, 17, 102)])
    u = min(w, h)
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gl)
    for cx, cy, r, col in [(.10, .92, .38, (0, 200, 255, 130)), (.92, .08, .34, (236, 72, 153, 120)),
                           (.50, .50, .42, (99, 102, 241, 55)), (.88, .90, .22, (34, 211, 238, 70))]:
        gd.ellipse([cx * w - r * u, cy * h - r * u, cx * w + r * u, cy * h + r * u], fill=col)
    im = Image.alpha_composite(im, gl.filter(ImageFilter.GaussianBlur(u * .13)))
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(st)
    for x0, x1, a in [(-.05, .25, 9), (.30, .36, 14), (.52, .90, 8), (.78, .84, 12)]:
        sh = h * .9
        sd.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w + sh, h), (x0 * w + sh, h)], fill=(255, 255, 255, a))
    im = Image.alpha_composite(im, st.filter(ImageFilter.GaussianBlur(3)))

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
        od.polygon([tr(c, 0, 0), tr(c, .42, 0), tr(c, 0, .42)], fill=(255, 255, 255, 16))
        pill(c, (-.02, .66), (.30, .34), .08, (34, 211, 238), (37, 99, 235))
        pill(c, (-.02, .53), (.12, .39), .045, (244, 114, 182), (139, 92, 246))
    ov = ov.resize((w, h), Image.LANCZOS)
    return Image.alpha_composite(im, ov).convert("RGB")


def make_neon_card(w, h, sc=1.0):
    """Kartu form: gradasi cyan-indigo-fuchsia, bayangan cahaya, bingkai kaca, logo di cakram navy."""
    pad = int(40 * sc)
    W, H = w + pad * 2, h + pad * 2
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(gl).rounded_rectangle([pad, pad + int(14 * sc), pad + w, pad + h + int(14 * sc)],
                                         radius=int(28 * sc), fill=(99, 102, 241, 150))
    out = Image.alpha_composite(out, gl.filter(ImageFilter.GaussianBlur(24 * sc)))
    cd = _grad3(w, h, NEON_STOPS)
    st = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    for x0, x1, a in [(.05, .30, 26), (.40, .47, 20), (.62, .98, 14)]:
        d.polygon([(x0 * w, 0), (x1 * w, 0), (x1 * w - h * .6, h), (x0 * w - h * .6, h)], fill=(255, 255, 255, a))
    cd = Image.alpha_composite(cd, st)
    d2 = ImageDraw.Draw(cd)
    cx, cy = w // 2, int(70 * sc)
    for rr, col in [(int(48 * sc), (255, 255, 255, 70)), (int(44 * sc), (9, 13, 48, 255))]:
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
    """Panel kaca gelap untuk poin keunggulan di halaman login."""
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


_RANK_IMG = {}
_RANK_PAL = {1: ((255, 205, 70), (240, 130, 15)),      # emas
             2: ((214, 222, 235), (116, 130, 154)),    # perak
             3: ((232, 164, 108), (168, 88, 36))}      # perunggu


def rank_badge(rk, total, size=40):
    """Badge peringkat: cincin lembut + cakram gradasi + kilap. Top 3 emas/perak/perunggu."""
    t = min(1.0, rk / max(10, total))
    key = (rk if rk <= 3 else round(t, 2), size)
    if key in _RANK_IMG:
        return _RANK_IMG[key]
    c1, c2 = _RANK_PAL.get(rk, (BLUE_RGB, VIOLET_RGB))
    if rk > 3:                                   # geser gradasi biru -> ungu sesuai peringkat
        mix = lambda a, b: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
        c1, c2 = mix(BLUE_RGB, VIOLET_RGB), mix(BLUE_RGB, VIOLET_RGB)
        c2 = tuple(max(0, v - 35) for v in c2)
    S = 4
    W = size * S
    out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ring = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([0, 0, W - 1, W - 1], fill=c1 + (60,))
    out = Image.alpha_composite(out, ring)
    pad = int(W * 0.09)
    d = W - pad * 2
    disc = _grad(d, d, c1, c2)
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    disc.putalpha(m)
    gl = Image.new("RGBA", (d, d), (0, 0, 0, 0))                     # kilap setengah atas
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


# ------------------------------------------------------------------ KRITERIA & SKORING
FIELDS = ["umur", "pekerjaan", "status", "pendapatan", "desil", "rumah",
          "tanggungan", "pendidikan", "aset", "disabilitas"]
LABEL = {"kode": "Kode", "nama": "Nama", "umur": "Umur", "pekerjaan": "Pekerjaan",
         "status": "Status Perkawinan", "pendapatan": "Pendapatan", "desil": "Desil",
         "rumah": "Kondisi Rumah", "tanggungan": "Jumlah Tanggungan",
         "pendidikan": "Pendidikan", "aset": "Aset", "disabilitas": "Disabilitas"}

# (kode, nama, bobot %, tipe, keterangan, field)
DEFAULT_CRIT = [
    ("C1", "Umur", 8, "Benefit", "Usia rentan (lansia/anak) lebih diprioritaskan", "umur"),
    ("C2", "Pekerjaan", 10, "Cost", "Skor = kestabilan pekerjaan; makin stabil makin kecil prioritas", "pekerjaan"),
    ("C3", "Status Perkawinan", 5, "Benefit", "Cerai/janda/duda lebih rentan", "status"),
    ("C4", "Pendapatan", 20, "Cost", "Skor = tingkat pendapatan bulanan; makin tinggi makin kecil prioritas", "pendapatan"),
    ("C5", "Desil", 20, "Cost", "Desil 1 = termiskin; skor = nomor desil", "desil"),
    ("C6", "Kondisi Rumah", 10, "Cost", "Skor = kualitas rumah; makin baik makin kecil prioritas", "rumah"),
    ("C7", "Jumlah Tanggungan", 10, "Benefit", "Makin banyak tanggungan makin diprioritaskan", "tanggungan"),
    ("C8", "Pendidikan", 5, "Cost", "Skor = jenjang pendidikan tertinggi", "pendidikan"),
    ("C9", "Aset", 7, "Cost", "Skor = kepemilikan aset; makin banyak makin kecil prioritas", "aset"),
    ("C10", "Disabilitas", 5, "Benefit", "Tingkat disabilitas anggota keluarga", "disabilitas"),
]

CATS = {
    "pekerjaan": {"Tidak Bekerja": 1, "Buruh Harian/Serabutan": 2, "Petani/Nelayan Kecil": 2,
                  "Pedagang Kecil": 3, "Karyawan Swasta": 4, "PNS/TNI/Polri": 5},
    "status": {"Belum Kawin": 2, "Kawin": 3, "Cerai Hidup": 4, "Cerai Mati": 5},
    "rumah": {"Sangat Tidak Layak": 1, "Tidak Layak": 2, "Semi Permanen": 3,
              "Permanen Sederhana": 4, "Permanen Baik": 5},
    "pendidikan": {"Tidak Sekolah": 1, "SD": 2, "SMP": 3, "SMA": 4, "Diploma/Sarjana": 5},
    "aset": {"Tidak Punya Aset": 1, "Aset Minim": 2, "Aset Sedang": 3, "Aset Cukup": 4, "Aset Banyak": 5},
    "disabilitas": {"Tidak Ada": 1, "Ringan": 3, "Sedang": 4, "Berat": 5},
}
NUM = {
    "umur": lambda v: 3 if v < 18 else 2 if v < 35 else 3 if v < 50 else 4 if v < 60 else 5,
    "pendapatan": lambda v: 1 if v < 5e5 else 2 if v < 1e6 else 3 if v < 2e6 else 4 if v < 3.5e6 else 5,
    "desil": lambda v: int(min(10, max(1, round(v)))),
    "tanggungan": lambda v: 1 if v < 1 else 2 if v < 3 else 3 if v < 4 else 4 if v < 5 else 5,
}
RULES = {
    "umur": "<18 th = 3 | 18-34 = 2 | 35-49 = 3 | 50-59 = 4 | >=60 = 5",
    "pendapatan": "<500rb = 1 | 500rb-<1jt = 2 | 1jt-<2jt = 3 | 2jt-<3,5jt = 4 | >=3,5jt = 5",
    "desil": "Desil 1-10 (skor = nomor desil)",
    "tanggungan": "0 = 1 | 1-2 = 2 | 3 = 3 | 4 = 4 | >=5 = 5",
}


def score(field, val):
    if field in CATS:
        return CATS[field][val]
    return NUM[field](float(val))


def rule_items(field):
    """Daftar (label, skor) untuk tampilan aturan konversi."""
    if field in CATS:
        return list(CATS[field].items())
    if field == "desil":
        return [("Desil 1 (termiskin) sampai Desil 10", None), ("Skor = nomor desil", None)]
    out = []
    for part in RULES[field].split(" | "):
        lab, sc_ = part.rsplit(" = ", 1)
        out.append((lab.replace(">=", "≥ ").replace("<", "< ").replace("-< ", " – < ").replace(" th", " tahun").strip(), int(sc_)))
    return out


def rules_text(crit):
    out = []
    for c in crit:
        f = c["field"]
        r = RULES.get(f) or " | ".join(f"{k} = {v}" for k, v in CATS[f].items())
        out.append(f"{c['kode']} - {c['nama']} [{c['tipe']}, {c['bobot']:g}%]\n    {r}\n")
    return "\n".join(out)


# ------------------------------------------------------------------ DATABASE
ALT_COLS = ["kode", "nama"] + FIELDS


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


class DB:
    DEF_SET = {"kuota": "10", "ambang": "0", "metode": "TOPSIS", "instansi": "Dinas Sosial"}

    def __init__(s, path=DB_PATH):
        s.path = path
        s.c = sqlite3.connect(path)
        s.c.row_factory = sqlite3.Row
        s.c.executescript("""
        CREATE TABLE IF NOT EXISTS kriteria(urut INTEGER PRIMARY KEY, kode TEXT, nama TEXT,
            bobot REAL, tipe TEXT, ket TEXT, field TEXT);
        CREATE TABLE IF NOT EXISTS alternatif(id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE,
            nama TEXT, umur INTEGER, pekerjaan TEXT, status TEXT, pendapatan REAL, desil INTEGER,
            rumah TEXT, tanggungan INTEGER, pendidikan TEXT, aset TEXT, disabilitas TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt TEXT, pw TEXT, nama TEXT);
        """)
        if not s.all("SELECT 1 FROM kriteria"):
            s.reset_criteria()
        if not s.all("SELECT 1 FROM users"):
            salt = secrets.token_hex(16)
            s.q("INSERT INTO users VALUES(?,?,?,?)", ("admin", salt, hash_pw("admin123", salt), "Administrator"))
        for k, v in s.DEF_SET.items():
            s.q("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))

    def q(s, sql, p=()):
        cur = s.c.execute(sql, p)
        s.c.commit()
        return cur

    def all(s, sql, p=()):
        return [dict(r) for r in s.c.execute(sql, p).fetchall()]

    def reset_criteria(s):
        s.q("DELETE FROM kriteria")
        for i, (k, n, b, t, ket, f) in enumerate(DEFAULT_CRIT):
            s.q("INSERT INTO kriteria VALUES(?,?,?,?,?,?,?)", (i, k, n, b, t, ket, f))

    def criteria(s):
        return s.all("SELECT * FROM kriteria ORDER BY urut")

    def alts(s):
        return s.all("SELECT * FROM alternatif ORDER BY kode")

    def settings(s):
        d = {r["k"]: r["v"] for r in s.all("SELECT * FROM settings")}
        return {"kuota": int(float(d["kuota"])), "ambang": float(d["ambang"]),
                "metode": d["metode"], "instansi": d["instansi"]}

    def set(s, k, v):
        s.q("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))

    def upsert_alt(s, d, id_=None):
        vals = [d[c] for c in ALT_COLS]
        if id_:
            s.q("UPDATE alternatif SET " + ",".join(f"{c}=?" for c in ALT_COLS) + " WHERE id=?", vals + [id_])
        else:
            s.q("INSERT INTO alternatif(" + ",".join(ALT_COLS) + ") VALUES(" + ",".join("?" * len(ALT_COLS)) +
                ") ON CONFLICT(kode) DO UPDATE SET " + ",".join(f"{c}=excluded.{c}" for c in ALT_COLS[1:]), vals)

    def login(s, u, p):
        r = s.all("SELECT * FROM users WHERE username=?", (u.strip(),))
        if r and secrets.compare_digest(r[0]["pw"], hash_pw(p, r[0]["salt"])):
            return r[0]
        return None

    def change_pw(s, user, new):
        salt = secrets.token_hex(16)
        s.q("UPDATE users SET salt=?, pw=? WHERE username=?", (salt, hash_pw(new, salt), user))

    def export_json(s, path):
        data = {"kriteria": s.criteria(), "alternatif": s.alts(), "settings": s.settings(),
                "dibuat": dt.datetime.now().isoformat(timespec="seconds")}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def import_json(s, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        s.q("DELETE FROM kriteria")
        for c in data["kriteria"]:
            s.q("INSERT INTO kriteria VALUES(?,?,?,?,?,?,?)",
                (c["urut"], c["kode"], c["nama"], c["bobot"], c["tipe"], c["ket"], c["field"]))
        s.q("DELETE FROM alternatif")
        for a in data["alternatif"]:
            s.upsert_alt(validate_alt(a))
        for k, v in data.get("settings", {}).items():
            s.set(k, v)


# ------------------------------------------------------------------ VALIDASI & DUMMY
def validate_alt(d):
    kode, nama = str(d.get("kode", "")).strip(), str(d.get("nama", "")).strip()
    if not kode or not nama or kode.lower() == "nan":
        raise ValueError("Kode dan Nama wajib diisi")
    out = {"kode": kode, "nama": nama}

    def num(f, lo, hi):
        try:
            v = float(str(d[f]).replace(".", "").replace(",", ".")) if isinstance(d[f], str) and \
                str(d[f]).count(".") > 1 else float(d[f])
        except Exception:
            raise ValueError(f"{LABEL[f]} harus berupa angka")
        if not lo <= v <= hi:
            raise ValueError(f"{LABEL[f]} harus antara {lo:g} dan {hi:g}")
        return v

    out["umur"] = int(num("umur", 0, 120))
    out["pendapatan"] = num("pendapatan", 0, 1e10)
    out["desil"] = int(num("desil", 1, 10))
    out["tanggungan"] = int(num("tanggungan", 0, 30))
    for f, opts in CATS.items():
        m = {k.lower(): k for k in opts}
        v = str(d.get(f, "")).strip().lower()
        if v not in m:
            raise ValueError(f"{LABEL[f]} tidak valid: '{d.get(f)}'. Pilihan: {', '.join(opts)}")
        out[f] = m[v]
    return out


def gen_dummy(n, start_codes):
    first = ["Siti", "Budi", "Ahmad", "Dewi", "Slamet", "Rina", "Joko", "Sri", "Agus", "Wati", "Hasan",
             "Lilis", "Yanto", "Aminah", "Dedi", "Nur", "Tono", "Fitri", "Bambang", "Rukmini", "Sumarni",
             "Eko", "Ratna", "Darto", "Marsini"]
    last = ["Hidayat", "Santoso", "Wahyuni", "Pratama", "Lestari", "Susanti", "Rahman", "Wibowo",
            "Handayani", "Saputra", "Nugroho", "Kurniawan", "Aryani", "Setiawan", "Purnomo", "Suryani"]
    P = {
        "miskin": dict(des=(1, 3), inc=(0, 1_200_000), job=["Tidak Bekerja", "Buruh Harian/Serabutan", "Petani/Nelayan Kecil"],
                       rm=["Sangat Tidak Layak", "Tidak Layak", "Semi Permanen"], tg=(2, 6),
                       ed=["Tidak Sekolah", "SD", "SMP"], aset=["Tidak Punya Aset", "Aset Minim"]),
        "rentan": dict(des=(3, 6), inc=(1_000_000, 2_800_000), job=["Buruh Harian/Serabutan", "Pedagang Kecil", "Petani/Nelayan Kecil"],
                       rm=["Tidak Layak", "Semi Permanen", "Permanen Sederhana"], tg=(1, 5),
                       ed=["SD", "SMP", "SMA"], aset=["Aset Minim", "Aset Sedang"]),
        "menengah": dict(des=(6, 10), inc=(2_500_000, 7_000_000), job=["Pedagang Kecil", "Karyawan Swasta", "PNS/TNI/Polri"],
                         rm=["Permanen Sederhana", "Permanen Baik"], tg=(0, 3),
                         ed=["SMA", "Diploma/Sarjana"], aset=["Aset Sedang", "Aset Cukup", "Aset Banyak"]),
    }
    rows, used, k = [], set(start_codes), 0
    while len(rows) < n:
        k += 1
        kode = f"WRG-{k:03d}"
        if kode in used:
            continue
        used.add(kode)
        p = P[random.choices(list(P), [0.4, 0.35, 0.25])[0]]
        rows.append(dict(
            kode=kode, nama=f"{random.choice(first)} {random.choice(last)}",
            umur=random.choice([random.randint(20, 40), random.randint(35, 59), random.randint(60, 80)]),
            pekerjaan=random.choice(p["job"]),
            status=random.choices(list(CATS["status"]), [0.15, 0.55, 0.12, 0.18])[0],
            pendapatan=round(random.uniform(*p["inc"]) / 50_000) * 50_000,
            desil=random.randint(*p["des"]), rumah=random.choice(p["rm"]),
            tanggungan=random.randint(*p["tg"]), pendidikan=random.choice(p["ed"]),
            aset=random.choice(p["aset"]),
            disabilitas=random.choices(list(CATS["disabilitas"]), [0.85, 0.07, 0.05, 0.03])[0]))
    return rows


# ------------------------------------------------------------------ ENGINE SAW + TOPSIS
def kendall(a, b):
    c = d = 0
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            s = np.sign(a[i] - a[j]) * np.sign(b[i] - b[j])
            c += s > 0
            d += s < 0
    return (c - d) / (c + d) if (c + d) else 1.0


def run_spk(db):
    crit, alts, st = db.criteria(), db.alts(), db.settings()
    tot = sum(c["bobot"] for c in crit)
    if abs(tot - 100) > 0.01:
        raise ValueError(f"Total bobot kriteria harus 100% (saat ini {tot:.2f}%).")
    if len(alts) < 2:
        raise ValueError("Minimal 2 data alternatif diperlukan untuk perhitungan.")
    codes = [c["kode"] for c in crit]
    kodes, names = [a["kode"] for a in alts], [a["nama"] for a in alts]
    X = np.array([[score(c["field"], a[c["field"]]) for c in crit] for a in alts], float)
    w = np.array([c["bobot"] for c in crit]) / 100
    ben = np.array([c["tipe"] == "Benefit" for c in crit])
    n, m = X.shape

    # SAW
    R = np.zeros_like(X)
    for j in range(m):
        R[:, j] = X[:, j] / X[:, j].max() if ben[j] else X[:, j].min() / X[:, j]
    Ws = R * w
    saw = Ws.sum(1)
    # TOPSIS
    den = np.sqrt((X ** 2).sum(0))
    den[den == 0] = 1
    N = X / den
    Y = N * w
    Ap = np.where(ben, Y.max(0), Y.min(0))
    An = np.where(ben, Y.min(0), Y.max(0))
    Dp = np.sqrt(((Y - Ap) ** 2).sum(1))
    Dn = np.sqrt(((Y - An) ** 2).sum(1))
    V = np.divide(Dn, Dp + Dn, out=np.zeros(n), where=(Dp + Dn) > 0)

    rk = lambda v: pd.Series(v).rank(ascending=False, method="min").astype(int).values
    rs, rt = rk(saw), rk(V)
    df = pd.DataFrame({"Kode": kodes, "Nama": names, "SAW": saw, "Rank SAW": rs,
                       "TOPSIS": V, "Rank TOPSIS": rt, "Selisih": rs - rt})
    met = st["metode"]
    col, rcol = ("SAW", "Rank SAW") if met == "SAW" else ("TOPSIS", "Rank TOPSIS")
    df["Rank Final"] = rk(df[col].values)
    df["Status"] = np.where((df["Rank Final"] <= st["kuota"]) & (df[col] >= st["ambang"]),
                            "Direkomendasikan", "Tidak Terpilih")
    ranked = df.sort_values(["Rank Final", "Kode"]).reset_index(drop=True)

    def mk(M, extra=None):
        d = pd.DataFrame(M, columns=codes)
        d.insert(0, "Nama", names)
        d.insert(0, "Kode", kodes)
        if extra:
            for k, v in extra.items():
                d[k] = v
        return d

    def tail(d, rows):
        return pd.concat([d, pd.DataFrame(rows, columns=d.columns)], ignore_index=True)

    Xd = tail(mk(X.astype(int)), [["w", "Bobot"] + [f"{x:g}%" for x in w * 100],
                                   ["tipe", "Jenis"] + [c["tipe"] for c in crit]])
    topw = tail(mk(Y), [["A+", "Solusi Ideal Positif"] + list(Ap), ["A-", "Solusi Ideal Negatif"] + list(An)])
    steps = {
        "Matriks Keputusan (X)": Xd,
        "SAW: Normalisasi (R)": mk(R),
        "SAW: Terbobot & Skor": mk(Ws, {"Skor SAW": saw, "Rank": rs}),
        "TOPSIS: Normalisasi (R)": mk(N),
        "TOPSIS: Matriks Terbobot (Y)": topw,
        "TOPSIS: Jarak & Preferensi": pd.DataFrame({"Kode": kodes, "Nama": names, "D+": Dp, "D-": Dn,
                                                    "V (Preferensi)": V, "Rank": rt}),
    }
    k = max(1, st["kuota"])
    top_s, top_t = set(df.nsmallest(k, "Rank SAW", keep="all")["Kode"]), set(df.nsmallest(k, "Rank TOPSIS", keep="all")["Kode"])
    sp = float(np.corrcoef(rs, rt)[0, 1]) if rs.std() > 0 and rt.std() > 0 else 1.0
    metrics = {"spearman": sp, "kendall": kendall(rs, rt),
               "overlap": len(top_s & top_t) / max(1, min(k, n)),
               "mad": float(np.abs(rs - rt).mean()), "same": int((rs == rt).sum()),
               "maxdiff": int(np.abs(rs - rt).max())}
    return {"df": df, "ranked": ranked, "steps": steps, "metrics": metrics, "crit": crit,
            "st": st, "rcol": rcol, "col": col}


# ------------------------------------------------------------------ WIDGET HELPER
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
        im = _grad(w * S, h * S, BLUE_RGB, VIOLET_RGB, 1.0, 0.0)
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
    """Tombol/pill gradasi biru-ungu (kind='grad'), item menu sidebar ('nav'/'logout')."""

    def __init__(s, master, text, cmd=None, w=None, h=34, size=11, kind="grad", anchor="center",
                 static=False, pill=False, bg=None):
        sc = scale_of(master)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(size * sc)), weight="bold")
        pw = int(w * sc) if w else s.font.measure(text) + int(36 * sc)
        ph = int(h * sc)
        super().__init__(master, width=pw, height=ph, bg=bg or bg_of(master), highlightthickness=0, bd=0,
                         cursor="" if static else "hand2")
        s.pw, s.ph, s.kind, s.cmd, s.active = pw, ph, kind, cmd, False
        r = ph // 2 if pill else int(9 * sc)
        s.I = {"act": _rimg(pw, ph, r, grad=True), "hov": _rimg(pw, ph, r, grad=True, boost=.2)}
        if kind == "grad":
            s.I["n"] = s.I["act"]
        else:
            s.I["n"] = _rimg(pw, ph, r, fill=(0, 0, 0, 0))
            s.I["hov"] = _rimg(pw, ph, r, fill=(38, 47, 117, 255) if kind == "nav" else (96, 28, 70, 255))
        s.base = {"grad": "white", "nav": NAV_TXT, "logout": "#FF9BB5"}[kind]
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        s.tx = s.create_text(pw // 2 if anchor == "center" else int(16 * sc), ph // 2, text=text, font=s.font,
                             fill=s.base, anchor=anchor)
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
    """Garis aksen gradasi biru-ungu selebar induknya."""

    def __init__(s, master, h=4):
        sc = scale_of(master)
        s._h, s._w = max(2, int(h * sc)), 0
        super().__init__(master, height=s._h, width=10, bg=bg_of(master), highlightthickness=0, bd=0)
        s.bind("<Configure>", s._draw)

    def _draw(s, e):
        if e.width < 4 or e.width == s._w:
            return
        s._w = e.width
        im = _grad(e.width, s._h, BLUE_RGB, VIOLET_RGB, 1.0, 0.0)
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2, fill=255)
        im.putalpha(m)
        s._ph = ImageTk.PhotoImage(im)
        s.delete("all")
        s.create_image(0, 0, anchor="nw", image=s._ph)


def btn(master, text, cmd, kind="primary", width=None, h=34, size=11):
    if kind == "primary":
        return GBtn(master, text, cmd, w=width, h=h, size=size)
    col = {"ghost": ("#EEF0FF", "#E1E5FF", TEXT), "danger": ("#FBE6EC", "#F6D2DC", "#B03A5E"),
           "sky": ("#E8EEFF", "#D5DEFF", "#1E43CC"), "side": ("#262F75", "#313C94", "#E8EEFF")}[kind]
    f = tkfont.Font(family="Segoe UI", size=-size, weight="bold")
    return ctk.CTkButton(master, text=text, command=cmd, fg_color=col[0], hover_color=col[1], text_color=col[2],
                         corner_radius=8, height=h, width=width or f.measure(text) + 30, font=F(size, True))


def style_tree():
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=28,
                 borderwidth=0, font=("Segoe UI", 10))
    st.configure("Treeview.Heading", background="#EEF0FF", foreground=PRI_D, relief="flat",
                 font=("Segoe UI", 10, "bold"), padding=(6, 6))
    st.map("Treeview", background=[("selected", "#D5DEFF")], foreground=[("selected", TEXT)])
    st.map("Treeview.Heading", background=[("active", "#E2E8F0")])


def fmt(v):
    if isinstance(v, (float, np.floating)):
        return f"{v:.4f}"
    return str(v)


def rp(v):
    return "Rp " + f"{int(v):,}".replace(",", ".")


class Table(ctk.CTkFrame):
    def __init__(s, master, height=12):
        super().__init__(master, fg_color=CARD, corner_radius=10, border_width=1, border_color=BORDER)
        s.tv = ttk.Treeview(s, show="headings", height=height, selectmode="browse")
        s.tv.grid(row=0, column=0, sticky="nsew", padx=4, pady=4)
        s.grid_rowconfigure(0, weight=1)
        s.grid_columnconfigure(0, weight=1)
        # scrollbar modern: tipis, bulat, tanpa panah, melayang di atas tabel & hanya muncul saat kursor di tabel
        sbk = dict(fg_color=CARD, button_color="#C3CBF5", button_hover_color=PRI, corner_radius=5, border_spacing=1)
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
        s.tv.tag_configure("alt", background="#F7F8FF")
        s.tv.tag_configure("top", background=PRI_L)
        s.tv.tag_configure("bad", background="#FBEDEE")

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
        s.tv.delete(*s.tv.get_children())
        s.tv["columns"] = cols
        for ci, c in enumerate(cols):
            vals = [str(r[ci]) for r in rows[:60]]
            a = "center" if (c in center or (vals and all(NUMRE.match(v) for v in vals))) else "w"   # teks rata kiri, angka tengah
            s.tv.heading(c, text=c, anchor=a)
            kw = {} if stretch is None else {"stretch": c == stretch}
            s.tv.column(c, width=(widths or {}).get(c, 95), minwidth=50, anchor=a, **kw)
        for i, r in enumerate(rows):
            tag = (tags[i] if tags and tags[i] else ("alt" if i % 2 else ""))
            s.tv.insert("", "end", iid=str(iids[i]) if iids else None, values=r, tags=(tag,))

    def load_df(s, df, widths=None, tags=None):
        s.load(list(df.columns), [[fmt(v) for v in r] for r in df.values.tolist()],
               {"Nama": 170, **(widths or {})}, tags)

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
        ax.grid(axis="y", color="#EDF2F7")
        ax.set_axisbelow(True)
        fn(ax)
        s.fig.tight_layout()
        s.cv.draw_idle()


def short(n, k=12):
    return n if len(n) <= k else n[:k - 1] + "…"


def bar_compare(ax, df, n=10, title="", k=1.0):
    d = df.nsmallest(n, "Rank Final") if "Rank Final" in df else df.head(n)
    x = np.arange(len(d))
    ax.bar(x - 0.2, d["SAW"] * k, 0.4, label="SAW", color=PRI)
    ax.bar(x + 0.2, d["TOPSIS"] * k, 0.4, label="TOPSIS", color=SKY)
    ax.set_ylim(0, max(d["SAW"].max(), d["TOPSIS"].max()) * 1.30)
    ax.set_xticks(x)
    ax.set_xticklabels([short(v) for v in d["Nama"]], rotation=40, ha="right")
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")
    ax.legend(fontsize=8, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2,
              handlelength=1.2, columnspacing=1.5)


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
                         scrollbar_button_color="#D5DEFF", scrollbar_button_hover_color="#B9C6FF")
        s.app, s.db = app, app.db
        s.build()

    def place_configure(s, cnf={}, **kw):
        """Animasi geser harus menggerakkan bingkai luar, bukan bingkai isi yang dikelola canvas."""
        return s._parent_frame.place_configure(cnf, **kw)

    def build(s):
        pass

def title_row(parent, text, sub=""):
    f = ctk.CTkFrame(parent, fg_color="transparent")
    ctk.CTkLabel(f, text=text, font=F(13, True), text_color=TEXT).pack(anchor="w")
    if sub:
        ctk.CTkLabel(f, text=sub, font=F(11), text_color=MUTED, wraplength=900, justify="left").pack(anchor="w")
    return f


# ------------------------------------------------------------------ DASHBOARD
class Dashboard(ScrollPage):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1, uniform="d")
        s.grid_rowconfigure(1, minsize=360)
        alts, crit, st = s.db.alts(), s.db.criteria(), s.db.settings()
        res = s.app.try_run(silent=True)
        row = ctk.CTkFrame(s, fg_color="transparent")
        row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        row.grid_columnconfigure(tuple(range(5)), weight=1, uniform="c")
        row.grid_rowconfigure(0, minsize=104)
        topS = topT = ("-", "")
        if res:
            r = res["df"].loc[res["df"]["SAW"].idxmax()]
            topS = (f"{r['SAW']:.4f}", r["Nama"])
            r = res["df"].loc[res["df"]["TOPSIS"].idxmax()]
            topT = (f"{r['TOPSIS']:.4f}", r["Nama"])
        numS = float(topS[0]) if topS[0] != "-" else None
        numT = float(topT[0]) if topT[0] != "-" else None
        cols = [PRI, "#4B4CF5", "#6B3FF2", SKY, VIOLET_D]            # biru -> ungu
        tints = ["#E8EEFF", "#E9EAFF", "#EFE8FF", "#F3E6FF", "#EBE3FF"]
        data = [("Total Alternatif", str(len(alts)), "warga terdata", "👥", len(alts), "{:.0f}"),
                ("Jumlah Kriteria", str(len(crit)), "kriteria aktif", "🧩", len(crit), "{:.0f}"),
                ("Kuota Penerima", str(st["kuota"]), f"metode: {st['metode']}", "🎯", st["kuota"], "{:.0f}"),
                ("Skor Tertinggi SAW", topS[0], short(topS[1], 20), "🏆", numS, "{:.4f}"),
                ("Skor Tertinggi TOPSIS", topT[0], short(topT[1], 20), "⭐", numT, "{:.4f}")]
        for i, (t, v, sub, ic, num, nf) in enumerate(data):
            col, tint = cols[i], tints[i]
            c = card(row, width=10, height=104)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            c.pack_propagate(False)
            ctk.CTkLabel(c, text=ic, width=46, height=46, corner_radius=12, fg_color=tint, text_color=col,
                         font=F(20)).pack(side="left", padx=(14, 10), pady=14)
            b = ctk.CTkFrame(c, fg_color="transparent")
            b.pack(side="left", fill="both", expand=True, pady=12)
            ctk.CTkLabel(b, text=t, font=F(11), text_color=MUTED).pack(anchor="w")
            vl = ctk.CTkLabel(b, text=v, font=F(22, True), text_color=TEXT)
            vl.pack(anchor="w")
            ctk.CTkLabel(b, text=sub, font=F(10), text_color=col).pack(anchor="w")
            GStrip(c, h=4).place(x=12, y=1, relwidth=1, width=-24)
            if num is not None:
                s.app.count_up(vl, num, nf)
        if not alts or not res:
            e = card(s, height=430)
            e.grid(row=1, column=0, columnspan=2, rowspan=2, sticky="nsew")
            mid = ctk.CTkFrame(e, fg_color="transparent")
            mid.place(relx=.5, rely=.45, anchor="center")
            s.app.empty_logo = ctk.CTkImage(make_logo(160), size=(84, 84))
            ctk.CTkLabel(mid, image=s.app.empty_logo, text="").pack()
            ctk.CTkLabel(mid, text="Belum ada data untuk dihitung", font=F(18, True), text_color=TEXT).pack(pady=(12, 4))
            ctk.CTkLabel(mid, text=(s.app.last_err or "Tambahkan data alternatif atau generate data dummy untuk demo."),
                         font=F(12), text_color=MUTED).pack()
            btn(mid, "⚡ Generate Data Dummy", lambda: s.app.show("alt", dummy=True), width=220).pack(pady=16)
            return
        c1, c2 = Chart(s, 5, 3.4, fixed=360), Chart(s, 5, 3.4, fixed=360)
        c1.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        c2.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        c1.anim(lambda ax, k: bar_compare(ax, res["ranked"], 5, "Top 5 Prioritas - SAW vs TOPSIS", k))
        ds = pd.Series([a["desil"] for a in alts]).value_counts().reindex(range(1, 11), fill_value=0)

        def f2(ax, k=1.0):
            ax.bar(ds.index, ds.values * k, color=[lerp_hex((i - 1) / 9) for i in ds.index])
            ax.set_ylim(0, max(1, ds.max()) * 1.15)
            ax.set_xticks(range(1, 11))
            ax.set_title("Distribusi Desil Warga", fontsize=10, color=TEXT, loc="left", fontweight="bold")
        c2.anim(f2)
        box = card(s)
        box.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        box.grid_columnconfigure(0, weight=1)
        box.grid_rowconfigure(1, weight=1)
        rk_ = res["ranked"]
        d = rk_[rk_["Status"] == "Direkomendasikan"]
        if d.empty:
            d = rk_.head(max(1, st["kuota"]))
        nrec = int((res["df"]["Status"] == "Direkomendasikan").sum())
        hd = ctk.CTkFrame(box, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text=f"Penerima Direkomendasikan ({len(d)})", font=F(13, True), text_color=TEXT).pack(side="left")
        ctk.CTkLabel(hd, text=f"{nrec} direkomendasikan dari kuota {st['kuota']}  •  metode {st['metode']}",
                     font=F(10), text_color=MUTED).pack(side="right")
        COLS = [(0, 90, 0), (1, 200, 1), (2, 230, 0), (3, 230, 0), (4, 200, 0)]

        def grid_cfg(fr):
            for c, ms, wt in COLS:
                fr.grid_columnconfigure(c, minsize=ms, weight=wt)
        tbl = ctk.CTkFrame(box, fg_color="transparent")
        tbl.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))
        tbl.grid_columnconfigure(0, weight=1)
        hf = ctk.CTkFrame(tbl, fg_color="#EEF0FF", corner_radius=10)
        hf.pack(fill="x", pady=(0, 4))
        grid_cfg(hf)
        for c, txt, anc in [(0, "PERINGKAT", "center"), (1, "PENERIMA", "w"), (2, "SKOR SAW", "w"),
                            (3, "SKOR TOPSIS", "w"), (4, "STATUS", "center")]:
            ctk.CTkLabel(hf, text=txt, font=F(10, True), text_color=PRI_D, anchor=anc).grid(
                row=0, column=c, sticky="ew", padx=10, pady=8)
        for i, (_, r) in enumerate(d.iterrows()):
            rec = r["Status"] == "Direkomendasikan"
            rk = int(r["Rank Final"])
            fr = ctk.CTkFrame(tbl, fg_color=("#F4F6FF" if i % 2 == 0 else "#FFFFFF"), corner_radius=10,
                              border_width=1, border_color="#EEF0FF")
            fr.pack(fill="x", pady=2)
            grid_cfg(fr)
            top3 = rk <= 3
            bs = 46 if top3 else 40
            ctk.CTkLabel(fr, text=str(rk), image=rank_badge(rk, len(d), bs), compound="center",
                         width=bs, height=bs, fg_color="transparent", text_color="white",
                         font=F(17 if top3 else 14, True)).grid(row=0, column=0, pady=6)
            nm = ctk.CTkFrame(fr, fg_color="transparent")
            nm.grid(row=0, column=1, sticky="w", padx=10)
            ctk.CTkLabel(nm, text=r["Nama"], font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(nm, text=f"{r['Kode']}  •  peringkat SAW #{int(r['Rank SAW'])}", font=F(10),
                         text_color=MUTED, anchor="w").pack(anchor="w")
            for c, key, pc in [(2, "SAW", PRI), (3, "TOPSIS", SKY)]:
                cell = ctk.CTkFrame(fr, fg_color="transparent")
                cell.grid(row=0, column=c, sticky="w", padx=10)
                pb = ctk.CTkProgressBar(cell, width=120, height=8, corner_radius=4, progress_color=pc,
                                        fg_color="#E6E3F8")
                pb.set(max(0, min(1, float(r[key]))))
                pb.pack(side="left")
                ctk.CTkLabel(cell, text=f"{r[key]:.4f}", font=F(11, True), text_color=TEXT).pack(side="left", padx=8)
            ctk.CTkLabel(fr, text="✔ Direkomendasikan" if rec else "✖ Tidak Terpilih", height=24, corner_radius=12,
                         fg_color="#E3F8EE" if rec else "#FBE6EC", text_color="#0F8A5F" if rec else "#B03A5E",
                         font=F(10, True)).grid(row=0, column=4, padx=10)


# ------------------------------------------------------------------ KRITERIA
class KriteriaPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=3)
        s.grid_columnconfigure(1, weight=2)
        s.grid_rowconfigure(1, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        s.tot = ctk.CTkLabel(bar, text="", font=F(13, True))
        s.tot.pack(side="left", padx=16, pady=12)
        for t, c, k in [("🔁 Reset Default", s.reset, "ghost"), ("⚖ Normalisasi ke 100%", s.norm, "sky"),
                        ("✏ Edit Kriteria", s.edit, "primary")]:
            btn(bar, t, c, k).pack(side="right", padx=6, pady=8)
        s.tb = Table(s)
        s.tb.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        s.tb.tv.bind("<Double-1>", lambda e: s.edit())
        rp_ = card(s)
        rp_.grid(row=1, column=1, sticky="nsew")
        rp_.grid_columnconfigure(0, weight=1)
        rp_.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(rp_, text="Aturan Konversi Skor", font=F(14, True), text_color=TEXT).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 0))
        ctk.CTkLabel(rp_, text="Nilai kriteria diubah ke skor 1-5 (desil 1-10)", font=F(10), text_color=MUTED).grid(row=1, column=0, sticky="w", padx=16, pady=(0, 4))
        s.rs = ctk.CTkScrollableFrame(rp_, fg_color="transparent", corner_radius=0,
                                      scrollbar_button_color="#D5DEFF", scrollbar_button_hover_color="#B9C6FF")
        s.rs.grid(row=2, column=0, sticky="nsew", padx=(6, 2), pady=(0, 8))
        s.load()

    def load(s):
        crit = s.db.criteria()
        tot = sum(c["bobot"] for c in crit)
        ok = abs(tot - 100) < 0.01
        s.tot.configure(text=f"Total Bobot: {tot:g}%  {'✔ Valid' if ok else '✖ Harus 100%'}",
                        text_color=PRI_D if ok else ROSE)
        s.tb.load(["Kode", "Kriteria", "Bobot (%)", "Tipe", "Keterangan"],
                  [[c["kode"], c["nama"], f"{c['bobot']:g}", c["tipe"], c["ket"]] for c in crit],
                  {"Kriteria": 150, "Keterangan": 380}, iids=[c["urut"] for c in crit])
        for w in s.rs.winfo_children():
            w.destroy()
        for c in crit:
            s.rule_card(c)

    def rule_card(s, c):
        ben = c["tipe"] == "Benefit"
        col, tint = (PRI, "#E8EEFF") if ben else (ROSE, "#FBE6EC")
        box = ctk.CTkFrame(s.rs, fg_color="#FAFAFF", corner_radius=12, border_width=1, border_color=BORDER)
        box.pack(fill="x", padx=6, pady=5)
        hd = ctk.CTkFrame(box, fg_color="transparent")
        hd.pack(fill="x", padx=10, pady=(10, 4))
        ctk.CTkLabel(hd, text=c["kode"], width=40, height=24, corner_radius=8, fg_color=PRI, text_color="white",
                     font=F(10, True)).pack(side="left")
        ctk.CTkLabel(hd, text=c["nama"], font=F(12, True), text_color=TEXT).pack(side="left", padx=8)
        ctk.CTkLabel(hd, text=f"{c['bobot']:g}%", width=44, height=22, corner_radius=11, fg_color=tint,
                     text_color=col, font=F(10, True)).pack(side="right")
        ctk.CTkLabel(hd, text=c["tipe"], height=22, corner_radius=11, fg_color=tint, text_color=col,
                     font=F(10, True)).pack(side="right", padx=6)
        for i, (lab, sc_) in enumerate(rule_items(c["field"])):
            r = ctk.CTkFrame(box, fg_color="#F1F3FF" if i % 2 == 0 else "transparent", corner_radius=8)
            r.pack(fill="x", padx=8, pady=1)
            if sc_ is not None:
                ctk.CTkLabel(r, text=str(sc_), width=26, height=22, corner_radius=7, text_color="white",
                             fg_color=lerp_hex((int(sc_) - 1) / 4 if int(sc_) <= 5 else 1), font=F(10, True)).pack(side="right", padx=6, pady=3)
            ctk.CTkLabel(r, text=lab, font=F(11), text_color=TEXT, anchor="w", justify="left",
                         wraplength=230).pack(side="left", padx=8, pady=3)
        ctk.CTkFrame(box, height=6, fg_color="transparent").pack()

    def edit(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih kriteria terlebih dahulu.")
        c = [x for x in s.db.criteria() if str(x["urut"]) == iid][0]
        w = ctk.CTkToplevel(s)
        w.title(f"Edit {c['kode']} - {c['nama']}")
        w.geometry("420x420")
        w.configure(fg_color=BG)
        w.after(120, w.grab_set)
        bv, tv = tk.StringVar(value=f"{c['bobot']:g}"), tk.StringVar(value=c["tipe"])
        ctk.CTkLabel(w, text=f"{c['kode']} - {c['nama']}", font=F(15, True), text_color=TEXT).pack(pady=(16, 8))
        ctk.CTkLabel(w, text="Bobot (%)", text_color=MUTED).pack(anchor="w", padx=24)
        ctk.CTkEntry(w, textvariable=bv).pack(fill="x", padx=24, pady=(0, 8))
        ctk.CTkLabel(w, text="Jenis Kriteria", text_color=MUTED).pack(anchor="w", padx=24)
        ctk.CTkSegmentedButton(w, values=["Benefit", "Cost"], variable=tv, selected_color=PRI,
                               selected_hover_color=PRI_D).pack(fill="x", padx=24, pady=(0, 8))
        ctk.CTkLabel(w, text="Keterangan", text_color=MUTED).pack(anchor="w", padx=24)
        kt = ctk.CTkTextbox(w, height=90)
        kt.pack(fill="x", padx=24, pady=(0, 10))
        kt.insert("1.0", c["ket"])

        def save():
            try:
                b = float(bv.get().replace(",", "."))
                assert 0 <= b <= 100
            except Exception:
                return messagebox.showerror("Validasi", "Bobot harus angka 0-100.", parent=w)
            s.db.q("UPDATE kriteria SET bobot=?, tipe=?, ket=? WHERE urut=?",
                   (b, tv.get(), kt.get("1.0", "end").strip(), c["urut"]))
            w.destroy()
            s.load()
        btn(w, "💾 Simpan", save).pack(pady=8)

    def norm(s):
        crit = s.db.criteria()
        tot = sum(c["bobot"] for c in crit)
        if tot <= 0:
            return messagebox.showerror("Error", "Total bobot 0, tidak dapat dinormalisasi.")
        acc = 0
        for i, c in enumerate(crit):
            b = round(c["bobot"] * 100 / tot, 2) if i < len(crit) - 1 else round(100 - acc, 2)
            acc += b
            s.db.q("UPDATE kriteria SET bobot=? WHERE urut=?", (b, c["urut"]))
        s.load()

    def reset(s):
        if messagebox.askyesno("Konfirmasi", "Kembalikan semua kriteria ke pengaturan default?"):
            s.db.reset_criteria()
            s.load()


# ------------------------------------------------------------------ ALTERNATIF
class AltForm(ctk.CTkToplevel):
    def __init__(s, master, data, on_save):
        super().__init__(master)
        s.title("Data Alternatif")
        s.geometry("560x560")
        s.configure(fg_color=BG)
        s.after(120, s.grab_set)
        s.on_save, s.vars = on_save, {}
        ctk.CTkLabel(s, text="Form Data Warga", font=F(16, True), text_color=TEXT).pack(pady=(14, 6))
        g = card(s)
        g.pack(fill="both", expand=True, padx=16, pady=8)
        g.grid_columnconfigure((1, 3), weight=1)
        for i, f in enumerate(ALT_COLS):
            r, c = divmod(i, 2)
            v = tk.StringVar(value=str(data.get(f, "")) if data.get(f) is not None else "")
            s.vars[f] = v
            ctk.CTkLabel(g, text=LABEL[f], text_color=MUTED, font=F(11)).grid(row=r, column=c * 2, sticky="w", padx=(14, 6), pady=7)
            if f in CATS:
                w = ctk.CTkComboBox(g, values=list(CATS[f]), variable=v, state="readonly", width=170)
                if not v.get():
                    v.set(list(CATS[f])[0])
            elif f == "desil":
                w = ctk.CTkComboBox(g, values=[str(i) for i in range(1, 11)], variable=v, state="readonly", width=170)
                if not v.get():
                    v.set("1")
            else:
                w = ctk.CTkEntry(g, textvariable=v, width=170)
            w.grid(row=r, column=c * 2 + 1, sticky="ew", padx=(0, 12), pady=7)
        s.hint = ctk.CTkLabel(s, text="Pendapatan dalam Rupiah per bulan, contoh: 1200000", font=F(10), text_color=MUTED)
        s.hint.pack()
        btn(s, "💾 Simpan", s.save).pack(pady=10)

    def save(s):
        try:
            d = validate_alt({k: v.get() for k, v in s.vars.items()})
            s.on_save(d)
            s.destroy()
        except sqlite3.IntegrityError:
            messagebox.showerror("Validasi", "Kode sudah digunakan.", parent=s)
        except ValueError as e:
            messagebox.showerror("Validasi", str(e), parent=s)


class AlternatifPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        r1 = ctk.CTkFrame(bar, fg_color="transparent")
        r1.pack(fill="x", padx=10, pady=(10, 4))
        s.q = tk.StringVar()
        s.q.trace_add("write", lambda *a: s.load())
        ctk.CTkEntry(r1, textvariable=s.q, placeholder_text="🔍 Cari kode / nama...", width=240).pack(side="left", padx=4)
        s.fd = ctk.CTkOptionMenu(r1, values=["Semua Desil"] + [f"Desil {i}" for i in range(1, 11)], width=130,
                                 fg_color="#EDF2F7", button_color="#CBD5E0", text_color=TEXT,
                                 command=lambda v: s.load())
        s.fd.pack(side="left", padx=4)
        s.fp = ctk.CTkOptionMenu(r1, values=["Semua Pekerjaan"] + list(CATS["pekerjaan"]), width=190,
                                 fg_color="#EDF2F7", button_color="#CBD5E0", text_color=TEXT,
                                 command=lambda v: s.load())
        s.fp.pack(side="left", padx=4)
        s.cnt = ctk.CTkLabel(r1, text="", text_color=MUTED)
        s.cnt.pack(side="right", padx=8)
        r2 = ctk.CTkFrame(bar, fg_color="transparent")
        r2.pack(fill="x", padx=10, pady=(0, 10))
        for t, c, k in [("➕ Tambah", s.add, "primary"), ("✏ Edit", s.edit, "sky"), ("🗑 Hapus", s.delete, "danger"),
                        ("📥 Import", s.imp, "ghost"), ("📤 Export", s.exp, "ghost"), ("📄 Template", s.tpl, "ghost"),
                        ("⚡ Data Dummy", s.dummy, "primary"), ("🧹 Hapus Semua", s.clear, "danger")]:
            btn(r2, t, c, k, h=30).pack(side="left", padx=3)
        s.tb = Table(s)
        s.tb.grid(row=1, column=0, sticky="nsew")
        s.tb.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()
        if s.app.pending_dummy:
            s.app.pending_dummy = False
            s.after(200, s.dummy)

    def load(s):
        rows = s.db.alts()
        q = s.q.get().lower().strip()
        if q:
            rows = [r for r in rows if q in r["kode"].lower() or q in r["nama"].lower()]
        if s.fd.get() != "Semua Desil":
            rows = [r for r in rows if r["desil"] == int(s.fd.get().split()[1])]
        if s.fp.get() != "Semua Pekerjaan":
            rows = [r for r in rows if r["pekerjaan"] == s.fp.get()]
        cols = [LABEL[c] for c in ALT_COLS]
        s.tb.load(cols, [[r["kode"], r["nama"], r["umur"], r["pekerjaan"], r["status"], rp(r["pendapatan"]),
                          r["desil"], r["rumah"], r["tanggungan"], r["pendidikan"], r["aset"], r["disabilitas"]]
                         for r in rows],
                  {"Nama": 150, "Pekerjaan": 160, "Status Perkawinan": 120, "Pendapatan": 110, "Kondisi Rumah": 140,
                   "Jumlah Tanggungan": 130, "Pendidikan": 110, "Aset": 120, "Disabilitas": 90, "Umur": 60, "Desil": 60},
                  iids=[r["id"] for r in rows])
        s.cnt.configure(text=f"{len(rows)} data")

    def add(s):
        AltForm(s, {}, lambda d: (s.db.q("INSERT INTO alternatif(" + ",".join(ALT_COLS) + ") VALUES(" +
                                        ",".join("?" * len(ALT_COLS)) + ")", [d[c] for c in ALT_COLS]), s.load()))

    def edit(s):
        iid = s.tb.selected()
        if iid is None:
            return messagebox.showinfo("Info", "Pilih data terlebih dahulu.")
        d = s.db.all("SELECT * FROM alternatif WHERE id=?", (iid,))[0]
        d["pendapatan"] = int(d["pendapatan"])
        AltForm(s, d, lambda n: (s.db.upsert_alt(n, int(iid)), s.load()))

    def delete(s):
        iid = s.tb.selected()
        if iid and messagebox.askyesno("Hapus", "Hapus data terpilih?"):
            s.db.q("DELETE FROM alternatif WHERE id=?", (iid,))
            s.load()

    def clear(s):
        if messagebox.askyesno("Hapus Semua", "Hapus SELURUH data alternatif? Tindakan ini tidak dapat dibatalkan."):
            s.db.q("DELETE FROM alternatif")
            s.load()

    def dummy(s):
        dlg = ctk.CTkInputDialog(text="Jumlah data dummy (15 - 50):", title="Generate Data Dummy")
        v = dlg.get_input()
        if v is None:
            return
        try:
            n = int(v)
            assert 15 <= n <= 50
        except Exception:
            return messagebox.showerror("Validasi", "Masukkan angka 15 sampai 50.")
        ans = None
        if s.db.alts():
            ans = messagebox.askyesnocancel("Data Lama", "Hapus data lama sebelum generate?\nYa = ganti, Tidak = tambahkan.")
            if ans is None:
                return
            if ans:
                s.db.q("DELETE FROM alternatif")
        for d in gen_dummy(n, [a["kode"] for a in s.db.alts()]):
            s.db.upsert_alt(d)
        s.load()
        messagebox.showinfo("Selesai", f"{n} data dummy berhasil dibuat.")

    def df_alts(s):
        rows = s.db.alts()
        return pd.DataFrame([{LABEL[c]: r[c] for c in ALT_COLS} for r in rows], columns=[LABEL[c] for c in ALT_COLS])

    def exp(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx"), ("CSV", "*.csv")],
                                         initialfile="data_alternatif")
        if p:
            df = s.df_alts()
            df.to_csv(p, index=False, encoding="utf-8-sig") if p.endswith(".csv") else df.to_excel(p, index=False)
            messagebox.showinfo("Export", "Data berhasil diekspor.")

    def tpl(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", filetypes=[("Excel", "*.xlsx")],
                                         initialfile="template_import_alternatif")
        if p:
            ex = gen_dummy(3, [])
            pd.DataFrame([{LABEL[c]: r[c] for c in ALT_COLS} for r in ex]).to_excel(p, index=False)
            messagebox.showinfo("Template", "Template disimpan. Isi sesuai pilihan kategori pada aturan skoring.")

    def imp(s):
        p = filedialog.askopenfilename(filetypes=[("Excel/CSV", "*.xlsx *.xls *.csv")])
        if not p:
            return
        try:
            df = pd.read_csv(p) if p.lower().endswith(".csv") else pd.read_excel(p)
        except Exception as e:
            return messagebox.showerror("Import", f"Gagal membaca file:\n{e}")
        norm = lambda x: str(x).lower().replace(" ", "").replace("_", "")
        alias = {norm(LABEL[c]): c for c in ALT_COLS}
        alias.update({norm(c): c for c in ALT_COLS})
        df = df.rename(columns={c: alias[norm(c)] for c in df.columns if norm(c) in alias})
        miss = [LABEL[c] for c in ALT_COLS if c not in df.columns]
        if miss:
            return messagebox.showerror("Import", "Kolom tidak ditemukan: " + ", ".join(miss))
        ok, errs = 0, []
        for i, r in df.iterrows():
            try:
                s.db.upsert_alt(validate_alt(r.to_dict()))
                ok += 1
            except Exception as e:
                errs.append(f"Baris {i + 2}: {e}")
        s.load()
        msg = f"Berhasil: {ok} data. Gagal: {len(errs)}."
        if errs:
            msg += "\n\n" + "\n".join(errs[:8]) + ("\n..." if len(errs) > 8 else "")
        messagebox.showinfo("Hasil Import", msg)


# ------------------------------------------------------------------ PERHITUNGAN
class HitungPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(2, weight=1)
        bar = card(s)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(bar, text="Langkah Perhitungan SAW & TOPSIS", font=F(13, True), text_color=TEXT).pack(side="left", padx=16, pady=12)
        btn(bar, "▶ Hitung Ulang", s.run).pack(side="right", padx=10)
        s.leg = card(s)
        s.leg.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        s.tabs = ctk.CTkTabview(s, fg_color=BG, text_color="white",
                                segmented_button_fg_color=SIDE,
                                segmented_button_selected_color=PRI,
                                segmented_button_selected_hover_color=VIOLET_D,
                                segmented_button_unselected_color=SIDE,
                                segmented_button_unselected_hover_color=NAV_HOVER)
        s.tabs.grid(row=2, column=0, sticky="nsew")
        s.tables = {}
        s.run()

    def draw_legend(s, crit, ncol=5):
        for w in s.leg.winfo_children():
            w.destroy()
        hd = ctk.CTkFrame(s.leg, fg_color="transparent")
        hd.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="Legenda Kriteria", font=F(12, True), text_color=TEXT).pack(side="left")
        for txt, col, tint in (("Cost  •  makin kecil makin prioritas", ROSE, "#FBE6EC"),
                               ("Benefit  •  makin besar makin prioritas", PRI, "#E8EEFF")):
            ctk.CTkLabel(hd, text=txt, height=22, corner_radius=11, fg_color=tint, text_color=col,
                         font=F(10, True)).pack(side="right", padx=(6, 0))
        g = ctk.CTkFrame(s.leg, fg_color="transparent")
        g.pack(fill="x", padx=10, pady=(0, 10))
        g.grid_columnconfigure(tuple(range(ncol)), weight=1, uniform="lg")
        for i, c in enumerate(crit):
            ben = c["tipe"] == "Benefit"
            col, tint = (PRI, "#E8EEFF") if ben else (ROSE, "#FBE6EC")
            chip = ctk.CTkFrame(g, fg_color="#F6F7FF", corner_radius=10, border_width=1, border_color=BORDER)
            chip.grid(row=i // ncol, column=i % ncol, sticky="nsew", padx=4, pady=4)
            top = ctk.CTkFrame(chip, fg_color="transparent")
            top.pack(fill="x", padx=8, pady=(8, 2))
            ctk.CTkLabel(top, text=c["kode"], width=38, height=22, corner_radius=8, fg_color=col,
                         text_color="white", font=F(10, True)).pack(side="left")
            ctk.CTkLabel(top, text=f"{c['bobot']:g}%", height=22, width=42, corner_radius=11, fg_color=tint,
                         text_color=col, font=F(10, True)).pack(side="right")
            ctk.CTkLabel(chip, text=c["nama"], font=F(11, True), text_color=TEXT, anchor="w",
                         justify="left", wraplength=150).pack(fill="x", padx=10)
            ctk.CTkLabel(chip, text=c["tipe"], font=F(10), text_color=col, anchor="w").pack(
                fill="x", padx=10, pady=(0, 8))

    def style_tabs(s):
        try:
            sb = s.tabs._segmented_button
            fnt = F(11, True)
            sb.configure(font=fnt, height=40, corner_radius=20, border_width=5)
            sb.grid_configure(sticky="ew", pady=(0, 8))
            for name, b in sb._buttons_dict.items():
                # lebar tombol mengikuti panjang teks agar tidak terpotong
                b.configure(corner_radius=16, width=fnt.measure(name) + 36)
        except Exception:
            pass

    def run(s):
        res = s.app.try_run()
        for n in list(s.tables):
            s.tabs.delete(n)
        s.tables = {}
        if not res:
            return
        s.draw_legend(res["crit"])
        for name, df in res["steps"].items():
            t = s.tabs.add(name)
            t.grid_columnconfigure(0, weight=1)
            t.grid_rowconfigure(0, weight=1)
            tb = Table(t)
            tb.grid(row=0, column=0, sticky="nsew")
            tb.load_df(df, tags=["top" if str(r[0]) in ("A+", "A-", "w", "tipe") else None for r in df.values.tolist()])
            s.tables[name] = tb
        s.style_tabs()


# ------------------------------------------------------------------ PERBANDINGAN
class BandingPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=3)
        s.grid_columnconfigure(1, weight=2)
        s.grid_rowconfigure(2, weight=1)
        res = s.app.try_run()
        if not res:
            return ctk.CTkLabel(s, text="Tidak ada hasil untuk dibandingkan.", text_color=MUTED).grid(row=0, column=0, pady=40)
        m = res["metrics"]

        def lvl(v):
            return "Sangat kuat" if v >= .9 else "Kuat" if v >= .7 else "Sedang" if v >= .4 else "Lemah"
        row = ctk.CTkFrame(s, fg_color="transparent")
        row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        row.grid_columnconfigure(tuple(range(4)), weight=1, uniform="m")
        k = res["st"]["kuota"]
        for i, (t, v, sub) in enumerate([
                ("Korelasi Spearman", f"{m['spearman']:.3f}", lvl(m["spearman"])),
                ("Kendall Tau", f"{m['kendall']:.3f}", lvl(m["kendall"])),
                (f"Konsistensi Top-{k}", f"{m['overlap'] * 100:.0f}%", "irisan penerima SAW ∩ TOPSIS"),
                ("Rata-rata |Δ Rank|", f"{m['mad']:.2f}", f"{m['same']} alternatif ranking sama")]):
            c = card(row)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            ctk.CTkLabel(c, text=t, font=F(11), text_color=MUTED).pack(anchor="w", padx=14, pady=(10, 0))
            ctk.CTkLabel(c, text=v, font=F(22, True), text_color=PRI_D).pack(anchor="w", padx=14)
            ctk.CTkLabel(c, text=sub, font=F(10), text_color=MUTED).pack(anchor="w", padx=14, pady=(0, 10))
        ctk.CTkLabel(s, text=f"Interpretasi: kedua metode memiliki keselarasan peringkat {lvl(m['spearman']).lower()} "
                             f"(selisih peringkat terbesar {m['maxdiff']}). Baris biru muda = masuk kuota pada kedua metode, dan Baris merah muda = selisih peringkat ≥ 5",
                     font=F(11), text_color=MUTED, wraplength=1000, justify="left").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 6))
        df = res["df"].sort_values(["Rank TOPSIS", "Rank SAW"])
        t = Table(s)
        t.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        t.load(["Kode", "Nama", "Skor SAW", "Rank SAW", "Skor TOPSIS", "Rank TOPSIS", "Δ Rank"],
               [[r["Kode"], r["Nama"], f"{r['SAW']:.4f}", r["Rank SAW"], f"{r['TOPSIS']:.4f}", r["Rank TOPSIS"],
                 f"{r['Selisih']:+d}"] for _, r in df.iterrows()], {"Nama": 160, "Δ Rank": 70},
               ["top" if (r["Rank SAW"] <= k and r["Rank TOPSIS"] <= k) else ("bad" if r["Selisih"] and abs(r["Selisih"]) >= 5 else None)
                for _, r in df.iterrows()])
        right = ctk.CTkScrollableFrame(s, fg_color="transparent", corner_radius=0,
                                       scrollbar_button_color="#D5DEFF", scrollbar_button_hover_color="#B9C6FF")
        right.grid(row=2, column=1, sticky="nsew")
        c1, c2 = Chart(right, 5.2, 3.6, fixed=380), Chart(right, 5.2, 3.6, fixed=380)
        c1.pack(fill="x", pady=(0, 8))
        c2.pack(fill="x", pady=(0, 8))
        c1.anim(lambda ax, k: bar_compare(ax, res["ranked"], 10, "Skor Top 10 - SAW vs TOPSIS", k))

        def sc(ax):
            ax.scatter(res["df"]["Rank SAW"], res["df"]["Rank TOPSIS"], color=PRI, alpha=.8, s=28)
            mx = len(res["df"])
            ax.plot([1, mx], [1, mx], "--", color=AMBER, lw=1)
            ax.set_xlabel("Peringkat SAW", fontsize=8, color=MUTED)
            ax.set_ylabel("Peringkat TOPSIS", fontsize=8, color=MUTED)
            ax.set_title("Sebaran Peringkat (diagonal = identik)", fontsize=10, color=TEXT, loc="left", fontweight="bold")
        c2.draw(sc)


# ------------------------------------------------------------------ LAPORAN
def report_text(res):
    st, m, rk = res["st"], res["metrics"], res["ranked"]
    L = ["LAPORAN HASIL SPK PENENTUAN PENERIMA BANTUAN SOSIAL", st["instansi"].upper(),
         f"Tanggal         : {dt.datetime.now():%d-%m-%Y %H:%M}",
         f"Metode Utama    : {st['metode']}   | Kuota: {st['kuota']}   | Ambang: {st['ambang']:g}",
         f"Jumlah Alternatif: {len(rk)}",
         f"Korelasi Spearman SAW vs TOPSIS: {m['spearman']:.3f} | Kendall: {m['kendall']:.3f} | Konsistensi Top-Kuota: {m['overlap'] * 100:.0f}%",
         "", "DAFTAR PENERIMA DIREKOMENDASIKAN", "-" * 78,
         f"{'No':<4}{'Kode':<10}{'Nama':<26}{'SAW':>10}{'TOPSIS':>10}"]
    for _, r in rk[rk["Status"] == "Direkomendasikan"].iterrows():
        L.append(f"{r['Rank Final']:<4}{r['Kode']:<10}{r['Nama'][:25]:<26}{r['SAW']:>10.4f}{r['TOPSIS']:>10.4f}")
    L += ["-" * 78, "", "Bobot Kriteria:"] + [f"  {c['kode']:<4}{c['nama']:<20}{c['bobot']:>6g}%  {c['tipe']}" for c in res["crit"]]
    return "\n".join(L)


def result_frames(res):
    out = res["ranked"][["Rank Final", "Kode", "Nama", "SAW", "Rank SAW", "TOPSIS", "Rank TOPSIS", "Selisih", "Status"]].copy()
    out.columns = ["Peringkat", "Kode", "Nama", "Skor SAW", "Rank SAW", "Skor TOPSIS", "Rank TOPSIS", "Selisih Rank", "Status"]
    return out


def export_pdf(path, res):
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch
    cmap = LinearSegmentedColormap.from_list("bv", [PRI, SKY])
    st, m, df = res["st"], res["metrics"], res["df"]
    out = result_frames(res).copy()
    for c in ("Skor SAW", "Skor TOPSIS"):
        out[c] = out[c].map(lambda v: f"{v:.4f}")
    rec = out[out["Status"] == "Direkomendasikan"]
    figs = []

    def newpage(title, sub):
        fig = Figure(figsize=(11.69, 8.27))
        ax = fig.add_axes([0, .88, 1, .12])
        ax.imshow(np.linspace(0, 1, 256)[None, :], aspect="auto", cmap=cmap)
        ax.axis("off")
        fig.text(.05, .945, title, color="white", fontsize=17, fontweight="bold", va="center")
        fig.text(.05, .903, sub, color="#E8EEFF", fontsize=9, va="center")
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
        tb = ax.table(cellText=d.values.tolist(), colLabels=list(d.columns), loc="upper center",
                      cellLoc="center", bbox=[0, 1 - hh, 1, hh])
        tb.auto_set_font_size(False)
        tb.set_fontsize(8)
        for (r, c), cell in tb.get_celld().items():
            cell.set_edgecolor("#E6E3F8")
            if r == 0:
                cell.set_facecolor(PRI)
                cell.get_text().set_color("white")
                cell.get_text().set_fontweight("bold")
            elif d.iloc[r - 1]["Status"] == "Direkomendasikan":
                cell.set_facecolor("#E8EEFF")
            elif r % 2 == 0:
                cell.set_facecolor("#F7F8FF")

    sub = f"{st['instansi']}  |  {dt.datetime.now():%d-%m-%Y %H:%M}  |  Metode utama: {st['metode']}"
    fig = newpage("LAPORAN SPK PENERIMA BANTUAN SOSIAL", sub)
    boxes = [(str(len(df)), "Total Alternatif"), (str(len(rec)), "Direkomendasikan"),
             (str(st["kuota"]), "Kuota Penerima"), (f"{m['spearman']:.3f}", "Korelasi Spearman")]
    for i, (v, l) in enumerate(boxes):
        x = .05 + i * .235
        fig.add_artist(FancyBboxPatch((x, .70), .21, .13, boxstyle="round,pad=0.004,rounding_size=0.015",
                                      transform=fig.transFigure, fc="#E8EEFF", ec="#D5DEFF"))
        fig.text(x + .105, .775, v, fontsize=22, fontweight="bold", color=PRI, ha="center", va="center")
        fig.text(x + .105, .725, l, fontsize=9, color=MUTED, ha="center", va="center")
    fig.text(.05, .665, "Daftar Penerima Direkomendasikan", fontsize=12, fontweight="bold", color=TEXT)
    table(fig, rec.iloc[:15], .65, .58, 15)
    rest = rec.iloc[15:]
    for i in range(0, len(rest), 24):
        f2 = newpage("Daftar Penerima (lanjutan)", sub)
        table(f2, rest.iloc[i:i + 24], .85, .78, 24)
    for i in range(0, len(out), 24):
        f2 = newpage("Peringkat Lengkap SAW & TOPSIS", sub)
        table(f2, out.iloc[i:i + 24], .85, .78, 24)
    f3 = newpage("Visualisasi Hasil", "Perbandingan SAW vs TOPSIS dan proporsi penerima")
    a1 = f3.add_axes([.07, .14, .52, .64])
    bar_compare(a1, res["ranked"], 10, "Skor Top 10 - SAW vs TOPSIS")
    a2 = f3.add_axes([.68, .52, .27, .27])
    a2.scatter(df["Rank SAW"], df["Rank TOPSIS"], color=PRI, s=14)
    a2.plot([1, len(df)], [1, len(df)], "--", color=SKY, lw=1)
    a2.set_title("Peringkat SAW vs TOPSIS", fontsize=9, loc="left")
    a2.tick_params(labelsize=7)
    a3 = f3.add_axes([.70, .10, .23, .30])
    a3.pie([len(rec), max(0, len(df) - len(rec))], colors=[PRI, "#E6E3F8"], startangle=90, counterclock=False,
           wedgeprops=dict(width=.38, edgecolor="white"))
    a3.text(0, 0, f"{len(rec)}/{len(df)}", ha="center", va="center", fontsize=13, fontweight="bold")
    a3.set_title("Proporsi Penerima", fontsize=9, loc="left")
    with PdfPages(path) as pdf:
        for i, f in enumerate(figs):
            f.text(.5, .02, f"{APP_NAME}  •  Halaman {i + 1}/{len(figs)}", ha="center", fontsize=8, color=MUTED)
            pdf.savefig(f)


def export_excel(path, res, db):
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    st, m = res["st"], res["metrics"]
    out = result_frames(res)
    hdr, recf, zeb = (PatternFill("solid", fgColor=c) for c in ("2755FD", "E8EEFF", "F7F8FF"))
    thin = Side(style="thin", color="E6E3F8")
    bd = Border(top=thin, bottom=thin, left=thin, right=thin)

    def style(ws, df, status_col=None):
        for c in ws[1]:
            c.fill, c.font = hdr, Font(bold=True, color="FFFFFF")
            c.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 24
        for r in range(2, ws.max_row + 1):
            is_rec = status_col and ws.cell(row=r, column=status_col).value == "Direkomendasikan"
            for c in ws[r]:
                c.border = bd
                c.fill = recf if is_rec else (zeb if r % 2 == 0 else PatternFill())
                if isinstance(c.value, float):
                    c.number_format = "0.0000"
        for i, col in enumerate(df.columns, 1):
            w = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)]) + 3
            ws.column_dimensions[get_column_letter(i)].width = min(w, 38)
        ws.freeze_panes = "A2"

    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        out.to_excel(xw, sheet_name="Peringkat", index=False)
        style(xw.sheets["Peringkat"], out, status_col=9)
        for name, d in res["steps"].items():
            sn = name.replace(":", "").replace("(", "").replace(")", "")[:31]
            d.to_excel(xw, sheet_name=sn, index=False)
            style(xw.sheets[sn], d)
        kr = pd.DataFrame(db.criteria()).drop(columns=["urut"])
        kr.to_excel(xw, sheet_name="Kriteria", index=False)
        style(xw.sheets["Kriteria"], kr)
        al = pd.DataFrame(db.alts()).drop(columns=["id"])
        al.to_excel(xw, sheet_name="Alternatif", index=False)
        style(xw.sheets["Alternatif"], al)
        ws = xw.book.create_sheet("Ringkasan", 0)
        ws.sheet_view.showGridLines = False
        ws.merge_cells("A1:D1")
        ws["A1"] = "LAPORAN SPK PENERIMA BANTUAN SOSIAL"
        ws["A1"].font, ws["A1"].fill = Font(bold=True, size=16, color="FFFFFF"), hdr
        ws["A1"].alignment = Alignment(vertical="center", indent=1)
        ws.row_dimensions[1].height = 36
        ws.merge_cells("A2:D2")
        ws["A2"] = f"{st['instansi']}  |  {dt.datetime.now():%d-%m-%Y %H:%M}"
        ws["A2"].font = Font(color="6B6F8D", italic=True)
        nrec = int((res["df"]["Status"] == "Direkomendasikan").sum())
        info = [("Metode Utama", st["metode"]), ("Kuota Penerima", st["kuota"]), ("Ambang Kelayakan", st["ambang"]),
                ("Total Alternatif", len(res["df"])), ("Direkomendasikan", nrec),
                ("Korelasi Spearman", round(m["spearman"], 4)), ("Kendall Tau", round(float(m["kendall"]), 4)),
                ("Konsistensi Top-Kuota", f"{m['overlap'] * 100:.0f}%"), ("Rata-rata |Selisih Rank|", round(m["mad"], 2))]
        for i, (k, v) in enumerate(info, 4):
            ws.cell(row=i, column=1, value=k).font = Font(bold=True, color="1A1A2E")
            c = ws.cell(row=i, column=2, value=v)
            c.alignment = Alignment(horizontal="left")
            for col in (1, 2):
                ws.cell(row=i, column=col).border = bd
                ws.cell(row=i, column=col).fill = recf if i % 2 == 0 else zeb
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 30, 26


class LaporanPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=3, uniform="l")
        s.grid_columnconfigure(1, weight=2, uniform="l")
        s.grid_rowconfigure(1, weight=1)
        s.res = res = s.app.try_run(silent=True)
        if not res:
            e = card(s)
            e.grid(row=0, column=0, columnspan=2, rowspan=2, sticky="nsew")
            ctk.CTkLabel(e, text="Belum ada hasil untuk dilaporkan", font=F(18, True), text_color=TEXT).pack(pady=(90, 6))
            ctk.CTkLabel(e, text=s.app.last_err or "Tambahkan data alternatif terlebih dahulu.", font=F(12),
                         text_color=MUTED).pack()
            return
        df, m, st = res["df"], res["metrics"], res["st"]
        nrec = int((df["Status"] == "Direkomendasikan").sum())
        row = ctk.CTkFrame(s, fg_color="transparent")
        row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        row.grid_columnconfigure(tuple(range(4)), weight=1, uniform="c")
        row.grid_rowconfigure(0, minsize=96)
        items = [("Total Alternatif", str(len(df)), "data dihitung", "👥", PRI, "#E8EEFF"),
                 ("Direkomendasikan", str(nrec), f"dari kuota {st['kuota']}", "✅", "#4B4CF5", "#E9EAFF"),
                 ("Metode Utama", st["metode"], f"ambang {st['ambang']:g}", "🧮", "#6B3FF2", "#EFE8FF"),
                 ("Konsistensi", f"{m['spearman']:.3f}", "korelasi Spearman", "📈", SKY, "#F3E6FF")]
        for i, (t, v, sub, ic, col, tint) in enumerate(items):
            c = card(row, width=10, height=96)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            c.pack_propagate(False)
            ctk.CTkLabel(c, text=ic, width=44, height=44, corner_radius=12, fg_color=tint, text_color=col,
                         font=F(19)).pack(side="left", padx=(14, 10), pady=14)
            b = ctk.CTkFrame(c, fg_color="transparent")
            b.pack(side="left", fill="both", expand=True, pady=10)
            ctk.CTkLabel(b, text=t, font=F(11), text_color=MUTED).pack(anchor="w")
            ctk.CTkLabel(b, text=v, font=F(21, True), text_color=TEXT).pack(anchor="w")
            ctk.CTkLabel(b, text=sub, font=F(10), text_color=col).pack(anchor="w")
            GStrip(c, h=4).place(x=12, y=1, relwidth=1, width=-24)
        lf = ctk.CTkFrame(s, fg_color="transparent")
        lf.grid(row=1, column=0, sticky="nsew", padx=(0, 6))
        lf.grid_columnconfigure(0, weight=1)
        lf.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(lf, text="Hasil Peringkat Akhir", font=F(13, True), text_color=TEXT).grid(row=0, column=0, sticky="w", pady=(0, 6))
        t = Table(lf)
        t.grid(row=1, column=0, sticky="nsew")
        rk = res["ranked"]
        t.load(["No", "Kode", "Nama", "SAW", "TOPSIS", "Status"],
               [[r["Rank Final"], r["Kode"], r["Nama"], f"{r['SAW']:.4f}", f"{r['TOPSIS']:.4f}", r["Status"]]
                for _, r in rk.iterrows()], {"No": 50, "Nama": 170, "Status": 140},
               ["top" if r["Status"] == "Direkomendasikan" else None for _, r in rk.iterrows()])
        rf = ctk.CTkFrame(s, fg_color="transparent")
        rf.grid(row=1, column=1, sticky="nsew", padx=(6, 0))
        rf.grid_columnconfigure(0, weight=1)
        rf.grid_rowconfigure(1, weight=1)
        ch = Chart(rf, 4, 2, fixed=190)
        ch.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        def dn(ax):
            ax.grid(False)
            ax.pie([nrec, max(0, len(df) - nrec)], colors=[PRI, "#E6E3F8"], startangle=90, counterclock=False,
                   wedgeprops=dict(width=.38, edgecolor="white"))
            ax.text(0, 0, f"{nrec}/{len(df)}", ha="center", va="center", fontsize=13, fontweight="bold", color=TEXT)
            ax.set_title("Proporsi Penerima", fontsize=10, color=TEXT, loc="left", fontweight="bold")
        ch.draw(dn)
        ex = card(rf)
        ex.grid(row=1, column=0, sticky="nsew")
        ex.grid_columnconfigure(0, weight=1)
        ex.grid_rowconfigure(1, weight=1)
        ctk.CTkLabel(ex, text="Ekspor Laporan", font=F(13, True), text_color=TEXT).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 2))
        sf = ctk.CTkScrollableFrame(ex, fg_color="transparent", corner_radius=0, height=120,
                                    scrollbar_button_color="#D5DEFF", scrollbar_button_hover_color="#B9C6FF")
        sf.grid(row=1, column=0, sticky="nsew", padx=(6, 2), pady=(0, 8))
        for ic, ti, de, cmd, kind in [("📗", "Excel Lengkap", "Ringkasan, peringkat, langkah SAW & TOPSIS", s.xls, "primary"),
                                      ("📕", "PDF Laporan", "Siap cetak, lengkap dengan grafik", s.pdf, "primary"),
                                      ("📄", "CSV Peringkat", "Data ringkas untuk olah lanjut", s.csv, "sky"),
                                      ("📝", "Ringkasan Teks", "Untuk dokumen & presentasi", s.txt, "sky")]:
            r = ctk.CTkFrame(sf, fg_color="#F7F8FF", corner_radius=10)
            r.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(r, text=ic, width=38, height=38, corner_radius=10, fg_color="#E8EEFF", font=F(16)).pack(side="left", padx=8, pady=8)
            btn(r, "Unduh", cmd, kind, h=30).pack(side="right", padx=10)
            tb = ctk.CTkFrame(r, fg_color="transparent")
            tb.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(tb, text=ti, font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(tb, text=de, font=F(10), text_color=MUTED, wraplength=190, justify="left", anchor="w").pack(anchor="w")

    def need(s):
        if not s.res:
            messagebox.showwarning("Laporan", s.app.last_err or "Belum ada hasil.")
        return s.res

    def path(s, ext, name):
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=name)

    def xls(s):
        if s.need() and (p := s.path(".xlsx", "laporan_spk_bansos")):
            try:
                export_excel(p, s.res, s.db)
                messagebox.showinfo("Export", "Laporan Excel tersimpan.")
            except Exception as e:
                messagebox.showerror("Excel", str(e))

    def csv(s):
        if s.need() and (p := s.path(".csv", "ranking_spk_bansos")):
            result_frames(s.res).to_csv(p, index=False, encoding="utf-8-sig")
            messagebox.showinfo("Export", "CSV tersimpan.")

    def pdf(s):
        if s.need() and (p := s.path(".pdf", "laporan_spk_bansos")):
            try:
                export_pdf(p, s.res)
                messagebox.showinfo("Export", "PDF tersimpan.")
            except Exception as e:
                messagebox.showerror("PDF", str(e))

    def txt(s):
        if s.need() and (p := s.path(".txt", "ringkasan_spk_bansos")):
            with open(p, "w", encoding="utf-8") as f:
                f.write(report_text(s.res))
            messagebox.showinfo("Export", "Ringkasan tersimpan.")


# ------------------------------------------------------------------ PENGATURAN
class SettingPage(Page):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1)
        st = s.db.settings()
        a = card(s)
        a.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ctk.CTkLabel(a, text="Parameter Seleksi", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 6))
        s.v = {k: tk.StringVar(value=str(st[k])) for k in st}
        for lbl, k in [("Nama Instansi", "instansi"), ("Kuota Penerima Bantuan", "kuota"),
                       ("Ambang Batas Kelayakan (0 - 1, 0 = nonaktif)", "ambang")]:
            ctk.CTkLabel(a, text=lbl, text_color=MUTED, font=F(11)).pack(anchor="w", padx=18)
            ctk.CTkEntry(a, textvariable=s.v[k]).pack(fill="x", padx=18, pady=(0, 8))
        ctk.CTkLabel(a, text="Metode Penentu Rekomendasi", text_color=MUTED, font=F(11)).pack(anchor="w", padx=18)
        ctk.CTkSegmentedButton(a, values=["SAW", "TOPSIS"], variable=s.v["metode"], selected_color=PRI,
                               selected_hover_color=PRI_D).pack(fill="x", padx=18, pady=(0, 12))
        btn(a, "💾 Simpan Pengaturan", s.save).pack(padx=18, pady=(0, 16), anchor="w")
        b = card(s)
        b.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ctk.CTkLabel(b, text="Backup, Restore & Reset", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 6))
        for t, c, k in [("💾 Backup Database (.db)", s.bk_db, "sky"), ("🧾 Backup JSON", s.bk_json, "sky"),
                        ("♻ Restore dari JSON", s.rs_json, "ghost"), ("🧹 Hapus Seluruh Data Alternatif", s.reset_alt, "danger"),
                        ("⚠ Reset Total (Kriteria, Pengaturan, Data)", s.reset_all, "danger")]:
            btn(b, t, c, k).pack(fill="x", padx=18, pady=4)
        p = card(s)
        p.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        ctk.CTkLabel(p, text="Ganti Password", font=F(14, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        s.pw = tk.StringVar()
        r = ctk.CTkFrame(p, fg_color="transparent")
        r.pack(fill="x", padx=18, pady=(0, 14))
        ctk.CTkEntry(r, textvariable=s.pw, show="•", placeholder_text="Password baru (min. 6 karakter)", width=300).pack(side="left")
        btn(r, "Perbarui", s.chpw, "ghost").pack(side="left", padx=8)

    def save(s):
        try:
            k = int(s.v["kuota"].get())
            a = float(s.v["ambang"].get().replace(",", "."))
            assert k >= 1 and 0 <= a <= 1
        except Exception:
            return messagebox.showerror("Validasi", "Kuota harus bilangan >= 1 dan ambang antara 0 sampai 1.")
        for key, val in [("kuota", k), ("ambang", a), ("metode", s.v["metode"].get()),
                         ("instansi", s.v["instansi"].get().strip() or "")]:
            s.db.set(key, val)
        messagebox.showinfo("Pengaturan", "Pengaturan tersimpan.")

    def bk_db(s):
        p = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"backup_spk_{dt.date.today()}")
        if p:
            dst = sqlite3.connect(p)
            s.db.c.backup(dst)
            dst.close()
            messagebox.showinfo("Backup", "Database dicadangkan.")

    def bk_json(s):
        p = filedialog.asksaveasfilename(defaultextension=".json", initialfile=f"backup_spk_{dt.date.today()}")
        if p:
            s.db.export_json(p)
            messagebox.showinfo("Backup", "Backup JSON tersimpan.")

    def rs_json(s):
        p = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if p and messagebox.askyesno("Restore", "Data saat ini akan diganti. Lanjutkan?"):
            try:
                s.db.import_json(p)
                messagebox.showinfo("Restore", "Data berhasil dipulihkan.")
                s.app.show("setting")
            except Exception as e:
                messagebox.showerror("Restore", f"File tidak valid: {e}")

    def reset_alt(s):
        if messagebox.askyesno("Reset", "Hapus semua data alternatif?"):
            s.db.q("DELETE FROM alternatif")

    def reset_all(s):
        if messagebox.askyesno("Reset Total", "Kembalikan kriteria, pengaturan, dan hapus semua data?"):
            s.db.q("DELETE FROM alternatif")
            s.db.q("DELETE FROM settings")
            for k, v in DB.DEF_SET.items():
                s.db.set(k, v)
            s.db.reset_criteria()
            s.app.show("setting")

    def chpw(s):
        if len(s.pw.get()) < 6:
            return messagebox.showerror("Validasi", "Password minimal 6 karakter.")
        s.db.change_pw(s.app.user["username"], s.pw.get())
        s.pw.set("")
        messagebox.showinfo("Password", "Password diperbarui.")


# ------------------------------------------------------------------ APP
class App(ctk.CTk):
    NAV = [("dash", "🏠  Dashboard", Dashboard, "Dashboard"), ("krit", "⚖  Kriteria", KriteriaPage, "Manajemen Kriteria"),
           ("alt", "👥  Data Alternatif", AlternatifPage, "Data Alternatif (Calon Penerima)"),
           ("hitung", "🧮  Perhitungan", HitungPage, "Proses Perhitungan SAW & TOPSIS"),
           ("banding", "📊  Perbandingan", BandingPage, "Perbandingan Hasil SAW vs TOPSIS"),
           ("lap", "🖨  Laporan", LaporanPage, "Laporan & Ekspor Hasil"),
           ("setting", "⚙  Pengaturan", SettingPage, "Pengaturan Aplikasi")]

    def __init__(s):
        super().__init__()
        s.title(f"{APP_NAME} - Sistem Pendukung Keputusan Bantuan Sosial")
        s.geometry("1200x720")
        s.minsize(980, 620)
        s.attributes("-alpha", 0.0)
        s.after(80, s._maximize)
        s.after(160, s._fade)
        s.after(350, s._set_icon)
        s.configure(fg_color=BG)
        s.db, s.user, s.last_err, s.pending_dummy, s.fails = DB(), None, "", False, 0
        style_tree()
        s.show_login()

    def build_quota(s, parent):
        fr = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=16, border_width=1, border_color=BORDER)
        fr.pack(side="left")
        ctk.CTkLabel(fr, text="🎯 Kuota Penerima", font=F(11, True), text_color=MUTED).pack(side="left", padx=(12, 4), pady=4)
        s.qv = tk.StringVar(value=str(s.db.settings()["kuota"]))

        def apply(d=0):
            try:
                v = int(s.qv.get()) + d
            except ValueError:
                v = s.db.settings()["kuota"]
            v = max(1, min(9999, v))
            s.qv.set(str(v))
            if v != s.db.settings()["kuota"]:
                s.db.set("kuota", v)
                s.show(s.cur)

        def mk(t, d):
            return ctk.CTkButton(fr, text=t, width=26, height=26, corner_radius=13, fg_color="#EEF0FF",
                                 hover_color="#D5DEFF", text_color=PRI_D, font=F(14, True), command=lambda: apply(d))
        mk("−", -1).pack(side="left", padx=2)
        e = ctk.CTkEntry(fr, textvariable=s.qv, width=50, height=26, justify="center", border_width=0,
                         fg_color="transparent", font=F(12, True), text_color=TEXT)
        e.pack(side="left")
        e.bind("<Return>", lambda _: apply(0))
        e.bind("<FocusOut>", lambda _: apply(0))
        mk("+", 1).pack(side="left", padx=(2, 8))

    def logout(s):
        if messagebox.askyesno("Logout", "Yakin ingin keluar dari aplikasi?"):
            s.show_login()

    def _fade(s, a=0.0):
        a = min(1.0, a + .12)
        try:
            s.attributes("-alpha", a)
        except Exception:
            return
        if a < 1.0:
            s.after(22, lambda: s._fade(a))

    def _rise(s, w, r):
        if not w.winfo_exists():
            return
        r = .5 if r - .5 < .003 else r
        w.place_configure(rely=r)
        if r > .5:
            s.after(16, lambda: s._rise(w, .5 + (r - .5) * .8))

    def _slide(s, w, y):
        if not w.winfo_exists():
            return
        y = 0 if y < 1 else y
        w.place_configure(y=int(y))
        if y:
            s.after(14, lambda: s._slide(w, y * .7))

    def count_up(s, lbl, target, fmt="{:.0f}", steps=18):
        def tick(i=0):
            if not lbl.winfo_exists():
                return
            lbl.configure(text=fmt.format(target * (1 - (1 - i / steps) ** 3)))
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

    def try_run(s, silent=False):
        try:
            s.last_err = ""
            return run_spk(s.db)
        except ValueError as e:
            s.last_err = str(e)
            if not silent:
                messagebox.showwarning("Perhitungan", str(e))
        except Exception as e:
            s.last_err = f"Kesalahan perhitungan: {e}"
            if not silent:
                messagebox.showerror("Perhitungan", s.last_err)
        return None

    # ---- login
    def show_login(s):
        s.clear()
        s.user = None
        s.grid_columnconfigure(1, weight=0)
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(0, weight=1)
        cv = tk.Canvas(s, highlightthickness=0, bd=0, bg="#0B1030")
        cv.grid(row=0, column=0, sticky="nsew")
        sc = scale_of(s)
        CW, CH = int(400 * sc), int(460 * sc)
        FW, FH = int(350 * sc), int(60 * sc)
        s._fcard = ImageTk.PhotoImage(make_neon_card(CW, CH, sc))
        s._lgp = ImageTk.PhotoImage(make_logo(int(170 * sc)))
        s._feat = ImageTk.PhotoImage(make_feat_card(FW, FH, sc))
        s._fbg = None
        bg_id = cv.create_image(0, 0, anchor="nw")
        # ---- sisi kiri: identitas aplikasi
        logo_id = cv.create_image(0, 0, image=s._lgp)
        app_id = cv.create_text(0, 0, text=APP_NAME, fill="white", font=("Segoe UI", 30, "bold"))
        desc_id = cv.create_text(0, 0, fill="#AAB3F0", font=("Segoe UI", 12), justify="center",
                                 text="Sistem Pendukung Keputusan\nPenentuan Penerima Manfaat Bantuan Sosial")
        feats, s._ficons = [], []
        for ic, ti, de, c1, c2 in [("🧮", "Perhitungan Otomatis", "SAW & TOPSIS dalam satu klik", (34, 211, 238), (37, 99, 235)),
                                   ("📊", "Perbandingan Metode", "Spearman, Kendall & konsistensi Top-N", (167, 139, 250), (236, 72, 153)),
                                   ("🖨", "Laporan Siap Cetak", "Ekspor Excel, PDF, CSV & ringkasan teks", (251, 191, 36), (244, 63, 94))]:
            dsc = ImageTk.PhotoImage(make_icon_disc(int(38 * sc), c1, c2))
            s._ficons.append(dsc)
            feats.append((cv.create_image(0, 0, image=s._feat), cv.create_image(0, 0, image=dsc),
                          cv.create_text(0, 0, text=ic, font=("Segoe UI Emoji", 12), fill="white"),
                          cv.create_text(0, 0, text=ti, anchor="w", fill="white", font=("Segoe UI", 11, "bold")),
                          cv.create_text(0, 0, text=de, anchor="w", fill="#AAB3F0", font=("Segoe UI", 9))))
        foot_id = cv.create_text(0, 0, text=f"© {dt.date.today().year} {APP_NAME}  •  STIKOM Tunas Bangsa",
                                 fill="#7F89C9", font=("Segoe UI", 9))
        # ---- sisi kanan: kartu form
        card_id = cv.create_image(0, 0, image=s._fcard)
        title_id = cv.create_text(0, 0, text="Selamat Datang", fill="white", font=("Segoe UI", 20, "bold"))
        sub_id = cv.create_text(0, 0, text="Masuk untuk melanjutkan", fill="#E0E7FF", font=("Segoe UI", 11))
        msg_id = cv.create_text(0, 0, text="", fill="#FFE4EC", font=("Segoe UI", 10, "bold"))
        demo_id = cv.create_text(0, 0, text="Demo: admin / admin123", fill="#E0E7FF", font=("Segoe UI", 9))
        EW, EH, BW, BH = int(300 * sc), int(42 * sc), int(300 * sc), int(46 * sc)
        fld_n = _rimg(EW, EH, int(12 * sc), fill=(16, 22, 63, 255))
        fld_f = _rimg(EW, EH, int(12 * sc), fill=(27, 35, 98, 255))
        s._btn_n = ImageTk.PhotoImage(make_grad_btn(BW, BH, int(14 * sc), (56, 189, 248), (99, 102, 241)))
        s._btn_h = ImageTk.PhotoImage(make_grad_btn(BW, BH, int(14 * sc), (56, 189, 248), (99, 102, 241), .22))
        fld_ids = [cv.create_image(0, 0, image=fld_n) for _ in range(2)]
        ico_ids = [cv.create_text(0, 0, text=t_, font=("Segoe UI Emoji", 11), fill="white") for t_ in ("👤", "🔒")]
        eye_id = cv.create_text(0, 0, text="👁", font=("Segoe UI Emoji", 11), fill="#8F96D6")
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
                    e.configure(fg="#8F96D6", show="")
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
            e.configure(fg="#8F96D6")
            e.bind("<FocusIn>", clear_ph)
            e.bind("<FocusOut>", show_ph)
            return e
        ue, pe = mk_entry(u, "Username", False, 0), mk_entry(p, "Password", True, 1)
        wins = [cv.create_window(0, 0, window=ue, width=EW - int(84 * sc), height=int(24 * sc)),
                cv.create_window(0, 0, window=pe, width=EW - int(84 * sc), height=int(24 * sc))]

        def toggle_eye(_=None):
            pe._vis = not pe._vis
            cv.itemconfigure(eye_id, fill="#5EEAD4" if pe._vis else "#8F96D6")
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

        def float_logo(t=0.0):
            if not cv.winfo_exists():
                return
            cv.coords(logo_id, pos["cx"], pos["ly"] + 8 * math.sin(t))
            cv.after(33, lambda: float_logo(t + .12))
        float_logo()

    # ---- main
    def show_main(s):
        s.clear()
        s.grid_columnconfigure(0, weight=0)
        s.grid_columnconfigure(1, weight=1)
        s.grid_rowconfigure(0, weight=1)
        sb = ctk.CTkFrame(s, fg_color=SIDE, width=240, corner_radius=0)
        sb.grid(row=0, column=0, sticky="ns")
        sb.pack_propagate(False)
        s.logo_img = ctk.CTkImage(make_logo(160), size=(44, 44))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=18, pady=(26, 24))
        ctk.CTkLabel(hd, image=s.logo_img, text="").pack(side="left")
        tb = ctk.CTkFrame(hd, fg_color="transparent")
        tb.pack(side="left", padx=10)
        ctk.CTkLabel(tb, text=APP_NAME, font=F(17, True), text_color="white").pack(anchor="w")
        ctk.CTkLabel(tb, text="Bantuan Sosial DSS", font=F(10), text_color="#9AA3E0").pack(anchor="w")
        ctk.CTkLabel(sb, text="MENU", font=F(10, True), text_color="#64748B").pack(anchor="w", padx=22, pady=(0, 6))
        s.navb, s.cur = {}, "dash"
        for key, label, _, _ in s.NAV:
            b = GBtn(sb, label, lambda k=key: s.show(k), w=212, h=40, size=13, kind="nav", anchor="w", bg=SIDE)
            b.pack(padx=14, pady=2)
            s.navb[key] = b
        ctk.CTkFrame(sb, height=1, fg_color="#313C94").pack(fill="x", padx=20, pady=8)
        GBtn(sb, "⏻  Logout", s.logout, w=212, h=40, size=13, kind="logout", anchor="w", bg=SIDE).pack(padx=14, pady=2)
        ctk.CTkFrame(sb, fg_color="transparent").pack(expand=True)
        chip = ctk.CTkFrame(sb, fg_color="#262F75", corner_radius=12)
        chip.pack(fill="x", padx=14, pady=(0, 16))
        ctk.CTkLabel(chip, text=f"👤  {s.user['nama']}", font=F(12, True), text_color="white").pack(anchor="w", padx=14, pady=(10, 0))
        ctk.CTkLabel(chip, text="Petugas Verifikasi", font=F(10), text_color="#9AA3E0").pack(anchor="w", padx=14, pady=(0, 10))
        main = ctk.CTkFrame(s, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=18, pady=14)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        s.head = ctk.CTkLabel(main, text="", font=F(22, True), text_color=TEXT)
        s.head.grid(row=0, column=0, sticky="w", pady=(0, 10))
        hr = ctk.CTkFrame(main, fg_color="transparent")
        hr.grid(row=0, column=0, sticky="e", pady=(0, 10))
        s.build_quota(hr)
        GBtn(hr, f"SPK • SAW & TOPSIS   |   {dt.datetime.now():%d-%m-%Y}", static=True, pill=True, h=30,
             size=10, bg=BG).pack(side="left", padx=(10, 0))
        s.body = ctk.CTkFrame(main, fg_color=BG)
        s.body.grid(row=1, column=0, sticky="nsew")
        s.body.grid_columnconfigure(0, weight=1)
        s.body.grid_rowconfigure(0, weight=1)
        s.show("dash")

    def show(s, key, dummy=False):
        s.pending_dummy, s.cur = dummy, key
        for w in s.body.winfo_children():
            w.destroy()
        for k, b in s.navb.items():
            b.set_active(k == key)
        _, _, cls, title = [n for n in s.NAV if n[0] == key][0]
        s.head.configure(text=title)
        pg = cls(s, s.body)
        pg.place(x=0, y=18, relwidth=1, relheight=1)
        s._slide(pg, 18)


if __name__ == "__main__":
    App().mainloop()
