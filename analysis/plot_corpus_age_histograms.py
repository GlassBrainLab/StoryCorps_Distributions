#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plot_corpus_age_histograms.py

Compare the ages of the speakers and the recording dates in three
conversational corpora: the StoryCorps reference sample, Switchboard, and
CANDOR. Makes the panels of Fig. S2A-B and Fig. S4.

Inputs
------
--database-file : CSV with one row per StoryCorps record. Required columns:
    Group           : sample the record belongs to; only "Reference" is used
    oldest_age      : age (years) of the older participant
    youngest_age    : age (years) of the younger participant
    sc_created_date : date the record was created (any format pandas can parse)
--candor-surveys : the CANDOR corpus survey file (all_surveys.csv), one row
    per speaker, with columns convo_id, age, and date.
--output-dir : folder where the figures are saved (created if needed)

The Switchboard corpus (with speaker birth years) is downloaded through
ConvoKit the first time the script runs.

Outputs (PNG, 300 dpi, in --output-dir)
-------
corpus_oldest_age_histogram.png : histogram of the older speaker's age in
    each corpus (Fig. S2A)
corpus_date_histogram.png : histogram of recording dates by year (Fig. S2B)
storycorps_corpus_age_histogram.png, switchboard_corpus_age_histogram.png,
candor_corpus_age_histogram.png : 2D histograms of younger vs. older speaker
    age, with the same-generation (age difference < 10 years) and
    next-generation (22-38 years) regions outlined (Fig. S4)

Records or conversations that include anyone under 18 are left out.

Example
-------
    python plot_corpus_age_histograms.py \\
        --database-file data/interview_level_data_db.csv \\
        --candor-surveys data/candor/all_surveys.csv \\
        --output-dir figures

Pipeline stage
--------------
Figure step. It runs after the record selection that produces
interview_level_data_db.csv (see the README). The same-generation and
next-generation groups drawn here are analyzed in
plot_same_gen_next_gen_medians.py.

Common problems
---------------
- The first run downloads the Switchboard corpus through ConvoKit (by default
  into ~/.convokit), so it needs an internet connection and some disk space.
  Later runs reuse the downloaded copy.
- The CANDOR corpus is not downloaded automatically: obtain it as described
  in Reece et al. (2023), then pass the path of its all_surveys.csv file.
  A warning is printed for any CANDOR conversation that doesn't have exactly
  two survey rows.
- If Arial isn't installed, matplotlib falls back to another sans-serif font
  and prints a "findfont" warning; the figures are otherwise unchanged.

Attribution
-----------
- Switchboard: J. J. Godfrey, E. C. Holliman, J. McDaniel, "SWITCHBOARD:
  Telephone speech corpus for research and development" (1992), accessed
  through ConvoKit (MIT license; J. P. Chang et al., "ConvoKit: A Toolkit for
  the Analysis of Conversations", SIGDIAL 2020, https://convokit.cornell.edu).
- CANDOR: A. Reece et al., "The CANDOR corpus: Insights from a large
  multimodal dataset of naturalistic conversation", Science Advances 9 (2023).
  Use is subject to the CANDOR data-use terms.
- Plots: matplotlib and seaborn.

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import os

import matplotlib.dates as mdates
import numpy as np
import pandas as pd
import seaborn as sns
from convokit import Corpus, download
from matplotlib import pyplot as plt

# %% Parse inputs
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--database-file', required=True,
                    help='CSV with one row per StoryCorps record (columns Group, oldest_age, youngest_age, sc_created_date)')
parser.add_argument('--candor-surveys', required=True,
                    help='all_surveys.csv from the CANDOR corpus')
