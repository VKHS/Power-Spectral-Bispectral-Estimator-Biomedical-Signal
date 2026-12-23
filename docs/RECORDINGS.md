# The estimator on recorded signals

Everything else in this repository uses synthetic signals. This guide runs the estimator on public recordings of the brain,
the eyes, muscles and the heart, and asks of each a question whose answer is known: are the eyes open or closed, which
movement does a person imagine, does the muscle tire, how fast does the heart beat. Two arithmetics answer it: the Welch
estimate in double precision, and the bit-accurate model of the hardware with words of 8 to 16 bits. The Verilog itself runs on ten
of the recorded signals.

<!-- rec-table: summary -->
| Experiment | Recordings | Double precision | 12-bit hardware model | 10-bit hardware model | Sheet |
|---|---|---:|---:|---:|---|
| Accuracy of the spectrum, 5 907 records | EEG, EOG, EMG, ECG, sleep | 19.2 to 22.5 dB (six-tap merge in double precision) | 18.1 to 22.0 dB | 7.8 to 18.6 dB | `fig55` |
| Eyes closed or open, from 4.1 s of alpha rhythm | biosignalsnotebooks | AUC 0.992 | AUC 0.993 | AUC 0.993 | `fig56` |
| Which of four movements a person imagines | BCI Competition IV 2a, nine people | 59.8 % (chance 25 %) | 58.4 % | 55.9 % | `fig57` |
| Mu rhythm locked to its double (squared bicoherence of the strongest electrode) | BCI Competition IV 2a, nine people | 0.016 to 0.513, chance below 0.01 | 0.016 to 0.514 |  | `fig58` |
| Slow waves and spindles through a night | CAP Sleep Database | reference | correlation 0.9990 and 0.9899 |  | `fig59` |
| Median frequency of a muscle that tires | biosignalsnotebooks | −8.9 Hz per minute | −9.3 Hz per minute | −10.5 Hz per minute, 7.5 Hz too high | `fig60` |
| Which of eleven gestures a hand makes | 3DC data set, 21 people | 92.5 % (chance 9 %) | 92.2 % | 90.0 % | `fig61` |
| Heart rate from the spectrum, error against the annotated beats | MIT-BIH Arrhythmia Database | 1.1 beats per minute | 1.0 beats per minute | fails in 50 of 79 records | `fig62` |
<!-- /rec-table -->

