# ParkinsonsAgent

ParkinsonsAgent is a research prototype for tracking voice measurements
from sustained vowels and estimating a ten-item MDS-UPDRS Part II survey
subtotal. The current tracker takes one recording per session.

## Repository guide

Start with [Run the single-recording voice tracker](#run-the-single-recording-voice-tracker)
if you want to try the app. The tree shows the tracked GitHub structure.
The 120 historical audio files are grouped under their folder so the rest
of the layout is easy to scan.

```text
ParkinsonsAgent/
├── Evelyns_initial_analysis_mpower/            # Original one-participant exploratory study
│   ├── audios/                                 # 120 original M4A files from 60 pairs
│   ├── exploratory_analysis/                   # Original scripts, results, and figures
│   │   ├── analyze_medication_pairs.py         # Extract and summarize paired features
│   │   ├── build_voice_results.py              # Prepare voice results for display
│   │   ├── check_pitch_sensitivity.py          # Check sensitivity to pitch settings
│   │   ├── FINDINGS.txt                        # Historical findings
│   │   ├── METHODS.txt                         # Historical acoustic methods
│   │   ├── pair_manifest.json                  # Historical pair and file mapping
│   │   ├── paired_change_distributions.png     # Plot of paired changes
│   │   ├── paired_voice_features.json          # Historical extracted acoustic measures
│   │   ├── paired_voice_summary.png            # Historical feature summary plot
│   │   ├── plot_paired_changes.py              # Generate paired-change figures
│   │   ├── README.txt                          # How to read the historical analysis files
│   │   └── requirements.txt                    # Dependencies for the historical scripts
│   ├── feature_extraction_analysis.html        # Interactive plots and feature summaries
│   ├── methdology_for_selecting_patients.html  # Historical selection and matching methods
│   ├── playback_audios_patient_1.html          # Historical paired-audio playback
│   └── README.md                               # Guide to the historical analysis
├── lovable/                                    # Adapter and setup guide for the Lovable frontend
│   ├── README.md                               # How to connect the two projects locally
│   └── voiceTrackerClient.mjs                  # Frontend calls for analysis, history, and reports
├── models/                                     # Trained weights used by the current demo
│   └── before_model.json                       # Seven ridge weights, intercept, and scaling
├── mpower_docs/                                # Local retrieval corpus for the voice tracker agent
│   ├── mpower_wiki_documents.pdf               # mPower data description wiki bundle
│   ├── survey_context.md                       # Survey and subtotal context with source links
│   └── voice_activity.md                       # mPower columns and derived voice feature definitions
├── presentations/                              # Presentation source
│   └── mpower_slide3_marp.md                   # mPower data and access slide
├── synapse_automation/                         # Tools for retrieving and organizing Synapse files
│   ├── Download Other Table.command            # Interactive command for a selected table
│   ├── Download Voice.command                  # Interactive voice download command
│   ├── download_synapse.py                     # Manifest-driven Synapse downloader
│   ├── organize_batch2.py                      # Historical batch organizer
│   ├── README.md                               # Downloader setup and authentication
│   ├── README_organize_batch2.txt              # Historical batch organization notes
│   ├── rename_tmp_to_m4a.py                    # Rename downloaded audio containers
│   └── requirements.txt                        # Python dependencies for downloads
├── .gitignore                                  # Rules for keeping local data and generated files out of Git
├── AGENTS.md                                   # Project conventions for schemas and data handling
├── audit_tapping_overlap.py                    # SQLite audit of tapping overlap with voice and surveys
├── DATASET_SELECTION.md                        # Cohort filters, download counts, and training audit
├── parkinsons_demo.py                          # Legacy browser demo that accepts a recording pair
├── parkinsons_model.py                         # v1 paired training and shared feature extraction
├── parkinsons_model_v2.py                      # v2 training and prediction from one recording
├── parkinsons_voice_tracker.py                 # Current one-recording browser app and local API
├── agent.py                                     # Single voice-and-tapping assistant with built-in RAG
├── README.md                                   # Project guide and commands
├── requirements.txt                            # Python dependency for training and the app
├── schema.sql                                  # SQLite tables and joined view for v1 paired training
├── select_mpower_voice.py                      # Select eligible Synapse voice rows for download
├── select_voice.sql                            # Stage voice metadata for cohort selection
├── single_voice_training.sql                   # SQLite schema and training view for v2
├── survey_pair_candidates.sql                  # Find and rank pairs near survey dates
├── voice_tracker_report.py                     # Render the printable report from saved sessions
└── voice_tracker_schema.sql                    # SQLite schema for local session history
```

### Folders

| Folder | What you’ll find |
|---|---|
| [`Evelyns_initial_analysis_mpower/`](Evelyns_initial_analysis_mpower/) | The original analysis of 60 recording pairs from one participant. Use the HTML pages to browse the results or play the recordings. |
| [`lovable/`](lovable/) | Instructions and frontend helper functions for connecting Lovable to the tracker’s analysis, history, and report endpoints. |
| [`models/`](models/) | [`before_model.json`](models/before_model.json), the fitted model used for single-recording predictions. |
| [`mpower_docs/`](mpower_docs/) | mPower table context and project-derived feature definitions retrieved for agent summaries. |
| [`presentations/`](presentations/) | Marp Markdown for the original mPower data and access overview. |
| [`synapse_automation/`](synapse_automation/) | Scripts and launchers for downloading selected files and organizing historical batches. |

### Root files

| File | What it does |
|---|---|
| [`.gitignore`](.gitignore) | Rules for keeping local data and generated files out of Git. |
| [`AGENTS.md`](AGENTS.md) | Project conventions for schemas and data handling. |
| [`audit_tapping_overlap.py`](audit_tapping_overlap.py) | SQLite audit of tapping overlap with voice and surveys. |
| [`DATASET_SELECTION.md`](DATASET_SELECTION.md) | Cohort filters, download counts, and training audit. |
| [`parkinsons_demo.py`](parkinsons_demo.py) | Legacy browser demo that accepts a recording pair. |
| [`parkinsons_model.py`](parkinsons_model.py) | v1 paired training and shared feature extraction. |
| [`parkinsons_model_v2.py`](parkinsons_model_v2.py) | v2 training and prediction from one recording. |
| [`parkinsons_voice_tracker.py`](parkinsons_voice_tracker.py) | Current one-recording browser app and local API. |
| [`agent.py`](agent.py) | Single assistant with local documentation retrieval and voice/tapping baseline context. |
| [`README.md`](README.md) | Project guide and commands. |
| [`requirements.txt`](requirements.txt) | Python dependency for training and the app. |
| [`schema.sql`](schema.sql) | SQLite tables and joined view for v1 paired training. |
| [`select_mpower_voice.py`](select_mpower_voice.py) | Select eligible Synapse voice rows for download. |
| [`select_voice.sql`](select_voice.sql) | Stage voice metadata for cohort selection. |
| [`single_voice_training.sql`](single_voice_training.sql) | SQLite schema and training view for v2. |
| [`survey_pair_candidates.sql`](survey_pair_candidates.sql) | Find and rank pairs near survey dates. |
| [`voice_tracker_report.py`](voice_tracker_report.py) | Render the printable report from saved sessions. |
| [`voice_tracker_schema.sql`](voice_tracker_schema.sql) | SQLite schema for local session history. |

The git-ignored `private/` directory is created as needed on your machine.
It stores local dataset exports, cohort audio, session databases, and training
runs, so it does not appear in the GitHub tree.

## How v1 and v2 differ

**v1 used two recordings for one prediction.** Each matched survey visit
provided a before-and-after WAV pair and one questionnaire subtotal.
`parkinsons_model.py` trained ridge regression on seven before-recording
measurements plus seven after-minus-before differences. One pair produced
one estimate for the survey visit.

**v2 uses one recording per training example and one per prediction.**
The training manifest for this run contains only the earlier recording
from each originally selected pair. The script extracts seven acoustic
features from each eligible recording and links up to one usable WAV to
each survey. It can run from that manifest alone. At inference, the app
accepts one sustained vowel with no medication entry or second recording.
The predicted value is an exploratory survey subtotal. Its accuracy
outside the selected cohort remains unverified.

## Open the original exploratory analysis

Download this repository with **Code → Download ZIP**, then extract it. Open the .html files in a browser.

- [playback_audios_patient_1.html](Evelyns_initial_analysis_mpower/playback_audios_patient_1.html): patient metadata and 60 pairs with inline audio playback.
- [methdology_for_selecting_patients.html](Evelyns_initial_analysis_mpower/methdology_for_selecting_patients.html): SQL selection, participant matching, feature definitions, and replication plan.
- [feature_extraction_analysis.html](Evelyns_initial_analysis_mpower/feature_extraction_analysis.html): both plot styles, feature summaries, and conclusions.

Keep the directory structure intact so relative audio and image links work. The bundle contains 120 main audio recordings (about 159 MB uncompressed), plus plots and metadata. The separate local ZIP is not committed.

## Scope of the original exploratory analysis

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
use M4A or MP3 audio. The demo accepts PCM WAV files.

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
  --voice private/audio/selected_local_links.tsv --audio-root private/audio \
  --sqlite-out private/cohort.sqlite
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
python parkinsons_voice_tracker.py --port 8001 --model models/before_model.json
```

Open [the voice tracker](http://127.0.0.1:8001/) and record a sustained
vowel with the microphone or upload one PCM WAV, M4A, or MP3. Enter the session date
and analyze. The tracker displays all seven acoustic measurements and,
with a model loaded, the estimated survey subtotal and up to three signed
feature contributions. The contributions show how the ridge model
calculated the score in points relative to its training reference.

Sessions are saved in local SQLite using voice_tracker_schema.sql. The
default file is private/voice_tracker.sqlite. Use the --database option
to choose a separate history. The session table stays available across
reloads, and original audio is processed in memory. The LLM analysis
button asks the Python agent in `agent.py` to summarize recent saved voice
sessions. The agent retrieves relevant chunks from `mpower_docs/` with local
BM25-style keyword scoring and is structured to accept voice and tapping
sessions from one caller-scoped user context. The retrieved
documentation and ordered acoustic measurements (including any exploratory
subtotal) are sent to the OpenAI Responses API only after the button is pressed;
audio, session dates, and database IDs are omitted. The interface shows the
documentation source links used for context. Add `.md`, `.txt`, `.html`, or
`.pdf` documentation to `mpower_docs/` to include it in retrieval. PDF indexing
uses pdfplumber, installed by `requirements.txt`. Set
`OPENAI_API_KEY` and `OPENAI_MODEL` before starting the tracker. The summary is
informational and cannot diagnose or guide treatment.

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
The current tracker processes audio in memory and saves session measurements
in its separate local SQLite database.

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

Provide a voice manifest with `healthCode`, `recordId`, `createdOn`, and
`wav_path` relative to the audio root. The indexed Synapse TSV's
`audio_audio.m4a__local_file` column also works. Include only files you
want the training run to consider. For the published weights we kept the
earlier recording from each original pair before preparing this manifest.
The training script requires no pairing or medication fields.

```sh
python parkinsons_model_v2.py train --survey private/MDS-UPDRS-survey.csv \
  --voice private/voice_single_selected.tsv --audio-root private/audio_core \
  --sqlite-out private/ridge_v2_single/cohort.sqlite --out private/ridge_v2_single
python parkinsons_model_v2.py predict --model models/before_model.json --audio voice.m4a
```

The v2 SQL schema [`single_voice_training.sql`](single_voice_training.sql)
links one usable recording to one survey visit. Training saves one
`before_model.json` weight file and `metrics.json`. The demo loads a
single-recording model and accepts one PCM WAV, M4A, or MP3.

Use **Create report for doctor** to open a printable summary with the
latest measurements, changes since the first saved session, and the
session history. For the existing Lovable frontend, see the
[local integration instructions and API adapter](lovable/README.md).


### FastAPI voice upload

Send one PCM WAV, M4A, or MP3 (up to 10 MB) as the multipart field
`file` to `POST /api/voice/analyze`. Keep the audio file extension on the
upload filename. The API server needs FFmpeg on its PATH for M4A and MP3.

```sh
uvicorn api.main:app
curl -F 'file=@recording.m4a' http://localhost:8000/api/voice/analyze
```
