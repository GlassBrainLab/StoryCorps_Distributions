# -*- coding: utf-8 -*-
"""
This script standardizes metadata fields.
"Standardizing" includes replacing less commonly used values with a common or more appropriate term . 
Race/ethnicity standardizing leverages the terms included in the "U.S. Census 
Proposed Race Codes for 2030 Census" file, "race-ethnicity-code-list.xlsx"
https://www2.census.gov/programs-surveys/demo/2030-race-and-or-ethnicity-code-list/ (last modified 2024-11-20)

A new metadata dictionary (JSON) is saved out after standardizing

UPDATES:
- 12/22/2026 (AO): created public release version

"""

#%% Import

import json
import pandas as pd
import copy
import os
import numpy as np
from collections import Counter
import re 

import seaborn as sns
from matplotlib import pyplot as plt

#%% User-defined

input_file = '/your_path_here/interview_metadata_cleaning/1_clean/interview_metadata_cleaned.json' # Path to cleaned metadata json
output_path = '/your_path_here/interview_metadata_cleaning/2_standardize' # Path to save standardized json to

cleaned_field_suffix = '_clean' # suffix for cleaned field to use in data dict, or none

#%% Setup

# fields that have been reviewed and script developed to standardize
standardized_fields = [
                   'sex_gbl',
                   'race_gbl',
                   ]

# All available fields we are interested in in metadata dict
participant_fields = ['birth_city', 
                      'birth_country', 
                      'birth_state', 
                      'disabled', 
                      'employment_sector_gbl', 
                      'occupation', 
                      'postal_code', 
                      'race_gbl', 
                      'religious_affiliation_gbl', 
                      'sex_gbl', 
                      'sexual_orientation_gbl', 
                      'state', 
                      'birth_date',
                      'facilitator', 
                      'military_status',
                      'gender_gbl',
                      'latest_interview_date'] 

interview_fields = ['created_date', 
                    'organizations',
                    'initiatives', 
                    'interview_id',
                    'tiers',
                    'locations']

#%% Functions: GENERAL

# Function to extract key values for participants
def extract_participant_data(data_dict, participant_fields=None,interview_fields=None,include_names=False):
    participant_data = []
    # participant_record_counter = 0
    for interview_title, details in data_dict.items():
        interview_info = {}
        if interview_fields:
            if 'interview' in details:
                interview_info['id'] = details['interview']['id']
                interview_info['interview_id'] = details['interview']['interview_id']
                if include_names:
                    interview_info['title_gbl'] = interview_title
                    interview_info['title'] = details['interview']['title']
                    interview_info.get('description','FIELD_MISSING')
                    add_participant_list = details['interview'].get('additional_participants')
                    add_name_list = []
                    for participant_dict in add_participant_list:
                        first_name = participant_dict.get('first_name','FIELD_MISSING')
                        last_name = participant_dict.get('last_name','FIELD_MISSING')
                        add_name_list.append(f'{first_name} {last_name}')
                    interview_info['additional_participants'] = ', '.join(add_name_list)
                for field in interview_fields:
                    if field=='initiatives':
                        initiative_dict_list = details['interview']['taxonomies'].get('initiatives')
                        initiative_list = []
                        for initiative_dict in initiative_dict_list:
                            initiative_list.append(initiative_dict['title'])
                        interview_info[field] = ', '.join(initiative_list)
                        interview_info['initiative_count'] = len(initiative_list)
                    else:
                        interview_info[field] = details['interview'].get(field,'FIELD_MISSING')
        if participant_fields:
            if 'participants' in details:
                add_name_list = []
                for participant_dict in details['participants']:
                    participant_info = {}
                    if include_names:
                        participant_info['first_name'] = participant_dict.get('first_name','FIELD_MISSING')
                        participant_info['last_name'] = participant_dict.get('last_name','FIELD_MISSING')
 
                    participant_info['pid'] = participant_dict.get('id','FIELD_MISSING')
                    participant_info['uid'] = participant_dict.get('uuid','FIELD_MISSING')
                    participant_info['nid'] = participant_dict.get('nid','FIELD_MISSING')
                    for field in participant_fields:
                        # Use get() to avoid KeyError if the field is missing
                        participant_info[field] = participant_dict.get(field, 'FIELD_MISSING')
            
                    if 'interview' in details:
                        participant_info['interview_id'] = details['interview']['interview_id']
                    
                    # participant_record_counter=participant_record_counter+1
                    # participant_info['record_count'] = participant_record_counter # can be used to match updated data to partipcant later on 
                    participant_info['participant_record_index_gbl'] = participant_dict.get('participant_record_index_gbl','FIELD_MISSING')
                    
                    participant_info = participant_info | interview_info
                    participant_data.append(participant_info)

    return participant_data

