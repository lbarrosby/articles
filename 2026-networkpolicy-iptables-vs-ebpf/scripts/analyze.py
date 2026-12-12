#!/usr/bin/env python3
"""Reproducible analysis for the NetworkPolicy iptables-vs-eBPF measurement study.

Standard library only. Reads data/raw (Fortio JSON, propagation CSV, per-run CSV/JSON)
and writes CSV tables, LaTeX tables, pgfplots .dat files and numbers.tex (one macro per
number used in the paper) into the output directories.

usage: python3 scripts/analyze.py [RAW_DIR] [OUT_DIR] [PAPER_GEN_DIR]
defaults: data/raw  data/derived  paper/gen   (relative to the repository root)
"""
import csv, json, math, os, random, re, statistics, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "raw")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "data", "derived")
GEN = sys.argv[3] if len(sys.argv) > 3 else os.path.join(ROOT, "paper", "gen")
os.makedirs(OUT, exist_ok=True); os.makedirs(GEN, exist_ok=True)

SEED = 20261211
NBOOT = 10000
LEVELS = [0, 10, 100, 1000]
# Sessions measured back-to-back (interleaved A,B,A,B) form the primary comparison.
# December sessions of the interleaved campaign, in chronological order. A run is "contended" if steal time on
# either node is >= STEAL_LIMIT % of vCPU time during the run. A session with no contended run is "clean".
# The primary comparison pools the clean sessions of each configuration; sessions with contended runs are
# "disturbed" and are reported separately, with sensitivity analyses. (Rule fixed after session B2, before B3.)
CAMPAIGN = ["A2", "B", "A3", "B2", "B3", "B4"]
STEAL_LIMIT = 5.0
PRIMARY = {"A": [], "B": []}   # filled in after loading the data
DISTURBED = []
HISTORICAL = ["A"]          # first session of configuration A, measured on 2026-11-29
EXTRAS = ["B-l7", "B-tet"]  # optional extra configurations on the Cilium cluster


# ---------------------------------------------------------------- statistics helpers
def quantile(xs, q):
    """Linear-interpolation quantile (type 7), q in [0,1]."""
    s = sorted(xs); n = len(s)
    if n == 1: return s[0]
    h = (n - 1) * q; lo = int(math.floor(h)); hi = min(lo + 1, n - 1)
    return s[lo] + (h - lo) * (s[hi] - s[lo])


def desc(xs):
    xs = [x for x in xs if x is not None]
    if not xs: return None
    return dict(n=len(xs), mean=statistics.fmean(xs), median=statistics.median(xs),
                sd=statistics.stdev(xs) if len(xs) > 1 else 0.0, min=min(xs), max=max(xs),
                q1=quantile(xs, .25), q3=quantile(xs, .75))


def mwu(a, b):
    """Two-sided Mann-Whitney U test. Exact null distribution when there are no ties and
    both samples have <= 20 observations; otherwise normal approximation with tie and
    continuity correction. Returns (U_b, p, method, A12) where U_b counts pairs with
    b > a (ties count 0.5) and A12 = U_b / (n_a * n_b) is the Vargha-Delaney effect size
    (probability that a random B observation exceeds a random A observation)."""
    na, nb = len(a), len(b)
    ub = sum((1.0 if y > x else 0.5 if y == x else 0.0) for x in a for y in b)
    ties = len(set(a) | set(b)) < na + nb
    a12 = ub / (na * nb)
    if not ties and na <= 20 and nb <= 20:
        # count[u] = number of arrangements with statistic u (classic recurrence)
        memo = {}
        def cnt(n, m):
            if (n, m) in memo: return memo[(n, m)]
            if n == 0 or m == 0: r = [1]
            else:
                x = cnt(n - 1, m); y = cnt(n, m - 1)
                r = [0] * (n * m + 1)
                for i, v in enumerate(x): r[i + m] += v
                for i, v in enumerate(y): r[i] += v
            memo[(n, m)] = r; return r
        dist = cnt(nb, na); tot = sum(dist); u = int(round(ub))
        lo = sum(dist[:u + 1]) / tot; hi = sum(dist[u:]) / tot
        return ub, min(1.0, 2 * min(lo, hi)), "exact", a12
    allv = sorted(a + b); n = na + nb
    tcount = defaultdict(int)
    for v in allv: tcount[v] += 1
    tie = sum(t ** 3 - t for t in tcount.values())
    mu = na * nb / 2.0
    sig = math.sqrt(na * nb / 12.0 * ((n + 1) - tie / (n * (n - 1))))
    if sig == 0: return ub, 1.0, "normal", a12
    z = (abs(ub - mu) - 0.5) / sig
    p = math.erfc(max(z, 0) / math.sqrt(2))
    return ub, min(1.0, p), "normal", a12


def boot_rel(groups_a, groups_b, stat=statistics.fmean, rng=None):
    """Percentile bootstrap CI (95%) for the relative difference stat(B)/stat(A)-1.
    Resampling is stratified by session: runs are resampled with replacement inside
    each session and then pooled."""
    rng = rng or random.Random(SEED)
    out = []
    for _ in range(NBOOT):
        ra = [rng.choice(g) for g in groups_a for _ in g]
        rb = [rng.choice(g) for g in groups_b for _ in g]
        sa = stat(ra)
        if sa: out.append(stat(rb) / sa - 1.0)
    out.sort()
    return out[int(0.025 * len(out))], out[int(0.975 * len(out)) - 1]


def holm(ps):
    idx = sorted(range(len(ps)), key=lambda i: ps[i]); m = len(ps); adj = [0.0] * m; run = 0.0
    for k, i in enumerate(idx):
        run = max(run, min(1.0, (m - k) * ps[i])); adj[i] = run
    return adj


def hist_percentile(h, pct):
    """Percentile from a Fortio histogram by linear interpolation inside the bucket."""
    total = h["Count"]; acc = 0; prev = 0.0
    for b in h["Data"]:
        acc += b["Count"]; perc = 100.0 * acc / total
        if perc >= pct:
            return b["Start"] + (pct - prev) * (b["End"] - b["Start"]) / (perc - prev)
        prev = perc
    return h["Max"]


# ---------------------------------------------------------------- load raw data
def load_csv(path):
    if not os.path.exists(path): return []
    return list(csv.DictReader(open(path, newline="")))

extra = {}   # (cfgdir, kind, rep) -> row with cpu/mem/steal measured by bench.py
for f in ("resultados.csv", "resultados-v2.csv"):
    for r in load_csv(os.path.join(RAW, f)):
        extra[(r["config"], r["kind"], int(r["rep"]))] = r

