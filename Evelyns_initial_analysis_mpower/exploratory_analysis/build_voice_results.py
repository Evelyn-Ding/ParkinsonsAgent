"""Legacy combined viewer; outputs a separate preview without replacing the three maintained pages."""
from pathlib import Path
import html, json
p=Path(__file__).resolve().parent
d=json.loads((p/'paired_voice_features.json').read_text());s=d['summary'];rows=[]
for key,v in s['all_3h'].items():
    f=lambda x:format(x,'.4f' if key=='flatness' else '.2f')
    short=s['within_2h'].get(key,{});clean=s['no_quality_flags'].get(key,{})
    rows.append('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in [v['label'],v['unit'],f(v['before_median']),f(v['after_median']),f(v['median_paired_change']),f(v['change_q25'])+' to '+f(v['change_q75']),str(v['increased'])+'/'+str(v['n_pairs']),f(v['paired_dz']) if v['paired_dz'] is not None else '—',f(short['median_paired_change']) if short else '—',f(clean['median_paired_change']) if clean else '—'])+'</tr>')
pairrows=[]
for r in d['pairs']:
    values=[r['pair_id'],r['date'],r['gap_minutes'],', '.join(r['flags']) or 'None']
    cells=''.join('<td>'+html.escape(str(x))+'</td>' for x in values)
    for role in ['before','after']:
        a=r[role]
        cells+='<td><audio controls preload="none" aria-label="'+r['pair_id']+' '+role+'" src="'+a['filename']+'"></audio></td>'
    pairrows.append('<tr>'+cells+'</tr>')
methods=''.join('<dt>'+html.escape(k)+'</dt><dd>'+html.escape(v if isinstance(v,str) else ' '.join(v))+'</dd>' for k,v in d['methods'].items())
page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>mPower paired voice analysis</title><style>body{font:16px/1.5 system-ui;color:#203043;margin:32px auto;padding:0 24px;max-width:1450px}h1,h2{line-height:1.2}img{width:100%;height:auto}table{border-collapse:collapse;font-size:13px}th,td{padding:10px;border:1px solid #ddd;text-align:left}th{background:#f0f4f7}audio{width:235px;height:36px}.scroll{overflow:auto}.note{background:#f0f4f7;padding:16px;border-radius:8px}dt{font-weight:700;margin-top:12px}dd{margin-left:0}.metrics{display:flex;gap:18px;flex-wrap:wrap}.metrics p{padding:12px;background:#f0f4f7;border-radius:8px}</style><h1>Before/after medication: exploratory voice analysis</h1><p>Participant cdb18d7b… · 27 March–9 September 2015 · descriptive comparisons only</p>'''
c=s['counts'];page+='<div class="metrics"><p><b>60</b> pairs / 120 recordings</p><p><b>'+str(c['within_2h'])+'</b> pairs within 2 hours</p><p><b>'+str(c['pairs_with_flags'])+'</b> pairs flagged for audio review</p></div>'
page+='<p class="note">Each pair is the same participant, same displayed calendar day, before then after within 3 hours. These are self-reported medication states, not verified same-dose comparisons. Reported DBS is true. There are no significance tests or clinical severity estimates.</p><img src="paired_voice_summary.png" alt="Six panels connecting before and after acoustic measurements for all 60 pairs"><h2>Descriptive changes</h2><p>Δ means after minus before. Median paired change differs from subtracting the two marginal medians. Change IQR describes variation across observed pairs, not uncertainty. Paired dz = mean change / standard deviation of changes; it is descriptive and does not treat 60 days as 60 independent patients.</p><div class="scroll"><table><tr><th>Feature</th><th>Unit</th><th>Before median</th><th>After median</th><th>Median paired Δ</th><th>Paired Δ IQR</th><th>After higher</th><th>Paired dz</th><th>≤2h median Δ</th><th>No-flags median Δ</th></tr>'+''.join(rows)+'</table></div><p>The no-flags subset has '+str(c['no_quality_flags'])+' pairs. Quality flags are heuristic prompts for listening; all 60 pairs remain in the main summary. Pitch is fundamental frequency; spectral centroid summarizes frequency distribution and is not another pitch estimate. RMS level is recorded digital amplitude, not calibrated physical loudness.</p><h2>Listen and inspect quality flags</h2><div class="scroll"><table><tr><th>Pair</th><th>Date</th><th>Gap (min)</th><th>Flags</th><th>Before</th><th>After</th></tr>'+''.join(pairrows)+'</table></div><details><summary>Methods, provenance, and limitations</summary><dl>'+methods+'</dl></details><p><a href="paired_voice_features.json">Full features, paired changes, month summaries, and methods (JSON)</a></p><script>document.addEventListener("play",e=>{if(e.target.tagName==="AUDIO")document.querySelectorAll("audio").forEach(a=>{if(a!==e.target)a.pause()})},true)</script></html>'
(p/'legacy_combined_preview.html').write_text(page)
(p/'METHODS.txt').write_text('\n\n'.join(k+': '+(v if isinstance(v,str) else '\n'.join(v)) for k,v in d['methods'].items())+'\n')
print('Results viewer generated')