#%% Functions: STANDARDIZING


def split_census_suffix(row_value):
    
    if row_value == 'TAI (DAI)':
        row_value_a = 'TAI'
        row_value_b = 'DAI'
        
    elif 'O(A)' in row_value:
        row_value_a = row_value.replace('O(A)','A')
        row_value_b = row_value.replace('O(A)','O')

    elif 'ES(ESA)' in row_value:
        row_value_a = row_value.replace('ES(ESA)','ESA')
        row_value_b = row_value.replace('ES(ESA)','ES')                    
            
    elif 'ES(A)' in row_value:
        row_value_a = row_value.replace('ES(A)','ESA')
        row_value_b = row_value.replace('ES(A)','ES')                    
           
    elif 'A(O)' in row_value:
        row_value_a = row_value.replace('A(O)','A')
        row_value_b = row_value.replace('A(O)','O')

    elif 'N(A)' in row_value:
        row_value_a = row_value.replace('N(A)','A')
        row_value_b = row_value.replace('N(A)','N')

    elif 'OS(AS)' in row_value:
        row_value_a = row_value.replace('OS(AS)','AS')
        row_value_b = row_value.replace('OS(AS)','OS')

    elif 'L(A)' in row_value:
        row_value_a = row_value.replace('L(A)','LA')
        row_value_b = row_value.replace('L(A)','L')

    elif 'Z(A)' in row_value:
        row_value_a = row_value.replace('Z(A)','ZA')
        row_value_b = row_value.replace('Z(A)','Z')

    elif 'N(A)' in row_value:
        row_value_a = row_value.replace('N(A)','NA')
        row_value_b = row_value.replace('N(A)','N')
        
    elif ' (' in row_value:
        row_values = row_value.split(' (')
        row_value_a = row_values[0]
        row_value_b = row_values[1].replace(')','')
                
    elif '(' in row_value:
        print(f'confusing row value: {row_value}')    
        row_value_a=None
        row_value_b=None
    
    return row_value_a, row_value_b    
    