runs = []; valid = []
dirs = sorted(d for d in os.listdir(RAW) if os.path.isdir(os.path.join(RAW, d)))
for d in dirs:
    m = re.match(r"^([AB](?:\d*|K))-(np(\d+)|l7|tet)$", d)
    if not m: continue
    session = m.group(1) if m.group(3) is not None else d
    np_ = int(m.group(3)) if m.group(3) is not None else None
    for fn in sorted(os.listdir(os.path.join(RAW, d))):
        mm = re.match(r"^(lat|tput)-(\d+)\.json$", fn)
        if not mm: continue
        kind, rep = mm.group(1), int(mm.group(2))
        j = json.load(open(os.path.join(RAW, d, fn))); h = j["DurationHistogram"]
        rep_p = {x["Percentile"]: x["Value"] for x in h["Percentiles"]}
        for pc, v in rep_p.items():
            mine = hist_percentile(h, pc)
            valid.append((d, fn, pc, v, mine, abs(mine - v) / v if v else 0.0))
        ok = j.get("RetCodes", {}).get("200", 0)
        e = extra.get((d, kind, rep), {})
        fl = lambda k: float(e[k]) if e.get(k) not in (None, "") else None
        runs.append(dict(session=session, config=session[0], np=np_, dir=d, kind=kind, rep=rep,
                         start=j["StartTime"], threads=j["NumThreads"], fortio=j["Version"],
                         requested_qps=j["RequestedQPS"], duration_s=j["ActualDuration"] / 1e9,
                         qps=j["ActualQPS"], count=h["Count"], errors=h["Count"] - ok,
                         avg_ms=h["Avg"] * 1e3, p50_ms=hist_percentile(h, 50) * 1e3,
                         p95_ms=hist_percentile(h, 95) * 1e3, p99_ms=hist_percentile(h, 99) * 1e3,
                         p999_ms=hist_percentile(h, 99.9) * 1e3, max_ms=h["Max"] * 1e3,
                         cpu_cp=fl("cpu_cp"), cpu_w1=fl("cpu_w1"), mem_cp=fl("mem_cp"), mem_w1=fl("mem_w1"),
                         steal_cp=fl("steal_cp"), steal_w1=fl("steal_w1"), host_load1=fl("host_load1"),
                         t0=fl("inicio"), t1=fl("fim")))
for r in runs:
    r["cpu_sum"] = (r["cpu_cp"] + r["cpu_w1"]) if r["cpu_cp"] is not None else None
    # CPU cost per request: busy vCPU-seconds (both nodes, 2 vCPU each) per 1000 requests
    r["cpu_ms_per_req"] = (r["cpu_sum"] / 100.0 * 2 * 1000.0 / r["qps"]) if r["cpu_sum"] is not None else None

props = []
for r in load_csv(os.path.join(RAW, "propagacao.csv")):
    m = re.match(r"^([AB]\d*)-np(\d+)$", r["config"])
    if not m: continue
    v = r["propagacao_ms"]
    meta = os.path.join(RAW, r["config"], f"prop-{r['acao']}-{r['rep']}.meta.json")
    load = json.load(open(meta)).get("host_load1") if os.path.exists(meta) else None
    props.append(dict(session=m.group(1), config=m.group(1)[0], np=int(m.group(2)), action=r["acao"],
                      rep=int(r["rep"]), ms=float(v) if v not in ("", "None") else None, host_load1=load))

sessions = sorted({r["session"] for r in runs})
for s_ in CAMPAIGN:
    rs_ = [r for r in runs if r["session"] == s_]
    if not rs_: continue
    if len(rs_) == 40 and all(max(r["steal_cp"], r["steal_w1"]) < STEAL_LIMIT for r in rs_): PRIMARY[s_[0]].append(s_)
    else: DISTURBED.append(s_)
print("sessions found:", sessions, "| primary:", PRIMARY, "| disturbed:", DISTURBED)

# ---------------------------------------------------------------- per-run CSVs
RUNF = ["session", "config", "np", "kind", "rep", "start", "threads", "requested_qps", "duration_s", "qps",
        "count", "errors", "avg_ms", "p50_ms", "p95_ms", "p99_ms", "p999_ms", "max_ms", "cpu_cp", "cpu_w1",
        "cpu_sum", "cpu_ms_per_req", "mem_cp", "mem_w1", "steal_cp", "steal_w1", "host_load1", "fortio"]
with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=RUNF, extrasaction="ignore"); w.writeheader()
    for r in runs: w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
