# ParkinsonsAgent

Exploratory within-person analysis of mPower voice recordings before and after self-reported Parkinson medication use.

## Open the analysis

Download this repository with **Code → Download ZIP**, then extract it. Open the .html files in a browser.

- [playback_audios_patient_1.html](Evelyns_initial_analysis_mpower/playback_audios_patient_1.html): patient metadata and 60 pairs with inline audio playback.
- [methdology_for_selecting_patients.html](Evelyns_initial_analysis_mpower/methdology_for_selecting_patients.html): SQL selection, participant matching, feature definitions, and replication plan.
- [feature_extraction_analysis.html](Evelyns_initial_analysis_mpower/feature_extraction_analysis.html): both plot styles, feature summaries, and conclusions.

Keep the directory structure intact so relative audio and image links work. The bundle contains 120 main audio recordings (about 159 MB uncompressed), plus plots and metadata. The separate local ZIP is not committed.

## Scope

One participant, 60 same-day before/after pairs, 32–180 minutes apart. Descriptive acoustic associations only: no validated symptom-severity estimates or proven causal medication effects. The participant reports deep-brain stimulation. Diagnoses and medication labels are self-reported. See the methods and results for quality flags and sensitivity checks.

## Data access and handling

This private repository contains controlled-access participant-level mPower audio and metadata. Maintain confidentiality and restrict access to appropriately authorized researchers under the applicable Synapse/mPower terms and intended data use. This copy does not grant data-access rights. Do not publish the repository or enable public GitHub Pages without resolving the applicable sharing restrictions.

