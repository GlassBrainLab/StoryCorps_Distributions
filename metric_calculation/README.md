# Metric calculation scripts

These scripts calculate metrics (i.e., features) from formatted transcripts. There are three parts:

## I. metrics_by_file_list.sh and generate_metrics_by_batch.py
Calculate metrics like duration, word count, turn count, turn length, speech rate, and turn taking frequency.

## II. metrics_cohesion_taaco_by_filelist.sh and generate_metrics_cohesion_taaco_by_batch.py
Calculate metrics that rely on TAACO program. Metrics are calculated with a modified version of TAACO 2.1.3 by Crossley et al. (2016, 2019).

See StoryCorps_Distributions/external

### References
Crossley, S. A., Kyle, K., & Dascalu, M. (2019). The Tool for the Automatic Analysis of Cohesion 2.0: Integrating Semantic Similarity and Text Overlap. Behavioral Research Methods 51(1), pp. 14-27. doi: https://doi.org/10.3758/s13428-018-1142-4 [article]

Crossley, S. A., Kyle, K., & McNamara, D. S. (2016). The tool for the automatic analysis of text cohesion (TAACO): Automatic assessment of local, global, and text cohesion. Behavior Research Methods 48(4), pp. 1227-1237. doi:10.3758/s13428-015-0651-7

https://github.com/LCR-ADS-Lab/TAACO

https://www.linguisticanalysistools.org/taaco.html

## III. process_daseg_results.py 
Calculate summarized counts of dialog act segmentation and labeling at the file-level

See StoryCorps_Distributions/dialog_act_segmentation

## Installation
Python 3.11.9

### 1. Create a Python environment

```bash
mamba create -n taaco python=3.11.9
mamba activate taaco
```

### 2. Install packages

```bash
mamba install \
    "pandas==2.2.2" \
    "spacy==3.7.5" \
    "unidecode==1.3.8"
```
