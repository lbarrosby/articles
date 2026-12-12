#!/usr/bin/env python3
"""Parse every captured copy (Internet Archive snapshots and live copy) of each provider's
official Kubernetes version calendar into long-format observations.

Output data/observations.csv with one row per (provider, snapshot, minor, field):
  provider, snapshot_date, source, minor, field, raw, date, precision
Fields:
  upstream  upstream release date as printed by the provider
  preview   first preview availability (AKS preview, OKE preview releases)
  ga        general availability on the service (EKS release, AKS GA, OKE non-preview
            release, DOKS initial release, GKE Regular-channel availability)
  rapid, stable, extavail   GKE Rapid, Stable and Extended channel availability
  eos       end of standard support (EKS "end of (standard) support", AKS "end of life",
            GKE "end of standard support / end of life", OKE "end-of-life/support", DOKS "end of support")
  eoes      end of extended support (EKS extended, GKE extended, AKS LTS end of life)
precision is "day" or "month" (dates printed as month and year only).
Usage: 03_parse_calendars.py <raw dir> <data dir>
"""
import csv, datetime as dt, glob, gzip, io, os, re, sys, warnings
import pandas as pd

warnings.filterwarnings("ignore")
RAW, OUT = sys.argv[1], sys.argv[2]
MONTHS = {m.lower(): i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS["sept"] = 9


def parse_date(s):
    """Return (date, precision) or (None, None)."""
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return None, None
    s = str(s)
    m = re.search(r"(\d{4})-\s*(\d{2})-\s*(\d{2})", s)
    if m:
        return dt.date(int(m[1]), int(m[2]), int(m[3])), "day"
    m = re.search(r"\b([A-Za-z]{3})-(\d{2})-(\d{2})\b", s)
    if m and m[1].lower() in MONTHS:
        return dt.date(2000 + int(m[3]), MONTHS[m[1].lower()], int(m[2])), "day"
    m = re.search(r"\b(\d{4})-(\d{2})\b(?!-)", s)
    if m and 1 <= int(m[2]) <= 12:
        return dt.date(int(m[1]), int(m[2]), 15), "month"
    m = re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", s)
    if m and m[1].lower() in MONTHS:
        return dt.date(int(m[3]), MONTHS[m[1].lower()], int(m[2])), "day"
    m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b", s)
    if m and m[2].lower() in MONTHS:
        return dt.date(int(m[3]), MONTHS[m[2].lower()], int(m[1])), "day"
    m = re.search(r"\b([A-Za-z]{3,9})\.?,?\s+(\d{4})\b", s)
    if m and m[1].lower() in MONTHS:
        return dt.date(int(m[2]), MONTHS[m[1].lower()], 15), "month"
    return None, None


def colname(c):
    if isinstance(c, tuple):
        parts = []
        for p in c:
            p = str(p)
            if p not in parts:
                parts.append(p)
        c = " ".join(parts)
    return re.sub(r"\s+", " ", str(c)).strip().lower()


def field_for(prov, c):
    if "upstream" in c and "end" in c:
        return None
    if "upstream" in c:
        return "upstream"
    if prov == "eks":
        if "extended" in c and "end" in c: return "eoes"
        if "end of" in c and "support" in c: return "eos"
        if "eks release" in c: return "ga"
    if prov == "aks":
        if "lts" in c and ("end" in c or "eol" in c): return "eoes"
        if "platform" in c: return None
        if "end of life" in c or c == "eol" or "end of support" in c: return "eos"
        if "preview" in c: return "preview"
        if re.search(r"\bga\b", c): return "ga"
    if prov == "gke":
        if "auto" in c: return None
        if "end of extended" in c: return "eoes"
        if "end of" in c: return "eos"
        if "rapid" in c: return "rapid"
        if "regular" in c: return "ga"
        if "stable" in c: return "stable"
        if "extended" in c and "avail" in c: return "extavail"
    if prov == "oke":
        if "end" in c and ("life" in c or "support" in c) and "oke" in c: return "eos"
        if "oke release" in c or ("release date" in c and "oke" in c): return "ga"
    if prov == "doks":
        if "end of support" in c: return "eos"
        if "initial" in c or "release date" in c: return "ga"
    return None


def versions_in(v):
    s = str(v)
    m = re.match(r"\s*1\.(\d+)\s*[-–]\s*1\.(\d+)", s)
    if m:
        return list(range(int(m[1]), int(m[2]) + 1))
    m = re.match(r"\s*`?v?1\.(\d+)", s)
    return [int(m[1])] if m and int(m[1]) < 60 else []


def tables(path):
    b = open(path, "rb").read()
    if b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    html = b.decode("utf-8", errors="replace")
    # drop footnote markers such as 1.22<sup>3</sup>, which would otherwise read as 1.223
    html = re.sub(r"<sup[^>]*>.*?</sup>", "", html, flags=re.S)
    # keep version cells as text: pandas would read "1.20" as the float 1.2
    html = re.sub(r">(\s*)(1\.\d+)(?=\s*<)", r">\1v\2", html)
    try:
        return pd.read_html(io.StringIO(html))
    except Exception:
        return []


def parse_file(prov, path, snap, source):
    rows = []
    for t in tables(path):
        cols = [colname(c) for c in t.columns]
        if not cols:
            continue
        vcol = None
        for i, c in enumerate(cols):
            if ("version" in c or "release" in c) and t.iloc[:, i].astype(str).str.match(r"\s*`?v?1\.\d+").mean() > 0.5:
                vcol = i; break
        if vcol is None:
            continue
        fmap = {i: field_for(prov, c) for i, c in enumerate(cols) if i != vcol}
        if not any(f in ("ga", "eos", "rapid") for f in fmap.values()):
            continue
        for _, r in t.iterrows():
            for minor in versions_in(r.iloc[vcol]):
                for i, f in fmap.items():
                    if not f:
                        continue
                    raw = r.iloc[i]
                    d, p = parse_date(raw)
                    ff = f
                    if prov == "oke" and f == "ga" and "preview" in str(raw).lower():
                        ff = "preview"
                    rows.append([prov, snap, source, minor, ff, str(raw)[:120], d.isoformat() if d else "", p or ""])
    return rows


out = []
for prov in ("eks", "aks", "gke", "oke", "doks"):
    for path in sorted(glob.glob(os.path.join(RAW, "wayback", prov, "*.html"))):
        ts = os.path.basename(path)[:8]
        out += parse_file(prov, path, f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", "wayback")
    live = os.path.join(RAW, "live", prov + ".html")
    if os.path.exists(live):
        log = pd.read_csv(os.path.join(RAW, "collection-log.csv"))
        day = log[(log.provider == prov) & (log.source == "live")].fetched_at_utc.max()[:10]
        out += parse_file(prov, live, day, "live")

with open(os.path.join(OUT, "observations.csv"), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["provider", "snapshot_date", "source", "minor", "field", "raw", "date", "precision"])
    w.writerows(out)
df = pd.DataFrame(out, columns=["provider", "snapshot_date", "source", "minor", "field", "raw", "date", "precision"])
print(df.groupby(["provider", "field"]).agg(n=("minor", "size"), minors=("minor", "nunique"),
      snaps=("snapshot_date", "nunique"), parsed=("date", lambda s: (s != "").mean())).to_string())
