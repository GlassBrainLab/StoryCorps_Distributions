#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calculate_peak_percentiles.py

Summarize the shape of each feature's median (50th centile) curve across the
lifespan, using the polynomial fits to the reference sample:

1. Peak and trough ages: the age at which each feature's median curve reaches
   its maximum and minimum, with the 95% bootstrap confidence intervals of
   those ages (the peak ages and CIs quoted in the Results).
2. Fig. 3: standardized median curves, one panel per feature category. Each
   curve has its peak value subtracted and is divided by the interquartile
   range (Harrell-Davis 75th minus 25th centile) at the peak age. Peaks are
   marked, and so are troughs that fall inside the age range.
3. Fig. S33: each feature's median curve as a point whose coordinates are its
   Pearson correlation with a linearly increasing trend (x) and with a
   U-shaped quadratic trend (y). Its angle summarizes the curve's shape
   (rise, peak, decline, trough), and the squared radius is the fraction of
   the curve's variance explained by its linear and quadratic terms together.

Inputs
------
--data-file : CSV with one row per record in the reference sample. Only its
    oldest_age column is read, to draw the minimum and maximum ages.
--feature-table : CSV describing each feature (default: feature_table.csv
    next to this script). Columns used: Feature, Scale, Group, Name,
    ShortName. The features are analyzed in the order of its rows.
--fit-dir : folder of weighted-least-squares polynomial fits to the median,
    with these files for each feature (<D> is the polynomial degree):
      oldest_age_v_<feature>_poly_degree<D>_q50_xy_fitted.csv
          columns x (age), y (observed value), y_fitted (fit at that age)
      oldest_age_v_<feature>_poly_degree<D>_q50_age_at_max_ci95.csv
          columns ci_lower, ci_upper: 95% CI of the age at the curve's maximum
      oldest_age_v_<feature>_poly_degree<D>_q50_age_at_min_ci95.csv
          (optional) the same for the curve's minimum
--hd-dir : folder of Harrell-Davis centile estimates at each age, with files
      oldest_age_v_<feature>_Harrell-Davis Quantile, 25_curve.csv
      oldest_age_v_<feature>_Harrell-Davis Quantile, 75_curve.csv
    each with columns x (age) and y (centile estimate).
--output-dir : folder where results are saved (created if needed)

Outputs (in --output-dir)
-------
peak_trough_ages.csv : peak and trough age of each feature's median curve,
    with their 95% CIs
standardized_median_curves.csv : the standardized curve of each feature
standardized_curves_by_group_labeled.pdf (and .svg) : Fig. 3
trajectory_shapes.csv : each feature's linear and quadratic correlations,
    shape angle, and linear+quadratic share of variance
trajectory_shapes.pdf (and .svg) : Fig. S33
The script also prints how much of the curves' variance each polynomial
order (linear, quadratic, ...) explains.
The SVG files keep text editable (for touch-ups in a vector-graphics editor).

Example
-------
    python calculate_peak_percentiles.py \\
        --data-file data/interview_level_data_db_min_5_samples.csv \\
        --fit-dir results/norm_curves/wls_fit/_data/reference \\
        --hd-dir results/norm_curves/hd_quantiles/_data/reference \\
        --output-dir figures

Pipeline stage
--------------
Runs after the norm-curve step (Harrell-Davis centiles at each age, then
weighted-least-squares polynomial fits with bootstrap CIs; see the README),
which provides every file in --fit-dir and --hd-dir.

Common problems
---------------
- FileNotFoundError for a fit or Harrell-Davis file: --fit-dir or --hd-dir is
  wrong, or the norm-curve step wasn't run for that feature. Only the median
  (q50) fit is used here.
- ValueError when stacking the median curves for Fig. S33: the fits of different
  features cover different ages; all must use the same age range.
- If Arial isn't installed, matplotlib falls back to another sans-serif font
  and prints a "findfont" warning. Figure sizes are fixed at print size
  (PNAS single column), so a different font changes the label layout a bit.

Attribution
-----------
Plots: matplotlib. Harrell-Davis estimator:
F. E. Harrell and C. E. Davis, Biometrika 69, 635-640 (1982).

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import os
from glob import glob

import numpy as np
import pandas as pd
from matplotlib import patheffects
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.transforms import Bbox

# %% Parse inputs
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--data-file', required=True,
                    help='CSV with one row per record in the reference sample (column oldest_age)')
parser.add_argument('--feature-table', default=os.path.join(SCRIPT_DIR, 'feature_table.csv'),
                    help='CSV describing each feature (default: feature_table.csv next to this script)')
parser.add_argument('--fit-dir', required=True,
                    help='folder with the polynomial fits to the median (*_q50_xy_fitted.csv, *_q50_age_at_max_ci95.csv)')
parser.add_argument('--hd-dir', required=True,
                    help="folder with the Harrell-Davis centiles ('*_Harrell-Davis Quantile, 25_curve.csv', '..., 75_curve.csv')")
