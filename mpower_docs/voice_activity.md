# mPower Voice Activity data notes

## What the task records

The mPower Voice Activity assessment is an active smartphone microphone task
that captures phonation (a sustained vowel). The study publication describes
participants saying “aaah” for about ten seconds. The Synapse table is
`syn5511444` and its audio column is `audio_audio.m4a`.

## Common table columns

- `healthCode`: coded participant identifier used to link a participant's
  records across mPower tables. It is not a diagnosis label.
- `recordId`: identifier for one task record.
- `createdOn`: phone timestamp for when the task was completed. The project
  selection script accepts Unix milliseconds or ISO 8601 timestamps with an
  explicit UTC offset.
- `appVersion`: version of the app used for the task.
- `phoneInfo`: type of phone used for the task.
- `medTimepoint`: participant-reported medication timepoint for this task.
  This value alone does not establish whether a participant has Parkinson's
  disease or whether medication caused a change. People with Parkinson's may
  report that they do not take medication; diagnosis is a separate survey
  response.
- `audio_audio.m4a`: file handle for the voice recording, not an acoustic
  measurement. It may appear as a numeric file identifier in table exports.

The `healthCode`, `recordId`, `createdOn`, `appVersion`, and `phoneInfo`
definitions are described as common mPower columns in the project wiki. The
Voice Activity table metadata identifies the microphone task as phonation.

## How this project derives voice measurements

These are project-derived columns calculated from up to the first 12 seconds
of a PCM recording. They are not raw mPower table columns:

- `duration`: duration, in seconds, of the analyzed signal segment.
- `median_rms`: median frame-level root-mean-square amplitude after centering
  each frame; a signal-amplitude measure.
- `rms_iqr`: interquartile range of frame-level RMS amplitude; a measure of
  within-recording amplitude spread.
- `median_f0`: median estimated fundamental frequency among frames classified
  as voiced, in hertz.
- `f0_iqr`: interquartile range of estimated voiced-frame fundamental
  frequency, in hertz.
- `median_periodicity`: median normalized autocorrelation strength among
  voiced frames; an algorithmic periodicity measure.
- `voiced_fraction`: fraction of all analyzed frames that are both active and
  classified as voiced.
- `estimated_subtotal`: optional model estimate of a selected ten-item,
  self-reported MDS-UPDRS Part II subtotal (0–40). It is exploratory and is
  not a diagnosis, full Part II score, or clinical outcome.

These measurements describe the processed recording and can vary with the
recording, room, microphone, and signal quality. They are not direct measures
of disease severity.

## Sources

Source URL: https://www.synapse.org/Synapse:syn5511444
Source URL: https://www.synapse.org/Synapse:syn4993293/wiki/376006
Source URL: https://www.synapse.org/Synapse:syn4993293/discussion/threadId=8849
Source URL: https://pmc.ncbi.nlm.nih.gov/articles/PMC4776701/
Project implementation: `parkinsons_model.py` and `voice_tracker_schema.sql`.
