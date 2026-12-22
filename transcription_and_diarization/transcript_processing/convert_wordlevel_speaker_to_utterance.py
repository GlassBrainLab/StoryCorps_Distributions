# -*- coding: utf-8 -*-
"""
Convert word-level csv transcript to utterance-level diarized transcript format txt

Speaker labels were mapped on wordlevel transcripts (CSVs). This script 
converts those wordlevel transcripts to similar format as the diarized transcripts (utterance level).

This script uses logic to decide which speaker label to assign for the entire utterance.
Each utterance is assigned a speaker label based on the majority speaker across
time or words in that utterance.
- If the original diarization file is available, then utterances are defined based on the times associated 
with the original diarized utterance times.
-- The majority speaker is the speaker with the most speaking time (or words) within the utterance.
--- Different thresholds can be set for defining majority speaker (the default is 0.5)
--- If the threshold is not met, then the utterance is split up according to the word-level speaker labels

Can be run from the command line with input of folder or list of files. 

========================================
Example command-line usages:
========================================
Process an entire directory:
    
python "convert_wordlevel_transcript_to_utterance.py" \
    --input_dir "your_path_here" \
    --diarization_dir "your_path_here" \
    --output_dir "your_path_here" \
    --progress_every 1

----------------------------------------
Process an entire directory recursively:
    
python convert_wordlevel_transcript_to_utterance.py \
  --input_dir /path/to/transcripts \
  --recursive \
  --progress_every 50

----------------------------------------
Using batch jobs on computing cluster partition: Process nested directories and write out new files

for INDEX1 in {a..z}; do for INDEX2 in {a..z}; do sbatch \
        --partition=general \
        --nodes=1 \
        --ntasks=1 \
        --mem=2G --time=01:00:00 \
        --job-name="transcript_${INDEX1}_${INDEX2}" \
        --wrap="python convert_wordlevel_speaker_to_utterance.py \
            --input_dir /your_path_here/${INDEX1}/${INDEX2} \
            --diarization_dir /your_path_here/${INDEX1}/${INDEX2} \
            --output_dir /your_path_here/${INDEX1}/${INDEX2} \
            --progress_every 500 \
            --overwrite \
            --recursive \
            --nested \
            --write_wordlevel \
            --write_diarized"; done; done


----------------------------------------
Process files listed in a CSV:
    
python convert_wordlevel_transcript_to_utterance.py \
  --input_file_list transcript_paths.csv \
  --output_dir utterance_outputs

---------------------------------------
Process a specific set of files 
(and overwrite any existing outputs):
    
python convert_wordlevel_transcript_to_utterance.py \
  --input_files a.csv b.csv c.csv \
  --overwrite
  
========================================

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% import packages

import glob
import os
import sys
import pandas as pd
import argparse
import numpy as np
import difflib

pd.options.mode.chained_assignment = None # default='warn'

#%% helper functions

def utts_to_df(full_diarized_transcript_filename, drop_none = False):
    '''
    Load utterance-level diarized transcript text file into DataFrame format. 
    Text file should have columns 'Start', 'End', 'Speaker', and 'Text'
    
    Parameters
    ----------
    full_diarized_transcript_filename : str
        File name and path for transcript text file
    drop_none : bool, optional
        Remove utterances that had no speaker label applied if True. Default is False.
        
    Returns
    -------
    diarized_df : pd.DataFrame
        DataFrame of transcript with columns 'start', 'end', 'speaker', 'text'
        
    ''' 
    
    with open(full_diarized_transcript_filename,'r',encoding='utf-8') as f:
        lines = f.readlines()
    lines_split = [line.split() for line in lines]
    starts = [line[0] for line in lines_split]
    ends = [line[1] for line in lines_split]
    spkrs = [line[2] for line in lines_split]
    text = [' '.join(line[3:]) for line in lines_split]
        
    diarized_df = pd.DataFrame([starts, ends, spkrs, text])
    diarized_df = diarized_df.transpose()
    diarized_df.columns = ['start', 'end', 'speaker', 'text']
    if drop_none:
        diarized_df = diarized_df[diarized_df['speaker'] != 'None']
        
    diarized_df['text'] = diarized_df['text'].astype(str)
    diarized_df['speaker'] = diarized_df['speaker'].astype(str)
    diarized_df['start'] = diarized_df['start'].astype(float)
    diarized_df['end'] = diarized_df['end'].astype(float)
    
    return diarized_df

def words_to_df(word_file):
    '''
    Load word-level diarized transcript csv file into DataFrame format. 
    Text file should have columns 'start','end','speaker','text'.

    Parameters
    ----------
    word_file : str
        File name and path for transcript csv file

    Returns
    -------
    word_df : pd.DataFrame
        DataFrame of transcript with columns 'start', 'end', 'speaker', 'text'

    '''
    
    word_df = pd.read_csv(word_file, keep_default_na=False)
    word_df['text'] = word_df['text'].astype(str)
    word_df['speaker'] = word_df['speaker'].astype(str)    
    word_df['start'] = word_df['start'].astype(float)
    word_df['end'] = word_df['end'].astype(float)
    return word_df 

def txt_to_df(full_diarized_transcript_filename, drop_none = False):
    '''
    Load utterance-level diarized transcript text file into DataFrame format. Text file should have columns 'Start', 'End', 'Speaker', and 'Text'
    
    Parameters
    ----------
    full_diarized_transcript_filename : str
        File name and path for transcript text file
    drop_none : bool, optional
        Remove utterances that had no speaker label applied if True. Default is False.
    
    Returns
    -------
    diarized_df : pd.DataFrame
        DataFrame of transcript with columns 'start', 'end', 'speaker', 'text'
        
    '''
    with open(full_diarized_transcript_filename,'r',encoding='utf-8') as f:
        lines = f.readlines()
    lines_split = [line.split() for line in lines]
    starts = [line[0] for line in lines_split]
    ends = [line[1] for line in lines_split]
    spkrs = [line[2] for line in lines_split]
    text = [' '.join(line[3:]) for line in lines_split]

    diarized_df = pd.DataFrame([starts, ends, spkrs, text])
    diarized_df = diarized_df.transpose()
    diarized_df.columns = ['start', 'end', 'speaker', 'text']
    if drop_none:
        diarized_df = diarized_df[diarized_df['speaker'] != 'None']
    return diarized_df

def compare_lists(list1, list2):
    """
    Compare two lists of strings and return substitutions, insertions, and deletions.
    
    Parameters
    ----------
    list1 : list
        list of ordered strings
    list2 : list
        list of ordered strings
    
    Returns
    -------
    substitutions : list
        list of string substitutions
    insertions : list
        list of string insertions
    deletions : list
        list of string deletions
    matches : list
        list of string matches
        
    """
    # Create a SequenceMatcher object
    matcher = difflib.SequenceMatcher(None, list1, list2)

    # Prepare empty lists
    substitutions=[]
    insertions=[]
    deletions=[]
    matches=[]
    # Iterate over the opcodes
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'replace':
            # print(f"Substitution: {list1[i1:i2]} -> {list2[j1:j2]}")
            substitutions.append((i1,i2,list1[i1:i2],j1,j2,list2[j1:j2]))
        elif tag == 'delete':
            # print(f"Deletion: {list1[i1:i2]}")
            deletions.append((i1,i2,list1[i1:i2]))
        elif tag == 'insert':
            # print(f"Insertion: {list2[j1:j2]}")
            insertions.append((j1,j2,list2[j1:j2]))
        elif tag == 'equal':
            # Matching elements (optional to display)
            matches.append((i1,i2,list1[i1:i2]))
            pass
    return substitutions, insertions, deletions, matches 

def convert_wordlevel_to_utterance(
    word_file,
    diarization_file,
    outdir,
    write_word_level=False, # if true, write out wordlevel results with utterance level speaker labels
    write_utterance_level=True, # if true, write out utterance level results with updated speaker labels
    utterance_prop=0.50, # proportion of the utterance required to be labeled with majority speaker
    majority_method='time', # whether majority proportion is calcuated using time or words
    do_return_log=False, # if true, return log of speaker mapping changes
    do_print_details=False
):
    """
    Convert a single word-level transcript CSV to an utterance-level TXT file.
    
    Parameters
    ----------
    word_file : str
        Path to word-level transcript
    diarization_file : str
        Path to utterance-level transcript
    outdir : str
        Path to save outputs
    write_word_level : bool, optional
        Save word level results with utterance level speaker labels if True. Default is False.
    write_utterance_level : bool, optional
        Save utterance-level results with any updated speaker labels if True. Default is True
    utterance_prop : float, optional
        Proportion of the utterance required to be labeled with the majority speaker. Default is 0.50.
    majority_method : str, optional
        Method to use to calculate majority proportion, as 'time' or 'words'. Default is 'time'
    do_return_log : bool, optional
        Return log of any speaker label changes if True. Default is False
    do_print_details : bool, optional
        Print any speaker label changes if True. Default is False.
        
    Returns
    -------
    new_word_df : pd.DataFrame or empty list
        DataFrame of word-level transcript with any adjusted speaker labels
    new_utt_df : pd.DataFrame or empty list
        DataFrame of utterance-level transcript with any adjusted speaker labels
    updates_list : list of dicts
        List of updates made to speaker labels made to utterance-level speaker labels
    
    """

    # set up log for updates
    updates_list = []
    
    if do_print_details:
        print('\n... loading wordlevel transcript')
    
    # load word dataframe
    word_file_name = os.path.basename(word_file) 
    
    word_df = words_to_df(word_file)
    
    new_word_df = word_df.copy() # save copy of word df, to make changes to

    # calculate word durations - used to assign majority speaker later
    if majority_method == 'time':
        word_df['duration'] = word_df['end'] - word_df['start']
    
    
    # Use diarization file to join words into utterances

    if do_print_details:
        print('\n... loading diarized transcript')
    
    # load diarization segments
    utt_df = utts_to_df(diarization_file)
    
    new_utt_df = utt_df.copy() # save copy utt dataframe, to make changes to
    
    if do_print_details:
        print('\n... converting diarized transcript to words')
    
    # convert utterance file to words
    utt_df['words'] = utt_df['text'].str.split()
    utt_df['utt_index'] = list(np.arange(0,len(utt_df)))
    word_utt_df = utt_df.explode('words', ignore_index=True)

    if do_print_details:
        print('\n... making word-by-word comparison')
    
    # begin word-by-word comparison
    words_from_utt_list = word_utt_df['words'].to_list()
    words_from_words_list = word_df['text'].to_list()
    
    # use difflib to compare word sequences
    word_subs, words_only_in_words, words_only_in_utts, words_in_both = compare_lists(words_from_utt_list, words_from_words_list)
    
    if len(word_subs + words_only_in_words + words_only_in_utts)!=0:  
        if do_print_details:
            print(f'Cannot map speakers due to differences in words!')
            print('subs:')
            print(word_subs)
            print('words only in wordlevel transcript:')
            print(words_only_in_words)
            print('words only in diarized transcript:')
            print(words_only_in_utts)
        
        updates_list.append({'file':word_file_name,
                             'error':'difference in words between wordlevel and diarized transcripts'})
        
        if not do_return_log:
            return [],[]
        else:
            return [],[],updates_list
    
    if do_print_details:
        print('\n... updating speaker labels at the utterance-level')
    
    # replace utterance speaker labels with wordlevel speaker labels
    word_utt_df['new_speaker'] = word_df['speaker'].to_list()
    
    # assign majority speaker for each utterance: update new_utt_df 
    utt_index_to_split = []
    for utt_index,utt_data in utt_df.iterrows():
        
        # get all speakers
        word_speakers = word_utt_df['new_speaker'].loc[word_utt_df['utt_index']==utt_index].unique().tolist()
        utt_speaker = utt_data['speaker'] 
        
        if len(word_speakers)==1:
            
            if utt_speaker == word_speakers[0]:
                # no update necessary
                continue
            else:
                # update utt_df (replace speaker label)
                new_utt_df['speaker'].loc[utt_index] = word_speakers[0]

        else: # find majority speaker
            
            if majority_method == 'time':
                
                # get speaking time per speaker
                speaker_word_durations = word_df.loc[word_utt_df['utt_index']==utt_index].groupby(['speaker'])[['duration']].sum().reset_index()
                
                # get the majority time and speaker
                majority_time = speaker_word_durations['duration'].loc[:].max()
                majority_index = speaker_word_durations['duration'].loc[:].idxmax() 
                majority_speaker = speaker_word_durations['speaker'].iloc[majority_index]
                # get majority proportion of speaker time
                
                majority_prop = majority_time/speaker_word_durations['duration'].loc[:].sum()

            elif majority_method == 'words':
                
                # get word count per speaker
                speaker_word_counts = word_df.loc[word_utt_df['utt_index']==utt_index].groupby(['speaker']).size().reset_index()
                
                # get the majority time and speaker
                majority_count = speaker_word_counts['value'].loc[:].max()
                majority_index = speaker_word_durations['value'].loc[:].idxmax() 
                majority_speaker = speaker_word_durations['speaker'].iloc[majority_index]
                      
                # get majority proportion of speaker time
                majority_prop = majority_count/speaker_word_counts['value'].loc[:].sum()
    
            # determine if meets threshold to define entire utterance as speaker
            if majority_prop > utterance_prop:
                new_utt_df['speaker'].loc[utt_index] = majority_speaker
                
                update_dict = {'file':word_file_name,
                                     'utt_index':utt_index,
                                     'utt_text': utt_data['text'],
                                     'majority_speaker_proportion':majority_prop,
                                     'majority_method':majority_method,
                                     'original_speaker_count':len(word_speakers),
                                     'updated_speaker_count':1,
                                     'original_speakers':word_speakers, 
                                     'updated_speakers':majority_speaker,
                                     'updated_utt_text':'N/A'}
                updates_list.append(update_dict)
                
                if do_print_details:
                    print(f'\n... ... assigned majority speaker {majority_speaker}:')
                    print(utt_data['text'])
                
            else:
                # does not meet majority, so using word speaker labels, which may split utterance
                new_utt_df['speaker'].loc[utt_index] = word_speakers
                utt_index_to_split.append(utt_index)     
                
                if do_print_details:
                    print(f'\n... ... does not meet criteria for majority speaker {majority_speaker}:{np.round(majority_prop,2)}":')
                
    # split utterances according to speaker: finish updates to new utt_df   
    if len(utt_index_to_split)>0:
        
        if do_print_details:
            print(f'\n... ... planning to split according to speakers for {len(utt_index_to_split)} utterances')
        
        # gather new data
        new_data_list = []
        for utt_index in utt_index_to_split:
            
            # original utt_speakers
            utt_speakers = new_utt_df['speaker'].loc[utt_index]
            # original utt text
            utt_text = new_utt_df['text'].loc[utt_index]
            
            # create new data for each speaker at utt_index_to_split
            words_to_split_df = word_df.loc[word_utt_df['utt_index']==utt_index,:].copy()
            
            # create a group ID that increments when label changes
            words_to_split_df['group'] = (words_to_split_df['speaker'] != words_to_split_df['speaker'].shift()).cumsum()
            
            # group by the new group ID and aggregate
            split_utts_df = words_to_split_df.groupby(['group', 'speaker'], as_index=False).agg({
                    'text': ' '.join,  # Concatenate strings with a space
                    'start': 'min', 
                    'end': 'max' 
                    })
            
            split_utts_index = np.arange(utt_index,utt_index+len(split_utts_df))
            split_utts_df['new_utt_index'] = split_utts_index 
            split_utts_df.sort_values(by='new_utt_index',inplace=True)
            split_utts_df.set_index('new_utt_index',inplace=True)
            split_utts_df.index.name = 'index'
            split_utt_speakers = split_utts_df['speaker'].unique().tolist()
            
            update_dict = {'file':word_file_name,
                                 'utt_index':utt_index,
                                 'utt_text': utt_text,
                                 'majority_speaker_proportion':np.nan,
                                 'majority_method':majority_method,
                                 'original_speaker_count': len(utt_speakers),
                                 'updated_speaker_count':len(split_utt_speakers),
                                 'original_speakers':utt_speakers, 
                                 'updated_speakers':split_utt_speakers,
                                 'updated_utt_text':split_utts_df['text'].to_list()}
            updates_list.append(update_dict)
                
            new_data_list.append(split_utts_df)
            
            if do_print_details:
                print(f'\n... ... ... expected split for utt index {utt_index}:')
                print('... ... ... ... words to split:')
                print(words_to_split_df)
                print('... ... ... ... utterance split:')
                print(split_utts_df)

        if do_print_details:
            print(f'\n... ... inserting {len(utt_index_to_split)} split utterances into dataframe')
            print(f'\n... ... utt index to split: {utt_index_to_split}')

        
        # build new dataframe
        
        # portion data between insertions
        part_starts=utt_index_to_split.copy()
        part_starts=[start+1 for start in part_starts]
        part_starts.insert(0,0)
        part_ends = utt_index_to_split.copy()
        # part_ends=[end-1 for end in part_ends]
        part_ends.insert(len(part_ends),len(new_utt_df))  
        if do_print_details:
            print(part_starts)
            print(part_ends)
        
        # build new dataframe using portions
        updated_utt_parts = []
        added_index_count=0 # keep track of how many additional index have been added
        for new_data_index,(part_start,part_end) in enumerate(zip(part_starts,part_ends)):
            
            existing_df = new_utt_df.iloc[part_start:part_end,:].copy()
            existing_df.index = existing_df.index + added_index_count
            updated_utt_parts.append(existing_df[['start','end','speaker','text']])
            
            if new_data_index<=len(new_data_list)-1:
                new_df = new_data_list[new_data_index] #number of rows = number of utterances that single utterance was split into
                new_df.index = new_df.index + added_index_count
                updated_utt_parts.append(new_df[['start','end','speaker','text']])
                
                added_index_count+=len(new_df)-1 # subtract one because replacing one existing utterance with one portion
            
        updated_utt_df = pd.concat(updated_utt_parts)
        # confirm unique index values
        if len(updated_utt_df.index.unique().tolist()) != len(updated_utt_df):
            if do_print_details:
                print(f' did not build new dataframe properly')
            
                input("Press Enter to continue to ...")
            
        new_utt_df = updated_utt_df.copy()
            
        if do_print_details:
            print(f'\n... ... split utterances inserted successfully')        
        
        
    if do_print_details:
        print('\n... updating speaker labels at the word-level')
    
    # assign utterance speaker for each word: update new_word_df
    # convert utterance file to words
    new_utt_df['words'] = new_utt_df['text'].str.split()
    new_utt_df['utt_index'] = list(np.arange(0,len(new_utt_df)))
    new_word_utt_df = new_utt_df.explode('words', ignore_index=True)
    
    # replace wordlevel speaker labels with utterance-level speaker labels
    new_word_df['speaker'] = new_word_utt_df['speaker'].to_list()        
 
    # Write output (diarized)
    if write_utterance_level:
        outfile = os.path.join(outdir,word_file_name.replace('wordlevel_transcript.csv','diarized_transcript.txt'))
        if do_print_details:
            print(f'... writing diarized transcript to: \n{outfile}')
        with open(outfile, "w", encoding="utf-8") as f:
            for _, row in new_utt_df.iterrows():
                speaker = row["speaker"] if pd.notna(row["speaker"]) else "None"
                line = f"{row['start']:.2f} {row['end']:.2f} {speaker} {row['text']}\n"
                f.write(line)      
              
    # Write output (wordlevel)
    if write_word_level:       
        outfile = os.path.join(outdir,word_file_name)
        if do_print_details:
            print(f'... writing wordlevel transcript to: \n{outfile}')
        new_word_df = new_word_df[['text','start','end','score','speaker']]
        new_word_df.to_csv(outfile,encoding='utf-8',index=False)
    
    if not do_return_log:
        return new_word_df,new_utt_df
    else:
        return new_word_df,new_utt_df,updates_list
    
def gather_files_from_input_dir(input_dir,file_extension="*_wordlevel_transcript.csv",use_recursive=True):
    '''
    Gather files from input directory
    
    Parameters
    ----------
    input_dir : str
        Path to directory
    file_extension : str
        File suffix/extension to search for
    use_recursive : bool
        Search recursively if True. Default is True.
    
    Returns
    -------
    list
        Paths to files gathered from input directory
        
    '''
    if use_recursive:
        return glob.glob(
            os.path.join(input_dir, "**", file_extension),
            recursive=use_recursive,
        )
    else:
        return glob.glob(
            os.path.join(input_dir, file_extension),
            recursive=use_recursive,
        )        


def gather_files_from_csv(csv_path):
    '''
    Read list of files to process from a csv

    Parameters
    ----------
    csv_path : str
        Path to CSV listing files to process

    Returns
    -------
    list
        Paths to files listed in CSV

    '''
    df = pd.read_csv(csv_path,header=None)
    if df.shape[1] != 1:
        raise ValueError("CSV must contain exactly one column of file paths")
    return df.iloc[:, 0].dropna().tolist()


#%% main function

def main():
    
    # -----------------------------------------------------------------
    # Accept input arguments
    # -----------------------------------------------------------------
    
    parser = argparse.ArgumentParser(
        description="Convert word-level transcripts to utterance-level diarized transcripts"
    )
    
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--input_dir",
        type=str,
        help="Root directory to search for *_wordlevel_transcript.csv",
    )
    input_group.add_argument(
        "--input_file_list",
        type=str,
        help="CSV file containing a list of word-level transcript paths",
    )
    input_group.add_argument(
        "--input_files",
        nargs="+",
        help="Explicit list of word-level transcript CSV files",
    )

    # ----------------
    parser.add_argument(
        "--diarization_dir",
        type=str,
        default=None,
        help="Optional directory of diarization segmentation to map to (default: creates utterances using punctuation only)",
    )

    input_group.add_argument(
        "--diarization_file_list",
        type=str,
        help="CSV file containing a list of diarization transcript paths",
    )
    input_group.add_argument(
        "--diarization_files",
        nargs="+",
        help="Explicit list of diarization transcript TXT files",
    )
    
    # -----------------
    parser.add_argument(
        "--output_dir",
        type=str,
        default=None,
        help="Optional output directory (default: alongside input file)",
    )
    
    # -----------------
    parser.add_argument(
        "--write_wordlevel",
        action="store_true",
        help="Save out updated wordlevel transcript",
    )

    parser.add_argument(
        "--write_diarized",
        action="store_true",
        help="Save out updated diarized transcript",
    )   
    
    # -----------------
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing diarized transcript files",
    )

    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Use recursive search to find files in input dir",
    )

    parser.add_argument(
        "--nested",
        action="store_true",
        help="Input and outputs use nested paths",
    )    
    
    parser.add_argument(
        "--progress_every",
        type=int,
        default=100,
        help="Print progress every N files (default: 100)",
    )

    args = parser.parse_args()

    # -----------------------------------------------------------------
    # Resolve input files
    # -----------------------------------------------------------------

    if args.input_dir and args.recursive:
        transcript_files = gather_files_from_input_dir(args.input_dir,use_recursive=True)
    elif args.input_dir and not args.recursive: 
        transcript_files = gather_files_from_input_dir(args.input_dir,use_recursive=False)
    elif args.input_file_list:
        transcript_files = gather_files_from_csv(args.input_file_list)
    else:
        transcript_files = args.input_files

    transcript_files = sorted(set(transcript_files))

    if not transcript_files:
        print(f"No transcript files found in\n  {args.input_dir}")
        
        sys.exit(1)

    print(f"Found {len(transcript_files)} files to process")

    # -----------------------------------------------------------------
    # Resolve diarization files
    # -----------------------------------------------------------------
    
    if args.diarization_dir and args.recursive:
        diarization_files = gather_files_from_input_dir(args.diarization_dir,
                                                        file_extension="*_diarized_transcript.txt",
                                                        use_recursive=True)
    elif args.diarization_dir and not args.recursive:
        diarization_files = gather_files_from_input_dir(args.diarization_dir,
                                                        file_extension="*_diarized_transcript.txt",
                                                        use_recursive =False)
    elif args.diarization_file_list:
        diarization_files = gather_files_from_csv(args.diarization_file_list)
    elif args.diarization_files:
        diarization_files = args.diarization_files        
    
    else:
        diarization_files = None 
        
    if not diarization_files:
        print("No diarization files found - using punctuation for joining utterances.")
    else:
        diarization_files = sorted(set(diarization_files))
        
    print(f"Found {len(diarization_files)} to use for utterance segmentation")

    # -----------------------------------------------------------------
    # Resolve saving procedures
    # -----------------------------------------------------------------
    if not args.write_wordlevel:
        write_word_level=False
    else:
        write_word_level=True
    if not args.write_diarized:
        write_utterance_level=False
    else:
        write_utterance_level=True
    
    # -----------------------------------------------------------------
    # Process files
    # -----------------------------------------------------------------
    failed_list = []
    updates_list = []
    for i, infile in enumerate(transcript_files, start=1):

        if i % args.progress_every == 0 or i == 1:
            print(f"\nProcessing file {i} / {len(transcript_files)}\n")
            print(f'... {len(updates_list)} utterances updated')
            print(f'... {len(failed_list)} failed files')
            
        # Determine output path
        if args.output_dir and args.input_dir:
            
            output_dir = args.output_dir
            file_outdir=os.path.dirname(infile).replace(args.input_dir,output_dir)
            
        elif args.output_dir:
            
            output_dir = args.output_dir
            
            # Check for nested path (each nested folder name has length = 1)
            if not args.nested:
                file_outdir = output_dir 
                
            elif args.nested:
                dir_rem,_ = os.path.split(infile)
                nested_dirs = []
                while len(dir_rem) > 1: # process until reach dir name longer than length = 1
                    dir_rem,dir_current = os.path.split(dir_rem)
                    if len(dir_current)==1:
                        nested_dirs.append(dir_current)
                    else:
                        dir_rem = ''
                        
                if len(nested_dirs)>0: # update output dir if nested dirs were found
                    nested_dirs.reverse()
                    nested_path = os.path.join(*nested_dirs)
                    
                    if not output_dir.endswith(nested_path):
                        file_outdir = os.path.join(output_dir, 
                                              nested_path)
        else:
            # create an output directory (avoid writing over input files)
            file_outdir,_ = os.path.split(infile) 
            file_outdir = file_outdir + '_speaker_per_segment'
        
        # Make output path
        os.makedirs(file_outdir, exist_ok=True)
        
        # Check if output files already exist
        outfile_word_level = os.path.join(
            file_outdir,
            os.path.basename(infile),
        )
        outfile_utterance_level = os.path.join(
            file_outdir,
            os.path.basename(infile).replace(
                "wordlevel_transcript.csv",
                "diarized_transcript.txt",
            ),
        )
        
        if not args.overwrite:
            if os.path.exists(outfile_word_level):
                print(f'Cannot overwrite {outfile_word_level}. Skipping...') 
                continue
            if os.path.exists(outfile_utterance_level):
                print(f'Cannot overwrite {outfile_utterance_level}. Skipping... ')
                continue

        # Determine if diarization file is available
        if diarization_files:
            filename = os.path.basename(infile)
            filename_matches = [d_file for d_file in diarization_files if filename.replace('_wordlevel_transcript.csv','_diarized_transcript.txt') in d_file]
            if len(filename_matches)==1:
                diarization_file = filename_matches[0]
            else: 
                print(f"ERROR processing diarization for {filename}")
                failed_list.append({'file':infile,
                                    'error':'no diarized transcript found'})
                continue
                
        # Convert wordlevel speaker labels to utterance level
        try:
            word_df,utt_df,file_updates_list = convert_wordlevel_to_utterance(infile, 
                                           diarization_file,
                                           file_outdir,
                                           write_word_level=write_word_level, 
                                           write_utterance_level=write_utterance_level,
                                           do_return_log=True,
                                           do_print_details=False
                                           )
            if len(word_df)<1:
                failed_list.extend(file_updates_list)
                continue
            updates_list.extend(file_updates_list)
        except Exception as e:
            print(f"ERROR processing {infile}")
            print(e)
            failed_list.append({'file':infile,
                                'error':'error processing files'})
    
    print(f'Failed files: {len(failed_list)}')
    
    failed_df = pd.DataFrame(failed_list)
    failed_df.to_csv(os.path.join(output_dir,'utterance_speaker_failure_log.csv')) 
    
    print(f'Updated utterances: {len(updates_list)}')
    
    updates_df = pd.DataFrame(updates_list)
    updates_df.to_csv(os.path.join(output_dir,'utterance_speaker_change_log.csv'))
    
    print(f'Saved logs to {output_dir}')
    
#%% Run command line argument

if __name__ == "__main__":
    main()        
    