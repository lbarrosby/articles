#!/usr/bin/env python3
"""Analysis for 'Same cluster, different bill'. Reads the collected price snapshots and writes
derived tables (data/), figures (paper/fig/) and every number quoted in the paper (paper/gen/numbers.tex).

Usage: nice python3 scripts/analyze.py ROOT     (ROOT contains data/ and paper/; run extract_raw.py first if raw/ was re-collected)
Only numpy, scipy and matplotlib are needed. Random seed fixed; bootstrap B=5000.
"""
import csv, json, math, os, re, sys
from collections import defaultdict
import numpy as np
from scipy import stats

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
D, RAW = os.path.join(ROOT, "data"), os.path.join(ROOT, "raw")
GEN, FIG = os.path.join(ROOT, "paper", "gen"), os.path.join(ROOT, "paper", "fig")
os.makedirs(GEN, exist_ok=True); os.makedirs(FIG, exist_ok=True)
RNG = np.random.default_rng(20261212)
B = 5000
HOURS = 730.0
NUM = {}


def put(key, val, fmt=None):
    if fmt is not None:
        val = format(val, fmt)
    NUM[key] = str(val)


def pct(x, nd=1):
    """ratio -> signed percent string"""
    return f"{(x - 1) * 100:.{nd}f}"


def boot_median_ci(x):
    x = np.asarray(x)
    if len(x) < 2:
        return (float(np.median(x)),) * 2
    idx = RNG.integers(0, len(x), size=(B, len(x)))
    m = np.median(x[idx], axis=1)
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def wilcoxon_rb(logr):
    """Wilcoxon signed-rank test on log ratios and matched-pairs rank-biserial correlation."""
    d = np.asarray(logr)
    d = d[np.abs(d) > 1e-12]
    if len(d) < 5:
        return float("nan"), float("nan"), len(d)
    ranks = stats.rankdata(np.abs(d))
    rp, rn = ranks[d > 0].sum(), ranks[d < 0].sum()
    rb = (rp - rn) / (rp + rn)
    p = stats.wilcoxon(d).pvalue
    return float(p), float(rb), len(d)


def fmt_p(p):
    if p != p:
        return "n/a"
    if p < 1e-4:
        return "$<10^{-4}$"
    return f"{p:.3f}"

# ----------------------------------------------------------------------------- area maps
AZ_AREA = {
    "US": "centralus eastus eastus2 eastus3 northcentralus southcentralus westcentralus westus westus2 westus3",
    "Canada": "canadacentral canadaeast",
    "LatAm": "brazilsouth brazilsoutheast chilecentral mexicocentral",
    "Europe": ("austriaeast belgiumcentral denmarkeast francecentral francesouth germanynorth germanywestcentral "
               "italynorth northeurope norwayeast norwaywest polandcentral spaincentral swedencentral swedensouth "
               "switzerlandnorth switzerlandwest uksouth ukwest westeurope luxembourg"),
    "APAC": ("australiacentral australiacentral2 australiaeast australiasoutheast centralindia eastasia japaneast "
             "japanwest jioindiacentral jioindiawest koreacentral koreasouth malaysiawest newzealandnorth southeastasia "
             "southeastasia3 southindia westindia indonesiacentral indiasouthcentral taiwannorth taiwannorthwest perth"),
    "MEA": "israelcentral israelnorthwest qatarcentral saudiarabiaeast southafricanorth southafricawest uaecentral uaenorth",
}
AZ_AREA = {r: a for a, rs in AZ_AREA.items() for r in rs.split()}


def aws_area(r):
    p = r.split("-")[0]
    return {"us": "US", "ca": "Canada", "mx": "LatAm", "sa": "LatAm", "eu": "Europe", "ap": "APAC",
            "me": "MEA", "il": "MEA", "af": "MEA"}[p]

AREAS = ["US", "Canada", "LatAm", "Europe", "APAC", "MEA"]
LATAM = {"aws": ["sa-east-1", "sa-west-1", "mx-central-1"],
         "azure": ["brazilsouth", "brazilsoutheast", "chilecentral", "mexicocentral"]}
REF = {"aws": "us-east-1", "azure": "eastus"}
SP = {"aws": "sa-east-1", "azure": "brazilsouth"}
LABEL = {"sa-east-1": "S\\~ao Paulo", "sa-west-1": "Chile", "mx-central-1": "Mexico",
         "brazilsouth": "Brazil South", "brazilsoutheast": "Brazil Southeast", "chilecentral": "Chile Central",
         "mexicocentral": "Mexico Central"}
KEYS = {"sa-east-1": "saeast", "sa-west-1": "sawest", "mx-central-1": "mxcentral", "brazilsouth": "brsouth",
        "brazilsoutheast": "brsoutheast", "chilecentral": "chile", "mexicocentral": "mexico"}

# ----------------------------------------------------------------------------- load AWS
def mem_gib(s):
    m = re.match(r"([\d.,]+)\s*GiB", s)
    return float(m.group(1).replace(",", "")) if m else float("nan")


def vendor_aws(proc):
    p = proc.lower()
    if "graviton" in p:
        return "arm"
    if "amd" in p:
        return "amd"
    if "intel" in p:
        return "intel"
    return "other"

aws = {}  # (region, sku) -> dict
for r in csv.DictReader(open(os.path.join(D, "aws_ec2_ondemand.csv"))):
    price = float(r["PricePerUnit"])
    if price <= 0:
        continue
    aws[(r["region"], r["Instance Type"])] = dict(
        price=price, vcpu=int(r["vCPU"]), mem=mem_gib(r["Memory"]), fam=r["Instance Type"].split(".")[0],
        vendor=vendor_aws(r["Physical Processor"]), cur=r["Current Generation"] == "Yes", version=r["version"])
AWS_REGIONS = sorted({k[0] for k in aws})
put("aws.nregions", len(AWS_REGIONS)); put("aws.nrows", len(aws))
put("aws.ntypes", len({k[1] for k in aws}))
put("aws.version", next(iter(aws.values()))["version"])

