# -*- coding: utf-8 -*-
"""
Count word n-gram frequencies across word-level transcript CSV files.

Purpose and pipeline stage
--------------------------
This script is used after transcription. It tokenizes existing transcript CSVs
and counts contiguous n-grams for selected speaker roles. 

Inputs
------
Supply one of ``--input_dir``, ``--files``, or ``--file_list_csv``. CSVs must
contain ``text`` and ``speaker`` columns (typically one word per row); timing
columns ``start`` and ``end`` may be present but are not used. A file-list CSV
must contain paths in its first column. By default, directory search is not
recursive and matches filenames containing ``wordlevel`` and ending ``.csv``.

Outputs
-------
A UTF-8 JSON file (default ``./word_freqs.json``), organized by speaker role
and inclusive n-gram range. Counts are pooled across transcripts by default;
``--keep_interviews_separate`` stores counts under each CSV basename instead.

Examples
--------
Count unigrams in a directory::

    python save_word_freqs_by_folder.py --input_dir transcripts --output_file freqs.json

Count unigrams through trigrams recursively for two speaker labels::

    python save_word_freqs_by_folder.py --input_dir transcripts --recursive --roles Subject,Interviewer --min_n_grams 1 --max_n_grams 3 --output_dir results

Process specific files, retaining separate interview results::

    python save_word_freqs_by_folder.py --files a.csv b.csv --keep_interviews_separate

Dependencies 
-------------
Requires Python 3 and pandas (third-party, BSD 3-Clause licensed); uses only
Python standard-library modules otherwise (argparse, json, os, glob,
collections, itertools, re).

UPDATES:
- 12/22/2026 (AO): created public release version

"""

#%%

import argparse
import json
import os
import glob
import pandas as pd
from collections import Counter
from itertools import islice
import re

#%% Predefined dictionaries

# contractions dictionary from https://stackoverflow.com/questions/19790188/expanding-english-language-contractions-in-python
# Edited to exclude ambiguous ones
contractions_dict = {
    # "ain't": "am not / are not / is not / has not / have not",
    "aren't": "are not",# / am not",
    "can't": "cannot",
    "can't've": "cannot have",
    "'cause": "because",
    "could've": "could have",
    "couldn't": "could not",
    "couldn't've": "could not have",
    "didn't": "did not",
    "doesn't": "does not",
    "don't": "do not",
    "hadn't": "had not",
    "hadn't've": "had not have",
    "hasn't": "has not",
    "haven't": "have not",
    # "he'd": "he had / he would",
    "he'd've": "he would have",
    "he'll": "he will", # he shall /
    "he'll've": "he will have", # he shall have /
    # "he's": "he has / he is",
    "how'd": "how did",
    "how'd'y": "how do you",
    "how'll": "how will",
    # "how's": "how has / how is / how does",
    # "i'd": "i had / i would",
    "i'd've": "i would have",
    "i'll": "i will", # i shall /
    "i'll've": "i will have", # i shall have /
    "i'm": "i am",
    "i've": "i have",
    "isn't": "is not",
    # "it'd": "it had / it would",
    "it'd've": "it would have",
    # "it'll": "it will", # it shall /
    "it'll've": "it will have", # it shall have /
    # "it's": "it has / it is",
    "let's": "let us",
    "ma'am": "madam",
    "mayn't": "may not",
    "might've": "might have",
    "mightn't": "might not",
    "mightn't've": "might not have",
    "must've": "must have",
    "mustn't": "must not",
    "mustn't've": "must not have",
    "needn't": "need not",
    "needn't've": "need not have",
    "o'clock": "of the clock",
    "oughtn't": "ought not",
    "oughtn't've": "ought not have",
    "shan't": "shall not",
    "sha'n't": "shall not",
    "shan't've": "shall not have",
    # "she'd": "she had / she would",
    "she'd've": "she would have",
    "she'll": "she will", # she shall /
    "she'll've": "she will have", # she shall have /
    # "she's": "she has / she is",
    "should've": "should have",
    "shouldn't": "should not",
    "shouldn't've": "should not have",
    "so've": "so have",
    # "so's": "so as / so is",
    # "that'd": "that would / that had",
    "that'd've": "that would have",
    # "that's": "that has / that is",
    # "there'd": "there had / there would",
    "there'd've": "there would have",
    # "there's": "there has / there is",
    # "they'd": "they had / they would",
    "they'd've": "they would have",
    "they'll": "they will", # they shall /
    "they'll've": "they will have", # they shall have /
    "they're": "they are",
    "they've": "they have",
    "to've": "to have",
    "wasn't": "was not",
    # "we'd": "we had / we would",
    "we'd've": "we would have",
    "we'll": "we will",
    "we'll've": "we will have",
    "we're": "we are",
    "we've": "we have",
    "weren't": "were not",
    "what'll": "what will", # what shall /
    "what'll've": "what will have", # what shall have /
    "what're": "what are",
    # "what's": "what has / what is",
    "what've": "what have",
    # "when's": "when has / when is",
    "when've": "when have",
    "where'd": "where did",
    # "where's": "where has / where is",
    "where've": "where have",
    "who'll": "who will", # who shall /
    "who'll've": "who will have", # who shall have /
    # "who's": "who has / who is",
    "who've": "who have",
    # "why's": "why has / why is",
    "why've": "why have",
    "will've": "will have",
    "won't": "will not",
    "won't've": "will not have",
    "would've": "would have",
    "wouldn't": "would not",
    "wouldn't've": "would not have",
    "y'all": "you all",
    "y'all'd": "you all would",
    "y'all'd've": "you all would have",
    "y'all're": "you all are",
    "y'all've": "you all have",
    # "you'd": "you had / you would",
    "you'd've": "you would have",
    "you'll": "you will", # you shall /
    "you'll've": "you will have", # you shall have /
    "you're": "you are",
    "you've": "you have"
}

