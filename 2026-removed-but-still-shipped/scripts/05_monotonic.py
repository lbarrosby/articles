#!/usr/bin/env python3
"""Step 5: validate the binary-search assumption of 04_waves.py.

For a random sample of affected charts of a wave, render EVERY stable version
released after the removal date (up to a cap) and check
  (a) that no version before the detected migration version is already ready;
  (b) how often a later version re-introduces a removed API (regression).
Usage: 05_monotonic.py <W> <sample size> [max versions per chart]
Output: data/monotonic_<W>.jsonl.gz
"""
import gzip, json, sys, random
from wavelib import load, probe, DATA

W = sys.argv[1]; N = int(sys.argv[2]); CAP = int(sys.argv[3]) if len(sys.argv) > 3 else 60
# shared host: the run used 25 charts per wave and at most 40 versions per chart
N, CAP = min(N, 25), min(CAP, 40)

hist, D, _ = load(W)
rows = [json.loads(l) for l in gzip.open(DATA / f"wave_{W}.jsonl.gz", "rt")]
aff = [r for r in rows if r["baseline_status"] == "ok" and r["baseline_removed_W"] and r["n_after"] > 0]
random.seed(20261212)
sample = random.sample(aff, min(N, len(aff)))
out = gzip.open(DATA / f"monotonic_{W}.jsonl.gz", "wt")
for i, r in enumerate(sample):
    vs = sorted(hist[(r["repository_id"], r["chart"])], key=lambda v: v["_d"])
    after = [v for v in vs if v["_d"] >= D][:CAP]
    seq = [probe(v) for v in after]
    out.write(json.dumps({"repository_id": r["repository_id"], "chart": r["chart"],
                          "event_version": r["event_version"], "versions": [v["version"] for v in after],
                          "ready": seq, "truncated": len([v for v in vs if v["_d"] >= D]) > CAP}) + "\n")
    print(i, r["chart"], "".join({True: "1", False: "0", None: "?"}[s] for s in seq), r["event_version"], flush=True)
out.close()
