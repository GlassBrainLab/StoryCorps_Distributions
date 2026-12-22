# -*- coding: utf-8 -*-
"""
Metrics for calculating regression fit

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Packages

import numpy as np

#%% FUNCTIONS - Regression Fit

def pinball_loss(y_true, y_pred, q):
    ''' 
    (quantile loss)
    Quantile loss targets specific percentiles of the target distribution, enabling predictions beyond the mean, such as the median or 90th percentile. It’s ideal for asymmetric error costs or constructing predictive intervals.
    When q=0.5, it mimics median regression
    https://joyoshish.github.io/blog/2025/ds010-heartofml-regression4/#28-median-absolute-error-medae
    '''
    errors = y_true - y_pred
    return np.mean(np.where(errors >= 0, q * errors, (q - 1) * errors))

def median_absolute_error(y_true,y_pred):
    ''' 
    MedAE uses the median of absolute errors, offering extreme robustness to outliers compared to MAE or RMSE.
    https://joyoshish.github.io/blog/2025/ds010-heartofml-regression4/#28-median-absolute-error-medae
    '''
    errors = abs(y_true - y_pred)
    
    return np.median(errors) 

def mean_absolute_error(y_true,y_pred):
    ''' 
    Mean Absolute Error measures the average absolute difference between actual and predicted values. It treats all errors equally, regardless of their direction and provides results in the same unit as the target variable, making it easy to interpret.
    https://www.geeksforgeeks.org/machine-learning/regression-metrics/
    '''
    errors = abs(y_true - y_pred)
    
    return np.mean(errors)

def mean_squared_error(y_true,y_pred):
    ''' 
    Mean Squared Error calculates the average of squared differences between actual and predicted values. By squaring errors, it penalizes larger mistakes more strongly, making it sensitive to outliers.
    https://www.geeksforgeeks.org/machine-learning/regression-metrics/
    '''
    errors = (y_true-y_pred)**2 
    
    return np.mean(errors)

def root_mean_squared_error(y_true,y_pred):
    ''' 
    Root Mean Squared Error is the square root of MSE. It maintains the strong penalty for large errors while converting the result back to the original unit of the target variable, improving interpretability.
    https://www.geeksforgeeks.org/machine-learning/regression-metrics/
    '''

    return np.sqrt(mean_squared_error(y_true,y_pred))

def mean_absolute_percentage_error(y_true,y_pred):
    '''
    Mean Absolute Percentage Error expresses prediction error as a percentage of the actual values. It is intuitive and scale-independent but becomes unreliable when actual values are close to zero.
    https://www.geeksforgeeks.org/machine-learning/regression-metrics/
    '''
    errors = np.abs((y_true-y_pred)/y_true)
    
    return 100*np.mean(errors)

