"""
Creates the GBL StoryCorps Archive reference tables: an audio records table and an associated
participants records table.

STAGE 1 of the creating_from_scratch pipeline. 
Run before:
    add_audio_duration.py, add_transcript_duration.py, clean_up_audio_table.py,
    find_orphaned_participants.py, correct_db_column_types.py

OVERVIEW:
    Each audio record is assigned a unique GBL UUID and has columns for participant IDs,
    transcription file paths, metadata, and initiative membership flags. Each participant
    record has its own GBL UUID and links back to its audio file. Participant records are
    per-interview, not per-unique-person: a person who appears in 3 interviews will have
    3 records. This design decision was made because StoryCorps participant IDs are
    inconsistently assigned and the human-entered metadata may not be consistent in between
    records, making participant consolidation challenging and unreliable.

    The process uses existing audio files as the source of truth and matches metadata,
    transcription files, and deduplication records to each audio file by StoryCorps file ID.

INPUTS:
    - all_audio_MMDDYYYY.csv (all existing audio files, produced by storycorps_audio_status_report.py 
      or collect_all_current_audio.py)
    - metadata_sessions_by_initiative_MMDDYYYY.json (JSON mapping initiative names to lists
      of audio session names, produced by storycorps_audio_status_report.py)
    - condensed_metadata.json (the StoryCorps interview metadata JSON)
    - repeats_to_trim_...csv (deduplication target table from the deduplication process)

OUTPUTS:
    - storycorps_audio_database_MMDDYYYY.csv (audio reference table; see FINAL_AUDIO_COLUMNS)
    - storycorps_participants_database_MMDDYYYY.csv (participant reference table; see PARTICIPANT_COLUMNS)
    - audio_missing_xscript_files_MMDDYYYY.csv (audio files with at least one missing transcript output)
    - dedupe_audio_missing_backup_files_MMDDYYYY.csv (deduplicated audio lacking confirmed backup files)

TABLE COLUMN NAMING CONVENTION:
    - column starts with "gbl": a column we added that is not in the original StoryCorps metadata
    - column ends with "gbl": a StoryCorps metadata column whose value we have altered
    - no "gbl" in name: a StoryCorps metadata column, unchanged (except special character scrubbing)
    See the FINAL_AUDIO_COLUMNS and PARTICIPANT_COLUMNS lists below for the full column lists.

RESOURCE SETTINGS:
    - MOUNT: set to 'netfiles' (VACC), 'Volumes' (local MAC mount), or your mount name
    - ALL_AUDIO_PATH, ALL_TRANSCRIPTS_PATH, AUDIO_DEDUPE_BACKUPS_PATH: derived from MOUNT;
      update these if your archive uses a different directory structure
    - processing is incremental: if interrupted, re-running will resume from where it left off
      (detected by checking for existing output files)

EXAMPLE:
    python create_sc_database_tables.py
    # Update MOUNT and input file paths in the __main__ block before running

WARNINGS:
    - ensure MOUNT matches your current environment (e.g. netfiles, Volumes) before running
    - run storycorps_audio_status_report.py first to generate the required input files
    - age calculation uses condensed_metadata.json's created_date field (not interview_date);
      if the metadata is ever updated to include interview_date, update the calculate_age call
    - SC_IDS_TO_IGNORE lists audio files to exclude from the database; update as needed
    - audio files <10KB are typically too short to transcribe and will appear in the
      audio_missing_xscript_files report; this is expected

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    numpy (https://numpy.org/, BSD 3-Clause License)
    Unidecode (https://pypi.org/project/Unidecode/, GPL License)

Author: kirsten.bonson@uvm.edu; assistance piecemeal from Claude.ai
"""

import gc
import os
import sys
import json
import uuid
import unicodedata
import numpy as np
import pandas as pd

from datetime import datetime
from unidecode import unidecode
from collections import defaultdict

CURRENT_DATE = datetime.now().strftime("%m%d%Y")

# set which mount we're using and define core paths
# MOUNT = 'Volumes'
MOUNT = 'netfiles'
ALL_AUDIO_PATH = f'/{MOUNT}/storycorps_archive/audio/all_audio'
ALL_TRANSCRIPTS_PATH = f'/{MOUNT}/storycorps_archive/diarized_transcripts/whisperx-v20250711/all_transcripts'
AUDIO_DEDUPE_BACKUPS_PATH = f'/{MOUNT}/storycorps_archive/audio/duplicated_audio/original_backups_of_dedupe_targets/all_audio'

# NEW: StoryCorps IDs to ignore
SC_IDS_TO_IGNORE = [
    "osh000139"  # Ardyn note: this audio fails processing for whatever reason, exclude from DB
]

PARTICIPANT_COLUMNS = [
    'gbl_uuid',           # we add
    'audio_file_ids',     # we add
    'audio_file_name',    # we add
    'audio_fname_path',   # we add
    'title',
    'name',
    'first_name',
    'last_name',
    'middle_name',
    'suffix',
    'city',
    'state',
    'country',
    'postal_code',
    'birth_date',
    'sex_gbl',
    'sexual_orientation_gbl',
    'race_gbl',
    'religious_affiliation_gbl',
    'employment_sector_gbl',
    'age_gbl',             # we add here
    # 'occupation',
    # 'retired',   # random lists mixed in
    'disabled',
    'disabled_description',
    'military_status',
    'first_last_name_tuple',
    'uuid',  # we use these IDs to see if SC has ID'd them as same speaker in multiple sessions
    'nid',  
    'id',
    'in_multiple_sessions'
]

OBJECT_COLUMNS = [
    'audio_file_ids',  # if a participant is in >1 session, these will be lists
    'audio_file_name',
    'audio_fname_path',
    'disabled',               # some SC fields are lists, not sure if these are but just in case
    'disabled_description',
]