def load_census_dict():
    
    # Load U.S. Census Proposed Race Codes for 2030 Census
    from openpyxl import load_workbook
    census_file = os.path.join(output_path,'race-ethnicity-code-list.xlsx')
    census_data = load_workbook(filename=census_file, data_only=True)
    census_dict = {}
    for sheet_name in census_data.sheetnames:
        if sheet_name == 'Read Me':
            continue

        group_data = census_data[sheet_name]
        print(f"\n--- Sheet: {sheet_name} ---")
        
        if sheet_name == 'Multicode Terms':
            data_index = 5
        
            for row_data in group_data.iter_rows(min_row=data_index,values_only=True,):    
                
                term = row_data[0]
                classes = row_data[1]
                cats = row_data[2]
                
                if term is None:
                    break 
                
                term = term.upper()
                classes = classes.upper()
                cats = cats.upper() 
                
                if '1' in term:
                    continue # reported elsewhere
                    # term = term.replace('1','')
               
                if cats not in census_dict.keys():
                    census_dict[cats] = {}
                        
                if classes not in census_dict[cats].keys():
                    census_dict[cats][classes] = [] 
                
                if term not in census_dict[cats][classes]:
                    census_dict[cats][classes].append(term)
                    print(f'appended {term}')                
        
        else:
            header_index = 0 
            

            row_index=0
            for row_data in group_data.iter_rows(min_row=header_index,values_only=True,):
                row_index+=1
                # print(row_data)
                # break
                if row_data[0] == None or row_data[1] == None:
                    continue
                row_code = str(row_data[0]).strip()
                row_value = str(row_data[1]).strip().upper()
                if 'CHECKBOX' in row_value:
                    row_value = row_value.replace('(CHECKBOX)','').strip()
                if 'NOT SPECIFIED' in row_value: 
                    row_value = row_value.replace('(NOT SPECIFIED)','').strip()
                if 'RESPONSES, NOT ELSEWHERE CLASSIFIED' in row_value:
                    row_value = row_value.replace('RESPONSES, NOT ELSEWHERE CLASSIFIED','').strip()
                if 'ETHNIC GROUP, NOT ELSEWHERE CLASSIFIED' in row_value:
                    row_value = row_value.replace('ETHNIC GROUP, NOT ELSEWHERE CLASSIFIED','').strip()
                if 'RESPONSES' in row_value:
                    row_value = row_value.replace('RESPONSES','').strip() 
                    
                if row_index == 1:
                    group_key = row_value
                    if group_key not in census_dict.keys():
                        census_dict[group_key]={}
                    row_codes = row_code.split('-')
                    group_code_start = int(row_codes[0])
                    group_code_end = int(row_codes[1])
                    continue 
                if '-' in row_code: # indicates it's a subgroup
                    subgroup_key = row_value 
                    if '1' in subgroup_key:
                        subgroup_key = subgroup_key.replace('1','')
                    if '(' in subgroup_key:
                        subgroup_a, subgroup_b = split_census_suffix(subgroup_key)
                        if subgroup_a is not None and subgroup_b is not None:
                            subgroup_key = f'{subgroup_a} OR {subgroup_b}'
                        else:
                            print(f'error processing {row_value}')
                    if subgroup_key not in census_dict[group_key].keys():
                        census_dict[group_key][subgroup_key]=[]
                    row_codes = row_code.split('-')
                    subgroup_code_start = int(row_codes[0])
                    subgroup_code_end = int(row_codes[1])
                    subgroup_list = []
                else:
                    # check codes
                    if int(row_code) < subgroup_code_start or\
                        int(row_code) > subgroup_code_end:
                            print('code error')
                            print(row_index)
                            print(row_data)
                            # continue
                        
                    # process values
                    if row_value == subgroup_key:
                        continue 
                    
                    if '(' in row_value:
                        
                        row_value_a,row_value_b = split_census_suffix(row_value)
                        
                        if row_value_a is not None:
                            census_dict[group_key][subgroup_key].append(row_value_a)
                        if row_value_b is not None:
                            census_dict[group_key][subgroup_key].append(row_value_b)      
                        
                    elif '(' in row_value:
                        print(f'confusing row value: {row_value}')
                        
                    else:
                        census_dict[group_key][subgroup_key].append(row_value)
                            
                
    return census_dict 

def find_part_race_terms(part, census_dict):
    
    part = part.strip()
    part_cat = None
    part_subgroup = None
    part_term = None
    for cat_key in census_dict.keys():
        
        if part == cat_key:
            part_cat = cat_key 
        
        for subgroup_key in census_dict[cat_key].keys():
            
            if part == subgroup_key:
                part_subgroup = subgroup_key
                part_cat = cat_key 
            
            for term in census_dict[cat_key][subgroup_key]:
                
                if part == term:
                    part_term = term
                    part_subgroup = subgroup_key 
                    part_cat = cat_key

        
    return part_cat, part_subgroup, part_term

def capture_part_race_terms(part_cat, 
                            part_subgroup,
                            part_term, 
                            race_entry_dict):
    
    # Gather terms into dict
    if part_term is not None:
        if part_cat not in race_entry_dict.keys():
            race_entry_dict[part_cat] = {}
        if part_subgroup not in race_entry_dict[part_cat].keys():
            race_entry_dict[part_cat][part_subgroup]=[]
        race_entry_dict[part_cat][part_subgroup].append(part_term)
    elif part_subgroup is not None:
        if part_cat not in race_entry_dict.keys():
            race_entry_dict[part_cat] = {}
        if part_subgroup not in race_entry_dict[part_cat].keys():
            race_entry_dict[part_cat][part_subgroup]=[]   
    elif part_cat is not None:
        if part_cat not in race_entry_dict.keys():
            race_entry_dict[part_cat] = {}         
    
    return race_entry_dict
                

