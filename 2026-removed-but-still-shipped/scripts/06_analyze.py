#!/usr/bin/env python3
"""Step 6: every number, table and figure in the paper.

Reads data/*.jsonl.gz and writes paper/gen/numbers.tex, paper/gen/*.tex and
paper/fig/*.pdf, plus derived CSV tables in data/derived/.
Usage: 06_analyze.py <collection date YYYY-MM-DD>
"""
import gzip, json, sys, math, re, pathlib, datetime as dt, collections
import numpy as np, pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.proportion import proportion_confint
from lifelines import KaplanMeierFitter, CoxPHFitter
from lifelines.statistics import logrank_test
from lifelines.utils import median_survival_times
import matplotlib
matplotlib.use("pdf")
import matplotlib.pyplot as plt

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from render import removal_table, minor, classify  # noqa: E402
from wavelib import pdate  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA, PAPER = ROOT / "data", ROOT / "paper"
GEN, FIG, DER = PAPER / "gen", PAPER / "fig", DATA / "derived"
for d in (GEN, FIG, DER):
    d.mkdir(parents=True, exist_ok=True)
COLLECT = dt.datetime.fromisoformat(sys.argv[1]).replace(tzinfo=dt.timezone.utc)
TARGET = "1.35.0"
WAVES = ["1.16.0", "1.22.0", "1.25.0"]
T = removal_table()
REL = json.load(open(DATA / "k8s_releases.json"))
N = {}
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#6b6b6b"
plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.linewidth": 0.6, "pdf.fonttype": 42,
                     "axes.edgecolor": "#444444", "xtick.color": "#444444", "ytick.color": "#444444"})


def fmt(x, nd=1):
    if isinstance(x, (int, np.integer)):
        return f"{x:,}".replace(",", "{,}")
    return f"{x:.{nd}f}"


def fmtp(p):
    """p-value for LaTeX: 0.029, 1.7\\times10^{-8}"""
    if p >= 0.001:
        return f"{p:.2g}"
    m, e = f"{p:.1e}".split("e")
    return f"{m}\\times10^{{{int(e)}}}"


def put(k, v, nd=1):
    N[k] = fmt(v, nd) if not isinstance(v, str) else v


def pct(k, a, b, nd=1):
    """store a/b as percent with Wilson 95% CI"""
    p = 100 * a / b if b else float("nan")
    lo, hi = proportion_confint(a, b, method="wilson") if b else (float("nan"),) * 2
    put(k + ".n", int(a)); put(k + ".N", int(b)); put(k + ".pct", p, nd)
    put(k + ".lo", 100 * lo, nd); put(k + ".hi", 100 * hi, nd)
    return p, 100 * lo, 100 * hi


def read(name):
    return [json.loads(l) for l in gzip.open(DATA / name, "rt")]


def removed_release(key):
    a, k = key.split("|", 1)
    t = T.get((a, k))
    return minor(t[1]) if t else None


# ---------------------------------------------------------------- removal table
put("tab.pairs", len(T)); put("tab.releases", len({minor(v[1]) for v in T.values()}))

# ---------------------------------------------------------------- population
RAWMETA = ROOT / "raw" if (ROOT / "raw" / "artifacthub_packages.jsonl").exists() else DATA / "raw-meta"
pk = [json.loads(l) for l in open(RAWMETA / "artifacthub_packages.jsonl")]
meta = json.load(open(RAWMETA / "artifacthub_meta.json"))
repos = pd.read_csv(DATA / "repos.csv")
put("pop.ah_total", int(meta["reported_total"])); put("pop.ah_unique", len(pk))
put("pop.repos", len(repos)); put("pop.repos_oci", int((repos.status == "oci").sum()))
put("pop.repos_ok", int((repos.status == "ok").sum()))
put("pop.repos_fail", int(((repos.status != "ok") & (repos.status != "oci")).sum()))
put("pop.index_entries", int(repos.n_entries.sum()))
put("pop.collect_date", sys.argv[1])
skipped = json.load(open(DATA / "cross_section_skipped.json"))
# split packages that could not be matched to an index entry: repository unavailable vs version missing
idx_keys = set()
for l in gzip.open(DATA / "versions.jsonl.gz", "rt"):
    v = json.loads(l); idx_keys.add((v["repository_id"], v["chart"], v["version"]))
