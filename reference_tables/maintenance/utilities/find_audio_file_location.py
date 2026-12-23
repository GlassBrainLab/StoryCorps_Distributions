"""
Determines the hypothetical alphabetical directory path for a StoryCorps archive audio file.

UTILITY SCRIPT — used by clean_up_audio_table.py (via import) and runnable standalone via argparse 
for manual path lookups.

The StoryCorps archive uses a nested alphabetical folder structure (e.g. j/s/p/) based on
participant names. This script does not check whether the file exists — it only calculates
where a given filename *would* be placed according to the assignment rules.

Assignment rules (all names below are *fake examples*):
    - nicknames are ignored: "John_(Buddy)_Smith_and_Patty_Smith.mp3" -> j/s/p
    - name extensions are ignored: "Pat(ricia)_Smith_and_Frank.mp3" -> p/s/f
    - name suffixes are ignored: "Wendy_Smith_(III)_and_Peter_Doe_(Jr).mp3" -> w/s/p
    - only first letter of abbreviations: "P.J._Brown_and_A.M._Smith.mp3" -> p/b/a
    - first letter of available names in order: "[no_name_given]_Alan_and_[No_Name_Given]_Baker.mp3" -> a/b
    - if only two names available, two letters and no further: "[no_name]_[no_name]_and_Bob_Smith.mp3" -> b/s
    - non-name strings not included: "John_Doe_(gr8t)_and_Bob.mp3" -> j/d/b
    - accents are ignored
    - apostrophes/hyphens in names counted as 1 name: "Kate_Ray-Brown_and_Yolanda_O'Claire.mp3" -> k/r/y

INPUTS (via argparse):
    -f / --file_name: audio filename with extension (e.g. "John_Smith_and_Jane_Doe_SC12345678.mp3")

OUTPUTS:
    - prints the hypothetical directory path to stdout
    - get_path_to_audio(filename) is importable for use in other scripts

EXAMPLE:
    python find_audio_file_location.py -f "John_Smith_and_Jane_Doe_SC12345678.mp3"

WARNINGS:
    - this script only computes a path; it does not verify the file exists at that path
    - unexpected filename formats may produce incorrect results; check the assignment rules above

DEPENDENCIES:
    unidecode (https://pypi.org/project/Unidecode/, GPL License)
    
Author: kirsten.bonson@uvm.edu, with piecemeal assistance from Claude.ai
"""

import re
import os
import argparse

from unidecode import unidecode

parser = argparse.ArgumentParser(
    "Given a file name, find the *hypothetical* path in Control folder structure for this file"
)
parser.add_argument('-f', '--file_name', type=str, required=True,
                    help='Name of file, with extension, you want to locate')

def standardize_omitted_names(file_name_stem):
    """
    There's a lot of variability in how names
    are omitted, for our use only, rename all of these
    cases into 1 standard tag using [] only and the same string.

    Parameters:
        file_name_stem (str) - file name w/out extension

    Returns:
        formatted_stem (str) - file_name_stem w/ standardized version of omitted name(s)
    """
    formatted_stem = re.sub("\[[^]]*\]", '[NoNameGiven]', file_name_stem)

    return formatted_stem

def split_and_rejoin_parenth_tags(name_tags):
    """
    This reformats name tags that have been subdivided
    by _ but should be considered a single tag string
    due to the use of ().

    Parameters:
        name_tags (list) - substrings in file name we'll use to assign a directory

    Returns:
        new_tags (list) - reformatted version of name_tags
    """
    new_tags = []
    try_this_idx = 0
    consolidated = False
    for idx, tag in enumerate(name_tags):
        # skip tags for () sections we've joined together
        if consolidated and idx <= try_this_idx:
            continue

        new_tag = tag
        if '(' in tag and ')' not in tag:
            try_this_idx = idx + 1
            while ')' not in name_tags[try_this_idx]:
                new_tag += name_tags[idx+1]
                try_this_idx += 1

            # add the last piece on
            new_tag += name_tags[try_this_idx]
            new_tags.append(new_tag)
            consolidated = True

        elif ')' in tag:
            continue

        else:
           new_tags.append(tag)
           consolidated = False

    return new_tags

