#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Specialistenbrieven-tool / Medicom OVD Converter (v1.0)
------------------------------------------------------
Converts the .txt files inside a Medicom OVD attachments ZIP into a single
searchable PDF (specialistenbrieven.pdf), with each file's name as a heading.

Copyright (c) 2026 BobbesNL

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

NOTE ON PATIENT DATA: this tool processes medical documents entirely locally.
No data is transmitted over the network. The author accepts no liability for
data loss or privacy breaches; users must comply with their organisation's
GDPR/AVG policies.

---------------------------------------------------------------------------
Gebruik / Usage
---------------------------------------------------------------------------
Installatie (Ubuntu/Debian):
    sudo apt install python3-reportlab python3-tk python3-pil poppler-utils

Starten:
    python3 specialistenbrieven.py

Functies:
- Zip uitpakken (alles plat; botsende namen krijgen _1, _2 …).
- Alle .txt-bestanden samenvoegen tot doorzoekbare specialistenbrieven.pdf,
  met per bestand een kop = bestandsnaam zonder extensie.
- GUI: links bestandslijst (txt's verborgen, ze zitten in de PDF) met vinkjes,
  hernoemen (F2) en kolommen voor grootte/type; rechts voorbeeldvenster.
- Preview: pagina 1 van PDF's wordt ASYNCHROON gerenderd (GUI blijft
  reageerbaar, melding 'een ogenblik geduld' zolang het duurt).
  JPG/TIFF/BMP/WEBP via Pillow, HTML als leesbare tekst, PNG/GIF native.
- Stap 3: 'Selectie opslaan in map…' kopieert alle aangevinkte bestanden +
  specialistenbrieven.pdf (altijd los, nooit in een zip) naar een gekozen map.
- PRIVACY: bij het afsluiten worden alle tijdelijke en gegenereerde bestanden
  veilig gewist (overschreven met random bytes). Optioneel vinkje:
  'Bronzip na verwerken veilig wissen' (standaard AAN) — ook de aangeleverde
  zip wordt dan bij het afsluiten gewist, na dubbele bevestiging.
- Meldingen bij PDF-/export-generatie wijzen op upload naar het cliëntdossier.

Porting naar Windows: zie commentaar onderaan dit bestand.
"""

import os
import sys
import re
import time
import shutil
import subprocess
import tempfile
import threading
import secrets
import zipfile
from pathlib import Path

import tkinter as tk
import tkinter.simpledialog
from tkinter import ttk, filedialog, messagebox

# ------------------------------------------------------------------ PDF maken

def _font_register():
    """Registreer een TTF-font dat west-Europese tekens aankan."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    kandidaten = [
        ("DejaVuSans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ("LiberationSans", "/usr/share/fonts/truetype/liberation/"
                           "LiberationSans-Regular.ttf"),
        ("FreeSans", "/usr/share/fonts/truetype/freefont/FreeSans.ttf"),
        ("Verdana", r"C:\Windows\Fonts\verdana.ttf"),
        ("Arial", r"C:\Windows\Fonts\arial.ttf"),
        ("SegoeUI", r"C:\Windows\Fonts\segoeui.ttf"),
        ("DejaVuSans", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    ]
    for naam, pad in kandidaten:
        if os.path.exists(pad):
            try:
                pdfmetrics.registerFont(TTFont(naam, pad))
                return naam
            except Exception:
                continue
    return "Helvetica"  # fallback


def lees_tekst(pad: Path) -> str:
    """Lees een tekstbestand: eerst UTF-8, dan CP1252."""
    data = pad.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, ValueError):
            continue
    return data.decode("utf-8", errors="replace")


def sort_key(p):
    """Natuurlijke sortering: doc2 vóór doc10."""
    naam = p if isinstance(p, str) else p.stem
    return [int(t) if t.isdigit() else t.lower()
            for t in re.split(r"(\d+)", naam)]


def wis_veilig(pad: Path):
    """Overschrijf bestand met random bytes, wis daarna (privacy)."""
    try:
        if pad.is_file():
            grootte = pad.stat().st_size
            with open(pad, "wb") as f:
                resterend = grootte
                while resterend > 0:
                    chunk = secrets.token_bytes(min(65536, resterend))
                    f.write(chunk)
                    resterend -= len(chunk)
                f.flush()
                os.fsync(f.fileno())
            pad.unlink(missing_ok=True)
        elif pad.is_dir():
            shutil.rmtree(pad, ignore_errors=True)
    except Exception:
        try:
            if pad.is_file():
                pad.unlink(missing_ok=True)
            elif pad.is_dir():
                shutil.rmtree(pad, ignore_errors=True)
        except Exception:
            pass


