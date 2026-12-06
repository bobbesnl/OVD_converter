# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-06

### Added
- Unpacking of Medicom OVD attachment ZIP files (flattened, duplicate
  filenames resolved with `_1`, `_2` suffixes).
- Merging of all `.txt` files into a single searchable PDF
  (`specialistenbrieven.pdf`), each file's name (without extension) used as a
  heading above its content; natural sort order (`doc2` before `doc10`).
- Graphical interface (Tkinter) with:
  - file list with selection checkboxes, size and type columns,
    vertical + horizontal scrolling;
  - rename function, also available via the **F2** shortcut;
  - preview pane: page 1 of PDFs, images (JPG/JPEG/TIFF/BMP/WEBP via Pillow,
    PNG/GIF natively), HTML converted to readable text, plain-text formats.
- Asynchronous PDF preview rendering in a background thread at reduced DPI,
  so the interface stays responsive with large scanned PDFs (16 MB+);
  a generation counter discards stale results when another file is selected
  during rendering.
- Export action: copy the selected (checked) files *plus*
  `specialistenbrieven.pdf` to a folder of the user's choice; the PDF is
  always exported as a standalone file and never archived.
- Privacy measures:
  - secure erase (overwrite with cryptographically random bytes, then delete)
    of all temporary files, the unpacked working copy, preview caches and the
    generated PDF when the program closes;
  - optional checkbox (enabled by default) to also securely erase the source
    ZIP on exit, protected by a double confirmation dialog;
  - reminders on PDF build and export that files may be uploaded to the
    patient dossier and are removed from the computer when the program closes.
- Text encoding auto-detection (UTF-8 first, Windows-1252 fallback).
- Instructions for building standalone Windows and Linux binaries with
  PyInstaller, and a GitHub Actions workflow for automated release builds.
