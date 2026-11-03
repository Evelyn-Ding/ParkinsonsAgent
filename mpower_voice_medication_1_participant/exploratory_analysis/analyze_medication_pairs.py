#!/usr/bin/env python3
"""Descriptive within-person acoustic analysis. No significance tests."""
import argparse, collections, hashlib, json, os, subprocess, tempfile
from pathlib import Path
from datetime import datetime
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/mpower_matplotlib')
import numpy as np
import parselmouth
from scipy import signal
import matplotlib
matplotlib.use('Agg')
old_check=subprocess.check_output
def font_check(cmd,*a,**kw):
    if cmd and cmd[0] in ('system_profiler','fc-list'):raise OSError('Bundled fonts only')
    return old_check(cmd,*a,**kw)
subprocess.check_output=font_check
try:import matplotlib.pyplot as plt
finally:subprocess.check_output=old_check

FEATURES=[('pitch_hz','Median pitch','Hz'),('pitch_iqr_st','Pitch variability (IQR)','semitones'),('rms_dbfs','Recorded level','dBFS'),('hnr_db','Harmonic-to-noise ratio','dB'),('centroid_hz','Spectral centroid (0–8 kHz)','Hz'),('flatness','Spectral flatness (0–8 kHz)','ratio')]

def extract(samples,sr):
    x=np.asarray(samples,dtype=float)
    duration=len(x)/sr
    full_peak=float(np.max(np.abs(x)))
    clipping=float(np.mean(np.abs(x)>=.999))
    # Remove task onset/offset consistently, not according to medication state.
    if duration<=1:raise ValueError('Too short')
    x=x[int(.5*sr):-int(.5*sr)]
    sound=parselmouth.Sound(x,sampling_frequency=sr)
    pitch=sound.to_pitch_cc(time_step=.01,pitch_floor=60,pitch_ceiling=500)
    f0=pitch.selected_array['frequency'];voiced=f0[f0>0]
    out={'duration_s':duration,'analysis_duration_s':len(x)/sr,'sample_rate_hz':sr,'clipping_fraction':clipping,'peak':full_peak,'voiced_fraction':float(np.mean(f0>0)),'pitch_hz':float(np.median(voiced)) if len(voiced) else None,'pitch_iqr_st':float(np.diff(np.percentile(12*np.log2(voiced/100),[25,75]))[0]) if len(voiced) else None,'rms_dbfs':float(20*np.log10(max(np.sqrt(np.mean(x*x)),1e-12)))}
    out['pitch_boundary_fraction']=float(np.mean((voiced<66)|(voiced>450))) if len(voiced) else 1.
    out['pitch_jump_fraction']=float(np.mean(np.abs(np.diff(12*np.log2(voiced)))>6)) if len(voiced)>1 else 1.
    h=sound.to_harmonicity_cc(time_step=.01,minimum_pitch=60)
    hv=h.values.ravel();hv=hv[np.isfinite(hv)&(hv>-199)]
    out['hnr_db']=float(np.median(hv)) if len(hv) else None
    freq,t,z=signal.stft(x,fs=sr,nperseg=int(.025*sr),noverlap=int(.015*sr),boundary=None)
    band=(freq>0)&(freq<=8000);mag=np.abs(z[band]);power=mag**2
    energy=power.sum(axis=0);keep=energy>max(energy.max()*.001,1e-20)
    centroid=(freq[band,None]*mag).sum(axis=0)/np.maximum(mag.sum(axis=0),1e-20)
    flatness=np.exp(np.mean(np.log(np.maximum(power,1e-24)),axis=0))/np.maximum(np.mean(power,axis=0),1e-24)
    out['centroid_hz']=float(np.median(centroid[keep])) if keep.any() else None
    out['flatness']=float(np.median(flatness[keep])) if keep.any() else None
    out['low_energy_fraction']=float(np.mean(~keep))
    flags=[]
    if duration<3:flags.append('short')
    if out['rms_dbfs']<-40:flags.append('low_recorded_level')
    if clipping>=.001:flags.append('clipping')
    if out['voiced_fraction']<.5:flags.append('low_voicing')
    if out['pitch_boundary_fraction']>.1:flags.append('pitch_boundary')
    if out['pitch_jump_fraction']>.05:flags.append('pitch_jumps')
    out['flags']=flags
    return out

