# Recorded signals

Excerpts of public recordings for `docs/RECORDINGS.md`, the tests and the simulations, and record 100 of the MIT-BIH Arrhythmia Database.
**They belong to their authors and keep their licences; the MIT licence of this repository does not cover them.**

<!-- rec-table: excerpts -->
| Record | Signal | Cut from | first sample | samples | Hz | bits | Licence |
|---|---|---|---:|---:|---:|---:|---|
| `eeg1` | EEG over the parietal midline, at rest | `A01T.npz`, Pz | 250 | 4 096 | 250 | 12 | CC BY-ND 4.0 |
| `eeg2` | EEG over the back of the head, at rest | `A07T.npz`, POz | 250 | 4 096 | 250 | 12 | CC BY-ND 4.0 |
| `eeg3` | EEG over the left motor cortex, first run of the task: mu rhythm | `A09T.npz`, C3 | 92 418 | 19 456 | 250 | 12 | CC BY-ND 4.0 |
| `eog1` | EOG, eye movements on request | `A01T.npz`, EOG-left | 53 955 | 4 096 | 250 | 12 | CC BY-ND 4.0 |
| `eog2` | EOG, eye movements on request | `A05T.npz`, EOG-central | 72 360 | 4 096 | 250 | 12 | CC BY-ND 4.0 |
| `eog3` | EOG, eye movements on request | `A07T.npz`, EOG-right | 66 876 | 4 096 | 250 | 12 | CC BY-ND 4.0 |
| `emg_fatigue` | surface EMG of a biceps that flexes and extends 30 times until it tires (complete recording) | `emg_fatigue.h5`, CH2 | 0 | 126 900 | 1000 | 12 | MIT |
| `emg1` | surface EMG, second contraction of 30 | `emg_fatigue.h5`, CH2 | 4 900 | 4 096 | 1000 | 12 | MIT |
| `emg2` | surface EMG, last contraction of 30, the muscle is tired | `emg_fatigue.h5`, CH2 | 117 450 | 4 096 | 1000 | 12 | MIT |
| `emg3` | surface EMG, one burst | `emg_bursts.h5`, CH3 | 15 900 | 4 096 | 1000 | 16 | MIT |
| `eeg_eyes` | EEG while the eyes are closed and open in turn (complete recording) | `eeg_sample_closed_open_eyes.h5`, CH1 | 0 | 242 031 | 1000 | 16 | MIT |
| `ecg1` | ECG, lead II, the first 14 heartbeats | `100.dat`, MLII | 0 | 4 096 | 360 | 11 | ODC-BY 1.0 |
| `sleep1` | EEG in the first deep sleep of the night | `n16.edf`, C4-A1 | 288 000 | 30 720 | 100 | 16 | ODC-BY 1.0 |
| `100` | ECG, leads MLII and V5, complete, with its annotations | `100.dat`, `100.hea`, `100.atr` | 0 | 650 000 | 360 | 11 | ODC-BY 1.0 |
<!-- /rec-table -->

Each record is a pair of files in the WFDB format of PhysioNet, which PhysioNet's own tools open as well: `name.hea` holds the sampling rate, the
factor from converter words to physical units, the first sample, a checksum, and as comments the source and the licence; `name.dat` holds the samples
as 16-bit integers. The samples are consecutive words of the converter, unchanged, with the middle of the converter's range at zero.
`excerpts.json` lists where each one was cut and, for `eeg_eyes`, when the eyes opened and closed.
`python/scripts/cut_recordings.py --check` compares them with the complete files.

`sources.json` names the complete files at a fixed version, with their SHA-256. `make recordings-fetch` brings them into `download/`, which git
ignores (about 1 GB). For the 3DC data set one SHA-256 covers the 88 EMG files of a participant, one after the other: training before test,
repetition by repetition, gesture by gesture. The files of the two PhysioNet databases have a second address, and their stored checksums are
compared with the list that PhysioNet publishes.

## Licences and credit

| Files | Licence | Credit |
|---|---|---|
| `eeg1`, `eeg2`, `eeg3`, `eog1`, `eog2`, `eog3` | [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/), parts of the original, unchanged | C. Brunner, R. Leeb, G. R. M&uuml;ller-Putz, A. Schl&ouml;gl, G. Pfurtscheller, Graz University of Technology: BCI Competition 2008, data set 2a; published as set 001-2014 of the [BNCI Horizon 2020 database](https://www.bnci-horizon-2020.eu/database/data-sets). Article: Tangermann et al., [doi:10.3389/fnins.2012.00055](https://doi.org/10.3389/fnins.2012.00055) |
| `100`, `ecg1` | [ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/) | MIT-BIH Arrhythmia Database, [doi:10.13026/C2F305](https://doi.org/10.13026/C2F305), G. B. Moody and R. G. Mark; PhysioNet, [doi:10.1161/01.CIR.101.23.e215](https://doi.org/10.1161/01.CIR.101.23.e215) |
| `sleep1` | [ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/) | CAP Sleep Database, [doi:10.13026/C2VC79](https://doi.org/10.13026/C2VC79), M. G. Terzano et al.; PhysioNet |
| `eeg_eyes`, `emg_fatigue`, `emg1`, `emg2`, `emg3` | MIT, [LICENSE.biosignalsnotebooks](LICENSE.biosignalsnotebooks) | [biosignalsnotebooks](https://github.com/biosignalsnotebooks/biosignalsnotebooks), sample recordings |

The 3DC data set states no licence. It is not part of this repository in any form; `results/rec_gestures*.csv` holds what was computed from it. Please cite
its article: C&ocirc;t&eacute;-Allard et al., [doi:10.1109/TNSRE.2019.2896269](https://doi.org/10.1109/TNSRE.2019.2896269).
