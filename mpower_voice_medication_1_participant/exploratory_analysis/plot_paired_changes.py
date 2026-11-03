from pathlib import Path
import json, os, subprocess
os.environ.setdefault('MPLCONFIGDIR','/private/tmp/mpower_matplotlib')
import numpy as np
import matplotlib
matplotlib.use('Agg')
old=subprocess.check_output
def fonts(cmd,*a,**kw):
    if cmd and cmd[0] in ('system_profiler','fc-list'):raise OSError('Use bundled fonts')
    return old(cmd,*a,**kw)
subprocess.check_output=fonts
try:import matplotlib.pyplot as plt
finally:subprocess.check_output=old

root=Path('/Users/evelyn/Downloads/mpower_voice_medication_1_participant/exploratory_analysis')
d=json.loads((root/'paired_voice_features.json').read_text())
features=[('pitch_hz','Estimated pitch','Hz'),('pitch_iqr_st','Pitch variability','semitones'),('rms_dbfs','Recorded level','dB'),('hnr_db','Harmonic-to-noise ratio','dB'),('centroid_hz','Spectral centroid','Hz'),('flatness','Spectral flatness','ratio')]
plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
fig,axes=plt.subplots(2,3,figsize=(14,8.5),constrained_layout=True)
for ax,(key,title,unit) in zip(axes.flat,features):
    values=np.array([p['delta'][key] for p in d['pairs'] if p['delta'][key] is not None])
    median=float(np.median(values));lo,hi=np.percentile(values,[25,75])
    ax.hist(values,bins=12,color='#6a91b0',edgecolor='white',linewidth=1)
    ax.axvspan(lo,hi,color='#d97b35',alpha=.12,label='Middle 50% of changes')
    ax.axvline(0,color='#263747',ls='--',lw=1.3,label='No change')
    ax.axvline(median,color='#b34a15',lw=2.3,label='Median change')
    # Rug marks show every pair, including values at the distribution tails.
    ax.plot(values,np.full(len(values),-.035),'|',transform=ax.get_xaxis_transform(),color='#4b657a',alpha=.65,markersize=7,clip_on=False)
    ax.set_title(title,weight='bold',pad=10)
    ax.set_xlabel(f'After − before ({unit})',labelpad=12)
    ax.set_ylabel('Number of pairs')
    ax.yaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    ax.grid(axis='y',alpha=.15)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(nbins=5))
    ax.tick_params(axis='x',labelsize=9)
    fmt='.4f' if key=='flatness' else '.2f'
    ax.text(.98,.95,f'Median: {median:+{fmt}} {unit}\nHigher after: {int(np.sum(values>0))}/{len(values)}',transform=ax.transAxes,ha='right',va='top',fontsize=10,bbox={'facecolor':'white','alpha':.9,'edgecolor':'none'})
handles,labels=axes.flat[0].get_legend_handles_labels()
# Legend is written in the footer to leave room for the panel axes.
fig.suptitle('How did the voice measurements change after medication?\nOne participant · 60 same-day pairs · positive = higher after',fontsize=16,weight='bold')
fig.supxlabel('Dashed line = no change · orange line = median · shading = middle 50% of observed changes (not uncertainty).\nAll 60 pairs retained, including quality flags. Recorded level is uncalibrated; pitch is tracker-dependent. Associations, not clinical improvement.',fontsize=10)
fig.savefig('/private/tmp/paired_change_distributions.png',dpi=170)
plt.close(fig)
print('Saved paired-change distribution figure')
