# -*- coding: utf-8 -*-
"""
Use customized grouping into major groups/subgroups rather than census-defined groups

Customized groupings are defined according to a series of spreadsheets that 
were adjusted and standardized to define new group/subgroups 


UPDATES:
- 12/22/2026 (AO): created public release version

"""

#%% Packages

import json
import os
import ast

import matplotlib.pyplot as plt
from matplotlib import ticker
import seaborn as sns

import re
import numpy as np
import pandas as pd 

#%% User-defined

record_list_path = r'your_path_here'
record_list_file = 'interview_level_data_db.csv'

metadata_path = r'your_path_here/interview_metadata_cleaning\2_standardize'
metadata_file = 'interview_metadata_standardized.json'

custom_list_path = r'your_path_here'

output_path = r'your_path_here'
record_group = 'Reference'

fields = ['sex_gbl_standard','race_gbl_standard']

plt.rcParams.update({
    'font.family': 'sans-serif',   
    'font.sans-serif': ['Arial']  
})   
#%% Load the metadata

with open(os.path.join(metadata_path,metadata_file),'r',encoding='utf-8') as f1:              
    data_dict = json.load(f1)
    
#%% Load list of records

record_df = pd.read_csv(os.path.join(record_list_path,record_list_file)) 

# Extract group dataset
record_df = record_df[:].loc[record_df['Group']==record_group]

#%% Compile sex and race for the Reference records

record_data_list = []

# Extract the standardized data for each record
record_list = record_df['interview_id'].to_list()
for record_id in record_list:
    record_id = record_id.upper()
    
    participant_dict_list = data_dict[record_id]['participants']
    
    do_check_multiple=False
    if len(participant_dict_list)!=2:
        print(f'{record_id}: {len(participant_dict_list)} participants')
        do_check_multiple=True 
        
    nid_list = []
    id_list = []
    entry_list = []
    
    for participant_dict in participant_dict_list:
        
        # some interviews have metadata for some participants repeated
        # we exclude the repeats if the data are the same
        if do_check_multiple:
            participant_nid = participant_dict['nid']
            participant_id = participant_dict['id']
            entry_data = ''
            for field in fields:
                field_data = participant_dict.get(field,'FIELD_MISSING')
                entry_data += f'|{field_data}'
            if participant_nid in nid_list and participant_id in id_list:
                if entry_data in entry_list:
                    print('skipping loading for this one duplicate participant...')
                    continue
            else:
                nid_list.append(participant_nid)
                id_list.append(participant_id)
                entry_list.append(entry_data)
                
        participant_index = participant_dict['participant_record_index_gbl']
        
        record_data = {'interview_id':record_id, 
                       'participant_index':participant_index}
        
        for field in fields:
            field_data = participant_dict.get(field,'FIELD_MISSING')
            record_data[field]=field_data
                
        record_data_list.append(record_data)
        



#%% Summarize across all records
df = pd.DataFrame(record_data_list)
record_count = len(df)

#%% SEX
#%%

# review number of entries with none or removed 

is_none = df['sex_gbl_standard']=='None-Gbl'
is_removed = df['sex_gbl_standard']=='Removed-Gbl'

print(f'No entry: {np.round(sum(is_none)/record_count,3)*100}')
print(f'Removed entry: {np.round(sum(is_removed)/record_count,3)*100}')


# add trans

df['sex_gbl_standard'] = df['sex_gbl_standard'].str.replace('None-Gbl','NOT REPORTED')
df['sex_gbl_standard'] = df['sex_gbl_standard'].str.replace('Removed-Gbl','NON-STANDARD')


standard_groups = ['Male',
                   'Female',
                   'Non-Binary',
                   'Intersex']

standard_counts = df.groupby('sex_gbl_standard').size()

check_record_count=0 
for value in standard_counts.to_list():
    check_record_count+=value 
if check_record_count == record_count:
    print('Success! Every record captured!')
else:
    print('Issue with code. Did not capture all records one time')
    
# prepare dataframe of counts
standard_counts_df = pd.DataFrame(zip(standard_counts.keys().tolist(),standard_counts.to_list()), columns=["Key", "Value"])
standard_counts_df.sort_values(by=['Value'],inplace=True)
standard_counts_df.to_csv(os.path.join(output_path,'participant_sex_summary.csv'))
# plot bar chart 
fig, ax = plt.subplots(figsize=(10, 8))
bars = ax.barh(standard_counts_df["Key"].astype(str), standard_counts_df["Value"], color="skyblue")
ax.bar_label(bars, fmt="%.0f", padding=5) # Add numeric labels at the end of bars
ax.set_ylabel('Group')
ax.set_xlabel("Count")
ax.set_title("Sex of Participants")
plt.tight_layout()
plt.savefig(os.path.join(output_path,'participant_sex_summary.png'))
plt.show()

#%% RACE
#%% review number of entries with non-standard


is_nonstandard = df['race_gbl_standard'].str.contains('**NON-STANDARD**',regex=False,case=False,na=False)

nonstandard_count = sum(is_nonstandard)
nonstandard_prop = nonstandard_count/record_count 
standard_prop = 1-nonstandard_prop 

print(f'Completely Standard: {np.round(standard_prop,3)*100}')
print(f'Contains Non-standard: {np.round(nonstandard_prop,3)*100}')

is_none = df['race_gbl_standard']=='None-Gbl'
is_removed = df['race_gbl_standard']=='Removed-Gbl'

print(f'No entry: {np.round(sum(is_none)/record_count,3)*100}')
print(f'Removed entry: {np.round(sum(is_removed)/record_count,3)*100}')


#%% make list of standardized entries per record
# USED THIS METHOD UNTIL 7/16/2026

standard_groups = ['WHITE', 
                    'HISPANIC OR LATINO', 
                    'BLACK OR AFRICAN AMERICAN', 
                    'ASIAN', 
                    'AMERICAN INDIAN OR ALASKA NATIVE', 
                    'MIDDLE EASTERN OR NORTH AFRICAN', 
                    'NATIVE HAWAIIAN AND PACIFIC ISLANDER', 
                    'SOME OTHER RACE AND/OR ETHNICITY']

