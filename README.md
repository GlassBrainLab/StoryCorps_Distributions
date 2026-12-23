# StoryCorps_Distributions

This repository contains the Glass Brain Lab's code for building the StoryCorps reference tables,
transcribing and diarizing audio, running dialog act segmentation, and generating the figures
and summary statistics for the associated publication.

## Figure and summary scripts

The `analysis/` folder has the scripts that make the corpus comparison figures (Figs. S2, S4, S5), the standardized
median curves and trajectory shapes (Fig. 3, Fig. S33), the peak-age summaries, the feature summary table (Table S2), and the SI appendix pages.

See [analysis/README.md](analysis/README.md) for installation, input formats, and usage.

The `norm_curves/` folder has the scripts that calculate the centile polynomials and make the reference and group comparison centile figures (Figs. 2, 4, S6-S32), and the tables giving equation for the centile curves (Tables S3-S29).

See [norm_curves/README.md](norm_curves/README.md) for installation, input formats, and usage.

The `word_allotax/` folder has the scripts that create the allotaxonograph figures showing divergence in word usage between corpora (Figs. S1 and S3).

See [word_allotax/README.md](word_allotax/README.md) for installation, input formats, and usage.

## Dialog Act Segmentation

The `dialog_act_segmentation/` folder contains the GBL pipeline for assigning Dialog Act (DA) labels to word-level transcripts using the Longformer Switchboard Dialog Act model (Zelasko et al., 2021). DA labels are used to identify statements within each transcript (Appendix E.6), which are then used to derive two productivity features: Average statement length and Semantic information density, as reported in Table S2 and Fig. S12–S13.

See [dialog_act_segmentation/README.md](dialog_act_segmentation/README.md) for installation, input formats, and usage.

## Downloading Data

The `download_data/` folder has the scripts that download the StoryCorps audio and metadata from the StoryCorps Archive.

See [download_data/README.md](download_data/README.md) for installation, input formats, and usage.

## Transcription and Diarization

The `transcription_and_diarization/` folder contains the GBL pipeline for converting audio files into word-level transcripts with speaker labels, using WhisperX for transcription and Pyannote for diarization. This pipeline produced the transcripts from which all 27 communication features were extracted (Appendix E). Closely related scripts, such as the one for audio deduplication, are also shared here.

See [transcription_and_diarization/README.md](transcription_and_diarization/README.md) for installation, input formats, and usage.

## Metric Calculation

The `metric_calculation/` folder has the scripts that calculate the communication features for each record.

See [metric_calculation/README.md](metric_calculation/README.md) for installation, input formats, and usage.

## Demographics Cleaning: Sex and Race and Ethnicity

The `clean_demographics/` folder has the scripts that clean and summarize participant sex and race and ethnicity (Table S1).

TODO: Add README
## Reference Tables

The `reference_tables/` folder contains the scripts used to build and maintain the two
GBL StoryCorps reference tables: `storycorps_audio_database` (one record per audio file)
and `storycorps_participants_database` (one record per participant per interview session).
These tables serve as the primary inputs to the analysis and dialog act segmentation pipelines.

The folder is organized into two subfolders:
- `creating_from_scratch/` — a 5-stage pipeline to build the tables from raw archive data
- `maintenance/` — scripts to audit, update, and maintain the tables and archive files

See [reference_tables/README.md](reference_tables/README.md) for installation, folder structure, and usage.

## Installation

Clone this repository and its submodules using:

`git clone --recurse-submodules https://github.com/GlassBrainLab/StoryCorps_Distributions.git`

## TAACO Submodule

The code in this repository depends on the **Tool for the Automatic Analysis of Cohesion (TAACO)** 
tool developed by collaborators at the Learner Corpus Research and Applied Data Science Lab at the 
University of Oregon and the Data Science Institute at Vanderbilt University. 
See https://www.linguisticanalysistools.org for more details.

The TAACO repository can be found at: https://github.com/LCR-ADS-Lab/TAACO/tree/main

TAACO is available for use under the Creative Commons Attribution-NonCommercial-Sharealike license (4.0).
For more information on this license, see: https://creativecommons.org/licenses/by-nc-sa/4.0

### To Install

If you cloned the StoryCorps_Distributions repo without submodules, you can easily add them using: 

`git submodule update --init --recursive`
