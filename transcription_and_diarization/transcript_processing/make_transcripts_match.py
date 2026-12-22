# -*- coding: utf-8 -*-
"""
Correct differences in punctuation so that word-level and utterance-level 
transcripts output from WhisperX pipeline match across punctuation, words, 
time, and speaker labels.

Workflow summary:
 1. Load paired utterance-level TXT and word-level CSV transcripts.
 2. Normalize duplicated punctuation and split suffixes in word-level rows.
 3. Compare the utterance tokens with corrected word tokens using difflib.
 4. Apply substitutions and remove fully unmatched utterances; verify agreement.
 5. Optionally back up sources, write corrected transcripts, and export CSV logs.
 Limitations: word additions are not implemented; word confidence scores are
 unchanged; speaker discrepancies should be reviewed manually.

== PATTERNS ==
Differences in punctuation seem to occur around abbreviated words that include
periods and occur at the end of sentences. These instances are identified and
adjusted to remove instances of repeat punctuation.

- abbreviations with punctuation can cause utterance to split
    - if abbreviation is followed by sentence-ending punctuation:
        - the utterance is split with just the puncutation in a new utterance
        - the end timing of the utterance and the new utterance is the same
        - the word-level version repeats the punctuation: once with the abbreviation and once alone as new word
        - the end timing of the word and repeat punctuation is the same
        - Example: "the U.S.?"
            Utterance: ["the U.S."] and ["?"] --> Corrected to ["the U.S.?"]
            Word: ["U.S.?"] and ["?"] --> Corrected to ["U.S.?"]
    - if abbreviation is followed by other punctuation, like apostrophe:
        - the utterance is split at the apostrophe, with the apostrophe starting the new utterance
        - the end timing of the utterance and following utterance is different
        - the word-level version repeats the punctuation: once with the abbreviation and once with any characters attached after it
        - the end timing of the word and its follow on puncutation is different
        - Example: "J.D.'s going"
            Utterance: ["J.D."] and ["'s going"] --> Corrected to ["C.D.'s going"]
            Word: ["C.D.'"] and ["'s"] --> Corrected to ["C.D.'s"]
    - in the above cases, if the utterance splits, each utterance can be labeled with a different speaker
        - Example "the U.S.?"
            Utterance: ["the U.S."]-SPEAKER00 and ["?"]-SPEAKER01 
                --> Corrected to ["the]-SPEAKER00 and ["U.S.?"]-SPEAKER01
            Word: ["the"]-SPEAKER00, ["U.S.?"]-SPEAKER01 and ["?"]-SPEAKER01 
                --> Corrected to ["the"]-SPEAKER00 and ["U.S.?"]-SPEAKER01
- None speakers can be assigned to whole utterance or part of an utterance
    - if None speaker is assigned to whole utterance, then the utterance is missing from word-level transcript
    - if None speaker is assigned to part of the utterance, then whole utterance is included in word-level transcrip
    - Utterances with the None speaker label can be removed at a later step in the processing pipeline. 
- Some utterances are just missing from word-level, even if speaker label is not None
    - This is due to failed alignment at the word-level, and results in difference between results['segment'] and result['word_segments'] in Whisperx output
    - Example:
        Transcription: {'text': ' Thank you.', 'start': 1882.589, 'end': 1882.707}
        Word-aligned transcription: No word-level timing is assigned 
            Get warning message: Failed to align segment (" Thank you."): backtrack failed, resorting to original...    
            Segment-level: {'start': 1882.589, 'end': 1882.707, 'text': ' Thank you.', 'words': [], 'chars': None}
        Diarization:
        Final result: 
    - We drop any utterances that failed alignment and don't appear in word-level data at a later step in the processing pipeline
    - A lot of times this happens with the words "Thank you" or "you"
- Some utterances only include periods, which can happen with long sounds
    - Example: "I O U" 
        Utterance: ["I ."],["."],["."],["O ."],["."],["."],["U ."],["."],["."] 
        Word: ["I"],["."],["."],["."],["O"],["."],["."],["."],["U"],["."],["."],["."]
    - We leave these as-is and reformat so that punctuation is not without a corresponding word at a later step in the processing pipeline        

- Note that no updates are made to word score value
        
UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import

import os
import glob
import shutil
import difflib
from collections import Counter
import pandas as pd
import numpy as np
import sys 

pd.options.mode.chained_assignment = None # default='warn'

#%% USER INPUT

if sys.platform=='win32':
    # directory with files to review and adjust
    file_directory = '[your_directory]'
    # directory for logs
    output_directory = '[your_directory]'
    # update directory to save modified copies to
    update_directory = '[your_directory]'
    
    do_print_details=True 
    move_backups=False # if true, moves original transcripts from file_directory to backup_directory
    copy_backups=False # if true, copies original transcripts in file_directory to backup_directory
    save_updates=False # if true, saves updated transcripts to update directory
    
    file_list = None # list of files to process, relative to file_directory, or None to process all 
    
elif 'linux' in sys.platform:
    # directory with files to review and adjust
    file_directory = '[your_directory]'
    # directory for logs
    output_directory = '[your_directory]'
    # update directory to save modified copies to
    update_directory = '[your_directory]'
    
    do_print_details=False
    move_backups=False # if true, moves original transcripts from file_directory to backup_directory
    copy_backups=True # if true, copies original transcripts in file_directory to backup_directory
    save_updates=True # if true, saves updated transcripts to update directory
    
    file_list = None
    
    
# backup directory to move/copy original copies to
backup_directory = file_directory + '_backups_no_processing'


use_backups=True # if true, tries to use version of file in backup directory
do_overwrite_backups=False # if true, overwrites existing files if there are ones in update directory or backup directory
do_overwrite_updates=True
do_return_logs=True 
do_save_logs=True

#%% DEFAULTS

# according to whisperx transcription options, these are punctuations that might occur before or after word
# we use default with word_timestamps set to False, so punctuation is not necessarily merged with next or previous word
append_punctuations='"\'.。,，!！?？:：”)]}、' # If word_timestamps is True, merge these punctuation symbols with the previous word
punctuation_list = list(append_punctuations) # only consider appended punctuations

#%% Prep

if move_backups and copy_backups:
    move_backups=False
    
#%% Functions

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
    return word_df 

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

def fix_split_apostrophes(new_word_df,do_print_details=False,do_return_logs=False):
    '''
    Fix any split apostrophes.
    
    This happens with "'s" (possessives) because it happens following an abbreviation, which tends to be a noun.
    Also occurs when making a past tense verb of an acronym, with "'d"
    
    Parameters
    ----------
    new_word_df : pd.DataFrame
        Dataframe of word-level transcript
    do_print_details : bool, optional
       Print cases where there is split apostrophe if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to split apostrophes if True. The default is False.

    Returns
    -------
    new_word_df: pd.DataFrame
        Corrected word-level transcript
    change_list : list of dicts
        List of corrections made
    speaker_problem_list : list of dicts
        List of mismatches where corrected split apostrophe does not have the same speaker for both parts of the split

    '''
    
    # set up logs
    change_list = []
    speaker_problem_list = []
    
    # find all cases of split apostrophes 
    is_apostrophe_sd = new_word_df['text'].str.startswith("'s") | new_word_df['text'].str.startswith("'d")
    if any(is_apostrophe_sd):
        
        if do_print_details:
            print(f"...addressing {sum(is_apostrophe_sd)} words starting with 's")
        word_indices_to_merge = new_word_df.index[is_apostrophe_sd].tolist()
        word_index_to_drop = []
        for word_index in word_indices_to_merge:
            word = new_word_df['text'].loc[word_index]
            word_start = new_word_df['start'].loc[word_index]
            word_speaker = new_word_df['speaker'].loc[word_index]
            prev_word = new_word_df['text'].loc[word_index-1]
            prev_word_end = new_word_df['end'].loc[word_index-1]   
            prev_word_speaker = new_word_df['speaker'].loc[word_index-1]
            if do_print_details:
                print(f'[{prev_word}] + [{word}]')
            if (word_start>prev_word_end):
                # based on a review, most cases of 's have overlap with time
                # of previous word
                continue
            if len([punc for punc in punctuation_list if punc in prev_word])<=1:# prev word must be abbreviated (have one period) and there must be one additional piece of punctuation
                continue
            if not prev_word.endswith("'"):
                continue
            if word_speaker != prev_word_speaker:
                if (word_speaker != ''):
                    speaker_problem_list.append({
                                        'word_index':word_index, 
                                        'prev_word':prev_word, 
                                        'prev_word_end':prev_word_end,
                                        'word':word, 
                                        'word_start':word_start,
                                        'new_word':'N/A'})
                
                    # update speaker
                    '''
                    Based on a review of cases where this happens, it seems
                    that it's appropriate to assume that the same speaker as 
                    the previous word should be assigned. 
                    Record rare cases where this is not true in in speaker 
                    problem list for any manual inspection.
                    '''
                    
                    new_word_df['speaker'].loc[word_index-1] = prev_word_speaker 
                    if do_print_details:
                        print(f'  updated speaker to match "{prev_word}" speaker')
                        
            new_word = prev_word[:-1]+word
            new_word_df['text'].loc[word_index-1] = new_word 
            new_word_df['end'].loc[word_index-1] = prev_word_end
            word_index_to_drop.append(word_index)
            if do_print_details:
                print(f'  ---> [{new_word}]')
            change_list.append({
                                'word_index':word_index, 
                                'prev_word':prev_word, 
                                'prev_word_end':prev_word_end,
                                'word':word, 
                                'word_start':word_start,
                                'new_word':new_word})
        if len(word_index_to_drop)>0:
            new_word_df.drop(index=word_index_to_drop,inplace=True)
            new_word_df.reset_index(inplace=True,drop=True)
            if do_print_details:
                print(f'... wordlevel update SUCCESSFUL')
        else:
            if do_print_details:
                print(f'... no updates required')
                
    if not do_return_logs:
        return new_word_df
    else:
        return new_word_df, (change_list,speaker_problem_list) 

def fix_start_punctuation(new_word_df,do_print_details=False,do_return_logs=False):
    '''
    Fix any repeat punctuation.
    
    This happens when punctuation follows an abbreviation
    
    Parameters
    ----------
    new_word_df : pd.DataFrame
        Dataframe of word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that starts with punctuation if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words that start with punctuation if True. The default is False.

    Returns
    -------
    new_word_df: pd.DataFrame
        Corrected word-level transcript
    change_list : list of dicts
        List of corrections made
    speaker_problem_list : list of dicts
        List of mismatches where corrected word does not have the same speaker for both parts of the split

    '''
    
    # set up logs
    change_list = []
    speaker_problem_list = []
    
    is_punc_only = new_word_df['text'].str[0].isin(punctuation_list)
    if any(is_punc_only):

        if do_print_details:
            print(f"...addressing {sum(is_punc_only)} words that start with punctuation")
        word_indices_to_merge = new_word_df.index[is_punc_only].tolist()
        word_index_to_drop = []
        for word_index in word_indices_to_merge:
            word = new_word_df['text'].loc[word_index]
            word_end = new_word_df['end'].loc[word_index]
            word_speaker = new_word_df['speaker'].loc[word_index]
            prev_word = new_word_df['text'].loc[word_index-1]
            prev_word_end = new_word_df['end'].loc[word_index-1]   
            prev_word_speaker = new_word_df['speaker'].loc[word_index-1]
            if do_print_details:
                print(f'[{prev_word}] + [{word}]')
            if (word_end!=prev_word_end):
                # based on a review, most cases the punctuation has the same 
                # end time as the previous word
                continue
            if len([punc for punc in punctuation_list if punc in prev_word])<=1:# prev word must be abbreviated (have one period) and there must be one additional piece of punctuation
                continue
            if prev_word == word:
                continue
            if not prev_word.endswith(word):
                continue
            if word_speaker != prev_word_speaker:
                if (word_speaker != ''):
                    speaker_problem_list.append({
                                        'word_index':word_index, 
                                        'prev_word':prev_word, 
                                        'prev_word_end':prev_word_end,
                                        'word':word, 
                                        'word_end':word_end,
                                        'new_word':'N/A'})
                    
                    # update speaker
                    '''
                    Based on a review of cases where this happens, it seems
                    that it's appropriate to assume that the same speaker as 
                    the previous word should be assigned. 
                    Record rare cases where this is not true in in speaker 
                    problem list for any manual inspection.
                    '''
                    
                    new_word_df['speaker'].loc[word_index-1] = prev_word_speaker                    
                    if do_print_details:
                        print(f'  updated speaker to match "{prev_word}" speaker')     
                        
            word_index_to_drop.append(word_index)
            if do_print_details:
                print(f'  ---> [{prev_word}]')
            change_list.append({
                                'word_index':word_index, 
                                'prev_word':prev_word, 
                                'prev_word_end':prev_word_end,
                                'word':word, 
                                'word_end':word_end,
                                'new_word':prev_word})
        if len(word_index_to_drop)>0:
            new_word_df.drop(index=word_index_to_drop,inplace=True)
            new_word_df.reset_index(inplace=True,drop=True)
            if do_print_details:
                print(f'... wordlevel transcript update SUCCESSFUL')
        else:
            if do_print_details:
                print(f'... no updates required')
    
    if not do_return_logs:
        return new_word_df 
    else:
        return new_word_df, (change_list,speaker_problem_list)

def fix_repeat_words(new_word_df,do_print_details=False,do_return_logs=False):
    '''
    Fix any repeat words, where row has same end time and same speaker as word in previous row.
    
    This happens when punctuation follows an abbreviation
    
    Parameters
    ----------
    new_word_df : pd.DataFrame
        Dataframe of word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that starts with punctuation if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words that start with punctuation if True. The default is False.

    Returns
    -------
    new_word_df: pd.DataFrame
        Corrected word-level transcript
    change_list : list of dicts
        List of corrections made

    '''
    
    # set up logs
    change_list = []
    
    unique_word_end_times_count = new_word_df['end'].nunique()
    if unique_word_end_times_count != len(new_word_df):

        end_time_counter = Counter(new_word_df['end'].to_list())
        repeat_times = [key for key, count in end_time_counter.items() if count > 1]
        if do_print_details:
            print(f"...addressing {len(repeat_times)} repeat end times")
        word_index_to_drop = []
        for repeat_time in repeat_times:
            is_repeat_time = new_word_df['end']==repeat_time 
            repeat_time_index = new_word_df.index[is_repeat_time].tolist()
            repeat_time_words=[]
            for word_index in repeat_time_index:
                word = new_word_df['text'].loc[word_index]
                word_end = new_word_df['end'].loc[word_index]
                word_speaker = new_word_df['speaker'].loc[word_index]
                repeat_time_words.append(word)
            if do_print_details:
                print(repeat_time_words)
            if len([punc for punc in punctuation_list if punc in repeat_time_words[0]])<=1:# prev word must be abbreviated (have one period) and there must be one additional piece of punctuation
                continue
            is_repeat_word = [repeat_time_words[-1] in word for word in repeat_time_words]
            if not all(is_repeat_word):
                continue
            word_index_to_drop.extend(repeat_time_index[1:])
            if do_print_details:
                print(f'  ---> [{repeat_time_words[0]}]')
            change_list.append({
                                'word_index':word_index, 
                                'prev_word':repeat_time_words[0], 
                                'word':repeat_time_words[1:], 
                                'new_word':repeat_time_words[0]})
        if len(word_index_to_drop)>0:
            new_word_df.drop(index=word_index_to_drop,inplace=True)
            new_word_df.reset_index(inplace=True,drop=True)
            if do_print_details:
                print(f'... wordlevel transcript update SUCCESSFUL')
        else:
            if do_print_details:
                print(f'... no updates required')   
                
    if not do_return_logs:
        return new_word_df
    else:
        return new_word_df, change_list     

def adjust_wordlevel_transcript(word_df,do_print_details=False,do_return_logs=False):
    '''
    Correct word-level transcripts by fixing split apostrophes, words that start
    with punctuation, and repeat words with same end time and speaker as previous 
    word.
    
    Parameters
    ----------
    word_df : pd.DataFrame
        Dataframe of word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that needs to be corrected if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words if True. The default is False.

    Returns
    -------
    new_word_df: pd.DataFrame
        Corrected word-level transcript
    change_list : list of dicts
        List of corrections made
    speaker_problem_list : list of dicts
        List of mismatches where corrected word does not have the same speaker for parts merged during correction
        
    '''
    
    # make copy of dataframes - updates will be applied to the new copy
    new_word_df = word_df.copy()
   
    if not do_return_logs:
        
        new_word_df = fix_split_apostrophes(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        new_word_df = fix_start_punctuation(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        new_word_df = fix_repeat_words(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)            
        
        return new_word_df     
        
    else:

        new_word_df, (change_list1,speaker_problem_list1) = fix_split_apostrophes(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        new_word_df, (change_list2,speaker_problem_list2) = fix_start_punctuation(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        new_word_df, change_list3 = fix_repeat_words(new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        
        for change_dict in change_list1:
            change_dict.update({'type':"fix 's and 'd"})
        for change_dict in change_list2:
            change_dict.update({'type':"fix start punctuation"})
        for change_dict in change_list3:
            change_dict.update({'type':"fix repeat end times"})
        change_list = change_list1+change_list2+change_list3

        for problem_dict in speaker_problem_list1:
            problem_dict.update({'type':"fix 's and 'd"})
        for problem_dict in speaker_problem_list2:
            problem_dict.update({'type':"fix start punctuation"}) 
        speaker_problem_list = speaker_problem_list1+speaker_problem_list2
        
        return new_word_df,(change_list,speaker_problem_list)

def make_word_subs(new_utt_df,word_utt_df,new_word_df,word_subs,
                   do_print_details=False,do_return_logs=False):
    '''
    Make word substitutions to utterance-level transcript to match corrected
    word-level transcript

    Parameters
    ----------
    new_utt_df : pd.DataFrame
        Utterance-level transcript dataframe
    word_utt_df : pd.DataFrame
        Word-level version of the utterance-level transcript dataframe 
    new_word_df : pd.DataFrame
        Corrected version of the word-level transcript dataframe
    word_subs : list
        Words identified for substitution to adjust utterance-level to word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that needs to be corrected in utterance-level transcript if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words in utterance-level transcript if True. The default is False.

    Returns
    -------
    new_utt_df : pd.DataFrame 
        Adjusted utterance-level dataframe with substitutions made to match word-level dataframe
    utt_index_to_drop : list 
        list of any utterances to be removed because they are not in word-level transcript
    utt_change_list : list of dicts
        List of corrections made

    '''
    
    if do_print_details:
        print(f'...addressing {len(word_subs)} word set substitutions')
    
    # set up logs
    utt_change_list=[]
    utt_index_to_drop = []
    
    sub_success_count=0
    for word_sub in word_subs:
        
        utt_word_start_index = word_sub[0]
        utt_word_end_index = word_sub[1]
        utt_words = word_sub[2]
        word_start_index = word_sub[3]
        word_end_index = word_sub[4]
        words = word_sub[5]
        
        utt_word = (' ').join(utt_words)
        word = (' ').join(words)
        
        if do_print_details:
            print(f'utterance sample: {word_utt_df.words.loc[utt_word_start_index-1:utt_word_end_index+1].to_list()}')     
            print(f'words sample: {new_word_df.text.loc[word_start_index-1:word_end_index+1].to_list()}')
        
        utt_word_doublecheck = word_utt_df['words'].loc[utt_word_start_index:utt_word_end_index-1]
        utt_index = word_utt_df['utt_index'].loc[utt_word_start_index:utt_word_end_index-1]
        
        # check that word occurs in utterance only once
        utt_text = new_utt_df['text'].loc[utt_index]
        if len(utt_text)==1:
            utt_text=utt_text.iloc[0]
        else:
            utt_text = (' ').join(utt_text)
        utt_word_count = utt_text.count(utt_word)
        if utt_word_count!=1:
            if do_print_details:
                print(f'PROBLEM')
            continue
        
        new_utt_text = utt_text.replace(utt_word,word)
        new_utt_df['text'].loc[utt_index.iloc[0]] = new_utt_text 
        
        if do_print_details:
            print(f'[{utt_word}] ---> [{word}]')
        utt_change_list.append({
                            'utt_index':utt_index, 
                            'utt_word':utt_word, 
                            'word_word':word, 
                            'new_word':word})
        
        if len(utt_index)>1:
            utt_index_to_drop.extend(utt_index.iloc[1:].tolist())
            # update timing
            utt_end = new_utt_df['end'].loc[utt_index.iloc[-1]]
            new_utt_df['end'].loc[utt_index.iloc[0]] = utt_end
            
        sub_success_count+=1
        
    if do_print_details:
        print(f'... ... made {sub_success_count} changes')
    
    # manage any consecutive index to drop
    index_diffs = np.diff(utt_index_to_drop)
    if any(index_diffs==1):
        for utt_index in reversed(utt_index_to_drop):

            if utt_index-1 not in utt_index_to_drop:
                continue
            # compare text of utt to prev utt being kept
            prev_text = new_utt_df['text'].loc[utt_index-1]
            prev_text_end = new_utt_df['end'].loc[utt_index-1]
            utt_text = new_utt_df['text'].loc[utt_index-2]
            # update prior utt (the row that is being kept)
            word_subs,word_insertions,word_deletions,_=compare_lists(utt_text.split(), prev_text.split())
            # we expect two sets of sub to show up
            # - we keep the first sub set from prev text
            # - we keep the last sub set from text
            new_utt_text_list = utt_text.split()
            for (start_index,_,_,_,_,sub_in) in word_subs[-1:]:
                new_utt_text_list = new_utt_text_list[:start_index] + sub_in 
                
            # update utterance text and end timing
            new_utt_df['text'].loc[utt_index-2] = (' ').join(new_utt_text_list)
            new_utt_df['end'].loc[utt_index-2] = prev_text_end 
                
    if not do_return_logs:
        return new_utt_df,utt_index_to_drop 
    else:
        return new_utt_df,utt_index_to_drop,utt_change_list    
    
    
def make_word_removals(new_utt_df,word_utt_df,words_only_in_utts,
                   do_print_details=False,do_return_logs=False):
    '''
    Make word removals in utterance-level transcript to match corrected
    word-level utterance-level transcript

    Parameters
    ----------
    new_utt_df : pd.DataFrame
        Utterance-level transcript dataframe
    word_utt_df : pd.DataFrame
        Word-level version of the utterance-level transcript dataframe 
    words_only_in_utts : list
        Words identified for removal to adjust utterance-level to word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that needs to be corrected in utterance-level transcript if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words in utterance-level transcript if True. The default is False.

    Returns
    -------
    utt_index_to_drop : list 
        list of any utterances to be removed because they are not in word-level transcript
    utt_change_list : list of dicts
        List of corrections made

    '''
    
    if do_print_details:
        print(f'...addressing {len(words_only_in_utts)} word sets missing in word-level transcript')
    
    # set up logs
    utt_change_list = []
    utt_index_to_drop = []
    
    rem_success_count=0
    for word_rem in words_only_in_utts:
        
        utt_word_start_index = word_rem[0]
        utt_word_end_index = word_rem[1]
        utt_words = word_rem[2]
        
        utt_word = (' ').join(utt_words) 
        
        if do_print_details:
            print(f'utterance sample: {word_utt_df.words.loc[utt_word_start_index-1:utt_word_end_index+1].to_list()}')     
            print(f'extra words: {utt_word}')
        
        utt_word_doublecheck = word_utt_df['words'].loc[utt_word_start_index:utt_word_end_index-1]
        utt_index = word_utt_df['utt_index'].loc[utt_word_start_index:utt_word_end_index-1]
        
        # I think we should always delete out
        # but have a catch for too many deletions that might indiciate some problem
        
        # check whether just a word is missing from wordlevel or entire utterance
        is_utt_word = word_utt_df['utt_index'].isin(utt_index.unique())
        utt_word_count = sum(is_utt_word)
        if len(utt_words) != utt_word_count:
            if do_print_details:
                print('PROBLEM: ONLY PARTIAL UTTERANCE IS MISSING')
            continue 
        
        utt_change_list.append({
                            'utt_index':utt_index, 
                            'utt_word':utt_word,
                            'word_word':'N/A', 
                            'new_word':'N/A'})
        
        utt_index_to_drop.extend(utt_index.unique())
        rem_success_count+=1
            
    if do_print_details:
        print(f'... ... made {rem_success_count} removal')   
    
    if not do_return_logs:
        return utt_index_to_drop 
    else:
        return utt_index_to_drop,utt_change_list
    
def make_word_additions(new_utt_df,new_word_df,words_only_in_words,
                   do_print_details=False,do_return_logs=False):
    '''
    Make word additions in utterance-level transcript to match corrected
    word-level utterance-level transcript
    
    NOT FUNCTIONAL : this procedure does not make any word additions to transcripts
    as that does not seem to be a necessary function in making the transcripts
    match between word-level and utterance-level

    Parameters
    ----------
    new_utt_df : pd.DataFrame
        Utterance-level transcript dataframe
    word_utt_df : pd.DataFrame
        Word-level version of the utterance-level transcript dataframe 
    words_only_in_words : list
        Words identified for addition to adjust utterance-level to word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that needs to be corrected in utterance-level transcript if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words in utterance-level transcript if True. The default is False.

    Returns
    -------
    utt_change_list : list of dicts
        List of corrections to be made made

    '''    
    print('!!!  MAKING WORD ADDITIONS IS NOT FUNCTIONAL  !!!')
    
    if do_print_details:
        print(f'...addressing {len(words_only_in_words)} word sets missing in utterance-level transcript')
    
    # set up logs
    utt_change_list = [] 
    utt_index_to_add = []
    
    add_success_count=0
    for word_add in words_only_in_words:
        
        word_start_index = word_add[0]
        word_end_index = word_add[1]
        words = word_add[2]
        
        word = (' ').join(words)
        
        if do_print_details:
            print(word)    
            print(new_word_df['text'].loc[word_start_index-1:word_end_index+1])
        
        utt_change_list.append({
                            'utt_index':np.nan, 
                            'utt_word':'N/A', 
                            'word_word':word, 
                            'new_word':'N/A'})
        
    if do_print_details:
        print(f'... ... made {add_success_count} additions')
    
    if not do_return_logs:
        return 
    else:
        return utt_change_list    

def adjust_utterance_transcript(utt_df,new_word_df,do_print_details=False,do_return_logs=False):
    '''
    Correct utterance-level transcripts by adjusting to match the corrected
    word-level transcript words, speaker labels, and timing
    
    Parameters
    ----------
    utt_df : pd.DataFrame
        Dataframe of utterance-level transcript
    new_word_df : pd.DataFrame
        Corrected word-level transcript
    do_print_details : bool, optional
       Print cases where there is a word that needs to be corrected if True. The default is False.
    do_return_logs : bool, optional
        Return list of corrections made to words if True. The default is False.

    Returns
    -------
    new_utt_df: pd.DataFrame
        Corrected word-level transcript
    is_file_updated : bool
        True if any changes are made to utterance-level transcript
    is_file_matched : bool
        True if the utterance-level transcript matches the word-level transcript
    utt_change_list : list of dicts, optional
        List of corrections made

    '''           
    # save copy utt dataframe to make changes to
    new_utt_df = utt_df.copy()
    
    # convert utterance file to words
    utt_df['words'] = utt_df['text'].str.split()
    utt_df['utt_index'] = list(np.arange(0,len(utt_df)))
    word_utt_df = utt_df.explode('words', ignore_index=True)

    # begin word-by-word comparison
    words_from_utt_list = word_utt_df['words'].to_list()
    words_from_words_list = new_word_df['text'].to_list()

    # use difflib to compare word sequences
    word_subs, words_only_in_words, words_only_in_utts, words_in_both = compare_lists(words_from_utt_list, words_from_words_list)
    
    if len(word_subs + words_only_in_words + words_only_in_utts)==0:

        if not do_return_logs:
            return new_utt_df, False, True # is_file_updated=False,is_file_matched=True
        else:
            return new_utt_df, False, True, [] # is_file_updated=False,is_file_matched=True
            
        
    # process any differences in word sequences            
    if do_return_logs:
        
        # set up logs
        utt_change_list1 = [] 
        utt_change_list2 = [] 
        utt_index_to_drop1=[]
        utt_index_to_drop2=[]
        
        if len(word_subs)>0:                
            new_utt_df,utt_index_to_drop1,utt_change_list1 = make_word_subs(new_utt_df,word_utt_df,new_word_df,word_subs,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)   
            for change_dict in utt_change_list1:
                change_dict.update({'type':"subs"})         
        if len(words_only_in_utts)>0:                
            utt_index_to_drop2,utt_change_list2 = make_word_removals(new_utt_df,word_utt_df,words_only_in_utts,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)      
            for change_dict in utt_change_list2:
                change_dict.update({'type':"removals"})                           
        if len(words_only_in_words)>0:                
            _ = make_word_additions(new_utt_df,new_word_df,words_only_in_words,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)
            
        utt_change_list = utt_change_list1+utt_change_list2
        
    else:
        
        # set up logs
        utt_index_to_drop1=[]
        utt_index_to_drop2=[]
        
        if len(word_subs)>0:               
            new_utt_df,utt_index_to_drop1 = make_word_subs(new_utt_df,word_utt_df,new_word_df,word_subs,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)
        if len(words_only_in_utts)>0:             
            utt_index_to_drop2 = make_word_removals(new_utt_df,word_utt_df,words_only_in_utts,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)  
        if len(words_only_in_words)>0:
            _ = make_word_additions(new_utt_df,new_word_df,words_only_in_words,
                               do_print_details=do_print_details,do_return_logs=do_return_logs)
    
                
    utt_index_to_drop = utt_index_to_drop1+utt_index_to_drop2
    if len(utt_index_to_drop)>0:
        new_utt_df.drop(index=utt_index_to_drop,inplace=True)
        new_utt_df.reset_index(inplace=True,drop=True)
        
    # run check to make sure all differences handled
    new_utt_df['words'] = new_utt_df['text'].str.split()
    new_utt_df['utt_index'] = list(np.arange(0,len(new_utt_df)))
    new_word_utt_df = new_utt_df.explode('words', ignore_index=True)
    words_from_utt_list = new_word_utt_df['words'].to_list()
    words_from_words_list = new_word_df['text'].to_list()
    re_word_subs, re_words_only_in_words, re_words_only_in_utts, re_words_in_both = compare_lists(words_from_utt_list, words_from_words_list)
    if len(re_word_subs + re_words_only_in_words + re_words_only_in_utts)>0:
        if do_print_details:
            print(f'... utterance transcript update FAILED')
        is_file_updated=False
        is_file_matched=False
        new_utt_df = utt_df.copy()
    else:
        print(f'... utterance transcript update SUCCESSFUL')
        is_file_updated=True
        is_file_matched=True

    if not do_return_logs:
        return new_utt_df, is_file_updated, is_file_matched
    else:
        return new_utt_df, is_file_updated, is_file_matched, utt_change_list
        
#%% GATHER ALL FILES

if file_list is None:
    # get all files in directory that need to be reviewed/adjusted
    utt_file_list = glob.glob(os.path.join(file_directory,'**','*_diarized_transcript.txt'),recursive=True)
    print(f'Found {len(utt_file_list)} utterance-level files')                                     
else:
    utt_file_list = [os.path.join(file_directory,file) for file in file_list]
    print(f'Looking for {len(utt_file_list)} user-defined utterance-level files')  
    
#%% PROCESS EVERY FILE

change_list = []
utt_change_list = []
updated_list = []
failed_list = []
speaker_problem_list = []
saved_list = []

for utt_file_index,utt_file in enumerate(utt_file_list):
    
    print(f'\n{utt_file_index+1} / {len(utt_file_list)}:  {os.path.basename(utt_file)}')
    
    # get rel file path
    file_dir = os.path.dirname(utt_file)
    
    # update file to backup version
    if use_backups:
        utt_file_backup = utt_file.replace(file_directory,backup_directory)
        if os.path.exists(utt_file_backup):
            utt_file = utt_file_backup
            utt_file_dir = backup_directory
        else:
            utt_file_dir = file_directory
    else:
        utt_file_dir = file_directory
        
    # find utterance level transcript if using file_list
    if file_list is not None:
        if not os.path.exists(utt_file):
            print(f'Failed to find {utt_file}')
            failed_list.append({'file':os.path.basename(utt_file),'level':'utterance--DOES NOT EXIST'}) 
            continue

    # load utterance level transcript
    try:
        utt_df = utts_to_df(utt_file)
    except Exception as e:
        print(f'Failed to load {utt_file}')
        print(str(e))
        failed_list.append({'file':os.path.basename(utt_file),'level':'utterance--FAILED TO LOAD'}) 
        continue
    
    if len(utt_df)==0:
        print(f'Empty {utt_file}. Skipping...')
        failed_list.append({'file':os.path.basename(utt_file),'level':'utterance--EMPTY'}) 
        continue
    
    # load wordlevel transcript
    word_file = os.path.join(file_dir,os.path.basename(utt_file.replace('_diarized_transcript.txt','_wordlevel_transcript.csv')))
    
    # update file to backup version
    if use_backups:
        word_file_backup = word_file.replace(file_directory,backup_directory)
        if os.path.exists(word_file_backup):
            word_file = word_file_backup
            word_file_dir = backup_directory
        else:
            word_file_dir = file_directory
    else:
        word_file_dir = file_directory
        
    # find word level transcript if using file_list
    if file_list is not None:
        if not os.path.exists(word_file):
            print(f'Failed to find {word_file}')
            failed_list.append({'file':os.path.basename(utt_file),'level':'word--DOES NOT EXIST'}) 
            continue
        
    word_df = words_to_df(word_file)

    # --- begin processing ---  
    
    if do_return_logs:
        new_word_df,(file_change_list,file_speaker_problem_list) =  adjust_wordlevel_transcript(word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)    
        new_utt_df, is_utt_file_updated, is_utt_file_matched, file_utt_change_list = adjust_utterance_transcript(utt_df,new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
        
        if len(file_change_list)>0:
            for change_dict in file_change_list:
                change_dict.update({'file':os.path.basename(word_file)})
            change_list.extend(file_change_list)
        if len(file_speaker_problem_list)>0:
            for problem_dict in file_speaker_problem_list:
                problem_dict.update({'file':os.path.basename(word_file)})
            speaker_problem_list.extend(file_speaker_problem_list)
        if len(file_utt_change_list)>0:
            for change_dict in file_utt_change_list:
                change_dict.update({'file':os.path.basename(utt_file)})
            utt_change_list.extend(file_utt_change_list)
        
        
    else:
        new_word_df =  adjust_wordlevel_transcript(word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)    
        new_utt_df, is_utt_file_updated, is_utt_file_matched = adjust_utterance_transcript(utt_df,new_word_df,do_print_details=do_print_details,do_return_logs=do_return_logs)
    
    # save out utterance-level file
    if not is_utt_file_matched:
        print('Diarized transcript update FAILED')  
        print(f'Skipping saving...')
        failed_list.append({'file':os.path.basename(utt_file),'level':'utterance'}) 
        continue
    elif is_utt_file_matched and is_utt_file_updated:
        print('Diarized transcript updated')
        updated_list.append({'file':os.path.basename(utt_file),'level':'utterance'})  
        if move_backups or copy_backups:
            backup_utt_file = utt_file.replace(utt_file_dir,backup_directory)
            os.makedirs(os.path.dirname(backup_utt_file),exist_ok=True)
            if not os.path.exists(backup_utt_file) or do_overwrite_backups:
                if move_backups:
                    shutil.move(utt_file,backup_utt_file)
                if copy_backups:
                    shutil.copy(utt_file,backup_utt_file)
                saved_list.append({'file':os.path.basename(backup_utt_file),'level':'utterance','type':'BACKUP'})
        if save_updates:
            updated_utt_file = utt_file.replace(utt_file_dir,update_directory)
            os.makedirs(os.path.dirname(updated_utt_file),exist_ok=True)
            if not os.path.exists(updated_utt_file) or do_overwrite_updates:
                final_result_str = ""
                for utt_index,utt_data in new_utt_df.iterrows():
                    try:
                        line = f"{utt_data['start']:.2f} {utt_data['end']:.2f} {utt_data['speaker']} {utt_data['text']}\n"
                    except:
                        line = f"{utt_data['start']:.2f} {utt_data['end']:.2f} None {utt_data['text']}\n"
                    final_result_str += line
                with open(updated_utt_file, "w", encoding="utf-8") as text_file:
                    text_file.write(final_result_str)
                print('... UPDATED DIARIZED TRANSCRIPT SAVED')
                saved_list.append({'file':os.path.basename(updated_utt_file),'level':'utterance','type':'UPDATED'})
                
    # save out new word-level file 
    if len(word_df)!=len(new_word_df):
        print('Wordlevel transcript updated')
        updated_list.append({'file':os.path.basename(word_file),'level':'word'})
        if move_backups or copy_backups:
            backup_word_file = word_file.replace(word_file_dir,backup_directory)
            os.makedirs(os.path.dirname(backup_word_file),exist_ok=True)
            if not os.path.exists(backup_word_file) or do_overwrite_backups:
                if move_backups:
                    shutil.move(word_file,backup_word_file)
                if copy_backups:
                    shutil.copy(word_file,backup_word_file)
                saved_list.append({'file':os.path.basename(backup_word_file),'level':'word','type':'BACKUP'})
        if save_updates:
            updated_word_file = word_file.replace(word_file_dir,update_directory)
            os.makedirs(os.path.dirname(updated_word_file),exist_ok=True)
            if not os.path.exists(updated_word_file) or do_overwrite_updates:
                new_word_df.to_csv(updated_word_file, index = False, encoding='utf-8')  
                print('... UPDATED WORDLEVEL TRANSCRIPT SAVED')
                saved_list.append({'file':os.path.basename(updated_word_file),'level':'word','type':'UPDATED'})
            

if do_return_logs and do_save_logs:
    print(f'\nSaving logs to\n{output_directory}...')
    speaker_problem_df = pd.DataFrame(speaker_problem_list)
    speaker_problem_df.to_csv(os.path.join(output_directory,'speaker_problem_files.csv'),encoding='utf-8')
    utt_change_df = pd.DataFrame(utt_change_list)
    utt_change_df.to_csv(os.path.join(output_directory,'changes_to_diarized_transcripts.csv'),encoding='utf-8')   
    word_change_df = pd.DataFrame(change_list)
    word_change_df.to_csv(os.path.join(output_directory,'changes_to_wordlevel_transcripts.csv'),encoding='utf-8')
    failed_df = pd.DataFrame(failed_list)
    failed_df.to_csv(os.path.join(output_directory,'failed_transcripts.csv'),encoding='utf-8')
    updated_df = pd.DataFrame(updated_list)
    updated_df.to_csv(os.path.join(output_directory,'updated_transcripts.csv'),encoding='utf-8')
    saved_df = pd.DataFrame(saved_list)
    saved_df.to_csv(os.path.join(output_directory,'saved_transcripts.csv'),encoding='utf-8')
    print('... Done') 

 
