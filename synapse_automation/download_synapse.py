#!/usr/bin/env python3
"""Download only audio_audio.m4a from a Synapse TSV. Verify and reuse completed files."""
import argparse
import asyncio
import csv
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


def is_audio(path):
    with path.open('rb') as stream:
        header = stream.read(32)
    if header[4:8] != b'ftyp':
        return False
    afinfo = shutil.which('afinfo')
    if afinfo:
        return subprocess.run([afinfo, str(path)], capture_output=True).returncode == 0
    return False  # Require an audio parser before declaring a .tmp file playable.


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def safe_name(value):
    return re.sub(r'[^A-Za-z0-9_.-]', '_', value)[:120]


def write_json(path, value):
    temp = path.with_suffix('.json.new')
    temp.write_text(json.dumps(value, indent=2) + '\n')
    temp.replace(path)


def load_rows(path):
    with path.open(newline='', encoding='utf-8-sig') as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        rows = list(reader)
        fields = reader.fieldnames or []
    if not fields or not rows:
        raise ValueError('The TSV must contain column headers and at least one row.')
    return fields, rows


def write_index(path, fields, rows, columns, records):
    added = [f'{column}__{kind}' for column in columns for kind in ('local_file', 'status')]
    if set(fields) & set(added):
        raise ValueError('Input already contains generated link columns. Use the original export.')
    temp = path.with_suffix('.tsv.new')
    with temp.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fields + added, delimiter='\t')
        writer.writeheader()
        for source in rows:
            row = dict(source)
            for column in columns:
                handle = source.get(column, '').strip()
                info = records.get(handle, {})
                row[f'{column}__local_file'] = Path(info['path']).as_uri() if info.get('path') else ''
                row[f'{column}__status'] = info.get('status', 'missing handle' if not handle else 'pending')
            writer.writerow(row)
    temp.replace(path)


async def download(args):
    fields, rows = load_rows(args.tsv)
    columns = args.columns or ['audio_audio.m4a']
    if columns != ['audio_audio.m4a']:
        raise ValueError('Only audio_audio.m4a downloads are allowed.')
    if 'audio_audio.m4a' not in fields:
        raise ValueError('This table has no audio_audio.m4a column; nothing will be downloaded.')
    handles = {}
    for row in rows:
        for column in columns:
            handle = row.get(column, '').strip()
            if handle:
                if not handle.isdigit():
                    raise ValueError(f'Non-numeric file handle in {column}.')
                handles.setdefault(handle, column)
    print(f'{len(rows)} rows, {len(handles)} unique files. Destination: {args.output}')
    if args.plan:
        return 0
    from synapseclient import Synapse
    from synapseclient.core.download.download_functions import download_by_file_handle
    syn = Synapse()
    # Let configured credentials work without exposing or copying them.
    token = os.environ.get('SYNAPSE_AUTH_TOKEN')
    if token:
        syn.login(authToken=token)
    else:
        try:
            syn.login(silent=True)
        except Exception:
            if not sys.stdin.isatty():
                raise RuntimeError('Sign in locally using the launcher or configure SYNAPSE_AUTH_TOKEN.') from None
            token = getpass.getpass('Synapse personal access token (hidden; not saved): ').strip()
            if not token:
                raise ValueError('No access token provided.')
            syn.login(authToken=token)
    # Check actual schema so numeric metadata can never be mistaken for files.
    schema = {c.name: c.columnType for c in syn.getColumns(args.table)}
    for column in columns:
        if schema.get(column) != 'FILEHANDLEID':
            raise ValueError(f'{column} is not a FILEHANDLEID column of {args.table}.')
    args.output.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output / f'{args.table}_downloads.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    records = manifest.setdefault('files', {})
    manifest['table'] = args.table
    gate = asyncio.Semaphore(args.workers)

    async def one(handle, column):
        async with gate:
            previous = records.get(handle, {})
            old_path = Path(previous['path']) if previous.get('path') else None
            if old_path and old_path.is_file() and previous.get('sha256') == digest(old_path):
                print(f'Reusing verified file {handle}')
                return
            suffix = Path(column).suffix.lower() or '.data'
            target = args.output / f'{handle}_{safe_name(column)}'
            if not Path(column).suffix:
                target = target.with_suffix('.data')
            part = args.output / f'.{handle}.partial'
            try:
                returned = await download_by_file_handle(
                    file_handle_id=handle, synapse_id=args.table,
                    entity_type='TableEntity', destination=str(part), synapse_client=syn,
                )
                actual = Path(returned) if returned else part
                if not actual.is_file() or actual.stat().st_size == 0:
                    raise RuntimeError('No nonempty file was downloaded.')
                status = 'downloaded'
                if suffix == '.m4a' and not is_audio(actual):
                    target = target.with_suffix('.tmp')
                    status = 'downloaded; audio validation failed, kept as tmp'
                if target.exists():
                    if digest(target) != digest(actual):
                        raise FileExistsError('Destination already exists with different contents; left untouched.')
                    actual.unlink()
                else:
                    # Hard link provides atomic no-overwrite behavior on the same volume.
                    os.link(actual, target)
                    actual.unlink()
                records[handle] = {'path': str(target), 'sha256': digest(target), 'status': status}
                print(f'{handle}: {status}')
            except Exception as exc:
                # Do not persist server messages, which may contain presigned URLs.
                records[handle] = {'status': f'failed: {type(exc).__name__}'}
                print(f'{handle}: failed ({type(exc).__name__}); rerun to retry')
            write_json(manifest_path, manifest)

    await asyncio.gather(*(one(handle, col) for handle, col in handles.items()))
    index = args.output / f'{args.tsv.stem}_local_links.tsv'
    write_index(index, fields, rows, columns, records)
    failed = sum(records.get(h, {}).get('status', '').startswith('failed') for h in handles)
    print(f'Linked table: {index}')
    print(f'Complete: {len(handles) - failed}/{len(handles)} downloaded; {failed} failed.')
    return 1 if failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tsv', type=lambda x: Path(x).expanduser().resolve())
    parser.add_argument('--table', required=True, help='Source table ID or URL')
    parser.add_argument('--columns', nargs='+', choices=['audio_audio.m4a'], help='Only audio_audio.m4a is permitted (the default)')
    parser.add_argument('--output', type=lambda x: Path(x).expanduser().resolve(), default=Path.home() / 'Downloads/mpower_voice_samples')
    parser.add_argument('--workers', type=int, choices=range(1, 9), default=3)
    parser.add_argument('--plan', action='store_true', help='Inspect TSV without authentication or downloading')
    args = parser.parse_args()
    match = re.search(r'\bsyn\d+\b', args.table)
    if not match:
        parser.error('A source table ID such as syn5713118 is required.')
    args.table = match.group()
    try:
        return asyncio.run(download(args))
    except KeyboardInterrupt:
        print('\nInterrupted. Rerun to resume.')
        return 130
    except Exception as exc:
        print(f'Cannot continue ({type(exc).__name__}). Check table/column names, credentials, and Synapse access.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
