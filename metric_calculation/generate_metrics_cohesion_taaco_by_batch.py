# -*- coding: utf-8 -*-
"""
Calculate language metrics that rely on TAACO program.

Specify transcripts to process for a single batch: Transcripts should be in the
diarized "utterance-level" format with columns: 'Start','End','Speaker','Text'.
Transcripts to process can be specified in a text file listing full file paths
for the transcripts to process, given as an input directory, or given as a list
of files.

Update the sampleVars variable to indicate which metrics to calculate.

Metrics are calculated with a modified version of TAACO 2.1.3 by Crossley et al. (2016, 2019)

Crossley, S. A., Kyle, K., & Dascalu, M. (2019). The Tool for the Automatic Analysis of Cohesion 2.0: Integrating Semantic Similarity and Text Overlap. Behavioral Research Methods 51(1), pp. 14-27. doi: https://doi.org/10.3758/s13428-018-1142-4 [article]

Crossley, S. A., Kyle, K., & McNamara, D. S. (2016). The tool for the automatic analysis of text cohesion (TAACO): Automatic assessment of local, global, and text cohesion. Behavior Research Methods 48(4), pp. 1227-1237. doi:10.3758/s13428-015-0651-7

See also: 
https://github.com/LCR-ADS-Lab/TAACO
https://www.linguisticanalysistools.org/taaco.html


UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import

import pandas as pd
import numpy as np
import time
import argparse
import os
import glob
import json
import platform
import sys

from TAACOnoGUI_GBL import runTAACO

#%% Additional functions for StoryCorps processing

def txt_to_df(full_diarized_transcript_filename):
    '''
    Load utterance-level diarized transcript text file into DataFrame format. Text file should have columns 'Start', 'End', 'Speaker', and 'Text'
    
    Parameters
    ----------
    full_diarized_transcript_filename : str
        File name and path for transcript text file
    
    Returns
    -------
    transcript_df : pd.DataFrame
        DataFrame of transcript with columns 'Start', 'End', 'Speaker', 'Text'
        
    '''
    with open(full_diarized_transcript_filename,errors='replace') as f:
        try:
            text_segment_list = f.readlines()
            if len(text_segment_list) == 0:
                print(f'*** File empty! ***\n{full_diarized_transcript_filename}')
                return []
        except:
            return []
            print('***Could not read {full_diarized_transcript_filename}')
                    
    # Read all start times, end times, and speakers from each segment 
    end_times = [float(text.split(' ',maxsplit=3)[1]) for text in text_segment_list]
    start_times = [float(text.split(' ',maxsplit=3)[0]) for text in text_segment_list]
    speaker_list = [text.split(' ',maxsplit=3)[2] for text in text_segment_list] 
    text = [text.split(' ',maxsplit=3)[3] for text in text_segment_list]
    
    # Create dataframe
    transcript_df = pd.DataFrame(list(zip(start_times,end_times,speaker_list,text)),columns=['Start','End','Speaker','Text'])
    
    # Calculate durations
    transcript_df['Start'] = pd.to_timedelta(transcript_df['Start'],unit='s')
    transcript_df['End'] = pd.to_timedelta(transcript_df['End'],unit='s')
    transcript_df['Duration'] = transcript_df['End'] - transcript_df['Start']
    
    # Report any negative durations
    if any(transcript_df['Duration']<np.timedelta64(0,'ms')):
        print(f''''\nUnexpected time delta (<0 ms) for segment in {full_diarized_transcript_filename}...''')     
        
    return transcript_df

def condense_diarization(full_diarized_transcript_filename, 
                         speaker_list=None, 
                         output_format='combined'):
    '''
    Convert diarized transcript text file to a condensed dataframe without the speaker and time labels.
    Each speaker turn begins a new paragraph.

    Parameters
    ----------
    full_diarized_transcript_filename : str
        Path to diarized (utterance-level) transcript (.txt file) with the columns: 'Start','End','Speaker','Text'
    speaker_list : list or None (Default is None)
        Specify speaker label to include in condensed diarized transcript. If None, include all speaker labels
    output_format: str (Default is 'combined')
        If 'combined', process entire transcript in a single dataframe. If 'separate', process transcript separated by speaker (as a list of dataframes per speaker)
        
    Returns
    -------
    condensed_df : pd.DataFrame or list
        Dataframe condensed by turn or list of speaker-specific dataframes condensed by turn

    '''    
    
    # Read the diarized transcript to a dataframe
    diarized_df = txt_to_df(full_diarized_transcript_filename)
    
    # Group consecutive speaker segments into speaker turn
    diarized_df_text = diarized_df[['Speaker', 'Text']].copy()


    diarized_df_text['key'] = (diarized_df_text['Speaker'] != diarized_df_text['Speaker'].shift(1)).astype(int).cumsum()

    condensed_text = diarized_df_text.groupby(['key', 'Speaker'])['Text'].apply(' '.join)

    condensed_df = pd.DataFrame(condensed_text)
    
    # Remove multi-level indexing
    condensed_df.index = condensed_df.index.get_level_values('Speaker')
    condensed_df.reset_index(inplace=True)
    
    # Reduce to only speakers given in speaker list
    if speaker_list:
        all_speaker_list = diarized_df['Speaker'].unique().tolist()
        exclude_speaker_list = [speaker for speaker in all_speaker_list if speaker not in speaker_list]
        condensed_df.drop(index=exclude_speaker_list,inplace=True)
            
    if output_format == 'separate':
        all_speaker_list = condensed_df['Speaker'].unique().tolist()
        condensed_df_copy = condensed_df.copy()
        condensed_df = []
        for speaker in all_speaker_list:
            condensed_df.append(condensed_df_copy[condensed_df_copy['Speaker']==speaker])
    
    return condensed_df

def df_to_str(df):
    '''
    Extract all words from transcript dataframe
    
    Parameters
    ----------
    df : pd.DataFrame
        Dataframe of transcript separated into paragraphs/turns
        
    Returns
    -------
    text_string : str
        String of transcript words
        
    '''
    text_string = df.to_string(columns=['Text'],header=False, index=False)
    text_string = text_string.replace(r'\n','') # this cleans up newlines within utterance text. Importantly, this does NOT remove newlines between utterances.
  
    return text_string

def add_df_to_gbl_input(filename,file_df):
    '''
    Add a transcript dataframe to the input object (global) that is passed into TAACO
    
    Parameters
    -----------
    filename : str 
        Name of transcript file as it will appear in any output
    file_df : pd.DataFrame
        DataFrame of transcript separated into paragraphs/turns
    
    Returns
    -------
    None.
    
    '''
    global GBL_INPUT
    
    if system == "M" or system == "L":
        simple_filename = filename.split("/")[-1]
			
    elif system == "W":
        simple_filename = filename.split("\\")[-1]
        if "/" in simple_filename:
            simple_filename = simple_filename.split("/")[-1]
            
    text = df_to_str(file_df)
    
    GBL_INPUT[simple_filename] = {}
    GBL_INPUT[simple_filename]['text'] = text
    
def process_files_to_gbl_input(input_files,input_type='files', 
                               speaker_list=None, 
                               output_format='combined'):
    '''
    Load the input files into a list of text data for processing with TAACO program

    Parameters
    ----------
    input_files : str or list
        File paths to input files (utterance-level transcript text files), given as a directory containing transcripts or the actual transcript file name.
    input_type : str, optional 
        'files' or 'path'. The default is 'files'. If 'files', then assume input files given as a list of files and their paths. If 'path', then assume input files given as a path string for a directory containing the transcript files.
    speaker_list : list or None (Default is None)
        Specify speaker label to include in condensed diarized transcript. If None, include all speaker labels
    output_format: str (Default is 'combined')
        If 'combined', process entire transcript in a single dataframe. If 'separate', process transcript separated by speaker (as a list of dataframes per speaker)

    Returns
    -------
    None.

    '''
    global GBL_INPUT
    GBL_INPUT = {}
    
    if input_type == 'files':
        filenames = input_files
    elif input_type == 'path':
        filenames = glob.glob(os.path.join(input_files, "*_diarized_transcript.txt"))
    else:
        'input_type not accepted'
        filenames = []
        
    print(f'Converting {len(filenames)} file to text')
    
    for filename in filenames:
        try:
            file_df = condense_diarization(filename,speaker_list=speaker_list,output_format=output_format)

            if type(file_df) is pd.DataFrame:
                add_df_to_gbl_input(filename,file_df)
            elif type(file_df) is list:
                for speaker_df in file_df:
                    speaker = speaker_df['Speaker'].unique().tolist()[0]
                    add_df_to_gbl_input(filename.replace('.txt',f'_{speaker}'),speaker_df)
        except Exception as e:
            print(f'FAILED TO LOAD {filename} to DATAFRAME')
            print(f'Exception is {e}')
            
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

#%% Pre processing

if platform.system() == "Darwin":
    system = "M"
elif platform.system() == "Windows":
    system = "W"
elif platform.system() == "Linux":
    system = "L"

sampleVars = {"sourceKeyOverlap" : False, 
              "sourceLSA" : False, 
              "sourceLDA" : False, 
              "sourceWord2vec" : False, 
              "wordsAll" : True,           # UPDATED
              "wordsContent" : False, 
              "wordsFunction" : True,      # UPDATED
              "wordsNoun" : False, 
              "wordsPronoun" : False, 
              "wordsArgument" : False, 
              "wordsVerb" : False, 
              "wordsAdjective" : False, 
              "wordsAdverb" : False, 
              "WIM" : True,                 # NEW
              "overlapSentence" : False, 
              "overlapParagraph" : False, 
              "overlapAdjacent" : False, 
              "overlapAdjacent2" : False, 
              "otherTTR" : True, 
              "otherConnectives" : False, 
              "otherGivenness" : False, 
              "overlapLSA" : False, 
              "overlapLDA" : False, 
              "overlapWord2vec" : False, 
              "overlapSynonym" : False, 
              "overlapNgrams" : False, 
              "averageWIM" : True,          # NEW
              "outputTagged" : False, 
              "outputDiagnostic" : True, 
              "outputDiagnosticDict" : True}

input_file = None

#%% Main
if __name__ == '__main__':
    
    start = time.time()

    parser = argparse.ArgumentParser(description='Calculate cohesion metrics for transcribed files')
    parser.add_argument('input_dir', type=str, help='directory path containing diarized transcribed files')
    parser.add_argument('output_dir', type=str, help='directory path for cohesion metrics')  
    parser.add_argument('output_file',type=str,help='base filename for cohesion metrics (csv and json)')
    parser.add_argument('output_format',type=str,help='"separate" by speaker or all speakers "combined"')
    parser.add_argument('taaco_dir',type=str,help='path to taaco scripts')
    parser.add_argument('batch_size', type=int, help='number of files to process in each batch')
    parser.add_argument('batch_index', type=int, help='index of the current batch to process') # This will specify the job's batch
    
    parser.add_argument('--input_file', type=str, help='name(s) of file(s) to be processed; otherwise, process all files in input_dir')
    
    args = parser.parse_args()
    
    input_dir = args.input_dir # e.g., diarized_transcripts
    output_dir = args.output_dir
    output_file = args.output_file
    taaco_dir = args.taaco_dir
    batch_size = args.batch_size
    batch_index = args.batch_index
    if args.input_file:
        input_file = args.input_file
        
    speaker_list = None
    output_format = args.output_format
    
    sys.path.insert(0,taaco_dir)
    from TAACOnoGUI_GBL import runTAACO
    
    # Find all files to process (from input file or input directory) 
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
    
    # prepare transcripts for processing by TAACO
    process_files_to_gbl_input(batch_files,speaker_list=speaker_list,output_format=output_format)
    
    # calculate cohesion metrics with TAACO
    print('... Processing with TAACO')
    # change working directory
    base_wd = os.getcwd()
    os.chdir(taaco_dir)
    # run taaco on input directory and save output in csv
    GBL_OUTPUT, GBL_DIAG = runTAACO(input_dir,os.path.join(output_dir,output_file + '.csv'),sampleVars, GBL_INPUT = GBL_INPUT)
    print("... Done processing files")
    print(f'... ... Time (seconds) to calculate cohesion metrics: ', (time.time()-start)/60)
    
    # save results to json file
    print(f'... Saving results to JSON file...')
    with open(os.path.join(output_dir,output_file + '.json'), 'w') as json_file:
        json.dump(GBL_OUTPUT, json_file)
    # save additional diagnostic outputs    
    print(f'... Saving diagnostics to JSON file...')
    with open(os.path.join(output_dir,output_file + '_diagnostic_file.json'), 'w') as json_file:
        json.dump(GBL_DIAG, json_file)
        
    os.chdir(base_wd)
