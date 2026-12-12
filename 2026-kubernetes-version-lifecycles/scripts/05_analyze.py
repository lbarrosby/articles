#!/usr/bin/env python3
"""Analysis: every number quoted in the paper is written by this script to paper/gen/numbers.tex.

Inputs  (data dir): upstream.csv, api_removals.csv, observations.csv, pricing.csv
        (raw dir):  eol/*.json (endoflife.date, cross-check only)
Outputs (data dir): provider_versions.csv, revisions.csv, simulation.csv, concurrency.csv
        (paper dir): gen/numbers.tex, gen/tab_*.tex, fig/*.pdf
Usage: 05_analyze.py <raw dir> <data dir> <paper dir>
"""
import datetime as dt, json, os, sys
import numpy as np, pandas as pd
from scipy import stats

RAW, DATA, PAPER = sys.argv[1:4]
os.makedirs(os.path.join(PAPER, "gen"), exist_ok=True)
os.makedirs(os.path.join(PAPER, "fig"), exist_ok=True)
RNG = np.random.default_rng(20261212)
PROVS = ["eks", "aks", "gke", "oke", "doks"]
NAME = {"eks": "EKS", "aks": "AKS", "gke": "GKE", "oke": "OKE", "doks": "DOKS"}
CADENCE_MINOR = 22          # first minor released under KEP-2572 (three releases per year)
CUTOFF = pd.Timestamp("2026-12-12")   # collection date: later dates are announcements, not facts
N = {}


def put(key, val, fmt=None):
    if isinstance(val, (float, np.floating)):
        if np.isnan(val):
            val = "n/a"
        else:
            val = (fmt or "{:.0f}").format(val)
    elif fmt is not None:
        val = fmt.format(val)
    N[key] = str(val)


def d(s):
    return pd.to_datetime(s, errors="coerce")


