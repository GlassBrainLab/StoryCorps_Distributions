# -*- coding: utf-8 -*-
"""
Calculate polynomial regression to fit HD quantile curves

Saves out relevant fit statistics and data that can be reloaded for plotting or 
post-hoc analysis

Workflow summary:
1. Load interview-level predictor and metric data.
2. Select polynomial degrees from earlier CV results, or evaluate candidate degrees.
3. Calculate age-binned curves (e.g., Harrell-Davis quantiles for each requested percentile).
4. Fit polynomial (sample-count-weighted least-squares [WLS]) to quantiles.
    - This fits WLS models to HD quantile estimates rather than the individual 
    samples
5. Optionally bootstrap CIs for fitted curves and peak ages, then export CSV outputs.
There is some redundancy with calculate_norm_curve, because the curves for
HD quantiles are also calculated in this script before the WLS regression is 
fit to them.

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import packages

import sys 
import os 

import numpy as np
import pandas as pd

import statsmodels.formula.api as smf
import statsmodels.api as sm
from scipy import stats
from sklearn.model_selection import KFold

from regression_fit_metrics import * 

np.random.seed(42) # set random seed for stats model

#%% User-defined

poly_fit_type = '50th' # 'mean' across quantiles, 'mean-weighted' across quantiles, 'best' across quantiles, 'unique' to each quantile, or '50th' for best fit at median

if sys.platform == 'win32':
    brainlab_path = 'your_path_here'
elif sys.platform == 'linux':
    brainlab_path = 'your_path_here'
  
# input file with metric data
input_data_file = os.path.join(brainlab_path, 
                               'StoryCorps/experiments/PNAS2026', 
                               'interview_level_data_db_min_5_samples.csv')

# file with cv fit information already calculated
poly_fit_file = os.path.join(brainlab_path, 
                             'StoryCorps/experiments/PNAS2026', 
                             'exploratory_norm_curves',
                             'wls_fit/_data/wls_reg_poly_cv_metrics.xlsx') # None or path to fit data
poly_fit_metric = 'mae'

# output path for data
output_path = os.path.join(brainlab_path, 
                          'StoryCorps/experiments/PNAS2026',
                            'norm_curves/wls_fit/_data')
                            # f'norm_curves/wls_fit/_data/reference_{poly_fit_type}_degree')

curve_type = 'Harrell-Davis Quantile'
save_stats = True # if true, saves out fit statistics for regressions
save_data = True # if true, saves x,y data for regressions
use_poly_fit_file = True # if true, use poly_fit_file for poly degrees if one is given 

quantiles = [0.05,0.1,0.25,0.50,0.75,0.9,0.95] # list of quantiles to calculate, where 0.5 is median 

model_type = 'poly'
maxiter=8000

poly_degrees = None # list degrees of polynomials to calculate, or string of single degree, or None

ci = 95 # 95 or None
ci_n_boot = 1000
calculate_peak_age_ci = True # if true, collect age corresponding to polynomial peak each bootstrap to form peak age CI

cv_splits = None # Number of cross validation splits or None
    
group_col = 'Group' # string of column to group by, or None to include all values
groups = ['Reference'] # list of names of group to plot, or string of single group name, or None to include all values

x_columns = ['oldest_age']
y_columns =[
            'transcript_duration_mins', # 2 duration 
            'nlemmas', # 2 token count 
            'nlemma_types', # 2 type count
            'speech_rate', # 2 rate of speech
            'lemma_mattr', # 2 type toekn ratio
            'statement_length', # 2 proposition complexity
            'lexical_density_tokens_per_statement', # 2 information density            
            'statements_per_word', # 2 efficiency

            'all_connective', # 3 conjunctive cohesion - summary
            'conjunctions', # 3 conjunctive cohesion 
            'coordinating_conjuncts', # 3 conjunctive cohesion 
            'sentence_linking', # 3 conjunctive cohesion
            'pronoun_density', # 3 referential cohesion - pronouns 
            'all_demonstratives', # 3 referential cohesion - demonstratives
            'adjacent_overlap_adj_sent_div_seg', # 3 lexical cohesion - adjectival 
            'adjacent_overlap_all_sent', # 3 local lexical cohesion 
            'repeated_content_and_pronoun_lemmas', # 3 lexical givenness / global coherence
            
            'turn_taking_freq', # 4 turn frequency
            'avg_turn_length', # 4 turn length
            'median_turn_length', # 4 turn length
            'diff_in_avg_turn_length', # 4 turn length difference CHECK IF THIS EXISTS
            'diff_in_med_turn_length',
            'adjacent_overlap_all_para_div_seg', # 4 interpersonal lexical cohesion
            'word2vec_1_all_para', # 4 interpersonal semantic cohesion
            'turn_count',
            
            'lemma_mawim_5', # moving average WIM (Entropy) for lemmas
            'content_mawim_5',  # moving average WIM (Entropy) for content words
            "wim_sent", # WIM (Entropy) for sentences
            "wim_sent_average", # Average WIM per sentence
            "wim_sent_div_seg", # WIM normalized by number of sentences
            "wim_2_all_para", # WIM (Entropy) per 2 turns
            "cw_wim_sent", # WIM (Entropy) for sentences (content words only)
            "cw_wim_sent_average", # Average WIM per sentence (content words only)
            "cw_wim_sent_div_seg", # WIM normalized by number of sentences (content words only)
            "cw_wim_2_all_para", # WIM (Entropy) per 2 turns
            'lemma_mattr_5', # MATTR with 5 word window
            'lemma_mattr_10', # MATTR with 10 word window
            
            'rate_of_understanding', # number of understanding DAs/ total DAs
            'reason_and_purpose'
            ]


#%% Preprocessing
# cross-validation overrides degree selection and output location

if cv_splits is not None:
    use_poly_fit_file = False 
    output_path = output_path.replace('/norm_curves/','/exploratory_norm_curves/')

    poly_degrees = [1,2,3,4,5]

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
        var = 'IQR'
        var_function = lambda x,y: hd(x,y)        
    else:
        raise ValueError("Invalid stat")
    
    x_list=[]
    stat_list=[]
    lower_bound_list=[]
    upper_bound_list=[]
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
                if var=='SE':
                    lower_bound = stat_value - var_function(y_bin) 
                    upper_bound = stat_value + var_function(y_bin)         
                elif var=='IQR':
                    lower_bound = var_function(y_bin,0.25)
                    upper_bound = var_function(y_bin,0.75)
                                                                                                       
            else:
                statistic_bootstrapped = non_parametric_bootstrap(y_bin, stat_function, n_simulations=int(bootstrap_iteration_count))
                stat_value, [lower_bound,upper_bound], standard_error = calculate_statistic_and_confidence_intervals(statistic_bootstrapped,np.mean, bootstrap_confidence_level)
                             
            x_list.append(x_bin)
            stat_list.append(stat_value)
            lower_bound_list.append(lower_bound)
            upper_bound_list.append(upper_bound)            
        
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
            if var=='SE':
                lower_bound = stat_value - var_function(y_bin) 
                upper_bound = stat_value + var_function(y_bin)         
            elif var=='IQR':
                lower_bound = var_function(y_bin,0.25)
                upper_bound = var_function(y_bin,0.75)
                                                                                                   
        else:
            statistic_bootstrapped = non_parametric_bootstrap(y_bin, stat_function, n_simulations=int(bootstrap_iteration_count))
            stat_value, [lower_bound,upper_bound], standard_error = calculate_statistic_and_confidence_intervals(statistic_bootstrapped,np.mean, bootstrap_confidence_level)
                         
        x_list.append(np.nanmean(x))
        stat_list.append(stat_value)
        lower_bound_list.append(lower_bound)
        upper_bound_list.append(upper_bound)
        
    return np.array(x_list),np.array(stat_list),np.array(lower_bound_list),np.array(upper_bound_list),n_samples

                                                                                                                

## Cross validation regression fit
    
def cross_validate_regression(x, y, deg, model_type='poly',maxiter=1000, q=0.5, 
                              curve_type = 'Harrell-Davis Quantile',
                              cv_splits=5,
                              scoring=['pinball_loss','medae','mae','mse','rmse','mape','rsquared'],
                              return_folds=False):
    """
    Evaluate polynomial WLS fits to HD quantiles using shuffled k-fold cross-validation.

    Process: divide dataset into k parts (folds), train the model on k-1 folds,
    test on the remaining fold. Repeat k times, with each fold serving as the 
    test set once. Average the metric across folds.
    
    The model is trained to fit the curve that summarizes the samples (the HD quantile curves).
    The model fit is tested against the individual x and y samples
    
    Parameters
    ----------
    x : array of float
        Array of predictor values (e.g., age).
    y : array of float
        Array of metric values.
    deg : int
        Polynomial degree to fit.
    model_type : str, optional
        Model identifier; the main workflow implements poly.
        The default is 'poly'.
    maxiter : int, optional
        Maximum optimizer iterations passed to model fitting.
        The default is 1000.
    q : float, optional
        Target quantile as a fraction, e.g., 0.5 for the median.
        The default is 0.5.
    curve_type : str, optional
        Name of the empirical quantile estimator.
        The default is 'Harrell-Davis Quantile'.
    cv_splits : int, optional
        Number of shuffled cross-validation folds, or None to fit without CV.
        The default is 5.
    scoring : list of str, optional
        List of error metrics to summarize across validation folds.
        The default is ['pinball_loss', 'medae', 'mae', 'mse', 'rmse', 'mape', 'rsquared'].
    return_folds : bool, optional
        Return individual fold scores in addition to summary statistics.
        The default is False.

    Returns
    -------
    cv_losses_df :pd.DataFrame
        Error scores averaged across folds
    losses_df : pd.DataFrame
        Per-fold error scores

    """    
    kf = KFold(n_splits=cv_splits, shuffle=True, random_state=1)
    losses = []
    for train_idx, val_idx in kf.split(x):
        x_train, x_val = x[train_idx], x[val_idx]
        y_train, y_val = y[train_idx], y[val_idx]
        
        if model_type == 'poly':
            model_results = polynomial_wls_regression(x_train,y_train,deg,
                                                      q=q,
                                                      curve_type = curve_type, 
                                                      maxiter=maxiter,bin_size=1)

        # get values of y at every value of x
        # technically, since we are using a contiguous range of x values, 
        # our model_results.fitted values are the same as the model_results.predict values
        # but we are keeping our use of predict() here for robustness in case that changes
        x_poly_list = [np.ones_like(x_val)]
        for d in np.arange(1,deg+1):
            x_poly_list.append(x_val**d)
        X_poly = np.stack(x_poly_list, axis=1)
        
        y_pred = model_results.predict(X_poly)
        
        fold_losses = {}
        fold_losses['index'] = train_idx
        if 'pinball_loss' in scoring:
            fold_losses['pinball_loss'] = pinball_loss(y_val, y_pred, q)
        if 'medae' in scoring:
            fold_losses['medae'] = median_absolute_error(y_val,y_pred)
        if 'mae' in scoring:
            fold_losses['mae'] = mean_absolute_error(y_val, y_pred)
        if 'mse' in scoring:
            fold_losses['mse'] = mean_squared_error(y_val, y_pred)
        if 'rmse' in scoring:
            fold_losses['rmse'] = root_mean_squared_error(y_val, y_pred)
        if 'mape' in scoring:
            fold_losses['mape'] = mean_absolute_percentage_error(y_val, y_pred)
        if 'rsquared' in scoring:
            fold_losses['rsquared'] = model_results.rsquared
        losses.append(fold_losses)
    
    losses_df = pd.DataFrame(losses) 
    cv_losses_df = losses_df[scoring].describe()
    
    if not return_folds:
        return cv_losses_df
    else:
        return cv_losses_df,losses_df

def add_cv_results_to_stats_dict(stats_dict,cv_results):
    """
    Add cross-validation score means and standard deviations to a dictionary.

    Parameters
    ----------
    stats_dict : dict
        Dictionary updated with extracted model or validation statistics.
    cv_results : pandas.DataFrame
        DataFrame of cross-validation score summaries indexed by mean and std.

    Returns
    -------
    stats_dict : dict
        input statistics with cv_<metric>_mean and cv_<metric>_std entries.

    """    
    cv_columns = cv_results.columns.tolist()
    for col in cv_columns:
        stats_dict[f'cv_{col}_mean'] = cv_results.loc['mean',col]
        stats_dict[f'cv_{col}_std'] = cv_results.loc['std',col]
        
    return stats_dict 

## Regression

def polynomial_wls_regression(X,y,deg,
                              q=0.5,
                              curve_type = 'Harrell-Davis Quantile',
                              bin_size=None,
                              bins=None,
                              max_bin_count=200,
                              center_bin=False,
                              is_bootstrap=False,
                              bootstrap_iteration_count=300,
                              bootstrap_confidence_level=0.95,
                              min_count=None, 
                              maxiter=1000,
                              do_print_summary=False):
    """
    Fit a polynomial weighted-least-squares (WLS) regression model to data
    
    First, the data are summarized with a summary curve (e.g., HD quantile), 
    where summary statistic is calculated for each x bin.
    The WLS model is fit to the curve, where each x value (bin center) is 
    weighted in proportion to its number of samples. 
    The model fits the summary curve, not the individual samples in X and y.
    
    Parameters
    ----------
    X : array of float
        Array of predictor values (e.g., age).
    y : array of float
        Array of metric values.
    deg : int
        Polynomial degree to fit.
    q : float, optional
        Target quantile as a fraction, e.g., 0.5 for the median.
        The default is 0.5.
    curve_type : str, optional
        Name of the empirical quantile estimator.
        The default is 'Harrell-Davis Quantile'.
    bin_size : flat, optional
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
        The default is False.
    is_bootstrap : bool, optional
        Use nonparametric bootstrap intervals instead of SE/IQR bounds.
        The default is False.
    bootstrap_iteration_count : int, optional
        Number of bootstrap resamples per bin.
        The default is 300.
    bootstrap_confidence_level : float, optional
        Confidence level as a fraction between 0 and 1.
        The default is 0.95.
    min_count : int, optional
        Minimum number of nonmissing y values required per bin.
        The default is None.
    maxiter : int, optional
        Maximum optimizer iterations passed to model fitting.
        The default is 1000.
    do_print_summary : bool, optional
        Print the fitted model formula and Statsmodels summary.
        The default is False.

    Returns
    -------
    results : statsmodels.regression.linear_model.RegressionResultsWrapper
        fitted WLS results

    """
    # Uses Harrel Davis quantiles
    if q is not None and curve_type is not None:
        curve_type = f'{curve_type}, {int(q*100)}'
        
    # Bin data
    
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
        
    # Calculate HD quantile
    x_array,y_array,lower_y_array,upper_y_array,n_samples = calculate_statistic_per_bin(X,
                                                                              y,
                                                                              stat=curve_type,
                                                                              bin_size=bin_size,
                                                                              bins=x_bins,
                                                                              center_bin=center_bin,
                                                                              min_count=min_count, 
                                                                              is_bootstrap=is_bootstrap,
                                                                              bootstrap_iteration_count=bootstrap_iteration_count,
                                                                              bootstrap_confidence_level=bootstrap_confidence_level)

    # Fit Weighted-Least Squares model to quantile
    weights = np.array(n_samples)/sum(np.array(n_samples))
    # weights = np.ones((len(x_array),1))
    #

    terms = ' + '.join([f'I(x**{d})' for d in range(2, deg+1)])
    formula = f'y ~ x + {terms}' if deg > 1 else 'y ~ x'

    # make X with n degrees
    x_poly_list = [np.ones_like(x_array)]
    for d in np.arange(1,deg+1):
        x_poly_list.append(x_array**d)
    
    X_poly = np.stack(x_poly_list, axis=1)
    results = sm.WLS(y_array,X_poly,weights=weights).fit(missing='drop',
                                                     max_iter=maxiter,
                                                     p_tol=1e-4)
    
    if do_print_summary:
        print(formula)
        print(results.summary())
        
    return results 

def parse_stats_dict_from_reg_results(results,reg_degree,stats_dict={}):
    """
    Extract polynomial WLS coefficients, p-value, R-squared, and confidence limits.

    Parameters
    ----------
    results : object
        Fitted Statsmodels regression results object.
    reg_degree : int
        Polynomial degree used to extract coefficients.
    stats_dict : dict, optional
        Dictionary updated with extracted model or validation statistics.
        The default is an empty dict

    Returns
    -------
    stats_dict :dict
        Regression statistics and coefficient confidence limits.
        
    """       
    stats_dict['p_value'] = results.pvalues[1]
    stats_dict['rsquared'] = results.rsquared #pseudo r-squared
    stats_dict['intercept'] = results.params[0] 

    conf_int = results.conf_int()
    # process parameters and CIs for each remaining part of formula 
    for formula_index in np.arange(1,reg_degree+1):

        if formula_index==1:
            formula_part_name = 'x'
        else:
            formula_part_name = f'x**{formula_index}'
        stats_dict[f'coefficient {formula_part_name}'] = results.params[formula_index]                 
        stats_dict[f'conf_int_lower {formula_part_name}'] = conf_int[formula_index][0]
        stats_dict[f'conf_int_upper {formula_part_name}'] = conf_int[formula_index][1]                     
           
    return stats_dict

def calculate_regression_with_ci(x,y,deg,model_type='poly',maxiter=1000,
                                 q=0.5,
                                 curve_type = 'Harrell-Davis Quantile',
                                 ci = 95, ci_n_boot = 300,
                                 calculate_peak_age_ci=False,
                                 x_step_size=None, x_grid_size=None, 
                                 save_path=None,save_name=None):
    """
    Fit an WLS regression model to a summary curve and optionally bootstrap prediction bands.
    
    Bootstrap resamples the original x and y observations and refits WLS regression 
    model to the binned summary curve. Peak and minimum ages are estimated 
    from the fitted models.
    
    Parameters
    ----------
    x : array of float
        Array of predictor values (e.g. age).
    y : array of float
        Array of metric values.
    deg : int
        Polynomial degree to fit.
    model_type : str, optional
        Model identifier; the main workflow implements poly.
        The default is 'poly'.
    maxiter : int, optional
        Maximum optimizer iterations passed to model fitting.
        The default is 1000.
    q : float, optional
        Target quantile as a fraction, e.g., 0.5 for the median.
        The default is 0.5.
    curve_type : str, optional
        Name of the empirical quantile estimator.
        The default is 'Harrell-Davis Quantile'.
    ci : int or float, optional
        Bootstrap confidence level as a percentage, or None to skip bootstrap intervals.
        The default is 95.
    ci_n_boot : int, optional
        Number of bootstrap model refits used for confidence intervals.
        The default is 300.
    calculate_peak_age_ci : bool, optional
        Also calculate bootstrap intervals for the ages at peaks in fitted model
        The default is False.
    x_step_size : object, optional
        Spacing between x values used to evaluate fitted predictions.
        The default is None.
    x_grid_size : object, optional
        Approximate number of steps in the prediction grid if x_step_size is None.
        The default is None.
    save_path : str, optional
        Directory for output CSVs; None disables file saving in the inner fit function.
        The default is None.
    save_name : str, optional
        Filename prefix for fitted data, line predictions, statistics, and CI files.
        The default is None.

    Returns
    -------
    stats_dict : dict
        Fitted model statistics

    """    
    if model_type == 'poly':
        model_results = polynomial_wls_regression(x,y,deg,
                                                  curve_type=curve_type, 
                                                  maxiter=maxiter,q=q,bin_size=1,
                                                  center_bin=False)

    
    # calculate residuals
    # remember that at this point, x and y are the raw data, but the model results are based on the HD quantile
    # if the min age is 18 and the max age is 103, then the wls regression is calculated using the binned age data
    # where first bin is centered on 18.5 and last bin is on 102.5; the center of the bins form the x values for the
    # wls regression fit
    y_fit = model_results.fittedvalues 
    y_residuals = model_results.resid
    x_original = model_results.model.exog[:,1]
    y_original = model_results.model.endog
    
    # set up x values to predict
    x_min = min(x)
    x_max = max(x)
    if x_step_size is not None:
        x_step = x_step_size
    elif x_grid_size is not None:
        x_step = np.round((x_max-x_min)/x_grid_size,2)
    else:
        x_step = np.round((x_max-x_min)/100,2) 
    x_grid = np.arange(min(x),max(x)+x_step,x_step)
    
    x_poly_list = [np.ones_like(x_grid)]
    for d in np.arange(1,deg+1):
        x_poly_list.append(x_grid**d)
    
    X_poly = np.stack(x_poly_list, axis=1)
    
    
    # predict y
    # get values of y at every value of x
    # technically, since we are using a contiguous range of x values, 
    # our model_results.fitted values are the same as the model_results.predict values
    # but we are keeping our use of predict() here for robustness in case that changes
    y_pred = model_results.predict(X_poly)
    
    
    # calculate confidence intervals using bootstrapping
    if ci is not None:
        
        ages_at_max_y = np.zeros((int(ci_n_boot),1))
        ages_at_min_y = np.zeros((int(ci_n_boot),1))
        y_boot_preds = np.zeros((int(ci_n_boot),len(x_grid)))
        rng = np.random.default_rng(123)
        for i in range(int(ci_n_boot)):
            idx = rng.integers(0, len(x), size=len(x))
            
            # fit model to bootstrap samples
            if model_type == 'poly':
                boot_results = polynomial_wls_regression(x[idx],y[idx],deg,maxiter=maxiter,q=q,
                                                          curve_type=curve_type, 
                                                          bin_size=1)
                
            # predict y using bootstrap model
            y_boot_preds[i] = boot_results.predict(X_poly)
            
            # get age at max (peak)
            y_max = np.max(y_boot_preds[i])
            idx_max = np.argmax(y_boot_preds[i])
            ages_at_max_y[i,0] = x_grid[idx_max]
            
            # get age at min
            y_min = np.min(y_boot_preds[i])
            idx_min = np.argmin(y_boot_preds[i])
            ages_at_min_y[i,0] = x_grid[idx_min]

        alpha = (100 - ci) / 2
        ci_lower = np.percentile(y_boot_preds, alpha, axis=0)
        ci_upper = np.percentile(y_boot_preds, 100 - alpha, axis=0)        

        # calculate peak age ci
        if calculate_peak_age_ci:
            age_at_max_y_lower = np.percentile(ages_at_max_y, alpha, axis=0)
            age_at_max_y_upper = np.percentile(ages_at_max_y, 100 - alpha, axis=0)      
            age_at_min_y_lower = np.percentile(ages_at_min_y, alpha, axis=0)
            age_at_min_y_upper = np.percentile(ages_at_min_y, 100 - alpha, axis=0)          
     
    stats_dict = parse_stats_dict_from_reg_results(model_results,reg_degree=deg) 
    
    # save out 
    if save_path is not None:
        
        if save_name is not None:
            
            print(f'   ... saving {save_name} files')
            
            xy_fitted_file = os.path.join(save_path,save_name+'_xy_fitted.csv')
            xy_line_file = os.path.join(save_path,save_name+'_xy_line.csv')
            stats_file = os.path.join(save_path,save_name+'_stats.csv')
        else:
            xy_fitted_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_xy_fitted.csv')
            xy_line_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_xy_line.csv')
            stats_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_stats.csv')
        
        # save stats
        stats_df = pd.DataFrame.from_dict(stats_dict, orient="index")
        stats_df.to_csv(stats_file)
        
        # save x and y fitted
        xy_fit_df = pd.DataFrame(zip(x_original,y_original,y_fit,y_residuals), columns=["x","y","y_fitted","y_residuals"])
        xy_fit_df.to_csv(xy_fitted_file, index=False)
        
        # save x and y for line equation
        xy_line_df = pd.DataFrame(zip(x_grid,y_pred), columns=["x", "y"])
        xy_line_df.to_csv(xy_line_file, index=False)
        
        if ci is not None:

            if save_name is not None:
                ci_file = os.path.join(save_path,save_name+f'_ci{ci}.csv')
            else:
                ci_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_ci{ci}.csv')
            
            # save ci data
            ci_df = pd.DataFrame(zip(x_grid, ci_lower,ci_upper), columns=["x","ci_lower", "ci_upper"])
            ci_df.to_csv(ci_file, index=False)
    
            if calculate_peak_age_ci:    
                
                # age at max
                if save_name is not None:
                    ci_file = os.path.join(save_path,save_name+f'_age_at_max_ci{ci}.csv')
                else:
                    ci_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_age_at_max_ci{ci}.csv')  
                # save ci data
                ci_df = pd.DataFrame(zip(age_at_max_y_lower,age_at_max_y_upper), columns=["ci_lower", "ci_upper"])
                ci_df.to_csv(ci_file, index=False)    
                
                # age at min
                if save_name is not None:
                    ci_file = os.path.join(save_path,save_name+f'_age_at_min_ci{ci}.csv')
                else:
                    ci_file = os.path.join(save_path,f'{model_type}_degree{deg}_q{int(q*100)}_age_at_min_ci{ci}.csv')  
                
                ci_df = pd.DataFrame(zip(age_at_min_y_lower,age_at_min_y_upper), columns=["ci_lower", "ci_upper"])
                ci_df.to_csv(ci_file, index=False)       
                
    return stats_dict

## Regression wrapper for dataframe input

def calculate_regressions(df,x_columns,y_columns, 
                         model_type = 'poly',
                         degrees = [1],
                         quantiles = [0.5],
                         maxiter=1000,
                         ci = None,
                         ci_n_boot = 500,
                         x_grid_size=None,
                         x_step_size=None,
                         cv_splits = None,
                         save_path = None):
    """
    Run polynomial regression procedure for each predictor (x column) and metric (y column)
    across polynomial degrees for different quantiles

    Parameters
    ----------
    df : od.DataFrame
        DataFrame containing predictor and metric columns.
    x_columns : list or str
        Predictor column name or list of names.
    y_columns : list or str
        Metric column name or list of names.
    model_type : str, optional
        Model identifier; the main workflow implements poly.
        The default is 'poly'.
    degrees : list, str, or dict, optional
        Polynomial degree(s), or nested dictionary mapping predictor/metric/quantile to degree.
        The default is [1].
    quantiles : list, optional
        Quantile fractions for which to fit models.
        The default is [0.5].
    maxiter : int, optional
        Maximum optimizer iterations passed to model fitting.
        The default is 1000.
    ci : float, optional
        Bootstrap confidence level as a percentage (e.g., "95"). Use None to skip bootstrap intervals.
        The default is None.
    ci_n_boot : int, optional
        Number of bootstrap model refits used for confidence intervals.
        The default is 500.
    x_grid_size : object, optional
        Approximate number of steps in the prediction grid if x_step_size is None.
        The default is None.
    x_step_size : object, optional
        Spacing between x values used to evaluate fitted predictions.
        The default is None.
    cv_splits : int, optional
        Number of shuffled cross-validation folds, or None to fit without CV.
        The default is None.
    save_path : str, optional
        Directory for output CSVs; None disables file saving in the inner fit function.
        The default is None.

    Returns
    -------
    results : list of dict
        Regression statistics dictionaries or cross-validation summary 

    """    
    if type(x_columns) is not list:
        x_columns = [x_columns]
    if type(y_columns) is not list:
        y_columns = [y_columns]
    
    
    if type(degrees) is dict:
        use_degrees_dict=True
        degrees_dict = degrees.copy()
    else:
        use_degrees_dict= False 
        
    if type(degrees) is int:
        degrees = [degrees] 
        
    results = []
    for x_col in x_columns:
        
        x = df[df[x_col].notna()][x_col].to_numpy()
        
        for y_col in y_columns:
            
            y = df[df[y_col].notna()][y_col].to_numpy()
            
            for q in quantiles:
                
                if use_degrees_dict:
                    degrees = degrees_dict[x_col][y_col][q]
                    if type(degrees) is not list:
                        degrees = [degrees]
                
                for deg in degrees:
                    
                    save_name = f'{x_col}_v_{y_col}_{model_type}_degree{deg}_q{int(q*100)}'
                    
                    if cv_splits is not None:
                        
                        save_name = save_name + '_cv_fit.csv'
                        model_results = cross_validate_regression(x, y,deg=deg,
                                                                  q=q,
                                                                  model_type = model_type,
                                                                  maxiter=maxiter,  
                                                                  curve_type=curve_type,
                                                                  cv_splits = cv_splits
                                                                  ) 
                        
                        model_results.to_csv(os.path.join(save_path,save_name),index=True)
                        
                        
                        
                    
                    else:
                        
                        
                        model_results = calculate_regression_with_ci(x,y,deg,
                                                                     q=q,
                                                                     model_type=model_type,
                                                                     maxiter=maxiter,
                                                                     curve_type=curve_type,
                                                                     ci = ci, 
                                                                     ci_n_boot = ci_n_boot,
                                                                     calculate_peak_age_ci=calculate_peak_age_ci,
                                                                     x_step_size=x_step_size, 
                                                                     x_grid_size=x_grid_size, 
                                                                     save_path=save_path,
                                                                     save_name=save_name)
                                        
                    results.append(model_results) 
            
    return results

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

#%% Load poly fit file
# choose polynomial degrees from previous CV results
if use_poly_fit_file:
    
    poly_fit_df = pd.read_excel(poly_fit_file) 
    poly_fit_df.set_index('metric',inplace=True)
    poly_degrees = {}
    poly_degrees_dict_list = []
    for x_col in x_columns:
        if x_col not in poly_degrees.keys():
            poly_degrees[x_col] = {}
        for y_col in y_columns:

            if y_col not in poly_degrees[x_col].keys():
                poly_degrees[x_col][y_col] = {}    
                
            if poly_fit_type == 'unique':

                for q in quantiles:
                    
                    is_cv_metric = poly_fit_df['CV Metric']==poly_fit_metric
                    is_quantile = poly_fit_df['Quantile'] == int(q*100)
                    
                    best_poly_fit_df = poly_fit_df[['1','2','3','4','5']].loc[is_cv_metric & is_quantile].idxmin(axis=1)   
                    
                    reg_degree = best_poly_fit_df.loc[y_col]
                    poly_degrees[x_col][y_col][q] = int(reg_degree)
                    poly_degrees_dict = {'x':x_col,'y':y_col,'q':q,'degree':reg_degree}
                    poly_degrees_dict_list.append(poly_degrees_dict)

            elif poly_fit_type == '50th':
                
                is_cv_metric = poly_fit_df['CV Metric']==poly_fit_metric
                is_quantile = poly_fit_df['Quantile'] == 50
                
                best_poly_fit_df = poly_fit_df[['1','2','3','4','5']].loc[is_cv_metric & is_quantile].idxmin(axis=1)   
                
                reg_degree = best_poly_fit_df.loc[y_col]
                
                for q in quantiles:
                    poly_degrees[x_col][y_col][q] = int(reg_degree)    
                    poly_degrees_dict = {'x':x_col,'y':y_col,'q':q,'degree':reg_degree}
                    poly_degrees_dict_list.append(poly_degrees_dict)
                    
            elif poly_fit_type == 'best':
                
                is_cv_metric = poly_fit_df['CV Metric']==poly_fit_metric
                is_metric = poly_fit_df.index==y_col
                
                best_poly_fit_df = poly_fit_df[['1','2','3','4','5']].loc[is_cv_metric & is_metric].idxmin(axis=1)   
                min_poly_fit_df = poly_fit_df[['1','2','3','4','5']].loc[is_cv_metric & is_metric].min(axis=1)   
                
                min_poly_fit_df=min_poly_fit_df.to_frame()
                min_poly_fit_df.reset_index(inplace=True)
                reg_degree_index = min_poly_fit_df[0].idxmin()
                
                best_poly_fit_df=best_poly_fit_df.to_frame()
                best_poly_fit_df.reset_index(inplace=True)
                reg_degree = best_poly_fit_df.loc[reg_degree_index,0]
                
                for q in quantiles:
                    poly_degrees[x_col][y_col][q] = int(reg_degree)    
                    poly_degrees_dict = {'x':x_col,'y':y_col,'q':q,'degree':reg_degree}
                    poly_degrees_dict_list.append(poly_degrees_dict)
                
            elif poly_fit_type == 'mean':

                is_cv_metric = poly_fit_df['CV Metric']==poly_fit_metric
                
                best_poly_fit_df = poly_fit_df.loc[is_cv_metric].groupby('metric',as_index=True).mean(numeric_only=True)
                best_poly_fit_df = best_poly_fit_df[['1','2','3','4','5']].idxmin(axis=1)   
                
                reg_degree = best_poly_fit_df.loc[y_col]
                
                for q in quantiles:
                    poly_degrees[x_col][y_col][q] = int(reg_degree)                    
                    poly_degrees_dict = {'x':x_col,'y':y_col,'q':q,'degree':reg_degree}
                    poly_degrees_dict_list.append(poly_degrees_dict)
                    
            elif poly_fit_type == 'mean-weighted':
                
                # set up weights
                weights = [1-abs(1-q) if q>=0.50 else 1-abs(0.5-q) for q in quantiles]
                weights_normed = weights / np.sum(weights)
                
                # calculate weighted values
                poly_fit_list = []
                for q_index,q in enumerate(quantiles):
                    is_quantile = poly_fit_df['Quantile'] == int(q*100)
                    
                    q_df = poly_fit_df[:].loc[is_quantile].copy()
                    
                    q_df[['1','2','3','4','5']] = q_df[['1','2','3','4','5']].copy() * weights_normed[q_index]
                    
                    poly_fit_list.append(q_df)
                
                poly_fit_df_weighted = pd.concat(poly_fit_list)
                
                is_cv_metric = poly_fit_df_weighted['CV Metric']==poly_fit_metric
                
                best_poly_fit_df = poly_fit_df_weighted.loc[is_cv_metric].groupby('metric',as_index=True).mean(numeric_only=True)
                best_poly_fit_df = best_poly_fit_df[['1','2','3','4','5']].idxmin(axis=1)   
                
                reg_degree = best_poly_fit_df.loc[y_col]
                
                for q in quantiles:
                    poly_degrees[x_col][y_col][q] = int(reg_degree)         
                    poly_degrees_dict = {'x':x_col,'y':y_col,'q':q,'degree':reg_degree}
                    poly_degrees_dict_list.append(poly_degrees_dict)

    poly_degrees_df = pd.DataFrame(poly_degrees_dict_list)
    poly_degrees_df.to_csv(os.path.join(output_path,f'wls_poly_fit_{poly_fit_metric}_{poly_fit_type}.csv'),index=False)      


#%% Main script

# Process each group

all_results = []

if groups is not None:
    
    print('Processing groups...') 
    
    if type(groups) is not list:
        groups = [groups]
        
    for group in groups:
        
        print(f'   {group}')
        
        # get the group data
        group_data_df = data_df[:].loc[data_df[group_col]==group].copy()
        print(f'   ... {len(group_data_df)} records')
        
        # set up the group save path
        if save_data or save_stats:
            
            if not output_path.endswith('degree'):
                output_path_group = os.path.join(output_path,group.lower())
            else:
                output_path_group = output_path 
                
            os.makedirs(output_path_group,exist_ok=True)
        else:
            output_path_group = None 
        
        # calculate regression for group
        print(f'   Calculating regressions') 
        print(f'   ...{len(x_columns)} x variables')
        print(f'   ...{len(y_columns)} y variables')
        group_results = calculate_regressions(group_data_df,
                                             x_columns=x_columns,
                                             y_columns=y_columns, 
                                             model_type = model_type,
                                             degrees = poly_degrees,
                                             quantiles = quantiles,
                                             maxiter=maxiter,
                                             ci = ci, ci_n_boot = ci_n_boot, 
                                             x_grid_size=None, x_step_size=1,
                                             cv_splits = cv_splits,
                                             save_path = output_path_group)
        
        all_results.extend(group_results)
        print(f'   Done with group')
        if save_data or save_stats:
            print(f'      ... outputs saved to: {output_path_group}')
    
