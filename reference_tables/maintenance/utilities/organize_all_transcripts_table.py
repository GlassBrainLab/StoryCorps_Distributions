"""
Reorganizes the flat transcript file list (from collect_all_current_transcripts.py) into a
table with one row per StoryCorps file ID and separate columns for each transcript file type.

MAINTENANCE UTILITY — run after collect_all_current_transcripts.py and before
verify_all_existing_transcript_files.py.

The transcription pipeline produces 3 output files per audio file:
    - _wordlevel_transcript.csv
    - _diarized_transcript.txt
    - _speaker_embeddings.csv

This script groups those three files by their shared StoryCorps file ID, producing
a wide-format table suitable for path verification.

INPUTS:
    - all_transcripts_MMDDYYYY.csv (flat list of all transcript file paths, output from
      collect_all_current_transcripts.py)

OUTPUTS:
    - all_transcripts_MMDDYYYY_ftype_separated.csv (one row per file ID with columns:
        file_id, speaker_embeddings, wordlevel_transcript, diarized_transcript)

EXAMPLE:
    python organize_all_transcripts_table.py
    # update f in the __main__ block to match your file from collect_all_current_transcripts.py

WARNINGS:
    - files that do not match one of the three expected suffix patterns are silently skipped
    - the mount prefix is stripped from paths using the MOUNT variable at the top of the script;
      update MOUNT to match your environment before running

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import pandas as pd

MOUNT = 'netfiles'
# MOUNT = 'Volumes'

def refactor_file_paths_by_id(df, path_column=None):
    """
    Refactor a DataFrame with file paths into separate columns by file type, grouped by file ID.
    
    Creates DataFrame with columns: 
        'file_id'
        'speaker_embeddings'
        'wordlevel_transcript'
        'diarized_transcript'
    """
    # extract the file paths
    if path_column is None:
        path_column = df.columns[0]

    paths = df[path_column].astype(str)
    
    # define suffixes to remove
    suffixes = ['_speaker_embeddings.csv', '_wordlevel_transcript.csv', '_diarized_transcript.txt']
    
    # extract file IDs by removing suffixes and taking last underscore-separated part
    file_ids = []
    file_types = []
    original_paths = []
    for path in paths:
        file_id = None
        file_type = None
        
        # check which suffix this file has and remove it
        for suffix in suffixes:
            if path.endswith(suffix):
                # remove the suffix to get the base filename
                base_name = path[:-len(suffix)]
                
                # extract file ID as the last underscore-separated component
                file_id = base_name.split('_')[-1]
                
                # determine file type
                if suffix == '_speaker_embeddings.csv':
                    file_type = 'speaker_embeddings'

                elif suffix == '_wordlevel_transcript.csv':
                    file_type = 'wordlevel_transcript'

                elif suffix == '_diarized_transcript.txt':
                    file_type = 'diarized_transcript'

                break
        
        # only include files that match our expected patterns
        if file_id is not None and file_type is not None:
            file_ids.append(file_id)
            file_types.append(file_type)
            original_paths.append(path)
    
    # create a working DataFrame
    tmp_df = pd.DataFrame({
        'file_id': file_ids,
        'file_type': file_types,
        'path': original_paths
    })
    
    # create the result DataFrame with unique file IDs
    unique_ids = tmp_df['file_id'].unique()
    result = pd.DataFrame({
        'file_id': unique_ids,
        'speaker_embeddings': None,
        'wordlevel_transcript': None,
        'diarized_transcript': None
    })
    
    # fill in the paths for each file type using vectorized operations
    for file_type in ['speaker_embeddings', 'wordlevel_transcript', 'diarized_transcript']:
        type_data = tmp_df[tmp_df['file_type'] == file_type]
        if not type_data.empty:
            # create a mapping from file_id to path for this file type
            id_to_path = type_data.set_index('file_id')['path'].to_dict()

            # map the paths to the result DataFrame
            result[file_type] = result['file_id'].map(id_to_path)
    
    # sort by file_id for consistent output
    result = result.sort_values('file_id').reset_index(drop=True)
    
    return result

if __name__ == "__main__":
    # update this to your output file from collect_all_current_transcripts.py
    f = 'all_transcripts_MMDDYYYY.csv'

    df = pd.read_csv(f)

    # strip the mount prefix from paths so they are relative (update 'netfiles' if your mount differs)
    df['file_path'] = df.file_path.apply(lambda path: path.replace(f'/{MOUNT}/', ''))

    result = refactor_file_paths_by_id(df, 'file_path')

    result.to_csv(f.replace('.csv', '_ftype_separated.csv'), index=False)
