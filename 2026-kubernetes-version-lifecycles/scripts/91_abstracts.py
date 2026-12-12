#!/usr/bin/env python3
"""Fetch abstracts (Crossref first, OpenAlex inverted index as fallback) to check what is cited."""
import json, re, sys, time, urllib.request, urllib.parse
for doi in sys.argv[1:]:
    ab, src = "", ""
    try:
        m = json.load(urllib.request.urlopen(urllib.request.Request("https://api.crossref.org/works/" + urllib.parse.quote(doi), headers={"User-Agent": "ref-check/1.0"}), timeout=60))["message"]
        ab = re.sub(r"<[^>]+>", " ", m.get("abstract", "")); src = "crossref" if ab else ""
    except Exception:
        pass
    if not ab:
        try:
            w = json.load(urllib.request.urlopen("https://api.openalex.org/works/doi:" + doi, timeout=60))
            inv = w.get("abstract_inverted_index") or {}
            pos = sorted((p, k) for k, ps in inv.items() for p in ps)
            ab = " ".join(k for _, k in pos); src = "openalex" if ab else "none"
        except Exception as e:
            src = "error " + str(e)
    print(json.dumps({"doi": doi, "src": src, "abstract": " ".join(ab.split())}), flush=True)
    time.sleep(1.5)
