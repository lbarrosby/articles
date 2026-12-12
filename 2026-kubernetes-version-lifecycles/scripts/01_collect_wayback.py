#!/usr/bin/env python3
"""Collect monthly Internet Archive snapshots and the live copy of each provider's
official Kubernetes version calendar page. Polite: one request at a time, pause between
requests. Writes raw/wayback/<provider>/<timestamp>.html and raw/live/<provider>.html,
plus raw/collection-log.csv (provider, url, snapshot timestamp, fetched_at_utc, bytes)."""
import csv, json, os, sys, time, urllib.request, datetime

PAGES = {
    "eks": ["docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html"],
    "aks": ["docs.microsoft.com/en-us/azure/aks/supported-kubernetes-versions",
            "learn.microsoft.com/en-us/azure/aks/supported-kubernetes-versions"],
    "gke": ["cloud.google.com/kubernetes-engine/docs/release-schedule",
            "docs.cloud.google.com/kubernetes-engine/docs/release-schedule"],
    "oke": ["docs.oracle.com/en-us/iaas/Content/ContEng/Concepts/contengaboutk8sversions.htm"],
    "doks": ["docs.digitalocean.com/products/kubernetes/details/supported-releases/"],
}
LIVE = {
    "eks": "https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html",
    "aks": "https://learn.microsoft.com/en-us/azure/aks/supported-kubernetes-versions",
    "gke": "https://docs.cloud.google.com/kubernetes-engine/docs/release-schedule",
    "oke": "https://docs.oracle.com/en-us/iaas/Content/ContEng/Concepts/contengaboutk8sversions.htm",
    "doks": "https://docs.digitalocean.com/products/kubernetes/details/supported-releases/",
}
UA = {"User-Agent": "Mozilla/5.0 (research; k8s version lifecycle study)"}
ROOT = sys.argv[1] if len(sys.argv) > 1 else "raw"
PAUSE = 4
ONLY = sys.argv[2].split(",") if len(sys.argv) > 2 else list(PAGES)

def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except Exception as e:
            print("retry", i, url, e, flush=True); time.sleep(PAUSE * (i + 2))
    return None

def now(): return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

logp = os.path.join(ROOT, "collection-log.csv")
new = not os.path.exists(logp)
log = open(logp, "a", newline=""); w = csv.writer(log)
if new: w.writerow(["provider", "source", "url", "snapshot", "fetched_at_utc", "bytes"])
for prov, urls in [(p, PAGES[p]) for p in ONLY]:
    d = os.path.join(ROOT, "wayback", prov); os.makedirs(d, exist_ok=True)
    for u in urls:
        cdx = get(f"http://web.archive.org/cdx/search/cdx?url={u}&output=json&collapse=timestamp:6&filter=statuscode:200&fl=timestamp")
        time.sleep(PAUSE)
        if not cdx: continue
        for (ts,) in json.loads(cdx)[1:]:
            out = os.path.join(d, ts + ".html")
            if os.path.exists(out): continue
            url = f"http://web.archive.org/web/{ts}id_/https://{u}"
            b = get(url)
            if b:
                open(out, "wb").write(b); w.writerow([prov, "wayback", url, ts, now(), len(b)]); log.flush()
            time.sleep(PAUSE)
d = os.path.join(ROOT, "live"); os.makedirs(d, exist_ok=True)
for prov, url in [(p, LIVE[p]) for p in ONLY]:
    b = get(url)
    if b:
        open(os.path.join(d, prov + ".html"), "wb").write(b); w.writerow([prov, "live", url, "", now(), len(b)])
    time.sleep(PAUSE)
log.close(); print("done", flush=True)
