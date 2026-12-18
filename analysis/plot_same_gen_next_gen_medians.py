#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
plot_same_gen_next_gen_medians.py

Compare same-generation and next-generation conversation pairs (Fig. S5).
For three features (speech rate, average statement length, and interpersonal
lexical cohesion), plot the median value at each age for each kind of pair,
as a function of the younger speaker's age (left column) and the older
speaker's age (right column). A cubic polynomial is fit to each set of
medians using median (quantile) regression.

Same-generation pairs differ in age by 0-10 years; next-generation pairs by
22-38 years. At each age, a group is only plotted if it has at least 10
records there, and ages under 18 are left out.

Inputs
------
--data-file : CSV with one row per record in the reference sample. Required
    columns: oldest_age, youngest_age (years), and one column per feature
    plotted (speech_rate, statement_length, adjacent_overlap_all_para_div_seg).
--feature-table : CSV describing each feature (default: feature_table.csv
    next to this script); its Name column gives the y-axis labels.
--output-dir : folder where the figure is saved (created if needed)

Outputs
-------
<output-dir>/same_gen_next_gen_medians.pdf : the figure (3 rows x 2 columns)

Example
-------
    python plot_same_gen_next_gen_medians.py \\
        --data-file data/interview_level_data_db_min_5_samples.csv \\
        --output-dir figures

Pipeline stage
--------------
Figure step. It runs on the final reference sample (the records left after
removing ages with fewer than 5 records; see the README), with feature values
already calculated. The two groups match the regions outlined in Fig. S4
(plot_corpus_age_histograms.py).

Common problems
---------------
- statsmodels may print "IterationLimitWarning" or "Maximum number of
  iterations reached" while fitting; the fits use a loose tolerance
  (p_tol=0.1) because some did not converge otherwise.
- KeyError for a feature: the data file is missing one of the feature columns
  listed in FEATURES_TO_PLOT below.

Attribution
-----------
Quantile regression: statsmodels (BSD-3-Clause license, https://www.statsmodels.org).
Plots: matplotlib.

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from matplotlib import pyplot as plt
from matplotlib.ticker import MultipleLocator

# %% Parse inputs
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--data-file', required=True,
                    help='CSV with one row per record (oldest_age, youngest_age, and feature columns)')
parser.add_argument('--feature-table', default=os.path.join(SCRIPT_DIR, 'feature_table.csv'),
                    help='CSV describing each feature (default: feature_table.csv next to this script)')
