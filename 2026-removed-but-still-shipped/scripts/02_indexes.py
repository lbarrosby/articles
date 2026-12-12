#!/usr/bin/env python3
"""Step 2: download the index.yaml of every HTTP(S) Helm repository that
hosts at least one Artifact Hub package, and flatten it to one row per
(repository, chart, version).

OCI repositories have no index.yaml and are excluded (counted in the log).
Output: raw/index/<repo_id>.yaml.gz, data/versions.jsonl.gz, data/repos.csv
"""
import gzip, json, sys, time, pathlib, csv, urllib.parse
import requests, yaml

RAW = pathlib.Path(sys.argv[1]); DATA = pathlib.Path(sys.argv[2])
(RAW / "index").mkdir(parents=True, exist_ok=True); DATA.mkdir(parents=True, exist_ok=True)
Loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
S = requests.Session(); S.headers["User-Agent"] = "k8s-research-crawler (academic, low rate)"

pk = [json.loads(l) for l in open(RAW / "artifacthub_packages.jsonl")]
repos = {}
for p in pk:
    r = p["repository"]; repos.setdefault(r["repository_id"], r)

def fetch(item):
    """download index.yaml once (32 parallel connections, mostly distinct hosts, 0.5 s pause each)"""
    rid, r = item
    url = r["url"].rstrip("/")
    f = RAW / "index" / f"{rid}.yaml.gz"
    if url.startswith("oci://") or f.exists():
        return rid, None
    try:
        resp = S.get(url + "/index.yaml", timeout=(8, 60))
    except Exception as e:  # noqa
        return rid, "error:" + type(e).__name__
    time.sleep(0.5)
    if resp.status_code != 200:
        return rid, f"http{resp.status_code}"
    with gzip.open(f, "wb") as gz:
        gz.write(resp.content)
    return rid, None


import concurrent.futures as cf
with cf.ThreadPoolExecutor(32) as ex:
    fetch_err = dict(ex.map(fetch, sorted(repos.items())))
print("fetched", flush=True)

rows = []
out = gzip.open(DATA / "versions.jsonl.gz", "wt")
for i, (rid, r) in enumerate(sorted(repos.items())):
    url = r["url"].rstrip("/")
    st = {"repository_id": rid, "name": r["name"], "url": url, "status": "", "n_entries": 0}
    if url.startswith("oci://"):
        st["status"] = "oci"; rows.append(st); continue
    f = RAW / "index" / f"{rid}.yaml.gz"
    if fetch_err.get(rid):
        st["status"] = fetch_err[rid]; rows.append(st); continue
    try:
        with gzip.open(f, "rt", errors="replace") as gz:
            idx = yaml.load(gz, Loader=Loader)
        ent = (idx or {}).get("entries") or {}
    except Exception as e:  # noqa
        st["status"] = "error:" + type(e).__name__; rows.append(st); continue
    st["status"] = "ok"
    for chart, vers in ent.items():
        for v in vers or []:
            if not isinstance(v, dict):
                continue
            urls = v.get("urls") or []
            u = urls[0] if urls else ""
            if u and not urllib.parse.urlparse(u).scheme:
                u = url + "/" + u.lstrip("/")
            out.write(json.dumps({
                "repository_id": rid, "chart": chart, "version": str(v.get("version")),
                "created": str(v.get("created") or ""), "url": u,
                "kubeVersion": str(v.get("kubeVersion") or ""),
                "chartApiVersion": str(v.get("apiVersion") or ""),
                "deprecated": bool(v.get("deprecated", False)),
                "appVersion": str(v.get("appVersion") or ""),
                "type": str(v.get("type") or "application")}) + "\n")
            st["n_entries"] += 1
    rows.append(st)
    print(i, len(repos), r["name"], st["status"], st["n_entries"], flush=True)
out.close()
with open(DATA / "repos.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print("done")
