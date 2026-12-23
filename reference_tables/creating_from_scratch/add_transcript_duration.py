"""
Post-processing step: adds transcript durations (in seconds) to the audio database table.

STAGE 2b of the creating_from_scratch pipeline. Run after add_audio_duration.py
and before clean_up_audio_table.py.

For each record in the audio database, this script reads the two transcript output files
(word-level CSV and speaker-level TXT produced by the transcription pipeline) to determine
their span duration, then adds those values to the audio table. This has a shorter runtime
than add_audio_duration.py but still expects all transcript file paths in the table to have
been verified first.

Files that fail (file not found, read error) are logged to a separate output CSV.

INPUTS:
    - storycorps_audio_database_MMDDYYYY_duration_added.csv
    (NOTE: this is the audio table with audio_duration_sec; output of add_audio_duration.py)
    - MOUNT: set at the top of this script to match your environment (e.g. netfiles, Volumes, etc.)
    - transcript files referenced in the audio table must be accessible at their listed paths

OUTPUTS:
    - storycorps_audio_database_MMDDYYYY_duration_added_xscript_durations_added.csv
    - failed_files_xscript_duration.csv

NOTE: all reads/writes use escapechar='\\' and quoting=csv.QUOTE_NONNUMERIC to prevent
    ...field splitting (commas in descriptions)
    ...quote corruption
    ...JSON list corruption (participant UUID lists)
    ...and special character issues

RESOURCE SETTINGS:
    - MOUNT: set to 'netfiles' (VACC), 'Volumes' (local Mac mount), or whatever you need
    (NOTE: no leading slash here!)

EXAMPLE:
    python add_transcript_duration.py
    # Update MOUNT and audio_db_file in the __main__ block before running

WARNINGS:
    - ensure all transcript paths in the table are correct before running; records with NaN
      transcript paths will be skipped and logged as failures
    - MOUNT here does not use a leading slash (unlike add_audio_duration.py); verify consistency
      with your environment

DEPENDENCIES:
    pandas (https://pandas.pydata.org/, BSD 3-Clause License)

Author: kirsten.bonson@uvm.edu; assistance piecemeal from Claude.ai
"""

import os
import csv
import pandas as pd

MOUNT = 'netfiles'
# MOUNT = 'Volumes'
FAILED_FILES = []

def find_file_duration(xscript_path):
    read_path = f'/{MOUNT}/{xscript_path}'

    _, fname = os.path.split(xscript_path)
    _, ext = os.path.splitext(fname)

    if ext == '.csv':
        try:
            xscript_df = pd.read_csv(read_path, escapechar='\\')

        except Exception as error:
            print(f'WARNING: failed to read file | {error}')
            FAILED_FILES.append(fname)
            
            return

        file_start_s = min(xscript_df.start.values.tolist())
        file_stop_s = max(xscript_df.end.values.tolist())

    elif ext == '.txt':
        # df = pd.read_csv(read_path, sep='\s+', header=None)
        # NOTE: while pandas CAN parse TXT files, no delimiter option is working for me
        # without erroring or shoving all line text into a single record, so might as well
        # parse the old fashioned way
        data = []
        try:
            with open(read_path, 'r') as f:
                for line in f:
                    parts = line.strip().split(None, 3)  # split on whitespace, max 3 splits
                    if len(parts) == 4:
                        data.append(parts)

            df = pd.DataFrame(data, columns=['start', 'end', 'speaker', 'text'])

            # convert numeric columns
            df['start'] = pd.to_numeric(df['start'])
            df['end'] = pd.to_numeric(df['end'])

            file_start_s = df['start'].iloc[0]
            file_stop_s = df['end'].iloc[-1]

        except Exception as error:
            print(f'WARNING: failed to read file | {error}')
            FAILED_FILES.append(fname)
            
            return

    else:
        print(f'WARNING: extension {ext} not supported, please manually review this file')
        return
    
    try:
        duration_s = file_stop_s - file_start_s
        print(f'   ...duration found!')

        return duration_s
    
    except Exception as error:
        print(f'WARNING: duration failed to be found | {error}')
        print(f'   ...file will be added to failed files log')
        FAILED_FILES.append(xscript_path)

    return
    
def add_transcript_durations(audio_db_file, audio_df, output_dir):
    print(f'\nBeginning process to add transcript durations to audio database table')

    total_records = len(audio_df)
    total_files_to_get_duration = total_records * 2
    print(f'\nA total of {total_records} audio records to process, each with 2 transcription files')
    print(f'   ...for a total of {total_files_to_get_duration} files from which to get durations')

    audio_df_w_durations = audio_df.copy()
    audio_df_w_durations['wordlvl_xscript_duration_s'] = None
    audio_df_w_durations['speakerlvl_xscript_duration_s'] = None

    # for each record in the table, work through each of the two transcription files
    # and add durations for each
    for i, row in audio_df_w_durations.iterrows():
        audio_fname = row.audio_file_name
        print(f'\nProcessing file {audio_fname}')

        wordlvl_xscript_path = row.word_lvl_xscript_path
        speakerlvl_xscript_path = row.speaker_lvl_xscript_path

        # if we haven't yet scrubbed corrupted or too short audio files from the database yet,
        # then some of the path entries are NaN
        if type(wordlvl_xscript_path) is float or type(speakerlvl_xscript_path) is float:
            print(f'WARNING: at least 1 transcript file missing for {audio_fname}')
            print(f'   ...have you removed corrupted/too short audio file records yet?')
            print(f'   ...this record will be ignored and file name added to failed files log')
            FAILED_FILES.append(audio_fname)
            continue

        print(f'   ...finding duration for word-level transcript file')
        audio_df_w_durations.at[i, 'wordlvl_xscript_duration_s'] = find_file_duration(wordlvl_xscript_path)

        print(f'   ...finding duration for speaker-level transcript (i.e. diarized_transcript) file')
        audio_df_w_durations.at[i, 'speakerlvl_xscript_duration_s'] = find_file_duration(speakerlvl_xscript_path)

    print(f'\nProcess complete!')

    save_name = os.path.split(audio_db_file)[1].replace('.csv', '_xscript_durations_added.csv')
    save_name = os.path.join(output_dir, save_name) 
    print(f'\nSaving updated database table to {save_name}')
    audio_df_w_durations.to_csv(save_name, index=False, quoting=csv.QUOTE_NONNUMERIC, escapechar='\\')

    if len(FAILED_FILES) > 0:
        print(f'\nA total of {len(FAILED_FILES)} files failed to be processed')
        save_name = os.path.join(output_dir, 'failed_files_xscript_duration.csv')
        print(f'   ...failed files will be written to {save_name}')
        with open(save_name, 'w') as fout:
            writer = csv.writer(fout)
            writer.writerows([[x] for x in FAILED_FILES])

    else:
        print(f'   ...all files successfully processed')

if __name__ == '__main__':
    output_dir = './'

    audio_db_file = os.path.join(output_dir, 'storycorps_audio_database_MMDDYYYY_duration_added.csv')  # update to match your file

    audio_df = pd.read_csv(audio_db_file, escapechar='\\')

    add_transcript_durations(audio_db_file, audio_df, output_dir)

    