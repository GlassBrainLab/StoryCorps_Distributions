#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
count_database_magnitude.py

Count the size of the StoryCorps reference sample: the number of
conversations, unique participants, hours of audio, and transcribed words
(reported in the Results when StoryCorps is compared with Switchboard and
CANDOR). Only totals are printed and saved.

- Conversations: unique sc_file_id values in the file list that are also in
  the audio database.
- Participants: unique participant_uuid values linked to those
  conversations. Each conversation lists its participation records
  (gbl_participation_record_uuids), and the participant database maps each
  participation record (gbl_participation_record_uuid) to a participant
  (participant_uuid).
- Hours: sum of gbl_audio_duration_s.
- Words: rows with non-empty text in each conversation's word-level
  transcript (gbl_wordlevel_transcript_path; one word per row).

Inputs
------
--file-list : CSV with an sc_file_id column listing the conversations to
    count (in the manuscript, interview_level_data_db_min_5_samples.csv).
--file-list-filter : keep only file-list rows where COLUMN equals VALUE
    (default: Group=Reference).
--audio-db : CSV with one row per conversation. Columns used: sc_file_id,
    gbl_audio_duration_s, gbl_participation_record_uuids (text containing
    one or more UUIDs), gbl_wordlevel_transcript_path, primary_language,
    sc_created_date.
--participant-db : CSV with one row per participation record. Columns used:
    gbl_participation_record_uuid, participant_uuid.
--path-root : folder that relative transcript paths in the audio database
    are relative to (required unless --skip-words is used). Absolute paths
    are used as they are.
--replace-prefix OLD NEW : optional; rewrite transcript paths that start with
    OLD to start with NEW (applied after --path-root), e.g. to read a
    mounted copy of the archive.
Each word-level transcript is a CSV with a "text" column.

Outputs
-------
<out-dir>/<out-name>.json and .csv : the totals (conversations,
    unique_participants, hours, words, and checks such as the number of
    conversations without a word count). The default out-name is
    database_magnitude_pnas_reference.
<out-dir>/word_counts_by_file.csv : word count of each transcript, kept as a
    cache so a rerun only reads new or moved transcripts. It contains
    transcript paths, so don't share it.

Example
-------
    python count_database_magnitude.py --workers 16 \\
        --file-list data/interview_level_data_db_min_5_samples.csv \\
        --audio-db data/storycorps_audio_database.csv \\
        --participant-db data/storycorps_participants_database.csv \\
        --path-root /path/to/archive_parent_folder --out-dir results

Pipeline stage
--------------
Summary step, after the reference sample is selected (see the README). It
reads every word-level transcript, so it is best run on a machine with
several CPUs (--workers) and fast access to the transcripts.

Common problems
---------------
- Many "not found" conversations: the file list and audio database use
  different sc_file_id values (e.g. a different database version).
- Many conversations missing a word count: --path-root (or
  --replace-prefix) doesn't point at the transcripts, so they can't be read.
  The cached counts are kept per path, so fixing the path triggers a recount.
- Multiprocessing errors on Windows/macOS when run cell by cell: run the
  script from the command line instead.

Attribution
-----------
pandas, numpy.

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import json
import os
import re
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd

# %% Settings
UUID_RE = re.compile(r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
AUDIO_COLUMNS = ['sc_file_id', 'gbl_audio_duration_s', 'gbl_participation_record_uuids',
                 'gbl_wordlevel_transcript_path', 'primary_language', 'sc_created_date']


# %% Helper functions
def count_words(path):
    """Number of rows with non-empty text in a word-level transcript (None if it can't be read)."""
    try:
        text = pd.read_csv(path, usecols=['text'], keep_default_na=False, dtype=str)['text']
        return int((text.str.strip() != '').sum())
    except Exception:
        return None


def get_word_counts(audio, out_dir, workers, path_root, replace_prefix):
    """Word count for each sc_file_id, cached in out_dir/word_counts_by_file.csv."""
    cache_path = os.path.join(out_dir, 'word_counts_by_file.csv')
    paths = audio.set_index('sc_file_id')['gbl_wordlevel_transcript_path'].fillna('').astype(str).str.strip()
    # resolve relative paths against path_root
    relative = (paths != '') & ~paths.str.startswith('/')
    paths[relative] = path_root.rstrip('/') + '/' + paths[relative]
    if replace_prefix:
        old, new = replace_prefix
        paths = paths.where(~paths.str.startswith(old), new + paths.str[len(old):])
    # reuse cached counts whose path hasn't changed
    cache = pd.read_csv(cache_path, dtype={'sc_file_id': str}).set_index('sc_file_id') \
        if os.path.exists(cache_path) else pd.DataFrame(columns=['path', 'n_words'])
    cached = cache['n_words'].dropna()
    cached = cached[cache.loc[cached.index, 'path'] == paths.reindex(cached.index)]
    todo = paths[(paths != '') & ~paths.index.isin(cached.index)]
    print(f'Word counts: {len(cached)} cached, {len(todo)} transcripts to read '
          f'({(paths == "").sum()} conversations have no transcript path)', flush=True)
    counts = {}
    if len(todo):
        t_start = time.time()
        with Pool(workers) as pool:
            for i, n in enumerate(pool.imap(count_words, todo.to_list(), chunksize=50)):
                counts[todo.index[i]] = n
                if (i + 1) % 2000 == 0:
                    rate = (i + 1) / (time.time() - t_start)
                    print(f'  ...{i + 1}/{len(todo)} ({rate:.0f} files/s)', flush=True)
    result = pd.Series({**cached.to_dict(), **counts}, dtype=float).reindex(paths.index)
    # keep cached rows for conversations outside this run
    new_cache = pd.DataFrame({'path': paths, 'n_words': result})
    old_rows = cache.loc[~cache.index.isin(new_cache.index), ['path', 'n_words']]
    pd.concat([old_rows, new_cache]).to_csv(cache_path, index_label='sc_file_id')
    return result


def year_of(dates, fn):
    """Earliest or latest (fn = min or max) year in a column of dates, or None if there are none."""
    years = pd.to_datetime(dates, errors='coerce', utc=True).dt.year.dropna()
    return int(fn(years)) if len(years) else None


def summarize(audio, record_to_participant, words):
    """Totals for the conversations in the audio table."""
    record_uuids = audio['gbl_participation_record_uuids'].fillna('').astype(str).map(UUID_RE.findall)
    all_records = {r.lower() for recs in record_uuids for r in recs}
    matched = all_records & set(record_to_participant.index)
    participants = set(record_to_participant.loc[list(matched)].dropna())
    w = words.reindex(audio['sc_file_id'])
    return {
        'conversations': int(audio['sc_file_id'].nunique()),
        'unique_participants': len(participants),
        'participation_records': len(all_records),
        'participation_records_not_in_participant_db': len(all_records - matched),
        'conversations_missing_duration': int(audio['gbl_audio_duration_s'].isna().sum()),
        'hours': round(float(audio['gbl_audio_duration_s'].sum() / 3600), 1),
        'mean_minutes_per_conversation': round(float(audio['gbl_audio_duration_s'].mean() / 60), 1),
        'words': int(w.sum()),
        'conversations_with_word_count': int(w.notna().sum()),
        'conversations_missing_word_count': int(w.isna().sum()),
        'primary_languages': int(audio['primary_language'].dropna().nunique()),
        'first_recording_year': year_of(audio['sc_created_date'], min),
        'last_recording_year': year_of(audio['sc_created_date'], max),
    }


# %% Main
def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--file-list', required=True,
                        help='CSV with an sc_file_id column; only those conversations are counted')
    parser.add_argument('--file-list-filter', default='Group=Reference', metavar='COLUMN=VALUE',
                        help='keep only --file-list rows where COLUMN equals VALUE (default: Group=Reference; '
                             'use "" to keep every row)')
    parser.add_argument('--audio-db', required=True, help='CSV with one row per conversation')
    parser.add_argument('--participant-db', required=True, help='CSV with one row per participation record')
    parser.add_argument('--path-root', default=None,
                        help='folder that relative transcript paths in the audio database are relative to')
    parser.add_argument('--replace-prefix', nargs=2, metavar=('OLD', 'NEW'), default=None,
                        help='rewrite transcript paths starting with OLD to start with NEW (after --path-root)')
    parser.add_argument('--skip-words', action='store_true', help='skip the transcript word count')
    parser.add_argument('--workers', type=int, default=16, help='processes reading transcripts (default: 16)')
    parser.add_argument('--out-dir', default='results', help='folder where the totals are saved (default: results)')
    parser.add_argument('--out-name', default='database_magnitude_pnas_reference',
                        help='base name of the .json/.csv with the totals (default: database_magnitude_pnas_reference)')
    args = parser.parse_args()
    if not args.skip_words and args.path_root is None:
        parser.error('--path-root is needed to find the transcripts (or use --skip-words)')
    os.makedirs(args.out_dir, exist_ok=True)

    # Load the audio database (only the columns needed)
    print(f'Loading {args.audio_db}...', flush=True)
    audio = pd.read_csv(args.audio_db, usecols=AUDIO_COLUMNS, dtype={'sc_file_id': str}, low_memory=False)
    audio['gbl_audio_duration_s'] = pd.to_numeric(audio['gbl_audio_duration_s'], errors='coerce')
    duplicate_count = audio['sc_file_id'].duplicated().sum()
    if duplicate_count:
        print(f'WARNING: dropping {duplicate_count} rows with duplicate sc_file_id', flush=True)
        audio = audio.drop_duplicates('sc_file_id')

    # Keep only the conversations in the file list
    print(f'Loading {args.file_list}...', flush=True)
    file_list = pd.read_csv(args.file_list, dtype=str, low_memory=False)
    if args.file_list_filter:
        column, value = args.file_list_filter.split('=', 1)
        file_list = file_list[file_list[column].str.strip() == value]
    ids = set(file_list['sc_file_id'].dropna().str.strip())
    audio = audio[audio['sc_file_id'].str.strip().isin(ids)]
    print(f'File list: {len(file_list)} rows, {len(ids)} unique sc_file_id; {len(audio)} found in the audio '
          f'database ({len(ids) - len(audio)} not found)', flush=True)

    # Map participation records to participants
    print(f'Loading {args.participant_db}...', flush=True)
    participants = pd.read_csv(args.participant_db, usecols=['gbl_participation_record_uuid', 'participant_uuid'],
                               dtype=str)
    record_to_participant = participants.dropna(subset=['gbl_participation_record_uuid']) \
        .assign(record=lambda d: d['gbl_participation_record_uuid'].str.strip().str.lower()) \
        .drop_duplicates('record').set_index('record')['participant_uuid'].str.strip()

    # Count words
    if args.skip_words:
        words = pd.Series(np.nan, index=audio['sc_file_id'])
    else:
        words = get_word_counts(audio, args.out_dir, args.workers, args.path_root, args.replace_prefix)

    # Totals
    summary = summarize(audio, record_to_participant, words)
    table = pd.Series(summary, name='value')
    print('\n' + table.to_string())
    out_base = os.path.join(args.out_dir, args.out_name)
    with open(out_base + '.json', 'w') as f:
        json.dump(summary, f, indent=2)
    table.to_csv(out_base + '.csv', index_label='measure')
    print(f'\n{summary["conversations"]:,} conversations featuring {summary["unique_participants"]:,} unique '
          f'participants, totaling {summary["hours"]:,.0f} hours and {summary["words"]:,} words.')
    print(f'Saved to {out_base}.json/.csv')


if __name__ == '__main__':
    main()
