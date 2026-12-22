# -*- coding: utf-8 -*-
"""
Compare the text across a transcript to identify whether it likely repeats itself.

We previously identified and trimmed likely audio repeats. However, we did not 
account for some audio files having no data / flatlines / long periods of silence,
which may have eluded detection given the calculations that were used.

This script uses only the transcript data. It starts by examining only the text
(without time or speaker information), starting with the last chunk of transcription
compared to the entire previous transcription, to try to identify whether the 
transcript is likely a repeat. If a repeat is identified, then a time-based
text comparison is used to identify where the transcript repeats.

Saves out list of files that likely have repeating sections and optionally 
trims the transcript to remove likely repeats.
        
UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import

import sys
import os
import glob
import numpy as np
import pandas as pd
from matplotlib import pyplot as plt
import matplotlib.patches as patches

import string
from scipy.signal import find_peaks

#%% User-defined

if sys.platform.startswith('win'):
    input_path = '[your_path_here]'
    output_path = '[your_path_here]'
elif sys.platform == 'linux':
    input_path = '[your_path_here]'
    output_path = '[your_path_here]'
    
pattern_word_count = 30 # span over which to check for matching words
pattern_match_threshold = 0.8 # proportion of words that must match

suffixes_old_new = ('_original','') # None, or tuple with suffix for old version and new, trimmed version of transcript


#%% Load all files to process

transcript_files = glob.glob(os.path.join(input_path,'**/*_wordlevel_transcript.csv'),recursive=True)
print(f'Found {len(transcript_files)} transcript files')

#%% Functions

def plot_text_data(x, 
                   y,
                   text,
                   line_word_count=10,
                   color=None,
                   fontsize=12,
                   ax=None):
    '''
    Draw a sequence of words in a text box on a Matplotlib axis.

    Parameters
    ----------
    x, y : float
        Text-box position in axis-relative coordinates (0 to 1).
    text : sequence of str
        Words to display in their given order.
    line_word_count : int, default 10
        Approximate number of words per displayed line.
    color : str or None, default None
        Text-box background color.
    fontsize : float, default 12
        Font size in points.
    ax : matplotlib.axes.Axes or None, default None
        Target axis; a new figure and axis are created if omitted.

    Returns
    -------
    None.

    '''
    if ax is None:
        fig,ax=plt.subplots(1,1)

    ax.set_axis_off()
    text_box = [word if index not in range(line_word_count,len(text),line_word_count) else word+'\n' for index,word in enumerate(text) ]
    ax.text(x, y, ' '.join(text_box), transform=ax.transAxes, fontsize=fontsize, 
               verticalalignment='top', bbox=dict(boxstyle='round', facecolor=color, alpha=0.5))    

        
def plot_prop_data(x, 
                   y,
                   xlims=None,
                   ylims=None,
                   x_index=None,
                   y_threshold=None,
                   x_label=None,
                   y_label=None,
                   color=None,
                   label=None,
                   ax=None):
    '''
    Plot word-window match proportions and optional peak annotations.
    
    Parameters
    ----------
    x, y : array-like
        Window positions and their corresponding match proportions.
    xlims, ylims : tuple of float or None, default None
        Axis limits; inferred from the data when omitted.
    x_index : sequence of int or None, default None
        Indices of values to highlight with red markers.
    y_threshold : float or None, default None
        Draw a horizontal dashed threshold line when provided.
    x_label, y_label : str or None, default None
        Optional axis labels.
    color : str or None, default None
        Line color.
    label : str or None, default None
        Matplotlib line label.
    ax : matplotlib.axes.Axes or None, default None
        Target axis; a new one is created if omitted.

    Returns
    -------
    None.

    '''
    
    if xlims is None:
        x_min = min(x)
        x_max = max(x)
    else:
        x_min = xlims[0]
        x_max = xlims[1]
    
    if ylims is None:
        y_min = min(y)
        y_max = max(y)
    else:
        y_min = ylims[0]
        y_max = ylims[1]
    
    if ax is None:
        fig,ax=plt.subplots(1,1)
    ax.plot(x,y,marker='.', color=color, label=label)
    if y_threshold is not None:
        ax.hlines(y_threshold,x_min,x_max,colors='gray',linestyle='dashed')
    if x_index is not None:
        ax.plot(x[x_index], y[x_index], 'ro')
    ax.set_xlim(x_min,x_max)
    ax.set_ylim(y_min,y_max)
    if x_label is not None:
        ax.set_xlabel(x_label)
    if y_label is not None:
        ax.set_ylabel(y_label)    
    
def plot_prop_dataset(x,
                   data_fwd=None,
                   text_fwd=None,
                   peak_index_fwd=None,
                   data_rev=None,
                   text_rev=None,
                   peak_index_rev=None,
                   prop_threshold=None,
                   fig_width=None, 
                   do_flip_reverse=False):
    '''
    Create stacked diagnostics for forward and reverse text matches.

    Parameters
    ----------
    x : array-like
        Window positions shared by the proportion series.
    data_fwd, data_rev : array-like or None, default None
        Forward and reverse match proportions.
    text_fwd, text_rev : sequence of str or None, default None
        Word sequences displayed alongside each match series.
    peak_index_fwd, peak_index_rev : sequence of int or None, default None
        Peak indices to mark and annotate; required when the corresponding
        proportion series is supplied.
    prop_threshold : float or None, default None
        Horizontal match threshold displayed on the plots.
    fig_width : float or None, default None
        Figure width in inches (defaults to 12).
    do_flip_reverse : bool, default False
        Invert the horizontal axis of the reverse-match plot.

    Returns
    -------
    fig : matplotlib.figure.Figure
        Created diagnostic figure.
    ax : numpy.ndarray of matplotlib.axes.Axes
        Axes for the included text and proportion panels.

    '''

    if fig_width is None:
        fig_width = 12
        
    subplot_heights = [] 
    for variable,height in zip([data_fwd,text_fwd,data_rev,text_rev],
                               [1,4,1,4]):
        if variable is not None:
            subplot_heights.append(height)
    subplot_count = len(subplot_heights)
    
    fig,ax = plt.subplots(subplot_count,1,
                          figsize=(fig_width,16),
                          gridspec_kw={'height_ratios':subplot_heights})
    
    axes_index = 0
    if text_fwd is not None:
        plot_text_data(0.05, 
                        0.85,
                        text_fwd,
                        line_word_count=fig_width,
                        color='green',
                        fontsize=12,
                        ax=ax[axes_index])
        axes_index += 1 
    
    if data_fwd is not None:
        
        plot_prop_data(x, 
                           data_fwd,
                           xlims=(min(x),max(x)),
                           ylims=(0,1),
                           x_index=peak_index_fwd,
                           y_threshold=prop_threshold,
                           x_label='Words from Start',
                           y_label='Propotion of Words Matched',
                           color='green',
                           label=None,
                           ax=ax[axes_index])
        
        # Annotate
        for peak_index in peak_index_fwd:
            ax[axes_index].annotate(str(peak_index),(peak_index,data_fwd[peak_index]),xytext=(peak_index+1,0.95),color='red')
            
        # Create a patch of data to keep
        rect = patches.Rectangle((0, 0), min(peak_index_fwd), 1, linewidth=None, edgecolor=None, facecolor='green', alpha=0.2)
        ax[axes_index].add_patch(rect)

        axes_index += 1 
        
    if text_rev is not None:
        plot_text_data(0.55, 
                        0.85,
                        text_rev,
                        line_word_count=fig_width,
                        color='blue',
                        fontsize=12,
                        ax=ax[axes_index])
        
        axes_index += 1 
    
    if data_rev is not None:
        
        plot_prop_data(x, 
                           data_rev,
                           xlims=(min(x),max(x)),
                           ylims=(0,1),
                           x_index=peak_index_rev,
                           y_threshold=prop_threshold,
                           x_label='Words from End',
                           y_label='Propotion of Words Matched',
                           color='blue',
                           label=None,
                           ax=ax[axes_index])
        
        # Annotate
        for peak_index in peak_index_rev:
            ax[axes_index].annotate(str(peak_index),(peak_index,data_rev[peak_index]),xytext=(peak_index-1,0.95),color='red')
                    
        # Create a patch of data to keep
        rect = patches.Rectangle((max(peak_index_rev), 0), len(data_rev), 1, linewidth=None, edgecolor=None, facecolor='green', alpha=0.2)
        ax[axes_index].add_patch(rect)
        
        if do_flip_reverse:
            ax[axes_index].invert_xaxis()
            
        axes_index += 1                 
    
    plt.tight_layout()
    
    return fig, ax

def find_match_peaks(transcript_text,text_pattern,pattern_match_threshold):
    '''
    Locate transcript windows whose word-overlap score exceeds a threshold.

    For each candidate window, count pattern words present anywhere in that
    window and divide by the pattern length. Add zero-valued endpoints, then
    use ``scipy.signal.find_peaks`` to select sufficiently tall, separated peaks.

    Parameters
    ----------
    transcript_text : sequence of str
        Normalized transcript words in search order.
    text_pattern : sequence of str
        Normalized reference words; must be nonempty.
    pattern_match_threshold : float
        Minimum peak height, usually between 0 and 1.

    Returns
    -------
    peak_index : numpy.ndarray of int
        Indices of detected peaks in the zero-padded score array.
    peak_amp : dict
        Peak properties returned by ``find_peaks`` (including ``peak_heights``).
    proportion_matched_array : numpy.ndarray of float
        Match proportions for scanned windows, padded with zeros at both ends.

    Notes
    -----
    The final possible full-length window is excluded by the current loop
    bounds. Scores test membership, not exact word alignment or word order.
    
    '''

    # calculate proportion of words that match words in pattern across entire transcript
    pattern_word_count = len(text_pattern)
    
    proportion_matched_list = []
    for first_word_index in np.arange(0,len(transcript_text)-pattern_word_count,1):
        
        last_word_index = first_word_index + pattern_word_count
        if last_word_index >= len(transcript_text):
            continue
        transcript_text_query = transcript_text[first_word_index:last_word_index]

        matched_word_count = 0
        for pattern_word in text_pattern:
            if pattern_word in transcript_text_query:
                matched_word_count += 1 
        proportion_matched_list.append(matched_word_count/pattern_word_count)
    
    # process proportions to identify peaks / where they occur
    # data starts and ends at zero to ensure any peaks near end of transcript are captured
    # at least 1 peak is always expected, since it should match the exact text pattern
    proportion_matched_array = np.array([0] + proportion_matched_list + [0])  # append 0s to ensure that exact match to pattern is always counted
    peak_index, peak_amp = find_peaks(proportion_matched_array, height = pattern_match_threshold, distance = pattern_word_count)
    
    return peak_index, peak_amp, proportion_matched_array 

#%% Process each file
potential_repeat_list = []
confirmed_repeat_list = []

for transcript_file in transcript_files:
    
    try:
        transcript_df = pd.read_csv(transcript_file)
    except Exception as e:
        print(f'Could not load {os.path.basename(transcript_file)}')
        print(str(e))
        continue
        
    # extract text only (one word per row)
    transcript_text_original = transcript_df['text'].str.lower().to_list()
    
    # remove punctuation from text 
    transcript_text = [''.join(char for char in str(text) if char not in string.punctuation) for text in transcript_text_original]
    
    # extract search pattern from start of transcript
    text_pattern = transcript_text[:pattern_word_count]
    
    # calculate proportion of words that match words in pattern across entire transcript
    # calculate forward and calculate reverse to find feasible repeats
    
    # forward text 
    peak_fwd_index, peak_fwd_amp, proportion_matched_fwd_array = find_match_peaks(transcript_text,text_pattern,pattern_match_threshold)

    # reverse text: repeat the search from the end to cross-check repeat boundaries
    transcript_text_reverse = transcript_text[::-1]
    text_pattern_reverse = transcript_text_reverse[:pattern_word_count]
    
    peak_rev_index, peak_rev_amp, proportion_matched_rev_array = find_match_peaks(transcript_text_reverse,text_pattern_reverse,pattern_match_threshold)


    if len(peak_fwd_index)>1 and len(peak_rev_index)>1: # we expect at least 2 peaks if there are repeats

        # plot proportion data
        fig_width = int(len(proportion_matched_rev_array)/(pattern_word_count*10))
        if fig_width<10:
            fig_width = 10
        elif fig_width>20:
            fig_width = 20
        fwd_text_box = [word if index not in range(fig_width,pattern_word_count,fig_width) else word+'\n' for index,word in enumerate(['[FWD] '] + text_pattern) ]
        rev_text_box = [word if index not in range(fig_width,pattern_word_count,fig_width) else word+'\n' for index,word in enumerate(['[REV] '] + text_pattern_reverse[::-1]) ]
        x_min = 0
        x_max = len(proportion_matched_rev_array) 
        x = np.arange(x_min,x_max,1)
        
        fig, ax = plot_prop_dataset(x,
                           data_fwd=proportion_matched_fwd_array,
                           text_fwd=text_pattern,#fwd_text_box,
                           peak_index_fwd=peak_fwd_index[1:],
                           data_rev=proportion_matched_rev_array,
                           text_rev=text_pattern_reverse[::-1],#rev_text_box,
                           peak_index_rev=peak_rev_index[1:],
                           prop_threshold=pattern_match_threshold,
                           fig_width=fig_width,
                           do_flip_reverse=True)
        
        fig.savefig(os.path.join(output_path,os.path.basename(transcript_file).replace('.csv','_original.png')))
        potential_repeat_list.append(transcript_file)
        
        # estimate boundary of repeat
        # # "peak_index" is the number of words from the end of the transcript to trim
        trim_index_fwd = np.min(peak_fwd_index[1:])-1 # trim off anything at and after this index (the start of the first repeat)
        trim_index_rev_from_end = np.max(peak_rev_index)+1 # trim off anything "before" this index (when reversed)
        trim_index_rev_from_start = len(proportion_matched_rev_array)-trim_index_rev_from_end # trim off anything after this index (the end of the first transcript)
        
        # reject boundaries that are not likely to be a true repeat
        if trim_index_rev_from_start > trim_index_fwd:
            # likely not a true repeat
            continue
        elif trim_index_fwd < 0.5*len(proportion_matched_fwd_array)-pattern_word_count:# add some tolerance of same length as pattern word count
            # likely not a true repeat
            continue
        elif trim_index_rev_from_end > (len(proportion_matched_fwd_array)-pattern_word_count):
            # likely not a true repeat
            continue       
        
        # add data to figure: add trim boundaries to figure
        trim_index_fwd_text = transcript_text[trim_index_fwd:trim_index_fwd+pattern_word_count]
        trim_index_rev_text = transcript_text_reverse[trim_index_rev_from_end:trim_index_rev_from_end+pattern_word_count]
        
        plot_text_data(0.55, 
                           0.85,
                           trim_index_fwd_text,
                           line_word_count=fig_width,
                           color='red',
                           fontsize=12,
                           ax=ax[0])
        plot_text_data(0.05, 
                           0.85,
                           trim_index_rev_text[::-1],
                           line_word_count=fig_width,
                           color='red',
                           fontsize=12,
                           ax=ax[2])        
        
        # save this figure out as confirmed repeat
        fig.savefig(os.path.join(output_path,os.path.basename(transcript_file).replace('.csv','_original_confirmed.png')))
        confirmed_repeat_list.append(transcript_file)
        
        trim_index_from_start = max([trim_index_fwd,trim_index_rev_from_start])
        trim_index_from_end = len(proportion_matched_rev_array)-trim_index_from_start
        trimmed_transcript_df = transcript_df.iloc[:trim_index_from_start].copy()
        # confirm trimming
        text_pattern_trimmed = trimmed_transcript_df['text'].iloc[:pattern_word_count].to_list()
        text_pattern_reverse_trimmed = trimmed_transcript_df['text'].iloc[-1*pattern_word_count:].to_list()
        print(f'**{transcript_file}**')
        print('[original]')
        print(text_pattern)
        print('[trimmed]')
        print(text_pattern_trimmed)
        if suffixes_old_new is not None:
            suffix_for_old = suffixes_old_new[0] # handle old version
            suffix_for_new = suffixes_old_new[1] # handle new version
            # save new version
            trimmed_transcript_df.to_csv(os.path.join(output_path,os.path.basename(transcript_file).replace('.csv',f'{suffix_for_new}.csv')))
        
        
        # plot proportion data for trimmed transcript
        proportion_matched_rev_array_trimmed = proportion_matched_rev_array[trim_index_from_end:]
        proportion_matched_fwd_array_trimmed = proportion_matched_fwd_array[:trim_index_from_start]

    
        fig_width = int(len(proportion_matched_rev_array_trimmed)/(pattern_word_count*10))
        if fig_width<10:
            fig_width = 10
        elif fig_width>20:
            fig_width = 20
        fwd_text_box = [word if index not in range(fig_width,pattern_word_count,fig_width) else word+'\n' for index,word in enumerate(['[FWD] '] + text_pattern_trimmed) ]
        rev_text_box = [word if index not in range(fig_width,pattern_word_count,fig_width) else word+'\n' for index,word in enumerate(['[REV] '] + text_pattern_reverse_trimmed) ]
        x_min = 0
        x_max = len(proportion_matched_rev_array_trimmed) 
        x = np.arange(x_min,x_max,1)
        
        fig, ax = plot_prop_dataset(x,
                           data_fwd=proportion_matched_fwd_array_trimmed,
                           text_fwd=text_pattern_trimmed,#fwd_text_box,
                           peak_index_fwd=[value for value in peak_fwd_index if value < trim_index_from_start],
                           data_rev=proportion_matched_rev_array_trimmed,
                           text_rev=text_pattern_reverse_trimmed,#rev_text_box,
                           peak_index_rev=[value-trim_index_from_start for value in peak_rev_index if value >= trim_index_from_end],
                           prop_threshold=pattern_match_threshold,
                           fig_width=fig_width,
                           do_flip_reverse=True)
        
        fig.savefig(os.path.join(output_path,os.path.basename(transcript_file).replace('.csv','_trimmed.png')))       
        
        plt.close('all')
    
        print(f'Saved figures for {os.path.basename(transcript_file)}')
 

print(f'End of script. Checked {len(transcript_files)} transcripts for repeats.')

potential_df = pd.DataFrame(zip([os.path.dirname(file) for file in potential_repeat_list],
                                [os.path.basename(file) for file in potential_repeat_list]),
                                columns=['Folder','File'])
potential_df.to_csv(os.path.join(output_path,'potential_repeat_list.csv'))
confirmed_df = pd.DataFrame(zip([os.path.dirname(file) for file in confirmed_repeat_list],
                                [os.path.basename(file) for file in confirmed_repeat_list]),
                                columns=['Folder','File'])  
confirmed_df.to_csv(os.path.join(output_path,'confirmed_repeat_list.csv'))    
print(f'Saved lists of repeats to {output_path}')
print('DONE')    