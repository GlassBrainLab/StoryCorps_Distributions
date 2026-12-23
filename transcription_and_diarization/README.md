# GBL Transcription and Diarization Pipeline

This README covers the Glass Brain Lab transcription and diarization pipeline and all closely
related scripts. The pipeline includes:

- **Preprocessing:** identifying and trimming duplicate audio segments (`identify_duplicates/`,
  `audio_deduplication/`) and detecting the language of each audio file (`language_detection/`)
- **Transcription and diarization:** `transcribe_diarize_with_timestamps_whisperx.py`
- **Transcript post-processing:** `transcript_processing/`

**Note:** the preprocessing and post-processing subfolders each use their own conda environments,
separate from the main transcription environment described in the Installation section below.
See each subfolder's README for its own installation instructions.

## Installation

### 1. Create a Python environment

We recommend [miniforge](https://github.com/conda-forge/miniforge) (which provides the `mamba`
command) to create an isolated environment. The commands below use `mamba`, but `conda` is
interchangeable.

**NOTE:** we have updated this process to reflect the security patching for [the eMudhra security 
incident in October 2026](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576). The versions of `Python` and `pip` below are now for patched versions 
that are closest to the original versions we ran for the research published in PNAS. All other 
module versions are the same. We highly recommend you review documentation for your particular 
systems and consult with your security experts to ensure compliance within your own institution.

Create an environment with Python 3.11.18:

```bash
mamba create -n gbl_xscription_pipeline python=3.11.18
mamba activate gbl_xscription_pipeline
```

### 2. Install packages

Install WhisperX and its dependencies:

```bash
pip install whisperx==3.4.2
```

Then pin the following packages to the versions known to work with this pipeline:

```bash
pip install \
    "pyannote.audio==3.3.2" \
    "huggingface_hub==0.33.2" \
    "transformers==4.53.1" \
    "lightning==2.5.2" \
    "pytorch-lightning==2.5.2" \
    "torchmetrics==1.7.4"
```

These pins are necessary because newer versions of these packages have breaking API changes
that are incompatible with one another. The second `pip install` will downgrade some packages
that were pulled in by the first step.

### 3. Hugging Face token

The speaker diarization step requires a Hugging Face account and access token:

1. Create a free account at [huggingface.co](https://huggingface.co)
2. Generate an access token at huggingface.co/settings/tokens
3. Accept the terms of use for
   [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1)
   on the model page — this is required even with a valid token
4. Pass your token at runtime with `--hf_token YOUR_TOKEN`

## Preprocessing

### Audio Deduplication

**A. Identifying Duplicated Audio**

The `identify_duplicates/` folder contains a three-step pipeline for detecting audio files with
repeating or duplicate segments. Steps 1 and 2 are broad searches using different signal
processing approaches; Step 3 is a fine-grained search that identifies the number of repeats
and where to trim:

1. **lfilter SNR broad search** (`check_for_doubling_segment_lfilter_by_batch.py` +
   `check_for_doubling_by_batch_segment_lfilter.sh`): computes the signal-to-noise ratio of
   cross-correlation between a template audio segment and the full audio signal.
2. **MFCC broad search** (`check_for_doubling_segment_mfcc_by_batch.py` +
   `check_for_doubling_by_batch_segment_mmfc.sh`): computes the Euclidean distance of Mel
   frequency cepstral coefficients between a template segment and the full signal.
3. **lfilter fine-grained** (same Python script as Step 1 +
   `check_for_doubling_by_batch_segment_lfilter_for_repeats.sh`): identifies the number of
   repeats in each flagged file and where to trim to remove them.

This pipeline uses a **separate conda environment** (`audio_repeats`) from the main
transcription pipeline. See `identify_duplicates/README.md` for installation.

**B. Trimming Duplicated Audio**

Once files with repeated audio have been identified (Part A), trimming is a two-step process
using the scripts in the `audio_deduplication/` folder.

First, `make_deduplication_run_table.py` builds the run table that will be used in the actual 
trimming process: it collects all audio file names from your audio directory, filters to include 
only the files identified for de-duplication, and saves a run table in CSV format for tracking 
processing status across batches.

**NOTE:** this first step also ended up including a bonus functionality of standardizing the de-
duplicated audio file names. We similarly standardized all other file names that were not a 
part of the deduplication effort, separately.

```bash
python make_deduplication_run_table.py \
    --parent_dir /path/to/audio \
    --targets_file /path/to/files_to_deduplicate.csv \
    --all_audio_file /path/to/all_audio_inventory.csv
```

Then, `audio_deduplication.py` does the actual trimming: for each targeted file it removes the
repeated portion by retaining only the last N minutes of audio (where N is the non-duplicate
duration identified in Part A), and overwrites the original file in-place. The script is designed
to run in parallel batches and uses file locking to safely share the run table across jobs.

**NOTE:** this file was actually called by a python orchestrator script that was written to work with
our Slurm service on the UVM cluster. As this orchestrator is specific to our systems, it is not 
included here.

```bash
python audio_deduplication.py \
    --targets_file /path/to/batch1_targets.csv \
    --run_table /path/to/deduplication_run_table.csv \
    --batch_id 1 \
    --group YourGroupName
```

See the docstrings at the top of each script for full argument details.

### Language Detection

The `language_detection/` folder detects the spoken language of each audio file using
[OpenAI Whisper](https://github.com/openai/whisper) (not WhisperX). Language detection can
be run before, after, or in parallel with transcription — it only requires the audio files.

- `language_detection_methods_by_batch.py`: runs Whisper on a batch of audio files and
  outputs a CSV of per-file language detection probabilities.
- `language_detection_by_batch_using_file_list.sh`: SLURM batch submitter for running the
  Python script on the VACC cluster. Update `SCRIPTS_MOUNT` and `OUTDIR` before use.

**Output:** a CSV of language probabilities per file. This output is consumed by
`reference_tables/creating_from_scratch/clean_up_audio_table.py` (Step 3: add language
detection results) when building the reference tables.

**Environment:** this step uses a `whisper` conda environment that must have the `whisper`
package installed (OpenAI Whisper, not WhisperX). The `whisper` package is separate from
the `gbl_xscription_pipeline` environment used for transcription.

## Transcription and Diarization

To run `transcribe_diarize_with_timestamps_whisperx.py` on a single file, make sure your 
environment has been activated and then run:

```
python transcribe_diarize_with_timestamps_whisperx.py \
    /path/to/audio/parent/folder \
    /path/for/output \
    --hf_token YOUR_HUGGING_FACE_TOKEN \
    --input_file audio_file.mp3
```

More examples showing the different ways to run this script, along with explanations of the run 
arguments, can be found in the docstring at the top of the file.

## Transcript Post-processing

The `transcript_processing/` folder contains three scripts that apply post-processing steps to
the formatted transcripts output from the WhisperX pipeline. Run them in the order listed:

1. **`make_transcripts_match.py`**: corrects punctuation differences between word-level (CSV)
   and utterance-level (TXT) transcripts so that both outputs agree on punctuation, words,
   timing, and speaker labels.
2. **`convert_wordlevel_speaker_to_utterance.py`**: converts word-level speaker labels (mapped
   onto word-level CSVs) to utterance-level speaker labels, using majority-speaker logic within
   each utterance's time window.
3. **`find_repeats_in_transcripts.py`**: compares text across a transcript to identify whether
   it likely repeats itself — a text-based complement to the audio-level duplicate detection in
   `identify_duplicates/`.

This pipeline uses a **separate conda environment** from the main transcription pipeline.
See `transcript_processing/README.md` for installation.
