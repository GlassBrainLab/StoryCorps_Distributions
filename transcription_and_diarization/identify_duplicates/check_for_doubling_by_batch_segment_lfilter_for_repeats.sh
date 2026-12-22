#!/bin/bash

# Check for audio repeating within a single audio file
# This is a more precise check to identify the exact sample at which to trim repeat audio, so additional user inputs are available for specification.

# EXAMPLE USAGE:
# bash check_for_doubling_by_batch_segment_lfilter_for_repeats.sh files_to_process.txt week 02-00:00:00 16 100 882 --search_from_end 5 0.25

# UPDATES:
# 12/18/2026 (AO): created public release version

# Mounts
SCRIPTS_MOUNT=$HOME/scratch/glass-brain-lab-vacc/scripts
LOGS_MOUNT=$HOME/scratch/audio_repeats

# Variable input arguments
FULL_INFILE=$1

PARTITION=$2 # general (max time of 30 hrs) or week for longer jobs
MAXTIME=$3 # Acceptable formats are: mm, mm:ss, hh:mm:ss, dd-hh, dd-hh:mm, dd-hh:mm:ss
MEM=$4 # 16G works for most jobs of 50. Use >64G for jobs that run out of memory (OOM) (e.g., 132...)

WIN_DURATION=$5 # seconds to include in segment comparison e.g., 300
DOWNSAMPLE=$6 # frequency in Hz to downsample audio to (usually loaded at 44100 Hz), e.g., 2940 Hz
REVERSE=${7} # whether to use reverse search (from end of audio) to find repeats, e.g., "--search_from_end" or ""
SLIDE_RANGE=${8} # duration in seconds to search before and after probable segment split, e.g., 5
SLIDE_STEP=${9} # duration in seconds to step through the slide range, e.g., 0.034 



FULL_OUTFILE="${FULL_INFILE%.txt}_lfilter_${DOWNSAMPLE}Hz_${WIN_DURATION}s-window_${SLIDE_RANGE}s-range_${SLIDE_STEP}s-step_${REVERSE}.xlsx"
echo "... Processing from $FULL_INFILE"
echo "... Processing to $FULL_OUTFILE"
PYTHON_COMMAND="python ${SCRIPTS_MOUNT}/check_for_doubling_segment_lfilter_by_batch.py --input_dir $FULL_INFILE --batch_size 0 --batch_index 0 --output_file $FULL_OUTFILE --win_duration $WIN_DURATION --threshold 0 --downsample_sr $DOWNSAMPLE --slide_range $SLIDE_RANGE --slide_step "${SLIDE_STEP}" --max_rep 20 $REVERSE"

OUTFILE_SAFE="${FULL_OUTFILE//\//_}" # Replace all slashes with underscores for filenaming

job_id=$(sbatch --parsable << EOT
#!/bin/bash

#SBATCH --partition=$PARTITION
#SBATCH --nodes=1
#SBATCH --mem=$MEM
#SBATCH --time=$MAXTIME
#SBATCH --job-name="${FULL_INFILE}"
#SBATCH --output="${LOGS_MOUNT}/audio_repeat_lfilter_${OUTFILE_SAFE%.txt}_output.log"
#SBATCH --error="${LOGS_MOUNT}/audio_repeat_lfilter_${OUTFILE_SAFE%.txt}_error.log"


# Activate conda environment
source $HOME/miniconda3/etc/profile.d/conda.sh
conda activate audio_repeats

# Run the Python command
$PYTHON_COMMAND

# Deactivate conda environment
conda deactivate

EOT
)


