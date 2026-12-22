# -*- coding: utf-8 -*-
"""
This script was developed to retrieve data from the StoryCorps Archive using the StoryCorps API

Data can be retrieved according to initiative and data type (audio, interview, participant, and survey [TBA]).
Interview, participant, and survey data are saved to a single JSON file, independent of initiative. 
Therefore, retrieving metadata and survey data cannot be parallelized without risk of error/data loss due to a single file
being used by multiple programs. 

Interviews can be associated with more than one initiative - if an interview is 
associated with the designated initiative, it is downloaded regardless of 
any other initiatives it may be associated with. Control interviews are not 
associated with any initiatives.

User can define the following interview requirements:
    minimum audio length
    maximum audio length
    language (only single languages supported)
    recording type (by StoryCorps or by user app)
    post date

UPDATES:
- 12/18/2026 (AO): created public release version
    
"""

#%% importers

import base64
import os
import glob
import argparse
import json
import html
import time
import datetime
import platform
import csv
from collections import Counter

from requests_ratelimiter import LimiterSession
from unidecode import unidecode

from find_audio_file_location import get_path_to_audio # import functions to find where to store audio in new file structure

#%% SET DEFAULTS (DO NOT CHANGE)
# Changing these boolean defaults affects syntax of argument parsing

INCLUDE_AUDIO = False # if true, download interview audio
INCLUDE_INTERVIEW = False # if true, download interview metadata
INCLUDE_PARTICIPANT = False # if true, download participant metdata
INCLUDE_SURVEY = False # if true, download interview survey data
OVERWRITE_AUDIO = False # if true, overwrites audio files with new downlaod 
MAKE_SYMLINKS = False # if true, saves a symlink for the audio file in group/initiative directory
SAVE_AT_END = False # if true, waits to save metadata until all interviews processed (otherwise, saves per page) 
COMBINE_METADATA = False # if true, combined the metadata for a group/initiative with the master metadata file
SAVE_METADATA_BY_INTERVIEW = False # if true, saves out a separate json file of metadata for each interview processed
SAVE_METADATA_BY_GROUP = False # if true, saves out a json file of metadata for all interviews processed in group/initiative
LOAD_TAXONOMY = False # if true, loads the saved taxonomy dictionary from json file
SAVE_TAXONOMY = False # if true, saves out the taxonomy dictionary as json file

#%% SET USER DEFAULTS (CAN BE CHANGED)
global STORYCORPS_PATH
# define main story corps directory and maximum request rate limit
if platform.system()=='Linux':
    STORYCORPS_PATH = 'your_path_here'
    # define max requests to make per minute
    MAX_REQUESTS_PER_MINUTE = 200
    # (limit of 200 was set by StoryCorps team: if you exceed it, your IP address might be blocked)
else:
    STORYCORPS_PATH = r'your_path_here'
    MAX_REQUESTS_PER_MINUTE = 12 # default request rate limit if not using whitelisted IP address

global REQUEST_LOG_CSV, LOGS_FOLDER
LOGS_FOLDER = 'request_logs'
REQUEST_LOG_CSV = '_REQUESTS_LOG.csv'

# define subdirectories for saving out data
AUDIO_FOLDER = 'audio'
METADATA_FOLDER = 'metadata'
SURVEY_FOLDER = 'surveys'

# define minimum and maximum interview length (in minutes)
MIN_AUDIO_LENGTH = 10
MAX_AUDIO_LENGTH = 10000

# define language
RECORDED_LANGUAGE = 'English'

# define recording type
RECORDED_BY = 'StoryCorps' # StoryCorps or app or ''

# define number of tasks (processes)
NTASKS = 1 # NTASKS used to adjust the MAX_REQUESTS_PER_MINUTE

# define oldest and newest dates to search
OLDEST_DATE = '2000-01-01'# oldest data of interview on StoryCorps website
NEWEST_DATE = datetime.datetime.today().strftime('%Y-%m-%d')
DATE_STEP = 30 # number of days to include in search range, if search returns more than 10,000 records

#%% Functions

def create_directories():
    '''
    Create directories for output using global path and folder names
    
    '''
    
    audio_dir = os.path.join(STORYCORPS_PATH,AUDIO_FOLDER)
    if not os.path.isdir(audio_dir):
        os.makedirs(audio_dir)
        print(f'Created {audio_dir}')
    # add new all_audio directory used in new file organization
    all_audio_dir = os.path.join(audio_dir,'all_audio')
    if not os.path.isdir(all_audio_dir):
        os.makedirs(all_audio_dir)
        print(f'Created {all_audio_dir}')
        
    metadata_dir = os.path.join(STORYCORPS_PATH,METADATA_FOLDER)
    if not os.path.isdir(metadata_dir):
        os.makedirs(metadata_dir)
        print(f'Created {metadata_dir}')
        
    survey_dir = os.path.join(STORYCORPS_PATH,SURVEY_FOLDER)
    if not os.path.isdir(survey_dir):
        os.makedirs(survey_dir)    
        print(f'Created {survey_dir}')
        
    logs_dir = os.path.join(STORYCORPS_PATH,LOGS_FOLDER)
    if not os.path.isdir(logs_dir):
        os.makedirs(logs_dir)    
        print(f'Created {logs_dir}')    

def update_globals(args): 
    
    global INCLUDE_AUDIO, INCLUDE_INTERVIEW, INCLUDE_PARTICIPANT, INCLUDE_SURVEY
    global OVERWRITE_AUDIO, MAKE_SYMLINKS
    global SAVE_AT_END, COMBINE_METADATA, SAVE_METADATA_BY_INTERVIEW, SAVE_METADATA_BY_GROUP
    global SAVE_TAXONOMY, LOAD_TAXONOMY
    global STORYCORPS_PATH, AUDIO_FOLDER, METADATA_FOLDER, SURVEY_FOLDER
    global MIN_AUDIO_LENGTH, MAX_AUDIO_LENGTH, RECORDED_LANGUAGE, RECORDED_BY
    global MAX_REQUESTS_PER_MINUTE, OLDEST_DATE, NEWEST_DATE, NTASKS
    
    if args.download_audio:
        INCLUDE_AUDIO = args.download_audio
    if args.download_interview_metadata:
        INCLUDE_INTERVIEW = args.download_interview_metadata
    if args.download_participant_metadata:
        INCLUDE_PARTICIPANT = args.download_participant_metadata
    if args.download_surveys:
        INCLUDE_SURVEY = args.download_surveys
    if args.overwrite_audio:
        OVERWRITE_AUDIO = args.overwrite_audio
    if args.make_symlinks:
        MAKE_SYMLINKS = args.make_symlinks    
    if args.save_at_end:
        SAVE_AT_END = args.save_at_end
    if args.combine_metadata:
        COMBINE_METADATA = args.combine_metadata
    if args.save_metadata_by_interview:
        SAVE_METADATA_BY_INTERVIEW = args.save_metadata_by_interview
    if args.save_metadata_by_group:
        SAVE_METADATA_BY_GROUP = args.save_metadata_by_group
    if args.load_saved_taxonomy:
        LOAD_TAXONOMY = args.load_saved_taxonomy
    if args.save_taxonomy:
        SAVE_TAXONOMY = args.save_taxonomy
    
    if args.output_path:
        STORYCORPS_PATH = args.output_path
    if args.audio_folder:
        AUDIO_FOLDER = args.audio_folder
    if args.metadata_folder:
        METADATA_FOLDER = args.metadata_folder
    if args.survey_folder:
        SURVEY_FOLDER = args.survey_folder
        
    if args.min_audio_length:
        MIN_AUDIO_LENGTH = args.min_audio_length
    if args.max_audio_length:
        MAX_AUDIO_LENGTH = args.max_audio_length
    if args.recorded_language:
        RECORDED_LANGUAGE = args.recorded_language
    if args.recording_type:
        RECORDED_BY = args.recording_type
    if args.max_request_rate:
        MAX_REQUESTS_PER_MINUTE = args.max_request_rate
    if args.oldest_date:
        OLDEST_DATE = args.oldest_date       
    if args.newest_date:
        NEWEST_DATE = args.newest_date     
    if args.ntasks:
        NTASKS = args.ntasks
        
