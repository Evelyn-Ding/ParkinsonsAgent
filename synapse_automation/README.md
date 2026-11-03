# Synapse voice download tools

Downloads **only `audio_audio.m4a`** using an exported TSV and the official Synapse Python client. Countdown, motion, and other file columns are rejected. This is the reusable API downloader prepared during this project; the delivered sample batches were downloaded through the signed-in Chrome UI, not by running this authenticated API downloader. The browser click sequence is not a standalone `automate.py` file.

## Setup (macOS)

```sh
cd synapse_automation
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The downloader validates audio using macOS `afinfo`. Its Python authentication is separate from Chrome. Use your own authorized Synapse account. The interactive run can prompt for a personal access token using hidden input and does not save it. Alternatively, configure authentication through the official Synapse client. Never commit tokens, `.synapseConfig`, `.env`, or the virtual environment.

[Official Synapse authentication documentation](https://python-docs.synapse.org/en/stable/tutorials/authentication/)

## Download an exported selection

Export the desired rows as a TSV from the source Synapse table. For a longitudinal analysis, select the eligible paired rows before downloading, rather than dropping repeated healthCodes.

```sh
.venv/bin/python download_synapse.py /path/to/selected_voice_rows.tsv \
  --table syn5511444 \
  --output "$HOME/Downloads/mpower_voice_new_patient" \
  --plan
```

Remove `--plan` to authenticate and download. `--workers` can be 1–8 (default 3). You can also run `zsh "Download Other Table.command"` for interactive TSV/table/output prompts; `Download Voice.command` launches the same prompt rather than depending on one person's export filename.

Interrupted runs can be rerun: matching manifest checksums reuse completed files. A JSON download manifest and a TSV with local-file/status columns are written to the output directory. Invalid audio containers retain `.tmp`; the parser check is not a full voice-quality assessment. This downloader does not generate the project's custom HTML pages or identify pairs automatically.

## Rename existing audio

```sh
.venv/bin/python rename_tmp_to_m4a.py /path/to/audio_folder
.venv/bin/python rename_tmp_to_m4a.py /path/to/audio_folder --apply
```

Preview first. Renaming preserves audio bytes; it is not transcoding. Rerun the downloader after manual changes if you need to refresh its manifest.

## Historical batch organizer

`organize_batch2.py` and `README_organize_batch2.txt` describe the specific earlier 200-file batch. The organizer contains a fixed whitelist, organizes already-downloaded files, and is **not** a general-purpose downloader.

## How the paired-patient batch was obtained

1. SQL on `syn5511444` filtered to the before/after medication labels and grouped by `healthCode`, ordering by distinct label count and recording count.
2. The first 10 returned participants each had both labels. Their demographics were retrieved from `syn5511429` by exact healthCode lookup.
3. For the selected participant, 350 relevant voice rows were read in chronological order. After rows were matched locally to the most recent unused before row on the same displayed date with a positive gap of at most 180 minutes.
4. Only the 120 main audio files in the resulting 60 pairs were clicked through the signed-in Synapse browser UI. Missing downloads were retried, files were renamed without changing their bytes, and hashes and decoding were checked.
5. The exact selection, IDs, filenames, and hashes are in the data folder's `exploratory_analysis/pair_manifest.json`. SQL and the pairing procedure are documented in `methdology_for_selecting_patients.html`; acoustic extraction code is alongside the results.

No browser cookies, session tokens, or stored credentials are included. Synapse access terms and the researcher's approved intended data use still apply.
