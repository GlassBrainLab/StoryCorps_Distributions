#!/bin/bash

# Download from the StoryCorps Archive using the API to retrieve specific interview IDs given as a list in a file

# EXAMPLE USAGE:
# bash download_from_storycorps_by_ids_in_file.sh ANY username password "--download_interview_metadata --download_participant_metadata --download_audio --save_metadata_by_interview" files_to_process/ids_to_download.txt week 02-00:00:00 16

# UPDATES:
# - 12/18/2026 (AO): created public release version

# Define paths
SCRIPTS_DIR=$HOME/scratch/glass-brain-lab-vacc/scripts
NETFILES_DIR=your_path_here # "audio/{initiative}" will be appended to the end of this

# Args
INITIATIVE=$1 # ANY
SC_USERNAME=$2 # StoryCorps Archive username
SC_PASSWORD=$3 # StoryCorps Archive password
DATATYPE=$4 # --download_interview_metadata --download_participant_metadata --download_audio --save_metadata_by_interview
INPUT_FILE=$5 # filename of file with ids to process
PARTITION=$6 # general (max time of 30 hrs) or week for longer jobs
MAXTIME=$7 # Acceptable formats are: mm, mm:ss, hh:mm:ss, dd-hh, dd-hh:mm, dd-hh:mm:ss
MEMCPUS=$8 # 16

FULL_FILE="${HOME}/scratch/${INPUT_FILE}" # name of input file with path relative to scratch
echo $FULL_FILE

# Command to run the Python script
PYTHON_COMMAND="python $SCRIPTS_DIR/storycorps_api_downloader.py $INITIATIVE $SC_USERNAME $SC_PASSWORD $DATATYPE --output_path $NETFILES_DIR --interview_ids_file $FULL_FILE --save_metadata_by_interview"

echo " "
echo "#################################"
echo "Command that will be run within the conda environment:"
echo $PYTHON_COMMAND
echo "#################################"
echo " "

# run the sbatch submission
sbatch << EOT
#!/bin/bash

#SBATCH --job-name=$INITIATIVE
#SBATCH --output="${HOME}/scratch/whisper_job_logs/download_${INPUT_FILE}_output.log"
#SBATCH --error="${HOME}/scratch/whisper_job_logs/download_${INPUT_FILE}_error.log"
#SBATCH --ntasks=1 # 
#SBATCH --mem="${MEMCPUS}GB" # 16
#SBATCH --time=$MAXTIME
#SBATCH --partition=$PARTITION


# Activate conda environment
source $HOME/miniconda3/etc/profile.d/conda.sh
conda activate web_scrape

# Run the Python command
$PYTHON_COMMAND

# Deactivate conda environment
conda deactivate

wait
EOT