mixed_groups = [
                'AMERASIAN',
                'EURASIAN',
                'MULTIRACIAL',
                'MULTICULTURAL',
                'MIXED',
                'INTERRACIAL',
                'BIRACIAL',
                'MULATO']

standard_counts_list = []
for entry in df['race_gbl_standard'].to_list():
    
    entry_counts_dict = {}
    if entry == 'None-Gbl':
        entry_counts_dict['NOT REPORTED']=True
        entry_counts_dict['NON-STANDARD']=False
        entry_counts_dict['MULTIPLE']=False
    elif entry == 'Removed-Gbl':
        entry_counts_dict['NON-STANDARD']=True
        entry_counts_dict['NOT REPORTED']=False
        entry_counts_dict['MULTIPLE']=False
    else:
        entry_counts_dict['NON-STANDARD']=False
        entry_counts_dict['NOT REPORTED']=False
        
        multi_count=0
        for group in standard_groups:
            is_group = False
            if re.search(rf"\b{re.escape(group)}\b",entry):
            # if group in entry:
                is_group=True
                multi_count+=1
            entry_counts_dict[group]=is_group
            
            # capture two or more races
            if group == 'SOME OTHER RACE AND/OR ETHNICITY':
                for mixed_group in mixed_groups:
                    if re.search(rf"\b{re.escape(mixed_group)}\b",entry):
                    # if mixed_group in entry:
                        multi_count += 2
    
        if multi_count > 1:
            entry_counts_dict['MULTIPLE']=True
        else:
            entry_counts_dict['MULTIPLE']=False
            
    standard_counts_list.append(entry_counts_dict)

standard_counts_df_by_record = pd.DataFrame(standard_counts_list)
standard_counts_df_by_record['race'] = df['race_gbl_standard'].to_list()
        
# Summarize

# set up dictionary 
reported_groups = ['WHITE', 
                    'HISPANIC OR LATINO', 
                    'BLACK OR AFRICAN AMERICAN', 
                    'ASIAN', 
                    'AMERICAN INDIAN OR ALASKA NATIVE', 
                    'MIDDLE EASTERN OR NORTH AFRICAN', 
                    'NATIVE HAWAIIAN AND PACIFIC ISLANDER', 
                    'SOME OTHER RACE AND/OR ETHNICITY']
standard_counts_dict={}
for reported_group in reported_groups:
    standard_counts_dict[reported_group]=0 
standard_counts_dict['MULTIPLE']=0
standard_counts_dict['NON-STANDARD']=0
standard_counts_dict['NOT REPORTED']=0

# count
for record_dict in standard_counts_list:
    
    if record_dict['NOT REPORTED']:
        standard_counts_dict['NOT REPORTED']+=1
        continue
    
    if record_dict['NON-STANDARD']:
        standard_counts_dict['NON-STANDARD']+=1
        continue
    
    if record_dict['MULTIPLE']:
        standard_counts_dict['MULTIPLE']+=1
        continue # only count as multiple, not individual races
    
    is_standard_group=False
    for reported_group in reported_groups:
        if record_dict[reported_group]:
            standard_counts_dict[reported_group]+=1 
            is_standard_group=True
    if is_standard_group:
        continue # should only have one race reported, otherwise would have been MULTIPLE
     
    standard_counts_dict['NON-STANDARD']+=1 # add any other entries to non-standard

check_record_count=0 
for key,value in standard_counts_dict.items():
    check_record_count+=value 
if check_record_count == record_count:
    print('Success! Every record captured!')
else:
    print('Issue with code. Did not capture all records one time')

#%% make list of entries, to level of specificity allowed

# terms from multicode terms sheet of race ethnicity code list, that might parse differently than other terms
# note that these terms all have exactly 2 groups and 2 subgroups
# note that only Afro-latino and blaxican actually appear in the data
multicode_terms = [
    'Afro-Latino|Afro, Latino|Black or African American, Hispanic or Latino',
    'Blasian|Black, Asian|Black or African American, Asian',
    'Blaxican|Black, Mexican|Black or African American, Hispanic or Latino',
    'Dougla|Black, Asian Indian|Black or African American, Asian',
    'Indo Barbadian|Asian Indian, Barbadian|Asian, Black or African American',
    'Indo Jamaican|Asian Indian, Jamaican|Asian, Black or African American',
    'Indo Trinidadian or Tobagonian|Asian Indian, Trinidad and Tobaginian|Asian, Black or African American',
    'Indo West Indian|Asian Indian, West Indian|Asian, Black or African American',
    'Jamaican Indian|Jamaican, Asian Indian|Black or African American, Asian',
    'South African Indian|South African, Asian Indian|Black or African American, Asian',
    'Surinamese Indian|Surinamese, Asian Indian|Some Other Race and/or Ethnicity, Asian',
    'Trinidad and Tobago Indian|Trinidad and Tobaginian, Asian Indian|Black or African American, Asian'
    ] 

def adjust_multicode_terms(record_entry):
    
    record_entry_updated = record_entry
    
    for multicode_string in multicode_terms:
        multicode_term = multicode_string.split('|')[0].upper()
        if multicode_term not in record_entry:
            continue
        
        # check to make sure that term is captured for both groups/subgroups
        print(f'\n\nFound : "{multicode_term}" in entry')
        
        term_count = record_entry.count(multicode_term)
        print(f'... occurs {term_count} times')
              
        if term_count == 2:
            continue
        
        # update entry to have both groups/subgroups represented with the term
        multicode_groups = multicode_string.split('|')[2].upper()
        multicode_subgroups = multicode_string.split('|')[1].upper()
        multicode_string_to_fix = f'{multicode_groups} ({multicode_subgroups}:[{multicode_term}])'

        if multicode_string_to_fix not in record_entry:
            print('... PROBLEM: entry is more complicated than code can handle right now')    
        else:
            group1 = multicode_groups.split(',')[0].strip()
            group2 = multicode_groups.split(',')[1].strip()
            subgroup1 = multicode_subgroups.split(',')[0].strip()
            subgroup2 = multicode_subgroups.split(',')[1].strip()
            multicode_string_fixed = f'{group1} ({subgroup1}:[{multicode_term}]), {group2} ({subgroup2}:[{multicode_term}])'
            record_entry_updated = record_entry.replace(multicode_string_to_fix,multicode_string_fixed)
                
    return record_entry_updated

