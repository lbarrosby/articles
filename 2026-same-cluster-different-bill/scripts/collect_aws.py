#!/usr/bin/env python3
"""Collect AWS on-demand Linux EC2 prices and EKS cluster fees from the public AWS Price List Bulk API.

Each regional EC2 CSV (0.2 to 1 GB) is streamed through grep and parsed on the fly; nothing large is
written to disk. Output: data/aws_ec2_ondemand.csv, data/aws_eks.csv, data/collection_log.csv (append).
Usage: nice python3 scripts/collect_aws.py OUTDIR
"""
import csv, io, json, os, re, subprocess, sys, time, urllib.request
from datetime import datetime, timezone

BASE = "https://pricing.us-east-1.amazonaws.com"
OUT = sys.argv[1] if len(sys.argv) > 1 else "data"
PAUSE = 3
LOG = os.path.join(OUT, "collection_log.csv")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(source, url, note):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc_time", "source", "url", "note"])
        w.writerow([now(), source, url, note])


def get_json(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r)


def is_standard_region(code):
    return re.fullmatch(r"[a-z]{2}-[a-z]+-\d", code) is not None and not code.startswith("us-gov")


def header_of(url):
    req = urllib.request.Request(url, headers={"Range": "bytes=0-8000"})
    with urllib.request.urlopen(req, timeout=120) as r:
        txt = r.read().decode("utf-8", "replace")
    lines = txt.splitlines()
    meta = {}
    for ln in lines[:5]:
        k, v = next(csv.reader([ln]))
        meta[k] = v
    return meta, next(csv.reader([lines[5]]))


KEEP = ["Instance Type", "Instance Family", "vCPU", "Memory", "Physical Processor", "Processor Architecture",
        "Current Generation", "Location", "Location Type", "Region Code", "PricePerUnit", "Currency", "Unit"]


def ec2_region(code, rel):
    url = BASE + rel.replace(".json", ".csv")
    meta, hdr = header_of(url)
    idx = {h: i for i, h in enumerate(hdr)}
    cmd = (f"curl -s --fail '{url}' | grep -F '\"OnDemand\"' | grep -F '\"Linux\"' | grep -F '\"Shared\"' "
           f"| grep -F '\"Used\"' | grep -F '\"NA\"'")
    p = subprocess.Popen(["bash", "-o", "pipefail", "-c", cmd], stdout=subprocess.PIPE)
    rows = []
    for rec in csv.reader(io.TextIOWrapper(p.stdout, encoding="utf-8")):
        if len(rec) != len(hdr):
            continue
        g = lambda k: rec[idx[k]] if k in idx else ""
        if (g("TermType") == "OnDemand" and g("Tenancy") == "Shared" and g("Operating System") == "Linux"
                and g("Pre Installed S/W") == "NA" and g("CapacityStatus") == "Used" and g("Unit") == "Hrs"
                and g("Product Family") == "Compute Instance" and g("License Model") in ("No License required", "")
                and g("operation") == "RunInstances"):
            rows.append([code, meta.get("Version", "")] + [g(k) for k in KEEP])
    rc = p.wait()
    log("aws-ec2", url, f"version={meta.get('Version')} rows={len(rows)} rc={rc}")
    return rows


def main():
    os.makedirs(OUT, exist_ok=True)
    idx_url = BASE + "/offers/v1.0/aws/AmazonEC2/current/region_index.json"
    ri = get_json(idx_url)
    log("aws-ec2-index", idx_url, f"publicationDate={ri.get('publicationDate')}")
    regions = sorted(c for c in ri["regions"] if is_standard_region(c))
    only = os.environ.get("REGIONS")
    if only:
        regions = [r for r in regions if r in only.split(",")]
    out = os.path.join(OUT, "aws_ec2_ondemand.csv")
    done = set()
    if os.path.exists(out):
        with open(out) as f:
            done = {r[0] for r in csv.reader(f)}
    with open(out, "a", newline="") as f:
        w = csv.writer(f)
        if not done:
            w.writerow(["region", "version"] + KEEP)
        for code in regions:
            if code in done:
                continue
            rows = ec2_region(code, ri["regions"][code]["currentVersionUrl"])
            w.writerows(rows)
            f.flush()
            print(code, len(rows), flush=True)
            time.sleep(PAUSE)
    # EKS (small JSON per region)
    eidx_url = BASE + "/offers/v1.0/aws/AmazonEKS/current/region_index.json"
    ei = get_json(eidx_url)
    log("aws-eks-index", eidx_url, f"publicationDate={ei.get('publicationDate')}")
    with open(os.path.join(OUT, "aws_eks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["region", "usagetype", "operation", "description", "unit", "usd"])
        for code in sorted(c for c in ei["regions"] if is_standard_region(c)):
            url = BASE + ei["regions"][code]["currentVersionUrl"]
            d = get_json(url)
            log("aws-eks", url, "")
            for sku, prod in d["products"].items():
                a = prod.get("attributes", {})
                for term in d.get("terms", {}).get("OnDemand", {}).get(sku, {}).values():
                    for pd in term["priceDimensions"].values():
                        w.writerow([code, a.get("usagetype", ""), a.get("operation", ""), pd.get("description", ""),
                                    pd.get("unit", ""), pd["pricePerUnit"].get("USD", "")])
            time.sleep(1)


if __name__ == "__main__":
    main()