# ----------------------------------------------------------------------------- load Azure
AZ_SPEC_RATIO = {"Dlsv5": 2, "Dsv5": 4, "Esv5": 8, "Dasv5": 4, "Easv5": 8, "Dpsv5": 4, "Epsv5": 8}
AZ_VENDOR = {"Dlsv5": "intel", "Dsv5": "intel", "Esv5": "intel", "Dasv5": "amd", "Easv5": "amd",
             "Dpsv5": "arm", "Epsv5": "arm", "Dsv6": "intel", "Esv6": "intel", "Dasv6": "amd", "Easv6": "amd",
             "Dpsv6": "arm", "FSv2": "intel"}
az, az_spot = {}, {}
for r in csv.DictReader(open(os.path.join(D, "azure_vm.csv"))):
    reg = r["armRegionName"]
    if reg.startswith("usgov") or r["type"] != "Consumption" or r["currencyCode"] != "USD":
        continue
    if "Windows" in r["productName"]:
        continue
    series = r["productName"].replace("Virtual Machines ", "").replace(" Series", "")
    sku = r["armSkuName"]
    price = float(r["retailPrice"])
    if price <= 0 or "Low Priority" in r["meterName"]:
        continue
    m = re.match(r"Standard_[A-Z]+(\d+)", sku)
    vcpu = int(m.group(1)) if m else None
    constrained = "-" in sku
    rec = dict(price=price, series=series, vcpu=vcpu, constrained=constrained, vendor=AZ_VENDOR.get(series, "other"))
    if series in AZ_SPEC_RATIO and vcpu and not constrained and vcpu <= 16:
        rec["mem"] = AZ_SPEC_RATIO[series] * vcpu
    if r["meterName"].endswith("Spot"):
        az_spot[(reg, sku)] = rec
    else:
        az[(reg, sku)] = rec
AZ_REGIONS = sorted({k[0] for k in az})
put("az.nregions", len(AZ_REGIONS)); put("az.nrows", len(az)); put("az.nskus", len({k[1] for k in az}))
put("az.nspotrows", len(az_spot))
put("az.nseries", len({v["series"] for v in az.values()}))

# ----------------------------------------------------------------------------- load OCI
oci_rows = list(csv.DictReader(open(os.path.join(D, "oci_prices.csv"))))
put("oci.lastupdated", oci_rows[0]["list_last_updated"][:10])
put("oci.nitems", oci_rows[0]["list_n_items"])


def oci_usd(part):
    for it in oci_rows:
        if it["partNumber"] == part:
            return float(it["usd_payg_paid_rate"]), it["displayName"], it["metricName"]
    raise KeyError(part)

OCI = {}
for key, cpu_part, mem_part, vcpu_per_ocpu in [("intel", "B94176", "B94177", 2), ("amd", "B97384", "B97385", 2),
                                               ("arm", "B93297", "B93298", 1)]:
    c, cname, _ = oci_usd(cpu_part)
    m, mname, _ = oci_usd(mem_part)
    OCI[key] = dict(ocpu=c, vcpu=c / vcpu_per_ocpu, mem=m, cname=cname, mname=mname, vpo=vcpu_per_ocpu)
OKE_ENH = oci_usd("B96545")[0]
for k, v in OCI.items():
    put(f"oci.{k}.ocpu", v["ocpu"], ".4f"); put(f"oci.{k}.vcpu", v["vcpu"], ".4f"); put(f"oci.{k}.mem", v["mem"], ".4f")
put("oci.oke", OKE_ENH, ".2f")

# ----------------------------------------------------------------------------- control plane fees
eks = defaultdict(set)
for r in csv.DictReader(open(os.path.join(D, "aws_eks.csv"))):
    if r["usagetype"].endswith("AmazonEKS-Hours:perCluster"):
        eks["std"].add((r["region"], float(r["usd"])))
    if r["usagetype"].endswith("AmazonEKS-Hours:extendedSupport"):
        eks["ext"].add((r["region"], float(r["usd"])))
eks_std = {p for _, p in eks["std"]}; eks_ext = {p for _, p in eks["ext"]}
put("eks.std", min(eks_std), ".2f"); put("eks.std.nregions", len({r for r, _ in eks["std"]}))
put("eks.std.distinct", len(eks_std)); put("eks.ext", min(eks_ext) + min(eks_std), ".2f")
aks = defaultdict(set)
for r in csv.DictReader(open(os.path.join(D, "azure_aks.csv"))):
    if r["type"] != "Consumption" or r["armRegionName"].startswith("usgov"):
        continue
    if r["meterName"] == "Standard Uptime SLA":
        aks["std"].add((r["armRegionName"], float(r["retailPrice"])))
    if r["meterName"] == "Standard Long Term Support":
        aks["lts"].add((r["armRegionName"], float(r["retailPrice"])))
    if r["meterName"] == "Automatic Hosted Control Plane":
        aks["auto"].add((r["armRegionName"], float(r["retailPrice"])))
aks_std = {p for _, p in aks["std"]}
put("aks.std", min(aks_std), ".2f"); put("aks.std.nregions", len({r for r, _ in aks["std"]}))
put("aks.std.distinct", len(aks_std)); put("aks.lts", min({p for _, p in aks["lts"]}), ".2f")
put("aks.auto", min({p for _, p in aks["auto"]}), ".2f")
put("aks.auto.distinct", len({p for _, p in aks["auto"]}))
GKE_FEE = 0.10  # https://cloud.google.com/kubernetes-engine/pricing (snapshot in raw/gke_pricing.html)
put("gke.fee", GKE_FEE, ".2f")
CP = {"aws": min(eks_std), "azure": min(aks_std), "oci": OKE_ENH}
put("cp.month", CP["aws"] * HOURS, ".0f")

# ----------------------------------------------------------------------------- RQ1a: regional index per region
def region_index(prices, regions, ref, filt):
    out = {}
    refp = {s: v["price"] for (r, s), v in prices.items() if r == ref and filt(v)}
    for reg in regions:
        rat = [prices[(reg, s)]["price"] / p for s, p in refp.items() if (reg, s) in prices]
        if len(rat) < 5:
            continue
        rat = np.array(rat)
        med = float(np.median(rat))
        lo, hi = boot_median_ci(rat)
        within = float(np.mean(np.abs(rat / med - 1) <= 0.02))
        q1, q3 = np.percentile(rat, [25, 75])
        out[reg] = dict(n=len(rat), med=med, lo=lo, hi=hi, iqr=float(q3 - q1), within2=within, ratios=rat)
    return out

