import argparse, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'src'))
from chaos_image_encryption.crypto import save_keys,load_public,load_private
from chaos_image_encryption.core import encrypt,decrypt
from chaos_image_encryption.image_io import read,write
from chaos_image_encryption.metrics import entropy,correlations,quality

def main():
    p=argparse.ArgumentParser(description='Method 3: experimental Lorenz image encryption'); sub=p.add_subparsers(dest='command',required=True)
    k=sub.add_parser('keygen'); k.add_argument('--type',choices=['rsa','ecc'],required=True); k.add_argument('--out-dir',required=True)
    e=sub.add_parser('encrypt'); e.add_argument('--image',required=True); e.add_argument('--crypto',choices=['rsa','ecc'],required=True); e.add_argument('--public-key',required=True); e.add_argument('--out',required=True); e.add_argument('--metadata')
    d=sub.add_parser('decrypt'); d.add_argument('--image',required=True); d.add_argument('--metadata',required=True); d.add_argument('--private-key',required=True); d.add_argument('--out',required=True)
    v=sub.add_parser('evaluate'); v.add_argument('--original',required=True); v.add_argument('--encrypted',required=True); v.add_argument('--decrypted',required=True); v.add_argument('--out-dir',required=True)
    b=sub.add_parser('benchmark'); b.add_argument('--dataset-dir',required=True); b.add_argument('--dataset',required=True); b.add_argument('--crypto',choices=['rsa','ecc','both'],default='both'); b.add_argument('--out-dir',required=True); b.add_argument('--limit',type=int,default=0); b.add_argument('--repeat',type=int,default=1); b.add_argument('--trials',type=int,default=1); b.add_argument('--seed',type=int,default=42); b.add_argument('--robustness',action='store_true'); b.add_argument('--robustness-limit',type=int,default=7,help='First N sorted images, 0=all'); b.add_argument('--save-images',action='store_true'); b.add_argument('--resume',action='store_true')
    args=p.parse_args()
    if args.command=='keygen': save_keys(args.type,args.out_dir)
    elif args.command=='encrypt':
        c,m=encrypt(read(args.image),args.crypto,load_public(args.public_key)); path=Path(args.metadata or str(Path(args.out).with_suffix('.json'))); path.parent.mkdir(parents=True,exist_ok=True); write(args.out,c); path.write_text(json.dumps(m,indent=2),encoding='utf-8'); print(f'Metadata: {path}')
    elif args.command=='decrypt': write(args.out,decrypt(read(args.image,True),json.loads(Path(args.metadata).read_text()),load_private(args.private_key)))
    elif args.command=='evaluate':
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        a,c,d=read(args.original),read(args.encrypted,True),read(args.decrypted,True)
        if not a.shape==c.shape==d.shape: raise ValueError('Images must share shape')
        out=Path(args.out_dir); out.mkdir(parents=True,exist_ok=True); result=dict(entropy_original=entropy(a),entropy_encrypted=entropy(c),correlation_original=correlations(a),correlation_encrypted=correlations(c),**quality(a,d)); (out/'metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        fig,axes=plt.subplots(1,2,figsize=(10,4));
        for ax,img,title in zip(axes,[a,c],['Original','Cipher']): ax.hist(img.ravel(),bins=256,range=(0,256)); ax.set_title(title); ax.set_xlabel('Byte value'); ax.set_ylabel('Count')
        fig.tight_layout(); fig.savefig(out/'histogram.png',dpi=150); plt.close(fig); print(json.dumps(result,indent=2))
    else:
        from chaos_image_encryption.benchmark import run
        return run(args)
    return 0
if __name__=='__main__':
    try: sys.exit(main())
    except (ValueError,OSError,KeyError) as exc: print(f'Error: {exc}',file=sys.stderr); sys.exit(1)