In short: **with 12-bit words the hardware gives the answers of double precision, with 10-bit words it does not always.** The
bispectrum engine needed one change for real signals, a gain in front of its first multiplier ([section 11](#11-what-the-recordings-changed-in-the-hardware)).

## Contents

1. [The recordings](#1-the-recordings)
2. [How a recording enters the estimator](#2-how-a-recording-enters-the-estimator)
3. [Accuracy on 5907 records](#3-accuracy-on-5907-records)
4. [Eyes closed, eyes open](#4-eyes-closed-eyes-open)
5. [Imagined movements](#5-imagined-movements)
6. [The mu rhythm and its double: what only the bispectrum sees](#6-the-mu-rhythm-and-its-double-what-only-the-bispectrum-sees)
7. [A night of sleep](#7-a-night-of-sleep)
8. [A muscle that tires](#8-a-muscle-that-tires)
9. [Eleven gestures of the hand](#9-eleven-gestures-of-the-hand)
10. [The heartbeat](#10-the-heartbeat)
11. [What the recordings changed in the hardware](#11-what-the-recordings-changed-in-the-hardware)
12. [The Verilog on recorded signals](#12-the-verilog-on-recorded-signals)
13. [Observations on the data sets](#13-observations-on-the-data-sets)
14. [Reproduce](#14-reproduce)
15. [References](#15-references)

## 1. The recordings

<!-- rec-table: sources -->
| Source | Recording | Used for | Licence |
|---|---|---|---|
| BCI Competition IV, data set 2a (BNCI Horizon 2020, set 001-2014), [doi:10.3389/fnins.2012.00055](https://doi.org/10.3389/fnins.2012.00055) | EEG (22 electrodes) and EOG (3) of nine people while they imagine movements, 250 Hz, 12 bits | accuracy, imagined movements, mu rhythm | CC BY-ND 4.0 |
| CAP Sleep Database, record n16, [doi:10.13026/C2VC79](https://doi.org/10.13026/C2VC79) | sleep EEG, 5 derivations, one healthy person, 8.6 hours, 100 Hz, 16 bits | accuracy, night of sleep | ODC-BY 1.0 |
| MIT-BIH Arrhythmia Database, record 100, [doi:10.13026/C2F305](https://doi.org/10.13026/C2F305) | ECG, 2 leads, 30 minutes, 360 Hz, 11 bits, with every heartbeat annotated | accuracy, heart rate | ODC-BY 1.0 |
| biosignalsnotebooks, sample recordings, [repository](https://github.com/biosignalsnotebooks/biosignalsnotebooks) | EEG with the eyes closed and open; EMG of a biceps that tires, and of bursts; 1 kHz, 12 and 16 bits | alpha rhythm, muscle fatigue | MIT |
| 3DC data set (3DC armband), [doi:10.1109/TNSRE.2019.2896269](https://doi.org/10.1109/TNSRE.2019.2896269) | EMG of eleven hand gestures, 10 channels around the forearm, 22 people, 1 kHz | accuracy, gestures | none stated |
<!-- /rec-table -->

The first source is the database that the paper names for its test signals (its Ref. [36], BNCI Horizon 2020): set 001-2014 holds
the files `A01T` to `A09E`, and `A01T` is one of the data codes in the paper's Table 7. The paper does not say which channels and
samples it used, so nothing here is one of its nine signals; the values of its tables stand next to the measured ones for orientation,
marked as the paper's.

Short excerpts, unchanged, are part of the repository where the licence allows it (`data/recordings`, with the licences). They are
WFDB records, the format of PhysioNet. The complete files, about 1 GB, are fetched on request and checked by their SHA-256.

![Ten recorded signals and their spectra](figures/fig54_recordings.png)

## 2. How a recording enters the estimator

Four of the six converters delivered 11-bit or 12-bit words: the EEG and EOG of data set 2a are whole numbers between
&minus;2048 and 2047 times 0.0488 &micro;V and 0.488 &micro;V, the ECG has 11 bits, the EMG of the tiring biceps 12. A 12-bit
estimator therefore takes the words of the converter as they are; more bits would be empty.

Before a record enters the estimator, its mean is subtracted and it is shifted so that its largest sample uses the top bit
(`btpsd.recordings.to_full_scale`). In hardware that is a subtraction and a shift; the shift is undone in the exponent of the result.
It matters where a signal uses little of the converter's range: without it the ECG loses 6 dB of accuracy (`fig55`, right), the EEG
only 0.3 dB. Two slow signals are decimated first, by adding four samples: the 1 kHz EEG and the 360 Hz ECG.

Nothing is fitted: bands, windows and rules are constants in `python/btpsd/recstudy.py`, the same for every person and for both
arithmetics.

## 3. Accuracy on 5907 records

Each record has 4096 samples (8 chunks, 7 segments of 1024 samples). The number is the signal-to-quantisation-noise ratio against the
Welch estimate in double precision, `10 log10(sum P^2 / sum (P - P_hw)^2)`, median over the records, in dB.

<!-- rec-table: sqnr -->
| Signal | records | 8 bits | 10 bits | 12 bits | 14 bits | 16 bits | merge alone, double | 12 bits, 5th to 95th percentile | *paper, Table 8, WL = 10* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EEG | 2 376 | −5.5 | 14.5 | 19.8 | 20.2 | 20.2 | 20.2 | 15.4 to 23.8 | 20.4 |
| EOG | 210 | 4.3 | 18.6 | 22.0 | 22.5 | 22.5 | 22.5 | 13.5 to 32.6 | 12.4 |
| EMG | 2 250 | −15.0 | 7.8 | 18.1 | 19.1 | 19.2 | 19.2 | 13.7 to 21.6 | 16.6 |
| ECG | 316 | −14.0 | 8.7 | 19.3 | 20.4 | 20.5 | 20.5 | 15.3 to 24.6 |  |
| sleep EEG | 755 | −6.7 | 13.7 | 19.7 | 20.3 | 20.3 | 20.2 | 14.6 to 24.8 |  |
<!-- /rec-table -->

![Accuracy on recorded signals](figures/fig55_accuracy.png)

* From 12 bits on, the word length no longer matters. What remains is the error of the six-tap merge that builds the odd bins; the
  same merge in double precision gives the same 19 to 22 dB. More accuracy needs more taps, not more bits
  (`docs/PAPER_NOTES.md`, finding 2).
* With 10 bits the EMG and the ECG lose more than 10 dB. Both have rare, high peaks (the R wave of the heartbeat stands 7.7 standard
  deviations above the mean), so most of the signal lives in the lower bits.
* The paper's Table 8 reports 20.4 dB for EEG, 16.6 dB for EMG and 12.4 dB for EOG at WL = 10. The EEG and EMG values lie where the
  model arrives with 12 bits; for EOG the model is better, by 6 dB at 10 bits. The paper does not state its definition of the SQNR,
  its excerpts or its input scaling, so this is a comparison of ranges.

## 4. Eyes closed, eyes open

When the eyes close, a rhythm of 8 to 13 Hz rises over the back of the head. The recording lasts four minutes; the subject marked with
a switch when the eyes closed and opened. The estimator sees records of 1024 samples (4.1 s), one every 256 samples.

![Eyes closed and open](figures/fig56_eyes.png)

<!-- rec-table: eyes -->
| Arithmetic | alpha, closed minus open | AUC of single records | largest difference to double |
|---|---:|---:|---:|
| double precision | 6.8 dB | 0.992 | 0.0 dB |
| hardware model, 10 bits | 6.7 dB | 0.993 | 1.8 dB |
| hardware model, 12 bits | 6.7 dB | 0.993 | 1.6 dB |
| hardware model, 16 bits | 6.8 dB | 0.993 | 1.7 dB |
<!-- /rec-table -->

The area under the ROC curve (AUC) is the probability that a record with closed eyes has more alpha power than one with open eyes. The
largest difference to double precision stays at 1.7 dB even with 16 bits: it comes from the merge, since one segment is not averaged.

## 5. Imagined movements

This is the task that data set 2a was recorded for. A person imagines moving the left hand, the right hand, both feet or the tongue. Over the
part of the cortex that controls the hand, the rhythm of 8 to 12 Hz then falls, on the side opposite to the hand. One segment of 1024
samples from the cue on gives the spectrum of each of the 22 electrodes (common average reference).

![Imagined movements](figures/fig57_imagery.png)

The maps show the fall where it belongs: right of the midline for the left hand, left of it for the right hand. For the recognition, five band powers
of every electrode (8 to 12, 12 to 16, 16 to 20, 20 to 24, 24 to 30 Hz) go through a linear discriminant analysis with a shrunk
covariance [10]; it learns from five runs and is tested on the sixth, in turn. Trials that the authors marked as disturbed are left out.

<!-- rec-table: imagery -->
| Session | trials | double | 8 bits | 10 bits | 12 bits | 16 bits | kappa, 12 bits | same decision, 12 bits and double |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A01T | 273 | 72.2 % | 56.0 % | 70.0 % | 71.4 % | 71.4 % | 0.62 | 83 % |
| A02T | 270 | 53.3 % | 36.7 % | 45.9 % | 49.6 % | 52.6 % | 0.33 | 77 % |
| A03T | 270 | 74.4 % | 57.4 % | 72.6 % | 74.1 % | 76.3 % | 0.65 | 85 % |
| A04T | 262 | 54.2 % | 34.7 % | 46.9 % | 47.7 % | 49.2 % | 0.30 | 77 % |
| A05T | 262 | 36.6 % | 31.7 % | 34.0 % | 40.1 % | 37.8 % | 0.20 | 70 % |
| A06T | 219 | 41.1 % | 32.4 % | 39.3 % | 40.2 % | 41.1 % | 0.20 | 74 % |
| A07T | 271 | 69.4 % | 46.1 % | 61.3 % | 69.0 % | 70.5 % | 0.59 | 83 % |
| A08T | 264 | 78.0 % | 66.7 % | 73.1 % | 78.8 % | 75.8 % | 0.72 | 86 % |
| A09T | 237 | 58.7 % | 54.0 % | 59.9 % | 54.4 % | 57.0 % | 0.39 | 73 % |
| **mean** | 2 328 | **59.8 %** | **46.2 %** | **55.9 %** | **58.4 %** | **59.1 %** | **0.44** | **79 %** |
<!-- /rec-table -->

Band powers alone are not the best method for this data set; spatial filters trained on each person reach more [11]. The question here is what the
word length costs, and at 12 bits the mean falls by 1.4 points, less than the spread between two runs.

## 6. The mu rhythm and its double: what only the bispectrum sees

The rhythm over the motor cortex, called mu, is not a sine: its troughs are sharp and its crests round. A wave of that shape at 11 Hz has a second
harmonic at 22 Hz with a fixed phase, and the power spectrum cannot tell this harmonic from an independent rhythm at 22 Hz. The bispectrum
can: `F(11 Hz) F(11 Hz) F*(22 Hz)` adds up only if the phase is locked. The squared bicoherence normalises the sum to a value between 0 and 1
(Kim and Powers [7]; the shape of brain rhythms and its harmonics are discussed in [8, 9]).

![The mu rhythm and its double](figures/fig58_mu_coupling.png)

All six runs of a session enter, about 2200 frames of 512 samples with half overlap; frames in which a channel reaches the end of the
converter's range are left out. The table gives the electrode with the largest value at `(f, f)`, `f` from 8.3 to 13.2 Hz.

<!-- rec-table: coupling -->
| Session | frames | electrode | Hz | double | 12-bit engine | gain | largest surrogate of the person | electrodes above it |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A01T | 2 239 | CP3 | 11.7 | 0.108 | 0.108 | 4 | 0.0073 | 22 of 22 |
| A02T | 2 166 | C4 | 13.2 | 0.016 | 0.016 | 4 | 0.0061 | 7 of 22 |
| A03T | 2 185 | POz | 11.2 | 0.190 | 0.180 | 4 | 0.0095 | 21 of 22 |
| A04T | 2 155 | C4 | 11.7 | 0.081 | 0.081 | 4 | 0.0082 | 8 of 22 |
| A05T | 2 224 | C3 | 11.2 | 0.094 | 0.094 | 3 | 0.0064 | 19 of 22 |
| A06T | 2 218 | C4 | 12.2 | 0.340 | 0.339 | 4 | 0.0061 | 22 of 22 |
| A07T | 2 069 | CP2 | 10.7 | 0.023 | 0.023 | 3 | 0.0059 | 14 of 22 |
| A08T | 2 078 | CP4 | 9.8 | 0.220 | 0.219 | 3 | 0.0060 | 22 of 22 |
| A09T | 2 149 | C3 | 11.2 | 0.513 | 0.514 | 3 | 0.0064 | 22 of 22 |
<!-- /rec-table -->

The surrogates keep the power of both frequencies and break their phase: `F*(2f)` comes from a frame at a random distance, 200 times per
electrode. In all nine people the largest value lies above every surrogate, in the weakest case by a factor of 2.6. For seven of them it sits over the motor
cortex (C3, C4, CP3, CP4), for one next to it (CP2); in A03T the back of the head is stronger. The 12-bit engine and double
precision differ by 0.01 at most over all 198 electrodes, with one setting that [section 11](#11-what-the-recordings-changed-in-the-hardware) explains.

## 7. A night of sleep

Record n16 of the CAP Sleep Database is the night of a healthy person. Deep sleep shows strong slow waves (delta, 0.5 to 4 Hz) and short
bursts near 13 Hz, the spindles (sigma); both disappear in REM sleep. Every record of 4096 samples covers 41 s.

![One night of sleep](figures/fig59_sleep.png)

The delta power rises and falls five times in 7.4 hours, about once every 90 minutes, and a sixth cycle begins before the recording
ends. The scoring of the sleep stages is not part of the file that is used here, so the sheet shows band powers and no stages. Hardware model minus
double precision, over 3755 records of five derivations:

<!-- rec-table: sleep -->
| Band | 5th percentile | median | 95th percentile | correlation over the night |
|---|---:|---:|---:|---:|
| delta, 0.5 to 4 Hz | −0.54 dB | −0.17 dB | 0.13 dB | 0.9990 |
| theta, 4 to 8 Hz | −0.38 dB | −0.08 dB | 0.33 dB | 0.9965 |
| alpha, 8 to 11 Hz | −0.39 dB | −0.03 dB | 0.58 dB | 0.9942 |
| sigma, 11 to 16 Hz | −0.30 dB | 0.09 dB | 0.99 dB | 0.9899 |
| beta, 16 to 30 Hz | 0.08 dB | 0.84 dB | 3.72 dB | 0.9504 |
<!-- /rec-table -->

The beta band shows the limit of 12 bits: slow waves of 100 &micro;V set the shift, and the few microvolts above 16 Hz sink to the last
bit, where rounding lifts them by 0.8 dB in the median and by 3.7 dB in one record of twenty.

## 8. A muscle that tires

A muscle that works until it tires conducts its signals more slowly, and the spectrum of its EMG moves to lower frequencies [6]. The recording holds
30 contractions of a biceps; the median frequency halves the power between 20 and 450 Hz.

![A muscle that tires](figures/fig60_muscle_fatigue.png)

<!-- rec-table: fatigue -->
| Arithmetic | median frequency at the start (fit) | change per minute | correlation with time | mean difference to double |
|---|---:|---:|---:|---:|
| double precision | 76.4 Hz | −8.9 Hz | −0.87 | 0.00 Hz |
| hardware model, 8 bits | 155.9 Hz | −1.2 Hz | −0.05 | 87.30 Hz |
| hardware model, 10 bits | 85.5 Hz | −10.5 Hz | −0.86 | 7.50 Hz |
| hardware model, 12 bits | 77.4 Hz | −9.3 Hz | −0.88 | 0.75 Hz |
| hardware model, 16 bits | 76.8 Hz | −9.2 Hz | −0.87 | 0.49 Hz |
<!-- /rec-table -->

With 10 bits the fall is still visible, but 7.5 Hz too high: rounding noise fills the upper bins, which then hold 14 times their power above 250 Hz
(1.8 times with 12 bits). With 8 bits the result is rounding noise.

## 9. Eleven gestures of the hand

Ten electrodes around the forearm record while a person makes one of eleven gestures. Five band powers of each channel (20 to 60, 60 to 110, 110
to 170, 170 to 250, 250 to 450 Hz) go through the same discriminant analysis as in section 5; it learns from the first four repetitions and is tested on
the last four, one decision per second.

![Eleven gestures](figures/fig61_gestures.png)

<!-- rec-table: gestures -->
| Arithmetic | decisions correct | over the people | same decision as double |
|---|---:|---:|---:|
| double precision | 92.5 % | 84.8 % to 97.6 % | 100.0 % |
| hardware model, 8 bits | 79.3 % | 66.1 % to 89.7 % | 80.9 % |
| hardware model, 10 bits | 90.0 % | 78.8 % to 96.8 % | 92.5 % |
| hardware model, 12 bits | 92.2 % | 86.2 % to 98.9 % | 96.2 % |
| hardware model, 14 bits | 93.0 % | 86.4 % to 98.3 % | 97.6 % |
| hardware model, 16 bits | 92.9 % | 85.3 % to 98.3 % | 97.7 % |
<!-- /rec-table -->

The hardware model with 14 and 16 bits is a little better than double precision. That is chance: the decisions that differ are those near a boundary.

## 10. The heartbeat

A regular heartbeat is a comb of lines at the multiples of its rate. The rate is read from the spectrum by moving a comb over it until the lines
stand highest above the gaps (`btpsd.recstudy.heart_rate`), for 79 records of 22.8 s, and is compared with the heartbeats that cardiologists
annotated.

![The heartbeat](figures/fig62_heartbeat.png)

<!-- rec-table: heart -->
| Arithmetic | mean error, beats per minute | largest error | records within 5 beats per minute |
|---|---:|---:|---:|
| double precision | 1.1 | 4.6 | 79 of 79 |
| hardware model, 10 bits | 54.2 | 106.0 | 29 of 79 |
| hardware model, 12 bits | 1.0 | 2.9 | 79 of 79 |
| hardware model, 16 bits | 1.0 | 2.5 | 79 of 79 |
<!-- /rec-table -->

The spectrum gives one rate for 22.8 s, the annotation the mean of a rate that changes within them; one beat per minute of difference is
what one can expect. The 10-bit model fails: after the scaling by 1/512 the lines of this signal are smaller than one step.

The bispectrum of the ECG is a grid of peaks at the multiples of the heart rate, since all harmonics of a pulse are locked to each other.

## 11. What the recordings changed in the hardware

The first runs of the bispectrum engine on recordings were a failure. For the ECG the 12-bit engine returned zero in all 1024 bins, and for
the EEG over the motor cortex 19 bins survived. The reason is a chain of three facts:

1. The FFT scales by 1/512, so that no signal can overflow. The spectrum of a recorded signal is spread over many bins, and its largest
   word at 12 bits lies between 28 and 278 for the ten excerpts, far from 2047.
2. The engine multiplies two such words and rounds the product back to 12 bits, that is, it divides by 2048. A product below 1024
   becomes zero.
3. The synthetic test signals have a few strong lines, whose words are large. They never showed the problem.

The remedy is one shift. The engine multiplies the windowed spectrum by `2^GAIN` before it rounds it (`rtl/bispectrum_engine.v`, parameter
`GAIN`, 0 by default; `BispecConfig.gain` in the model). It costs no multiplier, no bit and no clock cycle: the shift after the window
is shorter by `GAIN` places. The bits that it keeps are those that the window produced anyway. `spectral_gain` finds the largest value that does not
saturate, from a first record of the same signal.

SQNR of the bispectrum over 32 &times; 32 bins, eight chunks of each signal, without and with the gain (dB):

<!-- rec-table: engine -->
| Signal | 10 bits, without / with gain | 12 bits | 14 bits | 16 bits | gain at 12 bits |
|---|---:|---:|---:|---:|---:|
| EEG-1 | 1.2 / 11.7 | 5.1 / 23.7 | 11.8 / 37.3 | 22.1 / 48.6 | 4 |
| EEG-2 | 0.1 / 13.8 | 5.6 / 25.8 | 16.6 / 38.1 | 28.3 / 47.6 | 3 |
| EEG-3 | 0.0 / 9.6 | 1.4 / 20.7 | 6.7 / 33.0 | 17.8 / 44.7 | 4 |
| EOG-1 | 4.7 / 15.4 | 17.4 / 27.1 | 27.9 / 39.4 | 37.7 / 51.5 | 3 |
| EOG-2 | 6.1 / 16.7 | 17.0 / 30.1 | 28.0 / 42.4 | 37.9 / 52.6 | 4 |
| EOG-3 | 17.8 / 21.4 | 30.3 / 34.2 | 43.6 / 46.8 | 51.3 / 56.1 | 2 |
| EMG-1 | −0.2 / 17.0 | 4.7 / 29.3 | 13.9 / 40.2 | 24.6 / 45.7 | 4 |
| EMG-2 | 0.0 / 11.0 | 2.8 / 23.4 | 9.1 / 34.5 | 19.6 / 44.4 | 5 |
| EMG-3 | 0.0 / 14.1 | 0.1 / 27.2 | 6.9 / 39.0 | 16.3 / 44.1 | 4 |
| ECG-1 | 0.0 / 21.7 | 0.0 / 34.4 | 14.7 / 46.2 | 27.7 / 55.1 | 6 |
<!-- /rec-table -->

![The Verilog on recordings](figures/fig63_rtl_recordings.png)

At 12 bits the gain is worth between 4 dB (EOG, whose power sits in a few bins) and 34 dB (ECG). The paper's Table 10 reports 8.6 to 13.8 dB at
WL = 10 for its nine signals; the model with the gain lies between 9.6 and 21.7 dB there, without it between 0 and 17.8 dB.

## 12. The Verilog on recorded signals

Both top levels run on the excerpts, with the testbenches of the synthetic vectors and the same comparison, word by word
(`python/scripts/run_recordings_rtl.py`).

<!-- rec-table: rtl -->
| Top level | bits | gain | recorded signals | output words compared | different | engine cycles per segment |
|---|---:|---:|---:|---:|---:|---:|
| `bt_psd_top` | 12 |  | 10 | 10 240 | none | 32 953 to 35 752 |
| `bt_psd_top` | 16 |  | 2 | 2 048 | none | 64 211 to 66 084 |
| `bt_bispectrum_top` | 12 | without | 2 | 2 048 | none | 5 219 |
| `bt_bispectrum_top` | 12 | with | 10 | 10 240 | none | 5 219 |
| `bt_bispectrum_top` | 16 | with | 2 | 2 048 | none | 5 219 |
<!-- /rec-table -->

The cycles say what clock a device needs to keep up with the recording. One PSD top level that serves all 22 channels of the EEG at 250 Hz
in turn needs 0.39 MHz, the ten EMG channels at 1 kHz 0.68 MHz (`fig63` (d); derived from the simulated cycles, without the time to exchange the
channels). The slower of its two blocks routes at 40.9 MHz on an ECP5 (`docs/HARDWARE.md`).

## 13. Observations on the data sets

Three things that a user of these recordings should know. They were found on the way and are not part of the experiments.

* **Data set 2a, resting blocks.** Each session begins with two blocks at rest. The description gives the event code 276 to the block with open eyes and
  277 to the one with closed eyes. The signals suggest the opposite: in 16 of 17 sessions the alpha rhythm is stronger in the block 276, and
  blinks of more than 100 &micro;V, which need open eyes, occur in the block 277 in 14 sessions against 2. That is why
  section 4 uses another recording, with a marker switch.

<!-- rec-table: resting -->
| Session | code 276: alpha (dB) | blinks in 78 s | code 277: alpha (dB) | blinks in 78 s |
|---|---:|---:|---:|---:|
| A01T | 38.6 | 4 | 33.7 | 13 |
| A01E | 38.0 | 0 | 34.2 | 32 |
| A02T | 38.9 | 0 | 36.6 | 8 |
| A02E | 37.2 | 0 | 32.9 | 3 |
| A03T | 38.1 | 1 | 42.8 | 0 |
| A03E | 41.4 | 0 | 37.7 | 0 |
| A04E | 37.0 | 0 | 33.5 | 0 |
| A05T | 32.8 | 0 | 30.7 | 6 |
| A05E | 32.4 | 0 | 31.3 | 7 |
| A06T | 42.5 | 0 | 39.3 | 4 |
| A06E | 41.5 | 0 | 39.5 | 1 |
| A07T | 37.9 | 0 | 33.0 | 14 |
| A07E | 40.3 | 0 | 34.8 | 20 |
| A08T | 43.5 | 0 | 41.3 | 3 |
| A08E | 43.0 | 0 | 41.1 | 5 |
| A09T | 43.8 | 0 | 41.7 | 1 |
| A09E | 43.4 | 0 | 41.8 | 2 |
<!-- /rec-table -->

* **3DC data set, repeated files.** In the copy on GitHub the folder of participant 21 is identical to that of participant 19, and 13 files
  of the test part are the same for participants 13 and 14. Participant 21 is left out here, and the 13 files are left out for both.
* **Marked trials.** 264 of the 2592 trials of data set 2a are marked as disturbed by its authors, 69 of them in A06T.

## 14. Reproduce

```bash
make recordings-fetch      # the complete files, about 1 GB, into data/recordings/download; each is checked by its SHA-256
make recordings            # results/rec_*.csv (about ten minutes on two cores), both Verilog top levels on the excerpts, tables and sheets
make recordings-check      # a subset (one session, one night, one participant, 80 MB) computed again and compared with the stored rows; CI runs it
python3 python/scripts/run_recordings.py --only eyes,fatigue,heart,engine      # these need no download
python3 python/scripts/make_recording_figures.py                              # fig54 to fig63, from the stored results and the excerpts
```

In Python:

```python
import sys; sys.path.insert(0, "python")
from btpsd import recordings as R, estimator as E, bispectrum as B

rec = R.read_excerpt("eeg3")                                  # EEG over the motor cortex, 78 s, converter words
x, k = R.to_full_scale(rec.codes[:, 0])                       # less the mean, shifted to the top bit
psd = E.psd_fixed(x, E.HwConfig(wl=12)).to_float() / 4.0**k   # power per bin, in words squared
cfg = B.BispecConfig(wl=12, max_bin=32)
gain = B.spectral_gain(x, cfg)                                # 4 for this signal
re, im, frames, shift = B.bispectrum_fixed(x, B.BispecConfig(wl=12, max_bin=32, gain=gain))
Bxy = B.bispectrum_hw_to_float(re, im, 12, frames, shift, gain)   # its peak lies at (11.7, 11.7) Hz
```

`results/README.md` describes the tables, `results/rec_provenance.json` records versions and the SHA-256 of all inputs and outputs.
`python/tests/test_recordings.py` tests the readers against the originals' own checksums, the analysis on signals with a known answer, and the numbers of
this page against the tables.

## 15. References

1. M. Tangermann et al., Review of the BCI Competition IV, Frontiers in Neuroscience 6 (2012) 55, [doi:10.3389/fnins.2012.00055](https://doi.org/10.3389/fnins.2012.00055). Data set 2a: C. Brunner, R. Leeb, G. R. M&uuml;ller-Putz, A. Schl&ouml;gl, G. Pfurtscheller, Graz University of Technology, 2008.
2. A. L. Goldberger et al., PhysioBank, PhysioToolkit, and PhysioNet, Circulation 101 (2000) e215, [doi:10.1161/01.CIR.101.23.e215](https://doi.org/10.1161/01.CIR.101.23.e215).
3. M. G. Terzano et al., Atlas, rules, and recording techniques for the scoring of cyclic alternating pattern (CAP) in human sleep, Sleep Medicine 2 (2001) 537, [doi:10.1016/S1389-9457(01)00149-6](https://doi.org/10.1016/S1389-9457%2801%2900149-6).
4. G. B. Moody, R. G. Mark, The impact of the MIT-BIH Arrhythmia Database, IEEE Engineering in Medicine and Biology Magazine 20 (2001) 45, [doi:10.1109/51.932724](https://doi.org/10.1109/51.932724).
5. U. C&ocirc;t&eacute;-Allard et al., Deep learning for electromyographic hand gesture signal classification using transfer learning, IEEE Transactions on Neural Systems and Rehabilitation Engineering 27 (2019) 760, [doi:10.1109/TNSRE.2019.2896269](https://doi.org/10.1109/TNSRE.2019.2896269).
6. C. J. De Luca, Myoelectrical manifestations of localized muscular fatigue in humans, Critical Reviews in Biomedical Engineering 11 (1984) 251.
7. Y. C. Kim, E. J. Powers, Digital bispectral analysis and its applications to nonlinear wave interactions, IEEE Transactions on Plasma Science 7 (1979) 120, [doi:10.1109/TPS.1979.4317207](https://doi.org/10.1109/TPS.1979.4317207).
8. N. Schaworonkow, V. V. Nikulin, Spatial neuronal synchronization and the waveform of oscillations: implications for EEG and MEG, PLOS Computational Biology 15 (2019) e1007055, [doi:10.1371/journal.pcbi.1007055](https://doi.org/10.1371/journal.pcbi.1007055).
9. S. R. Cole, B. Voytek, Brain oscillations and the importance of waveform shape, Trends in Cognitive Sciences 21 (2017) 137, [doi:10.1016/j.tics.2016.12.008](https://doi.org/10.1016/j.tics.2016.12.008).
10. O. Ledoit, M. Wolf, A well-conditioned estimator for large-dimensional covariance matrices, Journal of Multivariate Analysis 88 (2004) 365, [doi:10.1016/S0047-259X(03)00096-4](https://doi.org/10.1016/S0047-259X%2803%2900096-4).
11. K. K. Ang et al., Filter bank common spatial pattern algorithm on BCI Competition IV Datasets 2a and 2b, Frontiers in Neuroscience 6 (2012) 39, [doi:10.3389/fnins.2012.00039](https://doi.org/10.3389/fnins.2012.00039).
