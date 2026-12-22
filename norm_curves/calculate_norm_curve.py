# -*- coding: utf-8 -*-
"""
Calculate summary statistic curves for x y data

Workflow summary:
1. Load interview-level predictor and metric data.
2. Calculate age-binned curves (e.g., Harrell-Davis quantiles for each requested percentile).
3. Optionally bootstrap CIs for fitted curves, then export CSV outputs.

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import packages

import sys 
import os 

import numpy as np
import pandas as pd

from scipy import stats
import statsmodels.api as sm

np.random.seed(42) # set random seed for stats model

#%% User-defined

if sys.platform == 'win32':
    brainlab_path = 'your_path_here'
elif sys.platform == 'linux':
    brainlab_path = 'your_path_here'
  
# input file with metric data
input_data_file = os.path.join(brainlab_path, 
                               'StoryCorps/experiments/PNAS2026', 
                               'interview_level_data_db_min_5_samples.csv')

# output path for data
output_path = os.path.join(brainlab_path, 
                          'StoryCorps/experiments/PNAS2026',
                          'norm_curves/hd_quantiles/_data')

save_stats = True # if true, saves out fit statistics for regressions
save_data = True # if true, saves x,y data for regressions


bin_size=1 # use 1 for age in years

# Specify curves to calculate
# median, mean, or HD with quantiles: the calculation used to created the age norm curve
curve_type = [
              'Harrell-Davis Quantile, 5',    
              'Harrell-Davis Quantile, 10', 
              'Harrell-Davis Quantile, 25',
               'Harrell-Davis Quantile, 50',
              'Harrell-Davis Quantile, 75',
              'Harrell-Davis Quantile, 90',
              'Harrell-Davis Quantile, 95'
              ] #
is_bootstrap=False

bootstrap_iteration_count=1000
bootstrap_confidence_level=0.95
smoothing='lowess' # None or 'lowess'. If 'lowess', non-smoothed version is still saved out

group_set = 'Memory Loss Initiative' # Reference or Military Voices Initiative or One Small Step or Memory Loss Initiative

if group_set == 'Reference':
    group_col = 'Group' # string of column to group by, or None to include all values
    groups = ['Reference'] # list of names of group to plot, or string of single group name, or None to include all values
    
if group_set == 'One Small Step':
    input_data_file = os.path.join(brainlab_path, 
                                    'StoryCorps/experiments/PNAS2026', 
                                    'datasets',
                                    'oss',
                                    'unique oldest speaker',
                                    'interview_level_data_db_min_5_samples.csv')
    group_col = 'initiatives'
    groups = ['One Small Step']


if group_set == 'Military Voices Initiative':
    input_data_file = os.path.join(brainlab_path, 
                                    'StoryCorps/experiments/PNAS2026', 
                                    'datasets',
                                    'military_voices',
                                    'unique oldest speaker',
                                    'interview_level_data_db_min_5_samples.csv')
    group_col = 'initiatives'
    groups = ['Military Voices Initiative']

if group_set == 'Memory Loss Initiative':
    input_data_file = os.path.join(brainlab_path, 
                                    'StoryCorps/experiments/PNAS2026', 
                                    'datasets',
                                    'memory_loss',
                                    'unique oldest speaker',
                                    'interview_level_data_db_min_5_samples.csv')
    group_col = 'initiatives'
    groups = ['Memory Loss Initiative']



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
                'rate_of_understanding',
                'reason_and_purpose']


#%% FUNCTIONS

def non_parametric_bootstrap(data, statistic_func, n_simulations=1000, **kwargs):
    """
    Perform non-parametric bootstrap to estimate the sampling distribution of a statistic.
    Derived from non_parametric_bootstrap() from Wormlab@Caltech (Sternberg Lab GitHub Website)
    
    Params:
    data             -- input data (numpy array)
    statistic_func   -- function to calculate the statistic (e.g., np.mean, np.median)
    n_simulations    -- number of bootstrap simulations (default 1000)
    kwargs           -- additional arguments to pass to statistic_func
    
    Returns:
    bootstrapped_statistics : array
        Array of bootstrapped statistics.
    
    References:
        Code: https://wormlabcaltech.github.io/mprsq/stats_tutorial/nonparametric_bootstrapping.html#Statistical-testing-using-the-non-parametric-bootstrap
        Paper: Rousselet et al., 2023, https://doi.org/10.15626/MP.2019.2058
        
    """
    bootstrapped_statistics = np.zeros(n_simulations)
    
    for i in range(n_simulations):
        # Resample the data with replacement
        resampled_indices = np.random.randint(0, len(data), len(data))
        resampled_data = data[resampled_indices]
        # Compute the statistic on the bootstrap sample
        bootstrapped_statistics[i] = statistic_func(resampled_data, **kwargs)
    
    return bootstrapped_statistics

def calculate_statistic_and_confidence_intervals(bootstrapped_statistics, 
                                                 stat_func=np.mean, 
                                                 confidence_level=0.95):
                                            
    """
    Calculates the statistic (e.g., mean, median) and confidence intervals from bootstrapped statistics,
    and plots the distribution of bootstrapped statistics with confidence intervals.
    Derived from Print_mean_and_confidence_intervals() from Wormlab@Caltech (Sternberg Lab GitHub Website)

    Params:
    bootstrapped_statistics -- The bootstrapped statistics (numpy array).
    stat_func -- Function to compute the desired statistic (e.g., np.mean, np.median, etc.).
    confidence_level -- The confidence level for the intervals (default is 0.95 for 95% confidence intervals).
    
    Returns:
    The calculated statistic and confidence interval.
    
    Confidence intervals: It is obtained by getting the quantiles of the 
    bootstrap distribution. For instance, for a 95% CI, the lower bound is 
    defined as the 2.5th quantile of the bootstrap distribution, and the upper 
    bound at the 97.5th quantile.
    
    References:
        Code: https://wormlabcaltech.github.io/mprsq/stats_tutorial/nonparametric_bootstrapping.html#Statistical-testing-using-the-non-parametric-bootstrap
        Paper: Rousselet et al., 2023, https://doi.org/10.15626/MP.2019.2058
    
    """
    # Sort the bootstrapped statistics
    sorted_statistics = np.sort(bootstrapped_statistics)
    
    # Calculate the desired statistic (e.g., mean, median, etc.)
    statistic_value = stat_func(sorted_statistics)
    
    # Calculate the bounds for the confidence interval
    lower_bound_index = int(np.floor((1 - confidence_level) / 2 * len(sorted_statistics)))
    upper_bound_index = int(np.floor((1 + confidence_level) / 2 * len(sorted_statistics)))
    
    lower_bound = sorted_statistics[lower_bound_index]
    upper_bound = sorted_statistics[upper_bound_index]
    
    # calculate standard error
    standard_error = np.std(bootstrapped_statistics)
        
    return statistic_value, [lower_bound, upper_bound], standard_error

## HD Median
def hd(x, q=0.5):
    """
    Computes the Harrell-Davis estimate of the q-th quantile.
    Smoother for outliers, more accurate for small samples, and less variability.
    
    Parameters:
    x -- the data (array-like)
    q -- the desired quantile (default is 0.5, for the median)
    
    Returns:
    thetaq -- Harrell-Davis estimate of the q-th quantile
    
    Ammended for python from:
        https://github.com/GRousselet/matlab_stats/blob/master/hd.m
    Inspired by:
        https://pingouin-stats.org/build/html/generated/pingouin.harrelldavis.html
    
    References:
    .. [1] Frank E. Harrell, C. E. Davis, A new distribution-free quantile
       estimator, Biometrika, Volume 69, Issue 3, December 1982, Pages
       635–640, https://doi.org/10.1093/biomet/69.3.635

    .. [2] https://github.com/GRousselet/matlab_stats/blob/master/hd.m

    .. [3] Rousselet, G. A., Pernet, C. R. and Wilcox, R. R. (2017). Beyond
       differences in means: robust graphical methods to compare two groups
       in neuroscience. Eur J Neurosci, 46: 1738-1748.
       https://doi.org/doi:10.1111/ejn.13610
       
    The Harrell-Davis quantile estimator: It improves on traditional quantile 
    estimators by incorporating information from the entire sample, rather 
    than relying solely on a single or small number of order statistics 
    (sorted data points). This method provides a smoother estimate, especially 
    useful for small sample sizes. 
    Instead of using only a single order statistic (i.e., one sorted data point),
    it uses a weighted sum of all order statistics. The weights are derived 
    from the Beta distribution and provide a smoother and more reliable 
    estimate, particularly in cases where sample sizes are small.
    How is it calculated:
        1. sort data in ascending order
        2. use beta cumulative distribution function to compute weights for each
        oredered value
        3. calculate weighted average for the q-th quatile (weighted sum of the
        sorted data points)
    
    """
    # Ensure the input data is a numpy array
    data = np.asarray(x)
    sample_size = len(data) # n
    
    # Parameters for the Beta distribution based on the desired quantile
    beta_shape_param1 = (sample_size + 1) * q  # equivalent to m1
    beta_shape_param2 = (sample_size + 1) * (1 - q)  # equivalent to m2
    
    # Compute the Beta CDF weights for each order statistic
    order_ranks = np.arange(1, sample_size + 1) # vec
    beta_weights = stats.beta.cdf(order_ranks / sample_size, beta_shape_param1, beta_shape_param2) - \
                   stats.beta.cdf((order_ranks - 1) / sample_size, beta_shape_param1, beta_shape_param2)
    # w = scipy.stats.beta.cdf(vec / n, m1, m2) - scipy.stats.beta.cdf((vec - 1) / n, m1, m2)
    
    # Sort the data in ascending order
    sorted_data = np.sort(data) # y
    
    # Compute the weighted sum of the sorted data points
    quantile_estimate = np.sum(beta_weights * sorted_data)
    # thetaq = np.sum(w * y)
    
    return quantile_estimate


def calculate_statistic_per_bin(x,y, 
                                stat='Mean', 
                                bin_size = None,
                                bins = None,
                                center_bin=True,
                                min_count = None,
                                is_bootstrap=False,
                                bootstrap_iteration_count=1000, 
                                bootstrap_confidence_level=0.95):
    """
    Calculate a summary statistic and bounds for each x-value bin.
    For SE-based statistics, bounds are estimate +/- standard error; for 
    median/HD quantiles, bounds are the 25th and 75th percentiles. Bootstrap 
    bounds use the specified confidence level

    Parameters
    ----------
    x : array of float
        Array of predictor values (e.g., age).
    y : array of float
        Array of metric values.
    stat : str, optional
        Statistic to compute, such as Mean, Median, or Harrell-Davis Quantile, 50.
        The default is 'Mean'.
    bin_size : int, float, or None, optional
        Width of each x bin; None allows explicit bins or an unbinned calculation.
        The default is None.
    bins : array, optional
        Explicit x bin edges or centers, depending on center_bin.
        The default is None.
    center_bin : bool, optional
        Whether supplied bin values represent centers rather than edges.
        The default is True.
    min_count : int, optional
        Minimum number of nonmissing y values required per bin.
        The default is None.
    is_bootstrap : bool, optional
        Use nonparametric bootstrap intervals instead of SE/IQR bounds.
        The default is False.
    bootstrap_iteration_count : int, optional
        Number of bootstrap resamples per bin.
        The default is 1000.
    bootstrap_confidence_level : float, optional
        Confidence level as a fraction between 0 and 1.
        The default is 0.95.

    Returns
    -------
    np.array(x_list) : array 
        Center of every x bin
    np.array(stat_list) : array
        Summary statistic at each x bin
    np.array(lower_bound_list) : array
        Lower bound values at each x bin
    np.array(upper_bound_list) : array
        Upper bound values at each x bin
    np.array(lower_ci_list) : array 
        Lower CI values at each x bin, where CI calculated with bootstrap
    np.array(upper_ci_list) : array
        Upper CI values at each x bin, where CI calculated with bootsrap
    n_samples : list
        Number of y samples used to calculate summary statistic at each x bin
    
    """                
                
    # Select functions based on the specified stats
    if stat == 'Mean':
        stat_function = np.mean
        var = 'SE'
        var_function = lambda x: stats.sem(x)
    elif stat == 'Median':
        stat_function = np.median
        var = 'IQR'
        var_function = lambda x,y: np.percentile(x, y*100)
    elif stat == '20% Trimmed Mean':
        stat_function = lambda x: stats.trim_mean(x, proportiontocut=0.20)
        var = 'SE'
        var_function = lambda x: stats.sem(stats.trimboth(x, proportiontocut=0.20))
    elif stat == '50% Trimmed Mean':  # Same as Median, useful for verification
        stat_function = lambda x: stats.trim_mean(x, proportiontocut=0.50)
        var = 'SE'
        var_function = lambda x: stats.sem(stats.trimboth(x, proportiontocut=0.50))
    elif stat == 'Harrell-Davis Median':
        stat_function = hd
        var = 'IQR'
        var_function = lambda x,y: hd(x,y)
    elif 'Harrell-Davis Quantile' in stat:
        q = float(stat.rsplit(', ')[-1])/100 # e.g., 0.95
        stat_function = lambda x: hd(x,q) # hd(x, q=0.5)
        if '50' in stat:
            var = 'IQR'
            var_function = lambda x,y: hd(x,y)        
        else:
            var = None
            var_function = None
    else:
        raise ValueError("Invalid stat")
    
    # Prepare list of data: data values for each value of x
    x_list=[]
    stat_list=[]
    lower_bound_list=[]
    upper_bound_list=[]
    lower_ci_list=[]
    upper_ci_list=[]
    n_samples=[]   
    
    if bin_size is not None:
        if center_bin: # default, bins are made to center values between each given value of x
            bins_start = np.floor(np.nanmin(x))
            bins_end = np.ceil(np.nanmax(x))
            bins = np.arange(bins_start-bin_size,bins_end+bin_size,bin_size)
        else: # bins stay as-is, centered of values of x
            bins_start = np.floor(np.nanmin(x)) - 0.5*bin_size
            bins_end = np.ceil(np.nanmax(x)) + 0.5*bin_size
            bins = np.arange(bins_start,bins_end+bin_size,bin_size)
        
    if bins is not None:
        # process bin edges (length(hist)+1)
        # like numpy histogram: All but the last (righthand-most) bin is half-open. 
        # https://numpy.org/doc/stable/reference/generated/numpy.histogram.html
        
        if center_bin and bin_size is None:
            bin_size = np.mean(np.diff(bins))
            bins_start = bins[0]-0.5*bin_size
            bins_end = bins[-1]+0.5*bin_size
            bins = np.concatenate([np.array([bins_start]),bins,np.array([bins_end])])
            
        for bin_index,bin_start in enumerate(bins):
            
            if bin_index==len(bins)-1:
                # at the end of the edges, no more data
                break
            
            bin_end = bins[bin_index+1]
            
            x_bin = np.mean([bin_start,bin_end])
            
            if bin_index < len(bins)-1:
                # include bin start, exclude bin end
                is_bin_data = (x >= bin_start) & (x < bin_end)
            else: # last bin
                # include bin start, include bin end
                is_bin_data = (x >= bin_start) & (x <= bin_end)
                
            is_nan = np.isnan(y)
            y_bin = y[is_bin_data & ~is_nan]
            
            if min_count is not None:
                if len(y_bin)<min_count:
                    continue
            else:
                if len(y_bin)==0:
                    continue
            
            n_samples.append(len(y_bin))
            
            if not is_bootstrap:
                stat_value = stat_function(y_bin)
                ci_lower_bound = np.nan
                ci_upper_bound = np.nan
                                                                                                       
            else:
                statistic_bootstrapped = non_parametric_bootstrap(y_bin, stat_function, n_simulations=int(bootstrap_iteration_count))
                stat_value, [ci_lower_bound,ci_upper_bound], standard_error = calculate_statistic_and_confidence_intervals(statistic_bootstrapped,np.mean, bootstrap_confidence_level)

            if var=='SE':
                lower_bound = stat_value - var_function(y_bin) 
                upper_bound = stat_value + var_function(y_bin)         
            elif var=='IQR':
                lower_bound = var_function(y_bin,0.25)
                upper_bound = var_function(y_bin,0.75)
            else:
                lower_bound = np.nan
                upper_bound = np.nan          
            
            x_list.append(x_bin)
            stat_list.append(stat_value)
            lower_bound_list.append(lower_bound)
            upper_bound_list.append(upper_bound)
            lower_ci_list.append(ci_lower_bound)
            upper_ci_list.append(ci_upper_bound)  
        
    elif bins is None and bin_size is None:
        # calculate single value for all data (no binning)
         
        is_nan = np.isnan(y)
        y_bin = y[~is_nan]     
            
        if min_count is not None:
            if len(y_bin)<min_count:
                return np.nan,np.nan,np.nan,np.nan,len(y_bin)

        
        n_samples.append(len(y_bin))
        
        if not is_bootstrap:
            stat_value = stat_function(y_bin)
            ci_lower_bound = np.nan
            ci_upper_bound = np.nan
                                                                                                   
        else:
            statistic_bootstrapped = non_parametric_bootstrap(y_bin, stat_function, n_simulations=int(bootstrap_iteration_count))
            stat_value, [lower_bound,upper_bound], standard_error = calculate_statistic_and_confidence_intervals(statistic_bootstrapped,np.mean, bootstrap_confidence_level)

        if var=='SE':
            lower_bound = stat_value - var_function(y_bin) 
            upper_bound = stat_value + var_function(y_bin)         
        elif var=='IQR':
            lower_bound = var_function(y_bin,0.25)
            upper_bound = var_function(y_bin,0.75)
        else:
            lower_bound = np.nan
            upper_bound = np.nan      
                         
        x_list.append(np.nanmean(x))
        stat_list.append(stat_value)
        lower_bound_list.append(lower_bound)
        upper_bound_list.append(upper_bound)
        lower_ci_list.append(ci_lower_bound)
        upper_ci_list.append(ci_upper_bound)  
        
    return np.array(x_list),np.array(stat_list),\
        np.array(lower_bound_list),np.array(upper_bound_list),\
            np.array(lower_ci_list),np.array(upper_ci_list),\
                n_samples

                                                                                                                
## Wrapper function           
def calculate_curves(df,x_columns,y_columns,
                     curve_types,
                     bin_size=None, # specify bin width
                     bins=None, # specify bin edges
                     max_bin_count=200,
                     center_bin=False,
                     min_count=None,
                     is_bootstrap=False, 
                     bootstrap_iteration_count=1000, 
                     bootstrap_confidence_level=0.95, 
                     smoothing='lowess',
                     save_path=None):
    '''
    Calculate summary statistic curves for each predictor (x column) and metric (y column)

    Parameters
    ----------
    df : od.DataFrame
        DataFrame containing predictor and metric columns.
    x_columns : list or str
        Predictor column name or list of names.
    y_columns : list or str
        Metric column name or list of names.
    curve_types : list of str
        Summary statistic curves to calculate
    bin_size : int, float, or None, optional
        Width of each x bin; None allows explicit bins or an unbinned calculation.
        The default is None.
    bins : array, optional
        Explicit x bin edges or centers, depending on center_bin.
        The default is None.           
    max_bin_count : int, optional
        Maximum number of histogram bins when x has many distinct values.
        The default is 200.
    center_bin : bool, optional
        Whether supplied bin values represent centers rather than edges.
        The default is True.
    min_count : int, optional
        Minimum number of nonmissing y values required per bin.
        The default is None.
    is_bootstrap : bool, optional
        Use nonparametric bootstrap intervals instead of SE/IQR bounds.
        The default is False.
    bootstrap_iteration_count : int, optional
        Number of bootstrap resamples per bin.
        The default is 1000.
    bootstrap_confidence_level : float, optional
        Confidence level as a fraction between 0 and 1.
        The default is 0.95.
    smoothing : str, optional
        Smoothing method to apply to summary curve. The default is 'lowess'.
    save_path : str, optional
        Directory for output CSVs; None disables file saving in the inner fit function.
        The default is None.

    Returns
    -------
    None.

    '''
    
    
    if type(curve_types) is not list:
        curve_types = [curve_types]
        
    for x_col in x_columns:
        
        X = df[df[x_col].notna()][x_col].to_numpy()
        
        # update bin size
        x_count = len(set(X))
        if bins is None and bin_size is None:
            # calculate bins
            if x_count > max_bin_count:
                # calculate bins
                counts, x_bins = np.histogram(X,bins= max_bin_count)                
            # else: will use default bin size of 1
            else:
                x_bins=None
        else:
            x_bins = bins 
            
        for y_col in y_columns:
            
            
            y = df[df[y_col].notna()][y_col].to_numpy()
             
            
            for curve_type in curve_types:

                x_array,y_array,\
                    lower_y_array,upper_y_array,\
                        lower_ci_array,upper_ci_array,\
                            n_samples = calculate_statistic_per_bin(X,
                                                                    y,
                                                                    stat=curve_type,
                                                                    bin_size=bin_size,
                                                                    bins=x_bins,
                                                                    center_bin=center_bin,
                                                                    min_count=min_count, 
                                                                    is_bootstrap=is_bootstrap,
                                                                    bootstrap_iteration_count=bootstrap_iteration_count,
                                                                    bootstrap_confidence_level=bootstrap_confidence_level)
  
                if smoothing is not None:
                    
                    try:

                        if smoothing == 'lowess':
                            
                            # Extract smoothed y-values
                            lowess_y = sm.nonparametric.lowess(y_array, x_array, frac=0.3)                           
                            smoothed_x = lowess_y[:, 0]
                            smoothed_y = lowess_y[:, 1]
                            
                            # Extract smoothed y_lwoer and y_upper (IQR) values
                            if not all(np.isnan(upper_y_array)):
                                lowess_upper_y = sm.nonparametric.lowess(upper_y_array, x_array, frac=0.3)
                                lowess_lower_y = sm.nonparametric.lowess(lower_y_array, x_array, frac=0.3)    
                                smoothed_upper_y = lowess_upper_y[:, 1]
                                smoothed_lower_y = lowess_lower_y[:, 1]
                            else:
                                smoothed_upper_y = np.full(len(upper_y_array),np.nan)
                                smoothed_lower_y = np.full(len(upper_y_array),np.nan)               
                            
                            # Extract smoothed CI values
                            if is_bootstrap:
                                if not all(np.isnan(upper_ci_array)):
                                    lowess_upper_ci = sm.nonparametric.lowess(upper_ci_array, x_array, frac=0.3)
                                    lowess_lower_ci = sm.nonparametric.lowess(lower_ci_array, x_array, frac=0.3)    
                                    smoothed_upper_ci = lowess_upper_ci[:, 1]
                                    smoothed_lower_ci = lowess_lower_ci[:, 1]
                                else:
                                    smoothed_upper_ci = np.full(len(upper_ci_array),np.nan)
                                    smoothed_lower_ci = np.full(len(upper_ci_array),np.nan)                
                            else:
                                smoothed_upper_ci = np.full(len(upper_ci_array),np.nan)
                                smoothed_lower_ci = np.full(len(upper_ci_array),np.nan)
                    except:
                        smoothing = None
                    
                # save out 
                if save_path is not None:
                    
                    # set up curve data depending on what's available
                    if 'Harrell-Davis Median' in curve_type:
                        lower_label = 'iqr_lower'
                        upper_label = 'iqr_upper'
                    else:
                        lower_label = 'y_lower'
                        upper_label = 'y_upper'         
                    
                    curve_df = pd.DataFrame(zip(x_array,y_array,lower_y_array,upper_y_array,lower_ci_array,upper_ci_array), 
                                            columns=["x","y",lower_label,upper_label,'ci_lower','ci_upper'])
                    
                    # save smoothed curve data
                    if smoothing is not None:
                        
                        curve_smoothed_df = pd.DataFrame(zip(smoothed_x, smoothed_y, smoothed_lower_y, smoothed_upper_y, smoothed_lower_ci,smoothed_upper_ci), 
                                                         columns=["x","y",lower_label,upper_label,'ci_lower','ci_upper'])
                        
                    # save out
                    curve_file = os.path.join(save_path,f'{x_col}_v_{y_col}_{curve_type}_curve.csv')
                    curve_df.to_csv(curve_file, index=False)
                    
                    if smoothing is not None:
                        curve_smoothed_file = os.path.join(save_path,f'{x_col}_v_{y_col}_{curve_type}_curve_{smoothing}.csv')
                        curve_smoothed_df.to_csv(curve_smoothed_file, index=False)  
                            
#%% Load data
print('Loading data...')
if input_data_file.endswith('csv'):
    data_df = pd.read_csv(input_data_file)
elif input_data_file.endswith('xlsx'):
    data_df = pd.read_excel(input_data_file)
print(f'   ... {len(data_df)} records loaded')

#%% Prepare output path
print(f'Preparing output directory...')
os.makedirs(output_path,exist_ok=True)
print(f'   ... done')

#%% Main script

# Process each group
if groups is not None:
    
    print('Processing groups...') 
    
    if type(groups) is not list:
        groups = [groups]
        
    for group in groups:
        
        print(f'   {group}')
        
        if group_col != 'initiatives':
            # get the group data from group column
            group_data_df = data_df[:].loc[data_df[group_col]==group].copy()
        else:
            group_data_df = data_df[:].loc[data_df[group_col].str.contains(group, na=False)].copy()
            
        print(f'   ... {len(group_data_df)} records')
        
        # set up the group save path
        if save_data or save_stats:
            output_path_group = os.path.join(output_path,group.lower())
            os.makedirs(output_path_group,exist_ok=True)
        else:
            output_path_group = None 
        
        # calculate regression for group
        print(f'   Calculating norm curves') 
        print(f'   ...{len(x_columns)} x variables')
        print(f'   ...{len(y_columns)} y variables')
        group_results = calculate_curves(group_data_df,
                                         x_columns=x_columns,
                                         y_columns=y_columns, 
                                         curve_types=curve_type,
                                         bin_size=bin_size,
                                         center_bin=False,
                                         min_count=1,
                                         is_bootstrap=is_bootstrap, 
                                         bootstrap_iteration_count=bootstrap_iteration_count, 
                                         bootstrap_confidence_level=bootstrap_confidence_level, 
                                         smoothing=smoothing,
                                         save_path=output_path_group)
        print(f'   Done')
    