def boot_median_ci(x, B=10000):
    x = np.asarray(x, float)
    if len(x) < 3:
        return np.nan, np.nan
    m = np.median(RNG.choice(x, (B, len(x)), replace=True), axis=1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


def boot_diff_ci(a, b, B=10000):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3 or len(b) < 3:
        return np.nan, np.nan
    da = np.median(RNG.choice(a, (B, len(a))), axis=1)
    db = np.median(RNG.choice(b, (B, len(b))), axis=1)
    return np.percentile(db - da, 2.5), np.percentile(db - da, 97.5)


# ------------------------------------------------------------------ inputs
up = pd.read_csv(os.path.join(DATA, "upstream.csv"))
up["release"] = d(up.release_date); up["eol"] = d(up.eol_date)
up = up.set_index("minor")
rem = pd.read_csv(os.path.join(DATA, "api_removals.csv"))
obs = pd.read_csv(os.path.join(DATA, "observations.csv"), keep_default_na=False)
obs["snap"] = d(obs.snapshot_date); obs["when"] = d(obs.date)
# AKS printed some end-of-life dates as "1.N GA": resolve to the AKS GA date of 1.N in the same copy,
# or, if that copy does not list it, to the latest GA date observed for 1.N
ref = obs.raw.str.extract(r"^\s*1\.(\d+) GA\s*$")[0]
ga_same = obs[obs.field == "ga"].dropna(subset=["when"]).set_index(["provider", "snapshot_date", "minor"])
ga_any = obs[obs.field == "ga"].dropna(subset=["when"]).sort_values("snap").groupby(["provider", "minor"]).last()
n_res = 0
for i in obs.index[ref.notna() & obs.when.isna()]:
    key = (obs.at[i, "provider"], obs.at[i, "snapshot_date"], int(ref[i]))
    src = ga_same.loc[key] if key in ga_same.index else (ga_any.loc[key[0::2]] if key[0::2] in ga_any.index else None)
    if src is not None:
        src = src.iloc[0] if isinstance(src, pd.DataFrame) else src
        obs.at[i, "when"], obs.at[i, "precision"] = src["when"], src["precision"]; n_res += 1
put("obs.aksresolved", n_res)
# OKE prints one row per patch version; while a minor version is supported its end-of-life cell is a
# rule ("supported for 30 days after ..."), and dated cells in the same copy are patch-level dates.
rule = obs[(obs.provider == "oke") & (obs.field == "eos") & obs.raw.str.contains("supported for", case=False)]
rule_keys = set(zip(rule.snapshot_date, rule.minor))
drop = (obs.provider == "oke") & (obs.field == "eos") & np.array([k in rule_keys for k in zip(obs.snapshot_date, obs.minor)], dtype=bool)
put("obs.okepatchdropped", int((drop & obs.when.notna()).sum()))
obs = obs[~drop]
obs = obs[obs.when.notna()].copy()
# one value per (provider, snapshot, minor, field): tables with one row per patch release (OKE) or
# duplicated tables keep the earliest availability date and the latest end date
obs = obs.sort_values("when")
start_f = obs.field.isin(["upstream", "preview", "ga", "rapid", "stable", "extavail"])
obs = pd.concat([obs[start_f].groupby(["provider", "snapshot_date", "minor", "field"], as_index=False).first(),
                 obs[~start_f].groupby(["provider", "snapshot_date", "minor", "field"], as_index=False).last()])
pricing = pd.read_csv(os.path.join(DATA, "pricing.csv"))

put("obs.rows", len(obs), "{:,}")
put("obs.snapshots", obs.groupby("provider").snapshot_date.nunique().sum())
for p in PROVS:
    o = obs[obs.provider == p]
    put(f"obs.{p}.snaps", o.snapshot_date.nunique())
    put(f"obs.{p}.first", o.snap.min().strftime("%b %Y") if len(o) else "n/a")
    put(f"obs.{p}.last", o.snap.max().strftime("%b %Y") if len(o) else "n/a")
    put(f"obs.{p}.minors", o.minor.nunique())
put("obs.monthprec", 100 * (obs.precision == "month").mean(), "{:.0f}")

# ------------------------------------------------------------------ final value per provider, minor, field
def final_value(g):
    g = g.sort_values("snap")
    last = g.iloc[-1]
    if last.precision == "month":
        same = g[(g.precision == "day") & (g.when.dt.year == last.when.year) & (g.when.dt.month == last.when.month)]
        if len(same):
            last = same.iloc[-1]
    return pd.Series({"date": last.when, "precision": last.precision, "snap": last.snap, "raw": last.raw})

fin = obs.groupby(["provider", "minor", "field"]).apply(final_value).reset_index()
pv = fin.pivot_table(index=["provider", "minor"], columns="field", values="date", aggfunc="first")
pr = fin.pivot_table(index=["provider", "minor"], columns="field", values="precision", aggfunc="first")
pr.columns = [c + "_prec" for c in pr.columns]
pv = pv.join(pr).reset_index()
pv["up_release"] = pv.minor.map(up.release); pv["up_eol"] = pv.minor.map(up.eol)
pv.to_csv(os.path.join(DATA, "provider_versions.csv"), index=False, date_format="%Y-%m-%d")

# provider-printed upstream date vs GitHub tag date
chk = pv[pv.upstream.notna() & pv.up_release.notna()]
diff = (chk.upstream - chk.up_release).dt.days
day = chk.upstream_prec == "day"
put("chk.upstream.n", int(day.sum()))
put("chk.upstream.within2", int((diff[day].abs() <= 2).sum()))
put("chk.upstream.maxabs", diff[day].abs().max())

# ------------------------------------------------------------------ RQ1: availability lag
launch = pv.groupby("provider").ga.min()
rows = []
for p in PROVS:
    s = pv[(pv.provider == p) & pv.ga.notna() & pv.up_release.notna()].copy()
    s = s[(s.up_release >= launch.get(p, pd.NaT)) & (s.ga <= CUTOFF)]
    for col, lab in (("ga", "ga"), ("preview", "preview"), ("rapid", "rapid"), ("stable", "stable")):
        if col not in s:
            continue
        x = s[s[col].notna() & (s[col] <= CUTOFF)]
        lag = (x[col] - x.up_release).dt.days
        for m, l, prec in zip(x.minor, lag, x.get(col + "_prec", pd.Series("day", index=x.index))):
            rows.append((p, lab, m, l, prec, x.loc[x.minor == m, "up_release"].iloc[0]))
lag = pd.DataFrame(rows, columns=["provider", "kind", "minor", "lag_days", "precision", "up_release"])
lag.to_csv(os.path.join(DATA, "lag.csv"), index=False, date_format="%Y-%m-%d")

tab = []
for p in PROVS:
    g = lag[(lag.provider == p) & (lag.kind == "ga")]
    if len(g) == 0:
        continue
    lo, hi = boot_median_ci(g.lag_days)
    pre, post = g[g.minor < CADENCE_MINOR].lag_days, g[g.minor >= CADENCE_MINOR].lag_days
    yrs = (g.up_release - pd.Timestamp("2018-01-01")).dt.days / 365.25
    if len(g) >= 4:
        ts = stats.theilslopes(g.lag_days, yrs, 0.95)
        kt = stats.kendalltau(yrs, g.lag_days)
        slope, slo, shi, kp = ts[0], ts[2], ts[3], kt.pvalue
    else:
        slope = slo = shi = kp = np.nan
    dlo, dhi = boot_diff_ci(pre, post)
    k = f"lag.{p}"
    put(k + ".n", len(g)); put(k + ".minors", f"1.{g.minor.min()}--1.{g.minor.max()}")
    put(k + ".med", g.lag_days.median()); put(k + ".lo", lo); put(k + ".hi", hi)
    put(k + ".iqrlo", g.lag_days.quantile(.25)); put(k + ".iqrhi", g.lag_days.quantile(.75))
    put(k + ".min", g.lag_days.min()); put(k + ".max", g.lag_days.max())
    put(k + ".slope", slope); put(k + ".slopelo", slo); put(k + ".slopehi", shi); put(k + ".kp", kp, "{:.2f}")
    put(k + ".pre.n", len(pre)); put(k + ".post.n", len(post))
    put(k + ".pre.med", pre.median() if len(pre) else np.nan); put(k + ".post.med", post.median() if len(post) else np.nan)
    put(k + ".diff.lo", dlo); put(k + ".diff.hi", dhi)
    put(k + ".monthprec", int((g.precision == "month").sum()))
    last3 = g.sort_values("minor").tail(3)
    put(k + ".last3", ", ".join(f"{v:.0f}" for v in last3.lag_days)); put(k + ".last3minors", f"1.{last3.minor.min()}--1.{last3.minor.max()}")
    tab.append((NAME[p], len(g), f"1.{g.minor.min()}--1.{g.minor.max()}", g.lag_days.median(), lo, hi,
                g.lag_days.quantile(.25), g.lag_days.quantile(.75), pre.median() if len(pre) else np.nan,
                post.median() if len(post) else np.nan, slope, slo, shi))
for p, kind in (("gke", "rapid"), ("gke", "stable"), ("aks", "preview"), ("oke", "preview")):
    g = lag[(lag.provider == p) & (lag.kind == kind)]
    if len(g):
        lo, hi = boot_median_ci(g.lag_days)
        put(f"lag.{p}.{kind}.med", g.lag_days.median()); put(f"lag.{p}.{kind}.n", len(g))
        put(f"lag.{p}.{kind}.lo", lo); put(f"lag.{p}.{kind}.hi", hi)
        if kind in ("rapid",):
            post = g[g.minor >= CADENCE_MINOR]
            put(f"lag.{p}.{kind}.post.med", post.lag_days.median())
alllag = lag[lag.kind == "ga"]
put("lag.all.n", len(alllag))
for p in PROVS:
    g = alllag[(alllag.provider == p) & (alllag.minor >= 30)]
    put(f"lag.{p}.recent.med", g.lag_days.median() if len(g) else np.nan)

with open(os.path.join(PAPER, "gen", "tab_lag.tex"), "w") as f:
    for r in tab:
        r = tuple(0.0 if isinstance(v, float) and v == 0 else v for v in r)
        f.write("%s & %d & %s & %.0f [%.0f, %.0f] & %.0f--%.0f & %s & %s & %s \\\\\n" % (
            r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7],
            "--" if np.isnan(r[8]) else "%.0f" % r[8], "--" if np.isnan(r[9]) else "%.0f" % r[9],
            "--" if np.isnan(r[10]) else "%+.0f [%+.0f, %+.0f]" % (r[10], r[11], r[12])))