# NOTE: you can update the order of the columns here
# (if you add a new column in the logic, be sure to add it to this list too!!)
FINAL_AUDIO_COLUMNS = [
    'sc_file_id',
    'audio_file_name',
    'audio_fname_path',
    'directory_assignment',
    'word_lvl_xscript_path',
    'speaker_lvl_xscript_path',
    'speaker_embeddings_path',
    'metadata_file_path',
    'total_participants',
    'participant_gbl_uuids',
    'control',
    'brightness-in-black',
    'griot-initiative',
    'storycorps-outloud',
    'historias-initiative',
    'military-voices-initiative',
    'migrant-voices',
    'muslim-voices',
    'oss',
    'memory-loss-initiative',
    'storycorps-legacy',
    'september-11th-initiative',
    'national-teachers-initiative',
    'was_deduplicated',
    'orig_backup_path',
    'sc_description',
    'languages',
    'sc_created_date',
    'sc_modified_date',
    'sc_permissions'
]
# NOTE: 'audio_duration_sec' and transcription durations get added separately after 
# these main tables are created! This is because we attempt to read in each audio file to
# get the accurate duration and it takes time. We run this process separately through VACC
# jobs for efficiency.

TOTAL_DUPLICATE_PARTICIPANT_ENTRIES = 0
TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES = 0

# NOTE: not including fields for "other" (e.g. "sexual_orientation_other", "occupation_other")
# we can assume "other" if our fields aren't filled and can fetch from metadata in the future
# if we need "other" specifics

def read_file(file_name_path):
    name_stem, ext = os.path.splitext(os.path.split(file_name_path)[1])
    if ext == '.csv':
        df = pd.read_csv(file_name_path)

    elif ext == '.parquet':
        df = pd.read_parquet(file_name_path)

    else:
        raise Exception(f'ERROR: failed to recognize extension {ext} for file {name_stem}')
    
    return df

def load_current_data(
        all_audio_table,
        dedupe_target_table,
        audio_db_path,
        participant_db_path,
        initiative_names,
        output_path='.',
        test_subset_total=None
    ):
    tables_exist = False
    audio_df = None
    participant_df = None

    # if a previous run was interrupted, load the existing table(s)
    if audio_db_path is not None and os.path.exists(audio_db_path):
        print(f'Loading existing table from {audio_db_path}')
        audio_df = read_file(audio_db_path)

        if participant_db_path is not None and os.path.exists(participant_db_path):
            print(f'Loading existing participant table from {participant_db_path}')
            participant_df = read_file(participant_db_path)
            tables_exist = True

        else:
            print(f'WARNING: existing table found, but not participant table!')
            print(f'   ...will assume outdated files and remake from scratch')


    if tables_exist:
        return audio_df, participant_df
    
    # if reference tables do not exist *or* if we were interrupted before the longest step
    # (adding the participant data), then start from the beginning to ensure tables
    # remain in-sync
    audio_df = pd.DataFrame()
    audio_df['metadata_file_path'] = None
    audio_df['total_participants'] = None
    audio_df['participant_gbl_uuids'] = None

    # keep in mind, these initiative names are the ones with the '-' format not '_'
    # (the ones we use for the symlink folders)
    for initiative in initiative_names:
        audio_df[initiative] = 0   # if it's in the initiative it will be set to 1

    # collect all audio and make initial columns in our dataframe
    print(f'\nCollecting all audio names and paths from this source: {ALL_AUDIO_PATH}')
    print(f'   ...this might take a minute')

    all_audio_name_paths, all_audio_names = collect_all_current_audio(
        all_audio_table,
        load_from_file=True,
        audio_subset_total=test_subset_total
    )

    if len(all_audio_names) < 1:
        raise Exception(f'ERROR: no audio files found, is your path correct?')

    audio_df['audio_fname_path'] = [format_check(remove_mount_from_path(x), 'audio_fname_path') for x in all_audio_name_paths]
    audio_df['audio_file_name'] = [format_check(x, 'audio_file_name') for x in all_audio_names]
    
    print(f'\nExtracting the file IDs, the alphabetical directory assignments, and transcription paths')
    audio_df['sc_file_id'] = audio_df.audio_file_name.apply(lambda fname: format_check(get_file_id(fname), 'sc_file_id'))
    audio_df['directory_assignment'] = audio_df.audio_fname_path.apply(format_check(get_dir_assignment, 'directory_assignment'))

    # add transcript file paths
    for i, row in audio_df.iterrows():
        results = get_xscript_paths(row)
        word_lvl_xscript_path, speaker_lvl_xscript_path, embeddings_path = results

        if word_lvl_xscript_path is not None:
            audio_df.at[i, 'word_lvl_xscript_path'] = format_check(word_lvl_xscript_path, 'word_lvl_xscript_path')
        else:
            audio_df.at[i, 'word_lvl_xscript_path'] = None

        if speaker_lvl_xscript_path is not None:
            audio_df.at[i, 'speaker_lvl_xscript_path'] = format_check(speaker_lvl_xscript_path, 'speaker_lvl_xscript_path')
        else:
            audio_df.at[i, 'speaker_lvl_xscript_path'] = None

        if embeddings_path is not None:
            audio_df.at[i, 'speaker_embeddings_path'] = format_check(embeddings_path, 'embeddings_path')
        else:
            audio_df.at[i, 'speaker_embeddings_path'] = None

    # NEW: save out table records with missing transcript file(s)
    audio_missing_xscripts = audio_df[(
        audio_df.word_lvl_xscript_path.isnull() | \
        audio_df.speaker_lvl_xscript_path.isnull() | \
        audio_df.speaker_embeddings_path.isnull()
    )]
    save_name = os.path.join(output_path, f'audio_missing_xscript_files_{CURRENT_DATE}.csv')
    if len(audio_missing_xscripts) > 0:
        print(f'WARNING: {len(audio_missing_xscripts)} audio files missing at least 1 transcription output file')
        print(f'   ...saving these records to {save_name}')
        print(f'   ...NOTE: these are all hopefully <10KB in size, which means they cannot be transcribed')
        print(f'   (confirm this after the add durations step!)')
        audio_missing_xscripts.to_csv(save_name, index=False)
        # audio_df = audio_df.drop(audio_missing_xscripts.index)  # we'll drop them in later cleaning

    # add de-duplication details
    print(f'\nAdding de-duplication details, where applicable')
    dedupe_targets_df = pd.read_csv(dedupe_target_table)
    audio_df['was_deduplicated'] = format_check(audio_df.sc_file_id.isin(dedupe_targets_df.file_id).astype(int), 'was_deduplicated')
    audio_df['orig_backup_path'] = None
    deduplicated_records = audio_df[audio_df.was_deduplicated == 1]
    for i, row in deduplicated_records.iterrows():
        audio_df.loc[i, 'orig_backup_path'] = format_check(get_orig_backup_path(row), 'orig_backup_path')

    dedup_audio_wout_backups = audio_df[(audio_df.was_deduplicated == 1) & (audio_df.orig_backup_path.isnull())]
    if len(dedup_audio_wout_backups) > 0:
        save_name = os.path.join(output_path, f'dedupe_audio_missing_backup_files_{CURRENT_DATE}.csv')
        print(f'\nA total of {len(dedup_audio_wout_backups)} deduplicated audio files w/out confirmed backups')
        print(f'   ...saving these records to {save_name};')
        dedup_audio_wout_backups.to_csv(save_name, index=False)
        # audio_df = audio_df.drop(dedup_audio_wout_backups.index) # we'll drop them in later cleaning

    # NEW: drop StoryCorps IDs in SC_IDS_TO_IGNORE
    if len(SC_IDS_TO_IGNORE) > 0:
        print(f'\nAudio database template preview:')
        print(audio_df)
        print(f'\nDropping records with SC IDs in SC_IDS_TO_IGNORE ({len(SC_IDS_TO_IGNORE)} IDs)')
        audio_df = audio_df[~audio_df.sc_file_id.isin(SC_IDS_TO_IGNORE)]
        print(audio_df)

    # make blank participants table
    participant_df = pd.DataFrame()

    return audio_df, participant_df

