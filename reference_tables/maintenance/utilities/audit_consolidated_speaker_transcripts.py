"""
Audits which word-level transcripts are missing their consolidated speaker (combined_speakers) versions.

MAINTENANCE UTILITY — run after the speaker consolidation step of the transcription pipeline
to identify any sessions still missing combined_speakers output.

Collects all original word-level transcript files from one directory and all
combined_speakers word-level transcript files from a second directory, then compares
them to identify originals that have no consolidated version.

Outputs a summary report with:
    - total original word-level transcripts found
    - total combined_speakers versions found
    - number and list of missing combined_speakers versions
    - optionally saves the missing list to a CSV

INPUTS:
    --original_transcripts_dir (path to directory containing original word-level transcripts)
    --combined_speakers_dir (path to directory containing combined_speakers word-level transcripts)
    --output_dir (optional) (directory to save missing files CSV; defaults to current directory)
    --save_csv (if set, saves the list of missing files to a CSV)

OUTPUTS:
    - console summary report
    - {output_dir}/missing_combined_speakers_MMDDYYYY.csv (if --save_csv is set)

EXAMPLE:
    python audit_consolidated_speaker_transcripts.py \\
        --original_transcripts_dir /path/to/all_transcripts \\
        --combined_speakers_dir /path/to/combined_speakers \\
        --save_csv

WARNINGS:
    - both directories must be accessible before running
    - only files matching the '_wordlevel_transcript.csv' pattern are compared

DEPENDENCIES:
    None

NOTE: this was drafted by Cursor + Claude Sonnet 4.5 and then finished by the author
(relied on Claude especially for refactoring iterative code to optimize speed and for caching)

Author: kirsten.bonson@uvm.edu
"""

import os
import csv
import argparse
from pathlib import Path
from datetime import datetime

parser = argparse.ArgumentParser(
    description='Audit which word-level transcripts are missing combined_speakers versions'
)
parser.add_argument(
    '--original_transcripts_dir',
    required=True,
    help='Path to directory containing original word-level transcripts'
)
parser.add_argument(
    '--combined_speakers_dir',
    required=True,
    help='Path to directory containing combined_speakers word-level transcripts'
)
parser.add_argument(
    '--no-cache',
    action='store_true',
    help='Disable caching (will not save or load from cache files)'
)
parser.add_argument(
    '--force-recollect',
    action='store_true',
    help='Force recollection even if cache files exist'
)
parser.add_argument(
    '--cache-dir',
    default='.',
    help='Directory to store cache and output files (default: current directory)'
)


def collect_wordlevel_transcripts(top_level_dir, pattern_suffix):
    """
    Efficiently collect word-level transcript files using glob pattern matching.
    Uses Path.rglob() which is optimized for pattern-based file discovery.
    
    Parameters:
        top_level_dir (str) - the directory to search recursively
        pattern_suffix (str) - the specific filename suffix to match 
                              (e.g., "_wordlevel_transcript.csv")
    
    Returns:
        list - list of absolute file paths matching the pattern
    """
    print(f'\nCollecting files matching pattern "*{pattern_suffix}" in {top_level_dir}...')
    
    top_path = Path(top_level_dir).resolve()
    
    # use rglob with wildcard pattern - more efficient than filtering every file
    glob_pattern = f'*{pattern_suffix}'
    
    all_file_paths = []
    file_count = 0
    
    for filepath in top_path.rglob(glob_pattern):
        # skip hidden files and ensure it's a file not a directory
        if not filepath.name.startswith('.') and filepath.is_file():
            all_file_paths.append(str(filepath))
            file_count += 1
            
            # progress indicator for large directories
            if file_count % 5000 == 0:
                print(f'  ... {file_count} files found so far ...')
    
    print(f'Done! {len(all_file_paths)} file paths found recursively in {top_level_dir}')

    return all_file_paths

def save_file_list_to_cache(file_paths, cache_filename):
    """
    Save a list of file paths to a CSV cache file.
    
    Parameters:
        file_paths (list) - list of file paths to save
        cache_filename (str) - name of cache file to create
    """
    print(f'  Saving {len(file_paths)} paths to cache: {cache_filename}')
    
    with open(cache_filename, 'w', newline='', encoding='utf-8') as fout:
        writer = csv.writer(fout)
        writer.writerow(['file_path'])
        writer.writerows([[path] for path in file_paths])
    
    print(f'     ...cache saved!')


