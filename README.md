# Medicom OVD converter
Converts the individual .txt files inside Medicom OVD attachements ZIP to readable and searchable PDF. 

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
