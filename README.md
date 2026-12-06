# Medicom OVD Converter

Converts the individual `.txt` files inside a Medicom OVD attachment ZIP into a single, readable and **searchable PDF** (`specialistenbrieven.pdf`), while keeping all other attachments (PDF, TIFF, JPEG, HTML, …) intact for inspection and export.

---

## What is a Medicom OVD File?

An **OVD file (Overdracht Dossier / Transfer Record)** is the proprietary export format used by the **Medicom** general practitioner information system (HIS) to digitally transfer a patient's medical record.

### Purpose
The file is intended for the complete and secure transfer of medical data when a patient switches to another general practice (that also uses Medicom), or to create a full backup of the patient record.

### Contents
A complete OVD transfer package consists of a `.zip` archive containing:
* **Data file (`.ovd` / `.edi`):** All structured core medical data, including episodes, journal entries, medication history, allergies, and diagnostic measurements.
* **Readable copy (`.pdf`):** A human-readable version of the complete medical record for reference.
* **Attachments (`.zip`):** All linked external documents from the record, such as referral letters, lab results, and scans.

### Important Limitation
> **Note:** A proprietary Medicom OVD file is **not suitable** for transferring data to any system other than Medicom. To transfer records to a different General Practitioner Information System (HIS) or software package, the national Dutch **MEDOVD standard** (Edifact) must be used instead.

---

## What this tool does

The attachments ZIP of an OVD export often contains a mix of files: text documents (referral letters from specialists), scans, images and HTML pages. Reading them one by one is slow and error-prone. This tool streamlines that workflow:

1. **Unpacks** the attachment ZIP (flattened; duplicate filenames get `_1`, `_2` suffixes).
2. **Merges all `.txt` files** into one text-searchable PDF named `specialistenbrieven.pdf`, with each file's name (without extension) as a heading above its content. Files are sorted in natural order (`doc2` before `doc10`).
3. All **other files are kept unchanged** so they can be reviewed individually.
4. Provides a **graphical interface**:
   * **Left:** list of unpacked files (checkboxes, file size, type, rename with **F2**, horizontal scrolling; the `.txt` files are hidden from the list because they live inside the merged PDF).
   * **Right:** preview pane — page 1 of PDFs (rendered **asynchronously**, so the app stays responsive even with large scanned PDFs), images via Pillow, HTML as readable text, text files as plain text.
5. **Export:** copy selected (checked) files *plus* `specialistenbrieven.pdf` to a folder of your choice. The PDF is always stored as a standalone file — never inside an archive.

### Privacy by design

Because this tool handles **patient-sensitive information**, privacy is a core feature, not an afterthought:

* On exit, all temporary files, the unpacked working copy, preview caches and the generated PDF are **securely erased** (overwritten with cryptographically random bytes, then deleted).
* Optional checkbox (**enabled by default**): the *source ZIP* is securely erased on exit as well, after an explicit confirmation dialog.
* Every PDF build and export shows a reminder:
  > ⚠ Files may be uploaded to the dossier of the client in question.
  > Files are removed from this computer when you close this program.
* Note: files **exported to your chosen folder** are intentionally *not* erased by the tool — you need them for uploading to the patient dossier. Clean up that folder yourself after uploading.

> **Important:** text encoding is auto-detected (UTF-8 first, Windows-1252 fallback). Text-based PDF output is genuinely searchable/selectable — not scanned images.

---

## Installation

### Linux (Debian / Ubuntu)

```bash
sudo apt install python3-tk python3-reportlab python3-pil poppler-utils
python3 specialistenbrieven.py
```

### Windows

1. Install Python from [python.org](https://www.python.org/downloads/) (enable *"Add Python to PATH"*).
2. Install dependencies:
   ```
   pip install reportlab pillow pymupdf
   ```
3. Run:
   ```
   python specialistenbrieven.py
   ```

On Windows, PyMuPDF replaces `pdftoppm`/`poppler-utils` for PDF preview rendering (the script's docstring explains the small substitution). Alternatively install [Poppler for Windows](https://github.com/oschwartz10612/poppler-windows) and add its `bin` folder to `PATH`.

### macOS

Works similarly to Linux; install Python 3 with Tk support and `pip install reportlab pillow`, plus Poppler (e.g. `brew install poppler`).

---

## Building standalone binaries

### Windows (.exe)

```bat
pip install pyinstaller
pyinstaller --onefile --windowed specialistenbrieven.py
```
Result: `dist\specialistenbrieven.exe`

### Linux (AppDir / single binary)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed specialistenbrieven.py
```
Result: `dist/specialistenbrieven` (a single ELF binary; Tk and the Python runtime are bundled, `poppler-utils` must be present on the target system for PDF previews).

> ⚠ Binaries are **platform-specific**: a Windows build runs only on Windows, a Linux build only on a comparable Linux (glibc) system. Build each binary on its own target OS (or use CI — see below).

### Automated builds with GitHub Actions (recommended for releases)

Add `.github/workflows/build.yml` to build Windows and Linux binaries on every tagged release:

```yaml
name: Build binaries

on:
  push:
    tags: ["v*"]

jobs:
  build:
    strategy:
      matrix:
        include:
          - os: windows-latest
            artifact: Medicom-OVD-Converter-Windows
          - os: ubuntu-22.04
            artifact: Medicom-OVD-Converter-Linux
    runs-on: ${{ matrix.os }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install Linux system deps
        if: runner.os == 'Linux'
        run: |
          sudo apt-get update
          sudo apt-get install -y python3-tk poppler-utils
      - name: Install Python deps
        run: pip install reportlab pillow pymupdf pyinstaller
      - name: Build
        run: pyinstaller --onefile --windowed specialistenbrieven.py
      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: ${{ matrix.artifact }}
          path: dist/*
```

Attach the resulting binaries to a GitHub **Release** (create one from the tag). Windows users download the `.exe`; Linux users the Linux binary.

---

## Usage

1. **Open ZIP** — choose the Medicom attachments ZIP. The tool unpacks it and immediately builds `specialistenbrieven.pdf` (saved next to the source ZIP, or in *Documents*).
2. Review files: click a file for a preview, press **F2** (or the *Rename* button) to rename. Renaming a `.txt` file updates its heading in the PDF after rebuild.
3. Check the files you want to hand over (☑).
4. **Save selection to folder…** — pick a destination; checked files *and* `specialistenbrieven.pdf` are copied there for upload to the patient dossier.
5. **Close the program** — everything temporary and generated is securely wiped. If "wipe source ZIP" is enabled, confirm the final warning first.

### Keyboard shortcuts

| Key | Action |
|-----|--------|
| **F2** | Rename selected file |

---

## Technical notes

* Written in **Python 3** with **Tkinter** (standard library GUI).
* PDF generation: **ReportLab** (text-based, searchable).
* PDF preview: **poppler-utils** (`pdftoppm`/`pdfinfo`) on Linux/macOS; **PyMuPDF** on Windows.
* Image previews: **Pillow** (JPEG, TIFF, BMP, WEBP).
* Large scanned PDFs are handled gracefully: rendering happens in a background thread at reduced DPI, with a generation counter discarding stale results when you select another file while rendering.
* Secure deletion: files are overwritten with `secrets.token_bytes` chunks, flushed and synced before unlinking. For strict forensic-grade guarantees, combine with full-disk encryption (LUKS / BitLocker) — no software wipe alone can guarantee that beyond recovery tools.

## Disclaimer

This tool converts documents locally on your own computer; no data is sent over the internet. It is not affiliated with or endorsed by Medicom. Always follow your organisation's privacy and GDPR policies when handling patient data.