with open(os.path.join(OUT, "propagation.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["session", "config", "np", "action", "rep", "ms", "host_load1"]); w.writeheader(); w.writerows(props)
with open(os.path.join(OUT, "percentile_validation.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["dir", "file", "percentile", "fortio_s", "recomputed_s", "rel_dev"])
    for v in valid: w.writerow(v)
max_dev = max(v[5] for v in valid) if valid else 0.0

# ---------------------------------------------------------------- metric extraction
METRICS = {  # key -> (kind filter, field, unit, decimals)
    "lat_avg": ("lat", "avg_ms", "ms", 2), "lat_p50": ("lat", "p50_ms", "ms", 2), "lat_p95": ("lat", "p95_ms", "ms", 2),
    "lat_p99": ("lat", "p99_ms", "ms", 2), "lat_p999": ("lat", "p999_ms", "ms", 2),
    "lat_cpu_cp": ("lat", "cpu_cp", "%", 1), "lat_cpu_w1": ("lat", "cpu_w1", "%", 1), "lat_cpu_sum": ("lat", "cpu_sum", "%", 1),
    "lat_cpu_req": ("lat", "cpu_ms_per_req", "ms", 3),
    "lat_mem_cp": ("lat", "mem_cp", "MiB", 0), "lat_mem_w1": ("lat", "mem_w1", "MiB", 0),
    "lat_steal_cp": ("lat", "steal_cp", "%", 2), "lat_steal_w1": ("lat", "steal_w1", "%", 2), "lat_load": ("lat", "host_load1", "", 1),
    "tput_qps": ("tput", "qps", "req/s", 0), "tput_p50": ("tput", "p50_ms", "ms", 2), "tput_p99": ("tput", "p99_ms", "ms", 2),
    "tput_cpu_cp": ("tput", "cpu_cp", "%", 1), "tput_cpu_w1": ("tput", "cpu_w1", "%", 1), "tput_cpu_sum": ("tput", "cpu_sum", "%", 1),
    "tput_cpu_req": ("tput", "cpu_ms_per_req", "ms", 3),
    "tput_mem_cp": ("tput", "mem_cp", "MiB", 0), "tput_mem_w1": ("tput", "mem_w1", "MiB", 0),
    "tput_steal_cp": ("tput", "steal_cp", "%", 2), "tput_steal_w1": ("tput", "steal_w1", "%", 2), "tput_load": ("tput", "host_load1", "", 1),
    "prop_allow": ("prop", "allow", "ms", 0), "prop_revoke": ("prop", "revoke", "ms", 0),
}


def values(metric, session, np_):
    kind, field = METRICS[metric][0], METRICS[metric][1]
    if kind == "prop":
        return [p["ms"] for p in props if p["session"] == session and p["np"] == np_ and p["action"] == field and p["ms"] is not None]
    return [r[field] for r in runs if r["session"] == session and r["np"] == np_ and r["kind"] == kind and r[field] is not None]


def group_values(metric, sess_list, np_):
    return [g for g in (values(metric, s, np_) for s in sess_list) if g]

# ---------------------------------------------------------------- summaries
NUM = {}   # key -> formatted string for numbers.tex


def fmt(v, dec):
    if v is None: return "n/a"
    if dec == 0: return f"{v:,.0f}".replace(",", "\\,")
    return f"{v:.{dec}f}"


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def pct(x, dec=1):
    return f"{100 * x:+.{dec}f}"

summary_rows = []
groups = [(s, [s]) for s in sessions if re.match(r"^[AB](\d*|K)$", s)] + [("pool" + c, ss) for c, ss in PRIMARY.items() if ss]
for metric, (kind, field, unit, dec) in METRICS.items():
    for gname, sess_list in groups:
        for np_ in LEVELS:
            vals = [v for g in group_values(metric, sess_list, np_) for v in g]
            d = desc(vals)
            if not d: continue
            summary_rows.append(dict(metric=metric, unit=unit, group=gname, np=np_, **{k: round(v, 4) if isinstance(v, float) else v for k, v in d.items()}))
            for k in ("mean", "median", "sd", "min", "max", "q1", "q3"):
                NUM[f"{metric}.{gname}.np{np_}.{k}"] = fmt(d[k], dec)
            NUM[f"{metric}.{gname}.np{np_}.n"] = str(d["n"])
            if d["mean"]: NUM[f"{metric}.{gname}.np{np_}.cv"] = f"{100 * d['sd'] / d['mean']:.1f}"
with open(os.path.join(OUT, "summary.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["metric", "unit", "group", "np", "n", "mean", "median", "sd", "min", "max", "q1", "q3"]); w.writeheader(); w.writerows(summary_rows)

# ---------------------------------------------------------------- A vs B comparison (primary sessions)
COMPARE = ["lat_avg", "lat_p50", "lat_p95", "lat_p99", "tput_qps", "prop_allow", "prop_revoke",
           "lat_cpu_cp", "lat_cpu_w1", "lat_cpu_sum", "tput_cpu_req", "lat_mem_cp", "lat_mem_w1"]
cmp_rows = []
rng = random.Random(SEED)
if PRIMARY["A"] and PRIMARY["B"]:
    for metric in COMPARE:
        for np_ in LEVELS:
            ga, gb = group_values(metric, PRIMARY["A"], np_), group_values(metric, PRIMARY["B"], np_)
            if not ga or not gb: continue
            a = [v for g in ga for v in g]; b = [v for g in gb for v in g]
            u, p, method, a12 = mwu(a, b)
            lo, hi = boot_rel(ga, gb, rng=rng)
            cmp_rows.append(dict(metric=metric, np=np_, n_a=len(a), n_b=len(b), median_a=statistics.median(a), median_b=statistics.median(b),
                                 mean_a=statistics.fmean(a), mean_b=statistics.fmean(b),
                                 rel_median=statistics.median(b) / statistics.median(a) - 1, rel_mean=statistics.fmean(b) / statistics.fmean(a) - 1,
                                 ci_lo=lo, ci_hi=hi, U=u, p=p, method=method, A12=a12))
    adj = holm([r["p"] for r in cmp_rows])
    for r, q in zip(cmp_rows, adj):
        r["p_holm"] = q
        k = f"cmp.{r['metric']}.np{r['np']}"
        NUM[k + ".relmedian"] = pct(r["rel_median"]); NUM[k + ".relmean"] = pct(r["rel_mean"])
        NUM[k + ".cilo"] = pct(r["ci_lo"]); NUM[k + ".cihi"] = pct(r["ci_hi"])
        NUM[k + ".p"] = fmt_p(r["p"]); NUM[k + ".pholm"] = fmt_p(r["p_holm"]); NUM[k + ".a12"] = f"{r['A12']:.2f}"
        NUM[k + ".method"] = r["method"]
    NUM["cmp.ntests"] = str(len(cmp_rows))
with open(os.path.join(OUT, "compare_A_vs_B.csv"), "w", newline="") as fh:
    f = ["metric", "np", "n_a", "n_b", "median_a", "median_b", "mean_a", "mean_b", "rel_median", "rel_mean", "ci_lo", "ci_hi", "U", "p", "p_holm", "method", "A12"]
    w = csv.DictWriter(fh, fieldnames=f); w.writeheader()
    for r in cmp_rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})

# ---------------------------------------------------------------- sensitivity: disturbed session and contended runs
def contended(r): return r["steal_cp"] is not None and max(r["steal_cp"], r["steal_w1"]) >= STEAL_LIMIT
for s_ in sessions:
    rs = [r for r in runs if r["session"] == s_ and r["steal_cp"] is not None]
    if rs:
        NUM[f"sessinfo.{s_}.contended"] = str(sum(1 for r in rs if contended(r))); NUM[f"sessinfo.{s_}.stealmaxrun"] = f"{max(max(r['steal_cp'], r['steal_w1']) for r in rs):.1f}"
# scheduled backups of other VMs on the hypervisor (I/O load): flag runs and propagation measurements that overlap
bw = []
bp = os.path.join(RAW, "backup-windows.txt")
if os.path.exists(bp):
    for l in open(bp):
        f_ = l.split()
        if len(f_) >= 2 and f_[0].isdigit() and f_[1].isdigit(): bw.append((int(f_[0]), int(f_[1])))
def in_backup(t0, t1): return any(t0 <= b and t1 >= a_ for a_, b in bw)
for s_ in sessions:
    rs = [r for r in runs if r["session"] == s_ and r["t0"]]
    NUM[f"sessinfo.{s_}.inbackup"] = str(sum(1 for r in rs if in_backup(r["t0"], r["t1"])))
    pm = 0
    for d_ in dirs:
        if d_.startswith(s_ + "-np"):
            for fn in os.listdir(os.path.join(RAW, d_)):
                if fn.endswith(".meta.json"):
                    t = json.load(open(os.path.join(RAW, d_, fn)))["t_apply"]
                    pm += 1 if in_backup(t - 4, t + 21) else 0
    NUM[f"sessinfo.{s_}.propinbackup"] = str(pm)
NUM["meta.steal_limit"] = f"{STEAL_LIMIT:.0f}"
NUM["meta.primaryA"] = "+".join(PRIMARY["A"]); NUM["meta.primaryB"] = "+".join(PRIMARY["B"]); NUM["meta.disturbed"] = ", ".join(DISTURBED)
for c in "AB":
    NUM[f"meta.n{c}"] = str(5 * len(PRIMARY[c]))
dec = [r for r in runs if r["session"] in CAMPAIGN]
cr = [r for r in dec if contended(r)]
if cr:
    NUM["derived.contended_min_qps"] = fmt(min(r["qps"] for r in cr if r["kind"] == "tput"), 0)
    NUM["derived.contended_max_p50"] = f"{max(r['p50_ms'] for r in cr if r['kind'] == 'lat'):.2f}"
pre = [max(r["steal_cp"], r["steal_w1"]) for r in runs if r["session"] in ("A2", "B", "A3")]
if pre: NUM["derived.steal_pre_b2"] = f"{max(pre):.1f}"
NUM["meta.dec_runs"] = str(len(dec)); NUM["meta.dec_contended"] = str(sum(1 for r in dec if contended(r)))
sens_rows = []
if PRIMARY["A"] and PRIMARY["B"]:
    allB = [x for x in ("B", "B2", "B3", "B4") if x in sessions]
    for metric in ("lat_p50", "lat_p95", "lat_p99", "tput_qps", "prop_allow", "prop_revoke", "lat_cpu_cp", "lat_cpu_w1", "tput_cpu_req"):
        kind, field = METRICS[metric][0], METRICS[metric][1]
        for np_ in LEVELS:
            ga = group_values(metric, PRIMARY["A"], np_)
            if not ga: continue
            a_ = [v for g in ga for v in g]
            variants = {"all": group_values(metric, allB, np_), "planned": group_values(metric, [x for x in ("B", "B2") if x in sessions], np_)}
            if "A" in sessions and values(metric, "A", np_):
                va, vb = values(metric, "A", np_), [v for g in group_values(metric, PRIMARY["B"], np_) for v in g]
                NUM[f"sens.novA.{metric}.np{np_}.relmean"] = pct(statistics.fmean(vb) / statistics.fmean(va) - 1)
            if kind != "prop":
                variants["clean"] = [g for g in ([r[field] for r in runs if r["session"] == x and r["np"] == np_ and r["kind"] == kind and not contended(r)] for x in allB) if g]
            for vname, gb in variants.items():
                if not gb: continue
                b_ = [v for g in gb for v in g]
                u, p, method, a12 = mwu(a_, b_); lo, hi = boot_rel(ga, gb, rng=rng)
                sens_rows.append(dict(variant=vname, metric=metric, np=np_, n_a=len(a_), n_b=len(b_), rel_mean=statistics.fmean(b_) / statistics.fmean(a_) - 1, ci_lo=lo, ci_hi=hi, p=p, A12=a12))
                k = f"sens.{vname}.{metric}.np{np_}"
                NUM[k + ".relmean"] = pct(statistics.fmean(b_) / statistics.fmean(a_) - 1); NUM[k + ".cilo"] = pct(lo); NUM[k + ".cihi"] = pct(hi); NUM[k + ".p"] = fmt_p(p); NUM[k + ".nb"] = str(len(b_))
with open(os.path.join(OUT, "sensitivity.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["variant", "metric", "np", "n_a", "n_b", "rel_mean", "ci_lo", "ci_hi", "p", "A12"]); w.writeheader()
    for r in sens_rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})

# ---------------------------------------------------------------- scaling inside each configuration (np N vs np 0 / np 10)
scale_rows = []
for c, sess in PRIMARY.items():
    if not sess: continue
    for metric, base in (("lat_p50", 0), ("lat_p95", 0), ("lat_p99", 0), ("lat_avg", 0), ("tput_qps", 0), ("lat_cpu_sum", 0), ("lat_cpu_w1", 0),
                         ("tput_cpu_req", 0), ("prop_allow", 10), ("prop_revoke", 10)):
        gbase = group_values(metric, sess, base)
        if not gbase: continue
        for np_ in LEVELS:
            if np_ <= base: continue
            g = group_values(metric, sess, np_)
            if not g: continue
            a = [v for x in gbase for v in x]; b = [v for x in g for v in x]
            u, p, method, a12 = mwu(a, b); lo, hi = boot_rel(gbase, g, rng=rng)
            row = dict(config=c, metric=metric, base=base, np=np_, median_base=statistics.median(a), median_np=statistics.median(b),
                       rel_median=statistics.median(b) / statistics.median(a) - 1, rel_mean=statistics.fmean(b) / statistics.fmean(a) - 1,
                       ci_lo=lo, ci_hi=hi, p=p, method=method, A12=a12)
            scale_rows.append(row)
adj = holm([r["p"] for r in scale_rows]) if scale_rows else []
for r, q in zip(scale_rows, adj):
    r["p_holm"] = q
    k = f"scale.{r['metric']}.{r['config']}.np{r['np']}"
    NUM[k + ".relmedian"] = pct(r["rel_median"]); NUM[k + ".relmean"] = pct(r["rel_mean"]); NUM[k + ".cilo"] = pct(r["ci_lo"]); NUM[k + ".cihi"] = pct(r["ci_hi"])
    NUM[k + ".p"] = fmt_p(r["p"]); NUM[k + ".pholm"] = fmt_p(r["p_holm"]); NUM[k + ".a12"] = f"{r['A12']:.2f}"
NUM["scale.ntests"] = str(len(scale_rows))
dp = [r["p_holm"] for r in scale_rows if r["metric"] in ("lat_p50", "lat_p95", "lat_p99", "lat_avg", "tput_qps")]
if dp: NUM["scale.minp_datapath"] = fmt_p(min(dp)); NUM["scale.minp_datapath_raw"] = fmt_p(min(r["p"] for r in scale_rows if r["metric"] in ("lat_p50", "lat_p95", "lat_p99", "lat_avg", "tput_qps")))
if PRIMARY["A"] and PRIMARY["B"]:
    def gm(metric, c, n): return statistics.fmean([v for g in group_values(metric, PRIMARY[c], n) for v in g])
    for n in LEVELS:
        NUM[f"derived.cpu_w1_pp.np{n}"] = f"{gm('lat_cpu_w1', 'B', n) - gm('lat_cpu_w1', 'A', n):.1f}"
        NUM[f"derived.cpu_cp_pp.np{n}"] = f"{gm('lat_cpu_cp', 'B', n) - gm('lat_cpu_cp', 'A', n):.1f}"
        NUM[f"derived.mem_cp_mib.np{n}"] = f"{gm('lat_mem_cp', 'B', n) - gm('lat_mem_cp', 'A', n):.0f}"
        NUM[f"derived.mem_w1_mib.np{n}"] = f"{gm('lat_mem_w1', 'B', n) - gm('lat_mem_w1', 'A', n):.0f}"
    for k in ("cpu_w1_pp", "cpu_cp_pp", "mem_cp_mib", "mem_w1_mib"): NUM[f"derived.{k}"] = NUM[f"derived.{k}.np0"]
    NUM["derived.prop_extra_ms"] = fmt(round((gm("prop_allow", "A", 1000) - gm("prop_allow", "A", 10) + gm("prop_revoke", "A", 1000) - gm("prop_revoke", "A", 10)) / 2, -1), 0)
with open(os.path.join(OUT, "scaling_within_config.csv"), "w", newline="") as fh:
    f = ["config", "metric", "base", "np", "median_base", "median_np", "rel_median", "rel_mean", "ci_lo", "ci_hi", "p", "p_holm", "method", "A12"]
    w = csv.DictWriter(fh, fieldnames=f); w.writeheader()
    for r in scale_rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})

# ---------------------------------------------------------------- session effect (same configuration, different sessions)
sess_rows = []
pairs = [("A", "A2", "A3"), ("B", "B", "B4"), ("B", "B", "B3"), ("B", "B", "B2"), ("A", "A", "A2"), ("A", "A", "A3")]
for c, s1, s2 in pairs:
    if s1 not in sessions or s2 not in sessions: continue
    for metric in ("lat_p50", "lat_p99", "tput_qps", "prop_allow", "prop_revoke"):
        for np_ in LEVELS:
            a, b = values(metric, s1, np_), values(metric, s2, np_)
            if not a or not b: continue
            u, p, method, a12 = mwu(a, b)
            sess_rows.append(dict(config=c, s1=s1, s2=s2, metric=metric, np=np_, median_s1=statistics.median(a), median_s2=statistics.median(b),
                                  rel_median=statistics.median(b) / statistics.median(a) - 1, p=p, method=method, A12=a12))
            k = f"sess.{metric}.{s1}vs{s2}.np{np_}"
            NUM[k + ".relmedian"] = pct(statistics.median(b) / statistics.median(a) - 1); NUM[k + ".p"] = fmt_p(p)
for mt, key in (("tput_qps", "derived.BvsB4_tput_maxabs"), ("lat_p50", "derived.BvsB4_p50_maxabs")):
    v = [abs(r["rel_median"]) for r in sess_rows if r["s1"] == "B" and r["s2"] == "B4" and r["metric"] == mt]
    if v: NUM[key] = f"{100 * max(v):.1f}"
with open(os.path.join(OUT, "session_effect.csv"), "w", newline="") as fh:
    f = ["config", "s1", "s2", "metric", "np", "median_s1", "median_s2", "rel_median", "p", "method", "A12"]
    w = csv.DictWriter(fh, fieldnames=f); w.writeheader()
    for r in sess_rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})

