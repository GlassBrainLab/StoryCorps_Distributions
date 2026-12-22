## Allotaxonographs of word counts

### Input
The primary input is the individual transcripts.

## Method overview
1. Process every transcript to count occurrence of n-grams per record
2. Consolidate word count data per group for comparison
3. Create allotaxonograph figures

## 1. Process every transcript to count occurrence of n-grams per record
Run save_word_freqs_by_folder.py to process StoryCorps transcripts and other transcripts of the same format (e.g., CANDOR and Switchboard).
Run save_word_freqs_by_folder.py to process Project Gutenberg text files.

## 2. Consolidate word count data per group for comparison
Run split_word_freqs_corpus_comparisons.py to consolidate per record word counts to the group level

## 3. 
Run main_allotax.m to create allotaxonographs. Alternatively, use allotax_runner.m wrapper to run main_allotax.m for multiple comparisons.

## Installation

### Python

#### 1. Create a Python environment

```bash
mamba create -n your_environment_name python=3.10.20
mamba activate your_environment_name
```

#### 2. Install packages

```bash
mamba install \
	"pandas==2.3.3" \
	"unidecode==1.4.0"
```

### MATLAB
See allotaxonometry MATLAB package documentation: https://gitlab.com/compstorylab/allotaxonometer
Once installed, update allotaxonometry/scripts-figures to include the modified scripts: figallotaxonometer9000_basic_mods.m, loadcolors.m, and print_universal.m