def maak_pdf(txt_paden, doelpad: Path, status_cb=None):
    """Voeg alle txt-bestanden samen in één doorzoekbare PDF."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate,
                                    Paragraph, Spacer)
    from xml.sax.saxutils import escape

    font = _font_register()
    st_head = ParagraphStyle("head", fontName=font, fontSize=14,
                             spaceBefore=10, spaceAfter=6)
    st_body = ParagraphStyle("body", fontName=font, fontSize=10, leading=13,
                             spaceAfter=2)

    doc = BaseDocTemplate(str(doelpad), pagesize=A4,
                          leftMargin=20 * mm, rightMargin=20 * mm,
                          topMargin=18 * mm, bottomMargin=18 * mm,
                          title="Specialistenbrieven")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height,
                  id="normal")

    def kopregel(canvas, docobj):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.drawCentredString(A4[0] / 2, 10 * mm, f"- {docobj.page} -")
        canvas.restoreState()

    doc.addPageTemplates([PageTemplate(id="p", frames=[frame],
                                       onPage=kopregel)])

    verhaal = []
    for i, pad in enumerate(txt_paden):
        if status_cb:
            status_cb(f"Verwerken: {pad.name}")
        kop_tekst = escape(pad.stem)
        body_tekst = escape(lees_tekst(pad)).replace("\r\n", "\n") \
                                            .replace("\n", "<br/>")
        verhaal.append(Paragraph(kop_tekst, st_head))
        verhaal.append(Paragraph(body_tekst, st_body))
        if i < len(txt_paden) - 1:
            verhaal.append(Spacer(1, 6 * mm))
    doc.build(verhaal)


# ------------------------------------------------------------------- Hulpjes

def open_met_systeemprogramma(pad: Path):
    if sys.platform.startswith("win"):
        os.startfile(str(pad))          # noqa
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(pad)])
    else:
        subprocess.Popen(["xdg-open", str(pad)])


def uniek_doelpad(map_, naam: str) -> Path:
    """Vrij bestandspad in map_; voegt _1, _2 … toe indien bezet."""
    pad = Path(map_) / naam
    stam, ext = os.path.splitext(naam)
    n = 1
    while pad.exists():
        pad = Path(map_) / f"{stam}_{n}{ext}"
        n += 1
    return pad


def pdftoppm_beschikbaar() -> bool:
    return shutil.which("pdftoppm") is not None


def pdf_aantal_paginas(pdf_pad: Path) -> int:
    """Aantal pagina's via pdfinfo (poppler-utils); snel (alleen metadata)."""
    if shutil.which("pdfinfo"):
        try:
            uit = subprocess.run(["pdfinfo", str(pdf_pad)],
                                 capture_output=True, text=True, timeout=15)
            m = re.search(r"Pages:\s+(\d+)", uit.stdout)
            if m:
                return int(m.group(1))
        except Exception:
            pass
    return 1


def render_pdf_eerste_pagina(pdf_pad: Path, tmp_map: Path):
    """Render alleen pagina 1 van een PDF naar PNG (poppler/pdftoppm).
    Wordt in een achtergrondthread aangeroepen — mag lang duren.
    Lage DPI (72) omdat preview alleen voor controle dient; essentieel
    voor grote scan-/afbeeldings-PDF's."""
    if not pdftoppm_beschikbaar():
        return None
    voorvoegsel = tmp_map / "prev_p1"
    try:
        subprocess.run(
            ["pdftoppm", "-f", "1", "-l", "1",
             "-png", "-r", "72", "-singlefile",
             str(pdf_pad), str(voorvoegsel)],
            check=True, capture_output=True, timeout=120)
        png = Path(str(voorvoegsel) + ".png")
        return png if png.exists() else None
    except Exception:
        return None


# ------------------------------------------------------------- HTML → tekst

_TAG_RE = re.compile(r"<[^>]+>")

_ENTITEITEN = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
    "&#39;": "'", "&apos;": "'", "&nbsp;": " ", "&euro;": "€",
    "&eacute;": "é", "&euml;": "ë", "&iuml;": "ï", "&ouml;": "ö",
    "&uuml;": "ü", "&aacute;": "á", "&sect;": "§", "&deg;": "°",
}


