# ParkinsonsAgent

Exploratory within-person analysis of mPower voice recordings before and after self-reported Parkinson medication use.

## Open the analysis

Download this repository with **Code → Download ZIP**, then extract it. Open the files in a browser from the extracted folder; GitHub displays HTML source rather than running these pages.

- [Recordings](mpower_voice_medication_1_participant/pair_index.html): patient metadata and 60 pairs with inline audio playback.
- [Methods and next steps](mpower_voice_medication_1_participant/exploratory_analysis/analysis.html): SQL selection, participant matching, feature definitions, and replication plan.
- [Results](mpower_voice_medication_1_participant/exploratory_analysis/results.html): both plot styles, feature summaries, and conclusions.

Keep the directory structure intact so relative audio and image links work. The bundle contains 120 main audio recordings (about 159 MB uncompressed), plus plots and metadata. The separate local ZIP is not committed.

## Scope

One participant, 60 same-day before/after pairs, 32–180 minutes apart. Descriptive acoustic associations only: no validated symptom-severity estimates or proven causal medication effects. The participant reports deep-brain stimulation. Diagnoses and medication labels are self-reported. See the methods and results for quality flags and sensitivity checks.

## Data access and handling

This private repository contains controlled-access participant-level mPower audio and metadata. Maintain confidentiality and restrict access to appropriately authorized researchers under the applicable Synapse/mPower terms and intended data use. This copy does not grant data-access rights. Do not publish the repository or enable public GitHub Pages without resolving the applicable sharing restrictions.

Source tables: [Voice Activity](https://www.synapse.org/Synapse:syn5511444/tables/) and [Demographics Survey](https://www.synapse.org/Synapse:syn5511429/tables/).

These data were contributed by users of the Parkinson mPower mobile application as part of the mPower study developed by Sage Bionetworks and described in Synapse [doi:10.7303/syn4993293](https://doi.org/10.7303/syn4993293).

## Download automation

See [synapse_automation](synapse_automation/README.md) for the reusable API downloader, setup, authentication, and the distinction between the scripts and the signed-in browser workflow used for these batches.
