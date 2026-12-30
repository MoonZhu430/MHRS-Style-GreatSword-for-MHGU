"""The whole simulator suite and random seeds, spread over the free cores, longest tests first.
    python tools/r4/run_all.py [seed_from seed_to]        times are kept in build/t/times.json"""
import json, re, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import os
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; sys.path.insert(0, str(HERE))
def one(job):
    import contextlib, io, sim_driver as d
    t = time.time(); err = ""
    try:
        s = d.Sim()
        if job.startswith("seed"):
            i = int(job[4:]); n = i * 7 % 64; d.da_random(s, i, n & ~8 if n & 40 == 40 else n)
        else: getattr(d, job)(s); assert not s.bad, s.bad
    except Exception as e: err = repr(e)[:400]
    return job, err, time.time() - t
if __name__ == "__main__":
    names = re.search(r'argv\[1:\] or "([^"]*)"', (HERE / "sim_driver.py").read_text(encoding="utf-8"))[1].split()
    names += ["seed%d" % i for i in range(*map(int, sys.argv[1:3]))] if len(sys.argv) > 2 else []
    f = ROOT / "build/t/times.json"; f.parent.mkdir(exist_ok=True); old = json.loads(f.read_text()) if f.exists() else {}
    names.sort(key=lambda n: -old.get(n, 99)); bad = 0; t = time.time()
    with ProcessPoolExecutor(max(1, os.cpu_count() - 3)) as p:
        for r in as_completed([p.submit(one, n) for n in names]):
            n, err, old[n] = r.result()
            if err: bad += 1; print("FAIL", n, err)
    f.write_text(json.dumps(old)); print("tests", len(names), "failed", bad, "seconds", round(time.time() - t), "longest", sorted(((round(old[n]), n) for n in names), reverse=True)[:4])
    sys.exit(bool(bad))
