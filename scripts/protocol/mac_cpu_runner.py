"""One fixed 180-attempt Mac float32 CPU benchmark, using the frozen labeller."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import runpy
import sys
import time

ROOT=Path(__file__).resolve().parents[2]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True,type=Path);args=ap.parse_args()
    if platform.system()!='Darwin' or platform.machine()!='arm64':raise ValueError('Apple Silicon macOS required')
    os.environ.update(CUDA_VISIBLE_DEVICES='',CMBL_EXECUTION_BACKEND='mac-cpu')
    import torch
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False;torch.backends.cudnn.benchmark=False
    sys.path.insert(0,str(ROOT/'scripts/localization'))
    from dino_embedder import DinoGlobalEmbedder
    probe=DinoGlobalEmbedder(image_size=224)
    env={'system':platform.system(),'machine':platform.machine(),'python':platform.python_version(),'torch':torch.__version__,
         'torch_threads':torch.get_num_threads(),'cuda_available':torch.cuda.is_available(),'device_arg':'cpu',
         'tf32_matmul':torch.backends.cuda.matmul.allow_tf32,'tf32_cudnn':torch.backends.cudnn.allow_tf32,
         'model_device':str(probe.device),'model_dtype':str(next(probe.model.parameters()).dtype)}
    del probe
    args.out.mkdir(parents=True,exist_ok=True);(args.out/'env.json').write_text(json.dumps(env,indent=2))
    start=time.perf_counter();old=sys.argv
    sys.argv=['label_windowed.py','--set','pilot','--per-region','2','--regions','01,02,03,04,05,06,08,09,10,11','--out',str(args.out),'--resume']
    try:
        try:runpy.run_path(str(ROOT/'scripts/label_windowed.py'),run_name='__main__')
        except SystemExit as exc:
            if exc.code not in (0,None):raise
    finally:sys.argv=old
    (args.out/'timing.json').write_text(json.dumps({'completed_utc':datetime.now(timezone.utc).isoformat(),'label_seconds':time.perf_counter()-start},indent=2))


if __name__=='__main__':main()
