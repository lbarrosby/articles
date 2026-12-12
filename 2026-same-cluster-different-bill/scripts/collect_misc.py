#!/usr/bin/env python3
"""Collect small public price files: OCI price list API, AWS spot price feed and Spot Instance Advisor data,
and the official GKE pricing page (for the GKE cluster management fee, GCP nodes are out of scope).
Raw files go to RAWDIR (all are a few MB); every request is logged in OUTDIR/collection_log.csv.
Usage: nice python3 scripts/collect_misc.py RAWDIR OUTDIR
"""
import csv, os, sys, time, urllib.request
from datetime import datetime, timezone

RAW, OUT = sys.argv[1], sys.argv[2]
LOG = os.path.join(OUT, "collection_log.csv")
SOURCES = [
    ("oci-pricelist", "https://apexapps.oracle.com/pls/apex/cetools/api/v1/products/", "oci_products.json"),
    ("aws-spot-feed", "https://website.spot.ec2.aws.a2z.com/spot.js", "aws_spot.js"),
    ("aws-spot-advisor", "https://spot-bid-advisor.s3.amazonaws.com/spot-advisor-data.json", "aws_spot_advisor.json"),
    ("gke-pricing-page", "https://cloud.google.com/kubernetes-engine/pricing", "gke_pricing.html"),
    ("eks-pricing-page", "https://aws.amazon.com/eks/pricing/", "eks_pricing.html"),
    ("aks-pricing-page", "https://azure.microsoft.com/en-us/pricing/details/kubernetes-service/", "aks_pricing.html"),
    ("oke-pricing-page", "https://www.oracle.com/cloud/cloud-native/kubernetes-engine/pricing/", "oke_pricing.html"),
    ("oci-compute-pricing-page", "https://www.oracle.com/cloud/compute/pricing/", "oci_compute_pricing.html"),
]


def main():
    os.makedirs(RAW, exist_ok=True)
    for src, url, fn in SOURCES:
        t = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (research price snapshot)"})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                b = r.read()
            open(os.path.join(RAW, fn), "wb").write(b)
            note = f"bytes={len(b)}"
        except Exception as e:
            note = f"error={e}"
        with open(LOG, "a", newline="") as f:
            csv.writer(f).writerow([t, src, url, note])
        print(src, note, flush=True)
        time.sleep(3)


if __name__ == "__main__":
    main()
