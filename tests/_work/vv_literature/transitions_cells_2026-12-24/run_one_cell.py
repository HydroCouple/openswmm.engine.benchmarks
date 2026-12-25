"""The two finite-volume columns at the suite's former FV_MIN_CELLS 1, same engine, decks and grader,
kept beside the suite so the change to four cells can be compared like with like."""
import sys,json,dataclasses,pathlib
W=pathlib.Path(__file__).resolve().parent; B=W.parents[3]
sys.path[:0]=[str(B/"suites/analytical/transitions"),str(B)]
from translib import config,runcase
from translib.cases import CASES
from translib.solvers import SOLVERS
config.RUNS_DIR=W/"runs_one_cell"; out=[]
for c in CASES:
    for s in SOLVERS:
        if not s.id.startswith("fv"): continue
        s=dataclasses.replace(s,opts={**s.opts,"FV_MIN_CELLS":"1"})
        r=runcase.run_cell(dataclasses.replace(c,timing_reps=1),s,force=True); out.append(r)
        print("ONE",c.id,s.id,r["verdict"],r.get("mass_pct"),r.get("metrics"),flush=True)
(W/"one_cell.json").write_text(json.dumps(out,indent=1), encoding="utf-8")
