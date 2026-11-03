from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

prefixes='''98b7d4d1 6d4a0185 8a3d494e 1e99a08d 5999cc83 dcd6ac3e 981c4e7a 71d0e099 e96f9762 3cfd2533 ce5c7b06 37d321db 5ee137eb 63420b42 1b7ec1dc fc1ff713 491b2e7f f0f56336 585c7aa0 651091d5 e579230a d5aff92b d200f37f d9148cb8 e1cbe5bb d3157cce 2b38b7bb 61496d40 069c54af 45ac6bb3 98b1e342 da2d92a6 504ca027 4d609256 6e853b29 ce2fed38 f3448e83 27f891c5 e89d4f48 9b4865c1 4330d882 ebb358e0 9314afcc adb06351 46611c5f b4abbea1 885a1565 02d03a59 e25ec27e 41706fd9 57bfce14 5efa00af b52bac55 804c5c98 db2e43c5 d9f9dee9 1dd3279f 4dde4022 6a4f64d4 64439fed 8cd601dc 07993352 9616e01b ae127b6a 1304d81a 6b40fd8d faae7058 6a4627eb 449eb8b2 b908e3e6 9cebaf20 c914c519 c10f365f 923c9bea aac8d114 9afb7fc3 4f2aae21 7be0ce71 e6abbdc7 82cbb4db ce127849 9fc5f7a1 bca29b9e 2c6951fd dec22509 9bea2294 8ae03bb5 5fe5754b 57f1fae9 99523f26 3bb3942b 904c3073 11c6b7ad 12968796 73fa237e 1fbb8c08 d13867ac f3639292 fb67cf8a f643de29 135b9383 6d7e2433 7ddc066b acde50f2 8dcf7607 07dbaa11 05e3213c 2094e0ab b5bd70d1 3afa39df dd95e3c6 37ae94e7 6944d681 003b440f 19366c86 ff68a6c3 bd08c5c0 dec46a8b 1f0f72ef 2151b896 5c563633 99d50de4 26b88b4d 6aeacc7c 019cdfb3 4a90c21b d9fa1a1c a9945f3c cfd79617 01ce4dcf af62258a a94eb94d c02ec8f9 ec402c08 0b1956f2 7b5d3c8e 8b45b01e 22917535 012578cc 398b4e38 8e2ec3d7 76c38384 b6674400 e85dd93f 9a68a170 d3e0e9f7 cbc47ca1 1e7d1b48 49739957 2a338f0c 5cbe00b7 a31ac93e 89b9d439 669daf69 a4b8cabd 73711a77 39501f09 47b85547 82ea9a3d ef5ecfbc e4b61fc2 78a68cda f89bdfb6 6163e078 e2762f48 0de76f31 8bb083c2 4a0df0eb fb51e70c c9ee89cb cd637af9 20834a0d 212cf457 70cbb9e0 4f3ab448 6cca0c77 8e8a8b29 f4fa48af 4101aaca 1b85a80a 75dd911d 7413bd2c d40470f9 226df4b7 83bd2410 f2f17a6a 33ee0122 5e2ab0cb f852f1dc 39e9b130 2ae3194e 9391e417 630a2086 36854795 74baef3e 461963a8 d95ad2f9 a8b7b927 446f4a5e 897b3f3e'''.split()
assert len(prefixes)==len(set(prefixes))==200
d=Path.home()/'Downloads'
out=d/'mpower_voice_samples_batch2'
def valid(path):
    if not path.is_file() or path.suffix not in ('.tmp','.m4a'):
        return False
    with path.open('rb') as stream:
        head=stream.read(12)
    return head[4:8]==b'ftyp' and subprocess.run(['/usr/bin/afinfo',str(path)],capture_output=True).returncode==0
sources=[]
missing=[]
for i,prefix in enumerate(prefixes,1):
    candidates=sorted(d.glob(f'audio_audio.m4a-{prefix}*'),key=lambda p:p.stat().st_mtime,reverse=True)
    candidates=[p for p in candidates if valid(p)]
    if not candidates:
        missing.append({'row':i,'prefix':prefix})
    else:
        sources.append((i,candidates[0]))
print(json.dumps({'expected':200,'available':len(sources),'missing':missing},indent=2))
if '--apply' not in sys.argv or missing:
    sys.exit(1 if missing else 0)
out.mkdir(exist_ok=True)
manifest={'table':'syn5511444','query':'SELECT * FROM syn5511444 ORDER BY ROW_ID ASC LIMIT 200','column':'audio_audio.m4a','files':[]}
for i,source in sources:
    name=source.name
    stem=name.rsplit('.',1)[0]
    if stem.endswith(' (1)'):
        stem=stem[:-4]
    target=out/(stem+'.m4a')
    original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    if target.exists():
        assert hashlib.sha256(target.read_bytes()).hexdigest()==original_hash
    elif i==1:
        # This file predates this run. Preserve the user's existing original.
        shutil.copyfile(source,target)
    else:
        source.rename(target)
    assert valid(target)
    manifest['files'].append({'selection_row':i,'browser_filename':name,'filename':target.name,'sha256':original_hash,'bytes':target.stat().st_size})
(out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
assert len(list(out.glob('*.m4a')))==200
print('Verified and organized 200 recordings. Main audio only. No extra download copies created.')
