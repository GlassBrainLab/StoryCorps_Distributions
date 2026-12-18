# Figure and summary scripts

These scripts make several figures, tables, and summary statistics in:

> K. Ekström, A. Olszko, D. Rizzo, R. Gramling, M. Cannizzaro, D. C. Jangraw. *Population-scale benchmarks reveal the
> statistical structure of conversational storytelling as a dyadic system.* (Submitted to PNAS, 2026.)

| Script | Makes | In the manuscript |
| --- | --- | --- |
| `make_zipcode_maps.py` | Map of the postal codes where participants were recorded | Fig. S2C |
| `plot_corpus_age_histograms.py` | Speaker-age and recording-date histograms for StoryCorps, Switchboard, and CANDOR | Fig. S2A–B, Fig. S4 |
| `plot_same_gen_next_gen_medians.py` | Medians of same-generation and next-generation pairs by age | Fig. S5 |
| `calculate_peak_percentiles.py` | Peak/trough ages (with 95% CIs) of each feature's median curve; standardized median curves; trajectory shapes | Fig. 3, Fig. S33, peak ages in the Results |
| `make_pnas_appendix_table.py` | Mean, standard deviation, median, and IQR of each feature in the reference sample, ignoring age | Table S2 |
| `make_pnas_appendix_pages.py` | LaTeX for the one-page-per-feature section of the SI | Figs. S6–S32, Tables S3–S29 |

Each script's docstring (at the top of the file) lists its inputs, outputs, an example command, and common
problems.

## Installation

The scripts were tested with Python 3.13 on macOS, using the package versions in `requirements.txt`.

```bash
cd analysis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The first run of `plot_corpus_age_histograms.py` downloads the Switchboard corpus through ConvoKit, and the first run
of `make_zipcode_maps.py` downloads the GeoNames US postal-code table through pgeocode, so both need an internet
connection the first time.

## Data availability

Under the terms of a research agreement with StoryCorps, and to protect participants' privacy, we cannot release the
StoryCorps audio, transcripts, metadata, or the per-conversation feature values these scripts read. Researchers can
request the data from StoryCorps at https://storycorps.org/discover/archive/. The CANDOR corpus must be obtained
from its authors (Reece et al., *Science Advances*, 2023).

To try the scripts without the real data, or to see exactly what format each input file needs, make a synthetic
dataset (random values in the same formats) and run every script on it:

```bash
bash tests/run_smoke_test.sh
```

## Where these scripts fit in the pipeline

1. **Data download and record selection.** Audio and metadata are downloaded from the StoryCorps Archive, participant
   ages are calculated, and records are selected (see Methods, *Record Selection*).
2. **Transcription and features.** Audio is transcribed and diarized with WhisperX, dialog acts are labeled, and
   features are calculated with TAACO (`external/TAACO`) and custom code. The result is one row per record:
   `interview_level_data_db.csv`.
3. **Reference sample.** Ages with fewer than 5 records are removed: `interview_level_data_db_min_5_samples.csv`.
4. **Norm curves.** For each feature, Harrell–Davis estimates of the 5th–95th centiles are calculated at each age,
   polynomials are fit to them by weighted least squares (degree chosen by held-out error), and bootstrap CIs are
   calculated for the median curve and the ages of its maximum and minimum. This writes the `norm_curves/` folders
   described below.
5. **Figures and summaries (this folder).**

`make_zipcode_maps.py` and `plot_corpus_age_histograms.py` need only step 1's metadata (plus the comparison corpora).
`make_pnas_appendix_table.py` needs step 2. `plot_same_gen_next_gen_medians.py` needs step 3. `calculate_peak_percentiles.py` and `make_pnas_appendix_pages.py`
need step 4.

## Input files

`feature_table.csv` (included here) describes the 27 features. Its columns:
`Feature` (column name in the data files), `Scale` (Micro/Macro/Super), `Group` (feature category: Productivity,
Diversity, Complexity, or Cohesion), `Name` (full name), `ShortName` (name on the compact figures), `Description`,
and `Source` (software used to calculate it). Every script that uses it looks for it next to the script by default.

The other inputs are not public. Their formats (all CSVs have a header row):

| File | Used by | Contents |
| --- | --- | --- |
| `interview_level_data_db.csv` | zip-code map, corpus histograms, feature summary table | One row per record: `sc_file_id`, `Group` (`Reference` for the reference sample), `oldest_age`, `youngest_age`, `sc_created_date`, and (for the summary table) one column per feature |
| `interview_metadata.json` | zip-code map | StoryCorps metadata keyed by record ID; each record has a `participants` list whose entries have a `postal_code` |
| CANDOR `all_surveys.csv` | corpus histograms | One row per speaker: `convo_id`, `age`, `date` |
| `interview_level_data_db_min_5_samples.csv` | same/next generation, peak ages | Reference sample, one row per record: `oldest_age`, `youngest_age`, and one column per feature |
| `norm_curves/wls_fit/_data/reference/` | peak ages, appendix | For each feature `<f>`, polynomial degree `<D>`, and centile `<q>`: `oldest_age_v_<f>_poly_degree<D>_q<q>_stats.csv` (coefficients: index `intercept`, `coefficient x`, `coefficient x**2`, …; values in column `0`). For the median (`q50`) also `..._xy_fitted.csv` (`x`, `y`, `y_fitted`), `..._age_at_max_ci95.csv` and `..._age_at_min_ci95.csv` (`ci_lower`, `ci_upper`) |
| `norm_curves/hd_quantiles/_data/reference/` | peak ages | `oldest_age_v_<f>_Harrell-Davis Quantile, <q>_curve.csv` for q = 25 and 75 (`x`, `y`) |
| `norm_curves/wls_fit/quantile_charts/reference/` | appendix | Centile-curve figure for each feature: `oldest_age_v_<f>.png` |

## Running the scripts

Replace the paths with the locations of your data. From IPython or Spyder's console, use
`%run script.py --data-file ...` with the same arguments (in Spyder you can also set them under
*Run > Configuration per file > Command line options*).

```bash
python make_zipcode_maps.py --database-file data/interview_level_data_db.csv \
    --metadata-json data/interview_metadata.json --output-dir figures