############################################################################### 
# load custom spreadsheets defining renaming dictionaries
xls_list = ['participant_race_terms_AMERICAN INDIAN OR ALASKA NATIVE_adjusted_standardized.xlsx',
            'participant_race_terms_ASIAN_adjusted_standardized.xlsx', 
            'participant_race_terms_BLACK OR AFRICAN AMERICAN_adjusted_standardized.xlsx', 
            'participant_race_terms_HISPANIC OR LATINO_adjusted_standardized.xlsx', 
            'participant_race_terms_MIDDLE EASTERN OR NORTH AFRICAN_adjusted_standardized.xlsx', 
            'participant_race_terms_NATIVE HAWAIIAN AND PACIFIC ISLANDER_standardized.xlsx', 
            'participant_race_terms_NON-STANDARD_adjusted_standardized.xlsx', 
            'participant_race_terms_SOME OTHER RACE AND OR ETHNICITY_adjusted_standardized.xlsx', 
            'participant_race_terms_WHITE_adjusted_standardized.xlsx'
            ]

def return_custom_dict(xls_list,output_path = None):
    # return dict of labels that have updated group and/or subgroups
    # the updated group and/or subgroups can include updates to '', indicating group/subgroup should be removed
    custom_dict = {}
    for xls in xls_list:
        
        # laod data
        if not output_path:
            xls_df = pd.read_excel(xls,dtype=str)
        else:
            xls_df = pd.read_excel(os.path.join(output_path,xls),dtype=str)
        xls_df = xls_df.fillna("")  
        
        # gather every label with updated group and/or subgroup
        # each label is a key in a dictionary
        # for each key, there is a list of group/subgroups to which that label belongs to
        # when we use the custom dict to update, we'll follow this logic:
        #  1. is the string in the keys of the custom dict?
        #       No --> no updates
        #       Yes --> updates
        #  2. are all groups/subgroups from the custom dict captured?
        #       No --> add groups/subgroups for the current string
        #       Yes --> no updates
        for row_index,row_data in xls_df.iterrows():

            # collect label and its data
            original_label = row_data['label'].replace(' (TERM)','').replace(' (GROUP)','').replace(' (SUBGROUP)','').strip()       
            label_group = row_data['PNAS Group'].upper()
            label_subgroup = row_data['PNAS Subgroup'].upper()
            
            # handle any rows with no updates
            if (label_group == '') & (label_subgroup == '') & (row_data['Remove'] != 'True'):
                continue # no updates
                
            # handle updates
            
            # add label to overarching custom dict 
            if original_label not in custom_dict.keys():
                custom_dict[original_label] = []
                
            # create label dict with any group and subgroup updates
            label_dict = {'group':label_group} # add new group to label_dict

            # handle any labels with no subgroup
            if (label_subgroup == '') & (row_data['Remove'] != 'True'):
                if (label_group!=''):
                    label_dict['original_level'] = row_data['level']
                    label_dict['new_level'] = row_data['PNAS Level']
                custom_dict[original_label].append(label_dict)
                continue

            # add subgroup to label_dict
            label_dict['subgroup'] = label_subgroup
            
            # add label dict to custom dict
            if (label_group!='') & (label_subgroup!=''):
                label_dict['original_level'] = row_data['level']
                label_dict['new_level'] = row_data['PNAS Level']
            custom_dict[original_label].append(label_dict)
            
    # clean up custom dict
    updates = []
    for label,group_list in custom_dict.items():
        if len(group_list)>1:
            # remove empty dicts
            new_group_list = [group_dict for group_dict in group_list if str(group_dict)!="{'group': '', 'subgroup': ''}"]
            if len(new_group_list)>=1:
                group_list = new_group_list 
            # else: need to keepy empty dict to make sure its removed properly
            # remove duplicate dicts
            group_list_of_strings = [str(group_dict) for group_dict in group_list]
            new_group_list_of_strings = list(set(group_list_of_strings))
            new_group_list = [ast.literal_eval(group_string) for group_string in new_group_list_of_strings]
            
            updates.append({label:new_group_list})
            
    for update_dict in updates:
        custom_dict.update(update_dict) 
        
    return custom_dict

custom_dict= return_custom_dict(xls_list,os.path.join(custom_list_path,'2_census_version_reviewed'))            

# review
level_transitions = []
for label,label_dicts in custom_dict.items():
    for label_dict in label_dicts:
        if 'original_level' in label_dict.keys():
            if label_dict['original_level'] != label_dict['new_level']:
                level_transitions.append(f"{label_dict['original_level']} --> {label_dict['new_level']}")
level_transitions=list(set(level_transitions))
print('Custom dictionary loaded')
print(f'... we can expect the following re-labeling transitions:\n{level_transitions}')    
           