parser.add_argument('--output-dir', default='figures',
                    help='folder where the figures are saved (default: figures)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
os.makedirs(args.output_dir, exist_ok=True)

# font and style
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
sns.set_theme(style='whitegrid', font='Arial')

# %% Load StoryCorps data
print('Loading data...')
df_storycorps = pd.read_csv(args.database_file, usecols=['Group', 'oldest_age', 'youngest_age', 'sc_created_date'])
print(f'   ... {len(df_storycorps)} records loaded')

# add date as a datetime column for plotting
df_storycorps['date'] = pd.to_datetime(df_storycorps['sc_created_date'], utc=True, errors='coerce')
# remove any records with people under 18
record_count_before = df_storycorps.shape[0]
df_storycorps = df_storycorps[(df_storycorps['oldest_age'] >= 18) & (df_storycorps['youngest_age'] >= 18)]
print(f'removed {record_count_before - df_storycorps.shape[0]}/{record_count_before} records for including someone under 18.')
# include only the reference group
record_count_before = df_storycorps.shape[0]
df_storycorps = df_storycorps[df_storycorps['Group'] == 'Reference']
print(f'removed {record_count_before - df_storycorps.shape[0]}/{record_count_before} records for not being in the Reference group.')

# %% Load the Switchboard corpus and get speaker ages from birth year and conversation date
switchboard_corpus = Corpus(download('switchboard-corpus'))
df_speakers = switchboard_corpus.get_speakers_dataframe().reset_index(drop=False)
df_switchboard = switchboard_corpus.get_conversations_dataframe().reset_index(drop=False)

for row_index, row in df_switchboard.iterrows():
    talk_year = int(row['meta.talk_day'].split('-')[0])
    speaker_ages = []
    for speaker_id in switchboard_corpus.get_conversation(row['id']).get_speaker_ids():
        birth_year = df_speakers.loc[df_speakers['id'] == speaker_id, 'meta.birth_year'].values[0]
        speaker_ages.append(talk_year - birth_year)
    df_switchboard.at[row_index, 'oldest_age'] = max(speaker_ages)
    df_switchboard.at[row_index, 'youngest_age'] = min(speaker_ages)

df_switchboard['date'] = pd.to_datetime(df_switchboard['meta.talk_day'], utc=True, errors='coerce')
# remove any conversations with people under 18
df_switchboard = df_switchboard[(df_switchboard['oldest_age'] >= 18) & (df_switchboard['youngest_age'] >= 18)]

# %% Load the CANDOR corpus survey data (one row per speaker) and get the ages in each conversation
df_surveys = pd.read_csv(args.candor_surveys)
df_candor = pd.DataFrame({'id': df_surveys['convo_id'].unique()})
df_candor['oldest_age'] = 0
df_candor['youngest_age'] = 0
for row_index, row in df_candor.iterrows():
    survey_rows = df_surveys[df_surveys['convo_id'] == row['id']]
    if len(survey_rows) != 2:
        print(f'Warning: convo_id {row["id"]} has {len(survey_rows)} survey rows (expected 2)')
    speaker_ages = survey_rows['age'].tolist()
    df_candor.at[row_index, 'oldest_age'] = max(speaker_ages)
    df_candor.at[row_index, 'youngest_age'] = min(speaker_ages)
    # conversation date (taken from the last survey row)
    df_candor.at[row_index, 'date'] = pd.to_datetime(survey_rows['date'].values[-1], utc=True, errors='coerce')

# remove any conversations with people under 18
df_candor = df_candor[(df_candor['oldest_age'] >= 18) & (df_candor['youngest_age'] >= 18)]

corpora = [(df_storycorps, 'tab:blue', 'StoryCorps'),
           (df_switchboard, 'tab:orange', 'Switchboard'),
           (df_candor, 'tab:green', 'CANDOR')]

# %% Fig. S2A: histogram of the older speaker's age in each corpus
min_age = min(df['youngest_age'].min() for df, _, _ in corpora)
max_age = max(df['oldest_age'].max() for df, _, _ in corpora)
hist_bins = np.arange(min_age, max_age + 1, 1) - 0.5
plt.figure(figsize=(6, 2), dpi=300)
for df, color, title in corpora:
    sns.histplot(data=df, x='oldest_age', fill=True, alpha=0.5, color=color, edgecolor='black', label=title, bins=hist_bins)
plt.legend()
plt.grid(True)
plt.xlabel('Oldest Age in Conversation (years)')
plt.ylabel('Count')
plt.title('Distribution of Oldest Age in Conversational Corpora')
out_file = os.path.join(args.output_dir, 'corpus_oldest_age_histogram.png')
print(f'Saving plot to {out_file}...')
plt.savefig(out_file, bbox_inches='tight', dpi=300)
plt.close()

# %% Fig. S2B: histogram of recording date (one bin per year) in each corpus
min_date = min(df['date'].min() for df, _, _ in corpora)
max_date = max(df['date'].max() for df, _, _ in corpora)
bin_edges = pd.date_range(start=min_date.replace(month=1, day=1), # snap to Jan 1 of the earliest year
                          end=max_date.replace(month=1, day=1) + pd.DateOffset(years=1),
                          freq='YS') # year-start frequency
bin_edges_numeric = mdates.date2num(bin_edges.to_pydatetime()) # matplotlib's numeric date format (needed by seaborn for date bins)
plt.figure(figsize=(6, 2), dpi=300)
ax = plt.gca()
for df, color, title in corpora:
    date_numeric = mdates.date2num(df['date'].dt.to_pydatetime())
    sns.histplot(date_numeric, fill=True, alpha=0.5, color=color, edgecolor='black', label=title, bins=bin_edges_numeric)
# x tick labels every 5 years
ax.xaxis.set_major_locator(mdates.YearLocator(5))
ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y'))
plt.xticks(rotation=45, ha='right')
plt.legend()
plt.grid(True)
plt.xlabel('Date of Conversation')
plt.ylabel('Count')
plt.title('Distribution of Date in Conversational Corpora')
out_file = os.path.join(args.output_dir, 'corpus_date_histogram.png')
print(f'Saving plot to {out_file}...')
plt.savefig(out_file, bbox_inches='tight', dpi=300)
plt.close()

# %% Fig. S4: 2D histogram of younger vs. older speaker age in each corpus
bin_edges = np.arange(min_age, max_age + 1, 1)
for df, color, title in corpora:
    g = sns.jointplot(data=df, x='oldest_age', y='youngest_age', kind='hist', fill=True, color=color,
                      joint_kws=dict(bins=[bin_edges, bin_edges]), marginal_kws=dict(bins=bin_edges))
    # outline same-generation pairs (age difference < 10 years) and next-generation pairs (age difference 22-38 years)
    plt.plot([min_age, max_age, max_age, min_age + 10, min_age], [min_age, max_age, max_age - 10, min_age, min_age],
             color='red', linestyle=':', label='Same Generation (age difference < 10 years)')
    plt.plot([min_age + 22, max_age, max_age, min_age + 38, min_age + 22], [min_age, max_age - 22, max_age - 38, min_age, min_age],
             color='purple', linestyle=':', label='Next Generation (age difference 22-38 years)')
    plt.xlabel('Oldest Age in Conversation (years)')
    plt.ylabel('Youngest Age in Conversation (years)')
    plt.legend()
    plt.grid(True)
    plt.suptitle(f'{title} Corpus Ages')
    plt.tight_layout()
    out_file = os.path.join(args.output_dir, f'{title.lower()}_corpus_age_histogram.png')
    print(f'Saving plot to {out_file}...')
    plt.savefig(out_file, dpi=300)
    plt.close(g.figure)

print('Done!')
