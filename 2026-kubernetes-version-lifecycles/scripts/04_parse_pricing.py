#!/usr/bin/env python3
"""Extract the public per-cluster-hour prices of standard and extended Kubernetes version support
from the collected pricing pages (raw/pricing). Fails loudly if a pattern is not found.
Output data/pricing.csv: item, provider, value, unit, evidence, source_url, collected_at
Usage: 04_parse_pricing.py <raw dir> <data dir>"""
import csv, html, json, os, re, sys
RAW, OUT = sys.argv[1], sys.argv[2]
P = os.path.join(RAW, "pricing")
when = open(os.path.join(P, "COLLECTED_AT")).read().strip()
def text(f):
    t = open(os.path.join(P, f), encoding="utf-8", errors="replace").read()
    t = t.replace("\\u003c", "<").replace("\\u003e", ">").replace("\\u003d", "=")
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)))
rows = []
t = text("eks-pricing.html")
m = re.search(r"Standard Kubernetes version support \$(0\.\d+) per cluster per hour", t)
m2 = re.search(r"Extended Kubernetes version support \$(0\.\d+) per cluster per hour", t)
assert m and m2, "EKS patterns"
rows += [("standard_per_cluster_hour", "eks", m.group(1), m.group(0)[:160], "https://aws.amazon.com/eks/pricing/"),
         ("extended_total_per_cluster_hour", "eks", m2.group(1), m2.group(0)[:160], "https://aws.amazon.com/eks/pricing/")]
t = text("gke-pricing.html")
m = re.search(r"Priced at \$(0\.\d+) per cluster per hour\. The GKE extended period cluster management fee is in addition to the GKE cluster management fee at \$(0\.\d+) per cluster per hour, for a total of \$(0\.\d+)", t)
assert m, "GKE pattern"
rows += [("standard_per_cluster_hour", "gke", m.group(2), m.group(0)[:200], "https://cloud.google.com/kubernetes-engine/pricing"),
         ("extended_total_per_cluster_hour", "gke", m.group(3), m.group(0)[:200], "https://cloud.google.com/kubernetes-engine/pricing")]
d = json.load(open(os.path.join(P, "aks-retail-eastus.json")))
api = "https://prices.azure.com/api/retail/prices (serviceName 'Azure Kubernetes Service', region eastus)"
for i in d["Items"]:
    if i["productName"] == "Azure Kubernetes Service" and i["meterName"] == "Standard Uptime SLA":
        rows.append(("standard_per_cluster_hour", "aks", i["retailPrice"], f"{i['meterName']} {i['retailPrice']} {i['unitOfMeasure']}", api))
    if i["productName"] == "Azure Kubernetes Service" and i["meterName"] == "Standard Long Term Support":
        rows.append(("lts_meter_per_cluster_hour", "aks", i["retailPrice"], f"{i['meterName']} {i['retailPrice']} {i['unitOfMeasure']} from {i['effectiveStartDate'][:10]}", api))
vals = {(r[0], r[1]): float(r[2]) for r in rows}
std = {vals[("standard_per_cluster_hour", p)] for p in ("eks", "gke", "aks")}
ext = {vals[("extended_total_per_cluster_hour", p)] for p in ("eks", "gke")} | {vals[("lts_meter_per_cluster_hour", "aks")]}
assert len(std) == 1 and len(ext) == 1, (std, ext)
rows += [("standard_per_cluster_hour", "all", std.pop(), "identical across EKS, GKE, AKS Standard", ""),
         ("extended_total_per_cluster_hour", "all", list(ext)[0], "identical across EKS, GKE, AKS LTS meter", "")]
rows.append(("extended_premium_per_cluster_hour", "all", round(list(ext)[0] - vals[("standard_per_cluster_hour", "eks")], 2), "difference", ""))
with open(os.path.join(OUT, "pricing.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["item", "provider", "value", "unit", "evidence", "source_url", "collected_at"])
    for r in rows:
        w.writerow([r[0], r[1], r[2], "USD per cluster-hour", r[3], r[4], when])
for r in rows: print(r[:3])
