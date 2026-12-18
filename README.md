# StoryCorps_Distributions

TODO: fill out in prep for code publication

## Figure and summary scripts

The `analysis/` folder has the scripts that make the corpus comparison figures (Figs. S2, S4, S5), the standardized
median curves and trajectory shapes (Fig. 3, Fig. S33), the peak-age summaries, the feature summary table (Table S2), and the SI appendix pages.
See [analysis/README.md](analysis/README.md) for installation, input formats, and usage.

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