def stringify_race_dict_for_entry(race_entry_dict):
    
    race_entry_std_list = [] # add a item to list for every category
    cat_keys = list(race_entry_dict.keys())
    for cat_index,cat_key in enumerate(cat_keys):
        cat_str = ''
        subgroup_str = ''
        term_str = ''
        
        if len(race_entry_dict[cat_key])<1: # if no subgroups, just collect cat name
            race_entry_std_list.append(cat_key)
            continue
        
        subgroup_keys = list(race_entry_dict[cat_key].keys())
        for subgroup_index,subgroup_key in enumerate(subgroup_keys):
            
            if len(race_entry_dict[cat_key][subgroup_key])<1:
                subgroup_str += subgroup_key 
            else:
                term_str = ', '.join(list(set(race_entry_dict[cat_key][subgroup_key])))
                subgroup_str += f'{subgroup_key}:[{term_str}]'
            if subgroup_index < len(race_entry_dict[cat_key].keys())-1:
                subgroup_str += ', ' # add separator if more than one subgroup for category               
        
        cat_str = f'{cat_key} ({subgroup_str})' 
        race_entry_std_list.append(cat_str)
        
    return race_entry_std_list
                
def standardize_race(race_entries):

    census_dict = load_census_dict()
    # look for any terms that don't fit in census dict and adjust
    # remember that None-gbl and Removed-Gbl are possible terms

    # update complete entry match
    entries_to_replace = {
                          'strings removed for privacy':''
                          }
    
    # update string in entry
    values_to_replace = {
                          'strings removed for privacy':''
                          }


    updated_races = []
    invalid_races = []
    ignored_terms = []
    
    for race_entry in race_entries:
        # race_entries are already in title case 
        
        if race_entry == 'None-Gbl' or race_entry == 'Removed-Gbl':
            updated_races.append(race_entry)
            continue   
        
        # Replace entire entries
        for value,new_value in entries_to_replace.items():
            value=value.title()
            new_value = new_value.title()
            if value == race_entry:
                race_entry = race_entry.replace(value,new_value)
            
        # Replace values
        for value,new_value in values_to_replace.items():
            value= value.title() 
            new_value = new_value.title()
            if re.search(rf"\b{re.escape(value)}\b",race_entry) and not re.search(rf"\b{re.escape(new_value)}\b",race_entry):
                race_entry = race_entry.replace(value,new_value)        
        
        # Add standardized races in form of:
        # Category1 (subgroup1:[term1,term2], subgroup2:[term3,term4]), Category2... etc.
        
        # Get standardized terms
        race_entry_split = race_entry.upper().split(',')
        race_entry_dict = {}
        for part in race_entry_split:
            part=part.strip()
            if part=='':
                continue 
            
            part_cat,part_subgroup,part_term = find_part_race_terms(part, census_dict)
            
            if (part_term is None) and (part_subgroup is None) and (part_cat is None):

                # NON-STANDARD TERM: try splitting up
                # split on everything except spaces
                part_prs = part
                for d in [" OR ", ";", "/","-",".",":"]:
                    part_prs = part_prs.replace(d, "|")
                part_splits = part_prs.split("|") 
                for subpart in part_splits:
                    subpart=subpart.strip()
                    if subpart=='':
                        continue
                    
                    subpart_cat, subpart_subgroup, subpart_term = find_part_race_terms(subpart,census_dict)
                    
                    # first try finding race terms in subpart
                    if (subpart_term is None) and (subpart_subgroup is None) and (subpart_cat is None):
                        
                        # remove "American" and try again
                        if 'AMERICAN' in subpart:
                            subpart=subpart.replace('AMERICAN','').strip()
                            subpart_cat, subpart_subgroup, subpart_term = find_part_race_terms(subpart,census_dict)
                            if 'AMERICAN (**NON-STANDARD**)'.strip() not in race_entry_dict.keys():
                                race_entry_dict['AMERICAN (**NON-STANDARD**)'.strip()] = {}
                                invalid_races.append('AMERICAN') 
                                 
                    # second try finding race terms in subpart
                    if (subpart_term is None) and (subpart_subgroup is None) and (subpart_cat is None):
                        
                        # split by space and try again
                        if ' ' in subpart:
                            sub2parts = subpart.split(' ')
                            for sub2part in sub2parts:
                                sub2part=sub2part.strip()
                                if sub2part=='':
                                    continue
                                
                                sub2part_cat, sub2part_subgroup, sub2part_term = find_part_race_terms(sub2part,census_dict)
                                if (sub2part_term is None) and (sub2part_subgroup is None) and (sub2part_cat is None):                                    
                                    # terms still not found, so add to invalid terms
                                    if sub2part == 'OTHER':
                                        race_entry_dict = capture_part_race_terms('SOME OTHER RACE AND/OR ETHNICITY', 
                                                                    'OTHER RACE/ETHNICITY',
                                                                    'OTHER RACE', 
                                                                    race_entry_dict) 
                                        continue
                                    
                                    if f'{sub2part} (**NON-STANDARD**)'.strip() not in race_entry_dict.keys():
                                        if sub2part == '':
                                            continue
                                        race_entry_dict[f'{sub2part} (**NON-STANDARD**)'.strip()] = {}
                                        invalid_races.append(sub2part)   
                                else:
                                    race_entry_dict = capture_part_race_terms(sub2part_cat, 
                                                                sub2part_subgroup,
                                                                sub2part_term, 
                                                                race_entry_dict)                                      
                        
                        else: # cannot split by space, so add to invalid terms
                            
                            if subpart == 'OTHER':
                                race_entry_dict = capture_part_race_terms('SOME OTHER RACE AND/OR ETHNICITY', 
                                                            'OTHER RACE/ETHNICITY',
                                                            'OTHER RACE', 
                                                            race_entry_dict) 
                                continue
                                    
                            # add to invalid terms
                            if f'{subpart} (**NON-STANDARD**)'.strip() not in race_entry_dict.keys():
                                if subpart == '':
                                    continue
                                race_entry_dict[f'{subpart} (**NON-STANDARD**)'.strip()] = {}
                                invalid_races.append(subpart)    
                                
                    else: # found subpart terms in race dict: add to entry dict
                        race_entry_dict = capture_part_race_terms(subpart_cat, 
                                                    subpart_subgroup,
                                                    subpart_term, 
                                                    race_entry_dict)    
                        
            else: # found part terms in race dict: add to entry dict
                race_entry_dict = capture_part_race_terms(part_cat, 
                                            part_subgroup,
                                            part_term, 
                                            race_entry_dict) 
            

        # Format the dict into string
        race_entry_std_list = stringify_race_dict_for_entry(race_entry_dict)
        
        # Add formatted string to updated races list
        updated_races.append(', '.join(race_entry_std_list))


    races_counter = Counter(updated_races)
    print(f'Created {len(races_counter)} unique entries')
               
    invalid_counter = Counter(invalid_races)      
    invalid_percent = np.round(len(invalid_races)/len(race_entries)*100)
    print(f'Could not categorize {len(invalid_counter)} entries ({invalid_percent}%)')
    
    ignored_terms_counter=Counter(ignored_terms)
    
    return updated_races#, pd.DataFrame(invalid_sex)



