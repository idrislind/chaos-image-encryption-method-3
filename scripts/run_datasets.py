"""Cross-platform runner for the existing dataset directories."""
import argparse, subprocess, sys
from pathlib import Path
p=argparse.ArgumentParser(); p.add_argument('--ucid'); p.add_argument('--usc-sipi'); p.add_argument('--pilot'); p.add_argument('--out-dir',default='results'); p.add_argument('--crypto',choices=['both','rsa','ecc'],default='both'); p.add_argument('--limit',type=int,default=0); p.add_argument('--trials',type=int,default=1); p.add_argument('--repeat',type=int,default=1); p.add_argument('--robustness',action='store_true'); p.add_argument('--robustness-limit',type=int,default=7); p.add_argument('--resume',action='store_true'); a=p.parse_args()
main=Path(__file__).resolve().parents[1]/'main.py'; targets={'ucid':a.ucid,'usc_sipi':a.usc_sipi,'extended_pilot':a.pilot}
if not any(targets.values()): p.error('Specify at least one dataset directory')
for name,path in targets.items():
    if not path: continue
    command=[sys.executable,str(main),'benchmark','--dataset-dir',path,'--dataset',name,'--crypto',a.crypto,'--out-dir',str(Path(a.out_dir)/name),'--limit',str(a.limit),'--repeat',str(a.repeat),'--trials',str(a.trials),'--robustness-limit',str(a.robustness_limit)]
    if a.robustness: command.append('--robustness')
    if a.resume and (Path(a.out_dir)/name/'run_config.json').exists(): command.append('--resume')
    subprocess.run(command,check=True)
