#!/usr/bin/env bash
# Make a synthetic dataset and run every analysis script on it, to check that the scripts install and run.
# The figures it makes come from random data and mean nothing.
#
# Usage (from the analysis/ folder, with the requirements installed):
#     bash tests/run_smoke_test.sh [output_folder]
# The output folder defaults to smoke_test_output/. The first run downloads the Switchboard corpus (ConvoKit)
# and the US postal-code table (pgeocode), so it needs an internet connection.
set -euo pipefail

ANALYSIS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-smoke_test_output}"
DATA="$OUT/synthetic_data"
FIGS="$OUT/figures"
export MPLBACKEND=Agg # no windows

python "$ANALYSIS_DIR/tests/make_synthetic_data.py" --output-dir "$DATA"

python "$ANALYSIS_DIR/make_zipcode_maps.py" \
    --database-file "$DATA/interview_level_data_db.csv" \
    --metadata-json "$DATA/interview_metadata.json" \
    --output-dir "$FIGS"

python "$ANALYSIS_DIR/plot_corpus_age_histograms.py" \
    --database-file "$DATA/interview_level_data_db.csv" \
    --candor-surveys "$DATA/candor/all_surveys.csv" \
    --output-dir "$FIGS"

python "$ANALYSIS_DIR/plot_same_gen_next_gen_medians.py" \
    --data-file "$DATA/interview_level_data_db_min_5_samples.csv" \
    --output-dir "$FIGS"

python "$ANALYSIS_DIR/calculate_peak_percentiles.py" \
    --data-file "$DATA/interview_level_data_db_min_5_samples.csv" \
    --fit-dir "$DATA/norm_curves/wls_fit/_data/reference" \
    --hd-dir "$DATA/norm_curves/hd_quantiles/_data/reference" \
    --output-dir "$FIGS"

# the synthetic interview_level_data_db.csv has no feature columns, so use the reference-sample file here
python "$ANALYSIS_DIR/make_pnas_appendix_table.py" \
    --data-file "$DATA/interview_level_data_db_min_5_samples.csv" \
    --output-dir "$OUT/appendix"

python "$ANALYSIS_DIR/make_pnas_appendix_pages.py" \
    --fit-dir "$DATA/norm_curves/wls_fit/_data/reference" \
    --chart-dir "$DATA/norm_curves/wls_fit/quantile_charts/reference" \
    --output-dir "$OUT/appendix"

echo "Smoke test passed: all scripts ran. Outputs are in $OUT"
