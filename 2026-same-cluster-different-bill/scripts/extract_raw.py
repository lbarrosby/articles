#!/usr/bin/env python3
"""Turn the small raw snapshots (OCI price list JSON, AWS spot feed, AWS Spot Instance Advisor JSON) into
derived CSV files in data/, so that analyze.py only reads data/ and the raw files need not be redistributed.
Usage: python3 scripts/extract_raw.py ROOT
"""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
RAW, D = os.path.join(ROOT, "raw"), os.path.join(ROOT, "data")

oci = json.load(open(os.path.join(RAW, "oci_products.json")))
with open(os.path.join(D, "oci_prices.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["list_last_updated", "list_n_items", "partNumber", "displayName", "metricName", "serviceCategory",
                "usd_payg_paid_rate", "has_free_tier_range"])
    for it in oci["items"]:
        for c in it.get("currencyCodeLocalizations", []):
            if c["currencyCode"] != "USD":
                continue
            ps = [p for p in c["prices"] if p.get("model") == "PAY_AS_YOU_GO"]
            paid = [p for p in ps if p.get("value", 0) > 0]
            if not paid:
                continue
            w.writerow([oci["lastUpdated"], len(oci["items"]), it["partNumber"], it["displayName"],
                        it.get("metricName", ""), it.get("serviceCategory", ""), paid[-1]["value"], int(len(ps) > len(paid))])

txt = open(os.path.join(RAW, "aws_spot.js")).read()
js = json.loads(txt[txt.index("(") + 1: txt.rindex(")")])
with open(os.path.join(D, "aws_spot_linux.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["region", "instance_type", "usd_per_hour"])
    for reg in js["config"]["regions"]:
        for it in reg["instanceTypes"]:
            for sz in it["sizes"]:
                for vc in sz["valueColumns"]:
                    if vc["name"] == "linux":
                        try:
                            val = float(vc["prices"]["USD"])
                        except (ValueError, KeyError, TypeError):
                            continue
                        if val > 0:
                            w.writerow([reg["region"], sz["size"], val])

adv = json.load(open(os.path.join(RAW, "aws_spot_advisor.json")))
labels = {r["index"]: r["label"] for r in adv["ranges"]}
with open(os.path.join(D, "aws_spot_advisor.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["region", "os", "instance_type", "interruption_band_index", "interruption_band_label", "savings_pct"])
    for reg, d in adv["spot_advisor"].items():
        for os_, types in d.items():
            for t, e in types.items():
                w.writerow([reg, os_, t, e["r"], labels[e["r"]], e["s"]])
print("ok")