# ------------------------------------------------------------------ RQ2: support windows
win = pv[pv.ga.notna() & pv.eos.notna()].copy()
win["std_days"] = (win.eos - win.ga).dt.days
win["ext_days"] = (win.eoes - win.eos).dt.days if "eoes" in win else np.nan
win["total_days"] = (win.eoes - win.ga).dt.days if "eoes" in win else np.nan
win["beyond_up"] = (win.eos - win.up_eol).dt.days
win["from_up"] = (win.eos - win.up_release).dt.days
win = win[win.ga >= win.provider.map(launch)]
win.to_csv(os.path.join(DATA, "windows.csv"), index=False, date_format="%Y-%m-%d")
upw = up[(up.index >= 10) & up.eol.notna()]
upw = (upw.eol - upw.release).dt.days
put("up.win.pre.med", upw[upw.index < 19].median() / 30.44, "{:.1f}")
put("up.win.post.med", upw[upw.index >= 19].median() / 30.44, "{:.1f}")
put("up.win.post.min", upw[upw.index >= 19].min() / 30.44, "{:.1f}")
put("up.win.post.max", upw[upw.index >= 19].max() / 30.44, "{:.1f}")
upr = up[(up.index >= 10)].release.sort_values()
gaps = upr.diff().dt.days
put("up.gap.pre.med", gaps[(gaps.index > 10) & (gaps.index < CADENCE_MINOR)].median())
put("up.gap.post.med", gaps[gaps.index >= CADENCE_MINOR].median())
for y in range(2018, 2027):
    put(f"up.peryear.{y}", int((up.release.dt.year == y).sum()))