rstat = dict(zip(repos.repository_id, repos.status))
unavail = missing = 0
for p in pk:
    rid = p["repository"]["repository_id"]
    if rstat.get(rid) in ("oci",):
        continue
    if rstat.get(rid) != "ok":
        unavail += 1
    elif (rid, p["name"], str(p["version"])) not in idx_keys:
        missing += 1
put("pop.pk_repo_unavailable", unavail); put("pop.pk_version_missing", missing)
put("pop.pk_oci", sum(1 for p in pk if rstat.get(p["repository"]["repository_id"]) == "oci"))
put("pop.skip_oci", int(skipped.get("oci_or_noindex", 0)))
put("pop.skip_notinindex", int(skipped.get("version_not_in_index", 0)))
put("pop.skip_library", int(skipped.get("library", 0)))

# ---------------------------------------------------------------- RQ1 cross-section
cs = pd.DataFrame(read(f"cross_section_{TARGET}.jsonl.gz"))
def restatus(url, status, err):
    """re-derive the failure class from the stored error text (classifier refined during collection)"""
    if not str(url).lower().startswith(("http://", "https://")):
        return "oci_url"
    if status in ("render_error", "values_required", "missing_dependency", "kube_incompatible"):
        return classify(err or "")
    return status


cs["status"] = [restatus(u, s_, e) for u, s_, e in zip(cs.url, cs.status, cs.err)]
# mirrors: identical (name, version, creation time) published by several repositories are one chart;
# keep the preferred copy (verified, official, CNCF, stars, repository id), as in wavelib.preference
cs["official"] = cs.repo_official | cs.pkg_official
put("pop.cs_before_dedup", len(cs))
cs = (cs.sort_values(["verified_publisher", "official", "cncf", "stars", "repository_id"], ascending=False)
        .drop_duplicates(["name", "version", "created"], keep="first"))
put("pop.cs_mirrors", int(N["pop.cs_before_dedup"].replace("{,}", "")) - len(cs))
cs["created_d"] = pd.to_datetime([d if (d is not None and d.year >= 2015) else None for d in cs.created.map(pdate)], utc=True)
put("rq1.no_date", int(cs.created_d.isna().sum()))
cs["age_days"] = (COLLECT - cs.created_d).dt.days
cs["active"] = cs.age_days <= 365
cs["removed_any"] = cs.removed.map(len) > 0
cs["official"] = cs.repo_official | cs.pkg_official
cs["has_kv"] = cs.kubeVersion.str.strip() != ""
put("rq1.rendered_attempt", len(cs))
st = cs.status.value_counts()
for s in ["ok", "oci_url", "download_error", "kube_incompatible", "values_required", "missing_dependency", "render_error", "timeout"]:
    pct(f"rq1.status.{s}", int(st.get(s, 0)), len(cs))
labels_st = {"ok": "Rendered", "values_required": "Requires user values", "download_error": "Archive not downloadable",
             "oci_url": "Index entry points to OCI registry", "kube_incompatible": "Refused by \\texttt{kubeVersion}",
             "missing_dependency": "Dependency missing from archive", "render_error": "Other template error", "timeout": "Timeout"}
with open(GEN / "tab_status.tex", "w") as f:
    f.write("% generated by scripts/06_analyze.py\n\\begin{tabular}{@{}lrr@{}}\n\\toprule\nOutcome & Charts & \\% \\\\\n\\midrule\n")
    for s_, lab in labels_st.items():
        n_ = int(st.get(s_, 0))
        if n_:
            f.write(f"{lab} & {fmt(n_)} & {100 * n_ / len(cs):.1f} \\\\\n")
    f.write(f"\\midrule\nTotal & {fmt(len(cs))} & 100.0 \\\\\n\\bottomrule\n\\end{{tabular}}\n")
