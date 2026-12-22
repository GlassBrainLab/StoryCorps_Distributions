# -*- coding: utf-8 -*-
"""
This script cleans metadata fields.
"Cleaning" includes replacing or removing any values that are not appropriate for the given field. 
During cleaning, we also add a "gender_gbl" field to be distinct form "sex_gbl".

- If field/value was not available: None-gbl
- If field/value was removed: Removed-gbl

A new metadata dictionary (JSON) is saved out after cleaning.

UPDATES:
- 12/22/2026 (AO): created public release version

"""

#%% Import

import json
import pandas as pd
import copy
import os
from datetime import datetime, timezone
from unidecode import unidecode

import seaborn as sns
from matplotlib import pyplot as plt

#%% User-defined

input_file = '/your_path_here/interview_metadata/interview_metadata.json' # Path to original metadata json
output_path = '/your_path_here/interview_metadata_cleaning/1_clean' # Path to save cleaned json to

taxonomy_file = '/your_path_here/interview_metadata/taxonomy_dict.json' # Path to StoryCorps Archive taxonomies, that key different values (downloaded from StoryCorps)


#%% Setup

# fields that have been reviewed and script developed to clean
cleaned_fields = [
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

#%% Special definitions
countries_and_code = {
          'AFGHANISTAN': 'AF','ALBANIA': 'AL','ALGERIA': 'DZ',
          'AMERICAN SAMOA': 'AS', 'ANDORRA': 'AD', 'ANGOLA': 'AO', 
          'ANGUILLA': 'AI', 'ANTARCTICA': 'AQ', 'ANTIGUA AND BARBUDA': 'AG',
          'ARGENTINA': 'AR', 'ARMENIA': 'AM', 'ARUBA': 'AW',
          'AUSTRALIA': 'AU', 'AUSTRIA': 'AT', 'AZERBAIJAN': 'AZ',
          'BAHAMAS': 'BS', 'BAHRAIN': 'BH', 'BANGLADESH': 'BD', 'BARBADOS': 'BB',
          'BELARUS': 'BY', 'BELGIUM': 'BE', 'BELIZE': 'BZ', 'BENIN': 'BJ',
          'BERMUDA': 'BM', 'BHUTAN': 'BT', 'BOLIVIA': 'BO',
          'BOSNIA AND HERZEGOVINA': 'BA', 'BOTSWANA': 'BW', 
          'BOUVET ISLAND': 'BV', 'BRAZIL': 'BR',
          'BRITISH INDIAN OCEAN TERRITORY': 'IO','BRUNEI DARUSSALAM': 'BN',
          'BULGARIA': 'BG','BURKINA FASO': 'BF','BURUNDI': 'BI',
          'CAMBODIA': 'KH','CAMEROON': 'CM','CANADA': 'CA','CAPE VERDE': 'CV',
          'CAYMAN ISLANDS': 'KY','CENTRAL AFRICAN REPUBLIC': 'CF','CHAD': 'TD',
          'CHILE': 'CL','CHINA': 'CN','CHRISTMAS ISLAND': 'CX',
          'COCOS (KEELING) ISLANDS': 'CC','COLOMBIA': 'CO','COMOROS': 'KM',
          'CONGO': 'CG','CONGO, THE DEMOCRATIC REPUBLIC OF': 'CD',
          'COOK ISLANDS': 'CK','COSTA RICA': 'CR', "CÃ”TE D'IVOIRE": 'CI',
          'CROATIA': 'HR','CUBA': 'CU','CYPRUS': 'CY','CZECH REPUBLIC': 'CZ',
          'DENMARK': 'DK','DJIBOUTI': 'DJ','DOMINICA': 'DM',
          'DOMINICAN REPUBLIC': 'DO','ECUADOR': 'EC','EGYPT': 'EG',
          'EL SALVADOR': 'SV','EQUATORIAL GUINEA': 'GQ','ERITREA': 'ER',
          'ESTONIA': 'EE','ETHIOPIA': 'ET','FALKLAND ISLANDS (MALVINAS)': 'FK',
          'FAROE ISLANDS': 'FO','FIJI': 'FJ','FINLAND': 'FI','FRANCE': 'FR',
          'FRENCH GUIANA': 'GF','FRENCH POLYNESIA': 'PF',
          'FRENCH SOUTHERN TERRITORIES': 'TF','GABON': 'GA','GAMBIA': 'GM',
          'GEORGIA': 'GE','GERMANY': 'DE','GHANA': 'GH','GIBRALTAR': 'GI',
          'GREECE': 'GR','GREENLAND': 'GL','GRENADA': 'GD','GUADELOUPE': 'GP',
          'GUAM': 'GU','GUATEMALA': 'GT','GUINEA': 'GW','GUYANA': 'GY',
          'HAITI': 'HT','HEARD ISLAND AND MCDONALD ISLANDS': 'HM',
          'HONDURAS': 'HN','HONG KONG': 'HK','HUNGARY': 'HU',
          'ICELAND': 'IS','INDIA': 'IN','INDONESIA': 'ID',
          'IRAN, ISLAMIC REPUBLIC OF': 'IR','IRAQ': 'IQ','IRELAND': 'IE',
          'ISRAEL': 'IL','ITALY': 'IT','JAMAICA': 'JM','JAPAN': 'JP',
          'JORDAN': 'JO','KAZAKHSTAN': 'KZ','KENYA': 'KE','KIRIBATI': 'KI',
          "NORTH KOREA": '','SOUTH KOREA': '','KUWAIT': 'KW','KYRGYZSTAN': 'KG',
          "LAO PEOPLE'S DEMOCRATIC REPUBLIC": 'LA','LATVIA': 'LV','LEBANON': 'LB',
          'LESOTHO': 'LS','LIBERIA': 'LR','LIBYAN ARAB JAMAHIRIYA': 'LY',
          'LIECHTENSTEIN': 'LI','LITHUANIA': 'LT','LUXEMBOURG': 'LU',
          'MACAO': 'MO', 'MACEDONIA, THE FORMER YUGOSLAV REPUBLIC OF': 'MK',
          'MADAGASCAR': 'MG','MALAWI': 'MW','MALAYSIA': 'MY','MALDIVES': 'MV',
          'MALI': 'ML','MALTA': 'MT','MARSHALL ISLANDS': 'MH','MARTINIQUE': 'MQ',
          'MAURITANIA': 'MR','MAURITIUS': 'MU','MAYOTTE': 'YT','MEXICO': 'MX',
          'MICRONESIA, FEDERATED STATES OF': 'FM','MOLDOVA, REPUBLIC OF': 'MD',
          'MONACO': 'MC','MONGOLIA': 'MN','MONTSERRAT': 'MS',
          'MOROCCO': 'MA','MOZAMBIQUE': 'MZ','MYANMAR': 'MM','NAMIBIA': 'NA',
          'NAURU': 'NR','NEPAL': 'NP','NETHERLANDS': 'NL',
          'NETHERLANDS ANTILLES': 'AN','NEW CALEDONIA': 'NC',
          'NEW ZEALAND': 'NZ','NICARAGUA': 'NI','NIGER': 'NE','NIGERIA': 'NG',
          'NIUE': 'NU','NORFOLK ISLAND': 'NF','NORTHERN MARIANA ISLANDS': 'MP',
          'NORWAY': 'NO','OMAN': 'OM','PAKISTAN': 'PK','PALAU': 'PW',
          'PALESTINIAN TERRITORY, OCCUPIED': 'PS','PANAMA': 'PA',
          'PAPUA NEW GUINEA': 'PG','PARAGUAY': 'PY','PERU': 'PE',
          'PHILIPPINES': 'PH','PITCAIRN': 'PN','POLAND': 'PL','PORTUGAL': 'PT',
          'PUERTO RICO': 'PR','QATAR': 'QA','RÃ‰UNION': 'RE','ROMANIA': 'RO',
          'RUSSIAN FEDERATION': 'RU','RWANDA': 'RW','SAINT HELENA': 'SH',
          'SAINT KITTS AND NEVIS': 'KN','SAINT LUCIA': 'LC',
          'SAINT PIERRE AND MIQUELON': 'PM','SAINT VINCENT AND THE GRENADINES': 'VC',
          'SAMOA': 'WS','SAN MARINO': 'SM','SAO TOME AND PRINCIPE': 'ST',
          'SAUDI ARABIA': 'SA', 'SENEGAL': 'SN', 'SERBIA AND MONTENEGRO': 'CS',
          'SEYCHELLES': 'SC','SIERRA LEONE': 'SL','SINGAPORE': 'SG',
          'SLOVAKIA': 'SK','SLOVENIA': 'SI','SOLOMON ISLANDS': 'SB',
          'SOMALIA': 'SO','SOUTH AFRICA': 'ZA',
          'SOUTH GEORGIA AND SOUTH SANDWICH ISLANDS': 'GS','SPAIN': 'ES',
          'SRI LANKA': 'LK','SUDAN': 'SD','SURINAME': 'SR',
          'SVALBARD AND JAN MAYEN': 'SJ','SWAZILAND': 'SZ','SWEDEN': 'SE',
          'SWITZERLAND': 'CH','SYRIAN ARAB REPUBLIC': 'SY',
          'TAIWAN, PROVINCE OF CHINA': 'TW','TAJIKISTAN': 'TJ',
          'TANZANIA, UNITED REPUBLIC OF': 'TZ', 'THAILAND': 'TH',
          'TIMOR': 'TL', 'TOGO': 'TG','TOKELAU': 'TK','TONGA': 'TO',
          'TRINIDAD AND TOBAGO': 'TT', 'TUNISIA': 'TN','TURKEY': 'TR',
          'TURKMENISTAN': 'TM', 'TURKS AND CAICOS ISLANDS': 'TC',
          'TUVALU': 'TV','UGANDA': 'UG','UKRAINE': 'UA',
          'UNITED ARAB EMIRATES': 'AE', 'UNITED KINGDOM': 'GB',
          'UNITED STATES': 'US', 'UNITED STATES MINOR OUTLYING ISLANDS': 'UM',
          'URUGUAY': 'UY','UZBEKISTAN': 'UZ','VANUATU': 'VU','VIETNAM': 'VN',
          'VIRGIN ISLANDS, BRITISH': 'VG','VIRGIN ISLANDS, U.S.': 'VI',
          'WALLIS AND FUTUNA': 'WF','WESTERN SAHARA': 'EH',
          'YEMEN': 'YE','ZIMBABWE': 'ZW','ZIMBABWE RHODESIA': ''
        }
        
        # without georgia
state_names=["Alabama", "Alaska", "Arizona", "Arkansas", "California",
        "Colorado", "Connecticut", "Delaware", "Florida", "Hawaii",
        "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky",
        "Louisiana", "Maine", "Maryland", "Massachusetts", "Michigan",
        "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska",
        "Nevada", "New Hampshire", "New Jersey", "New Mexico", "New York",
        "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
        "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
        "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
        "West Virginia", "Wisconsin", "Wyoming"]

us_states = {
            'AL': 'Alabama', 'AK': 'Alaska', 'AZ': 'Arizona', 'AR': 'Arkansas', 
            'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
            'DC': 'Washington D.C','DE': 'Delaware', 'FL': 'Florida',
            'GA': 'Georgia', 'HI': 'Hawaii', 'ID': 'Idaho', 'IL': 'Illinois',
            'IN': 'Indiana', 'IA': 'Iowa', 'KS': 'Kansas', 'KY': 'Kentucky',
            'LA': 'Louisiana', 'ME': 'Maine', 'MD': 'Maryland', 
            'MA': 'Massachusetts','MI': 'Michigan', 'MN': 'Minnesota', 
            'MS': 'Mississippi', 'MO': 'Missouri', 'MT': 'Montana',
            'NE': 'Nebraska', 'NV': 'Nevada', 'NH': 'New Hampshire', 
            'NJ': 'New Jersey', 'NM': 'New Mexico', 'NY': 'New York', 
            'NC': 'North Carolina', 'ND': 'North Dakota', 'OH': 'Ohio', 
            'OK': 'Oklahoma', 'OR': 'Oregon', 'PA': 'Pennsylvania', 
            'RI': 'Rhode Island', 'SC': 'South Carolina', 'SD': 'South Dakota',
            'TN': 'Tennessee', 'TX': 'Texas', 'UT': 'Utah', 'VT': 'Vermont',
            'VA': 'Virginia', 'WA': 'Washington', 'WV': 'West Virginia', 
            'WI': 'Wisconsin', 'WY': 'Wyoming'
}

canadian_provinces = {
            'AB': 'Alberta', 'BC': 'British Columbia', 'MB': 'Manitoba', 
            'NB': 'New Brunswick', 'NL': 'Newfoundland and Labrador',
            'NS': 'Nova Scotia', 'ON': 'Ontario', 'PE': 'Prince Edward Island',
            'QC': 'Quebec', 'SK': 'Saskatchewan'
}
            
#%% Functions: GENERAL

# Function to extract key values for participants
def extract_participant_data(data_dict, participant_fields=None,interview_fields=None,include_names=False):
    participant_data = []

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
                    
                    participant_info['participant_record_index_gbl'] = participant_dict.get('participant_record_index_gbl','FIELD_MISSING')
                    
                    participant_info = participant_info | interview_info
                    participant_data.append(participant_info)

    return participant_data

def load_taxonomy(taxonomy_file):
    # load taxonomy dict using custom load function to avoid parsing errors with json.load
    
    taxonomy_str_base = open(taxonomy_file,'r', encoding='utf-8').readlines()[0]
    
    # retrieve all the taxonomy fields available
    taxonomy_str = str(taxonomy_str_base)
    taxonomy_types = []
    web_tax_string = '"enter_path_string_to_search_for_here'
    while web_tax_string in taxonomy_str:
        
        tax_data = taxonomy_str.split(web_tax_string,1)[1]
        tax_data_list = tax_data.split('terms',1)
        taxonomy_types.append(tax_data_list[0].replace('/',''))
        taxonomy_str = tax_data_list[-1]
    taxonomy_fields = list(set(taxonomy_types))    
    
    # retrieve the data for each taxonomy fields
    taxonomy_dict_raw = {}
    for field in taxonomy_fields:
        if field == 'gender':
            field_gbl = 'sex_gbl'
        elif field == 'ethnicity':
            field_gbl = 'race_gbl'
        elif field == 'initiative':
            field_gbl = 'initiatives'
        else:
            field_gbl = field + '_gbl'
        if field_gbl in interview_fields + participant_fields:
            field_key = field_gbl
        else:
            field_key = field
            
        if f'"{field}":' in taxonomy_str_base:
            data_list = taxonomy_str_base.split(f'"{field}":',1)
            data_str = data_list[-1]
            for other_field in taxonomy_fields:
                if field==other_field:
                    continue
                if f'"{other_field}":' in data_str:
                    data_str = data_str.split(f'"{other_field}":',1)[0]
            
            if data_str.endswith(']}') or data_str.endswith('],'):
                data_str = data_str[:-1]
            taxonomy_dict_raw[field_key] = data_str
            
    return taxonomy_dict_raw

def update_tax(df,taxonomy_dict,fields=None):
    # update any taxonomy codes in the metadata based on taxonomy dict
    
    def get_tax_data(field_data,search_str):
        # replace
        tax_data = field_data.split(search_str,1)[1]
        tax_data = tax_data.split("slug",1)[0]
        tax_data = tax_data.replace(', "name": ','').replace(', "','')
        tax_data = tax_data.replace('"','').strip()
        return str(tax_data)
    
    # get fields to update
    if fields is None:
        fields = taxonomy_dict.keys()
    fields = [field for field in fields if field in df.columns and field in taxonomy_dict.keys()]
    
    updated_df = df.copy()
    for row_index,row_data in df.iterrows():
        
        for field in fields:
            
            updated_data = None
            field_data = row_data[field]
            data_type = type(field_data)
            
            if data_type is type(None) or field_data == '' or 'Null' in field_data or 'FIELD_MISSING' in field_data:
                continue
        
            if data_type is list:
                sub_str_dict = {}
                for sub_field_data in field_data:
                    if f'"ID": {sub_field_data}' in taxonomy_dict[field]:
                        # replace
                        new_data = get_tax_data(taxonomy_dict[field],sub_field_data)
                        sub_str_dict[sub_field_data] = new_data
                if len(sub_str_dict)>0:
                    updated_data = []
                    for sub_field_data in field_data:
                        if sub_field_data in sub_str_dict.keys():
                            str_replace = sub_str_dict[sub_field_data]
                            updated_data.append(str_replace)
                        else:
                            updated_data.append(sub_field_data)
                    
            elif ',' in field_data:
                field_data_list = field_data.split(',')
                sub_str_dict = {}
                for sub_field_data in field_data_list:
                    if f'"ID": {sub_field_data}' in taxonomy_dict[field]:
                        # replace
                        new_data = get_tax_data(taxonomy_dict[field],sub_field_data)
                        sub_str_dict[sub_field_data] = new_data
                if len(sub_str_dict)>0:
                    updated_data = field_data
                    for str_key,str_replace in sub_str_dict.items():
                        updated_data = updated_data.replace(str_key,str_replace)
  
            else:
                if f'"ID": {field_data}' in taxonomy_dict[field]:
                    # replace
                    updated_data = get_tax_data(taxonomy_dict[field],field_data)
                    
            if updated_data is not None: 
                updated_df[field].iloc[row_index] = updated_data  
                
    return updated_df

#%% Functions: PRE-CLEANING

def pre_clean_strings(df,fields=None):
    # preclean unusable string data
    # do not use on datetime columns
    
    updated_df = df.copy()
    
    if fields is None:
        fields = df.columns
    
    for row_index,row_data in df.iterrows():
        
        for field in fields:
            
            updated_data = None
            
            field_data = row_data[field]
            data_type = type(field_data)
            
            if data_type is type(None):
                updated_df[field].iloc[row_index] = ''
                continue
                
            if 'FIELD_MISSING' in field_data:
                continue
            
            if data_type is str:

                field_data = field_data.strip()
                
                if field_data.lower() == 'null':
                    updated_df[field].iloc[row_index] = ''
                    continue
                
                field_str_dict = {}
                if ',' in field_data:
                    new_field_data = field_data.split(',')
                    for sub_field_data in new_field_data:
                        sub_field_data = sub_field_data.strip()
                        if sub_field_data.isnumeric():
                            field_str_dict[sub_field_data] = ''
                            continue
                    if len(field_str_dict)>0:
                        updated_data = str(field_data)
                        for str_key,str_replace in field_str_dict.items():
                            updated_data = updated_data.replace(str_key,str_replace)
                            if updated_data.startswith(','):
                                updated_data = updated_data[1:]
                            if updated_data.endswith(','):
                                updated_data = updated_data[:-1]
                            if ',,' in updated_data:
                                updated_data = updated_data.replace(',,',',')
                else:
                    if field_data.isnumeric():
                        updated_data = ''
                        print(f'removed **{field_data}**')
                    
            elif data_type is list:
                field_str_dict = {}
                new_field_data = []
                for sub_field_data in field_data:
                    sub_field_data = sub_field_data.strip()
                    if sub_field_data.isnumeric():
                        new_field_data.append('')
                    else:
                        new_field_data.append(sub_field_data)
                if len(new_field_data)>0:
                    updated_data = new_field_data                        
                    
            else:
                
                print(f'\nUnexpected data type for {field}')
                print(field_data)
                print(data_type)
        
            if updated_data is not None:
                
                updated_df[field].iloc[row_index] = updated_data
                print(f'\nUpdated **{field_data}** ({data_type}) to **{updated_data}** ({type(updated_data)})')
    
    for field in fields:
        updated_df[field] = updated_df[field].str.strip()
        
    return updated_df

def pre_clean_dates(df,fields=['birth_date','created_date'],
                    date_format='%Y-%m-%d %H:%M:%S%z',
                    min_date='1900-01-01 01:00:00+02:00',
                    max_date=None):
    
    # preclean datetime columns
    original_df = df.copy()
    updated_df = df.copy()

    # set up date min and max
    if max_date is None:
        max_date = datetime.today().replace(tzinfo=timezone.utc)
    min_date = datetime.strptime(min_date,date_format)
    
    # find fields to clean
    if fields is None:
        fields = df.columns
    # find fields that can be date fields
    date_fields = []
    for field in fields: 
        try:
            df[field] = pd.to_datetime(df[field],errors='coerce',utc=True)
            date_fields.append(field)
        except:
            print(f'cannot convert {field} to datetime')
    
    # clean by row
    for row_index,row_data in df.iterrows():
        
        for field in date_fields:
            
            field_data = row_data[field]
            
            # if there's no data, remove
            if not pd.notnull(field_data):
                updated_df[field].iloc[row_index] = ''
                continue
            
            # if the data is outside acceptable range, set to nan
            if field_data < min_date or field_data > max_date:
                print(f'removing **{original_df[field].iloc[row_index]}**')
                updated_df[field].iloc[row_index] = ''
                continue
    
    return updated_df

def pre_clean_numbers(df,fields=['postal_code'], max_value = None, min_value=None, min_size=None):
    
    updated_df = df.copy()
    
    if fields is None:
        fields = df.columns
    else:
        fields = [field for field in fields if field in df.columns]
        
    for row_index,row_data in df.iterrows():
        
        for field in fields:
            
            field_data = row_data[field]
            data_type = type(field_data)
            
            # if there's no data, remove
            if not pd.notnull(field_data):
                updated_df[field].iloc[row_index] = ''
                continue
            
            if data_type is not str:
                print(f'Unexpected data type {data_type}')
            
            if field_data == '':
                continue
            
            original_field_data = str(field_data)
            field_data = field_data.strip()
            field_data = unidecode(field_data)
            
            # if data are not numeric, remove (check for +4 code)
            if '-' in field_data:
                for sub_field_data in field_data.split('-'):
                    sub_field_data = sub_field_data.strip()
                    if not sub_field_data.isnumeric():
                        print(f'removed **{original_field_data}**')
                        updated_df[field].iloc[row_index] = ''
                        continue         
            else:    
                
                # if data are not numeric, extract any useful values or remove
                if not field_data.isnumeric():
                    field_data_list = []
                    for separator in [' ',',','.']:
                        if separator in field_data:
                            for sub_field_data in field_data.split(separator):
                                sub_field_data = sub_field_data.strip()
                                if sub_field_data.isnumeric():
                                    field_data_list.append(sub_field_data)
                    if len(field_data_list)==0:  
                            print(f'removed **{original_field_data}**')
                            updated_df[field].iloc[row_index] = ''
                            continue    
                    elif len(field_data_list)>1:
                        field_data_list = list(set(field_data_list))
                        updated_df[field].iloc[row_index] = ','.join(field_data_list)
                        continue      
                    else:
                        field_data = field_data_list[0]
                        
                # if data are outside of acceptable limits, remove
                if max_value is not None:
                    if int(field_data) > max_value:
                        print(f'removed **{original_field_data}**')
                        updated_df[field].iloc[row_index] = ''
                        continue
                if min_value is not None:
                    if int(field_data) < min_value:
                        print(f'removed **{original_field_data}**')
                        updated_df[field].iloc[row_index] = ''
                        continue
                
            if min_size is not None:
                if len(field_data) < min_size:
                    print(f'removed **{original_field_data}**')
                    updated_df[field].iloc[row_index] = ''
                    continue     
                
    for field in fields:
        updated_df[field] = updated_df[field].str.strip()
            
    return updated_df

#%% Functions: CLEANING

def generic_clean(field_value_list,min_size=None):
    
    updated_field_value_list = []
    
    for field_value in field_value_list:
        if field_value is not None:
            
            field_value = field_value.replace(".", ",")
            field_value = field_value.replace("(", ",")
            field_value = field_value.replace(")", ",")
            field_value = field_value.strip()
            field_value = field_value.lower()
            while ',,' in field_value:
                field_value = field_value.replace(',,',',')
                
            if min_size is not None:
                if len(field_value)<min_size:
                    field_value = 'Removed-gbl' 
                
            if ' / ' in field_value:
                field_value = field_value.replace(' / ', '/')
            if '+' in field_value:
                field_value = field_value.replace('+',',')
            if '&' in field_value:
                field_value = field_value.replace('&',',')
            if ' and ' in field_value:
                field_value = field_value.replace(' and ',', ')
            if '?' in field_value:
                field_value = field_value.replace('?',',')
            if '!' in field_value:
                field_value = field_value.replace('!',',')
            if '"' in field_value:
                field_value = field_value.replace('"','')
                    
            if ',' in field_value:
                field_value_values = field_value.split(',')
                field_value_values_list = []
                for value in field_value_values:
                    value = value.strip()
                    field_value_values_list.append(value)
                field_value_values_list.sort()
                field_value = ', '.join(field_value_values_list)
            if field_value.startswith(', '):
                while field_value.startswith(', '):
                    field_value=field_value.split(', ',1)[-1]
        else:
            field_value = 'None-Gbl'
            
        updated_field_value_list.append(field_value)
        
    if len(field_value_list)!=len(updated_field_value_list):
        print(f'problem processing with generic_clean()')
        return
    
    return updated_field_value_list

def clean_birth_country(birth_countries):

    
    country_replacements = {
            'englaand':
                'England',

            "candada":
                "Canada",
            
            "canda":
                "Canada",
                
            "canado":
                "Canada",
                
            'usa':
                'United States',
            
            'untied states':
                'United States',
            
            'uninted states':
                'United States',
                
            "unites states":
                "United States",
            
            'grmany':
                "Germany",
            
            'germanny':
                "Germany",
            
            'gerrmany':
                "Germany",
                
            "gremany":
                "Germany",
            
            "niigeria":
                "Nigeria",
            
            "jamica":
                "Jamaica",
            
            "ethopia":
                "Ethiopia",
            
            "itay":
                "Italy",
            
            "Itlay":
                "Italy",
            
            "moldola":
                "Moldova",
            
            "Moldavia":
                "Moldova",
            
            "puarto rico":
                "puerto rico",
                
            "iitaly":
                "Italy",
            
            "iindia":
                "India",
            
            "austrailia":
                "Australia",
                
            "columbia":
                "Colombia",
            
            "phillipines":
                "Philippines",
            
            "philipines":
                "Philippines",
            
            "cote d&#039;ivoire":
                "Cote D'Ivoire",
            
            'lao people&#039;s democratic republic':
                "Lao People's Democratic Republic",
            
            "ssenegal":
                "Senegal",
            
            "thaliand":
                "thailand",
            
            "jerusalem":
                "Isreal",
            
            "trinadad":
                "Trinidad",
            
            "uraguay":
                "Uruguay"
                }
                
    updated_countries = []
    invalid_countries = []

    for country in birth_countries:

        if country is not None:

            # manually identified replacements
            if country in country_replacements.keys():
                country = country_replacements[country]
                
            if country.upper() not in countries_and_code:
                invalid_countries.append(country)
            
            # final format to be standardized
            updated_countries.append(country.title())
        else:
            updated_countries.append('None-Gbl')
        

    invalid_df = pd.DataFrame(invalid_countries)
    
    return updated_countries, invalid_df
    
def clean_birth_state(birth_states):

    updated_states = []
    non_states = []

    for state in birth_states:
        if state is not None and state != "null":
            
            updated_states.append(state.title())
        else:
            updated_states.append('None-Gbl')

    invalid_df = pd.DataFrame(non_states)
    return updated_states, invalid_df  


def clean_birth_city(birth_cities):
    
    updated_cities = []
    invalid_cities = []
    
    for city in birth_cities:
        if city is not None:
            
            updated_cities.append(city.title())
        else:
            updated_cities.append('None-Gbl')
    return updated_cities, pd.DataFrame(invalid_cities)


def clean_disabled(disabled_status):
    
    updated_status = []
    invalid_status = []
    
    for status in disabled_status:
        if status is not None:
            
            if status.lower() == 'on':
                status = 'No'
            updated_status.append(status.title())
        else:
            updated_status.append('None-Gbl')
            
    return updated_status, pd.DataFrame(invalid_status)



def clean_race(race_entries):
    
    updated_races = []
    #invalid_races = []
    
    removed_entries = ['FULL ENTRIES REMOVED FOR PRIVACY']

    values_to_remove = ['STRINGS REMOVED FOR PRIVACY']
            
    spelling_mistakes = {
                        'STRINGS REMOVED FOR PRIVACY':''
                         }

    for race in race_entries:
        if race is not None:
            
            race = race.lower() 
            
            if len(race)<2:
                updated_races.append('None-Gbl')
                continue
                
            for entry in removed_entries:
                if race == entry.lower():
                    race = 'Removed-Gbl'
                    continue
        
            for mistake,correction in spelling_mistakes.items():
                if mistake.lower() in race and correction.lower() not in race:
                    race = race.replace(mistake.lower(),correction.lower())

            for value in values_to_remove:
                if value in race:
                    race = race.replace(value,'')
                
            if race.startswith(', '):
                while race.startswith(', '):
                    race=race.split(', ',1)[-1]
                    
            updated_races.append(race.title())
        else:
            updated_races.append('None-Gbl')
            
    return updated_races



def clean_sex(sex_entries):
    
    updated_sex = []
    
    removed_entries = ['human']
    values_to_remove = None#[ ]
    spelling_mistakes = {'strings removed for privacy':''
                         }
    
    for sex in sex_entries:
        
        if sex is not None:

            if sex=='':
                updated_sex.append('None-Gbl')
                continue
            
            if sex == 'm':
                sex = 'male',
            elif sex == 'f':
                sex = 'female' 
                
            for entry in removed_entries:
                if sex == entry.lower():
                    sex = 'Removed-Gbl'
                    continue
            
            for mistake,correction in spelling_mistakes.items():
                if mistake in sex:
                    sex = sex.replace(mistake,correction)

            if sex.startswith(', '):
                while sex.startswith(', '):
                    sexe=sex.split(', ',1)[-1]
                    
            updated_sex.append(sex.title())
                
        else:
            updated_sex.append('None-Gbl')
            
    return updated_sex


    
def clean_gender(gender_entries):
    
    updated_gender = []
    
    removed_entries = ['human']
    values_to_remove = None#[ ]
    spelling_mistakes = {'strings removed for privacy' : ''}
    
    for gender in gender_entries:

        if gender is not None:

            for entry in removed_entries:
                if gender == entry.lower():
                    gender = 'Removed-Gbl'
                    continue
            
            for mistake,correction in spelling_mistakes.items():
                if mistake in gender and correction not in gender:
                    gender = gender.replace(mistake,correction)
            
            for value in values_to_remove:
                if value in gender:
                    gender = gender.replace(value,'')
                
            if gender.startswith(', '):
                while gender.startswith(', '):
                    gender=gender.split(', ',1)[-1]
                    
            updated_gender.append(gender.title())
                
        else:
            updated_gender.append('None-Gbl')
            
    return updated_gender
    
def clean_employment_sector(employment_sectors):
    
    updated_sectors = []
    invalid_sectors = []
    
    for sector in employment_sectors:
        if sector is not None:
            
            if ' / ' in sector:
                sector = sector.replace(' / ', '/')
                
            if 'non profit' in sector:
                sector = sector.replace('non profit', 'non-profit')
            if 'nonprofit' in sector:
                sector = sector.replace('nonprofit', 'non-profit')
                
            updated_sectors.append(sector.title())
        else:
            updated_sectors.append('None-Gbl')
            
    return updated_sectors, pd.DataFrame(invalid_sectors)

    
def clean_occupation(occupations):
    
    updated_occupations = []
    invalid_occupations = []
    
    for occupation in occupations:
        if occupation is not None:
            
            updated_occupations.append(occupation.title())
        else:
            updated_occupations.append('None-Gbl')
            
    return updated_occupations, pd.DataFrame(invalid_occupations)


    
def clean_initiatives(initiatives):
    
    updated_initiatives = []
    invalid_initiatives = []
    
    for initiative in initiatives:
        if initiative is not None:
            
            updated_initiatives.append(initiative.title())
        else:
            updated_initiatives.append('None-Gbl')
            
    return updated_initiatives, pd.DataFrame(invalid_initiatives)

def clean(input_data,category):
    
    cleaned_categories = ['birth_country', 
                          'birth_state', 
                          'birth_city', 
                          'disabled', 
                          'race_gbl', 
                          'sex_gbl', 
                          'employment_sector_gbl', 
                          'occupation', 
                          'initiatives']
    invalid_df=pd.DataFrame()
    
    if category not in cleaned_categories:
        
        return
    
    else:
        
        if category == "birth_country":
            
            updated_data, invalid_df = clean_birth_country(input_data)
            
        elif category == "birth_state":
            
            updated_data, invalid_df = clean_birth_state(input_data)
            
        elif category == "birth_city":
            
            updated_data, invalid_df = clean_birth_city(input_data)
            
        elif category == "disabled":
            
            updated_data, invalid_df = clean_disabled(input_data)
            
        elif category == "race_gbl":
            
            updated_data = clean_race(input_data)
            
        elif category == "sex_gbl":
            
            updated_data = clean_sex(input_data)
            
        elif category == 'gender_gbl':
            
            updated_data = clean_gender(input_data)
            
        elif category == "employment_sector_gbl":
            
            updated_data, invalid_df = clean_employment_sector(input_data)
            
        elif category == "occupation":
            
            updated_data, invalid_df = clean_occupation(input_data)
            
        elif category == "initiatives":
            
            updated_data, invalid_df = clean_initiatives(input_data)
    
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
            
def update_data_dict(original_dict,df,participant_fields,interview_fields,suffix=None):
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
                
                if row_data[field].upper() == 'FIELD_MISSING':
                    continue
                
                if field=='initiatives':
                    
                    initiatives_data = row_data[field].split(', ')
                    if type(initiatives_data) is str:
                        initiatives_data = [initiatives_data]
                    check_data_type_mismatch(original_dict[interview_key]['interview']['taxonomies'][field], 
                                             initiatives_data)
                    
                    updated_dict[interview_key]['interview']['taxonomies'][f'{field}{suffix}'] = initiatives_data
                    
                else:
                    
                    check_data_type_mismatch(original_dict[interview_key]['interview'][field], 
                                             row_data[field])
                        
                    updated_dict[interview_key]['interview'][f'{field}{suffix}'] = row_data[field]
            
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
                        
                updated_dict[interview_key]['participants'][p_index][f'{field}{suffix}'] = row_data[field]
    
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

# Add unique record id to every participant data dict
# This will be used to match any modified values back to correct participant data dict
# Note that some records seemingly include the same participant multiple times, but
# other code was created to handle that during the creation of the participant database
record_counter = 0
for record_key,record_data in data_dict.items():
    if 'participants' not in record_data.keys():
        continue
    participants_data = record_data['participants']    
    for participant_dict in participants_data:
        record_counter += 1
        record_data = {'participant_record_index_gbl':record_counter}
        participant_dict.update(record_data)

# Extract values into dataframe 
participant_data = extract_participant_data(data_dict,
                                            participant_fields,
                                            interview_fields,
                                            include_names=True)

# Create a DataFrame for review
df = pd.DataFrame(participant_data)
df['gender_gbl'] = df['sex_gbl'].copy()
original_df = df.copy()




# Replace any remaining taxonomy codes if possible
if taxonomy_file is not None:
    taxonomy_dict = load_taxonomy(taxonomy_file)
    df = update_tax(df,taxonomy_dict,fields=cleaned_fields)

# CLEAN dataframe and save updated JSON file    

# handle any non-usable data    
cleaned_string_fields = [field for field in cleaned_fields if field not in ['birth_date',
                                                            'postal_code',
                                                            'created_date',
                                                            'latest_interview_date']]
df = pre_clean_strings(df.copy(), fields=cleaned_string_fields)
df = pre_clean_dates(df.copy(),fields=['birth_date','created_date','latest_interview_date'])
df = pre_clean_numbers(df.copy(),fields=['postal_code'],min_size=4)

cleaned_fields = ['race_gbl','sex_gbl']
# clean fields        
for field in cleaned_fields:
    df[field] = generic_clean(df[field].to_list(),min_size=None)
    updated_field, invalid_df = clean(df[field].to_list(),field)
    df[field] = updated_field
    
    temp_df  = pd.DataFrame(zip(original_df[field].to_list(),df[field].to_list()),columns=['original','new'])
    temp_df.to_csv(os.path.join(output_path,f'{field}_cleaned.csv'))
    
# review df
try:
    plot_top_n(df,cleaned_fields,top_n=20,do_normalize=True,save_path=(output_path,'cleaned'))
    plot_top_n_cum(df,cleaned_fields,top_n=0.90,do_normalize=True,save_path=(output_path,'cleaned'))
    plot_top_n(df,['birth_date','created_date','latest_interview_date'],
                dtype='datetime',top_n=20,do_normalize=True,save_path=(output_path,'by_date_cleaned'))
    plot_top_n_cum(df,['birth_date','created_date','latest_interview_date'],
                dtype='datetime',top_n=0.90,do_normalize=True,save_path=(output_path,'by_date_cleaned'))
    # plt.close('all')
except:
    print('failed to plot')
    
# update dictionary
print('Updating dictionary...')
updated_dict = update_data_dict(data_dict,df,
                                interview_fields = [field for field in cleaned_fields if field in interview_fields], 
                                participant_fields = [field for field in cleaned_fields if field in participant_fields],
                                suffix='_clean')

print('Saving updated dictionary...')
with open(os.path.join(output_path,
                        os.path.basename(input_file).replace('.json', 
                                                            '_cleaned.json')), 'w', encoding = 'utf-8') as fp:
    json.dump(updated_dict, fp, indent=2)
        
            