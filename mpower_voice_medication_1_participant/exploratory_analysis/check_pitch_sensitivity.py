from pathlib import Path
import json, subprocess, tempfile
import numpy as np
import parselmouth
root=Path.home()/'Downloads/mpower_voice_medication_1_participant'
out=Path('/private/tmp/mpower_patient_analysis')
d=json.loads((out/'paired_voice_features.json').read_text())
for i,p in enumerate(d['pairs'],1):
    for role in ['before','after']:
        r=p[role]
        with tempfile.TemporaryDirectory() as td:
            wav=Path(td)/'a.wav';subprocess.run(['/usr/bin/afconvert','-f','WAVE','-d','LEF32',str(root/r['filename']),str(wav)],check=True,capture_output=True)
            s=parselmouth.Sound(str(wav));x=s.values.mean(axis=0);sr=s.sampling_frequency;x=x[int(.5*sr):-int(.5*sr)]
            pitch=parselmouth.Sound(x,sampling_frequency=sr).to_pitch_cc(time_step=.01,pitch_floor=90,pitch_ceiling=500)
            f=pitch.selected_array['frequency'];v=f[f>0]
            r['pitch_floor90_hz']=float(np.median(v)) if len(v) else None
    if i%20==0:print(f'Pitch sensitivity {i}/60',flush=True)
result={}
for group,ps in [('all_3h',d['pairs']),('within_2h',[p for p in d['pairs'] if p['gap_minutes']<=120]),('no_quality_flags',[p for p in d['pairs'] if not p['flags']])]:
    delta=np.array([p['after']['pitch_floor90_hz']-p['before']['pitch_floor90_hz'] for p in ps if p['after']['pitch_floor90_hz'] and p['before']['pitch_floor90_hz']])
    result[group]={'n':len(delta),'median_paired_change_hz':float(np.median(delta)),'increased':int(np.sum(delta>0))}
d['summary']['pitch_floor90_sensitivity']=result
d['methods']['pitch_sensitivity']='Repeat median pitch with floor 90 Hz (ceiling 500 Hz), otherwise same algorithm and crop. This can suppress genuine low F0/subharmonics as well as octave errors; it is a sensitivity check, not a corrected ground truth.'
(out/'paired_voice_features.json').write_text(json.dumps(d,indent=2,allow_nan=False)+'\n')
print(json.dumps(result),flush=True)
