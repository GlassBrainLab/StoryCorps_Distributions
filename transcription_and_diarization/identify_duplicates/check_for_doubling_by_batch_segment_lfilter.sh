#!/bin/bash

# Check for audio repeating within a single audio file for a group of files

# EXAMPLE USAGE:
# bash check_for_doubling_by_batch_segment_lfilter.sh MemoryLoss 50 0 100 week 02-00:00:00

# UPDATES:
# 12/18/2026 (AO): created public release version

# Mounts
SCRIPTS_MOUNT=$HOME/scratch/glass-brain-lab-vacc/scripts
LOGS_MOUNT=$HOME/scratch/audio_repeats

# Variable input arguments
GROUP=$1
BATCH_SIZE=$2 # number of files to process in each job, 50
BATCH_INDEX_START=$3 # batch to start at using zero-indexing
BATCH_COUNT=$4 # number of batches to process - you may want to use this to avoid submitting too many jobs at once or redo a certain batch that errored

PARTITION=$5 # general (max time of 30 hrs) or week for longer jobs
MAXTIME=$6 # Acceptable formats are: mm, mm:ss, hh:mm:ss, dd-hh, dd-hh:mm, dd-hh:mm:ss
MEM=$7 # 16G works for most jobs of 50. Use >64G for jobs that run out of memory (OOM) (e.g., 132...)

FULL_INDIR="/your_path_here/audio/${GROUP}"
echo "Looking for files in $FULL_INDIR"

# Calculate total number of files
# include symlinks but exclude broken links
NUM_FILES=$(find "$FULL_INDIR" \( -type f -o \( -type l -exec test -e {} \; \) \) -print | wc -l)

echo "Found $NUM_FILES files to process..."

# Calculate number of batches
NUM_BATCHES_AVAILABLE=$((($NUM_FILES + $BATCH_SIZE - 1) / $BATCH_SIZE))
NUM_BATCHES_REQUESTED=$(($BATCH_INDEX_START + $BATCH_COUNT))
if [ "$NUM_BATCHES_AVAILABLE" -le "$NUM_BATCHES_REQUESTED" ]; then
  NUM_BATCHES=$NUM_BATCHES_AVAILABLE
else
  NUM_BATCHES=$NUM_BATCHES_REQUESTED
fi
echo "Processing from batch $BATCH_INDEX_START to $NUM_BATCHES"

# Submit jobs for each batch
GROUP_SAFE="${GROUP//\//_}" # Replace all slashes with underscores for filenaming
batch_job_ids=""
for (( BATCH_INDEX=BATCH_INDEX_START; BATCH_INDEX<$NUM_BATCHES; BATCH_INDEX++ ))

do
	FULL_OUTFILE="/your_path_here/by_batch/doubling_tests_lfilter_${GROUP_SAFE}_${BATCH_SIZE}-${BATCH_INDEX}.xlsx"
	FULL_INFILE="/your_path_here/audio/${GROUP}"
	echo "... Processing from $FULL_INFILE"
	echo "... Processing to $FULL_OUTFILE"
	PYTHON_COMMAND="python ${SCRIPTS_MOUNT}/check_for_doubling_segment_lfilter_by_batch.py --input_dir $FULL_INFILE --batch_size $BATCH_SIZE --batch_index $BATCH_INDEX --output_file $FULL_OUTFILE --win_duration 30 --threshold 20 --downsample_sr 800 --slide_range 0 --slide_step 0 --max_rep 15 --recursive"

	job_id=$(sbatch --parsable << EOT
#!/bin/bash

#SBATCH --partition=$PARTITION
#SBATCH --nodes=1
#SBATCH --mem=$MEM
#SBATCH --time=$MAXTIME
#SBATCH --job-name="${GROUP_SAFE}_${BATCH_SIZE}-${BATCH_INDEX}"
#SBATCH --output="${LOGS_MOUNT}/audio_repeat_lfilter_${GROUP_SAFE}_${BATCH_SIZE}-${BATCH_INDEX}_output.log"
#SBATCH --error="${LOGS_MOUNT}/audio_repeat_lfilter_${GROUP_SAFE}_${BATCH_SIZE}-${BATCH_INDEX}_error.log"


# Activate conda environment
source $HOME/miniconda3/etc/profile.d/conda.sh
conda activate audio_repeats

# Run the Python command
$PYTHON_COMMAND

# Deactivate conda environment
conda deactivate

EOT
)
# Append the job ID to the list
batch_job_ids="${batch_job_ids}:${job_id}"
done

