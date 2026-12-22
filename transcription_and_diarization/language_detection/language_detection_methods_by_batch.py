"""
This script contains methods for determining the language probability for StoryCorps audio files

Author: Skyler Heininger (Glass Brain Lab), 09/17/2023

UPDATES:
- 8/21/2024 (AO): Added argument parsing to run on VACC whisper environment and process by batch
- 12/22/2026 (AO): created public release version
    
    
"""
import warnings
import glob
import csv
import numpy as np
import os
import argparse
import sys

# Turn off warnings since I at least have a deprecated package warning
warnings.filterwarnings("ignore")

# Yes this is an import not at top of file, it uses a deprecated package and throws a warning
import whisper


def detect_language_threshold(infile, model, threshold=0.6, threshold_language='en', save=False, outfile="results.csv"):
    """
    Method detect_language_threshold will detect the language of the inputted file, and write
    the maximum probability to the output csv. This will also return the max probability.
    The model needs to be passed in as it takes a while to load the model. Threshold defaults to 0.6 for language
    english, change this if desired.
    :param infile: Input mp3, wav, m4a, etc file
    :param model: Whisper model to use for language detection
    :param threshold: Threshold for the probability to be above. Default to 0.6 to threshold for accents.
    :param threshold_language: Specific language being thresholded across.
    :param save: whether the results should be saved or not, defaults to False
    :param outfile: result .csv file
    :return: max language, max probability (max is most likely, i.e. highest probability). This will only return
    this if it is above the threshold, which if it isn't it will return false. As a result, the output can be used
    as a boolean, since any output will be considered "truthy".
    """

    # Load audio into correct form for detect_language
    # See https://lablab.ai/t/whisper-tutorial for this
    audio = whisper.load_audio(infile)
    audio = whisper.pad_or_trim(audio)
    mel = whisper.log_mel_spectrogram(audio).to(model.device)

    # Detect the language
    _, probs = model.detect_language(mel)

    # This is looking at the max language and the probability for the output
    max_lang = max(probs, key=probs.get)
    max_val = probs[max_lang]

    # Initializing variables
    second_max_lang = ""
    second_max_val = 0

    # iterate through the dictionary
    max2 = 0
    for k in probs.keys():
        v = probs[k]
        if max2 < v < max_val:
            max2 = v
            second_max_val = max2
            second_max_lang = k

    # Save max results
    if save:
        output_string = infile + "," + str(probs[threshold_language]) + "," + \
                        str(max_lang) + "," + str(max_val) + "," + \
                        str(second_max_lang) + "," + str(second_max_val) + "\n"

        with open(outfile, 'a') as f:
            f.write(output_string)

    # Now look for the thresholding language
    if probs[threshold_language] < threshold or probs[threshold_language] < max_val:
        # for implementing this, you can use the following:
        # function call: language, value = detect_language_threshold(infile, model,...etc)
        # implementation: if language and value:
        # Since this is returning either false booleans or floats, this works with the truthiness of the
        # floats to pass if they have a value. If for some reason this isn't working (different versions of python)
        # You can instead use: if language != False and value != False:
        return False, False
    else:
        return max_lang, max_val