ok = cs[cs.status == "ok"].copy()
put("rq1.ok", len(ok))
pct("rq1.removed", int(ok.removed_any.sum()), len(ok))
for lab, sub in [("active", ok[ok.active]), ("inactive", ok[~ok.active])]:
    pct(f"rq1.removed.{lab}", int(sub.removed_any.sum()), len(sub))
pct("rq1.active_share", int(ok.active.sum()), len(ok))
pct("rq1.removed.ahdep", int(ok[ok.ah_deprecated].removed_any.sum()), int(ok.ah_deprecated.sum()))
pct("rq1.removed.notahdep", int(ok[~ok.ah_deprecated].removed_any.sum()), int((~ok.ah_deprecated).sum()))
# recently released and still affected
for days in (90, 365):
    sub = ok[ok.age_days <= days]
    pct(f"rq1.removed.last{days}", int(sub.removed_any.sum()), len(sub))
# by removal release (chart counted once per release)
rel_counts = collections.Counter(); kind_counts = collections.Counter()
for r in ok.itertuples():
    rels = {removed_release(k) for k in r.removed}
    for m in rels:
        rel_counts[m] += 1
    for k in r.removed:
        kind_counts[k] += 1
for m in sorted(rel_counts):
    pct(f"rq1.byrel.{m}", rel_counts[m], len(ok))
for m in sorted(rel_counts):
    pct(f"rq1.byrel_active.{m}", sum(1 for r in ok[ok.active].itertuples() if any(removed_release(k) == m for k in r.removed)), int(ok.active.sum()))
top = kind_counts.most_common(12)
with open(GEN / "tab_kinds.tex", "w") as f:
    f.write("% generated by scripts/06_analyze.py\n\\resizebox{\\columnwidth}{!}{\\begin{tabular}{@{}llrr@{}}\n\\toprule\n"
            "API version & Kind & Removed & Charts \\\\\n\\midrule\n")
    for k, n in top:
        a, kind = k.split("|", 1)
        f.write(f"\\texttt{{{a}}} & {kind} & 1.{removed_release(k)} & {fmt(n)} \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}}\n")
pd.DataFrame([{"api": k, "charts": n, "removed_in": removed_release(k)} for k, n in kind_counts.most_common()]).to_csv(DER / "rq1_kinds.csv", index=False)
put("rq1.n_kinds", len(kind_counts))
# number of distinct repos affected; concentration
aff = ok[ok.removed_any]
put("rq1.aff_repos", int(aff.repository_id.nunique()))
rc = aff.groupby("repo").size().sort_values(ascending=False)
put("rq1.aff_top10repos_share", 100 * rc.head(10).sum() / len(aff) if len(aff) else 0)
# age profile of affected charts
put("rq1.aff_age_median_days", int(aff.age_days.median()) if len(aff) else 0)
put("rq1.ok_age_median_days", int(ok.age_days.median()))
# figure 1: share affected by years since last release
bins = [0, 0.5, 1, 2, 3, 4, 5, 100]
labels = ["<0.5", "0.5-1", "1-2", "2-3", "3-4", "4-5", ">5"]
ok["agebin"] = pd.cut(ok.age_days / 365.25, bins=bins, labels=labels, right=False)
g = ok.groupby("agebin", observed=False).agg(n=("removed_any", "size"), k=("removed_any", "sum"))
g["p"] = 100 * g.k / g.n
ci = [proportion_confint(k, n, method="wilson") if n else (np.nan, np.nan) for k, n in zip(g.k, g.n)]
g["lo"] = [100 * c[0] for c in ci]; g["hi"] = [100 * c[1] for c in ci]
g.to_csv(DER / "fig_age.csv")
fig, ax = plt.subplots(figsize=(3.4, 2.0))
x = np.arange(len(g))
ax.bar(x, g.p, color=BLUE, width=0.62)
ax.errorbar(x, g.p, yerr=[g.p - g.lo, g.hi - g.p], fmt="none", ecolor="#333333", elinewidth=0.7, capsize=2)
ax.set_xticks(x, [f"{l}\n({n})" for l, n in zip(labels, g.n)], fontsize=6)
ax.set_ylim(0, max(10, float(np.nanmax(g.hi)) * 1.15))
ax.set_xlabel("Years since latest release (charts in bin)")
ax.set_ylabel("Charts emitting a removed API (%)")
ax.yaxis.grid(True, color="#e5e5e5", linewidth=0.5); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig(FIG / "fig_age.pdf"); plt.close(fig)

