#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_pnas_appendix_table.py

Make Table S2 of the SI Appendix: the mean, standard deviation, median, and
inter-quartile range (IQR) of each feature in the StoryCorps reference
sample, ignoring age. Values are rounded to 3 significant figures.

Inputs
------
--data-file : CSV with one row per StoryCorps record. Columns used: Group
    (only rows with Group == "Reference" are used) and one column per feature
    named in the feature table's Feature column.
--feature-table : CSV describing each feature (default: feature_table.csv
    next to this script). Columns used: Feature, Name. Rows appear in the
    table in the same order as in this file.
--output-dir : folder where the table is saved (created if needed)

Outputs
-------
<output-dir>/feature_summary_table.tex : the table as a LaTeX tabular
    (uses \\toprule/\\midrule/\\bottomrule from the booktabs package). It is
    also printed to the console.
<output-dir>/feature_summary_table.csv : the same table as a CSV.

Example
-------
    python make_pnas_appendix_table.py \\
        --data-file data/interview_level_data_db.csv \\
        --output-dir appendix

Pipeline stage
--------------
Summary step. Runs on the final per-record feature table (after feature
extraction and selection of the reference sample; see the README).

Common problems
---------------
- KeyError for a feature name: the data file lacks a column listed in the
  feature table's Feature column.
- ImportError mentioning jinja2: pandas needs the jinja2 package to write
  LaTeX. Install it with the pinned requirements.
- In the manuscript, some long names were shortened by hand to fit the page
  (e.g., "Info." for "Information" and "Sim." for "Similarity").

Attribution
-----------
pandas (and jinja2, which pandas uses to write LaTeX).

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import os

import pandas as pd

# %% Parse inputs
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--data-file', required=True,
                    help='CSV with one row per StoryCorps record (columns Group and one per feature)')
parser.add_argument('--feature-table', default=os.path.join(SCRIPT_DIR, 'feature_table.csv'),
                    help='CSV describing each feature (default: feature_table.csv next to this script)')
parser.add_argument('--output-dir', default='appendix',
                    help='folder where the table is saved (default: appendix)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
os.makedirs(args.output_dir, exist_ok=True)

# %% Settings
REFERENCE_GROUP = 'Reference'

df_feature_info = pd.read_csv(args.feature_table)

# %% Load input data
print('Loading data...')
data_df = pd.read_csv(args.data_file)
reference_df = data_df.loc[data_df.Group == REFERENCE_GROUP]
print(f'   ... {len(data_df)} records loaded ({len(reference_df)} in the {REFERENCE_GROUP} group)')

# %% Summarize each feature in the reference group, ignoring age
rows = []
for feature, name in zip(df_feature_info.Feature, df_feature_info.Name):
    values = reference_df[feature]
    rows.append({'Feature': name,
                 'Mean': f'{values.mean():.3g}',
                 'STD': f'{values.std():.3g}',
                 'Median': f'{values.median():.3g}',
                 'IQR': f'{values.quantile(0.75) - values.quantile(0.25):.3g}'})
df_summary = pd.DataFrame(rows)

# %% Save
latex = df_summary.style.hide(axis='index').to_latex(hrules=True)
print(latex)
out_file = os.path.join(args.output_dir, 'feature_summary_table.tex')
with open(out_file, 'w') as f:
    f.write(latex)
print(f'Saved {out_file}')
out_file = os.path.join(args.output_dir, 'feature_summary_table.csv')
df_summary.to_csv(out_file, index=False)
print(f'Saved {out_file}')
