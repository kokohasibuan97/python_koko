import os
import subprocess
import tempfile
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

BANK = ["", "BCA", "BRI", "BNI", "Mandiri"]


def ke_angka(teks):
    """'20.000,00' -> 20000.0"""
    teks = teks.strip().replace(".", "").replace(",", ".")
    nilai = float(teks or 0)
    if not 0 <= nilai < 1e12:
        raise ValueError
    return nilai


def rupiah(nilai):
    """20000.0 -> '20.000,00'"""
    return f"{nilai:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".")


class Pembayaran(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Pembayaran")
        self.resizable(False, False)
        f = ttk.Frame(self, padding=20)
        f.grid()

        tk.Label(f, text="Total :", font=("Segoe UI", 16)).grid(row=0, column=0, sticky="e")
        self.total = tk.Entry(f, font=("Segoe UI", 36), justify="right", width=18)
        self.total.insert(0, "17.248,00")
        self.total.grid(row=0, column=1, columnspan=4, sticky="we", pady=8)
        self.inputs = [self.total]

        self.bayar = {}
        self.bank = {}
        self.rekening = {}
        for baris, nama in enumerate(["Tunai", "Kredit", "Kartu Debit", "Kartu Kredit", "Deposit"], 1):
            tk.Label(f, text=nama + " :").grid(row=baris, column=0, sticky="e", pady=2)
            e = tk.Entry(f, justify="right", width=18)
            e.insert(0, "20.000,00" if nama == "Tunai" else "0,00")
            e.grid(row=baris, column=1, sticky="we", padx=5)
            self.bayar[nama] = e
            self.inputs.append(e)
            if nama.startswith("Kartu"):
                tk.Label(f, text="Bank :").grid(row=baris, column=2)
                c = ttk.Combobox(f, values=BANK, width=12, state="readonly")
                c.grid(row=baris, column=3, sticky="w")
                self.bank[nama] = c

                kolom = ttk.Frame(f)
                kolom.grid(row=baris, column=4, sticky="w", padx=(8, 0))
                tk.Label(kolom, text="Rekening :").pack(side="left")
                r = tk.Entry(kolom, width=22)
                r.pack(side="left")
                self.rekening[nama] = r
                self.inputs.append(r)

        self.total_bayar = self.label_besar(f, 6, "Total Bayar :", "#8c8c8c")
        self.kembali = self.label_besar(f, 7, "Kembali :", "#bdbdbd")

        tombol = ttk.Frame(f)
        tombol.grid(row=8, column=0, columnspan=5, sticky="e", pady=12)
        for teks, aksi in [("Simpan + Cetak", self.simpan_cetak),
                           ("Simpan", self.simpan),
                           ("Batal", self.batal)]:
            ttk.Button(tombol, text=teks, command=aksi, width=18).pack(side="left", padx=4)

        tk.Label(f, text="[Page-Up / Page-Down] : Berpindah    [Enter] : Validasi",
                 bg="#d9d9d9").grid(row=9, column=0, columnspan=5, sticky="w")

        for e in self.inputs:
            e.bind("<KeyRelease>", lambda ev: self.hitung())
        self.bind("<Prior>", lambda ev: self.pindah(-1))
        self.bind("<Next>", lambda ev: self.pindah(1))
        self.bind("<Return>", lambda ev: self.validasi())
        self.hitung()
        self.bayar["Tunai"].focus_set()

    def label_besar(self, f, baris, judul, warna):
        tk.Label(f, text=judul, font=("Segoe UI", 12, "bold")).grid(row=baris, column=0, sticky="e")
        lbl = tk.Label(f, font=("Segoe UI", 24), bg=warna, anchor="e", padx=8)
        lbl.grid(row=baris, column=1, columnspan=4, sticky="we", pady=3)
        return lbl

    def data(self):
        total = ke_angka(self.total.get())
        bayar = {n: ke_angka(e.get()) for n, e in self.bayar.items()}
        jumlah = sum(bayar.values())
        return total, bayar, jumlah, round(jumlah - total, 2)

    def hitung(self):
        try:
            _, _, jumlah, sisa = self.data()
            self.total_bayar.config(text=rupiah(jumlah))
            self.kembali.config(text=rupiah(sisa))
        except ValueError:
            self.total_bayar.config(text="-")
            self.kembali.config(text="-")

    def pindah(self, arah):
        aktif = self.focus_get()
        i = self.inputs.index(aktif) if aktif in self.inputs else 0
        self.inputs[(i + arah) % len(self.inputs)].focus_set()

    def validasi(self):
        try:
            _, _, _, sisa = self.data()
        except ValueError:
            messagebox.showerror("Salah input", "Isi dengan angka, contoh: 20.000,00")
            return False
        if sisa < 0:
            messagebox.showwarning("Kurang bayar", f"Uang kurang Rp {rupiah(-sisa)}")
            return False
        self.hitung()
        return True

    def struk(self):
        total, bayar, jumlah, sisa = self.data()
        garis = "-" * 32

        def baris(kiri, nilai):
            return f"{kiri:<14}{rupiah(nilai):>18}"

        isi = ["STRUK PEMBAYARAN".center(32),
               datetime.now().strftime("%d-%m-%Y %H:%M:%S").center(32),
               garis, baris("Total", total), garis]
        for nama, nilai in bayar.items():
            if nilai:
                isi.append(baris(nama, nilai))
                if nama in self.bank and self.bank[nama].get():
                    isi.append(f"  Bank: {self.bank[nama].get()}")
                if nama in self.rekening and self.rekening[nama].get().strip():
                    isi.append(f"  Rek : {self.rekening[nama].get().strip()}")
        isi += [garis, baris("Total Bayar", jumlah), baris("Kembali", sisa),
                garis, "Terima Kasih".center(32), ""]
        return "\n".join(isi)

    def tulis_file(self, teks):
        folder = os.path.join(os.path.expanduser("~"), "struk")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, datetime.now().strftime("struk_%Y%m%d_%H%M%S_%f.txt"))
        with open(path, "w", encoding="utf-8") as file:
            file.write(teks)
        return path

    def simpan(self):
        if not self.validasi():
            return
        try:
            path = self.tulis_file(self.struk())
        except OSError as err:
            messagebox.showerror("Gagal menyimpan", str(err))
            return
        messagebox.showinfo("Tersimpan", f"Struk disimpan di:\n{path}")

    def simpan_cetak(self):
        if not self.validasi():
            return
        try:
            path = self.tulis_file(self.struk())
            if os.name == "nt":
                os.startfile(path, "print")          # Windows: printer default
            else:
                subprocess.run(["lpr", path], check=True)  # Linux / macOS
        except (OSError, subprocess.CalledProcessError) as err:
            messagebox.showerror("Gagal mencetak", f"Periksa printer Anda.\n{err}")
            return
        messagebox.showinfo("Cetak", "Struk dikirim ke printer.")

    def batal(self):
        for nama, e in self.bayar.items():
            e.delete(0, "end")
            e.insert(0, "0,00")
        for c in self.bank.values():
            c.set("")
        for r in self.rekening.values():
            r.delete(0, "end")
        self.hitung()


if __name__ == "__main__":
    Pembayaran().mainloop()