idx = {"aws": region_index(aws, AWS_REGIONS, REF["aws"], lambda v: v["cur"]),
       "azure": region_index(az, AZ_REGIONS, REF["azure"], lambda v: True)}
area_of = {"aws": aws_area, "azure": lambda r: AZ_AREA[r]}
with open(os.path.join(D, "region_index.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["provider", "region", "area", "n_skus", "median_ratio", "ci_lo", "ci_hi", "iqr", "share_within_2pct"])
    for p in idx:
        for reg, v in sorted(idx[p].items(), key=lambda kv: kv[1]["med"]):
            w.writerow([p, reg, area_of[p](reg), v["n"], f"{v['med']:.4f}", f"{v['lo']:.4f}", f"{v['hi']:.4f}", f"{v['iqr']:.4f}", f"{v['within2']:.3f}"])

for p in idx:
    meds = np.array([v["med"] for v in idx[p].values()])
    regs = list(idx[p].keys())
    put(f"{p}.idx.nreg", len(meds))
    put(f"{p}.idx.min", pct(meds.min())); put(f"{p}.idx.max", pct(meds.max()))
    put(f"{p}.idx.minreg", regs[int(meds.argmin())]); put(f"{p}.idx.maxreg", regs[int(meds.argmax())])
    put(f"{p}.idx.spread", meds.max() / meds.min(), ".2f")
    put(f"{p}.idx.cv", 100 * meds.std(ddof=1) / meds.mean(), ".1f")
    put(f"{p}.idx.median", pct(np.median(meds)))
    put(f"{p}.idx.n10", int(np.sum(meds >= 1.10))); put(f"{p}.idx.n20", int(np.sum(meds >= 1.20)))
    put(f"{p}.idx.nle1", int(np.sum(meds <= 1.0001)))
    put(f"{p}.idx.nsku_ref", max(v["n"] for v in idx[p].values()))
    w2 = np.array([v["within2"] for v in idx[p].values()])
    put(f"{p}.idx.within2.median", 100 * np.median(w2), ".0f")
    put(f"{p}.idx.within2.min", 100 * w2.min(), ".0f")
    # rank of Sao Paulo
    order = sorted(idx[p], key=lambda r: -idx[p][r]["med"])
    put(f"{p}.sp.rank", order.index(SP[p]) + 1)
    for a in AREAS:
        am = [v["med"] for r, v in idx[p].items() if area_of[p](r) == a]
        if am:
            put(f"{p}.area.{a}.median", pct(np.median(am))); put(f"{p}.area.{a}.n", len(am))
            put(f"{p}.area.{a}.min", pct(min(am))); put(f"{p}.area.{a}.max", pct(max(am)))
    # between-area effect: Kruskal-Wallis on region medians
    groups = [[v["med"] for r, v in idx[p].items() if area_of[p](r) == a] for a in AREAS]
    groups = [g for g in groups if len(g) >= 2]
    H, pk = stats.kruskal(*groups)
    n = len(meds); k = len(groups)
    eps2 = (H - k + 1) / (n - k)
    put(f"{p}.kw.H", H, ".1f"); put(f"{p}.kw.p", fmt_p(pk)); put(f"{p}.kw.eps2", max(eps2, 0), ".2f")
    put(f"{p}.kw.k", k)

# ----------------------------------------------------------------------------- RQ1b: implicit $/vCPU-h and $/GiB-h
GROUPS = {
    ("aws", "intel"): ["c7i", "m7i", "r7i"], ("aws", "amd"): ["c7a", "m7a", "r7a"], ("aws", "arm"): ["c7g", "m7g", "r7g"],
    ("azure", "intel"): ["Dlsv5", "Dsv5", "Esv5"], ("azure", "amd"): ["Dasv5", "Easv5"], ("azure", "arm"): ["Dpsv5", "Epsv5"],
}
unit_rows = []
for (p, ven), fams in GROUPS.items():
    regions = AWS_REGIONS if p == "aws" else AZ_REGIONS
    for reg in regions:
        X, y = [], []
        if p == "aws":
            for (r, s), v in aws.items():
                if r == reg and v["fam"] in fams and 2 <= v["vcpu"] <= 16:
                    X.append([v["vcpu"], v["mem"]]); y.append(v["price"])
        else:
            for (r, s), v in az.items():
                if r == reg and v["series"] in fams and "mem" in v and v["vcpu"] >= 2:
                    X.append([v["vcpu"], v["mem"]]); y.append(v["price"])
        if len(y) < 4 or len({x[1] / x[0] for x in X}) < 2:
            continue
        X, y = np.array(X, float), np.array(y)
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ coef
        r2 = 1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()
        unit_rows.append(dict(provider=p, vendor=ven, region=reg, area=area_of[p](reg), n=len(y),
                              vcpu=float(coef[0]), gib=float(coef[1]), r2=float(r2),
                              maxrel=float(np.max(np.abs(resid / y)))))
for ven, o in OCI.items():
    unit_rows.append(dict(provider="oci", vendor=ven, region="all", area="all", n=0, vcpu=o["vcpu"], gib=o["mem"], r2=1.0, maxrel=0.0))
with open(os.path.join(D, "unit_prices.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["provider", "vendor", "region", "area", "n_skus", "usd_per_vcpu_h", "usd_per_gib_h", "r2", "max_abs_rel_resid"])
    for u in unit_rows:
        w.writerow([u["provider"], u["vendor"], u["region"], u["area"], u["n"], f"{u['vcpu']:.6f}", f"{u['gib']:.6f}", f"{u['r2']:.5f}", f"{u['maxrel']:.4f}"])
put("unit.minr2", min(u["r2"] for u in unit_rows if u["provider"] != "oci"), ".4f")
put("unit.nfits", sum(1 for u in unit_rows if u["provider"] != "oci"))
put("unit.maxrel", 100 * max(u["maxrel"] for u in unit_rows if u["provider"] != "oci"), ".1f")
for (p, ven) in GROUPS:
    us = [u for u in unit_rows if u["provider"] == p and u["vendor"] == ven]
    v = np.array([u["vcpu"] for u in us]); g = np.array([u["gib"] for u in us])
    k = f"unit.{p}.{ven}"
    put(k + ".nreg", len(us))
    put(k + ".vcpu.min", 1000 * v.min(), ".2f"); put(k + ".vcpu.max", 1000 * v.max(), ".2f")
    put(k + ".vcpu.cv", 100 * v.std(ddof=1) / v.mean(), ".1f")
    put(k + ".gib.min", 1000 * g.min(), ".2f"); put(k + ".gib.max", 1000 * g.max(), ".2f")
    put(k + ".gib.cv", 100 * g.std(ddof=1) / g.mean(), ".1f")
    put(k + ".vcpu.spread", v.max() / v.min(), ".2f"); put(k + ".gib.spread", g.max() / g.min(), ".2f")
    ref = [u for u in us if u["region"] == REF[p]]; sp = [u for u in us if u["region"] == SP[p]]
    if ref:
        put(k + ".vcpu.ref", 1000 * ref[0]["vcpu"], ".2f"); put(k + ".gib.ref", 1000 * ref[0]["gib"], ".2f")
    if ref and sp:
        put(k + ".vcpu.sp", 1000 * sp[0]["vcpu"], ".2f"); put(k + ".gib.sp", 1000 * sp[0]["gib"], ".2f")
        put(k + ".vcpu.sprel", pct(sp[0]["vcpu"] / ref[0]["vcpu"])); put(k + ".gib.sprel", pct(sp[0]["gib"] / ref[0]["gib"]))
    # ratio GiB/vCPU price (how many GiB cost one vCPU)
    put(k + ".ratio.median", np.median(v / g), ".1f")
for ven, o in OCI.items():
    put(f"unit.oci.{ven}.vcpu", 1000 * o["vcpu"], ".2f"); put(f"unit.oci.{ven}.gib", 1000 * o["mem"], ".2f")
    put(f"unit.oci.{ven}.ratio", o["vcpu"] / o["mem"], ".1f")

# ----------------------------------------------------------------------------- RQ2: Latin American premium
lat_rows = []
for p, regs in LATAM.items():
    prices = aws if p == "aws" else az
    filt = (lambda v: v["cur"]) if p == "aws" else (lambda v: True)
    # cheapest US region per SKU as an alternative baseline
    us_regs = [r for r in (AWS_REGIONS if p == "aws" else AZ_REGIONS) if area_of[p](r) == "US"]
    for reg in regs:
        for base in ("ref", "cheapestus"):
            lr = []
            for (r, s), v in prices.items():
                if r != reg or not filt(v):
                    continue
                if base == "ref":
                    if (REF[p], s) not in prices:
                        continue
                    b = prices[(REF[p], s)]["price"]
                else:
                    bs = [prices[(u, s)]["price"] for u in us_regs if (u, s) in prices]
                    if not bs:
                        continue
                    b = min(bs)
                lr.append(math.log(v["price"] / b))
            lr = np.array(lr)
            if len(lr) < 5:
                continue
            ratios = np.exp(lr)
            lo, hi = boot_median_ci(ratios)
            pv, rb, nn = wilcoxon_rb(lr)
            row = dict(provider=p, region=reg, base=base, n=len(lr), med=float(np.median(ratios)), lo=lo, hi=hi,
                       gmean=float(np.exp(lr.mean())), share_higher=float(np.mean(lr > 1e-9)),
                       q1=float(np.percentile(ratios, 25)), q3=float(np.percentile(ratios, 75)),
                       mn=float(ratios.min()), mx=float(ratios.max()), p=pv, rb=rb)
            lat_rows.append(row)
            k = f"lat.{p}.{KEYS[reg]}.{base}"
            put(k + ".n", len(lr)); put(k + ".med", pct(row["med"])); put(k + ".lo", pct(lo)); put(k + ".hi", pct(hi))
            put(k + ".share", 100 * row["share_higher"], ".0f"); put(k + ".p", fmt_p(pv)); put(k + ".rb", rb, ".2f")
            put(k + ".min", pct(row["mn"])); put(k + ".max", pct(row["mx"]))
            put(k + ".q1", pct(row["q1"])); put(k + ".q3", pct(row["q3"]))
with open(os.path.join(D, "latam_premium.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["provider", "region", "baseline", "n_skus", "median_ratio", "ci_lo", "ci_hi", "geo_mean_ratio", "share_more_expensive", "q1", "q3", "min", "max", "wilcoxon_p", "rank_biserial"])
    for r in lat_rows:
        w.writerow([r["provider"], r["region"], r["base"], r["n"], f"{r['med']:.4f}", f"{r['lo']:.4f}", f"{r['hi']:.4f}", f"{r['gmean']:.4f}", f"{r['share_higher']:.3f}", f"{r['q1']:.4f}", f"{r['q3']:.4f}", f"{r['mn']:.4f}", f"{r['mx']:.4f}", f"{r['p']:.3g}", f"{r['rb']:.3f}"])

# Sao Paulo premium by vendor (AWS and Azure)
for p in ("aws", "azure"):
    prices = aws if p == "aws" else az
    for ven in ("intel", "amd", "arm"):
        lr = [math.log(v["price"] / prices[(REF[p], s)]["price"]) for (r, s), v in prices.items()
              if r == SP[p] and v["vendor"] == ven and (REF[p], s) in prices and (p != "aws" or v["cur"])]
        if len(lr) >= 5:
            put(f"sp.{p}.{ven}.med", pct(float(np.exp(np.median(lr))))); put(f"sp.{p}.{ven}.n", len(lr))

# matched Intel pairs: Sao Paulo multiplier on AWS vs Azure (2 GiB, 4 GiB and 8 GiB per vCPU)
for tag, a_sku, z_sku in (("c", "c7i.xlarge", "Standard_D4ls_v5"), ("m", "m7i.xlarge", "Standard_D4s_v5"),
                          ("r", "r7i.xlarge", "Standard_E4s_v5")):
    ra = aws[(SP["aws"], a_sku)]["price"] / aws[(REF["aws"], a_sku)]["price"]
    rz = az[(SP["azure"], z_sku)]["price"] / az[(REF["azure"], z_sku)]["price"]
    put(f"pair.{tag}.aws", pct(ra, 2)); put(f"pair.{tag}.az", pct(rz, 2))
    put(f"pair.{tag}.awssku", a_sku); put(f"pair.{tag}.azsku", z_sku.replace("Standard_", "").replace("_", "\\_"))

# ----------------------------------------------------------------------------- RQ3: reference cluster
NODE = {("aws", "intel"): "m7i.xlarge", ("aws", "amd"): "m7a.xlarge", ("aws", "arm"): "m7g.xlarge",
        ("azure", "intel"): "Standard_D4s_v5", ("azure", "amd"): "Standard_D4as_v5", ("azure", "arm"): "Standard_D4ps_v5"}
SIZES = [3, 10, 50]
cl_rows = []
for (p, ven), sku in NODE.items():
    prices = aws if p == "aws" else az
    for reg in (AWS_REGIONS if p == "aws" else AZ_REGIONS):
        if (reg, sku) not in prices:
            continue
        nh = prices[(reg, sku)]["price"]
        for n in SIZES:
            nodes = n * nh * HOURS
            cl_rows.append(dict(provider=p, vendor=ven, region=reg, area=area_of[p](reg), n=n, node_h=nh,
                                nodes=nodes, cp=CP[p] * HOURS, total=nodes + CP[p] * HOURS))
for ven, o in OCI.items():
    nh = 16 * o["mem"] + (4 / o["vpo"]) * o["ocpu"]
    for n in SIZES:
        nodes = n * nh * HOURS
        cl_rows.append(dict(provider="oci", vendor=ven, region="all", area="all", n=n, node_h=nh, nodes=nodes,
                            cp=CP["oci"] * HOURS, total=nodes + CP["oci"] * HOURS))
with open(os.path.join(D, "reference_cluster.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["provider", "vendor", "region", "area", "workers", "node_usd_h", "nodes_usd_month", "control_plane_usd_month", "total_usd_month"])
    for c in cl_rows:
        w.writerow([c["provider"], c["vendor"], c["region"], c["area"], c["n"], f"{c['node_h']:.5f}", f"{c['nodes']:.2f}", f"{c['cp']:.2f}", f"{c['total']:.2f}"])

for (p, ven), sku in NODE.items():
    k = f"cl.{p}.{ven}"
    put(k + ".sku", sku.replace("Standard_", "").replace("_", "\\_"))
    for n in SIZES:
        rs = [c for c in cl_rows if c["provider"] == p and c["vendor"] == ven and c["n"] == n]
        t = np.array([c["total"] for c in rs])
        lo = rs[int(t.argmin())]; hi = rs[int(t.argmax())]
        put(f"{k}.n{n}.nreg", len(rs))
        put(f"{k}.n{n}.min", lo["total"], ",.0f"); put(f"{k}.n{n}.max", hi["total"], ",.0f")
        put(f"{k}.n{n}.minreg", lo["region"]); put(f"{k}.n{n}.maxreg", hi["region"])
        put(f"{k}.n{n}.ratio", hi["total"] / lo["total"], ".2f")
        put(f"{k}.n{n}.median", np.median(t), ",.0f")
        put(f"{k}.n{n}.cpshare.min", 100 * lo["cp"] / hi["total"], ".1f")
        put(f"{k}.n{n}.cpshare.max", 100 * lo["cp"] / lo["total"], ".1f")
        ref = [c for c in rs if c["region"] == REF[p]]; sp = [c for c in rs if c["region"] == SP[p]]
        if ref:
            put(f"{k}.n{n}.ref", ref[0]["total"], ",.0f")
        if sp and ref:
            put(f"{k}.n{n}.sp", sp[0]["total"], ",.0f")
            put(f"{k}.n{n}.spdiff", sp[0]["total"] - ref[0]["total"], ",.0f")
            put(f"{k}.n{n}.sprel", pct(sp[0]["total"] / ref[0]["total"]))
            put(f"{k}.n{n}.sprelmin", pct(sp[0]["total"] / lo["total"]))
            put(f"{k}.n{n}.yeardiff", 12 * (sp[0]["total"] - ref[0]["total"]), ",.0f")
        # cheapest LatAm region
        lat = [c for c in rs if c["region"] in LATAM[p]]
        if lat:
            cl = min(lat, key=lambda c: c["total"])
            put(f"{k}.n{n}.latmin", cl["total"], ",.0f"); put(f"{k}.n{n}.latminreg", cl["region"])
for ven in OCI:
    for n in SIZES:
        c = [c for c in cl_rows if c["provider"] == "oci" and c["vendor"] == ven and c["n"] == n][0]
        put(f"cl.oci.{ven}.n{n}.total", c["total"], ",.0f")
        put(f"cl.oci.{ven}.n{n}.cpshare", 100 * c["cp"] / c["total"], ".1f")
    put(f"cl.oci.{ven}.node", [c for c in cl_rows if c["provider"] == "oci" and c["vendor"] == ven][0]["node_h"], ".4f")
for (p, ven), sku in NODE.items():
    put(f"cl.{p}.{ven}.noderef", (aws if p == "aws" else az)[(REF[p], sku)]["price"], ".4f")
    if (SP[p], sku) in (aws if p == "aws" else az):
        put(f"cl.{p}.{ven}.nodesp", (aws if p == "aws" else az)[(SP[p], sku)]["price"], ".4f")
# control-plane share at the reference region
for (p, ven), sku in NODE.items():
    for n in SIZES:
        c = [c for c in cl_rows if c["provider"] == p and c["vendor"] == ven and c["n"] == n and c["region"] == REF[p]][0]
        put(f"cl.{p}.{ven}.n{n}.cpshare", 100 * c["cp"] / c["total"], ".1f")
# Sao Paulo premium vs adding control planes: how many extra clusters' fees equal the SP premium (n=10, intel, aws)
# cross-provider cheapest in Sao Paulo vs US (intel, n=10)
for n in SIZES:
    for area_regs, tag in (({"aws": SP["aws"], "azure": SP["azure"]}, "sp"), ({"aws": REF["aws"], "azure": REF["azure"]}, "ref")):
        opts = []
        for (p, ven) in NODE:
            c = [c for c in cl_rows if c["provider"] == p and c["vendor"] == ven and c["n"] == n and c["region"] == area_regs[p]]
            if c:
                opts.append((c[0]["total"], f"{p}-{ven}"))
        for ven in OCI:
            c = [c for c in cl_rows if c["provider"] == "oci" and c["vendor"] == ven and c["n"] == n][0]
            opts.append((c["total"], f"oci-{ven}"))
        opts.sort()
        put(f"cross.{tag}.n{n}.best", opts[0][1]); put(f"cross.{tag}.n{n}.bestval", opts[0][0], ",.0f")
        put(f"cross.{tag}.n{n}.worst", opts[-1][1]); put(f"cross.{tag}.n{n}.worstval", opts[-1][0], ",.0f")
        put(f"cross.{tag}.n{n}.ratio", opts[-1][0] / opts[0][0], ".2f")

# ----------------------------------------------------------------------------- RQ4: spot snapshot
aws_spot = {(r["region"], r["instance_type"]): float(r["usd_per_hour"])
            for r in csv.DictReader(open(os.path.join(D, "aws_spot_linux.csv")))}
put("spot.aws.nrows", len(aws_spot)); put("spot.aws.nregions", len({k[0] for k in aws_spot}))
adv_rows = [r for r in csv.DictReader(open(os.path.join(D, "aws_spot_advisor.csv"))) if r["os"] == "Linux"]
ranges = {int(r["interruption_band_index"]): r["interruption_band_label"] for r in adv_rows}
adv = {(r["region"], r["instance_type"]): (int(r["interruption_band_index"]), int(r["savings_pct"])) for r in adv_rows}


def spot_analysis(p, od, sp, regions):
    rows = []
    for reg in regions:
        disc = []
        for (r, s), v in od.items():
            if r == reg and (r, s) in sp:
                disc.append(1 - sp[(r, s)] / v["price"])
        if len(disc) >= 5:
            disc = np.array(disc)
            rows.append(dict(provider=p, region=reg, area=area_of[p](reg), n=len(disc), med=float(np.median(disc)),
                             q1=float(np.percentile(disc, 25)), q3=float(np.percentile(disc, 75)),
                             neg=float(np.mean(disc < 0))))
    return rows

aws_spot_rec = {k: v for k, v in aws_spot.items() if k in aws and aws[k]["cur"]}
az_spot_p = {k: v["price"] for k, v in az_spot.items()}
sp_rows = spot_analysis("aws", {k: aws[k] for k in aws_spot_rec}, aws_spot_rec, AWS_REGIONS) + \
          spot_analysis("azure", az, az_spot_p, AZ_REGIONS)
with open(os.path.join(D, "spot_discount.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["provider", "region", "area", "n_skus", "median_discount", "q1", "q3", "share_spot_above_ondemand"])
    for r in sp_rows:
        w.writerow([r["provider"], r["region"], r["area"], r["n"], f"{r['med']:.4f}", f"{r['q1']:.4f}", f"{r['q3']:.4f}", f"{r['neg']:.4f}"])
for p in ("aws", "azure"):
    rs = [r for r in sp_rows if r["provider"] == p]
    m = np.array([r["med"] for r in rs])
    put(f"spot.{p}.nreg", len(rs)); put(f"spot.{p}.disc.min", 100 * m.min(), ".0f"); put(f"spot.{p}.disc.max", 100 * m.max(), ".0f")
    put(f"spot.{p}.disc.median", 100 * np.median(m), ".0f")
    put(f"spot.{p}.disc.minreg", rs[int(m.argmin())]["region"]); put(f"spot.{p}.disc.maxreg", rs[int(m.argmax())]["region"])
    put(f"spot.{p}.nsku", sum(r["n"] for r in rs))
    s = [r for r in rs if r["region"] == SP[p]]; rf = [r for r in rs if r["region"] == REF[p]]
    if s:
        put(f"spot.{p}.sp.disc", 100 * s[0]["med"], ".0f")
    if rf:
        put(f"spot.{p}.ref.disc", 100 * rf[0]["med"], ".0f")
    # dispersion of spot vs on-demand across regions for the reference node SKUs
    spd = aws_spot_rec if p == "aws" else az_spot_p
    od = aws if p == "aws" else az
    cvs_od, cvs_sp, ratios_sp, ratios_od = [], [], [], []
    for ven in ("intel", "amd", "arm"):
        sku = NODE[(p, ven)]
        regs = [r for r in (AWS_REGIONS if p == "aws" else AZ_REGIONS) if (r, sku) in spd and (r, sku) in od]
        a = np.array([od[(r, sku)]["price"] for r in regs]); b = np.array([spd[(r, sku)] for r in regs])
        put(f"spot.{p}.{ven}.nreg", len(regs))
        put(f"spot.{p}.{ven}.cv.od", 100 * a.std(ddof=1) / a.mean(), ".0f"); put(f"spot.{p}.{ven}.cv.spot", 100 * b.std(ddof=1) / b.mean(), ".0f")
        put(f"spot.{p}.{ven}.spread.od", a.max() / a.min(), ".2f"); put(f"spot.{p}.{ven}.spread.spot", b.max() / b.min(), ".2f")
        if (SP[p], sku) in spd and (REF[p], sku) in spd:
            put(f"spot.{p}.{ven}.sprel.spot", pct(spd[(SP[p], sku)] / spd[(REF[p], sku)]))
            put(f"spot.{p}.{ven}.sprel.od", pct(od[(SP[p], sku)]["price"] / od[(REF[p], sku)]["price"]))
            put(f"spot.{p}.{ven}.sp.disc", 100 * (1 - spd[(SP[p], sku)] / od[(SP[p], sku)]["price"]), ".0f")
            put(f"spot.{p}.{ven}.ref.disc", 100 * (1 - spd[(REF[p], sku)] / od[(REF[p], sku)]["price"]), ".0f")
    # Sao Paulo premium on spot prices over all common SKUs
    lr = [math.log(spd[(SP[p], s)] / spd[(REF[p], s)]) for (r, s) in spd if r == SP[p] and (REF[p], s) in spd]
    lr = np.array(lr)
    put(f"spot.{p}.sp.prem.n", len(lr)); put(f"spot.{p}.sp.prem.med", pct(float(np.exp(np.median(lr)))))
    lo, hi = boot_median_ci(np.exp(lr)); put(f"spot.{p}.sp.prem.lo", pct(lo)); put(f"spot.{p}.sp.prem.hi", pct(hi))
    put(f"spot.{p}.sp.prem.share", 100 * np.mean(lr > 0), ".0f")
# AWS spot advisor interruption bands for the reference nodes
for ven in ("intel", "amd", "arm"):
    sku = NODE[("aws", ven)]
    for reg, tag in ((SP["aws"], "sp"), (REF["aws"], "ref")):
        if (reg, sku) in adv:
            band, save = adv[(reg, sku)]
            put(f"adv.{ven}.{tag}.band", ranges[band].replace("%", "\\%")); put(f"adv.{ven}.{tag}.save", save)
        else:
            put(f"adv.{ven}.{tag}.band", "n/a"); put(f"adv.{ven}.{tag}.save", "n/a")
bands = defaultdict(list)
for (reg, sku), (band, save) in adv.items():
    bands[reg].append(band)
put("adv.nreg", len(bands))
sp_hi = np.mean(np.array(bands[SP["aws"]]) >= 3) if bands.get(SP["aws"]) else float("nan")
us_hi = np.mean(np.array(bands[REF["aws"]]) >= 3)
put("adv.sp.high", 100 * sp_hi, ".0f"); put("adv.ref.high", 100 * us_hi, ".0f")
put("adv.sp.n", len(bands[SP["aws"]])); put("adv.ref.n", len(bands[REF["aws"]]))
put("adv.highlabel", ranges[3].replace("%", "\\%"))

# ----------------------------------------------------------------------------- collection metadata
log = list(csv.DictReader(open(os.path.join(D, "collection_log.csv"))))
put("log.nreq", len(log))
put("log.first", min(r["utc_time"] for r in log).replace("T", " ").replace("Z", " UTC"))
put("log.last", max(r["utc_time"] for r in log).replace("T", " ").replace("Z", " UTC"))

# ----------------------------------------------------------------------------- tables
def tex_region(r):
    return LABEL.get(r, r)

with open(os.path.join(GEN, "tab_latam.tex"), "w") as f:
    for r in [x for x in lat_rows if x["base"] == "ref"]:
        prov = "AWS" if r["provider"] == "aws" else "Azure"
        f.write(f"{prov} & \\texttt{{{r['region']}}} & {r['n']} & {pct(r['med'])} & [{pct(r['lo'])}, {pct(r['hi'])}] & "
                f"{pct(r['q1'])} to {pct(r['q3'])} & {100 * r['share_higher']:.0f} & {r['rb']:.2f} \\\\\n")

with open(os.path.join(GEN, "tab_cluster.tex"), "w") as f:
    for (p, ven), sku in NODE.items():
        rs = [c for c in cl_rows if c["provider"] == p and c["vendor"] == ven and c["n"] == 10]
        t = {c["region"]: c["total"] for c in rs}
        lo = min(t, key=t.get); hi = max(t, key=t.get)
        prov = "AWS" if p == "aws" else "Azure"
        sps = f"{t[SP[p]]:,.0f}" if SP[p] in t else "n/a"
        f.write(f"{prov} & {ven} & \\texttt{{{sku.replace('Standard_', '').replace('_', chr(92) + '_')}}} & {len(rs)} & "
                f"{t[lo]:,.0f} (\\texttt{{{lo}}}) & {t[REF[p]]:,.0f} & {sps} & {t[hi]:,.0f} (\\texttt{{{hi}}}) \\\\\n")
    for ven in OCI:
        c = [c for c in cl_rows if c["provider"] == "oci" and c["vendor"] == ven and c["n"] == 10][0]
        shape = {"intel": "Standard3.Flex", "amd": "E5.Flex", "arm": "A1.Flex"}[ven]
        f.write(f"OCI & {ven} & \\texttt{{{shape}}} & all & \\multicolumn{{4}}{{c}}{{{c['total']:,.0f} in every region}} \\\\\n")

with open(os.path.join(GEN, "numbers.tex"), "w") as f:
    f.write("% generated by scripts/analyze.py -- do not edit by hand\n")
    for k in sorted(NUM):
        v = NUM[k].replace("_", "\\_") if "\\" not in NUM[k] and "$" not in NUM[k] else NUM[k]
        v = v.replace("-", "-") if not v.startswith("-") else "$-$" + v[1:]
        f.write(f"\\expandafter\\def\\csname res@{k}\\endcsname{{{v}}}\n")

# ----------------------------------------------------------------------------- figures
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "serif", "font.size": 7, "axes.linewidth": 0.5, "xtick.major.width": 0.5,
                     "ytick.major.width": 0.5, "pdf.fonttype": 42, "axes.spines.top": False, "axes.spines.right": False})
COL = {"US": "#257de0", "Canada": "#f47230", "LatAm": "#00b894", "Europe": "#f2a600", "APAC": "#ee7fac", "MEA": "#008a17"}
MRK = {"US": "o", "Canada": "s", "LatAm": "D", "Europe": "^", "APAC": "v", "MEA": "P"}
GRID = "#d9d9d9"

# Fig 1: regional index with CI, sorted, two panels
fig, axes = plt.subplots(2, 1, figsize=(3.45, 4.6))
for ax, p, title in zip(axes, ("aws", "azure"), ("AWS (reference: us-east-1)", "Azure (reference: eastus)")):
    items = sorted(idx[p].items(), key=lambda kv: kv[1]["med"])
    xs = np.arange(len(items))
    for i, (reg, v) in enumerate(items):
        a = area_of[p](reg)
        ax.plot([i, i], [100 * (v["lo"] - 1), 100 * (v["hi"] - 1)], color="#7f7f7f", lw=0.6, zorder=1)
        ax.scatter(i, 100 * (v["med"] - 1), s=10, marker=MRK[a], color=COL[a], edgecolor="white", linewidth=0.3, zorder=2)
        if reg in LATAM[p]:
            ax.annotate(reg, (i, 100 * (v["med"] - 1)), xytext=(-4, 6), textcoords="offset points", fontsize=5.5, ha="right")
    ax.axhline(0, color="#4d4d4d", lw=0.5)
    ax.set_xticks([]); ax.set_xlim(-1, len(items))
    ax.set_ylabel("Median price vs. reference (%)"); ax.set_title(title, fontsize=7)
    ax.grid(axis="y", color=GRID, lw=0.4); ax.set_axisbelow(True)
    ax.set_xlabel(f"{len(items)} regions, sorted by median price index")
handles = [plt.Line2D([], [], marker=MRK[a], color=COL[a], ls="", ms=4, label=a) for a in AREAS]
axes[0].legend(handles=handles, loc="upper left", fontsize=5.5, frameon=False, ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_index.pdf")); plt.close(fig)

# Fig 2: implicit unit prices
fig, axes = plt.subplots(2, 1, figsize=(3.45, 3.3), sharex=True)
VCOL = {"intel": "#257de0", "amd": "#f47230", "arm": "#00b894"}
VM = {"intel": "o", "amd": "s", "arm": "^"}
for ax, key, lab in zip(axes, ("vcpu", "gib"), ("USD per vCPU-hour ($\\times 10^{-3}$)", "USD per GiB-hour ($\\times 10^{-3}$)")):
    cats = [("aws", v) for v in ("intel", "amd", "arm")] + [("azure", v) for v in ("intel", "amd", "arm")] + [("oci", v) for v in ("intel", "amd", "arm")]
    for j, (p, ven) in enumerate(cats):
        us = [u for u in unit_rows if u["provider"] == p and u["vendor"] == ven]
        vals = np.array([1000 * u[key] for u in us])
        jit = (RNG.random(len(vals)) - 0.5) * 0.35
        ax.scatter(np.full(len(vals), j) + jit, vals, s=5, marker=VM[ven], color=VCOL[ven], alpha=0.8, linewidth=0)
        spv = [1000 * u[key] for u in us if u["region"] == SP.get(p)]
        if spv:
            ax.scatter([j], spv, s=22, marker="x", color="black", linewidth=0.7, zorder=3)
    ax.set_xticks(range(len(cats))); ax.set_xticklabels([f"{'Azure' if p == 'azure' else p.upper()}\n{v}" for p, v in cats], fontsize=5.5)
    ax.set_ylabel(lab, fontsize=6); ax.grid(axis="y", color=GRID, lw=0.4); ax.set_axisbelow(True); ax.set_ylim(bottom=0)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_unit.pdf")); plt.close(fig)

# Fig 3: reference cluster monthly cost, n=10
fig, ax = plt.subplots(figsize=(3.45, 2.3))
cats = [(p, v) for p in ("aws", "azure", "oci") for v in ("intel", "amd", "arm")]
for j, (p, ven) in enumerate(cats):
    rs = [c for c in cl_rows if c["provider"] == p and c["vendor"] == ven and c["n"] == 10]
    for c in rs:
        a = c["area"] if c["area"] in COL else None
        jit = (RNG.random() - 0.5) * 0.4 if p != "oci" else 0
        ax.scatter(j + jit, c["total"], s=7 if a else 18, marker=MRK.get(a, "*"), color=COL.get(a, "#6a4ce2"), linewidth=0, alpha=0.85)
    spc = [c["total"] for c in rs if c["region"] == SP.get(p)]
    if spc:
        ax.scatter([j], spc, s=26, marker="x", color="black", linewidth=0.8, zorder=3)
ax.set_xticks(range(len(cats))); ax.set_xticklabels([f"{'Azure' if p == 'azure' else p.upper()}\n{v}" for p, v in cats], fontsize=5)
ax.set_ylabel("USD per month (10 workers + control plane)", fontsize=6)
ax.grid(axis="y", color=GRID, lw=0.4); ax.set_axisbelow(True); ax.set_ylim(bottom=0)
handles = [plt.Line2D([], [], marker=MRK[a], color=COL[a], ls="", ms=3.5, label=a) for a in AREAS]
handles += [plt.Line2D([], [], marker="*", color="#6a4ce2", ls="", ms=5, label="OCI (all regions)"),
            plt.Line2D([], [], marker="x", color="black", ls="", ms=4, label="São Paulo")]
ax.legend(handles=handles, fontsize=4.8, frameon=False, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_cluster.pdf")); plt.close(fig)

# Fig 4: spot discount by region (median), AWS and Azure, grouped by area
fig, axes = plt.subplots(1, 2, figsize=(3.45, 1.9), sharey=True)
for ax, p in zip(axes, ("aws", "azure")):
    rs = [r for r in sp_rows if r["provider"] == p]
    for j, a in enumerate(AREAS):
        vals = [100 * r["med"] for r in rs if r["area"] == a]
        jit = (RNG.random(len(vals)) - 0.5) * 0.4
        ax.scatter(np.full(len(vals), j) + jit, vals, s=7, marker=MRK[a], color=COL[a], linewidth=0)
    for r in rs:
        if r["region"] == SP[p]:
            ax.scatter([AREAS.index("LatAm")], [100 * r["med"]], s=26, marker="x", color="black", linewidth=0.8, zorder=3)
    ax.set_xticks(range(len(AREAS))); ax.set_xticklabels(AREAS, rotation=45, fontsize=5)
    ax.set_title("AWS" if p == "aws" else "Azure", fontsize=7); ax.grid(axis="y", color=GRID, lw=0.4); ax.set_axisbelow(True)
axes[0].set_ylabel("Median spot discount (%)", fontsize=6)
fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig_spot.pdf")); plt.close(fig)

print(f"{len(NUM)} numbers written")