tab2 = []
for p in PROVS:
    g = win[win.provider == p]
    if len(g) == 0:
        continue
    k = f"win.{p}"
    m = g.std_days / 30.44
    lo, hi = boot_median_ci(m)
    put(k + ".n", len(g)); put(k + ".minors", f"1.{g.minor.min()}--1.{g.minor.max()}")
    put(k + ".med", m.median(), "{:.1f}"); put(k + ".lo", lo, "{:.1f}"); put(k + ".hi", hi, "{:.1f}")
    put(k + ".min", m.min(), "{:.1f}"); put(k + ".max", m.max(), "{:.1f}")
    pre, post = m[g.minor < CADENCE_MINOR], m[g.minor >= CADENCE_MINOR]
    put(k + ".pre.med", pre.median() if len(pre) else np.nan, "{:.1f}")
    put(k + ".post.med", post.median() if len(post) else np.nan, "{:.1f}")
    dlo, dhi = boot_diff_ci(pre, post)
    put(k + ".diff.lo", dlo, "{:.1f}"); put(k + ".diff.hi", dhi, "{:.1f}")
    yrs = (g.up_release - pd.Timestamp("2018-01-01")).dt.days / 365.25
    if len(g) >= 4:
        ts = stats.theilslopes(m, yrs, 0.95)
        put(k + ".slope", ts[0], "{:+.1f}"); put(k + ".slopelo", ts[2], "{:+.1f}"); put(k + ".slopehi", ts[3], "{:+.1f}")
    b = g.beyond_up.dropna() / 30.44
    put(k + ".beyond.med", b.median(), "{:.1f}"); put(k + ".beyond.neg", int((b < 0).sum())); put(k + ".beyond.n", len(b))
    fu = g.from_up.dropna() / 30.44
    put(k + ".fromup.med", fu.median(), "{:.1f}")
    ge = g[g.ext_days.notna()] if "ext_days" in g else g.iloc[0:0]
    if len(ge):
        put(k + ".ext.n", len(ge)); put(k + ".ext.minors", f"1.{ge.minor.min()}--1.{ge.minor.max()}")
        put(k + ".ext.med", (ge.ext_days / 30.44).median(), "{:.1f}")
        put(k + ".total.med", (ge.total_days / 30.44).median(), "{:.1f}")
        put(k + ".ext.min", (ge.ext_days / 30.44).min(), "{:.1f}"); put(k + ".ext.max", (ge.ext_days / 30.44).max(), "{:.1f}")
    tab2.append((NAME[p], len(g), f"1.{g.minor.min()}--1.{g.minor.max()}", m.median(), lo, hi, m.min(), m.max(),
                 pre.median() if len(pre) else np.nan, post.median() if len(post) else np.nan,
                 (ge.ext_days / 30.44).median() if len(ge) else np.nan, b.median()))
with open(os.path.join(PAPER, "gen", "tab_win.tex"), "w") as f:
    for r in tab2:
        f.write("%s & %d & %s & %.1f [%.1f, %.1f] & %.1f--%.1f & %s & %s & %s & %s \\\\\n" % (
            r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7],
            *["--" if np.isnan(v) else "%.1f" % v for v in r[8:12]]))

# number of minors in standard support, per day
days = pd.date_range("2019-01-01", CUTOFF, freq="D")
conc = {}
for p in PROVS:
    g = pv[(pv.provider == p) & pv.ga.notna() & pv.eos.notna()]
    if len(g) == 0:
        continue
    ga_, eos_ = g.ga.values, g.eos.values
    conc[p] = [int(((ga_ <= t.to_datetime64()) & (eos_ > t.to_datetime64())).sum()) for t in days]
