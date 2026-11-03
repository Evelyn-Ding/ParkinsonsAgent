#!/bin/zsh
cd "${0:A:h}" || exit 1
print 'Paste the path to an exported Synapse TSV (without quotation marks):'
IFS= read -r export_path
print 'Paste the source Synapse table URL or ID:'
IFS= read -r table_id
print 'Only audio_audio.m4a will be downloaded. Tables without it will be skipped.'
print 'Enter the destination folder path (blank = Downloads/mpower_voice_samples):'
IFS= read -r output_path
output_path=${output_path:-$HOME/Downloads/mpower_voice_samples}
if [[ -z "$export_path" || -z "$table_id" ]]; then
  print 'A TSV path and source table are required.'
else
  ./.venv/bin/python download_synapse.py "$export_path" --table "$table_id" --columns audio_audio.m4a --output "$output_path"
fi
print '\nPress Return to close.'
read
