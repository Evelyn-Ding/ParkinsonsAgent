#!/usr/bin/env python3
"""Rename completed .tmp audio files without conversion or overwriting existing files."""
import argparse
import os
from pathlib import Path
from download_synapse import is_audio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', nargs='?', type=Path, default=Path.home() / 'Downloads/mpower_voice_samples')
    parser.add_argument('--apply', action='store_true', help='Perform renames; otherwise preview only')
    args = parser.parse_args()
    if not args.folder.is_dir():
        parser.error('Folder does not exist.')
    count = 0
    for source in sorted(args.folder.rglob('*.tmp')):
        target = source.with_suffix('.m4a')
        if target.exists() or not is_audio(source):
            print(f'Skipped: {source.name} (destination exists or audio validation failed)')
            continue
        print(f'{"Renaming" if args.apply else "Would rename"}: {source.name} -> {target.name}')
        if args.apply:
            os.link(source, target)
            source.unlink()
        count += 1
    print(f'{count} file(s) {"renamed" if args.apply else "eligible; add --apply to rename"}.')


if __name__ == '__main__':
    main()