###############################################################################   
def process_record_groups(record_entry):
    # Process standdardized entry to Group, Subgroup, Term
    
    # adjust any multicode terms
    record_entry = record_entry.strip()
    record_entry = adjust_multicode_terms(record_entry)
                
    record_dict = {}
    
    # while any(group in record_entry for group in reported_groups):
    while any(re.search(rf"\b{re.escape(group)}\b",record_entry) for group in reported_groups):    
        
        is_standard_group = False
        for reported_group in reported_groups:
            if record_entry.startswith(reported_group):
                group = reported_group 
                record_dict[group]={} # capture in record dict
                is_standard_group = True
            else:
                continue
            
            # remove the name of the group from record entry string
            record_entry = record_entry.replace(group,'',1) 
            while record_entry.startswith(' '):
                record_entry = record_entry[1:]    
            
            # process subgroup and terms
            if record_entry.startswith('('):
                # extract the current subgroup
                subgroup_entry = record_entry[1:].split(')',1)[0]
                
                # handle subgroup terms (bracketed)
                if '[' not in subgroup_entry:
                    # no bracketed terms to handle
                    subgroup_list = subgroup_entry.split(', ')
                    for subgroup in subgroup_list:
                        record_dict[group][subgroup.strip()]={} # capture in record dict                    
                
                else:
                    # capture bracketed terms    
                    subgroup_entry_clean=re.sub(":\[.*?\]","",subgroup_entry)
                    subgroup_list = subgroup_entry_clean.split(', ')
                
                    # extract the specific terms (in brackets)
                    for subgroup in subgroup_list:
                        record_dict[group][subgroup.strip()]={} # capture in record dict
                        
                        # remove the name of the subgroup from the string
                        subgroup_entry = subgroup_entry.replace(subgroup,'',1)
                        # process terms
                        if subgroup_entry.startswith(':['):
                            # extract terms for current subgroup
                            term_entry = subgroup_entry[2:].split(']',1)[0]
                            term_list = term_entry.split(',')
                            term_list = [term.strip() for term in term_list]
                            
                            record_dict[group][subgroup.strip()]=term_list
                            
                            # remove bracketed terms
                            subgroup_entry=re.sub(":\[.*?\]","",subgroup_entry,count=1)
                            while subgroup_entry.startswith(',') or subgroup_entry.startswith(' '):
                                subgroup_entry = subgroup_entry[1:]                 

                        
                # remove parentheses terms
                record_entry=re.sub("\(.*?\)","",record_entry,count=1) 
                while record_entry.startswith(',') or record_entry.startswith(' '):
                    record_entry = record_entry[1:]   
                    
        # handle non-standard term
        if not is_standard_group:
            # capture non-standard term
            term_entry = record_entry.split(', ',1)[0]
            term_entry = term_entry.replace(' (**NON-STANDARD**)','')
            record_dict['NON-STANDARD'] = {term_entry:{}}
            # remove non-standard term
            record_entry = record_entry.split(', ',1)[-1]
            
    return record_dict
    
    
###############################################################################  
# process every record, creating a dict for each record
record_dict_list = []
for row_index,row_data in standard_counts_df_by_record.iterrows():

    if row_data['NOT REPORTED']: # capture records that had no race metadata
        record_dict_list.append({'NOT REPORTED':{}})
        continue
    
    elif row_data['NON-STANDARD']: # capture records that only had non-standard (non-race) metadata
        record_dict_list.append({'NON-STANDARD':{}})
        continue
    
    record_entry = row_data['race']
            
    # Process the details of the record
    record_dict = process_record_groups(record_entry)
    record_dict_list.append(record_dict)

############################################################################### 
# update data according to custom dict
# round 1: update any records with terms captured
terms_missing_from_custom_dict = []
updated_record_dict_list = []
for record_index,record_dict in enumerate(record_dict_list):
    
    record_dict_copy = record_dict.copy()
    record_dict_updates = {}
    
    for group in record_dict.keys():  

        for subgroup in record_dict[group].keys():  

            if len(record_dict[group][subgroup])==0:
                continue
            
            for term in record_dict[group][subgroup]:
                
                term = term.strip()
                
                # check for term updates
                if term in custom_dict.keys():
                    update_list = custom_dict[term]
                    
                    # make term updates
                    for update_dict in update_list:
                        
                        if 'original_level' in update_dict.keys():
                            original_level = update_dict['original_level']
                            if original_level != 'term':
                                continue 
                            
                        if 'group' in update_dict.keys():
                            updated_group = update_dict['group']

                        else:
                            updated_group = group

                        if 'subgroup' in update_dict.keys():
                            updated_subgroup = update_dict['subgroup']

                        else:
                            updated_subgroup = subgroup

                        
                        if updated_group not in record_dict_updates.keys():
                            record_dict_updates[updated_group]={}
                            
                        if updated_subgroup not in record_dict_updates[updated_group].keys():
                            record_dict_updates[updated_group][updated_subgroup]=[]
                            
                        record_dict_updates[updated_group][updated_subgroup].append(term)
                else:
                    terms_missing_from_custom_dict.append(term)

    updated_record_dict_list.append(record_dict_updates)
    
print('\nUpdated entries that had terms included')
if terms_missing_from_custom_dict:
    terms_missing_from_custom_dict = list(set(terms_missing_from_custom_dict))
    print(f'... could not find these terms in custom dict:\n {terms_missing_from_custom_dict}')

