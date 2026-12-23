"""
Collects all currently-downloaded audio file names from the StoryCorps archive directory.

MAINTENANCE UTILITY — run as a standalone step to generate an up-to-date list of all audio
files in the archive. The output CSV is used by storycorps_audio_status_report.py and by
the database table creation process.

Walks the archive directory recursively, collects all MP3 paths, and outputs a CSV with
three columns: audio_name_path (relative path, mount stripped), audio_name (raw filename),
and audio_name_cleaned (filename after unidecode cleaning).

INPUTS:
    - SC_ARCHIVE_DIR (path to the storycorps_archive directory; set via MOUNT at top of script)
    - audio/all_audio subdirectory within SC_ARCHIVE_DIR

OUTPUTS:
    - all_audio_audit_MMDDYYYY.csv (or {outfile_name_tag}_MMDDYYYY.csv)

EXAMPLE:
    python collect_all_current_audio.py
    # Update MOUNT, audio_directory, and output_path in the __main__ block before running

WARNINGS:
    - MOUNT toggle: 'netfiles' for VACC, 'Volumes' for Mac mount, or use your mount's name
    - Hidden files (starting with '.') are excluded automatically.

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    unidecode (https://pypi.org/project/Unidecode/, GPL License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""
import os
import pandas as pd

from datetime import datetime
from unidecode import unidecode

now = datetime.now()
CURRENT_DATE = now.strftime("%m%d%Y")

# set which mount we're using and define core paths
# MOUNT = 'Volumes'
MOUNT = 'netfiles'
SC_ARCHIVE_DIR = f'/{MOUNT}/storycorps_archive'

def clean_fname(file_name):
    cleaned_name = unidecode(file_name)

    if "\n" in cleaned_name:
        cleaned_name = cleaned_name.replace("\n", "")

    return cleaned_name

def remove_mount_from_path(path_str):
    # remove mount-specific part of path
    return path_str.replace(f'/{MOUNT}/', '')

def collect_all_existing_audio_files(parent_dir, outfile_name_tag, out_dir='.'):
    """
    The output from this is used in other SC Archive maintenance scripts, like
    creating the audio and participants database tables.
    """
    file_paths = []
    file_names = []
    file_names_cleaned = []
    for root, _, files in os.walk(parent_dir):
        for file in files:
            if file[0] != '.' and 'mp3' in file.lower():
                file_paths.append(os.path.join(root, file))
                file_names.append(file)
                file_names_cleaned.append(clean_fname(file))

    all_audio_df = pd.DataFrame(columns=['audio_name_path', 'audio_name', 'audio_name_cleaned'])
    all_audio_df['audio_name_path'] = [remove_mount_from_path(x) for x in file_paths]
    all_audio_df['audio_name'] = file_names
    all_audio_df['audio_name_cleaned'] = file_names_cleaned

    # save to file for future use
    save_name = f'{outfile_name_tag}_{CURRENT_DATE}.csv'
    all_audio_df.to_csv(os.path.join(out_dir, save_name), index=False)

    return file_names_cleaned

if __name__ == '__main__':
    audio_directory = f'{SC_ARCHIVE_DIR}/audio/all_audio'
    # dedupe_backup_directory = f'/{SC_ARCHIVE_DIR}/audio/duplicated_audio/original_backups_of_dedupe_targets/all_audio'
    output_path = './'  # update to your desired output directory
    outfile_name_tag = "all_audio_audit"

    # gather all *currently downloaded* unique audio filenames
    downloaded_audio_fnames = collect_all_existing_audio_files(
        audio_directory,
        outfile_name_tag,
        output_path
    )