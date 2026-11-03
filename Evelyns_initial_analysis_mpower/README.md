# Evelyn’s initial mPower analysis

Extract the whole folder, then open **playback_audios_patient_1.html** in a browser.

- `playback_audios_patient_1.html`: patient metadata and paired inline audio.
- `methdology_for_selecting_patients.html`: selection procedure, detailed acoustic methods, and next steps.
- `feature_extraction_analysis.html`: plots, feature summaries, and conclusions.
- `audios/`: 120 main voice recordings for 60 pairs.
- `exploratory_analysis/`: plots, feature data, pair manifest, and supporting scripts.

Keep this structure intact. The three pages link to each other and to their local resources using relative paths. JSON recording filenames are relative to their JSON files, so `../audios/` points to the audio folder. The historic filename `methdology_for_selecting_patients.html` is retained as renamed.

The source bundle contains controlled-access participant-level mPower data. Preserve the applicable Synapse access restrictions and confidentiality.

The extraction scripts now resolve inputs beside the script rather than from the old Downloads folder. `build_voice_results.py` is a legacy combined-page builder and writes `legacy_combined_preview.html`; it does not overwrite the three maintained pages. Rerunning feature extraction is separate from editing page content.
