# Kubernetes version lifecycle on managed services: data and scripts

Artifact of: L. Barros, "How Fast Must You Upgrade? A Longitudinal Measurement of Kubernetes Version Lifecycles on Five Managed Services", 2026.

## Contents
- `scripts/01_collect_wayback.py`: collects monthly Internet Archive captures and the live copy of the official calendar pages of EKS, AKS, GKE, OKE and DOKS.
- `scripts/02_parse_upstream.py`: upstream release dates (GitHub `v1.x.0`), end-of-life dates (`kubernetes/website` `data/releases/*.yaml`) and removed APIs (Deprecated API Migration Guide).
- `scripts/03_parse_calendars.py`: parses every captured calendar table into `data/observations.csv` (raw cell text kept next to every parsed date).
- `scripts/04_parse_pricing.py`: public standard and extended support prices.
- `scripts/05_analyze.py`: final values, RQ1 to RQ4, cross-check with endoflife.date, figures, tables and `paper/gen/numbers.tex` (every number in the paper).
- `scripts/90_check_refs.py`, `scripts/91_abstracts.py`: reference checks (Crossref, OpenAlex).
- `scripts/run_all.sh`: full pipeline (`--collect` re-runs the collection).
- `data/*.csv`: derived tables. `data/collection/collection-log.csv` lists every captured URL and timestamp; `data/collection/eol/` holds the endoflife.date responses used for the cross-check.
- `paper/`: LaTeX sources, generated numbers, tables and figures.

## Reproduce the analysis from the derived data
Python 3.12 with pandas, numpy, scipy and matplotlib (plus lxml, beautifulsoup4, html5lib and pyyaml for parsing).

    python3 scripts/05_analyze.py data/collection data paper

To rebuild `data/observations.csv` and `data/upstream.csv` from the sources, run `scripts/run_all.sh --collect` (network access needed). Copies of third-party web pages are not redistributed; the collection log identifies the archived copies, which can be retrieved again from the Internet Archive.

Data collected on 2026-12-12. License: CC BY 4.0.
