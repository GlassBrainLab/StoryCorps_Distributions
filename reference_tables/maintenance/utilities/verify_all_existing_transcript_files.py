"""
Verifies that all transcript files referenced in the audio database table exist and are at
the correct paths.

MAINTENANCE UTILITY — run after creating the reference tables or on an existing audio
table to audit transcript file placement. This script is now largely superseded by the
transcript verification logic built into create_sc_database_tables.py, but remains available
for standalone re-verification of already-created tables.

For each record in the audio database, checks all three transcript file types
(speaker_embeddings, wordlevel_transcript, diarized_transcript) against the existing
transcripts table (from organize_all_transcripts_table.py). Reports status as:
    'ok', 'missing', 'path_mismatch', 'name_mismatch', or 'not_required'

INPUTS:
    - storycorps_audio_database_MMDDYYYY.csv (audio database table)
    - all_transcripts_MMDDYYYY_ftype_separated.csv (existing transcripts table from
    organize_all_transcripts_table.py)

OUTPUTS:
    - all_xscripts_validation_results_MMDDYYYY.csv (per-record validation results with
      status columns for each file type and an overall_status column)
    - all_xscripts_validation_summary_MMDDYYYY.csv (aggregate counts by status)

NOTE: all reads/writes use escapechar='\\' and quoting=csv.QUOTE_NONNUMERIC to prevent
    ...field splitting (commas in descriptions)
    ...quote corruption
    ...JSON list corruption (participant UUID lists)
    ...and special character issues

EXAMPLE:
    python verify_all_existing_transcript_files.py
    # update audio_db_table and existing_files_table in the __main__ block before running

WARNINGS:
    - requires the _ftype_separated.csv output from organize_all_transcripts_table.py
    - path mismatch records may indicate files moved or incorrectly placed; review manually

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    unidecode (https://pypi.org/project/Unidecode/, GPL License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import os
import csv
import pandas as pd

from unidecode import unidecode

def get_overall_status(row):
        statuses = [
            row['speaker_embeddings_status'],
            row['wordlevel_transcript_status'],
            row['diarized_transcript_status']
        ]
        
        # remove 'not_required' and 'not_expected' for overall assessment
        statuses = [s for s in statuses if s not in ['not_required', 'not_expected']]
        
        if not statuses:
            return 'no_files_required'
        
        elif all(s == 'ok' for s in statuses):
            return 'all_ok'
        
        elif any(s == 'missing' for s in statuses):
            return 'ids_w_at_least_1_file_missing'
        
        elif any(s == 'path_mismatch' for s in statuses):
            return 'ids_w_at_least_1_path_mismatch'
        
        elif any(s == 'name_mismatch' for s in statuses):
            return 'ids_w_at_least_1_name_mismatch'
        
        else:
            return 'issues_manually_review'

def validate_file_paths(existing_files_df, audio_db):
    """
    Validate that expected files exist and are in the correct locations.
    
    Parameters:
        existing_files_df (DataFrame) - table of all currently existing files
                                         with columns: 
                                            'file_id'
                                            'speaker_embeddings' 
                                            'wordlevel_transcript'
                                            'diarized_transcript'
    
        audio_db (DataFrame) - audio database table
                                        with columns (among others): 
                                            'file_id'
                                            'speaker_embeddings_path'
                                            'word_lvl_transcript_path'
                                            'speaker_lvl_transcript_path'
    
    Returns:
        a DataFrame for results w/ columns:
            file_id
            speaker_embeddings_exists, speaker_embeddings_path_match, speaker_embeddings_status
            wordlevel_transcript_exists, wordlevel_transcript_path_match, wordlevel_transcript_status  
            diarized_transcript_exists, diarized_transcript_path_match, diarized_transcript_status
            overall_status
    """
    result = audio_db.copy()
    
    # create a dictionary from existing files for fast lookup
    existing_dict = existing_files_df.set_index('file_id').to_dict('index')
    
    # initialize result columns
    file_types = [
        ('speaker_embeddings', 'speaker_embeddings_path'),
        ('wordlevel_transcript', 'word_lvl_transcript_path'), 
        ('diarized_transcript', 'speaker_lvl_transcript_path')
    ]
    
    # initialize all validation columns
    for existing_col, expected_col in file_types:
        result[f'{existing_col}_exists'] = False
        result[f'{existing_col}_status'] = 'not_expected'
        result[f'{existing_col}_review_for_move'] = False
        result[f'{existing_col}_existing_path'] = None
        result[f'{existing_col}_existing_name'] = None
    
    result['overall_status'] = 'Unknown'
    
    # run process for every file ID
    for idx, row in result.iterrows():
        file_id = row['file_id']

        print(f'Verifying transcript files for StoryCorps file ID {file_id}')
        
        # check if this file_id exists in the existing files table
        if file_id not in existing_dict.keys():
            for existing_col, expected_col in file_types:
                expected_path = row.get(expected_col)
                if not (pd.isna(expected_path) or expected_path is None or expected_path == ''):
                    result.loc[idx, f'{existing_col}_status'] = 'missing'

                else:
                    result.loc[idx, f'{existing_col}_status'] = 'not_required'

            continue

        # file ID exists, now let's look at individual files for this ID
        existing_row = existing_dict[file_id]
        for existing_col, expected_col in file_types:
            expected_path = row.get(expected_col)
            existing_path = existing_row.get(existing_col)
            
            # skip if no expected path (not required for this file_id)
            if pd.isna(expected_path) or expected_path is None or expected_path == '':
                result.loc[idx, f'{existing_col}_status'] = 'not_required'
                continue
            
            # check if file exists
            file_exists = not (pd.isna(existing_path) or existing_path is None or existing_path == '')
            result.loc[idx, f'{existing_col}_exists'] = file_exists
            
            if file_exists:
                existing_path_only, existing_name = os.path.split(existing_path)
                expected_path_only, expected_name = os.path.split(expected_path)

                names_match_wout_unidecode = existing_name == expected_name
                names_match = unidecode(existing_name) == unidecode(expected_name)
                paths_match = existing_path_only == expected_path_only

                if not paths_match:
                    result.loc[idx, f'{existing_col}_status'] = "path_mismatch"

                    #  a case where, likely, the existing file should be moved
                    # (newline character caused mismatch in name but also incorrect file placement)
                    if not names_match:
                        print(
                            f'WARNING: existing path {existing_path_only} and {expected_path_only} do not match for {expected_name}!',
                            f'\nAND existing name {existing_name} and {expected_name} do not match either',
                            f'\nReview this record for potential manual move of existing file'
                        )
                        result.loc[idx, f'{existing_col}_review_for_move'] = True
                        result.loc[idx, f'{existing_col}_existing_path'] = existing_path

                    # paths don't match, but names do so we just got the expected/calculated path wrong
                    # so update it to the path where we found it
                    else:
                        print(
                            f'WARNING: existing path {existing_path_only} and {expected_path_only} do not match for {expected_name}!'
                            f'\n   ...updating table to set expected path to existing one'
                            f'\n   ...(if existing location is not correct, we can fix that later)'
                        )
                        # make sure when we save the existing path, we clean the file name too
                        result.loc[idx, expected_col] = unidecode(existing_path)
                        result.loc[idx, f'{existing_col}_status'] = "ok"  # change this one to OK now

                else:
                    # happy path, both paths and names match exactly
                    if names_match:
                        if names_match_wout_unidecode:
                            result.loc[idx, f'{existing_col}_status'] = 'ok'

                        else:
                            # we have a unicode difference in names! 
                            # (e.g. accents, carriage returns, non-ascii characters)
                            # we clean the database name so it must be in the existing file
                            print(
                                f'WARNING: existing name {existing_name} and {expected_name} do not'
                                f'match w/out unidecode, please review for non-ascii characters!'
                            )
                            result.loc[idx, f'{existing_col}_status'] = "name_mismatch"
                            result.loc[idx, f'{existing_col}_existing_name'] = existing_name

                    # path matches but name does not match, even ignoring non-ascii characters
                    # (this is caused exclusively by carriage returns, that I've seen so far -- 
                    # we get the path right in this case because of location of \n)
                    else:
                        print(
                            f'WARNING: existing name {existing_name} and {expected_name} do not match',
                            f'likely due to carriage return character. Please manually review and edit.'
                        )
                        result.loc[idx, f'{existing_col}_status'] = "name_mismatch"
                        result.loc[idx, f'{existing_col}_existing_name'] = existing_name

            else:
                result.loc[idx, f'{existing_col}_status'] = 'missing'

    result['overall_status'] = result.apply(get_overall_status, axis=1)
    
    return result

def get_validation_summary(validation_df):
    """
    Get a summary of validation results.
    
    Parameters:
        validation_df (DataFrame) - output from validate_file_paths function
        
    Returns:
        Summary statistics of validation results
    """
    # overall status counts
    summary = {}
    summary['overall_status_counts'] = validation_df['overall_status'].value_counts().to_dict()
    
    # individual file type summaries
    file_types = ['speaker_embeddings', 'wordlevel_transcript', 'diarized_transcript']
    
    for file_type in file_types:
        status_col = f'{file_type}_status'
        if status_col in validation_df.columns:
            summary[f'{file_type}_status_counts'] = validation_df[status_col].value_counts().to_dict()
    
    # Calculate total missing and wrong path counts
    total_missing_files = 0
    total_wrong_path_files = 0
    
    for file_type in file_types:
        status_counts = summary.get(f'{file_type}_status_counts', {})
        total_missing_files += status_counts.get('missing', 0)
        total_wrong_path_files += status_counts.get('wrong_path', 0)
    
    summary['total_missing_files'] = total_missing_files
    summary['total_wrong_path_files'] = total_wrong_path_files
    
    return summary


if __name__ == "__main__":
    print(f'\nBeginning transcript files verification process')

    audio_db_table = 'storycorps_audio_database_MMDDYYYY.csv'  # update to match your file
    audio_df = pd.read_csv(audio_db_table, escapechar='\\')

    existing_files_table = 'all_transcripts_MMDDYYYY_ftype_separated.csv'  # update to match your file
    existing_files_df = pd.read_csv(existing_files_table, escapechar='\\')

    validation_results = validate_file_paths(existing_files_df, audio_df)
    validation_results.to_csv('all_xscripts_validation_results_MMDDYYYY.csv', index=False, encoding='utf-8', quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

    summary = get_validation_summary(validation_results)
    df = pd.DataFrame(summary)
    df.to_csv('all_xscripts_validation_summary_MMDDYYYY.csv', index=False, encoding='utf-8', quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

    print("Validation Results:")
    print(validation_results)
    print("\nSummary:")
    for key, value in summary.items():
        print(f"{key}: {value}")

    print(f'\nDone!')