# ---------------------------------------------------------------- RQ2 kubeVersion
pct("rq2.kv_declared", int(cs.has_kv.sum()), len(cs))
pct("rq2.kv_declared.ok", int(ok.has_kv.sum()), len(ok))
pct("rq2.kv_declared.aff", int(aff.has_kv.sum()), len(aff))
pct("rq2.kv_declared.notaff", int(ok[~ok.removed_any].has_kv.sum()), int((~ok.removed_any).sum()))
upper = re.compile(r"<|~|\^|\s-\s|^\s*=?\s*v?\d+\.\d+(\.\d+)?\s*$")
cs["kv_upper"] = cs.kubeVersion.map(lambda s: bool(s.strip()) and bool(upper.search(s)))
pct("rq2.kv_upper", int(cs.kv_upper.sum()), int(cs.has_kv.sum()))
pct("rq2.kv_upper.aff", int(cs[cs.status.eq("ok") & cs.removed_any].kv_upper.sum()), len(aff))
ki = cs[cs.status == "kube_incompatible"]
put("rq2.kube_incompat", len(ki))
# 2x2: declares kubeVersion x emits removed API
ct = pd.crosstab(ok.has_kv, ok.removed_any)
from scipy.stats import fisher_exact  # noqa: E402
if ct.shape == (2, 2):
    orr, pv = fisher_exact(ct.values)
    put("rq2.fisher_or", orr, 2); put("rq2.fisher_p", fmtp(pv))
# kubeVersion floor of charts that emit removed APIs: lower bound >= removal release?
lowb = re.compile(r">=?\s*v?1\.(\d+)")
def floor(s):
    m = lowb.search(s or "")
    return int(m.group(1)) if m else None
aff2 = aff.copy(); aff2["kv_floor"] = aff2.kubeVersion.map(floor)
contra = aff2[aff2.apply(lambda r: r.kv_floor is not None and not pd.isna(r.kv_floor) and any((removed_release(k) or 99) <= r.kv_floor for k in r.removed), axis=1)]
put("rq2.contradict", len(contra))
pct("rq2.contradict_of_floor", len(contra), int(aff2.kv_floor.notna().sum()))

# ---------------------------------------------------------------- RQ4 cross-sectional model
m = ok.copy()
m["y"] = m.removed_any.astype(int)
m["log_stars"] = np.log1p(m.stars.astype(float))
for c in ["verified_publisher", "official", "cncf", "active", "has_kv", "signed", "has_values_schema"]:
    m[c] = m[c].astype(int)
# official and CNCF charts have too few affected charts (see rq4.removed.*) for stable estimates; reported descriptively
form = "y ~ verified_publisher + log_stars + active + has_kv"
try:
    lr = smf.glm(form, data=m, family=sm.families.Binomial()).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(m.repository_id)[0]})
    rows = []
    for v in ["verified_publisher", "log_stars", "active", "has_kv"]:
        o = math.exp(lr.params[v]); lo, hi = np.exp(lr.conf_int().loc[v])
        put(f"rq4.or.{v}", o, 2); put(f"rq4.or.{v}.lo", lo, 2); put(f"rq4.or.{v}.hi", hi, 2)
        put(f"rq4.or.{v}.p", fmtp(lr.pvalues[v]))
        rows.append((v, o, lo, hi, lr.pvalues[v]))
    put("rq4.lr.n", int(lr.nobs)); put("rq4.lr.clusters", int(m.repository_id.nunique()))
    names = {"verified_publisher": "Verified publisher", "official": "Official (repo or package)", "cncf": "CNCF repository",
             "log_stars": "$\\log(1+\\text{stars})$", "active": "Released in last 12 months", "has_kv": "Declares \\texttt{kubeVersion}"}
    with open(GEN / "tab_logit.tex", "w") as f:
        f.write("% generated by scripts/06_analyze.py\n\\begin{tabular}{@{}lrrr@{}}\n\\toprule\nPredictor & OR & 95\\% CI & $p$ \\\\\n\\midrule\n")
        for v, o, lo, hi, p in rows:
            f.write(f"{names[v]} & {o:.2f} & {lo:.2f}--{hi:.2f} & ${fmtp(p)}$ \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")