contractions_re = re.compile('(%s)' % '|'.join(contractions_dict.keys()))
def expand_contractions(text, contractions_dict=contractions_dict):
    """
    Expand recognized, unambiguous English contractions in text.

    Contraction expansion code from https://stackoverflow.com/questions/19790188/expanding-english-language-contractions-in-python
    
    Parameters
    ----------
    text : str
        Input text to normalize.
    contractions_dict : dict[str, str], optional
        Contraction-to-expansion lookup table. The default is the module table.
    
    Returns
    -------
    str
        Text after substitutions using the module's compiled regex.
    
    """
    def replace(match):
        return contractions_dict[match.group(0)]
    return contractions_re.sub(replace, text)

#%% Functions

# ---------------------------------------------------------------------
# N-gram utilities
# ---------------------------------------------------------------------

def generate_ngrams(tokens, n):
    """
    Yield consecutive n-token windows in their original order.

    Parameters
    ----------
    tokens : iterable of str
        Ordered word or punctuation tokens.
    n : int
        Number of tokens per n-gram; expected to be at least 1.

    Yields
    ------
    tuple[str, ...]
        One n-token tuple for each overlapping window.
    """
    it = iter(tokens)
    window = list(islice(it, n))
    if len(window) == n:
        yield tuple(window)
    for token in it:
        window = window[1:] + [token]
        yield tuple(window)


def count_ngrams(tokens, min_n, max_n):
    """
    Count all contiguous n-grams for each n in an inclusive range.

    Parameters
    ----------
    tokens : list of str
        Ordered tokens from a transcript.
    min_n : int
        Smallest n-gram length, inclusive.
    max_n : int
        Largest n-gram length, inclusive.

    Returns
    -------
    collections.Counter
        Counter of unique n-gram strings
        
    """
    freqs = Counter()
    for n in range(min_n, max_n + 1):
        for ng in generate_ngrams(tokens, n):
            freqs[" ".join(ng)] += 1
    return freqs


# ---------------------------------------------------------------------
# File ingestion
# ---------------------------------------------------------------------

