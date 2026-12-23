#!/bin/bash

# Use Whisper to detect langage of audio files
# Input is given as a text file that lists audio files (comma-separated)

# EXAMPLE USAGE:
# "for j in $(seq 0 411); do bash language_detection_by_batch_using_file_list.sh  "/gpfs2/scratch/aolszko/files_to_download/files_for_lang_detect_50_$j.txt" "50_$j" 1 4 5 hgnodes 01:00:00; done"

#UPDATES:
# - 12/22/2026 (AO): created public release version

# Define paths
SCRIPTS_MOUNT=/path/to/your/scripts  # update to the directory containing language_detection_methods_by_batch.py
OUTDIR=/your_path_here/whisper_language_detection/by_batch

# Args
INDIR=$1 # input file
OUTFILE=$2 # base name of output file: "language_detection_results_{OUTFILE}.csv"
NTASKS=$3
NCPUS=$4
MEMCPUS=$5
PARTITION=$6 # nvgpu or hgnodes
MAXTIME=$7 # the maximum time limit for the script, use 48:00:00 for large jobs

# Define the command to run for each file
PYTHON_COMMAND="python ${SCRIPTS_MOUNT}/language_detection_methods_by_batch.py $INDIR $OUTDIR $OUTFILE 1000000000 0"


echo " "
echo "#################################"
echo "Command that will be run within the conda environment:"
echo $PYTHON_COMMAND
echo "#################################"
echo " "

# run the sbatch submission
sbatch << EOT
#!/bin/bash

#SBATCH --job-name=$INDIR
#SBATCH --output="${HOME}/scratch/whisper_job_logs/lang_detect_${OUTFILE}_output.log"
#SBATCH --error="${HOME}/scratch/whisper_job_logs/lang_detect_${OUTFILE}_error.log"
#SBATCH --ntasks=$NTASKS # 4
#SBATCH --cpus-per-task=$NCPUS # 4
#SBATCH --mem="${MEMCPUS}GB" # 16
#SBATCH --time=$MAXTIME # 48:00:00
#SBATCH --partition=$PARTITION
#SBATCH --gres=gpu:1

# Load CUDA module (inside the SLURM job!)
# module load cuda/11.8

# Activate conda environment
source $HOME/miniconda3/etc/profile.d/conda.sh
conda activate whisper

# Run the Python command
$PYTHON_COMMAND

# Deactivate conda environment
conda deactivate

wait
EOT