# round 2: update any records with only subgroups
subgroups_missing_from_custom_dict = []
for record_index,record_dict in enumerate(record_dict_list):
    
    updated_record_dict = updated_record_dict_list[record_index] 
    
    record_dict_copy = record_dict.copy()
    record_dict_updates = {}
    
    for group in record_dict.keys():  

        for subgroup in record_dict[group].keys():  

            if len(record_dict[group][subgroup])>0: # skip entries with terms
                continue
            
            subgroup = subgroup.strip() 
            
            # check for subgroup updates
            if subgroup in custom_dict.keys():
                update_list = custom_dict[subgroup]

                # make subgroup updates
                for update_dict in update_list:
                    
                    if 'original_level' in update_dict.keys():
                        original_level = update_dict['original_level']
                        if original_level != 'subgroup':
                            continue 
                            
                    if 'group' in update_dict.keys():
                        updated_group = update_dict['group']

                    else:
                        updated_group = group

                    if 'subgroup' in update_dict.keys():
                        updated_subgroup = update_dict['subgroup']
                    else:
                        updated_subgroup = subgroup
                
                    if updated_group not in record_dict_updates.keys():
                        record_dict_updates[updated_group]={}
                    if updated_subgroup not in record_dict_updates[updated_group].keys():
                        record_dict_updates[updated_group][updated_subgroup]=[]
                    if update_dict['new_level'] == 'term':
                        record_dict_updates[updated_group][updated_subgroup].append(subgroup)
                        
            else:
                subgroups_missing_from_custom_dict.append(subgroup)
                # print(f'COULD NOT FIND SUBGROUP IN CUSTOM DICT:   {subgroup}')
    
    if len(record_dict_updates)>0:
        for group_key,subgroup_dicts in record_dict_updates.items():
            if group_key not in updated_record_dict.keys():
                updated_record_dict.update({group_key:subgroup_dicts})
            else:
                for subgroup_key,value in subgroup_dicts.items():
                    if subgroup_key not in updated_record_dict[group_key].keys():
                        updated_record_dict[group_key].update({subgroup_key:value})
                    else:
                        term_list = updated_record_dict[group_key][subgroup_key]
                        term_list.extend(record_dict_updates[group_key][subgroup_key])
                        updated_record_dict[group_key][subgroup_key] = term_list 
                        
        updated_record_dict_list[record_index] = updated_record_dict
    
print('\nUpdated entries that had subgroups included (no terms)')
if subgroups_missing_from_custom_dict:
    subgroups_missing_from_custom_dict = list(set(subgroups_missing_from_custom_dict))
    print(f'... could not find these subgroups in custom dict:\n {subgroups_missing_from_custom_dict}')

# round 3: update any records with only groups
groups_missing_from_custom_dict=[]
for record_index,record_dict in enumerate(record_dict_list):
    
    updated_record_dict = updated_record_dict_list[record_index] 
    
    record_dict_copy = record_dict.copy()
    record_dict_updates = {}
    
    for group in record_dict.keys():  
        
        if len(record_dict[group])>0: # skip entries with subgroups
            continue 
        
        group = group.strip()

        # check for group updates
        if group in custom_dict.keys():
            update_list = custom_dict[group]
        
            # make group updates
            for update_dict in update_list:
                    
                if 'original_level' in update_dict.keys():
                    original_level = update_dict['original_level']
                    if original_level != 'group':
                        continue                 
                
                if 'group' in update_dict.keys():
                    updated_group = update_dict['group']
                else:
                    updated_group = group
    
                if updated_group not in record_dict_updates.keys():
                    record_dict_updates[updated_group]={}
                if update_dict['new_level'] == 'subgroup':
                    if group not in record_dict_updates[updated_group].keys():
                        record_dict_updates[updated_group][group]=[]
        else:
            if (group != 'NOT REPORTED') & (group != 'NON-STANDARD'):
                groups_missing_from_custom_dict.append(group)
            
    if len(record_dict_updates)>0:
        for group_key,value in record_dict_updates.items():
            if group_key not in updated_record_dict.keys():
                updated_record_dict.update({group_key:value})
            else:
                print('!!! UNEXPECTED !!!')
        
        updated_record_dict_list[record_index] = updated_record_dict
    
    # fill-in any remaining entries
    if updated_record_dict_list[record_index]=={}:
        updated_record_dict_list[record_index]=record_dict
        
print('\nUpdated entries that had groups included (no subgroups or terms)')
if groups_missing_from_custom_dict:
    groups_missing_from_custom_dict = list(set(groups_missing_from_custom_dict))
    print(f'... could not find these groups in custom dict:\n {groups_missing_from_custom_dict}')


###############################################################################
# QA Updates: make sure all terms and subgroups were captured
# Create a list of words to look for
# Count number of occurrences in original record dicts
# Count number of occurrences in updated record dicts
# Do they match?

qa_words = ['Afro-Latino',
            'African',
            'Nigerian',
            'Middle Eastern or North African',
            'Middle Eastern',
            'Asian',
            'Other Asian',
            'Indian',
            'Black',
            'Blaxican',
            'Black or African American',
            'African American',
            'Negro',
            'Caribbean',
            'Dominican',
            'Hispanic',
            'Latina',
            'Latino',
            'Mixed',
            'American Indian or Alaska Native',
            'Native North American',
            'Alaskan Native',
            'Native Hawaiian and Pacific Islander',
            'Jewish',
            'Raza',
            'White',
            'Caucasian',
            'Armenian',
            'Italian',
            'French']
qa_words = [qa_word.upper() for qa_word in qa_words]

qa_record_group_counts = []
qa_record_subgroup_counts = []
qa_record_term_counts = []

qa_record_updated_group_counts = []
qa_record_updated_subgroup_counts = []
qa_record_updated_term_counts = []