# ---------------------------------------------------------------- single-valued observations
single = []
ap = os.path.join(RAW, "apply-times.txt")
if os.path.exists(ap):
    for l in open(ap):
        m = re.match(r"^(\S+) N=(\d+) apply_s=([\d.]+)", l)
        if m:
            single.append(dict(what="apply_s", session=m.group(1), np=int(m.group(2)), value=float(m.group(3))))
            NUM[f"apply.{m.group(1)}.np{m.group(2)}"] = f"{float(m.group(3)):.1f}"
for fn in sorted(os.listdir(RAW)):
    m = re.match(r"^iptables-linhas-([AB]\d*)-np(\d+)\.txt$", fn)
    if m:
        v = [int(x) for x in open(os.path.join(RAW, fn)).read().split()]
        for node, x in zip(("cp", "w1"), v):
            single.append(dict(what=f"iptables_save_lines_{node}", session=m.group(1), np=int(m.group(2)), value=x))
            NUM[f"iptlines.{m.group(1)}.np{m.group(2)}.{node}"] = fmt(x, 0)
    m = re.match(r"^cilium-estado-([AB]\d*)-np(\d+)\.txt$", fn)
    if m:
        for l in open(os.path.join(RAW, fn)):
            mm = re.match(r"^(\S+) bpf_policy_linhas=(\d+) identidades=(\d+)", l)
            if mm:
                node = "cp" if mm.group(1).endswith("cp") else "w1"
                single.append(dict(what=f"cilium_bpf_policy_lines_{node}", session=m.group(1), np=int(m.group(2)), value=int(mm.group(2))))
                single.append(dict(what=f"cilium_identity_lines_{node}", session=m.group(1), np=int(m.group(2)), value=int(mm.group(3))))
                NUM[f"bpfpol.{m.group(1)}.np{m.group(2)}.{node}"] = fmt(int(mm.group(2)), 0)
                NUM[f"ident.{m.group(1)}.np{m.group(2)}.{node}"] = fmt(int(mm.group(3)), 0)
