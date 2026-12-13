# k8s-tested: kit, raw data and analysis

Companion artifact of the paper "Measured, Not Assumed: Client-Side Measurements of Node Failure, Drain, Rollout
and Autoscaling in Kubernetes, Default versus Tuned, with a Portable Test Kit" (L. Barros, 2026).

* `kit/`: the portable test kit (see `kit/README.md`).
* `scripts/analyze.py`, `scripts/report.py`: analysis (Python 3 standard library). `python3 scripts/analyze.py`
  regenerates `data/derived/*.csv` and `paper/gen/*` (numbers, tables and figure data of the paper).
* `scripts/make-plans.py`: run order with a fixed seed. `scripts/lab/`: laboratory-specific orchestration
  (resource guard, campaign runner, control-plane and metrics-server reconfiguration, conntrack diagnostics).
* `data/raw/results/<scenario>/<condition>/repNN/`: one directory per run (probe.csv or load.csv, watch-*.log,
  events.log, host.txt, manifest.yaml...). `data/raw/results-diag/`: diagnostic runs. `data/raw/smoke/`: kit
  smoke tests before the campaign (not used in the paper). `data/raw/discarded/`: runs discarded after the
  interruption and the abandoned HPA design (not used). `data/raw/campaign.log`, `guard.log`: campaign and resource-guard
  logs. `data/raw/versions.txt`: software versions.

Anonymization: internal IP addresses were replaced by 192.0.2.0/24 documentation addresses, host and user names by
generic names (node-cp, node-w1, pve-host, labuser) and VM identifiers by placeholders. Pod and Service addresses
(10.42.0.0/16, 10.43.0.0/16 and 10.244.0.0/16) are the distributions' defaults and were kept. Absolute paths of the
author's machines were removed. License: CC BY 4.0.

DOI: https://doi.org/10.5281/zenodo.25140312
