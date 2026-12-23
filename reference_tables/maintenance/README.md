# Reference Tables — Maintenance Scripts

This folder contains scripts for auditing the StoryCorps archive and maintaining the
reference tables after the initial tables have been created.

---

## Folder structure

```
maintenance/
├── utilities/                        # archive auditing and table verification scripts
│   ├── storycorps_audio_status_report.py
│   ├── collect_all_current_audio.py
│   ├── collect_all_current_transcripts.py
│   ├── find_audio_file_location.py
│   ├── audit_consolidated_speaker_transcripts.py
│   ├── organize_all_transcripts_table.py
│   └── verify_all_existing_transcript_files.py
└── clean_filenames_effort/           # rename files with non-ASCII characters
    ├── fix_storycorps_filenames.py
    └── move_and_rename_newline_names.py
```

**NOTE:** `find_audio_file_location.py` is also imported by
`creating_from_scratch/clean_up_audio_table.py` and
`clean_filenames_effort/move_and_rename_newline_names.py`. Before running either of those
scripts, add `maintenance/utilities/` to your `PYTHONPATH`:
```bash
export PYTHONPATH=/path/to/reference_tables/maintenance/utilities:$PYTHONPATH
```

---

## `utilities/`

### `collect_all_current_audio.py`
Walks the archive's `all_audio` directory recursively and writes a CSV of all MP3 file
paths and names. **This is the first script to run** when building the reference tables from
scratch; its output is a required input for `create_sc_database_tables.py`.

### `storycorps_audio_status_report.py`
Compares currently-downloaded audio files against a metadata JSON to generate mismatch
reports (audio not in metadata, metadata sessions with no audio, underscore differences)
and produces the `metadata_sessions_by_initiative_MMDDYYYY.json` file required by
`creating_from_scratch/create_sc_database_tables.py`. **Also required before running the
creating_from_scratch pipeline.**

### `collect_all_current_transcripts.py`
Walks the archive's transcripts directory recursively and writes a CSV of all transcript
file paths. Output feeds into `organize_all_transcripts_table.py`.

### `find_audio_file_location.py`
Utility that computes the hypothetical alphabetical directory assignment (e.g. `j/s/p/`)
for a given filename based on participant names. Importable by other scripts via
`from find_audio_file_location import get_path_to_audio`; also runnable standalone via
argparse for manual path lookups.

### `organize_all_transcripts_table.py`
Reorganizes the flat transcript file list (from `collect_all_current_transcripts.py`)
into a wide-format table with one row per StoryCorps file ID and separate columns for each
of the three transcript file types. Output is required by
`verify_all_existing_transcript_files.py`.

### `verify_all_existing_transcript_files.py`
Checks that all transcript files referenced in the audio database table exist and are at
the expected paths. Reports status per file type (ok, missing, path_mismatch, name_mismatch).

### `audit_consolidated_speaker_transcripts.py`
Identifies word-level transcript files that are missing their `combined_speakers` versions.
Accepts directory paths via argparse; no hardcoded paths.

---

## `clean_filenames_effort/`

### `fix_storycorps_filenames.py`
Renames audio and transcript files that contain non-ASCII characters (curly quotes, accented
characters, etc.) by applying `unidecode` normalization. Supports resuming from interruption.
Accepts an input CSV of files to fix and writes a per-file rename log.

### `move_and_rename_newline_names.py`
Identifies audio files whose names contain newline characters and moves them to their
correct alphabetical directory location after removing the newline. Requires
`find_audio_file_location.py` on `PYTHONPATH` (see note at top of this file).

---

## Typical audit workflow

1. `collect_all_current_audio.py` — get current audio inventory
2. `storycorps_audio_status_report.py` — compare to metadata, produce initiative JSON
3. `collect_all_current_transcripts.py` — get current transcript inventory
4. `organize_all_transcripts_table.py` — organize transcript list by file type
5. `verify_all_existing_transcript_files.py` — check transcript paths in audio database
6. *(if name mismatches found)* `fix_storycorps_filenames.py` — rename problem files