def standardize_sex(sex_entries):
    
    updated_sex = []
    invalid_sex = []

    # for self-reported sex, since we cannot say that these are "biological sex"
    values_to_replace = {
                         'Transwoman': 'Female',
                         'Transman': 'Male', 
                         'Transfemale':'Female',
                         'Transmale':'Male',
                         'Woman':'Female',
                         'Man':'Male'
                         }
    
    
    standard_values = [
        'None-Gbl',
        'Removed-Gbl',
        'Intersex', 
        'Non-Binary',
        'Male-To-Female',
        'Female-To-Male',
        'Female', 
        'Male'
        ]

    for sex in sex_entries:

        if sex == 'None-Gbl' or sex == 'Removed-Gbl':
            updated_sex.append(sex)
            continue

        # Replace values
        for value,new_value in values_to_replace.items():
            if re.search(rf"\b{re.escape(value)}\b",sex):
                sex = sex.replace(value,new_value)
        
        
        # Count values
        sexes_included=[]     
        is_valid=False
        new_key = None
        for sex_key in standard_values:
            test_key = sex_key.replace('-','')
            test_sex = sex.replace('-','')
            if re.search(rf"\b{re.escape(test_key)}\b",test_sex):
                sexes_included.append(sex_key)
                is_valid=True
                if new_key is None:
                    new_key = sex_key
        
        # Handle cases with more than one match
        if len(sexes_included)>1:
            
            if ('Female' in sexes_included and 'Male' in sexes_included):
                new_key = 'Removed-Gbl'
            elif ('Female' in sexes_included and 'Male-To-Female' in sexes_included):
                new_key = 'Female'
            elif ('Male' in sexes_included and 'Female-To-Male' in sexes_included):
                new_key = 'Male'
            elif 'Intersex' in sexes_included:
                new_key = 'Intersex'
            elif 'Non-Binary' in sexes_included:
                new_key = 'Non-Binary'
            else:
                print('***')
                print(sex)
                print(sexes_included) 
                print('> Failed to match')
                is_valid = False 
                
        if not is_valid:
            invalid_sex.append(sex)
            new_key = 'Removed-Gbl'
            
        updated_sex.append(new_key)
            
    invalid_set = set(invalid_sex)       
    invalid_percent = np.round(len(invalid_sex)/len(sex_entries)*100)
    print(f'Could not categorize {len(invalid_set)} entries ({invalid_percent}%)')
            
    return updated_sex#, pd.DataFrame(invalid_sex)


    
