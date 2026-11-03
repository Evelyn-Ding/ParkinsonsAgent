organize_batch2.py

Purpose
- Organizes the 200 main voice recordings selected from Synapse table syn5511444.
- Selection: first 200 rows ordered by ROW_ID ascending, main audio_audio.m4a only.
- Looks for the expected recordings directly inside your Mac's Downloads folder.
- Checks the file container and uses macOS afinfo to confirm each is readable audio.
- Reports how many expected files are available and lists any missing files.
- With --apply, organizes the recordings into Downloads/mpower_voice_samples_batch2.
- Changes the extension to .m4a without converting or re-encoding the audio.
- Moves newly downloaded recordings; copies the first recording because that original predated this batch.
- Keeps existing destination files only when their SHA-256 checksums match.
- Writes manifest.json with the source query, selection row, filenames, sizes, and checksums.
- Confirms the destination contains exactly 200 .m4a recordings.

This script does NOT download files, log into Synapse, download countdown audio,
create a spreadsheet, attach diagnosis labels, or train a model. The recordings
were downloaded separately using Chrome before this script organized them.

Usage
Preview the files still waiting in Downloads (does not move files):
  python3 ~/Downloads/synapse_automation/organize_batch2.py

Organize the batch after all expected downloads are available:
  python3 ~/Downloads/synapse_automation/organize_batch2.py --apply

Requirements and limitations
- Python 3 and macOS with /usr/bin/afinfo.
- This is specific to this batch: its 200 expected filename prefixes are saved
  in the script. It does not automatically select a different or updated batch.
- It checks Downloads itself, not files already moved into the batch folder.
  Since this batch has already been organized, running the preview again may
  report missing source files. That does not mean the organized recordings
  were lost. This script is not a resume/check-only tool for the finished batch.
- The destination folder name is written into the script. If you rename that
  folder, update the script before using it again.
- Audio-container validation confirms readability, not recording quality or
  whether the participant correctly performed the voice task.

Current result
The completed batch contains 200 validated main recordings in
Downloads/mpower_voice_samples_batch2, plus manifest.json.
