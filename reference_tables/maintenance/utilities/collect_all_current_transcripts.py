"""
Collects all currently-existing transcript files in the StoryCorps archive transcripts directory.

MAINTENANCE UTILITY — run before organize_all_transcripts_table.py to generate an up-to-date
list of all transcript files. The output is consumed by organize_all_transcripts_table.py and
(indirectly) by verify_all_existing_transcript_files.py.

Finds all non-hidden files recursively in the given directory. By default collects all file
types; pass a list to filter_extensions to restrict by extension.

We use "transcript files" to mean the 3 output files per audio input produced by our
transcription and diarization pipeline:
    - {name}_wordlevel_transcript.csv
    - {name}_diarized_transcript.txt
    - {name}_speaker_embeddings.csv

This script can also serve as a general-purpose recursive file finder for any directory.

INPUTS:
    - directory (path to the transcripts directory; update in the __main__ block)

OUTPUTS:
    - all_transcripts_MMDDYYYY.csv (single-column CSV with absolute paths to all transcript files found

EXAMPLE:
    python collect_all_current_transcripts.py
    # update 'directory' in the __main__ block before running

WARNINGS:
    - update 'directory' in the __main__ block to point to your transcripts directory
      NOTE: hidden files and hidden directories (names starting with '.') are excluded automatically

DEPENDENCIES:
    None

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import os
import csv

from pathlib import Path
from datetime import datetime


def collect_all_file_paths(top_level_dir, filter_extensions=None):
    """
    Collect all file paths from the directory structure.
    Returns absolute paths to all non-hidden files.
    
    Parameters:
        top_level_dir (str) - the directory to search recursively
        filter_extensions (list) - (optional) list of extensions to filter by 
                                    (e.g., ['.csv', '.txt'])
                                    if None, returns ALL files regardless of extension.
    """
    print(f'\nCollecting all file paths in {top_level_dir}...')
    
    # use Path for efficient parsing
    top_path = Path(top_level_dir).resolve()
    
    # prepare extension filter if provided
    acceptable_exts = None
    if filter_extensions:
        acceptable_exts = set(ext.lower() for ext in filter_extensions)
        print(f'Filtering for extensions: {filter_extensions}')

    else:
        print('No extension filter - collecting ALL files')
    
    # single os.walk call is much more efficient than multiple calls
    all_file_paths = []
    for root, dirs, files in os.walk(top_path):
        # skip hidden directories (modify dirs in-place to prevent os.walk from descending)
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        
        for filename in files:
            # skip hidden files
            if filename.startswith('.'):
                continue
            
            # if filtering by extension, check it
            if acceptable_exts is not None:
                if Path(filename).suffix.lower() not in acceptable_exts:
                    continue
            
            full_path = os.path.join(root, filename)
            all_file_paths.append(full_path)
    
    print(f'Done! {len(all_file_paths)} file paths found recursively in {top_level_dir}')
    return all_file_paths


if __name__ == "__main__":
    directory = '/your/path/to/transcripts'  # update to your transcripts directory

    CURRENT_DATE = datetime.now().strftime("%m%d%Y")
    output_filename = f'all_transcripts_{CURRENT_DATE}.csv'

    all_filepaths = collect_all_file_paths(directory)
    
    print(f'Writing {len(all_filepaths)} file paths to {output_filename}...')
    
    with open(output_filename, 'w', newline='', encoding='utf-8') as fout:
        writer = csv.writer(fout)
        writer.writerow(['file_path'])
        writer.writerows([[path] for path in all_filepaths])
    
    print(f'Complete! File paths saved to {output_filename}')
