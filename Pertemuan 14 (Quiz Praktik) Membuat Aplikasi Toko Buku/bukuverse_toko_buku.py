#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os, sys, json, math, sqlite3, hashlib, secrets, random, shutil, subprocess, datetime as dt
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
    from PIL import Image, ImageDraw, ImageTk, ImageFilter, ImageChops, ImageFont
except ImportError as e:
    print("Pustaka belum lengkap:", e)
    print("Jalankan: pip install customtkinter pandas numpy matplotlib openpyxl pillow")
    sys.exit(1)

APP_NAME = "Bukuverse"
APP_SUB = "Semesta Buku Online"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "pustakaloka.db")
COVER_DIR = os.path.join(BASE_DIR, "pustakaloka_cover")

# ------------------------------------------------------------------ PALET "LITERASI"
# Indigo -> violet (gradasi utama), aksen amber & coral, sidebar deep indigo
BG, CARD, BORDER = "#F4F6FD", "#FFFFFF", "#DDE3F5"
PRI, PRI_D, PRI_L = "#3B50E0", "#2434A8", "#E8ECFF"
ACC, GREEN, CORAL, AMBER, ROSE = "#7C3AED", "#10B981", "#FF5A5F", "#F59E0B", "#E5487A"
TEXT, MUTED, SIDE = "#14183A", "#6B7399", "#0F1648"
NAV_TXT, NAV_HOVER = "#C7D0FF", "#1B2570"
A_RGB, B_RGB = (47, 84, 235), (124, 58, 237)                   # biru royal -> violet
NUMRE = re.compile(r"^(Rp\s)?[\s\d\.,\-\+%]*$")

ctk.set_appearance_mode("light")
try:
    _T = ctk.ThemeManager.theme
    _T["CTkEntry"]["border_color"] = ["#B9C2F0", "#B9C2F0"]
    _T["CTkEntry"]["fg_color"] = ["#FFFFFF", "#FFFFFF"]
    _T["CTkSwitch"]["fg_color"] = ["#A8A3CC", "#A8A3CC"]
except Exception:
    pass


def lerp_hex(t, a=A_RGB, b=B_RGB):
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _grad(w, h, c1, c2, dx=1.0, dy=1.0):
    t = (np.add.outer(np.arange(h) * dy, np.arange(w) * dx) / max(1, (h - 1) * dy + (w - 1) * dx))[..., None]
    return Image.fromarray((np.array(c1) * (1 - t) + np.array(c2) * t).astype(np.uint8)).convert("RGBA")



RAINBOW = [(79, 70, 229), (168, 85, 247), (236, 72, 153), (251, 146, 60), (250, 204, 21)]


def _mgrad(w, h, stops):
    """Gradasi horizontal banyak warna."""
    w, h = max(1, int(w)), max(1, int(h))
    st = np.array(stops, dtype=float)
    n = len(st) - 1
    pos = np.linspace(0, 1, w) * n
    i = np.minimum(pos.astype(int), n - 1)
    f = (pos - i)[:, None]
    row = st[i] * (1 - f) + st[i + 1] * f
    arr = np.repeat(row[None, :, :], h, axis=0).astype(np.uint8)
    return Image.fromarray(arr).convert("RGBA")



# ------------------------------------------------------------------ IKON STANDAR (garis sederhana, gaya Feather/Material)
def _hex_rgb(c):
    if c == "white":
        return (255, 255, 255)
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def icon_pil(name, px, color="#FFFFFF"):
    SS = 4
    S = max(8, int(px)) * SS
    k = S / 24.0
    col = _hex_rgb(color) + (255,)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(2, int(round(2.0 * k)))

    def line(*pts, close=False):
        p = [(x * k, y * k) for x, y in pts]
        if close:
            p.append(p[0])
        d.line(p, fill=col, width=lw, joint="curve")
        r = lw / 2
        for x, y in p:
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)

    def circ(cx, cy, r, fill=False):
        bb = [(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k]
        d.ellipse(bb, fill=col) if fill else d.ellipse(bb, outline=col, width=lw)

    def ell(x0, y0, x1, y1):
        d.ellipse([x0 * k, y0 * k, x1 * k, y1 * k], outline=col, width=lw)

    def rr(x0, y0, x1, y1, r=2.0, fill=False):
        kw = dict(fill=col) if fill else dict(outline=col, width=lw)
        d.rounded_rectangle([x0 * k, y0 * k, x1 * k, y1 * k], radius=r * k, **kw)

    def arc(x0, y0, x1, y1, a0, a1):
        d.arc([x0 * k, y0 * k, x1 * k, y1 * k], a0, a1, fill=col, width=lw)

    def rays(cx, cy, r0, r1, n):
        for i in range(n):
            a = math.pi * 2 * i / n
            line((cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a)))

    n = name
    if n == "home":
        line((3, 11), (12, 3.5), (21, 11)); line((5.5, 9.5), (5.5, 20.5), (18.5, 20.5), (18.5, 9.5)); line((10, 20.5), (10, 14.5), (14, 14.5), (14, 20.5))
    elif n == "sparkle":
        line((12, 2.5), (14.4, 9.6), (21.5, 12), (14.4, 14.4), (12, 21.5), (9.6, 14.4), (2.5, 12), (9.6, 9.6), close=True)
    elif n == "box":
        line((3.5, 7.5), (12, 3), (20.5, 7.5), (20.5, 16.5), (12, 21), (3.5, 16.5), close=True); line((3.5, 7.5), (12, 12), (20.5, 7.5)); line((12, 12), (12, 21))
    elif n == "tag":
        line((3, 12.5), (12, 3.5), (20.5, 3.5), (20.5, 12), (11.5, 21), close=True); circ(16, 8, 1.6, True)
    elif n == "tablet":
        rr(6.5, 2.5, 17.5, 21.5, 2.5); line((10.5, 18.5), (13.5, 18.5))
    elif n == "users":
        circ(9, 8, 3.5); arc(3, 14.5, 15, 26.5, 180, 360); circ(17, 9, 2.8); arc(14.5, 14.5, 22.5, 24.5, 200, 340)
    elif n == "news":
        rr(3.5, 4, 20.5, 20, 2); line((7.5, 9), (16.5, 9)); line((7.5, 12.5), (16.5, 12.5)); line((7.5, 16), (12.5, 16))
    elif n == "grid":
        rr(3.5, 3.5, 10.5, 10.5, 1.5); rr(13.5, 3.5, 20.5, 10.5, 1.5); rr(3.5, 13.5, 10.5, 20.5, 1.5); rr(13.5, 13.5, 20.5, 20.5, 1.5)
    elif n == "books":
        rr(4, 4, 8.5, 20.5, 1); rr(10, 4, 14.5, 20.5, 1); line((16.5, 6.5), (20.5, 5.5), (22.5, 19), (18.5, 20), close=True)
    elif n == "book-open":
        line((2.5, 5.5), (9.5, 5.5), (12, 7.5), (12, 20), (9.5, 18), (2.5, 18), close=True)
        line((21.5, 5.5), (14.5, 5.5), (12, 7.5), (12, 20), (14.5, 18), (21.5, 18), close=True)
    elif n == "book":
        rr(5, 3, 19, 21, 2); line((9, 3), (9, 21)); line((12.5, 8), (16, 8))
    elif n == "folder":
        line((3, 6.5), (9, 6.5), (11.5, 9), (21, 9), (21, 19.5), (3, 19.5), close=True)
    elif n == "clipboard":
        rr(5, 4.5, 19, 21.5, 2); rr(9, 2.5, 15, 6.5, 1.5); line((8.5, 11), (15.5, 11)); line((8.5, 15), (13.5, 15))
    elif n == "mail":
        rr(3, 5, 21, 19, 2); line((3.5, 6.5), (12, 13), (20.5, 6.5))
    elif n == "chart":
        line((3.5, 3.5), (3.5, 20.5), (21, 20.5)); rr(7, 12, 10, 19, .5, True); rr(12, 8, 15, 19, .5, True); rr(17, 4.5, 20, 19, .5, True)
    elif n == "gear":
        circ(12, 12, 3); circ(12, 12, 7.2); rays(12, 12, 7.2, 10.3, 8)
    elif n == "store":
        line((3.5, 9.5), (5.5, 4), (18.5, 4), (20.5, 9.5), close=True); line((5, 9.5), (5, 20.5), (19, 20.5), (19, 9.5)); line((10, 20.5), (10, 14.5), (14, 14.5), (14, 20.5))
    elif n == "logout":
        line((10, 3.5), (4.5, 3.5), (4.5, 20.5), (10, 20.5)); line((9, 12), (20.5, 12)); line((16, 7.5), (20.5, 12), (16, 16.5))
    elif n == "globe":
        circ(12, 12, 9); ell(7.5, 3, 16.5, 21); line((3, 12), (21, 12))
    elif n == "pencil":
        line((4, 20), (4.8, 15), (15.5, 4.3), (19.7, 8.5), (9, 19.2), close=True); line((13.5, 6.3), (17.7, 10.5))
    elif n == "bag":
        rr(4.5, 8, 19.5, 21, 2.5); arc(8, 3, 16, 13, 180, 360)
    elif n == "blocks":
        rr(3.5, 13, 11, 20.5, 1.2); rr(13, 13, 20.5, 20.5, 1.2); rr(8.2, 3.5, 15.8, 11, 1.2)
    elif n == "laptop":
        rr(4, 5, 20, 16, 1.8); line((2, 19.5), (22, 19.5))
    elif n == "comic":
        line((4, 4.5), (20, 4.5), (20, 15.5), (12, 15.5), (7.5, 20), (7.5, 15.5), (4, 15.5), close=True)
    elif n == "trend":
        line((3, 17), (9, 11), (13, 15), (21, 6.5)); line((15.5, 6.5), (21, 6.5), (21, 12))
    elif n == "clock":
        circ(12, 12, 9); line((12, 7), (12, 12), (16, 14))
    elif n == "arrow-down":
        line((12, 4), (12, 20)); line((6, 14), (12, 20), (18, 14))
    elif n == "arrow-up":
        line((12, 20), (12, 4)); line((6, 10), (12, 4), (18, 10))
    elif n == "star":
        line(*[(12 + (9.8 if i % 2 == 0 else 4.3) * math.cos(math.radians(-90 + 36 * i)),
                12.6 + (9.8 if i % 2 == 0 else 4.3) * math.sin(math.radians(-90 + 36 * i))) for i in range(10)], close=True)
    elif n == "percent":
        circ(7, 7, 2.6); circ(17, 17, 2.6); line((19, 5), (5, 19))
    elif n == "sort":
        line((8, 4), (8, 20)); line((4, 8), (8, 4), (12, 8)); line((16, 20), (16, 4)); line((12, 16), (16, 20), (20, 16))
    elif n == "user":
        circ(12, 8, 4); arc(4.5, 14, 19.5, 30, 180, 360)
    elif n == "heart":
        pts = []
        for i in range(48):
            t = math.pi * 2 * i / 48
            pts.append((12 + .56 * 16 * math.sin(t) ** 3, 10.6 - .56 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
        line(*pts, close=True)
    elif n == "search":
        circ(10.5, 10.5, 6.5); line((15.5, 15.5), (21, 21))
    elif n == "cart":
        line((2.5, 3.5), (5, 3.5), (7.5, 15.5), (18.5, 15.5), (20.5, 7), (6, 7)); circ(9.5, 19.5, 1.5, True); circ(17, 19.5, 1.5, True)
    elif n == "menu":
        line((4, 6.5), (20, 6.5)); line((4, 12), (20, 12)); line((4, 17.5), (20, 17.5))
    elif n == "shield":
        line((12, 2.5), (20, 5.5), (20, 12), (12, 21.5), (4, 12), (4, 5.5), close=True)
    elif n == "landmark":
        line((3, 9), (12, 3.5), (21, 9), close=True); line((4.5, 20.5), (19.5, 20.5))
        for x in (6.5, 10.2, 13.8, 17.5):
            line((x, 12), (x, 18))
    elif n == "briefcase":
        rr(3, 7.5, 21, 20.5, 2); line((9, 7.5), (9, 4.5), (15, 4.5), (15, 7.5)); line((3, 13), (21, 13))
    elif n == "sun":
        circ(12, 12, 4); rays(12, 12, 7, 9.8, 8)
    elif n == "chevron-down":
        line((6, 9), (12, 15.5), (18, 9))
    elif n == "check":
        line((5, 12.5), (10, 17.5), (19, 7))
    elif n == "flask":
        line((9.5, 3), (14.5, 3)); line((10.5, 3), (10.5, 10), (4.5, 19.5), (19.5, 19.5), (13.5, 10), (13.5, 3))
    else:
        circ(12, 12, 8)
    return im.resize((max(8, int(px)), max(8, int(px))), Image.LANCZOS)


ICON_NAMES = {"home", "sparkle", "box", "tag", "tablet", "users", "news", "grid", "books", "book-open", "book", "folder", "clipboard", "mail",
              "chart", "gear", "store", "logout", "globe", "pencil", "bag", "blocks", "laptop", "comic", "trend", "clock", "arrow-down",
              "arrow-up", "star", "percent", "sort", "user", "heart", "search", "cart", "menu", "shield", "landmark", "briefcase", "sun", "flask", "chevron-down", "check"}
_ICN, _CICN = {}, {}


def icon_tk(name, px, color="#FFFFFF"):
    key = (name, int(px), color)
    if key not in _ICN:
        _ICN[key] = ImageTk.PhotoImage(icon_pil(name, px, color))
    return _ICN[key]


def ctk_icon(name, color="#FFFFFF", size=16):
    key = (name, size, color)
    if key not in _CICN:
        _CICN[key] = ctk.CTkImage(icon_pil(name, size * 3, color), size=(size, size))
    return _CICN[key]


CAT_ICON = {"Komik & Manga": "comic", "Fiksi Romantis": "heart", "Fiksi Fantasi": "sparkle", "Fiksi Sejarah": "landmark",
            "Fiksi Misteri & Detektif": "search", "Bisnis & Keuangan": "briefcase", "Teknologi & IT": "laptop",
            "Pengembangan Diri": "sun", "Anak & Edukasi": "blocks", "Sains & Pengetahuan": "flask",
            "Alat Tulis": "pencil", "Tas": "bag", "Mainan": "blocks", "E-Book": "tablet"}


def cat_icon(nama, ikon=None):
    return CAT_ICON.get(nama) or (ikon if ikon in ICON_NAMES else "book")


# ------------------------------------------------------------------ FORMAT & UTIL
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




def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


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




# ------------------------------------------------------------------ WIDGET DASAR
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
                 static=False, pill=False, bg=None, colors=None, icon=None):
        sc = scale_of(master)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(size * sc)), weight="bold")
        s.icon, s.isz, s.igap, s.ic = icon, int(size * 1.4 * sc), int(8 * sc), None
        s.tw = s.font.measure(text)
        pw = int(w * sc) if w else s.tw + int(36 * sc) + ((s.isz + s.igap) if icon else 0)
        ph = int(h * sc)
        super().__init__(master, width=pw, height=ph, bg=bg or bg_of(master), highlightthickness=0, bd=0,
                         cursor="" if static else "hand2")
        s.pw, s.ph, s.kind, s.cmd, s.active = pw, ph, kind, cmd, False
        s.r, s.colors, s.sc, s.anchor = ph // 2 if pill else int(9 * sc), colors, sc, anchor
        s._imgs()
        s.base = {"grad": "white", "nav": NAV_TXT, "logout": "#FF9BB5"}[kind]
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        s.tx = s.create_text(pw // 2 if anchor == "center" else int(16 * sc), ph // 2, text=text, font=s.font,
                             fill=s.base, anchor="w" if icon else anchor)
        if icon:
            s.IC = {"n": icon_tk(icon, s.isz, s.base), "w": icon_tk(icon, s.isz, "white")}
            s.ic = s.create_image(0, ph // 2, image=s.IC["n"], anchor="w")
        s._place()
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
            s.I["hov"] = _rimg(pw, ph, r, fill=(27, 37, 112, 255) if s.kind == "nav" else (96, 28, 48, 255))

    def _conf(s, e):
        """Tombol ikut memanjang penuh bila di-pack/grid melebar (fill='x' / sticky='ew')."""
        if e.width < 20 or abs(e.width - s.pw) <= 1:
            return
        s.pw = e.width
        s._imgs()
        s._place()
        s._st("n")

    def _place(s):
        cy = s.ph // 2
        if s.icon:
            x0 = max(int(10 * s.sc), (s.pw - (s.isz + s.igap + s.tw)) // 2) if s.anchor == "center" else int(16 * s.sc)
            s.coords(s.ic, x0, cy)
            s.coords(s.tx, x0 + s.isz + s.igap, cy)
        else:
            s.coords(s.tx, s.pw // 2 if s.anchor == "center" else int(16 * s.sc), cy)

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
        if s.ic:
            s.itemconfig(s.ic, image=s.IC["w" if col == "white" else "n"])

    def set_active(s, a):
        s.active = a
        s._st("n")

    def _rel(s, e):
        if s.cmd and 0 <= e.x <= s.pw and 0 <= e.y <= s.ph:
            s._st("n")
            s.cmd()


class NavPill(tk.Canvas):
    """Menu navigasi: pil pastel berwarna; saat disorot lebih pekat, saat aktif gradasi penuh. Opsional ikon standar di kiri."""

    def __init__(s, master, text, cmd, c1, c2, icon=None, size=12, pad=30):
        sc = scale_of(master)
        s.font = tkfont.Font(family="Segoe UI", size=-max(8, int(size * sc)), weight="bold")
        s.icon, s.isz, s.igap, s.sc, s.ic = icon, int(size * 1.4 * sc), int(7 * sc), sc, None
        s.pw = s.font.measure(text) + int(pad * sc) + ((s.isz + s.igap) if icon else 0)
        s.ph = int((38 if size >= 12 else 34) * sc)
        super().__init__(master, width=s.pw, height=s.ph, bg=bg_of(master), highlightthickness=0, bd=0, cursor="hand2")
        r = s.ph // 2
        tint = lambda k: tuple(int(v + (255 - v) * k) for v in c1) + (255,)
        s.I = {"n": _rimg(s.pw, s.ph, r, fill=tint(.90)), "hov": _rimg(s.pw, s.ph, r, fill=tint(.76)),
               "act": _rimg(s.pw, s.ph, r, grad=True, cols=(c1, c2))}
        s.fg, s.cmd, s.active = "#%02x%02x%02x" % tuple(int(v * .68) for v in c1), cmd, False
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        if icon:
            x0 = int(pad * sc) // 2
            s.IC = {"n": icon_tk(icon, s.isz, s.fg), "a": icon_tk(icon, s.isz, "white")}
            s.ic = s.create_image(x0, s.ph // 2, image=s.IC["n"], anchor="w")
            s.tx = s.create_text(x0 + s.isz + s.igap, s.ph // 2, text=text, font=s.font, fill=s.fg, anchor="w")
        else:
            s.tx = s.create_text(s.pw // 2, s.ph // 2, text=text, font=s.font, fill=s.fg)
        s.bind("<Enter>", lambda e: s._st(True))
        s.bind("<Leave>", lambda e: s._st(False))
        s.bind("<ButtonRelease-1>", lambda e: 0 <= e.x <= s.pw and 0 <= e.y <= s.ph and s.cmd())

    def _st(s, hov):
        s.itemconfig(s.bgid, image=s.I["act" if s.active else "hov" if hov else "n"])
        s.itemconfig(s.tx, fill="white" if s.active else s.fg)
        if s.ic:
            s.itemconfig(s.ic, image=s.IC["a" if s.active else "n"])

    def set_active(s, a):
        s.active = a
        s._st(False)


NAV_COLORS = {"home": ((79, 70, 229), (124, 58, 237)), "new": ((219, 39, 119), (244, 114, 182)),
              "preorder": ((217, 119, 6), (245, 158, 11)), "promo": ((225, 29, 72), (249, 115, 22)),
              "digital": ((2, 132, 199), (6, 182, 212)), "social": ((147, 51, 234), (217, 70, 239)),
              "blog": ((5, 150, 105), (16, 185, 129))}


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
        im = _mgrad(e.width, s._h, RAINBOW)
        m = Image.new("L", im.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=im.height // 2, fill=255)
        im.putalpha(m)
        s._ph = ImageTk.PhotoImage(im)
        s.delete("all")
        s.create_image(0, 0, anchor="nw", image=s._ph)


class Seg(tk.Canvas):
    """Tombol pilihan (segmented) digambar sendiri: latar teal gelap + pil berwarna untuk pilihan aktif.
    API mirip CTkSegmentedButton: get(), set(v), configure(command=...), variable=StringVar."""

    def __init__(s, master, values, variable=None, command=None, sel=ACC, height=30, width=None, track=(45, 56, 150), off="white", **_ignored):
        sc = scale_of(master)
        s.track, s.off = track, off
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
        ImageDraw.Draw(im).rounded_rectangle([0, 0, W - 1, H - 1], radius=r, fill=s.track + (255,))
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
            s.create_text((j + .5) * s.pw / n, s.ph // 2, text=v, fill="white" if j == i else s.off, font=s.font)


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
    return ctk.CTkButton(master, text=text, command=cmd, fg_color="#1B2570", hover_color="#2A37A0", text_color="#E6EBFF",
                         corner_radius=8, height=h, width=width or f.measure(text) + 30, font=F(size, True))


ADMIN_COLORS = (("Tambah Stok", ((217, 119, 6), (245, 158, 11))), ("Tambah", ((5, 150, 105), (16, 185, 129))),
                ("Hapus", ((220, 38, 38), (244, 63, 94))), ("Batalkan", ((220, 38, 38), (244, 63, 94))),
                ("Ubah", ((37, 99, 235), (59, 130, 246))), ("Excel", ((13, 148, 136), (20, 184, 166))),
                ("CSV", ((2, 132, 199), (6, 182, 212))), ("Dikemas", ((217, 119, 6), (245, 158, 11))),
                ("Kirim", ((124, 58, 237), (168, 85, 247))), ("Selesai", ((5, 150, 105), (16, 185, 129))),
                ("Reset", ((217, 119, 6), (245, 158, 11))), ("Toko", ((219, 39, 119), (249, 115, 22))))


def abtn(master, text, cmd, kind="pri", width=100, icon=None):
    """Tombol pil gradasi panel admin; warna mengikuti jenis aksinya."""
    cols = next((c for k, c in ADMIN_COLORS if k in text), ((79, 70, 229), (124, 58, 237)))
    need = tkfont.Font(family="Segoe UI", size=-11, weight="bold").measure(text) + 34 + (26 if icon else 0)
    return GBtn(master, text, cmd, w=max(width, need), h=38, size=11, pill=True, colors=cols, icon=icon)


def _darken(hx, k=.82):
    return "#%02x%02x%02x" % tuple(int(int(hx[i:i + 2], 16) * k) for i in (1, 3, 5))


def seg(master, values, variable=None, command=None, sel=ACC, **kw):
    """Tombol pilihan berwarna (Seg): latar teal gelap, pilihan aktif berwarna cerah, tanpa garis di ujung."""
    return Seg(master, values, variable=variable, command=command, sel=sel, **kw)


class CBox(tk.Canvas):
    """Dropdown buatan sendiri (pengganti CTkComboBox): kolom bulat dengan panah chevron manis di lencana,
    daftar pilihan berupa kartu bulat berisi baris dengan sorotan berwarna dan tanda centang."""
    ROWS = 8

    def __init__(s, master, values=(), width=140, height=32, corner_radius=None, fg_color="#FFFFFF", border_color="#C4B5FD",
                 command=None, text_color=TEXT, accent=((124, 58, 237), (236, 72, 153)), **_ignored):
        sc = scale_of(master)
        s.sc, s.vals, s.cmd, s.acc, s.tc, s.pop = sc, list(values), command, accent, text_color, None
        s.fgc, s.bdc = _hex_rgb(fg_color), _hex_rgb(border_color)
        s.pw, s.ph = int(width * sc), int(height * sc)
        s.r = min(s.ph // 2, int((corner_radius if corner_radius is not None else 10) * sc))
        s.font = tkfont.Font(family="Segoe UI", size=-max(9, int(12 * sc)))
        s.fontb = tkfont.Font(family="Segoe UI", size=-max(9, int(12 * sc)), weight="bold")
        s.val = s.vals[0] if s.vals else ""
        super().__init__(master, width=s.pw, height=s.ph, bg=bg_of(master), highlightthickness=0, bd=0, cursor="hand2")
        s._build()
        s.bgid = s.create_image(0, 0, anchor="nw", image=s.I["n"])
        s.tx = s.create_text(int(14 * sc), s.ph // 2, anchor="w", text="", font=s.font, fill=text_color)
        s._text()
        s.bind("<Enter>", lambda e: s.itemconfig(s.bgid, image=s.I["h"]))
        s.bind("<Leave>", lambda e: s.itemconfig(s.bgid, image=s.I["n"]))
        s.bind("<ButtonRelease-1>", lambda e: s._open())
        s.bind("<Configure>", s._conf, add="+")
        s.bind("<Destroy>", lambda e: s._close() if e.widget is s else None, add="+")

    def _build(s):
        sc, pw, ph, S = s.sc, s.pw, s.ph, 3
        s.I = {}
        for key, badge in (("n", (237, 233, 254, 255)), ("h", (221, 214, 254, 255))):
            im = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            bw = 2 * S
            d.rounded_rectangle([0, 0, pw * S - 1, ph * S - 1], radius=s.r * S, fill=(s.acc[0] if key == "h" else s.bdc) + (255,))
            d.rounded_rectangle([bw, bw, pw * S - 1 - bw, ph * S - 1 - bw], radius=max(1, s.r * S - bw), fill=s.fgc + (255,))
            bd = ph - int(10 * sc)
            bx, by = pw - int(6 * sc) - bd, (ph - bd) // 2
            d.ellipse([bx * S, by * S, (bx + bd) * S, (by + bd) * S], fill=badge)
            im = im.resize((pw, ph), Image.LANCZOS)
            ic = icon_pil("chevron-down", max(8, int(bd * .72)), "#6D28D9")
            im.alpha_composite(ic, (bx + (bd - ic.width) // 2, by + (bd - ic.height) // 2))
            s.I[key] = ImageTk.PhotoImage(im)

    def _conf(s, e):
        if e.width < 20 or abs(e.width - s.pw) <= 1:
            return
        s.pw = e.width
        s._build()
        s.itemconfig(s.bgid, image=s.I["n"])
        s._text()

    def _text(s):
        mx = s.pw - int(14 * s.sc) - s.ph - int(6 * s.sc)
        t = str(s.val)
        if s.font.measure(t) > mx:
            while t and s.font.measure(t + "…") > mx:
                t = t[:-1]
            t += "…"
        s.itemconfig(s.tx, text=t)

    # ---- API mirip CTkComboBox
    def get(s):
        return s.val

    def set(s, v):
        s.val = v
        s._text()

    def configure(s, **kw):
        if "values" in kw:
            s.vals = list(kw.pop("values"))
        if "command" in kw:
            s.cmd = kw.pop("command")
        for k in ("state", "text_color", "fg_color", "border_color", "button_color", "button_hover_color", "corner_radius"):
            kw.pop(k, None)
        if kw:
            tk.Canvas.configure(s, **kw)
    config = configure

    # ---- daftar pilihan
    def _close(s):
        p, s.pop = s.pop, None
        if p is not None:
            try:
                p.grab_release()
            except Exception:
                pass
            try:
                p.destroy()
            except Exception:
                pass

    def _select(s, i):
        s.val = s.vals[i]
        s._text()
        s._close()
        if s.cmd:
            s.cmd(s.val)

    def _open(s):
        if s.pop is not None:
            return s._close()
        if not s.vals:
            return
        sc, n = s.sc, len(s.vals)
        vis = min(n, s.ROWS)
        rh, pad = int(36 * sc), int(8 * sc)
        W = max(s.pw, max(s.font.measure(v) for v in s.vals) + int(72 * sc))
        H = vis * rh + 2 * pad
        top = s.winfo_toplevel()
        pop = tk.Toplevel(top)
        pop.withdraw()
        pop.overrideredirect(True)
        key = "#F5F3FE"
        try:
            pop.attributes("-transparentcolor", key)
        except tk.TclError:
            pass
        try:
            pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        pop.configure(bg=key)
        cv = tk.Canvas(pop, width=W, height=H, bg=key, highlightthickness=0, bd=0)
        cv.pack()
        S = 2
        card_im = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
        cd = ImageDraw.Draw(card_im)
        rad = int(16 * sc) * S
        cd.rounded_rectangle([0, 0, W * S - 1, H * S - 1], radius=rad, fill=(196, 181, 253, 255))
        cd.rounded_rectangle([2 * S, 2 * S, W * S - 1 - 2 * S, H * S - 1 - 2 * S], radius=rad - 2 * S, fill=(255, 255, 255, 255))
        ph_card = ImageTk.PhotoImage(card_im.resize((W, H), Image.LANCZOS))
        iw, ih = W - 2 * pad, rh - 4
        hov_img = _rimg(iw, ih, int(11 * sc), fill=(237, 233, 254, 255))
        sel_img = _rimg(iw, ih, int(11 * sc), grad=True, cols=s.acc)
        chk = icon_tk("check", int(16 * sc), "white")
        cv.create_image(0, 0, anchor="nw", image=ph_card)
        cur = s.vals.index(s.val) if s.val in s.vals else 0
        st = {"top": max(0, min(cur - vis // 2, n - vis)), "hov": -1}
        pop._refs = (ph_card, hov_img, sel_img, chk)

        def draw():
            cv.delete("row")
            for k in range(vis):
                i = st["top"] + k
                v = s.vals[i]
                y0 = pad + k * rh + 2
                sel, hv = v == s.val, i == st["hov"]
                if sel:
                    cv.create_image(pad, y0, anchor="nw", image=sel_img, tags="row")
                elif hv:
                    cv.create_image(pad, y0, anchor="nw", image=hov_img, tags="row")
                cv.create_text(pad + int(14 * sc), y0 + ih // 2, anchor="w", text=v, font=s.fontb if sel else s.font,
                               fill="white" if sel else ("#4C1D95" if hv else s.tc), tags="row")
                if sel:
                    cv.create_image(W - pad - int(10 * sc), y0 + ih // 2, anchor="e", image=chk, tags="row")
            if n > vis:
                tr = H - 2 * pad
                th = max(int(24 * sc), tr * vis // n)
                y = pad + (tr - th) * st["top"] // max(1, n - vis)
                cv.create_line(W - int(5 * sc), y + 3, W - int(5 * sc), y + th - 3, width=int(4 * sc), capstyle="round", fill="#C4B5FD", tags="row")

        def row_at(e):
            k = (e.y - pad) // rh
            return st["top"] + k if 0 <= e.x < W and 0 <= k < vis else -1

        def motion(e):
            i = row_at(e)
            if i != st["hov"]:
                st["hov"] = i
                draw()

        def wheel(e):
            d = -1 if (getattr(e, "delta", 0) > 0 or e.num == 4) else 1
            t = max(0, min(n - vis, st["top"] + d))
            if t != st["top"]:
                st["top"] = t
                draw()

        def release(e):
            i = row_at(e)
            s._select(i) if i >= 0 else s._close()
        cv.bind("<Motion>", motion)
        cv.bind("<Leave>", lambda e: (st.__setitem__("hov", -1), draw()))
        cv.bind("<MouseWheel>", wheel)
        cv.bind("<Button-4>", wheel)
        cv.bind("<Button-5>", wheel)
        cv.bind("<ButtonRelease-1>", release)
        pop.bind("<ButtonRelease-1>", lambda e: s._close() if e.widget is pop else None)
        pop.bind("<Escape>", lambda e: s._close())
        draw()
        s.update_idletasks()
        x, y = s.winfo_rootx(), s.winfo_rooty() + s.winfo_height() + int(4 * sc)
        if y + H > s.winfo_screenheight() - int(48 * sc):
            y = s.winfo_rooty() - H - int(4 * sc)
        x = max(4, min(x, s.winfo_screenwidth() - W - 8))
        pop.geometry(f"{W}x{H}+{x}+{y}")
        pop.deiconify()
        pop.lift()
        s.pop = pop
        try:
            pop.update_idletasks()
            pop.grab_set()
            pop.focus_force()
        except Exception:
            pass


def cbx(master, **kw):
    return CBox(master, **kw)


def style_tree(sc=1.0):
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=int(31 * sc),
                 borderwidth=0, font=("Segoe UI", 10))
    st.configure("Treeview.Heading", background="#4F46E5", foreground="white", relief="flat", borderwidth=0,
                 font=("Segoe UI", 10, "bold"), padding=(8, 9))
    st.map("Treeview", background=[("selected", "#7C3AED")], foreground=[("selected", "white")])
    st.map("Treeview.Heading", background=[("active", "#6D28D9")])


class Table(ctk.CTkFrame):
    def __init__(s, master, height=12):
        super().__init__(master, fg_color=CARD, corner_radius=14, border_width=2, border_color="#C4B5FD")
        s.tv = ttk.Treeview(s, show="headings", height=height, selectmode="browse")
        s.tv.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        s.grid_rowconfigure(0, weight=1)
        s.grid_columnconfigure(0, weight=1)
        # scrollbar tipis melayang: hanya muncul saat kursor berada di tabel
        sbk = dict(fg_color=CARD, button_color="#B9C2F0", button_hover_color=PRI, corner_radius=5, border_spacing=1)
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
        s.tv.tag_configure("alt", background="#F3F0FF")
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
            s.tv.column(c, width=int((widths or {}).get(c, 95) * min(scale_of(s), 1.25)), minwidth=50, anchor=a, **kw)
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
        ax.grid(axis="y", color="#E8ECFA")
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
                         scrollbar_button_color="#C9D3FF", scrollbar_button_hover_color="#A5B4FC")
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


TINTS = ["#E8ECFF", "#E9F8F1", "#FFEDEE", "#FEF3D9", "#F1E8FF"]
KCOL = [PRI, GREEN, CORAL, "#D98A0B", ACC]



# ================================================================== GAMBAR (cover, banner, logo) - dibuat otomatis dengan PIL
_FC = {}


def pil_font(size, bold=True, serif=False):
    key = (int(size), bold, serif)
    if key in _FC:
        return _FC[key]
    if serif:
        names = (["georgiab.ttf", "timesbd.ttf", "DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf", "Gelasio-Bold.ttf"]
                 if bold else ["georgia.ttf", "times.ttf", "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"])
    else:
        names = (["segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "OpenSans-Bold.ttf"]
                 if bold else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf", "LiberationSans-Regular.ttf", "OpenSans-Regular.ttf"])
    f = None
    for n in names:
        try:
            f = ImageFont.truetype(n, int(size))
            break
        except Exception:
            continue
    if f is None:
        try:
            f = ImageFont.load_default(int(size))
        except Exception:
            f = ImageFont.load_default()
    _FC[key] = f
    return f


def wrap_text(d, text, font, maxw):
    lines, cur = [], ""
    for w_ in str(text).split():
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    return lines


def hex_rgb(hx):
    hx = hx.lstrip("#")
    return tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))


# kategori buku -> (ikon, gaya motif cover, (warna atas, warna bawah))
GENRES = {
    "Komik & Manga": ("🦸", "comic", ((255, 190, 20), (230, 50, 90))),
    "Fiksi Romantis": ("💖", "romance", ((251, 113, 133), (140, 25, 90))),
    "Fiksi Fantasi": ("🐉", "fantasy", ((110, 70, 210), (25, 45, 130))),
    "Fiksi Sejarah": ("🏛", "history", ((205, 160, 95), (90, 50, 28))),
    "Fiksi Misteri & Detektif": ("🕵", "mystery", ((40, 52, 80), (120, 25, 35))),
    "Bisnis & Keuangan": ("💼", "bars", ((20, 55, 120), (37, 99, 235))),
    "Teknologi & IT": ("💻", "circuit", ((8, 24, 60), (6, 140, 190))),
    "Pengembangan Diri": ("🌅", "sun", ((251, 146, 60), (200, 35, 110))),
    "Anak & Edukasi": ("🧸", "kids", ((56, 189, 248), (60, 200, 140))),
    "Sains & Pengetahuan": ("🔭", "atom", ((18, 26, 70), (124, 58, 237))),
}
PRODUK_TIPE = ["Alat Tulis", "Tas", "Mainan"]
PRODUK_BG = {"Alat Tulis": ((255, 243, 205), (253, 200, 140)), "Tas": ((214, 222, 255), (170, 185, 250)),
             "Mainan": ((255, 222, 238), (255, 236, 170))}


def style_for(kat):
    if kat in GENRES:
        return GENRES[kat]
    r = random.Random(sum(map(ord, str(kat))))
    c1 = (r.randint(30, 190), r.randint(30, 190), r.randint(90, 230))
    c2 = (r.randint(10, 120), r.randint(10, 120), r.randint(60, 160))
    return ("📘", "default", (c1, c2))


def _heart(cx, cy, sz):
    pts = []
    for t in np.linspace(0, 2 * math.pi, 90):
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + sz * x / 16, cy - sz * y / 16))
    return pts


def _star(o, cx, cy, r, col):
    o.polygon([(cx, cy - r), (cx + r * .28, cy - r * .28), (cx + r, cy), (cx + r * .28, cy + r * .28),
               (cx, cy + r), (cx - r * .28, cy + r * .28), (cx - r, cy), (cx - r * .28, cy - r * .28)], fill=col)


def m_comic(o, w, h, r, c1, c2):
    cx, cy, n = w * .5, h * .29, 18
    pts = [(cx + (w * .44 if i % 2 == 0 else w * .27) * math.cos(math.pi * i / n),
            cy + (w * .44 if i % 2 == 0 else w * .27) * math.sin(math.pi * i / n)) for i in range(n * 2)]
    o.polygon(pts, fill=(255, 255, 255, 235))
    o.polygon([(cx + (x - cx) * .84, cy + (y - cy) * .84) for x, y in pts], fill=(255, 214, 0, 255))
    step = max(6, int(w * .055))
    for gy in range(int(h * .50), int(h * .64), max(6, int(h * .028))):
        rr = int(w * .010) + (gy - int(h * .50)) // 14
        for gx in range(0, w, step):
            o.ellipse([gx - rr, gy - rr, gx + rr, gy + rr], fill=(255, 255, 255, 80))
    o.text((cx, cy), "POW!", font=pil_font(h * .12), fill=(220, 38, 38, 255), anchor="mm")


def m_romance(o, w, h, r, c1, c2):
    for _ in range(14):
        x, y, rr = r.randint(0, w), r.randint(0, int(h * .55)), r.randint(int(w * .03), int(w * .10))
        o.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, r.randint(18, 40)))
    o.polygon(_heart(w * .5, h * .28, w * .34), fill=(255, 255, 255, 70))
    o.polygon(_heart(w * .5, h * .285, w * .25), fill=(255, 205, 220, 190))
    o.polygon(_heart(w * .5, h * .29, w * .15), fill=(236, 72, 130, 235))
    for _ in range(6):
        o.polygon(_heart(r.randint(int(w * .1), int(w * .9)), r.randint(int(h * .06), int(h * .50)), r.randint(int(w * .02), int(w * .05))),
                  fill=(255, 255, 255, 150))


def m_fantasy(o, w, h, r, c1, c2):
    for _ in range(46):
        x, y, rr = r.randint(0, w), r.randint(0, int(h * .5)), r.randint(1, max(2, int(w * .008)))
        o.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, r.randint(120, 255)))
    cx, cy = w * .5, h * .25
    for k, a in ((1.9, 22), (1.5, 40), (1.2, 70)):
        rr = w * .13 * k
        o.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(255, 235, 170, a))
    o.ellipse([cx - w * .13, cy - w * .13, cx + w * .13, cy + w * .13], fill=(255, 244, 205, 255))
    o.ellipse([cx - w * .05, cy - w * .07, cx - w * .01, cy - w * .03], fill=(240, 220, 170, 255))
    o.polygon([(0, h * .6), (w * .18, h * .40), (w * .36, h * .52), (w * .60, h * .33), (w * .84, h * .50), (w, h * .42),
               (w, h * .62), (0, h * .62)], fill=(22, 16, 64, 235))
    o.polygon([(0, h * .62), (w * .3, h * .48), (w * .55, h * .58), (w * .8, h * .46), (w, h * .56), (w, h * .66),
               (0, h * .66)], fill=(12, 8, 42, 255))


def m_history(o, w, h, r, c1, c2):
    cx = w * .5
    o.ellipse([cx - w * .26, h * .10, cx + w * .26, h * .10 + w * .52], fill=(255, 214, 130, 215))
    base = h * .47
    for i in range(5):
        half = w * (.36 - i * .055)
        o.rectangle([cx - half, base - (i + 1) * h * .045, cx + half, base - i * h * .045], fill=(58, 30, 14, 240))
        for k in range(-3, 4):
            x = cx + k * half / 3.3
            o.rectangle([x - 4, base - (i + 1) * h * .045 + h * .008, x + 4, base - i * h * .045 - h * .008], fill=(255, 214, 130, 120))
    top = base - 5 * h * .045
    o.ellipse([cx - w * .08, top - w * .09, cx + w * .08, top + w * .02], fill=(58, 30, 14, 245))
    o.rectangle([cx - 3, top - w * .17, cx + 3, top - w * .06], fill=(58, 30, 14, 245))
    m = int(w * .045)
    o.rounded_rectangle([m, m, w - m, h - m], radius=int(w * .03), outline=(255, 226, 170, 180), width=max(2, int(w * .012)))
    o.rounded_rectangle([m * 2, m * 2, w - m * 2, h - m * 2], radius=int(w * .02), outline=(255, 226, 170, 90), width=max(1, int(w * .005)))


def m_mystery(o, w, h, r, c1, c2):
    for _ in range(3):
        y = r.randint(int(h * .30), int(h * .52))
        o.ellipse([r.randint(-60, w // 2), y, r.randint(w // 2, w + 60), y + int(h * .08)], fill=(255, 255, 255, 22))
    mx, my, mr = w * .74, h * .17, w * .11
    o.ellipse([mx - mr * 1.8, my - mr * 1.8, mx + mr * 1.8, my + mr * 1.8], fill=(255, 255, 255, 25))
    o.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(240, 240, 255, 240))
    x = 0
    while x < w:
        bw, bh = r.randint(int(w * .06), int(w * .14)), r.randint(int(h * .08), int(h * .22))
        o.rectangle([x, h * .54 - bh, x + bw, h * .54], fill=(8, 10, 24, 255))
        for _ in range(3):
            wx, wy = x + r.randint(3, max(4, bw - 8)), h * .54 - r.randint(8, max(9, bh - 6))
            o.rectangle([wx, wy, wx + 5, wy + 7], fill=(255, 210, 90, 230))
        x += bw + 2
    lx, ly, lr = w * .34, h * .27, w * .15
    o.ellipse([lx - lr, ly - lr, lx + lr, ly + lr], outline=(235, 235, 245, 235), width=max(4, int(w * .022)))
    o.ellipse([lx - lr * .85, ly - lr * .85, lx + lr * .85, ly + lr * .85], fill=(255, 255, 255, 40))
    o.line([(lx + lr * .72, ly + lr * .72), (lx + lr * 1.55, ly + lr * 1.55)], fill=(235, 235, 245, 240), width=max(6, int(w * .035)))


def m_bars(o, w, h, r, c1, c2):
    base, n = h * .50, 6
    bw = w * .10
    pts = []
    for i in range(n):
        x0 = w * .12 + i * (bw + w * .035)
        hh = h * (.08 + .052 * i + r.random() * .02)
        last = i == n - 1
        o.rounded_rectangle([x0, base - hh, x0 + bw, base], radius=6, fill=(255, 196, 60, 255) if last else (255, 255, 255, 190))
        pts.append((x0 + bw / 2, base - hh - h * .035))
    o.line(pts, fill=(255, 196, 60, 255), width=max(3, int(w * .014)))
    for x, y in pts:
        o.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255, 255))
    o.ellipse([w * .72, h * .06, w * .72 + w * .2, h * .06 + w * .2], fill=(255, 196, 60, 255))
    o.text((w * .82, h * .06 + w * .1), "Rp", font=pil_font(w * .08), fill=(120, 70, 0, 255), anchor="mm")


def m_circuit(o, w, h, r, c1, c2):
    col = (90, 225, 255, 190)
    for _ in range(16):
        x, y = r.randint(0, w), r.randint(0, int(h * .5))
        pts = [(x, y)]
        for _ in range(3):
            if r.random() < .5:
                x += r.choice((-1, 1)) * r.randint(int(w * .05), int(w * .25))
            else:
                y += r.choice((-1, 1)) * r.randint(int(h * .03), int(h * .12))
            pts.append((x, y))
        o.line(pts, fill=col, width=max(2, int(w * .007)))
        o.ellipse([pts[-1][0] - 6, pts[-1][1] - 6, pts[-1][0] + 6, pts[-1][1] + 6], outline=col, width=3)
    cx, cy, s = w * .5, h * .27, w * .17
    o.rounded_rectangle([cx - s, cy - s, cx + s, cy + s], radius=12, fill=(8, 28, 64, 245), outline=(90, 225, 255, 255), width=5)
    for k in range(-2, 3):
        o.line([(cx + k * s * .38, cy - s), (cx + k * s * .38, cy - s * 1.3)], fill=(90, 225, 255, 255), width=5)
        o.line([(cx + k * s * .38, cy + s), (cx + k * s * .38, cy + s * 1.3)], fill=(90, 225, 255, 255), width=5)
    o.text((cx, cy), "</>", font=pil_font(w * .13), fill=(90, 225, 255, 255), anchor="mm")


def m_sun(o, w, h, r, c1, c2):
    cx, cy = w * .5, h * .38
    for i in range(18):
        a = math.pi + math.pi * i / 17
        o.line([(cx + w * .24 * math.cos(a), cy + w * .24 * math.sin(a)), (cx + w * .42 * math.cos(a), cy + w * .42 * math.sin(a))],
               fill=(255, 240, 190, 210), width=max(3, int(w * .014)))
    o.pieslice([cx - w * .22, cy - w * .22, cx + w * .22, cy + w * .22], 180, 360, fill=(255, 238, 160, 255))
    o.polygon([(0, h * .52), (w * .25, h * .40), (w * .5, h * .49), (w * .78, h * .38), (w, h * .48), (w, h * .6), (0, h * .6)],
              fill=(120, 30, 70, 215))
    for _ in range(4):
        bx, by = r.randint(int(w * .1), int(w * .9)), r.randint(int(h * .08), int(h * .26))
        o.arc([bx - 12, by - 8, bx, by + 6], 200, 340, fill=(255, 255, 255, 230), width=3)
        o.arc([bx, by - 8, bx + 12, by + 6], 200, 340, fill=(255, 255, 255, 230), width=3)


def m_kids(o, w, h, r, c1, c2):
    cx, cy = w * .5, h * .40
    for i, col in enumerate([(255, 99, 99), (255, 190, 60), (255, 240, 120), (120, 220, 150)]):
        rr = w * (.40 - i * .045)
        o.arc([cx - rr, cy - rr, cx + rr, cy + rr], 180, 360, fill=col + (255,), width=max(6, int(w * .035)))
    sx, sy, sr = cx, h * .30, w * .13
    o.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 214, 0, 255))
    o.ellipse([sx - sr * .5, sy - sr * .3, sx - sr * .25, sy], fill=(60, 40, 20, 255))
    o.ellipse([sx + sr * .25, sy - sr * .3, sx + sr * .5, sy], fill=(60, 40, 20, 255))
    o.arc([sx - sr * .5, sy - sr * .1, sx + sr * .5, sy + sr * .55], 20, 160, fill=(60, 40, 20, 255), width=5)
    for _ in range(8):
        x, y, s = r.randint(0, w), r.randint(int(h * .04), int(h * .5)), r.randint(int(w * .03), int(w * .06))
        k = r.randint(0, 2)
        col = r.choice([(255, 255, 255, 230), (255, 99, 99, 230), (255, 214, 0, 230)])
        if k == 0:
            o.ellipse([x - s, y - s, x + s, y + s], fill=col)
        elif k == 1:
            o.rectangle([x - s, y - s, x + s, y + s], fill=col)
        else:
            o.polygon([(x, y - s), (x + s, y + s), (x - s, y + s)], fill=col)


def m_atom(o, w, h, r, c1, c2):
    for _ in range(40):
        x, y, rr = r.randint(0, w), r.randint(0, int(h * .55)), r.randint(1, max(2, int(w * .007)))
        o.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, r.randint(90, 230)))
    cx, cy = w * .5, h * .29
    for ang in (0, 60, 120):
        a = math.radians(ang)
        pts = []
        for t in np.linspace(0, 2 * math.pi, 100):
            x, y = w * .36 * math.cos(t), w * .125 * math.sin(t)
            pts.append((cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)))
        o.line(pts + [pts[0]], fill=(190, 200, 255, 220), width=max(3, int(w * .012)))
    o.ellipse([cx - w * .06, cy - w * .06, cx + w * .06, cy + w * .06], fill=(255, 196, 60, 255))
    for ang, px in ((0, .36), (60, -.18), (120, .18)):
        a = math.radians(ang)
        ex, ey = cx + w * px * math.cos(a), cy + w * px * math.sin(a)
        o.ellipse([ex - 9, ey - 9, ex + 9, ey + 9], fill=(120, 230, 255, 255))


def m_default(o, w, h, r, c1, c2):
    cx, cy = w * .5, h * .28
    for i in range(5):
        rr = w * (.40 - i * .06)
        o.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(255, 255, 255, 60 + i * 25), width=max(2, int(w * .01)))
    _star(o, cx, cy, w * .08, (255, 214, 0, 255))


MOTIFS = {"comic": m_comic, "romance": m_romance, "fantasy": m_fantasy, "history": m_history, "mystery": m_mystery,
          "bars": m_bars, "circuit": m_circuit, "sun": m_sun, "kids": m_kids, "atom": m_atom}

_COVER_BASE = {}


def make_cover(b, W=300, H=440):
    """Cover buku buatan sendiri (tanpa file gambar). b: dict buku."""
    tipe = b.get("tipe", "Buku")
    if tipe in PRODUK_TIPE:
        return make_product_img(b, W, H)
    S = 2
    w, h = W * S, H * S
    ico, kind, (c1, c2) = style_for(b.get("kategori", ""))
    seed = int(b.get("id") or sum(map(ord, b["judul"])))
    rnd = random.Random(seed * 7 + 3)
    im = _grad(w, h, c1, c2, .3, 1.0)
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    MOTIFS.get(kind, m_default)(ImageDraw.Draw(ov), w, h, rnd, c1, c2)
    im = Image.alpha_composite(im, ov)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    y0 = int(h * .48)
    for y in range(y0, h):
        sd.line([(0, y), (w, y)], fill=(8, 10, 32, int(200 * ((y - y0) / (h - y0)) ** 1.15)))
    im = Image.alpha_composite(im, sh)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((w // 2, int(h * .05)), (b.get("penerbit") or APP_NAME).upper()[:30], font=pil_font(h * .026), fill=(255, 255, 255, 220), anchor="mm")
    title = b["judul"].replace(" (E-Book)", "")
    sz, lines, f_t = .085, [], None
    for sz in (.085, .075, .066, .058, .05, .044):
        f_t = pil_font(h * sz, True, True)
        lines = wrap_text(d, title, f_t, w * .84)
        if len(lines) <= 4 and len(lines) * sz * 1.2 <= .29:
            break
    lh, ty = int(h * sz * 1.2), int(h * .585)
    for i, ln in enumerate(lines[:4]):
        d.text((w // 2 + 2, ty + i * lh + 3), ln, font=f_t, fill=(0, 0, 0, 90), anchor="mm")
        d.text((w // 2, ty + i * lh), ln, font=f_t, fill=(255, 255, 255, 255), anchor="mm")
    ay = ty + len(lines[:4]) * lh - lh // 3
    d.rounded_rectangle([w // 2 - int(w * .08), ay, w // 2 + int(w * .08), ay + max(4, int(h * .006))], radius=4, fill=(255, 196, 60, 255))
    d.text((w // 2, int(h * .93)), b["penulis"], font=pil_font(h * .034, False), fill=(255, 255, 255, 235), anchor="mm")
    if tipe == "E-Book":
        d.rounded_rectangle([w * .60, h * .085, w * .94, h * .14], radius=int(h * .027), fill=(255, 196, 60, 255))
        d.text((w * .77, h * .1125), "E-BOOK", font=pil_font(h * .03), fill=(90, 50, 0, 255), anchor="mm")
    d.rectangle([0, 0, int(w * .035), h], fill=(0, 0, 0, 45))                       # punggung buku
    d.rectangle([int(w * .035), 0, int(w * .042), h], fill=(255, 255, 255, 40))
    return im.resize((W, H), Image.LANCZOS)


def make_product_img(b, W=300, H=440):
    S = 2
    w, h = W * S, H * S
    tipe = b.get("tipe", "Alat Tulis")
    c1, c2 = PRODUK_BG.get(tipe, ((240, 240, 255), (200, 210, 250)))
    im = _grad(w, h, c1, c2, .4, 1.0)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    seed = int(b.get("id") or sum(map(ord, b["judul"])))
    rnd = random.Random(seed * 13 + 5)
    pal = [(59, 80, 224), (124, 58, 237), (236, 72, 130), (16, 185, 129), (245, 158, 11), (30, 41, 80)]
    col = pal[seed % len(pal)]
    dark = tuple(int(c * .7) for c in col)
    cx = w // 2
    d.ellipse([cx - w * .34, h * .60 - h * .02, cx + w * .34, h * .60 + h * .035], fill=(0, 0, 0, 40))   # bayangan
    nm = b["judul"].lower()
    if tipe == "Tas":
        d.arc([cx - w * .12, h * .14, cx + w * .12, h * .30], 180, 360, fill=dark + (255,), width=int(w * .03))
        d.rounded_rectangle([cx - w * .27, h * .22, cx + w * .27, h * .60], radius=int(w * .10), fill=col + (255,))
        d.rounded_rectangle([cx - w * .27, h * .22, cx + w * .27, h * .35], radius=int(w * .10), fill=dark + (255,))
        d.rounded_rectangle([cx - w * .19, h * .43, cx + w * .19, h * .57], radius=int(w * .05), fill=(255, 255, 255, 60), outline=(255, 255, 255, 120), width=3)
        d.line([(cx - w * .19, h * .47), (cx + w * .19, h * .47)], fill=(255, 255, 255, 190), width=5)
        d.rounded_rectangle([cx - w * .31, h * .33, cx - w * .26, h * .52], radius=10, fill=dark + (255,))
        d.rounded_rectangle([cx + w * .26, h * .33, cx + w * .31, h * .52], radius=10, fill=dark + (255,))
        d.ellipse([cx - 12, h * .285, cx + 12, h * .285 + 24], fill=(255, 196, 60, 255))
    elif tipe == "Mainan" and ("puzzle" in nm or "balok" in nm):
        cols = [(255, 99, 99), (255, 190, 60), (59, 130, 246), (16, 185, 129), (168, 85, 247), (236, 72, 153)]
        for gy in range(3):
            for gx in range(3):
                x0, y0 = cx - w * .27 + gx * w * .185, h * .18 + gy * w * .185
                c = cols[(gx + gy * 2 + seed) % len(cols)]
                d.rounded_rectangle([x0, y0, x0 + w * .17, y0 + w * .17], radius=int(w * .025), fill=c + (255,))
                d.rounded_rectangle([x0 + 6, y0 + 6, x0 + w * .17 - 6, y0 + w * .07], radius=int(w * .02), fill=(255, 255, 255, 60))
    elif tipe == "Mainan":
        body = (252, 246, 235) if "putih" in nm else ((250, 204, 21) if "jagung" in nm else col)
        d.ellipse([cx - w * .22, h * .33, cx + w * .22, h * .62], fill=body + (255,))
        d.ellipse([cx - w * .20, h * .15, cx + w * .20, h * .43], fill=body + (255,))
        for sx in (-1, 1):
            d.ellipse([cx + sx * w * .17 - w * .07, h * .12, cx + sx * w * .17 + w * .07, h * .12 + w * .14], fill=body + (255,))
            d.ellipse([cx + sx * w * .17 - w * .035, h * .14, cx + sx * w * .17 + w * .035, h * .14 + w * .08], fill=(255, 190, 200, 200))
            d.ellipse([cx + sx * w * .08 - 9, h * .27 - 9, cx + sx * w * .08 + 9, h * .27 + 9], fill=(30, 30, 50, 255))
            d.ellipse([cx + sx * w * .13 - 14, h * .31, cx + sx * w * .13 + 14, h * .31 + 20], fill=(255, 150, 170, 140))
        d.ellipse([cx - 11, h * .295, cx + 11, h * .295 + 14], fill=(60, 40, 40, 255))
    else:                                                                              # alat tulis
        d.rounded_rectangle([cx - w * .22, h * .16, cx + w * .20, h * .55], radius=int(w * .03), fill=col + (255,))
        d.rounded_rectangle([cx - w * .22, h * .16, cx - w * .17, h * .55], radius=8, fill=dark + (255,))
        d.rounded_rectangle([cx - w * .10, h * .24, cx + w * .13, h * .33], radius=8, fill=(255, 255, 255, 215))
        d.line([(cx + w * .12, h * .16), (cx + w * .12, h * .55)], fill=(255, 196, 60, 255), width=int(w * .014))
        for i, pc in enumerate([(255, 99, 99), (255, 214, 0), (16, 185, 129)]):
            x0 = cx + w * .10 + i * w * .065
            d.polygon([(x0, h * .60), (x0 + w * .045, h * .60), (x0 + w * .13, h * .30), (x0 + w * .085, h * .30)], fill=pc + (255,))
            d.polygon([(x0 + w * .085, h * .30), (x0 + w * .13, h * .30), (x0 + w * .1075, h * .245)], fill=(60, 40, 30, 255))
    title = b["judul"]
    sz, lines, f_t = .05, [], None
    for sz in (.055, .048, .042):
        f_t = pil_font(h * sz, True)
        lines = wrap_text(d, title, f_t, w * .86)
        if len(lines) <= 3:
            break
    ty = int(h * .70)
    for i, ln in enumerate(lines[:3]):
        d.text((w // 2, ty + i * int(h * sz * 1.25)), ln, font=f_t, fill=(20, 24, 58, 255), anchor="mm")
    d.text((w // 2, int(h * .94)), (b.get("penerbit") or APP_NAME), font=pil_font(h * .03, False), fill=(90, 100, 140, 255), anchor="mm")
    d.rounded_rectangle([w * .05, h * .03, w * .38, h * .07], radius=int(h * .02), fill=(255, 255, 255, 190))
    d.text((w * .215, h * .05), "OFFICIAL", font=pil_font(h * .022), fill=(59, 80, 224, 255), anchor="mm")
    return im.resize((W, H), Image.LANCZOS)


def cover_pil(b, W=300, H=440):
    """Cover dari file unggahan admin bila ada, kalau tidak dibuat otomatis."""
    path = b.get("cover") or ""
    if path:
        p = path if os.path.isabs(path) else os.path.join(COVER_DIR, path)
        if os.path.exists(p):
            try:
                im = Image.open(p).convert("RGBA")
                sc = max(W / im.width, H / im.height)
                im = im.resize((int(im.width * sc) + 1, int(im.height * sc) + 1), Image.LANCZOS)
                l, t = (im.width - W) // 2, (im.height - H) // 2
                return im.crop((l, t, l + W, t + H))
            except Exception:
                pass
    key = (b.get("id"), b.get("judul"), b.get("penulis"), b.get("kategori"), b.get("tipe"), b.get("penerbit"))
    if key not in _COVER_BASE:
        _COVER_BASE[key] = make_cover(b)
    base = _COVER_BASE[key]
    return base if (W, H) == base.size else base.resize((W, H), Image.LANCZOS)


# ------------------------------------------------------------------ logo, banner, kartu gambar
def make_logo(size=256):
    S = size * 4
    im = _grad(S, S, A_RGB, B_RGB, 1.0, 1.0)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.polygon([(S * .50, S * .30), (S * .16, S * .22), (S * .16, S * .72), (S * .50, S * .80)], fill=(255, 255, 255, 255))
    d.polygon([(S * .50, S * .30), (S * .84, S * .22), (S * .84, S * .72), (S * .50, S * .80)], fill=(226, 232, 255, 255))
    d.line([(S * .50, S * .30), (S * .50, S * .80)], fill=(120, 130, 220, 255), width=max(2, int(S * .012)))
    for k in range(3):
        y = S * (.38 + .1 * k)
        d.line([(S * .22, y), (S * .45, y + S * .035)], fill=(150, 160, 230, 255), width=max(2, int(S * .014)))
        d.line([(S * .78, y), (S * .55, y + S * .035)], fill=(150, 160, 230, 255), width=max(2, int(S * .014)))
    d.polygon([(S * .60, S * .24), (S * .70, S * .225), (S * .70, S * .42), (S * .65, S * .37), (S * .60, S * .42)], fill=(255, 190, 40, 255))
    _star(d, S * .80, S * .15, S * .07, (255, 214, 90, 255))
    _star(d, S * .24, S * .86, S * .04, (255, 255, 255, 220))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .26), fill=255)
    im.putalpha(m)
    return im.resize((size, size), Image.LANCZOS)


def _shadowed_paste(base, im, x, y, blur=10, op=110):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    a = im.getchannel("A").point(lambda v: v * op // 255)
    sh.paste((10, 10, 40, 255), (int(x) + 5, int(y) + 9), a)
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    base.alpha_composite(im, (int(x), int(y)))


def fan_covers(base, covers, x_center, y_center, hh, angles=(-12, 0, 11), spread=None):
    """Tempel beberapa cover (miring) ke gambar dasar."""
    spread = spread or hh * .42
    n = len(covers)
    for i, b in enumerate(covers):
        ch = int(hh * (1 - .06 * abs(i - (n - 1) / 2)))
        cw = int(ch * 300 / 440)
        c = cover_pil(b, 300, 440).resize((cw, ch), Image.LANCZOS)
        mk = Image.new("L", c.size, 0)
        ImageDraw.Draw(mk).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=max(3, cw // 24), fill=255)
        c = c.copy()
        c.putalpha(mk)
        c = c.rotate(angles[i % len(angles)] if n > 1 else 0, expand=True, resample=Image.BICUBIC)
        ox = x_center + (i - (n - 1) / 2) * spread - c.width / 2
        oy = y_center - c.height / 2 + abs(i - (n - 1) / 2) * hh * .04
        _shadowed_paste(base, c, ox, oy, blur=max(4, int(hh * .03)))


def make_banner(p, W, H, covers=()):
    S = 1
    c1, c2 = hex_rgb(p.get("warna1", "#2F54EB")), hex_rgb(p.get("warna2", "#7C3AED"))
    im = _grad(W, H, c1, c2, 1.0, .35)
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    o = ImageDraw.Draw(ov)
    o.ellipse([W * .52, -H * .5, W * 1.15, H * .75], fill=(255, 255, 255, 26))
    o.ellipse([W * .60, H * .30, W * 1.05, H * 1.35], fill=(255, 255, 255, 20))
    o.ellipse([-W * .08, H * .70, W * .18, H * 1.25], fill=(255, 255, 255, 18))
    for sx, sy, sr in ((.46, .16, .028), (.92, .10, .02), (.50, .84, .02), (.07, .12, .018)):
        _star(o, W * sx, H * sy, min(W, H) * sr * 2, (255, 214, 90, 230))
    im = Image.alpha_composite(im, ov)
    if covers:
        fan_covers(im, list(covers)[:3], W * .75, H * .52, H * .78, spread=H * .40)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    pad = int(W * .045)
    bf = pil_font(H * .055)
    badge = p.get("badge") or "Special Offer"
    bw = int(d.textlength(badge, font=bf)) + int(H * .10)
    d.rounded_rectangle([pad, H * .10, pad + bw, H * .10 + H * .105], radius=int(H * .052), fill=(255, 196, 60, 255))
    d.text((pad + bw / 2, H * .10 + H * .0525), badge, font=bf, fill=(80, 45, 0, 255), anchor="mm")
    maxw = W * .45
    sub, kode = p.get("subjudul") or "", p.get("kode")
    for k in (1.0, .92, .85, .78, .71, .64, .57, .50):      # perkecil sampai semua teks muat
        tf, sf, kf = pil_font(H * .14 * k), pil_font(H * .062 * max(k, .75), False), pil_font(H * .052)
        lines = wrap_text(d, p["judul"], tf, maxw)
        subs = wrap_text(d, sub, sf, maxw) if sub else []
        total = len(lines) * tf.size * 1.1 + len(subs) * sf.size * 1.3 + (H * .14 if kode else 0)
        if total <= H * .66 and all(d.textlength(x, font=tf) <= maxw for x in lines):
            break
    y = H * .25
    for ln in lines:
        d.text((pad + 2, y + 3), ln, font=tf, fill=(0, 0, 0, 60), anchor="la")
        d.text((pad, y), ln, font=tf, fill=(255, 255, 255, 255), anchor="la")
        y += tf.size * 1.1
    y += H * .015
    for ln in subs:
        d.text((pad, y), ln, font=sf, fill=(235, 240, 255, 255), anchor="la")
        y += sf.size * 1.3
    if kode:
        txt = "KODE: " + kode
        kw = int(d.textlength(txt, font=kf)) + int(H * .09)
        ky = y + H * .025
        d.rounded_rectangle([pad, ky, pad + kw, ky + H * .095], radius=int(H * .03), outline=(255, 255, 255, 230), width=max(2, H // 150), fill=(255, 255, 255, 35))
        d.text((pad + kw / 2, ky + H * .0475), txt, font=kf, fill=(255, 255, 255, 255), anchor="mm")
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(min(W, H) * .06), fill=255)
    im.putalpha(m)
    return im


def make_service_banner(W, H):
    im = _grad(W, H, (30, 64, 175), (99, 102, 241), 1.0, .2)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([-W * .05, -H * .9, W * .30, H * .9], fill=(255, 255, 255, 25))
    d.ellipse([W * .70, H * .1, W * 1.1, H * 1.8], fill=(255, 255, 255, 22))
    d.text((W * .035, H * .30), "Belanja Aman & Nyaman", font=pil_font(H * .15), fill=(255, 255, 255, 255), anchor="lm")
    d.text((W * .035, H * .60), "di Bukuverse.com", font=pil_font(H * .15), fill=(255, 214, 90, 255), anchor="lm")
    d.text((W * .035, H * .84), "Ribuan judul buku, alat tulis & e-book pilihan", font=pil_font(H * .085, False), fill=(225, 232, 255, 255), anchor="lm")
    items = ["100% Original & Resmi", "Gratis Ongkir min. Rp150.000", "Retur 7 Hari", "Bayar di Tempat (COD)"]
    for i, t in enumerate(items):
        cx, cy = W * .60, H * (.16 + i * .22)
        r = H * .075
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 196, 60, 255))
        d.line([(cx - r * .45, cy), (cx - r * .1, cy + r * .4), (cx + r * .5, cy - r * .4)], fill=(80, 45, 0, 255), width=max(3, int(H * .018)))
        tw = int(d.textlength(t, font=pil_font(H * .105)))
        d.rounded_rectangle([cx + r * 1.4, cy - H * .075, cx + r * 1.4 + tw + H * .14, cy + H * .075], radius=int(H * .075), fill=(255, 255, 255, 40))
        d.text((cx + r * 1.4 + H * .07, cy), t, font=pil_font(H * .105), fill=(255, 255, 255, 255), anchor="lm")
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(H * .12), fill=255)
    im.putalpha(m)
    return im


def make_digital_banner(W, H, covers=()):
    im = _grad(W, H, (255, 247, 222), (255, 222, 150), 1.0, .3)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.ellipse([W * .55, -H * .6, W * 1.1, H * .9], fill=(255, 255, 255, 90))
    im = im.convert("RGBA")
    if covers:
        fan_covers(im, list(covers)[:3], W * .78, H * .52, H * .80, spread=H * .40)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    d.text((W * .05, H * .30), "Bukuverse Digital", font=pil_font(H * .17), fill=(150, 98, 8, 255), anchor="lm")
    d.text((W * .05, H * .52), "Inspirasi di Ujung Jari", font=pil_font(H * .085, False), fill=(60, 40, 10, 255), anchor="lm")
    d.rounded_rectangle([W * .05, H * .66, W * .05 + H * .60, H * .66 + H * .15], radius=int(H * .075), fill=(150, 98, 8, 255))
    d.text((W * .05 + H * .30, H * .66 + H * .075), "Akses  →", font=pil_font(H * .075), fill=(255, 255, 255, 255), anchor="mm")
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(H * .10), fill=255)
    im.putalpha(m)
    return im


def make_po_card(b, W, H):
    ico, kind, (c1, c2) = style_for(b["kategori"])
    d1 = tuple(int(c * .45) for c in c1)
    d2 = tuple(int(c * .65) for c in c2)
    im = _grad(W, H, d1, d2, 1.0, .5)
    fan_covers(im, [b], W * .80, H * .52, H * .80, angles=(8,))
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    pad = int(W * .05)
    d.rounded_rectangle([pad, H * .08, pad + H * .62, H * .08 + H * .11], radius=int(H * .03), fill=(59, 130, 246, 255))
    d.text((pad + H * .31, H * .135), "Pre Order", font=pil_font(H * .065), fill=(255, 255, 255, 255), anchor="mm")
    d.text((pad, H * .24), "Dapatkan bonus eksklusif", font=pil_font(H * .06, False), fill=(235, 240, 255, 255), anchor="la")
    maxw = W * .58
    for sz in (.13, .115, .10, .088, .077, .067, .058):
        tf = pil_font(H * sz)
        lines = wrap_text(d, b["judul"].upper(), tf, maxw)
        if len(lines) * tf.size * 1.08 <= H * .39 and all(d.textlength(x, font=tf) <= maxw for x in lines):
            break
    y = H * .33
    for ln in lines:
        d.text((pad, y), ln, font=tf, fill=(255, 255, 255, 255), anchor="la")
        y += tf.size * 1.08
    fin = int(b["harga"] * (100 - b["diskon"]) / 100)
    d.text((pad, H * .80), "Rp" + f"{fin:,}".replace(",", "."), font=pil_font(H * .10), fill=(255, 214, 90, 255), anchor="lm")
    foot = (b.get("po_tanggal") or "") + "  •  bonus hanya di Bukuverse"
    fz = H * .05
    while fz > 8 and d.textlength(foot, font=pil_font(fz, False)) > W - 2 * pad:
        fz -= 1
    d.text((pad, H * .92), foot, font=pil_font(fz, False), fill=(215, 222, 255, 255), anchor="lm")
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(H * .07), fill=255)
    im.putalpha(m)
    return im


def make_cat_tile(kat, covers, W, H):
    ico, kind, (c1, c2) = style_for(kat)
    im = _grad(W, H, tuple(int(c * .85) for c in c1), tuple(int(c * .7) for c in c2), 1.0, 1.0)
    if covers:
        fan_covers(im, list(covers)[:3], W * .5, H * .44, H * .70, angles=(-14, 3, 15), spread=W * .26)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    for y in range(int(H * .6), H):
        d.line([(0, y), (W, y)], fill=(8, 10, 32, int(220 * (y - H * .6) / (H * .4))))
    d.text((W * .06, H * .88), kat, font=pil_font(H * .10), fill=(255, 255, 255, 255), anchor="lm")
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, W - 1, H - 1], radius=int(H * .08), fill=255)
    im.putalpha(m)
    return im


def make_pub_logo(name, size=84):
    S = size * 3
    r = random.Random(sum(map(ord, name)))
    c1 = (r.randint(40, 200), r.randint(40, 160), r.randint(120, 255))
    c2 = (r.randint(80, 220), r.randint(20, 120), r.randint(120, 255))
    im = _grad(S, S, c1, c2)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    ini = "".join(w_[0] for w_ in name.split()[:2]).upper()
    d.text((S / 2, S / 2), ini, font=pil_font(S * .40, True, True), fill=(255, 255, 255, 255), anchor="mm")
    d.arc([S * .08, S * .08, S * .92, S * .92], 200, 340, fill=(255, 255, 255, 120), width=max(2, S // 40))
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).ellipse([0, 0, S - 1, S - 1], fill=255)
    im.putalpha(m)
    return im.resize((size, size), Image.LANCZOS)


def make_blog_img(seed, W, H):
    r = random.Random(seed * 31 + 7)
    pal = [((59, 80, 224), (124, 58, 237)), ((16, 140, 190), (16, 185, 129)), ((236, 72, 130), (245, 158, 11)),
           ((30, 41, 90), (99, 102, 241)), ((220, 90, 60), (245, 190, 60))]
    c1, c2 = pal[seed % len(pal)]
    im = _grad(W, H, c1, c2, 1.0, .6)
    im = im.convert("RGB")
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(7):
        x, y, rr = r.randint(0, W), r.randint(0, H), r.randint(int(H * .1), int(H * .45))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(255, 255, 255, r.randint(14, 34)))
    cols = [(255, 255, 255, 235), (255, 196, 60, 255), (255, 120, 140, 255), (120, 220, 255, 255)]
    x0, y0 = W * .5 - W * .11, H * .80
    for i in range(4):
        bw, bh = W * (.24 - i * .015), H * .13
        off = r.uniform(-W * .02, W * .02)
        d.rounded_rectangle([x0 + off, y0 - (i + 1) * bh, x0 + off + bw, y0 - i * bh - 3], radius=6, fill=cols[i % 4])
        d.rectangle([x0 + off + bw * .08, y0 - (i + 1) * bh + 6, x0 + off + bw * .12, y0 - i * bh - 9], fill=(0, 0, 0, 45))
    _star(d, W * .76, H * .25, H * .10, (255, 224, 120, 255))
    return im


def make_qr(size, seed):
    n = 29
    r = random.Random(seed)
    cell = max(3, size // (n + 2))
    im = Image.new("RGB", (cell * (n + 2), cell * (n + 2)), "white")
    d = ImageDraw.Draw(im)
    grid = [[r.random() < .5 for _ in range(n)] for _ in range(n)]
    for (ox, oy) in ((0, 0), (n - 7, 0), (0, n - 7)):
        for y in range(7):
            for x in range(7):
                edge = x in (0, 6) or y in (0, 6)
                core = 2 <= x <= 4 and 2 <= y <= 4
                grid[oy + y][ox + x] = edge or core
        for k in range(-1, 8):
            for (xx, yy) in ((ox + k, oy - 1), (ox + k, oy + 7), (ox - 1, oy + k), (ox + 7, oy + k)):
                if 0 <= xx < n and 0 <= yy < n:
                    grid[yy][xx] = False
    for y in range(n):
        for x in range(n):
            if grid[y][x]:
                d.rectangle([(x + 1) * cell, (y + 1) * cell, (x + 2) * cell - 1, (y + 2) * cell - 1], fill=(20, 24, 58))
    return im



# ================================================================== DATABASE
SHIP = [("Reguler (3-5 hari)", 18000), ("Express (1-2 hari)", 32000), ("Same Day (hari ini)", 45000)]
PAY = ["Transfer Bank BCA (VA)", "Transfer Bank Mandiri (VA)", "Transfer Bank BNI (VA)", "QRIS", "GoPay / OVO / DANA",
       "Kartu Kredit / Debit", "COD (Bayar di Tempat)"]
STATUS = ["Menunggu Pembayaran", "Dikemas", "Dikirim", "Selesai", "Dibatalkan"]
STATUS_COL = {"Menunggu Pembayaran": ("#B45309", "#FEF3D9"), "Dikemas": ("#1D4ED8", "#E0EAFF"), "Dikirim": ("#7C3AED", "#F1E8FF"),
              "Selesai": ("#047857", "#DDF8EC"), "Dibatalkan": ("#B91C1C", "#FDE8E8")}
SORTS = ["Terpopuler", "Terbaru", "Harga Terendah", "Harga Tertinggi", "Rating Tertinggi", "Diskon Terbesar"]
SORT_PILLS = [("Terpopuler", "Terpopuler", "trend", (219, 39, 119), (244, 114, 182)),
              ("Terbaru", "Terbaru", "clock", (2, 132, 199), (6, 182, 212)),
              ("Harga Terendah", "Termurah", "arrow-down", (5, 150, 105), (16, 185, 129)),
              ("Harga Tertinggi", "Termahal", "arrow-up", (217, 119, 6), (245, 158, 11)),
              ("Rating Tertinggi", "Rating", "star", (124, 58, 237), (168, 85, 247)),
              ("Diskon Terbesar", "Diskon", "percent", (225, 29, 72), (249, 115, 22))]
GUEST = "__tamu__"
LEVEL_ROLE = {"admin": "Administrator", "user": "Pelanggan"}

TITLES = {
    "Komik & Manga": [("Garuda Muda: Bangkitnya Sang Penjaga", "Raka Pratama"), ("Sekolah Para Pahlawan Vol. 3", "Dinda Kirana"),
                      ("Ninja Warung Kopi Vol. 1", "Bagus Santoso"), ("Samudra Merah: Kisah Bajak Laut Nusantara", "Laras Wening"),
                      ("Kucing Astronot Vol. 2", "Mira Handayani")],
    "Fiksi Romantis": [("Hujan di Ujung November", "Alya Safitri"), ("Surat untuk Senja", "Dimas Aryanto"),
                       ("Kopi, Kamu, dan Kenangan", "Nadia Puspita"), ("Menunggu di Stasiun Tua", "Rani Kusuma"),
                       ("Pelukan Terakhir di Bulan Juni", "Sekar Ayu")],
    "Fiksi Fantasi": [("Kerajaan Bayangan Lazuardi", "Aditya Wirawan"), ("Penyihir dari Lembah Kabut", "Citra Maheswari"),
                      ("Naga Terakhir Nusantara", "Bima Saputra"), ("Pedang Cahaya & Putri Bulan", "Kirana Dewi"),
                      ("Lonceng Dunia Cermin", "Galih Prakoso")],
    "Fiksi Sejarah": [("Sang Pewaris Majapahit", "Hendra Wibisono"), ("Surat dari Batavia 1825", "Maria Lestari"),
                      ("Laskar Pelabuhan Sunda Kelapa", "Taufik Ramadhan"), ("Putri dari Tanah Bugis", "Andi Fatimah"),
                      ("Api di Bukit Borobudur", "Wahyu Nugraha")],
    "Fiksi Misteri & Detektif": [("Pembunuhan di Hotel Cempaka", "Yoga Prasetya"), ("Jejak Terakhir di Kabut Dieng", "Sari Anggraini"),
                                 ("Detektif Senja & Kasus Lukisan Hilang", "Reza Mahendra"), ("Rahasia Rumah No. 13", "Intan Permata"),
                                 ("Kode Merah di Kereta Malam", "Fajar Hidayat")],
    "Bisnis & Keuangan": [("Rahasia Bisnis UMKM Naik Kelas", "Budi Santosa"), ("Investasi Saham untuk Pemula", "Clarissa Tan"),
                          ("Digital Marketing 2027", "Michael Hartono"), ("Keuangan Cerdas di Usia 20-an", "Nia Rahmawati"),
                          ("Strategi Startup Tanpa Drama", "Kevin Alamsyah")],
    "Teknologi & IT": [("Belajar Python dari Nol", "Eko Prasetyo"), ("Web Programming dengan JavaScript", "Dewi Anggraeni"),
                       ("Basis Data MySQL untuk Pemula", "Ahmad Fauzi"), ("Pengantar Kecerdasan Buatan", "Lukman Hakim"),
                       ("Keamanan Siber Praktis", "Sinta Maharani")],
    "Pengembangan Diri": [("Bangkit Walau Lelah", "Rendra Kusumo"), ("Seni Hidup Tenang", "Anjani Pertiwi"),
                          ("Kebiasaan Kecil, Hasil Besar", "Fadli Mahardika"), ("Berani Memulai Lagi", "Salsabila Rahma"),
                          ("Fokus: Kuasai Waktumu", "Dian Ardiansyah")],
    "Anak & Edukasi": [("Dongeng Seribu Bintang", "Ratna Dewanti"), ("Ensiklopedia Hewan Nusantara", "Tim Cendana"),
                       ("Belajar Berhitung Bersama Kiko", "Lina Marlina"), ("Petualangan Si Kecil di Hutan Kalimantan", "Arif Setiawan"),
                       ("Aku Suka Membaca: Seri Abjad", "Wulan Sari")],
    "Sains & Pengetahuan": [("Alam Semesta untuk Semua", "Darmawan Putra"), ("Misteri Samudra Dalam", "Hana Kartika"),
                            ("Tubuh Manusia: Keajaiban Kecil", "Prita Anindya"), ("Sejarah Singkat Energi", "Gunawan Adi"),
                            ("Fisika Itu Seru!", "Arman Siregar")],
}
ENGLISH = [("The Midnight Orchard", "Eleanor Whitfield", "Fiksi Fantasi"), ("Letters to a Quiet Sea", "Julian Hayes", "Fiksi Romantis"),
           ("The Glass Detective", "Marcus Bell", "Fiksi Misteri & Detektif"), ("Think Small, Win Big", "Olivia Grant", "Bisnis & Keuangan"),
           ("Python in Practice", "Daniel Cho", "Teknologi & IT"), ("A Brief Tour of the Cosmos", "Anna Reyes", "Sains & Pengetahuan")]
PRODUK = [("Notebook Hardcover A5 Dotted", "Alat Tulis", 45000), ("Set Pensil Warna 24 Warna", "Alat Tulis", 68000),
          ("Pulpen Gel Pastel Set 10", "Alat Tulis", 39000), ("Kertas Origami 50 Lembar 16x16", "Alat Tulis", 21000),
          ("Ransel Kampus Navy", "Tas", 189000), ("Tas Tote Kanvas Literasi", "Tas", 59000),
          ("Backpack Laptop 15 inci Grey", "Tas", 239000), ("Tas Selempang Urban Hitam", "Tas", 129000),
          ("Boneka Plush Beruang Putih", "Mainan", 49000), ("Puzzle Peta Indonesia 200 Pcs", "Mainan", 85000),
          ("Balok Susun Kayu 50 Pcs", "Mainan", 99000), ("Boneka Plush Jagung Ceria", "Mainan", 35000)]
PENERBIT = [("Aksara Nusa", "Penerbit fiksi sejarah dan sastra Indonesia kontemporer."),
            ("Mentari Pustaka", "Novel romantis, motivasi, dan buku pengembangan diri."),
            ("Lentera Ilmu", "Buku teknologi, sains, dan pengetahuan populer."),
            ("Garuda Komik", "Komik dan manga karya kreator lokal & internasional."),
            ("Bahtera Buku", "Fantasi, misteri, dan petualangan untuk semua usia."),
            ("Cendana Media", "Bisnis, keuangan, serta buku anak dan edukasi."),
            ("Kita Digital", "Penerbit e-book dan produk alat tulis Bukuverse Official.")]
PUB_OF = {"Komik & Manga": "Garuda Komik", "Fiksi Romantis": "Mentari Pustaka", "Fiksi Fantasi": "Bahtera Buku",
          "Fiksi Sejarah": "Aksara Nusa", "Fiksi Misteri & Detektif": "Bahtera Buku", "Bisnis & Keuangan": "Cendana Media",
          "Teknologi & IT": "Lentera Ilmu", "Pengembangan Diri": "Mentari Pustaka", "Anak & Edukasi": "Cendana Media",
          "Sains & Pengetahuan": "Lentera Ilmu"}
PRICE = {"Komik & Manga": (38000, 72000), "Fiksi Romantis": (69000, 98000), "Fiksi Fantasi": (79000, 125000),
         "Fiksi Sejarah": (75000, 115000), "Fiksi Misteri & Detektif": (72000, 105000), "Bisnis & Keuangan": (89000, 145000),
         "Teknologi & IT": (95000, 185000), "Pengembangan Diri": (68000, 99000), "Anak & Edukasi": (45000, 135000),
         "Sains & Pengetahuan": (85000, 160000)}
BLURB = {
    "Komik & Manga": "{j} menghadirkan petualangan seru penuh aksi dan humor dari {p}. Gambar dinamis, alur cepat, dan karakter yang mudah dicintai membuat setiap halaman sulit diletakkan.",
    "Fiksi Romantis": "Dalam {j}, {p} merangkai kisah cinta yang hangat, getir, dan manis sekaligus. Novel yang pas ditemani hujan, kopi, dan waktu luang di akhir pekan.",
    "Fiksi Fantasi": "{j} membawa pembaca menjelajah dunia sihir, kerajaan kuno, dan makhluk legendaris ciptaan {p}. Petualangan epik dengan dunia yang detail dan plot yang tak terduga.",
    "Fiksi Sejarah": "{p} meramu fakta sejarah dan imajinasi dalam {j}. Menyusuri masa lalu Nusantara lewat tokoh-tokoh yang hidup, konflik yang tajam, dan latar yang terasa nyata.",
    "Fiksi Misteri & Detektif": "{j} adalah teka-teki berlapis karya {p}. Setiap petunjuk membawa kejutan baru, dan pelakunya hampir mustahil ditebak sampai halaman terakhir.",
    "Bisnis & Keuangan": "{j} oleh {p} mengupas strategi praktis, studi kasus nyata, dan langkah-langkah yang bisa langsung diterapkan untuk bisnis dan keuangan Anda.",
    "Teknologi & IT": "{j} ditulis {p} dengan pendekatan bertahap, contoh kode yang jelas, dan latihan di setiap bab. Cocok untuk mahasiswa, pemula, maupun praktisi yang ingin menyegarkan ilmu.",
    "Pengembangan Diri": "Lewat {j}, {p} mengajak Anda mengenali diri, membangun kebiasaan baik, dan bangkit lebih kuat. Ringan dibaca, dalam maknanya.",
    "Anak & Edukasi": "{j} karya {p} dirancang dengan ilustrasi berwarna dan bahasa sederhana agar anak belajar sambil bermain. Cocok dibacakan bersama orang tua.",
    "Sains & Pengetahuan": "{p} menjelaskan hal-hal rumit dalam {j} dengan bahasa populer, analogi sehari-hari, dan fakta menakjubkan yang memantik rasa ingin tahu.",
}
PO_TGL = ["14 - 31 Desember 2026", "4 - 20 Desember 2026", "28 November - 18 Desember 2026", "20 - 31 Desember 2026"]

BLOGS = [
    ("5 Buku Fantasi yang Wajib Masuk Rak Bukumu Akhir Tahun", "Libur panjang paling pas ditemani dunia sihir dan naga. Ini lima fantasi pilihan editor.", "Fantasi",
     "Akhir tahun adalah waktu terbaik untuk melarikan diri ke dunia lain. Dari kerajaan bayangan sampai naga terakhir Nusantara, lima buku ini menawarkan petualangan yang sulit dilupakan.\n\nMulailah dari seri yang dunianya paling kaya, lalu lanjutkan ke kisah mandiri yang lebih ringkas. Siapkan teh hangat dan matikan notifikasi ponsel Anda.\n\nTemukan semuanya di kategori Fiksi Fantasi, dan manfaatkan kode voucher AKHIRTAHUN untuk potongan tambahan."),
    ("Cara Membangun Kebiasaan Membaca 20 Menit Sehari", "Tidak perlu target ratusan halaman. Mulai dari 20 menit dan biarkan kebiasaan itu tumbuh.", "Tips",
     "Kunci kebiasaan membaca bukan kemauan yang besar, melainkan pemicu yang jelas. Letakkan buku di meja makan atau samping tempat tidur agar selalu terlihat.\n\nPilih bacaan yang benar-benar Anda sukai. Jika sebuah buku terasa berat, berhenti dan ganti dengan yang lain, tanpa rasa bersalah.\n\nCatat buku yang selesai dibaca. Daftar kecil itu akan menjadi motivasi yang nyata."),
    ("Rekomendasi Buku Pengembangan Diri untuk Memulai 2027", "Tahun baru, kebiasaan baru. Buku-buku ini membantu Anda menata fokus dan energi.", "Rekomendasi",
     "Resolusi sering gagal karena terlalu besar. Buku pengembangan diri yang baik membantu memecahnya menjadi langkah kecil yang konsisten.\n\nKami memilih bacaan tentang fokus, rutinitas, dan keberanian memulai lagi, semuanya dengan bahasa yang ringan dan contoh yang dekat dengan keseharian.\n\nCek kategori Pengembangan Diri untuk harga spesial akhir tahun."),
    ("Belajar Pemrograman Mulai dari Mana? Panduan Buku untuk Pemula", "Python, JavaScript, atau basis data dulu? Ini urutan belajar yang disarankan.", "Teknologi",
     "Bagi pemula, Python adalah pintu masuk yang ramah karena sintaksnya sederhana. Setelah itu, JavaScript membuka jalan ke pengembangan web.\n\nJangan lupakan basis data. Hampir semua aplikasi nyata menyimpan data, dan memahami SQL akan membuat Anda jauh lebih siap bekerja.\n\nKoleksi buku IT kami tersedia dalam versi cetak maupun e-book."),
    ("Hadiah Natal & Tahun Baru: Ide Kado untuk Pencinta Buku", "Bingung memilih kado? Buku, notebook cantik, dan tas kanvas selalu aman.", "Hadiah",
     "Kado terbaik adalah yang membuat penerimanya merasa dikenal. Untuk pencinta fiksi, pilih novel dari penulis favoritnya; untuk pelajar, sepaket alat tulis cantik.\n\nTambahkan kartu ucapan tulisan tangan agar hadiah terasa personal. Kami juga menyediakan pembungkus kado di halaman checkout.\n\nPesan sebelum 20 Desember agar tiba tepat waktu."),
    ("Mengenal E-Book: Kelebihan dan Tips Membaca di Ponsel", "Ribuan buku dalam satu genggaman. Begini cara membacanya dengan nyaman.", "Digital",
     "E-book tidak memakan tempat, bisa dibeli kapan saja, dan langsung dibaca setelah pembayaran. Cocok untuk Anda yang sering bepergian.\n\nAtur ukuran huruf dan kecerahan layar agar mata tidak cepat lelah. Mode gelap membantu membaca di malam hari.\n\nSemua e-book yang Anda beli tersimpan rapi di menu Pustaka Digital."),
]
EVENTS = [
    ("Lomba Mewarnai Online Kaligrafi", "7 Desember 2026 - 26 Januari 2027 | 00.00 - 23.59 WIB", "ONLINE", 39000, 500, 120,
     "Lomba mewarnai kaligrafi untuk semua umur. Unggah karya Anda dan menangkan hadiah buku."),
    ("BOOK TOUR: Hujan di Ujung November bersama Alya Safitri [PADANG]", "15 Desember 2026 | 16.00 - 18.00 WIB", "Bukuverse Padang", 0, 100, 95,
     "Bertemu langsung dengan penulis, sesi tanda tangan, dan diskusi proses kreatif."),
    ("BOOK TOUR: Hujan di Ujung November bersama Alya Safitri [JEMBER]", "18 Desember 2026 | 19.00 - 20.30 WIB", "Bukuverse Jember", 0, 100, 50,
     "Sesi bincang santai bersama penulis di Jember."),
    ("Workshop Menulis Cerpen untuk Pemula", "20 Desember 2026 | 13.00 - 15.00 WIB", "ONLINE (Zoom)", 25000, 150, 60,
     "Belajar struktur cerita, karakter, dan dialog dalam dua jam. Peserta mendapat e-sertifikat."),
    ("Bedah Buku: Belajar Python dari Nol", "27 Desember 2026 | 10.00 - 12.00 WIB", "Bukuverse Bandung", 0, 80, 30,
     "Bedah buku bersama penulis dan praktik singkat membuat program pertama Anda."),
]
TOKO = [("Bukuverse Grand Indonesia", "Jakarta", "Grand Indonesia Lt. 3, Jl. M.H. Thamrin No. 1", "10.00 - 22.00 WIB", "(021) 5550-1701"),
        ("Bukuverse Medan Centre", "Medan", "Jl. Gatot Subroto No. 88", "09.00 - 21.00 WIB", "(061) 5550-1702"),
        ("Bukuverse Dago", "Bandung", "Jl. Ir. H. Juanda No. 120", "09.00 - 21.00 WIB", "(022) 5550-1703"),
        ("Bukuverse Tunjungan", "Surabaya", "Tunjungan Plaza 4 Lt. 2", "10.00 - 22.00 WIB", "(031) 5550-1704"),
        ("Bukuverse Padang", "Padang", "Jl. Khatib Sulaiman No. 21", "09.00 - 20.00 WIB", "(0751) 555-1705"),
        ("Bukuverse Panakkukang", "Makassar", "Mal Panakkukang Lt. 1", "10.00 - 22.00 WIB", "(0411) 555-1706")]
VOUCHERS = [("AKHIRTAHUN", "Diskon 15% (maks. Rp50.000) min. belanja Rp100.000", "persen", 15, 100000, 50000),
            ("ONGKIRGRATIS", "Gratis ongkir (maks. Rp32.000) min. belanja Rp150.000", "ongkir", 32000, 150000, 32000),
            ("EBOOK30", "Potongan Rp30.000 min. belanja Rp100.000", "nominal", 30000, 100000, 30000),
            ("BUKUBARU", "Diskon 10% (maks. Rp25.000) min. belanja Rp50.000", "persen", 10, 50000, 25000),
            ("PUSTAKA20", "Potongan Rp20.000 min. belanja Rp200.000", "nominal", 20000, 200000, 20000)]
PROMOS = [("Year End Sale", "Diskon hingga 70% - Akhir Tahun, Penuh Makna", "Special Drop", "#2F54EB", "#7C3AED", "AKHIRTAHUN"),
          ("Alat Tulis Special Offer 15% OFF", "Notebook, pensil warna, pulpen & origami pilihan", "Special Offer", "#EC4899", "#F59E0B", "BUKUBARU"),
          ("Cuma tambah Rp30.000 kamu bisa dapat E-Book", "Buku-buku pilihan versi digital, langsung baca", "Pustaka Digital", "#0EA5E9", "#6366F1", "EBOOK30"),
          ("Gratis Ongkir Se-Nusantara", "Belanja min. Rp150.000, kirim ke seluruh Indonesia", "Promo Ongkir", "#059669", "#2563EB", "ONGKIRGRATIS"),
          ("Pre-Order Spesial Akhir Tahun", "Bonus pin & bookmark eksklusif setiap pembelian", "Pre-Order", "#9333EA", "#DB2777", "PUSTAKA20")]
INFO = {
    "Tentang Kami": "Bukuverse adalah toko buku online yang berdiri dengan semangat #TumbuhBermakna. Kami menghadirkan ribuan judul buku, e-book, alat tulis, tas, dan mainan edukatif dengan harga bersahabat, dikirim ke seluruh Indonesia.\n\nVisi kami sederhana: membuat membaca terasa dekat, mudah, dan menyenangkan bagi semua orang.",
    "Berbelanja": "1. Cari buku lewat kolom pencarian atau kategori.\n2. Buka halaman detail, lalu klik Tambah ke Keranjang atau Beli Sekarang.\n3. Masuk ke akun Anda (atau daftar gratis).\n4. Isi alamat pengiriman, pilih kurir dan metode pembayaran.\n5. Selesaikan pembayaran, lalu pantau pesanan di menu Pesanan Saya.",
    "Pembayaran": "Kami menerima Transfer Bank (Virtual Account BCA, Mandiri, BNI), QRIS, dompet digital (GoPay/OVO/DANA), kartu kredit/debit, dan COD untuk produk fisik.\n\nPembayaran harus diselesaikan dalam 24 jam, jika tidak pesanan dibatalkan otomatis dan stok dikembalikan.",
    "Pengiriman": "Pilihan pengiriman: Reguler (3-5 hari), Express (1-2 hari), dan Same Day (khusus kota tertentu). Gratis ongkir untuk belanja minimal Rp150.000 dengan kode ONGKIRGRATIS.\n\nE-book tidak memerlukan pengiriman dan langsung tersedia di Pustaka Digital setelah pembayaran.",
    "Syarat & Ketentuan": "Dengan berbelanja di Bukuverse, Anda menyetujui bahwa data yang diberikan adalah benar. Harga dan stok dapat berubah sewaktu-waktu. Retur diterima maksimal 7 hari setelah barang diterima untuk produk cacat atau salah kirim. E-book tidak dapat dikembalikan setelah dibuka.",
    "Kebijakan Privasi": "Kami hanya menyimpan data yang diperlukan untuk memproses pesanan: nama, kontak, dan alamat. Kata sandi disimpan terenkripsi (PBKDF2). Data Anda tidak dijual kepada pihak ketiga.",
    "Kerja Sama": "Tertarik menjadi penerbit mitra, afiliasi, atau menggelar acara bersama kami? Kirim proposal singkat lewat menu Hubungi Kami dengan subjek 'Kerja Sama'. Tim kami akan menanggapi dalam 3 hari kerja.",
}


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


def now_s():
    return dt.datetime.now().isoformat(timespec="seconds")


class DB:
    DEF_SET = {"toko": "Bukuverse", "alamat": "Jl. Literasi No. 17, Jakarta Selatan", "telp": "(021) 5550-1717",
               "email": "halo@bukuverse.id", "jam": "Setiap hari 08.00 - 21.00 WIB", "gratis_ongkir": "150000"}

    def __init__(s, path=DB_PATH):
        s.path = path
        s.c = sqlite3.connect(path)
        s.c.row_factory = sqlite3.Row
        s.c.executescript("""
        CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, salt TEXT, pw TEXT, nama TEXT, role TEXT,
            email TEXT DEFAULT '', hp TEXT DEFAULT '', alamat TEXT DEFAULT '', kota TEXT DEFAULT '', dibuat TEXT);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS kategori(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT UNIQUE, ikon TEXT, grup TEXT);
        CREATE TABLE IF NOT EXISTS penerbit(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT UNIQUE, deskripsi TEXT);
        CREATE TABLE IF NOT EXISTS buku(id INTEGER PRIMARY KEY AUTOINCREMENT, kode TEXT UNIQUE, judul TEXT, penulis TEXT,
            penerbit_id INTEGER, kategori TEXT, tipe TEXT, bahasa TEXT, harga INTEGER, diskon INTEGER DEFAULT 0,
            stok INTEGER DEFAULT 0, terjual INTEGER DEFAULT 0, rating REAL DEFAULT 0, rating_n INTEGER DEFAULT 0,
            deskripsi TEXT, halaman INTEGER, tahun INTEGER, preorder INTEGER DEFAULT 0, po_tanggal TEXT DEFAULT '',
            cover TEXT DEFAULT '', aktif INTEGER DEFAULT 1, tgl TEXT);
        CREATE TABLE IF NOT EXISTS keranjang(owner TEXT, buku_id INTEGER, qty INTEGER, PRIMARY KEY(owner, buku_id));
        CREATE TABLE IF NOT EXISTS wishlist(user TEXT, buku_id INTEGER, PRIMARY KEY(user, buku_id));
        CREATE TABLE IF NOT EXISTS voucher(kode TEXT PRIMARY KEY, deskripsi TEXT, tipe TEXT, nilai INTEGER, min_belanja INTEGER,
            maks INTEGER, aktif INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS promo(id INTEGER PRIMARY KEY AUTOINCREMENT, judul TEXT, subjudul TEXT, badge TEXT,
            warna1 TEXT, warna2 TEXT, kode TEXT, aktif INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS pesanan(id INTEGER PRIMARY KEY AUTOINCREMENT, no TEXT UNIQUE, user TEXT, tgl TEXT,
            nama_penerima TEXT, hp TEXT, alamat TEXT, kota TEXT, kurir TEXT, ongkir INTEGER, subtotal INTEGER, diskon INTEGER,
            total INTEGER, metode TEXT, voucher TEXT, status TEXT, resi TEXT DEFAULT '', catatan TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS pesanan_item(id INTEGER PRIMARY KEY AUTOINCREMENT, pesanan_id INTEGER, buku_id INTEGER,
            judul TEXT, tipe TEXT, harga INTEGER, qty INTEGER, subtotal INTEGER);
        CREATE TABLE IF NOT EXISTS ulasan(id INTEGER PRIMARY KEY AUTOINCREMENT, buku_id INTEGER, user TEXT, rating INTEGER,
            teks TEXT, tgl TEXT);
        CREATE TABLE IF NOT EXISTS blog(id INTEGER PRIMARY KEY AUTOINCREMENT, judul TEXT, ringkasan TEXT, isi TEXT,
            kategori TEXT, tgl TEXT, penulis TEXT);
        CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY AUTOINCREMENT, judul TEXT, tanggal TEXT, lokasi TEXT,
            harga INTEGER, kuota INTEGER, peserta INTEGER DEFAULT 0, deskripsi TEXT);
        CREATE TABLE IF NOT EXISTS event_daftar(event_id INTEGER, user TEXT, PRIMARY KEY(event_id, user));
        CREATE TABLE IF NOT EXISTS toko(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, kota TEXT, alamat TEXT, jam TEXT, telp TEXT);
        CREATE TABLE IF NOT EXISTS pesan(id INTEGER PRIMARY KEY AUTOINCREMENT, nama TEXT, email TEXT, subjek TEXT, isi TEXT,
            tgl TEXT, dibaca INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS ix_buku_kat ON buku(kategori);
        CREATE INDEX IF NOT EXISTS ix_pes_tgl ON pesanan(tgl);
        CREATE INDEX IF NOT EXISTS ix_item_p ON pesanan_item(pesanan_id);
        """)
        s.rename_brand()
        for k, v in s.DEF_SET.items():
            s.q("INSERT OR IGNORE INTO settings VALUES(?,?)", (k, v))
        if not s.all("SELECT 1 FROM users"):
            s.add_user("admin", "admin123", "Administrator", "admin", email="admin@bukuverse.id")
            s.add_user("user", "user123", "Pengguna Demo", "user", email="user@contoh.com", hp="0812-0000-1111",
                       alamat="Jl. Melati No. 5, Kel. Sukamaju", kota="Jakarta")
        if not s.one("SELECT 1 AS x FROM buku"):
            s.seed()

    def rename_brand(s):
        """Ganti nama merek lama pada data yang sudah tersimpan."""
        olds = ("Pustaka" + "Loka", "Lemb" + "aria")
        with s.c:
            for t in [r[0] for r in s.c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]:
                for col in [r[1] for r in s.c.execute(f"PRAGMA table_info({t})") if r[2].upper() == "TEXT"]:
                    pairs = [p for old in olds for p in ((old, APP_NAME), ("@" + old.lower() + ".id", "@" + APP_NAME.lower() + ".id"))]
                    for a, b in pairs:
                        s.c.execute(f"UPDATE OR IGNORE {t} SET {col}=REPLACE({col}, ?, ?) WHERE instr({col}, ?)>0", (a, b, a))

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

    def settings(s):
        d = {r["k"]: r["v"] for r in s.all("SELECT * FROM settings")}
        for k, v in s.DEF_SET.items():
            d.setdefault(k, v)
        return d

    def set(s, k, v):
        s.q("INSERT OR REPLACE INTO settings VALUES(?,?)", (k, str(v)))

    # ---- akun
    def login(s, u, p):
        r = s.one("SELECT * FROM users WHERE username=?", (u.strip(),))
        if r and secrets.compare_digest(r["pw"], hash_pw(p, r["salt"])):
            return r
        return None

    def add_user(s, username, pw, nama, role="user", email="", hp="", alamat="", kota=""):
        salt = secrets.token_hex(16)
        s.q("INSERT INTO users(username,salt,pw,nama,role,email,hp,alamat,kota,dibuat) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (username.strip(), salt, hash_pw(pw, salt), nama.strip(), role, email, hp, alamat, kota, now_s()))

    def change_pw(s, user, new):
        salt = secrets.token_hex(16)
        s.q("UPDATE users SET salt=?, pw=? WHERE username=?", (salt, hash_pw(new, salt), user))

    def get_user(s, u):
        return s.one("SELECT * FROM users WHERE username=?", (u,))

    def update_profile(s, u, nama, email, hp, alamat, kota):
        s.q("UPDATE users SET nama=?, email=?, hp=?, alamat=?, kota=? WHERE username=?", (nama, email, hp, alamat, kota, u))

    def del_user(s, u):
        s.q("DELETE FROM users WHERE username=?", (u,))

    # ---- katalog
    def books(s, q="", kategori=None, tipe=None, bahasa=None, penerbit=None, preorder=None, sale=False, new=False,
              sort="Terpopuler", pmin=None, pmax=None, stok=False, limit=None, aktif=True, ids=None, exclude=None, offset=0):
        w, p = ["1=1"], []
        if aktif:
            w.append("b.aktif=1")
        for tok in (q or "").split():
            w.append("(b.judul LIKE ? OR b.penulis LIKE ? OR b.kode LIKE ? OR b.kategori LIKE ? OR pb.nama LIKE ?)")
            p += [f"%{tok}%"] * 5
        if kategori:
            if kategori.endswith("*"):
                w.append("b.kategori LIKE ?")
                p.append(kategori[:-1] + "%")
            else:
                w.append("b.kategori=?")
                p.append(kategori)
        if tipe:
            w.append("b.tipe=?")
            p.append(tipe)
        if bahasa:
            w.append("b.bahasa=?")
            p.append(bahasa)
        if penerbit:
            w.append("pb.nama=?")
            p.append(penerbit)
        if preorder:
            w.append("b.preorder=1")
        if sale:
            w.append("b.diskon>0")
        if new:
            w.append("b.tgl>=?")
            p.append((dt.date.today() - dt.timedelta(days=75)).isoformat())
        if stok:
            w.append("b.stok>0")
        if pmin:
            w.append("b.harga*(100-b.diskon)/100.0>=?")
            p.append(pmin)
        if pmax:
            w.append("b.harga*(100-b.diskon)/100.0<=?")
            p.append(pmax)
        if ids is not None:
            if not ids:
                return []
            w.append("b.id IN (%s)" % ",".join("?" * len(ids)))
            p += list(ids)
        if exclude:
            w.append("b.id<>?")
            p.append(exclude)
        order = {"Terpopuler": "b.terjual DESC", "Terbaru": "b.tgl DESC, b.id DESC", "Harga Terendah": "final ASC",
                 "Harga Tertinggi": "final DESC", "Rating Tertinggi": "b.rating DESC, b.rating_n DESC",
                 "Diskon Terbesar": "b.diskon DESC, b.terjual DESC", "Judul": "b.judul ASC", "ID": "b.id DESC"}.get(sort, "b.terjual DESC")
        sql = ("SELECT b.*, COALESCE(pb.nama,'') AS penerbit, CAST(ROUND(b.harga*(100-b.diskon)/100.0) AS INTEGER) AS final "
               "FROM buku b LEFT JOIN penerbit pb ON pb.id=b.penerbit_id WHERE " + " AND ".join(w) + " ORDER BY " + order)
        if limit:
            sql += f" LIMIT {int(limit)} OFFSET {int(offset)}"
        return s.all(sql, p)

    def count_books(s, **kw):
        kw.pop("limit", None)
        kw.pop("offset", None)
        return len(s.books(**kw))

    def book(s, id_):
        r = s.books(ids=[id_], aktif=False)
        return r[0] if r else None

    def categories(s):
        return s.all("SELECT * FROM kategori ORDER BY grup, nama")

    def publishers(s):
        return s.all("SELECT * FROM penerbit ORDER BY nama")

    def pub_id(s, nama):
        r = s.one("SELECT id FROM penerbit WHERE nama=?", (nama,))
        return r["id"] if r else None

    def next_kode(s, tipe):
        n = (s.one("SELECT COUNT(*) AS n FROM buku")["n"] or 0) + 1
        while True:
            k = ("978-623-%05d-%d" % (n, n % 10)) if tipe in ("Buku", "E-Book") else "PL-%s-%04d" % (tipe[:3].upper(), n)
            if not s.one("SELECT 1 AS x FROM buku WHERE kode=?", (k,)):
                return k
            n += 1

    def upsert_book(s, d, id_=None):
        cols = ["kode", "judul", "penulis", "penerbit_id", "kategori", "tipe", "bahasa", "harga", "diskon", "stok", "deskripsi",
                "halaman", "tahun", "preorder", "po_tanggal", "cover", "aktif"]
        if id_:
            s.q("UPDATE buku SET " + ",".join(f"{c}=?" for c in cols) + " WHERE id=?", [d[c] for c in cols] + [id_])
            return id_
        cur = s.q("INSERT INTO buku(" + ",".join(cols) + ",tgl) VALUES(" + ",".join("?" * (len(cols) + 1)) + ")",
                  [d[c] for c in cols] + [dt.date.today().isoformat()])
        return cur.lastrowid

    def delete_book(s, id_):
        if s.one("SELECT 1 AS x FROM pesanan_item WHERE buku_id=?", (id_,)):
            s.q("UPDATE buku SET aktif=0 WHERE id=?", (id_,))
            return "arsip"
        s.q("DELETE FROM buku WHERE id=?", (id_,))
        s.q("DELETE FROM keranjang WHERE buku_id=?", (id_,))
        s.q("DELETE FROM wishlist WHERE buku_id=?", (id_,))
        return "hapus"

    def add_stock(s, id_, n):
        s.q("UPDATE buku SET stok=MAX(0, stok+?) WHERE id=?", (n, id_))

    def low_stock(s, n=5):
        return s.all("SELECT * FROM buku WHERE aktif=1 AND tipe<>'E-Book' AND stok<=? ORDER BY stok", (n,))

    # ---- keranjang & wishlist
    def cart(s, owner):
        return s.all("SELECT k.qty, b.*, COALESCE(pb.nama,'') AS penerbit, "
                     "CAST(ROUND(b.harga*(100-b.diskon)/100.0) AS INTEGER) AS final "
                     "FROM keranjang k JOIN buku b ON b.id=k.buku_id LEFT JOIN penerbit pb ON pb.id=b.penerbit_id "
                     "WHERE k.owner=? AND b.aktif=1 ORDER BY k.rowid", (owner,))

    def cart_count(s, owner):
        r = s.one("SELECT COALESCE(SUM(qty),0) AS n FROM keranjang WHERE owner=?", (owner,))
        return int(r["n"])

    def cart_add(s, owner, id_, qty=1):
        b = s.book(id_)
        cur = s.one("SELECT qty FROM keranjang WHERE owner=? AND buku_id=?", (owner, id_))
        new = (cur["qty"] if cur else 0) + qty
        if b["tipe"] == "E-Book":
            new = 1
        elif new > b["stok"]:
            raise ValueError(f"Stok tersisa hanya {b['stok']} buah.")
        s.q("INSERT OR REPLACE INTO keranjang VALUES(?,?,?)", (owner, id_, new))

    def cart_set(s, owner, id_, qty):
        b = s.book(id_)
        if qty <= 0:
            return s.q("DELETE FROM keranjang WHERE owner=? AND buku_id=?", (owner, id_))
        if b["tipe"] == "E-Book":
            qty = 1
        elif qty > b["stok"]:
            raise ValueError(f"Stok tersisa hanya {b['stok']} buah.")
        s.q("UPDATE keranjang SET qty=? WHERE owner=? AND buku_id=?", (qty, owner, id_))

    def cart_del(s, owner, id_):
        s.q("DELETE FROM keranjang WHERE owner=? AND buku_id=?", (owner, id_))

    def cart_clear(s, owner):
        s.q("DELETE FROM keranjang WHERE owner=?", (owner,))

    def cart_merge(s, src, dst):
        for r in s.all("SELECT * FROM keranjang WHERE owner=?", (src,)):
            try:
                s.cart_add(dst, r["buku_id"], r["qty"])
            except Exception:
                pass
        s.cart_clear(src)

    def wish_has(s, user, id_):
        return bool(s.one("SELECT 1 AS x FROM wishlist WHERE user=? AND buku_id=?", (user, id_)))

    def wish_toggle(s, user, id_):
        if s.wish_has(user, id_):
            s.q("DELETE FROM wishlist WHERE user=? AND buku_id=?", (user, id_))
            return False
        s.q("INSERT INTO wishlist VALUES(?,?)", (user, id_))
        return True

    def wish_ids(s, user):
        return [r["buku_id"] for r in s.all("SELECT buku_id FROM wishlist WHERE user=?", (user,))]

    # ---- voucher
    def check_voucher(s, kode, subtotal, ongkir):
        v = s.one("SELECT * FROM voucher WHERE kode=? AND aktif=1", ((kode or "").strip().upper(),))
        if not v:
            return {"ok": False, "msg": "Kode voucher tidak ditemukan / tidak aktif.", "diskon": 0, "ongkir": 0}
        if subtotal < v["min_belanja"]:
            return {"ok": False, "msg": f"Minimal belanja {rp(v['min_belanja'])} untuk voucher ini.", "diskon": 0, "ongkir": 0}
        if v["tipe"] == "persen":
            d = min(int(subtotal * v["nilai"] / 100), v["maks"] or 10 ** 9)
            return {"ok": True, "msg": f"Voucher dipakai: hemat {rp(d)}", "diskon": d, "ongkir": 0}
        if v["tipe"] == "nominal":
            return {"ok": True, "msg": f"Voucher dipakai: hemat {rp(v['nilai'])}", "diskon": min(v["nilai"], subtotal), "ongkir": 0}
        o = min(ongkir, v["maks"] or ongkir)
        return {"ok": True, "msg": f"Voucher dipakai: ongkir hemat {rp(o)}", "diskon": 0, "ongkir": o}

    # ---- pesanan
    def next_no(s, now):
        n = s.one("SELECT COUNT(*) AS n FROM pesanan WHERE tgl>=?", (now.strftime("%Y-%m-%d"),))["n"] + 1
        while True:
            no = f"PL{now:%y%m%d}{n:04d}"
            if not s.one("SELECT 1 AS x FROM pesanan WHERE no=?", (no,)):
                return no
            n += 1

    def create_order(s, user, items, info, kurir, ongkir, metode, voucher, diskon, status):
        for it in items:
            b = s.book(it["id"])
            if it["tipe"] != "E-Book" and b["stok"] < it["qty"]:
                raise ValueError(f"Stok '{b['judul']}' tidak cukup (tersisa {b['stok']}).")
        now = dt.datetime.now()
        sub = sum(i["final"] * i["qty"] for i in items)
        total = max(0, sub - diskon + ongkir)
        cur = s.q("INSERT INTO pesanan(no,user,tgl,nama_penerima,hp,alamat,kota,kurir,ongkir,subtotal,diskon,total,metode,voucher,status) "
                  "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (s.next_no(now), user, now.isoformat(timespec="seconds"), info["nama"], info["hp"], info["alamat"], info["kota"],
                   kurir, ongkir, sub, diskon, total, metode, voucher or "", status))
        pid = cur.lastrowid
        for it in items:
            s.c.execute("INSERT INTO pesanan_item(pesanan_id,buku_id,judul,tipe,harga,qty,subtotal) VALUES(?,?,?,?,?,?,?)",
                        (pid, it["id"], it["judul"], it["tipe"], it["final"], it["qty"], it["final"] * it["qty"]))
            if it["tipe"] != "E-Book":
                s.c.execute("UPDATE buku SET stok=stok-? WHERE id=?", (it["qty"], it["id"]))
            s.c.execute("UPDATE buku SET terjual=terjual+? WHERE id=?", (it["qty"], it["id"]))
        s.c.commit()
        return pid

    def order(s, id_):
        o = s.one("SELECT * FROM pesanan WHERE id=?", (id_,))
        if o:
            o["items"] = s.all("SELECT pi.*, b.cover, b.kategori, b.penulis, b.id AS bid, COALESCE(pb.nama,'') AS penerbit "
                               "FROM pesanan_item pi LEFT JOIN buku b ON b.id=pi.buku_id LEFT JOIN penerbit pb ON pb.id=b.penerbit_id "
                               "WHERE pi.pesanan_id=?", (id_,))
        return o

    def orders(s, user=None, status=None, q="", d1=None, d2=None):
        w, p = ["1=1"], []
        if user:
            w.append("user=?")
            p.append(user)
        if status and status != "Semua":
            w.append("status=?")
            p.append(status)
        if q:
            w.append("(no LIKE ? OR user LIKE ? OR nama_penerima LIKE ?)")
            p += [f"%{q}%"] * 3
        if d1:
            w.append("substr(tgl,1,10)>=?")
            p.append(str(d1))
        if d2:
            w.append("substr(tgl,1,10)<=?")
            p.append(str(d2))
        return s.all("SELECT * FROM pesanan WHERE " + " AND ".join(w) + " ORDER BY tgl DESC, id DESC", p)

    def set_status(s, id_, status, resi=None):
        if resi is not None:
            s.q("UPDATE pesanan SET status=?, resi=? WHERE id=?", (status, resi, id_))
        else:
            s.q("UPDATE pesanan SET status=? WHERE id=?", (status, id_))

    def cancel_order(s, id_):
        o = s.order(id_)
        if not o or o["status"] == "Dibatalkan":
            return
        for it in o["items"]:
            if it["tipe"] != "E-Book":
                s.c.execute("UPDATE buku SET stok=stok+? WHERE id=?", (it["qty"], it["buku_id"]))
            s.c.execute("UPDATE buku SET terjual=MAX(0,terjual-?) WHERE id=?", (it["qty"], it["buku_id"]))
        s.c.execute("UPDATE pesanan SET status='Dibatalkan' WHERE id=?", (id_,))
        s.c.commit()

    def owned_ebooks(s, user):
        return s.all("SELECT DISTINCT b.*, COALESCE(pb.nama,'') AS penerbit, CAST(ROUND(b.harga*(100-b.diskon)/100.0) AS INTEGER) AS final "
                     "FROM pesanan p JOIN pesanan_item pi ON pi.pesanan_id=p.id JOIN buku b ON b.id=pi.buku_id "
                     "LEFT JOIN penerbit pb ON pb.id=b.penerbit_id "
                     "WHERE p.user=? AND pi.tipe='E-Book' AND p.status IN ('Dikemas','Dikirim','Selesai')", (user,))

    def has_bought(s, user, id_):
        return bool(s.one("SELECT 1 AS x FROM pesanan p JOIN pesanan_item pi ON pi.pesanan_id=p.id "
                          "WHERE p.user=? AND pi.buku_id=? AND p.status='Selesai'", (user, id_)))

    # ---- ulasan
    def reviews(s, id_):
        return s.all("SELECT u.*, COALESCE(us.nama, u.user) AS nama FROM ulasan u LEFT JOIN users us ON us.username=u.user "
                     "WHERE buku_id=? ORDER BY id DESC", (id_,))

    def add_review(s, id_, user, rating, teks):
        s.c.execute("DELETE FROM ulasan WHERE buku_id=? AND user=?", (id_, user))
        s.c.execute("INSERT INTO ulasan(buku_id,user,rating,teks,tgl) VALUES(?,?,?,?,?)", (id_, user, rating, teks, now_s()))
        b = s.one("SELECT rating, rating_n FROM buku WHERE id=?", (id_,))
        n = b["rating_n"] + 1
        s.c.execute("UPDATE buku SET rating=?, rating_n=? WHERE id=?", (round((b["rating"] * b["rating_n"] + rating) / n, 1), n, id_))
        s.c.commit()

    # ---- event
    def event_count(s, id_):
        e = s.one("SELECT peserta FROM event WHERE id=?", (id_,))
        return (e["peserta"] if e else 0) + s.one("SELECT COUNT(*) AS n FROM event_daftar WHERE event_id=?", (id_,))["n"]

    def event_joined(s, id_, user):
        return bool(s.one("SELECT 1 AS x FROM event_daftar WHERE event_id=? AND user=?", (id_, user)))

    # ---- backup
    def backup(s, path):
        s.c.commit()
        shutil.copyfile(s.path, path)

    # ================================================================== SEED
    def seed(s):
        r = random.Random(2026)
        today = dt.date.today()
        for nama, ik in [(g, v[0]) for g, v in GENRES.items()]:
            s.q("INSERT OR IGNORE INTO kategori(nama,ikon,grup) VALUES(?,?,?)", (nama, ik, "Buku"))
        for nama, ik in (("Alat Tulis", "✏"), ("Tas", "🎒"), ("Mainan", "🧸")):
            s.q("INSERT OR IGNORE INTO kategori(nama,ikon,grup) VALUES(?,?,?)", (nama, ik, "Produk"))
        for n, d in PENERBIT:
            s.q("INSERT OR IGNORE INTO penerbit(nama,deskripsi) VALUES(?,?)", (n, d))
        pid = {n: s.pub_id(n) for n, _ in PENERBIT}
        rows, serial = [], 0

        def add(judul, penulis, kat, tipe, bahasa, harga, desc, pub, halaman, preorder=0, po="", base=None):
            nonlocal serial
            serial += 1
            terjual = int(r.random() ** 2.2 * 1900) + r.randint(8, 60)
            recent = r.random() < .22
            tgl = (today - dt.timedelta(days=r.randint(2, 45) if recent else r.randint(80, 500))).isoformat()
            kode = ("978-623-%05d-%d" % (10000 + serial * 37, serial % 10)) if tipe in ("Buku", "E-Book") else "PL-%s-%04d" % (tipe[:3].upper(), serial)
            rows.append((kode, judul, penulis, pid[pub], kat, tipe, bahasa, harga,
                         r.choice([0, 0, 10, 15, 20, 25, 25, 30, 40, 50, 60]) if tipe != "E-Book" else r.choice([0, 15, 20, 30]),
                         r.randint(6, 140) if tipe != "E-Book" else 9999, terjual, round(r.uniform(4.2, 5.0), 1),
                         max(3, terjual // 14), desc, halaman, r.choice([2023, 2024, 2025, 2026]), preorder, po, tgl))
        po_i = 0
        for kat, lst in TITLES.items():
            lo, hi = PRICE[kat]
            for i, (j, p) in enumerate(lst):
                harga = int(r.randint(lo, hi) / 500) * 500 + r.choice([0, 250, 750, 900 - 750])
                po = 1 if (kat in ("Fiksi Fantasi", "Komik & Manga", "Fiksi Romantis", "Teknologi & IT") and i == 0) else 0
                add(j, p, kat, "Buku", "Indonesia", harga, BLURB[kat].format(j=j, p=p), PUB_OF[kat],
                    r.randint(96, 420), po, PO_TGL[po_i % len(PO_TGL)] if po else "")
                po_i += po
        for j, p, kat in ENGLISH:
            lo, hi = PRICE[kat]
            add(j, p, kat, "Buku", "English", int(r.randint(lo + 30000, hi + 60000) / 1000) * 1000, BLURB[kat].format(j=j, p=p),
                PUB_OF[kat], r.randint(180, 420))
        for kat, lst in TITLES.items():                                   # versi e-book: judul pertama tiap kategori
            j, p = lst[1]
            lo, hi = PRICE[kat]
            add(j + " (E-Book)", p, kat, "E-Book", "Indonesia", int(r.randint(lo, hi) * .55 / 500) * 500,
                BLURB[kat].format(j=j, p=p) + " Versi digital: langsung bisa dibaca setelah pembayaran.", "Kita Digital", 0)
        for j, tipe, harga in PRODUK:
            desc = {"Alat Tulis": "Alat tulis berkualitas untuk catatan, belajar, dan berkarya. Bahan aman dan tahan lama.",
                    "Tas": "Tas ringan dan kuat dengan banyak kompartemen, nyaman dipakai kuliah maupun bepergian.",
                    "Mainan": "Mainan aman untuk anak, bahan lembut/kokoh dan mendukung kreativitas bermain."}[tipe]
            add(j, "Bukuverse Official", tipe, tipe, "Indonesia", harga, desc, "Kita Digital", 0)
        s.c.executemany("INSERT INTO buku(kode,judul,penulis,penerbit_id,kategori,tipe,bahasa,harga,diskon,stok,terjual,rating,rating_n,"
                        "deskripsi,halaman,tahun,preorder,po_tanggal,tgl) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        for i in (3, 17, 29):                                              # contoh stok menipis
            s.c.execute("UPDATE buku SET stok=? WHERE id=?", (r.randint(1, 4), i))
        s.c.commit()
        for v in VOUCHERS:
            s.q("INSERT OR IGNORE INTO voucher VALUES(?,?,?,?,?,?,1)", v)
        for pr in PROMOS:
            s.q("INSERT INTO promo(judul,subjudul,badge,warna1,warna2,kode) VALUES(?,?,?,?,?,?)", pr)
        for i, (j, rg, kt, isi) in enumerate(BLOGS):
            s.q("INSERT INTO blog(judul,ringkasan,isi,kategori,tgl,penulis) VALUES(?,?,?,?,?,?)",
                (j, rg, isi, kt, (today - dt.timedelta(days=i * 2)).isoformat(), "Redaksi Bukuverse"))
        for e in EVENTS:
            s.q("INSERT INTO event(judul,tanggal,lokasi,harga,kuota,peserta,deskripsi) VALUES(?,?,?,?,?,?,?)", e)
        for t in TOKO:
            s.q("INSERT INTO toko(nama,kota,alamat,jam,telp) VALUES(?,?,?,?,?)", t)
        for u, n, k in (("sari", "Sari Wulandari", "Bandung"), ("budi", "Budi Hartono", "Surabaya"), ("rina", "Rina Marlina", "Medan"),
                        ("andi", "Andi Pratama", "Makassar"), ("dewi", "Dewi Lestari", "Padang")):
            if not s.get_user(u):
                s.add_user(u, "user123", n, "user", email=f"{u}@contoh.com", hp="0812-3333-%04d" % r.randint(0, 9999),
                           alamat=f"Jl. Mawar No. {r.randint(1, 99)}", kota=k)
        s.seed_orders(110, r)

    def seed_orders(s, n, r=None):
        r = r or random.Random()
        users = [u["username"] for u in s.all("SELECT username FROM users WHERE role='user'")]
        bks = s.books(aktif=True)
        for _ in range(n):
            u = s.get_user(r.choice(users))
            days = int(r.random() ** 1.4 * 90)
            tgl = dt.datetime.now() - dt.timedelta(days=days, hours=r.randint(0, 20), minutes=r.randint(0, 59))
            items = r.sample(bks, r.randint(1, 3))
            sub, rows = 0, []
            for b in items:
                q_ = 1 if b["tipe"] == "E-Book" else r.randint(1, 2)
                sub += b["final"] * q_
                rows.append((b["id"], b["judul"], b["tipe"], b["final"], q_, b["final"] * q_))
            fisik = any(b["tipe"] != "E-Book" for b in items)
            ong = 0 if (not fisik or sub >= 150000) else r.choice([18000, 32000])
            st = "Selesai" if days > 6 else r.choice(["Selesai", "Dikirim", "Dikemas", "Menunggu Pembayaran"])
            if r.random() < .06:
                st = "Dibatalkan"
            cur = s.c.execute("INSERT INTO pesanan(no,user,tgl,nama_penerima,hp,alamat,kota,kurir,ongkir,subtotal,diskon,total,metode,voucher,status,resi) "
                              "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              ("PL%s%04d" % (tgl.strftime("%y%m%d"), r.randint(1000, 9999)) + str(r.randint(0, 9)), u["username"],
                               tgl.isoformat(timespec="seconds"), u["nama"], u["hp"], u["alamat"], u["kota"],
                               "Reguler (3-5 hari)" if fisik else "Digital", ong, sub, 0, sub + ong, r.choice(PAY), "", st,
                               "PLX%09d" % r.randint(0, 10 ** 9 - 1) if st in ("Dikirim", "Selesai") and fisik else ""))
            for it in rows:
                s.c.execute("INSERT INTO pesanan_item(pesanan_id,buku_id,judul,tipe,harga,qty,subtotal) VALUES(?,?,?,?,?,?,?)", (cur.lastrowid,) + it)
        s.c.commit()

    def reset_orders(s):
        s.q("DELETE FROM pesanan_item")
        s.q("DELETE FROM pesanan")


# ------------------------------------------------------------------ LAPORAN
def period_range(name, today=None):
    t = today or dt.date.today()
    if name == "7 Hari Terakhir":
        return t - dt.timedelta(days=6), t
    if name == "30 Hari Terakhir":
        return t - dt.timedelta(days=29), t
    if name == "90 Hari Terakhir":
        return t - dt.timedelta(days=89), t
    if name == "Bulan Ini":
        return t.replace(day=1), t
    if name == "Tahun Ini":
        return t.replace(month=1, day=1), t
    return t, t


def report_data(db, d1, d2):
    valid = "('Dikemas','Dikirim','Selesai')"
    orders = db.all(f"SELECT * FROM pesanan WHERE status IN {valid} AND substr(tgl,1,10)>=? AND substr(tgl,1,10)<=?", (str(d1), str(d2)))
    items = db.all("SELECT pi.*, b.kategori, p.tgl FROM pesanan_item pi JOIN pesanan p ON p.id=pi.pesanan_id "
                   "LEFT JOIN buku b ON b.id=pi.buku_id WHERE p.status IN " + valid +
                   " AND substr(p.tgl,1,10)>=? AND substr(p.tgl,1,10)<=?", (str(d1), str(d2)))
    idx = pd.date_range(d1, d2, freq="D")
    daily = pd.Series(0.0, index=idx)
    for o in orders:
        k = pd.Timestamp(o["tgl"][:10])
        if k in daily.index:
            daily[k] += o["total"]
    cat = pd.Series(dtype=float)
    top = pd.DataFrame(columns=["judul", "qty", "omzet", "kategori"])
    if items:
        df = pd.DataFrame(items)
        cat = df.groupby("kategori")["subtotal"].sum().sort_values(ascending=False)
        top = (df.groupby(["judul", "kategori"], as_index=False).agg(qty=("qty", "sum"), omzet=("subtotal", "sum"))
               .sort_values("qty", ascending=False))
    kpi = {"omzet": sum(o["total"] for o in orders), "jml": len(orders), "item": sum(i["qty"] for i in items),
           "pelanggan": len({o["user"] for o in orders}),
           "rata": (sum(o["total"] for o in orders) / len(orders)) if orders else 0}
    return {"kpi": kpi, "daily": daily, "cat": cat.head(6), "top": top, "orders": orders, "d1": d1, "d2": d2}



# ================================================================== KOMPONEN UI TOKO
_IMGC = {}


def rounded(im, r):
    im = im.convert("RGBA")
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r, fill=255)
    im.putalpha(m)
    return im


def cover_ctk(b, w, h, r=12):
    key = ("cv", b.get("id"), b.get("cover"), b.get("judul"), b.get("kategori"), b.get("tipe"), b.get("penulis"), w, h)
    if key not in _IMGC:
        _IMGC[key] = ctk.CTkImage(light_image=rounded(cover_pil(b), r), size=(w, h))
    return _IMGC[key]


def pil_ctk(key, maker, size):
    """Cache CTkImage dari PIL buatan `maker()`."""
    if key not in _IMGC:
        _IMGC[key] = ctk.CTkImage(light_image=maker(), size=size)
    return _IMGC[key]


def sold_fmt(n):
    n = int(n)
    if n >= 1000:
        return f"{n // 1000}rb+"
    if n >= 100:
        return f"{n // 100 * 100}+"
    return str(n)


def rating_txt(b):
    return "★ Baru" if not b.get("rating_n") else f"★ {b['rating']:.1f}"


def pbtn(master, text, cmd, kind="pri", **kw):
    st = {"pri": dict(fg_color=PRI, hover_color=PRI_D, text_color="white"),
          "out": dict(fg_color="transparent", border_width=2, border_color=PRI, hover_color=PRI_L, text_color=PRI),
          "soft": dict(fg_color=PRI_L, hover_color="#D5DCFB", text_color=PRI),
          "cta": dict(fg_color=AMBER, hover_color="#D98A0B", text_color="#3B2400"),
          "danger": dict(fg_color="#FDE8E8", hover_color="#FBCFCF", text_color="#B91C1C"),
          "dark": dict(fg_color=SIDE, hover_color=NAV_HOVER, text_color="white"),
          "ghost": dict(fg_color="transparent", hover_color=PRI_L, text_color=PRI)}[kind]
    kw.setdefault("height", 34)
    kw.setdefault("corner_radius", 10)
    kw.setdefault("font", F(12, True))
    icon = kw.pop("icon", None)
    st.update(kw)
    if icon:
        st["image"], st["compound"] = ctk_icon(icon, st.get("text_color", "white"), 16), "left"
    return ctk.CTkButton(master, text=text, command=cmd, **st)


def link_label(master, text, cmd, color=PRI, size=11, bold=False, **kw):
    lb = ctk.CTkLabel(master, text=text, text_color=color, font=F(size, bold), cursor="hand2", **kw)
    lb.bind("<Button-1>", lambda e: cmd())
    return lb


CAT_COLORS = ["#7C3AED", "#EC4899", "#F59E0B", "#10B981", "#3B82F6", "#EF4444", "#06B6D4", "#8B5CF6", "#F97316",
              "#14B8A6", "#D946EF", "#84CC16", "#0EA5E9", "#E11D48"]


def _lighten(hx, k=.88):
    return "#%02x%02x%02x" % tuple(int(int(hx[i:i + 2], 16) * (1 - k) + 255 * k) for i in (1, 3, 5))


def fit_win(win, w, h, minw=360, minh=360):
    """Ukuran jendela dibatasi agar muat di layar (termasuk laptop ber-scaling 125-150%) dan diposisikan di tengah."""
    sc = scale_of(win)
    SW, SH = win.winfo_screenwidth(), win.winfo_screenheight()
    w, h = int(min(w, SW / sc - 60)), int(min(h, SH / sc - 120))
    x, y = int(max(0, (SW - w * sc) / 2)), int(max(8, (SH - h * sc) / 2 - 24))
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(min(minw, w), min(minh, h))
    win.resizable(True, True)


def modal(win):
    """Jadikan jendela modal dengan aman (grab_set sering gagal bila jendela belum tampil)."""
    def go():
        try:
            win.lift()
            win.focus_force()
            win.grab_set()
        except Exception:
            pass
    win.after(200, go)


def logout_btn(master, cmd, text="Keluar", **kw):
    kw.setdefault("height", 36)
    kw.setdefault("width", 100)
    kw.setdefault("corner_radius", 18)
    return ctk.CTkButton(master, text=text, command=cmd, fg_color="#EF4444", hover_color="#DC2626", text_color="white",
                         font=F(12, True), image=ctk_icon("logout", "white", 16), compound="left", **kw)


def status_pill(master, status):
    fg, bg = STATUS_COL.get(status, ("#444", "#EEE"))
    return ctk.CTkLabel(master, text=status, text_color=fg, fg_color=bg, corner_radius=12, height=24, font=F(10, True), padx=12)


def stepper(master, value, on_change, lo=1, hi=99):
    """Pengatur jumlah: [-] n [+]. on_change(n) dipanggil setelah berubah."""
    fr = ctk.CTkFrame(master, fg_color="#F7F8FF", corner_radius=10, border_width=1, border_color=BORDER)
    st = {"v": value}
    lb = ctk.CTkLabel(fr, text=str(value), width=34, font=F(13, True), text_color=TEXT)

    def chg(d):
        n = max(lo, min(hi, st["v"] + d))
        if n == st["v"]:
            return
        st["v"] = n
        lb.configure(text=str(n))
        on_change(n)
    ctk.CTkButton(fr, text="−", width=30, height=30, corner_radius=8, fg_color="transparent", hover_color=PRI_L, text_color=PRI,
                  font=F(15, True), command=lambda: chg(-1)).pack(side="left", padx=(3, 0), pady=3)
    lb.pack(side="left")
    ctk.CTkButton(fr, text="+", width=30, height=30, corner_radius=8, fg_color="transparent", hover_color=PRI_L, text_color=PRI,
                  font=F(15, True), command=lambda: chg(1)).pack(side="left", padx=(0, 3), pady=3)
    fr.get = lambda: st["v"]
    return fr


class BookCard(ctk.CTkFrame):
    """Kartu produk gaya Gramedia: cover, badge diskon, hati wishlist, judul, harga coret, rating & terjual."""

    def __init__(s, st, master, b, w=176):
        super().__init__(master, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER, width=w)
        s.st, s.b, s.w = st, b, w
        iw = w - 20
        ih = int(iw * 440 / 300)
        im = ctk.CTkLabel(s, text="", image=cover_ctk(b, iw, ih), cursor="hand2")
        im.pack(padx=10, pady=(10, 6))
        im.bind("<Button-1>", lambda e: st.go("detail", id=b["id"]))
        art = cover_pil(b).convert("RGB")

        def under(x, y):
            """Warna sampul tepat di bawah label (koordinat kartu)."""
            px = min(art.width - 1, max(0, int((x - 10) / iw * art.width)))
            py = min(art.height - 1, max(0, int((y - 10) / ih * art.height)))
            return "#%02x%02x%02x" % art.getpixel((px, py))
        if b["diskon"]:
            ctk.CTkLabel(s, bg_color=under(37, 27), text=f"-{b['diskon']}%", width=42, height=22, corner_radius=11, fg_color=CORAL, text_color="white",
                         font=F(10, True)).place(x=16, y=16)
        tag = "E-BOOK" if b["tipe"] == "E-Book" else ("PRE-ORDER" if b["preorder"] else "")
        if tag:
            ctk.CTkLabel(s, bg_color=under(40, ih - 4), text=tag, height=20, corner_radius=10, fg_color=AMBER if tag == "E-BOOK" else ACC, text_color="#2B1A00" if tag == "E-BOOK" else "white",
                         font=F(9, True), padx=8).place(x=16, y=ih - 14)
        s.heart = ctk.CTkLabel(s, text="♥" if st.is_wished(b["id"]) else "♡", width=28, height=28, corner_radius=14, fg_color="white", bg_color=under(w - 30, 30),
                               text_color=CORAL, font=F(15, True), cursor="hand2")
        s.heart.place(x=w - 16, y=16, anchor="ne")
        s.heart.bind("<Button-1>", lambda e: s.toggle())
        tt = ctk.CTkLabel(s, text=short(b["judul"], 44), font=F(11, True), text_color=TEXT, wraplength=iw, justify="left",
                          anchor="nw", height=36, cursor="hand2")
        tt.pack(fill="x", padx=12)
        tt.bind("<Button-1>", lambda e: st.go("detail", id=b["id"]))
        ctk.CTkLabel(s, text=short(b["penulis"], 28), font=F(10), text_color=MUTED, anchor="w").pack(fill="x", padx=12)
        pr = ctk.CTkFrame(s, fg_color="transparent")
        pr.pack(fill="x", padx=12, pady=(4, 0))
        ctk.CTkLabel(pr, text=rp(b["final"]), font=F(13, True), text_color=PRI_D).pack(side="left")
        if b["diskon"]:
            ctk.CTkLabel(pr, text=rp(b["harga"]), font=ctk.CTkFont(family="Segoe UI", size=10, overstrike=True),
                         text_color=MUTED).pack(side="left", padx=(6, 0))
        ctk.CTkLabel(s, text=f"{rating_txt(b)}  •  {sold_fmt(b['terjual'])} terjual", font=F(10), text_color="#B45309",
                     anchor="w").pack(fill="x", padx=12, pady=(2, 6))
        habis = b["tipe"] != "E-Book" and b["stok"] <= 0
        pbtn(s, "Habis" if habis else ("Pre-Order" if b["preorder"] else "+ Keranjang"),
             (lambda: None) if habis else (lambda: st.add_cart(b["id"])), "soft", height=30, width=iw,
             state="disabled" if habis else "normal", font=F(11, True)).pack(padx=10, pady=(0, 10))

    def toggle(s):
        on = s.st.toggle_wish(s.b["id"])
        if on is not None:
            s.heart.configure(text="♥" if on else "♡")


class HRow(ctk.CTkFrame):
    """Baris kartu horizontal dengan panah kiri/kanan; jumlah kartu menyesuaikan lebar jendela."""

    def __init__(s, st, master, items, cw=176):
        super().__init__(master, fg_color="transparent")
        s.st, s.items, s.cw, s.off, s.n = st, items, cw, 0, 0
        s.grid_columnconfigure(1, weight=1)
        kw = dict(width=36, height=36, corner_radius=18, fg_color=CARD, text_color=PRI, hover_color=PRI_L, border_width=1,
                  border_color=BORDER, font=F(18, True))
        s.lb = ctk.CTkButton(s, text="‹", command=lambda: s.move(-1), **kw)
        s.rb = ctk.CTkButton(s, text="›", command=lambda: s.move(1), **kw)
        s.box = ctk.CTkFrame(s, fg_color="transparent")
        s.box.grid(row=0, column=1, sticky="ew")
        s.box.bind("<Configure>", s._conf, add="+")

    def _conf(s, e):
        if e.width < 120:
            return
        n = max(1, int(e.width / scale_of(s)) // (s.cw + 14))
        if n != s.n:
            s.n = n
            s.off = min(s.off, max(0, len(s.items) - n))
            s.render()

    def move(s, d):
        s.off = max(0, min(max(0, len(s.items) - s.n), s.off + d * max(1, s.n - 1)))
        s.render()

    def render(s):
        for w in s.box.winfo_children():
            w.destroy()
        for b in s.items[s.off:s.off + s.n]:
            BookCard(s.st, s.box, b, s.cw).pack(side="left", padx=5, expand=True, anchor="n")
        more = len(s.items) > s.n
        if more:
            s.lb.grid(row=0, column=0, padx=(0, 6))
            s.rb.grid(row=0, column=2, padx=(6, 0))
        else:
            s.lb.grid_forget()
            s.rb.grid_forget()
        s.lb.configure(state="normal" if s.off > 0 else "disabled")
        s.rb.configure(state="normal" if s.off + s.n < len(s.items) else "disabled")


MENU_CHIPS = [("sparkle", "New Arrival", dict(new=True, sort="Terbaru", nav="new")),
              ("comic", "Komik", dict(kategori="Komik & Manga")),
              ("book-open", "Fiksi", dict(kategori="Fiksi*")),
              ("globe", "English Books", dict(bahasa="English")),
              ("pencil", "Stationery", dict(tipe="Alat Tulis")),
              ("bag", "Bags", dict(tipe="Tas")),
              ("blocks", "Toys", dict(tipe="Mainan")),
              ("laptop", "IT", dict(kategori="Teknologi & IT")),
              ("tablet", "Bukuverse Digital (E-Book)", dict(tipe="E-Book", nav="digital")),
              ("box", "Pre-Order", dict(preorder=True, nav="preorder"))]
CHIP_COLORS = [((219, 39, 119), (244, 114, 182)), ((220, 38, 38), (249, 115, 22)), ((124, 58, 237), (168, 85, 247)),
               ((2, 132, 199), (6, 182, 212)), ((217, 119, 6), (245, 158, 11)), ((5, 150, 105), (20, 184, 166)),
               ((192, 38, 211), (236, 72, 153)), ((37, 99, 235), (59, 130, 246)), ((79, 70, 229), (99, 102, 241)),
               ((234, 88, 12), (251, 146, 60))]
NAVS = [("home", "Beranda", "home"), ("new", "New Arrival", "sparkle"), ("preorder", "Pre-Order", "box"), ("promo", "Promo", "tag"),
        ("digital", "Pustaka Digital", "tablet"), ("social", "Social Hub", "users"), ("blog", "Blog", "news")]
SENT = ["Pagi itu langit tampak lebih tenang dari biasanya, seolah menunggu sesuatu yang penting akan terjadi.",
        "Ia menarik napas panjang, lalu melangkah masuk dengan keyakinan yang baru ditemukannya semalam.",
        "Di sudut ruangan, jam tua berdetak pelan, mengingatkan bahwa waktu tidak pernah menunggu siapa pun.",
        "Setiap keputusan kecil ternyata membawa akibat yang jauh lebih besar daripada yang ia bayangkan.",
        "Percakapan itu berlangsung singkat, namun meninggalkan gema panjang di benaknya sepanjang hari.",
        "Angin membawa aroma tanah basah, membangkitkan kenangan yang selama ini ia simpan rapat-rapat.",
        "Tidak ada jawaban yang benar-benar pasti, hanya pilihan yang harus dijalani dengan sepenuh hati.",
        "Ia mencatat semuanya dengan teliti, karena ia tahu detail kecil sering menyimpan kunci terbesar.",
        "Cahaya senja menyelinap lewat jendela dan menyentuh halaman-halaman yang mulai menguning.",
        "Dari kejauhan terdengar suara tawa, ringan dan hangat, seperti undangan untuk kembali pulang.",
        "Pelan-pelan, ketakutan yang semula mengikat langkahnya berubah menjadi tekad yang tenang.",
        "Dan begitulah, hari itu menjadi awal dari perjalanan yang tidak akan pernah ia sesali."]


class ReaderWin(ctk.CTkToplevel):
    """Pembaca e-book sederhana (konten contoh) dengan halaman, ukuran huruf, dan tema."""

    def __init__(s, app, b):
        super().__init__(app)
        s.title(f"Baca - {b['judul']}")
        s.geometry("820x640")
        s.configure(fg_color=BG)
        s.b, s.pg, s.fs, s.theme = b, 0, 15, "Terang"
        r = random.Random(b["id"])
        s.pages = ["BAB %d\n\n" % (i + 1) + "\n\n".join(" ".join(r.sample(SENT, 5)) for _ in range(3)) for i in range(10)]
        top = ctk.CTkFrame(s, fg_color=SIDE, corner_radius=0, height=48)
        top.pack(fill="x")
        ctk.CTkLabel(top, text="📖  " + short(b["judul"], 50), font=F(13, True), text_color="white").pack(side="left", padx=16, pady=10)
        s.tm = ctk.CTkSegmentedButton(top, values=["Terang", "Sepia", "Gelap"], command=s.set_theme, height=26, width=200)
        s.tm.set("Terang")
        s.tm.pack(side="right", padx=10)
        pbtn(top, "A+", lambda: s.font(1), "soft", width=40, height=26).pack(side="right")
        pbtn(top, "A-", lambda: s.font(-1), "soft", width=40, height=26).pack(side="right", padx=4)
        s.tx = ctk.CTkTextbox(s, wrap="word", font=ctk.CTkFont(family="Georgia", size=s.fs), corner_radius=12, border_width=1,
                              border_color=BORDER, fg_color="#FFFFFF", text_color="#222")
        s.tx.pack(fill="both", expand=True, padx=14, pady=10)
        bt = ctk.CTkFrame(s, fg_color="transparent")
        bt.pack(fill="x", padx=14, pady=(0, 12))
        pbtn(bt, "◀  Sebelumnya", lambda: s.nav(-1), "out", width=130).pack(side="left")
        s.lbl = ctk.CTkLabel(bt, text="", font=F(12, True), text_color=TEXT)
        s.lbl.pack(side="left", expand=True)
        pbtn(bt, "Berikutnya  ▶", lambda: s.nav(1), "pri", width=130).pack(side="right")
        s.show()
        s.after(150, s.lift)

    def show(s):
        s.tx.configure(state="normal")
        s.tx.delete("1.0", "end")
        s.tx.insert("1.0", s.pages[s.pg])
        s.tx.configure(state="disabled")
        s.lbl.configure(text=f"Halaman {s.pg + 1} dari {len(s.pages)}")

    def nav(s, d):
        s.pg = max(0, min(len(s.pages) - 1, s.pg + d))
        s.show()

    def font(s, d):
        s.fs = max(10, min(30, s.fs + d))
        s.tx.configure(font=ctk.CTkFont(family="Georgia", size=s.fs))

    def set_theme(s, v):
        fg, tc = {"Terang": ("#FFFFFF", "#222222"), "Sepia": ("#F4ECD8", "#4B3B22"), "Gelap": ("#14183A", "#E6EBFF")}[v]
        s.tx.configure(fg_color=fg, text_color=tc)


class PaymentWin(ctk.CTkToplevel):
    """Simulasi pembayaran: QRIS / Virtual Account / dompet digital."""

    def __init__(s, app, oid, on_done):
        super().__init__(app)
        o = app.db.order(oid)
        s.app, s.oid, s.on_done = app, oid, on_done
        s.title("Pembayaran " + o["no"])
        fit_win(s, 460, 620, 400, 460)
        s.configure(fg_color=BG)
        modal(s)
        ctk.CTkLabel(s, text="Selesaikan Pembayaran", font=F(18, True), text_color=TEXT).pack(pady=(18, 2))
        ctk.CTkLabel(s, text=f"Pesanan {o['no']}  •  {o['metode']}", font=F(11), text_color=MUTED).pack()
        bt = ctk.CTkFrame(s, fg_color="transparent")
        bt.pack(side="bottom", fill="x", pady=(0, 12))
        c = card(s)
        c.pack(fill="x", padx=20, pady=14)
        ctk.CTkLabel(c, text="Total Pembayaran", font=F(11), text_color=MUTED).pack(pady=(14, 0))
        ctk.CTkLabel(c, text=rp(o["total"]), font=F(28, True), text_color=PRI_D).pack()
        m = o["metode"]
        if m == "QRIS":
            s.qr = ctk.CTkImage(make_qr(220, o["id"]), size=(200, 200))
            ctk.CTkLabel(c, text="", image=s.qr).pack(pady=8)
            ctk.CTkLabel(c, text="Scan QRIS dengan aplikasi bank / e-wallet (simulasi)", font=F(10), text_color=MUTED).pack(pady=(0, 12))
        elif "(VA)" in m:
            va = ("8077" if "BCA" in m else "8890" if "Mandiri" in m else "9881") + "%011d" % (o["id"] * 7919 % 10 ** 11)
            ctk.CTkLabel(c, text="Nomor Virtual Account", font=F(11), text_color=MUTED).pack(pady=(10, 0))
            ctk.CTkLabel(c, text=va, font=F(20, True), text_color=TEXT).pack()
            pbtn(c, "Salin Nomor", lambda: (s.clipboard_clear(), s.clipboard_append(va)), "soft", width=130, height=28).pack(pady=(6, 14))
        else:
            ctk.CTkLabel(c, text=f"Anda akan diarahkan ke {m}.\n(Simulasi: tekan tombol di bawah setelah membayar)", font=F(11),
                         text_color=MUTED, justify="center").pack(pady=18)
        ctk.CTkLabel(s, text="⏰ Selesaikan dalam 24 jam, jika tidak pesanan dibatalkan otomatis.", font=F(10), text_color="#B45309").pack()
        pbtn(bt, "✔  Saya Sudah Bayar (Simulasi)", s.paid, "cta", height=42, font=F(13, True)).pack(fill="x", padx=20, pady=(8, 6))
        pbtn(bt, "Bayar Nanti", s.destroy, "ghost").pack()

    def paid(s):
        o = s.app.db.order(s.oid)
        ebook_only = all(i["tipe"] == "E-Book" for i in o["items"])
        s.app.db.set_status(s.oid, "Selesai" if ebook_only else "Dikemas")
        s.destroy()
        messagebox.showinfo("Pembayaran Berhasil", "Terima kasih! Pembayaran diterima." +
                            ("\nE-book Anda sudah tersedia di menu Pustaka Digital." if ebook_only else "\nPesanan Anda sedang dikemas."))
        s.on_done()


def nota_text(db, o):
    st = db.settings()
    L = [st["toko"].upper(), st["alamat"], "Telp " + st["telp"], "=" * 52, f"No Pesanan : {o['no']}", f"Tanggal    : {fmt_dt(o['tgl'])}",
         f"Penerima   : {o['nama_penerima']} ({o['hp']})", f"Alamat     : {o['alamat']}, {o['kota']}", f"Kurir      : {o['kurir']}",
         f"Pembayaran : {o['metode']}", f"Status     : {o['status']}" + (f"   Resi: {o['resi']}" if o["resi"] else ""), "-" * 52]
    for it in o["items"]:
        L.append(short(it["judul"], 44))
        L.append(f"   {it['qty']} x {rp(it['harga'])}".ljust(34) + rp(it["subtotal"]).rjust(18))
    L += ["-" * 52, "Subtotal".ljust(34) + rp(o["subtotal"]).rjust(18), "Ongkir".ljust(34) + rp(o["ongkir"]).rjust(18),
          "Diskon".ljust(34) + ("-" + rp(o["diskon"])).rjust(18), "TOTAL".ljust(34) + rp(o["total"]).rjust(18), "=" * 52,
          "Terima kasih telah berbelanja di " + st["toko"]]
    return "\n".join(L)


class OrderWin(ctk.CTkToplevel):
    def __init__(s, app, oid):
        super().__init__(app)
        o = app.db.order(oid)
        s.title("Nota " + o["no"])
        s.geometry("520x620")
        s.configure(fg_color=BG)
        s.txt = nota_text(app.db, o)
        tb = ctk.CTkTextbox(s, font=ctk.CTkFont(family="Consolas", size=12), corner_radius=10, border_width=1, border_color=BORDER)
        tb.pack(fill="both", expand=True, padx=14, pady=14)
        tb.insert("1.0", s.txt)
        tb.configure(state="disabled")
        bt = ctk.CTkFrame(s, fg_color="transparent")
        bt.pack(fill="x", padx=14, pady=(0, 14))
        pbtn(bt, "💾 Simpan .txt", s.save, "soft", width=140).pack(side="left")
        pbtn(bt, "Tutup", s.destroy, "pri", width=100).pack(side="right")
        s.o = o
        s.after(150, s.lift)

    def save(s):
        p = filedialog.asksaveasfilename(defaultextension=".txt", initialfile=f"Nota_{s.o['no']}.txt", filetypes=[("Teks", "*.txt")])
        if p:
            with open(p, "w", encoding="utf-8") as f:
                f.write(s.txt)
            open_file(p)



# ================================================================== TOKO (HALAMAN PENGGUNA)
class Store(ctk.CTkFrame):
    def __init__(s, app, start=("home", {})):
        super().__init__(app, fg_color=BG, corner_radius=0)
        s.app, s.db = app, app.db
        s.grid_rowconfigure(2, weight=1)
        s.grid_columnconfigure(0, weight=1)
        s.view = s.inner = None
        s._pnl = s._pnl_owner = s._tok = None
        s.cur, s.voucher, s.flt, s.nav_btns = None, "", {}, {}
        s.build_header()
        s.go(start[0], **start[1])

    # ---------------------------------------------------------------- util
    @property
    def owner(s):
        return s.app.user["username"] if s.app.user else GUEST

    def logged(s):
        return bool(s.app.user)

    def avail(s):
        w = s.app.winfo_width()
        if w < 900:
            w = 1200
        # winfo_width = piksel fisik, sedangkan CustomTkinter memakai satuan logis (skala Windows 125%/150%)
        return max(760, int(w / scale_of(s)) - 72 - 26)

    def is_wished(s, id_):
        return s.logged() and s.db.wish_has(s.owner, id_)

    def toggle_wish(s, id_):
        if not s.logged():
            s.app.need_login("Masuk dulu untuk menyimpan buku ke wishlist.", s.cur)
            return None
        on = s.db.wish_toggle(s.owner, id_)
        s.toast("♥ Ditambahkan ke wishlist" if on else "Dihapus dari wishlist")
        return on

    def add_cart(s, id_, qty=1):
        try:
            s.db.cart_add(s.owner, id_, qty)
        except ValueError as e:
            messagebox.showwarning("Stok Terbatas", str(e))
            return False
        s.update_badges()
        s.toast("✓ Ditambahkan ke keranjang")
        return True

    def toast(s, msg, ms=2200):
        t = ctk.CTkLabel(s, text="   " + msg + "   ", fg_color=SIDE, text_color="white", corner_radius=14, font=F(12, True), height=38)
        t.place(relx=1, rely=0, x=-24, y=150, anchor="ne")
        t.lift()
        t.after(ms, lambda: t.winfo_exists() and t.destroy())

    def tick(s, w, ms, fn):
        def run():
            if not w.winfo_exists():
                return
            try:
                fn()
            except Exception:
                return
            w.after(ms, run)
        w.after(ms, run)

    def popup(s, menu, widget):
        try:
            menu.tk_popup(widget.winfo_rootx(), widget.winfo_rooty() + widget.winfo_height() + 2)
        finally:
            menu.grab_release()

    # ---------------------------------------------------------------- header
    def build_header(s):
        st = s.db.settings()
        ub = ctk.CTkFrame(s, fg_color="#2E1A87", corner_radius=0, height=34)
        ub.grid(row=0, column=0, sticky="ew")
        ub.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(ub, text=f"🚚  Gratis ongkir min. {rp(st['gratis_ongkir'])}   •   Kode ONGKIRGRATIS   •   Bisa COD", font=F(10),
                     text_color="#C7D0FF").grid(row=0, column=0, sticky="w", padx=36, pady=6)
        ur = ctk.CTkFrame(ub, fg_color="transparent")
        ur.grid(row=0, column=1, padx=36)
        for lbl, pg in (("Promo", "promo"), ("Toko Kami", "toko"), ("Hubungi Kami", "kontak")):
            link_label(ur, lbl, lambda p=pg: s.go(p), color="#C7D0FF", size=10).pack(side="left", padx=10)
        hd = ctk.CTkFrame(s, fg_color=CARD, corner_radius=0)
        hd.grid(row=1, column=0, sticky="ew")
        hd.grid_columnconfigure(2, weight=1)
        s.logo_img = ctk.CTkImage(make_logo(120), size=(42, 42))
        br = ctk.CTkFrame(hd, fg_color="transparent", cursor="hand2")
        br.grid(row=0, column=0, padx=(36, 18), pady=(10, 4))
        lg = ctk.CTkLabel(br, image=s.logo_img, text="", cursor="hand2")
        lg.pack(side="left")
        tb = ctk.CTkFrame(br, fg_color="transparent")
        tb.pack(side="left", padx=8)
        n1 = ctk.CTkLabel(tb, text=APP_NAME, font=F(20, True), text_color=PRI_D, cursor="hand2")
        n1.pack(anchor="w")
        n2 = ctk.CTkLabel(tb, text="#TumbuhBermakna", font=F(9), text_color=MUTED, cursor="hand2")
        n2.pack(anchor="w")
        for w in (lg, n1, n2):
            w.bind("<Button-1>", lambda e: s.go("home"))
        s.cat_btn = GBtn(hd, "Kategori", s.cat_menu, w=132, h=40, size=12, pill=True, icon="menu", colors=((236, 72, 153), (124, 58, 237)))
        s.cat_btn.grid(row=0, column=1, padx=(0, 14))
        sf = ctk.CTkFrame(hd, fg_color="transparent")
        sf.grid(row=0, column=2, sticky="ew", pady=(10, 4))
        s.q = ctk.CTkEntry(sf, placeholder_text="Cari Produk, Judul Buku, atau Penulis", height=40, corner_radius=20, border_width=2,
                           border_color="#B9C2F0", font=F(12))
        s.q.pack(side="left", fill="x", expand=True)
        s.q.bind("<Return>", lambda e: s.search())
        pbtn(sf, "", s.search, "pri", width=50, height=40, corner_radius=20, icon="search").pack(side="left", padx=(6, 0))
        s.right = ctk.CTkFrame(hd, fg_color="transparent")
        s.right.grid(row=0, column=3, padx=(18, 36), pady=(10, 4))
        s.build_user_area()
        tr = ctk.CTkFrame(hd, fg_color="transparent")
        tr.grid(row=1, column=2, sticky="w", padx=14)
        for b in s.db.books(tipe="Buku", sort="Terpopuler", limit=4):
            link_label(tr, short(b["judul"], 22), lambda t=b["judul"]: s.go("catalog", q=t, title=f'Hasil untuk "{t}"'), color=MUTED, size=10).pack(side="left", padx=6)
        nb = ctk.CTkFrame(hd, fg_color="transparent")
        nb.grid(row=2, column=0, columnspan=4, sticky="w", padx=30, pady=(2, 8))
        for key, lb, ic in NAVS:
            b = NavPill(nb, lb, lambda k=key: s.nav_go(k), *NAV_COLORS[key], icon=ic)
            b.pack(side="left", padx=3)
            s.nav_btns[key] = b
        GStrip(hd, h=3).grid(row=3, column=0, columnspan=4, sticky="ew")

    def build_user_area(s):
        for w in s.right.winfo_children():
            w.destroy()
        s.wish_btn = pbtn(s.right, "♡", lambda: s.go("wishlist") if s.logged() else s.app.need_login("Masuk untuk melihat wishlist Anda.", s.cur),
                          "ghost", width=40, height=40, font=F(18, True))
        s.wish_btn.pack(side="left")
        s.cart_btn = pbtn(s.right, "Keranjang", lambda: s.go("cart"), "soft", height=40, corner_radius=20, width=150, icon="cart")
        s.cart_btn.pack(side="left", padx=8)
        if s.logged():
            u = s.app.user
            s.user_btn = pbtn(s.right, f"{short(u['nama'], 12)}  ▾", s.user_menu, "pri", height=40, corner_radius=20, icon="user")
            s.user_btn.pack(side="left")
        else:
            pbtn(s.right, "Masuk", lambda: s.app.show_login(back=s.cur, tab="Masuk"), "out", width=84, height=40, corner_radius=20).pack(side="left")
            pbtn(s.right, "Daftar", lambda: s.app.show_login(back=s.cur, tab="Daftar"), "pri", width=84, height=40, corner_radius=20).pack(side="left", padx=(6, 0))

    def update_badges(s):
        try:
            n = s.db.cart_count(s.owner)
            s.cart_btn.configure(text=f"Keranjang ({n})" if n else "Keranjang")
            s.wish_btn.configure(text="♥" if (s.logged() and s.db.wish_ids(s.owner)) else "♡")
        except Exception:
            pass

    # ---------------------------------------------------------------- panel menu (overlay dalam jendela)
    def close_panel(s):
        p = getattr(s, "_pnl", None)
        if p is not None:
            try:
                p.destroy()
            except Exception:
                pass
        s._pnl = s._pnl_owner = None

    def _toggle_panel(s, anchor):
        """False bila klik ini hanya menutup panel yang sama (perilaku buka/tutup)."""
        same = getattr(s, "_pnl", None) is not None and s._pnl_owner is anchor
        s.close_panel()
        return not same

    def _new_panel(s):
        return ctk.CTkFrame(s, fg_color="white", corner_radius=18, border_width=2, border_color="#C9D3FF", bg_color=BG)

    def _show_panel(s, pn, anchor, align="left"):
        s.update_idletasks()
        sc = scale_of(s)
        pw = pn.winfo_reqwidth()
        ax = anchor.winfo_rootx() - s.winfo_rootx()
        ay = anchor.winfo_rooty() - s.winfo_rooty() + anchor.winfo_height() + 6
        x = ax if align == "left" else ax + anchor.winfo_width() - pw
        x = max(8, min(x, s.winfo_width() - pw - 8))
        pn.place(x=x / sc, y=ay / sc)
        pn.lift()
        s._pnl, s._pnl_owner = pn, anchor

    def on_global_click(s, e):
        p = getattr(s, "_pnl", None)
        if p is None:
            return
        w = str(e.widget)
        if w.startswith(str(p)) or w.startswith(str(s._pnl_owner)):
            return
        s.close_panel()

    def _tile(s, parent, icon, title, sub, color, cmd, wrap=150):
        base, tint = "#F7F8FF", _lighten(color, .86)
        f = ctk.CTkFrame(parent, fg_color=base, corner_radius=14, border_width=1, border_color="#E5E9FB", cursor="hand2")
        if icon in ICON_NAMES:
            bd = ctk.CTkLabel(f, text="", image=ctk_icon(icon, "white", 22), width=40, height=40, corner_radius=12, fg_color=color)
        else:
            bd = ctk.CTkLabel(f, text=icon, width=40, height=40, corner_radius=12, fg_color=color, text_color="white", font=F(17, True))
        bd.pack(side="left", padx=(10, 8), pady=8)
        tx = ctk.CTkFrame(f, fg_color="transparent")
        tx.pack(side="left", fill="x", expand=True, padx=(0, 10))
        t1 = ctk.CTkLabel(tx, text=title, font=F(12, True), text_color=TEXT, anchor="w", justify="left", wraplength=wrap)
        t1.pack(anchor="w")
        ws = [f, bd, tx, t1]
        if sub:
            t2 = ctk.CTkLabel(tx, text=sub, font=F(10), text_color=MUTED, anchor="w")
            t2.pack(anchor="w")
            ws.append(t2)

        def enter(_e=None):
            f.configure(fg_color=tint, border_color=color)

        def leave(_e=None):
            try:
                x, y = f.winfo_pointerxy()
                w = f.winfo_containing(x, y)
                if w is not None and str(w).startswith(str(f)):
                    return
                f.configure(fg_color=base, border_color="#E5E9FB")
            except Exception:
                pass

        def click(_e=None):
            s.close_panel()
            cmd()
        for w in ws:
            w.bind("<Enter>", enter, add="+")
            w.bind("<Leave>", leave, add="+")
            w.bind("<Button-1>", click, add="+")
        return f

    def cat_menu(s):
        if not s._toggle_panel(s.cat_btn):
            return
        pn = s._new_panel()
        hd = ctk.CTkFrame(pn, fg_color="transparent")
        hd.pack(fill="x", padx=20, pady=(16, 4))
        ctk.CTkLabel(hd, text="Jelajahi Kategori", font=F(18, True), text_color=PRI_D).pack(side="left")
        ctk.CTkLabel(hd, text="Temukan bacaan sesuai seleramu", font=F(11), text_color=MUTED).pack(side="left", padx=12, pady=(5, 0))
        GStrip(pn, h=4).pack(fill="x", padx=20, pady=(4, 10))
        GBtn(pn, "Lihat Semua Produk", lambda: (s.close_panel(), s.go("catalog", title="Semua Produk")), w=300, h=40, size=12, pill=True,
             icon="books", colors=((79, 70, 229), (236, 72, 153))).pack(fill="x", padx=20, pady=(0, 10))
        g = ctk.CTkFrame(pn, fg_color="transparent")
        g.pack(fill="x", padx=14)
        g.grid_columnconfigure((0, 1, 2), weight=1, uniform="ct")
        for i, k in enumerate(s.db.categories()):
            try:
                n = s.db.count_books(kategori=k["nama"])
            except Exception:
                n = 0
            tl = s._tile(g, cat_icon(k["nama"], k["ikon"]), k["nama"], f"{n} produk", CAT_COLORS[i % len(CAT_COLORS)],
                         lambda nm=k["nama"]: s.go("catalog", kategori=nm, title=nm))
            tl.grid(row=i // 3, column=i % 3, sticky="nsew", padx=5, pady=4)
        ctk.CTkLabel(pn, text="PILIHAN CEPAT", font=F(10, True), text_color=MUTED).pack(anchor="w", padx=22, pady=(10, 2))
        qr = ctk.CTkFrame(pn, fg_color="transparent")
        qr.pack(fill="x", padx=18, pady=(0, 16))
        for tx, ic, col, cmd in (("English Books", "globe", "#0EA5E9", lambda: s.go("catalog", bahasa="English", title="English Books")),
                                 ("E-Book", "tablet", "#8B5CF6", lambda: s.go("catalog", tipe="E-Book", title="E-Book", nav="digital")),
                                 ("Pre-Order", "box", "#F59E0B", lambda: s.go("catalog", preorder=True, title="Pre-Order", nav="preorder")),
                                 ("Sedang Diskon", "percent", "#EF4444", lambda: s.go("catalog", sale=True, sort="Diskon Terbesar", title="Sedang Diskon"))):
            ctk.CTkButton(qr, text=tx, image=ctk_icon(ic, "white", 14), compound="left", height=34, corner_radius=17, fg_color=col,
                          hover_color=_darken(col), text_color="white", font=F(11, True),
                          command=lambda c=cmd: (s.close_panel(), c())).pack(side="left", padx=4)
        s._show_panel(pn, s.cat_btn, "left")

    def user_menu(s):
        if not s._toggle_panel(s.user_btn):
            return
        u = s.app.user
        pn = s._new_panel()
        ctk.CTkFrame(pn, width=300, height=1, fg_color="transparent").pack()
        hd = ctk.CTkFrame(pn, fg_color="transparent")
        hd.pack(fill="x", padx=18, pady=(16, 8))
        ctk.CTkLabel(hd, text=(u["nama"] or "?")[:1].upper(), width=46, height=46, corner_radius=23, fg_color=ACC, text_color="white",
                     font=F(19, True)).pack(side="left")
        tb = ctk.CTkFrame(hd, fg_color="transparent")
        tb.pack(side="left", padx=10)
        ctk.CTkLabel(tb, text=short(u["nama"], 22), font=F(14, True), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(tb, text=f"@{u['username']}  •  {LEVEL_ROLE.get(u['role'], u['role'])}", font=F(10), text_color=MUTED).pack(anchor="w")
        GStrip(pn, h=3).pack(fill="x", padx=18, pady=(0, 8))
        items = [("user", "Profil Saya", "#6366F1", lambda: s.go("profil")), ("clipboard", "Pesanan Saya", "#F59E0B", lambda: s.go("orders")),
                 ("heart", "Wishlist", "#EC4899", lambda: s.go("wishlist")), ("tablet", "Pustaka Digital Saya", "#06B6D4", lambda: s.go("digital"))]
        if u["role"] == "admin":
            items.insert(0, ("shield", "Panel Admin", "#7C3AED", s.app.show_admin))
        for ic, tx, col, cmd in items:
            s._tile(pn, ic, tx, "", col, cmd, wrap=200).pack(fill="x", padx=14, pady=3)
        logout_btn(pn, lambda: (s.close_panel(), s.app.logout()), "Keluar dari Akun", height=42, corner_radius=14).pack(fill="x", padx=14, pady=(10, 16))
        s._show_panel(pn, s.user_btn, "right")

    def nav_go(s, k):
        {"home": lambda: s.go("home"),
         "new": lambda: s.go("catalog", new=True, sort="Terbaru", title="New Arrival", nav="new"),
         "preorder": lambda: s.go("catalog", preorder=True, title="Pre-Order", nav="preorder"),
         "promo": lambda: s.go("promo"), "digital": lambda: s.go("digital"),
         "social": lambda: s.go("social"), "blog": lambda: s.go("blog")}[k]()

    def set_nav(s, key):
        for k, b in s.nav_btns.items():
            b.set_active(k == key)

    def search(s):
        t = s.q.get().strip()
        if t:
            s.go("catalog", q=t, title=f'Hasil pencarian "{t}"')

    # ---------------------------------------------------------------- navigasi
    def go(s, page, keep=False, **kw):
        s.close_panel()
        tok = s._tok = object()
        y = 0
        if keep and s.view is not None:
            try:
                y = s.view._parent_canvas.yview()[0]
            except Exception:
                y = 0
        if s.view is not None:
            s.view.destroy()
        s.view = ctk.CTkScrollableFrame(s, fg_color=BG, corner_radius=0, scrollbar_button_color="#C9D3FF",
                                        scrollbar_button_hover_color="#A5B4FC")
        s.view.grid(row=2, column=0, sticky="nsew")
        s.inner = ctk.CTkFrame(s.view, fg_color="transparent")
        s.inner.pack(fill="x", padx=36, pady=(16, 0))
        s.cur = (page, dict(kw))
        s.set_nav(kw.get("nav") or {"home": "home", "promo": "promo", "social": "social", "blog": "blog", "article": "blog",
                                      "digital": "digital"}.get(page))
        try:
            getattr(s, "pg_" + page)(**{k: v for k, v in kw.items() if k != "nav"})
        except Exception as e:
            import traceback
            traceback.print_exc()
            try:
                ctk.CTkLabel(s.inner, text=f"Terjadi kesalahan saat menampilkan halaman:\n{e}", text_color=CORAL, font=F(13, True)).pack(pady=40)
            except Exception:
                return
        if s._tok is not tok or not s.winfo_exists():
            return
        s.footer()
        s.update_badges()
        if y:
            s.view.after(80, lambda: s.view._parent_canvas.yview_moveto(y))

    def refresh(s):
        if s.cur:
            s.go(s.cur[0], keep=True, **s.cur[1])

    def on_resize(s):
        s.refresh()

    # ---------------------------------------------------------------- bagian umum
    def section(s, title, right=None, cmd=None, pad=(28, 10)):
        f = ctk.CTkFrame(s.inner, fg_color="transparent")
        f.pack(fill="x", pady=pad)
        ctk.CTkLabel(f, text=title, font=F(20, True), text_color=TEXT).pack(side="left")
        if right:
            link_label(f, right + "  ›", cmd, size=12, bold=True).pack(side="right")
        return f

    def head(s, title, sub=None):
        f = ctk.CTkFrame(s.inner, fg_color="transparent")
        f.pack(fill="x", pady=(6, 12))
        ctk.CTkLabel(f, text=title, font=F(24, True), text_color=TEXT).pack(anchor="w")
        if sub:
            ctk.CTkLabel(f, text=sub, font=F(12), text_color=MUTED).pack(anchor="w")
        return f

    def empty(s, icon, title, sub, btn_text="Mulai Belanja", cmd=None):
        c = card(s.inner)
        c.pack(fill="x", pady=20)
        ctk.CTkLabel(c, text=icon, font=F(54)).pack(pady=(34, 4))
        ctk.CTkLabel(c, text=title, font=F(18, True), text_color=TEXT).pack()
        ctk.CTkLabel(c, text=sub, font=F(12), text_color=MUTED).pack(pady=(2, 14))
        pbtn(c, btn_text, cmd or (lambda: s.go("home")), "pri", width=180, height=40).pack(pady=(0, 32))

    def footer(s):
        ft = ctk.CTkFrame(s.view, fg_color=SIDE, corner_radius=0)
        ft.pack(fill="x", pady=(44, 0))
        box = ctk.CTkFrame(ft, fg_color="transparent")
        box.pack(fill="x", padx=36, pady=(28, 10))
        box.grid_columnconfigure(0, weight=2)
        box.grid_columnconfigure((1, 2, 3, 4), weight=1)
        st = s.db.settings()
        b0 = ctk.CTkFrame(box, fg_color="transparent")
        b0.grid(row=0, column=0, sticky="nw")
        ctk.CTkLabel(b0, text=APP_NAME, font=F(22, True), text_color="white").pack(anchor="w")
        ctk.CTkLabel(b0, text="Toko buku online untuk semua.\nRibuan judul, e-book & alat tulis pilihan.", font=F(11), text_color="#9FB0F5", justify="left").pack(anchor="w", pady=(4, 8))
        ctk.CTkLabel(b0, text=f"{st['alamat']}\n☎ {st['telp']}   ✉ {st['email']}\n{st['jam']}", font=F(10), text_color="#9FB0F5", justify="left").pack(anchor="w")
        cols = [("Produk Bukuverse", [("Pustaka Digital (E-Book)", lambda: s.go("digital")), ("Social Hub", lambda: s.go("social")),
                                      ("Promo & Voucher", lambda: s.go("promo"))]),
                ("Informasi Belanja", [(k, lambda k=k: s.go("info", key=k)) for k in ("Berbelanja", "Pembayaran", "Pengiriman")]),
                ("Tentang Bukuverse", [("Tentang Kami", lambda: s.go("info", key="Tentang Kami")), ("Toko Kami", lambda: s.go("toko"))]),
                ("Lainnya", [("Blog", lambda: s.go("blog")), ("Syarat & Ketentuan", lambda: s.go("info", key="Syarat & Ketentuan")),
                             ("Kebijakan Privasi", lambda: s.go("info", key="Kebijakan Privasi")), ("Hubungi Kami", lambda: s.go("kontak")),
                             ("Kerja Sama", lambda: s.go("info", key="Kerja Sama"))])]
        for i, (t, links) in enumerate(cols):
            c = ctk.CTkFrame(box, fg_color="transparent")
            c.grid(row=0, column=i + 1, sticky="nw", padx=8)
            ctk.CTkLabel(c, text=t, font=F(12, True), text_color="white").pack(anchor="w", pady=(0, 6))
            for lb, cmd in links:
                link_label(c, lb, cmd, color="#B7C3FF", size=11).pack(anchor="w", pady=2)
        ctk.CTkFrame(ft, height=1, fg_color="#2A3590").pack(fill="x", padx=36, pady=(8, 0))
        ctk.CTkLabel(ft, text=f"© {dt.date.today().year} {APP_NAME}  •  {APP_SUB}  •  Dibuat dengan ♥ untuk pecinta buku", font=F(10),
                     text_color="#8091E0").pack(pady=12)

    # ---------------------------------------------------------------- BERANDA
    def promo_covers(s, p, i):
        j = p["judul"].lower()
        if "alat tulis" in j:
            return s.db.books(tipe="Alat Tulis", limit=3)
        if "e-book" in j:
            return s.db.books(tipe="E-Book", sort="Terpopuler", limit=3)
        if "pre-order" in j:
            return s.db.books(preorder=True, limit=3)
        return s.db.books(tipe="Buku", sort="Terpopuler", limit=9)[(i % 3) * 3:][:3]

    def promo_img(s, p, w, h, i=0):
        key = ("bn", p["id"], p["judul"], p["subjudul"], p["badge"], p["warna1"], p["warna2"], p["kode"], w, h)
        return pil_ctk(key, lambda: make_banner(p, w * 2, h * 2, s.promo_covers(p, i)), (w, h))

    def promo_go(s, p):
        s.go("catalog", sale=True, sort="Diskon Terbesar", title=p["judul"])
        if p.get("kode"):
            s.toast(f"Gunakan kode {p['kode']} saat checkout", 3500)

    def hero(s, promos, W):
        bw = int(W * .64)
        bh = int(bw * .36)
        sw, sh = W - bw - 14, (bh - 12) // 2
        fr = ctk.CTkFrame(s.inner, fg_color="transparent")
        fr.pack(fill="x")
        fr.grid_columnconfigure(1, weight=1)
        left = ctk.CTkFrame(fr, fg_color="transparent")
        left.grid(row=0, column=0, sticky="n")
        s.hi, s.promos, s.hbw, s.hbh = 0, promos, bw, bh
        s.big = ctk.CTkLabel(left, text="", cursor="hand2", image=s.promo_img(promos[0], bw, bh, 0))
        s.big.pack()
        s.big.bind("<Button-1>", lambda e: s.promo_go(s.promos[s.hi]))
        dots = ctk.CTkFrame(left, fg_color="transparent")
        dots.pack(fill="x", pady=(6, 0))
        s.dots = []
        for i in range(len(promos)):
            d = ctk.CTkLabel(dots, text="●", font=F(11), text_color=PRI if i == 0 else "#C9D3FF", cursor="hand2")
            d.pack(side="left", padx=2)
            d.bind("<Button-1>", lambda e, i=i: s.hero_show(i))
            s.dots.append(d)
        link_label(dots, "Semua Promo", lambda: s.go("promo"), size=11, bold=True).pack(side="right")
        right = ctk.CTkFrame(fr, fg_color="transparent")
        right.grid(row=0, column=1, sticky="n", padx=(14, 0))
        for k in (1, 2):
            if k < len(promos):
                lb = ctk.CTkLabel(right, text="", image=s.promo_img(promos[k], sw, sh, k), cursor="hand2")
                lb.pack(pady=(0 if k == 1 else 12, 0))
                lb.bind("<Button-1>", lambda e, p=promos[k]: s.promo_go(p))
        if len(promos) > 1:
            s.tick(s.big, 4500, lambda: s.hero_show((s.hi + 1) % len(s.promos)))

    def hero_show(s, i):
        s.hi = i
        s.big.configure(image=s.promo_img(s.promos[i], s.hbw, s.hbh, i))
        for j, d in enumerate(s.dots):
            d.configure(text_color=PRI if j == i else "#C9D3FF")

    def pg_home(s):
        db, W = s.db, s.avail()
        promos = db.all("SELECT * FROM promo WHERE aktif=1 ORDER BY id")
        if promos:
            s.hero(promos, W)
        # chip kategori
        fr = ctk.CTkFrame(s.inner, fg_color="transparent")
        fr.pack(fill="x", pady=(18, 0))
        cols = 5 if W >= 900 else 4
        for i in range(cols):
            fr.grid_columnconfigure(i, weight=1, uniform="ch")
        for i, (ic, lb, kw) in enumerate(MENU_CHIPS):
            short_lb = "E-Book Digital" if kw.get("tipe") == "E-Book" else lb
            GBtn(fr, short_lb, lambda kw=kw, lb=lb: s.go("catalog", title=lb, **kw), w=120, h=50, size=12, pill=True,
                 icon=ic, colors=CHIP_COLORS[i % len(CHIP_COLORS)]).grid(row=i // cols, column=i % cols, sticky="ew", padx=5, pady=5)
        # banner layanan
        sh_ = max(120, int(W * .105))
        sb = ctk.CTkLabel(s.inner, text="", image=pil_ctk(("svc", W, sh_), lambda: make_service_banner(W * 2, sh_ * 2), (W, sh_)))
        sb.pack(pady=(22, 0))
        # pre-order
        pos = db.books(preorder=True, limit=3)
        if pos:
            s.section("Serba Pre-Order", "Lihat Semua", lambda: s.go("catalog", preorder=True, title="Pre-Order", nav="preorder"))
            g = ctk.CTkFrame(s.inner, fg_color="transparent")
            g.pack(fill="x")
            pw = (W - 28) // 3
            ph = int(pw * .44)
            g.grid_columnconfigure((0, 1, 2), weight=1, uniform="po")
            for i, b in enumerate(pos):
                im = pil_ctk(("po", b["id"], b["judul"], pw, b["harga"], b["diskon"], b["po_tanggal"]), lambda b=b: make_po_card(b, pw * 2, ph * 2), (pw, ph))
                lb = ctk.CTkLabel(g, text="", image=im, cursor="hand2")
                lb.grid(row=0, column=i, padx=5)
                lb.bind("<Button-1>", lambda e, b=b: s.go("detail", id=b["id"]))
        # kategori terlaris
        rows = db.all("SELECT kategori, SUM(terjual) t FROM buku WHERE tipe='Buku' AND aktif=1 GROUP BY kategori ORDER BY t DESC LIMIT 5")
        if rows:
            s.section("Kategori Terlaris")
            g = ctk.CTkFrame(s.inner, fg_color="transparent")
            g.pack(fill="x")
            n = len(rows)
            tw = (W - 12 * (n - 1) - 10) // n
            th = int(tw * .74)
            g.grid_columnconfigure(tuple(range(n)), weight=1, uniform="kt")
            for i, r in enumerate(rows):
                cv = db.books(kategori=r["kategori"], tipe="Buku", limit=3)
                im = pil_ctk(("tile", r["kategori"], tw, th, tuple(c["id"] for c in cv)), lambda cv=cv, k=r["kategori"]: make_cat_tile(k, cv, tw, th), (tw, th))
                lb = ctk.CTkLabel(g, text="", image=im, cursor="hand2")
                lb.grid(row=0, column=i, padx=5)
                lb.bind("<Button-1>", lambda e, k=r["kategori"]: s.go("catalog", kategori=k, title=k))
        # year end sale
        sale = db.books(sale=True, sort="Diskon Terbesar", limit=14, stok=True)
        if sale:
            f = s.section("Year End Sale", "Lihat Semua", lambda: s.go("catalog", sale=True, sort="Diskon Terbesar", title="Year End Sale"))
            cd = ctk.CTkLabel(f, text="", font=F(12, True), text_color="white", fg_color=CORAL, corner_radius=12, height=26, padx=12)
            cd.pack(side="left", padx=14)
            end = dt.datetime(dt.date.today().year, 12, 31, 23, 59, 59)

            def upd():
                left = max(0, int((end - dt.datetime.now()).total_seconds()))
                cd.configure(text=f"⏰  Berakhir dalam {left // 86400}h {left % 86400 // 3600:02d}:{left % 3600 // 60:02d}:{left % 60:02d}")
            upd()
            s.tick(cd, 1000, upd)
            HRow(s, s.inner, sale).pack(fill="x")
        s.section("Buku Terlaris", "Lihat Semua", lambda: s.go("catalog", tipe="Buku", title="Buku Terlaris"))
        HRow(s, s.inner, db.books(tipe="Buku", sort="Terpopuler", limit=14)).pack(fill="x")
        rec = []
        for t in ("Alat Tulis", "Tas", "Mainan"):
            rec += db.books(tipe=t, sort="Terpopuler", limit=4)
        random.Random(dt.date.today().toordinal()).shuffle(rec)
        s.section("Rekomendasi Brand Pilihan", "Lihat Semua", lambda: s.go("catalog", kategori="Alat Tulis", title="Alat Tulis"))
        HRow(s, s.inner, rec).pack(fill="x")
        # official store
        pubs = db.publishers()
        s.section("Official Store")
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        n = max(3, min(len(pubs), W // 170))
        g.grid_columnconfigure(tuple(range(n)), weight=1, uniform="ps")
        for i, p in enumerate(pubs):
            c = card(g, height=130)
            c.grid(row=i // n, column=i % n, sticky="ew", padx=5, pady=5)
            c.grid_propagate(False)
            lg = pil_ctk(("pub", p["nama"]), lambda p=p: make_pub_logo(p["nama"], 120), (62, 62))
            a = ctk.CTkLabel(c, text="", image=lg, cursor="hand2")
            a.pack(pady=(16, 6))
            b_ = ctk.CTkLabel(c, text=p["nama"], font=F(11, True), text_color=TEXT, cursor="hand2")
            b_.pack()
            for w in (c, a, b_):
                w.bind("<Button-1>", lambda e, nm=p["nama"]: s.go("catalog", penerbit=nm, title=nm))
        # pustaka digital + tile
        dw = int(W * .64)
        dh = int(dw * .28)
        rw, rh = W - dw - 14, (dh - 12) // 2
        s.section("Bukuverse Digital & Komunitas")
        row = ctk.CTkFrame(s.inner, fg_color="transparent")
        row.pack(fill="x")
        cv = db.books(tipe="E-Book", sort="Terpopuler", limit=3)
        di = pil_ctk(("dig", dw, dh, tuple(c["id"] for c in cv)), lambda: make_digital_banner(dw, dh, cv), (dw, dh))
        lb = ctk.CTkLabel(row, text="", image=di, cursor="hand2")
        lb.grid(row=0, column=0, sticky="n")
        lb.bind("<Button-1>", lambda e: s.go("digital"))
        rc = ctk.CTkFrame(row, fg_color="transparent")
        rc.grid(row=0, column=1, sticky="n", padx=(14, 0))
        tiles = [(dict(id=-1, judul="Jadi Mitra Bukuverse", subjudul="Dapat komisi dari setiap penjualan", badge="Program Mitra",
                       warna1="#0EA5E9", warna2="#2563EB", kode=""), lambda: s.go("info", key="Kerja Sama")),
                 (dict(id=-2, judul="Social Hub", subjudul="Ruang untuk berkumpul & berkarya", badge="Komunitas",
                       warna1="#EC4899", warna2="#8B5CF6", kode=""), lambda: s.go("social"))]
        for k, (p, fn) in enumerate(tiles):
            t = ctk.CTkLabel(rc, text="", image=s.promo_img(p, rw, rh, 0), cursor="hand2")
            t.pack(pady=(0 if k == 0 else 12, 0))
            t.bind("<Button-1>", lambda e, fn=fn: fn())
        # blog
        s.section("Blog", "Semua Artikel", lambda: s.go("blog"))
        s.blog_grid(db.all("SELECT * FROM blog ORDER BY tgl DESC, id DESC LIMIT 3"), W)
        s.section("Social Hub", "Lihat Semua", lambda: s.go("social"))
        s.event_grid(db.all("SELECT * FROM event ORDER BY id LIMIT 3"), W)

    # ---------------------------------------------------------------- BLOG & EVENT
    def blog_grid(s, blogs, W, cols=3):
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        g.grid_columnconfigure(tuple(range(cols)), weight=1, uniform="bl")
        cw = (W - 12 * (cols - 1)) // cols - 6
        for i, b in enumerate(blogs):
            c = card(g)
            c.grid(row=i // cols, column=i % cols, sticky="nsew", padx=5, pady=5)
            im = pil_ctk(("blog", b["id"], cw), lambda b=b: rounded(make_blog_img(b["id"], (cw - 20) * 2, int((cw - 20) * .84)), 20), (cw - 20, int((cw - 20) * .42)))
            a = ctk.CTkLabel(c, text="", image=im, cursor="hand2")
            a.pack(padx=10, pady=(10, 8))
            ctk.CTkLabel(c, text=b["kategori"].upper(), font=F(9, True), text_color=ACC, anchor="w").pack(fill="x", padx=14)
            t = ctk.CTkLabel(c, text=short(b["judul"], 70), font=F(14, True), text_color=TEXT, wraplength=cw - 40, justify="left", anchor="w", cursor="hand2")
            t.pack(fill="x", padx=14, pady=(2, 4))
            ctk.CTkLabel(c, text=short(b["ringkasan"], 110), font=F(11), text_color=MUTED, wraplength=cw - 40, justify="left", anchor="w").pack(fill="x", padx=14)
            ctk.CTkLabel(c, text=fmt_dt(b["tgl"], "%d %b %Y"), font=F(10), text_color=MUTED, anchor="w").pack(fill="x", padx=14, pady=(6, 12))
            for w in (a, t):
                w.bind("<Button-1>", lambda e, id_=b["id"]: s.go("article", id=id_))

    def event_grid(s, evs, W, cols=3):
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        g.grid_columnconfigure(tuple(range(cols)), weight=1, uniform="ev")
        cw = (W - 12 * (cols - 1)) // cols - 6
        for i, e in enumerate(evs):
            c = card(g)
            c.grid(row=i // cols, column=i % cols, sticky="nsew", padx=5, pady=5)
            im = pil_ctk(("ev", e["id"], cw), lambda e=e: rounded(make_blog_img(e["id"] + 10, (cw - 20) * 2, int((cw - 20) * .54)), 20), (cw - 20, int((cw - 20) * .27)))
            ctk.CTkLabel(c, text="", image=im).pack(padx=10, pady=(10, 8))
            ctk.CTkLabel(c, text=e["judul"], font=F(13, True), text_color=TEXT, wraplength=cw - 40, justify="left", anchor="w", height=40).pack(fill="x", padx=14)
            ctk.CTkLabel(c, text="🗓  " + e["tanggal"], font=F(10), text_color=MUTED, wraplength=cw - 40, justify="left", anchor="w").pack(fill="x", padx=14, pady=(4, 0))
            ctk.CTkLabel(c, text="📍  " + e["lokasi"], font=F(10), text_color=MUTED, anchor="w").pack(fill="x", padx=14)
            n = s.db.event_count(e["id"])
            ctk.CTkLabel(c, text=f"👥  {n}+ sudah bergabung  •  kuota {e['kuota']}", font=F(10, True), text_color=ACC, anchor="w").pack(fill="x", padx=14, pady=(4, 6))
            fr = ctk.CTkFrame(c, fg_color="transparent")
            fr.pack(fill="x", padx=14, pady=(0, 12))
            ctk.CTkLabel(fr, text="Gratis" if not e["harga"] else rp(e["harga"]), font=F(14, True), text_color=PRI_D).pack(side="left")
            joined = s.logged() and s.db.event_joined(e["id"], s.owner)
            pbtn(fr, "✓ Terdaftar" if joined else "Daftar", (lambda: None) if joined else (lambda e=e: s.join_event(e)),
                 "soft" if joined else "pri", width=100, height=30, state="disabled" if joined else "normal").pack(side="right")

    def join_event(s, e):
        if not s.logged():
            return s.app.need_login("Masuk dulu untuk mendaftar acara.", s.cur)
        if s.db.event_count(e["id"]) >= e["kuota"]:
            return messagebox.showinfo("Kuota Penuh", "Maaf, kuota acara ini sudah penuh.")
        if e["harga"] and not messagebox.askyesno("Konfirmasi", f"Biaya pendaftaran {rp(e['harga'])}.\nLanjutkan pendaftaran? (simulasi pembayaran)"):
            return
        s.db.q("INSERT OR IGNORE INTO event_daftar VALUES(?,?)", (e["id"], s.owner))
        s.toast("✓ Berhasil mendaftar acara")
        s.refresh()

    def pg_social(s):
        s.head("Social Hub", "Ruang untuk berkumpul, belajar, dan berkarya bersama komunitas Bukuverse.")
        s.event_grid(s.db.all("SELECT * FROM event ORDER BY id"), s.avail())

    def pg_blog(s):
        s.head("Blog Bukuverse", "Rekomendasi bacaan, tips, dan cerita dari dunia buku.")
        s.blog_grid(s.db.all("SELECT * FROM blog ORDER BY tgl DESC, id DESC"), s.avail())

    def pg_article(s, id):
        b = s.db.one("SELECT * FROM blog WHERE id=?", (id,))
        if not b:
            return s.go("blog")
        W = min(s.avail(), 900)
        link_label(s.inner, "‹  Kembali ke Blog", lambda: s.go("blog"), size=12, bold=True).pack(anchor="w", pady=(0, 8))
        c = card(s.inner)
        c.pack(fill="x")
        im = pil_ctk(("blogh", b["id"], W), lambda: rounded(make_blog_img(b["id"], (W - 40) * 2, int((W - 40) * .60)), 20), (W - 40, int((W - 40) * .30)))
        ctk.CTkLabel(c, text="", image=im).pack(padx=20, pady=(20, 10))
        ctk.CTkLabel(c, text=b["kategori"].upper(), font=F(10, True), text_color=ACC, anchor="w").pack(fill="x", padx=28)
        ctk.CTkLabel(c, text=b["judul"], font=F(24, True), text_color=TEXT, wraplength=W - 80, justify="left", anchor="w").pack(fill="x", padx=28, pady=(2, 2))
        ctk.CTkLabel(c, text=f"{b['penulis']}  •  {fmt_dt(b['tgl'], '%d %B %Y')}", font=F(11), text_color=MUTED, anchor="w").pack(fill="x", padx=28, pady=(0, 10))
        for para in b["isi"].split("\n\n"):
            ctk.CTkLabel(c, text=para, font=F(13), text_color="#2B3158", wraplength=W - 80, justify="left", anchor="w").pack(fill="x", padx=28, pady=6)
        ctk.CTkFrame(c, height=14, fg_color="transparent").pack()

    # ---------------------------------------------------------------- KATALOG
    def pg_catalog(s, title=None, **f):
        db, W = s.db, s.avail()
        keys = ("q", "kategori", "tipe", "bahasa", "penerbit", "preorder", "sale", "new", "sort", "pmin", "pmax", "stok")
        f = {k: f.get(k) for k in keys}
        f["sort"] = f.get("sort") or "Terpopuler"
        s.flt = dict(f)
        if not title:
            title = (f'Hasil pencarian "{f["q"]}"' if f["q"] else (f["kategori"] or f["tipe"] or f["penerbit"] or "Semua Produk")).replace("*", "")
        qk = {k: v for k, v in f.items() if v}
        items = db.books(**qk)
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure(1, weight=1)
        # ---- filter
        fp = card(body, width=250)
        fp.configure(border_color="#D9D2FF", border_width=2, corner_radius=18)
        fp.grid(row=0, column=0, sticky="n", padx=(0, 14))
        GBtn(fp, "Filter Produk", w=218, h=44, size=13, pill=True, static=True, icon="sort", colors=((79, 70, 229), (236, 72, 153))).pack(padx=16, pady=(16, 4))
        cats = ["Semua", "Fiksi (semua)"] + [k["nama"] for k in db.categories()]
        cur_k = "Fiksi (semua)" if (f["kategori"] or "").endswith("*") else (f["kategori"] if f["kategori"] in cats else "Semua")
        vals = {}

        def combo(label, values, cur, key, col):
            ic_, lb_ = label
            ctk.CTkLabel(fp, text="  " + lb_, image=ctk_icon(ic_, col, 16), compound="left", font=F(11, True), text_color=col).pack(anchor="w", padx=20, pady=(8, 2))
            cb = cbx(fp, values=values, state="readonly", width=218, height=36, corner_radius=18, fg_color="#F7F5FF",
                     border_color="#C4B5FD")
            cb.set(cur if cur in values else values[0])
            cb.pack(padx=16)
            vals[key] = cb
        combo(("books", "Kategori"), cats, cur_k, "kategori", "#7C3AED")
        combo(("blocks", "Tipe"), ["Semua", "Buku", "E-Book", "Alat Tulis", "Tas", "Mainan"], f["tipe"] or "Semua", "tipe", "#DB2777")
        combo(("globe", "Bahasa"), ["Semua", "Indonesia", "English"], f["bahasa"] or "Semua", "bahasa", "#0284C7")
        ctk.CTkLabel(fp, text="  Rentang Harga (Rp)", image=ctk_icon("tag", "#059669", 16), compound="left", font=F(11, True), text_color="#059669").pack(anchor="w", padx=20, pady=(10, 2))
        pr = ctk.CTkFrame(fp, fg_color="transparent")
        pr.pack(padx=16, fill="x")
        ek = dict(width=103, height=36, corner_radius=18, fg_color="#F0FDF7", border_color="#A7F3D0")
        e1 = ctk.CTkEntry(pr, placeholder_text="Min", **ek)
        e2 = ctk.CTkEntry(pr, placeholder_text="Maks", **ek)
        e1.pack(side="left")
        e2.pack(side="right")
        if f["pmin"]:
            e1.insert(0, str(f["pmin"]))
        if f["pmax"]:
            e2.insert(0, str(f["pmax"]))
        cks = {}
        ctk.CTkFrame(fp, height=2, fg_color="#EDE9FE").pack(fill="x", padx=18, pady=(14, 4))
        for key, lb, col in (("sale", "Hanya yang diskon", "#EF4444"), ("stok", "Stok tersedia", "#10B981"),
                             ("preorder", "Pre-Order saja", "#F59E0B"), ("new", "New Arrival (75 hari)", "#7C3AED")):
            v = tk.BooleanVar(value=bool(f[key]))
            ctk.CTkSwitch(fp, text=lb, variable=v, font=F(11, True), text_color=TEXT, fg_color="#A8A3CC", progress_color=col,
                          button_color="#FFFFFF", button_hover_color="#F3F0FF", switch_width=44, switch_height=22).pack(anchor="w", padx=18, pady=(8, 0))
            cks[key] = v

        def apply(reset=False):
            if reset:
                return s.go("catalog", title="Semua Produk")
            kat = vals["kategori"].get()
            kat = None if kat == "Semua" else ("Fiksi*" if kat == "Fiksi (semua)" else kat)
            nf = dict(q=f["q"], kategori=kat, tipe=None if vals["tipe"].get() == "Semua" else vals["tipe"].get(),
                      bahasa=None if vals["bahasa"].get() == "Semua" else vals["bahasa"].get(), penerbit=f["penerbit"],
                      pmin=parse_num(e1.get()) or None, pmax=parse_num(e2.get()) or None, sort=f["sort"],
                      **{k: v.get() or None for k, v in cks.items()})
            s.go("catalog", **nf)
        GBtn(fp, "Terapkan Filter", apply, w=218, h=42, size=12, pill=True, icon="search", colors=((124, 58, 237), (236, 72, 153))).pack(padx=16, pady=(16, 6))
        pbtn(fp, "↺  Reset", lambda: apply(True), "soft", height=34, corner_radius=17).pack(fill="x", padx=16, pady=(0, 16))
        # ---- hasil
        rt = ctk.CTkFrame(body, fg_color="transparent")
        rt.grid(row=0, column=1, sticky="nsew")
        hd = ctk.CTkFrame(rt, fg_color="transparent")
        hd.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(hd, text=title, font=F(22, True), text_color=TEXT).pack(side="left")
        ctk.CTkLabel(hd, text=f"   {len(items)} produk", font=F(12), text_color=MUTED).pack(side="left")
        # ---- bar urutkan: kartu lembut berisi pil berwarna + ikon; pilihan aktif bergradasi
        sbar = ctk.CTkFrame(rt, fg_color="#F7F5FF", corner_radius=18, border_width=1, border_color="#DDD6FE")
        sbar.pack(fill="x", pady=(0, 12))
        wide = (W - 264) >= 800
        lab = ctk.CTkFrame(sbar, fg_color="transparent")
        lab.pack(side="left", padx=(16, 4), pady=12) if wide else lab.pack(anchor="w", padx=16, pady=(10, 0))
        ctk.CTkLabel(lab, text="", image=ctk_icon("sort", "#7C3AED", 18), width=20).pack(side="left")
        ctk.CTkLabel(lab, text=" Urutkan", font=F(12, True), text_color="#5B21B6").pack(side="left")
        pf = ctk.CTkFrame(sbar, fg_color="transparent")
        pf.pack(side="left", padx=(6, 12), pady=10) if wide else pf.pack(anchor="w", padx=12, pady=(6, 10))
        for j, (v, lb_, ic_, c1_, c2_) in enumerate(SORT_PILLS):
            nb_ = NavPill(pf, lb_, lambda v=v: s.go("catalog", title=title, **dict(f, sort=v)), c1_, c2_, icon=ic_, size=11, pad=26)
            nb_.set_active(v == f["sort"])
            nb_.grid(row=j // 6 if wide else j // 3, column=j % 6 if wide else j % 3, padx=3, pady=3)
        if not items:
            c = card(rt)
            c.pack(fill="x", pady=10)
            ctk.CTkLabel(c, text="🔎", font=F(46)).pack(pady=(26, 0))
            ctk.CTkLabel(c, text="Produk tidak ditemukan", font=F(16, True), text_color=TEXT).pack()
            ctk.CTkLabel(c, text="Coba kata kunci lain atau longgarkan filter di sebelah kiri.", font=F(11), text_color=MUTED).pack(pady=(2, 26))
            return
        grid = ctk.CTkFrame(rt, fg_color="transparent")
        grid.pack(fill="x")
        cols = max(2, (W - 290) // 192)
        state = {"n": 0}
        more = pbtn(rt, "Muat Lebih Banyak", lambda: fill(), "soft", width=220, height=40)

        def fill():
            for b in items[state["n"]:state["n"] + 24]:
                i = state["n"]
                BookCard(s, grid, b, 176).grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="n")
                state["n"] += 1
            if state["n"] < len(items):
                more.pack(pady=14)
            else:
                more.pack_forget()
        fill()

    # ---------------------------------------------------------------- DETAIL
    def pg_detail(s, id, tab="Deskripsi"):
        db, W = s.db, s.avail()
        b = db.book(id)
        if not b:
            return s.go("home")
        link_label(s.inner, f"Beranda  ›  {b['kategori']}  ›  {short(b['judul'], 50)}", lambda: s.go("catalog", kategori=b["kategori"], title=b["kategori"]),
                   color=MUTED, size=11).pack(anchor="w", pady=(0, 8))
        top = card(s.inner)
        top.pack(fill="x")
        top.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(top, text="", image=cover_ctk(b, 300, 440, 16)).grid(row=0, column=0, padx=24, pady=24, sticky="n")
        r = ctk.CTkFrame(top, fg_color="transparent")
        r.grid(row=0, column=1, sticky="nsew", padx=(0, 24), pady=24)
        ebook = b["tipe"] == "E-Book"
        ctk.CTkLabel(r, text=b["tipe"].upper() + ("  •  PRE-ORDER" if b["preorder"] else ""), font=F(10, True), text_color=ACC, anchor="w").pack(fill="x")
        ctk.CTkLabel(r, text=b["judul"], font=F(26, True), text_color=TEXT, wraplength=max(420, W - 460), justify="left", anchor="w").pack(fill="x", pady=(2, 4))
        meta = ctk.CTkFrame(r, fg_color="transparent")
        meta.pack(fill="x")
        if b["tipe"] in ("Buku", "E-Book"):
            ctk.CTkLabel(meta, text="oleh ", font=F(12), text_color=MUTED).pack(side="left")
            link_label(meta, b["penulis"], lambda: s.go("catalog", q=b["penulis"], title=b["penulis"]), size=12, bold=True).pack(side="left")
            ctk.CTkLabel(meta, text="   •   ", font=F(12), text_color=MUTED).pack(side="left")
        link_label(meta, b["penerbit"], lambda: s.go("catalog", penerbit=b["penerbit"], title=b["penerbit"]), size=12, bold=True).pack(side="left")
        ctk.CTkLabel(r, text=f"{rating_txt(b)}  ({b['rating_n']} ulasan)   •   {sold_fmt(b['terjual'])} terjual", font=F(12, True), text_color="#B45309", anchor="w").pack(fill="x", pady=(6, 10))
        pf = ctk.CTkFrame(r, fg_color="#F7F8FF", corner_radius=14)
        pf.pack(fill="x")
        ctk.CTkLabel(pf, text=rp(b["final"]), font=F(30, True), text_color=PRI_D).pack(side="left", padx=(18, 10), pady=12)
        if b["diskon"]:
            ctk.CTkLabel(pf, text=rp(b["harga"]), font=ctk.CTkFont(family="Segoe UI", size=14, overstrike=True), text_color=MUTED).pack(side="left")
            ctk.CTkLabel(pf, text=f"HEMAT {b['diskon']}%", font=F(11, True), text_color="white", fg_color=CORAL, corner_radius=10, height=24, padx=10).pack(side="left", padx=10)
        if ebook:
            stok_t, stok_c = "📱 Versi digital — langsung bisa dibaca setelah pembayaran", GREEN
        elif b["stok"] <= 0:
            stok_t, stok_c = "Stok habis", CORAL
        elif b["preorder"]:
            stok_t, stok_c = f"📦 Pre-Order ({b['po_tanggal']}) • stok {b['stok']}", ACC
        else:
            stok_t, stok_c = (f"⚠ Stok tinggal {b['stok']}" if b["stok"] <= 10 else f"✔ Stok tersedia ({b['stok']})"), (AMBER if b["stok"] <= 10 else GREEN)
        ctk.CTkLabel(r, text=stok_t, font=F(12, True), text_color=stok_c, anchor="w").pack(fill="x", pady=(10, 8))
        qr = ctk.CTkFrame(r, fg_color="transparent")
        qr.pack(fill="x")
        ctk.CTkLabel(qr, text="Jumlah", font=F(12, True), text_color=MUTED).pack(side="left", padx=(0, 10))
        s.qty = stepper(qr, 1, lambda n: None, hi=1 if ebook else max(1, min(99, b["stok"])))
        s.qty.pack(side="left")
        ab = ctk.CTkFrame(r, fg_color="transparent")
        ab.pack(fill="x", pady=14)
        off = (not ebook) and b["stok"] <= 0
        pbtn(ab, "＋  Keranjang", lambda: s.add_cart(b["id"], s.qty.get()), "out", width=170, height=46, font=F(13, True),
             state="disabled" if off else "normal").pack(side="left")
        pbtn(ab, "Beli Sekarang", lambda: (s.add_cart(b["id"], s.qty.get()) and s.go("cart")), "cta", width=170, height=46, font=F(13, True),
             state="disabled" if off else "normal").pack(side="left", padx=10)
        wb = pbtn(ab, "♥ Wishlist" if s.is_wished(b["id"]) else "♡ Wishlist", lambda: None, "soft", width=130, height=46)

        def tw():
            on = s.toggle_wish(b["id"])
            if on is not None:
                wb.configure(text="♥ Wishlist" if on else "♡ Wishlist")
        wb.configure(command=tw)
        wb.pack(side="left")
        ft = ctk.CTkFrame(r, fg_color="transparent")
        ft.pack(fill="x")
        for t in ("🚚 Gratis ongkir min. " + rp(db.settings()["gratis_ongkir"]), "✔ 100% Original", "↩ Retur 7 hari"):
            ctk.CTkLabel(ft, text=t, font=F(11), text_color=MUTED, fg_color="#F7F8FF", corner_radius=10, padx=10, height=28).pack(side="left", padx=(0, 8))
        # tab
        revs = db.reviews(b["id"])
        tabs = ["Deskripsi", "Detail Produk", f"Ulasan ({len(revs)})"]
        tv = tk.StringVar(value=tab if tab in tabs else (tabs[2] if tab == "Ulasan" else tabs[0]))
        tb = ctk.CTkFrame(s.inner, fg_color="transparent")
        tb.pack(fill="x", pady=(22, 8))
        tf = card(s.inner)
        tf.pack(fill="x")

        def show(_=None):
            for w in tf.winfo_children():
                w.destroy()
            v = tv.get()
            if v == "Deskripsi":
                ctk.CTkLabel(tf, text=b["deskripsi"] or "-", font=F(13), text_color="#2B3158", wraplength=max(500, W - 120), justify="left", anchor="w").pack(fill="x", padx=24, pady=22)
            elif v == "Detail Produk":
                berat = f"{int(200 + (b['halaman'] or 0) * 1.2)} gram" if b["tipe"] == "Buku" else ("-" if ebook else "300 gram")
                rows = [("Kode / ISBN", b["kode"]), ("Penulis", b["penulis"]), ("Penerbit", b["penerbit"]), ("Kategori", b["kategori"]),
                        ("Tipe", b["tipe"]), ("Bahasa", b["bahasa"]), ("Jumlah Halaman", str(b["halaman"] or "-")),
                        ("Tahun Terbit", str(b["tahun"] or "-")), ("Berat", berat)]
                for i, (k, v_) in enumerate(rows):
                    rw = ctk.CTkFrame(tf, fg_color="#F7F8FF" if i % 2 == 0 else "transparent", corner_radius=8)
                    rw.pack(fill="x", padx=18, pady=(14 if i == 0 else 0, 14 if i == len(rows) - 1 else 0))
                    ctk.CTkLabel(rw, text=k, font=F(12, True), text_color=MUTED, width=180, anchor="w").pack(side="left", padx=12, pady=6)
                    ctk.CTkLabel(rw, text=v_, font=F(12), text_color=TEXT, anchor="w").pack(side="left")
            else:
                s.reviews_ui(tf, b, revs)
        sg = seg(tb, tabs, variable=tv, command=show, sel=PRI, width=420, height=34)
        sg.pack(anchor="w")
        show()
        rel = db.books(kategori=b["kategori"], exclude=b["id"], limit=12)
        if rel:
            s.section("Mungkin Anda Suka")
            HRow(s, s.inner, rel).pack(fill="x")

    def reviews_ui(s, tf, b, revs):
        if s.logged() and s.db.has_bought(s.owner, b["id"]):
            fm = ctk.CTkFrame(tf, fg_color="#F7F8FF", corner_radius=12)
            fm.pack(fill="x", padx=18, pady=(18, 8))
            ctk.CTkLabel(fm, text="Tulis ulasan Anda", font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 4))
            rr = ctk.CTkFrame(fm, fg_color="transparent")
            rr.pack(fill="x", padx=14)
            cb = cbx(rr, values=["5 ★★★★★", "4 ★★★★", "3 ★★★", "2 ★★", "1 ★"], state="readonly", width=130, height=32)
            cb.set("5 ★★★★★")
            cb.pack(side="left")
            te = ctk.CTkEntry(rr, placeholder_text="Bagikan pendapat Anda tentang produk ini…", height=32)
            te.pack(side="left", fill="x", expand=True, padx=8)

            def send():
                if not te.get().strip():
                    return messagebox.showwarning("Ulasan", "Tulis komentar ulasan terlebih dahulu.")
                s.db.add_review(b["id"], s.owner, int(cb.get()[0]), te.get().strip())
                s.toast("✓ Terima kasih atas ulasan Anda")
                s.go("detail", id=b["id"], tab="Ulasan")
            pbtn(rr, "Kirim", send, "pri", width=80, height=32).pack(side="left")
            ctk.CTkFrame(fm, height=10, fg_color="transparent").pack()
        else:
            ctk.CTkLabel(tf, text="Ulasan hanya dapat ditulis oleh pembeli yang pesanannya sudah selesai.", font=F(11), text_color=MUTED).pack(anchor="w", padx=22, pady=(16, 4))
        if not revs:
            ctk.CTkLabel(tf, text="Belum ada ulasan.", font=F(12), text_color=MUTED).pack(pady=24)
        for r in revs[:12]:
            c = ctk.CTkFrame(tf, fg_color="transparent")
            c.pack(fill="x", padx=22, pady=6)
            ctk.CTkLabel(c, text="★" * r["rating"] + "☆" * (5 - r["rating"]), font=F(13, True), text_color=AMBER).pack(anchor="w")
            ctk.CTkLabel(c, text=r["teks"], font=F(12), text_color=TEXT, anchor="w", justify="left", wraplength=900).pack(anchor="w")
            ctk.CTkLabel(c, text=f"{r['nama']}  •  {fmt_dt(r['tgl'], '%d %b %Y')}", font=F(10), text_color=MUTED).pack(anchor="w")
        ctk.CTkFrame(tf, height=12, fg_color="transparent").pack()



# ================================================================== TOKO: keranjang, checkout, pesanan, dll
class _More:
    # ---------------------------------------------------------------- KERANJANG
    def pg_cart(s):
        db = s.db
        items = db.cart(s.owner)
        s.head("Keranjang Belanja")
        if not items:
            return s.empty("🛒", "Keranjang masih kosong", "Yuk, temukan buku favoritmu dan tambahkan ke keranjang.")
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure(0, weight=1)
        lf = ctk.CTkFrame(body, fg_color="transparent")
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        for b in items:
            c = card(lf)
            c.pack(fill="x", pady=5)
            ctk.CTkLabel(c, text="", image=cover_ctk(b, 66, 97, 8), cursor="hand2").pack(side="left", padx=12, pady=12)
            mid = ctk.CTkFrame(c, fg_color="transparent")
            mid.pack(side="left", fill="x", expand=True, pady=10)
            link_label(mid, short(b["judul"], 60), lambda i=b["id"]: s.go("detail", id=i), color=TEXT, size=13, bold=True).pack(anchor="w")
            ctk.CTkLabel(mid, text=f"{b['penulis']}  •  {b['tipe']}", font=F(10), text_color=MUTED).pack(anchor="w")
            pr = ctk.CTkFrame(mid, fg_color="transparent")
            pr.pack(anchor="w", pady=(4, 0))
            ctk.CTkLabel(pr, text=rp(b["final"]), font=F(14, True), text_color=PRI_D).pack(side="left")
            if b["diskon"]:
                ctk.CTkLabel(pr, text=rp(b["harga"]), font=ctk.CTkFont(family="Segoe UI", size=10, overstrike=True), text_color=MUTED).pack(side="left", padx=6)
            rt = ctk.CTkFrame(c, fg_color="transparent")
            rt.pack(side="right", padx=14)
            ebook = b["tipe"] == "E-Book"

            def chg(n, i=b["id"]):
                try:
                    db.cart_set(s.owner, i, n)
                except ValueError as e:
                    messagebox.showwarning("Stok", str(e))
                s.refresh()
            if not ebook:
                stepper(rt, b["qty"], chg, hi=max(1, b["stok"])).pack(pady=(14, 4))
            ctk.CTkLabel(rt, text=rp(b["final"] * b["qty"]), font=F(12, True), text_color=TEXT).pack()
            link_label(rt, "🗑 Hapus", lambda i=b["id"]: (db.cart_del(s.owner, i), s.refresh()), color=CORAL, size=10).pack(pady=(2, 0))
        sub = sum(b["final"] * b["qty"] for b in items)
        sm = card(body, width=340)
        sm.grid(row=0, column=1, sticky="n")
        ctk.CTkLabel(sm, text="Ringkasan Belanja", font=F(16, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 8))
        ctk.CTkLabel(sm, text="Kode Voucher", font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18)
        vr = ctk.CTkFrame(sm, fg_color="transparent")
        vr.pack(fill="x", padx=18, pady=4)
        ve = ctk.CTkEntry(vr, placeholder_text="Masukkan kode", height=34)
        ve.pack(side="left", fill="x", expand=True)
        if s.voucher:
            ve.insert(0, s.voucher)
        msg = ctk.CTkLabel(sm, text="", font=F(10, True), wraplength=300, justify="left", anchor="w")
        msg.pack(fill="x", padx=18)
        dl = ctk.CTkLabel(sm, text="", font=F(12), text_color=GREEN)

        def calc(*_):
            s.voucher = ve.get().strip().upper()
            v = db.check_voucher(s.voucher, sub, 0) if s.voucher else None
            d = v["diskon"] if v and v["ok"] else 0
            msg.configure(text=v["msg"] if v else "", text_color=GREEN if (v and v["ok"]) else CORAL)
            dl.configure(text=f"Diskon voucher: -{rp(d)}" if d else "")
            tl.configure(text=rp(sub - d))
        pbtn(vr, "Pakai", calc, "soft", width=64, height=34).pack(side="left", padx=(6, 0))
        ctk.CTkLabel(sm, text="Voucher tersedia:", font=F(10), text_color=MUTED).pack(anchor="w", padx=18, pady=(6, 0))
        vf = ctk.CTkFrame(sm, fg_color="transparent")
        vf.pack(fill="x", padx=14)
        for v in db.all("SELECT kode FROM voucher WHERE aktif=1 LIMIT 4"):
            pbtn(vf, v["kode"], lambda k=v["kode"]: (ve.delete(0, "end"), ve.insert(0, k), calc()), "ghost", height=24, width=10, font=F(10, True)).pack(side="left", padx=2)
        ctk.CTkFrame(sm, height=1, fg_color=BORDER).pack(fill="x", padx=18, pady=10)
        r1 = ctk.CTkFrame(sm, fg_color="transparent")
        r1.pack(fill="x", padx=18)
        ctk.CTkLabel(r1, text=f"Subtotal ({sum(b['qty'] for b in items)} barang)", font=F(12), text_color=MUTED).pack(side="left")
        ctk.CTkLabel(r1, text=rp(sub), font=F(12, True), text_color=TEXT).pack(side="right")
        dl.pack(anchor="e", padx=18)
        r2 = ctk.CTkFrame(sm, fg_color="transparent")
        r2.pack(fill="x", padx=18, pady=(8, 0))
        ctk.CTkLabel(r2, text="Total", font=F(14, True), text_color=TEXT).pack(side="left")
        tl = ctk.CTkLabel(r2, text="", font=F(20, True), text_color=PRI_D)
        tl.pack(side="right")
        ctk.CTkLabel(sm, text="Ongkos kirim dihitung di halaman berikutnya", font=F(10), text_color=MUTED).pack(anchor="e", padx=18)
        calc()
        pbtn(sm, "Lanjut ke Pembayaran  →", lambda: (s.voucher_save(ve), s.go("checkout")) if s.logged() else s.app.need_login("Masuk untuk melanjutkan ke pembayaran.", ("cart", {})),
             "cta", height=46, font=F(13, True)).pack(fill="x", padx=18, pady=(14, 8))
        pbtn(sm, "Lanjut Belanja", lambda: s.go("home"), "ghost", height=30).pack(pady=(0, 14))

    def voucher_save(s, ve):
        s.voucher = ve.get().strip().upper()

    # ---------------------------------------------------------------- CHECKOUT
    def pg_checkout(s):
        db, u = s.db, s.app.user
        items = db.cart(s.owner)
        if not s.logged():
            return s.app.need_login("Masuk untuk melanjutkan.", ("cart", {}))
        if not items:
            return s.go("cart")
        s.head("Checkout", "Lengkapi alamat, pilih pengiriman & pembayaran.")
        fisik = any(b["tipe"] != "E-Book" for b in items)
        ebook_only = not fisik
        sub = sum(b["final"] * b["qty"] for b in items)
        gratis = int(db.settings()["gratis_ongkir"])
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure(0, weight=1)
        lf = ctk.CTkFrame(body, fg_color="transparent")
        lf.grid(row=0, column=0, sticky="nsew", padx=(0, 14))

        def block(t):
            c = card(lf)
            c.pack(fill="x", pady=6)
            ctk.CTkLabel(c, text=t, font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 6))
            return c
        c1 = block("📍  Penerima & Alamat" if fisik else "👤  Data Pembeli")
        ent = {}
        for key, lb, val in (("nama", "Nama penerima", u["nama"]), ("hp", "No. HP", u["hp"]), ("alamat", "Alamat lengkap", u["alamat"]), ("kota", "Kota / Kabupaten", u["kota"])):
            if key in ("alamat", "kota") and not fisik:
                continue
            ctk.CTkLabel(c1, text=lb, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18)
            e = ctk.CTkEntry(c1, height=34)
            e.pack(fill="x", padx=18, pady=(0, 8))
            e.insert(0, val or "")
            ent[key] = e
        ctk.CTkFrame(c1, height=4, fg_color="transparent").pack()
        kur = tk.StringVar(value=SHIP[0][0])
        pay = tk.StringVar(value=PAY[3])
        res = {}

        def recalc(*_):
            ong_base = dict(SHIP)[kur.get()] if fisik else 0
            ong = 0 if (fisik and sub >= gratis) else ong_base
            v = db.check_voucher(s.voucher, sub, ong) if s.voucher else None
            ok = bool(v and v["ok"])
            d, od = (v["diskon"], v["ongkir"]) if ok else (0, 0)
            res.update(ongkir=ong - od, diskon=d, total=max(0, sub - d + ong - od), ok=ok)
            lb_ong.configure(text="GRATIS" if (fisik and ong - od == 0) else rp(ong - od))
            lb_dis.configure(text="-" + rp(d))
            lb_tot.configure(text=rp(res["total"]))
            vmsg.configure(text=v["msg"] if v else "", text_color=GREEN if ok else CORAL)
        if fisik:
            c2 = block("🚚  Pengiriman")
            for nm, hg in SHIP:
                ctk.CTkRadioButton(c2, text=f"{nm}   —   {rp(hg)}", variable=kur, value=nm, command=recalc, fg_color=PRI, hover_color=PRI_D,
                                   font=F(12)).pack(anchor="w", padx=18, pady=4)
            ctk.CTkLabel(c2, text=f"Gratis ongkir otomatis untuk belanja min. {rp(gratis)}", font=F(10), text_color=GREEN).pack(anchor="w", padx=18, pady=(2, 12))
        c3 = block("💳  Metode Pembayaran")
        for m in PAY:
            off = ebook_only and m.startswith("COD")
            ctk.CTkRadioButton(c3, text=m + ("  (tidak tersedia untuk e-book)" if off else ""), variable=pay, value=m, fg_color=PRI, hover_color=PRI_D,
                               font=F(12), state="disabled" if off else "normal").pack(anchor="w", padx=18, pady=4)
        ctk.CTkFrame(c3, height=8, fg_color="transparent").pack()
        c4 = block("🏷  Voucher")
        vr = ctk.CTkFrame(c4, fg_color="transparent")
        vr.pack(fill="x", padx=18)
        ve = ctk.CTkEntry(vr, placeholder_text="Kode voucher", height=34)
        ve.pack(side="left", fill="x", expand=True)
        if s.voucher:
            ve.insert(0, s.voucher)
        pbtn(vr, "Pakai", lambda: (setattr(s, "voucher", ve.get().strip().upper()), recalc()), "soft", width=70, height=34).pack(side="left", padx=6)
        vmsg = ctk.CTkLabel(c4, text="", font=F(11, True), anchor="w")
        vmsg.pack(fill="x", padx=18, pady=(4, 14))
        sm = card(body, width=360)
        sm.grid(row=0, column=1, sticky="n")
        ctk.CTkLabel(sm, text="Ringkasan Pesanan", font=F(16, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 8))
        for b in items:
            r = ctk.CTkFrame(sm, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=2)
            ctk.CTkLabel(r, text="", image=cover_ctk(b, 34, 50, 5)).pack(side="left")
            ctk.CTkLabel(r, text=f"{short(b['judul'], 26)}\n{b['qty']} × {rp(b['final'])}", font=F(10), text_color=TEXT, justify="left", anchor="w").pack(side="left", padx=8)
            ctk.CTkLabel(r, text=rp(b["final"] * b["qty"]), font=F(11, True), text_color=TEXT).pack(side="right")
        ctk.CTkFrame(sm, height=1, fg_color=BORDER).pack(fill="x", padx=18, pady=10)

        def line(t, big=False):
            r = ctk.CTkFrame(sm, fg_color="transparent")
            r.pack(fill="x", padx=18, pady=2)
            ctk.CTkLabel(r, text=t, font=F(14 if big else 12, big), text_color=TEXT if big else MUTED).pack(side="left")
            v = ctk.CTkLabel(r, text="", font=F(20 if big else 12, True), text_color=PRI_D if big else TEXT)
            v.pack(side="right")
            return v
        line("Subtotal").configure(text=rp(sub))
        lb_ong = line("Ongkos kirim")
        lb_dis = line("Diskon voucher")
        lb_tot = line("Total Bayar", True)
        recalc()

        def place():
            info = {k: e.get().strip() for k, e in ent.items()}
            info.setdefault("alamat", "-")
            info.setdefault("kota", "-")
            if not info["nama"] or not info["hp"] or (fisik and (not info["alamat"] or not info["kota"])):
                return messagebox.showwarning("Data Belum Lengkap", "Lengkapi nama, no. HP" + (", alamat, dan kota." if fisik else "."))
            if not re.fullmatch(r"[0-9+\-\s]{8,16}", info["hp"]):
                return messagebox.showwarning("No. HP Tidak Valid", "Masukkan nomor HP yang benar (8-16 digit).")
            m = pay.get()
            status = "Dikemas" if m.startswith("COD") else "Menunggu Pembayaran"
            try:
                pid = db.create_order(s.owner, [dict(id=b["id"], judul=b["judul"], tipe=b["tipe"], final=b["final"], qty=b["qty"]) for b in items], info,
                                      kur.get() if fisik else "Digital", res["ongkir"], m, s.voucher if res["ok"] else "", res["diskon"], status)
            except ValueError as e:
                return messagebox.showerror("Stok Tidak Cukup", str(e))
            if fisik and not u["alamat"]:
                db.update_profile(s.owner, u["nama"], u["email"], info["hp"], info["alamat"], info["kota"])
                s.app.user = db.get_user(s.owner)
            db.cart_clear(s.owner)
            s.voucher = ""
            s.go("orders")
            if status == "Menunggu Pembayaran":
                PaymentWin(s.app, pid, lambda: s.go("orders"))
            else:
                messagebox.showinfo("Pesanan Dibuat", "Pesanan COD berhasil dibuat. Siapkan pembayaran saat kurir tiba.")
        pbtn(sm, "Buat Pesanan", place, "cta", height=48, font=F(14, True)).pack(fill="x", padx=18, pady=(14, 6))
        pbtn(sm, "‹ Kembali ke Keranjang", lambda: s.go("cart"), "ghost", height=30).pack(pady=(0, 14))

    # ---------------------------------------------------------------- PESANAN
    def pg_orders(s, status="Semua"):
        if not s.logged():
            return s.app.need_login("Masuk untuk melihat pesanan Anda.", ("home", {}))
        s.head("Pesanan Saya")
        sv = tk.StringVar(value=status)
        seg(s.inner, ["Semua", "Belum Bayar", "Dikemas", "Dikirim", "Selesai", "Dibatalkan"], variable=sv, sel=PRI, width=640, height=34,
            command=lambda v: s.go("orders", status=v)).pack(anchor="w", pady=(0, 10))
        st = {"Belum Bayar": "Menunggu Pembayaran"}.get(status, status)
        os_ = s.db.orders(user=s.owner, status=st)
        if not os_:
            return s.empty("🧾", "Belum ada pesanan", "Pesanan Anda akan tampil di sini.")
        for o in os_:
            o = s.db.order(o["id"])
            c = card(s.inner)
            c.pack(fill="x", pady=6)
            h = ctk.CTkFrame(c, fg_color="#F7F8FF", corner_radius=12)
            h.pack(fill="x", padx=8, pady=8)
            ctk.CTkLabel(h, text=f"🧾  {o['no']}   •   {fmt_dt(o['tgl'])}", font=F(12, True), text_color=TEXT).pack(side="left", padx=12, pady=8)
            status_pill(h, o["status"]).pack(side="right", padx=12)
            for it in o["items"][:3]:
                r = ctk.CTkFrame(c, fg_color="transparent")
                r.pack(fill="x", padx=16, pady=3)
                bk = dict(id=it["bid"], judul=it["judul"], penulis=it["penulis"] or "", kategori=it["kategori"] or "", tipe=it["tipe"], cover=it["cover"] or "", penerbit=it["penerbit"])
                ctk.CTkLabel(r, text="", image=cover_ctk(bk, 44, 64, 6)).pack(side="left")
                ctk.CTkLabel(r, text=f"{short(it['judul'], 70)}\n{it['qty']} × {rp(it['harga'])}", font=F(11), text_color=TEXT, justify="left", anchor="w").pack(side="left", padx=10)
            if len(o["items"]) > 3:
                ctk.CTkLabel(c, text=f"+ {len(o['items']) - 3} produk lainnya", font=F(10), text_color=MUTED).pack(anchor="w", padx=16)
            f = ctk.CTkFrame(c, fg_color="transparent")
            f.pack(fill="x", padx=16, pady=(8, 14))
            ctk.CTkLabel(f, text="Total Pesanan: ", font=F(12), text_color=MUTED).pack(side="left")
            ctk.CTkLabel(f, text=rp(o["total"]), font=F(16, True), text_color=PRI_D).pack(side="left")
            if o["resi"]:
                ctk.CTkLabel(f, text=f"   Resi: {o['resi']}", font=F(11), text_color=MUTED).pack(side="left")
            bt = ctk.CTkFrame(f, fg_color="transparent")
            bt.pack(side="right")
            pbtn(bt, "Detail / Nota", lambda i=o["id"]: OrderWin(s.app, i), "soft", width=110, height=32).pack(side="left", padx=3)
            if o["status"] == "Menunggu Pembayaran":
                pbtn(bt, "Bayar Sekarang", lambda i=o["id"]: PaymentWin(s.app, i, s.refresh), "cta", width=120, height=32).pack(side="left", padx=3)
                pbtn(bt, "Batalkan", lambda i=o["id"]: s.cancel(i), "danger", width=84, height=32).pack(side="left", padx=3)
            elif o["status"] == "Dikirim":
                pbtn(bt, "Lacak", lambda o=o: s.track(o), "out", width=80, height=32).pack(side="left", padx=3)
                pbtn(bt, "Pesanan Diterima", lambda i=o["id"]: (s.db.set_status(i, "Selesai"), s.toast("✓ Pesanan selesai"), s.refresh()), "pri", width=130, height=32).pack(side="left", padx=3)
            elif o["status"] == "Selesai":
                pbtn(bt, "Beri Ulasan", lambda o=o: s.go("detail", id=o["items"][0]["buku_id"], tab="Ulasan"), "out", width=100, height=32).pack(side="left", padx=3)
                pbtn(bt, "Beli Lagi", lambda o=o: s.reorder(o), "pri", width=90, height=32).pack(side="left", padx=3)

    def cancel(s, id_):
        if messagebox.askyesno("Batalkan Pesanan", "Yakin ingin membatalkan pesanan ini?"):
            s.db.cancel_order(id_)
            s.toast("Pesanan dibatalkan")
            s.refresh()

    def track(s, o):
        messagebox.showinfo("Lacak Pesanan", f"Resi: {o['resi'] or '-'}\nKurir: {o['kurir']}\n\n✔ Pesanan dikemas\n✔ Diserahkan ke kurir\n➜ Dalam perjalanan ke {o['kota']}")

    def reorder(s, o):
        for it in o["items"]:
            try:
                s.db.cart_add(s.owner, it["buku_id"], it["qty"])
            except Exception:
                pass
        s.go("cart")

    # ---------------------------------------------------------------- WISHLIST & DIGITAL
    def pg_wishlist(s):
        if not s.logged():
            return s.app.need_login("Masuk untuk melihat wishlist.", ("home", {}))
        s.head("Wishlist Saya", "Buku yang Anda simpan untuk nanti.")
        ids = s.db.wish_ids(s.owner)
        bs = s.db.books(ids=ids)
        if not bs:
            return s.empty("♡", "Wishlist masih kosong", "Tekan ikon hati pada buku untuk menyimpannya di sini.")
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        cols = max(2, s.avail() // 192)
        for i, b in enumerate(bs):
            BookCard(s, g, b).grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="n")

    def pg_digital(s):
        W = s.avail()
        dh = int(W * .20)
        cv = s.db.books(tipe="E-Book", sort="Terpopuler", limit=3)
        ctk.CTkLabel(s.inner, text="", image=pil_ctk(("digb", W, dh, tuple(c["id"] for c in cv)), lambda: make_digital_banner(W * 2, dh * 2, cv), (W, dh))).pack()
        if s.logged():
            own = s.db.owned_ebooks(s.owner)
            s.section("Koleksi E-Book Saya")
            if not own:
                ctk.CTkLabel(s.inner, text="Anda belum memiliki e-book. Beli e-book di bawah dan langsung baca setelah pembayaran.", font=F(12), text_color=MUTED).pack(anchor="w")
            g = ctk.CTkFrame(s.inner, fg_color="transparent")
            g.pack(fill="x")
            cols = max(2, W // 192)
            for i, b in enumerate(own):
                c = card(g)
                c.grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="n")
                ctk.CTkLabel(c, text="", image=cover_ctk(b, 156, 229)).pack(padx=10, pady=(10, 6))
                ctk.CTkLabel(c, text=short(b["judul"].replace(" (E-Book)", ""), 34), font=F(11, True), text_color=TEXT, wraplength=156, height=34, anchor="nw", justify="left").pack(padx=12)
                pbtn(c, "📖  Baca", lambda b=b: ReaderWin(s.app, b), "pri", height=32).pack(fill="x", padx=10, pady=(4, 10))
        s.section("Toko E-Book", "Lihat Semua", lambda: s.go("catalog", tipe="E-Book", title="E-Book", nav="digital"))
        HRow(s, s.inner, s.db.books(tipe="E-Book", sort="Terpopuler")).pack(fill="x")

    # ---------------------------------------------------------------- PROMO, TOKO, KONTAK, INFO, PROFIL
    def pg_promo(s):
        W = s.avail()
        s.head("Promo & Voucher", "Pakai kode voucher saat checkout untuk potongan harga & gratis ongkir.")
        promos = s.db.all("SELECT * FROM promo WHERE aktif=1 ORDER BY id")
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        bw = (W - 20) // 2
        bh = int(bw * .36)
        g.grid_columnconfigure((0, 1), weight=1)
        for i, p in enumerate(promos):
            lb = ctk.CTkLabel(g, text="", image=s.promo_img(p, bw, bh, i), cursor="hand2")
            lb.grid(row=i // 2, column=i % 2, padx=5, pady=6)
            lb.bind("<Button-1>", lambda e, p=p: s.promo_go(p))
        s.section("Voucher Untukmu")
        for v in s.db.all("SELECT * FROM voucher WHERE aktif=1"):
            c = card(s.inner)
            c.pack(fill="x", pady=4)
            ctk.CTkLabel(c, text="🎟", font=F(26), width=60).pack(side="left", padx=(12, 0), pady=12)
            m = ctk.CTkFrame(c, fg_color="transparent")
            m.pack(side="left", fill="x", expand=True, pady=10)
            ctk.CTkLabel(m, text=v["kode"], font=F(15, True), text_color=PRI_D).pack(anchor="w")
            ctk.CTkLabel(m, text=v["deskripsi"], font=F(11), text_color=MUTED).pack(anchor="w")
            pbtn(c, "Salin Kode", lambda k=v["kode"]: (s.clipboard_clear(), s.clipboard_append(k), s.toast(f"Kode {k} disalin")), "soft", width=110, height=34).pack(side="right", padx=16)

    def pg_toko(s):
        s.head("Toko Kami", "Kunjungi toko Bukuverse terdekat.")
        g = ctk.CTkFrame(s.inner, fg_color="transparent")
        g.pack(fill="x")
        g.grid_columnconfigure((0, 1, 2), weight=1, uniform="tk")
        for i, t in enumerate(s.db.all("SELECT * FROM toko ORDER BY kota")):
            c = card(g)
            c.grid(row=i // 3, column=i % 3, sticky="nsew", padx=5, pady=5)
            ctk.CTkLabel(c, text="🏬  " + t["kota"], font=F(11, True), text_color=ACC).pack(anchor="w", padx=16, pady=(14, 0))
            ctk.CTkLabel(c, text=t["nama"], font=F(15, True), text_color=TEXT).pack(anchor="w", padx=16)
            ctk.CTkLabel(c, text=f"📍 {t['alamat']}\n🕒 {t['jam']}\n☎ {t['telp']}", font=F(11), text_color=MUTED, justify="left", wraplength=320).pack(anchor="w", padx=16, pady=(6, 14))

    def pg_kontak(s):
        s.head("Hubungi Kami", "Ada pertanyaan, saran, atau kendala pesanan? Kami siap membantu.")
        st = s.db.settings()
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure(0, weight=1)
        fm = card(body)
        fm.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        u = s.app.user or {}
        ent = {}
        for k, lb, v in (("nama", "Nama", u.get("nama", "")), ("email", "Email", u.get("email", "")), ("subjek", "Subjek", "")):
            ctk.CTkLabel(fm, text=lb, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(12 if k == "nama" else 0, 0))
            e = ctk.CTkEntry(fm, height=34)
            e.pack(fill="x", padx=18, pady=(0, 8))
            e.insert(0, v)
            ent[k] = e
        ctk.CTkLabel(fm, text="Pesan", font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18)
        tx = ctk.CTkTextbox(fm, height=140, border_width=2, border_color="#B9C2F0", fg_color="white", text_color=TEXT)
        tx.pack(fill="x", padx=18, pady=(0, 10))

        def send():
            d = {k: e.get().strip() for k, e in ent.items()}
            m = tx.get("1.0", "end").strip()
            if not (d["nama"] and d["subjek"] and m):
                return messagebox.showwarning("Hubungi Kami", "Nama, subjek, dan pesan wajib diisi.")
            s.db.q("INSERT INTO pesan(nama,email,subjek,isi,tgl) VALUES(?,?,?,?,?)", (d["nama"], d["email"], d["subjek"], m, now_s()))
            tx.delete("1.0", "end")
            ent["subjek"].delete(0, "end")
            messagebox.showinfo("Terkirim", "Pesan Anda sudah kami terima. Tim kami akan membalas secepatnya.")
        pbtn(fm, "Kirim Pesan", send, "pri", height=40, width=160).pack(anchor="e", padx=18, pady=(0, 16))
        inf = card(body, width=340)
        inf.grid(row=0, column=1, sticky="n")
        ctk.CTkLabel(inf, text="Informasi Kontak", font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(16, 8))
        ctk.CTkLabel(inf, text=f"📍 {st['alamat']}\n\n☎ {st['telp']}\n\n✉ {st['email']}\n\n🕒 {st['jam']}", font=F(12), text_color=MUTED, justify="left", wraplength=300).pack(anchor="w", padx=18, pady=(0, 18))

    def pg_info(s, key="Tentang Kami"):
        s.head(key)
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure(1, weight=1)
        sd = card(body, width=230)
        sd.grid(row=0, column=0, sticky="n", padx=(0, 14))
        for k in INFO:
            on = k == key
            ctk.CTkButton(sd, text=k, anchor="w", height=36, corner_radius=10, fg_color=PRI_L if on else "transparent", text_color=PRI if on else TEXT,
                          hover_color=PRI_L, font=F(12, on), command=lambda k=k: s.go("info", key=k)).pack(fill="x", padx=8, pady=3)
        c = card(body)
        c.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(c, text=INFO.get(key, ""), font=F(13), text_color="#2B3158", wraplength=max(500, s.avail() - 330), justify="left", anchor="w").pack(fill="x", padx=24, pady=24)

    def pg_profil(s):
        if not s.logged():
            return s.app.need_login("Masuk untuk membuka profil.", ("home", {}))
        db, u = s.db, s.app.user
        s.head("Profil Saya")
        body = ctk.CTkFrame(s.inner, fg_color="transparent")
        body.pack(fill="x")
        body.grid_columnconfigure((0, 1), weight=1, uniform="pf")
        c1 = card(body)
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        ctk.CTkLabel(c1, text="Data Pribadi", font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        ctk.CTkLabel(c1, text=f"Username: {u['username']}   •   {LEVEL_ROLE.get(u['role'], u['role'])}", font=F(11), text_color=MUTED).pack(anchor="w", padx=18)
        ent = {}
        for k, lb in (("nama", "Nama lengkap"), ("email", "Email"), ("hp", "No. HP"), ("alamat", "Alamat"), ("kota", "Kota")):
            ctk.CTkLabel(c1, text=lb, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(8, 0))
            e = ctk.CTkEntry(c1, height=34)
            e.pack(fill="x", padx=18)
            e.insert(0, u.get(k) or "")
            ent[k] = e

        def save():
            if not ent["nama"].get().strip():
                return messagebox.showwarning("Profil", "Nama tidak boleh kosong.")
            db.update_profile(u["username"], *[ent[k].get().strip() for k in ("nama", "email", "hp", "alamat", "kota")])
            s.app.user = db.get_user(u["username"])
            s.build_user_area()
            s.toast("✓ Profil disimpan")
        pbtn(c1, "Simpan Profil", save, "pri", width=150, height=38).pack(anchor="e", padx=18, pady=16)
        c2 = card(body)
        c2.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ctk.CTkLabel(c2, text="Ganti Kata Sandi", font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        pw = {}
        for k, lb in (("lama", "Kata sandi lama"), ("baru", "Kata sandi baru (min. 6 karakter)"), ("ulang", "Ulangi kata sandi baru")):
            ctk.CTkLabel(c2, text=lb, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(8, 0))
            e = ctk.CTkEntry(c2, height=34, show="•")
            e.pack(fill="x", padx=18)
            pw[k] = e

        def chpw():
            if not db.login(u["username"], pw["lama"].get()):
                return messagebox.showerror("Ganti Sandi", "Kata sandi lama salah.")
            if len(pw["baru"].get()) < 6 or pw["baru"].get() != pw["ulang"].get():
                return messagebox.showwarning("Ganti Sandi", "Sandi baru minimal 6 karakter dan harus sama dengan pengulangannya.")
            db.change_pw(u["username"], pw["baru"].get())
            for e in pw.values():
                e.delete(0, "end")
            s.toast("✓ Kata sandi diganti")
        pbtn(c2, "Ganti Kata Sandi", chpw, "soft", width=170, height=38).pack(anchor="e", padx=18, pady=16)
        n_o = len(db.orders(user=u["username"]))
        ctk.CTkLabel(c2, text=f"🧾 {n_o} pesanan   •   📱 {len(db.owned_ebooks(u['username']))} e-book   •   ♥ {len(db.wish_ids(u['username']))} wishlist", font=F(12, True), text_color=PRI_D).pack(anchor="w", padx=18, pady=(10, 0))


for _k, _v in list(_More.__dict__.items()):
    if callable(_v) and not _k.startswith("__"):
        setattr(Store, _k, _v)



# ================================================================== ADMIN
DONUT_COLS = [PRI, ACC, CORAL, AMBER, GREEN, ROSE]


def trend_chart(ax, daily, title="", k=1.0):
    d = daily
    if len(d) > 62:
        d = d.resample("MS").sum()
        labels = [x.strftime("%b %y") for x in d.index]
    else:
        labels = [x.strftime("%d/%m") for x in d.index]
    x = np.arange(len(d))
    ax.bar(x, d.values * k, color=[lerp_hex(i / max(1, len(d) - 1)) for i in range(len(d))], width=0.72)
    ax.set_ylim(0, max(1.0, float(d.max())) * 1.18)
    step = max(1, len(d) // 12)
    ax.set_xticks(x[::step])
    ax.set_xticklabels(labels[::step], rotation=45, ha="right")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: kfmt(v)))
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")


def donut(ax, series, title="", k=1.0):
    ax.grid(False)
    ax.set_title(title, fontsize=10, color=TEXT, loc="left", fontweight="bold")
    if series is None or len(series) == 0 or float(series.sum()) <= 0:
        ax.text(0.5, 0.5, "Belum ada data", ha="center", va="center", color=MUTED, transform=ax.transAxes)
        ax.axis("off")
        return
    ax.pie(series.values, colors=DONUT_COLS[:len(series)], startangle=90, counterclock=False, radius=max(0.05, k),
           wedgeprops=dict(width=.4 * max(0.05, k) if k < 1 else .4, edgecolor="white"))
    ax.text(0, 0, kfmt(series.sum()), ha="center", va="center", fontsize=12, fontweight="bold", color=TEXT)
    ax.legend([f"{short(i, 20)}  {v / series.sum() * 100:.0f}%" for i, v in zip(series.index, series.values)],
              loc="center left", bbox_to_anchor=(1.0, 0.5), fontsize=8, frameon=False)


class FormWin(ctk.CTkToplevel):
    """Form generik. fields: (kunci, label, jenis, opsi). jenis: text|int|area|choice|bool"""

    def __init__(s, master, title, fields, data, on_save, size="480x620"):
        super().__init__(master)
        s.title(title)
        try:
            fw, fh = [int(v) for v in size.split("x")]
        except Exception:
            fw, fh = 480, 620
        fit_win(s, fw, fh, 360, 380)
        s.configure(fg_color=BG)
        s.on_save, s.fields, s.w = on_save, fields, {}
        bt = ctk.CTkFrame(s, fg_color=CARD, corner_radius=0)
        bt.pack(side="bottom", fill="x")                        # tombol di dasar & selalu terlihat
        pbtn(bt, "💾  Simpan", s.save, "pri", width=120).pack(side="right", padx=(4, 14), pady=12)
        pbtn(bt, "Batal", s.destroy, "ghost", width=90).pack(side="right", padx=4, pady=12)
        sc = ctk.CTkScrollableFrame(s, fg_color=BG)
        sc.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        for key, label, kind, opt in fields:
            ctk.CTkLabel(sc, text=label, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=10, pady=(8, 0))
            v = data.get(key, "")
            v = "" if v is None else v
            if kind in ("text", "int", "pass"):
                w = ctk.CTkEntry(sc, height=34, show="•" if kind == "pass" else "")
                w.pack(fill="x", padx=10)
                w.insert(0, str(v))
            elif kind == "area":
                w = ctk.CTkTextbox(sc, height=120, border_width=2, border_color="#B9C2F0", fg_color="white", text_color=TEXT)
                w.pack(fill="x", padx=10)
                w.insert("1.0", str(v))
            elif kind == "choice":
                w = cbx(sc, values=opt, state="readonly", height=34)
                w.set(v if v in opt else opt[0])
                w.pack(fill="x", padx=10)
            else:
                w = tk.BooleanVar(value=bool(v) if v != "" else True)
                ctk.CTkSwitch(sc, text="Aktif", variable=w, progress_color=PRI).pack(anchor="w", padx=10, pady=4)
            s.w[key] = (kind, w)
        modal(s)

    def get(s):
        d = {}
        for k, (kind, w) in s.w.items():
            d[k] = (w.get("1.0", "end").strip() if kind == "area" else int(w.get()) if kind == "bool" else
                    parse_num(w.get()) if kind == "int" else w.get().strip())
        return d

    def save(s):
        err = s.on_save(s.get())
        if err:
            messagebox.showwarning("Periksa Data", err, parent=s)
        else:
            s.destroy()


class CrudPage(Page):
    TABLE, PK, ORDER, COLS, FIELDS, NOUN = "", "id", "id DESC", [], [], "Data"
    SIZE = "480x620"

    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        abtn(bar, f"＋ Tambah {s.NOUN}", s.add, "pri", width=150).pack(side="left")
        abtn(bar, "✎ Ubah", s.edit, "soft", width=90).pack(side="left", padx=6)
        abtn(bar, "🗑 Hapus", s.delete, "danger", width=90).pack(side="left")
        s.t = Table(s, height=14)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.edit())
        s.load()

    def rows(s):
        return s.db.all(f"SELECT * FROM {s.TABLE} ORDER BY {s.ORDER}")

    def cell(s, r, k):
        v = r.get(k)
        return ("Ya" if v else "Tidak") if k == "aktif" else short(str(v if v is not None else ""), 60)

    def load(s):
        s.data = s.rows()
        s.t.load([c[1] for c in s.COLS], [[s.cell(r, c[0]) for c in s.COLS] for r in s.data],
                 {c[1]: c[2] for c in s.COLS}, iids=[r[s.PK] for r in s.data], stretch=s.COLS[1][1])

    def current(s):
        i = s.t.selected()
        if i is None:
            messagebox.showinfo(s.NOUN, "Pilih satu baris terlebih dahulu.")
            return None
        return next((r for r in s.data if str(r[s.PK]) == str(i)), None)

    def validate(s, d, old=None):
        return None

    def _save(s, d, old=None):
        err = s.validate(d, old)
        if err:
            return err
        ks = [f[0] for f in s.FIELDS]
        try:
            if old is None:
                s.db.q(f"INSERT INTO {s.TABLE}({','.join(ks)}) VALUES({','.join('?' * len(ks))})", [d[k] for k in ks])
            else:
                s.db.q(f"UPDATE {s.TABLE} SET {','.join(k + '=?' for k in ks)} WHERE {s.PK}=?", [d[k] for k in ks] + [old[s.PK]])
        except sqlite3.IntegrityError:
            return "Data dengan nilai unik tersebut sudah ada."
        s.load()

    def add(s):
        FormWin(s, f"Tambah {s.NOUN}", s.FIELDS, s.defaults(), lambda d: s._save(d), s.SIZE)

    def defaults(s):
        return {}

    def edit(s):
        r = s.current()
        if r:
            FormWin(s, f"Ubah {s.NOUN}", s.FIELDS, r, lambda d: s._save(d, r), s.SIZE)

    def can_delete(s, r):
        return None

    def delete(s):
        r = s.current()
        if not r:
            return
        err = s.can_delete(r)
        if err:
            return messagebox.showwarning("Tidak Bisa Dihapus", err)
        if messagebox.askyesno("Hapus", f"Hapus {s.NOUN.lower()} ini?"):
            s.db.q(f"DELETE FROM {s.TABLE} WHERE {s.PK}=?", (r[s.PK],))
            s.load()


class KategoriCrud(CrudPage):
    TABLE, NOUN, ORDER = "kategori", "Kategori", "grup, nama"
    COLS = [("ikon", "Ikon", 60), ("nama", "Nama Kategori", 260), ("grup", "Grup", 120)]
    FIELDS = [("nama", "Nama kategori", "text", None), ("ikon", "Ikon (emoji)", "text", None), ("grup", "Grup", "choice", ["Buku", "Produk"])]
    SIZE = "420x400"

    def validate(s, d, old=None):
        return None if d["nama"] else "Nama kategori wajib diisi."

    def can_delete(s, r):
        return "Kategori masih dipakai produk." if s.db.one("SELECT 1 AS x FROM buku WHERE kategori=?", (r["nama"],)) else None


class PenerbitCrud(CrudPage):
    TABLE, NOUN, ORDER = "penerbit", "Penerbit", "nama"
    COLS = [("nama", "Nama Penerbit", 220), ("deskripsi", "Deskripsi", 420)]
    FIELDS = [("nama", "Nama penerbit", "text", None), ("deskripsi", "Deskripsi", "area", None)]
    SIZE = "460x420"

    def validate(s, d, old=None):
        return None if d["nama"] else "Nama penerbit wajib diisi."

    def can_delete(s, r):
        return "Penerbit masih dipakai produk." if s.db.one("SELECT 1 AS x FROM buku WHERE penerbit_id=?", (r["id"],)) else None


class PromoCrud(CrudPage):
    TABLE, NOUN = "promo", "Banner Promo"
    COLS = [("id", "ID", 50), ("judul", "Judul Banner", 260), ("badge", "Badge", 110), ("kode", "Kode", 110), ("aktif", "Aktif", 60)]
    FIELDS = [("judul", "Judul banner", "text", None), ("subjudul", "Sub judul", "text", None), ("badge", "Badge (mis. Special Offer)", "text", None),
              ("warna1", "Warna 1 (hex, mis. #2F54EB)", "text", None), ("warna2", "Warna 2 (hex)", "text", None),
              ("kode", "Kode voucher terkait", "text", None), ("aktif", "Status", "bool", None)]

    def defaults(s):
        return {"warna1": "#2F54EB", "warna2": "#7C3AED", "badge": "Special Offer", "aktif": 1}

    def validate(s, d, old=None):
        if not d["judul"]:
            return "Judul wajib diisi."
        for k in ("warna1", "warna2"):
            if not re.match(r"^#[0-9a-fA-F]{6}$", d[k]):
                return "Warna harus format hex 6 digit, contoh #2F54EB."


class VoucherCrud(CrudPage):
    TABLE, PK, NOUN, ORDER = "voucher", "kode", "Voucher", "kode"
    COLS = [("kode", "Kode", 130), ("deskripsi", "Deskripsi", 340), ("tipe", "Tipe", 80), ("nilai", "Nilai", 90), ("min_belanja", "Min. Belanja", 100), ("aktif", "Aktif", 60)]
    FIELDS = [("kode", "Kode voucher (huruf besar)", "text", None), ("deskripsi", "Deskripsi", "text", None),
              ("tipe", "Tipe (persen = %, nominal = Rp, ongkir = potongan ongkir)", "choice", ["persen", "nominal", "ongkir"]),
              ("nilai", "Nilai (persen atau rupiah)", "int", None), ("min_belanja", "Minimal belanja (Rp)", "int", None),
              ("maks", "Maksimal potongan (Rp)", "int", None), ("aktif", "Status", "bool", None)]
    SIZE = "480x640"

    def defaults(s):
        return {"tipe": "persen", "aktif": 1, "nilai": 10, "min_belanja": 50000, "maks": 25000}

    def validate(s, d, old=None):
        d["kode"] = d["kode"].upper().replace(" ", "")
        if not d["kode"]:
            return "Kode voucher wajib diisi."
        if d["tipe"] == "persen" and not 1 <= d["nilai"] <= 100:
            return "Nilai persen harus 1-100."


class BlogCrud(CrudPage):
    TABLE, NOUN, ORDER = "blog", "Artikel Blog", "tgl DESC"
    COLS = [("id", "ID", 50), ("judul", "Judul", 340), ("kategori", "Kategori", 110), ("tgl", "Tanggal", 100), ("penulis", "Penulis", 140)]
    FIELDS = [("judul", "Judul", "text", None), ("kategori", "Kategori (mis. Tips)", "text", None), ("ringkasan", "Ringkasan", "area", None),
              ("isi", "Isi artikel (pisahkan paragraf dengan baris kosong)", "area", None), ("tgl", "Tanggal (YYYY-MM-DD)", "text", None), ("penulis", "Penulis", "text", None)]
    SIZE = "560x760"

    def defaults(s):
        return {"tgl": dt.date.today().isoformat(), "penulis": "Redaksi Bukuverse", "kategori": "Tips"}

    def validate(s, d, old=None):
        if not d["judul"] or not d["isi"]:
            return "Judul dan isi artikel wajib diisi."
        try:
            dt.date.fromisoformat(d["tgl"])
        except ValueError:
            return "Format tanggal harus YYYY-MM-DD."


class EventCrud(CrudPage):
    TABLE, NOUN = "event", "Acara Social Hub"
    COLS = [("id", "ID", 50), ("judul", "Judul Acara", 340), ("tanggal", "Waktu", 230), ("lokasi", "Lokasi", 150), ("harga", "Harga", 80), ("kuota", "Kuota", 60)]
    FIELDS = [("judul", "Judul acara", "text", None), ("tanggal", "Tanggal & jam", "text", None), ("lokasi", "Lokasi", "text", None),
              ("harga", "Harga (0 = gratis)", "int", None), ("kuota", "Kuota peserta", "int", None), ("peserta", "Peserta awal (tampilan)", "int", None),
              ("deskripsi", "Deskripsi", "area", None)]
    SIZE = "520x700"

    def defaults(s):
        return {"harga": 0, "kuota": 100, "peserta": 0}

    def validate(s, d, old=None):
        return None if d["judul"] and d["tanggal"] else "Judul dan tanggal wajib diisi."


class TokoCrud(CrudPage):
    TABLE, NOUN, ORDER = "toko", "Toko", "kota"
    COLS = [("id", "ID", 50), ("nama", "Nama Toko", 220), ("kota", "Kota", 110), ("alamat", "Alamat", 300), ("jam", "Jam Buka", 130), ("telp", "Telepon", 120)]
    FIELDS = [("nama", "Nama toko", "text", None), ("kota", "Kota", "text", None), ("alamat", "Alamat", "text", None),
              ("jam", "Jam buka", "text", None), ("telp", "Telepon", "text", None)]
    SIZE = "460x520"

    def validate(s, d, old=None):
        return None if d["nama"] and d["kota"] else "Nama dan kota wajib diisi."


class TabPage(Page):
    TABS = []

    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        s.tv = tk.StringVar(value=s.TABS[0][0])
        seg(s, [t[0] for t in s.TABS], variable=s.tv, command=s.sw, sel=PRI, width=max(300, 150 * len(s.TABS)), height=34).grid(row=0, column=0, sticky="w", pady=(0, 10))
        s.host = ctk.CTkFrame(s, fg_color=BG)
        s.host.grid(row=1, column=0, sticky="nsew")
        s.host.grid_columnconfigure(0, weight=1)
        s.host.grid_rowconfigure(0, weight=1)
        s.sw(s.TABS[0][0])

    def sw(s, name):
        for w in s.host.winfo_children():
            w.destroy()
        cls = dict(s.TABS)[name]
        cls(s.app, s.host).grid(row=0, column=0, sticky="nsew")


class MasterPage(TabPage):
    TABS = [("Kategori", KategoriCrud), ("Penerbit", PenerbitCrud)]


class PromoPage(TabPage):
    TABS = [("Banner Promo", PromoCrud), ("Voucher", VoucherCrud)]


class KontenPage(TabPage):
    TABS = [("Blog", BlogCrud), ("Social Hub (Acara)", EventCrud), ("Toko Kami", TokoCrud)]


# ------------------------------------------------------------------ dashboard
class Dashboard(ScrollPage):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1, uniform="d")
        s.grid_rowconfigure(1, minsize=340)
        db, today = s.db, dt.date.today()
        rt = report_data(db, today, today)
        ry = report_data(db, today - dt.timedelta(days=1), today - dt.timedelta(days=1))
        r14 = report_data(db, today - dt.timedelta(days=13), today)
        r30 = report_data(db, today - dt.timedelta(days=29), today)
        low = db.low_stock()
        proses = len(db.orders(status="Dikemas"))
        k, ky = rt["kpi"], ry["kpi"]
        sub1 = f"{k['jml']} pesanan"
        if ky["omzet"] > 0:
            dl = (k["omzet"] - ky["omzet"]) / ky["omzet"] * 100
            sub1 = f"{'▲' if dl >= 0 else '▼'} {abs(dl):.0f}% vs kemarin"
        nb = db.one("SELECT COUNT(*) AS n FROM buku WHERE aktif=1")["n"]
        nu = db.one("SELECT COUNT(*) AS n FROM users WHERE role='user'")["n"]
        data = [("Penjualan Hari Ini", rp(k["omzet"]), sub1, "💰", KCOL[0], TINTS[0], k["omzet"], rp),
                ("Penjualan 30 Hari", rp(r30["kpi"]["omzet"]), f"{r30['kpi']['jml']} pesanan", "📈", KCOL[1], TINTS[1], r30["kpi"]["omzet"], rp),
                ("Perlu Diproses", str(proses), "pesanan status Dikemas", "📦", KCOL[2], TINTS[2], proses, "{:.0f}"),
                ("Produk Aktif", str(nb), f"{nu} pelanggan terdaftar", "📚", KCOL[3], TINTS[3], nb, "{:.0f}"),
                ("Stok Menipis", str(len(low)), "perlu restok" if low else "semua aman", "⚠", KCOL[4], TINTS[4], len(low), "{:.0f}")]
        kpi_cards(s, data).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        c1, c2 = Chart(s, 5, 3.4, fixed=340), Chart(s, 5, 3.4, fixed=340)
        c1.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        c2.grid(row=1, column=1, sticky="nsew", padx=(5, 0))
        c1.anim(lambda ax, kk: trend_chart(ax, r14["daily"], "Penjualan 14 Hari Terakhir", kk))
        c2.anim(lambda ax, kk: donut(ax, r30["cat"], "Penjualan per Kategori (30 hari)", kk))
        tb = card(s)
        tb.grid(row=2, column=0, sticky="nsew", padx=(0, 5), pady=(10, 0))
        ctk.CTkLabel(tb, text="🏆 Buku Terlaris (30 hari)", font=F(13, True), text_color=TEXT).pack(anchor="w", padx=14, pady=(10, 4))
        top = r30["top"].head(5)
        mx = max(1, float(top["qty"].max())) if len(top) else 1
        if not len(top):
            ctk.CTkLabel(tb, text="Belum ada penjualan.", text_color=MUTED).pack(pady=30)
        for i, (_, r) in enumerate(top.iterrows()):
            fr = ctk.CTkFrame(tb, fg_color="#F7F8FF" if i % 2 == 0 else "#FFFFFF", corner_radius=10, border_width=1, border_color="#E8ECFA")
            fr.pack(fill="x", padx=10, pady=2)
            ctk.CTkLabel(fr, text=str(i + 1), width=34, height=34, corner_radius=17, fg_color=lerp_hex(i / 4), text_color="white", font=F(13, True)).pack(side="left", padx=8, pady=6)
            nm = ctk.CTkFrame(fr, fg_color="transparent")
            nm.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(nm, text=short(r["judul"], 30), font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(nm, text=f"{r['kategori']}  •  {rp(r['omzet'])}", font=F(10), text_color=MUTED, anchor="w").pack(anchor="w")
            cell = ctk.CTkFrame(fr, fg_color="transparent")
            cell.pack(side="right", padx=10)
            pb = ctk.CTkProgressBar(cell, width=90, height=8, corner_radius=4, progress_color=lerp_hex(i / 4), fg_color="#E4E8FA")
            pb.set(float(r["qty"]) / mx)
            pb.pack(side="left")
            ctk.CTkLabel(cell, text=f"{int(r['qty'])} terjual", font=F(11, True), text_color=TEXT).pack(side="left", padx=8)
        ctk.CTkFrame(tb, height=8, fg_color="transparent").pack()
        sb = card(s)
        sb.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=(10, 0))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="⚠ Stok Menipis", font=F(13, True), text_color=TEXT).pack(side="left")
        pbtn(hd, "Kelola Stok", lambda: s.app.show("produk"), "soft", width=100, height=26, font=F(10, True)).pack(side="right")
        if not low:
            ctk.CTkLabel(sb, text="✔ Semua stok masih aman.", text_color="#0F8A5F", font=F(12, True)).pack(pady=36)
        for i, p in enumerate(low[:5]):
            fr = ctk.CTkFrame(sb, fg_color="#F7F8FF" if i % 2 == 0 else "#FFFFFF", corner_radius=10, border_width=1, border_color="#E8ECFA")
            fr.pack(fill="x", padx=10, pady=2)
            nm = ctk.CTkFrame(fr, fg_color="transparent")
            nm.pack(side="left", fill="x", expand=True, padx=12, pady=7)
            ctk.CTkLabel(nm, text=short(p["judul"], 32), font=F(12, True), text_color=TEXT, anchor="w").pack(anchor="w")
            ctk.CTkLabel(nm, text=f"{p['kode']}  •  {p['kategori']}", font=F(10), text_color=MUTED, anchor="w").pack(anchor="w")
            ctk.CTkLabel(fr, text="Habis" if p["stok"] <= 0 else f"Sisa {p['stok']}", height=24, width=70, corner_radius=12, fg_color="#FDE8E4" if p["stok"] <= 0 else "#FEF0D2",
                         text_color="#B8402B" if p["stok"] <= 0 else "#A8680A", font=F(10, True)).pack(side="right", padx=10)
        ctk.CTkFrame(sb, height=8, fg_color="transparent").pack()
        rb = card(s)
        rb.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        rb.grid_columnconfigure(0, weight=1)
        hd = ctk.CTkFrame(rb, fg_color="transparent")
        hd.grid(row=0, column=0, sticky="ew", padx=14, pady=(10, 4))
        ctk.CTkLabel(hd, text="🧾 Pesanan Terbaru", font=F(13, True), text_color=TEXT).pack(side="left")
        pbtn(hd, "Lihat Semua", lambda: s.app.show("pesanan"), "soft", width=100, height=26, font=F(10, True)).pack(side="right")
        t = Table(rb, height=6)
        t.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 12))
        rows = db.all("SELECT * FROM pesanan ORDER BY tgl DESC, id DESC LIMIT 8")
        t.load(["No Pesanan", "Waktu", "Pelanggan", "Metode", "Total", "Status"],
               [[r["no"], fmt_dt(r["tgl"]), r["nama_penerima"], r["metode"], rp(r["total"]), r["status"]] for r in rows],
               {"No Pesanan": 140, "Waktu": 130, "Pelanggan": 170, "Metode": 170, "Total": 120},
               ["bad" if r["status"] == "Dibatalkan" else ("low" if r["status"] == "Menunggu Pembayaran" else None) for r in rows], stretch="Pelanggan")


# ------------------------------------------------------------------ produk
class ProdukForm(ctk.CTkToplevel):
    def __init__(s, master, db, data, on_save):
        super().__init__(master)
        s.db, s.on_save, s.data = db, on_save, data
        s.cover = data.get("cover", "") or ""
        s.title("Ubah Produk" if data.get("id") else "Tambah Produk")
        fit_win(s, 960, 720, 720, 460)
        s.configure(fg_color=BG)
        # ---- footer tetap: tombol Simpan selalu terlihat walau layar kecil
        ft = ctk.CTkFrame(s, fg_color=CARD, corner_radius=0)
        ft.pack(side="bottom", fill="x")
        GStrip(ft, h=3).pack(fill="x")
        ctk.CTkLabel(ft, text="💡 Gulir ke bawah untuk melihat semua kolom, lalu tekan Simpan.", font=F(10),
                     text_color=MUTED).pack(side="left", padx=18)
        pbtn(ft, "💾  Simpan Produk", s.save, "cta", width=170, height=40, font=F(13, True)).pack(side="right", padx=(6, 18), pady=10)
        pbtn(ft, "Batal", s.destroy, "ghost", width=90, height=40).pack(side="right", pady=10)
        # ---- panel cover (kanan) & formulir (kiri) — keduanya bisa digulir
        R = ctk.CTkScrollableFrame(s, width=240, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER,
                                   scrollbar_button_color="#C9D3FF", scrollbar_button_hover_color="#A5B4FC")
        R.pack(side="right", fill="y", padx=(6, 14), pady=12)
        L = ctk.CTkScrollableFrame(s, fg_color=BG, corner_radius=0,
                                   scrollbar_button_color="#C9D3FF", scrollbar_button_hover_color="#A5B4FC")
        L.pack(side="left", fill="both", expand=True, padx=(14, 6), pady=12)
        ctk.CTkLabel(L, text="📚  Data Produk", font=F(17, True), text_color=PRI_D).pack(anchor="w", padx=4, pady=(0, 6))
        s.e = {}
        pubs = [p["nama"] for p in db.publishers()] or [""]
        cats = [k["nama"] for k in db.categories()] or [""]
        spec = [("judul", "Judul / Nama produk", "text", None, 2), ("penulis", "Penulis / Merek", "text", None, 2),
                ("penerbit", "Penerbit", "choice", pubs, 1), ("kategori", "Kategori", "choice", cats, 1),
                ("tipe", "Tipe", "choice", ["Buku", "E-Book", "Alat Tulis", "Tas", "Mainan"], 1), ("bahasa", "Bahasa", "choice", ["Indonesia", "English"], 1),
                ("harga", "Harga normal (Rp)", "int", None, 1), ("diskon", "Diskon (%)", "int", None, 1),
                ("stok", "Stok", "int", None, 1), ("halaman", "Jumlah halaman", "int", None, 1),
                ("tahun", "Tahun terbit", "int", None, 1), ("kode", "Kode / ISBN (kosong = otomatis)", "text", None, 1),
                ("po_tanggal", "Periode Pre-Order (jika pre-order)", "text", None, 2)]
        g = ctk.CTkFrame(L, fg_color="transparent")
        g.pack(fill="x")
        g.grid_columnconfigure((0, 1), weight=1, uniform="pf")
        r = c = 0
        for key, lb, kind, opt, span in spec:
            if span == 2 and c == 1:
                r, c = r + 1, 0
            f = ctk.CTkFrame(g, fg_color="transparent")
            f.grid(row=r, column=c, columnspan=span, sticky="ew", padx=4, pady=4)
            ctk.CTkLabel(f, text=lb, font=F(10, True), text_color=MUTED).pack(anchor="w")
            v = data.get(key, "")
            if kind == "choice":
                w = cbx(f, values=opt, state="readonly", height=34)
                w.set(v if v in opt else opt[0])
            else:
                w = ctk.CTkEntry(f, height=34)
                w.insert(0, "" if v in (None, "") else str(v))
            w.pack(fill="x")
            s.e[key] = (kind, w)
            c += span
            if c >= 2:
                r, c = r + 1, 0
        sw = ctk.CTkFrame(L, fg_color="transparent")
        sw.pack(fill="x", pady=(8, 0))
        s.po = tk.BooleanVar(value=bool(data.get("preorder", 0)))
        s.ak = tk.BooleanVar(value=bool(data.get("aktif", 1)))
        ctk.CTkSwitch(sw, text="Pre-Order", variable=s.po, progress_color=ACC).pack(side="left", padx=8)
        ctk.CTkSwitch(sw, text="Tampilkan di toko", variable=s.ak, progress_color=PRI).pack(side="left", padx=8)
        ctk.CTkLabel(L, text="Deskripsi", font=F(10, True), text_color=MUTED).pack(anchor="w", padx=4, pady=(10, 0))
        s.desc = ctk.CTkTextbox(L, height=130, border_width=2, border_color="#B9C2F0", fg_color="white", text_color=TEXT)
        s.desc.pack(fill="x", padx=4, pady=(0, 8))
        s.desc.insert("1.0", data.get("deskripsi", "") or "")
        ctk.CTkLabel(R, text="Cover Produk", font=F(13, True), text_color=TEXT).pack(pady=(10, 6))
        s.pv = ctk.CTkLabel(R, text="")
        s.pv.pack(padx=8)
        pbtn(R, "📁  Pilih Gambar…", s.pick, "soft", height=32).pack(fill="x", padx=8, pady=(10, 4))
        pbtn(R, "✨  Cover Otomatis", s.auto, "ghost", height=30).pack(fill="x", padx=8)
        pbtn(R, "↻  Segarkan Pratinjau", s.preview, "ghost", height=30).pack(fill="x", padx=8)
        ctk.CTkLabel(R, text="Tanpa gambar unggahan, cover dibuat otomatis\ndari judul & kategori.", font=F(10), text_color=MUTED,
                     justify="center").pack(pady=8)
        s.preview()
        modal(s)

    def val(s, k):
        kind, w = s.e[k]
        return parse_num(w.get()) if kind == "int" else w.get().strip()

    def cur(s):
        return dict(judul=s.val("judul") or "Judul Buku", penulis=s.val("penulis") or "Penulis", kategori=s.val("kategori"), tipe=s.val("tipe"),
                    penerbit=s.val("penerbit"), cover=s.cover, id=s.data.get("id") or 999)

    def preview(s):
        s.pi = ctk.CTkImage(rounded(cover_pil(s.cur()), 12), size=(200, 293))
        s.pv.configure(image=s.pi)

    def pick(s):
        p = filedialog.askopenfilename(filetypes=[("Gambar", "*.png *.jpg *.jpeg *.webp")])
        if p:
            os.makedirs(COVER_DIR, exist_ok=True)
            name = f"cv_{secrets.token_hex(4)}{os.path.splitext(p)[1].lower()}"
            shutil.copyfile(p, os.path.join(COVER_DIR, name))
            s.cover = name
            s.preview()

    def auto(s):
        s.cover = ""
        s.preview()

    def save(s):
        d = {k: s.val(k) for k in s.e}
        if not d["judul"] or not d["penulis"]:
            return messagebox.showwarning("Produk", "Judul dan penulis/merek wajib diisi.", parent=s)
        if d["harga"] <= 0:
            return messagebox.showwarning("Produk", "Harga harus lebih dari 0.", parent=s)
        if not 0 <= d["diskon"] <= 90:
            return messagebox.showwarning("Produk", "Diskon harus 0-90%.", parent=s)
        if d["tahun"] and not 1900 <= d["tahun"] <= dt.date.today().year + 2:
            return messagebox.showwarning("Produk", "Tahun terbit tidak valid.", parent=s)
        d["penerbit_id"] = s.db.pub_id(d.pop("penerbit"))
        d["kode"] = d["kode"] or s.db.next_kode(d["tipe"])
        d.update(deskripsi=s.desc.get("1.0", "end").strip(), preorder=int(s.po.get()), aktif=int(s.ak.get()), cover=s.cover)
        if d["tipe"] == "E-Book":
            d["stok"] = max(d["stok"], 9999)
        err = s.on_save(d)
        if err:
            messagebox.showwarning("Produk", err, parent=s)
        else:
            s.destroy()


class ProdukPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.q = search_box(bar, "Cari judul, penulis, kode…", 260, s.load)
        s.q.pack(side="left")
        s.kat = cbx(bar, values=["Semua Kategori"] + [k["nama"] for k in s.db.categories()], state="readonly", width=190, command=lambda v: s.load())
        s.kat.set("Semua Kategori")
        s.kat.pack(side="left", padx=8)
        for tx, cmd, kind, w in (("＋ Tambah", s.add, "pri", 100), ("✎ Ubah", s.edit, "soft", 80), ("📦 Tambah Stok", s.stock, "soft", 120),
                                 ("🗑 Hapus", s.delete, "danger", 80), ("⬇ Excel", s.exp, "ghost", 80)):
            abtn(bar, tx, cmd, kind, width=w).pack(side="left", padx=3)
        s.t = Table(s, height=14)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.edit())
        s.info = ctk.CTkLabel(s, text="", font=F(11), text_color=MUTED)
        s.info.grid(row=2, column=0, sticky="w", pady=(6, 0))
        s.load()

    def load(s):
        kat = s.kat.get()
        s.rows = s.db.books(q=s.q.get().strip(), kategori=None if kat == "Semua Kategori" else kat, aktif=False, sort="ID")
        s.t.load(["Kode", "Judul", "Penulis", "Kategori", "Tipe", "Harga", "Diskon", "Stok", "Terjual", "Status"],
                 [[b["kode"], b["judul"], b["penulis"], b["kategori"], b["tipe"], rp(b["harga"]), f"{b['diskon']}%",
                   "∞" if b["tipe"] == "E-Book" else b["stok"], b["terjual"], "Aktif" if b["aktif"] else "Arsip"] for b in s.rows],
                 {"Kode": 130, "Judul": 280, "Penulis": 150, "Kategori": 150, "Tipe": 80, "Harga": 100, "Diskon": 60, "Stok": 60, "Terjual": 70, "Status": 70},
                 ["bad" if not b["aktif"] else ("low" if b["tipe"] != "E-Book" and b["stok"] <= 5 else None) for b in s.rows],
                 iids=[b["id"] for b in s.rows], stretch="Judul")
        s.info.configure(text=f"{len(s.rows)} produk   •   baris kuning = stok menipis, merah = diarsipkan")

    def cur(s):
        i = s.t.selected()
        if i is None:
            messagebox.showinfo("Produk", "Pilih produk terlebih dahulu.")
            return None
        return s.db.book(int(i))

    def save(s, d, id_=None):
        try:
            s.db.upsert_book(d, id_)
        except sqlite3.IntegrityError:
            return "Kode / ISBN sudah dipakai produk lain."
        s.load()

    def add(s):
        ProdukForm(s, s.db, dict(tipe="Buku", bahasa="Indonesia", diskon=0, stok=20, halaman=200, tahun=dt.date.today().year, aktif=1,
                                 kategori=s.db.categories()[0]["nama"], penerbit=s.db.publishers()[0]["nama"]), lambda d: s.save(d))

    def edit(s):
        b = s.cur()
        if b:
            ProdukForm(s, s.db, b, lambda d: s.save(d, b["id"]))

    def stock(s):
        b = s.cur()
        if not b:
            return
        if b["tipe"] == "E-Book":
            return messagebox.showinfo("Stok", "E-book memiliki stok tak terbatas.")
        v = ctk.CTkInputDialog(text=f"Tambah stok untuk:\n{b['judul']}\n(angka negatif = kurangi)", title="Tambah Stok").get_input()
        if v is None:
            return
        try:
            s.db.add_stock(b["id"], int(v))
        except ValueError:
            return messagebox.showwarning("Stok", "Masukkan angka bulat.")
        s.load()

    def delete(s):
        b = s.cur()
        if b and messagebox.askyesno("Hapus Produk", f"Hapus '{b['judul']}'?\n(Jika sudah pernah dipesan, produk hanya diarsipkan.)"):
            r = s.db.delete_book(b["id"])
            if r == "arsip":
                messagebox.showinfo("Produk", "Produk pernah dipesan, sehingga diarsipkan (disembunyikan dari toko).")
            s.load()

    def exp(s):
        p = filedialog.asksaveasfilename(defaultextension=".xlsx", initialfile="produk_bukuverse.xlsx", filetypes=[("Excel", "*.xlsx")])
        if p:
            pd.DataFrame([{k: b[k] for k in ("kode", "judul", "penulis", "penerbit", "kategori", "tipe", "bahasa", "harga", "diskon", "stok", "terjual", "rating")}
                          for b in s.rows]).to_excel(p, index=False)
            open_file(p)


# ------------------------------------------------------------------ pesanan
class PesananPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        s.q = search_box(bar, "Cari no pesanan / pelanggan…", 250, s.load)
        s.q.pack(side="left")
        s.st = cbx(bar, values=["Semua"] + STATUS, state="readonly", width=190, command=lambda v: s.load())
        s.st.set("Semua")
        s.st.pack(side="left", padx=8)
        for tx, cmd, kind, w in (("🧾 Detail / Nota", s.detail, "soft", 130), ("✔ Tandai Dikemas", lambda: s.setst("Dikemas"), "soft", 140),
                                 ("🚚 Kirim", lambda: s.setst("Dikirim"), "pri", 80), ("🏁 Selesai", lambda: s.setst("Selesai"), "soft", 90),
                                 ("✖ Batalkan", lambda: s.setst("Dibatalkan"), "danger", 100)):
            abtn(bar, tx, cmd, kind, width=w).pack(side="left", padx=3)
        s.t = Table(s, height=15)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.detail())
        s.load()

    def load(s):
        s.rows = s.db.orders(status=s.st.get(), q=s.q.get().strip())
        tg = {"Dibatalkan": "bad", "Menunggu Pembayaran": "low", "Selesai": "top"}
        s.t.load(["No Pesanan", "Tanggal", "Pelanggan", "Kota", "Metode", "Total", "Status", "Resi"],
                 [[o["no"], fmt_dt(o["tgl"]), o["nama_penerima"], o["kota"], o["metode"], rp(o["total"]), o["status"], o["resi"]] for o in s.rows],
                 {"No Pesanan": 140, "Tanggal": 130, "Pelanggan": 170, "Kota": 100, "Metode": 170, "Total": 110, "Status": 150, "Resi": 130},
                 [tg.get(o["status"]) for o in s.rows], iids=[o["id"] for o in s.rows], stretch="Pelanggan")

    def cur(s):
        i = s.t.selected()
        if i is None:
            messagebox.showinfo("Pesanan", "Pilih pesanan terlebih dahulu.")
            return None
        return s.db.order(int(i))

    def detail(s):
        o = s.cur()
        if o:
            OrderWin(s.app, o["id"])

    def setst(s, st):
        o = s.cur()
        if not o:
            return
        if o["status"] in ("Selesai", "Dibatalkan"):
            return messagebox.showinfo("Pesanan", f"Pesanan sudah {o['status'].lower()} dan tidak dapat diubah.")
        if st == "Dibatalkan":
            if messagebox.askyesno("Batalkan", f"Batalkan pesanan {o['no']}? Stok akan dikembalikan."):
                s.db.cancel_order(o["id"])
        elif st == "Dikirim":
            if o["status"] == "Menunggu Pembayaran":
                return messagebox.showwarning("Pesanan", "Pesanan belum dibayar.")
            if messagebox.askyesno("Kirim Pesanan", f"Kirim pesanan {o['no']}?\nNomor resi dibuat otomatis."):
                s.db.set_status(o["id"], "Dikirim", "PLX%09d" % random.randint(0, 10 ** 9 - 1))
        else:
            s.db.set_status(o["id"], st)
        s.load()


# ------------------------------------------------------------------ pelanggan, pesan
class PelangganPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        abtn(bar, "＋ Tambah Pengguna", s.add, "pri", width=160).pack(side="left")
        abtn(bar, "🔑 Reset Sandi", s.reset, "soft", width=120).pack(side="left", padx=6)
        abtn(bar, "🗑 Hapus", s.delete, "danger", width=90).pack(side="left")
        s.t = Table(s, height=15)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.load()

    def load(s):
        s.rows = s.db.all("SELECT u.*, (SELECT COUNT(*) FROM pesanan p WHERE p.user=u.username) AS n, "
                          "(SELECT COALESCE(SUM(total),0) FROM pesanan p WHERE p.user=u.username AND p.status IN ('Dikemas','Dikirim','Selesai')) AS tot "
                          "FROM users u ORDER BY role, username")
        s.t.load(["Username", "Nama", "Peran", "Email", "No. HP", "Kota", "Pesanan", "Total Belanja", "Bergabung"],
                 [[u["username"], u["nama"], LEVEL_ROLE.get(u["role"], u["role"]), u["email"], u["hp"], u["kota"], u["n"], rp(u["tot"]), fmt_dt(u["dibuat"], "%d/%m/%Y")] for u in s.rows],
                 {"Username": 100, "Nama": 170, "Peran": 100, "Email": 190, "No. HP": 120, "Kota": 100, "Pesanan": 70, "Total Belanja": 120, "Bergabung": 90},
                 ["top" if u["role"] == "admin" else None for u in s.rows], iids=[u["username"] for u in s.rows], stretch="Nama")

    def sel(s):
        i = s.t.selected()
        if i is None:
            messagebox.showinfo("Pengguna", "Pilih pengguna terlebih dahulu.")
        return i

    def add(s):
        def save(d):
            if not d["username"] or not d["nama"] or len(d["pw"]) < 6:
                return "Username, nama wajib diisi dan sandi minimal 6 karakter."
            try:
                s.db.add_user(d["username"], d["pw"], d["nama"], d["role"], d["email"], d["hp"])
            except sqlite3.IntegrityError:
                return "Username sudah dipakai."
            s.load()
        FormWin(s, "Tambah Pengguna", [("username", "Username", "text", None), ("nama", "Nama lengkap", "text", None), ("pw", "Kata sandi (min. 6)", "pass", None),
                                       ("role", "Peran", "choice", ["user", "admin"]), ("email", "Email", "text", None), ("hp", "No. HP", "text", None)], {}, save, "440x560")

    def reset(s):
        u = s.sel()
        if u and messagebox.askyesno("Reset Sandi", f"Atur ulang sandi '{u}' menjadi 'user123'?"):
            s.db.change_pw(u, "user123")
            messagebox.showinfo("Reset Sandi", "Sandi diatur ke: user123")

    def delete(s):
        u = s.sel()
        if not u:
            return
        if u == s.app.user["username"]:
            return messagebox.showwarning("Pengguna", "Anda tidak dapat menghapus akun yang sedang dipakai.")
        tgt = next((r for r in s.rows if r["username"] == u), None)
        if tgt and tgt["role"] == "admin" and sum(1 for r in s.rows if r["role"] == "admin") <= 1:
            return messagebox.showwarning("Pengguna", "Admin terakhir tidak boleh dihapus.")
        if messagebox.askyesno("Hapus Pengguna", f"Hapus pengguna '{u}'? Riwayat pesanannya tetap tersimpan."):
            s.db.del_user(u)
            s.load()


class PesanPage(Page):
    def build(s):
        s.grid_columnconfigure(0, weight=1)
        s.grid_rowconfigure(1, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        abtn(bar, "👁 Baca Pesan", s.read, "pri", width=130).pack(side="left")
        abtn(bar, "🗑 Hapus", s.delete, "danger", width=90).pack(side="left", padx=6)
        s.t = Table(s, height=15)
        s.t.grid(row=1, column=0, sticky="nsew")
        s.t.tv.bind("<Double-1>", lambda e: s.read())
        s.load()

    def load(s):
        s.rows = s.db.all("SELECT * FROM pesan ORDER BY id DESC")
        s.t.load(["Waktu", "Nama", "Email", "Subjek", "Status"], [[fmt_dt(m["tgl"]), m["nama"], m["email"], m["subjek"], "Dibaca" if m["dibaca"] else "● Baru"] for m in s.rows],
                 {"Waktu": 130, "Nama": 150, "Email": 200, "Subjek": 300, "Status": 80}, ["low" if not m["dibaca"] else None for m in s.rows],
                 iids=[m["id"] for m in s.rows], stretch="Subjek")

    def cur(s):
        i = s.t.selected()
        if i is None:
            messagebox.showinfo("Pesan", "Pilih pesan terlebih dahulu.")
            return None
        return next(m for m in s.rows if str(m["id"]) == str(i))

    def read(s):
        m = s.cur()
        if m:
            s.db.q("UPDATE pesan SET dibaca=1 WHERE id=?", (m["id"],))
            messagebox.showinfo(m["subjek"], f"Dari: {m['nama']} <{m['email']}>\n{fmt_dt(m['tgl'])}\n\n{m['isi']}")
            s.load()

    def delete(s):
        m = s.cur()
        if m and messagebox.askyesno("Hapus", "Hapus pesan ini?"):
            s.db.q("DELETE FROM pesan WHERE id=?", (m["id"],))
            s.load()


# ------------------------------------------------------------------ laporan & pengaturan
class LaporanPage(Page):
    def build(s):
        s.grid_columnconfigure((0, 1), weight=1, uniform="l")
        s.grid_rowconfigure(2, weight=1)
        bar = ctk.CTkFrame(s, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        s.per = cbx(bar, values=["7 Hari Terakhir", "30 Hari Terakhir", "90 Hari Terakhir", "Bulan Ini", "Tahun Ini"], state="readonly", width=190, command=lambda v: s.refresh())
        s.per.set("30 Hari Terakhir")
        s.per.pack(side="left")
        abtn(bar, "⬇ Excel", s.xls, "soft", width=100).pack(side="left", padx=8)
        abtn(bar, "⬇ CSV", s.csv, "soft", width=90).pack(side="left")
        s.kp = ctk.CTkFrame(s, fg_color="transparent")
        s.kp.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        s.c1, s.c2 = Chart(s, 5, 3.2, fixed=300), Chart(s, 5, 3.2, fixed=300)
        s.c1.grid(row=2, column=0, sticky="nsew", padx=(0, 5))
        s.c2.grid(row=2, column=1, sticky="nsew", padx=(5, 0))
        s.t = Table(s, height=7)
        s.t.grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(10, 0))
        s.refresh()

    def refresh(s):
        d1, d2 = period_range(s.per.get())
        s.rep = r = report_data(s.db, d1, d2)
        k = r["kpi"]
        for w in s.kp.winfo_children():
            w.destroy()
        kpi_cards(s.kp, [("Total Penjualan", rp(k["omzet"]), f"{d1:%d/%m} - {d2:%d/%m/%Y}", "💰", KCOL[0], TINTS[0], k["omzet"], rp),
                         ("Jumlah Pesanan", str(k["jml"]), f"rata-rata {rp(k['rata'])}", "🧾", KCOL[1], TINTS[1], k["jml"], "{:.0f}"),
                         ("Buku Terjual", str(k["item"]), "unit", "📚", KCOL[2], TINTS[2], k["item"], "{:.0f}"),
                         ("Pelanggan Aktif", str(k["pelanggan"]), "membeli di periode ini", "👥", KCOL[3], TINTS[3], k["pelanggan"], "{:.0f}")], h=96).pack(fill="x")
        s.c1.anim(lambda ax, kk: trend_chart(ax, r["daily"], "Penjualan Harian", kk))
        s.c2.anim(lambda ax, kk: donut(ax, r["cat"], "Penjualan per Kategori", kk))
        top = r["top"].head(15)
        s.t.load(["Produk", "Kategori", "Terjual", "Omzet"], [[x.judul, x.kategori, int(x.qty), rp(x.omzet)] for x in top.itertuples()],
                 {"Produk": 360, "Kategori": 170, "Terjual": 80, "Omzet": 130}, stretch="Produk")

    def path(s, ext):
        return filedialog.asksaveasfilename(defaultextension=ext, initialfile=f"laporan_bukuverse_{dt.date.today():%Y%m%d}{ext}")

    def xls(s):
        p = s.path(".xlsx")
        if not p:
            return
        r = s.rep
        with pd.ExcelWriter(p, engine="openpyxl") as w:
            pd.DataFrame([{"Periode": f"{r['d1']} s/d {r['d2']}", "Total Penjualan": r["kpi"]["omzet"], "Pesanan": r["kpi"]["jml"],
                           "Buku Terjual": r["kpi"]["item"], "Pelanggan": r["kpi"]["pelanggan"]}]).to_excel(w, sheet_name="Ringkasan", index=False)
            pd.DataFrame(r["orders"]).drop(columns=["alamat"], errors="ignore").to_excel(w, sheet_name="Pesanan", index=False)
            r["top"].to_excel(w, sheet_name="Produk Terlaris", index=False)
        open_file(p)

    def csv(s):
        p = s.path(".csv")
        if p:
            pd.DataFrame(s.rep["orders"]).to_csv(p, index=False, encoding="utf-8-sig")
            open_file(p)


class SettingPage(ScrollPage):
    def build(s):
        st = s.db.settings()
        c = card(s)
        c.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(c, text="Profil Toko", font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 4))
        s.e = {}
        for k, lb in (("toko", "Nama toko"), ("alamat", "Alamat"), ("telp", "Telepon"), ("email", "Email"), ("jam", "Jam operasional"), ("gratis_ongkir", "Minimal belanja gratis ongkir (Rp)")):
            ctk.CTkLabel(c, text=lb, font=F(11, True), text_color=MUTED).pack(anchor="w", padx=18, pady=(6, 0))
            e = ctk.CTkEntry(c, height=34)
            e.pack(fill="x", padx=18)
            e.insert(0, st[k])
            s.e[k] = e
        pbtn(c, "💾 Simpan Pengaturan", s.save, "pri", width=190).pack(anchor="e", padx=18, pady=14)
        c2 = card(s)
        c2.pack(fill="x", pady=10)
        ctk.CTkLabel(c2, text="Keamanan & Data", font=F(15, True), text_color=TEXT).pack(anchor="w", padx=18, pady=(14, 8))
        row = ctk.CTkFrame(c2, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 14))
        for tx, cmd, kind, w in (("🔑 Ganti Sandi Saya", s.chpw, "soft", 160), ("💾 Backup Database", s.bk, "soft", 160),
                                 ("⚡ Tambah Pesanan Contoh", s.dummy, "soft", 190), ("🗑 Hapus Semua Pesanan", s.reset, "danger", 190)):
            pbtn(row, tx, cmd, kind, width=w).pack(side="left", padx=4)

    def save(s):
        if not parse_num(s.e["gratis_ongkir"].get(), -1) >= 0:
            return messagebox.showwarning("Pengaturan", "Minimal gratis ongkir harus angka.")
        for k, e in s.e.items():
            s.db.set(k, str(parse_num(e.get())) if k == "gratis_ongkir" else e.get().strip())
        messagebox.showinfo("Pengaturan", "Pengaturan disimpan.")

    def chpw(s):
        def save(d):
            if not s.db.login(s.app.user["username"], d["a"]):
                return "Sandi lama salah."
            if len(d["b"]) < 6 or d["b"] != d["c"]:
                return "Sandi baru minimal 6 karakter dan harus sama dengan pengulangan."
            s.db.change_pw(s.app.user["username"], d["b"])
            messagebox.showinfo("Ganti Sandi", "Kata sandi diganti.")
        FormWin(s, "Ganti Sandi", [("a", "Sandi lama", "pass", None), ("b", "Sandi baru", "pass", None), ("c", "Ulangi sandi baru", "pass", None)], {}, save, "420x420")

    def bk(s):
        p = filedialog.asksaveasfilename(defaultextension=".db", initialfile=f"backup_bukuverse_{dt.date.today():%Y%m%d}.db")
        if p:
            s.db.backup(p)
            messagebox.showinfo("Backup", "Backup database berhasil disimpan.")

    def dummy(s):
        s.db.seed_orders(40)
        messagebox.showinfo("Data Contoh", "40 pesanan contoh ditambahkan.")

    def reset(s):
        if messagebox.askyesno("Hapus Pesanan", "Hapus SEMUA riwayat pesanan? Tindakan ini tidak dapat dibatalkan."):
            s.db.reset_orders()
            messagebox.showinfo("Pesanan", "Semua pesanan dihapus.")



# ================================================================== LOGIN & APLIKASI
LOGIN_CHIPS = (("📚", "Ribuan judul buku, komik & e-book", (59, 130, 246), (6, 182, 212)),
               ("🏷", "Promo, voucher & gratis ongkir", (249, 115, 22), (236, 72, 153)),
               ("🚚", "Dikirim cepat ke seluruh Indonesia", (34, 197, 94), (132, 204, 22)))
LOGIN_CARD = "#FFFFFF"          # kartu login putih, aksen violet -> pink


def make_login_scene(w, h, sc, books, cfont):
    """Latar berwarna-warni (gambar statis) + sprite terpisah (cover, chip, logo, kartu) yang dianimasikan di canvas."""
    w, h = max(600, int(w)), max(400, int(h))
    im = _mgrad(w, h, [(55, 48, 163), (109, 40, 217), (192, 38, 211), (244, 63, 94)])
    shade = np.zeros((h, w, 4), np.uint8)
    shade[..., :3] = (45, 10, 130)
    shade[..., 3] = (np.linspace(0, 1, h)[:, None] * 55).astype(np.uint8)
    im = Image.alpha_composite(im, Image.fromarray(shade))
    qw, qh = max(1, w // 4), max(1, h // 4)
    bl = Image.new("RGBA", (qw, qh), (0, 0, 0, 0))
    d = ImageDraw.Draw(bl)
    u = min(qw, qh)
    for cx_, cy_, r_, col in [(.10, .12, .30, (34, 211, 238, 125)), (.32, 1.0, .34, (251, 146, 60, 80)), (.96, .04, .30, (244, 114, 182, 150)),
                              (.62, .58, .28, (99, 102, 241, 115)), (.02, .78, .22, (163, 230, 53, 75)), (.88, .95, .25, (56, 189, 248, 110))]:
        d.ellipse([cx_ * qw - r_ * u, cy_ * qh - r_ * u, cx_ * qw + r_ * u, cy_ * qh + r_ * u], fill=col)
    bl = bl.filter(ImageFilter.GaussianBlur(u * .12)).resize((w, h), Image.BICUBIC)
    im = Image.alpha_composite(im, bl)
    dc = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(dc)
    rnd = random.Random(11)
    for cx_, cy_, r_ in [(.07, .90, .09), (.48, .07, .06), (.93, .90, .11), (.20, .08, .04)]:
        r = r_ * min(w, h)
        d.ellipse([cx_ * w - r, cy_ * h - r, cx_ * w + r, cy_ * h + r], outline=(255, 255, 255, 70), width=max(2, int(3 * sc)))
    for _ in range(9):
        _star(d, rnd.randint(0, w), rnd.randint(0, h), rnd.randint(8, 18) * sc, rnd.choice([(253, 224, 71, 200), (255, 255, 255, 190), (251, 207, 232, 200)]))
    im = Image.alpha_composite(im, dc)

    lay = {}
    card_w, card_h = int(440 * sc), int(min(590 * sc, h - 30 * sc))
    cx = w - card_w / 2 - max(36 * sc, w * .065)
    cy = h / 2
    x0 = max(48 * sc, w * .05)
    y0 = max(20 * sc, h / 2 - 372 * sc / 2)
    lay.update(cx=cx, cy=cy, x0=x0, title_y=y0 + 84 * sc, tag_y=y0 + 150 * sc, w=w, h=h)
    # ---- cover buku (sprite melayang)
    covers = []
    left_end, card_left = x0 + 400 * sc, cx - card_w / 2
    if books and card_left - left_end > 170 * sc:
        mid = (left_end + card_left) / 2
        hh = min(h * .26, 250 * sc)
        cwid = hh * 300 / 440
        for i, (dx, py, ang) in enumerate(((-.55, .26, -9), (.5, .45, 8), (-.5, .65, 9), (.55, .83, -8))):
            ch = int(hh)
            cw = int(ch * 300 / 440)
            c = cover_pil(books[i % len(books)], 300, 440).resize((cw, ch), Image.LANCZOS)
            mk = Image.new("L", c.size, 0)
            ImageDraw.Draw(mk).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=max(3, cw // 24), fill=255)
            c = c.copy()
            c.putalpha(mk)
            c = c.rotate(ang, expand=True, resample=Image.BICUBIC)
            m = int(30 * sc)
            spr = Image.new("RGBA", (c.width + 2 * m, c.height + 2 * m), (0, 0, 0, 0))
            _shadowed_paste(spr, c, m, m, blur=max(4, int(hh * .03)))
            covers.append((spr, mid + dx * cwid, py * h, i * 1.7))
    lay["covers"] = covers
    # ---- logo
    lg = make_logo(int(72 * sc))
    m = int(16 * sc)
    spr = Image.new("RGBA", (lg.width + 2 * m, lg.height + 2 * m), (0, 0, 0, 0))
    _shadowed_paste(spr, lg, m, m, blur=int(8 * sc), op=120)
    lay["logo"] = (spr, x0 + lg.width / 2, y0 + lg.height / 2)
    # ---- chip fitur
    chips, cy0 = [], y0 + 196 * sc
    chip_w = int(max([400 * sc] + [cfont.measure(t[1]) + 88 * sc for t in LOGIN_CHIPS]))
    lay["chip_w"] = chip_w
    for i, (ic, tx, c1, c2) in enumerate(LOGIN_CHIPS):
        ph = int(46 * sc)
        pw = chip_w
        y = int(cy0 + i * 58 * sc)
        ov = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
        od = ImageDraw.Draw(ov)
        od.rounded_rectangle([0, 0, pw - 1, ph - 1], radius=ph // 2, fill=(255, 255, 255, 48), outline=(255, 255, 255, 110), width=max(1, int(sc)))
        ic_d = int(34 * sc)
        ico = _grad(ic_d, ic_d, c1, c2, 1.0, 1.0)
        mk = Image.new("L", (ic_d, ic_d), 0)
        ImageDraw.Draw(mk).ellipse([0, 0, ic_d - 1, ic_d - 1], fill=255)
        ico.putalpha(mk)
        ov.alpha_composite(ico, (int(6 * sc), (ph - ic_d) // 2))
        chips.append((ov, x0, y, ic, tx, x0 + 6 * sc + ic_d / 2, x0 + 6 * sc + ic_d + 14 * sc, y + ph / 2))
    lay["chips"] = chips
    # ---- kartu
    pad = int(50 * sc)
    layer = Image.new("RGBA", (card_w + 2 * pad, card_h + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad, pad + int(14 * sc), pad + card_w, pad + card_h + int(14 * sc)], radius=int(28 * sc), fill=(10, 0, 50, 150))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(int(20 * sc))))
    mask = Image.new("L", (card_w, card_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=int(28 * sc), fill=255)
    body = Image.new("RGBA", (card_w, card_h), (255, 255, 255, 255))
    ImageDraw.Draw(body).rounded_rectangle([0, 0, card_w - 1, card_h - 1], radius=int(28 * sc), outline=(221, 214, 254, 255), width=max(1, int(1.5 * sc)))
    body.putalpha(ImageChops.multiply(body.getchannel("A"), mask))
    layer.alpha_composite(body, (pad, pad))
    sth = int(8 * sc)
    layer.paste(_mgrad(card_w, sth, RAINBOW), (pad, pad), mask.crop((0, 0, card_w, sth)))
    lay["card"] = layer
    return im.convert("RGB"), lay


def make_bubble(size, col):
    S = max(6, int(size))
    b = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(b).ellipse([1, 1, S - 2, S - 2], fill=col + (55,), outline=(255, 255, 255, 150), width=max(1, S // 12))
    ImageDraw.Draw(b).ellipse([S * .22, S * .2, S * .42, S * .38], fill=(255, 255, 255, 140))
    return b


class App(ctk.CTk):
    NAV = [("dash", "Dashboard", Dashboard, "Dashboard"), ("produk", "Produk & Stok", ProdukPage, "Produk & Stok"),
           ("master", "Kategori & Penerbit", MasterPage, "Kategori & Penerbit"), ("pesanan", "Pesanan", PesananPage, "Pesanan Pelanggan"),
           ("promo", "Promo & Voucher", PromoPage, "Promo, Banner & Voucher"), ("konten", "Konten Situs", KontenPage, "Blog, Acara & Toko"),
           ("user", "Pengguna", PelangganPage, "Data Pengguna"), ("pesan", "Pesan Masuk", PesanPage, "Pesan dari Pelanggan"),
           ("lap", "Laporan", LaporanPage, "Laporan & Grafik"), ("set", "Pengaturan", SettingPage, "Pengaturan")]
    NAV_ICON = {"dash": "grid", "produk": "books", "master": "folder", "pesanan": "clipboard", "promo": "tag",
                "konten": "news", "user": "users", "pesan": "mail", "lap": "chart", "set": "gear"}

    def __init__(s):
        super().__init__()
        s.title(f"{APP_NAME} - {APP_SUB}")
        s.geometry("1280x780")
        s.minsize(1050, 660)
        s.attributes("-alpha", 0.0)
        s.after(80, s._maximize)
        s.after(160, s._fade)
        s.after(350, s._set_icon)
        s.configure(fg_color=BG)
        s.db, s.user, s.store, s.cur, s._lw, s._rj = DB(), None, None, "dash", 0, None
        style_tree(scale_of(s))
        s.bind("<Configure>", s._cfg)
        s.bind("<Button-1>", s._any_click, add="+")
        s.show_login()

    # ---- utilitas
    def _any_click(s, e):
        try:
            if s.store is not None and s.store.winfo_exists():
                s.store.on_global_click(e)
        except Exception:
            pass

    def _cfg(s, e):
        if e.widget is not s or not s.store:
            return
        try:
            if not s.store.winfo_exists() or abs(e.width - s._lw) < 120:
                return
        except Exception:
            return
        s._lw = e.width
        if s._rj:
            s.after_cancel(s._rj)
        s._rj = s.after(450, lambda: s.store.on_resize() if s.store and s.store.winfo_exists() else None)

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
        s.store = None
        for w in s.winfo_children():
            w.destroy()
        for i in range(4):
            s.grid_columnconfigure(i, weight=0, minsize=0)
            s.grid_rowconfigure(i, weight=0, minsize=0)

    def need_login(s, msg, back=None):
        messagebox.showinfo("Masuk Diperlukan", msg)
        s.show_login(back=back)

    def logout(s):
        if messagebox.askyesno("Keluar", "Yakin ingin keluar dari akun?"):
            s.user = None
            s.show_login()                  # selalu kembali ke layar masuk

    def after_login(s, u, back=None):
        s.db.cart_merge(GUEST, u["username"])
        s.user = u
        if u["role"] == "admin" and not back:
            s.show_admin()
        else:
            s.show_store(back or ("home", {}))

    # ---- login
    def show_login(s, back=None, tab="Masuk"):
        s.clear()
        s.user = None
        books = s.db.books(tipe="Buku", sort="Terpopuler", limit=8)
        cv = tk.Canvas(s, highlightthickness=0, bd=0, bg="#4A2BC0")
        cv.place(x=0, y=0, relwidth=1, relheight=1)
        CARD = LOGIN_CARD
        host = tk.Frame(cv, bg=CARD, bd=0, highlightthickness=0)          # isi kartu (melayang di atas gambar kartu)
        wid = cv.create_window(-900, -900, window=host, anchor="center", state="hidden")
        st = {"job": None, "size": None, "t": 0, "it": None}
        tv = tk.StringVar(value=tab)
        ctk.CTkLabel(host, text="Selamat Datang", font=F(26, True), text_color="#1E1B4B").pack(pady=(8, 0), padx=46)
        ctk.CTkLabel(host, text="Masuk atau daftar untuk mulai berbelanja", font=F(12), text_color=MUTED).pack(pady=(2, 12))
        body = ctk.CTkFrame(host, fg_color=CARD, corner_radius=0)
        msg = ctk.CTkLabel(host, text="", font=F(11, True), text_color="#DC2626", wraplength=340)

        def ent(parent, ph, secret=False):
            e = ctk.CTkEntry(parent, placeholder_text=ph, placeholder_text_color="#8B85B8", height=42, width=340, corner_radius=21,
                             border_width=2, border_color="#DDD6FE", fg_color="#F7F5FF", text_color="#1E1B4B", show="•" if secret else "", font=F(12))
            e.pack(pady=5)
            e.bind("<FocusIn>", lambda ev, w=e: w.configure(border_color="#7C3AED"), add="+")
            e.bind("<FocusOut>", lambda ev, w=e: w.configure(border_color="#DDD6FE"), add="+")
            return e

        def draw(v=None):
            for w in body.winfo_children():
                w.destroy()
            msg.configure(text="")
            if tv.get() == "Masuk":
                u, p = ent(body, "👤  Username"), ent(body, "🔒  Kata sandi", True)

                def do():
                    r = s.db.login(u.get(), p.get())
                    if not r:
                        return msg.configure(text="Username atau kata sandi salah.")
                    s.after_login(r, back)

                def fill(a, b):
                    u.delete(0, "end")
                    u.insert(0, a)
                    p.delete(0, "end")
                    p.insert(0, b)
                    msg.configure(text="")
                p.bind("<Return>", lambda e: do())
                u.bind("<Return>", lambda e: p.focus())
                GBtn(body, "Masuk  →", do, w=340, h=46, size=14, pill=True, colors=((124, 58, 237), (236, 72, 153))).pack(pady=(12, 6))
                dm = ctk.CTkFrame(body, fg_color=CARD, corner_radius=0)
                dm.pack(pady=(4, 0))
                ctk.CTkLabel(dm, text="Akun demo:", font=F(10), text_color=MUTED).pack(side="left", padx=(0, 6))
                for lbl, uu, pp, col in (("👑 Admin", "admin", "admin123", "#7C3AED"), ("🧑 Pengguna", "user", "user123", "#0EA5E9")):
                    ctk.CTkButton(dm, text=lbl, width=100, height=28, corner_radius=14, fg_color=col, hover_color=_darken(col), text_color="white",
                                  font=F(11, True), command=lambda a=uu, b=pp: fill(a, b)).pack(side="left", padx=3)
                u.focus()
            else:
                f = {k: ent(body, ph, k in ("pw", "pw2")) for k, ph in (("nama", "🙂  Nama lengkap"), ("user", "👤  Username"), ("email", "✉  Email"),
                                                                        ("pw", "🔒  Kata sandi (min. 6 karakter)"), ("pw2", "🔒  Ulangi kata sandi"))}

                def reg():
                    d = {k: e.get().strip() for k, e in f.items()}
                    d["pw"], d["pw2"] = f["pw"].get(), f["pw2"].get()
                    if not d["nama"] or not d["user"]:
                        return msg.configure(text="Nama dan username wajib diisi.")
                    if not re.match(r"^[A-Za-z0-9_.]{3,}$", d["user"]):
                        return msg.configure(text="Username minimal 3 karakter (huruf/angka/_/.).")
                    if d["email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", d["email"]):
                        return msg.configure(text="Format email tidak valid.")
                    if len(d["pw"]) < 6 or d["pw"] != d["pw2"]:
                        return msg.configure(text="Sandi minimal 6 karakter dan harus sama.")
                    try:
                        s.db.add_user(d["user"], d["pw"], d["nama"], "user", d["email"])
                    except sqlite3.IntegrityError:
                        return msg.configure(text="Username sudah dipakai.")
                    s.after_login(s.db.login(d["user"], d["pw"]), back)
                f["pw2"].bind("<Return>", lambda e: reg())
                GBtn(body, "Daftar Sekarang  ✨", reg, w=340, h=46, size=14, pill=True, colors=((16, 185, 129), (6, 182, 212))).pack(pady=(12, 4))
                f["nama"].focus()
        seg(host, ["Masuk", "Daftar"], variable=tv, command=draw, sel="#7C3AED", width=340, height=38, track=(241, 238, 255), off="#5B5688").pack(pady=(0, 8))
        body.pack(padx=40)
        msg.pack(pady=(2, 0))
        link_label(host, "Lanjutkan sebagai Tamu  →", lambda: s.show_store(back or ("home", {})), size=12, bold=True, color="#7C3AED").pack(pady=(8, 10))
        draw()

        # ------------------------------------------------ gambar & sprite
        def render(w, h):
            try:
                if not cv.winfo_exists():
                    return
                sc = scale_of(s)
                cfont = tkfont.Font(family="Segoe UI", size=-max(8, int(14 * sc)), weight="bold")
                im, lay = make_login_scene(w, h, sc, books, cfont)
                refs = [ImageTk.PhotoImage(im)]
                cv.delete("scene")
                cv.create_image(0, 0, anchor="nw", image=refs[0], tags="scene")
                tf = tkfont.Font(family="Segoe UI", size=-int(50 * sc), weight="bold")
                tagline = "Toko buku online untuk semua pecinta bacaan."
                gf = tkfont.Font(family="Segoe UI", size=-int(12 * sc))
                for px in range(int(26 * sc), int(12 * sc), -1):     # huruf terbesar yang masih selebar kotak
                    gf.configure(size=-px)
                    if gf.measure(tagline) <= lay["chip_w"]:
                        break
                ef = tkfont.Font(family="Segoe UI Emoji", size=-int(17 * sc))
                refs += [cfont, tf, gf, ef]

                def spr(pil, x, y, anchor="center"):
                    ph = ImageTk.PhotoImage(pil)
                    refs.append(ph)
                    return cv.create_image(x, y, image=ph, anchor=anchor, tags="scene")
                it = {"sc": sc, "cx": lay["cx"], "cy": lay["cy"], "bub": [], "cov": [], "hero": [], "chips": []}
                rnd = random.Random(5)
                cols = [(244, 114, 182), (103, 232, 249), (253, 224, 71), (196, 181, 253), (255, 255, 255)]
                bim = {}
                for _ in range(18):
                    size, col = rnd.choice((10, 16, 24, 34)) * sc, rnd.choice(cols)
                    key = (size, col)
                    if key not in bim:
                        bim[key] = ImageTk.PhotoImage(make_bubble(size, col))
                        refs.append(bim[key])
                    x, y = rnd.uniform(0, lay["w"]), rnd.uniform(0, lay["h"])
                    it["bub"].append([cv.create_image(x, y, image=bim[key], tags="scene"), x, y, rnd.uniform(.35, 1.1) * sc, rnd.uniform(0, 6.28), rnd.uniform(6, 20) * sc])
                for (pil, x, y, ph) in lay["covers"]:
                    it["cov"].append((spr(pil, x, y), x, y, ph))
                x0 = lay["x0"]
                lg, lx, ly = lay["logo"]
                it["hero"].append([(spr(lg, lx, ly), lx, ly)])
                it["hero"].append([(cv.create_text(x0 + 2 * sc, lay["title_y"] + 3 * sc, text=APP_NAME, anchor="nw", font=tf, fill="#2A0F6B", tags="scene"), x0 + 2 * sc, lay["title_y"] + 3 * sc),
                                   (cv.create_text(x0, lay["title_y"], text=APP_NAME, anchor="nw", font=tf, fill="white", tags="scene"), x0, lay["title_y"])])
                it["hero"].append([(cv.create_text(x0, lay["tag_y"], text=tagline, anchor="nw", font=gf, fill="#FDE68A", tags="scene"), x0, lay["tag_y"])])
                for (pil, bx, by, ic, tx, ix, tx_x, ty) in lay["chips"]:
                    it["chips"].append([(spr(pil, bx, by, "nw"), bx, by),
                                        (cv.create_text(ix, ty, text=ic, font=ef, fill="white", tags="scene"), ix, ty),
                                        (cv.create_text(tx_x, ty, text=tx, anchor="w", font=cfont, fill="white", tags="scene"), tx_x, ty)])
                card_pil = lay["card"]
                it["card"] = spr(card_pil, lay["cx"], lay["cy"])
                cv.tag_raise(wid)
                s._lrefs = refs
                st["it"] = it
                tick(True)
            except Exception:
                import traceback
                traceback.print_exc()

        def ease(p):
            p = 0.0 if p < 0 else 1.0 if p > 1 else p
            return 1 - (1 - p) ** 3

        def tick(once=False):
            try:
                if not cv.winfo_exists():
                    return
            except Exception:
                return
            it = st["it"]
            if it is not None:
                try:
                    if not once:
                        st["t"] += 1
                    t, sc = st["t"], it["sc"]
                    off = (1 - ease((t - 2) / 26.0)) * 90 * sc            # kartu naik dari bawah
                    cv.coords(it["card"], it["cx"], it["cy"] + off)
                    cv.coords(wid, it["cx"], it["cy"] + off)
                    cv.itemconfigure(wid, state="normal" if t > 1 else "hidden")
                    for k, grp in enumerate(it["hero"]):                    # logo, judul, tagline meluncur dari kiri
                        dx = -(1 - ease((t - 3 * k) / 22.0)) * 160 * sc
                        for i_, bx, by in grp:
                            cv.coords(i_, bx + dx, by)
                    for k, grp in enumerate(it["chips"]):                   # chip fitur masuk berurutan
                        dx = -(1 - ease((t - 10 - 6 * k) / 22.0)) * 220 * sc
                        for i_, bx, by in grp:
                            cv.coords(i_, bx + dx, by)
                    for i_, x, y, ph in it["cov"]:                          # cover melayang naik-turun
                        dx = (1 - ease((t - 12 - 5 * ph / 1.7) / 28.0)) * 200 * sc
                        cv.coords(i_, x + dx, y + math.sin(t * .05 + ph) * 9 * sc)
                    for b in it["bub"]:                                     # gelembung melayang ke atas
                        b[2] -= b[3]
                        if b[2] < -40:
                            b[2] = st["it"] and (cv.winfo_height() + 40)
                        cv.coords(b[0], b[1] + math.sin(t * .03 + b[4]) * b[5], b[2])
                except Exception:
                    pass
            if not once:
                cv.after(33, tick)

        def on_cfg(e):
            if e.width < 300 or e.height < 300 or st["size"] == (e.width, e.height):
                return
            st["size"] = (e.width, e.height)
            if st["job"]:
                try:
                    cv.after_cancel(st["job"])
                except Exception:
                    pass
            st["job"] = cv.after(140, lambda: render(*st["size"]))
        cv.bind("<Configure>", on_cfg)
        cv.after(60, tick)

    # ---- toko pengguna
    def show_store(s, start=("home", {})):
        s.clear()
        s.grid_rowconfigure(0, weight=1)
        s.grid_columnconfigure(0, weight=1)
        s.store = Store(s, start)
        s.store.grid(row=0, column=0, sticky="nsew")
        s._lw = s.winfo_width()

    # ---- admin
    def show_admin(s):
        s.clear()
        s.grid_columnconfigure(1, weight=1)
        s.grid_rowconfigure(0, weight=1)
        sb = ctk.CTkFrame(s, fg_color=SIDE, width=250, corner_radius=0)
        sb.grid(row=0, column=0, sticky="ns")
        sb.pack_propagate(False)
        s.logo_img = ctk.CTkImage(make_logo(160), size=(44, 44))
        hd = ctk.CTkFrame(sb, fg_color="transparent")
        hd.pack(fill="x", padx=18, pady=(20, 10))
        ctk.CTkLabel(hd, image=s.logo_img, text="").pack(side="left")
        tb = ctk.CTkFrame(hd, fg_color="transparent")
        tb.pack(side="left", padx=10)
        ctk.CTkLabel(tb, text=APP_NAME, font=F(17, True), text_color="white").pack(anchor="w")
        ctk.CTkLabel(tb, text="Panel Admin", font=F(10), text_color="#9FB0F5").pack(anchor="w")
        # footer dipasang lebih dulu di dasar sidebar -> tombol Logout TIDAK PERNAH terpotong walau layar pendek
        ft = ctk.CTkFrame(sb, fg_color="transparent")
        ft.pack(side="bottom", fill="x", pady=(0, 12))
        chip = ctk.CTkFrame(ft, fg_color=NAV_HOVER, corner_radius=12)
        chip.pack(fill="x", padx=14)
        ctk.CTkLabel(chip, text=f"  {s.user['nama']}", image=ctk_icon("user", "white", 16), compound="left", font=F(12, True),
                     text_color="white").pack(anchor="w", padx=14, pady=(8, 0))
        ctk.CTkLabel(chip, text="Administrator", font=F(10), text_color="#9FB0F5").pack(anchor="w", padx=14, pady=(0, 8))
        s.navb = {}
        for key, label, _, _ in s.NAV:
            col = CHIP_COLORS[len(s.navb) % len(CHIP_COLORS)]
            b = GBtn(sb, label, lambda k=key: s.show(k), w=222, h=36, size=12, kind="nav", anchor="w", bg=SIDE, colors=col,
                     icon=s.NAV_ICON.get(key))
            b.pack(padx=14, pady=1)
            s.navb[key] = b
        ctk.CTkFrame(sb, height=1, fg_color="#2A3590").pack(fill="x", padx=20, pady=6)
        GBtn(sb, "Lihat Toko", lambda: s.show_store(("home", {})), w=222, h=36, size=12, kind="nav", anchor="w", bg=SIDE, icon="store").pack(padx=14, pady=1)
        GBtn(sb, "Logout", s.logout, w=222, h=36, size=12, kind="nav", anchor="w", bg=SIDE, icon="logout").pack(padx=14, pady=1)
        main = ctk.CTkFrame(s, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew", padx=18, pady=14)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        top.grid_columnconfigure(0, weight=1)
        s.head = ctk.CTkLabel(top, text="", font=F(22, True), text_color=TEXT)
        s.head.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(top, text=f"  {s.user['nama']}", image=ctk_icon("user", MUTED, 16), compound="left", font=F(12, True),
                     text_color=MUTED).grid(row=0, column=1, padx=10)
        abtn(top, "Lihat Toko", lambda: s.show_store(("home", {})), width=130, icon="store").grid(row=0, column=2, padx=4)
        s.body = ctk.CTkFrame(main, fg_color=BG)
        s.body.grid(row=1, column=0, sticky="nsew")
        s.body.grid_columnconfigure(0, weight=1)
        s.body.grid_rowconfigure(0, weight=1)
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