def get_all_initiative_names(sessions_by_initiative_json):
    with open(sessions_by_initiative_json, 'r') as fin:
        data = json.load(fin)

    initiatives = data.keys()
    
    return initiatives

def handle_accents(text):
    """
    The general unidecode(string) works for most, but we see all sorts of character
    combinations that makes things far more complicated, so this function is built 
    by trial and error to remove everything I've come across as we go.
    """
    # check if the string contains unicode escape sequences
    has_unicode_escapes = '\\u' in text
    
    # check if the string contains escaped quotes
    has_escaped_quotes = '\\"' in text
    
    # if text has has unicode escapes, decode them first
    result = text
    if has_unicode_escapes:
        try:
            result = result.encode().decode('unicode_escape')

        except Exception as error:
            raise Exception(f'ERROR: failed to unidecode value {text} | {error}')
        
        # if we had escaped quotes originally, we need to re-escape them
        # because decode('unicode_escape') will have un-escaped them
        # (yes, this gets very confusing!)
        if has_escaped_quotes:
            result = result.replace('"', '\\"')
    
    # now remove accents from any remaining non-ASCII characters
    # and check if there are any non-ASCII characters that need cleaning
    if any(ord(c) > 127 for c in result):
        normalized = unicodedata.normalize('NFD', result)
        result = ''.join(c for c in normalized if unicodedata.category(c) != 'Mn')
    
    return result

def clean_string(text):
    if text is None:
        return text
    
    if type(text) is float:
        if np.isnan(text):
            return None
        
        else:
            return str(text)

    if type(text) == int:
        return str(text)

    # remove leading or trailing white
    text = text.strip(" ")

    # remove carriage returns
    if "\n" in text:
        text = text.replace("\n", "")

    text = handle_accents(text)

    if len(text) > 1000:
        print(f'WARNING: text field has >1k characters so capping at 500 w/ [GBL truncated] tag')
        text = text[:500] + "[GBL truncated]"

    return unidecode(text)

def format_check(value, attribute_name):
    """
    As these values can be human-entered and have been process many ways, sometimes
    odd bugs create super long values or values with non-ascii chars. Let's prevent those.

    NOTE: I passed the attribute name itself in here to aide debugging w/ introspection
    but it's not directly used here. 
    """
    if value is None:
        return value
    
    if type(value) is float:
        if np.isnan(value):
            return None
        
        else:
            return str(value)

    if type(value) == int:
        return str(value)

    if type(value) == str:
        if value == '':
            return None
        
        return clean_string(value)
    
    if type(value) == list:
        new_values = []
        for entry in value:
            cleaned_entry = clean_string(entry)
            new_values.append(cleaned_entry)

        value = json.dumps(new_values)

    if type(value) == tuple:
        new_tuple = (clean_string(value[0]), clean_string(value[1]))
        value = json.dumps(new_tuple)

    return value

def collect_all_current_audio(
        all_audio_table_path,
        load_from_file=True,
        audio_subset_total=None
    ):
    # load from a previously-save file (much better locally)
    if load_from_file:
        print(f'   ..."all audio" file given, reading in from pre-made file instead')
        all_audio_df = pd.read_csv(all_audio_table_path)

        # if we want to process just a subset of the data for testing
        if audio_subset_total is not None:
            all_audio_df = all_audio_df.head(audio_subset_total)

        all_audio_name_paths = all_audio_df.audio_name_path.values.tolist()
        all_audio_names = all_audio_df.audio_name.values.tolist()

    # ...or read them all at this time (can do this on VACC fairly quickly)
    else:
        all_audio_name_paths, all_audio_names, all_cleaned_names = collect_all_files(ALL_AUDIO_PATH)
        all_audio_df = pd.DataFrame(columns=['audio_name_path', 'audio_name', 'audio_name_cleaned'])

        # if we want to process just a subset of the data for testing
        if audio_subset_total is not None:
            all_audio_df = all_audio_df.head(audio_subset_total)

        all_audio_df['audio_name_path'] = [remove_mount_from_path(x) for x in all_audio_name_paths]
        all_audio_df['audio_name'] = all_audio_names
        all_audio_df['audio_name_cleaned'] = all_cleaned_names

        # save to file for future use
        all_audio_df.to_csv(f'all_audio_{CURRENT_DATE}.csv', index=False)

    return all_audio_name_paths, all_audio_names