conc = pd.DataFrame(conc, index=days)
conc.to_csv(os.path.join(DATA, "concurrency.csv"), date_format="%Y-%m-%d")
for p in conc:
    c = conc[p][conc.index >= pv[pv.provider == p].ga.min() + pd.Timedelta(days=400)]
    if len(c):
        put(f"conc.{p}.med", c.median(), "{:.0f}"); put(f"conc.{p}.min", c.min()); put(f"conc.{p}.max", c.max())

# ------------------------------------------------------------------ RQ3: revisions of announced dates
rev = []
for (p, m, fld), g in obs[obs.field.isin(["ga", "eos", "eoes"])].groupby(["provider", "minor", "field"]):
    g = g.sort_values("snap")
    fv = fin[(fin.provider == p) & (fin.minor == m) & (fin.field == fld)].iloc[0]
    final, fprec = fv.date, fv.precision
    if final > CUTOFF:          # event still in the future: only stable announcements can be judged
        continue
    # announcements only: copies taken before the event that printed a date still in the future
    fut = (g.when > g.snap) | ((g.precision == "month") & (g.when.dt.to_period("M") >= g.snap.dt.to_period("M")))
    pre = g[(g.snap < final) & fut]
    if len(pre) == 0:
        continue
    first = pre.iloc[0]
    def same(a, ap, b, bp):
        if ap == "month" or bp == "month":
            return (a.year, a.month) == (b.year, b.month)
        return a == b
    changed = not same(first.when, first.precision, final, fprec)
    nchg = sum(not same(a.when, a.precision, b.when, b.precision) for (_, a), (_, b) in zip(pre.iloc[:-1].iterrows(), pre.iloc[1:].iterrows()))
    rev.append(dict(provider=p, minor=m, field=fld, first_snap=first.snap, first_date=first.when, first_prec=first.precision,
                    final_date=final, final_prec=fprec, changed=changed, n_changes=nchg,
                    shift_days=(final - first.when).days, notice_days=(final - first.snap).days, n_obs=len(pre)))
rev = pd.DataFrame(rev)
rev.to_csv(os.path.join(DATA, "revisions.csv"), index=False, date_format="%Y-%m-%d")
put("rev.n", len(rev))
tab3 = []
for p in PROVS:
    for fld in ("ga", "eos", "eoes"):
        g = rev[(rev.provider == p) & (rev.field == fld)]
        if len(g) == 0:
            continue
        ch = g[g.changed]
        k = f"rev.{p}.{fld}"
        put(k + ".n", len(g)); put(k + ".chg", len(ch))
        put(k + ".later", int((ch.shift_days > 0).sum())); put(k + ".earlier", int((ch.shift_days < 0).sum()))
        put(k + ".shiftmed", ch.shift_days.median() if len(ch) else np.nan)
        put(k + ".notice", g.notice_days.median())
        tab3.append((NAME[p], fld, len(g), len(ch), int((ch.shift_days > 0).sum()), int((ch.shift_days < 0).sum()),
                     ch.shift_days.median() if len(ch) else np.nan, ch.shift_days.abs().max() if len(ch) else np.nan, g.notice_days.median()))
eosr = rev[rev.field == "eos"]
put("rev.eos.n", len(eosr)); put("rev.eos.chg", int(eosr.changed.sum()))
put("rev.eos.pct", 100 * eosr.changed.mean(), "{:.0f}")
put("rev.eos.later", int((eosr.changed & (eosr.shift_days > 0)).sum()))
put("rev.eos.earlier", int((eosr.changed & (eosr.shift_days < 0)).sum()))
LBL = {"ga": "GA", "eos": "end std.", "eoes": "end ext."}
with open(os.path.join(PAPER, "gen", "tab_rev.tex"), "w") as f:
    for r in tab3:
        f.write("%s & %s & %d & %d & %d & %d & %s & %s & %.0f \\\\\n" % (
            r[0], LBL[r[1]], r[2], r[3], r[4], r[5], "--" if np.isnan(r[6]) else "%+.0f" % r[6],
            "--" if np.isnan(r[7]) else "%.0f" % r[7], r[8]))

# ------------------------------------------------------------------ RQ4: upgrade burden simulation
WARM, MEAS = 24, 36   # months of warm-up (not counted) and of measurement


