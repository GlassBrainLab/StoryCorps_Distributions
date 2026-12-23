"""
Generates a status report on existing audio data in the GBL StoryCorps Archive.

MAINTENANCE UTILITY — run *before* creating the reference tables to generate the
metadata_sessions_by_initiative JSON required by create_sc_database_tables.py, and
optionally to audit the current state of downloaded audio against the metadata.

This script compares existing audio files to session names in the metadata JSON and
produces mismatch reports (audio not in metadata, metadata sessions with no downloaded audio,
sessions matched only by ignoring underscore differences). It also organizes session names by
StoryCorps initiative and finds duplicate session name stems.

NOTE: a large number of name mismatches between audio files and metadata records is expected
if audio files have been cleaned/renamed since the metadata was last updated.

INPUTS:
    - SC_ARCHIVE_DIR (archive root; set via MOUNT at top of script)
    - audio/all_audio subdirectory (all downloaded audio MP3 files)
    - condensed_metadata.json or interview_metadata.json (full metadata file)

OUTPUTS:
    - all_audio_MMDDYYYY.csv (CSV of all downloaded audio file paths and names)
    - all_metadata_keys_MMDDYYYY.csv (list of all session names in the metadata)
    - metadata_sessions_by_initiative_MMDDYYYY.json (session names grouped by initiative; 
      required input for create_sc_database_tables.py)
    - metadata_sessions_missing_attributes_MMDDYYYY.json (sessions missing metadata attributes)
    - metadata_session_name_duplicates_MMDDYYYY.json (session stems that appear >1 time)
    - audio_not_in_metadata_MMDDYYYY.csv (downloaded audio files with no metadata match)
    - sessions_wout_audio_MMDDYYYY.csv (metadata sessions with no downloaded audio file)
    - audio_underscores_mismatch_MMDDYYYY.csv (audio/session pairs matched only via underscore
      normalization)

EXAMPLE:
    python storycorps_audio_status_report.py
    # update MOUNT, audio_directory, metadata_file, and output_path in __main__ before running

WARNINGS:
    - MOUNT toggle: 'netfiles' for VACC, 'Volumes' for Mac mount, or whatever your mount is
    - update output_path in __main__; the current default is a date-stamped directory
    - metadata_sessions_by_initiative JSON output is required by create_sc_database_tables.py

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)
    unidecode (https://pypi.org/project/Unidecode/, GPL License)

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import os
import csv
import json
import pprint
import pandas as pd

from datetime import datetime
from unidecode import unidecode
from collections import defaultdict

now = datetime.now()
CURRENT_DATE = now.strftime("%m%d%Y")

# set which mount we're using and define core paths
# MOUNT = 'Volumes'
MOUNT = 'netfiles'
SC_ARCHIVE_DIR = f'/{MOUNT}/storycorps_archive'


def write_to_csv(outfile_name, data, headers=None):
    """
    Write a (formatted) list of data into a single column CSV

    Parameters:
        outfile_name (str) - name + path of file to write
        data (list of single-item lists) - list of data to write, formatted for single-column
        headers (list) - list of strings to use for CSV headers, optional
    """
    with open(outfile_name, 'w') as fout:
        writer = csv.writer(fout)
        if headers:
            writer.writerows([headers])
			
        writer.writerows(data)

def build_stems_to_names_reference(session_names):
    """
    We often want to go from a session name (with StoryCorps ID)
    to its name stem and then back again, make this more efficient.

    Note that this will show ALL possible names associated with a given
    name stem, and we do *not* consider differences in _ here.
    """
    stems_to_names = {}
    for name in session_names:
        name_stem = name[:-10]
        
        if name_stem not in stems_to_names.keys():
            stems_to_names[name_stem] = [name]
        else:
            stems_to_names[name_stem].append(name)

    return stems_to_names

def collect_existing_audio_fnames(top_level_dir, out_dir):
    """
    This is a now-archived version of our way of collecting all existing audio file names,
    back when we had duplicates to worry about and this output wasn't consistently used
    by other scripts. Now, we're using collect_all_existing_audio_files instead.
    """
    print(f'\nCollecting all file names in {top_level_dir}...')
    
    contents = os.listdir(top_level_dir)
    folders = [x for x in contents if '.' not in x]
    folders.sort()  # no real need for this, I just prefer to watch the process in order

    all_file_names = [x for x in contents if '.mp3' in x]
    print(f'\nA total of {len(all_file_names)} file names found in {top_level_dir} at top-level')

    # we could do this all in a single call, but it takes a while with no terminal output,
    # so iterate at first alphabetical level and print progress instead
    for letter_folder in folders:
        top_letter_folder = f'{top_level_dir}/{letter_folder}'
        print(f'\nNow collecting file names recursively in {top_letter_folder}...')
        print(f'   ...this might take a bit...')

        top_letter_folder_filenames = [
            f for _, _, filenames in os.walk(top_letter_folder) 
            for f in filenames if os.path.splitext(f)[1] == '.mp3'
        ]

        print(f'   ...{len(top_letter_folder_filenames)} file names found in {top_letter_folder}, adding to the consolidated list')
        all_file_names += top_letter_folder_filenames
        print(f'   ...{len(all_file_names)} total file names collected overall so far')

    print(f'\n{len(all_file_names)} file names found recursively in {top_level_dir}')

    print(f'\nNow checking for uniqueness...')
    unique_fnames = list(set(all_file_names))
    print(f'   ...{len(unique_fnames)} unique file names in this list')

    print(f'\nSaving these lists to files')
    save_name = f'existing_audio_fnames_{CURRENT_DATE}.csv'
    with open(os.path.join(out_dir, save_name), 'w') as fout:
        writer = csv.writer(fout)
        writer.writerows([[x] for x in all_file_names])

    save_name = f'existing_unique_audio_fnames_{CURRENT_DATE}.csv'
    with open(os.path.join(out_dir, save_name), 'w') as fout:
        writer = csv.writer(fout)
        writer.writerows([[x] for x in unique_fnames])

    return unique_fnames

def clean_fname(file_name):
    cleaned_name = unidecode(file_name)

    if "\n" in cleaned_name:
        cleaned_name = cleaned_name.replace("\n", "")

    return cleaned_name

def remove_mount_from_path(path_str):
    # remove mount-specific part of path
    return path_str.replace(f'/{MOUNT}/', '')

def collect_all_existing_audio_files(parent_dir, out_dir='.'):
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

    all_audio_df = pd.DataFrame(columns=['all_audio_name_paths', 'all_audio_names'])
    all_audio_df['audio_name_path'] = [remove_mount_from_path(x) for x in file_paths]
    all_audio_df['audio_name'] = file_names
    all_audio_df['audio_name_cleaned'] = file_names_cleaned

    # save to file for future use
    save_name = f'all_audio_{CURRENT_DATE}.csv'
    all_audio_df.to_csv(os.path.join(out_dir, save_name), index=False)

    return file_names_cleaned

def collect_initiative_sessions(interview_metadata, downloaded_files, out_dir):
    """
    Using data from provided metadata, collect all possible initiatives
    and their associated audio files in a dictionary.
    
    Parameters:
        interview_metadata (obj) - JSON import of metadata file contents
        downloaded_files (dict) - key: file name, value: path to file

    Returns:
        sessions_by_initiative (defaultdict) - keys are initiatives, list of file names as values
    """
    sessions_by_initiative = defaultdict(list)
    sessions_by_initiative["control"] = []

    missing_attribute_sessions = {}
    for session_name, session_metadata in interview_metadata.items():
        session_name = unidecode(session_name)
        control_list = sessions_by_initiative["control"]
        
        try:
            session_initiatives = session_metadata["interview"]["taxonomies"]["initiatives"]

        except KeyError as error:
            print(f'WARNING: session {session_name} does not have "{error}" attribute')
            # check twice to see if it's downloaded: once for exact name match, once for diff _
            # (NOTE: not checking to see if ALL sessions have been downloaded, this is just to
            # note what state this particular session is in due to the unusual missing attribute)
            session_stem = session_name[:-10]
            match = [x for x in downloaded_files if session_stem in x]
            is_downloaded = len(match) > 0
            
            if not is_downloaded:
                audio_stems_wout_underscores = [x[:-14].replace("_", "") for x in downloaded_files.keys()]
                session_stem_wout_underscores = session_stem.replace("_", "")
                match = [x for x in audio_stems_wout_underscores if session_stem_wout_underscores in x]
                is_downloaded = len(match) > 0

            missing_attribute_sessions[session_name] = {'missing_attribute': error.args[0], 'is_downloaded': is_downloaded}
            
            continue

        if len(session_initiatives) < 1:
            # it would be nicer to use a defaultdict here, but we don't know
            # how many unique initiatives so I think this is our only option
            control_list.append(session_name)
            sessions_by_initiative["control"] = control_list
            
            continue

        for initiative in session_initiatives:
            initiative_name = initiative["slug"]
            
            if initiative_name not in sessions_by_initiative.keys():
                sessions_by_initiative[initiative_name] = [session_name]

            else:
                current_initiative_files = sessions_by_initiative[initiative_name]
                current_initiative_files.append(session_name)
                sessions_by_initiative[initiative_name] = current_initiative_files

    print(f'...organized session file names by initiative!')
    pprint.pp(sessions_by_initiative)

    if len(missing_attribute_sessions.keys()) > 0:
        print(f'{len(missing_attribute_sessions.keys())} total sessions missing attributes')
        save_name = f'metadata_sessions_missing_attributes_{CURRENT_DATE}.json'
        print(f'   ...these names will be saved to file {save_name}')
        
        with open(os.path.join(out_dir, save_name), 'w', encoding='utf-8') as fout:
            json.dump(missing_attribute_sessions, fout)

    save_name = f'metadata_sessions_by_initiative_{CURRENT_DATE}.json'
    print(f'\nSaving session names by initiative in {save_name}...')
    json_data = json.dumps(sessions_by_initiative)
    
    with open(os.path.join(out_dir, save_name), 'w') as fout:
        fout.write(json_data)

    return sessions_by_initiative

def find_session_duplicates(interview_metadata, out_dir):
    """
    Make a list of metadata JSON session names that would otherwise be duplicate
    entries (i.e. non-unique) without the suffix ID.
    """
    considered = []
    duplicates_wout_id = []
    all_sessions = [unidecode(x) for x in interview_metadata.keys()]
    for session in all_sessions:
        name_stem = session[:-10] # remove trailing code
        
        if name_stem in considered:
            session_names = [x for x in all_sessions if name_stem in x]
            duplicates_wout_id.extend(session_names)  # save name with ID for future reference
        else:
            considered.append(name_stem)

    # don't assume duplicates are only in pairs (in which case, we'd be re-adding the same ones above)
    duplicates_wout_id = list(set(duplicates_wout_id))
    if len(duplicates_wout_id) > 0:
        print(f'NOTE: {len(duplicates_wout_id)} session names are duplicates without ID')

    save_name = f'metadata_session_name_duplicates_{CURRENT_DATE}.json'
    print(f'\nSaving duplicate metadata session names to file {save_name}')
    json_data = json.dumps(duplicates_wout_id)
    
    with open(os.path.join(out_dir, save_name), 'w') as fout:
        fout.write(json_data)

    return duplicates_wout_id

def get_metadata_info(initiatives_metadata_file, downloaded_files, out_dir):
    """
    From the given metadata file, create a dictionary for initiatives
    and the session names that are assigned to each. Note that a single
    session can be a part of more than one initiative. Also, some 
    sessions will not be a part of any initiative.

    Parameters:
        initiatives_metadata_file (str) - file name of metadata reference file, including path
        downloaded_files (list) - list of all audio file names that currently exist

    Returns:
        session_by_initiative (defaultdict) - keys are initiatives, list of names as values
        interview_metadata (obj) - JSON import of metadata file contents
        duplicates_wout_id (list) - session stems that are duplicates if you ignore ID
    """
    print('\nCollecting metadata information (this takes a moment)...')
    with open(initiatives_metadata_file, 'r') as infile:
        interview_metadata = json.load(infile)

    print(f'   ...saving metadata keys as a standalone file')
    metadata_names = interview_metadata.keys()
    save_name = f'all_metadata_keys_{CURRENT_DATE}.csv'
    
    with open(os.path.join(out_dir, save_name), 'w') as fout:
        writer = csv.writer(fout)
        writer.writerows([[x] for x in metadata_names])

    # aggregate interviews session names by initiative
    sessions_by_initiative = collect_initiative_sessions(interview_metadata, downloaded_files, out_dir)

    # make and save a list of session names that are duplicates if we don't consider ID
    duplicates_wout_id = find_session_duplicates(interview_metadata, out_dir)

    return (
        sessions_by_initiative,
        interview_metadata,
        duplicates_wout_id,
        list(interview_metadata.keys())
    )

def run_mismatch_comparison(
        target_list,
        comparison_list,
        duplicate_sessions,
        target_type,
        comparison_type,
        comparison_file_name,
        out_dir
    ):
    """
    We want to run comparisons of the session names in the metadata file and the downloaded
    audio file names that currently exist in order to find what's missing (i.e. downloaded
    audio files not listed in metadata and also metadata session names that don't match any
    existing audio file). These comparisons use nearly identical logic, so it's written
    generically here and the inclusive population (i.e. the target list) is specified each
    time instead.

    Parameters:
        target_list (list) - list of names we want to check for missing items (e.g. audio file names)
        comparison_list (list) - list of names we're comparing the target_list to (e.g. session names)
        target_type (str) - 'audio' or 'session', for logging
        comparison_type (str) - 'audio' or 'session', for logging
        comparison_file_name (str) - file name in which to save results

    Returns:
        targets_wout_matches (list)
        targets_w_matches (list)
    """
    print(f'\nFinding any mismatched {target_type} files...') 
 
    if target_type == 'audio':
        target_stems = [x[:-14] for x in target_list]   # ID + .mp3
        comparison_stems = [x[:-10] for x in comparison_list] # ID only
        
    else:
        target_stems = [x[:-10] for x in target_list]   # ID only
        comparison_stems = [x[:-14] for x in comparison_list] # ID + .mp3
        session_stems_to_full_names = build_stems_to_names_reference(target_list)

    # note, this completely ignored duplicates as it takes only unique name stems and compares them,
    # we will look at duplicates specifically after this
    targets_not_immediately_matched = set(target_stems) - set(comparison_stems)
    print(f'  ...{len(targets_not_immediately_matched)} {target_type} names not immediately matched to {comparison_type}')
    print('   ...moving on to check for underscore differences...')
    comparison_no_underscores = [x.replace("_", "") for x in comparison_stems]
    session_audio_diff_underscores = []
    target_stems_no_matches = []
    for target_stem in list(targets_not_immediately_matched):
        # check if we have mismatched _
        target_stem_no_underscores = target_stem.replace("_", "")
        matched = target_stem_no_underscores in comparison_no_underscores
        
        if matched:
            the_match = [
                x for x in comparison_list 
                if target_stem_no_underscores in x.replace("_", "")
            ]
            matched_name = the_match[0]
            print(f'   WARNING: {target_type} file {target_stem} matched w/ diff underscores as {matched_name}')

            # don't make this list twice, just build it the first time
            if target_type == 'audio':
                session_audio_diff_underscores.append((matched_name, target_stem))
            
            continue

        if not matched:
            print(f'   WARNING: {target_type} name {target_stem} not matched to {comparison_type} name!')
            target_stems_no_matches.append(target_stem)

    # now look to see if any duplicates are missing (don't use stems bc we need to see unique IDs)
    if target_type == 'audio':
        targets_not_duplicates = set(target_list) - set(duplicate_sessions)
        targets_are_duplicates = set(target_list) - targets_not_duplicates
        targets_are_duplicates = list(targets_are_duplicates)
    else:
        # for sessions, we already have this list
        targets_are_duplicates = duplicate_sessions.copy()

    if len(list(targets_are_duplicates)) > 0:
        duplicates_wout_matches = set(targets_are_duplicates) - set(comparison_list)
        duplicates_wout_matches = list(duplicates_wout_matches)
    else:
        duplicates_wout_matches = []

    if len(list(duplicates_wout_matches)) > 0:
        print(f'...{len(list(duplicates_wout_matches))} {target_type} duplicates w/out {comparison_type} matches!')

    # final results
    target_stems_w_matches = set(target_stems) - set(target_stems_no_matches)
    if target_type == 'audio':
        targets_w_matches = list(target_stems_w_matches)
        targets_wout_matches = target_stems_no_matches

    else:
        # we want to return full names for session targets
        # (note that duplicates are such a small subset, just find stem matches here -- in
        # this way we risk having a false positive in targets_w_matches and we'll find out 
        # during the copying logic but we will always have the exact number of targets w/out matches)
        targets_w_matches = []
        for target_stem in list(target_stems_w_matches):
            session_names = session_stems_to_full_names[target_stem]
            targets_w_matches.extend(session_names)

        targets_wout_matches = []
        for target_stem in list(target_stems_no_matches):
            session_names = session_stems_to_full_names[target_stem]
            targets_wout_matches.extend(session_names)

    # save these to file (we'll use the _ diff one later in the process!)
    if target_type == 'audio' and len(session_audio_diff_underscores) > 0:
        print(f'   ...{len(session_audio_diff_underscores)} audio files exist in metadata w/ different underscores')
        save_name = f'audio_underscores_mismatch_{CURRENT_DATE}.csv'
        print(f'   ...saving audio underscores mismatch to file {save_name}')
        write_to_csv(os.path.join(out_dir, save_name), [[x[0], x[1]] for x in session_audio_diff_underscores])

    if len(targets_wout_matches) > 0:
        print(f'   ...{len(targets_wout_matches)} {target_type} files not matched to {comparison_type} data')
        print(f'   ...saving {target_type} names not in {comparison_type} data to {comparison_file_name}')
        write_to_csv(os.path.join(out_dir, comparison_file_name), [[x] for x in targets_wout_matches])

    return targets_wout_matches, targets_w_matches


if __name__ == '__main__':
    audio_directory = f'{SC_ARCHIVE_DIR}/path/to/your/audio'  # update
    metadata_file = f'{SC_ARCHIVE_DIR}/path/to/your/interview_metadata.json'  # update
    output_path = './'  # update

    # Step 1: gather all *currently downloaded* unique audio filenames
    # downloaded_audio_fnames = collect_existing_audio_fnames(audio_directory, output_path)
    downloaded_audio_fnames = collect_all_existing_audio_files(audio_directory, output_path)

    # Step 2: get sessions by initiatives, gather filenames, find duplicates, etc.
    metadata_items = get_metadata_info(metadata_file, downloaded_audio_fnames, output_path)
    sessions_by_initiative, interview_metadata, duplicate_sessions, all_sessions = metadata_items
    
    # sbi_path = '/path/to/metadata_sessions_by_initiative_02042025.json'
    # with open(sbi_path, 'r') as file:
    #         sessions_by_initiative = json.load(file)

    # Step 3: completeness checks 
    # a. find any audio files not listed in metadata
    all_audio = [unidecode(x) for x in downloaded_audio_fnames]
    audio_not_in_metadata, audio_in_metadata = run_mismatch_comparison(
        all_audio,
        all_sessions,
        duplicate_sessions,
        'audio',
        'session',
        f'audio_not_in_metadata_{CURRENT_DATE}.csv',
        output_path
    )
    # b. find any metadata session names w/out corresponding downloaded audio
    sessions_wout_audio, sessions_w_audio = run_mismatch_comparison(
        all_sessions,
        all_audio,
        duplicate_sessions,
        'session',
        'audio',
        f'sessions_wout_audio_{CURRENT_DATE}.csv',
        output_path
    )