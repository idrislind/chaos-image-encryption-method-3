"""Merge prior summary CSV(s) and new summary CSV(s), and plot selected means.
No recomputation of prior metrics; check protocols before making comparisons.
"""
import argparse,csv,math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
p=argparse.ArgumentParser(); p.add_argument('--inputs',nargs='+',required=True); p.add_argument('--out-dir',required=True); a=p.parse_args(); out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True)
fields=['method','dataset','crypto','metric','n','mean','median','std','min','p25','p75','p95','max']; rows={}
for file in a.inputs:
    with open(file,newline='',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if not set(fields).issubset(row): raise ValueError(f'Invalid summary schema: {file}')
            k=tuple(row[x] for x in fields[:4]); item={x:row[x] for x in fields}
            if k in rows and rows[k]!=item: raise ValueError(f'Conflicting duplicate summary: {k}')
            rows[k]=item
with (out/'comparison_summary.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows[k] for k in sorted(rows))
for metric in ('entropy_encrypted','npcr_percent','uaci_percent','image_encrypt_ms','image_decrypt_ms','encrypt_throughput_mib_s','decrypt_throughput_mib_s'):
    for dataset in sorted({k[1] for k in rows}):
        selected=[r for k,r in sorted(rows.items()) if k[1]==dataset and k[3]==metric and r['mean'] and math.isfinite(float(r['mean']))]
        if not selected: continue
        fig,ax=plt.subplots(figsize=(8,4)); ax.bar([r['method']+' / '+r['crypto'] for r in selected],[float(r['mean']) for r in selected]); ax.set_title(dataset+' — '+metric); ax.tick_params(axis='x',rotation=30); fig.tight_layout(); fig.savefig(out/f'{dataset}_{metric}.png',dpi=150); plt.close(fig)
print(f'Wrote {len(rows)} summary rows. Compare only matched dataset, metric protocol, and hardware.')