parser.add_argument('--output-dir', default='figures',
                    help='folder where results are saved (default: figures)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
os.makedirs(args.output_dir, exist_ok=True)

# font
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.sans-serif'] = ['Arial', 'Helvetica', 'DejaVu Sans']
plt.rcParams['font.size'] = 14

# %% Settings
x_col = 'oldest_age' # age of each conversation = age of its older speaker
x_label = 'Age (years)'
quantile_percent = 50 # centile whose curve is analyzed (50 = median)

# feature information
df_features = pd.read_csv(args.feature_table)
y_columns = df_features['Feature'].tolist()
feature_group_dict = dict(zip(df_features['Feature'], df_features['Group'])) # feature category
feature_scale_dict = dict(zip(df_features['Feature'], df_features['Scale']))
feature_nickname_dict = dict(zip(df_features['Feature'], df_features['Name']))
shape_short_name_dict = dict(zip(df_features['Feature'], df_features['ShortName'])) # short names for the compact print figures

group_color_dict = {'Productivity': 'tab:blue',
                    'Diversity': 'tab:orange',
                    'Complexity': 'tab:green',
                    'Cohesion': 'tab:red'}
scale_linespec_dict = {'Micro': ':',
                       'Macro': '--',
                       'Super': '-'}

# %% Load data (only the ages are needed)
print('Loading data...')
data_df = pd.read_csv(args.data_file, usecols=[x_col])
print(f'   ... {len(data_df)} records loaded')
age_min, age_max = data_df[x_col].min(), data_df[x_col].max()

# %% Get each feature's median curve, find its peak and trough ages, and standardize it
peak_rows = []
curve_tables = []
poly_degrees = {}
for y_col in y_columns:
    print(f'   {y_col} by {x_col}')
    fit_files = glob(os.path.join(args.fit_dir, f'{x_col}_v_{y_col}_poly_degree*_q{quantile_percent}_xy_fitted.csv'))
    if not fit_files:
        raise FileNotFoundError(f'No q{quantile_percent} fit found for {x_col} vs {y_col} in {args.fit_dir}')
    fit_file = fit_files[0]
    poly_degrees[y_col] = int(os.path.basename(fit_file).split('poly_degree')[1].split('_q')[0])
    print(f'      best fit has polynomial degree {poly_degrees[y_col]}')
    df_fitted = pd.read_csv(fit_file)

    # ages at the curve's maximum and minimum, and their 95% CIs
    x_peak = df_fitted.loc[df_fitted['y_fitted'].idxmax(), 'x']
    x_trough = df_fitted.loc[df_fitted['y_fitted'].idxmin(), 'x']
    df_ci = pd.read_csv(fit_file.replace('_xy_fitted.csv', '_age_at_max_ci95.csv'))
    try:
        df_min_ci = pd.read_csv(fit_file.replace('_xy_fitted.csv', '_age_at_min_ci95.csv'))
        trough_ci_lower, trough_ci_upper = df_min_ci['ci_lower'].values[0], df_min_ci['ci_upper'].values[0]
    except FileNotFoundError:
        print(f'      No age_at_min CI file for {y_col}; trough CI left blank')
        trough_ci_lower, trough_ci_upper = np.nan, np.nan
    peak_rows.append({'y_column': y_col,
                      'name': feature_nickname_dict[y_col],
                      'x_column': x_col,
                      'poly_degree': poly_degrees[y_col],
                      'peak_x': x_peak,
                      'peak_x_ci_lower': df_ci['ci_lower'].values[0],
                      'peak_x_ci_upper': df_ci['ci_upper'].values[0],
                      'trough_x': x_trough,
                      'trough_x_ci_lower': trough_ci_lower,
                      'trough_x_ci_upper': trough_ci_upper})
    print(f'      peak at {x_col}={x_peak:.0f} (95% CI {df_ci["ci_lower"].values[0]:.0f}-{df_ci["ci_upper"].values[0]:.0f})')

    # interquartile range at the peak age, from the Harrell-Davis 25th and 75th centiles
    df_hd_25 = pd.read_csv(os.path.join(args.hd_dir, f'{x_col}_v_{y_col}_Harrell-Davis Quantile, 25_curve.csv'))
    df_hd_75 = pd.read_csv(os.path.join(args.hd_dir, f'{x_col}_v_{y_col}_Harrell-Davis Quantile, 75_curve.csv'))
    iqr_at_peak = df_hd_75.loc[df_hd_75['x'] == x_peak, 'y'].values[0] - df_hd_25.loc[df_hd_25['x'] == x_peak, 'y'].values[0]
    # standardized curve: 0 at the peak, in units of the IQR at the peak age
    df_fitted['y_fitted_standardized'] = (df_fitted['y_fitted'] - df_fitted.loc[df_fitted['x'] == x_peak, 'y_fitted'].values[0]) / iqr_at_peak
    # keep one row per age, sorted by age
    df_fitted = df_fitted.groupby('x').mean().reset_index().sort_values('x')
    curve_tables.append(pd.DataFrame({'y_column': y_col,
                                      'x_column': x_col,
                                      'x': df_fitted['x'],
                                      'y_fitted_standardized': df_fitted['y_fitted_standardized']}))

df_peak_percentiles = pd.DataFrame(peak_rows)
df_standardized_curves = pd.concat(curve_tables, ignore_index=True)
df_peak_percentiles.to_csv(os.path.join(args.output_dir, 'peak_trough_ages.csv'), index=False)
df_standardized_curves.to_csv(os.path.join(args.output_dir, 'standardized_median_curves.csv'), index=False)
print(f'Saved peak/trough ages and standardized curves to {args.output_dir}')


def get_curve(y_col):
    """Standardized median curve of one feature, sorted by age."""
    return df_standardized_curves.loc[df_standardized_curves['y_column'] == y_col].sort_values('x')


# %% Fig. 3: standardized median curves, one panel per feature category, with each feature's short name to the right
# of its panel at the height where its curve ends (oldest age). Labels that would overlap are nudged apart vertically
# (as little as possible, keeping their order), with a thin leader line back to the curve's end.
# Drawn at its printed size (one full PNAS column), so font sizes and line widths are true sizes on the page.
group_subplots_fig_size_in = (3.42, 8.85) # (width, height): PNAS single column = 8.7 cm wide; full-page height = 22.5 cm
group_subplots_font_pt = 8
labeled_subplots_label_font_pt = 6.5 # feature-name labels (PNAS minimum is 6 pt)
labeled_subplots_label_line_spacing = 1.15 # minimum vertical distance between labels, as a multiple of their font size
labeled_subplots_edge_margin_in = 0.04 # keep everything at least this far inside the figure edges (absorbs small
                                       # differences between the on-screen text measurement and PDF/SVG text widths)
subplot_show_troughs = 'interior' # 'interior': mark each curve's minimum only when it's more than 1 year from either end
                                  # of the age range; 'all': mark every curve's minimum; None: no troughs
group_peak_marker_kwargs = dict(marker='+', markersize=6, markeredgewidth=1.2, color='black', linestyle='none')
group_trough_marker_kwargs = dict(marker='x', markersize=4.5, markeredgewidth=1, color='black', linestyle='none')


def mark_trough(ax, df_fitted, y_col, show_troughs, marker_kwargs):
    """Mark a curve's minimum (from df_peak_percentiles) on its plotted line, following the show_troughs option."""
    if not show_troughs:
        return
    trough_x = df_peak_percentiles.loc[df_peak_percentiles['y_column'] == y_col, 'trough_x'].values
    if len(trough_x) == 0 or not np.isfinite(float(trough_x[0])):
        return
    trough_x = float(trough_x[0])
    x_vals = df_fitted['x'].values.astype(float)
    if show_troughs == 'interior' and not ((trough_x - x_vals.min() > 1) and (x_vals.max() - trough_x > 1)):
        return
    trough_y = df_fitted['y_fitted_standardized'].values.astype(float)[np.argmin(np.abs(x_vals - trough_x))]
    ax.plot(trough_x, trough_y, zorder=4, **marker_kwargs)


def spread_label_positions(positions, min_gap):
    """Move 1-D label positions apart so neighbors are at least min_gap apart, keeping their order and moving them as
    little as possible (least squares, via isotonic regression with pool-adjacent-violators). Returns positions in the
    original order."""
    positions = np.asarray(positions, dtype=float)
    order = np.argsort(positions)
    shifted = positions[order] - min_gap * np.arange(len(positions)) # spaced labels <=> non-decreasing shifted values
    blocks = [] # [mean, count] of pooled blocks
    for value in shifted:
        blocks.append([value, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            (mean_2, count_2), (mean_1, count_1) = blocks.pop(), blocks.pop()
            blocks.append([(mean_1*count_1 + mean_2*count_2) / (count_1 + count_2), count_1 + count_2])
    fitted = np.concatenate([[mean] * count for mean, count in blocks]) + min_gap * np.arange(len(positions))
    spread = np.empty_like(fitted)
    spread[order] = fitted
    return spread


plt.rcParams['font.size'] = group_subplots_font_pt
feature_groups = list(group_color_dict.keys())
fig, axes = plt.subplots(len(feature_groups), 1, figsize=group_subplots_fig_size_in, dpi=300, sharex=True, sharey=True)
axes = np.atleast_1d(axes)
scale_legend_handles = [Line2D([0], [0], color='gray', linestyle=linespec, linewidth=1, label=scale) for scale, linespec in scale_linespec_dict.items()]
if subplot_show_troughs:
    # legend fills column by column, so interleave to get rows: Micro Macro Super / Peak Trough
    marker_handles = [Line2D([0], [0], label='Peak', **group_peak_marker_kwargs), Line2D([0], [0], label='Trough', **group_trough_marker_kwargs)]
    scale_legend_handles = [handle for pair in zip(scale_legend_handles, marker_handles + [None]) for handle in pair if handle is not None]
curve_ends = {feature_group: [] for feature_group in feature_groups} # (end x, end y, short name) of each curve, per subplot
for ax, feature_group in zip(axes, feature_groups):
    group_color = group_color_dict[feature_group]
    for y_col in y_columns:
        if feature_group_dict.get(y_col) != feature_group:
            continue
        scale_linespec = scale_linespec_dict[feature_scale_dict[y_col]]
        df_fitted = get_curve(y_col)
        ax.plot(df_fitted['x'], df_fitted['y_fitted_standardized'], label=feature_nickname_dict[y_col], color=group_color, linestyle=scale_linespec, linewidth=1, alpha=0.5)
        # mark the peak (standardized value is 0 at the peak by construction) and, optionally, the trough
        peak_x = df_peak_percentiles.loc[df_peak_percentiles['y_column'] == y_col, 'peak_x'].values[0]
        ax.plot(peak_x, 0, zorder=4, **group_peak_marker_kwargs)
        mark_trough(ax, df_fitted, y_col, subplot_show_troughs, group_trough_marker_kwargs)
        curve_ends[feature_group].append((float(df_fitted['x'].values[-1]), float(df_fitted['y_fitted_standardized'].values[-1]),
                                          shape_short_name_dict.get(y_col, feature_nickname_dict[y_col])))
    # vertical lines at the min and max ages in the data
    ax.axvline(x=age_min, color='gray', linestyle='-', linewidth=1)
    ax.axvline(x=age_max, color='gray', linestyle='-', linewidth=1)
    ax.set_ylabel(feature_group)
    ax.grid(True, linewidth=0.4)
    ax.tick_params(length=2, width=0.5, pad=1.5)
    for spine in ax.spines.values():
        spine.set_linewidth(0.5)
axes[0].legend(handles=scale_legend_handles, ncol=len(scale_linespec_dict), loc='lower center', bbox_to_anchor=(0.5, 1.02),
               frameon=False, fontsize=group_subplots_font_pt, handlelength=2.5, columnspacing=1.2, labelspacing=0.3,
               borderaxespad=0) # above the top subplot: scales, then peak/trough
axes[-1].set_xlabel(x_label)
axes[-1].set_xticks(np.arange(np.ceil(age_min / 10) * 10, age_max + 0.1, 10)) # every 10 years (shared by all subplots)
plt.setp(axes[-1].get_xticklabels(), rotation=45, ha='right', rotation_mode='anchor') # 45 degrees, each label ending at its tick
axes[0].set_title('Standardized Median Curves', fontsize=group_subplots_font_pt, pad=(3.8 if subplot_show_troughs else 2.3) * group_subplots_font_pt) # room for the legend rows

# leave a column on the right for the labels: measure the widest label, then lay out the subplots in the remaining width
fig.canvas.draw()
renderer = fig.canvas.get_renderer()
label_widths_in = []
for ends in curve_ends.values():
    for _, _, name in ends:
        probe = fig.text(0, 0, name, fontsize=labeled_subplots_label_font_pt)
        label_widths_in.append(probe.get_window_extent(renderer).width / fig.dpi)
        probe.remove()
leader_in = 0.16 # horizontal room for the leader line between the subplot edge and the label
label_column_in = max(label_widths_in) + leader_in + 0.03
plt.tight_layout(pad=0.3, rect=[0, 0, 1 - label_column_in / group_subplots_fig_size_in[0], 1])
plt.subplots_adjust(hspace=0.08) # reduce vertical space between subplots

# labels: start at each curve's end height, then spread apart (minimum gap converted from points to data units)
axes[0].set_ylim(axes[0].get_ylim()) # freeze the (shared) y limits so the leader lines don't rescale the subplots


def draw_feature_labels():
    """Draw each subplot's feature labels and leader lines for the current subplot positions. Returns the artists."""
    artists = []
    for ax, feature_group in zip(axes, feature_groups):
        ends = curve_ends[feature_group]
        if not ends:
            continue
        y_low, y_high = ax.get_ylim()
        fig_width_in, fig_height_in = fig.get_size_inches()
        data_per_pt = (y_high - y_low) / (ax.get_position().height * fig_height_in * 72)
        min_gap = labeled_subplots_label_line_spacing * labeled_subplots_label_font_pt * data_per_pt
        label_ys = spread_label_positions([end_y for _, end_y, _ in ends], min_gap)
        axes_width_in = ax.get_position().width * fig_width_in
        label_x = 1 + leader_in / axes_width_in # just right of the subplot, in axes fraction
        elbow_x = 1 + 0.03 / axes_width_in # leader runs flat out of the subplot to here, then angles to the label's height
        x_low, x_high = ax.get_xlim()
        leader_transform = ax.get_yaxis_transform() # x in axes fraction, y in data
        for (end_x, end_y, name), label_y in zip(ends, label_ys):
            artists += ax.plot([(end_x - x_low) / (x_high - x_low), elbow_x, label_x - 0.02 / axes_width_in], [end_y, end_y, label_y],
                               transform=leader_transform, color='0.6', linewidth=0.4, clip_on=False, zorder=1)
            artists.append(ax.text(label_x, label_y, name, transform=leader_transform, ha='left', va='center',
                                   fontsize=labeled_subplots_label_font_pt, color=group_color_dict[feature_group], clip_on=False))
    return artists


# draw the labels, measure everything in the figure, and shrink the subplots until nothing reaches past the edges
# (labels are redrawn each time, since their spacing and positions depend on the subplot sizes)
for fit_pass in range(5):
    label_artists = draw_feature_labels()
    fig.canvas.draw()
    content_bbox = fig.get_tightbbox(fig.canvas.get_renderer()) # in inches
    fig_width_in, fig_height_in = fig.get_size_inches()
    overflow_left = labeled_subplots_edge_margin_in - content_bbox.x0
    overflow_right = content_bbox.x1 - (fig_width_in - labeled_subplots_edge_margin_in)
    overflow_bottom = labeled_subplots_edge_margin_in - content_bbox.y0
    overflow_top = content_bbox.y1 - (fig_height_in - labeled_subplots_edge_margin_in)
    if max(overflow_left, overflow_right, overflow_bottom, overflow_top) <= 0.005:
        break
    subplot_params = fig.subplotpars
    plt.subplots_adjust(left=subplot_params.left + max(overflow_left, 0) / fig_width_in,
                        right=subplot_params.right - max(overflow_right, 0) / fig_width_in,
                        bottom=subplot_params.bottom + max(overflow_bottom, 0) / fig_height_in,
                        top=subplot_params.top - max(overflow_top, 0) / fig_height_in)
    for artist in label_artists:
        artist.remove()
labeled_subplots_path = os.path.join(args.output_dir, 'standardized_curves_by_group_labeled')
with plt.rc_context({'svg.fonttype': 'none'}): # editable text
    fig.savefig(labeled_subplots_path + '.svg', format='svg') # exact figure size (no tight bounding box)
fig.savefig(labeled_subplots_path + '.pdf', format='pdf')
plt.close(fig)
print(f'Saved Fig. 3 to {labeled_subplots_path}.pdf/.svg')

# %% Fig. S33: trajectory shape of each feature
# Each z-scored curve = sum of orthonormal polynomials on the age grid (order 1 = linear, 2 = quadratic, ...).
# Each feature is a point in the (linear, quadratic) coefficient plane. If a curve is mostly linear + quadratic it lies
# near the unit circle, and its angle summarizes its shape (rise, late peak, mid peak, early peak, decline, trough).
# Points well inside the circle have substantial higher-order (cubic+) shape.
# The figure is drawn at its final printed width, so font sizes are true point sizes on the page (PNAS asks for >= 6 pt).
# The height and plot limits are fit automatically to the content.
shape_fig_width_in = 3.42 # half-page / single journal column (PNAS: 8.7 cm)
shape_label_radius = 1.2 # radius of the ring of feature-name labels (the unit circle is radius 1)
shape_label_font_pt = 6.5 # feature names (at 7 pt, the full-length nicknames need more than 360 degrees of the ring)
shape_glyph_font_pt = 6.5 # shape names inside the circle (Rise, Early peak, ...)
shape_tick_font_pt = 6 # age tick numbers around the circle
shape_legend_font_pt = 7
shape_label_line_spacing = 1.2 # space each line of a feature name takes along the ring, as a multiple of its font size
shape_label_wrap_chars = 16 # split feature names longer than this into two balanced lines (at a space); None = never wrap
shape_glyph_radius = 0.6 # distance of the shape icons from the center of the ring (inside the circle; points sit near radius 1)
shape_glyph_angles_deg = {0: 'Rise', -45: 'Late peak', -90: 'Mid peak', -135: 'Early peak', 180: 'Decline',
                          135: 'Late trough', 90: 'Mid trough', 45: 'Early trough'}
# Scale is ordinal (Micro < Macro < Super), so encode it with circle size: small dot < larger dot < large ring.
# The largest marker is hollow so it doesn't hide smaller markers underneath it. (Category is shown by color.)
# s = marker area in points^2; filled markers get a thin black edge, the ring a thick edge in the category color.
scale_marker_style_dict = {'Micro': {'s': 7,  'filled': True,  'alpha': 1, 'linewidth': 0.3},
                           'Macro': {'s': 20, 'filled': True,  'alpha': 1, 'linewidth': 0.3},
                           'Super': {'s': 45, 'filled': False, 'alpha': 1, 'linewidth': 1.2}}
scale_draw_order = {'Super': 0, 'Macro': 1, 'Micro': 2} # draw larger markers first so smaller ones sit on top
scale_label_style_dict = {'Micro': {'fontstyle': 'italic', 'fontweight': 'normal'}, # feature-name label style by scale
                          'Macro': {'fontstyle': 'normal', 'fontweight': 'normal'},
                          'Super': {'fontstyle': 'normal', 'fontweight': 'bold'}}
order_names = ['Linear', 'Quadratic', 'Cubic', 'Quartic', 'Quintic']


def split_label_two_lines(label, max_chars):
    """Split a long label at the space closest to its middle, so it takes at most two lines of similar length."""
    if not max_chars or len(label) <= max_chars or ' ' not in label:
        return label
    space_positions = [i for i, char in enumerate(label) if char == ' ']
    split_at = min(space_positions, key=lambda i: abs(i - len(label) / 2))
    return label[:split_at] + '\n' + label[split_at + 1:]


def spread_label_angles(angles_rad, half_sizes_rad, warn_if_full=True):
    """Move label angles (on a circle) apart so labels don't overlap, keeping their order and moving them as little as
    possible (least squares). half_sizes_rad: each label's half-height along the ring (scalar or one per label), so
    neighbors i and j must be at least half_sizes[i] + half_sizes[j] apart. Returns adjusted angles in the original order."""
    angles_rad = np.asarray(angles_rad, dtype=float)
    label_count = len(angles_rad)
    half_sizes_rad = np.broadcast_to(np.asarray(half_sizes_rad, dtype=float), (label_count,))
    if label_count < 2:
        return angles_rad.copy()
    if warn_if_full and 2 * half_sizes_rad.sum() > 2*np.pi:
        print(f'   Warning: {label_count} labels need {np.degrees(2 * half_sizes_rad.sum()):.0f} degrees of the ring (360 available), '
              'so some will overlap. Shorten the names, lower shape_label_font_pt, or widen the figure.')
    # cut the circle at the widest gap between neighboring labels, turning it into a 1D problem
    order = np.argsort(angles_rad)
    sorted_angles = angles_rad[order]
    gaps = np.diff(np.concatenate([sorted_angles, [sorted_angles[0] + 2*np.pi]]))
    cut_index = (np.argmax(gaps) + 1) % label_count
    order = np.roll(order, -cut_index)
    sorted_angles = np.roll(sorted_angles, -cut_index)
    sorted_angles[sorted_angles < sorted_angles[0]] += 2*np.pi # unwrap so angles increase
    sorted_half_sizes = half_sizes_rad[order]
    # Tightest packing offsets: label k sits min_offset[k] after label 0 when all are touching. Any valid placement is
    # min_offset + a non-decreasing sequence, so the least-squares placement is an isotonic regression of
    # (desired - min_offset), solved with pool-adjacent-violators: overlapping labels merge into blocks that shift as one.
    min_offset = np.concatenate([[0], np.cumsum(sorted_half_sizes[:-1] + sorted_half_sizes[1:])])
    targets = sorted_angles - min_offset
    blocks = [] # each block: [mean target, label count]
    for target in targets:
        blocks.append([target, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            mean_b, count_b = blocks.pop()
            mean_a, count_a = blocks[-1]
            blocks[-1] = [(mean_a*count_a + mean_b*count_b) / (count_a + count_b), count_a + count_b]
    fitted = np.concatenate([[mean] * count for mean, count in blocks])
    adjusted = np.empty(label_count)
    adjusted[order] = fitted + min_offset
    return adjusted


def scale_marker_kwargs(scale, color):
    """Keyword arguments for ax.scatter that draw a feature's point in its scale's style."""
    style = scale_marker_style_dict[scale]
    if style['filled']:
        return dict(s=style['s'], marker='o', facecolor=color, edgecolor='black', linewidth=style['linewidth'], alpha=style['alpha'])
    return dict(s=style['s'], marker='o', facecolor='none', edgecolor=color, linewidth=style['linewidth'], alpha=style['alpha'])


def shape_age_mapping(fit_ages, basis):
    """Functions converting between a shape angle and the age of its peak (lower half) or trough (upper half), for a pure
    linear + quadratic curve cos(a)*linear + sin(a)*quadratic. The basis curves are exact polynomials in age, so the
    extremum is at age = -(slope term) / (2 * curvature term), which can also be solved for the angle."""
    linear_poly = np.polyfit(fit_ages, basis[:, 0], 1)    # [slope, intercept]
    quadratic_poly = np.polyfit(fit_ages, basis[:, 1], 2) # [curvature, slope, intercept]; curvature > 0 (U-shaped)
    def extremum_age_from_angle(angle_rad):
        curvature = np.sin(angle_rad) * quadratic_poly[0]
        slope_term = np.cos(angle_rad) * linear_poly[0] + np.sin(angle_rad) * quadratic_poly[1]
        return -slope_term / (2 * curvature) if abs(curvature) > 1e-12 else np.nan
    def angle_from_extremum_age(age, is_peak):
        # tan(angle) = -linear slope / (quadratic slope + 2 * curvature * age); peaks have sin(angle) < 0, troughs > 0
        angle_rad = np.arctan2(-linear_poly[0], quadratic_poly[1] + 2 * quadratic_poly[0] * age)
        return angle_rad if (np.sin(angle_rad) < 0) == is_peak else angle_rad - np.sign(angle_rad) * np.pi
    def describe_angle(angle_rad):
        extremum_age = extremum_age_from_angle(angle_rad)
        if np.isnan(extremum_age) or extremum_age <= fit_ages.min() or extremum_age >= fit_ages.max():
            return 'Rise' if np.cos(angle_rad) > 0 else 'Decline' # monotonic within the age range
        return f"{'Peak' if np.sin(angle_rad) < 0 else 'Trough'} at {extremum_age:.0f}"
    return extremum_age_from_angle, angle_from_extremum_age, describe_angle


def shape_reference_ages(fit_ages):
    """Ages (every 10 years) to mark with ticks."""
    reference_ages = np.arange(20, fit_ages.max(), 10)
    return reference_ages[(reference_ages > fit_ages.min()) & (reference_ages < fit_ages.max())]


def shape_glyph_curve(angle_rad, basis):
    """The curve shape at a given angle, scaled to a maximum absolute value of 1 (for drawing small icons)."""
    curve = np.cos(angle_rad)*basis[:, 0] + np.sin(angle_rad)*basis[:, 1]
    return curve / np.max(np.abs(curve))


def add_shape_legend(fig, font_pt):
    """Compact two-row legend at the bottom of the figure: categories (color) on the left, scales (size/fill) on the right."""
    group_legend_handles = [Line2D([0], [0], linestyle='none', marker='o', markersize=5, color=color, label=feature_group)
                            for feature_group, color in group_color_dict.items()]
    # Line2D markersize is a diameter in points, scatter s is an area in points^2, so markersize = sqrt(s)
    scale_legend_handles = []
    for scale, style in scale_marker_style_dict.items():
        marker_kwargs = scale_marker_kwargs(scale, 'gray')
        scale_legend_handles.append(Line2D([0], [0], linestyle='none', marker='o', markersize=np.sqrt(style['s']),
                                           markerfacecolor=marker_kwargs['facecolor'], markeredgecolor=marker_kwargs['edgecolor'],
                                           markeredgewidth=marker_kwargs['linewidth'], label=scale))
    legend = fig.legend(handles=group_legend_handles + scale_legend_handles, ncol=4, loc='lower center', bbox_to_anchor=(0.5, 0),
                        frameon=False, fontsize=font_pt, columnspacing=0.8, handletextpad=0.1, labelspacing=0.3, borderaxespad=0.2)
    # legend text styled like the feature labels: category names in their color, scale names in their typeface
    for text in legend.get_texts():
        if text.get_text() in group_color_dict:
            text.set_color(group_color_dict[text.get_text()])
        elif text.get_text() in scale_label_style_dict:
            text.set_fontstyle(scale_label_style_dict[text.get_text()]['fontstyle'])
            text.set_fontweight(scale_label_style_dict[text.get_text()]['fontweight'])
    return legend


def plot_shape_ring(lin_coef, quad_coef, labels, groups_list, scales_list, fit_ages, basis):
    """Each feature is a point in the (linear, quadratic) plane, with its name on a ring outside the circle.
    labels/groups_list/scales_list: one entry per feature. Returns the figure."""
    extremum_age_from_angle, angle_from_extremum_age, describe_angle = shape_age_mapping(fit_ages, basis)
    # drawn at final print width; the height is set later to fit the content
    fig = plt.figure(figsize=(shape_fig_width_in, shape_fig_width_in), dpi=300)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off() # coefficient values aren't needed to read the plot: the glyphs and age ticks carry the meaning
    circle_angles = np.linspace(0, 2*np.pi, 361)
    ax.plot(np.cos(circle_angles), np.sin(circle_angles), color='gray', linewidth=0.8)
    ax.plot([-1, 1], [0, 0], color='lightgray', linewidth=0.4, zorder=0) # crosshair inside the circle only
    ax.plot([0, 0], [-1, 1], color='lightgray', linewidth=0.4, zorder=0)

    # age ticks just inside the circle (the outside is used by feature names and their leader lines):
    # peak ages along the lower half, trough ages along the upper half
    for is_peak, arc_color in [(True, 'black'), (False, 'gray')]:
        for reference_age in shape_reference_ages(fit_ages):
            angle_rad = angle_from_extremum_age(reference_age, is_peak)
            ax.plot([0.95*np.cos(angle_rad), np.cos(angle_rad)], [0.95*np.sin(angle_rad), np.sin(angle_rad)], color=arc_color, linewidth=0.6)
            ax.text(0.88*np.cos(angle_rad), 0.88*np.sin(angle_rad), f'{reference_age:.0f}', ha='center', va='center',
                    fontsize=shape_tick_font_pt, color=arc_color)

    # small glyphs inside the circle showing the curve shape at each angle (age runs left to right in each glyph)
    glyph_half_width, glyph_half_height, glyph_radius = 0.12, 0.06, shape_glyph_radius
    glyph_x = np.linspace(-1, 1, len(fit_ages))
    for angle_deg, glyph_name in shape_glyph_angles_deg.items():
        angle_rad = np.radians(angle_deg)
        center_x, center_y = glyph_radius*np.cos(angle_rad), glyph_radius*np.sin(angle_rad)
        ax.plot(center_x + glyph_half_width*glyph_x, center_y + glyph_half_height*shape_glyph_curve(angle_rad, basis), color='black', linewidth=0.8)
        # shape names in front of the feature points, with a thin white outline around the letters: the name stays
        # readable, and any point behind it still shows between the letters
        ax.text(center_x, center_y - glyph_half_height - 0.03, glyph_name, ha='center', va='top', fontsize=shape_glyph_font_pt, color='black',
                zorder=6, path_effects=[patheffects.withStroke(linewidth=1.5, foreground='white')])

    # one point per feature: color = category, size/fill = scale
    for feature_index, scale in enumerate(scales_list):
        ax.scatter(lin_coef[feature_index], quad_coef[feature_index], zorder=3 + 0.1*scale_draw_order[scale],
                   **scale_marker_kwargs(scale, group_color_dict[groups_list[feature_index]]))

    # feature names on a ring outside the circle: each label starts at its point's angle, then neighbors are nudged
    # apart along the ring until they don't overlap. Text runs radially; an elbow leader line connects label and point.
    # The spacing needed (in data units) depends on the plot scale, so labels are redrawn while fitting the layout below.
    point_angles = np.arctan2(quad_coef, lin_coef)
    label_texts = [split_label_two_lines(label, shape_label_wrap_chars) for label in labels]
    label_line_counts = np.array([label_text.count('\n') + 1 for label_text in label_texts])
    def draw_ring_labels(data_per_inch, warn_if_full):
        artists = []
        # each label's half-height along the ring, converted from points to an angle at the label radius
        label_half_sizes_rad = (label_line_counts * shape_label_font_pt * shape_label_line_spacing / 72 * data_per_inch / 2) / shape_label_radius
        label_angles = spread_label_angles(point_angles, label_half_sizes_rad, warn_if_full)
        elbow_radius = shape_label_radius - 0.1
        for feature_index in range(len(label_texts)):
            point_angle, label_angle = point_angles[feature_index], label_angles[feature_index]
            point_radius = np.hypot(lin_coef[feature_index], quad_coef[feature_index])
            leader_radii = [point_radius + 0.03, max(elbow_radius, point_radius + 0.03), shape_label_radius - 0.02]
            leader_angles = [point_angle, point_angle, label_angle]
            artists += ax.plot([r*np.cos(a) for r, a in zip(leader_radii, leader_angles)], [r*np.sin(a) for r, a in zip(leader_radii, leader_angles)],
                               color='lightgray', linewidth=0.4, zorder=1)
            on_right_side = np.cos(label_angle) >= 0 # keep text upright: read outward on the right, inward on the left
            artists.append(ax.text(shape_label_radius*np.cos(label_angle), shape_label_radius*np.sin(label_angle), label_texts[feature_index],
                                   rotation=np.degrees(label_angle) if on_right_side else np.degrees(label_angle) + 180,
                                   rotation_mode='anchor', ha='left' if on_right_side else 'right', va='center',
                                   multialignment='left' if on_right_side else 'right', linespacing=1.0,
                                   fontsize=shape_label_font_pt, color=group_color_dict[groups_list[feature_index]],
                                   **scale_label_style_dict[scales_list[feature_index]]))
        return artists

    legend = add_shape_legend(fig, shape_legend_font_pt)

    # Fit the layout to the content: find the bounding box of everything drawn in the plot (in data units), make the
    # axes exactly that box at the full figure width, and set the figure height to match (plus the legend).
    # Text sizes are fixed in points, so their size in data units changes with the scale; a few passes converge.
    data_per_inch = 2 * (shape_label_radius + 0.9) / shape_fig_width_in # initial guess
    label_artists = []
    fit_pass_count = 6
    for fit_pass in range(fit_pass_count):
        for artist in label_artists:
            artist.remove()
        label_artists = draw_ring_labels(data_per_inch, warn_if_full=(fit_pass == fit_pass_count - 1))
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        content_box = Bbox.union([artist.get_window_extent(renderer) for artist in ax.texts + ax.lines]).transformed(ax.transData.inverted())
        pad = 0.04 * data_per_inch # ~0.04 inch of breathing room
        x0, x1 = content_box.x0 - pad, content_box.x1 + pad
        y0, y1 = content_box.y0 - pad, content_box.y1 + pad
        data_per_inch = (x1 - x0) / shape_fig_width_in
        legend_height_in = legend.get_window_extent(renderer).height / fig.dpi + 0.03
        axes_height_in = (y1 - y0) / data_per_inch
        fig_height_in = axes_height_in + legend_height_in
        fig.set_size_inches(shape_fig_width_in, fig_height_in)
        ax.set_position([0, legend_height_in / fig_height_in, 1, axes_height_in / fig_height_in])
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        ax.set_aspect('equal', adjustable='box')
    print(f'   Ring plot size: {shape_fig_width_in:.2f} x {fig_height_in:.2f} in')
    return fig


plt.rcParams['font.size'] = 14
# Each column of y_all is one feature's standardized polynomial fit, with one value per year of age.
y_all = np.column_stack([get_curve(y_col)['y_fitted_standardized'].values.astype(float) for y_col in y_columns])
fit_ages = get_curve(y_columns[0])['x'].values.astype(float) # age grid of the polynomial fits (the same for every feature)
y_all_z = (y_all - y_all.mean(axis=0)) / y_all.std(axis=0) # z-score each curve
max_degree = max(poly_degrees.values())
# orthonormal polynomial basis on the age grid, with signs fixed so that order 1 increases with age and
# order 2 is U-shaped (positive at the ends). (QR leaves each column's sign arbitrary.)
ages_scaled = 2 * (fit_ages - fit_ages.min()) / (fit_ages.max() - fit_ages.min()) - 1
poly_basis, _ = np.linalg.qr(np.vander(ages_scaled, max_degree + 1, increasing=True))
poly_basis = poly_basis[:, 1:] * np.sign(poly_basis[-1, 1:]) # drop the constant (removed by z-scoring); make every order positive at the oldest age
coefs = poly_basis.T @ y_all_z # (n_orders, n_features)
print(f'Max error reconstructing curves from polynomial basis = {np.max(np.abs(poly_basis @ coefs - y_all_z)):.2e} (should be ~0)')

# share of curve variance captured by linear, +quadratic, +cubic, ... terms
feature_cum_share = np.cumsum(coefs**2 / np.sum(coefs**2, axis=0), axis=0)
pooled_cum_share = np.cumsum(np.sum(coefs**2, axis=1)) / np.sum(coefs**2) # curves weighted equally (all z-scored)
print('Cumulative share of curve variance (pooled across features | per-feature median [min, feature with min]):')
for order_index in range(coefs.shape[0]):
    min_index = np.argmin(feature_cum_share[order_index])
    print(f'   up to {order_names[order_index].lower():9s}: {pooled_cum_share[order_index]:6.1%} | '
          f'{np.median(feature_cum_share[order_index]):6.1%} [{feature_cum_share[order_index, min_index]:6.1%}, '
          f'{feature_nickname_dict[y_columns[min_index]]}]')

# shape angle in the (linear, quadratic) plane. A z-scored curve has norm sqrt(n_ages), so dividing by it makes each
# coefficient the curve's Pearson correlation with that polynomial, and the radius sqrt(lin^2 + quad^2) <= 1.
coef_norm = np.sqrt(len(fit_ages))
lin_coef = coefs[0] / coef_norm
quad_coef = coefs[1] / coef_norm
shape_angle = np.degrees(np.arctan2(quad_coef, lin_coef))
df_peaks = df_peak_percentiles.set_index('y_column')
df_shape = pd.DataFrame({'feature': y_columns,
                         'name': [feature_nickname_dict[y_col] for y_col in y_columns],
                         'group': [feature_group_dict[y_col] for y_col in y_columns],
                         'scale': [feature_scale_dict[y_col] for y_col in y_columns],
                         'linear_correlation': lin_coef,
                         'quadratic_correlation': quad_coef,
                         'shape_angle_deg': shape_angle,
                         'linear_plus_quadratic_share': lin_coef**2 + quad_coef**2,
                         'peak_x': [df_peaks.loc[y_col, 'peak_x'] for y_col in y_columns]})
# peak/trough age implied by each feature's angle alone (linear + quadratic part);
# peak_x is the peak age of the full polynomial fit (differs where cubic+ terms matter)
shape_mapping_basis = poly_basis[:, :2]
_, _, describe_angle = shape_age_mapping(fit_ages, shape_mapping_basis)
df_shape['shape_peak_or_trough'] = [describe_angle(np.radians(angle)) for angle in shape_angle]
print(df_shape.sort_values('shape_angle_deg').to_string(index=False, float_format=lambda v: f'{v:.2f}'))
df_shape.to_csv(os.path.join(args.output_dir, 'trajectory_shapes.csv'), index=False)

# draw the figure
fig = plot_shape_ring(lin_coef, quad_coef,
                      [shape_short_name_dict.get(y_col, feature_nickname_dict[y_col]) for y_col in y_columns],
                      [feature_group_dict[y_col] for y_col in y_columns],
                      [feature_scale_dict[y_col] for y_col in y_columns],
                      fit_ages, shape_mapping_basis)
shape_path = os.path.join(args.output_dir, 'trajectory_shapes')
with plt.rc_context({'svg.fonttype': 'none'}): # editable text
    fig.savefig(shape_path + '.svg', format='svg') # exact figure size (no tight bounding box)
fig.savefig(shape_path + '.pdf', dpi=300, bbox_inches='tight')
plt.close(fig)
print(f'Saved Fig. S33 to {shape_path}.pdf/.svg')
print('Done!')