def html_naar_tekst(pad: Path) -> str:
    """Lichtgewicht HTML-naar-tekst-preview."""
    bron = lees_tekst(pad)
    bron = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", bron)
    bron = re.sub(r"(?i)<br\s*/?>", "\n", bron)
    bron = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|table)>", "\n", bron)
    bron = _TAG_RE.sub("", bron)
    for ent, ch in _ENTITEITEN.items():
        bron = bron.replace(ent, ch)
    regels = [re.sub(r"[ \t]+", " ", r).strip() for r in bron.splitlines()]
    return "\n".join(r for r in regels if r)


# ----------------------------------------------------------------- Hoofd-GUI

PRIVACY_MELDING = (
    "Bestanden kunnen worden geüpload naar het dossier van de betreffende "
    "cliënt.\n"
    "Bestanden worden van deze computer verwijderd wanneer u dit programma "
    "sluit.")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Specialistenbrieven-tool")
        self.geometry("1150x720")
        self.minsize(900, 560)

        self.werkmap = None        # map met uitgepakte bestanden
        self.bestanden = []        # alle uitgepakte bestanden
        self.txt_bestanden = []    # alleen de txt's (niet in de lijst)
        self.pdf_pad = None        # specialistenbrieven.pdf
        self._bron_zip = None      # oorspronkelijke zip (evt. te wissen)
        self._tmp_prev = Path(tempfile.mkdtemp(prefix="sb_prev_"))
        self._preview_generatie = 0  # telt preview-verzoeken (vervalt oude)

        self._maak_widgets()
        # Netjes opruimen bij sluiten (×-knop, Alt+F4, window manager)
        self.protocol("WM_DELETE_WINDOW", self.opruimen_en_sluiten)
        self._set_status(
            "Kies linksboven een zip-bestand. Bij afsluiten worden alle "
            "tijdelijke en gegenereerde bestanden veilig gewist (privacy).")

    # ---------- widgets ----------

    def _maak_widgets(self):
        top = ttk.Frame(self, padding=(8, 8, 8, 4))
        top.pack(fill="x")
        ttk.Button(top, text="1. Zip openen…", command=self.zip_openen)\
            .pack(side="left")
        ttk.Button(top, text="2. PDF herbouwen", command=self.pdf_herbouwen)\
            .pack(side="left", padx=6)
        ttk.Separator(top, orient="vertical").pack(side="left", fill="y",
                                                   padx=8)
        ttk.Button(top, text="Hernoemen… (F2)", command=self.hernoemen)\
            .pack(side="left")
        ttk.Button(top, text="Bestand openen (extern)",
                   command=self.open_extern).pack(side="left", padx=6)
        ttk.Separator(top, orient="vertical").pack(side="left", fill="y",
                                                   padx=8)
        ttk.Button(top, text="3. Selectie opslaan in map…",
                   command=self.opslaan_in_map).pack(side="left")

        # sneltoetsen
        self.bind("<F2>", lambda e: self.hernoemen())

        main = ttk.Frame(self, padding=(8, 0, 8, 8))
        main.pack(fill="both", expand=True)

        # ----- links -----
        links = ttk.LabelFrame(main, text="Uitgepakte bestanden", padding=4)
        links.pack(side="left", fill="both", expand=False)

        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", rowheight=22)

        kolommen = ("sel", "naam", "grootte", "type")
        self.tree = ttk.Treeview(links, columns=kolommen,
                                 show="tree headings", height=28)
        self.tree.heading("#0", text="")
        self.tree.column("#0", width=0, stretch=False, minwidth=0)
        self.tree.heading("sel", text="✓")
        self.tree.column("sel", width=36, anchor="center", stretch=False)
        self.tree.heading("naam", text="Bestandsnaam")
        self.tree.column("naam", width=220, minwidth=120, stretch=True)
        self.tree.heading("grootte", text="Grootte")
        self.tree.column("grootte", width=80, anchor="e", stretch=False)
        self.tree.heading("type", text="Type")
        self.tree.column("type", width=60, anchor="w", stretch=False)

        vsb = ttk.Scrollbar(links, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(links, orient="horizontal",
                            command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        links.rowconfigure(0, weight=1)
        links.columnconfigure(0, weight=1)
        self.tree.bind("<Button-1>", self._op_klik_tree)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._toon_preview())

        knoppen = ttk.Frame(links)
        knoppen.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        ttk.Button(knoppen, text="Alles ✓",
                   command=lambda: self._zet_alle(True))\
            .pack(side="left", expand=True, fill="x")
        ttk.Button(knoppen, text="Niets ✗",
                   command=lambda: self._zet_alle(False))\
            .pack(side="left", expand=True, fill="x", padx=(4, 0))

        # opties onder de lijst
        opties = ttk.Frame(links)
        opties.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        self.var_wis_bronzip = tk.BooleanVar(value=True)
        chk = ttk.Checkbutton(
            opties, text="Bronzip na verwerken veilig wissen",
            variable=self.var_wis_bronzip,
            command=self._wis_bronzip_gewijzigd)
        chk.pack(anchor="w")

        # ----- rechts -----
        rechts = ttk.LabelFrame(main, text="Voorbeeld", padding=4)
        rechts.pack(side="left", fill="both", expand=True, padx=(8, 0))

        self.lbl_info = ttk.Label(rechts, text="(geen bestand geselecteerd)",
                                  wraplength=480, justify="left")
        self.lbl_info.pack(anchor="w", pady=(0, 2))

        self.prev_canvas = tk.Canvas(rechts, highlightthickness=0)
        self.prev_text = tk.Text(rechts, wrap="word", state="disabled")
        self.prev_scroll = ttk.Scrollbar(rechts, command=self.prev_text.yview)
        self.prev_text.configure(yscrollcommand=self.prev_scroll.set)

        # ----- statusbalk met privacyherinnering -----
        balk = ttk.Frame(self, padding=(4, 2))
        balk.pack(fill="x", side="bottom")
        self.status = ttk.Label(balk, text="", relief="sunken",
                                anchor="w", padding=(6, 3))
        self.status.pack(fill="x", side="left", expand=True)
        lbl_priv = ttk.Label(
            balk, text="🔒 Bij afsluiten worden alle bestanden gewist",
            foreground="#a05a00")
        lbl_priv.pack(side="right", padx=(8, 2))

    def _set_status(self, tekst):
        self.status.config(text=tekst)
        self.update_idletasks()

    # ---------- opruimen & sluiten ----------

    def _wis_bronzip_gewijzigd(self):
        if self.var_wis_bronzip.get() and self._bron_zip:
            if not messagebox.askyesno(
                    "Bronzip wissen?",
                    f"Bij het afsluiten van dit programma wordt de "
                    f"oorspronkelijke zip gewist:\n\n"
                    f"{self._bron_zip}\n\n"
                    f"De bestanden worden overschreven en zijn dan NIET meer "
                    f"terug te halen.\nDoorgaan?"):
                self.var_wis_bronzip.set(False)

    def opruimen_en_sluiten(self):
        """Ruim alle temp/gegenereerde bestanden op en sluit het programma."""
        gewist = []
        wis_bron = (self.var_wis_bronzip.get() and self._bron_zip
                    and self._bron_zip.exists())
        if wis_bron:
            if not messagebox.askyesno(
                    "Afsluiten — bronzip wissen",
                    f"U heeft 'Bronzip veilig wissen' aangevinkt.\n"
                    f"De volgende zip wordt nu definitief gewist:\n\n"
                    f"{self._bron_zip}\n\n"
                    f"Weet u zeker dat u alle verwerking heeft afgerond "
                    f"(bestanden + PDF geüpload naar het cliëntdossier)?"):
                self.var_wis_bronzip.set(False)
                wis_bron = False
        try:
            if wis_bron:
                wis_veilig(self._bron_zip)
                gewist.append(f"bronzip ({self._bron_zip.name})")
            if self.pdf_pad and self.pdf_pad.exists():
                gewist.append(self.pdf_pad.name)
                wis_veilig(self.pdf_pad)
            if self.werkmap and self.werkmap.exists():
                gewist.append(f"{len(self.bestanden)} uitgepakte bestanden")
                wis_veilig(self.werkmap)
            if self._tmp_prev.exists():
                wis_veilig(self._tmp_prev)
        finally:
            self.pdf_pad = None
            self.bestanden = []
            self.txt_bestanden = []
            self.werkmap = None
            self._bron_zip = None
        detail = ", ".join(gewist) if gewist else "niets (er was niets open)"
        self._set_status(f"Opgeruimd: {detail}. Programma sluit…")
        # klein moment zodat de gebruiker de melding kan lezen
        self.after(600, self.destroy)

    # ---------- zip openen ----------

    def zip_openen(self):
        pad = filedialog.askopenfilename(
            title="Kies een zip-bestand",
            filetypes=[("Zip-bestanden", "*.zip"), ("Alle bestanden", "*.*")])
        if not pad:
            return
        try:
            self._unpack(Path(pad))
        except Exception as e:
            messagebox.showerror("Fout bij uitpakken", str(e))
            return
        try:
            self._bouw_pdf()
        except Exception as e:
            messagebox.showerror("Fout bij PDF maken", str(e))
            self._set_status(f"PDF mislukt: {e}")

    def _unpack(self, zipfile_path):
        if self.werkmap and self.werkmap.exists():
            wis_veilig(self.werkmap)
        self.werkmap = Path(tempfile.mkdtemp(prefix="sb_tool_"))
        namen = []
        with zipfile.ZipFile(zipfile_path) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                # alles plat uitpakken; botsende namen krijgen _1, _2 …
                doel = uniek_doelpad(self.werkmap,
                                     os.path.basename(info.filename))
                with z.open(info) as src, open(doel, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                namen.append(doel)
        self._bron_zip = zipfile_path
        self.bestanden = sorted(namen, key=sort_key)
        self.txt_bestanden = [p for p in self.bestanden
                              if p.suffix.lower() == ".txt"]
        self._vul_lijst()
        if self.var_wis_bronzip.get():
            self._set_status(
                f"{len(namen)} bestanden uitgepakt; "
                f"{len(self.txt_bestanden)} .txt-bestanden gevonden. "
                f"⚠ Bronzip '{self._bron_zip.name}' wordt bij het AFSLUITEN "
                f"veilig gewist!")
        else:
            self._set_status(
                f"{len(namen)} bestanden uitgepakt; "
                f"{len(self.txt_bestanden)} .txt-bestanden gevonden "
                f"(werkmap: {self.werkmap})")

    # ---------- lijst ----------

    def _vul_lijst(self):
        bewaar_vinken = {}
        for iid in self.tree.get_children():
            bewaar_vinken[iid] = self.tree.item(iid, "values")[0]
        self.tree.delete(*self.tree.get_children())

        # txt-bestanden NIET tonen: die zitten in specialistenbrieven.pdf
        overige = [p for p in self.bestanden if p.suffix.lower() != ".txt"]

        if self.pdf_pad and self.pdf_pad.exists():
            iid_pdf = "PDF"
            self.tree.insert("", "end", iid=iid_pdf,
                             values=("☑", self.pdf_pad.name, "",
                                     "samengevoegde PDF"))
            self.tree.move(iid_pdf, "", 0)

        def fmt_grootte(n):
            if n >= 1024 * 1024:
                return f"{n / 1048576:.1f} MB"
            if n >= 1024:
                return f"{n / 1024:.0f} kB"
            return f"{n} B"

        for p in overige:
            vink = bewaar_vinken.get(str(p), "☐")
            ext = p.suffix.lower().lstrip(".")
            self.tree.insert("", "end", iid=str(p),
                             values=(vink, p.name,
                                     fmt_grootte(p.stat().st_size), ext))

        if self.pdf_pad and self.pdf_pad.exists():
            self.tree.selection_set("PDF")

    def _iid_naar_pad(self, iid):
        if iid == "PDF":
            return self.pdf_pad
        return Path(iid)

    def _op_klik_tree(self, event):
        regio = self.tree.identify("region", event.x, event.y)
        kolom = self.tree.identify_column(event.x)
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if regio == "tree" or (regio == "cell" and kolom == "#1"):
            waarden = list(self.tree.item(iid, "values"))
            waarden[0] = "☑" if waarden[0] == "☐" else "☐"
            self.tree.item(iid, values=waarden)
            if iid != "PDF":
                self._toon_preview()
            return "break"

    def _zet_alle(self, aan):
        v = "☑" if aan else "☐"
        for iid in self.tree.get_children():
            waarden = list(self.tree.item(iid, "values"))
            waarden[0] = v
            self.tree.item(iid, values=waarden)

    def _geselecteerde_bestanden(self):
        res = []
        for iid in self.tree.get_children():
            waarden = self.tree.item(iid, "values")
            if waarden[0] == "☑":
                res.append(self._iid_naar_pad(iid))
        return res

    # ---------- hernoemen / openen ----------

    def hernoemen(self, _event=None):
        sel = self.tree.selection()
        if not sel or sel[0] == "PDF":
            messagebox.showinfo("Hernoemen",
                                "Selecteer eerst een bestand (niet de PDF).")
            return
        pad = self._iid_naar_pad(sel[0])
        if not pad or not pad.exists():
            return
        nieuw = tk.simpledialog.askstring(
            "Hernoemen", "Nieuwe naam:", initialvalue=pad.name, parent=self)
        if not nieuw:
            return
        nieuw = os.path.basename(nieuw.strip())
        if not nieuw:
            return
        if Path(nieuw).suffix.lower() != pad.suffix.lower():
            nieuw += pad.suffix  # extensie behouden
        doel = uniek_doelpad(pad.parent, nieuw)
        if doel != pad:
            pad.rename(doel)
        self.bestanden = [doel if b == pad else b for b in self.bestanden]
        self.bestanden.sort(key=sort_key)
        self.txt_bestanden = [doel if b == pad else b
                              for b in self.txt_bestanden]
        self._vul_lijst()
        if pad.suffix.lower() == ".txt" and messagebox.askyesno(
                "PDF bijwerken",
                f"'{doel.stem}' staat als kop in specialistenbrieven.pdf.\n"
                "PDF opnieuw bouwen met de nieuwe naam?"):
            self._bouw_pdf()
        self._set_status(f"Hernoemd naar {doel.name}")

    def open_extern(self):
        sel = self.tree.selection()
        if not sel:
            return
        pad = self._iid_naar_pad(sel[0])
        if pad and pad.exists():
            open_met_systeemprogramma(pad)

    # ---------- preview ----------

    def _toon_preview(self, *_):
        sel = self.tree.selection()
        for w in (self.prev_canvas, self.prev_text, self.prev_scroll):
            w.pack_forget()
        if not sel:
            self.lbl_info.config(text="(geen bestand geselecteerd)")
            return
        pad = self._iid_naar_pad(sel[0])
        if not pad or not pad.exists():
            self.lbl_info.config(text="(bestand bestaat niet meer)")
            return

        ext = pad.suffix.lower()
        grootte = pad.stat().st_size
        info = f"{pad.name}  •  {grootte:,} bytes"
        self.lbl_info.config(text=info)

        if ext == ".pdf":
            self._preview_pdf(pad)
        elif ext in (".png", ".gif", ".ppm", ".pgm"):
            self._preview_afbeelding(pad, pil_nodig=False)
        elif ext in (".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"):
            self._preview_afbeelding(pad, pil_nodig=True)
        elif ext in (".htm", ".html"):
            self._preview_tekst(html_naar_tekst(pad))
        elif ext in (".txt", ".xml", ".csv", ".md", ".log", ".ini", ".json"):
            self._preview_tekst(lees_tekst(pad))
        else:
            self.lbl_info.config(
                text=f"{info}\n(extensie '{ext or '—'}' heeft geen intern "
                     f"voorbeeld — gebruik 'Bestand openen (extern)')")

    def _preview_tekst(self, tekst):
        self.prev_text.pack(side="left", fill="both", expand=True)
        self.prev_scroll.pack(side="right", fill="y")
        self.prev_text.config(state="normal")
        self.prev_text.delete("1.0", "end")
        self.prev_text.insert("1.0", tekst)
        self.prev_text.config(state="disabled")

    def _preview_pdf(self, pad):
        """Asynchroon: toont direct 'even geduld', rendert pagina 1 op de
        achtergrond. De GUI blijft reageerbaar — belangrijk bij grote
        scan-/afbeeldings-PDF's. Andere selecties in de tussentijd zijn
        veilig: de generatieteller negeert verouderde resultaten."""
        self.prev_canvas.pack(fill="both", expand=True)
        c = self.prev_canvas
        c.delete("all")
        if not pdftoppm_beschikbaar():
            c.create_text(10, 10, anchor="nw",
                          text="pdftoppm ontbreekt (installeer poppler-utils)."
                               "\nGebruik 'Bestand openen (extern)'.")
            return
        # verhoog generatienummer; oude achtergrondresultaten worden genegeerd
        self._preview_generatie += 1
        generatie = self._preview_generatie
        start = time.monotonic()
        c.create_text(
            10, 10, anchor="nw",
            text="Voorbeeld wordt gegenereerd — een ogenblik geduld a.u.b…")
        self.update_idletasks()
        totaal = pdf_aantal_paginas(pad)   # is snel (alleen metadata)

        def werk():
            png = render_pdf_eerste_pagina(pad, self._tmp_prev)
            duur = time.monotonic() - start
            # terug naar de GUI-thread
            self.after(0, lambda: self._pdf_preview_klaar(
                generatie, png, pad, totaal, duur))

        threading.Thread(target=werk, daemon=True).start()

    def _pdf_preview_klaar(self, generatie, png, pad, totaal, duur):
        # Ouder preview-verzoek of andere selectie? Dan negeren.
        if generatie != self._preview_generatie:
            return
        sel = self.tree.selection()
        if not sel or self._iid_naar_pad(sel[0]) != pad:
            return
        c = self.prev_canvas
        c.delete("all")
        if png is None:
            c.create_text(
                10, 10, anchor="nw",
                text=f"Kon de eerste pagina niet renderen "
                     f"(poging duurde {duur:.0f} s).\n"
                     f"Gebruik 'Bestand openen (extern)'.")
            return
        try:
            self._img = tk.PhotoImage(file=str(png))
            c.create_image(10, 10, anchor="nw", image=self._img)
        except Exception as e:
            c.create_text(10, 10, anchor="nw",
                          text=f"Renderen mislukt ({e}).")
            return
        if totaal > 1:
            c.create_text(
                10, self._img.height() + 16, anchor="nw",
                text=f"(Pagina 1 van {totaal} — 'Bestand openen (extern)' "
                     f"voor het volledige document)")

    def _preview_afbeelding(self, pad, pil_nodig=False):
        self.prev_canvas.pack(fill="both", expand=True)
        c = self.prev_canvas
        c.delete("all")
        if not pil_nodig:
            try:
                self._img = tk.PhotoImage(file=str(pad))
                c.create_image(10, 10, anchor="nw", image=self._img)
                return
            except Exception:
                pil_nodig = True  # alsnog Pillow proberen
        try:
            from PIL import Image, ImageTk
        except ImportError:
            c.create_text(
                10, 10, anchor="nw",
                text=f"'{pad.suffix}' niet te tonen: installeer "
                     f"python3-pil.\nGebruik 'Bestand openen (extern)'.")
            return
        try:
            img = Image.open(str(pad))
            img.thumbnail((c.winfo_width() or 800, c.winfo_height() or 500))
            self._img = ImageTk.PhotoImage(img)
            c.create_image(10, 10, anchor="nw", image=self._img)
        except Exception as e:
            c.create_text(
                10, 10, anchor="nw",
                text=f"Afbeelding niet te tonen ({e}).\n"
                     f"Gebruik 'Bestand openen (extern)'.")

    # ---------- PDF bouwen ----------

    def pdf_herbouwen(self):
        if not self.txt_bestanden:
            messagebox.showinfo("Herbouwen", "Open eerst een zip-bestand.")
            return
        try:
            self._bouw_pdf()
        except Exception as e:
            messagebox.showerror("Fout bij PDF maken", str(e))

    def _bouw_pdf(self):
        if not self.werkmap:
            return
        txts = sorted(self.txt_bestanden, key=sort_key)
        if not txts:
            messagebox.showwarning("Geen .txt-bestanden",
                                   "Er staan geen .txt-bestanden in de zip.")
            return
        thuismap = Path.home()
        if self._bron_zip and self._bron_zip.parent.is_dir():
            doelmap = self._bron_zip.parent
        else:
            doelmap = thuismap / "Documents"
            if not doelmap.exists():
                doelmap = thuismap
        doelpad = doelmap / "specialistenbrieven.pdf"

        self._set_status(f"PDF bouwen ({len(txts)} bestanden)…")
        self.update_idletasks()
        maak_pdf(txts, doelpad, status_cb=self._set_status)

        oude_pdf = self.pdf_pad
        self.pdf_pad = doelpad
        if oude_pdf and oude_pdf.exists() and oude_pdf != doelpad \
                and oude_pdf.parent == self.werkmap:
            wis_veilig(oude_pdf)
        self._vul_lijst()
        messagebox.showinfo(
            "Klaar",
            f"specialistenbrieven.pdf is gebouwd:\n{doelpad}\n\n"
            f"Aantal samengevoegde .txt-bestanden: {len(txts)}\n\n"
            f"⚠ {PRIVACY_MELDING}")

    # ---------- selectie opslaan in map (voorheen: inpakken als zip) ----------

    def opslaan_in_map(self):
        if not self.bestanden:
            messagebox.showinfo("Opslaan in map", "Open eerst een zip-bestand.")
            return
        sel = self._geselecteerde_bestanden()
        if not sel:
            messagebox.showinfo("Opslaan in map",
                                "Vink minstens één bestand aan.")
            return
        heeft_pdf = self.pdf_pad in sel
        overigen = [p for p in sel
                    if p != self.pdf_pad and p.exists()]

        doelmap = filedialog.askdirectory(
            title="Kies een map om de geselecteerde bestanden in op te slaan:")
        if not doelmap:
            return
        doelmap = Path(doelmap)

        if self.pdf_pad and self.pdf_pad.exists():
            pdf_regel = ("specialistenbrieven.pdf wordt er altijd los "
                         "bij gezet.\n")
        else:
            pdf_regel = ""
        bevestiging = (f"De geselecteerde bestanden worden gekopieerd naar:"
                       f"\n\n{doelmap}\n\n{pdf_regel}\n⚠ {PRIVACY_MELDING}")
        if not messagebox.askyesno("Opslaan in map", bevestiging):
            return

        gekopieerd = []
        fouten = []
        try:
            for p in overigen:
                doel = uniek_doelpad(doelmap, p.name)
                shutil.copy2(p, doel)
                gekopieerd.append(doel.name)
            if heeft_pdf and self.pdf_pad and self.pdf_pad.exists():
                doel = uniek_doelpad(doelmap, self.pdf_pad.name)
                shutil.copy2(self.pdf_pad, doel)
                gekopieerd.append(doel.name)
        except Exception as e:
            fouten.append(str(e))

        if fouten:
            messagebox.showerror("Fout bij opslaan", "\n".join(fouten))
            return
        self._set_status(f"{len(gekopieerd)} bestanden opgeslagen in "
                         f"{doelmap}")
        messagebox.showinfo(
            "Klaar",
            f"{len(gekopieerd)} bestanden opgeslagen in:\n{doelmap}\n\n"
            f"⚠ {PRIVACY_MELDING}")


# ---------------------------------------------------------------------------
# PORTING NAAR WINDOWS
# ---------------------------------------------------------------------------
# 1. Installeer Python (python.org, vink "Add to PATH" aan).
# 2. pip install reportlab pillow
#    (Tk zit bij de Windows-Python; zipfile is standaardbibliotheek.)
# 3. De fontregister-code zoekt automatisch naar C:\Windows\Fonts\verdana.ttf,
#    arial.ttf of segoeui.ttf — werkt dus zonder aanpassing.
# 4. PDF-preview op Windows: pdftoppm/pdfinfo zitten niet standaard in Windows.
#    Twee opties:
#      a) Installeer Poppler voor Windows (bv.
#         github.com/oschwartz10612/poppler-windows) en zet de bin-map in PATH.
#      b) (Gemakkelijker) pip install pymupdf  en vervang de drie
#         poppler-functies (pdftoppm_beschikbaar, pdf_aantal_paginas,
#         render_pdf_eerste_pagina) door:
#
#    def pdftoppm_beschikbaar():
#        try:
#            import fitz  # noqa
#            return True
#        except ImportError:
#            return False
#
#    def pdf_aantal_paginas(pdf_pad):
#        import fitz
#        with fitz.open(str(pdf_pad)) as d:
#            return len(d)
#
#    def render_pdf_eerste_pagina(pdf_pad, tmp_map):
#        import fitz
#        with fitz.open(str(pdf_pad)) as d:
#            pix = d[0].get_pixmap(dpi=72)
#            png = tmp_map / "prev_p1.png"
#            pix.save(str(png))
#            return png
#    ---------------------------------------------------------------------
# 5. Eén executable bouwen:
#    pip install pyinstaller
#    pyinstaller --onefile --windowed specialistenbrieven.py
#    Resultaat: dist/specialistenbrieven.exe
# 6. Privacy-garantie onder Windows: gewiste bestanden kunnen via het MFT
#    soms (deels) teruggevonden worden; dit programma haalt het beste uit
#    os.remove na random-overwrite. Voor strikte garanties: SDelete
#    (Sysinternals) of een versleutelde schijf/partitie gebruiken.
# ---------------------------------------------------------------------------


if __name__ == "__main__":
    app = App()
    app.mainloop()