def return_group_labels(input_str,input_type='group',return_type='all'):
    '''
    Return the initiative slug (used for searching in StoryCorps Archive) and output folder name using global INITIATIVE_DICT

    Parameters
    ----------
    input_str : str
        Name of initiative, initiative slug, or initiative folder
    input_type : str
        Key in INITIATIVE_DICT that corresponds to the input string
        
    Returns
    -------
    group : str
        Name of the initiative, used as key in INITIATIVE_DICT
    initiative_tag : str
        Tag or slug correpsonding to initiative. Used by StoryCorps Archive.
    group_folder : str
        Name of output folder for the initiative. Defined by us.

    '''
    if input_type=='group':
        # return the initiative_tag (part of storycorps archive url) and output folder name (defined by us)
        
        group = input_str
        initiative_tag = INITIATIVE_DICT[group]['slug']
        group_folder = INITIATIVE_DICT[group]['folder']   
        is_nested = INITIATIVE_DICT[group]['is_nested']
        
    elif input_type=='slug':
        
        initiative_tag = input_str
        group = [group_name for group_name in INITIATIVE_DICT.keys() if INITIATIVE_DICT[group_name]['slug']==initiative_tag][0]
        group_folder = INITIATIVE_DICT[group]['folder'] 
        is_nested = INITIATIVE_DICT[group]['is_nested']
        
    elif input_type=='folder':
        
        group_folder = input_str
        if group_folder=='ANY':
            group_folder=''
        group = [group_name for group_name in INITIATIVE_DICT.keys() if INITIATIVE_DICT[group_name]['folder']==group_folder][0]
        initiative_tag = INITIATIVE_DICT[group]['slug']
        is_nested = INITIATIVE_DICT[group]['is_nested']
    
    elif input_type=='is_nested':
        is_nested = input_str 
        group = [group_name for group_name in INITIATIVE_DICT.keys() if INITIATIVE_DICT[group_name]['is_nested']==group_folder][0]
        group_folder = INITIATIVE_DICT[group]['folder'] 
        initiative_tag = INITIATIVE_DICT[group]['slug']
        
    if return_type == 'all':
        return group, initiative_tag, group_folder
    elif return_type=='group':
        return group
    elif return_type=='slug':
        return initiative_tag
    elif return_type=='folder':
        return group_folder
    elif return_type=='is_nested':
        return is_nested

