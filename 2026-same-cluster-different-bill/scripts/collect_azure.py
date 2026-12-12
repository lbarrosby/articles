#!/usr/bin/env python3
"""Collect Azure retail VM prices (Consumption, USD) and AKS tier prices from the public Azure Retail Prices API.

Region list = every armRegionName that has a 'Virtual Machines' Consumption meter for Standard_D2s_v5.
For each region, only the series used in the study are requested (filter on productName).
Output: data/azure_vm.csv, data/azure_aks.csv, data/collection_log.csv (append).
Usage: nice python3 scripts/collect_azure.py OUTDIR
"""
import csv, json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

API = "https://prices.azure.com/api/retail/prices"
OUT = sys.argv[1] if len(sys.argv) > 1 else "data"
LOG = os.path.join(OUT, "collection_log.csv")
PAUSE = 1.5
SERIES = ["Dsv5", "Dasv5", "Dpsv5", "Esv5", "Easv5", "Epsv5", "FSv2", "Dlsv5", "Dsv6", "Dasv6", "Dpsv6", "Esv6", "Easv6"]
FIELDS = ["armRegionName", "location", "armSkuName", "skuName", "meterName", "productName", "type",
          "unitOfMeasure", "retailPrice", "currencyCode", "effectiveStartDate", "isPrimaryMeterRegion"]


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(source, url, note):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["utc_time", "source", "url", "note"])
        w.writerow([now(), source, url, note])


def fetch_all(flt, source):
    url = API + "?" + urllib.parse.urlencode({"$filter": flt, "currencyCode": "USD"}, quote_via=urllib.parse.quote)
    first, items = url, []
    while url:
        for attempt in range(5):
            try:
                with urllib.request.urlopen(url, timeout=120) as r:
                    d = json.load(r)
                break
            except Exception as e:  # rate limit or transient
                time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError(url)
        items += d.get("Items", [])
        url = d.get("NextPageLink")
        time.sleep(PAUSE)
    log(source, first, f"items={len(items)}")
    return items


def main():
    os.makedirs(OUT, exist_ok=True)
    probe = fetch_all("serviceName eq 'Virtual Machines' and armSkuName eq 'Standard_D2s_v5' and type eq 'Consumption'",
                      "azure-region-probe")
    regions = sorted({i["armRegionName"] for i in probe if i["armRegionName"]})
    print(len(regions), "regions", flush=True)
    series = " or ".join(f"productName eq 'Virtual Machines {s} Series'" for s in SERIES)
    with open(os.path.join(OUT, "azure_vm.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for reg in regions:
            items = fetch_all(f"serviceName eq 'Virtual Machines' and armRegionName eq '{reg}' and ({series})",
                              "azure-vm")
            for i in items:
                w.writerow([i.get(k, "") for k in FIELDS])
            f.flush()
            print(reg, len(items), flush=True)
    items = fetch_all("serviceName eq 'Azure Kubernetes Service'", "azure-aks")
    with open(os.path.join(OUT, "azure_aks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(FIELDS)
        for i in items:
            w.writerow([i.get(k, "") for k in FIELDS])


if __name__ == "__main__":
    main()