def load_file_list_from_cache(cache_filename):
    """
    Load a list of file paths from a CSV cache file.
    
    Parameters:
        cache_filename (str) - name of cache file to read
    
    Returns:
        list - list of file paths from cache
    """
    print(f'  Loading paths from cache: {cache_filename}')
    
    file_paths = []
    with open(cache_filename, 'r', encoding='utf-8') as fin:
        reader = csv.reader(fin)
        next(reader)  # skip header
        for row in reader:
            if row:  # skip empty rows
                file_paths.append(row[0])
    
    print(f'  Loaded {len(file_paths)} paths from cache!')

    return file_paths


def extract_base_identifier(filepath, pattern_to_remove):
    """
    Extract a base identifier from a filepath by removing a specific pattern.
    
    For example:
        filepath: "/path/to/file_12345_wordlevel_transcript.csv"
        pattern_to_remove: "_wordlevel_transcript.csv"
        returns: "file_12345"
    
    Parameters:
        filepath (str) - full path to file
        pattern_to_remove (str) - the suffix pattern to remove from filename
    
    Returns:
        str - the base identifier for matching
    """
    filename = Path(filepath).name
    
    if pattern_to_remove in filename:
        base_id = filename.replace(pattern_to_remove, '')
        return base_id
    
    return None

def audit_transcripts(
    original_dir,
    combined_speakers_dir, 
    original_pattern: str = "_wordlevel_transcript.csv",
    combined_pattern: str = "_combined_speakers_wordlevel_transcript.csv",
    use_cache: bool = True,
    cache_dir: str = '.',
    force_recollect: bool = False
    ):
    """
    Audit which original word-level transcripts are missing combined_speakers versions.
    
    Parameters:
        original_dir (str) - directory containing original word-level transcripts
        combined_speakers_dir (str) - directory containing combined_speakers versions
        original_pattern (str) - filename pattern for original transcripts
        combined_pattern (str) - filename pattern for combined_speakers transcripts
        use_cache (bool) - if True, will save/load from cache files
        cache_dir (str) - directory to save/load cache files
        force_recollect (bool) - if True, ignores cache and recollects all files
    
    Returns:
        dict with keys:
            - 'original_files': list of original transcript file paths
            - 'combined_files': list of combined_speakers transcript file paths
            - 'original_ids': set of base identifiers from originals
            - 'combined_ids': set of base identifiers from combined_speakers
            - 'missing_ids': set of identifiers missing combined_speakers versions
            - 'missing_files': list of original file paths that are missing combined versions
    """
    print(f"\nBeginning consolidated speaker transcript audit")
    print(f"Cache enabled: {use_cache}, Force recollect: {force_recollect}")
    
    # define cache filenames
    CURRENT_DATE = datetime.now().strftime("%m%d%Y")
    original_cache = os.path.join(cache_dir, f'cache_original_transcripts_{CURRENT_DATE}.csv')
    combined_cache = os.path.join(cache_dir, f'cache_combined_speakers_{CURRENT_DATE}.csv')
    
    # collect original word-level transcripts
    print(f"\nStep 1: Collecting original word-level transcripts")
    
    if use_cache and not force_recollect and os.path.exists(original_cache):
        print(f"  Found existing cache file: {original_cache}")
        original_files = load_file_list_from_cache(original_cache)

    else:
        original_files = collect_wordlevel_transcripts(original_dir, original_pattern)
        if use_cache:
            save_file_list_to_cache(original_files, original_cache)
    
    # collect combined_speakers versions
    print(f"\nStep 2: Collecting combined_speakers word-level transcripts")
    
    if use_cache and not force_recollect and os.path.exists(combined_cache):
        print(f"  Found existing cache file: {combined_cache}")
        combined_files = load_file_list_from_cache(combined_cache)

    else:
        combined_files = collect_wordlevel_transcripts(combined_speakers_dir, combined_pattern)
        if use_cache:
            save_file_list_to_cache(combined_files, combined_cache)
    
    # extract base identifiers
    print(f"\nStep 3: Extracting base identifiers for matching")
    
    original_ids = {}
    for filepath in original_files:
        base_id = extract_base_identifier(filepath, original_pattern)
        if base_id:
            original_ids[base_id] = filepath
    
    combined_ids = {}
    for filepath in combined_files:
        base_id = extract_base_identifier(filepath, combined_pattern)
        if base_id:
            combined_ids[base_id] = filepath
    
    print(f"   ...found {len(original_ids)} original transcript identifiers")
    print(f"   ...found {len(combined_ids)} combined_speakers transcript identifiers")
    
    # find missing combined_speakers versions
    print(f"\nStep 4: Identifying missing combined_speakers versions")
    
    missing_ids = set(original_ids.keys()) - set(combined_ids.keys())
    missing_files = [original_ids[base_id] for base_id in sorted(missing_ids)]
    
    print(f"   ...missing combined_speakers versions: {len(missing_ids)}")
    
    return {
        'original_files': original_files,
        'combined_files': combined_files,
        'original_ids': set(original_ids.keys()),
        'combined_ids': set(combined_ids.keys()),
        'missing_ids': missing_ids,
        'missing_files': missing_files
    }

