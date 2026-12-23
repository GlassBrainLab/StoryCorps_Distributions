# GBL StoryCorps Reference Tables

This folder contains the scripts used to build and maintain two CSVs that serve as database 
reference tables for the GBL StoryCorps Archive:

- **`storycorps_audio_database`** — one row per audio file; contains file paths, duration,
  initiative membership, transcript paths, language detection results, and a unique GBL UUID
  per record

- **`storycorps_participants_database`** — one row per participant per interview session;
  contains participant metadata from StoryCorps (names, age, role, etc.) and a unique GBL
  UUID per record

Each audio record holds a list of participant UUIDs that cross-reference into the participants
table. These tables are the primary inputs for the analysis and dialog act segmentation
pipelines in this repository.

---

## Folder structure

```
reference_tables/
├── creating_from_scratch/      # 4-script collection to build the initial tables from raw archive data
├── post_processing/            # additional steps applied after the initial tables were created
└── maintenance/
    ├── utilities/              # scripts to audit the archive and existing tables
    └── clean_filenames_effort/ # related scripts to rename files removing non-ASCII characters
```

See the README in each subfolder for details.

---

## End-to-end workflow

Building the reference tables from scratch requires running scripts from multiple folders in
order. The steps below are the ones that must be run to reproduce our final tables.

### Step 0 — Pre-creation utilities (run before creating the tables)

These scripts in `maintenance/utilities/` generate the input files needed by
`create_sc_database_tables.py`. Run them in order:

1. **`collect_all_current_audio.py`** — walks the archive and writes a CSV of all existing
   MP3 file paths and names

2. **`storycorps_audio_status_report.py`** — compares the audio inventory against the
   metadata JSON; produces the `metadata_sessions_by_initiative_MMDDYYYY.json` file that
   `create_sc_database_tables.py` requires

### Step 1–4 — Table creation (`creating_from_scratch/`)

Run these scripts in order. See [creating_from_scratch/README.md](creating_from_scratch/README.md)
for full details on inputs and outputs.

| Script | What it does |
|--------|-------------|
| `create_sc_database_tables.py` | Builds the initial audio and participants tables from metadata |
| `add_audio_duration.py` | Adds audio file duration to each audio record |
| `add_transcript_duration.py` | Adds transcript durations to each audio record |
| `clean_up_audio_table.py` | Removes invalid records, verifies participant linkage, adds language detection, filters by duration |

### Step 5–7 — Post-processing (`post_processing/`)

Additional corrections and ID assignment applied after the initial tables were validated.
See [post_processing/README.md](post_processing/README.md) for details.

| Script | What it does |
|--------|-------------|
| `find_orphaned_participants.py` | Reconstructs participant records that were missing from the table |
| `correct_db_column_types.py` | Fixes column types and cleans backslash-escaped values |
| `assign_gbl_uuids.py` | Assigns GBL UUIDs to audio records and propagates them to downstream tables |

---

## Installation

The scripts in this folder use a small set of Python packages in addition to the standard
library. We recommend creating an isolated environment before installing.

**NOTE:** we have updated this process to reflect the security patching for [the eMudhra security
incident in October 2026](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576). The version of Python below is a patched version
that is closest to the original version (3.11) we used to develop these scripts. We highly
recommend you review documentation for your particular systems and consult with your security
experts to ensure compliance within your own institution.

### Create a Python environment

Create an environment with Python 3.11.18:

```bash
mamba create -n gbl_reference_tables python=3.11.18
mamba activate gbl_reference_tables
```

(`conda` is interchangeable with `mamba`.)

### Install packages

```bash
pip install -r requirements.txt
```

The `requirements.txt` in this folder lists all required packages. The only script-specific
dependency is `mutagen` (used exclusively by `creating_from_scratch/add_audio_duration.py`).

---

## Notes

- **Mount path:** scripts that access the StoryCorps archive use a `MOUNT` variable
  (`'netfiles'` or `'/netfiles'` for VACC; `'Volumes'` or `'/Volumes'` for Mac mount).
  Update this at the top of each script before running.

- **CSV read/write pattern:** all scripts that read or write these tables use
  `escapechar='\\'` on reads and `quoting=csv.QUOTE_NONNUMERIC, escapechar='\\'` on writes.
  This prevents corruption of quoted values, JSON-formatted lists, and special characters.
  Do not change these settings without understanding the downstream effects.

- **GBL UUIDs:** each audio and participant record is assigned a `uuid4()` identifier at
  creation time. These are stable across table updates (they are only reassigned when a record
  is reconstructed from scratch, as in `find_orphaned_participants.py`).

- **Cross-script import:** `clean_up_audio_table.py` and `move_and_rename_newline_names.py`
  both import `get_path_to_audio` from `maintenance/utilities/find_audio_file_location.py`.
  Before running either script, add that directory to your `PYTHONPATH` or copy
  `find_audio_file_location.py` into the same folder as the script you're running.