def clean_fname(file_name):
    cleaned_name = unidecode(file_name)

    if "\n" in cleaned_name:
        cleaned_name = cleaned_name.replace("\n", "")

    return cleaned_name

def collect_all_files(parent_dir):
    file_paths = []
    file_names = []
    file_names_cleaned = []
    for root, dirs, files in os.walk(parent_dir):
        for file in files:
            if file[0] != '.' and 'mp3' in file.lower():
                file_paths.append(os.path.join(root, file))
                file_names.append(clean_fname(file))
                file_names_cleaned.append(clean_fname(file))

    return file_paths, file_names, file_names_cleaned

def get_file_id(given_string, no_extension=False):
    path, fname = os.path.split(given_string)

    if no_extension:
        name = fname
    else:
        name, ext = os.path.splitext(fname)

    file_id = name.split('_')[-1]

    return file_id

def remove_mount_from_path(path_str):
    # remove mount-specific part of path
    return path_str.replace(f'/{MOUNT}/', '')

def get_session_metadata(row, name_stem, file_metadata, metadata_by_file_id):
    if not name_stem in file_metadata:
        print(f'      ...exact file name stem not found in metadata, looking for file ID match now')
        if row.sc_file_id in metadata_by_file_id.keys():
            print(f'      ...file ID match found in metadata, continuing')
            metadata_data = metadata_by_file_id[row.sc_file_id]

        else:
            print(f'WARNING: {name_stem} not found in metadata, skipping metadata for this file!')
            return

    else:
        metadata_data = file_metadata[name_stem]

    return metadata_data

def get_dir_assignment(name_path):
    """
    NOTE: we can also independentally find the file name assignment using the logic rules
    we made (see auditing scripts), but this is well-established now, so just pull from
    the path of the audio files directly
    """
    # make sure we're being consistent in root comparisons
    if MOUNT in name_path:
        name_path = remove_mount_from_path(name_path)

    if MOUNT in ALL_AUDIO_PATH:
        all_audio_parent_path = remove_mount_from_path(ALL_AUDIO_PATH)

    path, fname = os.path.split(name_path)
    alphabet_assignment = path.split(all_audio_parent_path)[1]
    
    return alphabet_assignment

def find_corresponding_xscript(file_id, abc_path, name_stem, xscript_suffix, xscript_ext):
    expected_xscript_path = os.path.join(
        ALL_TRANSCRIPTS_PATH,
        abc_path,
        f'{name_stem}_{xscript_suffix}.{xscript_ext}'
    )
    if os.path.exists(expected_xscript_path):
        # when we store it in the database, remove the mount part of the path
        xscript_path = remove_mount_from_path(expected_xscript_path)
        return xscript_path
    
    # if exact match isn't found, fallback on SC ID matching to find it
    print(f'   ...xscript file not found at expected path {expected_xscript_path}, trying ID matching')

    location, _ = os.path.split(expected_xscript_path)
    contents = os.listdir(location)
    available_files = [x for x in contents if x[0] != '.' and xscript_ext in x and file_id in x]
    available_files_w_id_match = [x for x in available_files if xscript_suffix in x]

    # happy path: just 1 match
    if len(available_files_w_id_match) == 1:
        print(f'   ...file match found as {available_files_w_id_match[0]}')
        found_xscript = os.path.join(ALL_TRANSCRIPTS_PATH, abc_path, available_files_w_id_match[0])
        found_xscript = remove_mount_from_path(found_xscript)
    
    elif len(available_files_w_id_match) > 1:
        print(f'WARNING: >1 {xscript_ext} files w/ SC ID {file_id} at expected xscript location!')
        print(available_files_w_id_match)
        print(f'   ...these must be manually reviewed and the database manually updated')
        print(f'   ...omitting this entry')
        found_xscript = None

    else:
        print(f'WARNING: no xscript match found for file_id {file_id}! Omitting this entry.')
        found_xscript = None

    return found_xscript

def get_xscript_paths(row):
    """
    Build the paths (including file names) of the transcription process output files
    for this audio and then confirm if these files exist.

    NOTE: there is a different transcription validation script called 
    verify_all_existing_transcript_files.py used solely to inspect the storycorps_archive's
    all_transcripts directory and see which files may be missing for each unique SC ID. This
    verification script relies on the audio database table, so can be used as a maintenance tool.
    Here, we are building the database tables, so we'll simply check if the expected file exists
    and, if not, leave the cell empty for later filtering.
    """
    abc_path = row.directory_assignment
    # if we have a forward slash starting abc_path, drop it or else os.path.join won't work!
    if abc_path != '' and abc_path[0] == '/':
            abc_path = abc_path[1:]

    name_stem, ext = os.path.splitext(row.audio_file_name)

    wordlvl_xscript_path = find_corresponding_xscript(row.sc_file_id, abc_path, name_stem, "wordlevel_transcript", "csv")
    speakerlvl_xscript_path = find_corresponding_xscript(row.sc_file_id, abc_path, name_stem, "diarized_transcript", "txt")
    embeddings_file_path = find_corresponding_xscript(row.sc_file_id, abc_path, name_stem, "speaker_embeddings", "csv")

    return wordlvl_xscript_path, speakerlvl_xscript_path, embeddings_file_path