def write_audit_report(results, output_dir='.'):
    """
    Write audit results to CSV files.
    
    Parameters:
        results (dict) - output from audit_transcripts()
        output_dir (str) - directory to write output files
    """
    CURRENT_DATE = datetime.now().strftime("%m%d%Y")
    
    # write summary statistics
    summary_filename = os.path.join(output_dir, f'audit_summary_{CURRENT_DATE}.txt')
    print(f"\nWriting summary to {summary_filename}")
    
    with open(summary_filename, 'w', encoding='utf-8') as f:
        f.write("AUDIT REPORT: Consolidated Speaker Transcripts\n")
        f.write("="*80 + "\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        f.write(f"Total original word-level transcripts: {len(results['original_files'])}\n")
        f.write(f"Total combined_speakers versions: {len(results['combined_files'])}\n")
        f.write(f"Missing combined_speakers versions: {len(results['missing_ids'])}\n\n")
        
        coverage_pct = 0
        if len(results['original_ids']) > 0:
            coverage_pct = (len(results['combined_ids']) / len(results['original_ids'])) * 100

        f.write(f"Coverage: {coverage_pct:.2f}%\n")
    
    print(f"Summary written to {summary_filename}")
    
    # write missing files list
    if results['missing_files']:
        missing_filename = os.path.join(output_dir, f'missing_combined_speakers_{CURRENT_DATE}.csv')
        print(f"\nWriting list of missing files to {missing_filename}")
        
        with open(missing_filename, 'w', newline='', encoding='utf-8') as fout:
            writer = csv.writer(fout)
            writer.writerow(['base_identifier', 'original_file_path'])
            
            for filepath in results['missing_files']:
                filename = Path(filepath).name
                base_id = filename.replace('_wordlevel_transcript.csv', '')
                writer.writerow([base_id, filepath])
        
        print(f"Missing files list written to {missing_filename}")
    else:
        print("\nNo missing files - all originals have combined_speakers versions!")
    
    print("\nAudit complete")


if __name__ == "__main__":
    args = parser.parse_args()

    results = audit_transcripts(
        original_dir=args.original_transcripts_dir,
        combined_speakers_dir=args.combined_speakers_dir,
        original_pattern="_wordlevel_transcript.csv",
        combined_pattern="_wordlevel_transcript.csv",  # same pattern, different directory
        use_cache=not args.no_cache,
        cache_dir=args.cache_dir,
        force_recollect=args.force_recollect
    )
    
    # write results to files
    write_audit_report(results, output_dir=args.cache_dir)
    
    # print summary to console
    print("\nResults summary:")
    print(f"  Original transcripts: {len(results['original_files'])}")
    print(f"  Combined_speakers versions: {len(results['combined_files'])}")
    print(f"  Missing: {len(results['missing_ids'])}")
