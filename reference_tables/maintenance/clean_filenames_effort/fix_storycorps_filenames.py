"""
Renames StoryCorps audio and transcript files that contain non-ASCII characters
(e.g. curly quotes, accented characters, other Unicode) by applying unidecode normalization.

MAINTENANCE UTILITY — run after verify_all_existing_transcript_files.py identifies
name_mismatch records, or after collect_all_current_audio.py surfaces audio files
with names requiring normalization.

Processes records one by one and appends results to a CSV log immediately, so the script
can be safely interrupted and resumed without re-processing already-renamed files.

Supports two modes (set via ftype in __main__):
    - 'audio': renames MP3 files using the cleaned name from the input CSV
    - 'transcript': renames all 3 transcript file types (_wordlevel_transcript.csv,
      _diarized_transcript.txt, _speaker_embeddings.csv) using unidecode

INPUTS:
    - input_csv (CSV of files to fix; see mode notes above for required columns)
      ...for 'transcript' mode: output of verify_all_existing_transcript_files.py
      ...for 'audio' mode: output of collect_all_current_audio.py with audio_name_cleaned column
    - MOUNT: set at top of script to match your environment (e.g. netfiles, Volumes, etc.)

OUTPUTS:
    - output_csv: per-file rename log with columns: name_stem, path, existing_name,
      new_name, rename_successful, error

EXAMPLE:
    python fix_storycorps_filenames.py
    # Update parent_dir, input_csv, output_csv, and ftype in the __main__ block before running

WARNINGS:
    - this script modifies files on disk; test on a small subset first
    - ALL_AUDIO_PATH and ALL_TRANSCRIPTS_PATH must match your mount configuration
    - for 'transcript' mode, only files with name_mismatch status are processed

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    unidecode (https://pypi.org/project/Unidecode/, GPL License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import os
import csv
import sys
import pandas as pd

from unidecode import unidecode

MOUNT = 'netfiles'
ALL_AUDIO_PATH = f'/{MOUNT}/storycorps_archive/audio/all_audio'
ALL_TRANSCRIPTS_PATH = f'/{MOUNT}/storycorps_archive/diarized_transcripts/whisperx-v20250711/all_transcripts'

# file type configurations: (column_prefix, extension)
AUDIO_FILE_TYPES = {
    'audio_file': {
        'suffix': None,
        'extension': '.mp3'
    }
}
XSCRIPT_FILE_TYPES = {
    'speaker_embeddings': {
        'suffix': '_speaker_embeddings',
        'extension': '.csv'
    },
    'wordlevel_transcript': {
        'suffix': '_wordlevel_transcript',
        'extension': '.csv'
    },
    'diarized_transcript': {
        'suffix': '_diarized_transcript',
        'extension': '.txt'
    }
}

def create_fixed_filename(existing_filename, audio_file_name_stem, file_type_config):
    """
    Create fixed filename string by removing non-ASCII characters using unidecode.
    
    Parameters:
        existing_filename (str) - the current filename with potential non-ASCII chars
        audio_file_name_stem (str) - the expected stem from audio_file_name (without .mp3)
        file_type_config (dict) - dictionary with 'suffix' and 'extension' for this file type
    
    Returns:
        Corrected filename with suffix and extension
    """
    # remove the suffix and extension from existing filename to get the stem
    suffix = file_type_config['suffix']
    extension = file_type_config['extension']

    # strip suffix and extension
    if existing_filename.endswith(suffix + extension):
        existing_stem = existing_filename[:-len(suffix + extension)]

    else:
        # handle case where extension might not match expected
        existing_stem = existing_filename.rsplit('_', 2)[0] if '_' in existing_filename else existing_filename.split('.')[0]

    # apply unidecode to fix non-ASCII characters and curly quotes
    fixed_stem = unidecode(existing_stem)

    # verify the fixed stem matches the expected audio file name stem
    if fixed_stem != audio_file_name_stem:
        raise ValueError(f"Fixed stem '{fixed_stem}' does not match expected stem '{audio_file_name_stem}'")

    # build the corrected full filename
    fixed_filename = fixed_stem + suffix + extension

    return fixed_filename

def remove_mount_from_path(path_str):
    # remove mount-specific part of path
    return path_str.replace(f'/{MOUNT}/', '')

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

    path, _ = os.path.split(name_path)
    alphabet_assignment = path.split(all_audio_parent_path)[1]
    
    return alphabet_assignment

def process_record(ftype, row, parent_dir, file_types):
    """
    Process a single record, checking and fixing all file types.
    
    Parameters:
        ftype (str) - "audio" or "transcript"
        row (pd.Series) - row containing file information
        parent_dir (str) - parent directory path
        file_types (dict) - file type configurations
    
    Returns:
        List of result dictionaries (one per file type processed)
    """
    results = []

    # get the audio file name stem (remove .mp3 extension)
    audio_file_name = row['audio_file_name'] if ftype == "transcript" else row["audio_name"]
    if pd.isna(audio_file_name) or audio_file_name == '':
        return results

    audio_file_name_stem = row['audio_file_name_stem']
    directory_assignment = row['directory_assignment'] if ftype == "transcript" else get_dir_assignment(row["audio_name_path"])

    if pd.isna(directory_assignment) or directory_assignment == '':
        print(f'WARNING: no directory assignment provided for {audio_file_name}')
        print('   ...using parent directory alone')
        file_location = parent_dir

    else:
        file_location = os.path.join(parent_dir, directory_assignment.strip('/'))
        # ^^ must strip leading / from directory assignment or else os.path.join will not work

    # process each file type
    for file_type_name, file_type_config in file_types.items():
        if file_type_name == "audio_file":
            status_col = None
            existing_name_col = "audio_name"
            existing_name = row[existing_name_col]

        else:
            status_col = f"{file_type_name}_status"
            existing_name_col = f"{file_type_name}_existing_name"
            existing_name = row[existing_name_col]

        if pd.isna(existing_name) or existing_name == '':
            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'rename_successful': 0,
                'error': 'No existing filename provided in CSV'
            })
            continue

        # don't proceed if this file type does not have name_mismatch status (for transcripts only)
        if status_col is not None and [status_col] != 'name_mismatch':
            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'rename_successful': 0,
                'error': 'File type does not have name_mismatch status'
            })
            continue

        # don't proceed if the expected name and the current name match
        if audio_file_name_stem == existing_name.split(f'_{file_type_name}')[0]:
            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'rename_successful': 0,
                'error': 'Expected name and current name match! No need to fix.'
            })
            continue

        # check if file exists
        existing_path = os.path.join(file_location, existing_name)
        if not os.path.exists(existing_path):
            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'rename_successful': 0,
                'error': f'File to fix does not exist at path: {existing_path}'
            })
            continue

        # *** run the fix ***
        try:
            # generate fixed filename, if cleaning transcripts
            # for audio files, we already have that available in our target table
            if ftype == "transcript":
                fixed_filename = create_fixed_filename(existing_name, audio_file_name_stem, file_type_config)
            else:
                fixed_filename = row.audio_name_cleaned
            
            # attempt rename
            new_path = os.path.join(file_location, fixed_filename)
            os.rename(existing_path, new_path)

            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'new_name': fixed_filename,
                'rename_successful': 1,
                'error': 'N/A'
            })

        except (OSError, ValueError) as error:
            results.append({
                'name_stem': audio_file_name_stem,
                'path': file_location,
                'existing_name': existing_name,
                'rename_successful': 0,
                'error': str(error)
            })

    return results

def get_already_processed_records(output_csv):
    """
    Check which records have already been processed by reading the output CSV.
    
    Parameters:
        output_csv (str) - path to the output CSV file
    
    Returns:
        set - set of name_stems that have already been processed
    """
    if not os.path.exists(output_csv):
        return set()
    
    try:
        df = pd.read_csv(output_csv)
        # get unique name_stems that have been processed
        processed = set(df['name_stem'].unique())
        return processed

    except (FileNotFoundError, pd.errors.EmptyDataError, KeyError) as error:
        print(f'Warning: Could not read existing output file: {error}')
        return set()

def append_results_to_csv(results, output_csv, write_header=True):
    """
    Append results to the output CSV file incrementally.
    
    Parameters:
        results (list) - list of result dictionaries to append
        output_csv (str) - path to the output CSV file
        write_header (bool) - whether to write the header row
    """
    if not results:
        return
    
    fieldnames = ['name_stem', 'path', 'existing_name', 'new_name', 'rename_successful', 'error']
    
    mode = 'w' if write_header else 'a'
    
    with open(output_csv, mode, newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        if write_header:
            writer.writeheader()
        
        for result in results:
            # ensure all fields exist
            for field in fieldnames:
                if field not in result:
                    result[field] = ''
            
            writer.writerow(result)


def main(parent_dir, input_csv, output_csv, ftype):
    """
    Main function to process all records and generate output CSV.
    Supports resuming from interruption by checking already processed records.
    
    Parameters:
        parent_dir (str) - parent directory containing the files to rename
        input_csv (str) - path to the input CSV with files to fix
        output_csv (str) - path to the output CSV for results
    """
    # safety check
    if ftype not in ['audio', 'transcript']:
        print(f'ERROR: run arg "ftype" must be either "audio" or "transcript"')
        sys.exit()

    print(f'\nReading input CSV: {input_csv}')
    df = pd.read_csv(input_csv)
    
    # check which records have already been processed
    print('\nChecking for already processed records')
    already_processed = get_already_processed_records(output_csv)
    
    if already_processed:
        print(f'Found {len(already_processed)} already processed name_stems')
        print('   ...will skip these and continue with remaining records')

    else:
        print('   ...no existing output found, starting fresh')
        # write header if starting fresh
        append_results_to_csv([], output_csv, write_header=True)
    
    # filter out already processed records
    fname_column = "audio_file_name" if ftype == 'transcript' else "audio_name"
    df['audio_file_name_stem'] = df[fname_column].apply(
        lambda x: os.path.splitext(x)[0] if pd.notna(x) and x != '' else ''
    )
    df_to_process = df[~df['audio_file_name_stem'].isin(already_processed)]

    total_records = len(df)
    records_to_process = len(df_to_process)
    records_already_done = total_records - records_to_process

    print(f'\nTotal records: {total_records}')
    print(f'Already processed: {records_already_done}')
    print(f'Remaining to process: {records_to_process}\n')

    if records_to_process == 0:
        print('All records have been processed!')
        return

    # process each record and save incrementally
    failed_renames = 0
    successful_renames = 0
    total_files_processed = 0
    for idx, (_, row) in enumerate(df_to_process.iterrows(), 1):
        # process this record
        file_types = XSCRIPT_FILE_TYPES if ftype == 'transcript' else AUDIO_FILE_TYPES
        record_results = process_record(ftype, row, parent_dir, file_types)

        # append results immediately to CSV
        append_results_to_csv(record_results, output_csv, write_header=False)

        # update counters
        total_files_processed += len(record_results)
        successful_renames += sum(1 for r in record_results if r['rename_successful'] == 1)
        failed_renames += sum(1 for r in record_results if r['rename_successful'] == 0)

        # print progress every 5 records
        if idx % 5 == 0 or idx == records_to_process:
            print(f'Progress: {idx}/{records_to_process} records | '
                  f'Files: {total_files_processed} | '
                  f'Success: {successful_renames} | '
                  f'Failed: {failed_renames}')

    print(f'\nCompleted! Processed {total_files_processed} files from {records_to_process} records.')
    print(f'  Successful renames: {successful_renames}')
    print(f'  Failed renames: {failed_renames}')

    print(f'\nResults saved to: {output_csv}')


if __name__ == '__main__':
    ### Transcripts Cleanup
    # parent_dir = f'/{MOUNT}/storycorps_archive/diarized_transcripts/whisperx-v20250711/all_transcripts'
    # input_csv = 'to_fix_rename_only_records.csv'
    # output_csv = 'xscript_file_rename_results.csv'

    ### Audio Cleanup
    parent_dir = f'/{MOUNT}/storycorps_archive/audio/all_audio'
    input_csv = 'audio_names_to_clean_MMDDYYYY.csv'  # update to match your file
    output_csv = 'audio_file_rename_results.csv'

    main(parent_dir, input_csv, output_csv, ftype='audio')

