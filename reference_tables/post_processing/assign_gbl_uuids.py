"""
Assigns GBL UUIDs to the audio database table and propagates them to downstream tables.

POST-PROCESSING STEP — run after the creating_from_scratch pipeline and after
find_orphaned_participants.py and correct_db_column_types.py have been applied.

This script was written to prep the StoryCorps reference tables for public release. The
audio database records were missing GBL UUIDs (only the participants table had them), so
this script creates them and links them across all associated tables.

Phase 1: assign a uuid4 to every audio record, verify no collisions with existing participant
UUIDs, then propagate the new gbl_uuid to any downstream tables that use sc_file_id or
interview_id as a join key.

Phase 2: add audio_file_gbl_uuid to the participants table (linking via sc_file_id) and
rename the existing audio_file_ids column to audio_file_id to reflect that it holds a
single StoryCorps ID per row (not a list).

NOTE ON DOWNSTREAM_TABLES: the DOWNSTREAM_TABLES list at the top of this script is
project-specific (referencing PNAS2026 and Grenon2026 analysis tables). Update or remove
this list to match the tables in your own project that need the gbl_uuid propagated.

INPUTS:
    - storycorps_audio_database_MMDDYYYY.csv: fully cleaned audio table (set via AUDIO_DB_INPUT)
    - storycorps_participants_database_MMDDYYYY.csv: participants table (set via PARTICIPANTS_DB_INPUT)
    - any downstream tables listed in DOWNSTREAM_TABLES (project-specific)

OUTPUTS:
    - output/database_tables/storycorps_audio_database_MMDDYYYY.csv: audio table with gbl_uuid added
    - output/database_tables/storycorps_participants_database_MMDDYYYY.csv: participants table with
      audio_file_gbl_uuid added and audio_file_ids renamed to audio_file_id
    - output versions of each table listed in DOWNSTREAM_TABLES (gbl_uuid column added)

EXAMPLE:
    python assign_gbl_uuids.py
    # Update AUDIO_DB_INPUT, PARTICIPANTS_DB_INPUT, and DOWNSTREAM_TABLES before running
    # Set phase = "1", "2", or "all" in the __main__ block

WARNINGS:
    - UUID assignment uses uuid4() and is not reproducible; save outputs immediately.
    - Phase 2 requires Phase 1 output to exist (run phase "all" or run phases in order).
    - DOWNSTREAM_TABLES paths are relative to the script's own directory (BASE_DIR).

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)

NOTE: script drafted by Claude Code Sonnet 4.6, then finished by author.

Author: Glass Brain Lab (contact: kirsten.bonson@uvm.edu)
"""

import uuid
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).parent
OUTPUT_DIR = BASE_DIR / "output"

AUDIO_DB_INPUT = BASE_DIR / "database_tables/storycorps_audio_database_MMDDYYYY.csv"  # update to your file
PARTICIPANTS_DB_INPUT = BASE_DIR / "database_tables/storycorps_participants_database_MMDDYYYY.csv"  # update to your file

AUDIO_DB_OUTPUT = OUTPUT_DIR / "database_tables/storycorps_audio_database_MMDDYYYY.csv"  # update to match input
PARTICIPANTS_DB_OUTPUT = OUTPUT_DIR / "database_tables/storycorps_participants_database_MMDDYYYY.csv"  # update to match input

# each entry: (input_path, output_path, join_column)
# PNAS2026 tables use "interview_id" (all-caps sc_file_id); Grenon2026 tables use "sc_file_id" directly
DOWNSTREAM_TABLES = [
    (
        BASE_DIR / "PNAS2026/interview_level_data_db_REFERENCE.csv",
        OUTPUT_DIR / "PNAS2026/interview_level_data_db_REFERENCE.csv",
        "interview_id",
    ),
    (
        BASE_DIR / "PNAS2026/interview_level_data_db_MEMORY LOSS.csv",
        OUTPUT_DIR / "PNAS2026/interview_level_data_db_MEMORY LOSS.csv",
        "interview_id",
    ),
    (
        BASE_DIR / "Grenon2026/interview_level_data_db_da_rates_REFERENCE.csv",
        OUTPUT_DIR / "Grenon2026/interview_level_data_db_da_rates_REFERENCE.csv",
        "sc_file_id",
    ),
    (
        BASE_DIR / "Grenon2026/interview_level_data_db_da_rates_CLINICAL.csv",
        OUTPUT_DIR / "Grenon2026/interview_level_data_db_da_rates_CLINICAL.csv",
        "sc_file_id",
    ),
]


