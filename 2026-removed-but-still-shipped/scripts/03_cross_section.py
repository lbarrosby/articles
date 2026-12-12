#!/usr/bin/env python3
"""Step 3 (RQ1, RQ2, RQ4): render the latest version of every Artifact Hub chart
hosted in an HTTP repository, targeting a current Kubernetes version.

Usage: 03_cross_section.py <target kube version, e.g. 1.34.0> [workers]
Output: data/cross_section.jsonl.gz (one row per package)
"""
import gzip, json, sys, pathlib, concurrent.futures as cf
from render import ROOT, db, render, removal_table, removed_hits, minor

KUBE = sys.argv[1]; WORKERS = int(sys.argv[2]) if len(sys.argv) > 2 else 2
RAW, DATA = ROOT / "raw", ROOT / "data"
T = removal_table()

pk = [json.loads(l) for l in open(RAW / "artifacthub_packages.jsonl")]
want = {(p["repository"]["repository_id"], p["name"], str(p["version"])) for p in pk}
idx = {}  # only the entries needed, to keep memory low on a shared host
for l in gzip.open(DATA / "versions.jsonl.gz", "rt"):
    v = json.loads(l)
    k = (v["repository_id"], v["chart"], v["version"])
    if k in want:
        idx[k] = v

jobs = []
skipped = {"oci_or_noindex": 0, "version_not_in_index": 0}
for p in pk:
    key = (p["repository"]["repository_id"], p["name"], str(p["version"]))
    v = idx.get(key)
    if v is None:
        if p["repository"]["url"].startswith("oci://"):
            skipped["oci_or_noindex"] += 1
        else:
            skipped["version_not_in_index"] += 1
        continue
    if v["type"] == "library":
        skipped["library"] = skipped.get("library", 0) + 1
        continue
    jobs.append((p, v))
print("jobs", len(jobs), skipped, flush=True)
json.dump(skipped, open(DATA / "cross_section_skipped.json", "w"))

c = db()
def work(pv):
    p, v = pv
    r = render(c, v["url"], KUBE)
    r2 = dict(r, removed=removed_hits(r["objs"], T, minor(KUBE)))
    return p, v, r2

out = gzip.open(DATA / f"cross_section_{KUBE}.jsonl.gz", "wt")
with cf.ThreadPoolExecutor(WORKERS) as ex:
    for i, (p, v, r) in enumerate(ex.map(work, jobs)):
        rep = p["repository"]
        out.write(json.dumps({
            "package_id": p["package_id"], "name": p["name"], "repo": rep["name"],
            "repository_id": rep["repository_id"], "verified_publisher": rep.get("verified_publisher", False),
            "repo_official": rep.get("official", False), "pkg_official": p.get("official", False),
            "cncf": rep.get("cncf", False), "stars": p.get("stars", 0),
            "prod_orgs": p.get("production_organizations_count", 0), "signed": p.get("signed", False),
            "has_values_schema": p.get("has_values_schema", False), "ah_deprecated": p.get("deprecated", False),
            "ah_ts": p.get("ts"), "version": v["version"], "created": v["created"], "url": v["url"],
            "kubeVersion": v["kubeVersion"], "chartApiVersion": v["chartApiVersion"], "type": v["type"],
            "status": r["status"], "err": r["err"][:200], "objs": r["objs"], "removed": r["removed"]}) + "\n")
        if i % 200 == 0:
            print(i, len(jobs), flush=True)
out.close()
print("done")
