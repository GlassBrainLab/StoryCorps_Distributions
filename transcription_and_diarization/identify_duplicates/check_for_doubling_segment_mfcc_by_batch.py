# -*- coding: utf-8 -*-
"""
Identify audio files likely to contain repeating segments based on MFCC

MFCC (mel frequency cepstral coefficients) and Euclidean distance between reference and test segment
- a lower distance indicates more similar audio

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
    
MFCC Similarity Score Calculation:
    I. specify parameters: downsample, segment duration, maximum segments, window slide, window step size, MFCC distance threshold
    For each comparison between reference and test signal:
    II. calculate 13 MFCC for each segment
    III. calculate the Euclidean distance between reference segment and test segment

UPDATES:
- 12/18/2026 (AO): created public release version

"""

#%% Import

import os
import traceback
import pandas as pd
from glob import glob
import time
import librosa
import numpy as np
import argparse

#%% Track elapsed time for progress messages
start_time = time.time()

#%% Functions

def find_best_repeat_k(audio_path, n_max=15, win_duration=300,
                       threshold=20.0, slide_range=5, slide_step=1,
                       downsample_sr=None, metric='mfcc', return_all=False):
    """
    Finds the best repetition count k by DTW or MFCC distance comparing the first `win_duration` seconds
    to segments starting at duration/k, using an iterative primes as multiples strategy.
    
    Parameters
    ----------
    audio_path : str 
        Path to audio file
    n_max : int, optional
        Maximum number of repeats to look for (maximum value for which to calculate prime number up to). Default is 15.
    win_duration : int or float
        Duration (in seconds) of audio to include in each sliding window. Default is 300.
    threshold : float
        Distance threshold over which distance values need to be to be considered a repeat. Default is 20.0
    slide_range : int or float
        Duration (in seconds) of audio to consider before and after each repeat boundary
    slide_step : int or float
        Duration (in seconds) of audio to slide each window
    downsample_sr : int or float
        Sampling rate to downsample to. Default is None
    metric : str
        Distance calculated from "dtw" (dynamic time warping) or "mfcc" (mel frequency cepstral coefficients)
    return_all : bool
        Return dicts of all distance comparisons (not just the best distance) if True. Default is False.

    
    Returns
    -------
    total_dur_min : float, optional
        Total duration of the audio file, in minutes
    best_k : int
        Number of segments to split audio into to minimum distance score
    best_score : float
       Minimum distance score for all tested number of segments
    best_dur : float
        Duration of the segment in minutes when split into k segments
    best_s : int, optional
        Index of the sample where minimum distance is achieved
    all_results : dict, optional
        Minimum distances for every test of splitting into k segments
    all_durations : dict, optional
        Durations corresponding to every test of splitting into k segments
    all_samples : dict, optional
        Index of samples of minimum distances for every test of splitting into k segments
        
    """
    
    print(f'... loading file ...{round(time.time()-start_time,2)} s')
    y, sr = librosa.load(audio_path, sr=downsample_sr)
    total_dur = len(y) / sr
    total_dur_min = total_dur/60
    print(f"... loaded at {sr} Hz, duration {total_dur_min:.2f} min")
    print(f'... ... {round(time.time()-start_time,2)} s')
    
    win_samp = int(win_duration * sr)
    if len(y) < win_samp:
        raise ValueError("Audio shorter than the analysis window")

    mfcc_ref = compute_mfcc_matrix(y[:win_samp], sr)

    candidates = [2] + [p for p in primes_upto(n_max) if p != 2]
    tested = set()
    best_k, best_dist, best_dur = None, float('inf'), float('inf')
    all_results = {}
    all_durations = {}
    
    def evaluate(k, metric='mfcc'):
        start = total_dur / k
        min_d = float('inf')
        dur = float('inf')
        for shift in np.arange(-slide_range, slide_range+slide_step, slide_step):
            s = int((start + shift) * sr)
            if s < 0 or s + win_samp > len(y):
                continue
            mfcc_seg = compute_mfcc_matrix(y[s:s+win_samp], sr)
            if metric == 'mfcc':
                d = mfcc_distance(mfcc_ref, mfcc_seg)
            elif metric == 'dtw':
                d = dtw_distance(mfcc_ref, mfcc_seg)
            if d < min_d:
                min_d = d
        dur = total_dur / k
        return min_d, dur

    queue = list(candidates)
    while queue:
        k = queue.pop(0)
        if k in tested:
            continue
        tested.add(k)

        dist,segment_dur = evaluate(k)
        segment_dur_min = segment_dur / 60
        all_results[k] = dist
        all_durations[f'{k} minutes'] = segment_dur_min
        print(f"... Checked k={k:<2} ({segment_dur_min} mins) → {metric} distance = {dist:.2f}")
        
        if (dist < best_dist) and (return_all or (dist<=threshold)):
        # if dist <= threshold and dist < best_dist:
            best_dist, best_k, best_dur = dist, k, segment_dur_min
            for m in range(2, (n_max // k) + 1):
                km = k * m
                if km <= n_max and km not in tested:
                    queue.append(km)

    if return_all:
        return total_dur_min, best_k, best_dist, best_dur, all_results, all_durations
    else:
        return best_k, best_dist, best_dur

def compute_mfcc_matrix(y, sr, mfcc_kwargs=None):
    mfcc_kwargs = mfcc_kwargs or {"n_mfcc": 13}
    return librosa.feature.mfcc(y=y, sr=sr, **mfcc_kwargs)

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
   
def mfcc_distance(m1, m2):
    """
    Compute a normalized Frobenius norm between two MFCC matrices,
    i.e. sqrt(sum((m1-m2)**2)) / sqrt(sum(m1**2)).
    """
    diff = m1 - m2
    return np.linalg.norm(diff, ord='fro') / np.linalg.norm(m1, ord='fro')

def dtw_distance(mfcc1, mfcc2):
    D, wp = librosa.sequence.dtw(X=mfcc1, Y=mfcc2, metric='euclidean')
    return D[-1, -1] / len(wp)
                                                     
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

def main_batch(
    input_dir,
    batch_size,
    batch_index,
    duplicate_counts,
    is_recursive=True,
    win_duration=300,
    threshold=20.0,
    downsample_sr=8000,
    slide_range=5,
    slide_step=1,
    metric='mfcc',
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
        Signal template length in seconds.
    threshold : float, default 20.0
        Score threshold used to label a result as a repeat (strictly greater).
    downsample_sr : int, default 8000
        Sample rate passed to librosa.
    slide_range : float, default 5
        Seconds to search around each expected repetition boundary.
    slide_step : float, default 1
        Offset increment in seconds.
    metric : str
        Distance calculated from "dtw" (dynamic time warping) or "mfcc" (mel frequency cepstral coefficients)
    
    Returns
    -------
    pd.DataFrame
        One row per selected file, including its path, best repetition score,
        duration, per-count diagnostics, and an error field on failure.

    '''
    print(f'... retreiving files {round(time.time()-start_time,2)} s')
    all_audio_files = list_audio_files(input_dir, recursive=is_recursive)
    all_audio_files.sort()

    start = batch_index * batch_size
    end = start + batch_size
    audio_files = all_audio_files[start:end]

    rows = []

    print(f'... processing files {round(time.time()-start_time,2)} s')
    for filepath in audio_files:
        result = {'filepath': filepath}
        try:
            total_dur, best_k, best_dist, best_dur, all_dists, all_durations = find_best_repeat_k(
                filepath,
                n_max=max(duplicate_counts),
                win_duration=win_duration,
                threshold=threshold,
                slide_range=slide_range,
                slide_step=slide_step,
                downsample_sr=downsample_sr,
                metric=metric,
                return_all=True
            )
            
            result['total_dur_minutes'] = total_dur
            if best_dist < threshold:
                result['is_repeat'] = 'TRUE'
            else:
                result['is_repeat'] = 'FALSE'
            result['best_k'] = best_k
            result['best_dist'] = best_dist
            result['best_dur_minutes'] = best_dur
            
            for k in duplicate_counts:
                result[f'k_{k}'] = all_dists.get(k, None)
                result[f'k_{k}_minutes'] = all_durations.get(f'{k} minutes',None)
                
        except Exception as e:
            result['error'] = str(e)
            traceback.print_exc()
        print(result)
        
        rows.append(result)

    return pd.DataFrame(rows)

#%% Run main program
if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description="Batch repeat similarity search.")
    parser.add_argument('--input_dir', required=True, help='Directory containing audio files')
    parser.add_argument('--batch_size', type=int, required=True)
    parser.add_argument('--batch_index', type=int, required=True)
    parser.add_argument('--output_file', required=True)
    parser.add_argument('--win_duration', type=int, default=300)
    parser.add_argument('--threshold', type=float, default=20.0)
    parser.add_argument('--downsample_sr', type=int, default=8000)
    parser.add_argument('--slide_range', type=int, default=5)
    parser.add_argument('--slide_step', type=int, default=1)
    parser.add_argument('--metric', default='mfcc')
    parser.add_argument('--max_rep', type=int, required=True, help='Maximum repetition count to check (starting from 2)')
    parser.add_argument('--recursive', action='store_true')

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
        metric=args.metric,
    )
    print(f'Saving batch results.... {round(time.time()-start_time,2)} s')
    if args.output_file.endswith('.xlsx'):
        df.to_excel(args.output_file, index=False, engine='openpyxl')
    else:
        df.to_csv(args.output_file, index=False)
    
    print(f'Complete!.... {round(time.time()-start_time,2)} s')