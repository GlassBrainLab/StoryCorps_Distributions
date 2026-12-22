## Age-conditional centile curves (norm curves)

### Input
The primary input is the interview level data, already filtered to only include contiguous ages with at least 5 records corresponding to each age. 

## Method overview
1. calculate the Harrell-Davis quantiles (5th-95th) for each metric (“calculate_norm_curve.py”)
2. using a cross-validation approach, calculate Weighted Least Squares (WLS) polynomial regression for degrees 1-5, where the regression is fit to the Harrell-Davis quantiles and weighted by the number of samples at each age
3. identify the degree of best fit for each metric using Mean Square Error (MSE)
4. calculate the “final” Weighted Least Squares (WLS) polynomial regression using the degree of best fit for each metric, and use bootstrapping to calculate 95% confidence intervals

## 1. Calculate Harrell-Davis quantiles
### Related script(s)
- calculate_norm_curve.py

To calculate the HD quantile data: For each quantile at each age (age bin with a bin size of 1 year), the HD quantile is calculated. This gives us a single value corresponding to that specific quantile and age bin. The HD quantile is calculated over each age to create time series data. When calculated for multiple quantiles, the result is multiple “curves” of time series data, with each curve corresponding to a quantile. These curves can be further smoothed using LOWESS smoothing, which is nice for plotting, but note that this process does not use the smoothed data for calculating the regressions.

### Specific inputs
- bin_size: Set to “1” for an age bin size of 1 year
- curve_type: Set to a list of all the HD Quantiles to calculate
- is_bootstrap: Set to “True” to get 95% CIs (this will be time-consuming)
- smoothing: Set ‘lowess’ (non-smoothed data is also saved)
- group_set: Set to “Reference”
For bootstrapping, 1000 iterations are used

### Outputs
- Harrell-Davis Quantile CSV files (non-smoothed and smoothed)

Example: “oldest_age_v_adjacent_overlap_adj_sent_div_seg_Harrell-Davis Quantile, 50_curve_lowess.csv”

x: age
y: HD quantile at each age
y_lower: lower IQR (25th) if calculated for 50th quantile; else, nan
y_upper: upper IQR (75th) if calculated for 50th quantile; else, nan
ci_lower: lower bound of 95% CI
ci_upper: upper bound of 95% CI

## 2. Calculate exploratory WLS polynomial regressions
### Related script(s)
- calculate_regressions_at_hd_quantiles.py 

First, calculate the WLS regression for each quantile for polynomial degrees 1-5. A 5-fold cross validation approach is used.

### Specific inputs
- poly_fit_type: This is unused during exploratory regressions; use whatever
- output_path: Where the data are saved out. Set to “exploratory_norm_curves/wls_fit/_data”
- poly_fit_file: This is unused during exploratory regressions; use whatever
- poly_fit_metric: This is unused during exploratory regressions; use whatever
- use_poly_fit_file: Set to “False”
- poly_degrees: This is unused during exploratory regressions; in the exploratory regression phase, fits for degrees 1-5 will be calculated
- ci: Set to “None” or prepare yourself for long computation times
- calculate_peak_age_ci: Set to “False”
- cv_splits: Set to “5” for 5-fold cross-validation

### Outputs
- Cross validation results for WLS regressions CSV files

Example: “oldest_age_v_reason_and_purpose_poly_degree4_q50_cv_fit.csv”

## 3. Evaluate the exploratory regressions for the degree of best fit
### Related script(s)
- explore_polynomial_regression_metrics_summary.py

Run this script on the data saved from the previous step to summarize the evaluation metrics across the different quantiles and degrees. The output of this script includes an Excel spreadsheet, “wls_reg_poly_cv_metrics.xlsx” as well as plots summarizing the different evaluation metrics.

## 4. Calculate best fit WLS polynomial regressions
### Related script(s)
- calculate_regressions_at_hd_quantiles.py

Run this script to evaluate methods of polynomial degree fit. In the current analysis, the "50th" method is used.

### Specific inputs

- poly_fit_type: Set to “50th”, “best”, “unique”, “mean”, or “mean-weighted”
- output_path: Where the data are saved out. 
- poly_fit_file: Set to the location of the “wls_reg_poly_cv_metrics.xlsx” output from the previous step
- poly_fit_metric: Set to “mse” or any other evaluation metric that was calculated
- use_poly_fit_file: Set to “True”. If true, the output from the previous step will be loaded and used to determine the best fit degrees to use
- poly_degrees: This is unused when the use_poly_fit_file is “True”
- ci: Set to “None” or prepare yourself for long computation times (we’ll calculate CIs for the final version)
- cv_splits: Set to None

### Outputs

- WLS regressions CSV files

Examples: 
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_stats.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_xy_fitted.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_xy_line.csv”

## 5. Plot the comparison of the HD quantiles and the WLS regression fits

### Related script(s):
- plot_quantile_charts.py

Plot the HD quantiles and their final WLS regression lines for a visual inspection of the regression fits using each method of defining the best degree.

### Specific inputs