except Exception as e:  # noqa
    print("logit failed", e)
for c in ["verified_publisher", "official", "cncf"]:
    pct(f"rq4.removed.{c}1", int(ok[ok[c]].removed_any.sum()), int(ok[c].sum()))
    pct(f"rq4.removed.{c}0", int(ok[~ok[c]].removed_any.sum()), int((~ok[c]).sum()))
for c in ["verified_publisher", "official", "cncf"]:
    sub = ok[ok.active]
    pct(f"rq4.removed_active.{c}1", int(sub[sub[c]].removed_any.sum()), int(sub[c].sum()))
    pct(f"rq4.removed_active.{c}0", int(sub[~sub[c]].removed_any.sum()), int((~sub[c]).sum()))

# ---------------------------------------------------------------- RQ3 waves
pkmeta = {(p["repository"]["repository_id"], p["name"]): p for p in pk}
km_curves = {}
wave_rows = []
for W in WAVES:
    f = DATA / f"wave_{W}.jsonl.gz"
    if not f.exists():
        continue
    w = pd.DataFrame(read(f"wave_{W}.jsonl.gz"))
    w["baseline_status"] = [s_ if s_ in ("ok", "download_error", "timeout", "oci_url") else classify(e or "")
                            for s_, e in zip(w.baseline_status, w.baseline_err)]
    D = dt.datetime.fromisoformat(REL[f"v{W}"].replace("Z", "+00:00"))
    tag = "w" + str(minor(W))
    put(f"{tag}.date", D.date().isoformat())
    put(f"{tag}.cohort", len(w))
    put(f"{tag}.mirrors", int(w.n_mirrors.sum()))
    bs = w.baseline_status.value_counts()
    put(f"{tag}.base_ok", int(bs.get("ok", 0)))
    pct(f"{tag}.base_okshare", int(bs.get("ok", 0)), len(w))
    pct(f"{tag}.base_kubeincompat", int(bs.get("kube_incompatible", 0)), len(w))
    pct(f"{tag}.base_download", int(bs.get("download_error", 0)), len(w))
    okw = w[w.baseline_status == "ok"].copy()
    okw["affected"] = okw.baseline_removed_W.map(len) > 0
    pct(f"{tag}.affected", int(okw.affected.sum()), len(okw))
    pct(f"{tag}.ready", int((~okw.affected).sum()), len(okw))
    a = okw[okw.affected].copy()
    a["after"] = a.n_after > 0
    pct(f"{tag}.aff_norelease", int((~a.after).sum()), len(a))
    put(f"{tag}.aff_toprepo_pct", 100 * a.repository_id.value_counts().iloc[0] / len(a) if len(a) else 0, 1)
    put(f"{tag}.aff_repos", int(a.repository_id.nunique()))
    act = a[a.after].copy()
    act["event"] = act.event_created.notna()
    pct(f"{tag}.act_migrated", int(act.event.sum()), len(act))
    pct(f"{tag}.act_never", int((~act.event).sum()), len(act))
    # durations in days from removal release
    act["t_event"] = act.event_created.map(lambda s: (pdate(s) - D).days if s else np.nan)
    act["t_cens"] = (COLLECT - D).days
    act["dur"] = np.where(act.event, act.t_event, act.t_cens).astype(float)
    act["dur"] = act["dur"].clip(lower=0.5)
    kmf = KaplanMeierFitter().fit(act["dur"], act["event"])
    km_curves[W] = kmf
    med = kmf.median_survival_time_
    ci = median_survival_times(kmf.confidence_interval_)
    put(f"{tag}.km_median", med if np.isfinite(med) else float("nan"), 0)
    put(f"{tag}.km_median_lo", float(ci.iloc[0, 0]), 0); put(f"{tag}.km_median_hi", float(ci.iloc[0, 1]), 0)
    for d in (30, 90, 180, 365, 730):
        put(f"{tag}.mig_by{d}", 100 * (1 - float(kmf.survival_function_at_times(d).iloc[0])), 1)
    ev_ = act[act.event]
    put(f"{tag}.ev_toprepo_pct", 100 * ev_.repository_id.value_counts().iloc[0] / len(ev_) if len(ev_) else 0, 1)
    put(f"{tag}.ev_topday_pct", 100 * ev_.event_created.str[:10].value_counts().iloc[0] / len(ev_) if len(ev_) else 0, 1)
    q = act[act.event].t_event
    put(f"{tag}.ev_q1", float(q.quantile(0.25)), 0); put(f"{tag}.ev_q3", float(q.quantile(0.75)), 0)
    # covariates for Cox / logrank
    for c, key in [("verified", "verified_publisher"), ("official", "official"), ("cncf", "cncf")]:
        def fl(r, key=key):
            p = pkmeta.get((r.repository_id, r.chart))
            if p is None:
                return 0
            if key == "official":
                return int(bool(p.get("official")) or bool(p["repository"].get("official")))
            return int(bool(p["repository"].get(key)))
        act[c] = act.apply(fl, axis=1)
        okw[c] = okw.apply(fl, axis=1)
    act["log_stars"] = act.apply(lambda r: math.log1p((pkmeta.get((r.repository_id, r.chart)) or {}).get("stars", 0)), axis=1)
    lt = logrank_test(act[act.verified == 1].dur, act[act.verified == 0].dur, act[act.verified == 1].event, act[act.verified == 0].event)
    put(f"{tag}.logrank_verified_p", fmtp(lt.p_value))
    put(f"{tag}.n_verified", int(act.verified.sum()))
    for c in ["verified", "official", "cncf"]:
        pct(f"{tag}.ready.{c}1", int((~okw[okw[c] == 1].affected).sum()), int((okw[c] == 1).sum()))
        pct(f"{tag}.ready.{c}0", int((~okw[okw[c] == 0].affected).sum()), int((okw[c] == 0).sum()))
    try:
        cph = CoxPHFitter().fit(act[["dur", "event", "verified", "log_stars", "repository_id"]],
                                "dur", "event", cluster_col="repository_id")
        for v in ["verified", "log_stars"]:
            s = cph.summary.loc[v]
            put(f"{tag}.hr.{v}", float(s["exp(coef)"]), 2)
            put(f"{tag}.hr.{v}.lo", float(s["exp(coef) lower 95%"]), 2)
            put(f"{tag}.hr.{v}.hi", float(s["exp(coef) upper 95%"]), 2)
            put(f"{tag}.hr.{v}.p", fmtp(float(s['p'])))
    except Exception as e:  # noqa
        print("cox failed", W, e)
    # which APIs drove the wave
    kc = collections.Counter(k for ks in a.baseline_removed_W for k in ks)
    for i, (k, n) in enumerate(kc.most_common(3)):
        put(f"{tag}.topapi{i}", "\\texttt{" + k.replace("|", "} ") ); put(f"{tag}.topapi{i}.pct", 100 * n / len(a), 1)
    wave_rows.append((W, len(w), int(bs.get("ok", 0)), int(okw.affected.sum()), int((~a.after).sum()), len(act), int(act.event.sum()), med))
    act.drop(columns=[]).to_csv(DER / f"wave_{W}_affected.csv", index=False)

