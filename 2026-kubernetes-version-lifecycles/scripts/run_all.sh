#!/bin/bash
# Reproduce the study. Step 1 needs network access; steps 2 to 5 run offline on the collected files.
# Usage: scripts/run_all.sh [--collect]
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p raw data paper/gen paper/fig
if [ "${1:-}" = "--collect" ]; then
  mkdir -p raw/repos raw/upstream raw/eol raw/pricing
  python3 scripts/01_collect_wayback.py raw
  git clone -q --filter=blob:none --no-checkout --sparse https://github.com/kubernetes/website raw/repos/website
  git -C raw/repos/website sparse-checkout set --no-cone content/en/docs/reference/using-api/deprecation-guide.md data/releases/schedule.yaml data/releases/eol.yaml
  git -C raw/repos/website checkout -q main
  for p in 1 2 3 4 5 6 7 8 9 10; do
    curl -s "https://api.github.com/repos/kubernetes/kubernetes/releases?per_page=100&page=$p" > raw/upstream/gh-releases-$p.json; sleep 2
  done
  for p in kubernetes amazon-eks azure-kubernetes-service google-kubernetes-engine; do
    curl -s "https://endoflife.date/api/v1/products/$p" > raw/eol/$p.json; sleep 1
  done
  curl -s -L https://cloud.google.com/kubernetes-engine/pricing -o raw/pricing/gke-pricing.html
  curl -s -L https://aws.amazon.com/eks/pricing/ -o raw/pricing/eks-pricing.html
  curl -s -L "https://prices.azure.com/api/retail/prices?\$filter=serviceName%20eq%20%27Azure%20Kubernetes%20Service%27%20and%20armRegionName%20eq%20%27eastus%27" -o raw/pricing/aks-retail-eastus.json
  date -u +%FT%TZ > raw/pricing/COLLECTED_AT
fi
python3 scripts/02_parse_upstream.py raw data
python3 scripts/03_parse_calendars.py raw data
python3 scripts/04_parse_pricing.py raw data
python3 scripts/05_analyze.py raw data paper