def simulate(p, start, policy, use_ext):
    g = pv[(pv.provider == p) & pv.ga.notna() & pv.eos.notna()].set_index("minor").sort_index()
    ws = start + pd.DateOffset(months=WARM)
    we = ws + pd.DateOffset(months=MEAS)
    def deadline(m):
        r = g.loc[m]
        if use_ext and "eoes" in g and pd.notna(r.get("eoes")):
            return r.eoes
        return r.eos
    avail = g[(g.ga <= start)]
    if len(avail) == 0:
        return None
    cur = avail.index.max()
    t, windows, hops, ext_days, crossed, maxh = start, 0, 0, 0, [], 0
    while True:
        dl = deadline(cur)
        stop = min(dl, we) if pd.notna(dl) else we
        a = max(g.loc[cur].eos, t, ws)          # time spent past end of standard support, inside the window
        ext_days += max(0, (stop - a).days)
        if pd.isna(dl) or dl >= we:
            break
        t = dl
        cand = g[(g.ga <= t) & (g.index > cur)]
        cand = cand[[deadline(m) > t for m in cand.index]]
        if len(cand) == 0:
            return None
        new = cand.index.max() if policy == "leap" else cand.index.min()
        if t >= ws:
            windows += 1; hops += new - cur; crossed += list(range(cur + 1, new + 1)); maxh = max(maxh, new - cur)
        cur = new
    yrs = MEAS / 12
    return dict(provider=p, start=start, policy=policy, ext=use_ext, windows_py=windows / yrs, hops_py=hops / yrs,
                hops_per_window=hops / windows if windows else np.nan, ext_frac=ext_days / (we - ws).days,
                removals=int(rem.removed_in_minor.isin(crossed).sum()), max_hops=maxh)

sim = []
starts = pd.date_range("2020-10-01", "2021-12-01", freq="MS")
put("sim.starts", len(starts)); put("sim.warm", WARM); put("sim.meas", MEAS)
put("sim.first", (starts[0] + pd.DateOffset(months=WARM)).strftime("%B %Y"))
put("sim.last", (starts[-1] + pd.DateOffset(months=WARM + MEAS)).strftime("%B %Y"))
for p in PROVS:
    for s in starts:
        for pol in ("step", "leap"):
            for ext in (False, True):
                if ext and p in ("oke", "doks"):
                    continue
                r = simulate(p, s, pol, ext)
                if r:
                    sim.append(r)
sim = pd.DataFrame(sim)
sim.to_csv(os.path.join(DATA, "simulation.csv"), index=False, date_format="%Y-%m-%d")
hourly_premium = float(pricing.loc[pricing.item == "extended_premium_per_cluster_hour"].value.iloc[0])
put("price.premium", hourly_premium, "{:.2f}")
put("price.std", float(pricing.loc[pricing.item == "standard_per_cluster_hour"].value.iloc[0]), "{:.2f}")
put("price.ext", float(pricing.loc[pricing.item == "extended_total_per_cluster_hour"].value.iloc[0]), "{:.2f}")
put("price.year", hourly_premium * 24 * 365, "{:,.0f}")
tab4 = []
for p in PROVS:
    for ext in (False, True):
        for pol in ("step", "leap"):
            g = sim[(sim.provider == p) & (sim.policy == pol) & (sim.ext == ext)]
            if len(g) == 0:
                continue
            k = f"sim.{p}.{pol}.{'ext' if ext else 'std'}"
            put(k + ".n", len(g))
            put(k + ".win", g.windows_py.median(), "{:.1f}"); put(k + ".winlo", g.windows_py.min(), "{:.1f}"); put(k + ".winhi", g.windows_py.max(), "{:.1f}")
            put(k + ".hops", g.hops_py.median(), "{:.1f}")
            put(k + ".hpw", g.hops_per_window.median(), "{:.1f}"); put(k + ".hpwmax", g.max_hops.max(), "{:.0f}")
            put(k + ".extfrac", 100 * g.ext_frac.median(), "{:.0f}")
            put(k + ".cost", g.ext_frac.median() * hourly_premium * 24 * 365, "{:,.0f}")
            put(k + ".removals", g.removals.median() / (MEAS / 12), "{:.1f}")
            tab4.append((NAME[p], "extended" if ext else "standard", pol, len(g), g.windows_py.median(), g.windows_py.min(), g.windows_py.max(),
                         g.hops_py.median(), g.hops_per_window.median(), g.max_hops.max(),
                         100 * g.ext_frac.median() if ext else np.nan))