def detect_on_files(file_list, model_name="medium", outfile="results.csv",
                        outfile_total="totalled_results.csv", threshold=0, threshold_language='en',
                        save_all_results=False):
    """
    This will use the method detect_language_threshold on all the files in a directory. This was used for getting
    the language data on all languages in the dataset and likely won't be useful in the pipeline.
    :param file_list: Inputted files to go through.
    :param model_name: Inputted model. This has to be a non-.en model as it needs detecting capabilities.
    :param outfile: Output file to write results to.
    :param outfile_total: Output file to write the totals for each language to.
    :param threshold: Threshold to be applied.
    :param threshold_language: The threshold language to be applied over
    :param save_all_results: saves all results for each file to the outfile parameter.
    :return: Average of all probabilities, in a dictionary.
    """

    # Obtain list of iterated - over files - pull from the results file
    valid = True
    try:
        already_loaded = np.loadtxt(outfile,
                                    delimiter=",", dtype=str)
        valid = True
        already_loaded = already_loaded[0, :]
    except Exception as e:
        already_loaded = []

    # return if empty - no more to do or files not working
    if len(file_list) == 0:
        print("problem")
        return

    # write headers of files only if files are empty
    if len(already_loaded) == 0:
        with open(outfile, 'a') as f:
            f.write(f"File,{threshold_language},Max Language,Max Probability\n")

    # Load the model
    model = whisper.load_model(model_name)

    # Initiate dictionary for lists of each input for each language
    lang_dict = {}

    # Loop through all files and get probabilities (individual results are being sent into output file)
    for file in file_list:
        try:
            language, probability = detect_language_threshold(file, model, threshold=threshold,
                                                          outfile=outfile, save=save_all_results,
                                                          threshold_language=threshold_language)
        except Exception as e:
            language = False
            probability = False
            with open("errors.csv", 'a') as f:
                f.write(file + "|" + str(e) + "\n")
        if not language and not probability:
            continue
        else:
            if language not in lang_dict.keys():
                lang_dict[language] = [probability]
            else:
                lang_dict[language].append(probability)

    # get the averages for the dictionary
    mean_lang_dict = {}
    for language in lang_dict:
        # Float division since otherwise it will round
        mean_lang_dict[language] = float(sum(lang_dict[language])) / len(lang_dict[language])

    # add averages for each language to csv
    with open(outfile_total, 'a') as o:
        o.write("language,mean,number of occurrences\n")
        for lang in mean_lang_dict:
            o.write(str(lang) + "," + str(mean_lang_dict[lang]) + "," + str(len(lang_dict[lang])) + "\n")
    return mean_lang_dict


if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description='Detect language of audio files using Whisper')
    parser.add_argument('input_dir', type=str, help='directory path containing MP3 files, or name of text file listing full path to MP3 files')
    parser.add_argument('output_dir', type=str, help='directory path where results should be saved')
    
    parser.add_argument('output_file',type=str,help='base filename for language output')
    parser.add_argument('batch_size', type=int, help='number of files to process in each batch')
    parser.add_argument('batch_index', type=int, help='index of the current batch to process') # This will specify the job's batch
    
    # Parse aguments into variables
    args = parser.parse_args()
    input_dir = args.input_dir
    output_dir = args.output_dir
    
    output_file = args.output_file
    batch_size = args.batch_size
    batch_index = args.batch_index

    # List files in the input directory
    if input_dir.endswith('.txt'):
        with open(input_dir,'r',encoding='utf_8_sig') as file:
            file_text = file.readlines()
            all_files = sorted(file_text[0].split(','))    
    elif input_dir.endswith('.csv'):
        print('Have not coded CSV input yet')
    else:
        all_files = sorted(glob.glob(os.path.join(input_dir,'*.mp3')))
    print(f'Found {len(all_files)} to process in {input_dir}...')
    
    # Determine the files for this batch
    start_idx = batch_index * batch_size
    end_idx = min(start_idx + batch_size, len(all_files))
    batch_files = all_files[start_idx:end_idx]

    if not batch_files:
        print(f"No files to process for batch {batch_index}")
        sys.exit(0)
        
    print(f'Processing files from: {input_dir}')
    print(f'Results to: {output_dir}')
    print(f'Processing batch {batch_index}, files {start_idx} to {end_idx - 1}')
    
    # Detect on files

    outfile = os.path.join(output_dir,"language_detection_results_" + str(output_file) + ".csv")
    outfile_total = os.path.join(output_dir,"total_language_detection_results_" + str(output_file) + ".csv")

    detect_on_files(batch_files, outfile=outfile, outfile_total=outfile_total, 
                    save_all_results=True)
    
    print(f'Done processing. Ouputs saved to {outfile}')