- poly_fit_type: Set to “50th”, “best”, “unique”, “mean”, or “mean-weighted”
- line_data_path: Where the input data are saved out, corresponding to the specified plot_fit_type, f’norm_curves/wls_fit/_data/reference_{poly_fit_type}_degree_wls’
- output_path: Where the output plot PNG files will be saved out, corresponding to the specified plot_fit_type, f’norm_curves/wls_fit/quantile_charts/reference_{plot_fit_type}_degree_wls’
- plot_type: Set to “reference poly quantiles v reference curve”

## 6. Calculate the final WLS polynomial regressions and 95% CIs

### Related script(s):
- calculate_regressions_at_hd_quantiles.py

Re-calculate the WLS regressions using the degree of best fit method that was chosen in previous step, using bootstrapping to calculate 95% CIs. CIs are calculated for the regression lines as well as the age value at the metric min and max. CIs are calculated using bootstrapping with 1,000 iterations.

### Specific inputs

- poly_fit_type: Set to “50th”, “best”, “unique”, “mean”, or “mean-weighted”
- output_path: Where the regression data are saved out. Since this is the “final” fit, set to f’norm_curves/wls_fit/_data’
- poly_fit_file: Set to the location of the “wls_reg_poly_cv_metrics.xlsx” output from the previous step
- poly_fit_metric: Set to “mae” or any other evaluation metric that was calculated
- use_poly_fit_file: Set to “True”. If true, the output from the previous step will be loaded and used to determine the best fit degrees to use
- poly_degrees: This is unused when the use_poly_fit_file is “True”
- ci: Set to “95” (this will be time-consuming)
- calculate_peak_age_ci: Set to “True”
- cv_splits: Set to None

### Outputs

- WLS regressions CSV files

Examples: 
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_stats.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_xy_fitted.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_xy_line.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_ci95.csv”
- “oldest_age_v_reason_and_purpose_poly_degree5_q50_age_at_max_ci95.csv”

## 7. Plot the final WLS polynomial regressions

### Related script(s):
- plot_quantile_charts.py

Plot the HD quantiles and their final WLS regression lines using our best degree fit method. We’ll plot “plain” Reference quantile charts. 

### Specific inputs

- poly_fit_type: Set to “50th”, “best”, “unique”, “mean”, or “mean-weighted”
- line_data_path: Where the regression data are saved out. Since this is the “final” fit, set to f’norm_curves/wls_fit/_data’
- output_path: Where the output plot PNG files will be saved out. Since this is the “final” quantile charts, set to f’norm_curves/wls_fit/quantile_charts
- plot_type: Set to ‘reference only – quantiles’

## 8. Calculate fit for the final WLS polynomial regressions

### Related script(s)
- calculate_regression_equation_fit.py

## 9. Plot the final WLS polynomial regression equations

### Related script(s)
- plot_regression_equations.py

Automated creation of a publication-ready table for each metric giving the equation and fit for each quantile.

## 10. Calculate HD quantiles for group comparisons

### Related script(s)
- calculate_norm_curve.py

At this stage, the HD median and IQR (25 and 75th quantiles) are calculated for the Memory Loss Initiative, Military Voices, and One Small Step groups.

### Specific inputs

- curve_type: Set “Harrell-Davis Quantile, 50” or “Harrell-Davis Median”
- is_bootstrap: Set to “True” to get 95% CIs
- smoothing: Set ‘lowess’ (non-smoothed data is also saved)
- group_set: Set to “Memory Loss Initiative”, “One Small Step”, or “Military Voices Initiative”

To calculate other quantiles (if they do not need 95% CIs):

- curve_type: Set “Harrell-Davis Quantile, 25”, “Harrell-Davis Quantile, 75”
- is_bootstrap: Set to “False”
- smoothing: Set ‘lowess’ (non-smoothed data is also saved)
- group_set: Set to “Memory Loss Initiative”, “One Small Step”, or “Military Voices Initiative”

## 11. Plot HD quantile group comparisons

### Related script(s)
- plot_quantile_charts.py

For group comparisons, plot the Reference quantile regressions and the group HD medians and 95% CIs.

### Specific input:

- poly_fit_type: Set to “50th”, “best”, “unique”, “mean”, or “mean-weighted”
- line_data_path: Where the regression data are saved out. Since this is the “final” fit, set to f’norm_curves/wls_fit/_data’
- output_path: Where the output plot PNG files will be saved out. Since this is the “final” quantile charts, set to f’norm_curves/wls_fit/quantile_charts
- plot_type: Recommendation is to set to one of the pre-set options or make a new pre-set option

## Installation

### Calculations

#### 1. Create a Python environment

```bash
mamba create -n your_environment_name python=3.13.5
mamba activate your_environment_name
```

#### 2. Install packages

```bash
mamba install \
	"statsmodels==0.14.4" \
	"scipy==1.15.3" \
	"seaborn==0.13.2" \
	"pandas==2.2.3" \
	"scikit-learn==1.6.1"
```

### Plotting

#### 1. Create a Python environment

```bash
conda create -n your_environment_name python=
conda activate your_environment_name
```

#### 2. Install packages

```bash
conda install \
	"pandas==1.4.4" \
	"seaborn==0.11.2" \
	"matplotlib==3.7.1" \
	"mycolorpy==1.5.1"
```