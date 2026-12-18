#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_zipcode_maps.py

Map where the StoryCorps conversations in the reference sample were recorded
(Fig. S2C). A dot is placed at the center of each postal (zip) code where
participants were recorded, and the dot's size and color scale linearly with
the number of participants recorded in that postal code.

Inputs
------
--database-file : CSV with one row per conversation (record). Required columns:
    sc_file_id : StoryCorps record ID (matched case-insensitively to the keys
                 of the metadata JSON)
    Group      : sample the record belongs to (e.g. "Reference")
--metadata-json : JSON of StoryCorps interview metadata, keyed by record ID.
    Each value must contain a "participants" list, and each participant a
    "postal_code" string, e.g.
    {"abc123": {"participants": [{"postal_code": "05401"}, ...]}, ...}
--group : value of the Group column to map (default: "Reference")
--output-dir : folder where the map is saved (created if needed)

Outputs
-------
<output-dir>/zipcode_map_<group>.html : interactive Plotly map. Open it in a
    web browser; the static panel in the manuscript is an export of this map.

Example
-------
    python make_zipcode_maps.py \\
        --database-file data/interview_level_data_db.csv \\
        --metadata-json data/interview_metadata.json \\
        --output-dir figures

Pipeline stage
--------------
Figure step. It runs after the StoryCorps metadata download and the record
selection that produces interview_level_data_db.csv (see the README). Nothing
downstream depends on its output.

Common problems
---------------
- The first run downloads the US postal-code table used by pgeocode (a few
  MB), so it needs an internet connection. Later runs use pgeocode's cache.
- "0 postal codes found": the IDs in sc_file_id don't match the metadata keys,
  or --group doesn't match any value of the Group column (it is case-sensitive).
- Postal codes that pgeocode can't find get no latitude/longitude and are
  silently left off the map.

Attribution
-----------
- Postal-code coordinates: pgeocode (BSD-3-Clause license,
  https://github.com/symerio/pgeocode), using GeoNames postal-code data
  (https://www.geonames.org, CC BY 4.0).
- Map: Plotly (MIT license, https://plotly.com/python/). Adapted from
  https://medium.com/@mm.fuenteslopez/using-plotly-express-to-make-zip-code-level-choropleth-maps-a8ac8212b7ed

Author
------
David Jangraw, Glass Brain Lab, University of Vermont. Please send questions
through the issues page of this repository.
Created 2024-10-30; prepared for public release 2026-12.
"""
# %% Import packages
import argparse
import json
import os

import numpy as np
import pandas as pd
import pgeocode
import plotly.graph_objects as go

# %% Parse inputs
parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument('--database-file', required=True,
                    help='CSV with one row per record (columns sc_file_id, Group)')
parser.add_argument('--metadata-json', required=True,
                    help='StoryCorps interview metadata JSON with participant postal codes')
parser.add_argument('--group', default='Reference',
                    help='value of the Group column to map (default: Reference)')
parser.add_argument('--output-dir', default='figures',
                    help='folder where the map is saved (default: figures)')
args, _ = parser.parse_known_args() # parse_known_args lets the script also run cell by cell in IPython/Spyder
os.makedirs(args.output_dir, exist_ok=True)

# %% Load the IDs of the records in the requested group
print('Loading database file...')
df_database = pd.read_csv(args.database_file, usecols=['sc_file_id', 'Group'])
file_ids_group = set(df_database.loc[df_database['Group'] == args.group, 'sc_file_id'].str.lower())
print(f'   ... {len(file_ids_group)} records in group {args.group}')

# %% Load the metadata JSON
print('Loading metadata JSON...')
with open(args.metadata_json) as f:
    metadata = json.load(f)

# %% Collect the postal code of every participant in every record in the group
print('Making list of postal codes...')
postal_codes = []
for key in metadata:
    if key.lower() in file_ids_group:
        for participant in metadata[key]['participants']:
            postal_codes.append(participant['postal_code'])
print(f'{len(postal_codes)} postal codes found in {len(file_ids_group)} possible records.')

# count participants in each postal code
postal_code_counts = pd.Series(postal_codes).value_counts()
df = pd.DataFrame({'postal_code': postal_code_counts.index,
                   'count': postal_code_counts.values})

# %% Look up coordinates and plot
print('Plotting postal code data on a map...')
nomi = pgeocode.Nominatim('us')
locations = nomi.query_postal_code(df['postal_code'].tolist())
df['Latitude'] = locations.latitude.values
df['Longitude'] = locations.longitude.values
df['codecount'] = [f'{code}: {count} participants' for code, count in zip(df['postal_code'], df['count'])]

# drop the row for participants with no postal code (it would swamp the colorbar)
df = df[df['postal_code'] != '']
# marker sizes range from 3 to 100
df['markersize'] = df['count'] / np.max(df['count']) * 97 + 3

fig = go.Figure(data=go.Scattergeo(
        lon=df['Longitude'],
        lat=df['Latitude'],
        text=df['codecount'],
        mode='markers',
        marker=dict(size=df['markersize'],
                    color=df['count'],
                    colorscale='Viridis',
                    opacity=0.5,
                    colorbar=dict(title='Participant Count'))
        ))
fig.update_layout(title='Geographic Distribution of StoryCorps Participants',
                  geo_scope='usa')

# %% Save
out_file = os.path.join(args.output_dir, f'zipcode_map_{args.group}.html')
print(f'Saving map as {out_file}...')
fig.write_html(out_file)
print('Done!')