parser.add_argument('--output-dir', default='figures',
                    help='folder where the figure is saved (default: figures)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
os.makedirs(args.output_dir, exist_ok=True)

# %% Settings
FEATURES_TO_PLOT = ['speech_rate', 'statement_length', 'adjacent_overlap_all_para_div_seg'] # one row of plots each
AGE_COLUMNS = ['youngest_age', 'oldest_age'] # one column of plots each
AGE_LABELS = ['Youngest Age', 'Oldest Age']
SAME_GEN_AGE_DIFFERENCE = (0, 10) # (min, max) age difference in years, inclusive
NEXT_GEN_AGE_DIFFERENCE = (22, 38)
MIN_SAMPLE_COUNT = 10 # leave out any age where a group has fewer records than this
MIN_AGE = 18 # leave out ages below this
POLY_DEGREE = 3 # degree of the polynomial fit to the medians

# %% Load data
print('Loading data...')
data_df = pd.read_csv(args.data_file, usecols=AGE_COLUMNS + FEATURES_TO_PLOT)
print(f'   ... {len(data_df)} records loaded')
df_features = pd.read_csv(args.feature_table)
feature_names = dict(zip(df_features['Feature'], df_features['Name']))

# %% Find same-generation and next-generation pairs
data_df['age_difference'] = data_df['oldest_age'] - data_df['youngest_age']
data_df['same_generation'] = data_df['age_difference'].between(*SAME_GEN_AGE_DIFFERENCE, inclusive='both')
data_df['next_generation'] = data_df['age_difference'].between(*NEXT_GEN_AGE_DIFFERENCE, inclusive='both')

# for each group, remove ages below MIN_AGE and ages with fewer than MIN_SAMPLE_COUNT records
# (applied for both age columns in turn, so a record is kept only if both its ages pass)
for group in ['same_generation', 'next_generation']:
    for age_column in AGE_COLUMNS:
        print(f'Removing {age_column} < {MIN_AGE} from group {group}.')
        data_df.loc[data_df[age_column] < MIN_AGE, group] = False

        age_counts = data_df[data_df[group]].groupby(age_column).size()
        ages_to_remove = age_counts[age_counts < MIN_SAMPLE_COUNT].index
        print(f'Removing {age_column} values {list(ages_to_remove)} from group {group} because they have fewer than {MIN_SAMPLE_COUNT} records.')
        data_df.loc[data_df[group] & data_df[age_column].isin(ages_to_remove), group] = False


# %% Fit and plot
def fit_median_polynomial(x, y, degree):
    """Fit a polynomial to (x, y) with median (quantile) regression. Returns the integer ages from min(x) to max(x)
    and the fitted values there."""
    terms = ' + '.join([f'I(x**{d})' for d in range(2, degree + 1)])
    formula = f'y ~ x + {terms}' if degree > 1 else 'y ~ x'
    # p_tol is loose because some fits did not converge with the default
    model_results = smf.quantreg(formula, data=pd.DataFrame({'x': x, 'y': y})).fit(q=0.5, missing='drop', max_iter=4000, p_tol=1e-1)
    x_fit = np.arange(min(x), max(x) + 1, 1)
    return x_fit, model_results.predict(pd.DataFrame({'x': x_fit}))


fig, ax = plt.subplots(len(FEATURES_TO_PLOT), len(AGE_COLUMNS), figsize=(8, 12), sharex='col', sharey='row', layout='tight')
for age_index, age_column in enumerate(AGE_COLUMNS):
    for feature_index, feature in enumerate(FEATURES_TO_PLOT):
        plt.sca(ax[feature_index, age_index])
        # median at each age for each group
        median_same_gen = data_df[data_df['same_generation']].groupby(age_column)[feature].median().reset_index()
        median_next_gen = data_df[data_df['next_generation']].groupby(age_column)[feature].median().reset_index()
        # polynomial fit to each group's medians
        x_same_gen, y_pred_same_gen = fit_median_polynomial(median_same_gen[age_column], median_same_gen[feature], POLY_DEGREE)
        x_next_gen, y_pred_next_gen = fit_median_polynomial(median_next_gen[age_column], median_next_gen[feature], POLY_DEGREE)

        plt.plot(median_same_gen[age_column], median_same_gen[feature], '.', label='Same Generation Median', color='red', alpha=0.4)
        plt.plot(median_next_gen[age_column], median_next_gen[feature], '.', label='Next Generation Median', color='purple', alpha=0.4)
        plt.plot(x_same_gen, y_pred_same_gen, label='Same Generation Poly Fit', color='red', linestyle='-')
        plt.plot(x_next_gen, y_pred_next_gen, label='Next Generation Poly Fit', color='purple', linestyle='-')
        if age_index == 0 and feature_index == 0:
            plt.legend()
        plt.grid()
        plt.xlabel(AGE_LABELS[age_index])
        plt.ylabel(feature_names.get(feature, feature))

# x ticks every 10 years (20, 30, 40, ...)
for axis in ax.flat:
    axis.xaxis.set_major_locator(MultipleLocator(10))

# %% Save
# lay the figure out once and keep that layout: otherwise the tight layout is redone while the PDF is drawn,
# after the page size has been set, and the last x tick label (e.g. 100) can fall off the right edge
fig.canvas.draw()
fig.set_layout_engine('none')
out_file = os.path.join(args.output_dir, 'same_gen_next_gen_medians.pdf')
print(f'Saving figure to {out_file}...')
plt.savefig(out_file, bbox_inches='tight', dpi=300)
plt.close(fig)
print('Done!')
