## Identify audio files with repeating segments

These scripts identify audio files that have repeating or duplicate segments of audio.

## 1. check_for_doubling_by_batch_segment_lfilter.sh and check_for_doubling_segment_lfilter_by_batch.py
Broad search to identify audio files that are likely to have repeating/duplicate segments of audio using an approach that calculates the signal-to-noise ratio of cross-correlation between template audio and complete audio signal. 

## 2. check_for_doubling_by_batch_segment_mmfc.sh and check_for_doubling_segment_mfcc_by_batch.py
Broad search to identify audio files that are likely to have repeating/duplicate segments of audio using an approach that calculates the Euclidean distance of Mel frequency cepstral coefficients between template audio and complete audio signal. 

## 3. check_for_doubling_by_batch_segment_lfilter_for_repeats.sh (and check_for_doubling_segment_lfilter_by_batch.py)
Fine-grained search to identify the number of repeats in each file (and where to trim each file to remove repeating segments).

## Installation

### 1. Create a Python environment

**NOTE:** we have updated this process to reflect the security patching for [the eMudhra security
incident in October 2026](https://discuss.python.org/t/information-for-python-users-regarding-emudhra-emsign-ca-certificate-security-incident/109576). The version of Python below is a patched version closest to the original
we used. We highly recommend you review documentation for your particular systems and consult
with your security experts to ensure compliance within your own institution.

```bash
mamba create -n audio_repeats python=3.11.18
mamba activate audio_repeats
```

### 2. Install packages

```bash
mamba install \
	"scipy==1.12.0" \
	"pandas==2.2.2" \
	"librosa==0.10.2.post1"
```