with open(os.path.join(PAPER, "gen", "tab_sim.tex"), "w") as f:
    for r in tab4:
        f.write("%s & %s & %s & %.1f (%.1f--%.1f) & %.1f & %.1f (max %.0f) & %s \\\\\n" % (
            r[0], r[1], r[2], r[4], r[5], r[6], r[7], r[8], r[9], "--" if np.isnan(r[10]) else "%.0f\\%%" % r[10]))

# API removals per minor
put("rem.total", len(rem)); put("rem.minors", rem.removed_in_minor.nunique())
for m, g in rem.groupby("removed_in_minor"):
    put(f"rem.{m}", len(g))
put("rem.since25", int((rem.removed_in_minor >= 25).sum()))

# ------------------------------------------------------------------ cross-check with endoflife.date
EOLP = {"eks": "amazon-eks", "aks": "azure-kubernetes-service", "gke": "google-kubernetes-engine"}
agree = []
for p, prod in EOLP.items():
    fp = os.path.join(RAW, "eol", prod + ".json")
    if not os.path.exists(fp):
        continue
    for r in json.load(open(fp))["result"]["releases"]:
        try:
            m = int(r["name"].split(".")[1])
        except Exception:
            continue
        row = pv[(pv.provider == p) & (pv.minor == m)]
        if len(row) == 0:
            continue
        row = row.iloc[0]
        for fld, key in (("ga", "releaseDate"), ("eos", "eolFrom"), ("eoes", "eoesFrom")):
            v = r.get(key)
            if v and fld in row and pd.notna(row[fld]):
                agree.append((p, m, fld, (pd.Timestamp(v) - row[fld]).days, row.get(fld + "_prec", "day")))
agree = pd.DataFrame(agree, columns=["provider", "minor", "field", "diff", "prec"])
agree.to_csv(os.path.join(DATA, "crosscheck_endoflife.csv"), index=False)
dayp = agree[agree.prec == "day"]
put("xc.n", len(agree)); put("xc.day.n", len(dayp)); put("xc.day.exact", int((dayp["diff"] == 0).sum()))
put("xc.day.within7", int((dayp["diff"].abs() <= 7).sum()))
put("xc.month.n", int((agree.prec == "month").sum())); put("xc.month.within31", int((agree[agree.prec == "month"]["diff"].abs() <= 31).sum()))
put("xc.maxabs", agree["diff"].abs().max())

# ------------------------------------------------------------------ figures
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 7, "font.family": "serif", "axes.linewidth": 0.5, "pdf.fonttype": 42})
COL = {"eks": "#257de0", "aks": "#f47230", "gke": "#00b894", "oke": "#f2a600", "doks": "#ee7fac"}  # validated categorical palette (dataviz skill)
MK = {"eks": "o", "aks": "s", "gke": "^", "oke": "D", "doks": "v"}

# Fig 1: timeline
provs = [p for p in PROVS if p in pv.provider.unique()]
fig, axes = plt.subplots(len(provs), 1, figsize=(7.16, 1.15 * len(provs) + 0.4), sharex=True, squeeze=False)
axes = axes[:, 0]
for ax, p in zip(axes, provs):
    g = pv[(pv.provider == p) & pv.ga.notna()].sort_values("minor")
    g = g[g.ga >= pd.Timestamp("2018-06-01")]
    for _, r in g.iterrows():
        y = r.minor
        if pd.notna(r.up_release):
            ax.plot([r.up_release, r.ga], [y, y], color="0.7", lw=0.8)
            ax.plot(r.up_release, y, "|", color="0.3", ms=3)
        if pd.notna(r.eos):
            ax.barh(y, (r.eos - r.ga).days, left=r.ga, height=0.7, color=COL[p], alpha=0.85, lw=0)
            if "eoes" in r and pd.notna(r.eoes):
                ax.barh(y, (r.eoes - r.eos).days, left=r.eos, height=0.7, color=COL[p], alpha=0.3, hatch="////", lw=0)
    ax.axvline(CUTOFF, color="k", lw=0.5, ls=":")
    ax.set_ylabel(NAME[p] + "\nminor (1.x)")
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(4))
    ax.grid(axis="x", lw=0.3, color="0.85")
axes[-1].set_xlim(pd.Timestamp("2018-06-01"), pd.Timestamp("2029-01-01"))
fig.tight_layout(h_pad=0.3)
fig.savefig(os.path.join(PAPER, "fig", "timeline.pdf")); plt.close(fig)