python plot_corpus_age_histograms.py --database-file data/interview_level_data_db.csv \
    --candor-surveys data/candor/all_surveys.csv --output-dir figures

python plot_same_gen_next_gen_medians.py --data-file data/interview_level_data_db_min_5_samples.csv \
    --output-dir figures

python calculate_peak_percentiles.py --data-file data/interview_level_data_db_min_5_samples.csv \
    --fit-dir results/norm_curves/wls_fit/_data/reference \
    --hd-dir results/norm_curves/hd_quantiles/_data/reference --output-dir figures

python make_pnas_appendix_table.py --data-file data/interview_level_data_db.csv --output-dir appendix

python make_pnas_appendix_pages.py --fit-dir results/norm_curves/wls_fit/_data/reference \
    --chart-dir results/norm_curves/wls_fit/quantile_charts/reference --output-dir appendix
```

None of the scripts uses random numbers, so their results are the same every time (`tests/make_synthetic_data.py`
uses a fixed seed). The figures for print (Fig. 3 and Fig. S33) are drawn at their final size with Arial; if Arial
isn't installed, matplotlib uses another sans-serif font and the label layout shifts slightly.

## Third-party tools and data

- **ConvoKit** (MIT license; Chang et al., SIGDIAL 2020) to load the **Switchboard** corpus (Godfrey et al., 1992).
- **CANDOR** corpus (Reece et al., *Science Advances*, 2023), under its data-use terms.
- **pgeocode** (BSD-3-Clause) with **GeoNames** postal-code data (CC BY 4.0, https://www.geonames.org).
- **Plotly** (MIT), **matplotlib**, **seaborn**, **pandas**, **NumPy** (BSD-style licenses), and **statsmodels**
  (BSD-3-Clause).
- Harrell–Davis quantile estimator: Harrell & Davis, *Biometrika* 69, 635–640 (1982).

## Contact

David Jangraw, Glass Brain Lab, University of Vermont. Please open an issue in this repository with questions.