for record_index in np.arange(len(record_dict_list)):
    
    ### process original record dict ###
    
    record_dict = record_dict_list[record_index]
    
    # gather all group labels for this record
    group_keys = list(record_dict.keys())

    # initiatlize the dict to count word occurences in group labels for this record
    group_count_dict = {}
    for qa_word in qa_words:
        group_count_dict[qa_word]=0
    
    # count word occurences in group labels for this record
    for group_key in group_keys:
        group_key = group_key.strip()
        for qa_word in qa_words:
            qa_word = qa_word.strip()
            if group_key == qa_word:
                group_count_dict[qa_word] += 1
    
    # add counts of qa words in record groups to list
    qa_record_group_counts.append(group_count_dict)
    
    # initiatlize the dict to count word occurences in subgroup labels for this record
    subgroup_count_dict = {}
    for qa_word in qa_words:
        subgroup_count_dict[qa_word]=0
    
    # count word occurences in subgroup labels for this record
    for group_key,subgroup_dict in record_dict.items():
        subgroup_keys = list(subgroup_dict.keys())
        if len(subgroup_keys)<1:
            continue
        for subgroup_key in subgroup_keys:
            subgroup_key = subgroup_key.strip()
            for qa_word in qa_words:
                qa_word = qa_word.strip()
                if subgroup_key == qa_word:
                    subgroup_count_dict[qa_word] += 1        
 
    # add counts of qa words in record subgroups to list
    qa_record_subgroup_counts.append(subgroup_count_dict)
    
    # initialize the dict to count word occurences in term labels for this record
    term_count_dict = {}
    for qa_word in qa_words:
        term_count_dict[qa_word]=0
        
    # count word occurences in term labels for this record
    for group_key,subgroup_dict in record_dict.items():
        subgroup_keys = list(subgroup_dict.keys())
        for subgroup_key in subgroup_keys:
            term_list = subgroup_dict[subgroup_key]
            if len(term_list)<1:
                continue
            for term in term_list:
                term = term.strip()
                for qa_word in qa_words:
                    qa_word = qa_word.strip()
                    if term == qa_word:
                        term_count_dict[qa_word] += 1      

    # add counts of qa words in record terms to list
    qa_record_term_counts.append(term_count_dict)
 
    #### process updated record dict ###
    
    record_dict = updated_record_dict_list[record_index]
    
    # gather all group labels for this record
    group_keys = list(record_dict.keys())

    # initiatlize the dict to count word occurences in group labels for this record
    group_count_dict = {}
    for qa_word in qa_words:
        group_count_dict[qa_word]=0
    
    # count word occurences in group labels for this record
    for group_key in group_keys:
        group_key = group_key.strip()
        for qa_word in qa_words:
            qa_word = qa_word.strip()
            if group_key == qa_word:
                group_count_dict[qa_word] = 1
    
    # add counts of qa words in record groups to list
    qa_record_updated_group_counts.append(group_count_dict)
    
    # initiatlize the dict to count word occurences in subgroup labels for this record
    subgroup_count_dict = {}
    for qa_word in qa_words:
        subgroup_count_dict[qa_word]=0
    
    # count word occurences in subgroup labels for this record
    for group_key,subgroup_dict in record_dict.items():
        subgroup_keys = list(subgroup_dict.keys())
        if len(subgroup_keys)<1:
            continue
        for subgroup_key in subgroup_keys:
            subgroup_key = subgroup_key.strip()
            for qa_word in qa_words:
                qa_word = qa_word.strip()
                if subgroup_key == qa_word:
                    subgroup_count_dict[qa_word] = 1        
 
    # add counts of qa words in record subgroups to list
    qa_record_updated_subgroup_counts.append(subgroup_count_dict)
    
    # initialize the dict to count word occurences in term labels for this record
    term_count_dict = {}
    for qa_word in qa_words:
        term_count_dict[qa_word]=0
        
    # count word occurences in term labels for this record
    for group_key,subgroup_dict in record_dict.items():
        subgroup_keys = list(subgroup_dict.keys())
        for subgroup_key in subgroup_keys:
            term_list = subgroup_dict[subgroup_key]
            if len(term_list)<1:
                continue
            for term in term_list:
                term = term.strip()
                for qa_word in qa_words:
                    qa_word = qa_word.strip()
                    if term == qa_word:
                        term_count_dict[qa_word] = 1      

    # add counts of qa words in record terms to list
    qa_record_updated_term_counts.append(term_count_dict)        

# make qa word count df for original records
qa_record_group_counts_df = pd.DataFrame(qa_record_group_counts)
qa_record_subgroup_counts_df = pd.DataFrame(qa_record_subgroup_counts)
qa_record_term_counts_df = pd.DataFrame(qa_record_term_counts)

# get total number of records with each qa word
qa_record_group_sums = qa_record_group_counts_df.sum(axis=0)
qa_record_subgroup_sums = qa_record_subgroup_counts_df.sum(axis=0)
qa_record_term_sums = qa_record_term_counts_df.sum(axis=0)

# join series
qa_record_counts_df = pd.concat([qa_record_group_sums,
                                 qa_record_subgroup_sums,
                                 qa_record_term_sums],
                                keys = ['group','subgroup','term'],
                                axis=1)

# make qa word count df for updated records
qa_record_updated_group_counts_df = pd.DataFrame(qa_record_updated_group_counts)
qa_record_updated_subgroup_counts_df = pd.DataFrame(qa_record_updated_subgroup_counts)
qa_record_updated_term_counts_df = pd.DataFrame(qa_record_updated_term_counts)  
   
# get total number of updated records with each qa word
qa_record_updated_group_sums = qa_record_updated_group_counts_df.sum(axis=0)
qa_record_updated_subgroup_sums = qa_record_updated_subgroup_counts_df.sum(axis=0)
qa_record_updated_term_sums = qa_record_updated_term_counts_df.sum(axis=0)

# join series
qa_record_updated_counts_df = pd.concat([qa_record_updated_group_sums,
                                 qa_record_updated_subgroup_sums,
                                 qa_record_updated_term_sums],
                                keys = ['group','subgroup','term'],
                                axis=1)

###############################################################################     
# Reformat data for plotting
reported_term_dict_list = [] # reformat data so that each term gets its own row
group_reported_term_dict = {} # reformat data to count by group: subgroup: term
# for record_index,record_dict in enumerate(record_dict_list):
for record_index,record_dict in enumerate(updated_record_dict_list):
    
    group_keys = record_dict.keys()
    
    if not group_keys:
        continue 
    
    for group_key in group_keys:
        group= group_key.strip()
        reported_term_dict_list.append({'record_number':record_index, 
                                        'term':group,
                                        'level':'group'})
        
        if group not in group_reported_term_dict:
            group_reported_term_dict[group] = {'count':1,
                                               'subgroups':{}}
        else:
            group_reported_term_dict[group]['count']+=1
        
        subgroup_keys = record_dict[group_key].keys()
        
        if not subgroup_keys:
            continue 
        
        for subgroup_key in subgroup_keys:
            subgroup= subgroup_key.strip()
            reported_term_dict_list.append({'record_number':record_index, 
                                            'term':subgroup,
                                            'level':'subgroup'})     
            
            if subgroup not in group_reported_term_dict[group]['subgroups']:
                group_reported_term_dict[group]['subgroups'][subgroup] = {'count':1,
                                                   'terms':{}}
            else:
                group_reported_term_dict[group]['subgroups'][subgroup]['count'] += 1
        
            term_list = record_dict[group_key][subgroup_key]
            if not term_list:
                continue 
            
            for term in term_list:
                term=term.strip()
                reported_term_dict_list.append({'record_number':record_index, 
                                                'term':term,
                                                'level':'term'})                  

                if term not in group_reported_term_dict[group]['subgroups'][subgroup]['terms']:
                    group_reported_term_dict[group]['subgroups'][subgroup]['terms'][term] = {'count':1}   
                else:
                    group_reported_term_dict[group]['subgroups'][subgroup]['terms'][term]['count'] += 1 
                    