def get_orig_backup_path(row):
    """
    Build the expected path to the backup full-length audio file and check for existence.
    """
    file_id = row.sc_file_id
    abc_path = row.directory_assignment
    # if we have a forward slash starting abc_path, drop it or else os.path.join won't work!
    if abc_path != '' and abc_path[0] == '/':
        abc_path = abc_path[1:]
        
    name_stem, ext = os.path.splitext(row.audio_file_name)
    backup_path = os.path.join(AUDIO_DEDUPE_BACKUPS_PATH, abc_path, f'{name_stem}_original{ext}')

    # check if it exists
    if os.path.exists(backup_path):
        return backup_path

    print(f'WARNING: backup path for dedupe file not found where expected at {backup_path}')
    print(f'   ...trying fallback using SC file ID')

    location, _ = os.path.split(backup_path)
    contents = os.listdir(location)
    available_files = [x for x in contents if x[0] != '.' and 'original' in x and file_id in x]

    # happy path: just 1 match
    if len(available_files) == 1:
        print(f'   ...file match found as {available_files[0]}')
        found_backup_path = remove_mount_from_path(available_files[0])
    
    elif len(available_files) > 1:
        print(f'WARNING: >1 files w/ SC ID {file_id} at expected backup location!')
        print(available_files)
        print(f'   ...these must be manually reviewed and the database manually updated')
        print(f'   ...omitting this entry')
        found_backup_path = None

    else:
        print(f'WARNING: no backup audio match found for file_id {file_id}! Omitting this entry.')
        found_backup_path = None

    return found_backup_path

def find_duplicate_dictionaries(dict_list):
    """
    Find duplicate dictionaries in a list.
    """
    duplicates = []
    total_unique_duplicates = 0
    for i, dict1 in enumerate(dict_list):
        for j, dict2 in enumerate(dict_list):
            if i < j and dict1 == dict2:
                total_unique_duplicates += 1

                # found a duplicate pair
                if dict1 not in duplicates:
                    duplicates.append(dict1)

                if dict2 not in duplicates:
                    duplicates.append(dict2)
    
    return duplicates, total_unique_duplicates

def merge_dicts_combine_keys(dict1, dict2):
    """
    Compare the participant attributes and consolidate unique values from keys
    that appear in both records.
    """
    result = defaultdict(list)
    
    seen_keys = set()
    for d in [dict1, dict2]:
        for key, value in d.items():
            if not key in seen_keys:
                seen_keys.add(key)

            result[key].append(value)
    
    # convert single-item lists back to values, deduplicate multi-item lists
    final_result = {}
    for k, v in result.items():
        if len(v) == 1:
            final_result[k] = v[0]

        else:
            # remove duplicates while preserving order
            unique_values = []
            for item in v:
                if item not in unique_values:
                    unique_values.append(item)
            
            # if after deduplication we only have one unique value, store it directly
            if len(unique_values) == 1:
                final_result[k] = unique_values[0]

            else:
                final_result[k] = unique_values
    
    return final_result

def matched_on_id_field(record_a, record_b, id_field_name):
    """
    Check if both participants records
    1. have a value in the same ID field
    2. the values of the IDs for that same field are equal
    ...this means it's a separate record entered for the same individual
    """
    record_a_id = record_a.get(id_field_name)
    record_b_id = record_b.get(id_field_name)

    id_exists_in_participant = (record_a_id is not None and record_a_id != '')
    id_exists_in_existing_record = (record_b_id is not None and record_b_id != '')
    both_ids_exist = (id_exists_in_participant and id_exists_in_existing_record)
    record_values_are_equal = (record_a_id == record_b_id)

    return (both_ids_exist and record_values_are_equal)

def handle_matching_name_records(participant_df, record_a, record_b):
    """
    After finding records with the same (first, last) name tuple, look closer
    to see if the records match via a Story Corps-assigned ID (they use several).
    If we can't confirm this is the same person in different interviews, then keep
    both records.

    NOTE: this is not the same as consolidating across different audio sessions;
    these are the participant entries for a *single* audio recording so if we
    have the same person entered twice here, we do want to consolidate their records
    """
    # check each Story Corps-assigned ID field (if it exists)
    id_fields = [
        ('uuid', 'Story Corps UUID'),
        ('id', 'Story Corps ID'), 
        ('nid', 'Story Corps NID')
    ]
    
    for id_field, id_description in id_fields:
        if matched_on_id_field(record_a, record_b, id_field):
            participant_id = record_a.get(id_field)

            print(f'   NOTE: participant {id_description} {participant_id} matched in separate entries for same session')
            print(f'   ...will compare available participant fields to consolidate values')

            participant_copy = record_a.copy()
            existing_dict = record_b.to_dict() # gives dict w/ dict values including DF indices
            existing_dict = {key: list(value.values())[0] for key, value in existing_dict.items()}
            
            # remove these fields to preserve original values
            fields_to_preserve = ['first_last_name_tuple', 'gbl_uuid']
            for field in fields_to_preserve:
                participant_copy.pop(field, None)
                existing_dict.pop(field, None)
            
            combined_dict = merge_dicts_combine_keys(participant_copy, existing_dict)

            # JSON-serialize any list values to ensure parquet/csv compatibility
            for key, value in combined_dict.items():
                if isinstance(value, list):
                    combined_value = json.dumps(value)
                    # real junk can be in here, so safety check on length
                    if len(combined_value) > 500:
                        print(f'WARNING: combined participant field value > 500 characters! Please manually review (first 100 shown)')
                        print(combined_value[:100])
                        
                    combined_dict[key] = combined_value
            
            # add back the preserved fields
            combined_dict['first_last_name_tuple'] = record_b['first_last_name_tuple'].values[0]
            combined_dict['gbl_uuid'] = record_b['gbl_uuid'].values[0]

            return combined_dict
    
    # if we get here, no matching ID was found
    print(f'   ...no Story Corps ID available to confirm if same participant entered >once in single session')
    return None

def extract_name_tuple(participant_dict):
    return (participant_dict.get('first_name'), participant_dict.get('last_name'))