def standardize_gender(gender_entries):
    
    updated_gender = []
           
    return updated_gender

def standardize(input_data,category):
    
    standardized_categories = ['race_gbl', 
                          'sex_gbl']
    
    invalid_df=pd.DataFrame()
    
    if category not in standardized_categories:
        
        return
        
    if category == 'race_gbl':
        
        updated_data = standardize_race(input_data)
        
    elif category == "sex_gbl":
        
        updated_data = standardize_sex(input_data)

    return updated_data, invalid_df

#%% Functions: Review

def plot_top_n(df,fields,top_n=10,dtype=str,do_normalize=False,save_path=None):
    
    if save_path is not None:
        if len(save_path)>1:
            fig_suffix='_' + save_path[1]
            fig_path = save_path[0]
        else:
            fig_suffix=''
            fig_path = str(save_path)
                
    record_count = len(df)
    if not do_normalize:
        fig_type = 'count'
        x_max = record_count
        count_string = '(n="prop_record_count"/"record_count")'
    elif do_normalize: 
        fig_type = 'prop'
        x_max = 1
        count_string = '("prop_record_count"% of "record_count")'
            
    for field in fields:
        
        # extract field data for top n most common values
        if dtype is str or dtype is int or dtype is float:
            prop_data = df[field].astype(dtype).value_counts(normalize=do_normalize,dropna=True)
        elif dtype == 'datetime':
            prop_data = pd.to_datetime(df[field]).sort_values(na_position='first').value_counts(normalize=do_normalize,dropna=True,sort=False)
        prop_data  = prop_data.reset_index()
        if len(prop_data)>top_n:
            prop_data_top_n = prop_data[:top_n]
        else:
            prop_data_top_n = prop_data
        
        # determine number or percentage of records are represented in top n
        prop_record_count = prop_data_top_n[field].cumsum().iloc[-1]
        if prop_record_count<=1:
            prop_record_count = round(prop_record_count*100)
           
        # create string to include in figure title to summarize count/percentage of records
        field_count_string = count_string.replace('"prop_record_count"', 
                                                  str(prop_record_count)).replace('"record_count"',
                                                                             str(record_count))
        
        # plot                                                                         
        fig,ax=plt.subplots(1,1,num=f'field {top_n}',figsize=(16,12),clear=True)
        sns.barplot(prop_data_top_n,
                    x='index',
                    y=field,
                    ax=ax)
        ax.set_xlabel(field)
        ax.set_ylim(0,x_max)
        ax.set_ylabel(fig_type)
        ax.set_xticklabels(ax.get_xticklabels(), 
                           rotation=45,
                           horizontalalignment='right')
        fig.suptitle(f'{field}\nTop {top_n} most common values\n{field_count_string}')
        fig.tight_layout()
        
        if save_path is not None:
            plt.savefig(os.path.join(fig_path,f'{field}_top{top_n}_{fig_type}{fig_suffix}.png'))
            plt.close(fig)