# Fig 2: lag vs upstream release date
fig, ax = plt.subplots(figsize=(3.45, 2.3))
for p in provs:
    g = lag[(lag.provider == p) & (lag.kind == "ga")]
    if len(g) == 0:
        continue
    ax.plot(g.up_release, g.lag_days, MK[p], color=COL[p], ms=3, label=NAME[p], alpha=0.85, mew=0)
ax.axvline(up.release.get(CADENCE_MINOR), color="k", lw=0.5, ls=":")
ax.set_ylabel("days from upstream release to GA"); ax.set_xlabel("upstream release date of the minor version")
ax.set_ylim(bottom=0); ax.text(up.release.get(CADENCE_MINOR), ax.get_ylim()[1] * 0.97, " 1.22", fontsize=6, va="top")
ax.legend(frameon=False, ncol=5, fontsize=6, loc="lower center", bbox_to_anchor=(0.5, 1.0), handletextpad=0.2, columnspacing=0.8); ax.grid(lw=0.3, color="0.88")
fig.tight_layout(); fig.savefig(os.path.join(PAPER, "fig", "lag.pdf")); plt.close(fig)

# Fig 3: standard window per minor
fig, ax = plt.subplots(figsize=(3.45, 2.2))
for p in provs:
    g = win[win.provider == p].sort_values("minor")
    ax.plot(g.minor, g.std_days / 30.44, MK[p] + "-", color=COL[p], ms=3, lw=0.6, label=NAME[p], mew=0)
ax.plot(upw.index, upw / 30.44, "k:", lw=0.8, label="upstream")
ax.axvline(CADENCE_MINOR - 0.5, color="k", lw=0.5, ls=":")
ax.set_xlabel("minor version (1.x)"); ax.set_ylabel("standard support (months)")
ax.set_xlim(9.5, max(win.minor.max(), 30) + 0.5)
ax.legend(frameon=False, ncol=6, fontsize=6, loc="lower center", bbox_to_anchor=(0.5, 1.0), handletextpad=0.2, columnspacing=0.8); ax.grid(lw=0.3, color="0.88")
fig.tight_layout(); fig.savefig(os.path.join(PAPER, "fig", "window.pdf")); plt.close(fig)

# Fig 4: simulation, grouped by provider
fig, ax = plt.subplots(figsize=(3.45, 2.1))
combos = [(False, "step"), (False, "leap"), (True, "step"), (True, "leap")]
ccol = ["#257de0", "#f47230", "#00b894", "#f2a600"]
clab = ["standard, step", "standard, leap", "extended, step", "extended, leap"]
sp = [p for p in provs if p in sim.provider.unique()]
w = 0.2
for ci, (ext, pol) in enumerate(combos):
    for pi, p in enumerate(sp):
        g = sim[(sim.provider == p) & (sim.policy == pol) & (sim.ext == ext)]
        if len(g) == 0:
            continue
        x = pi + (ci - 1.5) * w
        m = g.windows_py.median()
        ax.bar(x, m, w * 0.9, color=ccol[ci], hatch="////" if ext else "", edgecolor="white", lw=0,
               label=clab[ci] if pi == 0 else None)
        ax.errorbar(x, m, yerr=[[m - g.windows_py.min()], [g.windows_py.max() - m]], color="0.3", lw=0.5, capsize=1)
        ax.text(x, g.windows_py.max() + 0.08, "%.0f" % g.hops_per_window.median(), ha="center", fontsize=5, color="0.2")
ax.set_xticks(range(len(sp))); ax.set_xticklabels([NAME[p] for p in sp])
ax.set_ylabel("upgrade windows per year"); ax.set_ylim(0, 4.6)
ax.legend(frameon=False, fontsize=5.5, ncol=2, loc="upper right"); ax.grid(axis="y", lw=0.3, color="0.88")
fig.tight_layout(); fig.savefig(os.path.join(PAPER, "fig", "sim.pdf")); plt.close(fig)

# ------------------------------------------------------------------ write numbers
with open(os.path.join(PAPER, "gen", "numbers.tex"), "w") as fh:
    fh.write("% generated by scripts/05_analyze.py -- do not edit by hand\n")
    for k in sorted(N):
        fh.write("\\expandafter\\def\\csname res@%s\\endcsname{%s}\n" % (k, N[k].replace("%", "\\%")))
print(len(N), "numbers written")
