"""
Final type corrections and value cleaning for the StoryCorps audio and participant database tables.

Run after find_orphaned_participants.py and before assign_gbl_uuids.py.

AUDIO TABLE corrections:
    - corrects initiative columns to proper boolean flags (0/1 integers)
    - ensures all three duration columns are proper float type
    - fills NaN in directory_assignment with empty string and casts to str

PARTICIPANTS TABLE corrections:
    - reorders columns to the desired final order (from all_participants_db_columns.csv)
    - cleans backslash-escaped quotes in name fields (e.g. John\\"Doe\\" --> John 'Doe')
      NOTE: these result from names entered with double quotes in source metadata fields,
      which were stored with backslash escaping by our CSV write pattern

INPUTS:
    - storycorps_audio_database_MMDDYYYY.csv (audio table from find_orphaned_participants.py)
    - storycorps_participants_database_MMDDYYYY.csv (participant table from find_orphaned_participants.py)
    - all_participants_db_columns.csv (one column name per row, in desired final order)
      NOTE: generate with 
      pd.DataFrame(participants_df.columns).to_csv('all_participants_db_columns.csv', index=False, header=False))

OUTPUTS:
    - storycorps_audio_database_MMDDYYYY_column_types_corrected.csv
    - storycorps_participants_database_MMDDYYYY_column_types_corrected.csv

NOTE: all reads/writes use escapechar='\\' and quoting=csv.QUOTE_NONNUMERIC to prevent
    ...field splitting (commas in descriptions)
    ...quote corruption
    ...JSON list corruption (participant UUID lists)
    ...and special character issues

EXAMPLE:
    python correct_db_column_types.py
    # update audio_db, participants_db, and output_path in the __main__ block before running

WARNINGS:
    - all_participants_db_columns.csv must exist in output_path before running Part 2
    - the participants table is read without escapechar; do not change this

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)

Author: kirsten.bonson@uvm.edu; assistance piecemeal from Claude.ai
"""

import csv
import pandas as pd

INITIATIVE_COLUMNS = [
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
    'national-teachers-initiative'
]

def clean_backslash_quotes(text):
    """
    Clean strings that contain backslash-escaped quotes and convert to proper nested quotes.
    
    Original format (from input field): William "Bill" Smith
    Stored in CSV as: William\"Bill\"
    Desired output: William 'Bill' Smith
    
    This function:
    1. Identifies patterns like \" (backslash + quote)
    2. Replaces them with single quotes '
    3. Handles edge cases (NaN, empty strings, etc.)
    
    Examples:
        William\"Bill\" -> William 'Bill'
        John\"Johnny\"Doe -> John 'Johnny' Doe
        Regular Name -> Regular Name (unchanged)
    
    Parameters:
        text (str or float): The text to clean (may be NaN)
    
    Returns:
        str or float: Cleaned text, or original value if NaN/empty
    """
    # handle NaN and non-string values
    if pd.isna(text) or not isinstance(text, str):
        return text
    
    # handle empty strings
    if text.strip() == '':
        return text
    
    # replace backslash-quote patterns with single quotes
    # pattern: \" (backslash followed by double quote)
    cleaned = text.replace('\\"', "'")
    
    # alternative: if the backslash is already escaped in the string (\\")
    # this handles cases where it might be double-escaped
    cleaned = cleaned.replace('\\\\"', "'")
    
    return cleaned

