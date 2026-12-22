#!/bin/bash

# Calculate TAACO cohesion metrics for formatted transcript text files given as a list or listed in a text file
# The list or list of files is processed as a single batch based on the batch size and batch index given
# If 100 files are listed, and batch_size = 50, and batch_index = 0, then files 0-49 from the list are processed.

# EXAMPLE USAGE:
# for j in $(seq 0 500); do bash metrics_cohesion_taaco_by_filelist.sh "diarized_transcripts/whisperx-v20250711/all_transcripts" "metrics/whisperx-v20250711" "cohesion_metrics_50_$j" 50 0 16 general 30:00:00 "files_to_download/transcript_files_25_batch$j.txt"; done

# UPDATES:
# 12/18/2026 (AO): created public release version

# Mounts
SCRIPTS_MOUNT=$HOME/scratch/glass-brain-lab-vacc/scripts
TAACO_DIR="$SCRIPTS_MOUNT/taaco.2.1.3"
NETFILES_IN_MOUNT=[your_path_here]
NETFILES_OUT_MOUNT=[your_path_here]

# Variable input arguments
INDIR=$1 # "diarized_transcripts/whisperx-v20250711/all_transcripts"
OUTDIR=$2 # "metrics/whisperx-v20250711"
OUTFILE=$3 # "cohesion_metrics_50_$j"
BATCH_SIZE=$4 # number of files to process in each job, 50
BATCH_INDEX=$5 # batch to start at using zero-indexing
MEMCPUS=$6 # 16
PARTITION=$7 # general (max time of 30 hrs) or week for longer jobs
MAXTIME=$8 # Acceptable formats are: mm, mm:ss, hh:mm:ss, dd-hh, dd-hh:mm, dd-hh:mm:ss

# Define list of files to process; can be given as text file that lists files to process (path for files to process relative to the INDIR)
FILE_LIST=$9

FULL_INDIR=$NETFILES_IN_MOUNT/$INDIR
FULL_OUTDIR="$NETFILES_OUT_MOUNT/$OUTDIR/by_filelist"

# Command passed and run within the container
PYTHON_COMMAND="python ${SCRIPTS_MOUNT}/generate_metrics_cohesion_taaco_by_batch.py $FULL_INDIR $FULL_OUTDIR $OUTFILE combined $TAACO_DIR $BATCH_SIZE $BATCH_INDEX --input_file $FILE_LIST"

echo " "
echo "#################################"
echo "Command that will be run within the container:"
echo $PYTHON_COMMAND
echo "#################################"
echo " "

# run the sbatch submission
sbatch << EOT
#!/bin/bash

#SBATCH --output="${HOME}/scratch/taaco_job_logs/taaco_${OUTFILE}_output.log"
#SBATCH --error="${HOME}/scratch/taaco_job_logs/taaco_${OUTFILE}_error.log"
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu="${MEMCPUS}GB"
#SBATCH --partition=$PARTITION
#SBATCH --time=$MAXTIME 

# Activate conda environment
source $HOME/miniconda3/etc/profile.d/conda.sh
conda activate taaco

# Run the Python command
$PYTHON_COMMAND

# Deactivate conda environment
conda deactivate

wait
EOT