def plot_top_n_cum(df,fields,top_n=0.95,dtype=str,do_normalize=True,n_limit=50,save_path=None):

    if save_path is not None:
        if len(save_path)>1:
            fig_suffix='_' + save_path[1]
            fig_path = save_path[0]
        else:
            fig_suffix=''
            fig_path = str(save_path)
            
    record_count = len(df)
    if not do_normalize:
        fig_type = 'count'
        x_max = record_count
        count_string = '(n="prop_record_count"/"record_count")'
    elif do_normalize: 
        fig_type = 'prop'
        x_max = 1
        count_string = '("prop_record_count"% of "record_count")'
            
    for field in fields:
        
        # extract field data for top n most common values
        if dtype is str or dtype is int or dtype is float:
            prop_data = df[field].astype(dtype).value_counts(normalize=do_normalize,dropna=True)
        elif dtype == 'datetime':
            prop_data = pd.to_datetime(df[field]).sort_values(na_position='first').value_counts(normalize=do_normalize,dropna=True,sort=False)
        prop_data  = prop_data.reset_index()
        prop_record_cumsum = prop_data[field].cumsum()
        is_top_n = prop_record_cumsum<=top_n
        if sum(is_top_n)!=0:
            prop_data_top_n = prop_data[:sum(is_top_n)+1]
        else:
            prop_data_top_n = prop_data
        if len(prop_data_top_n)>n_limit:
            prop_data_top_n = prop_data_top_n[:n_limit]
            
        # determine number or percentage of records are represented in top n
        prop_record_count = prop_data_top_n[field].cumsum().iloc[-1]
        if prop_record_count<=1:
            prop_record_count = round(prop_record_count*100)
           
        # create string to include in figure title to summarize count/percentage of records
        field_count_string = count_string.replace('"prop_record_count"', 
                                                  str(prop_record_count)).replace('"record_count"',
                                                                             str(record_count))
        
        # plot                                                                         
        fig,ax=plt.subplots(1,1,num=f'{field} {top_n}',figsize=(18,12),clear=True)
        sns.barplot(prop_data_top_n,
                    y='index',
                    x=field,
                    ax=ax,
                    orient='h')
        ax.set_xlabel(field)
        ax.set_xlim(0,x_max)
        ax.set_ylabel(fig_type)
        fig.suptitle(f'{field}\nTop {top_n} most common values\n{field_count_string}')
        fig.tight_layout()

        if save_path is not None:
            plt.savefig(os.path.join(fig_path,f'{field}_top{top_n}_{fig_type}{fig_suffix}.png'))   
            plt.close(fig)
            
#%% Functions: Updates

def check_data_type_mismatch(data1,data2):
    original_data_type = type(data1)
    new_data_type = type(data2)
    if original_data_type is not type(None) and new_data_type is not type(None):
        if new_data_type is not original_data_type:
            print(f'data type mismatch: {field}')
            print(original_data_type)
            print(new_data_type)    
            
def update_data_dict(original_dict,df,participant_fields,interview_fields,suffix=None,replace_suffix=None):
    # update original data dictionary with modified dataframe
    # use a suffix: retain all data as-is and add modified data as new field ending in suffix
    
    updated_dict = copy.deepcopy(original_dict)
    
    # consolidate to fields only in df
    participant_fields = [field for field in participant_fields if field in df.columns]
    interview_fields = [field for field in interview_fields if field in df.columns]
    
    updated_interview_list = [] # keep track of interviews that have already been updated
    participant_matched_dict = {}
    for row_index,row_data in df.iterrows():
        
        interview_key = row_data['interview_id'].upper()
        record_index = row_data['participant_record_index_gbl']
            
        # update interview data, if it hasn't been updated already
        # (because interview data is repeated for each participant row)
        if interview_key not in updated_interview_list:
            
            for field in interview_fields:
    
                field_new = field
                if replace_suffix is not None:
                    field_new = field_new.replace(replace_suffix,'')
                    if not field.endswith(replace_suffix):
                        field = field + replace_suffix
                if suffix is not None:
                    field_new = field_new + suffix 
                    
                if row_data[field].upper() == 'FIELD_MISSING':
                    continue
                
                if field=='initiatives':
                    
                    initiatives_data = row_data[field].split(', ')
                    if type(initiatives_data) is str:
                        initiatives_data = [initiatives_data]
                    check_data_type_mismatch(original_dict[interview_key]['interview']['taxonomies'][field], 
                                             initiatives_data)
                    
                    updated_dict[interview_key]['interview']['taxonomies'][field_new] = initiatives_data
                    
                else:
                    
                    check_data_type_mismatch(original_dict[interview_key]['interview'][field], 
                                             row_data[field])
                        
                    updated_dict[interview_key]['interview'][field_new] = row_data[field]
            
            updated_interview_list.append(interview_key)
        
            # set up participant match count data
            participant_matched_dict[interview_key] = {} 
            participant_matched_dict[interview_key]['expected'] = len(original_dict[interview_key]['participants'])
            participant_matched_dict[interview_key]['matched'] = 0

        # update participant data
        for p_index,participant_dict in enumerate(original_dict[interview_key]['participants']):
            # find correct participant to update
            # match on record count
            record_index_dict = participant_dict.get('participant_record_index_gbl')
            if record_index_dict != record_index:
                continue

            participant_matched_dict[interview_key]['matched'] += 1
            
            # update participant index that has matching name and id data
            for field in participant_fields:
                
                field_new = field
                if replace_suffix is not None:
                    field_new = field_new.replace(replace_suffix,'')
                    if not field.endswith(replace_suffix):
                        field = field + replace_suffix
                if suffix is not None:
                    field_new = field_new + suffix 
                    
                if row_data[field].upper() == 'FIELD_MISSING':
                    continue
                
                # add empty gender field to original dict (necessary to make update function work)
                if field not in original_dict[interview_key]['participants'][p_index].keys():
                    if field=='gender_gbl':
                        original_dict[interview_key]['participants'][p_index]['gender_gbl']=None
                    else:    
                        print(f'cannot find **{field}** in {interview_key} participant {p_index}')
                        continue
    
                check_data_type_mismatch(original_dict[interview_key]['participants'][p_index][field], 
                                         row_data[field])   
                        
                updated_dict[interview_key]['participants'][p_index][field_new] = row_data[field]
    
    # check that all participant data was updated as expected
    for interview_key in updated_interview_list:
        if participant_matched_dict[interview_key]['expected'] != participant_matched_dict[interview_key]['matched']:
            print(f'Issue matching participants for {interview_key}')
            expected_count = participant_matched_dict[interview_key]['expected']
            matched_count = participant_matched_dict[interview_key]['matched']
            print(f'... expected to find {expected_count} participants')
            print(f'... matched {matched_count} participants')
            
    return updated_dict