def clean_participant_fields(participants_df):
    """
    Apply backslash-quote cleaning to columns that contain backslashes.
    
    This function scans all columns in the participants table and only cleans
    those that contain backslash characters in their values. We only do this for
    the participants table after a scan showed it was the only table affected this way
    (likely because of our orphan fix process which may not have mimicked the extensive
    cleaning we do when originally building these tables)
    """
    print(f'\nScanning all columns for backslashes...')
    
    columns_with_backslashes = []
    backslash_counts = {}
    
    # scan all columns to find which ones actually have backslashes
    for col in participants_df.columns:
        # check object and string dtypes (object can contain strings, lists, etc.)
        # convert to string and check, so this will catch any column with string-like values
        if participants_df[col].dtype == 'object' or pd.api.types.is_string_dtype(participants_df[col]):
            # count values containing backslashes
            # (convert to string to handle any type of value (strings, lists, etc.))
            has_backslash = participants_df[col].astype(str).str.contains(r'\\', na=False)
            count = has_backslash.sum()

            if count > 0:
                columns_with_backslashes.append(col)
                backslash_counts[col] = count
    
    if len(columns_with_backslashes) == 0:
        print('  No backslashes found in any columns - no cleaning needed')
        return participants_df
    
    print(f'\nFound backslashes in {len(columns_with_backslashes)} column(s):')
    for col in columns_with_backslashes:
        count = backslash_counts[col]
        pct = (count / len(participants_df)) * 100
        print(f'  {col}: {count:,} values ({pct:.3f}%)')
    
    print(f'\nApplying cleaning to these {len(columns_with_backslashes)} column(s)...')
    for col in columns_with_backslashes:
        participants_df[col] = participants_df[col].apply(clean_backslash_quotes)
        print(f'  Cleaned {col}')
    
    print('\nBackslash quote cleaning complete')
    
    return participants_df

def correct_initiative_columns(audio_df):
    for column in INITIATIVE_COLUMNS:
        audio_df[column] = audio_df[column].apply(lambda x: 1 if x == 1 else 0)

    return audio_df

if __name__ == "__main__":
    output_path = './'

    audio_db = 'storycorps_audio_database_MMDDYYYY.csv'  # update to match your file
    participants_db = 'storycorps_participants_database_MMDDYYYY.csv'  # update to match your file

    audio_df = pd.read_csv(audio_db, escapechar='\\')
    # NOTE: the participants table must be read without escapechar due to more variable data types
    participants_df = pd.read_csv(participants_db, low_memory=False)

    print(f"Loaded audio table: {audio_df.shape}")
    print(f"Loaded participants table: {participants_df.shape}")

    ### Part 1: adjust audio database column types
    # correct initiative columns to proper boolean flags (0/1)
    audio_df = correct_initiative_columns(audio_df)

    # ensure duration columns are proper floats
    audio_df['audio_duration_s'] = audio_df['audio_duration_s'].astype(float)
    audio_df['wordlvl_xscript_duration_s'] = audio_df['wordlvl_xscript_duration_s'].astype(float)
    audio_df['speakerlvl_xscript_duration_s'] = audio_df['speakerlvl_xscript_duration_s'].astype(float)

    # ensure directory_assignment is a string (root-level files have NaN here)
    audio_df['directory_assignment'] = audio_df['directory_assignment'].fillna('')
    audio_df['directory_assignment'] = audio_df['directory_assignment'].astype(str)

    save_name = audio_db.replace('.csv', '_column_types_corrected.csv')
    print(f'\nSaving cleaned audio table to: {save_name}')
    audio_df.to_csv(f'{output_path}/{save_name}', index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

    ### Part 2: adjust participants database column types
    # Load the desired column order from a reference file.
    # NOTE: all_participants_db_columns.csv should list participants table column names one per row
    # in the desired final order. To generate this file from the current table, run:
    #   pd.DataFrame(participants_df.columns).to_csv('all_participants_db_columns.csv', index=False, header=False)
    all_participants_columns_df = pd.read_csv(f'{output_path}/all_participants_db_columns.csv', header=None)
    all_participants_columns_ordered = all_participants_columns_df[0].tolist()

    # fix column order
    participants_df = participants_df[all_participants_columns_ordered]

    # clean the fields of any backslashes caused by escaping quotes in input fields
    participants_df = clean_participant_fields(participants_df)

    # save cleaned participants table
    save_name = participants_db.replace('.csv', '_column_types_corrected.csv')
    print(f'\nSaving cleaned participants table to: {save_name}')
    participants_df.to_csv(f'{output_path}/{save_name}', index=False, quoting=csv.QUOTE_NONNUMERIC)
