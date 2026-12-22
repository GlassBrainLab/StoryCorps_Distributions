# -*- coding: utf-8 -*-
"""
Identify audio files likely to contain repeating segments based on SNR

SNR (signal to noise ratio) = peak correlation / standard deviation of correlation signal
- a higher SNR indicates more similar audio

General Method:
    1. load audio and optionally resample or reverse it
    2. extract reference segment (first n seconds)
    3. split audio into k segments (start with prime numbers for k) with expected boundaries
    4. extract test segment (first n seconds of each segment)
        - apply sliding window to check +/- t seconds from segment start
    5. calculate similarity score between reference and test signal
    6. repeat steps 4-5 for k repeats
        - if similarity score meets threshold criteria, then evaluate multiples of k
    7. report k repeats with best similarity score
    
SNR Similarity Score Calculation:
    I. specify parameters: downsample, segment duration, maximum segments, window slide, window step size, SNR threshold
    For each comparison between reference and test signal:
    II. calculate correlation using lfilter and time-reversed reference segment: "filter" the signal with the reversed template
    III. calculate the SNR

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% import
import os
import traceback
import pandas as pd
from glob import glob
import time
import argparse
import librosa
import numpy as np
from scipy.signal import lfilter

#%% Track elapsed time for progress messages

start_time = time.time()

#%% Functions

def primes_upto(n):
    '''
    Calculate all primes up to or equal to a value of n

    Parameters
    ----------
    n : int
        Numerical value given as a maximum for which to calculate primes that occur.

    Returns
    -------
    list
        Prime numbers that occur up to or equal to n

    '''
    sieve = [True]*(n+1)
    sieve[0:2] = [False, False]
    for p in range(2, int(n**0.5)+1):
        if sieve[p]:
            for m in range(p*p, n+1, p):
                sieve[m] = False
    return [i for i in range(2, n+1) if sieve[i]]
                                                     
def list_audio_files(input_dir, extensions=('.mp3', '.wav'), recursive=True):
    '''
    Gather audio files from a directory to process

    Parameters
    ----------
    input_dir : str
        Path to files
    extensions : tuple, optional
        Extensions to look for in input directory. The default is ('.mp3', '.wav').
    recursive : bool, optional
        Search input directory recursively if True. The default is True.

    Returns
    -------
    list
        Files with extensions found in input directory.

    '''
    pattern = '**/*' if recursive else '*'
    return [
        f for ext in extensions
        for f in glob(os.path.join(input_dir, pattern + ext), recursive=recursive)
    ]

def streaming_correlation(template, signal):
    """
    Computes streaming cross-correlation of signal with time-reversed template using lfilter.
    Returns the correlation array.
    
    Notes
    -----
    This is a causal FIR-filter output, not a normalized correlation
    coefficient; peak magnitude is normalized separately by its standard
    deviation in the calling function.

    Parameters
    ----------
    template : array of float
        Time-reversed audio sample
    signal : array of float
        Signal of audio sample to compare
    
    Returns
    -------
    array of float
        Cross-correlation of signal and template
        
    """
    # template should be time reversed already
    return lfilter(template, [1.0], signal)

def find_best_repeat_k_correlation(audio_path, n_max=15, win_duration=300,
                                   threshold_sigma=8.0, slide_range=5, slide_step=1,
                                   downsample_sr=None, return_all=False, use_reverse_search=False):
    """
    Finds the best repetition count k by cross-correlating the first win_duration seconds
    with segments starting at total_duration/k (± slide_range), using a threshold on normalized correlation peak.
    
    Parameters
    ----------
    audio_path : str 
        Path to audio file
    n_max : int, optional
        Maximum number of repeats to look for (maximum value for which to calculate prime number up to). Default is 15.
    win_duration : int or float
        Duration (in seconds) of audio to include in each sliding window. Default is 300.
    threshold_sigma : float
        Correlation threshold over which correlation values need to be to be considered a repeat. Default is 8.0.
    slide_range : int or float
        Duration (in seconds) of audio to consider before and after each repeat boundary
    slide_step : int or float
        Duration (in seconds) of audio to slide each window
    downsample_sr : int or float
        Sampling rate to downsample to. Default is None
    return_all : bool
        Return dicts of all correlation comparisons (not just the best correlation) if True. Default is False.
    use_reverse_search : bool
        Use audio at the end of the audio file as template instead of the start and search from back to front if True. Default is False.
        
    
    Returns
    -------
    total_dur_min : float, optional
        Total duration of the audio file, in minutes
    best_k : int
        Number of segments to split audio into to maximum correlation score
    best_score : float
        Maximum correlation score for all tested number of segments
    best_dur : float
        Duration of the segment in minutes when split into k segments
    best_s : int, optional
        Index of the sample where maximum correlation is achieved
    all_results : dict, optional
        Maximum correlations for every test of splitting into k segments
    all_durations : dict, optional
        Durations corresponding to every test of splitting into k segments
    all_samples : dict, optional
        Index of samples of maximum correlactino for every test of splitting into k segments
        
    """
    print(f'... loading file ...{round(time.time()-start_time,2)} s')
    y, sr = librosa.load(audio_path, sr=downsample_sr)
    total_dur = len(y) / sr
    total_dur_min = total_dur / 60
    print(f"... loaded at {sr} Hz, duration {total_dur_min:.2f} min")
    print(f'... ... {round(time.time()-start_time,2)} s')

    if use_reverse_search:
        print(f'... preparing audio to reverse search for repeats using the last audio as template')
        y = np.flipud(y)
        
    win_samp = int(win_duration * sr)
    if len(y) < win_samp:
        raise ValueError("Audio shorter than the analysis window")

    # Extract and reverse the template segment
    template = y[:win_samp][::-1]

    candidates = [2] + [p for p in primes_upto(n_max) if p != 2]
    tested = set()
    best_k, best_score, best_dur, best_s = None, -float('inf'), float('inf'), None
    all_results = {}
    all_durations = {}
    all_samples = {}
    
    def evaluate(k):
        """Return the highest valid SNR, duration, and sample offset for count k."""
        start = total_dur / k
        max_snr = -float('inf')
        max_s = np.nan
        dur = total_dur / k

        if slide_range==0 and slide_step==0:
            shifts = np.array([0])
        elif slide_step == 0:
            shifts = np.array([-slide_range,slide_range])
        elif slide_range == 0:
            shifts = np.array([-slide_step,slide_step])
        else:
            shifts = np.arange(-slide_range, slide_range + slide_step, slide_step)
            
        for shift in shifts:
            s = int((start + shift) * sr)
            if s < 0 or s + win_samp > len(y):
                continue
            segment = y[s:s + win_samp]

            corr = streaming_correlation(template, segment)
            # Compute peak correlation magnitude and normalize by stddev
            # Score = maximum absolute filter response / standard deviation.
            peak = np.max(np.abs(corr))
            std = np.std(corr)
            if std == 0:
                continue
            snr = peak / std

            if snr > max_snr:
                max_snr = snr
                max_s = s
                
        return max_snr, dur, max_s

    # Start with broad search of repetition canddiates to avoid retesting repetition counts.
    queue = list(candidates)
    while queue:
        k = queue.pop(0)
        if k in tested:
            continue
        tested.add(k)

        score, segment_dur, segment_sample_start = evaluate(k)
        segment_dur_min = segment_dur / 60
        all_results[k] = score
        all_durations[f'{k} minutes'] = segment_dur_min
        all_samples[f'{k} start sample'] = segment_sample_start
        
        print(f"... Checked k={k:<2} ({segment_dur_min:.2f} mins) → correlation SNR = {score:.2f}")

        if return_all:
            # Always track the best score regardless of threshold
            if score > best_score:
                best_score, best_k, best_dur, best_s = score, k, segment_dur_min, segment_sample_start
            # Only enqueue multiples if above threshold
            if score >= threshold_sigma:
                for m in range(2, (n_max // k) + 1):
                    km = k * m
                    if km <= n_max and km not in tested:
                        queue.append(km)
        else:
            # Only update best if the score beats the current and is above threshold
            if (score > best_score) and (score >= threshold_sigma):
                best_score, best_k, best_dur , best_s = score, k, segment_dur_min, segment_sample_start
                for m in range(2, (n_max // k) + 1):
                    km = k * m
                    if km <= n_max and km not in tested:
                        queue.append(km)

    if return_all:
        return total_dur_min, best_k, best_score, best_dur, best_s, all_results, all_durations, all_samples
    else:
        return best_k, best_score, best_dur
    
#%% Main batch function
def main_batch(
    input_dir,
    batch_size=0,
    batch_index=0,
    duplicate_counts=[2,3,4],
    is_recursive=True,
    win_duration=300,
    threshold=20.0,
    downsample_sr=8000,
    slide_range=5,
    slide_step=1, 
    use_reverse_search=False
):
    '''
    Analyze one indexed batch of audio files and collect repeat diagnostics.

    Parameters
    ----------
    input_dir : str or list[str]
        Directory to scan, path to a TXT/CSV file containing comma-separated
        audio paths, or an explicit list of audio paths.
    batch_size : int, default 0
        Number of files per batch; 0 processes all available files.
    batch_index : int, default 0
        Zero-based batch index; selects [batch_index * batch_size : ...].
    duplicate_counts : list[int], default [2, 3, 4]
        Repetition counts to report. The search uses their maximum as n_max.
    is_recursive : bool, default True
        Search subdirectories when input_dir is a directory.
    win_duration : float, default 300
        Correlation template length in seconds.
    threshold : float, default 20.0
        Score threshold used to label a result as a repeat (strictly greater).
    downsample_sr : int, default 8000
        Sample rate passed to librosa.
    slide_range : float, default 5
        Seconds to search around each expected repetition boundary.
    slide_step : float, default 1
        Offset increment in seconds.
    use_reverse_search : bool, default False
        Search using the end of the audio as the reference.

    Returns
    -------
    pd.DataFrame
        One row per selected file, including its path, best repetition score,
        duration, per-count diagnostics, and an error field on failure.

    '''
    print(f'... retreiving files {round(time.time()-start_time,2)} s')
    if isinstance(input_dir,str):
        if input_dir.endswith('.txt') or input_dir.endswith('.csv'):
            print(f'... ... from file {input_dir}')
            # with open(input_dir, "r") as file:
            #     all_audio_files = file.read().splitlines()
            with open(input_dir, 'r') as file:
                all_audio_files_string = ','.join(file.readlines())
            all_audio_files = all_audio_files_string.split(',')
        else:
            print(f'... ... from directory')
            all_audio_files = list_audio_files(input_dir, recursive=is_recursive)
            all_audio_files.sort()
    elif isinstance(input_dir,list):
        print(f'... ... from list of files')
        all_audio_files = input_dir

    if batch_size==0:
        batch_size = len(all_audio_files)
    
    # Use zero-based, non-overlapping slices for distributed batch runs.
    start = batch_index * batch_size
    end = start + batch_size
    audio_files = all_audio_files[start:end]

    rows = []

    print(f'... processing files {round(time.time()-start_time,2)} s')
    for filepath in audio_files:
        result = {'filepath': filepath}
        try:
            total_dur, best_k, best_snr, best_dur, best_s, all_snrs, all_durations, all_samples = find_best_repeat_k_correlation(
                filepath, 
                n_max=max(duplicate_counts),
                win_duration=win_duration,
                threshold_sigma=threshold, 
                slide_range=slide_range, 
                slide_step=slide_step,
                downsample_sr=downsample_sr,
                return_all=True,
                use_reverse_search=use_reverse_search)
                       
            result['total_dur_minutes'] = total_dur
            if best_snr > threshold:
                result['is_repeat'] = 'TRUE'
            else:
                result['is_repeat'] = 'FALSE'
            result['best_k'] = best_k
            result['best_snr'] = best_snr
            result['best_dur_minutes'] = best_dur
            result[f'best_samples_at_{downsample_sr}'] = best_s
            
            for k in duplicate_counts:
                result[f'k_{k}'] = all_snrs.get(k, None)
                result[f'k_{k}_minutes'] = all_durations.get(f'{k} minutes',None)
                result[f'k_{k}_samples_at_{downsample_sr}'] = all_samples.get(f'{k} start sample')
        except Exception as e:
            result['error'] = str(e)
            traceback.print_exc()
        
        rows.append(result)

    return pd.DataFrame(rows)

#%% Run main program
if __name__ == '__main__':

    parser = argparse.ArgumentParser(description="Batch repeat similarity search.")
    parser.add_argument('--input_dir', required=True, help='Directory, text file, or list of audio files')
    parser.add_argument('--batch_size', type=int, required=True)
    parser.add_argument('--batch_index', type=int, required=True)
    parser.add_argument('--output_file', required=True)
    parser.add_argument('--win_duration', type=float, default=300)
    parser.add_argument('--threshold', type=float, default=20.0)
    parser.add_argument('--downsample_sr', type=float, default=800)
    parser.add_argument('--slide_range', type=float, default=0.0001)
    parser.add_argument('--slide_step', type=float, default=0.00005)
    parser.add_argument('--max_rep', type=int, required=True, help='Maximum repetition count to check (starting from 2)')
    parser.add_argument('--recursive', action='store_true')
    parser.add_argument("--search_from_end", action="store_true", help='Uses audio at end of file to find repeats')
    
    args = parser.parse_args()

    print(f'Beginning batch process.... {round(time.time()-start_time,2)} s')
    df = main_batch(
        input_dir=args.input_dir,
        batch_size=args.batch_size,
        batch_index=args.batch_index,
        duplicate_counts=list(range(2, args.max_rep + 1)),
        is_recursive=args.recursive,
        win_duration=args.win_duration,
        threshold=args.threshold,
        downsample_sr=args.downsample_sr,
        slide_range=args.slide_range,
        slide_step=args.slide_step,
        use_reverse_search=args.search_from_end
    )
    print(f'Saving batch results.... {round(time.time()-start_time,2)} s')
    if args.output_file.endswith('.xlsx'):
        df.to_excel(args.output_file, index=False, engine='openpyxl')
    else:
        df.to_csv(args.output_file, index=False)
    
    print(f'Complete!.... {round(time.time()-start_time,2)} s')