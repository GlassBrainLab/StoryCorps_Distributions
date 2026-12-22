# -*- coding: utf-8 -*-
"""
Calculate fit for WLS regression polynomial

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% IMPORT PACKAGES

import os
import glob
import pandas as pd
import matplotlib.pyplot as plt 

from regression_fit_metrics import *

#%% SETUP INPUT/OUTPUT

poly_file_path = r'your_path_here\norm_curves\wls_fit\_data\reference'

output_path = r'your_path_here\norm_curves\wls_fit\_data'

metrics = ['MAE']

plot_fit = True 

#%% LOAD DATA

poly_files = glob.glob(os.path.join(poly_file_path,'*_xy_fitted.csv'))

#%% CALCULATE MSE

plt.close('all')

fit_metric_dict_list=[]
for file in poly_files:
    
    measure = file.split('oldest_age_v_')[1].split('_poly_degree')[0]
    quantile = int(file.split('_q')[1].split('_xy_fitted.csv')[0])
    
    df = pd.read_csv(file)
    
    x = df['x'].to_numpy()
    y_true = df['y'].to_numpy()
    y_pred = df['y_fitted'].to_numpy()
    
    for metric in metrics:
        
        if metric == 'MAE':
            fit_metric = mean_absolute_error(y_true,y_pred)
        else:
            continue
     
        # store result in list of dicts
        fit_metric_dict_list.append( 
            {'measure':measure, 
             'quantile':quantile,
             f'{metric}':fit_metric})

        if plot_fit:
            fig = plt.figure(num=f'{measure} {metric}')
            plt.scatter(x,y_true,label=f'{quantile}% data')
            plt.plot(x,y_pred,label=f'{quantile}% fit ({metric}={fit_metric.round(3)})')
            
fit_metric_df = pd.DataFrame(fit_metric_dict_list)
fit_metric_df.sort_values(by=['measure','quantile'],inplace=True)

#%% Save out

for metric in metrics:
    outfile = os.path.join(output_path, 
                           f'wls_poly_fit_{metric.lower()}.csv')
    fit_metric_df[['measure','quantile',metric]].to_csv(outfile)
    
#%% Save out plots
if plot_fit:
    for measure in fit_metric_df.measure.unique():
        for metric in metrics:
            fig = plt.figure(num=f'{measure} {metric}')
            plt.legend()
            plt.title(f'{measure} {metric}')
            plt.tight_layout()
            plt.show()
            
            plt.savefig(os.path.join(output_path,metric,f'oldest_age_v_{measure}_{metric}.png'))




