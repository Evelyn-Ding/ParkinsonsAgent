# Evelyn’s initial mPower analysis

Open **feature_extraction_analysis.html** in a browser to see the plots and findings.

- `methdology_for_selecting_patients.html`: selection procedure, detailed acoustic methods, and next steps.
- `feature_extraction_analysis.html`: plots, feature summaries, and conclusions.
- `exploratory_analysis/`: plots, feature data, pair manifest, and supporting scripts.

Keep this structure intact so the pages can load their plots. Authorized local copies of the raw recordings belong in the ignored `audios/` folder for rerunning feature extraction. The historic filename `methdology_for_selecting_patients.html` is retained as renamed.

The source bundle contains controlled-access participant-level mPower data. Preserve the applicable Synapse access restrictions and confidentiality.

The extraction scripts now resolve inputs beside the script rather than from the old Downloads folder. `build_voice_results.py` is a legacy combined-page builder and writes `legacy_combined_preview.html`; it does not overwrite the maintained analysis pages. Rerunning feature extraction is separate from editing page content.
