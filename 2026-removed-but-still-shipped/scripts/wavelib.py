"""Shared logic for the removal-wave analysis (04_waves.py, 05_monotonic.py)."""
import gzip, json, re, datetime as dt
from render import ROOT, db, render, removal_table, minor

DATA, RAW = ROOT / "data", ROOT / "raw"
T = removal_table()
FALLBACK = ["1.25.0", "1.28.0", "1.31.0", "1.35.0"]
SEMVER_PRE = re.compile(r"^v?\d+\.\d+\.\d+-")
_c = None


def _conn():
    global _c
    if _c is None:
        _c = db()
    return _c
_state = {}


def pdate(s):
    s = (s or "").strip()
    try:
        d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
    except Exception:
        m = re.match(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d:\d\d)", s)
        return dt.datetime.fromisoformat(m.group(1) + "T" + m.group(2)).replace(tzinfo=dt.timezone.utc) if m else None


def load(W):
    """Return (history per (repo_id, chart), removal date of W, set of APIs removed in W)."""
    WM = minor(W)
    RW = {f"{a}|{k}" for (a, k), (_, rem, _r) in T.items() if minor(rem) == WM}
    REL = json.load(open(DATA / "k8s_releases.json"))
    D = dt.datetime.fromisoformat(REL[f"v{W}"].replace("Z", "+00:00"))
    pk = {}
    for l in open(RAW / "artifacthub_packages.jsonl"):
        p = json.loads(l); r = p["repository"]
        pk[(r["repository_id"], p["name"])] = {  # only the fields used by preference()
            "official": p.get("official"), "stars": p.get("stars"),
            "repository": {k: r.get(k) for k in ("verified_publisher", "official", "cncf")}}
    # two passes to keep memory low on a shared host: first find the charts with a version
    # before D (the only ones in the cohort), then load only their histories
    cohort = set()
    for l in gzip.open(DATA / "versions.jsonl.gz", "rt"):
        v = json.loads(l)
        k = (v["repository_id"], v["chart"])
        if k in pk and k not in cohort:
            d = pdate(v["created"])
            if d is not None and 2015 <= d.year and d < D:
                cohort.add(k)
    hist = {}
    for l in gzip.open(DATA / "versions.jsonl.gz", "rt"):
        v = json.loads(l)
        k = (v["repository_id"], v["chart"])
        if k not in cohort or v["type"] == "library" or SEMVER_PRE.match(v["version"]) or not v["url"]:
            continue
        d = pdate(v["created"])
        if d is None or d.year < 2015:  # missing or placeholder timestamps (e.g. 0001-01-01)
            continue
        hist.setdefault(k, []).append({"version": v["version"], "created": v["created"], "url": v["url"],
                                       "kubeVersion": v["kubeVersion"], "_d": d})
    _state.update(W=W, WM=WM, RW=RW, pk=pk)
    return hist, D, RW


def preference(key):
    """Rank used to pick one representative among mirrored copies of the same chart:
    verified publisher, then official, then CNCF, then stars, then repository id."""
    p = _state["pk"].get(key) or {}
    r = p.get("repository") or {}
    return (bool(r.get("verified_publisher")), bool(r.get("official")) or bool(p.get("official")),
            bool(r.get("cncf")), p.get("stars") or 0, key[0])


def probe(v):
    """True: renders without any API removed in W; False: emits one; None: no successful render."""
    W, WM, RW = _state["W"], _state["WM"], _state["RW"]
    for kube in [W] + [f for f in FALLBACK if minor(f) > WM]:
        r = render(_conn(), v["url"], kube)
        if r["status"] == "ok":
            return not any(o in RW for o in r["objs"])
        if r["status"] != "kube_incompatible":
            return None
    return None


def baseline_render(v):
    return render(_conn(), v["url"], _state["W"])
