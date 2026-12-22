## Download from StoryCorps Archive

Download the audio and metadata for interviews from the official StoryCorps Archive.
Permission from the StoryCorps Archive is required.

Run storycorps_api_downloader.py from the command line or use download_from_storycorps_by_ids_in_file.sh bash script.

## Installation

### 1. Create a Python environment

```bash
mamba create -n web_scrape python=3.9.18
mamba activate web_scrape
```

### 2. Install packages

```bash
mamba install \
	"requests==2.32.3" \
	"unidecode==1.3.8"
```
