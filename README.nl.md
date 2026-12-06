# Medicom OVD Converter
[🇬🇧 English version](README.md)

Zet de losse `.txt`-bestanden uit de bijlage-zip van een Medicom OVD-export om in één leesbare en **doorzoekbare PDF** (`specialistenbrieven.pdf`), terwijl alle overige bijlagen (PDF, TIFF, JPEG, HTML, …) intact blijven voor inspectie en export.

---

## Wat is een Medicom OVD-bestand?

Een **OVD-bestand (Overdracht Dossier)** is het propriëtaire exportformaat waarmee het huisartsinformatiesysteem (HIS) **Medicom** het medisch dossier van een patiënt digitaal overdraagt.

### Doel
Het bestand is bedoeld voor de volledige en veilige overdracht van medische gegevens wanneer een patiënt overstapt naar een andere huisartsenpraktijk (die ook Medicom gebruikt), of voor het maken van een volledige back-up van het dossier.

### Inhoud
Een compleet OVD-overdrachtspakket bestaat uit een `.zip`-archief met:
* **Gegevensbestand (`.ovd` / `.edi`):** alle gestructureerde kernmedische gegevens, waaronder episoden, journaalposten, medicatiehistorie, allergieën en diagnostische metingen.
* **Leesbare kopie (`.pdf`):** een voor mensen leesbare versie van het volledige medisch dossier ter referentie.
* **Bijlagen (`.zip`):** alle gekoppelde externe documenten uit het dossier, zoals specialistenbrieven, labuitslagen en scans.

### Belangrijke beperking
> **Let op:** een propriëtair Medicom OVD-bestand is **niet geschikt** voor overdracht naar een ander systeem dan Medicom. Voor overdracht naar een ander huisartsinformatiesysteem (HIS) of softwarepakket moet in plaats daarvan de Nederlandse nationale **MEDOVD-standaard** (Edifact) worden gebruikt.

---

## Wat doet deze tool?

De bijlage-zip van een OVD-export bevat vaak een mix van bestanden: tekstdocumenten (specialistenbrieven), scans, afbeeldingen en HTML-pagina's. Die een voor een lezen is traag en foutgevoelig. Deze tool stroomlijnt die werkflow:

1. **Pakt de bijlage-zip uit** (alles plat; dubbele bestandsnamen krijgen het achtersuffix `_1`, `_2`).
2. **Voegt alle `.txt`-bestanden samen** tot één doorzoekbare PDF met de naam `specialistenbrieven.pdf`, waarbij de bestandsnaam (zonder extensie) als kop boven de inhoud staat. Bestanden worden in natuurlijke volgorde gesorteerd (`doc2` vóór `doc10`).
3. Alle **overige bestanden blijven ongewijzigd**, zodat ze apart bekeken kunnen worden.
4. Biedt een **grafische interface**:
   * **Links:** lijst met uitgepakte bestanden (vinkjes, bestandsgrootte, type, hernoemen met **F2**, horizontale scrollbalk; de `.txt`-bestanden zijn verborgen omdat ze in de samengevoegde PDF zitten).
   * **Rechts:** voorbeeldvenster — pagina 1 van PDF's (asynchroon gerenderd, zodat het programma reageerbaar blijft ook bij grote scan-PDF's), afbeeldingen via Pillow, HTML als leesbare tekst, tekstbestanden als platte tekst.
5. **Exporteren:** kopieer geselecteerde (aangevinkte) bestanden *plus* `specialistenbrieven.pdf` naar een map naar keuze. De PDF wordt altijd als los bestand opgeslagen — nooit in een archief.

### Privacy ingebouwd

Omdat deze tool **patiëntgevoelige informatie** verwerkt, is privacy een kernfunctie, geen bijzaak:

* Bij het afsluiten worden alle tijdelijke bestanden, de uitgepakte werkkopie, de voorbeeldcache en de gegenereerde PDF **veilig gewist** (eerst overschreven met cryptografisch willekeurige bytes, daarna verwijderd).
* Optioneel vinkje (**standaard aan**): ook de *bronzip* wordt bij het afsluiten veilig gewist, na een expliciete bevestigingsdialoog.
* Bij elke PDF-build en export verschijnt de herinnering:
  > ⚠ Bestanden kunnen worden geüpload naar het dossier van de betreffende cliënt.
  > Bestanden worden van deze computer verwijderd wanneer u dit programma sluit.
