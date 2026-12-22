# -*- coding: utf-8 -*-
"""
Automated creation of a publication-ready table for each metric giving the 
equation and fit for each quantile.

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% import 

import pandas as pd
import os 
import numpy as np
import glob
import matplotlib.pyplot as plt

#%% user-specified 

input_path = r'your_path_here\norm_curves\wls_fit\_data\reference'
output_path = r'your_path_here\norm_curves\wls_fit\quantile_charts\reference'

quantiles = [5,10,25,50,75,90,95]
fit_metrics = ['MAE'] # name of fit metric or None 

use_scientific_notation=True
significant_figures=3

#%% set plot parameters

plt.rcParams.update({
    'font.family': 'sans-serif',   # Font family (e.g., 'serif', 'sans-serif', 'monospace')
    'font.sans-serif': ['Arial']  # Specific serif font
}) 

    
#%% functions

def make_regression_equation_label(stats_df,max_degree,alpha_level=0.05,x_var=None,sort='ascending'):
    '''
    Make equation string given a formatted dataframe input for line fit

    Parameters
    ----------
    stats_df : pd.DataFrame
        Formatted dataframe that specifies the fit and coefficients of polynomial for a single line
    max_degree : int
        Maximum degree of coefficient included in polynomail
    alpha_level : float, optional
        Alpha level for significance. The default is 0.05.
    x_var : str or None, optional
        Variable to use for "x" in the polynomial equation. The default is None.
    sort : str, optional
        Order of polynomials in equation, 'ascending' or 'descending'. The default is 'ascending'.

    Returns
    -------
    regression_str : str
        Formatted equation of polynomial

    '''
    if alpha_level is not None:
        pvalue = stats_df.loc['p_value'].values[0] 

        if pvalue<0.001:
            pvalue_str = 'p<0.001'
        else:
            pvalue_str = 'p=%.3f' % (pvalue)
            
        if pvalue<=alpha_level:
            sig_str = '*'
            sig_file_str = '_sig'
        else:
            sig_str = ''
            sig_file_str = ''
    else:
        sig_str = ''
        sig_file_str = ''
        pvalue_str = ''
                        
    b = stats_df.loc['intercept'].values[0]
    m = stats_df.loc['coefficient x'].values[0]  
    
    if m<0:
        eqn_sign = '\u002D'#'-'
        eqn_m = abs(m)
    else:
        eqn_sign = '\u002B'# '+'
        eqn_m = m
        
    if x_var is None:
        x_var = '\u0078' # x


    if not use_scientific_notation:
        regression_str = f'%.3f {eqn_sign} %.3f{x_var}' % (b,eqn_m)
    else:
        b_notation = np.format_float_scientific(b,precision=significant_figures-1,exp_digits=3)
        b_val = float(b_notation.split('e')[0])
        b_exp = int(b_notation.split('e')[-1])
        if int(b_exp)!=int(0):
            regression_str = f'(%.{significant_figures-1}f \u00D7 10{to_superscript(b_exp)})' % (b_val)
        else:
            regression_str = f'%.{significant_figures-1}f' % (b_val)
        eqn_m_notation = np.format_float_scientific(eqn_m,precision=significant_figures-1,exp_digits=3)
        eqn_m_val = float(eqn_m_notation.split('e')[0])
        eqn_m_exp = int(eqn_m_notation.split('e')[-1])        
        if int(eqn_m_exp)!=int(0):
            regression_str = regression_str +\
                f' {eqn_sign} (%.{significant_figures-1}f \u00D7 10{to_superscript(eqn_m_exp)}){x_var}' % (eqn_m_val)
        else:
            regression_str = regression_str +\
                f' {eqn_sign} %.{significant_figures-1}f{x_var}' % (eqn_m_val)
            
    # add remaining parts to reg string
    for formula_index in np.arange(2,max_degree+1): 
         
        formula_part = f'x**{formula_index}'
        formula_term = f'{x_var}{to_superscript(formula_index)}'
        
        if f'coefficient {formula_part}' not in stats_df.index:
            break
        
        m = stats_df.loc[f'coefficient {formula_part}'].values[0]
        
        if np.isnan(m):
            break
        
        if m<0:
            eqn_sign = '\u002D'#'-'
            eqn_m = abs(m)
        else:
            eqn_sign = '\u002B'# '+'
            eqn_m = m
    
        if not use_scientific_notation:
            new_regression_str = f'{eqn_sign} %.3f{formula_term}' % (eqn_m)
        else:
            eqn_m_notation = np.format_float_scientific(eqn_m,precision=significant_figures-1,exp_digits=3)
            eqn_m_val = float(eqn_m_notation.split('e')[0])
            eqn_m_exp = int(eqn_m_notation.split('e')[-1])   
            if int(eqn_m_exp)!=int(0):
                new_regression_str = f'{eqn_sign} (%.{significant_figures-1}f \u00D7 10{to_superscript(eqn_m_exp)}){formula_term}' % (eqn_m_val)
            else:
                new_regression_str = f'{eqn_sign} %.{significant_figures-1}f{formula_term}' % (eqn_m_val)
                            
        regression_str = regression_str + ' ' + new_regression_str
        
    if sort == 'descending':

        print('Flipping order of terms in equation: ')
        print(regression_str)
        
        
        regression_str_split = regression_str.split()
        regression_str_split.reverse()
        
        regression_str_d = ''
        for term_index,term in enumerate(regression_str_split):
            if ')' in term:
                check_index = term_index+3
                if len(regression_str_split)>check_index:
                    if ('\u002B' == regression_str_split[check_index]) or ('\u002D' == regression_str_split[check_index]):
                        end_index = term_index+3 
                    else:
                        end_index = term_index+2
                else: 
                    end_index = term_index+2
                term_parts = regression_str_split[term_index:end_index+1]
                term_parts.reverse()
                combined_term = ' '.join(term_parts)
                if end_index == term_index+3:
                    regression_str_d = regression_str_d + ' ' + combined_term
                else:
                    regression_str_d = regression_str_d + ' \u002B ' + combined_term
            elif ('(' not in term) and ('\u002B' != term) and ('\u002D' != term) and ('\u00D7' != term):
                if '\u002D' not in term:
                    regression_str_d = regression_str_d + ' \u002B ' + term
                else: 
                    regression_str_d = regression_str_d + ' ' + term

                
        print('...done collecting terms')
        # make any negative value signs into equation signs
        if ' \u002B (-' in regression_str_d:
            regression_str_d = regression_str_d.replace(' \u002B (-',' \u002D (')
        # remove any equation signs at the start of the equation
        if regression_str_d.startswith(' \u002D '):
            regression_str_d = '(-' + regression_str_d.split(' \u002D (',maxsplit=1)[-1]
        elif regression_str_d.startswith(' \u002B '):
            regression_str_d = regression_str_d.split(' \u002B ',maxsplit=1)[-1]

        print('-------')
        print('Flipped equation:')
        print(regression_str)
        print('--->')
        print(regression_str_d)
        print('------')
        print('')
        
        regression_str = regression_str_d 
        
    if alpha_level is not None:    
        regression_str = regression_str + f' (%s%s)' % (pvalue_str,sig_str)
    
    return regression_str

superscripts_map = {
    '-': '\u207B',
    '0': '\u2070',
    '1': '\u00B9',
    '2': '\u00B2',
    '3': '\u00B3',
    '4': '\u2074',
    '5': '\u2075',
    '6': '\u2076',
    '7': '\u2077',
    '8': '\u2078',
    '9': '\u2079'
}

def to_superscript(value):
    """Convert digits in text to subscript form."""
    
    text = str(value)
    
    return ''.join(superscripts_map.get(ch, ch) for ch in text)

#%% begin processing

input_files = glob.glob(os.path.join(input_path,'*_stats.csv'))
data_dict_list =[]

if fit_metrics:
    fit_df_list = []
    for metric in fit_metrics:
        metric_fit_df = pd.read_csv(os.path.join(input_path,f'wls_poly_fit_{metric.lower()}.csv'))
        fit_df_list.append(metric_fit_df)
    fit_df = pd.concat(fit_df_list)
        
# process all data
for file in input_files:
    
    file_split = os.path.basename(file).replace('oldest_age_v_','').split('_')
    
    # get degrees
    degree_value = int(file_split[-3].replace('degree',''))
    
    # get quantile
    quantile_value = int(file_split[-2].replace('q',''))
    
    # get metric
    metric_name = ''
    for file_part in file_split:
        if file_part == 'poly':
            break
        if metric_name != '':
            metric_name = metric_name + '_' + file_part
        else:
            metric_name = file_part
        
    
    stats_df = pd.read_csv(file,index_col=0)
    
    eqn = make_regression_equation_label(stats_df,degree_value,alpha_level=None,sort='descending')
    
    if fit_metrics is None:
        data_dict_list.append({'measure':metric_name, 
                               'degree':degree_value,
                               'quantile':quantile_value, 
                               'equation':eqn})
    else:
        file_dict = {'measure':metric_name, 
                               'degree':degree_value,
                               'quantile':quantile_value, 
                               'equation':eqn}
        for fit_metric in fit_metrics:
            is_metric = fit_df['measure']==metric_name 
            is_quantile = fit_df['quantile']==quantile_value 
            fit_value = fit_df[fit_metric].loc[is_metric & is_quantile].item()
            if not use_scientific_notation:
                file_dict[fit_metric] = np.round(fit_value,significant_figures)
            else:
                fit_value_notation = np.format_float_scientific(fit_value,precision=significant_figures-1,exp_digits=3)
                fit_value_val = float(fit_value_notation.split('e')[0])
                fit_value_exp = int(fit_value_notation.split('e')[-1])   
                if int(fit_value_exp)!=int(0):
                    fit_value_str = f'%.{significant_figures-1}f \u00D7 10{to_superscript(fit_value_exp)}' % (fit_value_val)
                else:
                    fit_value_str = f'%.{significant_figures-1}f' % (fit_value_val)
                file_dict[fit_metric] = fit_value_str
                
        data_dict_list.append(file_dict) 
        
data_df = pd.DataFrame(data_dict_list)
    
#%% save out organized figures

for measure in data_df.measure.unique():
    
    df = data_df.loc[data_df.measure==measure].copy()
    df.sort_values(by='quantile',ascending=False,inplace=True)
    
    # Create figure and axis
    fig, ax = plt.subplots(figsize=(18, 10))  # Adjust size for publication
    ax.axis('off')  # Hide axes
    
    # Create table
    if fit_metrics is None:
        table = ax.table(
            cellText=df.loc[:,['quantile','equation']].values,
            colLabels=['Quantile','Equation'],
            cellLoc='center',
            loc='center'
        )
        
        column_widths = list(range(len(['quantile','equation'])))

    else:
        table = ax.table(
            cellText=df.loc[:,['quantile','equation']+fit_metrics].values,
            colLabels=['Quantile','Equation']+fit_metrics,
            cellLoc='center',
            loc='center'
        )        
        
        column_widths = list(range(len(['quantile','equation']+fit_metrics)))
    
    # Styling for publication
    table.auto_set_font_size(False)
    table.set_fontsize(20)
    table.scale(1,3.5)  # Scale table size
    
    table.auto_set_column_width(col=column_widths) # Provide integer list of columns to adjust
    plt.show()

    # Bold header row
    # https://matplotlib.org/stable/users/explain/text/text_props.html
    for (row, col), cell in table.get_celld().items():
        cell.set_text_props(family='sans-serif',fontname=['Arial','Times New Roman'])
        if row == 0:
            cell.set_text_props(weight='bold')
            cell.set_facecolor("#f0f0f0")  # Light gray background for header
        if row == 4:
            cell.set_text_props(weight='bold')
            
    # Save as high-resolution image
    plt.savefig(os.path.join(output_path,f"oldest_age_v_{measure}_eqns.png"), dpi=300, bbox_inches='tight')
    plt.show()

