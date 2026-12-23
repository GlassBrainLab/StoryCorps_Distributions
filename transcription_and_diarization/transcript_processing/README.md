## Transcript post-processing

These scripts apply post-processing steps to the formatted transcripts. They should be run in order.

## 1. make_transcripts_match.py
Correct differences in punctuation so that word-level and utterance-level transcripts output from WhisperX pipeline match across punctuation, words, time, and speaker labels.

## 2. convert_wordlevel_speaker_to_utterance.py
Adjust word-level speaker labels so that they are applied at the utterance-level. 

## 3. find_repeats_in_transcripts.py
Compare the text across a transcript to identify whether it likely repeats itself.

## Installation

### 1. Create a Python environment

**NOTE:** Python 3.9 reached end-of-life in October 2025 and is not covered by the
[eMudhra security patch](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576)
released in October 2026. The environment below reflects the versions used for the original
research. We recommend consulting with your security experts before using an EOL Python version
and upgrading to a supported Python version if possible.

```bash
conda create -n your_environment_name python=3.9.12
conda activate your_environment_name
```

### 2. Install packages

```bash
conda install \
	"scipy==1.10.1" \
	"pandas==1.4.4" \
	"matplotlib==3.7.1" 
```