def load_wordlevel_tokens(
    csv_file,
    speaker_role=None,
    do_expand_contractions=False,
    do_keep_punctuation=False,
    use_ellipses=False
):
    """
    Load a word-level transcript and normalize its tokens for counting.

    Parameters
    ----------
    csv_file : str or path-like
        Transcript CSV containing at least 'text' and 'speaker' columns.
    speaker_role : str or int or None, optional
        Speaker label to retain, or one-based index into sorted unique labels;
        None or an empty string includes all speakers.
    do_expand_contractions : bool, optional
        Expand recognized contractions before tokenization. Default False.
    do_keep_punctuation : bool, optional
        Split punctuation into separate tokens instead of removing it. Default False.
        Apostrophes are retained if punctuation is removed.
    use_ellipses : bool, optional
        Preserve three-dot ellipses as one token when punctuation is retained.
        Default False.

    Returns
    -------
    list[str]
        Lowercase tokens in transcript order; returns an empty list when CSV
        loading fails or the requested speaker index exceeds the available count.
        
    """
    try:
        df = pd.read_csv(csv_file, keep_default_na=False)
    except:
        return []
        
    required = {"text", "speaker"}
    if not required.issubset(df.columns):
        raise ValueError(f"{csv_file} missing required columns {required}")

    if speaker_role:
        if type(speaker_role) is str:
            df = df[df["speaker"] == speaker_role]
        elif type(speaker_role) is int:
            speaker_labels = df['speaker'].unique().tolist()
            if speaker_role>len(speaker_labels):
                return []
            speaker_labels.sort()
            speaker_label = speaker_labels[speaker_role-1]
            df = df[df["speaker"] == speaker_label]

    tokens = []

    for txt in df["text"].astype(str): # there should not be na text
        
        if txt.strip() == '.': # skip periods that arent attached to words
            continue
                    
        txt = txt.lower()

        if do_expand_contractions:
            txt = expand_contractions(txt)

        if do_keep_punctuation:
            # add spaces around punctuation
            if not use_ellipses:
                txt = re.sub(r'([^\w\s])', r' \1 ', txt)
            else:
                if '...' in txt:
                    txt = txt.replace('...',' _e_ ')
                txt = re.sub(r'([^\w\s])', r' \1 ', txt)
                if ' _e_ ' in txt:
                    txt = txt.replace('_e_',' ... ')
        else:
            # remove punctuation except apostrophes
            txt = re.sub(r"[^\w\s']", "", txt)

        tokens.extend(txt.split())

    return tokens



def collect_input_files(input_dir=None, files=None, file_list_csv=None, recursive=False):
    """
    Get all wordlevel transcripts from input directory

    Parameters
    ----------
    input_dir : str or None, optional
        Directory searched for filenames containing wordlevel and ending .csv.
    files : list[str] or None, optional
        Explicit paths used when neither input_dir nor file_list_csv is supplied.
        (Input precedence is input_dir, then file_list_csv, then files)
    file_list_csv : str or None, optional
        CSV file that lists transcript paths.
    recursive : bool, optional
        Search subdirectories of input_dir if True. Default False.

    Returns
    -------
    list[str]
        wordlevel transcript files with full paths

    """
    if input_dir:
        if recursive:
            pattern = os.path.join(input_dir, "**", "*wordlevel*.csv")
            return sorted(glob.glob(pattern, recursive=True))
        else:
            pattern = os.path.join(input_dir, "*wordlevel*.csv")
            return sorted(glob.glob(pattern))

    if file_list_csv:
        df = pd.read_csv(file_list_csv)
        return df.iloc[:, 0].dropna().tolist()

    return files or []

# --------
# process roles
# --------
def process_roles_list(roles):
    """
    Standardize selection of speaker roles

    Parameters
    ----------
    roles : list[str]
        Role labels, numeric one-based speaker indices, or ALL/empty strings.

    Returns
    -------
    list[str or int]
        Standardized labels for speaker roles to process
        Empty strings for all speakers, integers for numeric indices, and
        unchanged labels otherwise.
    """
    updated_roles = []
    for role in roles:
        if role == "" or role.upper() == "ALL":
            updated_roles.append("")
            continue
        if role.isdigit():
            updated_roles.append(int(role))
            continue
        updated_roles.append(role) 
        
    return updated_roles
    
# ---------------------------------------------------------------------
# Main processing
# ---------------------------------------------------------------------