def phase1(existing_participant_uuids):
    """
    Assign gbl_uuid to audio_database and propagate to the 4 downstream tables.
    """
    audio_db = pd.read_csv(AUDIO_DB_INPUT)
    new_uuids = [str(uuid.uuid4()) for _ in range(len(audio_db))]

    assert len(new_uuids) == len(set(new_uuids)), \
        "Collision within generated audio UUIDs — rerun to get a fresh set"
    overlap = set(new_uuids) & existing_participant_uuids
    assert not overlap, \
        f"{len(overlap)} generated UUID(s) collide with existing participant UUIDs — rerun to get a fresh set"

    audio_db.insert(0, "gbl_uuid", new_uuids)

    AUDIO_DB_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    audio_db.to_csv(AUDIO_DB_OUTPUT, index=False)
    print(f"audio_database: assigned {len(audio_db)} UUIDs → {AUDIO_DB_OUTPUT.relative_to(BASE_DIR)}")

    # sc_file_id uppercased matches interview_id in downstream tables
    sc_to_uuid = dict(zip(audio_db["sc_file_id"].str.upper(), audio_db["gbl_uuid"]))

    for input_path, output_path, join_col in DOWNSTREAM_TABLES:
        df = pd.read_csv(input_path)
        df.insert(0, "gbl_uuid", df[join_col].str.upper().map(sc_to_uuid))

        unmapped = df["gbl_uuid"].isna().sum()
        if unmapped > 0:
            print(f"  WARNING: {unmapped} unmapped {join_col}(s) in {input_path.name}:")
            print("   ", df[df["gbl_uuid"].isna()][join_col].tolist())

        output_path.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(output_path, index=False)
        print(f"  {input_path.name}: added gbl_uuid ({len(df)} records, {unmapped} unmapped)")

    print("\nPhase 1 complete.")


def phase2(participants):
    """
    Add audio_file_gbl_uuid to participants_database and rename audio_file_ids to audio_file_id.
    """
    if not AUDIO_DB_OUTPUT.exists():
        raise FileNotFoundError(
            f"Phase 1 output not found at {AUDIO_DB_OUTPUT}. Run Phase 1 first."
        )

    audio_db = pd.read_csv(AUDIO_DB_OUTPUT)
    sc_to_uuid = dict(zip(audio_db["sc_file_id"].str.upper(), audio_db["gbl_uuid"]))

    # audio_file_ids stores a single sc_file_id value per row (e.g. "mby022541")
    audio_file_uuid = participants["audio_file_ids"].str.upper().map(sc_to_uuid)

    idx = participants.columns.get_loc("audio_file_ids")
    participants.insert(idx + 1, "audio_file_gbl_uuid", audio_file_uuid)
    participants.rename(columns={"audio_file_ids": "audio_file_id"}, inplace=True)

    unmapped = participants["audio_file_gbl_uuid"].isna().sum()
    if unmapped > 0:
        print(f"WARNING: {unmapped} unmapped audio_file_id(s) in participants_database")

    PARTICIPANTS_DB_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    participants.to_csv(PARTICIPANTS_DB_OUTPUT, index=False)
    print(
        f"participants_database: added audio_file_gbl_uuid, renamed audio_file_ids → audio_file_id"
        f" ({len(participants)} records, {unmapped} unmapped)"
        f" → {PARTICIPANTS_DB_OUTPUT.relative_to(BASE_DIR)}"
    )
    print("\nPhase 2 complete.")


if __name__ == "__main__":
    phase = "all"

    print(f'\nBeginning StoryCorps tables 1-time ID updates for phase: "{phase}"')

    participants = pd.read_csv(PARTICIPANTS_DB_INPUT)
    existing_participant_uuids = set(participants["gbl_uuid"].dropna())

    if phase in ("1", "all"):
        phase1(existing_participant_uuids)

    if phase in ("2", "all"):
        phase2(participants)
