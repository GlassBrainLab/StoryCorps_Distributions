"""
Post-processing step: adds audio file duration (in seconds) to the audio database table.

STAGE 2a of the creating_from_scratch pipeline. Run after create_sc_database_tables.py
and before add_transcript_duration.py.

This script loads each MP3 file listed in the audio database table, reads its duration
using mutagen, and writes the result into a new column (audio_duration_sec). It supports
resuming from an interrupted run. Files that cannot be read (not found, corrupted) are
logged to a separate CSV for manual review.

Due to its long processing time (reading every audio file), this step is best run as a
batch job on a compute cluster (e.g. VACC) rather than locally.

INPUTS:
    - storycorps_audio_database_MMDDYYYY.csv: the audio database table from create_sc_database_tables.py
    - MOUNT: set at the top of this script to match your environment (e.g. /netfiles, /Volumes, etc.)

OUTPUTS:
    - storycorps_audio_database_MMDDYYYY_duration_added.csv: audio table with audio_duration_sec added
    - add_duration_failed_files.csv: list of files that could not be read

NOTE: all reads/writes use escapechar='\\' and quoting=csv.QUOTE_NONNUMERIC to prevent
    ...field splitting (commas in descriptions)
    ...quote corruption
    ...JSON list corruption (participant UUID lists)
    ...and special character issues

RESOURCE SETTINGS:
    - MOUNT: set to '/netfiles' (for the VACC), '/Volumes' (local Mac mount), or your mount name
    - write_freq: how often to flush results to disk (default: 10 records); increase for speed,
      decrease if you need more frequent progress saves

EXAMPLE:
    python add_audio_duration.py
    # update MOUNT and audio_db_table in the __main__ block before running!

WARNINGS:
    - MOUNT must include the leading slash (e.g. '/netfiles', not 'netfiles')
    - ensure the audio database table exists before running
    - files missing from the archive will be attempted via StoryCorps ID fallback matching

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    mutagen (https://mutagen.readthedocs.io/, GPL License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""
import os
import csv
import sys
import pandas as pd

from mutagen.mp3 import MP3

FAILED_FILES = []
MOUNT = '/netfiles'

def get_file_id(given_string, no_extension=False):
    _, fname = os.path.split(given_string)

    if no_extension:
        name = fname

    else:
        name, _ = os.path.splitext(fname)

    file_id = name.split('_')[-1]

    return file_id

def get_path_using_id(fpath):
    path, fname = os.path.split(fpath)
    target_id = get_file_id(fname)

    # first, find all audio files in given directory
    print(f'   ...finding all existing audio files in expected directory location')

    contents = os.listdir(os.path.join(MOUNT, path))
    audio_files = [{get_file_id(x): x} for x in contents if '.mp3' in x and x[0] != '.']
    audio_files_by_id = {key: value for d in audio_files for key, value in d.items()}
    # NOTE: ^^ this assumes we've correctly cleaned up any ID duplicates! Only the last
    # one found of a unique ID will be saved in this dictionary

    print(f'   ..checking for SC ID match')
    found_file = audio_files_by_id.get(target_id)

    if found_file is not None:
        print(f'   ...ID match found: {found_file}, using this one!')
        return os.path.join(MOUNT, path, found_file)
    
    print(f'   ...no ID match found at this location, please review this record manually')
    return None

def attempt_get_duration(path, log_error=False):
    try:
        audio = MP3(path)
        duration = round(audio.info.length, 4)
        print(f'   ...file duration found')

        return duration
    
    except Exception as error:
        if log_error:
            print(f'ERROR: failed to load audio file | {error}')
            print(f'(noting file in output file)')
            FAILED_FILES.append(path)

        print(f'   ...file duration NOT found, noting in failed files log')
        return

def get_mp3_duration(file_path):
    """
    Get MP3 duration, trying original path first, then fallback to file ID matching.
    """
    # try exact path first
    expected_path = os.path.join(MOUNT, file_path)

    print(f'\nProcessing file {file_path}')

    if os.path.exists(expected_path):
        duration = attempt_get_duration(expected_path)

    else:
        print(f'WARNING: no file found at path in audio table!')
        print(f'   ...attempting to file match using StoryCorps ID and will try again')

        # attempt fallback path if original failed
        fallback_path = get_path_using_id(file_path)

        if fallback_path is not None:
            duration = attempt_get_duration(fallback_path, log_error=True)
    
    return duration

def check_existing_progress(output_file):
    """
    Check if output file exists and return the set of files already processed.
    """
    try:
        existing_df = pd.read_csv(output_file, escapechar='\\')
        processed_files = set(existing_df[existing_df['audio_duration_sec'].notna()]['audio_fname_path'].tolist())
        print(f'\nFound {len(processed_files)} files already processed')

        return processed_files
    
    except Exception as error:
        raise Exception(f'Error reading existing output file | {error}')

def get_files_needing_processing(ref_df, processed_files):
    """
    Return dataframe of files that don't have duration yet.
    """
    if processed_files:
        unprocessed_mask = ~ref_df['audio_fname_path'].isin(processed_files)
        unprocessed_df = ref_df[unprocessed_mask].copy()
        print(f'   ...need to process {len(unprocessed_df)} remaining files')

    else:
        unprocessed_df = ref_df.copy()
        print(f'   ...starting fresh, need to process {len(unprocessed_df)} files')
    
    return unprocessed_df

def initialize_output_file(ref_df, output_file):
    """
    Initialize the output CSV file with the complete structure if it doesn't exist.
    """
    if not os.path.exists(output_file):
        print(f'\nCreating output file: {output_file}')
        output_df = ref_df.copy()
        output_df['audio_duration_sec'] = None
        output_df.to_csv(output_file, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

        return output_df
    
    else:
        print(f'Loading existing output file: {output_file}')
        existing_df = pd.read_csv(output_file, escapechar='\\')

        return existing_df

def update_output_file_batch(output_file, updates_batch):
    """
    Update multiple rows in the output CSV file at once for efficiency.

    NOTE: updates_batch is a list of tuples: [(file_path, duration), ...]
    """
    df = pd.read_csv(output_file, escapechar='\\')
    
    # apply all updates
    for file_path, duration in updates_batch:
        mask = df['audio_fname_path'] == file_path
        if mask.any():
            df.loc[mask, 'audio_duration_sec'] = duration

        else:
            print(f'WARNING: Could not find row for {file_path} in output file')
    
    # write once after all updates
    df.to_csv(output_file, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')
    print(f'   ...batch updated {len(updates_batch)} rows in output file')

def write_failed_files_batch(corrupted_files_log, corrupted_batch):
    """
    Append corrupted files to the log file.
    """
    if not corrupted_batch:
        return
    
    # append to existing file or create new one
    file_exists = os.path.exists(corrupted_files_log)
    with open(corrupted_files_log, 'a' if file_exists else 'w') as fout:
        writer = csv.writer(fout)
        writer.writerows([[x] for x in corrupted_batch])
    
    print(f'   ...logged {len(corrupted_batch)} corrupted files')

if __name__ == '__main__':
    output_path = './'

    audio_db_table = f'{output_path}/storycorps_audio_database_MMDDYYYY.csv'  # update to match your file

    save_name = os.path.split(audio_db_table)[1].replace('.csv', '_duration_added.csv')
    output_file = os.path.join(output_path, save_name)

    failed_files_log = os.path.join(output_path, 'add_duration_failed_files.csv')
    write_freq = 10  # write output every X records

    print(f'\nBeginning process to add audio file duration to audio database table')
    print(f'   ...will be writing progress to output table every {write_freq} records')
    
    audio_df = pd.read_csv(audio_db_table, escapechar='\\')
    print(f'\nLoaded {len(audio_df)} total records from audio database table at {audio_db_table}')
    
    # initialize output file and check for existing progress
    output_df = initialize_output_file(audio_df, output_file)
    processed_files = check_existing_progress(output_file)
    
    # get files that still need processing
    unprocessed_df = get_files_needing_processing(audio_df, processed_files)
    
    if len(unprocessed_df) == 0:
        print(f'   ...all files have already been processed!')
        sys.exit()

    # process remaining files with batch updates
    updates_batch = []
    failed_batch = []
    total_files = len(unprocessed_df)
    for idx, (_, row) in enumerate(unprocessed_df.iterrows()):
        file_path = row['audio_fname_path']
        
        # add to batch updates
        duration = get_mp3_duration(file_path)
        updates_batch.append((file_path, duration))
        
        # also add to corrupted batch, if applicable
        if duration is None:
            current_count = len(FAILED_FILES)
            updated_list = FAILED_FILES[current_count:]
            failed_batch.extend(updated_list)
        
        # write batches when we reach the frequency threshold or at the end
        if (idx + 1) % write_freq == 0 or (idx + 1) == total_files:
            print(f'Writing processed batch to output files')

            update_output_file_batch(output_file, updates_batch)
            write_failed_files_batch(failed_files_log, failed_batch)
            
            # clear batches
            updates_batch = []
            failed_batch = []

            # log progress
            print(f'\n ~~~~ Progress: {idx + 1}/{total_files} files completed ~~~~')
            
    print(f'\nProcessing complete!')

    if FAILED_FILES:
        print(f'   Total failed files: {len(FAILED_FILES)}')
        print(f'   Failed files written to {failed_files_log}')

    else:
        print(f'   ...all files processed successfully')