def compute_word_freqs(
    files,
    roles,
    min_n_grams,
    max_n_grams,
    do_expand_contractions,
    do_keep_punctuation,
    use_ellipses,
    keep_interviews_separate
    ):
    '''
    Calculate n-gram frequencies for list of files

    Parameters
    ----------
    files : list
        Wordlevel transcript files to process
    roles : list or str
        Speaker identifiers if processing speaker word freqs separately
    min_n_grams : int
        Minimum size of n-gram to include when processing
    max_n_grams : int
        Maximum size of n-gram to include when processing
    do_expand_contractions : bool
        Expand non-ambiguous contractions when possible if True.
    do_keep_punctuation : bool
        Retain punctuation if True. Otherwise, remove punctuation except apostrophes
    use_ellipses : bool
        Keep ellipses when punctuation is retained if True.
    keep_interviews_separate : bool
        Store word frequency results at the file level rather pooling across all files

    Returns
    -------
    results : dict
        Word frequency counts for all files and sets of n-grams

    '''
        
    results = {}

    roles = process_roles_list(roles) # process roles
    
    for role in roles:
        role_key = role if str(role) else "ALL"
        results[role_key] = {}

        for min_n in min_n_grams:
            for max_n in max_n_grams:               
                
                key = f"{min_n}-{max_n}gram"
                results[role_key][key] = Counter()

                for f in files:
                    tokens = load_wordlevel_tokens(
                                f,
                                speaker_role=role,
                                do_expand_contractions=do_expand_contractions,
                                do_keep_punctuation=do_keep_punctuation,
                                use_ellipses=use_ellipses
                            )

                    if keep_interviews_separate:
                        freqs = count_ngrams(tokens, min_n, max_n)
                        results[role_key][key][os.path.basename(f)] = freqs
                    else:
                        results[role_key][key].update(
                            count_ngrams(tokens, min_n, max_n)
                        )

    return results


# ---------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------

def main():
    """
    Parse command-line options, count transcript n-grams, and save JSON.

    Returns
    -------
    None
        Writes the requested JSON file

    """
    parser = argparse.ArgumentParser(
        description="Compute word n-gram frequencies from word-level transcript CSVs"
    )

    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--input_dir", type=str)
    input_group.add_argument("--files", nargs="+")
    input_group.add_argument("--file_list_csv", type=str)

    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively search input_dir for word-level CSV files"
    )
    
    parser.add_argument(
        "--roles",
        type=lambda s: s.split(","),
        default=[""],
        help="Comma-separated speaker roles (default: all speakers)",
    )

    parser.add_argument(
        "--min_n_grams",
        type=lambda s: [int(i) for i in s.split(",")],
        default=[1],
    )

    parser.add_argument(
        "--max_n_grams",
        type=lambda s: [int(i) for i in s.split(",")],
        default=[1],
    )

    parser.add_argument(
        "--do_keep_punctuation",
        action="store_true",
        help="Keep punctuation when computing word n-grams"
    )

    parser.add_argument(
        "--use_ellipses",
        action="store_true",
        help="When keeping punctuation, preserve ellipses as separate punctuation"
    )
    
    parser.add_argument(
        "--do_expand_contractions",
        action="store_true",
        help="Expand contractions before computing word n-grams"
    )

    parser.add_argument("--keep_interviews_separate", action="store_true")

    parser.add_argument("--output_dir", type=str, default=".")
    parser.add_argument("--output_file", type=str, default="word_freqs.json")

    args = parser.parse_args()

    files = collect_input_files(
        input_dir=args.input_dir,
        files=args.files,
        file_list_csv=args.file_list_csv,
        recursive=args.recursive
    )

    if not files:
        raise RuntimeError("No input files found.")

    os.makedirs(args.output_dir, exist_ok=True)

    print(f"Processing {len(files)} word-level transcripts")

    freqs = compute_word_freqs(
        files=files,
        roles=args.roles,
        min_n_grams=args.min_n_grams,
        max_n_grams=args.max_n_grams,
        do_expand_contractions=args.do_expand_contractions,
        do_keep_punctuation=args.do_keep_punctuation,
        use_ellipses=args.use_ellipses,
        keep_interviews_separate=args.keep_interviews_separate,
    )

    out_path = os.path.join(args.output_dir, args.output_file)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(freqs, f, indent=2)

    print(f"Saved results → {out_path}")


if __name__ == "__main__":
    main()
