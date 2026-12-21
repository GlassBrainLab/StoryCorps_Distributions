#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_pnas_appendix_pages.py

Write the LaTeX for the one-page-per-feature section of SI Appendix D
(Figs. S6-S32 and Tables S3-S29). Each page has the feature's name, its scale
and category, a one-line description, its centile-curve figure, and a table
of the polynomial equations for its 5th, 10th, 25th, 50th, 75th, 90th, and
95th centiles as a function of age.

Pages are ordered by scale (Micro, Macro, Super), then by category
(Productivity, Diversity, Complexity, Cohesion), then by the row order of the
feature table.

Inputs
------
--feature-table : CSV describing each feature (default: feature_table.csv
    next to this script). Columns used: Feature, Scale, Group, Name,
    Description, Source.
--fit-dir : folder of polynomial fits to the reference-sample centiles. For
    each feature and centile it must contain a file named
    oldest_age_v_<feature>_poly_degree<D>_q<centile>_stats.csv, where <D> is
    the polynomial degree. Each file is a 1-column table (index in the first
    column, values in a column named "0") with rows "intercept",
    "coefficient x", and "coefficient x**2" ... "coefficient x**<D>".
--chart-dir : folder with each feature's centile-curve figure, named
    oldest_age_v_<feature>.png
--output-dir : folder where the LaTeX and figures are saved (created if needed)

Outputs
-------
<output-dir>/appendix_pages.tex : LaTeX for the appendix pages, to \\input{}
    into the SI. It uses \\toprule/\\midrule/\\bottomrule (booktabs package)
    and assumes a two-column document (it switches to one column for these
    pages and back to two columns at the end).
<output-dir>/appendix_figures/oldest_age_v_<feature>.png : copies of the
    centile-curve figures, at the paths the LaTeX expects.

Example
-------
    python make_pnas_appendix_pages.py \\
        --fit-dir results/norm_curves/wls_fit/_data/reference \\
        --chart-dir results/norm_curves/wls_fit/quantile_charts/reference \\
        --output-dir appendix

Pipeline stage
--------------
Last step, after the centile curves are fit. The fit files and centile-curve
figures come from the norm-curve step (Harrell-Davis centiles at each age,
then weighted-least-squares polynomial fits; see the README), which runs on
the final reference sample.

Common problems
---------------
- FileNotFoundError for a *_stats.csv file: --fit-dir is wrong, or the fits
  were not run for that feature/centile.
- Missing figure warnings: --chart-dir is wrong or a figure wasn't made. The
  LaTeX is still written, but it will not compile until the figure exists.
- LaTeX special characters (# $ % & _ { } ~ ^ \\) in the feature table's
  descriptions are escaped automatically.

Attribution
-----------
pandas. The LaTeX targets the PNAS LaTeX template.

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import os
import shutil
from glob import glob

import pandas as pd

# %% Parse inputs
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--feature-table', default=os.path.join(SCRIPT_DIR, 'feature_table.csv'),
                    help='CSV describing each feature (default: feature_table.csv next to this script)')
parser.add_argument('--fit-dir', required=True,
                    help='folder with oldest_age_v_<feature>_poly_degree<D>_q<centile>_stats.csv files')
parser.add_argument('--chart-dir', required=True,
                    help='folder with oldest_age_v_<feature>.png centile-curve figures')
