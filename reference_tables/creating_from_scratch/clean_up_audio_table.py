"""
Post-processing steps that clean and validate the audio and participant database tables.

STAGE 3 of the creating_from_scratch pipeline. Run after add_transcript_duration.py
and before find_orphaned_participants.py and correct_db_column_types.py.

This script provides four cleaning steps that are run in sequence (or individually as needed):
    1. Remove audio records with no entry in the metadata JSON
    2. Verify bidirectional UUID linkage between the audio and participant tables,
       reporting and removing orphaned UUIDs (audio records pointing to non-existent participants
       and participant records not referenced by any audio record)
    3. Add language detection results from a separately-run analysis (CSV produced externally)
    4. Filter the final table to only records that have all three duration values
       (audio + both transcript durations), and replace remaining NaN values with None

INPUTS:
    - storycorps_audio_database_MMDDYYYY.csv (audio table from add_transcript_duration.py)
    - storycorps_participants_database_MMDDYYYY.csv (participant table from create_sc_database_tables.py)
    - condensed_metadata.json (metadata file; must match the one used to create the tables)
    - language_detection_results_all_audio.csv (language detection results -- Step 3 only)

OUTPUTS:
    - various cleaned CSV versions of the audio and participant tables (see per-step outputs)
    - audio_records_w_orphaned_participant_uuids.csv (audio records with orphaned participant UUIDs)
    - orphaned_participant_records.csv (participant records not referenced in any audio record)
    - audio_records_missing_audio_duration.csv (audio records with no duration value)
    - audio_records_missing_at_least_one_xscript_duration.csv (records missing a transcript duration)

NOTE: all reads/writes use escapechar='\\' and quoting=csv.QUOTE_NONNUMERIC to prevent
    ...field splitting (commas in descriptions)
    ...quote corruption
    ...JSON list corruption (participant UUID lists)
    ...and special character issues

IMPORT NOTE:
    This script imports get_path_to_audio from find_audio_file_location.py, which lives in
    maintenance/utilities/. Before running, copy that file here or add its directory to
    PYTHONPATH: export PYTHONPATH=/path/to/reference_tables/maintenance/utilities:$PYTHONPATH

EXAMPLE:
    python clean_up_audio_table.py
    # Update all file paths in the __main__ block before running

WARNINGS:
    - steps must be run in order as each step's output feeds the next
    - use the same metadata file (condensed_metadata.json) that was used to create the tables
    - step 3 requires language detection results from a separate analysis pipeline

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    find_audio_file_location.py (included in this repository)

Author: kirsten.bonson@uvm.edu; assistance piecemeal from Claude.ai
"""

import re
import os
import csv
import json
import pandas as pd

# TODO: find_audio_file_location.py lives in maintenance/utilities/. Before running this script,
# either copy it into this directory or add its parent to PYTHONPATH:
#   export PYTHONPATH=/path/to/reference_tables/maintenance/utilities:$PYTHONPATH
from find_audio_file_location import get_path_to_audio

def is_corrupted_filename_second_check(filename):
    """
    Check if filename matches corrupted pattern using simple character checks.
    
    Pattern: 6 chars + ~ + 1 char + .MP3 (total 12 characters)
    """
    filename = filename.upper().strip()

    if '~' not in filename:
        return False
    
    if len(filename) != 12:
        return False
    
    if filename[6] != '~':
        return False
    
    first_six = filename[:6]
    if not first_six.isalnum():
        return False
    
    if not filename[7].isalnum():
        return False
    
    if filename[8] != '.':
        return False
    
    return True

