# Dataset selection log

## December 6, 2026 · Voice pilot

Inputs are the mPower MDS-UPDRS survey export and Voice Activity export
from Synapse table `syn5511444` (65,022 voice metadata rows). The survey
target sums the ten available Part II responses, each scored 0–4.
Incomplete subtotals are excluded.

The SQLite selection joins recordings and surveys by `healthCode`.
A before-medication recording must precede an after-medication recording
by no more than four hours. The pair is matched to the survey closest
to its midpoint. Both recording timestamps must fall within the selected
survey window. Eligible pairs are ranked by the farther recording's
distance from the survey and then by the before-to-after gap. The selection
keeps one pair per survey and uses each recording at most once.

| Selection | Recordings | Survey visits | Participants |
|---|---:|---:|---:|
| Core, both recordings within 7 days | 228 | 114 | 92 |
| Pilot including the extension through day 14 | 276 | 138 | 108 |

The core was reproduced by rerunning the SQL selector with a seven-day
window, then cross-checked against the three core download queries.
The private manifest, healthCode list, and batch queries are stored under
`private/`. Query rows by `ROW_ID` and download only `audio_audio.m4a`.
The healthCode identifies a participant who may have additional ineligible
recordings. Audio quality checks follow download.

## December 6, 2026 · Tapping overlap

The separate tapping audit found 109 survey visits in the full 138-visit
voice pilot with a qualifying before-and-after **tapping** pair within
seven days of the survey. This is a visit count for the tapping overlap
analysis. It does not change the 228 voice files in the core.

## December 6, 2026 · Core download status

Synapse in Chrome returned exactly 228 rows for the core ROW_ID filter,
with the main audio column selected. Chrome stopped responding during the
first download attempt. No completed audio download was verified.

## Core download completed

Downloaded all 228 core files through Chrome, including four retried files.
Matched each browser filename to its Synapse `ROW_ID` and audio handle.
All 228 files decoded and had distinct SHA-256 hashes. The verified copies
and indexed manifest are in `private/audio_core/`.

The seven-day training audit retained 113 pairs across 91 participants
after one pair failed the acoustic feature checks. Of those participants,
14 had linked surveys at least 30 days apart.

## Medication-independent voice tracking

The general demo now tracks acoustic measurements from one recording per
session. Medication state is unnecessary to use it. The prior paired
cohort was useful for comparing feature sets, although its estimates
were evaluated only inside that selected population.

A SQLite join on participant ID and a ±7-day survey window identified
20,299 distinct audio handles across 1,769 participants. Of those,
8,707 recordings from 1,201 participants carried a report of taking no
Parkinson’s medication. This report describes medication use. Diagnosis
stratification requires the corresponding mPower baseline demographics
data. No additional audio was downloaded for this audit.

## Single-recording v2 training

The v2 run trained directly on a manifest of the 114 earlier recordings
from the core. It did not load the second recordings or any pair features.
The standalone SQLite schema joined recordings to complete survey scores
by participant and timestamp, retaining one usable recording per survey.
One recording failed the acoustic checks. The 113 remaining examples
covered 91 participants. The run reproduced the previous single-recording
weights and a held-out MAE of 3.31 points, compared with 3.87 for the
training-median baseline. The v2 script no longer fits comparison models.
