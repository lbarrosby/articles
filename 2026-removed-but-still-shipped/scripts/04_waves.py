#!/usr/bin/env python3
"""Step 4 (RQ3/RQ4): readiness at, and migration lag after, a Kubernetes API removal release.

For a removal release W (e.g. 1.22.0) published on date D:
  * cohort: Artifact Hub charts (HTTP repositories, non-library) with >=1 stable
    version created before D;
  * baseline: the last stable version created before D, rendered for Kubernetes W;
  * affected: the baseline renders and emits >=1 API whose removal release is W;
  * migration event: the first later stable version that renders without any API
    removed in W. It is located by checking the newest version first and then by
    binary search (assumes that a chart does not re-introduce a removed API;
    checked on a sample by 05_monotonic.py). Versions that cannot be rendered are
    treated as not ready.
Usage: 04_waves.py <W e.g. 1.22.0> [workers]
Output: data/wave_<W>.jsonl.gz
"""
import gzip, json, sys, concurrent.futures as cf
from wavelib import load, probe, baseline_render, preference, DATA

W = sys.argv[1]; WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
hist, D, RW = load(W)
SCAN_CAP = 10  # max consecutive unrenderable versions skipped in a linear scan


def first_ready(vs):
    """Index of the first version in vs that renders without a W-removed API, or None.

    Versions that cannot be rendered count as not ready; linear scans over runs of
    unrenderable versions stop after SCAN_CAP versions. Assumes that, among renderable
    versions, a chart does not re-introduce a removed API (checked by 05_monotonic.py).
    Returns (index or None, newest renderable version ready?)."""
    n = len(vs); j = n - 1; last = None
    while j >= max(0, n - SCAN_CAP):  # newest renderable version, looking at most SCAN_CAP back
        last = probe(vs[j])
        if last is not None:
            break
        j -= 1
    if not last:
        return None, last
    lo, hi = 0, j  # invariant: vs[hi] is ready
    while lo < hi:
        mid = (lo + hi) // 2
        r = probe(vs[mid])
        if r is None:  # look for the nearest renderable version on the left
            k = mid - 1
            while k >= max(lo, mid - SCAN_CAP) and probe(vs[k]) is None:
                k -= 1
            if k < max(lo, mid - SCAN_CAP) and k >= lo:
                k = lo - 1  # gave up: treat the unrenderable block as not ready
            if k >= lo and probe(vs[k]):
                hi = k
            else:
                lo = mid + 1
        elif r:
            hi = mid
        else:
            lo = mid + 1
    return hi, last


def work(item):
    k, vs = item
    vs.sort(key=lambda v: v["_d"])
    before = [v for v in vs if v["_d"] < D]
    after = [v for v in vs if v["_d"] >= D]
    if not before:
        return None
    b = before[-1]
    rb = baseline_render(b)
    row = {"repository_id": k[0], "chart": k[1], "baseline_version": b["version"],
           "baseline_created": b["created"], "baseline_status": rb["status"],
           "baseline_err": rb["err"][:160],
           "baseline_removed_W": sorted(o for o in rb["objs"] if o in RW),
           "baseline_objs": rb["objs"],
           "n_before": len(before), "n_after": len(after),
           "first_created": vs[0]["created"], "last_created": vs[-1]["created"],
           "baseline_kubeVersion": b["kubeVersion"], "event_version": None,
           "event_created": None, "last_ready": None, "n_mirrors": keep[k]}
    if rb["status"] != "ok" or not row["baseline_removed_W"] or not after:
        return row
    idx, last_ok = first_ready(after)
    row["last_ready"] = last_ok
    if idx is None:
        return row
    hi = idx
    row["event_version"] = after[hi]["version"]; row["event_created"] = after[hi]["created"]
    return row


# Mirrors: many Artifact Hub repositories republish the same chart with identical index
# entries. Charts whose baseline (name, version, creation time) coincide are rendered once,
# using the preferred copy (see wavelib.preference); the others are counted in n_mirrors.
groups = {}
for k, vs in hist.items():
    before = [v for v in vs if v["_d"] < D]
    if not before:
        continue
    b = max(before, key=lambda v: v["_d"])
    groups.setdefault((k[1], b["version"], b["created"]), []).append(k)
keep = {}
for g, ks in groups.items():
    best = max(ks, key=preference)
    keep[best] = len(ks) - 1
print("cohort before dedup", sum(len(v) for v in groups.values()), "after", len(keep), flush=True)
items = sorted((k, hist[k]) for k in keep)
import os, random
if os.environ.get("LIMIT"):  # testing only
    random.seed(1); items = random.sample(items, int(os.environ["LIMIT"]))
if os.environ.get("ONLY"):  # testing only
    items = [it for it in items if it[0][1] in os.environ["ONLY"].split(",")]
print("wave", W, "date", D.isoformat(), "RW", len(RW), "charts", len(items), flush=True)
# resumable: rows are appended to a checkpoint as they are produced (the host may stop us)
ckpt = DATA / f"wave_{W}{os.environ.get('SUFFIX', '')}.partial.jsonl"
done = {}
if ckpt.exists():
    for l in open(ckpt):
        try:
            r = json.loads(l); done[(r["repository_id"], r["chart"])] = l
        except ValueError:
            pass  # truncated last line
todo = [it for it in items if it[0] not in done]
print("already done", len(done), "to do", len(todo), flush=True)
with open(ckpt, "a") as fh, cf.ThreadPoolExecutor(WORKERS) as ex:
    for i, row in enumerate(ex.map(work, todo)):
        line = json.dumps(row if row else {"repository_id": todo[i][0][0], "chart": todo[i][0][1], "_none": True}) + "\n"
        fh.write(line); fh.flush()
        if i % 200 == 0:
            print(i, len(todo), flush=True)
out = gzip.open(DATA / f"wave_{W}{os.environ.get('SUFFIX', '')}.jsonl.gz", "wt")
for l in open(ckpt):
    r = json.loads(l)
    if not r.get("_none"):
        out.write(json.dumps(r) + "\n")
out.close()
print("done")
