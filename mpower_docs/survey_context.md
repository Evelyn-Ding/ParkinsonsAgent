# mPower survey and score context

## Demographics Survey

The mPower Demographics Survey is table `syn5511429`. It is a participant-
reported survey. One item asks whether a medical professional diagnosed the
participant with Parkinson disease. A voice row's medication timepoint should
not be used as a substitute for this separate response.

## Exploratory survey subtotal used by this project

This project trains a model against the sum of ten available MDS-UPDRS Part II
items: 2.1, 2.4–2.10, 2.12, and 2.13. Each item is scored 0–4, giving a possible
subtotal of 0–40. It is a selected research subtotal, not the complete Part II
instrument. The app's single-recording model was trained on an exploratory
selected cohort; accuracy outside that cohort has not been established.

## Sources

Source URL: https://www.synapse.org/Synapse:syn5511429
Source URL: https://www.synapse.org/Synapse:syn4993293/discussion/threadId=8849
Project implementation: `README.md`, `single_voice_training.sql`, and `models/before_model.json`.
