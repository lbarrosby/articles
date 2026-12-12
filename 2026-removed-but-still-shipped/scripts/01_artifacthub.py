#!/usr/bin/env python3
"""Step 1: enumerate every Helm chart package listed on Artifact Hub.

Uses the public search endpoint (kind=0 is Helm), 60 packages per page,
with a pause between requests. Output: raw/artifacthub_packages.jsonl
"""
import json, sys, time, pathlib, datetime
import requests

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "raw")
OUT.mkdir(parents=True, exist_ok=True)
URL = "https://artifacthub.io/api/v1/packages/search"
S = requests.Session()
S.headers["User-Agent"] = "k8s-research-crawler (academic, low rate)"

def page(offset):
    for attempt in range(6):
        r = S.get(URL, params={"kind": 0, "limit": 60, "offset": offset,
                               "sort": "relevance", "deprecated": "true"}, timeout=60)
        if r.status_code == 200:
            return r.json()["packages"], int(r.headers.get("pagination-total-count", 0))
        time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"failed offset {offset}: {r.status_code}")

seen, rows = set(), []
offset, total = 0, None
while True:
    pk, tot = page(offset)
    total = total or tot
    if not pk:
        break
    for p in pk:
        if p["package_id"] not in seen:
            seen.add(p["package_id"]); rows.append(p)
    offset += 60
    print(offset, total, len(rows), flush=True)
    if offset >= total:
        break
    time.sleep(1.5)

with open(OUT / "artifacthub_packages.jsonl", "w") as f:
    for p in rows:
        f.write(json.dumps(p) + "\n")
json.dump({"collected_utc": datetime.datetime.utcnow().isoformat() + "Z",
           "reported_total": total, "unique_packages": len(rows)},
          open(OUT / "artifacthub_meta.json", "w"), indent=1)
print("done", len(rows), total)