def summarize(pairs):
    stats={}
    for key,label,unit in FEATURES:
        valid=[p for p in pairs if p['before'].get(key) is not None and p['after'].get(key) is not None]
        b=np.array([p['before'][key] for p in valid]);a=np.array([p['after'][key] for p in valid]);d=a-b
        if not len(d):continue
        stats[key]={'label':label,'unit':unit,'n_pairs':len(d),'before_median':float(np.median(b)),'after_median':float(np.median(a)),'median_paired_change':float(np.median(d)),'change_q25':float(np.percentile(d,25)),'change_q75':float(np.percentile(d,75)),'mean_paired_change':float(np.mean(d)),'paired_dz':float(np.mean(d)/np.std(d,ddof=1)) if len(d)>1 and np.std(d,ddof=1)>0 else None,'increased':int(np.sum(d>0)),'decreased':int(np.sum(d<0)),'unchanged':int(np.sum(d==0))}
    return stats

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    root=Path.home()/'Downloads/mpower_voice_medication_1_participant'
    manifest=json.loads((root/'pair_manifest.json').read_text())
    # Sanity check the pitch estimator against a known tone before real data.
    synthetic=.1*np.sin(2*np.pi*150*np.arange(3*44100)/44100)
    assert abs(extract(synthetic,44100)['pitch_hz']-150)<1
    pairs=[]
    for i,p in enumerate(manifest['pairs'],1):
        row={'pair_id':p['pair_id'],'gap_minutes':p['gap_minutes'],'date':p['before']['createdOn_displayed'].split(' ')[0]}
        for role in ['before','after']:
            r=p[role];path=root/r['filename'];assert hashlib.sha256(path.read_bytes()).hexdigest()==r['sha256']
            with tempfile.TemporaryDirectory() as td:
                wav=Path(td)/'decoded.wav'
                subprocess.run(['/usr/bin/afconvert','-f','WAVE','-d','LEF32',str(path),str(wav)],check=True,capture_output=True)
                sound=parselmouth.Sound(str(wav));metrics=extract(sound.values.mean(axis=0),sound.sampling_frequency)
            row[role]={**r,**metrics}
        row['flags']=sorted(set(row['before']['flags']+row['after']['flags']))
        row['delta']={k:row['after'][k]-row['before'][k] if row['after'][k] is not None and row['before'][k] is not None else None for k,_,_ in FEATURES}
        row['pitch_change_semitones']=float(12*np.log2(row['after']['pitch_hz']/row['before']['pitch_hz'])) if row['after']['pitch_hz'] and row['before']['pitch_hz'] else None
        pairs.append(row)
        if i%10==0:print(f'Extracted {i}/60 pairs',flush=True)
    clean=[p for p in pairs if not p['flags']];short=[p for p in pairs if p['gap_minutes']<=120]
    summary={'all_3h':summarize(pairs),'within_2h':summarize(short),'no_quality_flags':summarize(clean),'counts':{'pairs':len(pairs),'recordings':len(pairs)*2,'pairs_with_flags':sum(bool(p['flags']) for p in pairs),'within_2h':len(short),'no_quality_flags':len(clean),'unique_hashes':len({p[r]['sha256'] for p in pairs for r in ['before','after']})},'quality_flags':dict(collections.Counter(f for p in pairs for r in ['before','after'] for f in p[r]['flags'])),'median_pitch_change_semitones':float(np.median([p['pitch_change_semitones'] for p in pairs if p['pitch_change_semitones'] is not None]))}
    # Period summaries are descriptive checks for change over the study.
    summary['by_month']={month:summarize([p for p in pairs if p['date'].startswith(month)]) for month in sorted({p['date'][:7] for p in pairs})}
    methods={'analysis':'Descriptive paired changes only, after minus before; no tests, p-values, confidence intervals, or causal estimates. Paired dz is mean change divided by SD of changes, descriptive within this participant.','segment':'Exclude first and last 0.5 seconds of every recording. No medication-dependent trimming or amplitude normalization. No manual vowel segmentation.','pitch':'Praat raw cross-correlation, 60–500 Hz, 10 ms step; median F0 and IQR in semitones over detected voiced frames. Pitch can include octave errors.','hnr':'Praat cross-correlation harmonicity, minimum pitch 60 Hz, 10 ms step; median defined values.','level':'RMS of cropped audio in dBFS, not calibrated physical loudness.','spectrum':'25 ms Hann STFT, about 10 ms hop, positive frequencies up to 8 kHz. Exclude frames with band energy below 0.1% of maximum. Centroid uses magnitude weights; flatness uses power geometric/arithmetic mean. Median across retained frames.','quality':'Heuristic review flags: duration <3s; level <-40dBFS; clipping >=0.1%; voicing <50%; >10% pitch near boundaries; >5% successive voiced-pitch jumps >6 semitones. Flags are not validated clinical exclusions.','pairing':manifest['rule'],'patient':'Self-reported professional PD diagnosis true, diagnosis year 2005, medication-start year 2005, onset year 2003, age 55 at 2015 survey, female, DBS true. Demographics lookup syn5511429; self-report, no independent confirmation.','limitations':'One selected participant with DBS; repeated correlated days, self-selected medication timing, time-of-day confounding, possible recording distance/gain/effort/background-noise differences. No dose timing, dose amount, DBS state, or severity ground truth. All pairs retained; flagged-pair and <=2h summaries supplied.','references':['https://praat.org/manual/pitch_analysis_by_raw_cross-correlation.html','https://praat.org/manual/Voice.html']}
    (args.output/'paired_voice_features.json').write_text(json.dumps({'methods':methods,'summary':summary,'pairs':pairs},indent=2,allow_nan=False)+'\n')
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,3,figsize=(15,9),constrained_layout=True)
    for ax,(key,label,unit) in zip(axes.flat,FEATURES):
        valid=[p for p in pairs if p['delta'][key] is not None];s=summary['all_3h'][key]
        for p in valid:
            color='#c17b26' if p['flags'] else '#6787a3'
            ax.plot([0,1],[p['before'][key],p['after'][key]],color=color,alpha=.28,lw=.8)
            ax.scatter([0,1],[p['before'][key],p['after'][key]],color=color,alpha=.45,s=12,zorder=2)
        b=[p['before'][key] for p in valid];a=[p['after'][key] for p in valid]
        ax.scatter([0,1],[np.median(b),np.median(a)],color=['#173f5f','#b33e3e'],s=65,zorder=4)
        ax.set_xticks([0,1],['Before','After']);ax.set_xlim(-.2,1.2);ax.set_ylabel(unit);ax.set_title(label,weight='bold')
        fmt='.4f' if key=='flatness' else '.2f'
        ax.text(.03,.98,f"Median paired Δ = {format(s['median_paired_change'],fmt)} {unit}\nAfter higher: {s['increased']}/{s['n_pairs']}",transform=ax.transAxes,va='top',fontsize=9,bbox={'facecolor':'white','alpha':.85,'edgecolor':'none'})
        ax.grid(axis='y',alpha=.15)
    fig.suptitle('One participant · 60 same-day before/after medication pairs',fontsize=17,weight='bold')
    fig.supxlabel('Each faint line connects one pair; orange = quality review flag; large dots = marginal medians.\nDifferences are acoustic associations, not proven treatment effects or clinical severity.',fontsize=10)
    fig.savefig(args.output/'paired_voice_summary.png',dpi=170)
    plt.close(fig)
    print(json.dumps(summary,indent=2),flush=True)

if __name__=='__main__':main()