def get_participant_id(participant):
    """
    Extract participant ID, trying different field names in order of preference.
    """
    for id_field in ['uuid', 'nid', 'id']:
        participant_id = participant.get(id_field)
        if participant_id is not None and participant_id != '':
            return participant_id
        
    return None

def find_unique_participants(participants, additional_participants):
    """
    Extract unique participants from both lists, handling various ID formats.

    TODO: instead of grabbing the first ID available (which, testing shows does
    indeed seem to grab them in the same order if multiple are available), we
    should just keep a list of all possible ones per participant (concat to total
    list) and check for uniqueness against them all.
    """
    seen_ids = set()
    all_participants = []
    for participant in participants + additional_participants:
        participant_id = get_participant_id(participant)
        
        if participant_id is None:
            # last resort: compare first_name, last_name pairs
            if (extract_name_tuple(participant) not in 
                [extract_name_tuple(x) for x in all_participants]):
                all_participants.append(participant)

        elif participant_id not in seen_ids:
            seen_ids.add(participant_id)
            all_participants.append(participant)
    
    return all_participants

def handle_inconsistent_entries(participant_list, all_participants, participant_df, field_name):
    """
    Handle cases where the same person appears multiple times, but w/ different data.
    """
    # group participants by name tuple
    name_tuples = {}
    for i, p in enumerate(participant_list):
        name_tuple = extract_name_tuple(p)
        if name_tuple not in name_tuples.values():
            name_tuples[i] = name_tuple
    
    participant_indices_to_compare = list(name_tuples.keys())
    
    if len(participant_indices_to_compare) > 2:
        raise Exception(f'ERROR: more than 2 non-identical repeat entries in "{field_name}", check manually')
    
    if len(participant_indices_to_compare) == 2:
        name_entered_twice = list(name_tuples.values())[0]
        idx_1, idx_2 = participant_indices_to_compare[0], participant_indices_to_compare[1]
        
        combined_dict = handle_matching_name_records(
            participant_df,
            participant_list[idx_1],
            participant_list[idx_2]
        )
        
        if combined_dict is not None:
            print(f'  ...multiple entries for the same participant in "{field_name}" w/ different values')
            print(f'     consolidating metadata fields for this participant')
            
            # update the participant in all_participants
            index_to_update = next(
                (i for i, x in enumerate(all_participants) if extract_name_tuple(x) == name_entered_twice), 
                None
            )
            if index_to_update is not None:
                all_participants[index_to_update] = combined_dict
                return all_participants
            
            else:
                raise Exception(f'ERROR: index to update w/ combined participant data not found')

        else:
            print(f'WARNING: multiple entries in "{field_name}" w/ same first, last names but unable to confirm if same participant due to lack of Story Corps IDs')
            print(f'(keeping both for now, should manually check!)')
            return all_participants

def handle_participant_discrepancy(
        participant_list,
        all_participants,
        participant_df, 
        field_name,
        global_counter_name
    ):
    """
    Handle cases where the original participant list is longer than our current unique list
    for this audio session. This indicates potential duplicates or inconsistent entries.
    """
    # first, check for literal duplicates (identical dictionaries)
    duplicate_records, total_number_duplicated = find_duplicate_dictionaries(participant_list)
    
    if len(duplicate_records) > 0:
        print(f'WARNING: duplicate participant entries in "{field_name}" field')
        # update the appropriate global counter
        globals()[global_counter_name] += 1
        
        # check if duplicates account for the total discrepancy
        if (len(participant_list) - len(all_participants)) != total_number_duplicated:
            raise Exception(f'ERROR: duplicate records do not account for total participant number discrepancy!')

        return all_participants

    else:
        # no literal duplicates, but might have inconsistent entries for same person
        updated_all_participants = handle_inconsistent_entries(
            participant_list,
            all_participants,
            participant_df,
            field_name
        )

        if updated_all_participants is not None:
            return updated_all_participants
        
        return all_participants

def find_session_participants(participants, additional_participants, participant_df):
    """
    This is challenging due to the inconsistent and incomplete nature of the data.

    NOTE: approach below assumes that at least the participants from the same metadata
    record will use (or not use) the same ID, which seems to be the case. Otherwise, a
    record with a UUID = 1 will be considered a "match" to NID = 1, which we don't want.

    NOTE: our fallback of splitting file name by "and" or "&" won't be perfect, as the
    name formats are so inconsistent, and it's not worth digging in any further at this time
    """
    # we'll compare to Ardyn's approach for finding total participants
    estimated_total_participants = max(len(participants), len(additional_participants))
    
    # find all unique participants between the two fields
    all_participants = find_unique_participants(participants, additional_participants)
    
    # if the total found unique participants != estimated max, investigate discrepancies
    if estimated_total_participants != len(all_participants):
        # since we are comparing to the max between these, it has to be at least 1 of these
        # causing the discrepency (often they both have equal number)
        if len(participants) > len(all_participants):
            all_participants = handle_participant_discrepancy(
                participants, all_participants, participant_df, 
                "participants", "TOTAL_DUPLICATE_PARTICIPANT_ENTRIES"
            )
        
        if len(additional_participants) > len(all_participants):
            all_participants = handle_participant_discrepancy(
                additional_participants, all_participants, participant_df,
                "additional_participants", "TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES"
            )

    return len(all_participants), all_participants