def standardize_parantheses(file_name_stem):
    """
    We see () being used for:
       - alternative names like Sand(ra) -- fake example
       - name extensions (e.g. Jr, IV. etc.)
       - name omissions, although most seem to consistently use []
       - other alphanumeric tags or tags not related to person name

    For these, we want to update the name omissions to match our
    format for this script, but let's just drop all others for now
    and say we will not be including nicknames in the directory assignments
    (since it's not worth differentiating names from notes).

    Parameters:
        file_name_stem (str) - name of file, without extension

    Returns:
        A formatted version of file_name_stem, specifically handling ()
    """
    # first, standardize notes for omission
    if 'given' in file_name_stem.lower():
        # we must subdivide into individual tags or else regex will count
        # outermost () and remove everything in-between, including other ()
        name_tags = re.split('_+', file_name_stem)
        name_tags = split_and_rejoin_parenth_tags(name_tags)
        formatted_tags = [re.sub("\([\s\S]*\)", '[NoNameGiven]', x) for x in name_tags]
        file_name_stem = ("_").join(formatted_tags)

    # now handle other cases individually
    tags_to_keep = []
    for tag in re.split('_+', file_name_stem):
        if '(' in tag:
            # if we have a name directly beforehand, keep that bit
            if tag[0] != '(':
                new_tag = tag.split("(")[0] 
                tags_to_keep.append(new_tag)
        else:
            tags_to_keep.append(tag)

    return ("_").join(tags_to_keep)

def find_key_name_parts(file_name):
    """
    From the various forms the file name may take,
    find the file name parts to use for alphabetical assignment.

    This was adapted from find_name_tags() in build_control_architecture.py

    Parameters:
        filename (str) - name of file

    Returns:
        file_name_tags (list) - substrings from file name to use for directory assignment
        total_person_names (int) - total number of (qualifying) human names in file name
    """
    file_name_stem, _ = os.path.splitext(file_name)

    # StoryCorps uses [No_Name_Given], [None], [no_name], etc.
    # in many cases, so standardize these
    if '[' in file_name:
        file_name_stem = standardize_omitted_names(file_name_stem)

    if '(' in file_name:
        file_name_stem = standardize_parantheses(file_name_stem)

    file_name_tags = re.split('_+', file_name_stem)

    # remove any NoNameGiven tags
    file_name_tags = [x for x in file_name_tags if x != '[NoNameGiven]']

    # we don't want to include certain strings we've found
    if 'and' in file_name_tags:
        file_name_tags.remove('and')

    if '(true)' in file_name_tags:
        file_name_tags.remove('(true)')

    # remove any periods used for initials
    file_name_tags = [x.replace('.', '') for x in file_name_tags]

    # we also commonly have hyphens in last names, combine the two parts of the name in this case
    file_name_tags = [("").join(x.split('-')) for x in file_name_tags]

    # do the same for apostrophes
    file_name_tags = [("").join(x.split("'")) for x in file_name_tags]

    # and, finally (hopefully!), remove all accents
    file_name_tags = [unidecode(x) for x in file_name_tags]
    
    # (must do the steps above before this or else .-' will cause names to not be included)
    # we also don't count alphanumeric handles or nicknames (not sure what these are)
    file_name_tags = [x for x in file_name_tags if x.isalpha()]

    # keep track of how many provided names we have to use for directory assignments
    total_person_names = len(file_name_tags)

    return file_name_tags, total_person_names

def get_path_to_audio(audio_fname):
    """
    Given a file name, find where it was assigned in the nested & alphabetized folder structure.

    Parameters:
        audio_fname (str) - name of a file

    Returns:
        path_assignment (str) - hypothetical location of file, based on name
    """
    key_name_parts, total_name_parts = find_key_name_parts(audio_fname)

    # some files won't have any human names in them and will be at top level
    if len(key_name_parts) < 1:
        return
    
    first_letter = key_name_parts[0][0].lower()
    path_assignment = f'{first_letter}'

    if len(key_name_parts) >= 2:
        second_letter = key_name_parts[1][0].lower()
        path_assignment = f'{first_letter}/{second_letter}'

    # we only use the first 3 names, regardless
    if len(key_name_parts) > 2:
        third_letter = key_name_parts[2][0].lower()
        path_assignment = path_assignment + '/' + third_letter

    return path_assignment


if __name__ == '__main__':
    args = parser.parse_args()
    target_fname = args.file_name

    target_path = get_path_to_audio(target_fname)

    print(f'The directory assignment for the given file is: {target_path}')
