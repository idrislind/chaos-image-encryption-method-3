import csv, json, os, platform, sys, time, threading, hashlib
from pathlib import Path
from collections import defaultdict
from importlib.metadata import version
import numpy as np
import psutil
from .crypto import generate,create_session,recover_session
from .core import transform,encrypt,decrypt,VERSION
from .image_io import read,write
from .metrics import entropy,correlations,differential,quality
from .attacks import cases

EXT={'.png','.jpg','.jpeg','.bmp','.tif','.tiff','.ppm','.pgm','.avif','.webp'}

def timed(fn):
    p=psutil.Process(); start=p.memory_info().rss; peak=[start]; stop=threading.Event()
    def sample():
        while not stop.wait(.005): peak[0]=max(peak[0],p.memory_info().rss)
    thread=threading.Thread(target=sample,daemon=True); thread.start(); t=time.perf_counter()
    try: result=fn(); elapsed=(time.perf_counter()-t)*1000; peak[0]=max(peak[0],p.memory_info().rss)
    finally: stop.set(); thread.join()
    return result,elapsed,(peak[0]-start)/2**20

def append(path,row):
    exists=path.exists() and path.stat().st_size>0
    with path.open('a',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(row));
        if not exists: w.writeheader()
        w.writerow(row); f.flush(); os.fsync(f.fileno())

def summarize(path,out):
    groups=defaultdict(list)
    with path.open(newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            for name,val in row.items():
                if name in ('repeat','image_bytes','height','width','channels','pixel_equal','seed'): continue
                try: v=float(val)
                except (ValueError,TypeError): continue
                if not np.isnan(v): groups[(row['method'],row['dataset'],row['crypto'],name)].append(v)
    fields=['method','dataset','crypto','metric','n','mean','median','std','min','p25','p75','p95','max']
    with out.open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f); w.writerow(fields)
        for k,vals in sorted(groups.items()):
            a=np.array(vals); finite=a[np.isfinite(a)]
            # Nearest-rank for mixed infinities; ordinary linear percentile otherwise.
            if np.isfinite(a).all(): q=np.percentile(a,[25,50,75,95]); std=a.std(); mean=a.mean()
            else: q=np.percentile(a,[25,50,75,95],method='nearest'); std=float('nan'); mean=float('inf') if np.isposinf(a).any() else float('-inf')
            w.writerow([*k,len(a),mean,q[1],std,a.min(),q[0],q[2],q[3],a.max()])

def rng_for(seed,identity):
    return np.random.default_rng(int.from_bytes(hashlib.sha256(f'{seed}/{identity}'.encode()).digest()[:8],'big'))

