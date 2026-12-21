#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_synthetic_data.py

Make a small synthetic dataset in the same formats as the (non-public)
StoryCorps inputs, so the analysis scripts can be installed and run without
the real data. The values are random and mean nothing: use them only to
check that the scripts run and to see the format each input file must have.

Outputs (in --output-dir)
-------
interview_level_data_db.csv                  one row per record, all groups
interview_level_data_db_min_5_samples.csv    reference sample with feature values
interview_metadata.json                      participants' postal codes
candor/all_surveys.csv                       stand-in for the CANDOR survey file
norm_curves/wls_fit/_data/reference/         polynomial fits, centile equations, peak/trough CIs
norm_curves/hd_quantiles/_data/reference/    Harrell-Davis centile curves (here: plain per-age percentiles)
norm_curves/wls_fit/quantile_charts/reference/   centile-curve figures (placeholders)
storycorps_audio_database.csv                one row per conversation: duration, participation records, transcript path
storycorps_participants_database.csv         participation record -> participant
storycorps_archive/transcripts/              word-level transcripts (one word per row); paths are relative to --output-dir

Example
-------
    python tests/make_synthetic_data.py --output-dir synthetic_data

Author
------
David Jangraw, Glass Brain Lab, University of Vermont.
Prepared for public release 2026-12.
"""
import argparse
import json
import os

import matplotlib
matplotlib.use('Agg')
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
parser = argparse.ArgumentParser(description='Make a synthetic dataset in the formats the analysis scripts expect.')
parser.add_argument('--output-dir', default='synthetic_data', help='folder to write the synthetic data to')
parser.add_argument('--feature-table', default=os.path.join(SCRIPT_DIR, '..', 'feature_table.csv'))
parser.add_argument('--record-count', type=int, default=10000)
parser.add_argument('--seed', type=int, default=2026, help='random seed (the output is the same for the same seed)')
args = parser.parse_args()

rng = np.random.default_rng(args.seed)
out = args.output_dir
fit_dir = os.path.join(out, 'norm_curves', 'wls_fit', '_data', 'reference')
hd_dir = os.path.join(out, 'norm_curves', 'hd_quantiles', '_data', 'reference')
chart_dir = os.path.join(out, 'norm_curves', 'wls_fit', 'quantile_charts', 'reference')
for folder in [fit_dir, hd_dir, chart_dir, os.path.join(out, 'candor')]:
    os.makedirs(folder, exist_ok=True)
features = pd.read_csv(args.feature_table)['Feature'].tolist()

# ---- records: ages, groups, dates ----
n = args.record_count
ages = np.arange(18, 101)
age_weights = np.exp(-((ages - 50) / 30.0)**2)
oldest_age = rng.choice(ages, size=n, p=age_weights / age_weights.sum())
# mix of same-generation and next-generation pairs, plus some in between
age_gap = np.where(rng.random(n) < 0.5, rng.integers(0, 11, n), rng.integers(11, 45, n))
youngest_age = np.maximum(oldest_age - age_gap, 18)
youngest_age[rng.random(n) < 0.03] = 16 # a few records with a minor, which the scripts should leave out
group = rng.choice(['Reference', 'MemoryLoss', 'OneSmallStep'], size=n, p=[0.9, 0.05, 0.05])
dates = pd.Timestamp('2004-01-01', tz='UTC') + pd.to_timedelta(rng.integers(0, 365 * 21, n), unit='D')
file_ids = [f'SYN{i:06d}' for i in range(n)]
df_db = pd.DataFrame({'sc_file_id': file_ids, 'Group': group, 'sc_created_date': dates.astype(str),
                      'oldest_age': oldest_age, 'youngest_age': youngest_age})
df_db.to_csv(os.path.join(out, 'interview_level_data_db.csv'), index=False)

# ---- metadata JSON with participants' postal codes ----
postal_codes = ['05401', '10001', '60601', '30303', '94103', '98101', '73301', '33101', '80202', '']
metadata = {file_id.lower() if i % 2 else file_id: {'participants': [{'postal_code': str(rng.choice(postal_codes))} for _ in range(2)]}
            for i, file_id in enumerate(file_ids)}
with open(os.path.join(out, 'interview_metadata.json'), 'w') as f:
    json.dump(metadata, f)

# ---- CANDOR-style survey file: one row per speaker, two per conversation ----
convo_count = 300
candor_ages = rng.integers(19, 67, size=(convo_count, 2))
candor_dates = pd.Timestamp('2020-01-01') + pd.to_timedelta(rng.integers(0, 330, convo_count), unit='D')
pd.DataFrame({'convo_id': np.repeat([f'convo{i}' for i in range(convo_count)], 2),
              'age': candor_ages.ravel(),
              'date': np.repeat(candor_dates.strftime('%Y-%m-%d'), 2)}).to_csv(os.path.join(out, 'candor', 'all_surveys.csv'), index=False)

# ---- reference sample with feature values: each feature follows a random polynomial of age plus noise ----
df_ref = df_db[(df_db['Group'] == 'Reference') & (df_db['youngest_age'] >= 18)].copy()
# keep ages with >= 5 records (as in the real reference sample)
age_counts = df_ref['oldest_age'].value_counts()
df_ref = df_ref[df_ref['oldest_age'].isin(age_counts[age_counts >= 5].index)]
x_ref = df_ref['oldest_age'].values.astype(float)
x_grid = np.arange(x_ref.min(), x_ref.max() + 1)
centiles = [5, 10, 25, 50, 75, 90, 95]
for feature_index, feature in enumerate(features):
    degree = [3, 4, 5][feature_index % 3]
    # random smooth trajectory: a mix of linear and quadratic shapes plus a little higher-order wiggle
    u = (x_ref - 60) / 40
    trend = rng.normal() * u + rng.normal() * (u**2 - 0.3) + 0.3 * rng.normal() * u**3
    df_ref[feature] = 10 + 2 * trend + rng.normal(scale=1.0, size=len(u))

    # Harrell-Davis-style centile curves (here, plain per-age percentiles)
    per_age = df_ref.groupby('oldest_age')[feature]
    for centile in [25, 50, 75]:
        curve = per_age.quantile(centile / 100).reset_index()
        curve.columns = ['x', 'y']
        curve.to_csv(os.path.join(hd_dir, f'oldest_age_v_{feature}_Harrell-Davis Quantile, {centile}_curve.csv'), index=False)

    # polynomial fits to each centile, saved as the coefficient table and (for the median) the fitted values
    for centile in centiles:
        y_centile = per_age.quantile(centile / 100)
        coefficients = np.polyfit(y_centile.index.values.astype(float), y_centile.values, degree)
        stats = {'intercept': coefficients[-1], 'coefficient x': coefficients[-2]}
        stats.update({f'coefficient x**{power}': coefficients[-1 - power] for power in range(2, degree + 1)})
        stem = os.path.join(fit_dir, f'oldest_age_v_{feature}_poly_degree{degree}_q{centile}')
        pd.DataFrame({'0': stats}).to_csv(stem + '_stats.csv')
        if centile == 50:
            y_fitted = np.polyval(coefficients, x_ref)
            pd.DataFrame({'x': x_ref, 'y': df_ref[feature].values, 'y_fitted': y_fitted}).to_csv(stem + '_xy_fitted.csv', index=False)
            curve = np.polyval(coefficients, x_grid)
            for kind, index in [('max', np.argmax(curve)), ('min', np.argmin(curve))]:
                pd.DataFrame({'ci_lower': [x_grid[index] - 2], 'ci_upper': [x_grid[index] + 2]}).to_csv(stem + f'_age_at_{kind}_ci95.csv', index=False)

    # placeholder centile-curve figure
    fig, ax = plt.subplots(figsize=(4, 3), dpi=50)
    ax.plot(x_grid, np.polyval(np.polyfit(x_ref, df_ref[feature].values, degree), x_grid))
    ax.set_title(feature)
    fig.savefig(os.path.join(chart_dir, f'oldest_age_v_{feature}.png'))
    plt.close(fig)

df_ref.to_csv(os.path.join(out, 'interview_level_data_db_min_5_samples.csv'), index=False)

# ---- audio and participant databases and word-level transcripts (for count_database_magnitude.py) ----
# a separate random stream, so the files above stay the same as before these were added
rng_db = np.random.default_rng(args.seed + 1)
extra_ids = [f'SYN{i:06d}' for i in range(n, n + 200)] # conversations that aren't in the file list
audio_ids = [i for i in file_ids if rng_db.random() > 0.01] + extra_ids # a few file-list records missing from the audio db
transcript_dir = os.path.join(out, 'storycorps_archive', 'transcripts')
os.makedirs(transcript_dir, exist_ok=True)
person_ids = [f'{rng_db.integers(16**8):08x}-0000-4000-8000-{k:012x}' for k in range(int(0.8 * len(audio_ids)))]
date_of = dict(zip(df_db['sc_file_id'], df_db['sc_created_date']))
audio_rows, participant_rows = [], []
for file_id in audio_ids:
    records = [f'{rng_db.integers(16**8):08x}-1111-4000-8000-{len(participant_rows) + k:012x}' for k in range(2)]
    for record in records:
        participant_rows.append({'gbl_participation_record_uuid': record.upper() if rng_db.random() < 0.5 else record,
                                 'participant_uuid': person_ids[rng_db.integers(len(person_ids))]})
    transcript = ''
    if rng_db.random() < 0.97: # a few conversations without a transcript
        transcript = f'storycorps_archive/transcripts/{file_id}.csv'
        words = rng_db.choice(['we', 'went', 'to', 'the', 'lake', 'and', '', ' '], size=rng_db.integers(20, 200))
        pd.DataFrame({'start': np.arange(len(words)) * 0.4, 'text': words}).to_csv(os.path.join(out, transcript), index=False)
    audio_rows.append({'sc_file_id': file_id,
                       'gbl_audio_duration_s': rng_db.uniform(1500, 2700) if rng_db.random() < 0.99 else np.nan,
                       'gbl_participation_record_uuids': str(records),
                       'gbl_wordlevel_transcript_path': transcript,
                       'gbl_control': rng_db.random() < 0.05, 'gbl_was_deduplicated': rng_db.random() < 0.05,
                       'primary_language': rng_db.choice(['English', 'Spanish']),
                       'sc_created_date': date_of.get(file_id, '2010-01-01')})
participant_rows = participant_rows[:-10] # a few participation records missing from the participant db
pd.DataFrame(audio_rows).to_csv(os.path.join(out, 'storycorps_audio_database.csv'), index=False)
pd.DataFrame(participant_rows).to_csv(os.path.join(out, 'storycorps_participants_database.csv'), index=False)

print(f'Synthetic data for {len(df_ref)} reference records and {len(features)} features written to {out}')