* Let op: bestanden die **naar uw eigen exportmap zijn gekopieerd** worden bewust *niet* door de tool gewist — u hebt ze nodig voor het uploaden naar het cliëntdossier. Ruim die map na het uploaden zelf op.

> **Belangrijk:** de tekencodering wordt automatisch gedetecteerd (eerst UTF-8, daarna Windows-1252). De PDF-uitvoer is echt doorzoekbaar/selecteerbaar — geen scans.

---

## Installatie

### Linux (Debian / Ubuntu)
Gebruik de standalone binary (van de release-pagina) of draai de code via Python:

```bash
sudo apt install python3-tk python3-reportlab python3-pil poppler-utils
python3 specialistenbrieven.py
```

### Windows
Gebruik de standalone binary (`.exe` van de release-pagina) of draai de code via Python:

1. Installeer Python via [python.org](https://www.python.org/downloads/) (vink *"Add Python to PATH"* aan).
2. Installeer de afhankelijkheden:
   ```
   pip install reportlab pillow pymupdf
   ```
3. Start het programma:
   ```
   python specialistenbrieven.py
   ```

Onder Windows vervangt PyMuPDF `pdftoppm`/`poppler-utils` voor het renderen van PDF-voorbeelden (in de docstring van het script staat hoe die kleine vervanging werkt). Alternatief: installeer [Poppler voor Windows](https://github.com/oschwartz10612/poppler-windows) en zet de `bin`-map in `PATH`.

### macOS

Werkt vergelijkbaar met Linux; installeer Python 3 met Tk-ondersteuning en `pip install reportlab pillow`, plus Poppler (bijv. `brew install poppler`).

---

## Gebruik

1. **Zip openen** — kies de bijlage-zip van Medicom. De tool pakt hem uit en bouwt meteen `specialistenbrieven.pdf` (opgeslagen naast de bronzip, of in *Documenten*).
2. Bestanden bekijken: klik op een bestand voor een voorbeeld, druk op **F2** (of de knop *Hernoemen*) om te hernoemen. Hernoemt u een `.txt`-bestand, dan wordt de bijbehorende kop in de PDF bijgewerkt na herbouw.
3. Vink de bestanden aan die u wilt overdragen (☑).
4. **Selectie opslaan in map…** — kies een doelmap; de aangevinkte bestanden *en* `specialistenbrieven.pdf` worden daarheen gekopieerd voor upload naar het cliëntdossier.
5. **Sluit het programma** — alles wat tijdelijk of gegenereerd is, wordt veilig gewist. Staat "Bronzip veilig wissen" aan, bevestig dan eerst de slotwaarschuwing.

### Sneltoetsen

| Toets | Actie |
|-------|-------|
| **F2** | Geselecteerd bestand hernoemen |

---

## Technische notities

* Geschreven in **Python 3** met **Tkinter** (GUI uit de standaardbibliotheek).
* PDF-generatie: **ReportLab** (op tekst gebaseerd, doorzoekbaar).
* PDF-voorbeeld: **poppler-utils** (`pdftoppm`/`pdfinfo`) op Linux/macOS; **PyMuPDF** op Windows.
* Afbeeldingsvoorbeelden: **Pillow** (JPEG, TIFF, BMP, WEBP).
* Grote scan-PDF's worden netjes afgehandeld: het renderen gebeurt op de achtergrond met een lage DPI, en een generatieteller negeert verouderde resultaten als u tijdens het renderen een ander bestand kiest.
* Veilig wissen: bestanden worden in delen overschreven met `secrets.token_bytes`, geflushed en gesynchroniseerd voordat ze worden verwijderd. Voor strikte forensische garanties: combineer met schijfversleuteling (LUKS / BitLocker) — software-wissen alleen kan dat niet bieden.

## Disclaimer

Deze tool converteert documenten lokaal op uw eigen computer; er worden geen gegevens via het internet verstuurd. Niet gelieerd aan of goedgekeurd door Medicom. Volg altijd het privacybeleid en de AVG-richtlijnen van uw organisatie bij het verwerken van patiëntgegevens.