for d in dirs:
    tp = os.path.join(RAW, d, "top_pods.json")
    if os.path.exists(tp):
        for pod, (cpu, mem) in json.load(open(tp)).items():
            single.append(dict(what=f"top_pod_cpu_m:{pod}", session=d, np="", value=cpu.rstrip("m")))
            single.append(dict(what=f"top_pod_mem_Mi:{pod}", session=d, np="", value=mem.rstrip("Mi")))
with open(os.path.join(OUT, "single_values.csv"), "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["what", "session", "np", "value"]); w.writeheader(); w.writerows(single)

# ---------------------------------------------------------------- host load per session
hl = []
hp = os.path.join(RAW, "hostload.txt")
if os.path.exists(hp):
    for l in open(hp):
        p = l.split()
        try: hl.append((float(p[0]), float(p[1])))
        except (ValueError, IndexError): pass
load_rows = []
for s in sessions:
    rs = [r for r in runs if r["session"] == s]
    t0s = [r["t0"] for r in rs if r["t0"]]; t1s = [r["t1"] for r in rs if r["t1"]]
    row = dict(session=s, first_run=min(r["start"] for r in rs), last_run=max(r["start"] for r in rs), runs=len(rs), errors=sum(r["errors"] for r in rs))
    NUM[f"sessinfo.{s}.first"] = row["first_run"][:16].replace("T", " "); NUM[f"sessinfo.{s}.last"] = row["last_run"][:16].replace("T", " ")
    NUM[f"sessinfo.{s}.runs"] = str(len(rs)); NUM[f"sessinfo.{s}.errors"] = str(row["errors"])
    if t0s and hl:
        w_ = [v for t, v in hl if min(t0s) - 60 <= t <= max(t1s) + 600]
        if w_:
            d = desc(w_); row.update(load_n=d["n"], load_mean=round(d["mean"], 2), load_min=d["min"], load_max=d["max"])
            for k in ("mean", "min", "max"): NUM[f"sessinfo.{s}.load{k}"] = f"{d[k]:.1f}"
    for k in ("steal_cp", "steal_w1", "host_load1"):
        v = [r[k] for r in rs if r[k] is not None]
        if v:
            row[k + "_mean"] = round(statistics.fmean(v), 3); row[k + "_max"] = max(v)
            NUM[f"sessinfo.{s}.{k}.mean"] = f"{statistics.fmean(v):.2f}"; NUM[f"sessinfo.{s}.{k}.max"] = f"{max(v):.2f}"
    load_rows.append(row)
with open(os.path.join(OUT, "session_info.csv"), "w", newline="") as fh:
    f = sorted({k for r in load_rows for k in r}, key=lambda k: (k != "session", k))
    w = csv.DictWriter(fh, fieldnames=f); w.writeheader(); w.writerows(load_rows)

# campaign-wide host statistics (sessions that recorded steal time and host load)
rec = [r for r in runs if r["steal_cp"] is not None and r["t0"]]
if rec:
    t_a, t_b = min(r["t0"] for r in rec), max(r["t1"] for r in rec)
    w_ = [v for t, v in hl if t_a - 60 <= t <= t_b + 600]
    if w_:
        NUM["host.loadmin"] = f"{min(w_):.1f}"; NUM["host.loadmax"] = f"{max(w_):.1f}"; NUM["host.loadmean"] = f"{statistics.fmean(w_):.1f}"
        NUM["host.loadn"] = str(len(w_))
    sm = [statistics.fmean([r[k] for r in rec if r["session"] == s]) for s in {r["session"] for r in rec} for k in ("steal_cp", "steal_w1")]
    NUM["host.stealmin"] = f"{min(sm):.2f}"; NUM["host.stealmax"] = f"{max(sm):.2f}"
    clean = [r for r in rec if r["session"] in PRIMARY["A"] + PRIMARY["B"]]
    if clean:
        NUM["host.stealpeak_clean"] = f"{max(max(r['steal_cp'], r['steal_w1']) for r in clean):.2f}"
        smc = [statistics.fmean([r[k] for r in clean if r["session"] == s]) for s in {r["session"] for r in clean} for k in ("steal_cp", "steal_w1")]
        NUM["host.stealmin"] = f"{min(smc):.2f}"; NUM["host.stealmax"] = f"{max(smc):.2f}"   # primary sessions only
    NUM["host.stealpeak"] = f"{max(max(r['steal_cp'], r['steal_w1']) for r in rec):.2f}"
    NUM["host.campaign_hours"] = f"{(t_b - t_a) / 3600:.1f}"
    for s in sorted({r["session"] for r in runs if r["t0"]}):
        rs = [r for r in runs if r["session"] == s and r["t0"]]
        NUM[f"sessinfo.{s}.minutes"] = f"{(max(r['t1'] for r in rs) - min(r['t0'] for r in rs)) / 60:.0f}"

for s_ in sessions:   # full session duration, including the propagation phase (needs .meta.json files)
    ends = []
    for d_ in dirs:
        if d_.startswith(s_ + "-np"):
            for fn in os.listdir(os.path.join(RAW, d_)):
                if fn.endswith(".meta.json"): ends.append(json.load(open(os.path.join(RAW, d_, fn)))["t_apply"])
    t0s = [r["t0"] for r in runs if r["session"] == s_ and r["t0"]]
    if ends and t0s: NUM[f"sessinfo.{s_}.fullminutes"] = f"{(max(ends) + 21 - min(t0s)) / 60:.0f}"
fm = [int(NUM[k]) for k in NUM if k.endswith(".fullminutes")]
if fm: NUM["host.sessmin_lo"] = str(min(fm)); NUM["host.sessmin_hi"] = str(max(fm))

NUM["meta.maxpctdev_text"] = "less than 0.01" if 100 * max_dev < 0.01 else f"{100 * max_dev:.2f}"
NUM["meta.maxpctdev"] = f"{100 * max_dev:.2f}"
NUM["meta.nruns"] = str(len(runs)); NUM["meta.nprops"] = str(len(props)); NUM["meta.nprop_missing"] = str(sum(1 for p in props if p["ms"] is None))
NUM["meta.total_errors"] = str(sum(r["errors"] for r in runs)); NUM["meta.total_requests"] = fmt(sum(r["count"] for r in runs), 0)
NUM["meta.nboot"] = fmt(NBOOT, 0); NUM["meta.seed"] = str(SEED)
NUM["meta.fortio"] = ", ".join(sorted({r["fortio"] for r in runs}))

# ---------------------------------------------------------------- extras (L7, Tetragon) vs the B session they ran after
for ex in EXTRAS:
    if ex not in sessions: continue
    base = "B"
    for metric in ("lat_avg", "lat_p50", "lat_p95", "lat_p99", "tput_qps", "lat_cpu_sum", "lat_cpu_w1", "lat_cpu_cp", "tput_cpu_req", "lat_mem_cp", "lat_mem_w1"):
        kind, field, unit, dec = METRICS[metric]
        b = [r[field] for r in runs if r["session"] == ex and r["kind"] == kind and r[field] is not None]
        a = values(metric, base, 0)
        if not a or not b: continue
        d = desc(b); u, p, method, a12 = mwu(a, b)
        k = f"extra.{ex}.{metric}"
        for kk in ("mean", "median", "sd", "min", "max"): NUM[f"{k}.{kk}"] = fmt(d[kk], dec)
        NUM[k + ".n"] = str(d["n"]); NUM[k + ".relmedian"] = pct(statistics.median(b) / statistics.median(a) - 1); NUM[k + ".p"] = fmt_p(p)
        NUM[f"extra.{ex}.base"] = base

# ---------------------------------------------------------------- extras: uncontended runs only (descriptive)
for ex in EXTRAS:
    for kind, field, dec_ in (("lat", "p50_ms", 2), ("lat", "p99_ms", 2), ("lat", "cpu_w1", 1), ("tput", "qps", 0)):
        allr = [r for r in runs if r["session"] == ex and r["kind"] == kind]
        v = [r[field] for r in allr if not contended(r)]
        k = f"extraclean.{ex}.{kind}.{field}"
        NUM[f"extraclean.{ex}.{kind}.n"] = str(len(v)); NUM[f"extraclean.{ex}.{kind}.total"] = str(len(allr))
        if v: NUM[k + ".min"] = fmt(min(v), dec_); NUM[k + ".max"] = fmt(max(v), dec_)

# ---------------------------------------------------------------- exploratory: one TCP connection per request (sessions AK, BK)
ka_rows = []
if "AK" in sessions and "BK" in sessions:
    for metric in ("lat_avg", "lat_p50", "lat_p95", "lat_p99", "lat_cpu_cp", "lat_cpu_w1", "lat_cpu_sum"):
        for np_ in LEVELS:
            a, b = values(metric, "AK", np_), values(metric, "BK", np_)
            if not a or not b: continue
            u, p, method, a12 = mwu(a, b); lo, hi = boot_rel([a], [b], rng=rng)
            ka_rows.append(dict(kind="AK_vs_BK", metric=metric, np=np_, median_1=statistics.median(a), median_2=statistics.median(b),
                                rel_median=statistics.median(b) / statistics.median(a) - 1, ci_lo=lo, ci_hi=hi, p=p, method=method, A12=a12))
            k = f"ka.{metric}.np{np_}"
            NUM[k + ".relmedian"] = pct(statistics.median(b) / statistics.median(a) - 1); NUM[k + ".p"] = fmt_p(p); NUM[k + ".a12"] = f"{a12:.2f}"
            NUM[k + ".cilo"] = pct(lo); NUM[k + ".cihi"] = pct(hi)
        for s_ in ("AK", "BK"):
            base = values(metric, s_, 0)
            for np_ in LEVELS[1:]:
                b = values(metric, s_, np_)
                if not base or not b: continue
                u, p, method, a12 = mwu(base, b); lo, hi = boot_rel([base], [b], rng=rng)
                ka_rows.append(dict(kind=f"{s_}_np{np_}_vs_np0", metric=metric, np=np_, median_1=statistics.median(base), median_2=statistics.median(b),
                                    rel_median=statistics.median(b) / statistics.median(base) - 1, ci_lo=lo, ci_hi=hi, p=p, method=method, A12=a12))
                k = f"kascale.{metric}.{s_}.np{np_}"
                NUM[k + ".relmedian"] = pct(statistics.median(b) / statistics.median(base) - 1); NUM[k + ".p"] = fmt_p(p)
                NUM[k + ".cilo"] = pct(lo); NUM[k + ".cihi"] = pct(hi)
    for s_ in ("AK", "BK"):
        rs = [r for r in runs if r["session"] == s_]
        NUM[f"ka.{s_}.requests"] = fmt(sum(r["count"] for r in rs), 0); NUM[f"ka.{s_}.errors"] = fmt(sum(r["errors"] for r in rs), 0)
        NUM[f"ka.{s_}.minqps"] = f"{min(r['qps'] for r in rs):.1f}"
    with open(os.path.join(GEN, "fig_ka.dat"), "w") as fh:
        ms = ["lat_p50", "lat_p95", "lat_p99", "lat_cpu_w1", "lat_cpu_cp"]
        fh.write("x np " + " ".join(f"{m}_{g}_{k}" for m in ms for g in ("AK", "BK") for k in ("med", "minus", "plus")) + "\n")
        for i, n in enumerate(LEVELS):
            row = [str(i), str(n)]
            for m in ms:
                for g in ("AK", "BK"):
                    d = desc(values(m, g, n))
                    row += [f"{d['median']:.4f}", f"{d['median'] - d['min']:.4f}", f"{d['max'] - d['median']:.4f}"] if d else ["nan"] * 3
            fh.write(" ".join(row) + "\n")
with open(os.path.join(OUT, "keepalive_off.csv"), "w", newline="") as fh:
    f = ["kind", "metric", "np", "median_1", "median_2", "rel_median", "ci_lo", "ci_hi", "p", "method", "A12"]
    w = csv.DictWriter(fh, fieldnames=f); w.writeheader()
    for r in ka_rows: w.writerow({k: (round(v, 5) if isinstance(v, float) else v) for k, v in r.items()})

# ---------------------------------------------------------------- calibration of the propagation harness
cal = defaultdict(lambda: defaultdict(list))
cp_ = os.path.join(RAW, "calibracao-prop.txt")
if os.path.exists(cp_):
    for l in open(cp_):
        m = re.match(r"^(\S+) rep=\d+ apply_ms=([\d.]+) delete_ms=([\d.]+) ssh_date_ms=([\d.]+)", l)
        if m:
            for k, v in zip(("apply", "delete", "ssh"), m.groups()[1:]): cal[m.group(1)][k].append(float(v))
    for P, d in cal.items():
        for k, v in d.items():
            NUM[f"calib.{P}.{k}.median"] = f"{statistics.median(v):.0f}"; NUM[f"calib.{P}.{k}.min"] = f"{min(v):.0f}"; NUM[f"calib.{P}.{k}.max"] = f"{max(v):.0f}"
            NUM[f"calib.{P}.n"] = str(len(v))
        for k in ("apply", "delete"):
            NUM[f"calib.{P}.{k}.net.median"] = f"{statistics.median([x - y for x, y in zip(d[k], d['ssh'])]):.0f}"

def table_sessinfo():
    L = ["% generated by scripts/analyze.py", "\\begin{tabular}{@{}llrrr@{}}", "\\toprule",
         "Session & First run (UTC) & Load & Steal\\,\\% & Cont. \\\\", "\\midrule"]
    for s_ in ("A", "A2", "B", "A3", "B2", "B-l7", "B-tet", "B3", "B4", "BK", "AK"):
        if s_ not in sessions: continue
        st = [NUM.get(f"sessinfo.{s_}.steal_cp.mean"), NUM.get(f"sessinfo.{s_}.steal_w1.mean")]
        steal = "n/r" if st[0] is None else f"{st[0]} / {st[1]}"
        cont = "n/r" if st[0] is None else f"{NUM[f'sessinfo.{s_}.contended']}/{NUM[f'sessinfo.{s_}.runs']}"
        L.append(f"\\texttt{{{s_}}} & {NUM[f'sessinfo.{s_}.first']} & {NUM.get(f'sessinfo.{s_}.host_load1.mean', 'n/r')} & {steal} & {cont} \\\\")
    L += ["\\bottomrule", "\\end{tabular}"]
    return "\n".join(L)
open(os.path.join(GEN, "tab_sessinfo.tex"), "w").write(table_sessinfo())

# ---------------------------------------------------------------- LaTeX: numbers.tex
def texesc(s): return s.replace("%", "\\%").replace("_", "\\_").replace("<", "$<$")
with open(os.path.join(GEN, "numbers.tex"), "w") as fh:
    fh.write("% generated by scripts/analyze.py -- do not edit by hand\n")
    for k in sorted(NUM):
        v = texesc(NUM[k])
        if re.match(r"^-\d", v): v = "\\ensuremath{-}" + v[1:]          # typographic minus sign
        fh.write("\\expandafter\\def\\csname res@%s\\endcsname{%s}\n" % (k, v))
        if k.endswith(".p") or k.endswith(".pholm"):                     # same value with its relation sign, for running text
            rel = "<0.001" if NUM[k].startswith("<") else "=" + NUM[k]
            fh.write("\\expandafter\\def\\csname res@%seq\\endcsname{\\ensuremath{%s}}\n" % (k, rel))
json.dump(NUM, open(os.path.join(OUT, "numbers.json"), "w"), indent=1, sort_keys=True)

# ---------------------------------------------------------------- LaTeX tables
def N(k):
    v = texesc(NUM.get(k, "n/a"))
    return "$-$" + v[1:] if re.match(r"^-\d", v) else v

def table_perf():
    L = ["% generated by scripts/analyze.py", "\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule",
         "Metric & Cfg & $N{=}0$ & $N{=}10$ & $N{=}100$ & $N{=}1000$ \\\\", "\\midrule"]
    L[1] = "\\begin{tabular}{@{}llrrrr@{}}"
    for metric, label in (("lat_p50", "p50 (ms)"), ("lat_p95", "p95 (ms)"), ("lat_p99", "p99 (ms)"), ("lat_avg", "mean (ms)"), ("tput_qps", "max req/s")):
        for c in ("A", "B"):
            cells = [f"{N(f'{metric}.pool{c}.np{n}.mean')} ({N(f'{metric}.pool{c}.np{n}.sd')})" for n in LEVELS]
            L.append(f"{label if c == 'A' else ''} & {c} & " + " & ".join(cells) + " \\\\")
        cells = [f"{N(f'cmp.{metric}.np{n}.relmean')}\\%" for n in LEVELS]
        L.append(" & $\\Delta$ & " + " & ".join(cells) + " \\\\")
        cells = [N(f'cmp.{metric}.np{n}.pholm') for n in LEVELS]
        L.append(" & $p_\\mathrm{Holm}$ & " + " & ".join(cells) + " \\\\")
        L.append("\\addlinespace")
    L[-1] = "\\bottomrule"; L.append("\\end{tabular}")
    return "\n".join(L)

def table_generic(rows, levels=LEVELS):
    L = ["% generated by scripts/analyze.py", "\\begin{tabular}{@{}ll" + "r" * len(levels) + "@{}}", "\\toprule",
         "Metric & Cfg & " + " & ".join(f"$N{{=}}{n}$" for n in levels) + " \\\\", "\\midrule"]
    for metric, label, stats in rows:
        for c in ("A", "B"):
            cells = [f"{N(f'{metric}.pool{c}.np{n}.mean')} ({N(f'{metric}.pool{c}.np{n}.sd')})" for n in levels]
            L.append(f"{label if c == 'A' else ''} & {c} & " + " & ".join(cells) + " \\\\")
        if stats:
            L.append(" & $\\Delta$ & " + " & ".join(f"{N(f'cmp.{metric}.np{n}.relmean')}\\%" for n in levels) + " \\\\")
            L.append(" & $p_\\mathrm{Holm}$ & " + " & ".join(N(f'cmp.{metric}.np{n}.pholm') for n in levels) + " \\\\")
        L.append("\\addlinespace")
    L[-1] = "\\bottomrule"; L.append("\\end{tabular}")
    return "\n".join(L)

def table_sessions():
    ss = [s for s in ("A", "A2", "B", "A3", "B2", "B3", "B4") if s in sessions]
    L = ["% generated by scripts/analyze.py", "\\begin{tabular}{@{}ll" + "r" * len(LEVELS) + "@{}}", "\\toprule",
         "Metric & Session & " + " & ".join(f"$N{{=}}{n}$" for n in LEVELS) + " \\\\", "\\midrule"]
    for metric, label in (("tput_qps", "max req/s"), ("lat_p50", "p50 (ms)"), ("lat_p99", "p99 (ms)")):
        for i, s in enumerate(ss):
            L.append(f"{label if i == 0 else ''} & \\texttt{{{s}}} & " + " & ".join(N(f"{metric}.{s}.np{n}.mean") for n in LEVELS) + " \\\\")
        L.append("\\addlinespace")
    L[-1] = "\\bottomrule"; L.append("\\end{tabular}")
    return "\n".join(L)

open(os.path.join(GEN, "tab_perf.tex"), "w").write(table_perf())
open(os.path.join(GEN, "tab_prop.tex"), "w").write(table_generic([("prop_allow", "allow (ms)", True), ("prop_revoke", "revoke (ms)", True)], [10, 100, 1000]))
open(os.path.join(GEN, "tab_res.tex"), "w").write(table_generic([
    ("lat_cpu_cp", "CPU cli. (\\%)", True), ("lat_cpu_w1", "CPU srv. (\\%)", True),
    ("tput_cpu_req", "CPU ms/req", True), ("lat_mem_cp", "Mem. cli. (MiB)", True), ("lat_mem_w1", "Mem. srv. (MiB)", True)]))
open(os.path.join(GEN, "tab_sessions.tex"), "w").write(table_sessions())

# ---------------------------------------------------------------- pgfplots data
def dat(name, metrics, levels=LEVELS, grouplist=("poolA", "poolB")):
    cols = ["x", "np"]; rows = []
    for m in metrics:
        for g in grouplist: cols += [f"{m}_{g}_med", f"{m}_{g}_minus", f"{m}_{g}_plus", f"{m}_{g}_mean", f"{m}_{g}_sd"]
    for i, n in enumerate(levels):
        row = [i, n]
        for m in metrics:
            for g in grouplist:
                sl = PRIMARY[g[4:]] if g.startswith("pool") else [g]
                v = [x for gg in group_values(m, sl, n) for x in gg]
                d = desc(v)
                row += [f"{d['median']:.4f}", f"{d['median'] - d['q1']:.4f}", f"{d['q3'] - d['median']:.4f}", f"{d['mean']:.4f}", f"{d['sd']:.4f}"] if d else ["nan"] * 5
        rows.append(row)
    with open(os.path.join(GEN, name), "w") as fh:
        fh.write(" ".join(cols) + "\n")
        for r in rows: fh.write(" ".join(str(x) for x in r) + "\n")

if PRIMARY["A"] and PRIMARY["B"]:
    dat("fig_lat.dat", ["lat_p50", "lat_p95", "lat_p99"])
    dat("fig_tput.dat", ["tput_qps"])
    dat("fig_prop.dat", ["prop_allow", "prop_revoke"], [10, 100, 1000])
    dat("fig_cpu.dat", ["lat_cpu_cp", "lat_cpu_w1", "tput_cpu_req", "lat_mem_cp", "lat_mem_w1"])
# every individual run, for the scatter figure (session variability)
with open(os.path.join(GEN, "fig_runs_tput.dat"), "w") as fh:
    fh.write("session sidx x np qps steal\n")
    order = [s for s in ("A", "A2", "B", "A3", "B2", "B3", "B4") if s in sessions]
    for r in runs:
        if r["kind"] == "tput" and r["session"] in order:
            si = order.index(r["session"]); xi = LEVELS.index(r["np"])
            st = max(r["steal_cp"], r["steal_w1"]) if r["steal_cp"] is not None else -1
            fh.write(f"{r['session']} {si} {xi + (si - (len(order) - 1) / 2) * 0.13:.3f} {r['np']} {r['qps']:.1f} {st:.2f}\n")

print(f"runs={len(runs)} props={len(props)} numbers={len(NUM)} max percentile deviation vs fortio={100 * max_dev:.3f}%")
print("wrote", OUT, "and", GEN)
