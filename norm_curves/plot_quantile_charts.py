# -*- coding: utf-8 -*-
"""
Plot quantile regression centile curve "growth" charts

This script is for plotting and does not calculate any new data.

Workflow:
 1. Set user-defined variables to define data inputs and plot settings
 2. Load pre-computed regression and/or curve data.
 3. Made age-based centile charts with different formatting options

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Importers

import sys
import os
import glob 
import numpy as np
import pandas as pd
import matplotlib
from matplotlib import pyplot as plt
from matplotlib.ticker import AutoMinorLocator, MultipleLocator
import seaborn as sns
from mycolorpy import colorlist as mcp

#%% User-defined 

plot_fit_type = '50th' # 'mean' across quantiles, 'mean-weighted' across quantiles, 'best' across quantiles, 'unique' to each quantile, or '50th' for best fit at median

if sys.platform == 'win32':
    brainlab_path = r'your_path_here'
elif sys.platform == 'linux':
    brainlab_path = 'your_path_here'
  
# input file with metric data
input_data_file = os.path.join(brainlab_path, 
                               'StoryCorps/experiments/PNAS2026', 
                               'interview_level_data_db_min_5_samples.csv')

# input HD quantiles "curve" data
curve_data_path = os.path.join(brainlab_path, 
                               'StoryCorps/experiments/PNAS2026', 
                                'norm_curves/hd_quantiles/_data')

# input regression "line" data
line_data_path = os.path.join(brainlab_path, 
                               'StoryCorps/experiments/PNAS2026', 
                                'norm_curves/wls_fit/_data')
                                # f'norm_curves/wls_fit/_data/reference_{plot_fit_type}_degree')                                
                                
    
output_path = os.path.join(brainlab_path, 
                          'StoryCorps/experiments/PNAS2026',
                           'norm_curves/wls_fit/quantile_charts')
                            # f'norm_curves/wls_fit/quantile_charts/reference_{plot_fit_type}_degree')

# DEFAULTS
curve_type = 'Harrell-Davis Quantile, 50' # 'Harrell-Davis Median' , 'median', or 'mean': the calculation used to created the age norm curve
curve_bounds_type = 'IQR' # None, IQR , or CI
smoothing='lowess' # lowess or none
q=50
ci=95
use_regression_equation = True
plot_order = ["line","curve"]
plot_as_grid = False
plot_title = False 
x_ticks_rot = None 

use_legend=False
use_annotations=True
annotate_line=True
annotate_line_size=20
annotate_line_color='k'
annotate_line_prop_x=0.10
annotate_ci=False
annotate_curve=False
annotate_curve_bounds=False
annotate_line_short_qs = None # None or list
y_columns_annotate_line_short = None
grid_dict = {'major':{'alpha':0.7, 
                  'linestyle':'-', 
                  'color':'k'}, 
         'minor':{'alpha':0.2, 
                 'linestyle':'-', 
                 'color':'k'}}

# Use one of the pre-selected plot_type variables
# plot_type = 'reference poly quantiles v reference curve'
plot_type = 'reference only - quantiles'
# plot_type = 'reference quantiles v group curve - ALL GRID'

#%% Plot type pre-sets

if plot_type == 'reference only - quantiles':
    
    # output path for data
    output_path = os.path.join(output_path,
                               'reference')
    groups = ['Reference'] # list of names of group to plot, or string of single group name, or None to include all values
    group_colors = ['#1f77b4']
    group_labels = ['Reference']
    do_plot_scatter = False
    group_qs = [[5,10,25,50,75,90,95]]
    group_cis = [[None,None,None,95,None,None,None]]
    group_curve_types = [None]
    group_curve_bounds_types = [None]
    
    group_colors_reg = None
    group_colors_reg_bounds = None
    group_colors_curve = None
    group_colors_curve_bounds = None

    x_ticks_rot = 45
    annotate_line_prop_x=1.08
    annotate_line_color='#1f77b4'
    annotate_line_short_qs = [5,50,95] # None or list
    y_columns_annotate_line_short = ['adjacent_overlap_all_para_div_seg', 
                                     'diff_in_med_turn_length',
                                     'median_turn_length']
    
elif plot_type == 'reference poly quantiles v reference curve':
    
    # output path for data
    if line_data_path.endswith('degree'):
        _, line_folder = os.path.split(line_data_path)
        output_path = os.path.join(output_path,
                                    line_folder)
    else:
        output_path = os.path.join(output_path,
                                    'reference w curves')    
        
    groups = ['Reference'] # list of names of group to plot, or string of single group name, or None to include all values
    group_colors = ['#1f77b4']
    group_labels = ['Reference']

    group_qs = [[5,10,25,50,75,90,95]]
    group_cis = [None]
    group_curve_types = [['Harrell-Davis Quantile, 5',
                          'Harrell-Davis Quantile, 10',
                          'Harrell-Davis Quantile, 25',
                          'Harrell-Davis Quantile, 50',
                          'Harrell-Davis Quantile, 75',
                          'Harrell-Davis Quantile, 90',
                          'Harrell-Davis Quantile, 95']]
    group_curve_bounds_types = [None]
    
    group_colors_reg = ['k']#None
    group_colors_reg_bounds = None
    group_colors_curve = ['gray']
    group_colors_curve_bounds = None

    annotate_line_prop_x=0.90
    annotate_line_color='k'#'#1f77b4'
    # use_legend=True
    
    plot_order = ["line","curve"]
    
    smoothing=None
    do_plot_scatter = False

    
elif plot_type == 'reference quantiles v group curve - ALL GRID':

    output_path = os.path.join(output_path,
                               'all_groups-grid')

    groups = ['Reference','Memory Loss Initiative','Military Voices Initiative','One Small Step'] # list of names of group to plot, or string of single group name, or None to include all values
    group_colors = ['#1f77b4','#ff7f0e','#2ca02c','#d62728']
    group_labels = ['Reference','Memory Loss','Military Voices','One Small Step']
    
    
    do_plot_scatter = False
    group_qs = [[5,10,25,50,75,90,95],None,None,None]
    group_cis = [None,None,None,None]
    group_curve_types = [None,'Harrell-Davis Quantile, 50','Harrell-Davis Quantile, 50','Harrell-Davis Quantile, 50']    
    group_curve_bounds_types = [None,'IQR','IQR','IQR']
    
    group_colors_reg = None#['k',None]
    group_colors_reg_bounds = None#['k',None]
    group_colors_curve = None
    group_colors_curve_bounds = None
    
    use_legend=True
    
    plot_order = ["line","curve"]
    
    plot_as_grid = True
         
    x_ticks_rot = 45              
    annotate_line_prop_x=1.08
    annotate_line_color='#1f77b4'
    annotate_line_short_qs = [5,50,95] # None or list
    y_columns_annotate_line_short = ['adjacent_overlap_all_para_div_seg', 
                                     'diff_in_med_turn_length',
                                     'median_turn_length']
    grid_dict = {'major':{'alpha':0.3, 
                      'linestyle':'-', 
                      'color':'k'}}
        

#%% Defaults
group_col = 'Group' # string of column to group by, or None to include all values
x_columns = ['oldest_age']
y_columns = ['transcript_duration_mins',
                'nlemmas',
                'speech_rate',
                'nlemma_types',
                'lemma_mattr_5',
                'content_mawim_5',
                'all_connective',
                'conjunctions',
                'coordinating_conjuncts',
                'sentence_linking',
                'pronoun_density',
                'all_demonstratives',
                'adjacent_overlap_all_sent',
                'statement_length',
                'lexical_density_tokens_per_statement',
                'repeated_content_and_pronoun_lemmas',
                'lemma_mattr_10',
                'cw_wim_sent_average',
                'turn_count',
                'median_turn_length',
                'turn_taking_freq',
                'diff_in_med_turn_length',
                'statements_per_word',
                'word2vec_1_all_para',
                'lemma_mattr',
                'cw_wim_2_all_para',
                'adjacent_overlap_all_para_div_seg',
                'rate_of_understanding']

if plot_type == 'reference quantiles v group curve - ALL GRID':
    y_columns = ['speech_rate', 
                  'pronoun_density',
                  'adjacent_overlap_all_para_div_seg']

#%% Define metric dictionary

metric_dict = {'transcript_duration_mins':'Record duration\n(minutes)',
                'nlemmas':'Number of words',
                'speech_rate':'Speech rate\n(words per minute)',
                'nlemma_types':'Lemma type count',
                'lemma_mattr_5':'Lexical diversity (word-level)',
                'content_mawim_5':'Entropy (word-level)',
                'all_connective':'Connective cohesion',
                'conjunctions':'Conjunctive cohesion',
                'coordinating_conjuncts':'Coordinating cohesion',
                'sentence_linking':'Sentence-linking cohesion',
                'pronoun_density':'Pronoun density',
                'all_demonstratives':'Demonstrative cohesion',
                'adjacent_overlap_all_sent':'Local lexical cohesion',
                'statement_length':'Average statement length\n(words)',
                'lexical_density_tokens_per_statement':'Semantic information density',
                'repeated_content_and_pronoun_lemmas':'Givenness',
                'lemma_mattr_10':'Lexical diversity (sentence-level)',
                'cw_wim_sent_average':'Entropy (sentence-level)',
                'turn_count':'Number of turns',
                'median_turn_length':'Turn length\n(seconds)',
                'turn_taking_freq':'Turn taking frequency\n(turns per minute)',
                'diff_in_med_turn_length':'Turn length difference\n(seconds)',
                'statements_per_word':'Task information exchange ',
                'word2vec_1_all_para':'Interpersonal semantic similarity',
                'lemma_mattr':'Interpersonal lexical diversity',
                'cw_wim_2_all_para':'Entropy (interpersonal)',
                'adjacent_overlap_all_para_div_seg':'Interpersonal lexical cohesion',
                'rate_of_understanding':'Rate of understandings'
               } 

#%% Setup defaults for plots

use_ppt_fontsize=True
use_doc_fontsize=True

if use_ppt_fontsize and not plot_as_grid:
    from matplotlib import pyplot as plt
    plt.close('all')
    
    fig_width = 20
    fig_height = 12#14
    
    plt.rcParams.update({
        'font.size': 30,          # General font size
        'axes.titlesize': 30,     # Title font size
        'axes.labelsize': 30,     # Axis label font size
        'xtick.labelsize': 30,    # X-axis tick label font size
        'ytick.labelsize': 30,    # Y-axis tick label font size
        'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
        'legend.fontsize':30,
        # 'font.serif': ['Times New Roman'],  # Specific serif font
        'figure.figsize' : [fig_width,fig_height]#width height
    })

elif use_ppt_fontsize and plot_as_grid:
    from matplotlib import pyplot as plt
    plt.close('all')
    
    fig_width = 40
    fig_height = 18#14
    
    plt.rcParams.update({
        'font.size': 12,          # General font size
        'axes.titlesize': 15,     # Title font size
        'axes.labelsize': 12,     # Axis label font size
        'xtick.labelsize': 12,    # X-axis tick label font size
        'ytick.labelsize': 12,    # Y-axis tick label font size
        'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
        'legend.fontsize':12,
        # 'font.family': 'serif',
        # 'font.serif': ['Times New Roman'],  # Specific serif font
        'figure.figsize' : [fig_width,fig_height]#width height
    })
        
else:

    fig_width = 12
    fig_height = 8
    
    plt.close('all')
    plt.rcParams.update({
        'font.size': 12,          # General font size
        'axes.titlesize': 15,     # Title font size
        'axes.labelsize': 12,     # Axis label font size
        'xtick.labelsize': 12,    # X-axis tick label font size
        'ytick.labelsize': 12,    # Y-axis tick label font size
        'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
        'legend.fontsize':12,
        # 'font.family': 'serif',
        # 'font.serif': ['Times New Roman'],  # Specific serif font
        'figure.figsize' : [fig_width,fig_height]#width height
    })
    
if use_doc_fontsize and not plot_as_grid:
    
    from matplotlib import pyplot as plt
    plt.close('all')
    
    fig_width = 12
    fig_height = 8#14
    
    plt.rcParams.update({
        'font.size': 30,          # General font size
        'axes.titlesize': 30,     # Title font size
        'axes.labelsize': 30,     # Axis label font size
        'xtick.labelsize': 30,    # X-axis tick label font size
        'ytick.labelsize': 30,    # Y-axis tick label font size
        'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
        'legend.fontsize':30,
        'font.sans-serif': ['Arial'],  # Specific serif font
        'figure.figsize' : [fig_width,fig_height]#width height
    })   

    annotate_line_size = 30
    
elif use_doc_fontsize and plot_as_grid:

    fig_width = 18.8 #21 # added figsize 10/27/2026 based on PDF size: 7.4 x 7.2 ~ 25.7 x 25
    fig_height = 20    

    plt.rcParams.update({
        'font.size': 27,          # General font size
        'axes.titlesize': 27,     # Title font size
        'axes.labelsize': 27,     # Axis label font size
        'xtick.labelsize': 27,    # X-axis tick label font size
        'ytick.labelsize': 27,    # Y-axis tick label font size
        'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
        'legend.fontsize':27,
        'font.sans-serif': ['Arial'],  # Specific serif font
        'figure.figsize' : [fig_width,fig_height]#width height
    })  
    
    annotate_line_size = 20
    
#%% FUNCTIONS

def return_bounds_type(curve_type):
    """Choose a default uncertainty-band type for a summary statistic.

    Parameters
    ----------
    curve_type : str
        Name of the summary statistic or Harrell-Davis estimator.
    
    Returns
    -------
    bounds_type : str
        SE or IQR or recognized curve types; unknown types raise an error.
    
    """
    if curve_type == 'Mean':
        bounds_type = 'SE'
    elif curve_type == 'Median':
        bounds_type = 'IQR'
    elif curve_type == '20% Trimmed Mean':
        bounds_type = 'SE'
    elif curve_type == '50% Trimmed Mean':  # Same as Median, useful for verification
        bounds_type = 'SE'
    elif 'Harrell-Davis' in curve_type:
        bounds_type = 'IQR'
        
    return bounds_type 

def process_group_inputs(group, 
                         groups,
                         group_qs,
                         group_cis, 
                         group_curve_types,
                         group_curve_bounds_types,
                         smoothing):
    """
    Return group-specific inputs for quantiles, confidence intervals, and curve settings.

    Parameters
    ----------
    group : str
        Group label whose settings or results are requested.
    groups : list
        Ordered group labels to include in the plot.
    group_qs : list of float
        Per-group regression quantile(s), or None for global defaults.
    group_cis : list of float
        Per-group confidence level(s), or None for global defaults.
    group_curve_types : list of str
        Per-group curve estimators.
    group_curve_bounds_types : list of str
        Per-group bounds types, such as IQR or CI.
    smoothing : str
        Type of smoothing used, or None.

    Returns
    -------
    group index : int
        Index in list of groups
    group_q : list or float or int
        Quantile(s) to plot for group
    group_ci : list or float or or int
        CI(s) to plot for group
    group_curve_type : list or str
        Curve type(s) to plot for group
    group_curve_label : str 
        Label for curve type(s)
    group_curve_bounds_type : list or str
        Type of bounds to plot for each curve for group

    """    
    
    group_index = [index for index,group_label in enumerate(groups) if group_label==group][0]
    if group_qs is not None:
        group_q = group_qs[group_index]
    else:
        group_q = q
    if group_cis is not None:
        group_ci = group_cis[group_index]
    else:
        group_ci = ci                
    if group_curve_types is not None:
        group_curve_type = group_curve_types[group_index]
    else:
        group_curve_type = curve_type
    if smoothing is not None and group_curve_types is not None:
        group_curve_label = f'{group_curve_type} ({smoothing})'
    elif group_curve_types is not None:
        group_curve_label = f'{group_curve_type}'
    else:
        group_curve_label = None
    
    if group_curve_bounds_types is not None:
        group_curve_bounds_type = group_curve_bounds_types[group_index] 
    else:
        group_curve_bounds_type = curve_bounds_type
        
    return group_index,group_q,group_ci,group_curve_type,group_curve_label,group_curve_bounds_type




def find_closest(x,y,x_test,y_test):
    """Find the nearest sampled curve coordinate along one specified axis.

    Parameters
    ----------
    x : float
        Horizontal coordinates of the sampled curve.
    y : float
        Vertical coordinates of the sampled curve.
    x_test : float
        Target x value; pass None when finding by y.
    y_test : float
        Target y value; pass None when finding by x.

    Returns
    -------
    x_match : float
        Closest horizontal coordinate on curve to x
    y_match : float
        Closest vertical coordinate on curve to y

    """    
    if x_test is None:
        y_match = y_test 
        
        distances = np.sqrt((y-y_test)**2)
        x_match_index = np.argmin(distances)
        x_match = x[x_match_index] 
            
    if y_test is None:
        x_match = x_test 
        
        distances = np.sqrt((x-x_test)**2)
        y_match_index = np.argmin(distances)
        y_match = y[y_match_index]    
        
    return x_match,y_match

def fontsize_points_to_data(fig, ax, fontsize_points, axis='y'):
    """
    Convert a font size in points to an x- or y-axis data distance.

    Parameters
    ----------
    fig : (matplotlib.figure.Figure)
        Matplotlib figure object.
    ax : (matplotlib.axes.Axes)
        Matplotlib axis object.
    fontsize_points : float
        Text size in typographic points.
    axis : str, default 'y'
        Axis to convert, 'x' or 'y'
    
    Returns
    -------
    float: 
        equivalent distance in the selected data coordinate.
        
    Authored by CoPilot  6/4/2026
    """
    # Points → inches → pixels
    fontsize_inches = fontsize_points / 72.0
    if type(fig) is int:
        fontsize_pixels = fontsize_inches * fig
    else:
        fontsize_pixels = fontsize_inches * fig.dpi

    # Transform: pixels → data units
    if axis == 'y':
        # (0,0) in display coords to (0, fontsize_pixels) in display coords
        p0 = ax.transData.inverted().transform((0, 0))
        p1 = ax.transData.inverted().transform((0, fontsize_pixels))
        return abs(p1[1] - p0[1])
    elif axis == 'x':
        p0 = ax.transData.inverted().transform((0, 0))
        p1 = ax.transData.inverted().transform((fontsize_pixels, 0))
        return abs(p1[0] - p0[0])
    else:
        raise ValueError("axis must be 'x' or 'y'")
        
def plot_quantreg_results(x,y,
                           reg_color='k',
                           reg_label='line',
                           linestyle='--' ,
                           linewidth=3,
                           ax=None,
                           ci_data=None,
                           ci_label='bounds',
                           ci_color='k',
                           ci_linestyle='--', 
                           ci_linewidth=3,
                           ci_alpha=0.3,
                           annotate_line=False,
                           annotate_line_size=12,
                           annotate_line_color='k',
                           annotate_line_prop_x=0.75,
                           annotate_line_prop_y=None,
                           annotate_ci=False, 
                           annotate_ci_size=12,
                           annotate_ci_color='k',
                           annotate_ci_prop_x=0.75,
                           annotate_ci_prop_y=None, 
                           annotate_order='ascend',
                           annotate_x_range=None,
                           annotate_y_range=None):

    """
    Draw a fitted quantile-regression line, optional confidence band, and labels.

    Parameters
    ----------
    x : array of float
        Horizontal coordinates of the sampled curve.
    y : array of float
        Vertical coordinates of the sampled curve.
    reg_color : str, default 'k'
        Color of regression line
    reg_label : str, default 'line'
        Label of regression line
    linestyle : str, default '--'
        Style of regression line
    linewidth : int or float, default 3
        Width of regression line
    ax : object, default None
        Matplotlib axis object to use
    ci_data : array of float, default None
        Two-column array of lower and upper confidence limits.
    ci_label : str, default 'bounds'
        Label of CIs
    ci_color : str, default 'k'
        Color of CIs
    ci_linestyle : str, default '--'
        Style of CI lines
    ci_linewidth : int or float, default 3
        Width of CI lines
    ci_alpha : float, default 0.3
        Alpha (transparency) for CIs
    annotate_line : bool, default False
        Add annotation to regression lines if True
    annotate_line_size : int or float, default 12
        Font size for regression line annotations
    annotate_line_color : str, default 'k'
        Font color for regression line annotations
    annotate_line_prop_x : float, default 0.75
        Proportion of maximum x value at which regression line annotation should be placed
    annotate_line_prop_y : float, default None
        Proportion of maximum y value at which regression line annotation should be placed
    annotate_ci : bool, default False
        Add annotation to CI lines if True
    annotate_ci_size : int or float, default 12
        Font size for CI line annotations
    annotate_ci_color : str, default 'k'
        Font color for CI line annotations
    annotate_ci_prop_x : float, default 0.75
        Proportion of maximum x value at which CI line annotation should be placed
    annotate_ci_prop_y : float, default None
        Proportion of maximum y value at which CI line annotation should be placed
    annotate_order : str, default 'ascend'
        Controls placement, visibility, color, or size of plot annotations.
    annotate_x_range : tuple, default None
        Provide min and max of horizontal range over which to calculate annotation positions
    annotate_y_range : tuple, default None
        Provide min and max of vertical range over which to calculate annotation positions
    
    Returns
    -------
    matplotlib.axes.Axes: modified plotting axis.
    """
    
    adjust_annotation_y_pos=False
    
    # replace sns.regplot with regression plot based on our equation 
    if ax is None:
        fig,ax=plt.subplots(1,1)


    if ci_linestyle is not None:
        ci_ec = ci_color
    else:
        ci_linestyle = '--'
        ci_ec = None
        # add edgecolor variable to get around fill_between bug: https://github.com/matplotlib/matplotlib/issues/6693
        

    if annotate_line:
        reg_label_ = None
    else:
        reg_label_ = reg_label
    
    # --- 6. Plot the regression line ---
    if linestyle is not None:
        ax.plot(x, y,
                color=reg_color,
                linestyle=linestyle,
                linewidth=linewidth,
                label=reg_label_)
    
    if annotate_line:
        
        # set overall data range
        if annotate_y_range is not None:
            # plot 4 corners
            # plot invisible scatter point to adjust axes to fit annotations    
            ax.scatter(np.nanmin(x),
                       annotate_y_range[0],
                       c='r',
                       alpha=0,
                       s=0.5)            
            ax.scatter(np.nanmin(x),
                       annotate_y_range[1],
                       c='r',
                       alpha=0,
                       s=0.5)   
            ax.scatter(np.nanmax(x),
                       annotate_y_range[0],
                       c='r',
                       alpha=0,
                       s=0.5)            
            ax.scatter(np.nanmax(x),
                       annotate_y_range[1],
                       c='r',
                       alpha=0,
                       s=0.5)   
        if annotate_x_range is not None:
            # plot 4 corners
            # plot invisible scatter point to adjust axes to fit annotations    
            ax.scatter(annotate_x_range[0],
                       np.nanmin(y),
                       c='r',
                       alpha=0,
                       s=0.5)            
            ax.scatter(annotate_x_range[1],
                       np.nanmin(y),
                       c='r',
                       alpha=0,
                       s=0.5) 
            ax.scatter(annotate_x_range[0],
                       np.nanmax(y),
                       c='r',
                       alpha=0,
                       s=0.5)            
            ax.scatter(annotate_x_range[1],
                       np.nanmax(y),
                       c='r',
                       alpha=0,
                       s=0.5)             
            
        if annotate_line_prop_x is not None and annotate_line_prop_y is None:
            
            x_text = np.nanmin(x) + annotate_line_prop_x * (np.nanmax(x) - np.nanmin(x))
            _, y_text = find_closest(x,y,x_text,None)
            # Add blank annotation to force axes to adjust to not cutoff annotations
            x_tol = annotate_line_size/1000 * (np.nanmax(x) - np.nanmin(x))
            if annotate_line_prop_x < 0.5:
                x_tol = -1 * x_tol
            if x_text+x_tol>np.nanmax(x) or x_text+x_tol<np.nanmin(x):
                alpha=0.0 
            else:
                alpha = 1.0
            
            if adjust_annotation_y_pos:
                # calculate font height in data scale
                annotation_line_size_data = fontsize_points_to_data(100, ax, annotate_line_size, axis='y')
                y_tol=1.05*annotation_line_size_data 
                
                # adjust y_value to space out the annotations
                ax_data = ax.get_children()
                y_annotations = []
                for ax_object in ax_data:
                    if type(ax_object)==matplotlib.text.Annotation:
                        y_annotations.append(ax_object.xy[1])
    
                if len(y_annotations)>=1:
                    y_annotations_min = min(y_annotations)
                    y_annotations_max = max(y_annotations)
                    
                    if y_text>y_annotations_max: # annotate order ascend
                        if y_text-y_annotations_max<y_tol:
                            y_text = y_text+(y_tol-(y_text-y_annotations_max))
                    elif y_text<y_annotations_min: # annotate order descend
                        if (y_annotations_min-y_text)<y_tol:
                            y_text = y_text-(y_tol-(y_annotations_min-y_text))
                elif len(y_annotations)<1:
                    y_tol = 1.05*annotation_line_size_data
                    if annotate_order == 'ascend':
                        y_text = y_text-y_tol 
                    elif annotate_order == 'descend':
                        y_text = y_text+y_tol 
                
            # plot invisible scatter point to adjust axes to fit annotations    
            ax.scatter(x_text+x_tol,
                       y_text,
                       c='r',
                       alpha=0,
                       s=0.5)
            
        if annotate_line_prop_x is None and annotate_line_prop_y is not None:
            
            y_text = np.nanmin(y) + annotate_line_prop_y * (np.nanmax(y) - np.nanmin(y))
            x_text, _ = find_closest(x,y,None,y_text) 
            # Add blank annotation to force axes to adjust to not cutoff annotations
            y_tol = annotate_line_size/1000 * (np.nanmax(y) - np.nanmin(y))
            if annotate_line_prop_y < 0.5:
                y_tol = -1 * y_tol
            if y_text+y_tol>np.nanmax(y) or y_text+y_tol<np.nanmin(y):
                alpha=0.0 
            else:
                alpha = 1.0
            ax.scatter(x_text,
                       y_text+y_tol,
                       c='r',
                       alpha=0,
                       s=0.5)         
    
        ax.annotate(reg_label,
            xy = (x_text,y_text),
            xycoords= 'data',
            xytext = (x_text,y_text),
            textcoords = 'data',
            ha='center',fontstyle='italic',fontweight='semibold',
            bbox=dict(boxstyle="round",fc='white',alpha=alpha,ec='none'),
            fontsize=annotate_line_size,
            color=annotate_line_color,
            annotation_clip=False,
            va='center')
        

    if ci_data is not None:

        if annotate_ci:
            ci_label_ = None
        else:
            ci_label_ = ci_label
        
        if ci_ec is not None:
            ax.fill_between(x, ci_data[:,0], ci_data[:,1],
                            alpha=ci_alpha, 
                            color=ci_color,
                            label=ci_label_,
                            linestyle=ci_linestyle,
                            edgecolor=ci_ec,
                            linewidth=ci_linewidth)    
        else:
            # Truly cannot figure out how to remove edge lines using fill_between
            ax.fill_between(x, ci_data[:,0], ci_data[:,1],
                            alpha=ci_alpha, 
                            color=ci_color,
                            label=ci_label_)    
        
        if annotate_ci:
            
            for bound_data in [ci_data[:,0],ci_data[:,1]]:
                
                if annotate_ci_prop_x is not None and annotate_ci_prop_y is None:
                    x_text = annotate_ci_prop_x * np.nanmax(x)
                    _, y_text = find_closest(x,bound_data,x_text,None)
                if annotate_ci_prop_x is None and annotate_ci_prop_y is not None:
                    y_text  = annotate_ci_prop_y * np.nanmax(bound_data)
                    x_text, _ = find_closest(x,bound_data,None,y_text) 
                
                ax.annotate(ci_label,
                    xy = (x_text,y_text),
                    xytext = (x_text,y_text),
                    bbox=dict(boxstyle="round",fc='white',ec='none'),
                    fontsize=annotate_ci_size,
                    color=annotate_ci_color,
                    va='center')
            
    return ax
        

def extract_curve_data_from_dict(data_dict):
    """
    Unpack curve arrays and optional display settings from a formatted dictionary.

    Parameters
    ----------
    data_dict : dict
        Dictionary of data arrays and optional styling metadata for plotted lines and curves.

    Returns
    ------- 
    tuple: x, y, bounds pair, colors, labels, line styles, and band styles.
    
    """    
    x = data_dict['x']
    if type(x[0]) is str:
        x = pd.to_datetime(x,utc=True)
    y = data_dict['y']
    if 'y_lower' in data_dict:
        y_lower = data_dict['y_lower']
        y_upper = data_dict['y_upper']
    else:
        y_lower = None
        y_upper = None
    if 'color' in data_dict:
        color = data_dict['color']
    else:
        color = 'black'
    if 'label' in data_dict:
        label =data_dict['label']
    else: 
        label = 'line'  
    if 'bounds_label' in data_dict:
        bounds_label = data_dict['bounds_label']
    else:
        bounds_label = 'bounds'
    if 'bounds_color' in data_dict:
        bounds_color = data_dict['bounds_color']
    else:
        bounds_color = color
        
    line_width = data_dict.get('line_width',None)    
    line_style = data_dict.get('line_style',None)    
    bounds_width = data_dict.get('bounds_width',None)    
    bounds_style = data_dict.get('bounds_style',None)    
    bounds_alpha = data_dict.get('bounds_alpha',None)    

    return x,y,(y_lower,y_upper),\
        color,label,\
            bounds_label,bounds_color,\
                line_width, line_style,\
                    bounds_width, bounds_style,\
                        bounds_alpha

def load_plotting_data_dict(curve_data_path, 
                         group,
                         line_data_path=None,
                         line_key = 'line',
                         reg_q=50, 
                         reg_ci=95,
                         reg_color='k',
                         reg_bounds_color='k',
                         reg_label = 'fitted line',
                         reg_line_width=None,
                         reg_line_style=None,
                         reg_bounds_width=None,
                         reg_bounds_style=None,
                         reg_bounds_alpha=None,
                         reg_bounds_label = 'CI',
                         curve_type='Mean',
                         smoothing='lowess',
                         curve_color='k',
                         curve_bounds_color = 'k',
                         curve_key = 'curve',
                         curve_label = 'curve',
                         curve_line_width=None,
                         curve_line_style=None,
                         curve_bounds_type=None,# iqr or ci
                         curve_bounds_width=None,
                         curve_bounds_style=None,
                         curve_bounds_alpha=None,
                         curve_bounds_label=None,
                         data_dict=None):
    
    """
    Load precomputed data CSVs and organize into dictionary of plotting data.

    Parameters
    ----------
    curve_data_path : str
        Path to data file for "curves"
    group : str
        Group label
    line_data_path : str, default None
        Path to data for fitted polynomial line
    line_key : str, default 'line'
        Dictionary key for the corresponding fitted line
    reg_q : int or float, default 50
        Quantile of data to retrieve, or None to omit the fit.
    reg_ci : int or float, default 95
        Confidence level of data to retrieve, or None to omit CI data.
    reg_color : str, default 'k'
        Color to use for regression line
    reg_bounds_color : str, default 'k'
        Color to use for regression line bounds
    reg_label : str, default 'fitted line'
        Label to use for regression lines
    reg_line_width : int, default None
        Line width to plot for regression lines
    reg_line_style : str, default None
        Line style to plot for regression lines
    reg_bounds_width : object, default None
        Line width to plot for regression line bounds
    reg_bounds_style : str, default None
        Line style to plot for regression line bounds
    reg_bounds_alpha : float, default None
        Alpha (transparency) to use for regression line bounds
    reg_bounds_label : str, default 'CI'
        Label to use for regression line bounds
    curve_type : str, default 'Mean'
        Type of curve data to retrieve
    smoothing : str, default 'lowess'
        Smoothing method identifier, or None for unsmoothed curves.
    curve_color : str, default 'k'
        Color to use for curves
    curve_bounds_color :str, default 'k'
        Color to use for curve bounds
    curve_key : str, default 'curve'
        Dictionary key for the corresponding curves
    curve_label : str, default 'curve'
        Label to use for curve s
    curve_line_width : int, default None
        Line width to plot for curves
    curve_line_style : str, default None
        Line style to plot for curves
    curve_bounds_type : str, default None
        Type of bounds data to retrieve
    curve_bounds_width : int, default None
        Line width to plot for curve bounds
    curve_bounds_style : str, default None
        Line style to plot for curve bounds
    curve_bounds_alpha : object, default None
        Alpha (transparency) to use for curve bounds
    curve_bounds_label : str, default None
        Label to use for curve bounds
    data_dict : dict, default None
        Dictionary of data arrays and optional styling metadata for plotted lines and curves.

    Returns
    -------
    data_dict : dict
        Dictionary of data arrays and optional styling metadata for plotted lines and curves.

    """
    
    # Process inputs
    if data_dict is None:
        data_dict = {}
    
    if group is None:
        group = 'Data'
        
    if reg_q is not None:
        do_plot_regression = True
    else:
        do_plot_regression = False
        
    if reg_ci is not None:
        do_plot_regression_ci = True
    else:
        do_plot_regression_ci = False
        
    if curve_type is not None:
        do_plot_curve = True
    else:
        do_plot_curve = False
    
    if smoothing is not None:
        do_plot_smoothed = True
    else:
        do_plot_smoothed = False
    
    if curve_bounds_type is not None:
        do_plot_curve_bounds = True 
    else:
        do_plot_curve_bounds = False 
        
    if line_data_path is None:
        line_data_path = curve_data_path 

    # Begin data loading and extraction
    
    # Regression Line
    if do_plot_regression:
        
        # find file to load
        regression_file_template = os.path.join(line_data_path,  
                                  f'{x_col}_v_{y_col}_poly_degree*_q{reg_q}_xy_line.csv')
        regression_files = glob.glob(regression_file_template)    
        if not regression_files:
            print(f'error finding regression files: "{x_col}" vs. "{y_col}"')
            return data_dict
        elif len(regression_files)>1:
            print(f'error finding correct {line_key} file: "{x_col}" vs. "{y_col}"')
            return data_dict
        else:
            regression_file = regression_files[0]
        
        # load file
        line_df = pd.read_csv(regression_file)
        
        # add data to data_dict
        if line_key not in data_dict:
            data_dict[line_key] = {}
        if group not in data_dict[line_key].keys():
            data_dict[line_key][group] = {}
        data_dict[line_key][group]['color'] = reg_color
        data_dict[line_key][group]['x'] = line_df['x'].to_numpy()
        data_dict[line_key][group]['y'] = line_df['y'].to_numpy()            
        data_dict[line_key][group]['label'] = f'{reg_label}'
        if reg_line_width is not None:
            data_dict[line_key][group]['line_width'] = reg_line_width 
        if reg_line_style is not None:
            data_dict[line_key][group]['line_style'] = reg_line_style

    # Confidence Interval for Regression Line
    if do_plot_regression_ci:
        ci_file_template = os.path.join(line_data_path,
                                  f'{x_col}_v_{y_col}_poly_degree*_q{reg_q}_ci{ci}.csv')
        ci_files = glob.glob(ci_file_template)    
        if not ci_files:
            print(f'error finding ci files: "{x_col}" vs. "{y_col}"')
            return data_dict
        elif len(ci_files)>1:
            print(f'error finding correct ci file: "{x_col}" vs. "{y_col}"')
            return data_dict
        else:
            ci_file = ci_files[0]            
        ci_df = pd.read_csv(ci_file)
        if line_key not in data_dict:
            data_dict[line_key] = {}
        if group not in data_dict[line_key].keys():
            data_dict[line_key][group] = {}
        data_dict[line_key][group]['bounds_color'] = reg_bounds_color
        data_dict[line_key][group]['bounds_label'] = f'{reg_bounds_label}'
        data_dict[line_key][group]['y_lower'] = ci_df['ci_lower'].to_numpy()
        data_dict[line_key][group]['y_upper'] = ci_df['ci_upper'].to_numpy()    
        if reg_bounds_width is not None:
            data_dict[line_key][group]['bounds_width'] = reg_bounds_width
        if reg_bounds_style is not None:
            data_dict[line_key][group]['bounds_style'] = reg_bounds_style        
        if reg_bounds_alpha is not None:
            data_dict[line_key][group]['bounds_alpha'] = reg_bounds_alpha 
            
    # Curve (w/ or w/o smoothing)
    if do_plot_curve:
        if not do_plot_smoothed:
            curve_file_template = os.path.join(curve_data_path,
                                      f'{x_col}_v_{y_col}_{curve_type}_curve.csv')
        else:
            curve_file_template = os.path.join(curve_data_path,
                                      f'{x_col}_v_{y_col}_{curve_type}_curve_{smoothing}.csv')
        curve_files = glob.glob(curve_file_template)    
        if not curve_files:
            print(f'error finding curve files: "{x_col}" vs. "{y_col}"')
            return data_dict
        elif len(curve_files)>1:
            print(f'error finding correct curve file: "{x_col}" vs. "{y_col}"')
            return data_dict
        else:
            curve_file = curve_files[0]             
        curve_df = pd.read_csv(curve_file)
        if curve_key not in data_dict:
            data_dict[curve_key] = {}            
        if group not in data_dict[curve_key].keys():
            data_dict[curve_key][group] = {}
        data_dict[curve_key][group]['color'] = curve_color
        data_dict[curve_key][group]['x'] = curve_df['x'].to_numpy()
        data_dict[curve_key][group]['y'] = curve_df['y'].to_numpy()
        data_dict[curve_key][group]['label'] = f'{curve_label}'
        if curve_line_width is not None:
            data_dict[curve_key][group]['line_width'] = curve_line_width 
        if curve_line_style is not None:
            data_dict[curve_key][group]['line_style'] = curve_line_style

        # IQR / CI for curve
        if do_plot_curve_bounds:

            if curve_bounds_label is None:
                curve_bounds_label = curve_bounds_type.upper()
            if curve_bounds_type.lower() == 'ci':
                data_dict[curve_key][group]['bounds_label'] = f'{curve_bounds_label}'
                data_dict[curve_key][group]['y_lower'] = curve_df['ci_lower'].to_numpy()
                data_dict[curve_key][group]['y_upper'] = curve_df['ci_upper'].to_numpy()    
            elif curve_bounds_type.lower() == 'iqr':
                data_dict[curve_key][group]['bounds_label'] = f'{curve_bounds_label}'
                data_dict[curve_key][group]['y_lower'] = curve_df['y_lower'].to_numpy()
                data_dict[curve_key][group]['y_upper'] = curve_df['y_upper'].to_numpy()    
                
            data_dict[curve_key][group]['bounds_color'] = curve_bounds_color        
            if curve_bounds_width is not None:
                data_dict[curve_key][group]['bounds_width'] = curve_bounds_width
            if curve_bounds_style is not None:
                data_dict[curve_key][group]['bounds_style'] = curve_bounds_style        
            if curve_bounds_alpha is not None:
                data_dict[curve_key][group]['bounds_alpha'] = curve_bounds_alpha 
            
    return data_dict


def plot_x_histplot(df,column_label,
                    use_discrete_vals = False,
                    stat = 'density',
                    kde = True,
                    common_norm = False,
                    hue_col = None, 
                    hue_order = None, 
                    palette = None,
                    ax = None):
    """
    Draw an x-oriented Seaborn histogram with options.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the data to plot.
    column_label : str
        Name of dataframe column to plot
    use_discrete_vals : bool, default False
        Whether to plot histogram with discrete or continuous values. Discrete if True.
    stat : str, default 'density'
        Histplot stat to plot
    kde : bool, default True
        Histplot setting to include kde if True.
    common_norm : bool, default False
        Histplot setting to include common_norm if True.
    hue_col : str, default None
        Name of dataframe column to use for hue.
    hue_order : list, default None
        List of hue values in order for plotting
    palette : dict, default None
        Histplot color or palette that maps hue to color in a dictionary.
    ax : matplotlib.axes.Axes, default None
        Matplotlib axis to draw on. New axis is created if omitted.

    Returns
    -------
    ax : matplotlib.axes.Axes
        histogram axis
    
    """    
    if ax is None:
        fig,ax=plt.subplots()
        
        
    sns.histplot(  data = df,
                   x = column_label, 
                   discrete = use_discrete_vals,
                   hue = hue_col, 
                   hue_order = hue_order, 
                   ax=ax, 
                   # element='step', 
                   stat=stat,
                   kde=kde,
                   common_norm=common_norm,
                   palette=palette,
                   legend = False)
    ax.grid(visible=False)

    return ax

def plot_y_histplot(df,column_label,
                    use_discrete_vals = False,
                    stat = 'density',
                    kde = True,
                    common_norm = False,
                    hue_col = None, 
                    hue_order = None, 
                    palette = None,
                    ax = None):
    """
    Draw a y-oriented Seaborn histogram with options.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the data to plot.
    column_label : str
        Name of dataframe column to plot
    use_discrete_vals : bool, default False
        Whether to plot histogram with discrete or continuous values. Discrete if True.
    stat : str, default 'density'
        Histplot stat to plot
    kde : bool, default True
        Histplot setting to include kde if True.
    common_norm : bool, default False
        Histplot setting to include common_norm if True.
    hue_col : str, default None
        Name of dataframe column to use for hue.
    hue_order : list, default None
        List of hue values in order for plotting
    palette : dict, default None
        Histplot color or palette that maps hue to color in a dictionary.
    ax : matplotlib.axes.Axes, default None
        Matplotlib axis to draw on. New axis is created if omitted.

    Returns
    -------
    ax : matplotlib.axes.Axes
        histogram axis
    
    """        
    if ax is None:
        fig,ax=plt.subplots()
        
        
    sns.histplot(  data = df,
                   y = column_label, 
                   discrete = use_discrete_vals,
                   hue = hue_col, 
                   hue_order = hue_order, 
                   ax=ax, 
                   # element='step', 
                   kde_kws={'bw_adjust':0.003},# smaller value -> less smoothing -> follows data more closely
                   stat=stat,
                   kde=kde,
                   common_norm=common_norm,
                   palette=palette,
                   legend = False)
    ax.grid(visible=False)
    
    return ax

def plot_joint_histplots(df,x_column,y_column,
                         use_discrete_x_vals=False,
                         use_discrete_y_vals=False,
                         group_column=None,
                         groups=None,
                         group_colors=None,
                         g=None):
    """
    Add x and y histograms to a Seaborn JointGrid.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the data to plot.
    x_column : object
        DataFrame column used for horizontal coordinates.
    y_column : object
        DataFrame column used for vertical coordinates.
    use_discrete_x_vals : bool, default False
        Whether to plot x-histogram with discrete or continuous values. Discrete if True.
    use_discrete_y_vals : bool, default False
        Whether to plot y-histogram with discrete or continuous values. Discrete if True.
    group_column : str, default None
        DataFrame column containing group labels.
    groups : list of str, default None
        Ordered group labels to include in the plot.
    group_colors : dict, default None
        Group-specific plotting palette dictioanry.
    g : figure object, default None
        Existing Seaborn JointGrid, if available.

    Returns
    -------
    g : seaborn.axisgrid.JointGrid
        Grid object with updated axes plots.
    """    
    if g is None:
        g=sns.JointGrid()    

    g.ax_marg_x = plot_x_histplot(df,x_column,
                                 use_discrete_vals = use_discrete_x_vals,
                                 kde=False, # added 6/2/2026
                                 hue_col = group_column, 
                                 hue_order = groups, 
                                 palette = group_colors,
                                 ax = g.ax_marg_x)
    
    g.ax_marg_y = plot_y_histplot(df,y_column,
                                 use_discrete_vals = use_discrete_y_vals,
                                 kde=False, # added 6/2/2026
                                 hue_col = group_column, 
                                 hue_order = groups, 
                                 palette = group_colors,
                                 ax = g.ax_marg_y)
    
    return g

def plot_scatter(df,
                 x_column,y_column,
                 group_column=None,
                 groups=None,
                 colors=None,
                 group_cmap = 'viridis',
                 scatter_size=1,
                 scatter_alpha=0.5,
                 scatter_marker='.',
                 ax=None):
    """
    Plot data points, optionally colored and labeled by group.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the observations to plot.
    x_column : str
        DataFrame column used for horizontal coordinates.
    y_column : str
        DataFrame column used for vertical coordinates.
    group_column : str, default None
        DataFrame column containing group labels.
    groups : list, default None
        Ordered group labels to include in the plot.
    colors : list or str, default None
        Color or palette used for plotted elements.
    group_cmap : object, default 'viridis'
        Group-specific or boolean plotting configuration.
    scatter_size : object, default 1
        Marker size setting.
    scatter_alpha : object, default 0.5
        Marker transparency styling setting.
    scatter_marker : object, default '.'
        Marker style setting.
    ax : object, default None
        Matplotlib axis to draw on; often created if omitted.

    Returns
    -------
    matplotlib.axes.Axes: scatterplot axis.
    """
    if ax is None:
        fig,ax=plt.subplots()
    
    if group_column is not None:
        
        if groups is None:
            groups = df[group_column].unique().tolist()
        if colors is None:
            colors = mcp.gen_color(cmap=group_cmap,n=len(groups))
        if type(scatter_alpha) is not list:
            group_scatter_alpha = [scatter_alpha]*len(groups)
        if type(scatter_size) is not list:
            group_scatter_size = [scatter_size]*len(groups)
        if type(scatter_marker) is not list:
            group_scatter_markers = [scatter_marker]*len(groups)
            
        for group_index,group in enumerate(groups):
            
            group_df =  df[:].loc[df[group_column]==group].copy()
            is_value = group_df[x_column].notna() & group_df[y_column].notna()
            sns.scatterplot(data = group_df, 
                            x=x_column, y =y_column,
                            markers=group_scatter_markers[group_index], 
                            color=colors[group_index], 
                            sizes=group_scatter_size[group_index], 
                            alpha = group_scatter_alpha[group_index],
                            label=f'{group} (n={np.sum(is_value)})', 
                            ax=ax)    
    else:
        
        if colors is None:
            colors = 'k'
            
        is_value = df[x_column].notna() & df[y_column].notna()
        sns.scatterplot(data = df, 
                        x=x_column, y =y_column,
                        markers=scatter_marker, 
                        color=colors, 
                        sizes=scatter_size, 
                        alpha = scatter_alpha,
                        label=f'Data (n={np.sum(is_value)})', 
                        ax=ax)            
        
    return ax 

def plot_curve(data_dict, 
               line_width=3, 
               line_style='-', 
               bounds_width=3, 
               bounds_style='--',
               bounds_alpha=0.3, 
                annotate_line=False,
                annotate_line_size=12,
                annotate_line_color='k',
                annotate_line_prop_x=0.75,
                annotate_line_prop_y=None,
                annotate_bounds=False, 
                annotate_bounds_size=12,
                annotate_bounds_color='k',
                annotate_bounds_prop_x=0.75,
                annotate_bounds_prop_y=None,
               ax=None):
    """
    Draw curve according to settings saved in formatted data dict

    Parameters
    ----------
    data_dict : dict
        formatted dict of stored data for curve to plot
    line_style : str, default '-'
        Style of line
    line_width : int or float, default 3
        Width of line
    bounds_style : str, default '--'
        Style of bounds
    bounds_width : int or float, default 3
        Width of bounds
    annotate_line : bool, default False
        Add annotation to lines if True
    annotate_line_size : int or float, default 12
        Font size for line annotations
    annotate_line_color : str, default 'k'
        Font color for line annotations
    annotate_line_prop_x : float, default 0.75
        Proportion of maximum x value at which line annotation should be placed
    annotate_line_prop_y : float, default None
        Proportion of maximum y value at which line annotation should be placed
    annotate_bounds : bool, default False
        Add annotation to curve bounds if True
    annotate_bounds_size : int or float, default 12
        Font size for bounds line annotations
    annotate_bounds_color : str, default 'k'
        Font color for bounds line annotations
    annotate_bounds_prop_x : float, default 0.75
        Proportion of maximum x value at which bounds line annotation should be placed
    annotate_bounds_prop_y : float, default None
        Proportion of maximum y value at which bounds line annotation should be placed
    ax : object, default None
        Matplotlib axis object to use
        
    Returns
    -------
    ax : matplotlib.axes.Axes
        modified plotting axis.
    """    
    if ax is None:
        fig,ax=plt.subplots(1,1)
        
    # get data to plot
    x,y,\
        (y_lower,y_upper),\
            line_color, line_label,\
                bounds_label, bounds_color,\
                    line_width_, line_style_,\
                        bounds_width_, bounds_style_,\
                            bounds_alpha_ = extract_curve_data_from_dict(data_dict)  
                            
    if line_width_ is not None:
        line_width = line_width_
    else:
        line_width = 3
    if line_style_ is not None:
        line_style = line_style_
    if bounds_width_ is not None:
        bounds_width = bounds_width_
    else:
        bounds_width = 3
    if bounds_style_ is not None:
        bounds_style = bounds_style_
        bounds_ec = bounds_color
    else:
        bounds_style = '--'
        bounds_ec = None
        # add edgecolor variable to get around fill_between bug: https://github.com/matplotlib/matplotlib/issues/6693
    if bounds_alpha_ is not None:
        bounds_alpha = bounds_alpha_ 
    
    if annotate_line:
        line_label_= None
    else:
        line_label_=line_label
        
    # add data to plot
    if line_style is not None:
        sns.lineplot(x=x,y=y, 
                        dashes=False, 
                        color=line_color, 
                        linewidth=line_width,
                        linestyle=line_style,
                        label=line_label_, 
                        ax=ax)
    
    if annotate_line:

        if annotate_line_prop_x is not None and annotate_line_prop_y is None:
            x_text = np.nanmin(x) + annotate_line_prop_x * (np.nanmax(x) - np.nanmin(x))
            _, y_text = find_closest(x,y,x_text,None)
        if annotate_line_prop_x is None and annotate_line_prop_y is not None:
            yy_text = np.nanmin(y) + annotate_line_prop_y * (np.nanmax(y) - np.nanmin(y))
            x_text, _ = find_closest(x,y,None,y_text) 
        
        ax.annotate(line_label,
            xy = (x_text,y_text),
            xytext = (x_text,y_text),
            bbox=dict(boxstyle="round",fc='white',ec='none'),
            fontsize=annotate_line_size,
            color=annotate_line_color,
            va='center')
        
    if y_lower is not None:
        
        if annotate_bounds:
            bounds_label_ = None
        else:
            bounds_label_ = bounds_label
        
        if bounds_ec is not None:
            ax.fill_between(x,y_upper,y_lower,
                             alpha=bounds_alpha,
                             linestyle=bounds_style,
                             edgecolor=bounds_ec,
                             linewidth=bounds_width,
                             color=bounds_color,
                             label=bounds_label_)
        else:
            # cannot figure out how to remove edges using fill_between
            ax.fill_between(x,y_upper,y_lower,
                             alpha=bounds_alpha,
                             color=bounds_color,
                             label=bounds_label_)

        if annotate_bounds:
            
            for bound_data in [y_lower,y_upper]:
                
                if annotate_bounds_prop_x is not None and annotate_bounds_prop_y is None:
                    x_text = annotate_bounds_prop_x * np.nanmax(x)
                    _, y_text = find_closest(x,bound_data,x_text,None)
                if annotate_bounds_prop_x is None and annotate_bounds_prop_y is not None:
                    y_text  = annotate_bounds_prop_y * np.nanmax(bound_data)
                    x_text, _ = find_closest(x,bound_data,None,y_text) 
                    
                ax.annotate(bounds_label,
                    xy = (x_text,y_text),
                    xytext = (x_text,y_text),
                    bbox=dict(boxstyle="round",fc='white',ec='none'),
                    fontsize=annotate_bounds_size,
                    color=annotate_bounds_color,
                    va='center')
        
    return ax


def plot_curves(data_dict, 
                groups=None,
                line_width=3,
                line_style='-',
                bounds_width=3,
                bounds_style='--',
                bounds_alpha=0.3,
                annotate_line=False,
                annotate_line_size=12,
                annotate_line_color='k',
                annotate_line_prop_x=0.75,
                annotate_line_prop_y=None,
                annotate_bounds=False, 
                annotate_bounds_size=12,
                annotate_bounds_color='k',
                annotate_bounds_prop_x=0.75,
                annotate_bounds_prop_y=None,
                ax=None):
    """
    Draw curves according to settings saved in formatted data dict

    Parameters
    ----------
    data_dict : dict
        formatted dict of stored data for every every to plot
    groups : list
        groups to plot
    line_style : str, default '-'
        Style of line
    line_width : int or float, default 3
        Width of line
    bounds_style : str, default '--'
        Style of bounds
    bounds_width : int or float, default 3
        Width of bounds
    annotate_line : bool, default False
        Add annotation to lines if True
    annotate_line_size : int or float, default 12
        Font size for line annotations
    annotate_line_color : str, default 'k'
        Font color for line annotations
    annotate_line_prop_x : float, default 0.75
        Proportion of maximum x value at which line annotation should be placed
    annotate_line_prop_y : float, default None
        Proportion of maximum y value at which line annotation should be placed
    annotate_bounds : bool, default False
        Add annotation to curve bounds if True
    annotate_bounds_size : int or float, default 12
        Font size for bounds line annotations
    annotate_bounds_color : str, default 'k'
        Font color for bounds line annotations
    annotate_bounds_prop_x : float, default 0.75
        Proportion of maximum x value at which bounds line annotation should be placed
    annotate_bounds_prop_y : float, default None
        Proportion of maximum y value at which bounds line annotation should be placed
    ax : object, default None
        Matplotlib axis object to use
        
    Returns
    -------
    ax : matplotlib.axes.Axes
        modified plotting axis.
    """     
    if ax is None:
        fig,ax=plt.subplots(1,1)
    
    
    is_data_grouped = False
    for group in groups:

        if group in data_dict.keys():
            
            is_data_grouped = True
            
            # extract group data
            group_data_dict = data_dict[group]
            
            ax = plot_curve(group_data_dict, 
                           line_width=line_width, 
                           line_style=line_style, 
                           bounds_width=bounds_width, 
                           bounds_style=bounds_style,
                           bounds_alpha=bounds_alpha, 
                            annotate_line=annotate_line,
                            annotate_line_size=annotate_line_size,
                            annotate_line_color=annotate_line_color,
                            annotate_line_prop_x=annotate_line_prop_x,
                            annotate_line_prop_y=annotate_line_prop_y,
                            annotate_bounds=annotate_bounds, 
                            annotate_bounds_size=annotate_bounds_size,
                            annotate_bounds_color=annotate_bounds_color,
                            annotate_bounds_prop_x=annotate_bounds_prop_x,
                            annotate_bounds_prop_y=annotate_bounds_prop_y,
                           ax=ax)
     
    if not is_data_grouped:
        
        ax = plot_curve(data_dict, 
                       line_width=line_width, 
                       line_style=line_style, 
                       bounds_width=bounds_width, 
                       bounds_style=bounds_style,
                       bounds_alpha=bounds_alpha, 
                        annotate_line=annotate_line,
                        annotate_line_size=annotate_line_size,
                        annotate_line_color=annotate_line_color,
                        annotate_line_prop_x=annotate_line_prop_x,
                        annotate_line_prop_y=annotate_line_prop_y,
                        annotate_bounds=annotate_bounds, 
                        annotate_bounds_size=annotate_bounds_size,
                        annotate_bounds_color=annotate_bounds_color,
                        annotate_bounds_prop_x=annotate_bounds_prop_x,
                        annotate_bounds_prop_y=annotate_bounds_prop_y,
                       ax=ax)                   
                    
    return ax 

def plot_line(data_dict, 
               line_width=3, 
               line_style='-', 
               bounds_width=3, 
               bounds_style='--',
               bounds_alpha=0.3, 
                annotate_line=False,
                annotate_line_size=12,
                annotate_line_color='k',
                annotate_line_prop_x=0.75,
                annotate_line_prop_y=None,
                annotate_ci=False, 
                annotate_ci_size=12,
                annotate_ci_color='k',
                annotate_ci_prop_x=0.75,
                annotate_ci_prop_y=None,
                annotate_order='ascend',
                annotate_x_range=None,
                annotate_y_range=None,
               ax=None):
    """
    Draw line according to settings saved in formatted data dict

    Parameters
    ----------
    data_dict : dict
        formatted dict of stored data for line to plot
    line_style : str, default '-'
        Style of line
    line_width : int or float, default 3
        Width of line
    bounds_style : str, default '--'
        Style of bounds
    bounds_width : int or float, default 3
        Width of bounds
    annotate_line : bool, default False
        Add annotation to lines if True
    annotate_line_size : int or float, default 12
        Font size for line annotations
    annotate_line_color : str, default 'k'
        Font color for line annotations
    annotate_line_prop_x : float, default 0.75
        Proportion of maximum x value at which line annotation should be placed
    annotate_line_prop_y : float, default None
        Proportion of maximum y value at which line annotation should be placed
    annotate_ci : bool, default False
        Add annotation to line bounds if True
    annotate_ci_size : int or float, default 12
        Font size for bounds line annotations
    annotate_ci_color : str, default 'k'
        Font color for bounds line annotations
    annotate_ci_prop_x : float, default 0.75
        Proportion of maximum x value at which bounds line annotation should be placed
    annotate_ci_prop_y : float, default None
        Proportion of maximum y value at which bounds line annotation should be placed
    annotate_order : str, default 'ascend'
        Controls placement, visibility, color, or size of plot annotations.
    annotate_x_range : tuple, default None
        Provide min and max of horizontal range over which to calculate annotation positions
    annotate_y_range : tuple, default None
        Provide min and max of vertical range over which to calculate annotation positions
    ax : object, default None
        Matplotlib axis object to use
        
    Returns
    -------
    ax : matplotlib.axes.Axes
        modified plotting axis.
    """     
    if ax is None:
        fig,ax=plt.subplots(1,1)


    # get data to plot
    x,y,\
        (y_lower,y_upper),\
            line_color, line_label,\
                bounds_label, bounds_color,\
                    line_width_, line_style_,\
                        bounds_width_, bounds_style_,\
                            bounds_alpha_ = extract_curve_data_from_dict(data_dict)  
                            
    if line_width_ is not None:
        line_width = line_width_
    else:
        line_width = 3
    if line_style_ is not None:
        line_style = line_style_
    if bounds_width_ is not None:
        bounds_width = bounds_width_
    else:
        bounds_width = 3
    if bounds_style_ is not None:
        bounds_style = bounds_style_
    if bounds_alpha_ is not None:
        bounds_alpha = bounds_alpha_ 
        
    if y_lower is not None:
        if y_lower.ndim==1:
            ci_data = np.array([y_lower,
                                      y_upper]).T
    else:
        ci_data = None 
        
    # add data to plot
    ax = plot_quantreg_results(x,y,
                               reg_color=line_color, 
                               reg_label=line_label, 
                               linestyle=line_style, 
                               linewidth=line_width,
                               ax=ax,
                               ci_data=ci_data,
                               ci_label=bounds_label,
                               ci_color=bounds_color,
                               ci_linestyle=bounds_style, 
                               ci_linewidth=bounds_width,
                               ci_alpha=bounds_alpha,                         
                               annotate_line=annotate_line,
                               annotate_line_size=annotate_line_size,
                               annotate_line_color=annotate_line_color,
                               annotate_line_prop_x=annotate_line_prop_x,
                               annotate_line_prop_y=annotate_line_prop_y,
                               annotate_ci=annotate_ci, 
                               annotate_ci_size=annotate_ci_size,
                               annotate_ci_color=annotate_ci_color,
                               annotate_ci_prop_x=annotate_ci_prop_x,
                               annotate_ci_prop_y=annotate_ci_prop_y,
                               annotate_order=annotate_order,
                               annotate_y_range=annotate_y_range,
                               annotate_x_range=annotate_x_range)
        
    return ax


def plot_lines(data_dict, 
                groups=None,
                line_width=3,
                line_style='-',
                bounds_width=3,
                bounds_style='--',
                bounds_alpha=0.3,
                annotate_line=False,
                annotate_line_size=12,
                annotate_line_color='k',
                annotate_line_prop_x=0.75,
                annotate_line_prop_y=None,
                annotate_ci=False, 
                annotate_ci_size=12,
                annotate_ci_color='k',
                annotate_ci_prop_x=0.75,
                annotate_ci_prop_y=None,
                annotate_order='ascend',
                annotate_x_range=None,
                annotate_y_range=None,
                ax=None):
    """
    Draw lines according to settings saved in formatted data dict

    Parameters
    ----------
    data_dict : dict
        formatted dict of stored data for line to plot
    groups : list
        groups to plot
    line_style : str, default '-'
        Style of line
    line_width : int or float, default 3
        Width of line
    bounds_style : str, default '--'
        Style of bounds
    bounds_width : int or float, default 3
        Width of bounds
    annotate_line : bool, default False
        Add annotation to lines if True
    annotate_line_size : int or float, default 12
        Font size for line annotations
    annotate_line_color : str, default 'k'
        Font color for line annotations
    annotate_line_prop_x : float, default 0.75
        Proportion of maximum x value at which line annotation should be placed
    annotate_line_prop_y : float, default None
        Proportion of maximum y value at which line annotation should be placed
    annotate_ci : bool, default False
        Add annotation to line bounds if True
    annotate_ci_size : int or float, default 12
        Font size for bounds line annotations
    annotate_ci_color : str, default 'k'
        Font color for bounds line annotations
    annotate_ci_prop_x : float, default 0.75
        Proportion of maximum x value at which bounds line annotation should be placed
    annotate_ci_prop_y : float, default None
        Proportion of maximum y value at which bounds line annotation should be placed
    annotate_order : str, default 'ascend'
        Controls placement, visibility, color, or size of plot annotations.
    annotate_x_range : tuple, default None
        Provide min and max of horizontal range over which to calculate annotation positions
    annotate_y_range : tuple, default None
        Provide min and max of vertical range over which to calculate annotation positions
    ax : object, default None
        Matplotlib axis object to use
        
    Returns
    -------
    ax : matplotlib.axes.Axes
        modified plotting axis.
    """      
    if ax is None:
        fig,ax=plt.subplots(1,1)
    
    
    is_data_grouped = False
    for group in groups:

        if group in data_dict.keys():
            
            is_data_grouped = True
            
            # extract group data
            group_data_dict = data_dict[group]
            
            ax = plot_line(group_data_dict, 
                           line_width=line_width, 
                           line_style=line_style, 
                           bounds_width=bounds_width, 
                           bounds_style=bounds_style,
                           bounds_alpha=bounds_alpha, 
                            annotate_line=annotate_line,
                            annotate_line_size=annotate_line_size,
                            annotate_line_color=annotate_line_color,
                            annotate_line_prop_x=annotate_line_prop_x,
                            annotate_line_prop_y=annotate_line_prop_y,
                            annotate_ci=annotate_ci, 
                            annotate_ci_size=annotate_ci_size,
                            annotate_ci_color=annotate_ci_color,
                            annotate_ci_prop_x=annotate_ci_prop_x,
                            annotate_ci_prop_y=annotate_ci_prop_y,
                            annotate_order=annotate_order,
                            annotate_x_range=annotate_x_range,
                            annotate_y_range=annotate_y_range,
                           ax=ax)

    if not is_data_grouped:
        
        ax = plot_line(data_dict, 
                       line_width=line_width, 
                       line_style=line_style, 
                       bounds_width=bounds_width, 
                       bounds_style=bounds_style,
                       bounds_alpha=bounds_alpha, 
                        annotate_line=annotate_line,
                        annotate_line_size=annotate_line_size,
                        annotate_line_color=annotate_line_color,
                        annotate_line_prop_x=annotate_line_prop_x,
                        annotate_line_prop_y=annotate_line_prop_y,
                        annotate_ci=annotate_ci, 
                        annotate_ci_size=annotate_ci_size,
                        annotate_ci_color=annotate_ci_color,
                        annotate_ci_prop_x=annotate_ci_prop_x,
                        annotate_ci_prop_y=annotate_ci_prop_y,
                        annotate_order=annotate_order,
                        annotate_x_range=annotate_x_range,
                        annotate_y_range=annotate_y_range,
                       ax=ax)
    
    return ax

def update_limts(data_dict,key='x',current_min=np.nan,current_max=np.nan):
    """
    Combine the current numeric limits with finite values from a data array.

    Parameters
    ----------
    data_dict : dict
        Nested arrays and optional styling metadata for plotted lines and curves.
    key : str, default 'x'
        Dictionary key identifying the coordinate array.
    current_min : float, default np.nan
        Previously accumulated lower bound.
    current_max : float, default np.nan
        Previously accumulated upper bound.

    Returns
    -------
    tuple[float, float]: updated minimum and maximum.
    """    
    x_max_new = np.nanmax(data_dict[key])
    x_min_new = np.nanmin(data_dict[key])                
    x_max = np.nanmax([x_max_new,current_max])
    x_min = np.nanmin([x_min_new,current_min])        
    
    return x_min,x_max

def return_limits_plus_percent(data_dict,p,key='x'):
    """
    Find maximum range within data and expand them by a fractional margin.

    Parameters
    ----------
    data_dict : dict
        Nested arrays and optional styling metadata for plotted lines and curves.
    p : float
        Fraction of the observed data range to add at each end.
    key : str, default 'x'
        Dictionary key identifying the coordinate array.

    Returns
    -------
    tuple[float, float] or None: padded axis limits, or None if unavailable.
    """    
    # prepare to gather curve mins and maxes, used for setting axes limits
    x_max=np.nan
    x_min=np.nan
    
    for key1,item1 in data_dict.items():
        if key1 == key:
            # Updating min and max
            x_min,x_max = update_limts(data_dict,key,x_min,x_max)
            break 
        for key2,item2 in item1.items():
            if key2 == key:
                # Updating min and max
                x_min,x_max = update_limts(item1,key,x_min,x_max)
                break       
            for key3,item3 in item2.items():
                if key3 == key:
                    # Updating min and max
                    x_min,x_max = update_limts(item2,key,x_min,x_max)
                    break
                
    if not np.isnan(x_min) and not np.isnan(x_max):
        x_lim_distance = x_max-x_min
        x_lim_tol = p * x_lim_distance
        x_lims = (x_min-x_lim_tol,x_max+x_lim_tol)
    else:
        x_lims = None
        
    return x_lims

    
def make_growth_chart_figure(df, x_column, y_column,
                           group_column = None,
                           groups = None,
                           group_colors = None, group_cmap='viridis',
                           x_label = None, y_label = None, 
                           x_ticks_rot=None,y_ticks_rot=None,
                           data_dict = None,
                           line_key = 'line',
                           curve_key = 'curve',
                           is_plot_scatter=False,
                           is_plot_joint=False,
                           use_discrete_x_vals = False,
                           use_discrete_y_vals = False,
                           x_lims = None, 
                           y_lims = None,
                           title = None, 
                           line_width = 3, line_style = '-', 
                           line_bounds_width = 3, line_bounds_style = '--',
                           line_bounds_alpha = 0.3,
                           curve_line_width = 3, curve_line_style = '--',
                           curve_bounds_width = 3, curve_bounds_style = '--',
                           curve_bounds_alpha = 0.3,
                           scatter_size = 1, scatter_alpha = 0.5, scatter_marker = '.',
                           use_annotations=True,
                           use_legend=False,
                           annotate_line=True,
                           annotate_line_size=12,
                           annotate_line_color='k',
                           annotate_line_prop_x=0.75,
                           annotate_line_prop_y=None,
                           annotate_line_qs=None,
                           annotate_ci=True, 
                           annotate_ci_size=12,
                           annotate_ci_color='k',
                           annotate_ci_prop_x=0.75,
                           annotate_ci_prop_y=None,
                           annotate_curve_line=True,
                           annotate_curve_line_size=12,
                           annotate_curve_line_color='k',
                           annotate_curve_line_prop_x=0.75,
                           annotate_curve_line_prop_y=None,
                           annotate_curve_bounds=True, 
                           annotate_curve_bounds_size=12,
                           annotate_curve_bounds_color='k',
                           annotate_curve_bounds_prop_x=0.75,
                           annotate_curve_bounds_prop_y=None,
                           annotate_order='ascend',
                            annotate_x_range=None,
                            annotate_y_range=None,
                           plot_order = ["curve","line"],
                           grids = {'major':{'alpha':0.5, 
                                             'linestyle':'-.', 
                                             'color':'k'}, 
                                    'minor':{'alpha':0.3, 
                                            'linestyle':'-.', 
                                            'color':'k'}},
                           fig_size = (12,8),
                           g=None,
                           ax=None):
    
    """
    Create the age-based centile chart from precomputed regression and curve data.

    Plot fitted quantile regression lines and/or empirical centile curves, with
    optional confidence intervals, curve bounds, raw observations, and marginal
    histograms. Apply group-specific colors, annotations, and axis formatting.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame containing the observations to plot.
    x_column : str
        Name of DataFrame column to plot on the x-axis.
    y_column : str
        Name of DataFrame column to plot on the y-axis.
    group_column : str, optional
        Name of DataFrame column containing group labels. If None, assigns all rows to Data.
        The default is None.
    groups : list of str, optional
        Ordered group names to plot. If None, uses unique values in group_column.
        The default is None.
    group_colors : list of str, optional
        Colors corresponding to each group in groups.
        The default is None.
    group_cmap : str, optional
        Matplotlib colormap used to generate group colors if none are supplied.
        The default is 'viridis'.
    x_label : str, optional
        Label to display on the x-axis.
        The default is None.
    y_label : str, optional
        Label to display on the y-axis.
        The default is None.
    x_ticks_rot : int or float, optional
        Rotation angle of x-axis tick labels in degrees.
        The default is None.
    y_ticks_rot : int or float, optional
        Rotation angle of y-axis tick labels; currently not applied.
        The default is None.
    data_dict : dict, optional
        Formatted dictionary containing curve and regression line data, colors, labels, and bounds.
        The default is None.
    line_key : str or list of str, optional
        Dictionary key(s) for regression lines, such as line5, line50, or line95.
        The default is 'line'.
    curve_key : str or list of str, optional
        Dictionary key(s) for empirical curves, such as curve0.
        The default is 'curve'.
    is_plot_scatter : bool, optional
        Plot individual data points if True.
        The default is False.
    is_plot_joint : bool, optional
        Plot joint chart with marginal x and y histograms if True.
        The default is False.
    use_discrete_x_vals : bool, optional
        Treat x values as discrete when plotting the marginal histogram if True.
        The default is False.
    use_discrete_y_vals : bool, optional
        Treat y values as discrete when plotting the marginal histogram if True.
        The default is False.
    x_lims : tuple or float, optional
        Set x-axis limits directly as (min, max), or supply a fraction of the data range for padding.
        The default is None.
    y_lims : tuple or float, optional
        Set y-axis limits directly as (min, max), or supply a fraction of the data range for padding.
        The default is None.
    title : str, optional
        Optional figure title.
        The default is None.
    line_width : int or float, optional
        Width of regression lines.
        The default is 3.
    line_style : str, optional
        Line style of regression lines.
        The default is '-'.
    line_bounds_width : int or float, optional
        Width of regression confidence interval boundary lines.
        The default is 3.
    line_bounds_style : str, optional
        Line style of regression confidence interval boundaries; None suppresses their outlines.
        The default is '--'.
    line_bounds_alpha : float, optional
        Transparency of regression confidence interval bands.
        The default is 0.3.
    curve_line_width : int or float, optional
        Width of empirical curve lines.
        The default is 3.
    curve_line_style : str, optional
        Line style of empirical curves.
        The default is '--'.
    curve_bounds_width : int or float, optional
        Width of empirical curve boundary lines.
        The default is 3.
    curve_bounds_style : str, optional
        Line style of empirical curve boundaries; None suppresses their outlines.
        The default is '--'.
    curve_bounds_alpha : float, optional
        Transparency of empirical curve bounds.
        The default is 0.3.
    scatter_size : int or float or list, optional
        Marker size(s) for scatterplot points.
        The default is 1.
    scatter_alpha : float or list, optional
        Transparency of scatterplot points.
        The default is 0.5.
    scatter_marker : str or list, optional
        Marker style(s) for scatterplot points.
        The default is '.'.
    use_annotations : bool, optional
        Enable all regression, confidence interval, and empirical curve annotations if True.
        The default is True.
    use_legend : bool, optional
        Display the plot legend if True.
        The default is False.
    annotate_line : bool, optional
        Add labels directly to regression lines if True.
        The default is True.
    annotate_line_size : int or float, optional
        Font size for regression line annotations.
        The default is 12.
    annotate_line_color : str, optional
        Font color for regression line annotations.
        The default is 'k'.
    annotate_line_prop_x : float, optional
        Relative position within the x data range for regression line labels.
        The default is 0.75.
    annotate_line_prop_y : float, optional
        Relative position within the y data range for regression line labels; used when x position is None.
        The default is None.
    annotate_line_qs : list of int, optional
        Regression quantiles to label. If None, labels all requested lines.
        The default is None.
    annotate_ci : bool, optional
        Annotate regression confidence interval boundaries if True.
        The default is True.
    annotate_ci_size : int or float, optional
        Font size for regression confidence interval annotations.
        The default is 12.
    annotate_ci_color : str, optional
        Font color for regression confidence interval annotations.
        The default is 'k'.
    annotate_ci_prop_x : float, optional
        Relative x position for regression confidence interval labels.
        The default is 0.75.
    annotate_ci_prop_y : float, optional
        Relative y position for regression confidence interval labels.
        The default is None.
    annotate_curve_line : bool, optional
        Annotate empirical curve lines if True.
        The default is True.
    annotate_curve_line_size : int or float, optional
        Font size for empirical curve labels.
        The default is 12.
    annotate_curve_line_color : str, optional
        Font color for empirical curve labels.
        The default is 'k'.
    annotate_curve_line_prop_x : float, optional
        Relative x position for empirical curve labels.
        The default is 0.75.
    annotate_curve_line_prop_y : float, optional
        Relative y position for empirical curve labels.
        The default is None.
    annotate_curve_bounds : bool, optional
        Annotate empirical curve bounds if True.
        The default is True.
    annotate_curve_bounds_size : int or float, optional
        Font size for empirical curve bound annotations.
        The default is 12.
    annotate_curve_bounds_color : str, optional
        Font color for empirical curve bound annotations.
        The default is 'k'.
    annotate_curve_bounds_prop_x : float, optional
        Relative x position for empirical curve bound annotations.
        The default is 0.75.
    annotate_curve_bounds_prop_y : float, optional
        Relative y position for empirical curve bound annotations.
        The default is None.
    annotate_order : str, optional
        Order to draw regression quantile lines: ascend or descend.
        The default is 'ascend'.
    annotate_x_range : tuple, optional
        Minimum and maximum x values used to allow space for annotations.
        The default is None.
    annotate_y_range : tuple, optional
        Minimum and maximum y values used to allow space for annotations.
        The default is None.
    plot_order : list of str, optional
        Order to draw curve and line layers: [curve, line] or [line, curve].
        The default is ['curve', 'line'].
    grids : dict, optional
        Dictionary of major and minor gridline settings (alpha, linestyle, color).
        The default is {'major': {'alpha': 0.5, 'linestyle': '-.', 'color': 'k'}, 'minor': {'alpha': 0.3, 'linestyle': '-.', 'color': 'k'}}.
    fig_size : tuple of float, optional
        Figure width and height in inches.
        The default is (12, 8).
    g : seaborn.axisgrid.JointGrid, optional
        Existing JointGrid to update; a new grid is created when requested and none is supplied.
        The default is None.
    ax : matplotlib.axes.Axes, optional
        Existing plotting axis; a new axis is created when omitted.
        The default is None.

    Returns
    -------
    g : seaborn.axisgrid.JointGrid or matplotlib.figure.Figure
        JointGrid or figure object when created internally.
    ax : matplotlib.axes.Axes
        Existing axis if one was supplied without a figure/grid.

    """
    if type(line_key) is not list:
        line_key = [line_key]
    if type(curve_key) is not list:
        curve_key = [curve_key]
    
    if not use_annotations:
        annotate_line=False
        annotate_ci=False
        annotate_curve_line=False
        annotate_curve_bounds=False
        
    if group_column is None:
        group_column = 'Group'
        df[group_column] = 'Data' 
        
    if groups is None:
        groups = df[group_column].unique().tolist()
        
    if group_colors is None:
        group_colors = mcp.gen_color(cmap=group_cmap,n=len(groups))


    if g is None and is_plot_joint:
        g=sns.JointGrid(height=fig_size[0],space=0.05)
        ax = g.ax_joint
    elif g is None and ax is None:
        g,ax = plt.subplots(figsize=fig_size,space=0.05)
        
        
    if is_plot_joint:
        
        g = plot_joint_histplots(df,x_column,y_column,
                                 use_discrete_x_vals=use_discrete_x_vals,
                                 use_discrete_y_vals=use_discrete_y_vals,
                                 group_column=group_column,
                                 groups=groups,
                                 group_colors=group_colors,
                                 g=g)
    
    # Plot scatter, curve, and lines (in order)
    if is_plot_scatter: 
        
        # g.ax_joint = plot_scatter(df,
        ax = plot_scatter(df,
                         x_column,y_column,
                         group_column=group_column,
                         groups=groups,
                         colors=group_colors,
                         group_cmap = 'viridis',
                         scatter_size=scatter_size,
                         scatter_alpha=scatter_alpha,
                         scatter_marker=scatter_marker,
                         ax=ax)
                         # ax=g.ax_joint)
        
    if data_dict is not None:
        
        if plot_order == ['curve','line']:
            
            # plot any curve data 
            for curve_key_i in curve_key:
                
                if curve_key_i in data_dict.keys():
                    
                    ax = plot_curves(data_dict[curve_key_i], 
                                    groups=groups,
                                    line_width=curve_line_width,
                                    line_style=curve_line_style,
                                    bounds_width=curve_bounds_width,
                                    bounds_style=curve_bounds_style,
                                    bounds_alpha=curve_bounds_alpha,
                                    annotate_line=annotate_curve_line,
                                    annotate_line_size=annotate_curve_line_size,
                                    annotate_line_color=annotate_curve_line_color,
                                    annotate_line_prop_x=annotate_curve_line_prop_x,
                                    annotate_line_prop_y=annotate_curve_line_prop_y,
                                    annotate_bounds=annotate_curve_bounds, 
                                    annotate_bounds_size=annotate_curve_bounds_size,
                                    annotate_bounds_color=annotate_curve_bounds_color,
                                    annotate_bounds_prop_x=annotate_curve_bounds_prop_x,
                                    annotate_bounds_prop_y=annotate_curve_bounds_prop_y,
                                    ax=ax)
                                    
            # plot any regression line data
                        
            # sort lines to plot in ascending order
            # this helps later when trying to place annotations without overlap
            if type(line_key) is list:
                line_key_values = [int(key.replace('line','').replace('curve','')) for key in line_key]
                if annotate_order == 'ascend':
                    line_key_values_sorted = sorted(line_key_values) 
                elif annotate_order == 'descend':
                    line_key_values_sorted = sorted(line_key_values,reverse=True) 
                
                line_key_sorted=[]
                for line_key_value in line_key_values_sorted:
                    for key in line_key:
                        if f'line{line_key_value}' == key:
                            line_key_sorted.append(key)                    
            
            # plot in order
            for line_key_i in line_key_sorted:
                
                if annotate_line_qs is None:
                    annotate_line_q = True
                else:
                    if int(line_key_i.replace('line','')) in annotate_line_qs:
                        annotate_line_q = True
                    else:
                        annotate_line_q = False
                        
                if line_key_i in data_dict.keys():
        
                    ax = plot_lines(data_dict[line_key_i], 
                                    groups=groups,
                                    line_width=line_width,
                                    line_style=line_style,
                                    bounds_width=line_bounds_width,
                                    bounds_style=line_bounds_style,
                                    bounds_alpha=line_bounds_alpha,
                                    annotate_line=annotate_line_q,
                                    annotate_line_size=annotate_line_size,
                                    annotate_line_color=annotate_line_color,
                                    annotate_line_prop_x=annotate_line_prop_x,
                                    annotate_line_prop_y=annotate_line_prop_y,
                                    annotate_ci=annotate_ci, 
                                    annotate_ci_size=annotate_ci_size,
                                    annotate_ci_color=annotate_ci_color,
                                    annotate_ci_prop_x=annotate_ci_prop_x,
                                    annotate_ci_prop_y=annotate_ci_prop_y,
                                    annotate_order=annotate_order,
                                    annotate_x_range=annotate_x_range,
                                    annotate_y_range=annotate_y_range,
                                    ax=ax)
                    
        elif plot_order == ['line','curve']:

            # sort to plot in ascending order
            # this helps later when trying to place annotations without overlap
            if type(line_key) is list:
                line_key_values = [int(key.replace('line','').replace('curve','')) for key in line_key]
                if annotate_order == 'ascend':
                    line_key_values_sorted = sorted(line_key_values) 
                elif annotate_order == 'descend':
                    line_key_values_sorted = sorted(line_key_values,reverse=True) 
                
                line_key_sorted=[]
                for line_key_value in line_key_values_sorted:
                    for key in line_key:
                        if f'line{line_key_value}' == key:
                            line_key_sorted.append(key)   
                                
            # plot any regression line data
            for line_key_i in line_key_sorted:

                if annotate_line_qs is None:
                    annotate_line_q = True
                else:
                    if int(line_key_i.replace('line','')) in annotate_line_qs:
                        annotate_line_q = True
                    else:
                        annotate_line_q = False
                        
                if line_key_i in data_dict.keys():

                    ax = plot_lines(data_dict[line_key_i], 
                                    groups=groups,
                                    line_width=line_width,
                                    line_style=line_style,
                                    bounds_width=line_bounds_width,
                                    bounds_style=line_bounds_style,
                                    bounds_alpha=line_bounds_alpha,
                                    annotate_line=annotate_line_q,
                                    annotate_line_size=annotate_line_size,
                                    annotate_line_color=annotate_line_color,
                                    annotate_line_prop_x=annotate_line_prop_x,
                                    annotate_line_prop_y=annotate_line_prop_y,
                                    annotate_ci=annotate_ci, 
                                    annotate_ci_size=annotate_ci_size,
                                    annotate_ci_color=annotate_ci_color,
                                    annotate_ci_prop_x=annotate_ci_prop_x,
                                    annotate_ci_prop_y=annotate_ci_prop_y,
                                    annotate_order=annotate_order,
                                    annotate_x_range=annotate_x_range,
                                    annotate_y_range=annotate_y_range,                                    
                                    ax=ax)

            # plot any curve data 
            for curve_key_i in curve_key:
                
                if curve_key_i in data_dict.keys():
                    
                    ax = plot_curves(data_dict[curve_key_i], 
                                    groups=groups,
                                    line_width=curve_line_width,
                                    line_style=curve_line_style,
                                    bounds_width=curve_bounds_width,
                                    bounds_style=curve_bounds_style,
                                    bounds_alpha=curve_bounds_alpha,
                                    annotate_line=annotate_curve_line,
                                    annotate_line_size=annotate_curve_line_size,
                                    annotate_line_color=annotate_curve_line_color,
                                    annotate_line_prop_x=annotate_curve_line_prop_x,
                                    annotate_line_prop_y=annotate_curve_line_prop_y,
                                    annotate_bounds=annotate_curve_bounds, 
                                    annotate_bounds_size=annotate_curve_bounds_size,
                                    annotate_bounds_color=annotate_curve_bounds_color,
                                    annotate_bounds_prop_x=annotate_curve_bounds_prop_x,
                                    annotate_bounds_prop_y=annotate_curve_bounds_prop_y,
                                    ax=ax)
  
    # Update legend
    if use_legend:
            
        if len(groups)<=3:
            ax.legend()
        else:
            if not is_plot_scatter:
                g.ax_joint.legend(bbox_to_anchor=(1.05, 1), loc='upper left', borderaxespad=5.)
                g.fig.set_size_inches(20,10) 
                g.fig.subplots_adjust(left=0.1,right=0.5,bottom=0.1,top=0.95)  
            else:    
                g.ax_joint.legend(bbox_to_anchor=(0.5, -0.15), loc='upper center', borderaxespad=1.)
                g.fig.set_size_inches(10,15)  
                g.fig.subplots_adjust(left=0.1,right=0.9,bottom=0.4,top=0.9)  
                
    else:
        ax.legend().remove()

    # Update x label, y label, axes min and max
    if x_lims is not None:
        if type(x_lims) is tuple:
            ax.set_xlim(x_lims)
        elif type(x_lims) is float:
            # calculate x_lims as a percentage
            x_lims = return_limits_plus_percent(data_dict,x_lims,'x')
            if x_lims is not None:
                ax.set_xlim(x_lims)
            else:
                print(f'could not update x-axis limits')
    if y_lims is not None:
        if type(y_lims) is tuple:
            ax.set_ylim(y_lims)
        elif type(y_lims) is float:
            # calculate y_lims as a percentage
            y_lims = return_limits_plus_percent(data_dict,y_lims,'y')
            if y_lims is not None:
                ax.set_ylim(y_lims)
            else:
                print(f'could not update y-axis limits')
    if x_label is not None:    
        ax.set_xlabel(x_label)
    if x_ticks_rot is not None:
        ax.tick_params(axis='x', labelrotation=x_ticks_rot)
            
    if y_label is not None:
        ax.set_ylabel(y_label)

    ax.tick_params(axis='both',which='major', 
                            direction='out', length=6, width=2, colors='k')
    ax.xaxis.set_major_locator(MultipleLocator(10))
    ax.xaxis.set_minor_locator(AutoMinorLocator(10))
    ax.yaxis.set_minor_locator(AutoMinorLocator(10))
    ax.tick_params(axis='both',which='minor', 
                            direction='out', length=3, width=1, colors='k')
    
    if grids is not None:
        if 'major' in grids.keys():
            if 'linestyle' in grids['major'].keys():
                gridline=grids['major']['linestyle']
            else:
                gridline='-.' 
            if 'color' in grids['major'].keys():
                gridcolor=grids['major']['color']
            else:
                gridcolor='k'
            if 'alpha' in grids['major'].keys():
                gridalpha=grids['major']['alpha']
            else:
                gridalpha=0.5
            ax.grid(which='major',visible=True,linestyle=gridline, 
                            color=gridcolor, alpha=gridalpha)
        if 'minor' in grids.keys():
            if 'linestyle' in grids['minor'].keys():
                gridline=grids['minor']['linestyle']
            else:
                gridline='-.' 
            if 'color' in grids['minor'].keys():
                gridcolor=grids['minor']['color']
            else:
                gridcolor='k'
            if 'alpha' in grids['minor'].keys():
                gridalpha=grids['minor']['alpha']
            else:
                gridalpha=0.5
            ax.grid(which='minor',visible=True,linestyle=gridline, 
                            color=gridcolor, alpha=gridalpha)  

    if is_plot_joint:
        g.ax_joint = ax
        if title is not None:
            g.figure.suptitle(title)
    elif title is not None:
        plt.suptitle(title)
           
    # plt.tight_layout() # note that running with plt.tight_layout() will overrule the space argument for jointplot
                
    if g is not None:
        return g
    else:
     return ax

#%% Prepare output path
print(f'Preparing output directory...')
os.makedirs(output_path,exist_ok=True)
print(f'   ... done')


#%% Load data
# Used for histplots and scatter plots

print('Loading data...')
if input_data_file.endswith('csv'):
    data_df = pd.read_csv(input_data_file)
elif input_data_file.endswith('xlsx'):
    data_df = pd.read_excel(input_data_file)


data_to_keep=[]

if 'Reference' in groups:

    is_reference = data_df[group_col] == 'Reference'
    group_data_df = data_df[:].loc[is_reference].copy()    
    
    data_to_keep.append(group_data_df)
    
if 'Clinical' in groups:
    
    is_group = data_df[group_col] == 'Clinical'
    group_data_df = data_df[:].loc[is_group].copy()    
    
    data_to_keep.append(group_data_df)
    
if 'Military Voices Initiative' in groups:
    
    new_data_file = os.path.join(brainlab_path, 
                                 'StoryCorps/experiments/PNAS2026/datasets/military_voices/unique oldest speaker',
                                 'interview_level_data_db_min_5_samples.csv')
    new_data_df = pd.read_csv(new_data_file)
    
    is_group = new_data_df['initiatives'].str.contains('Military Voices Initiative',na=False)
    new_data_df = new_data_df[:].loc[is_group]
    new_data_df[group_col] = 'Military Voices Initiative'
    
    data_to_keep.append(new_data_df)
    
if 'One Small Step' in groups:
    
    is_group = data_df['initiatives'].str.contains('One Small Step',na=False)
    
    group_data_df = data_df[:].loc[is_group].copy()    
    group_data_df[group_col] = 'One Small Step'  

    data_to_keep.append(group_data_df)

if 'Military Voices Initiative' in groups:
    
    new_data_file = os.path.join(brainlab_path, 
                                 'StoryCorps/experiments/PNAS2026/datasets/memory_loss/unique oldest speaker',
                                 'interview_level_data_db_min_5_samples.csv')
    new_data_df = pd.read_csv(new_data_file)
    
    is_group = new_data_df['initiatives'].str.contains('Memory Loss Initiative',na=False)
    new_data_df = new_data_df[:].loc[is_group]
    new_data_df[group_col] = 'Memory Loss Initiative'
    
    data_to_keep.append(new_data_df)
    
# process
# note that no duplicates (records part of more than 1 group) are dropped
if len(data_to_keep) == 1:
    data_df = data_to_keep[0]
else:   
    data_df = pd.concat(data_to_keep,axis=0)

print(f'   ... {len(data_df)} records loaded')

#%% Make plot for each x and y

for x_col in x_columns:
    print(f'"{x_col}"  vs. ...')
    # get clean metric label for plotting
    if x_col == 'oldest_age':
        x_label = 'Age (years)'
    else:
        x_label = metric_dict[x_col]

    
    if plot_as_grid:
        
        # if plotting without RH histograms:
        fig,ax = plt.subplots(len(y_columns)+1,len(groups)-1, 
                              gridspec_kw={'wspace':0.03,
                                           'hspace':0.03,
                                           'height_ratios':[0.5,1,1,1]})
        
    for y_index,y_col in enumerate(y_columns):
        
        print(f'   "{x_col}"  vs. ...')  
        print(f'   "{y_col}"')
        
        # get clean metric label for plotting
        y_label = metric_dict[y_col]
    
        # y_max the max value on any of the lines + X% of the distance between the highest lowest lines (maybe X=10%) (and similar for y_min)
        ylims=0.10 
        
        data_dict = {}
        line_keys=[]
        curve_keys=[]
        
        # Process any test groups
        for group in groups:

            
            print(f'   ... Processing {group} data')
            
            # process any group inputs
            group_index,\
                group_q,group_ci,\
                    group_curve_type,group_curve_label,\
                        group_curve_bounds_type = process_group_inputs(group, 
                                                             groups,
                                                             group_qs,
                                                             group_cis, 
                                                             group_curve_types,
                                                             group_curve_bounds_types,
                                                             smoothing)
            
            group_label = group_labels[group_index]
            
            # prepare group colors
            if group_colors_reg is None:
                reg_color = group_colors[group_index]
            else:
                reg_color = group_colors_reg[group_index]
            if group_colors_reg_bounds is None:
                reg_bounds_color = group_colors[group_index]
            else:
                reg_bounds_color = group_colors_reg_bounds[group_index]
            if group_colors_curve is None:
                curve_color=group_colors[group_index]
            else:
                curve_color=group_colors_curve[group_index]
            if group_colors_curve_bounds is None:
                curve_bounds_color = group_colors[group_index]
            else:
                curve_bounds_color = group_colors_curve_bounds[group_index]
                
            # load in any regression data
            # - creates a dictionary that specifies data, colors, and labels
            if group_q is not None or group_ci is not None:
                # set variables as a list for processing in loop
                if type(group_q) is not list and type(group_ci) is not list:               
                    group_q = [group_q]
                    group_ci = [group_ci]
                if type(group_q) is list and type(group_ci) is not list:
                    group_ci = [group_ci]*len(group_q)
                if type(group_q) is not list and type(group_ci) is list:
                    group_q = [group_q]*len(group_ci)
            
                # process data for each q/ci regression combination
                annotate_x_range_min=np.inf
                annotate_y_range_min=np.inf
                annotate_x_range_max=-1*np.inf
                annotate_y_range_max=-1*np.inf
                for q_index, (group_q_i, group_ci_i) in enumerate(zip(group_q,group_ci)):
    
                    line_key = f'line{group_q_i}'
                    line_keys.append(line_key)
                    
                    reg_label = group_q_i
                    ci_label = f'{group_q_i} {ci}% CI'
                    
                    if group_q_i in [5,50,95]:
                        reg_line_width = 5 
                    else:
                        reg_line_width = 2.5
                    
                    _,curve_folder = os.path.split(curve_data_path)
                    if group.lower() not in curve_folder:
                        group_curve_data_path = os.path.join(curve_data_path,group.lower())
                    else:
                        group_curve_data_path = curve_data_path
                    _,line_folder = os.path.split(line_data_path)
                    if group.lower() not in line_folder:
                        group_line_data_path = os.path.join(line_data_path,group.lower())
                    else:
                        group_line_data_path = line_data_path                    
                    data_dict = load_plotting_data_dict(group_curve_data_path, 
                                                         group,
                                                         line_data_path = group_line_data_path,
                                                         line_key = line_key,
                                                         reg_q=group_q_i, 
                                                         reg_ci=group_ci_i,
                                                         reg_color=reg_color,
                                                         reg_bounds_color=reg_bounds_color,
                                                         reg_label = reg_label,
                                                         reg_line_width=reg_line_width,
                                                         reg_line_style=None,
                                                         reg_bounds_width=None,
                                                         reg_bounds_style=None,
                                                         reg_bounds_alpha=None,
                                                         reg_bounds_label = ci_label,
                                                         curve_type=None,
                                                         data_dict=data_dict)  
                    
                    
                    added_x = data_dict[line_key][group]['x']
                    added_y = data_dict[line_key][group]['y']
                    if np.nanmax(added_x)>annotate_x_range_max:
                        annotate_x_range_max = np.nanmax(added_x)
                    if np.nanmax(added_y)>annotate_y_range_max:
                        annotate_y_range_max = np.nanmax(added_y)
                    if np.nanmin(added_x)<annotate_x_range_min:
                        annotate_x_range_min = np.nanmin(added_x)
                    if np.nanmin(added_y)<annotate_y_range_min:
                        annotate_y_range_min = np.nanmin(added_y)
                
                if annotate_x_range_min < np.inf and annotate_x_range_max > -1*np.inf:
                    annotate_x_range=(annotate_x_range_min,annotate_x_range_max)
                else:
                    annotate_x_range = None   
                if annotate_y_range_min < np.inf and annotate_y_range_max > -1*np.inf:
                    annotate_y_range=(annotate_y_range_min,annotate_y_range_max)
                else:
                    annotate_y_range = None 
                
            # load in any curve data
            # - adds to dictionary that specifies data, colors, and labels
            if group_curve_type is not None:
                
                # set up all variables to be list of same size
                group_curve_list_size=1
                for var in [group_curve_type,group_curve_label,group_curve_bounds_type]:
                    if type(var) is not list:
                        continue
                    else:
                        var_list_size=len(var)
                        group_curve_list_size = max((group_curve_list_size,var_list_size))
                
                # set variables as a list for processing in loop
                if type(group_curve_type) is not list:         
                    group_curve_type = [group_curve_type]*group_curve_list_size
                if type(group_curve_label) is not list:
                    group_curve_label = [group_curve_label]*group_curve_list_size
                if type(group_curve_bounds_type) is not list:
                    group_curve_bounds_type = [group_curve_bounds_type]*group_curve_list_size

                    
                # add group label to group curve label
                group_curve_label = [f'{group_label} {curve_label}' for curve_label in group_curve_label if group_label not in group_curve_label]
                
                # process data for each curve_type,curve_label combination
                for curve_index, (group_curve_type_i, group_curve_label_i,group_curve_bounds_type_i) in enumerate(zip(group_curve_type,group_curve_label,group_curve_bounds_type)):
    
                    curve_key = f'curve{curve_index}'
                    curve_keys.append(curve_key)

                    _,curve_folder = os.path.split(curve_data_path)
                    if group.lower() not in curve_folder:
                        group_curve_data_path = os.path.join(curve_data_path,group.lower())
                    else:
                        group_curve_data_path = curve_data_path                    
                    data_dict = load_plotting_data_dict(group_curve_data_path, 
                                             group,
                                             reg_q=None,
                                             reg_ci=None,
                                             curve_key = curve_key,
                                             curve_type=group_curve_type_i,
                                             curve_bounds_type=group_curve_bounds_type_i,
                                             smoothing=smoothing,
                                             curve_color=curve_color,
                                             curve_bounds_color = curve_bounds_color,
                                             curve_label = group_curve_label_i,
                                             curve_line_width=None,
                                             curve_line_style=None,
                                             curve_bounds_width=None,
                                             curve_bounds_style=None,
                                             curve_bounds_alpha=None,
                                             data_dict=data_dict)              
        
        if y_columns_annotate_line_short is None:
            annotate_line_qs = None
        else:
            if y_col not in y_columns_annotate_line_short:
                annotate_line_qs = None 
            else:
                annotate_line_qs = annotate_line_short_qs
            
        # plot the figure
        # - plot jointplot with histograms in margins
        # - add curves, regression lines, and scatter points
        print('Plotting the figure...')
        curve_keys = list(set(curve_keys)) # remove any redundant keys
        line_keys = list(set(line_keys)) # remove any redundant keys
        if plot_title:
            title_str = y_col 
        else:
            title_str = None
        if not plot_as_grid:
            g = make_growth_chart_figure(data_df, x_col, y_col,
                                       group_column = group_col,
                                       groups = groups,
                                       group_colors = group_colors, 
                                       x_label = x_label, 
                                       x_ticks_rot = x_ticks_rot,
                                       y_label = y_label, 
                                       data_dict = data_dict,
                                       is_plot_scatter=do_plot_scatter,
                                       is_plot_joint=True,
                                       use_discrete_x_vals = True,
                                       use_discrete_y_vals = False,
                                       x_lims = None, 
                                       y_lims = ylims,
                                       title = title_str, 
                                       line_key = line_keys,
                                       curve_key = curve_keys,
                                       line_width = 3, line_style = '-', 
                                       line_bounds_width = 3, line_bounds_style = None,
                                       line_bounds_alpha = 0.3,
                                       curve_line_width = 3, curve_line_style = '-',
                                       curve_bounds_width = 3, curve_bounds_style = None,
                                       curve_bounds_alpha=0,
                                       scatter_size = 1, scatter_alpha = 0.5, scatter_marker = '.',
                                       use_legend=use_legend,
                                       use_annotations=use_annotations,
                                       annotate_line=annotate_line,
                                       annotate_line_size=annotate_line_size,
                                       annotate_line_color=annotate_line_color,
                                       annotate_line_prop_x=annotate_line_prop_x,
                                       annotate_line_qs=annotate_line_qs,
                                       annotate_ci=annotate_ci,
                                       annotate_curve_line=annotate_curve,
                                       annotate_curve_bounds=annotate_curve_bounds,
                                       plot_order=plot_order,
                                       annotate_order='descend',
                                       annotate_x_range=annotate_x_range,
                                       annotate_y_range=annotate_y_range,
                                       grids=grid_dict,
                                       fig_size=(fig_width,fig_height))
            
            
            # save the curve
            fig_name = os.path.join(output_path, 
                                    f'{x_col}_v_{y_col}.png')
            
            g.savefig(fig_name,bbox_inches='tight')         
            plt.close('all')
            
        else: # plot as grid
            
            if groups[0] != 'Reference':
                print('Expected first group to be Reference when plotting grid')
                
            # plot age histograms in first row
            if y_index==0:
                y_max=np.nan
                y_min=np.nan
                # Add reference group to each histogram
                for hist_index in np.arange(len(groups)-1):
                    _ = plot_x_histplot(data_df,x_col,
                                                  use_discrete_vals = True,
                                                  hue_col = group_col, 
                                                  hue_order = [groups[0]], 
                                                  palette = [group_colors[0]],
                                                  ax = ax[0,hist_index])
                # Add comparison group to each histogram
                for hist_index in np.arange(len(groups)-1):
                    _ = plot_x_histplot(data_df,x_col,
                                                  use_discrete_vals = True,
                                                  hue_col = group_col, 
                                                  hue_order = [groups[hist_index+1]], 
                                                  palette = [group_colors[hist_index+1]],
                                                  ax = ax[0,hist_index])
                    y_max = np.nanmax([ax[0,hist_index].get_ylim()[1],y_max])
                    y_min = np.nanmin([ax[0,hist_index].get_ylim()[0],y_min])
                # update y axes limits
                for hist_index in np.arange(len(groups)-1):
                    ax[0,hist_index].set_ylim((y_min,y_max))
                    
                    
            if len(groups)>1:
                _ = make_growth_chart_figure(data_df, x_col, y_col,
                                           group_column = group_col,
                                           groups = [groups[0]]+[groups[1]],
                                           group_colors = [group_colors[0]]+[group_colors[1]],
                                           x_label = x_label, 
                                           y_label = y_label, 
                                           x_ticks_rot = x_ticks_rot,
                                           data_dict = data_dict,
                                           is_plot_scatter=do_plot_scatter,
                                           is_plot_joint=False,
                                           use_discrete_x_vals = True,
                                           use_discrete_y_vals = False,
                                           x_lims = None, 
                                           y_lims = ylims,
                                           title = None, 
                                           line_key = line_keys,
                                           curve_key = curve_keys,
                                           line_width = 3, line_style = '-', 
                                           line_bounds_width = 3, line_bounds_style = None,
                                           line_bounds_alpha = 0.3,
                                           curve_line_width = 3, curve_line_style = '-',
                                           curve_bounds_width = 3, curve_bounds_style = None,
                                           curve_bounds_alpha = 0.3,
                                           scatter_size = 1, scatter_alpha = 0.5, scatter_marker = '.',
                                           use_legend=False,
                                           use_annotations=use_annotations,
                                           annotate_line=annotate_line,
                                           annotate_line_size=annotate_line_size,
                                           annotate_line_color=annotate_line_color,
                                           annotate_line_prop_x=annotate_line_prop_x,
                                           annotate_line_qs=annotate_line_qs,
                                           annotate_ci=annotate_ci,
                                           annotate_curve_line=annotate_curve,
                                           annotate_curve_bounds=annotate_curve_bounds,
                                           plot_order=plot_order,
                                           annotate_order='descend',
                                           annotate_x_range=annotate_x_range,
                                           annotate_y_range=annotate_y_range,
                                           grids=grid_dict,
                                           fig_size=(fig_width,fig_height),
                                           g=None,
                                           ax=ax[y_index+1,0])
                
            if len(groups)>2:
                _ = make_growth_chart_figure(data_df, x_col, y_col,
                                           group_column = group_col,
                                           groups = [groups[0]]+[groups[2]],
                                           group_colors = [group_colors[0]]+[group_colors[2]],
                                           x_label = x_label, 
                                           y_label = y_label, 
                                           x_ticks_rot = x_ticks_rot,
                                           data_dict = data_dict,
                                           is_plot_scatter=do_plot_scatter,
                                           is_plot_joint=False,
                                           use_discrete_x_vals = True,
                                           use_discrete_y_vals = False,
                                           x_lims = None, 
                                           y_lims = ylims,
                                           title = None, 
                                           line_key = line_keys,
                                           curve_key = curve_keys,
                                           line_width = 3, line_style = '-', 
                                           line_bounds_width = 3, line_bounds_style = None,
                                           line_bounds_alpha = 0.3,
                                           curve_line_width = 3, curve_line_style = '-',
                                           curve_bounds_width = 3, curve_bounds_style = None,
                                           curve_bounds_alpha = 0.3,
                                           scatter_size = 1, scatter_alpha = 0.5, scatter_marker = '.',
                                           use_legend=False,
                                           use_annotations=use_annotations,
                                           annotate_line=annotate_line,
                                           annotate_line_size=annotate_line_size,
                                           annotate_line_color=annotate_line_color,
                                           annotate_line_prop_x=annotate_line_prop_x,
                                           annotate_line_qs=annotate_line_qs,
                                           annotate_ci=annotate_ci,
                                           annotate_curve_line=annotate_curve,
                                           annotate_curve_bounds=annotate_curve_bounds,
                                           plot_order=plot_order,
                                           annotate_order='descend',
                                           annotate_x_range=annotate_x_range,
                                           annotate_y_range=annotate_y_range,
                                           grids=grid_dict,
                                           fig_size=(fig_width,fig_height),
                                           g=None,
                                           ax=ax[y_index+1,1])
                
            
            if len(groups)>3:
                _ = make_growth_chart_figure(data_df, x_col, y_col,
                                           group_column = group_col,
                                           groups = [groups[0]]+[groups[3]],
                                           group_colors = [group_colors[0]]+[group_colors[3]],
                                           x_label = x_label, 
                                           y_label = y_label, 
                                           x_ticks_rot = x_ticks_rot,
                                           data_dict = data_dict,
                                           is_plot_scatter=do_plot_scatter,
                                           is_plot_joint=False,
                                           use_discrete_x_vals = True,
                                           use_discrete_y_vals = False,
                                           x_lims = None, 
                                           y_lims = ylims,
                                           title = None, 
                                           line_key = line_keys,
                                           curve_key = curve_keys,
                                           line_width = 3, line_style = '-', 
                                           line_bounds_width = 3, line_bounds_style = None,
                                           line_bounds_alpha = 0.3,
                                           curve_line_width = 3, curve_line_style = '-',
                                           curve_bounds_width = 3, curve_bounds_style = None,
                                           curve_bounds_alpha = 0.3,
                                           scatter_size = 1, scatter_alpha = 0.5, scatter_marker = '.',
                                           use_legend=False,
                                           use_annotations=use_annotations,
                                           annotate_line=annotate_line,
                                           annotate_line_size=annotate_line_size,
                                           annotate_line_color=annotate_line_color,
                                           annotate_line_prop_x=annotate_line_prop_x,
                                           annotate_line_qs=annotate_line_qs,
                                           annotate_ci=annotate_ci,
                                           annotate_curve_line=annotate_curve,
                                           annotate_curve_bounds=annotate_curve_bounds,
                                           plot_order=plot_order,
                                           annotate_order='descend',
                                           annotate_x_range=annotate_x_range,
                                           annotate_y_range=annotate_y_range,
                                           grids=grid_dict,
                                           fig_size=(fig_width,fig_height),
                                           g=None,
                                           ax=ax[y_index+1,2])

            if np.shape(ax)[1] == len(groups):
                # plot metric histograms in last column:
                _ = plot_y_histplot(data_df,y_col,
                                              use_discrete_vals = False,
                                              hue_col = group_col, 
                                              hue_order = groups, 
                                              palette = group_colors,
                                              ax = ax[y_index+1,len(groups)-1])
                # update y lim
                (y_min,y_max) = ax[y_index+1,len(groups)-2].get_ylim()
                ax[y_index+1,len(groups)-1].set_ylim(y_min,y_max)
                
           
            
    if plot_as_grid:       
        
        # Remove redundant oldest age
        for fig_col in np.arange(0,np.shape(ax)[1]):
            for fig_row in np.arange(0,np.shape(ax)[0]-1):

                ax_object = ax[fig_row,fig_col]
                
                if fig_row == 0:
                    
                    ax_object.axis('off')
                    continue
                
                # Remove axis labels
                ax_object.set_xlabel("")
                
                # Remove tick labels
                ax_object.set_xticklabels([])
                
        plt.show()
            
        # Remove redundant y axes
        for fig_col in np.arange(1,np.shape(ax)[1]):
            for fig_row in np.arange(1,np.shape(ax)[0]):
            
                ax_object = ax[fig_row,fig_col]
                
                # Remove axis labels
                ax_object.set_ylabel("")
                
                # Remove tick labels
                ax_object.set_yticklabels([])                 
            
        plt.show()
        # remove unused subplot
        if np.shape(ax)[1] == len(groups):
            fig.delaxes(ax[0,len(groups)-1])
        
        
        # save the curve
        fig_name = os.path.join(output_path, 
                                f'{x_col}_grid.png')
        fig.savefig(fig_name,bbox_inches='tight')
        fig.savefig(fig_name.replace('.png','.pdf'),format='pdf',bbox_inches='tight')

print('Done!')