def add_participants_data(
        current_audio_table_idx,
        audio_table_row,
        interview_data,
        participants_this_session,
        audio_df_updated,
        participant_df_updated
    ):
    gbl_uuids = []
    file_participants = []
    for participant in participants_this_session:
        gbl_uuid = str(uuid.uuid4())
        gbl_uuids.append(gbl_uuid)
        participant['gbl_uuid'] = gbl_uuid

        participant['audio_file_ids'] = audio_table_row.sc_file_id
        participant['audio_file_name'] = audio_table_row.audio_file_name
        participant['audio_fname_path'] = remove_mount_from_path(audio_table_row.audio_fname_path)
        participant['first_last_name_tuple'] = (participant.get('first_name'), participant.get('last_name'))
        participant['in_multiple_sessions'] = 0 # will only be zero at this time of first recording

        # NEW: find participant age
        # participant['age_gbl'] = calculate_age(participant, interview_data['interview_date'])
        participant['age_gbl'] = calculate_age(participant, interview_data['created_date'], gbl_uuid)

        file_participants.append(participant)
    
    # update *reference table* with participant IDs
    audio_df_updated.loc[current_audio_table_idx, 'participant_gbl_uuids'] = format_check(gbl_uuids, 'participant_gbl_uuids')
    
    # add participants to the participant DataFrame
    if len(file_participants) > 0:
        participants_this_session_df = pd.DataFrame(file_participants, columns=PARTICIPANT_COLUMNS)

        # make sure all native values are cleaned and formatted before writing to table
        for i, row in participants_this_session_df.iterrows():
            for column in row.index.tolist():
                participants_this_session_df.loc[i, column] = format_check(row[column], column)

        # we also have to correct some default column types
        for column in participants_this_session_df.columns:
            if column not in OBJECT_COLUMNS:
                participants_this_session_df[column] = participants_this_session_df[column].astype('str')

        for column in participant_df_updated.columns:
            if column not in OBJECT_COLUMNS:
                participant_df_updated[column] = participant_df_updated[column].astype('str')

        participant_df_updated = pd.concat([participant_df_updated, participants_this_session_df], ignore_index=True)

    return audio_df_updated, participant_df_updated

def calculate_age(participant, interview_date, gbl_uuid):
    """
    This was adapted from load_interview_level_data.py in the Story Corps repo,
    so we can consistently calculate a participant's age.
    """    
    def print_warning(interview_date, birth_date):
        print(f'WARNING: interview_date and/or birth_date not in valid format for participant w/ GBL UUID {gbl_uuid}')
        print(f'interview_date: {interview_date}')
        print(f'birth_date: {birth_date}')
        print(f'...age cannot be calculated!')

    # check if both dates are in valid formats
    try:
        interview_date = pd.to_datetime(interview_date, errors='coerce', utc=True)
        birth_date = pd.to_datetime(participant.get('birth_date'), errors='coerce', utc=True)

    except Exception as error:
        print_warning(str(interview_date), str(participant.get('birth_date')))
        return np.nan

    # as long as we have both reference dates needed and they make sense, calculate age
    if pd.notnull(interview_date) and pd.notnull(birth_date):
        if interview_date > birth_date:
            created_date = interview_date.to_pydatetime()
            birth_date = birth_date.to_pydatetime()
            age = (created_date - birth_date).days / 365

            return int(age)
        
    print_warning(str(interview_date), str(participant.get('birth_date')))
    return np.nan

def add_metadata_information(
        audio_df,
        participant_df,
        audio_db_path,
        participant_db_path,
        metadata_file_path,
        write_update_n_files=1000
    ):
    """
    Load participant data incrementally, saving progress as we go.
    """
    audio_df_updated = audio_df.copy()
    audio_df_updated_columns = audio_df_updated.columns.tolist()
    participant_df_updated = participant_df.copy()
    participant_df_updated['first_last_name_tuple'] = None
    
    if not os.path.exists(metadata_file_path):
        print(f'ERROR: metadata file not found at {metadata_file_path}')
        print(f' ...cannot continue w/out metadata info')
        sys.exit()

    with open(metadata_file_path, 'r') as fin:
        file_metadata = json.load(fin)

    metadata_by_file_id_list = [{get_file_id(key, no_extension=True): value} for key, value in file_metadata.items()]
    metadata_by_file_id = {key: value for d in metadata_by_file_id_list for key, value in d.items()}
    
    total_files = len(audio_df_updated)
    processed_count = 0
    skipped_count = 0
    for i, row in audio_df_updated.iterrows():
        # skip this row if it already has participant data
        if not pd.isna(row.participant_gbl_uuids):
            skipped_count += 1
            if skipped_count % 100 == 0:  # progress update every 100 skipped files
                print(f' ...skipped {skipped_count} already processed files')

            continue
        
        print(f' ...finding metadata for file {row.audio_file_name} (file {i+1}/{total_files})')
        
        try:
            # add reference to whatever metadata file we're using for this audio session
            # (NOTE: in the future, metadata files will be in alphabetical folder structure as well, for now these paths are all the same)
            name_stem, ext = os.path.splitext(row.audio_file_name)
            audio_df_updated.loc[i, 'metadata_file_path'] = format_check(remove_mount_from_path(metadata_file_path), 'metadata_file_path')
        
            session_metadata = get_session_metadata(row, name_stem, file_metadata, metadata_by_file_id)
            if session_metadata == None:
                continue

            # first, update the audio reference table w/ interview metadata
            interview_data = session_metadata['interview']

            audio_df_updated.loc[i, 'sc_description'] = format_check(interview_data['description'], 'description')
            audio_df_updated.loc[i, 'languages'] = format_check(interview_data['languages'], 'languages')
            audio_df_updated.loc[i, 'sc_created_date'] = format_check(interview_data['created_date'], 'created_date')
            audio_df_updated.loc[i, 'sc_modified_date'] = format_check(interview_data['modified_date'], 'modified_date')

            # assign initiative flags
            initiatives = interview_data['taxonomies']['initiatives']
            for initiative in initiatives:
                initiative_name = initiative['slug']
                if initiative_name in audio_df_updated_columns:
                    audio_df_updated.loc[i, initiative_name] = 1
                else:
                    print(f'WARNING: initiative {initiative_name} not recognized from sessions_by_initiative reference file!')
                    print(f'   ...cannot assign this audio file to this initiative -- please review manually')

            if len(initiatives) < 1:
                audio_df_updated.loc[i, 'control'] = 1

            # add permissions details
            session_permissions_data = interview_data['permissions'].get('permit')
            if session_permissions_data:
                audio_df_updated.loc[i, 'sc_permissions'] = format_check(session_permissions_data, 'permit')
            else:
                audio_df_updated.loc[i, 'sc_permissions'] = None
            
            # then, handle the participants' data
            participants = session_metadata['participants']  # list of dicts
            additional_participants = []
            if 'additional_participants' in interview_data.keys():
                additional_participants = interview_data['additional_participants'] # list of dicts

            result = find_session_participants(
                participants,
                additional_participants,
                participant_df
            )
            total_participants_this_session, participants_this_session = result
                
            # add total_participants count
            audio_df_updated.loc[i, 'total_participants'] = total_participants_this_session
            
            # now, add StoryCorps participants' individual data
            # (add new columns, build DF for this session's participants w/ desired columns, add to total)
            audio_df_updated, participant_df_updated = add_participants_data(
                i,
                row, 
                interview_data,
                participants_this_session,
                audio_df_updated,
                participant_df_updated
            )
            
            processed_count += 1
            
            # save progress every N files
            if processed_count % write_update_n_files == 0:
                print(f' ...{processed_count} files processed, updating table files')
                # wrap these because random participant fields will have lists sprinkled in
                # amongst integers or strings, causing print failure -- we need to stop
                # the process and see which column is causing the issue
                # NOTE: this should no longer be an issue, leaving logic in just in case
                try:
                    audio_df_updated = audio_df_updated[FINAL_AUDIO_COLUMNS]
                    audio_df_updated.to_csv(audio_db_path, index=False)

                except Exception as error:
                    print(f'ERROR: failed to write to reference file | {error}')
                    sys.exit()

                try:
                    # triple check data types
                    for column in participant_df_updated.columns:
                        if column not in OBJECT_COLUMNS:
                            participant_df_updated[column] = participant_df_updated[column].astype('str')

                    # write to the participants table
                    participant_df_updated.to_csv(participant_db_path, index=False)
                    gc.collect()
                    
                except Exception as error:
                    print(f'ERROR: failed to write to participant file | {error}')
                    print(f'\nTotal duplicate participants report so far:')
                    print(f'    TOTAL_DUPLICATE_PARTICIPANT_ENTRIES: {TOTAL_DUPLICATE_PARTICIPANT_ENTRIES}')
                    print(f'    TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES: {TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES}')

                    sys.exit()
        
        except Exception as error:
            print(f'WARNING: Failed to process {name_stem}: {error}')
            continue
    
    # final save
    print(f' ...final save after processing {processed_count} files (skipped {skipped_count} already processed)')
    audio_df_updated.to_csv(audio_db_path, index=False)
    if not participant_df.empty:
        participant_df.to_csv(participant_db_path, index=False)
    
    print(f' ...final data saved to {audio_db_path} and {participant_db_path}')
    
    return audio_df_updated, participant_df