reported_term_df = pd.DataFrame(reported_term_dict_list)
        
# Plot each group with its subgroup and subgroup terms

for group in group_reported_term_dict.keys():
    
    plot_dict_list = [] # level, term, value, order
    order_counter = 0
    
    # get the Group label data
    group_dict = group_reported_term_dict[group]
    group_count = group_dict['count'] # This is the first bar to plot
    # add to list
    plot_dict_list.append({'level':'group',
                           'label':f'{group} (GROUP)',
                           'count':group_count,
                           'order':order_counter})
    order_counter+=1
    # get the Subgroup label data
    subgroup_counter = 0
    for subgroup in group_dict['subgroups'].keys():
        # get the Subgroup label data
        subgroup_dict = group_dict['subgroups'][subgroup]
        subgroup_count = subgroup_dict['count']
        # add to list
        plot_dict_list.append({'level':'subgroup',
                               'label':f'{subgroup} (SUBGROUP)',
                               'count':subgroup_count,
                               'order':order_counter})  
        order_counter+=1
        subgroup_counter += subgroup_count
        
        term_counter = 0
        for term in subgroup_dict['terms'].keys():
            # get the term label data
            term_dict = subgroup_dict['terms'][term]
            term_count = term_dict['count']
            # add to list
            plot_dict_list.append({'level':'term',
                                   'label':f'{term} (TERM)',
                                   'count':term_count,
                                   'order':order_counter})   
            order_counter+=1
            term_counter += term_count
    
    # PLOT
    plot_df = pd.DataFrame(plot_dict_list)
    plot_df.to_excel(os.path.join(output_path,'3_final_version',f'participant_race_terms_{group}__UPDATED.xlsx'.replace('/',' ')),index=False)
    
    fig,axs = plt.subplots(figsize=(10, 20))
    ax = sns.barplot(
        data=plot_df,
        x='count',
        y='label',
        hue='level',
        order=plot_df['label'],   # forces the y-axis order to match your 'order' column
        dodge=False,                 # keeps bars on the same row rather than splitting by hue
        ax=axs
    )
    
    for container in ax.containers:
        ax.bar_label(container,fmt='%d',label_type='edge',padding=5)
        
    for label in ax.get_yticklabels():
        if 'GROUP' in label.get_text():
            label.set_fontweight('bold')
        else:
            label.set_fontweight('normal')
        if '(GROUP)' in label.get_text():
            label.set_fontsize(16)
    plt.legend(loc='lower right')       
    plt.tight_layout(pad=2.5, w_pad=2.5, h_pad=2.5)
    
    plt.savefig(os.path.join(output_path,'3_final_version',f'participant_race_terms_{group}__UPDATED.png'.replace('/',' ')), pad_inches=0.5)

############################################################################### 

# Condense to final group/subgroup format for manuscript
# List the overarching group name and any subgroups to call out according to count
# use empty list to include all available, use None to exclude using any subgroups
min_count = 5 # minimum number of individuals in a subgroup to be listed/separated out
final_groups_dict = {
    'African':None, # use empty list to include all available, use None to exclude using any subgroups
    
    'Arab American, Middle Eastern, Or North African':None, # use empty list to include all available, use None to exclude using any subgroups
    
    'Asian Or Asian American':['Central Asian',
                               'East Asian',
                               'South Asian',
                               'Southeast Asian'],   
    'Black Or African American':None, # NONE? # use empty list to include all available, use None to exclude using any subgroups
    
    'Caribbean':None, # use empty list to include all available, use None to exclude using any subgroups
    
    'Hispanic, Latino, Or Spanish':None, # use empty list to include all available, use None to exclude using any subgroups
 

    'Multiracial Or Multiethnic':None, # use empty list to include all available, use None to exclude using any subgroups
    

    'Native American Or Alaska Native':['Indigenous Peoples of Latin America',
                                        'Native North American'],
    'Native Hawaiian Or Pacific Islander':None, # Native Hawaiian? # use empty list to include all available, use None to exclude using any subgroups
    
    'No Ethnic, Racial, Or National Origins Reported':['Not Reported','Non-Standard'], #***combine these groups into new group***
    
    'Not Listed Elsewhere':[    'Creole',
                                'Guyanese',
                                'Jewish'],
    
    'White Or European American':['Central and Eastern European',
                                  'Northern European',
                                  'Southern European',
                                  'Western European']
    # 'Not Reported':None, # use empty list to include all available, use None to exclude using any subgroups
    # 'Non-Standard':None # use empty list to include all available, use None to exclude using any subgroups
    }
final_groups_list = [group.upper() for group in list(final_groups_dict.keys())]
    
