"""
One-time-use script used during the StoryCorps archive filename cleanup effort. This script
finds all audio files in the archive's all_audio directory whose names contain a newline
character (\\n), then renames and moves each file to its correct alphabetical subdirectory
(after removing the newline from the name).

This was run as a sanity-check approach: a bash command (find . -name $'*\\n*') was used to
collect the list of affected files, then Python was used to verify that list and perform the
renames. The bash list is pasted manually into bash_found_names below.

INPUTS:
    - target_dir: path to the top-level directory to scan (e.g. all_audio)
    - bash_found_names: a list of paths to files with newline characters in their names,
      collected via the bash command: find . -name $'*\\n*'
      (the '?' character is used as a placeholder for \\n when copy-pasting from bash output)

OUTPUTS:
    - Files renamed in-place (newline removed) and moved to their correct alphabetical
      subdirectory if they were previously misplaced due to the newline character

EXAMPLE:
    # run from the archive root or update target_dir below, then:
    python move_and_rename_newline_names.py

DEPENDENCIES:
    - find_audio_file_location.py (must be in the same directory or on PYTHONPATH)

WARNINGS:
    - this script uses os.chdir() and os.rename(), which modifies files in-place!
    - bash_found_names must be populated manually before running.

Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import os
import sys

# TODO: find_audio_file_location.py lives in maintenance/utilities/. Before running this script,
# either copy it into this directory or add its parent to PYTHONPATH:
#   export PYTHONPATH=/path/to/reference_tables/maintenance/utilities:$PYTHONPATH
from find_audio_file_location import get_path_to_audio


if __name__ == "__main__":
    # update target_dir to the all_audio directory on your system
    target_dir = '/your/path/to/all_audio'  # update to your audio directory

    print(f'\nFinding all audio files in {target_dir} with newline character in file name...')

    # populate this list by running: find . -name $'*\n*'
    # from inside target_dir in bash, then copy-pasting the output here.
    # replace literal newline characters with '?' when pasting (bash shows them as '?').
    bash_found_names = [
        # e.g. './a/b/c/John?Doe_osc12345.mp3'
    ]

    # sanity check: compare bash results against Python walk
    bash_found_names_converted = [x.replace('?', '\n').split('/')[-1] for x in bash_found_names]
    all_files = []
    walker = os.walk(target_dir)
    for (dirpath, dirnames, filenames) in walker:
        print(f'   ..checking directory {dirpath}...')
        dirnames.sort()
        filenames.sort()
        
        if len(filenames) > 0:
            files_w_newline = [x for x in filenames if '\n' in x]
            
            if len(files_w_newline) > 0:
                all_files.extend(files_w_newline)

    python_files_not_in_bash_list = set(all_files) - set(bash_found_names_converted)
    bash_files_not_in_python_list = set(bash_found_names_converted) - set(all_files)
    total_unconfirmed_bash_files = len(bash_files_not_in_python_list)
    total_unconfirmed_python_files = len(python_files_not_in_bash_list)

    if total_unconfirmed_python_files > 0:
        print(f'...Python found {total_unconfirmed_python_files} files the bash command did not!')
        print(f'{python_files_not_in_bash_list}')

    if total_unconfirmed_bash_files:
        print(f'...Bash found {total_unconfirmed_bash_files} files the python command did not!')
        print(f'{bash_files_not_in_python_list}')

    if total_unconfirmed_python_files > 0 or total_unconfirmed_bash_files > 0:
        sys.exit()

    print(f'...all files with \\n in names have been confirmed, moving on to renaming them all...')
    orig_cwd = os.getcwd()
    for file_w_path in bash_found_names:
        # 1. Correct the name
        current_file_w_path = file_w_path.replace('?', "\n")
        current_path, file_name = os.path.split(current_file_w_path)
        abs_current_path = target_dir + current_path
        file_name_corrected = file_name.replace('\n', '')

        # 2. Find the correct path for this corrected name
        nested_path = get_path_to_audio(file_name_corrected)
        new_abs_location = target_dir + '/' + nested_path
        new_rel_location = os.path.relpath(new_abs_location, abs_current_path)
        new_name_and_location = new_rel_location + '/' + file_name_corrected

        # 3. Move and rename the file
        try:
            os.chdir(f'.{current_path}')
            os.rename(file_name, new_name_and_location)
            os.chdir(orig_cwd)

        except Exception as error:
            print(f'Failed to rename and move {file_w_path} to {new_name_and_location}')
            print(f'Error: {error}')
            continue

        print(f'Successfully renamed and moved {current_file_w_path} to {new_name_and_location}')


