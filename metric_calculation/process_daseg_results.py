#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Summarize Dialog Act segmentation results per file

Process input directory, where each file has separate transcript labeled
with dialog acts. Outupt so that DA labels are summarized per file.


UPDATES:
- 12/18/2026 (AO): created public release version

"""
# %%
# Import libraries
import glob
import pandas as pd
import os

#%% User-defined
in_dir = ['your_path_here']
out_dir = ['your_path_here']

#%% Find input files
input_files = glob.glob(os.path.join(in_dir,'**/*.csv'),recursive=True)
print(f'Found {len(input_files)} files in {in_dir}')
      
#%% Create summary dataframe
df_files = pd.DataFrame(columns=['file','group'])
df_files['file'] = input_files

# Set up dataframes
df_word_label_counts = pd.DataFrame(columns=['participants','group','word_count'])
df_chunk_label_counts = pd.DataFrame(columns=['participants','group','chunk_count'])
# Loop through files
for file_index, in_file in enumerate(df_files['file']):
    if file_index%20==0:
        print(f'Processing file {file_index}/{len(df_files)}...')
    # Load results
    results = pd.read_csv(in_file)
    # Extract info
    participant = in_file.split('/')[-1].split('_wordlevel')[0]
    # Count
    word_count = len(results)
    chunk_count = results['Chunk'].max()
    # Count words per label
    word_label_counts = results['Proc DA Class'].value_counts()
    # Count chunks per label
    chunk_label_counts = results.groupby('Proc DA Class')['Chunk'].nunique()
    # Add to dataframe
    df_word_label_counts = pd.concat([df_word_label_counts, pd.DataFrame([word_label_counts])], ignore_index=True)    
    df_chunk_label_counts = pd.concat([df_chunk_label_counts, pd.DataFrame([chunk_label_counts])], ignore_index=True)    
    df_word_label_counts.loc[file_index,'participants'] = participant
    df_chunk_label_counts.loc[file_index,'participants'] = participant
    df_word_label_counts.loc[file_index,'group'] = df_files.loc[file_index,'group']    
    df_chunk_label_counts.loc[file_index,'group'] = df_files.loc[file_index,'group']    
    df_word_label_counts.loc[file_index,'word_count'] = word_count
    df_chunk_label_counts.loc[file_index,'chunk_count'] = chunk_count
    
# Fill all missing values with 0
df_word_label_counts = df_word_label_counts.fillna(0)
df_chunk_label_counts = df_chunk_label_counts.fillna(0)
print('Done!')

# %%
# Save results
out_file = f'{out_dir}/daseg_word_label_counts.csv'
df_word_label_counts.to_csv(out_file)
print(f'Saved word-level results to {out_file}')
out_file = f'{out_dir}/daseg_chunk_label_counts.csv'
df_chunk_label_counts.to_csv(out_file)
print(f'Saved chunk-level results to {out_file}')

