#!/usr/bin/env python3
"""Look up each candidate DOI in the public Crossref API and print the deposited metadata."""
import json, sys, time, urllib.request, urllib.parse
DOIS = sys.argv[1:]
out = {}
for doi in DOIS:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi)
    try:
        m = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "ref-check/1.0"}), timeout=60))["message"]
        a = "; ".join(f"{x.get('given','')} {x.get('family','')}".strip() for x in m.get("author", []))
        y = (m.get("published-print") or m.get("published-online") or m.get("issued"))["date-parts"][0][0]
        out[doi] = dict(title=(m.get("title") or [""])[0], authors=a, year=y, venue=(m.get("container-title") or [""])[0],
                        volume=m.get("volume"), issue=m.get("issue"), page=m.get("page"), type=m.get("type"), publisher=m.get("publisher"))
    except Exception as e:
        out[doi] = {"error": str(e)}
    print(doi, json.dumps(out[doi], ensure_ascii=False), flush=True)
    time.sleep(1)