parser.add_argument('--output-dir', default='appendix',
                    help='folder where the LaTeX and figures are saved (default: appendix)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
figure_dir = os.path.join(args.output_dir, 'appendix_figures')
os.makedirs(figure_dir, exist_ok=True)

# %% Settings
SCALES = ['Micro', 'Macro', 'Super']
GROUPS = ['Productivity', 'Diversity', 'Complexity', 'Cohesion']
CENTILES = [5, 10, 25, 50, 75, 90, 95]
AGE_COLUMN = 'oldest_age'

df_features = pd.read_csv(args.feature_table)


# %% Helper functions
def escape_latex(text):
    """Escape characters that have a special meaning in LaTeX."""
    replacements = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_',
                    '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}
    return ''.join(replacements.get(char, char) for char in text)


def format_number(value):
    """Format a number to 3 significant figures for LaTeX math, writing exponents as (a \\times 10^{b})."""
    field_contents = f'{value:#.3g}'
    if 'e' in field_contents:
        base, exponent = field_contents.split('e')
        return f'{base} \\times 10^{{{int(exponent)}}}'
    return field_contents


def centile_equation(feature, centile):
    """Read the polynomial fit of one feature/centile and write it as a LaTeX equation (highest power first)."""
    files = glob(os.path.join(args.fit_dir, f'{AGE_COLUMN}_v_{feature}_poly_degree*_q{centile}_stats.csv'))
    if not files:
        raise FileNotFoundError(f'No fit file for {feature}, centile {centile} in {args.fit_dir}')
    degree = int(os.path.basename(files[0]).split('poly_degree')[1].split('_q')[0])
    coefficients = pd.read_csv(files[0], index_col=0)['0'].to_dict()
    equation = '$'
    for power in range(degree, 0, -1):
        if power == 1:
            value, term = coefficients['coefficient x'], 'x'
        else:
            value, term = coefficients[f'coefficient x**{power}'], f'x^{{{power}}}'
        number = format_number(value)
        equation += f'({number}) {term} + ' if 'times' in number else f'{number} {term} + '
    equation += format_number(coefficients['intercept']) + '$'
    return equation


# %% Write the LaTeX for every feature, and copy its centile-curve figure
lines = []
for scale in SCALES:
    for group in GROUPS:
        df_features_this = df_features[(df_features['Group'] == group) & (df_features['Scale'] == scale)]
        lines.append(r'\onecolumn')
        for _, row in df_features_this.iterrows():
            feature = row['Feature']
            title = row['Name']
            description = '' if pd.isna(row['Description']) else escape_latex(str(row['Description']))

            # title and description
            lines += ['',
                      r'\newpage',
                      r'\subsubsection*{' + title + '}',
                      r'  \emph{' + scale + 'structural ' + group + ' Feature.}',
                      r'  \\',
                      f'  {description}. Calculated using {row["Source"]}.']

            # centile-curve figure
            lines += ['',
                      r'  \begin{figure*}[h]',
                      r'    \centering',
                      r'    \includegraphics[width=0.6\linewidth]{appendix_figures/' + f'{AGE_COLUMN}_v_{feature}.png' + '}',
                      r'    \caption{Centile curves for ' + title + '.}',
                      r'    \label{fig:norm_curve_' + feature + '}',
                      r'  \end{figure*}']
            chart_file = os.path.join(args.chart_dir, f'{AGE_COLUMN}_v_{feature}.png')
            if os.path.exists(chart_file):
                shutil.copy(chart_file, figure_dir)
            else:
                print(f'Warning: centile-curve figure not found: {chart_file}')

            # table of centile equations
            lines += ['',
                      r'  \begin{table*}[h]',
                      r'    \centering',
                      r'    \caption{Equations for centile curves for ' + title + r' as a function of age in years (represented by $x$).}',
                      r'    \begin{tabular}{ll}',
                      r'      \toprule',
                      r'      Centile & Equation\\',
                      r'      \midrule']
            lines += [f'        {centile} & {centile_equation(feature, centile)}' + r' \\' for centile in CENTILES]
            lines += [r'      \bottomrule',
                      r'    \end{tabular}',
                      r'  \end{table*}']

lines.append(r'\twocolumn') # back to two-column format

# %% Save
out_file = os.path.join(args.output_dir, 'appendix_pages.tex')
with open(out_file, 'w') as f:
    f.write('\n'.join(lines) + '\n')
print(f'Saved LaTeX to {out_file} and figures to {figure_dir}')
print('Done!')
