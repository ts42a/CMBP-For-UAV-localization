"""Report H2/H3 from the selected RQ1/RQ2 run without requiring H1 or H4."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/localization'))
from integrity import atomic_json,sha256
from hypothesis_report import decide


def main():
    ap=argparse.ArgumentParser();ap.add_argument('run_dir',type=Path);args=ap.parse_args();run=args.run_dir
    plan=json.loads((run/'run_plan.json').read_text());full=plan['identity']['mode']=='full'
    predictor=json.loads((run/'reports/rq12_v5_summary.json').read_text())
    contrasts=json.loads((run/'reports/paired.json').read_text())['contrasts']
    record={'execution_complete':True,'submission_ready':False,'scope':'Full real RQ1/RQ2' if full else 'Local exploratory RQ1/RQ2',
            'H2':decide(contrasts[:1],'H2',full),'H3':decide(contrasts[1:],'H3',full),
            'H1':'separate optional experiment; consult h1/ if requested','H4':'separate optional experiment; consult replay/ if requested',
            'leakage_control':predictor['leakage_control_auroc'],
            'contrasts':contrasts,'hypothesis_rules_sha256':sha256(ROOT/'configs/hypothesis_decisions_v1.yaml'),
            'chronology':'Numeric rules declared 2026-10-14 after full labelling started. Original real labels retained after the disclosed 2026-10-17 coordinate repair.'}
    atomic_json(run/'reports/rq12_completion.json',record)


if __name__=='__main__':main()
