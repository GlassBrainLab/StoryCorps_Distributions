# -*- coding: utf-8 -*-
"""
Script to aggregate the rsquared values across different degree polynomials to
help decide the best model for each feature

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% import

import pandas as pd
import glob
import os
import numpy as np
import sys 

from matplotlib import pyplot as plt
import seaborn as sns

#%% user-defined


if sys.platform == 'win32':
    brainlab_path = 'your_path_here'
elif sys.platform == 'linux':
    brainlab_path = 'your_path_here'
  
  
input_dir = os.path.join(brainlab_path, 
    'StoryCorps/experiments/PNAS2026/exploratory_norm_curves/wls_fit/_data')
output_dir = os.path.join(brainlab_path, 
    'StoryCorps/experiments/PNAS2026/exploratory_norm_curves/wls_fit/_data')
output_dir_plots = os.path.join(brainlab_path, 
    'StoryCorps/experiments/PNAS2026/exploratory_norm_curves/wls_fit/eval_figures')

output_file = 'wls_reg_poly_cv_metrics.xlsx'

cv_scoring_metrics =['mse','rmse','mae','rsquared'] # options: pinball_loss','medae','mae','mse','rmse','mape','rsquared' 

quantiles = [0.05,0.1,0.25,0.50,0.75,0.9,0.95] # list of quantiles to include, where 0.5 is median 

# plot once for all scores, and again for just degrees 2-4 for closer inspection
degree_sets = [(1,5)]#,(1,4)]

use_degree_color_dict=False 
use_quantile_color_dict=True 

group = 'Reference'

#%% constants

degree_color_dict = {
    1: 'red', 
    2: 'green',
    3: 'blue', 
    4: 'black',
    5: 'gray'
    }

q_color_dict = {
    5: '#17becf', 
    10:  '#7f7f7f',
    25: '#8c564b', 
    50: 'black',
    75: '#9467bd',
    90: '#e377c2',
    95: '#bcbd22'}

if output_file.startswith('quant_reg'):
    cv_metric_dict = { 
        'pinball_loss':'Pinball (Quantile) Loss', 
        'medae': 'Median Absolute Error', 
        'mae': 'Mean Absolute Error', 
        'mse': 'Mean Squared Error', 
        'rmse': 'Root Mean Squared Error', 
        'mape': 'Mean Absolute Percent Error', 
        'rsquared': 'Psuedo R-squared'
        }
else:
    cv_metric_dict = { 
        'pinball_loss':'Pinball (Quantile) Loss', 
        'medae': 'Median Absolute Error', 
        'mae': 'Mean Absolute Error', 
        'mse': 'Mean Squared Error', 
        'rmse': 'Root Mean Squared Error', 
        'mape': 'Mean Absolute Percent Error', 
        'rsquared': 'R-squared'
        }    
#%% get all available data files

group_folder = group.lower()
data_file_path = os.path.join(input_dir,group_folder,'*poly_degree*_q*_cv_fit.csv')
data_files = glob.glob(data_file_path,recursive=True)

if len(data_files)<1:
    print(f'No files found at:\n   {data_file_path}')
    exit()
print(f'Found {len(data_files)} files to process')

#%% processing

results_dict = {}

for file in data_files:
    
    # load the file
    if file.endswith('xlsx'):
        df = pd.read_excel(file)
    elif file.endswith('csv'):
        df = pd.read_csv(file)
    data_columns = df.columns.to_list()
    if 'Unnamed' in data_columns[0]:
        data_columns[0]='metrics'
    df.columns = data_columns
    df.set_index('metrics',inplace=True)
    df = df[:].loc[['mean','std']]
    
    # parse the file name, to get degree and quantile and metric
    file_name_split1 = os.path.basename(file).split('_')
    reg_degrees = str([int(text.replace('degree','')) for text in file_name_split1 if text.startswith('degree')][0])
    reg_q = [int(text.replace('q','')) for text in file_name_split1 if text.startswith('q')][0]
    file_name_split2 = os.path.basename(file).split('oldest_age_v_')[-1]
    metric = file_name_split2.split('_poly')[0]
    
    if float(reg_q)/100 not in quantiles:
        continue 
    
    if reg_degrees == '':
        reg_degrees = '1'
    
    if reg_q not in results_dict.keys():
        results_dict[reg_q] = {}
        
    for scoring_metric in cv_scoring_metrics:
        
        score_mean = df.loc['mean',scoring_metric]
        score_std = df.loc['std',scoring_metric]
        
        if group not in results_dict[reg_q].keys():
            results_dict[reg_q][group] = {}
        if scoring_metric not in results_dict[reg_q][group].keys():
            results_dict[reg_q][group][scoring_metric] = {}
            results_dict[reg_q][group][scoring_metric]['mean'] = {}
            results_dict[reg_q][group][scoring_metric]['std'] = {}
        if metric not in results_dict[reg_q][group][scoring_metric]['mean'].keys():
            results_dict[reg_q][group][scoring_metric]['mean'][metric] = {}
        if metric not in results_dict[reg_q][group][scoring_metric]['std'].keys():
            results_dict[reg_q][group][scoring_metric]['std'][metric] = {}
            
        results_dict[reg_q][group][scoring_metric]['mean'][metric][reg_degrees]= score_mean
        results_dict[reg_q][group][scoring_metric]['std'][metric][reg_degrees]= score_std

#%% format into dataframe
results_df_list=[]
std_df_list=[]

for q in results_dict.keys():
    
    for group in results_dict[q].keys():  
        
        for scoring_metric in results_dict[q][group].keys():
            
            # get mean data
            group_results_dict = results_dict[q][group][scoring_metric]['mean']
            group_results_df = pd.DataFrame.from_dict(group_results_dict, 
                                                orient='index')
            
            group_results_df['Quantile'] = str(q)
            group_results_df['Group'] = group
            group_results_df['CV Metric'] = scoring_metric
            results_df_list.append(group_results_df)
            
            # get std data
            group_std_dict = results_dict[q][group][scoring_metric]['std']
            group_std_df = pd.DataFrame.from_dict(group_std_dict, 
                                                orient='index')
            
            group_std_df['Quantile'] = str(q)
            group_std_df['Group'] = group
            group_std_df['CV Metric'] = scoring_metric
            std_df_list.append(group_std_df)        

results_df = pd.concat(results_df_list)
std_df = pd.concat(std_df_list)    

#%% save out scoring results 

column_names = results_df.columns.tolist()
column_names.sort()
results_df = results_df[column_names]
std_df = std_df[column_names]

degree_columns = [col for col in results_df.columns.tolist() if col not in ['Quantile','Group','CV Metric']]
results_df.reset_index(inplace=True,drop=False)
results_df.rename(columns={'index':'metric'},inplace=True)
std_df.reset_index(inplace=True,drop=False)
std_df.rename(columns={'index':'metric'},inplace=True)

scoring_metric_file = os.path.join(output_dir,output_file)
with pd.ExcelWriter(scoring_metric_file) as writer:
    results_df.to_excel(writer, sheet_name="cv_mean",index=False)
    std_df.to_excel(writer, sheet_name="cv_std",index=False)

print(f'Saved results for {scoring_metric} to {output_dir}\n  {output_file}')

#%% melt dataframes for seaborn plotting


results_df_melted = results_df.melt(id_vars=['metric','Group','CV Metric','Quantile'],
                                    value_vars=degree_columns,
                                    var_name='degree',
                                    value_name='mean')

std_df_melted = std_df.melt(id_vars=['metric','Group','CV Metric','Quantile'],
                                    value_vars=degree_columns,
                                    var_name='degree',
                                    value_name='std')
final_df = pd.merge(results_df_melted,std_df_melted,on=['metric', 
                                                        'Group',
                                                        'CV Metric',
                                                        'Quantile',
                                                        'degree'])

final_df['degree'] = final_df['degree'].astype(int)
final_df['Quantile'] = final_df['Quantile'].astype(int)

#%% point plot

for degree_min,degree_max in degree_sets:
    
    is_degree = (final_df['degree']>=degree_min) & (final_df['degree']<=degree_max)
    
    for scoring_metric in cv_scoring_metrics:
        
        is_scoring_metric = final_df['CV Metric'] == scoring_metric
        
        language_metrics = final_df['metric'].unique().tolist()
        
        # make subplot grid
        if len(language_metrics)>4:
            row_count = int(np.floor(np.sqrt(len(language_metrics))))
            col_count = int(np.ceil(len(language_metrics)/row_count))
            if row_count*col_count<len(language_metrics):
                print('problem')
                
        fig,axes = plt.subplots(row_count,col_count, figsize=(col_count*5,row_count*5),constrained_layout=True)
        
        for ax_index,ax in enumerate(axes.flat):
            
            if ax_index+1>len(language_metrics):
                continue
            
            metric = language_metrics[ax_index]
            is_metric = final_df['metric'] == metric 
            
            metric_data = final_df[:].loc[is_scoring_metric & is_metric & is_degree].copy()
            
            if not use_quantile_color_dict:
                sns.pointplot(metric_data,x='degree',y='mean',hue='Quantile',ax=ax) 
            else:
                sns.pointplot(metric_data,x='degree',y='mean',hue='Quantile',palette=q_color_dict,ax=ax) 
            ax.set_title(metric,fontsize=10)
            
            ymin = metric_data['mean'].min()
            ymax = metric_data['mean'].max()
            for q in quantiles:
                is_quantile = metric_data['Quantile'] == int(q*100)

                if 'rsquared' not in scoring_metric:
                    idx_best = metric_data.loc[is_quantile,'mean'].idxmin()
                else:
                    idx_best = metric_data.loc[is_quantile,'mean'].idxmax()
                degree_best = metric_data.loc[idx_best,'degree']
                if not use_degree_color_dict:
                    ax.vlines(degree_best-1, ymin,ymax, 
                                            colors='r',linestyles='dashed')
                else:
                    ax.vlines(degree_best-1, ymin,ymax, 
                                            colors=degree_color_dict[degree_best], 
                                            linestyles='dashed')
                
        plt.suptitle(cv_metric_dict[scoring_metric],fontsize=10)
        plt.tight_layout(pad=2.0)
        
        plt.savefig(os.path.join(output_dir_plots,f'wls_poly{degree_min}-{degree_max}_cv_{scoring_metric}.png'))
        plt.close(fig)
        
#%% heat maps

for degree_min,degree_max in degree_sets:
    
    is_degree = (final_df['degree']>=degree_min) & (final_df['degree']<=degree_max)
    
    for language_metric in final_df['metric'].unique().tolist():
        
        is_metric = final_df['metric'] == language_metric
        
        fig,axes=plt.subplots(len(cv_scoring_metrics),1,figsize=(10,14),constrained_layout=True)
        
        if len(cv_scoring_metrics)==1:
            axes=[axes]
            
            
        for ax_index,ax in enumerate(axes):
            
            scoring_metric = cv_scoring_metrics[ax_index]
            
            is_scoring_metric = final_df['CV Metric'] == scoring_metric 
            
            metric_data = final_df[:].loc[is_scoring_metric & is_degree & is_metric].copy()
        
        
            heatmap_data = metric_data.pivot(index=['Quantile'],columns='degree',values='mean')
            sns.heatmap(heatmap_data,ax=ax,annot=True, fmt=".4f",
                        xticklabels=True,yticklabels=True, 
                        cbar=False)
            ax.set_title(cv_metric_dict[scoring_metric],fontsize=10)
            ax.set(ylabel='Quantile')
            
        plt.tight_layout(pad=2.0)
         
        plt.savefig(os.path.join(output_dir_plots,f'wls_poly{degree_min}-{degree_max}_cv_{language_metric}.png'))
        plt.close(fig)
