# -*- coding: utf-8 -*-
"""
Calculate basic language metrics that do not rely on other programs.

Specify transcripts to process for a single batch: Transcripts should be in the
diarized "utterance-level" format with columns: 'Start','End','Speaker','Text'.
Transcripts to process can be specified in a text file listing full file paths
for the transcripts to process, given as an input directory, or given as a list
of files.


UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import 
import json
import os
import pandas as pd
import numpy as np
import warnings
import argparse
import re
import glob
import sys
import string

#%% User-defined

input_dir='[your_path_here]'
groups = ['Control', 'MemoryLoss', 'Legacy']
output_dir='[your_path_here]' 

levels = ['story', 'speaker']

metric_list = ['spkrs_present', 
                'duration',
                'word_count',
                'turn_count', 
                'avg_turn_length', 
                'median_turn_length',
                'speech_rate',
                'turn_taking_freq']

save_period = 'group' # 'story' or 'group' or 'overall': after processing at this level, new json file will be saved (more risky but reduces save time to use 'overall')

#%% FUNCTIONS

def txt_to_df(full_diarized_transcript_filename, drop_none = True):
    '''
    Load utterance-level diarized transcript text file into DataFrame format. Text file should have columns 'Start', 'End', 'Speaker', and 'Text'
    
    Parameters
    ----------
    full_diarized_transcript_filename : str
        File name and path for transcript text file
    drop_none : bool, optional
        Drop utterances where speaker label was not identified if True. Default is 'True'.
        
    Returns
    -------
    diarized_df : pd.DataFrame
        DataFrame of transcript with columns 'start_times', 'end_times', 'spkr', 'text'
        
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
    diarized_df.columns = ['start_times', 'end_times', 'spkr', 'text']
    if drop_none:
        diarized_df = diarized_df[diarized_df['spkr'] != 'None']
    return diarized_df

def condense_diarization(full_diarized_transcript_filename, drop_none=True):
    '''
    Convert diarized transcript text file to a condensed dataframe.
    Each speaker turn begins a new paragraph. Turn length (in units of time) is 
    calculated.

    Parameters
    ----------
    full_diarized_transcript_filename : str
        Path to diarized (utterance-level) transcript (.txt file) with the columns: 'Start','End','Speaker','Text'
    drop_none : bool, optional
        Drop utterances where speaker label was not identified if True. Default is 'True'.
        
    Returns
    -------
    condensed_df : pd.DataFrame or list
        Dataframe condensed by turn or list of speaker-specific dataframes condensed by turn

    '''    
    diarized_df = txt_to_df(full_diarized_transcript_filename, drop_none=drop_none)
    diarized_df_text = diarized_df[['spkr', 'text']]
    diarized_df_times = diarized_df[['start_times', 'end_times', 'spkr']]

    diarized_df_text['key'] = (diarized_df_text['spkr'] != diarized_df_text['spkr'].shift(1)).astype(int).cumsum()
    diarized_df_times['key'] = (diarized_df_times['spkr'] != diarized_df_times['spkr'].shift(1)).astype(int).cumsum()

    condensed_text = diarized_df_text.groupby(['key', 'spkr'])['text'].apply(' '.join)

    start_time_df = diarized_df_times.groupby(['key', 'spkr'])['start_times'].apply(','.join)
    start_times_df = start_time_df.str.split(',').apply(lambda x: min([float(i) for i in x if i]))

    end_time_df = diarized_df_times.groupby(['key', 'spkr'])['end_times'].apply(','.join)
    end_times_df = end_time_df.str.split(',').apply(lambda x: max([float(i) for i in x if i]))

    condensed_df = pd.DataFrame(condensed_text)


    condensed_df['start_times'] = list(start_times_df.values)
    condensed_df['end_times'] = list(end_times_df.values)

    condensed_df.index = condensed_df.index.get_level_values('spkr')

    condensed_df['turn_length'] = condensed_df['end_times'] - condensed_df['start_times']

    return condensed_df

def df_to_str(df,column='Text'):
    '''
    Extract all words from transcript dataframe
    
    Parameters
    ----------
    df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    column : str
        Name of column in dataframe to convert to string. Default is 'Text'.
        
    Returns
    -------
    text_string : str
        String of transcript words
        
    '''
    
    text_string = df.to_string(columns=[column],header=False, index=False)
    text_string = text_string.replace(r'\n','')
    
    return text_string

def count_words(df,column='Text'):
    '''
    Count words in transcript dataframe
    
    Parameters
    ----------
    df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    column : str
        Name of column in dataframe to convert to string. Default is 'Text'.
        
    Returns
    -------
    len(transcript_words) : int
        Number of words in transcript
        
    '''
    
    # convert transcript from dataframe to str
    transcript_str = df_to_str(df,column)
       
    # replace punctuation with space
    transcript_str_clean= re.sub(r"[^a-zA-Z0-9]"," ",transcript_str)
    # split into words
    transcript_words = transcript_str_clean.split()

    return len(transcript_words)    
    
def get_word_count(condensed_df, level='story'):
    '''
    Count words in transcript dataframe and return results 
    
    Parameters
    ----------
    condensed_df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    level : str
        Level to calculate metric, either whole 'story' or by 'speaker'. Default is 'story'.
        
    Returns
    -------
    count_words(condensed_df,column='text') : int
        Number of words in entire transcript
    OR
    speaker_word_count_dict : dict
        Number of words in transcript separated by speaker
        
    '''
    
    if level == 'story':
        return count_words(condensed_df,column='text')
    
    elif level == 'speaker':
        speaker_word_count_dict = {}
        for speaker in condensed_df.index.unique():
            subset_df = condensed_df[condensed_df.index == speaker].copy()
            speaker_word_count_dict[speaker] = count_words(subset_df,column='text')
            
        return speaker_word_count_dict   

def group_by_turn(diarized_df, column='Text', group_by='Speaker'):
    '''
    Convert a dataframe of a diarized transcript in utterance-level format into
    a condensed dataframe

    Parameters
    ----------
    diarized_df : pd.DataFrame
        Diarized (utterance-level) transcript dataframe with the columns: 'Start','End','Speaker','Text'
    column : str, optional
        Name of column in dataframe to convert to string. The default is 'Text'.
    group_by : str, optional
        Name of column in dataframe to use to group consecutive rows. The default is 'Speaker'.

    Returns
    -------
    grouped_df : pd.DataFrame
        Dataframe with consecutive utterances grouped into single row.

    '''
    diarized_df.reset_index(inplace=True)
    
    # Group consecutive speaker segments into speaker turn
    diarized_df_text = diarized_df[[group_by, column]].copy()


    diarized_df_text['key'] = (diarized_df_text[group_by] != diarized_df_text[group_by].shift(1)).astype(int).cumsum()

    grouped_text = diarized_df_text.groupby(['key', group_by])[column].apply(' '.join)

    grouped_df = pd.DataFrame(grouped_text)
    
    # Remove multi-level indexing
    grouped_df.index = grouped_df.index.get_level_values(group_by)
    
    return grouped_df

def get_turn_count(condensed_df,level='story'):
    '''
    Count turns in transcript dataframe and return results 
    
    Parameters
    ----------
    condensed_df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    level : str
        Level to calculate metric, either whole 'story' or by 'speaker'. Default is 'story'.
        
    Returns
    -------
    turn_count : int
        Number of turns in entire transcript
    OR
    speaker_turn_count_dict : dict
        Number of turns in transcript separated by speaker
        
    '''
    
    if level == 'story':
        turn_count = int(sum((pd.Series(condensed_df.index) != pd.Series(condensed_df.index).shift()).astype(int).values))
        return turn_count
    
    elif level == 'speaker':
        grouped_df = group_by_turn(condensed_df.copy(),column='text',group_by='spkr')
        speaker_turn_count_dict = {}
        for speaker in list(pd.Series(grouped_df.index).unique()):
            speaker_turn_count_dict[speaker] = int(np.sum(grouped_df.index.values==speaker))
            
        return speaker_turn_count_dict   




def get_mean_turn_length_of_story(condensed_df, level='story'):
    '''
    Calculate mean turn length in transcript dataframe and return results 
    
    Parameters
    ----------
    condensed_df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    level : str
        Level to calculate metric, either whole 'story' or by 'speaker'. Default is 'story'.
        
    Returns
    -------
    round(condensed_df['turn_length'].mean(), 3) : float
        Mean length of turns (in units of time) for entire transcript
    OR
    speaker_turn_length_dict : dict
        Mean length of turns (in units of time) in transcript separated by speaker
        
    '''
    
    if level == 'story':
        return round(condensed_df['turn_length'].mean(), 3)

    elif level == 'speaker':
        speaker_turn_length_dict = {}
        for speaker in condensed_df.index.unique():
            subset_df = condensed_df[condensed_df.index == speaker].copy()
            speaker_turn_length_dict[speaker] = round(subset_df['turn_length'].mean(), 3)

        return speaker_turn_length_dict

def get_median_turn_length_of_story(condensed_df, level='story'):
    '''
    Calculate median turn length in transcript dataframe and return results 
    
    Parameters
    ----------
    condensed_df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    level : str
        Level to calculate metric, either whole 'story' or by 'speaker'. Default is 'story'.
        
    Returns
    -------
    round(condensed_df['turn_length'].median(), 3) : float
        Median length of turns (in units of time) for entire transcript
    OR
    speaker_turn_length_dict : dict
        Median length of turns (in units of time) in transcript separated by speaker
        
    '''
    
    if level == 'story':
        return round(condensed_df['turn_length'].median(), 3)

    elif level == 'speaker':
        speaker_turn_length_dict = {}
        for speaker in condensed_df.index.unique():
            subset_df = condensed_df[condensed_df.index == speaker].copy()
            speaker_turn_length_dict[speaker] = round(subset_df['turn_length'].median(), 3)

        return speaker_turn_length_dict
    
def get_duration(condensed_df, level ='story'):
    '''
    Calculate duration of transcript dataframe and return results 
    
    Parameters
    ----------
    condensed_df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
    level : str
        Level to calculate metric, either whole 'story' or by 'speaker'. Default is 'story'.
        
    Returns
    -------
    duration : float
        Duration (in units of time) of entire transcript
    OR
    speaker_duration_dict : dict
        Duration (in units of time) of transcript separated by speaker
        
    '''
    
    if level == 'story':
        duration = condensed_df['end_times'].values[-1]
        return duration
    
    elif level == 'speaker':
        speaker_duration_dict = {}
        for speaker in condensed_df.index.unique():
            subset_df = condensed_df[condensed_df.index == speaker].copy()
            speaker_duration_dict[speaker] = round(subset_df['turn_length'].sum(), 3)

        return speaker_duration_dict        

def calculate_turn_taking_freq(turn_count, duration, in_units='s', out_units='m'):
    '''
    Calculate frequency of turns given turn count and duration
    
    Parameters
    ----------
    turn_count : int or dict
        Number of turns or dictionary with number of turns keyed by speaker ID
    duration : float
        Total amount of time or dictionary with time keyed by speaker ID
    in_units : str, optional
        Units of time measurement for duration variable, as 's' (seconds) or 'm' (minutes). Default is 's'
    out_units : str, optional
        Units of time measurement for output, as 's' (seconds) or 'm' (minutes). Default is 'm'
        
    Returns
    -------
    turn_freq : float
        Turns per unit time, given single values for turn_count and duration
    OR
    speaker_turn_freq_dict : dict
        Turns per unit time for each speaker, given turn_count and duration as dictionaries
        
    '''
    
    
    if in_units == out_units:
        duration_conversion = 1
    elif in_units == 's' and out_units == 'm': 
        duration_conversion = 1/60      
    elif in_units == 'm' and out_units == 's':     
        duration_conversion = 60
        
    if isinstance(turn_count,dict) and isinstance(duration,dict):
        
        speaker_turn_freq_dict = {}
        for key in turn_count.keys():
            speaker_turn_freq_dict[key] = turn_count[key]/(duration[key]*duration_conversion)
        return speaker_turn_freq_dict
            
    elif isinstance(turn_count,dict):
        
        speaker_turn_freq_dict = {}
        for key in turn_count.keys():
            speaker_turn_freq_dict[key] = turn_count[key]/(duration*duration_conversion)
        return speaker_turn_freq_dict
     
    else:
        
        turn_freq = turn_count/(duration*duration_conversion)
        return turn_freq

def calculate_speech_rate(word_count, duration, in_units='s', out_units='m'):
    '''
    Calculate rate of speech given word count and duration
    
    Parameters
    ----------
    word_count : int or dict
        Number of words or dictionary with number of words keyed by speaker ID
    duration : float
        Total amount of time or dictionary with time keyed by speaker ID
    in_units : str, optional
        Units of time measurement for duration variable, as 's' (seconds) or 'm' (minutes). Default is 's'
    out_units : str, optional
        Units of time measurement for output, as 's' (seconds) or 'm' (minutes). Default is 'm'
        
    Returns
    -------
    speech_rate : float
        Words per unit time, given single values for word_count and duration
    OR
    speaker_speech_rate_dict : dict
        Words per unit time for each speaker, given word_count and duration as dictionaries
        
    '''
    
    if in_units == out_units:
        duration_conversion = 1
    elif in_units == 's' and out_units == 'm': 
        duration_conversion = 1/60      
    elif in_units == 'm' and out_units == 's':     
        duration_conversion = 60
        
    if isinstance(word_count,dict) and isinstance(duration,dict):
        
        speaker_speech_rate_dict = {}
        for key in word_count.keys():
            speaker_speech_rate_dict[key] = word_count[key]/(duration[key]*duration_conversion)
        return speaker_speech_rate_dict
            
    elif isinstance(word_count,dict):
        
        speaker_speech_rate_dict = {}
        for key in word_count.keys():
            speaker_speech_rate_dict[key] = word_count[key]/(duration*duration_conversion)
        return speaker_speech_rate_dict
     
    else:
        
        speech_rate = word_count/(duration*duration_conversion)
        return speech_rate            

def process_input_file(input_dir,input_file):
    '''
    Process user input for input file
    
    Parameters
    ----------
    input_dir : str
        Base directory from which to start building paths for transcripts
    input_file : str or list or None
        String of transcript file names separated by a comma, string of a single transcript file name, string file name for a file listing transcripts to process, or None. If None, then all transcript files in directory are included in output.
    
    Returns
    --------
    all_files : list
        List of files to process, given with input_dir path
    
    '''
    if input_file is None: # no file: process all files in directory
        # List files in the input directory
        all_files = sorted(glob.glob(os.path.join(input_dir,'*_diarized_transcript.txt')))

    elif ('.txt' in input_file):
        input_file_string = open(input_file, 'r', encoding='utf-8').read() 
        if (',' not in input_file_string):
            all_files = [os.path.join(input_dir,input_file_string)]
        else:
            input_file_list = input_file_string.split(',')
            all_files = [os.path.join(input_dir,file) for file in input_file_list]             
    elif (',' not in input_file) and ('.txt' not in input_file): # single file
        all_files = [os.path.join(input_dir,input_file)]
    else: # list of input files
        input_file_list = input_file.split(',')
        all_files = [os.path.join(input_dir,file) for file in input_file_list]      
    
    return all_files

#%%

input_file = None

if __name__ == '__main__':    

    parser = argparse.ArgumentParser(description='Calculate metrics for transcribed files')
    parser.add_argument('input_dir', type=str, help='directory path containing diarized transcribed files')
    parser.add_argument('output_dir', type=str, help='directory path for cohesion metrics')  
    parser.add_argument('output_file',type=str,help='base filename for cohesion metrics (csv and json)')
    parser.add_argument('batch_size', type=int, help='number of files to process in each batch')
    parser.add_argument('batch_index', type=int, help='index of the current batch to process') # This will specify the job's batch
    
    parser.add_argument('--input_file', type=str, help='name(s) of file(s) to be processed; otherwise, process all files in input_dir')
    
    args = parser.parse_args()
    
    input_dir = args.input_dir # e.g., diarized_transcripts
    output_dir = args.output_dir
    output_file = args.output_file
    
    batch_size = args.batch_size
    batch_index = args.batch_index
    if args.input_file:
        input_file = args.input_file

    
    print(input_dir)
    print(output_dir)
    
    #%%
    # Process input_file if given 
    all_files = process_input_file(input_dir,input_file)
    print(f'Found {len(all_files)} to process in {input_dir}...')
    
    # Determine the files for this batch
    start_idx = batch_index * batch_size
    end_idx = min(start_idx + batch_size, len(all_files))
    batch_files = all_files[start_idx:end_idx]

    if not batch_files:
        print(f"No files to process for batch {batch_index}")
        sys.exit(0)
        
    print(f'Processing files from: {input_dir}')
    print(f'Results to: {output_dir}')
    print(f'Processing batch {batch_index}, files {start_idx} to {end_idx - 1}')
    
    #%%

    # create json file for output
    outdir_json_file = os.path.join(output_dir,output_file + '.json')
    if os.path.isfile(outdir_json_file):
        with open(outdir_json_file, 'r') as json_file:
            story_metrics = json.load(json_file)
        if len(story_metrics.keys()) == 0:
            story_metrics = {g:{} for g in groups}
    else:
        story_metrics = {}
          
    #%%
    
    group=os.path.split(input_dir)[-1]    
    print(f'Processing {group}...')
    
    story_metrics[group] = {} # clear out any existing group data
   
    # story_metrics[group] = {}
    for i, file in enumerate(batch_files):
        
        story = os.path.basename(file)
        print(story)
        
        # Load transript as dataframe
        try:
            condensed_df = condense_diarization(file,
                                                drop_none = True)            
        except UnicodeDecodeError:
            print('error')
            story_metrics[group][story] = 'None'
            continue

        # Get speakers present
        spkrs_present = list(pd.Series(condensed_df.index).unique())

        # Prepare dictionary
        if story not in story_metrics[group]:
            story_metrics[group][story] = {}
        
        # Calculate metrics at story and speaker levels
        for level in levels:

            if level not in story_metrics[group][story]:
                story_metrics[group][story][level] = {}
                
            if 'spkrs_present' in metric_list:
                story_metrics[group][story][level]['spkrs_present'] = spkrs_present
            if 'duration' in metric_list:
                duration = get_duration(condensed_df, level=level)
                story_metrics[group][story][level]['duration'] = duration
            if 'word_count' in metric_list:
                word_count = get_word_count(condensed_df, level=level)
                story_metrics[group][story][level]['word_count'] = word_count
            if 'turn_count' in metric_list: 
                turn_count = get_turn_count(condensed_df, level=level)
                story_metrics[group][story][level]['turn_count'] = turn_count
            if 'avg_turn_length' in metric_list:
                avg_turn_length = get_mean_turn_length_of_story(condensed_df, level=level)
                story_metrics[group][story][level]['avg_turn_length'] = avg_turn_length
            if 'median_turn_length' in metric_list:
                median_turn_length = get_median_turn_length_of_story(condensed_df, level=level)
                story_metrics[group][story][level]['median_turn_length'] = median_turn_length
            if 'speech_rate' in metric_list:
                word_count = story_metrics[group][story][level]['word_count']
                duration = story_metrics[group][story][level]['duration']
                speech_rate = calculate_speech_rate(word_count, 
                                                    duration,
                                                    in_units='s', out_units='m')
                story_metrics[group][story][level]['speech_rate'] = speech_rate
        
        if 'turn_taking_freq' in metric_list:
        
            # calculate story turn taking frequency
                # turn count for any speaker / total story duration
            turn_taking_freq = calculate_turn_taking_freq(story_metrics[group][story]['story']['turn_count'], 
                                                          story_metrics[group][story]['story']['duration'],
                                                          in_units='s', out_units='m')
            story_metrics[group][story]['story']['turn_taking_freq'] = turn_taking_freq   
            
            # calculate speaker turn taking frequency
                # turn count for a speaker / total story duration
            turn_taking_freq_spkr = calculate_turn_taking_freq(story_metrics[group][story]['speaker']['turn_count'], 
                                                          story_metrics[group][story]['story']['duration'],
                                                          in_units='s', out_units='m')
            story_metrics[group][story]['speaker']['turn_taking_freq'] = turn_taking_freq_spkr
        
        
        if save_period == 'story':
            # write story metrics to json file (after each story)
            with open(outdir_json_file, 'w') as json_file:
                json.dump(story_metrics, json_file)
    if save_period == 'group':
        # write story metrics to json file (after each story)
        with open(outdir_json_file, 'w') as json_file:
            json.dump(story_metrics, json_file)
         