def write_responses_to_csv(group):
    '''
    Write all collected responses to a CSV file after all requests are made

    Parameters
    ----------
    csv_filename : str
        The filename of the CSV file to write the responses to

    Returns
    -------
    None
    '''
    # Define the column headers
    fieldnames = ['time', 'url', 'status_code', 'text']
    
    # Write to CSV
    time_str = datetime.datetime.today().strftime('%Y-%m-%d-%H-%M-%S')
    request_filename = os.path.join(STORYCORPS_PATH,
                                    LOGS_FOLDER,
                                    f'_{group}_' + time_str + REQUEST_LOG_CSV)
    with open(request_filename, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(REQUEST_LIST)

    print(f"Responses have been written to {request_filename}")
        
def get_basic_auth_header(username, password):
    '''
    Create header for basic authorization

    Parameters
    ----------
    username : str
        StoryCorps Archive username (pre-registered)
    password : str
        StoryCorps Archive password (pre-registered)

    Returns
    -------
    auth_header : str
        Authorization header including basic authorization credentials

    '''
    # Combine username and password
    credentials = f"{username}:{password}"

    # Encode the credentials using Base64
    encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')

    # Create the Authorization header
    auth_header = f"Basic {encoded_credentials}"

    return auth_header 

def login(username,password):
    '''
    Login to StoryCorps API using Basic Auth

    Parameters
    ----------
    username : str
        StoryCorps Archive username (pre-registered)
    password : str
        StoryCorps Archive password (pre-registered)

    Returns
    -------
    s : object
        Session object created by requests. Used for all requests made to API.

    '''
    
    global SESSION
    
    # Get the Basic Auth header
    auth_header = get_basic_auth_header(username, password)
    
    # Create header for log-in authorizaton
    headers = {
        'Authorization': auth_header
    }
    
    # Create session
    SESSION = LimiterSession(per_minute = MAX_REQUESTS_PER_MINUTE/NTASKS)

    # Request log-in
    url = "your_path_here"
    response = make_request_with_retry(url,headers=headers)
        
    # Confirm you were able to log in successfully
    if '"success":true' in response.text:
        print(f'LOG-IN SUCCESSFUL. WELCOME, {username.upper()}!')
    else:
        print(f'LOG-IN FAILED FOR {username}')
        print(response.text)
        
    if response.status_code != 200:
        exit()
    
    # Update session headers with Basic Auth
    # - Authorization header is needed when retrieving interview and participant metadata
    # - Downloading audio from Amazon s3 gives error if session has authorization header
    SESSION.headers['Authorization']=auth_header 
    
    return SESSION

def make_request_with_retry(url, headers=None, stream=False, retry_delay=60, max_retries=3):
    '''
    Wrapper function for make_request(), to include option with retries and delays (for 429 status code)

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.   
    url : str
        URL to which the request is being made
    headers : str
        Authorization header including basic authorization credentials. Default is None.
    stream : boolean
        Used to change how response data are loaded into memory. If False, loads all response data into memory at once.
    retry_delay : int or float
        Time in seconds to delay retry request
    max_restries : int
        Number of times to retry a request if response status code is 429 

    Returns
    -------
    response : object
        Response object returned by requests. 
    
    '''
    
    for try_index in range(max_retries+1):
        response = make_request(url,headers,stream)
        
        if response.status_code == 200:
            break
        elif response.status_code == 429:
            if retry_delay:
                time.sleep(retry_delay)
        
    return response

def make_request(url,headers=None,stream=False):
    '''
    Make request (and log request and response to global REQUEST_LIST)

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.   
    url : str
        URL to which the request is being made
    headers : str
        Authorization header including basic authorization credentials. Default is None.
    stream : boolean
        Used to change how response data are loaded into memory. If False, loads all response data into memory at once.

    Returns
    -------
    response : object
        Response object returned by requests. 
    
    '''
    
    global REQUEST_LIST
    
    # delay request based on max request rate
    delay_request()

    try:

        if headers is not None:
            response = SESSION.get(url,headers=headers,stream=stream)
        else:
            response = SESSION.get(url,stream=stream)
    
    except Exception as e:
        print(url)
        print(e)
        response = {"status_code": 999,'text': str(e)}

    # Log request and response to list
    REQUEST_LIST.append({
        "time": time.time(),
        "url": url,
        "status_code": response.status_code,
        "text": response.text[:1000]  # Limit the length of the text to avoid large logs
    })

    return response
        
def delay_request():
    '''
    Delay request according to maximum allowable request rate (global MAX_REQUESTS_PER_MINUTE)
    
    Parameters
    ----------
    None.
    
    Returns
    --------
    None.
    
    '''
    
    global REQUEST_TIMES
    
    current_time = time.time()
    
    # remove timestamps older than 60 seconds
    REQUEST_TIMES = [t for t in REQUEST_TIMES if current_time - t <= 60]
    print(f'(Request rate: {len(REQUEST_TIMES)}/min)')
    # check rate and delay if necessary
    if len(REQUEST_TIMES) >= MAX_REQUESTS_PER_MINUTE/NTASKS:
        sleep_time = 60 - (current_time - REQUEST_TIMES[0])
        print(f"Rate limit exceeded. Sleeping for {sleep_time:.2f} seconds.")
        time.sleep(sleep_time)
    
    REQUEST_TIMES.append(time.time())
    
def retrieve_interviews(page_number,search_term,date_start,date_end):
    '''
    Retrieve interviews using StoryCorps API request

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API. 
    page_number : int
        Page number of total pages of response.
    search_term : str
        Search term to use in request. 
    date_start : str
        Cutoff date, any interviews after this date should be returned in YYYY-MM-DD format
    date_end : str
        Cutoff date, any interviews before this date should be returned in YYYY-MM-DD format

    Returns
    -------
    interview_dict_list : list of dict
        Interview dictionaries including interview metadata
    total_page_count : int
        Total pages of records available for that search
    total_record_count : int
        Total records available for that search
        
    '''
    
    # initiate retrun variables
    interview_dict_list = None
    total_page_count = 0
    total_record_count = 0
    
    # search for interviews by initiative using interviews endpoint
    if search_term:
        if search_term != '':
            search_id = [term_dict['ID'] for term_dict in TAXONOMY_DICT['initiative'] if term_dict["slug"]==search_term][0]
        else:
            search_id = '' # control (not part of any initiative)
        search_url = f'your_path_here/interviews?filter[initiative]={search_id}&filter[includeUnpublished]=0&filter[sort_by]=newest&filter[before]={date_end}&filter[after]={date_start}&page={page_number}'
        # search for interviews by initiative using search endpoint
        # using a limit of 20 since the signed AWS links can expire: this ensures we have time to download all the audio before expiration
        # the smaller the limit, the more often the metadata dictionary json will be saved
        # if start date is 2024-01-01, API returns interviews on 2024-01-01 and after
        # if end date is 2024-02-02, API returns interviews before 2024-02-02   
    else: # search_term = None
        search_url = f'your_path_here/interviews?filter[includeUnpublished]=0&filter[sort_by]=newest&filter[before]={date_end}&filter[after]={date_start}&page={page_number}'
    
    response = make_request_with_retry(search_url)
    
    try:
            
        total_page_count = int(response.headers['x-wp-totalpages'])
        print(f'... Total pages returned in search: {total_page_count}')
        total_record_count = int(response.headers['x-wp-total'])
        print(f'... Total records returned in search: {total_record_count}')
        if response.headers["Content-Type"] == "application/json; charset=UTF-8":
            interview_dict_list = response.json()
            print(f'... Request was successful....')
        else:
            print(f'... Request failed, content type is {response.headers["Content-Type"]}')
            
    except Exception as e: 
        
        print(f'... Request FAILED....')
        print(response.status_code)
        print(e)
         
    return interview_dict_list, total_page_count, total_record_count

def parse_interviews(interviews_dict_list,initiative_name,
                     minimum_duration=10,maximum_duration=10000,
                     save_interview_metadata=False, 
                     save_participant_metadata=False):
    '''
    Parse through interview list to exclude any that do not meet the search criteria: 
        recording type, duration, or language criteria.
    Metadata will only be captured if the search criteria are met.
    
    Parameters
    ----------
    interview_dict_list : list of dict
        Interview dictionaries including interview metadata
    initiative_name : str
        Slug associated with initiative in the StoryCorps Archive
    minimum_duration : float
        Minimum duration in minutes that audio must be to be included
    maximum_duration : float
        Maximum duration in minutes that audio must be to be included
    session : object
        Session object created by requests. Used for all requests made to API. Only needed if save_participant_metadata=True.
    save_interview_metadata : bool
        If true, saves interview details to metadata JSON file
    save_participant_metadata : bool
        If true, saves interview participant details to metadata JSON file
        
    Returns
    -------
    interview_list : list
         List of interview titles that will be downloaded (meet the search criteria)
    audio_url_list : list
        List of audio URLs that correspond to the interviews that will be downloaded
        
    '''
    
    global METADATA_DICT
    
    # Initiate lists to story interview titles and audio urls
    interview_list = []
    interview_id_list = []
    audio_url_list = []
    output_folder_list = []
    
    # Process every interview returned from the request
    is_valid_interviews = False # boolean to keep track of whether any interviews retrieved meet criteria
    rejected_list=[] # start a list of interviews that don't meet criteria
    for interview_dict in interviews_dict_list:
        
        
        
        # retrieve interview title (usually participant names)
        title = interview_dict['title']
        title_clean = clean_title(title)
        
        # retrieve interview ID (usually alphanumeric)
        interview_id = interview_dict['interview_id'] 
        
        title_key = title_clean + '_' + interview_id # title for audio and key for metadata dict
        interview_key = interview_id.upper()
        
        metadata_dict_interview={} # make metedata dict for this interview
        metadata_dict_interview[interview_key] = {}
        metadata_dict_interview[interview_key]['title_gbl'] = title_key
        metadata_dict_interview[interview_key]['key_gbl'] = interview_key
        
        # check release status
        if (interview_dict['release_status']['name']!='General Release') and \
            (interview_dict['release_status']['name']!='Griot General'):
                print(f"Interview not released, {interview_dict['release_status']['name']}")
                rejected_list.append({interview_id:f"Release status: {interview_dict['release_status']['name']}"})
                continue
        
        # check recorded by storycorps
        if (RECORDED_BY == 'StoryCorps') and (interview_id.lower().startswith('app')): # app recorded
            rejected_list.append({interview_id:f"Not recorded by StoryCorps"})
            continue
        elif (RECORDED_BY.lower() == 'app') and not (interview_id.lower().startswith('app')): # not app recorded
            rejected_list.append({interview_id:f"Not recorded by app"})
            continue
        
        # check language
        if RECORDED_LANGUAGE != "ANY":
            
            language_list = interview_dict['languages'] # interview endpoint
            if (len(language_list)>1) or (len(language_list)==0):
                rejected_list.append({interview_id:f"More than one language"})
                continue
            
            if language_list[0] != RECORDED_LANGUAGE:
                rejected_list.append({interview_id:f"Language is not {RECORDED_LANGUAGE}"})
                continue 
        
        # check initiative
        initiatives = interview_dict['taxonomies']['initiatives'] # interview endpoint
        
        if initiative_name:
            
            is_initiative = False
            for initiative in initiatives:
                if initiative['slug'] == initiative_name:
                    is_initiative = True 
                    continue
                
            if len(initiatives)==0 and initiative_name=='': # Control
                is_initiative = True
                
            if not is_initiative:
                rejected_list.append({interview_id:f"Not in {initiative_name}"})
                continue
        
        # check duration ("length" in seconds)
        interview_length = interview_dict['interview_audio']['length'] # interview endpoint
        if interview_length<minimum_duration*60 or interview_length>maximum_duration*60:
            rejected_list.append({interview_id:f"Recording is not {minimum_duration}-{maximum_duration} in duration"})
            continue
        
        # retrieve interview audio url
        audio_url=interview_dict['interview_audio']['url'] # interview endpoint
        
        # save title and audio url to list
        interview_list.append(title)
        interview_id_list.append(interview_id)
        audio_url_list.append(audio_url)
        output_folder_list.append([initiative['slug'].replace('-','_') for initiative in initiatives]) # add list of output folders corresponding to inititiaves for that audio
        
        is_valid_interviews = True # at least one interview meets criteria
        print(f'Processing {interview_id}')
        
        # Capture interview meatadata
        if save_interview_metadata:
            details_dict = interview_dict
            # Add interview metadata to dictionary
            if interview_key not in METADATA_DICT:
                METADATA_DICT[interview_key] = {}
                METADATA_DICT[interview_key]['title_gbl'] = title_key
            METADATA_DICT[interview_key].update({'interview':details_dict})
            metadata_dict_interview[interview_key].update({'interview':details_dict})

        # Capture interview participant data
        if save_participant_metadata:
            # Retrieve particpant data 
            participant_dict_list = retrieve_participant_data(interview_id)
            # Update participant data (replace taxonomy IDs with text)
            participant_dict_list = update_participant_data(participant_dict_list)
            # Add participant metadata to dictionary
            if interview_key not in METADATA_DICT:
                METADATA_DICT[interview_key] = {} 
                METADATA_DICT[interview_key]['title_gbl'] = title_key
            METADATA_DICT[interview_key].update({'participants':participant_dict_list})
            metadata_dict_interview[interview_key].update({'participants':participant_dict_list})
            
        if (save_interview_metadata or save_participant_metadata) and SAVE_METADATA_BY_INTERVIEW:
            save_interview_json(metadata_dict_interview,title,interview_id)
            
    # Save out metadata dictionary to JSON
    # This is saved for every page of interviews rather than at the end of the script so that all data are not lost in the case of error
    if (save_interview_metadata or save_participant_metadata) and is_valid_interviews and not SAVE_AT_END and SAVE_METADATA_BY_GROUP:    
        group,_,_= return_group_labels(initiative_name,input_type='slug')
        save_json(group)
    
    # print summary of rejected list
    values = [list(d.values())[0] for d in rejected_list]
    value_counts = Counter(values)
    print(value_counts)

    return interview_list, interview_id_list, audio_url_list, output_folder_list, rejected_list

def retrieve_participant_data(interview_id):
    '''
    Retrieve participant metadata using StoryCorps API

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.
    interview_id : str
        Alphanumeric ID associated with the interview in the StoryCorps Archive

    Returns
    -------
    participant_dict_list : list of dict
        Participant metadata where each interview participant is represented by a dictionary

    '''
    
    url = f"your_path_here/interviews/{interview_id}/participants/?filter[includeUnpublished]=1"
    
    response = make_request_with_retry(url)
        
    if response.status_code == 200:
        participant_dict_list = response.json()
    else:
        participant_dict_list = []
        print(response.status_code)
    
    return participant_dict_list

def update_participant_data(participant_dict_list):
    '''
    Replace numerical IDs corresponding to certain taxonomy classifications 
    with its name

    Parameters
    ----------
    participant_dict_list : list of dict
        Participant metadata where each interview participant is represented by a dictionary

    Returns
    -------
    participant_dict : TYPE
        DESCRIPTION.

    '''
    
    # define key to link field name in participant data to taxonomy
    taxonomy_dict = {'sex':'gender', 
                    'sexual_orientation':'sexual_orientation', 
                    'race':'ethnicity', 
                    'religious_affiliation':'religion', 
                    'employment_sector':'employment_sector'}
    
    # update all fields
    for participant_index,participant_dict in enumerate(participant_dict_list):
        
        for field_name,taxonomy in taxonomy_dict.items():
            
            original_value = participant_dict_list[participant_index][field_name]
            
            # check of value is given as a list
            if isinstance(original_value,list):  # if it is a list, we keep it as a list
                original_value_list = original_value
            
            elif isinstance(original_value,dict): # if it is a dict, we convert it to a list
                original_value_list = list(original_value.values())
            
            else: # if it's not a list or dict, it's probably a string, we put it in a list
                original_value_list = [original_value]
            
            # Note: if it's a list (of numbers or words) in the form of a string, it will be saved in output the same way
            
            # process every taxonomy key value in list 
            updated_value_list = []
            for value in original_value_list:
                
                if value.isdigit(): # if it's numerical, we check if it is in the taxonomy key
                    
                    try:
                        updated_value = [term_dict['name'] for term_dict in TAXONOMY_DICT[taxonomy] if term_dict["ID"]==int(value)][0]
                        updated_value_list.append(updated_value)
                    except:
                        print(f'\nERROR updating participant {field_name}\n{type(value)}\n{value}')
                        updated_value_list.append(value)
                else: 
                    
                    if value != '':
                        updated_value_list.append(value)
                        
            participant_dict_list[participant_index][f'{field_name}_gbl'] = ', '.join(updated_value_list)
            
    return participant_dict_list

def clean_title(interview_title):
    '''
    Clean the title of the interview to remove characters that cannot be in filename
    '''
    
    title_clean = html.unescape(interview_title)
    title_clean = title_clean.strip() # remove any leading and trailing whitespaces
    # remove extra spaces
    for replace_string in ['     ','    ','   ','  ']:
        title_clean = title_clean.replace(replace_string,' ')
    # format filename
    title_clean = (title_clean).replace(" ", "_").replace('"', '').replace(',', '_').replace('/', '_').replace('?', '')
    title_cleaner = title_clean.encode('utf-8', 'replace').decode('utf-8', 'replace')
    title_cleaner = title_cleaner.replace('\n','')
    
    title_cleaner = "".join(title_cleaner.splitlines())
    title_cleaner = unidecode(title_cleaner)
    
    while '"' in title_cleaner:
        title_cleaner = title_cleaner.replace('"','(',1)
        title_cleaner = title_cleaner.replace('"',')',1)
        
    return title_cleaner

def create_symlink(
        name_w_ext,
        source_path,
        new_path,
        alphabetized
    ):
    """
    Create a relative symbolic link in the given new_path directory pointing
    to existing file in source_path.

    Note: we must use relative paths in the actual creation of the symlinks
    because Netfiles can't translate the absolute paths correctly! We log
    the absolute paths for clarity purposes.

    Parameters:
        name_w_ext (str) - the (expected!) audio file name, as listed in metadata
        source_path (str) - current, existing location for file
        new_path (str) - location at which to create the symbolic link to file
        alphabetized (boolean) - if initiative directory is subdivided or not
        
    Function from Kirsten Bonson "create_all_symlinks.py" (10/28/2024)
        includes some small modifications
    """
    abs_source_path = os.path.abspath(source_path)
    abs_new_path = os.path.abspath(new_path)

    # allow us to continue if the process has been interrupted previously
    if os.path.isfile(abs_new_path):
        return True, abs_new_path, abs_source_path

    path_found = os.path.isfile(abs_source_path)
    if not path_found:

        print(f'ATTN: cannot create symlink for {new_path} as {source_path} does not exist!')
        print('   ...skipping this symlink')
        return False, abs_new_path, abs_source_path

    # we need to run this script in the exact location the link will be built!
    original_cwd = os.getcwd()
    symlink_location = os.path.dirname(abs_new_path)
    os.chdir(symlink_location)
    rel_source_path = os.path.relpath(abs_source_path)
    rel_new_path = f'./{name_w_ext}'

    try:
        os.symlink(rel_source_path, rel_new_path)
        print(f'Symlink creation succeeded for audio in {abs_source_path}, linked in {abs_new_path}')
        os.chdir(original_cwd)
        return True, abs_new_path, abs_source_path
    
    except Exception as error:
        print(f'Symlink creation failed with error: {error}')
        os.chdir(original_cwd)
        return False, abs_new_path, abs_source_path
    

def download_audio(interview_list, interview_id_list,audio_url_list,output_folder_list,overwrite=False,is_symlink=False):
    '''
    Download the interview audio according to list of titles and corresponding audio urls returned from the StoryCorps API
    
    Parameters
    ----------
    interview_list : list
         List of interview titles that will be downloaded (meet the search criteria)
    audio_url_list : list
        List of audio URLs that correspond to the interviews that will be downloaded
    output_folder : str
        Name of the output folder corresponding to the initiative, where the audio will be saved
    output_folder_list : list
        List of list of initiatives that correspond to interviews that will be downloaded. 
        If given as a string instead of a list, every interview is downloaded to the same output folder
    overwrite : bool, optional
        If true, overwrites any existing files. If false, skips downloading files that already exist in output folder. The default is False.
    is_symlink : bool, optional
        If true, also writes symlink of audio file to the output folder. If false, only writes true audio file to main output directory. The default is True (writes symlink).
    Returns
    ---------
    None
    
    '''
    
    # create list of lists of output folders for where to save the audio file symlink
    if not isinstance(output_folder_list,list):
        print(f'WARNING! Output folder list given as {output_folder_list}. Audio symlinks will only be saved to {output_folder_list}')
        output_folder_list = [[output_folder_list] for _ in range(len(interview_list))]
            
    for interview_title,interview_id,url,interview_output_folder_list in zip(interview_list,interview_id_list,audio_url_list,output_folder_list):
        
        # create output filename using the clean interview title
        output_filename = clean_title(interview_title) + '_' + interview_id + '.mp3'
        # create full output path (for origial audio)
        nested_path = get_path_to_audio(output_filename) #TODO: test that this works better than using unidecode when creating title_clean - want to use it here rather than to clean title to maintain consistency with what's been downloaded already
        if nested_path == '[/[':
            nested_path = ''
        nested_path = nested_path.replace('/[','').replace('[/','')
        output_path = os.path.join(STORYCORPS_PATH,AUDIO_FOLDER,'all_audio',nested_path,output_filename)
        
        # Check if output file already exist, download if not
        is_downloaded_already = os.path.isfile(output_path)
        if not is_downloaded_already or (is_downloaded_already and overwrite):
            # download audio
            print(f'... attempting to download audio for {interview_title}')
            download_audio_file(url,output_path)
        
        is_downloaded_now = os.path.isfile(output_path) # get updated download status
        
        # Update metadata with audio path if downloaded
        if is_downloaded_now and not is_downloaded_already:
            global METADATA_DICT
            interview_key = interview_id.upper()
            METADATA_DICT[interview_key]['audio_path_gbl'] = os.path.dirname(output_path)
            if SAVE_METADATA_BY_INTERVIEW:
                metadata_dict_file = output_path.replace(AUDIO_FOLDER, 
                                                      METADATA_FOLDER)
                metadata_dict_file = metadata_dict_file.replace(os.path.join('all_audio',nested_path), 
                                                                os.path.join('interview_metadata', 
                                                                             'all_interview_metadata',
                                                                             nested_path))
                metadata_dict_file = metadata_dict_file.replace('.mp3','json')
                if os.path.exists(metadata_dict_file):
                    with open(metadata_dict_file,'r',encoding='utf-8') as f:
                        metadata_dict_interview = json.load(f)
                    metadata_dict_interview['audio_path_gbl'] = os.path.dirname(output_path)
                    with open(metadata_dict_file,'w',encoding='utf-8') as f:
                        json.dump(metadata_dict_interview,f)                   
        
        if not is_downloaded_now: # only continue to symlink creation if file is downlaoded
            continue
        
        if not is_symlink:
            continue
        
        
        
        print('...skipping making symlinks')
        print('IMPORTANT: REMOVE THIS MESSAGE ONCE SCRIPT IS UPDATED AND CONFIRMED TO SAVE SYMLINKS TO CORRECT LOCATION USING LATEST SCRIPTS')
        continue
    
    
        # create initiative output path (for symlinks)
        for output_folder in interview_output_folder_list:
            is_nested = return_group_labels(output_folder,input_type='folder',return_type='is_nested')
            if not is_nested:
                output_path_initiative = os.path.join(STORYCORPS_PATH,AUDIO_FOLDER, output_folder, output_filename)
            elif is_nested and output_folder!='ANY':
                output_path_initiative = output_path.replace('all_audio',output_folder)
            else:
                output_path_initiative = None
            
                       

                
            # Check if symlink already exists          
            symlink_file = os.path.join(output_path_initiative,output_filename)
            print(symlink_file)
            is_symlinked = os.path.isfile(symlink_file)
            if is_symlinked:
                print(f'... file symlink is already created for {interview_title}')
                # we never need to recreate symlinks, even when we overwrite audio
                continue
            else:
                # create symbolic link for downloaded audio
                create_symlink(output_filename, 
                               output_path, 
                               output_path_initiative, 
                               alphabetized = is_nested)
    
def download_audio_file(url,output_filename):
    '''
    Download audio file given a url returned by the StoryCorps API

    Parameters
    ----------
    url : str
        URL for the audio corresponding to an interview
    output_filename : str
        Filename of the audio file

    Returns
    -------
    None.

    '''
    
    # Download audio

    if ('https://storycorpsarchive.s3' in url):
        
        try:
            
            current_auth = SESSION.headers['Authorization']
            SESSION.headers['Authorization'] = None # remove auth
            response = make_request_with_retry(url, stream=True)
            SESSION.headers['Authorization'] = current_auth # add auth back in
                
            with open(output_filename,'wb') as output:
                # output.write(response.read())        
                output.write(response.content) 
            print(f'... ... {output_filename} downloaded')
            
        except Exception as e:
            print(f'... ... Did not download from {url}')
            print(e)
        
    elif ('https://archive.storycorps.org' in url):        
        
        try:

            response = make_request_with_retry(url, stream=True)
                
            with open(output_filename,'wb') as output:
                # output.write(response.read())        
                output.write(response.content) 
            print(f'... ... {output_filename} downloaded')
            
        except Exception as e:
            print(f'... ... Did not download from {url}')
            print(e)      
    
    else:
        print(f'... ... Did not recognize audio url:\n  {url}')

         
def check_existing_files(output_filename):
    '''
    Check if file already exists using global EXISTING_FILES
    '''
    if output_filename:
        if output_filename in EXISTING_FILES:
            print('File already downloaded!')
            return True
        else:
            return False

def get_existing_files(output_folder):
    '''
    Retrieve all existing audio (mp3) files from a directory

    Parameters
    ----------
    output_folder : str
        Name of output folder corresponding to an initiative

    Returns
    -------
    set
        Names of files that already exist in output folder

    '''
    
    print(f'Collecting existing files in {output_folder}...')
    
    folder_path = os.path.join(STORYCORPS_PATH,AUDIO_FOLDER,output_folder)
    
    file_list = glob.glob(folder_path + '**/**/*.mp3', recursive=True)
    
    print(f'...Complete! {len(file_list)} files found.')
    
    return set(file_list)

def load_json(group, 
              include_interview=False, 
              include_participant=False, 
              include_survey=False):
    '''
    Load existing metadata and/or survey data into dictionaries for updating

    Parameters
    ----------
    INCLUDE_INTERVIEW : bool, optional
        If true, load metadata file that includes interview metadata. The default is False.
    INCLUDE_PARTICIPANT : bool, optional
        If true, load metadata file that includes participant metadata. The default is False.
    INCLUDE_SURVEY : bool, optional
        If true, load survey data file. The default is False

    Returns
    -------
    None.

    '''
    
    global METADATA_DICT, SURVEY_DICT
           
    if (include_interview or include_participant) and group:
        
        if group!='ANY':
            # Create full path to metadata file
            metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata',f'interview_metadata_{group}.json')

        else:
            metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata','interview_metadata.json')

            
        # Check if metdata file already exists
        if os.path.isfile(metadata_file):
            # Load pre-existing metadata file into dictionary
            print(f'Loading {metadata_file}...')
            with open(metadata_file,'r', encoding='utf-8') as file: 
                METADATA_DICT = json.load(file)
        else:
            # If file does not exist, create dictionary
            METADATA_DICT = {}            
        
    if include_survey:
        
        # Create full path to survey data file
        survey_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_surveys',f'interview_surveys_{group}.json')
        # Check if survey data file already exists
        if os.path.isfile(survey_file):
            # Load pre-existing survey data file into dictionary
            print(f'Loading {survey_file}...')
            with open(survey_file,encoding='utf-8') as file: 
                SURVEY_DICT = json.load(file)
        else:
            # If file does not exist, create dictionary
            SURVEY_DICT = {}
        

def save_json(group):
    '''
    Save global METADATA_DICT (metadata dictionary) to JSON file
    
    Parameters
    ----------
    None.
    
    Returns
    ---------
    None.
    '''
    
    if (INCLUDE_INTERVIEW or INCLUDE_PARTICIPANT) and group:
        if group!='ANY':
            metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata',f'interview_metadata_{group}.json')
        else:
            metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata',f'interview_metadata.json')
        
        with open(metadata_file,'w',encoding='utf-8') as outfile:
            json.dump(METADATA_DICT,outfile,ensure_ascii=False)   
            
            
    else:
        print(f'No metadata files saved because no metadata was created for the group, "{group}"')      

def save_interview_json(metadata_dict_interview,title,interview_id): 
    
    # clean title and create output filename
    output_filename = clean_title(title) + '_' + interview_id + '.json'
    
    # make full path
    nested_path = get_path_to_audio(output_filename.replace('.json','.mp3')) #TODO: test that this works better than using unidecode when creating title_clean - want to use it here rather than to clean title to maintain consistency with what's been downloaded already
    if nested_path == '[/[':
        nested_path = ''
    nested_path = nested_path.replace('/[','').replace('[/','')
    metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata','all_interview_metadata',nested_path,f'{output_filename}')
    
    # save
    with open(metadata_file,'w',encoding='utf-8') as outfile:
        json.dump(metadata_dict_interview,outfile,ensure_ascii=False) 
    
def combine_json(group):
    
    if (INCLUDE_INTERVIEW or INCLUDE_PARTICIPANT) and group:
        if group!='ANY':
            
            # name master metadata file
            master_metadata_file = os.path.join(STORYCORPS_PATH,METADATA_FOLDER,'interview_metadata','interview_metadata.json')
            # open master metadata file
            with open(master_metadata_file,'r',encoding='utf-8') as infile:
                METADATA_DICT_MASTER = json.load(infile)
            # merge in new metadata dict to master
            METADATA_DICT_MASTER.update(METADATA_DICT)
            # save out new master metadata dict
            with open(master_metadata_file,'w',encoding='utf-8') as outfile:
                json.dump(METADATA_DICT_MASTER,outfile,ensure_ascii=False)
                
        else:
            print(f'No metadata file exists for {group}, so no metadata files combined')
    
    else:
        print(f'No metadata files combined because no metadata was created for the group, "{group}"')             
    
def process_date_range(date_start,date_end,date_step=1):
    '''
    Create list of dates corresponding to date ranges to query. We use a filter to
    query certain date ranges to ensure we do not exceed the record limit of 10,000
    due to use of elastisearch by the StoryCorps API. Using the date range is most 
    important for Control interviews.

    Parameters
    ----------
    date_start : str
        Cutoff date, any interviews after this date should be returned in YYYY-MM-DD format
    date_end : str
        Cutoff date, any interviews before this date should be returned in YYYY-MM-DD format
    date_step : int (optional)
        Number of days to include in a single search query. The default is 1.

    Returns
    -------
    date_list : list
        Formatted date strings corresponding to date ranges to query

    '''
    # convert strings to datetime
    sdate = datetime.datetime.strptime(date_start,'%Y-%m-%d')
    edate = datetime.datetime.strptime(date_end,'%Y-%m-%d')
    # create list of dates according to start, end,and step size
    date_list = [(sdate+datetime.timedelta(days=x)).strftime('%Y-%m-%d') for x in range(0,(edate-sdate).days,date_step)]
    # add in end date, in case date step size excluded it
    if date_end not in date_list:
        date_list.append(date_end)
        
    return date_list           

def process_interviews_by_page(initiative, 
                          include_audio=False, 
                          include_interview=False, 
                          include_participant=False, 
                          include_survey=False, 
                          page_start=1,page_end=10000,
                          date_start=OLDEST_DATE,date_end=NEWEST_DATE,
                          overwrite_audio=False):
    
    # Return the initiative slug and output folder name
    _,initiative_tag,output_folder = return_group_labels(initiative)
    
    page_number = page_start
    page_end_this_search = page_end            
    while page_number <= page_end_this_search:
        
        print(f'Page {page_number}...')
        
        # Retrieve interviews for this page
        interview_dict_list,page_count,record_count = retrieve_interviews(page_number,initiative_tag,date_start,date_end)
        
        if page_count == 0:
            print('... No interviews retrieved')
            break
        
        if page_end_this_search>page_count:
            page_end_this_search = page_count
        
        print(f'... Retrieved {len(interview_dict_list)} interviews')
        
        # Parse through retrieved interviews to find audio urls
        # Retrieve and save metadata, too, if applicable
        interview_list, interview_id_list, audio_url_list, output_folder_list, _ = parse_interviews(interview_dict_list,
                             initiative_tag,
                             minimum_duration=MIN_AUDIO_LENGTH,
                             maximum_duration=MAX_AUDIO_LENGTH,
                             save_interview_metadata=include_interview, 
                             save_participant_metadata=include_participant)
        
        
        # Download audio, if applicable
        if include_audio:
            
            print(f'... Retrieved {len(interview_list)} audio urls')
            
            download_audio(interview_list,
                           interview_id_list,
                           audio_url_list,
                           output_folder_list,
                           overwrite=overwrite_audio,
                           is_symlink=MAKE_SYMLINKS)
        
        page_number += 1

def retrieve_taxonomies(include_participant=False):
    '''
    Retrieve taxonomies from StoryCorps API (as a global variable) 
    Taxonomies are a type of endpoint that are used to define standard 
    terms of classification.
    

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.
    include_participant : bool, optional
        If true, retrieve taxonomies related to participant metdata. The default is False.

    Returns
    -------
    None.

    '''
    
    global TAXONOMY_DICT
    TAXONOMY_DICT = {}
    
    print('Retrieving taxonomies...')
    
    # get initiatvie taxonomies
    url = f"your_path_here/taxonomies/initiative/terms?filter[orderby]=count&filter[order]=desc&page=1"
    response = make_request_with_retry(url)     
        
    if response.status_code == 200:
        TAXONOMY_DICT.update({'initiative':response.json()})
    else:
        print(response.status_code)
        
    # get participant taxonomies
    if include_participant:    
    
        taxonomy_list = ['gender', # sex
                         'sexual_orientation', 
                         'ethnicity', # race
                         'religion', # religious affiliation
                         'employment_sector']
        
        
        for taxonomy in taxonomy_list:

            page_end_this_search = 50        
            for page_number in range(1,page_end_this_search):
                
                url = f"your_path_here/taxonomies/{taxonomy}/terms?filter[orderby]=count&filter[order]=desc&page={page_number}"
                
                response = make_request_with_retry(url)
                    
                if response.status_code == 200:
                    
                    response_list = response.json()
                    if len(response_list)<1:
                        break
                        
                    if taxonomy in TAXONOMY_DICT.keys():
                        TAXONOMY_DICT[taxonomy].extend(response.json())
                    else:
                        TAXONOMY_DICT.update({taxonomy:response.json()})
                        
                else:
                    print(response.status_code)
                    break
                
    print('   ...taxonomies retrieved.')

                
def retrieve_and_download(initiative, 
                          include_audio=False, 
                          include_interview=False, 
                          include_participant=False, 
                          include_survey=False, 
                          page_start=1,page_end=10000,
                          date_start=OLDEST_DATE,date_end=NEWEST_DATE,
                          date_step=DATE_STEP,
                          overwrite_audio=False):
    '''
    Wrapper function to retrieve and download data from the StoryCorps API.

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.
    initiative : str
        Name of initiative to process. Formatting is consistent with output folder names.
    INCLUDE_AUDIO : bool, optional
        If true, download interview audio. The default is False.
    INCLUDE_INTERVIEW : bool, optional
        If true, download interview metadata. The default is False.
    INCLUDE_PARTICIPANT : bool, optional
        If true, download participant metadata. The default is False.
    INCLUDE_SURVEY : bool, optional
        If true, download sruvey data. The default is False
    page_start : int, optional
        Page to start processing. The default is 1.
    page_end : int, optional
        Max page to end processing. Processing will stop once a page returns no data or this page number is met. The default is 10000.
    date_start : str
        Cutoff date, any interviews after this date should be returned in YYYY-MM-DD format
    date_end : str
        Cutoff date, any interviews before this date should be returned in YYYY-MM-DD format    
    overwrite_audio : bool, optional
        If true, overwrites any existing files. If false, skips downloading files that already exist in output folder. The default is False.

    Returns
    -------
    None.

    '''
    global EXISTING_FILES
    
    # Return the initiative slug and output folder name
    _,initiative_tag,output_folder = return_group_labels(initiative)

    # Load existing audio symlinks
    if include_audio:
        
        # Load exsting filenames (loads files [symlinks] specific to initiative)
        EXISTING_FILES = get_existing_files(output_folder) 
    
    
    
    # Check if need to use date range for search, if record count = 10000
    _,page_count,record_count = retrieve_interviews(1,initiative_tag,date_start,date_end)
    
    if record_count == 0:
        print(f'No records found for {initiative_tag} from {date_start} to {date_end}')
        return
    
    if record_count < 10000:
        
        # process by page
        print(f'Processing {initiative_tag} ({date_start} to {date_end}), {page_count} pages...')
        
        # Retrieve interviews by page
        process_interviews_by_page(initiative,
                                  include_audio=include_audio,
                                  include_interview=include_interview, 
                                  include_participant=include_participant, 
                                  include_survey=include_survey, 
                                  page_start=page_start,
                                  page_end=page_end, 
                                  date_start=date_start,
                                  date_end=date_end,
                                  overwrite_audio=overwrite_audio)
    elif record_count >= 10000:
        # process by date range
        
        # Process dates into start/stop pairs
        date_list = process_date_range(date_start,date_end,date_step=date_step) 
        
        # Retrieve interviews by date and page
        for query_date_index,query_date_start in enumerate(date_list[:-1]):
            query_date_end = date_list[query_date_index+1]
            # If start date is 2024-01-01, API returns interviews on 2024-01-01 and after (inclusive)
            # If end date is 2024-02-02, API returns interviews before 2024-02-02 (exclusive)
            
            print(f'Processing {initiative_tag} ({query_date_start} to {query_date_end}), {page_count} pages...')
            
            # Retrieve interviews by page
            process_interviews_by_page(initiative,
                                      include_audio=include_audio,
                                      include_interview=include_interview, 
                                      include_participant=include_participant, 
                                      include_survey=include_survey, 
                                      page_start=page_start,
                                      page_end=page_end, 
                                      date_start=query_date_start,
                                      date_end=query_date_end,
                                      overwrite_audio=overwrite_audio)
        

def retrieve_interviews_by_id(interview_id_list,date_start,date_end):
    '''
    Retrieve interviews using StoryCorps API request

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API. 
    search_term : str
        Search term to use in request. 
    date_start : str
        Cutoff date, any interviews after this date should be returned in YYYY-MM-DD format
    date_end : str
        Cutoff date, any interviews before this date should be returned in YYYY-MM-DD format

    Returns
    -------
    interview_dict_list : list of dict
        Interview dictionaries including interview metadata
    total_page_count : int
        Total pages of records available for that search
    total_record_count : int
        Total records available for that search
        
    '''
    
    # initiate retrun variables
    interview_dict_list = []
    total_record_count = 0
    
    # search for interviews by initiative using interviews endpoint
    for interview_id in interview_id_list:
        
        print(f'Making request for {interview_id}...')
        
        search_url = f'your_path_here/interviews/{interview_id}?&filter[includeUnpublished]=0&filter[before]={date_end}&filter[after]={date_start}'
        # search for interviews by initiative using search endpoint
        # using a limit of 20 since the signed AWS links can expire: this ensures we have time to download all the audio before expiration
        # the smaller the limit, the more often the metadata dictionary json will be saved
        # if start date is 2024-01-01, API returns interviews on 2024-01-01 and after
        # if end date is 2024-02-02, API returns interviews before 2024-02-02   

        response = make_request_with_retry(search_url)
    

        
        try:
                
            if response.headers["Content-Type"] == "application/json; charset=UTF-8":
                # process response to add dict to list
                interview_dict_list.append(response.json())
                print(f'... Request was successful....')
            else:
                print(f'... Request failed, content type is {response.headers["Content-Type"]}')
                
        except Exception as e: 
            
            print(f'... Request FAILED....')
            print(response.status_code)
            print(e)
    
    total_record_count = len(interview_dict_list)
    
    return interview_dict_list, total_record_count

def process_interviews_by_id(interview_id_search_list, 
                          include_audio=False, 
                          include_interview=False, 
                          include_participant=False, 
                          include_survey=False, 
                          date_start=OLDEST_DATE,date_end=NEWEST_DATE,
                          overwrite_audio=False):
            
    
    # Retrieve interview info, including link to audio, using id
    interview_dict_list,record_count = retrieve_interviews_by_id(interview_id_search_list,date_start,date_end)
    
    if record_count == 0:
        print('... No interviews retrieved')
    else:

        print(f'... Retrieved {len(interview_dict_list)} interviews')
        
        # Parse through retrieved interviews to find audio urls
        # Retrieve and save metadata, too, if applicable
        interview_list, interview_id_list, audio_url_list, output_folder_list, _ = parse_interviews(interview_dict_list,
                             initiative_name=None,
                             minimum_duration=MIN_AUDIO_LENGTH,
                             maximum_duration=MAX_AUDIO_LENGTH,
                             save_interview_metadata=include_interview, 
                             save_participant_metadata=include_participant)
        
        
        
        # Download audio, if applicable
        if include_audio:
            
            print(f'... Retrieved {len(interview_list)} audio urls')
            #TODO: update code so that files are downloaded to the right initiative(s)
            download_audio(interview_list,
                           interview_id_list,
                           audio_url_list,
                           output_folder_list,
                           overwrite=overwrite_audio)
        
    return
        
def retrieve_and_download_by_id(interview_id_list, 
                          include_audio=False, 
                          include_interview=False, 
                          include_participant=False, 
                          include_survey=False, 
                          date_start=OLDEST_DATE,date_end=NEWEST_DATE,
                          date_step=DATE_STEP, 
                          batch_size=10,
                          overwrite_audio=False):
    '''
    Wrapper function to retrieve and download data from the StoryCorps API.

    Parameters
    ----------
    s : object
        Session object created by requests. Used for all requests made to API.
    initiative : str
        Name of initiative to process. Formatting is consistent with output folder names.
    INCLUDE_AUDIO : bool, optional
        If true, download interview audio. The default is False.
    INCLUDE_INTERVIEW : bool, optional
        If true, download interview metadata. The default is False.
    INCLUDE_PARTICIPANT : bool, optional
        If true, download participant metadata. The default is False.
    INCLUDE_SURVEY : bool, optional
        If true, download sruvey data. The default is False
    date_start : str
        Cutoff date, any interviews after this date should be returned in YYYY-MM-DD format
    date_end : str
        Cutoff date, any interviews before this date should be returned in YYYY-MM-DD format    
    batch_size : int
        Number of interviews to process to completion before moving on. The default is 10. Change this based on how long the AWS audio link is good for.
    overwrite_audio : bool, optional
        If true, overwrites any existing files. If false, skips downloading files that already exist in output folder. The default is False.

    Returns
    -------
    None.

    '''
    global EXISTING_FILES

    interview_id_count = len(interview_id_list)
    
    if interview_id_count == 0:
        print(f'No records found to request')
        return
       
    # process by batches
    # if we request too many interviews at one time, then the AWS links may expire before they can be downloaded
    print(f'Processing {interview_id_count} records, ({date_start} to {date_end}) in batches of {batch_size}...')
    
    batch_starts = range(0,interview_id_count,batch_size) # inclusive
    batch_ends = range(10,interview_id_count+batch_size,batch_size) # exclusive
    
    for batch_index,(batch_start,batch_end) in enumerate(zip(batch_starts,batch_ends)):
        
        print(f'--BATCH {batch_index}--')
        
        if batch_end > interview_id_count:
            batch_end = interview_id_count
        
        batch_interview_id_list = interview_id_list[batch_start:batch_end]
        
        # Retrieve interviews by id
        process_interviews_by_id(batch_interview_id_list,
                                  include_audio=include_audio,
                                  include_interview=include_interview, 
                                  include_participant=include_participant, 
                                  include_survey=include_survey, 
                                  date_start=date_start,
                                  date_end=date_end, 
                                  overwrite_audio=overwrite_audio)
          
            
#%% Setup

# define initiative dictionary (available initiatives: english, recorded by storycorps)
# "slug" is used in storycorps URL (referred to as the 'slug' in the API documentation)
# "folder" is the name of the output folder we defined
# "name" is the name of the initiative in the StoryCorps archive
INITIATIVE_DICT = {
                    'Legacy': {'slug':'storycorps-legacy',
                               'folder_old': 'Legacy', 
                               'name':'StoryCorps Legacy', 
                               'is_nested':False},
                    'MemoryLoss': {'slug':'memory-loss-initiative',
                               'folder_old': 'MemoryLoss', 
                               'name':'Memory Loss Initiative', 
                               'is_nested':False},
                    'MilitaryVoices': {'slug':'military-voices-initiative',
                               'folder_old': 'MilitaryVoices', 
                               'name':'Military Voices Initiative', 
                               'is_nested':False},
                    'September11th': {'slug':'september-11th-initiative',
                               'folder_old': 'September11th', 
                               'name':'September 11th Initiative', 
                               'is_nested':False},
                    'NationalTeachers': {'slug':'national-teachers-initiative',
                               'folder_old': 'NationalTeachers', 
                               'name':'National Teachers Initiative', 
                               'is_nested':False},
                    'BrightnessInBlack': {'slug':'brightness-in-black',
                               'folder_old': 'BrightnessInBlack', 
                               'name':'Brightness In Black', 
                               'is_nested':False},
                    'MigrantVoices': {'slug':'migrant-voices', # tapestry of voices
                               'folder_old': 'MigrantVoices', 
                               'name':'Tapestry Of Voices', 
                               'is_nested':False},
                    'MuslimVoices': {'slug':'muslim-voices', # anwar collection of muslim voices
                               'folder_old': 'MuslimVoices', 
                               'name':'Anwar Collection Of Muslim Voices', 
                               'is_nested':False},
                    'Griot': {'slug':'griot-initiative',
                               'folder_old': 'Griot', 
                               'name':'Griot Initiative', 
                               'is_nested':True},
                    'Historias': {'slug':'historias-initiative',
                               'folder_old': 'Historias', 
                               'name':'Historias Initiative', 
                               'is_nested':False},
                    'Outloud': {'slug':'storycorps-outloud',
                               'folder_old': 'Outloud', 
                               'name':'StoryCorps OutLoud', 
                               'is_nested':False},
                    'OneSmallStep': {'slug':'oss',
                               'folder_old': 'OneSmallStep', 
                               'name':'One Small Step', 
                               'is_nested':False},
                    'Control' : {'slug':'',
                                'folder_old': 'Control', 
                                'name':'', 
                                'is_nested':True},
                    'ANY' : {'slug':None,
                             'folder_old':None,
                             'name':None, 
                             'is_nested':True},
                    }
# update dictionary to use new folder names according to audio reorg
for group in INITIATIVE_DICT.keys():
    if group=='Control':
        INITIATIVE_DICT[group]['folder'] = 'control'
        continue
    if INITIATIVE_DICT[group]['folder_old']:
        INITIATIVE_DICT[group]['folder'] = INITIATIVE_DICT[group]['slug'].replace('-','_')
    else:
        print(f'No audio folder for {group}; saving to main directory')
        INITIATIVE_DICT[group]['folder'] = ''
        
global REQUEST_LIST, REQUEST_TIMES
REQUEST_TIMES = [] # create list to which request times will be appended
REQUEST_LIST = []

create_directories()
        
#%%

if __name__ == '__main__':
    
    # Set up input arguments
    parser = argparse.ArgumentParser()
    parser.add_argument('initiative', type=str) # group name: 'Control', 'MemoryLoss', 'Leagcy','MilitaryVoices', 'ANY' (this is the "key" in the INITIATIVES dict)
    parser.add_argument('username',type=str)
    parser.add_argument('password',type=str)

    parser.add_argument('--download_audio', action='store_true', help='Retrieve and download interview audio')
    parser.add_argument('--download_interview_metadata', action='store_true', help='Retrieve and download interview details (metadata)')
    parser.add_argument('--download_participant_metadata', action='store_true', help='Retrieve and download interview participant metadata')
    parser.add_argument('--download_surveys', action='store_true', help='Retrieve and download interview survey data')
    parser.add_argument('--overwrite_audio',action='store_true',help='Overwrite existing audio files')
    parser.add_argument('--save_at_end',action='store_true',help='Saves metadata at end of all requests instead of per page')
    parser.add_argument('--combine_metadata',action='store_true',help='Combines metadata for initiative into master metadata file')
    parser.add_argument('--save_metadata_by_interview',action='store_true',help='Saves out a separate json file of metadata for each interview processed')
    parser.add_argument('--save_metadata_by_group',action='store_true',help='Saves out a json file of metadata for each group/initiative that includes every interview processed')
    parser.add_argument('--load_saved_taxonomy',action='store_true',help='Load the existing taxonomy dictionary instead of making requests to API to create new one')
    parser.add_argument('--save_taxonomy', action='store_true',help='Saves taxonomy dictionary as json - to metadata location')
    parser.add_argument('--output_path',type=str, help='Path to save output')
    parser.add_argument('--audio_folder',type=str,help='Name of audio folder in output path')
    parser.add_argument('--make_symlinks', action='store_true',help='Make audio symlink in group/initiative folder')
    parser.add_argument('--metadata_folder',type=str,help='Name of metadata folder in output path')
    parser.add_argument('--survey_folder',type=str,help='Name of survey folder in output path')
    
    parser.add_argument('--min_audio_length',type=float,help='Minimum duration (in minutes) that audio must be to be retrieved')
    parser.add_argument('--max_audio_length',type=float,help='Maximum duration (in minutes) that audio must be to be retrieved')
    parser.add_argument('--recorded_language',type=str,help='Language (according to StoryCorps) that audio must be to be retrieved. Only single language audio is supported at this time.')
    parser.add_argument('--recording_type',type=str,help='Recorded by type (StoryCorps, App, or None) that audio must be to be retrieved.')

    parser.add_argument('--interview_ids', type=str, help='id(s) of interview(s) to be processed; otherwise, process all files according to initiative criteria')
    parser.add_argument('--interview_ids_file', type=str, help='text file with comma-separated id(s) of interview(s) to be processed; otherwise, process all files according to initiative criteria')

    parser.add_argument('--max_request_rate',type=int,help='Max requests per minute allowed by the API.')
    parser.add_argument('--oldest_date',type=str,help='Date in YYYY-MM-DD after which to search for interviews')
    parser.add_argument('--newest_date',type=str,help='Date in YYYY-MM-DD before which to search for interviews')
    parser.add_argument('--ntasks',type=int,help='Number of tasks (processes) - used to adjust request rate')
    
    # Parse arguments
    args = parser.parse_args()
    
    group = args.initiative
    username = args.username
    password = args.password
    
    update_globals(args)
    
    # Log in to StoryCorps API
    SESSION = login(username,password)

    # Retrieve taxonomies, if applicable
    if LOAD_TAXONOMY:
        taxonomy_fullpath = os.path.join(STORYCORPS_PATH, 
                               METADATA_FOLDER,
                               'interview_metadata', 
                               'taxonomy_dict.json')
        if os.path.isfile(taxonomy_fullpath):
            with open(taxonomy_fullpath,'r') as file:
                TAXONOMY_DICT = json.load(file)
        else:
            print(f'Looked for\n{taxonomy_fullpath}\nBut could not find taxonomy json file... Creating new one')
            retrieve_taxonomies(include_participant=INCLUDE_PARTICIPANT)
    else:
        retrieve_taxonomies(include_participant=INCLUDE_PARTICIPANT)
        
    if SAVE_TAXONOMY:
        with open(os.path.join(STORYCORPS_PATH, 
                               METADATA_FOLDER,
                               'interview_metadata', 
                               'taxonomy_dict.json'),'w') as file:
            json.dump(TAXONOMY_DICT,file)
    
    if not args.interview_ids and not args.interview_ids_file: # process by group/initiative
    
        # Load any existing metadata, if applicable
        load_json(group, 
                  include_interview=INCLUDE_INTERVIEW, 
                  include_participant=INCLUDE_PARTICIPANT, 
                  include_survey=INCLUDE_SURVEY)
        
    
                
        # Retrieve new data
        retrieve_and_download(group, 
                              include_audio=INCLUDE_AUDIO, 
                              include_interview=INCLUDE_INTERVIEW, 
                              include_participant=INCLUDE_PARTICIPANT, 
                              include_survey=INCLUDE_SURVEY, 
                              overwrite_audio=OVERWRITE_AUDIO, 
                              date_start=OLDEST_DATE,date_end=NEWEST_DATE)
    
    else: # process by interview id
    
        group='ANY' # can be any initiative
        
        if args.interview_ids:
            interview_id_string =args.interview_ids
            interview_id_list = interview_id_string.split(',')
        elif args.interview_ids_file:
            interview_ids_file = args.interview_ids_file
            with open(interview_ids_file, 'r') as file:
                interview_id_string = ','.join(file.readlines())
            interview_id_list = interview_id_string.split(',')
        
        load_json(group, 
                  include_interview=INCLUDE_INTERVIEW, 
                  include_participant=INCLUDE_PARTICIPANT, 
                  include_survey=INCLUDE_SURVEY)
        
        retrieve_and_download_by_id(interview_id_list, 
                              include_audio=INCLUDE_AUDIO, 
                              include_interview=INCLUDE_INTERVIEW, 
                              include_participant=INCLUDE_PARTICIPANT, 
                              include_survey=INCLUDE_SURVEY, 
                              overwrite_audio=OVERWRITE_AUDIO, 
                              date_start=OLDEST_DATE,date_end=NEWEST_DATE)
    
    # Save metadata file, if applicable
    if (INCLUDE_INTERVIEW or INCLUDE_PARTICIPANT) and SAVE_AT_END and SAVE_METADATA_BY_GROUP:    
        save_json(group)
        
    # Combine metadata file with "master" metadata file, if applicable
    # This overwrites any existing data for the interview in the "master" metadata file
    if COMBINE_METADATA: 
        combine_json(group)

    # write requests log
    write_responses_to_csv(group)
    