with open(GEN / "tab_waves.tex", "w") as f:
    f.write("% generated by scripts/06_analyze.py\n\\begin{tabular}{@{}lrrrrrrr@{}}\n\\toprule\n"
            "Wave & Cohort & Rendered & Affected & No later & At risk & Migrated & Median \\\\\n"
            " & & & & release & & & (days) \\\\\n\\midrule\n")
    for W, n, okn, affn, norel, risk, ev, med in wave_rows:
        mm = f"{med:.0f}" if np.isfinite(med) else "n/r"
        f.write(f"1.{minor(W)} & {fmt(n)} & {fmt(okn)} & {fmt(affn)} & {fmt(norel)} & {fmt(risk)} & {fmt(ev)} & {mm} \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n")

if km_curves:
    fig, ax = plt.subplots(figsize=(3.4, 2.2))
    styles = {"1.16.0": (GRAY, ":"), "1.22.0": (BLUE, "-"), "1.25.0": (ORANGE, "--")}
    for W, kmf in km_curves.items():
        sf = kmf.survival_function_
        col, ls = styles[W]
        ax.step(sf.index / 30.44, 100 * (1 - sf.iloc[:, 0]), where="post", color=col, ls=ls, lw=1.4, label=f"Removal in 1.{minor(W)}")
    ax.set_xlim(0, 36); ax.set_ylim(0, 100)
    ax.set_xlabel("Months after the removal release"); ax.set_ylabel("Affected charts migrated (%)")
    ax.yaxis.grid(True, color="#e5e5e5", linewidth=0.5); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right", fontsize=7)
    fig.tight_layout(); fig.savefig(FIG / "fig_km.pdf"); plt.close(fig)

