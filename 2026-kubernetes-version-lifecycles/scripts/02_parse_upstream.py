#!/usr/bin/env python3
"""Upstream Kubernetes facts.

Outputs
  data/upstream.csv      minor, release_date (tag v1.N.0 on GitHub), eol_date (kubernetes/website
                         data/releases/{eol,schedule}.yaml, last value in git history), eol_source
  data/api_removals.csv  minor in which an API version stopped being served, group_version, kind
                         (parsed from the official Deprecated API Migration Guide)
Usage: 02_parse_upstream.py <raw dir> <data dir>
"""
import csv, glob, json, os, re, subprocess, sys
import yaml

RAW, OUT = sys.argv[1], sys.argv[2]
WEB = os.path.join(RAW, "repos", "website")

# release dates of v1.N.0
rel = {}
for f in glob.glob(os.path.join(RAW, "upstream", "gh-releases-*.json")):
    for r in json.load(open(f)):
        m = re.fullmatch(r"v1\.(\d+)\.0", r["tag_name"])
        if m:
            rel[int(m.group(1))] = r["published_at"][:10]

# end-of-life dates: every committed version of eol.yaml and schedule.yaml, latest commit wins
def history(path):
    out = subprocess.run(["git", "-C", WEB, "log", "--reverse", "--format=%H %cs", "--", path],
                         capture_output=True, text=True).stdout.split("\n")
    for line in filter(None, out):
        h, d = line.split()
        txt = subprocess.run(["git", "-C", WEB, "show", f"{h}:{path}"], capture_output=True, text=True).stdout
        try:
            yield h, d, yaml.safe_load(txt) or {}
        except yaml.YAMLError:
            continue

eol = {}
for path, key in (("data/releases/schedule.yaml", "schedules"), ("data/releases/eol.yaml", "branches")):
    for h, d, doc in history(path):
        for b in doc.get(key, []) or []:
            v = str(b.get("release", ""))
            e = b.get("endOfLifeDate") or b.get("endOfLife")
            m = re.fullmatch(r"1\.(\d+)", v)
            if m and e:
                eol[int(m.group(1))] = (str(e), f"kubernetes/website {path} @ {h[:10]} ({d})")

with open(os.path.join(OUT, "upstream.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["minor", "release_date", "eol_date", "eol_source"])
    for n in sorted(rel):
        e, s = eol.get(n, ("", ""))
        w.writerow([n, rel[n], e, s])

# removed API versions
guide = open(os.path.join(WEB, "content/en/docs/reference/using-api/deprecation-guide.md")).read()
rows, cur = [], None
section = guide.split("## Removed APIs by release", 1)[1]
for para in re.split(r"\n\s*\n|\n(?=#)", section):
    p = " ".join(para.split())
    m = re.match(r"^### v1\.(\d+)$", p)
    if m:
        cur = int(m.group(1)); continue
    if p.startswith("## ") or (p.startswith("### ") and not m):
        cur = None; continue
    if cur is None or "no longer served" not in p:
        continue
    sent = p.split("no longer served")[0]
    gvs = re.findall(r"\*\*([\w.-]+/[\w.-]+)\*\*", sent)
    km = re.search(r"API versions? of (.+?) (?:is|are) $", sent) or re.search(r"^(?:The )?(.+?) in the \*\*", sent)
    kinds = [k.strip() for k in re.split(r",\s*(?:and\s+)?|\s+and\s+", km.group(1))] if km else []
    for gv in gvs:
        for k in kinds:
            if k:
                rows.append((cur, gv, k))
with open(os.path.join(OUT, "api_removals.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["removed_in_minor", "group_version", "kind"]); w.writerows(sorted(set(rows)))
print("upstream minors:", len(rel), "with eol:", sum(1 for n in rel if n in eol), "api removals:", len(set(rows)))