def run(args):
    root=Path(args.dataset_dir).resolve(); out=Path(args.out_dir); out.mkdir(parents=True,exist_ok=True)
    if not root.is_dir(): raise ValueError(f'Dataset directory not found: {root}')
    if args.repeat<1 or args.trials<1 or args.limit<0 or args.robustness_limit<0: raise ValueError('repeat/trials must be positive; limits nonnegative')
    paths=sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() in EXT)
    if args.limit: paths=paths[:args.limit]
    if not paths: raise ValueError('No supported images found')
    modes=['rsa','ecc'] if args.crypto=='both' else [args.crypto]
    # Record manifest and configuration: resume refuses changed settings/inputs.
    manifest=[dict(path=p.relative_to(root).as_posix(),size=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in paths]
    config=dict(version=VERSION,dataset=args.dataset,crypto=modes,repeat=args.repeat,trials=args.trials,seed=args.seed,robustness=args.robustness,robustness_limit=args.robustness_limit,save_images=args.save_images,manifest=manifest,python=sys.version,platform=platform.platform(),machine=platform.machine(),cpu=platform.processor(),logical_cpus=os.cpu_count(),ram_gib=psutil.virtual_memory().total/2**30,packages={p:version(p) for p in ('numpy','numba','cryptography','Pillow','scikit-image','psutil')})
    cfg=out/'run_config.json'; raw=out/'benchmark_metrics.csv'; diff=out/'differential_trials.csv'; robust=out/'robustness_metrics.csv'
    if cfg.exists():
        if not args.resume: raise ValueError('Output already used; use --resume or another output directory')
        if json.loads(cfg.read_text())!=config: raise ValueError('Resume configuration or dataset changed')
    else:
        if any(p.exists() for p in (raw,diff,robust)): raise ValueError('Existing CSV without config; use new output directory')
        cfg.write_text(json.dumps(config,indent=2),encoding='utf-8')
    # Atomic per-case JSON commits allow crash-safe resume; CSVs rebuilt from commits.
    commits=out/'checkpoints'; commits.mkdir(exist_ok=True)
    keys={m:generate(m) for m in modes}
    warm=np.arange(64,dtype=np.uint8).reshape(8,8); wk=b'W'*32; wn=b'N'*16
    transform(transform(warm,wk,wn),wk,wn,True)  # exclude JIT compilation from timed region
    total=len(paths)*len(modes)*args.repeat; count=0; errors=0
    for index,p in enumerate(paths):
        rel=p.relative_to(root).as_posix()
        for mode in modes:
            for rep in range(args.repeat):
                count+=1; identity=f'{rel}/{mode}/{rep}'; caseid=hashlib.sha256(identity.encode()).hexdigest(); checkpoint=commits/(caseid+'.json')
                if checkpoint.exists(): print(f'[{count}/{total}] skip {identity}',flush=True); continue
                try:
                    a=read(p); rng=rng_for(args.seed,identity); private=keys[mode]; nonce=os.urandom(16)
                    (key,wrapped),sc,_=timed(lambda:create_session(mode,private.public_key(),nonce))
                    c,enc,em=timed(lambda:transform(a,key,nonce))
                    recovered,sr,_=timed(lambda:recover_session(mode,private,nonce,wrapped))
                    d,dec,dm=timed(lambda:transform(c,recovered,nonce,True))
                    q=quality(a,d)
                    if not q['pixel_equal']: raise RuntimeError('Lossless roundtrip failed')
                    ident=dict(method='method_3',dataset=args.dataset,crypto=mode,image=rel,repeat=rep)
                    details=[]; keydetails=[]
                    for trial in range(args.trials):
                        pos=int(rng.integers(a.size)); bit=int(rng.integers(8)); changed=a.copy(); changed.flat[pos]^=1<<bit
                        n,u=differential(c,transform(changed,key,nonce)); details.append(dict(**ident,kind='plaintext',trial=trial,position=pos,bit=bit,npcr_percent=n,uaci_percent=u))
                        pos=int(rng.integers(256)); changed_key=bytearray(key); changed_key[pos//8]^=1<<(pos%8)
                        n,u=differential(c,transform(a,bytes(changed_key),nonce)); keydetails.append(dict(**ident,kind='key',trial=trial,position=pos//8,bit=pos%8,npcr_percent=n,uaci_percent=u))
                    cor=correlations(c); mib=a.nbytes/2**20
                    row=dict(**ident,height=a.shape[0],width=a.shape[1],channels=a.size//(a.shape[0]*a.shape[1]),image_bytes=a.nbytes,entropy_original=entropy(a),entropy_encrypted=entropy(c),npcr_percent=float(np.mean([x['npcr_percent'] for x in details])),uaci_percent=float(np.mean([x['uaci_percent'] for x in details])),key_npcr_percent=float(np.mean([x['npcr_percent'] for x in keydetails])),key_uaci_percent=float(np.mean([x['uaci_percent'] for x in keydetails])),corr_h_encrypted=cor['h'],corr_v_encrypted=cor['v'],corr_d_encrypted=cor['d'],**q,session_create_ms=sc,session_recover_ms=sr,image_encrypt_ms=enc,image_decrypt_ms=dec,total_encrypt_ms=sc+enc,total_decrypt_ms=sr+dec,encrypt_throughput_mib_s=mib/(enc/1000),decrypt_throughput_mib_s=mib/(dec/1000),encrypt_peak_rss_delta_mib=em,decrypt_peak_rss_delta_mib=dm,asymmetric_overhead_bytes=len(wrapped))
                    attacked=[]
                    if args.robustness and (not args.robustness_limit or index<args.robustness_limit):
                        for attack,damaged in cases(c,rng):
                            result=transform(damaged,key,nonce,True) # intentionally bypass authentication, research only
                            n,u=differential(c,damaged); attacked.append(dict(**ident,attack=attack,cipher_npcr_percent=n,cipher_uaci_percent=u,**quality(a,result)))
                    if args.save_images:
                        dest=out/'images'/caseid; write(dest/'original.png',a); write(dest/'encrypted.png',c); write(dest/'decrypted.png',d)
                    bundle=dict(row=row,differential=details+keydetails,robustness=attacked); tmp=checkpoint.with_suffix('.tmp'); tmp.write_text(json.dumps(bundle),encoding='utf-8'); tmp.replace(checkpoint)
                    # Live CSV output; reconstructed from checkpoints at end, including resumed runs.
                    append(raw,row)
                    for item in bundle['differential']: append(diff,item)
                    for item in attacked: append(robust,item)
                    print(f'[{count}/{total}] {identity} | {enc:.1f} ms | NPCR {row["npcr_percent"]:.3f}% | OK',flush=True)
                except Exception as exc:
                    errors+=1; append(out/'errors.csv',dict(image=rel,crypto=mode,repeat=rep,error=repr(exc))); print(f'[{count}/{total}] ERROR {identity}: {exc}',flush=True)
    for p in (raw,diff,robust): p.unlink(missing_ok=True)
    for cp in sorted(commits.glob('*.json')):
        b=json.loads(cp.read_text()); append(raw,b['row'])
        for row in b['differential']: append(diff,row)
        for row in b['robustness']: append(robust,row)
    if raw.exists(): summarize(raw,out/'ringkasan_statistik_benchmark.csv')
    print(f'Completed: {len(list(commits.glob("*.json")))}/{total}; errors this run: {errors}; output: {out}',flush=True)
    return 1 if errors else 0