Source tables: [Voice Activity](https://www.synapse.org/Synapse:syn5511444/tables/) and [Demographics Survey](https://www.synapse.org/Synapse:syn5511429/tables/).

These data were contributed by users of the Parkinson mPower mobile application as part of the mPower study developed by Sage Bionetworks and described in Synapse [doi:10.7303/syn4993293](https://doi.org/10.7303/syn4993293).

## Download automation

See [synapse_automation](synapse_automation/README.md) for the reusable API downloader, setup, authentication, and the distinction between the scripts and the signed-in browser workflow used for these batches.

## Paired-voice survey model and local demo

The experimental target is the sum of ten available MDS-UPDRS Part II items
(2.1, 2.4–2.10, 2.12 and 2.13), scored 0–40. Each item needs a response
from 0 through 4. Part II captures patient-reported motor experiences of
daily living. This subtotal does not represent the full Part II score, a
Parkinson’s diagnosis, or a clinical disease stage.

The linkage uses mPower `healthCode` and recording-level `recordId`
and timestamps. It requires a recording marked immediately before medication
followed within four hours by one marked after medication (at your best).
Both recordings must be within seven days of the matched survey by default.
It retains up to one usable, non-reused pair per survey. These are
participant-reported categories, and the elapsed time between recordings is
only a pairing rule. It does not measure time since dose or confirm that two
recordings relate to the same dose.

### Prepare a small training cohort

Python 3.10 or later is required. Install FFmpeg on your PATH if you plan to
use Synapse M4A files. The demo accepts PCM WAV files.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Export Voice Activity metadata from Synapse table `syn5511444` with
`healthCode`, `recordId`, `createdOn`, `medTimepoint` and
`audio_audio.m4a`. Use Unix milliseconds or ISO 8601 timestamps with
explicit UTC offsets. The scripts accept comma-delimited `.csv` or
tab-delimited `.tsv`. Place the export and survey in the ignored `private/`
directory or keep them in your approved storage location.

```sh
python select_mpower_voice.py --survey private/MDS-UPDRS-survey.csv \
  --voice private/voice.tsv --out private/selected.tsv --max-people 150
python -m pip install -r synapse_automation/requirements.txt
python synapse_automation/download_synapse.py private/selected.tsv \
  --table syn5511444 --output private/audio
python parkinsons_model.py --survey private/MDS-UPDRS-survey.csv \
  --voice private/audio/selected_local_links.tsv --audio-root private/audio --audit-only
python parkinsons_model.py --survey private/MDS-UPDRS-survey.csv \
  --voice private/audio/selected_local_links.tsv --audio-root private/audio
```

If you already have WAV files, use a voice manifest with
`healthCode,recordId,createdOn,medTimepoint,wav_path`. Each `wav_path` is
relative to the `--audio-root`. Skip the selection and download commands for
this input. Participant ID alone cannot resolve which file belongs to a
particular recording or medication window.

The model uses ridge regression on before-recording acoustic features and
after-minus-before changes. The evaluation holds out entire participants
and reports mean absolute error in subtotal points, weighted equally across
participants, alongside a training-median baseline. The audit reports the
number of linked participants with two or more surveys at least 30 days
apart. This prototype estimates a contemporaneous subtotal. Forecasting
would require future survey labels at a specified horizon, strict temporal
validation and comparison against carrying the most recent score forward.

### Run the single-recording voice tracker

```sh
python parkinsons_voice_tracker.py --port 8001 --model private/ridge_v2/before_model.json
```

Open [the voice tracker](http://127.0.0.1:8001/) and record a sustained
vowel with the microphone or upload one PCM WAV. Enter the session date
and analyze. The tracker displays all seven acoustic measurements and,
with a model loaded, the estimated survey subtotal and up to three signed
feature contributions. The contributions show how the ridge model
calculated the score in points relative to its training reference.

Sessions are saved in local SQLite using voice_tracker_schema.sql. The
default file is private/voice_tracker.sqlite. Use the --database option
to choose a separate history. The session table stays available across
reloads, and original audio is processed in memory. The LLM analysis
section is a placeholder and sends no data to an LLM.

The app is intended for people living with Parkinson’s. The score estimates
the ten-item research subtotal from the original selected cohort. Launch
without `--model` for acoustic measurements alone.

### Inspect the SQL schema

Use a SQL schema when working with data in this project, including dataset
imports, model training and analysis, and any future demo data persistence.
Keep table definitions, validation constraints, and the queries that use
them in the repository for grading.

The training command stages participant IDs, surveys, and voice metadata
in SQLite using [schema.sql](schema.sql). The pair table stores the
selected recordings and the 14 model features. Foreign keys enforce that
both recordings and the survey belong to the same participant and that
the pair has the expected before and after medication labels. Training
reads the joined features and survey label from the `training_examples`
view. Python handles audio decoding and the time-window pairing rules.
The demo processes audio in memory and keeps session history in the page.

Add `--sqlite-out private/cohort.sqlite` to the audit or training command
to preserve an inspectable database. The default is in-memory SQLite.
The exported database contains participant identifiers and paths to audio
files. Keep it in authorized storage.

```sql
SELECT COUNT(*) AS linked_surveys,
       COUNT(DISTINCT health_code) AS linked_participants
FROM training_examples;

SELECT ROUND(AVG((after_ms - before_ms) / 60000.0), 1) AS mean_gap_minutes
FROM training_examples;
```

The metadata selector uses SQLite to join candidate before and after
recordings by participant and choose the nearest survey by pair midpoint.
It orders candidates by the farther recording's distance from the survey
and by the gap between recordings. It reserves each recording at most once.
Run selection and training with the same `--survey-window-days` value if
you widen the default seven-day window.

### Audit tapping overlap

Use the tapping metadata export to check overlap before fetching raw samples.
The audit uses SQLite to join selected voice pairs and tapping sessions to
the same participant and survey visit. It counts any sample-bearing tapping
session and before/after tapping pairs separately.

```sh
python audit_tapping_overlap.py --survey private/MDS-UPDRS-survey.csv \
  --voice private/voice_pilot_selected.tsv --tapping private/Tapping_activity.csv
```

### Single-WAV ridge model v2

Use the exported SQLite cohort to compare before-only, after-only, and
paired regression on the same participant holdout.

```sh
python parkinsons_model_v2.py train --cohort private/cohort.sqlite --out private/ridge_v2
python parkinsons_model_v2.py predict --model private/ridge_v2/before_model.json --wav before.wav
```

Match a before-medication WAV to `before_model.json` and an
after-medication WAV to `after_model.json`. The single-WAV results
are estimates of the same survey subtotal as the paired model.
The legacy paired research demo can load the original paired model.

Use **Create report for doctor** to open a printable summary with the
latest measurements, changes since the first saved session, and the
session history. For the existing Lovable frontend, see the
[local integration instructions and API adapter](lovable/README.md).