# ---------------------------------------------------------------- monotonicity validation
for W in WAVES:
    f = DATA / f"monotonic_{W}.jsonl.gz"
    if not f.exists():
        continue
    rows = read(f"monotonic_{W}.jsonl.gz")
    tag = "mono" + str(minor(W))
    n = len(rows); early = regress = 0; agree = 0
    for r in rows:
        seq = [s for s in r["ready"]]
        vers = r["versions"]
        first = next((i for i, s in enumerate(seq) if s is True), None)
        ev = r["event_version"]
        evi = vers.index(ev) if ev in vers else None
        if first == evi or (first is None and ev is None):
            agree += 1
        elif first is not None and evi is not None and first < evi:
            early += 1
        if first is not None and any(s is False for s in seq[first + 1:]):
            regress += 1
    put(f"{tag}.n", n); pct(f"{tag}.agree", agree, n); pct(f"{tag}.early", early, n); pct(f"{tag}.regress", regress, n)

# ---------------------------------------------------------------- stock Helm vs emulated discovery
f = DATA / f"stock_vs_emulated_{TARGET}.jsonl.gz"
if f.exists():
    sv = pd.DataFrame(read(f.name))
    put("stock.n", len(sv))
    svok = sv[sv.stock_status == "ok"].copy()
    put("stock.ok", len(svok))
    svok["e"] = svok.emulated_removed.map(len) > 0
    svok["s"] = svok.stock_removed.map(len) > 0
    pct("stock.emu_aff", int(svok.e.sum()), len(svok))
    pct("stock.stock_aff", int(svok.s.sum()), len(svok))
    pct("stock.only_stock", int((svok.s & ~svok.e).sum()), len(svok))
    pct("stock.only_emu", int((~svok.s & svok.e).sum()), len(svok))
    pct("stock.differ", int((svok.s != svok.e).sum()), len(svok))
    put("stock.ratio", (svok.s.sum() / svok.e.sum()) if svok.e.sum() else float("nan"), 1)

# ---------------------------------------------------------------- write
with open(GEN / "numbers.tex", "w") as f:
    f.write("% generated by scripts/06_analyze.py -- do not edit by hand\n")
    for k in sorted(N):
        f.write(f"\\expandafter\\def\\csname res@{k}\\endcsname{{{N[k]}}}\n")
json.dump(N, open(DER / "numbers.json", "w"), indent=1, sort_keys=True)
print(len(N), "numbers")