plot_dict_list=[]
# for group in ordered_group_reported_term_dict.keys():
for group in final_groups_dict.keys():
    group=group.upper()
    print(f'\nPreparing to plot :: {group}')
    # plot_dict_list = [] # level, term, value, order
    order_counter = 0
    
    if group.title() == 'No Ethnic, Racial, Or National Origins Reported':
        group_count = 0
        for group_part in final_groups_dict[group.title()]:
            if group_part.upper() not in group_reported_term_dict.keys():
                print(f'{group_part.upper()} not in group_reported_term_dict')
                continue
            group_dict = group_reported_term_dict[group_part.upper()]
            group_count += group_dict['count']
        plot_dict_list.append({'level':'group',
                               'label':rf'{group}',
                               'count':group_count,
                               'order':order_counter})
        order_counter+=1
        continue
    
    # get the Group label data
    group_dict = group_reported_term_dict[group]
    group_count = group_dict['count'] # This is the first bar to plot
    # confirm we want to include the group
    if group not in final_groups_list:
        continue
    # add to list
    plot_dict_list.append({'level':'group',
                           'label':rf'{group}',
                           'count':group_count,
                           'order':order_counter})
    order_counter+=1
    # get the Subgroup label data
    subgroup_counter = 0
    subgroup_keys = list(group_dict['subgroups'].keys())
    subgroup_keys.sort() # sort alphabetical
    for subgroup in subgroup_keys:
        # get the Subgroup label data
        subgroup_dict = group_dict['subgroups'][subgroup]
        subgroup_count = subgroup_dict['count']
        # confirm we want to include the group
        final_subgroups_list = final_groups_dict[group.title()]
        if final_subgroups_list is None:
            continue
        if final_subgroups_list:
            final_subgroups_list = [subgroup.upper() for subgroup in final_subgroups_list]
            if subgroup not in final_subgroups_list:
                print(f'{subgroup} not in final subgroups list for {group}')
                continue
        if subgroup_count < min_count:
            continue
        # add to list
        plot_dict_list.append({'level':'subgroup',
                               'label':f'{subgroup.title()}',
                               'count':subgroup_count,
                               'order':order_counter})  
        order_counter+=1
        subgroup_counter += subgroup_count

# PLOT
print('\nBeginning final version plot...')
plot_df = pd.DataFrame(plot_dict_list)

fig,axs = plt.subplots(figsize=(9.5,6)) # figsize = (width, height) in inches
ax = sns.barplot(
    data=plot_df,
    x='count',
    y='label',
    hue='level',
    order=plot_df['label'],   # forces the y-axis order to match your 'order' column
    dodge=False,                 # keeps bars on the same row rather than splitting by hue
    ax=axs
)

plt.tick_params(axis='both', labelsize=12)
plt.xlabel('Number of Participants',fontsize=12)
plt.xlim(0,record_count) # manually expand x-axis to fit bar labels
ax.xaxis.set_major_formatter(ticker.StrMethodFormatter("{x:,.0f}"))
plt.ylabel('')
# make bar labels
row_labels=[]
for row_index,row_dict in enumerate(plot_dict_list):
    
    row_count = row_dict['count']
    row_percentage = np.round(row_count/record_count*100,1)
    row_label = f'{row_count:,.0f} ({row_percentage}%)'

    row_labels.append(row_label)

    
for row_index,container in enumerate(ax.containers):
    ax.bar_label(container,labels=row_labels,label_type='edge',padding=5,fontsize=11,fontweight='normal')

for label in ax.get_yticklabels():
    label_text = label.get_text()
    if label_text in final_groups_list:
        label.set_fontweight('bold')
    else:
        label.set_fontweight('normal')
    if label_text in final_groups_list:
        label.set_fontsize(12)
    else:
        label.set_fontsize(12)    
ax.get_legend().remove()
plt.tight_layout(pad=2.5, w_pad=2.5, h_pad=2.5)
print('  Done!')

plt.savefig(os.path.join(output_path,'3_final_version',f'participant_race_summary.png'.replace('/',' ')), pad_inches=0.5)

# PLOT with log scale
fig,axs = plt.subplots(figsize=(9.5,6)) # figsize = (width, height) in inches
ax = sns.barplot(
    data=plot_df,
    x='count',
    y='label',
    hue='level',
    order=plot_df['label'],   # forces the y-axis order to match your 'order' column
    dodge=False,                 # keeps bars on the same row rather than splitting by hue
    ax=axs
)
ax.set_xscale('log') 
plt.tick_params(axis='both', labelsize=12)
plt.xlabel('Number of Participants',fontsize=12)
plt.xlim(0,10e6) # manually expand x-axis to fit bar labels
plt.ylabel('')
# make bar labels
row_labels=[]
for row_index,row_dict in enumerate(plot_dict_list):
    
    row_count = row_dict['count']
    row_percentage = np.round(row_count/record_count*100,1)
    row_label = f'{row_count:,.0f} ({row_percentage}%)'
    row_labels.append(row_label)

for row_index,container in enumerate(ax.containers):
    ax.bar_label(container,labels=row_labels,label_type='edge',padding=5,fontsize=11,fontweight='normal')

for label in ax.get_yticklabels():
    label_text = label.get_text()
    if label_text in final_groups_list:
        label.set_fontweight('bold')
    else:
        label.set_fontweight('normal')
    if label_text in final_groups_list:
        label.set_fontsize(12)
    else:
        label.set_fontsize(12)
    
ax.get_legend().remove()
plt.tight_layout(pad=1.5, w_pad=1.5, h_pad=1.5)
print('  Done!')

plt.savefig(os.path.join(output_path,'3_final_version',f'participant_race_summary_logx.png'.replace('/',' ')), pad_inches=0.5)


# SAVE TO LATEX
plot_df['percentage'] = plot_df['count']/record_count*100
formatters = {
    'label': lambda x: str(x),                  # Ensure string
    'count': lambda x: f"{int(round(x)):,}",      # Integer formatting
    'percentage': lambda x: f"{x:.1f}"          # Float as percentage with 2 decimals
}
plot_latex = plot_df.to_latex(columns=['label','count','percentage'],
                 header=['Group','Participant Count','Percent Total Participants (%)'],
                 index=False,
                 formatters=formatters,
                 float_format="{:.1f}".format,
                 column_format='rcc')
with open(os.path.join(output_path,'3_final_version',f'participant_race_summary.txt'.replace('/',' ')),'w') as f:
    f.write(plot_latex)