def remove_corrupted_files(input_path, output_csv_path, filename_column):
    """
    Remove rows with corrupted filenames from a CSV file.

    NOTE: we have bad downloads with names like
    A1TLXW~S.MP3
    L3AA8H~L.MP3
    L9C6I1~W.MP3
    ...in the archive. They're removed when they're found, but we haven't done a
    full-scale removal effort yet. So, remove these entries from the DB tables.
    """
    # alphanumeric chars + ~ + 1 letter + .MP3  (thank you Claude.ai for the regex!)
    corruption_pattern = re.compile(r'^[A-Z0-9]{6}~[A-Z]\.MP3$', re.IGNORECASE)
    
    try:
        print(f'Reading file: {input_path}')
        if '.csv' in input_path:
            df = pd.read_csv(input_path, escapechar='\\')
        elif '.parquet' in input_path:
            df = pd.read_parquet(input_path)
        else:
            raise Exception(f'ERROR: extension not recognized for file {input_path}')

        print(f'Total rows in original file: {len(df)}')
        print(f'Columns: {list(df.columns)}')
        print(f'Using filename column: "{filename_column}"')
        
        # find corrupted files
        print(f'Scanning for corrupted files...')
        corrupted_mask = df[filename_column].astype(str).str.match(corruption_pattern)
        corrupted_files = df[corrupted_mask][filename_column].tolist()
        
        print(f'Found {len(corrupted_files)} corrupted files:')
        for i, filename in enumerate(corrupted_files[:10]):  # show first 10
            print(f'  {filename}')

        if len(corrupted_files) > 10:
            print(f'  ... and {len(corrupted_files) - 10} more')
        
        # remove corrupted files
        cleaned_df = df[~corrupted_mask].copy()
        print(f'Rows remaining after first cleanup: {len(cleaned_df)}')

        # NEW: round 2 using simple pattern we see in these files
        print(f'Now running Round 2 of cleanup using simple pattern matching')
        corrupted_mask_2 = cleaned_df[filename_column].apply(is_corrupted_filename_second_check)
        cleaned_df_final = cleaned_df[~corrupted_mask_2].copy()
        corrupted_files_r2 = cleaned_df[corrupted_mask_2][filename_column].tolist()

        print(f'Found {len(corrupted_files_r2)} corrupted files in Round 2:')
        for i, filename in enumerate(corrupted_files_r2[:10]):  # show first 10
            print(f'  {filename}')

        if len(corrupted_files_r2) > 10:
            print(f'  ... and {len(corrupted_files_r2) - 10} more')

        print(f'Rows remaining after second cleanup: {len(cleaned_df_final)}')
        
        # save cleaned CSV
        if '.csv' in input_path:
            cleaned_df_final.to_csv(os.path.join(output_csv_path, os.path.split(input_path)[1].replace('.csv', '_cleaned.csv')), index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        else:
            cleaned_df_final.to_csv(os.path.join(output_csv_path, os.path.split(input_path)[1].replace('.parquet', '_cleaned.csv')), index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

        print(f'Cleaned CSV saved to: {output_csv_path}')
        
        # save list of removed files for reference
        all_corrupted_fnames = corrupted_files + corrupted_files_r2
        removed_files_path = os.path.join(output_csv_path, f'corrupted_audio_removed_files.txt')
        with open(removed_files_path, 'w') as fout:
            writer = csv.writer(fout)
            writer.writerows([[x] for x in all_corrupted_fnames])
        
        print(f'List of removed files saved to: {removed_files_path}')
        
        return cleaned_df_final, len(all_corrupted_fnames), all_corrupted_fnames
        
    except FileNotFoundError:
        print(f'Error: File "{input_path}" not found.')
        return None, 0, []
    
    except Exception as error:
        print(f'Error processing file: {str(error)}')
        return None, 0, []
    
def get_file_id(given_string, no_extension=False):
    _, fname = os.path.split(given_string)

    if no_extension:
        name = fname
    else:
        name, _ = os.path.splitext(fname)

    file_id = name.split('_')[-1]

    return file_id

def is_audio_wout_metadata(audio_fname, metadata, metadata_by_file_id):
    name_stem, _ = os.path.splitext(audio_fname)
    file_id = get_file_id(audio_fname)

    try:
        file_metadata = metadata[name_stem]
        # TODO: add logic to add participant info back to audio table, if needed
        return False

    except KeyError:
        try:
            file_metadata = metadata_by_file_id[file_id]
            # TODO: add logic to add participant info back to audio table, if needed
            return False

        except KeyError:
            return True
        
def get_metadata_by_id(metadata_path):
    """
    Make a copy of the metadata nested dictionaries with the StoryCorps ID as primary key
    instead of the audio session names. 

    NOTE: I still return the original metadata JSON because I *did* see some duplicate SC ID's
    when we first got them from SC. We hypothesized they were due to recording updates or something
    where the file names were a little different but they used the same ID. This is very rare, but
    just in case I still try matching the original session name first and fall back on using the ID
    if an exact name match isn't found (because we will overwrite the ID values in the reformatted
    version of the JSON file with whatever the latest value is with that ID)
    """
    with open (metadata_path, 'r') as fin:
        metadata = json.load(fin)

    # also reformat it so the keys are just the file IDs
    metadata_by_file_id_list = [{get_file_id(key, no_extension=True): {**value, **{'metadata_session_name': key}}} for key, value in metadata.items()]
    metadata_by_file_id = {key: value for d in metadata_by_file_id_list for key, value in d.items()}

    return metadata, metadata_by_file_id
    
def remove_records_wout_metadata(audio_db_fpath, audio_db_df, metadata_fpath, output_path):
    """
    Check audio dataframe for records that don't have an entry in the given metadata table.
    Report the number of "missing metadata" records found, scrub them from audio table, and
    create a new version of the audio table.

    NOTE: we load the table outside this function so these cleaning & post-processing functions
    can be chained together or run in isolation, as desired. But we need the file name as well
    for creating the updated tables.
    
    Parameters:
        audio_db_fpath (str) - path to audio database table
        audio_db_df (DataFrame) - loaded table to update
        metadata_fpath (str) - path to the metadata JSON file of choice
        filename_col (str) - target column that holds the audio filename
        output_path (str) - location in which to save output
    """
    print(f'\nBeginning StoryCorps audio database table cleaning step: drop records w/out metadata')

    # load standard metadata JSON
    metadata, metadata_by_file_id = get_metadata_by_id(metadata_fpath)

    no_metadata_mask = audio_db_df.audio_file_name.apply(
        is_audio_wout_metadata,
        args=(metadata, metadata_by_file_id)
    )

    cleaned_df = audio_db_df[~no_metadata_mask].copy()
    no_metadata_files = audio_db_df[no_metadata_mask].audio_file_name.tolist()

    if len(cleaned_df) == len(audio_db_df):
        print(f'\nAll records in audio table have metadata!')
        print(f'   ...no need to make cleaned table for this step')
        save_name = audio_db_fpath

    else:
        print(f'\nFound {len(no_metadata_files)} audio records w/out metadata:')
        for i, filename in enumerate(no_metadata_files[:10]):  # show first 10
            print(f'  {filename}')

        if len(no_metadata_files) > 10:
            print(f'  ... and {len(no_metadata_files) - 10} more')

        print(f'Rows remaining after no metadata cleanup: {len(cleaned_df)}')

        # save cleaned CSV  
        save_name = os.path.split(audio_db_fpath)[1].replace('.csv', '_removed_missing_metadata.csv')
        save_name = os.path.join(output_path, save_name) 
        cleaned_df.to_csv(save_name, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        print(f'Cleaned CSV saved to: {output_path}')
        
        # save list of removed files for reference
        removed_files_path = os.path.join(output_path, f'audio_wout_metadata_removed_files.txt')
        with open(removed_files_path, 'w') as fout:
            writer = csv.writer(fout)
            writer.writerows([[x] for x in no_metadata_files])
        
        print(f'List of removed files saved to: {removed_files_path}')

    print(f'\nAudio w/out metadata removal summary:')
    print(f'   Original rows: {len(cleaned_df) + len(no_metadata_files)}')
    print(f'   Audio records removed: {len(no_metadata_files)}')
    print(f'   Rows remaining: {len(cleaned_df)}')
    
    return cleaned_df

def handle_names_w_newline(current_expected_path, newline_removed_name, is_audio=True):
    expected_path, current_name = os.path.split(current_expected_path)
    new_name_path = os.path.join(expected_path, newline_removed_name)

    # first, check if current location is, in fact, the correct location once we ignore newline character(s)
    directory_assignment = get_path_to_audio(newline_removed_name)

    if is_audio:
        all_parent_directory = "all_audio"
    else:
        all_parent_directory = "all_transcripts"
    
    parent, current_src_wout_parent = current_expected_path.split(f'{all_parent_directory}')
    current_abc_assignment = current_src_wout_parent.replace(f'/{current_name}', '')

    if directory_assignment != current_abc_assignment:
        print(f'   ...expected location is: {current_abc_assignment} and it should be {directory_assignment}')
        print(f'   ...will also move file with updated name (w/out newline character) to correct location')
        new_name_path = os.path.join(parent, all_parent_directory, directory_assignment, newline_removed_name)

    # now make the source update(s)
    try:
        os.rename(current_expected_path, new_name_path)  # NOTE this will error if replacement file already exists
        return new_name_path

    except Exception as error:
        print(f'ERROR: failed to replace {current_expected_path} with {new_name_path} | {error}')
        return

def verify_path(mount, expected_file_path, metadata_by_id):
    # if file exists at the given location, great
    if os.path.exists(os.path.join(mount, expected_file_path)):
        return expected_file_path
    
    print(f'WARNING: file {expected_file_path} does not exist in this exact location or w/ this exact file name')
    print(f'   ...now attempting to locate file and correct it, if possible')
    
    path, file_name = os.path.split(expected_file_path)
    name_stem, ext = os.splitext(file_name)
    is_audio = (ext in ['.mp3'])

    file_id = get_file_id(file_name)
    file_metadata = metadata_by_id.get(file_id)

    if file_metadata is None:
        raise Exception(f'WARNING: no metadata found for ID {file_id}')
    
    # one possibility: newline characters
    orig_session_name = file_metadata['metadata_session_name']
    newline_removed_name = re.sub(r'[\n\r\t]', '', orig_session_name)
    if newline_removed_name != orig_session_name:
        print(f'   ...original metadata session name "{orig_session_name}" contains a newline character!')
        print(f'   ...will rename original source to remove newline and confirm correct directory location')
        corrected_path = handle_names_w_newline(expected_file_path, newline_removed_name, is_audio=is_audio)

        return corrected_path
    
    print(f'   ...no file found for {file_name}, this path will be removed from the record')  # TODO: what else can we catch?
    with open('paths_removed_from_audio_table.csv', 'a', newline='') as fout:
        writer = csv.writer(fout)
        writer.writerow([expected_file_path])

    return None

def double_check_all_paths(
        mount,
        input_file,
        output_path,
        metadata_file,
        audio_col,
        wordlvl_xscript_col,
        speakerlvl_xscript_col,
        speaker_embeddings_col
    ):
    audio_df = pd.read_csv(input_file, escapechar='\\')

    _, metadata_by_file_id = get_metadata_by_id(metadata_file)

    # Part 1: check all the audio paths
    print(f'\nVerifying all the audio source paths')
    audio_df[audio_col] = audio_df[audio_col].apply(
        verify_path, args=(mount, metadata_by_file_id,)
    )

    # Part 2: check all the transcript file paths
    print(f'\nVerifying all the word-level transcript file paths')
    audio_df[wordlvl_xscript_col] = audio_df[wordlvl_xscript_col].apply(
        verify_path, args=(mount, metadata_by_file_id,)
    )

    print(f'\nVerifying all the speaker-level transcript file paths')
    audio_df[speakerlvl_xscript_col] = audio_df[speakerlvl_xscript_col].apply(
        verify_path, args=(mount, metadata_by_file_id,)
    )

    print(f'\nVerifying all the speaker embeddings file paths')
    audio_df[speaker_embeddings_col] = audio_df[speaker_embeddings_col].apply(
        verify_path, args=(mount, metadata_by_file_id,)
    )

    # save cleaned CSV   
    audio_df.to_csv(os.path.join(output_path, os.path.split(input_file)[1].replace('_cleaned_p2.csv', '_cleaned_p3.csv')), index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
    print(f'Cleaned CSV saved to: {output_path}')

def add_language_detection_results(
        audio_db_fpath,
        audio_db_df,
        ldr_fpath,
        columns_to_add,
        output_path='.'
    ):
    """
    Audio database table post-processing: add language detection results.

     NOTE: we load the table outside this function so these cleaning & post-processing functions
    can be chained together or run in isolation, as desired. But we need the file name as well
    for creating the updated tables.
    
    Parameters:
        audio_db_fpath (str) - path to audio database table
        audio_db_df (DataFrame) - loaded table to update
        ldr_fpath (str) - path to language detection results CSV
        columns_to_add (dict) - keys = exact columns to add from results table
                                values = version of key to save in database (e.g. "Foo Bar" --> "foo_bar")
    """
    print(f'\nBeginning audio database post-process: adding language detection results')
    print(f'\nAdding results from file: {ldr_fpath}')

    ldr_df = pd.read_csv(ldr_fpath, escapechar='\\')

    # first, only about half of these records have audio_file_name for some reason,
    # so fix that and then add the ID
    ldr_df['file_name'] = ldr_df["File"].apply(lambda file_path: os.path.split(file_path)[1])
    ldr_df['sc_file_id'] = ldr_df.file_name.apply(get_file_id)

    # now merge the tables and port over the desired columns
    columns_to_add_list = list(columns_to_add.keys())
    print(f'\nAdding the following columns from results: {columns_to_add_list}')

    columns_to_add_list.append('sc_file_id')
    audio_db_df = audio_db_df.merge(ldr_df[columns_to_add_list], on='sc_file_id', how='left')

    # and rename the new columns to keep with snake case convention
    print('\nRenaming columns to match database convention')
    audio_db_df = audio_db_df.rename(
        columns=columns_to_add
    )

    # save updated database
    save_name = os.path.split(audio_db_fpath)[1].replace('.csv', '_lang_det_added.csv')
    save_name = os.path.join(output_path, save_name) 
    audio_db_df.to_csv(save_name, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
    print(f'\nUpdated database w/ language detection results added saved to: {save_name}')

def extract_participant_uuids_from_audio_table(audio_db_df):
    """
    Extract all participant UUIDs from the audio table.
    
    Parameters:
        audio_db_df (DataFrame) - audio table with participant_gbl_uuids column
    
    Returns:
        set - all unique participant UUIDs found in audio table
    """
    all_audio_participant_uuids = set()
    
    for _, row in audio_db_df.iterrows():
        uuids_str = row['participant_gbl_uuids']
        
        # handle None, NaN, or empty values
        if pd.isna(uuids_str) or uuids_str == '' or uuids_str == 'None':
            continue
            
        try:
            # parse JSON list of UUIDs
            uuids_list = json.loads(uuids_str)
            all_audio_participant_uuids.update(uuids_list)

        except (json.JSONDecodeError, TypeError) as e:
            print(f'WARNING: failed to parse participant_gbl_uuids for audio file {row["audio_file_name"]}: {e}')
            print(f'   ...value: {uuids_str}')
            continue
    
    return all_audio_participant_uuids

def check_audio_participant_uuids_for_orphans(
        audio_db_df,
        all_audio_participant_uuids,
        all_participant_table_uuids,
        output_path
    ):
    """
    Check 1: Find participant UUIDs in audio table that don't exist in participant table.
    
    Parameters:
        audio_db_df (DataFrame) - audio table to check
        all_audio_participant_uuids (set) - all UUIDs from audio table
        all_participant_table_uuids (set) - all UUIDs from participant table
        output_path (str) - location to save report
    
    Returns:
        list - orphaned UUIDs found in audio table
    """
    print(f'\nCheck 1: finding orphaned participant UUIDs in audio table')
    orphaned_audio_uuids = all_audio_participant_uuids - all_participant_table_uuids
    
    if len(orphaned_audio_uuids) > 0:
        print(f'WARNING: Found {len(orphaned_audio_uuids)} participant UUIDs in audio table that do not exist in participant table')
        
        print(f'   ...now finding audio records that contain these UUIDs')
        orphaned_audio_records = []
        for _, row in audio_db_df.iterrows():
            uuids_str = row['participant_gbl_uuids']
            if pd.isna(uuids_str) or uuids_str == '' or uuids_str == 'None':
                continue
            
            try:
                uuids_list = json.loads(uuids_str)
                if any(uuid in orphaned_audio_uuids for uuid in uuids_list):
                    orphaned_audio_records.append({
                        'sc_file_id': row['sc_file_id'],
                        'audio_file_name': row['audio_file_name'],
                        'participant_gbl_uuids': uuids_str,
                        'orphaned_uuids': [uuid for uuid in uuids_list if uuid in orphaned_audio_uuids]
                    })

            except (json.JSONDecodeError, TypeError):
                continue
        
        # save orphaned audio records report
        orphaned_audio_df = pd.DataFrame(orphaned_audio_records)
        orphaned_audio_path = os.path.join(output_path, 'audio_records_w_orphaned_participant_uuids.csv')
        orphaned_audio_df.to_csv(orphaned_audio_path, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        print(f'Saved {len(orphaned_audio_records)} audio records with orphaned participant UUIDs to: {orphaned_audio_path}')
        
    else:
        print(f'All participant UUIDs in audio table exist in participant table!')
    
    return orphaned_audio_uuids

def check_orphaned_participant_records(
        participant_df,
        all_audio_participant_uuids,
        all_participant_table_uuids,
        output_path
    ):
    """
    Check 2: Find participant records that aren't referenced in any audio record.
    
    Parameters:
        participant_df (DataFrame) - participant table to check
        all_audio_participant_uuids (set) - all UUIDs from audio table
        all_participant_table_uuids (set) - all UUIDs from participant table
        output_path (str) - location to save report
    
    Returns:
        DataFrame - orphaned participant records
    """
    print(f'\nCheck 2: finding orphaned participant records that are not referenced in audio table')
    orphaned_participant_uuids = all_participant_table_uuids - all_audio_participant_uuids
    
    if len(orphaned_participant_uuids) > 0:
        print(f'WARNING: Found {len(orphaned_participant_uuids)} participant records not referenced in any audio record')
        
        # get the full participant records for these orphaned UUIDs
        orphaned_participants_df = participant_df[participant_df['gbl_uuid'].isin(orphaned_participant_uuids)]
        
        # save orphaned participant records report
        orphaned_participants_path = os.path.join(output_path, 'orphaned_participant_records.csv')
        orphaned_participants_df.to_csv(orphaned_participants_path, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        print(f'Saved {len(orphaned_participants_df)} orphaned participant records to: {orphaned_participants_path}')

    else:
        print(f'All participant records are referenced in at least one audio record!')
        orphaned_participants_df = pd.DataFrame()
    
    return orphaned_participants_df

def clean_audio_table_of_participant_orphans(audio_db_df, orphaned_audio_uuids):
    """
    Remove participant UUIDs from the audio database table that don't have
    corresponding records in the participants table.
    """
    print(f'   ...removing orphaned participant UUIDs from audio records')
    orphaned_uuids_set = set(orphaned_audio_uuids)
    
    audio_df_cleaned = audio_db_df.copy()
    total_uuids_removed = 0
    records_modified = 0
    for idx, row in audio_df_cleaned.iterrows():
        uuids_str = row['participant_gbl_uuids']
        
        # skip rows with no participant UUIDs
        if pd.isna(uuids_str) or uuids_str == '' or uuids_str == 'None':
            continue
        
        try:
            uuids_list = json.loads(uuids_str)
            
            # filter out orphaned UUIDs
            cleaned_uuids_list = [uuid for uuid in uuids_list if uuid not in orphaned_uuids_set]
            
            # if we removed any UUIDs, update the record
            if len(cleaned_uuids_list) != len(uuids_list):
                records_modified += 1
                total_uuids_removed += (len(uuids_list) - len(cleaned_uuids_list))
                
                # update the participant_gbl_uuids column with cleaned list
                audio_df_cleaned.at[idx, 'participant_gbl_uuids'] = json.dumps(cleaned_uuids_list)
                
                # also update total_participants count
                audio_df_cleaned.at[idx, 'total_participants'] = len(cleaned_uuids_list)

        except (json.JSONDecodeError, TypeError):
            # if we can't parse, leave it as is (will be caught elsewhere)
            continue
    
    print(f'   ...removed {total_uuids_removed} orphaned UUIDs from {records_modified} audio records')

    return audio_df_cleaned

def clean_participants_table_of_orphans(participant_df, orphaned_participants_df):
    print(f'\nRemoving orphaned participant records')

    orphaned_participant_uuids_set = set(orphaned_participants_df['gbl_uuid'].tolist())
    participant_df_cleaned = participant_df[~participant_df['gbl_uuid'].isin(orphaned_participant_uuids_set)].copy()
    print(f'   ...removed {len(participant_df) - len(participant_df_cleaned)} orphaned participant records')

    return participant_df_cleaned

def verify_participant_id_linkage(
        audio_db_fpath,
        audio_db_df,
        participant_db_fpath,
        output_path='.'
    ):
    """
    Verify bidirectional linkage between audio and participant tables.
    
    Checks:
    1. All participant UUIDs in audio table exist as records in participants table
    2. All participant records in participants table are referenced in at least one audio record
    
    Parameters:
        audio_db_fpath (str) - path to audio database table
        audio_db_df (DataFrame) - loaded audio table to verify
        participant_db_fpath (str) - path to participant database table
        output_path (str) - location to save orphaned records reports
    
    Returns:
        tuple: (
            audio_df_cleaned,
            participant_df_cleaned,
            orphaned_audio_uuids,
            orphaned_participant_records
        )
    """
    print(f'\nBeginning audio database table post-process: verifying participant ID linkage')

    print(f'Loading participant table from: {participant_db_fpath}')
    participant_df = pd.read_csv(participant_db_fpath, escapechar='\\')
    
    # extract all participant UUIDs from audio table
    print(f'\nExtracting all participant UUIDs from *audio* table')
    all_audio_participant_uuids = extract_participant_uuids_from_audio_table(audio_db_df)
    print(f'   ...found {len(all_audio_participant_uuids)} unique participant UUIDs in audio table')
    
    # extract all UUIDs from participant table
    print(f'\nExtracting all UUIDs from *participant* table')
    all_participant_table_uuids = set(participant_df['gbl_uuid'].dropna().unique())
    print(f'   ...found {len(all_participant_table_uuids)} unique participant records in participant table')
    
    # Check 1: find UUIDs in audio table that don't exist in participant table
    orphaned_audio_uuids = check_audio_participant_uuids_for_orphans(
        audio_db_df,
        all_audio_participant_uuids,
        all_participant_table_uuids,
        output_path
    )
    
    # Check 2: find participant records that aren't referenced in any audio record
    orphaned_participants_df = check_orphaned_participant_records(
        participant_df,
        all_audio_participant_uuids,
        all_participant_table_uuids,
        output_path
    )
    
    # summary
    print(f'\nParticipant ID linkage verification summary:')
    print(f'   Total unique participant UUIDs in audio table: {len(all_audio_participant_uuids)}')
    print(f'   Total participant records in participant table: {len(all_participant_table_uuids)}')
    print(f'   Orphaned participant UUIDs in audio table (no matching participant record): {len(orphaned_audio_uuids)}')
    print(f'   Orphaned participant records (not referenced in audio table): {len(orphaned_participants_df)}')
    
    print(f'\nNow creating cleaned versions of tables by removing orphaned records')
    
    # clean audio table: remove orphaned UUIDs from participant_gbl_uuids lists
    if len(orphaned_audio_uuids) > 0:
        audio_df_cleaned = clean_audio_table_of_participant_orphans(audio_db_df, orphaned_audio_uuids)

    else:
        audio_df_cleaned = audio_db_df.copy()
        print(f'   ...no audio records to remove!')
    
    # clean participant table: remove records not referenced in any audio record
    if len(orphaned_participants_df) > 0:
        participant_df_cleaned = clean_participants_table_of_orphans(participant_df, orphaned_participants_df)

    else:
        participant_df_cleaned = participant_df.copy()
        print(f'   ...no orphanedparticipant records to remove!')
    
    print(f'\nCleaned tables summary:')
    print(f'   Audio table: {len(audio_db_df)} -> {len(audio_df_cleaned)} records')
    print(f'   Participant table: {len(participant_df)} -> {len(participant_df_cleaned)} records')

    # save cleaned tables
    if len(orphaned_audio_uuids) > 0:
        save_name = os.path.split(audio_db_fpath)[1].replace('.csv', '_orphaned_uuids_removed.csv')
        save_name = os.path.join(output_path, save_name) 
        audio_df_cleaned.to_csv(save_name, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        print(f'\nUpdated audio database w/ orphaned UUIDs removed saved to: {save_name}')
    
    if len(orphaned_participants_df) > 0:
        save_name = os.path.split(participant_db_fpath)[1].replace('.csv', '_orphaned_uuids_removed.csv')
        save_name = os.path.join(output_path, save_name) 
        participant_df_cleaned.to_csv(save_name, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
        print(f'\nUpdated participant database w/ orphaned UUIDs removed saved to: {save_name}')
        
    return audio_df_cleaned, participant_df_cleaned, orphaned_audio_uuids, orphaned_participants_df

if __name__ == "__main__":
    # NOTE: run each step independently as needed — update all file paths below before running.
    output_path = './'

    ### Step 1: remove any records without data in metadata JSON
    audio_db_fpath = 'storycorps_audio_database_MMDDYYYY.csv'  # update to match your file
    metadata_fpath = 'condensed_metadata.json'  # must be the same metadata file used to create the database

    audio_db_df = pd.read_csv(audio_db_fpath, escapechar='\\')

    cleaned_df = remove_records_wout_metadata(
        audio_db_fpath,
        audio_db_df,
        metadata_fpath,
        output_path
    )

    ### Step 2: verify bidirectional linkage between audio and participant tables
    participant_db_fpath = 'storycorps_participants_database_MMDDYYYY.csv'  # update to match your file

    results = verify_participant_id_linkage(
        audio_db_fpath,
        cleaned_df,
        participant_db_fpath,
        output_path,
    )
    verified_audio_df, verified_participant_df, orphaned_audio_uuids, orphaned_participants_df = results

    ### Step 3: add language detection results from a separately-run language analysis
    lang_detection_results_file = 'language_detection_results_all_audio.csv'  # update to your language detection results file

    columns_to_add = {
        'Majority Language': 'majority_language',
        'Majority Proportion': 'majority_proportion',
        'Other Language': 'other_language',
        'Other Probability': 'other_probability'
    }

    cleaned_df_w_language = add_language_detection_results(
        audio_db_fpath,
        verified_audio_df,
        lang_detection_results_file,
        columns_to_add,
        output_path
    )

    ### Step 4: after adding durations, filter to only include records with all durations
    # (records with no durations could not be read and are unusable)
    audio_db_w_duration = 'storycorps_audio_database_MMDDYYYY_duration_added_xscript_durations_added.csv'  # update to match your file

    df = pd.read_csv(audio_db_w_duration)
    df = df.rename(columns={'audio_duration_sec': 'audio_duration_s'})

    print(f'\n{len(df)} records total in audio database table')

    only_w_duration_df = df[~df.audio_duration_s.isna()]
    records_missing_audio_duration = df[df.audio_duration_s.isna()]

    print(f'\n{len(only_w_duration_df)} records total w/ audio duration in DB table')
    print(f'{len(records_missing_audio_duration)} records missing audio duration')

    records_missing_audio_duration.to_csv('audio_records_missing_audio_duration.csv', index=False)

    only_w_all_dur_df = only_w_duration_df[
        (~only_w_duration_df.wordlvl_xscript_duration_s.isna()) &
        (~only_w_duration_df.speakerlvl_xscript_duration_s.isna())
    ]
    records_missing_at_least_one_xscript_dur = only_w_duration_df[
        (only_w_duration_df.wordlvl_xscript_duration_s.isna()) |
        (only_w_duration_df.speakerlvl_xscript_duration_s.isna())
    ]

    print(f'\n{len(only_w_all_dur_df)} records total w/ audio duration AND both transcript durations in DB table')
    print(f'{len(records_missing_at_least_one_xscript_dur)} records missing at least 1 xscript duration')

    records_missing_at_least_one_xscript_dur.to_csv('audio_records_missing_at_least_one_xscript_duration.csv', index=False)

    # final step: replace any NaN's with None's and save
    final_df = only_w_all_dur_df.applymap(lambda x: None if pd.isna(x) else x)
    save_name = 'storycorps_audio_database_MMDDYYYY_final.csv'  # update save name as appropriate
    print(f'\nSaving final table to {save_name}')
    final_df.to_csv(save_name, index=False)