#%% Main Script

# Lood metadata dictionary
with open(input_file,'r',encoding='utf-8') as f1:              
    data_dict = json.load(f1)

# Update values to extract to include clean fields for standardizing
if cleaned_field_suffix is not None:
    for field in standardized_fields:
        if field in participant_fields:
            if f'{field}{cleaned_field_suffix}' not in participant_fields:
                participant_fields.append(f'{field}{cleaned_field_suffix}')
        elif field in interview_fields:
            if f'{field}{cleaned_field_suffix}' not in interview_fields:
                interview_fields.append(f'{field}{cleaned_field_suffix}')

# Extract values into dataframe 
participant_data = extract_participant_data(data_dict,
                                            participant_fields,
                                            interview_fields,
                                            include_names=True)

# Create a DataFrame for review
df = pd.DataFrame(participant_data)
cleaned_df = df.copy()

#%%
       
for field in standardized_fields: # e.g., race_gbl, sex_gbl
    if cleaned_field_suffix is not None:
        field_key = f'{field}{cleaned_field_suffix}'
    else:
        field_key = field
    updated_field, invalid_df = standardize(df[field_key].to_list(),field)
    df[field_key] = updated_field
    print(f'Added updated data to metadata field: {field_key}')
    
    temp_df  = pd.DataFrame(zip(cleaned_df[field].to_list(), # original
                                cleaned_df[field_key].to_list(), # cleaned
                                df[field_key].to_list()), # standardized (new)
                            columns=['original','cleaned','new'])
    temp_df.to_csv(os.path.join(output_path,f'{field}_standardized.csv'))    
    
try:
    plot_top_n(df,standardized_fields,top_n=20,do_normalize=True,save_path=(output_path,'standardized'))
    plot_top_n_cum(df,standardized_fields,top_n=0.90,do_normalize=True,save_path=(output_path,'standardized'))
except:
    print('failed to plot')   


    
#%%

# update dictionary
updated_dict = update_data_dict(data_dict,df,
                                interview_fields = [field for field in standardized_fields if field in interview_fields], 
                                participant_fields = [field for field in standardized_fields if field in participant_fields],
                                suffix='_standard',replace_suffix='_clean')
                                # take the data from "_clean" and put in "_standard"
                                
with open(os.path.join(output_path,
                        os.path.basename(input_file).replace('_cleaned.json', 
                                                            '_standardized.json')), 'w', encoding = 'utf-8') as fp:
    json.dump(updated_dict, fp, indent=2)
        
            