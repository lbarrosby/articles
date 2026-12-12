#!/usr/bin/env python3
"""Step 7: how much does emulating cluster discovery change the verdict?

Renders a random sample of the cross-section charts (those that rendered with the
emulated discovery set) again with the unpatched Helm and its built-in API set, for the
same target, and records both verdicts. Usage: 07_stock_vs_emulated.py <kube> <n>
Output: data/stock_vs_emulated_<kube>.jsonl.gz
"""
import gzip, json, sys, random
from render import ROOT, db, render, removal_table, removed_hits, minor

KUBE, N = sys.argv[1], min(int(sys.argv[2]), 400)  # shared host: 400 charts
T = removal_table(); c = db()
rows = [json.loads(l) for l in gzip.open(ROOT / "data" / f"cross_section_{KUBE}.jsonl.gz", "rt")]
ok = [r for r in rows if r["status"] == "ok"]
random.seed(20261212)
out = gzip.open(ROOT / "data" / f"stock_vs_emulated_{KUBE}.jsonl.gz", "wt")
for i, r in enumerate(random.sample(ok, min(N, len(ok)))):
    s = render(c, r["url"], "stock:" + KUBE)
    out.write(json.dumps({"package_id": r["package_id"], "emulated_removed": r["removed"],
                          "stock_status": s["status"],
                          "stock_removed": removed_hits(s["objs"], T, minor(KUBE)) if s["status"] == "ok" else None}) + "\n")
    if i % 50 == 0:
        print(i, flush=True)
out.close()
print("done")