def build_storycorps_database_tables(
        all_audio_table,
        dedupe_target_table,
        metadata_file_path,
        sessions_by_initiative_json,
        output_parent_path,
        audio_db_path,
        participant_db_path,
        test_subset_total
    ):
    """
    The main function for building the StoryCorps Archive audio and participants database tables.
    
    Parameters:
        all_audio_table (str) - an already-made CSV listing each audio file that currently exists
        dedupe_target_table (str) - the table created by Ardyn listing audio files targeted for deduplication
        metadata_file_path (str) - location of the metadata JSON file to use
        sessions_by_initiative_json (str) - already-made JSON where 
                                            keys = SC initiatives, values = lists of audio file names
        output_parent_path (str) - location to create output
        audio_db_path (str) - path to audio database table (if it exists)
        participant_db_path (str) - path to participant database table (if it exists)
        test_subset_total (int or None) - number of subset of records to test with; default = None
    """

    print(f'\nBeginning process to build StoryCorps database tables')

    initiative_names = get_all_initiative_names(sessions_by_initiative_json)

    # check for existing tables before we start and
    # continue from where we left off if existing tables are found
    audio_df, participant_df = load_current_data(
        all_audio_table,
        dedupe_target_table,
        audio_db_path,
        participant_db_path,
        initiative_names,
        output_parent_path,
        test_subset_total
    )

    # add metadata details (this is the logic-heavy part of the process)
    print(f'\nAdding metadata JSON references and building participants table')
    add_metadata_information(
        audio_df,
        participant_df,
        audio_db_path,
        participant_db_path,
        metadata_file_path,
        write_update_n_files=100
    )

    print(f'\nTotal duplicate participants report:')
    print(f'    TOTAL_DUPLICATE_PARTICIPANT_ENTRIES: {TOTAL_DUPLICATE_PARTICIPANT_ENTRIES}')
    print(f'    TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES: {TOTAL_DUPLICATE_OTHER_PARTICIPANT_ENTRIES}')

    print(f'\nDone!')

if __name__ == "__main__":
    # NOTE: remember to set MOUNT at the top of this file to match your run environment!

    # define input file paths (update to match your files)
    all_audio_table = 'all_audio_MMDDYYYY.csv'  # from storycorps_audio_status_report.py or collect_all_current_audio.py
    dedupe_target_table = 'repeats_to_trim_...csv'  # deduplication target table
    metadata_file_path = 'condensed_metadata.json'
    sessions_by_initiative_json = 'metadata_sessions_by_initiative_MMDDYYYY.json'  # from storycorps_audio_status_report.py

    # define output paths
    output_parent_path = './'
    audio_db_path = os.path.join(output_parent_path, f'storycorps_audio_database_{CURRENT_DATE}.csv')
    participant_db_path = os.path.join(output_parent_path, f'storycorps_participants_database_{CURRENT_DATE}.csv')

    # set to an integer to test on a subset of records (e.g. 100); None = process all
    test_subset_total = None

    build_storycorps_database_tables(
        all_audio_table,
        dedupe_target_table,
        metadata_file_path,
        sessions_by_initiative_json,
        output_parent_path,
        audio_db_path,
        participant_db_path,
        test_subset_total
    )
